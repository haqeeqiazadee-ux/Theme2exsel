"""The one live publish run a hold-flow step acts on (Codex hold r1 P2): the batch's newest run that was started live.

publish_envision_batch.py writes publish/<run>/mode.json at the start of every run, so a live run that died before its
receipts were written is still the newest live run - and its missing or empty receipts stop the step instead of falling
back to an older run's pages. Runs from before mode.json count as live when their receipts say dry_run false.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _is_live(run: Path) -> bool:
    mode = run / "mode.json"
    if mode.exists():
        return json.loads(mode.read_text(encoding="utf-8")).get("dry_run") is False
    rec = run / "receipts.jsonl"
    return rec.exists() and '"dry_run": false' in rec.read_text(encoding="utf-8")


def latest_live_receipts(batch: Path) -> tuple[str, list[dict[str, Any]]]:
    """(run name, receipts) of the newest live run. SystemExit when there is none or its receipts are missing/empty."""
    runs = [r for r in sorted(batch.glob("publish/envision_*")) if r.is_dir() and _is_live(r)]
    if not runs:
        raise SystemExit("ABORT: no live publish run in this batch")
    rec = runs[-1] / "receipts.jsonl"
    rows = [json.loads(line) for line in rec.read_text(encoding="utf-8").splitlines() if line.strip()] if rec.exists() else []
    if not rows:
        raise SystemExit(f"ABORT: newest live run {runs[-1].name} has no receipts; nothing done")
    return runs[-1].name, rows


def created(batch: Path) -> tuple[str, list[dict[str, Any]]]:
    """(run name, [{post_id, product_key, ean}]) for the pages the newest live run created."""
    run, rows = latest_live_receipts(batch)
    return run, [{"post_id": int(r["post_id"]), "product_key": r.get("product_key"), "ean": r.get("ean")}
                 for r in rows if r.get("ok") and r.get("action") == "create" and r.get("post_id")]


def acted_on(batch: Path) -> tuple[str, list[dict[str, Any]]]:
    """(run name, [{post_id, product_key, ean}]) for every page the newest live run created OR updated, receipt ok.

    A resume run never creates: the pages a hold run created are only UPDATED by it, so created() is empty and a release
    that used it published nothing (R43, 3 Dec 2026). Only the resume path asks for this; a first run still releases
    creates only, because an update there can be a legacy page that is private on purpose.
    """
    run, rows = latest_live_receipts(batch)
    return run, [{"post_id": int(r["post_id"]), "product_key": r.get("product_key"), "ean": r.get("ean")}
                 for r in rows if r.get("ok") and r.get("action") in ("create", "update") and r.get("post_id")]
