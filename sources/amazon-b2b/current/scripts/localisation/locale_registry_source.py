"""Canonical locale table and CLDR helpers for theme2exsel.

The hand-written data in ``LOCALE_SPECS`` is deliberately limited to business policy:
locale identity, destination, currency, register, launch state and gettext plural rules.
Number, currency, date and time formats are derived from Babel's CLDR data by
``build_locale_registry.py``.  Neither the PHP theme nor another JSON file is a source.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LocaleSpec:
    wp_locale: str
    cldr_locale: str
    hreflang: str
    slug: str
    destination: str
    currency: str
    register_tone: str
    pronoun: str
    plural_forms: str
    nplurals: int = 2
    launch_state: str = "machine_draft"
    note: str = ""
    currency_decimals: int | None = None


P2 = "nplurals=2; plural=(n != 1);"
FR2 = "nplurals=2; plural=(n > 1);"
PL3 = "nplurals=3; plural=(n == 1 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2);"
CS3 = "nplurals=3; plural=(n == 1 ? 0 : n >= 2 && n <= 4 ? 1 : 2);"
RO3 = "nplurals=3; plural=(n == 1 ? 0 : n == 0 || (n % 100 > 0 && n % 100 < 20) ? 1 : 2);"
HR3 = "nplurals=3; plural=(n % 10 == 1 && n % 100 != 11 ? 0 : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2);"
SL4 = "nplurals=4; plural=(n % 100 == 1 ? 1 : n % 100 == 2 ? 2 : n % 100 == 3 || n % 100 == 4 ? 3 : 0);"
LT3 = "nplurals=3; plural=(n % 10 == 1 && n % 100 != 11 ? 0 : n % 10 >= 2 && (n % 100 < 10 || n % 100 >= 20) ? 1 : 2);"
LV3 = "nplurals=3; plural=(n % 10 == 1 && n % 100 != 11 ? 0 : n != 0 ? 1 : 2);"
GA5 = "nplurals=5; plural=(n == 1 ? 0 : n == 2 ? 1 : n < 7 ? 2 : n < 11 ? 3 : 4);"
MT4 = "nplurals=4; plural=(n == 1 ? 0 : n == 0 || (n % 100 > 1 && n % 100 < 11) ? 1 : n % 100 > 10 && n % 100 < 20 ? 2 : 3);"


# Ordered output is part of the registry contract: defaults, language variants, then the
# remaining EU languages, followed by planned/no-pack and optional non-EU market rows.
LOCALE_SPECS = (
    LocaleSpec("en_GB", "en_GB", "en-GB", "en", "GB", "GBP", "informal-professional", "you", P2, launch_state="reviewed_native"),
    LocaleSpec("en_US", "en_US", "en-US", "us", "US", "USD", "informal-professional", "you", P2, launch_state="in_review",
               note="US theme and generic pages only; prices and checkout remain on enquiry."),
    LocaleSpec("en_IE", "en_IE", "en-IE", "en-ie", "IE", "EUR", "informal-professional", "you", P2),
    LocaleSpec("nl_NL", "nl_NL", "nl-NL", "nl", "NL", "EUR", "informal", "je", P2, launch_state="in_review"),
    LocaleSpec("nl_BE", "nl_BE", "nl-BE", "nl-be", "BE", "EUR", "informal", "je", P2),
    LocaleSpec("fr_FR", "fr_FR", "fr-FR", "fr", "FR", "EUR", "formal", "vous", FR2),
    LocaleSpec("fr_BE", "fr_BE", "fr-BE", "fr-be", "BE", "EUR", "formal", "vous", FR2),
    LocaleSpec("de_DE", "de_DE", "de-DE", "de", "DE", "EUR", "formal", "Sie", P2),
    LocaleSpec("de_AT", "de_AT", "de-AT", "de-at", "AT", "EUR", "formal", "Sie", P2),
    LocaleSpec("it_IT", "it_IT", "it", "it", "IT", "EUR", "formal", "Lei", P2),
    LocaleSpec("es_ES", "es_ES", "es", "es", "ES", "EUR", "formal", "usted", P2),
    LocaleSpec("pt_PT", "pt_PT", "pt", "pt", "PT", "EUR", "formal", "você", P2),
    LocaleSpec("pl_PL", "pl_PL", "pl", "pl", "PL", "PLN", "formal", "Państwo", PL3, 3),
    LocaleSpec("cs_CZ", "cs_CZ", "cs", "cs", "CZ", "CZK", "formal", "vy", CS3, 3),
    LocaleSpec("sk_SK", "sk_SK", "sk", "sk", "SK", "EUR", "formal", "vy", CS3, 3),
    LocaleSpec("hu_HU", "hu_HU", "hu", "hu", "HU", "HUF", "formal", "Ön", P2, currency_decimals=0),
    LocaleSpec("ro_RO", "ro_RO", "ro", "ro", "RO", "RON", "formal", "dumneavoastră", RO3, 3),
    LocaleSpec("bg_BG", "bg_BG", "bg", "bg", "BG", "EUR", "formal", "Вие", P2, note="Bulgaria adopted EUR on 2026-01-01; effective-date decision recorded by this build."),
    LocaleSpec("el", "el_GR", "el", "el", "GR", "EUR", "formal", "εσείς", P2),
    LocaleSpec("hr", "hr_HR", "hr", "hr", "HR", "EUR", "formal", "Vi", HR3, 3),
    LocaleSpec("sl_SI", "sl_SI", "sl", "sl", "SI", "EUR", "formal", "vi", SL4, 4),
    LocaleSpec("lt_LT", "lt_LT", "lt", "lt", "LT", "EUR", "formal", "Jūs", LT3, 3),
    LocaleSpec("lv", "lv_LV", "lv", "lv", "LV", "EUR", "formal", "Jūs", LV3, 3),
    LocaleSpec("et", "et_EE", "et", "et", "EE", "EUR", "formal", "teie", P2),
    LocaleSpec("fi", "fi_FI", "fi", "fi", "FI", "EUR", "neutral-professional", "te", P2),
    LocaleSpec("sv_SE", "sv_SE", "sv", "sv", "SE", "SEK", "neutral-professional", "ni", P2),
    LocaleSpec("da_DK", "da_DK", "da", "da", "DK", "DKK", "neutral-professional", "I", P2),
    LocaleSpec("mt_MT", "mt_MT", "mt", "mt", "MT", "EUR", "formal", "int", MT4, 4,
               note="Theme pack is a machine draft; native review and WooCommerce language-pack verification are required before launch."),
    LocaleSpec("ga", "ga_IE", "ga", "ga", "IE", "EUR", "formal", "sibh", GA5, 5,
               note="Theme pack is a machine draft; native review and WooCommerce language-pack verification are required before launch."),
    LocaleSpec("de_CH", "de_CH", "de-CH", "de-ch", "CH", "CHF", "formal", "Sie", P2, note="Optional non-EU market row from the region contract."),
    LocaleSpec("nb_NO", "nb_NO", "nb", "nb-no", "NO", "NOK", "neutral-professional", "dere", P2, note="Optional non-EU market row from the region contract."),
)


LEGAL_PAGE_KEYS = ("terms", "privacy", "returns")
LEGAL_REVIEW_KEYS = (
    "terms", "privacy", "cookies", "returns", "delivery", "payments",
    "international", "product_info", "complaints",
)


def legal_page_placeholders(spec: LocaleSpec) -> dict[str, str]:
    """Stable placeholders; counsel replaces these before a locale can launch."""
    prefix = spec.slug
    return {key: f"{prefix}-{key}" for key in LEGAL_PAGE_KEYS}


def legal_review_page_paths(spec: LocaleSpec) -> dict[str, str]:
    """Actual review-draft paths; these are not approved legal notices."""
    return {key: f"exsel-review-{key.replace('_', '-')}" for key in LEGAL_REVIEW_KEYS}


def price_presentation(destination: str) -> str:
    return {"GB": "net_plus_vat", "NL": "net_plus_vat", "US": "us_tax_breakdown"}.get(destination, "all_inclusive")
