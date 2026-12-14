<?php
/**
 * Plugin Name: Envision Connect — assistant bridge
 * Description: The WordPress side of the Envision assistant. (1) A signed, read-only catalogue API for the assistant's
 *   ingestion and search: GET /wp-json/t2x-catalogue/v1/search and /export. (2) The visitor session and the signed
 *   assertion: POST /wp-json/t2x-assistant/v1/session issues or rotates an httpOnly session cookie plus a CSRF token, and
 *   POST /wp-json/t2x-assistant/v1/turn checks both, reads consent and forwards the turn to the assistant service with a
 *   60-second signed assertion. The browser never holds a credential for the assistant service.
 *   (3) The P2 tools (card C2): GET /t2x-catalogue/v1/live (signed live facts: price as the product page shows it, stock
 *   band, minimum order), POST /t2x-assistant/v1/order/request-code and /order/verify (order status by a one-time code
 *   mailed to the order's email, or for the signed-in owner), /cart/confirm (the visitor's click on a cart line the
 *   assistant proposed; trade customers only) and /forget (erasure: the service forgets the session, then this site does).
 * Version: 1.1.0
 *
 * Built from existing code, not recoded (founder rule):
 *  - Signature, clock skew, single-use nonce and uniform refusal: ff-amz-verify.php (HMAC token, hash_equals, rate
 *    limit, "never say which part failed"), envision_dhl_signature() in envision-shipping.php ("t=..,v1=HMAC(t.body)")
 *    and apps/customer-search/netlify/functions/delivery-lookup.js (300 s window, nonce accepted once, checked only after
 *    the signature).
 *  - Rate limits: Exsel Shield's exsel_shield_bump() counters, the store's one rate counter (Shield is live there). No
 *    counter is re-implemented here: without Shield every route answers 503 (fail closed). Refusals are logged through
 *    exsel_shield_log().
 *  - Single-use nonce claim: the row-count check of envision_dhl_cli_budget_ok() in envision-shipping.php (one SQL
 *    statement on wp_options whose affected-row count decides; a non-autoloaded option per claim, old ones deleted in a
 *    bounded batch). wp_cache_add() instead when a persistent object cache is in use.
 *  - Search: the theme's own engine, theme2exsel_search_run(), and its index (uploads/t2x-search/index.json, built by
 *    theme2exsel_search_build_index()). Export pages over that index and adds only the fields it lacks, using the
 *    theme's own helpers (theme2exsel_pdp_spec_groups, theme2exsel_pdp_bullets, theme2exsel_pdp_images,
 *    theme2exsel_term_label), so the assistant sees exactly what a shopper sees. Price band: the bands of
 *    scripts/oneshot/qogita_eu_recon.py price_band().
 *  - Session: the Shield token endpoint's uncached issue (nocache_headers) plus LiteSpeed's
 *    litespeed_control_set_nocache action as used in envision-meta-pixel.php / envision-vat-invoice.php; cookie flags
 *    from apps/customer-search/netlify/functions/lib/auth.js.
 *  - Consent: exsel_consent_allows('functional') from security/exsel-consent (read only; essential when absent).
 *  - Trade customer: the trade rule of envision-pricing-bridge.php (a signed-in user is a trade customer).
 *
 * Configuration (wp-config.php constants, else options of the same purpose). Unset or short (< 32 characters) secret
 * means the routes do not exist (404), like delivery-lookup.js and ff-amz-verify.php:
 *   T2X_CATALOGUE_SECRET       (option t2x_catalogue_secret)       catalogue HMAC secret, shared with the assistant
 *   ENVISION_ASSERTION_SECRET  (option envision_assertion_secret)  assertion HMAC secret, shared with the assistant
 *   T2X_ASSISTANT_URL          (option t2x_assistant_url)          the assistant's https turn URL
 * Kill switch: define( 'T2X_BRIDGE_OFF', true ).
 *
 * Contracts (the assistant service must match these exactly):
 *  - Catalogue request header  X-T2X-Signature: t=<unix>,n=<nonce 16-64 of [A-Za-z0-9_-]>,s=<hex HMAC-SHA256>
 *    over "<t>.<n>.<METHOD>.<path?query>", where path?query is the request target exactly as sent (REQUEST_URI),
 *    e.g. "/wp-json/t2x-catalogue/v1/search?q=hp%2062xl&limit=20". |now - t| <= 300 s; a nonce is accepted once.
 *    Parameters are read from the signed query string only; a catalogue request with a body is refused (400).
 *  - Assertion header  X-T2X-Assertion: v1.<P>.<hex HMAC-SHA256(ENVISION_ASSERTION_SECRET, P)>, where P is the
 *    base64url (no padding) of the JSON {"sid","consent":"functional"|"essential","trade_customer_id":int|null,
 *    "exp":<unix, now+60>,"nonce":<32 hex>}. The MAC input is the ASCII string P itself. sid is an opaque id derived
 *    from the cookie (HMAC), never the cookie value. The verifier rejects exp < now and a nonce seen before.
 *  - Live facts  GET /wp-json/t2x-catalogue/v1/live?ids=<1-20 comma-separated ids>[&trade_customer_id=<id from the
 *    assertion>], signed as above. Per id: {id, purchasable, price_display: {amount, currency, incl_vat, label} | null,
 *    price_on_enquiry, stock_status, in_stock_qty_band: none|low|ok, moq, checked_at}; never a count, cost or supplier.
 *  - Cart token (issued by the service, checked by /cart/confirm)  v1.<P>.<hex HMAC-SHA256(ENVISION_ASSERTION_SECRET, P)>,
 *    P = base64url (no padding) of JSON {"sid","product_id":int,"qty":int,"price_shown":"<amount as /live gave it>",
 *    "exp":<unix, at most now+600>,"jti":<16-64 of [A-Za-z0-9_-]>}; sid is the assertion's sid; a jti is accepted once.
 *  - Erasure  POST <T2X_ASSISTANT_URL with its final /turn replaced by /forget>, body {}, with the same X-T2X-Assertion.
 *  - Built on (P2): theme2exsel's uniform price helper (inc/price-presentation.php: theme2exsel_product_has_price,
 *    theme2exsel_price_view, theme2exsel_price_view_html), envision-checkout-guards.php envision_guard_minimum_order(),
 *    envision-pricing-bridge.php's trade rule (woocommerce_is_purchasable), ff-amz-verify.php's token check (exp, nonce,
 *    HMAC, uniform failure), envision-vat-invoice.php can_view() (hash_equals; the signed-in customer who placed the
 *    order), WooCommerce's mailer wrapper with envision-store-fixes.php envision_email_company_html(), queued through
 *    Action Scheduler (else WP-Cron); envision-shipping.php envision_dhl_cli_budget_ok()'s conditional UPDATE for the
 *    per-code attempt counter; WooCommerce's woocommerce_add_to_cart_validation validators before every cart add.
 *  - Trade customer (t2x_bridge_trade_id): the store's rule is "signed in" (envision-pricing-bridge.php:108-131; no
 *    approval meta or B2B role exists), minus staff accounts.
 */

defined( 'ABSPATH' ) || exit;

if ( defined( 'T2X_BRIDGE_OFF' ) && T2X_BRIDGE_OFF ) {
	return;
}

const T2X_BRIDGE_VERSION         = '1.1.0';
const T2X_BRIDGE_SKEW            = 300;     // seconds a catalogue signature may be early or late
const T2X_BRIDGE_NONCE_TTL       = 900;     // a claim outlives every signature that can carry its nonce: 2 x 300 s skew + 300 s
const T2X_BRIDGE_NONCE_PREFIX    = 't2x_cn_';
const T2X_BRIDGE_NONCE_GC_ODDS   = 50;      // one claim in 50 also deletes expired claims
const T2X_BRIDGE_NONCE_GC_BATCH  = 500;     // at most this many rows per clean-up
const T2X_BRIDGE_MIN_SECRET      = 32;
const T2X_BRIDGE_COOKIE          = 't2x_as';
const T2X_BRIDGE_SESSION_IDLE    = 1800;    // plan 12.1: 30 minutes idle
const T2X_BRIDGE_SESSION_MAX     = 86400;   // plan 12.1: 24 hours absolute, rotation included
const T2X_BRIDGE_ASSERT_TTL      = 60;      // plan 12.1: assertion expiry 60 s
const T2X_BRIDGE_MAX_BODY        = 65536;   // bytes of one turn body
const T2X_BRIDGE_CATALOGUE_1M    = 120;     // signed catalogue calls a minute from one IP (export is ~35 pages)
const T2X_BRIDGE_SESSION_10M     = 20;      // session issues per 10 minutes from one IP
const T2X_BRIDGE_TURN_IP_1M      = 30;      // plan 13.2: 30 requests a minute per IP
const T2X_BRIDGE_TURN_SESSION_1H = 60;      // plan 13.2: 60 requests an hour per session
const T2X_BRIDGE_UPSTREAM_SECS   = 25;
// Upper bound (exclusive) => label, from scripts/oneshot/qogita_eu_recon.py price_band(); anything above is '>=1000'.
const T2X_BRIDGE_PRICE_BANDS     = array( 5 => '<5', 10 => '5-10', 25 => '10-25', 50 => '25-50', 100 => '50-100', 250 => '100-250', 1000 => '250-1000' );
// The export record, in order. No price and no stock count leave this endpoint: a band and an in-stock flag only.
const T2X_BRIDGE_EXPORT_KEYS     = array( 'id', 'upi', 'title', 'sku', 'envision_gtin14', '_global_unique_id', 'brand', 'mpn', 'category_ids', 'category_path', 'short_description', 'specs', 'images', 'permalink', 'updated_at', 'price_band', 'in_stock' );
const T2X_BRIDGE_SEARCH_KEYS     = array( 'id', 'rank', 'title', 'sku', 'envision_gtin14', 'brand', 'category_ids', 'permalink', 'image' );
// P2 tools (card C2).
const T2X_BRIDGE_LIVE_MAX_IDS    = 20;
const T2X_BRIDGE_LIVE_KEYS       = array( 'id', 'purchasable', 'price_display', 'price_on_enquiry', 'stock_status', 'in_stock_qty_band', 'moq', 'checked_at' );
const T2X_BRIDGE_LOW_STOCK       = 10;      // fewer counted units than this (or than the minimum order) is "low"
const T2X_BRIDGE_TOOL_IP_1M      = 30;      // order, cart and forget calls a minute from one IP
const T2X_BRIDGE_ORDER_CODE_TTL  = 600;     // a code lives 10 minutes
const T2X_BRIDGE_ORDER_CODE_TRIES = 5;      // wrong codes before a code is dead
const T2X_BRIDGE_ORDER_1H        = 5;       // plan 12.1: 5 order attempts an hour, per session and per order
const T2X_BRIDGE_ORDER_CODES_1H  = 3;       // codes mailed for one order number an hour (no mail bombing)
const T2X_BRIDGE_ORDER_KEYS      = array( 'order_number', 'status', 'status_label', 'date_created', 'date_paid', 'date_completed', 'tracking' );
const T2X_BRIDGE_CART_TOKEN_MAX  = 600;     // plan 12.1: a cart confirmation lives at most 10 minutes
const T2X_BRIDGE_CART_MAX_QTY    = 9999;
const T2X_BRIDGE_MAIL_HOOK       = 't2x_bridge_order_code_mail';   // queued order-code mail (Action Scheduler, else WP-Cron)

/* ------------------------------------------------------------------------------------------------------------------
 * Pure functions (no WordPress calls): unit-tested in qa/envision-connect/test_assistant_bridge.php
 * ------------------------------------------------------------------------------------------------------------------ */

function t2x_bridge_secret_ok( string $secret ): bool {
	return strlen( $secret ) >= T2X_BRIDGE_MIN_SECRET;
}

/** What a catalogue caller signs. */
function t2x_bridge_sign_base( int $t, string $n, string $method, string $target ): string {
	return $t . '.' . $n . '.' . strtoupper( $method ) . '.' . $target;
}

/** The X-T2X-Signature header value (the caller's side; used by tests and by any PHP caller). */
function t2x_bridge_sign( string $secret, int $t, string $n, string $method, string $target ): string {
	return 't=' . $t . ',n=' . $n . ',s=' . hash_hmac( 'sha256', t2x_bridge_sign_base( $t, $n, $method, $target ), $secret );
}

/** {t, n, s} or null when the header is not exactly the documented shape. */
function t2x_bridge_parse_signature( string $header ): ?array {
	if ( strlen( $header ) > 200 || ! preg_match( '/^t=(\d{9,11}),n=([A-Za-z0-9_-]{16,64}),s=([a-f0-9]{64})$/D', $header, $m ) ) {
		return null;
	}
	return array( 't' => (int) $m[1], 'n' => $m[2], 's' => $m[3] );
}

/**
 * '' when the catalogue request is genuine, otherwise the reason (for our log only; the caller always gets the same
 * 401). The nonce is claimed last, so a forged or stale request can never use up a genuine caller's nonce.
 *
 * @param callable $claim_nonce fn(string $nonce): bool, true the first time a nonce is seen.
 */
function t2x_bridge_signature_problem( string $header, string $secret, string $method, string $target, int $now, callable $claim_nonce ): string {
	if ( ! t2x_bridge_secret_ok( $secret ) ) {
		return 'not_configured';
	}
	$sig = t2x_bridge_parse_signature( $header );
	if ( null === $sig ) {
		return 'malformed';
	}
	if ( abs( $now - $sig['t'] ) > T2X_BRIDGE_SKEW ) {
		return 'expired';
	}
	$want = hash_hmac( 'sha256', t2x_bridge_sign_base( $sig['t'], $sig['n'], $method, $target ), $secret );
	if ( ! hash_equals( $want, $sig['s'] ) ) {
		return 'bad_signature';
	}
	if ( ! $claim_nonce( $sig['n'] ) ) {
		return 'replayed';
	}
	return '';
}

function t2x_bridge_b64url( string $raw ): string {
	return rtrim( strtr( base64_encode( $raw ), '+/', '-_' ), '=' );
}

/** Consent as the assistant sees it: only 'functional' or 'essential'. */
function t2x_bridge_consent_label( bool $functional ): string {
	return $functional ? 'functional' : 'essential';
}

/** The X-T2X-Assertion header value. */
function t2x_bridge_assertion( string $secret, string $sid, string $consent, ?int $trade_customer_id, int $now, string $nonce ): string {
	$claims  = array(
		'sid'               => $sid,
		'consent'           => 'functional' === $consent ? 'functional' : 'essential',
		'trade_customer_id' => ( null !== $trade_customer_id && $trade_customer_id > 0 ) ? $trade_customer_id : null,
		'exp'               => $now + T2X_BRIDGE_ASSERT_TTL,
		'nonce'             => $nonce,
	);
	$payload = t2x_bridge_b64url( (string) json_encode( $claims, JSON_UNESCAPED_SLASHES ) );
	return 'v1.' . $payload . '.' . hash_hmac( 'sha256', $payload, $secret );
}

/** A store price as a band label, or null when the product has no price (shown as "Price on enquiry"). */
function t2x_bridge_price_band( $price ): ?string {
	if ( ! is_numeric( $price ) || (float) $price <= 0 ) {
		return null;
	}
	foreach ( T2X_BRIDGE_PRICE_BANDS as $below => $label ) {
		if ( (float) $price < $below ) {
			return $label;
		}
	}
	return '>=1000';
}

/**
 * The product's UPI from its private stamp ('' when absent or malformed). Never derived from SKU, EAN or ASIN.
 * A UPI is for server-side joins only: it goes to the signed export and the pricing request, never to a shopper.
 */
function t2x_bridge_upi( string $raw ): string {
	return preg_match( '/^(GTIN-\d{14}|ASIN-[A-Z]{2}-[A-Z0-9]{10}|MPN-[A-Z0-9]{2}-.+)$/D', $raw ) ? $raw : '';
}

/** The envision_gtin14 stamp only when it is exactly 14 digits ('' otherwise; never a guessed code). */
function t2x_bridge_gtin14( string $raw ): string {
	$raw = trim( $raw );
	return preg_match( '/^\d{14}$/D', $raw ) ? $raw : '';
}

/** A site-relative URL from the index made absolute on the site's own origin. */
function t2x_bridge_abs_url( string $origin, string $rel ): string {
	if ( '' === $rel ) {
		return '';
	}
	if ( preg_match( '#^https?://#i', $rel ) ) {
		return $rel;
	}
	return rtrim( $origin, '/' ) . '/' . ltrim( $rel, '/' );
}

/** index.json (theme2exsel_search_build_index) as id => doc, plus its build time. */
function t2x_bridge_index_map( $json ): ?array {
	if ( ! is_array( $json ) || ! isset( $json['docs'] ) || ! is_array( $json['docs'] ) ) {
		return null;
	}
	$docs = array();
	foreach ( $json['docs'] as $d ) {
		if ( is_array( $d ) && isset( $d['id'] ) && (int) $d['id'] > 0 ) {
			$docs[ (int) $d['id'] ] = $d;
		}
	}
	return array( 'built' => (string) ( $json['built'] ?? '' ), 'docs' => $docs );
}

/**
 * One export record: index fields where the index has them (title, brand, permalink, category ids), the rest from the
 * live product ($live). Fixed keys, in T2X_BRIDGE_EXPORT_KEYS order.
 */
