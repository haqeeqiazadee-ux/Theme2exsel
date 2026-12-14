"""Supplier offers from the ITScope API and the Qogita API, and the Best Source rule that picks the cost price and the stock
for a product (founder 2026-11-12: "make sure all prices and stock are coming from ITScope API or Qogita API"; "a better
distributor rule ... QA this with Codex").

Codex reviewed a pooled-stock design and rejected it (C:/q/icqa/envhs_strategy/CODEX_REVIEW.md): summing distributors
advertises orders no supplier can fill, and Qogita's catalogue price and total inventory are not one purchasable offer. It
recommended "feasibility-first Best Source" (Flxpoint's documented Best Source strategy): price AND quantity from the SAME
executable supplier offer, backup sources ranked behind it, hard per-offer validity gates. That is this module.

Executable offer (every gate must pass, else the offer is dropped and counted in the notes):
  - ITScope: new condition; net purchase price > 0; OWN stock > 0 (external-warehouse stock is never counted: its ITScope
    semantics are unverified); stock timestamp <= STOCK_MAX_AGE_H old and price timestamp <= PRICE_MAX_AGE_H old, both present
    and not in the future. Location EU (ITScope lists EU distributors only).
  - Qogita: the 2-hourly snapshot (qogita_sync.py): the price at a GBP 500 order with the seller (catalogue movLimit=500,
    founder 2026-11-14), the inventory at that price, the pack multiple `unit` and the seller minimum mov_gbp, all from one
    filtered catalogue. A snapshot older than QOGITA_SNAPSHOT_MAX_AGE_H makes the offer non-automatic. Founder 2026-11-14:
    bought through our UK Qogita account, so a Qogita offer is location UK with cost rule COST_RULE_QOGITA_UK: the price is
    ex VAT with shipping in it, the 20% UK VAT is claimed back in full, so the unit cost is the price itself; the flat-rate VAT share
    is taken off the sale as for every product. Set Prices rounds a Qogita MOQ up to the unit and to the seller minimum.
Best Source (best_source): rank executable offers by landed unit cost (founder cost rule: EU x the compulsory real-price factor, UK x the UK price factor, then + 20% VAT;
Qogita via the UK account: the price, VAT reclaimed),
ties to the larger stock. Price-anomaly screen: a cheapest offer more than OUTLIER_GAP below the next is excluded as unverified.
The cost basis is the cheapest remaining offer whose stock covers the need (the MOQ); displayed stock is that supplier's stock,
capped at DISPLAY_CAP_MOQS x MOQ; the next covering offers are the ranked backups. ITScope vs Qogita is decided by this one rule.

  python supplier_api_offers.py --ean 0730143314190 [--ean ...] [--part EAN=MPN] [--need 14]
"""
from __future__ import annotations

try:
    from scripts.t2x_envision.private_factors import get_factor, PrivateFactorsError
except ModuleNotFoundError:  # direct script invocation
    from private_factors import get_factor, PrivateFactorsError

import argparse
import base64
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime, timezone
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Any, Callable, Iterable

import itscope_cache

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ITSCOPE_API = "https://api.itscope.com/2.1/"
ITSCOPE_ATTEMPTS = 3                          # one call and two retries for a transient failure
ITSCOPE_RETRY_STATUS = {429, 500, 502, 503, 504}
ITSCOPE_BACKOFF_S = 10                        # 10 s, then 20 s
LAST_RUN: dict[str, Any] = {}                 # this process's ITScope usage (calls_made, calls_saved, month_calls): the receipts copy it
ITSCOPE_CRED = "Exsel:ITScope:API"
ITSCOPE_BATCH = 40                 # EANs per search. Measured 2 Dec 2026: 38 known EANs in one call returned 48 products, all 38 exact
ITSCOPE_PAGE = 50                  # products per page, look-alikes included: a full page may be cut off, so it is searched again in halves
NEW_CONDITION = "1"
STOCK_MAX_AGE_H = 2.0              # Codex 2026-11-12 initial gate; live median age 0.7 h, 77% within 2 h (12 Nov sample of 731)
PRICE_MAX_AGE_H = 24.0             # Codex 2026-11-12 initial gate; 100% of the live sample within 24 h
FUTURE_SKEW_H = 0.25               # a timestamp more than 15 minutes in the future is rejected
OUTLIER_GAP = 0.15                 # cheapest > 15% below the next = unverified price, excluded
DISPLAY_CAP_MOQS = 10              # displayed stock <= 10 x MOQ (Codex threshold table)
QOGITA_VENDOR = "Qogita UK Ltd"
QOGITA_SNAPSHOT = "qogita_snapshot.json"   # written every 2 h by qogita_sync.py into the Set Prices state folder
QOGITA_SNAPSHOT_MAX_AGE_H = 5.0            # two missed 2-hourly runs: Qogita offers stop being priced
COST_RULE_QOGITA_UK = "qogita_uk_reclaim"   # founder 2026-11-14: UK Qogita account, 20% UK VAT claimed back, cost = price ex VAT
ITSCOPE_MOV_ENV = "ITSCOPE_MOV_GBP"   # a minimum order value to enforce on every ITScope distributor; unset = terms unverified
SUPPORTED_CURRENCIES = ("EUR", "GBP")
# Distributors we never buy from, whatever their price or stock (founder 2026-11-13: "block etree permanently as a
# distributor"). Matched by ITScope supplierId, and by name as a whole word so a renamed or re-numbered listing still matches.
BLOCKED_DISTRIBUTORS: dict[str, str] = {"10000556": "etree"}


