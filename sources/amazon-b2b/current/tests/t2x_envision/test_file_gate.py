"""Behaviour tests for scripts/t2x_envision/file_gate.py, with controls that fail when the gate is wrong."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GATE = REPO / "scripts" / "t2x_envision" / "file_gate.py"
sys.path.insert(0, str(GATE.parent))
import file_gate  # noqa: E402

FAKE_DRIVE = "1Zz" + "AbCdEfGhIjKlMnOpQrStUvWxYz012345"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture()
def fixture_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    (repo / "scripts" / "oneshot").mkdir(parents=True)
    (repo / "scripts" / "oneshot" / "security_gate_s65.py").write_text(
        'import re\nSECRET_PATTERNS = {"stripe_live_key": re.compile(r"sk_live_[0-9A-Za-z]{8,}")}\n', encoding="utf-8"
    )
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    git(repo.parent, "init", "-q", str(repo))
    git(repo, "add", ".")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    guard = tmp_path / "guard.py"
    guard.write_text('import json\nprint(json.dumps({"verdict": "PASS", "failed_check_ids": []}))\n', encoding="utf-8")
    return repo, guard


def run_file_gate(repo: Path, guard: Path, *files: str) -> tuple[int, dict, str]:
    cmd = [sys.executable, str(GATE), "--repo", str(repo), "--base", "HEAD", "--guard", str(guard)]
    for rel in files:
        cmd += ["--file", rel]
    done = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, text=True)
    return done.returncode, json.loads(done.stdout), done.stdout


def test_clean_change_passes_and_prints_only_the_contract(fixture_repo):
    repo, guard = fixture_repo
    (repo / "a.py").write_text("x = 2\n", encoding="utf-8")
    code, data, stdout = run_file_gate(repo, guard, "a.py")
    assert code == 0 and data == {"verdict": "PASS", "failed_check_ids": []}
    assert stdout.count("\n") == 1


def test_syntax_error_fails(fixture_repo):
    repo, guard = fixture_repo
    (repo / "a.py").write_text("def broken(:\n", encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 1 and data["failed_check_ids"] == ["SYNTAX:a.py"]


def test_guard_failure_is_carried_through(fixture_repo, tmp_path):
    repo, _ = fixture_repo
    guard = tmp_path / "failguard.py"
    guard.write_text('import json,sys\nprint(json.dumps({"verdict": "FAIL", "failed_check_ids": ["DF-02-no-disk-check:a.py"]}))\nsys.exit(1)\n', encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 1 and "DF-02-no-disk-check:a.py" in data["failed_check_ids"]


def test_unreadable_guard_output_fails_closed(fixture_repo, tmp_path):
    repo, _ = fixture_repo
    guard = tmp_path / "noise.py"
    guard.write_text('print("not json")\n', encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 1 and data["failed_check_ids"] == ["GUARD:unreadable"]


def test_missing_secret_module_fails_closed(fixture_repo):
    repo, guard = fixture_repo
    shutil.rmtree(repo / "scripts")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 1 and data["failed_check_ids"][0].startswith("GATE-ERROR:")


@pytest.mark.parametrize("line", [f'ID = "{FAKE_DRIVE}"', f"https://docs.google.com/spreadsheets/d/{FAKE_DRIVE[:30]}/edit", f"https://drive.google.com/drive/folders/{FAKE_DRIVE[:30]}"])
def test_new_drive_id_fails_the_gate(fixture_repo, line):
    repo, guard = fixture_repo
    (repo / "a.py").write_text(f"x = 1\n# {line}\n", encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 1 and "DRIVE-ID:a.py" in data["failed_check_ids"]


def test_existing_drive_id_on_an_old_line_is_not_a_new_hit(fixture_repo):
    repo, guard = fixture_repo
    (repo / "a.py").write_text(f"# {FAKE_DRIVE}\nx = 1\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "old id")
    (repo / "a.py").write_text(f"# {FAKE_DRIVE}\nx = 2\n", encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 0, data


def test_a_sha256_is_not_a_drive_id():
    assert not list(file_gate.lint_drive_ids(["1" + "a" * 39], "f.py"))


def test_new_secret_fails_the_gate(fixture_repo):
    repo, guard = fixture_repo
    (repo / "a.py").write_text('x = "sk_live_' + "abc12345" + '"\n', encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "a.py")
    assert code == 1 and "SECRET:stripe_live_key:a.py" in data["failed_check_ids"]


def test_untracked_file_is_checked_whole(fixture_repo):
    repo, guard = fixture_repo
    (repo / "b.py").write_text(f"# {FAKE_DRIVE}\n", encoding="utf-8")
    code, data, _ = run_file_gate(repo, guard, "b.py")
    assert code == 1 and "DRIVE-ID:b.py" in data["failed_check_ids"]


def test_theme_paths_select_the_package_harness(monkeypatch, tmp_path):
    calls: list[str] = []
    monkeypatch.setattr(file_gate, "HARNESSES", (("theme/", lambda repo, rel: calls.append(rel) or ["HARNESS:package_theme:rc1"]),))
    monkeypatch.setattr(file_gate, "guard_verify", lambda *a: [])
    monkeypatch.setattr(file_gate, "load_secret_patterns", lambda repo: {})
    args = type("A", (), {"repo": str(tmp_path), "base": "HEAD", "file": ["theme/x.txt", "other/y.txt"], "guard": "g", "settings": None, "php": "php"})
    assert file_gate.gate(args) == ["HARNESS:package_theme:rc1"]
    assert calls == ["theme/x.txt"]


def test_real_secret_patterns_load():
    patterns = file_gate.load_secret_patterns(REPO)
    assert all(isinstance(rx, re.Pattern) for rx in patterns.values()) and "stripe_live_key" in patterns


def test_a_breaking_stage_gets_a_stable_id_and_its_detail_stays_off_stdout(tmp_path, capsys):
    diag = tmp_path / "diag.txt"

    def boom():
        raise OSError("disk detail")

    assert file_gate.stage("harness_theme", boom, diag) == ["STAGE-ERROR:harness_theme:OSError"]
    assert "disk detail" in diag.read_text(encoding="utf-8")
    assert "disk detail" not in capsys.readouterr().out


def test_the_theme_copy_holds_everything_the_package_gate_reads():
    for part in ("research/localisation/theme-strings", "docs/legal", "roadmap/phase2/amazon_own/prototype"):
        assert part in file_gate.THEME_TREE


def test_loading_patterns_runs_nothing_from_that_module(tmp_path):
    (tmp_path / "scripts" / "oneshot").mkdir(parents=True)
    marker = tmp_path / "ran.txt"
    (tmp_path / "scripts" / "oneshot" / "security_gate_s65.py").write_text(
        f'import re\nopen(r"{marker}", "w").close()\nSECRET_PATTERNS = {{"k": re.compile("x")}}\n', encoding="utf-8"
    )
    assert list(file_gate.load_secret_patterns(tmp_path)) == ["k"]
    assert not marker.exists()
