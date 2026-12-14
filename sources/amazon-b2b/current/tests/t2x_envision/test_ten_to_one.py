"""R14 REPLACED (2 Dec 2026) + R47 item 2 (3 Dec 2026): one euro control ledger, ceiling max(EUR 75, 10% of counted margin), class shares, no-order pauses."""
import ast
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DYN = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"
sys.path.insert(0, str(DYN))

import ten_to_one as t  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
G, M = "google_envision", "meta_envision"
RATE_DATE = "2026-12-19"                                    # the date the test rate was taken (a rate is only valid with its date)
FX = 0.85                                                  # test rate only: GBP per EUR (EUR 150 = 127.50, 500 = 425, 10 = 8.50)
# Everything cleared: the pre-R22 rules (budget, daily cap, pause, release) are tested under this config; the R22 defaults below.
CFG = {"tranche_start_utc": (NOW - timedelta(days=3)).isoformat(), "gbp_per_eur": FX, "gbp_per_eur_date": "2026-12-19",
       "generic_search_cleared": True, "cleared_accounts": ["google_envision", "meta_envision"]}
R22 = {"tranche_start_utc": (NOW - timedelta(days=3)).isoformat(), "gbp_per_eur": FX, "gbp_per_eur_date": "2026-12-19"}   # the defaults a real run has
PAID = [{"account": G, "paid": True, "margin_gbp": 1000, "revenue_gbp": 9000}]


def ledger(g_total=10, g_today=2, returns=None, qualified=None, q_total=None, updated=None, accounts=None, orders=None):
    led = {"updated_utc": (updated or NOW).isoformat(),
           "accounts": accounts if accounts is not None else {G: {"spend_total_eur": g_total, "spend_today_eur": g_today},
                                                              M: {"spend_total_eur": 0, "spend_today_eur": 0}},
           "returns": returns or [], "orders": orders if orders is not None else [], "qualified_enquiries": qualified or {}}
    if q_total is not None:
        led["qualified_enquiries_total"] = q_total
    return led


def order(oid, cls="own_name", gbp=1000.0, days=40, method="bank", click=None, **kw):
    """One ledger order row: delivered `days` ago, paid two days before that, a click id of its own."""
    return {"order_id": oid, "ad_class": cls, "click_id": click if click is not None else "clk-" + oid, "paid_utc": (NOW - timedelta(days=days + 2)).isoformat(),
            "delivered_utc": (NOW - timedelta(days=days)).isoformat(), "payment_method": method, "margin_gbp": gbp, "store_id": "0" if cls == "own_name" else "", **kw}


def ev(cfg=CFG, led=None, spend=10, perf=None):
    return t.evaluate(cfg, led if led is not None else ledger(g_total=spend), spend, perf or {}, NOW)


def test_nothing_is_armed_without_a_start_date():
    v = ev(cfg={"gbp_per_eur": FX})
    assert v["armed"] is False and G in v["halted_accounts"] and v["global_halt"][0].startswith("not_armed")


def test_future_start_is_not_started():
    v = ev(cfg={**CFG, "tranche_start_utc": (NOW + timedelta(days=1)).isoformat()})
    assert any(r.startswith("not_started") for r in v["global_halt"])


def test_daily_cap_of_eur_5_halts_that_account_only_and_before_it_is_crossed():
    led = ledger(accounts={G: {"spend_total_eur": 20, "spend_today_eur": 4.5}, M: {"spend_total_eur": 5, "spend_today_eur": 1}})
    v = t.evaluate(CFG, led, 20, {}, NOW)
    assert v["halted_accounts"] == [G]                                # 4.50 is 90% of EUR 5
    ok = ledger(accounts={G: {"spend_total_eur": 20, "spend_today_eur": 4.49}, M: {"spend_total_eur": 5, "spend_today_eur": 1}})
    assert t.evaluate(CFG, ok, 20, {}, NOW)["halted_accounts"] == []


def test_unknown_daily_spend_fails_closed():
    led = ledger(accounts={G: {"spend_total_eur": 5}, M: {"spend_total_eur": 0, "spend_today_eur": 0}})
    assert G in ev(led=led)["halted_accounts"]


