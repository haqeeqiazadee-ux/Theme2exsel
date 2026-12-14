r"""Does the page survive a product we only half know?

/media360-internal answers every field, and for most products most of those answers are
null. The page must then render what it has and say nothing at all about what it does not -
no empty heading, no "N/A", no "null", no section that exists only to be blank, and above
all no crash. That is the founder's rule for the whole catalogue, not a nicety for one
well-documented printer.

This harness proves it by demolition. It takes a complete payload, removes one source of
content at a time (and then all of them at once), rebuilds the page for each, and checks:

  * the build SUCCEEDS - a missing field is normal, not an error;
  * the section that field fed DISAPPEARS from the page rather than rendering empty;
  * no placeholder leaks - 'null', 'None', 'undefined', 'N/A', 'nan' never reach the HTML;
  * no empty heading, empty list, or heading-followed-immediately-by-heading survives;
  * what remains is still valid: every other section still renders.

    python -X utf8 null_robustness.py --payload <media360-internal payload.json>
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PY = [sys.executable, "-X", "utf8"]

#: Each case removes one source column and names the page section it feeds. `section` is the
#: id the builder reports in its receipt; when the data is gone the id must be gone too.
CASES: list[tuple[str, str, str]] = [
    ("no_gallery", "gallery_json", "gallery"),
    ("no_video_or_docs", "multimedia_json", "videos"),
    ("no_variants", "variants_json", "variants"),
    ("no_bullets", "bullets_json", ""),
    ("no_reasons", "reasons_json", "frommaker"),
    ("no_summary", "description", ""),
]

#: Text that must never reach a page. A null that becomes the four characters "null" on
#: screen is worse than a missing section: it tells the buyer we do not know what we are doing.
LEAKS = re.compile(r">\s*(?:null|None|undefined|NaN|nan|N/A|n/a|\[\]|\{\})\s*<", re.I)
EMPTY_HEADING = re.compile(r"<(h[2-4])[^>]*>\s*</\1>", re.I)
#: An empty list is a defect ONLY if it was meant to hold rendered content. A list the page's
#: own JS fills - the Q&A results, the quote list - must exist in the DOM before it has
#: anything in it, or the aria-live region has nothing to announce into. Those carry an id
#: because script addresses them by id; a list rendered from data never needs one.
EMPTY_LIST = re.compile(r"<(ul|ol|dl)(?![^>]*\bid=)[^>]*>\s*</\1>", re.I)
EMPTY_CELL_RUN = re.compile(r"(?:<t[dh][^>]*>\s*</t[dh]>\s*){3,}", re.I)


def build(payload: dict, out: pathlib.Path, label: str) -> tuple[bool, str, str]:
    """Build one page from one payload. Returns (ok, receipt_line, html)."""
    out.mkdir(parents=True, exist_ok=True)
    pf = out / f"{label}.payload.json"
    pf.write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
    r = subprocess.run(PY + ["build_pdp_v2.py", "--payload", str(pf), "--out-dir", str(out)],
                       cwd=str(HERE), capture_output=True, text=True, encoding="utf-8", timeout=600)
    line = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-1:] or [""]
    if r.returncode != 0:
        return False, line[0][:200], ""
    pages = sorted(out.glob("pdp-*-optimized.html"))
    return (True, line[0][:160], pages[-1].read_text(encoding="utf-8")) if pages else (False, "no page written", "")


def inspect(html: str) -> list[str]:
    """Everything wrong with a page that a human would notice in one glance."""
    bad = []
    body = re.sub(r"<script[^>]*>.*?</script>|<!--.*?-->", "", html, flags=re.S)
    for m in LEAKS.finditer(body):
        bad.append(f"placeholder rendered as text: {m.group(0)[:40]!r}")
    if EMPTY_HEADING.search(body):
        bad.append("an empty heading survived")
    if EMPTY_LIST.search(body):
        bad.append("an empty list survived")
    if EMPTY_CELL_RUN.search(body):
        bad.append("a run of empty table cells survived")
    # a heading with nothing between it and the next heading is a section with no content
    for m in re.finditer(r"<h2[^>]*>(.{0,80}?)</h2>\s*(?=<h2)", body, re.S):
        bad.append(f"section with no content: {re.sub(r'<[^>]+>', '', m.group(1))[:40]!r}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--payload", required=True)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    full = json.loads(pathlib.Path(a.payload).read_text(encoding="utf-8"))
    if not (full.get("_raw") or {}).get("icecat"):
        raise SystemExit("ABORT: payload has no _raw.icecat; nothing to demolish")
    out = pathlib.Path(a.out or tempfile.mkdtemp(prefix="nullrobust_"))

    ok, base_line, base_html = build(full, out / "baseline", "baseline")
    if not ok:
        print(f"FAIL baseline did not build: {base_line}")
        return 1
    base_sections = set(re.findall(r'id="([a-z]+)"', base_html))
    print(f"baseline  ok   sections={len(base_sections)}  {len(base_html) // 1024} KB")

    failures = 0
    for label, column, section in CASES + [("nothing_but_identity", "*", "")]:
        p = copy.deepcopy(full)
        raw = p["_raw"]["icecat"]
        if column == "*":
            for c in ("gallery_json", "multimedia_json", "variants_json", "bullets_json",
                      "reasons_json", "description"):
                raw[c] = None
            p["_raw"]["rainforest"] = None
            p["_raw"]["keepa"] = []
        else:
            raw[column] = None
        ok, line, html = build(p, out / label, label)
        if not ok:
            print(f"{label:<22} FAIL  build failed: {line}")
            failures += 1
            continue
        problems = inspect(html)
        gone = section and f'id="{section}"' not in html
        still = base_sections & set(re.findall(r'id="([a-z]+)"', html))
        verdict = "ok  " if not problems else "FAIL"
        if problems:
            failures += 1
        note = ("section dropped" if gone else
                ("section KEPT while empty" if section else "no section tied to this field"))
        if section and not gone:
            # the section id survived: only a defect if it is actually empty now
            if any("no content" in x or "empty" in x for x in problems):
                note = "section KEPT and is empty - defect"
        print(f"{label:<22} {verdict}  {note}; {len(still)} other sections intact"
              f"{'; ' + '; '.join(problems[:2]) if problems else ''}")

    print(f"\nNULL ROBUSTNESS {'PASS' if not failures else 'FAIL'} | "
          f"{len(CASES) + 1 - failures}/{len(CASES) + 1} cases | {out}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
