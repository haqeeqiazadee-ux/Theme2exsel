"""Shared helpers for the theme-string localisation pipeline (language-agnostic).

Every locale-specific input lives in scripts/localisation/locales/<locale>/:
  termbase_<lang>.tsv, tm_<locale-with-dash>.tsv, style_<locale-with-dash>.md
The style file carries a fenced ```check-config JSON block that drives check_po.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
LOCALES = SCRIPTS / "locales"
OUT = ROOT / "research" / "localisation" / "theme-strings"
THEME_DIR = ROOT / "roadmap" / "phase2" / "amazon_own" / "theme2exsel"
# The theme SOURCE pot is the authoritative, current .pot -- it is what the theme actually
# ships in languages/theme2exsel.pot, kept in sync with the theme's real string count as
# strings are added/removed. A packaged dist/*.zip is a point-in-time snapshot and can go
# stale the moment the source pot moves on (NLQ2-002); it must be opted into explicitly.
DEFAULT_POT = THEME_DIR / "languages" / "theme2exsel.pot"
THEME_STYLE_CSS = THEME_DIR / "style.css"
# Kept only for callers that explicitly want to inspect a packaged release zip.
DEFAULT_ZIP = ROOT / "dist" / "theme2exsel-1.0.4.zip"
POT_MEMBER = "theme2exsel/languages/theme2exsel.pot"
DOMAIN = "theme2exsel"
# Authoritative "last known good" pot state (msgid count + theme version) used to refuse
# silent regressions -- see extract_pot.py's regression gate.
POT_STATE_FILE = OUT / "pot-current.json"

VERSION_RE = re.compile(r"^\s*Version:\s*(\S+)", re.M)

# printf (php-format), incl. positional %1$s and %% escapes; {name} tokens; HTML tags.
PRINTF_RE = re.compile(r"%(?:(\d+)\$)?[-+ 0#']*\d*(?:\.\d+)?[bcdeEfFgGosuxX]")
BRACE_RE = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")
TAG_RE = re.compile(r"</?([A-Za-z][A-Za-z0-9]*)\b[^>]*>")


def placeholders(text: str) -> list[str]:
    """Ordered list of printf and {brace} placeholders (%% is not a placeholder)."""
    cleaned = text.replace("%%", "")
    found = [(m.start(), m.group(0)) for m in PRINTF_RE.finditer(cleaned)]
    found += [(m.start(), m.group(0)) for m in BRACE_RE.finditer(cleaned)]
    return [tok for _, tok in sorted(found)]


def html_tags(text: str) -> list[str]:
    return [m.group(0).split()[0].rstrip(">").lower() + ">" for m in TAG_RE.finditer(text)]


def strip_placeholders(text: str) -> str:
    text = PRINTF_RE.sub(" ", text.replace("%%", "%"))
    return TAG_RE.sub(" ", BRACE_RE.sub(" ", text))


def entry_key(msgid: str, msgctxt: str | None = None) -> str:
    """WordPress / gettext key: context + EOT + msgid."""
    return f"{msgctxt}\u0004{msgid}" if msgctxt else msgid


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def locale_dir(locale: str) -> Path:
    path = LOCALES / locale
    if not path.is_dir():
        sys.exit(f"missing locale config dir: {path}")
    return path


def locale_files(locale: str) -> dict[str, Path]:
    """Resolve the three per-locale config files by convention."""
    lang = locale.split("_")[0]
    dash = locale.replace("_", "-")
    base = locale_dir(locale)
    files = {
        "termbase": base / f"termbase_{lang}.tsv",
        "tm": base / f"tm_{dash}.tsv",
        "style": base / f"style_{dash}.md",
    }
    missing = [str(p) for p in files.values() if not p.is_file()]
    if missing:
        sys.exit("missing locale config: " + ", ".join(missing))
    return files


def read_tsv(path: Path) -> list[dict[str, str]]:
    lines = [ln for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    header = lines[0].split("\t")
    rows = []
    for ln in lines[1:]:
        cells = ln.split("\t")
        cells += [""] * (len(header) - len(cells))
        rows.append(dict(zip(header, cells)))
    return rows


def unescape_tsv(value: str) -> str:
    return value.replace("\\n", "\n").replace("\\t", "\t")


def load_check_config(style_path: Path) -> dict:
    """The style guide embeds its machine-readable rules in a ```check-config fence."""
    text = Path(style_path).read_text(encoding="utf-8")
    match = re.search(r"```check-config\s*\n(.*?)\n```", text, re.S)
    if not match:
        sys.exit(f"no ```check-config block in {style_path}")
    return json.loads(match.group(1))


def load_pot_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def receipt(stage: str, **fields) -> str:
    """One receipt line per stage, printed to stdout."""
    parts = " ".join(f"{k}={v}" for k, v in fields.items())
    line = f"[{stage}] {parts}"
    print(line)
    return line


def rel(path: Path) -> str:
    """Repo-relative posix path for receipts (absolute if outside the repo)."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).as_posix()


def theme_version(style_css: Path = THEME_STYLE_CSS) -> str:
    """Theme version from the style.css `Version:` header (WordPress theme convention)."""
    text = Path(style_css).read_text(encoding="utf-8", errors="replace")
    match = VERSION_RE.search(text)
    if not match:
        sys.exit(f"no 'Version:' header found in {style_css}")
    return match.group(1)


def version_key(version: str) -> tuple[int, ...]:
    """Comparable key for a `MAJOR.MINOR.PATCH[-suffix]` version string.

    Non-numeric dotted segments (and any `-dev`/`+build` suffix) are dropped, so
    '1.1.0-dev' and '1.1.0' compare equal -- only the numeric core is used to detect a
    genuine regression, never to penalise a dev/pre-release tag.
    """
    core = version.split("-", 1)[0].split("+", 1)[0]
    parts: list[int] = []
    for piece in core.split("."):
        try:
            parts.append(int(piece))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write `data` to a temp file in the same directory, then rename over `path`.

    The rename is atomic on both POSIX and Windows (os.replace), so a reader never
    observes a partially written file, and a failed write never touches the previous
    good `path`.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def atomic_write_text(path: Path, text: str, *, encoding: str = "utf-8", newline: str | None = None) -> None:
    """Text counterpart of atomic_write_bytes (see there for the atomicity guarantee)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding=encoding, newline=newline) as fh:
        fh.write(text)
    os.replace(tmp, path)
