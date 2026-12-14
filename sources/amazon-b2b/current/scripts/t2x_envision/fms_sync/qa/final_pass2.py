"""Final signed-in pass after all fixes: per priced product, add at MOQ, basket line qty == MOQ and unit == store regular price,
UK checkout has a DHL price. No order. One receipt line; detail in final_pass.json."""
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

S = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8").strip().splitlines()[-1])
receipt = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
rows = [r for r in receipt["rows"] if r.get("verdict") == "price"][:int(sys.argv[4]) if len(sys.argv) > 4 else None]
moqs = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))  # sku -> store MOQ
B = "https://envision-connect.com"
GB = {"billing_first_name": "QA", "billing_last_name": "Test", "billing_address_1": "1 Test Street", "billing_city": "London", "billing_postcode": "EC1A 1BB"}
out = []


def money(text):
    m = re.findall(r"£\s*([\d,]+\.\d{2})", text or "")
    return [float(x.replace(",", "")) for x in m]


with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{"name": S["cookie_name"], "value": S["cookie_value"], "domain": S["domain"], "path": S["path"], "secure": True, "httpOnly": True}])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:100]))
    for r in rows:
        sku, pid, moq = r["sku"], r["store_id"], int(moqs[r["sku"].upper()])
        res = {"sku": sku, "moq": moq, "price_ex": float(r["price_ex"])}
        # empty the basket through the cart page's remove links
        pg.goto(f"{B}/cart/?nc={time.time():.0f}", wait_until="load", timeout=120000)
        for _ in range(5):
            link = pg.locator("a.remove")
            if not link.count():
                break
            link.first.click()
            pg.wait_for_timeout(2500)
        pg.goto(f"{B}/?add-to-cart={pid}&quantity={moq}&nc={time.time():.0f}", wait_until="load", timeout=120000)
        pg.goto(f"{B}/cart/?nc={time.time():.0f}", wait_until="load", timeout=120000)
        items = pg.evaluate("[...document.querySelectorAll('.cart_item')].map(r => ({q: (r.querySelector('input.qty')||{}).value, price: (r.querySelector('.product-price')||{}).innerText}))")
        res["basket"] = items
        res["qty_ok"] = len(items) == 1 and str(items[0]["q"]) == str(moq)
        res["unit_ok"] = len(items) == 1 and abs((money(items[0]["price"]) or [0])[0] - res["price_ex"]) < 0.005
        pg.goto(f"{B}/checkout/?nc={time.time():.0f}", wait_until="load", timeout=120000)
        pg.select_option("#billing_country", "GB")
        for k, v in GB.items():
            if pg.locator(f"#{k}").count():
                pg.fill(f"#{k}", "")
                pg.locator(f"#{k}").press_sequentially(v, delay=20)
        pg.locator("#billing_postcode").press("Tab")
        pg.wait_for_timeout(4000)
        pg.wait_for_function("!document.querySelector('.blockUI')", timeout=90000)
        try:
            pg.wait_for_function("document.querySelectorAll('#shipping_method li, .woocommerce-shipping-methods li').length > 0", timeout=90000)
        except Exception:
            pass
        ship = pg.evaluate("[...document.querySelectorAll('#shipping_method li, .woocommerce-shipping-methods li')].map(l => l.innerText.replace(/\\s+/g,' ').trim())")
        res["uk_ship"] = ship
        res["ship_ok"] = bool(ship) and "quote" not in " ".join(ship).lower()
        res["pass"] = res["qty_ok"] and res["unit_ok"] and res["ship_ok"]
        out.append(res)
    # held product page: no JS error
    errs.clear()
    pg.goto(f"{B}/?p=59819&nc={time.time():.0f}", wait_until="load", timeout=120000)
    pg.wait_for_timeout(3000)
    held = {"js_errors": list(errs), "add_button": pg.locator("button[name='add-to-cart'], .single_add_to_cart_button").count()}
    pg.goto(f"{B}/cart/?nc={time.time():.0f}", wait_until="load", timeout=120000)
    for _ in range(5):
        link = pg.locator("a.remove")
        if not link.count():
            break
        link.first.click()
        pg.wait_for_timeout(2500)
    b.close()
Path("C:/q/icqa/handover/final_pass_20261110.json").write_text(json.dumps({"rows": out, "held_990pro": held}, indent=1), encoding="utf-8")
print("pass", sum(r["pass"] for r in out), "of", len(out), "| 990 PRO js_errors", len(held["js_errors"]), "add_button", held["add_button"])
