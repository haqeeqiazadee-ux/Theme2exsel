<?php
/** Offline tests: basket merge (two lowering requests) and MOQ validation with pending sibling quantities (Codex backlog PR 2026-11-09 P2s). */
define( 'ABSPATH', __DIR__ );
$GLOBALS['notices'] = array(); $GLOBALS['cartitems'] = array(); $GLOBALS['meta'] = array();
function add_filter() {} function add_action() {} function add_notice() {}
function wp_unslash( $v ) { return $v; }
function absint( $v ) { return abs( (int) $v ); }
function get_post_meta( $id, $k ) { return $GLOBALS['meta'][ $id ][ $k ] ?? ''; }
function wc_has_notice( $m ) { return in_array( $m, $GLOBALS['notices'], true ); }
function wc_add_notice( $m ) { $GLOBALS['notices'][] = $m; }
function __( $s ) { return $s; } function esc_html( $s ) { return $s; } function number_format_i18n( $n ) { return (string) $n; } function get_the_title() { return 'P'; }
class WC_Product { function get_name() { return 'Cable'; } }
class FakeCart { function get_cart() { return $GLOBALS['cartitems']; } }
function WC() { return (object) array( 'cart' => new FakeCart() ); }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$mu = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/';
require $mu . 'envision-cart-session.php';
require $mu . 'envision-checkout-guards.php';

/* --- basket merge --- */
$line = fn( $q ) => array( 'k' => array( 'product_id' => 5, 'variation_id' => 0, 'quantity' => $q ) );
$m = envision_cart_session_merge( $line( 20 ), $line( 17 ), $line( 19 ), false );
check( 'both requests lowered the line: the lower (17) stands', 17.0 === (float) $m['k']['quantity'] );
$m = envision_cart_session_merge( $line( 20 ), $line( 19 ), $line( 17 ), false );
check( 'both lowered, other order: still 17', 17.0 === (float) $m['k']['quantity'] );
$m = envision_cart_session_merge( $line( 20 ), $line( 18 ), $line( 25 ), false );
check( 'a concurrent add is never undone by a lowering (25 kept)', 25.0 === (float) $m['k']['quantity'] );
$m = envision_cart_session_merge( $line( 20 ), $line( 22 ), $line( 20 ), false );
check( 'untouched by others: this request value (22)', 22.0 === (float) $m['k']['quantity'] );
$m = envision_cart_session_merge( $line( 20 ), $line( 22 ), $line( 19 ), false );
check( 'mine raised, theirs lowered: larger (22) kept', 22.0 === (float) $m['k']['quantity'] );
$m = envision_cart_session_merge( $line( 20 ), $line( 0 ), $line( 19 ), false );
check( 'a removal by this request (both lowered, min 0) removes the line', ! isset( $m['k'] ) );

/* --- MOQ validation counts what the form submits for sibling lines --- */
$GLOBALS['meta'][5]['ff_moq'] = 15;
$GLOBALS['cartitems'] = array( 'a' => array( 'product_id' => 5, 'quantity' => 10, 'data' => new WC_Product() ), 'b' => array( 'product_id' => 5, 'quantity' => 10, 'data' => new WC_Product() ) );
function run_update( $key, $qty, $post ) { $GLOBALS['notices'] = array(); $_POST = array( 'cart' => $post ); return envision_guard_update_below_moq( true, $key, array( 'product_id' => 5, 'data' => $GLOBALS['cartitems'][ $key ]['data'] ), $qty ); }
check( 'two lines 10+10, form submits 9 and 0: refused (total 9 < 15; the stored sibling quantity 10 would have passed it)', false === run_update( 'a', 9, array( 'a' => array( 'qty' => '9' ), 'b' => array( 'qty' => '0' ) ) ) );
check( 'two lines 10+10, form submits 10 and 10: accepted', true === run_update( 'a', 10, array( 'a' => array( 'qty' => '10' ), 'b' => array( 'qty' => '10' ) ) ) );
check( 'form submits 15 and 5: accepted (20 >= 15)', true === run_update( 'a', 15, array( 'a' => array( 'qty' => '15' ), 'b' => array( 'qty' => '5' ) ) ) );
check( 'no value for the sibling in the form: stored quantity counts (9+10)', true === run_update( 'a', 10, array( 'a' => array( 'qty' => '10' ) ) ) );
check( 'junk sibling value falls back to the stored quantity', true === run_update( 'a', 10, array( 'a' => array( 'qty' => '10' ), 'b' => array( 'qty' => 'abc' ) ) ) );
check( 'negative sibling value counts as 0', false === run_update( 'a', 10, array( 'a' => array( 'qty' => '10' ), 'b' => array( 'qty' => '-50' ) ) ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
