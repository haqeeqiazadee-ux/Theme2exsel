"""Stage 5: export the checked draft for the native reviewer.

Writes <locale>.review.csv (UTF-8 with BOM, opens cleanly in Excel / LibreOffice / Weblate import) and
<locale>.review-brief.md (what to check, the register decision, the termbase, the anti-MT checklist).
Columns: msgid, draft, context, source ref, note, reviewer_decision, reviewer_text, then key, origin,
flags, check_warnings. Plural rows show both forms joined with " || ".

Usage: python export_review.py --locale nl_NL [--po FILE] [--check FILE]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from pathlib import Path

import polib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OUT, entry_key, load_check_config, locale_files, read_tsv, receipt, rel, sha256_file  # noqa: E402

COLUMNS = ["msgid", "draft", "context", "source ref", "note", "reviewer_decision", "reviewer_text",
           "key", "origin", "flags", "check_warnings"]
FLAG_HELP = {
    "presentation-bound-vat": "The source bakes in one VAT presentation (incl. or excl.). Prices are per destination, so the theme owner must make the string destination-aware. Check that the Dutch is faithful, and do not rewrite the meaning.",
    "vat-mention": "Mentions VAT. Check it reads correctly for both 'excl. btw' and all-inclusive shoppers.",
    "market-bound-uk": "Names the UK, GB VAT formats or UK law. Translated faithfully, but NL needs a content or code change.",
    "legal-terms": "Restates a trade-terms clause. Counsel must confirm it against the Dutch algemene voorwaarden; the reviewer checks only the language.",
    "fragment-concatenation": "PHP joins this fragment with others. Review the rendered page, not the cell.",
    "source-i18n-defect": "The source string has an i18n defect (a count without _n(), or hard-coded English logic). Report it to the theme owner.",
    "woo-label-verify": "Quotes WooCommerce admin labels. They must match the installed nl_NL WooCommerce pack word for word.",
}


def row_for(e: polib.POEntry, flagged: dict, warns: dict) -> dict:
    key = entry_key(e.msgid, e.msgctxt)
    info = flagged.get(key, {})
    tc = (e.tcomment or "").splitlines()
    return {
        "msgid": e.msgid + (" || " + e.msgid_plural if e.msgid_plural else ""),
        "draft": " || ".join(e.msgstr_plural[i] for i in sorted(e.msgstr_plural)) if e.msgid_plural else e.msgstr,
        "context": "; ".join(x for x in [f"msgctxt={e.msgctxt}" if e.msgctxt else "",
                                          f"dev: {e.comment}" if e.comment else ""] if x),
        "source ref": " ".join(f"{f}:{ln}" for f, ln in e.occurrences),
        "note": info.get("note", ""),
        "reviewer_decision": "",
        "reviewer_text": "",
        "key": key,
        "origin": tc[0] if tc else "",
        "flags": ",".join(info.get("flags", [])),
        "check_warnings": "; ".join(warns.get(key, [])),
    }


def write_brief(path: Path, locale: str, cfg: dict, files: dict, check: dict, counts: dict) -> None:
    s = check["summary"]
    glossary = [r for r in read_tsv(files["termbase"]) if r["source"].startswith("theme-glossary")]
    flag_lines = "\n".join(f"| `{k}` | {v} | {FLAG_HELP.get(k, '')} |" for k, v in sorted(s["flags_by_type"].items()))
    gl = "\n".join(f"| {r['en']} | {r['nl']} | {r['article']} | {r['note']} |" for r in glossary)
    text = f"""# Native review brief: theme2exsel theme strings, {locale}

Files: `{locale}.review.csv` ({counts['rows']} rows, one per .po entry) and `{locale}.draft.po`.
Draft origin: {counts['tm']} from the translation memory (packet C seed strings), {counts['termbase']} drafted with termbase terms, {counts['draft']} drafted freely. Automated gate: **{s['verdict']}** ({s['failures']} failures, {s['warnings']} warnings, {s['length_waived']} length waiver). The gate proves form (placeholders, tags, plurals, length, lexicon, compounds, Title Case). It does not prove that the Dutch is natural. That judgement is yours.

