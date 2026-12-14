"""Compile pod-drafted assistant and DMCC resources into deterministic theme data.

The RunPod output remains machine-draft source material.  This builder validates every
non-planned locale, converts literal gate phrases to safe PCRE bodies, appends the locale
corpora idempotently, and emits one generated PHP file consumed by the theme.
"""
from __future__ import annotations

import json
import re

from common import LOCALES, ROOT, THEME_DIR, atomic_write_text, receipt

REGISTRY_PATH = THEME_DIR / "docs" / "locale-registry.json"
CONTENT_JSON = THEME_DIR / "docs" / "locale-content.json"
CONTENT_PHP = THEME_DIR / "inc" / "locale-content.php"
CORPUS_PATH = THEME_DIR / "docs" / "dmcc-corpus.json"
INTENTS = ("find", "delivery", "returns", "warranty", "price", "business", "quote")
CATEGORIES = ("was_price", "ratings", "urgency", "badge", "superlative")
GENERATED_SOURCE_PREFIX = "RunPod machine draft "


def literal_pattern(phrase: str) -> str:
    """PCRE-safe literal with flexible whitespace and no language-specific word boundary."""
    pieces = re.split(r"\s+", phrase.strip())
    return r"\s+".join(re.escape(piece) for piece in pieces if piece)


# Drafted "Label :" candidates are compiled as label-plus-value, never as the bare label.
# urgency/badge/superlative labels ("Offre limitée :", "Meilleure vente :") are claims in
# themselves, so any value after the colon is enough. ratings/was_price labels are often
# ordinary words ("Note :", "Était :", "Classement :", "Au lieu de :"), so the value must be
# claim-shaped: a score (4,5/5, 4 sur 5, 90 %), star glyphs, a letter grade (A+), a rank
# (#1) or an amount with a currency. "Note : fourni sans piles." therefore stays KEEP.
LABEL_SUFFIXES = (":", "：")
STAR = "★☆✩✪⭐"
SCORE_VALUE = (
    r"(?:\d+(?:[.,]\d+)?\s*(?:/\s*\d+|%|[" + STAR + r"]|\S{1,4}\s+\d+\b)"
    r"|[0-5][.,]\d{1,2}(?=\s*(?:[.!?;](?=\s|$)|$))"
    r"|[" + STAR + r"]|[A-F]\+{1,3}(?!\w)|#\s*\d)"
)
CURRENCY = r"(?:€|\$|£|¥|zł|kr\.?|kč|lei|ft|лв|chf|eur|pln|czk|sek|dkk|nok|huf|ron|bgn)"
PRICE_VALUE = r"(?:(?:€|\$|£|¥)\s*\d|\d[\d.,\s]*" + CURRENCY + r"(?![a-z]))"
VALUE_EVIDENCE = {"ratings": SCORE_VALUE, "was_price": "(?:" + PRICE_VALUE + "|" + SCORE_VALUE + ")"}


def is_label(phrase: str) -> bool:
    return phrase.rstrip().endswith(LABEL_SUFFIXES)


def label_pattern(phrase: str, kind: str) -> str:
    """Label-plus-value PCRE body for a drafted "Label :" candidate (see VALUE_EVIDENCE)."""
    label = literal_pattern(phrase.rstrip().rstrip("".join(LABEL_SUFFIXES)).rstrip())
    if not label:
        return ""
    value = VALUE_EVIDENCE.get(kind, r"\S")
    return label + r"\s*[:：]\s*" + value


def sentence_fragments(phrase: str) -> list[str]:
    """Fragments seen by the PHP sentence-level gate for one drafted DROP case."""
    return [
        part.strip().strip(".;!?")
        for part in re.split(r"(?<=[.!?;])\s+", phrase.strip())
        if part.strip().strip(".;!?")
    ]


def category(value: str) -> str:
    low = value.casefold().replace("-", "_").replace(" ", "_")
    if any(token in low for token in ("rating", "review", "star")):
        return "ratings"
    if any(token in low for token in ("urgent", "scarcity", "countdown")):
        return "urgency"
    if any(token in low for token in ("badge", "deal", "seller", "discount")):
        return "badge"
    if any(token in low for token in ("super", "best", "lowest", "cheapest")):
        return "superlative"
    return "was_price"


def phrase_matches(pattern: str, phrase: str) -> bool:
    try:
        return re.search(pattern, phrase, flags=re.IGNORECASE | re.UNICODE) is not None
    except re.error:
        return False