def test_stale_missing_or_future_ledger_fails_closed():
    assert any(r.startswith("ledger_unknown") for r in ev(led=ledger(updated=NOW - timedelta(hours=4)))["global_halt"])
    v = t.evaluate(CFG, None, 10, {}, NOW)
    assert any(r.startswith("ledger_unknown") for r in v["global_halt"]) and G in v["halted_accounts"]
    assert any(r.startswith("ledger_unknown") for r in ev(led=ledger(updated=NOW + timedelta(days=1500)))["global_halt"])
    assert ev(led=ledger(updated=NOW + timedelta(minutes=2)))["global_halt"] == []


def test_an_unarmed_run_without_a_rate_is_just_not_armed():
    v = ev(cfg={})
    assert v["global_halt"][0].startswith("not_armed") and v["armed"] is False and v["brand_exact_allowed"] is False


def test_the_rate_is_recorded_in_the_receipt_with_its_date():
    v = ev()
    assert v["gbp_per_eur"] == FX and v["gbp_per_eur_date"] == "2026-12-19"


def test_unreadable_start_date_fails_closed():
    v = ev(cfg={**CFG, "tranche_start_utc": "garbage"})
    assert G in v["halted_accounts"] and any(r.startswith("config_error") for r in v["global_halt"])


def test_meta_account_missing_from_the_ledger_fails_closed():
    led = ledger(accounts={G: {"spend_total_eur": 5, "spend_today_eur": 1}})
    v = t.evaluate(CFG, led, 5, {}, NOW)
    assert any(r.startswith("spend_unknown") for r in v["global_halt"]) and t.meta_halted(v) is True


def test_unreadable_google_spend_never_falls_back_to_the_ledger():
    v = t.evaluate(CFG, ledger(g_total=10), None, {}, NOW)
    assert any(r.startswith("spend_unknown") for r in v["global_halt"]) and G in v["halted_accounts"]


def test_apply_removes_paused_products_only():
    ds = [{"store_id": 111, "include": True, "reasons": []}, {"store_id": 222, "include": True, "reasons": []}]
    assert t.apply_to_decisions(ds, {"halted_accounts": [], "paused_store_ids": ["111"], "generic_search_allowed": True}) == 2
    assert [d["include"] for d in ds] == [False, True]


def test_apply_removes_everything_when_the_google_account_or_a_global_stop_applies():
    for verdict in ({"halted_accounts": [G], "paused_store_ids": []}, {"halted_accounts": [], "global_halt": ["x"], "paused_store_ids": []}):
        ds = [{"store_id": 1, "include": True, "reasons": []}, {"store_id": 2, "include": True, "reasons": []}]
        t.apply_to_decisions(ds, verdict)
        assert [d["include"] for d in ds] == [False, False]


def test_apply_never_enables_anything():
    ds = [{"store_id": 1, "include": False, "reasons": []}]
    t.apply_to_decisions(ds, {"halted_accounts": [], "paused_store_ids": []})
    assert ds[0]["include"] is False


def test_a_renamed_google_account_is_still_enforced():
    v = ev(cfg={**CFG, "google_account": "custom", "tranche_start_utc": None})
    ds = [{"store_id": 1, "include": True, "reasons": []}]
    t.apply_to_decisions(ds, v)
    assert ds[0]["include"] is False


def test_meta_is_halted_by_a_global_stop_even_without_its_own_ledger_entry():
    assert t.meta_halted(ev(cfg={"gbp_per_eur": FX})) is True
    assert t.meta_halted(ev()) is False


def test_missing_ledger_file_reads_as_none(tmp_path):
    assert t.load_ledger(tmp_path / "nope.json") is None
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert t.load_ledger(bad) is None
    ok = tmp_path / "ok.json"
    ok.write_text('{"updated_utc": "x"}', encoding="utf-8")
    assert t.load_ledger(ok) == {"updated_utc": "x"}


