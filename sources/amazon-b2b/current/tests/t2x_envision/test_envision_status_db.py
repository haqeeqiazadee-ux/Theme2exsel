"""envision_status_db.py: the MOQ status rows moq_sync records for the ITScope planner, the table write, the migration.

The PostgreSQL test runs only on a disposable local cluster named by ENVISION_PG_TEST_DSN (an admin DSN); it creates its
own database and never prints the DSN.
"""
from __future__ import annotations

import json
import os
import re
import sys
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import envision_status_db as db
import moq_daily
import moq_sync

MIGRATION = REPO / "supabase" / "migrations" / "20261111200000_envision_catalogue_status.sql"
HEAD = ["ID", "SKU", "Minimum Order Quantity", "MOQ Status"]
OK = "OK - EU to UK target GBP 250 - cost: FMS EU supplier"
DUTY = ("PROVISIONAL - EU to UK target GBP 250 - cost: Set Prices (FMS EU supplier)"
        " - provisional: duty not included (add HS Code)")
NOW, PLAN = "2026-11-11T20:00:00Z", "reports/t2x_envision/moq/moq_plan_x.json"
PG_DSN_ENV = "ENVISION_PG_TEST_DSN"
SECRET = "Sentinel" + "Secret"


def tab(*rows):
    return [HEAD, *[["999", sku, moq, status] for sku, moq, status in rows]]


def product(pid, sku, gtin=None, **meta):
    item = {"id": pid, "sku": sku, "meta_data": [{"key": k, "value": v} for k, v in meta.items()]}
    if gtin is not None:
        item["global_unique_id"] = gtin
    return item


VALUES = tab(("A-1", "20", OK), ("B-2", "", "Needs supplier price"), ("C-3", "", "Needs package size and weight"),
             ("D-4", "", "Not viable: price does not cover the real cost"), ("E-5", "", "DHL: RATE ERROR - HTTP 400"),
             ("F-6", "", ""), ("G-7", "5", DUTY), ("H-8", "1", "OK - x"), ("H-8", "2", "OK - x"),
             ("I-9", "", "something new"), ("J-10", "", "Needs selling price"))
PRODUCTS = [product(1, "a1", "4006381333931"), product(2, "B-2"), product(3, "C-3"), product(4, "D-4"), product(5, "E-5"),
            product(6, "F-6"), product(7, "G-7"), product(8, "H-8"), product(9, "I-9"), product(10, "Z-0"), product(11, ""),
            product(12, "J-10")]


# --------------------------------------------------------------------------- rows


def test_every_store_product_gets_the_status_class_of_its_tab_row():
    rows = db.status_rows(VALUES, PRODUCTS, NOW, PLAN)

    assert {r["store_id"]: r["status"] for r in rows} == {
        1: "ok", 2: "needs_supplier_price", 3: "needs_size", 4: "not_viable", 5: "dhl_error", 6: "awaiting_moq",
        7: "provisional_duty", 8: "conflict", 9: "unknown", 10: "no_row", 11: "no_row", 12: "needs_selling_price"}
    assert all(set(r) == set(db.COLUMNS) and (r["synced_utc"], r["source_plan"]) == (NOW, PLAN) for r in rows)
    assert rows[0]["ean13"] == "4006381333931" and rows[1]["ean13"] is None


def test_the_classes_are_the_ones_the_store_sync_writes_as_ff_moq_status():
    rows = db.status_rows(VALUES, PRODUCTS, NOW, PLAN)
    only_tab_answers = {k: v for k, v in db.by_status(rows).items() if k not in (db.NO_ROW, db.CONFLICT, db.AWAITING_MOQ)}

    assert only_tab_answers == moq_sync.plan(VALUES, PRODUCTS)["by_status"]


def test_the_ean_comes_from_the_store_as_gtin13():
    assert db.store_ean13(product(1, "a", "04006381333931")) == "4006381333931"           # GTIN-14 with a leading 0
    assert db.store_ean13(product(1, "a", "", _global_unique_id="5012345678900")) == "5012345678900"
    assert db.store_ean13(product(1, "a", None, ean="12345678")) == "0000012345678"       # EAN-8, padded like Set Prices
    assert db.store_ean13(product(1, "a", "not a code")) is None and db.store_ean13(product(1, "a")) is None


def test_a_product_fetched_twice_is_one_row_and_rows_are_in_store_id_order():
    rows = db.status_rows(VALUES, [product(9, "I-9"), product(2, "B-2"), product(9, "A-1"), {"sku": "x"}], NOW, PLAN)

    assert [(r["store_id"], r["status"]) for r in rows] == [(2, "needs_supplier_price"), (9, "ok")]


def test_the_migration_allows_exactly_the_statuses_the_writer_writes():
    sql = MIGRATION.read_text(encoding="utf-8")
    listed = re.search(r"status\s+text NOT NULL CHECK \(status IN \(([^)]*)\)\)", sql).group(1)

    assert tuple(re.findall(r"'([a-z_]+)'", listed)) == db.STATUSES
    applied = sql.split("COMMIT;")[0]
    assert "ENABLE ROW LEVEL SECURITY" in applied and "CREATE POLICY" not in applied and "GRANT" not in applied