def blocked_distributor(supplier_id: Any = None, name: Any = None) -> bool:
    words = set(re.findall(r"[a-z0-9]+", str(name or "").lower()))
    return str(supplier_id or "").strip() in BLOCKED_DISTRIBUTORS or bool(words & set(BLOCKED_DISTRIBUTORS.values()))


# Reviewed GTIN equivalences: our store EAN (gtin14) -> the EAN ITScope lists the SAME product under. An entry needs the same
# manufacturer and exact manufacturer part number, checked by a person (Codex PR 247 round 2, P1-03). Nothing else attaches
# offers across EANs; a part-number search only suggests candidates for this table.
ITSCOPE_GTIN_EQUIVALENTS: dict[str, str] = {
    "08719706009812": "0763649125069",   # Seagate IronWolf ST8000VN004 (ITScope manufacturerName Seagate), checked 2026-11-12
    "00730143315289": "7301433152896",   # AMD Ryzen 7 9800X3D 100-100001084WOF (ITScope manufacturerName AMD), checked 2026-11-12
}
SOURCE_ITSCOPE, SOURCE_QOGITA = "itscope_api", "qogita_api"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def as_int(value: Any) -> int:
    try:
        return max(int(float(value)), 0)
    except (TypeError, ValueError):
        return 0