def test_the_engine_wires_both_stops_and_puts_them_in_the_receipt():
    tree = ast.parse((DYN / "ads_engine.py").read_text(encoding="utf-8"))
    names = {f"{n.value.id}.{n.attr}" for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    assert {"s0_stop.s0_check", "s0_stop.apply_s0", "ten_to_one.evaluate", "ten_to_one.apply_to_decisions",
            "ten_to_one.meta_halted", "ten_to_one.load_ledger"} <= names
    src = (DYN / "ads_engine.py").read_text(encoding="utf-8")
    assert '"ten_to_one": {**t2o, "included_before_controller": t2o_included_before}' in src and '"s0": {**s0' in src


def _unused_assigned(source: str, names: set[str]) -> set[str]:
    """Which of `names` are assigned in the source but never read (an AST check; a stored-only name is a half-done receipt field)."""
    tree = ast.parse(source)
    stored = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    loaded = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    return {x for x in names if x in stored and x not in loaded}


def test_the_pre_controller_inclusion_counts_are_used_not_discarded():
    names = {"s0_included_before", "t2o_included_before"}
    assert _unused_assigned((DYN / "ads_engine.py").read_text(encoding="utf-8"), names) == set(), "both counts reach the receipt"
    discarded = ["def f():", "    t2o_included_before = 3", "    return 1", ""]
    assert _unused_assigned("\n".join(discarded), names) == {"t2o_included_before"}, "negative control: an assigned-never-read count is caught"


# ---- the marketing ledger (scripts/marketing/ledger.py) and its hand-off to the engine ----
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "marketing"))
import ledger as lg  # noqa: E402


def _sale(i, channel, revenue, margin, paid="1", **kw):
    return {"sale_id": f"S{i}", "channel": channel, "revenue_gbp": str(revenue), "net_margin_gbp": str(margin), "paid": paid, **kw}


def _exp(i, channel, amount, funded="seed", **kw):
    return {"expense_id": f"E{i}", "channel": channel, "amount_gbp": str(amount), "funded_by": funded, **kw}


def test_ledger_counts_only_paid_sales_and_uses_margin_for_the_ratio():
    sales = [_sale(1, "google_ads", 1000, 110), _sale(2, "google_ads", 500, 55), _sale(3, "seo", 400, 44, paid="0")]
    s = lg.summarize(sales, [_exp(1, "google_ads", 16.5)], FX, RATE_DATE)
    g = next(r for r in s["channels"] if r["channel"] == "google_ads")
    assert (g["sales"], g["revenue_gbp"], g["net_margin_gbp"], g["expense_gbp"]) == (2, 1500.0, 165.0, 16.5)
    assert g["ratio"] == 10.0 and g["ten_to_one_met"] is True and g["net_after_expense_gbp"] == 148.5
    assert all(r["channel"] != "seo" for r in s["channels"])       # an unpaid order is not a sale yet
    assert s["total"]["ratio"] == 10.0


def test_ledger_seed_and_margin_funding_breaches_are_reported():
    sales = [_sale(1, "google_ads", 1000, 110)]
    ok = lg.summarize(sales, [_exp(1, "google_ads", 100), _exp(2, "google_ads", 11, funded="margin")], FX, RATE_DATE)
    assert ok["seed_gbp"] == 425.0 and ok["seed_left_gbp"] == 325.0 and ok["margin_allowance_gbp"] == 11.0 and ok["breaches"] == []
    bad = lg.summarize(sales, [_exp(1, "google_ads", 430), _exp(2, "google_ads", 11.01, funded="margin")], FX, RATE_DATE)
    assert len(bad["breaches"]) == 2


def test_ledger_margin_allowance_counts_paid_ad_channels_only():
    sales = [_sale(1, "warm_pipeline", 5000, 550), _sale(2, "google_ads", 1000, 100)]
    assert lg.summarize(sales, [], FX, RATE_DATE)["margin_allowance_gbp"] == 10.0


def test_ledger_refuses_bad_rows_instead_of_guessing():
    s = lg.summarize([_sale(1, "seo", "x", 10)], [_exp(1, "seo", "abc"), _exp(2, "seo", 5, funded="loan"), _exp(3, "seo", -1)], FX, RATE_DATE)
    assert s["total"]["sales"] == 0 and s["total"]["expense_gbp"] == 0 and len(s["problems"]) == 4


def test_ledger_without_an_exchange_rate_says_so():
    s = lg.summarize([], [], None)
    assert s["seed_gbp"] is None and any("exchange rate not set" in line for line in lg.headline(s))


