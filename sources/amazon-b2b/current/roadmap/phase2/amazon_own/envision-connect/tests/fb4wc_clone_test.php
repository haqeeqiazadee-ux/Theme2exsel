<?php
/**
 * Facebook for WooCommerce on a clone of envision-connect.com (database copied, so its pixel id and settings are the main
 * site's): its pixel scripts, <noscript> image, AJAX fragments and server events must never run there, with or without
 * marketing consent. On envision-connect.com it stays as before: scripts parked until consent, server events held until then.
 *
 * Real Exsel Consent and Envision pixel. WordPress hooks are modelled on WP_Hook (callbacks[priority][id], removal while a
 * hook runs). The plugin is modelled on how Facebook for WooCommerce registers itself: a WC_Facebookcommerce_EventsTracker
 * created on init, hooking wp_head, wp_footer, WooCommerce events, AJAX add-to-cart fragments and shutdown, with its
 * WC_Facebookcommerce_Pixel printing <script> tags through wc_facebook_pixel_script_attributes and its server events asking
 * facebook_signals_held. The plugin source is not in this repo or on this PC, so the model is not checked against it.
 * php fb4wc_clone_test.php  -> prints "OK n/n" last, exit 1 on a failure.
 */
define( 'ABSPATH', '/' );

final class Model_Hook {
	public $callbacks = array();
}
$GLOBALS['wp_filter'] = array();
function _xs_id( $fn ) {
	if ( is_string( $fn ) ) { return $fn; }
	if ( $fn instanceof Closure ) { return spl_object_hash( $fn ); }
	return ( is_object( $fn[0] ) ? spl_object_hash( $fn[0] ) : $fn[0] ) . '::' . $fn[1];
}
function add_filter( $tag, $fn, $prio = 10, $args = 1 ) {
	$GLOBALS['wp_filter'][ $tag ] = $GLOBALS['wp_filter'][ $tag ] ?? new Model_Hook();
	$GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ][ _xs_id( $fn ) ] = array( 'function' => $fn, 'accepted_args' => $args );
	ksort( $GLOBALS['wp_filter'][ $tag ]->callbacks );
	return true;
}
function add_action( $tag, $fn, $prio = 10, $args = 1 ) { return add_filter( $tag, $fn, $prio, $args ); }
function remove_filter( $tag, $fn, $prio = 10 ) {
	$id = _xs_id( $fn );
	if ( ! isset( $GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ][ $id ] ) ) { return false; }
	unset( $GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ][ $id ] );
	return true;
}
function remove_action( $tag, $fn, $prio = 10 ) { return remove_filter( $tag, $fn, $prio ); }
function apply_filters( $tag, $value, ...$rest ) {
	if ( ! isset( $GLOBALS['wp_filter'][ $tag ] ) ) { return $value; }
	foreach ( array_keys( $GLOBALS['wp_filter'][ $tag ]->callbacks ) as $prio ) {
		foreach ( array_keys( $GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ] ?? array() ) as $id ) {
			$cb = $GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ][ $id ] ?? null;   // removed while running: skipped, as in WP_Hook
			if ( $cb ) { $value = call_user_func_array( $cb['function'], array_slice( array_merge( array( $value ), $rest ), 0, max( 1, $cb['accepted_args'] ) ) ); }
		}
	}
	return $value;
}
function do_action( $tag, ...$args ) {
	if ( ! isset( $GLOBALS['wp_filter'][ $tag ] ) ) { return; }
	foreach ( array_keys( $GLOBALS['wp_filter'][ $tag ]->callbacks ) as $prio ) {
		foreach ( array_keys( $GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ] ?? array() ) as $id ) {
			$cb = $GLOBALS['wp_filter'][ $tag ]->callbacks[ $prio ][ $id ] ?? null;
			if ( $cb ) { call_user_func_array( $cb['function'], array_slice( $args, 0, $cb['accepted_args'] ) ); }
		}
	}
}
function printed( $tag ) { ob_start(); do_action( $tag ); return (string) ob_get_clean(); }
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function home_url( $p = '' ) { return $GLOBALS['home'] . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function is_admin() { return false; }
function wp_doing_ajax() { return ! empty( $GLOBALS['ajax'] ); }
function wp_doing_cron() { return false; }
function is_feed() { return false; }
function is_embed() { return false; }
function is_search() { return false; }
function is_page( $p = '' ) { return false; }
function is_singular( $p = '' ) { return false; }
function is_tax( $t = '' ) { return false; }
function wp_script_is( $h, $s ) { return false; }
function get_privacy_policy_url() { return ''; }
function get_bloginfo( $k ) { return 'Shop'; }
function wp_specialchars_decode( $s, $q = 0 ) { return (string) $s; }
function sanitize_key( $k ) { return strtolower( preg_replace( '/[^a-zA-Z0-9_\-]/', '', (string) $k ) ); }
function esc_js( $s ) { return addslashes( (string) $s ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_url( $s ) { return (string) $s; }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function rest_url( $p = '' ) { return $GLOBALS['home'] . '/wp-json/' . $p; }
function wc_get_product( $id ) { return null; }

/* --- Facebook for WooCommerce, as it registers itself --- */
class WC_Facebookcommerce_Pixel {
	public static function get_script_attributes() {
		$out = '';
		foreach ( (array) apply_filters( 'wc_facebook_pixel_script_attributes', array( 'type' => 'text/javascript' ) ) as $k => $v ) {
			$out .= ' ' . $k . '="' . esc_attr( $v ) . '"';
		}
		return $out;
	}
	public function pixel_base_code() {
		$id = get_option( 'wc_facebook_pixel_id', '' );
		return '<script' . self::get_script_attributes() . ">!function(f,b,e,v){/*connect.facebook.net/en_US/fbevents.js*/}();fbq('init', '$id');fbq('track','PageView');</script>\n";
	}
	public function get_event_script( $name ) {
		return '<script' . self::get_script_attributes() . ">fbq('track', '$name');</script>\n";
	}
}
class WC_Facebookcommerce_EventsTracker {
	public static $is_enabled = true;
	private $pixel;
	public function __construct() {
		$this->pixel = new WC_Facebookcommerce_Pixel();
		add_action( 'wp_head', array( $this, 'apply_filters' ) );
		add_action( 'wp_head', array( $this, 'inject_base_pixel' ) );
		add_action( 'wp_footer', array( $this, 'inject_base_pixel_noscript' ) );
		add_action( 'woocommerce_after_single_product', array( $this, 'inject_view_content_event' ) );
		add_action( 'woocommerce_add_to_cart', array( $this, 'inject_add_to_cart_event' ), 40, 4 );
		add_action( 'woocommerce_ajax_added_to_cart', array( $this, 'add_filter_for_add_to_cart_fragments' ) );
		add_action( 'woocommerce_thankyou', array( $this, 'inject_purchase_event' ), 40 );
		add_action( 'shutdown', array( $this, 'send_pending_events' ) );
	}
	public function apply_filters() { self::$is_enabled = (bool) apply_filters( 'facebook_for_woocommerce_integration_pixel_enabled', self::$is_enabled ); }
	public function inject_base_pixel() { if ( self::$is_enabled ) { echo $this->pixel->pixel_base_code(); } }
	public function inject_base_pixel_noscript() {
		if ( self::$is_enabled ) { echo '<noscript><img src="https://www.facebook.com/tr?id=' . get_option( 'wc_facebook_pixel_id', '' ) . '&ev=PageView&noscript=1"/></noscript>'; }
	}
	public function inject_view_content_event() { $this->event( 'ViewContent' ); }
	public function inject_add_to_cart_event() { $this->event( 'AddToCart' ); }
	public function inject_purchase_event() { $this->event( 'Purchase' ); }
	public function add_filter_for_add_to_cart_fragments() { add_filter( 'woocommerce_add_to_cart_fragments', array( $this, 'add_add_to_cart_event_fragment' ) ); }
	public function add_add_to_cart_event_fragment( $fragments ) {
		$fragments['div.wc-facebook-pixel-event-placeholder'] = $this->pixel->get_event_script( 'AddToCart' );
		$this->send_api_event( 'AddToCart' );
		return $fragments;
	}
	private function event( $name ) {
		if ( ! self::$is_enabled ) { return; }
		echo $this->pixel->get_event_script( $name );
		$this->send_api_event( $name );
	}
	private function send_api_event( $name ) { $GLOBALS['fb_pending'][] = $name; }
	public function send_pending_events() {
		if ( apply_filters( 'facebook_signals_held', false ) ) { return; }
		foreach ( $GLOBALS['fb_pending'] as $name ) { $GLOBALS['fb_sent'][] = get_option( 'wc_facebook_pixel_id', '' ) . ':' . $name; }
		$GLOBALS['fb_pending'] = array();
	}
}

$root = dirname( __DIR__, 5 );
require $root . '/security/exsel-consent/mu/exsel-consent.php';
require dirname( __DIR__ ) . '/mu-plugins/envision-meta-pixel.php';
add_action( 'init', static function () { $GLOBALS['fb_tracker'] = new WC_Facebookcommerce_EventsTracker(); } );   // the plugin boots on init
$boot = array_map( static function ( $h ) { return clone $h; }, $GLOBALS['wp_filter'] );

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }

const FB_ID = '5555555555555555';
/** One request: fresh hooks, the plugin boots, then a page view or an AJAX add to basket. Returns [html, server events]. */
$request = static function ( string $home, string $served, string $cookie, bool $ajax = false ) use ( $boot ) {
	$GLOBALS['wp_filter'] = array_map( static function ( $h ) { return clone $h; }, $boot );
	$GLOBALS['home']      = $home;
	$GLOBALS['options']   = array( 'wc_facebook_pixel_id' => FB_ID, 'envision_meta_pixel_id' => $GLOBALS['own_meta'] ?? '3333333333333333' );
	$GLOBALS['ajax']      = $ajax;
	$GLOBALS['fb_pending'] = array();
	$GLOBALS['fb_sent']    = array();
	WC_Facebookcommerce_EventsTracker::$is_enabled = true;
	$_SERVER['HTTP_HOST'] = $served;
	$_COOKIE = '' === $cookie ? array() : array( 'xs_consent' => $cookie );
	do_action( 'init' );
	do_action( 'wp_loaded' );
	if ( $ajax ) {
		ob_start();
		do_action( 'woocommerce_add_to_cart', 'k', 1, 1, 0 );
		do_action( 'woocommerce_ajax_added_to_cart', 1 );
		$html = (string) ob_get_clean() . implode( '', (array) apply_filters( 'woocommerce_add_to_cart_fragments', array() ) );
	} else {
		ob_start();
		do_action( 'wp_head' );
		do_action( 'woocommerce_after_single_product' );
		do_action( 'woocommerce_thankyou', 1 );
		do_action( 'wp_footer' );
		$html = (string) ob_get_clean();
	}
	do_action( 'shutdown' );
	return array( $html, $GLOBALS['fb_sent'] );
};
$all  = 'v1.111.1794659528';
$none = 'v1.000.1794659528';
/** Script tags that the consent script would start for this choice (run() starts only allowed categories). */
$runnable = static function ( string $html, string $cookie ) {
	$c = exsel_consent_parse( $cookie );
	preg_match_all( '/<script\b([^>]*)>(.*?)<\/script>/is', $html, $m, PREG_SET_ORDER );
	$out = 0;
	foreach ( $m as list( , $attrs, $body ) ) {
		if ( ! preg_match( "/fbq\\('(init|track)/", $body ) ) { continue; }   // only Meta pixel code counts, not the consent stub
		if ( ! preg_match( '/data-xs-consent="([a-z]+)"/', $attrs, $cat ) ) { $out++; continue; }   // not parked: runs at once
		if ( $c && ! empty( $c[ $cat[1] ] ) ) { $out++; }
	}
	return $out;
};

/* a clone given its own Envision pixel id still carries the main site's Facebook for WooCommerce id */
$GLOBALS['own_meta'] = 'envisionconnect.shop=4444444444444444';
list( $html, $sent ) = $request( 'https://envisionconnect.shop', 'envisionconnect.shop', $all );
ok( false === strpos( $html, FB_ID ) && array() === $sent, 'clone with its own Envision id: no Facebook for WooCommerce pixel or server event' );
ok( ! exsel_consent_has_meta(), 'clone with its own Envision id: no Meta loader' );
ok( false === strpos( $html, 'fbq(' ) && false === strpos( $html, 'fbevents' ) && false === strpos( $html, FB_ID ) && false === strpos( $html, '4444444444444444' ), 'clone with its own Envision id and a copied plugin id: no Meta code at all' );
ok( false === envision_meta_pixel_should_print_events() && false === strpos( $html, 'envision_fbq' ), 'clone with its own Envision id: no events queued or flushed' );
ok( false === strpos( $html, 'dataLayer=w.dataLayer' ), 'clone: no Google data layer or consent stub' );
ok( false === strpos( $html, "g('consent'" ) && false === strpos( $html, "fbq('consent'" ) && false === strpos( $html, 'function g()' ), 'clone: no consent command or stub in the page' );
unset( $GLOBALS['own_meta'] );

/* clone of envision-connect.com: copied database served on another host, and a store with its own home URL */
foreach ( array( array( 'https://envision-connect.com', 'envisionconnect.shop' ), array( 'https://envisionconnect.shop', 'envisionconnect.shop' ) ) as list( $home, $served ) ) {
	foreach ( array( 'marketing consent' => $all, 'no consent' => $none, 'no choice yet' => '' ) as $why => $cookie ) {
		list( $html, $sent ) = $request( $home, $served, $cookie );
		ok( false === strpos( $html, FB_ID ) && false === strpos( $html, 'fbevents' ) && false === strpos( $html, 'facebook.com/tr' ), "clone $home on $served, $why: no Facebook for WooCommerce output" );
		ok( 0 === $runnable( $html, $cookie ), "clone $home on $served, $why: no script the consent script would start" );
		ok( array() === $sent, "clone $home on $served, $why: no server event" );
		list( $frag, $sent ) = $request( $home, $served, $cookie, true );
		ok( '' === $frag && array() === $sent, "clone $home on $served, $why: AJAX add to basket sends nothing" );
	}
	ok( true === apply_filters( 'facebook_signals_held', false ) && false === apply_filters( 'facebook_for_woocommerce_integration_pixel_enabled', true ), "clone $home on $served: signals held and pixel off" );
	ok( ! exsel_consent_has_meta(), "clone $home on $served: no Meta loader offered" );
	ok( false !== strpos( (string) ( function () { ob_start(); exsel_consent_print_js(); return ob_get_clean(); } )(), "ck('wc_facebook_signals_state','held',MAX)" ), "clone $home on $served: the signals cookie stays held" );
	ob_start(); exsel_consent_print_js(); ok( false === strpos( (string) ob_get_clean(), 'dataLayer' ), "clone $home on $served: the footer script touches no dataLayer" );
	ob_start(); exsel_consent_print_js(); ok( false === strpos( (string) ob_get_clean(), "('consent'," ), "clone $home on $served: the footer script sends no consent command" );
}
/* a script the plugin prints some other way is still never started on a clone */
$request( 'https://envisionconnect.shop', 'envisionconnect.shop', $all );
$attrs = apply_filters( 'wc_facebook_pixel_script_attributes', array( 'type' => 'text/javascript' ) );
ok( 'text/plain' === $attrs['type'] && 'held' === $attrs['data-xs-consent'] && ! in_array( 'held', EXSEL_CONSENT_CATS, true ), 'clone: any other plugin script is parked under no category' );
/* trailing dot and letter case on the served host */
list( $html ) = $request( 'https://envision-connect.com', 'ENVISION-CONNECT.COM.', $all );
ok( false !== strpos( $html, FB_ID ), 'primary served as ENVISION-CONNECT.COM. : treated as the primary' );

/* envision-connect.com: unchanged */
foreach ( array( 'envision-connect.com', 'www.envision-connect.com:443' ) as $served ) {
	list( $html, $sent ) = $request( 'https://envision-connect.com', $served, $all );
	ok( false !== strpos( $html, "fbq('init', '" . FB_ID . "')" ) && substr_count( $html, 'data-xs-consent="marketing"' ) >= 3, "primary on $served: plugin pixel printed parked as marketing" );
	ok( false === strpos( $html, 'facebook.com/tr' ), "primary on $served: noscript image removed as before" );
	ok( $runnable( $html, $all ) >= 3 && 0 === $runnable( $html, $none ), "primary on $served: started only with marketing consent" );
	ok( array( FB_ID . ':ViewContent', FB_ID . ':Purchase' ) === $sent, "primary on $served, consent: server events sent" );
	list( , $sent ) = $request( 'https://envision-connect.com', $served, $none );
	ok( array() === $sent, "primary on $served, no consent: server events held" );
	list( $frag, $sent ) = $request( 'https://envision-connect.com', $served, $all, true );
	ok( false !== strpos( $frag, 'data-xs-consent="marketing"' ) && array( FB_ID . ':AddToCart', FB_ID . ':AddToCart' ) === $sent, "primary on $served, consent: AJAX add to basket as before" );
	ok( false === apply_filters( 'facebook_signals_held', false ) && true === apply_filters( 'facebook_for_woocommerce_integration_pixel_enabled', true ), "primary on $served: filters pass through" );
	ok( exsel_consent_has_meta(), "primary on $served: Meta loader offered" );
}

echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . "/$n\n";
exit( $fails ? 1 : 0 );
