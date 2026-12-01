<?php
/**
 * Module `assistant`: connects the theme's help panel to an external assistant service, and gives that service a
 * signed, read-only catalogue API.
 *
 * Off by default. With the endpoint or the shared secret empty (or the secret shorter than 32 characters, or the
 * endpoint not https) this module registers nothing: no route, no script, no request. The theme's own rule-based helper
 * (inc/assistant.php + assets/js/theme.js) then answers from the page and the published terms, as it always does.
 *
 * Built on the theme, not beside it:
 *  - The panel, launcher, log and form are the theme's helper (theme2exsel_assistant_panel_html()). assets/assistant.js
 *    takes over that form's submit and sends the question to the service through this site; when the service cannot
 *    answer, the theme's local answer runs as before. On a page whose template has no helper slot the same theme markup
 *    is offered in a <template>.
 *  - Product facts are the theme's own display helpers (titles, GTIN, brand, bullets, spec groups, the uniform price
 *    view), so the service sees what a shopper sees. Without the theme's price helpers a price is "on enquiry".
 *
 * Settings: assistant.endpoint = the service's https turn URL, ending in /turn. Its siblings <...>/media (speech to text,
 * only when assistant.voice is on) and <...>/forget (erasure) are derived from it. assistant.secret = one shared secret
 * (at least 32 characters) for both directions below; the two MAC inputs cannot collide (the catalogue base always holds
 * dots, an assertion payload is base64url and never does).
 *
 * Contracts (the assistant service must match these exactly):
 *  - Catalogue request header  X-T2XC-Signature: t=<unix>,n=<nonce 16-64 of [A-Za-z0-9_-]>,s=<hex HMAC-SHA256>
 *    over "<t>.<n>.<METHOD>.<path?query>", where path?query is the request target exactly as sent (REQUEST_URI),
 *    e.g. "/wp-json/t2xc-catalogue/v1/search?q=usb%20hub&limit=20". |now - t| <= 300 s; a nonce is accepted once.
 *    Parameters are read from the signed query string only; a catalogue request with a body is refused (400). Every
 *    other failure is the same 401. 120 calls a minute per IP.
 *      GET /t2xc-catalogue/v1/search?q=<1-200 chars>[&cat=<term id>][&limit=1-100]
 *      GET /t2xc-catalogue/v1/export[?page=N][&per_page=1-200]
 *      GET /t2xc-catalogue/v1/live?ids=<1-20 comma-separated ids>  (guest view: price as the page shows it, stock band,
 *          minimum order; never a count, a cost or a supplier)
 *    Only published, unprotected products that are not hidden from the catalogue are returned. A price band leaves only
 *    when the product page shows a guest its price.
 *  - Turn forwarding  POST <endpoint> with X-T2XC-Assertion: v1.<P>.<hex HMAC-SHA256(secret, P)>, P = base64url (no
 *    padding) of JSON {"sid","consent":"functional"|"essential","signed_in":bool,"exp":<now+60>,"nonce":<32 hex>}.
 *    sid is derived from the visitor's session cookie (HMAC), never the cookie itself. The body is the browser's JSON
 *    object (at most 64 KB) unchanged: {message, event_id, tab_id, [action], [last_seen_seq], [has_image, image]}.
 *    Answer: {answer, citations[], result_set{query, items[{product_id, rank}]}, route{kind}, seq, ui_actions[],
 *    session_reset}; ui_actions understood: add_to_quote {items[{ean,title,qty}]} and contact_form {reason}.
 *  - Erasure  POST <.../forget> body {} with the same assertion. Speech  POST <.../media> {kind:"audio",mime,data_b64}
 *    -> {text}.
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

const THEME2EXSEL_CORE_AS_SKEW            = 300;     // seconds a catalogue signature may be early or late
const THEME2EXSEL_CORE_AS_NONCE_TTL       = 900;     // a claim outlives every signature that can carry its nonce: 2 x 300 s + 300 s
const THEME2EXSEL_CORE_AS_NONCE_PREFIX    = 't2xc_an_';
const THEME2EXSEL_CORE_AS_RATE_PREFIX     = 't2xc_rl_';
const THEME2EXSEL_CORE_AS_GC_ODDS         = 50;      // one claim in 50 also deletes expired claims and counters
const THEME2EXSEL_CORE_AS_GC_BATCH        = 500;     // at most this many rows per clean-up
const THEME2EXSEL_CORE_AS_MIN_SECRET      = 32;
const THEME2EXSEL_CORE_AS_COOKIE          = 't2xc_as';
const THEME2EXSEL_CORE_AS_SESSION_IDLE    = 1800;    // 30 minutes idle
const THEME2EXSEL_CORE_AS_SESSION_MAX     = 86400;   // 24 hours absolute, rotation included
const THEME2EXSEL_CORE_AS_ASSERT_TTL      = 60;
const THEME2EXSEL_CORE_AS_MAX_BODY        = 65536;   // bytes of one turn body
const THEME2EXSEL_CORE_AS_CATALOGUE_1M    = 120;     // signed catalogue calls a minute from one IP
const THEME2EXSEL_CORE_AS_SESSION_10M     = 20;      // session issues per 10 minutes from one IP
const THEME2EXSEL_CORE_AS_TURN_IP_1M      = 30;      // browser calls a minute per IP
const THEME2EXSEL_CORE_AS_TURN_SESSION_1H = 60;      // turns an hour per session
const THEME2EXSEL_CORE_AS_UPSTREAM_SECS   = 25;
const THEME2EXSEL_CORE_AS_LIVE_MAX_IDS    = 20;
const THEME2EXSEL_CORE_AS_CARD_MAX        = 6;
const THEME2EXSEL_CORE_AS_LOW_STOCK       = 10;      // fewer counted units than this (or than the minimum order) is "low"
const THEME2EXSEL_CORE_AS_MEDIA_MAX_BODY  = 2000000; // bytes of one voice note request
const THEME2EXSEL_CORE_AS_MEDIA_MAX_B64   = 1400000; // about 1 MB of audio
const THEME2EXSEL_CORE_AS_MEDIA_IP_1M     = 10;
const THEME2EXSEL_CORE_AS_MEDIA_SESS_1H   = 30;
const THEME2EXSEL_CORE_AS_MEDIA_MIMES     = array( 'audio/webm', 'audio/ogg', 'audio/mp4', 'audio/mpeg', 'audio/wav' );
// Upper bound (exclusive) => label; anything above is '>=1000'.
const THEME2EXSEL_CORE_AS_PRICE_BANDS     = array( 5 => '<5', 10 => '5-10', 25 => '10-25', 50 => '25-50', 100 => '50-100', 250 => '100-250', 1000 => '250-1000' );

/* ------------------------------------------------------------------------------------------------
 * Pure helpers (no WordPress state)
 * --------------------------------------------------------------------------------------------- */

/**
 * What a catalogue caller signs.
 *
 * @param int    $t      Unix time.
 * @param string $n      Nonce.
 * @param string $method HTTP method.
 * @param string $target Request target.
 * @return string
 */
function theme2exsel_core_as_sign_base( $t, $n, $method, $target ) {
	return (int) $t . '.' . $n . '.' . strtoupper( (string) $method ) . '.' . $target;
}

/**
 * {t, n, s} or null when the header is not exactly the documented shape.
 *
 * @param string $header Header value.
 * @return array|null
 */
function theme2exsel_core_as_parse_signature( $header ) {
	$header = (string) $header;
	if ( strlen( $header ) > 200 || ! preg_match( '/^t=(\d{9,11}),n=([A-Za-z0-9_-]{16,64}),s=([a-f0-9]{64})$/D', $header, $m ) ) {
		return null;
	}
	return array(
		't' => (int) $m[1],
		'n' => $m[2],
		's' => $m[3],
	);
}

/**
 * '' when a catalogue request is genuine, otherwise the reason (for the log only; the caller always gets the same 401).
 * The nonce is claimed last, so a forged or stale request can never use up a genuine caller's nonce.
 *
 * @param string   $header      Signature header.
 * @param string   $secret      Shared secret.
 * @param string   $method      HTTP method.
 * @param string   $target      Request target.
 * @param int      $now         Unix time.
 * @param callable $claim_nonce fn(string $nonce): bool, true the first time a nonce is seen.
 * @return string
 */
function theme2exsel_core_as_signature_problem( $header, $secret, $method, $target, $now, callable $claim_nonce ) {
	if ( strlen( (string) $secret ) < THEME2EXSEL_CORE_AS_MIN_SECRET ) {
		return 'not_configured';
	}
	$sig = theme2exsel_core_as_parse_signature( $header );
	if ( null === $sig ) {
		return 'malformed';
	}
	if ( abs( (int) $now - $sig['t'] ) > THEME2EXSEL_CORE_AS_SKEW ) {
		return 'expired';
	}
	$want = hash_hmac( 'sha256', theme2exsel_core_as_sign_base( $sig['t'], $sig['n'], $method, $target ), (string) $secret );
	if ( ! hash_equals( $want, $sig['s'] ) ) {
		return 'bad_signature';
	}
	if ( ! $claim_nonce( $sig['n'] ) ) {
		return 'replayed';
	}
	return '';
}

/**
 * Base64url without padding.
 *
 * @param string $raw Bytes.
 * @return string
 */
function theme2exsel_core_as_b64url( $raw ) {
	return theme2exsel_core_b64url_encode( (string) $raw );
}