## Decisions already made (do not re-open without the founder)
- **Register: je / jouw everywhere.** Professional-informal. Never u or uw, never mixed. CTAs start with a verb. No exclamation marks. Customer-voice strings (email bodies, FAQ questions) use "ik" and address the shop as "jullie".
- **B2B only.** "trade" becomes zakelijk (zakelijke klanten, zakelijke prijzen, zakelijke voorwaarden, zakelijk account).
- **Prices per destination.** A string that is not about VAT never mentions btw. A string that mentions VAT must work for both an "excl. btw" and an all-inclusive shopper. Strings flagged `presentation-bound-vat` bake in one presentation: note it, and do not rewrite the meaning.
- Style guide: `scripts/localisation/locales/{locale}/{files['style'].name}` (style version {cfg.get('style_version')}).

## How to fill the CSV
- `reviewer_decision`: **accept** / **edit** (put the full corrected Dutch in `reviewer_text`) / **query** (put your question in `reviewer_text`).
- Keep every placeholder (`%s`, `%d`, `%1$s`), every quote mark and every line break exactly. Plural rows (`||`) need both forms.
- Rows flagged `fragment-concatenation` are pieces of one sentence. Review them on the staging page (product page "In het kort", search results line, home answer card, header).
- Length: labels must stay within about 1.4 times the English (1.6 for sentences). Suggest a shorter form if a label feels cramped on staging.

## What to check first (flag counts)
| Flag | Strings | Meaning |
|---|---|---|
{flag_lines}

## Theme glossary (proposed, lock or change)
Hardware terms P001-P140 come from packet C section 2 (`{files['termbase'].name}`). The TM seeds are in `{files['tm'].name}`.

| EN | NL | de/het | Note |
|---|---|---|---|
{gl}

## Anti-machine-translation checklist
Score every row against the 35 tells in packet C section 5 (`research/localisation/packets/C-dutch-native-playbook.md`). A tell on #1 (split compounds), #4 (mixed register), #8 (English number punctuation), #11 (de/het) or #22 (untranslated leftovers) means the row must change. Also watch for "je kunt" chains (#5), literal "please" (#6), "zullen" future (#35), false friends "eventueel" and "actueel" (#16, #17), and nl-BE vocabulary (#26).

## Not yours to judge
Legal wording in rows flagged `legal-terms` goes to Dutch counsel. The UK-bound rows (`market-bound-uk`) and VAT-presentation rows need theme or content changes. Translate them faithfully and leave the rest to the theme owner.
"""
    path.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--locale", default="nl_NL")
    ap.add_argument("--po", type=Path, default=None)
    ap.add_argument("--check", type=Path, default=None)
    args = ap.parse_args(argv)
    files = locale_files(args.locale)
    cfg = load_check_config(files["style"])
    po = polib.pofile(str(args.po or OUT / f"{args.locale}.draft.po"))
    check = json.loads((args.check or OUT / f"{args.locale}.check.json").read_text(encoding="utf-8"))
    flagged = {f["key"]: f for f in check["flagged"]}
    warns: dict[str, list[str]] = collections.defaultdict(list)
    for w in check["warnings"]:
        warns[w["key"]].append(f"{w['check']}: {w['detail']}")
    rows = [row_for(e, flagged, warns) for e in po]
    csv_path = OUT / f"{args.locale}.review.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)
    origins = collections.Counter(r["origin"].split()[0] if r["origin"] else "" for r in rows)
    counts = {"rows": len(rows), "tm": origins.get("tm", 0), "termbase": origins.get("termbase", 0),
              "draft": origins.get("draft", 0)}
    brief = OUT / f"{args.locale}.review-brief.md"
    write_brief(brief, args.locale, cfg, files, check, counts)
    receipt("review", rows=len(rows), flagged=sum(1 for r in rows if r["flags"] or r["note"]),
            csv_sha=sha256_file(csv_path)[:12], out=rel(csv_path), brief=rel(brief))
    return 0


if __name__ == "__main__":
    sys.exit(main())
