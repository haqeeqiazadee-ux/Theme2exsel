"""set_prices_hourly.py: the hourly Set Prices run for the go-live list (founder 2026-11-14). Pure; every outside call is a fake."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import set_prices_hourly as sph  # noqa: E402

SCOPE = [{"store_id": 1, "ean13": "0810177160212", "sku": "UDR7"}, {"store_id": 2, "ean13": "0734646641692", "sku": "51B2000"}]
NOON = lambda: datetime(2026, 11, 14, 12, 20).astimezone()   # noqa: E731
FIVE = lambda: datetime(2026, 11, 14, 5, 20).astimezone()    # noqa: E731


def scope_file(tmp_path: Path, rows=SCOPE) -> Path:
    path = tmp_path / "scope.json"
    path.write_text(json.dumps({"products": rows}), encoding="utf-8")
    return path


def plan_file(tmp_path: Path, rows: list[dict]) -> dict:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"step": "set_prices_plan", "rows": rows, "amazon_refresh": {"targets": len(rows), "every": True}}), encoding="utf-8")
    return {"plan": str(path)}


PRICED = {"store_id": 1, "sku": "UDR7", "verdict": "price", "price_ex": "207.18", "shelf_ex": "212.61", "moq": 8, "moq_proven": True, "stock": 18}
STALE = {"store_id": 2, "sku": "51B2000", "verdict": "hold", "reason": "stale Amazon price"}
NO_STOCK = {"store_id": 2, "sku": "51B2000", "verdict": "hold", "reason": "no stock"}


def test_the_shipped_scope_is_the_38_hourly_products():
    # founder 2026-11-19: the 18 go-live products plus the 18 listings of the hourly stock job; founder 2026-11-25: the T0
    # Media360 pages are hourly (Garmin Venu 3 010-02784-01, fenix 8 010-02905-00), T1/T2 pages price on the daily/weekly lanes
    rows = sph.load_scope()
    assert len(rows) == 38 and {r["sku"] for r in rows} >= {"UDR7", "51B2000", "JD-9100DE-1", "WD80EFPX",
                                                             "USW-Lite-8-PoE", "C2P05AE#UUS", "U7-LITE", "UVC-G5-TURRET-ULTRA",
                                                             "010-02784-01", "010-02905-00"}
    assert len({r["store_id"] for r in rows}) == 38


@pytest.mark.parametrize("rows", [[], [SCOPE[0], SCOPE[0]], [{"store_id": 1, "ean13": "123", "sku": "X"}], [{"store_id": "1", "ean13": "0810177160212"}]])
def test_a_bad_scope_is_refused(tmp_path, rows):
    with pytest.raises(SystemExit):
        sph.load_scope(scope_file(tmp_path, rows))


def test_scope_problems_catch_a_stray_row_and_a_missing_product():
    assert sph.scope_problems([PRICED, STALE], SCOPE) == []
    assert sph.scope_problems([PRICED, STALE | {"store_id": 9}], SCOPE) == ["plan row 51B2000 (9) is outside the hourly scope",
                                                                            "scope product 2 is missing from the plan"]


def test_the_daily_window_and_a_held_lock_step_aside(tmp_path):
    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=FIVE, out_dir=tmp_path, plan_fn=lambda a: pytest.fail("planned"))
    assert code == 0 and "daily window" in got["skipped"]
    (tmp_path / "hourly.lock").write_text("1 1")
    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: pytest.fail("planned"))
    assert code == 0 and "lock" in got["skipped"] and (tmp_path / "hourly.lock").exists()


def test_a_dry_run_plans_the_scope_with_every_amazon_price_and_writes_nothing(tmp_path):
    seen = {}

    def plan(args):
        seen["args"] = args
        return plan_file(tmp_path, [PRICED, STALE])

    got, code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan,
                        apply_fn=lambda a: pytest.fail("applied"), backup_fn=lambda: pytest.fail("backup"))
    a = seen["args"]
    assert (a.refresh_amazon, a.refresh_all, a.refresh_cap) == (True, True, sph.HOURLY_KEEPA_TOKEN_CAP) and [p["ean13"] for p in a.products] == ["0810177160212", "0734646641692"]
    assert [p["sku"] for p in a.products] == ["UDR7", "51B2000"]
    assert code == 0 and got["priced"] == 1 and got["transient_holds"] == 1 and got["real_holds"] == 0
    assert not (tmp_path / "hourly.lock").exists() and list((tmp_path / "hourly").glob("hourly_*.json"))


def test_execute_applies_with_the_hourly_rules_and_reports_kept_products(tmp_path):
    calls = {}

    def apply(args):
        calls["apply"] = args
        return {"written": 1, "priced": 1, "read_back_failures": [], "kept_current": [{"sku": "51B2000", "store_id": 2, "reason": "stale Amazon price"}]}, 0

    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, STALE]),
                        apply_fn=apply, backup_fn=lambda: {"stamp": "20261114T120000Z", "reused": True})
    assert code == 0 and calls["apply"].keep_transient_holds is True and calls["apply"].stamp == "20261114T120000Z"
    assert got["apply"]["kept_current"][0]["store_id"] == 2


def test_a_real_hold_is_applied_not_kept(tmp_path):
    got, code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, NO_STOCK]))
    assert got["real_holds"] == 1 and got["transient_holds"] == 0 and code == 0


@pytest.mark.parametrize("backup, applied, code_in, expect, refused", [
    ({"stamp": None}, None, 0, 2, True),
    ({"stamp": "20261114T120000Z"}, {"refused": ["plan older than 24 h"]}, 2, 2, True),
    ({"stamp": "20261114T120000Z"}, {"read_back_failures": [1]}, 1, 1, False),
    ({"stamp": "20261114T120000Z"}, {"read_back_failures": [], "sheet": {"error": "HttpError"}}, 1, 1, False),
])
def test_a_missing_backup_or_a_refused_or_partial_apply_fails_the_run(tmp_path, backup, applied, code_in, expect, refused):
    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, STALE]),
                        apply_fn=lambda a: (applied, code_in), backup_fn=lambda: backup)
    assert code == expect and bool(got.get("refused")) is refused


def test_an_itscope_failure_writes_nothing_and_leaves_a_receipt(tmp_path):
    def plan(args):
        raise SystemExit("ITScope API failed: HTTPError 503")

    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan, apply_fn=lambda a: pytest.fail("applied"))
    assert code == 2 and "ITScope" in got["error"] and not (tmp_path / "hourly.lock").exists()
    assert json.loads(next((tmp_path / "hourly").glob("hourly_*.json")).read_text(encoding="utf-8"))["error"].startswith("ITScope")


def test_a_stale_lock_is_taken_over(tmp_path):
    lock = tmp_path / "hourly.lock"
    lock.write_text("1 1")
    import os
    old = datetime(2026, 11, 14, 0, 0, tzinfo=timezone.utc).timestamp()
    os.utime(lock, (old, old))
    got, code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, STALE]))
    assert code == 0 and "skipped" not in got and not lock.exists()


def test_the_receipt_carries_the_itscope_calls_made_and_saved_and_a_spent_budget_is_an_itscope_failure(tmp_path, monkeypatch):
    import supplier_api_offers
    usage = {"calls_made": 3, "calls_saved": 37, "month": "2026-12", "month_calls": 1900, "month_cap": 4500}
    monkeypatch.setattr(supplier_api_offers, "LAST_RUN", usage)
    got, _code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, STALE]))
    assert got["itscope"] == usage and json.loads(next((tmp_path / "hourly").glob("hourly_*.json")).read_text(encoding="utf-8"))["itscope"] == usage

    def spent(args):
        raise SystemExit("refused: ITScope/Qogita API offers unavailable (BudgetExhausted); nothing priced or held")

    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=spent, apply_fn=lambda a: pytest.fail("applied"))
    assert code == 2 and "BudgetExhausted" in got["error"]          # nothing written: every live price stays as it is


def test_an_http_error_receipt_names_the_status_and_the_host_only(tmp_path):
    class Resp:
        status_code = 429
        url = "https://api.keepa.com/product?key=SECRET&asin=B00"

    class Boom(Exception):
        response = Resp()

    def plan(args):
        raise Boom("429 Client Error for url: https://api.keepa.com/product?key=SECRET")

    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan, apply_fn=lambda a: pytest.fail("applied"))
    assert code == 1 and got["error"] == "Boom" and got["error_http"] == {"status": 429, "host": "api.keepa.com"}
    assert "SECRET" not in json.dumps(got) and "SECRET" not in next((tmp_path / "hourly").glob("hourly_*.json")).read_text(encoding="utf-8")
    assert sph.http_detail(ValueError("x")) is None


def test_a_malformed_response_url_cannot_stop_the_receipt():
    class Resp:
        status_code, url = 502, "https://[broken"

    class Boom(Exception):
        response = Resp()

    assert sph.http_detail(Boom()) == {"status": 502, "host": ""}


# ---------------------------------------------------------------- Keepa lease: wait like the lanes, keep a young price (2026-12-02) ----

def test_the_run_waits_up_to_ten_minutes_for_the_keepa_lease_but_never_past_minute_57():
    at = lambda h, m, s=0: datetime(2026, 12, 2, h, m, s).astimezone()   # noqa: E731
    assert sph.lease_wait_s(at(12, 20)) == 600.0                # :20 -> 10 min
    assert sph.lease_wait_s(at(12, 52)) == 300.0                # 5 min left before :57
    assert sph.lease_wait_s(at(12, 56, 45)) == 15.0             # never past :57 ...
    assert sph.lease_wait_s(at(12, 57)) == 0.0 and sph.lease_wait_s(at(12, 59)) == 0.0   # ... and at or after it, one try


def test_the_lease_wait_is_applied_to_the_plan_and_restored_afterwards(tmp_path):
    seen = {}

    def plan(args):
        seen["wait"] = sph.spk.LEASE_TIMEOUT_S
        return plan_file(tmp_path, [PRICED])

    before = sph.spk.LEASE_TIMEOUT_S
    got, _code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan)
    assert seen["wait"] == 600.0 and sph.spk.LEASE_TIMEOUT_S == before and got["lease_wait_s"] == 600.0


def _receipt(tmp_path, hours_ago, rows):
    from datetime import timedelta
    stamp = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).strftime("%Y%m%dT%H%M%SZ")
    folder = tmp_path / "hourly"
    folder.mkdir(exist_ok=True)
    (folder / f"hourly_{stamp}.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")


def test_the_last_good_refresh_age_comes_from_the_newest_receipt_with_a_live_keepa_price(tmp_path):
    _receipt(tmp_path, 1.0, [{"store_id": 1, "amazon_source": "keepa_live"}, {"store_id": 2, "amazon_source": "keepa_cached"}])
    _receipt(tmp_path, 3.0, [{"store_id": 1, "amazon_source": "keepa_live"}, {"store_id": 2, "amazon_source": "keepa_live"}])
    ages = sph.last_good_refresh_ages(tmp_path, datetime.now(timezone.utc), {1, 2, 3})
    assert round(ages[1], 1) == 1.0 and round(ages[2], 1) == 3.0 and 3 not in ages       # 3: never refreshed live: no entry, so it clears
    assert sph.last_good_refresh_ages(tmp_path / "nowhere", datetime.now(timezone.utc), {1}) == {}


def test_a_lease_miss_passes_the_ages_to_the_apply_and_marks_the_kept_rows(tmp_path):
    _receipt(tmp_path, 2.0, [{"store_id": 2, "amazon_source": "keepa_live"}])
    calls = {}

    def plan(args):
        path = plan_file(tmp_path, [PRICED, STALE])
        doc = json.loads(Path(path["plan"]).read_text(encoding="utf-8"))
        doc["amazon_refresh"] = {"targets": 2, "lease": "not acquired: SharedLedgerBusyError"}
        Path(path["plan"]).write_text(json.dumps(doc), encoding="utf-8")
        return path

    def apply(args):
        calls["ages"] = args.lease_miss_ages
        return {"written": 1, "priced": 1, "read_back_failures": [], "kept_current": [{"sku": "51B2000", "store_id": 2, "lease_miss_kept_age_h": 2.0}]}, 0

    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan, apply_fn=apply,
                        backup_fn=lambda: {"stamp": "20261202T120000Z", "reused": True})
    assert code == 0 and list(calls["ages"]) == [2] and 1.9 < calls["ages"][2] < 2.1
    assert got["lease_miss"]["kept"] == 1 and got["lease_miss"]["waited_s"] == 600.0
    assert [r.get("lease_miss_kept") for r in got["rows"]] == [None, 2.0]                # the receipt row says so, with the age


def test_without_a_lease_miss_no_ages_are_passed(tmp_path):
    calls = {}
    sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, STALE]),
            apply_fn=lambda a: (calls.update(ages=a.lease_miss_ages) or {"written": 1, "read_back_failures": []}, 0),
            backup_fn=lambda: {"stamp": "s", "reused": True})
    assert calls["ages"] == {}


def test_a_busy_hour_of_other_receipts_cannot_hide_a_young_live_refresh(tmp_path):
    _receipt(tmp_path, 3.5, [{"store_id": 1, "amazon_source": "keepa_live"}])
    for i in range(60):                                                  # 60 newer lane/skipped receipts inside the 4 h window, none for store 1
        from datetime import timedelta
        stamp = (datetime.now(timezone.utc) - timedelta(minutes=2 + i * 3, seconds=i)).strftime("%Y%m%dT%H%M%SZ")
        (tmp_path / "hourly" / f"hourly_{stamp}.json").write_text(json.dumps({"skipped": "another hourly run holds the lock"}), encoding="utf-8")
    ages = sph.last_good_refresh_ages(tmp_path, datetime.now(timezone.utc), {1})
    assert 3.4 < ages[1] < 3.6
    _receipt(tmp_path, 5.0, [{"store_id": 9, "amazon_source": "keepa_live"}])         # older than the window: not read, no entry
    assert 9 not in sph.last_good_refresh_ages(tmp_path, datetime.now(timezone.utc), {1, 9})


# ---------------------------------------------------------------- R47-A: the hourly marker meta (controller 2026-12-03) ----

class FakeStore:
    """A tiny WooCommerce: products {id: {meta key: value}}; GET /products?include= and POST /products/batch, like the real REST calls."""

    def __init__(self, products: dict[int, dict[str, str]], fail_ids: frozenset = frozenset(), other: dict | None = None) -> None:
        self.products, self.fail_ids, self.posts, self.other = products, set(fail_ids), [], other or {}

    def get(self, url, params=None, timeout=None):
        ids = [int(i) for i in str(params["include"]).split(",")]
        body = [{"id": i, "meta_data": [{"id": n, "key": k, "value": v} for n, (k, v) in enumerate(self.products[i].items(), start=1)]}
                for i in ids if i in self.products]
        return type("R", (), {"json": lambda self_: body, "raise_for_status": lambda self_: None})()

    def post(self, url, json=None, timeout=None):
        self.posts.append(json)
        for item in json["update"]:
            if item["id"] in self.fail_ids:
                continue                                    # the write is silently lost: only the read-back can tell
            for m in item["meta_data"]:
                self.products[item["id"]][m["key"]] = m["value"]
        return type("R", (), {"json": lambda self_: {"update": []}, "raise_for_status": lambda self_: None})()


def proof(tmp_path, *ids, utc="2099-01-01T00:00:00Z", rows_verdict="price", failures=(), lane="daily_scope.json", tag="a"):
    """A successor-lane (daily/weekly) apply receipt for these ids, newer than any leave time."""
    name = f"apply_receipt_{utc.replace('-', '').replace(':', '')}_{'_'.join(map(str, ids))}_{tag}.json"
    (tmp_path / name).write_text(json.dumps({"utc": utc, "read_back_failures": list(failures), **({"lane": lane} if lane else {}),
                                             "rows": [{"store_id": i, "verdict": rows_verdict, "shelf_ex": "10", "moq": 5, "stock": 20} for i in ids]}), encoding="utf-8")


def markers(tmp_path, store, execute=True, ids=(1, 2)):
    return sph.reconcile_markers(execute, list(ids), tmp_path, lambda: (store, "https://x/wp-json/wc/v3"))


def test_a_listing_entering_the_scope_is_marked_and_the_marker_is_journaled_before_it_is_written(tmp_path):
    store = FakeStore({1: {"a": "b"}, 2: {"envision_hourly_priced": "1"}})
    got = markers(tmp_path, store)
    assert store.products[1]["envision_hourly_priced"] == "1" and store.products[1]["a"] == "b"
    assert got["set"] == [1] and got["cleared"] == [] and got["mismatches_fixed"] == 1 and got["failed"] == []
    lines = [json.loads(x) for x in (tmp_path / sph.MARKER_JOURNAL).read_text(encoding="utf-8").splitlines()]
    first = next(x for x in lines if x["id"] == 1)
    assert first["action"] == "set" and first["before"] is None   # the before value, for the rollback


def test_a_listing_that_left_the_scope_is_cleared(tmp_path):
    proof(tmp_path, 9)
    store = FakeStore({1: {"envision_hourly_priced": "1"}, 2: {"envision_hourly_priced": "1"}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [1, 2, 9]}), encoding="utf-8")
    got = markers(tmp_path, store)                                      # scope is 1, 2: id 9 left
    assert store.products[9]["envision_hourly_priced"] == "0" and got["cleared"] == [9] and got["mismatches_fixed"] == 1
    assert json.loads((tmp_path / sph.MARKER_STATE).read_text(encoding="utf-8"))["ids"] == [1, 2]


def test_negative_control_a_marker_that_is_already_right_is_not_written_again(tmp_path):
    store = FakeStore({1: {"envision_hourly_priced": "1"}, 2: {"envision_hourly_priced": "1"}})
    got = markers(tmp_path, store)
    assert store.posts == [] and got["mismatches_fixed"] == 0 and got["set"] == [] and got["in_scope"] == 2


def test_a_marker_write_that_does_not_stick_fails_that_listing_not_the_others(tmp_path):
    store = FakeStore({1: {}, 2: {}}, fail_ids=frozenset({2}))
    got = markers(tmp_path, store)
    assert got["failed"] == [2] and store.products[1]["envision_hourly_priced"] == "1"
    assert 2 not in json.loads((tmp_path / sph.MARKER_STATE).read_text(encoding="utf-8"))["ids"]


def test_a_dry_run_reports_the_mismatches_and_writes_nothing(tmp_path):
    store = FakeStore({1: {}, 2: {"envision_hourly_priced": "1"}})
    got = markers(tmp_path, store, execute=False)
    assert got["set"] == [1] and got["mismatches_fixed"] == 1 and store.posts == [] and not (tmp_path / sph.MARKER_STATE).exists()


def test_the_marker_guard_allows_this_one_key_and_nothing_else():
    ok = {"update": [{"id": 1, "meta_data": [{"key": "envision_hourly_priced", "value": "1"}]}]}
    sph.assert_marker_only(ok)
    for bad in ({"update": [{"id": 1, "regular_price": "5", "meta_data": [{"key": "envision_hourly_priced", "value": "1"}]}]},
                {"update": [{"id": 1, "meta_data": [{"key": "ff_moq", "value": "1"}]}]},
                {"update": [{"id": 1, "meta_data": [{"key": "envision_hourly_priced", "value": "yes"}]}]},
                {"update": [{"id": 1, "meta_data": [{"key": "envision_hourly_priced", "value": "1"}, {"key": "x", "value": "1"}]}]},
                {"update": [{"id": 1}]}, {"update": [], "create": []}):
        with pytest.raises(SystemExit):
            sph.assert_marker_only(bad)


def test_a_run_marks_before_it_plans_prices_and_leaves_an_unmarked_listing_unpriced(tmp_path):
    store = FakeStore({1: {}, 2: {}}, fail_ids=frozenset({2}))
    order, seen = [], {}

    def plan(args):
        order.append(("plan", [p["sku"] for p in args.products], dict(store.products[1])))
        seen["products"] = args.products
        return plan_file(tmp_path, [PRICED])

    got, code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan,
                        markers_fn=lambda ex, ids, out: sph.reconcile_markers(True, ids, out, lambda: (store, "u")))
    assert order[0][1] == ["UDR7"] and order[0][2]["envision_hourly_priced"] == "1"      # marked BEFORE the plan, and listing 2 (unmarked) not planned
    assert got["markers"]["failed"] == [2] and got["scope"] == 2 and got["marker_unpriced"] == [2]


def test_a_marker_read_failure_stops_the_run_before_anything_is_priced(tmp_path):
    def boom(ex, ids, out):
        raise SystemExit("store unreachable")

    got, code = sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: pytest.fail("planned"),
                        apply_fn=lambda a: pytest.fail("applied"), markers_fn=boom)
    assert code == 2 and "store unreachable" in got["error"]


def test_a_lost_state_file_does_not_hide_a_marked_listing_that_left_the_scope(tmp_path):
    proof(tmp_path, 2)
    store = FakeStore({1: {}, 2: {}})
    markers(tmp_path, store)                                   # marks 1 and 2, journals both
    (tmp_path / sph.MARKER_STATE).unlink()                     # the state file is lost
    got = markers(tmp_path, store, ids=(1,))                   # 2 left the scope
    assert got["cleared"] == [2] and store.products[2]["envision_hourly_priced"] == "0" and store.products[1]["envision_hourly_priced"] == "1"


def test_an_unreadable_state_file_with_no_journal_stops_the_run_instead_of_assuming_nothing_was_marked(tmp_path):
    (tmp_path / sph.MARKER_STATE).write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit):
        markers(tmp_path, FakeStore({1: {}, 2: {}}))
    (tmp_path / sph.MARKER_STATE).unlink()                     # negative control: no state file at all is the first run, not an error
    assert markers(tmp_path, FakeStore({1: {}, 2: {}}))["set"] == [1, 2]


def test_a_stray_whose_clear_did_not_stick_is_retried_and_is_not_reported_as_an_unpriced_listing(tmp_path):
    proof(tmp_path, 9)
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}}, fail_ids=frozenset({9}))
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9]}), encoding="utf-8")
    got = markers(tmp_path, store)
    assert got["failed"] == [] and got["failed_clears"] == [9]
    assert 9 in json.loads((tmp_path / sph.MARKER_STATE).read_text(encoding="utf-8"))["ids"]      # kept, so the next run retries it
    (tmp_path / sph.MARKER_STATE).unlink()                                                         # ...and even without the state file (the journal says so)
    assert sph.reconcile_markers(False, [1, 2], tmp_path, lambda: (store, "u"))["cleared"] == [9]
    seen = {}
    got, _code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: seen.setdefault("p", [p["sku"] for p in a.products]) and plan_file(tmp_path, [PRICED, STALE]),
                         markers_fn=lambda ex, ids, out: sph.reconcile_markers(True, ids, out, lambda: (store, "u")))
    assert "marker_unpriced" not in got and seen["p"] == ["UDR7", "51B2000"]                      # both in-scope listings are priced


def test_a_clear_whose_write_errored_is_still_journaled_as_marked_so_a_lost_state_cannot_hide_it(tmp_path):
    proof(tmp_path, 9)
    class Boom(FakeStore):
        def post(self, url, json=None, timeout=None):
            raise RuntimeError("store write failed")

    store = Boom({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9]}), encoding="utf-8")
    with pytest.raises(RuntimeError):
        markers(tmp_path, store)                                # the clear of 9 (and the marks) errored before any read-back
    (tmp_path / sph.MARKER_STATE).unlink()                      # then the state file is lost
    healthy = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    got = markers(tmp_path, healthy)
    assert got["cleared"] == [9] and healthy.products[9]["envision_hourly_priced"] == "0"
    actions = [json.loads(x)["action"] for x in (tmp_path / sph.MARKER_JOURNAL).read_text(encoding="utf-8").splitlines() if json.loads(x)["id"] == 9]
    assert actions == ["present", "clear_pending", "clear_pending", "clear"]   # found on, pending twice (the errored attempt, the retry), confirmed once read back


def test_a_marker_that_was_already_on_is_journaled_so_the_journal_alone_can_rebuild_the_state(tmp_path):
    proof(tmp_path, 1, 9)
    store = FakeStore({1: {"envision_hourly_priced": "1"}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9]}), encoding="utf-8")
    markers(tmp_path, store, ids=(1, 2))                       # 1 needed no write; 2 is written; 9 (state only) is cleared
    present = [json.loads(x) for x in (tmp_path / sph.MARKER_JOURNAL).read_text(encoding="utf-8").splitlines() if json.loads(x)["action"] == "present"]
    assert {e["id"] for e in present} == {1, 9}                # found on, never journaled before: journaled now
    (tmp_path / sph.MARKER_STATE).write_text("{broken", encoding="utf-8")                  # state corrupt, journal exists
    got = markers(tmp_path, store, ids=(2,))                   # 1 leaves the scope: it needed no write on the first run, but the journal knows it
    assert got["cleared"] == [1] and store.products[1]["envision_hourly_priced"] == "0"


# ---- PR-4 (final QA 2026-12-03): a listing that left the hourly scope stays marked until a successor lane has proven it ----

def test_a_listing_that_left_the_scope_stays_marked_until_a_successor_receipt_exists(tmp_path):
    store = FakeStore({1: {"envision_hourly_priced": "1"}, 2: {"envision_hourly_priced": "1"}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [1, 2, 9]}), encoding="utf-8")
    got = markers(tmp_path, store)                                       # 9 left; no successor receipt yet
    assert store.products[9]["envision_hourly_priced"] == "1" and got["cleared"] == [] and got["held_for_successor"] == [9]
    state = json.loads((tmp_path / sph.MARKER_STATE).read_text(encoding="utf-8"))
    assert 9 in state["ids"] and "9" in state["left"]                    # remembered, with the time it was first seen outside
    proof(tmp_path, 9)                                                   # a daily/weekly apply wrote and read it back afterwards
    got = markers(tmp_path, store)
    assert store.products[9]["envision_hourly_priced"] == "0" and got["cleared"] == [9] and got["held_for_successor"] == []


def test_a_receipt_older_than_the_removal_or_with_a_failed_read_back_is_not_proof(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-03T10:00:00Z"}}), encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-03T09:00:00Z")                      # the hourly run's own receipt, before it left the scope
    proof(tmp_path, 9, utc="2026-12-03T11:00:00Z", failures=[9])        # a later apply whose read-back failed
    got = markers(tmp_path, store)
    assert got["held_for_successor"] == [9] and store.products[9]["envision_hourly_priced"] == "1"
    proof(tmp_path, 9, utc="2026-12-03T12:00:00Z", rows_verdict="hold")  # price deliberately cleared (a hold row) after the removal
    got = markers(tmp_path, store)
    assert got["cleared"] == [9] and store.products[9]["envision_hourly_priced"] == "0"


def test_a_dry_run_reports_the_held_listing_and_writes_nothing(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9]}), encoding="utf-8")
    got = markers(tmp_path, store, execute=False)
    assert got["held_for_successor"] == [9] and store.posts == [] and store.products[9]["envision_hourly_priced"] == "1"


def test_a_priced_row_without_its_price_moq_and_stock_is_not_proof(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9]}), encoding="utf-8")
    (tmp_path / "apply_receipt_x.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2099-01-01T00:00:00Z", "read_back_failures": [],
                                                              "rows": [{"store_id": 9, "verdict": "price"}]}), encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]


# ---- canary root cause (2026-12-04): a lane prices its own products, so its receipt predates the next run that sees them outside ----

def _journal(tmp_path, entries):
    (tmp_path / sph.MARKER_JOURNAL).write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")


def test_the_lanes_own_receipt_after_it_marked_the_listing_proves_it_even_though_it_predates_the_leave_time(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    _journal(tmp_path, [{"utc": "2026-12-04T02:50:00Z", "id": 9, "action": "set", "before": None, "after": "1"}])
    proof(tmp_path, 9, utc="2026-12-04T03:05:00Z")            # the lane that marked and priced it, before the next run saw it outside
    got = markers(tmp_path, store)
    assert got["cleared"] == [9] and store.products[9]["envision_hourly_priced"] == "0"


def test_a_receipt_older_than_the_marking_is_still_not_proof(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    _journal(tmp_path, [{"utc": "2026-12-04T02:50:00Z", "id": 9, "action": "set", "before": None, "after": "1"}])
    proof(tmp_path, 9, utc="2026-12-04T02:40:00Z")
    assert markers(tmp_path, store)["held_for_successor"] == [9]


def test_an_executed_check_receipt_proves_and_a_failed_or_unexecuted_one_does_not(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    row = {"store_id": 9, "verdict": "price", "shelf_ex": "10", "moq": 5, "stock": 20}
    for name, extra in (("check_receipt_20261204T060000Z_a.json", {"pass": "execute", "receipt_problems": 2}), ("check_receipt_20261204T060000Z_b.json", {"pass": "dry"}),
                        ("check_receipt_20261204T060000Z_c.json", {"pass": "execute", "read_back_failures": [9]})):
        (tmp_path / name).write_text(json.dumps({"utc": "2026-12-04T06:23:56Z", "rows": [row]} | extra), encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]
    (tmp_path / "check_receipt_d.json").write_text(json.dumps({"utc": "2026-12-04T07:23:56Z", "pass": "execute", "receipt_problems": 0, "read_back_failures": [], "rows": [row]}), encoding="utf-8")
    assert markers(tmp_path, store)["cleared"] == [9]


def test_only_the_latest_receipt_row_counts(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z")                       # fresh
    (tmp_path / "apply_receipt_later.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T05:00:00Z", "read_back_failures": [],
                                                                  "rows": [{"store_id": 9, "verdict": "price"}]}), encoding="utf-8")   # later, incomplete
    assert markers(tmp_path, store)["held_for_successor"] == [9]


def test_a_newer_failed_or_malformed_receipt_blocks_an_older_valid_proof(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z")
    proof(tmp_path, 9, utc="2026-12-04T05:00:00Z", failures=[9])           # newer, read-back failed: blocks the older proof
    assert markers(tmp_path, store)["held_for_successor"] == [9]


def test_a_malformed_stamp_or_an_unreadable_newer_receipt_never_proves(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    (tmp_path / "apply_receipt_bad.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "zzzz", "read_back_failures": [], "rows": [{"store_id": 9, "verdict": "price", "shelf_ex": "1", "moq": 1, "stock": 1}]}), encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z")
    (tmp_path / "apply_receipt_20261204T050000Z.json").write_text("{not json", encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]


def test_an_invalid_receipt_without_a_usable_stamp_blocks_and_scalar_rows_fail_closed(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z")
    (tmp_path / "apply_receipt_bad.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-99-99T99:99:99Z", "read_back_failures": [], "rows": [{"store_id": 9, "verdict": "price", "shelf_ex": "1", "moq": 1, "stock": 1}]}), encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]
    (tmp_path / "apply_receipt_bad.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T06:00:00Z", "rows": 5}), encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]


def test_only_a_price_or_a_hold_verdict_proves(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z", rows_verdict="error")
    assert markers(tmp_path, store)["held_for_successor"] == [9]


# ---- PR 858 review round (Opus P1: own-lane receipts; Codex P1: a malformed receipt must not block forever) ----

HOURLY_OWN = "set_prices_hourly_scope.json"


def _left9(tmp_path, left="2026-12-04T03:10:00Z"):
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": left}}), encoding="utf-8")


def test_the_hourly_jobs_own_receipts_never_prove_a_successor_the_freeze_and_shrinking_scope_path(tmp_path):
    """The 48h freeze runs the hourly job over its scope minus the frozen ids: its apply receipts (tagged with its own scope files) must not clear them."""
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    _journal(tmp_path, [{"utc": "2026-12-04T02:50:00Z", "id": 9, "action": "set", "before": None, "after": "1"}])
    proof(tmp_path, 9, utc="2026-12-04T06:30:00Z", lane=HOURLY_OWN, tag="own1")                    # the morning reprice hour: the hourly job priced it itself
    proof(tmp_path, 9, utc="2026-12-04T07:30:00Z", lane="hourly_scope_frozen.json", tag="own2")    # a freeze-hour run of the trimmed scope
    proof(tmp_path, 9, utc="2026-12-04T08:30:00Z", lane=None, tag="old")                           # an old receipt with no lane tag
    got = markers(tmp_path, store)
    assert got["held_for_successor"] == [9] and got["cleared"] == [] and store.products[9]["envision_hourly_priced"] == "1"
    # negative control: the same row from a daily lane run does prove it
    proof(tmp_path, 9, utc="2026-12-04T09:30:00Z", lane="daily_scope.json", tag="lane")
    got = markers(tmp_path, store)
    assert got["cleared"] == [9] and store.products[9]["envision_hourly_priced"] == "0"


def test_a_later_own_write_needs_a_newer_successor_receipt(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z", lane="daily_scope.json", tag="lane")
    proof(tmp_path, 9, utc="2026-12-04T05:00:00Z", lane=HOURLY_OWN, tag="own")      # the hourly job priced it after the lane did
    assert markers(tmp_path, store)["held_for_successor"] == [9]
    proof(tmp_path, 9, utc="2026-12-04T06:00:00Z", lane="daily_scope.json", tag="lane2")
    assert markers(tmp_path, store)["cleared"] == [9]


def test_a_newer_valid_receipt_supersedes_an_unreadable_one_and_the_run_reports_an_alert(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    (tmp_path / "apply_receipt_20261204T050000Z.json").write_text("{not json", encoding="utf-8")
    got = markers(tmp_path, store)
    assert got["held_for_successor"] == [9] and any("unreadable" in a for a in got["receipt_alerts"])   # blocked, and said so
    proof(tmp_path, 9, utc="2026-12-04T06:00:00Z")                                                       # a later valid receipt
    got = markers(tmp_path, store)
    assert got["cleared"] == [9] and store.products[9]["envision_hourly_priced"] == "0"
    assert any("unreadable" in a for a in got["receipt_alerts"])                                         # still reported until the file is removed


def test_a_newer_valid_receipt_supersedes_a_scalar_rows_receipt_but_an_older_valid_one_does_not(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z")
    (tmp_path / "apply_receipt_scalar.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T05:00:00Z", "rows": 5}), encoding="utf-8")
    assert markers(tmp_path, store)["held_for_successor"] == [9]                  # the scalar-rows receipt is newer than the only proof
    proof(tmp_path, 9, utc="2026-12-04T06:00:00Z", tag="b")
    assert markers(tmp_path, store)["cleared"] == [9]


def test_an_unreadable_receipt_with_no_time_blocks_until_it_is_removed(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    (tmp_path / "apply_receipt_garbled.json").write_text("{not json", encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-04T06:00:00Z")
    assert markers(tmp_path, store)["held_for_successor"] == [9]
    (tmp_path / "apply_receipt_garbled.json").unlink()
    assert markers(tmp_path, store)["cleared"] == [9]


def test_the_apply_is_told_which_scope_file_it_prices_so_its_receipt_carries_the_lane(tmp_path):
    seen = {}

    def apply(args):
        seen["lane"] = args.lane
        return {"written": 1, "read_back_failures": []}, 0

    sph.run(True, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [PRICED, STALE]),
            apply_fn=apply, backup_fn=lambda: {"stamp": "20261114T120000Z", "reused": True})
    assert seen["lane"] == scope_file(tmp_path).name



def test_equal_timestamp_rows_fail_closed_in_both_filename_orders(tmp_path):
    good = {"store_id": 9, "verdict": "price", "shelf_ex": "10", "moq": 5, "stock": 20}
    for first, second in (("a", "b"), ("b", "a")):
        d = tmp_path / (first + second)
        d.mkdir()
        store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
        (d / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
        bad = {**good, "stock": None}   # incomplete row at the same second
        (d / ("apply_receipt_20261204T060000Z_%s.json" % first)).write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T06:00:00Z", "rows": [good]}), encoding="utf-8")
        (d / ("apply_receipt_20261204T060000Z_%s.json" % second)).write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T06:00:00Z", "rows": [bad]}), encoding="utf-8")
        assert markers(d, store)["held_for_successor"] == [9]
    d = tmp_path / "ok"
    d.mkdir()
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (d / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    (d / "apply_receipt_20261204T060000Z_a.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T06:00:00Z", "rows": [good]}), encoding="utf-8")
    (d / "apply_receipt_20261204T060000Z_b.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T06:00:00Z", "rows": [good]}), encoding="utf-8")
    assert markers(d, store)["cleared"] == [9]   # control: two good rows at the same second still prove it


def test_falsy_scalar_or_missing_rows_in_a_newer_receipt_block_an_older_proof_until_a_later_valid_one(tmp_path):
    for n, bad in enumerate(({"rows": 0}, {"rows": False}, {"rows": {}}, {"rows": None}, {})):
        d = tmp_path / str(n)
        d.mkdir()
        store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
        (d / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
        proof(d, 9, utc="2026-12-04T04:00:00Z")
        (d / "apply_receipt_20261204T050000Z_m.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T05:00:00Z", **bad}), encoding="utf-8")
        got = markers(d, store)
        assert got["held_for_successor"] == [9] and got["receipt_alerts"], bad
        proof(d, 9, utc="2026-12-04T06:00:00Z", tag="later")
        assert markers(d, store)["cleared"] == [9]
    d = tmp_path / "refused"
    d.mkdir()
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    (d / sph.MARKER_STATE).write_text(json.dumps({"ids": [9], "left": {"9": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    proof(d, 9, utc="2026-12-04T04:00:00Z")
    (d / "apply_receipt_20261204T050000Z_r.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T05:00:00Z", "refused": ["no backup"]}), encoding="utf-8")
    assert markers(d, store)["cleared"] == [9]   # a refused run did no work: it does not block


def test_a_check_receipt_before_the_hourly_jobs_own_write_does_not_prove(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    _journal(tmp_path, [{"utc": "2026-12-04T02:50:00Z", "id": 9, "action": "set", "before": None, "after": "1"}])
    row = {"store_id": 9, "verdict": "price", "shelf_ex": "10", "moq": 5, "stock": 20}
    (tmp_path / "check_receipt_20261204T031000Z.json").write_text(json.dumps({"utc": "2026-12-04T03:10:00Z", "pass": "execute", "receipt_problems": 0, "rows": [row]}), encoding="utf-8")
    proof(tmp_path, 9, utc="2026-12-04T06:30:00Z", lane=HOURLY_OWN, tag="own")      # frozen id re-priced by the hourly job later
    assert markers(tmp_path, store)["held_for_successor"] == [9]
    (tmp_path / "check_receipt_20261204T071000Z.json").write_text(json.dumps({"utc": "2026-12-04T07:10:00Z", "pass": "execute", "receipt_problems": 0, "rows": [row]}), encoding="utf-8")
    assert markers(tmp_path, store)["cleared"] == [9]                              # control: a check after the own write proves it


def test_a_real_failed_receipt_with_empty_rows_blocks_the_ids_it_names_and_alerts(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}, 8: {"envision_hourly_priced": "1"}})
    (tmp_path / sph.MARKER_STATE).write_text(json.dumps({"ids": [8, 9], "left": {"9": "2026-12-04T03:10:00Z", "8": "2026-12-04T03:10:00Z"}}), encoding="utf-8")
    proof(tmp_path, 9, 8, utc="2026-12-04T04:00:00Z")
    (tmp_path / "apply_receipt_20261204T050000Z_f.json").write_text(json.dumps({"lane": "daily_scope.json", "utc": "2026-12-04T05:00:00Z", "read_back_failures": [9], "rows": []}), encoding="utf-8")
    got = markers(tmp_path, store)
    assert got["held_for_successor"] == [9] and got["cleared"] == [8] and any("read-back" in a for a in got["receipt_alerts"])
    proof(tmp_path, 9, utc="2026-12-04T06:00:00Z", tag="later")
    assert markers(tmp_path, store)["cleared"] == [9]


def test_every_kind_of_block_raises_an_alert(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    (tmp_path / "check_receipt_20261204T060000Z.json").write_text(json.dumps({"utc": "2026-12-04T06:00:00Z", "pass": "execute", "receipt_problems": 3,
                                                                                "rows": [{"store_id": 9, "verdict": "price", "shelf_ex": "1", "moq": 1, "stock": 1}]}), encoding="utf-8")
    got = markers(tmp_path, store)
    assert got["held_for_successor"] == [9] and any("invalid receipt" in a for a in got["receipt_alerts"])
    d = tmp_path / "inc"
    d.mkdir()
    _left9(d)
    proof(d, 9, utc="2026-12-04T06:00:00Z", rows_verdict="error")
    assert any("invalid or incomplete" in a for a in markers(d, store)["receipt_alerts"])


def test_the_own_scope_names_follow_the_scope_file_name(tmp_path, monkeypatch):
    monkeypatch.setattr(sph, "SCOPE", tmp_path / "renamed_hourly_scope.json")   # the hard-coded name would no longer match
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    proof(tmp_path, 9, utc="2026-12-04T06:00:00Z", lane="renamed_hourly_scope.json", tag="own")
    assert markers(tmp_path, store)["held_for_successor"] == [9]


def test_an_own_receipt_with_no_usable_time_or_a_newer_own_write_alerts(tmp_path):
    store = FakeStore({1: {}, 2: {}, 9: {"envision_hourly_priced": "1"}})
    _left9(tmp_path)
    proof(tmp_path, 9, utc="2026-12-04T04:00:00Z", lane="daily_scope.json", tag="lane")
    proof(tmp_path, 9, utc="2026-12-04T05:00:00Z", lane=HOURLY_OWN, tag="own")
    got = markers(tmp_path, store)
    assert got["held_for_successor"] == [9] and any("own write" in a for a in got["receipt_alerts"])
    d = tmp_path / "x"
    d.mkdir()
    _left9(d)
    proof(d, 9, utc="2026-12-04T04:00:00Z", lane="daily_scope.json", tag="lane")
    (d / "apply_receipt_garbled.json").write_text(json.dumps({"lane": HOURLY_OWN, "utc": "zzzz", "rows": [{"store_id": 9, "verdict": "price", "shelf_ex": "1", "moq": 1, "stock": 1}]}), encoding="utf-8")
    got = markers(d, store)
    assert got["held_for_successor"] == [9] and any("time malformed" in a for a in got["receipt_alerts"])


@pytest.mark.parametrize("receipt, state, priced", [
    ({"rows": [1, 2], "priced": 2, "apply": {"priced": 0, "held": 2}}, "warn", 0),
    ({"rows": [1, 2], "priced": 2, "apply": {"priced": 2}}, "ok", 2),
    ({"rows": [1], "priced": 1, "apply": {}, "refused": ["apply refused; nothing written"]}, "warn", 0),
    ({"error": "SSLError"}, "warn", 0),
])
def test_a_run_that_prices_nothing_writes_a_warn_status(tmp_path, receipt, state, priced):
    assert sph.write_run_status(tmp_path, receipt | {"utc": "u"}, Path("daily_scope.json")) == state
    lines = (tmp_path / "pricing_status_daily_scope.json").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["priced"] == priced


def test_an_executed_run_with_every_row_held_warns_and_never_exits_zero(tmp_path):
    scope = scope_file(tmp_path)
    got, code = sph.run(True, scope_path=scope, now=NOON, out_dir=tmp_path, plan_fn=lambda a: plan_file(tmp_path, [{**STALE, "store_id": 1, "sku": "UDR7"}, STALE]),
                        backup_fn=lambda: pytest.fail("backup"), apply_fn=lambda a: pytest.fail("applied: prices would be emptied"))
    assert json.loads((tmp_path / "pricing_alerts.jsonl").read_text(encoding="utf-8"))["alert"] == "PRICING_ZERO"
    status = tmp_path / f"pricing_status_{scope.stem}.json"
    assert code != 0 and json.loads(status.read_text(encoding="utf-8"))["state"] == "warn"


class SSLError(Exception):
    pass


@pytest.mark.parametrize("failures, ok", [(1, True), (2, False)])
def test_a_tls_drop_before_any_write_is_retried_once(tmp_path, monkeypatch, failures, ok):
    monkeypatch.setattr(sph, "SSL_RETRY_S", 0)
    calls = []

    def plan(a):
        calls.append(1)
        if len(calls) <= failures:
            raise SSLError()
        return plan_file(tmp_path, [PRICED, STALE])

    got, code = sph.run(False, scope_path=scope_file(tmp_path), now=NOON, out_dir=tmp_path, plan_fn=plan)
    assert len(calls) == 2 and (got.get("error") is None) is ok and (code == 0) is ok
