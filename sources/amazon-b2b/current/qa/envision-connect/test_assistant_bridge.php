<?php
/**
 * Unit tests for the pure functions of envision-assistant-bridge.php, plus the Exsel Shield route rules it must stay
 * clear of. No WordPress, no network, no secrets (test values only).
 * Run: php qa/envision-connect/test_assistant_bridge.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
define( 'EXSEL_SHIELD_TEST', true );
define( 'T2X_BRIDGE_TEST', true );
require __DIR__ . '/../../security/exsel-shield/mu/exsel-shield.php';
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-bridge.php';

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

/** A nonce store as the runtime uses it: true only the first time a nonce is seen. */
function nonce_store(): callable {
	$seen = array();
	return static function ( string $n ) use ( &$seen ): bool {
		if ( isset( $seen[ $n ] ) ) {
			return false;
		}
		$seen[ $n ] = true;
		return true;
	};
}

/**
 * Reference verifier for the assertion, written from the documented contract only (not from the signer's code): the
 * shape the assistant service (card A) implements.
 */
function ref_verify_assertion( string $header, string $secret, int $now, array &$seen ): string {
	if ( ! preg_match( '/^v1\.([A-Za-z0-9_-]+)\.([a-f0-9]{64})$/', $header, $m ) ) {
		return 'malformed';
	}
	if ( ! hash_equals( hash_hmac( 'sha256', $m[1], $secret ), $m[2] ) ) {
		return 'bad_signature';
	}
	$pad    = ( 4 - strlen( $m[1] ) % 4 ) % 4;
	$json   = base64_decode( strtr( $m[1], '-_', '+/' ) . str_repeat( '=', $pad ), true );
	$claims = is_string( $json ) ? json_decode( $json, true ) : null;
	if ( ! is_array( $claims ) || array( 'sid', 'consent', 'trade_customer_id', 'exp', 'nonce' ) !== array_keys( $claims ) ) {
		return 'claims';
	}
	if ( ! in_array( $claims['consent'], array( 'functional', 'essential' ), true ) || ! is_int( $claims['exp'] )
		|| ! ( null === $claims['trade_customer_id'] || is_int( $claims['trade_customer_id'] ) ) ) {
		return 'claims';
	}
	if ( $claims['exp'] < $now ) {
		return 'expired';
	}
	if ( isset( $seen[ $claims['nonce'] ] ) ) {
		return 'replayed';
	}
	$seen[ $claims['nonce'] ] = true;
	return '';
}

function decode_claims( string $header ): array {
	$p = explode( '.', $header )[1];
	return json_decode( (string) base64_decode( strtr( $p, '-_', '+/' ) . str_repeat( '=', ( 4 - strlen( $p ) % 4 ) % 4 ) ), true );
}

/** Any key anywhere in a nested array. */
function has_key_deep( array $a, string $key ): bool {
	foreach ( $a as $k => $v ) {
		if ( $k === $key || ( is_array( $v ) && has_key_deep( $v, $key ) ) ) {
			return true;
		}
	}
	return false;
}

$secret = str_repeat( 'k', 40 );   // test value only
$now    = 1794700000;
$target = '/wp-json/t2x-catalogue/v1/search?q=hp%2062xl&cat=12&limit=20';
$nonce  = 'abcdef0123456789';

/* --- 1. Catalogue HMAC: valid, expired, replayed, bad signature --- */
$store = nonce_store();
$h     = t2x_bridge_sign( $secret, $now, $nonce, 'GET', $target );
check( 'header has the documented shape', 1 === preg_match( '/^t=\d{10},n=[A-Za-z0-9_-]{16,64},s=[a-f0-9]{64}$/', $h ) );
check( 'valid signature accepted', '' === t2x_bridge_signature_problem( $h, $secret, 'GET', $target, $now, $store ) );
check( 'same nonce again is a replay', 'replayed' === t2x_bridge_signature_problem( $h, $secret, 'GET', $target, $now + 5, $store ) );
check( 'lower-case method signs the same', '' === t2x_bridge_signature_problem( t2x_bridge_sign( $secret, $now, 'n-lower-case-get-01', 'get', $target ), $secret, 'GET', $target, $now, nonce_store() ) );

$h2 = t2x_bridge_sign( $secret, $now - 300, 'nonce-at-edge-000001', 'GET', $target );
check( 'exactly 300 s old still accepted', '' === t2x_bridge_signature_problem( $h2, $secret, 'GET', $target, $now, nonce_store() ) );
$h3 = t2x_bridge_sign( $secret, $now - 301, 'nonce-too-old-000001', 'GET', $target );
check( '301 s old is expired', 'expired' === t2x_bridge_signature_problem( $h3, $secret, 'GET', $target, $now, nonce_store() ) );
$h4 = t2x_bridge_sign( $secret, $now + 301, 'nonce-in-future-0001', 'GET', $target );
check( '301 s in the future is expired', 'expired' === t2x_bridge_signature_problem( $h4, $secret, 'GET', $target, $now, nonce_store() ) );

check( 'wrong secret is a bad signature', 'bad_signature' === t2x_bridge_signature_problem( t2x_bridge_sign( str_repeat( 'x', 40 ), $now, $nonce, 'GET', $target ), $secret, 'GET', $target, $now, nonce_store() ) );
check( 'changed query is a bad signature', 'bad_signature' === t2x_bridge_signature_problem( $h, $secret, 'GET', str_replace( 'limit=20', 'limit=100', $target ), $now, nonce_store() ) );
check( 'changed path is a bad signature', 'bad_signature' === t2x_bridge_signature_problem( $h, $secret, 'GET', '/wp-json/t2x-catalogue/v1/export?page=1', $now, nonce_store() ) );
check( 'changed method is a bad signature', 'bad_signature' === t2x_bridge_signature_problem( $h, $secret, 'POST', $target, $now, nonce_store() ) );
$tampered = preg_replace( '/s=([a-f0-9])/', 's=' . ( '0' === $h[ strpos( $h, 's=' ) + 2 ] ? '1' : '0' ), $h );
check( 'one changed hex digit is a bad signature', 'bad_signature' === t2x_bridge_signature_problem( (string) $tampered, $secret, 'GET', $target, $now, nonce_store() ) );

// A forged request must not burn a genuine caller's nonce (delivery-lookup.js order: nonce taken after the signature).
$shared = nonce_store();
$forged = t2x_bridge_sign( str_repeat( 'x', 40 ), $now, 'nonce-shared-0000001', 'GET', $target );
check( 'forged request refused', 'bad_signature' === t2x_bridge_signature_problem( $forged, $secret, 'GET', $target, $now, $shared ) );
check( 'genuine request with that nonce still accepted', '' === t2x_bridge_signature_problem( t2x_bridge_sign( $secret, $now, 'nonce-shared-0000001', 'GET', $target ), $secret, 'GET', $target, $now, $shared ) );
$stale = nonce_store();
t2x_bridge_signature_problem( t2x_bridge_sign( $secret, $now - 900, 'nonce-stale-00000001', 'GET', $target ), $secret, 'GET', $target, $now, $stale );
check( 'expired request does not burn its nonce', '' === t2x_bridge_signature_problem( t2x_bridge_sign( $secret, $now, 'nonce-stale-00000001', 'GET', $target ), $secret, 'GET', $target, $now, $stale ) );

