#!/usr/bin/env python3
"""shoot_v7.py -- v7 browser-verification evidence for the fairfields.shop
Amazon-alike build (WP-C).

Captures desktop (1440x900) + mobile (375x812) screenshots of:
  LOCAL  -- the built self-contained PDP pages (file://), which render the
            repo's CURRENT payload/template state; and
  LIVE   -- every deployed page type (home, shop, category, search, PDP,
            cart, checkout, my-account) READ-ONLY (GET-only navigation, no
            clicks, no form input, no login). Live state may lag the repo --
            deploys are founder-gated -- so live shots evidence the deployed
            baseline, local shots evidence v7.

Writes PNGs to shots/v7/ and one console receipt per page (JS console errors
+ pageerrors) to shots/v7/console-receipts.json. Bounded: one attempt per
page, 45s navigation timeout, no retries.

Run:  C:\\Python314\\python.exe shoot_v7.py [--skip-live]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / "shots" / "v7"
BASE = "https://fairfields.shop"

LOCAL_PAGES = [
    ("pdp-rich-hp-laptop", HERE / "pdp-0199251585425.html"),
    ("pdp-mid-kensington-webcam", HERE / "pdp-0085896811756.html"),
    ("pdp-thin-canon-toner", HERE / "pdp-4549292209020.html"),
    ("pdp-certified-demo", HERE / "pdp-prototype.html"),
]

VIEWPORTS = [("1440", {"width": 1440, "height": 900}),
             ("375", {"width": 375, "height": 812})]


def snap(page, name: str, vp_name: str, receipts: dict, errors: list[str]):
    path = OUT / f"v7-{name}-{vp_name}.png"
    page.screenshot(path=str(path), full_page=True)
    receipts[f"{name}-{vp_name}"] = {"png": path.name, "console_errors": list(errors)}
    print(f"  {path.name}  console_errors={len(errors)}")


def main() -> int:
    skip_live = "--skip-live" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    receipts: dict = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def run_page(url: str, name: str):
            for vp_name, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp,
                                          user_agent=None if vp_name == "1440" else
                                          "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                                          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile Safari/604.1")
                page = ctx.new_page()
                errs: list[str] = []
                page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append(str(e)))
                try:
                    page.goto(url, timeout=45000, wait_until="networkidle")
                except Exception:
                    try:
                        page.goto(url, timeout=45000, wait_until="load")
                    except Exception as exc:
                        receipts[f"{name}-{vp_name}"] = {"png": None, "nav_error": str(exc)[:200]}
                        ctx.close()
                        continue
                page.wait_for_timeout(1200)
                snap(page, name, vp_name, receipts, errs)
                ctx.close()

        print("== LOCAL (repo v7 state) ==")
        for name, f in LOCAL_PAGES:
            if not f.is_file():
                print(f"  SKIP missing {f.name}")
                continue
            run_page(f.as_uri(), name)

        if not skip_live:
            print("== LIVE (deployed baseline, read-only) ==")
            # Discover one real category slug + one real product slug from /shop
            # markup (GET only) so the evidence uses genuine live routes.
            ctx = browser.new_context()
            pg = ctx.new_page()
            cat_url = prod_url = None
            try:
                pg.goto(f"{BASE}/shop/", timeout=45000, wait_until="domcontentloaded")
                html = pg.content()
                m = re.search(r'href="(https://fairfields\.shop/product-category/[^"]+)"', html)
                cat_url = m.group(1) if m else None
                m = re.search(r'href="(https://fairfields\.shop/product/[^"]+)"', html)
                prod_url = m.group(1) if m else None
            except Exception as exc:
                print(f"  live discovery failed: {str(exc)[:120]}")
            ctx.close()

            live = [("live-home", f"{BASE}/"),
                    ("live-shop", f"{BASE}/shop/"),
                    ("live-search", f"{BASE}/?s=hp&post_type=product"),
                    ("live-cart", f"{BASE}/cart/"),
                    ("live-checkout", f"{BASE}/checkout/"),
                    ("live-my-account", f"{BASE}/my-account/")]
            if cat_url:
                live.insert(2, ("live-category", cat_url))
            if prod_url:
                live.insert(3, ("live-pdp", prod_url))
            for name, url in live:
                run_page(url, name)

        browser.close()

    (OUT / "console-receipts.json").write_text(
        json.dumps(receipts, indent=1), encoding="utf-8")
    shots = sorted(p.name for p in OUT.glob("v7-*.png"))
    print(f"WROTE {len(shots)} shots -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
