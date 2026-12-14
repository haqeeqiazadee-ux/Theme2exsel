"""Phase 3: engine -> WooCommerce price sync planner.

This is the permanent delta-only price sync loop scaffold. DRY-RUN is the
DEFAULT and performs no WooCommerce writes and no state advancement. It reads
the current pricing engine output, joins it to the Phase 0 Woo catalog snapshot,
plans /products/batch update payloads in 100-item chunks, and writes a receipt.

--execute writes to one store only, envision-connect.com, and only with a same-day acknowledgement file naming
the founder request, the store, this dry run's hash and the hold-list rule (see ack_problems). Without it: exits 2.

Envision is priced ex VAT (woocommerce_prices_include_tax=no) while the engine's UK figures are VAT inclusive, so its
recommendation is divided by the UK VAT rate before any comparison. A row is written only if its EAN has a fresh FMS offer
(v_fms_sellable_offers, age within MAX_OFFER_AGE_DAYS). A move over HOLD_MOVE_FRACTION of the live price goes to the hold
list instead of the store. The comparison is always with the live price, so a second run writes nothing.

Usage:
  python roadmap/phase3/woo_price_sync_loop.py
  python roadmap/phase3/woo_price_sync_loop.py --store EU_envision-connect             # Envision dry run
  python roadmap/phase3/woo_price_sync_loop.py --store EU_envision-connect --execute --ack <file> [--limit 10]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "data" / "processed" / "next_gen_outputs"
PRICE_CSV = OUTPUT_DIR / "Woo_Price_Recommendations.csv"
CATALOG_DB = ROOT / "reports" / "roadmap" / "phase0" / "catalog_snapshots.sqlite"
REPORT_DIR = ROOT / "reports" / "roadmap" / "phase3"
STATE_DB = REPORT_DIR / "woo_sync_state.sqlite"

BATCH_CAP = 100
PRICE_EPSILON = Decimal("0.01")
CENT = Decimal("0.01")
BLOCK_MSG = "BLOCKED: M2 founder gate"
FOUNDER_REQUEST = "THEME2EXSEL_ENVISION_FULL_BUILD_20261104"
ENVISION_STORE = "EU_envision-connect"
ENVISION_COUNTRIES = {"UK"}
UK_VAT_DIVISOR = Decimal("1.20")
MAX_OFFER_AGE_DAYS = 14
HOLD_MOVE_FRACTION = Decimal("0.25")
HOLD_RULE = "moves over 25% of the live price go to the hold list"

STORE_CONFIGS: dict[str, dict[str, Any]] = {
    "UK_fairfields": {"prefix": "WOO_UK", "countries": {"UK"}},
    "EU_envision-connect": {"prefix": "WOO_EU", "countries": {"DE", "FR", "ES", "IT"}},
}
COUNTRY_TO_STORE = {
    country: store
    for store, config in STORE_CONFIGS.items()
    for country in config["countries"]
}

_ZERO_WIDTH = re.compile(r"[â€‹â€Œâ€ï»¿Â ]")
_WS = re.compile(r"\s+")
_DIGITS = re.compile(r"\D")


@dataclass(frozen=True)
class Recommendation:
    store: str
    country: str
    ean: str
    ean_key: str
    asin: str
    title: str
    price: Decimal
    row_number: int


@dataclass(frozen=True)
class CatalogProduct:
    store: str
    product_id: int
    sku: str
    ean: str
    ean_source: str


# --------------------------------------------------------------------------- #
# environment / small helpers
# --------------------------------------------------------------------------- #
def load_env_local() -> None:
    """Load .env.local for standalone runs, matching the Phase 1 Woo scripts."""
    env_path = ROOT / ".env.local"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip().strip('"').strip("'")


def clean_text(value: Any) -> str:
    text = _ZERO_WIDTH.sub(" ", str(value or ""))
    return _WS.sub(" ", text).strip()


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ean_digits(value: Any) -> str:
    return _DIGITS.sub("", str(value or ""))


def ean_key(value: Any) -> str:
    digits = ean_digits(value)
    if not digits:
        return ""
    return digits.lstrip("0") or "0"


def display_ean(value: Any) -> str:
    digits = ean_digits(value)
    if not digits or not (8 <= len(digits) <= 14):
        return ""
    if len(digits) < 13:
        return digits.zfill(13)
    return digits


def parse_price(value: Any) -> Decimal | None:
    text = str(value or "").strip().replace(",", "")
    if not text:
        return None
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return None
    if parsed <= 0:
        return None
    return parsed.quantize(CENT, rounding=ROUND_HALF_UP)


def price_str(value: Decimal) -> str:
    return f"{value.quantize(CENT, rounding=ROUND_HALF_UP):.2f}"


# --------------------------------------------------------------------------- #
# state / source loading
# --------------------------------------------------------------------------- #
def ensure_state_db(path: Path = STATE_DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    table_exists = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'synced_prices'"
    ).fetchone()
    if table_exists:
        columns = {row[1] for row in con.execute("PRAGMA table_info(synced_prices)")}
        if "ean" not in columns and "product_ref" in columns:
            con.execute("ALTER TABLE synced_prices RENAME TO synced_prices_legacy")
            con.execute(
                """
                CREATE TABLE synced_prices (
                    store TEXT NOT NULL,
                    ean TEXT NOT NULL,
                    last_price REAL NOT NULL,
                    last_synced_utc TEXT NOT NULL,
                    PRIMARY KEY (store, ean)
                )
                """
            )
            con.execute(
                """
                INSERT OR REPLACE INTO synced_prices (store, ean, last_price, last_synced_utc)
                SELECT store, product_ref, last_price, last_synced_utc
                FROM synced_prices_legacy
                WHERE TRIM(COALESCE(store, '')) <> ''
                  AND TRIM(COALESCE(product_ref, '')) <> ''
                """
            )
            con.execute("DROP TABLE synced_prices_legacy")
            con.commit()

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS synced_prices (
            store TEXT NOT NULL,
            ean TEXT NOT NULL,
            last_price REAL NOT NULL,
            last_synced_utc TEXT NOT NULL,
            PRIMARY KEY (store, ean)
        )
        """
    )
    con.commit()
    return con


