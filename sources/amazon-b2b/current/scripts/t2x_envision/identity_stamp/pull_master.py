"""Read-only pull of inventory.master_product identity columns to $IDSTAMP_DIR/master.json.

The CRM reader role has no access to schema inventory, so this uses CRM_ADMIN_DATABASE_URL in a read-only
session. Errors print only the exception class: a psycopg message can carry the DSN.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(os.environ.get("IDSTAMP_DIR", "C:/q/icqa/identity_stamp_20261112"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision"))
import moq_sync  # noqa: E402

moq_sync.moq_load_env()
import psycopg  # noqa: E402
from warehouse import _db  # noqa: E402

SQL = "select id::text, barcode, barcodes_alt, asin, brand, mpn, title from inventory.master_product"


def main() -> int:
    try:
        conn = psycopg.connect(_db.require_dsn("CRM_ADMIN_DATABASE_URL"), connect_timeout=30,
                               options="-c default_transaction_read_only=on -c statement_timeout=600000")
    except BaseException as exc:  # noqa: BLE001 - never echo the message
        print("connect failed:", type(exc).__name__)
        return 2
    try:
        with conn:
            rows = conn.execute(SQL).fetchall()
    except BaseException as exc:  # noqa: BLE001
        print("query failed:", type(exc).__name__)
        return 3
    out = [dict(zip(("id", "barcode", "alt", "asin", "brand", "mpn", "title"), r)) for r in rows]
    (OUT / "master.json").write_text(json.dumps(out), encoding="utf-8")
    print("master rows", len(out), "with barcode", sum(1 for r in out if r["barcode"]),
          "with mpn", sum(1 for r in out if r["mpn"]), "with asin", sum(1 for r in out if r["asin"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
