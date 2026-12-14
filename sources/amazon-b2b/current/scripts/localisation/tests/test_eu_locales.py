from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import polib
from babel import Locale
from babel.numbers import get_currency_precision, get_decimal_symbol, get_group_symbol

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "scripts" / "localisation"
THEME = ROOT / "roadmap" / "phase2" / "amazon_own" / "theme2exsel"
sys.path.insert(0, str(SCRIPTS))

from common import html_tags, placeholders  # noqa: E402
from build_locale_content import label_pattern, literal_pattern, validate_and_compile  # noqa: E402
from locale_pipeline import gate_form  # noqa: E402
from locale_registry_source import LEGAL_REVIEW_KEYS, LOCALE_SPECS  # noqa: E402


EXPECTED = [
    "en_GB", "en_US", "en_IE", "nl_NL", "nl_BE", "fr_FR", "fr_BE", "de_DE", "de_AT",
    "it_IT", "es_ES", "pt_PT", "pl_PL", "cs_CZ", "sk_SK", "hu_HU", "ro_RO",
    "bg_BG", "el", "hr", "sl_SI", "lt_LT", "lv", "et", "fi", "sv_SE", "da_DK",
    "mt_MT", "ga", "de_CH", "nb_NO",
]


def registry() -> dict:
    return json.loads((THEME / "docs" / "locale-registry.json").read_text(encoding="utf-8"))


def test_registry_is_single_source_and_cldr_formats_match() -> None:
    rows = registry()
    assert list(rows) == EXPECTED
    assert [spec.wp_locale for spec in LOCALE_SPECS] == EXPECTED
    for spec in LOCALE_SPECS:
        row = rows[spec.wp_locale]
        locale = Locale.parse(spec.cldr_locale)
        assert row["number_format"]["thousand"] == get_group_symbol(locale=locale)
        assert row["number_format"]["decimal"] == get_decimal_symbol(locale=locale)
        expected_decimals = spec.currency_decimals if spec.currency_decimals is not None else get_currency_precision(spec.currency)
        assert row["number_format"]["decimals"] == expected_decimals
        assert row["currency_decimals"] == expected_decimals
        assert row["plural_forms"] == spec.plural_forms
        assert row["nplurals"] == spec.nplurals


def test_registry_policy_invariants() -> None:
    rows = registry()
    assert rows["en_GB"]["launch_state"] == "reviewed_native"
    assert rows["nl_NL"]["launch_state"] == "in_review"
    assert rows["mt_MT"]["launch_state"] == rows["ga"]["launch_state"] == "machine_draft"
    assert all("native review" in rows[locale]["note"] for locale in ("mt_MT", "ga"))
    assert rows["bg_BG"]["currency"] == "EUR"
    assert "2026-01-01" in rows["bg_BG"]["note"]
    assert rows["hu_HU"]["currency_decimals"] == 0
    assert rows["de_CH"]["number_format"]["thousand"] == "’"
    for row in rows.values():
        expected = ("us_tax_breakdown" if row["default_destination"] == "US" else
                    "net_plus_vat" if row["default_destination"] in ("GB", "NL") else "all_inclusive")
        assert row["price_presentation"] == expected
        assert row["language_packs"]["status"] in ("verified", "unverified", "unverified_offline")


def test_legal_review_routes_are_distinct_from_approved_policy_routes() -> None:
    rows = registry()
    assert len(rows) == 31
    for row in rows.values():
        assert set(row["legal_pages"]) == {"terms", "privacy", "returns"}
        assert set(row["legal_review_pages"]) == set(LEGAL_REVIEW_KEYS)
        assert row["legal_review_pages"]["product_info"] == "exsel-review-product-info"
        assert all(path.startswith("exsel-review-") for path in row["legal_review_pages"].values())
        assert row["legal_schedule_approval"] == "no_approval_evidenced"


def test_all_pack_locales_have_machine_draft_resources_and_content() -> None:
    rows = registry()
    content = json.loads((THEME / "docs" / "locale-content.json").read_text(encoding="utf-8"))
    expected = [k for k, row in rows.items() if k not in ("en_GB", "en_US", "nl_NL") and row["launch_state"] != "planned"]
    assert content["locales"] == expected
    for locale in expected:
        resource = json.loads((SCRIPTS / "locales" / locale / "resource.json").read_text(encoding="utf-8"))
        assert resource["_review_state"] == "machine_draft"
        assert len(resource["terms"]) >= 60
        assert len(resource["seeds"]) >= 40
        assert all(len(resource["assistant"][intent]) >= 5 for intent in ("find", "delivery", "returns", "warranty", "price", "business", "quote"))
        cases = resource["dmcc"]["cases"]
        assert len(cases) >= 20
        assert sum(row["expected"] == "DROP" for row in cases) >= 12
        assert sum(row["expected"] == "KEEP" for row in cases) >= 8


def test_generated_lexicons_do_not_treat_bare_labels_as_claims() -> None:
    rows = registry()
    for locale, row in rows.items():
        if locale in ("en_GB", "en_US", "nl_NL") or row["launch_state"] == "planned":
            continue
        resource = json.loads((SCRIPTS / "locales" / locale / "resource.json").read_text(encoding="utf-8"))
        compiled, _ = validate_and_compile(locale, resource)
        patterns = [body for body, _ in compiled["lexicon"]["patterns"]]
        for phrases in resource["dmcc"].get("patterns", {}).values():
            for phrase in phrases:
                if str(phrase).strip().endswith((":", "：")):
                    assert literal_pattern(str(phrase)) not in patterns
        if locale == "fr_FR":
            assert not any(re.search(body, "Note : fourni sans piles.", re.IGNORECASE) for body in patterns)