foreach ( array(
	'empty'           => '',
	'no nonce'        => 't=' . $now . ',s=' . str_repeat( 'a', 64 ),
	'short nonce'     => 't=' . $now . ',n=short,s=' . str_repeat( 'a', 64 ),
	'upper-case hex'  => 't=' . $now . ',n=' . $nonce . ',s=' . str_repeat( 'A', 64 ),
	'dhl v1 format'   => 't=' . $now . ',v1=' . str_repeat( 'a', 64 ),
	'spaces'          => 't=' . $now . ', n=' . $nonce . ', s=' . str_repeat( 'a', 64 ),
	'nonce with dot'  => 't=' . $now . ',n=abc.def.ghi.jklmno,s=' . str_repeat( 'a', 64 ),
	'trailing newline' => $h . "\n",
) as $name => $bad ) {
	check( "malformed header refused: $name", 'malformed' === t2x_bridge_signature_problem( $bad, $secret, 'GET', $target, $now, nonce_store() ) );
}
check( 'short secret means not configured', 'not_configured' === t2x_bridge_signature_problem( $h, 'short', 'GET', $target, $now, nonce_store() ) );
check( 'empty secret means not configured', 'not_configured' === t2x_bridge_signature_problem( $h, '', 'GET', $target, $now, nonce_store() ) );

/* --- 2. The new namespaces are not Shield agent routes (premise checked first) --- */
check( 'premise: Shield blocks /ai/v1', exsel_shield_agent_route( '/ai/v1/chat' ) );
check( 'premise: Shield blocks /mcp', exsel_shield_agent_route( '/mcp/v1/tools' ) );
check( 'premise: Shield judges a contact route as a form', exsel_shield_rest_form_route( '/contact-form-7/v1/contact-forms/7/feedback', 'POST' ) );
$routes = array(
	array( '/t2x-catalogue/v1/search', 'GET' ),
	array( '/t2x-catalogue/v1/export', 'GET' ),
	array( '/t2x-assistant/v1/session', 'POST' ),
	array( '/t2x-assistant/v1/turn', 'POST' ),
);
foreach ( $routes as list( $route, $method ) ) {
	check( "not a Shield agent route: $route", ! exsel_shield_agent_route( $route ) );
	check( "not a Shield agent route (upper case): $route", ! exsel_shield_agent_route( strtoupper( $route ) ) );
	check( "not judged as a public form: $route", ! exsel_shield_rest_form_route( $route, $method ) );
	check( "not judged as a public form when POSTed: $route", ! exsel_shield_rest_form_route( $route, 'POST' ) );
	check( "not a machine-callback exemption: $route", ! exsel_shield_machine_route( $route ) );
}
check( 'search with a query string is not an agent route', ! exsel_shield_agent_route( '/t2x-catalogue/v1/search?q=ai/v1' ) );

/* --- 3. Export and search record shape --- */
$ixdoc = array( 'id' => 70039, 't' => 'HP 62XL Black Ink', 'b' => 'HP', 's' => 'C2P05AE C2P05AE 0190780571855', 'c' => 'Ink', 'u' => '/product/hp-62xl-black/', 'm' => '/wp-content/uploads/2026/06/hp62-150x150.jpg', 'k' => 0, 'g' => array( '12', 5 ) );
$live  = array(
	'sku' => 'C2P05AE', 'gtin14' => '00190780571855', 'guid' => '0190780571855', 'mpn' => 'C2P05AE',
	'category_path' => array( array( 'id' => 5, 'name' => 'Printing' ), array( 'id' => 12, 'name' => 'Ink' ) ),
	'short_description' => "Black ink\nUp to 600 pages",
	'specs' => array( array( 'group' => 'Product details', 'specs' => array( array( 'name' => 'Colour', 'value' => 'Black' ) ) ) ),
	'images' => array( 'https://envision-connect.com/wp-content/uploads/2026/06/hp62.jpg' ),
	'updated_at' => '2026-11-13T10:00:00Z', 'price' => '12.50', 'currency' => 'GBP', 'in_stock' => true,
	'origin' => 'https://envision-connect.com', 'stock_quantity' => 37, 'regular_price' => '14.00',
);
$doc = t2x_bridge_export_doc( $ixdoc, $live );
check( 'export keys exactly as documented, in order', T2X_BRIDGE_EXPORT_KEYS === array_keys( $doc ) );
check( 'export carries no price', ! has_key_deep( $doc, 'price' ) && ! has_key_deep( $doc, 'regular_price' ) && ! has_key_deep( $doc, 'sale_price' ) );
check( 'export carries no stock count', ! has_key_deep( $doc, 'stock_quantity' ) && ! has_key_deep( $doc, 'stock' ) );
check( 'no price figure in the encoded record', false === strpos( (string) json_encode( $doc ), '12.5' ) && false === strpos( (string) json_encode( $doc ), '14.00' ) );
check( 'price band, not price', array( 'currency' => 'GBP', 'band' => '10-25' ) === $doc['price_band'] );
check( 'live in-stock flag wins over the index copy', true === $doc['in_stock'] );
check( 'upi stamp passed through', 'GTIN-00190780571855' === t2x_bridge_export_doc( $ixdoc, array( 'upi' => 'GTIN-00190780571855' ) + $live )['upi'] );
foreach ( array( '', 'B000000000', '00190780571855', 'GTIN-123', 'ASIN-B000000000', "GTIN-00190780571855\n" ) as $bad_upi ) {
	check( 'malformed upi never passed on ' . json_encode( $bad_upi ), '' === t2x_bridge_export_doc( $ixdoc, array( 'upi' => $bad_upi ) + $live )['upi'] );
}
foreach ( array( 'ASIN-GB-B000000000', 'MPN-QN-TS-464-8G' ) as $good_upi ) {
	check( 'upi form accepted ' . $good_upi, $good_upi === t2x_bridge_upi( $good_upi ) );
}
check( 'gtin14 stamp passed through', '00190780571855' === $doc['envision_gtin14'] );
check( 'global unique id passed through', '0190780571855' === $doc['_global_unique_id'] );
check( 'permalink made absolute', 'https://envision-connect.com/product/hp-62xl-black/' === $doc['permalink'] );
check( 'category ids are integers', array( 12, 5 ) === $doc['category_ids'] );
check( 'index title and brand used', 'HP 62XL Black Ink' === $doc['title'] && 'HP' === $doc['brand'] );
check( 'types of the record', is_int( $doc['id'] ) && is_string( $doc['short_description'] ) && is_array( $doc['specs'] ) && is_array( $doc['images'] ) && is_bool( $doc['in_stock'] ) );
$bare = t2x_bridge_export_doc( array( 'id' => 9 ), array() );
check( 'missing fields keep the shape', T2X_BRIDGE_EXPORT_KEYS === array_keys( $bare ) && null === $bare['price_band'] && false === $bare['in_stock'] && '' === $bare['permalink'] );
check( 'no price means no band', null === t2x_bridge_export_doc( $ixdoc, array( 'price' => '' ) + $live )['price_band'] );
check( 'bad gtin14 stamp dropped', '' === t2x_bridge_export_doc( $ixdoc, array( 'gtin14' => '190780571855' ) + $live )['envision_gtin14'] );

