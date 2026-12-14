"""pricing_engine.py and its wiring into set_prices: the never-lose floor, order costs, the supplier band, statistical headroom,
Keepa signals, shadow demand pricing. Pure, no network."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import pricing_engine as pe  # noqa: E402
import set_prices as sp  # noqa: E402

NOW = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)


def linear_quotes(base="21", per_unit="0.60"):
    return lambda qs: {q: D(base) + D(per_unit) * q for q in qs}


def offer(name, cost, stock, country="DE", **extra):
    return {"name": name, "country": country, "currency": "EUR", "price": str(cost), "price_gbp": str(cost), "fx": "1",
            "stock": stock, "observed_utc": "", "source": "itscope_api", **extra}


def item(offers, amazon="300.00", **extra):
    return {"ean13": "0730143315555", "sku": "TEST-1", "asin": None, "store_id": 1, "problems": [], "offers": offers,
            "supplier": offers[0], "amazon": {"price_inc_vat": amazon, "source": "keepa_live", "age_days": 0}, **extra}


# ------------------------------------------------------------------------------------------------ cost rule ----

def test_cost_rule_is_the_real_price_with_import_vat_on_it():
    # founder 2026-11-23: shown supplier prices are inflated; real price = shown x 0.60 (EU), x 0.90 (UK); import VAT on the real price
    eu, uk = sp.cost_basis("DE"), sp.cost_basis("GB")
    assert eu["factor"] == sp.get_factor("real_price_factor_eu") and eu["vat"] == D("0.20") and eu["import"] is True
    assert uk["factor"] == sp.get_factor("uk_price_factor") and uk["vat"] == D("0.20") and uk["import"] is False
    econ = sp.unit_economics(D("100"), D("150"), D("10"), eu)
    # Sale less landed cost, the flat-rate VAT share, freight, fees and reserve.
    # PR 957 (founder ruling 2026-12-12): EU import VAT on Buy x VD (VD = 1 here), not on the factored cost
    assert econ["real"] == D(100) * sp.REAL_PRICE_FACTOR and econ["import_price"] == D(100) * sp.REAL_PRICE_FACTOR + D(100) * D("0.2")
    assert econ["order_costs"] == D("3.00") + D("5.00")
    assert econ["net_gp_unit"] == D(150) * (1 - sp.FLAT_RATE_VAT) - (D(100) * sp.REAL_PRICE_FACTOR + D(20)) - D(12) - D(8)


def test_the_real_price_factor_is_compulsory(monkeypatch):
    assert sp.real_price_factor_problem() is None
    for bad in ("1", "0.80", "0"):
        monkeypatch.setattr(sp, "REAL_PRICE_FACTOR", D(bad))
        assert sp.real_price_factor_problem()
        import pytest
        with pytest.raises(SystemExit):
            sp.price_product(item([offer("a", 150, 500)]), linear_quotes())
    monkeypatch.setattr(sp, "REAL_PRICE_FACTOR", sp.MAX_REAL_PRICE_FACTOR / 2)          # "0.60 or a lower number"
    assert sp.real_price_factor_problem() is None


def test_order_costs_are_fee_on_the_inclusive_price_and_reserve_on_the_ex_vat_price():
    assert pe.order_costs(D("120")) == D("0.02") * D("120") + D("0.04") * D("100")


# ------------------------------------------------------------------------------------------------ floor ----

def test_handling_is_five_pounds_an_order():
    assert pe.HANDLING_PER_ORDER == D("5")                            # founder 2026-11-24


def test_floor_needs_five_percent_after_handling():
    shelf_ex = D("100")
    assert pe.floor_ok(D("5") + D("5") / 10, 10, shelf_ex)            # exactly 5% after GBP 0.50 handling per unit
    assert not pe.floor_ok(D("5") + D("5") / 10 - D("0.01"), 10, shelf_ex)
    assert not pe.floor_ok(D("50"), 0, shelf_ex)


def test_price_for_margin_inverts_the_net_formula():
    unit_cost = D("120")
    p = pe.price_inc_for_margin(unit_cost, D("0.05"))
    net = p - pe.FLAT_RATE_VAT * p - pe.order_costs(p) - unit_cost
    assert net >= D("0.05") * p / D("1.2") - D("0.01")
    assert net - D("0.05") * p / D("1.2") < D("0.05")


def test_a_product_that_cannot_clear_the_floor_under_the_amazon_cap_is_held():
    # shown 320 -> real 240 + 20% import VAT = 288 against a 300 Amazon price: no quantity can be profitable
    row = sp.price_product(item([offer("a", 440, 500)]), linear_quotes())
    assert row["verdict"] == "hold"


def test_every_priced_row_clears_the_never_lose_floor():
    row = sp.price_product(item([offer("a", 150, 500)]), linear_quotes())
    assert row["verdict"] == "price"
    net, moq, shelf_ex = D(row["margin_unit"]), int(row["moq"]), D(row["shelf_ex"])
    assert pe.floor_ok(net, moq, shelf_ex)
    assert abs(D(row["margin_total"]) - (net * moq - pe.HANDLING_PER_ORDER)) <= D("0.005") * moq   # margin_unit is rounded
    assert D(row["margin_total"]) > 0                                # no fixed GBP 250 any more: profitable at the MOQ is the rule
    assert row["moq_rule"] == "optimise" and row["optimiser"]["candidates_clearing_floor"] >= 1


# ------------------------------------------------------------------------------------------------ band ----

def test_band_pools_offers_within_two_percent_and_prices_on_the_highest_cost():
    offers = [offer("a", 150, 8), offer("b", 151, 30), offer("c", 152.9, 12), offer("d", 160, 400)]
    cands = [o for o in sp.candidate_offers(item(offers)) if not sp.offer_problem(o)]
    band = pe.build_band(cands)
    assert band["band_size"] == 3                                   # d is 6.7% dearer: not pooled
    assert band["cost"] == D("152.9") and band["stock"] == 30 and band["display_stock"] == 30 and band["max_order_qty"] == 30


def test_band_never_pools_qogita_or_offers_with_a_minimum_order_value():
    offers = [offer("a", 150, 8), offer("b", 151, 30, mov_gbp="500")]
    cands = [o for o in sp.candidate_offers(item(offers)) if not sp.offer_problem(o)]
    assert pe.build_band(cands) is None


def test_priced_band_publishes_the_pooled_stock_and_a_per_order_maximum():
    offers = [offer("a", 150, 8), offer("b", 151, 30), offer("c", 152, 12)]
    row = sp.price_product(item(offers), linear_quotes())
    assert row["verdict"] == "price"
    assert row["supplier_choice"]["chosen"]["name"].startswith("supplier band")
    assert row["stock"] == 30 and row["max_order_qty"] == 30            # the largest single supplier (Codex full QA P1)
    assert row["workings"]["supplier_gbp"] == "152"                 # priced on the band's highest cost
    upd = sp.store_update(row, with_moq=True)
    meta = {m["key"]: m["value"] for m in upd["meta_data"]}
    assert meta[sp.MAX_ORDER_KEY] == "30"
    assert upd["stock_quantity"] == min(30, sp.STOCK_CAP_MOQS * int(row["moq"]))
    sp.assert_price_only({"update": [upd]})


def test_when_the_cheapest_supplier_cannot_cover_the_moq_the_next_offer_is_used():
    offers = [offer("a", 150, 2), offer("b", 170, 400)]               # 13% apart: no band
    row = sp.price_product(item(offers), linear_quotes())
    assert row["verdict"] == "price" and row["supplier_choice"]["chosen"]["name"] == "b"


# ------------------------------------------------------------------------------------------------ headroom & signals ----

def _record(prices, start=NOW - timedelta(days=95)):
    csv18 = []
    for i, p in enumerate(prices):
        t = start + timedelta(days=i)
        csv18 += [int((t - pe.KEEPA_EPOCH).total_seconds() // 60), int(p), 0]
    current = [-1] * 36
    current[3], current[11] = 1500, 12
    return {"csv": [None] * 18 + [csv18], "stats": {"current": current, "salesRankDrops30": 40, "salesRankDrops90": 90},
            "monthlySold": 50}


def test_signals_read_rank_offers_demand_and_volatility():
    flat = _record([20000] * 96)
    sig = pe.amazon_signals(flat, NOW)
    assert sig["sales_rank"] == 1500 and sig["offers_new"] == 12 and sig["units_30d"] == 50.0
    assert sig["sigma_daily"] == 0.0
    assert pe.headroom(D("200"), sig["sigma_daily"]) == pe.HEADROOM_MIN


def test_headroom_grows_with_volatility_and_is_capped():
    swing = _record([20000 if i % 2 else 21000 for i in range(96)])
    sig = pe.amazon_signals(swing, NOW)
    h = pe.headroom(D("200"), sig["sigma_daily"])
    assert h > pe.HEADROOM_MIN
    assert pe.headroom(D("200"), 5.0) == D("6.00")                   # 3% of 200


def test_no_keepa_record_gives_no_signals_and_the_old_headroom():
    assert pe.amazon_signals(None, NOW) == {}
    assert pe.headroom(D("200"), None) == pe.HEADROOM_MIN


# ------------------------------------------------------------------------------------------------ demand (shadow) ----

def test_segments_follow_competition_and_supply_depth():
    assert pe.segment({"offers_new": 1}, 6, 100)[0] == "scarce"
    assert pe.segment({"offers_new": 20}, 2, 100)[0] == "scarce"
    assert pe.segment({"offers_new": 20}, 8, 100)[0] == "commodity"
    assert pe.segment({"offers_new": 6}, 8, 100)[0] == "standard"


def test_demand_price_is_inside_floor_and_cap_and_not_applied():
    out = pe.demand_price({"offers_new": 20, "units_30d": 30}, 8, 200, D("100"), D("105"), D("140"))
    assert out["segment"] == "commodity" and out["applied"] is False
    assert D("105") <= D(out["price_inc_recommended"]) <= D("140")


def test_scarcity_price_needs_our_own_demand():
    base = pe.demand_price({"offers_new": 6}, 4, 10, D("100"), None, D("200"))
    assert base["price_inc_scarcity"] is None
    hot = pe.demand_price({"offers_new": 6}, 4, 10, D("100"), None, D("200"), our_weekly_demand=20)
    assert hot["price_inc_scarcity"] is not None and D(hot["price_inc_scarcity"]) > D(hot["price_inc_lerner"])


def test_plan_rows_carry_the_engine_record():
    row = sp.price_product(item([offer("a", 150, 500)], signals={"offers_new": 20, "units_30d": 30, "sigma_daily": 0.02}), linear_quotes())
    eng = row["engine"]
    assert D(eng["headroom"]) >= pe.HEADROOM_MIN and eng["demand"]["applied"] is False and eng["signals"]["offers_new"] == 20


# ------------------------------------------------------------------------------------------------ Codex R1 ----

def test_the_daily_check_holds_an_unproven_moq_that_loses_money_after_handling():
    import set_prices_check as spc
    pick = {"cost": D("78"), "basis": sp.cost_basis("GB"), "stock": 10, "offer": {}}
    # GBP 70 UK cost (+20% VAT = 84) against a GBP 100 sale, MOQ 1: a few pounds a unit before handling, below the floor after GBP 5
    problem = spc.floor_problem(pick, [pick], D("100"), None, D("0"), 1, D("200"), D("0"), proven=False)
    assert problem and "net after handling" in problem


def test_the_recheck_margin_rule_enforces_the_five_percent_floor_even_at_gbp_250():
    # GBP 3 a unit x 100 = GBP 300 (passes GBP 250) but GBP 2.95 a unit after handling is 2.95% of a GBP 100 shelf price
    assert sp.margin_rule_problem(D("3"), 100, D("100"), short=False) is not None
    assert sp.margin_rule_problem(D("8"), 100, D("100"), short=False) is None


def test_a_priced_write_without_the_moq_carries_its_proven_maximum_or_none():
    upd = sp.store_update({"store_id": 7, "verdict": "price", "price_ex": "92.00", "ship_unit_ex": "1.50", "stock": 40})
    assert {"key": sp.MAX_ORDER_KEY, "value": ""} in upd["meta_data"]
    sp.assert_price_only({"update": [upd]})
    proven = sp.store_update({"store_id": 7, "verdict": "price", "price_ex": "92.00", "ship_unit_ex": "1.50", "stock": 40, "max_order_qty": 15})
    assert {"key": sp.MAX_ORDER_KEY, "value": "15"} in proven["meta_data"]          # Codex full QA R2-BIZ-01: a daily re-price keeps it
    sp.assert_price_only({"update": [proven]})
    bad = dict(upd, meta_data=[m if m["key"] != sp.MAX_ORDER_KEY else {"key": sp.MAX_ORDER_KEY, "value": "3.5"} for m in upd["meta_data"]])
    import pytest
    with pytest.raises(SystemExit):
        sp.assert_price_only({"update": [bad]})


def test_the_fifty_pence_minimum_wins_over_the_three_percent_cap():
    assert pe.headroom(D("15"), 5.0) == pe.HEADROOM_MIN


# ------------------------------------------------------------------------------------------------ optimiser ----

def test_conversion_rises_with_the_discount_and_demand_falls_with_the_moq():
    prior = pe.DEMAND_PRIORS["standard"]
    assert pe.conversion(0.10, prior) > pe.conversion(0.02, prior)
    p1, u1 = pe.demand_tail(1, 100.0, prior, None)
    p20, u20 = pe.demand_tail(20, 100.0, prior, None)
    assert p1 > p20 and u1 > u20
    p_cap, u_cap = pe.demand_tail(1, 100.0, prior, 5)
    assert u_cap <= 5 * p_cap + 1e-9 and u_cap < u1


def test_the_optimiser_picks_its_own_discount_and_moq_and_never_breaks_the_floor():
    row = sp.price_product(item([offer("a", 150, 500)], amazon="300.00"), linear_quotes())
    assert row["verdict"] == "price"
    opt = row["optimiser"]
    assert D(opt["discount"]) >= 0 and D(row["shelf_inc"]) <= D("300.00")
    assert row["moq"] in [q for q in pe.MOQ_GRID] and D(row["shelf_inc"]) <= D("300.00")
    assert pe.floor_ok(D(row["margin_unit"]), int(row["moq"]), D(row["shelf_ex"]))


def test_a_cost_close_to_amazon_is_held_even_at_amazon_parity():
    row = sp.price_product(item([offer("a", 430, 500)], amazon="300.00"), linear_quotes())   # real 225
    assert row["verdict"] == "hold" and "floor" in row["reason"]


def test_the_optimiser_respects_the_supplier_minimum_order_value():
    row = sp.price_product(item([offer("a", 100, 500, mov_gbp="1000")], amazon="300.00"), linear_quotes())
    assert row["verdict"] == "price" and D("100") * int(row["moq"]) >= D("1000")


def test_recheck_in_optimise_mode_needs_only_the_never_lose_floor():
    assert sp.PRICING_MODE == "optimise"
    assert sp.margin_rule_problem(D("20"), 2, D("100"), short=False) is None          # GBP 25 an order: fine, no GBP 250 rule
    assert sp.margin_rule_problem(D("10"), 1, D("100"), short=False) is None          # exactly 5% after GBP 5 handling
    assert sp.margin_rule_problem(D("9.99"), 1, D("100"), short=False) is not None    # below 5% after GBP 5 handling


def test_a_hopeless_offer_spends_no_dhl_quote():
    asked = []

    def quotes(qs):
        asked.extend(qs)
        return {q: D("21") + D("0.60") * q for q in qs}

    row = sp.price_product(item([offer("a", 500, 500)], amazon="300.00"), quotes)   # real 262.50
    assert row["verdict"] == "hold" and asked == []


# ------------------------------------------------------------------------------------------------------------ Codex optimiser R1 ----

def test_band_value_uses_the_cheapest_member_that_can_fill_the_order_alone():
    offers = [offer("a", 150, 8), offer("b", 151, 30), offer("c", 152, 12)]
    band = pe.build_band([o for o in sp.candidate_offers(item(offers)) if not sp.offer_problem(o)])
    assert pe.band_cost_for(band, 5) == D("150") and pe.band_cost_for(band, 10) == D("151") and pe.band_cost_for(band, 31) == D("152")
    assert pe.band_cost_for({"cost": D("1")}, 3) is None


def test_a_missing_quote_on_one_offer_does_not_stop_the_next():
    def quotes(qs):
        return {q: (None if q == 1 else D("21") + D("0.60") * q) for q in qs}

    row = sp.price_product(item([offer("a", 150, 1), offer("b", 170, 400)]), quotes)
    assert row["verdict"] == "price" and row["supplier_choice"]["chosen"]["name"] == "b"


def test_the_hourly_keep_never_keeps_a_price_above_amazon():
    row = {"usable_offers": [{"cost": "50", "location": "UK", "stock": 100}], "current_price_ex_ship": "100.00",
           "current_ship_unit_ex": "1.00", "current_moq": 5, "current_ex": "101.00", "current_sale_ex": "", "amazon_inc": "110.00"}
    problem, _ = sp.keep_check(row)
    assert problem == "the current shelf price is above the Amazon ceiling"


def test_apply_and_check_refuse_without_the_compulsory_factor(monkeypatch):
    import argparse
    import set_prices_check as spc
    monkeypatch.setattr(sp, "REAL_PRICE_FACTOR", D("1"))
    applied, code = sp.run_apply(argparse.Namespace(plan="unused.json", stamp="x", keep_transient_holds=True))
    assert code == 2 and applied["refused"]
    checked, code = spc.run_check(argparse.Namespace())
    assert code == 2 and checked["refused"]


# ------------------------------------------------------------------------------------------------ Codex full QA (2026-11-23) ----

def _plan_file(tmp_path, rows):
    import json
    from datetime import datetime, timezone
    plan = {"step": "set_prices_plan", "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "feed": None,
            "rows": rows, "hash": sp.rows_hash(rows)}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    return path


def test_an_ordinary_apply_writes_the_moq_with_the_price(monkeypatch, tmp_path):
    import types
    row = sp.price_product(item([offer("a", 120, 500, country="GB")]), linear_quotes()) | {"store_id": 1, "sku": "A"}
    assert row["verdict"] == "price" and int(row["moq"]) >= 1
    sent = []
    monkeypatch.setattr(sp, "OUT", tmp_path)
    monkeypatch.setitem(sys.modules, "live_ops", types.SimpleNamespace(
        live_theme_sync=types.SimpleNamespace(client=lambda: types.SimpleNamespace(close=lambda: None)),
        backup_verified=lambda client, stamp, *a: True, purge=lambda client: {"verdict": "PASS"}))
    monkeypatch.setattr(sp, "write_store", lambda session, api, updates: (sent.extend(updates), [])[1])
    monkeypatch.setattr(sp.moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(sp, "write_sheet", lambda rows, stamp: {"rows": len(rows)})
    monkeypatch.setitem(sys.modules, "set_prices_db", types.SimpleNamespace(record=lambda rows, utc, src: {"table": "t", "written": 1}))
    sp.run_apply(types.SimpleNamespace(plan=str(_plan_file(tmp_path, [row])), stamp="s", keep_transient_holds=False))   # NOT hourly
    meta = {m["key"]: m["value"] for m in sent[0]["meta_data"]}
    assert meta["_wcmmq_min_qty"] == str(row["moq"]) and meta["ff_moq"] == str(row["moq"])


def _store_product(price_ex="100.00", ship="2.10", moq="1", sale=""):
    meta = [{"key": "ff_moq", "value": moq}, {"key": "_wcmmq_min_qty", "value": moq}, {"key": "_wcmmq_enable", "value": "yes"},
            {"key": "envision_enquiry_only", "value": ""}, {"key": "ff_price_ex_ship", "value": price_ex},
            {"key": "ff_ship_unit_ex", "value": ship}]
    return {"id": 1, "regular_price": str(D(price_ex) + D(ship)), "sale_price": sale, "meta_data": meta}


def test_the_daily_check_holds_a_price_that_loses_money_at_the_live_smaller_moq():
    import set_prices_check as spc
    row = {"sku": "A", "ean13": "0730143315555", "store_id": 1, "amazon_inc": "200.00"}
    fresh = item([offer("a", 70 / 0.90, 500, country="GB")], amazon="200.00")       # real UK cost GBP 70
    quotes = {10: D("21"), 1: D("21")} | {b: D("21") for b in spc.range_tops(_store_product(moq="1"))}
    out = spc.check_row(row, fresh, "10", "OK", _store_product(moq="1"), quotes, proven=True)   # authoritative 10, live MOQ 1
    assert out["action"] == "hold" and "never-lose floor" in out["reason"]


def test_the_daily_check_holds_a_live_sale_price():
    import set_prices_check as spc
    row = {"sku": "A", "ean13": "0730143315555", "store_id": 1, "amazon_inc": "200.00"}
    out = spc.check_row(row, item([offer("a", 70, 500, country="GB")], amazon="200.00"), "10", "OK",
                        _store_product(moq="10", sale="1.00"), {10: D("21")}, proven=True)
    assert out["action"] == "hold" and "sale price" in out["reason"]


def test_a_band_never_publishes_more_than_one_supplier_can_fill():
    # Codex: suppliers 62 / 23 / 10, a 62-unit order, then 33 - with summed stock (95) the second order could not be filled
    offers = [offer("a", 40, 62), offer("b", 40.3, 23), offer("c", 40.5, 10)]
    row = sp.price_product(item(offers, amazon="80.00"), linear_quotes())
    assert row["verdict"] == "price" and row["supplier_choice"]["chosen"]["name"].startswith("supplier band")
    assert row["stock"] == 62 and row["max_order_qty"] == 62


def test_every_supplier_minimum_order_value_binds_the_rechecks():
    cand = sp.as_candidate({"cost": "70", "location": "GB", "stock": 100, "mov_gbp": "1000"})
    assert not sp.qty_fits(cand, 1) and not sp.qty_fits(cand, 15)          # real price 66.50 x 15 = 997.50 < 1000
    assert sp.qty_fits(cand, 16)
    row = {"usable_offers": [{"cost": "70", "location": "GB", "stock": 100, "mov_gbp": "1000"}], "current_price_ex_ship": "100.00",
           "current_ship_unit_ex": "1.00", "current_moq": 1, "current_ex": "101.00", "current_sale_ex": "", "amazon_inc": "150.00"}
    problem, _ = sp.keep_check(row)
    assert problem and "minimum order value" in problem


def test_the_daily_check_treats_a_disabled_moq_as_none():
    import set_prices_check as spc
    row = {"sku": "A", "ean13": "0730143315555", "store_id": 1, "amazon_inc": "200.00"}
    prod = _store_product(moq="10")
    prod["meta_data"] = [m if m["key"] != "_wcmmq_enable" else {"key": "_wcmmq_enable", "value": "no"} for m in prod["meta_data"]]
    out = spc.check_row(row, item([offer("a", 70 / 0.90, 500, country="GB")], amazon="200.00"), "10", "OK", prod,
                        {10: D("21"), 1: D("21")}, proven=True)
    assert out["action"] == "hold"


def test_the_daily_check_holds_a_shelf_price_that_does_not_match_its_parts():
    import set_prices_check as spc
    row = {"sku": "A", "ean13": "0730143315555", "store_id": 1, "amazon_inc": "200.00"}
    prod = _store_product(moq="10")
    prod["regular_price"] = "300.00"                                          # parts say 100 + 2.10
    out = spc.check_row(row, item([offer("a", 70, 500, country="GB")], amazon="200.00"), "10", "OK", prod, {10: D("21")}, proven=True)
    assert out["action"] == "hold" and "recorded parts" in out["reason"]
