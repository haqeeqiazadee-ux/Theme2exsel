"""The hourly sweep judges brand identity with the same inputs as the builder's live gate (2026-11-30, page 126217).

Without them D18 is never judged in the sweep and the D17 product-name exception (PR 511) cannot apply, so the sweep failed
126217 (Le Falcone Risala) while the live gate passed it, and the defect watch hid the page.
"""
from __future__ import annotations

import copy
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
    sys.modules.setdefault("msvcrt", types.ModuleType("msvcrt"))   # the sweep is Windows-only; its pure parts test anywhere
import page_gate  # noqa: E402
import sweep  # noqa: E402
import gate_upi_identity as upi_identity  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "t2x_envision" / "page_gate_79676.json.gz"
WINDOWS_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="the sweep's byte lock is Windows-only")


def _upi_scripts(folder: Path) -> Path:
    (folder / "producers").mkdir(parents=True)
    (folder / "producers" / "resolve_keepa_identity.py").write_text("# stand-in\n", encoding="utf-8")
    return folder


def test_gate_call_carries_both_identity_inputs(tmp_path, monkeypatch):
    monkeypatch.delenv("PAGE_GATE_UPI_DIR", raising=False)
    args, env = sweep.gate_command("python.exe", tmp_path / "since.tmp", tmp_path / "r.json")
    assert "--upi" in args
    assert args[args.index("--icecat-dir") + 1] == str(sweep.ICECAT_DIR)
    assert env["PAGE_GATE_UPI_DIR"] == sweep.UPI_DIR          # the deployed gate copy has no scripts/upi of its own
    assert "--certify-file" not in args and "--verdicts-csv" not in args   # the locked runner owns those


def test_upi_dir_can_be_overridden(tmp_path, monkeypatch):
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", "X:/upi")
    _, env = sweep.gate_command("python.exe", tmp_path / "s", tmp_path / "r.json")
    assert env["PAGE_GATE_UPI_DIR"] == "X:/upi"


# ---------- the sweep itself: identity inputs on the gate call, and every failure path keeps the window ----------------

@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    out = tmp_path / "sweep"
    out.mkdir()
    (out / "since.txt").write_text("2026-11-30 08:00:00", encoding="utf-8")
    icecat = tmp_path / "icecat"
    icecat.mkdir()
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", str(_upi_scripts(tmp_path / "upi")))
    monkeypatch.setattr(sweep, "QA", tmp_path)
    monkeypatch.setattr(sweep, "OUT", out)
    monkeypatch.setattr(sweep, "STATE", out / "since.txt")
    monkeypatch.setattr(sweep, "LOCK", out / "sweep.lock")
    monkeypatch.setattr(sweep, "ICECAT_DIR", icecat)
    monkeypatch.setattr(sweep, "running", lambda markers: ([], None))
    monkeypatch.setattr(sweep, "WINDOW", {"advanced": False})
    return out


def _receipts(out: Path) -> list[dict]:
    return [json.loads(x) for x in (out / "sweep.log").read_text(encoding="utf-8").splitlines()]


def _window_kept(out: Path) -> bool:
    return (out / "since.txt").read_text(encoding="utf-8") == "2026-11-30 08:00:00" and not list(out.glob("since.*.tmp"))


@WINDOWS_ONLY
def test_sweep_runs_the_gate_with_identity(sandbox, monkeypatch):
    seen = {}

    def fake_run(args, **kw):
        seen["args"], seen["env"] = args, kw["env"]
        return subprocess.CompletedProcess(args, 0, stdout='{"gate": "NONE", "products": 0}\n', stderr="")

    monkeypatch.setattr(sweep.subprocess, "run", fake_run)
    assert sweep.sweep() == 0
    assert "--upi" in seen["args"] and str(sweep.ICECAT_DIR) in seen["args"]
    assert seen["env"]["PAGE_GATE_UPI_DIR"] == str(sandbox.parent / "upi")
    assert _receipts(sandbox)[-1]["sweep"] == "NONE"
    assert sweep.WINDOW["advanced"] is True


