"""supplier_api_offers.py (ITScope + Qogita offers, Best Source) and the API offer path of set_prices_sources.
Fixtures only: no network, no database."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import set_prices_sources as sps  # noqa: E402
import supplier_api_offers as apis  # noqa: E402

AOC, RYZEN = "04038986110723", "00730143315289"
NOW = datetime(2026, 11, 12, 18, 0, tzinfo=timezone.utc)
FRESH = "2026-11-12T18:30:00+01:00"   # 30 minutes before NOW


class Resp:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    def json(self):
        return self._body

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(f"HTTP {self.status_code}")


def item(name, price, stock, external=0, condition="1", stock_ts=FRESH, price_ts=FRESH, currency="EUR"):
    return {"conditionId": condition, "supplierName": name, "price": str(price), "stock": str(stock), "externalStock": str(external),
            "currencyCode": currency, "lastStockUpdate": stock_ts, "priceLastUpdate": price_ts}


class Session:
    def __init__(self, by_ean=None, by_keyword=None, fail=False):
        self.by_ean, self.by_keyword, self.fail, self.urls = by_ean or {}, by_keyword or {}, fail, []

    def get(self, url, headers=None, timeout=None):
        self.urls.append(url)
        if self.fail:
            raise ConnectionError("down")
        if "/search/ean=" in url:
            eans = url.split("ean=")[1].split("/")[0].split(",")
            return Resp(200, {"product": [p for e in eans for p in self.by_ean.get(e, [])]})
        if "/search/keywords=" in url:
            return Resp(200, {"product": self.by_keyword.get(url.split("keywords=")[1].split("/")[0], [])})
        raise AssertionError(url)


def offers_of(items, now=NOW):
    product = {"ean": "4038986110723", "manufacturerSKU": "U34E2M", "supplierItems": items}
    got, notes = apis.fetch_itscope(Session({"4038986110723": [product]}), [AOC], {}, auth=lambda: "x", now=now)
    return got[AOC], notes


def test_only_executable_itscope_items_become_offers():
    got, notes = offers_of([item("Good", 140, 3), item("Used", 50, 99, condition="3"), item("NoPrice", 0, 9),
                            item("ExternalOnly", 120, 0, external=40), item("Mixed", 150, 5, external=100),
                            item("StaleStock", 100, 9, stock_ts="2026-11-12T14:00:00+01:00"),
                            item("StalePrice", 100, 9, price_ts="2026-11-10T10:00:00+01:00"),
                            item("NoStamp", 100, 9, stock_ts=None), item("Future", 100, 9, stock_ts="2026-11-12T22:00:00+01:00")])
    assert [(o["supplier"], o["stock"]) for o in got] == [("ITScope API - Good", 3), ("ITScope API - Mixed", 5)]   # own stock only
    assert "no own stock 1" in notes[-1] and "stock older than gate 1" in notes[-1] and "price older than gate 1" in notes[-1]
    assert "missing or future timestamp 2" in notes[-1]


def amd(sku="100-100001084WOF", maker="AMD", ean="7301433152896", name="Wave"):
    return {"ean": ean, "manufacturerSKU": sku, "manufacturerName": maker, "supplierItems": [item(name, 318.49, 100)]}


def test_a_different_itscope_ean_prices_only_through_the_reviewed_equivalence_table():
    session = Session({"7301433152896": [amd()]}, {})
    got, notes = apis.fetch_itscope(session, [RYZEN], {}, auth=lambda: "x", now=NOW)
    assert [o["supplier"] for o in got[RYZEN]] == ["ITScope API - Wave"] and "reviewed equivalent ITScope EAN 7301433152896" in notes[0]
    assert apis.ITSCOPE_GTIN_EQUIVALENTS[RYZEN] == "7301433152896"


def suggest(products, part="X-1", brand="AMD"):
    other = "00000000000017"
    return apis.fetch_itscope(Session({}, {part: products}), [other], {other: [(part, brand)]}, auth=lambda: "x", now=NOW), other


def test_a_part_number_search_only_suggests_and_never_prices():
    (got, notes), key = suggest([amd(sku="X-1", ean="5555555555557")])
    assert got[key] == [] and "candidate(s) 5555555555557" in notes[0] and "not priced" in notes[0]
    (got, notes), key = suggest([amd(sku="X-1", maker="AMDifferent")])     # prefix of another maker: not even suggested
    assert got[key] == [] and notes == []
    (got, notes), key = suggest([amd(sku="X1")])                           # punctuation is significant
    assert got[key] == [] and notes == []
    assert apis.same_brand("AMD", "amd") and not apis.same_brand("AMDifferent", "AMD")


def test_currency_must_be_eur_or_gbp_and_gbp_needs_no_conversion():
    got, notes = offers_of([item("Pound", 100, 5, currency="GBP"), item("Dollar", 90, 5, currency="USD"), item("None", 90, 5, currency="")])
    assert [(o["supplier"], o["price_gbp"]) for o in got] == [("ITScope API - Pound", 100.0)]
    assert "missing or unsupported currency 2" in notes[-1]


def test_an_itscope_failure_raises():
    with pytest.raises(ConnectionError):
        apis.fetch_itscope(Session(fail=True), [AOC], {}, auth=lambda: "x", now=NOW)


def qogita_snapshot(fetched="2026-11-12T16:30:00Z", **rec):
    product = {"price_gbp": 195.52, "inventory": 31, "unit": 1, "preorder": False, "delivery_weeks": None, "offers": 2, "mov_gbp": 500} | rec
    return {"schema": "qogita-snapshot/v1", "fetched_utc": fetched, "price_basis": "catalogue movLimit=500",
            "products": {"4038986110723": product}}


def test_qogita_offers_come_from_the_two_hourly_snapshot():
    """Founder 2026-11-14: Qogita priced through the UK account from the 2-hourly movLimit=500 snapshot: location UK, the price is
    the landed cost (VAT reclaimed), stock = the inventory at that price, pack multiple and seller minimum carried on the offer."""
    got, notes = apis.fetch_qogita(None, None, [AOC], now=NOW, snapshot=qogita_snapshot())
    q = got[AOC][0]
    assert q["automatic"] and notes == [] and q["stock"] == 31 and q["location"] == "UK" and q["currency"] == "GBP"
    assert q["cost_rule"] == apis.COST_RULE_QOGITA_UK and q["unit"] == 1 and q["mov_gbp"] == 500.0 and q["terms_verified"] is True
    assert apis.landed_unit(q) == 195.52                       # no x0.60 / x0.90, no +20%: VAT reclaimed
    assert apis.best_source(got[AOC], 31)["chosen"]["source"] == apis.SOURCE_QOGITA
    assert apis.best_source(got[AOC], 32)["chosen"] is None   # its own stock must cover the MOQ
    got, _ = apis.fetch_qogita(None, None, [AOC], now=NOW, snapshot=qogita_snapshot(unit=6, preorder=True, delivery_weeks=2))
    assert got[AOC][0]["unit"] == 6 and got[AOC][0]["preorder"] is True and got[AOC][0]["delivery_weeks"] == 2


def test_qogita_snapshot_gates():
    got, _ = apis.fetch_qogita(None, None, [AOC], now=NOW, snapshot=qogita_snapshot(inventory=0))
    assert got[AOC] == []                                      # no stock at the GBP 500 tier: no offer
    stale = qogita_snapshot(fetched="2026-11-11T05:00:00Z")
    got, notes = apis.fetch_qogita(None, None, [AOC], now=NOW, snapshot=stale)
    assert not got[AOC][0]["automatic"] and "snapshot older than gate" in notes[0]
    got, notes = apis.fetch_qogita(None, None, [AOC], now=NOW, snapshot={})
    assert got[AOC] == [] and "snapshot missing" in notes[0]
    got, _ = apis.fetch_qogita(None, None, [AOC], now=NOW, snapshot=qogita_snapshot(mov_gbp=None))
    assert got[AOC][0]["automatic"] and got[AOC][0]["terms_verified"] is False


def test_qogita_ranks_against_itscope_on_landed_cost():
    """Compare landed costs using the private EU factor and the reclaimed-VAT Qogita rule."""
    its = offer("I", 100.0, 50)
    qog = offer("Q", 80.0, 50, "UK", "qogita_api") | {"cost_rule": apis.COST_RULE_QOGITA_UK}
    assert apis.landed_unit(its) == round(100.0 * float(str(apis.get_factor("real_price_factor_eu"))) * 1.2, 4) and apis.landed_unit(qog) == 80.0
    assert apis.best_source([qog, its], 10)["chosen"]["supplier"] == "I"


def offer(name, gbp, stock, location="EU", source="itscope_api", automatic=True):
    return {"supplier": name, "source": source, "location": location, "price_gbp": gbp, "stock": stock, "automatic": automatic}


def test_best_source_takes_price_and_stock_from_the_same_covering_offer():
    offers = [offer("A", 100.0, 3), offer("B", 110.0, 60), offer("C", 112.0, 500), offer("Q", 90.0, 500, "UK", "qogita_api")]
    d = apis.best_source(offers, 10)          # landed: A 90, B 99, C 100.8, Q (UK) 102.6
    assert d["chosen"]["supplier"] == "B" and d["display_stock"] == 60 and [b["supplier"] for b in d["backups"]] == ["C", "Q"]
    d = apis.best_source(offers, 100)
    assert d["chosen"]["supplier"] == "C" and d["display_stock"] == 500   # cap 10 x 100 = 1000 not reached
    assert apis.best_source(offers, 1000)["chosen"] is None and apis.best_source(offers, 1000)["display_stock"] == 0


def test_display_stock_is_capped_at_ten_moqs():
    assert apis.best_source([offer("Deep", 100.0, 900)], 8)["display_stock"] == 80


def test_a_price_far_below_the_next_is_excluded_as_unverified():
    d = apis.best_source([offer("Odd", 50.0, 100), offer("Normal", 100.0, 100)], 10)
    assert d["chosen"]["supplier"] == "Normal" and "unverified" in d["excluded"][0]["reason"]
    d = apis.best_source([offer("Odd", 40.0, 100), offer("Odd2", 60.0, 100), offer("Normal", 100.0, 100)], 10)   # chained outliers
    assert d["chosen"]["supplier"] == "Normal" and [e["supplier"] for e in d["excluded"]] == ["Odd", "Odd2"]
    assert apis.screen([offer("Only", 50.0, 100)])[0][0]["lone"] is True
    d = apis.best_source([offer("Close", 90.0, 100), offer("Normal", 100.0, 100)], 10)
    assert d["chosen"]["supplier"] == "Close"


def test_non_automatic_offers_are_reported_never_chosen():
    d = apis.best_source([offer("Q", 10.0, 999, "UK", "qogita_api", automatic=False), offer("B", 100.0, 50)], 10)
    assert d["chosen"]["supplier"] == "B" and d["excluded"][0]["supplier"] == "Q"


def test_offer_source_defaults_to_the_apis_and_fms_is_opt_in(monkeypatch):
    monkeypatch.delenv(sps.OFFER_SOURCE_ENV, raising=False)
    assert sps.offer_source() == "api"
    monkeypatch.setenv(sps.OFFER_SOURCE_ENV, "fms")
    assert sps.offer_source() == "fms"


def test_an_api_failure_stops_set_prices_instead_of_holding_every_price(monkeypatch):
    monkeypatch.setattr(sps, "resolve_fx", lambda o, n, p: {"rate": 0.85})
    monkeypatch.setattr(apis, "fetch_api_offers", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("down")))
    with pytest.raises(SystemExit, match="refused: ITScope/Qogita API offers unavailable"):
        sps.fetch_offers_from_apis(None, [AOC], {AOC: []}, [])


def test_fms_part_numbers_need_a_brand_and_skip_barcode_echoes(monkeypatch):
    rows = [{"ean": "8719706009812", "mpn": "8719706009812", "brand": "Seagate"},
            {"ean": "8592978162887, 8719706009812", "mpn": "ST8000VN004", "brand": "Seagate"},
            {"ean": "8719706009812", "mpn": "XYZ", "brand": "Unknown"}]
    monkeypatch.setattr(sps, "_rows", lambda conn, sql, params: rows)
    assert sps.fetch_fms_part_numbers(object(), ["08719706009812"]) == {"08719706009812": [("ST8000VN004", "Seagate")]}


def test_api_mode_ignores_a_spreadsheet_and_the_fms_mode_still_reads_it(monkeypatch, tmp_path):
    feed = tmp_path / "feed.xlsx"
    feed.write_bytes(b"not read in api mode")
    calls = []
    monkeypatch.setattr(sps, "read_feed", lambda path: calls.append(path) or ({}, [], NOW))
    kw = dict(gatherer=lambda keys, batch: sps.EMPTY_DATA, fx_resolver=lambda o, n, b: {"rate": 0.85}, now=NOW)
    monkeypatch.delenv(sps.OFFER_SOURCE_ENV, raising=False)
    sps.load_inputs(["4038986110723"], feed, **kw)
    assert calls == []
    monkeypatch.setenv(sps.OFFER_SOURCE_ENV, "fms")
    sps.load_inputs(["4038986110723"], feed, **kw)
    assert calls == [feed]


def test_an_api_outage_propagates_through_load_inputs_so_plan_and_check_stop(monkeypatch):
    def gatherer(keys, batch):
        raise SystemExit("refused: ITScope/Qogita API offers unavailable (ConnectionError); nothing priced or held")
    with pytest.raises(SystemExit, match="nothing priced or held"):
        sps.load_inputs(["4038986110723"], None, gatherer=gatherer, fx_resolver=lambda o, n, b: {"rate": 0.85}, now=NOW)


def test_api_offers_flow_through_rank_and_supplier_block():
    raw = {AOC: [{"supplier": "ITScope API - A", "location": "EU", "currency": "EUR", "price": 100.0, "price_gbp": None, "stock": 5,
                  "updated": FRESH, "source": "itscope_api", "automatic": True}]}
    apis.fill_gbp(raw, 0.85)
    screened = apis.executable_for_set_prices(raw)[AOC]
    assert screened[0]["price_gbp"] == 85.0
    block, problems = sps.supplier_block(sps.rank_offers(screened)[0], {"rate": 0.85, "source": "t"}, NOW, {})
    assert block["source"] == "itscope_api" and block["name"] == "ITScope API - A" and block["price_gbp"] == 85.0 and problems == []


def test_set_prices_caps_published_stock_at_ten_moqs_and_enforces_supplier_mov():
    import set_prices as sp
    row = {"store_id": 1, "verdict": "price", "price_ex": "100.00", "ship_unit_ex": "1.00", "moq": 4, "stock": 900, "sku": "X"}
    assert sp.store_update(row)["stock_quantity"] == 40
    assert sp.store_update(row | {"verdict": "hold"})["stock_quantity"] == 900   # a held row is not sellable; its stock is not capped
    from decimal import Decimal as Dec
    quotes = lambda qs: {q: Dec("5.00") for q in qs}
    base = {"cost": Dec("100"), "basis": sp.cost_basis("EU"), "stock": 500}
    free = sp.price_with_offer(Dec("200"), base | {"offer": {"mov_gbp": None}}, quotes)
    assert free["verdict"] == "price"
    held = sp.price_with_offer(Dec("200"), base | {"offer": {"mov_gbp": 100000}}, quotes)
    assert held["verdict"] == "hold" and "minimum order value" in held["reason"]


# --- founder 2026-11-13: "block etree permanently as a distributor" --------------------------------------------------------

def test_etree_is_never_an_offer_by_id_or_by_name():
    renamed = item("eTree Distribution", 90, 50) | {"supplierId": "99999999"}
    renumbered = item("Somebody", 91, 50) | {"supplierId": "10000556"}
    got, notes = offers_of([item("etree", 80, 50), renamed, renumbered, item("Good", 140, 3)])
    assert [o["supplier"] for o in got] == ["ITScope API - Good"]          # etree is cheapest and well stocked, still never chosen
    assert "blocked distributor 3" in notes[-1]


def test_the_etree_block_matches_whole_words_only():
    assert apis.blocked_distributor(name="ETREE") and apis.blocked_distributor(name="etree GmbH")
    assert not apis.blocked_distributor(name="Fleetree") and not apis.blocked_distributor(name="Street Trade")
    assert not apis.blocked_distributor("10000557", "Other")


def test_the_fms_rollback_source_drops_etree_too(monkeypatch):
    rows = [{"product_id": 1, "ean": "4038986110723", "mpn": "U34E2M", "run_id": "r", "built_at": NOW,
             "suppliers": [{"supplier": "etree", "price": 1}, {"supplier": "Good", "price": 2}]}]
    monkeypatch.setattr(sps, "_rows", lambda conn, sql, params: rows)
    out, _run = sps.fetch_fms_offers(None, [AOC])
    assert [o["supplier"] for o in out[AOC]] == ["Good"]


def test_best_source_buys_qogita_in_whole_packs_at_its_minimum():
    """Codex PR 297 R1 P1: GBP 10, packs of 6, GBP 500 minimum -> 54 is the smallest order; stock below it does not cover."""
    q = offer("Q", 10.0, 100, "UK", "qogita_api") | {"cost_rule": apis.COST_RULE_QOGITA_UK, "unit": 6, "mov_gbp": 500}
    assert apis.order_qty(q, 1) == 54 and apis.order_qty(q, 60) == 60 and apis.order_qty(q, 55) == 60
    d = apis.best_source([q], 1)
    assert d["chosen"] is not None and d["order_qty"] == 54 and d["display_stock"] == 100
    assert apis.best_source([q | {"stock": 53}], 1)["chosen"] is None
    its = offer("I", 10.0, 5)
    assert apis.order_qty(its, 3) == 3                                     # ITScope unchanged


def test_order_qty_reaches_the_minimum_at_fractional_penny_prices():
    """Codex PR 297 R2 P1: GBP 1.235 x 404 = 498.94 < 500, so 405 is the smallest order; it must agree with set_prices.order_rules."""
    q = offer("Q", 1.235, 405, "UK", "qogita_api") | {"cost_rule": apis.COST_RULE_QOGITA_UK, "unit": 1, "mov_gbp": 500}
    assert apis.order_qty(q, 1) == 405
    assert apis.best_source([q | {"stock": 404}], 1)["chosen"] is None


class Flaky:
    """Answers with the given statuses (or raises for an exception class) in order, then 200 with no product."""

    def __init__(self, *answers):
        self.answers, self.urls = list(answers), []

    def get(self, url, headers=None, timeout=None):
        self.urls.append(url)
        answer = self.answers.pop(0) if self.answers else 200
        if isinstance(answer, type):
            raise answer("down")
        return Resp(answer, {"product": []})


def test_a_part_number_with_a_slash_is_one_encoded_path_segment():
    session = Session()
    apis.fetch_itscope(session, [AOC], {AOC: [("SCY930/01", "Philips")]}, auth=lambda: "x", now=NOW)
    assert session.urls[-1].endswith("/search/keywords=SCY930%2F01/standard.json")


def test_a_part_number_with_a_hash_is_not_cut_off_as_a_url_fragment():
    session = Session()
    apis.fetch_itscope(session, [AOC], {AOC: [("CF#259A", "HP")]}, auth=lambda: "x", now=NOW)
    assert session.urls[-1].endswith("/search/keywords=CF%23259A/standard.json")


@pytest.mark.parametrize("first", [ConnectionError, 429, 503])
def test_a_transient_itscope_failure_is_retried_with_backoff(first):
    waits = []
    session = Flaky(first)
    got, _notes = apis.fetch_itscope(session, [AOC], {}, auth=lambda: "x", sleep=waits.append, now=NOW)
    assert got == {AOC: []} and len(session.urls) == 2 and waits[0] == apis.ITSCOPE_BACKOFF_S


def test_a_persistent_itscope_failure_still_raises_after_the_last_attempt():
    with pytest.raises(RuntimeError):
        apis.fetch_itscope(Flaky(503, 503, 503), [AOC], {}, auth=lambda: "x", now=NOW)
    session = Flaky(ConnectionError, ConnectionError, ConnectionError)
    with pytest.raises(ConnectionError):
        apis.fetch_itscope(session, [AOC], {}, auth=lambda: "x", now=NOW)
    assert len(session.urls) == apis.ITSCOPE_ATTEMPTS


def test_a_client_error_is_not_retried():
    session = Flaky(404)
    with pytest.raises(RuntimeError):
        apis.fetch_itscope(session, [AOC], {}, auth=lambda: "x", now=NOW)
    assert len(session.urls) == 1


# ---------------------------------------------------------------- supplier identity guard (controller 2026-12-02) ----

KEY_KNOWN = [("TL-SG1016D", "TP-Link")]


def test_an_offer_for_another_product_than_the_key_is_a_conflict():
    why = apis.identity_conflict({"mpn": "Q5953AC", "manufacturer": "HP"}, KEY_KNOWN)
    assert why and "Q5953AC" in why and "TL-SG1016D" in why


def test_a_rebadge_or_alias_that_keeps_the_part_or_the_brand_still_prices():
    assert apis.identity_conflict({"mpn": "TL-SG1016D", "manufacturer": "TPLINK Technologies"}, KEY_KNOWN) is None     # part matches, brand differs
    assert apis.identity_conflict({"mpn": "WDBYVG0020BBL-WESN", "manufacturer": "Western Digital"}, [("WDBYVG0020BBL", "WD")]) is None   # regional suffix
    assert apis.identity_conflict({"mpn": "OTHER-1234", "manufacturer": "TP-Link"}, KEY_KNOWN) is None                # brand matches, part differs
    assert apis.part_equivalent("tl sg1016d", "TL-SG1016D") and not apis.part_equivalent("AB1", "AB12")               # too short to prove


def test_nothing_to_compare_is_never_a_conflict():
    assert apis.identity_conflict({"mpn": "Q5953AC", "manufacturer": "HP"}, None) is None and apis.identity_conflict({"mpn": "Q5953AC"}, []) is None
    assert apis.identity_conflict({}, KEY_KNOWN) is None                                                            # an offer that names nothing
    assert apis.identity_conflict({"mpn": "5099206064201"}, KEY_KNOWN) is None                                       # a barcode echo is not a part number


def test_the_guard_drops_the_contradicting_offers_and_reports_what_is_left():
    good, bad = {"mpn": "TL-SG1016D", "manufacturer": "TP-Link", "supplier": "A"}, {"mpn": "Q5953AC", "manufacturer": "HP", "supplier": "B"}
    offers = {"K1": [good, bad], "K2": [bad], "K3": [good]}
    report = apis.apply_identity_guard(offers, {"K1": KEY_KNOWN, "K2": KEY_KNOWN, "K3": KEY_KNOWN})
    assert offers == {"K1": [good], "K2": [], "K3": [good]}
    assert report["K1"]["kept"] == 1 and report["K2"]["kept"] == 0 and report["K2"]["dropped"] == 1 and "K3" not in report


def test_itscope_offers_carry_the_manufacturer_name():
    product = {"ean": "1", "manufacturerSKU": "X-1234", "manufacturerName": "Acme", "supplierItems": [item("A", 10, 5)]}
    assert apis.itscope_raw_offers(product, NOW, {})[0]["manufacturer"] == "Acme"


# ---------------------------------------------------------------- Codex PR 742 R1 P1: incomplete identity is never a contradiction ----

def test_an_offer_without_both_part_and_brand_is_never_judged():
    known = [("BAD-999", "WrongBrand")]
    assert apis.identity_conflict({"mpn": "REAL-123"}, known) is None                                  # no brand on the offer
    assert apis.identity_conflict({"manufacturer": "HP"}, known) is None                               # no part on the offer
    assert apis.identity_conflict({"mpn": "REAL-123", "manufacturer": "HP"}, known) is not None       # control: both named, both contradict


def test_a_key_with_only_barcode_parts_or_brandless_parts_is_never_judged():
    offer = {"mpn": "REAL-123", "manufacturer": "HP"}
    assert apis.identity_conflict(offer, [("0810084693650", "Ubiquiti")]) is None                     # barcode-only known part
    assert apis.identity_conflict(offer, [("BAD-999", "")]) is None                                    # empty known brand
    assert apis.identity_conflict(offer, []) is None and apis.identity_conflict(offer, None) is None
    assert apis.identity_conflict(offer, [("0810084693650", "Ubiquiti"), ("BAD-999", "Acme")]) is not None   # a usable pair is still enough
