"""Bring outside signals into the suppression list: bounces, complaints, 'STOP' replies, store unsubscribes, plain lists.

Everything here only ADDS suppression entries. A message that cannot be understood is reported, never guessed at.
"""
from __future__ import annotations

import csv
import hashlib
import html
import json
import re
import secrets
import urllib.request
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from pathlib import Path
from typing import Callable

from . import config, credential, store

_STATUS_RE = re.compile(r"^\s*Status:\s*([245])\.(\d{1,3})\.(\d{1,3})", re.I | re.M)
_FINAL_RE = re.compile(r"^\s*(?:Final|Original)-Recipient:\s*(?:rfc822;)?\s*<?([^\s<>;]+@[^\s<>;]+)>?", re.I | re.M)
_STOP_RE = re.compile(r"^\W*(stop|unsubscribe|remove me|remove us|opt[- ]?out|do not (?:email|contact|send)|please stop)\b", re.I)
# An opt-out request anywhere in the first lines of a reply (not only as the opening word): "please remove me", "take us off your list", "stop emailing us".
_STOP_LINE_RE = re.compile(r"^\W*(stop|unsubscribe|remove me|remove us|opt[- ]?out|please stop)\W*$", re.I)  # a line that is only the request
_STOP_ANY_RE = re.compile(
    r"\b(unsubscribe|opt[- ]?out|remove (?:me|us)\b|take (?:me|us) off|(?:do not|don't|dont) (?:email|e-mail|contact|send|mail|call|message)"
    r"|stop (?:all )?(?:emailing|e-mailing|sending|contacting|mailing|messaging|these|the emails|emails|email|correspondence|communication)"
    r"|no more (?:emails|e-mails|mail)|(?:do not|don't|no longer) (?:wish|want) to (?:receive|hear)|delete my (?:details|data|information|address)|off (?:your|the|our) (?:mailing |email |e-mail |contact )?list|from (?:your|the|our) (?:mailing |email |e-mail |contact )?list)", re.I)
_QUOTE_CUT_RE = re.compile(r"^\s*(?:on .{5,200} wrote:|from:\s|-{3,}\s*original message|_{5,}|-- ?$|sent from my)", re.I)
_OUR_FOOTER_RE = re.compile(r"to stop these emails reply stop|if you would rather not hear from us, reply stop", re.I)
_PREFIX_RE = re.compile(r"^(?:\s*(?:re|fw|fwd|aw|sv|antw)\s*:)+", re.I)


def _is_dsn(msg) -> bool:
    return msg.get_content_type() == "multipart/report" and "delivery-status" in (msg.get_param("report-type") or "").lower()


def _is_complaint(msg) -> bool:
    return msg.get_content_type() == "multipart/report" and "feedback-report" in (msg.get_param("report-type") or "").lower()


def _text_parts(msg) -> str:
    chunks = []
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        if part.get_content_type() in ("text/plain", "text/rfc822-headers", "message/feedback-report"):
            try:
                payload = part.get_payload(decode=True)
                chunks.append((payload or b"").decode(part.get_content_charset() or "utf-8", errors="replace"))
            except Exception:
                continue
        elif part.get_content_type() == "message/delivery-status":
            chunks.append(str(part))
    return "\n".join(chunks)


def _classify_one(email: str, code: str) -> dict | None:
    klass, subj = code.split(".")[0], code.split(".")[1]
    if klass == "2":
        return None
    if klass == "4":
        return {"kind": "soft", "email": email, "status": code}
    if subj == "7" or code == "5.2.2":
        return {"kind": "review", "email": email, "status": code}  # policy/spam block or full mailbox: staff look, no auto-suppress
    return {"kind": "hard", "email": email, "status": code}


def _dsn_blocks(msg) -> list[tuple[str, str]]:
    """(recipient, status) for EVERY per-recipient block of every delivery-status part (a DSN can name several people)."""
    pairs: list[tuple[str, str]] = []
    for part in msg.walk():
        if part.get_content_type() != "message/delivery-status":
            continue
        payload = part.get_payload()
        blocks = payload if isinstance(payload, list) else []
        for block in blocks:
            who = _FINAL_RE.search(f"Final-Recipient: {block.get('Final-Recipient', '')}\nOriginal-Recipient: {block.get('Original-Recipient', '')}")
            status = _STATUS_RE.search(f"Status: {block.get('Status', '')}")
            if who and status:
                pairs.append((who.group(1).lower().strip(".,;"), f"{status.group(1)}.{status.group(2)}.{status.group(3)}"))
    return pairs


