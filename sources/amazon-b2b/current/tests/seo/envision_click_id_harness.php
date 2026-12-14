<?php
/**
 * R47-D: ad click id from landing, through the basket, to the order row. Consent given / refused (same visit) / return visit with and
 * without consent, plus input hygiene. php envision_click_id_harness.php <envision-click-id.php>   Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
define( 'MINUTE_IN_SECONDS', 60 );
$GLOBALS['hooks'] = array(); $GLOBALS['cookies_sent'] = array(); $GLOBALS['transients'] = array();
function add_action( $t, $cb, ...$r ) { $GLOBALS['hooks'][ $t ][] = $cb; }
function add_filter( $t, $cb, ...$r ) { $GLOBALS['hooks'][ $t ][] = $cb; }
function is_admin() { return false; } function wp_doing_ajax() { return false; } function is_ssl() { return true; }
$GLOBALS['keep_basket'] = null; function apply_filters( $t, $v ) { return 'envision_click_keep_for_basket' === $t && null !== $GLOBALS['keep_basket'] ? $GLOBALS['keep_basket'] : $v; }
function wp_unslash( $v ) { return $v; } function wp_json_encode( $v ) { return json_encode( $v ); }
function register_rest_route( $ns, $route, $args ) { $GLOBALS['route'] = $args; }
function get_transient( $k ) { return $GLOBALS['transients'][ $k ] ?? false; } function set_transient( $k, $v, $t ) { $GLOBALS['transients'][ $k ] = $v; }
class WP_REST_Response { public $data; public $status; function __construct( $d, $s = 200 ) { $this->data = $d; $this->status = $s; } }
class Req { public $b; function __construct( $b ) { $this->b = $b; } function get_json_params() { return $this->b; } }
class Sess {
	public $data = array(); public $cookie; public $new_cookie = false;
	function __construct( $has ) { $this->cookie = $has; }
	function has_session() { return $this->cookie; }
	function set( $k, $v ) { $this->data[ $k ] = $v; }
	function get( $k ) { return $this->data[ $k ] ?? null; }
	function set_customer_session_cookie( $b ) { $this->cookie = true; $this->new_cookie = true; }
}
class WCStub { public $session; }
$GLOBALS['wc'] = new WCStub();
function WC() { return $GLOBALS['wc']; }
function envision_click_send_cookie( string $value, int $expires ): void { $GLOBALS['cookies_sent'][] = array( 'name' => 'xs_click', 'value' => $value, 'expires' => $expires ); }
class Order { public $m = array(); function get_meta( $k, $s = true ) { return $this->m[ $k ] ?? ''; } function update_meta_data( $k, $v ) { $this->m[ $k ] = $v; } }
require $argv[1];
foreach ( $GLOBALS['hooks']['rest_api_init'] as $cb ) { $cb(); }
$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function visit( $consent, $basket_cookie, $cookies = array() ) {
	$_COOKIE = $cookies; if ( 'yes' === $consent ) { $_COOKIE['xs_consent'] = 'v1.010.1764700000'; } elseif ( 'marketing' === $consent ) { $_COOKIE['xs_consent'] = 'v1.001.1764700000'; } elseif ( 'no' === $consent ) { $_COOKIE['xs_consent'] = 'v1.100.1764700000'; }
	$GLOBALS['cookies_sent'] = array(); $GLOBALS['wc']->session = new Sess( $basket_cookie );
	return $GLOBALS['wc']->session;
}
function land( $get ) { $_GET = $get; $_SERVER['REQUEST_METHOD'] = 'GET'; foreach ( $GLOBALS['hooks']['wp_loaded'] as $cb ) { $cb(); } }
function place_order() { $o = new Order(); envision_click_to_order( $o ); return $o; }
$LAND = array( 'gclid' => 'EAIaIQobChMI-abc_123', 'utm_source' => 'google', 'utm_medium' => 'cpc', 'utm_campaign' => 'surface-arc', 'utm_term' => 'microsoft mouse', 'utm_content' => 'ad1', 'foo' => 'bar' );

/* 1. consent given, same visit: kept in the basket session and the cookie, order tied */
$s = visit( 'yes', false ); land( $LAND ); $o = place_order();
ok( 'EAIaIQobChMI-abc_123' === ( $o->m['_envision_click_gclid'] ?? '' ) && 'google' === ( $o->m['_envision_click_utm_source'] ?? '' ) && 'consent_session' === ( $o->m['_envision_click_basis'] ?? '' ), 'consent given: order carries the gclid and utm tags, basis consent_session' );
ok( 1 === count( $GLOBALS['cookies_sent'] ) && $s->new_cookie, 'consent given: one xs_click cookie and the basket session cookie' );
ok( ! isset( $o->m['_envision_click_foo'] ) && ! isset( $o->m['_envision_click__landed'] ) && '' !== ( $o->m['_envision_click_landed_gmt'] ?? '' ), 'unknown keys never reach the order; the landing time is kept in its own key' );
$marketing_only = visit( 'marketing', false ); land( array( 'gbraid' => 'GB-1' ) ); $o2 = place_order();
ok( 'GB-1' === ( $o2->m['_envision_click_gbraid'] ?? '' ), 'marketing-only consent counts (gbraid)' );

