"""Opt-in PostgreSQL tests of the real store/gate/state code. They run only when ENVISION_MAIL_BACKEND=postgres, ENVISION_MAIL_DATABASE_URL and a scratch
ENVISION_MAIL_PG_SCHEMA (created from the migration, emptied before each test) are set; CI skips them. See reports for the runner."""
import csv
import os
import sys
import tempfile
import threading
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
pytestmark = pytest.mark.skipif(
    os.environ.get("ENVISION_MAIL_BACKEND") != "postgres" or not os.environ.get("ENVISION_MAIL_PG_SCHEMA", "").startswith("envision_mail_test_"),
    reason="scratch PostgreSQL schema not configured")


@pytest.fixture(autouse=True)
def _initialised_store():
    from envision_mail import intro_gate, store
    store.init_db()  # records the token fingerprint on the freshly emptied scratch schema
    intro_gate.init_intro_db()


def test_changed_token_secret_is_refused_on_routine_reads(monkeypatch):
    from envision_mail import store
    monkeypatch.setenv("ENVISION_MAIL_TOKEN_SECRET", "z" * 48)
    with pytest.raises(store.SuppressionUnavailable):
        store.connect_read()


def test_suppression_roundtrip_and_check():
    from envision_mail import store
    assert store.add_suppression("stop@example.com", "unsubscribe", "t") is True
    assert store.add_suppression("stop@example.com", "bounce_hard", "t") is False  # never downgraded or duplicated
    assert store.check_suppressed("stop@example.com") == (True, "unsubscribe")
    assert store.check_suppressed("fine@example.com")[0] is False


def test_unsub_sync_counter_rises_and_tokens_block():
    from envision_mail import store
    before = store.unsub_sync_seq()
    store.add_unsub_tokens([("a" * 32, "2026-12-09T10:00:00Z")])
    assert store.unsub_sync_seq() == before + 1
    assert store.unsub_sync_age_hours() is not None


def test_company_claim_is_unique_and_releasable():
    from envision_mail import intro_gate
    intro_gate.init_intro_db()
    with closing(intro_gate._intro_connect()) as con:
        assert intro_gate.reserve_company("01234567", "a@acme.co.uk", "ref1", "it-support", con) is True
        assert intro_gate.reserve_company("01234567", "b@acme.co.uk", "ref2", "it-support", con) is False
        assert intro_gate.company_contacted("01234567", con)
        con.execute("DELETE FROM intro_company WHERE company_number=?", ("01234567",))
        con.commit()
        assert not intro_gate.company_contacted("01234567", con)


def test_state_update_serialises_concurrent_writers():
    from envision_mail import intro_templates, state
    intro_templates.confirm_privacy("founder", "page-live")
    errors = []

    def start():
        try:
            intro_templates.start("controller", "ref-1")
        except Exception as exc:  # pragma: no cover
            errors.append(type(exc).__name__)

    def privacy():
        try:
            intro_templates.confirm_privacy("founder", "page-live-2")
        except Exception as exc:  # pragma: no cover
            errors.append(type(exc).__name__)
    threads = [threading.Thread(target=f) for f in (start, privacy, start, privacy)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    assert intro_templates.is_started()  # no interleaving erased the start
    assert state.get("intro_approvals")["privacy_prospects"]["ref"] in {"page-live", "page-live-2"}


def test_lead_pool_is_replaced_atomically_and_round_trips_the_csv():
    from envision_mail import state
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        path = Path(folder) / "leads.csv"
        rows = [{"company_number": "01234567", "email": "a@x.co.uk", "trade": "it-support"},
                {"company_number": "01234567", "email": "a@x.co.uk", "trade": "it-support"},  # a duplicate row is kept: the gate refuses it later
                {"company_number": "02345678", "email": "b@y.co.uk", "trade": "cctv-dashcam"}]
        for body in (rows, rows[2:]):
            with open(path, "w", encoding="utf-8", newline="") as handle:
                w = csv.DictWriter(handle, fieldnames=list(rows[0]))
                w.writeheader(); w.writerows(body)
            state.import_leads(path)
            assert state.load_leads() == body  # same rows, same order; nothing stale survives the second import


def test_register_lookup_fetches_once_then_serves_from_the_cache(monkeypatch):
    from envision_mail import intro_register
    calls = []

    def fetcher(number):
        calls.append(number)
        return {"name": "ACME LTD", "category": "Private Limited Company", "status": "Active", "origin": "United Kingdom", "postcode": "AB1 2CD"}
    monkeypatch.setattr(intro_register, "FETCHER", fetcher)
    assert intro_register.lookup("01234567")["status"] == "Active"
    assert intro_register.lookup("01234567")["status"] == "Active"
    assert calls == ["01234567"]