$item = t2x_bridge_search_item( $ixdoc, $live, 1, 'https://envision-connect.com' );
check( 'search item keys exactly as documented', T2X_BRIDGE_SEARCH_KEYS === array_keys( $item ) );
check( 'search item has no price or stock', ! has_key_deep( $item, 'price' ) && ! has_key_deep( $item, 'in_stock' ) && ! has_key_deep( $item, 'price_band' ) );
check( 'search image absolute', 'https://envision-connect.com/wp-content/uploads/2026/06/hp62-150x150.jpg' === $item['image'] );
check( 'search rank kept', 1 === $item['rank'] );

foreach ( array( array( 4.99, '<5' ), array( 5, '5-10' ), array( '9.99', '5-10' ), array( 10, '10-25' ), array( 249.99, '100-250' ), array( 999.99, '250-1000' ), array( 1000, '>=1000' ), array( 25000, '>=1000' ) ) as list( $p, $want ) ) {
	check( "price band of $p", $want === t2x_bridge_price_band( $p ) );
}
foreach ( array( 0, -1, '', 'abc', null ) as $p ) {
	check( 'no band for ' . var_export( $p, true ), null === t2x_bridge_price_band( $p ) );
}

$map = t2x_bridge_index_map( array( 'built' => '2026-11-14T03:00:00+00:00', 'docs' => array( $ixdoc, array( 'id' => 0 ), 'junk', array( 't' => 'no id' ) ) ) );
check( 'index map keyed by id, junk dropped', array( 70039 ) === array_keys( $map['docs'] ) && '2026-11-14T03:00:00+00:00' === $map['built'] );
check( 'index without docs refused', null === t2x_bridge_index_map( array( 'built' => 'x' ) ) && null === t2x_bridge_index_map( null ) );
check( 'absolute URL left alone', 'https://cdn.example/x.jpg' === t2x_bridge_abs_url( 'https://envision-connect.com', 'https://cdn.example/x.jpg' ) );
check( 'empty URL stays empty', '' === t2x_bridge_abs_url( 'https://envision-connect.com', '' ) );

/* --- 4. Session cookie flags and lifetimes --- */
$opts = t2x_bridge_cookie_options( $now + 86400, '/wp-json/t2x-assistant/v1/' );
check( 'cookie is httpOnly', true === $opts['httponly'] );
check( 'cookie is Secure', true === $opts['secure'] );
check( 'cookie is SameSite=Lax', 'Lax' === $opts['samesite'] );
check( 'cookie limited to the assistant routes', '/wp-json/t2x-assistant/v1/' === $opts['path'] );
check( 'cookie expires at the absolute limit', $now + 86400 === $opts['expires'] );
check( 'cookie has no domain (host only)', ! isset( $opts['domain'] ) );
check( 'empty path falls back to /', '/' === t2x_bridge_cookie_options( 0, '' )['path'] );

$raw  = str_repeat( 'ab', 32 );
$salt = 'test-salt';
check( 'session id format', t2x_bridge_session_id_ok( $raw ) && ! t2x_bridge_session_id_ok( 'abc' ) && ! t2x_bridge_session_id_ok( strtoupper( $raw ) ) && ! t2x_bridge_session_id_ok( $raw . "\n" ) );
check( 'stored key is not the cookie value', false === strpos( t2x_bridge_session_key( $raw, $salt ), $raw ) && 40 === strlen( t2x_bridge_session_key( $raw, $salt ) ) );
check( 'assistant sid is not the cookie value and not the storage key', t2x_bridge_public_sid( $raw, $salt ) !== substr( $raw, 0, 32 ) && t2x_bridge_public_sid( $raw, $salt ) !== substr( t2x_bridge_session_key( $raw, $salt ), 0, 32 ) );
check( 'assistant sid is stable for a session', t2x_bridge_public_sid( $raw, $salt ) === t2x_bridge_public_sid( $raw, $salt ) );
check( 'assistant sid changes with the session', t2x_bridge_public_sid( $raw, $salt ) !== t2x_bridge_public_sid( str_repeat( 'cd', 32 ), $salt ) );

$rec = array( 'created' => $now, 'last' => $now, 'csrf' => 'c', 'uid' => 0, 'consent' => 'essential' );
check( 'fresh session live', '' === t2x_bridge_session_problem( $rec, $now + 60 ) );
check( '30 min idle is still live', '' === t2x_bridge_session_problem( $rec, $now + 1800 ) );
check( '30 min + 1 s idle has ended', 'expired_idle' === t2x_bridge_session_problem( $rec, $now + 1801 ) );
check( '24 h absolute ends a busy session', 'expired_absolute' === t2x_bridge_session_problem( array( 'last' => $now + 86000 ) + $rec, $now + 86401 ) );
check( 'missing record is no session', 'no_session' === t2x_bridge_session_problem( false, $now ) && 'no_session' === t2x_bridge_session_problem( array( 'created' => $now ), $now ) );
check( 'login rotates', t2x_bridge_needs_rotation( $rec, 42, 'essential' ) );
check( 'consent change rotates', t2x_bridge_needs_rotation( $rec, 0, 'functional' ) );
check( 'no change keeps the session', ! t2x_bridge_needs_rotation( $rec, 0, 'essential' ) );

$home = 'https://envision-connect.com';
check( 'same origin allowed', t2x_bridge_origin_ok( 'https://envision-connect.com', $home ) && t2x_bridge_origin_ok( 'https://Envision-Connect.com:443', $home ) );
check( 'no Origin header allowed (cookie and CSRF still required)', t2x_bridge_origin_ok( '', $home ) );
check( 'other site refused', ! t2x_bridge_origin_ok( 'https://evil.example', $home ) );
check( 'look-alike host refused', ! t2x_bridge_origin_ok( 'https://envision-connect.com.evil.example', $home ) );
check( 'plain http refused', ! t2x_bridge_origin_ok( 'http://envision-connect.com', $home ) );
check( 'other port refused', ! t2x_bridge_origin_ok( 'https://envision-connect.com:8443', $home ) );
check( 'null origin refused', ! t2x_bridge_origin_ok( 'null', $home ) );

