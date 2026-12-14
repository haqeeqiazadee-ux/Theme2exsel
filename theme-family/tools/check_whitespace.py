#!/usr/bin/env python3
"""Run git diff --check over the staged or committed change set and split the warnings into
(a) inherited baseline warnings in files byte-identical to the immutable reference, and
(b) warnings in newly authored or modified files, which must be zero.

Usage: check_whitespace.py [<git range>]   (default: staged changes, --cached)"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = {e["path"]: e["sha256"] for e in json.loads((REPO / "references/envision-connect/THEME-FILE-HASHES.json").read_text())}
BASE = "theme-family/base/theme2exsel/"


def main():
    args = ["git", "diff", "--check"] + (sys.argv[1:] or ["--cached"])
    r = subprocess.run(args, cwd=REPO, capture_output=True, text=True)
    files = {}
    for line in r.stdout.splitlines():
        m = re.match(r"^([^:+][^:]*):(\d+): (.+)$", line)
        if m:
            files.setdefault(m.group(1), []).append(m.group(3))
    baseline, new = {}, {}
    for f, warns in files.items():
        ref_rel = f[len(BASE):] if f.startswith(BASE) else None
        if f.startswith("references/envision-connect/theme2exsel/"):
            ref_rel = f[len("references/envision-connect/theme2exsel/"):]
        p = REPO / f
        if ref_rel and ref_rel in MANIFEST and p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == MANIFEST[ref_rel]:
            baseline[f] = len(warns)
        elif re.match(r"^P\d+-.*\.md$", f):
            baseline[f] = len(warns)  # read-only project briefs (CRLF as committed upstream)
        else:
            new[f] = warns
    print("git %s exit=%d" % (" ".join(args[1:]), r.returncode))
    print("inherited baseline warnings (files byte-identical to the reference manifest or read-only briefs): %d lines in %d files" % (sum(baseline.values()), len(baseline)))
    for f, n in sorted(baseline.items()):
        print("  baseline %s: %d" % (f, n))
    print("warnings in new or modified files: %d" % sum(len(w) for w in new.values()))
    for f, w in sorted(new.items()):
        print("  NEW %s: %s" % (f, "; ".join(sorted(set(w)))))
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
