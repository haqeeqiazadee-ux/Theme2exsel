"""Draft set 2: theme2exsel Customizer theme_mod content keys, nl_NL register 'je'.

Enumerated read-only from roadmap/phase2/amazon_own/theme2exsel/inc/customizer.php
(theme2exsel_option_defaults(), theme2exsel_default_terms(), the six hero-tile
settings) - the only theme_mod-backed content with an actual founder-editable
English default. Two categories of key have NO static default to translate:

- t2x_answer_heading / t2x_answer_text: default '' - home.php builds them at
  render time from the site name and the store's own live departments.
- t2x_hero_{0..5}_title / _sub: default '' - home.php fills them at render time
  from the six largest real product categories (name + item count).
- Department labels (catalogue-data.php theme2exsel_top_departments() /
  theme2exsel_child_departments()): not a theme_mod at all - they are the live
  WooCommerce/Icecat category names. Nothing static to draft at the theme layer;
  recorded here as a data gap for the report, not sent to the pod.

Output: CSV (key, en, nl_draft, status, gate_flags, needs_review). In-band draft marking
(NL-LOC-M2 QA verdict NLQ2-009, research/localisation/qa/NL-LOC-M2-QA-20260925-verdict.md):
every row carries status=DRAFT and the file opens with a DRAFT banner comment line, so the
CSV is self-marked even if it is opened outside this repo's review process.
"""
from __future__ import annotations

import csv
import pathlib

from . import gates
from . import ollama_client

CSV_DRAFT_BANNER = (
    "# DRAFT - requires native + legal review. Not for publication. "
    "See research/localisation/qa/NL-LOC-M2-QA-20260925-verdict.md (NLQ2-009) "
    "and research/localisation/content-drafts/receipt.json.\r\n"
)
CSV_FIELDNAMES = ["key", "en", "nl_draft", "status", "gate_flags", "needs_review"]

SYSTEM_PROMPT = """You are drafting Dutch (nl_NL) storefront UI copy for Exsel, a B2B-only IT hardware
webshop (exsel.shop, theme2exsel). You translate short English theme content strings (headings,
labels, one-line copy) into Dutch.

REGISTER (mandatory):
- "je/jouw", professional-informal, second person. Never "u" or "uw".
- CTAs and action labels start with a verb (imperative: "Vraag offerte aan", "Bekijk"; or infinitive: "Inloggen").
- No exclamation marks. No superlatives without proof. Short, plain, no "Wij zijn blij om...".

TYPOGRAPHY (mandatory):
- Sentence case only, never Title Case.
- Dutch compounds are one word (never "server geheugen"; write "servergeheugen").
- Currency "€ 1.234,56"; percent with no space "21%"; "btw" lowercase in running text.

TERMINOLOGY: trade = zakelijk (zakelijke klanten, zakelijk account); department = categorie;
quote = offerte; quote list = offertelijst; basket = winkelwagen; enquiry = aanvraag;
price on enquiry = prijs op aanvraag; automated helper = automatische assistent.

OUTPUT: reply with ONLY the Dutch translation of the given string, nothing else - no quotes,
no explanation, no alternate options, on one line (or a short paragraph if the source is a
paragraph). Keep it close in length to the source; this is UI copy with tight layout budgets."""


def _customizer_defaults() -> dict:
    """English defaults, transcribed read-only from customizer.php theme2exsel_option_defaults()."""
    return {
        "t2x_deliver_to": "United Kingdom",
        "t2x_locale_pills": "United Kingdom, English",
        "t2x_answer_kicker": "Trade supply · UK",
        "t2x_answer_heading": "",
        "t2x_answer_text": "",
        "t2x_footer_h1": "Get to know us",
        "t2x_footer_h2": "Trade with us",
        "t2x_footer_h3": "Shop by department",
        "t2x_footer_h4": "Let us help you",
    }


def _trade_terms() -> list[dict]:
    """The nine trade terms, transcribed read-only from theme2exsel_default_terms()."""
    return [
        {"label": "Pricing", "text": "This page carries no price: trade terms are quoted per customer. A quoted price is exclusive of VAT, and VAT is charged on our VAT invoice.", "cite": "Terms 9.3", "url": "/terms-and-conditions/"},
        {"label": "Quantity", "text": "Single units welcome; any quantity quoted.", "cite": "Dropshipping page", "url": "/dropshipping/"},
        {"label": "Delivery", "text": "To your address, or direct to your end customer. The contract forms when we email a Dispatch Confirmation - or, for goods sent straight to your customer, a Reservation Confirmation.", "cite": "Terms 5.4, 5.5 and 6.1", "url": "/terms-and-conditions/"},
        {"label": "Returns", "text": "Request a return within 14 days of delivery, by email, quoting the invoice number. Authorised hardware returns must be unused and complete in unopened original packaging, returned at your cost within 28 business days of authorisation.", "cite": "Returns policy and Terms 12", "url": "/refund-and-returns-policy/"},
        {"label": "Cancellation", "text": "An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms.", "cite": "Terms 6", "url": "/terms-and-conditions/"},
        {"label": "Resold goods", "text": "Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery.", "cite": "Terms 12", "url": "/terms-and-conditions/"},
        {"label": "Damage", "text": "Report faulty, damaged or wrong items within 3 working days of receipt.", "cite": "Returns policy", "url": "/refund-and-returns-policy/"},
        {"label": "Warranty", "text": "We assign to you whatever guarantee or warranty rights we hold against the manufacturer. That transfers our rights; it does not add to them.", "cite": "Terms 10.1", "url": "/terms-and-conditions/"},
        {"label": "Account", "text": "You must register an account and pass our credit checks before you can place an order; a credit account can be applied for and may be refused.", "cite": "Terms 4.1 and 9.8", "url": "/terms-and-conditions/"},
    ]


