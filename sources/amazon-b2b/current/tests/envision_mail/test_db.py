import os
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from envision_mail import db, state


def test_placeholder_translation_skips_quotes():
    assert db.translate_placeholders("SELECT ?, '?' AS a, \"?\" AS b, 'it''s ?'") == "SELECT %s, '?' AS a, \"?\" AS b, 'it''s ?'"


class FakeConnection:
    def __init__(self, backend="postgres"):
        self._envision_backend = backend
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params)); return self


def test_begin_exclusive_postgres_statements():
    con = FakeConnection()
    db.begin_exclusive(con, 42)
    assert con.calls == [("BEGIN", ()), ("SELECT pg_advisory_xact_lock(?)", (42,))]


def test_begin_exclusive_sqlite_statement():
    con = FakeConnection("sqlite")
    db.begin_exclusive(con)
    assert con.calls == [("BEGIN IMMEDIATE", ())]


def test_backend_default_and_bad_name(monkeypatch):
    monkeypatch.delenv("ENVISION_MAIL_BACKEND", raising=False)
    assert db.backend() == "sqlite"
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "wat")
    with pytest.raises(db.DatabaseUnavailable): db.backend()


def test_postgres_missing_dsn_fails_closed(monkeypatch):
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.delenv("ENVISION_MAIL_DATABASE_URL", raising=False)
    with pytest.raises(db.DatabaseUnavailable): db.connect_postgres()


def test_dsn_never_appears_in_exception(monkeypatch):
    secret = "postgresql://secret-user:secret-pass@invalid.invalid/db"
    monkeypatch.setenv("ENVISION_MAIL_DATABASE_URL", secret)
    try:
        db.connect_postgres()
    except db.DatabaseUnavailable as exc:
        assert secret not in str(exc)
        assert secret not in repr(exc)


def test_state_roundtrip_uses_existing_sqlite_file(monkeypatch):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        tmp_path = Path(folder)
        monkeypatch.setenv("ENVISION_MAIL_BACKEND", "sqlite")
        monkeypatch.setenv("ENVISION_MAIL_HOME", str(tmp_path))
        value = {"templates": {"x": {"sha": "abc"}}}
        state.set("intro_approvals", value)
        assert state.get("intro_approvals") == value
        assert (tmp_path / "intro_approvals.json").is_file()


