"""Draft writer (founder ruling R29): complete drafts only. Nothing in this module sends an email, and it never reads, moves, answers or
deletes anything in a mailbox (R24): the IMAP sink logs in, APPENDs to the Drafts folder, and logs out.

Gates, in order, for every draft:
  1. Primary email rule (one business per email; includes the offer-evidence check)
  2. suppression list (fail closed if unreadable)
  3. company-only filter (R29)
  4. daily cap (per mailbox, config.daily_cap, and the hard ceiling MAX_DRAFTS_PER_DAY across both; counted from the ledger)
     (gate 1 also enforces the mailbox purpose: trade@ = introductions, sales@ = one-to-one mail to proven customers)
  5. duplicate check (one draft per recipient per campaign)
A refused draft is logged with the reason (recipient as a hash) and is not written. Every draft written gets one ledger line
(campaign, recipient hash, batch, UTM, mailbox) so the founder can record sent / replied afterwards.
"""
from __future__ import annotations

import csv
import hashlib
import imaplib
import io
import os
import re
import ssl
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from . import company_filter, config, credential, db, primary_rule, render, store

REQUIRED_COLUMNS = ("email", "subject", "body", "basis", "basis_evidence", "represented_business", "relationship_business", "evidence_system",
                    "evidence_record_id", "context_summary", "offer_evidence", "offer_checked_utc")


class DraftRefused(RuntimeError):
    """A whole-run precondition failed (stale unsubscribe sync, no credential, ...). Nothing was written."""


class SinkRefused(RuntimeError):
    """The sink definitely did not store the draft (the server said NO)."""


@dataclass(frozen=True)
class Batch:
    rows: list
    sha: str
    path: Path


def load_batch(path: Path) -> Batch:
    data = Path(path).read_bytes()  # one read: rows and hash come from the same bytes
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise DraftRefused(f"batch file lacks columns: {', '.join(missing)}")
    return Batch(rows=[dict(r) for r in reader], sha=hashlib.sha256(data).hexdigest(), path=Path(path))


def plan(rows: list[dict], campaign: str, mailbox: str = "trade") -> list[dict]:
    """One decision per row: {'n','row','status': 'ok'|'blocked'|'deferred','stage','reason','email','msg','ref'}.
    Raises SuppressionUnavailable or primary_rule.GateUnavailable (fail closed)."""
    decisions: list[dict] = []
    seen: set[str] = set()
    cap = config.daily_cap(mailbox)
    used_box = store.drafts_last_day(mailbox)
    used_all = store.drafts_last_day()
    planned = 0
    con = store.connect_read()
    try:
        for index, row in enumerate(rows, start=1):
            row = {k: v for k, v in row.items() if k != "intro_ruling"}  # R48 marker is set only by the introduction sender: a batch file cannot claim it
            d = {"n": index, "row": row, "status": "ok", "stage": "", "reason": "", "email": (row.get("email") or "").strip().lower(), "msg": None, "ref": ""}
            decisions.append(d)

            def refuse(stage: str, reason: str, status: str = "blocked") -> None:
                d.update(status=status, stage=stage, reason=reason)

            try:
                address = store.normalise_email(row.get("email", ""))
            except ValueError as exc:
                refuse("address", f"bad address: {exc}")
                continue
            d["email"] = address
            try:
                msg, ref = render.render_row(row, campaign=campaign, mailbox=mailbox)
            except render.RenderError as exc:
                refuse("render", str(exc))
                continue
            problems = primary_rule.check_message(row, msg, campaign, mailbox) + primary_rule.check_purpose(row, mailbox)  # 1. first, before anything else
            if problems:
                refuse("primary_rule", "primary email rule: " + "; ".join(problems))
                continue
            d.update(msg=msg, ref=ref)
            suppressed, why = store.check_suppressed(address, con)  # 2.
            if suppressed:
                refuse("suppression", f"suppressed ({why})")
                continue
            problems = company_filter.check(row)  # 3.
            if problems:
                refuse("company_only", "company-only filter: " + "; ".join(problems))
                continue
            if used_box + planned >= cap or used_all + planned >= config.MAX_DRAFTS_PER_DAY:  # 4.
                refuse("cap", f"daily cap of {cap} drafts for {config.MAILBOXES[mailbox]['address']} reached (hard ceiling {config.MAX_DRAFTS_PER_DAY} across both mailboxes)", "deferred")
                continue
            if address in seen or store.draft_exists(address, campaign, con):  # 5.
                refuse("duplicate", "already drafted for this recipient in this campaign (one draft per recipient per campaign)")
                continue
            seen.add(address)
            planned += 1
    finally:
        con.close()
    return decisions