/**
 * The X-T2XC-Assertion header value.
 *
 * @param string $secret    Shared secret.
 * @param string $sid       Public session id.
 * @param string $consent   functional|essential.
 * @param bool   $signed_in Visitor is signed in.
 * @param int    $now       Unix time.
 * @param string $nonce     32 hex.
 * @return string
 */
function theme2exsel_core_as_assertion( $secret, $sid, $consent, $signed_in, $now, $nonce ) {
	$claims  = array(
		'sid'       => (string) $sid,
		'consent'   => 'functional' === $consent ? 'functional' : 'essential',
		'signed_in' => (bool) $signed_in,
		'exp'       => (int) $now + THEME2EXSEL_CORE_AS_ASSERT_TTL,
		'nonce'     => (string) $nonce,
	);
	$payload = theme2exsel_core_as_b64url( (string) wp_json_encode( $claims, JSON_UNESCAPED_SLASHES ) );
	return 'v1.' . $payload . '.' . hash_hmac( 'sha256', $payload, (string) $secret );
}

/**
 * A price as a band label, or null.
 *
 * @param mixed $price Price.
 * @return string|null
 */
function theme2exsel_core_as_price_band( $price ) {
	if ( ! is_numeric( $price ) || (float) $price <= 0 ) {
		return null;
	}
	foreach ( THEME2EXSEL_CORE_AS_PRICE_BANDS as $below => $label ) {
		if ( (float) $price < $below ) {
			return $label;
		}
	}
	return '>=1000';
}

/**
 * setcookie() options for the session cookie: never readable by page scripts, https only, not sent cross-site.
 *
 * @param int    $expires Expiry.
 * @param string $path    Cookie path.
 * @return array
 */
function theme2exsel_core_as_cookie_options( $expires, $path ) {
	return array(
		'expires'  => (int) $expires,
		'path'     => '' !== (string) $path ? (string) $path : '/',
		'secure'   => true,
		'httponly' => true,
		'samesite' => 'Lax',
	);
}

/**
 * A session id from the cookie must be 64 hex characters (32 random bytes).
 *
 * @param string $raw Cookie value.
 * @return bool
 */
function theme2exsel_core_as_session_id_ok( $raw ) {
	return (bool) preg_match( '/^[a-f0-9]{64}$/D', (string) $raw );
}

/**
 * Storage key of a session: the cookie value itself is never stored.
 *
 * @param string $raw  Cookie value.
 * @param string $salt Salt.
 * @return string
 */
function theme2exsel_core_as_session_key( $raw, $salt ) {
	return substr( hash_hmac( 'sha256', 'key|' . $raw, $salt ), 0, 40 );
}

/**
 * The id the service sees: derived from the cookie, cannot be turned back into it.
 *
 * @param string $raw  Cookie value.
 * @param string $salt Salt.
 * @return string
 */
function theme2exsel_core_as_public_sid( $raw, $salt ) {
	return substr( hash_hmac( 'sha256', 'sid|' . $raw, $salt ), 0, 32 );
}

/**
 * '' when the stored session is live, otherwise why not (idle 30 min, absolute 24 h).
 *
 * @param mixed $rec Stored record.
 * @param int   $now Unix time.
 * @return string
 */
function theme2exsel_core_as_session_problem( $rec, $now ) {
	if ( ! is_array( $rec ) || ! isset( $rec['created'], $rec['last'], $rec['csrf'] ) ) {
		return 'no_session';
	}
	if ( $now - (int) $rec['created'] > THEME2EXSEL_CORE_AS_SESSION_MAX ) {
		return 'expired_absolute';
	}
	if ( $now - (int) $rec['last'] > THEME2EXSEL_CORE_AS_SESSION_IDLE ) {
		return 'expired_idle';
	}
	return '';
}

/**
 * The hourly per-session counter's subject: the session's rate-limit id, which a rotation copies to the new session, so
 * a new cookie never brings a new allowance.
 *
 * @param array  $rec  Session record.
 * @param string $skey Storage key.
 * @return string
 */
function theme2exsel_core_as_rl_subject( array $rec, $skey ) {
	$rl = (string) ( $rec['rl'] ?? '' );
	return preg_match( '/^[a-f0-9]{32}$/D', $rl ) ? $rl : substr( (string) $skey, 0, 20 );
}

/**
 * A POST from a browser must come from this site's own origin (no Origin header: not a browser, cookie rules apply).
 *
 * @param string $origin Origin header.
 * @param string $home   home_url().
 * @return bool
 */
function theme2exsel_core_as_origin_ok( $origin, $home ) {
	if ( '' === (string) $origin ) {
		return true;
	}
	$o = wp_parse_url( strtolower( (string) $origin ) );
	$h = wp_parse_url( strtolower( (string) $home ) );
	if ( ! is_array( $o ) || ! is_array( $h ) || empty( $o['host'] ) || empty( $h['host'] ) ) {
		return false;
	}
	$port = static function ( array $u ) {
		return (int) ( $u['port'] ?? ( 'https' === ( $u['scheme'] ?? '' ) ? 443 : 80 ) );
	};
	return ( $o['scheme'] ?? '' ) === ( $h['scheme'] ?? '' ) && $o['host'] === $h['host'] && $port( $o ) === $port( $h );
}

/**
 * '' when a body is a JSON object within the size cap.
 *
 * @param string $raw Body.
 * @return string
 */
function theme2exsel_core_as_body_problem( $raw ) {
	$raw = (string) $raw;
	if ( '' === $raw ) {
		return 'empty';
	}
	if ( strlen( $raw ) > THEME2EXSEL_CORE_AS_MAX_BODY ) {
		return 'too_large';
	}
	return json_decode( $raw ) instanceof stdClass ? '' : 'not_json_object';
}

/**
 * The endpoint must be https with a host.
 *
 * @param string $url URL.
 * @return bool
 */
function theme2exsel_core_as_upstream_ok( $url ) {
	return 'https' === strtolower( (string) wp_parse_url( (string) $url, PHP_URL_SCHEME ) ) && '' !== (string) wp_parse_url( (string) $url, PHP_URL_HOST );
}

/**
 * The service's URL beside its turn URL (".../turn" -> ".../forget"); '' when the endpoint is not that shape.
 *
 * @param string $turn_url Endpoint.
 * @param string $leaf     Sibling name.
 * @return string
 */
function theme2exsel_core_as_sibling_url( $turn_url, $leaf ) {
	$p = wp_parse_url( (string) $turn_url );
	if ( ! is_array( $p ) || 'https' !== strtolower( (string) ( $p['scheme'] ?? '' ) ) || empty( $p['host'] ) || ! preg_match( '#^(.*)/turn$#D', (string) ( $p['path'] ?? '' ), $m ) ) {
		return '';
	}
	return 'https://' . $p['host'] . ( isset( $p['port'] ) ? ':' . $p['port'] : '' ) . $m[1] . '/' . $leaf;
}

/**
 * The ids of a request: 1-$max distinct positive integers, in the caller's order; null when the list is not that.
 *
 * @param string $raw Comma-separated ids.
 * @param int    $max Max count.
 * @return int[]|null
 */
function theme2exsel_core_as_ids( $raw, $max ) {
	$raw = (string) $raw;
	if ( '' === $raw || strlen( $raw ) > 400 || ! preg_match( '/^\d{1,12}(,\d{1,12})*$/D', $raw ) ) {
		return null;
	}
	$ids = array_values( array_unique( array_map( 'intval', explode( ',', $raw ) ) ) );
	if ( in_array( 0, $ids, true ) || count( $ids ) > $max ) {
		return null;
	}
	return $ids;
}

/**
 * Stock as a band, never a count: none (cannot ship), low (under the low line or under the minimum order) or ok.
 *
 * @param bool     $in_stock      In stock.
 * @param bool     $manages_stock Stock counted.
 * @param int|null $qty           Count.
 * @param int      $moq           Minimum order.
 * @return string
 */
function theme2exsel_core_as_qty_band( $in_stock, $manages_stock, $qty, $moq ) {
	if ( ! $in_stock ) {
		return 'none';
	}
	if ( ! $manages_stock || null === $qty ) {
		return 'ok'; // In stock and not counted: the store sells it without a count.
	}
	if ( $qty <= 0 ) {
		return 'none';
	}
	return $qty < max( THEME2EXSEL_CORE_AS_LOW_STOCK, (int) $moq ) ? 'low' : 'ok';
}

/**
 * Plain one-line text of at most $max characters ('' when not valid UTF-8).
 *
 * @param string $raw Text.
 * @param int    $max Characters.
 * @return string
 */
function theme2exsel_core_as_text( $raw, $max ) {
	$text = trim( (string) preg_replace( '/\s+/u', ' ', html_entity_decode( wp_strip_all_tags( (string) $raw ), ENT_QUOTES, 'UTF-8' ) ) );
	return 1 === preg_match( '/^.{0,' . max( 0, (int) $max ) . '}/us', $text, $m ) ? $m[0] : '';
}

/**
 * A voice-note body as the service takes it. Returns [problem, body]: problem '' and the JSON to forward, or the
 * refusal (empty, too_large, not_json_object, bad_kind, bad_mime, bad_data) and ''.
 *
 * @param string $raw Request body.
 * @return array
 */
