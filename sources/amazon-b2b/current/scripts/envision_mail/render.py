"""Turn one batch row into a finished draft: merge fields, UTM-tagged links, fixed signature, unsubscribe footer and headers.

Pure functions, no network. A row is refused (RenderError) when its lawful basis is not one the writer accepts, when a merge field is
left unfilled, or when any field could inject a header.
"""
from __future__ import annotations

import re
import secrets
from email.message import EmailMessage
from email.policy import SMTP as _SMTP_POLICY
from email.utils import formatdate, make_msgid
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import config, primary_rule, store

_FIELD_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
_TRAILING = ".,;:!?"
_CAMPAIGN_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_MERGE_KEYS = ("first_name", "company")


class RenderError(ValueError):
    """The row cannot be rendered safely; the message says why."""


def _clean_line(value: str, what: str) -> str:
    if "\r" in value or "\n" in value or "\x00" in value:
        raise RenderError(f"{what} contains a line break")
    return value.strip()


def check_basis(basis: str, evidence: str) -> None:
    if (basis or "").strip() not in config.ALLOWED_BASES:
        raise RenderError(f"lawful basis {basis!r} is not accepted (allowed: {', '.join(config.ALLOWED_BASES)})")
    if not (evidence or "").strip():
        raise RenderError("lawful basis has no evidence (order, quote or company record)")


def merge(text: str, fields: dict) -> str:
    def sub(match: re.Match) -> str:
        key = match.group(1)
        value = (fields.get(key) or "").strip()
        if key not in _MERGE_KEYS or not value:
            raise RenderError(f"merge field {{{{{key}}}}} has no value")
        return value

    return _FIELD_RE.sub(sub, text)


def tag_links(text: str, campaign: str, send_ref: str, medium: str = "email") -> str:
    """Add utm_* to every link on our own site (the enquiry record keeps utm_source/medium/campaign/content)."""
    params = {"utm_source": "email", "utm_medium": medium, "utm_campaign": campaign, "utm_content": send_ref}

    def sub(match: re.Match) -> str:
        raw = match.group(0)
        url = raw.rstrip(_TRAILING)
        tail = raw[len(url):]
        parts = urlsplit(url)
        if (parts.hostname or "").lower() not in config.SITE_HOSTS:
            return raw
        kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.startswith("utm_")]
        query = urlencode(kept + list(params.items()))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment)) + tail

    return _URL_RE.sub(sub, text)


def new_send_ref() -> str:
    return "s" + secrets.token_hex(4)


def mailbox_address(mailbox: str) -> str:
    if mailbox not in config.MAILBOXES:
        raise RenderError(f"unknown mailbox {mailbox!r} (known: {', '.join(config.MAILBOXES)})")
    return config.MAILBOXES[mailbox]["address"]


def utm_for(campaign: str, send_ref: str, medium: str = "email") -> str:
    return f"utm_source=email&utm_medium={medium}&utm_campaign={campaign}&utm_content={send_ref}"


def build_message(row: dict, *, campaign: str, send_ref: str, token: str, to_addr: str, mailbox: str) -> EmailMessage:
    """A complete draft. row keys: email, first_name, company, subject, body, basis, basis_evidence."""
    sender = mailbox_address(mailbox)
    if not _CAMPAIGN_RE.match(campaign or ""):
        raise RenderError("campaign must be lower-case letters, digits, - or _ (max 64)")
    check_basis(row.get("basis", ""), row.get("basis_evidence", ""))
    fields = {k: _clean_line(row.get(k, "") or "", k) for k in _MERGE_KEYS}
    subject = merge(_clean_line(row.get("subject", ""), "subject"), fields)
    if not subject:
        raise RenderError("subject is empty")
    body = merge((row.get("body") or "").replace("\r\n", "\n").strip(), fields)
    if not body:
        raise RenderError("body is empty")
    medium = (row.get("utm_medium") or "email").strip()
    if not _CAMPAIGN_RE.match(medium):
        raise RenderError("utm_medium must be lower-case letters, digits, - or _")
    body = tag_links(body, campaign, send_ref, medium)
    box = config.MAILBOXES[mailbox]
    signature = config.signature(mailbox)  # the identity's fixed signature (primary email rule): added unless the draft already ends with it
    if not re.sub(r"\s+", " ", body).strip().lower().endswith(re.sub(r"\s+", " ", signature).strip().lower()):
        body = body.rstrip() + "\n\n" + signature
    unsub_url = f"{config.UNSUBSCRIBE_URL}?t={token}"
    mailto_mode = config.opt_out_mode(campaign) == "mailto"
    if mailto_mode:  # interim email opt-out (controller ruling 2 Dec 2026): no web link until the store endpoint is live
        footer = (
            "\n\n--\n"
            f"{config.LEGAL_FOOTER}\n"
            f"You are receiving this because {config.BASIS_SENTENCE[row['basis'].strip()]}. "
            f"If you would rather not hear from us, reply STOP or email {box['reply_to']} and we will not contact you again.\n"
        )
    else:
        footer = (
            "\n\n--\n"
            f"{config.LEGAL_FOOTER}\n"
            f"You are receiving this because {config.BASIS_SENTENCE[row['basis'].strip()]}. "
            f"To stop these emails reply STOP, or open: {unsub_url}\n"
        )
    # Long single-line headers: List-Unsubscribe must not be folded into RFC 2047 encoded words.
    msg = EmailMessage(policy=_SMTP_POLICY.clone(max_line_length=998))
    msg["From"] = f"{box['sender_name']} <{sender}>"
    msg["To"] = to_addr
    msg["Reply-To"] = box["reply_to"]
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(idstring=send_ref, domain=sender.split("@", 1)[1])
    if mailto_mode:
        msg["List-Unsubscribe"] = f"<mailto:{box['reply_to']}?subject=STOP%20{token[:8]}>"  # the subject intake recognises as ours
    else:
        msg["List-Unsubscribe"] = f"<{unsub_url}>, <mailto:{box['reply_to']}?subject=STOP%20{token[:8]}>"
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg["X-Envision-Campaign"] = campaign
    msg["X-Envision-Send-Ref"] = send_ref
    msg["X-Unsent"] = "1"  # Outlook opens a saved .eml with this header as an editable draft, ready for the founder to read and press Send
    msg.set_content(body + footer)
    if config.message_shows_forbidden_phone(msg):  # founder R23 FINAL: the automation-only number is never shown to a customer
        raise RenderError("the automation-only phone number appears in the draft; use the website number only")
    return msg


def render_row(row: dict, *, campaign: str, mailbox: str = "trade", send_ref: str | None = None) -> tuple[EmailMessage, str]:
    target = store.normalise_email(row.get("email", ""))
    ref = send_ref or new_send_ref()
    return build_message(row, campaign=campaign, send_ref=ref, token=store.token_for(target), to_addr=target, mailbox=mailbox), ref
