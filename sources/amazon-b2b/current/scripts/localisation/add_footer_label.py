"""Add the footer legal heading to every installed theme locale pack."""
from __future__ import annotations

import json
from pathlib import Path

import polib

from compile_po import messages, render_l10n_php, verify_mo
from locale_pipeline import entry_id

ROOT = Path(__file__).resolve().parents[2]
LANGUAGES = ROOT / "roadmap/phase2/amazon_own/theme2exsel/languages"
LOCALES = Path(__file__).resolve().parent / "locales"
LABEL = "Legal information"
TRANSLATIONS = {
    "bg_BG": "Правна информация",
    "cs_CZ": "Právní informace",
    "da_DK": "Juridiske oplysninger",
    "de_AT": "Rechtliche Informationen",
    "de_CH": "Rechtliche Informationen",
    "de_DE": "Rechtliche Informationen",
    "el": "Νομικές πληροφορίες",
    "en_IE": "Legal information",
    "es_ES": "Información legal",
    "et": "Õigusteave",
    "fi": "Oikeudelliset tiedot",
    "fr_BE": "Informations juridiques",
    "fr_FR": "Informations juridiques",
    "ga": "Faisnéis dlí",
    "hr": "Pravne informacije",
    "hu_HU": "Jogi információk",
    "it_IT": "Informazioni legali",
    "lt_LT": "Teisinė informacija",
    "lv": "Juridiskā informācija",
    "mt_MT": "Informazzjoni legali",
    "nb_NO": "Juridisk informasjon",
    "nl_BE": "Juridische informatie",
    "nl_NL": "Juridische informatie",
    "pl_PL": "Informacje prawne",
    "pt_PT": "Informações legais",
    "ro_RO": "Informații juridice",
    "sk_SK": "Právne informácie",
    "sl_SI": "Pravne informacije",
    "sv_SE": "Juridisk information",
}


def main() -> None:
    installed = {path.stem for path in LANGUAGES.glob("*.po")}
    if installed != set(TRANSLATIONS):
        raise ValueError(f"Locale mismatch: {installed ^ set(TRANSLATIONS)}")
    pot = polib.pofile(str(LANGUAGES / "theme2exsel.pot"))
    source = pot.find(LABEL)
    if source is None:
        raise ValueError(f"{LABEL!r} missing from current POT")
    identity = entry_id(source)
    for locale, translated in TRANSLATIONS.items():
        path = LANGUAGES / f"{locale}.po"
        content = path.read_text(encoding="utf-8")
        po = polib.pofile(content)
        entry = po.find(LABEL)
        if entry is None:
            rendered = polib.POEntry(
                msgid=LABEL,
                msgstr=translated,
                comment="theme2exsel footer legal documents heading",
                occurrences=[("inc/template-tags.php", "830")],
            ).__unicode__()
            content = content.rstrip("\n") + "\n\n" + rendered.rstrip("\n") + "\n"
            po = polib.pofile(content)
            path.write_text(content, encoding="utf-8", newline="\n")
        elif entry.msgstr != translated:
            raise ValueError(f"Conflicting translation for {locale}: {entry.msgstr!r}")
        cache_path = LOCALES / locale / "translations.json"
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
        prior = cache.get(identity)
        if prior and prior.get("forms") != [translated]:
            raise ValueError(f"Conflicting translation cache for {locale}")
        cache[identity] = prior or {"forms": [translated], "origin": "curated_footer_label"}
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        mo_path = LANGUAGES / f"{locale}.mo"
        po.save_as_mofile(str(mo_path))
        problems = verify_mo(po, mo_path)
        if problems:
            raise ValueError(f"{locale}: {problems[:3]}")
        (LANGUAGES / f"{locale}.l10n.php").write_text(
            render_l10n_php(po, messages(po)), encoding="utf-8", newline="\n"
        )
    print(f"Footer heading translated and compiled for {len(TRANSLATIONS)}/{len(installed)} locale packs")


if __name__ == "__main__":
    main()