def classify_bounces(msg) -> list[dict]:
    """Every bounce or complaint in a message, one entry per recipient: {'kind': 'hard'|'soft'|'review'|'complaint', 'email', 'status'}.
    An empty list means the message is not a bounce."""
    if _is_complaint(msg):
        found = _FINAL_RE.search(_text_parts(msg) + "\n" + str(msg))
        return [{"kind": "complaint", "email": found.group(1).lower(), "status": "arf"}] if found else []
    subject = str(msg.get("Subject", "")).lower()
    looks = _is_dsn(msg) or any(k in subject for k in ("undeliverable", "undelivered mail", "delivery status notification", "returned mail", "mail delivery failed"))
    if not looks:
        return []
    pairs = _dsn_blocks(msg)
    if not pairs:  # a bounce without a structured status part: read the text once
        text = _text_parts(msg)
        status, who = _STATUS_RE.search(text), _FINAL_RE.search(text)
        if status and who:
            pairs = [(who.group(1).lower().strip(".,;"), f"{status.group(1)}.{status.group(2)}.{status.group(3)}")]
    return [c for c in (_classify_one(email, code) for email, code in pairs) if c]


def _plain_apostrophes(text: str) -> str:
    return text.replace(chr(0x2019), chr(39)).replace(chr(0x2018), chr(39))


def _reply_text(msg) -> str:
    """Plain text of a reply; an HTML-only reply is reduced to its text so a STOP in it is not lost."""
    body = msg.get_body(preferencelist=("plain", "html"))
    if body is None:
        return ""
    text = body.get_content()
    if body.get_content_type() == "text/html":
        text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
        text = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h[1-6])>", chr(10), text)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return _plain_apostrophes(text)


_BOUNCE_SENDER_RE = re.compile(r"^(mailer-daemon|postmaster)@", re.I)
_STOP_SUBJECT_RE = re.compile(r"^\s*(?:(?:re|fw|fwd)\s*:\s*)*stop\s+([0-9a-f]{8})\s*$", re.I)
_MSGID_LINE_RE = re.compile(r"^Message-ID:\s*<([^>\r\n]+)>", re.I | re.M)
_REF_LINE_RE = re.compile(r"^X-Envision-Send-Ref:\s*(\S+)", re.I | re.M)


def _msgid(value) -> str:
    return str(value or "").strip().strip("<>").lower()


def _addresses(value) -> list[str]:
    return [a.lower() for _, a in getaddresses([str(value or "")]) if a]


def _embedded_original(msg) -> tuple[set, set]:
    """Message-IDs and X-Envision-Send-Ref values of the ORIGINAL message quoted inside a bounce or complaint."""
    ids: set = set()
    refs: set = set()
    for part in msg.walk():
        kind = part.get_content_type()
        if kind == "message/rfc822":
            inner = part.get_payload()
            for item in inner if isinstance(inner, list) else [inner]:
                if hasattr(item, "get"):
                    ids.add(_msgid(item.get("Message-ID")))
                    refs.add(str(item.get("X-Envision-Send-Ref") or "").strip())
        elif kind in ("text/rfc822-headers", "text/plain"):
            try:
                text = (part.get_payload(decode=True) or b"").decode(part.get_content_charset() or "utf-8", errors="replace")
            except Exception:
                continue
            ids.update(m.group(1).lower() for m in _MSGID_LINE_RE.finditer(text))
            refs.update(m.group(1) for m in _REF_LINE_RE.finditer(text))
    ids.discard("")
    refs.discard("")
    return ids, refs


def _match_send(ids: set, refs: set, known: dict):
    """(email_hash, token) of OUR send that a message refers to, or None."""
    for item in ids:
        if item in known["by_msgid"]:
            return known["by_msgid"][item]
    for item in refs:
        if item in known["by_ref"]:
            return known["by_ref"][item]
    return None


def _asks_to_stop(msg) -> bool:
    """True when a reply clearly asks to stop (opening words, a line of its own, or listed opt-out wording; subject too)."""
    fresh = []
    for ln in _reply_text(msg).splitlines():
        if _QUOTE_CUT_RE.match(ln):
            break  # everything below is the quoted original (which contains our own "reply STOP" footer)
        if ln.strip() and not ln.lstrip().startswith(">") and not _OUR_FOOTER_RE.search(ln):
            fresh.append(ln)
    fresh = fresh[:8]
    first = fresh[0] if fresh else ""
    in_body = bool(_STOP_RE.match(first.strip())) or any(_STOP_LINE_RE.match(ln.strip()) or _STOP_ANY_RE.search(ln) for ln in fresh)
    subject = _plain_apostrophes(_PREFIX_RE.sub("", str(msg.get("Subject", "")))).strip()
    return in_body or bool(_STOP_RE.match(subject) or _STOP_LINE_RE.match(subject) or _STOP_ANY_RE.search(subject))