def test_ledger_feed_with_customer_columns_is_refused(tmp_path):
    bad = tmp_path / "sales.csv"
    bad.write_text("sale_id,customer_name,channel\n1,x,seo\n", encoding="utf-8")
    try:
        lg.read_csv(bad, ["sale_id", "channel"])
    except ValueError as exc:
        assert "customer details" in str(exc)
    else:
        raise AssertionError("a feed with a name column must be refused")
    ok = tmp_path / "ok.csv"
    ok.write_text("sale_id,channel\n1,seo\n", encoding="utf-8")
    assert lg.read_csv(ok, ["sale_id", "channel"]) == [{"sale_id": "1", "channel": "seo"}]


def test_ledger_workbook_is_written(tmp_path):
    out = tmp_path / "ledger.xlsx"
    assert lg._demo(out) == 0 and out.stat().st_size > 1000


# ---- Codex round 1 on PR 672: invalid data must never permit spend ----
def test_a_non_finite_product_cost_pauses_the_product():
    v = ev(led=ledger(), perf={7: {"cost": float("nan")}, 8: {"cost": 1.0}})
    assert v["paused_store_ids"] == ["7"]


def test_negative_spend_is_unknown_not_a_credit():
    led = ledger(accounts={G: {"spend_total_eur": 120, "spend_today_eur": 1}, M: {"spend_total_eur": -1000, "spend_today_eur": 0}})
    v = t.evaluate(CFG, led, 120, {}, NOW)
    assert any(r.startswith("spend_unknown") for r in v["global_halt"]) and G in v["halted_accounts"]
    assert t.evaluate(CFG, ledger(), -5, {}, NOW)["global_halt"]


def test_ledger_ignores_a_repeated_sale_id():
    sales = [_sale(1, "google_ads", 1000, 100), _sale(1, "google_ads", 1000, 100)]
    s = lg.summarize(sales, [], FX, RATE_DATE)
    assert s["total"]["sales"] == 1 and s["margin_allowance_gbp"] == 10.0 and any("duplicate" in p for p in s["problems"])
    led = lg.engine_ledger(sales, {}, {}, NOW.isoformat())
    assert len(led["returns"]) == 1


def test_ledger_ignores_a_repeated_expense_id():
    s = lg.summarize([], [_exp(1, "google_ads", 50), _exp(1, "google_ads", 50)], FX, RATE_DATE)
    assert s["seed_spent_gbp"] == 50.0 and any("duplicate" in p for p in s["problems"])


def test_ledger_invalid_exchange_rate_is_not_treated_as_a_pass():
    for bad in (float("nan"), 0, -1):
        s = lg.summarize([], [_exp(1, "google_ads", 1000)], bad)
        assert s["seed_gbp"] is None and any("needs the dated exchange rate" in p for p in s["problems"]), bad


# ---- R22 (2 Dec 2026): brand exact-match on Google only ----
def test_r22_defaults_clear_only_the_google_brand_campaign():
    v = t.evaluate(R22, ledger(), 10, {}, NOW)
    assert v["scope"] == "brand_exact_only" and v["brand_exact_terms"] == ["envision connect", "envision-connect", "envisionconnect"]
    assert v["brand_exact_allowed"] is True and v["generic_search_allowed"] is False
    assert v["halted_accounts"] == [M] and any(r.startswith("not_cleared") for r in v["accounts"][M]["reasons"])
    assert v["daily_cap_eur"] == 5.0


def test_r22_no_generic_or_product_ad_is_included_and_meta_is_emptied():
    v = t.evaluate(R22, ledger(), 10, {}, NOW)
    ds = [{"include": True, "store_id": "1"}, {"include": True, "store_id": "2"}]
    assert t.apply_to_decisions(ds, v) == 2 and [d["include"] for d in ds] == [False, False]
    assert any("R22" in r for r in ds[0]["reasons"]) and t.meta_halted(v) is True


def test_r22_a_term_that_is_not_the_store_name_halts_everything():
    for bad in (["envision connect toner"], ["envision connect", "hp toner"], [], "envision connect", [7]):
        v = t.evaluate({**R22, "brand_exact_terms": bad}, ledger(), 10, {}, NOW)
        assert any(r.startswith("config_error") for r in v["global_halt"]), bad
        assert v["brand_exact_allowed"] is False and v["generic_search_allowed"] is False and G in v["halted_accounts"]