def as_price(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def norm_part(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def gtin14(code: Any) -> str | None:
    digits = re.sub(r"\D", "", str(code or ""))
    return digits.zfill(14) if 8 <= len(digits) <= 14 else None


def parse_ts(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else None
    try:
        when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return when if when.tzinfo else None


def age_hours(value: Any, now: datetime) -> float | None:
    """Hours since the timestamp; None when missing, unparseable, naive or more than FUTURE_SKEW_H in the future."""
    when = parse_ts(value)
    if when is None:
        return None
    hours = (now - when).total_seconds() / 3600
    return None if hours < -FUTURE_SKEW_H else max(hours, 0.0)


def itscope_auth() -> str:
    """Basic auth from Windows Credential Manager target Exsel:ITScope:API; never printed or stored."""
    import ctypes
    from ctypes import wintypes
    class CRED(ctypes.Structure):
        _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
                    ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                    ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(CRED))]
    advapi.CredReadW.restype = wintypes.BOOL
    ptr = ctypes.POINTER(CRED)()
    if not advapi.CredReadW(ITSCOPE_CRED, 1, 0, ctypes.byref(ptr)):
        raise RuntimeError("ITScope credential missing")
    try:
        c = ptr.contents
        key = bytes(c.CredentialBlob[i] for i in range(c.CredentialBlobSize)).decode("utf-16-le")
        return base64.b64encode(f"{c.UserName}:{key}".encode()).decode()
    finally:
        advapi.CredFree(ptr)


def _itscope_get(session: Any, path: str, auth: Callable[[], str], sleep: Callable[[float], None] = lambda s: None,
                 ledger: Any = None) -> list[dict]:
    """One ITScope call. A connection or proxy error, 429 or a 5xx is retried (ITSCOPE_ATTEMPTS, backoff); any other error, or the
    last failed attempt, raises: the caller stops the run rather than price on missing supplier data. With a ledger every HTTP attempt
    is reserved against the month's budget first, and none is made once the budget is spent (itscope_cache.BudgetExhausted)."""
    for attempt in range(1, ITSCOPE_ATTEMPTS + 1):
        if ledger is not None:
            ledger.before_call()
        try:
            resp = session.get(ITSCOPE_API + path, headers={"Authorization": "Basic " + auth(), "Accept": "application/json",
                                                             "User-Agent": "exsel-set-prices/1"}, timeout=120)
        except OSError:   # requests' ConnectionError, ProxyError and Timeout are OSErrors
            if attempt == ITSCOPE_ATTEMPTS:
                raise
        else:
            if resp.status_code not in ITSCOPE_RETRY_STATUS or attempt == ITSCOPE_ATTEMPTS:
                if resp.status_code == 204:
                    return []
                resp.raise_for_status()
                return resp.json().get("product") or []
        sleep(ITSCOPE_BACKOFF_S * attempt)
    raise AssertionError("unreachable")


def _search_eans(session: Any, chunk: list[str], auth: Callable[[], str], sleep: Callable[[float], None], ledger: Any) -> list[dict]:
    """The products ITScope returns for these EANs (exact products and look-alikes; the caller keeps the exact ones). A full page
    (ITSCOPE_PAGE products) may have been cut off, so its answer is discarded and each half of the chunk is searched instead, again and
    again until every answer is a partial page; a lone EAN cannot be split further. So a batch never loses an exact product."""
    products = _itscope_get(session, "products/search/ean=" + ",".join(k[-13:] for k in chunk) + "/standard.json", auth, sleep, ledger)
    if len(products) >= ITSCOPE_PAGE and len(chunk) > 1:
        sleep(2)
        half = len(chunk) // 2
        left = _search_eans(session, chunk[:half], auth, sleep, ledger)
        sleep(2)
        return left + _search_eans(session, chunk[half:], auth, sleep, ledger)
    return products


def _ean_products(session: Any, keys: list[str], auth: Callable[[], str], sleep: Callable[[float], None],
                  ledger: Any) -> dict[str, list[dict]]:
    """{gtin14: [the ITScope products whose EAN is exactly that key]} (a key ITScope does not know maps to []). A key answered inside the
    cache window costs no call; the rest are searched ITSCOPE_BATCH (40) at a time, and every product a search returns for any of them
    counts (as before the cache existed: a look-alike that is another of our keys attaches to that key)."""
    found: dict[str, list[dict]] = {}
    todo: list[str] = []
    for key in dict.fromkeys(keys):
        cached = ledger.get("ean|" + key) if ledger is not None else None
        if cached is not None:
            found[key] = cached
        else:
            todo.append(key)
    got: dict[str, list[dict]] = {k: [] for k in todo}
    for start in range(0, len(todo), ITSCOPE_BATCH):
        for product in _search_eans(session, todo[start:start + ITSCOPE_BATCH], auth, sleep, ledger):
            key = gtin14(product.get("ean"))
            if key in got:
                got[key].append(product)
        sleep(2)
    for key, products in got.items():
        found[key] = products
        if ledger is not None:
            ledger.put("ean|" + key, products)
    return found


def _keyword_products(session: Any, part: str, auth: Callable[[], str], sleep: Callable[[float], None], ledger: Any) -> list[dict]:
    """The products ITScope returns for a keyword search (cached like an EAN answer; only the identity fields are kept)."""
    cached = ledger.get("kw|" + part) if ledger is not None else None
    if cached is not None:
        return cached
    # a part number is one path segment: '/' (e.g. SCY930/01) and other reserved characters are percent-encoded
    found = _itscope_get(session, f"products/search/keywords={urllib.parse.quote(part, safe='')}/standard.json", auth, sleep, ledger)
    sleep(2)
    if ledger is not None:
        ledger.put("kw|" + part, found, with_items=False)
    return found


def itscope_gate(item: dict, now: datetime) -> str | None:
    """Why this distributor item is not an executable offer, or None when it is."""
    if blocked_distributor(item.get("supplierId"), item.get("supplierName")):
        return "blocked distributor"
    if str(item.get("conditionId", NEW_CONDITION)) != NEW_CONDITION:
        return "not new condition"
    if not as_price(item.get("price")):
        return "no price"
    if str(item.get("currencyCode") or "").upper() not in SUPPORTED_CURRENCIES:
        return "missing or unsupported currency"
    if as_int(item.get("stock")) <= 0:
        return "no own stock" if as_int(item.get("externalStock")) > 0 else "no stock"
    stock_age, price_age = age_hours(item.get("lastStockUpdate"), now), age_hours(item.get("priceLastUpdate"), now)
    if stock_age is None or price_age is None:
        return "missing or future timestamp"
    if stock_age > STOCK_MAX_AGE_H:
        return "stock older than gate"
    if price_age > PRICE_MAX_AGE_H:
        return "price older than gate"
    return None


def itscope_raw_offers(product: dict, now: datetime, dropped: dict[str, int]) -> list[dict]:
    out = []
    for item in product.get("supplierItems") or []:
        why = itscope_gate(item, now)
        if why:
            dropped[why] = dropped.get(why, 0) + 1
            continue
        currency, price = str(item.get("currencyCode")).upper(), as_price(item.get("price"))
        mov = as_price(os.environ.get(ITSCOPE_MOV_ENV))
        out.append({"supplier": f"ITScope API - {item.get('supplierName')}", "location": "EU",
                    "supplier_ref": f"itscope_distributor:{item.get('supplierId')}",
                    "currency": currency, "price": price, "price_gbp": price if currency == "GBP" else None,
                    "mov_gbp": mov, "terms_verified": mov is not None,
                    "stock": as_int(item.get("stock")), "stock_external": as_int(item.get("externalStock")),
                    "updated": item.get("lastStockUpdate"), "price_updated": item.get("priceLastUpdate"),
                    "stock_text": item.get("stockStatusText"), "mpn": product.get("manufacturerSKU"),
                    "manufacturer": product.get("manufacturerName"), "itscope_ean": product.get("ean"), "source": SOURCE_ITSCOPE, "automatic": True})
    return out


def norm_part_key(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def _barcode_like(value: Any) -> bool:
    """A bare run of 8 or more digits is a barcode echo, not a manufacturer part ('910-006929' is a part: it has a hyphen)."""
    text = str(value or "").strip()
    return text.isdigit() and len(text) >= 8


def part_equivalent(a: Any, b: Any) -> bool:
    """The same manufacturer part number: equal once case and punctuation are ignored, or one is the other plus a regional or colour suffix
    (WDBYVG0020BBL / WDBYVG0020BBL-WESN). A part under five characters, or a bare-digit "part" (a barcode echo), proves nothing."""
    x, y = norm_part_key(a), norm_part_key(b)
    if not x or not y or _barcode_like(a) or _barcode_like(b):
        return False
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    return x == y or (len(short) >= 5 and long_.startswith(short))


def identity_conflict(offer: dict, known: list[tuple[str, str]] | None) -> str | None:
    """Why this supplier offer is for another product than the key, or None. `known` = the (part number, brand) pairs recorded for the key
    (FMS product records, identity sources). An offer CONTRADICTS the key only when BOTH dimensions can be compared on both sides (the offer
    names a manufacturer part that is not a barcode echo AND a manufacturer; at least one recorded pair has a usable part AND a brand) and
    neither the part number matches any recorded part (part_equivalent) NOR the manufacturer any recorded brand (same_brand). A rebadge or alias
    that keeps either one still prices; a missing, barcode-only or brand-less identity on either side is never judged (Codex PR 742 R1 P1;
    supplier_identity_conflict, 2026-12-02)."""
    mpn, brand = offer.get("mpn"), offer.get("manufacturer") or offer.get("brand")
    if not norm_part_key(mpn) or _barcode_like(mpn) or not norm_brand(brand):
        return None
    comparable = [(p, b) for p, b in known or [] if norm_part_key(p) and not _barcode_like(p) and norm_brand(b)]
    if not comparable:
        return None
    for part, kbrand in comparable:
        if part_equivalent(mpn, part) or same_brand(brand, kbrand):
            return None
    part, kbrand = comparable[0]
    return f"offer {mpn}/{brand} contradicts the key's {part}/{kbrand}"


def apply_identity_guard(offers: dict[str, list[dict]], parts: dict[str, list[tuple[str, str]]]) -> dict[str, dict[str, Any]]:
    """Drop, in place, every offer that contradicts its key's recorded identity. {key: {"dropped": n, "kept": m, "why": first reason}} for each
    key that lost at least one offer; a key with none left is a supplier_identity_conflict hold (build_product)."""
    report: dict[str, dict[str, Any]] = {}
    for key, found in list(offers.items()):
        keep, why = [], []
        for offer in found:
            reason = identity_conflict(offer, parts.get(key))
            (why.append(reason) if reason else keep.append(offer))
        if why:
            offers[key] = keep
            report[key] = {"dropped": len(why), "kept": len(keep), "why": why[0]}
    return report


def norm_brand(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def same_part(a: Any, b: Any) -> bool:
    """Exact manufacturer part number, case and surrounding spaces ignored; punctuation is significant (AB-12 != AB12)."""
    return bool(str(a or "").strip()) and str(a or "").strip().upper() == str(b or "").strip().upper()


def same_brand(itscope_name: Any, brand: Any) -> bool:
    """Exact manufacturer identity after normalisation (case, spaces, punctuation): "AMDifferent" is not "AMD"."""
    x, y = norm_brand(itscope_name), norm_brand(brand)
    return bool(x) and x == y


def fetch_itscope(session: Any, keys: list[str], parts: dict[str, list[tuple[str, str]]], auth: Callable[[], str] = itscope_auth,
                  sleep: Callable[[float], None] = lambda s: None, now: datetime | None = None,
                  alternates: dict[str, list[str]] | None = None, ledger: Any = None) -> tuple[dict[str, list[dict]], list[str]]:
    """{gtin14: [executable offers]}. When ITScope returns no product for an EAN: offers attach ONLY through the reviewed
    ITSCOPE_GTIN_EQUIVALENTS entry for it; otherwise parts = {gtin14: [(part number, brand)]} drive a search whose exact
    part + exact manufacturer hits are reported as candidates for that table and never priced (Codex PR 247 P1-03).
    UPI migration M11: with alternates = {gtin14: the product's other GTINs held by the UPI (upi.v_product_identifier)}, those
    replace the reviewed table (contract 3.1: send the provider an identifier the UPI holds for the same product; rule 4.1: no
    EAN crosswalk of our own). Any call failure raises. With a ledger (itscope_cache.Ledger) answers fetched inside the last 55 minutes
    are reused and every live call is counted."""
    now = now or now_utc()
    out: dict[str, list[dict]] = {k: [] for k in keys}
    seen: dict[str, bool] = {k: False for k in keys}
    dropped: dict[str, int] = {}
    notes: list[str] = []
    products_by_key = _ean_products(session, keys, auth, sleep, ledger)
    for key in keys:
        for product in products_by_key.get(key, []):
            seen[key] = True
            out[key] += itscope_raw_offers(product, now, dropped)
    unseen = [k for k in keys if not seen[k]]
    if alternates is not None:   # UPI identity: every other GTIN of the same product, never one shared by two of our keys
        tries = {k: [g for g in (gtin14(a) for a in alternates.get(k, [])) if g and g != k] for k in unseen}
        owners: dict[str, set[str]] = {}
        for k, gs in tries.items():
            for g in gs:
                owners.setdefault(g, set()).add(k)
        wanted = {g: next(iter(ks)) for g, ks in owners.items() if len(ks) == 1}
        mapped = {k: k for k in set(wanted.values())}
        source_note = "UPI GTIN of the same product"
    else:
        mapped = {k: gtin14(ITSCOPE_GTIN_EQUIVALENTS[k]) for k in unseen if k in ITSCOPE_GTIN_EQUIVALENTS}
        wanted = {v: k for k, v in mapped.items()}
        source_note = "reviewed equivalent ITScope EAN"
    if mapped:   # query ITScope by the other EAN, attach only that exact product
        other_products = _ean_products(session, list(wanted), auth, sleep, ledger)
        for other, key in wanted.items():
            for product in other_products.get(other, []):
                out[key] += itscope_raw_offers(product, now, dropped)
                notes.append(f"{key[-13:]}: priced via {source_note} {product.get('ean')}")
    for key in [k for k in unseen if k not in mapped]:   # suggestions only: never priced
        for part, brand in dict.fromkeys((p, b) for p, b in parts.get(key, []) if norm_part(p) and norm_brand(b)):
            found = _keyword_products(session, part, auth, sleep, ledger)
            hits = [p for p in found if same_part(p.get("manufacturerSKU"), part) and same_brand(p.get("manufacturerName"), brand)]
            if hits:
                eans = ", ".join(str(h.get("ean")) for h in hits)
                where = "propose to the UPI" if alternates is not None else "add to ITSCOPE_GTIN_EQUIVALENTS"
                notes.append(f"{key[-13:]}: not on ITScope under this EAN; candidate(s) {eans} for {part} / {brand} "
                             f"({where} after review; not priced)")
                break
    if dropped:
        notes.append("ITScope items not executable: " + ", ".join(f"{k} {v}" for k, v in sorted(dropped.items())))
    return out, notes


def load_qogita_snapshot(path: Path | None = None) -> dict | None:
    """The 2-hourly Qogita snapshot written by qogita_sync.py (Set Prices state folder), or None when absent or unreadable."""
    if path is None:
        import set_prices  # noqa: PLC0415  (its state folder; imported late, set_prices imports this module's callers)

        path = set_prices.OUT / QOGITA_SNAPSHOT
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def fetch_qogita(conn: Any, session: Any, keys: list[str], rows: Callable[..., list[dict]] | None = None,
                 now: datetime | None = None, snapshot: dict | None = None) -> tuple[dict[str, list[dict]], list[str]]:
    """{gtin14: [Qogita offer]} from the 2-hourly snapshot (qogita_sync.py; founder 2026-11-14 "a 2 hourly update").

    The snapshot holds, per EAN, Qogita's price at a GBP 500 order with the seller (catalogue movLimit=500: prices are
    tiered by order value and the default catalogue quotes the best tier), the inventory at that price, the pack multiple
    (`unit`: Qogita sells only in multiples of it), the seller minimum (mov_gbp), pre-order and delivery weeks. Price and
    stock come from the same offer. A snapshot older than QOGITA_SNAPSHOT_MAX_AGE_H makes every Qogita offer non-automatic
    (reported, never priced from); a missing snapshot gives no Qogita offers. conn/rows are unused (kept for callers)."""
    now = now or now_utc()
    out: dict[str, list[dict]] = {k: [] for k in keys}
    notes: list[str] = []
    snap = snapshot if snapshot is not None else load_qogita_snapshot()
    if not keys:
        return out, notes
    if not snap or not isinstance(snap.get("products"), dict):
        notes.append("Qogita snapshot missing: no Qogita offers this run (run qogita_sync.py)")
        return out, notes
    age = age_hours(snap.get("fetched_utc"), now)
    stale = age is None or age > QOGITA_SNAPSHOT_MAX_AGE_H
    for key in keys:
        rec = snap["products"].get(key[-13:])
        if not isinstance(rec, dict):
            continue
        price, stock, unit = as_price(rec.get("price_gbp")), as_int(rec.get("inventory")), max(as_int(rec.get("unit")) or 1, 1)
        if not price or not stock:
            continue
        reasons = ["Qogita snapshot older than gate"] if stale else []
        mov = as_price(rec.get("mov_gbp"))
        offer = {"supplier": "Qogita API", "location": "UK", "cost_rule": COST_RULE_QOGITA_UK, "currency": "GBP", "price": price,
                 "price_gbp": price, "stock": stock, "unit": unit, "mov_gbp": mov, "terms_verified": mov is not None,
                 "preorder": bool(rec.get("preorder")), "delivery_weeks": rec.get("delivery_weeks"),
                 "updated": snap.get("fetched_utc"), "price_updated": snap.get("fetched_utc"), "source": SOURCE_QOGITA,
                 "price_basis": snap.get("price_basis"), "automatic": not reasons, "not_automatic_because": reasons}
        if reasons:
            notes.append(f"{key[-13:]}: Qogita offer reported, not automatic: {'; '.join(reasons)}")
        out[key].append(offer)
    return out, notes


def fill_gbp(offers: dict[str, list[dict]], eur_rate: float | None) -> None:
    for lst in offers.values():
        for o in lst:
            if o["price_gbp"] is None and o["currency"] == "EUR" and eur_rate:
                o["price_gbp"] = round(o["price"] * eur_rate, 4)


def landed_unit(o: dict) -> float | None:
    """The unit cost Set Prices puts in the margin: EU x the compulsory real-price factor, UK x the UK price factor, then + 20% VAT (founder cost rule 2026-11-09); a Qogita
    offer bought through the UK account is the price itself (ex VAT, the 20% UK VAT claimed back; founder 2026-11-14)."""
    get_factor("real_price_factor_eu")  # required for every pricing computation, including reclaimed-VAT offers
    if o.get("cost_rule") == COST_RULE_QOGITA_UK:
        return round(o["price_gbp"], 4) if o.get("price_gbp") else None
    factor = {"EU": float(str(get_factor("real_price_factor_eu"))), "UK": float(str(get_factor("uk_price_factor")))}.get(str(o.get("location") or "").upper())
    return round(o["price_gbp"] * factor * 1.2, 4) if factor and o.get("price_gbp") else None


def screen(offers: Iterable[dict]) -> tuple[list[dict], list[dict]]:
    """(automatic offers ranked cheapest landed first, ties to the larger stock; excluded offers with the reason)."""
    excluded = [o | {"excluded": "; ".join(o.get("not_automatic_because") or [])} for o in offers if not o.get("automatic", True)]
    ranked = sorted((o for o in offers if o.get("automatic", True) and landed_unit(o) and o.get("stock", 0) > 0),
                    key=lambda o: (landed_unit(o), -o["stock"]))
    while len(ranked) >= 2 and landed_unit(ranked[0]) < (1 - OUTLIER_GAP) * landed_unit(ranked[1]):   # every anomalous basis, in turn
        gap = 1 - landed_unit(ranked[0]) / landed_unit(ranked[1])
        excluded.append(ranked[0] | {"excluded": f"price {gap:.0%} below the next offer: unverified, needs confirmation"})
        ranked = ranked[1:]
    if len(ranked) == 1:
        ranked = [ranked[0] | {"lone": True}]   # no comparison possible: flagged on the plan row (the 10% and margin rules still bound it)
    return ranked, excluded


def order_qty(o: dict, need: int) -> int:
    """The smallest quantity this offer can actually be bought in to cover `need`: for a Qogita offer (COST_RULE_QOGITA_UK) whole
    packs of its `unit` and at least its seller minimum order value (mov_gbp / price_gbp, rounded up); for every other offer, need."""
    if o.get("cost_rule") != COST_RULE_QOGITA_UK:
        return need
    pack = max(as_int(o.get("unit")) or 1, 1)
    mov, price = as_price(o.get("mov_gbp")), as_price(o.get("price_gbp"))
    # ceil(mov / price) at the snapshot's own precision (Codex PR 297 R2 P1: rounding a GBP 1.235 price to pence undercounted by one)
    floor_qty = int((Decimal(str(mov)) / Decimal(str(price))).to_integral_value(rounding=ROUND_CEILING)) if mov and price else 1
    q = max(need, floor_qty, 1)
    return -(-q // pack) * pack


def best_source(offers: Iterable[dict], need: int) -> dict:
    """Best Source: the cheapest screened offer whose own stock covers `need`; its price is the cost basis and its stock
    (capped at DISPLAY_CAP_MOQS x need) the displayed stock. Backups = the next covering offers."""
    offers = list(offers)
    ranked, excluded = screen(offers)
    covering = [o for o in ranked if o["stock"] >= order_qty(o, need)]   # Codex PR 297 R1 P1: packs and seller minimum too
    chosen = covering[0] if covering else None
    return {"chosen": chosen, "source": chosen["source"] if chosen else None, "need": need,
            "display_stock": min(chosen["stock"], DISPLAY_CAP_MOQS * order_qty(chosen, need)) if chosen else 0,
            "order_qty": order_qty(chosen, need) if chosen else None,
            "backups": [{"supplier": o["supplier"], "landed_gbp": landed_unit(o), "stock": o["stock"]} for o in covering[1:4]],
            "why": ("no executable offer" if not ranked else
                    f"cheapest executable offer that covers {need}" if chosen is ranked[0] else
                    f"cheaper offers cannot cover {need}; first that can" if chosen else f"no executable offer covers {need}"),
            "excluded": [{"supplier": o["supplier"], "reason": o["excluded"]} for o in excluded],
            "ranked": [{"supplier": o["supplier"], "source": o["source"], "landed_gbp": landed_unit(o), "stock": o["stock"]} for o in ranked[:8]]}


def executable_for_set_prices(offers: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """What Set Prices may price from: the screened automatic offers only (its own walk then takes the first that covers the MOQ,
    which is exactly best_source's choice)."""
    return {k: screen(v)[0] for k, v in offers.items()}


def fetch_api_offers(keys: list[str], parts: dict[str, list[str]], conn: Any, rows: Callable[..., list[dict]], eur_rate: float | None,
                     session: Any = None, alternates: dict[str, list[str]] | None = None,
                     ledger: Any = None) -> tuple[dict[str, list[dict]], dict]:
    """For gather(): ({gtin14: executable screened offers}, run info). An ITScope failure raises, and so does a spent monthly budget
    (itscope_cache.BudgetExhausted): the caller then refuses the run and every live price stays as it is. The production path (no session
    passed) uses the shared 55-minute cache and counts calls in the state folder; LAST_RUN carries this run's usage to the receipts."""
    get_factor("real_price_factor_eu")
    if session is None:
        import requests  # noqa: PLC0415
        import set_prices  # noqa: PLC0415  (its state folder)

        session = requests.Session()
        ledger = ledger or itscope_cache.Ledger(set_prices.OUT)
    try:
        its, its_notes = fetch_itscope(session, keys, parts, sleep=__import__("time").sleep, alternates=alternates, ledger=ledger)
    finally:
        if ledger is not None:
            ledger.flush()
            LAST_RUN.clear()
            LAST_RUN.update(ledger.snapshot())
    qog, qog_notes = fetch_qogita(conn, session, keys, rows)
    merged = {k: its.get(k, []) + qog.get(k, []) for k in keys}
    fill_gbp(merged, eur_rate)
    return executable_for_set_prices(merged), {"run_id": "itscope+qogita api " + now_utc().strftime("%Y%m%dT%H%M%SZ"),
                                               "built_at": now_utc(), "notes": its_notes + qog_notes}


def main() -> int:
    try:
        get_factor("real_price_factor_eu")
    except PrivateFactorsError as exc:
        print(json.dumps({"step": "supplier_api_offers", "error": str(exc)}))
        return 2
    ap = argparse.ArgumentParser(description="Show the ITScope / Qogita offers and the Best Source decision for EANs.")
    ap.add_argument("--ean", action="append", required=True)
    ap.add_argument("--part", action="append", default=[],
                    help="EAN=PART@BRAND for the part-number fallback, e.g. 0730143315289=100-100001084WOF@AMD")
    ap.add_argument("--need", type=int, default=1, help="the MOQ the chosen offer's own stock must cover")
    a = ap.parse_args()
    sys.path.insert(0, str(HERE))
    import moq_sync  # noqa: PLC0415  (loads .env.local: DSNs and the sheet credentials behind the FX rate)
    import set_prices_sources as sps  # noqa: PLC0415
    import requests  # noqa: PLC0415

    moq_sync.moq_load_env()
    keys = [gtin14(e) for e in a.ean if gtin14(e)]
    parts: dict[str, list[tuple[str, str]]] = {}
    for spec in a.part:
        ean, _, rest = spec.partition("=")
        part, _, brand = rest.partition("@")
        if gtin14(ean):
            parts.setdefault(gtin14(ean), []).append((part, brand))
    problems: list[str] = []
    fx = sps.resolve_fx(None, now_utc(), problems)
    session = requests.Session()
    with sps.connect("FMS_DATABASE_URL", problems) as conn:
        its, n1 = fetch_itscope(session, keys, parts, sleep=__import__("time").sleep)
        qog, n2 = fetch_qogita(conn, session, keys, sps._rows)
    merged = {k: its.get(k, []) + qog.get(k, []) for k in keys}
    fill_gbp(merged, fx.get("rate"))
    out = {}
    for k in keys:
        d = best_source(merged[k], a.need)
        if d["chosen"]:
            d["chosen"] = {x: d["chosen"].get(x) for x in ("supplier", "source", "price", "currency", "price_gbp", "stock", "updated")}
        out[k[-13:]] = d | {"offers": len(merged[k])}
    print(json.dumps({"decisions": out, "notes": n1 + n2, "problems": problems, "fx": fx.get("rate")}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