def load_state(con: sqlite3.Connection) -> dict[tuple[str, str], dict[str, Any]]:
    state: dict[tuple[str, str], dict[str, Any]] = {}
    for store, ean, last_price, last_synced_utc in con.execute(
        "SELECT store, ean, last_price, last_synced_utc FROM synced_prices"
    ):
        price = parse_price(last_price)
        state[(store, display_ean(ean) or clean_text(ean))] = {
            "last_price": price,
            "last_synced_utc": last_synced_utc,
        }
    return state


def load_price_recommendations(path: Path = PRICE_CSV) -> tuple[list[Recommendation], dict[str, Counter], Counter]:
    if not path.exists():
        raise FileNotFoundError(f"missing price recommendation CSV: {path}")

    rows: list[Recommendation] = []
    skipped_by_store: dict[str, Counter] = {
        store: Counter({"not_in_store": 0, "no_price": 0}) for store in STORE_CONFIGS
    }
    skipped_global: Counter = Counter()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row_number, row in enumerate(reader, start=2):
            country = clean_text(row.get("country")).upper()
            store = COUNTRY_TO_STORE.get(country)
            if not store:
                skipped_global["no_store_config"] += 1
                continue

            price = parse_price(row.get("recommended_price_single"))
            if price is None:
                skipped_by_store[store]["no_price"] += 1
                continue

            ean = display_ean(row.get("ean"))
            key = ean_key(row.get("ean"))
            if not ean or not key:
                skipped_global["missing_or_invalid_ean"] += 1
                continue

            rows.append(
                Recommendation(
                    store=store,
                    country=country,
                    ean=ean,
                    ean_key=key,
                    asin=clean_text(row.get("asin")).upper(),
                    title=clean_text(row.get("title")),
                    price=price,
                    row_number=row_number,
                )
            )
    return rows, skipped_by_store, skipped_global


