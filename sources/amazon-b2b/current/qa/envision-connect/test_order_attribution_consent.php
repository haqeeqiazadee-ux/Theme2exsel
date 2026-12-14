<?php
/**
 * Offline test for envision-order-attribution-consent.php: the server switch and the footer wiring (stubbed WordPress).
 * The browser script itself is tested by test_order_attribution_consent.js.
 * Run: php qa/envision-connect/test_order_attribution_consent.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );

$GLOBALS['qa'] = array( 'filters' => array(), 'actions' => array(), 'admin' => false, 'ajax' => false, 'registered' => true, 'inline' => array() );

function __return_false() { return false; }
function add_filter( $tag, $cb, $prio = 10 ) { $GLOBALS['qa']['filters'][ $tag ][] = array( $cb, $prio ); }
function add_action( $tag, $cb, $prio = 10 ) { $GLOBALS['qa']['actions'][ $tag ][] = array( $cb, $prio ); }
function is_admin() { return $GLOBALS['qa']['admin']; }
function wp_script_is( $h, $s ) { return $GLOBALS['qa']['registered']; }
function wp_add_inline_script( $h, $js, $pos ) { $GLOBALS['qa']['inline'][] = array( $h, $js, $pos ); return true; }
function wp_doing_ajax() { return $GLOBALS['qa']['ajax']; }

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-order-attribution-consent.php';

$fails = 0;
function check( string $name, bool $ok ): void {
	global $fails;
	if ( ! $ok ) {
		$fails++;
		echo "FAIL $name\n";
	}
}

// Server switch: WooCommerce is told "no tracking" on every page, even if an earlier filter said yes.
$f = $GLOBALS['qa']['filters']['wc_order_attribution_allow_tracking'] ?? array();
check( 'one allow_tracking filter', 1 === count( $f ) );
check( 'returns false', isset( $f[0] ) && false === call_user_func( $f[0][0], true ) );
check( 'late priority (wins over other filters)', isset( $f[0] ) && $f[0][1] >= 99 );

// Pre-script: attached before WooCommerce's own script, only when that script exists.
$e = $GLOBALS['qa']['actions']['wp_enqueue_scripts'] ?? array();
check( 'one wp_enqueue_scripts hook, after WooCommerce (10)', 1 === count( $e ) && $e[0][1] > 10 );
( $e[0][0] )();
$in = $GLOBALS['qa']['inline'];
check( 'inline script attached before wc-order-attribution', 1 === count( $in ) && 'wc-order-attribution' === $in[0][0] && 'before' === $in[0][2] );
check( 'inline script sets params.allowTracking from the consent cookie', isset( $in[0] ) && false !== strpos( $in[0][1], 'params.allowTracking=' ) && false !== strpos( $in[0][1], 'xs_consent=v1' ) );
$GLOBALS['qa']['inline']     = array();
$GLOBALS['qa']['registered'] = false;
( $e[0][0] )();
check( 'no inline script when WooCommerce script is absent', array() === $GLOBALS['qa']['inline'] );

// Footer script: one hook, after WooCommerce (20) and Exsel Consent (100).
$a = $GLOBALS['qa']['actions']['wp_footer'] ?? array();
check( 'one wp_footer hook', 1 === count( $a ) );
check( 'footer priority after Exsel Consent', isset( $a[0] ) && $a[0][1] > 100 );
ob_start();
( $a[0][0] )();
$html = ob_get_clean();
check( 'prints the gate script', false !== strpos( $html, 'id="envision-attribution-consent"' ) && false !== strpos( $html, 'setOrderTracking' ) );
check( 'script reads the Exsel Consent cookie', false !== strpos( $html, 'xs_consent=v1' ) );
check( 'one setOrderTracking call site, driven by the latest wanted state', 1 === substr_count( $html, 'o.setOrderTracking(want)' ) );

$GLOBALS['qa']['admin'] = true;
ob_start();
( $a[0][0] )();
check( 'nothing printed in admin', '' === ob_get_clean() );
$GLOBALS['qa']['admin'] = false;
$GLOBALS['qa']['ajax']  = true;
ob_start();
( $a[0][0] )();
check( 'nothing printed on ajax', '' === ob_get_clean() );

if ( $fails ) {
	echo "$fails FAILED\n";
	exit( 1 );
}
echo "OK\n";
