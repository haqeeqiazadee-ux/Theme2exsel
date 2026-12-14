"""WP-N Wave 4: localise + right-size the homepage's hot-linked images.

Founder directive: "highest level of data enrichment and quickest page loading" —
enrichment must NOT be reduced to gain speed. This changes DELIVERY ONLY. Every
image on the page stays the same image; it is simply served from our own host at
a size appropriate to how it is actually rendered.

Measured problem
----------------
103 <img> tags / 57 unique URLs, hot-linked from three third-party CDNs
(images.icecat.biz, static.prod.qogita.com, m.media-amazon.com). Rendered widths
are 45-174 CSS px; natural widths reach 3002 px. That is up to a 67x oversupply
and it is the whole 32.4 MB page weight (LCP 6140 ms, perf 56).

What this does
--------------
1. downloads each unique remote image ONCE into a local cache (resumable,
   skip-if-present, keyed by a stable hash of the URL);
2. generates right-sized WebP variants plus a JPEG fallback;
3. records real intrinsic dimensions so the markup can carry width/height and
   stop CLS at source;
4. writes a provenance manifest: source URL, sha256, bytes, dimensions, variants.

Idempotent and resumable: re-running skips anything already fetched and rendered.
No paid API is involved — this is bandwidth only.

Usage:
    python localise_home_images.py --plan          # inventory + byte budget, no writes
    python localise_home_images.py --fetch         # download + generate variants
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

from PIL import Image

REPO = pathlib.Path(__file__).resolve().parents[4]
HOME_PHP = REPO / "roadmap/phase2/homepage_build/amazon-home.php"
CACHE = pathlib.Path(
    r"E:\claude-codex-state\claude-temp\C--Users-PC-skill-webhook"
    r"\b1bbfbbe-296c-45b6-8504-bb5c04b1bb1e\scratchpad\ff-home-images"
)
ORIGINALS = CACHE / "originals"
VARIANTS = CACHE / "variants"
MANIFEST = REPO / "roadmap/phase2/homepage_build/assets/home-image-manifest.json"

# Rendered widths measured on the clone at 1920 and 375:
#   bcard__img 45 · tile__img 128-129 · mini__img 137-138 · ct__img 139-174
# Widest real use is 174 CSS px, so 360 covers even a 2x DPR display with room
# to spare. Anything larger is bytes the browser can never use.
WIDTHS = [160, 240, 360]
WEBP_QUALITY = 74
JPEG_QUALITY = 78

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36")


def url_key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def extract_urls() -> list[str]:
    html = HOME_PHP.read_text(encoding="utf-8")
    urls = re.findall(r'src="(https?://[^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"', html, re.I)
    return list(dict.fromkeys(urls))


def fetch_one(url: str, timeout: int = 45) -> tuple[str, bytes | None, str]:
    key = url_key(url)
    dest = ORIGINALS / f"{key}.bin"
    if dest.exists() and dest.stat().st_size > 0:
        return url, dest.read_bytes(), "cached"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            if not data:
                return url, None, "empty"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            return url, data, "fetched"
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt == 2:
                return url, None, f"failed: {type(e).__name__}"
    return url, None, "failed"


def make_variants(url: str, data: bytes) -> dict | None:
    key = url_key(url)
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception as e:  # noqa: BLE001
        return {"url": url, "key": key, "error": f"decode: {type(e).__name__}"}
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "A" in im.mode else "RGB")
    iw, ih = im.size
    VARIANTS.mkdir(parents=True, exist_ok=True)

    out_variants = []
    for w in WIDTHS:
        if w > iw:
            # never upscale: an image smaller than the target keeps its own width
            if out_variants:
                continue
            tw, th = iw, ih
        else:
            tw = w
            th = max(1, round(ih * w / iw))
        wp = VARIANTS / f"{key}-{tw}.webp"
        if not wp.exists():
            rs = im.resize((tw, th), Image.LANCZOS)
            bg = Image.new("RGB", rs.size, (255, 255, 255))
            bg.paste(rs, mask=rs.split()[-1] if rs.mode == "RGBA" else None)
            bg.save(wp, "WEBP", quality=WEBP_QUALITY, method=6)
        out_variants.append({"w": tw, "h": th, "file": wp.name, "bytes": wp.stat().st_size})

    # one JPEG fallback at the middle width for any client without WebP
    fb_w = min(240, iw)
    fb_h = max(1, round(ih * fb_w / iw))
    jp = VARIANTS / f"{key}-{fb_w}.jpg"
    if not jp.exists():
        rs = im.resize((fb_w, fb_h), Image.LANCZOS)
        bg = Image.new("RGB", rs.size, (255, 255, 255))
        bg.paste(rs, mask=rs.split()[-1] if rs.mode == "RGBA" else None)
        bg.save(jp, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)

    return {
        "url": url, "key": key,
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "source_bytes": len(data),
        "intrinsic": {"w": iw, "h": ih},
        "variants": out_variants,
        "fallback": {"w": fb_w, "h": fb_h, "file": jp.name, "bytes": jp.stat().st_size},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    urls = extract_urls()
    print(f"unique image URLs on the homepage: {len(urls)}")
    if args.plan and not args.fetch:
        from collections import Counter
        print("hosts:", Counter(re.sub(r"^https?://([^/]+).*", r"\1", u) for u in urls).most_common())
        print(f"cache dir: {CACHE}")
        print(f"variant widths: {WIDTHS} (widest rendered use is 174 CSS px)")
        return

    ORIGINALS.mkdir(parents=True, exist_ok=True)
    fetched, results, failures = {}, [], []
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for url, data, status in ex.map(fetch_one, urls):
            if data is None:
                failures.append({"url": url, "status": status})
                print(f"  FAIL {status:24s} {url[:78]}")
            else:
                fetched[url] = data
    print(f"downloaded/cached {len(fetched)}/{len(urls)}  failures={len(failures)}")

    total_src = total_var = 0
    for url, data in fetched.items():
        rec = make_variants(url, data)
        if rec and "error" not in rec:
            results.append(rec)
            total_src += rec["source_bytes"]
            total_var += min(v["bytes"] for v in rec["variants"]) if rec["variants"] else 0
        elif rec:
            failures.append(rec)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({
        "schema": "wpn-home-image-manifest/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "purpose": "Delivery-only optimisation. Same images, same sections, same "
                   "enrichment; served from our own host at rendered size.",
        "variant_widths": WIDTHS,
        "webp_quality": WEBP_QUALITY, "jpeg_quality": JPEG_QUALITY,
        "remote_base": "wp-content/uploads/ff-home/",
        "count": len(results), "failures": failures,
        "source_bytes_total": total_src,
        "smallest_variant_bytes_total": total_var,
        "images": sorted(results, key=lambda r: r["key"]),
    }, indent=2), encoding="utf-8")

    print(f"\nsource bytes    : {total_src:,}")
    print(f"smallest variant: {total_var:,}  ({total_var / max(1,total_src):.1%} of source)")
    print(f"manifest -> {MANIFEST.relative_to(REPO)}")
    if failures:
        print(f"FAILURES: {len(failures)} (recorded in manifest)")


if __name__ == "__main__":
    main()