function t2x_bridge_export_doc( array $ix, array $live ): array {
	$band = t2x_bridge_price_band( $live['price'] ?? null );
	return array(
		'id'                => (int) ( $ix['id'] ?? 0 ),
		'upi'               => t2x_bridge_upi( (string) ( $live['upi'] ?? '' ) ),
		'title'             => (string) ( $ix['t'] ?? '' ),
		'sku'               => (string) ( $live['sku'] ?? '' ),
		'envision_gtin14'   => t2x_bridge_gtin14( (string) ( $live['gtin14'] ?? '' ) ),
		'_global_unique_id' => (string) ( $live['guid'] ?? '' ),
		'brand'             => (string) ( $ix['b'] ?? '' ),
		'mpn'               => (string) ( $live['mpn'] ?? '' ),
		'category_ids'      => array_values( array_map( 'intval', (array) ( $ix['g'] ?? array() ) ) ),
		'category_path'     => array_values( (array) ( $live['category_path'] ?? array() ) ),
		'short_description' => (string) ( $live['short_description'] ?? '' ),
		'specs'             => array_values( (array) ( $live['specs'] ?? array() ) ),
		'images'            => array_values( array_map( 'strval', (array) ( $live['images'] ?? array() ) ) ),
		'permalink'         => t2x_bridge_abs_url( (string) ( $live['origin'] ?? '' ), (string) ( $ix['u'] ?? '' ) ),
		'updated_at'        => (string) ( $live['updated_at'] ?? '' ),
		'price_band'        => null === $band ? null : array( 'currency' => (string) ( $live['currency'] ?? '' ), 'band' => $band ),
		'in_stock'          => (bool) ( $live['in_stock'] ?? false ),
	);
}

/** One search hit: minimal public fields, in T2X_BRIDGE_SEARCH_KEYS order. */
function t2x_bridge_search_item( array $ix, array $meta, int $rank, string $origin ): array {
	return array(
		'id'              => (int) ( $ix['id'] ?? 0 ),
		'rank'            => $rank,
		'title'           => (string) ( $ix['t'] ?? '' ),
		'sku'             => (string) ( $meta['sku'] ?? '' ),
		'envision_gtin14' => t2x_bridge_gtin14( (string) ( $meta['gtin14'] ?? '' ) ),
		'brand'           => (string) ( $ix['b'] ?? '' ),
		'category_ids'    => array_values( array_map( 'intval', (array) ( $ix['g'] ?? array() ) ) ),
		'permalink'       => t2x_bridge_abs_url( $origin, (string) ( $ix['u'] ?? '' ) ),
		'image'           => t2x_bridge_abs_url( $origin, (string) ( $ix['m'] ?? '' ) ),
	);
}

/** setcookie() options for the session cookie: never readable by page scripts, https only, not sent cross-site. */
function t2x_bridge_cookie_options( int $expires, string $path ): array {
	return array( 'expires' => $expires, 'path' => '' !== $path ? $path : '/', 'secure' => true, 'httponly' => true, 'samesite' => 'Lax' );
}

/** A session id from the cookie must be 64 hex characters (32 random bytes). */
function t2x_bridge_session_id_ok( string $raw ): bool {
	return (bool) preg_match( '/^[a-f0-9]{64}$/D', $raw );
}

/** Storage key of a session: the cookie value itself is never stored. */
function t2x_bridge_session_key( string $raw, string $salt ): string {
	return substr( hash_hmac( 'sha256', 'key|' . $raw, $salt ), 0, 40 );
}

/** The id the assistant service sees: derived from the cookie, cannot be turned back into it. */
function t2x_bridge_public_sid( string $raw, string $salt ): string {
	return substr( hash_hmac( 'sha256', 'sid|' . $raw, $salt ), 0, 32 );
}

/** '' when the stored session is live, otherwise why not (idle 30 min, absolute 24 h). */
function t2x_bridge_session_problem( $rec, int $now ): string {
	if ( ! is_array( $rec ) || ! isset( $rec['created'], $rec['last'], $rec['csrf'] ) ) {
		return 'no_session';
	}
	if ( $now - (int) $rec['created'] > T2X_BRIDGE_SESSION_MAX ) {
		return 'expired_absolute';
	}
	if ( $now - (int) $rec['last'] > T2X_BRIDGE_SESSION_IDLE ) {
		return 'expired_idle';
	}
	return '';
}

/** Plan 12.1: the session id rotates on login and on consent change. */
function t2x_bridge_needs_rotation( array $rec, int $uid, string $consent ): bool {
	return (int) ( $rec['uid'] ?? 0 ) !== $uid || (string) ( $rec['consent'] ?? '' ) !== $consent;
}

/** A POST from a browser must come from this site's own origin (no Origin header: not a browser, cookie rules apply). */
function t2x_bridge_origin_ok( string $origin, string $home ): bool {
	if ( '' === $origin ) {
		return true;
	}
	$o = parse_url( strtolower( $origin ) );
	$h = parse_url( strtolower( $home ) );
	if ( ! is_array( $o ) || ! is_array( $h ) || empty( $o['host'] ) || empty( $h['host'] ) ) {
		return false;
	}
	$port = static function ( array $u ): int {
		return (int) ( $u['port'] ?? ( 'https' === ( $u['scheme'] ?? '' ) ? 443 : 80 ) );
	};
	return ( $o['scheme'] ?? '' ) === ( $h['scheme'] ?? '' ) && $o['host'] === $h['host'] && $port( $o ) === $port( $h );
}

/** '' when a turn body is a JSON object within the size cap. */
function t2x_bridge_turn_body_problem( string $raw ): string {
	if ( '' === $raw ) {
		return 'empty';
	}
	if ( strlen( $raw ) > T2X_BRIDGE_MAX_BODY ) {
		return 'too_large';
	}
	return json_decode( $raw ) instanceof stdClass ? '' : 'not_json_object';
}

/** The assistant URL must be https with a host (no plain http, no relative URL). */
function t2x_bridge_upstream_ok( string $url ): bool {
	return 'https' === strtolower( (string) parse_url( $url, PHP_URL_SCHEME ) ) && '' !== (string) parse_url( $url, PHP_URL_HOST );
}

/** Storage key of a nonce claim (the nonce itself is never stored). */
function t2x_bridge_nonce_key( string $nonce ): string {
	return T2X_BRIDGE_NONCE_PREFIX . substr( hash( 'sha256', $nonce ), 0, 32 );
}

/** A claim's stored value: its expiry, fixed width, so expired claims compare as strings in SQL. */
function t2x_bridge_nonce_expiry( int $now ): string {
	return sprintf( '%010d', $now + T2X_BRIDGE_NONCE_TTL );
}

/** HTTP status for a rate check: 0 go on, 429 over the limit, 503 when the store's counter is not there ($count null). */
function t2x_bridge_rate_status( ?int $count, int $limit ): int {
	if ( null === $count ) {
		return 503;
	}
	return $count > $limit ? 429 : 0;
}

/**
 * The hourly per-session counter's subject: the session's rate-limit id, which a rotation copies to the new session, so
 * a new cookie never brings a new allowance. Records written before the id existed fall back to their storage key.
 */
function t2x_bridge_rl_subject( array $rec, string $skey ): string {
	$rl = (string) ( $rec['rl'] ?? '' );
	return preg_match( '/^[a-f0-9]{32}$/D', $rl ) ? $rl : substr( $skey, 0, 20 );
}

/** One signed query parameter as a string ('' when absent or not a scalar). */
function t2x_bridge_qparam( array $query, string $key ): string {
	return isset( $query[ $key ] ) && is_scalar( $query[ $key ] ) ? (string) $query[ $key ] : '';
}

/* ---- P2 tools: live facts, order status, cart confirmation, forget (card C2) ---- */

/** base64url (no padding) back to bytes; null when it is not base64url. */
function t2x_bridge_b64url_decode( string $s ): ?string {
	if ( '' === $s || ! preg_match( '/^[A-Za-z0-9_-]+$/D', $s ) ) {
		return null;
	}
	$raw = base64_decode( strtr( $s, '-_', '+/' ) . str_repeat( '=', ( 4 - strlen( $s ) % 4 ) % 4 ), true );
	return false === $raw ? null : $raw;
}

/** The ids of a /live request: 1-20 distinct positive integers, in the caller's order; null when the list is not that. */
function t2x_bridge_live_ids( string $raw ): ?array {
	if ( '' === $raw || strlen( $raw ) > 400 || ! preg_match( '/^\d{1,12}(,\d{1,12})*$/D', $raw ) ) {
		return null;
	}
	$ids = array_values( array_unique( array_map( 'intval', explode( ',', $raw ) ) ) );
	if ( in_array( 0, $ids, true ) || count( $ids ) > T2X_BRIDGE_LIVE_MAX_IDS ) {
		return null;
	}
	return $ids;
}

/**
 * The price a shopper sees, from the theme's own price view (theme2exsel_price_view) and its rendered line: the amount
 * the page leads with (excl. VAT for net + VAT, the total for an all-inclusive price, the lowest of a range), its currency,
 * whether it includes VAT, and the page's own text. Null means "Price on enquiry", as the page shows it.
 */
function t2x_bridge_price_display( ?array $view, bool $has_price, string $label ): ?array {
	if ( ! $has_price || ! is_array( $view ) || 'price' !== ( $view['state'] ?? '' ) ) {
		return null;
	}
	$incl   = 'all_inclusive' === ( $view['presentation'] ?? '' );
	$amount = array_values( (array) ( $incl ? ( $view['gross'] ?? array() ) : ( $view['net'] ?? array() ) ) )[0] ?? null;
	if ( ! is_numeric( $amount ) || (float) $amount <= 0 ) {
		return null;
	}
	return array(
		'amount'   => (string) $amount,
		'currency' => (string) ( $view['currency'] ?? '' ),
		'incl_vat' => $incl,
		'label'    => trim( (string) preg_replace( '/\s+/u', ' ', $label ) ),
	);
}

/** Stock as a band, never a count: none (cannot ship), low (under the low line or under the minimum order) or ok. */
function t2x_bridge_qty_band( bool $in_stock, bool $manages_stock, ?int $qty, int $moq ): string {
	if ( ! $in_stock ) {
		return 'none';
	}
	if ( ! $manages_stock || null === $qty ) {
		return 'ok';   // in stock and not counted: the store sells it without a count
	}
	if ( $qty <= 0 ) {
		return 'none';
	}
	return $qty < max( T2X_BRIDGE_LOW_STOCK, $moq ) ? 'low' : 'ok';
}

/** One /live record, fixed keys in T2X_BRIDGE_LIVE_KEYS order. Nothing else leaves: no count, no cost, no supplier. */
function t2x_bridge_live_record( array $f, int $now ): array {
	$display = t2x_bridge_price_display( $f['view'] ?? null, (bool) ( $f['has_price'] ?? false ), (string) ( $f['label'] ?? '' ) );
	$moq     = max( 1, (int) ( $f['moq'] ?? 0 ) );
	$status  = (string) ( $f['stock_status'] ?? '' );
	return array(
		'id'                => (int) ( $f['id'] ?? 0 ),
		'purchasable'       => (bool) ( $f['purchasable'] ?? false ) && null !== $display && 'outofstock' !== $status,
		'price_display'     => $display,
		'price_on_enquiry'  => null === $display,
		'stock_status'      => in_array( $status, array( 'instock', 'outofstock', 'onbackorder' ), true ) ? $status : 'outofstock',
		'in_stock_qty_band' => t2x_bridge_qty_band( (bool) ( $f['in_stock'] ?? false ), (bool) ( $f['manages_stock'] ?? false ), isset( $f['qty'] ) && is_numeric( $f['qty'] ) ? (int) $f['qty'] : null, $moq ),
		'moq'               => $moq,
		'checked_at'        => gmdate( 'Y-m-d\TH:i:s\Z', $now ),
	);
}

/**
 * The text shown when the basket refuses a line: the store's own notices (Min/Max, step) but never one that states stock
 * (WooCommerce's "we have N in stock"), because the assistant gives stock as a band, never a count (Codex QA R1 P1).
 */
function t2x_bridge_refusal_text( array $notes ): string {
	$keep = array();
	foreach ( $notes as $n ) {
		$t = html_entity_decode( wp_strip_all_tags( (string) $n ), ENT_QUOTES, 'UTF-8' );
		if ( '' !== trim( $t ) && ! preg_match( '/\bstock\b|\bavailable\b|\bremaining\b|\bleft\b/i', $t ) ) {
			$keep[] = $t;
		}
	}
	return $keep ? implode( ' ', $keep ) : 'The basket could not take this line.';
}

/** Two money amounts are the same price (to a hundredth of a penny); anything not numeric never matches. */
function t2x_bridge_same_amount( $a, $b ): bool {
	return is_numeric( $a ) && is_numeric( $b ) && number_format( (float) $a, 4, '.', '' ) === number_format( (float) $b, 4, '.', '' );
}

/** An order number as typed ("#1234" or "1234"): the digits, or '' (WooCommerce order numbers are the order id here). */
function t2x_bridge_order_number( $raw ): string {
	$s = ltrim( trim( is_scalar( $raw ) ? (string) $raw : '' ), '#' );
	return preg_match( '/^[1-9]\d{0,11}$/D', $s ) ? $s : '';
}

/**
 * The 6-digit code of one request (leading zeros kept), derived from a random per-request nonce with the site salt. The
 * queued mail job carries only the nonce, so no code is ever stored, in plain text or otherwise, outside the mail itself.
 */
function t2x_bridge_order_code_for( string $okey, string $nonce, string $salt ): string {
	return sprintf( '%06d', hexdec( substr( hash_hmac( 'sha256', 'code|' . $okey . '|' . $nonce, $salt ), 0, 8 ) ) % 1000000 );
}

/** What is stored for a code: an HMAC bound to the order and the session, never the code. */
function t2x_bridge_order_code_hash( string $code, string $okey, string $salt ): string {
	return hash_hmac( 'sha256', 'ocode|' . $code . '|' . $okey, $salt );
}

/** The billing email matches what the visitor typed (case and spaces ignored): both hashed and compared on every path. */
function t2x_bridge_email_matches( string $billing, string $typed ): bool {
	$same = hash_equals( hash( 'sha256', strtolower( trim( $billing ) ) ), hash( 'sha256', strtolower( trim( $typed ) ) ) );
	return $same && '' !== trim( $billing );
}

/**
 * '' when a code is right, else why not (our log only; the visitor always gets the same answer). A record holds the code
 * hash and its expiry. $attempt_ok is this attempt's slot, taken atomically by the caller (t2x_bridge_attempt_ok) before
 * the check; the hash comparison runs on every path, so a missing order or record costs the same.
 */
function t2x_bridge_order_code_problem( $rec, string $code, string $okey, string $salt, int $now, bool $attempt_ok ): string {
	$given = t2x_bridge_order_code_hash( preg_match( '/^\d{6}$/D', $code ) ? $code : 'x', $okey, $salt );
	$want  = is_array( $rec ) && is_string( $rec['h'] ?? null ) && 64 === strlen( $rec['h'] ) ? $rec['h'] : str_repeat( '0', 64 );
	$same  = hash_equals( $want, $given );
	if ( ! is_array( $rec ) || '' === (string) ( $rec['h'] ?? '' ) ) {
		return 'no_code';
	}
	if ( (int) ( $rec['exp'] ?? 0 ) < $now ) {
		return 'expired';
	}
	if ( ! $attempt_ok ) {
		return 'too_many_tries';
	}
	return $same ? '' : 'wrong_code';
}

/** The key whose attempt counter and one-time consumption guard a code: the code's hash, or a stand-in when there is none. */
function t2x_bridge_code_guard_key( $rec, string $okey, string $salt ): string {
	$h = is_array( $rec ) && is_string( $rec['h'] ?? null ) ? $rec['h'] : '';
	return '' !== $h ? $h : hash_hmac( 'sha256', 'nocode|' . $okey, $salt );
}

/** A fresh attempt-counter row: the claim expiry (fixed width, as nonce claims) followed by the count, 0. */
function t2x_bridge_attempt_row( int $now ): string {
	return t2x_bridge_nonce_expiry( $now ) . '0';
}

/** Tracking entries (number and carrier only) from the WooCommerce Shipment Tracking items meta, when present. */
function t2x_bridge_tracking( $items ): array {
	$out = array();
	foreach ( is_array( $items ) ? $items : array() as $it ) {
		$num = is_array( $it ) ? trim( (string) ( $it['tracking_number'] ?? '' ) ) : '';
		if ( '' === $num ) {
			continue;
		}
		$carrier = trim( (string) ( $it['custom_tracking_provider'] ?? '' ) );
		$out[]   = array( 'number' => $num, 'carrier' => '' !== $carrier ? $carrier : trim( (string) ( $it['tracking_provider'] ?? '' ) ) );
	}
	return $out;
}

/** The order status answer, fixed keys in T2X_BRIDGE_ORDER_KEYS order: status and dates, never an address, payment or price. */
function t2x_bridge_order_view( array $o ): array {
	$date = static function ( $ts ): ?string {
		return is_int( $ts ) && $ts > 0 ? gmdate( 'Y-m-d\TH:i:s\Z', $ts ) : null;
	};
	return array(
		'order_number'   => (string) ( $o['number'] ?? '' ),
		'status'         => (string) ( $o['status'] ?? '' ),
		'status_label'   => (string) ( $o['status_label'] ?? '' ),
		'date_created'   => $date( $o['created'] ?? null ),
		'date_paid'      => $date( $o['paid'] ?? null ),
		'date_completed' => $date( $o['completed'] ?? null ),
		'tracking'       => t2x_bridge_tracking( $o['tracking'] ?? array() ),
	);
}

/**
 * The claims of a cart confirmation token, or why it is refused (reason for our log only). Token:
 * v1.<base64url(JSON {sid, product_id, qty, price_shown, exp, jti})>.<hex HMAC-SHA256(ENVISION_ASSERTION_SECRET, P)>, the
 * MAC over the ASCII payload P, as the assertion. exp at most 10 minutes ahead; sid must be this session's; the jti is
 * claimed last (single use), so a forged, stale or foreign token never uses up a genuine one.
 *
 * @param callable $claim_jti fn(string $jti): bool, true the first time a jti is seen.
 * @return array{0:string,1:?array} [reason or '', claims or null]
 */