check( 'turn body: object ok', '' === t2x_bridge_turn_body_problem( '{"message":"8tb nas"}' ) );
check( 'turn body: empty', 'empty' === t2x_bridge_turn_body_problem( '' ) );
check( 'turn body: list refused', 'not_json_object' === t2x_bridge_turn_body_problem( '["a"]' ) );
check( 'turn body: null refused', 'not_json_object' === t2x_bridge_turn_body_problem( 'null' ) );
check( 'turn body: not JSON', 'not_json_object' === t2x_bridge_turn_body_problem( 'message=hi' ) );
check( 'turn body: too large', 'too_large' === t2x_bridge_turn_body_problem( '{"m":"' . str_repeat( 'a', T2X_BRIDGE_MAX_BODY ) . '"}' ) );
check( 'assistant URL must be https', t2x_bridge_upstream_ok( 'https://assistant.example/assistant/turn' ) && ! t2x_bridge_upstream_ok( 'http://assistant.example/assistant/turn' ) && ! t2x_bridge_upstream_ok( '/assistant/turn' ) && ! t2x_bridge_upstream_ok( '' ) );

/* --- 5. Assertion: format, claims, and an exp/replay round trip against the reference verifier --- */
$asecret = str_repeat( 'q', 48 );   // test value only
$sid     = t2x_bridge_public_sid( $raw, $salt );
$a       = t2x_bridge_assertion( $asecret, $sid, 'functional', null, $now, str_repeat( '0f', 16 ) );
check( 'assertion format v1.<b64url>.<hex>', 1 === preg_match( '/^v1\.[A-Za-z0-9_-]+\.[a-f0-9]{64}$/', $a ) );
$c = decode_claims( $a );
check( 'assertion claims exactly sid, consent, trade_customer_id, exp, nonce', array( 'sid', 'consent', 'trade_customer_id', 'exp', 'nonce' ) === array_keys( $c ) );
check( 'assertion expires in 60 s', $now + 60 === $c['exp'] );
check( 'assertion sid is the derived id', $sid === $c['sid'] );
check( 'guest has no trade id', null === $c['trade_customer_id'] );
check( 'functional consent carried', 'functional' === $c['consent'] );
check( 'unknown consent becomes essential', 'essential' === decode_claims( t2x_bridge_assertion( $asecret, $sid, 'all', null, $now, 'n1' ) )['consent'] );
check( 'trade id carried for a signed-in user', 42 === decode_claims( t2x_bridge_assertion( $asecret, $sid, 'essential', 42, $now, 'n2' ) )['trade_customer_id'] );
check( 'user 0 is not a trade id', null === decode_claims( t2x_bridge_assertion( $asecret, $sid, 'essential', 0, $now, 'n3' ) )['trade_customer_id'] );
check( 'consent label', 'functional' === t2x_bridge_consent_label( true ) && 'essential' === t2x_bridge_consent_label( false ) );

$seen = array();
check( 'round trip: verifier accepts', '' === ref_verify_assertion( $a, $asecret, $now + 1, $seen ) );
check( 'round trip: same assertion again is a replay', 'replayed' === ref_verify_assertion( $a, $asecret, $now + 2, $seen ) );
$seen2 = array();
check( 'round trip: valid at exactly exp', '' === ref_verify_assertion( $a, $asecret, $now + 60, $seen2 ) );
$seen3 = array();
check( 'round trip: expired after 60 s', 'expired' === ref_verify_assertion( $a, $asecret, $now + 61, $seen3 ) );
$seen4 = array();
check( 'round trip: wrong secret refused', 'bad_signature' === ref_verify_assertion( $a, str_repeat( 'z', 48 ), $now, $seen4 ) );
$parts    = explode( '.', $a );
$evil     = t2x_bridge_b64url( (string) json_encode( array( 'trade_customer_id' => 1 ) + $c ) );
$seen5    = array();
check( 'round trip: edited claims refused', 'bad_signature' === ref_verify_assertion( 'v1.' . $evil . '.' . $parts[2], $asecret, $now, $seen5 ) );
$seen6 = array();
check( 'round trip: two turns use two nonces', '' === ref_verify_assertion( t2x_bridge_assertion( $asecret, $sid, 'essential', null, $now, 'aa' ), $asecret, $now, $seen6 )
	&& '' === ref_verify_assertion( t2x_bridge_assertion( $asecret, $sid, 'essential', null, $now, 'bb' ), $asecret, $now, $seen6 ) );
check( 'base64url has no padding or +/', 1 !== preg_match( '/[=+\/]/', $parts[1] ) );

