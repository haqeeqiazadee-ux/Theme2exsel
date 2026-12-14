"""Items 20 and 21 of the founder's list on the localhost clone: a plain trade account order, and the VAT each delivery country really pays.

Real HTTP checkout with the settings live uses: sells to GB and NL, tax follows the delivery address. COD test gateway, stubbed DHL, mail goes to the sink.
Under the UK launch the VIES reverse charge is off on purpose: a UK or Dutch delivery is domestic for this seller, so a VAT number must not remove VAT.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from clone_harness import HOME, HOME_MU, Stub, clone_clear_orders, clone_install_mu, clone_php, clone_required

requests = pytest.importorskip("requests")
REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins"
PLUGINS = ("envision-shipping.php", "envision-cart-price-guard.php", "envision-pricing-bridge.php", "envision-store-fixes.php")
DHL_MU = HOME_MU / "t2x-clone-dhl.php"
GB = {"billing_country": "GB", "billing_postcode": "IP33 3YB", "billing_city": "Bury St Edmunds", "billing_address_1": "Dettingen Way"}
NL = {"billing_country": "NL", "billing_postcode": "2288 GK", "billing_city": "Rijswijk", "billing_address_1": "Lange Kleiweg 62"}
BUYER = {"billing_first_name": "T2X", "billing_last_name": "Buyer", "billing_company": "Clone Ltd", "billing_phone": "07700900000", "billing_email": "buyer@example.test"}
SETTINGS = {"envision_uk_launch": "yes", "woocommerce_calc_taxes": "yes", "woocommerce_tax_based_on": "shipping", "woocommerce_prices_include_tax": "no", "woocommerce_allowed_countries": "specific", "woocommerce_ship_to_countries": "specific"}
LISTS = ("woocommerce_specific_allowed_countries", "woocommerce_specific_ship_to_countries")


@pytest.fixture(scope="module")
def shop():
    info = clone_required()
    installed = {name: (HOME_MU / name).read_bytes() if (HOME_MU / name).exists() else None for name in PLUGINS}
    for name in PLUGINS:
        clone_install_mu(MU / name)
    before = clone_php(r"""
$out = array();
foreach ( json_decode( '%s', true ) as $k ) { $out[ $k ] = get_option( $k, null ); }
foreach ( json_decode( '%s', true ) as $k => $v ) { update_option( $k, $v ); }
foreach ( json_decode( '%s', true ) as $k ) { update_option( $k, array( 'GB', 'NL' ) ); }
echo wp_json_encode( $out ), "\n";
""" % (json.dumps([*SETTINGS, *LISTS]), json.dumps(SETTINGS), json.dumps(LISTS)))
    picked = clone_php(r"""
