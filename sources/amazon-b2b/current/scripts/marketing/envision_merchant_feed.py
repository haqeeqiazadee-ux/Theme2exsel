"""Google Merchant Center product feed for envision-connect.com (UPI migration step M12). Builds a local file only: nothing is
uploaded and nothing is published while the founder's ad hold stands.

Item id (UPI consumer contract section 6): the live WooCommerce SKU verbatim, else the WooCommerce product id, never "wc-<id>".
It is the same rule as the Google tag (envision_gtag_item_id), the Meta pixel (envision_meta_pixel_content_id) and the Meta
catalogue feed (ads_engine.item_id), so a conversion from any channel joins back to one catalogue item.

Identity: each item's product_key comes from the UPI, never from a SKU/EAN table of our own:
  1. upi.resolve_store_listing(store, Woo product id) once C1e is live;
  2. otherwise the listing's exsel_universal_id stamp through upi.resolve_product('universal_id', ...);
  3. otherwise the envision_gtin14 stamp through upi.resolve_product('gtin', ...).
Only RESOLVED items enter the feed (AMBIGUOUS, CONFLICT and UNKNOWN are listed in the receipt with their reason). product_key and
the Universal ID go only into the local item map, never into the feed.

Run through via_uk.py (the store refuses this PC's own IP):
    python C:/q/envision-hourly-stock/via_uk.py scripts/marketing/envision_merchant_feed.py [--out DIR] [--no-upi]
Prints one receipt line.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[2]
STORE = "envision-connect.com"
SITE = "https://envision-connect.com"
VAT_RATE = Decimal("0.20")
DEFAULT_OUT = Path("C:/q/envision-merchant-feed/out")
FEED_COLUMNS = ["id", "title", "description", "link", "image_link", "availability", "price", "multipack", "condition", "brand",
                "gtin", "identifier_exists", "shipping"]
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
TAGS = re.compile(r"<[^>]+>")


def item_id(store_id: Any, live_sku: Any) -> str:
    """The public item id: the live Woo SKU verbatim, else the Woo product id (contract section 6)."""
    sku = "" if live_sku is None else str(live_sku)
    return sku if sku != "" else str(int(store_id))


def plain(text: Any, limit: int) -> str:
    """HTML to one line of plain text: tags and control characters removed, whitespace collapsed, cut at limit."""
    t = TAGS.sub(" ", html.unescape(str(text or "")))
    t = CONTROL.sub(" ", t)
    return " ".join(t.split())[:limit]


def money(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)} GBP"


def meta_of(product: dict) -> dict[str, Any]:
    return {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}


@dataclass(frozen=True)
class Identity:
    product_key: int | None
    status: str
    basis: str
    reason: str = ""


Resolver = Callable[[int, dict], Identity]


def current_price(product: dict) -> Decimal | None:
    """The price the shop charges now: WooCommerce's current price (an active sale included), else the regular price."""
    raw = str(product.get("price") or product.get("regular_price") or "")
    try:
        value = Decimal(raw)
    except ArithmeticError:
        return None
    return value if value.is_finite() and value > 0 else None


def eligibility(product: dict) -> str:
    """'' when the product may be listed, else why not. Only a priced, published, purchasable simple product with an image."""
    meta = meta_of(product)
    if product.get("status") != "publish":
        return "not_published"
    if product.get("type") != "simple":
        return f"type_{product.get('type') or 'unknown'}"
    if str(meta.get("envision_enquiry_only") or "") == "yes":
        return "enquiry_only"
    if current_price(product) is None:
        return "no_price"
    if not (product.get("images") or [{}])[0].get("src"):
        return "no_image"
    return ""


def moq_of(product: dict) -> int:
    try:
        moq = int(str(meta_of(product).get("ff_moq") or "1").strip())
    except ValueError:
        moq = 1
    return max(1, moq)


def gtin_of(product: dict) -> str:
    g = re.sub(r"\D", "", str(meta_of(product).get("envision_gtin14") or ""))
    return g if len(g) in (8, 12, 13, 14) else ""


def feed_row(product: dict, prices_include_tax: bool) -> dict[str, str]:
    """One Merchant row. A lot of MOQ units is one multipack: price is the whole lot including VAT, as the shop sells it."""
    unit = current_price(product)
    unit_inc = unit if prices_include_tax else unit * (1 + VAT_RATE)
    moq = moq_of(product)
    stock = product.get("stock_quantity")
    in_stock = product.get("stock_status") == "instock" and (stock is None or int(stock) >= moq)
    brands = product.get("brands") or []
    brand = plain(brands[0].get("name"), 70) if brands and isinstance(brands[0], dict) else ""
    gtin = gtin_of(product)
    link = (product.get("permalink") or "").split("?")[0]
    return {
        "id": item_id(product["id"], product.get("sku")),
        "title": plain(product.get("name"), 150),
        "description": plain(product.get("short_description") or product.get("description") or product.get("name"), 5000),
        "link": f"{link}?utm_source=google&utm_medium=free_listing&utm_campaign=merchant_feed" if link else "",
        "image_link": (product.get("images") or [{}])[0].get("src", ""),
        "availability": "in_stock" if in_stock else "out_of_stock",
        "price": money(unit_inc * moq),
        "multipack": str(moq) if moq > 1 else "",
        "condition": "new",
        "brand": brand,
        "gtin": gtin,
        "identifier_exists": "yes" if (gtin or brand) else "no",
        "shipping": "GB:::0.00 GBP",
    }