def test_generated_labels_need_a_claim_value() -> None:
    def hit(phrase: str, kind: str, text: str) -> bool:
        return re.search(label_pattern(phrase, kind), text, re.IGNORECASE) is not None

    # claim-in-itself labels: any value after the colon
    assert hit("Offre limitée :", "urgency", "Offre limitée : valable demain.")
    assert hit("Meilleure vente :", "badge", "Meilleure vente : imprimante laser.")
    assert not hit("Offre limitée :", "urgency", "Cette offre limitée est réservée aux comptes.")
    # ambiguous labels: only with a score / grade / rank / priced value
    for text in ("Note : 4,5/5", "Note : 4 sur 5", "Note : 4,5", "Note : ★★★★", "Note : A+", "Note : #1"):
        assert hit("Note :", "ratings", text), text
    for text in ("Note : fourni sans piles.", "Note : 2 piles incluses.", "Note : 4,5 heures d'autonomie.", "Note : 4,5.10 firmware.", "Note : Note4 compatible."):
        assert not hit("Note :", "ratings", text), text
    assert hit("Était :", "was_price", "Était : 199 €")
    assert hit("Au lieu de :", "was_price", "Au lieu de : € 49,99")
    assert not hit("Était :", "was_price", "Était : le câble fourni est noir.")
    assert not hit("Au lieu de :", "was_price", "Au lieu de : brancher ce port, utilisez le port USB-C.")


def test_pipeline_generic_gates_cover_parity_register_and_english() -> None:
    assert placeholders("Save %1$s {count}") == ["%1$s", "{count}"]
    assert html_tags("<strong>Save</strong>") == ["<strong>", "</strong>"]
    failures = gate_form("Save %1$s", "Save", ["du"])
    assert "placeholder_parity" in failures
    assert "english_leftover" in gate_form("Checkout", "Checkout", [])
    assert "register_or_variant:du" in gate_form("Your order", "Dein Auftrag du", ["du"])


def test_price_fixture_covers_every_currency_and_presentation() -> None:
    rows = registry()
    fixture = json.loads((THEME / "tests" / "fixtures" / "locale_price_golden.json").read_text(encoding="utf-8"))["cases"]
    currencies = {row["currency"] for row in rows.values()}
    presentations = {"net_plus_vat", "all_inclusive", "us_tax_breakdown"}
    assert len(fixture) == len(currencies) * len(presentations)
    assert {(row["currency"], row["presentation"]) for row in fixture} == {
        (currency, presentation) for currency in currencies for presentation in presentations
    }
    huf = next(row for row in fixture if row["currency"] == "HUF")
    chf = next(row for row in fixture if row["currency"] == "CHF")
    assert huf["decimals"] == 0 and "," not in huf["expected"]
    assert "’" in chf["expected"]


def test_compiled_packs_have_exact_plural_slots_and_review_headers() -> None:
    rows = registry()
    pot = polib.pofile(str(THEME / "languages" / "theme2exsel.pot"))
    source_keys = {(entry.msgctxt, entry.msgid) for entry in pot}
    for locale, row in rows.items():
        if locale in ("en_GB", "en_US") or row["launch_state"] == "planned":
            continue
        po = polib.pofile(str(THEME / "languages" / f"{locale}.po"))
        mo = polib.mofile(str(THEME / "languages" / f"{locale}.mo"))
        state = po.metadata.get("X-Review-State", "")
        assert state
        assert state.startswith("in_review") if locale == "nl_NL" else state.startswith("machine_draft")
        assert po.metadata["Language"] == locale
        assert po.metadata["Plural-Forms"] == row["plural_forms"]
        if locale == "en_IE":
            assert po.metadata["X-Source-Variant"] == "en_GB"
        assert len(po.translated_entries()) == len(po) == len(pot)
        assert {(entry.msgctxt, entry.msgid) for entry in po} == source_keys
        approved_identical = set()
        if po.metadata.get("X-Owner-Approval"):
            review_path = ROOT / "research" / "localisation" / "theme-strings" / f"{locale}.review.csv"
            with review_path.open(encoding="utf-8-sig", newline="") as handle:
                approved_identical = {
                    (row["msgctxt"], row["msgid"])
                    for row in csv.DictReader(handle) if "english_leftover" in row["gate_failures"]
                }
        assert len(po.translated_entries()) == sum(entry.translated() for entry in po)
        for entry in po:
            if entry.msgid_plural:
                assert sorted(entry.msgstr_plural) == list(range(row["nplurals"]))
            sources = [entry.msgid] if not entry.msgid_plural else [
                entry.msgid if index == 0 else entry.msgid_plural
                for index in range(row["nplurals"])
            ]
            targets = [entry.msgstr] if not entry.msgid_plural else [
                entry.msgstr_plural[index] for index in range(row["nplurals"])
            ]
            for source, target in zip(sources, targets):
                nontrivial = len("".join(char for char in source if char.isalnum())) > 3
                if (po.metadata.get("X-Source-Variant") != "en_GB" and nontrivial and target.strip()
                        and source.strip().casefold() == target.strip().casefold()):
                    assert po.metadata.get("X-Owner-Approval")
                    assert (entry.msgctxt or "", entry.msgid) in approved_identical
        po_values = {
            (entry.msgctxt or "", entry.msgid): (
                tuple(entry.msgstr_plural[index] for index in sorted(entry.msgstr_plural))
                if entry.msgid_plural else (entry.msgstr,)
            )
            for entry in po if entry.translated()
        }
        mo_values = {
            (entry.msgctxt or "", entry.msgid): (
                tuple(entry.msgstr_plural[index] for index in sorted(entry.msgstr_plural))
                if entry.msgid_plural else (entry.msgstr,)
            )
            for entry in mo if entry.msgstr or any(entry.msgstr_plural.values())
        }
        assert mo_values == po_values
