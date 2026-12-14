"""R44 (founder, 3 Dec 2026): the price anywhere downstream is the price the live store page prints, read at run time; nothing keeps its own copy.
R45 (3 Dec 2026): search ads carry no price at all (see PRICE_IN_TEXT / carries_price at the bottom); the page is the source for the Merchant feed
check and the Meta catalogue price, and its readability is what keeps an ad group running.

The source of truth is the public product page (the figures a buyer sees and the JSON-LD Offer the page carries). This module reads those
figures and cross-checks them against each other; anything that does not agree, or cannot be read, is `None`: the caller pauses that ad
group and reports it. Pure parsing here; the fetch is injected so tests (and the runner's proxy route) control it.

Figures (all GBP, exactly as printed): unit_ex, unit_inc (one unit), moq, lot_inc (the whole lot incl. VAT: the JSON-LD price and the
"total ... incl. VAT" line), lot_ex.
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Callable

TAGS = re.compile(r"<[^>]+>")
LD_BLOCK = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)
UNIT_EX_MARK, UNIT_INC_MARK = "t2x-price__main", "t2x-price__line--gross"
MOQ_NOTE = re.compile(r"Minimum order:\s*(\d+)\s*units?,\s*total\s*£\s*([\d,]+\.\d{2})\s*incl\.?\s*VAT\s*\(£\s*([\d,]+\.\d{2})\s*excl\.?\s*VAT\)", re.I)
MONEY = re.compile(r"£\s*([\d,]+\.\d{2})")
PENNY = Decimal("0.02")   # tolerated rounding between a printed unit figure x MOQ and the printed lot figure (cents rounding)


@dataclass(frozen=True)
class PageFigures:
    unit_ex: Decimal
    unit_inc: Decimal
    moq: int
    lot_ex: Decimal
    lot_inc: Decimal
    sku: str = ""   # the JSON-LD Product sku of the page (identity check: the right product's page)


def norm(sku: str) -> str:
    """Identity key for an item id: lower case, letters and digits only (the store may hold '0100301400' where the page's JSON-LD prints the part number '010-03014-00')."""
    return re.sub(r"[^a-z0-9]", "", str(sku or "").lower())


def _dec(text: str) -> Decimal | None:
    try:
        v = Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        return None
    return v if v.is_finite() and v > 0 else None


def _text(fragment: str) -> str:
    return " ".join(html.unescape(TAGS.sub(" ", fragment)).split())


def _money_after(page: str, marker: str, must_follow: str) -> re.Match | None:
    """The first GBP figure printed in the 300 characters after the marker class; must_follow (e.g. 'excl') has to appear after it."""
    mark = re.search(r'class="[^"]*' + re.escape(marker), page)   # the element's class attribute, never a CSS rule or script text naming it
    if not mark:
        return None
    text = _text(page[mark.start():mark.start() + 700])
    m = MONEY.search(text)
    return m if m and (not must_follow or must_follow in text[m.end():m.end() + 12].lower()) else None


def _ld_offer(page: str) -> tuple[Decimal | None, int | None, str]:
    """(JSON-LD lot price, JSON-LD eligible quantity, sku) of the Product offer, or (None, None, '')."""
    for m in LD_BLOCK.finditer(page):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        nodes = data.get("@graph", [data]) if isinstance(data, dict) else data if isinstance(data, list) else []
        for n in nodes:
            if not isinstance(n, dict) or n.get("@type") != "Product":
                continue
            offers = n.get("offers")
            offers = offers[0] if isinstance(offers, list) and offers else offers
            if not isinstance(offers, dict):
                continue
            spec = offers.get("priceSpecification") if isinstance(offers.get("priceSpecification"), dict) else {}
            price = _dec(str(offers.get("price") or spec.get("price") or ""))
            if str(offers.get("priceCurrency") or "GBP") != "GBP" or spec.get("valueAddedTaxIncluded") is False:
                return None, None, ""
            qty = (spec.get("eligibleQuantity") or {}).get("minValue")
            try:
                return price, int(qty) if qty is not None else None, str(n.get("sku") or "")
            except (TypeError, ValueError):
                return price, None, str(n.get("sku") or "")
    return None, None, ""


def parse_page(page: str) -> PageFigures | None:
    """The figures a buyer sees, cross-checked with the page's own JSON-LD. None when any figure is missing or the printed figures disagree."""
    if not isinstance(page, str) or not page:
        return None
    m_note = MOQ_NOTE.search(_text(page))
    mex, minc = _money_after(page, UNIT_EX_MARK, "excl"), _money_after(page, UNIT_INC_MARK, "")
    if not (mex and minc):
        return None
    unit_ex, unit_inc = _dec(mex.group(1)), _dec(minc.group(1))
    ld_price, ld_qty, ld_sku = _ld_offer(page)
    if m_note:
        moq, lot_inc, lot_ex = int(m_note.group(1)), _dec(m_note.group(2)), _dec(m_note.group(3))
    else:   # a one-unit listing prints no "Minimum order" line: the unit IS the lot, and the JSON-LD must not claim a larger quantity
        moq, lot_inc, lot_ex = 1, unit_inc, unit_ex
        if ld_qty not in (None, 1):
            return None
        ld_qty = 1
    if None in (unit_ex, unit_inc, lot_inc, lot_ex, ld_price) or moq <= 0:
        return None
    if ld_price != lot_inc or ld_qty != moq:   # the JSON-LD price AND quantity must exist and be the printed figures (a missing one is unreadable)
        return None
    slack = PENNY + Decimal("0.005") * moq   # printed unit figures are each rounded to the penny, so lot-level checks scale with MOQ
    if abs(unit_ex * moq - lot_ex) > slack or abs(unit_inc * moq - lot_inc) > slack or abs(lot_ex * Decimal("1.2") - lot_inc) > slack:
        return None
    return PageFigures(unit_ex, unit_inc, moq, lot_ex, lot_inc, ld_sku)


Fetch = Callable[[str], str]


def read_live(url: str, fetch: Fetch) -> tuple[PageFigures | None, str]:
    """(figures, '') or (None, why). A fetch failure is 'page unreadable', never a price."""
    try:
        body = fetch(url)
    except Exception as exc:  # noqa: BLE001 - type only; an unreadable page pauses the group, the detail stays out of the receipt
        return None, f"live page not fetched ({type(exc).__name__})"
    figs = parse_page(body)
    return (figs, "") if figs else (None, "live page price unreadable or its printed figures disagree")


# R45 (founder, 3 Dec 2026: "No prices in search ads"): search ad text (headlines, descriptions, paths, assets) never carries a price, so it can
# never disagree with the website. This pattern is THE definition of "carries a price": a currency symbol or code, an amount with a currency word,
# a percentage, "from <number>", a price-comparison or discount claim, or a VAT-basis / lot-total phrase. The Ads script mirrors it verbatim
# (google_ads_script.js PRICE_RE; a test pins the two together). It must not contain a forward slash.
PRICE_IN_TEXT = re.compile(
    r"[£$€¥₹]|\d[.,]\d{2}(?!\d)|\b(?:gbp|eur|usd)\b|\b(?:gbp|eur|usd)\d|\d(?:gbp|eur|usd)\b"
    r"|\b(?:pounds?|euros?|dollars?|quid|bucks|cents?|pence|penny)\b|\b\d{1,3}\s?p\b|\d\s*%|\bper\s*cent\b|\bpercent\b|\bfrom\s+\d"
    r"|\b(?:below|cheap\w*|lowest|discount\w*|save|saving\w*|sale|off|bargain\w*|deals?|offers?|clearance|half[- ]price)\b"
    r"|\b(?:pric(?:e|es|ed|ing)|costs?|total)\b"
    r"|\b(?:ex|exc|excl|excluding|inc|incl|including)[.\s-]*vat\b|\b(?:lot|order)\s+(?:total|value)\b|\bper\s+unit\b",
    re.I)


def carries_price(text: str) -> bool:
    """True when the ad text (any headline, description, path or asset text) states or implies a price."""
    return bool(PRICE_IN_TEXT.search(text or ""))
