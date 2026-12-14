"""envision-shipping.php on the localhost clone, against a loopback stub of the private sheet endpoint. No real DHL call, no live site."""
from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path

import pytest

from clone_harness import Stub, clone_install_mu, clone_php

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-shipping.php"
SECRET = "unit-test-secret"
PLANTED = "98765.43"

CASE = r"""
wc_load_cart();
WC()->cart->empty_cart();
// The live store sells to GB only while envision_uk_launch is yes. The method itself must work for every zone.
add_filter( 'woocommerce_countries_shipping_countries', static fn( $c ) => $c + array( 'GB' => 'GB', 'NL' => 'NL', 'DE' => 'DE' ), 999 );
$args = array( 'post_type' => 'product', 'post_status' => 'publish', 'posts_per_page' => 40, 'fields' => 'ids', 'meta_query' => array( array( 'key' => '_weight', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(10,3)' ), array( 'key' => '_price', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(10,2)' ) ) );
$product = null;
foreach ( get_posts( $args ) as $id ) { $p = wc_get_product( $id ); if ( $p && $p->is_type( 'simple' ) && (float) $p->get_weight() > 0 && (float) $p->get_price() > 0 ) { $product = $p; break; } }
// UPI M15: the M0c re-stamp's internal meta, set in memory only (never saved to the clone).
if ( defined( 'UPI_KEY' ) ) { $product->update_meta_data( 'upi_product_key', UPI_KEY ); } else { $product->delete_meta_data( 'upi_product_key' ); }
$package = array(
	'contents' => array( 'k' => array( 'data' => $product, 'quantity' => 3, 'product_id' => $product->get_id() ) ),
	'contents_cost' => 3 * (float) $product->get_price(),
	'applied_coupons' => array(), 'user' => array( 'ID' => 0 ),
	'destination' => array( 'country' => COUNTRY, 'state' => '', 'postcode' => POSTCODE, 'city' => 'X', 'address' => 'Y', 'address_1' => 'Y', 'address_2' => '' ),
);
if ( defined( 'INCLUDED_UNIT' ) ) { add_filter( 'get_post_metadata', static function ( $v, $id, $key ) { return 'ff_ship_unit_ex' === $key ? array( INCLUDED_UNIT ) : $v; }, 10, 3 );
  WC()->cart->set_cart_contents( array( 'k' => array( 'key' => 'k', 'product_id' => $product->get_id(), 'variation_id' => 0, 'quantity' => 3, 'data' => $product ) ) ); }   // the basket, as the cart holds it
WC()->shipping()->load_shipping_methods();
$zone = WC_Shipping_Zones::get_zone_matching_package( $package );
$has = false;
foreach ( $zone->get_shipping_methods( true ) as $m ) { if ( 'envision_dhl' === $m->id ) { $has = true; } }
if ( ! $has ) { $zone->add_shipping_method( 'envision_dhl' ); }
WC_Cache_Helper::get_transient_version( 'shipping', true );
global $wpdb; $wpdb->query( "DELETE FROM {$wpdb->options} WHERE option_name LIKE '%envision_dhl_%'" ); wp_cache_flush();
$result = WC()->shipping()->calculate_shipping_for_package( $package, 'k' . wp_rand() );
$rates = array();
foreach ( $result['rates'] as $r ) { $rates[] = array( 'method' => $r->get_method_id(), 'id' => $r->get_id(), 'cost' => (float) $r->get_cost(), 'label' => $r->get_label(), 'meta' => $r->get_meta_data() ); }
echo wp_json_encode( array( 'calls' => $GLOBALS['dhl_calls'] ?? array(), 'rates' => $rates, 'kg' => (float) $product->get_weight(), 'zone' => $zone->get_zone_name(), 'by_quote' => apply_filters( 'woocommerce_no_shipping_available_html', '' ) ) ), "\n";
"""


