<?php
/**
 * Renders one front-end page with the REAL Exsel Consent mu-plugin and the REAL Envision OpenAI Ads pixel mu-plugin (WordPress
 * stubbed), for qa/envision-connect/openai_pixel_browser_proof.py (ruling R2, 2 Dec 2026). Nothing here talks to OpenAI.
 * Usage: php openai_pixel_harness.php <out.html> [order|lead]    "order" renders the order-received page of a stub order,
 * "lead" the trade-enquiry confirmation page of a recorded, mailed ENQ id.
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
$GLOBALS['xs_actions'] = array();
$GLOBALS['xs_filters'] = array();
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
function get_option( $k, $d = '' ) { return $d; }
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
function sanitize_text_field( $v ) { return (string) $v; }
function absint( $v ) { return abs( (int) $v ); }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function wc_get_product( $id ) { return null; }

if ( 'order' === ( $argv[2] ?? '' ) ) {
	$_GET['key'] = 'wc_order_key';
	function get_query_var( $k ) { return '77'; }
	function is_wc_endpoint_url( $e ) { return 'order-received' === $e; }
	class WC_Product {
		function get_sku() { return 'SKU-1'; }
		function get_id() { return 5; }
	}
	class QaItem {
		function get_product() { return new WC_Product(); }
		function get_quantity() { return 2; }
		function get_name() { return 'Test item'; }
		function get_total() { return 20.0; }
		function get_total_tax() { return 4.0; }
		function get_product_id() { return 5; }
	}
	class QaOrder {
		function get_order_key() { return 'wc_order_key'; }
		function has_status( $s ) { return true; }
		function get_currency() { return 'GBP'; }
		function get_items() { return array( new QaItem() ); }
		function get_total() { return 24.0; }
		function get_id() { return 77; }
	}
	function wc_get_order( $id ) { return new QaOrder(); }
}

if ( 'lead' === ( $argv[2] ?? '' ) ) {
	define( 'DAY_IN_SECONDS', 86400 );
	$_GET['enquiry_status'] = 'sent';
	$_GET['enquiry_id']     = 'ENQ-261202-ABC123';
	function is_page( $p ) { return true; }
	function envision_enquiries_table(): string { return 'wp_envision_enquiries'; }
	function envision_enquiries_installed(): bool { return true; }
	class QaDb {
		function prepare( $q, ...$args ) { return $q; }
		function get_var( $q ) { return 'ENQ-261202-ABC123'; }
	}
	$GLOBALS['wpdb'] = new QaDb();
}

$root = dirname( __DIR__, 2 );
require $root . '/security/exsel-consent/mu/exsel-consent.php';
require $root . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-openai-pixel.php';

function xs_run( string $hook ): string {
	$list = $GLOBALS['xs_actions'][ $hook ] ?? array();
	usort( $list, static fn( $a, $b ) => $a[1] <=> $b[1] );
	ob_start();
	foreach ( $list as $a ) {
		$a[0]();
	}
	return (string) ob_get_clean();
}

$head   = xs_run( 'wp_head' );
$footer = xs_run( 'wp_footer' );
$html   = "<!doctype html><html><head><meta charset=\"utf-8\"><title>openai pixel harness</title>\n" . $head . "</head><body><h1>Harness page</h1>\n" . $footer . "</body></html>\n";
file_put_contents( $argv[1] ?? 'php://stdout', $html );
