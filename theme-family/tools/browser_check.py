#!/usr/bin/env python3
"""Headless Chromium checks of PHP-rendered pages (static HTML from the CLI harness, assets
loaded from the local parent theme): screenshots at 360/768/1366 px, console errors, failed
asset loads, horizontal overflow, keyboard focus visibility and tap-target size in the header,
RTL for P6 Urdu, and a pixel comparison of the P1 home against the unchanged reference.

This is a static-render check, not a WordPress runtime: no PHP runs in the browser, REST posts
are not exercised and WooCommerce pages are not rendered. Writes docs/screenshots/*.png and
docs/browser-check.json."""
import functools
import http.server
import json
import pathlib
import threading
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parent
OUT = ROOT / "docs" / "screenshots"
SITES = ["P1", "P10", "P4", "P5", "P6", "P7", "P8", "P9"]
VIEWPORTS = [(360, 800), (768, 1024), (1366, 900)]
KEY_PAGE = {"P1": None, "P10": "delivery-and-tax", "P4": None, "P5": "workspace", "P6": "trends", "P7": "work-with-us", "P8": "profit-sheet", "P9": "opportunities"}


BASE_URL = ""


def serve():
    """Serve the repository over loopback HTTP so fonts load as they would from a site (file:// blocks them)."""
    global BASE_URL
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(REPO))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    BASE_URL = "http://127.0.0.1:%d/" % httpd.server_address[1]
    return httpd


def url(path):
    return BASE_URL + pathlib.Path(path).resolve().relative_to(REPO).as_posix()


def render(opts, parent_dir):
    r = subprocess.run(["php", str(ROOT / "tests/php/render.php"), json.dumps(opts)], capture_output=True, text=True, timeout=60)
    if r.returncode or r.stderr.strip():
        raise SystemExit(r.stderr)
    html = r.stdout.replace("https://example.test/wp-content/themes/theme2exsel/", url(parent_dir) + "/")
    # theme.min.js / theme.css are enqueued by the parent; the stub does not print enqueued tags, so add them.
    tags = '<link rel="stylesheet" href="%s/assets/css/theme.min.css">' % url(parent_dir)
    if (pathlib.Path(parent_dir) / "assets/css/family.css").exists() and "t2x-family" in html:
        tags += '<link rel="stylesheet" href="%s/assets/css/family.css">' % url(parent_dir)
    scripts = '<script defer src="%s/assets/js/theme.min.js"></script>' % url(parent_dir)
    if "t2x-family" in html:
        scripts += '<script defer src="%s/assets/js/family.js"></script>' % url(parent_dir)
    return html.replace("</head>", tags + "</head>").replace("</body>", scripts + "</body>")


def profile(sid):
    return json.loads((ROOT / "config/sites" / (sid + ".json")).read_text())