def choose_store_recommendations(rows: list[Recommendation]) -> tuple[list[Recommendation], Counter]:
    """Collapse duplicate store+EAN rows; choose the highest price for margin safety."""
    grouped: dict[tuple[str, str], list[Recommendation]] = defaultdict(list)
    for row in rows:
        grouped[(row.store, row.ean_key)].append(row)

    selected: list[Recommendation] = []
    skipped: Counter = Counter()
    for duplicates in grouped.values():
        if len(duplicates) == 1:
            selected.append(duplicates[0])
            continue

        ordered = sorted(
            duplicates,
            key=lambda item: (item.price, item.country, item.row_number),
            reverse=True,
        )
        keep = ordered[0]
        selected.append(keep)
        for item in ordered[1:]:
            if abs(item.price - keep.price) > PRICE_EPSILON:
                skipped["duplicate_store_ean_price_conflict"] += 1
            else:
                skipped["duplicate_store_ean_same_price"] += 1

    selected.sort(key=lambda item: (item.store, item.ean, item.row_number))
    return selected, skipped


def load_catalog_index(path: Path = CATALOG_DB) -> tuple[dict[tuple[str, str], CatalogProduct], Counter]:
    if not path.exists():
        raise FileNotFoundError(f"missing catalog snapshot DB: {path}")

    raw: dict[tuple[str, str], list[CatalogProduct]] = defaultdict(list)
    con = sqlite3.connect(path)
    try:
        for store, product_id, sku, ean, ean_source in con.execute(
            """
            SELECT store, id, sku, ean, ean_source
            FROM products
            WHERE TRIM(COALESCE(ean, '')) <> ''
            """
        ):
            key = ean_key(ean)
            if not key:
                continue
            raw[(store, key)].append(
                CatalogProduct(
                    store=store,
                    product_id=int(product_id),
                    sku=clean_text(sku),
                    ean=display_ean(ean) or clean_text(ean),
                    ean_source=clean_text(ean_source),
                )
            )
    finally:
        con.close()

    index: dict[tuple[str, str], CatalogProduct] = {}
    skipped: Counter = Counter()
    for key, products in raw.items():
        unique_ids = {item.product_id for item in products}
        if len(unique_ids) > 1:
            skipped["ambiguous_catalog_ean"] += 1
            continue
        index[key] = products[0]
    return index, skipped


# --------------------------------------------------------------------------- #
# planning
# --------------------------------------------------------------------------- #
def build_delta(
    rec: Recommendation,
    product: CatalogProduct,
    state_row: dict[str, Any] | None,
) -> dict[str, Any] | None:
    previous_price = state_row.get("last_price") if state_row else None
    if previous_price is None:
        reason = "new_product"
        price_delta: Decimal | None = None
    else:
        price_delta = rec.price - previous_price
        if abs(price_delta) <= PRICE_EPSILON:
            return None
        reason = "price_changed"

    return {
        "ean": rec.ean,
        "woo_product_id": product.product_id,
        "sku": product.sku,
        "match_source": product.ean_source,
        "source_country": rec.country,
        "asin": rec.asin,
        "title": rec.title,
        "previous_price": price_str(previous_price) if previous_price is not None else None,
        "regular_price": price_str(rec.price),
        "price_delta": price_str(price_delta) if price_delta is not None else None,
        "reason": reason,
    }