def validate_and_compile(locale: str, resource: dict) -> tuple[dict, list[dict]]:
    failures: list[str] = []
    assistant = resource.get("assistant", {})
    if not isinstance(assistant, dict):
        failures.append("assistant is not an object")
        assistant = {}
    for intent in INTENTS:
        values = assistant.get(intent, [])
        if not isinstance(values, list) or len([v for v in values if str(v).strip()]) < 5:
            failures.append(f"assistant.{intent}<5")

    dmcc = resource.get("dmcc", {})
    cases = [row for row in dmcc.get("cases", []) if isinstance(row, dict)]
    drops = [row for row in cases if row.get("expected") == "DROP" and str(row.get("phrase", "")).strip()]
    keeps = [row for row in cases if row.get("expected") == "KEEP" and str(row.get("phrase", "")).strip()]
    if len(cases) < 20 or len(drops) < 12 or len(keeps) < 8:
        failures.append(f"dmcc cases total/drop/keep={len(cases)}/{len(drops)}/{len(keeps)}")
    duplicate_outcomes = {
        str(row["phrase"]).strip().casefold()
        for row in drops
        if any(str(row["phrase"]).strip().casefold() == str(keep["phrase"]).strip().casefold() for keep in keeps)
    }
    if duplicate_outcomes:
        failures.append("same phrase appears as DROP and KEEP")

    candidates: list[tuple[str, str]] = []
    groups = dmcc.get("patterns", {})
    for kind in CATEGORIES:
        for phrase in groups.get(kind, []):
            if str(phrase).strip():
                candidates.append((str(phrase).strip(), kind))
    for row in drops:
        phrase = str(row["phrase"]).strip()
        kind = category(str(row.get("class", "")))
        candidates.append((phrase, kind))
        candidates.extend((fragment, kind) for fragment in sentence_fragments(phrase))

    patterns: list[list[str]] = []
    seen: set[str] = set()
    keep_phrases = [str(row["phrase"]).strip() for row in keeps]
    for phrase, kind in candidates:
        body = label_pattern(phrase, kind) if is_label(phrase) else literal_pattern(phrase)
        if not body or body in seen or any(phrase_matches(body, keep) for keep in keep_phrases):
            continue
        seen.add(body)
        patterns.append([body, kind])
    missed = [str(row["phrase"]) for row in drops if not any(phrase_matches(body, str(row["phrase"])) for body, _ in patterns)]
    if missed:
        failures.append(f"unmatched DROP cases={len(missed)}")
    if failures:
        raise RuntimeError(f"{locale}: " + "; ".join(failures))

    lexicon = {
        "patterns": patterns,
        "negatable": [str(value).casefold() for value in dmcc.get("negatable", []) if str(value).strip()],
        "negators": [str(value).casefold() for value in dmcc.get("negators", []) if str(value).strip()],
    }
    corpus = [
        {
            "phrase": str(row["phrase"]).strip(),
            "expected": row["expected"],
            "source": f"{GENERATED_SOURCE_PREFIX}{locale}",
            "class": str(row.get("class", "machine_draft")),
            "locale": locale,
        }
        for row in cases
        if row.get("expected") in ("DROP", "KEEP") and str(row.get("phrase", "")).strip()
    ]
    clean_assistant = {
        intent: list(dict.fromkeys(str(value).strip().casefold() for value in assistant[intent] if str(value).strip()))
        for intent in INTENTS
    }
    return {"lexicon": lexicon, "assistant": clean_assistant}, corpus


def php_document(lexicons: dict, assistants: dict) -> str:
    lex_json = json.dumps(lexicons, ensure_ascii=False, separators=(",", ":"))
    assistant_json = json.dumps(assistants, ensure_ascii=False, separators=(",", ":"))
    return f"""<?php
/**
 * Generated locale content. Source: scripts/localisation/locales/<locale>/resource.json.
 * Rebuild: C:/Python314/python.exe scripts/localisation/build_locale_content.py
 * Machine drafts require native review before launch. Do not hand-edit.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

function theme2exsel_generated_locale_lexicons() {{
\treturn json_decode( <<<'T2X_LOCALE_LEXICONS'
{lex_json}
T2X_LOCALE_LEXICONS
\t, true );
}}

function theme2exsel_generated_assistant_keyword_sets() {{
\treturn json_decode( <<<'T2X_ASSISTANT_KEYWORDS'
{assistant_json}
T2X_ASSISTANT_KEYWORDS
\t, true );
}}
"""


def main() -> int:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    expected = [
        locale for locale, row in registry.items()
        if locale not in ("en_GB", "en_US", "nl_NL") and row["launch_state"] != "planned"
    ]
    lexicons: dict[str, dict] = {}
    assistants: dict[str, dict] = {}
    new_cases: list[dict] = []
    for locale in expected:
        path = LOCALES / locale / "resource.json"
        if not path.is_file():
            raise SystemExit(f"missing pod resource: {path.relative_to(ROOT)}")
        compiled, cases = validate_and_compile(locale, json.loads(path.read_text(encoding="utf-8")))
        lexicons[locale] = compiled["lexicon"]
        assistants[locale] = compiled["assistant"]
        new_cases.extend(cases)

    existing_doc = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    old_cases = existing_doc.get("cases", [])
    first_generated = next((index for index, row in enumerate(old_cases)
                            if str(row.get("source", "")).startswith(GENERATED_SOURCE_PREFIX)), len(old_cases))
    before = [row for row in old_cases[:first_generated]
              if not str(row.get("source", "")).startswith(GENERATED_SOURCE_PREFIX)]
    after = [row for row in old_cases[first_generated:]
             if not str(row.get("source", "")).startswith(GENERATED_SOURCE_PREFIX)]
    corpus_doc = {**existing_doc, "cases": before + new_cases + after}
    audit = {
        "review_state": "machine_draft",
        "locales": expected,
        "lexicons": lexicons,
        "assistant_keyword_sets": assistants,
        "corpus_cases": {locale: sum(row.get("locale") == locale for row in new_cases) for locale in expected},
    }
    atomic_write_text(CONTENT_JSON, json.dumps(audit, ensure_ascii=False, indent=2) + "\n", newline="\n")
    atomic_write_text(CONTENT_PHP, php_document(lexicons, assistants), newline="\n")
    if corpus_doc != existing_doc:
        atomic_write_text(CORPUS_PATH, json.dumps(corpus_doc, ensure_ascii=False, indent=2) + "\n", newline="\n")
    receipt("locale-content", locales=len(expected), corpus=len(new_cases), php=CONTENT_PHP.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
