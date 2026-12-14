"""Keep the checkout label and committed locale caches aligned with the theme POT."""
from __future__ import annotations

import json
from pathlib import Path

import polib

from compile_po import messages, render_l10n_php, verify_mo
from locale_pipeline import entry_id

LANGUAGES = Path(__file__).resolve().parents[2] / "roadmap/phase2/amazon_own/theme2exsel/languages"
LOCALES = Path(__file__).resolve().parent / "locales"
STALE = {
    "Enquiry email (empty = the site admin email; no valid address = no enquiry links)",
    "Fairfields / Exsel",
}
PAYMENT = {
    "bg_BG": "Плащане",
    "cs_CZ": "Platba",
    "da_DK": "Betaling",
    "de_AT": "Zahlung",
    "de_CH": "Zahlung",
    "de_DE": "Zahlung",
    "el": "Πληρωμή",
    "en_IE": "Payment",
    "es_ES": "Pago",
    "et": "Makse",
    "fi": "Maksu",
    "fr_BE": "Paiement",
    "fr_FR": "Paiement",
    "ga": "Íocaíocht",
    "hr": "Plaćanje",
    "hu_HU": "Fizetés",
    "it_IT": "Pagamento",
    "lt_LT": "Mokėjimas",
    "lv": "Maksājums",
    "mt_MT": "Ħlas",
    "nb_NO": "Betaling",
    "nl_BE": "Betaling",
    "nl_NL": "Betaling",
    "pl_PL": "Płatność",
    "pt_PT": "Pagamento",
    "ro_RO": "Plată",
    "sk_SK": "Platba",
    "sl_SI": "Plačilo",
    "sv_SE": "Betalning",
}


def main() -> None:
    existing = {path.stem for path in LANGUAGES.glob("*.po")}
    if existing != set(PAYMENT):
        raise ValueError(f"Locale pack mismatch: missing={set(PAYMENT)-existing}, extra={existing-set(PAYMENT)}")
    pot = polib.pofile(str(LANGUAGES / "theme2exsel.pot"))
    source_keys = {(entry.msgctxt, entry.msgid) for entry in pot}
    payment_source = pot.find("Payment")
    if payment_source is None:
        raise ValueError("Payment is absent from the theme POT")
    payment_id = entry_id(payment_source)
    stale_ids = {entry_id(polib.POEntry(msgid=label)) for label in STALE}
    for locale, translation in PAYMENT.items():
        po_path = LANGUAGES / f"{locale}.po"
        # Keep the approved catalogue's exact formatting and ordering. polib.save()
        # rewrites thousands of unrelated lines in the existing packs.
        content = po_path.read_text(encoding="utf-8")
        blocks = content.split("\n\n")
        retained = [block for block in blocks if not any(f'msgid "{label}"' in block for label in STALE)]
        content = "\n\n".join(retained).rstrip("\n") + "\n"
        po = polib.pofile(content)
        entry = po.find("Payment")
        if entry is None:
            rendered = polib.POEntry(msgid="Payment", msgstr=translation, comment="theme2exsel checkout label", occurrences=[("inc/payment-presentation.php", "14")]).__unicode__()
            content += "\n" + rendered.rstrip("\n") + "\n"
            po = polib.pofile(content)
        elif entry.msgstr != translation:
            raise ValueError(f"Conflicting Payment translation for {locale}: {entry.msgstr!r}")
        if {(item.msgctxt, item.msgid) for item in po} != source_keys:
            raise ValueError(f"{locale}: locale PO differs from the current theme POT")
        if content != po_path.read_text(encoding="utf-8"):
            po_path.write_text(content, encoding="utf-8", newline="\n")

        cache_path = LOCALES / locale / "translations.json"
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
        for identity in stale_ids:
            cache.pop(identity, None)
        existing_payment = cache.get(payment_id)
        expected_payment = {"forms": [translation], "origin": "curated_payment_label"}
        if existing_payment is not None and existing_payment["forms"] != expected_payment["forms"]:
            raise ValueError(f"{locale}: conflicting cached Payment translation")
        cache[payment_id] = existing_payment or expected_payment
        serialized = json.dumps(cache, ensure_ascii=False, indent=2) + "\n"
        if serialized != cache_path.read_text(encoding="utf-8"):
            cache_path.write_text(serialized, encoding="utf-8", newline="\n")
        mo_path = LANGUAGES / f"{locale}.mo"
        po.save_as_mofile(str(mo_path))
        problems = verify_mo(po, mo_path)
        if problems:
            raise ValueError(f"{locale}: {problems[:3]}")
        (LANGUAGES / f"{locale}.l10n.php").write_text(
            render_l10n_php(po, messages(po)), encoding="utf-8", newline="\n"
        )
    print(f"Payment label and source catalog aligned: {len(PAYMENT)}/{len(existing)} locale packs")


if __name__ == "__main__":
    main()
