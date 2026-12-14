"""Set Prices results into Supabase (CRM project, app.envision_product_pricing), one row per store product, upserted on every apply.

Founder 2026-11-11: each product's price without shipping, its shipping per piece, the store price with shipping included and its
MOQ live in Supabase as well as WooCommerce. The table is created by supabase/migrations/20261111120000_envision_product_pricing.sql,
which runs only after Codex passes it; until then every write records "pending migration" and the apply carries on.
The DSN is never printed: a failure is recorded as its exception type only.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upi_keys  # noqa: E402 - UPI migration M11 (dark until ENVISION_UPI_IDENTITY=1)

ROOT = Path(__file__).resolve().parents[2]
TABLE = "app.envision_product_pricing"
DSN_ENV = "CRM_ADMIN_DATABASE_URL"
SHIP_BASIS = "DHL total for one MOQ shipment (NL warehouse to UK reference postcode) / MOQ"
COLUMNS = ("store_id", "sku", "ean13", "verdict", "price_ex_ship", "ship_unit_ex", "shelf_ex", "shelf_inc", "moq", "stock", "ship_basis",
           "applied_utc", "source_plan")


def pricing_record(row: dict[str, Any], applied_utc: str, source_plan: str, upi: bool = False) -> dict[str, Any]:
    """The table row for one applied plan row. A held product keeps its identity and verdict with the prices empty. With upi (M11),
    the listing's product_key and upi_status too (product_key NULL unless the UPI resolved the listing)."""
    priced = row.get("verdict") == "price"
    return (upi_keys.upi_fields(row) if upi else {}) | {"store_id": int(row["store_id"]), "sku": str(row.get("sku") or ""), "ean13": row.get("ean13") or None,
            "verdict": "price" if priced else "hold",
            "price_ex_ship": row.get("price_ex") if priced else None, "ship_unit_ex": row.get("ship_unit_ex") if priced else None,
            "shelf_ex": row.get("shelf_ex") if priced else None, "shelf_inc": row.get("shelf_inc") if priced else None,
            "moq": row.get("moq") if priced else None, "stock": row.get("stock"), "ship_basis": SHIP_BASIS if priced else None,
            "applied_utc": applied_utc, "source_plan": source_plan}


def upsert_sql(columns: tuple[str, ...] = COLUMNS) -> str:
    cols = ", ".join(columns)
    marks = ", ".join(f"%({c})s" for c in columns)
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c != "store_id")
    return f"INSERT INTO {TABLE} ({cols}) VALUES ({marks}) ON CONFLICT (store_id) DO UPDATE SET {updates}"


def connect() -> Any:
    sys.path.insert(0, str(ROOT / "scripts"))
    import psycopg  # noqa: PLC0415
    from warehouse import _db  # noqa: PLC0415

    return psycopg.connect(_db.require_dsn(DSN_ENV), connect_timeout=30)


def record(rows: list[dict[str, Any]], applied_utc: str, source_plan: str, connector: Any = connect) -> dict[str, Any]:
    """Upsert the applied rows. Never raises: the store is already written, so a database problem is reported, not fatal."""
    if not any(r.get("store_id") for r in rows):
        return {"table": TABLE, "written": 0}
    upi_note: dict[str, Any] = {}
    try:
        with connector() as conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass(%s)", (TABLE,))
            if cur.fetchone()[0] is None:
                return {"table": TABLE, "written": 0, "status": "pending migration"}
            upi = upi_keys.enabled() and upi_keys.columns_present(cur, TABLE)
            if upi_keys.enabled() and not upi:
                upi_note = {"upi": "columns pending migration 20261130180000"}
            records = [pricing_record(r, applied_utc, source_plan, upi) for r in rows if r.get("store_id")]
            cur.executemany(upsert_sql(COLUMNS + upi_keys.UPI_COLUMNS if upi else COLUMNS), records)
            conn.commit()
    except BaseException as exc:  # noqa: BLE001 - SystemExit from require_dsn included; never echo the message (it can hold the DSN)
        return {"table": TABLE, "written": 0, "error": type(exc).__name__}
    return {"table": TABLE, "written": len(records)} | upi_note
