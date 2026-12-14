#!/usr/bin/env python3
"""Feed the Envision-connect.com tab of Product Metadata so MOQ.gs can price every store product with a known box size.

The tab began as a fixed list, so most of the store has no row and gets no MOQ. Two writes, both only with a size that exists:
  - a priced store product with no row gets a row, with the store's price including UK VAT, because MOQ.gs treats its selling price as VAT inclusive;
  - a row that matches the store and has no package size gets its size, and its MOQ Status is cleared so the next run prices it.
The size comes from the Keepa store, keepa_static, by EAN: the product's own EAN, else the FMS product with the same MPN. UK first, then the
other markets. Nothing is estimated, a product with no Keepa size is counted and left alone. No cost travels here: MOQ.gs reads supplier costs itself.

  python moq_feed.py            dry run: one receipt line and a plan JSON, nothing written
  python moq_feed.py --execute  writes the plan RAW, then reads the tab back and checks every SKU
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts" / "cloud"), str(ROOT / "integrations" / "qogita"), str(Path(__file__).resolve().parent)]
import moq_sync  # noqa: E402

TAB = moq_sync.TAB
SIZE_SOURCE = "Keepa store by EAN"
MARKET_ORDER = ("UK", "DE", "FR", "IT", "ES", "NL", "US")
UK_VAT = Decimal("1.20")
CENT = Decimal("0.01")
MAX_SIDE_CM = 300
MAX_WEIGHT_G = 100_000
PER_PAGE = 100
H_LENGTH, H_WIDTH, H_HEIGHT, H_WEIGHT = "Package: Length (cm)", "Package: Width (cm)", "Package: Height (cm)", "Package: Weight (g)"


def clean_ean(value: Any) -> str:
    digits = re.sub(r"\D", "", str(value or ""))
    return digits if 8 <= len(digits) <= 14 else ""


def size_from_keepa(length_mm: Any, width_mm: Any, height_mm: Any, weight_g: Any) -> dict[str, float] | None:
    """cm and g from Keepa's mm and g. None for a missing, zero or implausible figure."""
    try:
        values = [Decimal(str(v)) for v in (length_mm, width_mm, height_mm, weight_g)]
    except ArithmeticError:
        return None
    if any(v <= 0 for v in values):
        return None
    sides = [float((v / 10).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) for v in values[:3]]
    if max(sides) > MAX_SIDE_CM or values[3] > MAX_WEIGHT_G or min(sides) <= 0:
        return None
    return {"length": sides[0], "width": sides[1], "height": sides[2], "weight_g": float(values[3])}


def best_size(rows: Iterable[tuple[str, dict[str, float]]]) -> dict[str, float] | None:
    """The first usable size in market order: (marketplace, size) pairs for one EAN."""
    ranked = sorted(rows, key=lambda r: MARKET_ORDER.index(r[0]) if r[0] in MARKET_ORDER else len(MARKET_ORDER))
    return ranked[0][1] if ranked else None


def selling_price_inc_vat(product: dict[str, Any]) -> str:
    """The store price is ex VAT; MOQ.gs works on the price including VAT. '' when the product has none.
    Since 2026-11-11 the store price includes shipping per piece; MOQ.gs adds DHL itself, so it gets the price without shipping
    (ff_price_ex_ship) whenever the product carries one."""
    meta = {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}
    try:
        price = Decimal(str(meta.get("ff_price_ex_ship") or product.get("regular_price") or product.get("price") or "0"))
    except ArithmeticError:
        return ""
    return str((price * UK_VAT).quantize(CENT, rounding=ROUND_HALF_UP)) if price > 0 else ""


