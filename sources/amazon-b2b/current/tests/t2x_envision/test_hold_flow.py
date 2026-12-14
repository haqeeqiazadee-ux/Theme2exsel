"""Hold flow (controller 2026-11-30): no Envision page is public before the page gate passes."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / "roadmap/phase2/amazon_own/prototype/publish"
OPS = ROOT / "scripts/t2x_envision/m360_t0t2"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, OPS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rp = load("release_passed")
lc = load("upi_link_check")
br = load("batch_runs")


def gate(*rows):
    return {"products": [{"id": i, "verdict": v, "fails": [{"check": c} for c in checks]} for i, v, checks in rows]}


# ---- release_passed.decide ----------------------------------------------------------------------------------------
def test_release_pass_and_d01_only_fail():
    rel, keep = rp.decide(gate((1, "PASS", []), (2, "FAIL", ["D01"])), [1, 2], {"D01"})
    assert rel == [1, 2] and keep == {}


def test_keep_any_other_failure_error_or_missing():
    rel, keep = rp.decide(gate((1, "FAIL", ["D01", "S03"]), (2, "ERROR", []), (3, "FAIL", [])), [1, 2, 3, 4], {"D01"})
    assert rel == [] and set(keep) == {1, 2, 3, 4}
    assert "S03" in keep[1] and keep[4] == "no gate verdict"


def test_no_allow_list_releases_only_pass():
    rel, _ = rp.decide(gate((1, "PASS", []), (2, "FAIL", ["D01"])), [1, 2], set())
    assert rel == [1]


def test_only_this_batchs_held_pages_are_released():
    rel, _ = rp.decide(gate((1, "PASS", []), (9, "PASS", [])), [1], set())
    assert rel == [1]


def _receipts(tmp: Path, rows, dry=False):
    run = tmp / "publish" / "envision_20261130T000000Z"
    run.mkdir(parents=True)
    (run / "receipts.jsonl").write_text("\n".join(json.dumps({**r, "dry_run": dry}) for r in rows), encoding="utf-8")


def test_held_ids_reads_live_creates_only(tmp_path):
    _receipts(tmp_path, [{"post_id": 5, "ok": True, "action": "create", "product_key": 1, "ean": "1"},
                         {"post_id": 6, "ok": True, "action": "update", "product_key": 2, "ean": "2"},
                         {"ok": False, "action": "create", "ean": "3"}])
    assert rp.held_ids(tmp_path) == [5]
    assert lc.created(tmp_path)[1] == [{"post_id": 5, "product_key": 1, "ean": "1"}]


# ---- upi_link_check.check -----------------------------------------------------------------------------------------
def test_linked_only_when_resolved_to_the_receipts_product():
    pages = [{"post_id": 1, "product_key": 10, "ean": "a"}, {"post_id": 2, "product_key": 20, "ean": "b"},
             {"post_id": 3, "product_key": 30, "ean": "c"}]
    answers = {1: (10, "RESOLVED"), 2: (99, "RESOLVED"), 3: (None, "UNKNOWN")}
    rows = lc.check(pages, lambda pid: answers[pid])
    assert [r["linked"] for r in rows] == [True, False, False]


# ---- worker, driver and shell wiring --------------------------------------------------------------------------------
def test_worker_hold_creates_private_and_keeps_existing_status():
    src = (PUB / "exsel_pick_worker.php").read_text(encoding="utf-8")
    assert "$hold = in_array( 'hold', $args, true );" in src
    body = re.sub(r"\s+", " ", src)
    assert ("if ( ! $hold ) { $product->set_status( 'publish' ); } elseif ( ! $id ) { $product->set_status( 'private' ); }"
            in body)
    assert body.count("set_status( 'publish' )") == 1


def test_driver_passes_hold_and_skips_guest_fetch():
    src = (PUB / "publish_envision_batch.py").read_text(encoding="utf-8")
    assert '(" hold" if hold else "")' in src
    assert 'hold=mode == "live"' in src          # a live run always holds (Codex hold r1 P1)
    assert 'extra = set(sys.argv[3:]) - {"--hold"}' in src and "unknown option" in src
    assert '(out_dir / "mode.json")' in src
    assert '"status": "held_private"' in src


def test_src_batch_creates_only_held_and_releases_through_the_gate():
    sh = (OPS / "publish_src_batch.sh").read_text(encoding="utf-8")
    lives = re.findall(r"publish_envision_batch\.py live [^\n>]*", sh)
    assert lives and all("--hold" in x for x in lives)
    order = [sh.index(s) for s in ("live $B --hold", "upi_link_check.py", "M360_PREGATE=1 bash post_publish.sh",
                                   "release_passed.py $B --plan $PLAN --allow D01", 'gate_batch.sh "$B" "$IDS" full')]
    assert order == sorted(order)
    assert 'if [ "$STAGE" != resume ]' in sh and "exit 3" in sh


def test_gate_modes():
    g = (OPS / "gate_batch.sh").read_text(encoding="utf-8")
    assert "pre) CSV=C:/q/page-qa/VERDICTS_pregate.csv" in g and "full) CSV=C:/q/page-qa/VERDICTS.csv" in g
    pre = g.index('[ "$MODE" = pre ]')
    assert pre < g.index("hide_failed.py")   # a pre-gate FAIL never reaches hide_failed
    pp = (OPS / "post_publish.sh").read_text(encoding="utf-8")
    assert 'gate_batch.sh "$B" "$IDS" pre' in pp and 'gate_batch.sh "$B" "$IDS" full' in pp
    assert pp.index("M360_PREGATE") < pp.index("guest_scan.py")


# ---- batch_runs: the newest live run only (Codex hold r1 P2) -----------------------------------------------------------
def _run(tmp: Path, name: str, rows, mode=None):
    run = tmp / "publish" / name
    run.mkdir(parents=True)
    if mode is not None:
        (run / "mode.json").write_text(json.dumps({"dry_run": mode}), encoding="utf-8")
    if rows is not None:
        (run / "receipts.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_newest_live_run_without_receipts_stops_not_falls_back(tmp_path):
    _run(tmp_path, "envision_20261130T000000Z", [{"post_id": 5, "ok": True, "action": "create", "dry_run": False}])
    _run(tmp_path, "envision_20261130T010000Z", None, mode=False)      # live run died before receipts
    import pytest
    with pytest.raises(SystemExit):
        br.created(tmp_path)
    (tmp_path / "publish" / "envision_20261130T010000Z" / "receipts.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit):
        br.created(tmp_path)


def test_a_later_dry_run_does_not_hide_the_live_run(tmp_path):
    _run(tmp_path, "envision_20261130T000000Z", [{"post_id": 5, "ok": True, "action": "create", "product_key": 1, "ean": "e"}],
         mode=False)
    _run(tmp_path, "envision_20261130T010000Z", [{"post_id": 0, "ok": True, "action": "create", "dry_run": True}], mode=True)
    assert br.created(tmp_path) == ("envision_20261130T000000Z", [{"post_id": 5, "product_key": 1, "ean": "e"}])


def test_release_gates_errored_pages_and_shell_gates_whatever_release_returned():
    src = (OPS / "release_passed.py").read_text(encoding="utf-8")
    assert 'to_gate = sorted({p["id"] for p in pages if p["after"] == "publish"} | set(errors))' in src
    sh = (OPS / "publish_src_batch.sh").read_text(encoding="utf-8")
    rel = sh.index("release_passed.py")
    # Codex hold r2: the plan (written before any PUT) names the pages to gate; the only exit before the gate is "no plan"
    assert "--plan $PLAN" in sh and "['candidates']" in sh and sh.index('gate_batch.sh "$B" "$IDS" full') > rel
    between = sh[rel:sh.index("IDS=$(")]
    assert between.count("exit 1") == 1 and '[ -f "$PLAN" ] ||' in between
    assert src.index("plan.write_text(") < src.index("s.put(")
    assert "already exists" in src and "--plan <new path> is required" in src


def test_release_refuses_without_a_fresh_plan(tmp_path, monkeypatch):
    import pytest
    (tmp_path / "ops").mkdir()
    (tmp_path / "ops" / "page_gate.json").write_text(json.dumps({"products": []}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["release_passed.py", str(tmp_path), "--allow", "D01"])
    with pytest.raises(SystemExit, match="required"):
        rp.main()
    plan = tmp_path / "plan.json"
    plan.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["release_passed.py", str(tmp_path), "--plan", str(plan)])
    with pytest.raises(SystemExit, match="already exists"):
        rp.main()
    pp = (OPS / "post_publish.sh").read_text(encoding="utf-8")
    assert 'run_docs.py live --batch "$B" 2>&1 | tail -1 | cut -c1-200 || { echo "ABORT docs live"; exit 1; }' in pp


# ---- resume: a resume run only updates the pages the hold run created (R43, 3 Dec 2026) ----------------------------------
def test_resume_release_considers_updated_pages_only_when_asked(tmp_path):
    _receipts(tmp_path, [{"post_id": 5, "ok": True, "action": "update", "product_key": 1, "ean": "1"},
                         {"post_id": 6, "ok": True, "action": "update", "product_key": 2, "ean": "2"},
                         {"post_id": 7, "ok": False, "action": "update", "ean": "3"}])
    assert rp.held_ids(tmp_path) == []                                  # a first run: creates only (an update may be a legacy page)
    assert rp.held_ids(tmp_path, include_updated=True) == [5, 6]        # a resume: the pages it updated, receipt ok only


def test_resume_release_main_plans_and_gates_the_updated_pages(tmp_path, monkeypatch):
    _receipts(tmp_path, [{"post_id": 5, "ok": True, "action": "update", "product_key": 1, "ean": "1"}])
    (tmp_path / "ops").mkdir()
    (tmp_path / "ops" / "page_gate.json").write_text(json.dumps(gate((5, "FAIL", ["D05"]))), encoding="utf-8")
    for extra, kept in (([], {}), (["--include-updated"], {"5": "FAIL: D05"})):
        plan = tmp_path / f"plan{len(extra)}.json"
        monkeypatch.setattr(sys, "argv", ["release_passed.py", str(tmp_path), "--plan", str(plan), "--allow", "D01", *extra])
        assert rp.main() == 0
        out = json.loads(sorted((tmp_path / "ops").glob("released_*.json"))[-1].read_text(encoding="utf-8"))
        assert out["kept_private"] == kept and json.loads(plan.read_text(encoding="utf-8"))["candidates"] == []


def test_only_the_resume_stage_passes_include_updated():
    sh = (OPS / "publish_src_batch.sh").read_text(encoding="utf-8")
    assert 'RFLAGS=""; [ "$STAGE" = resume ] && RFLAGS="--include-updated"' in sh
    assert "--allow D01 $RFLAGS" in sh