def _reply_owner(head, senders: list, reply_ids: list, known: dict):
    """(email_hash of the person we drafted for, whether the sender IS that person) when a message is a reply to one of OUR drafts, else None.
    A draft's Message-ID may not survive the founder pressing Send, so a reply is also recognised by the combination: the sender is a
    person we drafted for, the mail is addressed only to our own mailboxes (never to a colleague), and its subject is the draft's subject."""
    from_hash = store.email_hash(senders[0]) if len(senders) == 1 else None
    for item in reply_ids:
        if item in known["by_msgid"]:
            owner = known["by_msgid"][item][0]
            return owner, from_hash == owner
    ours = {m["address"] for m in config.MAILBOXES.values()} | {m["reply_to"] for m in config.MAILBOXES.values()}
    to_all = _addresses(", ".join(str(v) for v in (head.get_all("To", []) + head.get_all("Cc", []))))
    subject = store.subject_hash(_plain_apostrophes(str(head.get("Subject", ""))))
    if from_hash and from_hash in known["by_recipient"] and to_all and all(a in ours for a in to_all) and subject in known["by_recipient"][from_hash]:
        return from_hash, True
    return None


def ingest_mail_dir(folder: Path) -> dict:
    """Read exported .eml files (the founder forwards or exports bounces and replies; no session reads the mailbox). The mailbox also holds
    the people's own mail, so this is a HARD FILTER: only three kinds of message are ever acted on, and everything else is listed by
    file name and never read past its headers.

      1. bounces / complaints (multipart/report, or MAILER-DAEMON / postmaster) that quote one of OUR drafts (Message-ID or
         X-Envision-Send-Ref in our ledger) or name an address we drafted to;
      2. mails whose subject is exactly 'STOP <token8>' with a token8 from our ledger (the mailto: of our List-Unsubscribe header);
      3. replies from a person we drafted for: In-Reply-To is one of OUR Message-IDs, or (the Message-ID may change when the draft is
         sent) the sender is that person, the mail is addressed only to our own mailboxes and its subject is the draft's subject.
         A reply in our thread from anyone else (a colleague, a forwarder) is listed and its body is not read.

    Nothing is opened, answered, moved, labelled or deleted in the mailbox: this reads files someone exported."""
    known = store.known_sends()
    report = {"files": 0, "bounce_hard": 0, "complaint": 0, "stop_reply": 0, "stop_subject": 0, "soft": 0, "already_listed": 0,
              "review": [], "reply_review": [], "bounce_unmatched": [], "not_ours": [], "unparsed": []}
    for path in sorted(Path(folder).glob("*.eml")):
        report["files"] += 1
        try:
            data = path.read_bytes()
            head = BytesParser(policy=policy.default).parsebytes(data, headersonly=True)  # headers only until a message is proven to be ours
        except Exception:
            report["unparsed"].append(path.name)
            continue
        try:
            senders = _addresses(head.get("From"))
            subject_stop = _STOP_SUBJECT_RE.match(_plain_apostrophes(str(head.get("Subject", ""))))
            reply_ids = [x.strip("<>").lower() for x in re.findall(r"<[^>]+>", str(head.get("In-Reply-To", "")))]
            if head.get_content_type() == "multipart/report" or any(_BOUNCE_SENDER_RE.match(a) for a in senders):
                full = BytesParser(policy=policy.default).parsebytes(data)  # a machine-made report: read it to find which send it is about
                match = _match_send(*_embedded_original(full), known)
                bounces = classify_bounces(full)

                def _ours(address: str) -> bool:
                    try:
                        hashed = store.email_hash(address)
                    except ValueError:
                        return False
                    # the address is the recipient of the send the report quotes, or an address we drafted to (a dead address is dead whichever mail bounced)
                    return (match is not None and hashed == match[0]) or hashed in known["by_recipient"]

                if not bounces:
                    report["unparsed" if match is not None else "bounce_unmatched"].append(path.name)  # about our send but no failed recipient could be read: listed, not dropped
                    continue
                if not any(_ours(b["email"]) for b in bounces):
                    report["bounce_unmatched"].append(path.name)  # e.g. the bounce of a colleague's mail to somebody we never drafted for: left alone
                    continue
                for bounce in bounces:
                    same = _ours(bounce["email"])
                    if not same:
                        report["bounce_unmatched"].append(path.name)
                    elif bounce["kind"] in ("hard", "complaint"):
                        reason = "bounce_hard" if bounce["kind"] == "hard" else "complaint"
                        added = store.add_suppression(bounce["email"], reason, f"intake:{path.name}", bounce["status"])
                        report[reason] += 1 if added else 0
                        report["already_listed"] += 0 if added else 1
                    elif bounce["kind"] == "soft":
                        report["soft"] += 1
                    else:
                        report["review"].append({"file": path.name, "status": bounce["status"]})
            elif subject_stop:
                tokens = known["by_token8"].get(subject_stop.group(1).lower(), set())
                if len(tokens) == 1:
                    added = store.suppress_token(next(iter(tokens)), path.name)
                    report["stop_subject"] += 1 if added else 0
                    report["already_listed"] += 0 if added else 1
                else:
                    report["not_ours"].append(path.name)  # unknown (or ambiguous) token: not ours to act on
            elif (owner := _reply_owner(head, senders, reply_ids, known)) is not None:
                same_person = owner[1]
                if not same_person:
                    report["reply_review"].append(path.name)  # someone else in our thread: listed, body NOT read
                    continue
                full = BytesParser(policy=policy.default).parsebytes(data)
                if _asks_to_stop(full):
                    added = store.add_suppression(senders[0], "stop_reply", f"intake:{path.name}", "reply asked to stop")
                    report["stop_reply"] += 1 if added else 0
                    report["already_listed"] += 0 if added else 1
                else:
                    report["reply_review"].append(path.name)  # a real reply from our recipient: staff answer it; free text is never guessed at
            else:
                report["not_ours"].append(path.name)
        except ValueError:
            report["unparsed"].append(path.name)
    return report


