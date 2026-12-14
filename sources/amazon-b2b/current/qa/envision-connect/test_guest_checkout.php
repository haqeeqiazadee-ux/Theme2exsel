<?php
/**
 * Offline tests for guest checkout of priced lots (founder decision 2026-11-29):
 *  - envision-pricing-bridge.php: the envision_guest_checkout option (default off) lets a signed-out visitor buy a product
 *    with a positive price; quote-only products, the flag off, and any flag value other than exactly 'yes' keep the trade gate;
 *    the Store API basket/checkout gate and WooCommerce's guest-checkout option follow the same flag;
 *  - theme2exsel/inc/product.php: theme2exsel_guest_can_buy() defaults to false and only a site filter can turn it on.
 * Stubbed WordPress/WooCommerce, no database, no live store.
 * Run: php qa/envision-connect/test_guest_checkout.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );

$fails = 0;
$runs  = 0;
function check( string $name, bool $ok ): void {
	global $fails, $runs;
	$runs++;
	if ( ! $ok ) {
		$fails++;
		echo "FAIL $name\n";
	}
}

$GLOBALS['qa'] = array( 'logged_in' => false, 'options' => array(), 'filters' => array() );

/* ---- minimal WordPress / WooCommerce stubs ---- */
function add_filter( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['filters'][ $hook ][ $prio ][] = array( $cb, $args ); return true; }
function add_action( $hook, $cb, $prio = 10, $args = 1 ) { return add_filter( $hook, $cb, $prio, $args ); }
function apply_filters( $hook, $value, ...$rest ) {
	$all = $GLOBALS['qa']['filters'][ $hook ] ?? array();
	ksort( $all );
	foreach ( $all as $list ) {
		foreach ( $list as $f ) {
			$value = call_user_func_array( $f[0], array_slice( array_merge( array( $value ), $rest ), 0, max( 1, (int) $f[1] ) ) );
		}
	}
	return $value;
}
function get_option( $k, $d = false ) {
	$pre = apply_filters( 'pre_option_' . $k, false );
	if ( false !== $pre ) {
		return $pre;
	}
	return array_key_exists( $k, $GLOBALS['qa']['options'] ) ? $GLOBALS['qa']['options'][ $k ] : $d;
}
function is_user_logged_in() { return $GLOBALS['qa']['logged_in']; }
function is_admin() { return false; }
function wp_doing_ajax() { return false; }
function wp_doing_cron() { return false; }
function nocache_headers() {}
function is_wp_error( $x ) { return $x instanceof WP_Error; }
function wp_unslash( $x ) { return $x; }
function esc_url( $s ) { return (string) $s; }
function esc_html__( $s, $d = '' ) { return (string) $s; }
class WP_Error {
	public $code;
	public function __construct( $code = '', $msg = '', $data = array() ) { $this->code = $code; }
}
class QA_Product {
	public $price;
	public $purchasable;
	public $status;
	public $type;
	/* $purchasable false models the live legacy snippet ("Hide Price Login", priority 10) that refuses every signed-out visitor */
	public function __construct( $price, $purchasable = true, $status = 'publish', $type = 'simple' ) { $this->price = $price; $this->purchasable = $purchasable; $this->status = $status; $this->type = $type; }
	public function get_price() { return $this->price; }
	public function exists() { return true; }
	public function get_status() { return $this->status; }
	public function is_type( $t ) { return $t === $this->type; }
	public function is_purchasable() { return (bool) apply_filters( 'woocommerce_is_purchasable', $this->purchasable, $this ); }
}
class QA_Request {
	public $route;
	public $method;
	public function __construct( $route, $method = 'POST' ) { $this->route = $route; $this->method = $method; }
	public function get_route() { return $this->route; }
	public function get_method() { return $this->method; }
}

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-pricing-bridge.php';

/* product.php needs only its helper; load it in isolation (the file's other functions need the full theme). */
$theme = (string) file_get_contents( __DIR__ . '/../../roadmap/phase2/amazon_own/theme2exsel/inc/product.php' );
$start = strpos( $theme, 'function theme2exsel_guest_can_buy(' );
check( 'theme helper is defined in product.php', false !== $start );
$end = strpos( $theme, "\n}", (int) $start );
eval( substr( $theme, (int) $start, $end - (int) $start + 2 ) ); // phpcs:ignore -- test-only isolation of one reviewed function

