#!/usr/bin/env python3
"""Pricing learning log (pricing v4, point 4b; founder 2026-11-23).

Joins what buyers did with the price they were shown, so the optimiser's demand priors can be replaced by measured ones:
  * quote requests: the store's envision-nl-price.php logs each signed-in product quote request (product id, quantity, delivery country,
    a salted buyer hash; no name, email or message) in the option envision_pricing_enquiry_events, read here over SSH (wp option get);
  * orders: WooCommerce orders in processing/completed (REST, read-only) with a Set Prices product on them;
  * the price in force: for each event, the latest Set Prices apply before it (apply receipts -> their plan rows: segment, discount, MOQ).
Writes <Set Prices state folder>/learning/events.jsonl (rebuilt every run, never appended) and learning/summary.json:
  {"segments": {segment: {"enquiries", "orders", "mean_discount", "conversion"}}, "products": {...}, "built_utc", "window_days"}.
pricing_engine.learned_prior() uses a segment only once it has LEARN_MIN_ORDERS orders. Read-only on the store; nothing else is written.

  python -X utf8 scripts/t2x_envision/pricing_learning.py            # rebuild the log (one receipt line)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import moq_sync  # noqa: E402
import set_prices as sp  # noqa: E402

WINDOW_DAYS = 180
ORDER_STATUSES = "processing,completed"
OPTION = "envision_pricing_enquiry_events"
MAX_AGE_H = 24.0
BUYER_DAILY_CAP = 20      # quote requests one buyer can add to a segment per day (Codex full QA LEARN-01)


def parse_utc(value: Any) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def applied_history(receipts: list[dict[str, Any]], read_plan: Callable[[str], dict[str, Any] | None]) -> dict[int, list[tuple[datetime, dict[str, Any]]]]:
    """store id -> [(applied at, the plan row in force)], oldest first, from apply receipts and their plans."""
    out: dict[int, list[tuple[datetime, dict[str, Any]]]] = {}
    for receipt in sorted(receipts, key=lambda r: str(r.get("utc") or "")):
        when = parse_utc(receipt.get("utc"))
        if when is not None and receipt.get("mode") == "check_execute":   # Codex full QA LEARN-02: the daily check's own writes
            for r in receipt.get("rows") or []:
                if not r.get("store_id"):
                    continue
                sid = int(r["store_id"])
                last = out.get(sid, [(when, {})])[-1][1]
                entry: dict[str, Any] = {"store_id": sid, "verdict": r.get("verdict")}
                amz, shelf = sp.dec(r.get("amazon_inc")), sp.dec(r.get("shelf_inc"))
                if shelf is None and sp.dec(r.get("price_ex")) is not None and sp.dec(r.get("ship_unit_ex")) is not None:
                    shelf = sp.shelf_prices(sp.dec(r["price_ex"]), sp.dec(r["ship_unit_ex"]))[1]   # Codex full QA R2-LEARN-02
                if r.get("verdict") == "price" and last.get("optimiser") and amz and shelf:
                    entry |= {"moq": r.get("moq") or last.get("moq"), "nl": {},
                              "optimiser": dict(last["optimiser"]) | {"discount": str(round(1 - shelf / amz, 4))}}
                out.setdefault(sid, []).append((when, entry))
            continue
        plan = read_plan(receipt.get("plan") or "")
        if when is None or not plan:
            continue
        written = {int(r["store_id"]) for r in receipt.get("rows") or [] if r.get("store_id")}
        for row in plan.get("rows") or []:
            if row.get("store_id") and int(row["store_id"]) in written:
                out.setdefault(int(row["store_id"]), []).append((when, row))
    for rows in out.values():
        rows.sort(key=lambda pair: pair[0])
    return out


def in_force(history: list[tuple[datetime, dict[str, Any]]], moment: datetime) -> dict[str, Any] | None:
    """The plan row applied last before moment, or None."""
    row = None
    for when, candidate in history:
        if when > moment:
            break
        row = candidate
    return row


def build(enquiries: list[dict[str, Any]], orders: list[dict[str, Any]], history: dict[int, list[tuple[datetime, dict[str, Any]]]],
          now: datetime) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """(events, summary). Pure. An event counts only when a priced Set Prices row was in force for its product (segment + discount known)."""
    since = now - timedelta(days=WINDOW_DAYS)
    events: list[dict[str, Any]] = []

    def add(kind: str, product_id: int, moment: datetime | None, qty: int, dest: str) -> None:
        if moment is None or moment < since or dest not in ("GB", "NL"):   # EU routes: an EU B2B sale is priced by set_prices_eu, not
            return                                                          # by the UK/NL optimiser this log trains
        row = in_force(history.get(product_id, []), moment)
        opt = (row or {}).get("optimiser") or {}
        if not row or row.get("verdict") != "price" or "segment" not in opt:
            return
        discount = (row.get("nl") or {}).get("discount") if dest == "NL" else opt.get("discount")
        events.append({"kind": kind, "t": moment.isoformat(timespec="seconds"), "store_id": product_id, "qty": qty, "dest": dest,
                       "segment": opt["segment"], "discount": float(discount) if discount is not None else None, "moq": row.get("moq")})

    seen: set[tuple[str, int, str]] = set()
    per_buyer: dict[tuple[str, str], int] = {}
    for e in enquiries:   # one quote request per buyer, product and day; at most BUYER_DAILY_CAP a buyer a day (Codex v4 R1 P2, full QA)
        moment = parse_utc(e.get("t"))
        key = (str(e.get("buyer") or ""), int(e.get("id") or 0), moment.date().isoformat() if moment else "")
        if not key[0] or key in seen or per_buyer.get((key[0], key[2]), 0) >= BUYER_DAILY_CAP:
            continue
        seen.add(key)
        per_buyer[(key[0], key[2])] = per_buyer.get((key[0], key[2]), 0) + 1
        add("enquiry", key[1], moment, int(e.get("qty") or 1), str(e.get("dest") or "GB"))
    for order in orders:
        moment = parse_utc(order.get("date_paid_gmt") or order.get("date_created_gmt"))
        dest = str(((order.get("shipping") or {}).get("country")) or ((order.get("billing") or {}).get("country")) or "GB").upper()
        for line in order.get("line_items") or []:
            add("order", int(line.get("product_id") or 0), moment, int(line.get("quantity") or 0), "GB" if dest in ("GB", "UK") else dest)
    segments: dict[str, dict[str, Any]] = {}
    products: dict[str, dict[str, int]] = {}
    for ev in events:
        seg = segments.setdefault(ev["segment"], {"enquiries": 0, "orders": 0, "_d": []})
        seg["enquiries" if ev["kind"] == "enquiry" else "orders"] += 1
        if ev["kind"] == "enquiry" and ev["discount"] is not None:
            seg["_d"].append(ev["discount"])
        prod = products.setdefault(str(ev["store_id"]), {"enquiries": 0, "orders": 0, "units_ordered": 0})
        prod["enquiries" if ev["kind"] == "enquiry" else "orders"] += 1
        if ev["kind"] == "order":
            prod["units_ordered"] += ev["qty"]
    for seg in segments.values():
        ds = seg.pop("_d")
        seg["mean_discount"] = round(sum(ds) / len(ds), 4) if ds else None
        seg["conversion"] = round(seg["orders"] / seg["enquiries"], 4) if seg["enquiries"] else None
    summary = {"built_utc": now.isoformat(timespec="seconds"), "window_days": WINDOW_DAYS, "events": len(events), "segments": segments,
               "products": products, "note": "conversion = orders / quote requests per segment; applied by pricing_engine.learned_prior "
                                             "only from LEARN_MIN_ORDERS orders"}
    return events, summary


# --------------------------------------------------------------------- outside (read-only) ----

def read_enquiries() -> list[dict[str, Any]]:
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        _code, text = live_ops.ssh_text(client, f"cd ~/{live_ops.DOCROOT} && {live_ops.WP} option get {OPTION} --format=json 2>/dev/null", 120)
    finally:
        client.close()
    try:
        data = json.loads(text.strip().splitlines()[-1]) if text.strip() else []
    except (ValueError, IndexError):
        return []
    return [e for e in data if isinstance(e, dict)] if isinstance(data, list) else []


def read_orders(session: Any, api: str, since: datetime) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    page = 1
    while True:
        resp = session.get(f"{api}/orders", params={"status": ORDER_STATUSES, "after": since.strftime("%Y-%m-%dT%H:%M:%S"), "per_page": 100,
                                                     "page": page, "_fields": "id,date_paid_gmt,date_created_gmt,line_items,shipping,billing"},
                           timeout=120)
        resp.raise_for_status()
        batch = resp.json()
        # keep only what the log needs: never names, emails or addresses beyond the delivery country
        out += [{"date_paid_gmt": o.get("date_paid_gmt"), "date_created_gmt": o.get("date_created_gmt"),
                 "shipping": {"country": (o.get("shipping") or {}).get("country")}, "billing": {"country": (o.get("billing") or {}).get("country")},
                 "line_items": [{"product_id": li.get("product_id"), "quantity": li.get("quantity")} for li in o.get("line_items") or []]}
                for o in batch]
        if len(batch) < 100:
            return out
        page += 1


def refresh(now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    moq_sync.moq_load_env()
    receipts = [json.loads(p.read_text(encoding="utf-8")) for pattern in ("apply_receipt_*.json", "check_receipt_*.json")
                for p in sorted(sp.OUT.glob(pattern))]

    def read_plan(path: str) -> dict[str, Any] | None:
        try:
            return json.loads(Path(path).read_text(encoding="utf-8")) if path else None
        except (OSError, ValueError):
            return None

    history = applied_history(receipts, read_plan)
    session, api = moq_sync.woo()
    events, summary = build(read_enquiries(), read_orders(session, api, now - timedelta(days=WINDOW_DAYS)), history, now)
    folder = sp.OUT / "learning"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    (folder / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return {"step": "pricing_learning", "events": len(events), "segments": {k: (v["enquiries"], v["orders"]) for k, v in summary["segments"].items()}}


def refresh_if_stale() -> dict[str, Any]:
    """Rebuild the log when its summary is older than MAX_AGE_H (Set Prices' plan calls this; never fatal there)."""
    path = sp.OUT / "learning" / "summary.json"
    try:
        built = parse_utc(json.loads(path.read_text(encoding="utf-8")).get("built_utc"))
    except (OSError, ValueError):
        built = None
    if built and (datetime.now(timezone.utc) - built).total_seconds() < MAX_AGE_H * 3600:
        return {"step": "pricing_learning", "skipped": "fresh"}
    return refresh()


if __name__ == "__main__":
    print(json.dumps(refresh()))
