"""R47 approved ad copy (founder, 3 Dec 2026: no price in search ads; ADS-STRATEGY-NO-PRICE section 5).

The ONLY text a product search ad may carry, besides line 1 (the product name or part number as on the page), is on the lists below.
A line is used only when it is true for EVERY lot behind the ad: the engine knows the lot's minimum order, so the lines that need a
minimum order above 1 are used only for such lots, and a lot that cannot honestly carry the pinned line 2 gets no ad at all.
The Ads script mirrors the lists and the pattern below (a test pins them together).

Lines the strategy proposed but Google's 30-character headline limit does not allow, left out until the Controller rewords them:
"Est. 1-6 Working Days, UK Mainland" (34), "UK VAT Invoice With Every Order" (31; used here as "UK VAT Invoice On Every Order").
The first description is 91 characters with its closing full stop; it is listed without the full stop (90, the limit).
"""
from __future__ import annotations

import re

import live_price

LINE2 = "Bulk Lots Only, Not Singles"        # fixed in place (pinned to headline position 2)
GUEST_CHECKOUT_PUBLIC = True                  # Controller 3 Dec: guest checkout is public; set False to drop the "No Account Needed" line

# (text, needs a minimum order of 2 or more on the lot)
HEADLINE_POOL = [
    (LINE2, True),
    ("Minimum Order Applies", True),
    ("Live Stock On The Page", False),
    ("UK VAT Invoice On Every Order", False),
    ("Buy Online, No Account Needed", False),
    ("Ask For One Written Quote", False),
]
DESCRIPTION_POOL = [
    ("Sold in trade lots with a minimum order. Stock, order details and delivery are on the page", True),
    ("Check out online, or ask our trade desk for one written quote.", False),
]
HEADLINE_LIMIT, DESCRIPTION_LIMIT = 30, 90

# never in any ad (product search or brand): claims the founder ruled out and lines that are no longer true; R54: no ad claims delivery is included
FORBIDDEN_CLAIMS = re.compile(
    r"official|authori[sz]ed|\bpartner|\bbest\b|cheap|trade\s+prices?|lot\s+total|whatsapp|sign\s+in\s+with\s+google|guarantee|\bfrom\b|\bbelow\b|\b(?:deliver\w*|shipping|postage|carriage)\b(?:\W+\w+){0,4}?\W+includ\w*|\binclud\w*\b(?:\W+\w+){0,4}?\W+(?:deliver\w*|shipping|postage|carriage)\b|\bfree\s+(?:uk\s+)?(?:deliver\w*|shipping|postage|carriage)", re.I)


def headline_texts() -> list[str]:
    return [t for t, _ in HEADLINE_POOL]


def description_texts() -> list[str]:
    return [t for t, _ in DESCRIPTION_POOL]


def claim_problem(text: str) -> str:
    """'' when the text carries no price and no forbidden claim."""
    if live_price.carries_price(text):
        return "carries a price"
    if FORBIDDEN_CLAIMS.search(text or ""):
        return "carries a forbidden claim"
    return ""


def build(name_head: str, moq: int | None) -> tuple[list[str], list[str], str]:
    """(headlines, descriptions, reason). reason != '' means NO ad may be built for this lot."""
    if not name_head:
        return [], [], "R47: no product name for line 1"
    bad = claim_problem(name_head)
    if bad:
        return [], [], f"R47: product name for line 1 {bad}"
    try:
        multi = int(moq or 0) >= 2
    except (TypeError, ValueError):
        multi = False
    if not multi:
        return [], [], "R47: minimum order is 1, so 'Bulk Lots Only, Not Singles' is not true for this lot"
    heads = [name_head] + [t for t, needs in HEADLINE_POOL if (multi or not needs) and (t != "Buy Online, No Account Needed" or GUEST_CHECKOUT_PUBLIC)]
    descs = [t for t, needs in DESCRIPTION_POOL if multi or not needs]
    return heads, descs, audit(heads, descs)


def audit(heads: list[str], descs: list[str]) -> str:
    """'' when every line is allowed: line 1 clean and within 30, line 2 the fixed line, every other headline and every description on the
    approved lists and within Google's limits; any currency sign, money-like number, percentage, 'from', 'below', 'lot total' or
    'trade prices' is rejected by the pattern checks, anything not on the list by the list check."""
    if len(heads) < 3 or len(descs) < 2:
        return "R47: fewer than 3 headlines or 2 descriptions"
    if heads[1] != LINE2:
        return "R47: line 2 is not the fixed line"
    approved_h, approved_d = set(headline_texts()), set(description_texts())
    for i, h in enumerate(heads):
        if len(h) > HEADLINE_LIMIT:
            return f"R47: headline over {HEADLINE_LIMIT} characters"
        if claim_problem(h):
            return f"R47: headline {claim_problem(h)}"
        if i != 0 and h not in approved_h:
            return "R47: headline not on the approved list"
    for d in descs:
        if len(d) > DESCRIPTION_LIMIT:
            return f"R47: description over {DESCRIPTION_LIMIT} characters"
        if claim_problem(d):
            return f"R47: description {claim_problem(d)}"
        if d not in approved_d:
            return "R47: description not on the approved list"
    return ""