def chunk_payloads(deltas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for idx in range(0, len(deltas), BATCH_CAP):
        items = deltas[idx:idx + BATCH_CAP]
        update_payload = [
            {"id": item["woo_product_id"], "regular_price": item["regular_price"]}
            for item in items
        ]
        chunks.append(
            {
                "chunk_index": len(chunks) + 1,
                "endpoint": "POST /wp-json/wc/v3/products/batch",
                "chunk_size_cap": BATCH_CAP,
                "count": len(items),
                "payload": {"update": update_payload},
            }
        )
    return chunks


def plan_sync() -> dict[str, Any]:
    load_env_local()
    stamp = utc_stamp()

    state_con = ensure_state_db()
    try:
        state = load_state(state_con)
    finally:
        state_con.close()

    rec_rows, skipped_by_store, rec_skipped = load_price_recommendations()
    rec_rows, duplicate_skipped = choose_store_recommendations(rec_rows)
    catalog, catalog_skipped = load_catalog_index()

    global_skipped: Counter = Counter()
    global_skipped.update(rec_skipped)
    global_skipped.update(duplicate_skipped)
    global_skipped.update(catalog_skipped)

    deltas_by_store: dict[str, list[dict[str, Any]]] = {store: [] for store in STORE_CONFIGS}
    considered_by_store: Counter = Counter()

    for rec in rec_rows:
        considered_by_store[rec.store] += 1
        product = catalog.get((rec.store, rec.ean_key))
        if product is None:
            skipped_by_store[rec.store]["not_in_store"] += 1
            global_skipped["not_in_store"] += 1
            continue

        delta = build_delta(rec, product, state.get((rec.store, rec.ean)))
        if delta is None:
            global_skipped["unchanged_state"] += 1
            continue
        deltas_by_store[rec.store].append(delta)

    store_reports: list[dict[str, Any]] = []
    for store in STORE_CONFIGS:
        deltas = deltas_by_store[store]
        chunks = chunk_payloads(deltas)
        store_reports.append(
            {
                "store": store,
                "deltas": deltas,
                "chunks": chunks,
                "skipped": {
                    "not_in_store": int(skipped_by_store[store]["not_in_store"]),
                    "no_price": int(skipped_by_store[store]["no_price"]),
                },
                "delta_count": len(deltas),
                "considered_recommendations": considered_by_store[store],
            }
        )

    report = {
        "artifact_type": "phase3_woo_price_sync_dryrun",
        "task_id": "woo-sync-002",
        "lane": 3,
        "task_type": "implementation",
        "generated_at_utc": stamp,
        "dry_run": True,
        "live_writes": False,
        "state_db": str(STATE_DB),
        "sources": {
            "price_recommendations_csv": str(PRICE_CSV),
            "catalog_snapshot_db": str(CATALOG_DB),
        },
        "batch_cap": BATCH_CAP,
        "stores": store_reports,
        "skipped": dict(sorted(global_skipped.items())),
        "notes": "--execute is blocked pending founder live-write approval (M2 gate). "
                 "Dry-run does not advance synced_prices state.",
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"woo_sync_dryrun_{stamp}.json"
    report["dryrun_path"] = str(report_path)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def viable_recommendation(row: dict[str, Any]) -> bool:
    return clean_text(row.get("viability_status")).lower() != "not_viable"


def envision_price(recommended: Decimal) -> Decimal:
    """The ex-VAT store price for a VAT-inclusive UK engine figure."""
    return (recommended / UK_VAT_DIVISOR).quantize(CENT, rounding=ROUND_HALF_UP)


def classify_envision_row(price: Decimal, live: Decimal | None, offer_age_days: int | None) -> str:
    """write | unchanged | hold | no_live_price | stale_offer | no_fresh_offer. Every row lands in exactly one of them."""
    if offer_age_days is None:
        return "no_fresh_offer"
    if offer_age_days > MAX_OFFER_AGE_DAYS:
        return "stale_offer"
    if live is None or live <= 0:
        return "no_live_price"
    if abs(price - live) <= PRICE_EPSILON:
        return "unchanged"
    if abs(price - live) / live > HOLD_MOVE_FRACTION:
        return "hold"
    return "write"


def plan_envision(recommendations: list[dict[str, Any]], catalog: dict[str, int], live_prices: dict[int, Decimal], offer_ages: dict[str, int]) -> dict[str, Any]:
    """Pure: recommendation rows, EAN key -> product id, product id -> live price, EAN key -> freshest offer age in days."""
    buckets: dict[str, list[dict[str, Any]]] = {k: [] for k in ("write", "unchanged", "hold", "no_live_price", "stale_offer", "no_fresh_offer")}
    skipped: Counter = Counter()
    seen: set[int] = set()
    for row in recommendations:
        if clean_text(row.get("country")).upper() not in ENVISION_COUNTRIES:
            skipped["other_country"] += 1
            continue
        if not viable_recommendation(row):
            skipped["not_viable"] += 1
            continue
        recommended = parse_price(row.get("recommended_price_single"))
        key = ean_key(row.get("ean"))
        if recommended is None or not key:
            skipped["no_price_or_ean"] += 1
            continue
        product_id = catalog.get(key)
        if product_id is None:
            skipped["not_in_store"] += 1
            continue
        if product_id in seen:
            skipped["duplicate_product"] += 1
            continue
        seen.add(product_id)
        price = envision_price(recommended)
        live = live_prices.get(product_id)
        kind = classify_envision_row(price, live, offer_ages.get(key))
        buckets[kind].append({"id": product_id, "ean": key, "regular_price": price_str(price), "live_price": price_str(live) if live else None, "offer_age_days": offer_ages.get(key)})
    return {"buckets": buckets, "skipped": dict(sorted(skipped.items())), "counts": {k: len(v) for k, v in buckets.items()}}


def envision_plan_hash(plan: dict[str, Any]) -> str:
    rows = sorted((r["id"], r["regular_price"]) for r in plan["buckets"]["write"])
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()


def ack_problems(ack: dict[str, Any], today: str, plan_hash: str) -> list[str]:
    """Why this acknowledgement cannot authorise a write. Empty means it can."""
    problems = []
    if ack.get("date") != today:
        problems.append("ack is not dated today")
    if ack.get("founder_request") != FOUNDER_REQUEST:
        problems.append("ack does not name the founder request")
    if ack.get("store") != ENVISION_STORE:
        problems.append("ack does not name Envision as the only store")
    if ack.get("dryrun_hash") != plan_hash:
        problems.append("ack does not name this dry run's hash")
    if ack.get("hold_rule") != HOLD_RULE:
        problems.append("ack does not state the hold-list rule")
    return problems


def woo_session(prefix: str = "WOO_EU") -> tuple[Any, str]:
    import requests  # noqa: PLC0415

    session = requests.Session()
    session.auth = (os.environ[f"{prefix}_CONSUMER_KEY"], os.environ[f"{prefix}_CONSUMER_SECRET"])
    return session, os.environ[f"{prefix}_BASE_URL"].rstrip("/") + "/wp-json/wc/v3"


def fetch_live_prices(session: Any, api: str) -> dict[int, Decimal]:
    out: dict[int, Decimal] = {}
    page = 1
    while True:
        resp = session.get(f"{api}/products", params={"per_page": BATCH_CAP, "page": page, "status": "publish", "_fields": "id,regular_price"}, timeout=120)
        resp.raise_for_status()
        rows = resp.json()
        for row in rows:
            price = parse_price(row.get("regular_price"))
            if price is not None:
                out[int(row["id"])] = price
        if len(rows) < BATCH_CAP:
            return out
        page += 1


def fresh_offer_ages() -> dict[str, int]:
    """EAN key -> the freshest sellable FMS offer's age in days, through the staleness gate, never around it."""
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import fms_sellable_offers  # noqa: PLC0415
    import psycopg  # noqa: PLC0415

    ages: dict[str, int] = {}
    with psycopg.connect(fms_sellable_offers._dsn(), connect_timeout=20) as conn, conn.cursor() as cur:
        cur.execute(f"""select p.ean, min(o.age_days) from {fms_sellable_offers.SELLABLE_VIEW} o
                        join public.fms_products p on p.id = o.product_id where p.ean is not null group by 1""")
        for ean, age in cur.fetchall():
            key = ean_key(ean)
            if key and age is not None:
                ages[key] = min(int(age), ages.get(key, 10**6))
    return ages


def read_recommendation_tab() -> list[dict[str, Any]]:
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import google_sheets_io  # noqa: PLC0415

    return google_sheets_io.rows_from_values(google_sheets_io.get_values("Woo Price Recommendations", section="output"))


def envision_catalog() -> dict[str, int]:
    index, _skipped = load_catalog_index()
    return {key: int(product.product_id) for (store, key), product in index.items() if store == ENVISION_STORE}


def write_envision(session: Any, api: str, rows: list[dict[str, Any]]) -> list[int]:
    """Price only, one batch at a time, each read back. Returns the ids whose read-back disagreed."""
    bad: list[int] = []
    for start in range(0, len(rows), BATCH_CAP):
        chunk = rows[start:start + BATCH_CAP]
        payload = {"update": [{"id": r["id"], "regular_price": r["regular_price"]} for r in chunk]}
        resp = session.post(f"{api}/products/batch", json=payload, timeout=180)
        resp.raise_for_status()
        back = session.get(f"{api}/products", params={"include": ",".join(str(r["id"]) for r in chunk), "per_page": BATCH_CAP, "_fields": "id,regular_price"}, timeout=120)
        back.raise_for_status()
        got = {int(p["id"]): parse_price(p.get("regular_price")) for p in back.json()}
        bad += [r["id"] for r in chunk if got.get(r["id"]) != parse_price(r["regular_price"])]
    return bad


def run_envision(args: argparse.Namespace) -> int:
    load_env_local()
    session, api = woo_session()
    plan = plan_envision(read_recommendation_tab(), envision_catalog(), fetch_live_prices(session, api), fresh_offer_ages())
    digest = envision_plan_hash(plan)
    stamp = utc_stamp()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"envision_price_plan_{stamp}.json"
    hold_path = REPORT_DIR / f"envision_price_hold_list_{stamp}.json"
    path.write_text(json.dumps({"hash": digest, **plan}, indent=1), encoding="utf-8")
    hold_path.write_text(json.dumps(plan["buckets"]["hold"], indent=1), encoding="utf-8")
    receipt = {"step": "woo_price_sync", "store": ENVISION_STORE, "mode": "dry_run", "hash": digest, "plan": str(path), "hold_list": str(hold_path), "counts": plan["counts"], "skipped": plan["skipped"], "max_offer_age_days": MAX_OFFER_AGE_DAYS}
    if args.execute:
        ack = json.loads(Path(args.ack).read_text(encoding="utf-8")) if args.ack and Path(args.ack).exists() else {}
        problems = ack_problems(ack, datetime.now(timezone.utc).strftime("%Y-%m-%d"), digest)
        if problems:
            print(json.dumps({**receipt, "refused": problems, "message": BLOCK_MSG}))
            return 2
        rows = plan["buckets"]["write"]
        rows = rows[: args.limit] if args.limit else rows
        bad = write_envision(session, api, rows)
        receipt.update(mode="execute", written=len(rows), read_back_failures=bad)
        print(json.dumps(receipt))
        return 1 if bad else 0
    print(json.dumps(receipt))
    return 0


def store_delta(report: dict[str, Any], store: str) -> int:
    for item in report.get("stores", []):
        if item.get("store") == store:
            return int(item.get("delta_count", len(item.get("deltas", []))))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 3 WooCommerce price sync planner.")
    parser.add_argument(
        "--execute",
        action="store_true",
        help="GUARDED: writes Envision only, with --store and a same-day --ack file; every other run exits 2.",
    )
    parser.add_argument("--store", choices=[ENVISION_STORE], help="plan or write Envision alone, against live prices")
    parser.add_argument("--ack", help="the same-day acknowledgement file --execute needs")
    parser.add_argument("--limit", type=int, help="write at most this many rows (the canary)")
    args = parser.parse_args(argv)

    if args.store == ENVISION_STORE:
        try:
            return run_envision(args)
        except Exception as exc:  # noqa: BLE001 -- a broken run must fail closed and concise
            print(f"ERROR: Envision price run failed: {type(exc).__name__}")  # the type only: a driver error can quote the connection string
            return 1
    if args.execute:
        print(BLOCK_MSG)
        return 2

    try:
        report = plan_sync()
    except Exception as exc:  # noqa: BLE001 -- dry-run receipt should fail closed and concise
        print(f"ERROR: dry run failed: {type(exc).__name__}: {str(exc)[:300]}")
        return 1

    print(
        "WOO_SYNC_DRYRUN "
        f"uk_deltas={store_delta(report, 'UK_fairfields')} "
        f"eu_deltas={store_delta(report, 'EU_envision-connect')} "
        f"dryrun_path={report['dryrun_path']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
