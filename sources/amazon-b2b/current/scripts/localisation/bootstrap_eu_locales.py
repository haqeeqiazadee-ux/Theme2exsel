"""Draft per-locale playbooks, seed TM, termbase and content-gate data on the Ollama pod.

The script is resumable: a locale with a valid ``resource.json`` is not sent again unless
``--force`` is used.  Calls are capped at three workers and use the browser User-Agent in
``ollama_client.py``.  Outputs are always labelled machine drafts.
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import csv
import json
import os
import re
import sys
import time
from pathlib import Path

import polib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ollama_client  # noqa: E402
from common import LOCALES, OUT, ROOT, THEME_DIR, atomic_write_text, receipt  # noqa: E402

REGISTRY = THEME_DIR / "docs" / "locale-registry.json"
POT = THEME_DIR / "languages" / "theme2exsel.pot"
PLAYBOOKS = ROOT / "research" / "localisation" / "playbooks"
CALL_LOG = OUT / "pod-calls.jsonl"

COMMERCE_TERMS = [
    "account", "add to cart", "address", "availability", "back order", "basket", "billing address",
    "business customer", "business day", "cancel order", "cart", "catalogue", "checkout", "company",
    "company registration number", "contact", "credit note", "currency", "customer service", "delivery",
    "delivery address", "delivery date", "delivery time", "discount", "dispatch", "download", "email address",
    "estimated delivery", "ex VAT", "gross price", "in stock", "invoice", "item", "lead time", "manufacturer",
    "minimum order quantity", "net price", "order", "order confirmation", "order number", "out of stock", "payment",
    "price", "price on enquiry", "product", "product code", "quantity", "quote", "refund", "register", "return",
    "reverse charge", "sales tax", "shipping", "shipping cost", "shopping cart", "SKU", "subtotal", "tax",
    "terms and conditions", "total", "trade account", "unit price", "VAT", "VAT number", "warranty", "warehouse",
    "wholesale", "your account", "your order",
]

INTENTS = {
    "find": ["find", "search", "product", "item", "buy"],
    "delivery": ["delivery", "dispatch", "shipping", "stock", "lead time"],
    "returns": ["return", "refund", "damaged", "defective", "exchange"],
    "warranty": ["warranty", "repair", "manufacturer"],
    "price": ["price", "quote", "VAT", "cost", "quantity"],
    "business": ["account", "business", "company", "invoice", "order"],
    "quote": ["list", "basket", "cart", "saved"],
}


def load_registry() -> dict:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def seed_sources() -> list[str]:
    po = polib.pofile(str(POT))
    preferred = []
    fallback = []
    commerce = re.compile(r"price|cart|basket|order|delivery|return|account|product|quote|vat|invoice|stock|checkout", re.I)
    for entry in po:
        if entry.obsolete or entry.msgid_plural or not entry.msgid.strip() or len(entry.msgid) > 120:
            continue
        (preferred if commerce.search(entry.msgid) else fallback).append(entry.msgid)
    return (preferred + fallback)[:40]


def parse_json(text: str) -> dict:
    return ollama_client._extract_json_object(text)  # noqa: SLF001 - shared strict parser


def call(model: str, locale: str, path: str, payload: dict) -> tuple[dict, float]:
    started = time.perf_counter()
    last_error: Exception | None = None
    for parse_attempt in range(1, 3):
        response = ollama_client._post(ollama_client.load_pod_config(), path, payload)  # noqa: SLF001
        content = response.get("message", {}).get("content", "") if path == "/api/chat" else response.get("response", "")
        try:
            result = parse_json(str(content))
        except Exception as exc:  # noqa: BLE001 - one bounded re-draft for malformed JSON
            last_error = exc
            OUT.mkdir(parents=True, exist_ok=True)
            with CALL_LOG.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps({"locale": locale, "model": model, "path": path, "elapsed_s": round(time.perf_counter() - started, 3), "status": "parse_retry", "attempt": parse_attempt}) + "\n")
            continue
        elapsed = time.perf_counter() - started
        OUT.mkdir(parents=True, exist_ok=True)
        with CALL_LOG.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps({"locale": locale, "model": model, "path": path, "elapsed_s": round(elapsed, 3), "status": "ok"}) + "\n")
        return result, elapsed
    raise RuntimeError(f"pod returned invalid JSON twice: {last_error}")


def chat_json(locale: str, system: str, user: str) -> tuple[dict, float]:
    return call("gemma3:27b", locale, "/api/chat", {
        "model": "gemma3:27b", "stream": False,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 4096},
    })


def generate_json(locale: str, prompt_text: str) -> tuple[dict, float]:
    return call("translategemma:27b", locale, "/api/generate", {
        "model": "translategemma:27b", "prompt": prompt_text, "stream": False,
        "options": {"temperature": 0.05, "num_ctx": 8192, "num_predict": 2048},
    })


def prompt(locale: str, row: dict, seeds: list[str]) -> tuple[str, str]:
    system = (
        "You are a professional B2B ecommerce localiser. Return one JSON object only, no markdown. "
        "This is a machine draft for native review. Never invent consumer offers, urgency, reviews, ratings, "
        "discounts or legal claims. Preserve English brand and technical tokens."
    )
    user = f"""Draft locale resources for WordPress locale {locale} ({row['cldr_locale']}).
