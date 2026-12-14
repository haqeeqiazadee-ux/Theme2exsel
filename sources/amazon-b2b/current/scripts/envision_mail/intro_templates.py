"""Introduction-email templates, one per trade (founder ruling R48, 3 Dec 2026). Plain text, no price, no stock claim, no delivery promise.

Each template carries exactly one product link (the live pack page on envision-connect.com, tagged utm_source=email&utm_medium=direct&utm_campaign=<trade>),
says where the address was found, why we write, and how to stop. Who we are (legal name, company and VAT numbers, address) and the one-click STOP link (and the privacy-notice link)
come from the fixed footer that render.build_message adds; the website phone number comes from the fixed signature. The founder approves each
template once: the approval is stored against the template's SHA-256, so any later edit voids it until he approves the new text.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import config, state

PRIVACY_URL = "https://envision-connect.com/privacy-policy/"
_TAIL = (
    "We found this address {source}, and we write to {{company}} at its general business address, relying on our legitimate interest in telling buyers about relevant products.\n\n"
    "You can object at any time: reply STOP or use the link at the foot of this email. Our privacy notice: " + PRIVACY_URL
)
TEMPLATES = {
    "office-supplies": {
        "family": "ink and toner cartridges",
        "subject": "For your trade desk: ink and toner cartridges",
        "body": (
            "Hello,\n\nEnvision Connect supplies ink and toner cartridges to UK buyers. The cartridge packs are listed here: {lot_url}\n\n"
            "If a pack on that page suits {{company}}, send an enquiry from the page or reply to this email.\n\n" + _TAIL
        ),
    },
    "it-support": {
        "family": "computer mice, keyboards and storage drives",
        "subject": "For office fit-outs: mice, keyboards and drives",
        "body": (
            "Hello,\n\nEnvision Connect supplies computer mice, keyboards and storage drives to UK buyers, including IT support firms fitting out offices. The packs are listed here: {lot_url}\n\n"
            "If a pack on that page suits {{company}}, send an enquiry from the page or reply to this email.\n\n" + _TAIL
        ),
    },
    "cctv-dashcam": {
        "family": "memory cards",
        "subject": "For camera installs: memory cards",
        "body": (
            "Hello,\n\nEnvision Connect supplies memory cards to UK buyers, including installers of security-camera and dash-cam systems. The packs are listed here: {lot_url}\n\n"
            "If a pack on that page suits {{company}}, send an enquiry from the page or reply to this email.\n\n" + _TAIL
        ),
    },
    "print-photo": {
        "family": "ink and photo media",
        "subject": "For print and photo shops: ink and photo media",
        "body": (
            "Hello,\n\nEnvision Connect supplies printer ink and photo media to UK buyers, including print and photo shops. The packs are listed here: {lot_url}\n\n"
            "If a pack on that page suits {{company}}, send an enquiry from the page or reply to this email.\n\n" + _TAIL
        ),
    },
}
BODY_WORD_LIMIT = 110
UTM_MEDIUM = "direct"
_URL = re.compile(r"https?://\S+")


def template_sha(trade: str) -> str:
    t = TEMPLATES[trade]
    return hashlib.sha256(json.dumps([trade, t["subject"], t["body"]], sort_keys=True).encode()).hexdigest()


def body_words(trade: str) -> int:
    """Words in the template body as sent (links count as one word), before the fixed signature and footer."""
    text = TEMPLATES[trade]["body"].replace("{source}", "on your company website").replace("{lot_url}", "https://envision-connect.com/x/").replace("{{company}}", "Example Ltd")
    return len(_URL.sub("LINK", text).split())


def approvals_path() -> Path:
    return config.mail_home() / "intro_approvals.json"


def _read_approvals() -> dict:
    return state.get("intro_approvals", {})


def approve(trade: str, sha: str, by: str) -> dict:
    """Record the founder's approval of exactly this template text (refused when the text on disk has changed since he read it)."""
    if trade not in TEMPLATES:
        raise ValueError(f"unknown trade {trade!r}")
    if sha != template_sha(trade):
        raise ValueError("the template text is not the text that was approved (sha mismatch)")
    def mutate(data):
        data = dict(data or {})
        data.setdefault("templates", {})[trade] = {"sha": sha, "by": by[:120]}
        return data
    return state.update("intro_approvals", mutate, {})


def is_approved(trade: str) -> bool:
    entry = _read_approvals().get("templates", {}).get(trade)
    return bool(entry) and trade in TEMPLATES and entry.get("sha") == template_sha(trade)


def confirm_privacy(by: str, ref: str) -> None:
    """Record that the privacy notice's 'Business prospects' paragraph is live (UK GDPR Art 14 information the emails link to). 'start' is refused without it."""
    if not by.strip() or not ref.strip():
        raise ValueError("privacy confirmation needs who confirmed it and the reference")
    def mutate(data):
        data = dict(data or {})
        data["privacy_prospects"] = {"by": by[:120], "ref": ref[:200]}
        return data
    state.update("intro_approvals", mutate, {})


def privacy_confirmed() -> bool:
    return bool(_read_approvals().get("privacy_prospects", {}).get("ref"))


def start(by: str, relay_ref: str) -> None:
    """Record the controller's relay of the founder's 'start'. Sending is refused until this exists."""
    if not by.strip() or not relay_ref.strip():
        raise ValueError("start needs who relayed it and the reference")
    def mutate(data):
        data = dict(data or {})
        if not data.get("privacy_prospects", {}).get("ref"):  # checked inside the same locked read-modify-write as the start itself
            raise ValueError("start refused: the privacy notice's 'Business prospects' paragraph is not confirmed live (intro-privacy-confirmed)")
        data["start"] = {"by": by[:120], "ref": relay_ref[:200]}
        return data
    state.update("intro_approvals", mutate, {})


def is_started() -> bool:
    data = _read_approvals()
    return bool(data.get("start", {}).get("ref")) and bool(data.get("privacy_prospects", {}).get("ref"))


def stop() -> None:
    def mutate(data):
        data = dict(data or {})
        data.pop("start", None)
        return data
    state.update("intro_approvals", mutate, {})
