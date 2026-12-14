<?php
/**
 * Offline tests for envision-openai-pixel.php, ruling R2 (fail-closed consent): with no consent function, or one that throws,
 * nothing is printed (no setup script, no page_viewed, no order_created); with the gate working, every script is parked
 * (type="text/plain" data-xs-consent="marketing") whether consent is denied, granted or withdrawn, because the visitor's choice
 * is applied in the browser (cached pages never vary per visitor). Stubbed WordPress/WooCommerce, no database, no live store.
 * Run: php qa/envision-connect/test_openai_pixel.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );

$fails = 0;
$runs  = 0;
$log   = array();
function check( string $name, bool $ok ): void {
	global $fails, $runs, $log;
	$runs++;
	if ( ! $ok ) {
		$fails++;
		$log[] = "FAIL $name";
	}
}

$GLOBALS['qa'] = array( 'actions' => array(), 'consent' => false, 'throw' => false, 'calls' => 0 );

function add_action( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['actions'][ $hook ][] = $cb; return true; }
function add_filter( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['filters'][ $hook ][] = $cb; return true; }
define( 'DAY_IN_SECONDS', 86400 );
function is_page( $p ) { return $GLOBALS['qa']['page']; }
class QaDb {
	public $prefix = 'wp_';
	function prepare( $q, ...$args ) { $GLOBALS['qa']['sql'] = array( $q, $args ); return $q; }
	function get_var( $q ) { return $GLOBALS['qa']['db_found']; }
}
$GLOBALS['wpdb'] = new QaDb();
$GLOBALS['qa']['page'] = false;
$GLOBALS['qa']['db_found'] = null;
$GLOBALS['qa']['installed'] = true;
function render( string $hook ): string { ob_start(); foreach ( $GLOBALS['qa']['actions'][ $hook ] ?? array() as $cb ) { $cb(); } return (string) ob_get_clean(); }
function is_admin() { return false; }
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function wp_doing_ajax() { return false; }
function wp_doing_cron() { return false; }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function wp_unslash( $v ) { return $v; }
function sanitize_text_field( $v ) { return (string) $v; }
function absint( $v ) { return abs( (int) $v ); }
function get_query_var( $k ) { return '77'; }
function is_wc_endpoint_url( $e ) { return 'order-received' === $e; }
class WC_Product { function get_sku() { return 'SKU-1'; } function get_id() { return 5; } }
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
$_GET['key'] = 'wc_order_key';

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-openai-pixel.php';

function everything(): string { return render( 'wp_head' ); }
/** Every script is parked behind marketing consent; none is a live <script> or a type other than text/plain. */
function all_parked( string $html ): bool {
	preg_match_all( '#<script([^>]*)>#', $html, $m );
	if ( array() === $m[1] ) {
		return false;
	}
	foreach ( $m[1] as $attrs ) {
		if ( ' type="text/plain" data-xs-consent="marketing"' !== $attrs ) {
			return false;
		}
	}
	return true;
}

/* 1. no consent function: nothing at all (setup script, page_viewed and order_created) */
check( 'no consent function: gate not ready', false === envision_openai_pixel_gate_ready() );
check( 'no consent function: head prints nothing', '' === everything() );

/* the consent function exists from here on (runtime declaration: a top-level one would exist from the start and void test 1) */
if ( true ) {
	function exsel_consent_allows( string $c ): bool {
		$GLOBALS['qa']['calls']++;
		if ( $GLOBALS['qa']['throw'] ) {
			throw new RuntimeException( 'consent store down' );
		}
		return 'marketing' === $c && $GLOBALS['qa']['consent'];
	}
}

/* 2. a consent function that errors means "no" */
$GLOBALS['qa']['throw'] = true;
check( 'erroring consent function: gate not ready', false === envision_openai_pixel_gate_ready() );
check( 'erroring consent function: head prints nothing', '' === everything() );
$GLOBALS['qa']['throw'] = false;

/* 3. consent denied: the scripts are printed parked, so the browser never runs them */
$GLOBALS['qa']['consent'] = false;
$h = everything();
check( 'denied: setup and order script present', 1 === substr_count( $h, 'oaiq("init"' ) && 1 === substr_count( $h, 'oaiq("measure","order_created"' ) );
check( 'denied: every script parked behind marketing', all_parked( $h ) );
check( 'denied: no live (unparked) pixel script', 0 === preg_match( '#<script>[^<]*oaiq#', $h ) );