def test_r22_brand_variants_that_are_the_store_name_are_accepted():
    v = t.evaluate({**R22, "brand_exact_terms": ["Envision Connect", "envision-connect", "envisionconnect"]}, ledger(), 10, {}, NOW)
    assert v["brand_exact_allowed"] is True and v["global_halt"] == []


def test_r22_generic_clearance_needs_a_real_boolean():
    for bad in (1, 1.0, "yes", "true", [1]):
        v = t.evaluate({**R22, "generic_search_cleared": bad, "cleared_accounts": [G, M]}, ledger(), 10, {}, NOW)
        assert any(r.startswith("config_error") for r in v["global_halt"]), bad
        assert v["generic_search_allowed"] is False and t.meta_halted(v) is True
    ok = t.evaluate({**R22, "generic_search_cleared": True, "cleared_accounts": [G, M]}, ledger(), 10, {}, NOW)
    assert ok["generic_search_allowed"] is True and t.meta_halted(ok) is False


# ---- founder summary sheet (Master Controller 2 Dec): history, then every channel at zero until armed ----
def test_founder_rows_show_history_then_every_channel_with_no_spend():
    sales = [_sale(1, "direct", 1000, 110), _sale(2, "direct", 500, 50, paid="0")]
    s = lg.summarize(sales, [], None)
    rows = lg.founder_rows(s, "note")
    flat = [r for r in rows if r]
    assert ["sales counted", 1] in flat and ["net margin GBP", 110.0] in flat
    assert ["not counted yet (unpaid)", 1, "revenue GBP", 500.0, "margin GBP", 50.0] in flat
    names = [r[0] for r in flat if r[0] in lg.CHANNELS]
    assert names == list(lg.CHANNELS)                                                   # every channel is listed
    assert all(r[1] == 0.0 and r[4] == "no spend" for r in flat if r[0] in lg.CHANNELS and r[0] != "direct")


def test_founder_sheet_is_first_and_a_breach_is_printed(tmp_path):
    sales = [_sale(1, "google_ads", 1000, 100)]
    exp = [_exp(1, "google_ads", 50, funded="margin")]
    s = lg.summarize(sales, exp, FX, RATE_DATE)
    out = tmp_path / "l.xlsx"
    lg.write_workbook(out, sales, exp, s)
    from openpyxl import load_workbook
    wb = load_workbook(out)
    assert wb.sheetnames[0] == "Founder" and "Summary" in wb.sheetnames
    text = " ".join(str(c.value) for row in wb["Founder"].iter_rows() for c in row if c.value is not None)
    assert "google_ads" in text and "seed EUR" in text


def test_build_cli_reads_the_feeds_and_refuses_a_personal_column(tmp_path):
    import csv as _csv
    sc, ec = tmp_path / "s.csv", tmp_path / "e.csv"
    with open(sc, "w", newline="", encoding="utf-8") as f:
        w = _csv.DictWriter(f, fieldnames=lg.SALE_FIELDS)
        w.writeheader()
        w.writerow(_sale(1, "direct", 1000, 110))
    with open(ec, "w", newline="", encoding="utf-8") as f:
        _csv.DictWriter(f, fieldnames=lg.EXPENSE_FIELDS).writeheader()
    assert lg._build(sc, ec, tmp_path / "o.xlsx", None, "history") == 0 and (tmp_path / "o.xlsx").exists()
    with open(sc, "w", newline="", encoding="utf-8") as f:
        f.write("sale_id,email\n1,a@b.c\n")
    import pytest
    with pytest.raises(Exception):
        lg._build(sc, ec, tmp_path / "o2.xlsx", None, "")



# ---- Currency (2 Dec 2026): the Ads account bills in EUR; every limit is EUR against EUR ----
def test_the_pre_seed_spend_defaults_to_nothing_and_must_fit_inside_the_seed():
    assert t.DEFAULTS["committed_pre_seed_eur"] == 0.0 and ev()["seed_left_eur"] == 500.0
    assert any(r.startswith("config_error") for r in ev(cfg={**CFG, "committed_pre_seed_eur": 501})["global_halt"])


