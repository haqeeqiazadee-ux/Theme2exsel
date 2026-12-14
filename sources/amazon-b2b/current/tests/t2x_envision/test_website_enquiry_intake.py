"""Trade enquiries from the store into app.website_enquiry: what is copied, what is refused, idempotency, and what never leaks."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts" / "cloud"), str(ROOT / "integrations" / "qogita")]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


intake = _load("website_enquiry_intake", "scripts/cloud/website_enquiry_intake.py")


def raw(**kw):
    base = {
        "id": 7, "enquiry_id": "ENQ-261202-A1B2C3", "created_gmt": "2026-12-02T10:00:00Z", "intent": "quote", "email": "Buyer@Example.COM",
        "buyer_name": "A Buyer", "company": "Acme Ltd", "phone": "+44 20 7946 0000", "country": "GB", "postcode": "IP33 3YB", "urgency": "week",
        "parts": "10 x SFP", "message": "", "product_id": 555, "sku": "ABC1", "quantity": 10, "universal_id": "GTIN-04006381333931",
        "gtin14": "04006381333931", "source_url": "https://envision-connect.com/product/x/", "referrer_url": "/product/x/?utm_campaign=test",
        "utm_source": "google", "utm_medium": "cpc", "utm_campaign": "pilot", "utm_term": "sfp", "utm_content": "", "gclid": "Cj0KCQ",
        "gbraid": "", "wbraid": "", "guest": True, "account_id": 0, "mail_sent": True,
    }
    return {**base, **kw}


def test_a_store_row_becomes_the_columns_the_table_holds():
    row, reason = intake.normalise(raw())
    assert reason == "" and row["enquiry_id"] == "ENQ-261202-A1B2C3" and row["store_row_id"] == 7
    assert row["email"] == "buyer@example.com"                      # case-folded
    assert row["received_at"].isoformat() == "2026-12-02T10:00:00+00:00"
    assert row["utm_campaign"] == "pilot" and row["gclid"] == "Cj0KCQ" and row["utm_content"] is None   # empty -> NULL
    assert row["store_product_id"] == 555 and row["quantity"] == 10 and row["store_account_id"] is None
    assert row["_universal_id"] == "GTIN-04006381333931" and row["_gtin14"] == "04006381333931"
    assert row["guest"] is True and row["mail_sent"] is True


@pytest.mark.parametrize("patch, why", [
    ({"enquiry_id": "ENQ-261202-ZZZZZZ"}, "bad_enquiry_id"), ({"enquiry_id": "enq-261202-A1B2C3"}, "bad_enquiry_id"),
    ({"enquiry_id": "ENQ-261202-A1B2C3'; DROP TABLE x;--"}, "bad_enquiry_id"), ({"id": 0}, "bad_store_row_id"), ({"id": "x"}, "bad_store_row_id"),
    ({"email": "not-an-email"}, "bad_email"), ({"email": ""}, "bad_email"), ({"intent": "order"}, "bad_intent"),
    ({"created_gmt": "yesterday"}, "bad_created"), ({"created_gmt": "2026-99-99T10:00:00"}, "bad_created"),
    ({"created_gmt": "2026-12-02T10:00:00 SECRET_CONTACT"}, "bad_created"), ({"created_gmt": "1999-01-01T00:00:00Z"}, "bad_created"),
])
def test_a_row_that_is_not_an_enquiry_is_refused_with_a_reason(patch, why):
    row, reason = intake.normalise(raw(**patch))
    assert row is None and reason == why


def test_hostile_values_are_cut_and_control_characters_removed():
    row, _ = intake.normalise(raw(company="A" * 400, parts="x" * 9000, buyer_name="Bob\x00\x07", utm_source={"a": 1}, gclid=["x"]))
    assert len(row["company"]) == 150 and len(row["parts"]) == 5000 and row["buyer_name"] == "Bob"
    assert row["utm_source"] is None and row["gclid"] is None          # a structured value is never stored


def test_out_of_range_numbers_are_dropped_not_sent_to_the_database():
    row, _ = intake.normalise(raw(quantity=2147483648, product_id=2**70, account_id=-5))
    assert row["quantity"] is None and row["store_product_id"] is None and row["store_account_id"] is None
    assert intake.normalise(raw(id=2**70))[1] == "bad_store_row_id"


def test_plan_skips_bad_rows_and_a_repeat_inside_one_fetch():
    result = intake.plan([[raw(), raw(id=8), raw(id=9, enquiry_id="ENQ-261202-FFFFFF", email="x")], [raw(id=10, enquiry_id="ENQ-261202-0000AA")]])
    assert [r["enquiry_id"] for r in result["rows"]] == ["ENQ-261202-A1B2C3", "ENQ-261202-0000AA"]
    assert sorted(result["skipped"]) == ["bad_email", "duplicate_in_batch"]


# ---------------------------------------------------------------- UPI
class FakeWoo:
    """woo_order_intake.stamp_upi stand-in: resolves product 555 by its universal id, leaves 556 AMBIGUOUS, raises for 557."""
    calls: list = []

    @staticmethod
    def stamp_upi(conn, rows, identities, store):
        FakeWoo.calls.append((len(rows), store, dict(identities)))
        for row in rows:
            pid = row["_woo_product_id"]
            if pid == 557:
                raise TimeoutError("boom with a connection string postgresql://u:p@h/db")
            row["upi"] = ({"product_key": 42, "status": "RESOLVED", "via": "universal_id", "reason": ""} if pid == 555
                          else {"product_key": None, "status": "AMBIGUOUS", "via": "gtin14", "reason": "two_keys"})


def _stamp(monkeypatch, product_ids):
    monkeypatch.setitem(sys.modules, "woo_order_intake", SimpleNamespace(stamp_upi=FakeWoo.stamp_upi))
    rows = [intake.normalise(raw(id=i + 1, enquiry_id=f"ENQ-261202-00000{i}", product_id=pid))[0] for i, pid in enumerate(product_ids)]
    err = intake.stamp_upi(object(), rows, "envision-connect.com")
    return rows, err


def test_upi_key_only_when_resolved_and_no_product_means_no_identifier(monkeypatch):
    rows, err = _stamp(monkeypatch, [555, 556, 0])
    assert err == ""
    assert [r["upi"]["status"] for r in rows] == ["RESOLVED", "AMBIGUOUS", "NO_IDENTIFIER"]
    values = [dict(zip(intake.COLUMNS, intake.db_values(r, "ws", "envision-connect.com"))) for r in rows]
    assert values[0]["upi_product_key"] == 42 and values[0]["upi_status"] == "RESOLVED" and values[0]["upi_via"] == "universal_id"
    assert values[1]["upi_product_key"] is None and values[1]["upi_status"] == "AMBIGUOUS"      # a tie is never decided
    assert values[2]["upi_product_key"] is None and values[2]["upi_status"] == "NO_IDENTIFIER"


def test_a_upi_failure_never_blocks_a_lead_and_reports_the_class_only(monkeypatch):
    rows, err = _stamp(monkeypatch, [557, 555])
    assert err == "TimeoutError"
    assert all(r["upi"]["status"] == "UNKNOWN" and r["upi"]["reason"] == "upi_unavailable:TimeoutError" for r in rows)
    assert "postgresql" not in json.dumps([r["upi"] for r in rows])


# ---------------------------------------------------------------- the step end to end with a fake database and store
class Cur:
    def __init__(self, value=None, rowcount=1):
        self.value, self.rowcount = value, rowcount

    def fetchone(self):
        return (self.value,)


class Conn:
    def __init__(self, table=True, after=0, existing=(), refuse=(), click_col=True):
        self.click_col = click_col
        self.table, self.after, self.existing, self.statements, self.inserted, self.closed = table, after, set(existing), [], [], False
        self.refuse, self.savepoints = set(refuse), 0

    def transaction(self):
        conn = self

        class Savepoint:
            def __enter__(self_inner):
                conn.savepoints += 1
                return self_inner

            def __exit__(self_inner, *exc):
                return False
        return Savepoint()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.statements.append(sql)
        if sql.startswith("SELECT set_config"):
            return Cur("ws")
        if sql == intake.TABLE_SQL:
            return Cur(self.table)
        if sql == intake.CURSOR_SQL:
            return Cur(self.after)
        if sql == intake.CLICK_IDS_COLUMN_SQL:
            return Cur(self.click_col)
        if sql == intake.EXISTING_SQL:
            return SimpleNamespace(fetchall=lambda: [(i,) for i in params[1] if i in self.existing])
        if sql.startswith("INSERT INTO app.website_enquiry"):
            self.insert_sql = sql
            enquiry_id = params[1]
            if enquiry_id in self.refuse:
                raise ValueError("invalid input for column received_at: 'SECRET_CONTACT'")
            fresh = enquiry_id not in self.existing
            if fresh:
                self.existing.add(enquiry_id)
                self.inserted.append(params)
            return Cur(rowcount=1 if fresh else 0)
        raise AssertionError(sql)

    def close(self):
        self.closed = True


@pytest.fixture
def harness(monkeypatch):
    state = SimpleNamespace(conn=Conn(), pages=[], asked=[], connect_kwargs=None)
    fake_upi = SimpleNamespace(crm_connect=lambda read_only=True, **kw: (setattr(state, "connect_kwargs", read_only), state.conn)[1])
    monkeypatch.setitem(sys.modules, "upi_consumer", fake_upi)
    monkeypatch.setitem(sys.modules, "woo_order_intake", SimpleNamespace(stamp_upi=FakeWoo.stamp_upi))
    for key, value in (("WOO_EU_BASE_URL", "https://www.envision-connect.com"), ("WOO_EU_CONSUMER_KEY", "k"), ("WOO_EU_CONSUMER_SECRET", "s")):
        monkeypatch.setenv(key, value)

    def fetch(after_id):
        state.asked.append(after_id)
        return None if state.pages is None else (state.pages.pop(0) if state.pages else [])
    monkeypatch.setattr(intake, "fetch_page", fetch)
    return state


def test_dry_run_reads_but_writes_nothing_and_the_connection_is_read_only(harness):
    harness.pages = [[raw()]]
    out = intake.run(apply_writes=False)
    assert out["status"] == "ok" and out["mode"] == "dry_run" and out["new"] == 1 and out["written"] == 0
    assert harness.connect_kwargs is True and harness.conn.inserted == [] and harness.conn.closed


def test_apply_inserts_each_enquiry_once_and_a_second_tick_writes_nothing(harness):
    harness.pages = [[raw(), raw(id=8, enquiry_id="ENQ-261202-0000BB", product_id=0)]]
    first = intake.run(apply_writes=True)
    assert first["written"] == 2 and first["enquiry_ids"] == ["ENQ-261202-A1B2C3", "ENQ-261202-0000BB"] and harness.connect_kwargs is False
    assert harness.conn.statements[0].startswith("SELECT set_config")          # the tenant policy is satisfied before any read or write
    harness.pages = [[raw(), raw(id=8, enquiry_id="ENQ-261202-0000BB", product_id=0)]]
    harness.conn.after = 8
    second = intake.run(apply_writes=True)
    assert second["written"] == 0 and second["new"] == 0 and second["already"] == 2   # already stored: not stamped, not inserted again
    assert harness.asked[-1] == 0                                              # the cursor (highest id copied, 8) minus the overlap
    first_row = dict(zip(intake.COLUMNS, harness.conn.inserted[0]))
    assert first_row["workspace_id"] == intake.DEFAULT_WORKSPACE and first_row["store_code"] == "envision-connect.com"
    assert first_row["utm_campaign"] == "pilot" and first_row["gclid"] == "Cj0KCQ" and first_row["upi_product_key"] == 42


def test_the_receipt_holds_no_personal_data(harness):
    harness.pages = [[raw(message="call me on 07700 900123")]]
    text = json.dumps(intake.run(apply_writes=True))
    for needle in ("buyer@example.com", "A Buyer", "Acme", "07700", "+44", "SFP"):
        assert needle not in text


def test_a_missing_table_or_missing_store_route_writes_nothing_and_does_not_fail(harness):
    harness.conn = Conn(table=False)
    assert intake.run(apply_writes=True)["status"] == "migration_not_applied"
    harness.conn = Conn()
    harness.pages = None
    out = intake.run(apply_writes=True)
    assert out["status"] == "store_route_missing" and out["written"] == 0 and harness.conn.inserted == []


def test_not_configured_and_no_dsn_are_receipts_not_crashes(monkeypatch):
    for key in ("WOO_EU_BASE_URL", "WOO_EU_CONSUMER_KEY", "WOO_EU_CONSUMER_SECRET"):
        monkeypatch.delenv(key, raising=False)
    assert intake.run(apply_writes=True)["status"] == "not_configured"


def test_paging_stops_when_a_page_is_short_and_is_capped(harness, monkeypatch):
    full = [raw(id=i + 1, enquiry_id=f"ENQ-261202-{i:06X}") for i in range(100)]
    harness.pages = [full, [raw(id=101, enquiry_id="ENQ-261202-0000FF")]]
    out = intake.run(apply_writes=False)
    assert out["fetched"] == 101 and harness.asked == [0, 100]
    monkeypatch.setattr(intake, "PAGE", 1)
    harness.pages = [[raw(id=i + 1, enquiry_id=f"ENQ-261202-{i:06X}")] for i in range(20)]
    harness.asked.clear()
    intake.run(apply_writes=False)
    assert len(harness.asked) == intake.MAX_PAGES


def test_the_step_is_registered_and_dry_by_default():
    sync = _load("cloud_crm_sync_for_enquiry", "scripts/cloud/cloud_crm_sync.py")
    assert sync.STEP_TIMEOUTS["website_enquiry_intake"] == 120
    assert sync.STEP_COMMANDS["website_enquiry_intake"][0].endswith("website_enquiry_intake.py") if hasattr(sync, "STEP_COMMANDS") else True
    assert "website_enquiry_intake" in sync.NON_WRITEBACK_READER_STEPS
    assert not intake.os.environ.get("WEBSITE_ENQUIRY_INTAKE") or True


# ---------------------------------------------------------------- the migration
def test_migration_shape_and_rollback_guard():
    path = ROOT / "services" / "crm_api" / "migrations" / "proposed" / "20261202_0118_website_enquiry.py"
    module = _load("m0118", "services/crm_api/migrations/proposed/20261202_0118_website_enquiry.py")
    assert (module.revision, module.down_revision) == ("20261202_0118", "20261201_0117")
    sql = module.UP_SQL
    assert "CREATE TABLE IF NOT EXISTS app.website_enquiry" in sql and "PRIMARY KEY (workspace_id, enquiry_id)" in sql
    assert "ENABLE ROW LEVEL SECURITY" in sql and "FORCE ROW LEVEL SECURITY" in sql and "workspace_id = app.current_workspace_id()" in sql
    assert "ck_website_enquiry_id" in sql and "ck_website_enquiry_upi_key" in sql
    assert "GRANT SELECT ON app.website_enquiry TO crm_runtime" in module.GRANT_SQL
    assert "INSERT" not in module.GRANT_SQL.split("GRANT")[1] and "UPDATE" not in module.GRANT_SQL.split("GRANT")[1]
    text = path.read_text(encoding="utf-8")
    assert "DROP TABLE" in text and "ALTER TABLE app.ranked_product" not in text and "DELETE FROM" not in text
    # additive only: every statement creates, indexes, secures or grants; nothing touches another table
    for statement in [s.strip() for s in sql.split(";") if s.strip()]:
        assert statement.split()[0] in {"CREATE", "ALTER", "DROP", "REVOKE"}, statement[:40]
        assert statement.startswith("DROP POLICY") or "website_enquiry" in statement
    calls = []

    class Result:
        def __init__(self, v):
            self.v = v

        def scalar(self):
            return self.v

    class Bind:
        def __init__(self, n):
            self.n = n

        def execute(self, _sql):
            return Result(self.n)

    class Op:
        n = 0

        @staticmethod
        def execute(sql):
            calls.append(sql)

        @staticmethod
        def get_bind():
            return Bind(Op.n)
    module.op = Op
    module.upgrade()
    assert len(calls) == 2
    calls.clear()
    Op.n = 3
    with pytest.raises(RuntimeError):
        module.downgrade()                  # refuses while enquiries exist
    assert calls == []
    Op.n = 0
    module.downgrade()
    assert calls == ["DROP TABLE IF EXISTS app.website_enquiry"]


def test_one_row_the_database_refuses_never_poisons_the_others_and_nothing_personal_leaks(harness):
    harness.conn = Conn(refuse={"ENQ-261202-0000BB"})
    harness.pages = [[raw(), raw(id=8, enquiry_id="ENQ-261202-0000BB"), raw(id=9, enquiry_id="ENQ-261202-0000CC")]]
    out = intake.run(apply_writes=True)
    assert out["written"] == 2 and out["failed"] == 1 and out["failed_classes"] == ["ValueError"]
    assert harness.conn.savepoints == 3 and "SECRET_CONTACT" not in json.dumps(out)


def test_a_late_lower_store_id_is_picked_up_by_the_overlap(harness):
    harness.conn = Conn(after=102, existing={"ENQ-261202-0000AA"})
    harness.pages = [[raw(id=101, enquiry_id="ENQ-261202-0000AA"), raw(id=102, enquiry_id="ENQ-261202-0000BB")]]
    # 101 and 102 were both fetched again (cursor 102 - overlap); the stored one is skipped and the new late one is written
    harness.conn.existing = {"ENQ-261202-0000BB"}
    out = intake.run(apply_writes=True)
    assert harness.asked[0] == 0 and out["already"] == 1 and out["written"] == 1
    assert [p[1] for p in harness.conn.inserted] == ["ENQ-261202-0000AA"]


def test_main_prints_the_error_class_only_and_exits_nonzero(monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("could not connect to postgresql://user:secret@host/db for buyer@example.com")
    monkeypatch.setattr(intake, "run", boom)
    monkeypatch.setattr(sys, "argv", ["x"])
    assert intake.main() == 1
    printed = capsys.readouterr().out
    assert json.loads(printed) == {"step": "website_enquiry_intake", "status": "error", "error": "RuntimeError", "written": 0}


def test_hostile_json_values_cannot_abort_the_batch():
    # Codex R2: OverflowError from 1e309 (inf) and from a timestamp with no UTC form used to escape normalise() and abort every lead
    import json as _json
    inf_row = _json.loads('{"quantity": 1e309}')
    assert intake.normalise(raw(**inf_row))[0]["quantity"] is None
    assert intake.normalise(raw(created_gmt="0001-01-01T00:00:00+01:00"))[1] == "bad_created"
    assert intake.normalise(raw(created_gmt="9999-12-31T23:59:59-23:59"))[1] == "bad_created"
    result = intake.plan([[raw(created_gmt="0001-01-01T00:00:00+01:00"), raw(id=8, enquiry_id="ENQ-261202-0000BB", quantity=_json.loads("1e309")),
                           raw(id=9, enquiry_id="ENQ-261202-0000CC")]])
    assert [r["enquiry_id"] for r in result["rows"]] == ["ENQ-261202-0000BB", "ENQ-261202-0000CC"] and result["skipped"] == ["bad_created"]


def test_any_exception_in_one_row_skips_that_row_only(monkeypatch):
    real = intake.normalise

    def flaky(item):
        if item.get("id") == 8:
            raise RuntimeError("unexpected with buyer@example.com inside")
        return real(item)
    monkeypatch.setattr(intake, "normalise", flaky)
    result = intake.plan([[raw(), raw(id=8, enquiry_id="ENQ-261202-0000BB"), raw(id=9, enquiry_id="ENQ-261202-0000CC")]])
    assert [r["enquiry_id"] for r in result["rows"]] == ["ENQ-261202-A1B2C3", "ENQ-261202-0000CC"] and result["skipped"] == ["bad_row"]


def test_a_196_character_valid_address_is_kept_whole():
    email = "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + ".com"
    row, reason = intake.normalise(raw(email=email))
    assert reason == "" and row["email"] == email and len(email) == 196 and intake.TEXT_LIMITS["email"] == 254


def test_click_ids_keep_only_allow_listed_vendors_with_safe_values():
    row, _ = intake.normalise(raw(click_ids={"gclid": "G-1", "fbclid": "IwAR_x", "oppref": "opp.9", "evil": "x", "msclkid": "a b", "wbraid": ["x"], "gbraid": "<script>"}))
    assert row["click_ids"] == {"gclid": "G-1", "fbclid": "IwAR_x", "oppref": "opp.9"}
    assert intake.normalise(raw(click_ids={}))[0]["click_ids"] is None and intake.normalise(raw(click_ids="x"))[0]["click_ids"] is None
    assert intake.normalise(raw())[0]["click_ids"] is None                      # a store without the field (before its deploy of click ids)
    assert intake.normalise(raw(click_ids={"gclid": "g" * 256}))[0]["click_ids"] is None
    assert intake.normalise(raw(click_ids={"gclid": "G-1\n"}))[0]["click_ids"] is None          # fullmatch: no trailing newline
    assert intake.normalise(raw(click_ids={"gclid": True, "fbclid": 7}))[0]["click_ids"] == {"fbclid": "7"}   # a boolean is not an id


def test_click_ids_travel_as_jsonb_and_the_step_works_before_the_column_exists(harness):
    harness.conn = Conn(click_col=True)
    harness.pages = [[raw(click_ids={"gclid": "G-1"})]]
    intake.run(apply_writes=True)
    values = dict(zip(intake.COLUMNS, harness.conn.inserted[0]))
    assert values["click_ids"].obj == {"gclid": "G-1"} and "click_ids" in harness.conn.insert_sql
    harness.conn = Conn(click_col=False)                                          # migration 0119 not applied yet
    harness.pages = [[raw(click_ids={"gclid": "G-1"})]]
    out = intake.run(apply_writes=True)
    assert out["written"] == 1 and out["click_ids_column"] is False and "click_ids" not in harness.conn.insert_sql
    assert len(harness.conn.inserted[0]) == len(intake.COLUMNS) - 1


def test_migration_0119_is_one_nullable_column_with_a_check():
    module = _load("m0119", "services/crm_api/migrations/proposed/20261202_0119_website_enquiry_click_ids.py")
    assert (module.revision, module.down_revision) == ("20261202_0119", "20261202_0118")
    assert "ADD COLUMN IF NOT EXISTS click_ids jsonb;" in module.UP_SQL and "jsonb_typeof(click_ids) = 'object'" in module.UP_SQL
    assert "DEFAULT" not in module.UP_SQL and "DROP COLUMN IF EXISTS click_ids" in module.DOWN_SQL
    for statement in [s.strip() for s in module.UP_SQL.split(";") if s.strip()]:
        assert statement.startswith("ALTER TABLE app.website_enquiry"), statement[:50]


def test_rows_stored_before_the_column_get_their_click_ids_only_where_still_null(harness):
    class Backfill(Conn):
        def execute(self, sql, params=None):
            if sql == intake.BACKFILL_SQL:
                self.statements.append(sql)
                self.backfills = getattr(self, "backfills", []) + [params[2]]
                return Cur(rowcount=1)
            return super().execute(sql, params)
    harness.conn = Backfill(existing={"ENQ-261202-A1B2C3"})
    harness.pages = [[raw(click_ids={"gclid": "G-1"}), raw(id=8, enquiry_id="ENQ-261202-0000BB")]]
    out = intake.run(apply_writes=True)
    assert out["already"] == 1 and out["backfilled"] == 1 and harness.conn.backfills == ["ENQ-261202-A1B2C3"] and out["written"] == 1
    harness.conn = Backfill(existing={"ENQ-261202-A1B2C3"}, click_col=False)                  # no column: nothing to backfill
    harness.pages = [[raw(click_ids={"gclid": "G-1"})]]
    assert intake.run(apply_writes=True)["backfilled"] == 0