function t2x_bridge_cart_token_check( string $token, string $secret, string $sid, int $now, callable $claim_jti, bool $quote = false, ?array $quote_settings = null ): array {
	if ( ! t2x_bridge_secret_ok( $secret ) ) {
		return array( 'not_configured', null );
	}
	if ( strlen( $token ) > ( $quote ? 8192 : 1024 ) || ! preg_match( $quote ? '/^q1\.([A-Za-z0-9_-]+)\.([a-f0-9]{64})$/D' : '/^v1\.([A-Za-z0-9_-]+)\.([a-f0-9]{64})$/D', $token, $m ) ) {
		return array( 'malformed', null );
	}
	if ( ! hash_equals( hash_hmac( 'sha256', $m[1], $secret ), $m[2] ) ) {
		return array( 'bad_signature', null );
	}
	$json = t2x_bridge_b64url_decode( $m[1] );
	$c    = null === $json ? null : json_decode( $json, true );
	$settings = $quote && is_array($c) ? ($quote_settings ?? $c['settings'] ?? t2x_bridge_negotiation_settings()) : null;
	if ($quote && (!is_array($settings) || !is_numeric($settings['expiry_hours'] ?? null) || $settings['expiry_hours']<=0)) { return array('claims',null); }
	if ( $quote && is_array( $c ) ) { $c['price_shown'] = $c['unit'] ?? null; }
	if ( ! is_array( $c ) || ! is_string( $c['sid'] ?? null ) || ! is_int( $c['product_id'] ?? null ) || $c['product_id'] <= 0
		|| ! is_int( $c['qty'] ?? null ) || $c['qty'] < 1 || $c['qty'] > T2X_BRIDGE_CART_MAX_QTY || ! is_int( $c['exp'] ?? null )
		|| ! ( is_string( $c['price_shown'] ?? null ) || is_int( $c['price_shown'] ?? null ) || is_float( $c['price_shown'] ?? null ) ) || ! is_numeric( $c['price_shown'] )
		|| ! is_string( $c['jti'] ?? null ) || ! preg_match( '/^[A-Za-z0-9_-]{16,64}$/D', $c['jti'] ) ) {
		return array( 'claims', null );
	}
	if ( $quote && ( ! is_string( $c['unit'] ?? null ) || ! preg_match( '/^\d+\.\d{2}$/D', $c['unit'] ) || (float) $c['unit'] <= 0
		|| ! is_string( $c['qid'] ?? null ) || ! preg_match( '/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/D', $c['qid'] ) ) ) { return array( 'claims', null ); }
	if ( $c['exp'] < $now ) {
		return array( 'expired', null );
	}
	if ( $c['exp'] > $now + ( $quote ? (int)($settings['expiry_hours']*3600) : T2X_BRIDGE_CART_TOKEN_MAX ) ) {
		return array( 'exp_too_far', null );
	}
	if ( '' === $sid || ! hash_equals( $sid, $c['sid'] ) ) {
		return array( 'wrong_session', null );
	}
	if ( ! $claim_jti( ( $quote ? 'quote|' : 'cart|' ) . $c['jti'], max(1,$c['exp']-$now+1) ) ) {
		return array( 'replayed', null );
	}
	if ( $quote ) { unset( $c['price_shown'] ); }
	return array( '', $c );
}

/** The service's erasure URL beside its turn URL (".../assistant/turn" -> ".../assistant/forget"); '' when not that shape. */
function t2x_bridge_sibling_url( string $turn_url, string $leaf ): string {
	$p = parse_url( $turn_url );
	if ( ! is_array( $p ) || 'https' !== strtolower( (string) ( $p['scheme'] ?? '' ) ) || empty( $p['host'] ) || ! preg_match( '#^(.*)/turn$#D', (string) ( $p['path'] ?? '' ), $m ) ) {
		return '';
	}
	return 'https://' . $p['host'] . ( isset( $p['port'] ) ? ':' . $p['port'] : '' ) . $m[1] . '/' . $leaf;
}


/** WooCommerce adapter provider: the Envision negotiation profile. */
function t2x_envision_negotiation_profile( string $workspace_id ): array {
    return array('version'=>'provisional-1','payment_allowance_pct'=>3.5,'expiry_hours'=>24,
        'floor_receipt_id'=>null,'band_receipt_id'=>null,'workspace_id'=>$workspace_id,'currency'=>'GBP','vat_regime'=>'inclusive','brand_voice'=>'plain',
        'limits'=>array('approval_lot'=>5000,'counter_ratio'=>0.985,'minimum_ratio'=>0.95,'counter_max'=>3,'probe_window_seconds'=>604800,'probe_max'=>3));
}

/** Neutral accessor: only the platform provider owns commercial defaults. */
function t2x_bridge_negotiation_settings( string $workspace_id = '', array $context = array() ): array {
    $provider=t2x_negotiation_platform_adapter()['negotiation_profile'] ?? null;
    $profile=is_callable($provider) ? $provider($workspace_id) : null;
    if(function_exists('apply_filters')) { $profile=apply_filters('t2x_negotiation_settings',$profile,$workspace_id,$context); }
    $profile=t2x_bridge_validate_negotiation_profile($profile,$workspace_id);
    if($context && function_exists('apply_filters')) {
        $profile['limits']['floor_minor']=apply_filters('t2x_quote_floor_minor',null,$context['product_id'],$context['qty'],$context['upi'] ?? '');
    }
    return $profile;
}

/** Pure validation shared by platform profiles and explicitly injected test profiles. */
function t2x_bridge_validate_negotiation_profile( $profile, string $workspace_id = '' ): array {
    // Invalid settings disable negotiation rather than silently choosing new commercial terms.
    if (!is_array($profile)) { throw new UnexpectedValueException('Invalid negotiation settings'); }
    foreach(array('payment_allowance_pct','expiry_hours') as $key) {
        if(!is_numeric($profile[$key] ?? null) || !is_finite((float)$profile[$key]) || $profile[$key]<0) { throw new UnexpectedValueException('Invalid negotiation settings'); }
    }
    if($profile['expiry_hours']<=0 || !is_array($profile['limits'] ?? null)) { throw new UnexpectedValueException('Invalid negotiation settings'); }
    foreach(array('approval_lot','counter_ratio','minimum_ratio','counter_max','probe_window_seconds','probe_max') as $key) {
        if(!is_numeric($profile['limits'][$key] ?? null) || !is_finite((float)$profile['limits'][$key]) || $profile['limits'][$key]<=0) { throw new UnexpectedValueException('Invalid negotiation limits'); }
    }
    foreach(array('version','workspace_id','currency','vat_regime','brand_voice') as $key) {
        if(!is_string($profile[$key] ?? null)) { throw new UnexpectedValueException('Invalid negotiation profile'); }
    }
    if(!in_array($profile['vat_regime'],array('inclusive','exclusive'),true)) { throw new UnexpectedValueException('Invalid VAT basis'); }
    if($workspace_id!=='' && $profile['workspace_id']!==$workspace_id) { throw new UnexpectedValueException('Wrong negotiation workspace'); }
    if($profile['limits']['minimum_ratio']>1 || $profile['limits']['counter_ratio']>1 || $profile['limits']['minimum_ratio']>$profile['limits']['counter_ratio']) { throw new UnexpectedValueException('Invalid negotiation ratios'); }
    return $profile;
}

/** Temporary WP4 stub: public prices only; an injected profile uses the same strict validation. */
function t2x_bridge_pricing_agent_stub( array $req, ?array $profile = null ): array {
    $settings=$profile === null ? t2x_bridge_negotiation_settings($req['workspace_id'] ?? '') : t2x_bridge_validate_negotiation_profile($profile,$req['workspace_id'] ?? '');
    $limits=$settings['limits'];
    $shown = (float) ($req['shown_price'] ?? 0);
    if ( $shown <= 0 || $shown * ($req['qty'] ?? 0) > $limits['approval_lot'] || ! empty($req['probe_alarm']) ) { return array('decision'=>'needs_approval'); }
    $offer = $req['offered_price'] ?? null;
    if ($offer === null) { return array('decision'=>'needs_approval'); }
    $accepted = is_numeric($offer) && (float)$offer >= $shown * $limits['counter_ratio'] && (float)$offer <= $shown;
    $out = array('decision'=>$accepted ? 'accepted' : 'counter', 'amount'=>number_format($accepted ? (float)$offer : min($shown, max($shown*$limits['minimum_ratio'], round($shown*$limits['counter_ratio'],2))),2,'.',''));
    return $out;
}

/** Invalid or private agent output is never forwarded. */
function t2x_bridge_pricing_agent( array $req ): array {
    $settings=t2x_bridge_negotiation_settings($req['workspace_id'] ?? '');
    $no = array('decision'=>'needs_approval');
    $out = apply_filters('t2x_pricing_agent', t2x_bridge_pricing_agent_stub($req), $req);
    if ( ! is_array($out) || ! in_array($out['decision'] ?? '', array('accepted','counter'),true) ) { return $no; }
    if ( ! is_string($out['amount'] ?? null) || ! preg_match('/^\d+\.\d{2}$/D',$out['amount']) || (float)$out['amount'] <= 0 || (float)$out['amount'] > (float)$req['shown_price'] ) { return $no; }
    $clean = array('decision'=>$out['decision'],'amount'=>$out['amount']);
    foreach(array('floor_receipt_id','band_receipt_id') as $key) { $clean[$key]=$out[$key] ?? null; }
    return $clean;
}

/** A seven day sliding window; only strict decreases count. */
function t2x_bridge_probe_assess( array $history, ?string $offer, int $now, ?array $profile = null ): array {
    $settings=$profile === null ? t2x_bridge_negotiation_settings() : t2x_bridge_validate_negotiation_profile($profile);
    $window=(int)$settings['limits']['probe_window_seconds'];
    $rows = array_values(array_filter($history, static function($r) use($now,$window) { return is_array($r) && is_int($r['t'] ?? null) && $r['t'] >= $now-$window && $r['t'] <= $now && is_numeric($r['offer'] ?? null); }));
    usort($rows, static function($a,$b) { return $a['t'] <=> $b['t']; });
    if($offer!==null) { $rows[] = array('t'=>$now,'offer'=>$offer); }
    $count = 0; $prev = null;
    foreach($rows as $r) { if($prev !== null && (float)$r['offer'] < $prev) { $count++; } $prev=(float)$r['offer']; }
    return array('alarm'=>$count>=$settings['limits']['probe_max'],'count'=>$count,'history'=>$rows);
}

function t2x_bridge_quote_token_make( string $secret, array $claims ): string {
    $p = t2x_bridge_b64url((string)json_encode($claims,JSON_UNESCAPED_SLASHES | JSON_PRESERVE_ZERO_FRACTION));
    return 'q1.'.$p.'.'.hash_hmac('sha256',$p,$secret);
}
function t2x_bridge_quote_token_check( string $token, string $secret, string $sid, int $now, callable $claim, ?array $settings = null ): array {
    return t2x_bridge_cart_token_check($token,$secret,$sid,$now,$claim,true,$settings);
}

/** Floor comparisons use profile.vat_regime: inclusive=gross, exclusive=net, matching
 * negotiateQuotes.ts. Woo line_subtotal and taxable fees are net. Never round a
 * negotiated reduction up past the agreed unit; reject an already cheaper line.
 */
function t2x_bridge_quote_line_adjustment(float $subtotal, int $qty, float $unit_net, $floor, float $basis): ?array {
    if($qty<=0 || !is_finite($subtotal) || !is_finite($unit_net) || $unit_net<=0 || $basis<1 || !is_finite($basis) || $subtotal<$unit_net*$qty-0.0000001) { return null; }
    $discount=floor(max(0,$subtotal-$unit_net*$qty)*100+0.0000001)/100;
    // Compare the payable LINE using fixed-point integers, never subtotal/qty.
    // Truncate fractional gross pennies; they cannot satisfy a higher floor.
    // Woo keeps unrounded net subtotals when rounding tax at subtotal.
    // Truncate beyond micro-units so precision can never lift a floor.
    $subtotal_decimal=number_format($subtotal,17,'.','');
    $subtotal_micro=t2x_bridge_quote_micro(substr($subtotal_decimal,0,-11));
    $basis_micro=t2x_bridge_quote_micro($basis);
    $line_micro=$subtotal_micro===null ? null : $subtotal_micro-(int)round($discount*100)*10000;
    if(!t2x_bridge_quote_line_floor_ok($line_micro,$basis_micro,$floor,$qty)) { return null; }
    return array($discount);
}
/** Shared integer line comparison for issuance and the payable cart. */
function t2x_bridge_quote_line_floor_ok($line_micro,$basis_micro,$floor,$qty): bool {
    return is_int($qty) && $qty>0 && is_int($floor) && $floor>=0
        && $floor<=intdiv(PHP_INT_MAX,$qty) && is_int($line_micro) && $line_micro>=0
        && is_int($basis_micro) && $basis_micro>=1000000
        && $line_micro<=intdiv(PHP_INT_MAX,$basis_micro)
        && intdiv($line_micro*$basis_micro,10000000000)>=$floor*$qty;
}
/** Fixed-point inputs have at most six decimal places. Reject excess
 * precision rather than rounding a sub-floor amount in the customer's favour. */
function t2x_bridge_quote_micro($value): ?int {
    if(!preg_match('/^([0-9]{1,9})(?:\.([0-9]{1,6}))?$/D',(string)$value,$m)) { return null; }
    return (int)$m[1]*1000000+(int)str_pad($m[2] ?? '',6,'0');
}
function t2x_bridge_quote_public_claims(array $claims): array {
    return array_intersect_key($claims,array_flip(array('sid','qid','product_id','qty','unit','exp','jti')));
}

/* ------------------------------------------------------------------------------------------------------------------
 * Runtime (WordPress)
 * ------------------------------------------------------------------------------------------------------------------ */

if ( defined( 'T2X_BRIDGE_TEST' ) ) {
	return;   // unit tests load the pure functions only
}

function t2x_bridge_config( string $constant, string $option ): string {
	return defined( $constant ) ? (string) constant( $constant ) : (string) get_option( $option, '' );
}

function t2x_bridge_catalogue_secret(): string {
	return t2x_bridge_config( 'T2X_CATALOGUE_SECRET', 't2x_catalogue_secret' );
}

function t2x_bridge_assertion_secret(): string {
	return t2x_bridge_config( 'ENVISION_ASSERTION_SECRET', 'envision_assertion_secret' );
}

function t2x_bridge_assistant_url(): string {
	return t2x_bridge_config( 'T2X_ASSISTANT_URL', 't2x_assistant_url' );
}

function t2x_bridge_salt(): string {
	return wp_salt( 'secure_auth' ) . '|t2x-assistant-bridge';
}

/** scheme://host[:port] of the site (the index stores site-relative URLs). */
function t2x_bridge_origin(): string {
	$home = wp_parse_url( home_url() );
	if ( ! is_array( $home ) || empty( $home['host'] ) ) {
		return '';
	}
	return ( $home['scheme'] ?? 'https' ) . '://' . $home['host'] . ( isset( $home['port'] ) ? ':' . $home['port'] : '' );
}

/** Never cached: by the browser, a proxy, or LiteSpeed (its own action, as envision-vat-invoice.php uses it). */
function t2x_bridge_nocache(): void {
	nocache_headers();
	do_action( 'litespeed_control_set_nocache', 'envision assistant bridge: signed or per-session response' );   // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed's own hook.
}

function t2x_bridge_response( $body, int $status = 200 ): WP_REST_Response {
	$r = new WP_REST_Response( $body, $status );
	$r->header( 'Cache-Control', 'no-store, private' );
	return $r;
}

function t2x_bridge_error( string $code, string $message, int $status ): WP_Error {
	return new WP_Error( $code, $message, array( 'status' => $status ) );
}

/** Refusals go to the Shield log when Shield is loaded (one JSON line, no request content). */
function t2x_bridge_log( string $why ): void {
	if ( function_exists( 'exsel_shield_log' ) ) {
		exsel_shield_log( 'block', array( 'why' => 't2x:' . $why ) );
	}
}

/**
 * null when the request may go on, else the refusal: 429 over the limit in its window (Shield's exsel_shield_bump(), the
 * store's counter), 503 when Shield is not loaded. The bridge keeps no counter of its own (Codex PR 294 R1 finding 7).
 */
function t2x_bridge_rate_refusal( string $bucket, int $window, int $limit, string $subject, string $message ): ?WP_Error {
	$count  = function_exists( 'exsel_shield_bump' ) ? (int) exsel_shield_bump( $bucket, $window, $subject ) : null;
	$status = t2x_bridge_rate_status( $count, $limit );
	if ( 503 === $status ) {
		return t2x_bridge_error( 't2x_rate_unavailable', 'The rate limiter is not available.', 503 );
	}
	if ( 429 === $status ) {
		t2x_bridge_log( $bucket );
		return t2x_bridge_error( 't2x_rate', $message, 429 );
	}
	return null;
}

/**
 * True for exactly one caller of a nonce while its claim lives (T2X_BRIDGE_NONCE_TTL); false for a replay and for any
 * storage failure (fail closed). With a persistent object cache, wp_cache_add() (an atomic add). Otherwise one
 * INSERT IGNORE on wp_options' unique option_name, decided by its affected-row count as envision_dhl_cli_budget_ok()
 * decides its cap: 1 = this request inserted the claim, 0 = a claim exists, false = the database failed. add_option()
 * is not used: its INSERT ... ON DUPLICATE KEY UPDATE reports success to the second of two racing requests too.
 */
function t2x_bridge_claim_nonce( string $nonce, ?int $now = null, int $ttl = T2X_BRIDGE_NONCE_TTL ): bool {
	$now = $now ?? time();
	$key = t2x_bridge_nonce_key( $nonce );
	if ( wp_using_ext_object_cache() && strpos($nonce,'order|quote|')!==0 ) {
		return true === wp_cache_add( $key, $now + $ttl, 't2x_bridge', $ttl );
	}
	global $wpdb;
	$won = $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", $key, sprintf( '%010d', $now + $ttl ) ) );
	if ( 1 !== $won ) {
		return false;
	}
	if ( 1 === random_int( 1, T2X_BRIDGE_NONCE_GC_ODDS ) ) {
		t2x_bridge_nonce_gc( $now );
	}
	return true;
}

