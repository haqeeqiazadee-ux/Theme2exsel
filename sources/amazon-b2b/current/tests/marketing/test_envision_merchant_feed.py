"""Offline tests for scripts/marketing/envision_merchant_feed.py (UPI step M12). No store, no database."""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("envision_merchant_feed", ROOT / "scripts" / "marketing" / "envision_merchant_feed.py")
feed = importlib.util.module_from_spec(SPEC)
sys.modules["envision_merchant_feed"] = feed
SPEC.loader.exec_module(feed)


def product(pid=52675, sku="Archer T3U Plus", price="10.00", **kw):
    meta = kw.pop("meta", {"ff_moq": "5", "envision_gtin14": "06935364072100", "exsel_universal_id": "EXU-1"})
    base = {"id": pid, "sku": sku, "name": "TP-Link <b>Archer</b> T3U Plus", "type": "simple", "status": "publish",
            "permalink": f"https://envision-connect.com/product/p{pid}/?x=1", "regular_price": price, "stock_status": "instock",
            "stock_quantity": 50, "images": [{"src": "https://envision-connect.com/i.jpg"}], "short_description": "<p>USB\tadapter\n</p>",
            "brands": [{"name": "TP-Link"}], "meta_data": [{"key": k, "value": v} for k, v in meta.items()]}
    base.update(kw)
    return base


def resolved(key=101):
    return lambda _wid, _p: feed.Identity(key, "RESOLVED", "store_listing")


# ---------- the item-id rule (same as the Google tag, Meta pixel and Meta feed) ----------
@pytest.mark.parametrize(("pid", "sku", "want"), [
    (52675, "Archer T3U Plus", "Archer T3U Plus"),   # verbatim, case kept (the 4 stale Meta ids were case-only)
    (52910, "U7-PRO", "U7-PRO"),
    (67224, "", "67224"),                            # empty SKU -> the Woo product id
    (81723, None, "81723"),
])
def test_item_id_rule(pid, sku, want):
    assert feed.item_id(pid, sku) == want
    assert not feed.item_id(pid, sku).startswith("wc-")


def test_item_id_matches_ads_engine_rule_when_available():
    engine = Path("C:/q/envision-48h-launch/dynamic/ads_engine.py")
    if not engine.exists():
        pytest.skip("ads_engine.py is off-git; parity is checked by the live parity run")
    text = engine.read_text(encoding="utf-8")
    assert 'return sku if sku != "" else str(int(store_id))' in text and 'sku = "" if live_sku is None else str(live_sku)' in text


# ---------- eligibility and rows ----------
def test_row_is_lot_price_inc_vat_with_multipack():
    out = feed.build([product()], resolved(), prices_include_tax=False)
    row = out["rows"][0]
    assert row["id"] == "Archer T3U Plus"
    assert row["price"] == "60.00 GBP" and row["multipack"] == "5"   # 10.00 x 1.2 x 5
    assert row["gtin"] == "06935364072100" and row["brand"] == "TP-Link" and row["identifier_exists"] == "yes"
    assert row["link"] == "https://envision-connect.com/product/p52675/?utm_source=google&utm_medium=free_listing&utm_campaign=merchant_feed"
    assert "\t" not in row["description"] and "\n" not in row["description"] and "<" not in row["title"]


def test_prices_already_including_tax_are_not_taxed_again():
    row = feed.build([product(meta={"ff_moq": "1"})], resolved(), prices_include_tax=True)["rows"][0]
    assert row["price"] == "10.00 GBP" and row["multipack"] == ""


def test_active_sale_price_is_the_feed_price():
    # Codex M12-R1-01 / M12-R2-01: Woo's current `price` (an active sale) wins over `regular_price`. The two differ here, so a
    # feed that read regular_price would give 60.00, not 48.00.
    sale = product(price="10.00") | {"price": "8.00"}
    assert sale["regular_price"] == "10.00" and sale["price"] == "8.00"
    row = feed.build([sale], resolved(), prices_include_tax=False)["rows"][0]
    assert row["price"] == "48.00 GBP"   # 8 x 1.2 x MOQ 5


def test_regular_price_is_used_when_no_current_price():
    row = feed.build([product(price="10.00") | {"price": ""}], resolved(), prices_include_tax=False)["rows"][0]
    assert row["price"] == "60.00 GBP"   # 10 x 1.2 x MOQ 5


