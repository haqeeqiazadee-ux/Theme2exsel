"""set_prices_sources.py: pure rules with fixtures (no network, no database)."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import set_prices_keepa as spk  # noqa: E402
import set_prices_sources as sps  # noqa: E402

NOW = datetime(2026, 11, 9, 12, 0, tzinfo=timezone.utc)
FX = {"rate": 0.85, "source": "test fx", "observed_utc": "2026-11-09T12:00:00+00:00"}
HEADER = ["MPN / SKU", "EAN ", "Brand", "Categaory", "Title", "EU-to-UK check", "Stock", "EU Cost Price", "GBP",
          "Amazon Price", "Difference"]


def feed_grid():
    values = [HEADER,
              ["U7-Pro", "810084693650", "UBIQUITI", "Wi-Fi", "U7 Pro", "", 200, 162, 135.12, 175.99, 40.87],
              ["USW-24-PoE", 817882028554, "Ubiquiti", "Switches", "USW", "", 100, 349, 291.09, 369, 77.9],
              ["", None, "", "", "", "", None, None, None, None, None],
              ["BAD", "abc", "", "", "", "", 1, 1, 1, 1, 0]]
    formulas = [HEADER,
                ["U7-Pro", "810084693650", "", "", "", "", 200, 162, "=H2*0.8340765", 175.99, "=J2-I2"],
                ["USW-24-PoE", 817882028554, "", "", "", "", 100, 349, "=H3*0.8340765", 369, "=J3-I3"],
                [None] * 11, ["BAD", "abc", "", "", "", "", 1, 1, "=H5*0.8", 1, "=J5-I5"]]
    return values, formulas


def offer(supplier, location, price, currency, price_gbp, stock, updated="2026-11-09T07:00:00+00:00", pid=1):
    return {"supplier": supplier, "location": location, "price": price, "currency": currency,
            "price_gbp": price_gbp, "stock": stock, "updated": updated, "product_id": pid, "mpn": "U7-Pro"}


# ------------------------------------------------------------------------------------------- EAN rules
def test_normalise_ean_pads_to_gtin13_and_shortens_gtin14():
    assert sps.normalise_ean("810084693650") == "0810084693650"
    assert sps.normalise_ean(810084693650) == "0810084693650"
    assert sps.normalise_ean(8.10084693650e11) == "0810084693650"
    assert sps.normalise_ean("00810084693650") == "0810084693650"
    assert sps.normalise_ean("0817882028554") == "0817882028554"
    assert sps.normalise_ean("abc") is None and sps.normalise_ean("0000000000") is None
    assert sps.normalise_ean("12345678901234") is None          # a real GTIN-14 is not an EAN-13


def test_gtin14_and_code_tokens_cover_both_spellings_and_lists():
    assert sps.gtin14("810084693650") == sps.gtin14("0810084693650") == "00810084693650"
    assert sps.code_tokens("1210002635530, 6935364084233") == ["01210002635530", "06935364084233"]
    assert sps.code_tokens("5902887099311, 0810084691090, 81") == ["05902887099311", "00810084691090"]


# ------------------------------------------------------------------------------------------- feed parsing
def test_feed_parsing_matches_headers_and_reads_fx_from_formula():
    values, formulas = feed_grid()
    rows, problems = sps.parse_feed_rows(values, formulas)
    assert set(rows) == {"0810084693650", "0817882028554"}
    row = rows["0817882028554"]
    assert row["sku"] == "USW-24-PoE" and row["stock"] == 100 and row["eu_cost_eur"] == 349
    assert row["amazon_price_inc_vat"] == 369 and row["fx"] == 0.8340765
    assert problems == ["feed row 5: no usable EAN"]


def test_feed_without_formulas_has_no_fx_and_duplicate_ean_is_reported():
    values, _ = feed_grid()
    values = values[:3] + [values[1]]
    rows, problems = sps.parse_feed_rows(values)
    assert rows["0810084693650"]["fx"] is None
    assert problems == ["feed row 4: duplicate EAN 0810084693650"]


def test_feed_fx_only_from_a_formula():
    assert sps.feed_fx("=H2*0.8340765") == 0.8340765
    assert sps.feed_fx("135.12") is None and sps.feed_fx(None) is None


# ------------------------------------------------------------------------------------------- offer choice
def test_cheapest_effective_offer_eu_reduced_for_ranking_and_out_of_stock_skipped():
    offers = [offer("UK cheap", "UK", 130, "GBP", 130, 5),
              offer("EU", "EU", 165, "EUR", 141.9, 46),          # 141.9 x 0.60 = 106.4 < 130
              offer("EU none", "EU", 100, "EUR", 86, 0),         # out of stock
              offer("Nowhere", "US", 50, "USD", 40, 10),         # not EU/UK
              offer("Zero", "UK", 0, "GBP", 0, 10)]
    assert sps.choose_offer(offers)["supplier"] == "EU"
    assert sps.choose_offer([offers[2], offers[3]]) is None


def test_offer_tie_goes_to_larger_stock():
    a, b = offer("A", "UK", 100, "GBP", 100, 3), offer("B", "UK", 100, "GBP", 100, 30)
    assert sps.choose_offer([a, b])["supplier"] == "B"


def test_supplier_block_converts_eur_at_resolved_fx_and_carries_time():
    block, problems = sps.supplier_block(offer("EU", "EU", 100, "EUR", 86, 4), FX, NOW, {"run_id": 31, "built_at": NOW})
    assert block["price_gbp"] == 85.0 and block["fx"] == 0.85 and block["fx_source"] == "test fx"
    assert block["country"] == "EU" and block["observed_utc"] == "2026-11-09T07:00:00+00:00" and block["age_days"] == 0.21
    assert block["source"].startswith("fms:") and block["fms_run_id"] == 31 and problems == []
    block, problems = sps.supplier_block(offer("EU", "EU", 100, "EUR", 86, 4), {"rate": None}, NOW, None)
    assert block["price_gbp"] is None and problems == ["no FX rate for EUR"]
    assert sps.supplier_block(None, FX, NOW, None) == (None, ["no in-stock FMS offer"])


# ------------------------------------------------------------------------------------------- ASIN + Amazon
def test_asin_prefers_the_candidate_whose_mpn_is_the_sku():
    cands = [{"asin": "B0BTZB7F88", "mpn": "AMD Ryzen 7 7800X3D", "source": "x"},
             {"asin": "B0CKKY9743", "mpn": "100-100000910WOF", "source": "y"}]
    asin, notes = sps.choose_asin(cands, "100-100000910WOF")
    assert asin == "B0CKKY9743" and notes == ["other ASIN candidates: B0BTZB7F88"]
    assert sps.choose_asin(cands, None)[0] == "B0BTZB7F88"
    assert sps.choose_asin([], "x") == (None, ["no ASIN for EAN"])


def test_staleness_boundary_is_seven_days():
    fresh = {"asin": "B0", "price_inc_vat": 100.0, "observed": NOW - timedelta(days=7), "source": "k"}
    stale = dict(fresh, observed=NOW - timedelta(days=7, minutes=30))
    assert sps.amazon_block(fresh, NOW)[1] == []
    block, problems = sps.amazon_block(stale, NOW)
    assert problems == ["stale Amazon price"] and block["age_days"] == 7.02 and block["source"] == "k"
    assert sps.amazon_block(None, NOW) == (None, ["no Amazon UK price"])


def test_freshest_observation_wins_across_stores():
    old = {"asin": "B0", "price_inc_vat": 99.0, "observed": NOW - timedelta(days=40), "source": "a"}
    new = {"asin": "B0", "price_inc_vat": 116.9, "observed": NOW - timedelta(days=17), "source": "b"}
    assert sps.freshest([old, new])["source"] == "b"


def test_keepa_dynamic_buy_box_minor_units_only_when_api_shaped():
    fetched = datetime(2026, 9, 22, 8, 25, tzinfo=timezone.utc)
    obs = sps.dynamic_buy_box("B09VCHR1VH", {"Current": 11690, "Shipping": 0, "Last Update": 8270383}, fetched)
    assert obs["price_inc_vat"] == 116.9 and obs["observed"].date().isoformat() == "2026-09-22"
    shaped = sps.dynamic_buy_box("B0", {"Current": 36900, "Shipping": 250, "Landing Shape": "api_minor_units_v1"}, fetched)
    assert shaped is None  # Undated components cannot establish a total.
    assert sps.dynamic_buy_box("B0", {"Current": 116.9}, fetched) is None          # unproven scale: unpriced
    assert sps.dynamic_buy_box("B0", {"Current": -1, "Last Update": 8270383}, fetched) is None


# ------------------------------------------------------------------------------------------- override + assembly
def fake_data():
    key = "00810084693650"
    return {"offers": {key: [offer("WORTMANN", "EU", 163.9, "EUR", 140.95, 100)]}, "run": {"run_id": 31, "built_at": NOW},
            "asins": {key: [{"asin": "B0TESTASIN", "mpn": "U7-Pro", "source": "inventory.master_product.barcode"}]},
            "amazon": [{"asin": "B0TESTASIN", "price_inc_vat": 180.0, "observed": NOW - timedelta(days=20), "source": "keepa:x"}]}


def test_load_inputs_db_only_reports_stale_amazon_and_never_raises(monkeypatch):
    out = sps.load_inputs(["810084693650", "not-an-ean"], gatherer=lambda keys, p: fake_data(),
                          fx_resolver=lambda o, now, p: FX, now=NOW)
    good, bad = out
    assert good["ean13"] == "0810084693650" and good["asin"] == "B0TESTASIN" and good["sku"] == "U7-Pro"
    assert good["supplier"]["name"] == "WORTMANN" and good["supplier"]["price_gbp"] == round(163.9 * 0.85, 4)
    assert good["amazon"]["price_inc_vat"] == 180.0 and good["problems"] == ["stale Amazon price"]
    assert good["amazon_refresh"]["needed"] and not good["amazon_refresh"]["executed"]
    assert bad["problems"][0] == "not an EAN"


def test_one_bad_product_does_not_stop_the_batch(monkeypatch):
    data = fake_data()
    data["offers"]["00810010071156"] = [{"price": "x"}]     # broken offer row for a second product
    real = sps.build_product

    def flaky(ean13, data, fx, now):
        if ean13 == "0810010071156":
            raise ValueError("boom")
        return real(ean13, data, fx, now)

    monkeypatch.setattr(sps, "build_product", flaky)
    out = sps.load_inputs(["810084693650", "810010071156"], gatherer=lambda k, p: data,
                          fx_resolver=lambda o, now, p: FX, now=NOW)
    assert out[0]["supplier"] and out[1]["problems"] == ["source error: ValueError"]


def test_gather_failure_is_a_problem_not_an_exception():
    def boom(keys, problems):
        raise RuntimeError("db down")
    out = sps.load_inputs(["810084693650"], gatherer=boom, fx_resolver=lambda o, now, p: FX, now=NOW)
    assert out[0]["supplier"] is None and "source gather failed: RuntimeError" in out[0]["problems"]


def test_feed_overrides_cost_stock_and_amazon_with_sources():
    product = sps.build_product("0810084693650", fake_data(), FX, NOW)
    row = {"row": 2, "sku": "U7-Pro", "stock": 200, "eu_cost_eur": 162.0, "amazon_price_inc_vat": 175.99, "fx": 0.8340765}
    out = sps.apply_feed(product, row, None, NOW - timedelta(hours=2), NOW)
    assert out["supplier"]["price"] == 162.0 and out["supplier"]["fx"] == 0.8340765
    assert out["supplier"]["price_gbp"] == round(162 * 0.8340765, 4) and out["supplier"]["source"] == "feed row 2"
    assert out["supplier"]["stock"] == 200 and out["db_supplier"]["name"] == "WORTMANN"
    assert out["amazon"]["price_inc_vat"] == 175.99 and out["amazon"]["source"] == "feed row 2"
    assert out["problems"] == [] and out["db_amazon"]["price_inc_vat"] == 180.0
    cmp = sps.compare_with_feed(out, row)
    assert cmp["db_cost_eur_diff"] == 1.9 and cmp["amazon_diff"] == 4.01 and cmp["db_stock"] == 100


def test_fx_override_beats_feed_formula_and_stock_only_row_keeps_db_cost():
    product = sps.build_product("0810084693650", fake_data(), FX, NOW)
    out = sps.apply_feed(product, {"row": 2, "eu_cost_eur": 100.0, "fx": 0.83}, 0.9, NOW, NOW)
    assert out["supplier"]["fx"] == 0.9 and out["supplier"]["fx_source"] == "override"
    out = sps.apply_feed(product, {"row": 3, "stock": 7}, None, NOW, NOW)
    assert out["supplier"]["name"] == "WORTMANN" and out["supplier"]["stock"] == 7
    assert out["supplier"]["stock_source"] == "feed row 3" and "stale Amazon price" in out["problems"]


def test_resolve_fx_order_override_sheet_ecb():
    problems: list[str] = []
    assert sps.resolve_fx(0.9, NOW, problems)["source"] == "override"
    got = sps.resolve_fx(None, NOW, problems, sheet=lambda: 0.87, ecb=lambda: (0.86, "2026-11-07"))
    assert got["rate"] == 0.87 and got["source"].startswith("MOQ DHL Settings")

    def broken():
        raise OSError("no sheets")
    got = sps.resolve_fx(None, NOW, problems, sheet=broken, ecb=lambda: (0.86, "2026-11-07"))
    assert got == {"rate": 0.86, "source": "ECB eurofxref-daily EUR->GBP", "observed_utc": "2026-11-07",
                   "notes": ["MOQ FX cell unreadable: OSError"]}
    assert problems == []          # a fallback rate is noted on the rate, it is not a hold reason


def test_sku_prefers_identity_mpn_over_fms_article_number():
    data = fake_data()
    key = "00810084693650"
    data["offers"][key][0]["mpn"] = "807355"                       # a feed article number, not an MPN
    data["asins"][key] = [{"asin": "B0TESTASIN", "mpn": "0810084693650", "source": "x"},   # barcode echo
                          {"asin": "B0TESTASIN", "mpn": "U7-Pro", "source": "y"}]
    product = sps.build_product("0810084693650", data, FX, NOW)
    assert product["sku"] == "U7-Pro" and product["sku_source"] == "identity mpn"


# ------------------------------------------------------------------------------- live Keepa refresh (offline)
FETCHED = datetime(2026, 11, 9, 12, 0, tzinfo=timezone.utc)


def keepa_record(asin="B0TESTASIN", amazon=-1, buy_box=17599, last_update=8337278):
    current = [-1] * 19
    current[0], current[18] = amazon, buy_box
    return {"asin": asin, "domainId": 2, "lastUpdate": last_update, "stats": {"current": current}}


def test_buy_box_pence_to_pounds_with_time_and_source():
    obs = spk.buy_box_from_record(keepa_record(buy_box=17599, last_update=1), FETCHED)
    assert obs["price_inc_vat"] == 175.99 and obs["source"] == "keepa_live" and obs["asin"] == "B0TESTASIN"
    assert obs["basis"].startswith("buy_box_shipping") and obs["observed"] == spk.keepa_minute_to_utc(1)  # Source time stays old


def test_amazon_fallback_and_sentinels():
    obs = spk.buy_box_from_record(keepa_record(amazon=16999, buy_box=-1), FETCHED)
    assert obs["price_inc_vat"] == 169.99 and obs["basis"].startswith("amazon")
    assert spk.buy_box_from_record(keepa_record(amazon=-2, buy_box=-1), FETCHED) is None
    assert spk.buy_box_from_record({"stats": {"current": [-1]}}, FETCHED) is None         # short array, no csv 18
    assert spk.buy_box_from_record({}, FETCHED) is None                                    # no stats at all
    assert spk.keepa_current(keepa_record(buy_box=True), 18) is None


def test_keepa_last_update_wins_when_later_than_fetch():
    later = int((FETCHED + timedelta(minutes=3) - sps.KEEPA_EPOCH).total_seconds() // 60)
    obs = spk.buy_box_from_record(keepa_record(last_update=later), FETCHED)
    assert obs["observed"] == FETCHED + timedelta(minutes=3)


class FakeLease:
    def __init__(self):
        self.entered = self.exited = 0

    def __call__(self):
        return self

    def __enter__(self):
        self.entered += 1
        return self

    def __exit__(self, *exc):
        self.exited += 1


class FakeKeepa:
    unit, lookup_unit = 5, 1

    def __init__(self, left=100, records=None, code_asin="B0FROMCODE", inside=None):
        self.left, self.records, self.code_asin, self.inside = left, records or {}, code_asin, inside
        self.fetched, self.looked_up = [], []

    def token_status(self):
        if self.inside is not None:
            assert self.inside.entered > self.inside.exited, "token call outside the lease"
        return self.left

    def lookup_asin(self, ean13):
        self.looked_up.append(ean13)
        self.left -= 1
        return self.code_asin, 1.0

    def fetch(self, asin):
        if self.inside is not None:
            assert self.inside.entered > self.inside.exited, "fetch outside the lease"
        self.fetched.append(asin)
        self.left -= 5
        return {"status": "OK"}, 5.0

    def load_record(self, asin):
        return self.records.get(asin, keepa_record(asin=asin))


def stale_products():
    stale = {"price_inc_vat": 99.0, "observed_utc": "x", "source": "keepa:old", "age_days": 74.0, "asin": "B0OLD00000"}
    return [{"ean13": "0810084693650", "asin": None, "amazon": None, "problems": ["no ASIN for EAN", "no Amazon UK price"]},
            {"ean13": "0810084691090", "asin": "B0OLD00000", "amazon": stale, "problems": ["stale Amazon price"]},
            {"ean13": "0810010071156", "asin": "B0FRESH000", "amazon": dict(stale, age_days=1.0), "problems": []}]


def test_refresh_holds_the_lease_resolves_by_code_and_applies_live_price():
    lease = FakeLease()
    client = FakeKeepa(inside=lease)
    products = stale_products()
    receipt = spk.refresh_amazon_prices(products, client=client, lease=lease, now=lambda: FETCHED, sleep=lambda s: None)
    assert lease.entered == 1 and lease.exited == 1 and receipt["lease"] == "released"
    assert client.looked_up == ["0810084693650"] and client.fetched == ["B0FROMCODE", "B0OLD00000"]
    first, second, untouched = products
    assert first["asin"] == "B0FROMCODE" and first["asin_source"].startswith("keepa code=") and first["problems"] == []
    assert second["amazon"]["source"] == "keepa_live" and second["amazon"]["price_inc_vat"] == 175.99
    assert second["amazon_previous"]["source"] == "keepa:old" and second["problems"] == []
    assert "amazon_refresh" not in untouched
    assert receipt["tokens_spent"] == 11.0 and receipt["refreshed"] == 2


def test_lease_is_released_when_a_fetch_raises_and_the_batch_continues():
    lease = FakeLease()

    class Boom(FakeKeepa):
        def fetch(self, asin):
            raise RuntimeError("https://api.keepa.com/?key=SECRET")

    products = stale_products()
    receipt = spk.refresh_amazon_prices(products, client=Boom(), lease=lease, now=lambda: FETCHED, sleep=lambda s: None)
    assert lease.entered == lease.exited == 1
    assert products[1]["amazon_refresh"]["status"] == "ERROR RuntimeError"
    assert "SECRET" not in repr(products) and "SECRET" not in repr(receipt)


def test_busy_lease_spends_nothing():
    class Busy:
        def __enter__(self):
            raise TimeoutError("busy")

        def __exit__(self, *exc):
            return False

    client = FakeKeepa()
    products = stale_products()
    receipt = spk.refresh_amazon_prices(products, client=client, lease=Busy, sleep=lambda s: None)
    assert receipt["lease"] == "not acquired: TimeoutError" and client.fetched == [] and client.looked_up == []
    assert products[1]["amazon_refresh"]["status"] == "REFUSED"


def test_budget_cap_and_floor_refuse_rather_than_overdraw():
    client = FakeKeepa(left=100)
    products = stale_products()
    receipt = spk.refresh_amazon_prices(products, client=client, lease=FakeLease(), cap=6, now=lambda: FETCHED,
                                        sleep=lambda s: None)
    assert client.fetched == ["B0FROMCODE"] and receipt["tokens_spent"] == 6.0
    assert products[1]["amazon_refresh"] == {"needed": True, "requested": True, "executed": False,
                                             "status": "REFUSED", "reason": "run token cap reached", "asin": "B0OLD00000"}
    low = FakeKeepa(left=22)          # 22 - 1 >= 20 lets the lookup through; 21 - 5 < 20 needs a refill wait
    waits: list[float] = []
    products = stale_products()
    spk.refresh_amazon_prices(products, client=low, lease=FakeLease(), max_wait_s=30, now=lambda: FETCHED,
                              sleep=waits.append)
    assert low.looked_up and low.fetched == [] and waits == []
    assert products[0]["amazon_refresh"]["reason"].startswith("bucket below floor 20")


def test_refill_wait_then_spend():
    class Refill(FakeKeepa):
        def token_status(self):
            return self.left

    client = Refill(left=23)
    slept: list[float] = []

    def sleep(seconds):
        slept.append(seconds)
        client.left += 10

    products = stale_products()[1:2]
    spk.refresh_amazon_prices(products, client=client, lease=FakeLease(), now=lambda: FETCHED, sleep=sleep)
    assert slept == [24.0] and client.fetched == ["B0OLD00000"]


def test_unknown_balance_refuses_and_names_the_http_status():
    client = FakeKeepa()
    client.left = None
    client.last_error = "HTTPError 402"
    products = stale_products()
    receipt = spk.refresh_amazon_prices(products, client=client, lease=FakeLease(), sleep=lambda s: None)
    assert client.fetched == [] and client.looked_up == [] and receipt["tokens_spent"] == 0.0
    assert products[1]["amazon_refresh"]["reason"] == "Keepa token balance unknown (HTTPError 402)"


def test_offers_list_is_every_eligible_offer_ranked_with_the_supplier_shape():
    data = fake_data()
    key = "00810084693650"
    data["offers"][key] = [offer("UK", "UK", 130, "GBP", 130, 500, pid=2),
                           offer("EU deep", "EU", 170, "EUR", 146.2, 300, pid=3),     # 109.65 effective
                           offer("EU cheap", "EU", 163.9, "EUR", 140.95, 1, pid=4),   # 105.71 effective
                           offer("No stock", "EU", 90, "EUR", 77.4, 0, pid=5),
                           offer("US", "US", 80, "USD", 60, 9, pid=6)]
    product = sps.build_product("0810084693650", data, FX, NOW)
    assert [o["name"] for o in product["offers"]] == ["EU cheap", "EU deep", "UK"]
    assert product["supplier"] == product["offers"][0] and product["offers_considered"] == 5
    assert set(product["offers"][1]) == set(product["supplier"])
    assert product["offers"][1]["price_gbp"] == round(170 * 0.85, 4) and product["offers"][1]["stock"] == 300
    assert product["offers"][2]["fx"] == 1.0 and product["offers"][2]["currency"] == "GBP"
    assert sps.build_product("0810010071156", data, FX, NOW)["offers"] == []


# ------------------------------------------------------------------- feed overrides replace the offer list
def db_product_with_offers():
    data = fake_data()
    key = "00810084693650"
    data["offers"][key] = [offer("WORTMANN", "EU", 163.9, "EUR", 140.95, 500, pid=1),
                           offer("CTT", "EU", 165.0, "EUR", 141.9, 46, pid=2)]
    product = sps.build_product("0810084693650", data, FX, NOW)
    assert len(product["offers"]) == 2
    return product


def test_stock_only_override_replaces_offers_with_the_overridden_block():
    product = db_product_with_offers()
    out = sps.apply_feed(product, {"row": 4, "stock": 30}, None, NOW, NOW)
    assert out["supplier"]["stock"] == 30 and out["supplier"]["name"] == "WORTMANN"
    assert out["offers"] == [out["supplier"]] and out["supplier"]["stock_source"] == "feed row 4"
    assert len(out["db_offers"]) == 2 and out["db_supplier"]["stock"] == 500
    assert "no in-stock offer (feed)" not in out["problems"]


def test_feed_stock_zero_means_no_eligible_offer():
    product = db_product_with_offers()
    out = sps.apply_feed(product, {"row": 5, "stock": 0}, None, NOW, NOW)
    assert out["offers"] == [] and out["supplier"]["stock"] == 0
    assert "no in-stock offer (feed)" in out["problems"]
    out = sps.apply_feed(product, {"row": 5, "stock": 0, "eu_cost_eur": 150.0, "fx": 0.83}, None, NOW, NOW)
    assert out["offers"] == [] and "no in-stock offer (feed)" in out["problems"]


def test_cost_only_override_keeps_db_stock_and_is_the_only_offer():
    product = db_product_with_offers()
    out = sps.apply_feed(product, {"row": 6, "eu_cost_eur": 150.0, "fx": 0.83}, None, NOW, NOW)
    assert out["supplier"]["name"] == "feed" and out["supplier"]["price"] == 150.0
    assert out["supplier"]["stock"] == 500 and out["offers"] == [out["supplier"]]
    assert out["db_supplier"]["name"] == "WORTMANN" and len(out["db_offers"]) == 2


def test_amazon_only_feed_row_leaves_offers_alone():
    product = db_product_with_offers()
    out = sps.apply_feed(product, {"row": 7, "amazon_price_inc_vat": 175.99}, None, NOW, NOW)
    assert out["offers"] == product["offers"] and "db_offers" not in out


def test_every_refreshes_fresh_prices_too_in_the_same_order():   # founder 2026-11-14: Amazon reference prices hourly
    products = stale_products()
    assert [p["ean13"] for p in sps.refresh_targets(products)] == ["0810084693650", "0810084691090"]
    assert [p["ean13"] for p in sps.refresh_targets(products, every=True)] == ["0810084693650", "0810084691090", "0810010071156"]
    lease, client = FakeLease(), FakeKeepa()
    receipt = spk.refresh_amazon_prices(products, client=client, lease=lease, now=lambda: FETCHED, sleep=lambda s: None, every=True)
    assert receipt["every"] is True and receipt["targets"] == 3 and "B0FRESH000" in client.fetched


def test_load_inputs_passes_every_and_the_hourly_cap_to_the_refresher():
    calls = []

    def refresher(products, every=False, cap=None):
        calls.append((every, cap))
        return {"targets": len(products)}

    got: dict = {}
    sps.load_inputs(["0810084693650"], None, True, gatherer=lambda keys, batch: sps.EMPTY_DATA, fx_resolver=lambda *a, **k: {},
                    refresher=refresher, refresh_receipt=got, refresh_all=True, refresh_cap=100)
    assert calls == [(True, 100)] and got == {"targets": 1}
    sps.load_inputs(["0810084693650"], None, True, gatherer=lambda keys, batch: sps.EMPTY_DATA, fx_resolver=lambda *a, **k: {},
                    refresher=lambda products: calls.append("plain") or {})
    assert calls[-1] == "plain"                                                          # the daily path calls it as before


def test_a_key_whose_every_offer_contradicted_its_identity_is_a_real_hold():
    import set_prices as sp
    data = fake_data()
    data["identity_conflicts"] = {"00810084693650": {"dropped": 2, "kept": 0, "why": "offer Q5953AC/HP contradicts the key's U7-Pro/Ubiquiti"}}
    key = sps.gtin14("0810084693650")
    data["identity_conflicts"] = {key: data["identity_conflicts"]["00810084693650"]}
    data["offers"] = {key: []}
    product = sps.build_product("0810084693650", data, FX, NOW)
    assert any(p.startswith("supplier_identity_conflict:") for p in product["problems"])
    assert not sp.transient_hold({"verdict": "hold", "reason": "; ".join(product["problems"])})                     # never a passing input failure
    data["identity_conflicts"][key]["kept"] = 1                                                                      # an offer survived: priced from it, no hold
    assert not any(p.startswith("supplier_identity_conflict") for p in sps.build_product("0810084693650", data, FX, NOW)["problems"])


# ---------------------------------------------------------------- identity guard modes (controller 2026-12-02) ----

def _guard_data():
    offers = {"K1": [{"supplier": "a", "mpn": "Q5953AC", "manufacturer": "HP"}], "K2": [{"supplier": "b", "mpn": "WDBYVG0020BBL-WESN", "manufacturer": "WD"}]}
    parts = {"K1": [("U7-Pro", "Ubiquiti")], "K2": [("WDBYVG0020BBL", "Western Digital")]}
    return {"offers": offers, "run": {}, "asins": {}, "amazon": []}, parts


def test_identity_guard_mode_defaults_to_report(monkeypatch):
    monkeypatch.delenv(sps.IDENTITY_GUARD_ENV, raising=False)
    assert sps.identity_guard_mode() == "report"
    for raw, want in (("enforce", "enforce"), (" OFF ", "off"), ("junk", "report")):
        monkeypatch.setenv(sps.IDENTITY_GUARD_ENV, raw)
        assert sps.identity_guard_mode() == want


def test_report_mode_records_the_conflict_but_changes_no_offer_and_no_verdict():
    data, parts = _guard_data()
    sps.run_identity_guard(data, parts, "report")
    assert len(data["offers"]["K1"]) == 1 and data["identity_conflicts"] == {}
    assert data["run"]["identity_guard"]["mode"] == "report" and [c["key"] for c in data["run"]["identity_guard"]["conflicts"]] == ["K1"]


def test_enforce_mode_drops_the_contradicting_offer_and_keeps_the_rebadge():
    data, parts = _guard_data()
    sps.run_identity_guard(data, parts, "enforce")
    assert data["offers"]["K1"] == [] and len(data["offers"]["K2"]) == 1                    # K2: same part with a regional suffix, still prices
    assert data["identity_conflicts"]["K1"]["kept"] == 0 and "K2" not in data["identity_conflicts"]


def test_off_mode_does_nothing():
    data, parts = _guard_data()
    sps.run_identity_guard(data, parts, "off")
    assert len(data["offers"]["K1"]) == 1 and "identity_guard" not in data["run"] and "identity_conflicts" not in data


def test_the_guard_report_reaches_the_receipt_block_in_report_and_enforce_mode(monkeypatch):
    import supplier_api_offers as apis
    for mode in ("report", "enforce"):
        apis.LAST_RUN.clear()
        data, parts = _guard_data()
        sps.run_identity_guard(data, parts, mode)
        got = apis.LAST_RUN["identity_guard"]
        assert got["mode"] == mode and got["checked"] == 2 and [c["key"] for c in got["conflicts"]] == ["K1"]
    apis.LAST_RUN.clear()
    sps.run_identity_guard(*_guard_data(), "off")
    assert "identity_guard" not in apis.LAST_RUN                                                      # off: nothing recorded
