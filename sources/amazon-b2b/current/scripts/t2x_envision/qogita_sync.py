"""Qogita 2-hourly snapshot for Envision pricing: the price we actually pay at a small order, the stock at that price, the
pack multiple, and the seller minimum order value (founder 2026-11-14: "build it as a complete solution just like the ITScope
API with a 2 hourly update").

Why a filtered catalogue and not the live product search: Qogita prices are tiered by the order value with the seller
(movTiers: GBP 500 / 1,500 / 5,000 / 10,000 / 15,000). The public product search and the default catalogue quote the best
tier, i.e. a large order. A catalogue download with movLimit=500 quotes each product at the price a seller gives at a GBP 500
order, from sellers whose minimum is at most GBP 500 (live check 2026-11-14: 503 of 526 products 1-5% dearer than the default
catalogue, same stock). Envision orders are small, so that is the price we pay and GBP 500 is the seller minimum to meet.

One run:
  1. scope = the EANs Envision prices or stocks: Set Prices products.json, set_prices_hourly_scope.json and the hourly-stock
     scope (C:/q/envision-hourly-stock/scope.json), plus any --ean;
  2. GET /public/buyers/products/?gtin= per EAN (public API): Qogita's brand name for the catalogue filter, and the unit;
  3. POST /public/buyers/catalog-downloads/ {stock_availability: in_stock, brand_names, movLimit: 500}; the completed event
     arrives through the existing webhook receiver (integrations/qogita); download and parse the CSV;
  4. write <Set Prices state folder>/qogita_snapshot.json atomically: per scoped EAN {price_gbp, inventory, unit, preorder,
     delivery_weeks, offers, mov_gbp: 500} with fetched_utc, plus qogita_sync_<stamp>.json as the receipt.

A failed run leaves the last snapshot in place; supplier_api_offers.fetch_qogita refuses a snapshot older than
SNAPSHOT_MAX_AGE_H, so stale Qogita data is reported, never priced from. Read-only at Qogita; no cart, no order.

  python -X utf8 scripts/t2x_envision/qogita_sync.py [--ean 8806334360962 ...] [--max-wait-min 25]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "integrations" / "qogita")]

MOV_LIMIT_GBP = 500                    # the seller minimum we buy at (lowest movTiers step seen on the live cart, 2026-11-14)
SNAPSHOT_NAME = "qogita_snapshot.json"
HOURLY_STOCK_SCOPE = Path(r"C:\q\envision-hourly-stock\scope.json")
BRAND_BATCH = 40                       # brand_names per catalogue download
PRICE_COL_HINT = "lowest price inc. shipping"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def ean13(code: Any) -> str | None:
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    if not digits or len(digits) > 14:
        return None
    digits = digits.lstrip("0") or "0"
    return digits.zfill(13) if len(digits) <= 13 else None


def scope_eans(extra: Iterable[str] = (), out_dir: Path | None = None) -> list[str]:
    """Every EAN Envision prices or stocks; a missing scope file is skipped, never an error."""
    import set_prices as sp  # noqa: PLC0415

    found: set[str] = set()
    sources = [((out_dir or sp.OUT) / "products.json", lambda d: d),
               (HERE / "set_prices_hourly_scope.json", lambda d: d.get("products", [])),
               (HOURLY_STOCK_SCOPE, lambda d: d.get("listings", []))]
    for path, pick in sources:
        try:
            rows = pick(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, AttributeError):
            continue
        found |= {e for r in rows if isinstance(r, dict) for e in [ean13(r.get("ean13"))] if e}
    found |= {e for e in (ean13(x) for x in extra) if e}
    return sorted(found)


def product_search(session: Any, base: str, headers: dict[str, str], ean: str) -> dict | None:
    """The public product search for one EAN: {brand, unit, ...} or None when Qogita does not list it."""
    resp = session.get(f"{base}/public/buyers/products/", params={"gtin": ean}, headers=headers, timeout=60)
    resp.raise_for_status()
    results = resp.json().get("results") or []
    return next((r for r in results if ean13(r.get("gtin")) == ean), None)


def to_number(value: Any) -> float | None:
    try:
        n = float(str(value).replace(",", "").strip())
    except ValueError:
        return None
    return n if n == n else None


def parse_catalogue(text: str) -> dict[str, dict]:
    """{ean13: row} from a catalogue CSV; columns are matched by name, the price column by its fixed text."""
    reader = csv.DictReader(io.StringIO(text))
    cols = reader.fieldnames or []
    price_col = next((c for c in cols if PRICE_COL_HINT in c.lower()), None)
    if price_col is None or "GTIN" not in cols:
        raise ValueError("catalogue columns changed: price or GTIN column missing")
    out: dict[str, dict] = {}
    for row in reader:
        e = ean13(row.get("GTIN"))
        price = to_number(row.get(price_col))
        if not e or price is None or price <= 0:
            continue
        rec = {"price_gbp": round(price, 4), "inventory": int(to_number(row.get("Lowest Priced Offer Inventory")) or 0),
               "unit": max(int(to_number(row.get("Unit")) or 1), 1),
               "preorder": str(row.get("Is a pre-order?") or "").strip().lower() in ("true", "yes", "1"),
               "delivery_weeks": to_number(row.get("Estimated Delivery Time (weeks)")),
               "offers": int(to_number(row.get("Number of Offers")) or 0), "brand": (row.get("Brand") or "").strip()}
        if e not in out or rec["price_gbp"] < out[e]["price_gbp"]:
            out[e] = rec
    return out


def download_filtered(headers: dict[str, str], brands: list[str], max_wait_min: int,
                      trigger: Callable | None = None, wait: Callable | None = None, fetch: Callable | None = None) -> dict[str, dict]:
    if not (trigger and wait and fetch):
        import qogita_refresh as qr  # noqa: PLC0415  (integrations/qogita: catalogue trigger, webhook wait, download)

        trigger, wait, fetch = trigger or qr.trigger_catalog, wait or qr.wait_for_event, fetch or qr.download_catalog_bytes
    rows: dict[str, dict] = {}
    for i in range(0, len(brands), BRAND_BATCH):
        rid = trigger(headers, {"stock_availability": "in_stock", "brand_names": brands[i:i + BRAND_BATCH], "movLimit": MOV_LIMIT_GBP})
        event = wait(rid, max_wait_min)
        if event.get("event_type") == "catalog_download.failed":
            raise RuntimeError("catalogue download failed at Qogita")
        url = event.get("download_url")
        if not url:
            raise RuntimeError("catalogue event has no download url")
        for e, rec in parse_catalogue(fetch(url).decode("utf-8-sig", errors="replace")).items():
            if e not in rows or rec["price_gbp"] < rows[e]["price_gbp"]:
                rows[e] = rec
    return rows


def build_snapshot(eans: list[str], listed: dict[str, dict | None], catalogue: dict[str, dict], fetched: datetime) -> dict:
    products = {}
    for e in eans:
        rec = catalogue.get(e)
        if rec:
            products[e] = rec | {"mov_gbp": MOV_LIMIT_GBP, "unit": max(rec["unit"], int((listed.get(e) or {}).get("unit") or 1))}
    return {"schema": "qogita-snapshot/v1", "fetched_utc": fetched.strftime("%Y-%m-%dT%H:%M:%SZ"), "mov_limit_gbp": MOV_LIMIT_GBP,
            "price_basis": f"catalogue movLimit={MOV_LIMIT_GBP}: the price at a GBP {MOV_LIMIT_GBP} order with the seller, ex VAT, shipping included",
            "scope": len(eans), "listed": sum(1 for v in listed.values() if v), "products": products}


def write_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def run(extra_eans: list[str], max_wait_min: int) -> dict:
    import moq_sync  # noqa: PLC0415  (loads .env.local)
    import qogita_common as q  # noqa: PLC0415
    import requests  # noqa: PLC0415
    import set_prices as sp  # noqa: PLC0415

    moq_sync.moq_load_env()
    q.load_env_local()
    started = now_utc()
    eans = scope_eans(extra_eans)
    receipt: dict[str, Any] = {"step": "qogita_sync", "utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"), "scope": len(eans)}
    headers = q.qogita_login()
    base = q.qogita_api_url().rstrip("/")
    session = requests.Session()
    listed: dict[str, dict | None] = {}
    for e in eans:
        listed[e] = product_search(session, base, headers, e)
        time.sleep(0.2)
    brands = sorted({r["brand"] for r in listed.values() if r and r.get("brand")})
    catalogue = download_filtered(headers, brands, max_wait_min) if brands else {}
    snap = build_snapshot(eans, listed, catalogue, started)
    sp.OUT.mkdir(parents=True, exist_ok=True)
    write_atomic(sp.OUT / SNAPSHOT_NAME, snap)
    receipt |= {"verdict": "PASS", "listed_on_qogita": snap["listed"], "brands": len(brands), "priced_at_mov": len(snap["products"]),
                "snapshot": str(sp.OUT / SNAPSHOT_NAME), "seconds": round((now_utc() - started).total_seconds())}
    write_atomic(sp.OUT / f"qogita_sync_{started.strftime('%Y%m%dT%H%M%SZ')}.json", receipt | {"products": snap["products"]})
    return receipt


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ean", action="append", default=[])
    ap.add_argument("--max-wait-min", type=int, default=25)
    a = ap.parse_args()
    try:
        receipt = run(a.ean, a.max_wait_min)
        code = 0
    except SystemExit as stop:
        receipt, code = {"step": "qogita_sync", "verdict": "FAIL", "error": type(stop).__name__}, 2   # Codex PR 297 R1 P2: no message text
    except Exception as exc:  # noqa: BLE001 - type only: a message can carry a URL or a token
        receipt, code = {"step": "qogita_sync", "verdict": "FAIL", "error": type(exc).__name__}, 1
    print(json.dumps(receipt))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
