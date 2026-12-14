"""R43 addendum: a missing 'From the manufacturer' block is REPORTED, never blocking; every other guest-scan flag still blocks."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

OPS = Path(__file__).resolve().parents[2] / "scripts/t2x_envision/m360_t0t2"
spec = importlib.util.spec_from_file_location("guest_scan", OPS / "guest_scan.py")
gs = importlib.util.module_from_spec(spec)
sys.modules["guest_scan"] = gs
spec.loader.exec_module(gs)

PDP = '<div class="pdp"><h2>Key facts</h2><p>Product description</p></div><footer></footer>'
MFR = '<h2>From the manufacturer</h2>'
STAFF = '<div class="m360-staff">Staff only</div>'
OFFSITE = '<a href="https://evil.example/x">doc</a>'


class _Resp:
    def __init__(self, body: str) -> None:
        self.body = body

    def read(self) -> bytes:
        return self.body.encode()


def _run(tmp_path, monkeypatch, pages: dict[str, str]) -> tuple[int, str]:
    run = tmp_path / "publish" / "envision_1"
    run.mkdir(parents=True)
    (run / "mode.json").write_text(json.dumps({"dry_run": False}), encoding="utf-8")
    (run / "receipts.jsonl").write_text("\n".join(json.dumps({"ean": e, "dry_run": False, "ok": True}) for e in pages), encoding="utf-8")
    (run / "verify.json").write_text(json.dumps([{"ean": e, "url": f"https://s/{e}/", "status": "publish"} for e in pages]), encoding="utf-8")
    monkeypatch.setattr(gs.urllib.request, "urlopen", lambda req, timeout=0: _Resp(pages[req.full_url.split("/")[3]]))
    monkeypatch.setattr(sys, "argv", ["guest_scan.py", str(tmp_path)])
    return gs.main(), ""


def test_missing_manufacturer_block_is_reported_not_blocking(tmp_path, monkeypatch, capsys):
    rc, _ = _run(tmp_path, monkeypatch, {"A": PDP, "B": PDP.replace("<footer>", MFR + "<footer>")})
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["bad"] == [] and out["missing_mfr"] == ["A"]
    rows = json.loads((tmp_path / "ops/enrichment_missing_segments.json").read_text(encoding="utf-8"))
    assert rows == [{"ean": "A", "missing": "From the manufacturer"}]


def test_other_flags_still_block(tmp_path, monkeypatch, capsys):
    pages = {"T": "<html>no template</html>", "S": PDP.replace("<footer>", STAFF + "<footer>"), "O": PDP.replace("<footer>", OFFSITE + "<footer>")}
    rc, _ = _run(tmp_path, monkeypatch, pages)
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and sorted(out["bad"]) == ["O", "S", "T"]


def test_pure_helpers_negative_control():
    assert gs.blocking({"k": "x", "v2": True, "mfr": False}) is False
    for bad in ({"error": "X"}, {"v2": False}, {"v2": True, "staff": True}, {"v2": True, "offsite": 1}):
        assert gs.blocking({"k": "x", **bad}) is True
    assert gs.missing_segments([{"k": "e", "v2": False, "mfr": False}, {"k": "f", "error": "X"}]) == []
