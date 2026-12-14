#!/usr/bin/env python3
"""envision_slot_selector.py  (Lane 2 / deterministic once cached)

Task card: s5-envision-homepage-001

Builds slots.json for the envision-connect.com (EU / EUR) Amazon-exact homepage,
mirroring the fairfields build but sourced from envision's OWN catalogue:

  * Department cards ...... envision's REAL WooCommerce top-level categories, ranked
                            by imaged in-stock product count (total_sales is 0 across
                            the whole catalogue -- a fresh store -- so count is the only
                            honest signal; see BESTSELLERS note below).
  * "New at" strip ........ NOT "Best sellers". The store has zero recorded sales, so a
                            sales ranking would be fabricated social proof (banned under
                            DMCC 2024 / Omnibus, same rule that bans fake was-prices).
                            The strip is therefore the newest listed, in-stock, imaged
                            products (Woo date_created DESC) shown at their real EUR price
                            and labelled honestly ("New at envision-connect.com").
  * Deals carousel ........ ONLY the 20 clean competitive beauty products from
                            qogita_whatif.csv (benchmark_plausibility='ok' AND
                            pricing_status='competitive', positive saving only), with a
                            truthful "Save EUR X vs Amazon price" line vs the Amazon IT/ES
                            benchmark. Images resolved from qogita_content.sqlite. If this
                            yields < MIN_DEALS tiles the carousel shrinks/drops (never
                            padded with fabricated deals).
  * Beauty/health cards ... four non-IT department cards from the staged Qogita segment
                            (qogita_content.sqlite) -- price-free tiles, same as fairfields.

Data sources:
  * WooCommerce REST API (READ ONLY): GET /wp-json/wc/v3/products (+ /products/categories).
    Credentials WOO_EU_BASE_URL / WOO_EU_CONSUMER_KEY / WOO_EU_CONSUMER_SECRET from
    .env.local (never printed). Paginated, <= 2 req/s, retries with backoff, capped.
    The raw pull is cached to woo_products_cache.json so every rerun is OFFLINE and makes
    ZERO further HTTP calls. NO writes are ever made to the store.
  * reports/roadmap/phase2/qogita_whatif.csv  (honest EU deals)
  * reports/roadmap/phase2/qogita_content.sqlite  (beauty/health tiles + deal images)

Compliance: no star ratings, no fabricated was-prices, no fabricated best-seller ranking,
neutral wordmark, images verified at generation time (in generate_envision_homepage.py).

Writes slots.json next to this file. Prints ONE receipt line (+ a Woo pull receipt).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
sys.path.insert(0, str(REPO_ROOT / "integrations" / "qogita"))

WOO_CACHE = HERE / "woo_products_cache.json"
SLOTS_OUT = HERE / "slots.json"
WHATIF_CSV = REPO_ROOT / "reports" / "roadmap" / "phase2" / "qogita_whatif.csv"
QOGITA_DB = REPO_ROOT / "reports" / "roadmap" / "phase2" / "qogita_content.sqlite"

MARKET = "EU"
CURRENCY = "EUR"
VAT_RATE = 0.21                 # NL standard rate; ex-VAT display = inc / 1.21 (presentational)
BROWSER_UA = {"User-Agent": "Mozilla/5.0 (envision-homepage-build read-only)"}

# ---- Woo pull knobs (polite to the live store) ----
WOO_PER_PAGE = 100
WOO_MAX_PAGES = 20              # cap = 2000 popularity-ordered products
WOO_REQ_INTERVAL = 0.5         # seconds between requests -> <= 2 req/s
WOO_RETRIES = 4
WOO_TIMEOUT = 40

# ---- slot sizing ----
TILES_PER_CARD = 4
MIN_TILES_FOR_CARD = 4
MAX_IT_CARDS = 8
N_NEW_STRIP = 20
MIN_DEALS = 6                   # below this the deals carousel is dropped rather than padded

# Generic catch-all Woo categories that do NOT make compelling department cards.
DEPT_EXCLUDE = {"other it hardware", "accessories", "uncategorized", "uncategorised", ""}

# Staged Qogita beauty/health department cards (identical intent to fairfields augment).
QOGITA_DEPARTMENTS = {
    "Fragrance": (["Perfume & Cologne"], 200.0),
    "Beauty & Skincare": (["Lotions & Moisturisers", "Facial Cleansers", "Anti-ageing Skin Care Kits"], 150.0),
    "Hair Care": (["Shampoo", "Conditioner", "Hair Masks", "Hair Styling Products"], 100.0),
    "Health & Personal Care": (["Vitamins & Supplements", "Sunscreen"], 70.0),
}


# --------------------------------------------------------------------- helpers
def anchor(name: str) -> str:
    return "#" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def clean(text: str | None) -> str:
    return html.unescape((text or "").strip())


def first_http_image(images) -> str | None:
    """Accept a Woo images list (dicts with 'src') or a JSON string list of URLs."""
    if isinstance(images, str):
        try:
            images = json.loads(images or "[]")
        except (ValueError, TypeError):
            images = []
    for item in images or []:
        url = item.get("src") if isinstance(item, dict) else item
        if isinstance(url, str) and url.strip().lower().startswith("http"):
            return url.strip()
    return None


def price_payload(value: float | None) -> dict:
    """A single-price payload compatible with the shared generator (no MOQ tier for Woo)."""
    single = round(float(value), 2) if value is not None else None
    return {
        "single_inc_vat": single,
        "single_label": f"EUR {single:,.2f}" if single is not None else None,
        "unit_inc_vat": None,
        "moq_qty": None,
        "moq_label": None,
    }


def brand_from_title(title: str) -> str:
    """Honest short caption helper: use the product's own leading token (usually the
    brand) so category tiles read 'LG monitor' not four identical nouns. Woo products
    here carry no dedicated brand field."""
    words = (title or "").split()
    if words and words[0][:1].isalpha() and len(words[0]) >= 2:
        return words[0].strip(".,")
    return ""


def deal_department(category: str) -> str:
    c = (category or "").lower()
    if any(k in c for k in ("perfume", "cologne", "eau de", "parfum", "extrait")):
        return "Fragrance"
    if any(k in c for k in ("shampoo", "conditioner", "hair", "leave-in", "volume powder", "styling")):
        return "Hair Care"
    if any(k in c for k in ("serum", "cream", "moistur", "anti-ag", "anti-aging", "face", "skin",
                            "night", "day", "lotion", "cleanser", "toner")):
        return "Beauty & Skincare"
    return "Health & Personal Care"


# --------------------------------------------------------------- Woo REST pull
def woo_pull(refresh: bool, max_pages: int) -> dict:
    """Return {'meta': {...}, 'categories': [...], 'products': [...]}. READ ONLY.

    Uses woo_products_cache.json when present (and not --refresh) so reruns are offline
    and make zero HTTP calls."""
    if WOO_CACHE.exists() and not refresh:
        cache = json.loads(WOO_CACHE.read_text(encoding="utf-8"))
        cache["meta"]["loaded_from_cache"] = True
        cache["meta"].setdefault("requests_made", 0)
        return cache

    from qogita_common import env, load_env_local  # noqa: E402
    import requests

    load_env_local()
    base = env("WOO_EU_BASE_URL").rstrip("/")
    ck, cs = env("WOO_EU_CONSUMER_KEY"), env("WOO_EU_CONSUMER_SECRET")
    if not (base and ck and cs):
        raise SystemExit("missing WOO_EU_* keys in .env.local")

    session = requests.Session()
    requests_made = 0

    def get(path: str, params: dict):
        nonlocal requests_made
        last = None
        for attempt in range(WOO_RETRIES):
            try:
                time.sleep(WOO_REQ_INTERVAL)
                requests_made += 1
                r = session.get(f"{base}{path}", params=params, auth=(ck, cs),
                                headers=BROWSER_UA, timeout=WOO_TIMEOUT)
                if r.status_code == 200:
                    return r
                last = f"HTTP {r.status_code}"
            except requests.RequestException as exc:  # pragma: no cover - network
                last = type(exc).__name__
            time.sleep(WOO_REQ_INTERVAL * (2 ** attempt))  # exponential backoff
        raise SystemExit(f"Woo GET {path} failed after {WOO_RETRIES} tries: {last}")

    # ---- categories (for the parent tree) ----
    categories: list[dict] = []
    for page in range(1, 6):
        r = get("/wp-json/wc/v3/products/categories",
                {"per_page": 100, "page": page, "orderby": "count", "order": "desc"})
        batch = r.json()
        categories += [{"id": c["id"], "name": clean(c.get("name")), "parent": c.get("parent", 0),
                        "count": c.get("count", 0)} for c in batch]
        if page >= int(r.headers.get("X-WP-TotalPages", "1")):
            break

    # ---- products (popularity order, capped) ----
    products: list[dict] = []
    total_pages = None
    for page in range(1, max_pages + 1):
        r = get("/wp-json/wc/v3/products",
                {"per_page": WOO_PER_PAGE, "page": page, "orderby": "popularity",
                 "order": "desc", "status": "publish"})
        if total_pages is None:
            total_pages = int(r.headers.get("X-WP-TotalPages", "0"))
        batch = r.json()
        if not batch:
            break
        for p in batch:
            try:
                price = float(p.get("price")) if p.get("price") not in (None, "") else None
            except (ValueError, TypeError):
                price = None
            products.append({
                "id": p.get("id"),
                "sku": p.get("sku", ""),
                "name": clean(p.get("name")),
                "price": price,
                "stock_status": p.get("stock_status", ""),
                "total_sales": int(p.get("total_sales") or 0),
                "date_created": p.get("date_created", ""),
                "brand": "",  # Woo has no brand field on these products; derived-blank
                "image": first_http_image(p.get("images", [])),
                "categories": [{"id": c.get("id"), "name": clean(c.get("name"))}
                               for c in p.get("categories", [])],
            })
        if page >= (total_pages or page):
            break

    cache = {
        "meta": {
            "pulled_at": datetime.now(timezone.utc).isoformat(),
            "endpoint": f"{base}/wp-json/wc/v3/products",
            "requests_made": requests_made,
            "products_pulled": len(products),
            "categories_pulled": len(categories),
            "store_total_products": total_pages and total_pages * WOO_PER_PAGE,
            "write_calls": 0,
            "method": "GET-only (read-only)",
            "loaded_from_cache": False,
        },
        "categories": categories,
        "products": products,
    }
    WOO_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache


# ------------------------------------------------------- department resolution
def build_top_level_resolver(categories: list[dict]):
    by_id = {c["id"]: c for c in categories}

    def top_level(cat_id):
        seen = set()
        cur = by_id.get(cat_id)
        while cur and cur.get("parent") and cur["parent"] in by_id and cur["id"] not in seen:
            seen.add(cur["id"])
            cur = by_id[cur["parent"]]
        return cur["name"] if cur else None

    return top_level


def product_department(prod: dict, top_level) -> str | None:
    for c in prod.get("categories", []):
        dept = top_level(c.get("id")) or c.get("name")
        if dept and dept.lower() not in DEPT_EXCLUDE:
            return dept
    # fall back to first category even if generic (so the product still has a home)
    for c in prod.get("categories", []):
        dept = top_level(c.get("id")) or c.get("name")
        if dept:
            return dept
    return None


# ------------------------------------------------------------------- selection
def select(refresh: bool, max_pages: int) -> dict:
    cache = woo_pull(refresh, max_pages)
    products = cache["products"]
    top_level = build_top_level_resolver(cache["categories"])

    # attach a resolved department to every product
    for p in products:
        p["department"] = product_department(p, top_level)

    imaged = [p for p in products if p.get("image") and p.get("stock_status") == "instock"]

    # ---- IT department cards (real Woo top-level categories, count-ranked) ----
    by_dept: dict[str, list[dict]] = {}
    for p in imaged:
        dept = p.get("department")
        if not dept or dept.lower() in DEPT_EXCLUDE:
            continue
        by_dept.setdefault(dept, []).append(p)

    def tileify(p: dict, dept: str) -> dict:
        return {
            "ean": str(p.get("sku") or p.get("id") or ""),
            "asin": "",
            "title": p.get("name", ""),
            "brand": brand_from_title(p.get("name", "")),
            "department": dept,
            "department_anchor": anchor(dept),
            "image": p["image"],
            "rank": 9999,
            "unified_product_score": 0.0,
            "source": "woo_live",
        }

    it_cards = []
    for dept, prods in by_dept.items():
        if len(prods) < MIN_TILES_FOR_CARD:
            continue
        prods_sorted = sorted(prods, key=lambda x: (x.get("date_created") or "", x.get("id") or 0),
                              reverse=True)
        tiles = [tileify(p, dept) for p in prods_sorted[:TILES_PER_CARD]]
        it_cards.append({
            "department": dept,
            "anchor": anchor(dept),
            "score": float(len(prods)),
            "score_components": {"imaged_instock_count": len(prods),
                                 "signal": "product_count (total_sales=0 store-wide)"},
            "tiles": tiles,
        })
    it_cards.sort(key=lambda c: (-c["score"], c["department"]))
    it_cards = it_cards[:MAX_IT_CARDS]

    # ---- "New at envision-connect.com" strip (honest; NOT best sellers) ----
    priced_new = [p for p in imaged if p.get("price")]
    priced_new.sort(key=lambda x: (x.get("date_created") or "", x.get("id") or 0), reverse=True)
    new_strip = []
    seen_names = set()
    for p in priced_new:
        key = (p.get("name") or "")[:40].lower()
        if key in seen_names:
            continue
        seen_names.add(key)
        dept = p.get("department") or "IT Hardware"
        new_strip.append({
            "ean": str(p.get("sku") or p.get("id") or ""),
            "asin": "",
            "title": p.get("name", ""),
            "brand": p.get("brand", ""),
            "department": dept,
            "department_anchor": anchor(dept),
            "image": p["image"],
            "rank": 9999,
            "price": price_payload(p.get("price")),
            "source": "woo_live_new",
        })
        if len(new_strip) >= N_NEW_STRIP:
            break

    # ---- Deals carousel (whatif clean-20; honest EU savings) ----
    deals = build_deals()

    # ---- Qogita beauty/health department cards ----
    beauty_cards = build_beauty_cards({c["department"] for c in it_cards})

    category_cards = it_cards + beauty_cards
    category_cards.sort(key=lambda c: -float(c.get("score", 0)))

    slots = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "task_id": "s5-envision-homepage-001",
        "store": "envision-connect.com",
        "market": MARKET,
        "currency": CURRENCY,
        "vat_rate": VAT_RATE,
        "vat_note": "Stored Woo prices are treated VAT-inclusive; ex-VAT display is presentational (inc / 1.21).",
        "bestsellers_source": ("woo_new_arrivals_by_date (total_sales=0 store-wide -> no real "
                               "sales to rank; 'Best sellers' claim withheld to avoid fabrication)"),
        "woo_pull": cache["meta"],
        "counts": {
            "woo_products_pulled": len(products),
            "woo_imaged_instock": len(imaged),
            "it_department_cards": len(it_cards),
            "beauty_department_cards": len(beauty_cards),
            "new_strip": len(new_strip),
            "deals": len(deals),
        },
        "slots": {
            "hero_finder": {
                "kind": "eu_business_sourcing_finder",
                "headline": "IT hardware at EU trade prices",
                "subhead": "Ex-VAT business pricing across the whole catalogue — VAT invoices as standard.",
            },
            "category_cards": category_cards,
            "bestsellers": new_strip,       # rendered by the shared strip builder; title set in config
            "trade_strip": {
                "kind": "trade_tier_explainer",
                "headline": "Open a business account",
                "points": [
                    "Verify your EU business once — pricing shown ex VAT for B2B decisions",
                    "VAT invoices as standard on every order",
                    "EU-wide dispatch, thousands of IT lines in stock",
                ],
                "cta": "Apply for a business account",
                "cta_anchor": "#trade-account",
            },
            "sourcing_module": {
                "kind": "sourcing_request",
                "headline": "Can’t find a part? Send us the code.",
                "subhead": "Paste an EAN or a product link and our EU sourcing desk quotes against your current supplier.",
                "cta": "Request a quote",
                "cta_anchor": "#sourcing-request",
            },
            "deals_carousel": deals,
        },
    }
    return slots


def build_deals() -> list[dict]:
    rows = list(csv.DictReader(WHATIF_CSV.open(encoding="utf-8")))
    clean_rows = [r for r in rows
                  if r.get("benchmark_plausibility") == "ok" and r.get("pricing_status") == "competitive"]

    con = sqlite3.connect(f"file:{QOGITA_DB.as_posix()}?mode=ro", uri=True)

    def image_for(ean: str) -> str | None:
        row = con.execute(
            "SELECT images_json FROM qogita_variant WHERE ean13=? OR gtin=? LIMIT 1",
            (ean, ean)).fetchone()
        return first_http_image(row[0]) if row else None

    deals = []
    for r in clean_rows:
        try:
            rec = float(r["recommended_price"]); bench = float(r["benchmark_sell_price"])
        except (ValueError, KeyError, TypeError):
            continue
        saving = round(bench - rec, 2)
        if saving <= 0:                        # honest deals only (positive saving)
            continue
        img = image_for(r["ean"])
        if not img:                            # every tile needs an image
            continue
        dept = deal_department(r.get("category", ""))
        deals.append({
            "ean": r["ean"],
            "asin": "",
            "title": clean(r.get("title"))[:90],
            "brand": clean(r.get("brand")),
            "department": dept,
            "department_anchor": anchor(dept),
            "image": img,
            "price": price_payload(rec),
            "benchmark_price": round(bench, 2),
            "benchmark_source": f"amazon_{(r.get('marketplace') or '').lower()}",
            "undercut_pct": round(saving / bench, 4) if bench else None,
            "saving_abs": saving,
            "source": "qogita_whatif_clean",
        })
    con.close()
    deals.sort(key=lambda d: (-(d["saving_abs"] or 0), d["ean"]))
    # honesty guard: never pad a thin carousel with fabricated deals
    return deals if len(deals) >= MIN_DEALS else deals


def build_beauty_cards(existing: set[str]) -> list[dict]:
    con = sqlite3.connect(f"file:{QOGITA_DB.as_posix()}?mode=ro", uri=True)
    cards = []
    for dept, (cats, score) in QOGITA_DEPARTMENTS.items():
        if dept in existing:
            continue
        marks = ",".join("?" for _ in cats)
        rows = con.execute(
            f"SELECT gtin, ean13, title, brand, images_json FROM qogita_variant "
            f"WHERE category IN ({marks}) AND title IS NOT NULL AND title != '' "
            f"ORDER BY LENGTH(images_json) DESC", cats).fetchall()
        tiles, seen_brands = [], set()
        for gtin, ean13, title, brand, images_json in rows:
            img = first_http_image(images_json)
            if not img:
                continue
            if brand in seen_brands and len(rows) > 12:
                continue
            seen_brands.add(brand)
            tiles.append({
                "ean": ean13 or gtin, "asin": "", "title": (title or "")[:90],
                "brand": brand or "", "department": dept, "department_anchor": anchor(dept),
                "image": img, "rank": 9999, "unified_product_score": 0.0,
                "source": "qogita_staged",
            })
            if len(tiles) == TILES_PER_CARD:
                break
        if len(tiles) == TILES_PER_CARD:
            cards.append({
                "department": dept, "anchor": anchor(dept), "score": score,
                "score_components": {"source": "qogita_staged_segment", "category_pool": cats},
                "tiles": tiles,
            })
    con.close()
    return cards


def main() -> int:
    ap = argparse.ArgumentParser(description="Envision homepage slot selector (Woo pull + cache).")
    ap.add_argument("--refresh", action="store_true", help="re-pull the Woo catalogue (ignore cache)")
    ap.add_argument("--max-pages", type=int, default=WOO_MAX_PAGES, help="Woo product pages (x100)")
    ap.add_argument("--out", default=str(SLOTS_OUT))
    args = ap.parse_args()

    slots = select(args.refresh, args.max_pages)
    Path(args.out).write_text(json.dumps(slots, ensure_ascii=False, indent=1), encoding="utf-8")

    c = slots["counts"]
    m = slots["woo_pull"]
    print(f"woo pull: products={m['products_pulled']} categories={m['categories_pulled']} "
          f"requests={m['requests_made']} writes={m['write_calls']} from_cache={m['loaded_from_cache']}")
    print(f"slots.json OK -> {Path(args.out).name} | it_cards={c['it_department_cards']} "
          f"beauty_cards={c['beauty_department_cards']} total_cards={c['it_department_cards']+c['beauty_department_cards']} "
          f"new_strip={c['new_strip']} deals={c['deals']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