Register: {row['register']['tone']}; required address pronoun: {row['register']['pronoun']}.
Destination/currency: {row['default_destination']} / {row['currency']}.
Price presentation: {row['price_presentation']}.

Return exactly this JSON shape:
{{
  "language_name": "...",
  "style_rules": [at least 8 concise rules],
  "forbidden_register_terms": [informal/wrong-register pronouns or empty],
  "seeds": {{each of the 40 exact English keys below: translated string}},
  "terms": [at least 60 objects {{"en":"exact supplied term","translation":"...","article":"... or empty","plural":"... or empty","keep_english":true|false}}],
  "assistant": {{each intent id below: at least 5 lowercase keyword strings}},
  "dmcc": {{
    "patterns": {{"was_price":[phrases],"ratings":[phrases],"urgency":[phrases],"badge":[phrases],"superlative":[phrases]}},
    "negators": [at least 3 words],
    "negatable": [at least 5 words from ratings/badges],
    "cases": [at least 20 objects {{"phrase":"...","expected":"DROP|KEEP","class":"..."}}; at least 12 DROP and 8 KEEP]
  }}
}}
Do not translate terms marked as international technical vocabulary when natural usage keeps English.
Seed keys: {json.dumps(seeds, ensure_ascii=False)}
Term source list: {json.dumps(COMMERCE_TERMS, ensure_ascii=False)}
Intent ids and English meaning: {json.dumps(INTENTS, ensure_ascii=False)}
"""
    return system, user


def validate_resource(locale: str, resource: dict, seeds: list[str]) -> list[str]:
    failures = []
    if len(resource.get("style_rules", [])) < 8:
        failures.append("style_rules<8")
    got_seeds = resource.get("seeds", {})
    if not isinstance(got_seeds, dict) or len([key for key in seeds if str(got_seeds.get(key, "")).strip()]) < 40:
        failures.append("seeds<40")
    terms = resource.get("terms", [])
    valid_terms = [row for row in terms if isinstance(row, dict) and row.get("en") and row.get("translation")]
    if len(valid_terms) < 60:
        failures.append("terms<60")
    assistant = resource.get("assistant", {})
    for intent in INTENTS:
        if len(assistant.get(intent, [])) < 5:
            failures.append(f"assistant:{intent}<5")
    dmcc = resource.get("dmcc", {})
    cases = dmcc.get("cases", [])
    drops = sum(row.get("expected") == "DROP" for row in cases if isinstance(row, dict))
    keeps = sum(row.get("expected") == "KEEP" for row in cases if isinstance(row, dict))
    if len(cases) < 20 or drops < 12 or keeps < 8:
        failures.append(f"dmcc_cases={len(cases)}/{drops}/{keeps}")
    for category in ("was_price", "ratings", "urgency", "badge", "superlative"):
        if not dmcc.get("patterns", {}).get(category):
            failures.append(f"dmcc:{category}=empty")
    return failures


def repair_dmcc(locale: str, resource: dict, failures: list[str], system: str) -> tuple[dict, float]:
    """Request only the missing DMCC material; full-object repairs exceed the proxy timeout."""
    dmcc = resource.setdefault("dmcc", {})
    cases = [row for row in dmcc.get("cases", []) if isinstance(row, dict)]
    drops = sum(row.get("expected") == "DROP" for row in cases)
    keeps = sum(row.get("expected") == "KEEP" for row in cases)
    missing_groups = [name for name in ("was_price", "ratings", "urgency", "badge", "superlative") if not dmcc.get("patterns", {}).get(name)]
    need_drop = max(0, 14 - drops)
    need_keep = max(0, 10 - keeps)
    case_rule = f"Return exactly {need_drop} localized forbidden phrases and exactly {need_keep} localized legitimate phrases."
    addition, elapsed = chat_json(locale, system, f"""Add only the missing material to this {locale}
