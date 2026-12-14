"""Manufacturer programme wording that product pages quote (media360 scan, 2 Dec 2026), allowed by exact phrase.

The page gate's Terms-claims check (claims.py, board B24) finds "free return(s)", "free delivery" and fixed-day returns
wording. Ten public IT pages quote the MAKER's own programmes: cartridge take-back schemes (HP Planet Partners, Canon, Brother, Epson),
the Brother EcoPro toner-subscription delivery, and HP's warranty length under the page's warranty heading. These are the
manufacturer's terms, not our returns or delivery promises. Controller ruling: allow them by an explicit list of exact
phrases tied to those brands' pages, not by loosening a pattern.

Each entry is the manufacturer's WHOLE sentence as the page prints it, from the page template's own lead-in label ("sustainability
and repair", "item detail take back") or the manufacturer bullet before it, to the sentence's natural end (an ellipsis where the
page truncates it, a semicolon, a closing bracket or the next heading). A first-party sentence that only repeats the programme's
words ("We provide automatic free delivery of Brother Original Supplies", "... for every order") is not this text and still fails,
and so does any claim of ours written next to or after the sentence. Each entry also has the exact words that must come right before it on the page (the previous sentence's end, the page
template's label, or the manufacturer bullet's opening), so "We provide <the whole sentence>" does not match either. If a
manufacturer changes its wording the page is flagged again, which is the safe direction. claims._strip_allowed honours this list; it is deliberately NOT merged into claims.ALLOWED,
which is mirrored into the store's seo guard (PHP) and kept in step by test_claims.py. Entries are matched verbatim after
claims._norm (lower case, single spaces). Our own promises ("We offer free returns", "Free delivery over £50") are not in this list.

Fixtures: the ten pages (ids 119255, 113951, 71822, 71649, 71185, 70813, 71046, 52247, 54346, 66909) in
tests/fixtures/t2x_envision/claims_allowlist_pages.json.gz; tests in tests/t2x_envision/test_claims_maker_programmes.py.
"""
from __future__ import annotations

_HP = "HP Planet Partners cartridge take-back"
_CANON = "Canon cartridge recycling programme"
_BROTHER = "Brother toner cartridge take-back with a free-post label"
_EPSON = "Epson inkjet cartridge take-back (return envelope or box)"
_NOT_OURS = "the manufacturer's programme, not our returns policy"

MAKER_ALLOWED: dict[str, str] = {
    # Brother EcoPro toner subscription (page 119255); the page's HTML runs "trial" and "Automatic" together
    "trialautomatic free delivery of brother original suppliesa lifetime warranty support for your printernever run out of toners "
    "with our straightforward supplies delivery subscription.":
        "Brother EcoPro toner subscription: the manufacturer's programme, not our delivery terms (Terms 3.2 is about our own shipping)",
    # HP LaserJet fuser kit (page 113951): our "Warranty, returns and support" heading, then HP's limited warranty length
    "warranty, returns and support 90 day limited warranty (manufacturing parts only) manufacturer warranty and support":
        "HP limited warranty length under the page's warranty heading; our own returns terms (Terms 7.1, 7.2) follow in the page's own section",
    # HP toner page 71822
    "sustainability and repair free return of empty original hp toner cartridges through…": f"{_HP} (toner, truncated line): {_NOT_OURS}",
    "item detail take back free return of empty original hp toner cartridges through hp planet partners by post, or by drop-off "
    "at an hp authorized retail collection location;": f"{_HP} (toner): {_NOT_OURS}",
    # HP ink page 71649
    "sustainability and repair free return of empty original hp ink cartridges through h…": f"{_HP} (ink, truncated line): {_NOT_OURS}",
    "item detail take back free return of empty original hp ink cartridges through hp planet partners; postage-paid envelopes or "
    "labels by post, and box delivery and collection for companies; availability varies by country": f"{_HP} (ink): {_NOT_OURS}",
    "smear and fade on plain paper free return and recycling through the hp planet partners programme (availability varies) "
    "region-coded by hp:": f"{_HP} (bullet): {_NOT_OURS}",
    # Canon toner page 71185
    "sustainability and repair free return of used toner cartridges via canon's toner ca…": f"{_CANON} (truncated line): {_NOT_OURS}",
    "item detail take back free return of used toner cartridges via canon's toner cartridge recycling programme "
    "(canon states 18 european countries)": f"{_CANON}: {_NOT_OURS}",
    # Canon page 71046, after the RoHS amendment line
    "(2015/863/eu) free return of used cartridges through the canon cartridge recycling programme see more product details":
        f"{_CANON} (bullet): {_NOT_OURS}",
    # Brother toner page 70813
    "sustainability and repair free return of empty brother toner cartridges: free-post …": f"{_BROTHER} (truncated line): {_NOT_OURS}",
    "item detail take back free return of empty brother toner cartridges: free-post label for 1 to 2 cartridges, free-post bulk "
    "box for 4 to 12, free courier collection for more than 12": f"{_BROTHER}: {_NOT_OURS}",
    # Epson inkjet pages 52247 and 54346 (media360 advertised-set re-read, 2 Dec 2026)
    "sustainability and repair free return of empty genuine epson inkjet cartridges by p…": f"{_EPSON} (truncated line): {_NOT_OURS}",
    "item detail take back free return of empty genuine epson inkjet cartridges by post (envelope) or by box (up to 20 kg)":
        f"{_EPSON}: {_NOT_OURS}",
    "sustainability and repair free return of empty genuine epson inkjet cartridges: up …": f"{_EPSON} (truncated line): {_NOT_OURS}",
    "item detail take back free return of empty genuine epson inkjet cartridges: up to 4 by return envelope; 5 or more by box "
    "(up to 20 kg) with return label; businesses and private customers": f"{_EPSON}: {_NOT_OURS}",
    # Canon toner page 66909: the same bullet as 71046 with the page's "Fully recyclable packaging" bullet before it
    "fully recyclable packaging free return of used cartridges through the canon cartridge recycling programme see more product details":
        f"{_CANON} (bullet after the packaging bullet): {_NOT_OURS}",
}

