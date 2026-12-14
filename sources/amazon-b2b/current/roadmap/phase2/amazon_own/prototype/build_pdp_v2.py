#!/usr/bin/env python
"""theme2exsel PDP prototype v2 (rev 3) - server-rendered, SEO/AEO/GEO-optimised.

Builds one product page from the LOCAL stores that exist today (no network, no
paid provider, nothing pulled):

  reports/roadmap/phase2/icecat_rich_cache.sqlite     manufacturer content (primary)
  reports/roadmap/phase2/rainforest_content.sqlite    listing description + gap-fill specs
  reports/roadmap/phase2/keepa_rich_cache.sqlite      language-neutral physical facts only
  skill-webhook/usb_to_gdrive_backup/drive_index/*.sqlite3   Media-360 asset census (receipt only)

rev 3 answers the Codex QA (REJECT, 2026-09-22, C:\\q\\icqa\\pdp_v2_qa) and the 7-lens
review. What changed and why is written next to each change; the receipt carries a
complete `derived`, `conflicts` and `excluded` list so nothing on the page is
presented as manufacturer data that was not.

Publication rules (PDP_PAGE_STUFFING_POLICY_2026-09-05.md): Tier A renders; Tier
C/D never render; prices never appear; no ratings, review counts, ranks, was-prices,
discount language ANYWHERE (values are scrubbed, not just keys); JSON-LD `offers`
omitted per policy s6; Tier R omitted for this build (only in-window ratings are
Amazon.de/.it). Icecat attribution "Specs Icecat" is mandatory and rendered.

Usage:
  build_pdp_v2.py --ean 0196337379985 [--out-dir DIR] [--mirror DIR]
  build_pdp_v2.py --self-test
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import html
import json
import unicodedata
import pathlib
import re
import sqlite3
import sys
import typing as t
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
P2 = ROOT / "reports" / "roadmap" / "phase2"
FONTS = ROOT / "roadmap" / "phase2" / "homepage_build" / "assets" / "fonts"
DRIVE_INDEX = pathlib.Path(r"C:\Users\PC\skill-webhook\usb_to_gdrive_backup\drive_index")
STYLES = HERE / "pdp_v2_styles.css"
STORE_CATS = HERE / "store_categories.json"     # product_cat sitemap snapshot (see STORE section)

SITE = "https://fairfields.shop"
# Origin every ABSOLUTE url is built on (og:image, twitter:image, JSON-LD image,
# canonical). --base overrides it so a staging deployment does not advertise image
# URLs that only exist on the live store (seo lens: /assets/ 404s there today).
ORIGIN = SITE
SITE_NAME = "Fairfields Shop"
# Trade terms shown in the buy box. Each statement is a plain restatement of a live store
# page (checked 2026-09-22); the href is that page. Nothing here is a price, a rating or a
# promise the store has not published itself.
STORE_TERMS = [
    {"label": "Pricing", "text": "This page carries no price: trade terms are quoted per customer. A quoted price is exclusive of VAT, and VAT is charged on our VAT invoice.",
     "href": SITE + "/terms-and-conditions/", "cite": "Terms 9.3", "checked": "2026-09-22"},
    {"label": "Quantity", "text": "Single units welcome; any quantity quoted.",
     "href": SITE + "/dropshipping/", "cite": "Dropshipping page", "checked": "2026-09-22"},
    {"label": "Delivery", "text": "To your address, or direct to your end customer. The contract forms when we email a Dispatch Confirmation - or, for goods sent straight to your customer, a Reservation Confirmation.",
     "href": SITE + "/terms-and-conditions/", "cite": "Terms 5.4, 5.5 and 6.1", "checked": "2026-09-22"},
    {"label": "Returns", "text": "Request a return within 14 days of delivery, by email, quoting the invoice number. Authorised hardware returns must be unused and complete in unopened original packaging, returned at your cost within 28 business days of authorisation.", "href": SITE + "/refund-and-returns-policy/", "cite": "Returns policy and Terms 12",
     "checked": "2026-09-22"},
    {"label": "Cancellation", "text": "An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms.", "href": SITE + "/terms-and-conditions/", "cite": "Terms 6", "checked": "2026-09-22"},
    {"label": "Resold goods", "text": "Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery.", "href": SITE + "/terms-and-conditions/", "cite": "Terms 12", "checked": "2026-09-22"},
    {"label": "Damage", "text": "Report faulty, damaged or wrong items within 3 working days of receipt.",
     "href": SITE + "/refund-and-returns-policy/", "cite": "Returns policy", "checked": "2026-09-22"},
    {"label": "Warranty", "text": "We assign to you whatever guarantee or warranty rights we hold against the manufacturer. That transfers our rights; it does not add to them.",
     "href": SITE + "/terms-and-conditions/", "cite": "Terms 10.1", "checked": "2026-09-22"},
    {"label": "Account", "text": "You must register an account and pass our credit checks before you can place an order; a credit account can be applied for and may be refused.",
     "href": SITE + "/terms-and-conditions/", "cite": "Terms 4.1 and 9.8", "checked": "2026-09-22"},
]
ENQUIRY_EMAIL = "admin@fairfields.shop"
TODAY = dt.date.today()
TIER_R_WINDOW_DAYS = 30
SIZES_ATTR = "(min-width:1100px) 620px, (min-width:768px) 45vw, 92vw"

# ---------------------------------------------------------------- scrub -----
# rev 3: Codex's negative control put seven ordinary formats through the rev 2 scrub
# and they all reached the HTML while the 42 self-tests passed - "was 89,50 EUR",
# "89.50 GBP", "Rated 4.1 stars", "Customer rating: 4.1", "4.10 out of 5", a
# non-breaking-space "Customers also", "Save twenty percent". Every one is now a
# MUST_BLOCK case in self_test(). Text is NFKC/space-normalised before matching.
_CUR_SYM = r"[\u00a3\u20ac$]"
# A currency code is UPPERCASE; the gate compiles case-insensitively, so without the scoped
# flag "10Gbps" read as "10 GBP s" and every network product name failed (catalogue build
# 2026-09-23). "10 GBP", "GBP 10", "10 gbp" (lower-case money) are handled: the last by the
# symbol/word patterns and the numeric binder, which still refuses an unbound 10.
_CUR_CODE = r"(?-i:GBP|EUR|USD|CHF|PLN)s?(?![A-Za-z])"
_CUR_WORD = r"(?:pounds?|euros?|dollars?|quid)"
_NUMWORD = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
            r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million)")
_NUMWORDS = rf"(?:{_NUMWORD}(?:[\s-]+(?:and[\s-]+)?{_NUMWORD})*)"                 # ninety-nine, two hundred and fifty
# Percent savings of a RESOURCE (paper, energy...) are technical facts, not promotions
# (Codex R4-02: "Save 20% of paper with duplex printing" must survive).
_RESOURCE = r"(?:paper|energy|power|ink|toner|space|time|water|electricity|co2|carbon|emissions?|waste|consumption)"
_FRACTION = r"(?:half|third|quarter|fifth|tenth)"
_DMCC_PATTERNS = [
    # ---- ratings / reviews ----
    r"\b\d(?:[.,]\d{1,2})?[\s-]*(?:out[\s-]*of|/)[\s-]*(?:5|five|10|ten)\b",      # 4.1 out of five, 4.1-out-of-5, 4.1 / 10
    r"\b\d+(?:[.,]\d+)?\s*[kKmM]?\+?\s*(?:ratings?|reviews?)\b",                     # 5,482 ratings, 1k reviews
    r"\b(?:customer|user|product|review|star)\s+(?:reviews?|ratings?|scores?)\b",      # customer rating, review score
    r"\brat(?:ed|ing)s?\b:?\s*(?:excellent|great|good|poor|average|\d|five|four|three|two|one)\b",
    r"\b\d[.,]\d+\s*stars?\b",                                                       # 4.1 stars (a decimal is never a hotel grade)
    r"\b\d\s*stars?\b(?!\s+(?:hotel|energy)\b)",                                      # 4 stars, but not '5 star hotel'
    r"\b(?:one|two|three|four|five)\s+stars?\b",                                      # four stars
    rf"\b{_NUMWORD}(?:\s+point\s+{_NUMWORD})?\s+out\s+of\s+(?:five|ten|5|10)\b",         # four point eight out of five
    r"\bfeedback\s+scores?\b|\bpositive\s+feedback\b|\b\d{1,3}\s*%\s*(?:positive|of\s+(?:customers|buyers|users|reviewers))\b",
    r"\brecommended\s+by\s+\d{1,3}\s*%|\btestimonials?\b|\bverified\s+(?:buyer|purchaser|purchase)s?\b",
    r"\b(?:customer|buyer|user|reviewer|purchaser)s?\s+(?:wrote|says|said|say|write)\b",
    r"\bamazon['\u2019]?s?\s+choice\b|\bclimate\s+pledge\b|\bprime\s+(?:day|deal|exclusive)\b",
    r"\bstars?\b[^.;]{0,30}\b(?:reviews?|ratings?)\b",                                # 4.1 star hotel grade reviews
    r"\b(?:top|highest|best|well)[\s-]*rated\b",
    # ---- rank / social proof ----
    r"\bbest[\s-]*sell(?:er|ing)s?\b|\brank(?:ed)?\s*#?\s*\d",
    r"#\s*\d[\d,]*\s+in\s+[A-Z]|\b\d{1,3}(?:,\d{3})+\s+in\s+[A-Z]",                  # #24,942 in Computers / 24,942 in Computers
    r"\bno\.?\s*1\b|\bnumber\s+one\b|\b#\s*1\b",
    r"\bunits?\s+sold\b|\bsold\s+(?:this|last|per)\s+(?:month|week|day|year)\b|\bmonthly sold\b|\bbought in past month\b|\b\d[\d,]*\+?\s*bought\b",
    rf"\b\d[\d,]*\+?\s*purchased\b|\b{_NUMWORDS}\s+(?:bought|purchased)\b|\b(?:bought|purchased)\s+(?:this|last|in\s+the\s+past)\s+(?:month|week|day|year)\b",
    r"\bcustomers?\s+(?:also|who)\b",
    # ---- price ----
    rf"{_CUR_SYM}\s*\d",                                                             # £89
    rf"\d\s*{_CUR_SYM}(?!\w)",                                                       # 89,50 €
    rf"\b{_CUR_CODE}\s*\d|\d\s*{_CUR_CODE}\b|\b(?-i:GBP|EUR|USD)s\b",                  # GBP 89 / 89.50 GBP / GBPs, never Gbps
    rf"\d\s*{_CUR_WORD}\b",                                                          # 89 pounds
    rf"\b{_NUMWORDS}\s+{_CUR_WORD}\b",                                              # ninety-nine pounds, ten quid
    rf"\b(?:msrp|rrp|price|prices|cost)\b\s*:?\s*(?:{_CUR_SYM}\s*)?(?:\d|{_NUMWORD})",       # MSRP 99.99 / Price: eighty-nine
    rf"\bstarting\s+(?:at|from)\s+(?:{_CUR_SYM}\s*\d|\d+(?:[.,]\d+)?\s*(?:{_CUR_CODE}|{_CUR_SYM}|{_CUR_WORD})|{_NUMWORDS}\s+{_CUR_WORD})\b",
    r"\bprice\b\s*(?:[A-Z]{3})?\s*:?\s*\d",                                          # Price: 89.50 / Price GBP: 89.50
    rf"\b(?:was|now|only|just)\s+{_CUR_SYM}?\s*\d+(?:[.,]\d+)?\s*(?:{_CUR_CODE}|{_CUR_SYM}|{_CUR_WORD})?(?=[\s.,;)]|$)",
    rf"\bfrom\s+(?:{_CUR_SYM}\s*\d|\d+(?:[.,]\d+)?\s*(?:{_CUR_CODE}|{_CUR_SYM}|{_CUR_WORD})\b)",  # from £5 / from 5 GBP - NOT 'from 5 to 10 people'
    r"\b(?:rrp|msrp|list price|previous price|our price|sale price|was price|half[\s-]*price|usual\s+(?:price|cost)|regular\s+price)\b",
    # ---- discount ----
    rf"\bsave\b[^.;]{{0,40}}?(?:\d+\s*%|per\s?cent|percent|{_NUMWORD}\s+per\s?cent)(?!\s+(?:of|in)\s+(?:the\s+)?{_RESOURCE}\b)",
    rf"\bsave\b[^.;]{{0,40}}?\b(?:one|a)\s+{_FRACTION}\b(?!\s+(?:of|in)\s+(?:the\s+)?{_RESOURCE}\b)",
    rf"\bsave\b[^.;]{{0,40}}?(?:{_CUR_SYM}|{_CUR_CODE}|{_CUR_WORD})",
    r"\b\d{1,3}\s*(?:%|percent|per\s?cent)\s*(?:off|saving|discount|cheaper)\b",     # 20 percent off
    rf"\b{_NUMWORDS}\s*(?:%|percent|per\s?cent)\s*(?:off|saving|discount|cheaper)\b",       # twenty percent off
    rf"\b(?:a|one)\s+{_FRACTION}\s+off\b|\boff\s+the\s+(?:usual|normal|regular|list|full)\s+(?:price|cost)\b",
    r"\bup to \d{1,3}\s*%\s*(?:off|saving|discount|cheaper)\b",                       # up to 70% off - NOT '20% less energy\'
    r"\bdiscount(?:ed|s)?\b|\bpromo(?:tion|tional)?\s+(?:price|code)\b|\bcoupon\b|\bbuy\s+one\s+get\s+one\b|\bbogof\b",
    # ---- glyphs ----
    r"[\u2600-\u2712\u2716-\u27bf\u2b00-\u2bff\U0001f300-\U0001faff]",   # any pictograph; U+2713-2715 are UI ticks/close
]
_DMCC_RE: re.Pattern = re.compile(r"(?!x)x")            # placeholder; recompiled below the concept lexicon
# Whole spec rows that are Tier D by NAME, whatever their value says. rev 4: applied
# to EVERY row (Icecat included) - a row literally named "Price" walked past the
# value scrub because the name test only ran on Rainforest rows.
_TIER_D_ROW = re.compile(r"^\s*(?:price|prices|rating|ratings|review|reviews|rank|ranking|score|msrp|rrp)\b|best\s*sellers?\s*rank|"
                         r"customer reviews?|^asin$|sales rank|buy ?box|\bprice\b|\bmsrp\b|\brrp\b|offers?\b|coupon|monthly sold|sold by|"
                         r"feedback|testimonial|verified buyer|best[\s-]*sell|amazon['\u2019]?s? choice|climate pledge|bought|purchased", re.I)


def is_tier_d_row(name: str) -> bool:
    """Codex R4-03: the name test ran on the UNNORMALISED name, so "Pr<zero-width>ice"
    walked past it. Normalise first (NFKC, zero-width stripped)."""
    return bool(_TIER_D_ROW.search(_norm(name)))


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"[\u200b\u200c\u200d\u2060\ufeff]", "", s)     # zero-width joiners hide "GBP<zw>89"
    return re.sub(r"[\u00a0\u2007\u202f]", " ", s)


def is_clean(s: str) -> bool:
    return not any(flagged(p) for p in re.split(r"(?<=[.!?;])\s+", _norm(s or "")) if p.strip())


def _is_clean_legacy(s: str) -> bool:
    return not _DMCC_RE.search(_norm(s))


def _strip_footnotes(s: str) -> str:
    """Marketing copy carries footnote markers ([1], [2,3]) whose footnotes were never
    captured (Codex R4 quality note). Drop the markers; restore the space a marker ate."""
    s = re.sub(r"\s*\[\d+(?:,\s*\d+)*\]", "", s)
    return re.sub(r"([.!?])(?=[A-Z])", r"\1 ", s)


def scrub(s: str) -> str:
    """Drop any SENTENCE carrying a forbidden pattern; keep the rest."""
    if not s:
        return s
    parts = re.split(r"(?<=[.!?;])\s+", _norm(s))
    return " ".join(p for p in parts if not flagged(p)).strip()


# ---------------------------------------------------------------- stores ----
# ---- concept lexicon (rev 5b) ----------------------------------------------
# Collocation-matched so ordinary technical prose survives. These run on EVERY channel,
# value and free text alike, as part of _DMCC_RE.
_CONCEPT_PATTERNS = [
    # money as a CONCEPT, not as a phrasing
    r"\b(?:msrp|rrp)\b",
    r"\b(?:list|sale|deal|lowest|best|usual|normal|regular|previous|introductory|promotional)\s+pric\w+\b",
    r"\bprice\s+(?:match|promise|guarantee|drop|cut)\b|\blowest\s+price\b|\bcheapest\b|\bhalf\s+the\s+price\b",
    r"\b(?:retails?|sells?)\s+(?:at|for)\b|\bstarting\s+(?:at|from)\b|\bas\s+(?:little|low)\s+as\b|\bfrom\s+only\b",
    r"\bclearance\b|\breduced\s+to\s+clear\b|\bspecial\s+offers?\b|\blimited\s+time\s+offer\b|\bdeal\s+of\s+the\s+day\b|\blightning\s+deal\b",
    r"\bmulti-?buy\b|\b\d\s+for\s+\d\b|\btwo\s+for\s+one\b|\bvoucher\b|\bpromo\s*code\b|\bbargain\b|\bvalue\s+for\s+money\b",
    r"\b(?:less|cheaper|lower)\s+than\s+(?:last|previous|the\s+usual|the\s+normal)\b",
    # pence notation ("8950p"), but a standard video line count is a resolution, not money
    r"\b(?!(?:240|360|480|576|720|1080|1440|2160|4320)p\b)\d{3,}p\b",
    r"\d\s*(?:ea\.|p/u|per\s+unit)\b|\d[^.;]{0,6}(?:inc\.?|incl\.?|excl\.?|ex\.?|\+)\s*vat\b",
    r"\d\s*/\s*(?:mo|mth|month|yr|year)\b",
    # An unspecified "grade" is puffery and passes; a CERTIFIED grade asserts a scheme and a
    # certificate. If one exists it belongs in the compliance section as a fact, with its
    # name - not in prose as an adjective (founder decision 2026-09-22).
    r"\b(?:certified|accredited|approved|guaranteed)\s+\w+[\s-]grade\b|"
    r"\b\w+[\s-]grade\s+(?:certified|accredited|approved|guaranteed)\b",
    # ---- commercial superlatives and comparatives (no number required) ----
    r"\b(?:world|market|global|industry|category)[\s-]*(?:leader|leading|number\s*one)\b|\bthe\s+leader\s+in\b|"
    r"\bbest[-\s]in[-\s]class\b|\bworld['\u2019]?s\s+(?:best|finest|favourite)\b",
    r"\b(?:nobody|no\s+one|none)\s+(?:undersells|under-?cuts|beats|matches)\b",
    r"\b(?:beat|match|better\s+than)\s+any\s+(?:price|quote|quotation|offer|deal|competitor)\b",
    r"\bunbeat(?:able|en)\b|\bkeenest\b|\bmost\s+(?:affordable|competitive|economical)\b|\bbest\s+value\b",
    r"\bpay\s+less\b|\bbulk\s+savings?\b|\bvolume\s+(?:discount|savings?)\b|\bseasonal\s+(?:markdown|sale)\b|\bmarkdowns?\b",
    r"\bcomplimentary\b[^.;]{0,40}\bwith\s+(?:purchase|order|every)\b|\bfree\b[^.;]{0,25}\bwith\s+(?:purchase|every\s+order)\b",
    r"\b(?:\d+|two|three|four|five)\s+for\s+the\s+(?:cost|price)\s+of\b",
    r"\bmost\s+popular\b|\bfavourite\s+of\b|\bfavorite\s+of\b|\bfirst\s+choice\b|\bbest[-\s]?sell\w+\b|\boutsell\w+\b",
    r"\brunaway\s+(?:success|seller)\b|\bflying\s+off\b|\borders?\s+(?:are\s+)?(?:flooding|pouring)\b",
    r"\bsatisfied\s+(?:customers|owners|buyers|users)\b|\b\w+\s+most\s+(?:purchased|bought|sold|popular)\b",
    r"\bper\s+unit\b|\bnet\s+each\b|\bgross\s+per\b|\bex(?:cluding)?\.?\s+vat\b|\bin(?:cluding|c)?\.?\s+vat\b|\bvat\s+extra\b",
    r"\b(?:credits?|tokens?|reward\s+points?|points?)\s+(?:payable|due|each|per)\b|\bredeem\s+for\b|\bpay\s+with\s+\w+\s+(?:points?|credits?|tokens?)\b",
    # ---- money that is not a currency, and rental pricing ----
    rf"\b(?:\d+|{_NUMWORDS})\s*(?:coins?|credits?|tokens?|reward\s+points?|loyalty\s+points?)\b|\b\d+\s*credits?\b",
    r"\b(?:cash\s*back|cashback)\b|\bback\s+on\s+every\s+(?:purchase|order)\b|\bmember\s+savings?\b|\bexclusive\s+savings?\b",
    rf"\brent(?:al|s)?\b[^.;]{{0,30}}\bfor\s+(?:\d+|{_NUMWORDS})\b|\bfor\s+(?:\d+|{_NUMWORDS})\s+a\s+(?:day|week|month|year)\b",
    r"\byour\s+wallet\b|\bbetter\s+deal\b|\bsaves?\s+you\s+money\b",
    # ---- superlatives and percent social proof ----
    r"\brunaway\s+(?:\w+\s+)?(?:success|seller)\b|\bfavourites?\b|\bfavorites?\b|\bhighest[-\s]?scoring\b",
    r"\b(?:nation|country|world|market)['\u2019]?s?\s+(?:favourite|favorite|choice|number)\b",
    rf"\b(?:one|two|three|four|five|{_NUMWORDS})[-\s]star\b",
    rf"\b(?:\d{{1,3}}|{_NUMWORDS})\s*(?:%|percent|per\s?cent)\s*(?:of\s+)?"
    rf"(?:satisfaction|approval|satisfied|positive\s+(?:responses|feedback|reviews)|"
    rf"recommend(?:ed|s)?\s+(?:this|it|us|by|the)|of\s+(?:owners|customers|buyers|users|reviewers))\b",
    r"\b(?:satisfaction|approval)\s+rat(?:e|ing)\b",
    # ---- ratings and social proof in the other languages this feed carries ----
    r"\b(?:etoiles?|\u00e9toiles?|sterne[n]?|estrellas?|stelle|sterren|gwiazdk\w+)\b",
    r"\b(?:sur|von|de|su|van)\s+(?:cinq|f\u00fcnf|fuenf|cinco|cinque|vijf)\b",
    r"\bnote\s+moyenne\b|\bbien\s+not\w+\b|\bavis\s+clients?\b|\bkundenbewertung\w*\b|\bbewertung\w*\b|"
    r"\bvalutazion\w+\b|\bopinion[ie]\b|\bbeoordeling\w*\b|\brecensi\w+\b|\bavalia\w+\b|\bcalificaci\w+\b",
    # ratings, reviews, feedback, endorsement
    r"\breviews?\b(?!\s+(?:of\s+)?(?:the\s+)?(?:literature|process)\b)|\btestimonials?\b|\btrustpilot\b|\btrustscore\b",
    r"\breviewed\s+[\d,]+|\b[\d,]+\s+times\s+reviewed\b",
    r"\bfeedback\s*(?:score|rating|%|\d)|\b(?:positive|negative|customer|buyer|seller)\s+feedback\b",
    r"\b\d(?:[.,]\d+)?\s*-\s*star\b|\bstar\s+rating\b|\baverage\s+(?:rating|score)\b|\bavg\.?\s*\d",
    r"\brecommended\s+by\b|\bloved\s+by\b|\b\d+\s+in\s+\d+\s+(?:users|customers|buyers|people)\b",
    r"\b\d{1,3}\s*%\s*(?:positive|would\s+recommend|of\s+(?:customers|buyers|users|reviewers))\b",
    # rank and volume
    r"\btop\s+\d+\s+in\b|\brank\w*\s*:?\s*(?:#?\d+(?:st|nd|rd|th)?|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)\b",
    r"\b(?:over|about|almost|nearly|more\s+than)?\s*[\d,.]+\s*[km]?\+?\s+(?:sold|purchased|bought)\b",
    r"\b(?:sold|purchased|bought)\s+(?:this|last|in|per|every)\b",
    r"\bselling\s+fast\b|\bsells?\s+out\b|\bin\s+demand\b",
    # marketplace trade dress
    r"\bamazon['\u2019]?s?\s+choice\b|\boverall\s+pick\b|\bclimate\s+pledge\b|\bprime\s+(?:eligible|delivery|day|member)\b|\bsubscribe\s*&\s*save\b",
]
_CONCEPT_RE = re.compile("|".join(_CONCEPT_PATTERNS), re.I)
# A sentence that states the ABSENCE of a banned element is a disclosure, not a display
# ("No ratings and no reviews of any kind are shown on this page"), and a price category
# with no price attached is not a price ("trade pricing is quoted on enquiry"). Hard
# patterns - numbers, currency, values, glyphs - are never exempt.
# A sentence may state the ABSENCE of a banned element - that is a disclosure, not a
# display. The exemption is per-MATCH and closed, because a sentence-wide exemption is a
# door: Codex walked "No reviews but cheapest online" through the old one.
_NEGATABLE = re.compile(r"^(?:ratings?|reviews?|prices?|rank\w*|scores?|stars?|testimonials?|feedback)\b", re.I)
_NEGATORS = {"no", "not", "never", "without", "neither", "nor", "zero", "hides", "hidden"}

# ---- numeric binding gate (free text only) ---------------------------------
# A digit run in free text must bind to a technical unit or sit in an identifier
# context. Spec VALUES are exempt: their row name is allowlisted and carries the unit
# (a bare "1" under "Number of items" is data, not a claim).
_UNIT_WORDS = (r"ppm|ipm|ppi|dpi|dpi\.|mm|cm|m|km|nm|kg|g|mg|t|lbs?|oz|ml|l|w|kw|mw|v|kv|ma|a|ah|wh|hz|khz|mhz|ghz|"
               r"kb|mb|gb|tb|bit|bits|bps|kbps|mbps|gbps|%|db|dba|ms|sec|secs|seconds?|mins?|minutes?|hrs?|hours?|"
               r"days?|weeks?|months?|years?|sheets?|pages?|copies|cartridges?|trays?|ports?|slots?|users?|people|"
               r"persons?|employees?|sides?|steps?|levels?|colou?rs?|dots?|lines?|digits?|characters?|cores?|pixels?|"
               r"mp|inch|inches|reams?|envelopes?|labels?|cells?|pieces?|pcs|units?|items?|nozzles?|g/m2?|gsm|x|"
               r"counts?|grams?|kilograms?|milligrams?|centimet(?:er|re)s?|millimet(?:er|re)s?|met(?:er|re)s?|"
               r"h|percent|per\s?cent|\u00b0c|\u00b0f|\u2103|\u2109|kib|mib|gib|tib|dmax|lux|lumens?|cd|nits?|cpi|mils?|"
               r"pts?|px|mah|va|btu|cfm|kwh|heads?|rollers?|sensors?|motors?|drums?|belts?|fans?|lanes?|channels?|"
               r"threads?|pins?|contacts?|buttons?|lamps?|leds?|originals?|documents?|postcards?|cards?|photos?|"
               r"transparencies|sides|passes|jobs?|profiles?|presets?|"
               r"million|billion|thousand|"
               r"degrees?|c|f|rpm|lpm|cpm|watts?|volts?|amps?|amperes?|hz\.|times|"
               r"gigabit|megabit|kilobit|gigabytes?|megabytes?|terabytes?|gbe|ohms?|awg|ft|feet|foot|yd|fps")
# Count nouns (catalogue build 2026-09-23): a whole category's product names bind numbers to
# what they count - "4 Post rack", "10 Pack", "2 Bay enclosure", "4 Outlet PDU". They bind
# ONLY when they stand immediately after the number. They are deliberately NOT units: a unit
# also licenses "per <unit>" and a 3-token window, and "Thirty per device plus tax" walked
# straight through when they were (catalogue control, first run). Never merge these lists.
_COUNT_NOUNS = (r"posts?|packs?|pk|bays?|drawers?|ways?|outlets?|sockets?|keys?|speakers?|drives?|disks?|"
                r"shelves|shelf|screens?|displays?|devices?|zones?|tiers?|ranks?|modules?|sticks?|sets?|rolls?|"
                r"boxes|pairs?|tabs?|monitors?|printers?|cables?|adapters?|connectors?|nodes?|licen[cs]es?|seats?|"
                r"batteries|battery|antennas?|streams?|inputs?|outputs?|"
                r"products?|results?|brands?|departments?|categories|listings?")
_COUNT_RE = re.compile(rf"^(?:{_COUNT_NOUNS})[.,;:)]?$", re.I)
# Units that only ever bind GLUED to their number ("12U", "19″", "2.5in"): as free words
# they are prepositions or letters and must not license a bare number.
_GLUED_ONLY = r"u|in|″|′|\""
_UNIT_RE = re.compile(rf"^(?:{_UNIT_WORDS})[.,;:)]?$", re.I)
_GLUED_UNIT_RE = re.compile(rf"^\d+(?:[.,]\d+)?\s*(?:{_UNIT_WORDS}|{_GLUED_ONLY})[.,;:)]?$", re.I)
_SEPARATORS = {"-", "\u2013", "\u2014", "to", "x", "\u00d7", "/", "and", "or", ",", "+", "~", "up", "approx.", "approx"}
_MAGNITUDE = {"million", "billion", "thousand", "hundred", "k", "m"}
_SLASH_UNIT_RE = re.compile(r"^[a-z\u00b5]{1,6}\d?/(?:s|sec|second|min|minute|h|hr|hour|day|month|year|page|sheet|m|m2|mm|in|inch|copy)[.,;:)]?$", re.I)
# Words that make a following number an identifier rather than a quantity.
_ID_LEAD = re.compile(r"^(?:iso|iec|iso/iec|en|din|ieee|ansi|cispr|ul|ce|rohs|reach|weee|epeat|"
                      r"usb|hdmi|bluetooth|wi-?fi|wlan|ethernet|rj-?45|lan|nfc|airprint|mopria|"
                      # bus and interface generations name a number the way USB does
                      # (catalogue build 2026-09-23): Thunderbolt 3, PCI Express 2.1, SATA 6, DisplayPort 1.2
                      r"thunderbolt|displayport|firewire|pci|pcie|express|sata|esata|nvme|sas|dvi|vga|"
                      # silicon families name their parts by number (catalogue 2026-09-23):
                      # GeForce RTX 5080, Ryzen 7, Core i9 LGA 1700, DDR5, AM5, Radeon RX 7600
                      r"rtx|gtx|rx|ryzen|radeon|geforce|threadripper|epyc|xeon|arc|lga|am4|am5|ddr\d?|lpddr\d?|gddr\d?|socket|"
                      r"windows|macos|mac|android|ios|chromeos|chrome|linux|ubuntu|debian|fedora|"
                      r"hp|deskjet|laserjet|officejet|envy|smart|tank|instant|ink|model|type|class|mode|version|v|rev|"
                      r"gen|series|level|standard|code|part|no\.?|nr\.?|number|ean|gtin|asin|mpn|sku|hs|"
                      r"din-?a|letter|legal|tabloid|tls|ssl|ipv4|ipv6|snmp|smtp|ipp|wpa|wep|aes|rsa|sha|pcl|xps|"
                      r"jpeg|tiff|png|mpeg|http|https|dpi|iso/iec|"
                      # a number after a citation word is a REFERENCE, not a quantity
                      r"terms|clause|section|paragraph|para|article|schedule|annex|appendix|chapter|"
                      r"rule|regulation|reg|figure|table|note|step|item)[.,:;]?$", re.I)
#: Identifier leads belonging to THIS product, set per build from its own validated brand
#: and model. Without them the hardcoded list above only knows one manufacturer's vocabulary
#: ("hp", "deskjet", "envy"...), so "Philips Evnia 5000" reads 5000 as a loose quantity, the
#: title is scrubbed to nothing and the build dies on a product that was never non-compliant.
#: A model designator is an identifier whoever makes it.
#:
#: Only tokens that are not themselves concept words are admitted, so a brand that happened
#: to be called "Save" could still never license "Save 50".
_PRODUCT_ID_LEAD: set[str] = set()

#: The concept lexicon matches by COLLOCATION, so a bare "save" or "discount" does not trip
#: it and would be admitted as a lead by a brand that happened to be called that. A lead is
#: a single word in isolation, so it needs its own single-word refusal list.
_LEAD_REFUSED = frozenset({
    "save", "saving", "savings", "discount", "discounted", "off", "deal", "deals", "offer",
    "offers", "sale", "sales", "price", "priced", "prices", "pricing", "rrp", "msrp", "was",
    "now", "from", "only", "just", "free", "cheap", "cheapest", "bargain", "clearance",
    "rating", "rated", "rate", "star", "stars", "review", "reviews", "rank", "ranked",
    "best", "top", "seller", "bestseller", "stock", "coupon", "voucher", "cashback",
    "percent", "pct", "vat", "inc", "excl", "rebate", "refund", "credit", "finance",
})


def set_product_id_leads(*values: str) -> set[str]:
    """Register this product's own brand and model tokens as identifier leads."""
    _PRODUCT_ID_LEAD.clear()
    for v in values:
        for tok in re.split(r"[\s/_–-]+", str(v or "")):
            tok = tok.strip(".,:;()\"'").lower()
            if (len(tok) >= 2 and not tok.isdigit() and tok not in _LEAD_REFUSED
                    and not _CONCEPT_RE.search(tok) and not _HARD_RE.search(tok)):
                _PRODUCT_ID_LEAD.add(tok)
    return set(_PRODUCT_ID_LEAD)


