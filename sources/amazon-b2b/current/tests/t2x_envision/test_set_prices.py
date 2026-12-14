"""set_prices.py: pricing, MOQ search, allowance iteration, holds, rounding, the store allow-list, plan refusal, sheet cells. Pure, no network."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import moq_daily  # noqa: E402
import set_prices as sp  # noqa: E402
import set_prices_check as spc  # noqa: E402
import set_prices_quotes as spq  # noqa: E402

EU = sp.cost_basis("DE")
MAX_CLEAR = [{"key": "_wcmmq_max_qty", "value": ""}]   # a priced write without the MOQ meta clears any band maximum


@pytest.fixture(autouse=True)
def legacy_cost_rule(monkeypatch):
    """This module pins the MOQ / price / hold algorithm on the cost parameters it was written for (x0.60 EU, x0.90 UK, no order
    costs, no handling, no net floor, no supplier band). The founder's 2026-11-22 rule (actual supplier price, payment fee + reserve,
    handling, the 5% never-lose floor, the 2% band) is tested in test_pricing_engine.py."""
    monkeypatch.setattr(sp, "REAL_PRICE_FACTOR", sp.get_factor("real_price_factor_eu"))
    monkeypatch.setattr(sp, "UK_PRICE_FACTOR", sp.get_factor("uk_price_factor"))
    monkeypatch.setattr(sp.pe, "PAY_FEE_ON_INC", D(0))
    monkeypatch.setattr(sp.pe, "RESERVE_ON_EX", D(0))
    monkeypatch.setattr(sp.pe, "HANDLING_PER_ORDER", D(0))
    monkeypatch.setattr(sp.pe, "MIN_NET_PCT", D(0))
    monkeypatch.setattr(sp, "BAND_POOLING", False)
    monkeypatch.setattr(sp, "PRICING_MODE", "legacy")
    monkeypatch.setattr(sp, "UNDERCUT", D("0.10"))
    monkeypatch.setitem(globals(), "EU", sp.cost_basis("DE"))
NOW = datetime(2026, 11, 9, 12, 0, tzinfo=timezone.utc)

@pytest.fixture(autouse=True)
def flat_delivery_over_the_range(monkeypatch):
    """Full QA BIZ-01 (2026-11-23): the daily check proves a live price over every order quantity it serves, on DHL totals at segment
    tops. This module's cases quote only the MOQ, so their delivery is extended flat per piece (the MOQ's cost per piece at every
    quantity) and each keeps its meaning; the range proof itself is tested in test_pricing_v4.py."""
    import set_prices_check as spc
    real = spc.base_range_problem

    def flat(product, usable, quotes):
        q = {k: v for k, v in quotes.items() if v is not None}
        if q:
            k0 = min(q)
            q = {x: q.get(x, q[k0] / k0 * x) for x in set(q) | set(spc.range_tops(product))}
        return real(product, usable, q)
    monkeypatch.setattr(spc, "base_range_problem", flat)



# PR 957 (ruling 2026-12-12): EU landed = Buy x (F + 0.20) not Buy x F x 1.2; scenario EU costs are scaled x0.9 (118.00 -> 106.20)
# so each scenario keeps its old landed cost and still tests its own rule.
def item(amazon="125.92", cost="106.20", country="DE", stock=100, age=1.0, store_id=59823, problems=None, **extra):
    return {"ean13": "6935364084233", "sku": "OC200", "asin": None, "store_id": store_id, "problems": problems or [],
            "supplier": {"name": "x", "country": country, "currency": "EUR", "price": "108", "price_gbp": cost, "fx": "0.834", "stock": stock, "observed_utc": "", "source": "fms"},
            "amazon": {"price_inc_vat": amazon, "observed_utc": "", "source": "keepa", "age_days": age}, **extra}


def linear_quotes(base="21", per_unit="0.60"):
    calls = []

    def quotes(qs):
        calls.append(list(qs))
        return {q: D(base) + D(per_unit) * q for q in qs}

    quotes.calls = calls
    return quotes


# ------------------------------------------------------------------ margin ----

def test_oc200_matches_the_controller_preview():
    ex, inc = sp.prices_for_cap(D("125.92") * D("0.90"))
    assert (ex, inc) == (D("94.43"), D("113.32"))
    assert sp.round2(sp.unit_economics(D("118.00"), inc, D(0), EU)["net_gp_unit"]) == sp.round2(inc * (1 - sp.FLAT_RATE_VAT) - (D("118.00") * sp.REAL_PRICE_FACTOR + D("118.00") * D("0.2")))


def test_margin_equals_the_founder_decomposition():
    ex, ship = D("94.43"), D("1.37")
    inc = ex * D("1.2")
    real = D("118.00") * D("0.60")
    founder = (ex - real) + (D("0.2") * ex - D("0.2") * (D("118.00") + ship) - sp.FLAT_RATE_VAT * inc) - ship     # import VAT on R + freight + duty
    assert sp.unit_economics(D("118.00"), inc, ship, EU)["net_gp_unit"] == founder


def test_import_vat_is_charged_on_freight_and_duty_codex_example():
    econ = sp.unit_economics(D("100"), D("150"), D("20"), EU)
    assert econ["net_gp_unit"] == D(150) * (1 - sp.FLAT_RATE_VAT) - (D(100) * sp.REAL_PRICE_FACTOR + D(20)) - D(24) and econ["import_vat_on_freight_duty"] == D("4.00")     # not 28.00
    assert sp.unit_economics(D("100"), D("150"), D("20"), EU, duty_unit=D("5"))["net_gp_unit"] == D(150) * (1 - sp.FLAT_RATE_VAT) - (D(100) * sp.REAL_PRICE_FACTOR + D(20)) - D(30)
    uk = sp.unit_economics(D("100"), D("150"), D("20"), sp.cost_basis("GB"))
    assert uk["import_vat_on_freight_duty"] == 0                                                      # a UK supplier is not an import


def test_duty_is_priced_at_zero_and_import_vat_stays():   # founder 2026-11-14 "Mark duty as zero. But don't mark VAT as zero"
    row = sp.price_product(item(), linear_quotes())
    assert row["notes"] == [sp.DUTY_NOTE] and row["workings"]["duty_priced"] is True and row["workings"]["duty_unit_gbp"] == "0"
    assert D(row["workings"]["duty_unit"]) == 0
    assert D(row["workings"]["import_vat_on_freight_duty"]) > 0                     # import VAT on freight is still charged
    econ = sp.unit_economics(D("100"), D("150"), D("20"), EU, duty_unit=sp.DUTY_UNIT_GBP)
    assert econ["import_vat_on_freight_duty"] == D("4.00") and econ["net_gp_unit"] == D(150) * (1 - sp.FLAT_RATE_VAT) - (D(100) * sp.REAL_PRICE_FACTOR + D(20)) - D(24)   # VAT not zeroed


def test_a_uk_supplier_uses_the_private_factor_plus_vat():
    uk = sp.cost_basis("GB")
    econ = sp.unit_economics(D("100"), D("200"), D(0), uk)
    assert (econ["real"], econ["import_price"]) == (D(100) * sp.UK_PRICE_FACTOR, D(100) * sp.UK_PRICE_FACTOR * D("1.2"))     # founder 2026-11-09: 100 x 0.90, + 20%
    assert sp.cost_basis("US") is None and sp.cost_basis("") is None


# --------------------------------------------------------------------- MOQ ----

def test_required_qty_counts_the_threshold_itself():
    assert sp.required_qty(D("250"), D("25")) == 10
    assert sp.required_qty(D("250"), D("24.99")) == 11
    assert sp.required_qty(D("250"), D("0")) is None


def test_moq_search_finds_the_smallest_passing_quantity():
    quotes = linear_quotes("10", "1")
    got = sp.moq_search(D("25"), 500, quotes)
    assert (got["moq"], got["proven"]) == (11, True)       # 10 x 25 - 20 = 230; 11 x 25 - 21 = 254
    assert quotes.calls[0][0] == 10


def test_moq_is_the_proven_lowest_codex_repro():
    quotes = linear_quotes("0", "0")

    def tiered(qs):
        quotes.calls.append(list(qs))
        return {q: D("200") if q <= 30 else D("50") for q in qs}

    got = sp.moq_search(D("10"), 40, tiered)
    assert (got["moq"], got["proven"]) == (31, True)                       # 31 x 10 - 50 = 260; 25..30 pay 200 and fail
    assert [q for call in quotes.calls for q in call] == list(range(25, 37))  # every quantity from the bound, 6 per call


def test_moq_over_stock_only_after_every_quantity_up_to_stock_failed():
    quotes = linear_quotes("1000", "0")
    got = sp.moq_search(D("10"), 40, quotes)
    assert got["moq"] is None and "MOQ > stock" in got["reason"]
    assert [q for call in quotes.calls for q in call] == list(range(25, 41)) and max(len(c) for c in quotes.calls) <= sp.QUOTE_BATCH


def test_the_import_vat_on_shipping_counts_in_the_moq():
    got = sp.moq_search(D("25"), 500, linear_quotes("10", "1"), ship_factor=D("1.2"))
    assert got["moq"] == 12                                                 # 11 x 25 - 1.2 x 21 = 249.80 fails; 12: 300 - 26.40 passes
    assert sp.moq_search(D("25"), 500, linear_quotes("10", "1"))["moq"] == 11   # without import VAT on shipping it would be 11


def test_an_unproven_moq_is_never_priced(monkeypatch):
    monkeypatch.setattr(sp, "moq_search", lambda *a, **k: {"moq": 12, "ship_total": D("30"), "proven": False})
    row = sp.price_product(item(), linear_quotes())
    assert row["verdict"] == "hold" and row["reason"] == "MOQ minimum not proven"


def test_the_delivery_allowance_rounds_up_to_the_penny():
    assert sp.allowance_for(D("37.6"), 15) == D("3.01")     # 3.008
    assert sp.allowance_for(D("30"), 20) == D("1.80")


def test_moq_search_holds_above_stock_without_quoting():
    quotes = linear_quotes()
    got = sp.moq_search(D("10"), 20, quotes)
    assert got["moq"] is None and "MOQ > stock" in got["reason"] and quotes.calls == []


def test_moq_search_holds_without_a_dhl_quote():
    got = sp.moq_search(D("25"), 500, lambda qs: {q: None for q in qs})
    assert got["moq"] is None and "no DHL quote" in got["reason"]


# -------------------------------------------------------- allowance + holds ----

def test_the_delivery_allowance_keeps_price_plus_delivery_10_percent_below_amazon():
    row = sp.price_product(item(), linear_quotes())
    assert row["verdict"] == "price", row["reason"]
    assert len(row["rounds"]) >= 2 and D(row["delivery_allowance"]) > 0
    assert D(row["price_inc"]) + D(row["delivery_allowance"]) <= D("125.92") * D("0.9")
    assert D(row["price_inc"]) < D("113.32")
    assert D(row["pct_below_amazon"]) >= D("9.99")
    assert row["moq"] * D(row["margin_unit"]) >= D("249.9")
    assert row["workings"]["factor"] == str(sp.REAL_PRICE_FACTOR)


@pytest.mark.parametrize(("kwargs", "reason"), [
    ({"age": 8}, "stale Amazon price"),
    ({"cost": "150"}, "margin per unit <= 0"),
    ({"stock": 2}, "MOQ > stock"),    # short of GBP 250 and 2 units cannot net 5% after delivery either (2026-11-19)
    ({"store_id": None}, "not in store"),
    ({"country": "CN"}, "unknown supplier country"),
    ({"amazon": None}, "no Amazon price"),
    ({"problems": ["no FMS offer"]}, "no FMS offer"),
])
def test_holds_carry_their_reason(kwargs, reason):
    row = sp.price_product(item(**kwargs), linear_quotes())
    assert row["verdict"] == "hold" and reason in row["reason"]
    assert "price_ex" not in row


def test_only_a_live_refresh_or_a_7_day_price_is_fresh():
    assert sp.price_product(item(age=8), linear_quotes())["reason"] == "stale Amazon price"     # a failed/refused refresh leaves it stale
    live = item(age=40)
    live["amazon"]["source"] = "keepa_live"
    assert sp.price_product(live, linear_quotes())["verdict"] == "price"
    assert sp.price_product(item(age=7), linear_quotes())["verdict"] == "price"


def test_no_dhl_quote_holds_the_product():
    row = sp.price_product(item(), lambda qs: {q: None for q in qs})
    assert row["verdict"] == "hold" and "no DHL quote" in row["reason"]


# ---------------------------------------------------------------- rounding ----

@pytest.mark.parametrize("cap", ["113.328", "99.99", "100", "0.05", "1234.5678", "19.99"])
def test_rounding_is_ex_vat_two_places_and_never_above_the_cap(cap):
    ex, inc = sp.prices_for_cap(D(cap))
    assert ex == ex.quantize(D("0.01")) and inc <= D(cap)
    assert inc == (ex * D("1.2")).quantize(D("0.01"))


def test_ean_normalisation():
    assert sp.ean13("810084693650") == "0810084693650"
    assert sp.ean13(810084693650.0) == "0810084693650"
    assert sp.ean13("00810084693650") == "0810084693650"
    assert sp.same_gtin("0810084693650", "810084693650")


# ----------------------------------------------------------- store writer ----

TIER_CLEAR = [{"key": "_percentage_price_rules", "value": []}, {"key": "_fixed_price_rules", "value": []}]
NL_CLEAR = [{"key": "envision_nl_price_ex", "value": ""}, {"key": "envision_nl_ship_unit_ex", "value": ""}]   # pricing v4: no NL price
TIERS_5_10_25 = {"5": "3", "10": "6", "25": "10"}
NO_SHIP = [{"key": "ff_price_ex_ship", "value": ""}, {"key": "ff_ship_unit_ex", "value": ""}]


def ship_meta(price_ex, ship):
    return [{"key": "ff_price_ex_ship", "value": price_ex}, {"key": "ff_ship_unit_ex", "value": ship}]   # the live rule set found on 6 of the 16 products, as REST meta_data returns it


def test_the_allow_list_refuses_anything_but_price_stock_tracking_and_the_tier_clear():
    sp.assert_price_only({"update": [{"id": 1, "regular_price": "9.99", "sale_price": "", "manage_stock": True, "stock_quantity": 4, "meta_data": TIER_CLEAR}]})
    sp.assert_price_only({"update": [{"id": 1, "meta_data": list(reversed(TIER_CLEAR))}]})            # a tier-only clear, any key order
    for bad in ({"id": 1, "status": "draft", "meta_data": TIER_CLEAR}, {"id": 1, "price": "1", "meta_data": TIER_CLEAR}, {"regular_price": "1", "meta_data": TIER_CLEAR},
                {"id": 1, "regular_price": "9.99"},                                                       # no tier clear: refused
                {"id": 1, "meta_data": []},
                {"id": 1, "meta_data": TIER_CLEAR[:1]},                                                   # one key only
                {"id": 1, "meta_data": TIER_CLEAR + [{"key": "ff_moq", "value": "5"}]},                   # any other meta key
                {"id": 1, "meta_data": TIER_CLEAR + [{"key": "_tiered_price_rules_type", "value": []}]},
                {"id": 1, "meta_data": [{"key": "_percentage_price_rules", "value": TIERS_5_10_25}, TIER_CLEAR[1]]},   # writing a rule
                {"id": 1, "meta_data": [TIER_CLEAR[0] | {"id": 9}, TIER_CLEAR[1]]},
                {"id": 1, "meta_data": TIER_CLEAR + TIER_CLEAR[:1]}):
        with pytest.raises(SystemExit):
            sp.assert_price_only({"update": [bad]})
    with pytest.raises(SystemExit):
        sp.assert_price_only({"update": [], "delete": [1]})


def test_a_held_product_gets_its_price_cleared_and_stock_tracked():
    held = sp.store_update({"store_id": 7, "verdict": "hold", "stock": 12})
    assert held == {"id": 7, "regular_price": "", "sale_price": "", "manage_stock": True, "stock_quantity": 12, "meta_data": TIER_CLEAR + NO_SHIP + NL_CLEAR}
    priced = sp.store_update({"store_id": 7, "verdict": "price", "price_ex": "94.43", "ship_unit_ex": "1.50", "stock": None})
    assert priced == {"id": 7, "regular_price": "95.93", "sale_price": "", "meta_data": TIER_CLEAR + ship_meta("94.43", "1.50") + NL_CLEAR + MAX_CLEAR}


def test_every_set_prices_write_empties_the_tier_rules_the_plugin_reads():
    assert sp.TIER_RULE_KEYS == ("_percentage_price_rules", "_fixed_price_rules")      # PriceManager::getPriceRules reads exactly these
    for row in ({"store_id": 7, "verdict": "price", "price_ex": "76.63", "ship_unit_ex": "1.20", "stock": 200}, {"store_id": 7, "verdict": "hold", "stock": None}):
        update = sp.store_update(row)
        sp.assert_price_only({"update": [update]})
        assert update["meta_data"][:2] == TIER_CLEAR
    assert sp.tier_clear_update(81723) == {"id": 81723, "meta_data": TIER_CLEAR}


def test_tier_rules_are_read_from_rest_meta_data():
    live = {"meta_data": [{"key": "_percentage_price_rules", "value": TIERS_5_10_25}, {"key": "_fixed_price_rules", "value": []},
                          {"key": "_tiered_price_rules_type", "value": "percentage"}, {"key": "ff_moq", "value": "44"}]}
    assert sp.tier_rules_present(live) == ["_percentage_price_rules"]
    fixed = {"meta_data": [{"key": "_fixed_price_rules", "value": {"10": "70.00"}}]}
    assert sp.tier_rules_present(fixed) == ["_fixed_price_rules"]
    for empty in ([], "", None, {}):
        assert sp.tier_rules_present({"meta_data": [{"key": "_percentage_price_rules", "value": empty}]}) == []
    assert sp.tier_rules_present({}) == []
    role = {"meta_data": [{"key": "_customer_percentage_price_rules", "value": TIERS_5_10_25}, {"key": "_wholesale_fixed_price_rules", "value": []}]}
    assert sp.tier_rules_present(role) == [] and sp.role_tier_rules_present(role) == ["_customer_percentage_price_rules"]
    assert sp.role_tier_rules_present(live) == []                                       # the product keys are not role keys


def test_read_back_fails_when_a_tier_rule_survives_the_write():
    sent = [sp.store_update({"store_id": 1, "verdict": "price", "price_ex": "76.63", "ship_unit_ex": "1.20", "stock": None}), sp.tier_clear_update(2)]
    clean = [{"id": 1, "regular_price": "77.83", "sale_price": "", "meta_data": [{"key": "_percentage_price_rules", "value": []}, *ship_meta("76.63", "1.20")]},
             {"id": 2, "regular_price": "81.06", "meta_data": []}]
    assert sp.store_read_back_failures(sent, clean) == []
    survived = [clean[0], {"id": 2, "regular_price": "81.06", "meta_data": [{"key": "_percentage_price_rules", "value": TIERS_5_10_25}]}]
    assert sp.store_read_back_failures(sent, survived) == [2]


def test_read_back_compares_every_sent_field():
    sent = [{"id": 1, "regular_price": "94.43", "sale_price": "", "manage_stock": True, "stock_quantity": 5}, {"id": 2, "regular_price": ""}]
    back = [{"id": 1, "regular_price": "94.43", "sale_price": "", "manage_stock": True, "stock_quantity": 5}, {"id": 2, "regular_price": "1.00"}]
    assert sp.store_read_back_failures(sent, back) == [2]
    assert sp.store_read_back_failures(sent, back[:1]) == [2]


def test_join_holds_a_sku_ean_disagreement_and_duplicates():
    good = sp.join_store({"sku": "OC200", "ean13": "6935364084233"}, [{"id": 5, "sku": "oc200", "global_unique_id": "6935364084233"}])
    assert good["store_id"] == 5 and good["join_problems"] == []
    bad = sp.join_store({"sku": "OC200", "ean13": "6935364084233"}, [{"id": 5, "sku": "OC200", "global_unique_id": "1234567890128"}])
    assert bad["join_problems"] == ["SKU/EAN disagreement"]
    dup = sp.join_store({"sku": "OC200", "ean13": ""}, [{"id": 5, "sku": "OC200"}, {"id": 6, "sku": "OC-200"}])
    assert "share the SKU" in dup["join_problems"][0]


def test_a_store_page_that_is_not_public_is_a_real_hold_with_no_price_decision():
    # controller 2026-12-03 (PRIVATE8): a private/draft page must not carry a "price" decision in the record
    for status in ("private", "draft", "pending"):
        joined = sp.join_store({"sku": "OC200", "ean13": ""}, [{"id": 5, "sku": "OC200", "status": status}])
        assert joined["join_problems"] == [f"page {status}"]
        row = sp.price_product(item(**joined), lambda qs: {q: D("5") for q in qs})
        assert row["verdict"] == "hold" and f"page {status}" in row["reason"] and not sp.transient_hold(row)   # a real hold, not a kept/transient one
    for open_page in ({"status": "publish"}, {}):   # published, or a record from before the field existed: unchanged
        assert sp.join_store({"sku": "OC200", "ean13": ""}, [{"id": 5, "sku": "OC200"} | open_page])["join_problems"] == []


def test_the_store_lookup_asks_for_the_page_status():
    import inspect
    assert "id,sku,status," in inspect.getsource(sp.fetch_store_by_sku)


# ------------------------------------------------------------ plan refusal ----

def plan_doc(created=NOW, feed_sha="abc"):
    rows = [{"sku": "OC200", "verdict": "price"}]
    return {"step": "set_prices_plan", "created_utc": created.strftime("%Y-%m-%dT%H:%M:%SZ"), "feed_sha256": feed_sha, "rows": rows, "hash": sp.rows_hash(rows)}


def test_apply_refuses_a_stale_plan_a_changed_feed_or_edited_rows():
    assert sp.plan_problems(plan_doc(), NOW + timedelta(hours=2), "abc") == []
    assert sp.plan_problems(plan_doc(), NOW + timedelta(hours=25), "abc") == ["plan older than 24 h"]
    assert sp.plan_problems(plan_doc(), NOW, "zzz") == ["feed changed since the plan"]
    edited = plan_doc() | {"rows": [{"sku": "OC200", "verdict": "price", "price_ex": "1"}]}
    assert sp.plan_problems(edited, NOW, "abc") == ["plan rows were edited"]
    assert sp.plan_problems(plan_doc(feed_sha=None), NOW, None) == []


def test_apply_refuses_a_plan_priced_from_a_blocked_distributor():   # PR 251 Codex R1 P1: etree plan made before the block
    rows = [{"sku": "3008C002", "verdict": "price", "supplier_choice": {"chosen": {"name": "ITScope API - etree"}}},
            {"sku": "OC200", "verdict": "price", "supplier_choice": {"chosen": {"name": "ITScope API - Good"}}},
            {"sku": "HELD", "verdict": "hold", "supplier_choice": {"chosen": {"name": "ITScope API - etree"}}}]
    plan = plan_doc() | {"rows": rows, "hash": sp.rows_hash(rows)}
    assert sp.plan_problems(plan, NOW, "abc") == ["plan prices 1 product(s) from a blocked distributor: 3008C002"]


# ------------------------------------------------------------------ sheet ----

def test_sheet_cells_add_headers_at_the_end_fill_blank_sizes_and_clear_moq():
    head = ["SKU", "Package: Length (cm)", "Package: Weight (g)", "Minimum Order Quantity", "DHL Shipping / Unit at MOQ (GBP)", "MOQ Status", "Other"]
    values = [head, ["OC200", "", "500", "30", "1.20", "OK", "x"], ["U6+", "", "", "9", "2", "OK", "y"], ["ZZZ", "", "", "", "", "", ""]]
    rows = [{"sku": "OC200", "verdict": "price", "price_inc": "113.32", "amazon_inc": "125.92", "supplier_gbp_visible": "118.00", "supplier_location": "EU",
             "store_size": {"length": "13.7", "weight_g": "450"}},
            {"sku": "U6+", "verdict": "hold", "amazon_inc": "112", "supplier_gbp_visible": "", "store_size": {}}]
    data, counts = sp.sheet_cells(values, rows, "2026-11-09 12:00 UTC")
    cells = {d["range"]: d["values"][0][0] for d in data}
    assert [cells[c] for c in ("H1", "I1", "J1", "K1", "L1")] == list(sp.SET_PRICES_COLS)
    assert cells["H2"] == "113.32" and cells["I2"] == "118.00" and cells["J2"] == "125.92" and cells["L2"] == "EU"
    assert cells["B2"] == "13.7" and "C2" not in cells                 # a filled weight is never overwritten
    assert cells["D2"] == cells["E2"] == cells["F2"] == ""              # priced row: MOQ cleared for the 04:00 pass
    assert cells["H3"] == "" and "D3" not in cells                      # held row: no price, MOQ left alone
    assert not any(r.endswith("4") for r in cells)
    assert counts == {"rows": 2, "headers_created": 5, "size_cells": 1, "moq_cleared": 1}


def test_existing_set_prices_headers_are_reused_not_moved():
    head = ["SKU", "Set Prices: Updated", "Set Prices: Price inc VAT", "Set Prices: Supplier Price GBP", "Set Prices: Amazon Price inc VAT"]
    index, create = sp.sheet_header_plan(head)
    assert create == [(5, sp.COL_LOCATION)] and index[sp.COL_PRICE] == 2 and index[sp.COL_UPDATED] == 1   # only the missing fifth is added


def test_a_uk_supplier_choice_writes_its_cost_and_location():
    row = sp.price_product(item(offers_considered=[offer("UKD", "GB", "80.00", 100)]), linear_quotes())
    assert row["verdict"] == "price" and (row["supplier_gbp_visible"], row["supplier_location"]) == ("80.00", "UK")
    data, _ = sp.sheet_cells([["SKU", *sp.SET_PRICES_COLS], ["OC200", "", "", "", "", ""]], [row], "t")
    cells = {d["range"]: d["values"][0][0] for d in data}
    assert (cells["C2"], cells["F2"]) == ("80.00", "UK")


def test_store_sizes_become_sheet_units():
    assert sp.store_size_cells({"weight": "0.45", "dimensions": {"length": "13.7", "width": "", "height": "7"}}) == {"length": "13.7", "height": "7", "weight_g": "450"}


# ------------------------------------------------------------------ check ----

ROW = {"sku": "OC200", "ean13": "6935364084233", "store_id": 5, "stock": 100, "amazon_inc": "125.92", "price_ex": "92.00", "verdict": "price"}


def fresh(stock=100, cost="106.20", age=1.0, amazon="125.92"):
    return item(stock=stock, cost=cost, age=age, amazon=amazon)


def product(price="92.00", ff="20", wc="20", enquiry="", extra_meta=(), ship="1.50"):
    """A store product as Set Prices leaves it: regular_price = price + shipping per piece, both parts in meta."""
    meta = [{"key": "ff_moq", "value": ff}, {"key": "_wcmmq_min_qty", "value": wc}, {"key": "envision_enquiry_only", "value": enquiry},
            {"key": "_wcmmq_enable", "value": "yes" if (ff or wc) and enquiry != "yes" else ""}, *extra_meta,
            *ship_meta(price, ship)]
    return {"id": 5, "regular_price": str(D(price) + D(ship)), "meta_data": meta, "manage_stock": True, "stock_quantity": 100}


def legacy_product(price="92.00"):
    """Priced before shipping was included: regular_price is the price without shipping and there is no shipping meta."""
    meta = [{"key": "ff_moq", "value": "20"}, {"key": "_wcmmq_min_qty", "value": "20"}, {"key": "envision_enquiry_only", "value": ""},
            {"key": "_wcmmq_enable", "value": "yes"}]
    return {"id": 5, "regular_price": price, "meta_data": meta, "manage_stock": True, "stock_quantity": 100}


TIERED = ({"key": "_percentage_price_rules", "value": TIERS_5_10_25}, {"key": "_tiered_price_rules_type", "value": "percentage"})


def test_check_flags_tier_rules_and_plans_their_clear():
    passing = spc.check_row(ROW, fresh(), "20", "OK", product(extra_meta=TIERED), {20: D("30")})
    assert passing["action"] == "none" and passing["tier_rules"] == ["_percentage_price_rules"]
    assert any("tier rules on the store" in n for n in passing["notes"])
    waiting = spc.check_row(ROW, fresh(), "", "", product(extra_meta=TIERED), {})
    repriced = spc.check_row(ROW, fresh(), "20", "OK", product("94.43", extra_meta=TIERED), {20: D("30")})
    clean = spc.check_row(ROW, fresh(), "20", "OK", product(), {20: D("30")})
    assert repriced["action"] == "reprice" and "tier_rules" not in clean
    results = [passing, waiting | {"store_id": 6}, repriced | {"store_id": 7}, clean | {"store_id": 8}]
    assert spc.tier_clears(results) == [5, 6]                      # the re-price write clears its own tiers; the clean product needs nothing
    role = spc.check_row(ROW, fresh(), "20", "OK", product(extra_meta=({"key": "_customer_percentage_price_rules", "value": TIERS_5_10_25},)), {20: D("30")})
    assert role["role_tier_rules"] == ["_customer_percentage_price_rules"] and "tier_rules" not in role and spc.tier_clears([role]) == []
    unsynced = spc.check_row(ROW, fresh(), "20", "OK", product(ff="", wc="", extra_meta=TIERED), {20: D("30"), 1: D("21")})
    assert unsynced["tier_rules"] and any("store MOQ not synced" in n for n in unsynced["notes"])   # both notes kept


def test_check_execute_clears_tier_rules_without_touching_price_stock_or_sheet(monkeypatch, tmp_path):
    sent: list = []

    class Client:
        def close(self):
            pass

    fake_ops = type(sys)("live_ops")
    fake_ops.live_theme_sync = type("L", (), {"client": staticmethod(lambda: Client())})
    fake_ops.backup_verified = lambda client, stamp: stamp == "20261109T143829Z"
    fake_ops.purge = lambda client: {"verdict": "PASS"}
    monkeypatch.setitem(sys.modules, "live_ops", fake_ops)
    monkeypatch.setattr(sp, "write_store", lambda session, api, updates: (sent.extend(updates), [])[1])
    monkeypatch.setattr(sp, "write_sheet", lambda rows, stamp: pytest.fail("a tier-only clear must not touch the sheet"))
    monkeypatch.setattr(sp, "OUT", tmp_path)
    passing = spc.check_row(ROW, fresh(), "20", "OK", product(extra_meta=TIERED), {20: D("30")})
    out = {"actions": 1, "tier_clears": 1}
    got, code = spc.execute(type("A", (), {"stamp": "20261109T143829Z"})(), out, [passing], {5: ROW}, None, "", NOW, "20261109T160000Z")
    # pricing v4: the clear-only write also empties the NL price; full QA R2-BIZ-02: and cuts the maximum to the first break - 1 (5 - 1)
    assert code == 0 and sent == [{"id": 5, "meta_data": TIER_CLEAR + NL_CLEAR + [{"key": "_wcmmq_max_qty", "value": "4"}]}]
    assert got["tier_rules_cleared"] == [5] and got["written"] == 1 and got["sheet"] == {"skipped": "tier rules only"}
    receipt = json.loads((tmp_path / "check_receipt_20261109T160000Z.json").read_text(encoding="utf-8"))
    assert receipt["rows"] == []                                   # not a new Set Prices write: the product stays active on its apply row
    rows, problems = spc.active_rows([("20261109T133536Z", {"rows": [ROW]}), ("20261109T160000Z", receipt)], lambda p: None)
    assert rows == [ROW] and problems == []


def test_check_waits_holds_passes_and_reprices():
    q = {20: D("30")}
    assert spc.check_row(ROW, fresh(), "", "", product(), {})["action"] == "wait"
    assert spc.check_row(ROW, fresh(), "", "Not viable: x", product(), {})["action"] == "hold"
    assert spc.check_row(ROW, fresh(), "20", "OK", product(), q)["action"] == "none"                 # 110.40 + 1.80 <= 113.328
    broken = spc.check_row(ROW, fresh(), "20", "OK", product("94.43"), q)                             # 113.32 + 1.80 > 113.328
    assert broken["action"] == "reprice" and D(broken["price_inc"]) + D("1.80") <= D("113.328")
    assert broken["supplier_location"] == "EU" and broken["stock"] == 100


def test_check_uses_current_stock_not_the_plan_stock():
    held = spc.check_row(ROW | {"stock": 500}, fresh(stock=12), "20", "OK", product(), {20: D("30")})
    assert held["action"] == "hold" and held["reason"] == "MOQ > stock (20 > 12)" and held["stock"] == 12
    blind = spc.check_row(ROW, None, "20", "OK", product(), {20: D("30")})
    assert blind["action"] == "hold" and blind["stock"] is None
    assert "stock_quantity" not in sp.store_update(spc.write_rows([blind], {5: ROW})[0])             # never a stale stock figure


def test_check_never_reprices_on_a_stale_amazon_price():
    got = spc.check_row(ROW, fresh(age=9), "20", "OK", product("94.43"), {20: D("30")})
    assert got["action"] == "hold" and "no fresh Amazon price" in got["reason"] and got["amazon_basis"] == "as applied"


def test_store_moq_not_synced_is_reported_and_held_only_when_the_rule_breaks_there():
    low = product(ff="10", wc="10")                                                                      # sheet says 20, store sells 10
    assert spc.quantities_needed(low, 20, "OK") == [10, 20]
    fine = spc.check_row(ROW, fresh(), "20", "OK", low, {20: D("30"), 10: D("18")})                   # 110.40 + 2.16 <= 113.328
    assert fine["action"] == "none" and fine["store_moq_not_synced"] and "store MOQ not synced" in fine["notes"][0]
    bad = spc.check_row(ROW, fresh(), "20", "OK", low, {20: D("30"), 10: D("30")})                    # 110.40 + 3.60 > 113.328
    assert bad["action"] == "hold" and "store's MOQ (10)" in bad["reason"]
    none_set = spc.check_row(ROW, fresh(), "20", "OK", product(ff="", wc=""), {20: D("30"), 1: D("21")})
    assert none_set["action"] == "hold" and "store's MOQ (1)" in none_set["reason"]                   # no store MOQ: buyable from 1
    enquiry = spc.check_row(ROW, fresh(), "20", "OK", product(ff="", wc="", enquiry="yes"), {20: D("30")})
    assert enquiry["action"] == "none" and "enquiry only" in enquiry["notes"][0]
    assert spc.quantities_needed(product(), 20, "OK") == [20]                                          # synced: no extra quote


def test_unsynced_store_moq_without_a_delivery_quote_holds_never_reprices():
    """Codex round 2 P1: no DHL quote at the quantity customers can actually buy must fail closed."""
    unsynced = product(ff="1", wc="1")                                                                  # sheet 20, store still sells 1
    got = spc.check_row(ROW, fresh(), "20", "OK", unsynced, {20: D("30")})                             # no quote at 1
    assert got["action"] == "hold" and "has no DHL quote" in got["reason"]
    no_moq = spc.check_row(ROW, fresh(), "20", "OK", product(ff="", wc=""), {20: D("30")})
    assert no_moq["action"] == "hold" and "(1) has no DHL quote" in no_moq["reason"]


def receipt(rows, **extra):
    return {"rows": rows, "read_back_failures": [], **extra}


def test_check_covers_the_latest_write_per_sku_across_every_receipt(tmp_path):
    a, b, c = (ROW | {"sku": s, "store_id": n} for s, n in (("A", 1), ("B", 2), ("C", 3)))
    receipts = [("20261109T100000Z", receipt([a, b])), ("20261110T100000Z", receipt([c])),
                ("20261111T100000Z", receipt([b | {"verdict": "hold"}])), ("20261108T100000Z", receipt([a | {"verdict": "hold"}])),
                ("20261112T100000Z", {"rows": [c | {"verdict": "hold"}], "read_back_failures": [3]})]
    rows, problems = spc.active_rows(receipts, lambda path: None)
    assert sorted(r["sku"] for r in rows) == ["A", "C"] and problems == ["20261112T100000Z: receipt did not write cleanly"]


def test_a_legacy_receipt_plan_is_validated_before_use():
    plan_rows = [ROW]
    good = {"step": "set_prices_plan", "created_utc": "2026-11-09T09:00:00Z", "rows": plan_rows, "hash": sp.rows_hash(plan_rows), "feed_sha256": None}
    rows, problems = spc.active_rows([("20261109T100000Z", {"plan": "p.json", "read_back_failures": []})], lambda path: good)
    assert [r["sku"] for r in rows] == ["OC200"] and problems == []
    tampered = good | {"rows": [ROW | {"price_ex": "1.00"}]}
    stale = good | {"created_utc": "2026-11-07T09:00:00Z"}
    for plan in (tampered, stale):
        rows, problems = spc.active_rows([("20261109T100000Z", {"plan": "p.json", "read_back_failures": []})], lambda path, plan=plan: plan)
        assert rows == [] and problems


# ----------------------------------------------------------- daily wiring ----

def _batch_client(quotes=None):
    """A QuoteClient stand-in for the check's quote pool: ask_batch answers from quotes(product, value, qtys) (default: no quote)."""
    class Client:
        def ask_batch(self, jobs, values, dest=None):
            out = {}
            for pid, qtys in jobs.items():
                got = quotes(pid, values[pid], qtys) if quotes else {}
                out[str(pid)] = {str(q): (float(got[q]) if got.get(q) is not None else None) for q in qtys}
            return out

        def close(self):
            pass
    return Client