def mask_email(address: str) -> str:
    """'a***@example.com': what reports, manifests and result packets show instead of the address (no PII in logs; n gives the batch row)."""
    local, sep, domain = (address or "").strip().partition("@")
    return f"{local[:1]}***@{domain}" if sep and local else "***"


def dry_run(rows: list[dict], campaign: str, outdir: Path, mailbox: str = "trade") -> list[dict]:
    """Render every row that passes all gates to a local .eml plus manifest.csv. Writes nothing to any mailbox or ledger."""
    outdir.mkdir(parents=True, exist_ok=True)
    for stale in list(outdir.glob("[0-9][0-9]_*_s*.eml")):  # a re-run replaces, never mixes with, the previous render
        stale.unlink()
    decisions = plan(rows, campaign, mailbox)
    manifest = []
    for d in decisions:
        name = ""
        if d["status"] == "ok":
            name = f"{d['n']:02d}_draft_{d['ref']}.eml"
            (outdir / name).write_bytes(bytes(d["msg"]))
        d["file"] = name
        manifest.append({"n": d["n"], "to": mask_email(d["email"]), "status": d["status"], "stage": d["stage"], "reason": d["reason"], "file": name})
    with open(outdir / "manifest.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["n", "to", "status", "stage", "reason", "file"])
        writer.writeheader()
        writer.writerows(manifest)
    return decisions


class Sink(Protocol):
    def write(self, data: bytes, decision: dict) -> None: ...
    def close(self) -> None: ...


class FolderSink:
    """Draft .eml files in a local folder (always works; the founder opens a file and, with X-Unsent, it opens as an editable draft)."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def write(self, data: bytes, decision: dict) -> None:
        (self.folder / f"{decision['n']:02d}_draft_{decision['ref']}.eml").write_bytes(data)

    def close(self) -> None:
        pass


def is_drafts_folder(name: str) -> bool:
    """True only for a folder whose last path component is an approved Drafts name (Drafts, Draft, Draft Items, Gmail-style [Gmail]/Drafts, INBOX.Drafts...).
    INBOX, Sent, Trash and every other folder are refused, so an APPEND can never land anywhere else."""
    if not name or any(ord(c) < 32 for c in name):
        return False
    last = re.split(r"[/.\\]", name)[-1].strip().lower()
    return last in config.DRAFTS_FOLDER_NAMES


class _NoCapabilityMixin:
    """imaplib's constructor issues a CAPABILITY command right after connecting. The draft writer promises login, APPEND and logout only, so
    that command is switched off (APPEND and LOGIN need no capability list; a standard IMAP4rev1 server is assumed)."""

    def _get_capabilities(self):
        self.capabilities = ("IMAP4REV1",)  # imaplib insists on a protocol version; every server this talks to is IMAP4rev1


class _ImapSSL(_NoCapabilityMixin, imaplib.IMAP4_SSL):
    pass


class ImapDraftsSink:
    """IMAP APPEND to the Drafts folder of one mailbox, and nothing else: login, append, logout. No select, list, search, fetch,
    store, copy, move, expunge or delete is ever issued, so nothing in the mailbox is read or changed. The password comes from Windows
    Credential Manager (stored by the founder), is passed straight to login and is never printed."""

    def __init__(self, mailbox: str, client_factory=None, folder: str | None = None):
        if mailbox not in config.MAILBOXES:
            raise DraftRefused(f"unknown mailbox {mailbox!r}")
        # Everything is validated BEFORE the credential is read or any connection is made.
        folder = (folder or os.environ.get("ENVISION_DRAFTS_FOLDER", config.DRAFTS_FOLDER)).strip().strip('"')
        if not is_drafts_folder(folder):
            raise DraftRefused(f"{folder!r} is not a Drafts folder: drafts are only ever appended to a folder named one of {', '.join(sorted(config.DRAFTS_FOLDER_NAMES))}")
        profile = os.environ.get("ENVISION_IMAP_PROFILE", config.DEFAULT_IMAP_PROFILE)
        if profile not in config.IMAP_PROFILES:  # the host comes only from the vetted profiles: an environment variable cannot send the password elsewhere
            raise DraftRefused(f"unknown IMAP profile {profile!r} (known: {', '.join(config.IMAP_PROFILES)})")
        host, port = config.IMAP_PROFILES[profile]
        address = config.MAILBOXES[mailbox]["address"]
        user, password = credential.read(config.MAILBOXES[mailbox]["credential_target"])
        if user.strip().lower() != address:
            raise DraftRefused(f"the stored credential is for {user!r}, not {address}: refusing to write into another mailbox")
        self.folder = f'"{folder}"' if " " in folder else folder
        factory = client_factory or (lambda: _ImapSSL(host, port, ssl_context=ssl.create_default_context(), timeout=60))
        self.client = factory()
        try:
            self.client.login(user, password)
        except imaplib.IMAP4.error:
            self._quit()
            raise DraftRefused("the mailbox refused the login (IMAP password sign-in may be blocked for this mailbox type)") from None

    def write(self, data: bytes, decision: dict) -> None:
        status, _ = self.client.append(self.folder, "(\\Draft)", imaplib.Time2Internaldate(time.time()), data)
        if status != "OK":
            raise SinkRefused("the server did not accept the draft")

    def _quit(self) -> None:
        try:
            self.client.logout()
        except Exception:
            pass

    def close(self) -> None:
        self._quit()


def write_drafts(batch: Batch, campaign: str, sink: Sink, mailbox: str = "trade", batch_id: str | None = None) -> list[dict]:
    """Write every draft that passes all gates through the sink; refused drafts are logged. Sends nothing."""
    optout_note = ""
    if config.opt_out_mode(campaign) == "mailto":
        # interim email opt-out (controller ruling 2 Dec 2026, until a named date): the store sync is not required, but later batches need a recent STOP/reply check
        if store.campaign_has_drafts(campaign):
            oage = store.optout_check_age_hours()
            if oage is None or oage > config.OPTOUT_CHECK_MAX_AGE_HOURS:
                raise DraftRefused("a later batch needs STOP/bounce/reply mail read into the suppression list in the last 24 hours: export the .eml files and run ingest-mail first")
        optout_note = " | opt_out_mode=mailto (controller ruling 2 Dec, mailto opt-out)"
    else:
        age = store.unsub_sync_age_hours()
        if age is None or age > config.UNSUB_SYNC_MAX_AGE_HOURS:
            raise DraftRefused("the store's unsubscribe list has not been synced in the last 24 hours: run sync-unsubscribes first")
    batch_id = batch_id or f"b{batch.sha[:8]}"
    out = []
    for d in plan(batch.rows, campaign, mailbox):
        result = {"n": d["n"], "to": mask_email(d["email"]), "status": d["status"], "stage": d["stage"], "reason": d["reason"]}
        out.append(result)
        if d["status"] != "ok":
            store.log_refusal(campaign, batch_id, d["email"], d["stage"], d["reason"])
            continue
        msg, ref, row = d["msg"], d["ref"], d["row"]
        con = store.connect_write()
        try:
            db.begin_exclusive(con, db.STORE_LOCK_KEY)  # lock held through reservation
            suppressed, why = store.check_suppressed(d["email"], con)
            reason = None
            if suppressed:
                reason = ("suppression", f"suppressed ({why})")
            elif store.draft_exists(d["email"], campaign, con):
                reason = ("duplicate", "already drafted for this recipient in this campaign")
            elif store.drafts_last_day(mailbox, con) >= config.daily_cap(mailbox) or store.drafts_last_day(None, con) >= config.MAX_DRAFTS_PER_DAY:
                reason = ("cap", f"daily cap of {config.daily_cap(mailbox)} drafts for this mailbox reached")
            if reason:
                con.execute("ROLLBACK")
                result.update(status="blocked" if reason[0] != "cap" else "deferred", stage=reason[0], reason=reason[1])
                store.log_refusal(campaign, batch_id, d["email"], reason[0], reason[1])
                continue
            store.record_draft(con, ref, d["email"], campaign, "drafting", row["basis"], row["basis_evidence"], str(msg["Message-ID"]), store.token_for(d["email"]),
                               str(msg["Subject"]), batch_id, render.utm_for(campaign, ref), mailbox, (row.get("offer_evidence", "") or "")[:200] + optout_note)
            con.execute("COMMIT")
        finally:
            con.close()
        suppressed, why = store.check_suppressed(d["email"])  # last look, after the reservation committed
        if suppressed:
            store.set_status(ref, "cancelled", f"suppressed ({why}) just before writing")
            result.update(status="blocked", stage="suppression", reason=f"suppressed ({why}) just before writing")
            store.log_refusal(campaign, batch_id, d["email"], "suppression", result["reason"])
            continue
        try:
            sink.write(bytes(msg), d)
        except SinkRefused as exc:
            store.set_status(ref, "failed", str(exc))
            result.update(status="failed", reason=str(exc))
            continue
        except Exception as exc:
            # The state of this draft is unknown: leave it 'drafting' (counts as drafted for duplicates and the cap) and stop.
            result.update(status="unknown", reason=f"{type(exc).__name__}: left as 'drafting' for a manual check of the Drafts folder")
            break
        store.set_status(ref, "drafted")
        result.update(status="drafted", send_ref=ref)
    return out
