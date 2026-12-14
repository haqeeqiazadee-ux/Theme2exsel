#!/usr/bin/env python3
"""Set Prices check stage (run as `python set_prices.py check [--execute --stamp <backup>]`). Split from set_prices.py for size.

After MOQ.gs and moq_sync have run, every product whose LATEST Set Prices write (apply or check --execute, across all receipts) priced it is
re-verified with current data: the sheet's authoritative MOQ, current FMS offers and Amazon price (set_prices_sources.load_inputs), and a
fresh store read including its MOQ meta (ff_moq, _wcmmq_min_qty).
  wait     MOQ.gs has not run on the row yet
  none     the price is within the Amazon ceiling (sp.UNDERCUT; 0 in optimise mode = never above Amazon) at the MOQ, delivery per unit
           included, and still clears the never-lose floor (pricing_engine.floor_ok) on today's cost
  reprice  the ceiling breaks: price down to it with a fresh Amazon price, the floor still met, the stock from a current offer
  hold     MOQ.gs says not OK, no current offer covers the MOQ, no DHL quote, no fresh Amazon price to re-price with, no margin left, or the
           store's own MOQ is not synced AND the rule breaks at the store's MOQ
A store MOQ that is missing or below the sheet MOQ is always reported ('store MOQ not synced'). --execute writes holds and re-prices (store,
then sheet) behind a verified backup; it never writes a stock figure that did not come from today's inputs.
Tiered Price Table rules (sp.TIER_RULE_KEYS) on an active product are kept only when they are exactly the Set Prices volume ladder last
applied and every break still clears the never-lose floor on today's cost and a DHL quote at its quantity (pricing v4, 2026-11-23); any
other tier rule is flagged ('tier_rules') and counts as an action: --execute empties them (every hold/re-price write does; any other
product gets a clear-only write, price and stock untouched, no sheet change). The Netherlands price (sp.META_NL_PRICE_EX) is kept only when
it is the one last applied and still clears the floor at the store MOQ on today's cost and a DHL quote to the NL, under the Amazon.de
ceiling it was applied against; otherwise it is flagged ('nl_price') and cleared the same way. Role-based tier rules are flagged
('role_tier_rules') for a person to remove; Set Prices never writes them.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import moq_sync
import set_prices as sp
import set_prices_quotes
import supplier_api_offers

# 2026-12-02: the check proves every active Set Prices listing (18 on 13 Nov, 446 after the 27 Nov T0T2 lanes), each with live DHL quotes
# at every quantity tier, one product after another: it ran past moq_daily's 3000 s step timeout on every run since 27 Nov.
RECENT_WRITE_HOURS = 24   # a listing whose price or stock was written in this window is ALWAYS proved by the pass (no budget cuts it)
# Measured 2026-12-02 (read-only, through the UK proxy): the check proves every active Set Prices listing (445) and needs 3,104 DHL quotes;
# a quote the site engine has not cached costs 4.4-6 s, a WordPress boot 4.1 s per call, so it ran one call after another past moq_daily's
# 3000 s step timeout. set_prices_quotes asks in parallel and keeps a 24 h cache file (a second pass or a killed pass never re-asks).
LOOP_BUDGET_S = 1500      # the dry pass starts no further ROTATION quote call once its quote phase has run this long (mandatory rows are never cut)
ROTATION_MIN_ROWS = 20    # ...but always fetches at least this many rotation listings, so the rotation cannot starve however many are mandatory
STORE_FIELDS = "id,sku,regular_price,sale_price,manage_stock,stock_quantity,weight,dimensions,global_unique_id,meta_data"
STORE_BATCH = 100         # products per store read (include=<ids>): 5 reads instead of one per SKU (339 s measured)
SKIP_FILE = "check_skip_ids.json"          # {"ids": [store ids], "why": ...}: listings the daily check never prices or re-prices (R20, 2026-12-02)
ROTATION_FILE = "rotation_check.json"     # SKU -> the last UTC day a check proved it: the durable re-check order
ENFORCED = ("ok", "provisional_duty")  # MOQ statuses moq_sync enforces on the store (see moq_sync.SET_PRICES_DUTY_ONLY)
RECEIPT_GLOBS = ("apply_receipt_*.json", "check_receipt_*.json")


# ---------------------------------------------------------------- pure: which products ----

def receipt_stamp(path: Path) -> str:
    return path.stem.rsplit("_", 1)[-1]


def plan_integrity(plan: dict[str, Any], applied_at: datetime) -> list[str]:
    """A plan a legacy receipt points at must be a Set Prices plan, unedited, and made at most 24 h before it was applied."""
    problems = [p for p in sp.plan_problems(plan, applied_at, plan.get("feed_sha256")) if p != "feed changed since the plan"]
    try:
        made = datetime.strptime(plan["created_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if made > applied_at + timedelta(minutes=5):
            problems.append("plan is newer than its apply")
    except (KeyError, ValueError):
        pass
    return problems


def receipt_rows(receipt: dict[str, Any], stamp: str, read_plan: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """The rows a receipt wrote. New receipts carry them; a legacy apply receipt is resolved through its plan, validated first."""
    if receipt.get("refused") or receipt.get("read_back_failures"):
        return [], [f"{stamp}: receipt did not write cleanly"]
    if isinstance(receipt.get("rows"), list):
        return receipt["rows"], []
    if not receipt.get("plan"):
        return [], [f"{stamp}: receipt names no rows or plan"]
    applied_at = datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    plan = read_plan(receipt["plan"])
    problems = plan_integrity(plan, applied_at) if plan else ["plan unreadable"]
    if problems:
        return [], [f"{stamp}: {p}" for p in problems]
    return [r for r in plan["rows"] if r.get("store_id")], []


def active_rows(receipts: list[tuple[str, dict[str, Any]]], read_plan: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """Every product whose latest Set Prices write (in stamp order, across all apply and check receipts) priced it."""
    latest: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for stamp, receipt in sorted(receipts, key=lambda pair: pair[0]):
        rows, why = receipt_rows(receipt, stamp, read_plan)
        problems += why
        for row in rows:
            latest[moq_sync.norm_sku(row.get("sku"))] = row
    return [r for r in latest.values() if r.get("verdict") == "price"], problems


def latest_write_stamps(receipts: list[tuple[str, dict[str, Any]]], read_plan: Any) -> dict[str, str]:
    """SKU -> the stamp of its latest Set Prices write (the same walk as active_rows)."""
    stamps: dict[str, str] = {}
    for stamp, receipt in sorted(receipts, key=lambda pair: pair[0]):
        for row in receipt_rows(receipt, stamp, read_plan)[0]:
            stamps[moq_sync.norm_sku(row.get("sku"))] = stamp
    return stamps


def stamp_age_hours(stamp: str | None, now: datetime) -> float:
    try:
        return (now - datetime.strptime(str(stamp), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)).total_seconds() / 3600
    except ValueError:
        return float("inf")   # unknown age: always re-proved


def plan_rows(rows: list[dict[str, Any]], stamps: dict[str, str], last_checked: dict[str, str],
              now: datetime) -> tuple[list[dict[str, Any]], int]:
    """The rows the daily check proves, in order, and how many of them are MANDATORY (they come first).
    Mandatory: every listing whose price or stock was written in the last RECENT_WRITE_HOURS, or since its last check day: the check
    verifies each write, whichever lane made it, and no budget cuts it. The rest rotate, the oldest proof first, a proof being the
    product's latest write or its last check day before today, whichever is newer (unknown: first). A check moves the product to the
    back, so every non-mandatory product is reached within ceil(its count / rotation capacity) days (Codex W5-02).
    A product with NO check record and a write older than RECENT_WRITE_HOURS is the pre-rotation backlog (the 446 listings the check never
    finished on 27 Nov - 1 Dec): it is not a missed write, so it is the rotation's first in line (unknown proof) and drains within the
    period instead of forcing one pass over the 3000 s step timeout. From its first check on, every later write is mandatory."""
    def key(row: dict[str, Any]) -> str:
        return moq_sync.norm_sku(row.get("sku"))

    def proof(row: dict[str, Any]) -> str:
        day = last_checked.get(key(row))
        return max(stamps.get(key(row)) or "", f"{day}T000000Z" if day else "")

    def written_unverified(row: dict[str, Any]) -> bool:
        stamp = stamps.get(key(row))
        if stamp is None:
            return False
        day = last_checked.get(key(row))
        return stamp_age_hours(stamp, now) < RECENT_WRITE_HOURS or bool(day and stamp[:8] > day)

    mandatory = sorted((r for r in rows if written_unverified(r)), key=proof)
    rotation = sorted((r for r in rows if not written_unverified(r)), key=proof)
    return mandatory + rotation, len(mandatory)


def skip_ids() -> set[int]:
    """The store ids the check must not price or re-price (Media360's confirmed wrong-identity listings: a price computed from another
    product's EAN is wrong). No file means none. A file that exists but cannot be read refuses the check: pricing a wrong-identity
    listing by accident is worse than one skipped daily check."""
    path = sp.OUT / SKIP_FILE
    if not path.exists():
        return set()
    try:
        ids = json.loads(path.read_text(encoding="utf-8"))["ids"]
        if not isinstance(ids, list) or not all(isinstance(i, int) and not isinstance(i, bool) or isinstance(i, str) and i.isdigit() for i in ids):
            raise ValueError("ids must be a list of store ids")   # a string like "199" would iterate as 1 and 9 and skip the wrong listings
        return {int(i) for i in ids}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"refused: {SKIP_FILE} is unreadable ({type(exc).__name__}); fix or remove it") from None


def last_checked_days(today: str) -> dict[str, str]:
    """SKU -> the last UTC day (YYYYMMDD) before today on which a check proved it (ROTATION_FILE). Today's entries are left out, so a
    second pass on the same day orders the products the same way."""
    days = read_json(sp.OUT / ROTATION_FILE) or {}
    return {str(k): str(v) for k, v in days.items() if str(v) < today}


def record_checked(checked: list[str], today: str, active: set[str]) -> None:
    """Mark the products this pass proved as checked today; products no longer active are dropped. Written atomically; a failure
    raises, so the check fails visibly instead of repeating the same products every day."""
    days = {k: v for k, v in (read_json(sp.OUT / ROTATION_FILE) or {}).items() if k in active}
    days.update({sku: today for sku in checked})
    sp.OUT.mkdir(parents=True, exist_ok=True)
    tmp = sp.OUT / (ROTATION_FILE + ".tmp")
    tmp.write_text(json.dumps(days, sort_keys=True), encoding="utf-8")
    os.replace(tmp, sp.OUT / ROTATION_FILE)


def todays_dry_plan(today: str) -> list[str] | None:
    """The SKUs today's latest dry pass proved, in its order; None when no dry pass ran today. --execute re-proves exactly these,
    so it never stops short of an action the dry pass reported (Codex W5-01)."""
    for path in sorted(sp.OUT.glob(f"check_{today}T*.json"), reverse=True):
        saved = read_json(path) or {}
        if saved.get("pass") == "dry":
            return [moq_sync.norm_sku(r.get("sku")) for r in saved.get("results") or []]
    return None


# ------------------------------------------------------------- pure: one product ----

def store_moq(product: dict[str, Any]) -> tuple[int | None, bool, bool]:
    """(the smaller of ff_moq and _wcmmq_min_qty, whether both are set, whether the product is enquiry only). An MOQ the min/max plugin
    does not enforce (_wcmmq_enable not "yes") counts as none: buyers can order 1 (Codex full QA R2 P1)."""
    meta = moq_sync.moq_current_meta(product)
    if str(meta.get("_wcmmq_enable") or "") != "yes":
        return None, False, meta.get("envision_enquiry_only") == "yes"
    values = [moq_sync.whole_moq(meta["ff_moq"]), moq_sync.whole_moq(meta["_wcmmq_min_qty"])]
    present = [v for v in values if v]
    return (min(present) if present else None), len(present) == 2, meta.get("envision_enquiry_only") == "yes"


def quantities_needed(product: dict[str, Any], sheet_moq: int | None, status: str) -> list[int]:
    """DHL quantities check_row needs: the sheet MOQ (when OK) and the store's own MOQ (1 when it has none and is purchasable)."""
    qtys = [sheet_moq] if sheet_moq and moq_sync.status_class(status) in ENFORCED else []
    q, both, enquiry = store_moq(product)
    if not (both and sheet_moq and q >= sheet_moq) and not (q is None and enquiry):
        qtys.append(q or 1)
    return sorted(set(qtys))


def floor_problem(pick: dict[str, Any], usable: list[dict[str, Any]], price_inc: Decimal, price_ex: Decimal | None, total: Decimal,
                  moq: int, cap: Decimal, ship: Decimal, proven: bool) -> str | None:
    """Why a price leaves too little at the MOQ on today's cost and delivery, or None. Every MOQ needs a margin above zero; a Set Prices
    (proven) MOQ also needs GBP 250 there, or 5% per unit when stock is short at the full Amazon cap (PR 249 R1/R2, founder 2026-11-19)."""
    margin = sp.unit_economics(pick["cost"], price_inc, total / moq, pick["basis"])["net_gp_unit"]
    if margin <= 0:
        return "no margin"
    shelf_ex = sp.shelf_prices(price_ex if price_ex is not None else sp.floor2(price_inc / (1 + sp.UK_VAT)), ship)[0]
    if not sp.pe.floor_ok(margin, moq, shelf_ex):   # founder 2026-11-22 never lose money: every MOQ, proven or not (Codex R1 P1)
        return f"less than {sp.pe.MIN_NET_PCT * 100:.0f}% net after handling and all costs"
    if not proven:
        return None
    short = sp.stock_short(sp.cap_bound_pairs(usable, cap))   # at the full Amazon cap, never a repriced price (Codex R1 P1)
    return sp.margin_rule_problem(margin, moq, shelf_ex, short)


def sheet_verdict(offers: list[dict[str, Any]], has_inputs: bool, moq: int | None, status: str, price_inc: Decimal,
                  amz: Decimal, amazon_fresh: bool, quotes: dict[int, Decimal | None], price_ex: Decimal | None = None,
                  proven: bool = False) -> dict[str, Any]:
    """price_ex (the price without shipping, when known) also checks the price the customer pays: shelf = price + shipping per piece,
    rounded as the store rounds it, must stay within the 10% line (Codex R1 P1: the allowance sum alone can miss it by a penny)."""
    if not str(status).strip():
        return {"action": "wait", "reason": "MOQ.gs has not run on this row yet"}
    if moq_sync.status_class(status) not in ENFORCED or not moq:
        return {"action": "hold", "reason": f"MOQ.gs: {status}"}
    if not has_inputs:
        return {"action": "hold", "reason": "no current inputs to verify stock and cost"}
    usable = [o for o in offers if not sp.offer_problem(o)]
    pick = next((o for o in usable if o["stock"] >= moq and sp.qty_fits(o, moq)), None)
    if pick is None:
        if any(o["stock"] >= moq for o in usable):   # Codex PR 297 R1 P1: stock is there, but not in whole packs / at the seller minimum
            return {"action": "hold", "reason": f"MOQ {moq} cannot be bought from the supplier in whole packs at its minimum order value"}
        return {"action": "hold", "reason": f"MOQ > stock ({moq} > {max((o['stock'] for o in usable), default=0)})"}
    total = quotes.get(moq)
    if total is None:
        return {"action": "hold", "reason": f"no DHL quote for {moq} units"}
    cap = amz * (1 - sp.UNDERCUT)
    allowance = sp.allowance_for(total, moq)
    base = {"allowance": str(allowance), "ship_unit_ex": str(sp.ship_unit_for(total, moq)), "offer": sp.offer_summary(pick, offers.index(pick) + 1),
            "stock": pick["stock"], "pick_cost": pick["cost"], "pick_location": sp.sheet_location(pick["basis"])}
    ship = sp.ship_unit_for(total, moq)
    if price_inc + allowance <= cap and (price_ex is None or sp.shelf_prices(price_ex, ship)[1] <= cap):
        # Codex certification R1 P1 (2026-11-20): the 10% line holding is not enough. Today's cost and delivery must still leave the
        # floor at the current price - a margin above zero, and for a Set Prices MOQ GBP 250, or 5% when stock is provably short.
        # A price cannot be raised above the line, so a broken floor is a hold.
        problem = floor_problem(pick, usable, price_inc, price_ex, total, moq, cap, ship, proven)
        if problem:
            return base | {"action": "hold", "reason": f"the current price on today's cost and delivery leaves {problem}"}
        return base | {"action": "none", "reason": "10% rule holds at the MOQ"}
    if not amazon_fresh:
        return base | {"action": "hold", "reason": "10% rule broken at the MOQ and no fresh Amazon price to re-price with"}
    price_ex, new_inc = sp.prices_for_cap(cap - allowance)
    while price_ex > 0 and sp.shelf_prices(price_ex, ship)[1] > cap:      # the price with shipping included stays within the line too
        price_ex -= sp.TWO
        new_inc = sp.round2(price_ex * (1 + sp.UK_VAT))
    margin = sp.unit_economics(pick["cost"], new_inc, total / moq, pick["basis"])["net_gp_unit"]
    problem = floor_problem(pick, usable, new_inc, price_ex, total, moq, cap, ship, proven)
    if problem:
        return base | {"action": "hold", "reason": f"repricing to the 10% rule leaves {problem}"}
    return base | {"action": "reprice", "price_ex": str(price_ex), "price_inc": str(new_inc), "margin_unit": str(sp.round2(margin)),
                   "supplier_gbp_visible": str(sp.round2(pick["cost"])), "supplier_location": sp.sheet_location(pick["basis"]),
                   "reason": "10% rule broken at the authoritative MOQ"}


def store_moq_verdict(product: dict[str, Any], sheet_moq: int | None, price_inc: Decimal, cap: Decimal, quotes: dict[int, Decimal | None],
                      pick: dict[str, Any] | None = None, shelf_ex: Decimal | None = None) -> dict[str, Any] | None:
    """None when the store's MOQ is synced. Else the note, and whether the price breaks at the store's own MOQ (1 when it has none):
    above the Amazon ceiling, or (Codex full QA P1) below the never-lose floor on the covering supplier's cost at that quantity."""
    q, both, enquiry = store_moq(product)
    if both and (sheet_moq is None or q >= sheet_moq):
        return None
    note = f"store MOQ not synced (store {q or 'none'}, sheet {sheet_moq or 'none'})"
    if q is None and enquiry:
        return {"note": note + "; enquiry only, not purchasable", "breaks": False}
    total = quotes.get(q or 1)
    if total is None:
        # Customers can buy at the store's MOQ, so a delivery we cannot price there is treated as a break (fail closed).
        return {"note": note + f"; no DHL quote at {q or 1}", "breaks": True, "store_moq_used": q or 1,
                "reason": f"store MOQ not synced and delivery at the store's MOQ ({q or 1}) has no DHL quote"}
    used = q or 1
    if price_inc + sp.allowance_for(total, used) > cap:
        return {"note": note, "breaks": True, "store_moq_used": used}
    if pick is None or shelf_ex is None:
        return {"note": note, "breaks": True, "store_moq_used": used,
                "reason": f"store MOQ not synced and no covering supplier offer to verify profit at the store's MOQ ({used})"}
    margin = sp.unit_economics(pick["cost"], price_inc, total / used, pick["basis"])["net_gp_unit"]
    if not sp.pe.floor_ok(margin, used, shelf_ex) or not sp.qty_fits(pick, used):
        return {"note": note, "breaks": True, "store_moq_used": used,
                "reason": f"store MOQ not synced and the current price is below the never-lose floor (or the supplier minimum) at the "
                          f"store's MOQ ({used})"}
    return {"note": note, "breaks": False, "store_moq_used": used}


def ladder_problem(row: dict[str, Any], product: dict[str, Any], usable: list[dict[str, Any]], quotes: dict[int, Decimal | None],
                   quotes_nl: dict[int, Decimal | None] | None = None) -> str | None:
    """None when the store's tier rules are exactly the ladder last applied (row['ladder']) and every break still clears the never-lose
    floor over its whole range (to its recorded range_top) on today's cost (the cheapest usable offer that can fill the top alone) and
    today's DHL totals at the range top, for the UK price and, when the store holds one, the NL price (Codex v4 R1 P1); else why not."""
    meta = product_meta(product)
    tiers = (row.get("ladder") or {}).get("tiers") or []
    expected = sp.ladder_meta(tiers)[0]["value"] if tiers else None
    if (not tiers or meta.get(sp.TIER_PERCENT_KEY) != expected or meta.get("_fixed_price_rules") not in (None, "", [], {})
            or meta.get(sp.TIER_TYPE_KEY) != "percentage"):
        return "tier rules on the store are not the Set Prices ladder: the basket would undercut the Set Prices price"
    store_ex, ship = base_price_ex(product), sp.dec(meta.get(sp.META_SHIP_UNIT))
    if store_ex is None or ship is None:
        return "the ladder's price parts are unknown"
    shelf_ex = sp.shelf_prices(store_ex, ship)[0]
    nl_price, nl_ship = sp.dec(meta.get(sp.META_NL_PRICE_EX)), sp.dec(meta.get(sp.META_NL_SHIP_UNIT))
    for t in tiers:
        qk, delta = int(t["qty"]), Decimal(str(t["discount"]))
        top = int(t.get("range_top") or 0)
        if top < qk:
            return f"the ladder break at {qk} has no proven range"
        pick = next((o for o in usable if o["stock"] >= top and sp.qty_fits(o, qk)), None)
        total = quotes.get(top)
        if pick is None or total is None:
            return f"the ladder break at {qk} cannot be verified today up to {top} (no covering offer or no DHL quote)"
        goods = store_ex - delta * shelf_ex
        econ = sp.unit_economics(pick["cost"], sp.round2(goods * (1 + sp.UK_VAT)), total / qk, pick["basis"])
        if goods <= 0 or not sp.pe.floor_ok(econ["net_gp_unit"], qk, shelf_ex * (1 - delta)):
            return f"the ladder break at {qk} ({delta * 100}% off) is below the never-lose floor on today's cost"
        if nl_price is not None and nl_ship is not None:
            eu = next((o for o in usable if o["basis"].get("location") == "EU" and not o["basis"].get("rule") and o["stock"] >= top
                       and sp.qty_fits(o, qk)), None)
            total_nl = (quotes_nl or {}).get(top)
            if eu is None or total_nl is None:
                return f"the ladder break at {qk} cannot be verified today for the NL price up to {top}"
            n_shelf = nl_price + nl_ship
            n_goods = nl_price - delta * n_shelf
            if n_goods <= 0 or not sp.pe.floor_ok(sp.pe.nl_unit_net(eu["cost"] * eu["basis"]["factor"], n_goods, total_nl / qk), qk,
                                                  n_shelf * (1 - delta)):
                return f"the ladder break at {qk} ({delta * 100}% off) is below the never-lose floor for the NL price on today's cost"
    return None


def store_range(product: dict[str, Any]) -> tuple[int | None, int | None]:
    """(the enforced store MOQ, the top of the base price's range): the first ladder break - 1 when the store holds a ladder, else the
    per-order maximum, else the published stock, else 10 x MOQ. Every order quantity in [MOQ, top] pays the base price."""
    q = live_orderable_low(product)   # Codex full QA R3: an MOQ the plugin does not enforce serves every quantity from 1
    if not q:
        return None, None
    meta = product_meta(product)
    rules = meta.get(sp.TIER_PERCENT_KEY)
    breaks = sorted(int(k) for k in rules) if isinstance(rules, dict) and rules else []
    maximum = moq_sync.whole_moq(str(meta.get(sp.MAX_ORDER_KEY) or ""))
    stock = product.get("stock_quantity") if product.get("manage_stock") else None
    top = maximum or (int(stock) if isinstance(stock, int) and stock >= q else None) or sp.STOCK_CAP_MOQS * q
    if breaks:
        top = min(top, breaks[0] - 1)
    return q, max(q, top)


def range_tops(product: dict[str, Any]) -> list[int]:
    q, top = store_range(product)
    return [b for _a, b in sp.quantity_segments(q, top)] if q else []


def prove_supplied_range(lo: int, hi: int, usable: list[dict[str, Any]], quotes: dict[int, Decimal | None], price_inc: Decimal,
                         shelf_ex: Decimal) -> int:
    """Codex full QA R5-BIZ-01: the largest Q in [lo, hi] such that every order quantity in [lo, Q] clears the never-lose floor on the cost
    of a supplier that can actually fill it. Each segment [a, b] (sp.quantity_segments) is judged on the cheapest usable offer holding at
    least b units and buyable at a (an order of q is filled by the cheapest offer with stock >= q, whose cost only rises with q, so b is the
    segment's dearest quantity), with the DHL total at b over a and handling over a as in sp.prove_range. No such offer or no quote stops
    the proof there (fail closed). lo - 1 when not even lo is proven."""
    proven = lo - 1
    for a, b in sp.quantity_segments(lo, hi):
        offer = next((o for o in usable if o["stock"] >= b and sp.qty_fits(o, a)), None)
        total = quotes.get(b)
        if offer is None or total is None:
            break
        net = sp.unit_economics(offer["cost"], price_inc, total / a, offer["basis"])["net_gp_unit"]
        if not sp.pe.floor_ok(net, a, shelf_ex):
            break
        proven = b
    return proven


def base_range_problem(product: dict[str, Any], usable: list[dict[str, Any]], quotes: dict[int, Decimal | None]) -> str | None:
    """Codex full QA BIZ-01: the live base price clears the floor for every order quantity it serves (store MOQ to the first break - 1 /
    the maximum), on today's DHL totals at the segment tops and the cost of a supplier that can fill each quantity (R5-BIZ-01); else why not."""
    q, top = store_range(product)
    store_ex, ship = base_price_ex(product), sp.dec(product_meta(product).get(sp.META_SHIP_UNIT))
    if not q or store_ex is None or ship is None:
        return None
    if not any(o["stock"] >= q and sp.qty_fits(o, q) for o in usable):   # stock is synced hourly
        return f"no supplier offer covers the store MOQ {q} today"
    price_inc = sp.round2(store_ex * (1 + sp.UK_VAT))
    got = prove_supplied_range(q, top, usable, quotes, price_inc, sp.shelf_prices(store_ex, ship)[0])
    return None if got >= top else f"the current price is proven only up to {got} units of the {q}-{top} it serves (today's delivery)"


def nl_problem(row: dict[str, Any], product: dict[str, Any], usable: list[dict[str, Any]], quotes_nl: dict[int, Decimal | None],
               fresh: dict[str, Any] | None = None) -> str | None:
    """None when the store's NL price is the one last applied and still clears the floor at the store MOQ on today's EU cost and today's
    DHL quote to the NL, under the Amazon.de ceiling it was applied against; else why not."""
    meta = product_meta(product)
    nl = row.get("nl") or {}
    price, ship = sp.dec(meta.get(sp.META_NL_PRICE_EX)), sp.dec(meta.get(sp.META_NL_SHIP_UNIT))
    if nl.get("verdict") != "price" or price != sp.dec(nl.get("price_ex")) or ship != sp.dec(nl.get("ship_unit_ex")):
        return "the NL price on the store is not the one Set Prices last applied"
    q, both, _enquiry = store_moq(product)
    if not (q and both):
        return "the NL price needs an enforced store MOQ"
    pick = next((o for o in usable if o["basis"].get("location") == "EU" and not o["basis"].get("rule") and o["stock"] >= q
                 and sp.qty_fits(o, q)), None)
    total = quotes_nl.get(q)
    if pick is None or total is None:
        return f"the NL price cannot be verified today at the store MOQ {q} (no EU offer covering it or no DHL quote to the NL)"
    shelf_ex = price + ship
    de = (fresh or {}).get("amazon_de")   # Codex full QA BIZ-03: today's saved Amazon.de price, never the one applied
    fx = sp.eur_gbp(fresh or {}, pick)
    if sp.amazon_de_problem(de) or fx is None:
        return "no current Amazon.de price to verify the NL price against"
    if sp.round2(shelf_ex * (1 + sp.pe.NL_VAT)) > sp.round2(sp.pe.amazon_nl_inc(sp.dec(de["price_inc_vat"]) * fx)):
        return "the NL shelf price is above today's Amazon.de ceiling"
    _q, top = store_range(product)
    got, _proof = sp.prove_range(q, top, lambda qs: {x: quotes_nl.get(x) for x in qs},
                                 lambda f: sp.pe.nl_unit_net(pick["cost"] * pick["basis"]["factor"], price, f), shelf_ex)
    if got < top:
        return f"the NL price is below the never-lose floor for orders up to {top} on today's cost (proven to {got})"
    return None


def tier_flags(product: dict[str, Any], row: dict[str, Any] | None = None, usable: list[dict[str, Any]] | None = None,
               quotes: dict[int, Decimal | None] | None = None, quotes_nl: dict[int, Decimal | None] | None = None,
               fresh: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tier discounts and the NL price on the store product: the plugin's product rules unless they are the verified Set Prices ladder,
    an unverified NL price (both cleared by --execute), and role-based tier copies (reported only)."""
    flags: dict[str, Any] = {}
    notes = []
    if tiers := sp.tier_rules_present(product):
        why = ladder_problem(row or {}, product, usable or [], quotes or {}, quotes_nl or {})
        if why:
            flags["tier_rules"] = tiers
            notes.append(f"tier rules on the store ({', '.join(tiers)}): {why}")
            rules = product_meta(product).get(sp.TIER_PERCENT_KEY)
            breaks = sorted(int(k) for k in rules) if isinstance(rules, dict) and rules else []
            if breaks:   # Codex full QA R2-BIZ-02: the base price is proven only below the first break
                flags["clear_max_order_qty"] = max(1, breaks[0] - 1)
        else:
            flags["ladder_verified"] = True
    if sp.dec(product_meta(product).get(sp.META_NL_PRICE_EX)) is not None:
        why = nl_problem(row or {}, product, usable or [], quotes_nl or {}, fresh)
        if why:
            flags["nl_price"] = True
            notes.append(why)
        else:
            flags["nl_verified"] = True
    if roles := sp.role_tier_rules_present(product):
        flags["role_tier_rules"] = roles
        notes.append(f"role-based tier rules on the store ({', '.join(roles)}): not cleared by Set Prices, remove them in the plugin")
    return flags | ({"notes": notes} if notes else {})


def tier_clears(results: list[dict[str, Any]]) -> list[int]:
    """Store ids that need a clear-only write (tier rules and the NL price): an unverified ladder or NL price found and no hold or re-price
    write (which clears both anyway) planned."""
    return sorted(int(r["store_id"]) for r in results if (r.get("tier_rules") or r.get("nl_price")) and r["action"] not in ("hold", "reprice"))


def product_meta(product: dict[str, Any]) -> dict[str, Any]:
    return {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}


def base_price_ex(product: dict[str, Any]) -> Decimal | None:
    """The Set Prices price ex VAT without shipping. The store's regular_price includes shipping per piece (founder 2026-11-11), so the
    part without it comes from ff_price_ex_ship; a product priced before that change holds the price without shipping in regular_price."""
    shelf = sp.dec(product.get("regular_price"))
    if not shelf:
        return None
    meta = product_meta(product)
    return sp.dec(meta.get(sp.META_PRICE_EX_SHIP)) if sp.dec(meta.get(sp.META_SHIP_UNIT)) is not None else shelf


def fetch_store_by_ids(session: Any, api: str, ids: list[int]) -> dict[int, dict[str, Any]]:
    """The store's products by id, STORE_BATCH per read (the same fields as set_prices.fetch_store_by_sku, whatever their status)."""
    unique = sorted(set(ids))
    out: dict[int, dict[str, Any]] = {}
    for start in range(0, len(unique), STORE_BATCH):
        resp = session.get(f"{api}/products", params={"include": ",".join(str(i) for i in unique[start:start + STORE_BATCH]),
                                                       "per_page": STORE_BATCH, "status": "any", "_fields": STORE_FIELDS}, timeout=120)
        resp.raise_for_status()
        out.update({int(p["id"]): p for p in resp.json()})
    return out


def row_inputs(row: dict[str, Any], by_sku: dict[str, tuple[str, str]], sp_moqs: dict[int, Any]) -> tuple[str, str, bool]:
    """(MOQ text, MOQ status, whether the MOQ is Set Prices' own proven one): Set Prices' own MOQ beats the MOQ tab's."""
    moq_raw, status = by_sku.get(moq_sync.norm_sku(row["sku"]), ("", ""))
    proven = int(row["store_id"]) in sp_moqs
    if proven:
        moq_raw, status = str(sp_moqs[int(row["store_id"])]), moq_sync.SET_PRICES_STATUS_TEXT
    return moq_raw, status, proven


def row_quote_plan(row: dict[str, Any], product: dict[str, Any], moq_raw: str, status: str, proven: bool) -> dict[str, Any]:
    """The DHL quotes one listing's check needs: 'gb' (UK reference postcode) and 'nl' (the NL price's destination), each a QuoteRequest or None."""
    need = quantities_needed(product, moq_sync.whole_moq(moq_raw), status)
    tops = {int(t["range_top"]) for t in (row.get("ladder") or {}).get("tiers") or [] if t.get("range_top")} if sp.tier_rules_present(product) else set()
    tops |= set(range_tops(product))
    sheet_q = moq_sync.whole_moq(moq_raw)
    if sheet_q:   # a re-price is proven over [MOQ, published stock cap]: its segment tops (R2-BIZ-01)
        tops |= {b for _a, b in sp.quantity_segments(sheet_q, sp.STOCK_CAP_MOQS * sheet_q)}
        low = proof_low({"moq_proven": proven}, product, sheet_q)   # R3-BIZ-01: from the lowest quantity orderable after the write
        if low < sheet_q:
            tops |= {b for _a, b in sp.quantity_segments(low, sp.STOCK_CAP_MOQS * sheet_q)}
    need = sorted(set(need) | tops)
    value = base_price_ex(product) or sp.dec(row.get("price_ex")) or Decimal(0)   # the goods' value, without shipping
    shape = set_prices_quotes.product_shape(product)
    pid = int(row["store_id"])
    store_q = store_moq(product)[0]
    nl_on = sp.dec(product_meta(product).get(sp.META_NL_PRICE_EX)) is not None and store_q
    gb = set_prices_quotes.QuoteRequest(pid, value, tuple(need), shape) if need else None
    nl = (set_prices_quotes.QuoteRequest(pid, value, tuple(sorted({store_q} | tops)), shape,
                                         (sp.NL_DESTINATION["country"], sp.NL_DESTINATION["postcode"])) if nl_on else None)
    return {"gb": gb, "nl": nl, "requests": [r for r in (gb, nl) if r is not None]}


def check_row(row: dict[str, Any], fresh: dict[str, Any] | None, sheet_moq_raw: str, status: str, product: dict[str, Any],
              quotes: dict[int, Decimal | None], proven: bool = False, quotes_nl: dict[int, Decimal | None] | None = None) -> dict[str, Any]:
    """Re-verify one active product. Pure. action: none / wait / hold / reprice; 'stock' only ever from current inputs.
    proven: the MOQ is Set Prices' own proven MOQ (not the MOQ tab's); only then may a reprice receipt carry it forward (PR 249 R2)."""
    out: dict[str, Any] = {"sku": row["sku"], "ean13": row.get("ean13"), "store_id": row["store_id"], "moq": sheet_moq_raw, "status": status,
                           "moq_proven": proven, "notes": []}
    today = [o for o in (sp.candidate_offers(fresh) if fresh else []) if not sp.offer_problem(o)]
    out |= tier_flags(product, row, today, quotes, quotes_nl, fresh)
    store_ex = base_price_ex(product)
    if not store_ex:
        return out | {"action": "none", "reason": "the store holds no price (already held)"}
    if str(product.get("sale_price") or "").strip():   # Codex full QA P1: buyers pay the sale price, which nothing here verifies
        return out | {"action": "hold", "reason": "a sale price is live on the store (not a Set Prices price)"}
    ship_meta = sp.dec(product_meta(product).get(sp.META_SHIP_UNIT))
    if ship_meta is not None and sp.dec(product.get("regular_price")) != sp.shelf_prices(store_ex, ship_meta)[0]:
        # Codex full QA R2 P1: buyers pay regular_price, so the parts this check judges must add up to it (as keep_check requires)
        return out | {"action": "hold", "reason": "the live shelf price does not match its recorded parts"}
    price_inc = sp.round2(store_ex * (1 + sp.UK_VAT))
    out["price_ex_held"] = str(store_ex)
    amazon = (fresh or {}).get("amazon")
    fresh_ok = sp.amazon_problem(amazon) is None
    amz = sp.dec(amazon["price_inc_vat"]) if fresh_ok else sp.dec(row.get("amazon_inc"))
    offers = sp.candidate_offers(fresh) if fresh else []
    usable = [o for o in offers if not sp.offer_problem(o)]
    out |= {"price_inc": str(price_inc), "amazon_inc": str(amz), "amazon_basis": "current" if fresh_ok else "as applied",
            "stock": usable[0]["stock"] if usable else None}
    moq = moq_sync.whole_moq(sheet_moq_raw)
    verdict = sheet_verdict(offers, fresh is not None, moq, status, price_inc, amz, fresh_ok, quotes, price_ex=store_ex, proven=proven)
    out |= verdict
    if out["action"] == "hold":
        return out
    meta = moq_sync.moq_current_meta(product)
    store_qs = [q for q in (moq_sync.whole_moq(meta["ff_moq"]), moq_sync.whole_moq(meta["_wcmmq_min_qty"])) if q]
    pick = next((o for o in usable if moq and o["stock"] >= moq and sp.qty_fits(o, moq)), None)
    bad = [q for q in store_qs if pick is not None and not sp.qty_fits(pick, int(q))]
    store_q = bad[0] if bad else None
    if store_q:
        # Codex PR 297 R2 P1: the quantity buyers can actually order is the store's; it too must be whole packs at the seller minimum
        return out | {"action": "hold", "reason": f"store MOQ {store_q} cannot be bought from the supplier in whole packs at its minimum order value"}
    if out["action"] == "none" and sp.dec(product_meta(product).get(sp.META_SHIP_UNIT)) != sp.dec(out.get("ship_unit_ex")):
        # same price, new shipping per piece (a DHL rate change, or a product priced before shipping was included)
        out |= {"action": "reprice", "price_ex": str(store_ex), "price_inc": str(price_inc), "reason": "shipping per piece refreshed",
                "supplier_gbp_visible": str(sp.round2(verdict["pick_cost"])), "supplier_location": verdict["pick_location"]}
    effective = sp.dec(out["price_inc"]) if out["action"] == "reprice" else price_inc
    eff_ex = sp.dec(out["price_ex"]) if out["action"] == "reprice" and out.get("price_ex") else store_ex
    shelf_ex = sp.shelf_prices(eff_ex, sp.dec(out.get("ship_unit_ex")) or Decimal(0))[0]
    sync = store_moq_verdict(product, moq, effective, amz * (1 - sp.UNDERCUT), quotes, pick, shelf_ex)
    if sync:
        out["store_moq_not_synced"] = True
        out["notes"].append(sync["note"])
        if sync["breaks"]:
            out |= {"action": "hold", "reason": sync.get("reason") or f"store MOQ not synced and the 10% rule breaks at the store's MOQ ({sync['store_moq_used']})"}
    if out["action"] == "none":   # Codex full QA BIZ-01: every quantity the live price serves, on today's delivery
        why = base_range_problem(product, usable, quotes)
        if why:
            out |= {"action": "hold", "reason": why}
    if out["action"] == "reprice":   # Codex full QA R2-BIZ-01: the new price, over every quantity it will serve (no ladder: cleared)
        why = reprice_range(out, usable, quotes, product)
        if why:
            out |= {"action": "hold", "reason": why}
    return out


def live_orderable_low(product: dict[str, Any]) -> int | None:
    """The smallest quantity buyers can order on the store as it stands: its MOQ when the min/max plugin enforces both MOQ fields, else 1;
    None only for an enquiry-only product with no MOQ (not purchasable)."""
    q, both, enquiry = store_moq(product)
    if q and both:
        return q
    return None if q is None and enquiry else 1


def proof_low(out: dict[str, Any], product: dict[str, Any] | None, q: int) -> int:
    """Codex full QA R3-BIZ-01: the lowest quantity orderable AFTER the re-price write. A proven MOQ is written with the price (that MOQ);
    otherwise the store keeps its own MOQ, so the proof starts at the smaller of the sheet MOQ and the live orderable minimum."""
    if out.get("moq_proven") or product is None:
        return q
    live = live_orderable_low(product)
    return q if live is None else min(q, live)


def reprice_range(out: dict[str, Any], usable: list[dict[str, Any]], quotes: dict[int, Decimal | None],
                  product: dict[str, Any] | None = None) -> str | None:
    """Prove a daily re-price over [lowest quantity orderable after the write, published stock cap] on today's totals and set
    out['max_order_qty'] to the proven top; None, or why it cannot be priced at all (not proven even at its lowest quantity)."""
    q = moq_sync.whole_moq(str(out.get("moq") or ""))
    price_ex, ship = sp.dec(out.get("price_ex")), sp.dec(out.get("ship_unit_ex"))
    if not q or price_ex is None or ship is None:
        return "the re-price has no MOQ or price parts to prove"
    low = proof_low(out, product, q)
    pick = next((o for o in usable if o["stock"] >= low and sp.qty_fits(o, low)), None)
    if pick is None:
        return f"no supplier offer covers {low} units (the lowest quantity buyers can order) today"
    top = max(q, min(int(out.get("stock") or pick["stock"]), sp.STOCK_CAP_MOQS * q))
    price_inc = sp.round2(price_ex * (1 + sp.UK_VAT))
    got = prove_supplied_range(low, top, usable, quotes, price_inc, sp.shelf_prices(price_ex, ship)[0])   # R5-BIZ-01: per-band supplier
    if got < low:
        return f"the re-price is below the never-lose floor at {low} units (the lowest quantity buyers can order) on today's delivery"
    out["proof_low"] = low
    out["max_order_qty"] = got
    return None


def write_rows(results: list[dict[str, Any]], active: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows --execute writes: holds (price cleared) and re-prices, each with today's stock (omitted when unknown)."""
    rows = []
    for res in results:
        if res["action"] not in ("hold", "reprice"):
            continue
        base = active[int(res["store_id"])]
        row = {"sku": base["sku"], "ean13": base.get("ean13"), "store_id": base["store_id"], "stock": res.get("stock"), "amazon_inc": res.get("amazon_inc"),
               "verdict": "price" if res["action"] == "reprice" else "hold", "price_ex": res.get("price_ex"), "price_inc": res.get("price_inc"),
               "ship_unit_ex": res.get("ship_unit_ex")}
        if res["action"] == "reprice":
            row |= {"supplier_gbp_visible": res["supplier_gbp_visible"], "supplier_location": res["supplier_location"],
                    "max_order_qty": res.get("max_order_qty")}
            parts = (sp.dec(res.get("price_ex")), sp.dec(res.get("ship_unit_ex")))
            if None not in parts:
                row["shelf_ex"], row["shelf_inc"] = (str(v) for v in sp.shelf_prices(*parts))
            if res.get("moq_proven"):   # carry only a Set Prices proof forward; a MOQ tab quantity never becomes one (PR 249 R2 P1)
                row["moq"] = moq_sync.whole_moq(res.get("moq") or "")
                row["moq_proven"] = True   # Codex full QA R4-BIZ-01: execute writes the MOQ with the price only on this flag (proof_low relies on it)
            else:   # still cap the published stock at 10 x the MOQ the price was checked at (founder 2026-11-14); not carried as proof
                row["cap_moq"] = moq_sync.whole_moq(res.get("moq") or "")
        rows.append(row)
    return rows


# --------------------------------------------------------------------- outside ----

def read_json(path: str | Path) -> dict[str, Any] | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_receipts() -> list[tuple[str, dict[str, Any]]]:
    paths = [p for pattern in RECEIPT_GLOBS for p in sp.OUT.glob(pattern)]
    return [(receipt_stamp(p), r) for p in paths if (r := read_json(p))]


def sheet_moqs() -> dict[str, tuple[str, str]]:
    values = moq_sync.moq_read_tab()
    index, _ = sp.sheet_header_plan(values[0])
    out: dict[str, tuple[str, str]] = {}
    for line in values[1:]:
        cell = lambda name: str(line[index[name]]).strip() if name in index and index[name] < len(line) else ""  # noqa: B023, E731
        out.setdefault(moq_sync.norm_sku(cell("SKU")), (cell("Minimum Order Quantity"), cell("MOQ Status")))
    return out


def run_check(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    factor_problem = sp.real_price_factor_problem()   # founder 2026-11-23: the compulsory real-price factor is compulsory
    if factor_problem:
        return {"step": "set_prices_check", "refused": [factor_problem]}, 2
    moq_sync.moq_load_env()
    receipts = load_receipts()
    rows, problems = active_rows(receipts, read_json)
    skip = skip_ids()   # reported in the receipt, never dropped silently
    skipped = [{"sku": r.get("sku"), "store_id": r.get("store_id")} for r in rows if int(r.get("store_id") or 0) in skip]
    rows = [r for r in rows if int(r.get("store_id") or 0) not in skip]
    started_at = datetime.now(timezone.utc)
    today = started_at.strftime("%Y%m%d")
    active_skus = {moq_sync.norm_sku(r.get("sku")) for r in rows}
    rows, mandatory = plan_rows(rows, latest_write_stamps(receipts, read_json), last_checked_days(today), started_at)
    plan = todays_dry_plan(today) if args.execute else None
    plan_dropped = 0
    if plan is not None:   # re-prove the dry pass's products, in its order; a product a lane re-priced since is left to the lane
        by_sku = {moq_sync.norm_sku(r.get("sku")): r for r in rows}
        rows = [by_sku[s] for s in plan if s in by_sku]
        plan_dropped = len(plan) - len(rows)   # planned SKUs no longer active (re-priced to hold or removed since): reported, never silent
        mandatory = len(rows)
    budget = None if args.execute else LOOP_BUDGET_S   # a manual --execute with no dry pass today re-proves every row
    # Founder 2026-11-13: a Set Prices product's MOQ is Set Prices' own proven MOQ (moq_sync writes the same one to the store);
    # the MOQ tab's quantity and status decide only for a product without one (Codex PR 249 R1 P1).
    sp_moqs = moq_sync.set_prices_moqs(receipts)
    if not rows:
        return {"step": "set_prices", "mode": "check", "skipped": "no product priced by Set Prices", "skipped_ids": skipped, "skip_list": len(skip),
                "receipt_problems": problems[:5]}, 0
    try:  # founder 2026-11-09 "Trust my spreadsheet": the last applied spreadsheet overrides FMS stock/cost and Amazon price
        feed = sp.active_feed()
    except sp.FeedProblem as exc:  # never fall back to FMS silently: only an apply without a spreadsheet may switch sources
        return {"step": "set_prices", "mode": "check", "refused": [str(exc)], "active": len(rows)}, 2
    timing: dict[str, float] = {}
    mark = time.perf_counter()
    inputs, source = sp.load_inputs([r["ean13"] for r in rows if r.get("ean13")], feed, False)
    timing["inputs_s"] = round(time.perf_counter() - mark, 1)
    import set_prices_keepa  # noqa: PLC0415

    set_prices_keepa.attach_amazon_de(inputs, sp.KEEPA_DIR, refresh=False)   # BIZ-03: today's saved Amazon.de for the NL ceiling
    fresh = {i.get("ean13"): i for i in inputs}
    by_sku = sheet_moqs()
    session, api = moq_sync.woo()
    mark = time.perf_counter()
    store = fetch_store_by_ids(session, api, [int(r["store_id"]) for r in rows])
    timing["store_s"], mark = round(time.perf_counter() - mark, 1), time.perf_counter()
    row_args = [row_inputs(row, by_sku, sp_moqs) for row in rows]
    plans = [row_quote_plan(row, store.get(int(row["store_id"]), {}), *args) for row, args in zip(rows, row_args)]
    pool = set_prices_quotes.QuotePool(sp.QuoteClient, sp.OUT / set_prices_quotes.CACHE_FILE, convert=sp.dec)
    try:
        pool.prefetch([(position, request) for position, plan in enumerate(plans) for request in plan["requests"]], mandatory, budget, ROTATION_MIN_ROWS)
        timing["quotes_s"] = round(time.perf_counter() - mark, 1)
        # the mandatory rows are always checked (a quote that could not be fetched shows as no quote, as before); a rotation row whose
        # quotes were not fetched in budget waits for tomorrow, first in line (plan_rows)
        covered = next((p for p in range(mandatory, len(rows)) if not all(pool.complete(r) for r in plans[p]["requests"])), len(rows))
        results = []
        for position in range(covered):
            row, (moq_raw, status, proven), plan = rows[position], row_args[position], plans[position]
            quotes = pool.quotes(plan["gb"]) if plan["gb"] else {}
            quotes_nl = pool.quotes(plan["nl"]) if plan["nl"] else {}
            results.append(check_row(row, fresh.get(row.get("ean13")), moq_raw, status, store.get(int(row["store_id"]), {}), quotes,
                                     proven=proven, quotes_nl=quotes_nl))
    finally:
        pool.close()
    record_checked([moq_sync.norm_sku(r.get("sku")) for r in results], today, active_skus)
    now, stamp = sp.now_stamp()
    counts = {a: sum(r["action"] == a for r in results) for a in ("none", "wait", "hold", "reprice")}
    clears = len(tier_clears(results))
    out = {"step": "set_prices", "mode": "check", "inputs": source, "feed": str(feed) if feed else None, "active": len(rows), **counts,
           "pass": "execute" if args.execute else "dry", "dry_plan": plan is not None,
           "mandatory": mandatory, "checked": len(results), "deferred": len(rows) - len(results), "plan_dropped": plan_dropped,
           "skip_list": len(skip), "skipped_ids": skipped,
           "quotes": pool.stats, "timing_s": timing,
           "itscope": dict(supplier_api_offers.LAST_RUN),
           "tier_rules": sum(bool(r.get("tier_rules")) for r in results), "tier_clears": clears,
           "ladders_verified": sum(bool(r.get("ladder_verified")) for r in results), "nl_verified": sum(bool(r.get("nl_verified")) for r in results),
           "nl_cleared": sum(bool(r.get("nl_price")) for r in results),
           "role_tier_rules": sum(bool(r.get("role_tier_rules")) for r in results),
           "actions": counts["hold"] + counts["reprice"] + clears,   # moq_daily runs --execute when this is non-zero
           "store_moq_not_synced": sum(bool(r.get("store_moq_not_synced")) for r in results), "receipt_problems": len(problems)}
    sp.OUT.mkdir(parents=True, exist_ok=True)
    (sp.OUT / f"check_{stamp}.json").write_text(json.dumps({**out, "results": results, "receipt_problem_list": problems}, indent=1, default=str), encoding="utf-8")
    if not args.execute or not out["actions"]:
        return out, 0
    return execute(args, out, results, {int(r["store_id"]): r for r in rows}, session, api, now, stamp)


def execute(args: argparse.Namespace, out: dict[str, Any], results: list[dict[str, Any]], active: dict[int, dict[str, Any]], session: Any, api: str,
            now: datetime, stamp: str) -> tuple[dict[str, Any], int]:
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, args.stamp):
            return {**out, "refused": ["no verified backup under --stamp"]}, 2
        changed = write_rows(results, active)
        tier_only = tier_clears(results)
        clear_max = {int(r["store_id"]): r["clear_max_order_qty"] for r in results if r.get("clear_max_order_qty")}
        # a re-price judged at a proven MOQ writes that MOQ with the price (Codex full QA P1); otherwise any band maximum is cleared
        bad = sp.write_store(session, api, [sp.store_update(r, with_moq=bool(r.get("moq_proven") and r.get("moq")))
                                            for r in changed]
                             + [sp.extras_clear_update(i, clear_max.get(i)) for i in tier_only])
        purge = live_ops.purge(client)["verdict"]
    finally:
        client.close()
    # the pricing table follows the store: the daily check's holds and re-prices are recorded like an apply's (2 Dec 2026: 107 listings the check had
    # held kept a stale "price" row because only run_apply recorded). Never raises: the store is already written (set_prices_db.record).
    import set_prices_db  # noqa: PLC0415

    supabase = (set_prices_db.record(changed, now.strftime("%Y-%m-%dT%H:%M:%SZ"), f"check_{stamp}.json") if changed else {"skipped": "tier rules only"})         if not bad else {"skipped": "store read-back failed"}
    # the sheet and the receipt rows carry only holds and re-prices: a tier-only write is not a new Set Prices price for the product
    sheet = (sp.write_sheet(changed, now.strftime("%Y-%m-%d %H:%M UTC")) if changed else {"skipped": "tier rules only"}) if not bad else {"skipped": "store read-back failed"}
    out |= {"mode": "check_execute", "backup": args.stamp, "written": len(changed) + len(tier_only), "tier_rules_cleared": tier_only, "read_back_failures": bad,
            "purge": purge, "sheet": sheet, "supabase": supabase, "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "rows": [sp.applied_row(r) for r in changed] if not bad else []}
    (sp.OUT / f"check_receipt_{stamp}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return {k: v for k, v in out.items() if k != "rows"}, 1 if bad or purge != "PASS" else 0
