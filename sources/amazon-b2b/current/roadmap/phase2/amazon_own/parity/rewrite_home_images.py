"""WP-N Wave 4: rewrite homepage <img> tags to responsive, locally-served markup.

Delivery-only. Same images, same order, same sections, same enrichment — only the
bytes on the wire change. Verified afterwards by asserting the image COUNT and the
per-class distribution are unchanged.

Emits, per image:
  * width/height  -> intrinsic ratio, which is what actually kills CLS
  * srcset (WebP) -> browser picks the variant matching the rendered size
  * src (JPEG)    -> fallback for any client without srcset
  * sizes         -> per component class, from MEASURED rendered widths
  * loading/decoding/fetchpriority -> eager for above-the-fold, lazy below

DECISION (logged): plain <img srcset> rather than <picture><source type=webp>.
A <picture> element introduces an extra inline layout box between the styled
wrapper (.ct__imgwrap etc.) and the styled image, and the homepage CSS styles both.
Plain <img> keeps the box tree byte-identical. The cost is Safari < 14, which
supports srcset but not WebP and would therefore take the JPEG `src` -- correct,
just not optimal, for a fraction of a percent of traffic.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parents[4]
MANIFEST = REPO / "roadmap/phase2/homepage_build/assets/home-image-manifest.json"
HOME_PHP = REPO / "roadmap/phase2/homepage_build/amazon-home.php"
GENERATOR = REPO / "roadmap/phase2/homepage_build/generate_homepage.py"
BASE = "/wp-content/uploads/ff-home"

# `sizes` per component class, taken from widths MEASURED on the clone at 1920
# and 375 -- not guessed. Telling the browser the truth here is what lets it pick
# a 160px variant instead of the largest one.
SIZES = {
    "bcard__img": "48px",
    "tile__img": "(max-width:600px) 130px, 160px",
    "mini__img": "140px",
    "ct__img": "(max-width:600px) 140px, 174px",
}
DEFAULT_SIZES = "180px"
# Images this far into document order are treated as above-the-fold.
EAGER_COUNT = 8

IMG_RE = re.compile(r'<img\b[^>]*>', re.I)


def attr(tag: str, name: str) -> str | None:
    m = re.search(rf'{name}="([^"]*)"', tag, re.I)
    return m.group(1) if m else None


def build_tag(old: str, rec: dict, index: int) -> str:
    cls = attr(old, "class") or ""
    alt = attr(old, "alt") or ""
    onerr = re.search(r'onerror="[^"]*"', old, re.I)
    first_cls = cls.split()[0] if cls.split() else ""
    sizes = SIZES.get(first_cls, DEFAULT_SIZES)

    variants = rec["variants"]
    srcset = ", ".join(f'{BASE}/{v["file"]} {v["w"]}w' for v in variants)
    fb = rec["fallback"]
    # width/height carry the INTRINSIC ratio of the delivered image so the browser
    # reserves the right box before bytes arrive.
    w, h = fb["w"], fb["h"]

    eager = index < EAGER_COUNT
    load = 'loading="eager" fetchpriority="high"' if index == 0 else (
        'loading="eager"' if eager else 'loading="lazy"')

    parts = [
        f'<img class="{cls}"',
        f'width="{w}" height="{h}"',
        load,
        'decoding="async"',
        f'src="{BASE}/{fb["file"]}"',
        f'srcset="{srcset}"',
        f'sizes="{sizes}"',
        f'alt="{alt}"',
    ]
    if onerr:
        parts.append(onerr.group(0))
    return " ".join(parts) + ">"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_url = {r["url"]: r for r in man["images"]}

    html = HOME_PHP.read_text(encoding="utf-8")
    before_tags = IMG_RE.findall(html)
    before_classes = Counter(
        (attr(t, "class") or "").split()[0] if (attr(t, "class") or "").split() else "(none)"
        for t in before_tags
    )

    idx = 0
    unmapped = []

    def repl(m: re.Match) -> str:
        nonlocal idx
        tag = m.group(0)
        src = attr(tag, "src") or ""
        rec = by_url.get(src)
        if not rec or not rec.get("variants"):
            unmapped.append(src[:90])
            return tag
        out = build_tag(tag, rec, idx)
        idx += 1
        return out

    new_html = IMG_RE.sub(repl, html)
    after_tags = IMG_RE.findall(new_html)
    after_classes = Counter(
        (attr(t, "class") or "").split()[0] if (attr(t, "class") or "").split() else "(none)"
        for t in after_tags
    )

    # ---- enrichment-preservation assertions ------------------------------
    problems = []
    if len(before_tags) != len(after_tags):
        problems.append(f"image COUNT changed {len(before_tags)} -> {len(after_tags)}")
    if before_classes != after_classes:
        problems.append(f"class distribution changed {before_classes} -> {after_classes}")
    remote_left = len(re.findall(r'<img[^>]+src="https?://', new_html))
    local_now = len(re.findall(rf'<img[^>]+src="{re.escape(BASE)}/', new_html))

    print(f"images: {len(before_tags)} -> {len(after_tags)}")
    print(f"class distribution: {dict(before_classes)}")
    print(f"rewritten to local: {local_now}   still remote: {remote_left}   unmapped: {len(unmapped)}")
    print(f"srcset present: {new_html.count('srcset=')}   width= present: {new_html.count('width=')}")
    print(f"eager: {new_html.count('loading=\"eager\"')}   lazy: {new_html.count('loading=\"lazy\"')}"
          f"   fetchpriority=high: {new_html.count('fetchpriority=\"high\"')}")
    if unmapped:
        for u in unmapped[:5]:
            print("   UNMAPPED", u)
    if problems:
        for p in problems:
            print("  ENRICHMENT PROBLEM:", p)
        raise SystemExit("ABORT: enrichment content would change; refusing to write")

    if args.apply:
        HOME_PHP.write_text(new_html, encoding="utf-8")
        print(f"\nwrote {HOME_PHP.relative_to(REPO)}")
    else:
        print("\n(dry run — pass --apply to write)")


if __name__ == "__main__":
    main()
