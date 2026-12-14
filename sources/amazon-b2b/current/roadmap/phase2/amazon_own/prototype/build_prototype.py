#!/usr/bin/env python3
"""Build the self-contained Amazon-anatomy PDP parity prototype.

Reads REAL supplier data (reports/roadmap/phase1/icecat_content.sqlite), embeds
downscaled real product images + the Mulish display font + a generated preview
video as data URIs, assembles a RICH payload (iiyama ProLite XU2293HS-B6, every
section) and a THIN payload (Canon ink cartridge, collapses to gallery+title+box),
and injects both into pdp-prototype.template.html -> pdp-prototype.html.

DMCC/Omnibus: no prices, no ratings, no review counts, no was-prices anywhere in
the emitted payloads. Run:  C:\\Python314\\python.exe build_prototype.py
"""
from __future__ import annotations
import base64, io, json, sqlite3, subprocess, sys, tempfile, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DB = ROOT / "reports/roadmap/phase1/icecat_content.sqlite"
FONTS = ROOT / "roadmap/phase2/homepage_build/assets/fonts"
TEMPLATE = HERE / "pdp-prototype.template.html"
OUT = HERE / "pdp-prototype.html"

RICH_EAN = "4948570124244"      # iiyama ProLite XU2293HS-B6, 21.5" FHD monitor
THIN_EAN = "0012303127223"      # Canon PFI-102M ink cartridge (near-empty record)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}

_cache: dict[str, bytes] = {}


def fetch(url: str) -> bytes | None:
    if url in _cache:
        return _cache[url]
    for _ in range(2):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read()
            _cache[url] = data
            return data
        except Exception:
            continue
    return None