/** Delete expired claims, at most T2X_BRIDGE_NONCE_GC_BATCH rows (cheap and bounded, like envision_dhl_cli_budget_ok's clean-up). */
function t2x_bridge_nonce_gc( int $now ): void {
	global $wpdb;
	$wpdb->query( $wpdb->prepare(
		"DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND option_value < %s LIMIT %d",
		$wpdb->esc_like( T2X_BRIDGE_NONCE_PREFIX ) . '%',
		sprintf( '%010d', $now ),
		T2X_BRIDGE_NONCE_GC_BATCH
	) );
}

/** A catalogue request carries a body (raw, JSON or form): refused, since only the query string is signed. */
function t2x_bridge_has_body( $request ): bool {
	return '' !== (string) $request->get_body() || array() !== (array) $request->get_json_params() || array() !== (array) $request->get_body_params();
}

/* ---- 1. Catalogue (signed, read-only) ---- */

/**
 * The catalogue routes' permission_callback, run once per request. After a successful dispatch WordPress core calls
 * every permission_callback of the matched route again to build the Allow header (rest_send_allow_header() on
 * rest_post_dispatch). The check below claims the signature's nonce and bumps the rate counter, so that second run
 * logged a false "replay" for every genuine call and counted each call twice against the limit. The first answer
 * is kept for the same request object; a real replay is a new HTTP request, hence a new object, and is still refused.
 */
function t2x_bridge_catalogue_permission( $request ) {
	static $answers = null;
	if ( null === $answers ) {
		$answers = new WeakMap();
	}
	if ( ! is_object( $request ) ) {
		return t2x_bridge_catalogue_check( $request );
	}
	if ( ! isset( $answers[ $request ] ) ) {
		$answers[ $request ] = array( t2x_bridge_catalogue_check( $request ) );
	}
	return $answers[ $request ][0];
}

/** The signed-catalogue check itself (rate limit, no body, signature, nonce). Call it through the function above. */
function t2x_bridge_catalogue_check( $request ) {
	t2x_bridge_nocache();
	$rate = t2x_bridge_rate_refusal( 't2xc1m', MINUTE_IN_SECONDS, T2X_BRIDGE_CATALOGUE_1M, '', 'Too many requests.' );
	if ( null !== $rate ) {
		return $rate;
	}
	// WordPress gives JSON and body parameters precedence over the query string, and only the query string is signed:
	// a body is refused before the signature check, so it can neither change a signed request nor use up its nonce.
	if ( t2x_bridge_has_body( $request ) ) {
		t2x_bridge_log( 'catalogue_body' );
		return t2x_bridge_error( 't2x_body', 'Catalogue requests take signed query parameters only.', 400 );
	}
	$why = t2x_bridge_signature_problem(
		(string) $request->get_header( 'x-t2x-signature' ),
		t2x_bridge_catalogue_secret(),
		(string) $request->get_method(),
		(string) ( $_SERVER['REQUEST_URI'] ?? '' ),   // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- compared byte for byte, never output.
		time(),
		't2x_bridge_claim_nonce'
	);
	if ( '' !== $why ) {
		t2x_bridge_log( 'catalogue_' . $why );
		return t2x_bridge_error( 't2x_unauthorized', 'Unauthorized.', 401 );   // one answer for every failure (ff-amz-verify)
	}
	return true;
}

/** The theme's index as id => doc, read once per request. */
function t2x_bridge_index(): ?array {
	static $ix = false;
	if ( false === $ix ) {
		$ix   = null;
		$file = function_exists( 'theme2exsel_search_dir' ) ? theme2exsel_search_dir() . 'index.json' : '';
		if ( '' !== $file && is_readable( $file ) ) {
			$ix = t2x_bridge_index_map( json_decode( (string) file_get_contents( $file ), true ) );   // phpcs:ignore WordPress.WP.AlternativeFunctions
		}
	}
	return $ix;
}

/** Load the meta of a page of search hits in one query (as storelink's export reads meta in bulk). */
function t2x_bridge_prime( array $ids ): void {
	if ( $ids ) {
		update_meta_cache( 'post', $ids );
	}
}

/**
 * Warm everything an export page reads, in a fixed number of queries whatever the page size (Codex PR 294 R1 finding 6),
 * with WordPress's own batch loaders: the product posts with their term relationships and meta (_prime_post_caches,
 * update_object_term_cache and update_meta_cache each skip what is already cached), every product category once per
 * request (category paths walk the parents), then the page's featured and gallery attachments with their meta.
 */
function t2x_bridge_prime_page( array $ids ): void {
	if ( ! $ids ) {
		return;
	}
	_prime_post_caches( $ids, true, true );
	update_object_term_cache( $ids, 'product' );
	update_meta_cache( 'post', $ids );
	static $cats = false;
	if ( ! $cats ) {
		$cats = true;
		get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => false ) );
	}
	$aids = array();
	foreach ( $ids as $id ) {
		$aids[] = (int) get_post_meta( $id, '_thumbnail_id', true );
		foreach ( explode( ',', (string) get_post_meta( $id, '_product_image_gallery', true ) ) as $g ) {
			$aids[] = (int) $g;
		}
	}
	$aids = array_values( array_unique( array_filter( $aids ) ) );
	if ( $aids ) {
		_prime_post_caches( $aids, false, true );
	}
}

/** Identity fields the index does not carry separately. */
function t2x_bridge_identity_meta( int $id ): array {
	return array(
		'upi'    => (string) get_post_meta( $id, '_exsel_upi', true ),
		'sku'    => (string) get_post_meta( $id, '_sku', true ),
		'gtin14' => (string) get_post_meta( $id, 'envision_gtin14', true ),
		'guid'   => (string) get_post_meta( $id, '_global_unique_id', true ),
		'mpn'    => (string) get_post_meta( $id, 'ff_mpn', true ),
	);
}

/** Root-to-leaf category path of the product's first category (the leaf the index builder uses), theme labels. */
function t2x_bridge_category_path( int $id ): array {
	$tids = wc_get_product_term_ids( $id, 'product_cat' );
	if ( ! $tids ) {
		return array();
	}
	$leaf  = (int) $tids[0];
	$chain = array_reverse( array_merge( array( $leaf ), array_map( 'intval', get_ancestors( $leaf, 'product_cat', 'taxonomy' ) ) ) );
	$out   = array();
	foreach ( $chain as $c ) {
		$t = get_term( $c, 'product_cat' );
		if ( ! $t || is_wp_error( $t ) ) {
			continue;
		}
		$label = function_exists( 'theme2exsel_term_label' ) ? theme2exsel_term_label( $t ) : html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' );
		if ( '' !== $label ) {
			$out[] = array( 'id' => $c, 'name' => $label );
		}
	}
	return $out;
}

/** The fields the index lacks, read from the live product through the theme's own display helpers. */
function t2x_bridge_live_fields( $p ): array {
	$id      = (int) $p->get_id();
	$img_ids = function_exists( 'theme2exsel_pdp_images' )
		? array_column( theme2exsel_pdp_images( $p ), 'id' )
		: array_merge( array( $p->get_image_id() ), $p->get_gallery_image_ids() );
	$images  = array();
	foreach ( array_unique( array_filter( array_map( 'intval', $img_ids ) ) ) as $aid ) {
		$url = wp_get_attachment_image_url( $aid, 'full' );
		if ( $url ) {
			$images[] = $url;
		}
	}
	$bullets = function_exists( 'theme2exsel_pdp_bullets' )
		? theme2exsel_pdp_bullets( $p )
		: array( trim( wp_strip_all_tags( (string) $p->get_short_description() ) ) );
	$mod     = $p->get_date_modified();
	return t2x_bridge_identity_meta( $id ) + array(
		'category_path'     => t2x_bridge_category_path( $id ),
		'short_description' => implode( "\n", array_filter( array_map( 'strval', (array) $bullets ), 'strlen' ) ),
		'specs'             => function_exists( 'theme2exsel_pdp_spec_groups' ) ? theme2exsel_pdp_spec_groups( $p ) : array(),
		'images'            => $images,
		'updated_at'        => $mod ? gmdate( 'Y-m-d\TH:i:s\Z', $mod->getTimestamp() ) : '',
		'price'             => $p->get_price(),
		'currency'          => function_exists( 'get_woocommerce_currency' ) ? get_woocommerce_currency() : '',
		'in_stock'          => (bool) $p->is_in_stock(),   // live, not the index's daily copy: stock moves hourly
		'origin'            => t2x_bridge_origin(),
	);
}

function t2x_bridge_search( $request ) {
	$qp    = (array) $request->get_query_params();   // the signed query string only, never JSON or body parameters
	$q     = trim( t2x_bridge_qparam( $qp, 'q' ) );
	$cat   = max( 0, (int) t2x_bridge_qparam( $qp, 'cat' ) );
	$limit = (int) t2x_bridge_qparam( $qp, 'limit' );
	$limit = $limit > 0 ? min( 100, $limit ) : 20;
	if ( '' === $q || strlen( $q ) > 200 ) {
		return t2x_bridge_error( 't2x_bad_query', 'q is required (1-200 characters).', 400 );
	}
	$res = function_exists( 'theme2exsel_search_run' ) ? theme2exsel_search_run( $q, $cat, $limit ) : null;
	$ix  = t2x_bridge_index();
	if ( ! is_array( $res ) || null === $ix ) {
		return t2x_bridge_error( 't2x_index_unavailable', 'The search index is not available.', 503 );
	}
	$ids = array_values( array_map( 'intval', (array) ( $res['ids'] ?? array() ) ) );
	t2x_bridge_prime( $ids );
	$origin = t2x_bridge_origin();
	$items  = array();
	foreach ( $ids as $i => $id ) {
		$items[] = t2x_bridge_search_item( $ix['docs'][ $id ] ?? array( 'id' => $id ), t2x_bridge_identity_meta( $id ), $i + 1, $origin );
	}
	return t2x_bridge_response( array(
		'query'       => $q,
		'cat'         => $cat,
		'corrected'   => (bool) ( $res['corrected'] ?? false ),
		'terms'       => array_values( (array) ( $res['terms'] ?? array() ) ),
		'ids'         => $ids,
		'items'       => $items,
		'index_built' => $ix['built'],
	) );
}

function t2x_bridge_export( $request ) {
	$ix = t2x_bridge_index();
	if ( null === $ix ) {
		return t2x_bridge_error( 't2x_index_unavailable', 'The search index is not available.', 503 );
	}
	$qp    = (array) $request->get_query_params();   // the signed query string only
	$per   = (int) t2x_bridge_qparam( $qp, 'per_page' );
	$per   = $per > 0 ? min( 200, $per ) : 100;
	$page  = max( 1, (int) t2x_bridge_qparam( $qp, 'page' ) );
	$docs  = array_values( $ix['docs'] );
	$slice = array_slice( $docs, ( $page - 1 ) * $per, $per );
	t2x_bridge_prime_page( array_map( static function ( $d ) {
		return (int) $d['id'];
	}, $slice ) );
	$items   = array();
	$skipped = 0;
	foreach ( $slice as $d ) {
		$p = wc_get_product( (int) $d['id'] );
		if ( ! $p || 'publish' !== $p->get_status() ) {
			$skipped++;   // unpublished since the index was built
			continue;
		}
		$items[] = t2x_bridge_export_doc( $d, t2x_bridge_live_fields( $p ) );
	}
	return t2x_bridge_response( array(
		'page'        => $page,
		'per_page'    => $per,
		'total'       => count( $docs ),
		'pages'       => (int) ceil( count( $docs ) / $per ),
		'skipped'     => $skipped,
		'index_built' => $ix['built'],
		'items'       => $items,
	) );
}

/* ---- 2. Visitor session and the signed assertion ---- */

function t2x_bridge_cookie_path(): string {
	return (string) wp_parse_url( rest_url( 't2x-assistant/v1/' ), PHP_URL_PATH );
}

if ( ! function_exists( 't2x_bridge_set_cookie' ) ) {
	/** Sends the session cookie (guarded like ff-amz-verify.php's definitions, so the offline runtime test can observe it). */
	function t2x_bridge_set_cookie( string $raw, array $options ): void {
		if ( ! headers_sent() ) {
			setcookie( T2X_BRIDGE_COOKIE, $raw, $options );
		}
	}
}

function t2x_bridge_consent(): string {
	return t2x_bridge_consent_label( function_exists( 'exsel_consent_allows' ) && exsel_consent_allows( 'functional' ) );
}

function t2x_bridge_browser_checks( $request, string $bucket, int $window, int $limit ) {
	t2x_bridge_nocache();
	if ( ! t2x_bridge_origin_ok( (string) $request->get_header( 'origin' ), home_url() ) ) {
		t2x_bridge_log( 'origin' );
		return t2x_bridge_error( 't2x_origin', 'Forbidden.', 403 );
	}
	$rate = t2x_bridge_rate_refusal( $bucket, $window, $limit, '', 'Too many requests. Please wait a moment.' );
	return null !== $rate ? $rate : true;
}

/**
 * Issue a session, or rotate the current one: new id and CSRF token, while the 24-hour limit still counts from the first
 * and the hourly turn allowance stays with the rate-limit id the rotation carries over (Codex PR 294 R1 finding 3).
 */
function t2x_bridge_session( $request ) {
	$ok = t2x_bridge_browser_checks( $request, 't2xs10m', 10 * MINUTE_IN_SECONDS, T2X_BRIDGE_SESSION_10M );
	if ( true !== $ok ) {
		return $ok;
	}
	$now     = time();
	$salt    = t2x_bridge_salt();
	$created = $now;
	$rl      = bin2hex( random_bytes( 16 ) );
	$old     = (string) ( $_COOKIE[ T2X_BRIDGE_COOKIE ] ?? '' );   // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- format-checked below.
	if ( t2x_bridge_session_id_ok( $old ) ) {
		$old_skey = t2x_bridge_session_key( $old, $salt );
		$rec      = get_transient( 't2x_as_' . $old_skey );
		if ( '' === t2x_bridge_session_problem( $rec, $now ) ) {
			$created = (int) $rec['created'];
			$rl      = t2x_bridge_rl_subject( $rec, $old_skey );
		}
		delete_transient( 't2x_as_' . $old_skey );
	}
	$raw = bin2hex( random_bytes( 32 ) );
	$rec = array(
		'created' => $created,
		'last'    => $now,
		'csrf'    => bin2hex( random_bytes( 32 ) ),
		'uid'     => (int) get_current_user_id(),
		'consent' => t2x_bridge_consent(),
		'rl'      => $rl,
	);
	set_transient( 't2x_as_' . t2x_bridge_session_key( $raw, $salt ), $rec, T2X_BRIDGE_SESSION_IDLE );
	$expires = $created + T2X_BRIDGE_SESSION_MAX;
	t2x_bridge_set_cookie( $raw, t2x_bridge_cookie_options( $expires, t2x_bridge_cookie_path() ) );
	return t2x_bridge_response( array(
		'csrf'         => $rec['csrf'],
		'idle_seconds' => T2X_BRIDGE_SESSION_IDLE,
		'expires_at'   => gmdate( 'Y-m-d\TH:i:s\Z', $expires ),
		'consent'      => $rec['consent'],
		'trade'        => t2x_bridge_trade_id( $rec['uid'] ) > 0,
	) );
}

/**
 * The live session of a browser call, after the origin and per-IP checks: the cookie names a live session, the CSRF
 * header matches it and neither sign-in nor consent has changed since it was issued. Returns the session (raw id, storage
 * key, record, user, consent, now, salt) or the refusal. Shared by /turn and the P2 tool routes.
 */
function t2x_bridge_session_gate( $request, string $bucket, int $limit ) {
	$ok = t2x_bridge_browser_checks( $request, $bucket, MINUTE_IN_SECONDS, $limit );
	if ( true !== $ok ) {
		return $ok;
	}
	$now  = time();
	$salt = t2x_bridge_salt();
	$raw  = (string) ( $_COOKIE[ T2X_BRIDGE_COOKIE ] ?? '' );   // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- format-checked below.
	if ( ! t2x_bridge_session_id_ok( $raw ) ) {
		return t2x_bridge_error( 't2x_session', 'No assistant session. Start a new one.', 401 );
	}
	$skey = t2x_bridge_session_key( $raw, $salt );
	$rec  = get_transient( 't2x_as_' . $skey );
	if ( '' !== t2x_bridge_session_problem( $rec, $now ) ) {
		delete_transient( 't2x_as_' . $skey );
		return t2x_bridge_error( 't2x_session', 'The assistant session has ended. Start a new one.', 401 );
	}
	if ( ! hash_equals( (string) $rec['csrf'], (string) $request->get_header( 'x-t2x-csrf' ) ) ) {
		t2x_bridge_log( 'csrf' );
		return t2x_bridge_error( 't2x_csrf', 'Forbidden.', 403 );
	}
	$uid     = (int) get_current_user_id();
	$consent = t2x_bridge_consent();
	if ( t2x_bridge_needs_rotation( $rec, $uid, $consent ) ) {
		return t2x_bridge_error( 't2x_session_rotate', 'Sign-in or cookie choice changed. Start a new session.', 409 );
	}
	return array( 'raw' => $raw, 'skey' => $skey, 'rec' => $rec, 'uid' => $uid, 'consent' => $consent, 'now' => $now, 'salt' => $salt );
}

/** Restart the session's idle clock. */
function t2x_bridge_touch( array $s ): void {
	$rec         = $s['rec'];
	$rec['last'] = $s['now'];
	set_transient( 't2x_as_' . $s['skey'], $rec, T2X_BRIDGE_SESSION_IDLE );
}

