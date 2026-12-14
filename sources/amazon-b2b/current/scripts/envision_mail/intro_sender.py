"""Capped sender for approved introduction emails (founder ruling R48, 3 Dec 2026). Nothing is sent unless EVERY gate below holds:

  * the founder approved that template's exact text (intro_templates.approve) AND the controller relayed his "start" (intro_templates.start);
  * it is Monday to Friday, 09:00 to 17:00 UK time; the day's batch has not been halted (2 hard bounces or any complaint among the last 24 hours' sends);
  * hard cap: 20 sends in any 24 hours across the sales@ mailbox (config.MAX_DRAFTS_PER_DAY); one email per company, ever;
  * each lead passes the eligibility gate (intro_gate), the lot link comes from the steady, page-gated lot list, and the rendered message passes the
    primary email rule, the suppression list, the company-only filter, the cap and the duplicate check, once more inside the write lock;
  * every send is logged (time, company number, address, template, lot link) in the local intro ledger. Nothing is uploaded anywhere.
The transport is injected: SmtpTransport (a mailbox password the FOUNDER stores in Windows Credential Manager; no session types or sees it) or, in
tests, a fake. No webmail is ever driven. Other people's mail in the mailbox is never opened: the sender only submits outgoing messages.
"""
from __future__ import annotations

import datetime as dt
import json
import smtplib
import ssl
from contextlib import closing
from email.utils import getaddresses
from pathlib import Path
from urllib.parse import urlsplit

from . import config, credential, db, intake, intro_gate, intro_register, intro_templates, primary_rule, render, state, store

MAILBOX = "main"  # sales@envision-connect.com (R48)
SEND_CREDENTIAL_TARGET = "Exsel:EnvisionMail:SalesSend"
SMTP_PROFILES = {"godaddy": ("smtpout.secureserver.net", 465, "ssl"), "titan": ("smtp.titan.email", 465, "ssl"), "m365": ("smtp.office365.com", 587, "starttls")}
HOURS = (9, 17)
HARD_BOUNCE_HALT = 2
COMPLAINT_HALT = 1


class SendRefused(RuntimeError):
    """A batch-level gate failed: nothing was sent."""


class NotSubmitted(RuntimeError):
    """The server provably never accepted the message (credential, TLS, login or sender refused before DATA): the recipient's claim is released and the run stops."""


class SmtpTransport:
    """Submits finished messages over ONE authenticated SMTP session as sales@. open() reads the password from Credential Manager, opens TLS and logs in
    BEFORE any company is reserved; the password goes straight to login."""

    def __init__(self, profile: str = "titan", timeout: int = 60):
        if profile not in SMTP_PROFILES:
            raise ValueError(f"unknown SMTP profile {profile!r}")
        self.profile, self.timeout = profile, timeout
        self.client = None

    def open(self) -> None:
        try:
            user, password = credential.read(SEND_CREDENTIAL_TARGET)
            host, port, mode = SMTP_PROFILES[self.profile]
            ctx = ssl.create_default_context()
            client = smtplib.SMTP_SSL(host, port, timeout=self.timeout, context=ctx) if mode == "ssl" else smtplib.SMTP(host, port, timeout=self.timeout)
            try:
                if mode == "starttls":
                    client.starttls(context=ctx)
                client.login(user or config.MAILBOXES[MAILBOX]["address"], password)
            except Exception:
                try:
                    client.close()
                except Exception:
                    pass
                raise
        except Exception as exc:
            raise NotSubmitted(f"SMTP session not opened ({type(exc).__name__}); nothing was claimed or sent") from None
        self.client = client

    def send(self, data: bytes, recipient: str) -> None:
        if self.client is None:
            raise NotSubmitted("SMTP session is not open")
        try:
            self.client.sendmail(config.MAILBOXES[MAILBOX]["address"], [recipient], data)
        except smtplib.SMTPSenderRefused:
            raise NotSubmitted("sender refused before the message was accepted") from None

    def close(self) -> None:
        client, self.client = self.client, None
        if client is not None:
            try:
                client.quit()
            except Exception:
                pass