def _runtime_derived_keys() -> list[str]:
    """Keys whose default is '' and whose real content is computed at render time - not draftable."""
    keys = ["t2x_answer_heading", "t2x_answer_text"]
    for i in range(6):
        keys.append(f"t2x_hero_{i}_title")
        keys.append(f"t2x_hero_{i}_sub")
    return keys


def enumerate_rows() -> tuple[list[dict], list[dict]]:
    """Returns (translatable_rows, dnt_rows) each as {'key', 'en'} dicts. translatable_rows go to the pod."""
    translatable = []
    dnt = []

    defaults = _customizer_defaults()
    for key, en in defaults.items():
        if en == "":
            continue  # runtime-derived, handled below as its own note row
        translatable.append({"key": key, "en": en})

    for i, term in enumerate(_trade_terms()):
        translatable.append({"key": f"t2x_term_{i}_label", "en": term["label"]})
        translatable.append({"key": f"t2x_term_{i}_text", "en": term["text"]})
        dnt.append({"key": f"t2x_term_{i}_cite", "en": term["cite"], "why": "clause reference, kept as in the source (style guide sec 5)"})
        dnt.append({"key": f"t2x_term_{i}_url", "en": term["url"], "why": "site-relative path, not language content"})

    for key in _runtime_derived_keys():
        dnt.append({"key": key, "en": "", "why": "no static default - home.php derives this from live category/product data at render time"})

    dnt.append({"key": "department labels (catalogue-data.php)", "en": "", "why": "not a theme_mod - live WooCommerce/Icecat category names; nothing static to draft at the theme layer"})

    return translatable, dnt


def draft_row(row: dict, *, endpoint: str, model: str, ledger: ollama_client.PodCallLedger) -> dict:
    result = ollama_client.chat_with_retry(SYSTEM_PROMPT, row["en"], endpoint=endpoint, model=model, max_attempts=2)
    ledger.record(f"customizer:{row['key']}:draft", result)

    if not result.ok:
        return {**row, "nl_draft": "", "gate_flags": f"pod-call-failed: {result.error}", "needs_review": True}

    draft_text = result.content.strip().strip('"')
    gate = gates.run_all_gates(row["en"], draft_text, mode="ui")

    reprompted = False
    if not gate.passed:
        failure_list = "\n".join(f"- [{f.gate_id}] {f.why}" for f in gate.flags)
        retry_system = SYSTEM_PROMPT + f"\n\nYour previous translation of this exact string failed these checks - fix them and reply with only the corrected Dutch string:\n{failure_list}"
        retry_prompt = f"Source: {row['en']}\nYour previous (flawed) translation: {draft_text}"
        retry_result = ollama_client.chat_with_retry(retry_system, retry_prompt, endpoint=endpoint, model=model, max_attempts=2)
        ledger.record(f"customizer:{row['key']}:reprompt", retry_result)
        reprompted = True
        if retry_result.ok:
            retry_text = retry_result.content.strip().strip('"')
            retry_gate = gates.run_all_gates(row["en"], retry_text, mode="ui")
            if len(retry_gate.flags) < len(gate.flags) or retry_gate.passed:
                draft_text = retry_text
                gate = retry_gate

    flags_str = "; ".join(f"{f.gate_id}: {f.why}" for f in gate.flags)
    return {
        **row,
        "nl_draft": draft_text,
        "gate_flags": flags_str,
        "needs_review": (not gate.passed) or reprompted,
    }


def run(*, endpoint: str, model: str, out_dir: pathlib.Path, ledger: ollama_client.PodCallLedger) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    translatable, dnt = enumerate_rows()

    drafted_rows = [draft_row(row, endpoint=endpoint, model=model, ledger=ledger) for row in translatable]

    out_path = out_dir / "customizer-content.nl_NL.draft.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        fh.write(CSV_DRAFT_BANNER)
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for row in drafted_rows:
            writer.writerow({**row, "status": "DRAFT"})
        for row in dnt:
            writer.writerow({"key": row["key"], "en": row["en"], "nl_draft": "", "status": "DRAFT", "gate_flags": "", "needs_review": f"not translated: {row['why']}"})

    return {
        "path": str(out_path),
        "translatable_count": len(translatable),
        "dnt_count": len(dnt),
        "needs_review_count": sum(1 for r in drafted_rows if r["needs_review"]),
        "rows": drafted_rows,
        "dnt_rows": dnt,
    }