/* 2. consent refused, same visit, no basket session: nothing stored, no cookie, order unattributed */
$s = visit( 'no', false ); land( $LAND ); $o = place_order();
ok( array() === $GLOBALS['cookies_sent'] && ! $s->new_cookie && array() === $s->data, 'NEGATIVE CONTROL consent refused, no basket yet: no cookie set, nothing stored' );
ok( array() === $o->m, 'consent refused, no basket yet: the order is unattributed (no click meta)' );
$s = visit( null, false ); land( $LAND ); $o = place_order();
ok( array() === $GLOBALS['cookies_sent'] && array() === $o->m, 'no consent choice at all is treated as refused' );

/* 3a. R47-D ruling 2026-12-03: by DEFAULT a refuser keeps nothing, basket or not (no filter set: the built default) */
$s = visit( 'no', true ); land( $LAND ); $o = place_order();
ok( array() === $s->data && array() === $o->m && array() === $GLOBALS['cookies_sent'], 'DEFAULT: a refuser with a basket keeps no click id (order unattributed)' );
/* 3. opt-in only (filter on): consent refused but a basket session already exists: kept server-side in that session only, no new cookie */
$GLOBALS['keep_basket'] = true; $s = visit( 'no', true ); land( $LAND ); $o = place_order();
ok( array() === $GLOBALS['cookies_sent'] && ! $s->new_cookie, 'refused with an existing basket: no new cookie of any kind' );
ok( 'EAIaIQobChMI-abc_123' === ( $o->m['_envision_click_gclid'] ?? '' ) && 'basket_session' === ( $o->m['_envision_click_basis'] ?? '' ), 'refused with an existing basket: the order is tied through the basket session' );

/* 4. return visit, consent given, new session: the cookie ties the order */
$cookie = 'gclid=RET-9&utm_source=google&_landed=2026-12-01T10%3A00%3A00%2B00%3A00';
visit( 'yes', false, array( 'xs_click' => $cookie ) ); $o = place_order();
ok( 'RET-9' === ( $o->m['_envision_click_gclid'] ?? '' ) && 'consent_cookie' === ( $o->m['_envision_click_basis'] ?? '' ) && '2026-12-01T10:00:00+00:00' === ( $o->m['_envision_click_landed_gmt'] ?? '' ), 'return visit with consent: the order is tied from the cookie (basis consent_cookie, original landing time)' );

/* 5. return visit, consent refused or withdrawn: the old cookie is not read and is expired */
visit( 'no', false, array( 'xs_click' => $cookie ) ); $o = place_order();
ok( array() === $o->m, 'return visit without consent: the old cookie is not used, the order is unattributed' );
ok( 1 === count( $GLOBALS['cookies_sent'] ) && '' === $GLOBALS['cookies_sent'][0]['value'] && $GLOBALS['cookies_sent'][0]['expires'] < time(), 'return visit without consent: the old cookie is expired, not refreshed' );

/* 6. hygiene */
$s = visit( 'yes', false ); land( array( 'gclid' => '<script>alert(1)</script>', 'utm_source' => str_repeat( 'a', 101 ), 'wbraid' => 'ok-1', 'utm_medium' => array( 'x' ) ) ); $o = place_order();
ok( array( '_envision_click_wbraid', '_envision_click_landed_gmt', '_envision_click_basis' ) === array_keys( $o->m ), 'tags with markup, over 100 characters or not a string are dropped; clean ones kept' );
$s = visit( 'yes', false ); land( array( 'p' => '1' ) ); ok( array() === $GLOBALS['cookies_sent'] && array() === $s->data, 'a visit with no allowed tags stores nothing' );
$s = visit( 'yes', false ); land( $LAND ); land( array( 'utm_source' => 'organic-page' ) ); $o = place_order();
ok( 'organic-page' === ( $o->m['_envision_click_utm_source'] ?? '' ) && ! isset( $o->m['_envision_click_gclid'] ), 'latest tagged click wins (a tag-less visit never overwrites)' );
$o = new Order(); $o->m['_envision_click_basis'] = 'basket_session'; $o->m['_envision_click_gclid'] = 'KEEP'; visit( 'yes', false ); land( $LAND ); envision_click_to_order( $o );
ok( 'KEEP' === $o->m['_envision_click_gclid'], 'an order that is already tied is never overwritten' );