function set_flag( $v ) {
	if ( null === $v ) {
		unset( $GLOBALS['qa']['options']['envision_guest_checkout'] );
	} else {
		$GLOBALS['qa']['options']['envision_guest_checkout'] = $v;
	}
}
function store_api_blocked( $route ): bool {
	return envision_trade_store_api_access( null, null, new QA_Request( $route ) ) instanceof WP_Error;
}

$priced = new QA_Product( '129.50' );
$quote  = new QA_Product( '' );
$zero   = new QA_Product( '0' );

/* 1. default: the option is absent - nothing changes for guests */
set_flag( null );
$GLOBALS['qa']['logged_in'] = false;
check( 'default off: flag reads off', false === envision_guest_checkout_on() );
check( 'default off: guest cannot buy a priced lot', false === $priced->is_purchasable() );
check( 'default off: theme keeps Sign in to buy', false === theme2exsel_guest_can_buy( $priced ) );
check( 'default off: Store API checkout still 401 for guests', store_api_blocked( '/wc/store/v1/checkout' ) );
check( 'default off: WooCommerce guest checkout option untouched', 'no' === get_option( 'woocommerce_enable_guest_checkout', 'no' ) );

/* 2. any value other than exactly 'yes' keeps it off */
foreach ( array( 'no', 'YES', '1', 'true', 'on', '' ) as $v ) {
	set_flag( $v );
	check( "flag '$v' is off", false === envision_guest_checkout_on() && false === $priced->is_purchasable() );
}

/* 3. flag on: priced lots become buyable for guests; quote-only and zero prices do not */
set_flag( 'yes' );
check( 'flag on: guest can buy a priced lot', true === $priced->is_purchasable() );
check( 'flag on: theme swaps in the basket form', true === theme2exsel_guest_can_buy( $priced ) );
check( 'flag on: quote-only stays unbuyable', false === $quote->is_purchasable() && false === theme2exsel_guest_can_buy( $quote ) );
check( 'flag on: zero price stays unbuyable', false === $zero->is_purchasable() );
check( 'flag on: a draft product stays unbuyable', false === ( new QA_Product( '50', true, 'draft' ) )->is_purchasable() );
check( 'flag on: a non-simple product (e.g. a subscription) keeps the answer it already had', false === ( new QA_Product( '50', false, 'publish', 'subscription' ) )->is_purchasable() && true === ( new QA_Product( '50', true, 'publish', 'variable' ) )->is_purchasable() );
check( 'flag on: the legacy snippet refusing guests (false from an earlier filter) does not block a priced simple lot', true === ( new QA_Product( '50', false ) )->is_purchasable() );
check( 'flag on: Store API checkout open to guests', ! store_api_blocked( '/wc/store/v1/checkout' ) );
check( 'flag on: Store API cart open to guests', ! store_api_blocked( '/wc/store/cart/add-item' ) );
check( 'flag on: WooCommerce guest checkout reads yes', 'yes' === get_option( 'woocommerce_enable_guest_checkout', 'no' ) );

/* 4. signed-in buyers are unaffected either way */
$GLOBALS['qa']['logged_in'] = true;
foreach ( array( null, 'yes' ) as $v ) {
	set_flag( $v );
	$label = null === $v ? 'off' : 'on';
	check( "signed in ($label): can buy a priced lot", true === $priced->is_purchasable() );
	check( "signed in ($label): theme helper is not used", false === theme2exsel_guest_can_buy( $priced ) );
	check( "signed in ($label): Store API open", ! store_api_blocked( '/wc/store/v1/checkout' ) );
}

/* 5. the trade-price switch still wins: no prices shown -> nothing buyable */
$GLOBALS['qa']['logged_in'] = false;
set_flag( 'yes' );
add_filter( 'theme2exsel_show_prices', '__return_false_qa', 99 );
function __return_false_qa() { return false; }
check( 'show_prices false overrides the guest flag', false === $priced->is_purchasable() );

/* 6. negative control: the test would catch a gate that ignores the flag */
$GLOBALS['qa']['filters']['theme2exsel_show_prices'] = array();
set_flag( null );
$leak = (bool) apply_filters( 'woocommerce_is_purchasable', true, $priced );
check( 'negative control: with the flag off a guest stays blocked', false === $leak );

