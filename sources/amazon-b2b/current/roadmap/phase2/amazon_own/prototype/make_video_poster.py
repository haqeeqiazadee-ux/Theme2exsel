"""Build a 16:9 poster frame for the product video.

The manufacturer's poster is a 75x75 square thumbnail. Dropped into a 16:9 player it is
either letterboxed or stretched - that is the "frame border" the founder saw. The video
itself is a clean 1920x1080 (checked by parsing the MP4's tkhd box), so the fix is a poster
that matches: our own hero photograph, centred on the page's own background, at 1920x1080.

Nothing is invented - the poster is the product's own first gallery image, the same one
the page already shows, so the frame the buyer sees before pressing play IS the product.

Usage:  python -X utf8 make_video_poster.py [--ean 0196337379985]
"""
import argparse
import pathlib
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
BG = (255, 255, 255)            # --ground in pdp_v2_styles.css
W, H = 1920, 1080


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ean", default="0196337379985")
    a = ap.parse_args()
    src_dir = HERE / "assets" / a.ean
    hero = src_dir / "img-01-1600.jpg"
    if not hero.exists():
        sys.exit(f"ABORT: hero image not found: {hero}")

    im = Image.open(hero).convert("RGB")
    canvas = Image.new("RGB", (W, H), BG)
    # fit the product inside 86% of the frame height, centred - never cropped, never stretched
    target_h = int(H * 0.86)
    scale = target_h / im.height
    im = im.resize((max(1, int(im.width * scale)), target_h), Image.LANCZOS)
    canvas.paste(im, ((W - im.width) // 2, (H - im.height) // 2))

    out_webp = src_dir / "video-poster-1920.webp"
    out_jpg = src_dir / "video-poster-1920.jpg"
    canvas.save(out_webp, "WEBP", quality=82, method=6)
    canvas.save(out_jpg, "JPEG", quality=84, optimize=True, progressive=True)
    print(f"poster {W}x{H} from {hero.name} | webp {out_webp.stat().st_size // 1024} KB | "
          f"jpg {out_jpg.stat().st_size // 1024} KB -> {out_webp.parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
