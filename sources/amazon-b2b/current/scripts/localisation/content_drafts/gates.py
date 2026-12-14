"""QA gates for nl_NL content drafts: compounds, anglicisms, decimal comma / euro
format, no exclamation marks, no Title Case, register consistency, placeholders
untouched, length sanity. Deterministic regex checks - no LLM in the loop here.

Sourced from scripts/localisation/locales/nl_NL/style_nl-NL.md check-config and
research/localisation/packets/C-dutch-native-playbook.md sec 5 (anti-MT checklist).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# --- forbidden patterns (style_nl-NL.md check-config, always apply) --------------------------
FORBIDDEN = [
    ("register-u", re.compile(r"\bu\b", re.IGNORECASE), "formal register u (founder locked je)"),
    ("register-uw", re.compile(r"\buw\b", re.IGNORECASE), "formal possessive uw"),
    ("register-u-kunt", re.compile(r"\bu kunt\b", re.IGNORECASE), "formal register chain"),
    ("gelieve", re.compile(r"\bgelieve\b", re.IGNORECASE), "officialese / nl-BE"),
    ("nl-BE-gsm", re.compile(r"\bgsm\b", re.IGNORECASE), "nl-BE vocabulary"),
    ("nl-BE-winkelmandje", re.compile(r"winkelmandje", re.IGNORECASE), "nl-BE; use winkelwagen"),
    ("nl-BE-bestek", re.compile(r"\bbestek\b", re.IGNORECASE), "nl-BE for quote; use offerte"),
    ("nl-BE-ondernemingsnummer", re.compile(r"ondernemingsnummer", re.IGNORECASE), "nl-BE; use KvK-nummer"),
    ("officialese", re.compile(r"\b(middels|teneinde|dienen te)\b", re.IGNORECASE), "stiff officialese"),
    ("klik-hier", re.compile(r"\bklik hier\b", re.IGNORECASE), "anti-MT #7"),
    ("alstublieft", re.compile(r"\b(alstublieft|alsjeblieft)\b", re.IGNORECASE), "literal please"),
    ("future-zullen", re.compile(r"\b(zal|zullen) (je|jij|we|wij)\b", re.IGNORECASE), "zullen-future"),
    ("maken-bestelling", re.compile(r"\been bestelling maken\b", re.IGNORECASE), "anglicised maken"),
    ("welke-relative", re.compile(r",\s*welke\b", re.IGNORECASE), "welke as relative pronoun (anti-MT #30)"),
    ("eventueel-false-friend", re.compile(r"\beventueel ontvang\b", re.IGNORECASE), "false friend eventueel=possibly"),
    # NL-LOC-M2 QA verdict NLQ2-009 (research/localisation/qa/NL-LOC-M2-QA-20260925-verdict.md):
    # content-drafts anglicisms and a weakened warranty-assignment clause, flagged for good.
    ("anglicism-restocking-fee", re.compile(r"\brestocking fee\b", re.IGNORECASE), "anglicism left untranslated; termbase term is 'herinslagkosten' (NLQ2-009)"),
    ("wrong-term-verzendingbevestiging", re.compile(r"\bVerzendingbevestiging\b", re.IGNORECASE), "non-standard compound; correct term is 'Verzendbevestiging' (NLQ2-009, matches the legal drafts)"),
    ("weakened-warranty-assignment", re.compile(r"\bwijz?\w*\s+(je|u)\s+(er\s+)?op\s+de\s+(garantie|waarborg)", re.IGNORECASE), "warranty/guarantee rights must be assigned or transferred ('dragen over'), not merely pointed out ('wijzen op') (NLQ2-009)"),
    ("grammar-een-herinslagkosten", re.compile(r"\been herinslagkosten\b", re.IGNORECASE), "'herinslagkosten' is a plural/mass noun; do not pair it with the singular article 'een' - write 'herinslagkosten gelden' or 'gelden herinslagkosten' (NLQ2-009)"),
]

ENGLISH_LEFTOVERS = [r"\bthe\b", r"\band\b", r"\bplease\b", r"\bclick here\b", r"\byour\b", r"\byou\b", r"\bwith\b", r"\bfor\b", r"\bthis\b"]

DNT_TOKENS = {
    "theme2exsel", "WooCommerce", "WordPress", "JSON-LD", "EAN", "SKU", "MPN", "DMCC",
    "Fairfields", "Exsel", "GB", "UK", "KvK", "AVG", "AP", "VIES", "OSS", "BW", "RCC",
    "robots.txt", "AI", "GDPR",
}

# Known correct one-word compounds (from termbase + playbook); flag the split ("Engelse
# ziekte") if it appears as two words instead.
COMPOUND_PAIRS = [
    ("server geheugen", "servergeheugen"),
    ("laser printer", "laserprinter"),
    ("netwerk kabel", "netwerkkabel"),
    ("kleuren laserprinter", "kleurenlaserprinter"),
    ("offerte lijst", "offertelijst"),
    ("offerte aanvraag", "offerteaanvraag"),
    ("inkoop ordernummer", "inkoopordernummer"),
    ("winkel wagen", "winkelwagen"),
    ("btw factuur", "btw-factuur"),
    ("btw nummer", "btw-nummer"),
]

PLACEHOLDER_RE = re.compile(r"\[FOUNDER[^\]]*\]")
EXCLAMATION_RE = re.compile(r"!")
TITLE_CASE_WORD_RUN_RE = re.compile(r"(?:\b[A-Z][a-zà-öø-ÿ]+\b[ \t]+){2,}\b[A-Z][a-zà-öø-ÿ]+\b")
BAD_EURO_RE = re.compile(r"€\d")  # euro sign glued to the number, no space
US_DECIMAL_RE = re.compile(r"\b\d{1,3}(,\d{3})+\.\d{2}\b")  # 1,234.56 (US style)
NAKED_DOT_DECIMAL_RE = re.compile(r"\b\d+\.\d{2}\b(?!\s*(uur|BTW|VAT))")  # 1234.56 style, allow clause numbers like 6.230


@dataclass
class GateFlag:
    gate_id: str
    why: str
    excerpt: str = ""


@dataclass
class GateResult:
    passed: bool
    flags: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "passed": self.passed,
            "flags": [f.__dict__ for f in self.flags],
        }


def _excerpt(text: str, match: re.Match, pad: int = 20) -> str:
    start = max(0, match.start() - pad)
    end = min(len(text), match.end() + pad)
    return text[start:end].replace("\n", " ")


def check_forbidden_patterns(text: str) -> list:
    flags = []
    for gate_id, pattern, why in FORBIDDEN:
        for m in pattern.finditer(text):
            flags.append(GateFlag(gate_id, why, _excerpt(text, m)))
    return flags


def check_english_leftovers(text: str) -> list:
    flags = []
    for pat in ENGLISH_LEFTOVERS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            flags.append(GateFlag("english-leftover", f"English word left untranslated: {pat}", _excerpt(text, m)))
    return flags


def check_compounds(text: str) -> list:
    flags = []
    lowered = text.lower()
    for split_form, joined_form in COMPOUND_PAIRS:
        if split_form in lowered and joined_form.lower() not in lowered:
            flags.append(GateFlag("split-compound", f"'{split_form}' should be '{joined_form}'", split_form))
    return flags


def check_no_exclamation(text: str) -> list:
    return [GateFlag("no-exclamation", "exclamation mark not allowed", _excerpt(text, m)) for m in EXCLAMATION_RE.finditer(text)]


def check_title_case(text: str) -> list:
    flags = []
    for m in TITLE_CASE_WORD_RUN_RE.finditer(text):
        words = m.group(0).split()
        if all(w.strip(",.") in DNT_TOKENS or w.isupper() for w in words):
            continue
        flags.append(GateFlag("title-case", "sentence case only, not Title Case", m.group(0)))
    return flags


def check_currency_format(text: str) -> list:
    flags = []
    for m in BAD_EURO_RE.finditer(text):
        flags.append(GateFlag("euro-no-space", "euro sign must have a space before the amount (€ 1.234,56)", _excerpt(text, m)))
    for m in US_DECIMAL_RE.finditer(text):
        flags.append(GateFlag("us-decimal-format", "US thousands/decimal punctuation; use € 1.234,56", _excerpt(text, m)))
    return flags


def check_placeholders_preserved(source_text: str, draft_text: str) -> list:
    src_placeholders = PLACEHOLDER_RE.findall(source_text)
    flags = []
    for ph in src_placeholders:
        if ph not in draft_text:
            flags.append(GateFlag("placeholder-dropped", "a [FOUNDER: ...] placeholder from the brief is missing verbatim in the draft", ph))
    return flags


def check_register_legal(text: str) -> list:
    """Legal docs: third person, never 'je'/'jouw'/'jij' as the addressee pronoun."""
    flags = []
    for pat, why in [(r"\bje\b", "legal text must use third person, not 'je'"), (r"\bjouw\b", "legal text must use third person, not 'jouw'"), (r"\bjij\b", "legal text must use third person, not 'jij'")]:
        for m in re.finditer(pat, text, re.IGNORECASE):
            flags.append(GateFlag("register-je-in-legal", why, _excerpt(text, m)))
    return flags


def check_length_sanity(source_text: str, draft_text: str, short_max_chars: int = 40, short_ratio: float = 1.4, long_ratio: float = 1.8) -> list:
    src_len = len(source_text)
    draft_len = len(draft_text)
    if src_len == 0:
        return []
    ratio = draft_len / src_len
    max_ratio = short_ratio if src_len <= short_max_chars else long_ratio
    if ratio > max_ratio:
        return [GateFlag("length-overrun", f"draft is {ratio:.2f}x the source length (budget {max_ratio}x)", draft_text[:60])]
    if draft_len == 0:
        return [GateFlag("empty-draft", "draft is empty", "")]
    return []


def run_all_gates(
    source_text: str,
    draft_text: str,
    *,
    mode: str,
    check_length: bool = True,
) -> GateResult:
    """mode: 'legal' or 'ui'. Runs every applicable gate and returns pass/fail + flags."""
    flags: list = []
    flags += check_forbidden_patterns(draft_text)
    flags += check_english_leftovers(draft_text)
    flags += check_compounds(draft_text)
    flags += check_no_exclamation(draft_text)
    flags += check_title_case(draft_text)
    flags += check_currency_format(draft_text)
    flags += check_placeholders_preserved(source_text, draft_text)
    if mode == "legal":
        flags += check_register_legal(draft_text)
    if check_length:
        flags += check_length_sanity(source_text, draft_text)
    return GateResult(passed=len(flags) == 0, flags=flags)


# --- selftest: regression cases for NLQ2-009 (NL-LOC-FIX-M2C-20260925) -----------------------
# (expected gate_id, source_en, draft_nl) - each bad case must be caught; the clean cases must
# pass with zero flags. Mirrors the check_po.py --selftest convention.
SELFTEST_CASES = [
    (
        "anglicism-restocking-fee",
        "An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms.",
        "Een geannuleerde bestelling na verzending is onderhevig aan een restocking fee; het bedrag staat vermeld in de voorwaarden.",
    ),
    (
        "wrong-term-verzendingbevestiging",
        "The contract forms when we email a Dispatch Confirmation.",
        "De overeenkomst ontstaat wanneer we een Verzendingbevestiging e-mailen.",
    ),
    (
        "weakened-warranty-assignment",
        "We assign to you whatever guarantee or warranty rights we hold against the manufacturer.",
        "We wijzen je op de garantie- of waarborgrechten die we hebben ten opzichte van de fabrikant.",
    ),
    (
        "grammar-een-herinslagkosten",
        "An order cancelled after dispatch carries a restocking fee, as set out in this clause.",
        "Voor een bestelling die na verzending is geannuleerd, geldt een herinslagkosten, zoals uiteengezet in deze clausule.",
    ),
]

SELFTEST_CLEAN = [
    (
        "An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms.",
        "Een bestelling die na verzending wordt geannuleerd, brengt herinslagkosten met zich mee; het bedrag staat vermeld in de voorwaarden.",
    ),
    (
        "We assign to you whatever guarantee or warranty rights we hold against the manufacturer. That transfers our rights; it does not add to them.",
        "We dragen aan jou alle garantie- of waarborgrechten over die we hebben ten opzichte van de fabrikant. Dit draagt onze rechten over; het voegt er niets aan toe.",
    ),
]


def selftest() -> int:
    got: dict[str, set] = {}
    for gate_id, src, draft in SELFTEST_CASES:
        result = run_all_gates(src, draft, mode="ui", check_length=False)
        got[(gate_id, src)] = {f.gate_id for f in result.flags}

    missed = [(gate_id, src) for gate_id, src, _ in SELFTEST_CASES if gate_id not in got.get((gate_id, src), set())]

    clean_fails = []
    for src, draft in SELFTEST_CLEAN:
        result = run_all_gates(src, draft, mode="ui", check_length=False)
        if result.flags:
            clean_fails.append((src, [f.gate_id for f in result.flags]))

    print(
        f"[gates-selftest] cases={len(SELFTEST_CASES)} caught={len(SELFTEST_CASES) - len(missed)} "
        f"missed={len(missed)} clean_control_failures={len(clean_fails)}"
    )
    for gate_id, src in missed:
        print(f"  MISSED: {gate_id} on {src!r}")
    for src, flags in clean_fails:
        print(f"  CLEAN CONTROL FLAGGED: {flags} on {src!r}")

    return 0 if not missed and not clean_fails else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
