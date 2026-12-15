#!/usr/bin/env python3
"""Verify dist/: safe zip roots, no traversal/duplicates/symlinks, WordPress headers and parent
Template slug, required files and licences, contents identical to source, deterministic rebuild,
no secrets, kit manifests and SHA256SUMS. --all checks everything."""
import io
import json
import pathlib
import re
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import packaging as pk  # noqa: E402

SECRET = re.compile(rb"(sk_live_[0-9A-Za-z]{8,}|-----BEGIN (RSA |EC )?PRIVATE KEY|AKIA[0-9A-Z]{16}|xox[bp]-[0-9A-Za-z-]{10,}|ghp_[0-9A-Za-z]{30,})")


def check_zip(name, data, src, root, errors):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    if len(names) != len(set(names)):
        errors.append(name + ": duplicate entries")
    for n in names:
        if n.startswith("/") or "\\" in n or ".." in n.split("/") or not n.startswith(root + "/"):
            errors.append(name + ": unsafe path " + n)
        info = z.getinfo(n)
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            errors.append(name + ": symlink " + n)
        if SECRET.search(z.read(n)):
            errors.append(name + ": secret-like content in " + n)
    src_files = sorted(root + "/" + p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file() and p.name not in pk.EXCLUDE)
    if sorted(names) != src_files:
        errors.append(name + ": contents differ from source tree")
    else:
        for n in names:
            if z.read(n) != (src / n[len(root) + 1:]).read_bytes():
                errors.append(name + ": bytes differ " + n)
    if pk.zip_tree(src, root) != data:
        errors.append(name + ": rebuild is not byte-identical")
    return z


def main():
    dist = pk.ROOT / "dist"
    errors = []
    sums = {}
    profiles = pk.profiles()
    for name, (src, root) in pk.packages().items():
        path = dist / name
        if not path.is_file():
            errors.append("missing " + name)
            continue
        data = path.read_bytes()
        sums[name] = pk.sha256(data)
        z = check_zip(name, data, src, root, errors)
        if root == "theme2exsel":
            style = z.read("theme2exsel/style.css").decode()
            if "Theme Name: theme2exsel" not in style or "Version: 1.2.5-dev" not in style:
                errors.append(name + ": parent header")
            for req in ("functions.php", "LICENSE", "assets/fonts/mulish-400.woff2", "assets/fonts/mulish-800.woff2", "assets/css/theme.min.css", "assets/js/theme.min.js", "inc/family.php", "assets/css/family.css", "assets/js/family.js", "template-parts/family-header.php", "assets/vendor/minisearch.LICENSE.txt"):
                if "theme2exsel/" + req not in z.namelist():
                    errors.append(name + ": missing " + req)
        elif root == "theme2exsel-platform-bridge":
            main_php = z.read(root + "/theme2exsel-platform-bridge.php").decode()
            if "Plugin Name:" not in main_php or "License:           GPL-2.0-or-later" not in main_php:
                errors.append(name + ": plugin header/licence")
            for sid in pk.SITES:
                if root + "/config/sites/%s.json" % sid not in z.namelist():
                    errors.append(name + ": missing config " + sid)
            if root + "/LICENSE" not in z.namelist():
                errors.append(name + ": missing LICENSE")
        else:
            style = z.read(root + "/style.css").decode()
            if "\nTemplate: theme2exsel\n" not in style or "Theme Name:" not in style or "License: GPL-2.0-or-later" not in style:
                errors.append(name + ": child header/Template slug")
            for req in ("functions.php", "page.php", "site-profile.json", "LICENSE", "readme.txt"):
                if root + "/" + req not in z.namelist():
                    errors.append(name + ": missing " + req)
            prof = json.loads(z.read(root + "/site-profile.json"))
            if prof["home"]["template"] == "parent_direct":
                errors.append(name + ": a parent_direct site must not ship a child")
            if prof["slug"] != root or prof != profiles[prof["id"]]:
                errors.append(name + ": profile differs from config/sites")
    listed = {}
    sums_file = dist / "SHA256SUMS"
    if sums_file.is_file():
        for line in sums_file.read_text(encoding="utf-8").splitlines():
            h, f = line.split("  ", 1)
            listed[f] = h
            if not (dist / f).is_file() or pk.sha256((dist / f).read_bytes()) != h:
                errors.append("checksum mismatch " + f)
    else:
        errors.append("missing SHA256SUMS")
    for n, h in sums.items():
        if listed.get(n) != h:
            errors.append("SHA256SUMS does not list " + n)
    for sid, p in profiles.items():
        for fname, data in pk.kit(sid, p, sums).items():
            path = dist / "kits" / sid / fname
            if not path.is_file() or path.read_bytes() != data:
                errors.append("kit %s/%s missing or not deterministic" % (sid, fname))
        man = json.loads((dist / "kits" / sid / "KIT.json").read_text())
        for f, h in man["files"].items():
            if sums.get(f) != h:
                errors.append("kit %s references a package hash that does not match: %s" % (sid, f))
    for e in errors:
        print("FAIL", e)
    print("verified %d packages, %d kits: %s" % (len(sums), len(profiles), "PASS" if not errors else "FAIL (%d)" % len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