def _exp_eur(n, channel, eur, funded="seed", pre_seed="0"):
    return {"expense_id": f"E{n}", "date": "2026-11-30", "channel": channel, "campaign": "c", "category": "ads", "amount_gbp": "", "amount_eur": str(eur),
            "funded_by": funded, "account": "google_envision", "note": "", "pre_seed": pre_seed}


def test_ledger_counts_the_seed_in_eur_so_no_rate_is_needed_for_it():
    s = lg.summarize([], [_exp_eur(1, "google_ads", 8.75, pre_seed="1")], None, None)
    assert (s["seed_spent_eur"], s["seed_left_eur"], s["pre_seed_eur"], s["pre_seed_attributed_margin_gbp"]) == (8.75, 491.25, 8.75, 0.0)
    assert s["seed_gbp"] is None and any("left out of the GBP figures" in p for p in s["problems"]) and s["breaches"] == []
    assert s["total"]["expense_eur"] == 8.75 and s["total"]["expense_gbp"] == 0


def test_ledger_converts_eur_to_gbp_only_with_a_dated_rate_and_records_it():
    s = lg.summarize([], [_exp_eur(1, "google_ads", 8.75, pre_seed="1")], FX, RATE_DATE)
    assert s["total"]["expense_gbp"] == 7.44 and s["gbp_per_eur_date"] == RATE_DATE and s["seed_left_eur"] == 491.25
    undated = lg.summarize([], [_exp_eur(1, "google_ads", 8.75)], FX, None)
    assert undated["gbp_per_eur"] is None and any("no valid date" in p for p in undated["problems"])


def test_ledger_eur_seed_overspend_is_a_breach_whatever_the_rate():
    s = lg.summarize([], [_exp_eur(1, "google_ads", 500.01)], None, None)
    assert any("seed overspent" in b for b in s["breaches"])


def test_founder_sheet_shows_the_pre_seed_spend_with_zero_attributed_margin():
    s = lg.summarize([], [_exp_eur(1, "google_ads", 8.75, pre_seed="1")], FX, RATE_DATE)
    rows = [" ".join(str(c) for c in r) for r in lg.founder_rows(s)]
    assert any("pre-seed spend EUR" in r and "8.75" in r and "attributed margin GBP 0.0" in r for r in rows)
    assert any("seed left EUR 491.25" in r for r in rows) and any(RATE_DATE in r for r in rows)


# ---- Codex round 1 (2 Dec 2026): future FX date, committed spend in the ledger, non-overlapping spend window ----
def test_committed_spend_needs_the_day_it_covers():
    bad = {k: v for k, v in CFG.items() if k != "committed_through"}
    assert any(r.startswith("config_error") for r in ev(cfg={**bad, "committed_pre_seed_eur": 8.75})["global_halt"])
    assert any(r.startswith("config_error") for r in ev(cfg={**bad, "committed_pre_seed_eur": 8.75, "committed_through": "soon"})["global_halt"])


def test_the_ledger_carries_the_committed_spend_when_no_feed_row_does():
    from scripts.marketing import ledger as L
    s = L.summarize([], [], 0.85, "2026-12-01", 8.75)
    assert s["pre_seed_eur"] == 8.75 and s["seed_left_eur"] == 491.25 and s["pre_seed_attributed_margin_gbp"] == 0.0 and not s["problems"]
    assert "before the pilot EUR 8.75" in " ".join(L.headline(s))


def test_the_ledger_counts_committed_spend_once_when_a_feed_row_carries_it():
    from scripts.marketing import ledger as L
    row = {"expense_id": "PRESEED", "date": "2026-12-01", "channel": "google_ads", "campaign": "G1", "category": "ads", "amount_gbp": "",
           "amount_eur": "8.75", "funded_by": "seed", "account": "google_envision", "note": "", "pre_seed": "1"}
    s = L.summarize([], [row], 0.85, "2026-12-01", 8.75)
    assert s["pre_seed_eur"] == 8.75 and s["seed_left_eur"] == 491.25 and not s["problems"]
    odd = L.summarize([], [{**row, "amount_eur": "5"}], 0.85, "2026-12-01", 8.75)      # disagreement: the larger counts, a problem is listed
    assert odd["pre_seed_eur"] == 8.75 and odd["seed_left_eur"] == 491.25 and any("disagree" in p for p in odd["problems"])


