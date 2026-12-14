"""Real HTTP checkout on the localhost clone. By-quote refuses the order, and the control shows a rate lets it through. COD test gateway only."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from clone_harness import HOME_MU, Stub, clone_clear_orders, clone_install_mu, clone_php, clone_required

requests = pytest.importorskip("requests")
REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins"
ADDRESS = {"billing_first_name": "T2X", "billing_last_name": "Buyer", "billing_company": "Clone Ltd", "billing_country": "GB", "billing_address_1": "Dettingen Way", "billing_city": "Bury St Edmunds", "billing_postcode": "IP33 3YB", "billing_phone": "01234567890", "billing_email": "t2xbuyer@example.test"}
DHL_MU = HOME_MU / "t2x-clone-dhl.php"


@pytest.fixture(scope="module")
def shop():
    info = clone_required()
    clone_install_mu(MU / "envision-shipping.php")
    clone_install_mu(MU / "envision-cart-price-guard.php")
    base = f"http://127.0.0.1:{info['port']}"
    stub = Stub((200, json.dumps({"ok": True, "total": 41.5, "currency": "GBP", "service": "EXPRESS WORLDWIDE"})))
    session = requests.Session()
    page = session.get(base + "/my-account/", timeout=120).text
    nonce = re.search(r'name="woocommerce-login-nonce" value="([^"]+)"', page).group(1)
    session.post(base + "/my-account/", data={"username": "t2xbuyer", "password": info["test_pass"], "login": "Log in", "woocommerce-login-nonce": nonce, "_wp_http_referer": "/my-account/"}, timeout=120)
    pid = clone_php(r"""
$ids = get_posts( array( 'post_type' => 'product', 'post_status' => 'publish', 'posts_per_page' => 60, 'fields' => 'ids', 'meta_query' => array( array( 'key' => '_weight', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(10,3)' ), array( 'key' => '_price', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(10,2)' ), array( 'key' => '_stock_status', 'value' => 'instock' ) ) ) );
$zone = WC_Shipping_Zones::get_zone_by( 'zone_id', 1 ); $inst = 0;
foreach ( $zone->get_shipping_methods( false ) as $m ) { if ( 'envision_dhl' === $m->id ) { $inst = $m->instance_id; } }
if ( ! $inst ) { $inst = $zone->add_shipping_method( 'envision_dhl' ); }
echo wp_json_encode( array( 'pid' => $ids[0], 'inst' => $inst ) ), "\n";
""")
    yield {"base": base, "session": session, "stub": stub, **pid}
    if DHL_MU.exists():
        DHL_MU.unlink()
    stub.close()
    clone_clear_orders()


def add(shop, qty):
    shop["session"].post(shop["base"] + f"/?add-to-cart={shop['pid']}", data={"add-to-cart": shop["pid"], "quantity": qty}, timeout=120)


def review(shop) -> str:
    html = shop["session"].get(shop["base"] + "/checkout/", timeout=180).text
    security = re.search(r'"update_order_review_nonce":"([^"]+)"', html).group(1)
    data = {"security": security, "country": "GB", "postcode": "IP33 3YB", "city": "Bury St Edmunds", "address": "Dettingen Way", "s_country": "GB", "s_postcode": "IP33 3YB", "s_city": "Bury St Edmunds", "s_address": "Dettingen Way", "has_full_address": "true", "post_data": "billing_country=GB&billing_postcode=IP33+3YB"}
    return shop["session"].post(shop["base"] + "/?wc-ajax=update_order_review", data=data, timeout=180).text


def place(shop, method: str | None) -> dict:
    html = shop["session"].get(shop["base"] + "/checkout/", timeout=180).text
    nonce = re.search(r'name="woocommerce-process-checkout-nonce" value="([^"]+)"', html).group(1)
    data = {**ADDRESS, "ship_to_different_address": "0", "payment_method": "cod", "terms": "on", "terms-field": "1", "woocommerce-process-checkout-nonce": nonce, "_wp_http_referer": "/?wc-ajax=update_order_review"}
    if method:
        data["shipping_method[0]"] = method
    return shop["session"].post(shop["base"] + "/?wc-ajax=checkout", data=data, timeout=180).json()


def test_by_quote_cart_cannot_place_an_order_and_a_rate_can(shop):
    if DHL_MU.exists():
        DHL_MU.unlink()
    add(shop, 2)
    assert "Delivery by quote" in review(shop)
    refused = place(shop, None)
    assert refused["result"] == "failure" and "shipping" in refused["messages"].lower()
    forged = place(shop, f"envision_dhl:{shop['inst']}")
    assert forged["result"] == "failure", "a forged method without a rate must not pass"
    DHL_MU.write_text(f"<?php\ndefine('ENVISION_DHL_ENDPOINT','{shop['stub'].url}');\ndefine('ENVISION_DHL_SECRET','clone-only');\n", encoding="utf-8")
    add(shop, 1)  # a changed cart drops WooCommerce's cached empty rates
    offered = review(shop)
    assert "EXPRESS WORLDWIDE" in offered and "41.50" in offered
    placed = place(shop, f"envision_dhl:{shop['inst']}")
    assert placed["result"] == "success", placed.get("messages")
    assert "order-received" in placed["redirect"]