def _one_quote_plan(row, product, *args):
    """One quote request per listing, so the pool has work for every row (the real plan needs a real store product)."""
    request = spq.QuoteRequest(int(row["store_id"]), D("10"), (1,), ())
    return {"gb": request, "nl": None, "requests": [request]}


def _scripted_pool(monkeypatch, *ticks):
    """run_check's quote pool with a scripted clock, one worker and one product per call (deterministic); a clock read past the
    script raises, so a test also proves WHEN the pool reads it."""
    seq = iter(ticks)
    real = spq.QuotePool
    monkeypatch.setattr(spq, "QuotePool", lambda *a, **k: real(*a, clock=lambda: next(seq), workers=1, batch=1, **k))


def _check_fakes(monkeypatch, tmp_path, rows, action="none"):
    """run_check with every outside call faked: one receipt holding `rows` (written 9 days ago), no quotes, no store."""
    monkeypatch.setattr(sp, "OUT", tmp_path)
    monkeypatch.setattr(sp, "real_price_factor_problem", lambda: None)
    monkeypatch.setattr(spc.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(spc.moq_sync, "set_prices_moqs", lambda receipts: {})
    monkeypatch.setattr(spc, "load_receipts", lambda: [("20261120T100000Z", {"rows": rows})])
    monkeypatch.setattr(sp, "active_feed", lambda: None)
    monkeypatch.setattr(sp, "load_inputs", lambda eans, feed, refresh: ([], "fms"))
    import set_prices_keepa
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_de", lambda *a, **k: None)
    monkeypatch.setattr(spc, "sheet_moqs", lambda: {})
    monkeypatch.setattr(spc.moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(spc, "fetch_store_by_ids", lambda session, api, ids: {})
    monkeypatch.setattr(sp, "QuoteClient", _batch_client())
    monkeypatch.setattr(spc, "row_quote_plan", _one_quote_plan)
    monkeypatch.setattr(spc, "check_row", lambda row, *a, **k: {"sku": row["sku"], "store_id": row["store_id"], "action": action})


def test_check_always_proves_writes_of_the_last_day_then_rotates_the_rest_oldest_proof_first():
    now = datetime(2026, 11, 29, 5, 35, tzinfo=timezone.utc)
    key = spc.moq_sync.norm_sku                                           # stamps and check days are keyed like active_rows
    rows = [{"sku": s, "verdict": "price"} for s in ("LANE", "OLD", "NEVER", "UNKNOWN", "MISSED")]
    stamps = {key("LANE"): "20261128T194000Z", key("OLD"): "20261126T120000Z", key("NEVER"): "20261127T120000Z",
              key("MISSED"): "20261127T120000Z"}
    checked = {key("OLD"): "20261128", key("MISSED"): "20261126"}
    ordered, mandatory = spc.plan_rows(rows, stamps, checked, now)
    assert mandatory == 2                                                 # LANE: written 10 h ago; MISSED: written after its last check
    assert [r["sku"] for r in ordered] == ["MISSED", "LANE", "UNKNOWN", "NEVER", "OLD"]   # then oldest proof first; OLD was proven 28 Nov


def test_check_order_ignores_todays_rotation_entries_so_a_second_pass_agrees(monkeypatch, tmp_path):
    monkeypatch.setattr(sp, "OUT", tmp_path)
    spc.record_checked(["a", "b"], "20261128", {"a", "b", "c"})
    spc.record_checked(["b"], "20261129", {"a", "b"})                     # c no longer active: dropped
    assert json.loads((tmp_path / spc.ROTATION_FILE).read_text(encoding="utf-8")) == {"a": "20261128", "b": "20261129"}
    assert spc.last_checked_days("20261129") == {"a": "20261128"}


ROTATION_HOT, ROTATION_COLD, ROTATION_CAPACITY = 5, 35, 3                # 5 listings the lanes rewrite daily, 35 nobody writes; 3 = ROTATION_MIN_ROWS here
ROTATION_PERIOD_DAYS = -(-ROTATION_COLD // ROTATION_CAPACITY)             # = 12: the period the guaranteed minimum capacity gives the cold ones


def test_every_write_is_proved_by_the_next_pass_and_every_cold_listing_by_rotation_within_its_period():
    """Daily pass at 05:30 UTC. The 5 hot listings are rewritten before and after every pass; the 35 cold ones are never written, so only
    the rotation can reach them. Every write is mandatory at the next pass, and over 30 days each cold listing is proved by the rotation
    alone within ROTATION_PERIOD_DAYS of any start day: the proof is not carried by the writes."""
    hot = [f"h{i}" for i in range(ROTATION_HOT)]
    cold = [f"c{i:02d}" for i in range(ROTATION_COLD)]
    rows = [{"sku": s, "verdict": "price"} for s in hot + cold]
    stamps = {r["sku"]: "20261101T100000Z" for r in rows}                  # everything written long ago, never checked: the backlog
    checked: dict[str, str] = {}
    written_since_pass: set[str] = set()
    cold_proved_on: dict[int, set[str]] = {}
    for day in range(30):
        date = datetime(2026, 12, 1, tzinfo=timezone.utc) + timedelta(days=day)
        for sku in hot:                                                    # 03:00: before today's pass
            stamps[sku] = date.replace(hour=3).strftime("%Y%m%dT%H%M%SZ")
            written_since_pass.add(sku)
        today = date.strftime("%Y%m%d")
        ordered, mandatory = spc.plan_rows(rows, stamps, {k: v for k, v in checked.items() if v < today}, date.replace(hour=5, minute=30))
        assert written_since_pass <= {r["sku"] for r in ordered[:mandatory]}   # every write since the last pass is proved now, none deferred
        done = [r["sku"] for r in ordered[:mandatory + ROTATION_CAPACITY]]
        checked.update({sku: today for sku in done})
        cold_proved_on[day] = {sku for sku in done if sku in cold}
        written_since_pass = set()
        for sku in hot:                                                    # 22:00: after the pass, proved by tomorrow's
            stamps[sku] = date.replace(hour=22).strftime("%Y%m%dT%H%M%SZ")
            written_since_pass.add(sku)
    for start in range(30 - ROTATION_PERIOD_DAYS + 1):
        window = set().union(*(cold_proved_on[d] for d in range(start, start + ROTATION_PERIOD_DAYS)))
        assert window == set(cold)                                         # Codex W5-02: no listing is starved


def test_a_listing_with_no_check_record_and_an_old_write_is_backlog_for_the_rotation_but_a_write_after_its_check_is_mandatory():
    now = datetime(2026, 12, 2, 5, 30, tzinfo=timezone.utc)
    key = spc.moq_sync.norm_sku
    rows = [{"sku": s, "verdict": "price"} for s in ("BACKLOG", "CHECKED", "REWRITTEN")]
    stamps = {key("BACKLOG"): "20261127T100000Z", key("CHECKED"): "20261127T100000Z", key("REWRITTEN"): "20261128T100000Z"}
    ordered, mandatory = spc.plan_rows(rows, stamps, {key("CHECKED"): "20261129", key("REWRITTEN"): "20261127"}, now)
    assert mandatory == 1 and ordered[0]["sku"] == "REWRITTEN"             # written 28 Nov after its 27 Nov check, 4 days unverified
    assert [r["sku"] for r in ordered[1:]] == ["BACKLOG", "CHECKED"]       # no record: first in line; CHECKED was proved 29 Nov


def test_the_dry_check_stops_fetching_quotes_at_its_budget_and_reports_the_rest_deferred(monkeypatch, tmp_path):
    _check_fakes(monkeypatch, tmp_path, [{**ROW, "sku": f"S{i}", "store_id": 100 + i} for i in range(3)])
    monkeypatch.setattr(spc, "ROTATION_MIN_ROWS", 0)
    _scripted_pool(monkeypatch, 0.0, 0.0, 1.0, spc.LOOP_BUDGET_S + 1.0)   # phase start, then one reading before each rotation call
    out, code = spc.run_check(type("A", (), {"execute": False})())
    assert code == 0 and (out["checked"], out["deferred"], out["active"], out["pass"]) == (2, 1, 3, "dry")
    saved = json.loads(next(tmp_path.glob("check_2*.json")).read_text(encoding="utf-8"))
    assert [r["sku"] for r in saved["results"]] == ["S0", "S1"]
    assert set(json.loads((tmp_path / spc.ROTATION_FILE).read_text(encoding="utf-8"))) == {"s0", "s1"}
    assert out["quotes"]["skipped_calls"] == 1 and out["quotes"]["calls"] == 2


def test_the_budget_never_cuts_a_listing_written_in_the_last_day(monkeypatch, tmp_path):
    rows = [{**ROW, "sku": f"S{i}", "store_id": 100 + i} for i in range(4)]
    _check_fakes(monkeypatch, tmp_path, rows)
    fresh = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y%m%dT%H%M%SZ")
    monkeypatch.setattr(spc, "load_receipts", lambda: [("20261120T100000Z", {"rows": rows}), (fresh, {"rows": rows[:2]})])
    monkeypatch.setattr(spc, "ROTATION_MIN_ROWS", 1)
    _scripted_pool(monkeypatch, 0.0, spc.LOOP_BUDGET_S + 1.0)             # only the rotation call past the minimum reads the clock
    out, code = spc.run_check(type("A", (), {"execute": False})())
    assert code == 0 and (out["mandatory"], out["checked"], out["deferred"]) == (2, 3, 1)
    saved = json.loads(next(tmp_path.glob("check_2*.json")).read_text(encoding="utf-8"))
    assert {"S0", "S1"} <= {r["sku"] for r in saved["results"]}            # the two written 2 h ago are proved, then ROTATION_MIN_ROWS rotation


def test_the_dry_check_always_fetches_the_minimum_rotation_without_even_reading_the_clock(monkeypatch, tmp_path):
    _check_fakes(monkeypatch, tmp_path, [{**ROW, "sku": f"S{i}", "store_id": 100 + i} for i in range(3)])
    _scripted_pool(monkeypatch, 0.0)                                       # a second clock read would raise
    out, code = spc.run_check(type("A", (), {"execute": False})())
    assert code == 0 and (out["checked"], out["deferred"]) == (3, 0) and spc.ROTATION_MIN_ROWS >= 3   # never starved


def test_the_check_reports_its_stage_timings_and_quote_stats(monkeypatch, tmp_path):
    _check_fakes(monkeypatch, tmp_path, [{**ROW, "sku": "S0", "store_id": 100}])
    out, _code = spc.run_check(type("A", (), {"execute": False})())
    assert set(out["timing_s"]) == {"inputs_s", "store_s", "quotes_s"} and out["quotes"]["requested"] == 1 and out["quotes"]["calls"] == 1
    assert isinstance(out["itscope"], dict)                                 # the ITScope usage of the run that loaded the inputs


def test_the_execute_check_reports_a_dry_plan_sku_that_is_no_longer_active(monkeypatch, tmp_path):
    rows = [{**ROW, "sku": f"S{i}", "store_id": 100 + i} for i in range(2)]
    _check_fakes(monkeypatch, tmp_path, rows, action="hold")
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    (tmp_path / f"check_{today}T053500Z.json").write_text(json.dumps({"pass": "dry", "results": [{"sku": "S1"}, {"sku": "GONE"}, {"sku": "S0"}]}),
                                                           encoding="utf-8")
    executed = []
    monkeypatch.setattr(spc, "execute", lambda args, out, results, *a: (executed.extend(r["sku"] for r in results) or out, 0))
    out, code = spc.run_check(type("A", (), {"execute": True, "stamp": "x"})())
    assert code == 0 and executed == ["S1", "S0"] and out["plan_dropped"] == 1 and out["mandatory"] == 2   # reported, not silent


def test_the_execute_check_re_proves_exactly_the_dry_pass_products_past_any_budget(monkeypatch, tmp_path):
    rows = [{**ROW, "sku": f"S{i}", "store_id": 100 + i} for i in range(3)]
    _check_fakes(monkeypatch, tmp_path, rows, action="hold")
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    (tmp_path / f"check_{today}T053500Z.json").write_text(json.dumps({"pass": "dry", "results": [{"sku": "S2"}, {"sku": "S0"}]}),
                                                           encoding="utf-8")
    _scripted_pool(monkeypatch, 0.0)                                       # execute has no budget: the pool never reads the clock again
    executed = []
    monkeypatch.setattr(spc, "execute", lambda args, out, results, *a: (executed.extend(r["sku"] for r in results) or out, 0))
    out, code = spc.run_check(type("A", (), {"execute": True, "stamp": "x"})())
    assert code == 0 and executed == ["S2", "S0"] and out["dry_plan"] is True and out["deferred"] == 0   # Codex W5-01


def test_daily_runs_check_only_when_an_apply_receipt_exists(monkeypatch):
    monkeypatch.setattr(moq_daily, "EU_ROUTES_LIVE", True)   # the EU wiring, for when EU is unparked
    calls = []

    def run(name, *args):
        calls.append((name, *args))
        return 0, {"actions": 2}

    assert moq_daily.set_prices_followup(True, run, lambda: "20261109T050000Z", lambda: False, "") is None
    assert calls == []
    step = moq_daily.set_prices_followup(True, run, lambda: "20261109T050000Z", lambda: True, "")
    assert calls == [("set_prices.py", "check"), ("set_prices.py", "check", "--execute", "--stamp", "20261109T050000Z"),
                     ("set_prices.py", "eu", "--execute", "--stamp", "20261109T050000Z", "--refresh-amazon")]   # EU routes, after the check
    assert step["rc"] == 0 and step["set_prices_eu"]["rc"] == 0


def test_daily_eu_step_runs_without_check_actions_and_never_fails_the_uk_step(monkeypatch):
    monkeypatch.setattr(moq_daily, "EU_ROUTES_LIVE", True)   # the EU wiring, for when EU is unparked
    calls = []

    def run(name, *args):
        calls.append((name, *args))
        return (1, {"error": "x"}) if args[0] == "eu" else (0, {"actions": 0})

    step = moq_daily.set_prices_followup(True, run, lambda: "20261123T050000Z", lambda: True, "")
    assert calls == [("set_prices.py", "check"), ("set_prices.py", "eu", "--execute", "--stamp", "20261123T050000Z", "--refresh-amazon")]
    assert step["rc"] == 1 and step["set_prices_check"]["actions"] == 0               # Codex PR 371 R1 #10: an EU failure fails the day
    assert step["set_prices_eu"] == {"products_priced": None, "products_cleared": None, "country_prices": None, "written": None,
                                     "read_back_failures": None, "refused": None, "error": "x", "skipped": None, "rc": 1}
    no_backup = moq_daily.set_prices_followup(True, run, lambda: "", lambda: True, "")
    assert no_backup["rc"] == 1 and no_backup["set_prices_eu"]["refused"] == "backup failed"
    calls.clear()
    failed = moq_daily.set_prices_followup(True, lambda *a: (calls.append(a), (1, {}))[1], lambda: "s", lambda: True, "")
    assert calls == [("set_prices.py", "check"), ("set_prices.py", "eu", "--invalidate", "--execute")]   # no EU pricing on its state,
    assert failed["set_prices_eu"]["rc"] == 1 and failed["rc"] == 1                      # and today's EU approvals are cleared (R4 #1)


def test_daily_dry_run_never_executes_the_check():
    calls = []
    moq_daily.set_prices_followup(False, lambda *a: (calls.append(a), (0, {"actions": 3}))[1], lambda: "s", lambda: True, "")
    assert calls == [("set_prices.py", "check")]


def test_daily_task_uses_the_shared_set_prices_folder(tmp_path, monkeypatch):
    shared = tmp_path / "shared"
    shared.mkdir()
    monkeypatch.setenv("SET_PRICES_OUT", str(shared))
    assert moq_daily.set_prices_out() == shared and moq_daily.set_prices_applied() is False
    (shared / "apply_receipt_20261109T185714Z.json").write_text("{}", encoding="utf-8")
    assert moq_daily.set_prices_applied() is True


def test_daily_task_reads_the_folder_from_its_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("SET_PRICES_OUT", raising=False)
    monkeypatch.setattr(moq_daily, "ROOT", tmp_path)
    (tmp_path / ".env.local").write_text('OTHER=1\nSET_PRICES_OUT="C:/shared/set_prices"\n', encoding="utf-8")
    assert moq_daily.set_prices_out() == Path("C:/shared/set_prices")
    (tmp_path / ".env.local").write_text("OTHER=1\n", encoding="utf-8")
    assert moq_daily.set_prices_out() == tmp_path / "reports" / "t2x_envision" / "set_prices"


def test_daily_task_stops_when_the_shared_folder_is_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("SET_PRICES_OUT", str(tmp_path / "missing"))
    monkeypatch.setattr(moq_daily, "OUT", tmp_path)
    monkeypatch.setattr(moq_daily, "LOG", tmp_path / "daily_runs.jsonl")
    monkeypatch.setattr(moq_daily, "cycle", lambda *a: {"status": "ok", "steps": []})
    monkeypatch.setattr(sys, "argv", ["moq_daily.py", "--execute"])
    moq_daily.main()
    logged = json.loads((tmp_path / "daily_runs.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert logged["status"] == "stopped" and "folder missing" in logged["steps"][-1]["set_prices_check"]["error"]


def test_env_local_value_reads_one_key(tmp_path):
    import moq_sync  # noqa: PLC0415
    assert moq_sync.env_local_value("SET_PRICES_OUT", tmp_path) == ""                        # no file
    (tmp_path / ".env.local").write_text('# SET_PRICES_OUT=C:/old\nA=1\nSET_PRICES_OUT = "C:/shared"\n', encoding="utf-8")
    assert moq_sync.env_local_value("SET_PRICES_OUT", tmp_path) == "C:/shared"               # comment skipped, quotes stripped
    assert moq_sync.env_local_value("MISSING", tmp_path) == ""


def test_set_prices_reads_the_state_folder_from_its_env_file(tmp_path, monkeypatch):     # Codex R1 P2: a hand run in the worktree
    monkeypatch.delenv("SET_PRICES_OUT", raising=False)
    assert sp.state_folder(tmp_path) == tmp_path / "reports" / "t2x_envision" / "set_prices"
    monkeypatch.setattr(sp.moq_sync, "env_local_value", lambda key, root: "C:/shared/set_prices")
    assert sp.state_folder(tmp_path) == Path("C:/shared/set_prices")
    monkeypatch.setenv("SET_PRICES_OUT", str(tmp_path / "env"))                                # the environment wins
    assert sp.state_folder(tmp_path) == tmp_path / "env"


def test_set_prices_out_env_moves_the_state_folder(tmp_path):
    code = "import sys; sys.path.insert(0, sys.argv[1]); import set_prices as sp; print(sp.OUT, sp.PRODUCTS_JSON.parent == sp.OUT)"
    done = subprocess.run([sys.executable, "-c", code, str(REPO / "scripts" / "t2x_envision")], capture_output=True, encoding="utf-8",
                          env={**os.environ, "SET_PRICES_OUT": str(tmp_path)}, timeout=120)
    assert done.stdout.strip() == f"{tmp_path} True", done.stderr[-400:]


def test_feed_parsing_reads_fx_from_the_formula(tmp_path):
    import openpyxl

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["MPN / SKU", "EAN ", "Brand", "Stock", "EU Cost Price", "GBP", "Amazon Price"])
    sheet.append(["OC200", 6935364084233, "TP", 100, 108, "=E2*0.8340765", 125.92])
    path = tmp_path / "feed.xlsx"
    book.save(path)
    got = sp.read_feed(path)
    assert got["fx"] == D("0.8340765") and got["rows"][0]["ean13"] == "6935364084233" and got["rows"][0]["eur"] == D("108")
    assert json.dumps(sp.feed_only_inputs(["6935364084233"], path)[0]["supplier"]["source"]) == '"feed"'


def test_the_product_set_sku_wins_over_a_source_sku():
    got = sp.with_store_skus([{"ean13": "0810084691090", "sku": "W128377755"}, {"ean13": "1", "sku": "X"}], [{"ean13": "0810084691090", "sku": "U6+"}])
    assert [(g["sku"], g["source_sku"]) for g in got] == [("U6+", "W128377755"), ("X", "X")]


# ------------------------------------------------------- supplier choice ----

def offer(name, country, price_gbp, stock):
    return {"name": name, "country": country, "currency": "EUR", "price": price_gbp, "price_gbp": price_gbp, "stock": stock, "source": "fms"}


def test_the_first_offer_whose_stock_covers_its_moq_is_chosen():
    offers = [offer("Dear", "DE", "122.00", 300), offer("Systeam", "NL", "88.00", 1), offer("Mid", "FR", "118.00", 200), offer("Empty", "IT", "80", 0)]
    row = sp.price_product(item(offers_considered=offers), linear_quotes())
    assert row["verdict"] == "price"
    assert row["supplier_choice"]["chosen"]["name"] == "Mid" and row["supplier_choice"]["chosen"]["rank"] == 3
    assert [(s["name"], s["rank"]) for s in row["supplier_choice"]["skipped"]] == [("Empty", 1), ("Systeam", 2)]
    assert "MOQ > stock" in row["supplier_choice"]["skipped"][1]["reason"]
    assert row["stock"] == 200 and row["workings"]["supplier_gbp"] == "118.00"
    assert sp.store_update(row)["stock_quantity"] == min(200, sp.STOCK_CAP_MOQS * row["moq"])   # published stock capped at 10 x MOQ


def test_offers_rank_by_landed_cost_so_a_uk_offer_uses_its_own_basis():
    ranked = sp.candidate_offers({"offers_considered": [offer("EU", "DE", "90.00", 50), offer("UK", "GB", "50.00", 50), offer("??", "CN", "1", 9)]})
    assert [o["offer"]["name"] for o in ranked] == ["UK", "EU", "??"]     # 70 x 0.90 x 1.2 = 79.80 < 90 x 0.60 x 1.2 = 81.00; no basis last
    assert ranked[0]["landed"] == D(50) * sp.UK_PRICE_FACTOR * D("1.2") and ranked[1]["landed"] == D(90) * sp.REAL_PRICE_FACTOR + D(90) * D("0.2")


def test_when_no_offer_meets_its_moq_the_row_holds_on_the_cheapest():
    offers = [offer("A", "DE", "118.00", 2), offer("B", "NL", "119.00", 2)]   # short, and 2 units cannot net 5% after delivery
    row = sp.price_product(item(offers_considered=offers), linear_quotes())
    assert row["verdict"] == "hold" and "MOQ > stock" in row["reason"] and "cheapest of 2 offers" in row["reason"]
    assert row["stock"] == 2 and row["supplier_choice"]["chosen"] is None and len(row["supplier_choice"]["skipped"]) == 2


def test_a_feed_row_is_one_offer():
    row = sp.price_product(item(offers_considered=3), linear_quotes())       # an int count: the single supplier block is the offer
    assert row["verdict"] == "price" and row["supplier_choice"]["chosen"]["rank"] == 1 and row["supplier_choice"]["skipped"] == []


# ------------------------------------------------------- Amazon price rule ----

def test_a_missing_asin_does_not_hold_a_row_with_an_amazon_price():
    row = sp.price_product(item(problems=["no ASIN for EAN", "no in-stock FMS offer", "no FX rate for USD"]), linear_quotes())
    assert row["verdict"] == "price", row["reason"]
    no_price = sp.price_product(item(amazon=None, problems=["no ASIN for EAN", "no Amazon UK price"]), linear_quotes())
    assert no_price["reason"] == "no Amazon price"


def test_a_live_keepa_refresh_counts_as_fresh():
    assert sp.amazon_problem({"price_inc_vat": "125.92", "source": "keepa_live", "age_days": None}) is None
    assert sp.amazon_problem({"price_inc_vat": "125.92", "source": "keepa:snapshot", "age_days": 7.5}) == "stale Amazon price"
    assert sp.amazon_problem({"price_inc_vat": "125.92", "source": "keepa:snapshot", "age_days": None}) == "stale Amazon price"
    assert sp.amazon_problem({"price_inc_vat": "125.92", "source": "keepa:snapshot", "age_days": 2}) is None


def test_feed_row_is_the_only_offer_even_when_db_offers_exist():
    feed = {"name": "feed", "country": "EU", "price_gbp": 90.0, "stock": 100, "source": "feed row 5"}
    db = [{"name": "Systeam", "country": "EU", "price_gbp": 70.0, "stock": 1, "source": "fms"}]
    got = sp.candidate_offers({"supplier": feed, "offers": db})
    assert [c["offer"]["name"] for c in got] == ["feed"]


def test_db_offers_list_is_walked_cheapest_first():
    db = [{"name": "B", "country": "EU", "price_gbp": 80.0, "stock": 100, "source": "fms"},
          {"name": "A", "country": "EU", "price_gbp": 70.0, "stock": 1, "source": "fms"}]
    got = sp.candidate_offers({"supplier": db[1], "offers": db})
    assert [c["offer"]["name"] for c in got] == ["A", "B"]


def test_check_accepts_a_set_prices_row_open_only_on_duty():
    duty_only = "PROVISIONAL - EU to UK target GBP 250 - cost: Set Prices (FMS EU supplier) - provisional: duty not included (add HS Code)"
    assert spc.quantities_needed(product(), 20, duty_only) == [20]
    got = spc.check_row(ROW, fresh(), "20", duty_only, product(), {20: D("30")})
    assert got["action"] != "hold" or "MOQ.gs:" not in got.get("reason", "")


def test_priced_with_headroom_inside_the_ten_percent_line():
    """A price sitting exactly on the 10% line breaks on a penny of DHL quote drift; plan leaves HEADROOM_INC."""
    offer = {"cost": D("118.00"), "basis": sp.cost_basis("EU"), "stock": 500}
    got = sp.price_with_offer(D("125.92"), offer, lambda qs: {q: D("21.04") for q in qs})
    assert got["verdict"] == "price"
    cap = D("125.92") * (1 - sp.UNDERCUT)
    assert D(got["price_inc"]) + D(got["delivery_allowance"]) <= cap - sp.HEADROOM_INC


# ------------------------------------------------- founder: trust my spreadsheet ----

def test_the_applied_spreadsheet_stays_active_and_a_db_apply_clears_it(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "OUT", tmp_path / "out")
    sp.OUT.mkdir()
    feed = tmp_path / "Bestseller.xlsx"
    feed.write_bytes(b"feed-v1")
    record = sp.stage_feed(feed, sp.file_sha256(feed))
    assert sp.active_feed() is None                                     # staged is not active until the apply succeeded
    sp.publish_feed(record, "2026-11-09T14:00:00Z")
    assert sp.active_feed() == Path(record["path"])
    feed.unlink()                                                       # moving the original is harmless: a copy is kept
    assert sp.active_feed() == Path(record["path"])
    sp.publish_feed(None, "2026-11-10T05:30:00Z")                       # an apply without a spreadsheet switches to FMS + Supabase
    assert sp.active_feed() is None and not (sp.OUT / "active_feed.json.tmp").exists()


def test_a_broken_active_spreadsheet_refuses_rather_than_switching_source(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "OUT", tmp_path / "out")
    sp.OUT.mkdir()
    feed = tmp_path / "a.xlsx"
    feed.write_bytes(b"a")
    record = sp.stage_feed(feed, None)
    sp.publish_feed(record, "t1")
    Path(record["path"]).write_bytes(b"tampered")
    with pytest.raises(sp.FeedProblem, match="missing or changed"):
        sp.active_feed()
    (sp.OUT / "active_feed.json").write_text("{half", encoding="utf-8")
    with pytest.raises(sp.FeedProblem, match="unreadable"):
        sp.active_feed()


def test_a_spreadsheet_that_cannot_be_kept_refuses_before_any_store_write(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "OUT", tmp_path / "out")
    sp.OUT.mkdir()
    with pytest.raises(sp.FeedProblem, match="unreadable"):
        sp.stage_feed(tmp_path / "gone.xlsx", None)
    feed = tmp_path / "b.xlsx"
    feed.write_bytes(b"b")
    with pytest.raises(sp.FeedProblem, match="changed since the plan"):
        sp.stage_feed(feed, "0" * 64)


def test_check_refuses_when_the_active_spreadsheet_is_broken(monkeypatch):
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([ROW], []))
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(spc.moq_sync, "moq_load_env", lambda: None)

    def broken():
        raise sp.FeedProblem("active spreadsheet copy missing or changed")

    monkeypatch.setattr(sp, "active_feed", broken)
    monkeypatch.setattr(sp, "load_inputs", lambda *a: pytest.fail("must not fall back to FMS"))
    out, code = spc.run_check(type("A", (), {"execute": True, "stamp": "x"})())
    assert code == 2 and out["refused"] == ["active spreadsheet copy missing or changed"]


def test_check_measures_against_the_active_spreadsheet(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([ROW], []))
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(sp, "active_feed", lambda: tmp_path / "feed.xlsx")
    monkeypatch.setattr(sp, "load_inputs", lambda eans, feed, refresh: (seen.setdefault("feed", feed), ([], "set_prices_sources"))[1])
    monkeypatch.setattr(spc.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(spc, "sheet_moqs", lambda: {})
    monkeypatch.setattr(spc.moq_sync, "woo", lambda: (None, ""))
    monkeypatch.setattr(spc, "fetch_store_by_ids", lambda s, a, ids: {})
    monkeypatch.setattr(sp, "QuoteClient", _batch_client())
    monkeypatch.setattr(sp, "OUT", tmp_path / "out")
    out, _code = spc.run_check(type("A", (), {"execute": False})())
    assert seen["feed"] == tmp_path / "feed.xlsx" and out["feed"] == str(tmp_path / "feed.xlsx")


def test_a_dry_check_counts_tier_rules_as_an_action_so_the_daily_run_executes(monkeypatch, tmp_path):
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([ROW], []))
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(sp, "active_feed", lambda: None)
    monkeypatch.setattr(sp, "load_inputs", lambda eans, feed, refresh: ([fresh()], "set_prices_sources"))
    monkeypatch.setattr(spc.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(spc, "sheet_moqs", lambda: {spc.moq_sync.norm_sku("OC200"): ("20", "OK")})
    monkeypatch.setattr(spc.moq_sync, "woo", lambda: (None, ""))
    monkeypatch.setattr(spc, "fetch_store_by_ids", lambda s, a, ids: {int(p["id"]): p for p in [product(extra_meta=TIERED) | {"sku": "OC200"}]})
    monkeypatch.setattr(sp, "QuoteClient", _batch_client(lambda pid, value, qtys: {20: D("30")}))
    monkeypatch.setattr(sp, "OUT", tmp_path)
    out, code = spc.run_check(type("A", (), {"execute": False})())
    assert code == 0 and out["none"] == 1 and (out["tier_rules"], out["tier_clears"], out["actions"]) == (1, 1, 1)


def test_read_back_fails_when_the_store_returns_no_meta_for_a_tier_clear():
    """Codex P2: a response without meta_data cannot prove the tier rules are gone."""
    update = {"id": 2, "meta_data": [{"key": "_percentage_price_rules", "value": []}, {"key": "_fixed_price_rules", "value": []}]}
    assert sp.store_read_back_failures([update], [{"id": 2}]) == [2]
    assert sp.store_read_back_failures([update], [{"id": 2, "meta_data": []}]) == []


# ------------------------------------------------- shipping included in the price (founder 2026-11-11) ----

def test_shipping_per_piece_is_the_moq_shipment_over_the_moq_rounded_up():
    assert sp.ship_unit_for(D("30"), 20) == D("1.50")
    assert sp.ship_unit_for(D("30.01"), 20) == D("1.51")                     # never below the real cost per piece
    assert sp.shelf_prices(D("92.00"), D("1.50")) == (D("93.50"), D("112.20"))


def test_a_priced_row_carries_its_shipping_and_the_shelf_price_stays_10_percent_below_amazon():
    row = sp.price_product(item(), linear_quotes())
    assert row["verdict"] == "price"
    ship = sp.ship_unit_for(D(row["workings"]["dhl_total_at_moq"]), row["moq"])
    assert D(row["ship_unit_ex"]) == ship and D(row["shelf_ex"]) == D(row["price_ex"]) + ship
    assert D(row["shelf_inc"]) == sp.round2(D(row["shelf_ex"]) * D("1.2")) <= D(row["amazon_inc"]) * D("0.9")
    assert D(row["margin_unit"]) > 0                                         # the margin formula is unchanged: shipping is added last


def test_the_store_gets_the_shelf_price_and_both_parts_as_meta():
    priced = sp.store_update({"store_id": 7, "verdict": "price", "price_ex": "92.00", "ship_unit_ex": "1.50", "stock": 40})
    assert priced["regular_price"] == "93.50" and priced["stock_quantity"] == 40
    assert priced["meta_data"] == TIER_CLEAR + [{"key": "ff_price_ex_ship", "value": "92.00"}, {"key": "ff_ship_unit_ex", "value": "1.50"}] + NL_CLEAR + MAX_CLEAR
    sp.assert_price_only({"update": [priced]})
    held = sp.store_update({"store_id": 7, "verdict": "hold", "stock": None})
    assert held["regular_price"] == "" and held["meta_data"][2:] == [{"key": "ff_price_ex_ship", "value": ""}, {"key": "ff_ship_unit_ex", "value": ""}] + NL_CLEAR
    sp.assert_price_only({"update": [held]})
    with pytest.raises(SystemExit):                                          # never a price on the store without its shipping
        sp.store_update({"store_id": 7, "verdict": "price", "price_ex": "92.00", "stock": None})


def test_the_allow_list_takes_only_well_formed_shipping_meta():
    ok = TIER_CLEAR + [{"key": "ff_price_ex_ship", "value": "92.00"}, {"key": "ff_ship_unit_ex", "value": "1.50"}]
    sp.assert_price_only({"update": [{"id": 1, "regular_price": "93.50", "meta_data": ok}]})
    for bad in (TIER_CLEAR + [{"key": "ff_ship_unit_ex", "value": "abc"}],                       # not a price
                TIER_CLEAR + [{"key": "ff_ship_unit_ex", "value": 1.5}],                          # not a string
                TIER_CLEAR + [{"key": "ff_ship_unit_ex", "value": "1"}, {"key": "ff_ship_unit_ex", "value": "2"}],   # twice
                [{"key": "ff_ship_unit_ex", "value": "1.50"}],                                    # no tier clear
                ok + [{"key": "ff_moq", "value": "5"}]):                                          # any other key
        with pytest.raises(SystemExit):
            sp.assert_price_only({"update": [{"id": 1, "meta_data": bad}]})


def test_read_back_fails_when_the_shipping_meta_did_not_land():
    sent = [sp.store_update({"store_id": 1, "verdict": "price", "price_ex": "92.00", "ship_unit_ex": "1.50", "stock": None})]
    landed = [{"id": 1, "regular_price": "93.50", "sale_price": "", "meta_data": [{"key": "ff_price_ex_ship", "value": "92.00"},
                                                                                   {"key": "ff_ship_unit_ex", "value": "1.50"}]}]
    assert sp.store_read_back_failures(sent, landed) == []
    lost = [landed[0] | {"meta_data": [{"key": "ff_price_ex_ship", "value": "92.00"}]}]
    assert sp.store_read_back_failures(sent, lost) == [1]


def test_check_strips_shipping_from_the_store_price():
    assert spc.base_price_ex(product()) == D("92.00")                         # shelf 93.50 less 1.50 shipping
    assert spc.base_price_ex(legacy_product()) == D("92.00")                  # priced before shipping was included
    assert spc.base_price_ex({"regular_price": "", "meta_data": []}) is None


def test_check_refreshes_shipping_when_the_dhl_cost_per_piece_moves():
    same = spc.check_row(ROW, fresh(), "20", "OK", product(), {20: D("30")})
    assert same["action"] == "none"
    moved = spc.check_row(ROW, fresh(), "20", "OK", product(), {20: D("34")})            # 1.70 per piece now
    assert moved["action"] == "reprice" and moved["reason"] == "shipping per piece refreshed"
    assert (moved["price_ex"], moved["ship_unit_ex"]) == ("92.00", "1.70")
    write = sp.store_update(spc.write_rows([moved], {5: ROW})[0])
    assert write["regular_price"] == "93.70"
    legacy = spc.check_row(ROW, fresh(), "20", "OK", legacy_product(), {20: D("30")})
    assert legacy["action"] == "reprice" and legacy["ship_unit_ex"] == "1.50"           # the first check adds the shipping


# ------------------------------------------------- Supabase record (app.envision_product_pricing) ----

def test_supabase_record_keeps_both_prices_the_shipping_and_the_moq():
    import set_prices_db as db

    priced = {"store_id": 5, "sku": "OC200", "ean13": "6935364084233", "verdict": "price", "price_ex": "92.00", "ship_unit_ex": "1.50",
              "shelf_ex": "93.50", "shelf_inc": "112.20", "moq": 20, "stock": 100}
    rec = db.pricing_record(priced, "2026-11-11T12:00:00Z", "plan.json")
    assert (rec["price_ex_ship"], rec["ship_unit_ex"], rec["shelf_ex"], rec["shelf_inc"], rec["moq"]) == ("92.00", "1.50", "93.50", "112.20", 20)
    held = db.pricing_record({"store_id": 6, "sku": "X", "verdict": "hold", "price_ex": "1", "stock": 3}, "t", "p")
    assert held["verdict"] == "hold" and held["price_ex_ship"] is None and held["shelf_ex"] is None and held["stock"] == 3
    assert set(db.COLUMNS) == set(rec) and "ON CONFLICT (store_id)" in db.upsert_sql()


def test_supabase_record_waits_for_the_migration_and_never_leaks_the_dsn():
    import set_prices_db as db

    class Cur:
        def __init__(self, exists):
            self.exists, self.ran = exists, []

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            self.ran.append(sql)

        def fetchone(self):
            return ("app.envision_product_pricing" if self.exists else None,)

        def executemany(self, sql, rows):
            self.ran.append(("many", len(rows)))

    class Conn:
        def __init__(self, cur):
            self.cur, self.committed = cur, False

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            return self.cur

        def commit(self):
            self.committed = True

    rows = [{"store_id": 5, "sku": "OC200", "verdict": "price", "price_ex": "92.00", "ship_unit_ex": "1.50", "shelf_ex": "93.50", "shelf_inc": "112.20", "moq": 20}]
    missing = Conn(Cur(False))
    assert db.record(rows, "t", "p", connector=lambda: missing) == {"table": db.TABLE, "written": 0, "status": "pending migration"}
    present = Conn(Cur(True))
    assert db.record(rows, "t", "p", connector=lambda: present) == {"table": db.TABLE, "written": 1} and present.committed

    def boom():
        raise RuntimeError("postgresql://user:secret@host/db")

    got = db.record(rows, "t", "p", connector=boom)
    assert got == {"table": db.TABLE, "written": 0, "error": "RuntimeError"} and "secret" not in json.dumps(got)


def test_check_keeps_the_price_with_shipping_inside_the_10_percent_line_codex_r1_p1():
    """Base 92.00 ex VAT, MOQ 20, DHL 20.42, Amazon 124.04: the allowance sum passes (110.40 + 1.23 <= 111.636) but the shelf price
    92.00 + 1.03 = 93.03 ex VAT is 111.64 inc VAT, a penny over the line. The check must lower the price, not keep it."""
    got = spc.check_row(ROW, fresh(amazon="124.04"), "20", "OK", product(ship="1.03"), {20: D("20.42")})
    assert got["action"] == "reprice"
    shelf_inc = sp.shelf_prices(D(got["price_ex"]), D(got["ship_unit_ex"]))[1]
    assert shelf_inc <= D("124.04") * D("0.9") and D(got["price_ex"]) < D("92.00")


# --- Codex PR 249 R1 P1: the daily check uses the Set Prices MOQ for Set Prices products, as moq_sync does ----------------------

def _run_check_with_sheet(monkeypatch, tmp_path, sheet, stock=25):
    from argparse import Namespace
    monkeypatch.setattr(spc, "load_receipts", lambda: [("20261112T203000Z", {"rows": [ROW | {"moq": 20}]})])
    monkeypatch.setattr(spc.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(spc.moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(spc.sp, "active_feed", lambda: None)
    monkeypatch.setattr(spc.sp, "load_inputs", lambda eans, feed, refresh: ([fresh(stock=stock)], "test"))
    monkeypatch.setattr(spc, "fetch_store_by_ids", lambda session, api, ids: {int(p["id"]): p for p in [product() | {"stock_quantity": stock}]})   # published = supplier
    monkeypatch.setattr(spc, "sheet_moqs", lambda: {spc.moq_sync.norm_sku("OC200"): sheet})
    monkeypatch.setattr(spc.sp, "QuoteClient", _batch_client(lambda pid, value, need: {q: D("30") for q in need}))
    monkeypatch.setattr(spc.sp, "OUT", tmp_path)
    out, _code = spc.run_check(Namespace(execute=False, stamp=None))
    return out, json.loads(sorted(tmp_path.glob("check_*.json"))[-1].read_text(encoding="utf-8"))["results"][0]


@pytest.mark.parametrize("sheet", [("30", "OK - EU to UK target GBP 250"),   # sheet MOQ above stock 25
                                   ("20", "Not viable: x"),                  # non-enforced sheet status
                                   ("10", "OK - EU to UK target GBP 250"),   # sheet MOQ below: wrong shipping basis
                                   ("", "")])                                # MOQ.gs has not run
def test_the_daily_check_judges_a_set_prices_product_at_its_proven_moq(monkeypatch, tmp_path, sheet):
    out, result = _run_check_with_sheet(monkeypatch, tmp_path, sheet)
    assert out["none"] == 1 and out["hold"] == 0 and out["reprice"] == 0 and out["wait"] == 0
    assert result["moq"] == "20" and result["status"] == spc.moq_sync.SET_PRICES_STATUS_TEXT and not result.get("store_moq_not_synced")


def test_a_reprice_must_still_reach_gbp_250_at_a_proven_moq():
    tiny = spc.check_row(ROW, fresh(), "2", "OK", product("94.43", ff="2", wc="2"), {2: D("3")}, proven=True)
    assert tiny["action"] == "hold" and "below GBP 250" in tiny["reason"]


def test_a_moq_tab_quantity_keeps_its_old_reprice_behaviour():   # Codex PR 249 R2 P2: the GBP 250 guard is for proven MOQs only
    tab = spc.check_row(ROW, fresh(), "2", "OK", product("94.43", ff="2", wc="2"), {2: D("3")})
    assert tab["action"] == "reprice" and tab["moq_proven"] is False


def test_a_reprice_receipt_row_records_a_proven_moq_only():
    res = {"action": "reprice", "store_id": 5, "stock": 10, "amazon_inc": "125.92", "price_ex": "90.00", "price_inc": "108.00",
           "ship_unit_ex": "1.50", "supplier_gbp_visible": "75.00", "supplier_location": "EU", "moq": "20"}
    assert spc.write_rows([res | {"moq_proven": True}], {5: ROW})[0]["moq"] == 20
    assert "moq" not in spc.write_rows([res], {5: ROW})[0]                              # a MOQ tab quantity is not a proof


def test_a_shipping_refresh_never_turns_a_tab_moq_into_set_prices_proof():   # Codex PR 249 R2 P1 reproduction
    receipts = [("20261112T100000Z", {"rows": [ROW]})]                                  # priced, no proven MOQ
    assert spc.moq_sync.set_prices_moqs(receipts) == {}
    res = spc.check_row(ROW, fresh(), "2", "OK", product(ff="2", wc="2", ship="1.50"), {2: D("2")})
    assert res["action"] == "reprice" and res["reason"] == "shipping per piece refreshed"
    receipts.append(("20261113T054300Z", {"rows": [sp.applied_row(r) for r in spc.write_rows([res], {5: ROW})]}))
    assert spc.moq_sync.set_prices_moqs(receipts) == {}                                 # the MOQ tab still governs this product
    proven = spc.check_row(ROW, fresh(), "20", spc.moq_sync.SET_PRICES_STATUS_TEXT, product(ship="9.99"), {20: D("30")}, proven=True)
    receipts = [("20261112T100000Z", {"rows": [ROW | {"moq": 20}]}),
                ("20261113T054300Z", {"rows": [sp.applied_row(r) for r in spc.write_rows([proven], {5: ROW})]})]
    assert proven["action"] == "reprice" and spc.moq_sync.set_prices_moqs(receipts) == {5: 20}   # a real proof carries forward


def test_qogita_uk_account_cost_rule():
    """Founder 2026-11-14: Qogita via the UK account - cost = price ex VAT (20% reclaimed), no import VAT on freight, the flat-rate VAT share; rate."""
    q = sp.cost_basis("EU", sp.COST_RULE_QOGITA_UK)
    assert q["location"] == "UK" and q["factor"] == 1 and q["vat"] == 0 and q["import"] is False and q["rule"] == sp.COST_RULE_QOGITA_UK
    assert sp.cost_basis("EU")["factor"] == sp.get_factor("real_price_factor_eu")           # no rule: unchanged
    e = sp.unit_economics(D("100"), D("150"), D("10"), q)
    assert e["import_price"] == D("100") and e["flat_rate"] == D(150) * sp.FLAT_RATE_VAT and e["import_vat_on_freight_duty"] == 0
    assert e["net_gp_unit"] == D(150) * (1 - sp.FLAT_RATE_VAT) - D(110)                       # 150 - 100 - 12 - 10
    offers = sp.candidate_offers({"offers": [{"country": "UK", "cost_rule": sp.COST_RULE_QOGITA_UK, "price_gbp": 100, "stock": 9},
                                             {"country": "EU", "price_gbp": 120, "stock": 9}]})
    assert [o["landed"] for o in offers] == sorted([D(100), D(120) * sp.REAL_PRICE_FACTOR + D(120) * D("0.2")])  # PR 957: VAT on Buy


def test_sheet_location_marks_qogita_rows():
    """Codex PR 288 R1 P2: the MOQ sheet must not cost a Qogita row as an ordinary UK supplier (x0.90 + 20%)."""
    assert sp.sheet_location(sp.cost_basis("EU", sp.COST_RULE_QOGITA_UK)) == "QOGITA"
    assert sp.sheet_location(sp.cost_basis("GB")) == "UK" and sp.sheet_location(sp.cost_basis("DE")) == "EU"


def test_check_keeps_the_qogita_sheet_location():
    """Codex PR 288 R2 P2: a check reprice and a shipping refresh write QOGITA, never UK, for a Qogita pick."""
    offers = sp.candidate_offers({"offers": [{"country": "UK", "cost_rule": sp.COST_RULE_QOGITA_UK, "price_gbp": 50, "stock": 100}]})
    broken = spc.sheet_verdict(offers, True, 5, "OK", D("230.00"), D("240.00"), True, {5: D("20")}, proven=True)
    assert broken["action"] == "reprice" and broken["supplier_location"] == "QOGITA" and broken["pick_location"] == "QOGITA"
    holds = spc.sheet_verdict(offers, True, 5, "OK", D("150.00"), D("240.00"), True, {5: D("20")}, proven=True)
    assert holds["action"] == "none" and holds["pick_location"] == "QOGITA"
# ------------------------------------------------- founder 2026-11-14: hourly pricing for the go-live list ----

def test_published_stock_never_exceeds_the_supplier_stock_or_ten_moqs():
    for stock, moq in ((95, 7), (40, 7), (3, 7), (200, 17), (17, 17)):
        row = {"store_id": 1, "sku": "X", "verdict": "price", "price_ex": "10.00", "ship_unit_ex": "1.00", "stock": stock, "moq": moq}
        got = sp.store_update(row)["stock_quantity"]
        assert got <= stock and got <= sp.STOCK_CAP_MOQS * moq and got == min(stock, sp.STOCK_CAP_MOQS * moq)


def test_a_check_reprice_without_a_proven_moq_still_caps_stock_but_carries_no_proof():
    moved = spc.check_row(ROW | {"stock": 500}, fresh(stock=500), "20", "OK", product(), {20: D("34")})
    assert moved["action"] == "reprice" and moved["moq_proven"] is False
    row = spc.write_rows([moved], {5: ROW})[0]
    assert "moq" not in row and row["cap_moq"] == 20                                    # capped, never a proven MOQ
    assert sp.store_update(row)["stock_quantity"] == min(500, sp.STOCK_CAP_MOQS * 20)
    assert "cap_moq" not in sp.applied_row(row)                                          # not kept in the receipt


def test_only_passing_input_failures_are_transient_holds():
    assert sp.transient_hold({"verdict": "hold", "reason": "stale Amazon price"})
    assert sp.transient_hold({"verdict": "hold", "reason": "no DHL quote for 12 units"})
    assert sp.transient_hold({"verdict": "hold", "reason": "MOQ minimum not proven (cheapest of 3 offers; none could meet its MOQ)"})
    for real in ("no stock", "margin per unit <= 0", "10% rule not met after delivery allowance", "MOQ > stock (12 > 3)",
                 "supplier minimum order value GBP 100 not met at MOQ 2 (GBP 50)", "no supplier offer"):
        assert not sp.transient_hold({"verdict": "hold", "reason": real}), real
    assert not sp.transient_hold({"verdict": "price", "reason": "stale Amazon price"})


def test_the_set_prices_status_says_itscope_and_zero_duty_and_is_ok():
    text = spc.moq_sync.SET_PRICES_STATUS_TEXT
    assert "ITScope API" in text and "FMS" not in text and "duty: zero" in text and "import VAT included" in text
    assert spc.moq_sync.status_class(text) == "ok" == spc.moq_sync.SET_PRICES_KIND
    assert spc.moq_sync.set_prices_meta(12)["ff_moq_status"] == "ok"
    legacy = "PROVISIONAL - EU to UK target GBP 250 - cost: Set Prices (FMS EU supplier) - provisional: duty not included (add HS Code)"
    assert spc.moq_sync.status_class(legacy) == "provisional_duty"                      # an old tab row still reads as before


def test_apply_cli_and_plan_cli_take_the_hourly_flags(monkeypatch):
    seen = {}
    monkeypatch.setattr(sp, "run_plan", lambda a: seen.setdefault("plan", a) and {} or {})
    monkeypatch.setattr(sp, "run_apply", lambda a: (seen.setdefault("apply", a) and {} or {}, 0))
    sp.main(["plan", "--ean", "1", "--refresh-amazon", "--refresh-all", "--refresh-cap", "100"])
    sp.main(["apply", "--plan", "p.json", "--stamp", "20261114T120000Z", "--keep-transient-holds"])
    assert (seen["plan"].refresh_all, seen["plan"].refresh_cap) == (True, 100.0) and seen["apply"].keep_transient_holds is True


# ------------------------------------------------- Codex PR 291 R1: transient holds, keep check, MOQ with the price ----

def kept_row(**over):
    row = {"verdict": "hold", "reason": "Amazon not refreshed this hour", "store_id": 5, "sku": "OC200",
           "usable_offers": [{"name": "x", "cost": "106.20", "location": "EU", "stock": 100}],
           "current_price_ex_ship": "100.00", "current_ship_unit_ex": "1.50", "current_moq": 20, "current_ex": "101.50", "current_sale_ex": ""}
    row = row | over
    if "keep_quotes" not in over and row.get("current_moq") and row.get("usable_offers"):   # Full QA BIZ-02: today's quotes, flat per piece
        top = sp.keep_top(row)
        row["keep_quotes"] = {str(b): str(D("1.50") * b) for _a, b in sp.quantity_segments(int(row["current_moq"]), top)} if top else {}
    return row


def test_a_hold_is_transient_only_when_every_reason_is():
    assert sp.transient_hold({"verdict": "hold", "reason": "stale Amazon price; no DHL quote for 9 units"})
    assert not sp.transient_hold({"verdict": "hold", "reason": "stale Amazon price; no stock"})                 # Codex R1 P1 reproduction
    assert not sp.transient_hold({"verdict": "hold", "reason": "Amazon not refreshed this hour; margin per unit <= 0"})
    assert sp.transient_hold({"verdict": "hold", "reason": "CRM_ADMIN_DATABASE_URL unavailable: OperationalError"})   # Codex R1 P2
    assert sp.transient_hold({"verdict": "hold", "reason": "keepa_dynamic query failed: OperationalError"})
    assert not sp.transient_hold({"verdict": "hold", "reason": ""})


def test_a_kept_price_must_still_cover_the_moq_and_make_250_on_todays_cost():
    assert sp.keep_problem(kept_row()) is None
    assert "covers the store MOQ" in sp.keep_problem(kept_row(usable_offers=[{"cost": "106.20", "location": "EU", "stock": 5}]))
    assert "below GBP 250" in sp.keep_problem(kept_row(usable_offers=[{"cost": "130.50", "location": "EU", "stock": 100}]))   # cost rose
    assert "no usable supplier offer" in sp.keep_problem(kept_row(usable_offers=None))
    cheap_small = [{"cost": "80.00", "location": "EU", "stock": 2}, {"cost": "106.20", "location": "EU", "stock": 100}]
    assert sp.keep_problem(kept_row(usable_offers=cheap_small)) is None              # the covering offer is checked, as the pricer walks
    assert "unknown" in sp.keep_problem(kept_row(current_moq=None))


def test_mark_unrefreshed_holds_only_products_without_a_live_price():
    items = [{"amazon": {"source": "keepa_live"}, "problems": []}, {"amazon": {"source": "keepa:db", "age_days": 1}, "problems": []},
             {"amazon": None, "problems": ["x"]}]
    sp.mark_unrefreshed(items)
    assert [i["problems"] for i in items] == [[], [sp.NOT_REFRESHED], ["x", sp.NOT_REFRESHED]]
    row = sp.price_product(item(problems=[sp.NOT_REFRESHED]), linear_quotes())
    assert row["verdict"] == "hold" and sp.transient_hold(row) and row["usable_offers"][0]["cost"] == "106.20"


def test_the_hourly_write_carries_the_moq_with_the_price_and_the_guard_checks_it():
    row = {"store_id": 1, "sku": "X", "verdict": "price", "price_ex": "10.00", "ship_unit_ex": "1.00", "stock": 50, "moq": 8, "moq_proven": True}
    daily = sp.store_update(row)
    hourly = sp.store_update(row, with_moq=True)
    assert not [m for m in daily["meta_data"] if m["key"] in sp.MOQ_META_KEYS]
    assert {m["key"]: m["value"] for m in hourly["meta_data"] if m["key"] in sp.MOQ_META_KEYS} == sp.moq_sync.set_prices_meta(8)
    sp.assert_price_only({"update": [daily, hourly]})
    bad = hourly | {"meta_data": [m if m["key"] != "_wcmmq_min_qty" else {"key": "_wcmmq_min_qty", "value": "2"} for m in hourly["meta_data"]]}
    with pytest.raises(SystemExit):
        sp.assert_price_only({"update": [bad]})                                         # MOQ meta must agree with itself
    held = sp.store_update(row | {"verdict": "hold"}, with_moq=True)
    assert not [m for m in held["meta_data"] if m["key"] in sp.MOQ_META_KEYS]          # a hold never sets an MOQ
    store_ok = {"id": 1, "regular_price": "11.00", "sale_price": "", "manage_stock": True, "stock_quantity": 50,
                "meta_data": [{"key": k, "value": v} for k, v in sp.moq_sync.set_prices_meta(8).items()]
                + [{"key": sp.META_PRICE_EX_SHIP, "value": "10.00"}, {"key": sp.META_SHIP_UNIT, "value": "1.00"}]}
    assert sp.store_read_back_failures([hourly], [store_ok]) == []
    stale = store_ok | {"meta_data": [m if m["key"] != "ff_moq" else {"key": "ff_moq", "value": "4"} for m in store_ok["meta_data"]]}
    assert sp.store_read_back_failures([hourly], [stale]) == [1]                      # an MOQ that did not land fails the read-back


def test_codex_r2_a_kept_price_needs_no_sale_matching_parts_and_an_enforced_moq():
    assert "sale price" in sp.keep_problem(kept_row(current_sale_ex="1.00"))            # R2 P1: a live sale price is never kept
    assert "does not match" in sp.keep_problem(kept_row(current_ex="150.00"))
    enforced = {"ff_moq": "20", "_wcmmq_min_qty": "20", "_wcmmq_enable": "yes", "envision_enquiry_only": ""}

    def joined(**meta):
        product = {"id": 5, "sku": "OC200", "meta_data": [{"key": k, "value": v} for k, v in (enforced | meta).items()]}
        return sp.join_store({"sku": "OC200", "ean13": ""}, [product])["store"]["moq"]
    assert joined() == 20
    assert joined(_wcmmq_enable="") is None and joined(_wcmmq_min_qty="") is None    # R2 P1: not enforced at checkout -> unknown
    assert joined(_wcmmq_min_qty="2") is None and joined(envision_enquiry_only="yes") is None
    assert "unknown" in sp.keep_problem(kept_row(current_moq=None))


def test_codex_r2_a_kept_product_is_rewritten_with_todays_capped_stock_and_its_moq():
    problem, covering = sp.keep_check(kept_row(usable_offers=[{"name": "A", "cost": "106.20", "location": "EU", "stock": 30}]))
    assert problem is None and covering["stock"] == 30
    update = sp.kept_update(kept_row(), covering)
    assert update["regular_price"] == "101.50" and update["sale_price"] == ""          # same shelf price, sale cleared
    assert update["stock_quantity"] == 30                                               # not the stale published figure
    assert {m["key"]: m["value"] for m in update["meta_data"] if m["key"] in sp.MOQ_META_KEYS} == sp.moq_sync.set_prices_meta(20)
    sp.assert_price_only({"update": [update]})
    big = sp.kept_update(kept_row(), {"stock": 900})
    assert big["stock_quantity"] == sp.STOCK_CAP_MOQS * 20


def test_moq_search_respects_pack_multiple_and_minimum():
    """Founder 2026-11-14: Qogita sells only in multiples of `unit`, and a seller minimum order value sets the smallest quantity."""
    flat = lambda qs: {q: D("0") for q in qs}   # noqa: E731
    assert sp.moq_search(D("25"), 500, flat)["moq"] == 10                       # unchanged without pack / minimum
    assert sp.moq_search(D("25"), 500, flat, step=6)["moq"] == 12               # 10 rounded up to a pack of 6
    assert sp.moq_search(D("25"), 500, flat, min_qty=40)["moq"] == 40           # the seller minimum lifts it
    assert sp.moq_search(D("25"), 500, flat, min_qty=40, step=6)["moq"] == 42
    asked = []
    sp.moq_search(D("25"), 500, lambda qs: asked.extend(qs) or {q: D("1000") for q in qs}, step=5)
    assert asked and all(q % 5 == 0 for q in asked)                             # only whole packs are quoted
    assert sp.moq_search(D("25"), 41, flat, min_qty=40, step=6)["moq"] is None   # 42 > stock


def test_order_rules_only_for_qogita():
    qog = {"cost": D("12.50"), "basis": sp.cost_basis("UK", sp.COST_RULE_QOGITA_UK), "offer": {"unit": 6, "mov_gbp": 500}}
    assert sp.order_rules(qog) == (6, 42)                                       # 500 / 12.50 = 40 -> 42 (whole packs of 6)
    its = {"cost": D("12.50"), "basis": sp.cost_basis("DE"), "offer": {"unit": 6, "mov_gbp": 500}}
    assert sp.order_rules(its) == (1, 1)                                         # ITScope search unchanged
    assert sp.order_rules({"cost": D("12.50"), "basis": qog["basis"], "offer": {}}) == (1, 1)


def test_qogita_preorder_is_noted():
    assert sp.offer_notes({"offer": {"preorder": True, "delivery_weeks": 2}}) == ["supplier pre-order (delivery 2 weeks)"]
    assert sp.offer_notes({"offer": {}}) == []


def test_keep_check_honours_qogita_pack_and_minimum():
    """Codex PR 297 R1 P1: a kept price must not republish a store MOQ the Qogita seller cannot sell (not whole packs, below its
    minimum order value), and the stored offer keeps its cost rule (no x0.90 + 20% on a Qogita cost)."""
    offer = {"name": "Qogita API", "cost": "10", "location": "UK", "stock": 100, "cost_rule": sp.COST_RULE_QOGITA_UK, "unit": 6, "mov_gbp": 500}
    row = {"usable_offers": [offer], "current_price_ex_ship": "40", "current_ship_unit_ex": "2", "current_moq": 5,
           "current_ex": str(sp.shelf_prices(D("40"), D("2"))[0])}
    why, covering = sp.keep_check(row)
    assert covering is None and "whole packs" in why
    assert sp.qty_fits(sp.as_candidate(offer), 54) and not sp.qty_fits(sp.as_candidate(offer), 48)
    assert sp.as_candidate(offer)["basis"]["factor"] == 1                  # Qogita cost rule kept: no x0.90


def test_check_holds_a_moq_the_qogita_seller_cannot_sell():
    """Codex PR 297 R1 P1: the daily check picks only an offer that can sell the authoritative MOQ in whole packs at its minimum."""
    offers = sp.candidate_offers({"offers": [{"country": "UK", "cost_rule": sp.COST_RULE_QOGITA_UK, "price_gbp": 10, "stock": 100,
                                              "unit": 6, "mov_gbp": 500}]})
    got = spc.sheet_verdict(offers, True, 1, "OK", D("150.00"), D("240.00"), True, {1: D("20")}, proven=True)
    assert got["action"] == "hold" and "whole packs" in got["reason"]
    ok = spc.sheet_verdict(offers, True, 54, "OK", D("150.00"), D("240.00"), True, {54: D("20")}, proven=True)
    assert ok["action"] == "none"


def test_check_row_holds_a_store_moq_outside_the_pack(monkeypatch):
    """Codex PR 297 R2 P1: recorded MOQ 54 fits (packs of 6, GBP 500 at GBP 10) but the store enforces 55 -> hold."""
    fresh = {"offers": [{"country": "UK", "cost_rule": sp.COST_RULE_QOGITA_UK, "price_gbp": 10, "stock": 100, "unit": 6, "mov_gbp": 500}],
             "amazon": {"price_inc_vat": "240.00", "source": "keepa_live"}}
    product = {"id": 1, "regular_price": "150.00", "meta_data": [{"key": "ff_moq", "value": "55"}, {"key": "_wcmmq_min_qty", "value": "55"}]}
    monkeypatch.setattr(spc, "base_price_ex", lambda p: D("120.00"))
    row = {"sku": "Q1", "ean13": "1", "store_id": 1, "amazon_inc": "240.00"}
    got = spc.check_row(row, fresh, "54", sp.moq_sync.SET_PRICES_STATUS_TEXT if hasattr(sp, "moq_sync") else "OK", product,
                        {54: D("20"), 55: D("20")}, proven=True)
    assert got["action"] == "hold" and "store MOQ 55" in got["reason"]


# ------------------------------------- founder 2026-11-19: lowest new offer with no Buy Box; GBP 250, or 5% if stock is short ----

import set_prices_keepa as spk  # noqa: E402


def keepa_current(**by_csv):
    current = [-1] * 19
    for index, pence in by_csv.items():
        current[int(index.lstrip("c"))] = pence
    return {"asin": "B0TEST", "stats": {"current": current}}


def test_with_no_buy_box_the_amazon_price_is_the_lowest_new_offer():
    fetched = datetime(2026, 11, 19, 17, 0, tzinfo=timezone.utc)
    usw = spk.buy_box_from_record(keepa_current(c1=11570), fetched)          # USW-Lite-8-PoE on 2026-11-19: only csv 1 present
    assert usw["price_inc_vat"] == 115.70 and usw["basis"].startswith("lowest_new (csv 1")
    lowest = spk.buy_box_from_record(keepa_current(c0=12000, c1=11900, c7=11800, c10=12500), fetched)
    assert lowest["price_inc_vat"] == 118.00 and "csv 7" in lowest["basis"]  # the lowest of Amazon's own and every new offer
    amazon = spk.buy_box_from_record(keepa_current(c0=11000, c1=11900), fetched)
    assert amazon["price_inc_vat"] == 110.00 and amazon["basis"].startswith("amazon (csv 0")
    buy_box = spk.buy_box_from_record(keepa_current(c18=13000, c1=9000), fetched)
    assert buy_box["price_inc_vat"] == 130.00 and buy_box["basis"].startswith("buy_box")   # a Buy Box still wins
    assert spk.buy_box_from_record(keepa_current(), fetched) is None


def test_stock_short_of_250_is_priced_at_5_percent_per_unit():
    row = sp.price_product(item(stock=5), linear_quotes())   # 5 units cannot make GBP 250 even before shipping (12 needed)
    assert row["verdict"] == "price", row["reason"]
    assert row["moq_rule"] == sp.MOQ_RULE_PCT and row["moq"] <= 5
    assert D(row["margin_unit"]) >= sp.MIN_UNIT_MARGIN_PCT * D(row["shelf_ex"])
    assert D(row["shelf_inc"]) <= D("125.92") * (1 - sp.UNDERCUT)                # the 10% rule still holds with shipping in
    assert any("5% profit per unit" in n for n in row["notes"])
    smaller = sp.price_product(item(stock=row["moq"] - 1), linear_quotes())      # the MOQ is the smallest passing quantity
    assert smaller["verdict"] == "hold"


def test_the_5_percent_moq_is_judged_at_its_own_price_after_delivery():
    for stock in (4, 5, 8, 11):
        row = sp.price_product(item(stock=stock), linear_quotes())
        econ = sp.unit_economics(D(row["workings"]["supplier_gbp"]), D(row["price_inc"]), D(row["workings"]["dhl_total_at_moq"]) / row["moq"], EU)
        assert econ["net_gp_unit"] >= sp.MIN_UNIT_MARGIN_PCT * D(row["shelf_ex"]), stock
        assert D(row["price_inc"]) + D(row["delivery_allowance"]) <= D("125.92") * (1 - sp.UNDERCUT)


def test_a_product_that_can_reach_250_never_drops_to_5_percent():
    assert sp.price_product(item(stock=100), linear_quotes())["moq_rule"] == sp.MOQ_RULE_TARGET
    reach = sp.price_product(item(stock=15), linear_quotes())      # 15 units make GBP 250 at their own price after delivery
    assert reach["moq_rule"] == sp.MOQ_RULE_TARGET and D(reach["margin_total"]) >= 250 and "stock_short" not in reach


def test_a_shortage_caused_by_delivery_is_short_too():   # Codex R1 P2: 14 units make GBP 250 before shipping, never after it
    row = sp.price_product(item(stock=14), linear_quotes())
    assert row["verdict"] == "price" and row["moq_rule"] == sp.MOQ_RULE_PCT and row["stock_short"] == {"offers": 1, "reachable": [False]}
    unproven = sp.price_product(item(stock=14), lambda qs: {q: (None if q == 14 else D("21") + D("0.60") * q) for q in qs})
    assert unproven["verdict"] == "hold" and "no DHL quote" in unproven["reason"] and "stock_short" not in unproven   # proves nothing
    assert sp.target_reachable(D("125.92"), sp.candidate_offers(item(stock=20))[0], lambda qs: {q: None for q in qs}) is None


def test_below_5_percent_or_without_a_dhl_quote_the_short_product_holds():
    thin = sp.price_product(item(stock=5, cost="121.50"), linear_quotes())
    assert thin["verdict"] == "hold" and "nets 5% per unit" in thin["supplier_choice"]["skipped_pct5"][0]["reason"]
    no_quote = sp.price_product(item(stock=5), lambda qs: {q: None for q in qs})
    assert no_quote["verdict"] == "hold"


def test_every_offer_short_or_without_margin_lets_the_5_percent_pass_run():
    offers = [offer("Cheap", "DE", "106.20", 4), offer("Dear", "NL", "180.00", 500)]   # the large-stock offer makes nothing per unit
    row = sp.price_product(item(offers_considered=offers), linear_quotes())
    assert row["verdict"] == "price" and row["moq_rule"] == sp.MOQ_RULE_PCT and row["supplier_choice"]["chosen"]["name"] == "Cheap"
    offers = [offer("Cheap", "DE", "106.20", 4), offer("Mid", "NL", "82.80", 300)]     # another offer could reach GBP 250
    row = sp.price_product(item(offers_considered=offers), linear_quotes())
    assert row["moq_rule"] == sp.MOQ_RULE_TARGET and row["supplier_choice"]["chosen"]["name"] == "Mid"


def test_stock_short_is_the_before_shipping_bound_on_every_offer():
    assert sp.stock_short([(D("20"), 12)]) is True and sp.stock_short([(D("21"), 12)]) is False   # 240 < 250 <= 252
    assert sp.stock_short([(D("20"), 12), (D("-3"), 900)]) is True     # an offer with no margin cannot reach GBP 250 either
    assert sp.stock_short([(D("20"), 12), (None, 5)]) is False          # unknown: not short (fail closed to GBP 250)
    assert sp.stock_short([]) is False


def test_margin_rule_allows_5_percent_only_when_stock_is_short():
    assert sp.margin_rule_problem(D("13"), 20, D("100"), short=False) is None              # GBP 260
    assert "below GBP 250" in sp.margin_rule_problem(D("6"), 3, D("100"), short=False)
    assert sp.margin_rule_problem(D("5"), 3, D("100"), short=True) is None                 # 5.00 = 5% of 100
    assert "below 5%" in sp.margin_rule_problem(D("4.99"), 3, D("100"), short=True)


def test_a_kept_price_on_short_stock_needs_5_percent_not_250():
    short = [{"cost": "106.20", "location": "EU", "stock": 5}]
    assert sp.keep_problem(kept_row(usable_offers=short, current_moq=3)) is None           # about GBP 19 a unit, 5 in stock
    assert "below 5%" in sp.keep_problem(kept_row(usable_offers=[{"cost": "135.00", "location": "EU", "stock": 5}], current_moq=3))


def test_a_daily_reprice_on_short_stock_needs_5_percent_not_250():
    ok = spc.check_row(ROW, fresh(stock=2), "2", "OK", product("94.43", ff="2", wc="2"), {2: D("3")}, proven=True)
    assert ok["action"] == "reprice"
    thin = spc.check_row(ROW, fresh(stock=2, cost="126"), "2", "OK", product("94.43", ff="2", wc="2"), {2: D("3")}, proven=True)
    assert thin["action"] == "hold" and "below 5%" in thin["reason"]


def test_a_recheck_never_lowers_a_product_that_can_reach_250_to_5_percent():   # Codex R1 P1 reproduction
    flat10 = lambda qs: {q: D("10") for q in qs}   # noqa: E731
    priced = sp.price_product(item(stock=13), flat10)
    assert priced["moq_rule"] == sp.MOQ_RULE_TARGET and priced["moq"] == 13 and D(priced["margin_total"]) >= 250
    stale_small = kept_row(usable_offers=[{"cost": "106.20", "location": "EU", "stock": 13}], usable_offers_total=1, current_moq=2,
                           current_price_ex_ship="92.00", current_ship_unit_ex="5.00", current_ex="97.00", amazon_inc="125.92")
    assert "below GBP 250" in sp.keep_problem(stale_small)
    daily = spc.check_row(ROW, fresh(stock=13), "2", "OK", product("94.43", ff="2", wc="2", ship="5.00"), {2: D("10")}, proven=True)
    assert daily["action"] == "hold" and "below GBP 250" in daily["reason"]


def test_a_truncated_offer_list_never_proves_stock_short():
    short = [{"cost": "106.20", "location": "EU", "stock": 5}]
    assert sp.keep_problem(kept_row(usable_offers=short, usable_offers_total=1, current_moq=3)) is None
    assert "below GBP 250" in sp.keep_problem(kept_row(usable_offers=short, usable_offers_total=9, current_moq=3))


def test_gbp_250_reachable_at_its_own_price_is_priced_there_not_at_5_percent():
    quotes = lambda qs: {q: D("40") + D("0.5") * q for q in qs}   # noqa: E731 - the allowance loop overshoots and holds here
    loop = sp.price_with_offer(D("125.92"), sp.candidate_offers(item(stock=13, cost="99"))[0], quotes)
    assert loop["verdict"] == "hold"
    row = sp.price_product(item(stock=13, cost="99"), quotes)
    assert row["verdict"] == "price" and row["moq_pass"] == sp.PASS_EXACT and row["moq_rule"] == sp.MOQ_RULE_TARGET
    assert row["moq"] == 13 and D(row["margin_total"]) >= 250 and row["stock_short"]["reachable"] == [True]
    assert D(row["shelf_inc"]) <= D("125.92") * (1 - sp.UNDERCUT)


# ---------------------------------------- Codex certification R1 (2026-11-20): the daily check verifies the floor on an unchanged price ----

def _cert_product(price, ff="20", ship="1.50"):
    meta = [{"key": "ff_moq", "value": ff}, {"key": "_wcmmq_min_qty", "value": ff}, {"key": "envision_enquiry_only", "value": ""},
            {"key": "_wcmmq_enable", "value": "yes"}, {"key": "ff_price_ex_ship", "value": price}, {"key": "ff_ship_unit_ex", "value": ship}]
    return {"id": 5, "regular_price": str(D(price) + D(ship)), "meta_data": meta, "manage_stock": True, "stock_quantity": 100}


def test_the_daily_check_holds_an_unchanged_price_whose_cost_rose():
    ok = spc.check_row(ROW, fresh(), "20", "OK", _cert_product("92.00"), {20: D("30")}, proven=True)
    assert ok["action"] == "none"
    loss = spc.check_row(ROW, fresh(cost="135"), "20", "OK", _cert_product("92.00"), {20: D("30")}, proven=True)   # Codex R1-COST-RISE
    assert loss["action"] == "hold" and "no margin" in loss["reason"]
    thin = spc.check_row(ROW, fresh(cost="126"), "20", "OK", _cert_product("92.00"), {20: D("30")}, proven=True)
    assert thin["action"] == "hold" and "below GBP 250" in thin["reason"]
    tab_moq = spc.check_row(ROW, fresh(cost="127.80"), "20", "OK", _cert_product("92.00"), {20: D("30")}, proven=False)
    # Full QA 2026-11-23: every live price, whatever set its MOQ, must clear the never-lose floor for the quantities it serves
    assert tab_moq["action"] == "hold" and "proven only up to" in tab_moq["reason"]


def test_the_daily_check_holds_an_unchanged_price_whose_delivery_rose():
    dear = spc.check_row(ROW, fresh(), "20", "OK", _cert_product("92.00"), {20: D("420")}, proven=True)
    assert dear["action"] != "none"


def test_apply_reports_a_supabase_record_that_did_not_land(monkeypatch, tmp_path):
    import types
    row = sp.price_product(item(stock=100), linear_quotes()) | {"store_id": 1, "sku": "A"}
    plan = {"step": "set_prices_plan", "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "feed": None, "rows": [row],
            "hash": sp.rows_hash([row])}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.setattr(sp, "OUT", tmp_path)
    monkeypatch.setitem(sys.modules, "live_ops", types.SimpleNamespace(
        live_theme_sync=types.SimpleNamespace(client=lambda: types.SimpleNamespace(close=lambda: None)),
        backup_verified=lambda client, stamp, *a: True, purge=lambda client: {"verdict": "PASS"}))
    monkeypatch.setattr(sp, "write_store", lambda session, api, updates: [])
    monkeypatch.setattr(sp.moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(sp, "write_sheet", lambda rows, stamp: {"rows": len(rows)})
    for result, code in (({"table": "t", "written": 1}, 0), ({"table": "t", "written": 0, "error": "OperationalError"}, 1),
                         ({"table": "t", "written": 0, "status": "pending migration"}, 1)):
        monkeypatch.setitem(sys.modules, "set_prices_db", types.SimpleNamespace(record=lambda rows, utc, src, _r=result: _r))
        receipt, got = sp.run_apply(types.SimpleNamespace(plan=str(path), stamp="s", keep_transient_holds=True))
        assert got == code and receipt["supabase"] == result
    receipt, _ = sp.run_apply(types.SimpleNamespace(plan=str(path), stamp="s", keep_transient_holds=True, lane="daily_scope.json"))
    assert receipt["lane"] == "daily_scope.json"                      # the receipt says which scope file the run priced
    receipt, _ = sp.run_apply(types.SimpleNamespace(plan=str(path), stamp="s", keep_transient_holds=True))
    assert "lane" not in receipt


def test_daily_task_makes_no_eu_call_while_eu_is_parked():   # founder 2026-11-24: EU parked
    assert moq_daily.EU_ROUTES_LIVE is False
    calls = []

    def run(name, *args):
        calls.append(args)
        return (1, {}) if args == ("check",) and len(calls) == 1 else (0, {"actions": 2})
    moq_daily.set_prices_followup(True, run, lambda: "s", lambda: True, "")          # the check fails
    moq_daily.set_prices_followup(True, run, lambda: "s", lambda: True, "")          # the check passes and writes
    moq_daily.set_prices_followup(True, run, lambda: "", lambda: True, "")           # the backup fails
    assert calls and not any(a[0] == "eu" for a in calls)


def test_a_listing_on_the_skip_list_is_not_checked_or_repriced_and_is_reported(monkeypatch, tmp_path):
    rows = [{**ROW, "sku": f"S{i}", "store_id": 100 + i} for i in range(3)]
    _check_fakes(monkeypatch, tmp_path, rows, action="reprice")
    (tmp_path / spc.SKIP_FILE).write_text(json.dumps({"ids": [101], "why": "wrong identity"}), encoding="utf-8")
    executed = []
    monkeypatch.setattr(spc, "execute", lambda args, out, results, *a: (executed.extend(r["sku"] for r in results) or out, 0))
    monkeypatch.setattr(spc, "todays_dry_plan", lambda today: None)
    out, code = spc.run_check(type("A", (), {"execute": True, "stamp": "x"})())
    assert code == 0 and executed == ["S0", "S2"] and out["checked"] == 2                      # S1 (store 101) is never written
    assert out["skipped_ids"] == [{"sku": "S1", "store_id": 101}] and out["skip_list"] == 1    # and the receipt says so


def test_the_skip_list_is_empty_without_a_file_and_an_unreadable_file_refuses_the_check(monkeypatch, tmp_path):
    monkeypatch.setattr(sp, "OUT", tmp_path)
    assert spc.skip_ids() == set()
    (tmp_path / spc.SKIP_FILE).write_text(json.dumps({"ids": [5, "6"]}), encoding="utf-8")
    assert spc.skip_ids() == {5, 6}
    for broken in ("{nope", "[]", '{"ids": 3}', '{"ids": ["x"]}', '{"ids": "199"}', '{"ids": {"199": true}}', '{"ids": [true]}', '{"ids": [1.5]}', '{"ids": [null]}'):
        (tmp_path / spc.SKIP_FILE).write_text(broken, encoding="utf-8")
        with pytest.raises(SystemExit, match="unreadable"):
            spc.skip_ids()


# ---------------------------------------------------------------- lease miss: keep a young price (controller 2026-12-02) ----

def _apply_with(monkeypatch, tmp_path, rows, ages):
    import types
    plan = {"step": "set_prices_plan", "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "feed": None,
            "rows": rows, "hash": sp.rows_hash(rows)}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    sent = []
    monkeypatch.setattr(sp, "OUT", tmp_path)
    monkeypatch.setitem(sys.modules, "live_ops", types.SimpleNamespace(
        live_theme_sync=types.SimpleNamespace(client=lambda: types.SimpleNamespace(close=lambda: None)),
        backup_verified=lambda client, stamp, *a: True, purge=lambda client: {"verdict": "PASS"}))
    monkeypatch.setattr(sp, "write_store", lambda session, api, updates: (sent.extend(updates), [])[1])
    monkeypatch.setattr(sp.moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(sp, "write_sheet", lambda rows, stamp: {"rows": len(rows)})
    monkeypatch.setitem(sys.modules, "set_prices_db", types.SimpleNamespace(record=lambda rows, utc, src: {"table": "t", "written": len(rows)}))
    receipt, _code = sp.run_apply(types.SimpleNamespace(plan=str(path), stamp="s", keep_transient_holds=True, lease_miss_ages=ages))
    return receipt, sent


def test_a_young_last_good_refresh_keeps_a_price_that_is_only_slightly_above_a_stale_amazon_ceiling(monkeypatch, tmp_path):
    row = kept_row(amazon_inc="118.00")                            # shelf 121.80 incl VAT: 3.2% above the cached Amazon price
    assert sp.keep_check(row)[0] == sp.CEILING_PROBLEM            # as before: no tolerance by default
    receipt, sent = _apply_with(monkeypatch, tmp_path, [row], {5: 1.5})
    assert [k["store_id"] for k in receipt["kept_current"]] == [5] and receipt["kept_current"][0]["lease_miss_kept_age_h"] == 1.5
    assert receipt["transient_cleared"] == [] and sent[0]["regular_price"] == "101.50"      # the same shelf price, re-published


def test_negative_control_a_last_good_refresh_of_4_hours_or_more_or_none_clears_the_listing(monkeypatch, tmp_path):
    for ages in ({5: 4.0}, {5: 7.5}, {}, {9: 1.0}):                # exactly 4 h, older, unknown, someone else's
        receipt, _sent = _apply_with(monkeypatch, tmp_path, [kept_row(amazon_inc="118.00")], ages)
        assert receipt["kept_current"] == [] and receipt["transient_cleared"][0]["why"] == sp.CEILING_PROBLEM


def test_a_breach_beyond_the_measured_drift_is_still_cleared_however_young_the_refresh(monkeypatch, tmp_path):
    receipt, _sent = _apply_with(monkeypatch, tmp_path, [kept_row(amazon_inc="100.00")], {5: 0.5})    # 21.8% above
    assert receipt["kept_current"] == [] and receipt["transient_cleared"][0]["why"] == sp.CEILING_PROBLEM


def test_the_other_keep_checks_are_not_relaxed_by_a_young_refresh(monkeypatch, tmp_path):
    no_cover = kept_row(amazon_inc="118.00", usable_offers=[{"name": "x", "cost": "106.20", "location": "EU", "stock": 5}])   # stock under the MOQ
    unknown_moq = kept_row(amazon_inc="118.00", current_moq=None)
    for row in (no_cover, unknown_moq):
        receipt, _sent = _apply_with(monkeypatch, tmp_path, [row], {5: 0.5})
        assert receipt["kept_current"] == [] and len(receipt["transient_cleared"]) == 1 and receipt["transient_cleared"][0]["why"] != sp.CEILING_PROBLEM


def test_a_real_hold_is_untouched_by_lease_miss_ages(monkeypatch, tmp_path):
    receipt, sent = _apply_with(monkeypatch, tmp_path, [kept_row(reason="no stock", amazon_inc="118.00")], {5: 0.5})
    assert receipt["kept_current"] == [] and receipt["transient_cleared"] == [] and sent[0]["regular_price"] == ""   # held (price cleared) as before


def test_check_execute_records_its_holds_in_the_pricing_table_like_an_apply(monkeypatch, tmp_path):
    """2 Dec 2026: the daily check cleared 107 prices in the store but only run_apply wrote app.envision_product_pricing, so the table kept
    saying "price" (66909 Canon 3010C002). The check's holds are now recorded with the same call; a tier-only clear records nothing."""
    class Client:
        def close(self):
            pass

    fake_ops = type(sys)("live_ops")
    fake_ops.live_theme_sync = type("L", (), {"client": staticmethod(lambda: Client())})
    fake_ops.backup_verified = lambda client, stamp: True
    fake_ops.purge = lambda client: {"verdict": "PASS"}
    monkeypatch.setitem(sys.modules, "live_ops", fake_ops)
    recorded: list = []
    fake_db = type(sys)("set_prices_db")
    fake_db.record = lambda rows, utc, plan: (recorded.append((list(rows), plan)), {"table": "t", "written": len(rows)})[1]
    monkeypatch.setitem(sys.modules, "set_prices_db", fake_db)
    monkeypatch.setattr(sp, "write_store", lambda session, api, updates: [])
    monkeypatch.setattr(sp, "write_sheet", lambda rows, stamp: {"rows": len(rows)})
    monkeypatch.setattr(sp, "OUT", tmp_path)
    held = spc.check_row(ROW | {"stock": 500}, fresh(stock=12), "20", "OK", product(), {20: D("30")})
    assert held["action"] == "hold"
    got, code = spc.execute(type("A", (), {"stamp": "s"})(), {"actions": 1}, [held], {5: ROW}, None, "", NOW, "20261202T230000Z")
    assert code == 0 and got["supabase"] == {"table": "t", "written": 1}
    assert [r["verdict"] for r in recorded[0][0]] == ["hold"] and recorded[0][1] == "check_20261202T230000Z.json"
    # negative control: a store read-back failure records nothing (the table must not run ahead of the store)
    recorded.clear()
    monkeypatch.setattr(sp, "write_store", lambda session, api, updates: ["read-back failed"])
    got, _code = spc.execute(type("A", (), {"stamp": "s"})(), {"actions": 1}, [held], {5: ROW}, None, "", NOW, "20261202T230100Z")
    assert recorded == [] and got["supabase"] == {"skipped": "store read-back failed"}