/**
 * POST a JSON body to the assistant service with a fresh signed assertion for this session. [status, decoded body], or
 * the 502 refusal (unreachable, a redirect, a 5xx or a body that is not JSON; no upstream detail is passed on). The
 * assertion's trade_customer_id is t2x_bridge_trade_id(): null for guests and for staff accounts.
 */
function t2x_bridge_forward( string $url, string $body, array $s ) {
	$trade     = t2x_bridge_trade_id( $s['uid'] );
	$assertion = t2x_bridge_assertion( t2x_bridge_assertion_secret(), t2x_bridge_public_sid( $s['raw'], $s['salt'] ), $s['consent'], $trade > 0 ? $trade : null, $s['now'], bin2hex( random_bytes( 16 ) ) );
	$resp      = wp_remote_post( $url, array(
		'timeout'     => T2X_BRIDGE_UPSTREAM_SECS,
		'redirection' => 0,
		'headers'     => array( 'Content-Type' => 'application/json', 'Accept' => 'application/json', 'X-T2X-Assertion' => $assertion ),
		'body'        => $body,
	) );
	if ( is_wp_error( $resp ) ) {
		t2x_bridge_log( 'upstream_unreachable' );
		return t2x_bridge_error( 't2x_upstream', 'The assistant is not available just now.', 502 );
	}
	$code = (int) wp_remote_retrieve_response_code( $resp );
	$data = json_decode( (string) wp_remote_retrieve_body( $resp ), true );
	if ( ! is_array( $data ) || $code < 200 || $code >= 500 || ( $code >= 300 && $code < 400 ) ) {
		t2x_bridge_log( 'upstream_' . $code );
		return t2x_bridge_error( 't2x_upstream', 'The assistant is not available just now.', 502 );
	}
	return array( $code, $data );
}

/**
 * Check the session and CSRF token, then forward the turn to the assistant with a signed assertion. The service's answer,
 * its ui_actions and session_reset fields included, is returned exactly as decoded (nothing is dropped or rewritten).
 */
function t2x_bridge_turn( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xt1m', T2X_BRIDGE_TURN_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$rate = t2x_bridge_rate_refusal( 't2xt1h', HOUR_IN_SECONDS, T2X_BRIDGE_TURN_SESSION_1H, t2x_bridge_rl_subject( $s['rec'], $s['skey'] ), 'Too many requests in this session. Please wait a while.' );
	if ( null !== $rate ) {
		return $rate;
	}
	$body = (string) $request->get_body();
	$bad  = t2x_bridge_turn_body_problem( $body );
	if ( '' !== $bad ) {
		return t2x_bridge_error( 't2x_body_' . $bad, 'The request must be a JSON object of at most 64 KB.', 'too_large' === $bad ? 413 : 400 );
	}
	t2x_bridge_touch( $s );
	$out = t2x_bridge_forward( t2x_bridge_assistant_url(), $body, $s );
	return is_array( $out ) ? t2x_bridge_response( $out[1], $out[0] ) : $out;
}

/* ---- 3. P2 tools (card C2) ---- */

/** The JSON object a tool route was sent (size-capped like a turn), or the 400/413 refusal. */
function t2x_bridge_tool_body( $request ) {
	$body = (string) $request->get_body();
	$bad  = t2x_bridge_turn_body_problem( $body );
	if ( '' !== $bad ) {
		return t2x_bridge_error( 't2x_body_' . $bad, 'The request must be a JSON object of at most 64 KB.', 'too_large' === $bad ? 413 : 400 );
	}
	return (array) json_decode( $body, true );
}

/**
 * The one trade-eligibility rule for the assistant (assertion trade_customer_id, /live trade view, cart confirmation):
 * the store's own rule, which is "a signed-in customer account". envision-pricing-bridge.php:108-131 gates the Store API
 * basket on is_user_logged_in() and envision_trade_purchasable() makes products purchasable for any signed-in user;
 * no approval meta, B2B role or approval plugin exists (searched mu-plugins, theme and the live wp-content snapshot for
 * b2b / trade_approved / wholesale / customer_type / add_role / set_role / approval). Staff accounts (edit_posts or
 * manage_woocommerce) are excluded here. The plain user id stays separate (session record, order-owner access).
 * Returns the user id when eligible, else 0.
 */
function t2x_bridge_trade_id( int $uid ): int {
	if ( $uid <= 0 || ! get_userdata( $uid ) || user_can( $uid, 'edit_posts' ) || user_can( $uid, 'manage_woocommerce' ) ) {
		return 0;
	}
	return $uid;
}

/**
 * Run $fn as the trade customer $uid sees the store, then restore the caller: the WordPress user (prices, purchasability)
 * and WooCommerce's customer (country, hence destination, VAT presentation and tax), as a product page request of that
 * customer would have them. Ineligible ids (t2x_bridge_trade_id) get the guest view. Reads only.
 */
function t2x_bridge_as_customer( int $uid, callable $fn ) {
	$trade = t2x_bridge_trade_id( $uid );
	if ( 0 === $trade ) {
		return $fn( false );
	}
	$prev     = (int) get_current_user_id();
	$wc       = function_exists( 'WC' ) ? WC() : null;
	$prev_cus = $wc ? $wc->customer : null;
	wp_set_current_user( $trade );
	try {
		if ( $wc && class_exists( 'WC_Customer' ) ) {
			$wc->customer = new WC_Customer( $trade );   // the customer's saved billing/shipping country, not the request's
		}
		return $fn( true );
	} finally {
		if ( $wc ) {
			$wc->customer = $prev_cus;
		}
		wp_set_current_user( $prev );
	}
}

/** The store's minimum order for a product: envision-checkout-guards.php's rule (ff_moq vs Min/Max Quantities), else ff_moq. */
function t2x_bridge_moq( int $id ): int {
	return function_exists( 'envision_guard_minimum_order' ) ? (int) envision_guard_minimum_order( $id ) : absint( get_post_meta( $id, 'ff_moq', true ) );
}

/**
 * The live facts of one product exactly as the product page shows them to the current viewer: the theme's uniform price
 * helper (theme2exsel_product_has_price / theme2exsel_price_view / its buy-box line), WooCommerce's purchasable rule
 * (envision-pricing-bridge.php: trade login), its stock status and the store's minimum order. Without the theme's price
 * helpers the price is "on enquiry" (cannot confirm), never a raw WooCommerce figure.
 */
function t2x_bridge_live_facts( $p, int $now ): array {
	$has   = function_exists( 'theme2exsel_product_has_price' ) && function_exists( 'theme2exsel_price_view' ) && theme2exsel_product_has_price( $p, 'buybox' );
	$view  = $has ? theme2exsel_price_view( $p, 'buybox' ) : null;
	$label = $has && function_exists( 'theme2exsel_price_view_html' ) ? html_entity_decode( wp_strip_all_tags( theme2exsel_price_view_html( $view, 'buybox' ) ), ENT_QUOTES, 'UTF-8' ) : '';
	return t2x_bridge_live_record( array(
		'id'            => (int) $p->get_id(),
		'purchasable'   => (bool) $p->is_purchasable(),
		'view'          => $view,
		'has_price'     => $has,
		'label'         => $label,
		'stock_status'  => (string) $p->get_stock_status(),
		'in_stock'      => (bool) $p->is_in_stock(),
		'manages_stock' => (bool) $p->managing_stock(),
		'qty'           => $p->managing_stock() ? $p->get_stock_quantity() : null,
		'moq'           => t2x_bridge_moq( (int) $p->get_id() ),
	), $now );
}

/** A published product that is not password-protected (the post's own post_password, as post_password_required() reads it), or null. */
function t2x_bridge_public_product( int $id ) {
	$p    = $id > 0 ? wc_get_product( $id ) : false;
	$post = $p ? get_post( $id ) : null;
	return $p && $post && 'publish' === $p->get_status() && '' === (string) $post->post_password ? $p : null;
}

/**
 * GET /t2x-catalogue/v1/live?ids=1,2,3[&trade_customer_id=N] (signed like /search). trade_customer_id is the id the
 * service received in this visitor's assertion; with it the facts are the ones that customer's product page shows,
 * without it a guest's. Unknown or unpublished ids are listed in "missing".
 */
function t2x_bridge_live( $request ) {
	$qp  = (array) $request->get_query_params();   // the signed query string only
	$ids = t2x_bridge_live_ids( t2x_bridge_qparam( $qp, 'ids' ) );
	if ( null === $ids ) {
		return t2x_bridge_error( 't2x_bad_ids', 'ids is required: 1-20 product ids, comma separated.', 400 );
	}
	$uid = (int) t2x_bridge_qparam( $qp, 'trade_customer_id' );
	$now = time();
	t2x_bridge_prime_page( $ids );
	return t2x_bridge_as_customer( $uid, static function ( bool $trade ) use ( $ids, $now ) {
		$items   = array();
		$missing = array();
		foreach ( $ids as $id ) {
			$p = t2x_bridge_public_product( $id );
			if ( null === $p ) {
				$missing[] = $id;
				continue;
			}
			$items[] = t2x_bridge_live_facts( $p, $now );
		}
		return t2x_bridge_response( array( 'viewer' => $trade ? 'trade' : 'guest', 'checked_at' => gmdate( 'Y-m-d\TH:i:s\Z', $now ), 'items' => $items, 'missing' => $missing ) );
	} );
}

/** Per-order rate subject and code storage key: salted, so neither reveals the order number. */
function t2x_bridge_order_subject( string $number, string $salt ): string {
	return substr( hash_hmac( 'sha256', 'order|' . $number, $salt ), 0, 32 );
}

function t2x_bridge_order_key( string $number, string $rl, string $salt ): string {
	return substr( hash_hmac( 'sha256', 'ocode|' . $number . '|' . $rl, $salt ), 0, 40 );
}

/** A real order (not a refund, draft or trashed order) with this number, or null. */
function t2x_bridge_find_order( string $number ) {
	$o = '' !== $number ? wc_get_order( (int) $number ) : false;
	if ( ! $o || ! is_a( $o, 'WC_Order' ) || 'shop_order' !== $o->get_type() || (string) $o->get_order_number() !== $number ) {
		return null;
	}
	return in_array( $o->get_status(), array( 'checkout-draft', 'trash' ), true ) ? null : $o;
}

/**
 * [the order or null, the billing email to compare]. A blank order is hydrated on every path (found or not), so a missing
 * order does the same work as an existing one before the email comparison.
 */
function t2x_bridge_load_order( string $number ): array {
	$order = t2x_bridge_find_order( $number );
	$blank = class_exists( 'WC_Order' ) ? new WC_Order() : null;
	$view  = $order ? $order : $blank;
	return array( $order, $view ? (string) $view->get_billing_email() : '' );
}

/**
 * One attempt on a code, atomically: true while fewer than T2X_BRIDGE_ORDER_CODE_TRIES attempts were made on it. The
 * pattern of envision_dhl_cli_budget_ok() (envision-shipping.php): one conditional UPDATE whose affected-row count decides,
 * on a row created by INSERT IGNORE (the bridge's nonce-claim row: same prefix, expiry first so the bounded clean-up
 * removes it). With a persistent object cache, wp_cache_add() + wp_cache_incr() (atomic). Storage failure = no attempt.
 * Always the same two statements, whether the code is right, wrong, expired, missing or used up.
 */
function t2x_bridge_attempt_ok( string $guard, int $now ): bool {
	$key = t2x_bridge_nonce_key( 'attempt|' . $guard );
	if ( wp_using_ext_object_cache() ) {
		wp_cache_add( $key, 0, 't2x_bridge', T2X_BRIDGE_NONCE_TTL );
		$n = wp_cache_incr( $key, 1, 't2x_bridge' );
		return is_int( $n ) && $n >= 1 && $n <= T2X_BRIDGE_ORDER_CODE_TRIES;
	}
	global $wpdb;
	$made = $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", $key, t2x_bridge_attempt_row( $now ) ) );
	$won  = $wpdb->query( $wpdb->prepare(
		"UPDATE {$wpdb->options} SET option_value = CONCAT(LEFT(option_value, 10), CAST(RIGHT(option_value, 1) + 1 AS CHAR)) WHERE option_name = %s AND RIGHT(option_value, 1) < %s",
		$key,
		(string) T2X_BRIDGE_ORDER_CODE_TRIES
	) );
	return false !== $made && 1 === $won;
}

/**
 * Check a code and, when it is right, consume it: '' exactly once per code, whatever the concurrency. The attempt slot is
 * taken before the comparison (t2x_bridge_attempt_ok) and the one-time consumption is the bridge's atomic nonce claim, so
 * two requests that read the same record can never both succeed.
 */
function t2x_bridge_order_code_redeem( $rec, string $typed, string $okey, string $salt, int $now ): string {
	$guard = t2x_bridge_code_guard_key( $rec, $okey, $salt );
	$why   = t2x_bridge_order_code_problem( $rec, $typed, $okey, $salt, $now, t2x_bridge_attempt_ok( $guard, $now ) );
	if ( '' === $why && ! t2x_bridge_claim_nonce( 'consume|' . $guard, $now ) ) {
		$why = 'used';
	}
	return $why;
}

/** Mail the code in the store's own email layout: WooCommerce's wrapper plus the company block of envision-store-fixes.php. */
function t2x_bridge_mail_code( string $to, string $number, string $code ): bool {
	$subject = sprintf( 'Your code for order #%s', $number );
	$lines   = array(
		sprintf( 'Your code to see the status of order #%s is:', $number ),
		$code,
		'It works for 10 minutes, in the chat where you asked for it.',
		'If you did not ask for it, you can ignore this email. Nobody can see your order without this code.',
	);
	if ( function_exists( 'WC' ) && WC() && method_exists( WC(), 'mailer' ) ) {
		$mailer = WC()->mailer();
		$body   = '<p>' . esc_html( $lines[0] ) . '</p><p style="font-size:28px;font-weight:700;letter-spacing:6px;">' . esc_html( $code ) . '</p><p>' . esc_html( $lines[2] ) . '</p><p>' . esc_html( $lines[3] ) . '</p>';
		$html   = $mailer->wrap_message( 'Your order code', $body ) . ( function_exists( 'envision_email_company_html' ) ? envision_email_company_html( false ) : '' );
		$box = defined( 'ENVISION_ENQUIRY_MAILBOX' ) ? ENVISION_ENQUIRY_MAILBOX : 'sales@envision-connect.com'; // R24: every store email is sent from, and answered at, the shared sales mailbox.
		return (bool) $mailer->send( $to, $subject, $html, array( 'Content-Type: text/html; charset=UTF-8', 'Reply-To: ' . $box ) );
	}
	$box = defined( 'ENVISION_ENQUIRY_MAILBOX' ) ? ENVISION_ENQUIRY_MAILBOX : 'sales@envision-connect.com';
	return (bool) wp_mail( $to, $subject, implode( "\n\n", $lines ), array( 'From: Envision Connect <' . $box . '>', 'Reply-To: ' . $box ) );
}

/**
 * Queue the code mail; it never runs inside the request. A job is written and queued on every path: a non-match job has
 * no recipient and sends nothing. The job holds the recipient, order number, code key and the code's nonce, never the
 * code (t2x_bridge_order_code_for() derives it again with the site salt). Action Scheduler (bundled with WooCommerce)
 * when present, else WP-Cron.
 */
function t2x_bridge_queue_mail( string $to, string $number, string $okey, string $nonce ): void {
	$job = bin2hex( random_bytes( 16 ) );
	set_transient( 't2x_om_' . $job, array( 'to' => $to, 'n' => $number, 'k' => $okey, 'c' => $nonce ), T2X_BRIDGE_ORDER_CODE_TTL );
	if ( function_exists( 'as_enqueue_async_action' ) ) {
		as_enqueue_async_action( T2X_BRIDGE_MAIL_HOOK, array( $job ), 't2x-bridge' );
	} else {
		wp_schedule_single_event( time(), T2X_BRIDGE_MAIL_HOOK, array( $job ) );
	}
}

/** The queued job: send the code when the job has a recipient; the job is deleted either way. */
function t2x_bridge_order_mail_job( $job ): void {
	if ( ! is_string( $job ) || ! preg_match( '/^[a-f0-9]{32}$/D', $job ) ) {
		return;
	}
	$d = get_transient( 't2x_om_' . $job );
	delete_transient( 't2x_om_' . $job );
	if ( ! is_array( $d ) || '' === (string) ( $d['to'] ?? '' ) ) {
		return;   // a non-match job, or expired: nothing to send
	}
	$code = t2x_bridge_order_code_for( (string) $d['k'], (string) $d['c'], t2x_bridge_salt() );
	if ( ! t2x_bridge_mail_code( (string) $d['to'], (string) $d['n'], $code ) ) {
		t2x_bridge_log( 'order_code_mail_failed' );
	}
}
add_action( T2X_BRIDGE_MAIL_HOOK, 't2x_bridge_order_mail_job' );

/**
 * POST /t2x-assistant/v1/order/request-code {order_number, email}. Always the same answer and the same work, whether or
 * not the order exists and the email matches: an order is hydrated, both emails hashed, a code derived and hashed, a code
 * record written and a mail job queued on every path (a non-match record never verifies, a non-match job sends nothing).
 */
