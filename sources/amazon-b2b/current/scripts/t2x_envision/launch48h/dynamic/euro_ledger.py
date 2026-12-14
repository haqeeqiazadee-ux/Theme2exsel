"""One euro control ledger for paid ads (R47 item 2, Controller work order 3 Dec 2026, ADS-STRATEGY-NO-PRICE section 4).

Pure functions, no I/O: ten_to_one.evaluate() calls them and enforces the result. Money is EUR; order margin arrives in GBP and is
converted at eur_per_gbp (1.10, a fixed rule number, not a market rate).

Rules (section 4):
  1. Each order appears ONCE: order id unique, one class, one ad click id. A repeated order id is an invalid ledger (fail closed);
     a second order carrying an already-used click id counts zero; an order without a click id counts zero.
  2. Ceiling on all paid spend ever (the billed EUR 8.93 included) = max(floor 75, margin_share 10% x COUNTED margin).
  3. COUNTED margin = counted_fraction (90%) of margin that has MATURED: delivered, then 30 days for bank transfer or 120 days
     for card / wallet / any unknown method. A refunded, cancelled or disputed order (reversed_utc set) never counts, whenever it
     was reversed. Spend above the ceiling (a late reversal) halts all paid ads.
  4. Class shares of the floor: billed 8.93, own name 15, returning visitors 15, Shopping 36.07. A class may spend
     min(its own remainder, what is left under the ceiling). Above the floor no class has a share until the controller sets
     class_shares_eur larger: the split of margin-funded room is an open decision, so the default is fail-closed.
  5. Reservations: each class campaign's TOTAL budget = what that class has spent + what it may still spend; the reservations plus
     all other spend never exceed the ceiling (reservations are allocated in class order, never above the room left).
  6. A product (or the own-name campaign) with no ORDER is paused at EUR 13.50 of its own spend, and at once when its class has no room
     left (the class remainder is what the class may still spend: when that is gone nothing in the class runs). Reading of "min(13.50, class
     remainder)": measured against the room the entity started with, so the own-name campaign, which is its whole class, is paused at 13.50 of
     its 15 and not at half of it. Enquiries never unlock money.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

CLASSES = ("own_name", "returning", "shopping")   # A own name, B returning visitors, C Shopping (allocation order)
BANK_METHODS = ("bank", "bank_transfer", "bacs")
DEFAULTS = {
    "ceiling_floor_eur": 75.0, "margin_share": 0.10, "counted_fraction": 0.9, "bank_mature_days": 30, "card_mature_days": 120,
    "eur_per_gbp": 1.10, "product_pause_eur": 13.5,
    "class_shares_eur": {"own_name": 15.0, "returning": 15.0, "shopping": 36.07},
}


def _num(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _when(value) -> datetime | None:
    """An ISO timestamp WITH an offset (or a date, taken as 00:00 UTC); anything else is None."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def settings(cfg: dict | None) -> tuple[dict, str | None]:
    """The merged settings or (defaults, problem). Every number must be finite and in range; class_shares_eur must name exactly the three classes."""
    c = {**DEFAULTS, **{k: v for k, v in (cfg or {}).items() if k in DEFAULTS}}
    try:
        shares = c["class_shares_eur"]
        if not isinstance(shares, dict) or set(shares) != set(CLASSES) or any((_num(v) is None or _num(v) < 0) for v in shares.values()):
            raise ValueError("class shares")
        floor, share, frac = _num(c["ceiling_floor_eur"]), _num(c["margin_share"]), _num(c["counted_fraction"])
        fx, pause = _num(c["eur_per_gbp"]), _num(c["product_pause_eur"])
        days = [int(c["bank_mature_days"]), int(c["card_mature_days"])]
        if (None in (floor, share, frac, fx, pause) or floor <= 0 or not 0 < share <= 1 or not 0 < frac <= 1 or not 0.5 <= fx <= 2 or pause <= 0
                or min(days) < 0 or days[0] > days[1]):
            raise ValueError("range")
        return {**c, "class_shares_eur": {k: float(shares[k]) for k in CLASSES}}, None
    except (TypeError, ValueError, OverflowError):
        return {**DEFAULTS}, "euro ledger settings are missing, not finite or out of range"


