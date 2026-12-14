#!/usr/bin/env python3
"""crm-sync step: Woo orders of envision-connect.com -> app.store_order (R47). Nothing else.

One row per store order (PK workspace, store, order id): dates, payment class, margin parts, the ONE ad click id, the utm set,
the reversal (refund / cancel / dispute). The views app.v_counted_realised_ad_margin and app.v_marketing_ledger read it.
No buyer name, e-mail, phone or address is read into a row or a receipt.

Rules (fail closed: when unsure, the order is stored and NOT counted):
- dry run unless STORE_ORDER_LEDGER=apply (read-only connection, nothing written). The migration (proposed 20261203_0120) must be
  applied: otherwise the receipt says `migration_not_applied` and nothing is written.
- paid_at = the store's date_paid_gmt. delivered_at = the delivered-date order meta if the store ever writes one (key in META_KEYS), else the
  date_completed_gmt of a COMPLETED order (theme2exsel, 3 Dec 2026: use date_completed as WooCommerce sets it); STORE_ORDER_DELIVERED_FROM_COMPLETED=0
  turns that fallback off. A timestamp without an offset is refused unless it is a Woo *_gmt field. No delivered date = never counted.
- payment_class: bacs/bank transfer -> bank_transfer (30 days); card / PayPal / wallet gateways -> card_wallet (120 days); the rest 'other' (never counted).
- reversal: status refunded, or any refund line, -> refund (the WHOLE margin leaves: a partial refund is not split); cancelled/failed -> cancel;
  the dispute-date meta -> dispute. reversed_at = the date the store recorded it, else the modification date.
- margin (GBP minor, ex VAT) = revenue - ACTUAL purchase cost - ACTUAL payment fee - REAL delivery cost (migration 0122 app.v_store_order_actual_cost_current;
  bank transfer fee = a recorded zero entry, never assumed). The cheapest-FMS-offer cost and the generic fee rate below are ESTIMATES: stored, never counted (margin_status 'estimated').
  Old wording follows. margin = revenue - cost - payment fee - delivery cost. revenue = line totals + shipping, both ex VAT. cost = the unit
  cost ex VAT passed per SKU (cheapest live FMS offer, as woo_order_intake does); a line with no cost leaves margin_status 'missing'.
  payment fee = configured rate on the VAT-inclusive total (PAYMENT_FEES). delivery cost = the REAL carrier charge from
  app.v_store_order_carrier_cost_current (migration 0121: DHL record, or a manual invoice entry; append-only) -> 'computed'. With no real
  carrier cost the shipping charged to the customer is NOT accepted as a stand-in (Controller 3 Dec 2026): the row is 'estimated' and never counted.
- attribution: the click id and utm set come from order meta whose key names are in META_KEYS (env STORE_ORDER_META_KEYS overrides them as JSON).
  The class is decided by app.attribution_class_for(): a paid class needs a click id (an order with none counts zero).
- TEST orders (the _test_order flag, TEST name/company, test-* or internal e-mail) are stored with is_test = true and never counted.
- a GBP order only is counted by the view; other currencies are stored.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts" / "cloud"), str(ROOT / "integrations" / "qogita")]

STEP = "store_order_ledger"
ADMIN_DSN_ENVS = ("CRM_ADMIN_DATABASE_URL",)   # the writer role: the default order picks the runtime login first, which cannot write app.* (live run, 3 Dec 2026)
DEFAULT_WORKSPACE = "e74758de-70a8-455b-a017-3dea2398d4d2"
STORE_DEFAULT = "envision-connect.com"
PER_PAGE = 100

# Order-meta key names. The click_* and utm_* keys are the ones theme2exsel writes (confirmed 3 Dec 2026, code in review: private meta, a key
# exists only when the tag was present, latest tagged click wins, an order is tied once). delivered_at and dispute_at are NOT
# written by the store (placeholders). Every key is overridable with STORE_ORDER_META_KEYS='{"gclid": "..."}'. A missing key leaves the field
# empty (never counted).
META_KEYS: dict[str, str] = {
    "gclid": "_envision_click_gclid", "gbraid": "_envision_click_gbraid", "wbraid": "_envision_click_wbraid",
    "utm_source": "_envision_click_utm_source", "utm_medium": "_envision_click_utm_medium", "utm_campaign": "_envision_click_utm_campaign",
    "utm_term": "_envision_click_utm_term", "utm_content": "_envision_click_utm_content",
    "delivered_at": "_envision_delivered_at", "dispute_at": "_envision_dispute_at", "test": "_test_order",
}
CLICK_TYPES = ("gclid", "gbraid", "wbraid")
BANK_GATEWAYS = ("bacs", "bank", "bank_transfer", "wire")
CARD_GATEWAYS = ("ppcp", "paypal", "stripe", "card", "applepay", "googlepay", "apple_pay", "google_pay", "klarna", "wallet", "worldpay", "sumup")
# payment fee = percent of the VAT-inclusive order total + fixed pence; bank transfer costs nothing. Overridable: PAYMENT_FEES JSON.
PAYMENT_FEES: dict[str, tuple[Decimal, int]] = {"card_wallet": (Decimal("0.029"), 30), "bank_transfer": (Decimal("0"), 0), "other": (Decimal("0.029"), 30)}
TEST_RX = re.compile(r"^\s*test", re.I)
INTERNAL_MAIL = "@envision-connect.com"
REFUND_STATUSES = ("refunded",)
CANCEL_STATUSES = ("cancelled", "failed")

COLUMNS = ("workspace_id", "store_code", "order_id", "order_status", "currency", "created_store_at", "paid_at", "delivered_at",
           "reversed_at", "reversal_kind", "payment_class", "payment_method", "revenue_ex_vat_minor", "cost_ex_vat_minor",
           "payment_fee_minor", "delivery_cost_minor", "net_margin_minor", "margin_basis", "margin_status", "click_id_type",
           "click_id", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "is_test")
UPSERT_SQL = (
    "INSERT INTO app.store_order ({cols}, attribution_class) VALUES ({marks}, "
    "app.attribution_class_for(%s, %s, %s, %s, %s)) ON CONFLICT (workspace_id, store_code, order_id) DO UPDATE SET {sets}, "
    "attribution_class = EXCLUDED.attribution_class, updated_at = now()"
)


def _meta_keys() -> dict[str, str]:
    raw = os.environ.get("STORE_ORDER_META_KEYS", "").strip()
    return {**META_KEYS, **(json.loads(raw) if raw else {})}


def _fees() -> dict[str, tuple[Decimal, int]]:
    raw = os.environ.get("PAYMENT_FEES", "").strip()
    if not raw:
        return PAYMENT_FEES
    return {**PAYMENT_FEES, **{k: (Decimal(str(v[0])), int(v[1])) for k, v in json.loads(raw).items()}}


def _meta(order: dict[str, Any]) -> dict[str, Any]:
    return {m.get("key"): m.get("value") for m in order.get("meta_data") or [] if isinstance(m, dict)}


def _minor(value: Any) -> int | None:
    try:
        return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except Exception:  # noqa: BLE001
        return None


def _text(value: Any, limit: int) -> str | None:
    text = str(value).strip() if value not in (None, "") else ""
    return text[:limit] or None


def _stamp(value: Any, naive_is_utc: bool = False) -> dt.datetime | None:
    """An aware UTC datetime from ISO text (with an offset) or unix seconds. A stamp WITHOUT an offset is ambiguous and is refused
    (None: never counted) unless it is a Woo `*_gmt` field, which is UTC by definition (naive_is_utc=True)."""
    if value in (None, "", 0, "0"):
        return None
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            return dt.datetime.fromtimestamp(int(value), dt.timezone.utc)
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo:
            return parsed.astimezone(dt.timezone.utc)
        return parsed.replace(tzinfo=dt.timezone.utc) if naive_is_utc else None
    except (ValueError, OverflowError, OSError):
        return None


def currency_code(value: Any) -> str:
    """An exact three-letter code, else 'UNK' (never GBP by default or by truncation)."""
    code = str(value or "").strip().upper()
    return code if re.fullmatch(r"[A-Z]{3}", code) else "UNK"


def is_test_order(order: dict[str, Any], keys: dict[str, str]) -> bool:
    billing = order.get("billing") or {}
    email = str(billing.get("email", "")).lower()
    return bool(_meta(order).get(keys["test"])) or bool(TEST_RX.match(str(billing.get("company", "")))) \
        or bool(TEST_RX.match(str(billing.get("first_name", "")))) or email.startswith("test") or email.endswith(INTERNAL_MAIL)


def payment_class(method: Any) -> str:
    m = str(method or "").strip().lower()
    if m in BANK_GATEWAYS:            # exact ids only: a card gateway named bank_card must never get the 30-day rule
        return "bank_transfer"
    if any(g in m for g in CARD_GATEWAYS):
        return "card_wallet"
    return "other"


def click_id(meta: dict[str, Any], keys: dict[str, str]) -> tuple[str | None, str | None]:
    """The ONE click id: gclid, else gbraid, else wbraid (the store records at most one; this order is the tie-break)."""
    for kind in CLICK_TYPES:
        value = _text(meta.get(keys[kind]), 255)
        if value:
            return kind, value
    return None, None


def reversal(order: dict[str, Any], meta: dict[str, Any], keys: dict[str, str]) -> tuple[dt.datetime | None, str | None]:
    """(reversed_at, kind). A dispute outranks a refund, a refund outranks a cancel; the date is the store's, else the modification date."""
    modified = _stamp(order.get("date_modified_gmt"), True)
    dispute = _stamp(meta.get(keys["dispute_at"]))
    if dispute:
        return dispute, "dispute"
    if order.get("status") in REFUND_STATUSES or order.get("refunds"):
        refunds = [r for r in order.get("refunds") or [] if isinstance(r, dict)]
        stamps = [s for s in (_stamp(r.get("date_created_gmt"), True) for r in refunds) if s]
        return (max(stamps) if stamps else modified or _stamp(order.get("date_created_gmt"), True)), "refund"
    if order.get("status") in CANCEL_STATUSES:
        return (modified or _stamp(order.get("date_created_gmt"), True)), "cancel"
    return None, None


