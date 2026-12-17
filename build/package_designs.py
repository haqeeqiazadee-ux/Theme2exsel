"""Package the theme2exsel Designs child theme, and the parent and plugin it was tested with.

python build/package_designs.py --theme <path to the parent theme source> --out <folder>

The parent source is copied first and site-specific CSS rules (selectors naming a store) are dropped from the copy,
because package_suite.py refuses any store name in a package. The source itself is never changed.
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
STORE_RULE = re.compile(r"^[^{}\n]*\.envision-[^{}\n]*\{[^{}]*\}\n?", re.M)
FIXED_DATE = (2026, 1, 1, 0, 0, 0)


def clean_parent(source: Path, target: Path) -> int:
    shutil.copytree(source, target)
    dropped = 0
    for css in (target / "assets" / "css").rglob("*.css"):
        text = css.read_text(encoding="utf-8")
        new, count = STORE_RULE.subn("", text)
        if count:
            css.write_text(new, encoding="utf-8", newline="\n")
            dropped += count
    return dropped


def zip_child(out: Path) -> Path:
    path = out / "theme2exsel-designs.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(p for p in CHILD.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f"theme2exsel-designs/{file.relative_to(CHILD).as_posix()}", FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, file.read_bytes().replace(b"\r\n", b"\n"))
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for php in CHILD.rglob("*.php"):
        lint = subprocess.run(["php", "-l", str(php)], capture_output=True, text=True)
        if lint.returncode:
            print(json.dumps({"status": "FAIL", "lint": php.name, "detail": lint.stdout[-300:]}))
            return 1
    with tempfile.TemporaryDirectory() as tmp:
        parent = Path(tmp) / "theme2exsel"
        dropped = clean_parent(args.theme, parent)
        suite = subprocess.run(
            [sys.executable, str(ROOT / "build" / "package_suite.py"), "--theme", str(parent), "--out", str(args.out)],
            capture_output=True, text=True,
        )
    if suite.returncode or '"status": "PASS"' not in suite.stdout:
        print(json.dumps({"status": "FAIL", "suite": suite.stdout[-600:], "stderr": suite.stderr[-300:]}))
        return 1
    zips = [args.out / "theme2exsel.zip", args.out / "theme2exsel-core.zip", zip_child(args.out)]
    hashes = {z.name: hashlib.sha256(z.read_bytes()).hexdigest() for z in zips}
    print(json.dumps({"status": "PASS", "store_rules_dropped": dropped, "sha256": hashes}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
