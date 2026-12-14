"""qogita_sync.py: the 2-hourly Qogita snapshot (catalogue movLimit=500 price, inventory, pack multiple, seller minimum)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import qogita_sync as qs  # noqa: E402

HEADER = ("GTIN,Name,Category,Brand,£ Lowest Price inc. shipping,Unit,Lowest Priced Offer Inventory,Is a pre-order?,"
          "Estimated Delivery Time (weeks),Number of Offers,Total Inventory of All Offers,Product Link,Image URL\n")


def csv_rows(*rows: str) -> str:
    return HEADER + "".join(r + "\n" for r in rows)


def test_parse_catalogue_reads_price_stock_pack_and_preorder():
    text = csv_rows("8806334360962,Gel,Cleansing,Holika Holika,1.49,5,455255,False,,4,508189,u,i",
                    "810084693650,U7,AP,Ubiquiti,162.49,1,15,True,2,1,15,u,i",
                    "123,Bad,X,Y,,1,5,False,,1,5,u,i")
    got = qs.parse_catalogue(text)
    assert set(got) == {"8806334360962", "0810084693650"}                 # leading zero restored; a priceless row dropped
    assert got["8806334360962"] == {"price_gbp": 1.49, "inventory": 455255, "unit": 5, "preorder": False, "delivery_weeks": None,
                                    "offers": 4, "brand": "Holika Holika"}
    assert got["0810084693650"]["preorder"] is True and got["0810084693650"]["delivery_weeks"] == 2


def test_parse_catalogue_refuses_changed_columns():
    with pytest.raises(ValueError):
        qs.parse_catalogue("GTIN,Name,Price\n1,a,2\n")


def test_download_filters_by_brand_and_mov_limit():
    sent = []
    fake = csv_rows("8806334360962,Gel,Cleansing,Holika Holika,1.49,5,9,False,,4,9,u,i").encode()
    got = qs.download_filtered({}, ["Holika Holika"], 5, trigger=lambda h, f: sent.append(f) or "rid",
                               wait=lambda rid, m: {"download_url": "https://x"}, fetch=lambda url: fake)
    assert sent == [{"stock_availability": "in_stock", "brand_names": ["Holika Holika"], "movLimit": 500}]
    assert got["8806334360962"]["price_gbp"] == 1.49
    with pytest.raises(RuntimeError):
        qs.download_filtered({}, ["B"], 5, trigger=lambda h, f: "rid", wait=lambda rid, m: {"event_type": "catalog_download.failed"},
                             fetch=lambda url: b"")


def test_snapshot_keeps_only_scope_and_the_larger_pack():
    cat = {"8806334360962": {"price_gbp": 1.49, "inventory": 9, "unit": 1, "preorder": False, "delivery_weeks": None, "offers": 4, "brand": "H"},
           "1111111111116": {"price_gbp": 2.0, "inventory": 1, "unit": 1, "preorder": False, "delivery_weeks": None, "offers": 1, "brand": "H"}}
    snap = qs.build_snapshot(["8806334360962", "0810084693650"], {"8806334360962": {"unit": 5}, "0810084693650": None}, cat,
                             datetime(2026, 11, 14, 17, 5, tzinfo=timezone.utc))
    assert set(snap["products"]) == {"8806334360962"} and snap["fetched_utc"] == "2026-11-14T17:05:00Z"
    assert snap["products"]["8806334360962"]["unit"] == 5 and snap["products"]["8806334360962"]["mov_gbp"] == 500
    assert snap["listed"] == 1 and snap["scope"] == 2


def test_scope_unions_the_three_lists(tmp_path, monkeypatch):
    (tmp_path / "products.json").write_text(json.dumps([{"ean13": "0730143314190"}, {"ean13": "bad"}]), encoding="utf-8")
    stock = tmp_path / "scope.json"
    stock.write_text(json.dumps({"listings": [{"ean13": "8806334360962"}]}), encoding="utf-8")
    monkeypatch.setattr(qs, "HOURLY_STOCK_SCOPE", stock)
    eans = qs.scope_eans(["810084693650"], out_dir=tmp_path)
    assert {"0730143314190", "8806334360962", "0810084693650"} <= set(eans) and "bad" not in eans
    monkeypatch.setattr(qs, "HOURLY_STOCK_SCOPE", tmp_path / "missing.json")
    assert "8806334360962" not in qs.scope_eans([], out_dir=tmp_path)     # a missing scope file is skipped, not an error


def test_write_atomic(tmp_path):
    target = tmp_path / "qogita_snapshot.json"
    qs.write_atomic(target, {"a": 1})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 1} and not target.with_suffix(".json.tmp").exists()
