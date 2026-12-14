"""Read-only independent checks for the NL-LOC-M1 theme-string QA card."""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

import polib


PRINTF_RE = re.compile(r"%(?:(\d+)\$)?[-+ 0#']*\d*(?:\.\d+)?[bcdeEfFgGosuxX]")
BRACE_RE = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")
TAG_RE = re.compile(r"</?([A-Za-z][A-Za-z0-9]*)\b[^>]*>")
CTA_RE = re.compile(
    r"\b(add|ask|buy|continue|download|enquire|go|open|order|refine|request|save|see|shop|skip|submit|view)\b",
    re.I,
)


def placeholders(text: str) -> list[str]:
    cleaned = text.replace("%%", "")
    found = [(m.start(), m.group(0)) for m in PRINTF_RE.finditer(cleaned)]
    found.extend((m.start(), m.group(0)) for m in BRACE_RE.finditer(cleaned))
    return [token for _, token in sorted(found)]


def tags(text: str) -> list[str]:
    return [m.group(0).split()[0].rstrip(">").lower() + ">" for m in TAG_RE.finditer(text)]


def forms(entry: polib.POEntry) -> list[tuple[str, str]]:
    if entry.msgid_plural:
        return [
            (entry.msgid, entry.msgstr_plural.get(0, "")),
            (entry.msgid_plural, entry.msgstr_plural.get(1, "")),
        ]
    return [(entry.msgid, entry.msgstr)]


def entry_key(entry: polib.POEntry) -> str:
    return f"{entry.msgctxt}\x04{entry.msgid}" if entry.msgctxt else entry.msgid


def php_str(value: str) -> str:
    out: list[str] = []
    buf: list[str] = []
    specials = {"\0": '"\\0"', "\x04": '"\\x04"', "\n": '"\\n"', "\r": '"\\r"', "\t": '"\\t"'}
    for char in value:
        if char in specials:
            out.append("'" + "".join(buf).replace("\\", "\\\\").replace("'", "\\'") + "'")
            out.append(specials[char])
            buf = []
        else:
            buf.append(char)
    out.append("'" + "".join(buf).replace("\\", "\\\\").replace("'", "\\'") + "'")
    return " . ".join(part for part in out if part != "''") or "''"


def translated_value(entry: polib.POEntry) -> str:
    if entry.msgid_plural:
        return "\0".join(entry.msgstr_plural[index] for index in sorted(entry.msgstr_plural))
    return entry.msgstr


def choose_sample(po: polib.POFile, check: dict) -> list[dict]:
    flagged = {item["key"]: item for item in check["flagged"]}
    rows = []
    for index, entry in enumerate(po, 1):
        key = entry_key(entry)
        flags = flagged.get(key, {}).get("flags", [])
        categories = set()
        source = entry.msgid + " " + (entry.msgid_plural or "")
        if entry.msgid_plural:
            categories.add("plural")
        if placeholders(source):
            categories.add("placeholder")
        if CTA_RE.search(entry.msgid):
            categories.add("cta")
        if "presentation-bound-vat" in flags or "vat-mention" in flags:
            categories.add("vat")
        if "legal-terms" in flags:
            categories.add("legal")
        if "fragment-concatenation" in flags:
            categories.add("fragment")
        rows.append(
            {
                "index": index,
                "key": key,
                "msgid": entry.msgid,
                "msgstr": translated_value(entry).replace("\0", " || "),
                "flags": flags,
                "categories": sorted(categories),
            }
        )

    quotas = [("plural", 5), ("vat", 15), ("legal", 10), ("cta", 12), ("placeholder", 13), ("fragment", 5)]
    selected: list[dict] = []
    selected_keys: set[str] = set()
    for category, quota in quotas:
        candidates = [row for row in rows if category in row["categories"] and row["key"] not in selected_keys]
        if len(candidates) < quota:
            candidates.extend(row for row in rows if row["key"] not in selected_keys and row not in candidates)
        for row in candidates[:quota]:
            item = dict(row)
            item["sample_stratum"] = category
            selected.append(item)
            selected_keys.add(row["key"])
    if len(selected) != 60 or len(selected_keys) != 60:
        raise AssertionError(f"sample is not 60 unique rows: {len(selected)} / {len(selected_keys)}")
    return selected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--print-sample", action="store_true")
    args = parser.parse_args()
    repo = args.repo.resolve()
    out = repo / "research" / "localisation" / "theme-strings"
    po = polib.pofile(str(out / "nl_NL.draft.po"))
    mo = polib.mofile(str(out / "nl_NL.mo"))
    check = json.loads((out / "nl_NL.check.json").read_text(encoding="utf-8"))

    with zipfile.ZipFile(repo / "dist" / "theme2exsel-1.0.4.zip") as archive:
        pot = polib.pofile(archive.read("theme2exsel/languages/theme2exsel.pot").decode("utf-8"))
    pot_by_key = {entry_key(entry): entry for entry in pot}
    parity_problems: list[str] = []
    for entry in po:
        source = pot_by_key.get(entry_key(entry))
        if source is None:
            parity_problems.append(f"missing-source:{entry_key(entry)}")
            continue
        if bool(source.msgid_plural) != bool(entry.msgid_plural):
            parity_problems.append(f"plural-shape:{entry_key(entry)}")
            continue
        for source_form, target_form in forms(entry):
            if placeholders(source_form) != placeholders(target_form):
                parity_problems.append(f"placeholders:{entry_key(entry)}")
            if tags(source_form) != tags(target_form):
                parity_problems.append(f"html:{entry_key(entry)}")
            if not target_form.strip():
                parity_problems.append(f"untranslated:{entry_key(entry)}")

    po_table = {entry_key(entry): translated_value(entry) for entry in po.translated_entries()}
    mo_table = {entry_key(entry): translated_value(entry) for entry in mo}
    mo_problems = [key for key in sorted(set(po_table) | set(mo_table)) if po_table.get(key) != mo_table.get(key)]

    php_text = (out / "nl_NL.l10n.php").read_text(encoding="utf-8")
    php_problems = []
    for key, value in po_table.items():
        expected = f"\t\t{php_str(key)} => {php_str(value)},"
        if expected not in php_text:
            php_problems.append(key)
    message_lines = sum(1 for line in php_text.splitlines() if line.startswith("\t\t") and " => " in line)
    php_shape = php_text.startswith("<?php\nreturn array(\n") and "\t'messages' => array(\n" in php_text and php_text.endswith("\t),\n);\n")

    sample = choose_sample(po, check)
    print(
        "INDEPENDENT-I18N "
        f"pot={len(pot)} po={len(po)} mo={len(mo)} php_messages={message_lines} "
        f"parity_problems={len(parity_problems)} mo_problems={len(mo_problems)} "
        f"php_problems={len(php_problems)} php_shape={'ok' if php_shape else 'bad'} sample={len(sample)}"
    )
    if args.print_sample:
        print(json.dumps(sample, ensure_ascii=False, indent=2))
    return 0 if not parity_problems and not mo_problems and not php_problems and php_shape else 1


if __name__ == "__main__":
    sys.exit(main())