@WINDOWS_ONLY
@pytest.mark.parametrize("break_it,word", [
    (lambda tmp, mp: mp.setattr(sweep, "ICECAT_DIR", tmp / "gone"), "Icecat"),
    (lambda tmp, mp: mp.setenv("PAGE_GATE_UPI_DIR", str(tmp / "no-upi")), "UPI"),
])
def test_missing_identity_input_is_an_error_before_any_window_state(sandbox, monkeypatch, break_it, word):
    break_it(sandbox.parent, monkeypatch)
    monkeypatch.setattr(sweep.subprocess, "run", lambda *a, **k: pytest.fail("gate must not run without its identity inputs"))
    assert sweep.sweep() == 1
    last = _receipts(sandbox)[-1]
    assert last["sweep"] == "ERROR" and word in last["why"] and "window not advanced" in last["why"]
    assert _window_kept(sandbox)


@WINDOWS_ONLY
def test_unreachable_upi_is_a_gate_error_and_the_window_stays(sandbox, monkeypatch):
    # what the locked runner prints when the gate's UPI read fails (page_gate --upi fails closed, exit 2, no certificate)
    err = '{"gate": "ERROR", "detail": "gate exit 2, verdict ERROR: OperationalError"}\n'
    monkeypatch.setattr(sweep.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 2, stdout=err, stderr=""))
    assert sweep.sweep() == 1
    assert _receipts(sandbox)[-1]["sweep"] == "ERROR"
    assert _window_kept(sandbox)
    assert "GATE_RESULT (certifier sweep): ERROR" in (sandbox.parent / "COMMS_LOG.md").read_text(encoding="utf-8")


# ---------- the gate's own identity path, as the sweep calls it (--from-dump --upi --icecat-dir) -------------------------

@pytest.fixture(scope="module")
def base() -> dict:
    return json.loads(gzip.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def _gate(tmp_path: Path, monkeypatch, bundle: dict, *flags: str) -> tuple[int, dict]:
    dump, report = tmp_path / "bundle.json", tmp_path / "report.json"
    dump.write_text(json.dumps(bundle), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["page_gate.py", "--from-dump", str(dump), "--out", str(report), *flags])
    rc = page_gate.main()
    return rc, (json.loads(report.read_text(encoding="utf-8"))["products"][0] if report.exists() else {})


def _page(base: dict, title: str, brand: str, terms: list[str]) -> dict:
    b = copy.deepcopy(base)
    b["brand_terms"] = terms
    b["products"][0]["title"], b["products"][0]["brands"] = title, [brand]
    return b


def _icecat(folder: Path, gtin: str, brand: str, part: str, name: str) -> Path:
    folder.mkdir(exist_ok=True)
    rec = {"hit": True, "payload": {"data": {"GeneralInfo": {"Brand": brand, "BrandPartCode": part, "ProductName": name}}}}
    (folder / f"{gtin.lstrip('0').zfill(13)}.json").write_text(json.dumps(rec), encoding="utf-8")
    return folder


BRANDS_ASKED: list = []   # what the gate asked the UPI to judge through upi.canonical_brand (M10c)


def _upi_returns(monkeypatch, brand: str, mpns: list[str]) -> list:
    asked = []

    def fetch(gtins, brands_by_gtin=None):
        asked.append(list(gtins))
        BRANDS_ASKED.append(brands_by_gtin)
        return {g.lstrip("0"): {"brand": brand, "mpns": mpns, "source": "UPI", "product_key": 4242} for g in gtins if g}

    monkeypatch.setattr(upi_identity, "fetch", fetch)
    return asked


def _fails(row: dict) -> set[str]:
    return {f["check"] for f in row["fails"]}


def test_126217_passes_d17_through_the_gate_identity_path(base, tmp_path, monkeypatch):
    b = _page(base, "Le Falcone Risala For You Eau de Parfum", "Le Falcone", ["Le Falcone", "Risala"])
    _, row = _gate(tmp_path, monkeypatch, b)
    assert "D17" in _fails(row)                                    # the 09:10 sweep's verdict, no identity inputs
    asked = _upi_returns(monkeypatch, "falcone", [])
    _, row = _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(tmp_path / "empty-icecat"))
    assert asked == [[base["products"][0]["gtin"]]]                # the gate asked the UPI for this page's GTIN
    assert not {"D17", "D18"} & _fails(row)


def test_vianek_page_titled_anwen_still_fails_through_the_gate(base, tmp_path, monkeypatch):
    b = _page(base, "Vianek Anwen Szampon do Suchej", "Vianek", ["Vianek", "Anwen"])
    _upi_returns(monkeypatch, "anwen", ["5907222404225"])
    rc, row = _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(tmp_path / "empty-icecat"))
    assert rc == 1 and "D17" in _fails(row)