def plan(values: list[list[Any]], products: list[dict[str, Any]], ean_of_sku: dict[str, list[str]], sizes: dict[str, dict[str, float]]) -> dict[str, Any]:
    """Pure. values = the tab; ean_of_sku = SKU upper -> EANs; sizes = EAN -> size."""
    header = [str(h).strip() for h in values[0]]
    col = {h: i for i, h in enumerate(header)}
    rows_by_sku: dict[str, tuple[int, list[Any]]] = {}
    for number, row in enumerate(values[1:], start=2):
        sku = str(row[col["SKU"]]).strip().upper() if col["SKU"] < len(row) else ""
        if sku and sku not in rows_by_sku:
            rows_by_sku[sku] = (number, row)
    new_rows, fills = [], []
    no_size = no_price = 0
    for product in products:
        sku = str(product.get("sku") or "").strip()
        price = selling_price_inc_vat(product)
        if not sku:
            continue
        own = clean_ean(product.get("global_unique_id"))
        eans = ([own] if own else []) + [e for e in ean_of_sku.get(sku.upper(), []) if e != own]
        size = next((sizes[e] for e in eans if e in sizes), None)
        found = rows_by_sku.get(sku.upper())
        if found:
            number, row = found
            cell = str(row[col[H_LENGTH]]).strip() if col[H_LENGTH] < len(row) else ""
            if not cell and size:
                fills.append({"row": number, "sku": sku, **size})
            continue
        if not price:
            no_price += 1
            continue
        if not size:
            no_size += 1
            continue
        new_rows.append({"ID": product.get("id"), "Type": "simple", "SKU": sku, "GTIN, UPC, EAN, or ISBN": eans[0] if eans else "", "Name": str(product.get("name") or ""),
                         "Published": 1, "Is featured?": 0, "Visibility in catalog": "visible", "Tax status": "taxable", "In stock?": 1, "Regular price": price,
                         H_LENGTH: size["length"], H_WIDTH: size["width"], H_HEIGHT: size["height"], H_WEIGHT: size["weight_g"], "Size Source": SIZE_SOURCE})
    return {"new_rows": new_rows, "fills": fills, "counts": {"new_rows": len(new_rows), "fills": len(fills), "no_size": no_size, "no_price": no_price, "tab_rows": len(values) - 1, "products": len(products)}}


def fetch_products(session: Any, api: str) -> list[dict[str, Any]]:
    out, page = [], 1
    while True:
        resp = session.get(f"{api}/products", params={"per_page": PER_PAGE, "page": page, "status": "publish", "_fields": "id,sku,name,price,regular_price,global_unique_id,meta_data"}, timeout=120)
        resp.raise_for_status()
        rows = resp.json()
        out += rows
        if len(rows) < PER_PAGE:
            return out
        page += 1


def keepa_lookup(skus: list[str], own_eans: list[str]) -> tuple[dict[str, list[str]], dict[str, dict[str, float]]]:
    """(SKU upper -> FMS EANs, EAN -> best Keepa size). Reads the FMS and Keepa store, nothing else."""
    import fms_sellable_offers  # noqa: PLC0415
    import psycopg  # noqa: PLC0415

    ean_of_sku: dict[str, list[str]] = {}
    found: dict[str, list[tuple[str, dict[str, float]]]] = {}
    num = lambda c: f"""nullif(regexp_replace(k."{c}"::text, '[^0-9.]', '', 'g'), '')"""  # noqa: E731
    with psycopg.connect(fms_sellable_offers._dsn(), connect_timeout=20) as conn, conn.cursor() as cur:
        cur.execute("select upper(p.mpn), p.ean from public.fms_products p where upper(p.mpn) = any(%s) and p.ean is not null order by 1, 2", (skus,))
        for sku, ean in cur.fetchall():
            key = clean_ean(ean)
            if key and key not in ean_of_sku.setdefault(sku, []):
                ean_of_sku[sku].append(key)
        wanted = sorted({e for v in ean_of_sku.values() for e in v} | set(own_eans))
        cur.execute(f"""select trim(e), k.marketplace, {num('packageLength')}, {num('packageWidth')}, {num('packageHeight')}, {num('packageWeight')}
                        from public.keepa_static k, lateral unnest(string_to_array(k.ean::text, ',')) e
                        where string_to_array(k.ean::text, ',') && %s and trim(e) = any(%s)""", (wanted, wanted))
        for ean, market, length, width, height, weight in cur.fetchall():
            size = size_from_keepa(length or 0, width or 0, height or 0, weight or 0)
            if size:
                found.setdefault(str(ean), []).append((str(market), size))
    return ean_of_sku, {e: best_size(v) for e, v in found.items()}


