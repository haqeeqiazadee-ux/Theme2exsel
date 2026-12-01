"""Screenshots of the E2E demo store with headless Chrome (same flags as the theme gate): the ThemeForest
screenshot.png (1200x900, written to theme-overrides/ so the packager ships it instead of the theme's own)
plus home / product renders at 1440 and 375 px for review. Needs the E2E site served on --base.
One receipt line."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def shot(url: str, out: Path, size: str) -> bool:
    with tempfile.TemporaryDirectory(prefix="t2x-chrome-") as prof:
        subprocess.run([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={prof}",
                        f"--screenshot={out}", f"--window-size={size}", "--virtual-time-budget=8000", url],
                       capture_output=True, timeout=180)
    return out.exists() and out.stat().st_size > 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8782")
    ap.add_argument("--product", default="/product/oakmere-stoneware-mug-350-ml-slate-grey/")
    ap.add_argument("--out", type=Path, default=Path("S:/q/t2x-envato-work/e2e/shots"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    made = {}
    for name, path, size in (("home-1440", "/", "1440,900"), ("home-375", "/", "375,812"),
                             ("product-1440", a.product, "1440,900"), ("product-375", a.product, "375,812"),
                             ("department-1440", "/product-category/kitchen-dining/", "1440,900"),
                             ("legal-1440", "/terms-and-conditions/", "1440,900"), ("screenshot", "/", "1200,900")):
        made[name] = shot(a.base + path, a.out / f"{name}.png", size)
    if made.get("screenshot"):
        over = ROOT / "theme-overrides"
        over.mkdir(exist_ok=True)
        Image.open(a.out / "screenshot.png").convert("RGB").save(over / "screenshot.png", optimize=True)
    print(json.dumps({"shots": made, "dir": str(a.out)}))


if __name__ == "__main__":
    main()