def test_google_spend_window_must_start_after_the_committed_period():
    import importlib
    eng = importlib.import_module("scripts.t2x_envision.launch48h.dynamic.ads_engine")

    class Svc:
        def __init__(self, ws):
            self.ws = ws
        def spreadsheets(self): return self
        def values(self): return self
        def get(self, **kw): return self
        def execute(self, **kw):
            head = ["store_id", "clicks", "cost", "conversions", "avg_cpc", "impressions", "status", "updated", "campaign", "window_start"]
            return {"values": [head, ["1", "1", "1", "0", "1", "5", "ENABLED", "2026-12-20 12:00", "c", self.ws]]}
    now = datetime(2026, 12, 20, 12, 30, tzinfo=timezone.utc)
    assert eng.read_perf_checked(Svc("20261202"), "x", now, "2026-12-01")[1] is None
    for ws in ("20261126", "20261201", "20261203", "", "soon"):   # 20261203 = a future/truncated window that would drop accrued spend (Codex FINAL P2)
        assert "counted twice" in (eng.read_perf_checked(Svc(ws), "x", now, "2026-12-01")[1] or ""), ws
    assert eng.read_perf_checked(Svc("20261126"), "x", now, None)[1] is None          # no committed spend: no overlap to guard


def test_a_malformed_or_empty_performance_snapshot_is_unknown_spend_not_zero():
    """Codex FINAL P1: a header followed only by garbage must not read as known zero spend."""
    from datetime import datetime, timezone
    import ads_engine as eng
    head = ["store_id", "clicks", "cost", "conversions", "avg_cpc", "impressions", "status", "updated", "campaign", "window_start"]

    class Svc:
        def __init__(self, rows): self.rows = rows
        def spreadsheets(self): return self
        def values(self): return self
        def get(self, **kw): return self
        def execute(self, **kw): return {"values": [head] + self.rows}
    now = datetime(2026, 12, 20, 12, 30, tzinfo=timezone.utc)
    good = ["0", "1", "1", "0", "1", "5", "PAUSED", "2026-12-20 12:00", "BRAND", "20261202"]
    assert eng.read_perf_checked(Svc([good]), "x", now, "2026-12-01")[1] is None
    for rows in ([["garbage"]], [[]], [good, ["garbage"]]):
        assert eng.read_perf_checked(Svc(rows), "x", now, "2026-12-01")[1], rows


# ---- Controller 2 Dec 2026: the brand campaign's EUR 15 pause reads the CRM's qualified enquiries, never Google's conversions
def _brand(cost, q=None, led=None, cfg=R22):
    perf = {0: {"store_id": "0", "cost": cost, "conversions": 7.0, "clicks": 10, "impressions": 100}}   # 7 Google 'conversions': ignored
    led = led if led is not None else ledger(qualified=({"brand": q} if q is not None else {}))
    return ev(cfg, led, cost, perf)["brand"]


def test_an_unreadable_brand_cost_pauses_and_the_brand_row_is_not_a_product():
    perf = {0: {"store_id": "0", "cost": "unreadable"}}
    r = ev(R22, ledger(), 10, perf)
    assert r["brand"]["pause"] is True and "0" not in r["paused_store_ids"]


def test_nothing_brand_is_paused_while_unarmed():
    unarmed = {k: v for k, v in R22.items() if k != "tranche_start_utc"}
    assert _brand(99, cfg=unarmed)["pause"] is False       # the not-armed halt already stops everything


# ---- the CRM job's qualified_brand.json: strict, fail closed
def _qfile(tmp_path, **over):
    rec = {"updated_utc": (NOW - timedelta(minutes=20)).isoformat().replace("+00:00", "Z"), "since_utc": (NOW - timedelta(days=3)).isoformat().replace("+00:00", "Z"),   # = the R22 tranche start
           "brand": 2, "utm_campaign": "g3-brand-exact", "rule_version": "v1"}
    rec.update(over)
    _qfile.n = getattr(_qfile, "n", 0) + 1
    f = tmp_path / f"qualified_brand_{_qfile.n}.json"   # one file per case: the cases dict is built before any is read
    f.write_text(json.dumps({k: v for k, v in rec.items() if v is not ...}), encoding="utf-8")
    return f


