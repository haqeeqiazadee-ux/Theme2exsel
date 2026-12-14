<?php
/**
 * Renders one front-end page with the REAL Exsel Consent mu-plugin and the REAL Envision Google tag mu-plugin (WordPress
 * stubbed), for the browser consent proof in qa/envision-connect/consent_browser_proof.py (ruling R2, 2 Dec 2026).
 * Usage: php consent_harness.php <out.html>      The ids below are fake test ids; nothing here talks to Google.
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
$GLOBALS['xs_actions']  = array();
$GLOBALS['xs_filters']  = array();
$GLOBALS['xs_options']  = array(
	'envision_gtag_ga4'       => 'G-TESTGA4001',
	'envision_gtag_ads'       => 'AW-100000001',
	'envision_gtag_ads_lead'  => 'LeadLabel01',
	'envision_gtag_ads_signup' => 'SignupLabel1',
);
function add_action( $h, $cb, $p = 10, $a = 1 ) { $GLOBALS['xs_actions'][ $h ][] = array( $cb, $p ); }
function add_filter( $h, $cb, $p = 10, $a = 1 ) { $GLOBALS['xs_filters'][ $h ][] = array( $cb, $p ); }
function apply_filters( $h, $v ) {
	foreach ( $GLOBALS['xs_filters'][ $h ] ?? array() as $f ) {
		$v = $f[0]( $v );
	}
	return $v;
}
function is_admin() { return false; }
function wp_doing_ajax() { return false; }
function wp_doing_cron() { return false; }
function is_feed() { return false; }
function is_embed() { return false; }
function is_ssl() { return true; }
function wp_script_is( $h, $s ) { return false; }
function get_option( $k, $d = '' ) { $c = xs_claims(); return $c[ $k ] ?? $GLOBALS['xs_options'][ $k ] ?? $d; }
function get_privacy_policy_url() { return 'https://shop.example/privacy-policy/'; }
function get_bloginfo( $k ) { return 'Test Shop'; }
function wp_specialchars_decode( $s, $q = 0 ) { return html_entity_decode( (string) $s, ENT_QUOTES ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_url( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_js( $s ) { return addslashes( (string) $s ); }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function wp_unslash( $v ) { return $v; }
function sanitize_key( $s ) { return preg_replace( '/[^a-z0-9_\-]/', '', strtolower( (string) $s ) ); }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function wc_get_product( $id ) { return null; }
function wp_salt( $scheme = 'auth' ) { return 'harness-salt-' . $scheme; }
/* The server's claim rows live in a file so they outlive one PHP process, as the options table does on the live site. */
$GLOBALS['xs_claims_file'] = getenv( 'XS_CLAIMS' ) ?: ( sys_get_temp_dir() . '/xs_claims.json' );
function xs_claims(): array { return is_file( $GLOBALS['xs_claims_file'] ) ? (array) json_decode( (string) file_get_contents( $GLOBALS['xs_claims_file'] ), true ) : array(); }
function add_option( $k, $v, $dep = '', $autoload = 'yes' ) {
	$c = xs_claims();
	if ( isset( $c[ $k ] ) ) { return false; }
	$c[ $k ] = $v;
	file_put_contents( $GLOBALS['xs_claims_file'], json_encode( $c ) );
	return true;
}
function rest_url( $p = '' ) { return 'https://shop.example/wp-json/' . ltrim( $p, '/' ); }
class WP_REST_Response { public $data; function __construct( $d = null ) { $this->data = $d; } function header( $k, $v ) {} }
function register_rest_route( $ns, $r, $a ) {}
function do_action( $hook, ...$a ) {}

$root = dirname( __DIR__, 2 );
require $root . '/security/exsel-consent/mu/exsel-consent.php';
require $root . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-google-tag.php';

function xs_run( string $hook ): string {
	$list = $GLOBALS['xs_actions'][ $hook ] ?? array();
	usort( $list, static fn( $a, $b ) => $a[1] <=> $b[1] );
	ob_start();
	foreach ( $list as $a ) {
		$a[0]();
	}
	return (string) ob_get_clean();
}

/* --mint <out> <spec.json>: seal the queue entries in spec.json with the real plugin and write the cookie value (base64 JSON). */
if ( ( $argv[1] ?? '' ) === '--mint' ) {
	$entries = array_map( 'envision_gtag_seal', (array) json_decode( (string) file_get_contents( $argv[3] ), true ) );
	file_put_contents( $argv[2], base64_encode( (string) json_encode( $entries ) ) );
	exit( 0 );
}
/* --gtq <queue-cookie-file> <consent-cookie>: what the uncached endpoint answers for a browser that sends these cookies (JSON on stdout). */
if ( ( $argv[1] ?? '' ) === '--gtq' ) {
	if ( is_file( $argv[2] ?? '' ) ) {
		$_COOKIE[ ENVISION_GTAG_QUEUE ] = trim( (string) file_get_contents( $argv[2] ) );
	}
	if ( isset( $argv[3] ) && '' !== $argv[3] ) {
		$_COOKIE['xs_consent'] = $argv[3];
	}
	echo json_encode( envision_gtag_events_response()->data );
	exit( 0 );
}
/* Optional argv[2]: file holding a queue cookie value the visitor's browser sends with the request. */
if ( isset( $argv[2] ) && is_file( $argv[2] ) ) {
	$_COOKIE[ ENVISION_GTAG_QUEUE ] = trim( (string) file_get_contents( $argv[2] ) );
}
$head   = xs_run( 'wp_head' );
$footer = xs_run( 'wp_footer' );
$html   = "<!doctype html><html><head><meta charset=\"utf-8\"><title>consent harness</title>\n" . $head . "</head><body><h1>Harness page</h1>\n" . $footer . "</body></html>\n";
file_put_contents( $argv[1] ?? 'php://stdout', $html );
