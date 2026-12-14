#!/usr/bin/env python3
"""Terms-claims check (board item B24, 2026-12-02): a public page must not promise returns, delivery, price or market
scope that the Terms of Sale do not back.

The store sells to business customers only, delivers online to the United Kingdom, quotes volume pricing per product,
and handles returns through the Returns & RMA Policy at its discretion (Terms 1.2, 3.3, 6.1, 6.2, 7.1, 7.2). Older
generators wrote "365-day returns", "free delivery over EUR 50", "fast EU dispatch", "EU-wide" shipping and fixed volume
discounts into meta descriptions, product copy and FAQ schema. This module finds those promises on the three surfaces a
buyer or a search/ads reviewer reads: the meta/social descriptions, the JSON-LD, and the visible product copy.

Fail-closed: a surface that cannot be parsed counts as a finding, never as clean. Wording the Terms do back is listed in
ALLOWED (exact text, with the clause) and is the only way through a pattern.
"""
from __future__ import annotations

import html as H
import json
import re
from typing import Any

try:
    from claims_maker_programmes import blank as maker_blank
except ImportError:   # loaded by file path from another folder (the seo tooling does): look beside this file
    import pathlib
    import sys

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from claims_maker_programmes import blank as maker_blank

# category -> (pattern, what the Terms say instead)
# Every ISO 3166 territory (names generated from CLDR via babel on 2 Dec 2026, ASCII, lower case; the test re-derives them) plus regions and
# "worldwide"-style words: the places the store does NOT deliver to online. A delivery word near any of them is a wider promise than
# Terms 6.2 backs (R21). Only the UK and the Netherlands are missing; "northern ireland" is excluded by a look-behind in the rule.
# Lines are joined, so a space inside a name is real; split only at "|".
OTHER_PLACES = (
    r"south georgia & south sandwich islands|british indian ocean territory|french southern territories|"
    r"saint vincent & grenadines|st\. vincent & grenadines|central african republic|heard & mcdonald islands|"
    r"northern mariana islands|palestinian territories|saint pierre & miquelon|st vincent & grenadines|"
    r"u\.s\. outlying islands|british virgin islands|st\. pierre & miquelon|turks & caicos islands|"
    r"caribbean netherlands|cocos keeling islands|u\.s\. virgin islands|bosnia & herzegovina|st pierre & miquelon|"
    r"svalbard & jan mayen|united arab emirates|congo - brazzaville|hong kong sar china|saint kitts & nevis|"
    r"sao tome & principe|dominican republic|st\. kitts & nevis|antigua & barbuda|clipperton island|equatorial guinea|"
    r"trinidad & tobago|ascension island|christmas island|congo - kinshasa|falkland islands|french polynesia|"
    r"marshall islands|papua new guinea|pitcairn islands|saint barthelemy|st kitts & nevis|tristan da cunha|"
    r"ceuta & melilla|macao sar china|north macedonia|solomon islands|st\. barthelemy|wallis & futuna|american samoa|"
    r"canary islands|cayman islands|cote d.?ivoire|norfolk island|western sahara|aland islands|bouvet island|"
    r"cocos islands|faroe islands|french guiana|guinea-bissau|liechtenstein|myanmar burma|new caledonia|st barthelemy|"
    r"united states|burkina faso|cook islands|diego garcia|saint helena|saint martin|saudi arabia|sierra leone|"
    r"sint maarten|south africa|turkmenistan|vatican city|afghanistan|el salvador|isle of man|new zealand|north korea|"
    r"philippines|puerto rico|saint lucia|south korea|south sudan|st\. helena|st\. martin|switzerland|timor-leste|"
    r"antarctica|azerbaijan|bangladesh|cape verde|costa rica|guadeloupe|kazakhstan|kyrgyzstan|luxembourg|madagascar|"
    r"martinique|mauritania|micronesia|montenegro|montserrat|mozambique|san marino|seychelles|st\. lucia|tajikistan|"
    r"uzbekistan|argentina|australia|gibraltar|greenland|guatemala|hong kong|indonesia|lithuania|mauritius|nicaragua|"
    r"singapore|sri lanka|st helena|st martin|venezuela|anguilla|barbados|botswana|bulgaria|cambodia|cameroon|colombia|"
    r"djibouti|dominica|eswatini|ethiopia|guernsey|honduras|kiribati|malaysia|maldives|mongolia|pakistan|paraguay|"
    r"portugal|slovakia|slovenia|st lucia|suriname|tanzania|thailand|zimbabwe|albania|algeria|andorra|armenia|austria|"
    r"bahamas|bahrain|belarus|belgium|bermuda|bolivia|burundi|comoros|croatia|curacao|czechia|denmark|ecuador|eritrea|"
    r"estonia|finland|georgia|germany|grenada|hungary|iceland|ireland|jamaica|keeling|lebanon|lesotho|liberia|mayotte|"
    r"moldova|morocco|myanmar|namibia|nigeria|reunion|romania|senegal|somalia|tokelau|tunisia|turkiye|ukraine|uruguay|"
    r"vanuatu|vietnam|angola|belize|bhutan|brazil|brunei|canada|cyprus|france|gambia|greece|guinea|guyana|israel|"
    r"jersey|jordan|kosovo|kuwait|latvia|malawi|mexico|monaco|norway|panama|poland|russia|rwanda|serbia|sweden|taiwan|"
    r"tuvalu|uganda|zambia|aruba|benin|burma|chile|china|congo|egypt|gabon|ghana|haiti|india|italy|japan|kenya|libya|"
    r"macao|malta|nauru|nepal|niger|palau|qatar|samoa|spain|sudan|syria|tonga|yemen|chad|cuba|fiji|guam|iran|iraq|laos|"
    r"mali|niue|oman|peru|sark|togo|c.{1,2}te d.{1,3}ivoire|cura.{1,2}ao|r.{1,2}union|s.{1,2}o tom.{1,2}|saint barth.{1,2}lemy|st\.? barth.{1,2}lemy|.{1,2}land islands|t.{1,2}rkiye|(?<!for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)|(?<=for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)(?![^.!?\n<>]{0,60}quot)|abroad|czech|usa|uae|u\.s|america|americas|asia|africa|middle east|scandinavia|"
    r"nordics?|benelux|emea|apac|mainland europe|burma|ivory coast|macau|turkiye|bosnia|trinidad|vatican|palestine|"
    r"russia|south korea|north korea|south africa|the gambia|swaziland|east timor|cape verde|republic of ireland|eire|"
    r"overseas|cross[- ]border|global(?:ly)?|world[- ]?wide|internationally|anywhere|all over (?:the )?world|"
    r"rest of (?:the )?(?:world|eu|europe)|europe|european union|eu"
)

