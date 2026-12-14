"""Read-only pull of FMS identity columns (fms_master_products, fms_daily_products) to $IDSTAMP_DIR/fms_ids.json."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(os.environ.get("IDSTAMP_DIR", "C:/q/icqa/identity_stamp_20261112"))
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision"))
import moq_sync  # noqa: E402
import set_prices_sources as sps  # noqa: E402

moq_sync.moq_load_env()


def main() -> int:
    problems: list[str] = []
    try:
        with sps.connect("FMS_DATABASE_URL", problems) as conn:
            if conn is None:
                print("unavailable")  # problems may name the env var only; never printed
                return 2
            conn.execute("set statement_timeout = '10min'")
            fm = sps._rows(conn, "select id, mpn, brand, ean, asin from public.fms_master_products")
            fd = sps._rows(conn, "select product_id, mpn, brand, ean, asin from public.fms_daily_products "
                                 "where coalesce(ean,'') <> '' or coalesce(asin,'') <> ''")
    except BaseException as exc:  # noqa: BLE001 - print the class only; a psycopg message can carry the DSN
        print("query failed:", type(exc).__name__)
        return 3
    (OUT / "fms_ids.json").write_text(json.dumps({"master": fm, "daily": fd}, default=str), encoding="utf-8")
    print("fms master", len(fm), "daily", len(fd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