B2B misleading-advertising gate. {case_rule} Return JSON only as
{{"drop_phrases":[strings],"keep_phrases":[strings],
"patterns":{{each missing group {json.dumps(missing_groups)}: at least 4 short literal phrases}},
"negators":[],"negatable":[]}}. Do not repeat these existing phrases:
{json.dumps([row.get('phrase', '') for row in cases], ensure_ascii=False)}
Current failures: {json.dumps(failures)}""")
    dmcc.setdefault("cases", []).extend(
        {"phrase": str(phrase).strip(), "expected": expected, "class": kind}
        for key, expected, kind in (("drop_phrases", "DROP", "machine_draft_refusal"), ("keep_phrases", "KEEP", "legitimate"))
        for phrase in addition.get(key, [])
        if str(phrase).strip()
    )
    patterns = dmcc.setdefault("patterns", {})
    for name, values in addition.get("patterns", {}).items():
        patterns.setdefault(name, []).extend(value for value in values if str(value).strip())
    for key in ("negators", "negatable"):
        dmcc.setdefault(key, []).extend(value for value in addition.get(key, []) if str(value).strip())
        dmcc[key] = list(dict.fromkeys(dmcc[key]))
    return dmcc, elapsed


def draft_dmcc_small(locale: str) -> tuple[dict, float, int]:
    """Draft a complete gate through small responses when the full schema is empty."""
    pattern_prompts = {
        "was_price": "was-price, crossed-out previous-price, or before-price claims",
        "ratings": "rating, review-count, or star claims",
        "urgency": "urgency, scarcity, countdown, or limited-stock claims",
        "badge": "deal, bestseller, popular, or promotional badge claims",
        "superlative": "unproven best, cheapest, leading, or number-one claims",
    }
    patterns = {}
    elapsed = 0.0
    calls = 0
    for category, meaning in pattern_prompts.items():
        result, took = chat_json(
            locale,
            "Return one JSON object only.",
            f"Write at least four short literal {locale} B2B ecommerce phrases for {meaning}. "
            "Return an object with a phrases array.",
        )
        patterns[category] = result.get("phrases", [])
        elapsed += took
        calls += 1
    drop_result, took = chat_json(
        locale,
        "Return one JSON object only.",
        f"Write fourteen distinct {locale} B2B ecommerce phrases that must be refused because they "
        "make misleading price, rating, urgency, badge, or unproven superlative claims. "
        "Return an object with a phrases array.",
    )
    elapsed += took
    calls += 1
    keep_result, took = chat_json(
        locale,
        "Return one JSON object only.",
        f"Write ten distinct legitimate {locale} B2B ecommerce phrases about truthful price, VAT, "
        "delivery, returns, stock facts, or product specifications. Return an object with a phrases array.",
    )
    elapsed += took
    calls += 1
    qualifier_result, took = chat_json(
        locale,
        "Return one JSON object only.",
        f"For a {locale} advertising gate, return an object with a negators array of at least three "
        "negation words and a negatable array of at least five rating or badge nouns.",
    )
    elapsed += took
    calls += 1
    cases = [
        {"phrase": str(phrase).strip(), "expected": expected, "class": kind}
        for phrases, expected, kind in (
            (drop_result.get("phrases", []), "DROP", "machine_draft_refusal"),
            (keep_result.get("phrases", []), "KEEP", "legitimate"),
        )
        for phrase in phrases
        if str(phrase).strip()
    ]
    return {
        "patterns": patterns,
        "negators": qualifier_result.get("negators", []),
        "negatable": qualifier_result.get("negatable", []),
        "cases": cases,
    }, elapsed, calls


def write_tsv(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def render_outputs(locale: str, row: dict, resource: dict, self_check: dict, elapsed: float) -> None:
    base = LOCALES / locale
    base.mkdir(parents=True, exist_ok=True)
    dash = locale.replace("_", "-")
    lang = locale.split("_", 1)[0]
    style = [
        f"# {locale} theme2exsel machine-draft playbook",
        "",
        "Review state: machine_draft. Native review is required before launch.",
        f"Register: {row['register']['tone']} ({row['register']['pronoun']}).",
        f"Price presentation: {row['price_presentation']} for default destination {row['default_destination']}.",
        f"Typography: CLDR decimal '{row['number_format']['decimal']}' and grouping '{row['number_format']['thousand']}' with currency position {row['number_format']['currency_position']}.",
        "",
        "## Style rules",
        *[f"- {rule}" for rule in resource.get("style_rules", [])],
        "",
        "## 40 seed commerce strings",
        "",
        "| English source | Machine draft |",
        "|---|---|",
        *[
            "| " + str(source).replace("|", "\\|").replace("\n", " ") + " | "
            + str(target).replace("|", "\\|").replace("\n", " ") + " |"
            for source, target in list(resource.get("seeds", {}).items())[:40]
        ],
        "",
        "```check-config",
        json.dumps({
            "locale": locale,
            "register": row["register"],
            "plural_forms": row["plural_forms"],
            "nplurals": row["nplurals"],
            "forbidden_register_terms": resource.get("forbidden_register_terms", []),
            "max_expansion": 2.0,
            "style_version": "1.2.0-dev-machine-draft",
        }, ensure_ascii=False, indent=2),
        "```",
        "",
        "## Seed self-check",
        f"Second model: translategemma:27b; result keys: {', '.join(sorted(self_check)) if self_check else 'unparseable response recorded in resource.json'}.",
    ]
    atomic_write_text(base / f"style_{dash}.md", "\n".join(style) + "\n", newline="\n")
    terms = []
    for index, item in enumerate(resource.get("terms", []), 1):
        if not isinstance(item, dict) or not item.get("en") or not item.get("translation"):
            continue
        terms.append({
            "id": f"{lang}-{index:03d}", "en": item["en"], "translation": item["translation"],
            "article": item.get("article", ""), "plural": item.get("plural", ""),
            "keep_en": "1" if item.get("keep_english") else "0", "status": "machine_draft",
        })
    write_tsv(base / f"termbase_{lang}.tsv", ["id", "en", "translation", "article", "plural", "keep_en", "status"], terms)
    seed_rows = [{"en": key, "translation": value, "status": "machine_draft"} for key, value in resource.get("seeds", {}).items()]
    write_tsv(base / f"tm_{dash}.tsv", ["en", "translation", "status"], seed_rows)
    atomic_write_text(base / "dmcc_lexicon.json", json.dumps(resource.get("dmcc", {}), ensure_ascii=False, indent=2) + "\n")
    atomic_write_text(base / "assistant_intents.json", json.dumps(resource.get("assistant", {}), ensure_ascii=False, indent=2) + "\n")
    resource_doc = {**resource, "_review_state": "machine_draft", "_seed_self_check": self_check, "_pod_elapsed_s": round(elapsed, 3)}
    atomic_write_text(base / "resource.json", json.dumps(resource_doc, ensure_ascii=False, indent=2) + "\n")
    PLAYBOOKS.mkdir(parents=True, exist_ok=True)
    atomic_write_text(PLAYBOOKS / f"{locale}.md", "\n".join(style) + "\n")


def draft_locale(locale: str, row: dict, seeds: list[str], force: bool) -> dict:
    resource_path = LOCALES / locale / "resource.json"
    if resource_path.is_file() and not force:
        resource = json.loads(resource_path.read_text(encoding="utf-8"))
        failures = validate_resource(locale, resource, seeds)
        if not failures:
            render_outputs(
                locale,
                row,
                resource,
                resource.get("_seed_self_check", {}),
                float(resource.get("_pod_elapsed_s", 0.0)),
            )
            return {"locale": locale, "status": "cached", "calls": 0, "elapsed_s": 0.0}
        if all(failure.startswith("dmcc") for failure in failures):
            elapsed = 0.0
            calls = 0
            while failures and calls < 3 and all(failure.startswith("dmcc") for failure in failures):
                repaired, took = repair_dmcc(
                    locale,
                    resource,
                    failures,
                    "Return complete JSON only; keep ordinary truthful B2B wording allowed.",
                )
                resource["dmcc"] = repaired
                elapsed += took
                calls += 1
                failures = validate_resource(locale, resource, seeds)
            render_outputs(locale, row, resource, resource.get("_seed_self_check", {}), elapsed)
            return {"locale": locale, "status": "PASS" if not failures else "GATED_FAILURE", "failures": failures, "calls": calls, "elapsed_s": round(elapsed, 3)}

    # Fast path: the 4K generation budget fits one complete locale resource.  A second model
    # checks the 40 seed strings.  The older split-batch path below remains the bounded fallback
    # when a locale's monolithic response is incomplete or fails deterministic validation.
    full_calls = 0
    full_elapsed = 0.0
    try:
        if os.environ.get("THEME2EXSEL_MONOLITHIC_LOCALE_DRAFT") != "1":
            raise RuntimeError("monolithic draft disabled: Cloudflare proxy returns HTTP 524")
        full_system, full_user = prompt(locale, row, seeds)
        resource, took = chat_json(locale, full_system, full_user)
        full_calls += 1
        full_elapsed += took
        failures = validate_resource(locale, resource, seeds)
        if not failures or all(failure.startswith("dmcc") for failure in failures):
            check, check_took = generate_json(locale, f"""Review these {locale} B2B ecommerce seed translations for
