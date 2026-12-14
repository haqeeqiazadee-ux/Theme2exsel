"""EU routes (founder 2026-11-23): every purchase country -> NL (Envision Connect B.V.) -> every EU delivery country but the NL."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

ROOT = Path(os.environ.get("EU_TEST_ROOT") or Path(__file__).resolve().parents[2])
for p in (ROOT / "scripts" / "t2x_envision", ROOT / "scripts", ROOT / "scripts" / "cloud"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import founder_vat_rule  # noqa: E402
import pricing_engine as pe  # noqa: E402
import set_prices as sp  # noqa: E402
import set_prices_eu as eu  # noqa: E402

NOW = datetime.now(timezone.utc)
PURCHASE = sorted(founder_vat_rule.EU_MEMBERS) + ["UK"]


def offer(name, cost, stock, country="DE", seen=None):
    eur = country not in ("UK", "GB")
    at = (seen or NOW).isoformat(timespec="seconds")
    return {"name": name, "country": country, "currency": "EUR" if eur else "GBP", "price": str(round(cost / 0.86, 6) if eur else cost),
            "price_gbp": str(cost), "fx": "0.86", "stock": stock, "observed_utc": at, "fx_observed_utc": at if eur else None,
            "source": "itscope_api"}


def amazon(price_eur, seen=None):
    return {"price_inc_vat": str(price_eur), "observed_utc": (seen or NOW).isoformat(timespec="seconds"), "currency": "EUR"}


def item(offers, de="330.00", **local):
    fx_anchor = offer("fx", 999, 0, "DE") | {"price": "100", "price_gbp": "86"}   # an EUR->GBP rate only: no stock, never usable
    base = {"ean13": "0730143315555", "sku": "TEST-1", "store_id": 1, "problems": [], "offers": offers + [fx_anchor],
            "supplier": offers[0], "amazon_de": amazon(de) if de else None, "signals_de": {}}
    return base | {f"amazon_{k.lower()}": (v if isinstance(v, dict) else amazon(v)) for k, v in local.items()}


def product(moq=5, maximum="", ladder=None, price="250.00", enable="yes", mode="percentage", fixed=None):
    meta = [{"key": "ff_moq", "value": str(moq)}, {"key": "_wcmmq_min_qty", "value": str(moq)}, {"key": "_wcmmq_enable", "value": enable},
            {"key": sp.MAX_ORDER_KEY, "value": str(maximum)}, {"key": "ff_price_ex_ship", "value": "240.00"},
            {"key": "ff_ship_unit_ex", "value": "10.00"}, {"key": "_fixed_price_rules", "value": fixed or []}]
    if ladder:
        meta += [{"key": sp.TIER_PERCENT_KEY, "value": {str(k): str(v) for k, v in ladder.items()}}, {"key": sp.TIER_TYPE_KEY, "value": mode}]
    return {"id": 1, "regular_price": price, "meta_data": meta, "weight": "1.2", "dimensions": {"length": "30", "width": "20", "height": "10"}}


def flat(per_unit="6", base="20"):
    return lambda cc, qs: {q: D(base) + D(per_unit) * q for q in qs}


def usable_of(it):
    return eu.eu_offers(it, NOW, eu.current_fx(it, NOW)[0])


def brute_safe(res, prod, top, usable, quotes, dest):
    """Independent judge (Codex PR 371 R1): every quantity the store accepts (its enforced MOQ, else 1, to the map's top), at the deepest
    RAW ladder break at or below it (read from the product, not from the module's ranges), on the supplier that fills it (the cheapest
    real cost with stock >= q whose minimum order value q reaches) with THAT supplier's route VAT and the DHL total at q itself, clears
    the floor."""
    meta = {m["key"]: m["value"] for m in prod["meta_data"]}
    low = int(meta["_wcmmq_min_qty"]) if meta.get("_wcmmq_enable") == "yes" else 1
    ladder = {int(k): D(v) / 100 for k, v in (meta.get(sp.TIER_PERCENT_KEY) or {}).items()}
    ex, ship = D(res["price_ex"]), D(res["ship_unit_ex"])
    shelf = ex + ship
    for q in range(low, top + 1):
        delta = ladder[max(b for b in ladder if b <= q)] if any(b <= q for b in ladder) else D(0)
        o = next((x for x in sorted(usable, key=lambda x: x["cost"] * x["basis"]["factor"]) if x["stock"] >= q and sp.qty_fits(x, q)), None)
        if o is None:
            return False
        goods = ex - delta * shelf
        net = eu.unit_net(o["cost"] * o["basis"]["factor"], goods, quotes[q] / q, eu.route_vat(o["supplier_cc"], dest))
        if not pe.floor_ok(net, q, shelf * (1 - delta)):
            return False
    return True


# ------------------------------------------------------------------------------------------------------ route VAT ----

@pytest.mark.parametrize("supplier", PURCHASE)
@pytest.mark.parametrize("dest", eu.EU_DESTINATIONS)
def test_route_vat_follows_the_founder_rule_for_every_purchase_and_delivery_country(supplier, dest):
    v = eu.route_vat(supplier, dest)
    rate = eu.vat_rate(dest)
    if supplier == "UK":                                    # UK -> NL -> EU: import VAT in the delivery country, on goods and delivery
        assert v["rate"] == rate and v["on_freight"] and v["duty_flag"]
    elif supplier == dest:                                  # a purchase inside the delivery country: its VAT, not reclaimable here
        assert v["rate"] == rate and not v["on_freight"]
    else:                                                   # intra-EU reverse charge (incl. NL -> NL -> FR): VAT-neutral
        assert v["rate"] == 0
    assert v["route"] == f"{supplier} -> NL -> {dest}"
    assert v["rate"] == D(founder_vat_rule.rate_for("NL", dest, supplier)[0].rstrip("%")) / 100


def test_an_unknown_supplier_country_is_costed_as_the_dearest_case():
    v = eu.route_vat("", "FR")
    assert v["rate"] == D("0.20") and v["route"] == "?? -> NL -> FR"


def test_unit_net_carries_route_vat_as_a_cost():
    neutral = eu.unit_net(D("100"), D("200"), D("10"), eu.route_vat("DE", "FR"))
    domestic = eu.unit_net(D("100"), D("200"), D("10"), eu.route_vat("FR", "FR"))
    imported = eu.unit_net(D("100"), D("200"), D("10"), eu.route_vat("UK", "FR"))
    assert neutral == D("200") - 100 - 10 - D("0.02") * 200 - D("0.04") * 200
    assert neutral - domestic == D("20.00") and neutral - imported == D("22.00")


# -------------------------------------------------------------------------------------------------------- ceiling ----

def test_the_ceiling_is_the_cheapest_net_amazon_a_business_can_buy_at():
    fx = D("0.86")
    amz, w, _t = eu.amazon_ceiling(item([offer("a", 100, 500)], de="238.00", FR="240.00"), "FR", fx)
    assert amz == min(sp.round2(D("238") / D("1.19") * fx), sp.round2(D("240") / D("1.20") * fx)) and set(w) == {"DE", "FR"}
    only_de, w2, _t2 = eu.amazon_ceiling(item([offer("a", 100, 500)], de="238.00"), "PL", fx)
    assert only_de == sp.round2(D("238") / D("1.19") * fx) and set(w2) == {"DE"}
    stale = item([offer("a", 100, 500)], de=None)
    assert eu.amazon_ceiling(stale, "PL", fx)[0] is None


# ---------------------------------------------------------------------------------------------- what the store takes ----

def test_store_state_covers_the_minimum_to_the_maximum_with_every_ladder_range():
    s = eu.store_state(product(moq=5, maximum="40", ladder={10: 3, 20: 6}))
    assert s["low"] == 5 and s["top"] == 40
    assert s["ranges"] == [(5, 9, D(0)), (10, 19, D("0.03")), (20, 40, D("0.06"))]
    assert s["fp"]["ladder"] == {"10": "3", "20": "6"} and s["fp"]["max"] == "40" and s["fp"]["regular_price"] == "250.00"
    assert eu.store_state(product(moq=5, enable=""))["low"] == 1                  # an MOQ the plugin does not enforce serves from 1
    assert eu.store_state(product(moq=5))["top"] == sp.STOCK_CAP_MOQS * 5
    assert eu.store_state(product(price="")) is None


# ---------------------------------------------------------------------------------------- every route, priced safely ----

@pytest.mark.parametrize("supplier", ["DE", "FR", "IT", "ES", "NL", "PL", "UK"])
def test_every_route_is_priced_only_when_every_orderable_quantity_clears_the_floor(supplier):
    it = item([offer("a", 100, 500, supplier)], de="300.00", FR="310.00", IT="305.00", ES="300.00")
    prod = product(moq=5, maximum="40", ladder={10: 3, 20: 6})
    quotes = flat()
    out = eu.price_product(it, prod, quotes, pe.DEMAND_PRIORS["standard"], NOW)
    state = eu.store_state(prod)
    usable = usable_of(it)
    assert {r["dest"] for r in out["results"]} == set(eu.EU_DESTINATIONS)
    priced = [r for r in out["results"] if r["verdict"] == "price"]
    assert priced, "a 100 -> 300 product must price somewhere"
    for r in priced:
        assert r["route"] == f"{supplier} -> NL -> {r['dest']}"
        assert brute_safe(r, prod, state["top"], usable, {q: quotes(r["dest"], [q])[q] for q in range(1, 41)}, r["dest"])
        ceiling = eu.amazon_ceiling(it, r["dest"], D("0.86"))[0]
        assert D(r["shelf_ex"]) <= ceiling
    assert set(out["map"]["prices"]) == {r["dest"] for r in priced}


def test_a_route_whose_vat_cost_breaks_the_floor_is_held_while_reverse_charged_routes_price():
    # cost 100 x 0.60 = 75; Amazon net ~ 0.86 x 140/1.19: a domestic DE purchase adds 19% VAT on 75 and fails; DE -> FR does not
    it = item([offer("a", 125, 500, "DE")], de="140.00", FR="150.00")
    out = eu.price_product(it, product(moq=5, maximum="20"), flat("1", "5"), pe.DEMAND_PRIORS["standard"], NOW)
    by = {r["dest"]: r for r in out["results"]}
    assert by["FR"]["verdict"] == "price" and by["DE"]["verdict"] == "hold"
    assert "DE" not in out["map"]["prices"] and "FR" in out["map"]["prices"]


def test_a_live_ladder_discount_must_clear_the_floor_too():
    # a thin product: the base price clears the floor, 10% off it (the store's ladder from 10 units) does not, at any price
    it = item([offer("thin", 297, 500, "DE")], de="300.00")
    plain = eu.price_product(it, product(moq=5, maximum="20"), flat("1", "5"), pe.DEMAND_PRIORS["standard"], NOW)
    assert any(r["verdict"] == "price" for r in plain["results"])                  # the base price alone is sellable
    laddered = product(moq=5, maximum="20", ladder={10: 10})
    out = eu.price_product(it, laddered, flat("1", "5"), pe.DEMAND_PRIORS["standard"], NOW)
    state, usable = eu.store_state(laddered), usable_of(it)
    for r in out["results"]:
        assert r["verdict"] == "hold" or brute_safe(r, laddered, state["top"], usable, {q: D(5) + q for q in range(1, 21)}, r["dest"])
    assert out["map"]["prices"] == {}


def test_quantities_beyond_a_cheap_suppliers_stock_are_costed_on_the_supplier_that_can_fill_them():
    it = item([offer("cheap", 60, 6, "DE"), offer("dear", 160, 500, "FR")], de="300.00")
    prod = product(moq=5, maximum="40")
    out = eu.price_product(it, prod, flat(), pe.DEMAND_PRIORS["standard"], NOW)
    state, usable = eu.store_state(prod), usable_of(it)
    for r in out["results"]:
        if r["verdict"] == "price":
            assert brute_safe(r, prod, state["top"], usable, {q: flat()(r["dest"], [q])[q] for q in range(1, 41)}, r["dest"])


def test_missing_inputs_hold_every_country():
    it = item([offer("a", 100, 500)], de=None)
    out = eu.price_product(it, product(), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert all(r["verdict"] == "hold" for r in out["results"]) and out["map"]["prices"] == {}
    gap = eu.price_product(item([offer("a", 100, 500)]), product(), lambda cc, qs: {q: None for q in qs}, pe.DEMAND_PRIORS["standard"], NOW)
    assert all(r["verdict"] == "hold" for r in gap["results"])
    gone = eu.price_product(item([offer("a", 100, 500)]), product(price=""), flat(), pe.DEMAND_PRIORS["standard"], NOW)["map"]
    assert gone["prices"] == {} and gone["valid_until"] == 0                    # a clear map replaces any earlier approval


def test_a_qogita_rule_offer_is_never_used_for_an_eu_sale():
    q = offer("qogita", 50, 500, "DE") | {"cost_rule": sp.COST_RULE_QOGITA_UK}
    assert [o["offer"]["name"] for o in usable_of(item([q, offer("a", 100, 500)]))] == ["a"]


# ------------------------------------------------------------------------------------------------------- the store ----

def test_the_map_expires_and_carries_the_fingerprint_and_maximum():
    out = eu.price_product(item([offer("a", 100, 500)]), product(moq=5, maximum="40"), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    m = out["map"]
    assert set(m) == eu.MAP_KEYS and m["top"] == 40 and m["fp"]["max"] == "40"
    assert m["valid_until"] == int((NOW + timedelta(hours=eu.EU_APPROVAL_HOURS)).timestamp())
    eu.assert_eu_only({"update": [{"id": 1, "meta_data": [{"key": eu.EU_META_KEY, "value": json.dumps(m)}]}]})


@pytest.mark.parametrize("bad", [
    {"id": 1, "regular_price": "1", "meta_data": []},
    {"id": 1, "meta_data": [{"key": "ff_moq", "value": "1"}]},
    {"id": 1, "meta_data": [{"key": eu.EU_META_KEY, "value": "{}"}]},
    {"id": 1, "meta_data": [{"key": eu.EU_META_KEY, "value": json.dumps({"v": 1, "valid_until": 1, "fp": {}, "top": 1, "utc": "",
                                                                          "prices": {"NL": {"price_ex": "1", "ship_unit_ex": "0"}}})}]},
    {"id": 1, "meta_data": [{"key": eu.EU_META_KEY, "value": json.dumps({"v": 1, "valid_until": 1, "fp": {}, "top": 1, "utc": "",
                                                                          "prices": {"FR": {"price_ex": "0", "ship_unit_ex": "0"}}})}]},
])
def test_the_eu_write_guard_refuses_anything_but_the_map(bad):
    with pytest.raises(SystemExit):
        eu.assert_eu_only({"update": [bad]})


def test_every_eu_destination_has_a_dhl_reference_postcode_the_quote_worker_accepts():
    import re
    assert set(eu.EU_REFERENCE_POSTCODE) == set(eu.EU_DESTINATIONS) and "NL" not in eu.EU_DESTINATIONS and len(eu.EU_DESTINATIONS) == 26
    worker = (ROOT / "scripts" / "t2x_envision" / "set_prices_quote_worker.php").read_text(encoding="utf-8")
    pattern = re.search(r"preg_match\( '(/\^\[A-Za-z0-9[^']*\$/)', \(string\) \$set_prices_want\['postcode'\]", worker).group(1)
    rx = re.compile(pattern.strip("/"))
    assert all(rx.match(pc) for pc in eu.EU_REFERENCE_POSTCODE.values())


def test_run_eu_end_to_end_writes_only_the_proven_map(monkeypatch, tmp_path):
    import types

    import moq_sync
    import set_prices_check as spc
    import set_prices_keepa
    it = item([offer("a", 100, 500, "DE")], de="300.00")
    prod = product(moq=5, maximum="40", ladder={10: 3}) | {"sku": "TEST-1"}
    row = {"store_id": 1, "ean13": it["ean13"], "sku": "TEST-1", "verdict": "price"}
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([row], []))
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(sp, "active_feed", lambda: None)
    monkeypatch.setattr(sp, "load_inputs", lambda eans, feed, refresh: ([it], "test"))
    monkeypatch.setattr(sp, "fetch_store_by_sku", lambda session, api, skus: [prod])
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_de", lambda *a, **k: {"stub": True})
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_domain", lambda *a, **k: {"stub": True})
    asked = []

    class Quotes:
        def quotes(self, pid, value, qs, dest=None):
            asked.append(dest["country"])
            return {q: D(20) + 6 * q for q in qs}

        def close(self):
            pass
    monkeypatch.setattr(sp, "QuoteClient", Quotes)
    monkeypatch.setattr(sp, "OUT", tmp_path)
    sent = []
    monkeypatch.setattr(eu, "write_eu", lambda session, api, maps: (eu.assert_eu_only({"update": [
        {"id": pid, "meta_data": [{"key": eu.EU_META_KEY, "value": json.dumps(m)}]} for pid, m in maps.items()]}), sent.append(maps), [])[2])
    monkeypatch.setitem(sys.modules, "live_ops", types.SimpleNamespace(
        live_theme_sync=types.SimpleNamespace(client=lambda: types.SimpleNamespace(close=lambda: None)),
        backup_verified=lambda client, stamp: stamp == "good", purge=lambda client: {"verdict": "PASS"}))
    refused, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="bad"))
    assert code == 2 and refused["refused"] and sent == []                         # no verified backup: nothing written
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 0 and receipt["written"] == 1 and receipt["country_prices"] > 0 and set(asked) == set(eu.EU_DESTINATIONS)
    m = sent[0][1]
    assert set(m["prices"]) and m["fp"]["ladder"] == {"10": "3"} and m["top"] == 40 and list(tmp_path.glob("eu_*.json"))
    sent.clear()
    monkeypatch.setattr(sp, "load_inputs", lambda eans, feed, refresh: ([], "test"))      # Codex R1 #4: no inputs today
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 0 and receipt["products_cleared"] == 1 and sent[0][1]["prices"] == {} and sent[0][1]["valid_until"] == 0


# ------------------------------------------------------------------------------------------------ Codex PR 371 round 1 ----

def test_r1_1_every_supplier_that_could_fill_a_segment_is_proven_with_its_own_route_vat():
    # Codex witness: a domestic FR supplier (VAT a cost) sits between two cheaper-after-VAT DE suppliers inside one segment
    offers = [offer("de-cheap", 80, 5, "DE"), offer("fr-mid", 133.333333, 8, "FR"), offer("de-deep", 134.666667, 40, "DE")]
    it = item(offers, de="165.00", FR="200.00")
    prod = product(moq=5, maximum="40")
    out = eu.price_product(it, prod, lambda cc, qs: {q: D(5) for q in qs}, pe.DEMAND_PRIORS["standard"], NOW)
    fr = {r["dest"]: r for r in out["results"]}["FR"]
    assert fr["verdict"] == "hold" or brute_safe(fr, prod, 40, usable_of(it), {q: D(5) for q in range(1, 41)}, "FR")


def test_r1_2_a_ladder_break_at_or_below_the_minimum_applies_from_the_first_unit():
    s = eu.store_state(product(moq=5, maximum="40", ladder={5: 80}))
    assert s["ranges"] == [(5, 40, D("0.8"))]
    s2 = eu.store_state(product(moq=5, maximum="40", ladder={3: 4, 10: 6}))
    assert s2["ranges"] == [(5, 9, D("0.04")), (10, 40, D("0.06"))]
    it = item([offer("a", 100, 500, "DE")], de="300.00", FR="300.00")
    prod = product(moq=5, maximum="40", ladder={5: 80})
    out = eu.price_product(it, prod, lambda cc, qs: {q: D(5) for q in qs}, pe.DEMAND_PRIORS["standard"], NOW)
    for r in out["results"]:
        assert r["verdict"] == "hold" or brute_safe(r, prod, 40, usable_of(it), {q: D(5) for q in range(1, 41)}, r["dest"])
    assert out["map"]["prices"] == {}


def test_r1_3_stale_offers_fx_or_source_problems_never_price():
    old = NOW - timedelta(hours=eu.EU_VALID_HOURS + 1)
    stale = item([offer("a", 100, 500, "DE", seen=old)], de="300.00")
    stale["offers"] = [o | {"observed_utc": old.isoformat(), "fx_observed_utc": old.isoformat()} for o in stale["offers"]]
    assert all(r["verdict"] == "hold" for r in eu.price_product(stale, product(), flat(), pe.DEMAND_PRIORS["standard"], NOW)["results"])
    blank = item([offer("a", 100, 500, "DE") | {"observed_utc": ""}], de="300.00")
    assert usable_of(blank) == []
    broken = item([offer("a", 100, 500, "DE")], de="300.00") | {"problems": ["supplier source unavailable"]}
    assert all(r["verdict"] == "hold" for r in eu.price_product(broken, product(), flat(), pe.DEMAND_PRIORS["standard"], NOW)["results"])


def test_r1_3_the_approval_expires_with_its_oldest_input():
    seen = NOW - timedelta(hours=eu.EU_VALID_HOURS - eu.EU_MIN_LIFE_H - 0.5)          # the offer, not the run, bounds this approval
    it = item([offer("a", 100, 500, "DE", seen=seen)], de="300.00")
    out = eu.price_product(it, product(moq=5, maximum="40"), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert out["map"]["prices"] and out["map"]["valid_until"] == int((seen + timedelta(hours=eu.EU_VALID_HOURS)).timestamp())
    fresh = eu.price_product(item([offer("a", 100, 500, "DE")], de="300.00"), product(moq=5, maximum="40"), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert fresh["map"]["valid_until"] == int((NOW + timedelta(hours=eu.EU_APPROVAL_HOURS)).timestamp())   # the run bounds it (R2 #4)


def test_r1_5_every_required_amazon_market_must_be_fresh():
    fx = D("0.86")
    old = NOW - timedelta(days=30)
    assert eu.amazon_ceiling(item([offer("a", 100, 500)], de="300.00", FR=amazon("120.00", old)), "FR", fx)[0] is None
    assert eu.amazon_ceiling(item([offer("a", 100, 500)], de="300.00"), "FR", fx)[0] is None          # Amazon.fr unobserved
    assert eu.amazon_ceiling(item([offer("a", 100, 500)], de=None, FR="300.00"), "FR", fx)[0] is None  # Amazon.de missing
    assert eu.amazon_ceiling(item([offer("a", 100, 500)], de="300.00"), "PL", fx)[0] is not None       # no Amazon.pl: DE alone


def test_r1_6_unsupported_tier_forms_are_never_approved_and_the_fingerprint_covers_mode_and_size():
    assert eu.store_state(product(ladder={10: 3}, mode="fixed")) is None
    assert eu.store_state(product(fixed={"5": "1"})) is None
    fp = eu.store_state(product(ladder={10: 3}))["fp"]
    assert fp["tier_type"] == "percentage" and fp["weight"] == "1.2" and fp["length"] == "30" and fp["height"] == "10"
    out = eu.price_product(item([offer("a", 100, 500)]), product(ladder={10: 3}, mode="fixed"), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert out["map"]["prices"] == {} and out["map"]["valid_until"] == 0


def test_r1_8_the_map_carries_the_reference_dhl_totals_the_price_was_proven_on():
    out = eu.price_product(item([offer("a", 100, 500)], de="300.00"), product(moq=5, maximum="40"), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    for cc, p in out["map"]["prices"].items():
        assert {int(k) for k in p["dhl"]} == set(eu.segment_tops(eu.store_state(product(moq=5, maximum="40"))))
        assert all(D(v) == D(20) + 6 * int(k) for k, v in p["dhl"].items())


# ------------------------------------------------------------------------------------- the store side (PHP CLI, Codex R1 #6-#9) ----

PHP_STORE_CHECK = r'''<?php
// PHP CLI check of the EU section of envision-nl-price.php and the bridge, with WordPress/WooCommerce stubbed.
// Usage: php php_eu_check.php <envision-nl-price.php> <envision-pricing-bridge.php>
define( 'ABSPATH', __DIR__ );
define( 'REST_REQUEST', true );
$GLOBALS['meta'] = array();
$GLOBALS['dest'] = 'FR';
$GLOBALS['postcode'] = '75001';
$GLOBALS['exempt'] = false;
$GLOBALS['dhl'] = array( 'total' => 30.0 );
$GLOBALS['notices'] = array();
$GLOBALS['cart'] = array();
function get_post_meta( $id, $key = '', $single = false ) {
	if ( '' === $key ) { return array_map( static function ( $v ) { return array( $v ); }, $GLOBALS['meta'][ $id ] ?? array() ); }
	return $GLOBALS['meta'][ $id ][ $key ] ?? '';
}
function wc_format_decimal( $v, $dp ) { return number_format( (float) $v, $dp, '.', '' ); }
function add_filter() {}
function add_action() {}
function __( $t ) { return $t; }
function get_option( $k, $d = false ) { return 'envision_uk_launch' === $k ? 'yes' : $d; }
function wc_add_notice( $m, $t ) { $GLOBALS['notices'][] = $m; }
function envision_dhl_quote( $package ) { $GLOBALS['quoted'] = $package['destination']; return $GLOBALS['dhl']; }
class WC_Product { public $id; function __construct( $id ) { $this->id = $id; } function is_type( $t ) { return false; } function get_id() { return $this->id; } function get_parent_id() { return 0; } function get_name() { return 'P' . $this->id; } }
class Customer { function get_shipping_country() { return $GLOBALS['dest']; } function get_billing_country() { return $GLOBALS['dest']; } function get_is_vat_exempt() { return $GLOBALS['exempt']; } function get_shipping_postcode() { return $GLOBALS['postcode']; } }
class Cart { function get_cart() { return $GLOBALS['cart']; } function is_empty() { return ! $GLOBALS['cart']; } function remove_cart_item( $k ) { unset( $GLOBALS['cart'][ $k ] ); } }
class WCx { public $customer; public $cart; function __construct() { $this->customer = new Customer(); $this->cart = new Cart(); } }
class Errs { public $codes = array(); function add( $c, $m ) { $this->codes[] = $c; } }
function WC() { static $w; return $w ?: ( $w = new WCx() ); }
require $argv[2];   // bridge: envision_store_destination, envision_eu_b2b_country
require $argv[1];   // the plugin

$fails = array();
function check( $name, $ok ) { global $fails; if ( ! $ok ) { $fails[] = $name; } }
$valid = array( 'v' => 1, 'valid_until' => time() + 3600, 'deadline' => time() + 7200, 'top' => 40, 'utc' => '',
	'fp' => array( 'regular_price' => '250.00', 'ff_price_ex_ship' => '240.00', 'ff_ship_unit_ex' => '10.00', 'ff_moq' => '5', 'min' => '5', 'enable' => 'yes', 'max' => '40', 'tier_type' => 'percentage',
		'ladder' => array( '10' => '3' ), 'weight' => '1.2', 'length' => '30', 'width' => '20', 'height' => '10', 'global_unique_id' => '0730143315555' ),
	'prices' => array( 'FR' => array( 'price_ex' => '200.50', 'ship_unit_ex' => '4.25', 'dhl' => array( '5' => '25', '11' => '40', '40' => '90' ) ) ) );
$base = array( 'ff_ship_unit_ex' => '10.00', 'ff_price_ex_ship' => '240.00', '_regular_price' => '250.00', 'ff_moq' => '5', '_wcmmq_min_qty' => '5', '_wcmmq_enable' => 'yes',
	'_wcmmq_max_qty' => '40', '_percentage_price_rules' => array( 10 => '3' ), '_tiered_price_rules_type' => 'percentage', '_fixed_price_rules' => '',
	'_weight' => '1.2', '_length' => '30', '_width' => '20', '_height' => '10', '_global_unique_id' => '0730143315555' );
$p = new WC_Product( 7 );
$set = function ( $map, $extra = array() ) use ( $base ) { $GLOBALS['meta'][7] = array_merge( $base, $extra, array( 'envision_eu_prices' => json_encode( $map ) ) ); };
$price = function () use ( $p ) { return envision_eu_price( '999', $p ); };

$set( $valid );
check( 'dest_fr', 'FR' === envision_eu_dest() );
check( 'valid_price', '204.75' === $price() );
check( 'valid_top', 40 === envision_eu_entry( $p, 'FR' )['top'] );
$GLOBALS['dest'] = 'DE';
check( 'other_country_none', 'DE' === envision_eu_dest() && '' === $price() );
$GLOBALS['dest'] = 'FR';
foreach ( array(
	'expired' => array( array_merge( $valid, array( 'valid_until' => time() - 1 ) ), array() ),
	'price_changed' => array( $valid, array( '_regular_price' => '251.00' ) ),
	'moq_changed' => array( $valid, array( '_wcmmq_min_qty' => '4' ) ),
	'max_changed' => array( $valid, array( '_wcmmq_max_qty' => '' ) ),
	'ladder_changed' => array( $valid, array( '_percentage_price_rules' => array( 10 => '5' ) ) ),
	'ladder_added' => array( $valid, array( '_percentage_price_rules' => array( 10 => '3', 20 => '6' ) ) ),
	'tier_mode_fixed' => array( $valid, array( '_tiered_price_rules_type' => 'fixed' ) ),
	'fixed_rules_added' => array( $valid, array( '_fixed_price_rules' => array( 5 => '1' ) ) ),
	'weight_changed' => array( $valid, array( '_weight' => '2.0' ) ),
	'height_changed' => array( $valid, array( '_height' => '11' ) ),
	'gtin_changed' => array( $valid, array( '_global_unique_id' => '0730143315556' ) ),
	'deadline_passed' => array( array_merge( $valid, array( 'deadline' => time() - 1 ) ), array() ),
	'no_deadline' => array( array_diff_key( $valid, array( 'deadline' => 1 ) ), array() ),
	'uk_parts_changed' => array( $valid, array( 'ff_price_ex_ship' => '241.00' ) ),
	'role_percentage_rule' => array( $valid, array( '_customer_percentage_price_rules' => array( 5 => '80' ) ) ),
	'role_fixed_rule' => array( $valid, array( '_wholesale_fixed_price_rules' => array( 5 => '1' ) ) ),
	'bad_version' => array( array_merge( $valid, array( 'v' => 2 ) ), array() ),
	'zero_price' => array( array_merge( $valid, array( 'prices' => array( 'FR' => array( 'price_ex' => '0', 'ship_unit_ex' => '1', 'dhl' => array( '5' => '1' ) ) ) ) ), array() ),
	'no_dhl' => array( array_merge( $valid, array( 'prices' => array( 'FR' => array( 'price_ex' => '9', 'ship_unit_ex' => '1', 'dhl' => array() ) ) ) ), array() ),
) as $name => $case ) {
	$set( $case[0], $case[1] );
	check( $name, '' === $price() );
}
$GLOBALS['meta'][7] = $base;
check( 'no_map', '' === $price() );
$set( $valid );
$GLOBALS['dest'] = 'GB';
check( 'gb_untouched', '999' === $price() && '' === envision_eu_dest() );
$GLOBALS['dest'] = 'NL';
check( 'nl_untouched', '999' === $price() && '' === envision_eu_dest() );
$GLOBALS['dest'] = 'US';
check( 'non_eu_is_gb', 'GB' === envision_store_destination() );
$GLOBALS['dest'] = 'FR';
$GLOBALS['meta'][8] = array( '_regular_price' => '9' );
$plain = new WC_Product( 8 );
check( 'unmanaged_not_sold_to_eu', '' === envision_eu_price( '9', $plain ) && false === envision_eu_purchasable( true, $plain ) );
$GLOBALS['dest'] = 'GB';
check( 'unmanaged_untouched_in_gb', '9' === envision_eu_price( '9', $plain ) && true === envision_eu_purchasable( true, $plain ) );
$GLOBALS['dest'] = 'FR';

// the basket: unmanaged lines are removed, quantities above top refused, the business and delivery gates over the Store API
$GLOBALS['cart'] = array( 'a' => array( 'data' => $p, 'quantity' => 8 ), 'b' => array( 'data' => $plain, 'quantity' => 1 ) );
$GLOBALS['notices'] = array();
$GLOBALS['exempt'] = false;
envision_eu_check_cart();
check( 'cart_drops_unmanaged', ! isset( $GLOBALS['cart']['b'] ) && isset( $GLOBALS['cart']['a'] ) );
check( 'rest_b2b_gate', count( array_filter( $GLOBALS['notices'], static function ( $n ) { return false !== strpos( $n, 'VAT-registered' ); } ) ) === 1 );
$GLOBALS['exempt'] = true;
$GLOBALS['notices'] = array();
envision_eu_check_cart();
check( 'exempt_within_delivery_ok', array() === $GLOBALS['notices'] && 'FR' === $GLOBALS['quoted']['country'] && '75001' === $GLOBALS['quoted']['postcode'] );
$GLOBALS['dhl'] = array( 'total' => 40.01 );   // 8 units: the proven reference is the total at top 11 = 40
$GLOBALS['notices'] = array();
envision_eu_check_cart();
check( 'delivery_over_reference_refused', count( $GLOBALS['notices'] ) === 1 && false !== strpos( $GLOBALS['notices'][0], 'outside the listed price' ) );
$GLOBALS['dhl'] = null;
$e = new Errs();
envision_eu_checkout_gates( array(), $e );
check( 'no_quote_refused_classic', array( 'envision_eu_delivery' ) === $e->codes );
$GLOBALS['dhl'] = array( 'total' => 30.0 );
$GLOBALS['cart']['a']['quantity'] = 41;
$GLOBALS['notices'] = array();
envision_eu_check_cart();
check( 'over_top_refused', count( array_filter( $GLOBALS['notices'], static function ( $n ) { return false !== strpos( $n, 'at most 40' ); } ) ) === 1 );
$GLOBALS['cart']['a']['quantity'] = 8;
$GLOBALS['exempt'] = false;
$e = new Errs();
envision_eu_checkout_gates( array(), $e );
check( 'classic_b2b_gate', in_array( 'envision_eu_b2b', $e->codes, true ) );
$GLOBALS['dest'] = 'GB';
$e = new Errs();
envision_eu_checkout_gates( array(), $e );
check( 'gb_checkout_untouched', array() === $e->codes );
check( 'vies_only_eu_under_launch', ! envision_vies_should_exempt( array( 'billing_country' => 'GB' ) ) && ! envision_vies_should_exempt( array( 'billing_country' => 'NL' ) ) );
check( 'allowance_smallest_top', 40.0 === envision_eu_line_allowance( array( 'dhl' => array( '5' => '25', '11' => '40', '40' => '90' ) ), 8 )
	&& null === envision_eu_line_allowance( array( 'dhl' => array( '5' => '25' ) ), 6 ) );
$GLOBALS['dest'] = 'FR';
$set( $valid, array( '_customer_percentage_price_rules' => '' ) );
check( 'empty_role_rule_ok', '204.75' === $price() );
echo json_encode( array( 'verdict' => $fails ? 'FAIL' : 'PASS', 'checks' => 43, 'failed' => $fails ) ), "\n";
exit( $fails ? 1 : 0 );
'''


def _php():
    import shutil
    for cand in (os.environ.get("PHP_BIN"), shutil.which("php"), "C:/q/icqa/tools/php/php.exe"):
        if cand and Path(cand).exists():
            return cand
    return None


@pytest.mark.skipif(_php() is None, reason="no PHP CLI on this machine")
def test_the_store_sells_eu_deliveries_only_at_a_current_proven_price_to_a_verified_business(tmp_path):
    import subprocess
    script = tmp_path / "eu_store_check.php"
    script.write_text(PHP_STORE_CHECK, encoding="utf-8")
    mu = ROOT / "roadmap" / "phase2" / "amazon_own" / "envision-connect" / "mu-plugins"
    done = subprocess.run([_php(), str(script), str(mu / "envision-nl-price.php"), str(mu / "envision-pricing-bridge.php")],
                          capture_output=True, timeout=60)
    out = done.stdout.decode("utf-8", "replace").strip().splitlines()
    assert done.returncode == 0 and out and json.loads(out[-1]) == {"verdict": "PASS", "checks": 43, "failed": []}, out


def test_r1_3_a_stale_offer_is_ignored_and_never_shortens_or_backs_an_approval():
    old = NOW - timedelta(hours=eu.EU_VALID_HOURS + 5)
    it = item([offer("stale-cheap", 60, 500, "DE", seen=old), offer("fresh", 100, 500, "DE")], de="300.00")
    assert [o["offer"]["name"] for o in usable_of(it)] == ["fresh"]
    out = eu.price_product(it, product(moq=5, maximum="40"), flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert out["map"]["prices"] and out["map"]["valid_until"] == int((NOW + timedelta(hours=eu.EU_APPROVAL_HOURS)).timestamp())


# ------------------------------------------------------------------------------------------------ Codex PR 371 round 2 ----

def test_r2_1_a_supplier_whose_minimum_order_value_is_reached_inside_a_segment_is_proven_too():
    # Codex witness: the FR supplier's GBP 700 minimum is reached at 8 units, inside the segment [6, 11]; domestic VAT makes it dearest
    offers = [offer("de-cheap", 80, 5, "DE"), offer("fr-mov", 133.333333, 8, "FR") | {"mov_gbp": "550"}, offer("de-deep", 134.666667, 40, "DE")]
    it = item(offers, de="166.00", FR="166.00")
    prod = product(moq=5, maximum="40")
    usable = usable_of(it)
    assert any(o["offer"]["name"] == "fr-mov" for o in eu.fillers(usable, 6, 11))
    out = eu.price_product(it, prod, lambda cc, qs: {q: D(5) for q in qs}, pe.DEMAND_PRIORS["standard"], NOW)
    fr = {r["dest"]: r for r in out["results"]}["FR"]
    assert fr["verdict"] == "hold" or brute_safe(fr, prod, 40, usable, {q: D(5) for q in range(1, 41)}, "FR")


def test_r2_2_every_eur_offer_is_costed_at_the_one_current_rate_not_its_cached_conversion():
    stale_conv = offer("a", 100, 500, "DE") | {"price": "200", "price_gbp": "100", "fx_observed_utc": "2020-01-01T00:00:00+00:00"}
    it = item([stale_conv], de="165.00", FR="165.00")
    rate, _seen = eu.current_fx(it, NOW)
    assert rate == D("0.86")                                                       # the fresh anchor's conversion
    assert [o["cost"] for o in usable_of(it)] == [D("172.00")]                     # EUR 200 x 0.86, not the cached GBP 100
    out = eu.price_product(it, product(moq=5, maximum="40"), lambda cc, qs: {q: D(5) for q in qs}, pe.DEMAND_PRIORS["standard"], NOW)
    real = D("200") * D("0.86") * D("0.60")
    for r in out["results"]:
        if r["verdict"] == "price":
            net = eu.unit_net(real, D(r["price_ex"]), D(1), eu.route_vat("DE", r["dest"]))
            assert pe.floor_ok(net, 5, D(r["shelf_ex"]))
    assert eu.eu_offers(it, NOW, None) == []                                       # no current rate: no EUR offer at all


def test_r2_3_role_based_tier_rules_are_never_approved():
    prod = product(moq=5, maximum="40")
    prod["meta_data"].append({"key": "_customer_percentage_price_rules", "value": {"5": "80"}})
    assert eu.store_state(prod) is None
    out = eu.price_product(item([offer("a", 100, 500)], de="300.00", FR="300.00"), prod, flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert out["map"]["prices"] == {} and out["map"]["valid_until"] == 0
    empty = product(moq=5, maximum="40")
    empty["meta_data"].append({"key": "_customer_percentage_price_rules", "value": ""})
    assert eu.store_state(empty) is not None


def test_the_fingerprint_carries_the_product_identity():
    prod = product(moq=5, maximum="40") | {"global_unique_id": "0730143315555"}
    assert eu.store_state(prod)["fp"]["global_unique_id"] == "0730143315555"


def _approved(it=None, prod=None):
    it = it or item([offer("a", 100, 500, "DE")], de="300.00", FR="300.00", IT="300.00", ES="300.00")
    prod = prod or product(moq=5, maximum="40")
    out = eu.price_product(it, prod, flat(), pe.DEMAND_PRIORS["standard"], NOW)
    assert out["map"]["prices"]
    return it, prod, out["map"]


def test_r2_4_the_hourly_recheck_renews_what_still_holds():
    it, prod, old = _approved()
    later = NOW + timedelta(hours=1)
    new = eu.recheck_map(it, prod, old, later)
    assert new["prices"] == old["prices"] and new["fp"] == old["fp"] and new["top"] == old["top"]
    assert new["valid_until"] == int((later + timedelta(hours=eu.EU_APPROVAL_HOURS)).timestamp())
    eu.assert_recheck(old, new, later)


def test_r2_4_the_recheck_drops_a_country_once_costs_rise_and_clears_on_any_change():
    it, prod, old = _approved()
    later = NOW + timedelta(hours=1)
    dearer = item([offer("a", 310, 500, "DE")], de="300.00", FR="300.00", IT="300.00", ES="300.00")   # supplier price rise
    assert eu.recheck_map(dearer, prod, old, later)["prices"] == {}
    changed = product(moq=5, maximum="40", price="251.00")                         # a later Set Prices write
    assert eu.recheck_map(it, changed, old, later) == eu.clear_map(later)
    assert eu.recheck_map(None, prod, old, later) == eu.clear_map(later)            # inputs gone
    stale_amazon = dict(it, amazon_fr=amazon("300.00", NOW - timedelta(days=30)))
    assert "FR" not in eu.recheck_map(stale_amazon, prod, old, later)["prices"]
    expired = dict(old, valid_until=int((NOW - timedelta(minutes=1)).timestamp()))
    assert eu.recheck_map(it, prod, expired, NOW) is None                           # nothing live to renew


@pytest.mark.parametrize("tamper", ["add_country", "change_price", "longer", "new_fp"])
def test_r2_4_a_recheck_may_only_renew_or_narrow(tamper):
    it, prod, old = _approved()
    later = NOW + timedelta(hours=1)
    new = json.loads(json.dumps(eu.recheck_map(it, prod, old, later)))
    if tamper == "add_country":
        new["prices"]["XX"] = next(iter(new["prices"].values()))
    elif tamper == "change_price":
        cc = next(iter(new["prices"]))
        new["prices"][cc] = dict(new["prices"][cc], price_ex="999.00")
    elif tamper == "longer":
        new["valid_until"] += 3600 * 24
    else:
        new["fp"] = dict(new["fp"], regular_price="1.00")
    with pytest.raises(SystemExit):
        eu.assert_recheck(old, new, later)


def test_r2_4_run_recheck_end_to_end_needs_no_dhl_and_no_backup(monkeypatch):
    import types

    import moq_sync
    import set_prices_check as spc
    import set_prices_keepa
    it, prod, old = _approved()
    live = dict(prod, sku="TEST-1", meta_data=prod["meta_data"] + [{"key": eu.EU_META_KEY, "value": json.dumps(old)}])
    row = {"store_id": 1, "ean13": it["ean13"], "sku": "TEST-1", "verdict": "price"}
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([row], []))
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(sp, "active_feed", lambda: None)
    dearer = item([offer("a", 310, 500, "DE")], de="300.00", FR="300.00", IT="300.00", ES="300.00")
    monkeypatch.setattr(sp, "load_inputs", lambda eans, feed, refresh: ([dearer], "test"))
    monkeypatch.setattr(sp, "fetch_store_by_sku", lambda session, api, skus: [live])
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_de", lambda *a, **k: {})
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_domain", lambda *a, **k: {})
    monkeypatch.setattr(sp, "QuoteClient", lambda: (_ for _ in ()).throw(AssertionError("no DHL call on a re-check")))
    sent = []
    monkeypatch.setattr(eu, "write_eu", lambda session, api, maps: (sent.append(maps), [])[1])
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp=None, recheck=True))
    assert code == 0 and receipt["mode"] == "eu_recheck_execute" and receipt["cleared"] == 1
    assert sent[0][1]["prices"] == {} and sent[0][1]["valid_until"] == 0


# ------------------------------------------------------------------------------------------------ Codex PR 371 round 3 ----

def _stub_run(monkeypatch, live, loader, quoter=None):
    import types

    import moq_sync
    import set_prices_check as spc
    import set_prices_keepa
    row = {"store_id": 1, "ean13": "0730143315555", "sku": "TEST-1", "verdict": "price"}
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([row], []))
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(moq_sync, "woo", lambda: (None, "api"))
    monkeypatch.setattr(sp, "active_feed", lambda: None)
    monkeypatch.setattr(sp, "load_inputs", loader)
    monkeypatch.setattr(sp, "fetch_store_by_sku", lambda session, api, skus: [live])
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_de", lambda *a, **k: {})
    monkeypatch.setattr(set_prices_keepa, "attach_amazon_domain", lambda *a, **k: {})
    if quoter is not None:
        monkeypatch.setattr(sp, "QuoteClient", quoter)
    import tempfile
    monkeypatch.setattr(sp, "OUT", Path(tempfile.mkdtemp(prefix="eu_test_")))
    sent = []
    monkeypatch.setattr(eu, "write_eu", lambda session, api, maps: (sent.append(maps), [])[1])
    monkeypatch.setitem(sys.modules, "live_ops", types.SimpleNamespace(
        live_theme_sync=types.SimpleNamespace(client=lambda: types.SimpleNamespace(close=lambda: None)),
        backup_verified=lambda client, stamp: True, purge=lambda client: {"verdict": "PASS"}))
    return sent


@pytest.mark.parametrize("recheck", [False, True])
def test_r3_1_a_source_outage_clears_every_live_approval(monkeypatch, recheck):
    import types
    it, prod, old = _approved()
    live = dict(prod, sku="TEST-1", meta_data=prod["meta_data"] + [{"key": eu.EU_META_KEY, "value": json.dumps(old)}])

    def outage(eans, feed, refresh):
        raise RuntimeError("supplier source unavailable")
    sent = _stub_run(monkeypatch, live, outage)
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good", recheck=recheck))
    assert code == 1 and receipt["error"] == "RuntimeError" and receipt["invalidated"] == 1
    assert sent == [{1: sent[0][1]}] and sent[0][1]["prices"] == {} and sent[0][1]["valid_until"] == 0 and sent[0][1]["deadline"] == 0
    dry, _ = eu.run_eu(types.SimpleNamespace(execute=False, stamp=None, recheck=recheck))
    assert "invalidated" not in dry                                                # a dry run never writes


def test_r3_1_a_quote_outage_in_the_daily_run_clears_too(monkeypatch):
    import types
    it, prod, old = _approved()
    live = dict(prod, sku="TEST-1", meta_data=prod["meta_data"] + [{"key": eu.EU_META_KEY, "value": json.dumps(old)}])

    class Down:
        def quotes(self, *a, **k):
            raise ConnectionError("ssh down")

        def close(self):
            pass
    sent = _stub_run(monkeypatch, live, lambda eans, feed, refresh: ([it], "test"), Down)
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 1 and receipt["invalidated"] == 1 and sent[0][1]["prices"] == {}


def test_r3_1_no_recheck_renews_past_the_daily_deadline():
    it, prod, old = _approved()
    assert old["deadline"] == int((NOW + timedelta(hours=eu.EU_VALID_HOURS)).timestamp())
    late = NOW + timedelta(hours=eu.EU_VALID_HOURS - 1)
    renewed = eu.recheck_map(dict(it, **{k: amazon("300.00", late) for k in ("amazon_de", "amazon_fr", "amazon_it", "amazon_es")},
                                     offers=[o | {"observed_utc": late.isoformat(), "fx_observed_utc": late.isoformat()} for o in it["offers"]]),
                             prod, dict(old, valid_until=int((late + timedelta(minutes=30)).timestamp())), late)
    assert renewed == eu.clear_map(late)                                           # under 2 h left before the deadline: cleared
    forged = dict(old, deadline=old["deadline"] + 3600)
    with pytest.raises(SystemExit):
        eu.assert_recheck(old, forged | {"valid_until": old["valid_until"]}, NOW)


def test_r3_1_the_uk_price_parts_are_in_the_fingerprint():
    fp = eu.store_state(product(moq=5, maximum="40"))["fp"]
    assert fp["ff_price_ex_ship"] == "240.00" and fp["ff_ship_unit_ex"] == "10.00"


# ------------------------------------------------------------------------------------------------ Codex PR 371 round 4 ----

def _live(prod, old):
    return dict(prod, sku="TEST-1", meta_data=prod["meta_data"] + [{"key": eu.EU_META_KEY, "value": json.dumps(old)}])


def test_r4_1_a_dhl_staging_systemexit_clears_live_approvals(monkeypatch):
    import types
    it, prod, old = _approved()

    def staging_fails():
        raise SystemExit("could not stage the DHL quote worker")
    sent = _stub_run(monkeypatch, _live(prod, old), lambda eans, feed, refresh: ([it], "test"), staging_fails)
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 1 and receipt["error"] == "SystemExit" and receipt["invalidated"] == 1 and sent[0][1]["prices"] == {}


def test_r4_1_a_backup_refusal_clears_live_approvals_and_publishes_nothing(monkeypatch):
    import types
    it, prod, old = _approved()
    dearer = item([offer("a", 400, 500, "DE")], de="300.00", FR="300.00", IT="300.00", ES="300.00")

    class Quotes:
        def quotes(self, pid, value, qs, dest=None):
            return {q: D(5) for q in qs}

        def close(self):
            pass
    sent = _stub_run(monkeypatch, _live(prod, old), lambda eans, feed, refresh: ([dearer], "test"), Quotes)
    monkeypatch.setitem(sys.modules, "live_ops", types.SimpleNamespace(
        live_theme_sync=types.SimpleNamespace(client=lambda: types.SimpleNamespace(close=lambda: None)),
        backup_verified=lambda client, stamp: False, purge=lambda client: {"verdict": "PASS"}))
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="bad"))
    assert code == 2 and receipt["refused"] and receipt["invalidated"] == 1
    assert len(sent) == 1 and all(not m["prices"] and m["valid_until"] == 0 for m in sent[0].values())   # only clears went out


def test_r4_1_invalidate_mode_clears_every_live_approval_and_a_dry_run_writes_nothing(monkeypatch):
    import types
    it, prod, old = _approved()
    sent = _stub_run(monkeypatch, _live(prod, old), lambda eans, feed, refresh: (_ for _ in ()).throw(AssertionError("no inputs needed")))
    dry, code = eu.run_eu(types.SimpleNamespace(execute=False, stamp=None, invalidate=True))
    assert code == 0 and dry["invalidated"] == 0 and sent == []
    done, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp=None, invalidate=True))
    assert code == 0 and done["invalidated"] == 1 and sent[0][1]["prices"] == {}


def test_r4_1_an_unreachable_store_is_reported_not_called_fail_closed(monkeypatch):
    import types

    import moq_sync
    it, prod, old = _approved()
    _stub_run(monkeypatch, _live(prod, old), lambda eans, feed, refresh: (_ for _ in ()).throw(RuntimeError("source down")))
    monkeypatch.setattr(moq_sync, "woo", lambda: (_ for _ in ()).throw(ConnectionError("store down")))
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good", invalidate=True))
    assert code == 1 and receipt["invalidated"] == 0 and receipt["invalidate_error"] == "ConnectionError"


def _daily():
    import moq_daily
    return moq_daily


@pytest.mark.parametrize("where", ["check_fails", "check_backup_fails", "check_write_fails", "eu_backup_fails"])
def test_r4_1_the_daily_task_clears_eu_approvals_whenever_it_stops_before_the_eu_stage(where, monkeypatch):
    md = _daily()
    monkeypatch.setattr(md, "EU_ROUTES_LIVE", True)   # the EU wiring, for when EU is unparked
    calls = []

    def run(name, *args):
        calls.append(args)
        if args[0] == "eu":
            return 0, {"invalidated": 1}
        if where == "check_fails" and args == ("check",):
            return 1, {}
        if where == "check_write_fails" and "--execute" in args:
            return 1, {}
        return 0, {"actions": 0 if where == "eu_backup_fails" else 2}
    backup = (lambda: "") if where in ("check_backup_fails", "eu_backup_fails") else (lambda: "s")
    step = md.set_prices_followup(True, run, backup, lambda: True, "")
    assert ("eu", "--invalidate", "--execute") in calls and step["rc"] == 1
    assert not any(a[:2] == ("eu", "--execute") for a in calls)                    # no new EU prices on a stopped day
    calls.clear()
    md.set_prices_followup(False, run, backup, lambda: True, "")
    assert not any(a[0] == "eu" for a in calls)                                     # a dry run never clears


def test_r4_a_write_that_does_not_read_back_is_cleared(monkeypatch):
    import types
    it, prod, old = _approved()
    _stub_run(monkeypatch, _live(prod, old), lambda eans, feed, refresh: ([it], "test"),
              lambda: types.SimpleNamespace(quotes=lambda pid, value, qs, dest=None: {q: D(20) + 6 * q for q in qs}, close=lambda: None))
    writes = []

    def flaky(session, api, maps):
        writes.append(maps)
        return list(maps) if len(writes) == 1 else []
    monkeypatch.setattr(eu, "write_eu", flaky)
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 1 and receipt["read_back_failures"] == [1] and writes[1] == {1: eu.clear_map(datetime.fromisoformat(
        receipt["utc"].replace("Z", "+00:00")))}


def test_r4_unreadable_receipts_fail_rather_than_skip(monkeypatch):
    import types

    import set_prices_check as spc
    monkeypatch.setattr(spc, "load_receipts", lambda: [])
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: ([], ["plan unreadable"]))
    import moq_sync
    monkeypatch.setattr(moq_sync, "moq_load_env", lambda: None)
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 1 and receipt["receipt_problems"] == ["plan unreadable"]


def test_run_eu_refuses_before_any_io_when_private_factors_are_missing(monkeypatch):
    import types

    import moq_sync
    import set_prices_check as spc
    touched = []
    monkeypatch.setattr(sp, "real_price_factor_problem", lambda: "refused: private factors unavailable")
    monkeypatch.setattr(moq_sync, "moq_load_env", lambda: touched.append("env"))
    monkeypatch.setattr(spc, "load_receipts", lambda: touched.append("receipts") or [])
    monkeypatch.setattr(spc, "active_rows", lambda receipts, read: touched.append("rows") or ([{"store_id": 1}], []))
    monkeypatch.setattr(eu, "invalidate", lambda rows, now: touched.append("invalidate") or (0, None))
    receipt, code = eu.run_eu(types.SimpleNamespace(execute=True, stamp="good"))
    assert code == 2 and receipt["refused"] == ["refused: private factors unavailable"]
    assert touched == []   # no env load, no receipt read, no live approval touched


# ------------------------------------------------- PR-B Gate B P1: an FX-store rate follows the store's own staleness rule
FRI_ASOF = datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)      # ECB rate dated Fri 11 Dec 2026 (as-of = 00:00 UTC)
STORE_LIMIT = timedelta(hours=144)


def store_item(now, *, as_of=FRI_ASOF, limit=STORE_LIMIT, store=True):
    """An item priced from the FX store (supplier block: true as-of in fx_observed_utc, the store's deadline in fx_valid_until);
    store=False = the same as-of from the legacy chain (no deadline)."""
    def stamp(o):
        if o["currency"] != "EUR":
            return o
        extra = {"fx_valid_until": (as_of + limit).isoformat(timespec="seconds")} if store else {}
        return o | {"fx_observed_utc": as_of.isoformat(timespec="seconds")} | extra
    # SYNTHETIC prices only (G14): 111.11 / 333.33 ... are made-up test values, not any supplier's cost.
    a = stamp(offer("a", 111.11, 500, "DE", seen=now))
    anchor = stamp(offer("fx", 999.99, 0, "DE", seen=now) | {"price": "111.11", "price_gbp": "95.5546"})   # synthetic 0.86
    return {"ean13": "0000000000000", "sku": "SYNTHETIC-1", "store_id": 1, "problems": [], "offers": [a, anchor], "supplier": a,
            "amazon_de": amazon("333.33", now), "amazon_fr": amazon("344.44", now), "amazon_it": amazon("338.88", now),
            "signals_de": {}}


@pytest.mark.parametrize("now", [datetime(2026, 12, 11, 18, 0, tzinfo=timezone.utc),     # Fri evening (18 h old)
                                 datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc),     # Sat (36 h: past the 26 h window)
                                 datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)])    # Mon before ECB publishes (84 h)
def test_store_fx_is_current_until_the_store_deadline_fri_sat_mon(now):
    it = store_item(now)
    rate, anchor = eu.current_fx(it, now)
    assert round(rate, 6) == D("0.86")
    assert anchor + timedelta(hours=eu.EU_VALID_HOURS) == FRI_ASOF + STORE_LIMIT     # the approval window ends at the store deadline
    assert it["supplier"]["fx_observed_utc"] == FRI_ASOF.isoformat(timespec="seconds")   # provenance keeps the true as-of
    out = eu.price_product(it, product(moq=5, maximum="40", ladder={10: 3, 20: 6}), flat(), pe.DEMAND_PRIORS["standard"], now)
    assert any(r["verdict"] == "price" for r in out["results"]) and out["map"]["prices"]
    assert out["map"]["valid_until"] <= int((FRI_ASOF + STORE_LIMIT).timestamp())


def test_store_fx_past_its_deadline_and_legacy_fx_keep_failing_closed():
    late = FRI_ASOF + STORE_LIMIT + timedelta(hours=1)
    assert eu.current_fx(store_item(late), late) == (None, None)
    sat = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    assert eu.current_fx(store_item(sat, store=False), sat) == (None, None)          # legacy: the 26 h window, unchanged
    fresh = FRI_ASOF + timedelta(hours=3)
    rate, seen = eu.current_fx(store_item(fresh, store=False), fresh)
    assert (round(rate, 6), seen) == (D("0.86"), FRI_ASOF)
