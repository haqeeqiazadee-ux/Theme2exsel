#!/usr/bin/env python3
"""Verify the immutable reference against its committed manifest, then verify the family base is
that reference plus exactly the declared delta (base/PARENT-DELTA.json).

Never regenerates expected hashes: the manifest is read-only input. Exit 0 only when all pass.
"""
import hashlib
import json
import pathlib
import sys
import zlib  # noqa: F401  (git blob ids use sha1 over a header; computed below)

REPO = pathlib.Path(__file__).resolve().parents[2]
REF = REPO / "references" / "envision-connect"
BASE = REPO / "theme-family" / "base" / "theme2exsel"
DELTA = REPO / "theme-family" / "base" / "PARENT-DELTA.json"


def git_blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def main():
    errors = []
    prov = json.loads((REF / "PROVENANCE.json").read_text(encoding="utf-8"))
    manifest = json.loads((REF / "THEME-FILE-HASHES.json").read_text(encoding="utf-8"))
    total = 0
    listed = set()
    for entry in manifest:
        path = REF / "theme2exsel" / entry["path"]
        listed.add(entry["path"])
        if not path.is_file():
            errors.append("missing reference file " + entry["path"])
            continue
        data = path.read_bytes()
        total += len(data)
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"] or git_blob(data) != entry["git_blob"]:
            errors.append("reference mismatch " + entry["path"])
    on_disk = {p.relative_to(REF / "theme2exsel").as_posix() for p in (REF / "theme2exsel").rglob("*") if p.is_file()}
    for extra in sorted(on_disk - listed):
        errors.append("unlisted reference file " + extra)
    if len(manifest) != prov["files"] or total != prov["bytes"]:
        errors.append("provenance counts differ: %d files / %d bytes" % (len(manifest), total))
    print("reference: %d files, %d bytes, version %s, commit %s" % (len(manifest), total, prov["theme_version"], prov["source_commit"]))

    delta = json.loads(DELTA.read_text(encoding="utf-8"))
    modified = delta["modified"]
    added = set(delta["added"])
    for entry in manifest:
        rel = entry["path"]
        path = BASE / rel
        if not path.is_file():
            errors.append("base missing " + rel)
            continue
        data = path.read_bytes()
        if rel in modified:
            ref_text = (REF / "theme2exsel" / rel).read_bytes().decode("utf-8")
            m = modified[rel]
            expected = ref_text.replace(m["insert_after"], m["insert_after"] + m["inserted"], 1)
            if m["insert_after"] not in ref_text or data.decode("utf-8") != expected:
                errors.append("base delta differs from declaration: " + rel)
        elif hashlib.sha256(data).hexdigest() != entry["sha256"]:
            errors.append("base file changed outside the declared delta: " + rel)
    base_files = {p.relative_to(BASE).as_posix() for p in BASE.rglob("*") if p.is_file()}
    for extra in sorted(base_files - listed - added):
        errors.append("undeclared base file " + extra)
    for missing in sorted(added - base_files):
        errors.append("declared added file missing " + missing)
    print("base: %d reference files unchanged, %d modified, %d added" % (len(manifest) - len(modified), len(modified), len(added)))
    for e in errors:
        print("FAIL", e)
    print("PASS" if not errors else "FAIL (%d)" % len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