@pytest.fixture(autouse=True)
def plugin_on_clone():
    clone_install_mu(PLUGIN)


def case(country: str, postcode: str = "IP33 3YB", stub: Stub | None = None, configured: bool = True,
         upi_key: str | None = None, extra: dict | None = None) -> dict:
    defines = {"COUNTRY": country, "POSTCODE": postcode} | (extra or {})
    if upi_key is not None:
        defines["UPI_KEY"] = upi_key
    if configured:
        defines |= {"ENVISION_DHL_ENDPOINT": stub.url if stub else "http://127.0.0.1:9/quote", "ENVISION_DHL_SECRET": SECRET}
    return clone_php(CASE, defines=defines)


GOOD = json.dumps({"ok": True, "total": 41.5, "currency": "GBP", "service": "EXPRESS WORLDWIDE", "duty": PLANTED, "real_supplier_price": PLANTED})


@pytest.mark.parametrize("country,postcode", [("GB", "IP33 3YB"), ("NL", "2491 BG"), ("DE", "32312")])
def test_good_answer_is_the_only_rate_and_carries_no_other_figure(country, postcode):
    stub = Stub((200, GOOD))
    out = case(country, postcode, stub)
    stub.close()
    assert [(r["method"], r["cost"], r["label"]) for r in out["rates"]] == [("envision_dhl", 41.5, "EXPRESS WORLDWIDE")]
    assert PLANTED not in json.dumps(out)


def test_the_apps_script_redirect_is_read_by_get_not_posted_again():
    stub = Stub((200, GOOD), redirect="local")
    out = case("GB", stub=stub)
    stub.close()
    assert [(r["method"], r["cost"]) for r in out["rates"]] == [("envision_dhl", 41.5)]
    assert stub.answer_gets == 1 and stub.answer_posts == 0 and len(stub.bodies) == 1


@pytest.mark.parametrize("location", ["http://other.invalid/answer", "https://script.googleusercontent.com.evil.invalid/answer", "http://script.googleusercontent.com/answer", "/answer", " "])
def test_a_redirect_anywhere_else_means_by_quote(location):
    stub = Stub((200, GOOD), redirect=location)
    out = case("GB", stub=stub)
    stub.close()
    assert out["rates"] == [] and stub.answer_gets == 0


GOOGLE_ENDPOINT = "https://script.google.com/macros/s/x/exec"
GOOGLE_ANSWER = "https://script.googleusercontent.com/macros/echo?user_content_key=x"

# The HTTP layer as measured on the live host. Requests are read before any transport runs, which a loopback stub cannot do:
# PHP's own transport turned the redirect into a GET there, and hid the live 400.
FAKE_GOOGLE = r"""
$GLOBALS['dhl_calls'] = array();
add_filter( 'pre_http_request', static function ( $pre, $args, $url ) {
	if ( ENVISION_DHL_ENDPOINT !== $url && FAKE_LOCATION !== $url ) { return $pre; }
	$GLOBALS['dhl_calls'][] = array( 'method' => $args['method'], 'url' => $url, 'redirection' => $args['redirection'], 'has_body' => ! empty( $args['body'] ) );
	$reply = static fn( $code, $body = '', $headers = array() ) => array( 'headers' => $headers, 'body' => $body, 'response' => array( 'code' => $code, 'message' => '' ), 'cookies' => array(), 'filename' => null );
	if ( ENVISION_DHL_ENDPOINT === $url ) {
		return 'POST' === $args['method'] && 0 === $args['redirection'] ? $reply( 302, '', array( 'location' => FAKE_LOCATION ) ) : $reply( 400 );
	}
	return 'GET' === $args['method'] ? $reply( 200, '__GOOD__' ) : $reply( 400 );
}, 10, 3 );
"""