/* 7. private test path (R6): a signed, short-lived cookie opens guest checkout for that request only; the public flag stays off */
function do_action( $hook, ...$rest ) { $GLOBALS['qa']['did'][] = $hook; }
function qa_cookie( string $secret, int $expiry, ?string $sig = null, string $nonce = '0123456789abcdef' ): string {
	return $expiry . '.' . $nonce . '.' . ( $sig ?? hash_hmac( 'sha256', 'guest-checkout-test|' . $expiry . '|' . $nonce, $secret ) );
}
$GLOBALS['qa']['write_fails'] = false;
/* WordPress add_option: inserts only when the row does not exist; reports false on a duplicate or a failed write */
function add_option( $k, $v, $dep = '', $autoload = 'yes' ) {
	if ( $GLOBALS['qa']['write_fails'] || ( $GLOBALS['qa']['bind_write_fails'] ?? false ) && '_b' === substr( $k, -2 ) || array_key_exists( $k, $GLOBALS['qa']['options'] ) ) {
		return false;
	}
	$GLOBALS['qa']['options'][ $k ] = $v;
	return true;
}
function qa_binding_rows(): array { return array_filter( $GLOBALS['qa']['options'], static fn( $k ) => 0 === strpos( $k, 'envision_gct_' ), ARRAY_FILTER_USE_KEY ); }
$_SERVER['REMOTE_ADDR'] = '203.0.113.7';
$secret = str_repeat( 'k', 40 );
$GLOBALS['qa']['options']['envision_guest_test_secret'] = $secret;
set_flag( null );
$GLOBALS['qa']['logged_in'] = false;
unset( $_COOKIE['envision_gc_test'] );
check( 'test path: no cookie -> still off', false === envision_guest_checkout_on() && false === $priced->is_purchasable() );
$_COOKIE['envision_gc_test'] = qa_cookie( $secret, time() + 600 );
check( 'test path: valid cookie -> guest can buy a priced lot', true === envision_guest_checkout_on() && true === $priced->is_purchasable() );
check( 'test path: valid cookie -> theme swaps in the basket form', true === theme2exsel_guest_can_buy( $priced ) );
check( 'test path: valid cookie -> Store API cart and checkout open', ! store_api_blocked( '/wc/store/v1/checkout' ) && ! store_api_blocked( '/wc/store/v1/cart/add-item' ) );
check( 'test path: valid cookie -> WooCommerce guest checkout reads yes', 'yes' === get_option( 'woocommerce_enable_guest_checkout', 'no' ) );
check( 'test path: quote-only and zero price stay unbuyable', false === $quote->is_purchasable() && false === $zero->is_purchasable() );
check( 'test path: the public flag itself is not changed', ! array_key_exists( 'envision_guest_checkout', $GLOBALS['qa']['options'] ) );
$GLOBALS['qa']['did'] = array();
foreach ( $GLOBALS['qa']['filters']['send_headers'][10] ?? array() as $f ) {
	call_user_func( $f[0] );
}
check( 'test path: the response is marked no-cache for LiteSpeed', in_array( 'litespeed_control_set_nocache', $GLOBALS['qa']['did'], true ) );
$bad = array(
	'expired'           => qa_cookie( $secret, time() - 5 ),
	'more than 2 hours' => qa_cookie( $secret, time() + 7300 ),
	'wrong secret'      => qa_cookie( str_repeat( 'z', 40 ), time() + 600 ),
	'tampered expiry'   => ( time() + 600 ) . '.' . implode( '.', array_slice( explode( '.', qa_cookie( $secret, time() + 7000 ) ), 1 ) ),
	'nonce swapped'     => explode( '.', qa_cookie( $secret, time() + 600 ) )[0] . '.fedcba9876543210.' . explode( '.', qa_cookie( $secret, time() + 600 ) )[2],
	'old two-part form' => ( time() + 600 ) . '.' . hash_hmac( 'sha256', 'guest-checkout-test|' . ( time() + 600 ), $secret ),
	'non-hex signature' => qa_cookie( $secret, time() + 600, str_repeat( 'g', 64 ) ),
	'extra part'        => qa_cookie( $secret, time() + 600 ) . '.x',
	'empty'             => '',
);
foreach ( $bad as $why => $val ) {
	$_COOKIE['envision_gc_test'] = $val;
	check( "test path: $why -> off", false === envision_guest_checkout_on() && false === $priced->is_purchasable() && store_api_blocked( '/wc/store/v1/checkout' ) );
}
$_COOKIE['envision_gc_test'] = qa_cookie( $secret, time() + 600 );
foreach ( array( null, '', 'short' ) as $weak ) {
	if ( null === $weak ) {
		unset( $GLOBALS['qa']['options']['envision_guest_test_secret'] );
	} else {
		$GLOBALS['qa']['options']['envision_guest_test_secret'] = $weak;
	}
	check( 'test path: missing or short secret closes the path', false === envision_guest_checkout_on() );
}
$GLOBALS['qa']['options']['envision_guest_test_secret'] = $secret;
$_COOKIE['envision_gc_test'] = array( 'a' => 'b' );
check( 'test path: a non-string cookie is refused', false === envision_guest_checkout_on() );
unset( $_COOKIE['envision_gc_test'] );