def test_56632_icecat_alone_still_fails_d18(base, tmp_path, monkeypatch):
    g = base["products"][0]["gtin"]
    icecat = _icecat(tmp_path / "icecat", g, "Canon", "5227B004", "CL-541")
    _upi_returns(monkeypatch, "cambrionix", [])
    monkeypatch.setattr(upi_identity, "fetch", lambda gtins, brands_by_gtin=None: {})   # no UPI identity: Icecat gives it
    b = _page(base, "Canon CL-541 Colour Inkjet Cartridge - Cyan/Magenta/Yellow", "Cambrionix", ["Canon", "Cambrionix"])
    rc, row = _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    assert rc == 1 and {"D17", "D18"} <= _fails(row)
    assert any("Icecat says 'Canon'" in f["msg"] for f in row["fails"] if f["check"] == "D18")


def test_gate_with_upi_fails_closed_when_the_upi_scripts_are_missing(base, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", str(tmp_path / "no-upi"))   # real upi_identity.fetch, no stand-in
    rc, row = _gate(tmp_path, monkeypatch, copy.deepcopy(base), "--upi")
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 2 and out["gate"] == "ERROR" and out["error"] == "FileNotFoundError" and row == {}


# ---------- M10a: the UPI wins over Icecat; a disagreement is filed as a UPI proposal, never applied ---------------------

UPI_CAMBRIONIX = {"brand": "cambrionix", "mpns": ["cbrx1098s"], "source": "UPI", "product_key": 4242}
ICECAT_CANON = {"brand": "Canon", "mpns": ["5227B004"], "source": "Icecat", "names": ["CL-541"]}


def test_pick_identity_upi_wins_and_names_the_disputed_fields():
    bi = page_gate.brand_identity
    assert bi.pick_identity(None, ICECAT_CANON) == (ICECAT_CANON, [])          # no UPI identity: Icecat still gives one
    assert bi.pick_identity(UPI_CAMBRIONIX, None) == (UPI_CAMBRIONIX, [])
    assert bi.pick_identity(UPI_CAMBRIONIX, ICECAT_CANON) == (UPI_CAMBRIONIX, ["brand", "mpn"])
    upi_canon = {"brand": "canon", "mpns": ["5227b004"], "source": "UPI", "product_key": 7}
    ident, fields = bi.pick_identity(upi_canon, ICECAT_CANON)
    assert fields == [] and ident["source"] == "UPI" and ident["names"] == ["CL-541"]   # agreeing Icecat fills content only
    assert bi.pick_identity(dict(upi_canon, mpns=["9999z001"]), ICECAT_CANON)[1] == ["mpn"]
    unknown = dict(UPI_CAMBRIONIX, mpns=[], canon={"product": [""], "product_aliases": {}, "global_aliases": {}})
    ident, fields = bi.pick_identity(unknown, ICECAT_CANON)
    assert fields == [] and ident["brand"] == "cambrionix"                     # 'unknown' UPI brand: nothing to dispute
    assert bi.pick_identity(dict(UPI_CAMBRIONIX, brand="ky", mpns=[]), ICECAT_CANON)[1] == []   # a 2-letter key names nothing


def _filing(monkeypatch, fail: bool = False) -> list:
    filed = []

    def file_disputes(items):
        if fail:
            raise RuntimeError("UPI proposal filing failed: OperationalError")
        filed.append(items)
        return {g: {"proposal_id": 900 + i, "created": True} for i, g in enumerate(sorted(items))}

    monkeypatch.setattr(upi_identity, "file_disputes", file_disputes)
    return filed


def _report(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))


def test_56632_upi_wins_d17_still_catches_and_the_dispute_is_filed(base, tmp_path, monkeypatch, capsys):
    g = base["products"][0]["gtin"]
    icecat = _icecat(tmp_path / "icecat", g, "Canon", "5227B004", "CL-541")
    _upi_returns(monkeypatch, "cambrionix", ["cbrx1098s"])
    filed = _filing(monkeypatch)
    b = _page(base, "Canon CL-541 Colour Inkjet Cartridge - Cyan/Magenta/Yellow", "Cambrionix", ["Canon", "Cambrionix"])
    rc, row = _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    assert rc == 1 and "D17" in _fails(row) and "D18" not in _fails(row)    # the UPI says cambrionix; the title still fails
    [items] = filed
    code, to_key, ev = items[g.lstrip("0")]
    assert code == g.lstrip("0").zfill(14) and to_key == 4242
    assert ev["status_seen"] == "CONFLICT" and ev["fields"] == ["brand", "mpn"]
    assert ev["icecat"]["brand"] == "Canon" and ev["upi"]["brand"] == "cambrionix"
    assert ev["pages"][0]["store_id"] == base["products"][0]["id"]
    [d] = _report(tmp_path)["identity_disputes"]
    assert d["gtin"] == g.lstrip("0") and d["proposal_id"] == 900 and d["created"] is True
    receipt = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert receipt["identity_disputes"] == 1 and receipt["proposals_created"] == 1
    junk = _page(base, "Canon CAMBRIONIX CBRX1098S POWERPAD15S 15 Port UNIV USB Charge & SYNC (5227B004)", "Canon",
                 ["Canon", "Cambrionix"])
    rc, row = _gate(tmp_path, monkeypatch, junk, "--upi", "--icecat-dir", str(icecat))
    assert rc == 1 and "D17" in _fails(row)                                   # the junk title is still caught
    assert any(w["check"] == "D18" for w in row["warns"])                     # and the UPI brand disagreement is listed


