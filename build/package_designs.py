"""Package the theme2exsel Designs child theme, and the parent and plugin it was tested with.

python build/package_designs.py --theme <path to the parent theme source> --out <folder>

The parent source is copied first. The copy loses its CSS comments, its change log and the CSS rules of one store, so
that no file a visitor can open names another shop. The source itself is never changed.
Prints one JSON line with the SHA-256 of every zip. Exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHILD = ROOT / "variants" / "theme2exsel-designs"
CSS_COMMENT = re.compile(r"/\*.*?\*/\n?", re.S)
STORE_NAME = re.compile(rb"envision|fairfields", re.I)
STORE_RULE = re.compile(r"^[^{}\n]*\.envision-[^{}\n]*\{[^{}]*\}\n?", re.M)
FIXED_DATE = (2026, 1, 1, 0, 0, 0)
TEXT = {".php", ".css", ".js", ".txt", ".md"}
BINARY = {".png", ".jpg", ".webp", ".woff2"}
SUITE_ZIPS = ("theme2exsel.zip", "theme2exsel-core.zip")
# The publisher's name outside the product name "theme2exsel" (theme2exsel, theme2exsel-core and t2x stay).
PUBLISHER = re.compile(r"(?<![0-9a-z_])exsel", re.I)
PUBLISHER_LINE = re.compile(r"^[^\n]*(?:Theme URI|Plugin URI|Author URI|Copyright|Report-Msgid-Bugs-To)[^\n]*(?<![0-9a-z_])exsel[^\n]*\n", re.I | re.M)
AUTHOR_LINE = re.compile(r"^(\s*\*?\s*(?:Author|Contributors):\s*)[^\n]*$", re.I | re.M)
COMMENT_LINE = re.compile(r"^\s*(?:\*|//|#|/\*)")


def white_label(path: Path, company: str) -> list[str]:
    """Rewrite a zip for a shop that is not the publisher's: the shop's company as author, the publisher's name and
    links removed from every file a visitor can open. Returns what still names the publisher (should be empty)."""
    left = []
    with zipfile.ZipFile(path) as old:
        entries = [(info, old.read(info)) for info in old.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as new:
        for info, data in entries:
            name = info.filename
            if name.endswith((".pot", "/plugins/theme2exsel-core.zip")):
                continue   # translation templates and the bundled plugin copy: not needed, and they name the publisher.
            if Path(name).suffix in TEXT | {".xml", ".json"} or Path(name).name == "LICENSE":
                text = data.decode("utf-8")
                text = PUBLISHER_LINE.sub("", text)
                text = AUTHOR_LINE.sub(lambda m: m.group(1) + company, text) if Path(name).name in {"style.css", "readme.txt"} or name.endswith("/theme2exsel-core.php") else text
                text = text.replace(",.wp-block-group.is-style-exsel-surface", "")
                data = text.encode("utf-8")
                for number, line in enumerate(text.split("\n"), 1):
                    if PUBLISHER.search(line) and not (name.endswith(".php") and COMMENT_LINE.match(line)):
                        left.append(f"{path.name}:{name}:{number}")
            elif PUBLISHER.search(data.decode("latin-1")):
                left.append(f"{path.name}:{name}")
            new.writestr(info, data)
    return left


def clean_parent(source: Path, target: Path) -> int:
    shutil.copytree(source, target)
    dropped = 0
    for css in (target / "assets" / "css").rglob("*.css"):
        text = css.read_text(encoding="utf-8")
        new, count = STORE_RULE.subn("", CSS_COMMENT.sub("", text))
        if new != text:
            css.write_text(new, encoding="utf-8", newline="\n")
            dropped += count
    (target / "CHANGELOG.md").unlink(missing_ok=True)   # development notes, readable by visitors.
    return dropped


def store_names(path: Path) -> list[str]:
    """Files in a zip that a visitor can open and that name one of the owner's shops."""
    with zipfile.ZipFile(path) as archive:
        return [
            f"{path.name}:{name}" for name in archive.namelist()
            if not name.endswith((".php", ".zip")) and STORE_NAME.search(archive.read(name))
        ]


def child_files() -> list[str]:
    """Files git tracks in the child theme; refuses links, untracked files and unexpected types."""
    def git(*args: str) -> list[str]:
        done = subprocess.run(["git", "-C", str(CHILD), "ls-files", "-z", *args], capture_output=True, text=True, check=True)
        return [entry for entry in done.stdout.split("\0") if entry]

    extra = git("--others")
    if extra:
        raise SystemExit(f"not in git, refusing to package: {extra}")
    changed = git("--modified") + subprocess.run(
        ["git", "-C", str(CHILD), "diff", "--cached", "--name-only", "-z", "HEAD", "--", "."], capture_output=True, text=True, check=True
    ).stdout.split("\0")[:-1]
    if changed:
        raise SystemExit(f"changed since the last commit, refusing to package: {changed}")
    names = []
    for entry in git("--stage"):
        mode, name = entry.split(" ", 1)[0], entry.split("\t", 1)[1]
        if mode == "120000" or Path(name).suffix not in TEXT | BINARY:
            raise SystemExit(f"link or unexpected file type: {name}")
        names.append(name)
    return sorted(names)


def zip_child(out: Path) -> Path:
    path = out / "theme2exsel-designs.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in child_files():
            file = CHILD / name
            data = file.read_bytes()
            info = zipfile.ZipInfo(f"theme2exsel-designs/{name}", FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3   # Unix: otherwise unzip ignores the mode below.
            info.external_attr = 0o100644 << 16   # rw-r--r--: a plain unzip must leave files the web server can read.
            archive.writestr(info, data.replace(b"\r\n", b"\n") if file.suffix in TEXT else data)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--company", help="for a shop that is not the publisher's: its company, named as author instead")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for php in CHILD.rglob("*.php"):
        lint = subprocess.run(["php", "-l", str(php)], capture_output=True, text=True)
        if lint.returncode:
            print(json.dumps({"status": "FAIL", "lint": php.name, "detail": lint.stdout[-300:]}))
            return 1
    with tempfile.TemporaryDirectory() as tmp:
        parent = Path(tmp) / "theme2exsel"
        built = Path(tmp) / "out"   # package_suite.py empties its output folder, so it never gets the caller's.
        dropped = clean_parent(args.theme, parent)
        suite = subprocess.run(
            [sys.executable, str(ROOT / "build" / "package_suite.py"), "--theme", str(parent), "--out", str(built)],
            capture_output=True, text=True,
        )
        if suite.returncode or '"status": "PASS"' not in suite.stdout:
            print(json.dumps({"status": "FAIL", "suite": suite.stdout[-600:], "stderr": suite.stderr[-300:]}))
            return 1
        for name in SUITE_ZIPS:
            shutil.copy2(built / name, args.out / name)
    zips = [*(args.out / name for name in SUITE_ZIPS), zip_child(args.out)]
    if args.company:
        left = [hit for z in zips for hit in white_label(z, args.company)]
        if left:
            print(json.dumps({"status": "FAIL", "publisher_named": left[:20]}))
            return 1
    named = [hit for z in zips for hit in store_names(z)]
    if named:
        print(json.dumps({"status": "FAIL", "store_names": named[:20]}))
        return 1
    hashes = {z.name: hashlib.sha256(z.read_bytes()).hexdigest() for z in zips}
    print(json.dumps({"status": "PASS", "store_rules_dropped": dropped, "sha256": hashes}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
