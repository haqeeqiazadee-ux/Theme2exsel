"""R47 (4 Dec 2026): the engine produces return_ledger.json itself. First armed run, stale ledger/perf, 13.50 pause, order continues, test/estimated orders."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DYN = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"
sys.path.insert(0, str(DYN))

import ads_engine  # noqa: E402
import ledger_producer as lp  # noqa: E402
import ten_to_one as t  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
HEAD = ["store_id", "clicks", "cost", "conversions", "avg_cpc", "impressions", "status", "updated", "campaign", "window_start", "cost_today"]
STAMP = NOW.strftime("%Y-%m-%d %H:%M")
CFG = {**t.DEFAULTS, "tranche_start_utc": (NOW - timedelta(hours=1)).isoformat(), "committed_pre_seed_eur": 8.93, "committed_through": "2026-12-01"}


def perf_rows(cost="0", today="0", stamp=STAMP, window="20261202", brand_status="ENABLED"):
    return [HEAD, ["0", "0", cost, "0", "0", "0", brand_status, stamp, "BRAND", window, today]]


class Svc:
    def __init__(self, vals): self.vals = vals
    def spreadsheets(self): return self
    def values(self): return self
    def get(self, **kw): return self
    def execute(self, **kw): return {"values": self.vals}


def read_perf(vals):
    return ads_engine.read_perf_checked(Svc(vals), "sid", NOW, "2026-12-01")


def orders_file(tmp_path, orders=None, updated=NOW):
    p = tmp_path / "store_orders.json"
    p.write_text(json.dumps({"updated_utc": updated.strftime("%Y-%m-%dT%H:%M:%SZ"), "orders": orders or []}), encoding="utf-8")
    return p


def run_chain(tmp_path, vals, orders=None, updated=NOW, cfg=CFG):
    """script wrote google_perf -> engine reads it -> producer writes the ledger -> evaluate -> the stop text the script would see."""
    perf, problem = read_perf(vals)
    perf_ok = problem is None
    led = None
    if perf_ok:
        led, why = lp.build(orders_file(tmp_path, orders, updated), perf, cfg, NOW)
    spend = sum(p["cost"] for p in perf.values()) if perf_ok else None
    v = t.evaluate(cfg, led, spend, perf, NOW)
    return v, ads_engine.google_stop_text(perf_ok, {"state": "ok"}, v), led


def own_order(oid="o1"):
    return {"order_id": oid, "store_id": "0", "ad_class": "own_name", "click_id": "clk1", "paid_utc": NOW.isoformat(), "delivered_utc": None,
            "payment_method": "card_wallet", "margin_gbp": None, "reversed_utc": None}


def test_first_armed_run_with_fresh_perf_and_ledger_zero_orders_zero_spend_is_not_halted(tmp_path):
    # unarmed scheduled run wrote the tab (incl. the brand store-0 row and cost_today); engine produces the ledger; armed run continues
    v, stop, led = run_chain(tmp_path, perf_rows())
    assert led is not None and led["accounts"]["meta_envision"]["declared"] is True and led["orders"] == []
    assert v["global_halt"] == [] and stop == "" and v["brand"]["pause"] is False and v["armed"] is True
    assert v["google_account"] not in v["halted_accounts"]


def test_negative_control_the_same_run_unarmed_still_says_not_armed(tmp_path):
    v, stop, _ = run_chain(tmp_path, perf_rows(), cfg={k: x for k, x in CFG.items() if k != "tranche_start_utc"})
    assert "not armed" in stop


def test_stale_ledger_halts_and_pauses_the_brand_campaign(tmp_path):
    v, stop, led = run_chain(tmp_path, perf_rows(), updated=NOW - timedelta(hours=5))
    assert "ledger_unknown" in stop and v["google_account"] in v["halted_accounts"]


def test_stale_perf_halts_and_pauses_the_brand_campaign(tmp_path):
    old = (NOW - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M")
    v, stop, led = run_chain(tmp_path, perf_rows(stamp=old))
    assert led is None and "performance could not be read cleanly" in stop and "spend_unknown" in " ".join(v["global_halt"])
    assert v["google_account"] in v["halted_accounts"]      # the whole account halts: the script's haltAll pauses G3


def test_empty_perf_or_a_missing_cost_today_column_writes_no_ledger_and_halts(tmp_path):
    assert read_perf([HEAD])[1]                                                      # no rows: unknown
    no_col = [HEAD[:-1], ["0", "0", "0", "0", "0", "0", "ENABLED", STAMP, "BRAND", "20261202"]]
    perf, problem = read_perf(no_col)
    assert problem is None and lp.build(orders_file(tmp_path), perf, CFG, NOW)[0] is None
    v, stop, led = run_chain(tmp_path, no_col)
    assert led is None and "ledger_unknown" in stop


def test_ledger_takes_googles_own_total_and_today_cost_and_never_invents_any(tmp_path):
    vals = perf_rows(cost="6.5", today="2.25") + [["7", "3", "1", "0", "0.3", "9", "ENABLED", STAMP, "G", "20261202", "0.75"]]
    led = run_chain(tmp_path, vals)[2]
    assert led["accounts"]["google_envision"] == {"spend_total_eur": 7.5, "spend_today_eur": 3.0}
    bad = vals + [["8", "1", "1", "0", "1", "1", "ENABLED", STAMP, "G", "20261202", "unreadable"]]
    assert run_chain(tmp_path, bad)[2] is None


def test_meta_is_declared_zero_only_while_it_cannot_have_rows(tmp_path):
    led = run_chain(tmp_path, perf_rows())[2]
    assert led["accounts"]["meta_envision"] == {"spend_total_eur": 0, "spend_today_eur": 0, "declared": True, "reason": "no armed Meta rows"}
    cleared = {**CFG, "generic_search_cleared": True}   # Meta could now carry rows: no declared zero, so the engine halts (unknown account)
    v, stop, led2 = run_chain(tmp_path, perf_rows(), cfg=cleared)
    assert "meta_envision" not in led2["accounts"] and "spend_unknown" in stop


def test_own_name_pauses_at_13_50_with_no_order_and_stays_paused(tmp_path):
    for cost in ("13.6", "14.9"):                       # next hourly run: still paused
        v, stop, _ = run_chain(tmp_path, perf_rows(cost=cost, today="1"))
        assert v["brand"]["pause"] is True and v["brand"]["pause_at_eur"] == 13.5
    v, _, _ = run_chain(tmp_path, perf_rows(cost="13.4", today="1"))
    assert v["brand"]["pause"] is False                 # negative control: below 13.50 it runs
    v, _, _ = run_chain(tmp_path, perf_rows(cost="8", today="1"))
    assert v["brand"]["pause"] is False and v["brand"]["pause_at_eur"] == 13.5     # int-keyed perf (as read_perf_checked returns): not paused at half the share


def test_own_name_continues_with_one_counted_order_within_the_ceiling(tmp_path):
    v, stop, _ = run_chain(tmp_path, perf_rows(cost="13.6", today="1"), orders=[own_order()])
    assert v["brand"]["pause"] is False and v["orders_counted"] == 1 and v["global_halt"] == []
    over = run_chain(tmp_path, perf_rows(cost="15.1", today="1"), orders=[own_order()])[0]
    assert over["brand"]["pause"] is True               # negative control: the EUR 15 class limit still stops it


def test_producer_drops_test_orders_and_never_counts_estimated_margins(tmp_path):
    rows = [{**own_order("137348"), "is_test": True, "margin_gbp": 99},
            {**own_order("real"), "margin_gbp": 12.0, "margin_state": "estimated"},
            {**own_order("ok1"), "click_id": "clk2", "margin_gbp": 8.0, "margin_state": "ok"}]
    led = run_chain(tmp_path, perf_rows(), orders=rows)[2]
    by = {o["order_id"]: o for o in led["orders"]}
    assert "137348" not in by and by["real"]["margin_gbp"] is None and by["ok1"]["margin_gbp"] == 8.0
    assert all(set(o) == set(lp.ORDER_FIELDS) for o in led["orders"])       # nothing else (no customer data) is copied
    assert lp.build(orders_file(tmp_path, [1]), read_perf(perf_rows())[0], CFG, NOW)[0] is None   # a malformed row refuses the ledger


def test_a_failed_build_removes_the_old_fresh_ledger_so_it_cannot_stand_in_for_unknown_spend(tmp_path):
    good, _ = read_perf(perf_rows())
    target = tmp_path / "return_ledger.json"
    assert lp.refresh(target, orders_file(tmp_path), good, CFG, NOW) is None and target.is_file()     # control: written
    unreadable_today, _ = read_perf(perf_rows(today="unreadable"))
    assert lp.refresh(target, orders_file(tmp_path), unreadable_today, CFG, NOW) and not target.exists()   # build refused: old file gone
    assert lp.refresh(target, orders_file(tmp_path), good, CFG, NOW) is None and target.is_file()
    assert lp.refresh(target, tmp_path / "missing.json", good, CFG, NOW) and not target.exists()           # store orders unreadable
    assert lp.refresh(target, orders_file(tmp_path), good, CFG, NOW) is None
    assert lp.refresh(target, orders_file(tmp_path), None, CFG, NOW) and not target.exists()               # perf unreadable (perf_ok False)
    assert t.load_ledger(target) is None and "ledger_unknown" in " ".join(t.evaluate(CFG, t.load_ledger(target), None, {}, NOW)["global_halt"])


def test_a_failed_write_also_removes_the_old_ledger(tmp_path, monkeypatch):
    good, _ = read_perf(perf_rows())
    target = tmp_path / "return_ledger.json"
    assert lp.refresh(target, orders_file(tmp_path), good, CFG, NOW) is None and target.is_file()   # control
    def boom(*a, **k): raise OSError("disk full")
    monkeypatch.setattr(lp.os, "replace", boom)
    problem = lp.refresh(target, orders_file(tmp_path), good, CFG, NOW)
    assert problem and "write failed" in problem and not target.exists() and not list(tmp_path.glob("return_ledger.json.*"))   # old file gone, no temp left