$ids = get_posts( array( 'post_type' => 'product', 'post_status' => 'publish', 'posts_per_page' => 400, 'fields' => 'ids', 'meta_query' => array( array( 'key' => '_price', 'value' => 0, 'compare' => '>', 'type' => 'NUMERIC' ), array( 'key' => '_weight', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(10,3)' ) ) ) );
$pid = 0;
foreach ( $ids as $id ) { $p = wc_get_product( $id ); if ( $p && $p->is_type( 'simple' ) && $p->is_purchasable() && $p->has_enough_stock( 5 ) ) { $pid = $id; break; } }
$make = function ( $country, $name ) {
	foreach ( WC_Shipping_Zones::get_zones() as $z ) { foreach ( $z['zone_locations'] as $l ) { if ( $country === $l->code ) { return new WC_Shipping_Zone( $z['id'] ); } } }
	$zone = new WC_Shipping_Zone(); $zone->set_zone_name( $name ); $zone->set_locations( array( array( 'code' => $country, 'type' => 'country' ) ) ); $zone->save(); return $zone;
};
$inst = array();
foreach ( array( 'GB' => 'T2X GB', 'NL' => 'T2X NL' ) as $c => $n ) {
	$zone = $make( $c, $n ); $found = 0;
	foreach ( $zone->get_shipping_methods( false ) as $m ) { if ( 'envision_dhl' === $m->id ) { $found = $m->instance_id; } }
	$inst[ $c ] = $found ?: $zone->add_shipping_method( 'envision_dhl' );
}
$rates = array();
foreach ( array( 'GB', 'NL' ) as $c ) { $r = array_values( WC_Tax::find_rates( array( 'country' => $c, 'state' => '', 'postcode' => '', 'city' => '', 'tax_class' => '' ) ) ); $rates[ $c ] = $r ? (float) $r[0]['rate'] : null; }
WC_Cache_Helper::get_transient_version( 'shipping', true );
echo wp_json_encode( array( 'pid' => $pid, 'inst' => $inst, 'rates' => $rates ) ), "\n";
""")
    stub = Stub((200, json.dumps({"ok": True, "total": 30.0, "currency": "GBP", "service": "ECONOMY SELECT"})))
    DHL_MU.write_text(f"<?php\ndefine('ENVISION_DHL_ENDPOINT','{stub.url}');\ndefine('ENVISION_DHL_SECRET','clone-only');\n", encoding="utf-8")
    base = f"http://127.0.0.1:{info['port']}"
    session = requests.Session()
    page = session.get(base + "/my-account/", timeout=180).text
    nonce = re.search(r'name="woocommerce-login-nonce" value="([^"]+)"', page).group(1)
    session.post(base + "/my-account/", data={"username": "t2xbuyer", "password": info["test_pass"], "login": "Log in", "woocommerce-login-nonce": nonce, "_wp_http_referer": "/my-account/"}, timeout=180)
    if not picked["pid"]:
        _restore(before, installed, stub)
        pytest.skip("clone state: no simple product with a price, a weight, stock for 5 units and is_purchasable() - refill the clone stock (scripts/t2x_envision/local_clone.py) to run the checkout tests")
    yield {"base": base, "session": session, **picked}
    _restore(before, installed, stub)


def _restore(before, installed, stub):
    DHL_MU.unlink(missing_ok=True)
    stub.close()
    clone_clear_orders()
    clone_php(r"""
foreach ( json_decode( '%s', true ) as $k => $v ) { if ( null === $v ) { delete_option( $k ); } else { update_option( $k, $v ); } }
echo "{}\n";
""" % json.dumps(before).replace("'", "\\'"))
    for name, data in installed.items():
        if data is None:
            (HOME_MU / name).unlink(missing_ok=True)
        else:
            (HOME_MU / name).write_bytes(data)


def order_for(shop, address, extra=None):
    """Adds the product, sets the delivery address through checkout's own review call, places the order by COD. Returns what the store saved."""
    base, session = shop["base"], shop["session"]
    session.post(base + f"/?add-to-cart={shop['pid']}", data={"add-to-cart": shop["pid"], "quantity": 5}, timeout=180)
    html = session.get(base + "/checkout/", timeout=180).text
    security = re.search(r'"update_order_review_nonce":"([^"]+)"', html).group(1)
    review = {"security": security, "country": address["billing_country"], "postcode": address["billing_postcode"], "city": address["billing_city"], "address": address["billing_address_1"],
              "s_country": address["billing_country"], "s_postcode": address["billing_postcode"], "s_city": address["billing_city"], "s_address": address["billing_address_1"], "has_full_address": "true",
              "post_data": ""}
    session.post(base + "/?wc-ajax=update_order_review", data=review, timeout=180)
    html = session.get(base + "/checkout/", timeout=180).text
    nonce = re.search(r'name="woocommerce-process-checkout-nonce" value="([^"]+)"', html).group(1)
    data = {**BUYER, **address, **(extra or {}), "ship_to_different_address": "0", "payment_method": "cod", "terms": "on", "terms-field": "1",
            "shipping_method[0]": f"envision_dhl:{shop['inst'][address['billing_country']]}", "woocommerce-process-checkout-nonce": nonce, "_wp_http_referer": "/?wc-ajax=update_order_review"}
    placed = session.post(base + "/?wc-ajax=checkout", data=data, timeout=180).json()
    assert placed["result"] == "success", placed.get("messages")
    oid = int(re.search(r"order-received/(\d+)", placed["redirect"]).group(1))
    return clone_php(r"""
$o = wc_get_order( %d );
$rates = array(); foreach ( $o->get_taxes() as $t ) { $rates[] = (float) $t->get_rate_percent(); }
echo wp_json_encode( array( 'id' => $o->get_id(), 'customer' => $o->get_customer_id(), 'status' => $o->get_status(), 'company' => $o->get_billing_company(), 'ship_country' => $o->get_shipping_country(), 'rates' => array_values( array_unique( $rates ) ), 'net' => (float) $o->get_subtotal() - (float) $o->get_discount_total(), 'shipping' => (float) $o->get_shipping_total(), 'tax' => (float) $o->get_total_tax(), 'total' => (float) $o->get_total(), 'exempt' => $o->get_meta( 'is_vat_exempt' ), 'method' => $o->get_shipping_method() ) ), "\n";
""" % oid)


def test_the_premise_both_rates_exist_and_a_buyable_product_was_found(shop):
    assert shop["pid"] and shop["rates"] == {"GB": 20.0, "NL": 21.0}


def test_a_trade_account_order_to_the_uk_pays_20_percent_and_belongs_to_the_account(shop):
    order = order_for(shop, GB)
    assert order["customer"] > 0 and order["company"] == "Clone Ltd" and order["ship_country"] == "GB"
    assert order["status"] in ("processing", "on-hold") and order["method"] == "ECONOMY SELECT" and order["shipping"] == 30.0
    assert order["rates"] == [20.0]
    assert order["tax"] == pytest.approx((order["net"] + order["shipping"]) * 0.20, abs=0.05)
    assert order["total"] == pytest.approx(order["net"] + order["shipping"] + order["tax"], abs=0.01)


def test_a_dutch_delivery_pays_21_percent(shop):
    order = order_for(shop, NL)
    assert order["ship_country"] == "NL" and order["rates"] == [21.0]
    assert order["tax"] == pytest.approx((order["net"] + order["shipping"]) * 0.21, abs=0.05)


@pytest.mark.parametrize("address,rate,number", [(GB, 20.0, "GB123456789"), (NL, 21.0, "NL869541894B01")])
def test_a_vat_number_does_not_remove_vat_on_a_domestic_delivery(shop, address, rate, number):
    order = order_for(shop, address, {"billing_vat_number": number})
    assert order["exempt"] != "yes" and order["rates"] == [rate] and order["tax"] > 0


def test_the_vat_number_field_is_not_offered_under_the_uk_launch(shop):
    shop["session"].post(shop["base"] + f"/?add-to-cart={shop['pid']}", data={"add-to-cart": shop["pid"], "quantity": 5}, timeout=180)
    assert 'name="billing_vat_number"' not in shop["session"].get(shop["base"] + "/checkout/", timeout=180).text


def test_the_order_email_reached_the_sink_with_the_company_block(shop):
    order = order_for(shop, GB)
    sink = HOME / "mail-sink"
    assert sink.exists()
    newest = sorted(sink.iterdir(), key=lambda p: p.stat().st_mtime)[-6:]
    text = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in newest)
    assert str(order["id"]) in text and "42063966" in text