def uk_now(now: dt.datetime | None = None) -> dt.datetime:
    from zoneinfo import ZoneInfo
    base = now or dt.datetime.now(dt.timezone.utc)
    return base.astimezone(ZoneInfo("Europe/London"))


def in_business_hours(now: dt.datetime | None = None) -> bool:
    try:
        local = uk_now(now)
    except Exception:
        return False  # no timezone data: closed
    return local.weekday() < 5 and HOURS[0] <= local.hour < HOURS[1]


def lots_path() -> Path:
    return config.mail_home() / "intro_lots.json"


def load_lots(today: dt.datetime | None = None) -> dict[str, list[str]]:
    """{trade: [lot page url]} from the steady, page-gated lot list the marketing session produces. Entries not passing every check are ignored."""
    try:
        data = state.get("intro_lots")
        if data is None:
            raise OSError("missing lots")
    except (OSError, ValueError):
        raise SendRefused(f"lot list not readable at {lots_path()}: only lots on the steady list that passed the page gate may be linked") from None
    now = today or dt.datetime.now(dt.timezone.utc)
    out: dict[str, list[str]] = {}
    for item in data.get("lots", []):
        url = (item.get("url") or "").strip()
        parts = urlsplit(url)
        try:
            age = (now - dt.datetime.fromisoformat((item.get("checked_utc") or "").replace("Z", "+00:00"))).total_seconds() / 86400
        except ValueError:
            continue
        if (item.get("trade") in intro_templates.TEMPLATES and item.get("steady") is True and item.get("page_gate") is True and parts.scheme == "https"
                and (parts.hostname or "").lower() in config.SITE_HOSTS and not parts.query and 0 <= age <= config.OFFER_MAX_AGE_DAYS):
            out.setdefault(item["trade"], []).append(url)
    return out


def row_for(lead: dict, lot_url: str) -> dict:
    t = intro_templates.TEMPLATES[lead["trade"]]
    body = t["body"].replace("{lot_url}", lot_url).replace("{source}", intro_gate.source_phrase(lead))
    reg = lead.get("company_number", "")
    return {
        "email": lead["email"], "company": lead["company"], "first_name": "", "subject": t["subject"], "body": body, "utm_medium": intro_templates.UTM_MEDIUM,
        "basis": config.BASIS_CORPORATE, "basis_evidence": f"company register {intro_register.normalise_number(reg)}; source seen {lead.get('source_seen', '')} {lead['source_kind']}: {lead['source_url']}"[:300],
        "represented_business": "envision-connect", "relationship_business": primary_rule.NO_RELATIONSHIP, "evidence_system": "", "evidence_record_id": "",
        "context_summary": f"Introduction to {lead['company']} (company {intro_register.normalise_number(reg)}), a UK trade business in the {lead['trade']} trade; no earlier dealing.",
        "offer_evidence": "", "offer_checked_utc": "", "intro_ruling": "R48",
    }