/* 7. the beacon endpoint */
$s = visit( 'no', true ); $r = ( $GLOBALS['route']['callback'] )( new Req( array( 'gclid' => 'B-1', 'evil' => 'x' ) ) );
ok( array( 'ok' => true ) === $r->data && 'B-1' === $s->data['envision_click']['gclid'] && ! isset( $s->data['envision_click']['evil'] ), 'beacon: same rules as landing (refuser with a basket keeps it in the session only)' );
$s = visit( 'no', false ); $r = ( $GLOBALS['route']['callback'] )( new Req( array( 'gclid' => 'B-2' ) ) );
ok( array( 'ok' => true ) === $r->data && array() === $s->data && array() === $GLOBALS['cookies_sent'] && ! $s->new_cookie, 'beacon: refuser with no basket: nothing kept, no cookie' );
$GLOBALS['transients'] = array(); $codes = array(); for ( $i = 0; $i < 32; $i++ ) { visit( 'yes', false ); $_SERVER['REMOTE_ADDR'] = '203.0.113.9'; $codes[] = ( $GLOBALS['route']['callback'] )( new Req( array( 'gclid' => "R$i" ) ) )->status; }
ok( 429 === end( $codes ) && 200 === $codes[0], 'beacon: rate limited per address (30 per 10 minutes)' );
/* 8. review round 1 */
visit( 'no', false, array( 'xs_click' => $cookie ) ); land( array( 'p' => '1' ) );
ok( 1 === count( $GLOBALS['cookies_sent'] ) && '' === $GLOBALS['cookies_sent'][0]['value'] && $GLOBALS['cookies_sent'][0]['expires'] < time(), 'consent withdrawn: the old xs_click cookie is expired on an ordinary page request, not only at the order' );
visit( 'no', false, array( 'xs_click' => $cookie ) ); ( $GLOBALS['route']['callback'] )( new Req( array( 'p' => 'x' ) ) );
ok( 1 === count( $GLOBALS['cookies_sent'] ) && '' === $GLOBALS['cookies_sent'][0]['value'], 'consent withdrawn: the beacon path expires it too' );
visit( 'yes', false, array( 'xs_click' => $cookie ) ); land( array( 'p' => '1' ) );
ok( array() === $GLOBALS['cookies_sent'], 'NEGATIVE CONTROL: with consent the cookie is left alone on an ordinary request' );
visit( 'yes', false, array( 'xs_click' => 'gclid=X1&_landed=<b>evil</b>' ) ); $o = place_order();
ok( 'X1' === ( $o->m['_envision_click_gclid'] ?? '' ) && '' === ( $o->m['_envision_click_landed_gmt'] ?? 'unset' ), 'a landing time that is not an ISO UTC timestamp is dropped, the click itself is kept' );
visit( 'no', false, array( 'xs_click' => $cookie ) ); $_SERVER['REQUEST_METHOD'] = 'POST'; foreach ( $GLOBALS['hooks']['wp_loaded'] as $cb ) { $cb(); }
ok( 1 === count( $GLOBALS['cookies_sent'] ) && '' === $GLOBALS['cookies_sent'][0]['value'], 'consent withdrawn: expired on a POST request too (every front-end request that reaches PHP)' );
visit( 'yes', false, array( 'xs_click' => 'gclid=X2&_landed=2026-99-99T99:99:99%2B00:00' ) ); $o = place_order();
ok( 'X2' === ( $o->m['_envision_click_gclid'] ?? '' ) && '' === ( $o->m['_envision_click_landed_gmt'] ?? 'unset' ), 'an impossible landing time is dropped, not just a malformed one' );
$GLOBALS['keep_basket'] = false; $s = visit( 'no', true ); land( $LAND ); $o = place_order();
ok( array() === $s->data && array() === $o->m && array() === $GLOBALS['cookies_sent'], 'switch envision_click_keep_for_basket off: a refuser with a basket keeps nothing (order unattributed)' );
$GLOBALS['keep_basket'] = true;
ok( isset( $GLOBALS['hooks']['woocommerce_checkout_create_order'] ) && isset( $GLOBALS['hooks']['woocommerce_store_api_checkout_update_order_meta'] ), 'both the classic and the block checkout order hooks are registered' );
echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