def google_case(location: str) -> dict:
    defines = {"COUNTRY": "GB", "POSTCODE": "IP33 3YB", "ENVISION_DHL_ENDPOINT": GOOGLE_ENDPOINT, "ENVISION_DHL_SECRET": SECRET, "FAKE_LOCATION": location}
    return clone_php(FAKE_GOOGLE.replace("__GOOD__", GOOD) + CASE, defines=defines)


def test_the_post_turns_redirects_off_and_only_the_get_reads_the_answer():
    out = google_case(GOOGLE_ANSWER)
    assert [(r["method"], r["cost"]) for r in out["rates"]] == [("envision_dhl", 41.5)]
    assert out["calls"] == [
        {"method": "POST", "url": GOOGLE_ENDPOINT, "redirection": 0, "has_body": True},
        {"method": "GET", "url": GOOGLE_ANSWER, "redirection": 0, "has_body": False},
    ]


@pytest.mark.parametrize("location", ["http://other.invalid/answer", "https://script.googleusercontent.com.evil.invalid/answer", "http://script.googleusercontent.com/answer"])
def test_no_request_is_made_to_a_disallowed_answer_url(location):
    out = google_case(location)
    assert out["rates"] == [] and [c["method"] for c in out["calls"]] == ["POST"]


def test_request_is_signed_and_holds_only_the_allowed_fields():
    stub = Stub((200, GOOD))
    case("GB", stub=stub)
    stub.close()
    envelope = json.loads(stub.bodies[0])
    t, v1 = envelope["signature"].removeprefix("t=").split(",v1=")
    assert hmac.new(SECRET.encode(), f"{t}.{envelope['body']}".encode(), hashlib.sha256).hexdigest() == v1
    body = json.loads(envelope["body"])
    assert set(body) == {"country", "postcode", "lines", "nonce"}
    assert set(body["lines"][0]) == {"id", "qty", "kg", "cm", "value", "hs"} and body["lines"][0]["qty"] == 3


@pytest.mark.parametrize("answer", [
    (500, GOOD), (200, "not json"), (200, json.dumps({"ok": False})), (200, json.dumps({"ok": True, "total": 0, "currency": "GBP"})),
    (200, json.dumps({"ok": True, "total": -3, "currency": "GBP"})), (200, json.dumps({"ok": True, "total": "abc", "currency": "GBP"})),
    (200, json.dumps({"ok": True, "total": 41.5, "currency": "EUR"})), (200, json.dumps({"ok": True, "currency": "GBP"})),
])
@pytest.mark.parametrize("country", ["GB", "NL"])
def test_any_bad_answer_means_by_quote_never_a_rate(answer, country):
    stub = Stub(answer)
    out = case(country, stub=stub)
    stub.close()
    assert not [r for r in out["rates"] if r["method"] == "envision_dhl"], "a bad DHL answer never becomes a DHL rate"
    if country == "GB":
        assert out["rates"] == [] and "Delivery by quote" in out["by_quote"]
    else:
        # NL keeps the zone's own flat rate when DHL has no usable answer, as the live store does
        # (same rule as test_unconfigured_eu_keeps_flat_rate_and_drops_the_zero_rate)
        assert [r["method"] for r in out["rates"]] == ["flat_rate"]


def test_unreachable_endpoint_means_by_quote():
    out = case("GB", stub=None)
    assert out["rates"] == [] and "Delivery by quote" in out["by_quote"]


def test_unconfigured_uk_has_no_rate_and_shows_by_quote():
    out = case("GB", configured=False)
    assert out["rates"] == [] and "Delivery by quote" in out["by_quote"]


@pytest.mark.parametrize("country,cost", [("NL", 5.82), ("DE", 8.33)])
def test_unconfigured_eu_keeps_flat_rate_and_drops_the_zero_rate(country, cost):
    out = case(country, "32312", configured=False)
    assert [(r["method"], r["cost"]) for r in out["rates"]] == [("flat_rate", cost)]


UPI_KEY = "424242"


def sent_lines(stub: Stub) -> list[dict]:
    return json.loads(json.loads(stub.bodies[0])["body"])["lines"]


