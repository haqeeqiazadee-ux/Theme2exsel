"""The shared ITScope offer cache and the monthly call budget (itscope_cache + supplier_api_offers). Pure: fake sessions, no network."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import itscope_cache as ic  # noqa: E402
import supplier_api_offers as apis  # noqa: E402
from test_supplier_api_offers import AOC, FRESH, NOW, RYZEN, Session, item  # noqa: E402

START = 1_000_000.0 * 1700   # an arbitrary epoch second; the cache only compares differences and takes the month


def product(ean, price="100", stock=5, extra=True):
    p = {"ean": ean[-13:], "manufacturerSKU": "P-" + ean[-4:], "manufacturerName": "Brand",
         "supplierItems": [item("Dist A", price, stock) | ({"unrelated": "dropped"} if extra else {})]}
    return p | ({"description": "x" * 200} if extra else {})


def catalog():
    return {AOC[-13:]: [product(AOC)], RYZEN[-13:]: [product(RYZEN, "250", 7)]}


def ledger(tmp_path, clock, **kwargs):
    return ic.Ledger(tmp_path, now=lambda: clock[0], **kwargs)


def run(session, led, keys=(AOC, RYZEN), now=NOW):
    got = apis.fetch_itscope(session, list(keys), {}, auth=lambda: "x", now=now, ledger=led)
    led.flush()
    return got


def test_a_second_run_inside_55_minutes_makes_no_call_and_returns_the_same_offers(tmp_path):
    clock = [START]
    first = Session(catalog())
    out1 = run(first, ledger(tmp_path, clock))
    assert len(first.urls) == 1
    clock[0] += 54 * 60
    second = Session(catalog())
    led = ledger(tmp_path, clock)
    out2 = run(second, led)
    assert second.urls == [] and out2 == out1 and led.snapshot()["calls_made"] == 0 and led.snapshot()["calls_saved"] == 2


def test_a_cached_answer_older_than_55_minutes_is_fetched_again(tmp_path):
    clock = [START]
    run(Session(catalog()), ledger(tmp_path, clock))
    clock[0] += 55 * 60 + 1
    session = Session(catalog())
    run(session, ledger(tmp_path, clock))
    assert len(session.urls) == 1


def test_only_the_missing_listings_are_asked_for_and_a_run_that_fails_leaves_the_cache_usable(tmp_path):
    clock = [START]
    run(Session(catalog()), ledger(tmp_path, clock), keys=(AOC,))
    session = Session(catalog())
    run(session, ledger(tmp_path, clock), keys=(AOC, RYZEN))
    assert len(session.urls) == 1 and RYZEN[-13:] in session.urls[0] and AOC[-13:] not in session.urls[0]


@pytest.mark.parametrize("garbage", ["{not json", "[]", '{"entries": {"ean|' + AOC + '": {"at": "x", "products": 3}}}', ""])
def test_a_corrupt_or_malformed_cache_file_means_live_calls_not_a_crash(tmp_path, garbage):
    (tmp_path / ic.CACHE_FILE).write_text(garbage, encoding="utf-8")
    session = Session(catalog())
    out = run(session, ledger(tmp_path, [START]))
    assert len(session.urls) == 1 and out[0][AOC]


def test_offers_from_a_cached_answer_are_judged_with_the_current_time(tmp_path):
    clock = [START]
    run(Session(catalog()), ledger(tmp_path, clock), keys=(AOC,))                 # offers fresh at NOW
    later = datetime(2026, 11, 14, 18, 0, tzinfo=timezone.utc)                    # supplier timestamps are 2 days old by then
    fresh_run = run(Session(catalog()), ledger(tmp_path, clock), keys=(AOC,), now=NOW)[0][AOC]
    stale_run = run(Session(catalog()), ledger(tmp_path, clock), keys=(AOC,), now=later)[0][AOC]
    assert fresh_run and stale_run == []                                            # the age gate still decides, on the supplier's stamps


def test_a_slimmed_product_gives_exactly_the_offers_of_the_full_one():
    full = product(AOC)
    slim = ic.slim_product(full)
    assert "description" not in slim and "unrelated" not in slim["supplierItems"][0]
    assert apis.itscope_raw_offers(slim, NOW, {}) == apis.itscope_raw_offers(full, NOW, {}) != []


def test_a_listing_itscope_does_not_know_is_cached_as_unknown_too(tmp_path):
    clock = [START]
    run(Session({}), ledger(tmp_path, clock), keys=(AOC,))
    session = Session({})
    out = run(session, ledger(tmp_path, clock), keys=(AOC,))
    assert session.urls == [] and out[0][AOC] == []


def test_keyword_candidates_are_cached_by_part_number(tmp_path):
    clock = [START]
    kw = {"PART1": [{"ean": "1111111111116", "manufacturerSKU": "PART1", "manufacturerName": "Brand", "supplierItems": [item("D", "1", 1)]}]}
    parts = {AOC: [("PART1", "Brand")]}
    first = Session({}, kw)
    apis.fetch_itscope(first, [AOC], parts, auth=lambda: "x", now=NOW, ledger=(led := ledger(tmp_path, clock)))
    led.flush()
    second = Session({}, kw)
    got, notes = apis.fetch_itscope(second, [AOC], parts, auth=lambda: "x", now=NOW, ledger=ledger(tmp_path, clock))
    assert second.urls == [] and any("candidate" in n for n in notes) and got[AOC] == []   # a suggestion, never priced


def test_every_attempt_is_counted_and_the_month_counter_is_saved_and_summed_across_runs(tmp_path):
    clock = [START]
    led = ledger(tmp_path, clock)
    run(Session(catalog()), led)
    assert led.snapshot()["calls_made"] == 1
    clock[0] += 3600
    led2 = ledger(tmp_path, clock)
    run(Session(catalog()), led2)                                                   # 61 min later: expired, one more call
    usage = json.loads((tmp_path / ic.USAGE_FILE).read_text(encoding="utf-8"))
    assert usage["calls"] == 2 and usage["saved"] == 0 and sum(d["calls"] for d in usage["by_day"].values()) == 2
    assert led2.snapshot() == {"calls_made": 1, "calls_saved": 0, "month": usage["month"], "month_calls": 2, "month_cap": ic.MONTH_CAP}


def test_a_failed_attempt_and_its_retries_each_count(tmp_path):
    led = ledger(tmp_path, [START])
    with pytest.raises(ConnectionError):
        apis.fetch_itscope(Session(fail=True), [AOC], {}, auth=lambda: "x", now=NOW, ledger=led)
    assert led.calls == apis.ITSCOPE_ATTEMPTS


def test_at_the_monthly_budget_no_call_is_made_and_the_run_fails_like_an_outage(tmp_path):
    (tmp_path / ic.USAGE_FILE).write_text(json.dumps({"v": 1, "month": ic.month_of(START), "calls": 4499}), encoding="utf-8")
    led = ledger(tmp_path, [START])
    session = Session(catalog())
    run(session, led)                                                               # call number 4,500 is allowed...
    assert len(session.urls) == 1
    led2 = ledger(tmp_path, [START + 3601])                                         # ...the next live call is not
    session2 = Session(catalog())
    with pytest.raises(ic.BudgetExhausted):
        apis.fetch_itscope(session2, [AOC, RYZEN], {}, auth=lambda: "x", now=NOW, ledger=led2)
    assert session2.urls == []


def test_a_new_month_starts_the_counter_again(tmp_path):
    (tmp_path / ic.USAGE_FILE).write_text(json.dumps({"v": 1, "month": "2026-11", "calls": 4500}), encoding="utf-8")
    december = datetime(2026, 12, 2, tzinfo=timezone.utc).timestamp()
    led = ledger(tmp_path, [december])
    session = Session(catalog())
    run(session, led)
    assert len(session.urls) == 1 and json.loads((tmp_path / ic.USAGE_FILE).read_text(encoding="utf-8"))["calls"] == 1


def test_a_cached_answer_still_works_when_the_budget_is_spent(tmp_path):
    clock = [START]
    run(Session(catalog()), ledger(tmp_path, clock))
    (tmp_path / ic.USAGE_FILE).write_text(json.dumps({"v": 1, "month": ic.month_of(START), "calls": 9999}), encoding="utf-8")
    session = Session(catalog())
    out = run(session, ledger(tmp_path, clock))
    assert session.urls == [] and out[0][AOC]                                       # inside its 55 minutes the cache needs no call


def test_two_runs_saving_at_once_keep_each_others_entries_and_calls(tmp_path):
    clock = [START]
    a, b = ledger(tmp_path, clock), ledger(tmp_path, clock)
    a.put("ean|" + AOC, [product(AOC)])
    a.before_call()
    b.put("ean|" + RYZEN, [product(RYZEN)])
    b.before_call()
    b.before_call()
    assert a.flush() and b.flush()
    merged = json.loads((tmp_path / ic.CACHE_FILE).read_text(encoding="utf-8"))["entries"]
    assert set(merged) == {"ean|" + AOC, "ean|" + RYZEN} and json.loads((tmp_path / ic.USAGE_FILE).read_text(encoding="utf-8"))["calls"] == 3


def test_a_stale_lock_file_does_not_block_the_save_and_a_failed_save_is_reported_not_raised(tmp_path, monkeypatch):
    lock = tmp_path / "itscope_cache.lock"
    lock.write_text("x", encoding="utf-8")
    import os
    os.utime(lock, (START, START))                                                  # decades old
    led = ledger(tmp_path, [START])
    led.put("ean|" + AOC, [product(AOC)])
    assert led.flush() is True and not lock.exists()
    monkeypatch.setattr(ic.Ledger, "_write", staticmethod(lambda path, data: (_ for _ in ()).throw(OSError("disk"))))
    assert ledger(tmp_path, [START]).flush() is False


def test_the_production_path_counts_and_exposes_the_run_in_last_run(tmp_path, monkeypatch):
    import set_prices
    monkeypatch.setattr(set_prices, "OUT", tmp_path)
    import requests
    monkeypatch.setattr(requests, "Session", lambda: Session(catalog()))
    monkeypatch.setattr(apis, "fetch_qogita", lambda *a, **k: ({}, []))
    apis.fetch_api_offers([AOC], {}, None, lambda *a, **k: [], None)
    assert apis.LAST_RUN["calls_made"] == 1 and apis.LAST_RUN["month_cap"] == ic.MONTH_CAP
    assert (tmp_path / ic.USAGE_FILE).exists()


def test_two_processes_at_4499_cannot_both_make_the_last_call(tmp_path):
    (tmp_path / ic.USAGE_FILE).write_text(json.dumps({"v": 1, "month": ic.month_of(START), "calls": 4499}), encoding="utf-8")
    a, b = ledger(tmp_path, [START]), ledger(tmp_path, [START])                     # both opened while 4,499 were used
    a.before_call()                                                                 # call 4,500: reserved
    with pytest.raises(ic.BudgetExhausted):
        b.before_call()                                                             # the other process is refused at once, not at its flush
    usage = json.loads((tmp_path / ic.USAGE_FILE).read_text(encoding="utf-8"))
    assert usage["calls"] == 4500 and a.snapshot()["month_calls"] == 4500


def test_an_unreadable_usage_file_fails_closed_and_a_stuck_lock_does_not_let_a_call_through(tmp_path, monkeypatch):
    (tmp_path / ic.USAGE_FILE).write_text("{broken", encoding="utf-8")
    with pytest.raises(ic.BudgetExhausted):
        ledger(tmp_path, [START]).before_call()
    (tmp_path / ic.USAGE_FILE).write_text(json.dumps({"v": 1, "month": ic.month_of(START), "calls": 1}), encoding="utf-8")
    monkeypatch.setattr(ic, "LOCK_WAIT_S", 0.2)
    (tmp_path / "itscope_cache.lock").write_text("x", encoding="utf-8")             # a fresh lock another run holds
    session = Session(catalog())
    with pytest.raises(ic.BudgetExhausted):
        apis.fetch_itscope(session, [AOC], {}, auth=lambda: "x", now=NOW, ledger=ledger(tmp_path, [START]))
    assert session.urls == []


@pytest.mark.parametrize("garbage", [
    '{"entries": {"ean|' + AOC + '": {"at": 1, "products": [null]}}}',                # a non-object product
    '{"entries": [1, 2]}',                                                          # entries that is not an object
    '{"entries": {"ean|' + AOC + '": 5}}',                                          # an entry that is not an object
    '{"entries": {"ean|' + AOC + '": {"at": null, "products": []}}}',
])
def test_every_malformed_cache_shape_is_a_miss_not_a_crash(tmp_path, garbage):
    (tmp_path / ic.CACHE_FILE).write_text(garbage, encoding="utf-8")
    session = Session(catalog())
    out = run(session, ledger(tmp_path, [time_now()]))
    assert len(session.urls) == 1 and out[0][AOC]


def time_now():
    return START


class Paged:
    """ITScope as measured: an EAN search returns each asked EAN's product plus look-alikes, and a page holds at most `cap` products
    (the rest is cut off). Counts the calls and their sizes."""

    def __init__(self, known, cap=50, lookalikes=1):
        self.known, self.cap, self.lookalikes, self.urls = known, cap, lookalikes, []

    def get(self, url, headers=None, timeout=None):
        from test_supplier_api_offers import Resp
        self.urls.append(url)
        eans = url.split("ean=")[1].split("/")[0].split(",")
        products = []
        for e in eans:
            if e in self.known:
                products.append(self.known[e])
                products += [{"ean": "9" + e[1:], "supplierItems": []} for _ in range(self.lookalikes)]
        return Resp(200, {"product": products[: self.cap]} if products else {"product": []})


def many(n):
    keys = [f"{4000000000000 + i * 7:013d}" for i in range(n)]
    return [apis.gtin14(k) for k in keys], {k: product(k, price=str(100 + i)) for i, k in enumerate(keys)}


def test_up_to_40_listings_are_one_call_and_every_exact_product_comes_back():
    gtins, known = many(38)
    session = Paged(known, lookalikes=0)
    got, _ = apis.fetch_itscope(session, gtins, {}, auth=lambda: "x", now=NOW)
    assert len(session.urls) == 1 and all(len(got[g]) == 1 for g in gtins)
    assert apis.ITSCOPE_BATCH == 40 and apis.ITSCOPE_PAGE == 50


def test_a_full_page_is_searched_again_in_halves_so_no_exact_product_is_cut_off():
    gtins, known = many(40)
    one_by_one = {g: apis.fetch_itscope(Paged(known, cap=1000, lookalikes=0), [g], {}, auth=lambda: "x", now=NOW)[0][g] for g in gtins}
    session = Paged(known, cap=50, lookalikes=1)            # 40 exact + 40 look-alikes = 80 products, cut off at 50
    got, _ = apis.fetch_itscope(session, gtins, {}, auth=lambda: "x", now=NOW)
    assert got == one_by_one and all(got[g] for g in gtins)                       # identical to asking one EAN at a time
    assert len(session.urls) > 1 and len(session.urls) <= 7                       # 40 -> 20+20 -> 10+10+... until each page is partial


def test_batches_are_40_wide_and_a_chunk_that_is_a_lone_ean_is_not_split_forever():
    gtins, known = many(85)
    session = Paged(known, cap=1000, lookalikes=0)
    got, _ = apis.fetch_itscope(session, gtins, {}, auth=lambda: "x", now=NOW)
    assert len(session.urls) == 3 and all(got[g] for g in gtins)                 # 40 + 40 + 5
    lone = Paged({gtins[0][-13:]: known[gtins[0][-13:]]}, cap=0, lookalikes=0)    # an engine that answers nothing: no endless recursion
    apis.fetch_itscope(lone, gtins[:1], {}, auth=lambda: "x", now=NOW)
    assert len(lone.urls) == 1


def test_every_split_search_is_paced_like_the_first_calls():
    gtins, known = many(40)
    events = []
    session = Paged(known, cap=50, lookalikes=1)
    real_get = session.get
    session.get = lambda url, headers=None, timeout=None: (events.append("call"), real_get(url, headers, timeout))[1]
    apis.fetch_itscope(session, gtins, {}, auth=lambda: "x", now=NOW, sleep=lambda s: events.append("sleep"))
    assert events.count("call") > 2 and all(not (a == b == "call") for a, b in zip(events, events[1:]))   # a pause between any two calls