def test_the_engine_reads_qualified_brand_json_next_to_itself():
    src = (Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic" / "ads_engine.py").read_text(encoding="utf-8")
    assert 'load_qualified_brand(HERE / "qualified_brand.json"' in src and "crm_brand=" in src


# ---- Codex round 2 on PR 750: window, naive stamps, tranche-2 total, strict totals and per-store counts
def test_a_future_window_or_naive_timestamp_is_not_trusted(tmp_path):
    iso = lambda d: d.isoformat().replace("+00:00", "Z")   # noqa: E731
    cases = {
        "future since": _qfile(tmp_path, since_utc=iso(NOW + timedelta(days=1))),
        "naive updated": _qfile(tmp_path, updated_utc=(NOW - timedelta(minutes=20)).replace(tzinfo=None).isoformat()),
        "naive since": _qfile(tmp_path, since_utc=(NOW - timedelta(days=1)).replace(tzinfo=None).isoformat()),
        "numeric stamp": _qfile(tmp_path, updated_utc=1764700000),
    }
    for name, f in cases.items():
        q = t.load_qualified_brand(f, NOW)
        assert q["count"] == 0 and q["fresh"] is False, name


def test_the_record_needs_rule_version_v1_and_must_not_predate_its_own_window(tmp_path):
    iso = lambda d: d.isoformat().replace("+00:00", "Z")   # noqa: E731
    for name, f in {"no version": _qfile(tmp_path, rule_version=...), "v2": _qfile(tmp_path, rule_version="v2"), "number": _qfile(tmp_path, rule_version=1),
                    "updated before since": _qfile(tmp_path, updated_utc=iso(NOW - timedelta(days=3, minutes=1)), since_utc=iso(NOW - timedelta(days=3)))}.items():
        q = t.load_qualified_brand(f, NOW)
        assert q["fresh"] is False and q["count"] == 0, name
    # updated exactly at the window start is fine only if it is not older than the 3 h freshness bound: here it is stale, so also unknown
    assert t.load_qualified_brand(_qfile(tmp_path, rule_version="v1"), NOW)["fresh"] is True


def test_editor_builder_emits_only_product_campaigns(tmp_path, monkeypatch):
    import csv
    import re
    import runpy
    from types import ModuleType, SimpleNamespace

    head = ["include", "campaign", "ad_group", "final_url", "max_cpc", "keywords", "headlines", "descriptions"]
    values = [head] + [["TRUE", campaign, campaign + " product", "https://example.com/", "0.50",
                        '[product]|"trade product"', "Trade Product", "Ask for a quote."]
                       for campaign in ("G1", "G2", "G3")]

    class Sheets:
        def spreadsheets(self): return self
        def values(self): return self
        def get(self, **kwargs):
            assert kwargs == {"spreadsheetId": "stub-sheet", "range": "google_control"}
            return self
        def execute(self): return {"values": values}

    engine = ModuleType("ads_engine")
    engine.load_cfg = lambda: {"spreadsheet_id": "stub-sheet"}
    engine.moq_sync = SimpleNamespace(moq_load_env=lambda: None)
    engine.sheets = Sheets
    monkeypatch.setitem(sys.modules, "ads_engine", engine)
    out = tmp_path / "editor.csv"
    monkeypatch.setattr(sys, "argv", ["build_editor_from_control.py", str(out)])
    monkeypatch.syspath_prepend(str(DYN))  # restore the builder's sys.path mutation after the test
    runpy.run_path(str(DYN.parent / "build_editor_from_control.py"), run_name="__main__")

    with out.open(newline="", encoding="utf-8-sig") as stream:
        campaigns = {row["Campaign"] for row in csv.DictReader(stream)}
    controller = (DYN / "google_ads_script.js").read_text(encoding="utf-8")
    brand = re.search(r'\bBRAND\s*=\s*\{\s*name\s*:\s*[\'"]([^\'"]+)[\'"]', controller)
    assert brand is not None, "controller BRAND.name must be parsed"
    assert campaigns == {"G1 Trade IT & print", "G2 Wholesale beauty & fragrance"}
    assert not any(name.startswith("G3") for name in campaigns)
    assert brand.group(1) not in campaigns
