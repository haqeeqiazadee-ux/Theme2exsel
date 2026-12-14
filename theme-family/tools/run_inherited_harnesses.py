#!/usr/bin/env python3
"""Run the parent theme's own PHP harnesses against the unchanged reference and against the
family base, in a temporary tree that mirrors their original layout (they require sibling files
from roadmap/phase2/amazon_own, copied read-only from sources/). Reports both results and fails
if the base differs from the reference baseline."""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
SRC = REPO / "sources/amazon-b2b/current/roadmap/phase2/amazon_own"
TREES = {"reference": REPO / "references/envision-connect/theme2exsel", "base": REPO / "theme-family/base/theme2exsel"}
HARNESSES = ["locale/run.php", "locale_cache_harness.php", "localized_page_routes.php", "ordered_with_harness.php", "price_presentation_harness.php", "production_probe_harness.php", "production_scrub_harness.php"]


def run_all(theme):
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        own = pathlib.Path(tmp) / "roadmap/phase2/amazon_own"
        (own / "prototype/scripts").mkdir(parents=True)
        shutil.copytree(theme, own / "theme2exsel")
        shutil.copy(SRC / "prototype/scripts/theme_stubs.php", own / "prototype/scripts/")
        for f in SRC.glob("ff-amz-*.php"):
            shutil.copy(f, own)
        for h in HARNESSES:
            path = own / "theme2exsel/tests" / h
            r = subprocess.run(["php", path.name], cwd=path.parent, capture_output=True, text=True, timeout=300)
            text = re.sub(r"/tmp/tmp[^/]+", "<tmp>", r.stdout + r.stderr)
            lines = text.strip().splitlines()
            summary = [l for l in lines if re.search(r"\d+/\d+|PASS$|RESULT", l)]
            fails = sorted(l for l in lines if l.startswith("FAIL"))
            out[h] = (r.returncode, summary[-1] if summary else (lines[-1] if lines else ""), fails)
    return out


def main():
    res = {k: run_all(v) for k, v in TREES.items()}
    bad = 0
    for h in HARNESSES:
        ref, base = res["reference"][h], res["base"][h]
        same = ref == base
        bad += 0 if same else 1
        print("%-32s reference: exit %d, %s | base: exit %d, %s | %s" % (h, ref[0], ref[1], base[0], base[1], "identical" if same else "DIFFERENT"))
    print("inherited harnesses: %s" % ("base matches reference baseline" if not bad else "%d differ" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