function t2x_bridge_order_request_code( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xp1m', T2X_BRIDGE_TOOL_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$in = t2x_bridge_tool_body( $request );
	if ( ! is_array( $in ) ) {
		return $in;
	}
	$number = t2x_bridge_order_number( $in['order_number'] ?? '' );
	$email  = is_string( $in['email'] ?? null ) ? trim( $in['email'] ) : '';
	if ( '' === $number || strlen( $email ) > 254 || ! is_email( $email ) ) {
		return t2x_bridge_error( 't2x_bad_order_request', 'Enter your order number and the email address used for the order.', 400 );
	}
	$rl   = t2x_bridge_rl_subject( $s['rec'], $s['skey'] );
	$rate = t2x_bridge_rate_refusal( 't2xoc1h', HOUR_IN_SECONDS, T2X_BRIDGE_ORDER_1H, $rl, 'Too many code requests. Please try again later.' )
		?? t2x_bridge_rate_refusal( 't2xocn1h', HOUR_IN_SECONDS, T2X_BRIDGE_ORDER_CODES_1H, t2x_bridge_order_subject( $number, $s['salt'] ), 'Too many code requests. Please try again later.' );
	if ( null !== $rate ) {
		return $rate;
	}
	t2x_bridge_touch( $s );
	list( , $billing ) = t2x_bridge_load_order( $number );
	$match = t2x_bridge_email_matches( $billing, $email );
	$okey  = t2x_bridge_order_key( $number, $rl, $s['salt'] );
	$nonce = bin2hex( random_bytes( 16 ) );
	$hash  = t2x_bridge_order_code_hash( t2x_bridge_order_code_for( $okey, $nonce, $s['salt'] ), $okey, $s['salt'] );
	set_transient( 't2x_oc_' . $okey, array( 'h' => $match ? $hash : '', 'exp' => $s['now'] + T2X_BRIDGE_ORDER_CODE_TTL ), T2X_BRIDGE_ORDER_CODE_TTL );
	t2x_bridge_queue_mail( $match ? $billing : '', $number, $okey, $nonce );
	return t2x_bridge_response( array(
		'sent'       => true,
		'message'    => 'If that order number and email match an order, we have sent a 6-digit code to the email. It works for 10 minutes.',
		'expires_in' => T2X_BRIDGE_ORDER_CODE_TTL,
	), 202 );
}

/** The order's status answer (T2X_BRIDGE_ORDER_KEYS). */
function t2x_bridge_order_answer( $order ): array {
	$ts = static function ( $d ): ?int {
		return $d ? (int) $d->getTimestamp() : null;
	};
	return t2x_bridge_order_view( array(
		'number'       => (string) $order->get_order_number(),
		'status'       => (string) $order->get_status(),
		'status_label' => function_exists( 'wc_get_order_status_name' ) ? (string) wc_get_order_status_name( $order->get_status() ) : (string) $order->get_status(),
		'created'      => $ts( $order->get_date_created() ),
		'paid'         => $ts( $order->get_date_paid() ),
		'completed'    => $ts( $order->get_date_completed() ),
		'tracking'     => $order->get_meta( '_wc_shipment_tracking_items', true ),
	) );
}

/**
 * POST /t2x-assistant/v1/order/verify {order_number, code}. The signed-in customer who placed the order (plain user id,
 * as envision-vat-invoice.php can_view) needs no code. Otherwise every failure (unknown order, no code, wrong, expired,
 * used up, already used) does the same work, logs the same line and gets the same answer. Every attempt counts: 5 an
 * hour per session and per order (Shield), and 5 per code (atomic, t2x_bridge_attempt_ok).
 */
function t2x_bridge_order_verify( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xp1m', T2X_BRIDGE_TOOL_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$in = t2x_bridge_tool_body( $request );
	if ( ! is_array( $in ) ) {
		return $in;
	}
	$number = t2x_bridge_order_number( $in['order_number'] ?? '' );
	if ( '' === $number ) {
		return t2x_bridge_error( 't2x_bad_order_request', 'Enter your order number.', 400 );
	}
	$rl   = t2x_bridge_rl_subject( $s['rec'], $s['skey'] );
	$rate = t2x_bridge_rate_refusal( 't2xov1h', HOUR_IN_SECONDS, T2X_BRIDGE_ORDER_1H, $rl, 'Too many attempts. Please try again later.' )
		?? t2x_bridge_rate_refusal( 't2xovn1h', HOUR_IN_SECONDS, T2X_BRIDGE_ORDER_1H, t2x_bridge_order_subject( $number, $s['salt'] ), 'Too many attempts. Please try again later.' );
	if ( null !== $rate ) {
		return $rate;
	}
	t2x_bridge_touch( $s );
	list( $order ) = t2x_bridge_load_order( $number );
	if ( $order && $s['uid'] > 0 && (int) $order->get_customer_id() === $s['uid'] ) {
		return t2x_bridge_response( t2x_bridge_order_answer( $order ) );   // the signed-in owner
	}
	$okey  = t2x_bridge_order_key( $number, $rl, $s['salt'] );
	$rec   = get_transient( 't2x_oc_' . $okey );
	$typed = $in['code'] ?? '';
	$typed = is_int( $typed ) ? sprintf( '%06d', $typed ) : ( is_string( $typed ) ? trim( $typed ) : '' );   // 012345 sent as a JSON number
	$why   = t2x_bridge_order_code_redeem( $rec, $typed, $okey, $s['salt'], $s['now'] );
	if ( '' === $why && $order ) {
		return t2x_bridge_response( t2x_bridge_order_answer( $order ) );
	}
	t2x_bridge_log( 'order_verify_failed' );
	return t2x_bridge_error( 't2x_order_unverified', 'We could not confirm that. Check the order number and code, or ask for a new code.', 403 );
}

/**
 * POST /t2x-assistant/v1/cart/confirm {token}: the visitor's click on a cart line the assistant proposed. The token
 * (signed by the service) must be genuine, for this session, at most 10 minutes old, unused, and at the price the store
 * shows this customer now. Trade customers only (t2x_bridge_trade_id); the store's own add-to-cart validators
 * (woocommerce_add_to_cart_validation: Min/Max Quantities, tier pricing) run before the line is added, as on the product page.
 */
function t2x_bridge_cart_confirm( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xp1m', T2X_BRIDGE_TOOL_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$in = t2x_bridge_tool_body( $request );
	if ( ! is_array( $in ) ) {
		return $in;
	}
	if ( t2x_bridge_trade_id( $s['uid'] ) <= 0 ) {
		return t2x_bridge_error( 'quote_only', 'Sign in to your trade account to buy. You can add this to your quote list instead.', 403 );
	}
	list( $why, $c ) = t2x_bridge_cart_token_check(
		is_string( $in['token'] ?? null ) ? $in['token'] : '',
		t2x_bridge_assertion_secret(),
		t2x_bridge_public_sid( $s['raw'], $s['salt'] ),
		$s['now'],
		static function ( string $jti ): bool {
			return t2x_bridge_claim_nonce( $jti );
		}
	);
	if ( '' !== $why ) {
		t2x_bridge_log( 'cart_' . $why );
		return t2x_bridge_error( 't2x_cart_token', 'This confirmation is no longer valid. Ask the assistant again.', 403 );
	}
	t2x_bridge_touch( $s );
	if ( null === WC()->cart && function_exists( 'wc_load_cart' ) ) {
		wc_load_cart();   // REST requests do not load the basket; WooCommerce's own loader (session, customer, cart)
	}
	$pid  = (int) $c['product_id'];
	$qty  = (int) $c['qty'];
	$p    = t2x_bridge_public_product( $pid );
	$live = $p ? t2x_bridge_live_facts( $p, $s['now'] ) : null;
	if ( null === $live || ! $live['purchasable'] || ! t2x_bridge_same_amount( $c['price_shown'], $live['price_display']['amount'] ?? null ) ) {
		t2x_bridge_log( 'cart_price_changed' );
		return t2x_bridge_error( 't2x_cart_price_changed', 'The price or availability has changed. Ask the assistant for the current price.', 409 );
	}
	// The form handler's own order (WC_Form_Handler::add_to_cart_handler_simple): validators first, then the add.
	$valid = WC()->cart && (bool) apply_filters( 'woocommerce_add_to_cart_validation', true, $pid, $qty );
	$key   = $valid ? WC()->cart->add_to_cart( $pid, $qty ) : false;
	if ( ! $key ) {
		$notes = function_exists( 'wc_get_notices' ) ? array_column( (array) wc_get_notices( 'error' ), 'notice' ) : array();
		if ( function_exists( 'wc_clear_notices' ) ) {
			wc_clear_notices();
		}
		return t2x_bridge_error( 't2x_cart_refused', t2x_bridge_refusal_text( $notes ), 409 );
	}
	if ( WC()->session && method_exists( WC()->session, 'set_customer_session_cookie' ) ) {
		WC()->session->set_customer_session_cookie( true );
	}
	return t2x_bridge_response( array(
		'added'      => true,
		'product_id' => $pid,
		'qty'        => $qty,
		'cart_count' => (int) WC()->cart->get_cart_contents_count(),
		'cart_url'   => function_exists( 'wc_get_cart_url' ) ? (string) wc_get_cart_url() : '',
	) );
}

/**
 * POST /t2x-assistant/v1/forget: erasure (plan 12.2). The service deletes everything it holds for this session (its
 * POST /assistant/forget, same signed assertion as a turn); then this session record and the cookie are destroyed. When
 * the service cannot confirm, the session is kept so the visitor can try again.
 */
function t2x_bridge_forget( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xp1m', T2X_BRIDGE_TOOL_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$url = t2x_bridge_sibling_url( t2x_bridge_assistant_url(), 'forget' );
	if ( '' === $url ) {
		return t2x_bridge_error( 't2x_upstream', 'The assistant is not available just now.', 502 );
	}
	$out = t2x_bridge_forward( $url, '{}', $s );
	if ( ! is_array( $out ) ) {
		return $out;
	}
	if ( $out[0] < 200 || $out[0] >= 300 ) {
		t2x_bridge_log( 'forget_upstream_' . $out[0] );
		return t2x_bridge_error( 't2x_forget_failed', 'We could not confirm the deletion. Please try again.', 502 );
	}
	delete_transient( 't2x_as_' . $s['skey'] );
	t2x_bridge_set_cookie( '', t2x_bridge_cookie_options( 1, t2x_bridge_cookie_path() ) );
	return t2x_bridge_response( array( 'forgotten' => true, 'session_reset' => true ) );
}

function t2x_bridge_register_routes(): void {
	if ( t2x_bridge_secret_ok( t2x_bridge_catalogue_secret() ) ) {
		register_rest_route( 't2x-catalogue/v1', '/search', array(
			'methods'             => 'GET',
			'permission_callback' => 't2x_bridge_catalogue_permission',
			'callback'            => 't2x_bridge_search',
		) );
		register_rest_route( 't2x-catalogue/v1', '/export', array(
			'methods'             => 'GET',
			'permission_callback' => 't2x_bridge_catalogue_permission',
			'callback'            => 't2x_bridge_export',
		) );
		register_rest_route( 't2x-catalogue/v1', '/live', array(
			'methods'             => 'GET',
			'permission_callback' => 't2x_bridge_catalogue_permission',
			'callback'            => 't2x_bridge_live',
		) );
	}
	if ( t2x_bridge_secret_ok( t2x_bridge_assertion_secret() ) && t2x_bridge_upstream_ok( t2x_bridge_assistant_url() ) ) {
		register_rest_route( 't2x-assistant/v1', '/session', array(
			'methods'             => 'POST',
			'permission_callback' => '__return_true',   // public by design; cookie, CSRF, origin and rate checks run inside
			'callback'            => 't2x_bridge_session',
		) );
		register_rest_route( 't2x-assistant/v1', '/turn', array(
			'methods'             => 'POST',
			'permission_callback' => '__return_true',
			'callback'            => 't2x_bridge_turn',
		) );
		// P2 tools: public by design, like /turn; session, CSRF, origin and rate checks run inside each.
		foreach ( array( '/order/request-code' => 't2x_bridge_order_request_code', '/order/verify' => 't2x_bridge_order_verify', '/cart/confirm' => 't2x_bridge_cart_confirm', '/negotiate' => 't2x_bridge_negotiate', '/negotiate/accept' => 't2x_bridge_quote_accept', '/forget' => 't2x_bridge_forget' ) as $route => $cb ) {
			register_rest_route( 't2x-assistant/v1', $route, array(
				'methods'             => 'POST',
				'permission_callback' => '__return_true',
				'callback'            => $cb,
			) );
		}
	}
}
add_action( 'rest_api_init', 't2x_bridge_register_routes' );


/** Platform boundary for cart reads, payment selection, live facts and taxable discounts. */
function t2x_negotiation_platform_adapter(): array {
    return apply_filters('t2x_negotiation_platform_adapter', array(
        'negotiation_profile'=>'t2x_envision_negotiation_profile',
        'read_cart'=>static function() { return WC()->cart; },
        'chosen_payment_method'=>static function() { return WC()->session ? WC()->session->get('chosen_payment_method') : null; },
        'product_facts'=>static function($product, $now) { return t2x_bridge_live_facts($product,$now); },
        'apply_discount'=>static function($cart, $label, $amount, $tax) { $cart->add_fee($label,-$amount,true,$tax); },
    ));
}

/** WP1 lineage is private server evidence, never a customer assertion. */
function t2x_bridge_quote_lineage_valid(array $claims): bool {
    if(($claims['lineage_verified'] ?? true)!==true) { return false; }
    foreach(array('floor_receipt_id','band_receipt_id') as $key) {
        $id=$claims[$key] ?? null;
        if(!is_string($id) || trim($id)==='' || strlen($id)>255 || strpos(trim($id),'provisional:')===0) { return false; }
    }
    return true;
}

/** A quote stays bound to the UPI it was priced for: no UPI, or a relinked listing, voids it. */
function t2x_bridge_quote_upi_valid(array $claims): bool {
    $upi=t2x_bridge_upi((string)($claims['upi'] ?? ''));
    return $upi!=='' && $upi===t2x_bridge_upi((string)get_post_meta((int)($claims['product_id'] ?? 0),'_exsel_upi',true));
}

/** Local-only issuer seam. CRM transport belongs to a later work package. */
function t2x_bridge_quote_issue( array $claims ): array {
    if(!t2x_bridge_quote_lineage_valid($claims)) { return array(); }
    $claims['lineage_verified']=true;
    $issued = apply_filters('t2x_quote_issue', $claims + array('recorded'=>false));
    // An issuer may record, but cannot silently change the signed commercial terms.
    if (!is_array($issued)) { return array(); }
    foreach($claims as $k=>$v) { if(!array_key_exists($k,$issued) || $issued[$k] !== $v) { return array(); } }
    return $claims + array('recorded'=>!empty($issued['recorded']));
}

/** Immutable option rows: concurrent offers cannot overwrite another event. */
function t2x_bridge_probe_track( array $s, int $pid, string $offer ): bool {
    global $wpdb;
    $keys=array('customer'=>(string)$s['uid'],'device'=>t2x_bridge_public_sid($s['raw'],$s['salt']),'cart'=>(t2x_negotiation_platform_adapter()['read_cart'])()->get_cart_hash());
    $window=(int)t2x_bridge_negotiation_settings()['limits']['probe_window_seconds'];
    $alarm=false;
    foreach($keys as $kind=>$value) {
        $key=hash_hmac('sha256',$kind.'|'.$value.'|'.$pid,$s['salt']);
        $prefix='t2x_probe_event_'.$key.'_';
        $name=$prefix.sprintf('%020.6f',microtime(true)).'_'.bin2hex(random_bytes(12));
        $event=sprintf('%010d',$s['now']+$window).'|'.json_encode(array('t'=>$s['now'],'offer'=>$offer));
        if(1!==$wpdb->query($wpdb->prepare("INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')",$name,$event))) { return true; }
        $values=$wpdb->get_col($wpdb->prepare("SELECT option_value FROM {$wpdb->options} WHERE option_name LIKE %s ORDER BY option_name",$wpdb->esc_like($prefix).'%'));
        if(!is_array($values) || !empty($wpdb->last_error)) { return true; }
        $history=array();
        foreach($values as $v) { $row=json_decode(substr($v,11),true); if(is_array($row)) { $history[]=$row; } }
        // Assess the persisted events only, without appending this offer a second time.
        $r=t2x_bridge_probe_assess($history,null,$s['now']);
        $count=$r['count'];
        if($count>=(int)t2x_bridge_negotiation_settings()['limits']['probe_max']) { $alarm=true; do_action('t2x_probe_alarm',$kind,$key,$count); t2x_bridge_log('probe_'.$kind); }
    }
    $wpdb->query($wpdb->prepare("DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND option_value < %s LIMIT %d",$wpdb->esc_like('t2x_probe_event_').'%',sprintf('%010d',$s['now']),T2X_BRIDGE_NONCE_GC_BATCH));
    return $alarm;
}

/** A negotiation uses exactly the existing session, rate and JSON body gates. */
/** One store switch, overridable by the CRM spine. Default is OFF. */
function t2x_bridge_negotiate_enabled(): bool {
    // A quote can only be honoured by the classic shortcode checkout.
    if(!function_exists('wc_get_page_id') || !function_exists('has_block')
        || has_block('woocommerce/checkout',wc_get_page_id('checkout'))) { return false; }
    return (bool)apply_filters('t2x_negotiate_enabled', in_array(get_option('t2x_negotiate_now', false), array(true, 1, '1', 'yes', 'on'), true));
}

/** REST includes Store API batch requests; it never applies a negotiated cart fee. */
function t2x_bridge_quote_rest_request(): bool {
    return function_exists('wp_is_serving_rest_request') ? wp_is_serving_rest_request() : (defined('REST_REQUEST') && REST_REQUEST);
}

/** Fixed-point comparison before any currency rounding; floor is per unit. */
function t2x_bridge_floor_ok($net, $floor, $qty, $basis=1.0): bool {
    if(!is_numeric($net) || !is_finite((float)$net) || (float)$net<0 || !is_int($qty) || $qty<1) { return false; }
    // Normalize the line, not a repeating unit decimal, to Woo's six-place precision.
    $line=t2x_bridge_quote_micro(number_format((float)$net*$qty,6,'.',''));
    return t2x_bridge_quote_line_floor_ok($line,t2x_bridge_quote_micro($basis),$floor,$qty);
}