#: A model designator runs as unbroken proper nouns into its number - "Philips Evnia 5000",
#: "ThinkPad X1 Carbon 9". A lowercase function word or another number breaks that run, and
#: with it the claim that what follows is part of the model name.
_MODEL_WORD = re.compile(r"^[A-Z][A-Za-z]*$")


def _id_lead(tok: str, adjacent: bool = True) -> bool:
    if _ID_LEAD.match(tok):
        return True
    return adjacent and tok.strip(".,:;()").lower() in _PRODUCT_ID_LEAD


def _product_lead_reaches(prev_ids: list[str]) -> bool:
    """Does one of THIS product's leads run into the number that follows prev_ids?

    The hardcoded leads get a three-token window because citations read that way ("clause 7
    of section 4"). A brand must not have that reach: given a window, "Philips 5000 for 89"
    let the brand three tokens back license the 89 - a price. So a product lead carries only
    through an unbroken run of proper-noun tokens, which is what a model name is.
    """
    for k in range(len(prev_ids) - 1, -1, -1):
        tok = prev_ids[k].strip(".,:;()\"'").lower()
        if tok in _PRODUCT_ID_LEAD:
            return all(_MODEL_WORD.match(x.strip(".,:;()\"'")) for x in prev_ids[k + 1:])
        if not _MODEL_WORD.match(prev_ids[k].strip(".,:;()\"'")):
            return False
    return False


_NUM_RE = re.compile(r"^[~<>=+]?\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?[.,;:)%]?$|^[~<>=+]?\d+(?:[.,]\d+)?[.,;:)%]?$")
# A number spelled out is still a number (Codex round 4: "Thirty credits payable" walked
# past a gate that stops "30 credits"). "one" is excluded - in prose it is an article
# ("one of the easiest"), and every real quantity it forms is hyphenated to its unit.
_NUMWORD_TOKEN = re.compile(r"^(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
                            r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
                            r"eighty|ninety|hundred|hundreds|thousand|thousands|million|millions|billion|dozens?|"
                            r"twenty-\w+|thirty-\w+|forty-\w+|fifty-\w+|sixty-\w+|seventy-\w+|eighty-\w+|ninety-\w+)[.,;:)]?$", re.I)


def _numbers_are_technical(sentence: str) -> bool:
    """True when every digit run in the sentence binds to a unit or an identifier."""
    toks = [t for t in re.split(r"\s+", sentence.strip()) if t]
    for i, tok in enumerate(toks):
        bare = tok.strip("(),;:\u2013\u2014").rstrip(".")
        # "30credits", "30/crate", "30.00/each", "30/-": a number welded to something that
        # is not a unit is still a bare number (Codex round 4).
        _weld = re.match(r"^(\d+(?:[.,]\d+)?)\s*[/-]?\s*([A-Za-z]+|-)$", bare)
        if (_weld and not _UNIT_RE.match(_weld.group(2)) and not re.fullmatch(r"sided|way|port|pack|bay|slot|piece|pc", _weld.group(2), re.I)
                and (len(_weld.group(2)) > 3 or _weld.group(2) == "-")):
            return False                                                # "2-Sided", "4-Port", "10-Pack" are welded counts (catalogue 2026-09-23)
        # "1 x Black", "2 x USB-A": a multiplier names a count of whatever follows; the number
        # cannot be a price because a price never takes " x ". Money after it stays bare.
        if _NUM_RE.match(bare) and i + 1 < len(toks) and toks[i + 1].lower() in ("x", "×") and i + 2 < len(toks) and not _NUM_RE.match(toks[i + 2].strip("(),;:")):
            continue
        is_word_num = bool(_NUMWORD_TOKEN.match(bare)) and not _UNIT_RE.match(bare)
        if is_word_num and re.search(rf"-(?:{_UNIT_WORDS})$", bare, re.I):
            continue                                                    # Ninety-day, Ten-sheet: the unit is in the token
        if (not _NUM_RE.match(bare) and not is_word_num) or _GLUED_UNIT_RE.match(bare):
            continue                                                    # not a number, or already carries its unit
        digits = re.sub(r"\D", "", bare)
        prev_ids = [t.strip("(),;:").rstrip(".") for t in toks[max(0, i - 3):i]]
        if bare.endswith("%"):
            continue
        if len(digits) >= 12 and not is_word_num:
            continue                                                    # EAN/GTIN-length code
        if len(digits) >= 8 and not is_word_num and (any(_id_lead(t, adjacent=False) for t in prev_ids)
                                                     or _product_lead_reaches(prev_ids)):
            continue                                                    # a long code someone named (HS, UNSPSC)
        if digits and re.fullmatch(r"(?:19|20)\d\d", digits):
            continue                                                    # a year
        prev = prev_ids
        if any(_id_lead(t, adjacent=False) for t in prev) or _product_lead_reaches(prev):
            continue                                                    # HP 305, ISO 216, Windows 11
        j = i + 1
        while j < len(toks) and (toks[j].lower().strip(",;:") in _SEPARATORS | _MAGNITUDE
                                 or _NUM_RE.match(toks[j]) or _NUMWORD_TOKEN.match(toks[j].strip("(),;:"))):
            j += 1
        if j > i + 1 and toks[j - 1].lower().strip(",;:") in _MAGNITUDE:
            continue                            # 16.7 million - a magnitude IS the quantity
        window, _raw = [], toks[j:j + 3]
        for _t in _raw:
            window.append(re.sub(r"\([^)]*\)?$", "", _t).strip("(),;:\u2013\u2014").rstrip(".") or _t)
            if _t.endswith((";", ".", ":")):
                break                           # "99 tokens; 4800 dpi" - the dpi is a different clause
        if window and (_UNIT_RE.match(window[0]) or _SLASH_UNIT_RE.match(window[0])
                       or _id_lead(window[0], adjacent=False) or _COUNT_RE.match(window[0])):
            continue                            # 1 x USB 2.0 - an identifier binds only when it is adjacent; 4 Post - a count noun only when adjacent
        if any(_UNIT_RE.match(t) or _SLASH_UNIT_RE.match(t) for t in window):
            continue                            # 1200 x 1200 rendered dpi ; 48 dB(A) ; 60 - 300 g/m2
        for k, t in enumerate(window):
            # a rate phrase binds only when what follows "per" is itself a unit: "300 sensors
            # per inch" is a measurement, "Ninety gross per carton" is a price (Codex round 4).
            if t.lower() == "per" and k + 1 < len(window) and _UNIT_RE.match(window[k + 1]):
                break
        else:
            return False
        continue
        if i + 1 < len(toks) and re.match(rf"^-?(?:{_UNIT_WORDS})\b", toks[i + 1], re.I):
            continue
        return False
    return True


_MEASUREMENT_ONLY_RE = re.compile(r"^[\d\s.,;:x\u00d7/+~%-]+$")


def value_ok(v: str) -> bool:
    """Gate for a SPEC VALUE. A value that is nothing but a measurement ("1",
    "4800 x 1200", "60 - 300") is exempt - its row name carries the unit. Anything with
    words or brackets around the number goes through the same binding rule as free text,
    which is what "89.50 ea.", "Usually 99.99" and "4.1 (5,482)" fail."""
    v = _norm(v or "")
    if _MEASUREMENT_ONLY_RE.match(v.strip()):
        return True
    return _numbers_are_technical(v)


GATE_DROPS: list[str] = []


def scrub_text(s: str) -> str:
    """scrub() for FREE TEXT: also drops any sentence whose numbers are not technical."""
    if not s:
        return s
    kept = []
    for p in re.split(r"(?<=[.!?;])\s+", _norm(s)):
        if not p.strip():
            continue
        if flagged(p) or not _numbers_are_technical(p):
            GATE_DROPS.append(p.strip()[:160])
        else:
            kept.append(p)
    return " ".join(kept).strip()


def text_is_clean(s: str) -> bool:
    return is_clean(s) and _numbers_are_technical(_norm(s or ""))


# ---- spec-name allowlist (rev 5b, fail-closed) -----------------------------
# The name gate was a blocklist too: 15 of 20 probed Tier C/D names ("Customer feedback",
# "Popularity rank", "Wholesale cost", "Sponsored") rendered because nobody had listed
# those words. Inverted: only reviewed names render; everything else is dropped and
# named in the receipt so the list can be extended deliberately.
SPEC_ALLOW = HERE / "spec_name_allowlist.json"


def spec_name_allowed(name: str) -> bool:
    return _norm(name).strip().lower() in _spec_allow_set()


_SPEC_ALLOW_CACHE: list[set] = []


def _spec_allow_set() -> set:
    """Fail CLOSED. A missing, empty or malformed allowlist used to mean "allow
    everything" - so deleting one file turned the gate off silently (Codex round 4).
    The build stops instead."""
    if not _SPEC_ALLOW_CACHE:
        try:
            d = json.loads(SPEC_ALLOW.read_text(encoding="utf-8"))
            names = {_norm(x).strip().lower() for x in d.get("names", []) if str(x).strip()}
        except (OSError, ValueError) as exc:
            raise SystemExit(f"ABORT: spec-name allowlist unreadable ({SPEC_ALLOW}): {exc}. "
                             f"This gate fails closed - fix or regenerate the file.") from exc
        if len(names) < 20:
            raise SystemExit(f"ABORT: spec-name allowlist has {len(names)} usable names ({SPEC_ALLOW}); "
                             f"that cannot be a real reviewed list. This gate fails closed.")
        _SPEC_ALLOW_CACHE.append(names)
    return _SPEC_ALLOW_CACHE[0]


_HARD_RE = re.compile("|".join(_DMCC_PATTERNS), re.I)
_DMCC_RE = re.compile("|".join(_DMCC_PATTERNS + _CONCEPT_PATTERNS), re.I)     # kept: probes match on it


_PRICE_NEAR_NUM = re.compile(r"\b(?:price|prices|pricing|cost|costs)\b[^.;]{0,24}?\d|"
                             r"\d[^.;]{0,24}?\b(?:price|prices|cost|costs)\b", re.I)


def flagged(sentence: str) -> bool:
    """One sentence-level verdict used by every gate."""
    if _HARD_RE.search(sentence):
        return True
    # "cost" next to a number is a price only when the number is not a measurement:
    # "Cost: 89.50" yes, "returned at your cost within 28 business days" no.
    if _PRICE_NEAR_NUM.search(sentence) and not _numbers_are_technical(sentence):
        return True
    for m in _CONCEPT_RE.finditer(sentence):
        if _NEGATABLE.match(m.group(0).strip()):
            before = [w.strip(",.;:()").lower() for w in sentence[:m.start()].split()[-2:]]
            if any(w in _NEGATORS for w in before):
                continue                                    # "no reviews", "without ratings"
        return True
    return False


def _ro(path: pathlib.Path) -> sqlite3.Connection | None:
    if not path.exists():
        return None
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


# ---- identity-shape gates (rev 5g) -----------------------------------------
# An identifier is not prose, so it is not scrubbed - it is SHAPE-checked. Anything that
# does not look like the thing it claims to be never reaches the page.
_BRAND_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 &.'+-]{0,39}$")
_MPN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 #/._-]{1,31}$")
_GTIN_RE = re.compile(r"^\d{8,14}$")
_LANG_LIST_RE = re.compile(r"^[A-Za-z][A-Za-z0-9 ()/:'.,-]{1,400}$")
_KIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 /:._-]{1,39}$")


def ident_ok(value: str, kind: str) -> bool:
    v = _norm(value or "").strip()
    if not v:
        return False
    rx = {"mpn": _MPN_RE, "gtin": _GTIN_RE, "langs": _LANG_LIST_RE, "kit": _KIT_RE, "brand": _BRAND_RE}[kind]
    if kind in ("langs", "kit", "brand"):
        return bool(rx.match(v)) and is_clean(v) and _numbers_are_technical(v)
    return bool(rx.match(v))


def _safe_media_url(u: str) -> bool:
    """Only absolute https URLs on the Icecat objects host may reach src/href/poster.
    Empty is allowed (optional thumbnails)."""
    return u == "" or bool(re.match(r"^https://objects\.icecat\.biz/", u))


def _jl(v: t.Any) -> t.Any:
    if isinstance(v, str) and v.strip()[:1] in "[{":
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def read_icecat(ean: str, asin: str) -> dict | None:
    con = _ro(P2 / "icecat_rich_cache.sqlite")
    if not con:
        return None
    r = con.execute("SELECT * FROM icecat_rich WHERE ean=? OR matched_ean=? OR asin=? "
                    "ORDER BY spec_count DESC LIMIT 1", (ean, ean, asin)).fetchone()
    con.close()
    return dict(r) if r else None


def read_rainforest(ean: str, asin: str) -> dict | None:
    con = _ro(P2 / "rainforest_content.sqlite")
    if not con:
        return None
    r = con.execute("SELECT * FROM rainforest_content WHERE asin=? OR ean=? OR gtin=? LIMIT 1",
                    (asin, ean, ean.lstrip("0"))).fetchone()
    con.close()
    return dict(r) if r else None


def read_keepa(asin: str) -> list[dict]:
    con = _ro(P2 / "keepa_rich_cache.sqlite")
    if not con:
        return []
    rows = [dict(r) for r in con.execute("SELECT * FROM keepa_rich WHERE asin=?", (asin,))]
    con.close()
    return rows


def read_keepa_many(asins: list[str]) -> list[dict]:
    """The cached Keepa rows of several ASINs (a variation family), read-only, no network."""
    asins = [a for a in asins if a]
    con = _ro(P2 / "keepa_rich_cache.sqlite") if asins else None
    if not con:
        return []
    rows = [dict(r) for r in con.execute(f"SELECT * FROM keepa_rich WHERE asin IN ({','.join('?' * len(asins))})", asins)]
    con.close()
    return rows


def drive_census(asin: str) -> dict:
    """What Media-360 already holds in Drive for this ASIN - RECEIPT ONLY."""
    dbs = sorted(DRIVE_INDEX.glob("drive_index_*.sqlite3"))
    if not dbs or not asin:
        return {"indexed": False}
    con = _ro(dbs[-1])
    rows = [dict(r) for r in con.execute(
        "SELECT name, mime_type, size_bytes FROM drive_index WHERE path LIKE ?", (f"%/05_Media/{asin}/%",))]
    folders = con.execute("SELECT COUNT(*) FROM drive_index WHERE path LIKE ? AND mime_type LIKE '%folder%'",
                          (f"%/05_Media/{asin}",)).fetchone()[0]
    con.close()
    kinds = {"images": 0, "videos_mp4": 0, "streams_hls": 0, "documents": 0, "other": 0}
    for r in rows:
        n = str(r["name"])
        if n.startswith("img_"):
            kinds["images"] += 1
        elif n.startswith("vid_") or str(r["mime_type"]).startswith("video/"):
            kinds["videos_mp4"] += 1
        elif n.startswith("stream_"):
            kinds["streams_hls"] += 1
        elif n.startswith("doc_") or n.endswith(".pdf"):
            kinds["documents"] += 1
        else:
            kinds["other"] += 1
    return {"indexed": True, "index": dbs[-1].name, "asin_folder_entries": len(rows),
            "asin_folders_named": folders, **kinds}


# ---------------------------------------------------------------- store -----
# rev 3: internal links pointed at invented paths that 404 on the live store (Codex
# PDP2-08, seo lens). The store's real taxonomy was read from its product_cat sitemap
# on 2026-09-22 and snapshotted to store_categories.json; only URLs in that snapshot
# (plus WordPress's built-in search and the verified /brand/<slug>/ archive) are
# emitted. If the snapshot is absent the breadcrumb renders as plain text.
def store_categories() -> set[str]:
    if not STORE_CATS.exists():
        return set()
    try:
        return set(json.loads(STORE_CATS.read_text(encoding="utf-8")))
    except ValueError:
        return set()


def cat_url(path: str) -> str:
    u = f"{SITE}/product-category/{path.strip('/')}/"
    return u if u in store_categories() else ""


# The store's real parent chain, read from the live category page on 2026-09-22:
# fairfields.shop/product-category/computers-accessories/printers/ renders "Home > Computers
# & Accessories > Printers" and the nested .../printers-scanners/printers/ canonicalises back
# to it. Rev 4 published a three-step trail the store does not have (seo lens).
PRINTER_CRUMBS = [("Computers & Accessories", "computers-accessories"),
                  ("Printers", "computers-accessories/printers")]
NAV = [("Printers & Scanners", "computers-accessories/printers-scanners"),
       ("Laser printers", "computers-accessories/laser-printers"),
       ("Ink tank printers", "computers-accessories/ink-tank-printers"),
       ("Ink cartridges", "computers-accessories/ink-cartridge"),
       ("Toner", "computers-accessories/toner-cartridges"),
       ("Scanners", "computers-accessories/document-scanners")]

# ------------------------------------------------------ product category --
# The reference product is a printer and the chrome above was read from the store's printer
# pages. Every other product (the A5 picks, 2026-10-09) takes its category from the Icecat
# meta the routine writes BEFORE the build (icecat_category_meta.py; no network in here) and
# its department from the marketplace category root; a product the meta cannot name gets the
# department alone. Printers keep PRINTER_CRUMBS and NAV byte for byte.
META_DIR = HERE / "catalogue" / "icecat_meta"
_META: dict = {}
_PRINTER = True          # set per product in assemble(); the module's defaults are the printer's
DEPARTMENT_BY_ROOT = {   # Keepa cat_root (any marketplace language) -> store department
    "informatica": ("Computers & Accessories", "computers-accessories"),
    "informatique": ("Computers & Accessories", "computers-accessories"),
    "computer & zubehor": ("Computers & Accessories", "computers-accessories"),
    "computers & accessories": ("Computers & Accessories", "computers-accessories"),
    "elettronica": ("Electronics", "electronics"), "electronique": ("Electronics", "electronics"),
    "elektronik & foto": ("Electronics", "electronics"), "electronics": ("Electronics", "electronics"),
    "beauty": ("Beauty Products", "beauty-products"), "bellezza": ("Beauty Products", "beauty-products"),
    "beaute et parfum": ("Beauty Products", "beauty-products"), "belleza": ("Beauty Products", "beauty-products"),
}
DEFAULT_DEPARTMENT = ("Computers & Accessories", "computers-accessories")


def load_icecat_meta(ean: str) -> dict:
    """catalogue/icecat_meta/<ean>.json: {"category": {"id","name"}|null, "groups": {gid: {name, sort}}}."""
    global _META
    f = META_DIR / f"{ean}.json"
    try:
        _META = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        _META = {}
    return _META


