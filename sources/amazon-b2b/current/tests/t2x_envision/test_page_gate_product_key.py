"""UPI migration step M10: the page gate's certificate, verdict log and sweep defects carry each listing's product_key.

The listing state stays keyed by store_id. product_key comes from upi.resolve_store_listing (contract C1e, mocked here
until it is live) with a GTIN fallback for an UNKNOWN listing, and is NULL with its status when unresolved.
"""
from __future__ import annotations

import gzip
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
if sys.platform != "win32":
    sys.modules.setdefault("msvcrt", types.ModuleType("msvcrt"))
import page_gate  # noqa: E402
import run_gate_locked  # noqa: E402
import sweep  # noqa: E402
import upi_listing  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "t2x_envision" / "page_gate_79676.json.gz"
WINDOWS_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="the sweep's byte lock is Windows-only")
OLD_VERDICTS = "store_id,ean,verdict,rules_failed,date_utc"
NEW_VERDICTS = OLD_VERDICTS + ",product_key"


# ---------- upi_listing: the C1e resolver with a GTIN fallback for UNKNOWN listings only ---------------------------------

class _Cur:
    """Fake cursor: resolve_store_listing and resolve_product('gtin') answers by input."""

    LISTING = {"101": (11, "RESOLVED"), "102": (None, "UNKNOWN"), "103": (None, "AMBIGUOUS"), "104": (None, "UNKNOWN"),
               "105": (None, "UNKNOWN")}
    GTIN = {"012345678905": (22, "RESOLVED"), "999": (None, "INVALID")}

    def __init__(self):
        self.rows, self.sql = [], []

    def execute(self, sql, params=None):
        self.sql.append((sql, params))
        if "resolve_store_listing" in sql:
            assert params[1] == "envision-connect.com"
            self.rows = [(lid, *self.LISTING[lid]) for lid in params[0] if lid in self.LISTING]
        elif "resolve_product('gtin'" in sql:
            self.rows = [(g, *self.GTIN[g]) for g in params[0] if g in self.GTIN]
        else:
            self.rows = []

    def fetchall(self):
        return self.rows


def test_listing_keys_resolve_fall_back_and_never_break_a_tie():
    cur = _Cur()
    got = upi_listing.keys(cur, "envision-connect.com",
                           {101: "4006381333931", 102: "012345678905", 103: "012345678905", 104: "", 105: "999", 106: ""})
    assert got[101] == {"product_key": 11, "upi_status": "RESOLVED", "upi_source": "listing"}
    assert got[102] == {"product_key": 22, "upi_status": "RESOLVED", "upi_source": "gtin"}      # UNKNOWN listing -> GTIN
    assert got[103] == {"product_key": None, "upi_status": "AMBIGUOUS", "upi_source": "listing"}  # never a fallback pick
    assert got[104] == {"product_key": None, "upi_status": "UNKNOWN", "upi_source": "listing"}    # no GTIN to try
    assert got[105] == {"product_key": None, "upi_status": "INVALID", "upi_source": "gtin"}
    assert got[106]["upi_status"] == "UNKNOWN"                                                    # absent from the answer
    gtin_calls = [p for s, p in cur.sql if "resolve_product('gtin'" in s]
    assert gtin_calls == [(["012345678905", "999"],)]          # as stored (the resolver pads), only for UNKNOWN listings


def _upi_scripts(folder: Path) -> Path:
    (folder / "producers").mkdir(parents=True)
    (folder / "producers" / "resolve_keepa_identity.py").write_text("def _env():\n    pass\n", encoding="utf-8")
    return folder