/* 4. consent granted: same parked markup; the consent script starts it in the browser */
$GLOBALS['qa']['consent'] = true;
$granted = everything();
check( 'granted: every script parked behind marketing', all_parked( $granted ) );
check( 'granted: page_viewed and order_created inside parked scripts', 1 === substr_count( $granted, 'oaiq("measure","page_viewed"' ) && 1 === substr_count( $granted, 'oaiq("measure","order_created"' ) );

/* 5. consent withdrawn: markup is the same and nothing becomes live */
$GLOBALS['qa']['consent'] = false;
$withdrawn = everything();
check( 'withdrawn: same parked markup, nothing live', $withdrawn === $granted && all_parked( $withdrawn ) );

/* 5b. the banner is offered for this pixel: marketing is registered as in use only while the gate works */
$GLOBALS['qa']['throw'] = false;
$used = array();
foreach ( $GLOBALS['qa']['filters']['exsel_consent_categories_in_use'] ?? array() as $cb ) {
	$used = $cb( $used );
}
check( 'gate up: marketing registered as in use', true === ( $used['marketing'] ?? false ) );
$GLOBALS['qa']['throw'] = true;
$used = array();
foreach ( $GLOBALS['qa']['filters']['exsel_consent_categories_in_use'] ?? array() as $cb ) {
	$used = $cb( $used );
}
check( 'gate down: marketing not registered', array() === $used );

/* 6. the gate going away again (plugin removed or erroring) closes the pixel on the next page */
$GLOBALS['qa']['throw'] = true;
check( 'gate fails after being up: nothing printed', '' === everything() );