def test_agreeing_icecat_names_still_feed_the_d17_name_exception(base, tmp_path, monkeypatch):
    g = base["products"][0]["gtin"]
    icecat = _icecat(tmp_path / "icecat", g, "Le Falcone", "", "Risala For You")
    _upi_returns(monkeypatch, "falcone", [])
    filed = _filing(monkeypatch)
    b = _page(base, "Le Falcone Risala For You Eau de Parfum", "Le Falcone", ["Le Falcone", "Risala"])
    _, row = _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    assert not {"D17", "D18"} & _fails(row) and filed == []                  # no dispute, nothing filed


def test_no_propose_reports_the_dispute_without_filing(base, tmp_path, monkeypatch):
    g = base["products"][0]["gtin"]
    icecat = _icecat(tmp_path / "icecat", g, "Canon", "5227B004", "CL-541")
    _upi_returns(monkeypatch, "cambrionix", [])
    filed = _filing(monkeypatch)
    b = _page(base, "Canon CL-541 Colour Inkjet Cartridge", "Cambrionix", ["Canon", "Cambrionix"])
    _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat), "--no-propose")
    assert filed == []
    [d] = _report(tmp_path)["identity_disputes"]
    assert d["fields"] == ["brand"] and d["proposal_id"] is None


def test_a_filing_error_stops_the_gate(base, tmp_path, monkeypatch, capsys):
    g = base["products"][0]["gtin"]
    icecat = _icecat(tmp_path / "icecat", g, "Canon", "5227B004", "CL-541")
    _upi_returns(monkeypatch, "cambrionix", [])
    _filing(monkeypatch, fail=True)
    b = _page(base, "Canon CL-541 Colour Inkjet Cartridge", "Cambrionix", ["Canon", "Cambrionix"])
    rc, row = _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 2 and out["gate"] == "ERROR" and row == {}                  # no report, no certificate


def test_file_disputes_uses_the_runtime_login_and_hides_driver_errors(tmp_path, monkeypatch):
    upi = _upi_scripts(tmp_path / "upi")
    (upi / "producers" / "resolve_keepa_identity.py").write_text("def _env():\n    pass\n", encoding="utf-8")
    monkeypatch.setenv("PAGE_GATE_UPI_DIR", str(upi))
    monkeypatch.setenv("CRM_DATABASE_URL", "postgresql+psycopg://runtime:secret@db/x")
    monkeypatch.delitem(sys.modules, "resolve_keepa_identity", raising=False)
    calls: dict[str, list] = {"sql": [], "dsn": []}

    class Cur:
        def __init__(self):
            self.row = None

        def execute(self, sql, params=None):
            calls["sql"].append((sql, params))
            self.row = (77, True)

        def fetchone(self):
            return self.row

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            return _CurCtx(Cur())

        def commit(self):
            calls["sql"].append(("COMMIT", None))

    class _CurCtx:
        def __init__(self, c):
            self.c = c

        def __enter__(self):
            return self.c

        def __exit__(self, *a):
            return False

    fake = types.ModuleType("psycopg")
    fake.connect = lambda dsn, **kw: calls["dsn"].append(dsn) or Conn()
    monkeypatch.setitem(sys.modules, "psycopg", fake)
    got = upi_identity.file_disputes({"4006381333931": ("04006381333931", 4242, {"status_seen": "CONFLICT"})})
    assert got == {"4006381333931": {"proposal_id": 77, "created": True}}
    assert calls["dsn"] == ["postgresql://runtime:secret@db/x"]               # the runtime login, never the admin one
    assert calls["sql"][0][0] == "set role crm_runtime"
    sql, params = calls["sql"][1]
    assert "upi.file_register_proposal" in sql and params[:4] == (upi_identity.COMPONENT, "04006381333931", 4242,
                                                                    '{"status_seen": "CONFLICT"}')
    assert calls["sql"][-1][0] == "COMMIT"

    def boom(dsn, **kw):
        raise ValueError(f"cannot connect to {dsn}")

    fake.connect = boom
    with pytest.raises(RuntimeError) as e:
        upi_identity.file_disputes({"4006381333931": ("04006381333931", None, {})})
    assert "secret" not in str(e.value) and "ValueError" in str(e.value)
    monkeypatch.delenv("CRM_DATABASE_URL")
    with pytest.raises(RuntimeError, match="CRM_DATABASE_URL"):
        upi_identity.file_disputes({"4006381333931": ("04006381333931", None, {})})


