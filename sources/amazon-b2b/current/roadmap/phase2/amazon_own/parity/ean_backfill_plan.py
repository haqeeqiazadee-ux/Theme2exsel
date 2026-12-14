"""WP-N slice D task 2: EAN backfill DRY-RUN planning only.

Closes the gap recorded in
qa/wave0-env/artifacts/parity/searchable-identifier-boundary.json: the
enrichment/backfill pipeline (scripts/enrichment/import_to_wp.py +
scripts/enrichment/ff_meta_apply.php) writes the `ff_ean` DISPLAY field only.
The storefront exact-identifier search bridge
(roadmap/phase2/amazon_own/ff-amz-search.php) resolves EAN/GTIN terms via the
native WooCommerce `_global_unique_id` meta key, which that pipeline never
touches. This module plans (never applies) writes that keep both keys in
sync, given a local products fixture.

Hard safety contract
---------------------
* This module NEVER connects to anything -- no SSH, no HTTP, no WP-CLI. It is
  a pure function over a local JSON fixture, run entirely offline.
* `mode='apply'` is unconditionally refused. There is no code path in this
  file that can write to a live or cloned WordPress instance. Applying a plan
  this module produces is a SEPARATE, out-of-scope action that requires
  Codex checkpoint Q3 acceptance and an isolated dev-clone target (see
  roadmap/phase2/amazon_own/parity/devssh.py's DevCloneGuardError pattern).
* Output is a pure function of the input fixture: no wall-clock timestamp,
  process id, or random value is embedded anywhere in the plan or the
  rollback manifest, so identical input bytes always produce identical
  output bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
from typing import Any

REPO = pathlib.Path(__file__).resolve().parents[4]
DEFAULT_FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "ean_backfill_sample_products.json"
DEFAULT_OUT = REPO / "qa/wave0-env/artifacts/parity/ean-backfill-plan.json"

PRIMARY_META_KEY = "_global_unique_id"   # native WooCommerce GTIN key; the searchable one
SECONDARY_META_KEY = "ff_ean"            # display-only key kept in sync for consistency

_GTIN_RE = re.compile(r"^\d{8,14}$")


def _clean_ean(value: Any) -> str | None:
    """Digits-only GTIN, 8-14 digits, else None. Mirrors ff_sanitize_value()
    in scripts/enrichment/ff_meta_apply.php:91 and gtin()/_sanitize_field() in
    scripts/enrichment/import_to_wp.py:17,93-97, so a value this planner
    accepts is a value the live worker would also accept."""
    if value is None:
        return None
    digits = "".join(c for c in str(value) if c.isdigit())
    return digits if _GTIN_RE.match(digits) else None


def _row_id(sku: str, index: int) -> str:
    """A post_id PLACEHOLDER, never a real WordPress post ID. Local fixtures
    have no live database to resolve a real post_id against; the apply-time
    worker (out of scope here) is responsible for its own SKU->post_id
    resolution via wc_get_product_id_by_sku(), exactly as
    scripts/enrichment/ff_product_create.php:44 already does."""
    return f"PLACEHOLDER::{sku}" if sku else f"PLACEHOLDER::ROW-{index}"


def build_plan(fixture: list[dict[str, Any]], *, meta_key: str = PRIMARY_META_KEY) -> dict[str, Any]:
    """Pure function: fixture rows in, a deterministic dry-run plan out.

    Sorting by SKU (not fixture order) is what makes the plan stable under
    fixture reordering as well as re-runs of the same fixture.
    """
    fixture_bytes = json.dumps(fixture, sort_keys=True, ensure_ascii=False).encode("utf-8")
    fixture_hash = hashlib.sha256(fixture_bytes).hexdigest()

    rows: list[dict[str, Any]] = []
    ordered = sorted(enumerate(fixture), key=lambda pair: (str(pair[1].get("sku") or ""), pair[0]))
    for index, item in ordered:
        sku = str(item.get("sku") or "").strip()
        source = str(item.get("source") or "unknown")
        proposed = _clean_ean(item.get("proposed_ean"))
        # The fixture always describes the pre-plan state of the primary
        # (searchable) key under this fixed field name, regardless of which
        # --meta-key the plan targets -- decoupling the fixture schema from a
        # specific WordPress meta key name.
        current_primary = item.get("current_ean_global_unique_id")
        current_secondary = item.get("current_ff_ean")

        writes: list[dict[str, Any]] = []
        if proposed is None:
            action = "skip_invalid_ean" if nonempty(item.get("proposed_ean")) else "skip_missing_proposed_ean"
        else:
            if proposed != (current_primary or None):
                writes.append({
                    "meta_key": meta_key,
                    "old_value": current_primary or None,
                    "new_value": proposed,
                })
            if proposed != (current_secondary or None):
                writes.append({
                    "meta_key": SECONDARY_META_KEY,
                    "old_value": current_secondary or None,
                    "new_value": proposed,
                })
            action = "apply_writes" if writes else "skip_no_change"

        rows.append({
            "post_id_placeholder": _row_id(sku, index),
            "sku": sku,
            "source": source,
            "proposed_ean": proposed,
            "action": action,
            "writes": writes,
        })

    totals = {
        "rows": len(rows),
        "apply_writes": sum(1 for r in rows if r["action"] == "apply_writes"),
        "skip_no_change": sum(1 for r in rows if r["action"] == "skip_no_change"),
        "skip_invalid_ean": sum(1 for r in rows if r["action"] == "skip_invalid_ean"),
        "skip_missing_proposed_ean": sum(1 for r in rows if r["action"] == "skip_missing_proposed_ean"),
        "total_writes": sum(len(r["writes"]) for r in rows),
    }

    return {
        "schema": "ean-backfill-plan/1",
        "mode": "dry_run",
        "meta_key_primary": meta_key,
        "meta_key_secondary": SECONDARY_META_KEY,
        "fixture_sha256": fixture_hash,
        "totals": totals,
        "rows": rows,
    }


def build_rollback_manifest(plan: dict[str, Any]) -> dict[str, Any]:
    """One rollback entry per planned write, restore-value = the write's
    old_value, so undoing every entry returns the catalogue to its pre-apply
    state exactly. `restore_action` is 'delete' when old_value was empty
    (the key did not exist before this plan would have created it)."""
    entries: list[dict[str, Any]] = []
    for row in plan["rows"]:
        for write in row["writes"]:
            old_value = write["old_value"]
            entries.append({
                "post_id_placeholder": row["post_id_placeholder"],
                "sku": row["sku"],
                "meta_key": write["meta_key"],
                "restore_value": old_value,
                "restore_action": "delete" if not old_value else "set",
            })
    return {
        "schema": "ean-backfill-rollback-manifest/1",
        "plan_fixture_sha256": plan["fixture_sha256"],
        "backup_required_before_apply": True,
        "backup_note": (
            "A pre-apply snapshot (ff_meta_apply.php mode=export equivalent for "
            "_global_unique_id/ff_ean) MUST be captured and hashed before any "
            "apply-mode write, so this manifest's restore_value can be cross-"
            "checked against the live pre-state, not just trusted blind."
        ),
        "entry_count": len(entries),
        "entries": entries,
    }


def nonempty(v: Any) -> bool:
    return v not in (None, "", [], {})


def plan_and_rollback(fixture: list[dict[str, Any]], *, meta_key: str = PRIMARY_META_KEY) -> dict[str, Any]:
    plan = build_plan(fixture, meta_key=meta_key)
    rollback = build_rollback_manifest(plan)
    return {"plan": plan, "rollback_manifest": rollback}


def load_fixture(path: pathlib.Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"fixture {path} must be a JSON array of product rows")
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixture", default=str(DEFAULT_FIXTURE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--meta-key", default=PRIMARY_META_KEY)
    ap.add_argument("--mode", choices=("dry_run", "apply"), default="dry_run")
    args = ap.parse_args(argv)

    if args.mode == "apply":
        # Unconditional refusal -- no parameter combination reaches a write.
        raise SystemExit("BLOCKED: apply requires Codex Q3 acceptance and isolated clone")

    fixture_path = pathlib.Path(args.fixture)
    if not fixture_path.is_absolute():
        fixture_path = REPO / fixture_path
    fixture = load_fixture(fixture_path)

    out_doc = plan_and_rollback(fixture, meta_key=args.meta_key)

    out_path = pathlib.Path(args.out)
    if not out_path.is_absolute():
        out_path = REPO / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_doc, indent=2, sort_keys=True), encoding="utf-8")

    totals = out_doc["plan"]["totals"]
    print(
        f"ean_backfill_plan: rows={totals['rows']} writes={totals['total_writes']} "
        f"apply_writes_rows={totals['apply_writes']} skip_no_change={totals['skip_no_change']} "
        f"skip_invalid={totals['skip_invalid_ean']} skip_missing={totals['skip_missing_proposed_ean']} "
        f"-> {out_path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
