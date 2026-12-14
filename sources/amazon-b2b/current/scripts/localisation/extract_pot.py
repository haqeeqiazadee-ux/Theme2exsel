"""Stage 1: read the theme .pot into a JSON segment file, with a regression gate.

Source precedence (NLQ2-002 fix): the theme SOURCE pot
(roadmap/phase2/amazon_own/theme2exsel/languages/theme2exsel.pot) is the default and
authoritative input -- it is what the theme actually ships, kept current as strings are
added/removed. A packaged release zip is a point-in-time snapshot that can go stale the
moment the source pot moves on, so it must be opted into explicitly with --zip. If both
--pot and --zip are given, --pot wins.

Regression gate: before writing anything, the new msgid count and theme version (from
style.css) are compared against the last successful run recorded in
research/localisation/theme-strings/pot-current.json. A lower count or a lower version is
refused (non-zero exit, no writes at all -- existing outputs and the state file are left
exactly as they were) unless --allow-regression is passed.

Outputs are written atomically: built fully in memory, then a temp file is renamed over the
final path only after the regression gate has passed. A refused run never touches
pot.json or the state file.

Usage: python extract_pot.py [--pot path.pot | --zip dist/theme2exsel-X.zip] [--out file.json] [--allow-regression]
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import polib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    DEFAULT_POT, OUT, POT_MEMBER, POT_STATE_FILE, atomic_write_text, entry_key, html_tags, placeholders, receipt,
    rel, sha256_bytes, theme_version, version_key,
)


def read_pot_bytes(zip_path: Path | None, pot_path: Path | None) -> tuple[bytes, str]:
    if pot_path:
        return Path(pot_path).read_bytes(), rel(pot_path)
    with zipfile.ZipFile(zip_path) as zf:
        return zf.read(POT_MEMBER), f"{rel(zip_path)}!{POT_MEMBER}"


def segment(entry: polib.POEntry) -> dict:
    forms = [entry.msgid] + ([entry.msgid_plural] if entry.msgid_plural else [])
    return {
        "key": entry_key(entry.msgid, entry.msgctxt),
        "msgid": entry.msgid,
        "msgid_plural": entry.msgid_plural or None,
        "msgctxt": entry.msgctxt,
        "flags": list(entry.flags),
        "refs": [f"{f}:{l}" for f, l in entry.occurrences],
        "translator_comment": entry.comment or "",
        "placeholders": [placeholders(f) for f in forms],
        "html_tags": [html_tags(f) for f in forms],
        "has_newline": "\n" in entry.msgid,
        "chars": len(entry.msgid),
    }


def build_doc(zip_path: Path | None, pot_path: Path | None, version: str) -> dict:
    raw, source = read_pot_bytes(zip_path, pot_path)
    pot = polib.pofile(raw.decode("utf-8"))
    segments = [segment(e) for e in pot if not e.obsolete]
    keys = [s["key"] for s in segments]
    if len(keys) != len(set(keys)):
        sys.exit("duplicate msgid/msgctxt keys in pot")
    return {
        "source": source,
        "source_kind": "pot" if pot_path else "zip",
        "theme_version": version,
        "pot_sha256": sha256_bytes(raw),
        "metadata": dict(pot.metadata),
        "counts": {
            "entries": len(segments),
            "msgid_lines_incl_header": len(segments) + 1,
            "plural": sum(1 for s in segments if s["msgid_plural"]),
            "with_context": sum(1 for s in segments if s["msgctxt"]),
            "with_placeholders": sum(1 for s in segments if any(s["placeholders"])),
            "with_html": sum(1 for s in segments if any(s["html_tags"])),
            "with_translator_comment": sum(1 for s in segments if s["translator_comment"]),
        },
        "segments": segments,
    }


def check_regression(doc: dict, allow_regression: bool) -> str | None:
    """Return a refusal message, or None if the run may proceed."""
    if not POT_STATE_FILE.is_file():
        return None
    prev = json.loads(POT_STATE_FILE.read_text(encoding="utf-8"))
    new_entries = doc["counts"]["entries"]
    new_version = doc["theme_version"]
    prev_entries = prev.get("msgid_count", 0)
    prev_version = prev.get("theme_version", "0")
    problems = []
    if new_entries < prev_entries:
        problems.append(f"msgid count {new_entries} < last known {prev_entries}")
    if version_key(new_version) < version_key(prev_version):
        problems.append(f"theme version {new_version!r} < last known {prev_version!r}")
    if problems and not allow_regression:
        return "regression refused: " + "; ".join(problems) + " (pass --allow-regression to override)"
    return None


def extract(zip_path: Path | None, pot_path: Path | None, out: Path, allow_regression: bool = False) -> dict:
    version = theme_version()
    doc = build_doc(zip_path, pot_path, version)
    refusal = check_regression(doc, allow_regression)
    if refusal:
        sys.exit(f"[extract] REFUSED: {refusal}")
    atomic_write_text(out, json.dumps(doc, ensure_ascii=False, indent=1))
    state = {
        "msgid_count": doc["counts"]["entries"],
        "theme_version": doc["theme_version"],
        "pot_sha256": doc["pot_sha256"],
        "source": doc["source"],
        "out": rel(out),
    }
    atomic_write_text(POT_STATE_FILE, json.dumps(state, ensure_ascii=False, indent=1))
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", type=Path, default=None, help="packaged release zip (explicit opt-in only)")
    ap.add_argument("--pot", type=Path, default=None, help="path to a .pot file (default: theme source pot)")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--allow-regression", action="store_true",
                     help="permit a msgid-count or theme-version regression vs the last recorded run")
    args = ap.parse_args(argv)

    if args.pot:
        pot_path, zip_path = args.pot, None  # explicit --pot always wins over --zip
    elif args.zip:
        pot_path, zip_path = None, args.zip
    else:
        pot_path, zip_path = DEFAULT_POT, None

    out = args.out or OUT / f"{(pot_path or zip_path).stem}.pot.json"
    doc = extract(zip_path, pot_path, out, args.allow_regression)
    c = doc["counts"]
    receipt("extract", source_kind=doc["source_kind"], entries=c["entries"], plural=c["plural"],
             placeholders=c["with_placeholders"], html=c["with_html"], theme_version=doc["theme_version"],
             pot_sha=doc["pot_sha256"][:12], out=rel(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
