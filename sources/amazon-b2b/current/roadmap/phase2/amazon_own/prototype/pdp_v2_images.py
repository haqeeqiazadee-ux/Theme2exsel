#!/usr/bin/env python
"""Gallery image pipeline for PDP v2.

Phase 1 - fetch originals. Source of truth is the Media-360 capture in Google Drive
(the founder's Drive Index Ledger maps each Icecat gallery hash to a Drive file id).
Uses the same OAuth token lane as usb_to_gdrive_backup/build_drive_index.py; per-file
fallback to the Icecat CDN with a Referer (the CDN gates bare requests). Bytes go to
disk, never through the model context.

Phase 2 - optimise. The originals are 0.7-3.2 MB JPEGs (15 MB per page view when
hotlinked). Each becomes WebP + JPEG at 1600/800/400 px plus a 112 px thumb, with
recorded dimensions so the page can reserve space (CLS 0) and pick sizes by viewport.

Usage: pdp_v2_images.py --ean 0196337379985 --asin B0CFG1PB4P [--matches JSON]
"""
from __future__ import annotations

import argparse
import io
import json
import pathlib
import re
import sqlite3
import sys
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
P2 = ROOT / "reports" / "roadmap" / "phase2"
BACKUP = pathlib.Path(r"C:\Users\PC\skill-webhook\usb_to_gdrive_backup")
DRIVE_INDEX = BACKUP / "drive_index"
SIZES = (1600, 800, 400)
THUMB = 112


def gallery_urls(ean: str, asin: str) -> list[str]:
    con = sqlite3.connect(f"file:{(P2 / 'icecat_rich_cache.sqlite').as_posix()}?mode=ro", uri=True)
    r = con.execute("SELECT gallery_json FROM icecat_rich WHERE ean=? OR matched_ean=? OR asin=? "
                    "ORDER BY spec_count DESC LIMIT 1", (ean, ean, asin)).fetchone()
    con.close()
    return [u for u in (json.loads(r[0]) if r and r[0] else []) if isinstance(u, str)]


def drive_matches(asin: str, urls: list[str]) -> dict[str, dict]:
    """hash -> {id, name, size} from the offline Drive index (no network)."""
    dbs = sorted(DRIVE_INDEX.glob("drive_index_*.sqlite3"))
    if not dbs:
        return {}
    con = sqlite3.connect(f"file:{dbs[-1].as_posix()}?mode=ro", uri=True)
    rows = con.execute("SELECT id, name, size_bytes FROM drive_index WHERE path LIKE ? AND name LIKE 'img_%'",
                       (f"%/05_Media/{asin}/%",)).fetchall()
    con.close()
    want = {m.group(1) for u in urls for m in [re.search(r"/([0-9a-f]{32,40})\.(?:jpg|png)$", u)] if m}
    out = {}
    for fid, name, size in rows:
        m = re.search(r"_([0-9a-f]{32,40})\.(?:jpg|png|jp)$", name)
        if m and m.group(1) in want:
            out[m.group(1)] = {"id": fid, "name": name, "size": size}
    return out


def drive_service():
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:
        print(f"  drive lane unavailable: {exc}")
        return None
    tok = BACKUP / "token.json"
    if not tok.exists():
        print("  drive lane unavailable: no token.json")
        return None
    creds = Credentials.from_authorized_user_file(str(tok))
    if creds.expired and creds.refresh_token:
        from google.auth.transport.requests import Request
        try:
            creds.refresh(Request())
        except Exception as exc:  # noqa: BLE001 - a dead token (invalid_grant, 2026-10-09) must not abort the
            # stage: the per-file CDN fallback below is the documented second source
            print(f"  drive lane unavailable: token refresh failed ({type(exc).__name__}); using the Icecat CDN")
            return None
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def fetch_drive(svc, file_id: str, dest: pathlib.Path) -> bool:
    from googleapiclient.http import MediaIoBaseDownload
    try:
        req = svc.files().get_media(fileId=file_id)
        with dest.open("wb") as fh:
            dl = MediaIoBaseDownload(fh, req, chunksize=4 * 1024 * 1024)
            done = False
            while not done:
                _status, done = dl.next_chunk()
        return dest.stat().st_size > 1000
    except Exception as exc:  # noqa: BLE001
        print(f"  drive download failed {file_id}: {type(exc).__name__}: {str(exc)[:80]}")
        dest.unlink(missing_ok=True)
        return False


