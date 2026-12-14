"""SESSION_PROTOCOL.md section 4 step 4: every page the page gate FAILs in a batch run is set to private in the same run
(a failing page is never left public). Exception (controller ruling, 2 Dec 2026, option A): a page whose ONLY fail codes are D15/S15 (no photo: the theme shows
a placeholder for the no-image IT set) stays public. It still FAILs the gate, so it is never certified, advertised or put in a
Merchant feed, but it is not hidden; it is reported as NOPHOTO-PLACEHOLDER. Any other fail code, alone or beside D15/S15, hides
as before.
Reads <batch>/ops/page_gate.json (the gate's --out report), writes one receipt per page
to <batch>/ops/hidden_<id>.json and appends a HOLD line to C:/q/page-qa/COMMS_LOG.md. Run through via_uk.py. One line out.

    via_uk.py hide_failed.py <batch folder>
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
import moq_sync  # noqa: E402

LOG = Path("C:/q/page-qa/COMMS_LOG.md")
NOPHOTO_CODES = frozenset({"D15", "S15"})   # class NOPHOTO-PLACEHOLDER: a FAIL for ads, never a reason to hide a public page


def nophoto_only(r: dict) -> bool:
    """True when every fail code of the page is D15 or S15 (and there is at least one)."""
    codes = {f.get("check", "?") for f in r.get("fails") or []}
    return bool(codes) and codes <= NOPHOTO_CODES


def main() -> int:
    batch = Path(sys.argv[1])
    report = json.loads((batch / "ops" / "page_gate.json").read_text(encoding="utf-8"))
    all_failed = [r for r in report.get("products") or [] if r.get("verdict") == "FAIL"]
    kept = [int(r["id"]) for r in all_failed if nophoto_only(r)]
    failed = [r for r in all_failed if not nophoto_only(r)]
    if not failed:
        if kept:   # nothing to hide, but the no-photo pages are still reported in the log (class NOPHOTO-PLACEHOLDER)
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
            with LOG.open("a", encoding="utf-8") as fh:
                fh.write(f"- {now} NOTE (builder, automatic): batch {batch.name}: NOPHOTO-PLACEHOLDER kept public {kept}; "
                         f"report {batch / 'ops' / 'page_gate.json'}\n")
        print(json.dumps({"failed": 0, "hidden": [], "nophoto_placeholder_kept_public": kept}))
        return 0
    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    hidden, errors = [], []
    for r in failed:
        pid = int(r["id"])
        rules = ",".join(f.get("check", "?") for f in r.get("fails") or [])
        try:
            before = s.get(f"{api}/products/{pid}", params={"_fields": "id,status,sku"}, timeout=60).json()
            s.put(f"{api}/products/{pid}", json={"status": "private"}, timeout=60).raise_for_status()
            after = s.get(f"{api}/products/{pid}", params={"_fields": "id,status"}, timeout=60).json()
            (batch / "ops" / f"hidden_{pid}.json").write_text(json.dumps({"why": f"page gate FAIL {rules}", "fails": r.get("fails"),
                                                                          "before": before, "after": after}, indent=1),
                                                              encoding="utf-8")
            if after.get("status") == "private":
                hidden.append(pid)
            else:
                errors.append(pid)
        except Exception as exc:  # noqa: BLE001 - the type only
            errors.append(pid)
            print(f"could not hide {pid}: {type(exc).__name__}", file=sys.stderr)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"- {now} HOLD (builder, automatic): batch {batch.name}: page gate FAIL -> set private {hidden}"
                 + (f"; COULD NOT HIDE {errors} (escalate)" if errors else "")
                 + (f"; NOPHOTO-PLACEHOLDER kept public {kept}" if kept else "") + f"; report {batch / 'ops' / 'page_gate.json'}\n")
    print(json.dumps({"failed": len(failed), "hidden": hidden, "not_hidden": errors, "nophoto_placeholder_kept_public": kept}))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