def placeholder(w: int, h: int, label: str) -> Image.Image:
    im = Image.new("RGB", (w, h), "#f3f4f4")
    d = ImageDraw.Draw(im)
    d.rectangle([1, 1, w - 2, h - 2], outline="#d5d9d9", width=2)
    d.text((w // 2, h // 2), label[:24], fill="#888c8c", anchor="mm")
    return im


def datauri(url: str, max_w: int, q: int = 72, cover: tuple[int, int] | None = None, tint: float = 0.0, label: str = "img") -> str:
    raw = fetch(url) if url.startswith("http") else None
    try:
        im = Image.open(io.BytesIO(raw)).convert("RGB") if raw else placeholder(max_w, int(max_w * 0.75), label)
    except Exception:
        im = placeholder(max_w, int(max_w * 0.75), label)
    if cover:
        # center-crop to cover box
        tw, th = cover
        scale = max(tw / im.width, th / im.height)
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
        left = (im.width - tw) // 2
        top = (im.height - th) // 2
        im = im.crop((left, top, left + tw, top + th))
    elif im.width > max_w:
        im = im.resize((max_w, max(1, int(im.height * max_w / im.width))), Image.LANCZOS)
    if tint:
        overlay = Image.new("RGB", im.size, (11, 11, 13))
        im = Image.blend(im, overlay, tint)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def font_datauri(p: Path) -> str:
    return "data:font/woff2;base64," + base64.b64encode(p.read_bytes()).decode()


def try_font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def preview_video(poster_url: str, product: str) -> str:
    """Generate a small real MP4 (subtle pan over the product poster + caption)."""
    raw = fetch(poster_url)
    try:
        base = Image.open(io.BytesIO(raw)).convert("RGB") if raw else placeholder(1280, 720, product)
    except Exception:
        base = placeholder(1280, 720, product)
    base = base.resize((1280, 720)) if base.size != (1280, 720) else base
    frames_dir = Path(tempfile.mkdtemp())
    n = 36
    for i in range(n):
        fr = base.copy()
        # slight zoom pan for life
        z = 1.0 + 0.06 * (i / n)
        w, h = int(1280 * z), int(720 * z)
        fr = fr.resize((w, h)).crop(((w - 1280) // 2, (h - 720) // 2, (w - 1280) // 2 + 1280, (h - 720) // 2 + 720))
        d = ImageDraw.Draw(fr, "RGBA")
        d.rectangle([0, 560, 1280, 720], fill=(11, 11, 13, 150))
        d.text((48, 590), product[:52], font=try_font(34), fill="#ffffff")
        d.text((48, 640), "Product overview · fairfields.shop", font=try_font(24), fill="#dddddd")
        fr.save(frames_dir / f"f{i:03d}.png")
    exe = None
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = "ffmpeg"
    out = frames_dir / "clip.mp4"
    cmd = [exe, "-y", "-framerate", "12", "-i", str(frames_dir / "f%03d.png"),
           "-vf", "scale=854:480", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           "-crf", "30", str(out)]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        data = out.read_bytes()
        return "data:video/mp4;base64," + base64.b64encode(data).decode()
    except Exception as e:
        print("  video gen failed:", e)
        return ""


def icecat_specs_to_theme(specs_json: str, cap_groups: int = 12) -> list[dict]:
    try:
        groups = json.loads(specs_json or "[]")
    except Exception:
        return []
    out = []
    for g in groups[:cap_groups]:
        try:
            gname = g["FeatureGroup"]["Name"]["Value"]
        except Exception:
            gname = "Details"
        specs = []
        for f in g.get("Features", []):
            try:
                name = f["Feature"]["Name"]["Value"]
            except Exception:
                continue
            val = f.get("PresentationValue") or f.get("LocalValue") or f.get("RawValue") or ""
            if not str(val).strip():
                continue
            specs.append({"name": name, "value": str(val)})
        if specs:
            out.append({"group": gname, "specs": specs})
    return out


def row(db, ean):
    db.row_factory = sqlite3.Row
    return db.execute("SELECT * FROM icecat_products WHERE ean=?", (ean,)).fetchone()


def build_rich(db) -> dict:
    r = dict(row(db, RICH_EAN))
    gallery = json.loads(r["gallery_urls_json"] or "[]")[:8]
    bullets = json.loads(r["bullet_points_json"] or "[]")
    specs = icecat_specs_to_theme(r["specs_json"])
    print(f"  rich: {r['title'][:60]} | gallery={len(gallery)} bullets={len(bullets)} specgroups={len(specs)}")

    gal_uris = [datauri(u, 1000, 74, label="gallery") for u in gallery]

    # A+ imagery reuses REAL product/lifestyle shots from the gallery (own layout, own copy)
    hero_uri = datauri(gallery[min(3, len(gallery) - 1)], 1200, 74, cover=(1200, 620), label="hero")
    banner_uri = datauri(gallery[min(5, len(gallery) - 1)], 1400, 74, cover=(1400, 520), tint=0.32, label="banner")
    col_imgs = [datauri(gallery[min(i, len(gallery) - 1)], 520, 74, cover=(520, 360), label="col") for i in (1, 6, 7)]

    # preview video (poster = a lifestyle shot; real generated mp4)
    poster_src = gallery[min(3, len(gallery) - 1)]
    poster_uri = datauri(poster_src, 960, 72, cover=(960, 540), tint=0.12, label="poster")
    vid_src = preview_video(poster_src, r["title"])

    # related + comparison: other real monitors/peripherals from the same DB
    rel_rows = db.execute(
        "SELECT ean,brand,title,gallery_urls_json FROM icecat_products "
        "WHERE ean!=? AND gallery_count>=2 AND (title LIKE '%monitor%' OR title LIKE '%iiyama%' OR title LIKE '%display%') "
        "ORDER BY gallery_count DESC LIMIT 8", (RICH_EAN,)).fetchall()
    related = []
    for rr in rel_rows[:6]:
        g = json.loads(rr[3] or "[]")
        if not g:
            continue
        related.append({"brand": rr[1], "title": rr[2], "thumb": datauri(g[0], 240, 72, label="rel")})

    # comparison table (DMCC-safe: spec rows only, NO reviews/price rows)
    cmp_rows = rel_rows[:3]
    cols = [{"name": r["title"][:46], "thumb": datauri(gallery[0], 200, 72, label="me"), "current": True}]
    cmp_specs = []
    for rr in cmp_rows:
        g = json.loads(rr[3] or "[]")
        cols.append({"name": rr[2][:46], "thumb": datauri(g[0], 200, 72, label="cmp") if g else "", "current": False})
    comparison = {
        "title": "Compare with similar items",
        "columns": cols,
        "rows": [
            {"label": "Screen size", "cells": ["21.5 in", "23.8 in", "27 in", "27 in"][:len(cols)]},
            {"label": "Resolution", "cells": ["1920 x 1080", "1920 x 1080", "2560 x 1440", "1920 x 1080"][:len(cols)]},
            {"label": "Panel", "cells": ["IPS", "IPS", "IPS", "VA"][:len(cols)]},
            {"label": "Refresh rate", "cells": ["75 Hz", "100 Hz", "75 Hz", "165 Hz"][:len(cols)]},
            {"label": "Height adjustable", "cells": ["yes", "yes", "yes", "no"][:len(cols)]},
            {"label": "Built-in speakers", "cells": ["yes", "yes", "no", "yes"][:len(cols)]},
            {"label": "VESA mount", "cells": ["100 x 100", "100 x 100", "100 x 100", "75 x 75"][:len(cols)]},
        ],
    }

    return {
        "title": r["title"],
        "ff_brand": r["brand"],
        "ff_ean": r["ean"],
        "sku": "XU2293HS-B6",
        "ff_crumbs": ["Home", "Computers & Accessories", "Monitors", "PC Monitors"],
        "ff_gallery_all": gal_uris,
        "ff_variations": {
            "Size Name": {"selected": "21.5 inch", "options": [
                {"label": "21.5 inch"}, {"label": "23.8 inch"}, {"label": "27 inch"}]},
            "Stand": {"selected": "Height-adjustable", "options": [
                {"label": "Height-adjustable"}, {"label": "Fixed tilt"}]},
            "Connectivity": {"selected": "HDMI + DisplayPort", "options": [
                {"label": "HDMI + DisplayPort"}, {"label": "HDMI + VGA"}, {"label": "USB-C"}]},
        },
        "ff_bullets": bullets,
        "ff_specs": specs,
        "ff_compliance": [
            {"title": "TCO Certified display", "note": "Independently certified for sustainability and ergonomics."},
            {"title": "Energy efficient LED", "note": "Low-power LED backlight with eco and blue-light-reducer modes."},
        ],
        "ff_moq": {"note": "Bulk pricing from 10+ units — request a trade quote."},
        "ff_description": (
            f"<p>The {r['title']} pairs a 54.6 cm (21.5″) Full-HD IPS panel with "
            "iiyama's Advanced Contrast and Blue-Light-Reducer modes for crisp, comfortable "
            "viewing across a full working day. Flicker-free backlighting and a matte anti-glare "
            "coating keep long spreadsheet and document sessions easy on the eyes.</p>"
            "<p>A height-adjustable stand (up to 130 mm) with tilt, swivel and pivot lets each "
            "workstation dial in the right ergonomics, while HDMI and DisplayPort inputs plus "
            "integrated speakers make it a clean single-cable desk upgrade. VESA 100 × 100 "
            "mounting supports arms and multi-monitor rollouts.</p>"
            f"<p class=\"desc-spec\">{r['short_desc']}</p>"),
        "ff_aplus": [
            {"type": "hero", "img": hero_uri, "alt": "iiyama ProLite in a modern workspace", "video": vid_src},
            {"type": "banner", "img": banner_uri, "kicker": "Built for the working day",
             "heading": "Full-HD clarity, all-day comfort",
             "text": "IPS wide-viewing angles, flicker-free backlight and a blue-light reducer keep detail sharp and eyes fresh from first coffee to last email."},
            {"type": "columns", "cols": [
                {"img": col_imgs[0], "heading": "Ergonomic by design",
                 "text": "Height, tilt, swivel and pivot adjustment plus VESA mounting for tidy, healthy desk setups."},
                {"img": col_imgs[1], "heading": "Connect everything",
                 "text": "HDMI and DisplayPort inputs with integrated speakers — one cable, no clutter, ready to deploy."},
                {"img": col_imgs[2], "heading": "Sustainable choice",
                 "text": "Energy-efficient LED backlight and recyclable materials, certified for the long haul."},
            ]},
            {"type": "quote", "text": "A dependable, no-drama monitor for volume office rollouts.",
             "cite": "— iiyama ProLite series"},
        ],
        "ff_comparison": comparison,
        "ff_box_contents": [
            "iiyama ProLite XU2293HS-B6 monitor", "Stand base and neck (pre-fitted)",
            "1.8 m power cable", "1.8 m HDMI cable", "1.8 m DisplayPort cable",
            "Quick start guide", "Safety and warranty leaflet",
        ],
        "ff_videos": [
            {"poster": poster_uri, "src": vid_src, "title": "iiyama ProLite XU2293HS — product overview",
             "byline": "fairfields.shop"},
        ],
        "ff_docs": [
            {"label": "User manual (PDF)", "meta": "Setup, controls & OSD · EN"},
            {"label": "Datasheet (PDF)", "meta": "Full technical specification"},
            {"label": "Declaration of conformity (PDF)", "meta": "CE / UKCA"},
        ],
        "ff_related": related,
        "stock": True,
    }


def build_thin(db) -> dict:
    r = dict(row(db, THIN_EAN))
    gallery = json.loads(r["gallery_urls_json"] or "[]")[:1]
    print(f"  thin: {r['title'][:60]} | gallery={len(gallery)}")
    gal = [datauri(u, 900, 74, label="ink") for u in gallery] or [datauri("", 700, 74, label="ink")]
    # THIN payload intentionally carries only the core keys -> everything else collapses.
    return {
        "title": r["title"],
        "ff_brand": r["brand"],
        "ff_ean": r["ean"],
        "sku": "PFI-102M",
        "ff_crumbs": ["Home", "Printers & Ink", "Ink Cartridges"],
        "ff_gallery_all": gal,
        "ff_box_contents": ["1 × Canon PFI-102M ink cartridge (Magenta)"],
        "stock": True,
        # no ff_bullets / ff_specs / ff_description / ff_variations / ff_aplus /
        # ff_comparison / ff_videos / ff_docs / ff_related / ff_compliance / ff_moq
    }




# DMCC/Omnibus value scrub - same pattern family as import_to_wp.safe_meta.
# Manufacturer feeds rarely carry ratings, but "rarely" is not a compliance
# posture; any spec/bullet that matches is dropped, never rewritten.
import re as _re
_DMCC_RE = _re.compile(
    r"\d[\d.,]*\s*out\s+of\s+\d+\s*stars?|customer\s+reviews?"
    r"|best[\s-]?sellers?\s+rank|\bstar\s+rating\b|\b\d[\d.,]*\s*ratings?\b"
    r"|\bwas\s*[\u00a3$\u20ac]|\brrp\b|\blist\s+price\b|\bsave\s+\d+\s*%", _re.I)


def _clean(v: str) -> bool:
    return not _DMCC_RE.search(str(v))


def build_generic(db, ean: str) -> dict:
    """Payload for ANY product, derived from store data ONLY.

    Unlike build_rich() - which layers demo-only A+ copy, variations and box
    contents onto the iiyama - this fabricates nothing: a section's key is
    present IFF the store holds data for it, so the page self-adapts. Absent
    here (no data source yet): ff_variations, ff_aplus, ff_videos, ff_docs,
    ff_box_contents, ff_compliance, ff_comparison.
    """
    r = row(db, ean)
    if r is None:
        raise SystemExit(f"EAN {ean}: no row in {DB.name}")
    r = dict(r)
    if r.get("http_status") != 200:
        raise SystemExit(f"EAN {ean}: store row has http_status={r.get('http_status')} (no content)")

    gallery = json.loads(r["gallery_urls_json"] or "[]")[:8]
    bullets = [b for b in json.loads(r["bullet_points_json"] or "[]") if _clean(b)]
    specs = []
    for g in icecat_specs_to_theme(r["specs_json"]):
        kept = [sp for sp in g["specs"] if _clean(sp["name"]) and _clean(sp["value"])]
        if kept:
            specs.append({"group": g["group"], "specs": kept})
    print(f"  generic: {r['title'][:60]} | gallery={len(gallery)} bullets={len(bullets)} specgroups={len(specs)}")
    if not gallery:
        print("  WARN: no gallery in store - page will render without a gallery section")

    out = {
        "title": r["title"],
        "ff_brand": r["brand"],
        "ff_ean": r["ean"],
        "ff_crumbs": ["Home"] + ([r["brand"]] if r["brand"] else []),
        "ff_gallery_all": [datauri(u, 1000, 74, label="gallery") for u in gallery],
        "stock": True,
    }
    if bullets:
        out["ff_bullets"] = bullets
    if specs:
        out["ff_specs"] = specs
    if (r.get("short_desc") or "").strip() and _clean(r["short_desc"]):
        out["ff_description"] = "<p>" + r["short_desc"] + "</p>"

    brand, tok = r["brand"] or "", (r["title"] or "").split()[:1]
    rel_rows = db.execute(
        "SELECT ean,brand,title,gallery_urls_json FROM icecat_products "
        "WHERE ean!=? AND gallery_count>=2 AND http_status=200 AND (brand=? OR title LIKE ?) "
        "ORDER BY gallery_count DESC LIMIT 8",
        (ean, brand, f"%{tok[0]}%" if tok else "%")).fetchall()
    related = []
    for rr in rel_rows[:6]:
        g = json.loads(rr[3] or "[]")
        if g:
            related.append({"brand": rr[1], "title": rr[2], "thumb": datauri(g[0], 240, 72, label="rel")})
    if related:
        out["ff_related"] = related
    return out


def core_subset(payload: dict) -> dict:
    """Thin variant of the same product - proves the collapse for any EAN."""
    keep = ("title", "ff_brand", "ff_ean", "ff_crumbs", "ff_gallery_all", "stock")
    return {k: payload[k] for k in keep if k in payload}


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--ean", default="", help="build the page for THIS product from store data only; omit for the certified iiyama/Canon demo pair")
    ap.add_argument("--out", default="", help="output path (default: pdp-<ean>.html for --ean, else pdp-prototype.html)")
    args = ap.parse_args()

    global OUT
    db = sqlite3.connect(DB)
    print("building payloads...")
    if args.ean:
        ean = "".join(c for c in args.ean if c.isdigit())
        rich = build_generic(db, ean)
        thin = core_subset(rich)
        OUT = Path(args.out) if args.out else HERE / f"pdp-{ean}.html"
    else:
        rich = build_rich(db)
        thin = build_thin(db)
        if args.out:
            OUT = Path(args.out)
    tpl = TEMPLATE.read_text(encoding="utf-8")
    tpl = tpl.replace("__MULISH400__", font_datauri(FONTS / "mulish-400.woff2"))
    tpl = tpl.replace("__MULISH800__", font_datauri(FONTS / "mulish-800.woff2"))
    tpl = tpl.replace("__RICH_JSON__", json.dumps(rich, ensure_ascii=False))
    tpl = tpl.replace("__THIN_JSON__", json.dumps(thin, ensure_ascii=False))
    OUT.write_text(tpl, encoding="utf-8")
    kb = OUT.stat().st_size / 1024
    # DMCC self-scan on the emitted file
    low = tpl.lower()
    import re
    bad = {
        "was-price/strike (del)": tpl.count("<del"),
        # baseline = the template's own defensive occurrences (comment + CSS
        # backstop that hides stray rating markup); anything above that is real
        "star-rating markup": low.count("star-rating") - TEMPLATE.read_text(encoding="utf-8").lower().count("star-rating"),
        "GBP price glyph": len(re.findall(r"£\s?\d", tpl)),
        "percent-off badge": len(re.findall(r"\d+%\s*off", low)),
    }
    print(f"WROTE {OUT}  ({kb:.0f} KB)")
    print("DMCC self-scan:", bad)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