/* --- Codex PR 294 round 1 --- */
check( 'nonce claim outlives the whole acceptance window plus a margin', T2X_BRIDGE_NONCE_TTL >= 2 * T2X_BRIDGE_SKEW + 300 );
check( 'nonce claim key: prefixed hash, never the nonce', 't2x_cn_' . substr( hash( 'sha256', 'nonce-abc-0000000001' ), 0, 32 ) === t2x_bridge_nonce_key( 'nonce-abc-0000000001' ) && strlen( t2x_bridge_nonce_key( str_repeat( 'n', 64 ) ) ) <= 64 );
check( 'nonce claim value: fixed-width expiry', '1794600900' === t2x_bridge_nonce_expiry( 1794600000 ) && '0000000900' === t2x_bridge_nonce_expiry( 0 ) );
check( 'fixed width keeps string order equal to time order', strcmp( t2x_bridge_nonce_expiry( 99 ), t2x_bridge_nonce_expiry( 100000 ) ) < 0 );
check( 'rate: under or at the limit goes on', 0 === t2x_bridge_rate_status( 1, 60 ) && 0 === t2x_bridge_rate_status( 60, 60 ) );
check( 'rate: over the limit is 429', 429 === t2x_bridge_rate_status( 61, 60 ) );
check( 'rate: no Shield counter is 503 (fail closed)', 503 === t2x_bridge_rate_status( null, 60 ) );
$src = (string) file_get_contents( __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-bridge.php' );
check( 'no rate counter of its own (no transient counter, no ff_verify_rate_ok copy)', false === strpos( $src, "'t2x_rl_'" ) && false === strpos( $src, 'set_transient( $key, $n' ) );
check( 'nonce claim is not read-then-write', false === strpos( $src, 'get_transient( $key )' ) && false !== strpos( $src, 'INSERT IGNORE INTO' ) );
check( 'catalogue reads no merged parameters', false === strpos( $src, '->get_param(' ) && 3 === substr_count( $src, '->get_query_params()' ) );
$rl = str_repeat( 'ab', 16 );
check( 'rate-limit id taken from the session', $rl === t2x_bridge_rl_subject( array( 'rl' => $rl ), str_repeat( 'f', 40 ) ) );
check( 'record without a rate-limit id falls back to its storage key', str_repeat( 'f', 20 ) === t2x_bridge_rl_subject( array(), str_repeat( 'f', 40 ) ) && str_repeat( 'f', 20 ) === t2x_bridge_rl_subject( array( 'rl' => 'x' ), str_repeat( 'f', 40 ) ) );
check( 'query param: scalar kept, array or missing is empty', '2' === t2x_bridge_qparam( array( 'limit' => 2 ), 'limit' ) && '' === t2x_bridge_qparam( array( 'q' => array( 'a' ) ), 'q' ) && '' === t2x_bridge_qparam( array(), 'q' ) );

/* --- P2 tools (card C2): live facts --- */
check( 'live ids: list kept in order', array( 3, 1, 2 ) === t2x_bridge_live_ids( '3,1,2' ) );
check( 'live ids: duplicates dropped', array( 5, 6 ) === t2x_bridge_live_ids( '5,6,5' ) );
check( 'live ids: 20 allowed, 21 refused', 20 === count( (array) t2x_bridge_live_ids( implode( ',', range( 1, 20 ) ) ) ) && null === t2x_bridge_live_ids( implode( ',', range( 1, 21 ) ) ) );
check( 'live ids: empty, zero, words, spaces and trailing comma refused', null === t2x_bridge_live_ids( '' ) && null === t2x_bridge_live_ids( '0' ) && null === t2x_bridge_live_ids( 'a,b' ) && null === t2x_bridge_live_ids( '1, 2' ) && null === t2x_bridge_live_ids( '1,' ) );
$view_net = array( 'state' => 'price', 'presentation' => 'net_plus_vat', 'currency' => 'GBP', 'net' => array( '10.00' ), 'gross' => array( '12.00' ) );
$pd       = t2x_bridge_price_display( $view_net, true, "  £10.00 excl. VAT \n VAT £2.00  Total incl. VAT £12.00 " );
check( 'price display: net + VAT leads with the net amount', array( 'amount' => '10.00', 'currency' => 'GBP', 'incl_vat' => false, 'label' => '£10.00 excl. VAT VAT £2.00 Total incl. VAT £12.00' ) === $pd );
$pd2 = t2x_bridge_price_display( array( 'state' => 'price', 'presentation' => 'all_inclusive', 'currency' => 'EUR', 'net' => array( '10.00' ), 'gross' => array( '12.10', '15.00' ) ), true, '€12.10 – €15.00 total price' );
check( 'price display: all-inclusive leads with the (lowest) total, incl. VAT', '12.10' === $pd2['amount'] && true === $pd2['incl_vat'] && 'EUR' === $pd2['currency'] );
check( 'price display: no price is "on enquiry" (null)', null === t2x_bridge_price_display( $view_net, false, 'x' ) && null === t2x_bridge_price_display( null, true, 'x' ) && null === t2x_bridge_price_display( array( 'state' => 'price_on_enquiry' ), true, 'x' ) );
check( 'price display: a zero amount is never a price', null === t2x_bridge_price_display( array( 'state' => 'price', 'presentation' => 'net_plus_vat', 'net' => array( '0.00' ) ), true, '£0.00' ) );
check( 'qty band: out of stock is none', 'none' === t2x_bridge_qty_band( false, true, 50, 1 ) );
check( 'qty band: in stock without a count is ok', 'ok' === t2x_bridge_qty_band( true, false, null, 1 ) );
check( 'qty band: counted zero is none', 'none' === t2x_bridge_qty_band( true, true, 0, 1 ) );
check( 'qty band: under the low line is low, at it ok', 'low' === t2x_bridge_qty_band( true, true, 9, 1 ) && 'ok' === t2x_bridge_qty_band( true, true, 10, 1 ) );
check( 'qty band: under the minimum order is low', 'low' === t2x_bridge_qty_band( true, true, 50, 100 ) && 'ok' === t2x_bridge_qty_band( true, true, 100, 100 ) );
$now_l = 1794600000;
$lr    = t2x_bridge_live_record( array( 'id' => 11, 'purchasable' => true, 'view' => $view_net, 'has_price' => true, 'label' => '£10.00 excl. VAT', 'stock_status' => 'instock', 'in_stock' => true, 'manages_stock' => true, 'qty' => 4321, 'moq' => 0, 'cost' => '3.21', 'supplier' => 'ITScope' ), $now_l );
check( 'live record: fixed keys in order', T2X_BRIDGE_LIVE_KEYS === array_keys( $lr ) );
check( 'live record: values', 11 === $lr['id'] && true === $lr['purchasable'] && false === $lr['price_on_enquiry'] && 'instock' === $lr['stock_status'] && 'ok' === $lr['in_stock_qty_band'] && 1 === $lr['moq'] && gmdate( 'Y-m-d\TH:i:s\Z', $now_l ) === $lr['checked_at'] );
$lj = json_encode( $lr );
check( 'live record: no count, cost or supplier leaves', false === strpos( $lj, '4321' ) && false === strpos( $lj, '3.21' ) && false === stripos( $lj, 'itscope' ) && ! has_key_deep( $lr, 'cost' ) && ! has_key_deep( $lr, 'supplier' ) && ! has_key_deep( $lr, 'qty' ) );
$guest = t2x_bridge_live_record( array( 'id' => 11, 'purchasable' => false, 'view' => $view_net, 'has_price' => true, 'label' => 'x', 'stock_status' => 'instock', 'in_stock' => true ), $now_l );
check( 'live record: a guest sees the price but cannot buy', false === $guest['purchasable'] && '10.00' === $guest['price_display']['amount'] );
$poe = t2x_bridge_live_record( array( 'id' => 12, 'purchasable' => true, 'view' => null, 'has_price' => false, 'stock_status' => 'instock', 'in_stock' => true ), $now_l );
check( 'live record: price on enquiry is never purchasable', true === $poe['price_on_enquiry'] && null === $poe['price_display'] && false === $poe['purchasable'] );
$oos = t2x_bridge_live_record( array( 'id' => 13, 'purchasable' => true, 'view' => $view_net, 'has_price' => true, 'stock_status' => 'outofstock', 'in_stock' => false, 'moq' => 24 ), $now_l );
check( 'live record: out of stock not purchasable, band none, moq kept', false === $oos['purchasable'] && 'none' === $oos['in_stock_qty_band'] && 24 === $oos['moq'] );
check( 'live record: unknown stock status reads as out of stock', 'outofstock' === t2x_bridge_live_record( array( 'stock_status' => 'weird' ), $now_l )['stock_status'] );
check( 'same amount: 12.50 is 12.5', t2x_bridge_same_amount( '12.50', 12.5 ) && t2x_bridge_same_amount( 12, '12.00' ) );
check( 'same amount: a penny off, or not a number, differs', ! t2x_bridge_same_amount( '12.50', '12.51' ) && ! t2x_bridge_same_amount( null, '1' ) && ! t2x_bridge_same_amount( 'abc', 'abc' ) );

/* --- P2 tools: order status --- */
check( 'order number: "#1234" and "1234" read the same', '1234' === t2x_bridge_order_number( '#1234' ) && '1234' === t2x_bridge_order_number( ' 1234 ' ) && '1234' === t2x_bridge_order_number( 1234 ) );
check( 'order number: zero, words, arrays refused', '' === t2x_bridge_order_number( '0' ) && '' === t2x_bridge_order_number( 'abc' ) && '' === t2x_bridge_order_number( array( 1 ) ) && '' === t2x_bridge_order_number( '12a' ) );
$codes = array();
for ( $i = 0; $i < 200; $i++ ) {
	$codes[] = t2x_bridge_order_code_for( str_repeat( 'k', 40 ), bin2hex( random_bytes( 16 ) ), 'test-salt-only' );
}
check( 'order code: always 6 digits, spread out', array() === array_filter( $codes, static function ( $c ) { return 1 !== preg_match( '/^\d{6}$/D', $c ); } ) && count( array_unique( $codes ) ) > 190 );
check( 'order code: the same nonce and key give the same code (the mail job derives it again), another nonce another code',
	t2x_bridge_order_code_for( 'k1', 'n1', 's' ) === t2x_bridge_order_code_for( 'k1', 'n1', 's' ) && t2x_bridge_order_code_for( 'k1', 'n1', 's' ) !== t2x_bridge_order_code_for( 'k1', 'n2', 's' ) && t2x_bridge_order_code_for( 'k1', 'n1', 's' ) !== t2x_bridge_order_code_for( 'k1', 'n1', 'other-salt' ) );
$salt = 'test-salt-only';
$okey = str_repeat( 'k', 40 );
$h    = t2x_bridge_order_code_hash( '123456', $okey, $salt );
check( 'code hash: bound to order and session, never the code', $h !== t2x_bridge_order_code_hash( '123456', str_repeat( 'j', 40 ), $salt ) && false === strpos( $h, '123456' ) && 64 === strlen( $h ) );
check( 'email match ignores case and spaces', t2x_bridge_email_matches( 'Buyer@Example.com', ' buyer@example.COM ' ) );
check( 'email mismatch and empty billing email refused', ! t2x_bridge_email_matches( 'buyer@example.com', 'other@example.com' ) && ! t2x_bridge_email_matches( '', '' ) && ! t2x_bridge_email_matches( '', 'x@y.z' ) );
$rec = array( 'h' => $h, 'exp' => $now_l + 600 );
check( 'code: right code accepted', '' === t2x_bridge_order_code_problem( $rec, '123456', $okey, $salt, $now_l, true ) );
check( 'code: wrong code refused', 'wrong_code' === t2x_bridge_order_code_problem( $rec, '654321', $okey, $salt, $now_l, true ) );
check( 'code: malformed code refused', 'wrong_code' === t2x_bridge_order_code_problem( $rec, '12345', $okey, $salt, $now_l, true ) );
check( 'code: other session (other key) refused', 'wrong_code' === t2x_bridge_order_code_problem( $rec, '123456', str_repeat( 'j', 40 ), $salt, $now_l, true ) );
check( 'code: valid at its last second, expired after 10 minutes', '' === t2x_bridge_order_code_problem( $rec, '123456', $okey, $salt, $now_l + 600, true ) && 'expired' === t2x_bridge_order_code_problem( $rec, '123456', $okey, $salt, $now_l + 601, true ) );
check( 'code: no attempt slot left, even the right code fails', 'too_many_tries' === t2x_bridge_order_code_problem( $rec, '123456', $okey, $salt, $now_l, false ) );
check( 'code: no record, or the no-match record, never verifies', 'no_code' === t2x_bridge_order_code_problem( false, '123456', $okey, $salt, $now_l, true ) && 'no_code' === t2x_bridge_order_code_problem( array( 'h' => '', 'exp' => $now_l + 600 ), '123456', $okey, $salt, $now_l, true ) );
check( 'code guard key: the code hash, or a keyed stand-in when there is no code', $h === t2x_bridge_code_guard_key( $rec, $okey, $salt ) && 64 === strlen( t2x_bridge_code_guard_key( false, $okey, $salt ) ) && t2x_bridge_code_guard_key( false, $okey, $salt ) === t2x_bridge_code_guard_key( array( 'h' => '' ), $okey, $salt ) );
check( 'attempt row: claim expiry first (fixed width), count 0 last; expired rows sort below "now" for the clean-up', '17946009000' === t2x_bridge_attempt_row( 1794600000 ) && strcmp( t2x_bridge_attempt_row( 1794600000 ), sprintf( '%010d', 1794600901 ) ) < 0 && strcmp( t2x_bridge_attempt_row( 1794600000 ), sprintf( '%010d', 1794600899 ) ) > 0 );
check( 'tracking: number and carrier only, custom carrier first, blanks dropped', array( array( 'number' => 'JD0001', 'carrier' => 'DHL Express' ), array( 'number' => 'X2', 'carrier' => 'dhl' ) ) === t2x_bridge_tracking( array(
	array( 'tracking_number' => 'JD0001', 'custom_tracking_provider' => 'DHL Express', 'tracking_provider' => '', 'date_shipped' => 1 ),
	array( 'tracking_number' => 'X2', 'tracking_provider' => 'dhl' ),
	array( 'tracking_number' => '' ),
	'junk',
) ) && array() === t2x_bridge_tracking( '' ) );
$ov = t2x_bridge_order_view( array( 'number' => '1001', 'status' => 'processing', 'status_label' => 'Processing', 'created' => $now_l, 'paid' => $now_l + 60, 'completed' => null,
	'billing_address' => '1 High St', 'shipping_address' => '2 Low St', 'payment_method' => 'stripe', 'total' => '99.00', 'email' => 'buyer@example.com', 'tracking' => array() ) );
check( 'order view: fixed keys in order', T2X_BRIDGE_ORDER_KEYS === array_keys( $ov ) );
check( 'order view: dates in UTC, missing date is null', gmdate( 'Y-m-d\TH:i:s\Z', $now_l ) === $ov['date_created'] && null === $ov['date_completed'] );
$oj = json_encode( $ov );
check( 'order view: no address, payment, price or email', false === strpos( $oj, 'High St' ) && false === strpos( $oj, 'Low St' ) && false === strpos( $oj, 'stripe' ) && false === strpos( $oj, '99.00' ) && false === strpos( $oj, '@' ) );

/* --- P2 tools: cart confirmation token --- */
function make_cart_token( string $secret, array $claims ): string {
	$p = t2x_bridge_b64url( (string) json_encode( $claims, JSON_UNESCAPED_SLASHES ) );
	return 'v1.' . $p . '.' . hash_hmac( 'sha256', $p, $secret );
}
$cs   = str_repeat( 'a', 48 );   // test value only
$sidc = str_repeat( 'd', 32 );
$cc   = array( 'sid' => $sidc, 'product_id' => 11, 'qty' => 2, 'price_shown' => '400.00', 'exp' => $now_l + 300, 'jti' => 'jti-000000000000001' );
$tok  = make_cart_token( $cs, $cc );
$jtis = nonce_store();
list( $why, $got ) = t2x_bridge_cart_token_check( $tok, $cs, $sidc, $now_l, $jtis );
check( 'cart token: genuine token accepted with its claims', '' === $why && $cc === $got );
check( 'cart token: replay refused', 'replayed' === t2x_bridge_cart_token_check( $tok, $cs, $sidc, $now_l, $jtis )[0] );
check( 'cart token: wrong secret refused', 'bad_signature' === t2x_bridge_cart_token_check( $tok, str_repeat( 'z', 48 ), $sidc, $now_l, nonce_store() )[0] );
$tp = explode( '.', $tok );
check( 'cart token: edited claims refused', 'bad_signature' === t2x_bridge_cart_token_check( 'v1.' . t2x_bridge_b64url( (string) json_encode( array( 'qty' => 200 ) + $cc ) ) . '.' . $tp[2], $cs, $sidc, $now_l, nonce_store() )[0] );
check( 'cart token: another session refused', 'wrong_session' === t2x_bridge_cart_token_check( $tok, $cs, str_repeat( 'e', 32 ), $now_l, nonce_store() )[0] && 'wrong_session' === t2x_bridge_cart_token_check( $tok, $cs, '', $now_l, nonce_store() )[0] );
check( 'cart token: expired refused, valid at exp', 'expired' === t2x_bridge_cart_token_check( $tok, $cs, $sidc, $now_l + 301, nonce_store() )[0] && '' === t2x_bridge_cart_token_check( $tok, $cs, $sidc, $now_l + 300, nonce_store() )[0] );
check( 'cart token: exp more than 10 minutes ahead refused, exactly 10 accepted', 'exp_too_far' === t2x_bridge_cart_token_check( make_cart_token( $cs, array( 'exp' => $now_l + 601 ) + $cc ), $cs, $sidc, $now_l, nonce_store() )[0]
	&& '' === t2x_bridge_cart_token_check( make_cart_token( $cs, array( 'exp' => $now_l + 600 ) + $cc ), $cs, $sidc, $now_l, nonce_store() )[0] );
$jt2 = nonce_store();
t2x_bridge_cart_token_check( make_cart_token( str_repeat( 'z', 48 ), $cc ), $cs, $sidc, $now_l, $jt2 );
t2x_bridge_cart_token_check( $tok, $cs, str_repeat( 'e', 32 ), $now_l, $jt2 );
check( 'cart token: a forged or foreign token does not use up the jti', '' === t2x_bridge_cart_token_check( $tok, $cs, $sidc, $now_l, $jt2 )[0] );
check( 'cart token: malformed refused', 'malformed' === t2x_bridge_cart_token_check( 'v2.' . $tp[1] . '.' . $tp[2], $cs, $sidc, $now_l, nonce_store() )[0] && 'malformed' === t2x_bridge_cart_token_check( '', $cs, $sidc, $now_l, nonce_store() )[0] );
check( 'cart token: bad claims refused (qty 0, no jti, price not a number, product id a string)',
	'claims' === t2x_bridge_cart_token_check( make_cart_token( $cs, array( 'qty' => 0 ) + $cc ), $cs, $sidc, $now_l, nonce_store() )[0]
	&& 'claims' === t2x_bridge_cart_token_check( make_cart_token( $cs, array_diff_key( $cc, array( 'jti' => 1 ) ) ), $cs, $sidc, $now_l, nonce_store() )[0]
	&& 'claims' === t2x_bridge_cart_token_check( make_cart_token( $cs, array( 'price_shown' => 'free' ) + $cc ), $cs, $sidc, $now_l, nonce_store() )[0]
	&& 'claims' === t2x_bridge_cart_token_check( make_cart_token( $cs, array( 'product_id' => '11' ) + $cc ), $cs, $sidc, $now_l, nonce_store() )[0] );
check( 'cart token: short secret means not configured', 'not_configured' === t2x_bridge_cart_token_check( $tok, 'short', $sidc, $now_l, nonce_store() )[0] );
check( 'cart token: jti claims are namespaced apart from catalogue nonces', t2x_bridge_nonce_key( 'cart|jti-000000000000001' ) !== t2x_bridge_nonce_key( 'jti-000000000000001' ) );
check( 'base64url decode round trip, junk refused', '{"a":1}' === t2x_bridge_b64url_decode( t2x_bridge_b64url( '{"a":1}' ) ) && null === t2x_bridge_b64url_decode( 'a+b/' ) && null === t2x_bridge_b64url_decode( '' ) );

/* --- P2 tools: erasure URL and Shield route rules --- */
check( 'forget URL beside the turn URL', 'https://assistant.test/assistant/forget' === t2x_bridge_sibling_url( 'https://assistant.test/assistant/turn', 'forget' ) && 'https://a.test:8443/forget' === t2x_bridge_sibling_url( 'https://a.test:8443/turn?x=1', 'forget' ) );
check( 'forget URL refused for http or a URL not ending in /turn', '' === t2x_bridge_sibling_url( 'http://assistant.test/assistant/turn', 'forget' ) && '' === t2x_bridge_sibling_url( 'https://assistant.test/assistant/turns', 'forget' ) && '' === t2x_bridge_sibling_url( 'nonsense', 'forget' ) );
foreach ( array( '/t2x-assistant/v1/order/request-code', '/t2x-assistant/v1/order/verify', '/t2x-assistant/v1/cart/confirm', '/t2x-assistant/v1/forget' ) as $tool_route ) {
	check( "Shield: $tool_route is not an agent route nor a public form", ! exsel_shield_agent_route( $tool_route ) && ! exsel_shield_rest_form_route( $tool_route, 'POST' ) );
}
check( 'Shield: /live is not an agent route', ! exsel_shield_agent_route( '/t2x-catalogue/v1/live' ) );
check( 'tool routes reuse the session gate and the forwarder (no second copy)', 1 === substr_count( $src, "get_transient( 't2x_as_' . \$skey )" ) && 1 === substr_count( $src, 'wp_remote_post(' ) );
check( 'tool routes read JSON bodies, never merged parameters', false === strpos( $src, '->get_param(' ) );


/* WP2 Part A: pure contracts, written before implementation.
 * Inject the platform-owned profile; this harness deliberately has no WordPress filters. */
$profile = t2x_envision_negotiation_profile('');
check('pure harness has no WordPress filter stub', !function_exists('apply_filters'));
foreach (array(array(), array_diff_key($profile, array('currency'=>true))) as $invalid_profile) {
    try {
        t2x_bridge_pricing_agent_stub(array('shown_price'=>'100.00','qty'=>1), $invalid_profile);
        check('invalid injected profile fails closed', false);
    } catch (UnexpectedValueException $e) {
        check('invalid injected profile fails closed', true);
    }
}
try {
    t2x_bridge_pricing_agent_stub(array('workspace_id'=>'other'), $profile);
    check('injected profile cannot cross workspaces', false);
} catch (UnexpectedValueException $e) {
    check('injected profile cannot cross workspaces', true);
}
try {
    t2x_bridge_probe_assess(array(), '1.00', $now_l, array());
    check('probe invalid injected profile fails closed', false);
} catch (UnexpectedValueException $e) {
    check('probe invalid injected profile fails closed', true);
}
$r = array( 'shown_price' => '100.00', 'qty' => 1, 'offered_price' => '99.00', 'pay_method' => 'card', 'probe_alarm' => false );
check( 'B024 B032 G14 stub accepts without private pricing fields', array( 'decision'=>'accepted', 'amount'=>'99.00' ) === t2x_bridge_pricing_agent_stub( $r, $profile ) );
check('R19 null offer stub needs approval only', array('decision'=>'needs_approval') === t2x_bridge_pricing_agent_stub(array('offered_price'=>null)+$r,$profile));
check( 'G16 lot over 5000 needs approval', 'needs_approval' === t2x_bridge_pricing_agent_stub( array( 'qty'=>51 ) + $r, $profile )['decision'] );
check( 'G14 probe refuses', 'needs_approval' === t2x_bridge_pricing_agent_stub( array( 'probe_alarm'=>true ) + $r, $profile )['decision'] );
check( 'B032 counter rounded to pence', '98.50' === t2x_bridge_pricing_agent_stub( array( 'offered_price'=>'50.00' ) + $r, $profile )['amount'] );
foreach(array('bank_transfer','card','paypal') as $method) { check('B059 B062 same stub price '.$method, array('decision'=>'accepted','amount'=>'99.00')===t2x_bridge_pricing_agent_stub(array('pay_method'=>$method)+$r,$profile)); }
check( 'G14 stub never exposes floor cost margin', ! preg_match( '/floor|cost|margin/i', json_encode( t2x_bridge_pricing_agent_stub( $r, $profile ) ) ) );
$h = array( array('t'=>$now_l-30,'offer'=>'100.00'), array('t'=>$now_l-20,'offer'=>'99.00'), array('t'=>$now_l-10,'offer'=>'98.00') );
check( 'G14 two narrowing offers no alarm', ! t2x_bridge_probe_assess( array_slice($h,0,2), '98.00', $now_l, $profile )['alarm'] );
check( 'G14 three narrowing offers alarm', t2x_bridge_probe_assess( $h, '97.00', $now_l, $profile )['alarm'] );
check( 'G14 seven day window expires', ! t2x_bridge_probe_assess( array(array('t'=>$now_l-604801,'offer'=>'100.00')), '1.00', $now_l, $profile )['alarm'] );
$qc = array('sid'=>$sidc,'qid'=>'12345678-1234-4234-8234-123456789abc','product_id'=>11,'qty'=>2,'unit'=>'98.50','exp'=>$now_l+86400,'jti'=>'quote-00000000000001','settings'=>array('expiry_hours'=>$profile['expiry_hours']));
$qt = t2x_bridge_quote_token_make($cs,$qc);
$qseen = nonce_store();
check( 'B045 B046 signed quote accepted', '' === t2x_bridge_quote_token_check($qt,$cs,$sidc,$now_l,$qseen)[0] );
check( 'G12 quote replay refused', 'replayed' === t2x_bridge_quote_token_check($qt,$cs,$sidc,$now_l,$qseen)[0] );
check( 'G12 quote wrong sid', 'wrong_session' === t2x_bridge_quote_token_check($qt,$cs,'wrong',$now_l,nonce_store())[0] );
check( 'G12 quote expired', 'expired' === t2x_bridge_quote_token_check($qt,$cs,$sidc,$now_l+86401,nonce_store())[0] );
check( 'G12 24 hour cap', 'exp_too_far' === t2x_bridge_quote_token_check(t2x_bridge_quote_token_make($cs,array('exp'=>$now_l+86401)+$qc),$cs,$sidc,$now_l,nonce_store())[0] );
check( 'G12 quote tamper', 'bad_signature' === t2x_bridge_quote_token_check(substr($qt,0,-1).(substr($qt,-1)==='a'?'b':'a'),$cs,$sidc,$now_l,nonce_store())[0] );

/* SPINE no-hardcoded-limit: defaults belong only in the accessor. */
$core_start=strpos($src,'function t2x_bridge_pricing_agent_stub(');
$core_end=strpos($src,'function t2x_bridge_quote_token_make(',$core_start);
$core_source=substr($src,$core_start,$core_end-$core_start);
check('SPINE no-hardcoded-limit source guard', !preg_match('/(?<![A-Za-z0-9_])(?:5000|604800|0\.985|0\.95)(?![A-Za-z0-9_])/', $core_source) && strpos($core_source,'$pct > 2')===false);


foreach(array(1.0,1.2) as $basis) {
 check('review tier uses actual subtotal basis '.$basis, t2x_bridge_quote_line_adjustment(199.0,2,98.5,9000,$basis)===array(2.0));
 check('review below agreed refuses basis '.$basis, t2x_bridge_quote_line_adjustment(190.0,2,98.5,9000,$basis)===null);
 check('review missing floor refuses basis '.$basis, t2x_bridge_quote_line_adjustment(200.0,2,98.5,null,$basis)===null);
 check('review effective rounded amount floor basis '.$basis, t2x_bridge_quote_line_adjustment(19.99,2,9.996,(int)(1000*$basis),$basis)===null);
 check('review exact floor boundary basis '.$basis, t2x_bridge_quote_line_adjustment(20.0,2,10.0,(int)(1000*$basis),$basis)===array(0.0));
}
check('N2 fractional line must not round up to floor', t2x_bridge_quote_line_adjustment(9.999,1,9.999,1000,1.0)===null);
foreach(array(7,9,11) as $qty) {
 check('N2 repeating line accepts qty '.$qty, t2x_bridge_quote_line_adjustment(600.07,$qty,600.07/$qty, (int)floor(600.07*120/$qty),1.2)!==null);
 check('N2 discounted repeating line accepts qty '.$qty, t2x_bridge_quote_line_adjustment(700.0,$qty,600.07/$qty, (int)floor(600.07*120/$qty),1.2)!==null);
 check('N2 repeating line below floor qty '.$qty, t2x_bridge_quote_line_adjustment(600.07,$qty,600.07/$qty, (int)floor(600.07*120/$qty)+1,1.2)===null);
}
echo json_encode( array( 'runs' => $runs, 'fails' => $fails, 'network' => 'none' ) ), "\n";
exit( $fails ? 1 : 0 );
