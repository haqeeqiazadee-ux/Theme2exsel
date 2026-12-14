"""One-off (founder 2026-11-10): every envision-connect.com product against the latest FMS daily run.

  "update all prices and stock for the products that have it in FMS, for the ones without any cost or stock in the FMS
   hide those products from the website."  Hide = status private (founder's choice), marked envision_fms_hidden.

This script does the two parts that need no Amazon price: HIDE and STOCK. Prices are a separate step.
The 16 Set Prices products (their own spreadsheet) are never touched.

  python hide_stock.py --self-test
  python hide_stock.py plan                      read-only: fresh store + FMS read, plan.json, one receipt line
  python hide_stock.py apply --stamp <backup>    canary 10 + 10, then the rest; rollback.json is written first
Reuses the repo's own code: moq_sync (store client, SKU normalising), set_prices (offer ranking under the cost rule),
set_prices_sources (FMS connection, barcode parsing), live_ops (backup check, cache purge).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

T2X = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(T2X))
import moq_sync  # noqa: E402
import set_prices as sp  # noqa: E402
import set_prices_sources as sps  # noqa: E402
from private_factors import load_factors, PrivateFactorsError  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
MARKER = "envision_fms_hidden"
FIELDS = "id,sku,name,type,status,regular_price,stock_quantity,manage_stock,global_unique_id,brands,meta_data"
KEEP_META = {MARKER, "_global_unique_id", "ean", "_ean", "ff_moq", "envision_enquiry_only"}
ASIN_RE = re.compile(r"B0[0-9A-Z]{8}")
MIN_MPN_LEN = 5              # a shorter part number only counts when the brand agrees too
MAX_FMS_AGE_HOURS = 48
MIN_FMS_ROWS = 200_000       # the daily run holds ~497k rows; far fewer means a broken or partial run
MAX_PLAN_AGE_HOURS = 6
CANARY = 10
BATCH = 50
ALLOWED = {"id", "status", "manage_stock", "stock_quantity", "meta_data"}

norm = moq_sync.norm_sku


# ------------------------------------------------------------------ pure ----

def offer_location(raw: Any) -> str:
    """EU / UK as FMS writes it; an address ending in an ISO-2 country ("HAMBURG, 22525, DE") by that country; else ''."""
    text = str(raw or "").strip().upper()
    if text in ("EU", "UK"):
        return text
    tail = text.rsplit(",", 1)[-1].strip() if "," in text else ""
    if tail in sp.UK_CC:
        return "UK"
    return "EU" if tail in sp.EU_CC and len(tail) == 2 else ""


def usable_offers(suppliers: Any) -> list[dict[str, Any]]:
    """Offers with a cost and stock, as Set Prices supplier blocks (FMS's own GBP price; the location normalised)."""
    out = []
    for o in suppliers or []:
        price, stock = sps.to_float(o.get("price")), sps.to_float(o.get("stock"))
        gbp = sps.to_float(o.get("price_gbp")) or (price if str(o.get("currency") or "").upper() == "GBP" else None)
        if price and price > 0 and stock and stock > 0:
            out.append({"name": o.get("supplier"), "country": offer_location(o.get("location")), "location_raw": o.get("location"),
                        "price_gbp": gbp, "stock": stock, "currency": o.get("currency"), "price": price})
    return out


def best_stock(offers: list[dict[str, Any]]) -> int | None:
    """Stock of the offer Set Prices would buy from: cheapest landed cost under the cost rule (set_prices.candidate_offers)."""
    for o in sp.candidate_offers({"offers": offers}):
        if not sp.offer_problem(o):
            return int(o["stock"])
    return None


def store_gtin(product: dict[str, Any]) -> str | None:
    raw = product.get("global_unique_id") or next((m.get("value") for m in product.get("meta_data", []) if m.get("key") in ("_global_unique_id", "ean", "_ean")), "")
    return sps.gtin14(raw)


def same_brand(x: str, y: str) -> bool:
    """Equal normalised names, or one extends the other from the start and the shorter has 4+ characters
    ("westerndigital" / "westerndigitalcorp"). "hp" never matches "hpe" or "philips" (Codex R1 P1)."""
    short, long_ = sorted((x, y), key=len)
    return x == y or (len(short) >= 4 and long_.startswith(short))


def brand_agrees(store_brands: list[str], fms_brands: list[str]) -> bool | None:
    """True / False when both sides name a brand; None when either is silent."""
    a, b = {norm(x) for x in store_brands if norm(x)}, {norm(x) for x in fms_brands if norm(x)}
    if not a or not b:
        return None
    return any(same_brand(x, y) for x in a for y in b)


def build_index(rows: list[dict[str, Any]]) -> dict[str, dict[str, list[dict[str, Any]]]]:
    index: dict[str, dict[str, list[dict[str, Any]]]] = {"ean": {}, "asin": {}, "mpn": {}}
    for r in rows:
        for key in sps.code_tokens(r.get("ean")):
            index["ean"].setdefault(key, []).append(r)
        if r.get("asin"):
            index["asin"].setdefault(str(r["asin"]).upper(), []).append(r)
        if norm(r.get("mpn")):
            index["mpn"].setdefault(norm(r["mpn"]), []).append(r)
    return index


def match(product: dict[str, Any], index: dict[str, dict[str, list[dict[str, Any]]]]) -> dict[str, Any]:
    """The FMS rows for one store product and whether the identity is safe to write on.
    Barcode, then a digits-only SKU as a barcode, then an ASIN SKU, then the SKU as the manufacturer part number."""
    sku = str(product.get("sku") or "").strip()
    gtin = store_gtin(product)
    if gtin and gtin in index["ean"]:
        return {"how": "gtin", "rows": index["ean"][gtin], "confident": True}
    if sku.isdigit() and sps.gtin14(sku) and sps.gtin14(sku) in index["ean"]:
        return {"how": "sku_as_ean", "rows": index["ean"][sps.gtin14(sku)], "confident": True}
    if ASIN_RE.fullmatch(sku.upper()) and sku.upper() in index["asin"]:
        return {"how": "sku_as_asin", "rows": index["asin"][sku.upper()], "confident": True}
    rows = index["mpn"].get(norm(sku), []) if norm(sku) else []
    if not rows:
        return {"how": None, "rows": [], "confident": False}
    store_brands = [b for b in product.get("brands") or [] if b]
    agrees = brand_agrees(store_brands, [r.get("brand") or "" for r in rows])
    if agrees:                                                    # several FMS products share the part number: keep the brand's own
        own = [r for r in rows if brand_agrees(store_brands, [r.get("brand") or ""])]
        rows = own or rows
    eans = {k for r in rows for k in sps.code_tokens(r.get("ean"))}
    why = []
    if len(norm(sku)) < MIN_MPN_LEN and agrees is not True:
        why.append("short part number without a brand match")
    if len({r.get("product_id") for r in rows}) > 1 and len(eans) > 1:   # even within one brand: distinct barcodes = distinct products
        why.append("several FMS products with different barcodes share the part number")
    return {"how": "sku_as_mpn", "rows": rows, "confident": not why, "why": "; ".join(why)}


def classify(product: dict[str, Any], found: dict[str, Any], set_prices_skus: set[str]) -> dict[str, Any]:
    """hide | stock | unhide | review | set_prices | private | none, with the stock to write."""
    status, marker = product.get("status"), any(m.get("key") == MARKER and m.get("value") for m in product.get("meta_data", []))
    base = {"id": int(product["id"]), "sku": product.get("sku"), "status": status, "how": found["how"]}
    if norm(product.get("sku")) in set_prices_skus:
        return base | {"cls": "set_prices"}
    if status not in ("publish", "private"):
        return base | {"cls": "none"}
    if status == "private" and not marker:
        return base | {"cls": "private"}
    offers = [o for r in found["rows"] for o in usable_offers(r.get("suppliers"))]
    if not offers:
        return base | {"cls": "hide" if status == "publish" else "none"}
    if not found["confident"]:
        return base | {"cls": "review", "why": found.get("why", "")}
    stock = best_stock(offers)
    if stock is None:
        return base | {"cls": "review", "why": "no offer with a known EU/UK location"}
    return base | {"cls": "unhide" if status == "private" else "stock", "stock": stock,
                   "stock_now": product.get("stock_quantity"), "managed_now": bool(product.get("manage_stock"))}


def updates_for(rows: list[dict[str, Any]], today: str) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        if r["cls"] == "hide":
            out.append({"id": r["id"], "status": "private", "meta_data": [{"key": MARKER, "value": today}]})
        elif r["cls"] == "unhide":
            out.append({"id": r["id"], "status": "publish", "manage_stock": True, "stock_quantity": r["stock"], "meta_data": [{"key": MARKER, "value": ""}]})
        elif r["cls"] == "stock" and not (r["managed_now"] and r["stock_now"] == r["stock"]):
            out.append({"id": r["id"], "manage_stock": True, "stock_quantity": r["stock"]})
    return out


def assert_allowed(payload: dict[str, Any]) -> None:
    """Only status (private/publish), stock tracking, stock quantity and the hide marker ever leave this script."""
    if set(payload) != {"update"}:
        raise SystemExit("refused: only batch updates are sent")
    for item in payload["update"]:
        if set(item) - ALLOWED or "id" not in item:
            raise SystemExit(f"refused: a batch item holds {sorted(set(item) - ALLOWED)}")
        if "status" in item and item["status"] not in ("private", "publish"):
            raise SystemExit("refused: status must be private or publish")
        meta = item.get("meta_data", [])
        if any(set(m) != {"key", "value"} or m["key"] != MARKER for m in meta):
            raise SystemExit("refused: only the hide marker may be written as meta")
        if "stock_quantity" in item and not (isinstance(item["stock_quantity"], int) and item["stock_quantity"] >= 0 and item.get("manage_stock") is True):
            raise SystemExit("refused: stock must be a whole number with tracking on")


def read_back_failures(chunk: list[dict[str, Any]], products: list[dict[str, Any]]) -> list[int]:
    got = {int(p["id"]): p for p in products}
    bad = []
    for u in chunk:
        p = got.get(u["id"])
        ok = p is not None
        if ok and "status" in u:
            ok = p.get("status") == u["status"]
        if ok and "stock_quantity" in u:
            ok = bool(p.get("manage_stock")) and p.get("stock_quantity") == u["stock_quantity"]
        if ok and u.get("meta_data"):
            have = next((m.get("value") for m in p.get("meta_data", []) if m.get("key") == MARKER), "")
            ok = str(have or "") == str(u["meta_data"][0]["value"])
        if not ok:
            bad.append(u["id"])
    return bad


def fms_problems(meta: dict[str, Any], now: datetime) -> list[str]:
    out = []
    built = meta.get("built")
    if not built or (now - built).total_seconds() > MAX_FMS_AGE_HOURS * 3600:
        out.append(f"FMS daily run is older than {MAX_FMS_AGE_HOURS} h")
    if (meta.get("n") or 0) < MIN_FMS_ROWS:
        out.append(f"FMS daily run holds only {meta.get('n')} rows")
    return out


def plan_hash(rows: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()


# --------------------------------------------------------------- outside ----

def fetch_store(session: Any, api: str) -> list[dict[str, Any]]:
    rows, page = [], 1
    while True:
        r = session.get(f"{api}/products", params={"per_page": 100, "page": page, "status": "any", "_fields": FIELDS}, timeout=180)
        r.raise_for_status()
        chunk = r.json()
        for p in chunk:
            p["meta_data"] = [m for m in p.get("meta_data", []) if m.get("key") in KEEP_META]
            p["brands"] = [b.get("name") for b in p.get("brands") or []]
        rows += chunk
        if len(chunk) < 100:
            return rows
        page += 1


def fetch_fms(store: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    """Only the FMS rows a store product could match (part number, barcode, ASIN), plus the run's size and time."""
    mpns = sorted({norm(p.get("sku")) for p in store if norm(p.get("sku"))})
    eans = sorted({k for p in store for k in (store_gtin(p), sps.gtin14(p.get("sku")) if str(p.get("sku") or "").isdigit() else None) if k})
    asins = sorted({str(p.get("sku")).upper() for p in store if ASIN_RE.fullmatch(str(p.get("sku") or "").upper())})
    problems: list[str] = []
    cols = "product_id, ean, mpn, asin, brand, suppliers"
    rows: dict[Any, dict[str, Any]] = {}
    with sps.connect("FMS_DATABASE_URL", problems) as conn:
        if conn is None:
            return [], {}, problems
        meta = sps._rows(conn, "select count(*) n, max(built_at) built, count(distinct run_id) runs, max(run_id) run_id from public.fms_daily_products")[0]
        for r in sps._rows(conn, f"select {cols} from public.fms_daily_products where regexp_replace(lower(mpn), '[^a-z0-9]', '', 'g') = any(%s)", (mpns,)):
            rows[r["product_id"]] = r
        for i in range(0, len(eans), 300):
            for r in sps._rows(conn, f"select {cols} from public.fms_daily_products where ean ~ %s", (sps._ean_regex(eans[i:i + 300]),)):
                rows[r["product_id"]] = r
        if asins:
            for r in sps._rows(conn, f"select {cols} from public.fms_daily_products where upper(asin) = any(%s)", (asins,)):
                rows[r["product_id"]] = r
    return list(rows.values()), meta, problems


def set_prices_skus() -> set[str]:
    """The Set Prices products (the founder's spreadsheet). Unreadable = stop: they must never be treated as catalogue."""
    listed = json.loads(sp.PRODUCTS_JSON.read_text(encoding="utf-8"))
    skus = {norm(p["sku"]) for p in listed if p.get("sku")}
    if len(skus) < 16:
        raise SystemExit(f"refused: Set Prices product list has {len(skus)} SKUs (expected at least 16)")
    return skus


def run_plan() -> int:
    load_factors()
    moq_sync.moq_load_env()
    now = datetime.now(timezone.utc)
    protected = set_prices_skus()
    session, api = moq_sync.woo()
    store = fetch_store(session, api)
    fms, meta, problems = fetch_fms(store)
    problems += fms_problems(meta, now) if meta else ["FMS unreadable"]
    index = build_index(fms)
    rows = [classify(p, match(p, index), protected) for p in store]
    counts = Counter(r["cls"] for r in rows)
    updates = updates_for(rows, now.strftime("%Y-%m-%d"))
    prev = {p["id"]: {"status": p.get("status"), "manage_stock": p.get("manage_stock"), "stock_quantity": p.get("stock_quantity")} for p in store}
    plan = {"generated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "fms": {k: str(v) for k, v in meta.items()}, "problems": problems,
            "store_products": len(store), "counts": dict(counts), "rows": rows, "updates": updates, "hash": plan_hash(updates),
            "previous": {str(u["id"]): prev[u["id"]] for u in updates}}
    (OUT / "plan.json").write_text(json.dumps(plan, default=str), encoding="utf-8")
    print(json.dumps({"step": "hide_stock", "mode": "plan", "store": len(store), "fms_rows_matched": len(fms), "fms": plan["fms"], "counts": dict(counts),
                      "updates": {"hide": sum("status" in u and u["status"] == "private" for u in updates),
                                  "unhide": sum(u.get("status") == "publish" for u in updates),
                                  "stock": sum("status" not in u for u in updates)},
                      "stock_already_right": counts["stock"] - sum("status" not in u for u in updates), "problems": problems, "hash": plan["hash"][:12]}))
    return 1 if problems else 0


def write_batch(session: Any, api: str, chunk: list[dict[str, Any]]) -> list[int]:
    payload = {"update": chunk}
    assert_allowed(payload)
    try:
        session.post(f"{api}/products/batch", json=payload, timeout=420).raise_for_status()
    except Exception as exc:  # noqa: BLE001 - a timeout may still have written: the read-back below decides
        print(f"batch post {type(exc).__name__}; reading back", file=sys.stderr)
        time.sleep(20)
    back = session.get(f"{api}/products", params={"include": ",".join(str(u["id"]) for u in chunk), "per_page": 100, "status": "any",
                                                  "_fields": "id,status,manage_stock,stock_quantity,meta_data"}, timeout=180)
    back.raise_for_status()
    return read_back_failures(chunk, back.json())


def run_apply(stamp: str, only: str | None) -> int:
    load_factors()
    moq_sync.moq_load_env()
    now = datetime.now(timezone.utc)
    plan = json.loads((OUT / "plan.json").read_text(encoding="utf-8"))
    age_h = (now - datetime.strptime(plan["generated_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() / 3600
    refused = list(plan["problems"])
    if age_h > MAX_PLAN_AGE_HOURS:
        refused.append("plan is older than 6 h")
    if plan_hash(plan["updates"]) != plan["hash"]:
        refused.append("plan updates were edited")
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, stamp):
            refused.append("no verified backup under --stamp")
        if refused:
            print(json.dumps({"step": "hide_stock", "mode": "apply", "refused": refused}))
            return 2
        updates = plan["updates"]
        hides = [u for u in updates if u.get("status") == "private"]
        rest = [u for u in updates if u.get("status") != "private"]
        todo = hides if only == "hide" else rest if only == "stock" else hides + rest
        (OUT / f"rollback_{stamp}.json").write_text(json.dumps({"stamp": stamp, "previous": plan["previous"]}), encoding="utf-8")
        session, api = moq_sync.woo()
        receipt = {"step": "hide_stock", "mode": "apply", "only": only, "backup": stamp, "plan_hash": plan["hash"][:12], "planned": len(todo), "written": 0,
                   "failed": [], "started_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
        path = OUT / f"apply_receipt_{only or 'all'}_{now.strftime('%Y%m%dT%H%M%SZ')}.json"
        canary = (hides[:CANARY] if only != "stock" else []) + (rest[:CANARY] if only != "hide" else [])
        bad = write_batch(session, api, canary) if canary else []
        receipt |= {"canary": len(canary), "canary_failed": bad}
        path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
        if bad:
            print(json.dumps(receipt))
            return 1
        done = {u["id"] for u in canary}
        remaining = [u for u in todo if u["id"] not in done]
        receipt["written"] = len(canary)
        started = time.time()
        for i in range(0, len(remaining), BATCH):
            chunk = remaining[i:i + BATCH]
            failed = write_batch(session, api, chunk)
            if failed:                                    # one retry: shared hosting drops the odd request
                time.sleep(10)
                failed = write_batch(session, api, [u for u in chunk if u["id"] in failed])
            receipt["failed"] += failed
            receipt["written"] += len(chunk) - len(failed)
            receipt["elapsed_s"] = int(time.time() - started)
            path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
            if len(receipt["failed"]) > 50:
                receipt["stopped"] = "over 50 read-back failures"
                break
        receipt["purge"] = live_ops.purge(client)["verdict"]
        receipt["finished_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    finally:
        client.close()
    print(json.dumps({k: (v if k != "failed" else len(v)) for k, v in receipt.items()}))
    return 0 if not receipt["failed"] and receipt.get("purge") == "PASS" and "stopped" not in receipt else 1


# -------------------------------------------------------------- self-test ----

def self_test() -> int:
    load_factors()
    def P(pid, sku, status="publish", brands=(), gtin="", meta=(), stock=None, managed=False):
        return {"id": pid, "sku": sku, "status": status, "brands": list(brands), "global_unique_id": gtin,
                "meta_data": [{"key": k, "value": v} for k, v in meta], "stock_quantity": stock, "manage_stock": managed}

    def F(pid, mpn, ean="", asin=None, brand="", offers=()):
        return {"product_id": pid, "mpn": mpn, "ean": ean, "asin": asin, "brand": brand,
                "suppliers": [{"supplier": n, "price": p, "price_gbp": g, "currency": c, "stock": s, "location": loc} for n, p, g, c, s, loc in offers]}
    eu, uk, hh = ("A", 100, 86, "EUR", 40, "EU"), ("B", 80, 80, "GBP", 7, "UK"), ("C", 50, 43, "EUR", 9, "HAMBURG, 22525, DE")
    fms = [F(1, "AB-12345", "4006381333931", brand="Acme", offers=[eu, uk]), F(2, "ZZ-99999", brand="Other", offers=[("D", 0, 0, "EUR", 5, "EU")]),
           F(3, "XY9", brand="Foo", offers=[eu]), F(4, "SHARED-1", "5012345678900", brand="Acme", offers=[eu]),
           F(5, "SHARED-1", "9780201379624", brand="Zed", offers=[uk]), F(6, "HH-00001", brand="", offers=[hh]),
           F(7, "ASIN-ROW", asin="B0ABCDEFGH", offers=[uk]), F(8, "NOLOC-1", offers=[("E", 10, 9, "EUR", 3, "SOMEWHERE")])]
    index = build_index(fms)
    protected = {norm("OC200")}
    c = lambda p: classify(p, match(p, index), protected)  # noqa: E731
    checks = {
        "location_eu_uk_address": [offer_location(x) for x in ("EU", "uk", "HAMBURG, 22525, DE", "London, EC1A 1BB, GB", "SOMEWHERE", "", "X, US")] == ["EU", "UK", "EU", "UK", "", "", ""],
        # Compare landed costs using configured factors; use the cheapest offer stock.
        "stock_is_cheapest_landed_offer": c(P(10, "ab12345", brands=["ACME Ltd"]))["stock"] == 40,
        "exact_part_number_match_is_stock": c(P(10, "AB-12345"))["cls"] == "stock",
        "gtin_match_wins": match(P(11, "whatever", gtin="4006381333931"), index)["how"] == "gtin",
        "digit_sku_as_ean": match(P(12, "4006381333931"), index)["how"] == "sku_as_ean",
        "asin_sku": c(P(13, "b0abcdefgh"))["cls"] == "stock" and match(P(13, "b0abcdefgh"), index)["how"] == "sku_as_asin",
        "no_fms_row_is_hidden": c(P(14, "NOT-IN-FMS"))["cls"] == "hide",
        "fms_row_without_cost_is_hidden": c(P(15, "ZZ-99999"))["cls"] == "hide",
        "short_part_number_needs_brand": c(P(16, "XY9"))["cls"] == "review" and c(P(16, "XY9", brands=["Foo"]))["cls"] == "stock",
        "shared_part_number_needs_brand": c(P(17, "SHARED-1"))["cls"] == "review" and c(P(17, "SHARED-1", brands=["Zed"]))["stock"] == 7,
        "brand_needs_equal_or_4char_prefix": [brand_agrees(["HP"], ["HPE"]), brand_agrees(["HP"], ["Philips"]), brand_agrees(["Western Digital"], ["WesternDigital Corp"]),
                                              brand_agrees(["WD"], ["Western Digital"]), brand_agrees([], ["x"])] == [False, False, True, False, None],
        "same_brand_two_barcodes_is_review": classify(P(30, "TWIN-1", brands=["Acme"]), match(P(30, "TWIN-1", brands=["Acme"]), build_index(
            [F(40, "TWIN-1", "4006381333931", brand="Acme", offers=[eu]), F(41, "TWIN-1", "5012345678900", brand="Acme", offers=[uk])])), set())["cls"] == "review",
        "address_location_counts_as_eu": c(P(18, "HH-00001"))["stock"] == 9,
        "unknown_location_is_review_not_hidden": c(P(19, "NOLOC-1"))["cls"] == "review",
        "set_prices_product_untouched": c(P(20, "OC200"))["cls"] == "set_prices",
        "private_without_marker_untouched": c(P(21, "AB-12345", status="private"))["cls"] == "private",
        "private_with_marker_comes_back": c(P(22, "AB-12345", status="private", meta=[(MARKER, "2026-11-10")]))["cls"] == "unhide",
        "hidden_and_still_absent_stays": c(P(23, "NOT-IN-FMS", status="private", meta=[(MARKER, "2026-11-10")]))["cls"] == "none",
        "draft_untouched": c(P(24, "NOT-IN-FMS", status="draft"))["cls"] == "none",
    }
    rows = [c(P(10, "AB-12345")), c(P(14, "NOT-IN-FMS")), c(P(22, "AB-12345", status="private", meta=[(MARKER, "x")])),
            c(P(25, "AB-12345", stock=40, managed=True)), c(P(16, "XY9")), c(P(20, "OC200"))]
    ups = updates_for(rows, "2026-11-10")
    checks["updates_shape"] = ups == [{"id": 10, "manage_stock": True, "stock_quantity": 40},
                                      {"id": 14, "status": "private", "meta_data": [{"key": MARKER, "value": "2026-11-10"}]},
                                      {"id": 22, "status": "publish", "manage_stock": True, "stock_quantity": 40, "meta_data": [{"key": MARKER, "value": ""}]}]
    assert_allowed({"update": ups})
    for bad in ({"id": 1, "regular_price": "1"}, {"id": 1, "status": "trash"}, {"id": 1, "meta_data": [{"key": "ff_moq", "value": "1"}]},
                {"id": 1, "stock_quantity": 5}, {"status": "private"}):
        try:
            assert_allowed({"update": [bad]})
            checks[f"refuses_{sorted(bad)}"] = False
        except SystemExit:
            checks[f"refuses_{sorted(bad)}"] = True
    back = [{"id": 10, "manage_stock": True, "stock_quantity": 40}, {"id": 14, "status": "publish", "meta_data": []},
            {"id": 22, "status": "publish", "manage_stock": True, "stock_quantity": 40, "meta_data": [{"key": MARKER, "value": ""}]}]
    checks["read_back_catches_unhidden"] = read_back_failures(ups, back) == [14]
    checks["read_back_missing_row_fails"] = read_back_failures(ups, back[:1]) == [14, 22]
    now = datetime(2026, 11, 10, 12, tzinfo=timezone.utc)
    checks["stale_or_small_fms_refused"] = (len(fms_problems({"n": 496892, "built": datetime(2026, 11, 10, 7, tzinfo=timezone.utc)}, now)) == 0
                                            and len(fms_problems({"n": 496892, "built": datetime(2026, 11, 7, 7, tzinfo=timezone.utc)}, now)) == 1
                                            and len(fms_problems({"n": 5000, "built": datetime(2026, 11, 10, 7, tzinfo=timezone.utc)}, now)) == 1)
    failed = [k for k, v in checks.items() if v is not True]
    print(json.dumps({"self_test": "PASS" if not failed else "FAIL", "checks": len(checks), "failed": failed}))
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=("plan", "apply"))
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--stamp")
    ap.add_argument("--only", choices=("hide", "stock"))
    a = ap.parse_args(argv)
    try:
        load_factors()
        if a.self_test:
            return self_test()
        return run_plan() if a.mode == "plan" else run_apply(a.stamp, a.only)
    except PrivateFactorsError:
        print(json.dumps({"step": "hide_stock", "error": "refused: private pricing config ENVISION_PRICING_FACTORS_FILE is missing or invalid"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