RULES: list[tuple[str, str, str]] = [
    ("returns", r"\b\d+[- ]?days?\b[^.]{0,40}\breturns?\b|\breturns?\b[^.]{0,40}\b\d+[- ]?days?\b",
     "returns are handled under the Returns & RMA Policy, discretionary returns may carry a restocking fee (Terms 7.1, 7.2)"),
    ("returns", r"\bfree returns?\b|\bmoney[- ]?back\b|\bhassle[- ]?free\s+(?:returns?|refunds?|exchanges?)\b|\bno[- ]?quibble\b|\bfull refund\b",
     "returns are handled under the Returns & RMA Policy (Terms 7.1, 7.2)"),
    ("delivery", r"\bfree\s+(?:uk\s+|eu\s+|express\s+|standard\s+)?(?:delivery|shipping|dispatch)\b",
     "shipping costs are shown at checkout or in the quotation (Terms 3.2, 6.2)"),
    ("delivery", r"\b(?:fast|quick|rapid|express|speedy|next[- ]day|same[- ]day|overnight)\s+(?:(?:uk|eu|european)\s+)?(?:delivery|dispatch|shipping)\b"
                 r"|\bfast\s+(?:and\s+\w+\s+)?(?:delivery|dispatch)\b",
     "delivery terms and lead times are indicative, not deadlines (Terms 6.1)"),
    ("delivery", r"\b(?:ships?|shipped|shipments?|shipping|deliver(?:y|ies|s|ing|ed)?|dispatch(?:ed|es)?)\s+(?:\w+\s+){0,2}(?:to|across|throughout)\s+(?:the\s+)?"
                 r"(?:eu\b|europe|european union|worldwide|international)|\beu[- ]wide\b|\beurope[- ]wide\b|\bpan[- ]european\b"
                 r"|\bworldwide\s+(?:delivery|shipping|dispatch)\b",
     "the online store delivers across the whole UK and the Netherlands; other destinations by quotation (Terms 6.2)"),
    ("delivery", r"\b(?:(?:ships?(?!\s+with\b)|shipped|shipments?|shipping|dispatch(?:ed|es)?|we\s+suppl(?:y|ies)|suppl(?:y|ies|ying)\s+(?:to|across|throughout)|serves?|serving)\b[^.!?\n<>]{0,90}?"
                 r"|deliver(?:y|ies|s|ing|ed)?\b(?:\s+(?:[^\s.!?<>]+\s+){0,3}?(?:to|across|throughout|in|into|within|for)\b[^.!?\n<>]{0,90}?|\s+(?:[^\s.!?<>]+\s+){0,2}))"
                 r"(?<!northern )\b(?:" + OTHER_PLACES + r")\b",
     "the online store delivers across the whole UK and the Netherlands only; other destinations by quotation (Terms 6.2)"),
    ("delivery", r"\b(?:deliver(?:y|ies|s|ing|ed)?|ships?|shipped|shipments?|shipping|dispatch(?:ed|es)?|we\s+suppl(?:y|ies)|suppl(?:y|ies|ying)\s+(?:to|across|throughout)|serves?|serving)\b[^.!?\n<>]{0,90}?"
                 r"(?:\b(?:(?:to|in|across|throughout|within|for)\s+the\s+us|(?:to|in|across|throughout|within|for)\s+us-\w+|(?:to|in|across|throughout|within|for)\s+us\s+(?:\w+\s+){0,2}(?:customers?|clients?|businesses|business|buyers?|addresses|address|market|mainland|orders?|locations?|sites?|companies|company))|(?:,|&|/|\band\b|\bor\b|\b(?:to|in|across|throughout|within)\b)\s*(?:the\s+)?us(?=\s+(?:and|or|is|are|available|only|too|as\s+well)\b|\s*(?:[.,;:!?)/&]|$)))\b",
     "the online store delivers across the whole UK and the Netherlands only; other destinations by quotation (Terms 6.2)"),
    ("delivery", r"\b(?:global|international|overseas|world[- ]?wide|cross[- ]border|multi[- ]?country|pan[- ]?european|european|eu|"
                 r"nationwide\s+and\s+international)\s+(?:\w+\s+)?(?:delivery|deliveries|shipping|shipments?|dispatch|fulfil+ment|logistics)\b",
     "the online store delivers across the whole UK and the Netherlands only (Terms 6.2)"),
    ("delivery", r"(?<!northern )\b(?:" + OTHER_PLACES + r")\b(?:\s*(?:,|and|&|or|/)\s*(?:" + OTHER_PLACES + r"))*(?:\s*[:\-,;]\s*|\s+)(?:delivery|deliveries|delivers|shipping|shipments?|dispatch)\b",
     "the online store delivers across the whole UK and the Netherlands only (Terms 6.2)"),
    ("delivery", r"(?<!northern )(?<![/-])\b(?:" + OTHER_PLACES + r")\b[^.!?\n<>]{0,60}?\b(?:deliver(?:y|ies|s|ing|ed)?|ships?(?!\s+with\b)|shipped|shipments?|shipping|dispatch(?:ed|es)?)\b",
     "the online store delivers across the whole UK and the Netherlands only (Terms 6.2)"),
    ("delivery", r"(?:^|[.!?:;,(]\s*|\b(?:and|or)\s+)us\s*[:\-,;]?\s*(?:delivery|deliveries|delivers|shipping|shipments?|dispatch)\b",
     "the online store delivers across the whole UK and the Netherlands only (Terms 6.2)"),
    ("delivery", r"\b(?:deliver(?:ed|y)|dispatch(?:ed)?|ship(?:s|ped)?)\s+(?:within|in)\s+\d+"
                 r"|\b(?:guaranteed|guarantee[sd]?)\s+(?:next[- ]day\s+|same[- ]day\s+)?(?:delivery|dispatch|shipping|tomorrow|today)\b"
                 r"|\bdelivery\s+(?:is\s+)?guaranteed\b|\b(?:deliver(?:ed|y)?|dispatch(?:ed)?|ship(?:s|ped)?)\s+(?:\w+\s+){0,2}(?:tomorrow|today)\b",
     "delivery terms and lead times are indicative, not deadlines (Terms 6.1)"),
    ("price", r"\bvolume discounts?\s+(?:on|from|at|of|over)\b|\btiered\s+(?:pricing|discounts?)\s+from\s+\d|-?\d+\s?%\s*(?:off|discount)\b"
              r"|\b\d+\s?%\s*/\s*\d+\s?%|\bdiscounts?\s+(?:on|from|at)\s+\d+\s?\+"
              r"|\bsave\s+(?:up\s+to\s+)?(?:\d+\s?%|(?:£|€|\$)\s?\d)|\b\d+\s?%\s*(?:saving|savings|cheaper|reduction)\b",
     "volume pricing is set per product; the quantity breaks are on the product page (Terms 3.3)"),
    ("price", r"\b(?:best|lowest|cheapest)\s+price\b|\bprice[- ]?match\b",
     "prices are quoted per product in GBP excluding VAT (Terms 3.1)"),
    ("tax", r"reverse[- ]charge|VAT ID at checkout|0\s?%\s*VAT",
     "the online store serves the UK, VAT at 20%; EU reverse-charge validation is not used (Terms 4.1, 4.3)"),
    ("scope", r"\b(?:to|for|serving|supply(?:ing)?)\s+EU\s+(?:business(?:es)?|customers?|buyers?)\b|\bEU businesses\b",
     "the online storefront serves the UK and the Netherlands (Terms 4.1, 6.2)"),
    ("reputation", r"\b\d+\s?%\s+positive\b|\bpositive\s+feedbacks?\b",
     "no reviews are published on the store"),
]
COMPILED = [(cat, re.compile(pat, re.I), why) for cat, pat, why in RULES]