def build(products: Iterable[dict], resolve: Resolver, prices_include_tax: bool) -> dict[str, Any]:
    """Feed rows, the internal item map and every exclusion with its reason. Pure apart from the resolver."""
    kept: list[tuple[dict[str, str], dict[str, Any]]] = []
    excluded: dict[str, int] = {}
    for product in products:
        why = eligibility(product)
        ident = None
        if not why:
            ident = resolve(int(product["id"]), product)
            if ident.status != "RESOLVED" or ident.product_key is None:
                why = f"upi_{ident.status.lower()}" + (f"_{ident.reason}" if ident.reason else "")
        if why:
            excluded[why] = excluded.get(why, 0) + 1
            continue
        row = feed_row(product, prices_include_tax)
        kept.append((row, {"item_id": row["id"], "woo_id": int(product["id"]), "product_key": ident.product_key,
                           "basis": ident.basis}))
    counts: dict[str, int] = {}
    for row, _ in kept:
        counts[row["id"]] = counts.get(row["id"], 0) + 1
    dupes = sum(n for n in counts.values() if n > 1)   # listings sharing one SKU would collide in Merchant Center: list none
    if dupes:
        excluded["duplicate_item_id"] = dupes
    kept = [(r, m) for r, m in kept if counts[r["id"]] == 1]
    return {"rows": [r for r, _ in kept], "item_map": [m for _, m in kept], "excluded": dict(sorted(excluded.items()))}


# ---------- live adapters ----------
def upi_resolver(conn: Any) -> Resolver:
    """Store listing first (C1e), then the universal-id stamp, then the GTIN-14 stamp. RESOLVED only is accepted downstream."""
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import upi_consumer as upi  # noqa: PLC0415

    store_live = upi.c1e_live(conn, upi.C1E_STORE_LISTING)

    def resolve(woo_id: int, product: dict) -> Identity:
        if store_live:
            r = upi.resolve_store_listing(conn, STORE, woo_id)
            if r.status in ("RESOLVED", "AMBIGUOUS", "CONFLICT"):
                return Identity(r.product_key, r.status, "store_listing", r.reason)
        meta = meta_of(product)
        uid = str(meta.get("exsel_universal_id") or "").strip()
        if uid:
            r = upi.resolve(conn, "universal_id", uid)
            if r.status != "UNKNOWN":
                return Identity(r.product_key, r.status, "universal_id_stamp", r.reason)
        gtin = re.sub(r"\D", "", str(meta.get("envision_gtin14") or ""))
        if gtin:
            r = upi.resolve(conn, "gtin", gtin)
            return Identity(r.product_key, r.status, "gtin14_stamp", r.reason)
        return Identity(None, "UNKNOWN", "none", "no_stamp")

    return resolve


def no_upi(_woo_id: int, _product: dict) -> Identity:
    return Identity(None, "UNKNOWN", "none", "upi_not_asked")


def fetch_products() -> tuple[list[dict], bool]:
    sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision"))
    import moq_sync  # noqa: PLC0415

    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    tax = s.get(f"{api}/settings/tax/woocommerce_prices_include_tax", timeout=60)
    tax.raise_for_status()
    prices_include_tax = str(tax.json().get("value")) == "yes"
    fields = ("id,sku,name,type,status,permalink,price,regular_price,stock_status,stock_quantity,images,short_description,description,"
              "brands,meta_data")
    out: list[dict] = []
    page = 1
    while True:
        r = s.get(f"{api}/products", params={"per_page": 100, "page": page, "status": "publish", "_fields": fields}, timeout=180)
        r.raise_for_status()
        batch = r.json()
        out.extend(batch)
        if len(batch) < 100:
            return out, prices_include_tax
        page += 1


def write(out_dir: Path, result: dict, receipt: dict) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = receipt["stamp"]
    feed = out_dir / f"merchant_feed_{stamp}.tsv"
    with feed.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FEED_COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(result["rows"])
    imap = out_dir / f"item_map_{stamp}.csv"   # internal only: holds product_key
    with imap.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["item_id", "woo_id", "upi", "product_key", "basis"], lineterminator="\n")
        w.writeheader()
        w.writerows(result["item_map"])
    rec = out_dir / f"receipt_{stamp}.json"
    rec.write_text(json.dumps(receipt | {"feed": str(feed), "item_map": str(imap)}, indent=1), encoding="utf-8")
    return {"feed": str(feed), "item_map": str(imap), "receipt": str(rec)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--no-upi", action="store_true", help="skip identity resolution (every item excluded as upi_unknown)")
    args = ap.parse_args(argv)
    products, prices_include_tax = fetch_products()
    if args.no_upi:
        result = build(products, no_upi, prices_include_tax)
        upi_error = ""
    else:
        sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
        import upi_consumer as upi  # noqa: PLC0415

        conn = upi.crm_connect()
        try:
            result = build(products, upi_resolver(conn), prices_include_tax)
            import upi_listing  # noqa: PLC0415

            upi_error = upi_listing.add_upis(conn, result["item_map"])
        finally:
            conn.close()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    receipt = {"upi_error": upi_error, "stamp": stamp, "store": STORE, "products_read": len(products), "feed_rows": len(result["rows"]),
               "excluded": result["excluded"], "prices_include_tax": prices_include_tax, "uploaded": False,
               "rule": "item id = live Woo SKU verbatim, else Woo product id (UPI contract section 6)"}
    paths = write(args.out, result, receipt)
    print(json.dumps({k: receipt[k] for k in ("products_read", "feed_rows", "excluded")} | {"receipt": paths["receipt"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
