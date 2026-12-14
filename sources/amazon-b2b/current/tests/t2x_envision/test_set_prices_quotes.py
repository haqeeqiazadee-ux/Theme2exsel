"""The daily check's parallel, persisted DHL quote pool (set_prices_quotes) and its batched store read. Pure: no network, no store."""
from __future__ import annotations

import json
import sys
import threading
import time
from decimal import Decimal as D
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import set_prices_check as spc  # noqa: E402
import set_prices_quotes as spq  # noqa: E402

SHAPE = ("1.5", "20", "10", "5", "8471")


def convert(raw):
    return None if raw is None else D(str(raw))


class Engine:
    """The site engine as the worker sees it: a quote is a function of the inputs it is sent. Counts calls and the threads that made them."""

    def __init__(self, delay=0.0, null_for=(), fail=0):
        self.calls, self.threads, self.delay, self.null_for, self.fail = [], set(), delay, set(null_for), fail
        self.lock = threading.Lock()

    def factory(self):
        engine = self

        class Client:
            def ask_batch(self, jobs, values, dest=None):
                time.sleep(engine.delay)
                with engine.lock:
                    engine.calls.append((dict(jobs), dest))
                    engine.threads.add(threading.get_ident())
                    if engine.fail > 0:
                        engine.fail -= 1
                        return None
                return {str(p): {str(q): (None if (p, q) in engine.null_for else engine.price(p, q, values[p], dest)) for q in qs}
                        for p, qs in jobs.items()}

            def close(self):
                pass
        return Client

    @staticmethod
    def price(pid, qty, value, dest):
        return round(float(value) * qty + (5.0 if dest else 0.0) + pid / 1000, 2)


def request(pid, qtys=(1, 5), value="10", shape=SHAPE, dest=None):
    return spq.QuoteRequest(pid, D(value), tuple(qtys), shape, dest)


def pool(tmp_path, engine, **kwargs):
    return spq.QuotePool(engine.factory(), tmp_path / spq.CACHE_FILE, convert=convert, **kwargs)


def run(p, requests, mandatory=None, budget=None, min_rows=0):
    p.prefetch([(i, r) for i, r in enumerate(requests)], len(requests) if mandatory is None else mandatory, budget, min_rows)


def test_a_cache_hit_equals_a_fresh_call_and_a_second_pass_asks_nothing(tmp_path):
    engine = Engine()
    first = pool(tmp_path, engine)
    r = request(7)
    run(first, [r])
    fresh = first.quotes(r)
    assert fresh == {q: convert(engine.price(7, q, D("10"), None)) for q in (1, 5)} and len(engine.calls) == 1
    second = pool(tmp_path, engine)                                       # the same day's later pass, or a resumed one
    run(second, [r])
    assert len(engine.calls) == 1 and second.quotes(r) == fresh and second.stats["cache_hits"] == 2   # hit == fresh, no new call


@pytest.mark.parametrize("variant", [
    {"shape": ("1.6",) + SHAPE[1:]},                    # a changed weight
    {"shape": SHAPE[:1] + ("21",) + SHAPE[2:]},         # a changed dimension
    {"shape": SHAPE[:4] + ("8472",)},                   # a changed HS code
    {"value": "10.01"},                                 # a changed price
    {"value": "10.001"},                                # a price that differs below the penny: still another engine input
    {"dest": ("NL", "1011 AB")},                        # another destination
])
def test_a_changed_weight_dimension_hs_price_or_destination_misses_the_cache(tmp_path, variant):
    engine = Engine()
    run(pool(tmp_path, engine), [request(7)])
    second = pool(tmp_path, engine)
    changed = request(7, **variant)
    assert not second.complete(changed)
    run(second, [changed])
    assert len(engine.calls) == 2 and second.complete(changed)             # it asked again, for those inputs


def test_prices_that_differ_only_below_the_penny_have_different_keys_and_equal_prices_the_same_key():
    assert request(7, value="10.001").key(1) != request(7, value="10.004").key(1) != request(7, value="10").key(1)
    assert request(7, value="10.50").key(1) == request(7, value="10.5").key(1)


def test_products_go_six_to_a_call_over_parallel_connections_and_each_destination_has_its_own_calls(tmp_path):
    engine = Engine(delay=0.05)
    p = pool(tmp_path, engine, workers=3)
    requests = [request(i) for i in range(14)] + [request(i, dest=("NL", "1011 AB")) for i in range(3)]
    run(p, requests)
    sizes = sorted(len(jobs) for jobs, _dest in engine.calls)
    assert sizes == [2, 3, 6, 6] and len(engine.threads) > 1                # 14 UK products = 6+6+2, 3 NL = 3; more than one connection
    assert all(p.complete(r) for r in requests) and p.stats["calls"] == 4