def test_fetch_is_read_only_on_the_runtime_login_and_hides_driver_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", str(_upi_scripts(tmp_path / "upi")))
    monkeypatch.setenv("CRM_DATABASE_URL", "postgresql+psycopg://runtime:secret@db/x")
    monkeypatch.delitem(sys.modules, "resolve_keepa_identity", raising=False)
    seen: dict[str, list] = {"dsn": [], "sql": []}
    cur = _Cur()

    class _Ctx:
        def __init__(self, c):
            self.c = c

        def __enter__(self):
            return self.c

        def __exit__(self, *a):
            return False

    class Conn(_Ctx):
        def __init__(self):
            super().__init__(self)

        def cursor(self):
            return _Ctx(cur)

        def rollback(self):
            seen["sql"].append("ROLLBACK")

    fake = types.ModuleType("psycopg")
    fake.connect = lambda dsn, **kw: seen["dsn"].append(dsn) or Conn()
    monkeypatch.setitem(sys.modules, "psycopg", fake)
    got = upi_listing.fetch("envision-connect.com", {101: ""})
    assert got[101]["product_key"] == 11
    assert seen["dsn"] == ["postgresql://runtime:secret@db/x"]
    assert [s for s, _ in cur.sql[:2]] == ["set transaction read only", "set role crm_runtime"]
    assert seen["sql"] == ["ROLLBACK"]

    def boom(dsn, **kw):
        raise ValueError(f"cannot reach {dsn}")

    fake.connect = boom
    with pytest.raises(RuntimeError) as e:
        upi_listing.fetch("envision-connect.com", {101: ""})
    assert "secret" not in str(e.value) and "ValueError" in str(e.value)


# ---------- the gate: report, certificate and verdict log carry product_key ---------------------------------------------