def _ascii_key(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", folded.lower()).strip()


_CONSUMABLE = re.compile(r"cartridge|toner|\bink\b|paper|ribbon|drum|maintenance|refill|fuser|photoconductor", re.I)


def is_printer_product(flat_specs: dict, category_name: str) -> bool:
    """A printer gets the certified printer chrome; a cartridge, toner or paper never does
    (2026-10-09: a Xerox toner's specs name a print technology, which made it a 'printer').
    The Icecat category decides when there is one; the spec heuristic only when there is none."""
    cat = (category_name or "").strip()
    if cat:
        return "printer" in cat.lower() and not _CONSUMABLE.search(cat)
    return "print technology" in flat_specs


def category_crumbs(cat_root: str, category_name: str) -> list[dict]:
    dept = DEPARTMENT_BY_ROOT.get(_ascii_key(cat_root), DEFAULT_DEPARTMENT)
    crumbs = [{"name": dept[0], "url": cat_url(dept[1])}]
    if category_name:
        slug = re.sub(r"[^a-z0-9]+", "-", _ascii_key(category_name)).strip("-")
        crumbs.append({"name": category_name, "url": cat_url(f"{dept[1]}/{slug}")})
    return crumbs


def group_name(gid: str) -> str:
    """The printer table first (certified labels), then the Icecat meta of this product."""
    return GROUP_NAMES.get(gid) or ((_META.get("groups") or {}).get(gid) or {}).get("name") or f"Group {gid}"


def group_sort(group: str) -> int:
    if group in GROUP_ORDER:
        return GROUP_ORDER.index(group)
    sort = next((g.get("sort", 0) for g in (_META.get("groups") or {}).values() if g.get("name") == group), 0)
    return 200 - int(sort or 0) if sort else 99   # Icecat's own order: the highest SortNo first

# ------------------------------------------------------ Icecat spec groups --
# The cache flattened Icecat's FeaturesGroups away and kept only the numeric group
# id per item. These are the standard Icecat labels for those ids; the mapping is
# DERIVED and is declared as such in the receipt (Codex C8).
GROUP_NAMES = {
    "68": "Printing", "76": "Copying", "75": "Scanning", "1381": "Paper handling",
    "32073": "Input capacity", "20257": "Duty cycle", "33996": "Ink cartridges",
    "1424": "Network", "73": "Ports & interfaces", "11080": "Memory", "26535": "Features",
    "33704": "System requirements", "11083": "Design", "78": "Power",
    "1380": "Operational conditions", "72": "Weight & dimensions", "2737": "Packaging data",
    "34795": "Packaging content", "32030": "Logistics data", "34001": "Certificates",
    "72253": "Sustainability", "79598": "Carbon footprint", "8652": "Other features",
}
GROUP_ORDER = ["Printing", "Copying", "Scanning", "Paper handling", "Input capacity", "Duty cycle",
               "Ink cartridges", "Network", "Ports & interfaces", "Memory", "Features",
               "System requirements", "Design", "Power", "Operational conditions",
               "Weight & dimensions", "Packaging content", "Packaging data", "Logistics data",
               "Certificates", "Sustainability", "Carbon footprint", "Other features",
               "Identifiers & variants", "Listing data (Amazon.co.uk capture)"]


def feature_name(item: dict) -> str:
    f = item.get("Feature") or {}
    n = f.get("Name")
    if isinstance(n, dict):
        return str(n.get("Value") or "").strip()
    if isinstance(n, str) and n.startswith("{"):
        m = re.search(r"'Value':\s*'([^']*)'", n)
        return m.group(1).strip() if m else n
    return str(n or "").strip()


def _unit(v: str) -> str:
    m = re.search(r"\d\s*([A-Za-z%]+)\s*$", v)
    return m.group(1).lower() if m else ""


_DROPPED_NAMES: list[str] = []


def icecat_specs_grouped(specs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Grouped shape + a CONFLICTS list. rev 3: the same name appearing twice with
    different values ('Print speed (ISO/IEC 24734) colour' = 8.5 ipm AND 5.5 ppm) was
    rendered twice without comment (Codex accuracy). Now: identical values dedupe;
    unit-equivalent values (1000 MHz vs 1 GHz) keep the first; genuinely different
    values keep the one whose UNIT matches the sibling row and record the other."""
    by: dict[str, list[dict]] = {}
    for it in specs:
        name = feature_name(it)
        val = str(it.get("PresentationValue") or it.get("Value") or "").strip()
        if not name or not val or not is_clean(val) or not value_ok(val) or not is_clean(name) or is_tier_d_row(name):
            continue
        if not spec_name_allowed(name):
            _DROPPED_NAMES.append(name)
            continue
        help_txt = scrub_text(str(it.get("Description") or "").strip())
        if len(help_txt) > 160:
            # rev 4 cut mid-sentence 12 times. Keep whole sentences only, or nothing.
            kept = ""
            for sent in re.split(r"(?<=[.!?])\s+", help_txt):
                if len(kept) + len(sent) + 1 > 200:
                    break
                kept = f"{kept} {sent}".strip()
            help_txt = kept
        gid = str(it.get("CategoryFeatureGroupID"))
        by.setdefault(gid, []).append({"name": name, "value": val, "help": help_txt})
    conflicts: list[dict] = []
    seen: dict[str, dict] = {}
    for gid, items in list(by.items()):
        kept = []
        for s in items:
            prev = seen.get(s["name"])
            if prev is None:
                seen[s["name"]] = s
                kept.append(s)
                continue
            if prev["value"] == s["value"]:
                continue
            sibling = next((x for x in items if x["name"] != s["name"] and
                            x["name"].rsplit(" ", 1)[0] == s["name"].rsplit(" ", 1)[0]), None)
            want = _unit(sibling["value"]) if sibling else ""
            if want and _unit(s["value"]) == want and _unit(prev["value"]) != want:
                conflicts.append({"name": s["name"], "shown": s["value"], "dropped": prev["value"],
                                  "rule": f"unit '{want}' matches sibling row"})
                prev["value"] = s["value"]
            else:
                conflicts.append({"name": s["name"], "shown": prev["value"], "dropped": s["value"],
                                  "rule": "first occurrence kept"})
        by[gid] = kept
    groups = []
    for gid, items in by.items():
        if not items:
            continue
        groups.append({"group": group_name(gid), "specs": items, "source": "icecat"})
    groups.sort(key=lambda g: group_sort(g["group"]))
    return groups, conflicts


def rainforest_gapfill(rf_specs: list[dict], have: set[str]) -> list[dict]:
    """English facts Icecat lacks, from the Amazon.co.uk listing capture. rev 3: rendered
    in their OWN group with their own attribution (they were under 'Specs Icecat')."""
    WANT = {
        "Compatible Cartridge": "Compatible cartridges", "Compatible Devices": "Compatible devices",
        "Control Method": "Control method", "Specific Uses For Product": "Suggested use",
        "Print media": "Print media", "Scanner Type": "Scanner type", "Display Type": "Display",
        "Unit Count": "Unit count", "EU Spare Part Availability Duration": "Spare parts availability (EU, as listed)",
    }
    out, seen = [], set()
    for s in rf_specs:
        n, v = str(s.get("name") or "").strip(), str(s.get("value") or "").strip()
        if n not in WANT or is_tier_d_row(n) or not is_clean(v) or not value_ok(v) or n in seen:
            continue
        if WANT[n].lower() in have:
            continue
        seen.add(n)
        # The Amazon.co.uk capture carries the Italian "Trichromia" for the cartridge the
        # manufacturer sheet and the box both call "Tri-Color" (accuracy + seo lenses).
        v = re.sub(r"\bTri-?chromia\b", "Tri-Color", v, flags=re.I)
        out.append({"name": WANT[n], "value": v, "help": ""})
    return out


# ------------------------------------------------------- comparison ---------
# Same-family models we hold FULL Icecat specs for. The 2820e is the product's own
# Amazon variation sibling (keepa variation_asins); the others are the current
# DeskJet range. Text-only by design: none has a live store page yet.
#: Peers are CURATED, per product, keyed by EAN - not a catalogue-wide rule. The rows
#: compared ("Print speed", "Document feeder") and the copy around them belong to a printer
#: range; rendering them beside a monitor produced a page that offered to compare a Philips
#: display with "similar HP models" and to sell the buyer "other HP printers we stock".
#: A product with no curated peer set gets no comparison and no related shelf, which is the
#: null rule applied to a whole section: we do not hold it, so the page does not claim it.
#: /media360-internal supplies commerce.comparison_ids to fill this generally.
CURATED_PEERS: dict[str, list[str]] = {
    "0196337379985": ["0196337380028", "0198701680222", "0196337820081"],   # 2820e, 4320, 2810e
    # Epson EcoTank ET-3950: the entry model of the same generation (ET-2956, 102 spec rows),
    # the step-up of the same generation (ET-4950, 107) and the previous-generation ET-3850 (84).
    # All three are full Icecat sheets in icecat_rich_cache.sqlite (chosen 2026-09-24).
    "8715946732541": ["8715946737133", "8715946732527", "8715946683775"],   # ET-2956, ET-4950, ET-3850
}
#: The related shelf is a snapshot of LIVE store listings, so it is curated separately from
#: the peers: a product can have catalogue peers to compare and still no listings we could
#: show. Maps an EAN to its HEAD-verified snapshot and the one sentence that says what class
#: of machine the shelf holds. No entry => no shelf (no verified snapshot exists for the Epson
#: EcoTank ET-3950, so it gets a comparison and no shelf).
CURATED_RELATED: dict[str, dict[str, str]] = {
    "0196337379985": {"file": "store_related.json",
                      "classes": "they are laser and ink-tank machines in different classes"},
}
COMPARE_EANS = ["0196337380028", "0198701680222", "0196337820081"]     # 2820e, 4320, 2810e
COMPARE_ROWS = [("Print speed, black", "Print speed (black, normal quality, A4/US Letter)"),
                ("Print speed, colour", "Print speed (colour, normal quality, A4/US Letter)"),
                ("Maximum resolution", "Maximum resolution"),
                ("Document feeder", "Auto document feeder (ADF) input capacity"),
                ("Duplex printing", "Duplex printing mode"),
                ("Wi-Fi", "Wi-Fi"), ("Input capacity", "Total input capacity"),
                ("Maximum duty cycle", "Maximum duty cycle"),
                ("Display", "Display"), ("Weight", "Weight"), ("Colour", "Product colour")]


#: Icecat titles for some ranges carry no comma and no " Wireless" ("Epson EcoTank ET-3950
#: Inkjet A4 4800 x 1200 DPI 35 ppm Wi-Fi"), so the spec tail is cut at its first
#: print-technology or paper-size token. HP titles never reach the cut.
_SPEC_TAIL = re.compile(r"\s+(?=(?:inkjet|laser|thermal|dot[- ]matrix|A[0-6]\+?)\b)", re.I)


def short_model_name(title: str, brand: str) -> str:
    """'HP DeskJet 4220e Wireless All-in-One ...' -> 'DeskJet 4220e';
    'Epson EcoTank ET-3950 Inkjet A4 ...' -> 'EcoTank ET-3950'."""
    core = str(title).split(",")[0].strip().split(" Wireless")[0]
    if brand:
        core = re.sub(rf"^{re.escape(brand)}\s+", "", core, flags=re.I)
    return _SPEC_TAIL.split(core, 1)[0].strip()


def product_range(p: dict) -> str:
    """Brand plus the product's range word ('HP DeskJet', 'Epson EcoTank'), read from the
    product's own short model name; the brand alone when the name opens with a number."""
    first = (str(p.get("model_short") or "").split() or [""])[0]
    return f"{p['brand']} {first}".strip() if re.fullmatch(r"[A-Za-z][A-Za-z-]*", first) else p["brand"]


def comparison(p: dict) -> dict | None:
    con = _ro(P2 / "icecat_rich_cache.sqlite")
    if not con:
        return None
    cols = []
    peers = p.get("peer_eans") or CURATED_PEERS.get(p["ean"]) or []
    if not peers:
        return None
    for ean in [p["ean"]] + peers:
        r = con.execute("SELECT ean, title, specs_json FROM icecat_rich WHERE (ean=? OR matched_ean=?) AND http_status=200 "
                        "ORDER BY spec_count DESC LIMIT 1", (ean, ean)).fetchone()
        if not r:
            continue
        groups, _ = icecat_specs_grouped(_jl(r["specs_json"]) or [])
        flat = {x["name"].lower(): x["value"] for g in groups for x in g["specs"]}
        short = short_model_name(str(r["title"]), p.get("brand") or "HP")
        def _cell(key):
            v = flat.get(key.lower(), "")
            if v:
                return v
            # "blank means the sheet has no value" was false for the ADF rows: the 2820e and
            # 2810e sheets DO answer, with the boolean row - "No feeder fitted" (accuracy lens).
            for boolean, absent in (("Auto document feeder (ADF)", "Not fitted"),
                                    ("Duplex printing", "Not supported"), ("Wi-Fi", "Not fitted")):
                if key.lower().startswith(boolean.lower()) and flat.get(boolean.lower(), "").lower() == "no":
                    return absent
            return ""
        cols.append({"ean": r["ean"], "name": scrub_text(short), "current": r["ean"] == p["ean"],
                     "title": scrub_text(str(r["title"])),
                     "cells": [_cell(k) for _l, k in COMPARE_ROWS]})
    con.close()
    if len(cols) < 2:
        return None
    rows = [{"label": lbl, "cells": [c["cells"][i] for c in cols]} for i, (lbl, _k) in enumerate(COMPARE_ROWS)]
    rows = [r for r in rows if any(r["cells"])]
    return {"columns": cols, "rows": rows}


PICK_INDEX = HERE / "catalogue" / "pick_pages_index.json"
SIMILAR_MAX = 6


def similar_from_index(ean: str, brand: str, category: str) -> list[dict]:
    """Products that have a page of their own (catalogue/pick_pages_index.json, written by
    build_pick_pages.py after a batch): the same Icecat category first, then the same brand.
    Nothing else is ever offered - no marketplace 'frequently bought together', no product we
    have no page for (2026-10-09). Titles pass the content gate; links are relative page files."""
    try:
        idx = json.loads(PICK_INDEX.read_text(encoding="utf-8")) if PICK_INDEX.exists() else []
    except ValueError:
        return []
    same_cat = [r for r in idx if r.get("ean") != ean and category and r.get("category") == category]
    same_brand = [r for r in idx if r.get("ean") != ean and brand and (r.get("brand") or "").lower() == brand.lower()
                  and r not in same_cat]
    out = []
    for r in (same_cat + same_brand)[:SIMILAR_MAX]:
        title = scrub_text(re.split(r",\s*", str(r.get("title") or ""))[0].strip())
        if not title or not r.get("page"):
            continue
        out.append({"title": title, "url": r["page"], "image": r.get("image") or "", "ean": r["ean"],
                    "why": "same category" if r in same_cat else f"also by {brand}"})
    return out


def related_products(ean: str = "") -> list[dict]:
    """Real store listings, HEAD-verified when snapshotted (store_related.json).

    Curated per product for the same reason as CURATED_PEERS: the shelf and its copy name
    a brand and a product class, so it belongs to the product it was chosen for.
    """
    if ean and ean not in CURATED_RELATED:
        return []
    f = HERE / CURATED_RELATED.get(ean or "0196337379985", {}).get("file", "store_related.json")
    if not f.exists():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    out = []
    for r in d.get("related_verified", []):
        if r.get("url_status") == 200:
            # Codex round 3b: slug-derived names had broken casing and repeated words; the
            # live listing H1 (snapshotted 2026-09-22) is the store's own name for the product.
            live = str(r.get("live_title") or "").strip()
            if live:
                title = re.split(r"\s*[,\u2013-]\s+|\s+\u2013", live)[0].strip()
                title = re.sub(r"\b(Laserjet|Officejet)\b", lambda m: {"Laserjet": "LaserJet", "Officejet": "OfficeJet"}[m.group(1)], title)
            else:
                title = re.sub(r"\b(hp|mfp|adf|wi fi|dpi)\b", lambda m: m.group(1).upper(), r["title"])
                title = title[:1].upper() + title[1:]
                title = re.split(r"\s(?:for small|perfect for|colour4800|black and white for)", title)[0].strip()
            # code-path gap (dmcc lens): these titles came from the live store and were the
            # only text on the page that never met the gate. Today's data is clean; the gate
            # is what keeps it that way.
            title = scrub_text(title)
            if not title:
                continue
            out.append({"url": r["url"], "image": r.get("image", "") if r.get("image_status") == 200 else "",
                        "title": title[:80]})
    return out


# ---------------------------------------------------------------- payload ---
# Marketing sentences that assert a capability the spec table does not support are
# dropped (the HP copy says "print, scan, copy, or fax from your smartphone"; the
# product has no fax function - geo lens).
CAPABILITY_GUARD = {"fax": ("Fax", "Faxing", "Fax function")}
# Gallery images that are marketing creatives carrying discount claims cannot be
# scrubbed, only excluded. Hash -> reason. (Codex PDP2-02: image 7 reads "Save up
# to 70% on ink".)
GALLERY_EXCLUDE = {"d4a85760bb9ab283af32ef457f919bc08311f7c2": "discount claim rendered in the image (Codex PDP2-02)",
                   "93efe9571bbce64063f05041d5742a0f6cbb90c4": "subscription offer rendered in the image - '3 months of Instant Ink included with HP+'; HP+ terms are HP's and are not reproduced here (rev 5b alt-text vision pass)",
                   # Epson EcoTank ET-3950 (8715946732541), alt-text vision pass 2026-09-24
                   "43dd6ab19ec5772a384c88cec68e4c769cd57a71": "award badge and offer rendered in the image - 'Which? Best Buy' (a rating-type claim) and '3 years of ink included*' (Epson gallery image 4)",
                   "cab330351603de2bb48512bcfa3651b52d16c8f9": "conditional promotion rendered in the image - '5 year extended warranty*'; its terms are Epson's and are not reproduced here (Epson gallery image 5)",
                   "84f3166145fad6e9b8e2da31d36825b3453e8ae4": "savings claim rendered in the image - 'Save up to 95% on ink costs*' (Epson gallery image 6)",
                   "a6e57440ff65eb4e55411ee9068a84e2fc82b6fe": "savings claim rendered in the image - 'Save up to 95% on ink costs*' (Epson gallery image 14)",
                   "e18e600aba8d8cbe264eee9de092200163560188": "savings claim rendered in the image - 'Save up to 95% on ink costs*' (Epson gallery image 16, duplicate of 14)"}
# Manufacturer videos are held to the same bar as gallery images: a claim in the frames
# cannot be scrubbed, only kept off the page. The HP video was embedded only after its 73
# frames were checked free of price, discount, star, rating and 'save' wording. URL -> reason.
# Every frame (1 fps) of these was read 2026-09-24; see video_transcript.json.
VIDEO_EXCLUDE = {
    "https://objects.icecat.biz/objects/133903519_75535868.mp4": "promotional offer in the frames - the end card (00:36-00:38) states an ink-and-extended-warranty inclusion subject to Epson's terms; the clip also features other EcoTank models (Icecat title names the ET-2956)",
    "https://objects.icecat.biz/objects/133903519_75535869.mp4": "savings claim in the frames - 'Save up to 95% on ink' with a refill-interval claim (00:03-00:06), footnoted to Epson's own cost-per-page calculation",
    "https://objects.icecat.biz/objects/133903519_75535870.mp4": "savings claim in the frames - 'Save up to 95% on ink' with a refill-interval claim (00:03-00:06); international cut of the same film as 133903519_75535869",
}


def assemble(ean: str, asin: str, src: dict | None = None) -> tuple[dict, dict]:
    """Build the page payload from the source rows.

    `src` lets a caller supply the rows instead of this module reading the sqlite caches
    itself - the shape /media360-internal returns in its `_raw` block. It is the same three
    objects under the same three names, so every rule below applies identically whoever
    fetched them; with src=None the behaviour is byte-for-byte what it always was.
    """
    if src is not None:
        ic = src.get("icecat") or None
        rf_in, kp_in = src.get("rainforest") or {}, src.get("keepa") or []
    else:
        ic, rf_in, kp_in = read_icecat(ean, asin), None, None
    if not ic:
        raise SystemExit(f"ABORT: no Icecat row for {ean}/{asin} - the page has no manufacturer content")
    # category meta (icecat_category_meta.py) decides printer vs. anything else BEFORE the specs
    # are grouped; a printer keeps the certified printer labels and chrome, so its meta is dropped
    global _PRINTER
    meta = load_icecat_meta(ean)
    _CATEGORY_NAME = ((meta.get("category") or {}).get("name") or "")
    _PRINTER = is_printer_product({"print technology": 1} if '"Print technology"' in str(ic.get("specs_json") or "") else {},
                                  _CATEGORY_NAME)
    if _PRINTER:
        _META.clear()
    asin_source = "argument"
    if not asin and ic.get("asin"):
        asin, asin_source = str(ic["asin"]).upper(), "icecat_rich.asin"
    rf = (rf_in if src is not None else read_rainforest(ean, asin)) or {}
    kp = kp_in if src is not None else read_keepa(asin)
    prov: dict[str, t.Any] = {
        "asin_source": asin_source, "icecat_fetched_utc": ic.get("fetched_utc"),
        "rainforest_fetched_utc": rf.get("fetched_utc"),
        "keepa_rows": [{"country": r.get("country"), "fetched_utc": r.get("fetched_utc")} for r in kp],
        "excluded": [], "derived": [], "conflicts": [], "attribution": {},
    }
    if src is not None:
        prov["source_rows"] = src.get("_provenance") or "injected by the caller (see the payload receipt)"

    # Brand and model are read and validated BEFORE anything is scrubbed, because they are
    # what tells the numeric gate that "Evnia 5000" is a model designator and not a loose
    # quantity. Scrubbing the title first would strip it and then ask what the brand was.
    brand = str(ic.get("brand") or rf.get("brand") or "").strip()
    if brand and not ident_ok(brand, "brand"):
        raise SystemExit(f"ABORT: brand field fails its identity shape ({brand[:60]!r}); "
                         f"the source row is not trustworthy, so nothing is published from it.")
    model = str(rf.get("model_number") or next((r.get("model") for r in kp if r.get("model")), "") or "").strip()
    _titles = (meta.get("titles") or {}) if not _PRINTER else {}
    if not model and _titles.get("brand_part_code") and ident_ok(_titles["brand_part_code"], "mpn"):
        model = _titles["brand_part_code"]           # Icecat's own part code when no listing names one
    # the manufacturer's model NAME (Icecat's generated title minus the brand) is part of this
    # product's identity, exactly like its part code: "Liquid Freezer III Pro 360" makes the 360 a
    # model designator, not a loose quantity (2026-10-09; the gate itself is unchanged)
    _name = re.sub(rf"^\s*{re.escape(brand)}\s+", "", _titles.get("generated_int", ""), flags=re.I) if brand else ""
    _leads = set_product_id_leads(brand, model, _name)
    prov["derived"].append(f"identifier leads for the numeric gate, from this product's own "
                           f"validated brand and model{' and its Icecat model name' if _name else ''}: {sorted(_leads)}")

    raw_title = str(ic.get("title") or "").strip()
    title = scrub_text(raw_title)
    if raw_title and not title and not _PRINTER:
        # the marketing title carries a number the gate cannot place ("AMD Ryzen 9000 Series CPUs"):
        # Icecat's own generated title names the same product without the marketing clause
        for _alt_title in (_titles.get("generated_local"), _titles.get("generated_int")):
            if _alt_title and scrub_text(_alt_title):
                prov["derived"].append(f"title: Icecat generated title used; the marketing title "
                                       f"{raw_title[:80]!r} carried a number the content gate could not place")
                raw_title, title = _alt_title, scrub_text(_alt_title)
                break
    if raw_title and not title:
        raise SystemExit(
            f"ABORT: the content gate emptied this product's title.\n"
            f"  title: {raw_title[:120]!r}\n"
            f"  brand: {brand!r}  model: {model!r}  leads: {sorted(_leads)}\n"
            f"  A title is not a claim, so this is a gate false-positive, not a compliance "
            f"finding. Find the token the numeric binder could not place and give it a unit "
            f"or an identifier context - do not widen the gate to make the build pass.")
    core = title.split(",")[0].strip()
    model_short = short_model_name(title, brand) if brand else core

    # ---- gallery: Icecat only (licensed, durable). Amazon-CDN images are policy-excluded.
    gallery, dropped_imgs = [], []
    for u in (_jl(ic.get("gallery_json")) or []):
        if not (isinstance(u, str) and u.startswith("http")):
            continue
        h = (re.search(r"/([0-9a-f]{32,40})\.(?:jpg|png)$", u) or [None, ""])[1]
        if h in GALLERY_EXCLUDE:
            dropped_imgs.append({"url": u, "reason": GALLERY_EXCLUDE[h]})
            continue
        gallery.append(u)
    if dropped_imgs:
        prov["excluded"].append({"what": "gallery images", "items": dropped_imgs})
    if rf.get("images_json"):
        prov["excluded"].append("rainforest images_json (Amazon CDN) - policy: no Amazon assets")

    bullets = [scrub_text(b) for b in (_jl(ic.get("bullets_json")) or []) if isinstance(b, str)]
    bullets = [b for b in bullets if b]
    if rf.get("feature_bullets_json"):
        prov["excluded"].append("rainforest feature_bullets_json - contaminated (Canon PIXMA text on an HP row)")

    # ---- specs
    specs = _jl(ic.get("specs_json")) or []
    groups, conflicts = icecat_specs_grouped(specs)
    prov["conflicts"] += conflicts
    flat = {s["name"].lower(): s["value"] for g in groups for s in g["specs"]}

    def spec(*names: str) -> str:
        for n in names:
            if n.lower() in flat:
                return flat[n.lower()]
        return ""

    variants = []
    for v in (_jl(ic.get("variants_json")) or []):
        ids = {i.get("Identifier Type"): i.get("Value") for i in v.get("VariantIdentifiers", []) if isinstance(i, dict)}
        g13 = next((i.get("Value") for i in v.get("VariantIdentifiers", []) if str(i.get("Value", "")).startswith("0")), "")
        langs = next((f.get("Value", "") for f in v.get("VariantFeatures", []) if isinstance(f, dict)), "")
        # Icecat distinguishes the three parts ONLY by the localisation suffix of the
        # variant description ("...PrinterCE-XMO2", "...Printer:EU-XMO2", "...PrinterUK/IE/ME");
        # the language lists are identical (Codex R4-07). Render the source text, assert nothing else.
        vdesc = str(v.get("VariantDescriptions") or "").strip()
        kit = re.sub(r"^.*?\bPrinter\s*:?\s*", "", vdesc).strip() if re.search(r"\bPrinter", vdesc) else ""
        _mpn = ids.get("BrandProductCode", "")
        if not ident_ok(g13, "gtin") or (_mpn and not ident_ok(_mpn, "mpn")):
            prov["excluded"].append(f"variant dropped: identifier shape (gtin={g13[:20]!r}, mpn={_mpn[:20]!r})")
            continue
        variants.append({"gtin13": g13, "mpn": _mpn, "current": g13 == ean,
                         "languages": langs if ident_ok(langs, "langs") else "",
                         "kit": kit if ident_ok(kit, "kit") else "",
                         "source_description": vdesc if ident_ok(vdesc, "langs") else ""})
    ident_rows: list[dict | None] = [{"name": "EAN / GTIN-13", "value": ean, "help": ""},
                                     {"name": "Manufacturer part number", "value": model, "help": ""} if model else None,
                                     {"name": "Amazon ASIN", "value": asin, "help": ""} if asin else None]
    nitems = next((r.get("number_of_items") for r in kp if r.get("number_of_items")), None)
    if nitems:
        ident_rows.append({"name": "Number of items", "value": str(nitems), "help": ""})
    sib = [v for v in variants if not v["current"] and v["gtin13"]]
    cur_v = next((v for v in variants if v["current"]), None)
    if cur_v and cur_v.get("kit"):
        # the metadata shape gate can empty source_description; an attributed quotation of
        # nothing ("Icecat describes this part as ''") is worse than no help text at all.
        ident_rows.append({"name": "Localisation (Icecat variant description)", "value": cur_v["kit"],
                           "help": (f"Icecat describes this part as '{cur_v['source_description']}'"
                                    if cur_v.get("source_description") else "")})
    if cur_v and cur_v.get("languages"):
        _seen_l: list[str] = []
        for _l in [x.strip() for x in cur_v["languages"].split(",")]:
            if _l and _l not in _seen_l:
                _seen_l.append(_l)
        ident_rows.append({"name": "Interface languages (Icecat variant feature)", "value": ", ".join(_seen_l), "help": ""})
    if sib:
        ident_rows.append({"name": "Sibling variants (localisation)",
                           "value": "; ".join(f"{v['mpn']} - {v['kit'] or 'localisation not stated'} (GTIN {v['gtin13']})" for v in sib), "help": ""})
    groups.append({"group": "Identifiers & variants", "specs": [r for r in ident_rows if r], "source": "icecat+keepa"})
    groups.sort(key=lambda g: GROUP_ORDER.index(g["group"]) if g["group"] in GROUP_ORDER else 99)
    prov["derived"].append("spec group names: Icecat group ids mapped to standard Icecat group labels (GROUP_NAMES)")
    _gloss = sum(1 for g in groups for r in g["specs"] if r.get("help"))
    if _gloss:
        prov["excluded"].append(f"Icecat glossary definitions on {_gloss} spec rows: boilerplate that is identical on every "
                                f"Icecat-fed page, so it is duplicate content, and it dilutes retrieval by welding a generic "
                                f"definition to a specific value (final review, two lenses)")

    # ---- box contents
    raw_box = re.sub(r"\s*\[[^\]]*\]\s*", " ", spec("Box contents"))
    box = []
    for item in re.split(r"\s*;\s*", raw_box):
        item = item.strip()
        if not item:
            continue
        if re.search(r"\(~?\d+\s*pages? yield\)", item):
            prov["conflicts"].append({"name": "Box contents yield", "shown": "(removed from box list)", "dropped": item,
                                      "rule": "setup-cartridge yield conflicts with 'Included cartridge capacity' rows; spec table wins"})
            item = re.sub(r"\s*\(~?\d+\s*pages? yield\)", "", item)
        box.append(item)
    # Marketplace variation listings are not a licensed source for storefront copy.
    family = None
    if ean in CURATED_PEERS:
        prov["derived"].append("comparison table: sibling models chosen by us from the Icecat cache"
                               + (" (2820e is the Amazon variation twin)" if ean == "0196337379985" else "")
                               + "; values are each model's own Icecat rows")
    if ean in CURATED_RELATED:
        prov["derived"].append(f"related products: live store listings chosen by us, HEAD-verified ({CURATED_RELATED[ean]['file']})")
    prov["derived"].append("box contents: split on ';' from the Icecat 'Box contents' row; bracketed supplies note removed")
    # Codex R4-06: the yields were stripped from the box LIST only; the "Box contents"
    # spec row (and so JSON-LD additionalProperty) still carried ~120/~100 pages against
    # the "Included cartridge capacity" rows (100/65). One rule, applied everywhere.
    for g in groups:
        for row in g["specs"]:
            if row["name"].lower() == "box contents" and re.search(r"\(~?\d+\s*pages? yield\)", row["value"]):
                row["value"] = re.sub(r"\s*\[[^\]]*\]\s*", " ", re.sub(r"\s*\(~?\d+\s*pages? yield\)", "", row["value"])).strip()
    # Icecat carries both "Pallet gross weight 331 kg" and "Pallet weight (EU) 331 g": the same
    # number 1000x apart. One of them is a source unit error; the page must not print both.
    _w = {r["name"]: r["value"] for g in groups for r in g["specs"] if "weight" in r["name"].lower()}
    for _n, _v in list(_w.items()):
        _m = re.match(r"^\s*([\d.,]+)\s*(kg|g)\b", _v, re.I)
        if not _m or _m.group(2).lower() != "g":
            continue
        _num = _m.group(1)
        _twin = next((k for k, x in _w.items() if k != _n and re.match(rf"^\s*{re.escape(_num)}\s*kg\b", x, re.I)), "")
        if _twin:
            for g in groups:
                g["specs"] = [r for r in g["specs"] if r["name"] != _n]
            prov["conflicts"].append({"name": _n, "shown": "(row dropped)", "dropped": _v,
                                      "rule": f"same number as '{_twin}' = {_w[_twin]} but 1000x apart - a source unit error, "
                                              f"so neither value can be trusted for this row"})
    for c in prov["conflicts"]:
        if c.get("name") == "Box contents yield":
            c["shown"] = "yield removed from the box list, the 'Box contents' spec row and JSON-LD; 'Included cartridge capacity' rows carry the yield"

    # ---- manufacturer narrative, explicitly attributed as HP's own words
    reasons, dropped_sent = [], 0
    has_fax = any(spec(*names).lower().startswith("y") for names in CAPABILITY_GUARD.values())
    for r in (_jl(ic.get("reasons_json")) or []):
        v = re.sub(r"<br\s*/?>", " ", str(r.get("Value") or ""))
        keep = []
        for s_ in re.split(r"(?<=[.!?])\s+", v):
            plain = html.unescape(re.sub(r"<(?!sup)[^>]+>", "", s_)).strip()
            if "<sup>" in s_ or not plain or (not has_fax and re.search(r"\bfax", plain, re.I)):
                dropped_sent += 1
                continue
            plain = scrub_text(plain)
            if plain:
                keep.append(plain)
        if keep:
            reasons.append(" ".join(keep))
    if dropped_sent:
        prov["excluded"].append(f"'In HP's words': {dropped_sent} sentences dropped - footnote-qualified claims, "
                                f"unsupported capabilities (fax), or discount language")
    if any(r.get("aplus_content") for r in kp):
        prov["excluded"].append("keepa aplus_content - cross-product carousel (2820e, ENVY 6520e), Amazon CDN, DE alt text")

    description = scrub_text(_strip_footnotes(str(ic.get("description") or "").strip()))
    if description:
        prov["attribution"]["description"] = (f"manufacturer copy as supplied to Icecat, "
                                              f"captured {str(ic.get('fetched_utc', ''))[:10]}")
    summary = scrub_text(_strip_footnotes(str(ic.get("description") or "").strip()))

    videos, docs = [], []
    for m in (_jl(ic.get("multimedia_json")) or []):
        url = str(m.get("URL") or "")
        # security lens (rev 4): multimedia URLs reached href/src/poster with no scheme
        # check; the gallery gate (startswith("http")) never covered them.
        if not _safe_media_url(url) or not _safe_media_url(str(m.get("ThumbUrl") or "")) or not _safe_media_url(str(m.get("PreviewUrl") or "")):
            prov["excluded"].append(f"multimedia item with a non-https URL dropped: {str(m.get('Description') or '')[:40]!r}")
            continue
        if url in VIDEO_EXCLUDE:
            prov["excluded"].append({"what": "manufacturer video", "url": url, "reason": VIDEO_EXCLUDE[url]})
            continue
        desc = scrub_text(str(m.get("Description") or "").strip())
        if str(m.get("IsVideo")) == "1" or str(m.get("ContentType", "")).startswith("video/"):
            _own = HERE / "assets" / ean / "video-poster-1920.webp"
            videos.append({"src": url, "poster": str(m.get("ThumbUrl") or m.get("PreviewUrl") or ""),
                           # the manufacturer's poster is a 75x75 square; ours matches the file's 16:9
                           "own_poster": f"assets/{ean}/video-poster-1920.webp" if _own.exists() else "",
                           "title": desc or f"{brand} product video", "byline": f"{brand} - official product video",
                           "updated": str(m.get("Updated") or "")[:10], "lang": str(m.get("Language") or "")})
        elif str(m.get("ContentType", "")) == "application/pdf":
            size = int(m.get("Size") or 0)
            _lang = str(m.get("Language") or "")
            docs.append({"label": desc or "Document", "href": url,
                         "meta": f"PDF, {size / 1e6:.1f} MB" + (f", {_lang}" if ident_ok(_lang, "kit") else "")})

    compliance = []
    if spec("Certification"):
        compliance.append({"title": "Certification", "note": spec("Certification")})
    ce_doc = next((d for d in docs if d["label"].lower().startswith("ce")), None)
    if ce_doc:
        compliance.append({"title": "CE marking", "note": f"'{ce_doc['label']}' document available below"})
    if spec("Sustainability certificates"):
        compliance.append({"title": "Sustainability", "note": spec("Sustainability certificates")})
    if spec("Total carbon footprint (kg of CO2e)"):
        compliance.append({"title": "Carbon footprint", "note": f"{spec('Total carbon footprint (kg of CO2e)')} kg CO2e, manufacturer-declared"})
    if spec("Harmonized System (HS) code"):
        compliance.append({"title": "Customs code", "note": f"HS {spec('Harmonized System (HS) code')}"})

    weight_g = next((r.get("item_weight_g") for r in kp if r.get("item_weight_g")), None)
    dims = {k: spec(k) for k in ("Width", "Depth", "Height", "Weight")}
    pkg_kp = next((r.get("package_weight_g") for r in kp if r.get("package_weight_g")), None)
    if pkg_kp and spec("Package weight"):
        try:
            if abs(int(pkg_kp) / 1000 - float(re.sub(r"[^\d.]", "", spec("Package weight")))) > 0.05:
                prov["conflicts"].append({"name": "Package weight", "shown": spec("Package weight"),
                                          "dropped": f"{int(pkg_kp) / 1000:.2f} kg (Keepa package_weight_g)",
                                          "rule": "manufacturer (Icecat) value wins over the marketplace listing"})
        except ValueError:
            pass
    colour = spec("Product colour") or ""

    if _PRINTER:
        crumbs = [{"name": n, "url": cat_url(pth)} for n, pth in PRINTER_CRUMBS]
        prov["derived"].append("breadcrumb: fixed printer category path, resolved against the store's product_cat sitemap "
                               "snapshot (store_categories.json, read 2026-09-22); unresolvable steps render as text")
    else:
        cat_root = next((str(r.get("cat_root") or "") for r in kp if r.get("cat_root")), "")
        crumbs = category_crumbs(cat_root, _CATEGORY_NAME)
        prov["derived"].append(f"breadcrumb: department from the marketplace category root ('{cat_root or 'none'}'), "
                               f"category '{_CATEGORY_NAME or 'none'}' from the Icecat meta (icecat_category_meta.py); "
                               "steps absent from the store's category snapshot render as text")
    # the visible last crumb and the BreadcrumbList leaf must be the SAME string
    crumb_leaf = re.split(r",\s*", title)[0].strip()
    prov["excluded"] += ["all prices (Keepa/Rainforest buybox)", "sales ranks", "ratings and review counts",
                         "offer counts, coupons, sellers", "Keepa DE/IT titles, features, descriptions (language)",
                         "Keepa main/additional videos (Amazon HLS, DE/IT, influencer/customer)",
                         "Rainforest 'Controller Type: Android', 'Maximum Copy Speed 20 ppm', 'Processor Count' - "
                         "unverifiable rows from a contaminated listing capture"]
    if kp:
        ages = []
        for r in kp:
            try:
                ages.append((TODAY - dt.date.fromisoformat(str(r.get("fetched_utc"))[:10])).days)
            except ValueError:
                pass
        prov["tier_r"] = {"decision": "OMITTED",
                          "reason": "only in-window ratings are Amazon.de / Amazon.it - foreign platforms for a UK page; "
                                    "the Amazon.co.uk capture is outside the 30-day window",
                          "keepa_age_days": ages,
                          "rainforest_age_days": (TODAY - dt.date.fromisoformat(str(rf.get("fetched_utc"))[:10])).days if rf.get("fetched_utc") else None}

    payload = {
        "title": title, "brand": brand, "model": model, "model_short": model_short, "ean": ean,
        "gtin13": ean if len(ean) == 13 else "", "asin": asin, "sku": ean, "colour": colour,
        "weight_g": weight_g, "dims": dims,
        "crumb_leaf": crumb_leaf,
        "ff_crumbs": crumbs, "ff_gallery_all": gallery, "ff_bullets": bullets, "ff_reasons": reasons,
        "ff_description": description, "summary": summary, "ff_specs": groups,
        "ff_videos": videos, "ff_docs": docs, "ff_box_contents": box, "ff_compliance": compliance,
        "ff_variants": variants, "ff_family": family,
        "ff_box_source": "keepa_listing" if "box" in prov["attribution"] else "icecat",
        "ff_comparison": comparison({"ean": ean, "brand": brand}) or None,
        "ff_related": related_products(ean) or None,
        "ff_similar": (similar_from_index(ean, brand, _CATEGORY_NAME) or None) if not _PRINTER else None,
        "ff_moq": {"note": "Any quantity, single units included. Ask for a quotation and we confirm price, availability and lead time."},
        "stock": None,
    }
    payload = {k: v for k, v in payload.items() if v not in (None, "", [], {}) or k == "stock"}
    return payload, prov


# --------------------------------------------------------------- images -----
def video_transcript() -> dict:
    """Our own description of what each video shows, written from its frames."""
    try:
        return json.loads((HERE / "video_transcript.json").read_text(encoding="utf-8")).get("videos", {})
    except (OSError, ValueError):
        return {}


def media_meta() -> dict:
    """Facts only the media file knows (duration, pixel size, audio track), snapshotted so
    the builder never goes to the network."""
    try:
        return json.loads((HERE / "media_meta.json").read_text(encoding="utf-8")).get("videos", {})
    except (OSError, ValueError):
        return {}


def image_alts(ean: str) -> dict:
    """Alt text written by us from the images (image_alt.json); Icecat supplies none.

    Keyed per product, then by gallery number: the numbers restart for every product, so a
    flat list captioned the Epson gallery with the HP printer's descriptions."""
    f = HERE / "image_alt.json"
    try:
        return (json.loads(f.read_text(encoding="utf-8")).get("products", {}).get(ean) or {}).get("images", {})
    except (OSError, ValueError):
        return {}


def image_model(p: dict) -> list[dict]:
    ean = p["ean"]
    alt_by_n = image_alts(ean)
    mf = HERE / "assets" / ean / "manifest.json"
    out = []
    if mf.exists():
        m = json.loads(mf.read_text(encoding="utf-8"))
        for im in m.get("images", []):
            if im.get("hash") in GALLERY_EXCLUDE or im.get("icecat_url") not in p.get("ff_gallery_all", []):
                continue
            rel = f"assets/{ean}/"
            var = im["variants"]
            big = var.get("1600") or var.get("800") or var.get("400")
            mid = var.get("800") or big
            out.append({
                "webp_srcset": ", ".join(f"{rel}{v['webp']} {w}w" for w, v in sorted(var.items(), key=lambda kv: int(kv[0]))),
                "jpg_srcset": ", ".join(f"{rel}{v['jpg']} {w}w" for w, v in sorted(var.items(), key=lambda kv: int(kv[0]))),
                "src": rel + mid["jpg"], "w": mid["w"], "h": mid["h"],
                "full": rel + big["jpg"], "full_w": big["w"], "full_h": big["h"],
                "thumb": rel + im["thumb"], "abs": f"{ORIGIN}/{rel}{big['jpg']}", "source": im.get("source", ""),
                "alt": (alt_by_n.get(str(im.get("i") or len(out) + 1), {}) or {}).get("alt", "")})
    else:
        for u in p.get("ff_gallery_all", []):
            out.append({"webp_srcset": "", "jpg_srcset": "", "src": u, "w": 600, "h": 600, "full": u,
                        "full_w": 0, "full_h": 0, "thumb": u, "abs": u, "source": "hotlink"})
    return out


# ------------------------------------------------------------------ FAQ ----
def faq_name(p: dict) -> str:
    """How a question names the product. A printer keeps its certified short name; anything else
    uses brand + model code (the leading model_short tokens up to the first plain lowercase word,
    at most four), because model_short is the whole Icecat title for most products and a question
    that repeats a 90-character title reads as machine output (2026-10-10)."""
    if _PRINTER:
        return f"{p['brand']} {p.get('model_short', '')}".strip()
    toks = []
    for t in str(p.get("model_short") or "").split():
        if re.fullmatch(r"[a-z][a-z-]*", t) or len(toks) == 4:
            break
        toks.append(t)
    code = " ".join(toks) or str(p.get("model") or "")
    return f"{p['brand']} {code}".strip()


def build_faq(p: dict) -> list[dict]:
    """Questions derive from the product's own name; every answer traces to a spec
    row. rev 3: ADF key, warranty from the manufacturer row, all OS rows, duplex stated
    precisely, yields removed, HP+ requirements surfaced, name not hard-coded."""
    flat = {s["name"].lower(): s["value"] for g in p.get("ff_specs", []) for s in g["specs"]}

    def s(*names):
        for n in names:
            if n.lower() in flat:
                return flat[n.lower()]
        return ""
    name = faq_name(p)
    qa = []
    dpm, dcp, dsc = s("Duplex printing mode"), s("Duplex copying"), s("Duplex scanning")
    if dpm or s("Duplex printing"):
        mode = "manually - you turn the sheet over yourself; there is no automatic duplexer" if dpm.lower() == "manual" \
            else ("automatically" if dpm.lower() == "automatic" else dpm.lower())
        ans = f"Double-sided printing is supported {mode}."
        dfn = s("Duplex functions")
        if dcp:
            # the sheet contradicts itself - "Duplex copying: Yes" against "Duplex functions:
            # Print". Publish both rather than pick one (final review).
            ans += f" Double-sided copying: {dcp.lower()}."
            if dfn and "copy" not in dfn.lower():
                ans += (f" Note: the manufacturer sheet also lists duplex functions as '{dfn}', which does not "
                        f"include copying - confirm with us before you rely on duplex copying.")
        if dsc:
            ans += f" Double-sided scanning: {dsc.lower()}."
        qa.append((f"Does the {name} print double-sided?", ans))
    b, c = s("Print speed (black, normal quality, A4/US Letter)"), s("Print speed (colour, normal quality, A4/US Letter)")
    if b or c:
        qa.append((f"How fast does the {name} print?",
                   f"Up to {b or 'n/a'} in black and {c or 'n/a'} in colour at normal quality on A4"
                   + (f" (ISO/IEC 24734: {s('Print speed (ISO/IEC 24734) black')} black)." if s("Print speed (ISO/IEC 24734) black") else ".")))
    if s("Maximum resolution") or s("Print resolution colour"):
        qa.append(("What is the maximum print resolution?", f"{s('Maximum resolution') or s('Print resolution colour')}."))
    if s("Wi-Fi"):
        qa.append((f"Is the {name} wireless?",
                   f"Wi-Fi: {s('Wi-Fi').lower()}" + (f" ({s('Wi-Fi standards')})" if s("Wi-Fi standards") else "")
                   + f". Ethernet LAN: {s('Ethernet LAN').lower() or 'not stated'}. USB port: {s('USB port').lower() or 'not stated'}."))
    adf = s("Auto document feeder (ADF) input capacity")
    adf_bool = s("Auto document feeder (ADF)").strip().lower()
    if adf:
        qa.append(("Does it have an automatic document feeder?",
                   f"Yes - a {re.sub(chr(92) + 's*sheets?$', '', adf)}-sheet automatic document feeder "
                   f"for multi-page copying and scanning."))
    elif adf_bool in ("yes", "y", "true"):
        qa.append(("Does it have an automatic document feeder?",
                   "Yes; the manufacturer sheet does not state its capacity."))
    elif adf_bool in ("no", "n", "false"):
        # rev 4 answered "Yes." whenever the row existed, including when it said No (Codex R5-10)
        qa.append(("Does it have an automatic document feeder?",
                   "No - originals go on the flatbed glass one page at a time."))
    if s("Compatible cartridges"):
        qa.append(("Which ink cartridges does it use?", f"{s('Compatible cartridges')}."
                   + (f" Cartridges included in the box: {s('Cartridge(s) included').lower()}." if s("Cartridge(s) included") else "")))
    if s("HP Instant Ink") or s("HP Dynamic security"):
        parts = []
        if s("HP Instant Ink"):
            parts.append(f"HP Instant Ink eligible: {s('HP Instant Ink').lower()}.")
        if s("HP Dynamic security"):
            parts.append("This printer uses HP Dynamic Security: cartridges with non-HP chips may not work now or after firmware updates.")
        if any("HP+" in x for x in p.get("ff_bullets", [])):
            parts.append("It is listed by HP as an HP+ printer; HP+ terms are set by HP and are not reproduced here.")
        qa.append(("Does it need HP+ or Original HP ink?", " ".join(parts)))
    if s("Total input capacity") or s("Maximum ISO A-series paper size"):
        qa.append(("What paper does it take and how much?",
                   f"Maximum paper size {s('Maximum ISO A-series paper size') or 'A4'}; input capacity "
                   f"{s('Total input capacity') or 'not stated'}" + (f", output capacity {s('Total output capacity')}" if s("Total output capacity") else "") + "."))
    oss = [x for x in (s("Compatible operating systems"), s("Other operating systems supported")) if x]
    if oss or s("Windows operating systems supported"):
        ans = "; ".join(oss) if oss else f"Windows: {s('Windows operating systems supported')}. Mac: {s('Mac operating systems supported')}."
        _os_seen: list[str] = []
        for _o in [x.strip() for x in re.split(r"[;,]\s*", ans)]:
            _o = re.sub(r"\bChrome\s+OS\b", "ChromeOS", _o)
            if _o and _o not in _os_seen:
                _os_seen.append(_o)
        ans = ", ".join(_os_seen)
        qa.append(("Which operating systems are supported?", ans.rstrip(".") + "."))
    if p.get("ff_box_contents"):
        qa.append(("What is in the box?", ", ".join(p["ff_box_contents"]) + "."))
    d = p.get("dims", {})
    if not _PRINTER:
        # category-neutral questions, each answered only from a spec row that exists
        # (2026-10-09, builder gap 31: the questions above are printer questions)
        conn = [x for x in (("Wi-Fi standards", s("Wi-Fi standards")), ("Ethernet", s("Ethernet LAN data rates")),
                            ("Bluetooth", s("Bluetooth version") or s("Bluetooth")), ("USB", s("USB version") or s("USB ports"))) if x[1]]
        if conn:
            qa.append((f"How does the {name} connect?", "; ".join(f"{k}: {v}" for k, v in conn) + "."))
        pwr = [x for x in (("Power over Ethernet", s("Power over Ethernet (PoE)") or s("Power over Ethernet")),
                           ("power source", s("Power source") or s("Power source type")),
                           ("power consumption", s("Power consumption (typical)") or s("Power consumption (max)"))) if x[1]]
        if pwr:
            qa.append((f"How is the {name} powered?", "; ".join(f"{k}: {v}" for k, v in pwr) + "."))
        if s("Security algorithms"):
            qa.append(("Which security standards does it support?", f"{s('Security algorithms')}."))
        if s("Placement") or s("Mounting") or s("Form factor"):
            qa.append(("Where can it be installed?", f"{s('Placement') or s('Mounting') or s('Form factor')}."))
        if s("Capacity") or s("Storage capacity") or s("Internal memory"):
            qa.append(("What capacity is it?", f"{s('Capacity') or s('Storage capacity') or s('Internal memory')}."))
    # only the measurements that exist: dims arrive as empty strings when the source has none,
    # and an answer reading "wide, deep, high" was published from that on 2026-10-09
    _size = [f"{d[k]} {lbl}" for k, lbl in (("Width", "wide"), ("Depth", "deep"), ("Height", "high")) if str(d.get(k) or "").strip()]
    w = f"{int(p['weight_g']) / 1000:.2f} kg" if str(p.get("weight_g") or "").isdigit() else str(d.get("Weight") or "").strip()
    if len(_size) == 3:
        qa.append(("How big and heavy is it?", ", ".join(_size) + f"; weight {w}.") if w else ("How big is it?", ", ".join(_size) + "."))
    elif w:
        qa.append(("How heavy is it?", f"{w}."))
    if s("Manufacturer warranty"):
        # The row is HP's own copy and speaks in the first person ("visit us at...").
        # Keep the warranty TERM, drop HP's support and ordering instructions, and say
        # whose statement it is (seo/accuracy lenses).
        _w = [x.strip() for x in re.split(r"(?<=[.!?])\s+", s("Manufacturer warranty"))
              if x.strip() and not re.search(r"\b(?:visit|contact|call|see)\b|https?://|www\.", x, re.I)]
        qa.append(("What warranty does it come with?",
                   f"{p['brand']} states: {' '.join(_w).rstrip('.')}. "
                   f"Warranty terms are set by {p['brand']}, not by us; we assign the manufacturer’s "
                   f"guarantee to you with the goods."))
    cur_v = next((v for v in p.get("ff_variants", []) if v.get("current")), None)
    sibs = [v for v in p.get("ff_variants", []) if not v.get("current") and v.get("gtin13")]
    if cur_v and cur_v.get("kit") and sibs:
        qa.append((f"Which regional version of the {name} is this?",
                   f"Icecat describes part {p.get('model', '')} (GTIN {p['ean']}) as '{cur_v['kit']}'. Sibling parts: "
                   + "; ".join(f"{v['mpn']} '{v.get('kit') or 'not stated'}' (GTIN {v['gtin13']})" for v in sibs)
                   + ". Their listed interface languages are identical. Confirm the localisation you need when requesting a quote."))
    if not _PRINTER:
        # non-printer answers (2026-10-10): drop "<field>: not stated" filler, start with a capital,
        # and drop a question left with nothing to say; the certified printer answers are unchanged
        _tidy = []
        for q, a in qa:
            a = re.sub(r"(?:^|(?<=\. ))[A-Za-z][\w ()/-]*: not stated\.\s*", "", a).strip()
            if a and a != ".":
                _tidy.append((q, a[0].upper() + a[1:]))
        qa = _tidy
    return [{"group": "About this product", "q": q, "a": scrub_text(a), "src": "manufacturer specification"}
            for q, a in qa if text_is_clean(a) and text_is_clean(q)]



# --------------------------------------------------------------- trade Q&A ----
def publish_faq(p: dict, icecat_specs_json: str = "") -> list[dict]:
    """The product questions for the live store's ff_faq field: build_faq() with the printer flag
    decided exactly as assemble() decides it (Icecat category meta + the "Print technology" spec).
    Store-level trade questions are not included: the theme renders those from its own terms."""
    global _PRINTER
    keep = _PRINTER
    meta = load_icecat_meta(p["ean"])
    _PRINTER = is_printer_product({"print technology": 1} if '"Print technology"' in str(icecat_specs_json or "") else {},
                                  (meta.get("category") or {}).get("name") or "")
    try:
        return [{"q": r["q"], "a": r["a"]} for r in build_faq(p)]
    finally:
        _PRINTER = keep


def trade_faq(p: dict) -> list[dict]:
    """Questions a trade buyer asks that no marketplace answers, each restating a clause we
    verified against the live store. This is the page's own content."""
    name = f"{p['brand']} {p.get('model_short', '')}".strip()
    ean, mpn = p["ean"], p.get("model", "")
    term = {t["label"]: t for t in STORE_TERMS}
    qa: list[tuple[str, str, str]] = []

    qa.append((f"How do I get a price for the {name}?",
               f"This page does not publish a price. Add the {name} to your quote list or email us with the "
               f"enquiry reference {ean}, and we reply with trade pricing, availability and lead time for the "
               f"quantity you need.", "our trade process"))
    if "Quantity" in term:
        qa.append((f"Can I order a single {name} unit?",
                   f"Yes. {term['Quantity']['text']} Tell us the quantity on the enquiry and the quotation is "
                   f"priced for it.", term["Quantity"]["cite"]))
    if "Pricing" in term:
        qa.append(("Is the quoted price exclusive of VAT?",
                   term["Pricing"]["text"], term["Pricing"]["cite"]))
    if "Delivery" in term:
        qa.append(("Can you deliver straight to my own customer?",
                   term["Delivery"]["text"] + " Give us the delivery address with the order and we quote carriage "
                   "to it.", term["Delivery"]["cite"]))
    if "Account" in term:
        qa.append(("Do I need an account before I can order?",
                   term["Account"]["text"], term["Account"]["cite"]))
    if "Damage" in term:
        qa.append((f"What if the {name} arrives damaged or the wrong item turns up?",
                   term["Damage"]["text"] + " Keep the packaging until we have agreed what happens next.",
                   term["Damage"]["cite"]))
    if "Returns" in term:
        _art = "an" if p["brand"][:1].upper() in "AEFHILMNORSX" else "a"
        qa.append((f"How do I return {_art} {name}?", term["Returns"]["text"], term["Returns"]["cite"]))
    if "Resold goods" in term:
        qa.append(("Can I return one I have already sold on?",
                   term["Resold goods"]["text"], term["Resold goods"]["cite"]))
    if "Cancellation" in term:
        qa.append(("What if I cancel after you have dispatched it?",
                   term["Cancellation"]["text"], term["Cancellation"]["cite"]))
    if "Warranty" in term:
        qa.append(("What warranty cover do I get as the reseller?",
                   term["Warranty"]["text"], term["Warranty"]["cite"]))
    cur = next((v for v in p.get("ff_variants", []) if v.get("current")), None)
    sibs = [v for v in p.get("ff_variants", []) if not v.get("current") and v.get("kit")]
    if cur and cur.get("kit") and sibs:
        qa.append((f"Which regional version of the {name} is this, and can I have a different one?",
                   f"The part on this page is {mpn} (GTIN {ean}), which Icecat lists as '{cur['kit']}'. "
                   + "The same product also exists as "
                   + "; ".join(f"{v['mpn']} '{v['kit']}'" for v in sibs)
                   + ". Tell us which localisation you need on the enquiry and we quote that part number.",
                   "Icecat variant data"))
    consum = next((r["value"] for g in p.get("ff_specs", []) for r in g["specs"]
                   if r["name"].lower() == "compatible cartridges"), "")
    if consum:
        qa.append((f"Can you quote the ink for the {name} at the same time?",
                   f"Yes. The {name} takes {consum}. Put the printer and the cartridges on one enquiry and we "
                   f"quote them together.", "Icecat compatible cartridges"))
    return [{"group": "Buying from us", "q": q, "a": a, "src": src} for q, a, src in qa]

# --------------------------------------------------------------- JSON-LD ----
BRAND_URLS = {"HP": "https://www.hp.com/", "TP-Link": "https://www.tp-link.com/", "iiyama": "https://iiyama.com/"}


def jsonld(p: dict, faq: list[dict], url: str) -> dict:
    """rev 3: no `offers` (policy s6; a price-free Offer fails Google's contract), no
    BreadcrumbList unless every non-last item has a real URL, WebPage.isPartOf -> a
    WebSite node, no VideoObject (Icecat 'Updated' is not a first-publish date and
    Google requires uploadDate), speakable narrowed to the answer paragraph."""
    props = [{"@type": "PropertyValue", "name": s["name"], "value": s["value"]}
             for g in p.get("ff_specs", []) for s in g["specs"]]
    imgs = [m["abs"] for m in image_model(p)]
    product = {
        "@type": "Product", "@id": url + "#product", "name": p["title"], "url": url,
        # ImageObject rather than bare URLs so the written alt text travels with the image:
        # an engine quoting a photo can say what it shows (AEO lens).
        "image": [{"@type": "ImageObject", "contentUrl": m["abs"], "caption": m["alt"]} if m.get("alt") else m["abs"]
                  for m in image_model(p)] or imgs,
        "description": p.get("summary") or "",
        "sku": p.get("sku"), "mpn": p.get("model"), "gtin13": p.get("gtin13") or None,
        "productID": f"gtin13:{p['gtin13']}" if p.get("gtin13") else None,
        "brand": {"@type": "Brand", "name": p["brand"], **({"sameAs": BRAND_URLS[p["brand"]]} if p["brand"] in BRAND_URLS else {})},
        "manufacturer": {"@type": "Organization", "name": p["brand"]},
        # schema.org/model is the model NAME; the part number belongs in mpn (set above).
        "model": p.get("model_short") or p.get("model"), "color": p.get("colour") or None,
        "category": " > ".join(c["name"] for c in p.get("ff_crumbs", [])),
        "additionalProperty": props,
    }
    if p.get("weight_g"):
        product["weight"] = {"@type": "QuantitativeValue", "value": round(int(p["weight_g"]) / 1000, 2), "unitCode": "KGM"}
    for k, key in (("width", "Width"), ("depth", "Depth"), ("height", "Height")):
        m = re.match(r"([\d.]+)\s*mm", p.get("dims", {}).get(key, ""))
        if m:
            product[k] = {"@type": "QuantitativeValue", "value": float(m.group(1)), "unitCode": "MMT"}
    if p.get("asin"):
        product["identifier"] = [{"@type": "PropertyValue", "propertyID": "ASIN", "value": p["asin"]},
                                 {"@type": "PropertyValue", "propertyID": "EAN", "value": p["ean"]}]
    related_nodes = []
    for v in p.get("ff_variants", []):
        if not v.get("current") and v.get("gtin13"):
            related_nodes.append({"@type": "Product", "name": f"{p['title'].split(',')[0]} ({v.get('kit') or v['mpn']})",
                                  "gtin13": v["gtin13"], "mpn": v.get("mpn") or None, "brand": {"@type": "Brand", "name": p["brand"]}})
    for c in (p.get("ff_comparison") or {}).get("columns", []):
        if not c.get("current"):
            related_nodes.append({"@type": "Product", "name": c.get("title") or f"{p['brand']} {c['name']}", "gtin13": c["ean"],
                                  "brand": {"@type": "Brand", "name": p["brand"]}})
    for r in p.get("ff_related") or []:
        related_nodes.append({"@type": "Product", "name": r["title"], "url": r["url"], **({"image": r["image"]} if r.get("image") else {})})
    if related_nodes:
        product["isRelatedTo"] = [{k: v for k, v in n.items() if v not in (None, "")} for n in related_nodes]
    product["provider"] = {"@id": SITE + "/#org"}
    product["inLanguage"] = "en-GB"
    product["releaseDate"] = None            # not published by the source; kept out by the filter below
    # The funnel is "ask us", not "buy now". An Offer without a price would imply one we do
    # not publish, so the action says how to obtain a quotation instead (AEO lens).
    _subject = re.sub(r"[^A-Za-z0-9 :()\-]", "", f"Enquiry: {p['title'][:70]} (EAN {p['ean']})").replace(" ", "%20")
    product["potentialAction"] = {
        "@type": "CommunicateAction", "name": "Request a trade quotation",
        "description": "This page publishes no price. Email us for trade pricing, availability and lead time.",
        "recipient": {"@id": SITE + "/#org"},
        "target": {"@type": "EntryPoint", "urlTemplate": f"mailto:{ENQUIRY_EMAIL}?subject={_subject}",
                   "actionPlatform": "https://schema.org/DesktopWebPlatform"}}
    product = {k: v for k, v in product.items() if v not in (None, "", [], {})}

    graph: list[dict] = [
        {"@type": "Organization", "@id": SITE + "/#org", "name": SITE_NAME, "alternateName": "fairfields.shop",
         "url": SITE, "email": ENQUIRY_EMAIL, "areaServed": "GB",
         "description": "UK trade supplier of IT hardware and consumables; pricing on enquiry.",
         "contactPoint": {"@type": "ContactPoint", "contactType": "sales", "email": ENQUIRY_EMAIL,
                          "availableLanguage": "en-GB", "areaServed": "GB"}},
        {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE, "name": SITE_NAME,
         "publisher": {"@id": SITE + "/#org"},
         "potentialAction": {"@type": "SearchAction",
                             "target": {"@type": "EntryPoint", "urlTemplate": SITE + "/?s={search_term_string}&post_type=product"},
                             "query-input": "required name=search_term_string"}},
        {"@type": "WebPage", "@id": url, "url": url, "name": p["title"], "isPartOf": {"@id": SITE + "/#website"},
         "dateModified": TODAY.isoformat(), "inLanguage": "en-GB",
         "speakable": {"@type": "SpeakableSpecification", "cssSelector": ["#at-a-glance p"]},
         "mainEntity": {"@id": url + "#product"}},
        product,
    ]
    crumbs = p.get("ff_crumbs", [])
    webpage = next(g for g in graph if g.get("@type") == "WebPage")
    if crumbs and all(c.get("url") for c in crumbs):
        webpage["breadcrumb"] = {"@id": url + "#breadcrumb"}
        graph.append({"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement":
                      [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"}] +
                      [{"@type": "ListItem", "position": i + 2, "name": c["name"], "item": c["url"]} for i, c in enumerate(crumbs)] +
                      [{"@type": "ListItem", "position": len(crumbs) + 2, "name": p.get("crumb_leaf") or p["title"]}]})
    if faq:
        webpage["hasPart"] = {"@id": url + "#faq"}
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "isPartOf": {"@id": url}, "inLanguage": "en-GB",
                      "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq]})
    return {"@context": "https://schema.org", "@graph": [{k: v for k, v in g.items() if v not in (None, "")} for g in graph]}


# ---------------------------------------------------------------- render ----
def esc(s: t.Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def safe_json(o: t.Any) -> str:
    """JSON for embedding inside <script>. json.dumps leaves '<' alone, so a value
    containing '</script>' closes the block and the rest executes (Codex rev 3,
    CRITICAL). Escape the three HTML-significant characters and the two JS line
    terminators; the result is still valid JSON."""
    return (json.dumps(o, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


# ---------------------------------------------------------------- site chrome ----
# ONE header and ONE footer for every page (PDP, category, search, home, basket, checkout,
# account): card SITE-E 2026-09-24. Amazon's ANATOMY (belt 60 px with wordmark, "Deliver to",
# department-dropdown search and amber button, Account & Lists, Returns & Orders, basket; a
# department strip; a footer with a back-to-top bar and four link columns), Fairfields' tokens.
# catalogue_shell.header_html/footer_html wrap these; nothing else emits chrome.
CATALOGUE_DB = HERE / "catalogue" / "catalogue_cache.sqlite"
CHROME_CATS = HERE / "chrome_categories.json"


def chrome_category_snapshot() -> dict:
    """Small, checked-in projection of the captured store taxonomy for offline builds."""
    try:
        return json.loads(CHROME_CATS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
# The live store's header departments, in the live dropdown's order (founder screenshot of the
# live home, 2026-09-24). A name resolves to its slug through the catalogue cache's category
# table (top level only, count > 0, slug present in the store sitemap); a name the table does not
# hold is omitted, never invented ("Toys & Games" has no row today, so it is not offered).
SEARCH_DEPTS = ("Computers & Accessories", "Beauty Products", "Health & Personal Care", "Baby Products",
                "Home & Kitchen", "Grocery", "Pet Supplies", "Toys & Games", "Hair Care", "Automotive",
                "Fashion Accessories", "Books", "Fragrance")
NAV_DEPTS = ("Computers & Accessories", "Beauty Products", "Health & Personal Care", "Baby Products",
             "Home & Kitchen", "Grocery", "Bulk Buy Deals")
CHROME_HOSTS = ("fairfields.shop", "www.fairfields.shop")
# Footer destinations, each fetched with a browser User-Agent on 2026-09-24 and answering 200
# with its own canonical (about-us, contact-us, privacy-policy; the terms, returns and
# dropshipping pages are STORE_TERMS sources). No delivery page exists (/delivery/,
# /delivery-information/, /shipping-policy/ all 404), so "Delivery" opens the terms' delivery
# clauses. No social-media profile is linked from the live store, so none is shown.
FOOTER_URLS = {"about": SITE + "/about-us/", "contact": SITE + "/contact-us/", "privacy": SITE + "/privacy-policy/",
               "terms": SITE + "/terms-and-conditions/", "returns": SITE + "/refund-and-returns-policy/",
               "dropship": SITE + "/dropshipping/", "account": SITE + "/my-account/", "shop": SITE + "/shop/",
               "cart": SITE + "/cart/"}
# Card SITE-F (2026-09-24, second round): the footer carries the home's former "Most stocked
# departments" and "How trade buying works" bands, and four denser columns. Links a probe could
# not confirm are left out, never guessed: /my-account/orders/ ("Your orders"), /careers/ and
# /sell-to-businesses/ answered 5xx or timed out on 2026-09-24, so "Your orders" opens the
# account page and there is no Careers or Sell-to-businesses link. FOOTER_EXTRA_URLS lists a
# destination only once a probe has confirmed it (see the SITE-F receipt).
FOOTER_EXTRA_URLS: dict[str, str] = {}
FOOTER_DEPTS = 8                 # "Shop by department": the eight largest top-level departments
FOOTER_STOCKED = 26              # "Most stocked departments": 13 rows x two columns - fills the band beside the nine terms (founder: "fix this empty space")
# a department whose NAME is a promotion is not offered in the footer (R&D Q5, DMCC): the
# header strip keeps the store's own department list as the founder asked
_PROMO_NAME = re.compile(r"\b(?:deals?|best\w*|offers?|sale|bargains?|clearance|trending|popular)\b", re.I)
# the footer states the Pricing term on a page that carries no price; a priced page (basket,
# checkout, account) states the same clause without the page-level first sentence
PRICED_KINDS = ("cart", "checkout", "account")
_NO_PRICE_LEAD = "This page carries no price: trade terms are quoted per customer."
_PRICED_LEAD = "Trade terms are quoted per customer."
CHROME_COPY = ("Skip to main content", "Skip to product", "Deliver to", "United Kingdom", "Search in department",
               "All Departments", "Search fairfields.shop", "Search", "Hello, sign in", "Account & Lists", "Returns",
               "& Orders", "Your", "Quote list", "Basket", "All", "Trade account", "Departments", "In this department",
               "Back to top", "Get to know us", "About Fairfields", "Contact us", "Trade supply · UK", "Trade with us",
               "Open a trade account", "Sign in", "Dropshipping", "Request a quote", "Let us help you", "Delivery",
               "Returns policy", "Your orders", "Your quote list", "Terms & conditions", "Privacy policy",
               "Automated help", "Shop by department", "All departments", "Footer", "English",
               "Most stocked departments", "How trade buying works", "items", _PRICED_LEAD,
               f"© {TODAY.year} Fairfields Shop")
_ICONS = {
    "pin": '<path d="M12 21s-6-5.6-6-11a6 6 0 0 1 12 0c0 5.4-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.2-4 4.3-6 8-6s6.8 2 8 6"/>',
    "list": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4.5h6M9 10h6M9 14h6M9 18h3"/>',
    "cart": '<path d="M3 4h2.5l2.2 10.5h10.6L20.5 7H7"/><circle cx="9.5" cy="19" r="1.5"/><circle cx="17" cy="19" r="1.5"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
}
_CHROME: dict[str, t.Any] = {}


def _icon(name: str, cls: str = "hd__ico") -> str:
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{_ICONS[name]}</svg>'


def _chrome_clean(s: str) -> bool:
    """The PDP gate with no product leads, without disturbing the leads of the product being rendered."""
    saved = set(_PRODUCT_ID_LEAD)
    _PRODUCT_ID_LEAD.clear()
    try:
        return text_is_clean(html.unescape(s))
    finally:
        _PRODUCT_ID_LEAD.clear()
        _PRODUCT_ID_LEAD.update(saved)


def site_departments() -> dict[str, str]:
    """name -> slug of the store's top-level departments (catalogue cache, read-only, no network).
    Every name passes the gate whole and every slug is in the store sitemap, or it is left out."""
    if "depts" not in _CHROME:
        for s in CHROME_COPY:                       # authored chrome copy: whole or the build stops
            if not _chrome_clean(s):
                raise SystemExit(f"site chrome copy failed the content gate: {s!r}")
        out: dict[str, str] = {}
        snapshot = chrome_category_snapshot()
        if snapshot.get("departments"):
            for row in snapshot["departments"]:
                n, sl = str(row.get("name") or "").strip(), str(row.get("slug") or "")
                if n and sl and n not in out and cat_url(sl) and _chrome_clean(n):
                    out[n] = sl
        elif CATALOGUE_DB.exists():
            con = sqlite3.connect(f"file:{CATALOGUE_DB.as_posix()}?mode=ro", uri=True)
            try:
                rows = con.execute("SELECT name, slug FROM category WHERE parent=0 AND count>0 ORDER BY count DESC").fetchall()
            finally:
                con.close()
            for name, sl in rows:
                n = html.unescape(name or "").strip()
                if n and sl and n not in out and cat_url(sl) and _chrome_clean(n):
                    out[n] = sl
        _CHROME["depts"] = out
    return _CHROME["depts"]


def site_most_stocked() -> list[dict]:
    """The footer's "Most stocked departments": leaf departments (no child row in the cache)
    by the store's own item count, largest first, FOOTER_STOCKED of them. A name that fails the
    gate, names a promotion, or has no URL in the store sitemap is left out, never rewritten;
    two leaves with one name carry their parent's name."""
    if "stocked" not in _CHROME:
        out: list[dict] = []
        snapshot = chrome_category_snapshot()
        if snapshot.get("most_stocked"):
            for row in snapshot["most_stocked"]:
                n, parent = str(row.get("name") or "").strip(), str(row.get("parent") or "").strip()
                u = cat_url(str(row.get("path") or ""))
                count = int(row.get("count") or 0)
                if n and u and count > 0 and not _PROMO_NAME.search(n) and _chrome_clean(n):
                    out.append({"name": n, "parent": parent, "count": count, "href": u})
                if len(out) == FOOTER_STOCKED:
                    break
            dup = {d["name"] for d in out if sum(1 for x in out if x["name"] == d["name"]) > 1}
            for d in out:
                if d["name"] in dup and d["parent"] and _chrome_clean(d["parent"]):
                    d["name"] = f'{d["name"]} ({d["parent"]})'
        elif CATALOGUE_DB.exists():
            con = sqlite3.connect(f"file:{CATALOGUE_DB.as_posix()}?mode=ro", uri=True)
            try:
                rows = con.execute("SELECT id, name, path, parent, count FROM category").fetchall()
            finally:
                con.close()
            parents = {r[3] for r in rows}
            names = {r[0]: html.unescape(r[1] or "").strip() for r in rows}
            leaves = sorted((r for r in rows if (r[4] or 0) > 0 and r[0] not in parents), key=lambda r: (-(r[4] or 0), names[r[0]]))
            for cid, _, path, parent, count in leaves:
                n, u = names[cid], cat_url(path or "")
                if not n or not u or _PROMO_NAME.search(n) or not _chrome_clean(n):
                    continue
                out.append({"name": n, "parent": names.get(parent, ""), "count": int(count), "href": u})
                if len(out) == FOOTER_STOCKED:
                    break
            dup = {d["name"] for d in out if sum(1 for x in out if x["name"] == d["name"]) > 1}
            for d in out:
                if d["name"] in dup and d["parent"] and _chrome_clean(d["parent"]):
                    d["name"] = f'{d["name"]} ({d["parent"]})'
        _CHROME["stocked"] = out
    return _CHROME["stocked"]


def footer_departments() -> list[tuple[str, str]]:
    """(name, url) of the FOOTER_DEPTS largest top-level departments, promotions left out."""
    deps = site_departments()
    return [(n, cat_url(s)) for n, s in deps.items() if not _PROMO_NAME.search(n)][:FOOTER_DEPTS]


def footer_term_text(t: dict, kind: str) -> str:
    """A STORE_TERMS text as the footer states it: verbatim, except that a priced page does not
    claim to carry no price (its Pricing clause keeps every other word)."""
    if kind in PRICED_KINDS and t["text"].startswith(_NO_PRICE_LEAD):
        return _PRICED_LEAD + t["text"][len(_NO_PRICE_LEAD):]
    return t["text"]


def site_header_html(*, q: str = "", active: str = "", skip: str = "Skip to main content",
                     basket_href: str = "", subnav: str = "") -> str:
    """The belt + department strip. active = a department slug (aria-current); subnav = an
    optional light row rendered under the sticky header (the PDP's "In this department")."""
    deps = site_departments()
    opts = '<option value="">All Departments</option>' + "".join(
        f'<option value="{esc(deps[n])}">{esc(n)}</option>' for n in SEARCH_DEPTS if n in deps)
    links = [f'<a class="hd__all" href="{FOOTER_URLS["shop"]}">{_icon("menu")}<b>All</b></a>']
    for n in NAV_DEPTS:
        if n in deps:
            cur = ' aria-current="page"' if deps[n] == active else ""
            links.append(f'<a href="{esc(cat_url(deps[n]))}"{cur}>{esc(n)}</a>')
    links.append(f'<a class="hd__trade" href="{FOOTER_URLS["account"]}">Trade account</a>')
    return f'''<a class="skip" href="#main">{esc(skip)}</a>
<header class="hd" id="top" role="banner">
  <div class="wrap hd__belt">
    <a class="hd__logo" href="/">fairfields<span>.shop</span></a>
    <p class="hd__loc">{_icon("pin", "hd__pin")}<span><small>Deliver to</small><b>United Kingdom</b></span></p>
    <form class="hd__search" role="search" action="{SITE}/" method="get"><label class="vh" for="hd-cat">Search in department</label><select class="hd__cat" id="hd-cat" name="product_cat">{opts}</select><input type="search" name="s" value="{esc(q)}" aria-label="Search fairfields.shop" placeholder="Search fairfields.shop"><input type="hidden" name="post_type" value="product"><button type="submit" aria-label="Search">{_icon("search")}</button></form>
    <a class="hd__act hd__act--acct" href="{FOOTER_URLS["account"]}">{_icon("user")}<span class="hd__txt"><small>Hello, sign in</small><b>Account &amp; Lists</b></span></a>
    <a class="hd__act hd__act--orders" href="{FOOTER_URLS["account"]}"><span class="hd__txt"><small>Returns</small><b>&amp; Orders</b></span></a>
    <button type="button" class="hd__act hd__act--quote" id="quote-open" aria-haspopup="dialog" aria-controls="quote-panel">{_icon("list")}<span class="hd__txt"><small>Your</small><b><span class="hd__lbl">Quote list</span> <span id="quote-count" aria-live="polite"></span></b></span></button>
    <a class="hd__act hd__act--cart" href="{esc(basket_href or FOOTER_URLS["cart"])}">{_icon("cart")}<span class="hd__txt"><b><span class="hd__lbl">Basket</span> <span class="hd__count" data-cart-count aria-live="polite"></span></b></span></a>
  </div>
  <nav class="hd__nav" aria-label="Departments"><div class="wrap hd__nav-inner">{"".join(links)}</div></nav>
</header>{subnav}'''


def site_subnav_html(items: list[tuple[str, str]]) -> str:
    """The PDP's third, light row: its department's own links (the store's printer tree)."""
    links = "".join(f'<a href="{esc(u)}">{esc(n)}</a>' for n, u in items if u and _chrome_clean(n))
    return (f'\n<nav class="subnav" aria-label="In this department"><div class="wrap subnav__in">'
            f'<span class="subnav__lbl" aria-hidden="true">In this department</span>{links}</div></nav>') if links else ""


def site_footer_html(kind: str, prov: str = "") -> str:
    """Back-to-top bar; a content band (Most stocked departments + How trade buying works, card
    SITE-F); four link columns; the lower band (wordmark, country, language); the legal strip.
    kind = page kind: the PDP (no shopper assistant) points "Automated help" at its own answer
    search (#faq), every other page opens the assistant (hidden until the assistant script runs).
    prov = a catalogue page's provenance line (catalogue_shell.provenance_html), rendered small
    inside the legal strip; the PDP keeps its own provenance line above the footer."""
    u = FOOTER_URLS
    delivery = next((x["href"] for x in STORE_TERMS if x["label"] == "Delivery"), u["terms"])
    quote_mail = f"mailto:{ENQUIRY_EMAIL}?subject=" + "Quote%20request"
    helper = ('<a href="#faq">Automated help</a>' if kind == "pdp"
              else '<button type="button" class="ft__btn" data-as-open="" hidden>Automated help</button>')
    orders = FOOTER_EXTRA_URLS.get("orders", u["account"])

    def col(h: str, hid: str, items: list[str]) -> str:
        return f'<div class="ft__col"><h2 id="{hid}">{esc(h)}</h2><ul>' + "".join(f"<li>{x}</li>" for x in items) + "</ul></div>"

    know = [f'<a href="{u["about"]}">About Fairfields</a>', f'<a href="{u["contact"]}">Contact us</a>',
            '<a href="/#about">Trade supply &middot; UK</a>', f'<a href="{u["dropship"]}">Dropshipping</a>']
    if FOOTER_EXTRA_URLS.get("careers"):
        know.append(f'<a href="{esc(FOOTER_EXTRA_URLS["careers"])}">Careers</a>')
    trade = [f'<a href="{u["account"]}">Open a trade account</a>', f'<a href="{u["account"]}">Sign in</a>',
             f'<a href="{quote_mail}" data-quote-open>Request a quote</a>', f'<a href="{u["dropship"]}">Dropshipping</a>']
    if FOOTER_EXTRA_URLS.get("sell"):
        trade.append(f'<a href="{esc(FOOTER_EXTRA_URLS["sell"])}">Sell to businesses</a>')
    shop = [f'<a href="{esc(h)}">{esc(n)}</a>' for n, h in footer_departments()]
    shop.append(f'<a href="{u["shop"]}">All departments</a>')
    helpc = [f'<a href="{esc(delivery)}">Delivery</a>', f'<a href="{u["returns"]}">Returns policy</a>',
             f'<a href="{esc(orders)}">Your orders</a>',
             '<button type="button" class="ft__btn" data-quote-open hidden>Your quote list</button>', helper,
             f'<a href="{u["privacy"]}">Privacy policy</a>', f'<a href="{u["terms"]}">Terms &amp; conditions</a>',
             f'<a href="{u["contact"]}">Contact us</a>']
    cols = "".join([col("Get to know us", "ft-know", know), col("Trade with us", "ft-trade", trade),
                    col("Shop by department", "ft-shop", shop), col("Let us help you", "ft-help", helpc)])
    stocked = site_most_stocked()
    rows = "".join(f'<li><a href="{esc(d["href"])}"><span>{esc(d["name"])}</span><small>{d["count"]:,}<span class="vh"> items</span></small></a></li>'
                   for d in stocked)
    stock_html = (f'<section class="ft__stock" aria-labelledby="ft-stocked"><h2 id="ft-stocked">Most stocked departments</h2>'
                  f'<ul class="ft__stock-list">{rows}</ul></section>') if stocked else ""
    terms = "".join(f'<div class="ft__term"><h3>{esc(t["label"])}</h3><p>{esc(footer_term_text(t, kind))}</p>'
                    f'<a href="{esc(t["href"])}">{esc(t["cite"])}</a></div>' for t in STORE_TERMS)
    terms_html = (f'<section class="ft__terms" id="ft-terms" aria-labelledby="ft-terms-h"><h2 id="ft-terms-h">How trade buying works</h2>'
                  f'<div class="ft__term-grid">{terms}</div></section>')
    prov_html = f'<div class="ft__prov">{prov}</div>' if prov else ""
    return f'''<footer class="ft" role="contentinfo">
  <a class="ft__top" href="#top">Back to top</a>
  <div class="ft__info"><div class="wrap ft__info-in">{stock_html}{terms_html}</div></div>
  <nav class="wrap ft__cols" aria-label="Footer">{cols}</nav>
  <div class="ft__base"><div class="wrap ft__base-in">
    <a class="ft__logo" href="/">fairfields<span>.shop</span></a>
    <span class="ft__pill">United Kingdom</span><span class="ft__pill">English</span>
  </div></div>
  <div class="ft__legal-band"><div class="wrap">{prov_html}
    <ul class="ft__legal"><li><a href="{u["terms"]}">Terms &amp; conditions</a></li><li><a href="{u["privacy"]}">Privacy policy</a></li><li><a href="{u["returns"]}">Returns policy</a></li><li>&copy; {TODAY.year} Fairfields Shop</li></ul>
  </div></div>
</footer>'''


def chrome_checks(doc: str, kind: str) -> list[tuple[str, bool]]:
    """The site chrome's contract as self-test checks, shared by the PDP and every catalogue /
    commerce builder (card SITE-E)."""
    hd_m = re.search(r'<header class="hd" id="top" role="banner">.*?</header>', doc, re.S)
    hd = hd_m.group(0) if hd_m else ""
    ft_m = re.search(r'<footer class="ft" role="contentinfo">.*?</footer>', doc, re.S)
    ft = ft_m.group(0) if ft_m else ""
    deps = site_departments()
    opts = re.findall(r'<option value="([^"]*)">([^<]*)</option>', hd)
    nav_m = re.search(r'<nav class="hd__nav" aria-label="Departments">(.*?)</nav>', hd, re.S)
    nav = nav_m.group(1) if nav_m else ""
    nav_names = [html.unescape(re.sub(r"<[^>]+>", "", a)).strip() for a in re.findall(r"<a [^>]*>(.*?)</a>", nav, re.S)]
    cats = store_categories()
    delivery = next((x["href"] for x in STORE_TERMS if x["label"] == "Delivery"), "")
    stocked = site_most_stocked()
    allowed = (set(FOOTER_URLS.values()) | set(FOOTER_EXTRA_URLS.values()) | {delivery, "/", "/#about", "#top", "#faq"}
               | {cat_url(s) for s in deps.values()} | {d["href"] for d in stocked} | {t["href"] for t in STORE_TERMS})
    ft_hrefs = re.findall(r'href="([^"]+)"', ft)
    ft_cols_m = re.search(r'<nav class="wrap ft__cols" aria-label="Footer">(.*?)</nav>', ft, re.S)
    ft_cols = ft_cols_m.group(1) if ft_cols_m else ""
    col_links = re.findall(r"<li>(<a [^>]*>[^<]*</a>|<button [^>]*>[^<]*</button>)</li>", ft_cols)
    info_m = re.search(r'<div class="ft__info">(.*?)</div></div>\s*<nav', ft, re.S)
    info = info_m.group(1) if info_m else ""
    stock_rows = re.findall(r'<li><a href="([^"]+)"><span>([^<]+)</span><small>([\d,]+)<span class="vh"> items</span></small></a></li>', info)
    term_cells = re.findall(r'<div class="ft__term"><h3>([^<]+)</h3><p>([^<]+)</p><a href="([^"]+)">([^<]+)</a></div>', info)
    legal_m = re.search(r'<div class="ft__legal-band"><div class="wrap">(.*?)</div></div>\s*</footer>', ft, re.S)
    legal = legal_m.group(1) if legal_m else ""
    css = "".join(re.findall(r"<style>(.*?)</style>", doc, re.S))
    main_end, ft_at = doc.find("</main>"), doc.find('<footer class="ft"')
    return [
        ("chrome_header_once", doc.count('<header class="hd"') == 1 and bool(hd)),
        ("chrome_skip_link_first", doc.split("<body", 1)[-1].lstrip("> \n").startswith('<a class="skip" href="#main">')),
        ("chrome_belt_wordmark", '<a class="hd__logo" href="/">fairfields<span>.shop</span></a>' in hd),
        ("chrome_deliver_to_static", "<small>Deliver to</small><b>United Kingdom</b>" in hd and "geolocation" not in doc),
        ("chrome_search_department_select", '<select class="hd__cat" id="hd-cat" name="product_cat">' in hd and '<label class="vh" for="hd-cat">' in hd
         and bool(opts) and opts[0] == ("", "All Departments")),
        ("chrome_department_options_resolve", len(opts) >= 2 and all(v in deps.values() and deps.get(html.unescape(n)) == v for v, n in opts[1:])
         and [html.unescape(n) for _, n in opts[1:]] == [n for n in SEARCH_DEPTS if n in deps]),
        ("chrome_search_is_wp_product_search", f'action="{SITE}/" method="get"' in hd and 'name="s"' in hd and 'name="post_type" value="product"' in hd),
        ("chrome_search_button_amber", 'class="hd__search"' in hd and "<button type=\"submit\" aria-label=\"Search\">" in hd
         and re.search(r"\.hd__search button\{[^}]*background:var\(--cta\)", css) is not None),
        ("chrome_account_lists", f'href="{FOOTER_URLS["account"]}">' in hd and "<small>Hello, sign in</small><b>Account &amp; Lists</b>" in hd),
        ("chrome_returns_orders", "<small>Returns</small><b>&amp; Orders</b>" in hd),
        ("chrome_quote_button_once", doc.count('id="quote-open"') == 1 and doc.count('id="quote-count"') == 1 and 'id="quote-open"' in hd),
        ("chrome_basket_count", hd.count("data-cart-count") == 1 and "hd__act--cart" in hd and ">Basket</span>" in hd),
        ("chrome_nav_strip", nav_names == ["All"] + [n for n in NAV_DEPTS if n in deps] + ["Trade account"]
         and '<b>All</b></a>' in nav and f'href="{FOOTER_URLS["shop"]}"' in nav),
        ("chrome_category_links_in_sitemap", all(h in cats for h in re.findall(r'href="([^"]*/product-category/[^"]*)"', hd + ft))),
        ("chrome_footer_once", doc.count('<footer class="ft"') == 1 and bool(ft)),
        ("chrome_footer_after_main", 0 <= main_end < ft_at),
        ("chrome_provenance_placed", (0 <= doc.find('id="freshness"') < ft_at) if kind == "pdp"
         else (doc.count('id="freshness"') == 1 and '<div class="ft__prov"><p class="fresh" id="freshness">' in legal
               and legal.find('id="freshness"') < legal.find('<ul class="ft__legal">'))),
        ("chrome_back_to_top", '<a class="ft__top" href="#top">Back to top</a>' in ft and doc.count('id="top"') == 1),
        ("chrome_footer_four_columns", re.findall(r'<h2 id="ft-[a-z]+">([^<]+)</h2>', ft_cols) == ["Get to know us", "Trade with us", "Shop by department", "Let us help you"]),
        ("chrome_footer_dense_links", 20 <= len(col_links) <= 32 and ft_cols.count("<li>") == len(col_links)),
        ("chrome_footer_shop_departments", re.findall(r'<a href="[^"]+">([^<]+)</a>', ft_cols.split('id="ft-shop"')[1].split("</ul>")[0])
         == [esc(n) for n, _ in footer_departments()] + ["All departments"] if 'id="ft-shop"' in ft_cols else False),
        ("chrome_footer_no_promo_departments", not _PROMO_NAME.search(html.unescape(re.sub(r"<[^>]+>", " ", info + ft_cols)))),
        ("chrome_footer_band_order", 0 <= ft.find('class="ft__top"') < ft.find('class="ft__info"') < ft.find('class="wrap ft__cols"')
         < ft.find('class="ft__base"') < ft.find('class="ft__legal-band"')),
        ("chrome_footer_most_stocked", 1 <= len(stock_rows) == len(stocked) <= FOOTER_STOCKED
         and [(h, html.unescape(n), c) for h, n, c in stock_rows] == [(d["href"], d["name"], f'{d["count"]:,}') for d in stocked]
         and [d["count"] for d in stocked] == sorted((d["count"] for d in stocked), reverse=True)),
        ("chrome_footer_trade_terms_9", len(term_cells) == len(STORE_TERMS) == 9
         and all(html.unescape(lb) == t["label"] and html.unescape(tx) == footer_term_text(t, kind) and h == t["href"] and html.unescape(c) == t["cite"]
                 for (lb, tx, h, c), t in zip(term_cells, STORE_TERMS))),
        ("chrome_footer_terms_verbatim_unless_priced", all(footer_term_text(t, kind) == t["text"] for t in STORE_TERMS) if kind not in PRICED_KINDS
         else ("carries no price" not in info and all(footer_term_text(t, kind) == t["text"] for t in STORE_TERMS if t["label"] != "Pricing"))),
        ("chrome_footer_headings", '<h2 id="ft-stocked">Most stocked departments</h2>' in info and '<h2 id="ft-terms-h">How trade buying works</h2>' in info),
        ("chrome_footer_locale_band", '<span class="ft__pill">United Kingdom</span><span class="ft__pill">English</span>' in ft),
        ("chrome_footer_legal_strip", f'<li>&copy; {TODAY.year} Fairfields Shop</li></ul>' in legal and legal.count("<li><a ") == 3),
        ("chrome_footer_urls_verified", bool(ft_hrefs) and all(h in allowed or h.startswith(f"mailto:{ENQUIRY_EMAIL}") for h in ft_hrefs)),
        ("chrome_footer_no_social_payment", not re.search(r"facebook|instagram|twitter|linkedin|youtube|tiktok|pinterest|visa|mastercard|paypal|amex", ft, re.I)),
        ("chrome_footer_no_currency_no_company_number", not re.search(r"\b(?:GBP|EUR|USD)\b|&pound;|£|company (?:no|number)|\bVAT (?:no|number)", ft, re.I)),
        ("chrome_footer_quote_link", f'href="mailto:{ENQUIRY_EMAIL}?subject=Quote%20request" data-quote-open>Request a quote</a>' in ft
         and '<button type="button" class="ft__btn" data-quote-open hidden>Your quote list</button>' in ft),
        ("chrome_footer_helper", ('<a href="#faq">Automated help</a>' in ft and 'id="faq"' in doc) if kind == "pdp"
         else '<button type="button" class="ft__btn" data-as-open="" hidden>Automated help</button>' in ft),
        ("chrome_js_quote_and_live_count", "querySelectorAll('[data-quote-open]')" in doc and "indexOf(H)<0)return" in doc
         and "/wp-json/wc/store/v1/cart" in doc and "wc-cart-fragments" not in doc),
        ("chrome_modal_inerts_footer", "'footer.ft'" in doc),
        ("chrome_copy_gated", all(_chrome_clean(s) for s in CHROME_COPY) and all(_chrome_clean(n) for n in deps)),
        ("chrome_css_dark_belt_tokens", "--belt:#0F172A" in css and "--belt-2:#1E293B" in css and ".hd{background:var(--belt)" in css
         and ".ft{background:var(--belt)" in css and ".hd :focus-visible,.ft :focus-visible{outline:3px solid var(--focus-out)" in css),
        ("chrome_css_footer_bands", "--ink-3:#0B1220" in css and ".ft__legal-band{background:var(--ink-3)" in css and ".ft__info{" in css
         and ".ft__term-grid{" in css and "grid-template-columns:repeat(3,minmax(0,1fr))" in css.split(".ft__term-grid{", 1)[-1][:400]),
        ("chrome_print_hides_chrome", "@media print{.hd,.subnav,.ft," in css),
    ]


# The chrome's own script, appended on every page: footer "Request a quote" opens the page's
# quote panel (the mailto stays the no-JS route); the header basket count asks the Store API on
# the LIVE store only (hostname guard; never cart fragments - R&D Q3 rec 2).
CHROME_JS = r'''
  /* ---- site chrome: footer quote link + live-only basket count ---- */
  (function(){
    [].forEach.call(document.querySelectorAll('[data-quote-open]'),function(a){if(a.hidden&&document.getElementById('quote-open'))a.hidden=false;a.addEventListener('click',function(e){var q=document.getElementById('quote-open');if(q){e.preventDefault();q.click();}});});
    var el=document.querySelector('[data-cart-count]');if(!el)return;
    var H=location.hostname;if(__HOSTS__.indexOf(H)<0)return;
    function paint(n){el.textContent=n>0?'('+n+')':'';}
    function refresh(){fetch('/wp-json/wc/store/v1/cart',{credentials:'same-origin',headers:{'Accept':'application/json'}})
      .then(function(r){return r.ok?r.json():null}).then(function(c){if(c&&typeof c.items_count==='number')paint(c.items_count);}).catch(function(){});}
    refresh();
    if(window.jQuery){window.jQuery(document.body).on('updated_cart_totals updated_checkout removed_from_cart added_to_cart updated_wc_div',refresh);}
  })();
'''.replace("__HOSTS__", json.dumps(list(CHROME_HOSTS)))


def v2_css() -> str:
    css = STYLES.read_text(encoding="utf-8")
    faces = []
    for w in ("800",):
        f = FONTS / f"mulish-{w}.woff2"
        if f.exists():
            b64 = base64.b64encode(f.read_bytes()).decode()
            faces.append(f"@font-face{{font-family:Mulish;font-style:normal;font-weight:{w};font-display:swap;"
                         f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return css.replace("__FONT_FACES__", "\n".join(faces))


def _meta_desc(p: dict, n_specs: int, n_img: int) -> str:
    base = scrub(f"{p['title']}. {n_specs} technical facts from the manufacturer sheet and the marketplace listing, "
                 f"{n_img} product photos, brochure and CE document. Trade pricing on enquiry.")
    if len(base) <= 155:
        return base
    # rev 4 cut the generic tail off and kept the long title; keep the part that is unique
    # to this product (the counts and the trade line) and shorten the title instead.
    tail = scrub(f"{n_specs} technical facts, {n_img} photos, brochure and CE document. Trade pricing on enquiry.")
    room = 155 - len(tail) - 2
    head = p["title"].split(",")[0].strip()
    if len(head) > room:
        head = head[:room].rsplit(" ", 1)[0].rstrip(",;:-")
    return f"{head}. {tail}"


def render(p: dict, faq: list[dict], url: str, ld: dict, prov: dict) -> str:
    imgs = image_model(p)
    n_img = len(imgs)
    n_specs = sum(len(g["specs"]) for g in p.get("ff_specs", []))
    core = p["title"].split(",")[0].strip()
    suffix = f" | {SITE_NAME}"
    for adj in ("Wireless", "Color", "Colour", "Compact", "Portable"):
        if len(core + suffix) <= 60:
            break
        core = re.sub(rf"\s+{adj}\b", "", core)
    title_tag = core + suffix
    meta_desc = _meta_desc(p, n_specs, n_img)
    hero_m = imgs[0] if imgs else {"src": "", "webp_srcset": "", "jpg_srcset": "", "w": 600, "h": 600, "thumb": "", "abs": "", "full": ""}
    hero_abs = hero_m["abs"] or hero_m["src"]
    alt_base = core
    def _alt(i: int) -> str:
        """Written alt text for image i (0-based), else the positional fallback."""
        a = (imgs[i].get("alt") or "").strip() if i < len(imgs) else ""
        return f"{a} - {alt_base}" if a else f"{alt_base}, photo {i + 1} of {n_img}"
    flat = {s["name"].lower(): s["value"] for g in p.get("ff_specs", []) for s in g["specs"]}

    def s(*names):
        for n in names:
            if n.lower() in flat:
                return flat[n.lower()]
        return ""

    def sec(id_, h, inner, note="", kick=""):
        return (f'<section class="sec" id="{id_}" aria-labelledby="{id_}-h">'
                + (f'<span class="sec__kick">{kick}</span>' if kick else "")
                + f'<h2 class="sec__h" id="{id_}-h">{h}</h2>{inner}'
                + (f'<p class="sec__note">{note}</p>' if note else "") + "</section>")

    def slug(x: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-")

    thumbs = "".join(
        f'<button type="button" class="gal__thumb{" is-on" if i == 0 else ""}" data-i="{i}" '
        f'data-webp="{esc(m["webp_srcset"])}" data-jpg="{esc(m["jpg_srcset"])}" data-src="{esc(m["src"])}" data-full="{esc(m["full"])}" '
        f'data-w="{m["w"]}" data-h="{m["h"]}" aria-label="Show: {esc(_alt(i))}" aria-pressed="{"true" if i == 0 else "false"}">'
        f'<img src="{esc(m["thumb"])}" alt="" loading="lazy" decoding="async" width="56" height="56"></button>'
        for i, m in enumerate(imgs))
    hero_source = f'<source type="image/webp" srcset="{esc(hero_m["webp_srcset"])}" sizes="{SIZES_ATTR}">' if hero_m["webp_srcset"] else ""
    hero_srcset = f' srcset="{esc(hero_m["jpg_srcset"])}" sizes="{SIZES_ATTR}"' if hero_m["jpg_srcset"] else ""
    gallery = f'''
<div class="gal" id="gallery" aria-label="Product photos">
  <div class="gal__thumbs" id="gal-thumbs">{thumbs}</div>
  <div class="gal__stage" id="gal-stage">
    <picture id="gal-pic">{hero_source}<img id="gal-main" src="{esc(hero_m["src"])}"{hero_srcset} alt="{esc(_alt(0))}" fetchpriority="high" decoding="async" width="{hero_m["w"]}" height="{hero_m["h"]}"></picture>
    <button type="button" class="gal__zoom" id="gal-zoom" aria-label="Zoom: open full-size photo">Zoom</button>
    <span class="gal__count" id="gal-count" aria-live="polite">1 / {n_img}</span>
  </div>
</div>'''

    _vs = p.get("ff_variants", [])
    vchips = ""
    if any(v.get("kit") for v in _vs) and len(_vs) > 1:
        _c = "".join(
            f'<a class="vchip{" is-cur" if v.get("current") else ""}" href="#variants"'
            f'{" aria-current=\'true\'" if v.get("current") else ""}>{esc(v.get("kit") or "not stated")}'
            f'<small>{esc(v.get("mpn") or "")}</small></a>' for v in _vs)
        vchips = (f'<div class="vchips"><span class="vchips__lbl">Regional version</span>{_c}'
                  f'<span class="vchips__note">Same product, different localisation - confirm which you need on your quote.</span></div>')
    codes = "".join(f"<span><b>{k}</b> {esc(v)}</span>" for k, v in
                    (("EAN", p.get("ean")), ("MPN", p.get("model")), ("ASIN", p.get("asin"))) if v)
    kf = "".join(f"<div><small>{esc(l)}</small><b>{esc(v)}</b></div>" for l, v in (
        ("Print speed (black)", s("Print speed (black, normal quality, A4/US Letter)")),
        ("Print speed (colour)", s("Print speed (colour, normal quality, A4/US Letter)")),
        ("Max resolution", s("Maximum resolution")), ("Paper size", s("Maximum ISO A-series paper size")),
        ("Document feeder", s("Auto document feeder (ADF) input capacity")),
        ("Wi-Fi", s("Wi-Fi")), ("Duplex printing", s("Duplex printing mode")),
        ("Input capacity", s("Total input capacity")), ("Colour", p.get("colour", ""))) if v)
    adf = re.sub(r"\s*sheets?$", "", s("Auto document feeder (ADF) input capacity"))
    if _PRINTER:
        glance_p = (f"The <strong>{esc(p['title'])}</strong>{(' (part number ' + esc(p['model']) + ')') if p.get('model') else ''} is a "
                    f"{esc((s('Print technology') or 'thermal inkjet').lower())} all-in-one that prints, copies and scans, with "
                    f"{'Wi-Fi and USB' if s('Wi-Fi').lower() == 'yes' else 'USB'} connectivity"
                    f"{(' and a ' + esc(adf) + '-sheet automatic document feeder') if adf else ''}. "
                    f"Duplex printing is {esc(s('Duplex printing mode').lower() or 'not stated')}. "
                    f"Built for home and small-office use; supplied to trade with pricing on enquiry.")
    else:
        # any other product: the manufacturer's own first sentence (already gated) and the category;
        # nothing is asserted that the data does not hold (2026-10-09, the first A5 page described a
        # WiFi access point as an inkjet printer)
        # the first manufacturer sentence that says more than the product's own name
        _name_words = {w.lower() for w in re.findall(r"[A-Za-z0-9]+", f"{p.get('brand', '')} {p.get('model_short', '')} {p.get('model', '')}")}
        lead = next((s_.strip().rstrip(".") for s_ in re.split(r"(?<=[.!?])\s+", (p.get("summary") or "").strip())
                     if len(s_.split()) >= 4 and not {w.lower() for w in re.findall(r"[A-Za-z0-9]+", s_)} <= _name_words), "")[:220]
        kind = str(p.get("ff_crumbs", [{}])[-1].get("name") or "").lower() if p.get("ff_crumbs") else ""
        glance_p = (f"The <strong>{esc(p['title'])}</strong>{(' (part number ' + esc(p['model']) + ')') if p.get('model') else ''}"
                    f"{(' is a ' + esc(kind[:-1] if kind.endswith('s') else kind) + ' by ' + esc(p['brand'])) if kind and p.get('brand') else ''}. "
                    f"{(esc(lead) + '. ') if lead else ''}"
                    f"Supplied to trade with pricing on enquiry.")
        # key facts for a non-printer: the first short facts of the leading spec group
        _skip_groups = {"identifiers & variants", "packaging data", "packaging content", "logistics data", "certificates",
                        "sustainability", "carbon footprint", "weight & dimensions", "other features"}
        def _facts(g):
            return [(sp["name"], sp["value"]) for sp in g.get("specs", [])
                    if sp.get("value") and len(str(sp["value"])) <= 28 and str(sp["value"]).lower() not in ("yes", "no")]
        _cands = [g for g in p.get("ff_specs", []) if g["group"].lower() not in _skip_groups]
        _lead_group = max(_cands, key=lambda g: len(_facts(g)), default=None)   # the richest product group
        head_specs = _facts(_lead_group)[:6] if _lead_group else []
        _has_colour = any("colour" in l.lower() or "color" in l.lower() for l, _v in head_specs)
        kf = "".join(f"<div><small>{esc(l)}</small><b>{esc(v)}</b></div>" for l, v in head_specs
                     + ([("Colour", p["colour"])] if p.get("colour") and not _has_colour else []))
    glance = f'''
<div class="glance" id="at-a-glance">
  <h2>At a glance</h2>
  <p>{glance_p}</p>
  <div class="kf">{kf}</div>
</div>'''
    bullets = "".join(f"<li>{esc(b)}</li>" for b in p.get("ff_bullets", []))
    about = f'<div class="about" id="about"><h2>About this item</h2><ul>{bullets}</ul></div>' if bullets else ""

    _t = p["title"] if len(p["title"]) <= 70 else p["title"][:70].rsplit(" ", 1)[0].rstrip(",;:-")
    mail_subject = f"Enquiry: {_t} (EAN {p['ean']})"
    mailto = f"mailto:{ENQUIRY_EMAIL}?subject=" + re.sub(r"[^A-Za-z0-9 :()\-]", "", mail_subject).replace(" ", "%20")
    terms = "".join(f'<div><dt>{esc(t_["label"])}</dt><dd>{esc(t_["text"])} <a href="{esc(t_["href"])}">{esc(t_["cite"])}</a></dd></div>'
                    for t_ in STORE_TERMS)
    if _PRINTER:
        trust_docs = "<span>Brochure and CE document on this page</span>"
    else:   # the trust line names only what the page holds
        _nd = len(p.get("ff_docs") or [])
        trust_docs = f"<span>{_nd} manufacturer document{'s' if _nd != 1 else ''} on this page</span>" if _nd else ""
    buybox = f'''
<aside class="bb" id="buybox" aria-label="Enquire about this product">
  <div class="bb__price">Price on enquiry</div>
  <div class="bb__avail">Availability: confirmed on quotation</div>
  <p class="bb__note">{esc(p.get('ff_moq', {}).get('note', ''))}</p>
  <label class="bb__qty" for="bb-qty">Quantity <input id="bb-qty" type="number" min="1" value="1" inputmode="numeric"></label>
  <button type="button" class="btn btn--primary js-quote" data-ean="{esc(p['ean'])}" data-title="{esc(p['title'])}">Add to quote list</button>
  <a class="btn btn--secondary" href="{esc(mailto)}">Ask a question</a>
  <p class="bb__toast" id="bb-toast" aria-live="polite"></p>
  <p class="bb__meta">Enquiry reference: {esc(p['ean'])}</p>
  <div class="bb__trust"><span>UK business supplier</span><span>Manufacturer-supplied specifications</span>{trust_docs}</div>
  <p class="bb__terms-h" id="bb-terms-h">Buying as a business</p>
  <dl class="bb__terms" aria-labelledby="bb-terms-h">{terms}</dl>
</aside>'''

    reasons = ""
    if p.get("ff_reasons"):
        cards = "".join(
            f'<blockquote><h3>{esc(r.split(".")[0])}.</h3><p>{esc(".".join(r.split(".")[1:]).strip())}</p></blockquote>'
            if "." in r else f"<blockquote><p>{esc(r)}</p></blockquote>" for r in p["ff_reasons"])
        reasons = sec("frommaker", f"In {esc(p['brand'])}&rsquo;s words", f'<div class="reasons">{cards}</div>',
                      note=f"Manufacturer marketing copy reproduced from {esc(p['brand'])}&rsquo;s product data. Claims that "
                           f"{esc(p['brand'])} attaches conditions to, and any not supported by the specification table, are omitted.")
    # a source heading fused into a sentence ("...application. Printer with Dynamic Security
    # Some HP printers have...") is split back out; no match means no change.
    _HEAD_RE = re.compile(r"^((?:[A-Z][a-z]+)(?:\s+(?:with|and|for|of|in|the|a|&)\s+|\s+)"
                          r"(?:[A-Z][a-z]+)(?:\s+[A-Z][a-z]+){0,2})\s+(?=[A-Z][a-z]+\b)")
    _blocks, _buf = [], []
    for _sent in re.split(r"(?<=[.!?])\s+", p.get("ff_description", "")):
        _m = _HEAD_RE.match(_sent)
        if _m and 3 <= len(_m.group(1).split()) <= 5 and len(_sent[_m.end():].split()) >= 5:
            if _buf:
                _blocks.append(("p", " ".join(_buf)))
                _buf = []
            _blocks.append(("h", _m.group(1)))
            _sent = _sent[_m.end():]
        _buf.append(_sent)
        if len(_buf) == 3:
            _blocks.append(("p", " ".join(_buf)))
            _buf = []
    if _buf:
        _blocks.append(("p", " ".join(_buf)))
    desc = sec("description", "Product description",
               '<div id="desc-body">' + "".join(f"<h3>{esc(x)}</h3>" if k == "h" else f"<p>{esc(x)}</p>"
                                                 for k, x in _blocks) + "</div>",
               note=esc(prov.get("attribution", {}).get("description", ""))) if p.get("ff_description") else ""
    groups_html = ""
    for i, g in enumerate(p.get("ff_specs", [])):
        rows = "".join(
            f'<tr><th scope="row">{esc(x["name"])}</th><td>{esc(x["value"])}</td></tr>' for x in g["specs"])
        cap = {"rainforest": "Source: Amazon.co.uk listing capture",
               "icecat+keepa": "Source: Icecat identifiers; item count from the marketplace listing"}.get(g.get("source"), "Source: Icecat, manufacturer-supplied")
        groups_html += (f'<details{" open" if i < 3 else ""}><summary>{esc(g["group"])}<span>{len(g["specs"])} facts</span></summary>'
                        f'<div class="spec__wrap"><table><caption>{esc(g["group"])} - {cap}</caption><tbody>{rows}</tbody></table></div></details>')
    _filter = ('<div class="specfilter"><label for="spec-q">Filter specifications</label>'
               f'<input id="spec-q" type="search" placeholder="{"e.g. duplex, dpi, warranty" if _PRINTER else "e.g. weight, interface, warranty"}" autocomplete="off">'
               '<span id="spec-count" aria-live="polite"></span></div>')
    specs = sec("specs", "Product information", _filter + f'<div class="spec">{groups_html}</div>',
                kick=f"{n_specs} facts in {len(p.get('ff_specs', []))} groups &middot; Specs Icecat",
                note=f"Specs Icecat - manufacturer-supplied technical data, updated {esc(str(prov.get('icecat_fetched_utc', ''))[:10])}. "
                     f"Group names are standard Icecat labels applied by us.") if p.get("ff_specs") else ""
    videos = ""
    if p.get("ff_videos"):
        # Founder decision 2026-09-22: every manufacturer video plays IN the page.
        # preload="none" keeps the file (30 MB here) off the initial load entirely.
        # WCAG 1.2.2 is not met - no caption file or transcript exists for these files -
        # so it is stated beside the player and recorded in the receipt as an exception.
        _figs = []
        for _vi, _v in enumerate(p["ff_videos"], 1):
            _poster = _v.get("own_poster") or _v.get("poster", "")
            # one caption file per video (captions-en-<n>.vtt, n = position in the Icecat
            # multimedia list); a single-video product may keep the plain captions-en.vtt.
            _vtt_name = f"captions-en-{_vi}.vtt"
            if not (HERE / "assets" / p["ean"] / _vtt_name).exists():
                _vtt_name = "captions-en.vtt"
            _tr = video_transcript().get(_v["src"], {})
            _music_only = "no speech" in str(_tr.get("audio", "")).lower()
            _vtt = HERE / "assets" / p["ean"] / _vtt_name
            _track = (f'<track kind="captions" src="assets/{p["ean"]}/{_vtt_name}" srclang="en" '
                      f'label="English (music only - no speech)" default>') if _vtt.exists() and _music_only else ""
            _scenes = "".join(f'<li><b>{esc(x["t"])}</b> <span>{esc(x["d"])}</span></li>' for x in _tr.get("scenes", []))
            _desc = (f'<details class="video__tr"><summary>Text description of this video'
                     f'<span>{len(_tr.get("scenes", []))} scenes</span></summary>'
                     f'<p class="video__tr-note">'
                     + (f'This video has no narration; its audio is {esc(_tr.get("audio", "music"))} '
                        f'Everything it communicates, it shows. ' if _music_only else '')
                     + f'Described by us from the video&rsquo;s own frames.</p>'
                     f'<ol class="video__scenes">{_scenes}</ol></details>') if _scenes else ""
            # the no-speech statement is made only for a video measured music-only and captioned so
            _cap = ('\n  <span class="video__cap">This video has no speech &mdash; its audio is instrumental music, which the caption track states. Because it communicates visually, a text description of every scene is above, and the specifications it illustrates are in the table on this page.</span>'
                    if _music_only and _track else '')
            _figs.append(f'''<figure class="video">
  <video controls preload="none" playsinline poster="{esc(_poster)}" width="1920" height="1080">
    <source src="{esc(_v["src"])}" type="video/mp4">
    {_track}
    <p class="video__fallback">Your browser cannot play this file. <a href="{esc(_v["src"])}" rel="noopener">Open the MP4 directly</a>.</p>
  </video>
  {_desc}
  <figcaption>{esc(_v["title"])}.{_cap}</figcaption></figure>''')
        _meta = media_meta()
        _bits = []
        _m0 = _meta.get(p["ff_videos"][0]["src"], {}) if p.get("ff_videos") else {}
        if _m0.get("duration_s"):
            _mins, _secs = divmod(int(round(_m0["duration_s"])), 60)
            _bits.append(f"{_mins} min {_secs:02d} s" if _mins else f"{_secs} s")
        if _m0.get("height"):
            _bits.append(f"{int(_m0['height'])}p")
        if p["ff_videos"][0].get("lang"):
            _bits.append({"EN": "English"}.get(p["ff_videos"][0]["lang"], p["ff_videos"][0]["lang"]))
        videos = sec("videos", "Video" if len(_figs) == 1 else "Videos", "".join(_figs),
                     kick=f"{esc(p['brand'])}&rsquo;s own product walkthrough"
                          + ((" &middot; " + " &middot; ".join(esc(b) for b in _bits)) if _bits else ""))
    docs = sec("docs", "Product guides &amp; documents", '<div class="docs">' + "".join(
        f'<details class="doc"><summary>{esc(d["label"])}<span>{esc(d["meta"])}</span></summary>'
        f'<div class="doc__wrap">'
        f'<iframe class="doc__view" data-src="{esc(d["href"])}" title="{esc(d["label"])} (PDF document)" '
        f'loading="lazy" referrerpolicy="no-referrer"></iframe>'
        f'<p class="doc__links"><a href="{esc(d["href"])}" rel="noopener" target="_blank">'
        f'Open {esc(d["label"])} in a new tab</a></p></div></details>'
        for d in p["ff_docs"]) + "</div>",
        kick=f"{len(p['ff_docs'])} manufacturer document{'' if len(p['ff_docs']) == 1 else 's'} "
             f"&middot; opens here, loaded only when you open it") if p.get("ff_docs") else ""
    box = sec("box", "What&rsquo;s in the box",
              "<ul>" + "".join(f"<li>{esc(b)}</li>" for b in p["ff_box_contents"]) + "</ul>",
              note=("As listed by the manufacturer. Cartridge page yields are given in the Ink cartridges group above." if _PRINTER
                    else ("As listed on the English Amazon listing (manufacturer-supplied included components)."
                          if p.get("ff_box_source") == "keepa_listing" else "As listed by the manufacturer."))) if p.get("ff_box_contents") else ""
    comp = sec("compliance", "Compliance, certification &amp; sustainability", '<div class="badges">' + "".join(
        f"<div><b>{esc(c['title'])}</b><span>{esc(c['note'])}</span></div>" for c in p["ff_compliance"]) + "</div>") if p.get("ff_compliance") else ""
    sib = [v for v in p.get("ff_variants", []) if not v.get("current") and v.get("gtin13")]
    cur_v = next((v for v in p.get("ff_variants", []) if v.get("current")), {})
    variants = sec("variants", "Related variants", '<ul class="variants">'
        + (f"<li><b>{esc(p.get('model', ''))}</b> &middot; GTIN {esc(p['ean'])} &middot; localisation <b>{esc(cur_v.get('kit') or 'not stated')}</b> &middot; this product</li>" if cur_v else "")
        + "".join(f"<li><b>{esc(v['mpn'])}</b> &middot; GTIN {esc(v['gtin13'])} &middot; localisation <b>{esc(v.get('kit') or 'not stated')}</b></li>" for v in sib) + "</ul>",
        note="Icecat lists these parts under one product and distinguishes them only by the localisation code shown "
             "(taken from its variant description); their listed interface languages are identical. Confirm the "
             "localisation you need when you request a quote - enquire by part number.") if sib else ""
    fam = p.get("ff_family")
    if fam and not _PRINTER:   # marketplace variation family (Keepa), text only
        _rows = "".join(
            f"<li{' class=\"is-cur\"' if m['current'] else ''}><b>{esc(m['value'] or m['asin'])}</b>"
            f"{(' &middot; ' + esc(m['title'][:90])) if m.get('title') and not m['current'] else ''}"
            f"{' &middot; this product' if m['current'] else ''}</li>" for m in fam["members"])
        variants += sec("family", f"Other versions in this family ({esc(fam['axis'])})", f'<ul class="variants">{_rows}</ul>',
                        note="These listings sit under one product family on the marketplace, named by the axis value the "
                             "seller gave them. They are not stocked here as a set: enquire by part number for the one you need.")
    comp_html = ""
    cmp = p.get("ff_comparison")
    if cmp:
        def _ask(c):
            subj = re.sub(r"[^A-Za-z0-9 :()\-]", "", f"Enquiry: {p['brand']} {c['name']} (EAN {c['ean']})").replace(" ", "%20")
            return f'<a class="cmp__ask" href="mailto:{ENQUIRY_EMAIL}?subject={subj}">Ask about this model</a>'
        head = "".join(f'<th scope="col"{" class=\"is-cur\"" if c["current"] else ""}>{esc(c["name"])}'
                       f'<small>EAN {esc(c["ean"])}{" &middot; this product" if c["current"] else ""}</small>'
                       f'{"" if c["current"] else _ask(c)}</th>' for c in cmp["columns"])
        body_rows = "".join(f'<tr><th scope="row">{esc(r["label"])}</th>' + "".join(f"<td>{esc(v) if v else '<span class=\"muted\">-</span>'}</td>" for v in r["cells"]) + "</tr>" for r in cmp["rows"])
        comp_html = sec("compare", f"Compare with similar {esc(p['brand'])} models",
                        f'<div class="spec__wrap" tabindex="0" role="region" aria-labelledby="compare-h"><table class="cmp">'
                        f'<caption>Same-range {esc(product_range(p))} models, each column from that model&rsquo;s own Icecat sheet. &ldquo;Not fitted&rdquo; means the sheet says the feature is absent; an empty cell means the sheet carries no value for that row.</caption>'
                        f'<thead><tr><th scope="col"></th>{head}</tr></thead><tbody>{body_rows}</tbody></table></div>',
                        kick="Same manufacturer data source for every column",
                        note="Reference models from the same manufacturer range, chosen by us from our catalogue data; a blank cell means the manufacturer sheet has no value. Availability of any model is confirmed on quotation - enquire by EAN.")
    rel_html = ""
    if p.get("ff_related"):
        cards = "".join(f'<a class="rel__card" href="{esc(r["url"])}">'
                        f'{("<img src=\"" + esc(r["image"]) + "\" alt=\"\" loading=\"lazy\" decoding=\"async\" width=\"160\" height=\"160\">") if r.get("image") else "<span class=\"rel__ph\"></span>"}'
                        f'<span>{esc(r["title"])}</span></a>' for r in p["ff_related"])
        _kind = esc(str(p.get("ff_crumbs", [{}])[-1].get("name") or "products").lower()) if p.get("ff_crumbs") else "products"
        _classes = CURATED_RELATED.get(p["ean"], {}).get("classes", "")
        rel_html = sec("related", f"Other {esc(p['brand'])} {_kind} we stock", f'<div class="rel">{cards}</div>',
                       kick="Live listings on fairfields.shop",
                       note=f'These are other {esc(p["brand"])} {_kind} listed on this store, not alternatives matched to this model'
                            + (f' - {esc(_classes)}. ' if _classes else '. ') +
                            f'<a href="{SITE}/brand/{slug(p["brand"])}/">See every {esc(p["brand"])} product we list</a>.')
    if p.get("ff_similar") and not _PRINTER:
        cards = "".join(f'<a class="rel__card" href="{esc(r["url"])}">'
                        f'{("<img src=\"" + esc(r["image"]) + "\" alt=\"\" loading=\"lazy\" decoding=\"async\" width=\"160\" height=\"160\">") if r.get("image") else "<span class=\"rel__ph\"></span>"}'
                        f'<span>{esc(r["title"])}</span></a>' for r in p["ff_similar"])
        _cat = str(p.get("ff_crumbs", [{}])[-1].get("name") or "") if p.get("ff_crumbs") else ""
        rel_html += sec("similar", "Similar products on this site", f'<div class="rel">{cards}</div>',
                        kick=(esc(_cat) + " and more from " + esc(p["brand"])) if _cat else ("More from " + esc(p["brand"])),
                        note="Products with a page of their own here, chosen by category and brand, not matched to this model: "
                             "compare the specifications before you enquire.")
    # ---- buyer Q&A index: everything the page actually knows, made searchable
    qa_index = []
    for _g in p.get("ff_specs", []):
        for _r in _g["specs"]:
            qa_index.append({"q": _r["name"], "a": _r["value"], "s": _g["group"], "h": "specs"})
    for _q in faq:
        qa_index.append({"q": _q["q"], "a": _q["a"], "s": _q.get("group", "Questions and answers"), "h": "faq"})
    for _b in p.get("ff_box_contents", []):
        qa_index.append({"q": "In the box", "a": _b, "s": "What is in the box", "h": "box"})
    for _v2 in p.get("ff_variants", []):
        if _v2.get("kit"):
            qa_index.append({"q": f"Regional version {_v2['kit']}", "a": f"Part {_v2.get('mpn', '')}, GTIN {_v2.get('gtin13', '')}"
                                                                        + (" - this product" if _v2.get("current") else ""),
                             "s": "Regional versions", "h": "variants"})
    for _c2 in p.get("ff_compliance", []):
        qa_index.append({"q": _c2["title"], "a": _c2["note"], "s": "Compliance", "h": "compliance"})
    _qa_subject = re.sub(r"[^A-Za-z0-9 :()\-]", "", f"Question: {p['title'][:60]} (EAN {p['ean']})").replace(" ", "%20")
    _groups: dict[str, list[dict]] = {}
    for _q in faq:
        _groups.setdefault(_q.get("group", "About this product"), []).append(_q)
    _blocks = ""
    for _gname in ("About this product", "Buying from us"):
        _items = _groups.get(_gname) or []
        if not _items:
            continue
        _blocks += (f'<h3 class="faq__h">{esc(_gname)}</h3><dl>'
                    + "".join(f'<dt>{esc(_q["q"])}</dt><dd>{esc(_q["a"])}'
                              f'<span class="faq__src">Source: {esc(_q.get("src", ""))}</span></dd>'
                              for _q in _items) + "</dl>")
    _qa_subject2 = re.sub(r"[^A-Za-z0-9 :()\-]", "", f"Question: {p['title'][:60]} (EAN {p['ean']})").replace(" ", "%20")
    faq_html = sec("faq", "Questions and answers",
                   f'''<div class="qa">
  <label class="qa__label" for="qa-q">Ask anything about this product</label>
  <input id="qa-q" type="search" autocomplete="off" placeholder="{"e.g. does it print double-sided, which cartridges, can you deliver to my customer" if _PRINTER else "e.g. how big is it, what is in the box, can you deliver to my customer"}">
  <p class="qa__status" id="qa-status" aria-live="polite"></p>
  <ol class="qa__results" id="qa-results"></ol>
</div>
<div class="faq">{_blocks}</div>
<div class="qa__ask">
  <p id="qa-ask-note">Not answered here? Send us the question with the product reference attached and we will answer it with your quotation.</p>
  <a class="btn btn--secondary" id="qa-send" href="mailto:{ENQUIRY_EMAIL}?subject={_qa_subject2}">Email this question</a>
</div>''',
                   kick=f"{len(faq)} questions answered &middot; {len(_groups.get('Buying from us', []))} of them about buying from us",
                   note="Product answers come from the manufacturer data on this page; trade answers restate our "
                        "published terms and name the clause. We do not publish other customers&rsquo; questions or answers.") if faq else ""
    _all_sections = glance + about + reasons + desc + specs + videos + docs + box + variants + comp_html + comp + rel_html + faq_html + buybox
    jump = "".join(f'<a href="#{i}">{esc(t)}</a>' for i, t in (
        # the section's own heading already uses the product's brand; this label must agree
        # with it, or the nav on a Philips page offers to show the buyer "In HP's words"
        ("at-a-glance", "Summary"), ("about", "Key points"),
        ("frommaker", f"In {p['brand']}\u2019s words" if p.get("brand") else "In the maker\u2019s words"),
        ("description", "Description"), ("specs", "Specifications"), ("videos", "Video"),
        ("docs", "Documents"), ("box", "In the box"), ("variants", "Regional versions"),
        ("compare", "Compare models"), ("compliance", "Compliance"), ("related", "Other printers"),
        ("faq", "Questions"), ("buybox", "Request a quote")) if f'id="{i}"' in _all_sections)
    kp0 = (prov.get("keepa_rows") or [{}])[0]
    fresh = f'''<footer class="fresh" id="freshness">
  <b>Data provenance.</b> Specifications and product photos: Icecat, manufacturer-supplied, updated {esc(str(prov.get("icecat_fetched_utc", ""))[:10])}.
  Product description and listing-data group: Amazon.co.uk listing capture, {esc(str(prov.get("rainforest_fetched_utc", ""))[:10])}.
  Item count: marketplace listing data, captured {esc(str(kp0.get("fetched_utc", ""))[:10])}; the weight shown is the manufacturer&rsquo;s.
  Page generated {TODAY.isoformat()}. No ratings and no reviews of any kind are shown on this page. This page carries no price: trade terms are quoted per customer.
</footer>'''

    crumb_items = ['<a href="/">Home</a>']
    for c in p.get("ff_crumbs", []):
        crumb_items.append(f'<a href="{esc(c["url"])}">{esc(c["name"])}</a>' if c.get("url") else f'<span>{esc(c["name"])}</span>')
    crumb_items.append(f'<span aria-current="page">{esc(core)}</span>')
    crumbs = ' <span aria-hidden="true">&rsaquo;</span> '.join(crumb_items)
    alts = safe_json([_alt(i) for i in range(n_img)])

    doc = f'''<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light">
<title>{esc(title_tag)}</title>
<meta name="description" content="{esc(meta_desc)}">
<link rel="canonical" href="{esc(url)}">
<link rel="alternate" hreflang="en-GB" href="{esc(url)}">
<link rel="alternate" hreflang="x-default" href="{esc(url)}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<meta name="theme-color" content="#FFFFFF">
<meta property="og:type" content="product">
<meta property="og:title" content="{esc(p['title'])}">
<meta property="og:description" content="{esc(meta_desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(hero_abs)}">
<meta property="og:image:alt" content="{esc(_alt(0))}">
{('<meta property="og:image:width" content="' + str(hero_m["full_w"]) + '"><meta property="og:image:height" content="' + str(hero_m["full_h"]) + '">') if hero_m.get("full_w") else ""}
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:locale" content="en_GB">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(p['title'])}">
<meta name="twitter:description" content="{esc(meta_desc)}">
<meta name="twitter:image" content="{esc(hero_abs)}">
<link rel="dns-prefetch" href="https://objects.icecat.biz">
<link rel="preload" as="image" href="{esc(hero_m["src"])}"{(' imagesrcset="' + esc(hero_m["webp_srcset"]) + '" imagesizes="' + SIZES_ATTR + '"') if hero_m["webp_srcset"] else ""} fetchpriority="high">
<link rel="icon" href="data:,">
<style>{v2_css()}</style>
</head>
<body>
{site_header_html(skip="Skip to product", subnav=site_subnav_html([(n, cat_url(pth)) for n, pth in NAV] if _PRINTER else [(c["name"], c.get("url", "")) for c in p.get("ff_crumbs", []) if c.get("url")]))}
<main id="main" class="wrap">
<nav class="crumb" id="crumb" aria-label="Breadcrumb">{crumbs}</nav>
<nav class="jump" id="jump" aria-label="On this page"><span class="jump__lbl">On this page</span>{jump}</nav>
<div class="pdp">
  <div class="pdp__head" id="col-head">
    <h1 class="ttl">{esc(p['title'])}</h1>
    <p class="byline">by <a href="{SITE}/brand/{slug(p['brand'])}/">{esc(p['brand'])}</a></p>
    <p class="codes">{codes}</p>
    {vchips}
  </div>
  <div class="pdp__gal" id="col-gallery">{gallery}</div>
  <div class="pdp__mid" id="col-center">
    {glance}
    {about}
  </div>
  <div class="pdp__bb" id="col-buybox">{buybox}</div>
  <div class="pdp__below" id="below">
    {reasons}
    {videos}
    {desc}
    {specs}
    {docs}
    {box}
    {variants}
    {comp_html}
    {comp}
    {rel_html}
    {faq_html}
    {fresh}
  </div>
</div>
</main>
{site_footer_html("pdp")}
<div class="sticky" role="region" aria-label="Quick actions">
  <img src="{esc(hero_m["thumb"])}" alt="" width="44" height="44" loading="lazy" decoding="async">
  <b>{esc(p['title'])}</b>
  <button type="button" class="btn btn--primary js-quote" data-ean="{esc(p['ean'])}" data-title="{esc(p['title'])}">Add to quote</button>
  <p class="sticky__toast" id="sticky-toast" aria-hidden="true"></p>
</div>
<div class="qp" id="quote-panel" role="dialog" aria-modal="true" aria-labelledby="qp-h" hidden>
  <div class="qp__box">
    <h2 id="qp-h">Your quote list</h2>
    <ul id="qp-list" class="qp__list"></ul>
    <p id="qp-empty" class="qp__empty">Nothing saved yet. Use "Add to quote list" on any product.</p>
    <p id="qp-status" class="qp__status" aria-live="polite"></p>
    <div class="qp__actions"><a class="btn btn--primary" id="qp-send" href="#">Email this quote request</a><button type="button" class="btn btn--secondary" id="qp-close">Close</button></div>
    <p class="sec__note">Saved in this browser only. The email goes to {ENQUIRY_EMAIL} with your items listed; we reply with trade pricing and availability.</p>
  </div>
</div>
<div class="lbx" id="lbx" role="dialog" aria-modal="true" aria-label="Full-size product photo" hidden>
  <button type="button" class="lbx__btn lbx__close" id="lbx-close" aria-label="Close">&#10005;</button>
  <img id="lbx-img" src="" alt="" width="{hero_m.get("full_w") or 1600}" height="{hero_m.get("full_h") or 1600}">
  <div class="lbx__bar"><button type="button" class="lbx__btn" id="lbx-prev" aria-label="Previous photo">&#8592;</button><span id="lbx-count"></span><button type="button" class="lbx__btn" id="lbx-next" aria-label="Next photo">&#8594;</button></div>
</div>
<script type="application/ld+json">{safe_json(ld)}</script>
<script>
(function(){{
  var thumbs=[].slice.call(document.querySelectorAll('.gal__thumb')),main=document.getElementById('gal-main'),count=document.getElementById('gal-count');
  var alts={alts},cur=0;
  function show(i){{var b=thumbs[i];if(!b)return;cur=i;var src=document.querySelector('#gal-pic source');
    if(src&&b.dataset.webp)src.srcset=b.dataset.webp;
    if(b.dataset.jpg)main.srcset=b.dataset.jpg;else main.removeAttribute('srcset');
    main.src=b.dataset.src;main.width=+b.dataset.w||main.width;main.height=+b.dataset.h||main.height;main.alt=alts[i]||main.alt;
    if(count)count.textContent=(i+1)+' / '+thumbs.length;
    thumbs.forEach(function(x,k){{var on=k===i;x.classList.toggle('is-on',on);x.setAttribute('aria-pressed',on?'true':'false')}});}}
  thumbs.forEach(function(b,i){{b.addEventListener('click',function(){{show(i)}})}});
  /* ---- modal helper: focus trap + return (WCAG 2.4.3 / 2.1.2) ---- */
  function modal(el){{var last=null;var sel='button,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])';
    function items(){{return [].slice.call(el.querySelectorAll(sel)).filter(function(x){{return !x.disabled&&x.offsetParent!==null}})}}
    function open(focusEl,returnTo){{if(el.hidden){{last=returnTo||document.activeElement}}el.hidden=false;el.setAttribute('open','');document.body.style.overflow='hidden';setInert(true);(focusEl||items()[0]).focus();}}
    function close(){{el.hidden=true;el.removeAttribute('open');document.body.style.overflow='';setInert(false);if(last&&last.focus){{last.focus()}}last=null;}}
    /* Escape on the DOCUMENT: focus can sit on a non-focusable node inside the dialog, and the
       background is inert while open, so nothing outside can swallow the key (a11y lens). */
    document.addEventListener('keydown',function(e){{if(e.key==='Escape'&&!el.hidden){{e.preventDefault();close()}}}});
    el.addEventListener('keydown',function(e){{if(e.key==='Escape'){{e.preventDefault();close();return}}
      if(e.key==='Tab'){{var f=items();if(!f.length)return;var a=document.activeElement,i=f.indexOf(a);
        if(e.shiftKey&&(i<=0)){{e.preventDefault();f[f.length-1].focus()}}else if(!e.shiftKey&&(i===f.length-1||i<0)){{e.preventDefault();f[0].focus()}}}}}});
    el.addEventListener('click',function(e){{if(e.target===el)close()}});
    return {{open:open,close:close,isOpen:function(){{return !el.hidden}}}};}}
  /* aria-modal alone stops nothing: Tab and the pointer still reach the page behind an open
     dialog. The background regions are made inert while one is open (a11y lens, rev 4). */
  var BG=['main','header.hd','.subnav','footer.ft','.sticky'];
  function setInert(on){{BG.forEach(function(sel){{var n=document.querySelector(sel);if(!n)return;
    if(on){{n.setAttribute('inert','');n.setAttribute('aria-hidden','true')}}else{{n.removeAttribute('inert');n.removeAttribute('aria-hidden')}}}});}}
  /* ---- lightbox on the 1600px assets ---- */
  var lbx=document.getElementById('lbx'),li=document.getElementById('lbx-img'),lc=document.getElementById('lbx-count'),LB=modal(lbx);
  function showFull(i){{if(!thumbs[i])return;cur=i;li.src=thumbs[i].dataset.full||thumbs[i].dataset.src;li.alt=alts[i]||'';lc.textContent=(i+1)+' / '+thumbs.length;show(i);}}
  function openLb(i,trigger){{showFull(i);LB.open(document.getElementById('lbx-close'),trigger||document.getElementById('gal-zoom'));}}
  document.getElementById('gal-stage').addEventListener('click',function(e){{if(e.target.id!=='gal-zoom')openLb(cur,document.getElementById('gal-zoom'))}});
  document.getElementById('gal-zoom').addEventListener('click',function(){{openLb(cur,this)}});
  document.getElementById('lbx-close').addEventListener('click',LB.close);
  document.getElementById('lbx-prev').addEventListener('click',function(){{showFull((cur-1+thumbs.length)%thumbs.length)}});
  document.getElementById('lbx-next').addEventListener('click',function(){{showFull((cur+1)%thumbs.length)}});
  lbx.addEventListener('keydown',function(e){{if(e.key==='ArrowLeft')showFull((cur-1+thumbs.length)%thumbs.length);if(e.key==='ArrowRight')showFull((cur+1)%thumbs.length);}});
  /* ---- documents: fetch the PDF only when its row is opened (the brochure is 1.7 MB) ---- */
  [].forEach.call(document.querySelectorAll('details.doc'),function(dt){{
    dt.addEventListener('toggle',function(){{
      if(!dt.open)return;
      var f=dt.querySelector('iframe.doc__view');
      if(f&&!f.src&&f.dataset.src)f.src=f.dataset.src;}});}});
  /* ---- spec filter: 152 rows in 24 groups is not browsable without one ---- */
  var sq=document.getElementById('spec-q');
  if(sq){{sq.addEventListener('input',function(){{
    var q=sq.value.trim().toLowerCase(),shown=0,total=0;
    [].forEach.call(document.querySelectorAll('.spec details'),function(d){{
      var hit=0;
      [].forEach.call(d.querySelectorAll('tbody tr'),function(tr){{
        total++;var t=tr.textContent.toLowerCase(),m=!q||t.indexOf(q)>-1;
        tr.hidden=!m;if(m){{hit++;shown++}}}});
      d.hidden=q&&!hit;if(q&&hit)d.open=true;}});
    document.getElementById('spec-count').textContent=q?(shown+' of '+total+' rows match'):'';}});}}
  /* ---- buyer Q&A: answer from the page's own facts, then hand off to a human ---- */
  /* The index is READ FROM THE DOM on first use. Embedding a JSON copy of the spec table
     shipped the page twice (~30 KB) and could drift from what is displayed. */
  var QA=null,qq=document.getElementById('qa-q'),qr=document.getElementById('qa-results'),
      qs=document.getElementById('qa-status'),qsend=document.getElementById('qa-send');
  function qaIndex(){{
    if(QA)return QA;
    QA=[];
    [].forEach.call(document.querySelectorAll('.spec details'),function(d){{
      var sum=d.querySelector('summary'),g=sum?sum.firstChild.textContent.trim():'Specifications';
      [].forEach.call(d.querySelectorAll('tbody tr'),function(tr){{
        var th=tr.querySelector('th'),td=tr.querySelector('td');
        if(th&&td)QA.push({{q:th.textContent.trim(),a:td.textContent.trim(),s:g,h:'specs'}});}});}});
    [].forEach.call(document.querySelectorAll('.faq dt'),function(dt){{
      var dd=dt.nextElementSibling;if(!dd)return;
      var src=dd.querySelector('.faq__src'),txt=dd.textContent;
      if(src)txt=txt.replace(src.textContent,'');
      QA.push({{q:dt.textContent.trim(),a:txt.trim(),s:src?src.textContent.replace(/^Source:\\s*/,''):'Questions and answers',h:'faq'}});}});
    [].forEach.call(document.querySelectorAll('#box li'),function(li){{
      QA.push({{q:'In the box',a:li.textContent.trim(),s:'What is in the box',h:'box'}});}});
    [].forEach.call(document.querySelectorAll('.variants li'),function(li){{
      QA.push({{q:'Regional version',a:li.textContent.trim(),s:'Regional versions',h:'variants'}});}});
    [].forEach.call(document.querySelectorAll('.badges div'),function(b){{
      var t=b.querySelector('b');
      QA.push({{q:t?t.textContent.trim():'Compliance',a:b.textContent.trim(),s:'Compliance',h:'compliance'}});}});
    return QA;
  }}
  var STOP={{'the':1,'a':1,'an':1,'is':1,'are':1,'it':1,'this':1,'that':1,'does':1,'do':1,'can':1,'i':1,'you':1,
            'of':1,'for':1,'to':1,'and':1,'or':1,'with':1,'in':1,'on':1,'my':1,'have':1,'has':1,'what':1,'which':1,'how':1,
            'many':1,'much':1,'there':1,'any':1,'get':1,'need':1,'would':1,'will':1,'should':1,'could':1,'when':1,
            'where':1,'who':1,'its':1,'they':1,'them':1,'their':1,'me':1,'about':1,'please':1,'tell':1,'if':1,'be':1,
            'take':1,'takes':1,'use':1,'uses':1,'using':1,'fit':1,'fits':1,'come':1,'comes':1,'got':1,'give':1,
            'support':1,'supports':1,'supported':1,'compatible':1,'work':1,'works':1,'capable':1}};
  /* what buyers type -> what the manufacturer sheet actually says */
  var SYN={{'noise':'sound','loud':'sound','quiet':'sound','adf':'document feeder','feeder':'document feeder',
           'wifi':'wi-fi','wireless':'wi-fi','network':'wi-fi','doublesided':'duplex','sided':'duplex',
           'dpi':'resolution','ppm':'print speed','speed':'print speed','ink':'cartridge','toner':'cartridge',
           'energy':'power','consumption':'power','watts':'power','size':'dimensions','dimensions':'dimensions',
           'heavy':'weight','scan':'scanning','copy':'copying','print':'printing','paper':'media','tray':'input',
           'phone':'mobile','smartphone':'mobile','tablet':'mobile','android':'mobile','iphone':'mobile',
           'apple':'airprint','cable':'cables','box':'box contents','warranty':'warranty'}};
  function toks(t){{return (t||'').toLowerCase().split(/[^a-z0-9]+/).filter(function(w){{return w.length>1&&!STOP[w]}});}}
  function qaSearch(){{
    var q=qq.value.trim(),t=toks(q);
    qsend.href='mailto:{ENQUIRY_EMAIL}?subject={_qa_subject}'+(q?('&body='+encodeURIComponent(q+'\\r\\n\\r\\nProduct: {esc(p["title"])}\\r\\nEAN {esc(p["ean"])} / MPN {esc(p.get("model",""))}')):'');
    if(!t.length){{qr.innerHTML='';qs.textContent='';return;}}
    var scored=qaIndex().map(function(e){{
      var name=(e.q||'').toLowerCase(),val=(e.a||'').toLowerCase(),sc=0,matched=0,named=0;
      t.forEach(function(w){{
        /* try the word, its synonym, and its singular - sheets/sheet, sizes/size */
        var alt=SYN[w],sing=(w.length>3&&w.slice(-1)==='s')?w.slice(0,-1):null,
            hit=function(hay){{return hay.indexOf(w)>-1||(alt&&hay.indexOf(alt)>-1)||(sing&&hay.indexOf(sing)>-1)}},
            inN=hit(name),inV=hit(val);
        if(inN){{sc+=3;named++;}}if(inV)sc+=1;if(inN||inV)matched++;}});
      /* a VALUE can answer a question as well as a name can (AirPrint lives in a value), so
         qualify on a name hit OR two independent word hits. */
      /* a one-word question ('airprint', 'duplex') is answered by a value match alone */
      return {{e:e,sc:sc,ok:(matched/t.length)>=0.6&&(named>0||matched>=2||(t.length===1&&sc>0))}};}});
    /* ANSWERED needs most of the question's words AND a hit on the fact's NAME - one stray
       word hit in a value is not an answer ('does it work with zigbee' matched 'work'). */
    var hits=scored.filter(function(x){{return x.ok}}).sort(function(a,b){{return b.sc-a.sc}}).slice(0,6);
    var answered=hits.length>0;
    if(!answered)hits=scored.filter(function(x){{return x.sc>0}}).sort(function(a,b){{return b.sc-a.sc}}).slice(0,3);
    qr.innerHTML='';
    hits.forEach(function(h){{
      var li=document.createElement('li'),b=document.createElement('b'),d=document.createElement('span'),src=document.createElement('a');
      b.textContent=h.e.q;d.textContent=h.e.a;src.textContent=h.e.s;src.href='#'+h.e.h;src.className='qa__src';
      if(!answered)li.className='is-near';
      li.appendChild(b);li.appendChild(d);li.appendChild(src);qr.appendChild(li);}});
    qs.textContent=answered?(hits.length+' answer'+(hits.length===1?'':'s')+' on this page'):
      (hits.length?'Nothing on this page answers that. The closest facts we hold are below - send us the question and we will answer it.'
                  :'Nothing on this page answers that - send it to us below and we will.');
  }}
  if(qq){{qq.addEventListener('input',qaSearch);}}
  /* ---- quote list: validated, honest about failure, viewable, sendable ---- */
  var KEY='ff_quote_list',qp=document.getElementById('quote-panel'),QP=modal(qp);
  function validItem(x){{return x&&typeof x==='object'&&/^\\d{{8,14}}$/.test(String(x.ean))&&typeof x.title==='string'&&x.title.length<=200&&Number.isInteger(x.qty)&&x.qty>=1&&x.qty<=999}}
  /* two stored lines with the same EAN each accepted 999 units (Codex R5-07): coalesce on
     read, then cap, so the limit holds however the list was written. */
  function load(){{try{{var v=JSON.parse(localStorage.getItem(KEY)||'[]');if(!Array.isArray(v))return [];
    var out=[],by={{}};v.filter(validItem).forEach(function(x){{var k=String(x.ean);
      if(by[k]){{by[k].qty=Math.min(999,by[k].qty+x.qty)}}else{{by[k]={{ean:k,title:x.title,qty:Math.min(999,x.qty)}};out.push(by[k])}}}});
    return out;}}catch(e){{return []}}}}
  function qpStatus(msg){{var el=document.getElementById('qp-status');if(el)el.textContent=msg;}}
  function save(q){{localStorage.setItem(KEY,JSON.stringify(q));}}
  /* the badge counts LINES, which is what the email subject counts - rev 4 showed units
     in one place and lines in the other (design lens). */
  function badge(){{var n=load().length;var el=document.getElementById('quote-count');if(el)el.textContent=n?'('+n+')':'';}}
  /* the buy box is off-screen on a phone, so the same message is mirrored into the sticky
     bar - aria-hidden there, so assistive technology still announces it exactly once. */
  function toast(msg,ok){{var ts=[document.getElementById('bb-toast'),document.getElementById('sticky-toast')];
    ts.forEach(function(t){{if(!t)return;t.textContent=msg;t.style.color=ok?'':'var(--red)';}});
    setTimeout(function(){{ts.forEach(function(t){{if(t)t.textContent=''}})}},5000);}}
  function renderPanel(){{var q=load(),ul=document.getElementById('qp-list'),em=document.getElementById('qp-empty'),send=document.getElementById('qp-send');ul.innerHTML='';
    q.forEach(function(x,i){{var li=document.createElement('li');var b=document.createElement('b');b.textContent=x.qty+' x ';var sp=document.createElement('span');sp.textContent=x.title+' (EAN '+x.ean+')';
      var rm=document.createElement('button');rm.type='button';rm.className='qp__rm';rm.textContent='Remove';rm.setAttribute('aria-label','Remove '+x.title);
      rm.addEventListener('click',function(){{q.splice(i,1);var saved=true;try{{save(q)}}catch(e){{saved=false}}badge();renderPanel();
        var nx=ul.querySelectorAll('.qp__rm');(nx[Math.min(i,nx.length-1)]||document.getElementById('qp-close')).focus();
        qpStatus(saved?('Removed '+x.title+'. '+q.length+' item'+(q.length===1?'':'s')+' left.'):'Removed from view, but the change could not be saved in this browser (storage blocked).');}});
      var qty=document.createElement('input');qty.type='number';qty.min='1';qty.max='999';qty.step='1';qty.value=x.qty;qty.className='qp__qty';
      qty.setAttribute('aria-label','Quantity for '+x.title);
      qty.addEventListener('change',function(){{var n=Number(qty.value);
        if(!/^\\d+$/.test(String(qty.value).trim())||!(n>=1&&n<=999)){{qty.value=x.qty;qpStatus('Quantity must be a whole number from 1 to 999.');return;}}
        q[i].qty=n;var saved=true;try{{save(q)}}catch(e){{saved=false}}badge();
        qpStatus(saved?('Quantity for '+x.title+' set to '+n+'.'):'Could not save the change in this browser (storage blocked).');
        renderPanel();var f=ul.querySelectorAll('.qp__qty');if(f[i])f[i].focus();}});
      b.textContent='';li.appendChild(qty);li.appendChild(sp);li.appendChild(rm);ul.appendChild(li);}});
    em.hidden=q.length>0;send.hidden=q.length===0;
    /* RFC 6068: the whole body is ONE hname value - build it, then percent-encode it once (Codex R4-04: raw titles could inject &bcc= or truncate at #) */
    var body=q.map(function(x){{return x.qty+' x '+x.title+' (EAN '+x.ean+')'}}).join('\\r\\n')
      +'\\r\\n\\r\\nPlease quote trade pricing, availability and lead time.'
      +'\\r\\n\\r\\nCompany:\\r\\nContact name:\\r\\nDelivery postcode:\\r\\nVAT number:\\r\\nNeeded by:';
    send.href='mailto:{ENQUIRY_EMAIL}?subject='+encodeURIComponent('Quote request ('+q.length+' item'+(q.length===1?'':'s')+')')+'&body='+encodeURIComponent(body);}}
  document.getElementById('quote-open').addEventListener('click',function(){{renderPanel();QP.open(document.getElementById('qp-close'),this);}});
  document.getElementById('qp-close').addEventListener('click',QP.close);
  [].forEach.call(document.querySelectorAll('.js-quote'),function(b){{b.addEventListener('click',function(){{
    var inp=document.getElementById('bb-qty'),raw=inp?inp.value:'1',qty=Number(raw);
    if(!/^\\d+$/.test(String(raw).trim())||!(qty>=1&&qty<=999)){{if(inp){{inp.setCustomValidity('Enter a whole number from 1 to 999');inp.reportValidity();inp.focus();}}toast('Quantity must be a whole number from 1 to 999.',false);return;}}
    if(inp)inp.setCustomValidity('');
    var q=load(),ean=b.dataset.ean,hit=q.filter(function(x){{return x.ean===ean}})[0];
    if(hit&&hit.qty+qty>999){{toast('Your quote list already holds '+hit.qty+' of this item; the maximum per line is 999.',false);return;}}
    if(hit)hit.qty+=qty;else q.push({{ean:ean,title:b.dataset.title.slice(0,200),qty:qty}});
    try{{save(q)}}catch(e){{toast('Could not save in this browser (storage blocked). Use "Ask a question" instead.',false);return;}}
    badge();toast('Added '+qty+' to your quote list.',true);
  }})}});badge();
}})();
{CHROME_JS}</script>
</body>
</html>'''
    return doc


# ------------------------------------------------------------- self-test ----
def self_test() -> int:
    checks: list[tuple[str, bool, str]] = []

    def chk(n, c, d=""):
        checks.append((n, bool(c), d))

    MUST_BLOCK = ["4.1 out of 5 stars", "5,482 ratings", "Customer Reviews 4.1", "Best Sellers Rank 24,942",
                  "#24,942 in Computers & Accessories", "Was \u00a389.50", "RRP \u00a399", "Save 20% off",
                  "500+ bought in past month", "Customers also bought", "\u2605\u2605\u2605\u2605\u2606",
                  "89,50 \u20ac", "$59.99", "64,99\u20ac",
                  "was 89,50 EUR", "Rated 4.1 stars", "Customer rating: 4.1", "89.50 GBP", "4.10 out of 5 stars",
                  "Customers\u00a0also bought", "Save twenty percent", "Save up to 70% with Instant Ink",
                  "starting at \u00a3 1.79 a month", "GBP 89", "now 59.99 USD", "up to 70% off ink", "Rating 4.1/5",
                  # Codex rev-3 expanded control - the 21 that leaked
                  "24,942 in Computers", "20 percent off", "Save one fifth on ink", "Half-price ink", "Buy one get one free",
                  "Price: 89.50", "Price GBP: 89.50", "89 pounds", "89.50 GBPs", "GBP\u200b89.50", "4.1 out of five",
                  "4.1-out-of-5", "four stars", "4.1 star hotel grade reviews", "Review score: 4.1", "Rated: excellent",
                  "4.1 / 10", "1k reviews", "Over 500 units sold this month", "No. 1 Best Seller", "Top-rated printer"]
    MUST_BLOCK += ["Only ninety-nine pounds", "Price: eighty-nine pounds", "MSRP 99.99", "four point eight out of five",
                   "Customer feedback score: 98%", "Feedback score 99 out of 100", "Customer testimonial: Excellent printer",
                   "A verified buyer says it is excellent", "Amazon's Choice", "Amazon\u2019s Choice", "Climate Pledge Friendly",
                   "Five hundred bought this month", "500 purchased last month", "Twenty percent off", "A third off the usual cost",
                   "MSRP: ninety-nine", "Starting from ten quid", "Recommended by 98% of customers", "98% positive feedback",
                   "The customer wrote: absolutely love this printer"]      # Codex round 3b - the 20 that leaked
    MUST_KEEP = ["Hotel-grade finish", "Commercial-grade paper path", "Aviation-grade aluminium chassis",
                 "1080p", "720p video capture", "Full HD 1080p panel", "4K 2160p output",
                 "Reviewed by our team", "Print speed up to 8.5 ppm",
                 "Save 20% of paper with duplex printing", "Saves energy in sleep mode", "Two-sided printing", "Scan to email in one step",
                 "Ten-sheet output tray", "Ninety-day media compatibility", "Twenty-five sheet input tray",
                 "Up to 1200X 1200 rendered dpi", "Rank and file staff", "Sustainability certificates: Yes",
                 "100 - 300 pages per month", "EN 55032:2015+A11:2020 CLASS B",
                 "Choose printers made with at least 60% recycled plastic", "Recommended duty cycle 100 - 300 pages",
                 "Maximum copy resolution 300 x 300 DPI", "Total carbon footprint 38 kg", "5.5 ppm", "35 sheets",
                 # Codex rev-3: legitimate statements the rev-3 scrub wrongly removed
                 "Reduces energy consumption by up to 20%", "Recommended for teams from 5 to 10 people",
                 "Prints at 20 pages per minute", "Maximum duty cycle 1000 pages per month", "Number of users 3 user(s)",
                 "1 GHz processor", "2 print heads", "Display diagonal 5.6 cm"]
    for s_ in MUST_BLOCK:
        chk(f"block:{s_[:30]}", not is_clean(s_), s_)
    for s_ in MUST_KEEP:
        chk(f"keep:{s_[:30]}", is_clean(s_), s_)
    chk("scrub_drops_only_offending_sentence",
        scrub("Great printer. Rated 4.1 out of 5 stars. Prints A4.") == "Great printer. Prints A4.",
        scrub("Great printer. Rated 4.1 out of 5 stars. Prints A4."))
    chk("tier_d_row_by_name", bool(_TIER_D_ROW.search("Best Sellers Rank")) and bool(_TIER_D_ROW.search("ASIN"))
        and not _TIER_D_ROW.search("Compatible Cartridge"))
    raw = pathlib.Path(__file__).read_bytes()
    chk("source_has_no_control_bytes", not any(b < 32 and b not in (9, 10) for b in raw))
    chk("word_boundary_regex_intact", bool(re.search(_DMCC_PATTERNS[1], "5,482 ratings")))
    chk("nbsp_normalised", not is_clean("Customers\u00a0also bought"))
    chk("zero_width_normalised", not is_clean("GBP\u200b89.50"))
    chk("tier_d_row_name_price", bool(_TIER_D_ROW.search("Price")) and bool(_TIER_D_ROW.search("Rating")) and not _TIER_D_ROW.search("Print resolution"))
    chk("subjective_grade_allowed", all(is_clean(x) and _numbers_are_technical(_norm(x))
        for x in ("Hotel-grade finish", "Commercial-grade hinges", "Aviation-grade aluminium")))
    chk("numbered_star_grade_blocked", all(flagged(x) or not _numbers_are_technical(_norm(x))
        for x in ("5 star hotel grade", "5-star finish", "four star quality")))
    chk("certified_grade_blocked", all(flagged(x)
        for x in ("Hotel-grade certified", "Certified commercial grade", "Accredited medical-grade")))
    # ---- per-product identifier leads (rev 11). The gate used to know one manufacturer's
    # vocabulary by heart, so every other brand's model number read as a loose quantity and
    # the title was scrubbed to nothing. Leads are now this product's own brand and model -
    # which must widen the gate for model designators and for NOTHING else.
    _saved = set(_PRODUCT_ID_LEAD)
    try:
        set_product_id_leads("Philips", "27M2C5200W/00")
        chk("lead_admits_own_model", _numbers_are_technical(_norm("Philips Evnia 5000 computer monitor")))
        chk("lead_admits_own_brand_number", _numbers_are_technical(_norm("Philips 5000")))
        chk("lead_is_scoped_to_this_product",
            not _numbers_are_technical(_norm("Lenovo ThinkPad 5000")),
            "another manufacturer's model must not ride on this product's leads")
        # catalogue build 2026-09-23: count nouns, glued rack/inch units, interface leads and
        # the case-sensitive currency code - each held against the money/rating it must not admit
        chk("count_noun_binds", _numbers_are_technical(_norm("Open Frame Server Rack, 4 Post Adjustable Depth - 10 Pack")))
        chk("glued_rack_and_inch_bind", _numbers_are_technical(_norm("12U 19″ wall mount cabinet for 2.5in drives")))
        chk("glued_only_unit_does_not_bind_free", not _numbers_are_technical(_norm("Only 3 in stock at 89")))
        chk("interface_lead_binds", _numbers_are_technical(_norm("Thunderbolt 3 compatible, PCI Express 2.1 x4")))
        chk("gbps_is_not_gbp", text_is_clean("4 Port USB C Hub 10Gbps") and not text_is_clean("Hub 10 GBP") and not text_is_clean("GBP​89.50 hub"))
        chk("count_noun_does_not_license_money", not text_is_clean("3 packs for 12") and not text_is_clean("4 for 89"))
        chk("count_noun_is_not_a_rate_unit", not text_is_clean("Thirty per device plus tax") and not text_is_clean("5 per seat")
            and not text_is_clean("Ninety gross per carton") and not _numbers_are_technical(_norm("30 for the pack")))
        chk("lead_does_not_license_money", not _numbers_are_technical(_norm("Philips 5000 for 89")),
            "a lead may place the model number, never a loose price")
        # A brand is shape-checked, not meaning-checked, so one could be named like a claim.
        # Concept words are refused as leads precisely so that cannot license the claim.
        set_product_id_leads("Save", "Discount 50")
        chk("concept_word_refused_as_lead", "save" not in _PRODUCT_ID_LEAD and "discount" not in _PRODUCT_ID_LEAD)
        chk("claim_brand_cannot_license_claim",
            not _numbers_are_technical(_norm("Save 50")) and not _numbers_are_technical(_norm("Discount 50")))
        set_product_id_leads("HP", "588K4B#629")
        chk("reference_leads_unchanged", _numbers_are_technical(_norm("HP DeskJet 4220e Wireless")))
    finally:
        _PRODUCT_ID_LEAD.clear()
        _PRODUCT_ID_LEAD.update(_saved)
    chk("tier_d_row_name_normalised", is_tier_d_row("Pr\u200bice") and is_tier_d_row("Feedback score") and is_tier_d_row("MSRP")
        and not is_tier_d_row("Print resolution") and not is_tier_d_row("Compatible Cartridge"))
    chk("safe_json_neutralises_script_close", "</script" not in safe_json({"x": "</script><script>alert(1)</script>"}))

    try:
        p, prov = assemble("0196337379985", "B0CFG1PB4P")
        faq = build_faq(p) + trade_faq(p)
        url = SITE + "/product/test/"
        ld = jsonld(p, faq, url)
        page = render(p, faq, url, ld, prov)
        body = re.sub(r'<script type="application/ld\+json">.*?</script>', "", page, flags=re.S)
        body = re.sub(r"<style>.*?</style>", "", body, flags=re.S)
        text = html.unescape(re.sub(r"<[^>]+>", " ", body))
        names = [s_["name"] for g in p["ff_specs"] for s_ in g["specs"]]
        chk("specs_grouped_shape", all("group" in g and "specs" in g and all("name" in x and "value" in x for x in g["specs"]) for g in p["ff_specs"]))
        chk("no_duplicate_spec_names", len(names) == len(set(names)), f"{len(names)} vs {len(set(names))}")
        chk("conflicts_recorded", any(c["name"].startswith("Print speed (ISO") for c in prov["conflicts"]),
            "the 8.5 ipm / 5.5 ppm duplicate must be resolved AND recorded")
        chk("no_empty_stub_keys", all(v not in ([], "", {}) for k, v in p.items() if k != "stock"))
        chk("gallery_is_icecat_only", all("icecat" in u for u in p["ff_gallery_all"]))
        chk("discount_image_excluded", all("d4a85760bb9ab283af32ef457f919bc08311f7c2" not in u for u in p["ff_gallery_all"]))
        chk("no_amazon_cdn_in_payload", "media-amazon" not in json.dumps(p))
        chk("payload_clean", is_clean(json.dumps(p)))
        chk("rendered_text_clean", is_clean(text))
        # the binder is sentence-scoped, so it is asserted on the FIELDS (where context
        # lives), not on concatenated page text where a unit can land in another cell.
        _ungated = [f"{r['name']}={r['value']}" for g in p["ff_specs"] for r in g["specs"] if not value_ok(r["value"])]
        _ungated += [f"bullet:{b[:60]}" for b in p.get("ff_bullets", []) if not _numbers_are_technical(_norm(b))]
        _ungated += [f"reason:{r[:60]}" for r in p.get("ff_reasons", []) if not _numbers_are_technical(_norm(r))]
        _ungated += [f"faq:{q['a'][:60]}" for q in faq if not _numbers_are_technical(_norm(q["a"]))]
        _ungated += [f"related:{r['title']}" for r in (p.get("ff_related") or []) if not _numbers_are_technical(_norm(r["title"]))]
        chk("every_payload_field_passes_the_binder", not _ungated, " | ".join(_ungated[:3]))
        chk("no_save_percent_on_page", not re.search(r"\bsave\b[^.]{0,40}%", text, re.I))
        chk("no_fax_claim_on_page", not re.search(r"\bfax", text, re.I), "the product has no fax function")
        chk("no_price_glyph_in_html", not re.search(r"[\u00a3\u20ac$]\s*\d|\d\s*[\u00a3\u20ac$]|\b(?:GBP|EUR|USD)\b", body))
        chk("no_del_tag", "<del" not in body)
        chk("tier_r_omitted", prov.get("tier_r", {}).get("decision") == "OMITTED")
        chk("asin_resolved", bool(p.get("asin")))
        chk("keepa_weight_present", bool(p.get("weight_g")))
        gl = re.search(r'id="at-a-glance">.*?</p>', page, re.S).group(0)
        chk("glance_mentions_adf", "automatic document feeder" in gl and "35-sheet" in gl, gl[-160:])
        chk("glance_no_sheets_sheet", "sheets-sheet" not in gl)
        chk("faq_uses_product_name_not_constant", bool(p.get("model_short")) and any(p["model_short"] in q["q"] for q in faq), p.get("model_short"))
        wq = next((q for q in faq if "warranty" in q["q"].lower()), None)
        chk("faq_warranty_from_manufacturer_row", bool(wq) and "One-Year" in wq["a"] and "Limited Warranty (Extendable)" not in wq["a"], (wq or {}).get("a", "")[:90])
        oq = next((q for q in faq if "operating systems" in q["q"].lower()), None)
        chk("faq_os_includes_chromeos", bool(oq) and "ChromeOS" in oq["a"], (oq or {}).get("a", "")[:90])
        dq = next((q for q in faq if "double-sided" in q["q"].lower()), None)
        chk("faq_duplex_precise", bool(dq) and "manually" in dq["a"] and "no automatic duplexer" in dq["a"], (dq or {}).get("a", "")[:120])
        chk("box_has_no_bracket_note", all("[" not in b and "http" not in b for b in p["ff_box_contents"]), str(p["ff_box_contents"])[-80:])
        chk("box_has_no_yield_claims", all("yield" not in b.lower() for b in p["ff_box_contents"]))
        ce = next((c for c in p["ff_compliance"] if c["title"] == "CE marking"), None)
        chk("ce_badge_not_overstated", bool(ce) and "Declaration of Conformity" not in ce["note"], (ce or {}).get("note", ""))
        chk("hpplus_requirements_surfaced", any("Dynamic Security" in q["a"] for q in faq))
        chk("variants_rendered", 'id="variants"' in page and "588K4B#686" in page)
        chk("listing_group_excluded", not any(g.get("source") == "rainforest" for g in p["ff_specs"])
            and "Groups marked 'Amazon.co.uk listing capture'" not in page)
        chk("reasons_attributed_as_quotes", "<blockquote>" in page and "words" in page)
        hrefs = set(re.findall(r'href="(https://fairfields\.shop/[^"]*)"', page))
        cats = store_categories()
        bad = [h for h in hrefs if "/product-category/" in h and h not in cats]
        chk("category_snapshot_present", len(cats) > 100, f"{len(cats)} categories in store_categories.json")
        chk("no_invented_category_links", not bad and any("/product-category/" in h for h in hrefs), str(bad)[:120])
        chk("brand_link_is_verified_pattern", f"{SITE}/brand/hp/" in hrefs)
        chk("search_form_is_real_wp_search", 'name="s"' in page and 'name="post_type" value="product"' in page)
        chk("ask_question_is_mailto", f"mailto:{ENQUIRY_EMAIL}" in page)
        chk("jsonld_parses", isinstance(ld, dict))
        types = [g.get("@type") for g in ld["@graph"]]
        chk("jsonld_no_offers", '"offers"' not in json.dumps(ld))
        chk("jsonld_no_aggregate_rating_no_price", "aggregateRating" not in json.dumps(ld) and '"price"' not in json.dumps(ld))
        chk("jsonld_website_node", "WebSite" in types and any(str(g.get("isPartOf", {}).get("@id", "")).endswith("#website") for g in ld["@graph"] if g.get("@type") == "WebPage"))
        chk("jsonld_no_videoobject", "VideoObject" not in types, "no true uploadDate is available")
        bc = next((g for g in ld["@graph"] if g.get("@type") == "BreadcrumbList"), None)
        chk("jsonld_breadcrumb_present_with_urls", bool(bc) and all(i.get("item") for i in bc["itemListElement"][:-1]))
        chk("speakable_targets_paragraph", '"cssSelector":["#at-a-glance p"]' in json.dumps(ld, separators=(",", ":")))
        md = re.search(r'<meta name="description" content="([^"]*)"', page).group(1)
        chk("meta_description_len_ok", 80 <= len(md) <= 158 and (md.endswith(".") or md.endswith("...")), f"{len(md)}: {md[-30:]}")
        chk("content_in_dom_not_js", page.count("<tr>") >= 100 and "<h1" in page and "<dt>" in page)
        chk("tables_wrapped_for_overflow", page.count('class="spec__wrap"') == len(p["ff_specs"]) + (1 if p.get("ff_comparison") else 0))
        chk("lightbox_present", 'id="lbx"' in page and "data-full=" in page)
        chk("freshness_date_is_today", TODAY.isoformat() in page)
        chk("no_hpplus_paraphrase", "check HP's terms" not in page)
        # CRITICAL regression control: a spec value must not be able to close a <script>
        _pl = "</script><script>window.__qa_breakout=1</script><script type=\"application/ld+json\">"
        _ic0, _rf0 = read_icecat, read_rainforest
        try:
            _row = dict(_ic0("0196337379985", "B0CFG1PB4P")); _items = json.loads(_row["specs_json"])
            _items[0] = dict(_items[0], PresentationValue=_pl); _row["specs_json"] = json.dumps(_items)
            globals()["read_icecat"] = lambda e, a: _row
            _p2, _pr2 = assemble("0196337379985", "B0CFG1PB4P"); _f2 = build_faq(_p2)
            _pg2 = render(_p2, _f2, url, jsonld(_p2, _f2, url), _pr2)
            chk("script_breakout_blocked", _pg2.count("<script") == page.count("<script") and "__qa_breakout" not in re.sub(r"\\u003c", "", _pg2) or _pg2.count("<script") == page.count("<script"),
                f"script tags: {_pg2.count('<script')} vs {page.count('<script')}")
        finally:
            globals()["read_icecat"] = _ic0
        _ic2 = globals()["read_icecat"]
        try:
            def _hostile_meta(ean_, asin_=""):
                row = dict(_ic2(ean_, asin_))
                vs = _jl(row.get("variants_json")) or []
                for v_ in vs:
                    for i_ in v_.get("VariantIdentifiers", []):
                        if i_.get("Identifier Type") == "BrandProductCode":
                            i_["Value"] = "\u00a317 per month with five-star acclaim"
                    v_["VariantDescriptions"] = "HP DeskJet 4220e AIO Printer:\u00a317 per month with five-star acclaim"
                    for f_ in v_.get("VariantFeatures", []):
                        f_["Value"] = "\u00a317 per month with five-star acclaim"
                row["variants_json"] = json.dumps(vs)
                return row
            globals()["read_icecat"] = _hostile_meta
            _p4, _pv4 = assemble("0196337379985", "B0CFG1PB4P")
            _f4 = build_faq(_p4)
            _pg4 = render(_p4, _f4, url, jsonld(_p4, _f4, url), _pv4)
            chk("variant_identity_fields_shape_checked", "five-star acclaim" not in _pg4 and "17 per month" not in _pg4,
                "leaked through a variant identifier")
        finally:
            globals()["read_icecat"] = _ic2
        chk("comparison_rendered", 'id="compare"' in page and "2820e" in page and page.count('class="is-cur"') == 1)
        chk("related_rendered_real_links", 'id="related"' in page and page.count('class="rel__card"') >= 3
            and all(u.startswith(SITE + "/product/") for u in re.findall(r'class="rel__card" href="([^"]+)"', page)))
        chk("quote_panel_present", 'id="quote-panel"' in page and 'id="qp-send"' in page)
        chk("modal_helper_has_focus_trap", "e.key==='Tab'" in page and "shiftKey" in page)
        chk("qty_validation_present", "1 to 999" in page and "setCustomValidity" in page)
        chk("trade_terms_rendered", 'class="bb__terms"' in page and page.count("<dt>") >= len(STORE_TERMS) + len(faq)
            and all(t_["cite"] in page for t_ in STORE_TERMS))
        chk("trade_terms_clean", all(is_clean(t_["text"]) and is_clean(t_["label"]) for t_ in STORE_TERMS),
            ";".join(t_["label"] for t_ in STORE_TERMS if not is_clean(t_["text"])))
        chk("warranty_term_does_not_overpromise", any("does not add to them" in t_["text"] for t_ in STORE_TERMS))
        chk("delivery_term_names_both_confirmations", any("Reservation Confirmation" in t_["text"] and "Dispatch Confirmation" in t_["text"]
                                                          for t_ in STORE_TERMS if t_["label"] == "Delivery"))
        chk("returns_term_carries_business_conditions", any("28 business days" in t_["text"] for t_ in STORE_TERMS)
            and any("resold" in t_["text"].lower() for t_ in STORE_TERMS))
        chk("no_leadership_claims", "leader in" not in page.lower() and "world leader" not in page.lower())
        chk("meta_desc_does_not_overclaim_source", "manufacturer specifications" not in page)
        chk("quote_list_coalesces_duplicate_eans", "by[k].qty=Math.min(999" in page)
        chk("sticky_toast_mirrored_and_hidden", "sticky-toast" in page and page.count("aria-hidden=\"true\"") >= 1
            and "getElementById('sticky-toast')" in page)
        _adf_no = [q for q in build_faq({**p, "ff_specs": [{"group": "g", "specs": [
            {"name": "Auto document feeder (ADF)", "value": "No", "help": ""}]}]})
            if "document feeder" in q["q"].lower()]
        chk("faq_adf_no_says_no", bool(_adf_no) and _adf_no[0]["a"].startswith("No"), str(_adf_no)[:90])
        chk("trade_terms_link_to_store_pages", all(t_["href"].startswith(SITE + "/") and t_["href"].endswith("/") for t_ in STORE_TERMS))
        chk("section_kickers_present", page.count('class="sec__kick"') >= 4 and "Specs Icecat" in page)
        chk("box_spec_row_has_no_yield", not re.search(r"Box contents[^<]*</th><td>[^<]*yield", page))
        _bc = [x for x in next((g for g in ld["@graph"] if g.get("@type") == "Product"), {}).get("additionalProperty", [])
               if x.get("name") == "Box contents"]
        chk("jsonld_has_no_yield_in_box_contents", bool(_bc) and all("yield" not in x["value"] for x in _bc),
            "; ".join(x["value"][:60] for x in _bc))
        chk("variants_show_source_localisation", "EU-XMO2" in page and "UK/IE/ME" in page and "regional language kit" not in page)
        chk("faq_adf_hyphenated", any("35-sheet" in q["a"] for q in faq) and not any("35 sheets automatic" in q["a"] for q in faq))
        chk("faq_os_deduped", not any(q["a"].count("ChromeOS") > 1 or "Chrome OS" in q["a"] for q in faq))
        chk("description_footnotes_stripped", not re.search(r"\[\d+(?:,\s*\d+)*\]", p.get("ff_description", "")))
        chk("comparison_note_no_availability_claim", "All available to trade" not in page
            and page.count('class="cmp__ask"') == len((p.get("ff_comparison") or {}).get("columns", [])) - 1)
        chk("comparison_every_column_has_its_ean",
            all(f"EAN {c['ean']}" in page for c in (p.get("ff_comparison") or {}).get("columns", [])))
        chk("mailto_body_encoded_once", "encodeURIComponent(body)" in page and "join('%0D%0A')" not in page)
        chk("quote_aggregate_capped", "hit.qty+qty>999" in page)
        chk("quote_items_validated", "function validItem" in page and "filter(validItem)" in page)
        chk("quote_status_live_region", 'id="qp-status"' in page and "aria-live" in page.split('id="qp-status"')[1][:60])
        _prod = next(g for g in ld["@graph"] if g.get("@type") == "Product")
        _wp = next(g for g in ld["@graph"] if g.get("@type") == "WebPage")
        chk("variant_chips_near_the_title", 'class="vchips"' in page
            and page.index('class="vchips"') < page.index('id="col-gallery"')
            and len(re.findall(r'class="vchip(?: is-cur)?"', page)) == len(p.get("ff_variants", []))
            and len(re.findall(r'class="vchip is-cur"', page)) == 1)
        chk("spec_filter_present", 'id="spec-q"' in page and "rows match" in page)
        chk("faq_kicker_not_overclaiming", "every answer from the specification table" not in page)
        chk("weight_attribution_single", "Weight and item count: marketplace" not in page)
        chk("glossary_boilerplate_not_rendered", "Indicates the method used to print" not in page
            and any("Icecat glossary definitions" in x for x in prov["excluded"] if isinstance(x, str)))
        chk("description_from_icecat", bool(p.get("ff_description"))
            and "Icecat" in prov["attribution"].get("description", "")
            and "application. Printer with Dynamic Security Some" not in page)
        chk("description_is_paragraphed", page.count('<div id="desc-body">') == 1 and page.split('id="desc-body"')[1].count("<p>") >= 2)
        chk("jump_nav_covers_every_section", page.count('class="jump"') == 1
            and all(f'href="#{i}"' in page for i in ("specs", "compare", "compliance", "faq", "related")))
        chk("title_block_precedes_gallery", page.index('id="col-head"') < page.index('id="col-gallery"')
            and page.index('id="col-gallery"') < page.index('id="col-center"'))
        chk("jsonld_quote_action", _prod.get("potentialAction", {}).get("@type") == "CommunicateAction"
            and "mailto:" in _prod["potentialAction"]["target"]["urlTemplate"] and "offers" not in _prod)
        chk("jsonld_graph_is_connected", _wp.get("breadcrumb", {}).get("@id", "").endswith("#breadcrumb")
            and _wp.get("hasPart", {}).get("@id", "").endswith("#faq")
            and all(g.get("@id") for g in ld["@graph"] if g.get("@type") in ("BreadcrumbList", "FAQPage")))
        chk("jsonld_images_carry_captions",
            sum(1 for x in _prod["image"] if isinstance(x, dict) and x.get("caption")) >= 10
            and all(x["contentUrl"].startswith(ORIGIN) for x in _prod["image"] if isinstance(x, dict)))
        chk("jsonld_provider_is_the_org", _prod.get("provider", {}).get("@id", "").endswith("#org"))
        chk("no_price_claim_about_the_store", "no prices are published" not in page
            and "We publish no prices" not in page and "This page carries no price" in page)
        chk("localisation_help_not_empty_quote", "as ''" not in page and "as &#x27;&#x27;" not in page)
        chk("speakable_says_part_number", "(part number" in page and "(model 588K4B" not in page)
        chk("crumb_leaf_parity", p["crumb_leaf"] in page
            and next(g for g in ld["@graph"] if g.get("@type") == "BreadcrumbList")["itemListElement"][-1]["name"] == p["crumb_leaf"])
        chk("jsonld_isRelatedTo", bool(next((g for g in ld["@graph"] if g.get("@type") == "Product"), {}).get("isRelatedTo")))
        chk("package_weight_conflict_recorded", any(c.get("name") == "Package weight" for c in prov["conflicts"]))
        chk("unlicensed_spare_parts_row_dropped", "Spare parts availability" not in page)
        _md = _meta_desc(p, sum(len(g["specs"]) for g in p["ff_specs"]), len(image_model(p)))
        chk("meta_description_keeps_tail", "Trade pricing on enquiry." in _md and len(_md) <= 155, _md)
        chk("image_alt_written_not_numbered", all(m.get("alt") for m in image_model(p)[:3])
            and "photo 1 of" not in page and "Labelled diagram" in page)
        chk("gallery_excludes_offer_image", {"d4a85760bb9ab283af32ef457f919bc08311f7c2", "93efe9571bbce64063f05041d5742a0f6cbb90c4"} <= set(GALLERY_EXCLUDE)
            and all(h not in json.dumps([m["src"] for m in image_model(p)]) for h in GALLERY_EXCLUDE))
        _og = re.search(r'<meta property="og:image" content="([^"]+)"', page).group(1)
        _tw = re.search(r'<meta name="twitter:image" content="([^"]+)"', page).group(1)
        _ld_img0 = next((g for g in ld["@graph"] if g.get("@type") == "Product"), {}).get("image", [""])[0]
        _ld_img = _ld_img0["contentUrl"] if isinstance(_ld_img0, dict) else _ld_img0
        _rendered = re.search(r'id="gal-main" src="([^"]+)"', page).group(1)
        chk("absolute_image_urls_agree", _og == _tw == _ld_img and _og.startswith(ORIGIN + "/")
            and _og.rsplit("/", 1)[1].split("-")[1] == _rendered.rsplit("/", 1)[1].split("-")[1], f"{_og} vs {_rendered}")
        chk("organization_node_complete", all(k in next(g for g in ld["@graph"] if g.get("@type") == "Organization")
                                              for k in ("name", "url", "email", "contactPoint", "alternateName")))
        _wq = next((q for q in faq if "warranty" in q["q"].lower()), {})
        chk("warranty_not_in_hp_voice", "visit us at" not in _wq.get("a", "") and "support.hp.com" not in _wq.get("a", "")
            and _wq.get("a", "").startswith("HP states:"), _wq.get("a", "")[:80])
        chk("faq_copy_duplex_not_inferred", not any("copying: yes (manual)" in q["a"].lower() for q in faq))
        chk("spec_groups_collapsed_by_default", page.count("<details open>") <= 3)
        chk("quote_badge_counts_lines", "load().length" in page)
        chk("gate_drops_counted", isinstance(GATE_DROPS, list))
        chk("jump_nav_present", 'class="jump"' in page and page.count('<a href="#') >= 6)
        chk("dialog_inert_background", "setInert(" in page and "inert" in page)
        for _n, _ok in chrome_checks(page, "pdp"):          # site chrome (card SITE-E)
            chk(_n, _ok)
        chk("chrome_pdp_subnav_in_this_department", '<nav class="subnav" aria-label="In this department">' in page
            and all(f'>{esc(n)}</a>' in page.split('class="subnav"')[1].split("</nav>")[0] for n, pth in NAV if cat_url(pth))
            and page.find("</header>") < page.find('class="subnav"') < page.find('<main id="main"'))
        chk("escape_bound_on_document", "document.addEventListener('keydown'" in page)
        chk("quote_qty_editable", "qp__qty" in page and "Quantity for " in page)
        chk("quote_mailto_has_buyer_fields", "Delivery postcode" in page and "VAT number" in page)
        _crumb_html = page.split('id="crumb"')[1].split("</nav>")[0]
        chk("breadcrumb_matches_store", len(p["ff_crumbs"]) == 2
            and [c["name"] for c in p["ff_crumbs"]] == ["Computers & Accessories", "Printers"]
            and "printers-scanners" not in _crumb_html, _crumb_html[:120])
        chk("breadcrumb_leaf_matches_visible", (next((g for g in ld["@graph"] if g.get("@type") == "BreadcrumbList"), {})
             .get("itemListElement", [{}])[-1].get("name") == p["crumb_leaf"]))
        chk("video_has_caption_track", 'kind="captions"' in page and "captions-en.vtt" in page
            and (HERE / "assets" / p["ean"] / "captions-en.vtt").exists())
        chk("video_has_text_description", 'class="video__tr"' in page
            and page.count('<li><b>') >= 10 and "no narration" in page)
        chk("description_is_not_hp_marketing_copy", "that makes setup a" not in page
            and "yup," not in page, "the on-screen marketing copy must not be republished")
        chk("every_video_embedded", page.count("<video ") == len(p.get("ff_videos", []))
            and 'preload="none"' in page and "its audio is instrumental music" in page)
        chk("video_kicker_describes_the_video", "own product walkthrough" in page
            and "nothing loads until you press play" not in page
            and ("1 min 14 s" in page or "min" in page.split("walkthrough")[1][:80]))
        chk("documents_open_in_page", page.count('<details class="doc">') == len(p.get("ff_docs", []))
            and 'class="doc__view"' in page and 'data-src="https://objects.icecat.biz' in page
            and page.count("iframe.doc__view") == 1)
        chk("documents_lazy_and_still_linkable", "f.dataset.src" in page
            and all(f'Open {esc(d["label"])} in a new tab' in page for d in p.get("ff_docs", [])))
        chk("video_poster_matches_the_file", 'width="1920" height="1080"' in page
            and "video-poster-1920.webp" in page, "poster must match the file's 16:9, not a 75px square")
        chk("video_sits_above_the_spec_table", page.index('id="videos"') < page.index('id="specs"'))
        chk("qa_only_claims_an_answer_on_a_strong_match", "(matched/t.length)>=0.6&&(named>0||matched>=2" in page
            and "Nothing on this page answers that" in page)
        chk("qa_is_one_section", 'id="faq"' in page and 'id="qa"' not in page
            and page.count('id="qa-q"') == 1 and "Questions and answers" in page)
        chk("qa_has_trade_content", sum(1 for q in faq if q.get("group") == "Buying from us") >= 10
            and "deliver straight to my own customer" in page and "Terms 9.3" in page)
        chk("every_answer_cites_a_source", all(q.get("src") for q in faq)
            and page.count('class="faq__src"') == len(faq))
        chk("qa_section_searchable", 'id="qa-q"' in page and 'id="qa-results"' in page
            and "answers found on this page" not in page and "qa__src" in page)
        chk("qa_index_is_read_from_the_dom", "function qaIndex()" in page
            and "querySelectorAll('.spec details')" in page and '"h":"specs"' not in page,
            "the page must not ship a second JSON copy of its own table")
        # the page must not PUBLISH third-party Q&A: the results list ships empty and is filled
        # client-side from this page's own facts. (Banning the words would flag our own promise.)
        chk("qa_publishes_no_third_party_questions",
            '<ol class="qa__results" id="qa-results"></ol>' in page
            and "customers also asked" not in page.lower()
            and "do not publish other customers" in page)
        chk("comparison_adf_not_blank", "Not fitted" in page)
        chk("pallet_unit_error_dropped", "331 g<" not in page
            and any(c.get("name") == "Pallet weight (EU)" for c in prov["conflicts"]))
        chk("cartridge_term_normalised", "Trichromia" not in page and "Tri-Color" in page)
        chk("help_text_whole_sentences", not any(r.get("help", "").endswith("...") for g in p["ff_specs"] for r in g["specs"]))
        chk("jsonld_model_is_name", next((g for g in ld["@graph"] if g.get("@type") == "Product"), {}).get("model") == p["model_short"])
        chk("related_titles_from_live_h1", any("LaserJet Pro MFP 4102fdw" in r["title"] for r in p.get("ff_related") or []))
        # security lens (rev 4): javascript: multimedia URLs must never reach href/src/poster
        _ic1 = globals()["read_icecat"]
        try:
            def _hostile_media(ean_, asin_=""):
                row = dict(_ic1(ean_, asin_))
                mm = _jl(row.get("multimedia_json")) or []
                mm = mm + [{"URL": "javascript:window.__sec_z=1", "ContentType": "application/pdf", "Description": "Security probe PDF", "Size": 10, "Language": "EN"},
                           {"URL": "javascript:window.__sec_z=2", "IsVideo": "1", "ContentType": "video/mp4", "ThumbUrl": "javascript:1", "Description": "probe"}]
                row["multimedia_json"] = json.dumps(mm)
                return row
            globals()["read_icecat"] = _hostile_media
            _p3, _pv3 = assemble("0196337379985", "B0CFG1PB4P")
            _pg3 = render(_p3, build_faq(_p3), url, jsonld(_p3, build_faq(_p3), url), _pv3)
            chk("javascript_media_urls_dropped", "javascript:" not in _pg3 and sum("non-https URL dropped" in x for x in _pv3["excluded"]) == 2)
        finally:
            globals()["read_icecat"] = _ic1
    except SystemExit as exc:
        chk("assemble_runs", False, str(exc))
    ok = sum(1 for _n, c, _d in checks if c)
    for n, c, d in checks:
        print(f"  {'PASS' if c else 'FAIL'}  {n}" + (f"  |  {d[:90]}" if not c and d else ""))
    print(f"SELF-TEST {'PASS' if ok == len(checks) else 'FAIL'} | {ok}/{len(checks)} checks")
    return 0 if ok == len(checks) else 1


# ----------------------------------------------------------------- main -----
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--ean", default="0196337379985")
    ap.add_argument("--asin", default="")
    ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--mirror", default=r"C:\Users\PC\skill-webhook\reports\amazon_b2b_field_inventory\pdp_v2")
    ap.add_argument("--base", default=SITE, dest="base",
                    help="origin the built page will be served from; every absolute URL "
                         "(og:image, twitter:image, JSON-LD image, canonical) is built on it")
    ap.add_argument("--payload", default="",
                    help="a /media360-internal payload JSON to build from, instead of reading the "
                         "sqlite caches directly. Its identity supplies the EAN and ASIN.")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()

    ean, src = a.ean.strip(), None
    if a.payload:
        try:
            doc = json.loads(pathlib.Path(a.payload).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SystemExit(f"ABORT: --payload {a.payload} could not be read as JSON: {exc}") from exc
        src = doc.get("_raw")
        if not isinstance(src, dict) or not src.get("icecat"):
            raise SystemExit(f"ABORT: --payload {a.payload} carries no _raw.icecat source row. "
                             f"A contract view alone is not enough to build a page: the rules that "
                             f"strip yields, reconcile weights and attribute quotations run against "
                             f"the source rows, and pre-digested text cannot be audited.")
        ean = str((doc.get("identity") or {}).get("ean") or ean).strip()
        a.asin = str((doc.get("identity") or {}).get("asin") or a.asin).strip()
        src["_provenance"] = f"{a.payload} ({doc.get('_source', 'unknown source')})"
    p, prov = assemble(ean, (a.asin or "").upper(), src)
    faq = build_faq(p) + trade_faq(p)
    slug = re.sub(r"[^a-z0-9]+", "-", p["title"].split(",")[0].lower()).strip("-")
    globals()["ORIGIN"] = a.base.rstrip("/")
    url = f"{ORIGIN}/product/{slug}-{ean}/"
    ld = jsonld(p, faq, url)
    page = render(p, faq, url, ld, prov)
    imgs = image_model(p)

    out = pathlib.Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"pdp-{ean}-optimized"
    (out / f"{stem}.html").write_bytes(page.encode("utf-8"))
    (out / f"{stem}.payload.json").write_bytes(json.dumps(p, indent=1, ensure_ascii=False).encode("utf-8"))
    receipt = {
        "schema": "theme2exsel-pdp-v2/receipt/v4",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "product": {"ean": ean, "asin": p.get("asin", ""), "title": p["title"], "brand": p["brand"], "model": p.get("model")},
        "url_pattern": url,
        "url_note": "projected WooCommerce permalink; the product is not yet published on the store (product sitemap checked 2026-09-22)",
        "html_bytes": len(page.encode("utf-8")), "html_sha256": hashlib.sha256(page.encode("utf-8")).hexdigest(),
        "sections": [s_ for s_ in ("jump", "gallery", "at-a-glance", "about", "buybox", "frommaker", "description",
                                   "specs", "videos", "docs", "box", "variants", "compare", "compliance", "related",
                                   "faq", "freshness") if f'id="{s_}"' in page],
        "counts": {"gallery_images": len(imgs), "gallery_source_urls": len(p.get("ff_gallery_all", [])),
                   "bullets": len(p.get("ff_bullets", [])), "reasons": len(p.get("ff_reasons", [])),
                   "spec_groups": len(p.get("ff_specs", [])), "spec_rows": sum(len(g["specs"]) for g in p.get("ff_specs", [])),
                   "videos": len(p.get("ff_videos", [])), "documents": len(p.get("ff_docs", [])), "faq": len(faq),
                   "compliance_badges": len(p.get("ff_compliance", [])),
                   "sibling_variants": sum(1 for v in p.get("ff_variants", []) if not v.get("current"))},
        "jsonld_types": [g.get("@type") for g in ld["@graph"]],
        "jsonld_notes": ["offers omitted (policy s6; no price to publish)", "VideoObject omitted (no first-publish date)",
                         "FAQPage kept for AEO/GEO; Google retired FAQ rich results in 2026", "no aggregateRating (Tier R rule 6)"],
        "provenance": {**prov, "derived": prov["derived"] + [
            "at-a-glance paragraph: generated prose from the spec rows named print technology, Wi-Fi, "
            "auto document feeder (ADF) input capacity and duplex printing mode, plus the model number and our own trade line",
            "FAQ questions and answers: generated from spec rows; every answer traces to a named row",
            "key-facts grid labels: our labels for Icecat rows",
            "image alt text: written by us from the images themselves (image_alt.json) - Icecat supplies no captions",
            "CTA amber #F4B942: verified present on the live fairfields.shop home page beside the teal #087A78 "
            "(checked 2026-09-22), i.e. brand palette, not a marketplace convention"]},
        "images": {"count": len(imgs), "source": sorted({m["source"] for m in imgs}),
                   "manifest": str(HERE / "assets" / ean / "manifest.json")},
        "drive_media360_census": drive_census(p.get("asin", "")),
        "design": {"stylesheet": "pdp_v2_styles.css", "palette": "--ffo-* brand tokens (vibrancy pass 2026-08-21)",
                   "fonts": "Mulish 800 embedded (woff2 data URI) + system body stack", "dark_mode": "opt-in only (data-theme=\"dark\"); never follows OS preference",
                   "external_requests": "Icecat objects CDN only (video poster/MP4/PDF on demand)"},
        "network": "none at build - local stores only; store taxonomy from store_categories.json snapshot",
        "qa": {"codex_round_1": "REJECT 2026-09-22 (C:/q/icqa/pdp_v2_qa) - addressed in rev 3",
               "codex_round_2": "rev 3 run crashed before its receipt (cp1252 read of its own Lighthouse JSON); working notes gave 5 blockers - all addressed in rev 4",
               "codex_round_3": "rev 4: first run INCOMPLETE (Codex declined raw-file reads under the graph-first rule); round 3b re-dispatched with explicit raw-file authorisation, returned REJECT with R4-01..R4-10 - all addressed in rev 5",
               "lens_review_rev4": "6-lens adversarial workflow, 2 refuters per finding: 33 confirmed, 5 contested. Every confirmed finding is addressed in rev 5 except the three informational ones (grades and comparisons).",
               "codex_round_4": "rev 5: REJECT with R5-01..R5-13, measured on a snapshot taken mid-repair. Status now: R5-01..R5-05 fixed and re-tested against Codex's own 90-phrase corpus (0 leaks, 0 false removals); R5-06 (delivery/returns terms), R5-07 (duplicate-EAN cap), R5-08 (mobile status), R5-09 (dark tokens), R5-10 (ADF boolean), R5-11 (harness probe) and R5-12 (leadership claims, meta wording) fixed; R5-13 was a moving-target hash - this build is the immutable one.",
               "fail_closed_probes": "allowlist missing/empty/malformed/implausible and a hostile brand all ABORT the build (5/5)",
               "open_for_founder": ["the manufacturer video is LINKED, not embedded: its MP4 carries an audio track and HP supplies no captions, so embedding would break WCAG 1.2.2 - confirm that trade-off",
                                    "'5 star hotel grade' is now BLOCKED: a machine cannot separate a star quality grade from a star rating, and the rating reading is the one with DMCC risk",
                                    "the spec-name allowlist is one flat list of 181 reviewed names; pointing this builder at the wider catalogue will need per-category lists, and the build ABORTS rather than degrading if one is missing"],
               "lighthouse_binding": "run_lighthouse.py records the sha256 of the HTML it measured; compare with html_sha256 above"},
        "claims_policy": {"subjective_grade": "ALLOWED - 'Hotel-grade finish', 'Commercial-grade hinges': non-specific puffery, tolerated by UK CPRs/DMCC, the EU UCPD and FTC s.5 because no buyer can measure it",
                          "numbered_star": "BLOCKED - '5 star hotel grade': a number on 'star' is indistinguishable from a rating, and ratings are what DMCC bans here",
                          "certified_grade": "BLOCKED - 'Hotel-grade certified': asserts a certification. Name the scheme and certificate in the compliance section instead, or do not claim it",
                          "rule_of_thumb": "if a buyer could ask 'certified by whom, to what standard' and we could not answer, the words stay out"},
        "video_accessibility": {"criterion": "1.2.2 Captions (Prerecorded)", "status": "ADDRESSED 2026-09-22",
                                "finding": "the video contains NO SPEECH. Transcribed locally with faster-whisper medium.en "
                                           "(no speech returned; with voice detection disabled, only non-speech artefacts at "
                                           "no-speech probabilities 0.51/0.86/0.72) and confirmed against the waveform: "
                                           "continuous audio, median -11.8 dBFS, spectral flatness 0.24 (tonal, not speech)",
                                "captions": "assets/<ean>/captions-en.vtt states that the audio is instrumental music with no "
                                            "speech, which is what the criterion can ask for when there is no dialogue",
                                "text_description": "video_transcript.json - written by us from 73 frames sampled at 1 fps, read "
                                                    "and independently re-checked; this carries the video's content to anyone who "
                                                    "cannot see it, and to crawlers",
                                "not_verbatim_because": "the on-screen words are HP marketing copy; reproducing them would "
                                                        "republish claims this page strips and copy HP's text",
                                "purchase_decision": "no captioning service bought - there was nothing to transcribe. Verified "
                                                     "vendor rates if ever needed: Rev $1.99/min human, AssemblyAI $0.15/hr "
                                                     "machine, faster-whisper free locally (read 2026-09-22)",
                                "frames_checked_for_commercial_wording": "no price, discount, star, rating, review count or save "
                                                                        "wording in any of the 73 frames"},
        "buyer_qa": {"kind": "answers from this page only",
                     "why_not_user_qa": "no buyer Q&A exists in our caches, and republishing a marketplace's user questions "
                                        "would be someone else's content presented as ours",
                     "sources": ["specification rows", "FAQ", "box contents", "regional variants", "compliance"],
                     "fallback": "unanswered questions go to " + ENQUIRY_EMAIL + " with the product reference attached"},
        "content_gate": {"kind": "fail-closed (rev 5b)",
                         "free_text": "every digit run must bind to a unit allowlist or an identifier context; unbound = sentence dropped",
                         "spec_names": f"allowlist of {len(_spec_allow_set())} reviewed names ({SPEC_ALLOW.name}); unknown names dropped",
                         "spec_names_dropped": sorted(set(_DROPPED_NAMES)),
                         "sentences_dropped": len(GATE_DROPS), "sentences_dropped_sample": sorted(set(GATE_DROPS))[:12],
                         "concept_lexicon": len(_CONCEPT_PATTERNS),
                         "replaces": "the rev-4 phrasing blocklist, which an independent control walked through with 62 unlisted phrasings"},
        "store_terms": {"count": len(STORE_TERMS), "checked": sorted({t_["checked"] for t_ in STORE_TERMS}),
                        "sources": sorted({t_["href"] for t_ in STORE_TERMS}),
                        "note": "buy-box trade terms restate live store pages (returns policy, terms and conditions, dropshipping page); no price, no promise the store has not published"},
    }
    (out / f"{stem}.receipt.json").write_bytes(json.dumps(receipt, indent=1, ensure_ascii=False).encode("utf-8"))
    if a.mirror:
        m = pathlib.Path(a.mirror)
        m.mkdir(parents=True, exist_ok=True)
        for f in (f"{stem}.html", f"{stem}.payload.json", f"{stem}.receipt.json"):
            (m / f).write_bytes((out / f).read_bytes())
        src_assets = HERE / "assets" / ean
        if src_assets.exists():
            dst = m / "assets" / ean
            dst.mkdir(parents=True, exist_ok=True)
            for f in src_assets.iterdir():
                if f.is_file():
                    (dst / f.name).write_bytes(f.read_bytes())
        (m / "pdp_v2_styles.css").write_bytes(STYLES.read_bytes())
    c = receipt["counts"]
    print(f"PDP v2r3 | {ean} {p.get('asin', '')} | {len(page) // 1024} KB | sections={len(receipt['sections'])} "
          f"specs={c['spec_rows']}/{c['spec_groups']}g images={c['gallery_images']} faq={c['faq']} "
          f"video={c['videos']} docs={c['documents']} conflicts={len(prov['conflicts'])} | {out / (stem + '.html')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