def import_list(csv_path: Path, reason: str, column: str = "email", source: str | None = None) -> dict:
    """Add every address (or @domain) in one CSV column. Bad rows are counted, not guessed at."""
    added = existing = bad = 0
    with open(csv_path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if column not in (reader.fieldnames or []):
            raise ValueError(f"column {column!r} not in {csv_path.name}")
        for row in reader:
            try:
                if store.add_suppression(row[column], reason, source or csv_path.name):
                    added += 1
                else:
                    existing += 1
            except ValueError:
                bad += 1
    return {"added": added, "already_listed": existing, "bad_rows": bad}


def init_sync_key(rotate: bool = False) -> dict:
    """Make (or keep) the key the store's list route needs and keep it in Windows Credential Manager. Returns only its SHA-256: that hash is
    what goes on the site (ENVISION_UNSUB_SYNC_KEY_SHA256). The key itself is never printed, logged or written to a file."""
    if not rotate:
        try:
            return {"status": "exists", "sha256": hashlib.sha256(credential.read(config.SYNC_KEY_TARGET)[1].encode()).hexdigest()}
        except credential.CredentialUnavailable:
            pass
    key = secrets.token_urlsafe(32)
    credential.write(config.SYNC_KEY_TARGET, "envision-unsub-sync", key)
    return {"status": "created", "sha256": hashlib.sha256(key.encode()).hexdigest()}


def fetch_store_list(url: str = config.UNSUBSCRIBE_LIST_URL, timeout: int = 60) -> bytes:
    _user, key = credential.read(config.SYNC_KEY_TARGET)  # raises CredentialUnavailable (nothing is requested) when the key is not stored
    request = urllib.request.Request(url, headers={"User-Agent": "envision-mail-sync/1", "Accept": "application/json", config.SYNC_KEY_HEADER: key})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # honours HTTPS_PROXY (run through via_uk.py: the store blocks this PC's IP)
        return response.read(5_000_001)


def sync_unsubscribes(fetch: Callable[[], bytes] = fetch_store_list) -> dict:
    """Mirror the store's opaque unsubscribe tokens. The sync time is only advanced after a complete, valid answer."""
    raw = fetch()
    if len(raw) > 5_000_000:
        raise ValueError("unsubscribe list is larger than 5 MB: refusing")
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("v") != 1 or not isinstance(data.get("tokens"), list):
        raise ValueError("unexpected unsubscribe list format")
    pairs = [(str(item.get("t", "")), str(item.get("ts", ""))) for item in data["tokens"] if isinstance(item, dict)]
    added = store.add_unsub_tokens(pairs)
    return {"received": len(pairs), "new": added}