def test_out_of_stock_when_stock_below_moq():
    row = feed.build([product(stock_quantity=3)], resolved(), prices_include_tax=False)["rows"][0]
    assert row["availability"] == "out_of_stock"


@pytest.mark.parametrize(("change", "reason"), [
    ({"status": "draft"}, "not_published"),
    ({"type": "variable"}, "type_variable"),
    ({"regular_price": ""}, "no_price"),
    ({"regular_price": "0"}, "no_price"),
    ({"regular_price": "NaN"}, "no_price"),
    ({"images": []}, "no_image"),
    ({"meta": {"envision_enquiry_only": "yes"}}, "enquiry_only"),
])
def test_ineligible_products_are_excluded_with_reason(change, reason):
    out = feed.build([product(**change)], resolved(), prices_include_tax=False)
    assert out["rows"] == [] and out["excluded"] == {reason: 1}


# ---------- identity: RESOLVED only, product_key never public ----------
@pytest.mark.parametrize("status", ["AMBIGUOUS", "CONFLICT", "UNKNOWN", "INVALID"])
def test_unresolved_identity_is_refused(status):
    out = feed.build([product()], lambda _w, _p: feed.Identity(None, status, "store_listing", "x"), prices_include_tax=False)
    assert out["rows"] == [] and out["excluded"] == {f"upi_{status.lower()}_x": 1}


def test_ineligible_product_is_not_sent_to_the_resolver():
    calls = []
    feed.build([product(status="draft")], lambda w, p: calls.append(w) or feed.Identity(1, "RESOLVED", "x"), prices_include_tax=False)
    assert calls == []


def test_product_key_only_in_the_item_map(tmp_path):
    out = feed.build([product()], resolved(987654), prices_include_tax=False)
    paths = feed.write(tmp_path, out, {"stamp": "T"})
    feed_text = Path(paths["feed"]).read_text(encoding="utf-8")
    assert "987654" not in feed_text and "EXU-1" not in feed_text and "product_key" not in feed_text
    rows = list(csv.DictReader(Path(paths["item_map"]).open(encoding="utf-8")))
    assert rows == [{"item_id": "Archer T3U Plus", "woo_id": "52675", "upi": "", "product_key": "987654", "basis": "store_listing"}]
    header = feed_text.splitlines()[0].split("\t")
    assert header == feed.FEED_COLUMNS
    assert json.loads(Path(paths["receipt"]).read_text(encoding="utf-8"))["feed"] == paths["feed"]


def test_duplicate_skus_are_listed_nowhere():
    out = feed.build([product(1, "DUP"), product(2, "DUP"), product(3, "DUP"), product(4, "OK")], resolved(), prices_include_tax=False)
    assert [r["id"] for r in out["rows"]] == ["OK"] and out["excluded"] == {"duplicate_item_id": 3}


def test_resolver_order_store_listing_then_stamp_then_gtin(monkeypatch):
    calls = []

    class Fake:
        C1E_STORE_LISTING = "sig"

        @staticmethod
        def c1e_live(conn, sig):
            return conn["c1e"]

        @staticmethod
        def resolve_store_listing(conn, store, wid):
            calls.append(("listing", store, wid))
            return type("R", (), {"product_key": None, "status": "UNKNOWN", "reason": "no_resolver_row"})()

        @staticmethod
        def resolve(conn, kind, value):
            calls.append((kind, value))
            ok = conn["answers"].get(kind)
            return type("R", (), {"product_key": 7 if ok == "RESOLVED" else None, "status": ok or "UNKNOWN", "reason": ""})()

    monkeypatch.setitem(sys.modules, "upi_consumer", Fake)
    r = feed.upi_resolver({"c1e": True, "answers": {"universal_id": "UNKNOWN", "gtin": "RESOLVED"}})(52675, product())
    assert calls == [("listing", "envision-connect.com", 52675), ("universal_id", "EXU-1"), ("gtin", "06935364072100")]
    assert (r.product_key, r.status, r.basis) == (7, "RESOLVED", "gtin14_stamp")
    calls.clear()
    r = feed.upi_resolver({"c1e": False, "answers": {"universal_id": "AMBIGUOUS"}})(52675, product())
    assert calls == [("universal_id", "EXU-1")] and r.status == "AMBIGUOUS"


def test_money_rounds_half_up():
    assert feed.money(Decimal("0.005")) == "0.01 GBP"
