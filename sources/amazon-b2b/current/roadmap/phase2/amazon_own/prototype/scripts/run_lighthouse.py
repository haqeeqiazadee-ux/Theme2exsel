"""Lighthouse (mobile + desktop) against a served page, bound to what it measured.

The binding is the point: the summary carries the sha256 of the HTML file that was
actually measured, so a score can never be quoted for a different build. Compare it with
the build receipt's html_sha256 before repeating any number.

    python -X utf8 scripts/run_lighthouse.py --ean 0196337379985
    python -X utf8 scripts/run_lighthouse.py --page pdp-0196337379985-optimized.html --port 8765

Serve the prototype directory first, so assets/ resolves:
    python -m http.server 8765 --bind 127.0.0.1
"""
import argparse
import hashlib
import json
import os
import pathlib
import socket
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent.parent
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ean", default="", help="find pdp-<ean>*-optimized.html in the prototype directory")
    ap.add_argument("--page", default="", help="explicit page filename, overrides --ean")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--out", default=str(HERE / "lighthouse"))
    a = ap.parse_args()

    page = a.page
    if not page:
        matches = sorted(HERE.glob(f"pdp-{a.ean}*-optimized.html")) if a.ean else sorted(HERE.glob("pdp-*-optimized.html"))
        if not matches:
            return int(bool(print(f"ABORT: no page found for ean={a.ean!r} in {HERE}")))
        page = matches[0].name
    html = HERE / page
    if not html.exists():
        return int(bool(print(f"ABORT: {html} does not exist")))

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for _ in range(60):
        try:
            with socket.create_connection(("localhost", a.port), timeout=1):
                break
        except OSError:
            time.sleep(1)
    else:
        return int(bool(print(f"ABORT: nothing serving on :{a.port}. "
                              f"Run  python -m http.server {a.port} --bind 127.0.0.1  in {HERE}")))

    url = f"http://localhost:{a.port}/{page}"
    env = dict(os.environ, CHROME_PATH=CHROME)
    summary = {"page": page, "url": url,
               "html_sha256": hashlib.sha256(html.read_bytes()).hexdigest(),
               "html_bytes": html.stat().st_size,
               "note": "this hash is the exact file measured; compare with receipt.html_sha256"}

    def ext_images(d):
        seen = {}
        for x in d["audits"]["network-requests"]["details"]["items"]:
            u = x.get("url", "")
            if x.get("resourceType") != "Image" or not u.startswith("http") or "localhost" in u or "127.0.0.1" in u:
                continue
            seen.setdefault(u.split("/")[2], []).append(x.get("statusCode"))
        return seen

    for preset in ("mobile", "desktop"):
        js = out / f"lh_{preset}.json"
        cmd = ["npx", "--yes", "lighthouse@12", url, "--output=json", f"--output-path={js}", "--quiet",
               "--chrome-flags=--headless=new --no-sandbox --disable-gpu",
               "--only-categories=performance,accessibility,best-practices,seo"]
        if preset == "desktop":
            cmd.append("--preset=desktop")
        t0 = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, shell=True, timeout=600)
        if not js.exists():
            summary[preset] = {"error": (r.stderr or r.stdout)[-800:]}
            continue
        d = json.loads(js.read_text(encoding="utf-8"))
        aud = d["audits"]

        def ms(k):
            v = aud.get(k, {}).get("numericValue")
            return round(v) if isinstance(v, (int, float)) else None

        summary[preset] = {
            "scores": {k: round(v["score"] * 100) if v.get("score") is not None else None
                       for k, v in d["categories"].items()},
            "LCP_ms": ms("largest-contentful-paint"), "FCP_ms": ms("first-contentful-paint"),
            "CLS": round(aud.get("cumulative-layout-shift", {}).get("numericValue", 0), 3),
            "TBT_ms": ms("total-blocking-time"), "SI_ms": ms("speed-index"),
            "total_bytes": ms("total-byte-weight"),
            "failed_audits": sorted(k for k, v in aud.items() if v.get("score") is not None and v["score"] < 0.9
                                    and v.get("scoreDisplayMode") in ("numeric", "binary")),
            "external_images": ext_images(d),
            "seconds": round(time.time() - t0),
        }
        s = summary[preset]
        print(f"{preset}: {s['scores']} LCP={s['LCP_ms']}ms CLS={s['CLS']} TBT={s['TBT_ms']}ms")

    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"summary: {out / 'summary.json'}  (html sha {summary['html_sha256'][:16]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