# Wording the Terms back, verbatim (matched after whitespace and case normalisation) -> clause.
ALLOWED: dict[str, str] = {
    "free delivery: the price includes delivery.": "Terms 3.2: prices exclude shipping unless explicitly included; /delivery/ lists the included UK mainland rate",
    "volume discounts never exceed 10%": "Terms 3.3: volume discounts never exceed 10% and apply per line item",
    "reverse-charge validation is not used": "Terms 4.3: EU VIES reverse-charge validation is not used for this UK launch (a denial, not a promise)",
}
# Manufacturer programme wording quoted on seven IT pages (cartridge take-back, Brother EcoPro, HP warranty heading) is allowed by
# exact phrase too, but it is NOT part of ALLOWED: ALLOWED is mirrored into the store's seo guard (envision-seo.php, stored_copy.php)
# and test_claims.py keeps the three in step; the guard must not start accepting the maker's words in copy we write.


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", H.unescape(s)).strip().lower()


def _strip_allowed(text: str) -> str:
    out = _norm(maker_blank(re.sub(r"\s+", " ", H.unescape(text)).strip()))   # the maker's text first, while the case is kept
    for phrase in ALLOWED:
        out = out.replace(phrase, " ")
    return out


def scan_text(text: str) -> list[dict[str, str]]:
    """Findings in one piece of text: [{category, match, why}]."""
    t = _strip_allowed(text)
    found = []
    for cat, rx, why in COMPILED:
        for m in rx.finditer(t):
            found.append({"category": cat, "match": t[max(0, m.start() - 30):m.end() + 30], "why": why})
    return found