def fetch_cdn(url: str, dest: pathlib.Path) -> bool:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8", "Referer": "https://icecat.biz/",
        "Accept-Language": "en-GB,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            dest.write_bytes(r.read())
        return dest.stat().st_size > 1000
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
        print(f"  cdn fetch failed: {exc} {url[-50:]}")
        return False


def optimise(src: pathlib.Path, stem: str, out: pathlib.Path) -> dict:
    from PIL import Image, ImageOps
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[-1])
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")
        ow, oh = im.size
        variants = {}
        for w in SIZES:
            if ow < w and w != SIZES[-1]:
                continue                      # never upscale; keep the smallest rung
            t = im.copy()
            t.thumbnail((w, w), Image.LANCZOS)
            vw, vh = t.size
            t.save(out / f"{stem}-{w}.webp", "WEBP", quality=82, method=6)
            t.save(out / f"{stem}-{w}.jpg", "JPEG", quality=84, optimize=True, progressive=True)
            variants[str(w)] = {"w": vw, "h": vh,
                                "webp": f"{stem}-{w}.webp", "jpg": f"{stem}-{w}.jpg",
                                "webp_bytes": (out / f"{stem}-{w}.webp").stat().st_size,
                                "jpg_bytes": (out / f"{stem}-{w}.jpg").stat().st_size}
        th = im.copy()
        th.thumbnail((THUMB, THUMB), Image.LANCZOS)
        th.save(out / f"{stem}-thumb.webp", "WEBP", quality=80, method=6)
        return {"orig_w": ow, "orig_h": oh, "orig_bytes": src.stat().st_size,
                "thumb": f"{stem}-thumb.webp", "thumb_bytes": (out / f"{stem}-thumb.webp").stat().st_size,
                "variants": variants}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ean", required=True)
    ap.add_argument("--asin", required=True)
    a = ap.parse_args()
    urls = gallery_urls(a.ean, a.asin)
    if not urls:
        raise SystemExit("ABORT: no gallery for this product")
    matches = drive_matches(a.asin, urls)
    src_dir = HERE / "assets" / "src" / a.ean
    out_dir = HERE / "assets" / a.ean
    src_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"gallery {len(urls)} urls | drive matches {len(matches)}")

    svc = drive_service()
    manifest = {"ean": a.ean, "asin": a.asin, "images": [], "sources": {"drive": 0, "cdn": 0, "cached": 0, "failed": 0}}
    for i, url in enumerate(urls, 1):
        h = (re.search(r"/([0-9a-f]{32,40})\.(?:jpg|png)$", url) or [None, f"img{i}"])[1]
        src = src_dir / f"{h}.jpg"
        how = ""
        if src.exists() and src.stat().st_size > 1000:
            how = "cached"
        elif svc and h in matches and fetch_drive(svc, matches[h]["id"], src):
            how = "drive"
        elif fetch_cdn(url, src):
            how = "cdn"
        else:
            manifest["sources"]["failed"] += 1
            print(f"  [{i:02d}] FAILED {h[:12]}")
            continue
        manifest["sources"][how] += 1
        try:
            info = optimise(src, f"img-{i:02d}", out_dir)
        except Exception as exc:  # noqa: BLE001
            manifest["sources"]["failed"] += 1
            print(f"  [{i:02d}] optimise failed: {type(exc).__name__}: {exc}")
            continue
        info.update({"i": i, "hash": h, "source": how, "icecat_url": url,
                     "drive_id": matches.get(h, {}).get("id")})
        manifest["images"].append(info)
        big = info["variants"].get("1600") or info["variants"].get("800") or {}
        print(f"  [{i:02d}] {how:6s} {info['orig_w']}x{info['orig_h']} {info['orig_bytes'] // 1024:5d} KB -> "
              f"1600w webp {big.get('webp_bytes', 0) // 1024} KB / jpg {big.get('jpg_bytes', 0) // 1024} KB, thumb {info['thumb_bytes'] // 1024} KB")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    tot_orig = sum(x["orig_bytes"] for x in manifest["images"])
    tot_hero = sum((x["variants"].get("1600") or x["variants"].get("800") or {}).get("webp_bytes", 0) for x in manifest["images"])
    tot_th = sum(x["thumb_bytes"] for x in manifest["images"])
    print(f"manifest: {len(manifest['images'])} images | originals {tot_orig / 1e6:.1f} MB -> "
          f"all 1600w webp {tot_hero / 1e6:.2f} MB, thumbs {tot_th / 1024:.0f} KB | sources {manifest['sources']}")
    return 0 if manifest["images"] else 1


if __name__ == "__main__":
    sys.exit(main())