/* 7. lead_created on the enquiry confirmation page (board S2): needs the gate, a real recorded mailed ENQ id, and the right page */
$GLOBALS['qa']['throw'] = false;
// The real enquiry record plugin (crm session): its table helper, installed check and attribution cleaner are used as they are.
function get_option( $k, $d = false ) { return 'envision_enquiries_schema' === $k ? ( $GLOBALS['qa']['installed'] ? 1 : 0 ) : $d; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-enquiry-record.php';
function lead_head( string $status, string $id, ?string $found, bool $page = true ): string {
	$_GET['enquiry_status'] = $status;
	$_GET['enquiry_id']     = $id;
	$GLOBALS['qa']['page']     = $page;
	$GLOBALS['qa']['db_found'] = $found;
	$GLOBALS['qa']['consent']  = true;
	return render( 'wp_head' );
}
$ENQ = 'ENQ-261202-ABC123';
$h   = lead_head( 'sent', $ENQ, $ENQ );
check( 'lead: one lead_created for a recorded, mailed ENQ id', 1 === substr_count( $h, 'oaiq("measure","lead_created"' ) );
check( 'lead: event_id is enquiry-<ENQ id>', false !== strpos( $h, '{event_id:"enquiry-' . $ENQ . '"}' ) );
check( 'lead: parked behind marketing consent', 1 === preg_match( '#<script type="text/plain" data-xs-consent="marketing">\(function\(\)\{if\(typeof oaiq!=="function"\)return;#', $h ) );
check( 'lead: a reload cannot send it twice (sessionStorage key per ENQ id)', false !== strpos( $h, 'sessionStorage.getItem(k)' ) && false !== strpos( $h, 'envc_oai_lead_enquiry-' . $ENQ ) );
check( 'lead: no personal data, data is {"type":"contents"} only', false !== strpos( $h, 'oaiq("measure","lead_created",{"type":"contents"}' ) );
check( 'lead: the record lookup demands mail_sent = 1 and a day-old limit', false !== strpos( $GLOBALS['qa']['sql'][0], 'mail_sent = 1' ) && false !== strpos( $GLOBALS['qa']['sql'][0], 'created_gmt >= %s' ) );
check( 'lead: the page also still sends init and page_viewed once', 1 === substr_count( $h, 'oaiq("init"' ) && 1 === substr_count( $h, 'page_viewed' ) );
check( 'lead: every script on the page is parked', all_parked( $h ) );
check( 'lead: status other than sent fires nothing', 0 === substr_count( lead_head( 'error', $ENQ, $ENQ ), 'lead_created' ) );
check( 'lead: sent without an id (honeypot) fires nothing', 0 === substr_count( lead_head( 'sent', '', $ENQ ), 'lead_created' ) );
check( 'lead: malformed id fires nothing', 0 === substr_count( lead_head( 'sent', 'ENQ-1', 'ENQ-1' ), 'lead_created' ) );
$hostile = 'ENQ-261202-ABC123"</script><script>alert(1)</script>';
check( 'lead: hostile id fires nothing and prints nothing of it', false === strpos( lead_head( 'sent', $hostile, $hostile ), 'alert(1)' ) );
check( 'lead: an id that is not on the record (made up, old or not mailed) fires nothing', 0 === substr_count( lead_head( 'sent', $ENQ, null ), 'lead_created' ) );
check( 'lead: other pages fire nothing', 0 === substr_count( lead_head( 'sent', $ENQ, $ENQ, false ), 'lead_created' ) );
$GLOBALS['qa']['installed'] = false;
check( 'lead: record table not installed fires nothing (fail closed)', 0 === substr_count( lead_head( 'sent', $ENQ, $ENQ ), 'lead_created' ) );
$GLOBALS['qa']['installed'] = true;
$GLOBALS['qa']['throw']     = true;
check( 'lead: consent gate down fires nothing and prints nothing', '' === lead_head( 'sent', $ENQ, $ENQ ) );

/* 8. oppref: only with a working gate and current marketing consent, only safe characters */
$GLOBALS['qa']['throw'] = false;
$_COOKIE['__oppref']    = 'abc123.DEF_456~x:y+z%2D-w';
$GLOBALS['qa']['consent'] = true;
check( 'oppref: returned with marketing consent', 'abc123.DEF_456~x:y+z%2D-w' === envision_openai_pixel_click_id() );
$GLOBALS['qa']['consent'] = false;
check( 'oppref: nothing without consent (denied or withdrawn)', '' === envision_openai_pixel_click_id() );
$GLOBALS['qa']['consent'] = true;
$GLOBALS['qa']['throw']   = true;
check( 'oppref: nothing when the consent function throws', '' === envision_openai_pixel_click_id() );
$GLOBALS['qa']['throw'] = false;
$_COOKIE['__oppref']    = 'ok1"; DROP TABLE x;--<script>';
check( 'oppref: unsafe characters stripped', 'ok1DROPTABLEx--script' === envision_openai_pixel_click_id() );
$_COOKIE['__oppref'] = str_repeat( 'a', 400 );
check( 'oppref: cut to 255 characters', 255 === strlen( envision_openai_pixel_click_id() ) );
$_COOKIE['__oppref'] = array( 'x' );
check( 'oppref: a non-string cookie gives nothing', '' === envision_openai_pixel_click_id() );
unset( $_COOKIE['__oppref'] );
check( 'oppref: no cookie gives nothing', '' === envision_openai_pixel_click_id() );

/* 8b. percent escapes survive truncation exactly as the enquiry record cleans them (parity with envision_enquiry_attr_clean) */
$GLOBALS['qa']['consent'] = true;
$GLOBALS['qa']['throw']   = false;
foreach ( array(
	'cut after %'    => str_repeat( 'a', 254 ) . '%AB',
	'cut after %A'   => str_repeat( 'a', 253 ) . '%AB',
	'whole %AB kept' => str_repeat( 'a', 252 ) . '%AB',
	'plain'          => 'abc%2Ddef',
	'hostile'        => 'x"<%41>y;--%',
) as $label => $cookie ) {
	$_COOKIE['__oppref'] = $cookie;
	$mine = envision_openai_pixel_click_id();
	check( "oppref parity ($label): same as envision_enquiry_attr_clean", $mine === envision_enquiry_attr_clean( $cookie, 255 ) );
	check( "oppref ($label): never ends in a broken percent escape", 0 === preg_match( '/%[0-9A-Fa-f]?$/', $mine ) );
}
$_COOKIE['__oppref'] = str_repeat( 'a', 252 ) . '%AB';
check( 'oppref: a complete %AB at the limit is kept', '%AB' === substr( envision_openai_pixel_click_id(), -3 ) && 255 === strlen( envision_openai_pixel_click_id() ) );
unset( $_COOKIE['__oppref'] );

echo ( 0 === $fails ? 'OK ' : 'FAILED ' ) . ( $runs - $fails ) . "/$runs checks\n";
foreach ( $log as $l ) {
	echo $l . "\n";
}
exit( 0 === $fails ? 0 : 1 );