def _strings(node: Any) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return []


def surfaces(page: str, visible_html: str | None = None) -> dict[str, Any]:
    """The text a reader gets from a rendered page: meta and social descriptions, every JSON-LD string, visible copy.
    Unparsable JSON-LD comes back under 'jsonld_unparsed' (a finding, fail-closed)."""
    metas = []
    for tag in re.findall(r"<meta\b[^>]*>", page, flags=re.I):
        k = re.search(r'\b(?:name|property)\s*=\s*["\'](description|og:description|twitter:description|og:title|twitter:title)["\']', tag, re.I)
        v = re.search(r'\bcontent\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', tag, re.I)
        if k and v:
            metas.append((k.group(1).lower(), v.group(1) if v.group(1) is not None else v.group(2)))
    jsonld, bad = [], []
    for raw in re.findall(r'<script\b[^>]*\btype\s*=\s*["\']?application/ld\+json["\']?(?=[\s>/])[^>]*>(.*?)</script>', page, flags=re.S | re.I):
        try:
            jsonld.extend(_strings(json.loads(raw)))
        except ValueError:
            bad.append(raw[:80])
    frag = page if visible_html is None else visible_html
    frag = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", frag, flags=re.S | re.I)
    visible = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", frag))).strip()
    return {"meta": metas, "jsonld": jsonld, "jsonld_unparsed": bad, "visible": visible}