def test_a_stamped_product_sends_its_upi_key_only_to_our_endpoint():
    """UPI M15: the line carries the internal product_key in the signed body; the shopper never sees it."""
    stub = Stub((200, GOOD))
    out = case("GB", stub=stub, upi_key=UPI_KEY)
    stub.close()
    line = sent_lines(stub)[0]
    assert set(line) == {"id", "qty", "kg", "cm", "value", "hs", "product_key"} and line["product_key"] == UPI_KEY
    assert [(r["method"], r["cost"]) for r in out["rates"]] == [("envision_dhl", 41.5)]
    assert UPI_KEY not in json.dumps(out["rates"]) + out["by_quote"]


@pytest.mark.parametrize("bad", ["", "  ", "0", "000", "-5", "12a", "EAN:4006381333931", "4006381333931.0"])
def test_a_missing_or_malformed_upi_key_is_not_sent_and_the_rate_still_comes(bad):
    stub = Stub((200, GOOD))
    out = case("GB", stub=stub, upi_key=bad)
    stub.close()
    assert "product_key" not in sent_lines(stub)[0]
    assert [(r["method"], r["cost"]) for r in out["rates"]] == [("envision_dhl", 41.5)]


# ---- B9 (2 Dec 2026): Express 12:00 upgrade, insurance, and the booking line on the order ----------------------------------

def by_service(economy=(41.5, "ECONOMY SELECT"), express=(58.5, "EXPRESS 12:00")):
    """A stub engine that answers per the requested service, like the real quote engine."""
    def answer(body: str):
        request = json.loads(json.loads(body)["body"])
        total, service = express if request.get("service") == "express1200" else economy
        return 200, json.dumps({"ok": True, "total": total, "currency": "GBP", "service": service})
    return answer


def rate_ids(out: dict) -> list:
    return [(r["id"], r["cost"]) for r in out["rates"]]


def test_the_express_upgrade_is_dark_until_wp_config_turns_it_on():
    stub = Stub(by_service())
    out = case("GB", stub=stub)
    stub.close()
    assert [r["cost"] for r in out["rates"]] == [41.5]
    assert all('"service"' not in json.loads(b)["body"] for b in stub.bodies), "no Express request is made while it is off"


def test_the_buyer_may_pay_for_express_1200_on_top_of_the_default_rate():
    stub = Stub(by_service())
    out = case("GB", stub=stub, extra={"ENVISION_DHL_EXPRESS_UPGRADE": True})
    stub.close()
    assert rate_ids(out) == [("envision_dhl:express1200", 17.0), ("envision_dhl:3", 41.5)] or \
        sorted(c for _, c in rate_ids(out)) == [17.0, 41.5]
    upgrade = next(r for r in out["rates"] if r["id"] == "envision_dhl:express1200")
    assert upgrade["cost"] == 17.0 and "12:00" in upgrade["label"]
    default = next(r for r in out["rates"] if r["id"] != "envision_dhl:express1200")
    assert default["cost"] == 41.5, "the default delivery is unchanged and still the cheaper rate"


def test_the_included_delivery_basket_gets_the_upgrade_beside_free_delivery():
    stub = Stub(by_service())
    out = case("GB", stub=stub, extra={"ENVISION_DHL_EXPRESS_UPGRADE": True, "INCLUDED_UNIT": "5"})
    stub.close()
    costs = {r["id"]: r["cost"] for r in out["rates"]}
    assert costs.get("envision_dhl:included") == 0.0 and costs.get("envision_dhl:express1200") == 17.0, costs


