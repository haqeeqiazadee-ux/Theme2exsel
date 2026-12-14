"""Stage 4: deterministic gates on a draft .po. Exit 1 on any failure.

Checks (failures): coverage vs .pot, untranslated, plural completeness, placeholder/printf parity,
HTML tag parity, newline parity, pofilter printf/xmltags/numbers (translate-toolkit, when installed),
length budget, register / locale lexicon, English leftovers, exclamation marks, Title Case runs,
split compounds (from the termbase), missing hyphen after an abbreviation.
Warnings: identical to source, termbase term not used, length waived by the drafter.
Flags (for the reviewer, not failures): source-side patterns from the style guide (VAT presentation,
market-bound, legal terms, fragments) plus the drafter's own flags and notes.

Usage: python check_po.py --locale nl_NL [--po FILE] [--out FILE]
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import polib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    OUT, entry_key, html_tags, load_check_config, load_pot_json, locale_files, placeholders, read_tsv, receipt, rel,
    sha256_file, strip_placeholders,
)
from draft_translations import load_termbase, termbase_hits  # noqa: E402

POFILTER_TESTS = ("printf", "xmltags", "numbers")
EDGE_PUNCT = "()[],:;.?“”\"'‘’«»·–—/"


def forms(entry: polib.POEntry) -> list[tuple[str, str]]:
    """(source, target) pairs: singular, or each plural form against its source form."""
    if entry.msgid_plural:
        keys = sorted(entry.msgstr_plural)
        return [(entry.msgid if k == 0 else entry.msgid_plural, entry.msgstr_plural[k]) for k in keys]
    return [(entry.msgid, entry.msgstr)]


def comment_field(entry: polib.POEntry, prefix: str) -> str:
    for line in (entry.tcomment or "").splitlines():
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    return ""


def placeholder_problem(src: str, tgt: str) -> str:
    a, b = placeholders(src), placeholders(tgt)
    if collections.Counter(a) != collections.Counter(b):
        return f"source {a} vs target {b}"
    unordered = [p for p in a if "$" not in p]
    if len(unordered) >= 2 and [p for p in b if "$" not in p] != unordered:
        return f"non-positional placeholders reordered {a} -> {b}"
    return ""


def length_budget(src: str, lcfg: dict) -> float:
    ratio = lcfg["short_ratio"] if len(src) <= lcfg["short_max_chars"] else lcfg["long_ratio"]
    return max(ratio * len(src), len(src) + lcfg["min_slack_chars"])


def title_case_run(text: str, dnt: set[str]) -> list[str]:
    run: list[str] = []
    worst: list[str] = []
    for token in strip_placeholders(text).split():
        core = token.strip(EDGE_PUNCT)
        if re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]+", core) and core not in dnt:
            run.append(core)
            if len(run) > len(worst):
                worst = list(run)
            if token[-1:] in ".:;?,":
                run = []
        else:
            run = []
    return worst


def compound_patterns(termbase: list[dict], cfg: dict) -> list[tuple[str, re.Pattern]]:
    pats = []
    min_part, min_len = cfg["compound_min_part"], cfg["compound_min_len"]
    for row in termbase:
        for head in row["nl_heads"]:
            head = head.lower()
            if " " in head:
                continue
            if "-" in head:
                parts = head.split("-")
                if all(parts):
                    pats.append((head, re.compile(r"(?<![\w-])" + r"\s+".join(map(re.escape, parts)) + r"(?![\w-])", re.I)))
                continue
            if len(head) < min_len or not head.isalpha():
                continue
            for i in range(min_part, len(head) - min_part + 1):
                pats.append((head, re.compile(rf"(?<![\w-]){re.escape(head[:i])}\s+{re.escape(head[i:])}(?![\w-])", re.I)))
    return pats


def run_pofilter(po_path: Path) -> dict:
    if importlib.util.find_spec("translate") is None:
        return {"available": False, "issues": {}}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "pofilter.po"
        cmd = [sys.executable, "-m", "translate.filters.pofilter", "--progress=none"]
        for t in POFILTER_TESTS:
            cmd += ["-t", t]
        proc = subprocess.run(cmd + [str(po_path), str(out)], capture_output=True, text=True)
        issues: dict[str, list[str]] = {}
        if out.is_file():
            for e in polib.pofile(str(out)):
                found = re.findall(r"\(pofilter\) (\w+): (.*)", e.tcomment or "")
                if found:
                    issues[entry_key(e.msgid, e.msgctxt)] = [f"{n}: {m}" for n, m in found]
        return {"available": True, "returncode": proc.returncode, "tests": list(POFILTER_TESTS), "issues": issues}


def check(po_path: Path, pot: dict, cfg: dict, termbase: list[dict]) -> dict:
    po = polib.pofile(str(po_path))
    dnt = set(cfg["dnt_tokens"])
    failures: list[dict] = []
    warnings: list[dict] = []
    flagged: list[dict] = []

    def fail(key: str, name: str, detail: str) -> None:
        failures.append({"key": key, "check": name, "detail": detail})

    def warn(key: str, name: str, detail: str) -> None:
        warnings.append({"key": key, "check": name, "detail": detail})

    header_ok = {
        "Language": po.metadata.get("Language") == cfg["locale"],
        "Plural-Forms": po.metadata.get("Plural-Forms") == cfg["plural_forms"],
        "X-Register": po.metadata.get("X-Register") == cfg["register"],
    }
    for name, ok in header_ok.items():
        if not ok:
            fail("", "header", f"{name}={po.metadata.get(name)!r}")

    pot_keys = {s["key"] for s in pot["segments"]}
    po_keys = {entry_key(e.msgid, e.msgctxt) for e in po}
    for k in sorted(pot_keys - po_keys):
        fail(k, "coverage", "in .pot, missing from .po")
    for k in sorted(po_keys - pot_keys):
        fail(k, "coverage", "in .po, not in .pot")

    forbidden = [(f["id"], re.compile(f["pattern"], re.I), f["why"]) for f in cfg["forbidden"]]
    leftovers = [re.compile(p, re.I) for p in cfg["english_leftovers"]]
    compounds = compound_patterns(termbase, cfg)
    abbrev = re.compile(cfg["abbrev_hyphen_pattern"])
    source_flags = {name: re.compile(p) for name, p in cfg["source_flags"].items()}
    lcfg = cfg["length"]
    waived = 0

    cta_cfg = cfg.get("cta")
    cta_trigger = re.compile(cta_cfg["trigger_pattern"]) if cta_cfg else None
    cta_verb = re.compile(r"^(" + "|".join(cta_cfg["verb_prefixes"]) + r")\b", re.I) if cta_cfg else None
    cta_hard_fail = set(cta_cfg.get("hard_fail_msgids", [])) if cta_cfg else set()

    for e in po:
        key = entry_key(e.msgid, e.msgctxt)
        if e.msgid_plural and len(e.msgstr_plural) != cfg["nplurals"]:
            fail(key, "plural-forms", f"{len(e.msgstr_plural)} forms, expected {cfg['nplurals']}")
        waiver = comment_field(e, "length-waiver:")
        for src, tgt in forms(e):
            if not tgt.strip():
                fail(key, "untranslated", "empty msgstr")
                continue
            if (p := placeholder_problem(src, tgt)):
                fail(key, "placeholders", p)
            if collections.Counter(html_tags(src)) != collections.Counter(html_tags(tgt)):
                fail(key, "html-tags", f"{html_tags(src)} vs {html_tags(tgt)}")
            if src.count("\n") != tgt.count("\n"):
                fail(key, "newlines", f"{src.count(chr(10))} vs {tgt.count(chr(10))}")
            budget = length_budget(src, lcfg)
            if len(tgt) > budget:
                detail = f"{len(tgt)} chars > budget {budget:.1f} (source {len(src)})"
                if waiver:
                    waived += 1
                    warn(key, "length-waived", f"{detail}; waiver: {waiver}")
                else:
                    fail(key, "length", detail)
            plain = strip_placeholders(tgt)
            for fid, rx, why in forbidden:
                if (m := rx.search(plain)):
                    fail(key, f"lexicon:{fid}", f"{m.group(0)!r} - {why}")
            for rx in leftovers:
                if (m := rx.search(plain)):
                    fail(key, "english-leftover", repr(m.group(0)))
            if cfg.get("no_exclamation") and "!" in plain:
                fail(key, "exclamation", "exclamation mark")
            run = title_case_run(tgt, dnt)
            if len(run) > cfg["title_case_max_run"]:
                fail(key, "title-case", " ".join(run))
            for head, rx in compounds:
                if (m := rx.search(plain)):
                    fail(key, "split-compound", f"{m.group(0)!r} should be {head!r}")
            if (m := abbrev.search(plain)):
                fail(key, "abbrev-hyphen", f"{m.group(0)!r} needs a hyphen")
            if cta_trigger and cta_trigger.match(src.strip()) and not cta_verb.match(plain.strip()):
                detail = f"msgid starts with a CTA verb but msgstr {tgt!r} is not verb-first"
                if e.msgid in cta_hard_fail:
                    fail(key, "cta-verb-first", detail)
                else:
                    warn(key, "cta-verb-first", detail)
            if tgt == src and not all(t.strip(EDGE_PUNCT) in dnt or not t.strip(EDGE_PUNCT).isalpha()
                                      for t in plain.split()):
                warn(key, "identical-to-source", tgt)
        text_nl = " ".join(t for _, t in forms(e)).lower()
        for row in termbase_hits(e.msgid, termbase):
            if not row.get("keep_en") and not any(h.lower() in text_nl for h in row["nl_heads"]):
                warn(key, "termbase-not-used", f"{row['id']} {row['en']} -> {row['nl']}")
        src_all = e.msgid + (" " + e.msgid_plural if e.msgid_plural else "")
        auto = [name for name, rx in source_flags.items() if rx.search(src_all)]
        drafter_flags = [f for f in comment_field(e, "flags:").split(",") if f]
        note = comment_field(e, "review:")
        all_flags = sorted(set(auto) | set(drafter_flags))
        if all_flags or note or waiver:
            flagged.append({"key": key, "msgid": e.msgid, "msgstr": e.msgstr or dict(e.msgstr_plural),
                            "flags": all_flags, "note": note, "length_waiver": waiver,
                            "origin": (e.tcomment or "").splitlines()[0] if e.tcomment else ""})

    pof = run_pofilter(po_path)
    for key, issues in pof.get("issues", {}).items():
        for issue in issues:
            fail(key, "pofilter-" + issue.split(":")[0], issue)

    by_check = collections.Counter(f["check"] for f in failures)
    by_warn = collections.Counter(w["check"] for w in warnings)
    by_flag = collections.Counter(f for item in flagged for f in item["flags"])
    translated = sum(1 for e in po if all(t.strip() for _, t in forms(e)))
    return {
        "po": rel(po_path),
        "po_sha256": sha256_file(po_path),
        "summary": {
            "entries": len(po), "translated": translated, "failures": len(failures), "warnings": len(warnings),
            "length_waived": waived, "flagged_strings": len(flagged),
            "presentation_bound_vat": by_flag.get("presentation-bound-vat", 0),
            "failures_by_check": dict(by_check), "warnings_by_check": dict(by_warn), "flags_by_type": dict(by_flag),
            "pofilter": {"available": pof["available"], "tests": pof.get("tests", []),
                         "issues": sum(len(v) for v in pof.get("issues", {}).values())},
            "verdict": "PASS" if not failures else "FAIL",
        },
        "failures": failures,
        "warnings": warnings,
        "flagged": flagged,
    }


SELFTEST_CASES = [  # (expected check, msgid, msgstr) - each must be caught; a clean control must pass
    ("placeholders", "Page %1$s of %2$s", "Pagina %1$s"),
    ("html-tags", "Go <b>now</b>", "Ga nu"),
    ("newlines", "Company:\nName:", "Bedrijf: Naam:"),
    ("untranslated", "Remove", ""),
    ("length", "Save", "Alle gegevens opslaan"),
    ("lexicon:register-uw", "Save your list", "Bewaar uw lijst"),
    ("lexicon:register-u-kunt", "You can order", "U kunt bestellen"),
    ("lexicon:nl-BE-winkelmandje", "Basket", "Winkelmandje"),
    ("english-leftover", "View the list", "Bekijk the lijst"),
    ("exclamation", "Order now", "Bestel nu!"),
    ("title-case", "Internal hard drives", "Interne Harde Schijven"),
    ("split-compound", "Server memory", "Server geheugen"),
    ("abbrev-hyphen", "EAN code", "EAN code"),
    ("pofilter-numbers", "Within 14 days", "Binnen 15 dagen"),
    ("cta-verb-first", "Add to quote list", "In offertelijst"),
]
SELFTEST_CLEAN = ("Your basket holds %d items.", "Je winkelwagen bevat %d artikelen.")


def selftest(cfg: dict, termbase: list[dict]) -> int:
    """Negative control: every seeded defect must fail its own check; the clean control must not fail."""
    po = polib.POFile()
    po.metadata = {"Content-Type": "text/plain; charset=UTF-8", "Language": cfg["locale"],
                   "Plural-Forms": cfg["plural_forms"], "X-Register": cfg["register"]}
    for _, src, tgt in SELFTEST_CASES:
        po.append(polib.POEntry(msgid=src, msgstr=tgt, flags=["php-format"] if "%" in src else []))
    po.append(polib.POEntry(msgid=SELFTEST_CLEAN[0], msgstr=SELFTEST_CLEAN[1], flags=["php-format"]))
    pot = {"segments": [{"key": e.msgid} for e in po] + [{"key": "Only in pot"}]}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "selftest.po"
        po.save(str(path))
        report = check(path, pot, cfg, termbase)
    got: dict[str, set[str]] = collections.defaultdict(set)
    for f in report["failures"]:
        got[f["key"]].add(f["check"])
    missed = [(name, src) for name, src, _ in SELFTEST_CASES if name not in got.get(src, set())]
    if "coverage" not in got.get("Only in pot", set()):
        missed.append(("coverage", "Only in pot"))
    clean_fails = sorted(got.get(SELFTEST_CLEAN[0], set()))
    receipt("check-selftest", cases=len(SELFTEST_CASES) + 1, caught=len(SELFTEST_CASES) + 1 - len(missed),
            missed=len(missed), clean_control_failures=len(clean_fails))
    for name, src in missed:
        print(f"  MISSED {name}: {src!r} -> caught {sorted(got.get(src, set()))}")
    for name in clean_fails:
        print(f"  FALSE POSITIVE on clean control: {name}")
    return 1 if missed or clean_fails else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--locale", default="nl_NL")
    ap.add_argument("--selftest", action="store_true", help="run the seeded-defect negative control and exit")
    ap.add_argument("--po", type=Path, default=None)
    ap.add_argument("--pot-json", type=Path, default=OUT / "theme2exsel-1.0.4.pot.json")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    files = locale_files(args.locale)
    cfg = load_check_config(files["style"])
    if args.selftest:
        return selftest(cfg, load_termbase(files["termbase"]))
    po_path = args.po or OUT / f"{args.locale}.draft.po"
    report = check(po_path, load_pot_json(args.pot_json), cfg, load_termbase(files["termbase"]))
    out = args.out or OUT / f"{args.locale}.check.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    s = report["summary"]
    receipt("check", verdict=s["verdict"], entries=s["entries"], translated=s["translated"], failures=s["failures"],
            warnings=s["warnings"], waived=s["length_waived"], flagged=s["flagged_strings"],
            pofilter=f"{'on' if s['pofilter']['available'] else 'off'}:{s['pofilter']['issues']}", out=rel(out))
    for f in report["failures"][:40]:
        print(f"  FAIL {f['check']}: {f['key'][:70]!r} {f['detail']}")
    return 0 if s["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