def halt_reason(mail_con, intro_con, now: dt.datetime | None = None) -> str:
    """'' when sending may go on; else why it stopped. Hard bounces or a complaint among the last 24 hours' introductions halt the batch."""
    day = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%d")
    row = intro_con.execute("SELECT reason FROM intro_halt WHERE day=?", (day,)).fetchone()
    if row:
        return row[0]
    since = ((now or dt.datetime.now(dt.timezone.utc)) - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    sent = {r[0] for r in intro_con.execute("SELECT address FROM intro_log WHERE ts_utc>=? AND status IN ('sending','sent','failed')", (since,))}
    bounces = complaints = 0
    for entry, reason in mail_con.execute("SELECT entry, reason FROM suppression WHERE added_utc>=? AND reason IN ('bounce_hard','complaint')", (since,)):
        if entry in sent:
            bounces += reason == "bounce_hard"
            complaints += reason == "complaint"
    why = ""
    if complaints >= COMPLAINT_HALT:
        why = f"{complaints} complaint(s) among the last 24 hours' introductions"
    elif bounces >= HARD_BOUNCE_HALT:
        why = f"{bounces} hard bounces among the last 24 hours' introductions"
    if why:
        intro_con.execute("INSERT INTO intro_halt(day, reason, ts_utc) VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET reason=excluded.reason, ts_utc=excluded.ts_utc", (day, why, store.now_utc()))
        intro_con.commit()
    return why


def decide(leads: list[dict], lots: dict[str, list[str]], now: dt.datetime | None = None) -> list[dict]:
    """Gate every lead and render its message; no side effects. [{'n','lead','status','stage','reason','msg','ref','row'}]. Fail closed."""
    out, seen_company, seen_addr = [], set(), set()
    with closing(store.connect_read()) as mail_con:
        for n, lead in enumerate(leads, start=1):
            d = {"n": n, "lead": lead, "status": "ok", "stage": "", "reason": "", "msg": None, "ref": "", "row": None}
            out.append(d)
            problems = intro_gate.check_lead(lead, mail_con, uk_now(now).date())
            number = intro_register.normalise_number(lead.get("company_number", ""))
            address = (lead.get("email") or "").strip().lower()
            if number and number in seen_company:
                problems.append("another lead in this batch is the same company")
            if address in seen_addr:
                problems.append("duplicate address in this batch")
            if problems:
                d.update(status="blocked", stage="eligibility", reason="; ".join(problems))
                continue
            seen_company.add(number), seen_addr.add(address)
            candidates = lots.get(lead["trade"]) or []
            if not candidates:
                d.update(status="blocked", stage="lot", reason=f"no steady, page-gated lot page for trade {lead['trade']}")
                continue
            lot = candidates[int(number[-3:], 36) % len(candidates)] if number[-3:].isalnum() else candidates[0]
            row = row_for(lead, lot)
            try:
                msg, ref = render.render_row(row, campaign=lead["trade"], mailbox=MAILBOX)
            except render.RenderError as exc:
                d.update(status="blocked", stage="render", reason=str(exc))
                continue
            bad = primary_rule.check_message(row, msg, lead["trade"], MAILBOX) + primary_rule.check_purpose(row, MAILBOX)
            if bad:
                d.update(status="blocked", stage="primary_rule", reason="primary email rule: " + "; ".join(bad))
                continue
            d.update(msg=msg, ref=ref, row=row)
    return out


def _lot_link(msg) -> str:
    return next((u for u in str(msg.get_content()).split() if u.startswith("https://envision-connect.com/") and "utm_source" in u), "")


def _sent_last_day(mail_con) -> int:
    return store.drafts_last_day(MAILBOX, mail_con)


def _require_fresh_sync(seq_before: int) -> None:
    """A sync must have completed in THIS run (the completed-sync counter rose since the run began) and still be recent."""
    age = store.unsub_sync_age_hours()
    if store.unsub_sync_seq() <= seq_before or age is None or age > config.SEND_SYNC_MAX_AGE_HOURS:
        raise SendRefused("the website unsubscribe list was not synced in this run (or the sync is older than 15 minutes): nothing is sent")


def send_batch(leads: list[dict], transport, *, now: dt.datetime | None = None, dry_run: bool = True, sync=None) -> dict:
    """Decide, then (unless dry_run) send what passes. Returns counts and per-lead outcomes, addresses masked. Raises SendRefused for a batch-level gate.
    A live run first opens the authenticated SMTP session (credential, TLS, login), then syncs the website's unsubscribe list in the same run; any failure sends nothing and claims nothing."""
    lots = load_lots(now)
    decisions = decide(leads, lots, now)
    result = {"mode": "dry-run" if dry_run else "send", "sent": 0, "outcomes": []}
    if not dry_run:
        trades = {d["lead"]["trade"] for d in decisions if d["status"] == "ok"}
        if not intro_templates.is_started():
            raise SendRefused("not started: the controller has not relayed the founder's 'start'")
        unapproved = sorted(t for t in trades if not intro_templates.is_approved(t))
        if unapproved:
            raise SendRefused("template not approved by the founder (or edited since): " + ", ".join(unapproved))
        if not in_business_hours(now):
            raise SendRefused("outside UK business hours (Monday to Friday, 09:00 to 17:00)")
        intro_gate.init_intro_db()
        seq_before = store.unsub_sync_seq()  # read before the session opens so a failure here leaks nothing
        opener = getattr(transport, "open", None)
        try:
            if opener:
                opener()
        except NotSubmitted as exc:
            raise SendRefused(str(exc)) from None
        try:
            try:
                (sync or intake.sync_unsubscribes)()
            except Exception as exc:
                raise SendRefused(f"unsubscribe sync failed ({type(exc).__name__}): nothing is sent") from None
            _require_fresh_sync(seq_before)
            return _send_decisions(decisions, transport, now, result, seq_before)
        finally:
            closer = getattr(transport, "close", None)
            if closer:
                closer()
    for d in decisions:
        o = {"n": d["n"], "to": _mask(d["lead"].get("email", "")), "status": d["status"], "stage": d["stage"], "reason": d["reason"]}
        result["outcomes"].append(o)
        if d["status"] != "ok":
            continue
        if dry_run:
            o["status"] = "would_send"
            continue
        stop = _send_one(d, transport, now, o)
        result["sent"] += o["status"] == "sent"
        if stop:
            break
    return result


def _send_decisions(decisions: list[dict], transport, now, result: dict, seq_before: int) -> dict:
    for d in decisions:
        o = {"n": d["n"], "to": _mask(d["lead"].get("email", "")), "status": d["status"], "stage": d["stage"], "reason": d["reason"]}
        result["outcomes"].append(o)
        if d["status"] != "ok":
            continue
        try:
            _require_fresh_sync(seq_before)  # re-proved before every send; the per-recipient check below runs against the mirror this sync filled
        except SendRefused as exc:
            o.update(status="halted", stage="sync", reason=str(exc))
            break
        stop = _send_one(d, transport, now, o)
        result["sent"] += o["status"] == "sent"
        if stop:
            break
    return result


def _mask(address: str) -> str:
    local, _, domain = (address or "").partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


def _send_one(d: dict, transport, now, o: dict) -> bool:
    """Reserve under the write lock, send, record. Returns True when the batch must stop."""
    with closing(intro_gate._intro_connect()) as intro:
        return _send_one_open(d, transport, now, o, intro)


def _send_one_open(d: dict, transport, now, o: dict, intro) -> bool:
    lead, row, msg, ref = d["lead"], d["row"], d["msg"], d["ref"]
    address = store.normalise_email(lead["email"])
    number = intro_register.normalise_number(lead["company_number"])
    mail = store.connect_write()
    reserved = False
    try:
        db.begin_exclusive(mail, db.STORE_LOCK_KEY)  # lock held through reservation
        why = halt_reason(mail, intro, now)
        if why:
            mail.execute("ROLLBACK")
            o.update(status="halted", stage="halt", reason=why)
            return True
        reason = None
        suppressed, sw = store.check_suppressed(address, mail)
        if suppressed:
            reason = ("suppression", f"suppressed ({sw})")
        elif intro_gate.address_contacted(address, mail):
            reason = ("duplicate", "this address has been contacted before")
        elif _sent_last_day(mail) >= config.daily_cap(MAILBOX) or store.drafts_last_day(None, mail) >= config.MAX_DRAFTS_PER_DAY:
            reason = ("cap", f"daily cap of {config.daily_cap(MAILBOX)} reached")
        elif not intro_gate.reserve_company(number, address, ref, lead["trade"], intro):
            reason = ("duplicate", "this company has been contacted before")
        else:
            reserved = True
            intro.execute("INSERT INTO intro_log(ts_utc, send_ref, company_number, address, trade, template_sha, lot_url, source, status) VALUES(?,?,?,?,?,?,?,?,?)",
                          (store.now_utc(), ref, number, address, lead["trade"], intro_templates.template_sha(lead["trade"]), _lot_link(msg),
                           f"seen {lead.get('source_seen', '')} {lead['source_kind']}: {lead['source_url']}"[:300], "sending"))  # logged BEFORE the message leaves, so a crash cannot leave a send unlogged
            intro.commit()
        if reason:
            mail.execute("ROLLBACK")
            o.update(status="deferred" if reason[0] == "cap" else "blocked", stage=reason[0], reason=reason[1])
            return reason[0] == "cap"
        store.record_draft(mail, ref, address, lead["trade"], "drafting", row["basis"], row["basis_evidence"], str(msg["Message-ID"]), store.token_for(address),
                           str(msg["Subject"]), "intro", render.utm_for(lead["trade"], ref, intro_templates.UTM_MEDIUM), MAILBOX, "")
        mail.execute("COMMIT")
    except Exception:
        try:
            mail.execute("ROLLBACK")
        except Exception:
            pass
        if reserved:
            intro.execute("DELETE FROM intro_company WHERE company_number=?", (number,))
            intro.execute("DELETE FROM intro_log WHERE send_ref=? AND status='sending'", (ref,))
            intro.commit()
        raise
    finally:
        mail.close()
    try:
        if getaddresses([str(msg["To"])])[0][1].lower() != address:
            raise NotSubmitted("recipient mismatch before submission")
        transport.send(bytes(msg), address)
    except NotSubmitted as exc:
        store.delete_draft(ref)  # the server never accepted it: release the claim so a corrected rerun can still reach this company
        intro.execute("DELETE FROM intro_company WHERE company_number=?", (number,))
        intro.execute("DELETE FROM intro_log WHERE send_ref=? AND status='sending'", (ref,))
        intro.commit()
        o.update(status="not_sent", stage="transport", reason=f"{exc}; company left unclaimed and retryable")
        return True
    except smtplib.SMTPRecipientsRefused:
        # refused before DATA: nothing was accepted. The ADDRESS stays on record as failed and suppressed (never retried, still counts toward the bounce halt);
        # the COMPANY claim is released so a different, separately gated contact at that company can still be reached. The run goes on.
        try:
            store.set_status(ref, "failed", "recipient refused by the server")
            intro.execute("UPDATE intro_log SET status='failed' WHERE send_ref=?", (ref,))
            intro.commit()
            store.add_suppression(address, "bounce_hard", "intro-sender", "recipient refused at submission")  # the bounce is visible to every sender BEFORE the claim is released
            intro.execute("DELETE FROM intro_company WHERE company_number=?", (number,))
            intro.commit()
        except Exception as exc:  # fail closed: anything that could not be recorded leaves the company claimed and stops the run
            o.update(status="unknown", reason=f"recipient refused but not fully recorded ({type(exc).__name__}); company left claimed; check before anything else is sent")
            return True
        o.update(status="failed", reason="recipient refused by the server (address added to the do-not-contact list; company left unclaimed)")
        return False
    except Exception as exc:
        o.update(status="unknown", reason=f"{type(exc).__name__}: left as 'drafting'; check the sent items before anything else is sent")
        return True  # the log row stays 'sending': it may have gone, so it counts toward the halt window and the company stays claimed
    store.set_status(ref, "sent")
    intro.execute("UPDATE intro_log SET status='sent' WHERE send_ref=?", (ref,))
    intro.commit()
    o.update(status="sent", send_ref=ref)
    return False