@pytest.mark.parametrize("express", [(41.5, "ECONOMY SELECT"), (58.5, "EXPRESS WORLDWIDE"), (41.0, "EXPRESS 12:00"), (41.9, "EXPRESS 12:00")])
def test_no_upgrade_unless_the_answer_is_really_a_dearer_express_1200(express):
    """An engine that ignores the service (answers Economy), another express product, or a price no higher than Economy: no upgrade."""
    stub = Stub(by_service(express=express))
    out = case("GB", stub=stub, extra={"ENVISION_DHL_EXPRESS_UPGRADE": True})
    stub.close()
    assert [r["id"] for r in out["rates"] if r["id"] == "envision_dhl:express1200"] == []


def test_express_is_never_offered_outside_the_uk_or_when_economy_has_no_price():
    stub = Stub(by_service())
    out = case("NL", "2491 BG", stub=stub, extra={"ENVISION_DHL_EXPRESS_UPGRADE": True})
    stub.close()
    assert not [r for r in out["rates"] if r["id"] == "envision_dhl:express1200"]
    stub = Stub(lambda body: (200, json.dumps({"ok": False})) if json.loads(json.loads(body)["body"]).get("service") is None else (200, GOOD))
    out = case("GB", stub=stub, extra={"ENVISION_DHL_EXPRESS_UPGRADE": True})
    stub.close()
    assert out["rates"] == [], "no Economy price: by quote, and no stand-alone Express offer"


def requested(stub: Stub) -> list[dict]:
    return [json.loads(json.loads(b)["body"]) for b in stub.bodies]


def test_insurance_is_asked_for_only_above_the_threshold_and_only_when_configured():
    for extra, expect in (({}, False), ({"ENVISION_DHL_INSURE_ABOVE_GBP": 1}, True), ({"ENVISION_DHL_INSURE_ABOVE_GBP": 10000000}, False)):
        stub = Stub(by_service())
        case("GB", stub=stub, extra=extra)
        stub.close()
        assert all(r.get("insured") is True for r in requested(stub)) == expect and all(("insured" in r) == expect for r in requested(stub)), extra


ORDER_CASE = r"""
function mk( $service_meta, $subtotal ) {
	$order = new WC_Order();
	$li = new WC_Order_Item_Product(); $li->set_props( array( 'subtotal' => $subtotal, 'total' => $subtotal, 'quantity' => 1 ) ); $order->add_item( $li );
	$sh = new WC_Order_Item_Shipping(); $sh->set_method_id( 'envision_dhl' ); $sh->set_method_title( 'x' );
	if ( $service_meta ) { $sh->add_meta_data( 'service', $service_meta ); }
	$order->add_item( $sh );
	envision_dhl_stamp_order( $order );
	return $order;
}
function info( $order ) {
	return array( 'service' => $order->get_meta( '_envision_dhl_service' ), 'insured' => $order->get_meta( '_envision_dhl_insured' ),
		'value' => $order->get_meta( '_envision_dhl_insured_value' ), 'line' => envision_dhl_book_line( $order ) );
}
$other = new WC_Order(); $fs = new WC_Order_Item_Shipping(); $fs->set_method_id( 'flat_rate' ); $other->add_item( $fs ); envision_dhl_stamp_order( $other );
ob_start(); envision_dhl_admin_book_line( mk( 'express1200', 1500 ) ); $admin = ob_get_clean();
$o = info( mk( 'express1200', 1500 ) );
ob_start(); envision_dhl_email_book_line( ( function () { $x = new WC_Order(); $x->update_meta_data( '_envision_dhl_service', 'economy' ); $x->update_meta_data( '_envision_dhl_insured', 'no' ); return $x; } )(), true, false ); $mail = ob_get_clean();
ob_start(); envision_dhl_email_book_line( ( function () { $x = new WC_Order(); $x->update_meta_data( '_envision_dhl_service', 'economy' ); return $x; } )(), false, false ); $to_buyer = ob_get_clean();
echo wp_json_encode( array( 'express' => $o, 'economy' => info( mk( '', 200 ) ), 'other_method' => $other->get_meta( '_envision_dhl_service' ), 'admin' => $admin, 'mail' => $mail, 'to_buyer' => $to_buyer ) ), "\n";
"""


