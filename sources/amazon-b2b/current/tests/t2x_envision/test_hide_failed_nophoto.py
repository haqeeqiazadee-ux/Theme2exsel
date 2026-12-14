"""hide_failed.py: a page whose only fail codes are D15/S15 (no photo, theme placeholder) stays public (controller ruling, option A,
2 Dec 2026); any other fail code hides it as before. Negative control: D15 + a real code still hides."""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "scripts" / "t2x_envision" / "m360_t0t2" / "hide_failed.py"


class FakeResp:
    def __init__(self, data):
        self._d = data

    def json(self):
        return self._d

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self):
        self.status = {}
        self.puts = []

    def get(self, url, params=None, timeout=None):
        pid = int(url.rsplit("/", 1)[1])
        return FakeResp({"id": pid, "status": self.status.get(pid, "publish"), "sku": f"s{pid}"})

    def put(self, url, json=None, timeout=None):
        pid = int(url.rsplit("/", 1)[1])
        self.puts.append(pid)
        self.status[pid] = json["status"]
        return FakeResp({})


@pytest.fixture()
def hf(monkeypatch, tmp_path):
    session = FakeSession()
    fake = types.ModuleType("moq_sync")
    fake.moq_load_env = lambda: None
    fake.woo = lambda: (session, "https://store.example/wp-json/wc/v3")
    monkeypatch.setitem(sys.modules, "moq_sync", fake)
    spec = importlib.util.spec_from_file_location("hide_failed_under_test", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "LOG", tmp_path / "COMMS_LOG.md")
    mod.session = session
    return mod


def run(hf, tmp_path, monkeypatch, capsys, products):
    (tmp_path / "ops").mkdir(exist_ok=True)
    (tmp_path / "ops" / "page_gate.json").write_text(json.dumps({"products": products}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["hide_failed.py", str(tmp_path)])
    rc = hf.main()
    return rc, json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def fail(pid, *codes):
    return {"id": pid, "verdict": "FAIL", "fails": [{"check": c} for c in codes]}


def test_pages_failing_only_d15_s15_stay_public_and_are_reported(hf, tmp_path, monkeypatch, capsys):
    rc, out = run(hf, tmp_path, monkeypatch, capsys, [fail(1, "D15", "S15"), fail(2, "S15"), fail(3, "D15")])
    assert rc == 0 and out["hidden"] == [] and out["nophoto_placeholder_kept_public"] == [1, 2, 3]
    assert hf.session.puts == []                                   # nothing was set private
    assert not list((tmp_path / "ops").glob("hidden_*.json"))
    log = (tmp_path / "COMMS_LOG.md").read_text(encoding="utf-8")    # Codex r1 P2: an all-no-photo batch is still logged
    assert "NOPHOTO-PLACEHOLDER kept public [1, 2, 3]" in log and "set private" not in log


def test_negative_control_d15_beside_a_real_code_still_hides(hf, tmp_path, monkeypatch, capsys):
    rc, out = run(hf, tmp_path, monkeypatch, capsys, [fail(10, "D15", "D05"), fail(11, "S15", "D15", "S20"), fail(12, "D05")])
    assert rc == 0 and out["hidden"] == [10, 11, 12] and out["nophoto_placeholder_kept_public"] == []
    assert hf.session.puts == [10, 11, 12]


def test_mixed_batch_hides_only_the_real_fails_and_logs_both(hf, tmp_path, monkeypatch, capsys):
    rc, out = run(hf, tmp_path, monkeypatch, capsys, [fail(1, "D15"), fail(2, "D01"), {"id": 3, "verdict": "PASS", "fails": []}])
    assert out["hidden"] == [2] and out["nophoto_placeholder_kept_public"] == [1] and hf.session.puts == [2]
    line = (tmp_path / "COMMS_LOG.md").read_text(encoding="utf-8")
    assert "set private [2]" in line and "NOPHOTO-PLACEHOLDER kept public [1]" in line


def test_a_fail_with_no_codes_is_not_nophoto_and_still_hides(hf):
    assert not hf.nophoto_only({"id": 1, "verdict": "FAIL", "fails": []})
    assert hf.nophoto_only(fail(1, "D15")) and not hf.nophoto_only(fail(1, "D15", "D16"))
