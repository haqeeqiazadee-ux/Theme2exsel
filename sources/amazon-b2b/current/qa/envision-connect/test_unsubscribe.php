<?php
/**
 * Offline test for envision-unsubscribe.php (stubbed WordPress).
 * Run: php qa/envision-connect/test_unsubscribe.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
define( 'HOUR_IN_SECONDS', 3600 );
define( 'ARRAY_A', 'ARRAY_A' );
define( 'PHP_URL_PATH_STUB', PHP_URL_PATH );

$GLOBALS['qa'] = array( 'actions' => array(), 'options' => array(), 'transients' => array(), 'routes' => array() );

function add_action( $tag, $cb, $prio = 10 ) { $GLOBALS['qa']['actions'][ $tag ][] = array( $cb, $prio ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_url( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function get_option( $name, $default = false ) { return $GLOBALS['qa']['options'][ $name ] ?? $default; }
function add_option( $name, $value, $dep = '', $autoload = 'yes' ) {
	if ( ! empty( $GLOBALS['qa']['fail_insert'] ) ) {
		return false;
	}
	if ( array_key_exists( $name, $GLOBALS['qa']['options'] ) ) {
		return false;
	}
	$GLOBALS['qa']['options'][ $name ] = $value;
	return true;
}
function get_transient( $k ) { return $GLOBALS['qa']['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $ttl ) { $GLOBALS['qa']['transients'][ $k ] = $v; return true; }
function register_rest_route( $ns, $route, $args ) { $GLOBALS['qa']['routes'][ $ns . $route ] = $args; }
class WP_Error {
	public $code;
	public $message;
	public $data;
	public function __construct( $code = '', $message = '', $data = '' ) { $this->code = $code; $this->message = $message; $this->data = $data; }
}
class WP_REST_Request {
	private $headers;
	public function __construct( array $headers = array() ) { $this->headers = $headers; }
	public function get_header( $key ) { return $this->headers[ $key ] ?? null; }
}
class WP_REST_Response {
	public $data;
	public $headers = array();
	public function __construct( $data ) { $this->data = $data; }
	public function header( $k, $v ) { $this->headers[ $k ] = $v; }
}
class FakeWpdb {
	public $options = 'wp_options';
	public function esc_like( $s ) { return addcslashes( $s, '_%\\' ); }
	public function prepare( $sql, ...$args ) { return array( $sql, $args ); }
	private function matching( $like ) {
		$prefix = rtrim( str_replace( '\\', '', $like ), '%' );
		return array_filter( $GLOBALS['qa']['options'], static function ( $k ) use ( $prefix ) { return 0 === strpos( $k, $prefix ); }, ARRAY_FILTER_USE_KEY );
	}
	public function get_var( $q ) { return count( $this->matching( $q[1][0] ) ); }
	public function get_results( $q, $mode ) {
		$rows = array();
		foreach ( $this->matching( $q[1][0] ) as $k => $v ) {
			$rows[] = array( 'option_name' => $k, 'option_value' => $v );
		}
		return array_slice( $rows, 0, (int) $q[1][1] );
	}
}
$GLOBALS['wpdb'] = new FakeWpdb();

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-unsubscribe.php';

$fails = 0;
function check( string $name, bool $ok ): void {
	global $fails;
	if ( ! $ok ) {
		$fails++;
		echo "FAIL $name\n";
	}
}

$tok  = str_repeat( 'a1', 16 );
$tok2 = str_repeat( 'b2', 16 );

// Token validation: exactly 32 lower-case hex.
check( 'valid token', envision_unsub_valid_token( $tok ) );
foreach ( array( '', 'short', strtoupper( $tok ), $tok . 'x', str_repeat( 'g', 32 ), array( $tok ), null ) as $bad ) {
	check( 'invalid token rejected: ' . json_encode( $bad ), ! envision_unsub_valid_token( $bad ) );
}

// GET shows a confirm page and changes nothing.
$r = envision_unsub_handle( 'GET', array( 't' => $tok ), array(), '1.2.3.4' );
check( 'GET 200', 200 === $r['status'] );
check( 'GET has a POST form with the token', false !== strpos( $r['body'], 'method="post"' ) && false !== strpos( $r['body'], 'value="' . $tok . '"' ) );
check( 'GET records nothing', array() === $GLOBALS['qa']['options'] );
check( 'HEAD records nothing', 200 === envision_unsub_handle( 'HEAD', array( 't' => $tok ), array(), '1.2.3.4' )['status'] && array() === $GLOBALS['qa']['options'] );
check( 'page is noindex', false !== strpos( $r['body'], 'noindex' ) );

// Bad or missing token: 400, nothing recorded, token never echoed unescaped.
$r = envision_unsub_handle( 'POST', array( 't' => '"><script>x</script>' ), array( 'confirm' => '1' ), '1.2.3.4' );
check( 'bad token 400', 400 === $r['status'] && false === strpos( $r['body'], '<script>x' ) && array() === $GLOBALS['qa']['options'] );
check( 'missing token 400', 400 === envision_unsub_handle( 'POST', array(), array( 'confirm' => '1' ), '1.2.3.4' )['status'] );

// POST without confirm or one-click marker: refused.
check( 'blind POST refused', 400 === envision_unsub_handle( 'POST', array( 't' => $tok ), array(), '1.2.3.4' )['status'] && array() === $GLOBALS['qa']['options'] );

// RFC 8058 one-click: token in the query string, body List-Unsubscribe=One-Click.
$r = envision_unsub_handle( 'POST', array( 't' => $tok ), array( 'List-Unsubscribe' => 'One-Click' ), '1.2.3.4' );
check( 'one-click 200', 200 === $r['status'] );
check( 'one-click recorded', isset( $GLOBALS['qa']['options'][ ENVISION_UNSUB_PREFIX . $tok ] ) );
// Confirm button: token in the body.
$r = envision_unsub_handle( 'POST', array(), array( 't' => $tok2, 'confirm' => '1' ), '1.2.3.4' );
check( 'confirm button 200 and recorded', 200 === $r['status'] && isset( $GLOBALS['qa']['options'][ ENVISION_UNSUB_PREFIX . $tok2 ] ) );
// Idempotent.
$before = $GLOBALS['qa']['options'][ ENVISION_UNSUB_PREFIX . $tok ];
check( 'repeat POST 200, one row', 200 === envision_unsub_handle( 'POST', array( 't' => $tok ), array( 'confirm' => '1' ), '1.2.3.4' )['status'] && $before === $GLOBALS['qa']['options'][ ENVISION_UNSUB_PREFIX . $tok ] && 2 === envision_unsub_count() );
check( 'other methods 405 with Allow', 405 === envision_unsub_handle( 'PUT', array( 't' => $tok ), array(), '1.2.3.4' )['status'] );

// The list: opaque tokens only, version 1; foreign options and malformed names are not listed.
$GLOBALS['qa']['options']['blogname']                          = 'x';
$GLOBALS['qa']['options'][ ENVISION_UNSUB_PREFIX . 'NOT-HEX' ] = 'x';
$list = envision_unsub_list();
check( 'list v1', 1 === $list['v'] );
check( 'list has both tokens', array( $tok, $tok2 ) === array_column( $list['tokens'], 't' ) );
check( 'list timestamps look like UTC Z', 1 === preg_match( '/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/', $list['tokens'][0]['ts'] ) );
check( 'list carries nothing else', array( 't', 'ts' ) === array_keys( $list['tokens'][0] ) );

// Rate limit per IP (a different IP is unaffected).
$GLOBALS['qa']['transients'] = array();
$ok = 0;
for ( $i = 0; $i < ENVISION_UNSUB_RATE_MAX + 5; $i++ ) {
	$t = sprintf( '%032x', $i + 1000 );
	if ( 200 === envision_unsub_handle( 'POST', array( 't' => $t ), array( 'confirm' => '1' ), '9.9.9.9' )['status'] ) {
		$ok++;
	}
}
check( 'rate limit stops one IP at the cap', ENVISION_UNSUB_RATE_MAX === $ok );
$r = envision_unsub_handle( 'POST', array( 't' => $tok ), array( 'confirm' => '1' ), '9.9.9.9' );
check( 'limited IP gets 429 with Retry-After', 429 === $r['status'] && isset( $r['headers']['Retry-After'] ) );
check( 'another IP still works', 200 === envision_unsub_handle( 'POST', array( 't' => sprintf( '%032x', 5 ) ), array( 'confirm' => '1' ), '8.8.8.8' )['status'] );

// Hard cap: a real unsubscribe is told to reply STOP (503), never silently dropped.
$GLOBALS['qa']['options'] = array();
$GLOBALS['qa']['transients'] = array();
for ( $i = 0; $i < ENVISION_UNSUB_MAX; $i++ ) {
	$GLOBALS['qa']['options'][ ENVISION_UNSUB_PREFIX . sprintf( '%032x', $i ) ] = 'x';
}
$r = envision_unsub_handle( 'POST', array( 't' => $tok ), array( 'confirm' => '1' ), '7.7.7.7' );
check( 'full list gives 503 and a STOP instruction', 503 === $r['status'] && false !== strpos( $r['body'], 'STOP' ) );
check( 'existing token still reports success when full', 200 === envision_unsub_handle( 'POST', array( 't' => sprintf( '%032x', 3 ) ), array( 'confirm' => '1' ), '7.7.7.7' )['status'] );

// A failed database insert is never reported as success: the person is told to reply STOP.
$GLOBALS['qa']['options']    = array();
$GLOBALS['qa']['transients'] = array();
$GLOBALS['qa']['fail_insert'] = true;
$r = envision_unsub_handle( 'POST', array( 't' => $tok ), array( 'confirm' => '1' ), '6.6.6.6' );
check( 'failed insert gives 503 and a STOP instruction, not success', 503 === $r['status'] && false !== strpos( $r['body'], 'STOP' ) && false === strpos( $r['body'], 'You are unsubscribed' ) );
check( 'failed insert recorded nothing', array() === $GLOBALS['qa']['options'] );
$GLOBALS['qa']['fail_insert'] = false;

// Hooks: the request handler runs first on init; the list route needs the sync key (QAFIX 3 Dec 2026: it was public).
$init = $GLOBALS['qa']['actions']['init'] ?? array();
check( 'one init hook at priority 0', 1 === count( $init ) && 0 === $init[0][1] );
( $GLOBALS['qa']['actions']['rest_api_init'][0][0] )();
$route = $GLOBALS['qa']['routes']['envision/v1/unsub-list'] ?? null;
check( 'list route registered, GET only', is_array( $route ) && 'GET' === $route['methods'] );
check( 'list route is not public (no __return_true)', isset( $route['permission_callback'] ) && '__return_true' !== $route['permission_callback'] && is_callable( $route['permission_callback'] ) );
$resp = $route['callback']();
check( 'list response is no-store', 'no-store' === $resp->headers['Cache-Control'] && 1 === $resp->data['v'] );

$perm   = $route['permission_callback'];
$status = static function ( $r ) { return $r instanceof WP_Error ? $r->data['status'] : true; };
$key    = 'qa-sync-key-0123456789abcdef0123456789abcdef';
// Negative controls. No key configured on the site: closed for everyone, even with a header.
check( 'no key configured: anonymous refused 403', 403 === $status( $perm( new WP_REST_Request() ) ) );
check( 'no key configured: a header does not open it', 403 === $status( $perm( new WP_REST_Request( array( 'x_envision_sync_key' => $key ) ) ) ) );
define( 'ENVISION_UNSUB_SYNC_KEY_SHA256', hash( 'sha256', $key ) );
check( 'anonymous (no header) refused 401', 401 === $status( $perm( new WP_REST_Request() ) ) );
check( 'empty header refused 401', 401 === $status( $perm( new WP_REST_Request( array( 'x_envision_sync_key' => '' ) ) ) ) );
check( 'wrong key refused 403', 403 === $status( $perm( new WP_REST_Request( array( 'x_envision_sync_key' => $key . 'x' ) ) ) ) );
check( 'the stored hash itself is not accepted as the key', 403 === $status( $perm( new WP_REST_Request( array( 'x_envision_sync_key' => hash( 'sha256', $key ) ) ) ) ) );
check( 'a query-string key is ignored (header only)', 401 === $status( $perm( new WP_REST_Request() ) ) );
check( 'correct key allowed', true === $perm( new WP_REST_Request( array( 'x_envision_sync_key' => $key ) ) ) );

echo $fails ? "FAILED: $fails\n" : "OK\n";
exit( $fails ? 1 : 0 );