def test_the_order_carries_the_service_and_insurance_to_whoever_books_the_shipment():
    out = clone_php(ORDER_CASE, defines={"ENVISION_DHL_ENDPOINT": "http://127.0.0.1:9/quote", "ENVISION_DHL_SECRET": SECRET, "ENVISION_DHL_INSURE_ABOVE_GBP": 1000})
    assert float(out["express"]["value"]) == 1500.0
    assert {k: v for k, v in out["express"].items() if k != "value"} == {"service": "express1200", "insured": "yes", "line": "Book: DHL Express 12:00, insured: yes"}
    assert out["economy"]["service"] == "economy" and out["economy"]["insured"] == "no" and out["economy"]["line"] == "Book: DHL Economy Select, insured: no"
    assert out["other_method"] == "", "an order that did not choose the DHL method carries no booking instruction"
    assert "Book: DHL Express 12:00, insured: yes" in out["admin"]
    assert "Book: DHL Economy Select, insured: no" in out["mail"] and out["to_buyer"] == "", "the line goes to the shop only"


def test_the_parsed_answer_keeps_dhls_insurance_price_or_null():
    code = r"""
add_filter( 'pre_option_woocommerce_currency', static fn() => 'GBP' );
$a = envision_dhl_parse_answer( 200, wp_json_encode( array( 'ok' => true, 'total' => 41.5, 'currency' => 'GBP', 'service' => 'ECONOMY SELECT', 'insurance' => 12.345 ) ) );
$b = envision_dhl_parse_answer( 200, wp_json_encode( array( 'ok' => true, 'total' => 41.5, 'currency' => 'GBP', 'service' => 'ECONOMY SELECT', 'insurance' => null ) ) );
$c = envision_dhl_parse_answer( 200, wp_json_encode( array( 'ok' => true, 'total' => 41.5, 'currency' => 'GBP', 'service' => 'ECONOMY SELECT' ) ) );
echo wp_json_encode( array( 'priced' => $a, 'none' => $b, 'plain' => $c ) ), "\n";
"""
    out = clone_php(code, defines={"ENVISION_DHL_ENDPOINT": "http://127.0.0.1:9/quote", "ENVISION_DHL_SECRET": SECRET})
    assert out["priced"]["insurance"] == 12.35 and out["none"]["insurance"] is None and "insurance" not in out["plain"]


def test_the_insurance_threshold_is_one_named_setting_constant_first_then_the_option():
    code = r"""
delete_option( 'envision_dhl_insure_above_gbp' );
$none = envision_dhl_insure_threshold();
update_option( 'envision_dhl_insure_above_gbp', '1000', false );
$opt = envision_dhl_insure_threshold(); $over = envision_dhl_insured_goods_value( 1000.01 ); $at = envision_dhl_insured_goods_value( 1000 );
update_option( 'envision_dhl_insure_above_gbp', 'abc', false ); $bad = envision_dhl_insure_threshold();
delete_option( 'envision_dhl_insure_above_gbp' );
echo wp_json_encode( array( 'none' => $none, 'opt' => $opt, 'over' => $over, 'at' => $at, 'bad' => $bad ) ), "\n";
"""
    out = clone_php(code, defines={"ENVISION_DHL_ENDPOINT": "http://127.0.0.1:9/quote", "ENVISION_DHL_SECRET": SECRET})
    assert out == {"none": None, "opt": 1000.0, "over": True, "at": False, "bad": None}
    with_const = clone_php('echo wp_json_encode( array( "t" => envision_dhl_insure_threshold() ) ), "\n";',
                           defines={"ENVISION_DHL_ENDPOINT": "http://127.0.0.1:9/quote", "ENVISION_DHL_SECRET": SECRET, "ENVISION_DHL_INSURE_ABOVE_GBP": 250})
    assert with_const == {"t": 250.0}
