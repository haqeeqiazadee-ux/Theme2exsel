"""Company-only filter (founder ruling R29): campaign drafts go to business contacts only.

A draft is refused when the recipient looks like a private individual rather than a company: a free-mail address, or no company name.
Sole traders and partnerships are individual subscribers under PECR; where a contact cannot be shown to be a company the draft is not
written (the soft opt-in basis for a proven customer is a separate, evidenced basis and still needs a company name here).
"""
from __future__ import annotations

FREE_MAIL_DOMAINS = frozenset(
    """gmail.com googlemail.com outlook.com outlook.co.uk hotmail.com hotmail.co.uk live.com live.co.uk msn.com yahoo.com yahoo.co.uk ymail.com rocketmail.com
    icloud.com me.com mac.com aol.com aol.co.uk proton.me protonmail.com pm.me gmx.com gmx.co.uk gmx.net mail.com btinternet.com btopenworld.com sky.com
    talktalk.net virginmedia.com ntlworld.com blueyonder.co.uk tiscali.co.uk zoho.com yandex.com qq.com 163.com 126.com web.de t-online.de freenet.de""".split()
)


def check(row: dict) -> list[str]:
    """Reasons the recipient is not a company contact; empty = passes."""
    problems = []
    address = (row.get("email") or "").strip().lower()
    domain = address.rsplit("@", 1)[-1] if "@" in address else ""
    if domain in FREE_MAIL_DOMAINS:
        problems.append(f"free-mail address ({domain}): a private individual, not a company contact")
    if len((row.get("company") or "").strip()) < 2:
        problems.append("no company name for the recipient")
    return problems