register {row['register']['pronoun']}, preserved placeholders/tags, price wording and natural language.
Return JSON only as {{"verdict":"PASS|FIX","issues":["..."],"corrected_seeds":{{}}}}.
Drafts: {json.dumps(resource.get('seeds', {}), ensure_ascii=False)}""")
            full_calls += 1
            full_elapsed += check_took
            corrected = check.get("corrected_seeds", {})
            if isinstance(corrected, dict):
                for key, value in corrected.items():
                    if key in resource.get("seeds", {}) and str(value).strip():
                        resource["seeds"][key] = str(value).strip()
            repair_calls = 0
            failures = validate_resource(locale, resource, seeds)
            while failures and repair_calls < 3 and all(failure.startswith("dmcc") for failure in failures):
                repaired, repair_took = chat_json(locale, full_system, f"""Repair this {locale} dmcc JSON so every
pattern group is non-empty and the corpus has >=24 cases, >=14 DROP and >=10 KEEP.
Return the complete dmcc object only. Failures: {json.dumps(failures)}
Current: {json.dumps(resource.get('dmcc', {}), ensure_ascii=False)}""")
                resource["dmcc"] = repaired
                full_calls += 1
                repair_calls += 1
                full_elapsed += repair_took
                failures = validate_resource(locale, resource, seeds)
            if not failures:
                self_check = {"passes": [check], "verdict": check.get("verdict", "REVIEW")}
                render_outputs(locale, row, resource, self_check, full_elapsed)
                return {"locale": locale, "status": "PASS", "failures": [], "calls": full_calls, "elapsed_s": round(full_elapsed, 3)}
    except Exception:
        # The split path below is deliberately retained as the reliable fallback.  The call log
        # already records the failed/retried pod request without persisting response text.
        pass

    system = (
        "You are a professional B2B ecommerce localiser. Return JSON only. This is a machine draft "
        "for native review. Do not invent offers, ratings, urgency, reviews, discounts or legal claims."
    )
    elapsed = full_elapsed
    calls = full_calls
    try:
        style, took = chat_json(locale, system, f"""For {locale} ({row['cldr_locale']}), required register
{row['register']['tone']} with pronoun {row['register']['pronoun']}, return
{{"language_name":"...","style_rules":[at least 8 concise rules],"forbidden_register_terms":[wrong-register pronouns],
"assistant":{{each of {json.dumps(list(INTENTS))}: at least 5 lowercase intent keywords}}}}.
Intent meanings: {json.dumps(INTENTS, ensure_ascii=False)}""")
        elapsed += took
        calls += 1
    except RuntimeError:
        # Some model/locale combinations return an empty response for the larger combined
        # schema.  Keep the retry bounded, but split the same pod-authored material into small
        # JSON objects before deterministic validation and merging.
        rules, took = chat_json(
            locale,
            "Return one JSON object only.",
            f"Write eight concise {locale} B2B ecommerce style rules for a "
            f"{row['register']['tone']} register. Return an object with a rules array.",
        )
        elapsed += took
        calls += 1
        forbidden, took = chat_json(
            locale,
            "Return one JSON object only.",
            f"List informal pronouns and possessives that are forbidden when {locale} uses the "
            f"formal pronoun {row['register']['pronoun']}. Return an object with a terms array.",
        )
        elapsed += took
        calls += 1
        assistant_sets = {}
        for intent, meanings in INTENTS.items():
            intent_result, took = chat_json(
                locale,
                "Return one JSON object only.",
                f"Write at least five lowercase {locale} B2B ecommerce keywords for the assistant "
                f"intent {intent}, meaning {', '.join(meanings)}. Return an object with a keywords array.",
            )
            elapsed += took
            calls += 1
            assistant_sets[intent] = intent_result.get("keywords", [])
        style = {
            "language_name": locale,
            "style_rules": rules.get("rules", []),
            "forbidden_register_terms": forbidden.get("terms", []),
            "assistant": assistant_sets,
        }
    try:
        dmcc, took = chat_json(locale, system, f"""Draft a {locale} B2B misleading-advertising gate lexicon from