def margin(order: dict[str, Any], pay_class: str, unit_costs: dict[str, Decimal], real_delivery: int | None,
           actual_cost: int | None = None, actual_fee: int | None = None) -> dict[str, Any]:
    """GBP minor units ex VAT. 'computed' (and so counted) ONLY from ACTUALS (Master, final QA VA-1): the order's real purchase cost (supplier
    invoice/PO), the real payment fee (processor settlement; a bank transfer is a recorded zero) and the real carrier charge. The cheapest-FMS-offer
    cost and the generic fee rate are ESTIMATES: stored in cost/fee for review, never in the net margin. Any missing actual -> 'estimated', net NULL;
    any missing or invalid revenue input -> 'missing'."""
    lines = order.get("line_items") or []
    revenue_parts = [_minor(li.get("total")) for li in lines] + [_minor(order.get("shipping_total"))]
    gross = _minor(order.get("total"))
    bad = (not lines) or gross is None or any(v is None for v in revenue_parts)
    est_cost = 0
    est_cost_ok = True
    for li in lines:
        unit = unit_costs.get((_text(li.get("sku"), 100) or "").upper())
        try:
            qty = int(str(li.get("quantity")).strip())
        except (TypeError, ValueError):
            qty = 0
        if qty <= 0:
            bad = True                    # a line with no usable quantity is invalid input, whatever the actuals say
        if unit is None or qty <= 0:
            est_cost_ok = False
        else:
            est_cost += int((Decimal(unit) * 100 * qty).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    revenue = sum(v for v in revenue_parts if v is not None)
    rate, fixed = _fees().get(pay_class, _fees()["other"])
    est_fee = None if gross is None else (0 if pay_class == "bank_transfer" else int((Decimal(gross) * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) + (fixed if gross else 0))
    fee_actual = actual_fee             # only a RECORDED fee counts; a bank transfer needs a recorded zero entry (bank_transfer_zero), never an assumed one
    cost_shown = actual_cost if actual_cost is not None else (est_cost if est_cost_ok else None)
    fee_shown = fee_actual if fee_actual is not None else est_fee
    base = {"cost_ex_vat_minor": cost_shown, "payment_fee_minor": fee_shown, "delivery_cost_minor": real_delivery}
    if bad:
        return {**base, "revenue_ex_vat_minor": None if gross is None else revenue, "net_margin_minor": None,
                "margin_basis": "input_missing_or_invalid", "margin_status": "missing"}
    missing = [n for n, v in (("purchase_cost", actual_cost), ("payment_fee", fee_actual), ("carrier_cost", real_delivery)) if v is None]
    if missing:
        return {**base, "revenue_ex_vat_minor": revenue, "net_margin_minor": None, "margin_status": "estimated",
                "margin_basis": "estimate_missing:" + ",".join(missing)}
    return {**base, "revenue_ex_vat_minor": revenue, "net_margin_minor": revenue - actual_cost - fee_actual - real_delivery, "margin_status": "computed",
            "margin_basis": "actual:purchase_cost,payment_fee" + "" + ",carrier_cost"}


def build_row(order: dict[str, Any], workspace: str, store: str, unit_costs: dict[str, Decimal] | None = None,
              keys: dict[str, str] | None = None, delivered_from_completed: bool = False,
              carrier_costs: dict[int, int] | None = None,
              actual_costs: dict[tuple[int, str], int] | None = None) -> dict[str, Any] | None:
    """One app.store_order row from a Woo order, or None when it has no usable id/date. Carries no personal data."""
    keys = keys or _meta_keys()
    meta = _meta(order)
    try:
        oid = int(order["id"])
    except (KeyError, TypeError, ValueError):
        return None
    created = _stamp(order.get("date_created_gmt"), True)
    if created is None:
        return None
    pay = payment_class(order.get("payment_method"))
    # delivered only on a COMPLETED order (Controller 3 Dec 2026), whichever source gives the date
    delivered = _stamp(meta.get(keys["delivered_at"])) if order.get("status") == "completed" else None
    if delivered is None and delivered_from_completed and order.get("status") == "completed":
        delivered = _stamp(order.get("date_completed_gmt"), True)
    rev_at, rev_kind = reversal(order, meta, keys)
    kind, cid = click_id(meta, keys)
    return {
        "workspace_id": workspace, "store_code": store, "order_id": oid, "order_status": _text(order.get("status"), 20) or "unknown",
        # a missing currency is never GBP
        "currency": currency_code(order.get("currency")), "created_store_at": created,
        "paid_at": _stamp(order.get("date_paid_gmt"), True), "delivered_at": delivered,
        "reversed_at": rev_at, "reversal_kind": rev_kind, "payment_class": pay, "payment_method": _text(order.get("payment_method"), 60),
        **margin(order, pay, unit_costs or {}, (carrier_costs or {}).get(oid), (actual_costs or {}).get((oid, "purchase_cost")),
                 (actual_costs or {}).get((oid, "payment_fee"))), "click_id_type": kind, "click_id": cid,
        **{c: _text(meta.get(keys[c]), 100) for c in ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")},
        "is_test": is_test_order(order, keys),
    }


def plan(orders: Iterable[dict[str, Any]], workspace: str, store: str, unit_costs: dict[str, Decimal] | None = None,
         delivered_from_completed: bool = False, carrier_costs: dict[int, int] | None = None,
         actual_costs: dict[tuple[int, str], int] | None = None) -> dict[str, Any]:
    rows, skipped = [], 0
    for order in orders:
        row = build_row(order, workspace, store, unit_costs, None, delivered_from_completed, carrier_costs, actual_costs)
        if row is None:
            skipped += 1
        else:
            rows.append(row)
    return {"rows": rows, "skipped": skipped}


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts only: no id, no click id, no money."""
    count = lambda pred: sum(1 for r in rows if pred(r))  # noqa: E731
    return {"orders": len(rows), "test": count(lambda r: r["is_test"]), "paid": count(lambda r: r["paid_at"]),
            "with_click_id": count(lambda r: r["click_id"]), "reversed": count(lambda r: r["reversed_at"]),
            "delivered": count(lambda r: r["delivered_at"]),
            "margin": {s: count(lambda r, s=s: r["margin_status"] == s) for s in ("computed", "estimated", "missing")},
            "payment": {p: count(lambda r, p=p: r["payment_class"] == p) for p in ("bank_transfer", "card_wallet", "other")}}


def db_values(row: dict[str, Any]) -> tuple[Any, ...]:
    has_click = row["click_id"] is not None
    return (*(row[c] for c in COLUMNS), row["workspace_id"], row["utm_source"], row["utm_medium"], row["utm_campaign"], has_click)


def upsert_statement() -> str:
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS if c not in ("workspace_id", "store_code", "order_id"))
    return UPSERT_SQL.format(cols=", ".join(COLUMNS), marks=", ".join(["%s"] * len(COLUMNS)), sets=sets)


def fetch_orders(per_page: int = PER_PAGE) -> list[dict[str, Any]]:
    import requests  # noqa: PLC0415

    session = requests.Session()
    session.auth = (os.environ["WOO_EU_CONSUMER_KEY"], os.environ["WOO_EU_CONSUMER_SECRET"])
    url = os.environ["WOO_EU_BASE_URL"].rstrip("/") + "/wp-json/wc/v3/orders"
    orders, page = [], 1
    while True:
        resp = session.get(url, params={"status": "any", "per_page": per_page, "orderby": "id", "order": "asc", "page": page}, timeout=60)
        resp.raise_for_status()
        rows = resp.json()
        orders += rows
        if len(rows) < per_page:
            return orders
        page += 1


def unit_costs_for(orders: list[dict[str, Any]]) -> dict[str, Decimal]:
    """SKU -> cheapest live FMS offer unit cost ex VAT (the same lookup woo_order_intake uses). Empty when it is unavailable."""
    try:
        import woo_order_intake as woo  # noqa: PLC0415

        skus = sorted({s for o in orders for li in o.get("line_items") or [] if (s := _text(li.get("sku"), 100))})
        return {sku.upper(): Decimal(str(offer["price_gbp"])) for sku, offer in woo.cheapest_offers(skus).items() if offer.get("price_gbp") is not None}
    except Exception:  # noqa: BLE001  the receipt says how many orders were left 'missing'
        return {}


ACTUAL_SQL = "SELECT order_id, kind, amount_minor FROM app.v_store_order_actual_cost_current WHERE workspace_id = %s AND store_code = %s"
CARRIER_SQL = "SELECT order_id, cost_ex_vat_minor FROM app.v_store_order_carrier_cost_current WHERE workspace_id = %s AND store_code = %s"


def run(apply_writes: bool, orders_json: str | None = None) -> dict[str, Any]:
    receipt: dict[str, Any] = {"step": STEP, "mode": "apply" if apply_writes else "dry_run"}
    workspace = os.environ.get("STORE_ORDER_WORKSPACE_ID", "").strip() or DEFAULT_WORKSPACE
    store = (os.environ.get("WOO_EU_BASE_URL", "") or f"https://{STORE_DEFAULT}").split("//")[-1].split("/")[0] or STORE_DEFAULT
    orders = json.loads(Path(orders_json).read_text(encoding="utf-8")) if orders_json else fetch_orders()
    costs, from_completed = unit_costs_for(orders), os.environ.get("STORE_ORDER_DELIVERED_FROM_COMPLETED", "1") != "0"
    planned = plan(orders, workspace, store, costs, from_completed)       # dry run: no database, so no carrier cost is known
    receipt.update(summary(planned["rows"]), skipped=planned["skipped"])
    if not apply_writes:
        return receipt
    import upi_consumer as upi  # noqa: PLC0415

    try:
        conn = upi.crm_connect(ADMIN_DSN_ENVS, read_only=False)
    except Exception as exc:  # noqa: BLE001  never print the DSN or the driver text
        return {**receipt, "status": "crm_dsn_not_set" if "DSN" in str(exc).upper() else f"crm_connect_failed:{type(exc).__name__}"}
    try:
        with conn:
            conn.execute("SELECT set_config('app.workspace_id', %s, true)", (workspace,))
            if conn.execute("SELECT to_regclass('app.store_order')").fetchone()[0] is None:
                return {**receipt, "status": "migration_not_applied"}
            carrier: dict[int, int] = {}
            if conn.execute("SELECT to_regclass('app.v_store_order_carrier_cost_current')").fetchone()[0] is not None:
                carrier = {int(o): int(c) for o, c in conn.execute(CARRIER_SQL, (workspace, store)).fetchall()}
            actual: dict[tuple[int, str], int] = {}
            if conn.execute("SELECT to_regclass('app.v_store_order_actual_cost_current')").fetchone()[0] is not None:
                actual = {(int(o), str(k)): int(a) for o, k, a in conn.execute(ACTUAL_SQL, (workspace, store)).fetchall()}
            planned = plan(orders, workspace, store, costs, from_completed, carrier, actual)
            receipt.update(summary(planned["rows"]), skipped=planned["skipped"], carrier_costs_known=len(carrier), actual_costs_known=len(actual))
            statement = upsert_statement()
            for row in planned["rows"]:
                conn.execute(statement, db_values(row))
    except Exception as exc:  # noqa: BLE001  the driver text can carry the host and user: report the class only; the transaction rolled back
        return {**receipt, "status": f"write_failed:{type(exc).__name__}", "written": 0}
    return {**receipt, "status": "applied", "written": len(planned["rows"])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--orders-json", help="read orders from a file instead of the store (tests)")
    args = parser.parse_args()
    receipt = run(os.environ.get("STORE_ORDER_LEDGER") == "apply", args.orders_json)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