# --------------------------------------------------------------------------- the write (fake connection)


class Cur:
    def __init__(self, answers):
        self.answers, self.ran = list(answers), []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.ran.append(sql.split()[0])

    def fetchone(self):
        return self.answers.pop(0)

    def executemany(self, sql, rows):
        self.ran.append(("INSERT", len(list(rows))))


class Conn:
    def __init__(self, cur):
        self.cur, self.committed = cur, False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self):
        return self.cur

    def commit(self):
        self.committed = True


def exploding():
    raise AssertionError("no connection may be opened")


def test_the_write_waits_for_the_migration():
    rows = db.status_rows(VALUES, PRODUCTS, NOW, PLAN)
    conn = Conn(Cur([(None,)]))

    assert db.record(rows, connector=lambda: conn) == {"table": db.TABLE, "written": 0, "status": "pending migration"}
    assert conn.cur.ran == ["SELECT"] and not conn.committed


def test_the_write_replaces_the_whole_table_in_one_transaction():
    rows = db.status_rows(VALUES, PRODUCTS, NOW, PLAN)
    conn = Conn(Cur([(db.TABLE,), (len(rows),)]))

    got = db.record(rows, connector=lambda: conn)

    assert conn.cur.ran == ["SELECT", "SET", "LOCK", "SELECT", "DELETE", ("INSERT", len(rows))] and conn.committed
    assert (got["written"], got["replaced"], got["by_status"]["no_row"]) == (len(rows), len(rows), 2)


def test_a_write_that_would_drop_more_than_half_the_rows_is_refused():
    rows = db.status_rows(VALUES, PRODUCTS, NOW, PLAN)
    conn = Conn(Cur([(db.TABLE,), (len(rows) * 3,)]))

    got = db.record(rows, connector=lambda: conn)

    assert got["written"] == 0 and "would shrink" in got["refused"] and "DELETE" not in conn.cur.ran
    assert conn.cur.ran.index("LOCK") < conn.cur.ran.index("SELECT", 1)         # counted under the lock


def test_nothing_or_an_unknown_status_is_refused_before_connecting():
    assert db.record([], connector=exploding)["status"] == "nothing to record"
    bad = [{**db.status_rows(VALUES, PRODUCTS, NOW, PLAN)[0], "status": "new_class"}]
    assert "new_class" in db.record(bad, connector=exploding)["refused"]


def test_a_database_failure_is_reported_by_type_and_never_leaks_the_dsn():
    def boom():
        raise RuntimeError("postgresql://user:" + SECRET + "@host/db")

    got = db.record(db.status_rows(VALUES, PRODUCTS, NOW, PLAN), connector=boom)

    assert got == {"table": db.TABLE, "written": 0, "error": "RuntimeError"} and SECRET not in json.dumps(got)


# --------------------------------------------------------------------------- moq_sync wiring


def test_moq_sync_fetches_the_ean_with_each_product():
    seen = {}

    class Session:
        def get(self, url, params, timeout):
            seen.update(params)
            return type("R", (), {"raise_for_status": lambda self: None, "json": lambda self: []})()

    moq_sync.moq_fetch_products(Session(), "https://store.invalid/wp-json/wc/v3")

    assert "global_unique_id" in seen["_fields"].split(",")