@pytest.fixture(scope="module")
def base() -> dict:
    return json.loads(gzip.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def _run(tmp_path: Path, monkeypatch, *flags: str) -> tuple[int, dict]:
    dump, report = tmp_path / "bundle.json", tmp_path / "report.json"
    if not dump.exists():
        dump.write_text(json.dumps(_run.bundle), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["page_gate.py", "--from-dump", str(dump), "--out", str(report), *flags])
    rc = page_gate.main()
    return rc, (json.loads(report.read_text(encoding="utf-8")) if report.exists() else {})


def test_gate_rows_certificate_and_verdicts_carry_the_listing_key(base, tmp_path, monkeypatch, capsys):
    _run.bundle = base
    sid = int(base["products"][0]["id"])
    asked = []

    def fetch(store, listings):
        asked.append((store, listings))
        return {i: {"product_key": 4242, "upi_status": "RESOLVED", "upi_source": "listing"} for i in listings}

    monkeypatch.setattr(upi_listing, "fetch", fetch)
    cert, ver = tmp_path / "cert.json", tmp_path / "VERDICTS.csv"
    ver.write_bytes((NEW_VERDICTS + "\r\n1,123,PASS,,2026-11-29\r\n").encode("utf-8"))   # migrated layout
    _, rep = _run(tmp_path, monkeypatch, "--product-keys", "--certify-file", str(cert), "--verdicts-csv", str(ver))
    assert asked == [("envision-connect.com", {sid: base["products"][0].get("gtin") or ""})]
    row = rep["products"][0]
    assert row["product_key"] == 4242 and row["upi_status"] == "RESOLVED" and row["upi_source"] == "listing"
    [c] = json.loads(cert.read_text(encoding="utf-8"))["products"]
    assert c["store_id"] == sid and c["product_key"] == 4242 and c["upi_status"] == "RESOLVED"   # still keyed by store_id
    lines = ver.read_bytes().decode("utf-8").split("\r\n")
    assert lines[0] == NEW_VERDICTS and lines[1] == "1,123,PASS,,2026-11-29"                       # old rows kept as written
    assert lines[2].split(",")[0] == str(sid) and lines[2].endswith(",4242")
    receipt = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert receipt["product_keys"] == {"resolved": 1, "unresolved": 0}

    # a later run without --product-keys keeps the resolved key instead of erasing it
    _run(tmp_path, monkeypatch, "--certify-file", str(cert))
    [c] = json.loads(cert.read_text(encoding="utf-8"))["products"]
    assert c["product_key"] == 4242 and c["upi_status"] == "RESOLVED"


def test_a_new_certificate_row_without_keys_says_not_resolved(base, tmp_path, monkeypatch):
    # Codex M10 r1: every certificate row carries product_key + status, even from a run that did not resolve keys
    _run.bundle = base
    cert = tmp_path / "cert.json"
    _run(tmp_path, monkeypatch, "--certify-file", str(cert))
    [c] = json.loads(cert.read_text(encoding="utf-8"))["products"]
    assert c["product_key"] is None and c["upi_status"] == page_gate.NOT_RESOLVED


def test_a_verdict_log_in_the_old_layout_stops_the_gate_before_anything_changes(base, tmp_path, monkeypatch, capsys):
    # Codex M10 r1: never rewritten at runtime (the builder appends without a lock); migrate_csv_headers.py widens it once
    _run.bundle = base
    monkeypatch.setattr(upi_listing, "fetch", lambda store, listings: pytest.fail("nothing may run before the check"))
    cert, ver = tmp_path / "cert.json", tmp_path / "VERDICTS.csv"
    ver.write_text(OLD_VERDICTS + "\n1,1,PASS,,x\n", encoding="utf-8")
    rc, rep = _run(tmp_path, monkeypatch, "--product-keys", "--certify-file", str(cert), "--verdicts-csv", str(ver))
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 2 and out["error"] == "VerdictLayout" and rep == {} and not cert.exists()
    assert ver.read_text(encoding="utf-8") == OLD_VERDICTS + "\n1,1,PASS,,x\n"


def test_an_unresolved_listing_is_null_with_its_status(base, tmp_path, monkeypatch):
    _run.bundle = base
    monkeypatch.setattr(upi_listing, "fetch", lambda store, listings: {
        i: {"product_key": None, "upi_status": "AMBIGUOUS", "upi_source": "listing"} for i in listings})
    cert, ver = tmp_path / "cert.json", tmp_path / "VERDICTS.csv"
    _, rep = _run(tmp_path, monkeypatch, "--product-keys", "--certify-file", str(cert), "--verdicts-csv", str(ver))
    assert rep["products"][0]["product_key"] is None and rep["products"][0]["upi_status"] == "AMBIGUOUS"
    [c] = json.loads(cert.read_text(encoding="utf-8"))["products"]
    assert c["product_key"] is None and c["upi_status"] == "AMBIGUOUS"
    assert ver.read_text(encoding="utf-8").splitlines()[1].endswith(",")                          # empty, never a placeholder


def test_a_resolver_error_stops_the_gate(base, tmp_path, monkeypatch, capsys):
    _run.bundle = base

    def fail(store, listings):
        raise RuntimeError("UPI listing resolve failed: UndefinedFunction")   # C1e not applied yet

    monkeypatch.setattr(upi_listing, "fetch", fail)
    cert = tmp_path / "cert.json"
    rc, rep = _run(tmp_path, monkeypatch, "--product-keys", "--certify-file", str(cert))
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 2 and out["gate"] == "ERROR" and rep == {} and not cert.exists()


# ---------- the one-off header migration (widened once at deploy, under both locks, never at runtime) -------------------

def _migrate(tmp_path, monkeypatch, *argv, busy=()):
    import migrate_csv_headers as m
    monkeypatch.setattr(m.run_gate_locked, "VERDICTS", tmp_path / "VERDICTS.csv")
    monkeypatch.setattr(m.run_gate_locked, "LOCKFILE", tmp_path / "cert.lock")
    monkeypatch.setattr(m.sweep, "QA", tmp_path)
    monkeypatch.setattr(m.sweep, "LOCK", tmp_path / "sweep.lock")
    monkeypatch.setattr(m.sweep, "running", lambda markers: (list(busy), None))
    monkeypatch.setattr(sys, "argv", ["migrate_csv_headers.py", *argv])
    return m.main()


def test_migration_columns_match_the_writers():
    import migrate_csv_headers as m
    assert m.VERDICT_COLUMNS == page_gate.VERDICT_COLUMNS and sweep.DEFECT_COLUMNS[-1] == "product_key"


@WINDOWS_ONLY
def test_migration_dry_run_then_apply_widens_only_the_header(tmp_path, monkeypatch, capsys):
    ver, dfx = tmp_path / "VERDICTS.csv", tmp_path / "DEFECTS.csv"
    ver.write_bytes((OLD_VERDICTS + "\r\n1,2,PASS,,x\r\n").encode("utf-8"))
    old_defects = ",".join(sweep.DEFECT_COLUMNS[:-1])
    dfx.write_bytes((old_defects + "\n7,8,b,D05,w,high,open\n").encode("utf-8"))
    assert _migrate(tmp_path, monkeypatch) == 0                                 # dry run by default: nothing changes
    assert json.loads(capsys.readouterr().out)["files"] == {"VERDICTS.csv": "widen", "DEFECTS.csv": "widen"}
    assert ver.read_bytes().startswith(OLD_VERDICTS.encode("utf-8") + b"\r\n")
    assert _migrate(tmp_path, monkeypatch, "--apply", busy=["post_publish.sh"]) == 1   # never while the builder publishes
    capsys.readouterr()
    assert _migrate(tmp_path, monkeypatch, "--apply") == 0
    assert ver.read_bytes() == (NEW_VERDICTS + "\r\n1,2,PASS,,x\r\n").encode("utf-8")   # \r\n kept, rows as written
    assert dfx.read_bytes() == (",".join(sweep.DEFECT_COLUMNS) + "\n7,8,b,D05,w,high,open\n").encode("utf-8")
    assert len(list(tmp_path.glob("*.bak-*-pre-m10"))) == 2
    assert _migrate(tmp_path, monkeypatch, "--apply") == 0                      # idempotent
    assert len(list(tmp_path.glob("*.bak-*-pre-m10"))) == 2


def test_migration_refuses_a_foreign_header(tmp_path, monkeypatch, capsys):
    (tmp_path / "VERDICTS.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    assert _migrate(tmp_path, monkeypatch, "--apply") == 1
    assert json.loads(capsys.readouterr().out)["migrate"] == "REFUSED"
    assert (tmp_path / "VERDICTS.csv").read_text(encoding="utf-8") == "x,y\n1,2\n"


# ---------- the locked runner: same layout or refuse; certificate and verdicts change as a pair ------------------------

def _runner(tmp_path, monkeypatch):
    cert = tmp_path / "certified_pages.json"
    cert.write_text('{"products": []}', encoding="utf-8")
    monkeypatch.setattr(run_gate_locked, "QA", tmp_path)
    monkeypatch.setattr(run_gate_locked, "CERT", cert)
    monkeypatch.setattr(run_gate_locked, "VERDICTS", tmp_path / "VERDICTS.csv")
    monkeypatch.setattr(run_gate_locked, "LOCKFILE", tmp_path / "cert.lock")

    def fake_gate(args, **kw):
        c, v = Path(args[args.index("--certify-file") + 1]), Path(args[args.index("--verdicts-csv") + 1])
        c.write_text('{"products": [{"store_id": 7, "certified": true}]}', encoding="utf-8")
        v.write_text(",".join(page_gate.VERDICT_COLUMNS) + "\n7,123,PASS,,2026-11-30,4242\n", encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, stdout='{"gate": "PASS"}\n', stderr="")

    monkeypatch.setattr(run_gate_locked.subprocess, "run", fake_gate)
    monkeypatch.setattr(sys, "argv", ["run_gate_locked.py", "--ids", "7"])
    return cert


@WINDOWS_ONLY
def test_runner_appends_in_the_new_layout_and_refuses_an_old_one(tmp_path, monkeypatch):
    cert = _runner(tmp_path, monkeypatch)
    ver = tmp_path / "VERDICTS.csv"
    ver.write_text(NEW_VERDICTS + "\n1,1,PASS,,x,\n", encoding="utf-8")
    assert run_gate_locked.main() == 0
    assert ver.read_text(encoding="utf-8").splitlines()[-1] == "7,123,PASS,,2026-11-30,4242"
    assert json.loads(cert.read_text(encoding="utf-8"))["products"][0]["store_id"] == 7
    cert.write_text('{"products": []}', encoding="utf-8")
    ver.write_text(OLD_VERDICTS + "\n1,1,PASS,,x\n", encoding="utf-8")
    assert run_gate_locked.main() == 2                                         # old layout: refused, nothing changed
    assert json.loads(cert.read_text(encoding="utf-8")) == {"products": []}
    assert ver.read_text(encoding="utf-8") == OLD_VERDICTS + "\n1,1,PASS,,x\n"


@WINDOWS_ONLY
def test_runner_restores_the_certificate_when_the_verdict_append_fails(tmp_path, monkeypatch, capsys):
    cert = _runner(tmp_path, monkeypatch)
    real = tmp_path / "VERDICTS.csv"
    real.write_text(NEW_VERDICTS + "\n", encoding="utf-8")

    class Broken:
        def writelines(self, lines):
            raise OSError("disk full")

        def flush(self):
            pass

        def close(self):
            pass

    class Log:
        def exists(self):
            return real.exists()

        def stat(self):
            return real.stat()

        def open(self, mode="r", **kw):
            return Broken() if "a" in mode else real.open(mode, **kw)

    monkeypatch.setattr(run_gate_locked, "VERDICTS", Log())
    assert run_gate_locked.main() == 2
    assert json.loads(cert.read_text(encoding="utf-8")) == {"products": []}   # put back: the pair never disagrees
    assert "certificate restored" in capsys.readouterr().out


# ---------- the sweep: product_key on the gate call, in DEFECTS.csv and in the builder's DEFECT line --------------------

@WINDOWS_ONLY
def test_sweep_asks_for_keys_and_writes_them_on_defects(tmp_path, monkeypatch):
    out = tmp_path / "sweep"
    out.mkdir()
    (out / "since.txt").write_text("2026-11-30 08:00:00", encoding="utf-8")
    icecat = tmp_path / "icecat"
    icecat.mkdir()
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", str(_upi_scripts(tmp_path / "upi")))
    for name, value in (("QA", tmp_path), ("OUT", out), ("STATE", out / "since.txt"), ("LOCK", out / "sweep.lock"),
                        ("ICECAT_DIR", icecat), ("WINDOW", {"advanced": False})):
        monkeypatch.setattr(sweep, name, value)
    monkeypatch.setattr(sweep, "running", lambda markers: ([], None))
    (tmp_path / "DEFECTS.csv").write_text(",".join(sweep.DEFECT_COLUMNS) + "\n", encoding="utf-8")
    seen = {}

    def fake_run(args, **kw):
        seen["args"] = args
        report = Path(args[args.index("--out") + 1])
        report.write_text(json.dumps({"products": [
            {"id": 7, "gtin": "123", "verdict": "FAIL", "fails": [{"check": "D05", "msg": "wrong category"}],
             "warns": [], "product_key": 4242, "upi_status": "RESOLVED"},
            {"id": 8, "gtin": "456", "verdict": "FAIL", "fails": [{"check": "D05", "msg": "wrong category"}],
             "warns": [], "product_key": None, "upi_status": "UNKNOWN"}]}), encoding="utf-8")
        return subprocess.CompletedProcess(args, 1, stdout='{"gate": "FAIL", "products": 2}\n', stderr="")

    monkeypatch.setattr(sweep.subprocess, "run", fake_run)
    sweep.sweep()
    assert "--product-keys" in seen["args"]
    rows = (tmp_path / "DEFECTS.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0].endswith(",status,product_key")
    assert rows[1].startswith("7,123,") and rows[1].endswith(",4242")
    assert rows[2].startswith("8,456,") and rows[2].endswith(",")
    log = (tmp_path / "COMMS_LOG.md").read_text(encoding="utf-8")
    assert "store 7 EAN 123 UPI pk 4242 FAIL" in log and "store 8 EAN 456 UPI UNKNOWN FAIL" in log


@WINDOWS_ONLY
def test_sweep_refuses_defects_in_the_old_layout(tmp_path, monkeypatch):
    out = tmp_path / "sweep"
    out.mkdir()
    (out / "since.txt").write_text("2026-11-30 08:00:00", encoding="utf-8")
    icecat = tmp_path / "icecat"
    icecat.mkdir()
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", str(_upi_scripts(tmp_path / "upi")))
    for name, value in (("QA", tmp_path), ("OUT", out), ("STATE", out / "since.txt"), ("LOCK", out / "sweep.lock"),
                        ("ICECAT_DIR", icecat), ("WINDOW", {"advanced": False})):
        monkeypatch.setattr(sweep, name, value)
    monkeypatch.setattr(sweep, "running", lambda markers: ([], None))
    (tmp_path / "DEFECTS.csv").write_text(",".join(sweep.DEFECT_COLUMNS[:-1]) + "\n", encoding="utf-8")
    monkeypatch.setattr(sweep.subprocess, "run", lambda *a, **k: pytest.fail("the gate must not run"))
    assert sweep.sweep() == 1
    last = json.loads((out / "sweep.log").read_text(encoding="utf-8").splitlines()[-1])
    assert last["sweep"] == "ERROR" and "migrate_csv_headers" in last["why"]
    assert (out / "since.txt").read_text(encoding="utf-8") == "2026-11-30 08:00:00"


@WINDOWS_ONLY
def test_migration_header_rewrite_shuts_out_appenders(tmp_path, monkeypatch, capsys):
    # Codex M10 r2: an appender that starts during the rewrite must fail loudly, never lose its row; and a log another
    # process already holds open is refused rather than rewritten under it
    import migrate_csv_headers as m
    ver = tmp_path / "VERDICTS.csv"
    ver.write_text(OLD_VERDICTS + "\n1,1,PASS,,x\n", encoding="utf-8")
    with m.exclusive(ver):
        with pytest.raises(PermissionError):
            ver.open("a", encoding="utf-8")
    with ver.open("a", encoding="utf-8"):                                     # held by an appender: refused, unchanged
        assert _migrate(tmp_path, monkeypatch, "--apply") == 1
    assert "open in another process" in json.loads(capsys.readouterr().out)["files"]["VERDICTS.csv"]
    assert ver.read_text(encoding="utf-8") == OLD_VERDICTS + "\n1,1,PASS,,x\n"
    assert _migrate(tmp_path, monkeypatch, "--apply") == 0                     # once it is idle: widened
    assert ver.read_text(encoding="utf-8") == NEW_VERDICTS + "\n1,1,PASS,,x\n"


def test_migration_waits_for_the_batch_certifier_too():
    import migrate_csv_headers as m
    assert "certify_batch.sh" in m.BUSY and set(sweep.BUSY) <= set(m.BUSY)


def test_listing_keys_resolve_in_chunks_under_the_statement_timeout(monkeypatch):
    # crm_runtime's 8 s statement_timeout cancelled 591 listings in one statement (QueryCanceled, 2026-11-30)
    monkeypatch.setattr(upi_listing, "CHUNK", 2)
    cur = _Cur()
    got = upi_listing.keys(cur, "envision-connect.com",
                           {101: "", 102: "012345678905", 103: "", 104: "", 105: "999"})
    listing_calls = [p[0] for s, p in cur.sql if "resolve_store_listing" in s]
    gtin_calls = [p[0] for s, p in cur.sql if "resolve_product('gtin'" in s]
    assert listing_calls == [["101", "102"], ["103", "104"], ["105"]] and gtin_calls == [["012345678905", "999"]]
    assert got[101]["product_key"] == 11 and got[102]["product_key"] == 22 and got[105]["upi_status"] == "INVALID"