# the exact words that must end the text just before an entry (regex, matched against the end of the text before it)
_LEAD_IN: dict[str, str] = {
    "trialautomatic free delivery": r"free 6 month ecopro toner subscription ",
    "warranty, returns and support 90 day": r"for this product or its family\. ",
    "item detail take back": r"sustainability and repair ",
    "smear and fade on plain paper": r"dry fast and resist water, ",
    "(2015/863/eu) free return": r"including amendment ",
    "fully recyclable packaging free return": r"\(2015/863/eu\) ",
}
_LEAD_IN_FIRST = r"(?:for this part number|manufacturer publishes them)\. "   # the "sustainability and repair ..." sentences


def lead_in(phrase: str) -> str:
    for start, rx in _LEAD_IN.items():
        if phrase.startswith(start):
            return rx
    return _LEAD_IN_FIRST


# First-person words anywhere in the sentence before the lead-in mean the copy is OURS, not the manufacturer's: "We provide <lead-in> <sentence>",
# "Our policy is <lead-in> <sentence>", "We offer <lead-in> <sentence>". The maker's sentences are third-person facts and the
# manufacturer text on the seven real pages has none of these words in the sentence before any of the lead-ins (checked by the fixture tests). "us" counts only in lower case: "US" is a country in the manufacturer specs.
_FIRST_PERSON = None
_SENTENCE_END = None


def blank(text: str) -> str:
    """`text` with each entry removed only where it follows its own lead-in words and no first-person wording of ours comes just
    before them. `text` keeps its case (whitespace collapsed): the entries are matched case-insensitively, and a sentence starts
    where a full stop, question mark or exclamation mark plus white space is followed by a capital letter (not a digit or a lower-case word), so
    "We at Example Ltd. provide ...", "Our service has operated since Sept. and includes ..." and "We trade as Example Bros. and
    provide ..." stay one sentence without a list of abbreviations."""
    import re

    global _FIRST_PERSON, _SENTENCE_END
    if _SENTENCE_END is None:
        _SENTENCE_END = re.compile(r"[.!?]\s+(?=[A-Z\"'“])")   # a capital letter starts a sentence: "est. 1990 and" does not end one
    if _FIRST_PERSON is None:
        _FIRST_PERSON = re.compile(r"\b(?:(?i:we|our|ours|my|let.s)|us)\b")   # "us" only in lower case: "US" is the country
    for phrase in MAKER_ALLOWED:
        lead = lead_in(phrase)

        def _drop(m: "re.Match[str]") -> str:
            # everything before the lead-in back to the start of ITS sentence
            # (one character past the lead-in's start, so a full stop right before it sees the capital that follows)
            before = _SENTENCE_END.split(m.string[: m.start() + 1])[-1]
            return m.group(0) if _FIRST_PERSON.search(before) else m.group(1) + " "

        text = re.sub("(" + lead + ")" + re.escape(phrase), _drop, text, flags=re.I)
    return text