def check_page(browser, html, name, viewports, tmp, results, shots=True):
    path = ROOT / ".browser-tmp" / (name + ".html")
    path.parent.mkdir(exist_ok=True)
    path.write_text(html, encoding="utf-8")
    for w, h in viewports:
        page = browser.new_page(viewport={"width": w, "height": h})
        errors, failed = [], []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("requestfailed", lambda r: failed.append(r.url))
        page.goto(url(path))
        page.wait_for_timeout(150)
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        focus = []
        for _ in range(8):
            page.keyboard.press("Tab")
            focus.append(page.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null;
                const s = getComputedStyle(e); return {tag: e.tagName, text: (e.textContent||'').trim().slice(0,30), outline: s.outlineStyle !== 'none' || s.boxShadow !== 'none'}; }"""))
        small = page.evaluate("""() => Array.from(document.querySelectorAll('header a, header button')).filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && (r.height < 24 || r.width < 24); }).map(e => (e.textContent||'').trim().slice(0,20))""")
        entry = {"page": name, "width": w, "console_errors": errors, "failed_requests": failed, "overflow_px": overflow,
                 "focus_visible": all(f["outline"] for f in focus if f), "focus_sequence": [f["text"] or f["tag"] for f in focus if f], "small_header_targets": small}
        if shots:
            shot = OUT / ("%s-%d.png" % (name, w))
            page.screenshot(path=str(shot), full_page=False)
            entry["screenshot"] = shot.relative_to(ROOT).as_posix()
        results.append(entry)
        page.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    base = ROOT / "base/theme2exsel"
    ref = REPO / "references/envision-connect/theme2exsel"
    httpd = serve()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = p.chromium.launch()
        for sid in SITES:
            pr = profile(sid)
            if pr["home"]["template"] == "existing_child":
                continue  # the existing child's own presentation is unchanged by this kit (see tests/test_compat.py)
            pages = [pg["slug"] for pg in pr["pages"]]
            common = {"slug": pr["slug"], "site_id": sid, "bridge": True, "pages": pages}
            if pr["home"]["template"] == "parent_direct":
                common["child_dir"] = str(base)
            check_page(browser, render(dict(common, front=True), base), sid + "-home", VIEWPORTS, tmp, results)
            if KEY_PAGE[sid]:
                check_page(browser, render(dict(common, post_name=KEY_PAGE[sid]), base), sid + "-" + KEY_PAGE[sid], [(360, 800)], tmp, results)
        pr = profile("P6")
        check_page(browser, render({"slug": pr["slug"], "site_id": "P6", "bridge": True, "post_name": "trends", "pages": [x["slug"] for x in pr["pages"]], "lang": "ur", "mode": "preview"}, base), "P6-trends-ur-preview", [(360, 800)], tmp, results)
        # P1 against the unchanged reference: same body through a non-family child vs the P1 child.
        plain = pathlib.Path(tmp) / "plain"
        plain.mkdir()
        (plain / "style.css").write_text("/*\nTheme Name: plain\nTemplate: theme2exsel\n*/\n")
        (plain / "functions.php").write_text("<?php\n")
        ref_html = render({"slug": "plain", "child_dir": str(plain), "parent_dir": str(ref), "front": True}, ref)
        p1 = profile("P1")
        p1_html = render({"slug": p1["slug"], "site_id": "P1", "bridge": True, "front": True, "child_dir": str(base)}, base)
        compare = {}
        for w, h in [(360, 800), (1366, 900)]:
            imgs = []
            for label, html in (("reference", ref_html), ("p1", p1_html)):
                f = ROOT / ".browser-tmp" / ("cmp-%s.html" % label)
                f.write_text(html, encoding="utf-8")
                page = browser.new_page(viewport={"width": w, "height": h})
                page.goto(url(f))
                page.wait_for_timeout(150)
                shot = OUT / ("P1-vs-reference-%s-%d.png" % (label, w))
                page.screenshot(path=str(shot), full_page=True)
                imgs.append(shot)
                page.close()
            from PIL import Image, ImageChops
            a, b = Image.open(imgs[0]).convert("RGB"), Image.open(imgs[1]).convert("RGB")
            if a.size != b.size:
                compare[w] = {"identical": False, "reason": "size %s vs %s" % (a.size, b.size)}
            else:
                diff = ImageChops.difference(a, b)
                bbox = diff.getbbox()
                px = sum(1 for v in diff.getdata() if v != (0, 0, 0)) if bbox else 0
                compare[w] = {"identical": bbox is None, "differing_pixels": px, "bbox": bbox}
        browser.close()
    httpd.shutdown()
    import shutil
    shutil.rmtree(ROOT / ".browser-tmp", ignore_errors=True)
    summary = {
        "pages_checked": len(results),
        "console_errors": sum(len(r["console_errors"]) for r in results),
        "failed_requests": sum(len(r["failed_requests"]) for r in results),
        "overflow_pages": [r["page"] + "@" + str(r["width"]) for r in results if r["overflow_px"] > 1],
        "focus_not_visible": [r["page"] + "@" + str(r["width"]) for r in results if not r["focus_visible"]],
        "p1_vs_reference": compare,
    }
    (ROOT / "docs/browser-check.json").write_text(json.dumps({"summary": summary, "results": results}, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0 if not (summary["console_errors"] or summary["failed_requests"] or summary["overflow_pages"] or summary["focus_not_visible"]) else 1


if __name__ == "__main__":
    sys.exit(main())
