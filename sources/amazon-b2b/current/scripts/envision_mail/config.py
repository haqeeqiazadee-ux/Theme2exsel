"""Constants and paths for the Envision Connect email DRAFT WRITER (S13, founder ruling R29: no session ever sends a campaign email).

This code writes complete drafts and does nothing else: it never sends, and it never reads, moves, answers or deletes mail in any
mailbox (R24). The founder reads each draft and presses Send himself. Customer data (suppression list, draft ledger, token secret) lives
in ENVISION_MAIL_HOME, outside the repo and on this PC. Nothing here uploads anything to a third-party service.
"""
from __future__ import annotations

import os
from pathlib import Path

BUSINESS = "envision-connect"
PUBLIC_PHONE = "+44 (0) 20 4646 7221"  # the website number: the only phone number a customer may see
PUBLIC_WA_LINK = "https://wa.me/442046467221"
# Founder R23 FINAL (2 Dec 2026): this number is kept for automation workflows only and must never appear in anything a customer sees.
FORBIDDEN_PHONE_DIGITS = "447888659535"
# Two allowed identities, each with one purpose (founder R29 amended, 2 Dec 2026: no subdomain, a new mailbox on the main domain):
#   'trade' = trade@envision-connect.com: introductions to business contacts. Replies return to trade@, apart from staff mail.
#   'main'  = sales@envision-connect.com: one-to-one mail to proven Envision Connect customers (store mail stays here too, R24).
# daily_cap is per mailbox and starts low (trade@ shares the main domain's reputation); MAX_DRAFTS_PER_DAY below is the hard ceiling
# across both and rises only on the founder's say.
MAILBOXES = {
    "trade": {"address": "trade@envision-connect.com", "credential_target": "Exsel:EnvisionMail:TradeDrafts", "sender_name": "Envision Connect Trade Desk",
              "reply_to": "trade@envision-connect.com", "purpose": "introduction", "daily_cap": 5},
    "main": {"address": "sales@envision-connect.com", "credential_target": "Exsel:EnvisionMail:SalesDrafts", "sender_name": "Envision Connect Sales",
             "reply_to": "sales@envision-connect.com", "purpose": "customer", "daily_cap": 20},
}
SITE_HOSTS = frozenset({"envision-connect.com", "www.envision-connect.com"})
UNSUBSCRIBE_URL = "https://envision-connect.com/envision-unsubscribe/"
UNSUBSCRIBE_LIST_URL = "https://envision-connect.com/wp-json/envision/v1/unsub-list"
# The list route needs a key (QAFIX 3 Dec 2026). The key lives in Windows Credential Manager under this target; the site holds only its SHA-256.
SYNC_KEY_TARGET = "Exsel:EnvisionMail:UnsubSyncKey"
SYNC_KEY_HEADER = "X-Envision-Sync-Key"
LEGAL_FOOTER = "Envision Connect BV · Campus Seven Cities, Lange Kleiweg 62 B, Rijswijk, The Netherlands · KvK (Chamber of Commerce) 42063966 · VAT NL869541894B01 · UK VAT GB526156202"

# Small batches, rising only on the founder's say.
MAX_DRAFTS_PER_DAY = 20
UNSUB_SYNC_MAX_AGE_HOURS = 24
SEND_SYNC_MAX_AGE_HOURS = 0.25  # a live introduction send needs a website unsubscribe sync made in the same run, at most 15 minutes before each send
# INTERIM opt-out switch (controller ruling 2 Dec 2026): until the store's one-click unsubscribe endpoint is deployed and verified, drafts of a listed
# campaign carry an email opt-out (visible STOP line + mailto-only List-Unsubscribe) instead of the web link, and are exempt from the store-sync gate.
# In this mode the first batch of a campaign needs nothing more; every later batch needs a STOP/reply check (ingest-mail) from the last 24 hours.
# The entry expires on its date (inclusive): after it the campaign is back on the web link and the sync gate.
OPT_OUT_MAILTO_UNTIL: dict = {}  # empty since 2 Dec 2026 ~17:25 UTC: the store endpoint is live, so every campaign uses the web link + visible STOP line and the store-sync gate
OPTOUT_CHECK_MAX_AGE_HOURS = 24


def opt_out_mode(campaign: str, today: str | None = None) -> str:
    """'mailto' while the campaign is on the interim email opt-out, else 'web'."""
    import datetime as _dt
    until = OPT_OUT_MAILTO_UNTIL.get(campaign or "")
    now = today or _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d")
    return "mailto" if until and now <= until else "web"
OFFER_MAX_AGE_DAYS = 7  # an offer in a draft must have been checked (price, stock, delivery terms) within this many days

# IMAP APPEND to the Drafts folder only. Titan-direct and GoDaddy Professional Email use different hosts; Microsoft 365 refuses
# password (basic) IMAP, so it needs the .eml fallback or a Graph app registration (founder decision).
IMAP_PROFILES = {"godaddy": ("imap.secureserver.net", 993), "titan": ("imap.titan.email", 993)}
DEFAULT_IMAP_PROFILE = "godaddy"
DRAFTS_FOLDER = "Drafts"
DRAFTS_FOLDER_NAMES = frozenset({"drafts", "draft", "draft items", "draft messages"})  # the only folder names an APPEND may target (last path component)

# Bases the writer accepts. Anything else, including "unknown" and empty, is refused.
BASIS_EXISTING_CUSTOMER = "existing_customer_soft_optin"
BASIS_CORPORATE = "corporate_subscriber"
ALLOWED_BASES = (BASIS_EXISTING_CUSTOMER, BASIS_CORPORATE)
BASIS_SENTENCE = {
    BASIS_EXISTING_CUSTOMER: "you have bought from, or asked for a quote from, Envision Connect",
    BASIS_CORPORATE: "this is a business email address of your company",
}


def daily_cap(mailbox: str) -> int:
    """Drafts a mailbox may receive in 24 hours: its own cap, never above the hard ceiling across both mailboxes."""
    return min(MAILBOXES[mailbox]["daily_cap"], MAX_DRAFTS_PER_DAY)


def contains_forbidden_phone(text: str) -> bool:
    """True when the automation-only number appears in any form (spaces, dashes, brackets, +44 or leading 0, wa.me link)."""
    import re as _re
    digits = _re.sub(r"\D", "", text or "")
    return FORBIDDEN_PHONE_DIGITS[2:] in digits  # 7888659535 covers +44 7888..., 07888... and wa.me/447888...


def message_shows_forbidden_phone(msg) -> bool:
    """Checks every header value and the decoded body (the raw message may be base64/quoted-printable encoded)."""
    parts = [str(v) for v in msg.values()]
    try:
        parts.append(msg.get_content())
    except Exception:
        parts.append(msg.as_string())
    return contains_forbidden_phone("\n".join(parts))


def signature(mailbox: str) -> str:
    """The fixed signature of a mailbox's identity (primary email rule: the sender is fixed per business and purpose)."""
    box = MAILBOXES[mailbox]
    return f"Kind regards,\n{box['sender_name']}\nTel / WhatsApp {PUBLIC_PHONE} | {PUBLIC_WA_LINK} | {box['address']}"  # founder R23 FINAL 2 Dec 2026: the website number is the only number shown


def mail_home() -> Path:
    base = os.environ.get("ENVISION_MAIL_HOME")
    if base:
        return Path(base)
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "EnvisionMail"
