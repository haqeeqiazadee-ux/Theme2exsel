"""Signed-in checkout probe for one product: what does the shipping area say? No order is placed."""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

S = json.loads(Path("C:/q/icqa/handover/session.json").read_text(encoding="utf-8").strip().splitlines()[-1])
B = "https://envision-connect.com"
pid, qty = int(sys.argv[1]), int(sys.argv[2])
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{"name": S["cookie_name"], "value": S["cookie_value"], "domain": S["domain"], "path": S["path"], "secure": True, "httpOnly": True}])
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
    pg.goto(f"{B}/cart/?nc={time.time():.0f}", wait_until="load", timeout=120000)
    for _ in range(5):
        link = pg.locator("a.remove")
        if not link.count():
            break
        link.first.click()
        pg.wait_for_timeout(2500)
    pg.goto(f"{B}/?add-to-cart={pid}&quantity={qty}&nc={time.time():.0f}", wait_until="load", timeout=120000)
    pg.goto(f"{B}/cart/?nc={time.time():.0f}", wait_until="load", timeout=120000)
    cart_ship = pg.evaluate("(document.querySelector('.cart_totals')||{}).innerText||''")[:600]
    pg.goto(f"{B}/checkout/?nc={time.time():.0f}", wait_until="load", timeout=120000)
    pg.wait_for_timeout(8000)
    sel = pg.evaluate("[...document.querySelectorAll('[id*=billing_country], [id*=shipping_country]')].map(e => e.id + '=' + e.value)")
    review = pg.evaluate("(document.querySelector('#order_review, .woocommerce-checkout-review-order, .wc-block-checkout')||{}).innerText||''")[:900]
    print(json.dumps({"cart_totals": cart_ship, "country_fields": sel, "review": review, "console_errors": errs[:5]}, indent=1))
    pg.goto(f"{B}/cart/?nc={time.time():.0f}", wait_until="load", timeout=120000)
    for _ in range(5):
        link = pg.locator("a.remove")
        if not link.count():
            break
        link.first.click()
        pg.wait_for_timeout(2500)
    b.close()
