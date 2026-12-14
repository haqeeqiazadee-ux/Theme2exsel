"""Adapter: the marketing session's warm-pipeline drafts -> a sender batch (adds recipient address and lawful basis).

Inputs (all on this PC): a drafts CSV (followup_drafts_*.csv or the consolidated followup_SENDREADY_*.csv) and
warm_pipeline_*.csv, which holds the contact address per company and contact. A draft with no unambiguous address is
left out and listed, never guessed.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from . import config


def _read(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _contact_index(pipeline: list[dict]) -> dict:
    index: dict[tuple[str, str], dict] = {}
    for row in pipeline:
        email = (row.get("email") or "").strip().lower()
        if not email:
            continue
        key = ((row.get("company") or "").strip().lower(), (row.get("contact_name") or "").strip().lower())
        entry = index.setdefault(key, {"emails": set(), "kinds": set(), "evidence": [], "records": []})
        entry["emails"].add(email)
        entry["kinds"].add(row.get("kind", ""))
        entry["evidence"].append(f"{row.get('kind', '')}: {row.get('stage', '')} ({row.get('line_or_order_id', '')[:12]})")
        entry["records"].append((row.get("kind", "").strip(), (row.get("line_or_order_id") or "").strip()))
    return index


def _row_for(draft: dict, company: str, contact: str, index: dict, own_systems: frozenset = frozenset()) -> tuple[dict | None, str]:
    entry = index.get((company.strip().lower(), contact.strip().lower()))
    if not entry:
        return None, f"no address on file for {company} / {contact}"
    if len(entry["emails"]) != 1:
        return None, f"{company} / {contact} has more than one address on file"
    first = contact.strip().split(" ")[0]
    # R29: an offer in a draft needs recorded evidence and a check date. The consolidated file's 'refreshed' column carries it when it
    # starts with an ISO date ("2026-12-02 live store: ..."); otherwise no evidence is claimed and any offer wording is refused by the gate.
    refreshed = (draft.get("refreshed") or "").strip()
    dated = re.match(r"^(\d{4}-\d{2}-\d{2})\b", refreshed)
    offer_evidence, offer_checked = (refreshed[:300], dated.group(1) + "T00:00:00+00:00") if dated else ("", "")
    # Primary email rule: a past dealing may be cited only from a record in a system that IS Envision Connect's own. The caller names
    # those systems (own_systems); with none named, no relationship is claimed and the gate refuses past-dealing wording.
    own = [r for r in entry["records"] if r[0].lower() in own_systems and r[1]]
    system, record = (own[0][0], own[0][1]) if own else ("", "")
    summary = (f"{len(entry['records'])} pipeline record(s) for {company.strip()} ({', '.join(sorted(entry['kinds']))}); "
               f"draft written from those records; cited record: {system or 'none'} {record}").strip()
    return {
        "email": next(iter(entry["emails"])),
        "first_name": first,
        "company": company.strip(),
        "subject": draft["subject"],
        "body": draft["body"],
        "basis": config.BASIS_EXISTING_CUSTOMER,
        "basis_evidence": "; ".join(entry["evidence"])[:300],
        "source_ref": draft.get("row_no") or draft.get("send_no") or "",
        "represented_business": "envision-connect",
        "relationship_business": "envision-connect" if own else "none",
        "evidence_system": system,
        "evidence_record_id": record,
        "context_summary": summary[:400],
        "offer_evidence": offer_evidence,
        "offer_checked_utc": offer_checked,
    }, ""


def from_drafts(drafts_csv: Path, pipeline_csv: Path, own_systems: frozenset = frozenset()) -> tuple[list[dict], list[str]]:
    """One batch row per draft row (rows with no address are listed in the second result)."""
    index = _contact_index(_read(pipeline_csv))
    rows, skipped = [], []
    for draft in _read(drafts_csv):
        row, why = _row_for(draft, draft["company"], draft["contact_name"], index, own_systems)
        (rows.append(row) if row else skipped.append(f"row {draft.get('row_no')}: {why}"))
    return rows, skipped


def from_consolidated(consolidated_csv: Path, drafts_csv: Path, pipeline_csv: Path, own_systems: frozenset = frozenset()) -> tuple[list[dict], list[str]]:
    """The consolidated send-ready file: the recipient is taken from the first draft row each email covers."""
    index = _contact_index(_read(pipeline_csv))
    by_no = {d["row_no"]: d for d in _read(drafts_csv)}
    rows, skipped = [], []
    for item in _read(consolidated_csv):
        covered = [x.strip() for x in item["covers_rows"].split(",") if x.strip()]
        first = by_no.get(covered[0]) if covered else None
        if not first:
            skipped.append(f"send {item.get('send_no')}: covered draft row not found")
            continue
        if (item.get("status") or "").strip().upper().startswith("HOLD"):  # the marketing session's own hold (e.g. possibly handled by a colleague, R24)
            skipped.append(f"send {item.get('send_no')}: on HOLD in the send-ready file ({(item.get('hold_reason') or item.get('status') or '')[:80]})")
            continue
        contacts = {(by_no[c]["company"], by_no[c]["contact_name"]) for c in covered if c in by_no}
        if len(contacts) != 1:
            skipped.append(f"send {item.get('send_no')}: covered rows belong to more than one contact")
            continue
        row, why = _row_for(item, first["company"], first["contact_name"], index, own_systems)
        (rows.append(row) if row else skipped.append(f"send {item.get('send_no')}: {why}"))
    return rows, skipped


def write_batch(rows: list[dict], path: Path) -> None:
    fields = ["email", "first_name", "company", "subject", "body", "basis", "basis_evidence", "source_ref",
              "represented_business", "relationship_business", "evidence_system", "evidence_record_id", "context_summary", "offer_evidence", "offer_checked_utc"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
