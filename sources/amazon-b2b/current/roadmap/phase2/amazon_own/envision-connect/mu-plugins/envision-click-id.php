<?php
/**
 * Plugin Name: Envision ad click id to the order (R47-D)
 * Description: Keeps the ad click id (gclid, gbraid, wbraid) and the campaign tags (utm_*) from the landing page, through the
 *              basket, to the ORDER row (order meta), so a paid order can be tied to its ad. Nothing is stored in the browser by this
 *              file except, for a visitor who has accepted analytics or marketing, one first-party cookie (xs_click, 90 days).
 *
 * Who is tied, and how:
 *  - Consent given (xs_consent says analytics or marketing): the click is kept in the basket session AND in the xs_click cookie, so
 *    an order placed days later in a new session is still tied (basis consent_cookie / consent_session).
 *  - Consent refused or never given: NOTHING is kept and NO cookie is set by this file (default since 2026-12-03, Controller interim
 *    ruling): the order is unattributed and counts as zero for the ads (plan rule 7). Opt-in only: the filter
 *    envision_click_keep_for_basket returning true keeps the click in an existing WooCommerce basket session (basis basket_session).
 *  - A refuser's old xs_click cookie (consent withdrawn later) is never read and is expired.
 * Capture: PHP at wp_loaded (a page that is not served from the cache) and a tiny beacon script on every page that POSTs the allowed query
 * keys to /wp-json/envision/v1/click (a cached landing page never reaches PHP). The beacon stores nothing in the browser. Values are
 * allowlisted keys only, 1-100 characters from a safe set; anything else is dropped. Latest tagged click wins; a visit with no tags
 * never overwrites.
 * Order meta (private, read by the CRM): _envision_click_gclid, _envision_click_gbraid, _envision_click_wbraid,
 * _envision_click_utm_source, _envision_click_utm_medium, _envision_click_utm_campaign, _envision_click_utm_term,
 * _envision_click_utm_content, _envision_click_landed_gmt (ISO time the click was seen), _envision_click_basis.
 * Rollback: delete this file; nothing else is changed.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_CLICK_KEYS   = array( 'gclid', 'gbraid', 'wbraid', 'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content' );
const ENVISION_CLICK_COOKIE = 'xs_click';
const ENVISION_CLICK_SESS   = 'envision_click';
const ENVISION_CLICK_DAYS   = 90;

/** True when the Exsel Consent cookie says analytics or marketing was accepted. Fail closed: no or malformed cookie is no. */
function envision_click_consent(): bool {
	$c = isset( $_COOKIE['xs_consent'] ) && is_string( $_COOKIE['xs_consent'] ) ? $_COOKIE['xs_consent'] : '';
	return 1 === preg_match( '/^v1\.([01])([01])([01])\.(\d{9,11})$/', $c, $m ) && ( '1' === $m[2] || '1' === $m[3] );
}

/** The allowed keys from a raw map, each value cut and checked; [] when none survive. */
function envision_click_clean( $raw ): array {
	$out = array();
	if ( ! is_array( $raw ) ) {
		return $out;
	}
	foreach ( ENVISION_CLICK_KEYS as $k ) {
		if ( isset( $raw[ $k ] ) && is_string( $raw[ $k ] ) ) {
			$v = trim( $raw[ $k ] );
			if ( 1 === preg_match( '/^[A-Za-z0-9_.~\-+ ]{1,100}$/', $v ) ) {
				$out[ $k ] = $v;
			}
		}
	}
	return $out;
}

function envision_click_session() {
	if ( ! function_exists( 'WC' ) ) {
		return null;
	}
	if ( null === WC()->session && function_exists( 'wc_load_cart' ) ) {
		wc_load_cart();
	}
	return WC()->session ?: null;
}

/** The one place a cookie is sent (a test defines it first to capture it). */
if ( ! function_exists( 'envision_click_send_cookie' ) ) {
	function envision_click_send_cookie( string $value, int $expires ): void {
		setcookie( ENVISION_CLICK_COOKIE, $value, array( 'expires' => $expires, 'path' => '/', 'secure' => is_ssl(), 'httponly' => true, 'samesite' => 'Lax' ) );
	}
}

function envision_click_cookie_set( array $click ): void {
	envision_click_send_cookie( http_build_query( $click, '', '&', PHP_QUERY_RFC3986 ), time() + ENVISION_CLICK_DAYS * 86400 );
}

function envision_click_cookie_expire(): void {
	envision_click_send_cookie( '', time() - 3600 );
}

/** A visitor without current consent keeps no xs_click cookie: expire it (its value is never read). Runs on every front-end request that reaches PHP and on the beacon. */
function envision_click_expire_if_refused(): void {
	if ( isset( $_COOKIE[ ENVISION_CLICK_COOKIE ] ) && ! envision_click_consent() ) {
		envision_click_cookie_expire();
		unset( $_COOKIE[ ENVISION_CLICK_COOKIE ] );
	}
}

/** Keep one click. Returns how it was kept: consent_session, basket_session or '' (nowhere to keep it). */
function envision_click_record( array $params ): string {
	$click = envision_click_clean( $params );
	if ( ! $click ) {
		return '';
	}
	$click['_landed'] = gmdate( 'c' );
	$sess = envision_click_session();
	if ( envision_click_consent() ) {
		envision_click_cookie_set( $click );
		if ( $sess ) {
			$sess->set_customer_session_cookie( true );
			$sess->set( ENVISION_CLICK_SESS, $click );
		}
		return 'consent_session';
	}
	// Filter envision_click_keep_for_basket (default FALSE since 2026-12-03, Controller interim ruling pending the founder's privacy decision): return true to keep a refuser's click id in their existing basket session.
	if ( $sess && $sess->has_session() && apply_filters( 'envision_click_keep_for_basket', false ) ) {
		$sess->set( ENVISION_CLICK_SESS, $click ); // the basket's own session: no new cookie.
		return 'basket_session';
	}
	return '';
}