these forbidden classes: was/struck-through prices; ratings/reviews/stars; urgency/scarcity/countdowns;
deal/bestseller badges; unproven superlatives. Ordinary truthful price, VAT, delivery and product-spec wording
must remain allowed. Return JSON only:
{{"patterns":{{"was_price":[at least 4 phrases],"ratings":[at least 5],"urgency":[at least 5],
"badge":[at least 4],"superlative":[at least 4]}},"negators":[at least 3 words],
"negatable":[at least 5 rating/badge nouns],"cases":[at least 20 objects
{{"phrase":"...","expected":"DROP|KEEP","class":"..."}} with >=12 DROP and >=8 KEEP]}}""")
        elapsed += took
        calls += 1
    except RuntimeError:
        dmcc, took, dmcc_calls = draft_dmcc_small(locale)
        elapsed += took
        calls += dmcc_calls
    terms = []
    for offset in range(0, len(COMMERCE_TERMS), 20):
        batch = COMMERCE_TERMS[offset:offset + 20]
        result, took = chat_json(locale, system, f"""Translate these exact English B2B ecommerce terms to {locale}
using register {row['register']['pronoun']}. Return JSON only as {{"terms":[one object per input in order:
{{"en":"exact input","translation":"...","article":"... or empty","plural":"... or empty",
"keep_english":true|false}}]}}. Inputs: {json.dumps(batch, ensure_ascii=False)}""")
        terms.extend(result.get("terms", []))
        elapsed += took
        calls += 1
    seed_map = {}
    self_checks = []
    for offset in range(0, len(seeds), 20):
        batch = seeds[offset:offset + 20]
        result, took = chat_json(locale, system, f"""Translate each exact key to {locale} for a B2B WordPress theme,
