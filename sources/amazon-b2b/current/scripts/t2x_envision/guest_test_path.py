#!/usr/bin/env python3
"""Guest-checkout private test path for envision-connect.com (ruling R6, 2 Dec 2026). Proves a signed-out visitor can buy a priced
lot through envision-pricing-bridge.php WITHOUT switching envision_guest_checkout on for the public. Places no order.

  setup   creates the server-side option envision_guest_test_secret if absent (random, never printed)
  probe   mints a 20-minute signed cookie and compares two guests on the live store: with no cookie (the public) and with the
          cookie (the test path): product page, Store API add-to-basket, checkout page. Prints one JSON receipt line.
  close   deletes the secret option, which closes the test path

Run through via_uk.py (the store refuses this PC's own IP):
    python C:/q/envision-hourly-stock/via_uk.py scripts/t2x_envision/guest_test_path.py setup|probe|close [--out FILE]
Reads and writes nothing else. The secret and the cookie are never printed or stored on disk.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import secrets
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision"))
sys.path.insert(0, str(ROOT / "roadmap" / "phase2" / "amazon_own" / "prototype" / "publish"))
import live_ops  # noqa: E402
import live_theme_sync  # noqa: E402

SITE = "https://envision-connect.com"
OPTION = "envision_guest_test_secret"
COOKIE = "envision_gc_test"
UA = {"User-Agent": "Mozilla/5.0 (envision guest-test probe)"}
WP = live_ops.WP


def _wp(client, args: str) -> tuple[int, str]:
    return live_ops.ssh_text(client, f"cd ~/{live_ops.DOCROOT} && {WP} {args}")


def read_secret(client) -> str:
    code, text = _wp(client, f"option get {OPTION}")
    return text if code == 0 and len(text) >= 32 else ""


def setup() -> dict:
    client = live_theme_sync.client()
    try:
        if read_secret(client):
            return {"action": "setup", "secret": "already present", "path": "open to signed cookies only"}
        code, text = _wp(client, f"option add {OPTION} {secrets.token_hex(32)} --autoload=no")
        return {"action": "setup", "secret": "created" if code == 0 else f"FAILED {text[:80]}", "public_flag_changed": False}
    finally:
        client.close()


def close() -> dict:
    client = live_theme_sync.client()
    try:
        code, text = _wp(client, f"option delete {OPTION}")
        return {"action": "close", "secret": "deleted" if code == 0 else f"FAILED {text[:80]}"}
    finally:
        client.close()


def mint(secret: str, minutes: int = 20) -> str:
    """Cookie "<expiry>.<nonce>.<hmac>"; the server binds it to the first client that uses it (Codex DEP-R1-01), so use it from ONE
    place (the probe session) and mint a fresh one for any other client."""
    expiry = int(time.time()) + minutes * 60
    nonce = secrets.token_hex(8)
    sig = hmac.new(secret.encode(), f"guest-checkout-test|{expiry}|{nonce}".encode(), hashlib.sha256).hexdigest()
    return f"{expiry}.{nonce}.{sig}"


def priced_ids(client) -> list[int]:
    """Ids of published products whose stored price is positive. Public Store API listings show price 0 for everyone who may not
    buy, so 'first 120 products' finds nothing on a catalogue of 11,000 where only a few lots carry a price."""
    code, text = _wp(client, "post list --post_type=product --post_status=publish --meta_key=_price --meta_compare='>' --meta_value=0 "
                             "--meta_type=NUMERIC --field=ID --posts_per_page=20")
    return [int(x) for x in text.split() if x.isdigit()] if code == 0 else []


def priced_product(session: requests.Session, ids: list[int] | None = None) -> dict | None:
    """First published simple product with a positive price that is in stock, from the public Store API."""
    for page in (1, 2, 3):
        params: dict = {"per_page": 40, "page": page, "type": "simple"}
        if ids:
            params["include"] = ",".join(str(i) for i in ids)
        r = session.get(f"{SITE}/wp-json/wc/store/v1/products", params=params, timeout=60)
        if r.status_code != 200:
            return None
        for p in r.json():
            prices = p.get("prices") or {}
            if str(prices.get("price", "0")).isdigit() and int(prices["price"]) > 0 and p.get("is_in_stock"):
                return {"id": p["id"], "name": p.get("name", ""), "permalink": p.get("permalink", ""), "min": (p.get("add_to_cart") or {}).get("minimum", 1)}
    return None


def guest_run(label: str, cookie: str | None, product: dict) -> dict:
    s = requests.Session()
    s.headers.update(UA)
    if cookie:
        s.cookies.set(COOKIE, cookie, domain="envision-connect.com", path="/")
    out: dict = {"who": label}
    keys: list[str] = []
    nonce = ""
    try:
        bust = secrets.token_hex(4)
        page = s.get(product["permalink"], params={"gc": bust}, timeout=90)
        html = page.text
        out["product_page"] = {"status": page.status_code, "sign_in_to_buy": "Sign in to buy" in html,
                               "add_to_cart_form": 'name="add-to-cart"' in html or "single_add_to_cart_button" in html}
        cart = s.get(f"{SITE}/wp-json/wc/store/v1/cart", timeout=60)
        nonce = cart.headers.get("Nonce") or cart.headers.get("X-WC-Store-API-Nonce") or ""
        out["cart_read"] = cart.status_code
        add = s.post(f"{SITE}/wp-json/wc/store/v1/cart/add-item", json={"id": product["id"], "quantity": max(1, int(product["min"] or 1))},
                     headers={"Nonce": nonce, "X-WC-Store-API-Nonce": nonce}, timeout=90)
        body = add.json() if add.headers.get("content-type", "").startswith("application/json") else None
        out["add_item"] = {"status": add.status_code, "code": body.get("code") if isinstance(body, dict) else None}
        if add.status_code == 200 and isinstance(body, dict):
            keys = [i.get("key") for i in (body.get("items") or []) if i.get("key")]
        # The Store API checkout read is the gate the pricing bridge closes for the public (401 when not logged in and the switch is off).
        sa = s.get(f"{SITE}/wp-json/wc/store/v1/checkout", headers={"Nonce": nonce}, timeout=60)
        out["store_api_checkout"] = sa.status_code
        chk = s.get(f"{SITE}/checkout/", params={"gc": bust}, timeout=90, allow_redirects=True)
        text = chk.text
        # NOT "trade account is needed": the assistant widget on every page quotes the terms, so that sentence is on the checkout page too
        wall = re.search(LOGIN_WALL, text, re.I)
        path = chk.url.split("?")[0].replace(SITE, "")
        out["checkout_page"] = {"status": chk.status_code, "final_path": path, "on_checkout": path.rstrip("/") == "/checkout",
                                "payment_methods": text.count("wc-block-components-radio-control") + text.count("payment_method_"),
                                "login_required_text": bool(wall), "login_text_context": (text[max(0, wall.start() - 60):wall.end() + 60].replace(chr(10), " ")[:160] if wall else ""),
                                "has_place_order": "wc-block-components-checkout-place-order-button" in text or "place_order" in text}
    except Exception as exc:  # noqa: BLE001 - recorded, never raised: the cleanup below must still run
        out["error"] = type(exc).__name__
    finally:
        out["cart_cleanup"] = cleanup_cart(s, nonce, keys, out.get("add_item", {}).get("status"))
    return out


def cleanup_cart(s: requests.Session, nonce: str, keys: list[str] | None = None, add_status: int | None = None) -> str:
    """Empty this probe's own basket and prove it. The session is fresh, so whatever the cart holds is what the probe added, even when an
    add-item response was lost after the server had committed it (keys captured from the response are not trusted alone).
    'ok' | 'nothing added' | 'FAILED: ...'. Runs on every path."""
    try:
        cart = s.get(f"{SITE}/wp-json/wc/store/v1/cart", timeout=60)
        if cart.status_code in (401, 403) and add_status in (401, 403) and not keys:
            # Codex B11-R3-01: a closed public gate denies the cart read too. The add itself was denied, so nothing can be in this basket.
            # Any other combination (the add succeeded, timed out or was never attempted) is uncertain and is still a failure below.
            return "nothing added"
        if cart.status_code != 200:
            return f"FAILED: cart read {cart.status_code}"
        nonce = cart.headers.get("Nonce") or cart.headers.get("X-WC-Store-API-Nonce") or nonce
        found = [i.get("key") for i in (cart.json().get("items") or []) if i.get("key")]
        for k in dict.fromkeys(list(keys or []) + found):
            r = s.post(f"{SITE}/wp-json/wc/store/v1/cart/remove-item", json={"key": k}, headers={"Nonce": nonce, "X-WC-Store-API-Nonce": nonce}, timeout=60)
            if r.status_code != 200:
                return f"FAILED: remove-item {r.status_code}"
        if not found and not keys:
            return "nothing added"
        left = s.get(f"{SITE}/wp-json/wc/store/v1/cart", timeout=60)
        return "ok" if left.status_code == 200 and left.json().get("items") == [] else "FAILED: basket not empty"
    except Exception as exc:  # noqa: BLE001
        return f"FAILED: {type(exc).__name__}"


def public_stays_closed(r: dict) -> bool:
    return (r.get("add_item", {}).get("status") in (401, 403) and r.get("store_api_checkout") in (401, 403)
            and bool(r.get("product_page", {}).get("sign_in_to_buy")) and not r.get("product_page", {}).get("add_to_cart_form")
            and not r.get("error") and r.get("cart_cleanup") in ("ok", "nothing added"))


LOGIN_WALL = r"must be logged in|you must (?:log|sign) in|sign in to .{0,40}checkout"


def test_path_works(r: dict) -> bool:
    """Positive evidence only: the add to basket worked, the Store API checkout is open, and the real checkout page rendered (no
    redirect away, no login wall, payment controls present). Anything missing or an error means False."""
    c = r.get("checkout_page", {})
    return (r.get("add_item", {}).get("status") in (200, 201) and r.get("store_api_checkout") == 200   # the Store API answers 201 Created
            and not r.get("product_page", {}).get("sign_in_to_buy") and c.get("status") == 200 and bool(c.get("on_checkout"))
            and not c.get("login_required_text") and bool(c.get("has_place_order") or c.get("payment_methods", 0) > 0)
            and not r.get("error") and r.get("cart_cleanup") == "ok")


def probe() -> dict:
    client = live_theme_sync.client()
    try:
        secret = read_secret(client)
        ids = priced_ids(client)
    finally:
        client.close()
    if not secret:
        return {"action": "probe", "error": "no secret: run setup first"}
    # Public visitors see price 0 on every product (the bridge hides prices until a guest may buy), so the priced lots can only be
    # found by the tester: the same signed cookie finds the product and runs the checkout, from one client (the cookie binds to it).
    cookie = mint(secret)
    finder = requests.Session()
    finder.headers.update(UA)
    finder.cookies.set(COOKIE, cookie, domain="envision-connect.com", path="/")
    product = priced_product(finder, ids)
    if not product:
        return {"action": "probe", "error": "no priced in-stock product found through the Store API, even with the test cookie"}
    public = guest_run("public guest (no cookie)", None, product)
    tester = guest_run("test-path guest (signed cookie)", cookie, product)
    return {"action": "probe", "product_id": product["id"], "public": public, "tester": tester,
            "public_stays_closed": public_stays_closed(public), "test_path_works": test_path_works(tester), "order_placed": False}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["setup", "probe", "close"])
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    receipt = {"setup": setup, "probe": probe, "close": close}[args.action]()
    receipt["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if args.out:
        args.out.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(json.dumps(receipt)[:1800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
