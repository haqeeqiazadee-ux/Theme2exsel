#!/usr/bin/env python3
"""render_verify_v7.py -- Lane-0 rendered-DOM verification of the built PDP
pages against PAYLOAD_CONTRACT.md's core promise: every optional section
renders IFF its payload key is present and non-empty (missing key = section
absent from the DOM, never a broken layout).

For each pdp-*.html: load headless, read the embedded payload back out of the
live DOM, then assert presence-equality between payload keys and their DOM
sections, plus buy-box "Price on enquiry", title match, and a rendered-text
DMCC/price sweep. One receipt line per page; exit 1 on any failure.

Run:  C:\\Python314\\python.exe render_verify_v7.py [pdp-file.html ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

# payload key -> CSS selector rendered by the engine for that key
KEY_TO_SELECTOR = {
    "ff_bullets": ".about",
    "ff_specs": "#specs",
    "ff_description": "#description",
    "ff_aplus": "#frommaker",
    "ff_comparison": "#compare",
    "ff_box_contents": "#box",
    "ff_videos": "#videos",
    "ff_docs": "#docs",
    "ff_related": "#related",
}

JS = r"""
() => {
  const J = id => { try { return JSON.parse(document.getElementById(id).textContent||"{}"); } catch(e){ return {}; } };
  const payload = J("product-data");
  const has = a => Array.isArray(a) ? a.length > 0 : (a != null && a !== "");
  const sel = %s;
  const sections = {};
  for (const [k, s] of Object.entries(sel)) {
    sections[k] = { inPayload: has(payload[k]), inDom: !!document.querySelector(s) };
  }
  const body = document.body.innerText;
  return {
    title: payload.title || "",
    h1: (document.querySelector("h1") || {}).innerText || "",
    sections,
    enquiry: body.includes("Price on enquiry"),
    priceGlyph: /[\u00a3\u20ac]\s?\d/.test(body),
    dmccText: /\d[\d.,]*\s*out\s+of\s+\d+\s*stars?|customer\s+reviews?|best[\s-]?sellers?\s+rank|\bwas\s*[\u00a3$\u20ac]|\brrp\b|\blist\s+price\b|\bsave\s+\d+\s*%%/i.test(body),
    imgs: document.images.length,
  };
}
""" % json.dumps(KEY_TO_SELECTOR)


def main(argv: list[str]) -> int:
    files = [HERE / a for a in argv] or sorted(
        p for p in HERE.glob("pdp-*.html") if not p.name.endswith(".template.html"))
    errs: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        for f in files:
            page.goto(f.as_uri(), timeout=45000, wait_until="load")
            page.wait_for_timeout(600)
            r = page.evaluate(JS)
            page_errs = []
            for k, st in r["sections"].items():
                if st["inPayload"] != st["inDom"]:
                    page_errs.append(f"{k}: payload={st['inPayload']} dom={st['inDom']}")
            if r["title"].strip() and r["title"].strip() not in r["h1"].strip():
                page_errs.append("h1 != payload title")
            if not r["enquiry"]:
                page_errs.append("buy-box 'Price on enquiry' missing")
            if r["priceGlyph"]:
                page_errs.append("rendered price glyph found (DMCC)")
            if r["dmccText"]:
                page_errs.append("rendered DMCC-forbidden text found")
            if r["imgs"] < 1:
                page_errs.append("no images rendered")
            n_dom = sum(1 for s in r["sections"].values() if s["inDom"])
            print(f"  {f.name}: dom_sections={n_dom} imgs={r['imgs']} -> "
                  f"{'OK' if not page_errs else 'FAIL ' + '; '.join(page_errs)}")
            errs.extend(f"{f.name}: {e}" for e in page_errs)
        browser.close()
    print(f"render verify OK={not errs} | files={len(files)}")
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