def column_letters(index: int) -> str:
    out = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(65 + rem) + out
    return out


def write_plan(service: Any, sid: str, header: list[str], report: dict[str, Any]) -> None:
    col = {h: i for i, h in enumerate(header)}
    data = []
    for fill in report["fills"]:
        for name, value in ((H_LENGTH, fill["length"]), (H_WIDTH, fill["width"]), (H_HEIGHT, fill["height"]), (H_WEIGHT, fill["weight_g"]), ("Size Source", SIZE_SOURCE), ("MOQ Status", "")):
            data.append({"range": f"'{TAB}'!{column_letters(col[name])}{fill['row']}", "values": [[value]]})
    if data:
        service.spreadsheets().values().batchUpdate(spreadsheetId=sid, body={"valueInputOption": "RAW", "data": data}).execute()
    if report["new_rows"]:
        service.spreadsheets().values().append(
            spreadsheetId=sid, range=f"'{TAB}'!A1", valueInputOption="RAW", insertDataOption="INSERT_ROWS",
            body={"values": [[row.get(h, "") for h in header] for row in report["new_rows"]]},
        ).execute()


def read_back_missing(values: list[list[Any]], report: dict[str, Any]) -> list[str]:
    header = [str(h).strip() for h in values[0]]
    sku, length = header.index("SKU"), header.index(H_LENGTH)
    held = {str(r[sku]).strip().upper() for r in values[1:] if sku < len(r) and length < len(r) and str(r[length]).strip()}
    return [s for s in [*(r["SKU"] for r in report["new_rows"]), *(f["sku"] for f in report["fills"])] if s.upper() not in held]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--out", default=str(ROOT / "reports" / "t2x_envision" / "moq"))
    args = parser.parse_args()
    moq_sync.moq_load_env()
    import google_sheets_io as sheets  # noqa: PLC0415

    sid = re.search(r"META_ID:\s*'([^']+)'", moq_sync.MOQ_GS.read_text(encoding="utf-8")).group(1)
    service, _sid, errors = sheets.build_sheets_service("input", sid)
    if not service:
        raise SystemExit("no sheets access: " + "; ".join(str(e) for e in errors)[:200])
    values = moq_sync.moq_read_tab()
    session, api = moq_sync.woo()
    products = fetch_products(session, api)
    skus = sorted({str(p.get("sku") or "").strip().upper() for p in products} - {""})
    try:
        ean_of_sku, sizes = keepa_lookup(skus, [e for e in (clean_ean(p.get("global_unique_id")) for p in products) if e])
    except Exception as exc:  # noqa: BLE001 -- the type only: a driver error can quote the connection string
        print(json.dumps({"step": "moq_feed", "status": "lookup_failed", "error": type(exc).__name__}))
        return 1
    report = plan(values, products, ean_of_sku, sizes)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out / f"moq_feed_plan_{stamp}.json"
    path.write_text(json.dumps(report, indent=0), encoding="utf-8")
    receipt: dict[str, Any] = {"step": "moq_feed", "mode": "execute" if args.execute else "dry_run", "plan": str(path), "counts": report["counts"]}
    if args.execute and (report["new_rows"] or report["fills"]):
        write_plan(service, sid, [str(h).strip() for h in values[0]], report)
        missing = read_back_missing(moq_sync.moq_read_tab(), report)
        receipt["read_back_missing"] = missing[:20]
        print(json.dumps(receipt))
        return 1 if missing else 0
    print(json.dumps(receipt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