def test_mandatory_rows_are_always_fetched_and_the_rotation_stops_at_its_budget_after_the_minimum(tmp_path):
    engine = Engine()
    ticks = iter([0.0, 500.0, 500.0])                                       # start, then one reading per call past the minimum
    p = pool(tmp_path, engine, workers=1, batch=1, clock=lambda: next(ticks))
    requests = [request(i) for i in range(5)]
    run(p, requests, mandatory=2, budget=100.0, min_rows=1)                 # rows 0-1 mandatory, row 2 the minimum rotation
    assert [p.complete(r) for r in requests] == [True, True, True, False, False] and p.stats["skipped_calls"] == 2


def test_a_failed_call_is_retried_once_and_a_failure_is_never_a_no_quote(tmp_path):
    engine = Engine(fail=1)
    p = pool(tmp_path, engine)
    r = request(7)
    run(p, [r])
    assert p.complete(r) and p.stats["failed_calls"] == 0                   # the retry answered
    broken = Engine(fail=2)
    q = pool(tmp_path / "b", broken)
    run(q, [r])
    assert not q.complete(r) and q.stats["failed_calls"] == 1 and q.quotes(r) == {1: None, 5: None}   # incomplete, so the row is not trusted


def test_a_no_quote_answer_is_not_persisted(tmp_path):
    engine = Engine(null_for={(7, 5)})
    first = pool(tmp_path, engine)
    r = request(7)
    run(first, [r])
    assert first.complete(r) and first.quotes(r)[5] is None and first.quotes(r)[1] is not None
    second = pool(tmp_path, Engine())
    assert not second.complete(r)                                           # q=5 was not cached: it may have been a passing failure


def test_entries_older_than_24_hours_are_ignored_and_the_cache_is_merged_not_replaced(tmp_path):
    path = tmp_path / spq.CACHE_FILE
    path.write_text(json.dumps({"v": 1, "entries": {"old": [1.0, 1000.0], "ok": [2.0, 100000.0]}}), encoding="utf-8")
    assert spq.load_cache(path, 100000.0 + spq.CACHE_TTL_S - 1) == {"ok": (2.0, 100000.0)}     # 'old' is over 24 h by then
    assert spq.save_cache(path, {"a": (3.0, 100001.0)}, 100001.0) and spq.save_cache(path, {"b": (4.0, 100002.0)}, 100002.0)
    assert set(spq.load_cache(path, 100003.0)) == {"ok", "a", "b"}          # two passes saving do not lose each other's entries


def test_the_cache_is_saved_while_fetching_so_a_pass_killed_at_the_step_timeout_loses_little(tmp_path, monkeypatch):
    monkeypatch.setattr(spq, "SAVE_EVERY_CALLS", 1)
    seen = []
    engine = Engine()
    inner = engine.factory()

    class Spy(inner):
        def ask_batch(self, jobs, values, dest=None):
            seen.append(len(spq.load_cache(tmp_path / spq.CACHE_FILE, time.time())))
            return super().ask_batch(jobs, values, dest)

    p = spq.QuotePool(Spy, tmp_path / spq.CACHE_FILE, convert=convert, workers=1, batch=1)
    run(p, [request(1), request(2)])
    assert seen == [0, 2]                                                   # before call 2 the file already held call 1's two quotes


def test_the_store_is_read_by_ids_in_batches_of_a_hundred():
    asked = []

    class Resp:
        def __init__(self, ids):
            self.ids = ids

        def raise_for_status(self):
            pass

        def json(self):
            return [{"id": i, "sku": f"S{i}"} for i in self.ids]

    class Session:
        def get(self, url, params, timeout):
            asked.append(params)
            return Resp([int(i) for i in params["include"].split(",")])

    got = spc.fetch_store_by_ids(Session(), "https://x/wp-json/wc/v3", list(range(1, 251)) + [5])
    assert sorted(got) == list(range(1, 251)) and got[7]["sku"] == "S7"
    assert [len(p["include"].split(",")) for p in asked] == [100, 100, 50]
    assert all(p["status"] == "any" and p["_fields"] == spc.STORE_FIELDS for p in asked)


def test_the_quote_shape_is_the_product_inputs_the_engine_prices_on():
    product = {"weight": "1.5", "dimensions": {"length": "20", "width": "10", "height": "5"}, "meta_data": [{"key": "x", "value": "1"},
                                                                                                           {"key": "hs_code", "value": "8471"}]}
    assert spq.product_shape(product) == SHAPE and spq.product_shape({}) == ("", "", "", "", "")
