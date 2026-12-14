"""Offline regression coverage for selecting the newest started live publish run."""
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

OPS = Path(__file__).resolve().parents[2] / "scripts/t2x_envision/m360_t0t2"


@pytest.fixture
def scripts(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected store configuration or request")

    monkeypatch.setitem(sys.modules, "moq_sync", types.SimpleNamespace(moq_load_env=forbidden, woo=forbidden))
    modules = []
    for name in ("guest_scan", "hold_private"):
        spec = importlib.util.spec_from_file_location(name, OPS / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        modules.append(mod)
    monkeypatch.setattr(modules[0].urllib.request, "urlopen", forbidden)
    return modules


def run(batch, name, *, mode=False, receipts=True, verify=True):
    folder = batch / "publish" / name
    folder.mkdir(parents=True)
    if mode is not None:
        (folder / "mode.json").write_text(json.dumps({"dry_run": mode}), encoding="utf-8")
    if receipts:
        (folder / "receipts.jsonl").write_text(json.dumps({"dry_run": mode is True, "ok": True,
            "action": "create", "post_id": 5, "ean": name}), encoding="utf-8")
    if verify:
        (folder / "verify.json").write_text(json.dumps([{"ean": name, "url": f"https://s/{name}"}]), encoding="utf-8")
    return folder


@pytest.mark.parametrize("script", [0, 1])
@pytest.mark.parametrize("empty", [False, True])
def test_missing_latest_live_receipts_aborts_before_side_effects(tmp_path, monkeypatch, scripts, script, empty):
    run(tmp_path, "envision_1")
    latest = run(tmp_path, "envision_2", receipts=False, verify=False)
    if empty:
        (latest / "receipts.jsonl").write_text("", encoding="utf-8")
    assert_aborts(tmp_path, monkeypatch, scripts[script])


def assert_aborts(batch, monkeypatch, script):
    ops = batch / "ops"
    ops.mkdir()
    for name in ("live_scan.json", "enrichment_missing_segments.json"):
        (ops / name).write_bytes(b"existing report")
    before = {p.name: p.read_bytes() for p in ops.iterdir()}
    monkeypatch.setattr(sys, "argv", [script.__name__, str(batch)])
    with pytest.raises(SystemExit, match="ABORT:.*envision_2") as exc:
        script.main()
    assert exc.value.code != 0
    assert {p.name: p.read_bytes() for p in ops.iterdir()} == before


@pytest.mark.parametrize("contents", [None, "", "{broken", "[]", "{}", "directory"])
def test_latest_live_verify_required(tmp_path, monkeypatch, scripts, contents):
    run(tmp_path, "envision_1")
    latest = run(tmp_path, "envision_2", verify=False)
    if contents == "directory":
        (latest / "verify.json").mkdir()
    elif contents is not None:
        (latest / "verify.json").write_text(contents, encoding="utf-8")
    assert_aborts(tmp_path, monkeypatch, scripts[0])


@pytest.mark.parametrize("legacy", [False, True])
def test_newer_dry_run_ignored_and_legacy_receipts_live(tmp_path, monkeypatch, scripts, legacy):
    run(tmp_path, "envision_1", mode=None if legacy else False)
    run(tmp_path, "envision_2", mode=True)
    gs, hp = scripts
    assert hp.created_ids(tmp_path) == [5]
    fetched = []

    def fetch(req, timeout):
        fetched.append(req.full_url)
        return types.SimpleNamespace(read=lambda: b'<div class="pdp">From the manufacturer</div>')

    monkeypatch.setattr(gs.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(sys, "argv", ["guest_scan.py", str(tmp_path)])
    assert gs.main() == 0
    assert fetched == ["https://s/envision_1?nocache=t0t2scan"]
    rows = json.loads((tmp_path / "ops/live_scan.json").read_text(encoding="utf-8"))
    assert [r["k"] for r in rows] == ["envision_1"]


@pytest.fixture
def publisher(monkeypatch):
    path = OPS.parents[2] / "roadmap/phase2/amazon_own/prototype/publish/publish_envision_batch.py"
    spec = importlib.util.spec_from_file_location("publish_envision_batch", path)
    mod = importlib.util.module_from_spec(spec)
    # The publisher prepends import paths; keep that change local to the test.
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec.loader.exec_module(mod)
    return mod


def test_claim_run_folder_same_second_waits_and_preserves_artifacts(tmp_path, publisher):
    start = publisher.dt.datetime(2026, 12, 8, 23, 59, 59, 250000, tzinfo=publisher.dt.timezone.utc)
    current = [start]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        current[0] += publisher.dt.timedelta(seconds=seconds)

    first = publisher.claim_run_folder(tmp_path, clock=lambda: current[0], sleep=sleep)
    artifacts = {"mode.json": b'original mode', "receipts.jsonl": b'original receipts',
                 "verify.json": b'original verify'}
    for name, contents in artifacts.items():
        (first / name).write_bytes(contents)
    second = publisher.claim_run_folder(tmp_path, clock=lambda: current[0], sleep=sleep)
    assert first.name == "envision_20261208T235959Z"
    assert second.name == "envision_20261209T000000Z"
    assert first.name < second.name
    assert sleeps == [0.75]
    assert list(second.iterdir()) == []
    assert {p.name: p.read_bytes() for p in first.iterdir()} == artifacts


def test_claim_run_folder_collisions_are_bounded(tmp_path, publisher):
    now = publisher.dt.datetime(2026, 12, 8, tzinfo=publisher.dt.timezone.utc)
    existing = publisher.claim_run_folder(tmp_path, clock=lambda: now)
    sleeps, calls = [], []

    def clock():
        calls.append(now)
        return now

    with pytest.raises(SystemExit, match="ABORT: could not claim"):
        publisher.claim_run_folder(tmp_path, clock=clock, sleep=sleeps.append, attempts=3)
    assert len(calls) == 3
    assert sleeps == [1, 1]
    assert list((tmp_path / "publish").iterdir()) == [existing]
    assert list(existing.iterdir()) == []


def test_publish_claim_failure_precedes_store_access(tmp_path, publisher, monkeypatch):
    def abort(batch):
        raise SystemExit("claim exhausted")

    def forbidden(*args, **kwargs):
        pytest.fail("store access before folder claim")

    monkeypatch.setattr(publisher, "claim_run_folder", abort)
    monkeypatch.setitem(sys.modules, "live_theme_sync", types.SimpleNamespace(client=forbidden))
    monkeypatch.setattr(publisher.urllib.request, "urlopen", forbidden)
    with pytest.raises(SystemExit, match="claim exhausted"):
        publisher.publish(tmp_path, dry=False)
    assert list(tmp_path.iterdir()) == []


def test_claim_run_folder_propagates_other_filesystem_errors(tmp_path, publisher, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "mkdir", denied)
    with pytest.raises(PermissionError, match="denied"):
        publisher.claim_run_folder(tmp_path, sleep=lambda _: pytest.fail("unexpected sleep"))
