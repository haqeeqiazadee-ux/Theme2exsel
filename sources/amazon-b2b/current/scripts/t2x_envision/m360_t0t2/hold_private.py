"""Hold a batch's newly created pages private until they pass the page gate (controller ruling 2026-11-30: no page is
live without a gate PASS). Reads the batch's latest live receipts, sets each created post to private and writes one receipt
<batch>/ops/held_private_<UTC>.json with each page's before and after status. Status change only; content is untouched.
Run through via_uk.py. One line out.

    via_uk.py hold_private.py <batch folder> [--reason TEXT]
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # via_uk.py runs this file with runpy
import batch_runs  # noqa: E402

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
import moq_sync  # noqa: E402


def created_ids(batch: Path) -> list[int]:
    return [r["post_id"] for r in batch_runs.created(batch)[1]]


def main() -> int:
    batch = Path(sys.argv[1])
    reason = sys.argv[sys.argv.index("--reason") + 1] if "--reason" in sys.argv else "created; held private until gate PASS"
    ids = created_ids(batch)
    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    pages, errors = [], []
    for pid in ids:
        try:
            before = s.get(f"{api}/products/{pid}", params={"_fields": "id,status,sku"}, timeout=60).json()
            if before.get("status") != "private":
                s.put(f"{api}/products/{pid}", json={"status": "private"}, timeout=60).raise_for_status()
            after = s.get(f"{api}/products/{pid}", params={"_fields": "id,status"}, timeout=60).json()
            pages.append({"id": pid, "before": before.get("status"), "after": after.get("status"), "sku": before.get("sku")})
            if after.get("status") != "private":
                errors.append(pid)
        except Exception as exc:  # noqa: BLE001 - the type only
            errors.append(pid)
            print(f"could not hold {pid}: {type(exc).__name__}", file=sys.stderr)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = batch / "ops" / f"held_private_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"why": reason, "at": stamp, "pages": pages, "not_held": errors}, indent=1), encoding="utf-8")
    print(json.dumps({"pages": len(ids), "private": sum(p["after"] == "private" for p in pages), "not_held": errors,
                      "receipt": str(out)}))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
