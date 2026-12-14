"""MOQ status of every Envision store product into Supabase (CRM project, app.envision_catalogue_status).

The ITScope planner reads ``(ean13, status)`` from this table to plan supplier-price lookups for the Envision
catalogue (Scraper-app services/feed-management/itscope/envision_source.py; its token_budget.json plans ``ok``
hourly, ``needs_supplier_price``, ``needs_size``, ``needs_selling_price`` and ``provisional_duty`` daily, and every
other status every 30 days). One row per published store product: the status class of its Product Metadata tab
row (``moq_sync.status_class``, the class ``desired_meta`` stores as ``ff_moq_status``), or ``no_row``,
``conflict`` or ``awaiting_moq`` when the tab has no usable answer for it.

moq_sync.py writes it with ``--record-status``; moq_daily.py passes that on the first dry run of every executed
cycle, so the table follows the tab once a day even when nothing in the store changes. Each write replaces the
whole table in one transaction, so a reader sees one complete snapshot, and takes the table's EXCLUSIVE lock
first, so two writers never interleave. A write that would drop more than half of the rows is refused: a short
product fetch must not empty the planner's input. The table is created by
supabase/migrations/20261111200000_envision_catalogue_status.sql, which runs only after Codex passes it; until
then every write records "pending migration" and the sync carries on. The DSN is never printed: a failure is
recorded as its exception type only.
"""
from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moq_sync
import set_prices_db
import upi_keys
from set_prices_sources import normalise_ean

TABLE = "app.envision_catalogue_status"
COLUMNS = ("store_id", "sku", "ean13", "status", "synced_utc", "source_plan")
NO_ROW, CONFLICT, AWAITING_MOQ = "no_row", "conflict", "awaiting_moq"
#: Every status a row can hold; the migration's CHECK list is the same tuple (a test compares them).
STATUSES = (*(name for _prefix, name in moq_sync.STATUS_CLASSES), "provisional_duty", "unknown", AWAITING_MOQ, CONFLICT,
            NO_ROW)
MAX_DROP_SHARE = 0.5
LOCK_TIMEOUT = "30s"     # a writer waiting longer than this for another writer's replacement gives up (LockNotAvailable)
EAN_META_KEYS = ("_global_unique_id", "ean", "_ean")


def store_ean13(product: dict[str, Any]) -> str | None:
    """The product's EAN as GTIN-13: Woo's global_unique_id, else the EAN meta keys set_prices.py reads too."""
    raw = product.get("global_unique_id") or next(
        (m.get("value") for m in product.get("meta_data", []) if m.get("key") in EAN_META_KEYS), "")
    return normalise_ean(raw)


def product_status(row: dict[str, Any] | None) -> str:
    """The status of one store product from its tab row, as moq_sync.plan reads the same row."""
    if not row:
        return NO_ROW
    if row["status"] == "CONFLICT":
        return CONFLICT
    if not str(row["status"]).strip():
        return AWAITING_MOQ
    return moq_sync.status_class(row["status"])


def listing_ids(product: dict[str, Any]) -> dict[str, Any]:
    """The identifiers the UPI resolves a store product (listing) by: its stamp, then its GTIN (contract section 6)."""
    meta = {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}
    return {"universal_id": meta.get(upi_keys.STAMP_META), "gtin": meta.get(upi_keys.GTIN14_META) or store_ean13(product)}


def listing_upi(products: Iterable[dict[str, Any]], fetch: Any = None) -> tuple[dict[int, dict[str, Any]] | None, dict[str, Any]]:
    """UPI migration M11 (dark until ENVISION_UPI_IDENTITY=1): {store_id: {product_key, upi_status}} for every store product, and a
    receipt. Off: (None, {}). The UPI being unreachable gives every listing NULL with status UNKNOWN; the sync carries on."""
    if not upi_keys.enabled():
        return None, {}
    listings = {int(p["id"]): listing_ids(p) for p in products if p.get("id")}
    try:
        keys = (fetch or upi_keys.fetch_listing_keys)(listings)
    except Exception as exc:  # noqa: BLE001 - class only (a driver message can carry the DSN)
        return upi_keys.unresolved_listing(listings), {"listings": len(listings), "error": type(exc).__name__}
    return keys, {"listings": len(listings), "resolved": sum(1 for v in keys.values() if v.get("product_key") is not None)}


def status_rows(values: list[list[Any]], products: Iterable[dict[str, Any]], synced_utc: str,
                source_plan: str, upi: dict[int, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """One row per store product (the last copy wins if the fetch returned a product twice), in store id order. With upi (M11),
    each row also carries its listing's product_key and upi_status."""
    tab = moq_sync.moq_tab_rows(values)
    rows: dict[int, dict[str, Any]] = {}
    for product in products:
        if not product.get("id"):
            continue
        key = moq_sync.norm_sku(product.get("sku"))
        rows[int(product["id"])] = {
            "store_id": int(product["id"]), "sku": str(product.get("sku") or ""), "ean13": store_ean13(product),
            "status": product_status(tab.get(key) if key else None), "synced_utc": synced_utc, "source_plan": source_plan}
        if upi is not None:
            rows[int(product["id"])] |= upi_keys.upi_fields(upi.get(int(product["id"])) or {"upi_status": "UNKNOWN"})
    return [rows[k] for k in sorted(rows)]


def by_status(rows: Iterable[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return dict(sorted(counts.items()))


def insert_sql(columns: tuple[str, ...] = COLUMNS) -> str:
    return f"INSERT INTO {TABLE} ({', '.join(columns)}) VALUES ({', '.join(f'%({c})s' for c in columns)})"


def record(rows: list[dict[str, Any]], connector: Any = set_prices_db.connect) -> dict[str, Any]:
    """Replace the table with ``rows`` in one transaction. Never raises: the store sync is never held up by it."""
    if not rows:
        return {"table": TABLE, "written": 0, "status": "nothing to record"}
    unknown = sorted({str(r.get("status")) for r in rows} - set(STATUSES))
    if unknown:
        return {"table": TABLE, "written": 0, "refused": f"status outside the table's list: {unknown[:3]}"}
    try:
        with connector() as conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass(%s)", (TABLE,))
            if cur.fetchone()[0] is None:
                return {"table": TABLE, "written": 0, "status": "pending migration"}
            # One replacement at a time (Codex PR 237 round 1): a second writer waits here until the first commits, then
            # counts what it committed. EXCLUSIVE mode still lets plain readers (the ITScope planner) read the old snapshot.
            cur.execute(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'")
            cur.execute(f"LOCK TABLE {TABLE} IN EXCLUSIVE MODE")
            cur.execute(f"SELECT count(*) FROM {TABLE}")
            held = int(cur.fetchone()[0])
            if held and len(rows) < held * (1 - MAX_DROP_SHARE):
                return {"table": TABLE, "written": 0, "refused": f"would shrink {held} rows to {len(rows)}"}
            upi = all(c in rows[0] for c in upi_keys.UPI_COLUMNS) and upi_keys.columns_present(cur, TABLE)
            cur.execute(f"DELETE FROM {TABLE}")
            cur.executemany(insert_sql(COLUMNS + upi_keys.UPI_COLUMNS if upi else COLUMNS),
                            rows if upi else [{c: r[c] for c in COLUMNS} for r in rows])
            conn.commit()
    except BaseException as exc:  # noqa: BLE001 - SystemExit from require_dsn included; never echo the message (DSN)
        return {"table": TABLE, "written": 0, "error": type(exc).__name__}
    return {"table": TABLE, "written": len(rows), "replaced": held, "by_status": by_status(rows)}
