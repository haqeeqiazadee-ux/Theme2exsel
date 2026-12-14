"""Pricing v4 (founder 2026-11-23, points 1-6): demand x supply, the soft trade ceiling, the Netherlands price on the founder VAT rule,
the margin-safe volume ladder, learned priors, and the daily check's ladder/NL verification. Pure, no network."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import pricing_engine as pe  # noqa: E402
import pricing_learning as pl  # noqa: E402
import set_prices as sp  # noqa: E402
import set_prices_check as spc  # noqa: E402

NOW = datetime.now(timezone.utc)


def linear_quotes(base="21", per_unit="0.60"):
    return lambda qs: {q: D(base) + D(per_unit) * q for q in qs}


def offer(name, cost, stock, country="DE", **extra):
    return {"name": name, "country": country, "currency": "EUR", "price": str(cost), "price_gbp": str(cost * 0.86), "fx": "0.86",
            "stock": stock, "observed_utc": "", "source": "itscope_api", **extra}


def item(offers, amazon="300.00", de="330.00", **extra):
    base = {"ean13": "0730143315555", "sku": "TEST-1", "asin": "B000TEST01", "store_id": 1, "problems": [], "offers": offers,
            "supplier": offers[0], "amazon": {"price_inc_vat": amazon, "source": "keepa_live", "age_days": 0}}
    if de is not None:
        base["amazon_de"] = {"price_inc_vat": de, "observed_utc": NOW.isoformat(timespec="seconds"), "currency": "EUR"}
    return base | extra


# ------------------------------------------------------------------------------------------------ 1. demand x supply ----

def test_capacity_scales_value_only_when_our_demand_exceeds_all_distributor_stock():
    prior = pe.DEMAND_PRIORS["standard"]
    assert pe.capacity_factor(0.05, 5, D("100"), prior, 50, None, 10) == (1.0, None)          # no demand signal: unchanged
    plenty = pe.capacity_factor(0.05, 5, D("100"), prior, 50, 10.0, 10_000)[0]
    short, ours = pe.capacity_factor(0.05, 5, D("100"), prior, 50, 10_000.0, 10)
    assert plenty == 1.0 and 0 < short < 1 and ours > 10


def test_a_scarce_fast_seller_keeps_a_smaller_discount_than_a_plentiful_one():
    offers = [offer("a", 150, 40)]
    calm = sp.price_product(item(offers, signals={}), linear_quotes(), linear_quotes("15", "0.5"))
    rush = sp.price_product(item(offers, signals={"units_30d": 50_000.0}), linear_quotes(), linear_quotes("15", "0.5"))
    assert calm["verdict"] == rush["verdict"] == "price"
    assert D(rush["optimiser"]["discount"]) <= D(calm["optimiser"]["discount"])
    assert rush["optimiser"]["capacity_factor"] < 1 and calm["optimiser"]["capacity_factor"] == 1
    assert rush["optimiser"]["supply_all_distributors"] == 40


# ------------------------------------------------------------------------------------------------ 4c. soft trade ceiling ----

def test_trade_ceiling_counts_only_inflated_offers_that_could_fill_the_quantity():
    cands = [o for o in sp.candidate_offers(item([offer("a", 100, 2), offer("b", 120, 50), offer("q", 90, 999, cost_rule="qogita_uk_reclaim")]))
             if not sp.offer_problem(o)]
    assert pe.trade_ceiling_ex(cands, 1) == D("86.00")            # a, 100 EUR x 0.86 (Qogita's real price never sets it)
    assert pe.trade_ceiling_ex(cands, 10) == D("103.20")          # a cannot sell 10: b's list price
    assert pe.trade_ceiling_ex(cands, 100) is None


def test_a_uk_supplier_product_above_its_own_list_price_is_still_priced_never_held_by_the_ceiling():
    row = sp.price_product(item([offer("uk", 120, 500, country="GB")], de=None), linear_quotes())
    assert row["verdict"] == "price" and row["optimiser"]["above_trade_list"] is True    # the flat-rate VAT share; rate: list price < our cost


def test_the_optimiser_prices_at_or_under_the_trade_list_when_that_clears_the_floor(monkeypatch):
    monkeypatch.setattr(pe, "TRADE_ACCESS_SHARE", 0.01)          # nearly every buyer could buy at the list: the list price wins
    row = sp.price_product(item([offer("a", 150, 400)], amazon="400.00", de=None), linear_quotes())
    assert row["verdict"] == "price" and row["optimiser"]["above_trade_list"] is False
    assert D(row["price_ex"]) <= D(row["optimiser"]["trade_ceiling_ex"])


# ------------------------------------------------------------------------------------------------ 2. the Netherlands ----

def test_nl_vat_comes_from_the_founder_rule_and_nets_to_nil():
    nl_nl = sp.founder_vat_rule.rate_for("NL", "NL", "NL")
    de_nl = sp.founder_vat_rule.rate_for("NL", "NL", "DE")
    assert nl_nl[0] == "21%" and de_nl[0] == "0%"                  # "buy within NL and sell within NL we pay VAT and charge VAT"
    # VAT-neutral: 100 ex - 60 real - 5 freight - 2% x 121 - 4% x 100
    assert pe.nl_unit_net(D("60"), D("100"), D("5")) == D("100") - D("60") - D("5") - D("2.42") - D("4")
    assert pe.amazon_nl_inc(D("119")) == D("121")                   # Amazon.de without German VAT, with Dutch VAT


def test_nl_price_clears_the_floor_under_amazon_de_and_records_the_rule():
    row = sp.price_product(item([offer("a", 160, 400)]), linear_quotes(), linear_quotes("15", "0.5"))
    nl = row["nl"]
    assert nl["verdict"] == "price" and nl["moq"] == row["moq"]
    assert D(nl["shelf_inc"]) <= D(nl["amazon_nl_inc"])
    net = pe.nl_unit_net(D("160") * D("0.86") * D("0.60"), D(nl["price_ex"]), D(nl["dhl_total_nl"]) / row["moq"])
    assert pe.floor_ok(net, row["moq"], D(nl["shelf_ex"]))
    assert nl["vat"]["rate_on_purchase"] == "0%" and "reverse_charge" in nl["vat"]["why"]


@pytest.mark.parametrize("change, reason", [
    ({"de": None}, "no Amazon.de price"),
    ({"de": "330.00", "stale": True}, "stale Amazon.de price"),
    ({"country": "GB"}, "only an EU-sourced offer is priced for the NL"),
])
def test_nl_holds_fail_closed(change, reason):
    it = item([offer("a", 160, 400, country=change.get("country", "DE"))], de=change.get("de", "330.00"))
    if change.get("stale"):
        it["amazon_de"]["observed_utc"] = (NOW - timedelta(days=9)).isoformat()
    row = sp.price_product(it, linear_quotes(), linear_quotes("15", "0.5"))
    assert row["verdict"] == "price" and row["nl"]["verdict"] == "hold" and row["nl"]["reason"] == reason


def test_nl_without_a_quote_holds_and_the_store_write_clears_the_nl_price():
    row = sp.price_product(item([offer("a", 160, 400)]), linear_quotes(), lambda qs: {q: None for q in qs})
    assert row["nl"]["verdict"] == "hold" and "no DHL quote to the NL" in row["nl"]["reason"]
    meta = {m["key"]: m["value"] for m in sp.store_update(row, with_moq=True)["meta_data"]}
    assert meta[sp.META_NL_PRICE_EX] == "" and meta[sp.META_NL_SHIP_UNIT] == ""


def test_the_nl_price_and_ladder_are_written_only_with_the_moq_they_were_proven_at():
    row = sp.price_product(item([offer("a", 160, 400)]), linear_quotes(), linear_quotes("15", "0.5"))
    with_moq = {m["key"]: m["value"] for m in sp.store_update(row, with_moq=True)["meta_data"]}
    without = {m["key"]: m["value"] for m in sp.store_update(row)["meta_data"]}
    assert with_moq[sp.META_NL_PRICE_EX] == row["nl"]["price_ex"] and without[sp.META_NL_PRICE_EX] == ""
    assert without[sp.TIER_PERCENT_KEY] == []
    kept = sp.kept_update({"store_id": 1, "current_price_ex_ship": row["price_ex"], "current_ship_unit_ex": row["ship_unit_ex"],
                           "current_moq": row["moq"]}, {"stock": 50})
    kept_meta = {m["key"]: m["value"] for m in kept["meta_data"]}
    assert kept_meta[sp.META_NL_PRICE_EX] == "" and kept_meta[sp.TIER_PERCENT_KEY] == []        # a kept price never keeps NL or tiers


# ------------------------------------------------------------------------------------------------ 4a. the volume ladder ----

def test_every_ladder_break_clears_the_floor_at_its_quantity_and_only_grows():
    o = [offer("a", 160, 4000)]
    row = sp.price_product(item(o), linear_quotes(), linear_quotes("15", "0.5"))
    tiers = row["ladder"]["tiers"]
    assert tiers and all(D(t["discount"]) <= pe.LADDER_MAX for t in tiers)
    assert [D(t["discount"]) for t in tiers] == sorted({D(t["discount"]) for t in tiers})
    cand = [c for c in sp.candidate_offers(item(o)) if not sp.offer_problem(c)][0]
    shelf = D(row["shelf_ex"])
    for t in tiers:
        qk, delta = t["qty"], D(t["discount"])
        goods = D(row["price_ex"]) - delta * shelf
        # proven over the whole range: delivery per unit = the DHL total at the range top / the break quantity (Codex v4 R1 P1)
        econ = sp.unit_economics(cand["cost"], sp.round2(goods * D("1.2")), D(t["dhl_total_top"]) / qk, cand["basis"], duty_unit=sp.DUTY_UNIT_GBP)
        assert pe.floor_ok(econ["net_gp_unit"], qk, shelf * (1 - delta))


def test_no_ladder_break_beyond_one_suppliers_stock():
    row = sp.price_product(item([offer("a", 160, 12)]), linear_quotes(), linear_quotes("15", "0.5"))
    assert all(t["qty"] <= 12 for t in row["ladder"]["tiers"])


def test_ladder_meta_and_the_write_guard():
    tiers = [{"qty": 20, "discount": "0.035"}, {"qty": 50, "discount": "0.06"}]
    meta = sp.ladder_meta(tiers)
    assert meta == [{"key": "_percentage_price_rules", "value": {"20": "3.5", "50": "6"}}, {"key": "_fixed_price_rules", "value": []},
                    {"key": "_tiered_price_rules_type", "value": "percentage"}]
    assert sp.ladder_rules_valid(meta)
    assert not sp.ladder_rules_valid([meta[0] | {"value": {"20": "12"}}] + meta[1:])                  # above Terms 3.3's 10%
    assert not sp.ladder_rules_valid([meta[0], {"key": "_fixed_price_rules", "value": {"20": "5"}}, meta[2]])
    row = sp.price_product(item([offer("a", 160, 4000)]), linear_quotes(), linear_quotes("15", "0.5"))
    sp.assert_price_only({"update": [sp.store_update(row, with_moq=True)]})
    bad = sp.store_update(row, with_moq=True)
    bad["meta_data"] = [m for m in bad["meta_data"] if m["key"] not in sp.moq_sync.set_prices_meta(1)]   # a ladder without its MOQ
    with pytest.raises(SystemExit):
        sp.assert_price_only({"update": [bad]})


# ------------------------------------------------------------------------------------------------ 4b. learning ----

def test_learned_prior_waits_for_enough_orders_then_refits_within_the_grid():
    prior = pe.DEMAND_PRIORS["commodity"]
    assert pe.learned_prior(prior, {"enquiries": 100, "orders": 5, "mean_discount": 0.06})[0] == prior
    fitted, source = pe.learned_prior(prior, {"enquiries": 100, "orders": 50, "mean_discount": 0.06})
    assert fitted["d_half"] == pytest.approx(0.06) and source.startswith("learned")      # 50% conversion at 6%: half point = 6%
    low, _ = pe.learned_prior(prior, {"enquiries": 1000, "orders": 30, "mean_discount": 0.0})
    assert pe.UNDERCUT_GRID[0] <= low["d_half"] <= pe.UNDERCUT_GRID[-1]


def test_learning_counts_events_against_the_price_in_force():
    applied = NOW - timedelta(days=3)
    row = {"store_id": 7, "verdict": "price", "moq": 10, "optimiser": {"segment": "standard", "discount": "0.04"}, "nl": {"discount": "0.06"}}
    history = {7: [(applied, row)]}
    enquiries = [{"t": (NOW - timedelta(days=1)).isoformat(), "id": 7, "qty": 12, "dest": "GB", "buyer": "b1"},
                 {"t": (NOW - timedelta(days=1)).isoformat(), "id": 7, "qty": 12, "dest": "NL", "buyer": "b2"},
                 {"t": (NOW - timedelta(days=1)).isoformat(), "id": 7, "qty": 12, "dest": "GB", "buyer": "b1"},     # same buyer, same day
                 {"t": (NOW - timedelta(days=5)).isoformat(), "id": 7, "qty": 12, "dest": "GB", "buyer": "b3"},     # before any price
                 {"t": (NOW - timedelta(days=1)).isoformat(), "id": 99, "qty": 1, "dest": "GB", "buyer": "b4"}]     # not Set Prices
    orders = [{"date_paid_gmt": (NOW - timedelta(hours=5)).isoformat(), "shipping": {"country": "GB"},
               "line_items": [{"product_id": 7, "quantity": 20}]}]
    events, summary = pl.build(enquiries, orders, history, NOW)
    assert len(events) == 3 and summary["segments"]["standard"] == {"enquiries": 2, "orders": 1, "mean_discount": 0.05, "conversion": 0.5}
    assert summary["products"]["7"]["units_ordered"] == 20


# ------------------------------------------------------------------------------------------------ the daily check ----

def _store(row, nl_price=None, ladder=None, ship="1.50"):
    meta = [{"key": "ff_price_ex_ship", "value": row["price_ex"]}, {"key": "ff_ship_unit_ex", "value": row["ship_unit_ex"]},
            {"key": "ff_moq", "value": str(row["moq"])}, {"key": "_wcmmq_min_qty", "value": str(row["moq"])},
            {"key": "_wcmmq_enable", "value": "yes"}]
    if ladder is not None:
        meta += sp.ladder_meta(ladder)
    if nl_price is not None:
        meta += [{"key": sp.META_NL_PRICE_EX, "value": nl_price[0]}, {"key": sp.META_NL_SHIP_UNIT, "value": nl_price[1]}]
    return {"id": 1, "regular_price": row["shelf_ex"], "sale_price": "", "meta_data": meta}


def test_the_daily_check_keeps_a_verified_ladder_and_clears_it_when_cost_rises():
    row = sp.price_product(item([offer("a", 160, 4000)]), linear_quotes(), linear_quotes("15", "0.5"))
    tiers = row["ladder"]["tiers"]
    product = _store(row, ladder=tiers)
    quotes = {t["range_top"]: D(t["dhl_total_top"]) for t in tiers}
    today = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    assert spc.ladder_problem(row, product, today, quotes) is None
    dearer = [o for o in sp.candidate_offers(item([offer("a", 300, 4000)])) if not sp.offer_problem(o)]
    assert "below the never-lose floor" in spc.ladder_problem(row, product, dearer, quotes)           # the safeguard fires
    other = _store(row, ladder=[{"qty": 999, "discount": "0.1"}])
    assert "not the Set Prices ladder" in spc.ladder_problem(row, other, today, quotes)


def test_the_daily_check_verifies_the_nl_price_or_clears_it():
    row = sp.price_product(item([offer("a", 160, 400)]), linear_quotes(), linear_quotes("15", "0.5"))
    nl = row["nl"]
    product = _store(row, nl_price=(nl["price_ex"], nl["ship_unit_ex"]))
    today = [o for o in sp.candidate_offers(item([offer("a", 160, 400)])) if not sp.offer_problem(o)]
    q = row["moq"]
    fresh_in = item([offer("a", 160, 400)])
    nl_tops = {b: D("15") + D("0.5") * b for b in spc.range_tops(product)} | {q: D(nl["dhl_total_nl"])}
    assert spc.nl_problem(row, product, today, nl_tops, fresh_in) is None
    dearer = [o for o in sp.candidate_offers(item([offer("a", 330, 400)])) if not sp.offer_problem(o)]
    assert "never-lose floor" in spc.nl_problem(row, product, dearer, nl_tops, fresh_in)
    tampered = _store(row, nl_price=("1.00", nl["ship_unit_ex"]))
    assert "not the one Set Prices last applied" in spc.nl_problem(row, tampered, today, nl_tops, fresh_in)
    assert "no current Amazon.de price" in spc.nl_problem(row, product, today, nl_tops, item([offer("a", 160, 400)], de=None))   # BIZ-03
    cheaper_de = item([offer("a", 160, 400)], de="150.00")
    assert "above today's Amazon.de ceiling" in spc.nl_problem(row, product, today, nl_tops, cheaper_de)
    assert sp.extras_clear_update(1)["meta_data"][-2:] == [{"key": sp.META_NL_PRICE_EX, "value": ""}, {"key": sp.META_NL_SHIP_UNIT, "value": ""}]
    sp.assert_price_only({"update": [sp.extras_clear_update(1)]})


# ------------------------------------------------------------------------------------------------ quotes and Keepa ----

def test_quotes_are_cached_per_destination(monkeypatch):
    client = sp.QuoteClient.__new__(sp.QuoteClient)
    client.cache, client.calls = {}, 0
    asked = []

    def ask(product_id, value_ex, todo, dest=None):
        asked.append(dest)
        return {str(q): (10 if dest else 20) for q in todo}

    client.ask = ask
    assert client.quotes(1, D("50"), [5]) == {5: D("20")}
    assert client.quotes(1, D("50"), [5], sp.NL_DESTINATION) == {5: D("10")}
    assert client.quotes(1, D("50"), [5]) == {5: D("20")} and asked == [None, sp.NL_DESTINATION]


def test_amazon_de_comes_from_the_saved_record_without_a_refresh(tmp_path):
    import set_prices_keepa as spk

    minutes = int((NOW - pe.KEEPA_EPOCH).total_seconds() // 60)
    record = {"asin": "B000TEST01", "lastUpdate": minutes, "stats": {"current": [-1] * 18 + [33000]}}
    (tmp_path / "B000TEST01_3.json").write_text(json.dumps(record), encoding="utf-8")
    products = [{"asin": "B000TEST01"}, {"asin": None}]
    receipt = spk.attach_amazon_de(products, tmp_path, refresh=False, lease=lambda: pytest.fail("no lease without a refresh"))
    assert receipt["with_price"] == 1 and products[0]["amazon_de"]["price_inc_vat"] == 330.0
    assert sp.amazon_de_problem(products[0]["amazon_de"]) is None and "amazon_de" not in products[1]


# ------------------------------------------------------------------------------------------------ Codex v4 R1 regressions ----

def test_read_back_accepts_the_ladder_it_wrote_and_proves_the_nl_meta():
    row = sp.price_product(item([offer("a", 160, 4000)]), linear_quotes(), linear_quotes("15", "0.5"))
    upd = sp.store_update(row, with_moq=True)
    held = {"id": 1, "meta_data": [dict(m) for m in upd["meta_data"]]} | {k: v for k, v in upd.items() if k not in ("id", "meta_data")}
    assert row["ladder"]["tiers"] and sp.store_read_back_failures([upd], [held]) == []          # R1 P1: an identical read-back passes
    cleared_nl = {**held, "meta_data": [m | {"value": ""} if m["key"] in sp.NL_META_KEYS else m for m in held["meta_data"]]}
    assert sp.store_read_back_failures([upd], [cleared_nl]) == [1]                                 # R1 P2: a lost NL price is caught
    other = {**held, "meta_data": [m | {"value": {"99": "10"}} if m["key"] == sp.TIER_PERCENT_KEY else m for m in held["meta_data"]]}
    assert sp.store_read_back_failures([upd], [other]) == [1]                                      # a different ladder is caught
    clear = sp.store_update({"store_id": 1, "verdict": "hold", "stock": None})
    assert sp.store_read_back_failures([clear], [{"id": 1, "regular_price": "", "sale_price": "", "meta_data": held["meta_data"]}]) == [1]


def test_a_freight_jump_inside_a_breaks_range_holds_that_break():
    # DHL total flat to 40 units, then a steep pallet step: a break at 20 would be fine AT 20 but not for an order of 60
    step = lambda qs: {q: (D("30") if q <= 40 else D("30") + D("60") * q) for q in qs}   # noqa: E731
    row = sp.price_product(item([offer("a", 160, 4000)]), step, None)
    for t in row["ladder"]["tiers"]:
        assert t["range_top"] <= 40 or D(t["dhl_total_top"]) == step([t["range_top"]])[t["range_top"]]
        cand = [c for c in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(c)][0]
        goods = D(row["price_ex"]) - D(t["discount"]) * D(row["shelf_ex"])
        econ = sp.unit_economics(cand["cost"], sp.round2(goods * D("1.2")), D(t["dhl_total_top"]) / t["qty"], cand["basis"], duty_unit=sp.DUTY_UNIT_GBP)
        assert pe.floor_ok(econ["net_gp_unit"], t["qty"], D(row["shelf_ex"]) * (1 - D(t["discount"])))


def test_the_daily_check_verifies_ladder_breaks_for_the_nl_price_too():
    row = sp.price_product(item([offer("a", 160, 4000)]), linear_quotes(), linear_quotes("15", "0.5"))
    tiers, nl = row["ladder"]["tiers"], row["nl"]
    product = _store(row, nl_price=(nl["price_ex"], nl["ship_unit_ex"]), ladder=tiers)
    today = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    uk = {t["range_top"]: D(t["dhl_total_top"]) for t in tiers}
    nl_ok = {t["range_top"]: D(t["dhl_total_nl_top"]) for t in tiers}
    assert spc.ladder_problem(row, product, today, uk, nl_ok) is None
    nl_dear = {k: v * 40 for k, v in nl_ok.items()}                                              # NL freight jumps at the top
    assert "for the NL price" in spc.ladder_problem(row, product, today, uk, nl_dear)
    assert "for the NL price" in spc.ladder_problem(row, product, today, uk, {})                 # unverifiable = cleared


# ------------------------------------------------------------------------------------------------ Codex full QA 2026-11-23 ----

def step_freight(cut=20):
    return lambda qs: {q: (D("30") if q <= cut else D("30") + D("60") * q) for q in qs}


def test_every_quantity_a_buyer_can_order_clears_the_floor_bizz01():
    # BIZ-01: MOQ 3, published stock 30, a freight step above 20: no order quantity the store accepts may lose money
    for quotes in (linear_quotes(), step_freight(20), step_freight(6)):
        row = sp.price_product(item([offer("a", 160, 4000)], de=None), quotes, None)
        if row["verdict"] != "price":
            continue
        cand = [c for c in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(c)][0]
        tiers = row["ladder"]["tiers"]
        maximum = row["max_order_qty"]
        for q in range(row["moq"], maximum + 1):
            t = max((x for x in tiers if x["qty"] <= q), key=lambda x: x["qty"], default=None)
            delta = D(t["discount"]) if t else D(0)
            goods = D(row["price_ex"]) - delta * D(row["shelf_ex"])
            econ = sp.unit_economics(cand["cost"], sp.round2(goods * D("1.2")), quotes([q])[q] / q, cand["basis"], duty_unit=sp.DUTY_UNIT_GBP)
            assert pe.floor_ok(econ["net_gp_unit"], q, D(row["shelf_ex"]) * (1 - delta)), (quotes, q)
        meta = {m["key"]: m["value"] for m in sp.store_update(row, with_moq=True)["meta_data"]}
        assert meta[sp.MAX_ORDER_KEY] == str(maximum)


def test_quantity_segments_double_and_reuse_their_tops():
    assert sp.quantity_segments(3, 30) == [(3, 3), (4, 7), (8, 15), (16, 30)]
    assert sp.quantity_segments(5, 5) == [(5, 5)] and sp.quantity_segments(5, 4) == []


def test_a_kept_price_is_reproven_on_todays_quotes_bizz02():
    base = {"verdict": "hold", "reason": "Amazon not refreshed this hour", "store_id": 5, "sku": "K",
            "usable_offers": [{"name": "x", "cost": "90.08", "location": "EU", "stock": 100}], "current_price_ex_ship": "160.00",
            "current_ship_unit_ex": "1.50", "current_moq": 5, "current_ex": "161.50", "current_sale_ex": "", "amazon_inc": "300.00"}
    tops = [b for _a, b in sp.quantity_segments(5, sp.keep_top(base))]
    ok = base | {"keep_quotes": {str(b): str(D("1.5") * b) for b in tops}}
    why, cov = sp.keep_check(ok)
    assert why is None and cov["keep_max_order_qty"] == sp.keep_top(base)
    assert "no current DHL quote" in sp.keep_check(base)[0]                                         # stored freight is never trusted
    dear = base | {"keep_quotes": {str(b): str(D("125") * b) for b in tops}}                        # today's freight wipes the margin
    assert "today's delivery cost" in sp.keep_check(dear)[0]
    kept = sp.kept_update(ok, cov)
    assert {m["key"]: m["value"] for m in kept["meta_data"]}[sp.MAX_ORDER_KEY] == str(cov["keep_max_order_qty"])


def test_the_daily_check_proves_the_live_base_price_over_its_range():
    row = sp.price_product(item([offer("a", 160, 4000)], de=None), linear_quotes(), None)
    product = _store(row) | {"manage_stock": True, "stock_quantity": 30}
    product["meta_data"] += [{"key": sp.MAX_ORDER_KEY, "value": str(row["max_order_qty"])}]
    today = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    good = linear_quotes()(spc.range_tops(product))
    assert spc.base_range_problem(product, today, good) is None
    jump = {b: v * 30 for b, v in good.items()}
    assert "proven only up to" in spc.base_range_problem(product, today, jump)


def test_daily_ladder_identity_includes_the_rule_type_cov01():
    row = sp.price_product(item([offer("a", 160, 4000)]), linear_quotes(), linear_quotes("15", "0.5"))
    tiers = row["ladder"]["tiers"]
    product = _store(row, ladder=tiers)
    product["meta_data"] = [m | {"value": "fixed"} if m["key"] == sp.TIER_TYPE_KEY else m for m in product["meta_data"]]
    today = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    assert "not the Set Prices ladder" in spc.ladder_problem(row, product, today, {}, {})


def test_the_factor_guard_refuses_missing_and_non_finite_values():
    for bad in (None, D("0"), D("-0.1"), D("NaN"), D("Infinity"), 0.60, D("0.76")):
        original = sp.REAL_PRICE_FACTOR
        try:
            sp.REAL_PRICE_FACTOR = bad
            assert sp.real_price_factor_problem() is not None, bad
        finally:
            sp.REAL_PRICE_FACTOR = original
    assert sp.real_price_factor_problem() is None


def test_learning_caps_a_buyer_per_day_and_follows_daily_writes():
    applied = NOW - timedelta(days=3)
    row = {"store_id": 7, "verdict": "price", "moq": 10, "optimiser": {"segment": "standard", "discount": "0.04"}, "nl": {}}
    many = [{"t": (NOW - timedelta(days=1)).isoformat(), "id": 1000 + i, "qty": 1, "dest": "GB", "buyer": "spam"} for i in range(50)]
    hist = {1000 + i: [(applied, row | {"store_id": 1000 + i})] for i in range(50)}
    _e, summary = pl.build(many, [], hist, NOW)
    assert summary["segments"]["standard"]["enquiries"] == pl.BUYER_DAILY_CAP
    check = {"mode": "check_execute", "utc": (NOW - timedelta(days=2)).isoformat(),
             "rows": [{"store_id": 7, "verdict": "hold"}]}
    apply_r = {"utc": applied.isoformat(), "plan": "p", "rows": [{"store_id": 7}]}
    history = pl.applied_history([apply_r, check], lambda path: {"rows": [row]})
    assert [e["verdict"] for _w, e in history[7]] == ["price", "hold"]
    events, _s = pl.build([{"t": (NOW - timedelta(days=1)).isoformat(), "id": 7, "qty": 1, "dest": "GB", "buyer": "b"}], [], history, NOW)
    assert events == []                                                                             # held by the daily check: not counted



# ------------------------------------------------------------------------------------------------ Codex full QA round 2 ----

def test_a_daily_reprice_is_proven_over_its_range_and_keeps_a_maximum_r2_biz01():
    # Codex witness: MOQ 3, published stock 30, freight jumps above 20: the re-price must cap orders below the jump
    jump = step_freight(20)
    usable = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    out = {"moq": "3", "price_ex": "215.00", "ship_unit_ex": "10.00", "stock": 30, "action": "reprice"}
    tops = {b: jump([b])[b] for _a, b in sp.quantity_segments(3, 30)}
    assert spc.reprice_range(out, usable, tops) is None and 3 <= out["max_order_qty"] <= 20
    cand = usable[0]
    for q in range(3, out["max_order_qty"] + 1):
        econ = sp.unit_economics(cand["cost"], sp.round2(D("215.00") * D("1.2")), jump([q])[q] / q, cand["basis"])
        assert pe.floor_ok(econ["net_gp_unit"], q, D("225.00"))
    rows = spc.write_rows([{"action": "reprice", "store_id": 1, "stock": 30, "amazon_inc": "270", "price_ex": "215.00", "price_inc": "258.00",
                            "ship_unit_ex": "10.00", "supplier_gbp_visible": "137.60", "supplier_location": "EU", "moq": "3", "moq_proven": False,
                            "max_order_qty": out["max_order_qty"]}], {1: {"sku": "A", "store_id": 1}})
    upd = sp.store_update(rows[0])
    assert {"key": sp.MAX_ORDER_KEY, "value": str(out["max_order_qty"])} in upd["meta_data"] and rows[0]["shelf_inc"] == "270.00"
    sp.assert_price_only({"update": [upd]})
    dear = {"moq": "3", "price_ex": "80.00", "ship_unit_ex": "10.00", "stock": 30, "action": "reprice"}
    assert "below the never-lose floor" in spc.reprice_range(dear, usable, tops)


def test_clearing_a_ladder_cuts_the_maximum_to_the_first_break_r2_biz02():
    row = sp.price_product(item([offer("a", 160, 4000)]), linear_quotes(), linear_quotes("15", "0.5"))
    tiers = row["ladder"]["tiers"]
    product = _store(row, ladder=[{"qty": t["qty"], "discount": "0.10"} for t in tiers])          # not the applied ladder
    today = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    flags = spc.tier_flags(product, row, today, {}, {})
    assert flags["tier_rules"] and flags["clear_max_order_qty"] == tiers[0]["qty"] - 1
    upd = sp.extras_clear_update(1, flags["clear_max_order_qty"])
    assert {"key": sp.MAX_ORDER_KEY, "value": str(tiers[0]["qty"] - 1)} in upd["meta_data"]
    sp.assert_price_only({"update": [upd]})


def test_learning_history_keeps_a_daily_reprice_without_a_shelf_price_r2_learn02():
    applied = NOW - timedelta(days=3)
    row = {"store_id": 7, "verdict": "price", "moq": 10, "optimiser": {"segment": "standard", "discount": "0.04"}, "nl": {}}
    check = {"mode": "check_execute", "utc": (NOW - timedelta(days=2)).isoformat(),
             "rows": [{"store_id": 7, "verdict": "price", "price_ex": "90.00", "ship_unit_ex": "0.00", "amazon_inc": "120.00", "moq": 10}]}
    history = pl.applied_history([{"utc": applied.isoformat(), "plan": "p", "rows": [{"store_id": 7}]}, check], lambda path: {"rows": [row]})
    last = history[7][-1][1]
    assert last["verdict"] == "price" and D(last["optimiser"]["discount"]) == D("0.1")                   # 1 - 108.00 / 120.00
    events, _s = pl.build([{"t": (NOW - timedelta(days=1)).isoformat(), "id": 7, "qty": 1, "dest": "GB", "buyer": "b"}], [], history, NOW)
    assert len(events) == 1 and events[0]["discount"] == 0.1



# ------------------------------------------------------------------------------------------------ Codex full QA round 3 ----

def _live_moq(moq, enable="yes", enquiry=False):
    meta = [{"key": "ff_moq", "value": str(moq)}, {"key": "_wcmmq_min_qty", "value": str(moq)}, {"key": "_wcmmq_enable", "value": enable}]
    if enquiry:
        meta.append({"key": "envision_enquiry_only", "value": "yes"})
    return {"id": 1, "meta_data": meta}


def test_a_daily_reprice_is_proven_from_the_lower_live_moq_it_leaves_in_place_r3_biz01():
    # Codex witness: sheet MOQ 10 (not a Set Prices proof, so not written), live enforced MOQ 1, freight 1 at q1 then 400 from q2
    quotes = {q: (D("1") if q == 1 else D("400")) for q in range(1, 101)}
    usable = [o for o in sp.candidate_offers(item([offer("a", 160, 4000)])) if not sp.offer_problem(o)]
    out = {"moq": "10", "price_ex": "210.00", "ship_unit_ex": "40.00", "stock": 100, "action": "reprice", "moq_proven": False}
    assert spc.reprice_range(out, usable, quotes, _live_moq(1)) is None
    assert out["proof_low"] == 1 and out["max_order_qty"] == 1                       # q2 (a GBP 222.68 loss) is no longer orderable
    cand = usable[0]
    for q in range(out["proof_low"], out["max_order_qty"] + 1):
        econ = sp.unit_economics(cand["cost"], sp.round2(D("210.00") * D("1.2")), quotes[q] / q, cand["basis"])
        assert pe.floor_ok(econ["net_gp_unit"], q, D("250.00"))
    # a price that loses money at the live minimum is held, not published under the old MOQ
    dear = {"moq": "10", "price_ex": "100.00", "ship_unit_ex": "40.00", "stock": 100, "action": "reprice", "moq_proven": False}
    assert "lowest quantity buyers can order" in spc.reprice_range(dear, usable, quotes, _live_moq(1))


def test_the_lowest_orderable_quantity_follows_the_plugin_not_the_sheet_r3_biz01():
    assert spc.live_orderable_low(_live_moq(4)) == 4
    assert spc.live_orderable_low(_live_moq(4, enable="no")) == 1                    # an MOQ the plugin does not enforce: from 1
    assert spc.live_orderable_low({"id": 1, "meta_data": [{"key": "envision_enquiry_only", "value": "yes"}]}) is None
    assert spc.proof_low({"moq_proven": False}, _live_moq(3), 10) == 3
    assert spc.proof_low({"moq_proven": False}, _live_moq(20), 10) == 10
    assert spc.proof_low({"moq_proven": True}, _live_moq(1), 10) == 10
    assert spc.store_range(_live_moq(4, enable="no") | {"stock_quantity": 30, "manage_stock": True}) == (1, 30)



def test_a_proven_daily_reprice_writes_its_moq_with_the_price_r4_biz01():
    # Codex witness: a re-price at a Set Prices proven MOQ 10 over a live MOQ 1 must publish MOQ 10 in the same item, because its proof
    # starts at 10 (proof_low); execute writes the MOQ only when the row carries moq_proven
    res = {"action": "reprice", "store_id": 1, "stock": 100, "amazon_inc": "330", "price_ex": "210.00", "price_inc": "252.00",
           "ship_unit_ex": "40.00", "supplier_gbp_visible": "137.60", "supplier_location": "EU", "moq": "10", "moq_proven": True,
           "max_order_qty": 100}
    row = spc.write_rows([res], {1: {"sku": "A", "store_id": 1}})[0]
    assert row["moq_proven"] is True and row["moq"] == 10
    upd = sp.store_update(row, with_moq=bool(row.get("moq_proven") and row.get("moq")))     # the execute call, verbatim
    meta = {m["key"]: m["value"] for m in upd["meta_data"]}
    assert meta["_wcmmq_min_qty"] == "10" and meta["ff_moq"] == "10" and meta["_wcmmq_enable"] == "yes" and meta[sp.MAX_ORDER_KEY] == "100"
    legacy = spc.write_rows([res | {"moq_proven": False}], {1: {"sku": "A", "store_id": 1}})[0]
    assert "moq_proven" not in legacy and legacy["cap_moq"] == 10                               # a sheet MOQ never becomes a proof



def test_daily_range_proofs_use_a_supplier_that_can_fill_each_quantity_r5_biz01():
    # Codex witness: a cheap supplier holds 1 unit, a dearer one covers the rest; an order of 2 is filled (and costed) by the dearer one
    usable = sorted((o for o in sp.candidate_offers(item([offer("cheap-short", 50, 1), offer("covering", 200, 4000)]))
                     if not sp.offer_problem(o)), key=lambda o: o["cost"])
    quotes = {q: (D("1") if q == 1 else D("200")) for q in range(1, 101)}
    price_inc, shelf_ex = sp.round2(D("210.00") * D("1.2")), D("250.00")              # the witness re-price: 210 + 40
    got = spc.prove_supplied_range(1, 100, usable, quotes, price_inc, shelf_ex)
    for q in range(1, got + 1):                                       # every proven quantity clears the floor on its real supplier
        o = next(x for x in usable if x["stock"] >= q)
        assert pe.floor_ok(sp.unit_economics(o["cost"], price_inc, quotes[q] / q, o["basis"])["net_gp_unit"], q, shelf_ex)
    assert got == 1                                                   # q2 on the dearer supplier loses: not proven
    covered = [o for o in usable if o["stock"] >= 2]
    assert spc.prove_supplied_range(1, 100, covered, quotes, price_inc, shelf_ex) == got    # same answer as without the short offer
    assert spc.prove_supplied_range(1, 100, usable[:1], quotes, price_inc, shelf_ex) == 1   # no supplier for 2+: the proof stops