def test_identities_resolves_each_code_as_stored():
    # a 12-digit UPC with its leading zero stripped is 11 digits, which upi.resolve_product calls INVALID (UPI lead 2026-11-30)
    seen = []

    class Cur:
        def __init__(self):
            self.rows = []

        def execute(self, sql, params=None):
            if "resolve_product" in sql:
                seen.extend(params[0])
                self.rows = [(g, 11, "RESOLVED" if len(g) in (8, 12, 13, 14) else "INVALID") for g in params[0]]
            elif "v_product_identifier" in sql:
                self.rows = [(11, "acme-ab1234")]
            else:
                self.rows = []

        def fetchall(self):
            return self.rows

    out = upi_identity.identities(Cur(), ["012345678905", " 0012345678905 ", "", "000"])
    assert sorted(seen) == ["0012345678905", "012345678905"]                 # as stored, never zero-stripped
    assert list(out) == ["12345678905"] and out["12345678905"]["product_key"] == 11   # the result keyed without zeros


def test_a_upc_with_a_leading_zero_is_filed_as_gtin14(base, tmp_path, monkeypatch):
    # Codex r1 P1: the zero-stripped map key of a 12-digit UPC is 11 digits, which file_register_proposal refuses as INVALID
    upc = "012345678905"
    b = _page(base, "Canon CL-541 Colour Inkjet Cartridge", "Cambrionix", ["Canon", "Cambrionix"])
    b["products"][0]["gtin"] = upc
    icecat = _icecat(tmp_path / "icecat", upc, "Canon", "5227B004", "CL-541")
    _upi_returns(monkeypatch, "cambrionix", [])
    filed = _filing(monkeypatch)
    _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    [items] = filed
    code, _, _ = items["12345678905"]
    assert code == "00012345678905" and len(code) == 14


def test_local_brand_aliases_never_settle_a_dispute(base, tmp_path, monkeypatch):
    # Codex r1 P2: M10a uses no brand-alias logic; a local alias that would make Icecat and the UPI agree is not consulted
    g = base["products"][0]["gtin"]
    monkeypatch.setitem(page_gate.catrules.BRAND_ALIASES, "Canon", "Cambrionix")
    icecat = _icecat(tmp_path / "icecat", g, "Canon", "", "CL-541")
    _upi_returns(monkeypatch, "cambrionix", [])
    filed = _filing(monkeypatch)
    b = _page(base, "Cambrionix PowerPad 15S", "Cambrionix", ["Canon", "Cambrionix"])
    _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    [items] = filed
    assert items[g.lstrip("0")][2]["fields"] == ["brand"]


def test_the_gate_asks_the_upi_to_judge_page_title_and_icecat_brands(base, tmp_path, monkeypatch):
    # M10c wiring: page brand, the store brands leading the title (D17) and the Icecat brand go to upi.canonical_brand
    g = base["products"][0]["gtin"]
    icecat = _icecat(tmp_path / "icecat", g, "Canon", "5227B004", "CL-541")
    _upi_returns(monkeypatch, "canon", [])
    _filing(monkeypatch)
    BRANDS_ASKED.clear()
    b = _page(base, "Canon CAMBRIONIX CL-541 Cartridge", "Canon", ["Canon", "Cambrionix"])
    _gate(tmp_path, monkeypatch, b, "--upi", "--icecat-dir", str(icecat))
    assert BRANDS_ASKED == [{g.lstrip("0"): ["Canon", "Cambrionix"]}]   # page brand, title brands, Icecat (deduplicated)