def count_orders(orders, now: datetime, cfg: dict) -> dict:
    """Read the order rows once. Row: {order_id, ad_class, click_id (or has_click_id), paid_utc, delivered_utc|None, payment_method, margin_gbp,
    store_id, reversed_utc|None}. Returns counted/matured/pending margin (GBP), per-class and per-store order counts, and `invalid` problems
    (any invalid row makes the whole ledger unreadable: the caller fails closed)."""
    c, _ = settings(cfg)
    out = {"invalid": [], "matured_gbp": 0.0, "pending_gbp": 0.0, "counted_gbp": 0.0, "orders": 0, "untied": 0, "duplicate_click": 0, "reversed": 0,
           "orders_by_class": {k: 0 for k in CLASSES}, "orders_by_store": {}}
    if not isinstance(orders, list):
        out["invalid"].append("the ledger has no orders list")
        return out
    seen_orders: set[str] = set()
    seen_clicks: set[str] = set()
    matured = pending = 0.0
    for i, row in enumerate(orders):
        where = "order row %d" % i
        if not isinstance(row, dict):
            out["invalid"].append(where + " is not an object")
            continue
        oid = row.get("order_id")
        if not isinstance(oid, str) or not oid.strip():
            out["invalid"].append(where + " has no order id")
            continue
        if oid in seen_orders:
            out["invalid"].append("order id %s appears twice" % oid)
            continue
        seen_orders.add(oid)
        cls, margin = row.get("ad_class"), _num(row.get("margin_gbp"))
        if cls not in CLASSES:
            out["invalid"].append("order %s has an unknown class" % oid)
            continue
        blank = row.get("margin_gbp") is None or (isinstance(row.get("margin_gbp"), str) and not row["margin_gbp"].strip())
        state = row.get("margin_state")
        if state not in (None, "ok", "unknown") or (state == "unknown" and not blank) or (state == "ok" and blank):   # any state that contradicts or condemns the value
            out["invalid"].append("order %s has an invalid margin (state %s)" % (oid, state))
            continue
        if blank:
            margin = 0.0   # R47 ruling: an order listed without a margin (no real carrier cost yet) counts as ZERO margin; it is still an order
            out["margin_unknown"] = out.get("margin_unknown", 0) + 1
        elif margin is None:
            out["invalid"].append("order %s has a non-finite margin" % oid)
            continue
        click = row.get("click_id")
        click = click.strip() if isinstance(click, str) else ""
        if not click:
            out["untied"] += 1   # no ad click id: zero for the ads (rule 7)
            continue
        if click in seen_clicks:
            out["duplicate_click"] += 1   # a click id counts one order only
            continue
        seen_clicks.add(click)
        if row.get("reversed_utc"):
            out["reversed"] += 1   # refunded, cancelled or disputed: never counts (and it is an order for the no-order rule only while live)
            continue
        out["orders"] += 1
        out["orders_by_class"][cls] += 1
        sid = str(row.get("store_id")) if row.get("store_id") is not None else (("0") if cls == "own_name" else "")
        if sid:
            out["orders_by_store"][sid] = out["orders_by_store"].get(sid, 0) + 1
        delivered = _when(row.get("delivered_utc"))
        paid = _when(row.get("paid_utc"))
        if paid is None or paid > now:   # a missing or future payment timestamp never matures margin
            delivered = None   # realised margin is PAID and delivered: an order with no payment timestamp stays pending
        method = str(row.get("payment_method") or "").strip().lower()
        wait = int(c["bank_mature_days"]) if method in BANK_METHODS else int(c["card_mature_days"])   # unknown method = the long wait
        if delivered is not None and now >= delivered + timedelta(days=wait):
            matured += margin
        else:
            pending += margin
    out.update(matured_gbp=round(matured, 2), pending_gbp=round(pending, 2),
               counted_gbp=round(float(c["counted_fraction"]) * matured, 2))
    return out


def plan(cfg: dict | None, counted_gbp: float, total_spend_eur: float, class_spend_eur: dict) -> dict:
    """The ceiling, the class limits and the reservations. total_spend_eur = everything the account has billed (billed 8.93 included);
    class_spend_eur maps a class to its campaign spend (None = unreadable). Returns the plan; halts are listed in `halts`."""
    c, problem = settings(cfg)
    ceiling = max(float(c["ceiling_floor_eur"]), round(float(c["margin_share"]) * max(0.0, counted_gbp) * float(c["eur_per_gbp"]), 2))
    left = round(ceiling - total_spend_eur, 2)
    out = {"ceiling_eur": round(ceiling, 2), "counted_margin_eur": round(max(0.0, counted_gbp) * float(c["eur_per_gbp"]), 2),
           "total_spend_eur": round(total_spend_eur, 2), "ceiling_left_eur": left, "classes": {}, "reservations": {}, "halts": []}
    if problem:
        out["halts"].append("config_error: " + problem)
    if total_spend_eur > ceiling:
        out["halts"].append("ceiling: spend EUR %.2f is above the ceiling EUR %.2f (a late reversal or an overspend): all paid ads stop"
                            % (total_spend_eur, ceiling))
    elif total_spend_eur >= ceiling - 0.005:
        out["halts"].append("ceiling: spend EUR %.2f reached the ceiling EUR %.2f: nothing more is allowed" % (total_spend_eur, ceiling))
    room = max(0.0, left)
    for cls in CLASSES:
        share = float(c["class_shares_eur"][cls])
        spent = class_spend_eur.get(cls)
        spent_ok = spent is not None and math.isfinite(spent) and spent >= 0
        remainder = max(0.0, share - spent) if spent_ok else 0.0
        limit = round(min(remainder, room), 2) if spent_ok else 0.0   # unreadable spend = no room (fail closed)
        total = round((spent if spent_ok else 0.0) + limit, 2)        # the campaign TOTAL budget reserved for this class
        room = round(room - limit, 2)
        stopped = (not spent_ok) or limit <= 0.005   # the campaign's own total budget is the hard guard; the class stops when nothing is left to spend
        out["classes"][cls] = {"share_eur": share, "spend_eur": spent if spent_ok else None, "remainder_eur": round(remainder, 2),
                               "limit_eur": limit, "reservation_eur": total, "stopped": bool(stopped),
                               "product_pause_at_eur": round(min(float(c["product_pause_eur"]), limit), 2) if (spent_ok and not stopped) else 0.0}
        out["reservations"][cls] = total
    out["reserved_total_eur"] = round(sum(out["reservations"].values()), 2)
    return out