add_action(
	'wp_loaded',
	static function () {
		if ( ( ! is_admin() || wp_doing_ajax() ) && ! ( defined( 'WP_CLI' ) && WP_CLI ) ) {
			envision_click_expire_if_refused(); // every front-end request that reaches PHP, whatever its method: POST, AJAX and REST too.
		}
		if ( is_admin() || wp_doing_ajax() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || ( defined( 'WP_CLI' ) && WP_CLI ) || 'GET' !== ( $_SERVER['REQUEST_METHOD'] ?? '' ) ) {
			return;
		}
		envision_click_record( wp_unslash( $_GET ) ); // phpcs:ignore WordPress.Security.NonceVerification -- allowlisted keys and a safe character set only.
	},
	20
);

add_action(
	'rest_api_init',
	static function () {
		register_rest_route(
			'envision/v1',
			'/click',
			array(
				'methods'             => 'POST',
				'permission_callback' => '__return_true',
				'callback'            => static function ( $req ) {
					envision_click_expire_if_refused();
					$ip  = hash( 'sha256', (string) ( $_SERVER['REMOTE_ADDR'] ?? '' ) );
					$key = 'envision_click_rate_' . substr( $ip, 0, 24 );
					$n   = (int) get_transient( $key );
					if ( $n >= 30 ) {
						return new WP_REST_Response( array( 'ok' => false ), 429 );
					}
					set_transient( $key, $n + 1, 10 * MINUTE_IN_SECONDS );
					$body = $req->get_json_params();
					envision_click_record( is_array( $body ) ? $body : array() ); // what was kept is never reported back.
					return new WP_REST_Response( array( 'ok' => true ), 200 );
				},
			)
		);
	}
);

/** The beacon: nothing is read or written in the browser; only the allowed keys in the page's own query string are sent. Plain JS so the test can run it as printed. */
function envision_click_beacon_js(): string {
	$keys = wp_json_encode( ENVISION_CLICK_KEYS );
	return <<<JS
(function(w,d){
var K=$keys,q;try{q=new URLSearchParams(w.location.search);}catch(e){return;}
var b={},n=0;K.forEach(function(k){var v=q.get(k);if(v&&v.length<=100){b[k]=v;n++;}});
if(!n||!w.fetch){return;}
function send(){try{w.fetch('/wp-json/envision/v1/click',{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});}catch(e){}}
send();
// Land first, accept after: the banner's xs:consent event re-sends the click held in this page's memory only (no storage, no cookie
// before consent). A refusal sends nothing; a later page that no longer carries the click in its URL has nothing to send.
var again=false;
d.addEventListener('xs:consent',function(e){var c=(e&&e.detail)||{};if(!again&&c.set===true&&(c.a===true||c.m===true)){again=true;send();}});
})(window,document);
JS;
}

add_action(
	'wp_footer',
	static function () {
		if ( is_admin() ) {
			return;
		}
		echo "<script id=\"envision-click-beacon\">\n" . envision_click_beacon_js() . "\n</script>\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static script, keys from a constant.
	},
	120
);

/** The value when it is a real UTC ISO-8601 timestamp as gmdate('c') writes it, else ''. */
function envision_click_valid_time( string $t ): string {
	$d = DateTime::createFromFormat( 'Y-m-d\TH:i:sP', $t, new DateTimeZone( 'UTC' ) );
	return $d && $d->format( 'Y-m-d\TH:i:sP' ) === $t && '+00:00' === $d->format( 'P' ) ? $t : '';
}

/** Put the click on the order: the basket session first, else (consent now given) the cookie. Never overwrites a tied order. */
function envision_click_to_order( $order ): void {
	if ( ! is_object( $order ) || '' !== (string) $order->get_meta( '_envision_click_basis', true ) ) {
		return;
	}
	$click = array();
	$basis = '';
	$sess  = envision_click_session();
	if ( $sess ) {
		$s = $sess->get( ENVISION_CLICK_SESS );
		if ( is_array( $s ) ) {
			$click = $s;
			$basis = envision_click_consent() ? 'consent_session' : 'basket_session';
		}
	}
	if ( isset( $_COOKIE[ ENVISION_CLICK_COOKIE ] ) ) {
		if ( envision_click_consent() ) {
			if ( ! $click && is_string( $_COOKIE[ ENVISION_CLICK_COOKIE ] ) ) {
				parse_str( $_COOKIE[ ENVISION_CLICK_COOKIE ], $c );
				$click = is_array( $c ) ? $c : array();
				$basis = 'consent_cookie';
			}
		} else {
			envision_click_cookie_expire(); // consent withdrawn or never given: the old cookie is not read.
		}
	}
	$landed = isset( $click['_landed'] ) && is_string( $click['_landed'] ) ? envision_click_valid_time( $click['_landed'] ) : '';
	$clean  = envision_click_clean( $click );
	if ( ! $clean ) {
		return;
	}
	foreach ( $clean as $k => $v ) {
		$order->update_meta_data( '_envision_click_' . $k, $v );
	}
	$order->update_meta_data( '_envision_click_landed_gmt', $landed );
	$order->update_meta_data( '_envision_click_basis', $basis );
}

add_action( 'woocommerce_checkout_create_order', 'envision_click_to_order', 20, 1 );
add_action( 'woocommerce_store_api_checkout_update_order_meta', 'envision_click_to_order', 20, 1 );
