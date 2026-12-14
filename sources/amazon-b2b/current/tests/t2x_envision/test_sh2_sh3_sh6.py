"""Final-QA fixes SH-2, SH-3 and SH-6 (Master Controller ruling, 3 Dec 2026). PHP CLI with WordPress/WooCommerce stubbed.

SH-2  a DHL outage (timeout, rate limit, unusable answer) must neither undercharge nor dead-end an ordinary mainland buyer whose delivery is
      already in the price: one retry, then a durable carrier verdict for the EXACT full postcode (never an area or list inference), else checkout stays closed with the phone number.
SH-3  the "on its way" email goes only for a paid order in Processing or Completed; any other status saves the number and tells staff why.
SH-6  the insured value stored on the order is the quote's own line-value sum, not the order subtotal.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins"
SHIPPING = MU / "envision-shipping.php"
TRACKING = MU / "envision-dhl-tracking.php"
PHONE = "020 4646 7221"


def _php():
    for cand in (os.environ.get("PHP_BIN"), shutil.which("php"), "C:/q/icqa/tools/php/php.exe"):
        if cand and Path(cand).exists():
            return cand
    return None


def _run(tmp_path_factory, name: str, harness: str, plugin: Path) -> dict:
    php = _php()
    if php is None:
        pytest.skip("no PHP CLI on this machine")
    script = tmp_path_factory.mktemp(name) / "case.php"
    script.write_bytes(harness.encode("utf-8"))
    done = subprocess.run([php, str(script), str(plugin)], capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace") + done.stdout.decode("utf-8", "replace")
    return json.loads(done.stdout.decode("utf-8"))


# --------------------------------------------------------------------------------------------------------------------- SH-2 + SH-6
SHIPPING_HARNESS = r"""<?php
define( 'ABSPATH', '/' );
define( 'ENVISION_DHL_ENDPOINT', 'https://example.invalid/exec' );
define( 'ENVISION_DHL_SECRET', 'test-secret' );
$GLOBALS['hooks'] = array(); $GLOBALS['meta'] = array(); $GLOBALS['transients'] = array(); $GLOBALS['posts'] = 0; $GLOBALS['tax_on'] = false;
$GLOBALS['script'] = array(); $GLOBALS['logs'] = array(); $GLOBALS['options'] = array();
function add_filter( $h, $f, $p = 10, $a = 1 ) { $GLOBALS['hooks'][ $h ][] = $f; }
function add_action( $h, $f, $p = 10, $a = 1 ) { $GLOBALS['hooks'][ $h ][] = $f; }
function __( $t, $d = '' ) { return $t; }
function esc_html__( $t, $d = '' ) { return $t; }
function esc_html( $t ) { return $t; }
function sanitize_text_field( $t ) { return $t; }
function get_post_meta( $id, $k, $s ) { return $GLOBALS['meta'][ $id ][ $k ] ?? ''; }
function wp_json_encode( $v ) { return json_encode( $v ); }
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function update_option( $k, $v, $autoload = null ) { $GLOBALS['options'][ $k ] = $v; $GLOBALS['autoload'][ $k ] = $autoload; return true; }
function is_user_logged_in() { return false; }
function wp_strip_all_tags( $t ) { return strip_tags( $t ); }
function get_transient( $k ) { return $GLOBALS['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t ) { $GLOBALS['transients'][ $k ] = $v; return true; }
function wp_generate_uuid4() { return 'u'; }
class WP_Error { public function __construct( public $code = '', public $msg = '' ) {} public function get_error_code() { return $this->code; } }
function is_wp_error( $r ) { return $r instanceof WP_Error; }
function wp_remote_retrieve_response_code( $r ) { return $r['code']; }
function wp_remote_retrieve_body( $r ) { return $r['body']; }
function wp_remote_retrieve_header( $r, $h ) { return ''; }
function wc_get_weight( $w, $u ) { return $w; }
function get_woocommerce_currency() { return 'GBP'; }
function wc_tax_enabled() { return false; }
class Cust { public function is_vat_exempt() { return false; } public function get_shipping_country() { return 'GB'; } }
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
class FakeLogger { public function warning( $m, $c = array() ) { $GLOBALS['logs'][] = $m; } }
function wc_get_logger() { return new FakeLogger(); }
// The engine, scripted: each entry is the next answer ( code, body ) or a WP_Error. An empty script means a timeout.
function wp_remote_post( $u, $a = array() ) {
	$GLOBALS['posts']++;
	$next = array_shift( $GLOBALS['script'] );
	return null === $next ? new WP_Error( 'http_request_failed', 'timeout' ) : ( is_array( $next ) ? $next : $next );
}
function wp_remote_get( $u, $a = array() ) { return new WP_Error( 'unexpected', 'get' ); }
function good( $total ) { return array( 'code' => 200, 'body' => json_encode( array( 'ok' => true, 'total' => $total, 'currency' => 'GBP', 'service' => 'ECONOMY SELECT' ) ) ); }
require $argv[1];

function pkg( $postcode, $lines, $country = 'GB' ) {
	$contents = array();
	foreach ( $lines as $l ) { $contents[] = array( 'data' => new WC_Product( $l[0] ), 'quantity' => $l[1] ); }
	return array( 'contents' => $contents, 'destination' => array( 'country' => $country, 'postcode' => $postcode ) );
}
function drop_quotes() { foreach ( array_keys( $GLOBALS['transients'] ) as $k ) { if ( 0 === strpos( $k, 'envision_dhl_' ) ) { unset( $GLOBALS['transients'][ $k ] ); } } }
function try_rate( $postcode, $script ) {      // a fresh request: no cached quotes, the stored verdicts kept, the engine answering as scripted
	drop_quotes(); $GLOBALS['script'] = $script; $GLOBALS['posts'] = 0; $GLOBALS['logs'] = array();
	$GLOBALS['envision_dhl_unavailable'] = false; $GLOBALS['envision_dhl_last_outage'] = false;
	$r = envision_dhl_filter_rates( array(), pkg( $postcode, $GLOBALS['basket'] ) );
	$free = $r[ ENVISION_FREE_RATE_ID ] ?? null;
	return array( 'rates' => count( $r ), 'cost' => $free ? $free->cost : null, 'posts' => $GLOBALS['posts'], 'logs' => $GLOBALS['logs'],
		'unavailable' => ! empty( $GLOBALS['envision_dhl_unavailable'] ), 'html' => envision_dhl_by_quote_html() );
}
$GLOBALS['meta'] = array( 7 => array( 'ff_ship_unit_ex' => '2.50' ), 8 => array( 'ff_ship_unit_ex' => '1.00' ) );
$GLOBALS['basket'] = array( array( 7, 4 ), array( 8, 2 ) );          // included delivery 12.00
$timeout = new WP_Error( 'http_request_failed', 'cURL error 28: timed out' );
$limited = array( 'code' => 429, 'body' => 'rate limited' );
$junk    = array( 'code' => 200, 'body' => '<html>Service invoked too many times</html>' );
$nopric  = array( 'code' => 200, 'body' => json_encode( array( 'ok' => false ) ) );
$out = array();
// a real answer stores a durable verdict for that exact full postcode: SW1A 1AA ordinary, HS1 2XX remote, M1 1AA ordinary, M1 2BB remote
$out['learn_sw'] = try_rate( 'SW1A 1AA', array( good( 11.80 ), good( 11.80 ) ) );                       // actual, then the reference EC1A 1BB
$out['learn_hs'] = try_rate( 'HS1 2XX', array( good( 39.60 ), good( 11.80 ) ) );
$out['learn_m_ordinary'] = try_rate( 'M1 1AA', array( good( 11.80 ), good( 11.80 ) ) );
$out['learn_m_remote'] = try_rate( 'M1 2BB', array( good( 39.60 ), good( 11.80 ) ) );
// outage cases
$out['timeout_known_ordinary'] = try_rate( 'SW1A 1AA', array( $timeout, $timeout ) );                  // the same full postcode: durable ordinary verdict
$out['timeout_nospace_lower'] = try_rate( 'sw1a1aa', array( $timeout, $timeout ) );                    // same postcode, other spelling
$out['rate_limit_then_ok'] = try_rate( 'SW1A 2BB', array( $limited, good( 11.80 ), good( 11.80 ) ) );  // the retry succeeds: a real answer, no fallback
$out['junk_then_ok'] = try_rate( 'SW1A 2BB', array( $junk, good( 11.95 ), good( 11.80 ) ) );
$out['limit_twice_known'] = try_rate( 'SW1A 1AA', array( $limited, $limited ) );
$out['junk_twice_known'] = try_rate( 'SW1A 1AA', array( $junk, $junk ) );
$out['http500_known'] = try_rate( 'SW1A 1AA', array( array( 'code' => 500, 'body' => '' ), array( 'code' => 503, 'body' => '' ) ) );
$out['sibling_first_seen'] = try_rate( 'SW1A 9ZZ', array( $timeout, $timeout ) );                      // same district as an ordinary one, never priced: closed (SH-2 round 3)
$out['remote_inside_ordinary_district'] = try_rate( 'M1 7ZZ', array( $timeout, $timeout ) );           // M1 1AA ordinary on record, M1 7ZZ unknown (could be remote): closed, never a zero supplement
$out['m_ordinary_outage'] = try_rate( 'M1 1AA', array( $timeout, $timeout ) );
$out['m_remote_outage'] = try_rate( 'M1 2BB', array( $timeout, $timeout ) );                           // priced remote by DHL: closed
$out['timeout_unknown_area'] = try_rate( 'KW1 4YT', array( $timeout, $timeout ) );                     // never priced: closed, phone shown
$out['timeout_remote_area'] = try_rate( 'HS1 2XX', array( $timeout, $timeout ) );                      // priced remote: never free
$out['reference_down'] = try_rate( 'SW1A 1AA', array( good( 11.95 ), $timeout, $timeout ) );           // actual fine, reference down twice: the postcode's own ordinary verdict
$out['reference_down_unseen'] = try_rate( 'KW1 4YT', array( good( 11.95 ), $timeout, $timeout ) );     // same but no verdict: closed
$out['definitive_no_price'] = try_rate( 'KW1 4YT', array( $nopric ) );                                // {"ok":false}: no retry, plain by quote, no outage notice
$out['ni_outage'] = try_rate( 'BT1 5AA', array( $timeout, $timeout ) );                               // Northern Ireland never has a verdict
$out['bfpo'] = try_rate( 'BF1 1AA', array() );
// poisoning: a remote postcode priced for a basket whose included delivery exceeds the remote total must still be stored as remote
$GLOBALS['basket'] = array( array( 7, 40 ) );                                                            // included 100.00, above DHL's remote price below
$out['learn_remote_big_basket'] = try_rate( 'ZE1 0AA', array( good( 45.00 ), good( 11.80 ) ) );          // supplement 0 for this basket, yet the postcode is remote
$GLOBALS['basket'] = array( array( 8, 1 ) );                                                             // a small basket, little delivery in its price
$out['remote_big_then_small_outage'] = try_rate( 'ZE1 0AA', array( $timeout, $timeout ) );              // must not be free
$GLOBALS['basket'] = array( array( 7, 4 ), array( 8, 2 ) );
// newest real answer wins: ordinary then remote the same day -> closed; an old ordinary replaced by remote -> closed
$out['learn_e_ordinary'] = try_rate( 'E1 1AA', array( good( 11.80 ), good( 11.80 ) ) );
$out['learn_e_remote'] = try_rate( 'E1 1AA', array( good( 39.60 ), good( 11.80 ) ) );
$out['e_outage'] = try_rate( 'E1 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'N1 1AA' ) ] = 'O:' . ( time() - 2 * 86400 );
$out['learn_n_remote_over_old'] = try_rate( 'N1 1AA', array( good( 39.60 ), good( 11.80 ) ) );
$out['n_outage'] = try_rate( 'N1 1AA', array( $timeout, $timeout ) );
// expiry, future dating, garbage: no evidence
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB1 1AA' ) ] = 'O:' . ( time() - ENVISION_DHL_VERDICT_SECONDS - 60 );
$out['expired_verdict'] = try_rate( 'AB1 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB2 1AA' ) ] = 'O:' . ( time() - ENVISION_DHL_VERDICT_SECONDS + 3600 );
$out['almost_expired_verdict'] = try_rate( 'AB2 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB3 1AA' ) ] = 'O:' . ( time() + 7200 );
$out['future_verdict'] = try_rate( 'AB3 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB6 1AA' ) ] = 'O:' . ( time() + 1 );
$out['future1_verdict'] = try_rate( 'AB6 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB7 1AA' ) ] = 'O:' . ( time() + 299 );
$out['future299_verdict'] = try_rate( 'AB7 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB4 1AA' ) ] = 'O:abc';
$out['garbage_verdict'] = try_rate( 'AB4 1AA', array( $timeout, $timeout ) );
$GLOBALS['options'][ envision_dhl_verdict_key( 'GB', 'AB5 1AA' ) ] = true;
$out['bool_verdict'] = try_rate( 'AB5 1AA', array( $timeout, $timeout ) );
// the verdict is stored in a non-autoloaded option
$out['autoload_flag'] = $GLOBALS['autoload'][ envision_dhl_verdict_key( 'GB', 'SW1A 1AA' ) ] ?? 'unset';
// an entry cached before the outage flag existed ({'quote':null} only) is a temporary failure: closed, notice, log
drop_quotes();
$pk = pkg( 'DG1 1AA', $GLOBALS['basket'] );
$GLOBALS['transients'][ 'envision_dhl_' . md5( wp_json_encode( array( 'country' => 'GB', 'postcode' => 'DG1 1AA', 'lines' => envision_dhl_lines( $pk ) ) ) ) ] = array( 'quote' => null );
$GLOBALS['logs'] = array(); $GLOBALS['envision_dhl_unavailable'] = false;
$r = envision_dhl_filter_rates( array(), $pk );
$out['legacy_null'] = array( 'rates' => count( $r ), 'cost' => null, 'unavailable' => ! empty( $GLOBALS['envision_dhl_unavailable'] ), 'html' => envision_dhl_by_quote_html(), 'logs' => $GLOBALS['logs'], 'posts' => 0 );
// outage on postcodes that can never carry a verdict: even after a (synthetic) ordinary real answer
foreach ( array( 'PO30 1AA' => 'wight', 'IM1 1AA' => 'man', 'JE2 3AA' => 'jersey', 'GY1 1AA' => 'guernsey', 'TR21 0AA' => 'scilly', 'BT1 5AA' => 'ni' ) as $pc => $name ) {
	$out[ 'taught_' . $name ] = try_rate( $pc, array( good( 11.80 ), good( 11.80 ) ) );                     // DHL "priced it ordinary"
	$out[ 'excluded_' . $name ] = try_rate( $pc, array( $timeout, $timeout ) );
}
// malformed values are closed and never borrow the verdict of a well-formed postcode
$out['learn_ls_ordinary'] = try_rate( 'LS1 4AB', array( good( 11.80 ), good( 11.80 ) ) );
foreach ( array( 'LS1' => 'short', 'LS1 4AB9' => 'long', 'L$S1 4AB' => 'symbol', 'LS1 4AB; DROP' => 'inject', 'LS1 4A' => 'inward', 'LS1 4CC' => 'badletters', 'x' => 'x', 'LS01 4AB' => 'leading_zero', 'LS99 4AB' => 'unseen_valid_shape' ) as $pc => $name ) {
	$out[ 'excluded_' . $name ] = try_rate( $pc, array( $timeout, $timeout ) );
}
// learn-then-outage on values that are not real districts: DHL "prices" them ordinary once, no verdict may be stored
$count_verdicts = function () { return count( array_filter( array_keys( $GLOBALS['options'] ), function ( $k ) { return 0 === strpos( $k, ENVISION_DHL_VERDICT_PREFIX ); } ) ); };
$out['stored_before_zero'] = $count_verdicts();
foreach ( array( 'LS01 4AB' => 'ls01', 'LS0 4AB' => 'ls0', 'LS00 4AB' => 'ls00' ) as $pc => $name ) {
	$out[ 'learn_' . $name ] = try_rate( $pc, array( good( 11.80 ), good( 11.80 ) ) );
	$out[ 'stored_' . $name ] = $count_verdicts();
	$out[ 'outage_' . $name ] = try_rate( $pc, array( $timeout, $timeout ) );
}
// learn-then-outage on shapes that are not real UK outward codes or Dutch postcodes: no verdict row, closed
$before = $count_verdicts();
foreach ( array( 'Q1 1AA' => 'q1', 'AI1 1AA' => 'ai1', 'LS1Z 4AB' => 'ls1z', 'XY1 1AA' => 'xy1', 'VA1 1AA' => 'va1', 'AZ1 1AA' => 'az1', 'A9I 1AA' => 'a9i' ) as $pc => $name ) {
	$out[ 'learn_' . $name ] = try_rate( $pc, array( good( 11.80 ), good( 11.80 ) ) );
	$out[ 'outage_' . $name ] = try_rate( $pc, array( $timeout, $timeout ) );
}
$out['stored_after_bad_shapes'] = $count_verdicts() - $before;
foreach ( array( '0000 AA', '0999 AB', '1011 SA', '1011 SD', '1011 SS', '1011 FA', '1011 AQ', '1011 YY', '10111 AB' ) as $pc ) {
	envision_dhl_verdict_remember( 'NL', $pc, 11.80, 11.80 );
}
$out['stored_after_bad_nl'] = $count_verdicts() - $before - $out['stored_after_bad_shapes'];
envision_dhl_verdict_remember( 'NL', '1011 AB', 11.80, 11.80 );
$out['nl_good_stored'] = envision_dhl_verdict_ordinary( 'NL', '1011AB' );
$out['nl_bad_ordinary'] = envision_dhl_verdict_ordinary( 'NL', '1011 SA' ) || envision_dhl_verdict_ordinary( 'NL', '0000 AA' );
$out['norm_valid'] = array_map( function ( $p ) { return envision_dhl_postcode_norm( 'GB', $p ); }, array( 'SW1A 1AA', 'EC1A 1BB', 'W1A 0AX', 'M1 1AE', 'B33 8TH', 'CR2 6XH', 'DN55 1PT', 'LS1 4AB', 'E1W 1AA', 'N1C 4AG' ) );
$out['ls_exact_again'] = try_rate( 'LS1 4AB', array( $timeout, $timeout ) );
$out['norm'] = array();
foreach ( array( array( 'GB', 'SW1A 1AA' ), array( 'GB', 'sw1a1aa' ), array( 'GB', 'BT1 5AA' ), array( 'GB', 'IM1 1AA' ), array( 'GB', 'PO30 1AA' ), array( 'GB', 'PO29 1AA' ), array( 'GB', 'TR21 0AA' ), array( 'GB', 'TR26 1AA' ), array( 'GB', 'BF1 1AA' ), array( 'GB', 'L$S1 4AB' ), array( 'NL', '1011 AB' ), array( 'NL', '1011AB' ), array( 'NL', '101 AB' ), array( 'GB', '' ) ) as $c ) {
	$out['norm'][ $c[0] . '|' . $c[1] ] = envision_dhl_postcode_norm( $c[0], $c[1] );
}
class FakeDb { public $options = 'wp_options'; public $sql = array(); public function esc_like( $s ) { return addcslashes( $s, '_%\\' ); } public function prepare( $q, ...$a ) { return vsprintf( str_replace( '%s', "'%s'", str_replace( '%d', '%d', $q ) ), $a ); } public function query( $q ) { $this->sql[] = $q; return 0; } }
$wpdb = new FakeDb(); envision_dhl_verdict_prune(); $out['prune_sql'] = $wpdb->sql;
$out['ok_path'] = try_rate( 'SW1A 2BB', array( good( 11.95 ), good( 11.80 ) ) );
$out['ok_posts_stay_two'] = $out['ok_path']['posts'];
// SH-6: the insured value is the quote's line-value sum
class FakeItem { public function __construct( public $product, public $qty ) {} public function get_product() { return $this->product; } public function get_quantity() { return $this->qty; } }
class WC_Order {
	public $meta = array();
	public function __construct( public $items, public $subtotal ) {}
	public function get_items() { return $this->items; } public function get_subtotal() { return $this->subtotal; }
	public function get_shipping_methods() { return array( new FakeShip() ); }
	public function update_meta_data( $k, $v ) { $this->meta[ $k ] = $v; }
	public function get_meta( $k ) { return $this->meta[ $k ] ?? ''; }
}
class FakeShip { public function get_method_id() { return ENVISION_DHL_METHOD; } public function get_meta( $k ) { return ''; } public function get_instance_id() { return 0; } }
$GLOBALS['options']['envision_dhl_insure_above_gbp'] = '100';
$a = new WC_Product( 1, 1.0, 50.00 ); $b = new WC_Product( 2, 1.0, 20.00 ); $c = new WC_Product( 3, 1.0, 9.99 );
$order = new WC_Order( array( new FakeItem( $a, 3 ), new FakeItem( $b, 2 ) ), 99.00 );                // goods 190.00; a coupon took the subtotal to 99.00
envision_dhl_stamp_order( $order );
$quote_lines = envision_dhl_lines( array( 'contents' => array( array( 'data' => $a, 'quantity' => 3 ), array( 'data' => $b, 'quantity' => 2 ) ) ) );
$out['sh6'] = array( 'stored' => $order->meta['_envision_dhl_insured_value'], 'insured' => $order->meta['_envision_dhl_insured'], 'quote_sum' => envision_dhl_lines_value( $quote_lines ) );
$small = new WC_Order( array( new FakeItem( $c, 3 ) ), 2000.00 );                                      // goods 29.97 under the threshold even though a fee lifted the subtotal
envision_dhl_stamp_order( $small );
$out['sh6_small'] = array( 'stored' => $small->meta['_envision_dhl_insured_value'], 'insured' => $small->meta['_envision_dhl_insured'] );
$gone = new WC_Order( array( new FakeItem( null, 1 ) ), 120.00 );                                       // a deleted product: the subtotal is the only figure left
envision_dhl_stamp_order( $gone );
$out['sh6_gone'] = array( 'stored' => $gone->meta['_envision_dhl_insured_value'], 'insured' => $gone->meta['_envision_dhl_insured'] );
echo json_encode( $out );
"""


@pytest.fixture(scope="module")
def ship(tmp_path_factory):
    return _run(tmp_path_factory, "sh2", SHIPPING_HARNESS, SHIPPING)


def _free(r):
    return r["cost"] == 0 and r["rates"] == 1 and not r["unavailable"]


def _closed(r, logged=True):
    assert r["rates"] == 0 and r["cost"] is None, r
    assert r["unavailable"] is True
    assert PHONE in r["html"] and "Delivery by quote" in r["html"] and "href" in r["html"], r["html"]   # phone number and the enquiry link, never an empty page
    if logged:                                                                                            # one log line per area per request: a repeat in the same run is not logged twice
        assert any("checkout closed" in line for line in r["logs"]), r["logs"]


def test_a_real_answer_is_free_for_ordinary_and_priced_for_remote_and_stores_a_verdict(ship):
    assert _free(ship["learn_sw"]) and ship["learn_sw"]["posts"] == 2
    assert ship["learn_hs"]["cost"] == pytest.approx(27.60) and ship["learn_hs"]["posts"] == 2
    assert ship["autoload_flag"] is False                                      # a durable option, never autoloaded


def test_a_timeout_retries_once_then_the_exact_postcodes_ordinary_verdict_keeps_delivery_free(ship):
    for case in ("timeout_known_ordinary", "timeout_nospace_lower", "m_ordinary_outage"):
        r = ship[case]
        assert _free(r) and r["posts"] == 2, case                              # the first call and exactly one retry
        assert not any("1AA" in line for line in r["logs"]), r["logs"]         # the log carries the outward code only
    for case in ("timeout_known_ordinary", "m_ordinary_outage"):               # one log line per area per request run: the spelling variant repeats the first
        assert any("durable ordinary carrier verdict" in line for line in ship[case]["logs"]), ship[case]["logs"]


@pytest.mark.parametrize("case", ["limit_twice_known", "junk_twice_known", "http500_known"])
def test_rate_limit_unusable_answer_and_server_error_behave_like_a_timeout(ship, case):
    assert _free(ship[case]) and ship[case]["posts"] == 2


@pytest.mark.parametrize("case", ["rate_limit_then_ok", "junk_then_ok"])
def test_the_retry_that_succeeds_gives_the_real_answer_not_the_fallback(ship, case):
    r = ship[case]
    assert _free(r) and r["posts"] == 3 and r["logs"] == []                    # actual (2 calls) + reference, nothing logged as an outage


def test_the_reference_quote_failing_uses_only_the_postcodes_own_verdict(ship):
    assert _free(ship["reference_down"]) and ship["reference_down"]["posts"] == 3
    _closed(ship["reference_down_unseen"], logged=False)                      # the KW1 line was already logged by an earlier case in this run


@pytest.mark.parametrize("case", ["sibling_first_seen", "remote_inside_ordinary_district"])
def test_a_first_seen_postcode_in_an_ordinary_district_stays_closed_never_a_zero_supplement(ship, case):
    _closed(ship[case], logged=case == "sibling_first_seen")                   # SH-2 round 3: no inference from the district or outward code (M1 line already logged)
    assert ship[case]["posts"] == 2


def test_an_area_never_priced_keeps_checkout_closed_with_the_phone_number(ship):
    _closed(ship["timeout_unknown_area"])
    assert ship["timeout_unknown_area"]["posts"] == 2


@pytest.mark.parametrize("case", ["timeout_remote_area", "m_remote_outage"])
def test_a_postcode_dhl_priced_remote_is_never_made_free_by_an_outage(ship, case):
    _closed(ship[case], logged=False)                                          # one log line per area per run: the area was already logged


def test_northern_ireland_and_forces_mail_never_have_a_verdict(ship):
    _closed(ship["ni_outage"])
    assert ship["bfpo"]["rates"] == 0 and ship["bfpo"]["cost"] is None and ship["bfpo"]["posts"] == 0


def test_an_engine_answer_of_no_price_is_not_retried_and_is_not_called_an_outage(ship):
    r = ship["definitive_no_price"]
    assert r["rates"] == 0 and r["posts"] == 1 and r["unavailable"] is False
    assert "Delivery by quote" in r["html"] and PHONE in r["html"]               # the generic by-quote line also carries the number
    assert "could not confirm" not in r["html"]


def test_a_remote_verdict_learned_from_a_basket_with_a_big_included_delivery_is_still_remote(ship):
    assert ship["learn_remote_big_basket"]["cost"] == 0 and ship["learn_remote_big_basket"]["rates"] == 1   # this basket's own supplement really is zero
    _closed(ship["remote_big_then_small_outage"])                                                           # but the postcode is stored as remote: a cheaper basket is never made free


def test_the_newest_real_answer_replaces_the_verdict(ship):
    _closed(ship["e_outage"])                                                  # ordinary, then remote the same day
    _closed(ship["n_outage"])                                                  # an old ordinary replaced by a remote answer


@pytest.mark.parametrize("case", ["expired_verdict", "future_verdict", "future1_verdict", "future299_verdict", "garbage_verdict", "bool_verdict"])
def test_an_expired_future_dated_or_unreadable_verdict_is_no_evidence(ship, case):
    _closed(ship[case])


def test_a_verdict_just_inside_the_maximum_age_still_counts(ship):
    assert _free(ship["almost_expired_verdict"])


def test_a_failure_cached_before_the_outage_flag_existed_is_treated_as_temporary(ship):
    _closed(ship["legacy_null"])


@pytest.mark.parametrize("name", ["wight", "man", "jersey", "guernsey", "scilly", "ni"])
def test_islands_ni_and_crown_dependencies_never_get_a_verdict_even_if_dhl_priced_them_ordinary(ship, name):
    assert ship["taught_" + name]["rates"] in (0, 1)                           # the real answer itself is whatever the quote says
    _closed(ship["excluded_" + name], logged=name != "ni")


@pytest.mark.parametrize("name", ["short", "long", "symbol", "inject", "inward", "badletters", "x", "leading_zero", "unseen_valid_shape"])
def test_a_malformed_or_unseen_postcode_is_closed_and_never_borrows_another_verdict(ship, name):
    assert _free(ship["learn_ls_ordinary"])
    _closed(ship["excluded_" + name], logged=name not in ("short", "long", "symbol", "inject", "inward", "badletters", "x"))   # an unparseable value has no area to log under


@pytest.mark.parametrize("name", ["ls01", "ls0", "ls00"])
def test_a_leading_zero_or_zero_district_never_gets_a_verdict_even_if_dhl_priced_it(ship, name):
    assert ship["learn_" + name]["rates"] == 1                                 # the real answer itself is whatever the quote says
    _closed(ship["outage_" + name], logged=False)                              # learn-then-outage stays closed


def test_leading_zero_values_store_nothing(ship):
    assert ship["stored_ls00"] == ship["stored_ls01"] == ship["stored_ls0"] == ship["stored_before_zero"]   # no new verdict row for any of them


@pytest.mark.parametrize("name", ["q1", "ai1", "ls1z", "xy1", "va1", "az1", "a9i"])
def test_a_shape_that_is_not_a_real_uk_outward_code_never_gets_a_verdict(ship, name):
    _closed(ship["outage_" + name], logged=False)


def test_bad_uk_shapes_and_bad_dutch_values_store_nothing(ship):
    assert ship["stored_after_bad_shapes"] == 0 and ship["stored_after_bad_nl"] == 0
    assert ship["nl_good_stored"] is True and ship["nl_bad_ordinary"] is False


def test_real_uk_outward_forms_all_normalise(ship):
    assert all(v.startswith("GB:") for v in ship["norm_valid"]), ship["norm_valid"]


def test_the_exact_postcode_that_was_priced_still_works_after_the_malformed_ones(ship):
    assert _free(ship["ls_exact_again"])


def test_the_normalised_postcode_key(ship):
    n = ship["norm"]
    assert n["GB|SW1A 1AA"] == "GB:SW1A1AA" == n["GB|sw1a1aa"]
    assert n["NL|1011 AB"] == "NL:1011AB" == n["NL|1011AB"]
    for k in ("GB|BT1 5AA", "GB|IM1 1AA", "GB|PO30 1AA", "GB|TR21 0AA", "GB|BF1 1AA", "GB|L$S1 4AB", "NL|101 AB", "GB|"):
        assert n[k] == "", k
    assert n["GB|PO29 1AA"] == "GB:PO291AA" and n["GB|TR26 1AA"] == "GB:TR261AA"


def test_old_verdicts_are_pruned_with_one_bounded_query(ship):
    assert len(ship["prune_sql"]) == 1
    sql = ship["prune_sql"][0]
    assert sql.startswith("DELETE FROM wp_options WHERE option_name LIKE 'envision\\_dhl\\_pc\\_%'") or "envision" in sql and "DELETE FROM" in sql


def test_a_healthy_engine_makes_exactly_two_calls_and_no_log_line(ship):
    assert ship["ok_posts_stay_two"] == 2 and ship["ok_path"]["logs"] == []


def test_the_outage_notice_says_why(ship):
    assert "could not confirm the delivery price" in ship["timeout_unknown_area"]["html"]


# SH-6
def test_the_insured_value_is_the_quotes_line_value_sum_not_the_subtotal(ship):
    s = ship["sh6"]
    assert s["stored"] == pytest.approx(190.00) and s["quote_sum"] == pytest.approx(190.00) and s["insured"] == "yes"
    small = ship["sh6_small"]
    assert small["stored"] == pytest.approx(29.97) and small["insured"] == "no"


def test_a_deleted_product_falls_back_to_the_subtotal(ship):
    assert ship["sh6_gone"]["stored"] == pytest.approx(120.00) and ship["sh6_gone"]["insured"] == "yes"


# --------------------------------------------------------------------------------------------------------------------- SH-3
TRACKING_HARNESS = r"""<?php
define( 'ABSPATH', '/' );
define( 'ENVISION_DHL_TRACKING_TEST', true );
function add_action( $h, $f, $p = 10, $a = 1 ) {}
function esc_html( $t ) { return $t; } function esc_attr( $t ) { return $t; } function esc_url( $t ) { return $t; } function esc_textarea( $t ) { return $t; }
function current_user_can( $c ) { return true; }
function wp_verify_nonce( $n, $a ) { return true; }
function sanitize_text_field( $t ) { return $t; } function sanitize_textarea_field( $t ) { return $t; } function wp_unslash( $t ) { return $t; }
$GLOBALS['order'] = null;
function wc_get_order( $id ) { return $GLOBALS['order']; }
class WC_Admin_Meta_Boxes { public static $errors = array(); public static function add_error( $m ) { self::$errors[] = $m; } }
class Ord {
	public $meta = array(); public $notes = array();
	public function __construct( public $status ) {}
	public $paid = true;
	public function get_status() { return $this->status; }
	public function is_paid() { return $this->paid; }
	public function get_meta( $k, $s = true ) { return $this->meta[ $k ] ?? ''; }
	public function update_meta_data( $k, $v ) { $this->meta[ $k ] = $v; } public function delete_meta_data( $k ) { unset( $this->meta[ $k ] ); }
	public function save() {}
	public function add_order_note( $note, $customer = 0, $by_user = false ) { $this->notes[] = array( 'note' => $note, 'customer' => (int) $customer ); }
}
require $argv[1];
$out = array();
foreach ( array( 'processing', 'completed', 'wc-processing', 'on-hold', 'pending', 'failed', 'cancelled', 'refunded', 'draft', 'checkout-draft', '', 'unpaid-processing', 'unpaid-completed' ) as $status ) {
	foreach ( array( 'notify', 'silent' ) as $mode ) {
		WC_Admin_Meta_Boxes::$errors = array();
		$unpaid = 0 === strpos( $status, 'unpaid-' );
		$GLOBALS['order'] = new Ord( $unpaid ? substr( $status, 7 ) : $status );
		$GLOBALS['order']->paid = ! $unpaid;
		$_POST = array( 'woocommerce_meta_nonce' => 'n', Envision_DHL_Tracking::FIELD => 'JD0123456789' );
		if ( 'notify' === $mode ) { $_POST[ Envision_DHL_Tracking::NOTIFY ] = '1'; }
		Envision_DHL_Tracking::save( 1 );
		$o = $GLOBALS['order'];
		ob_start(); Envision_DHL_Tracking::admin_field( $o ); $box = ob_get_clean();
		$out[ $status . '|' . $mode ] = array(
			'saved' => Envision_DHL_Tracking::numbers( $o ),
			'customer_notes' => array_values( array_filter( array_column( $o->notes, 'customer' ) ) ),
			'private_notes' => array_values( array_map( fn( $n ) => $n['note'], array_filter( $o->notes, fn( $n ) => 0 === $n['customer'] ) ) ),
			'staff_errors' => WC_Admin_Meta_Boxes::$errors,
			'box_checked' => false !== strpos( $box, 'checked="checked"' ), 'box_disabled' => false !== strpos( $box, 'disabled="disabled"' ),
		);
	}
}
echo json_encode( $out );
"""

SHIPPABLE = ["processing", "completed", "wc-processing"]
HELD = ["on-hold", "pending", "failed", "cancelled", "refunded", "draft", "checkout-draft", "", "unpaid-processing", "unpaid-completed"]


@pytest.fixture(scope="module")
def track(tmp_path_factory):
    return _run(tmp_path_factory, "sh3", TRACKING_HARNESS, TRACKING)


@pytest.mark.parametrize("status", SHIPPABLE)
def test_a_paid_dispatchable_order_gets_the_on_its_way_email(track, status):
    r = track[status + "|notify"]
    assert r["saved"] == ["JD0123456789"] and r["customer_notes"] == [1] and r["staff_errors"] == []
    assert r["box_checked"] and not r["box_disabled"]


@pytest.mark.parametrize("status", HELD)
def test_any_other_status_saves_the_number_but_sends_no_customer_email_and_says_why(track, status):
    r = track[status + "|notify"]
    assert r["saved"] == ["JD0123456789"], "the number is still saved"
    assert r["customer_notes"] == [], f"no customer email for status {status!r}"
    assert len(r["private_notes"]) == 1 and "No \"on its way\" email was sent" in r["private_notes"][0]
    assert len(r["staff_errors"]) == 1 and "Processing or Completed" in r["staff_errors"][0]
    assert r["box_disabled"] and not r["box_checked"]


@pytest.mark.parametrize("status", SHIPPABLE + HELD)
def test_with_the_notify_box_off_nothing_is_emailed_and_no_warning_is_raised(track, status):
    r = track[status + "|silent"]
    assert r["saved"] == ["JD0123456789"] and r["customer_notes"] == [] and r["staff_errors"] == [] and r["private_notes"] == []