function theme2exsel_core_as_media_body( $raw ) {
	$raw = (string) $raw;
	if ( '' === $raw ) {
		return array( 'empty', '' );
	}
	if ( strlen( $raw ) > THEME2EXSEL_CORE_AS_MEDIA_MAX_BODY ) {
		return array( 'too_large', '' );
	}
	$d = json_decode( $raw, true );
	if ( ! is_array( $d ) || ( array() !== $d && array_keys( $d ) === range( 0, count( $d ) - 1 ) ) ) {
		return array( 'not_json_object', '' );
	}
	$keys = array_map( 'strval', array_keys( $d ) );
	sort( $keys );
	if ( array( 'data_b64', 'kind', 'mime' ) !== $keys || 'audio' !== $d['kind'] ) {
		return array( 'bad_kind', '' );
	}
	$mime = is_string( $d['mime'] ) ? strtolower( trim( explode( ';', $d['mime'] )[0] ) ) : '';
	if ( ! in_array( $mime, THEME2EXSEL_CORE_AS_MEDIA_MIMES, true ) ) {
		return array( 'bad_mime', '' );
	}
	$b64  = is_string( $d['data_b64'] ) ? $d['data_b64'] : '';
	$core = rtrim( $b64, '=' );
	$len  = strlen( $b64 );
	if ( $len < 1 || $len > THEME2EXSEL_CORE_AS_MEDIA_MAX_B64 || 0 !== $len % 4 || $len - strlen( $core ) > 2 || '' === $core
		|| strlen( $core ) !== strspn( $core, 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/' ) ) {
		return array( 'bad_data', '' );
	}
	return array(
		'',
		(string) wp_json_encode(
			array(
				'kind'     => 'audio',
				'mime'     => $mime,
				'data_b64' => $b64,
			)
		),
	);
}

/* ------------------------------------------------------------------------------------------------
 * Configuration
 * --------------------------------------------------------------------------------------------- */

/**
 * The service's turn URL ('' unless https).
 *
 * @return string
 */
function theme2exsel_core_as_endpoint() {
	$url = trim( (string) theme2exsel_core_get( 'assistant', 'endpoint', '' ) );
	return theme2exsel_core_as_upstream_ok( $url ) ? $url : '';
}

/**
 * The shared secret ('' when shorter than 32 characters).
 *
 * @return string
 */
function theme2exsel_core_as_secret() {
	$secret = (string) theme2exsel_core_get( 'assistant', 'secret', '' );
	return strlen( $secret ) >= THEME2EXSEL_CORE_AS_MIN_SECRET ? $secret : '';
}

/**
 * Both settings are usable. Otherwise the module does nothing.
 *
 * @return bool
 */
function theme2exsel_core_as_ready() {
	return '' !== theme2exsel_core_as_endpoint() && '' !== theme2exsel_core_as_secret();
}

/**
 * Voice input switched on.
 *
 * @return bool
 */
function theme2exsel_core_as_voice() {
	return (bool) theme2exsel_core_get( 'assistant', 'voice', false );
}

/**
 * Per-site salt for session keys.
 *
 * @return string
 */
function theme2exsel_core_as_salt() {
	return wp_salt( 'secure_auth' ) . '|t2xc-assistant';
}

/**
 * The visitor's IP for rate limits (REMOTE_ADDR; behind a proxy, filter theme2exsel_core_client_ip).
 *
 * @return string
 */
function theme2exsel_core_as_ip() {
	$ip = isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REMOTE_ADDR'] ) ) : '';
	$ip = (string) apply_filters( 'theme2exsel_core_client_ip', $ip );
	return false !== filter_var( $ip, FILTER_VALIDATE_IP ) ? $ip : '0.0.0.0';
}

/**
 * Consent as the service sees it: 'functional' only after the visitor accepted all cookies.
 *
 * @return string
 */
function theme2exsel_core_as_consent() {
	$allowed = theme2exsel_core_enabled( 'consent' ) && function_exists( 'theme2exsel_core_consent_level' ) && 'all' === theme2exsel_core_consent_level();
	return (bool) apply_filters( 'theme2exsel_core_assistant_memory_allowed', $allowed ) ? 'functional' : 'essential';
}

/* ------------------------------------------------------------------------------------------------
 * Storage: rate counters and single-use nonces (one SQL statement each, bounded clean-up)
 * --------------------------------------------------------------------------------------------- */

/**
 * Count one request in a fixed window; returns the count (null when the counter is unavailable: fail closed).
 * A security module may supply its own counter through the theme2exsel_core_rate_bump filter.
 *
 * @param string $bucket  Bucket.
 * @param int    $window  Seconds.
 * @param string $subject Subject ('' = the visitor's IP).
 * @return int|null
 */
function theme2exsel_core_as_bump( $bucket, $window, $subject ) {
	$subject = '' !== (string) $subject ? (string) $subject : theme2exsel_core_as_ip();
	$count   = apply_filters( 'theme2exsel_core_rate_bump', null, $bucket, $window, $subject );
	if ( null !== $count ) {
		return (int) $count;
	}
	$now  = time();
	$end  = ( (int) floor( $now / $window ) + 1 ) * $window;
	$hash = substr( hash( 'sha256', $bucket . '|' . $subject ), 0, 32 );
	if ( wp_using_ext_object_cache() ) {
		$key = $bucket . '_' . $end . '_' . $hash;
		wp_cache_add( $key, 0, 't2xc_rl', $window );
		$n = wp_cache_incr( $key, 1, 't2xc_rl' );
		return false === $n ? null : (int) $n;
	}
	global $wpdb;
	// Expiry first and fixed width, so expired counters sort below the current time and the clean-up is one range delete.
	$name = THEME2EXSEL_CORE_AS_RATE_PREFIX . sprintf( '%010d', $end ) . '_' . $hash;
	$ok   = $wpdb->query( $wpdb->prepare( "INSERT INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, '1', 'no') ON DUPLICATE KEY UPDATE option_value = option_value + 1", $name ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- atomic counter.
	if ( false === $ok ) {
		return null;
	}
	$n = $wpdb->get_var( $wpdb->prepare( "SELECT option_value FROM {$wpdb->options} WHERE option_name = %s", $name ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- read back the counter just written.
	if ( 1 === random_int( 1, THEME2EXSEL_CORE_AS_GC_ODDS ) ) {
		$wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND option_name < %s LIMIT %d", $wpdb->esc_like( THEME2EXSEL_CORE_AS_RATE_PREFIX ) . '%', THEME2EXSEL_CORE_AS_RATE_PREFIX . sprintf( '%010d', $now ), THEME2EXSEL_CORE_AS_GC_BATCH ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- bounded clean-up.
	}
	return null === $n ? null : (int) $n;
}

/**
 * True for exactly one caller of a nonce while its claim lives; false for a replay and for any storage failure (fail
 * closed). With a persistent object cache, wp_cache_add() (an atomic add). Otherwise one INSERT IGNORE on the options
 * table's unique option_name, decided by its affected-row count. add_option() is not used: its INSERT ... ON DUPLICATE
 * KEY UPDATE reports success to the second of two racing requests too.
 *
 * @param string   $nonce Nonce.
 * @param int|null $now   Unix time.
 * @return bool
 */
function theme2exsel_core_as_claim_nonce( $nonce, $now = null ) {
	$now = null === $now ? time() : (int) $now;
	$key = THEME2EXSEL_CORE_AS_NONCE_PREFIX . substr( hash( 'sha256', (string) $nonce ), 0, 32 );
	if ( wp_using_ext_object_cache() ) {
		return true === wp_cache_add( $key, $now + THEME2EXSEL_CORE_AS_NONCE_TTL, 't2xc_an', THEME2EXSEL_CORE_AS_NONCE_TTL );
	}
	global $wpdb;
	$won = $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", $key, sprintf( '%010d', $now + THEME2EXSEL_CORE_AS_NONCE_TTL ) ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- atomic claim.
	if ( 1 !== $won ) {
		return false;
	}
	if ( 1 === random_int( 1, THEME2EXSEL_CORE_AS_GC_ODDS ) ) {
		$wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND option_value < %s LIMIT %d", $wpdb->esc_like( THEME2EXSEL_CORE_AS_NONCE_PREFIX ) . '%', sprintf( '%010d', $now ), THEME2EXSEL_CORE_AS_GC_BATCH ) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- bounded clean-up.
	}
	return true;
}

/* ------------------------------------------------------------------------------------------------
 * Responses
 * --------------------------------------------------------------------------------------------- */

/**
 * Never cached: by the browser, a proxy, or a page cache that listens for it.
 */
function theme2exsel_core_as_nocache() {
	nocache_headers();
	do_action( 'litespeed_control_set_nocache', 'assistant: signed or per-session response' ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed Cache's own hook.
}

/**
 * A no-store REST response.
 *
 * @param mixed $body   Body.
 * @param int   $status Status.
 * @return WP_REST_Response
 */
function theme2exsel_core_as_response( $body, $status = 200 ) {
	$r = new WP_REST_Response( $body, (int) $status );
	$r->header( 'Cache-Control', 'no-store, private' );
	return $r;
}

/**
 * A REST error.
 *
 * @param string $code    Code.
 * @param string $message Message for the visitor.
 * @param int    $status  Status.
 * @return WP_Error
 */
function theme2exsel_core_as_error( $code, $message, $status ) {
	return new WP_Error( $code, $message, array( 'status' => (int) $status ) );
}

/**
 * Refusals are announced to a security module, never with request content.
 *
 * @param string $why Reason.
 */
function theme2exsel_core_as_log( $why ) {
	do_action( 'theme2exsel_core_security_event', 'assistant:' . $why );
}

/**
 * null when the request may go on, else the refusal: 429 over the limit, 503 when the counter is unavailable.
 *
 * @param string $bucket  Bucket.
 * @param int    $window  Seconds.
 * @param int    $limit   Limit.
 * @param string $subject Subject ('' = IP).
 * @param string $message Message.
 * @return WP_Error|null
 */
function theme2exsel_core_as_rate_refusal( $bucket, $window, $limit, $subject, $message ) {
	$count = theme2exsel_core_as_bump( $bucket, $window, $subject );
	if ( null === $count ) {
		return theme2exsel_core_as_error( 't2xc_rate_unavailable', __( 'The assistant is not available just now.', 'theme2exsel-core' ), 503 );
	}
	if ( $count > $limit ) {
		theme2exsel_core_as_log( $bucket );
		return theme2exsel_core_as_error( 't2xc_rate', $message, 429 );
	}
	return null;
}

/**
 * Run a permission check once per request object. After a successful dispatch WordPress calls the route's
 * permission_callback again to build the Allow header; the checks below claim nonces and count requests, so a second
 * run would log a false replay and count every call twice. A real replay is a new HTTP request, hence a new object.
 *
 * @param WP_REST_Request $request Request.
 * @param string          $kind    catalogue|session|gate.
 * @return true|WP_Error|array
 */
function theme2exsel_core_as_once( $request, $kind ) {
	static $answers = null;
	if ( null === $answers ) {
		$answers = new WeakMap();
	}
	if ( ! is_object( $request ) ) {
		return theme2exsel_core_as_error( 't2xc_bad_request', __( 'Bad request.', 'theme2exsel-core' ), 400 );
	}
	if ( ! isset( $answers[ $request ] ) ) {
		$answers[ $request ] = array();
	}
	if ( ! array_key_exists( $kind, $answers[ $request ] ) ) {
		$all            = $answers[ $request ];
		$all[ $kind ]   = 'catalogue' === $kind ? theme2exsel_core_as_catalogue_check( $request ) : ( 'session' === $kind ? theme2exsel_core_as_browser_checks( $request, 't2xcs10m', 10 * MINUTE_IN_SECONDS, THEME2EXSEL_CORE_AS_SESSION_10M ) : theme2exsel_core_as_session_gate( $request ) );
		$answers[ $request ] = $all;
	}
	return $answers[ $request ][ $kind ];
}

/* ------------------------------------------------------------------------------------------------
 * 1. Catalogue (signed, read-only)
 * --------------------------------------------------------------------------------------------- */

/**
 * The signed-catalogue check: rate limit, no body, signature, nonce.
 *
 * @param WP_REST_Request $request Request.
 * @return true|WP_Error
 */
function theme2exsel_core_as_catalogue_check( $request ) {
	theme2exsel_core_as_nocache();
	$rate = theme2exsel_core_as_rate_refusal( 't2xcc1m', MINUTE_IN_SECONDS, THEME2EXSEL_CORE_AS_CATALOGUE_1M, '', __( 'Too many requests.', 'theme2exsel-core' ) );
	if ( null !== $rate ) {
		return $rate;
	}
	// WordPress gives JSON and body parameters precedence over the query string, and only the query string is signed:
	// a body is refused before the signature check, so it can neither change a signed request nor use up its nonce.
	if ( '' !== (string) $request->get_body() || array() !== (array) $request->get_json_params() || array() !== (array) $request->get_body_params() ) {
		theme2exsel_core_as_log( 'catalogue_body' );
		return theme2exsel_core_as_error( 't2xc_body', __( 'Catalogue requests take signed query parameters only.', 'theme2exsel-core' ), 400 );
	}
	$why = theme2exsel_core_as_signature_problem(
		(string) $request->get_header( 'x-t2xc-signature' ),
		theme2exsel_core_as_secret(),
		(string) $request->get_method(),
		isset( $_SERVER['REQUEST_URI'] ) ? (string) $_SERVER['REQUEST_URI'] : '', // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- compared byte for byte with the signed target, never output.
		time(),
		'theme2exsel_core_as_claim_nonce'
	);
	if ( '' !== $why ) {
		theme2exsel_core_as_log( 'catalogue_' . $why );
		return theme2exsel_core_as_error( 't2xc_unauthorized', __( 'Unauthorized.', 'theme2exsel-core' ), 401 );
	}
	return true;
}

/**
 * permission_callback of the catalogue routes.
 *
 * @param WP_REST_Request $request Request.
 * @return true|WP_Error
 */
function theme2exsel_core_as_catalogue_permission( $request ) {
	return theme2exsel_core_as_once( $request, 'catalogue' );
}

/**
 * One signed query parameter as a string ('' when absent or not a scalar).
 *
 * @param WP_REST_Request $request Request.
 * @param string          $key     Key.
 * @return string
 */
function theme2exsel_core_as_qparam( $request, $key ) {
	$query = (array) $request->get_query_params(); // The signed query string only, never JSON or body parameters.
	return isset( $query[ $key ] ) && is_scalar( $query[ $key ] ) ? (string) $query[ $key ] : '';
}

/**
 * A published product that is not password-protected and not hidden from the catalogue, or null.
 *
 * @param int $id Product ID.
 * @return WC_Product|null
 */
function theme2exsel_core_as_public_product( $id ) {
	$id   = (int) $id;
	$p    = $id > 0 ? wc_get_product( $id ) : false;
	$post = $p ? get_post( $id ) : null;
	if ( ! $p || ! $post || 'publish' !== $p->get_status() || '' !== (string) $post->post_password || 'hidden' === $p->get_catalog_visibility() ) {
		return null;
	}
	return (bool) apply_filters( 'theme2exsel_core_assistant_public_product', true, $p ) ? $p : null;
}

/**
 * Warm everything a page of products reads, in a fixed number of queries whatever the page size.
 *
 * @param int[] $ids Product IDs.
 */
function theme2exsel_core_as_prime( array $ids ) {
	if ( ! $ids ) {
		return;
	}
	_prime_post_caches( $ids, true, true );
	update_object_term_cache( $ids, 'product' );
	update_meta_cache( 'post', $ids );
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

/**
 * The storefront title.
 *
 * @param WC_Product $p Product.
 * @return string
 */
function theme2exsel_core_as_title( $p ) {
	return theme2exsel_core_as_text( function_exists( 'theme2exsel_product_title' ) ? theme2exsel_product_title( $p ) : $p->get_name(), 200 );
}

/**
 * GTIN: the theme's verified code, else WooCommerce's own field when it is 8-14 digits.
 *
 * @param WC_Product $p Product.
 * @return string
 */
function theme2exsel_core_as_gtin( $p ) {
	if ( function_exists( 'theme2exsel_product_gtin' ) ) {
		return (string) theme2exsel_product_gtin( $p );
	}
	$raw = method_exists( $p, 'get_global_unique_id' ) ? trim( (string) $p->get_global_unique_id() ) : '';
	return preg_match( '/^\d{8,14}$/D', $raw ) ? $raw : '';
}

/**
 * Brand name.
 *
 * @param WC_Product $p Product.
 * @return string
 */
function theme2exsel_core_as_brand( $p ) {
	if ( function_exists( 'theme2exsel_product_brand' ) ) {
		return (string) theme2exsel_product_brand( $p );
	}
	if ( taxonomy_exists( 'product_brand' ) ) {
		$names = wc_get_product_terms( $p->get_id(), 'product_brand', array( 'fields' => 'names' ) );
		if ( $names ) {
			return theme2exsel_core_as_text( (string) $names[0], 120 );
		}
	}
	return '';
}

/**
 * Root-to-leaf department path of the product's first department.
 *
 * @param int $id Product ID.
 * @return array[] id, name
 */
function theme2exsel_core_as_category_path( $id ) {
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
		$label = function_exists( 'theme2exsel_term_label' ) ? (string) theme2exsel_term_label( $t ) : html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' );
		if ( '' !== $label ) {
			$out[] = array(
				'id'   => $c,
				'name' => $label,
			);
		}
	}
	return $out;
}

/**
 * Specifications as the product page shows them (the theme's spec groups, else the visible attributes).
 *
 * @param WC_Product $p Product.
 * @return array[]
 */
function theme2exsel_core_as_specs( $p ) {
	if ( function_exists( 'theme2exsel_pdp_spec_groups' ) ) {
		return array_values( (array) theme2exsel_pdp_spec_groups( $p ) );
	}
	$specs = array();
	foreach ( $p->get_attributes() as $attr ) {
		if ( ! $attr instanceof WC_Product_Attribute || ! $attr->get_visible() ) {
			continue;
		}
		$value = $p->get_attribute( $attr->get_name() );
		if ( '' !== trim( (string) $value ) ) {
			$specs[] = array(
				'name'  => wc_attribute_label( $attr->get_name(), $p ),
				'value' => theme2exsel_core_as_text( $value, 300 ),
			);
		}
	}
	return $specs ? array(
		array(
			'group' => __( 'Product details', 'theme2exsel-core' ),
			'specs' => $specs,
		),
	) : array();
}

/**
 * The minimum order the store enforces (1 when none).
 *
 * @param WC_Product $p Product.
 * @return int
 */
function theme2exsel_core_as_moq( $p ) {
	$moq = function_exists( 'theme2exsel_catv2_min_order' ) ? (int) theme2exsel_catv2_min_order( $p ) : 0;
	return max( 1, (int) apply_filters( 'theme2exsel_core_min_order', $moq, $p ) );
}

/**
 * The price a shopper sees, from the theme's uniform price view and its rendered line. Null means "Price on enquiry",
 * as the page shows it. Without the theme's price helpers the price cannot be confirmed, so it is null: never a raw
 * WooCommerce figure.
 *
 * @param WC_Product $p Product.
 * @return array|null amount, currency, incl_vat, label
 */
function theme2exsel_core_as_price_display( $p ) {
	if ( ! function_exists( 'theme2exsel_product_has_price' ) || ! function_exists( 'theme2exsel_price_view' ) || ! theme2exsel_product_has_price( $p, 'buybox' ) ) {
		return null;
	}
	$view = theme2exsel_price_view( $p, 'buybox' );
	if ( ! is_array( $view ) || 'price' !== ( $view['state'] ?? '' ) ) {
		return null;
	}
	$incl   = 'all_inclusive' === ( $view['presentation'] ?? '' );
	$amount = array_values( (array) ( $incl ? ( $view['gross'] ?? array() ) : ( $view['net'] ?? array() ) ) )[0] ?? null;
	if ( ! is_numeric( $amount ) || (float) $amount <= 0 ) {
		return null;
	}
	$label = function_exists( 'theme2exsel_price_view_html' ) ? theme2exsel_core_as_text( theme2exsel_price_view_html( $view, 'buybox' ), 120 ) : '';
	return array(
		'amount'   => (string) $amount,
		'currency' => (string) ( $view['currency'] ?? '' ),
		'incl_vat' => $incl,
		'label'    => $label,
	);
}

/**
 * The live facts of one product as its page shows them to the current viewer. Nothing else leaves: no count, no cost,
 * no supplier.
 *
 * @param WC_Product $p   Product.
 * @param int        $now Unix time.
 * @return array
 */
function theme2exsel_core_as_live_facts( $p, $now ) {
	$display = theme2exsel_core_as_price_display( $p );
	$moq     = theme2exsel_core_as_moq( $p );
	$status  = (string) $p->get_stock_status();
	$counted = (bool) $p->managing_stock();
	return array(
		'id'                => (int) $p->get_id(),
		'purchasable'       => (bool) $p->is_purchasable() && null !== $display && 'outofstock' !== $status,
		'price_display'     => $display,
		'price_on_enquiry'  => null === $display,
		'stock_status'      => in_array( $status, array( 'instock', 'outofstock', 'onbackorder' ), true ) ? $status : 'outofstock',
		'in_stock_qty_band' => theme2exsel_core_as_qty_band( (bool) $p->is_in_stock(), $counted, $counted ? $p->get_stock_quantity() : null, $moq ),
		'moq'               => $moq,
		'checked_at'        => gmdate( 'Y-m-d\TH:i:s\Z', (int) $now ),
	);
}

/**
 * A thumbnail URL ('' when none).
 *
 * @param WC_Product $p    Product.
 * @param string     $size Image size.
 * @return string
 */
function theme2exsel_core_as_image( $p, $size = 'woocommerce_thumbnail' ) {
	$url = $p->get_image_id() ? wp_get_attachment_image_url( (int) $p->get_image_id(), $size ) : '';
	return is_string( $url ) ? $url : '';
}

/**
 * GET /t2xc-catalogue/v1/search?q=..[&cat=..][&limit=..]
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response|WP_Error
 */
function theme2exsel_core_as_search( $request ) {
	$q     = trim( theme2exsel_core_as_qparam( $request, 'q' ) );
	$cat   = max( 0, (int) theme2exsel_core_as_qparam( $request, 'cat' ) );
	$limit = (int) theme2exsel_core_as_qparam( $request, 'limit' );
	$limit = $limit > 0 ? min( 100, $limit ) : 20;
	if ( '' === $q || strlen( $q ) > 200 ) {
		return theme2exsel_core_as_error( 't2xc_bad_query', __( 'q is required (1-200 characters).', 'theme2exsel-core' ), 400 );
	}
	$res = function_exists( 'theme2exsel_search_run' ) ? theme2exsel_search_run( $q, $cat, $limit * 2 ) : null;
	if ( is_array( $res ) ) {
		$ids = array_map( 'intval', (array) ( $res['ids'] ?? array() ) );
	} else {
		// No theme search index: WordPress's own product search.
		$args = array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			's'              => $q,
			'posts_per_page' => $limit * 2,
			'fields'         => 'ids',
			'no_found_rows'  => true,
		);
		if ( $cat ) {
			$args['tax_query'] = array( array( 'taxonomy' => 'product_cat', 'terms' => $cat ) ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
		}
		$ids = array_map( 'intval', (array) get_posts( $args ) );
		$res = array();
	}
	theme2exsel_core_as_prime( $ids );
	$items = array();
	foreach ( $ids as $id ) {
		$p = theme2exsel_core_as_public_product( $id );
		if ( null === $p ) {
			continue;
		}
		$items[] = array(
			'id'           => $id,
			'rank'         => count( $items ) + 1,
			'title'        => theme2exsel_core_as_title( $p ),
			'sku'          => (string) $p->get_sku(),
			'gtin'         => theme2exsel_core_as_gtin( $p ),
			'brand'        => theme2exsel_core_as_brand( $p ),
			'category_ids' => array_values( array_map( 'intval', $p->get_category_ids() ) ),
			'permalink'    => (string) get_permalink( $id ),
			'image'        => theme2exsel_core_as_image( $p ),
		);
		if ( count( $items ) >= $limit ) {
			break;
		}
	}
	return theme2exsel_core_as_response(
		array(
			'query'     => $q,
			'cat'       => $cat,
			'corrected' => (bool) ( $res['corrected'] ?? false ),
			'terms'     => array_values( (array) ( $res['terms'] ?? array() ) ),
			'ids'       => array_column( $items, 'id' ),
			'items'     => $items,
		)
	);
}

/**
 * GET /t2xc-catalogue/v1/export[?page=N][&per_page=1-200]: the public catalogue, page by page, oldest first.
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response
 */
function theme2exsel_core_as_export( $request ) {
	$per  = (int) theme2exsel_core_as_qparam( $request, 'per_page' );
	$per  = $per > 0 ? min( 200, $per ) : 100;
	$page = max( 1, (int) theme2exsel_core_as_qparam( $request, 'page' ) );
	$q    = new WP_Query(
		array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			'has_password'   => false,
			'orderby'        => 'ID',
			'order'          => 'ASC',
			'posts_per_page' => $per,
			'paged'          => $page,
			'fields'         => 'ids',
		)
	);
	$ids  = array_map( 'intval', (array) $q->posts );
	theme2exsel_core_as_prime( $ids );
	$items    = array();
	$skipped  = 0;
	$currency = function_exists( 'get_woocommerce_currency' ) ? get_woocommerce_currency() : '';
	foreach ( $ids as $id ) {
		$p = theme2exsel_core_as_public_product( $id );
		if ( null === $p ) {
			++$skipped;
			continue;
		}
		$img_ids = function_exists( 'theme2exsel_pdp_images' ) ? array_column( theme2exsel_pdp_images( $p ), 'id' ) : array_merge( array( $p->get_image_id() ), $p->get_gallery_image_ids() );
		$images  = array();
		foreach ( array_unique( array_filter( array_map( 'intval', $img_ids ) ) ) as $aid ) {
			$url = wp_get_attachment_image_url( $aid, 'full' );
			if ( $url ) {
				$images[] = $url;
			}
		}
		$bullets = function_exists( 'theme2exsel_pdp_bullets' ) ? (array) theme2exsel_pdp_bullets( $p ) : array( theme2exsel_core_as_text( $p->get_short_description(), 2000 ) );
		$mod     = $p->get_date_modified();
		// A price band leaves only when the product page shows a guest its price.
		$public  = function_exists( 'theme2exsel_product_has_price' ) && theme2exsel_product_has_price( $p, 'listing' );
		$band    = $public ? theme2exsel_core_as_price_band( $p->get_price() ) : null;
		$items[] = array(
			'id'                => $id,
			'title'             => theme2exsel_core_as_title( $p ),
			'sku'               => (string) $p->get_sku(),
			'gtin'              => theme2exsel_core_as_gtin( $p ),
			'brand'             => theme2exsel_core_as_brand( $p ),
			'category_ids'      => array_values( array_map( 'intval', $p->get_category_ids() ) ),
			'category_path'     => theme2exsel_core_as_category_path( $id ),
			'short_description' => implode( "\n", array_filter( array_map( 'strval', $bullets ), 'strlen' ) ),
			'specs'             => theme2exsel_core_as_specs( $p ),
			'images'            => $images,
			'permalink'         => (string) get_permalink( $id ),
			'updated_at'        => $mod ? gmdate( 'Y-m-d\TH:i:s\Z', $mod->getTimestamp() ) : '',
			'price_band'        => null === $band ? null : array(
				'currency' => $currency,
				'band'     => $band,
			),
			'in_stock'          => (bool) $p->is_in_stock(),
		);
	}
	return theme2exsel_core_as_response(
		array(
			'page'     => $page,
			'per_page' => $per,
			'total'    => (int) $q->found_posts,
			'pages'    => (int) $q->max_num_pages,
			'skipped'  => $skipped,
			'items'    => $items,
		)
	);
}

/**
 * GET /t2xc-catalogue/v1/live?ids=1,2,3: live facts as a guest's product page shows them.
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response|WP_Error
 */
function theme2exsel_core_as_live( $request ) {
	$ids = theme2exsel_core_as_ids( theme2exsel_core_as_qparam( $request, 'ids' ), THEME2EXSEL_CORE_AS_LIVE_MAX_IDS );
	if ( null === $ids ) {
		return theme2exsel_core_as_error( 't2xc_bad_ids', __( 'ids is required: 1-20 product ids, comma separated.', 'theme2exsel-core' ), 400 );
	}
	$now = time();
	theme2exsel_core_as_prime( $ids );
	$items   = array();
	$missing = array();
	foreach ( $ids as $id ) {
		$p = theme2exsel_core_as_public_product( $id );
		if ( null === $p ) {
			$missing[] = $id;
			continue;
		}
		$items[] = theme2exsel_core_as_live_facts( $p, $now );
	}
	return theme2exsel_core_as_response(
		array(
			'viewer'     => 'guest',
			'checked_at' => gmdate( 'Y-m-d\TH:i:s\Z', $now ),
			'items'      => $items,
			'missing'    => $missing,
		)
	);
}

/* ------------------------------------------------------------------------------------------------
 * 2. Visitor session and the forwarded turn
 * --------------------------------------------------------------------------------------------- */

/**
 * The session cookie's path (the assistant routes only).
 *
 * @return string
 */
function theme2exsel_core_as_cookie_path() {
	return (string) wp_parse_url( rest_url( 't2xc-assistant/v1/' ), PHP_URL_PATH );
}

/**
 * Send the session cookie.
 *
 * @param string $raw     Value.
 * @param array  $options setcookie() options.
 */
function theme2exsel_core_as_set_cookie( $raw, array $options ) {
	if ( ! headers_sent() ) {
		setcookie( THEME2EXSEL_CORE_AS_COOKIE, (string) $raw, $options );
	}
}

/**
 * Origin and per-IP checks of every browser call.
 *
 * @param WP_REST_Request $request Request.
 * @param string          $bucket  Rate bucket.
 * @param int             $window  Seconds.
 * @param int             $limit   Limit.
 * @return true|WP_Error
 */
function theme2exsel_core_as_browser_checks( $request, $bucket, $window, $limit ) {
	theme2exsel_core_as_nocache();
	if ( ! theme2exsel_core_as_origin_ok( (string) $request->get_header( 'origin' ), home_url() ) ) {
		theme2exsel_core_as_log( 'origin' );
		return theme2exsel_core_as_error( 't2xc_origin', __( 'Forbidden.', 'theme2exsel-core' ), 403 );
	}
	$rate = theme2exsel_core_as_rate_refusal( $bucket, $window, $limit, '', __( 'Too many requests. Please wait a moment.', 'theme2exsel-core' ) );
	return null !== $rate ? $rate : true;
}

/**
 * The live session of a browser call, after the origin and per-IP checks: the cookie names a live session, the CSRF
 * header matches it and neither sign-in nor consent has changed since it was issued.
 *
 * @param WP_REST_Request $request Request.
 * @return array|WP_Error raw, skey, rec, uid, consent, now, salt.
 */
function theme2exsel_core_as_session_gate( $request ) {
	$route  = (string) $request->get_route();
	$media  = '/t2xc-assistant/v1/media' === $route;
	$ok     = theme2exsel_core_as_browser_checks( $request, $media ? 't2xcm1m' : 't2xct1m', MINUTE_IN_SECONDS, $media ? THEME2EXSEL_CORE_AS_MEDIA_IP_1M : THEME2EXSEL_CORE_AS_TURN_IP_1M );
	if ( true !== $ok ) {
		return $ok;
	}
	$now  = time();
	$salt = theme2exsel_core_as_salt();
	$raw  = isset( $_COOKIE[ THEME2EXSEL_CORE_AS_COOKIE ] ) ? (string) $_COOKIE[ THEME2EXSEL_CORE_AS_COOKIE ] : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- format-checked below, never output.
	if ( ! theme2exsel_core_as_session_id_ok( $raw ) ) {
		return theme2exsel_core_as_error( 't2xc_session', __( 'No assistant session. Start a new one.', 'theme2exsel-core' ), 401 );
	}
	$skey = theme2exsel_core_as_session_key( $raw, $salt );
	$rec  = get_transient( 't2xc_as_' . $skey );
	if ( '' !== theme2exsel_core_as_session_problem( $rec, $now ) ) {
		delete_transient( 't2xc_as_' . $skey );
		return theme2exsel_core_as_error( 't2xc_session', __( 'The assistant session has ended. Start a new one.', 'theme2exsel-core' ), 401 );
	}
	if ( ! hash_equals( (string) $rec['csrf'], (string) $request->get_header( 'x-t2xc-csrf' ) ) ) {
		theme2exsel_core_as_log( 'csrf' );
		return theme2exsel_core_as_error( 't2xc_csrf', __( 'Forbidden.', 'theme2exsel-core' ), 403 );
	}
	$uid     = (int) get_current_user_id();
	$consent = theme2exsel_core_as_consent();
	// The session id rotates on sign-in and on a change of cookie choice.
	if ( (int) ( $rec['uid'] ?? 0 ) !== $uid || (string) ( $rec['consent'] ?? '' ) !== $consent ) {
		return theme2exsel_core_as_error( 't2xc_session_rotate', __( 'Sign-in or cookie choice changed. Start a new session.', 'theme2exsel-core' ), 409 );
	}
	return array(
		'raw'     => $raw,
		'skey'    => $skey,
		'rec'     => $rec,
		'uid'     => $uid,
		'consent' => $consent,
		'now'     => $now,
		'salt'    => $salt,
	);
}

/**
 * permission_callback of /session: origin and per-IP limit.
 *
 * @param WP_REST_Request $request Request.
 * @return true|WP_Error
 */
function theme2exsel_core_as_session_permission( $request ) {
	return theme2exsel_core_as_once( $request, 'session' );
}

/**
 * permission_callback of the session routes: the full gate.
 *
 * @param WP_REST_Request $request Request.
 * @return true|WP_Error
 */
function theme2exsel_core_as_gate_permission( $request ) {
	$s = theme2exsel_core_as_once( $request, 'gate' );
	return is_array( $s ) ? true : $s;
}

/**
 * The gate's session for a request whose permission already passed.
 *
 * @param WP_REST_Request $request Request.
 * @return array|WP_Error
 */
function theme2exsel_core_as_gate( $request ) {
	return theme2exsel_core_as_once( $request, 'gate' );
}

/**
 * Restart the session's idle clock.
 *
 * @param array $s Session.
 */
function theme2exsel_core_as_touch( array $s ) {
	$rec         = $s['rec'];
	$rec['last'] = $s['now'];
	set_transient( 't2xc_as_' . $s['skey'], $rec, THEME2EXSEL_CORE_AS_SESSION_IDLE );
}

/**
 * POST /t2xc-assistant/v1/session: issue a session, or rotate the current one (new id and CSRF token, while the 24-hour
 * limit still counts from the first and the hourly allowance stays with the rate-limit id the rotation carries over).
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response
 */
function theme2exsel_core_as_session( $request ) {
	$now     = time();
	$salt    = theme2exsel_core_as_salt();
	$created = $now;
	$rl      = bin2hex( random_bytes( 16 ) );
	$old     = isset( $_COOKIE[ THEME2EXSEL_CORE_AS_COOKIE ] ) ? (string) $_COOKIE[ THEME2EXSEL_CORE_AS_COOKIE ] : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- format-checked below, never output.
	if ( theme2exsel_core_as_session_id_ok( $old ) ) {
		$old_skey = theme2exsel_core_as_session_key( $old, $salt );
		$rec      = get_transient( 't2xc_as_' . $old_skey );
		if ( '' === theme2exsel_core_as_session_problem( $rec, $now ) ) {
			$created = (int) $rec['created'];
			$rl      = theme2exsel_core_as_rl_subject( $rec, $old_skey );
		}
		delete_transient( 't2xc_as_' . $old_skey );
	}
	$raw = bin2hex( random_bytes( 32 ) );
	$rec = array(
		'created' => $created,
		'last'    => $now,
		'csrf'    => bin2hex( random_bytes( 32 ) ),
		'uid'     => (int) get_current_user_id(),
		'consent' => theme2exsel_core_as_consent(),
		'rl'      => $rl,
	);
	set_transient( 't2xc_as_' . theme2exsel_core_as_session_key( $raw, $salt ), $rec, THEME2EXSEL_CORE_AS_SESSION_IDLE );
	$expires = $created + THEME2EXSEL_CORE_AS_SESSION_MAX;
	theme2exsel_core_as_set_cookie( $raw, theme2exsel_core_as_cookie_options( $expires, theme2exsel_core_as_cookie_path() ) );
	return theme2exsel_core_as_response(
		array(
			'csrf'         => $rec['csrf'],
			'idle_seconds' => THEME2EXSEL_CORE_AS_SESSION_IDLE,
			'expires_at'   => gmdate( 'Y-m-d\TH:i:s\Z', $expires ),
			'consent'      => $rec['consent'],
		)
	);
}

/**
 * POST a JSON body to the service with a fresh signed assertion for this session: [status, decoded body], or the 502
 * refusal (unreachable, a redirect, a 5xx or a body that is not JSON; no upstream detail is passed on).
 *
 * @param string $url  Service URL.
 * @param string $body JSON body.
 * @param array  $s    Session.
 * @return array|WP_Error
 */
function theme2exsel_core_as_forward( $url, $body, array $s ) {
	$assertion = theme2exsel_core_as_assertion( theme2exsel_core_as_secret(), theme2exsel_core_as_public_sid( $s['raw'], $s['salt'] ), $s['consent'], $s['uid'] > 0, $s['now'], bin2hex( random_bytes( 16 ) ) );
	$resp      = wp_safe_remote_post(
		$url,
		array(
			'timeout'     => THEME2EXSEL_CORE_AS_UPSTREAM_SECS,
			'redirection' => 0,
			'headers'     => array(
				'Content-Type'     => 'application/json',
				'Accept'           => 'application/json',
				'X-T2XC-Assertion' => $assertion,
			),
			'body'        => $body,
		)
	);
	$down      = __( 'The assistant is not available just now.', 'theme2exsel-core' );
	if ( is_wp_error( $resp ) ) {
		theme2exsel_core_as_log( 'upstream_unreachable' );
		return theme2exsel_core_as_error( 't2xc_upstream', $down, 502 );
	}
	$code = (int) wp_remote_retrieve_response_code( $resp );
	$data = json_decode( (string) wp_remote_retrieve_body( $resp ), true );
	if ( ! is_array( $data ) || $code < 200 || $code >= 500 || ( $code >= 300 && $code < 400 ) ) {
		theme2exsel_core_as_log( 'upstream_' . $code );
		return theme2exsel_core_as_error( 't2xc_upstream', $down, 502 );
	}
	return array( $code, $data );
}

/**
 * The JSON object a route was sent (size-capped), or the 400/413 refusal.
 *
 * @param WP_REST_Request $request Request.
 * @return string|WP_Error The raw body.
 */
function theme2exsel_core_as_json_body( $request ) {
	$body = (string) $request->get_body();
	$bad  = theme2exsel_core_as_body_problem( $body );
	if ( '' !== $bad ) {
		return theme2exsel_core_as_error( 't2xc_body_' . $bad, __( 'The request must be a JSON object of at most 64 KB.', 'theme2exsel-core' ), 'too_large' === $bad ? 413 : 400 );
	}
	return $body;
}

/**
 * POST /t2xc-assistant/v1/turn: forward the turn with a signed assertion. The service's answer is returned exactly as
 * decoded (its ui_actions and session_reset fields included).
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response|WP_Error
 */
function theme2exsel_core_as_turn( $request ) {
	$s = theme2exsel_core_as_gate( $request );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$rate = theme2exsel_core_as_rate_refusal( 't2xct1h', HOUR_IN_SECONDS, THEME2EXSEL_CORE_AS_TURN_SESSION_1H, theme2exsel_core_as_rl_subject( $s['rec'], $s['skey'] ), __( 'Too many requests in this session. Please wait a while.', 'theme2exsel-core' ) );
	if ( null !== $rate ) {
		return $rate;
	}
	$body = theme2exsel_core_as_json_body( $request );
	if ( is_wp_error( $body ) ) {
		return $body;
	}
	theme2exsel_core_as_touch( $s );
	$out = theme2exsel_core_as_forward( theme2exsel_core_as_endpoint(), $body, $s );
	return is_array( $out ) ? theme2exsel_core_as_response( $out[1], $out[0] ) : $out;
}

/**
 * POST /t2xc-assistant/v1/cards {"ids":[1-6 product ids]}: the cards of an answer's products, as the visitor who asks
 * sees those products. Unknown or non-public ids are listed in "missing".
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response|WP_Error
 */
function theme2exsel_core_as_cards( $request ) {
	$s = theme2exsel_core_as_gate( $request );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$body = theme2exsel_core_as_json_body( $request );
	if ( is_wp_error( $body ) ) {
		return $body;
	}
	$in  = (array) json_decode( $body, true );
	$raw = $in['ids'] ?? null;
	$ids = null;
	if ( is_array( $raw ) && array() !== $raw && count( $raw ) <= THEME2EXSEL_CORE_AS_CARD_MAX ) {
		$ids = array();
		foreach ( $raw as $v ) {
			if ( ! is_int( $v ) || $v <= 0 ) {
				$ids = null;
				break;
			}
			$ids[] = $v;
		}
		$ids = null === $ids ? null : array_values( array_unique( $ids ) );
	}
	if ( null === $ids ) {
		return theme2exsel_core_as_error( 't2xc_bad_ids', __( 'ids is required: 1-6 product ids.', 'theme2exsel-core' ), 400 );
	}
	theme2exsel_core_as_touch( $s );
	theme2exsel_core_as_prime( $ids );
	$now     = time();
	$cards   = array();
	$missing = array();
	foreach ( $ids as $id ) {
		$p = theme2exsel_core_as_public_product( $id );
		if ( null === $p ) {
			$missing[] = $id;
			continue;
		}
		$f       = theme2exsel_core_as_live_facts( $p, $now );
		$cards[] = array(
			'id'          => $id,
			'title'       => theme2exsel_core_as_title( $p ),
			'url'         => (string) get_permalink( $id ),
			'image'       => theme2exsel_core_as_image( $p ),
			'price_label' => null !== $f['price_display'] ? (string) $f['price_display']['label'] : '',
			'purchasable' => (bool) $f['purchasable'],
			'stock'       => $f['in_stock_qty_band'],
			'moq'         => (int) $f['moq'],
		);
	}
	return theme2exsel_core_as_response(
		array(
			'cards'   => $cards,
			'missing' => $missing,
		)
	);
}

/**
 * POST /t2xc-assistant/v1/media {kind:"audio", mime, data_b64}: one short voice note, forwarded to the service's speech
 * to text. Only the transcript comes back; the note itself is not kept here.
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response|WP_Error
 */
function theme2exsel_core_as_media( $request ) {
	$s = theme2exsel_core_as_gate( $request );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$fail = __( 'We could not turn that into text. Please type your question.', 'theme2exsel-core' );
	$rate = theme2exsel_core_as_rate_refusal( 't2xcm1h', HOUR_IN_SECONDS, THEME2EXSEL_CORE_AS_MEDIA_SESS_1H, theme2exsel_core_as_rl_subject( $s['rec'], $s['skey'] ), __( 'Too many voice notes in this session. Please type your question.', 'theme2exsel-core' ) );
	if ( null !== $rate ) {
		return $rate;
	}
	list( $bad, $body ) = theme2exsel_core_as_media_body( (string) $request->get_body() );
	if ( '' !== $bad ) {
		return theme2exsel_core_as_error( 't2xc_media_' . $bad, __( 'Send one short voice note (30 seconds at most).', 'theme2exsel-core' ), 'too_large' === $bad ? 413 : 400 );
	}
	$url = theme2exsel_core_as_sibling_url( theme2exsel_core_as_endpoint(), 'media' );
	if ( '' === $url ) {
		return theme2exsel_core_as_error( 't2xc_upstream', __( 'The assistant is not available just now.', 'theme2exsel-core' ), 502 );
	}
	theme2exsel_core_as_touch( $s );
	$out = theme2exsel_core_as_forward( $url, $body, $s );
	if ( ! is_array( $out ) ) {
		return $out;
	}
	if ( 200 === (int) $out[0] && is_string( $out[1]['text'] ?? null ) ) {
		return theme2exsel_core_as_response( array( 'text' => theme2exsel_core_as_text( $out[1]['text'], 500 ) ) );
	}
	if ( 429 === (int) $out[0] ) {
		return theme2exsel_core_as_error( 't2xc_media_rate', __( 'Too many voice notes. Please type your question.', 'theme2exsel-core' ), 429 );
	}
	return theme2exsel_core_as_error( 't2xc_media_failed', $fail, 502 );
}

/**
 * POST /t2xc-assistant/v1/forget: erasure. The service deletes everything it holds for this session; then this
 * session record and the cookie are destroyed. When the service cannot confirm, the session is kept so the visitor can
 * try again.
 *
 * @param WP_REST_Request $request Request.
 * @return WP_REST_Response|WP_Error
 */
function theme2exsel_core_as_forget( $request ) {
	$s = theme2exsel_core_as_gate( $request );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$url = theme2exsel_core_as_sibling_url( theme2exsel_core_as_endpoint(), 'forget' );
	if ( '' === $url ) {
		return theme2exsel_core_as_error( 't2xc_upstream', __( 'The assistant is not available just now.', 'theme2exsel-core' ), 502 );
	}
	$out = theme2exsel_core_as_forward( $url, '{}', $s );
	if ( ! is_array( $out ) ) {
		return $out;
	}
	if ( $out[0] < 200 || $out[0] >= 300 ) {
		theme2exsel_core_as_log( 'forget_upstream_' . $out[0] );
		return theme2exsel_core_as_error( 't2xc_forget_failed', __( 'We could not confirm the deletion. Please try again.', 'theme2exsel-core' ), 502 );
	}
	delete_transient( 't2xc_as_' . $s['skey'] );
	theme2exsel_core_as_set_cookie( '', theme2exsel_core_as_cookie_options( 1, theme2exsel_core_as_cookie_path() ) );
	return theme2exsel_core_as_response(
		array(
			'forgotten'     => true,
			'session_reset' => true,
		)
	);
}

/**
 * Register the routes (only when the module is configured).
 */
function theme2exsel_core_as_routes() {
	if ( ! theme2exsel_core_as_ready() ) {
		return;
	}
	foreach ( array(
		'/search' => 'theme2exsel_core_as_search',
		'/export' => 'theme2exsel_core_as_export',
		'/live'   => 'theme2exsel_core_as_live',
	) as $route => $cb ) {
		register_rest_route(
			't2xc-catalogue/v1',
			$route,
			array(
				'methods'             => 'GET',
				'permission_callback' => 'theme2exsel_core_as_catalogue_permission',
				'callback'            => $cb,
			)
		);
	}
	register_rest_route(
		't2xc-assistant/v1',
		'/session',
		array(
			'methods'             => 'POST',
			'permission_callback' => 'theme2exsel_core_as_session_permission',
			'callback'            => 'theme2exsel_core_as_session',
		)
	);
	$routes = array(
		'/turn'   => 'theme2exsel_core_as_turn',
		'/cards'  => 'theme2exsel_core_as_cards',
		'/forget' => 'theme2exsel_core_as_forget',
	);
	if ( theme2exsel_core_as_voice() ) {
		$routes['/media'] = 'theme2exsel_core_as_media';
	}
	foreach ( $routes as $route => $cb ) {
		register_rest_route(
			't2xc-assistant/v1',
			$route,
			array(
				'methods'             => 'POST',
				'permission_callback' => 'theme2exsel_core_as_gate_permission',
				'callback'            => $cb,
			)
		);
	}
}

/* ------------------------------------------------------------------------------------------------
 * 3. Front end
 * --------------------------------------------------------------------------------------------- */

/**
 * This front-end request shows the assistant: configured, the theme's helper is there, and a human route exists (the
 * helper promises that a person replies to anything it cannot answer).
 *
 * @return bool
 */
function theme2exsel_core_as_active() {
	return ! is_admin() && theme2exsel_core_as_ready() && function_exists( 'theme2exsel_assistant_panel_html' )
		&& function_exists( 'theme2exsel_has_human_route' ) && theme2exsel_has_human_route();
}

/**
 * Every string the script shows (translatable).
 *
 * @return array
 */
function theme2exsel_core_as_strings() {
	return array(
		'who'         => __( 'AI assistant · automated answer', 'theme2exsel-core' ),
		'disclosure'  => __( 'What you type, say or photograph here is sent to our assistant service and answered automatically from our catalogue and published terms. It can be wrong: check anything important with us.', 'theme2exsel-core' ),
		'you'         => __( 'You asked', 'theme2exsel-core' ),
		'you_photo'   => __( 'You sent a photo', 'theme2exsel-core' ),
		'thinking'    => __( 'Working on it…', 'theme2exsel-core' ),
		'down'        => __( 'The assistant is not available just now.', 'theme2exsel-core' ),
		'wait'        => __( 'Still busy with the last request. Please try again in a moment.', 'theme2exsel-core' ),
		'person'      => __( 'Not what you needed? Ask a person', 'theme2exsel-core' ),
		'source'      => __( 'source', 'theme2exsel-core' ),
		'view'        => __( 'view', 'theme2exsel-core' ),
		'more'        => __( 'See all results', 'theme2exsel-core' ),
		'enquiry'     => __( 'Price on enquiry', 'theme2exsel-core' ),
		'see_page'    => __( 'Open the product page for the current price and stock', 'theme2exsel-core' ),
		'in_stock'    => __( 'In stock', 'theme2exsel-core' ),
		'low_stock'   => __( 'Low stock', 'theme2exsel-core' ),
		'no_stock'    => __( 'Out of stock', 'theme2exsel-core' ),
		'min'         => __( 'Minimum order', 'theme2exsel-core' ),
		'qty'         => __( 'Quantity', 'theme2exsel-core' ),
		'quote'       => __( 'Add to quote list', 'theme2exsel-core' ),
		'quote_done'  => __( 'Added to your quote list. It is saved in this browser only.', 'theme2exsel-core' ),
		'quote_fail'  => __( 'Your browser would not save the quote list.', 'theme2exsel-core' ),
		'quote_open'  => __( 'Open your quote list', 'theme2exsel-core' ),
		'contact'     => __( 'Send us an enquiry', 'theme2exsel-core' ),
		'photo'       => __( 'Photo', 'theme2exsel-core' ),
		'photo_label' => __( 'Search with a photo or a barcode', 'theme2exsel-core' ),
		'photo_bad'   => __( 'That photo could not be read. Try a JPEG or PNG.', 'theme2exsel-core' ),
		'ask_ai'      => __( 'Ask AI', 'theme2exsel-core' ),
		'ask_ai_label' => __( 'Ask the assistant about this search', 'theme2exsel-core' ),
		'mic'         => __( 'Speak', 'theme2exsel-core' ),
		'mic_stop'    => __( 'Stop', 'theme2exsel-core' ),
		'mic_label'   => __( 'Dictate your question', 'theme2exsel-core' ),
		'mic_live'    => __( 'Listening. Press Stop when you are done (30 seconds at most).', 'theme2exsel-core' ),
		'mic_denied'  => __( 'The microphone is not available. Please type your question.', 'theme2exsel-core' ),
		'mic_fail'    => __( 'We could not turn that into text. Please type your question.', 'theme2exsel-core' ),
		'sa_label'    => __( 'Assistant answer for this search', 'theme2exsel-core' ),
		'sa_wait'     => __( 'Asking the assistant about this search…', 'theme2exsel-core' ),
		'sa_ask'      => __( 'Ask the assistant about this search', 'theme2exsel-core' ),
		'sa_more'     => __( 'Continue in chat', 'theme2exsel-core' ),
		'sa_matches'  => __( 'Closest matches the assistant found:', 'theme2exsel-core' ),
		'clear'       => __( 'Clear this chat', 'theme2exsel-core' ),
		'cleared'     => __( 'This chat has been cleared.', 'theme2exsel-core' ),
		'clear_fail'  => __( 'We could not confirm the deletion. Please try again.', 'theme2exsel-core' ),
		'clear_ended' => __( 'This browser no longer shows the chat. The session had already ended, so we could not confirm the deletion on our assistant service from here. Ask a person if you want it removed now.', 'theme2exsel-core' ),
	);
}

/**
 * What the script needs. The same for every visitor: nothing personal, safe in a cached page.
 *
 * @return array
 */
function theme2exsel_core_as_config() {
	$enquiry = function_exists( 'theme2exsel_contact_page_url' ) ? (string) theme2exsel_contact_page_url() : '';
	return array(
		// The full REST URL, not just its path: with plain permalinks the route lives in ?rest_route= and the script
		// appends /session, /turn ... to it (Codex r12 Z17).
		'base'      => untrailingslashit( (string) rest_url( 't2xc-assistant/v1' ) ),
		// Storage and broadcast namespace: this site and this signed-in identity. A transcript or session from another
		// store on the same origin, or from before a sign-in / sign-out, is never restored or shared (Codex r12 Z18).
		'ctx'       => substr( hash_hmac( 'sha256', home_url( '/' ) . '|' . get_current_user_id(), wp_salt( 'auth' ) ), 0, 16 ),
		'nonce_url' => admin_url( 'admin-ajax.php?action=rest-nonce' ),
		'enquiry'   => (string) apply_filters( 'theme2exsel_core_assistant_enquiry_url', $enquiry ),
		'search'    => add_query_arg( 'post_type', 'product', home_url( '/' ) ) . '&s=',
		'voice'     => theme2exsel_core_as_voice(),
		'quote_key' => (string) apply_filters( 'theme2exsel_core_assistant_quote_key', 'ff_quote_list' ), // The theme's quote-list storage key (theme.js).
		'text'      => theme2exsel_core_as_strings(),
	);
}

/**
 * Enqueue the script and styles on front-end pages where the assistant is active.
 */
function theme2exsel_core_as_enqueue() {
	if ( ! theme2exsel_core_as_active() ) {
		return;
	}
	$min = ( defined( 'SCRIPT_DEBUG' ) && SCRIPT_DEBUG ) ? '' : '.min';
	$js  = is_readable( THEME2EXSEL_CORE_DIR . "assets/assistant{$min}.js" ) ? "assets/assistant{$min}.js" : 'assets/assistant.js';
	$css = is_readable( THEME2EXSEL_CORE_DIR . "assets/assistant{$min}.css" ) ? "assets/assistant{$min}.css" : 'assets/assistant.css';
	$dep = wp_script_is( 'theme2exsel', 'registered' ) ? array( 'theme2exsel' ) : array();
	wp_enqueue_script(
		'theme2exsel-core-assistant',
		THEME2EXSEL_CORE_URL . $js,
		$dep,
		THEME2EXSEL_CORE_VERSION,
		array(
			'in_footer' => true,
			'strategy'  => 'defer',
		)
	);
	wp_add_inline_script( 'theme2exsel-core-assistant', 'window.t2xc=window.t2xc||{};window.t2xc.assistant=' . wp_json_encode( theme2exsel_core_as_config(), JSON_HEX_TAG | JSON_HEX_AMP ) . ';', 'before' );
	wp_enqueue_style( 'theme2exsel-core-assistant', THEME2EXSEL_CORE_URL . $css, wp_style_is( 'theme2exsel', 'registered' ) ? array( 'theme2exsel' ) : array(), THEME2EXSEL_CORE_VERSION );
}

/**
 * The theme's helper markup for a page that has no helper slot; the script uses it only when the slot is missing.
 */
function theme2exsel_core_as_footer_template() {
	if ( ! theme2exsel_core_as_active() ) {
		return;
	}
	echo '<template id="t2xc-as-panel">' . theme2exsel_assistant_panel_html( 'page' ) . '</template>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the theme's builder.
}

if ( theme2exsel_core_enabled( 'assistant' ) ) {
	add_action( 'rest_api_init', 'theme2exsel_core_as_routes' );
	add_action( 'wp_enqueue_scripts', 'theme2exsel_core_as_enqueue', 20 );
	add_action( 'wp_footer', 'theme2exsel_core_as_footer_template', 5 );
}