/* DEP-R1-01: a valid cookie is bound to the first client that uses it; the same cookie from another address is refused */
function fresh_request( string $addr, string $cookie ): bool {
	$_SERVER['REMOTE_ADDR']      = $addr;
	$_COOKIE['envision_gc_test'] = $cookie;
	return envision_guest_test_cookie_valid();
}
foreach ( array_keys( qa_binding_rows() ) as $k ) { unset( $GLOBALS['qa']['options'][ $k ] ); }
$c = qa_cookie( $secret, time() + 900, null, 'aaaaaaaaaaaaaaaa' );
check( 'replay: first client uses the cookie', true === fresh_request( '203.0.113.7', $c ) );
check( 'replay: the same client keeps working on later requests', true === fresh_request( '203.0.113.7', $c ) );
check( 'replay: a copy of the cookie from another address is refused', false === fresh_request( '198.51.100.9', $c ) );
check( 'replay: the refused copy cannot buy', false === envision_guest_checkout_on() && false === $priced->is_purchasable() );
check( 'replay: the original client is not locked out by the attempt', true === fresh_request( '203.0.113.7', $c ) );
$stored = implode( '|', array_map( 'strval', qa_binding_rows() ) ) . '|' . implode( '|', array_keys( qa_binding_rows() ) );
check( 'replay: the address is never stored in clear', false === strpos( $stored, '203.0.113.7' ) && false === strpos( $stored, '198.51.100.9' ) );
foreach ( array_keys( qa_binding_rows() ) as $k ) { unset( $GLOBALS['qa']['options'][ $k ] ); }
/* DEP-R2-03: storage failure or a half-written claim refuses access; the binding is durable (no expiry-based eviction) */
$GLOBALS['qa']['write_fails'] = true;
check( 'replay: a failed write of the binding refuses access (no fail-open)', false === fresh_request( '203.0.113.7', qa_cookie( $secret, time() + 900, null, 'dddddddddddddddd' ) ) );
$GLOBALS['qa']['write_fails'] = false;
$GLOBALS['qa']['bind_write_fails'] = true;
check( 'replay: the claim succeeds but the binding write fails -> refused, not opened', false === fresh_request( '203.0.113.7', qa_cookie( $secret, time() + 900, null, '1111111111111111' ) ) );
$GLOBALS['qa']['bind_write_fails'] = false;
$GLOBALS['qa']['options']['envision_gct_eeeeeeeeeeeeeeee'] = '1';   // another request claimed it but never stored a binding
check( 'replay: a claimed cookie with no stored binding is refused for everyone', false === fresh_request( '203.0.113.7', qa_cookie( $secret, time() + 900, null, 'eeeeeeeeeeeeeeee' ) ) && false === fresh_request( '198.51.100.9', qa_cookie( $secret, time() + 900, null, 'eeeeeeeeeeeeeeee' ) ) );
$c3 = qa_cookie( $secret, time() + 900, null, 'ffffffffffffffff' );
check( 'replay: concurrent first uses - the second claim loses and cannot bind itself', true === fresh_request( '203.0.113.7', $c3 ) && false === fresh_request( '198.51.100.9', $c3 ) && true === fresh_request( '203.0.113.7', $c3 ) );
foreach ( array_keys( qa_binding_rows() ) as $k ) { unset( $GLOBALS['qa']['options'][ $k ] ); }
check( 'replay: a cookie minted without the secret is refused even from a fresh address', false === fresh_request( '198.51.100.9', qa_cookie( 'x' . $secret, time() + 900, null, 'bbbbbbbbbbbbbbbb' ) ) );
check( 'replay: a refused forgery leaves no binding behind', array() === qa_binding_rows() );
unset( $_SERVER['REMOTE_ADDR'] );
$_COOKIE['envision_gc_test'] = qa_cookie( $secret, time() + 900, null, 'cccccccccccccccc' );
check( 'replay: no remote address -> refused', false === envision_guest_test_cookie_valid() );
$_SERVER['REMOTE_ADDR'] = '203.0.113.7';
unset( $_COOKIE['envision_gc_test'] );

echo "GUEST CHECKOUT " . ( $runs - $fails ) . "/$runs\n";
exit( $fails ? 1 : 0 );