@pytest.mark.parametrize("flag", [True, False])
def test_moq_sync_records_the_statuses_only_when_asked(flag, tmp_path, monkeypatch, capsys):
    recorded = []
    monkeypatch.setattr(moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(moq_sync, "woo", lambda: (object(), "https://store.invalid"))
    monkeypatch.setattr(moq_sync, "moq_read_tab", lambda: VALUES)
    monkeypatch.setattr(moq_sync, "moq_fetch_products", lambda session, api: PRODUCTS)
    monkeypatch.setattr(db, "record", lambda rows: recorded.append(rows) or {"table": db.TABLE, "written": len(rows)})
    monkeypatch.setattr(sys, "argv", ["moq_sync.py", "--out", str(tmp_path), *(["--record-status"] if flag else [])])

    assert moq_sync.main() == 0
    receipt = json.loads(capsys.readouterr().out.strip().splitlines()[-1])

    assert receipt["mode"] == "dry_run" and not list(tmp_path.glob("moq_receipt_*"))
    if flag:
        assert receipt["status_table"] == {"table": db.TABLE, "written": len(PRODUCTS)}
        assert [r["store_id"] for r in recorded[0]] == sorted(p["id"] for p in PRODUCTS)
        assert recorded[0][0]["source_plan"] == receipt["plan"]
    else:
        assert "status_table" not in receipt and not recorded


def daily_run(calls, dry_deltas):
    """moq_daily's run(): scripted receipts; a recording dry run answers with its status_table."""
    def run(name, *args):
        calls.append((name, *args))
        if name == "moq_feed.py":
            return 0, {"counts": {}}
        if "--execute" not in args:
            return 0, {"deltas": dry_deltas, "plan": "p", **({"status_table": {"written": 3}} if "--record-status" in args else {})}
        return 0, {"written": 10}
    return run


@pytest.mark.parametrize("deltas", [0, 40])
def test_an_executed_daily_cycle_records_the_statuses_once_even_with_nothing_to_send(deltas):
    calls = []

    result = moq_daily.cycle(True, daily_run(calls, deltas), lambda: "20261111T000000Z", lambda: "receipt.json")

    dry_runs = [c for c in calls if c[0] == "moq_sync.py" and "--execute" not in c]
    assert result["status"] == "ok" and dry_runs[0] == ("moq_sync.py", "--record-status")
    assert all("--record-status" not in c for c in dry_runs[1:]) and result["steps"][1]["status_table"] == {"written": 3}


def test_a_dry_daily_cycle_never_records():
    calls = []

    moq_daily.cycle(False, daily_run(calls, 40), lambda: "", lambda: "")

    assert calls and all("--record-status" not in c for c in calls)


# --------------------------------------------------------------------------- PostgreSQL (disposable cluster only)


@pytest.fixture(scope="module")
def pg_dsn():
    admin = os.environ.get(PG_DSN_ENV)
    if not admin:
        pytest.skip(f"{PG_DSN_ENV} not set (disposable local cluster only)")
    psycopg = pytest.importorskip("psycopg")
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    parts = conninfo_to_dict(admin)
    if str(parts.get("host") or "") not in ("127.0.0.1", "localhost", "::1"):
        raise RuntimeError(f"{PG_DSN_ENV}_NOT_LOCAL")        # never echo the DSN: it may name a live database
    name = f"envision_status_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
    dsn = make_conninfo(**{**parts, "dbname": name})
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("CREATE SCHEMA app")
        for _ in range(2):                                     # the migration is idempotent
            conn.execute(MIGRATION.read_text(encoding="utf-8"))
    yield dsn
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def test_the_real_table_takes_the_rows_and_refuses_a_short_replace(pg_dsn):
    import psycopg

    def connect():
        return psycopg.connect(pg_dsn, connect_timeout=10)

    rows = db.status_rows(VALUES, PRODUCTS, NOW, PLAN)
    assert db.record(rows, connector=connect)["written"] == len(rows)
    assert db.record(rows, connector=connect)["replaced"] == len(rows)       # a second day replaces, never appends
    with connect() as conn:
        held = conn.execute("SELECT store_id, ean13, status FROM app.envision_catalogue_status ORDER BY store_id").fetchall()
        rls = conn.execute("SELECT relrowsecurity FROM pg_class WHERE oid = 'app.envision_catalogue_status'::regclass").fetchone()
    assert [(s, e, st) for s, e, st in held] == [(r["store_id"], r["ean13"], r["status"]) for r in rows] and rls == (True,)

    assert "would shrink" in db.record(rows[:2], connector=connect)["refused"]
    with connect() as conn:
        assert conn.execute("SELECT count(*) FROM app.envision_catalogue_status").fetchone() == (len(rows),)
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute("INSERT INTO app.envision_catalogue_status VALUES (99, 'x', NULL, 'bogus', now(), 'p')")


def test_a_second_writer_waits_for_the_first_and_counts_what_it_committed(pg_dsn):
    """Codex PR 237 round 1: without the lock, B counted the old rows, passed the shrink guard and collided with A."""
    import threading

    import psycopg

    def connect():
        return psycopg.connect(pg_dsn, connect_timeout=10)

    def ok_rows(ids):
        return [{"store_id": i, "sku": f"S{i}", "ean13": None, "status": "ok", "synced_utc": NOW, "source_plan": PLAN}
                for i in ids]

    assert db.record(ok_rows(range(1, 11)), connector=connect)["written"] == 10
    first = connect()                                         # writer A: replaces 10 rows with 40, not committed yet
    first.execute(f"LOCK TABLE {db.TABLE} IN EXCLUSIVE MODE")
    first.execute(f"DELETE FROM {db.TABLE}")
    with first.cursor() as cur:
        cur.executemany(db.insert_sql(), ok_rows(range(1, 41)))
    second: dict = {}
    writer = threading.Thread(target=lambda: second.update(db.record(ok_rows(range(1, 16)), connector=connect)))
    writer.start()
    writer.join(timeout=2)

    assert writer.is_alive()                                  # B waits for A's replacement
    first.commit()
    first.close()
    writer.join(timeout=30)

    assert second == {"table": db.TABLE, "written": 0, "refused": "would shrink 40 rows to 15"}
    with connect() as conn:
        assert conn.execute(f"SELECT count(*) FROM {db.TABLE}").fetchone() == (40,)