/** Woo destination/tax class owns the rate; no currency-specific VAT guesses. */
function t2x_bridge_quote_vat_factor($p): float {
    return 1.0+array_sum(WC_Tax::calc_tax(1.0,WC_Tax::get_rates($p->get_tax_class()),false));
}
function t2x_bridge_quote_floor(array $settings) {
    $floor=$settings['limits']['floor_minor'] ?? null;
    if(!is_int($floor) || $floor<0) { return null; }
    return $floor;
}

function t2x_bridge_negotiate( $request ) {
    if(!t2x_bridge_negotiate_enabled()) { return t2x_bridge_error('t2x_unavailable','Unavailable.',503); }
    $s=t2x_bridge_session_gate($request,'t2xp1m',T2X_BRIDGE_TOOL_IP_1M);
    if(!is_array($s)) { return $s; }
    $in=t2x_bridge_tool_body($request); if(!is_array($in)) { return $in; }
    if(t2x_bridge_trade_id($s['uid'])<=0) { return t2x_bridge_error('quote_only','Sign in to your trade account to buy. You can add this to your quote list instead.',403); }
    $offer=$in['offered_price'] ?? null;
    if(!is_string($offer) || !preg_match('/^\d{1,9}\.\d{2}$/D',$offer) || (float)$offer<=0) { return t2x_bridge_error('t2x_bad_offer','Check the product, quantity and offer.',400); }
    $settings=t2x_bridge_negotiation_settings(); $ttl=(int)($settings['expiry_hours']*3600); $limits=$settings['limits'];
    $no=array('decision'=>'needs_approval');
    $customer=hash_hmac('sha256','customer|'.$s['uid'],$s['salt']);
    if(apply_filters('t2x_pricing_suppressed',false,$customer)) { return t2x_bridge_response($no); }
    if(!WC()->cart && function_exists('wc_load_cart')) { wc_load_cart(); }
    if(!WC()->cart || !WC()->session) { return t2x_bridge_response($no); }
    $cart=!empty($in['cart']); $pid=$in['product_id'] ?? null; $qty=$in['qty'] ?? 1;
    if($cart) {
        $lines=array_values(WC()->cart->get_cart());
        // One quote is bound to one product; mixed baskets must be negotiated by product.
        if(count($lines)!==1) { return t2x_bridge_response($no); }
        $pid=(int)(($lines[0]['variation_id'] ?? 0) ?: $lines[0]['product_id']); $qty=(int)$lines[0]['quantity'];
    }
    $pay=$in['pay_method'] ?? 'card';
    if(!is_int($pid) || $pid<=0 || !is_int($qty) || $qty<1 || $qty>T2X_BRIDGE_CART_MAX_QTY || !in_array($pay,array('card','paypal','bank_transfer','bacs'),true)) { return t2x_bridge_error('t2x_bad_offer','Check the product, quantity and offer.',400); }
    $p=t2x_bridge_public_product($pid); $live=$p ? (t2x_negotiation_platform_adapter()['product_facts'])($p,$s['now']) : null;
    if(!$live || !$live['purchasable'] || $live['stock_status']!=='instock' || empty($live['price_display']['amount']) || $qty<(int)$live['moq']) { return t2x_bridge_response($no); }
    $tax_factor=t2x_bridge_quote_vat_factor($p);
    $basis=$settings['vat_regime']==='inclusive' ? $tax_factor : 1.0;
    $shown=$live['price_display']['amount'];
    // Cost and floor evidence is joined on UPI: a product without one gets no concession.
    $upi=t2x_bridge_upi((string)get_post_meta($pid,'_exsel_upi',true));
    if($upi==='') { return t2x_bridge_response($no); }
    $floor_settings=t2x_bridge_negotiation_settings('',array('product_id'=>$pid,'qty'=>$qty,'upi'=>$upi));
    if(!t2x_bridge_quote_lineage_valid($floor_settings)) { return t2x_bridge_response($no); }
    $alarm=$offer!==null ? t2x_bridge_probe_track($s,$pid,$offer) : false;
    $key='t2x_counter_'.hash_hmac('sha256',$s['skey'].'|'.$pid,$s['salt']);
    $attempt=(int)get_transient($key);
    if($attempt>=$limits['counter_max'] || null !== t2x_bridge_rate_refusal('t2xneg24h',$ttl,(int)$limits['counter_max'],hash_hmac('sha256',$s['skey'].'|'.$pid,$s['salt']),'Please ask a person to help.')) { return t2x_bridge_response($no); }
    $req=array('workspace_id'=>$settings['workspace_id'],'sid'=>t2x_bridge_public_sid($s['raw'],$s['salt']),'customer_key'=>$customer,'product_id'=>$pid,'upi'=>$upi,'qty'=>$qty,'shown_price'=>$shown,'offered_price'=>$offer,'attempt_no'=>$attempt+1,'context'=>$cart?'cart':'product','probe_alarm'=>$alarm);
    // High-value lots and alarms cannot be overridden by a plugin.
    if($alarm || (float)$shown*$qty>$limits['approval_lot']) { return t2x_bridge_response($no); }
    $out=t2x_bridge_pricing_agent($req);
    if($out['decision']==='needs_approval') { return t2x_bridge_response($no); }
    if($out['decision']==='counter' && !set_transient($key,$attempt+1,$ttl)) { return t2x_bridge_response($no); }
    // WP1 supplies this server-side only. Neither the agent nor chat receives the floor.
    $floor=t2x_bridge_quote_floor($floor_settings);
    if(!t2x_bridge_floor_ok((float)$out['amount']/(!empty($live['price_display']['incl_vat']) ? $tax_factor : 1.0),$floor,$qty,$basis)) { return t2x_bridge_response($no); }
    $uuid=bin2hex(random_bytes(16)); $uuid=substr($uuid,0,8).'-'.substr($uuid,8,4).'-4'.substr($uuid,13,3).'-8'.substr($uuid,17,3).'-'.substr($uuid,20,12);
    $claims=array('sid'=>$req['sid'],'qid'=>$uuid,'product_id'=>$pid,'upi'=>$upi,'qty'=>$qty,'unit'=>$out['amount'],'exp'=>$s['now']+$ttl,'jti'=>bin2hex(random_bytes(16)),'workspace_id'=>$settings['workspace_id'],'settings'=>array('expiry_hours'=>$settings['expiry_hours'],'vat_regime'=>$settings['vat_regime']),'setting_version'=>$settings['version'],'floor_receipt_id'=>$floor_settings['floor_receipt_id'],'band_receipt_id'=>$floor_settings['band_receipt_id']);
    $issued=t2x_bridge_quote_issue($claims);
    $claims['lineage_verified']=$issued['lineage_verified'] ?? false;
    if(!$issued) { return t2x_bridge_response($no); }
    // Keep the public facts server-side so stock/price changes invalidate the quote.
    if(!set_transient('t2x_quote_'.$claims['jti'],array('claims'=>$claims,'live'=>$live,'uid'=>$s['uid'],'tax_class'=>$p->get_tax_class(),'tax_rates'=>WC_Tax::get_rates($p->get_tax_class()),'stock_qty'=>$p->managing_stock() ? $p->get_stock_quantity() : null),$ttl)) { return t2x_bridge_response($no); }
    t2x_bridge_touch($s);
    return t2x_bridge_response(array('decision'=>$out['decision'],'amount'=>$out['amount'],'expires_at'=>$claims['exp'],'quote'=>t2x_bridge_quote_token_make(t2x_bridge_assertion_secret(),t2x_bridge_quote_public_claims($claims))));
}

function t2x_bridge_quote_accept( $request ) {
    if(!t2x_bridge_negotiate_enabled()) { return t2x_bridge_error('t2x_unavailable','Unavailable.',503); }
    $in=t2x_bridge_tool_body($request); if(!is_array($in)) { return $in; }
    $token=is_string($in['token'] ?? null) ? $in['token'] : '';
    $parts=explode('.',$token);
    $untrusted=strlen($token)<=8192 ? json_decode(t2x_bridge_b64url_decode($parts[1] ?? '') ?? '',true) : null;
    $jti=$untrusted['jti'] ?? null;
    $stored=is_string($jti) && preg_match('/^[a-f0-9]{32}$/D',$jti) ? get_transient('t2x_quote_'.$jti) : null;
    if(!is_array($stored) || !is_array($stored['claims']['settings'] ?? null)) { return t2x_bridge_error('t2x_quote_token','This quote is no longer valid. Ask the assistant again.',403); }
    $s=t2x_bridge_session_gate($request,'t2xp1m',T2X_BRIDGE_TOOL_IP_1M); if(!is_array($s)) { return $s; }
    if(t2x_bridge_trade_id($s['uid'])<=0) { return t2x_bridge_error('quote_only','Sign in to your trade account to buy.',403); }
    if(!t2x_bridge_quote_lineage_valid($stored['claims']) || !t2x_bridge_quote_upi_valid($stored['claims'])) { return t2x_bridge_response(array('decision'=>'needs_approval')); }
    list($why,$c)=t2x_bridge_quote_token_check($token,t2x_bridge_assertion_secret(),t2x_bridge_public_sid($s['raw'],$s['salt']),$s['now'],static function($jti,$ttl) { return t2x_bridge_claim_nonce($jti,null,$ttl); },$stored['claims']['settings']);
    if($why!=='' || t2x_bridge_quote_public_claims($stored['claims'])!==$c || $stored['uid']!==$s['uid']) { return t2x_bridge_error('t2x_quote_token','This quote is no longer valid. Ask the assistant again.',403); }
    // Private provenance is validated in server storage, never in the customer token.
    if(!is_string($stored['claims']['setting_version'] ?? null) || trim($stored['claims']['setting_version'])==='') { return t2x_bridge_error('t2x_quote_token','This quote is no longer valid.',403); }
    if(!WC()->cart && function_exists('wc_load_cart')) { wc_load_cart(); }
    if(!WC()->session) { return t2x_bridge_error('t2x_quote_token','This quote is no longer valid.',403); }
    WC()->session->set('t2x_quote_aborted_order',null);
    WC()->session->set('t2x_quote_notice',false);
    WC()->session->set('t2x_quote_checkout_block',false);
    WC()->session->set('t2x_quote',$stored); WC()->session->set('t2x_quote_sid',$c['sid']);
    WC()->session->set_customer_session_cookie(true);
    t2x_bridge_touch($s);
    return t2x_bridge_response(array('decision'=>'accepted','amount'=>$c['unit'],'expires_at'=>$c['exp']));
}

/** Checkout has no assistant cookie (route-scoped); use the sid bound to this WC session at acceptance. */
function t2x_bridge_quote_valid( $cart ): ?array {
    if(t2x_bridge_quote_rest_request()) { return null; }
    if(!t2x_bridge_negotiate_enabled()) { return null; }
    if(!WC()->session) { return null; }
    $q=WC()->session->get('t2x_quote');
    if(!is_array($q)) { return null; }
    if(!t2x_bridge_quote_lineage_valid($q['claims'] ?? array())) { return null; }
    $c=$q['claims'];
    if($c['exp']<time() || $q['uid']!==(int)get_current_user_id()
        || !hash_equals($c['sid'],(string)WC()->session->get('t2x_quote_sid'))) {
        t2x_bridge_quote_clear_session(); t2x_bridge_quote_notice(); return null;
    }
    // Conservative policy: any basket coupon disables the negotiated fee.
    // This also covers fixed-cart allocations and coupons on variation lines.
    if($cart->get_applied_coupons()) { t2x_bridge_quote_notice(); return null; }
    $c=$q['claims']; $pid=$c['product_id']; $p=t2x_bridge_public_product($pid); $qty=0;
    foreach($cart->get_cart() as $line) { if((int)(!empty($line['variation_id']) ? $line['variation_id'] : $line['product_id'])===$pid) { $qty+=(int)$line['quantity']; } }
    $live=$p ? (t2x_negotiation_platform_adapter()['product_facts'])($p,time()) : null;
    $valid=$live && (!function_exists('envision_cart_has_sellable_price') || envision_cart_has_sellable_price($p)) && $c['exp']>=time() && $q['uid']===(int)get_current_user_id() && t2x_bridge_trade_id($q['uid'])>0
        && hash_equals($c['sid'],(string)WC()->session->get('t2x_quote_sid')) && $qty===$c['qty'] && $live['purchasable'] && $live['stock_status']==='instock'
        && t2x_bridge_same_amount($live['price_display']['amount'] ?? null,$q['live']['price_display']['amount'] ?? null)
        && ($live['price_display']['currency'] ?? '')===($q['live']['price_display']['currency'] ?? '') && ($live['price_display']['incl_vat'] ?? false)===($q['live']['price_display']['incl_vat'] ?? false)
        && $live['stock_status']===$q['live']['stock_status'] && $live['in_stock_qty_band']===$q['live']['in_stock_qty_band'] && $qty>=(int)$live['moq']
        && (!$p->managing_stock() || ((int)$p->get_stock_quantity()>=$qty && $p->get_stock_quantity()===($q['stock_qty'] ?? null)));
    if($valid) {
        $valid=t2x_bridge_quote_cart_fees($cart,$q)!==null;
    }
    if(!$valid) { t2x_bridge_quote_notice(); return null; }
    return $q;
}

/** Clear only quote state; payment retry evidence remains on its owning order. */
function t2x_bridge_quote_clear_session(): void {
    if(!WC()->session) { return; }
    WC()->session->set('t2x_quote',null);
    WC()->session->set('t2x_quote_aborted_order',null);
    WC()->session->set('t2x_quote_checkout_block',false);
}
function t2x_bridge_quote_clear_order($order_id): void {
    if(t2x_bridge_quote_rest_request()) { return; }
    if(!WC()->session) { return; }
    $order=wc_get_order($order_id); $q=WC()->session->get('t2x_quote');
    if($order && $order->get_id()>0 && in_array($order->get_status(),array('processing','completed','on-hold'),true)
        && (int)WC()->session->get('t2x_quote_aborted_order')===$order->get_id()) {
        WC()->session->set('t2x_quote_aborted_order',null);
    }
    if($order && is_array($q) && in_array($order->get_status(),array('processing','completed','on-hold'),true)
        && $order->get_meta('_t2x_quote_claim')===($q['claims']['jti'] ?? null)) { t2x_bridge_quote_clear_session(); }
}
add_action('woocommerce_payment_complete','t2x_bridge_quote_clear_order',10,1);
add_action('woocommerce_thankyou','t2x_bridge_quote_clear_order',10,1);
add_action('woocommerce_order_status_changed','t2x_bridge_quote_clear_order',20,1);

/** One notice per accepted quote, even across repeated totals calculations. */
function t2x_bridge_quote_notice(): void {
    if(!WC()->session || WC()->session->get('t2x_quote_notice')) { return; }
    WC()->session->set('t2x_quote_notice',true);
    wc_add_notice('Negotiated price could not be applied. Restore your basket or request a new quote before paying.','notice');
}

/** Global claim lookup also covers stale checkout session snapshots. */
function t2x_bridge_quote_consumed( string $jti ): bool {
    $key=t2x_bridge_nonce_key('order|quote|'.$jti);
    global $wpdb;
    $value=$wpdb->get_var($wpdb->prepare("SELECT option_value FROM {$wpdb->options} WHERE option_name=%s",$key));
    // A storage error must not re-enable a discount.
    return !empty($wpdb->last_error) || $value!==null;
}

/** Woo allocates negative fees across items and shipping. Every participating
 * amount must have the same tax rates; otherwise the gross reduction changes. */
function t2x_bridge_quote_tax_compatible($cart,$product): bool {
    if(!$product) { return false; }
    $class=$product->get_tax_class(); $rates=WC_Tax::get_rates($class);
    if((float)$cart->get_shipping_total()!=0.0) {
        // Shipping can use a different tax-class/rate ID with the same effective rate.
        $shipping_rate=t2x_bridge_quote_micro(array_sum(WC_Tax::calc_tax(1.0,WC_Tax::get_shipping_tax_rates(),false)));
        $product_rate=t2x_bridge_quote_micro(array_sum(WC_Tax::calc_tax(1.0,$rates,false)));
        if($shipping_rate===null || $product_rate===null || $shipping_rate!==$product_rate) { return false; }
        // A shipping method may be non-taxable even when the class has rates.
        $taxable=wc_tax_enabled() && !(WC()->customer && WC()->customer->get_is_vat_exempt());
        $expected=$taxable ? WC_Tax::calc_tax((float)$cart->get_shipping_total(),$rates,false) : array();
        $actual=$cart->get_shipping_taxes();
        if(t2x_bridge_quote_minor(array_sum($expected))!==t2x_bridge_quote_minor(array_sum($actual))) { return false; }
    }
    foreach($cart->get_cart() as $line) {
        $item=$line['data'] ?? wc_get_product((int)(($line['variation_id'] ?? 0) ?: $line['product_id']));
        if(!$item || !$item->is_taxable() || $item->get_tax_class()!==$class || WC_Tax::get_rates($item->get_tax_class())!==$rates) { return false; }
    }
    return true;
}

/** Normalize Woo net into the profile floor basis, exactly as the CRM adapter must
 * normalize unit_price_minor. Customer-facing units retain the displayed VAT basis.
 * Reuse this check before order reservation so stale fee lines cannot bypass it.
 */
