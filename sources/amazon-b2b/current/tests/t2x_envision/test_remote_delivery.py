"""envision-shipping.php: a remote UK postcode pays the actual DHL price above the delivery already in the product prices (founder
2026-11-24). PHP CLI with WordPress/WooCommerce stubbed; DHL answers come from the plugin's own transient cache, keyed exactly as
envision_dhl_quote() keys them, so no network call is made."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-shipping.php"


def _php():
    for cand in (os.environ.get("PHP_BIN"), shutil.which("php"), "C:/q/icqa/tools/php/php.exe"):
        if cand and Path(cand).exists():
            return cand
    return None


HARNESS = r"""<?php
define( 'ABSPATH', '/' );
define( 'ENVISION_DHL_ENDPOINT', 'https://example.invalid/exec' );
define( 'ENVISION_DHL_SECRET', 'test-secret' );
$GLOBALS['hooks'] = array(); $GLOBALS['meta'] = array(); $GLOBALS['transients'] = array(); $GLOBALS['posts'] = 0; $GLOBALS['tax_on'] = false;
function add_filter( $h, $f, $p = 10, $a = 1 ) { $GLOBALS['hooks'][ $h ][] = $f; }
function add_action( $h, $f, $p = 10, $a = 1 ) { $GLOBALS['hooks'][ $h ][] = $f; }
function __( $t, $d = '' ) { return $t; }
function esc_html__( $t, $d = '' ) { return $t; }
function esc_html( $t ) { return $t; }
function get_post_meta( $id, $k, $s ) { return $GLOBALS['meta'][ $id ][ $k ] ?? ''; }
function wp_json_encode( $v ) { return json_encode( $v ); }
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function update_option( $k, $v, $autoload = null ) { $GLOBALS['options'][ $k ] = $v; return true; }
function is_user_logged_in() { return ! empty( $GLOBALS['logged_in'] ); }
function wp_strip_all_tags( $t ) { return strip_tags( $t ); }
function get_transient( $k ) { return $GLOBALS['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t ) { $GLOBALS['transients'][ $k ] = $v; return true; }
function wp_generate_uuid4() { return 'u'; }
function wp_remote_retrieve_response_code( $r ) { return 500; }
function wp_remote_retrieve_body( $r ) { return ''; }
function is_wp_error( $r ) { return true; }
function wc_get_weight( $w, $u ) { return $w; }
function get_woocommerce_currency() { return 'GBP'; }
function wc_tax_enabled() { return $GLOBALS['tax_on']; }
class Cust { public function is_vat_exempt() { return ! empty( $GLOBALS['exempt'] ); } public function get_shipping_country() { return $GLOBALS['ship_country'] ?? 'GB'; } }
function esc_url( $u ) { return $u; }
function home_url( $p = '' ) { return 'https://shop.invalid' . $p; }
class FakeCart { public function __construct( public $lines ) {} public function get_cart() { return $this->lines; } public function is_empty() { return ! $this->lines; } }
function WC() { return (object) array( 'cart' => $GLOBALS['cart'] ?? null, 'customer' => new Cust() ); }
class WC_Product {
	public function __construct( public $id, public $kg = 1.0, public $price = 50.0 ) {}
	public function get_id() { return $this->id; } public function get_parent_id() { return 0; }
	public function get_weight() { return $this->kg; } public function get_price( $c = 'view' ) { return $this->price; }
	public function get_length() { return 30; } public function get_width() { return 20; } public function get_height() { return 10; }
	public function get_meta( $k, $s ) { return ''; }
}
class WC_Shipping_Rate {
	public $meta = array();
	public function __construct( public $id = '', public $label = '', public $cost = 0, public $taxes = array(), public $method_id = '', public $instance_id = '' ) {}
	public function add_meta_data( $k, $v ) { $this->meta[ $k ] = $v; }
	public function get_cost() { return $this->cost; } public function get_method_id() { return $this->method_id; }
}
class WC_Tax {
	public static function get_shipping_tax_rates() { return array( 1 => 20 ); }
	public static function calc_shipping_tax( $cost, $rates ) { return array( 1 => round( $cost * 0.2, 2 ) ); }
}
function wp_remote_post( $u, $a = array() ) { $GLOBALS['posts']++; return null; }   // never reached when the cache answers
function wp_remote_get( $u, $a = array() ) { $GLOBALS['posts']++; return null; }
function wp_safe_remote_post( $u, $a = array() ) { $GLOBALS['posts']++; return null; }
function wp_safe_remote_get( $u, $a = array() ) { $GLOBALS['posts']++; return null; }
require $argv[1];

function pkg( $postcode, $lines, $country = 'GB' ) {
	$contents = array();
	foreach ( $lines as $l ) { $contents[] = array( 'data' => new WC_Product( $l[0] ), 'quantity' => $l[1] ); }
	return array( 'contents' => $contents, 'destination' => array( 'country' => $country, 'postcode' => $postcode ) );
}
function answer( $package, $total ) {
	$req = array( 'country' => $package['destination']['country'], 'postcode' => $package['destination']['postcode'], 'lines' => envision_dhl_lines( $package ) );
	$GLOBALS['transients'][ 'envision_dhl_' . md5( wp_json_encode( $req ) ) ] = array( 'quote' => null === $total ? null : array( 'total' => $total, 'service' => 'EXPRESS DOMESTIC' ) );
}
function rate( $package ) {
	$r = envision_dhl_filter_rates( array(), $package )[ ENVISION_FREE_RATE_ID ] ?? null;
	if ( null === $r ) { return null; }                    // no rate at all: the basket goes by quote
	return array( 'label' => $r->label, 'cost' => $r->cost, 'taxes' => $r->taxes, 'included' => $r->meta['shipping_included'] ?? null );
}
$GLOBALS['meta'] = array( 7 => array( 'ff_ship_unit_ex' => '2.50' ), 8 => array( 'ff_ship_unit_ex' => '1.00' ), 9 => array( 'ff_ship_unit_ex' => '' ) );
$basket = array( array( 7, 4 ), array( 8, 2 ) );          // included delivery 4 x 2.50 + 2 x 1.00 = 12.00
$out = array();
$ref = pkg( 'EC1A 1BB', $basket );
answer( $ref, 11.80 );                                     // reference DHL total below the included 12.00
foreach ( array( 'london' => array( 'SW1A 1AA', 11.95 ), 'remote' => array( 'HS1 2XX', 39.60 ), 'just_over' => array( 'IV1 1AA', 12.40 ),
	'no_quote' => array( 'KW1 4YT', null ) ) as $name => $c ) {
	answer( pkg( $c[0], $basket ), $c[1] );
	$out[ $name ] = rate( pkg( $c[0], $basket ) );
}
// carton step: the reference total itself is above what is included, so only the part above the reference is charged
$step = array( array( 7, 5 ) );                            // included 12.50
answer( pkg( 'EC1A 1BB', $step ), 20.00 );
answer( pkg( 'SW1A 1AA', $step ), 20.00 );
answer( pkg( 'ZE1 0AA', $step ), 45.25 );
$out['step_london'] = rate( pkg( 'SW1A 1AA', $step ) );
$out['step_remote'] = rate( pkg( 'ZE1 0AA', $step ) );
// reference quote failed: by quote, never free, even with the remote total known
answer( pkg( 'EC1A 1BB', array( array( 8, 3 ) ) ), null );
answer( pkg( 'HS1 2XX', array( array( 8, 3 ) ) ), 30.00 );
$out['no_reference'] = rate( pkg( 'HS1 2XX', array( array( 8, 3 ) ) ) );
// no postcode yet, outside GB, inside an add to cart
$out['no_postcode'] = rate( pkg( '', $basket ) );
// NL (R21): an ordinary postcode is free, a Wadden island pays the part of DHL's price above the Amsterdam reference
answer( pkg( '1011 AB', $basket, 'NL' ), 11.50 );
answer( pkg( '2491 BG', $basket, 'NL' ), 11.50 );
answer( pkg( '1791 AA', $basket, 'NL' ), 45.00 );
$out['nl'] = rate( pkg( '2491 BG', $basket, 'NL' ) );
$out['nl_island'] = rate( pkg( '1791 AA', $basket, 'NL' ) );
answer( pkg( '9999 ZZ', $basket, 'NL' ), null );
$out['nl_no_quote'] = rate( pkg( '9999 ZZ', $basket, 'NL' ) );
// Northern Ireland: DHL returns no price (R21), so by quote and never free; a forces-mail address is never quoted, even with a cached mainland price
answer( pkg( 'BT1 5AA', $basket ), null );
$out['ni'] = rate( pkg( 'BT1 5AA', $basket ) );
answer( pkg( 'BF1 1AA', $basket ), 11.80 );
$out['bfpo'] = rate( pkg( 'BF1 1AA', $basket ) );
$out['bfpo_is'] = array( envision_dhl_is_bfpo( 'GB', 'BF1 1AA' ), envision_dhl_is_bfpo( 'GB', 'BFPO 57' ), envision_dhl_is_bfpo( 'GB', 'BT1 5AA' ), envision_dhl_is_bfpo( 'NL', 'BF1 1AA' ) );
$GLOBALS['envision_dhl_in_add'] = true;
$out['in_add'] = rate( pkg( 'HS1 2XX', $basket ) );
$GLOBALS['envision_dhl_in_add'] = false;
// VAT on the supplement like any shipping charge
$GLOBALS['tax_on'] = true;
$out['remote_taxed'] = rate( pkg( 'HS1 2XX', $basket ) );
$GLOBALS['exempt'] = true;
$out['remote_exempt'] = rate( pkg( 'HS1 2XX', $basket ) );
$GLOBALS['exempt'] = false;
$GLOBALS['tax_on'] = false;
// a line without delivery in its price keeps the old live-DHL path (the filter does not return the included rate)
$mixed = pkg( 'HS1 2XX', array( array( 7, 1 ), array( 9, 1 ) ) );
$out['mixed_basket_not_included'] = envision_dhl_shipping_included( $mixed );
// NL guest basket (R21b): dark until the option is 'yes'; then no rate for a guest, unchanged for a logged-in trade account and for GB
$out['nl_guest_dark'] = rate( pkg( '2491 BG', $basket, 'NL' ) );
$GLOBALS['options']['envision_nl_guest_by_quote'] = 'yes';
$out['nl_guest_on'] = rate( pkg( '2491 BG', $basket, 'NL' ) );
$out['nl_island_guest_on'] = rate( pkg( '1791 AA', $basket, 'NL' ) );
$GLOBALS['logged_in'] = true;
$out['nl_trade_on'] = rate( pkg( '2491 BG', $basket, 'NL' ) );
$out['nl_trade_island_on'] = rate( pkg( '1791 AA', $basket, 'NL' ) );
$GLOBALS['logged_in'] = false;
$out['gb_guest_on'] = rate( pkg( 'SW1A 1AA', $basket ) );
$pk = $GLOBALS['hooks']['woocommerce_cart_shipping_packages'][0];
$GLOBALS['options']['envision_nl_guest_by_quote'] = 'yes';
$nl = pkg( '2491 BG', $basket, 'NL' ); $gb = pkg( 'SW1A 1AA', $basket );
$out['pkg_guest'] = array_map( fn( $p ) => $p['envision_nl_guest_by_quote'], $pk( array( $nl, $gb ) ) );
$GLOBALS['logged_in'] = true;
$out['pkg_trade'] = array_map( fn( $p ) => $p['envision_nl_guest_by_quote'], $pk( array( $nl ) ) );
$GLOBALS['logged_in'] = false;
$GLOBALS['ship_country'] = 'NL';
$out['html_nl_guest'] = envision_dhl_by_quote_html();
$GLOBALS['ship_country'] = 'GB';
$out['html_gb'] = envision_dhl_by_quote_html();
$GLOBALS['options']['envision_nl_guest_by_quote'] = 'no';
$out['posts'] = $GLOBALS['posts'];
// the basket/checkout note under the delivery line: only for a basket with delivery in its prices
$note = function ( $lines ) { $GLOBALS['cart'] = new FakeCart( pkg( 'SW1A 1AA', $lines )['contents'] ); ob_start(); envision_dhl_remote_note_row(); $GLOBALS['cart'] = null; return ob_get_clean(); };
$out['note_included'] = $note( $basket );
$out['note_mixed'] = $note( array( array( 7, 1 ), array( 9, 1 ) ) );
$out['note_empty'] = $note( array() );
$out['note_hooks'] = array( in_array( 'envision_dhl_remote_note_row', $GLOBALS['hooks']['woocommerce_cart_totals_after_shipping'] ?? array(), true ),
    in_array( 'envision_dhl_remote_note_row', $GLOBALS['hooks']['woocommerce_review_order_after_shipping'] ?? array(), true ) );
echo json_encode( $out );
"""


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    php = _php()
    if php is None:
        pytest.skip("no PHP CLI on this machine")
    script = tmp_path_factory.mktemp("remote") / "case.php"
    script.write_bytes(HARNESS.encode("utf-8"))
    done = subprocess.run([php, str(script), str(PLUGIN)], capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace") + done.stdout.decode("utf-8", "replace")
    return json.loads(done.stdout.decode("utf-8"))


def _free(r):
    return r["cost"] == 0 and r["label"] == "Free delivery" and r["included"] == "yes"


def test_an_ordinary_postcode_stays_free(result):
    assert _free(result["london"])
    assert _free(result["step_london"])


def test_a_remote_postcode_pays_the_actual_dhl_price_above_what_is_included(result):
    r = result["remote"]
    assert r["cost"] == pytest.approx(27.60)                  # 39.60 actual - 12.00 included (reference 11.80 is lower)
    assert r["label"] == "DHL delivery: remote postcode supplement" and r["included"] == "partial"
    assert result["just_over"]["cost"] == pytest.approx(0.40)


def test_carton_steps_are_not_charged_only_the_remote_part(result):
    assert result["step_remote"]["cost"] == pytest.approx(25.25)   # 45.25 - max(12.50 included, 20.00 reference)


def test_anything_unknown_falls_back_to_free_delivery(result):
    for case in ("no_postcode", "nl", "in_add"):
        assert _free(result[case]), case


def test_an_address_dhl_cannot_price_goes_by_quote_never_free(result):
    for case in ("no_quote", "no_reference", "ni", "bfpo", "nl_no_quote"):
        assert result[case] is None, case


def test_a_forces_mail_address_is_recognised_and_nothing_else_is(result):
    assert result["bfpo_is"] == [True, True, False, False]


def test_a_dutch_island_pays_dhls_remote_part_like_a_remote_uk_postcode(result):
    r = result["nl_island"]
    assert r["cost"] == pytest.approx(33.00) and r["included"] == "partial"     # 45.00 - max(12.00 included, 11.50 reference)


def test_the_supplement_carries_vat_like_any_shipping(result):
    r = result["remote_taxed"]
    assert r["cost"] == pytest.approx(27.60) and r["taxes"] == {"1": pytest.approx(5.52)}
    assert result["remote_exempt"]["cost"] == pytest.approx(27.60) and result["remote_exempt"]["taxes"] == []   # VAT-exempt buyer


def test_a_basket_with_a_line_without_delivery_in_its_price_is_not_included(result):
    assert result["mixed_basket_not_included"] is False


def test_no_dhl_call_is_made_when_the_cache_answers(result):
    assert result["posts"] == 0


def test_the_basket_and_checkout_say_a_remote_postcode_may_pay_a_supplement(result):
    assert "remote UK postcode" in result["note_included"] and "DHL delivery supplement" in result["note_included"]
    assert result["note_mixed"] == "" and result["note_empty"] == ""      # priced by quote, or nothing in the basket: no note
    assert result["note_hooks"] == [True, True]                           # classic basket totals and checkout review


def test_an_nl_guest_basket_goes_by_quote_only_when_the_option_is_on(result):
    assert _free(result["nl_guest_dark"])                        # dark by default: today's behaviour
    assert result["nl_guest_on"] is None and result["nl_island_guest_on"] is None
    assert _free(result["nl_trade_on"]) and result["nl_trade_island_on"]["cost"] == pytest.approx(33.00)   # trade accounts keep today's rates
    assert _free(result["gb_guest_on"])                          # GB guests are not affected


def test_the_nl_guest_cart_says_what_the_ruling_says_and_gb_keeps_its_wording(result):
    assert "For delivery to the Netherlands we confirm your order by quote." in result["html_nl_guest"]
    assert "Delivery by quote." in result["html_gb"] and "Netherlands" not in result["html_gb"]


def test_the_guest_verdict_is_part_of_the_package_so_a_login_recalculates(result):
    assert result["pkg_guest"] == [1, 0] and result["pkg_trade"] == [0]