using required pronoun {row['register']['pronoun']}. Preserve every printf token, brace token and HTML tag.
Return JSON only as {{"seeds":{{"exact English key":"translation"}}}} for all inputs:
{json.dumps(batch, ensure_ascii=False)}""")
        seed_map.update(result.get("seeds", {}))
        elapsed += took
        calls += 1
        check_input = {key: seed_map.get(key, "") for key in batch}
        try:
            check, check_took = generate_json(locale, f"""Review these {locale} B2B ecommerce translations for
register {row['register']['pronoun']}, preserved placeholders/tags and natural language. Return JSON only as
{{"verdict":"PASS|FIX","issues":["..."],"corrected_seeds":{{}}}}. Drafts:
{json.dumps(check_input, ensure_ascii=False)}""")
        except Exception as exc:  # noqa: BLE001 - visible in resource and gates
            check, check_took = {"verdict": "UNPARSEABLE", "issues": [str(exc)[:300]]}, 0.0
        self_checks.append(check)
        elapsed += check_took
        calls += 1
    resource = {
        "language_name": style.get("language_name", locale),
        "style_rules": style.get("style_rules", []),
        "forbidden_register_terms": style.get("forbidden_register_terms", []),
        "assistant": style.get("assistant", {}),
        "dmcc": dmcc,
        "terms": terms,
        "seeds": seed_map,
    }
    failures = validate_resource(locale, resource, seeds)
    repair_calls = 0
    while failures and repair_calls < 3 and all(failure.startswith("dmcc") for failure in failures):
        repaired, took = repair_dmcc(locale, resource, failures, system)
        resource["dmcc"] = repaired
        elapsed += took
        calls += 1
        repair_calls += 1
        failures = validate_resource(locale, resource, seeds)
    self_check = {"passes": self_checks, "verdict": "PASS" if all(item.get("verdict") == "PASS" for item in self_checks) else "FIX_OR_REVIEW"}
    render_outputs(locale, row, resource, self_check, elapsed)
    return {"locale": locale, "status": "PASS" if not failures else "GATED_FAILURE", "failures": failures, "calls": calls, "elapsed_s": round(elapsed, 3)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locale", action="append", help="limit to a locale (repeatable)")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    registry = load_registry()
    requested = set(args.locale or [])
    targets = {
        locale: row for locale, row in registry.items()
        if locale not in ("en_GB", "nl_NL") and row["launch_state"] != "planned" and (not requested or locale in requested)
    }
    seeds = seed_sources()
    results = []
    with futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(draft_locale, locale, row, seeds, args.force): locale for locale, row in targets.items()}
        for job in futures.as_completed(jobs):
            locale = jobs[job]
            try:
                result = job.result()
            except Exception as exc:  # noqa: BLE001 - per-locale stop is recorded
                result = {"locale": locale, "status": "ERROR", "failures": [f"{type(exc).__name__}: {exc}"], "calls": 0, "elapsed_s": 0.0}
            results.append(result)
            receipt("bootstrap-locale", **result)
    results.sort(key=lambda item: list(registry).index(item["locale"]))
    atomic_write_text(OUT / "bootstrap-eu-locales.json", json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    bad = [row for row in results if row["status"] in ("ERROR", "GATED_FAILURE")]
    receipt("bootstrap", locales=len(results), failures=len(bad), calls=sum(row.get("calls", 0) for row in results))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