def check_page_claims(page: str, visible_html: str | None = None) -> list[dict[str, str]]:
    """Every unbacked promise on the page: [{surface, category, match, why}]. Empty list = clean."""
    s = surfaces(page, visible_html)
    out: list[dict[str, str]] = []
    for name, value in s["meta"]:
        out += [{"surface": f"meta:{name}", **f} for f in scan_text(value)]
    for value in s["jsonld"]:
        out += [{"surface": "jsonld", **f} for f in scan_text(value)]
    for raw in s["jsonld_unparsed"]:
        out.append({"surface": "jsonld", "category": "unparsed", "match": raw, "why": "JSON-LD that cannot be parsed cannot be vouched for"})
    out += [{"surface": "visible", **f} for f in scan_text(s["visible"])]
    return out


if __name__ == "__main__":  # negative control: the old wording MUST be found, the Terms wording MUST pass
    import sys
    bad = ('<meta name="description" content="Buy X at Envision Connect. Free delivery over &euro;50, fast EU dispatch &amp; 365-day returns." />'
           '<script type="application/ld+json">{"@type":"FAQPage","mainEntity":[{"acceptedAnswer":{"text":"We ship EU-wide from our Netherlands hub."}}]}</script>'
           '<main>Supplied in bulk to EU businesses with volume discounts and fast delivery.</main>')
    good = ('<meta name="description" content="Buy X from Envision Connect: UK trade supply for business customers. Ask for a quote." />'
            '<script type="application/ld+json">{"@type":"FAQPage","mainEntity":[{"acceptedAnswer":{"text":"The online store delivers to the United Kingdom; charges are shown at checkout."}}]}</script>'
            '<main>Free delivery: the price includes delivery.</main>')
    nb, ng = len(check_page_claims(bad)), len(check_page_claims(good))
    print(f"negative control: old wording {nb} findings (must be >0), Terms wording {ng} findings (must be 0)")
    sys.exit(0 if nb > 0 and ng == 0 else 1)
