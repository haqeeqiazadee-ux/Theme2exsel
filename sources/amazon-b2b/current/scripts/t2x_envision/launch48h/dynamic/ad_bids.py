"""Paid-ads bids and eligibility (R47 item 3, Controller work order 3 Dec 2026, ADS-STRATEGY-NO-PRICE sections 2 and 3 Layer 3). Pure functions.

Bid (EUR) = margin_share (10%) x lot margin (GBP) x eur_per_gbp (1.10) x the share of clicks that end in an order.
Start shares (limits on the bid, not forecasts): own name 1.3% (EUR 0.20 on the GBP 140 design lot), returning visitors 2%, Shopping 0.5%.
A bid may rise only on our own delivered orders: before a class has 10 delivered orders the start share stands; from 10 on the share is the
ONE-SIDED 95% LOWER bound of orders/clicks (Wilson), never the raw average, and the bid may fall as well as rise.
Paid eligibility: margin >= GBP 100 and >= 6% of the lot, supplier stock >= 2 lots, not price-volatile, >= 2 suppliers, page gate passed.
Only an exact own-brand search term is ever bought: no part number, bulk, wholesale or generic phrase (generic_search_cleared stays false).
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

START_SHARE = {"own_name": 0.013, "returning": 0.02, "shopping": 0.005}
OWN_NAME_DESIGN_MARGIN_GBP = 140.0   # the store's own name has no lot: the median healthy lot sets the EUR 0.20 start bid
MARGIN_SHARE, EUR_PER_GBP, MIN_ORDERS_TO_RISE, Z95_ONE_SIDED = 0.10, 1.10, 10, 1.6448536269514722
MIN_MARGIN_GBP, MIN_MARGIN_PCT, MIN_STOCK_LOTS, MIN_SUPPLIERS = 100.0, 6.0, 2, 2


def _num(v):
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def lower_bound(orders, clicks) -> float | None:
    """One-sided 95% Wilson lower bound of the order share; None for unusable counts."""
    k, n = _num(orders), _num(clicks)
    if k is None or n is None or n <= 0 or k < 0 or k > n:
        return None
    p, z = k / n, Z95_ONE_SIDED
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (centre - margin) / (1 + z * z / n))


def order_share(cls: str, delivered_orders=0, clicks=0) -> float:
    """The share to bid on: the start share until the class has 10 delivered orders, then the lower bound (None data keeps the start share)."""
    start = START_SHARE[cls]
    n = _num(delivered_orders)
    if n is None or n < MIN_ORDERS_TO_RISE:
        return start
    lb = lower_bound(delivered_orders, clicks)
    return start if lb is None else lb


def bid_eur(cls: str, lot_margin_gbp, delivered_orders=0, clicks=0) -> float:
    """The top bid in EUR (0.0 = do not bid) for a class and a lot margin in GBP. Own name uses the design lot."""
    if cls not in START_SHARE:
        return 0.0
    margin = OWN_NAME_DESIGN_MARGIN_GBP if cls == "own_name" else _num(lot_margin_gbp)
    if margin is None or margin <= 0:
        return 0.0
    bid = MARGIN_SHARE * margin * EUR_PER_GBP * order_share(cls, delivered_orders, clicks)
    return round(bid, 4) if cls != "own_name" or delivered_orders and _num(delivered_orders) >= MIN_ORDERS_TO_RISE else round(bid, 2)


def paid_reasons(lot: dict, page_gate_ok: bool, price_volatile: bool, suppliers) -> list[str]:
    """Why a lot may NOT be paid for (empty = eligible). lot: margin_gbp, lot_total_gbp, supplier_stock, moq."""
    out: list[str] = []
    m, lot_total = _num(lot.get("margin_gbp")), _num(lot.get("lot_total_gbp"))
    stock, moq = _num(lot.get("supplier_stock")), _num(lot.get("moq"))
    if m is None or m < MIN_MARGIN_GBP:
        out.append("margin under GBP 100 a lot")
    if m is None or lot_total is None or lot_total <= 0 or m / lot_total * 100 < MIN_MARGIN_PCT:
        out.append("margin under 6% of the lot")
    if stock is None or moq is None or moq <= 0 or stock < MIN_STOCK_LOTS * moq:
        out.append("supplier stock under 2 lots")
    if price_volatile is not False:
        out.append("price volatile or unknown")
    s = _num(suppliers)
    if s is None or s < MIN_SUPPLIERS:
        out.append("fewer than 2 suppliers or unknown")
    if page_gate_ok is not True:
        out.append("page gate not passed")
    return out


def load_paid_eligibility(top_csv, risky_csv) -> dict:
    """{store_id: lot} for lots that pass the margin and stock tests in Pricing's top-demand file AND are absent from its risky file (which lists every
    lot that is thin, volatile, single-supplier or low-stock, with the reason). A missing or unreadable file yields {} (nothing paid, fail closed)."""
    try:
        with open(top_csv, encoding="utf-8", newline="") as f:
            td = csv.DictReader(f)
            need = {"store_id", "moq", "lot_total_inc_vat_gbp", "margin_per_moq_order_gbp", "supplier_stock"}
            if not need <= set(td.fieldnames or []):
                return {}
            top = list(td)
        with open(risky_csv, encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            if "store_id" not in (rd.fieldnames or []):
                return {}   # a risky file without its store_id column is not a risky list: fail closed
            risky = {str(r.get("store_id", "")).strip() for r in rd}
    except (OSError, UnicodeDecodeError, csv.Error):
        return {}
    out = {}
    for r in top:
        sid = str(r.get("store_id", "")).strip()
        if not sid or sid in risky:
            continue
        lot = {"margin_gbp": r.get("margin_per_moq_order_gbp"), "lot_total_gbp": r.get("lot_total_inc_vat_gbp"),
               "supplier_stock": r.get("supplier_stock"), "moq": r.get("moq")}
        if not paid_reasons(lot, True, False, MIN_SUPPLIERS):
            out[sid] = lot
    return out


def class_stats(orders, perf, now) -> dict:
    """{class: {delivered_orders, clicks}} for the rise gate: delivered, paid, click-tied, not reversed orders (each order id and click id once) and the
    clicks Google reports for the class campaigns. read_perf_checked() keys rows by integer store id, so own name is key 0 (str "0" also accepted); returning
    visitors and Shopping have no campaign and no google_perf row yet (the reader would reject such a key), so their clicks are 0 and their bids STAY at the
    start share however many orders they have: fail safe until their campaigns and rows exist. A row may carry its own "class"."""
    import euro_ledger as el
    out = {c: {"delivered_orders": 0, "clicks": 0} for c in START_SHARE}
    seen_o, seen_c = set(), set()
    for r in orders if isinstance(orders, list) else []:
        if not isinstance(r, dict):
            continue
        oid, click, cls = r.get("order_id"), str(r.get("click_id") or "").strip(), r.get("ad_class")
        if cls not in out or not isinstance(oid, str) or oid in seen_o or not click or click in seen_c or r.get("reversed_utc"):
            continue
        seen_o.add(oid)
        seen_c.add(click)
        paid, delivered = el._when(r.get("paid_utc")), el._when(r.get("delivered_utc"))
        if paid is not None and delivered is not None and paid <= now and delivered <= now:
            out[cls]["delivered_orders"] += 1
    for key, p in (perf or {}).items():
        cls = {"0": "own_name"}.get(str(key), (p or {}).get("class") or str(key))
        c = _num((p or {}).get("clicks"))
        if cls in out and c is not None and c >= 0:
            out[cls]["clicks"] += c
    return out


def keyword_allowed(term: str, brand_terms) -> bool:
    """Only an exact own-brand term may be built as a keyword: no part number, bulk, wholesale or generic phrase."""
    t = " ".join(str(term or "").lower().replace("[", "").replace("]", "").replace('"', "").split())
    return bool(t) and t in {" ".join(str(b).lower().split()) for b in (brand_terms or [])}