def test_portable_on_conflict_executes_on_sqlite():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE t(key TEXT PRIMARY KEY, value TEXT)")
    con.execute("INSERT INTO t VALUES(?,?) ON CONFLICT DO NOTHING", ("a", "1"))
    con.execute("INSERT INTO t VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("a", "2"))
    assert con.execute("SELECT value FROM t").fetchone()[0] == "2"


def test_load_leads_csv_shape(monkeypatch):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        monkeypatch.setenv("ENVISION_MAIL_BACKEND", "sqlite")
        path = Path(folder) / "leads.csv"
        path.write_text("company_number,email,trade\n01234567, info@example.com ,office-supplies\n", encoding="utf-8")
        assert state.load_leads(path) == [{"company_number": "01234567", "email": "info@example.com", "trade": "office-supplies"}]


def test_state_update_keeps_both_changes_and_start_needs_privacy(monkeypatch):
    from envision_mail import intro_templates
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        monkeypatch.setenv("ENVISION_MAIL_BACKEND", "sqlite")
        monkeypatch.setenv("ENVISION_MAIL_HOME", folder)
        with pytest.raises(ValueError):
            intro_templates.start("controller", "ref-1")  # privacy not confirmed: refused inside the locked update
        intro_templates.confirm_privacy("founder", "page-live")
        intro_templates.start("controller", "ref-1")
        intro_templates.confirm_privacy("founder", "page-live-2")  # a later privacy write must not erase the start
        assert intro_templates.is_started()
        intro_templates.stop()
        assert not intro_templates.is_started() and intro_templates.privacy_confirmed()


def test_suppression_writers_take_the_store_lock_on_postgres(monkeypatch):
    from envision_mail import store

    class Cur:
        rowcount = 1

    class Fake(FakeConnection):
        def execute(self, sql, params=()):
            self.calls.append((sql, params)); return Cur()

        def commit(self): self.calls.append(("COMMIT", ()))
        def rollback(self): self.calls.append(("ROLLBACK", ()))
        def close(self): self.calls.append(("CLOSE", ()))
    fake = Fake()
    monkeypatch.setattr(store, "connect_write", lambda: fake)
    assert store.add_suppression("x@example.com", "unsubscribe", "t") is True
    kinds = [c[0].split(" ")[0] for c in fake.calls]
    assert kinds[:2] == ["BEGIN", "SELECT"] and "pg_advisory_xact_lock" in fake.calls[1][0] and fake.calls[1][1] == (db.STORE_LOCK_KEY,)
    assert kinds.index("INSERT") < kinds.index("COMMIT")
    fake.calls.clear()
    assert store.suppress_token("a" * 32, "stop") is True
    assert fake.calls[0][0] == "BEGIN" and "pg_advisory_xact_lock" in fake.calls[1][0] and fake.calls[-2][0] == "COMMIT"


def test_state_update_postgres_holds_the_state_lock_and_replaces_atomically(monkeypatch):
    class Cur:
        def __init__(self, row=None): self.row = row
        def fetchone(self): return self.row

    class Fake(FakeConnection):
        def execute(self, sql, params=()):
            self.calls.append((sql, params))
            return Cur(({"a": 1},)) if sql.startswith("SELECT value") else Cur()

        def commit(self): self.calls.append(("COMMIT", ()))
        def rollback(self): self.calls.append(("ROLLBACK", ()))
        def close(self): self.calls.append(("CLOSE", ()))
    fake = Fake()
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.setattr(db, "connect_postgres", lambda **k: fake)
    assert state.update("k", lambda cur: {**cur, "b": 2}, {}) == {"a": 1, "b": 2}
    assert fake.calls[0][0] == "BEGIN" and fake.calls[1][1] == (db.STATE_LOCK_KEY,)
    assert [c[0] for c in fake.calls][-2:] == ["COMMIT", "CLOSE"]


def test_cloud_token_secret_comes_from_the_environment_and_fails_closed(monkeypatch):
    from envision_mail import store
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.delenv("ENVISION_MAIL_TOKEN_SECRET", raising=False)
    with pytest.raises(store.SuppressionUnavailable):
        store.token_for("a@example.com")
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", "short")
    with pytest.raises(store.SuppressionUnavailable):
        store.token_for("a@example.com")
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", "x" * 40)
    first = store.token_for("A@Example.com")
    assert first == store.token_for("a@example.com") and len(first) == 32


def test_sync_counter_upsert_is_valid_on_sqlite():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    for _ in range(3):
        con.execute("INSERT INTO meta(key, value) VALUES('unsub_sync_seq', '1') ON CONFLICT(key) DO UPDATE SET value=CAST(CAST(meta.value AS INTEGER)+1 AS TEXT)")
    assert con.execute("SELECT value FROM meta").fetchone()[0] == "3"


def test_cloud_token_secret_accepts_the_hex_of_the_local_key_so_old_tokens_still_match(monkeypatch):
    import hashlib
    import hmac
    from envision_mail import store
    key = bytes(range(32))
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", key.hex())
    assert store.token_for("a@example.com") == hmac.new(key, b"a@example.com", hashlib.sha256).hexdigest()[:32]  # same token the local key gives


def test_bulk_register_load_is_refused_on_postgres(monkeypatch):
    from envision_mail import intro_register
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    with pytest.raises(ValueError):
        intro_register.load_basic_company_data(Path("x.csv"))


def test_postgres_commit_and_rollback_errors_are_wrapped():
    class Raw:
        def commit(self): raise RuntimeError("secret detail")
        def rollback(self): raise RuntimeError("secret detail")
        def close(self): raise RuntimeError("x")
    con = db.PostgresConnection(Raw())
    for call in (con.commit, con.rollback):
        with pytest.raises(db.DatabaseUnavailable) as exc:
            call()
        assert "secret detail" not in str(exc.value)
    assert con.close() is None


class _Scripted:
    """Fake read connection: answers the fingerprint SELECT from a list; records INSERTs."""
    def __init__(self, answers):
        self.answers, self.inserts = list(answers), []

    def execute(self, sql, params=()):
        if sql.startswith("INSERT"):
            self.inserts.append(params)
        return self

    def fetchone(self):
        return self.answers.pop(0)


def _fp(secret):
    import hashlib
    import hmac
    return hmac.new(secret.encode(), b"envision-mail-token-fingerprint", hashlib.sha256).hexdigest()[:16]


def test_token_fingerprint_is_checked_on_routine_reads_and_a_changed_secret_fails_closed(monkeypatch):
    from envision_mail import store
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", "s" * 40)
    store._verify_token_fingerprint(_Scripted([(_fp("s" * 40),)]), create=False)  # same secret: passes
    with pytest.raises(store.SuppressionUnavailable):
        store._verify_token_fingerprint(_Scripted([(_fp("t" * 40),)]), create=False)  # changed secret
    with pytest.raises(store.SuppressionUnavailable):
        store._verify_token_fingerprint(_Scripted([None]), create=False)  # never initialised: refuse on a routine read


def test_first_run_fingerprint_race_loser_rereads_the_winner_and_is_refused(monkeypatch):
    from envision_mail import store
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", "s" * 40)
    writer = _Scripted([])
    monkeypatch.setattr(store.db, "connect_postgres", lambda **k: writer)
    writer.close = lambda: None
    # first SELECT: nothing yet; our INSERT loses the race; the re-read returns the OTHER run's fingerprint
    with pytest.raises(store.SuppressionUnavailable):
        store._verify_token_fingerprint(_Scripted([None, (_fp("t" * 40),)]), create=True)
    assert len(writer.inserts) == 1
    ok = _Scripted([None, (_fp("s" * 40),)])  # we won: the re-read matches
    store._verify_token_fingerprint(ok, create=True)


def test_connection_is_closed_when_postgres_setup_fails(monkeypatch):
    import types
    closed = []

    class Raw:
        def execute(self, sql, params=()):
            class Cur:
                def fetchone(inner): return ("public",)  # the wrong schema: the pooler dropped the search_path
            return Cur()
        def close(self): closed.append(True)
    fake = types.SimpleNamespace(connect=lambda *a, **k: Raw())
    monkeypatch.setitem(sys.modules, "psycopg", fake)
    monkeypatch.setenv("ENVISION_MAIL_DATABASE_URL", "postgresql://u:p@h/db")
    with pytest.raises(db.DatabaseUnavailable):
        db.connect_postgres()
    assert closed == [True]


def test_connect_read_closes_the_connection_when_the_secret_check_fails(monkeypatch):
    from envision_mail import store
    closed = []

    class Con:
        def execute(self, sql, params=()):
            return self
        def fetchall(self): return []
        def fetchone(self): return ("0" * 16,)  # a fingerprint that cannot match
        def close(self): closed.append(True)
    monkeypatch.setenv("ENVISION_MAIL_BACKEND", "postgres")
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", "s" * 40)
    monkeypatch.setattr(store.db, "connect_postgres", lambda **k: Con())
    with pytest.raises(store.SuppressionUnavailable):
        store.connect_read()
    assert closed == [True]
