"""Hold flow release (controller 2026-11-30): publish the held pages of a batch that the page gate passed.

Reads <batch>/ops/page_gate.json and the batch's latest live (held) create receipts. A held page is released when its gate
verdict is PASS, or FAIL with every failing check named in --allow (the pre-release gate runs on PRIVATE pages, so D01
"status is private" is expected there and nothing else may fail). ERROR, a missing verdict or any other failing check keeps
the page private. Only a page that is private now is switched (private -> publish). One receipt
<batch>/ops/released_<UTC>.json with each page's before and after status. Run through via_uk.py. One line out.

    via_uk.py release_passed.py <batch folder> --plan <new path> [--allow D01[,D02]]

--plan (Codex hold r2): before any page is touched, the list of pages this run may publish is written to that path, which
must not exist yet. The caller gates every page in it, so a release that dies part-way never leaves a public page ungated.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))   # via_uk.py runs this file with runpy
import batch_runs  # noqa: E402


def held_ids(batch: Path, include_updated: bool = False) -> list[int]:
    """Pages this release may publish: the newest live run's creates, or with include_updated (a resume) its creates and updates."""
    rows = (batch_runs.acted_on if include_updated else batch_runs.created)(batch)[1]
    return [p["post_id"] for p in rows]


def decide(report: dict[str, Any], ids: list[int], allow: set[str]) -> tuple[list[int], dict[int, str]]:
    """(pages to release, {page kept private: why})."""
    by_id = {int(r["id"]): r for r in report.get("products") or [] if str(r.get("id", "")).isdigit()}
    release, keep = [], {}
    for pid in ids:
        r = by_id.get(pid)
        if r is None:
            keep[pid] = "no gate verdict"
            continue
        verdict = r.get("verdict")
        fails = {str(f.get("check", "?")) for f in r.get("fails") or []}
        if verdict == "PASS" or (verdict == "FAIL" and fails and fails <= allow):
            release.append(pid)
        else:
            keep[pid] = f"{verdict}: {','.join(sorted(fails - allow)) or '-'}"
    return release, keep


def main() -> int:
    if len(sys.argv) < 2 or not Path(sys.argv[1]).is_dir():
        print(__doc__)
        return 4
    batch = Path(sys.argv[1])
    allow = set(filter(None, sys.argv[sys.argv.index("--allow") + 1].split(","))) if "--allow" in sys.argv else set()
    report = json.loads((batch / "ops" / "page_gate.json").read_text(encoding="utf-8"))
    if "--plan" not in sys.argv:
        raise SystemExit("ABORT: --plan <new path> is required; nothing done")
    plan = Path(sys.argv[sys.argv.index("--plan") + 1])
    if plan.exists():
        raise SystemExit(f"ABORT: plan {plan} already exists (one plan per release run); nothing done")
    release, keep = decide(report, held_ids(batch, "--include-updated" in sys.argv), allow)
    plan.write_text(json.dumps({"batch": batch.name, "candidates": release, "allow": sorted(allow)}), encoding="utf-8")
    pages, errors = [], []
    if release:
        sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
        import moq_sync  # noqa: PLC0415

        moq_sync.moq_load_env()
        s, api = moq_sync.woo()
        for pid in release:
            try:
                before = s.get(f"{api}/products/{pid}", params={"_fields": "id,status"}, timeout=60).json().get("status")
                if before == "private":
                    s.put(f"{api}/products/{pid}", json={"status": "publish"}, timeout=60).raise_for_status()
                after = s.get(f"{api}/products/{pid}", params={"_fields": "id,status"}, timeout=60).json().get("status")
                pages.append({"id": pid, "before": before, "after": after})
                if after != "publish":
                    errors.append(pid)
            except Exception as exc:  # noqa: BLE001 - the type only
                errors.append(pid)
                print(f"could not release {pid}: {type(exc).__name__}", file=sys.stderr)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = batch / "ops" / f"released_{stamp}.json"
    # to_gate: every page that is or may be public now - released ones and any whose release errored (the PUT may have
    # landed). The caller runs the full gate on these whatever this exit code is (Codex hold r1 P1)
    to_gate = sorted({p["id"] for p in pages if p["after"] == "publish"} | set(errors))
    out.write_text(json.dumps({"allow": sorted(allow), "released": pages, "kept_private": {str(k): v for k, v in keep.items()},
                               "not_released": errors, "to_gate": to_gate}, indent=1), encoding="utf-8")
    print(json.dumps({"released": sum(p["after"] == "publish" for p in pages), "kept_private": len(keep),
                      "not_released": errors, "receipt": str(out)}))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