function t2x_bridge_quote_cart_fees($cart, array $q): ?array {
    if(!t2x_bridge_quote_lineage_valid($q['claims'] ?? array()) || !t2x_bridge_quote_upi_valid($q['claims'])) { return null; }
    $c=$q['claims']; $p=wc_get_product($c['product_id']);
    if(!t2x_bridge_quote_tax_compatible($cart,$p) || ($q['tax_class'] ?? null)!==$p->get_tax_class() || ($q['tax_rates'] ?? null)!==WC_Tax::get_rates($p->get_tax_class())) {
        t2x_bridge_quote_notice(); return null;
    }
    $regime=$c['settings']['vat_regime'] ?? null;
    if(!in_array($regime,array('inclusive','exclusive'),true)) { return null; }
    $basis=$regime==='inclusive' ? t2x_bridge_quote_vat_factor($p) : 1.0;
    $unit=(float)$c['unit']/(!empty($q['live']['price_display']['incl_vat']) ? t2x_bridge_quote_vat_factor($p) : 1.0);
    $subtotal=0.0;
    foreach($cart->get_cart() as $line) {
        if((int)(($line['variation_id'] ?? 0) ?: $line['product_id'])!==$c['product_id']) { continue; }
        // Missing totals fail closed; never fall back to a catalogue price.
        if(!is_numeric($line['line_subtotal'] ?? null) || $line['quantity']<=0 ) { return null; }
        $subtotal+=(float)$line['line_subtotal'];
    }
    $settings=t2x_bridge_negotiation_settings('',array('product_id'=>$c['product_id'],'qty'=>$c['qty'],'upi'=>$c['upi']));
    return t2x_bridge_quote_line_adjustment($subtotal,$c['qty'],min($unit,$subtotal/$c['qty']),t2x_bridge_quote_floor($settings),$basis);
}

/** One taxable negotiated reduction, independent of payment gateway. */
function t2x_bridge_quote_apply( $cart ): void {
    $q=t2x_bridge_quote_valid($cart);
    if(!$q || !empty($q['consumed_order_id'])) { return; }
    if(t2x_bridge_quote_consumed($q['claims']['jti']) && !t2x_bridge_quote_cart_retry_valid($cart,$q)) { t2x_bridge_quote_notice(); return; }
    $c=$q['claims']; $p=wc_get_product($c['product_id']);
    $fees=t2x_bridge_quote_cart_fees($cart,$q);
    if($fees===null) { return; }
    list($discount)=$fees;
    $tax=$p->get_tax_class();
    if($discount>0) { (t2x_negotiation_platform_adapter()['apply_discount'])($cart,'Negotiated price',$discount,$tax); }
}
add_action('woocommerce_cart_calculate_fees','t2x_bridge_quote_apply',30);

/** Convert a Woo decimal to pennies without float comparisons (round half away from zero). */
function t2x_bridge_quote_minor($value): ?int {
    if(!preg_match('/^(-?)([0-9]+)(?:\.([0-9]+))?$/D',(string)$value,$m)) { return null; }
    $fraction=str_pad($m[3] ?? '',3,'0');
    $minor=(int)$m[2]*100+(int)substr($fraction,0,2)+(substr($fraction,2,1)>='5' ? 1 : 0);
    return $m[1]==='-' ? -$minor : $minor;
}

/** Reservation amounts are pennies; quantities and product identity remain exact. */
function t2x_bridge_quote_order_amounts($order): array {
    $items=array();
    foreach(array('line_item','fee','coupon','shipping') as $type) {
        $rows=array();
        foreach($order->get_items($type) as $item) {
            $data=$item->get_data(); $row=array();
            foreach(array('product_id','variation_id','quantity','name','code','method_id') as $key) {
                if(isset($data[$key])) { $row[$key]=$data[$key]; }
            }
            foreach(array('subtotal','subtotal_tax','total','total_tax','discount','discount_tax') as $key) {
                if(isset($data[$key])) { $row[$key]=t2x_bridge_quote_minor($data[$key]); }
            }
            $rows[]=json_encode($row);
        }
        sort($rows,SORT_STRING); $items[$type]=$rows;
    }
    return $items;
}

/** Stable persisted item evidence: Woo assigns item/order IDs only after creation. */
function t2x_bridge_quote_order_snapshot($order): string {
    $items=array();
    foreach(array('line_item','fee','coupon','shipping') as $type) {
        $rows=array();
        foreach($order->get_items($type) as $item) {
            $data=$item->get_data(); unset($data['id'],$data['order_id']);
            if(isset($data['meta_data'])) {
                $meta=array();
                foreach($data['meta_data'] as $entry) {
                    $value=$entry->get_data(); unset($value['id']); $meta[]=json_encode($value);
                }
                sort($meta,SORT_STRING); $data['meta_data']=$meta;
            }
            $rows[]=json_encode($data);
        }
        sort($rows,SORT_STRING); $items[$type]=$rows;
    }
    return hash('sha256',json_encode(array($order->get_total(),$items)));
}

/** Stable cart evidence excludes calculated fees (Woo rebuilds those on retry). */
function t2x_bridge_quote_cart_snapshot($cart): string {
    $lines=array();
    foreach($cart->get_cart() as $key=>$line) {
        $lines[$key]=array($line['product_id'], $line['variation_id'] ?? 0, $line['quantity'],
            t2x_bridge_quote_minor($line['line_subtotal'] ?? ''), t2x_bridge_quote_minor($line['line_subtotal_tax'] ?? ''));
    }
    ksort($lines);
    return hash('sha256',json_encode(array($lines,$cart->get_applied_coupons(),(string)$cart->get_shipping_total())));
}

/** Only the pending/failed owner may rebuild its fee. Read META only: Woo has
 * already deleted persisted items and is rebuilding them on a different object.
 * reserve_order checks that rebuilt object's lines and fee against this META. */
function t2x_bridge_quote_cart_retry_valid($cart, array $q): bool {
    $id=(int)WC()->session->get('order_awaiting_payment');
    $order=$id>0 ? wc_get_order($id) : null;
    if(!$order || !in_array($order->get_status(),array('pending','failed'),true)
        || $order->get_customer_id()!==(int)get_current_user_id()) { return false; }
    $r=$order->get_meta('_t2x_quote_reservation');
    return is_array($r) && ($r['jti'] ?? '')===$q['claims']['jti']
        && (int)($r['order_id'] ?? 0)===$id && ($r['exp'] ?? 0)>=time()
        && ($r['jti'] ?? '')===$order->get_meta('_t2x_quote_claim')
        && hash_equals((string)($r['cart_snapshot'] ?? ''),t2x_bridge_quote_cart_snapshot($cart));
}

/** A payment retry belongs to the reserved order, independently of the live cart. */
function t2x_bridge_quote_order_retry_valid($order): bool {
    $claims=$order->get_meta('_t2x_quote_accept_payload');
    if(!is_array($claims) || !t2x_bridge_quote_lineage_valid($claims) || !t2x_bridge_quote_upi_valid($claims)) { return false; }
    $r=$order->get_meta('_t2x_quote_reservation');
    return is_array($r) && (int)($r['order_id'] ?? 0)>0
        && (int)$r['order_id']===$order->get_id() && ($r['exp'] ?? 0)>=time()
        && ($r['jti'] ?? '')===$order->get_meta('_t2x_quote_claim')
        && ($r['items_minor'] ?? null)===t2x_bridge_quote_order_amounts($order)
        && hash_equals((string)($r['snapshot'] ?? ''),t2x_bridge_quote_order_snapshot($order));
}

/** Abort once before payment, then let the customer confirm refreshed full pricing. */
function t2x_bridge_quote_abort_retry($order): void {
    t2x_bridge_quote_clear_session();
    if(WC()->session) { WC()->session->set('t2x_quote_aborted_order',$order->get_id()); }
    t2x_bridge_quote_notice();
    throw new RuntimeException('Negotiated price could not be preserved. The quote has been cleared. Refresh checkout, review the full price and place your order again.');
}

/** Claim before WooCommerce saves discounted fees; a racing loser must abort checkout. */
function t2x_bridge_quote_reserve_order( $order, $posted ): void {
    if(t2x_bridge_quote_rest_request()) { t2x_bridge_quote_strip_unsupported_fees($order); return; }
    if(!t2x_bridge_quote_order_has_fees($order)) {
        if(WC()->session && $order->get_id()>0 && !WC()->session->get('t2x_quote')
            && (int)WC()->session->get('t2x_quote_aborted_order')===$order->get_id()) {
            WC()->session->set('t2x_quote_aborted_order',null);
            foreach(array('_t2x_quote_accept_payload','_t2x_quote_accept_retry','_t2x_quote_accept_done','_t2x_quote_id','_t2x_quote_jti') as $key) { $order->update_meta_data($key,''); }
            $order->update_meta_data('_t2x_quote_claim','');
            $order->update_meta_data('_t2x_quote_reservation','');
            return;
        }
        $q=WC()->cart ? t2x_bridge_quote_valid(WC()->cart) : null;
        if($q && t2x_bridge_quote_consumed($q['claims']['jti']) && !t2x_bridge_quote_cart_retry_valid(WC()->cart,$q)) {
            t2x_bridge_quote_clear_session(); $q=null;
        }
        $fees=$q ? t2x_bridge_quote_cart_fees(WC()->cart,$q) : null;
        // Only an applicable, live discount or this order's own reservation requires a fee.
        if($order->get_meta('_t2x_quote_claim') || ($q && $fees!==null && $fees[0]>0)) {
            t2x_bridge_quote_abort_retry($order);
        }
        return;
    }
    // Re-run Woo's allocation; both cart compatibility and gross agreement must hold.
    if(WC()->cart) { WC()->cart->calculate_totals(); }
    $q=WC()->cart ? t2x_bridge_quote_valid(WC()->cart) : null;
    if(!$q || !empty($q['consumed_order_id'])) {
        t2x_bridge_quote_abort_retry($order);
    }
    $c=$q['claims'];
    $fees=t2x_bridge_quote_cart_fees(WC()->cart,$q);
    $net=0; $tax=0; $count=0;
    foreach($order->get_items('fee') as $fee) {
        if($fee->get_name()!=='Negotiated price') { continue; }
        $n=t2x_bridge_quote_minor($fee->get_total()); $t=t2x_bridge_quote_minor($fee->get_total_tax());
        if($n===null || $t===null) { t2x_bridge_quote_abort_retry($order); }
        $net+=$n; $tax+=$t; $count++;
    }
    $discount=$fees[0] ?? 0;
    $expected_tax=null; $fresh_count=0;
    foreach(WC()->cart->get_fees() as $fresh_fee) {
        if($fresh_fee->name!=='Negotiated price') { continue; }
        $fresh_count++;
        if(t2x_bridge_quote_minor($fresh_fee->total)===t2x_bridge_quote_minor(number_format(-$discount,2,'.',''))) {
            $expected_tax=t2x_bridge_quote_minor($fresh_fee->tax);
        }
    }
    $factor=wc_tax_enabled() && !(WC()->customer && WC()->customer->get_is_vat_exempt()) ? t2x_bridge_quote_vat_factor(wc_get_product($c['product_id'])) : 1.0;
    $gross=t2x_bridge_quote_minor(number_format(-$discount*$factor,2,'.',''));
    if($net+$tax!==$gross || $fees===null || $count!==1 || $fresh_count!==1 || $expected_tax===null || $discount<=0
        || $net!==t2x_bridge_quote_minor(number_format(-$discount,2,'.',''))
        || $tax!==$expected_tax) {
        t2x_bridge_quote_abort_retry($order);
    }
    if($order->get_meta('_t2x_quote_claim')===$c['jti']) {
        if(t2x_bridge_quote_order_retry_valid($order) && t2x_bridge_quote_cart_retry_valid(WC()->cart,$q)) {
            if(WC()->session) { WC()->session->set('t2x_quote_aborted_order',null); }
            return;
        }
        t2x_bridge_quote_abort_retry($order);
    }
    if(!t2x_bridge_claim_nonce('order|quote|'.$c['jti'],null,max(1,$c['exp']-time()+1))) {
        t2x_bridge_quote_abort_retry($order);
    }
    if(WC()->session) { WC()->session->set('t2x_quote_aborted_order',null); }
    // A resumed failed order can carry a different, already recorded quote.
    foreach(array('_t2x_quote_accept_done','_t2x_quote_accept_retry','_t2x_quote_id','_t2x_quote_jti') as $key) { $order->update_meta_data($key,''); }
    $order->update_meta_data('_t2x_quote_accept_payload',$c);
    $order->update_meta_data('_t2x_quote_claim',$c['jti']);
    $order->update_meta_data('_t2x_quote_reservation',array('jti'=>$c['jti'],'exp'=>$c['exp'],'order_id'=>$order->get_id(),'snapshot'=>t2x_bridge_quote_order_snapshot($order),'items_minor'=>t2x_bridge_quote_order_amounts($order),'cart_snapshot'=>t2x_bridge_quote_cart_snapshot(WC()->cart)));
}
add_action('woocommerce_checkout_create_order','t2x_bridge_quote_reserve_order',10,2);

/** Inspect the order itself: session validation may already have cleared the quote. */
function t2x_bridge_quote_order_has_fees( $order ): bool {
    foreach($order->get_items('fee') as $fee) {
        if(in_array($fee->get_name(),array('Negotiated price'),true)) { return true; }
    }
    return false;
}

/** Blocks checkout unsupported: discard any old draft fee without quote work. */
function t2x_bridge_quote_strip_unsupported_fees( $order ): void {
    $removed=false;
    foreach($order->get_items('fee') as $id=>$fee) {
        if($fee->get_name()!=='Negotiated price') { continue; }
        $order->remove_item($id); $removed=true;
    }
    if($removed) { $order->calculate_totals(false); }
}
add_action('woocommerce_store_api_checkout_update_order_from_request','t2x_bridge_quote_strip_unsupported_fees',100,1);
add_action('woocommerce_store_api_checkout_order_processed','t2x_bridge_quote_strip_unsupported_fees',100,1);

/** Order-pay bypasses cart recalculation and quote reservation entirely. */
function t2x_bridge_quote_pay_guard( $order ): void {
    if(t2x_bridge_quote_rest_request()) { t2x_bridge_quote_strip_unsupported_fees($order); return; }
    if((t2x_bridge_quote_order_has_fees($order) || $order->get_meta('_t2x_quote_claim'))
        && (!t2x_bridge_quote_order_retry_valid($order) || !in_array($order->get_status(),array('pending','failed'),true))) {
        // This action is outside pay_action's try/catch; its error notices gate payment.
        wc_add_notice('Checkout has changed. Refresh checkout and try again.','error');
    }
}
add_action('woocommerce_before_pay_action','t2x_bridge_quote_pay_guard',10,1);

/** Save order evidence before the idempotent issuer notification. */
function t2x_bridge_quote_order( $order_id, $posted, $order ): void {
    if(t2x_bridge_quote_rest_request()) { return; }
    if(!$order->get_meta('_t2x_quote_claim')) { return; }
    // Classic checkout receives its database ID after the create-order hook.
    $reservation=$order->get_meta('_t2x_quote_reservation');
    if(is_array($reservation) && empty($reservation['order_id']) && $order->get_id()===(int)$order_id
        && hash_equals($reservation['snapshot'],t2x_bridge_quote_order_snapshot($order))) {
        $reservation['order_id']=(int)$order_id;
        $order->update_meta_data('_t2x_quote_reservation',$reservation); $order->save();
    }
    t2x_bridge_quote_record_acceptance($order);
}

/** The order owns retry data. The issuer must deduplicate by the persisted jti:
 * a crash after remote success but before saving done must be safe to retry. */
function t2x_bridge_quote_record_acceptance($order): void {
    if(t2x_bridge_quote_rest_request()) { return; }
    $c=$order->get_meta('_t2x_quote_accept_payload');
    if(!is_array($c) || !t2x_bridge_quote_lineage_valid($c)) { return; }
    if($order->get_id()<=0 || !is_array($c) || empty($c['jti']) || $order->get_meta('_t2x_quote_claim')!==$c['jti'] || $order->get_meta('_t2x_quote_accept_done')===$c['jti']) { return; }
    global $wpdb;
    $lock='t2x_accept_'.substr(hash('sha256',(string)$order->get_id()),0,48);
    // Queue before acquiring the connection-scoped DB lock: a racing callback or
    // terminated worker must still leave a retry. MySQL releases on disconnect.
    if(!wp_next_scheduled('t2x_quote_accept_retry',array($order->get_id()))) { wp_schedule_single_event(time()+600,'t2x_quote_accept_retry',array($order->get_id())); }
    if((string)$wpdb->get_var($wpdb->prepare('SELECT GET_LOCK(%s, 0)',$lock))!=='1') { return; }
    try {
        $order->read_meta_data(true);
        // Revalidate after locking: another callback may have replaced the quote.
        $c=$order->get_meta('_t2x_quote_accept_payload');
        if(!is_array($c) || !t2x_bridge_quote_lineage_valid($c) || empty($c['jti']) || $order->get_meta('_t2x_quote_claim')!==$c['jti']
            || $order->get_meta('_t2x_quote_accept_done')===$c['jti']) { return; }
        $order->update_meta_data('_t2x_quote_accept_retry',$c['jti']);
        $order->update_meta_data('_t2x_quote_id',$c['qid']); $order->update_meta_data('_t2x_quote_jti',$c['jti']); $order->save();
        $recorded=apply_filters('t2x_quote_accept',array('recorded'=>false),$c,$order->get_id());
        if(!is_array($recorded) || empty($recorded['recorded'])) { t2x_bridge_log('quote_accept_not_recorded'); return; }
        $order->update_meta_data('_t2x_quote_accept_retry','');
        $order->update_meta_data('_t2x_quote_accept_done',$c['jti']); $order->save();
    } finally {
        $wpdb->get_var($wpdb->prepare('SELECT RELEASE_LOCK(%s)',$lock));
    }
}
function t2x_bridge_quote_retry_acceptance($order_id): void {
    if(t2x_bridge_quote_rest_request()) { return; }
    $order=wc_get_order($order_id);
    if(!$order || !$order->get_meta('_t2x_quote_accept_payload')) { return; }
    t2x_bridge_quote_record_acceptance($order);
}
add_action('t2x_quote_accept_retry','t2x_bridge_quote_retry_acceptance',10,1);
add_action('woocommerce_order_status_changed','t2x_bridge_quote_retry_acceptance',10,1);
add_action('woocommerce_before_pay_action','t2x_bridge_quote_record_acceptance',20,1);
add_action('woocommerce_checkout_order_processed','t2x_bridge_quote_order',10,3);
