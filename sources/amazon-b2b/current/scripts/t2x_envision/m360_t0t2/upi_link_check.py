"""Hold flow step 2 (controller 2026-11-30): are the pages this batch just created linked in the UPI yet?

A created page is linked when upi.resolve_store_listing(store, post_id) answers RESOLVED with the product_key the create
receipt carries. Until then every follow-up write (m360 sections, gapfill, docs) refuses as CONFLICT, so post_publish waits.
Read-only on DM CRM (one lookup per page). Unlinked pages are filed for the UPI lead in the proposals inbox (we never
write upi.*). Writes <batch>/ops/upi_link_check.json. One line out. Exit 0 all linked, 3 some unlinked, 4 bad input.

    python -X utf8 upi_link_check.py <batch folder>
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

STORE = "envision-connect.com"
PUBLISH_DIR = Path(os.environ.get("M360_PUBLISH_DIR", "C:/q/wt-m360b1/roadmap/phase2/amazon_own/prototype/publish"))
INBOX = Path(os.environ.get("UPI_PROPOSALS_INBOX", "S:/q/upi-proposals/inbox"))


sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch_runs  # noqa: E402

created = batch_runs.created   # the newest live run only, never an older run's pages (Codex hold r1 P2)


def check(pages: list[dict[str, Any]], lookup: Callable[[int], tuple[Any, str]]) -> list[dict[str, Any]]:
    """lookup(post_id) -> (product_key, status). Linked only when RESOLVED to the receipt's own product_key."""
    out = []
    for p in pages:
        key, status = lookup(p["post_id"])
        linked = status == "RESOLVED" and key is not None and p["product_key"] is not None and int(key) == int(p["product_key"])
        out.append({**p, "upi_status": status, "upi_product_key": key, "linked": linked})
    return out


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        print(__doc__)
        return 4
    batch = Path(sys.argv[1])
    run, pages = created(batch)
    sys.path.insert(0, str(PUBLISH_DIR))
    import upi_publish  # noqa: PLC0415

    with upi_publish.UpiSession(True) as resolver:
        rows = check(pages, lambda pid: (lambda i: (i.product_key, i.status))(resolver.store_listing(STORE, {"id": pid})))
    unlinked = [r for r in rows if not r["linked"]]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (batch / "ops").mkdir(parents=True, exist_ok=True)
    (batch / "ops" / "upi_link_check.json").write_text(json.dumps({"run": run, "at": stamp, "pages": rows}, indent=1),
                                                     encoding="utf-8")
    if unlinked:
        INBOX.mkdir(parents=True, exist_ok=True)
        (INBOX / f"m360_{batch.name}_new_listings.json").write_text(json.dumps({
            "kind": "store_listing_registration", "source": f"Media360 hold-flow create {batch.name} ({run})", "store": STORE,
            "reason": "created PRIVATE for a RESOLVED product; resolve_store_listing does not answer RESOLVED to that product yet",
            "listings": [{"listing_id": r["post_id"], "product_key": r["product_key"], "gtin": r["ean"], "upi_status": r["upi_status"]}
                         for r in unlinked]}, indent=1), encoding="utf-8")
    print(json.dumps({"batch": batch.name, "created": len(rows), "linked": len(rows) - len(unlinked),
                      "unlinked": [r["post_id"] for r in unlinked][:50]}))
    return 3 if unlinked else 0


if __name__ == "__main__":
    sys.exit(main())
