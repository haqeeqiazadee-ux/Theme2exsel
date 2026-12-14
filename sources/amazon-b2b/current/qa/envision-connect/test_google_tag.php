<?php
/**
 * Offline tests for envision-google-tag.php: fail-closed without Exsel Consent, tag ids from options only (malformed ids
 * ignored), gtag.js loaded UNPARKED on every page (founder order 2026-12-03: Google's tag checker must see the tag before consent; Consent Mode v2 defaults denied gate what it stores), the conversion queue
 * only with consent and only for whitelisted events, and the footer flush.
 * Stubbed WordPress/WooCommerce, no database, no live store.
 * Run: php qa/envision-connect/test_google_tag.php   (exit 0 = all pass)
 */
declare(strict_types=1);

ob_start(); // keep headers unsent so setcookie() in the queue behaves as on a real request
define( 'ABSPATH', __DIR__ . '/' );
if ( ! defined( 'HOUR_IN_SECONDS' ) ) { define( 'HOUR_IN_SECONDS', 3600 ); }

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

$GLOBALS['qa'] = array( 'options' => array(), 'actions' => array(), 'consent' => array( 'analytics' => false, 'marketing' => false ) );

function add_action( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['actions'][ $hook ][] = array( $cb, $args ); return true; }
function add_filter( $hook, $cb, $prio = 10, $args = 1 ) { return add_action( $hook, $cb, $prio, $args ); }
function do_action_qa( $hook, ...$args ) { foreach ( $GLOBALS['qa']['actions'][ $hook ] ?? array() as $a ) { call_user_func_array( $a[0], array_slice( $args, 0, $a[1] ) ); } }
function render( $hook ): string { $l = ob_get_level(); ob_start(); do_action_qa( $hook ); $o = (string) ob_get_clean(); return $o; }
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function get_option( $k, $d = false ) { return $GLOBALS['qa']['claims'][ $k ] ?? $GLOBALS['qa']['options'][ $k ] ?? $d; }
$GLOBALS['qa']['claims'] = array();
/* WordPress add_option: the row is inserted only the first time; a duplicate reports false and changes nothing */
function add_option( $k, $v, $dep = '', $autoload = 'yes' ) { if ( isset( $GLOBALS['qa']['claims'][ $k ] ) ) { return false; } $GLOBALS['qa']['claims'][ $k ] = $v; return true; }
function rest_url( $p = '' ) { return 'https://envision-connect.com/wp-json/' . ltrim( $p, '/' ); }
class WP_REST_Response { public $data; public $headers = array(); function __construct( $d = null ) { $this->data = $d; } function header( $k, $v ) { $this->headers[ $k ] = $v; } }
function register_rest_route( $ns, $route, $args ) { $GLOBALS['qa']['routes'][ $ns . $route ] = $args; }
function do_action( $hook, ...$a ) { $GLOBALS['qa']['did'][] = $hook; }
function is_admin() { return false; }
function wp_doing_ajax() { return false; }
function wp_doing_cron() { return false; }
function is_ssl() { return true; }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_js( $s ) { return addslashes( (string) $s ); }
function wp_json_encode( $v ) { return json_encode( $v ); }
function wp_unslash( $v ) { return $v; }
function sanitize_key( $s ) { return preg_replace( '/[^a-z0-9_\-]/', '', strtolower( (string) $s ) ); }
function wp_salt( $scheme = 'auth' ) { return 'qa-test-salt-' . $scheme; }
$GLOBALS['qa']['transients'] = array();
function get_transient( $k ) { return $GLOBALS['qa']['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t = 0 ) { $GLOBALS['qa']['transients'][ $k ] = $v; return true; }

$GLOBALS['qa']['sched'] = array();
function wp_next_scheduled( $h ) { return $GLOBALS['qa']['sched'][ $h ] ?? false; }
function wp_schedule_event( $t, $r, $h ) { $GLOBALS['qa']['sched'][ $h ] = array( $t, $r ); return true; }
/* fake $wpdb: options rows live in $GLOBALS['qa']['claims']; DELETE removes expired envision_gtu_ rows, at most $limit per call */
class QA_WPDB { public $options = 'wp_options'; public $calls = 0; public $broken = false;
	function esc_like( $s ) { return addcslashes( $s, '_%\\' ); }
	function prepare( $sql, ...$a ) { return array( $sql, $a ); }
	function query( $q ) { $this->calls++; list( , $a ) = $q; $n = 0;
		foreach ( $GLOBALS['qa']['claims'] as $k => $v ) { if ( $n >= $a[2] ) { break; } if ( 0 === strpos( $k, 'envision_gtu_' ) && (int) $v < $a[1] ) { unset( $GLOBALS['qa']['claims'][ $k ] ); $n++; } }
		return $n; } }
$GLOBALS['wpdb'] = new QA_WPDB();

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-google-tag.php';

function ids( array $o ) { $GLOBALS['qa']['options'] = $o; }
function cookie_events(): array {
	$raw = $_COOKIE[ ENVISION_GTAG_QUEUE ] ?? '';
	$q   = json_decode( (string) base64_decode( $raw, true ), true );
	return is_array( $q ) ? $q : array();
}
/** The scripts that mention gtag.js but are parked (type="text/plain"): a parked loader is invisible to Google's tag checker. */
function parked_loaders( string $html ): array {
	preg_match_all( '#<script([^>]*)>(.*?)</script>#s', $html, $m, PREG_SET_ORDER );
	$out = array();
	foreach ( $m as $s ) {
		if ( false !== strpos( $s[2], 'googletagmanager.com/gtag/js' ) && false !== strpos( $s[1], 'text/plain' ) ) {
			$out[] = $s[0];
		}
	}
	return $out;
}

/* 1. without Exsel Consent loaded: nothing at all, even with valid ids (fail closed) */
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9', 'envision_gtag_ads' => 'AW-123456789' ) );
check( 'no consent plugin: head prints nothing', '' === render( 'wp_head' ) );
check( 'no consent plugin: footer prints nothing', '' === render( 'wp_footer' ) );
envision_gtag_queue( 'generate_lead', 'ENQ-1' );
check( 'no consent plugin: nothing queued', array() === cookie_events() );

/* Exsel Consent present from here on */
if ( true ) { // runtime declaration: a top-level function would exist from the start and void test 1
	function exsel_consent_allows( string $c ): bool { return ! empty( $GLOBALS['qa']['consent'][ $c ] ); }
}

/* 2. no ids: nothing printed */
ids( array() );
check( 'no ids: head prints nothing', '' === render( 'wp_head' ) );

/* 3. malformed ids are ignored */
ids( array( 'envision_gtag_ga4' => 'G-<script>', 'envision_gtag_ads' => 'AW-12x', 'envision_gtag_ads_lead' => 'bad label!' ) );
$ids = envision_gtag_ids();
check( 'malformed ids rejected', '' === $ids['ga4'] && '' === $ids['ads'] && '' === $ids['lead'] );
check( 'malformed ids: head prints nothing', '' === render( 'wp_head' ) );

/* 4. GA4 only: loaded unparked (Consent Mode v2 gates storage), nothing parked */
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9' ) );
$h = render( 'wp_head' );
check( 'GA4: printed', false !== strpos( $h, 'G-ABC123XYZ9' ) );
check( 'GA4: loaded unparked, before consent', false !== strpos( $h, 'gtag/js?id=G-ABC123XYZ9' ) && 0 === count( parked_loaders( $h ) ) );
check( 'GA4: no marketing script', false === strpos( $h, 'data-xs-consent="marketing"' ) );
check( 'GA4: no gtag.js reference is parked', 0 === count( parked_loaders( $h ) ) );

/* 5. GA4 + Ads: both loaded unparked */
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9', 'envision_gtag_ads' => 'AW-123456789', 'envision_gtag_ads_lead' => 'AbCdEf123', 'envision_gtag_ads_signup' => 'SiGnUp456' ) );
$h = render( 'wp_head' );
check( 'Ads: loaded unparked, before consent', false !== strpos( $h, 'gtag/js?id=AW-123456789' ) && 0 === count( parked_loaders( $h ) ) );
check( 'both: no gtag.js reference is parked', 0 === count( parked_loaders( $h ) ) );
check( 'both: each loader guards a single library load', 2 === substr_count( $h, 'if(!w.envGtagLoaded)' ) );

/* 6. queue: needs consent, whitelisted events only, sanitised transaction ids */
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$GLOBALS['qa']['consent'] = array( 'analytics' => false, 'marketing' => false );
do_action_qa( 'envision_enquiry_sent', array( 'enquiry_id' => 'ENQ-261129-ABC123', 'intent' => 'quote' ) );
check( 'no consent: enquiry not queued', array() === cookie_events() );

$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => false );
do_action_qa( 'envision_enquiry_sent', array( 'enquiry_id' => 'ENQ-261129-ABC123', 'intent' => 'quote' ) );
$q = cookie_events();
check( 'analytics consent: generate_lead queued', 1 === count( $q ) && 'generate_lead' === $q[0]['e'] );
check( 'enquiry id kept as transaction id', 'ENQ-261129-ABC123' === ( $q[0]['t'] ?? '' ) );
check( 'lead type recorded, no personal data', array( 'lead_type' => 'trade_enquiry' ) === ( $q[0]['p'] ?? null ) );

envision_gtag_queue( 'page_view_spam', 'x' );
check( 'non-whitelisted event refused', 1 === count( cookie_events() ) );
envision_gtag_queue( 'sign_up', 'u12"><script>' );
$q = cookie_events();
check( 'transaction id sanitised', 'u12script' === end( $q )['t'] );

for ( $i = 0; $i < 10; $i++ ) {
	envision_gtag_queue( 'generate_lead', 'ENQ-' . $i );
}
check( 'queue capped at 5 events', count( cookie_events() ) <= 5 );

/* 7. footer flush is printed with the conversion targets, never with raw ids from the cookie */
$f = render( 'wp_footer' );
check( 'footer: flush script printed', false !== strpos( $f, ENVISION_GTAG_QUEUE ) );
check( 'footer: lead target configured', false !== strpos( $f, 'AW-123456789\/AbCdEf123' ) || false !== strpos( $f, 'AW-123456789/AbCdEf123' ) );
check( 'footer: event whitelist in JS', false !== strpos( $f, "['generate_lead','sign_up','purchase']" ) );

/* 9. R1-02: the tag registers the consent categories it needs with Exsel Consent */
$cats = array();
foreach ( $GLOBALS['qa']['actions']['exsel_consent_categories_in_use'] ?? array() as $a ) {
	$cats = call_user_func( $a[0], $cats );
}
check( 'R1-02: analytics registered when GA4 id set', ! empty( $cats['analytics'] ) );
check( 'R1-02: marketing registered when Ads id set', ! empty( $cats['marketing'] ) );
ids( array() );
$cats = array();
foreach ( $GLOBALS['qa']['actions']['exsel_consent_categories_in_use'] ?? array() as $a ) {
	$cats = call_user_func( $a[0], $cats );
}
check( 'R1-02: nothing registered without ids', array() === array_filter( $cats ) );
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9', 'envision_gtag_ads' => 'AW-123456789', 'envision_gtag_ads_lead' => 'AbCdEf123', 'envision_gtag_ads_signup' => 'SiGnUp456' ) );

/* 10. R1-03: parameters come from a fixed schema; extra or invalid fields never reach the queue */
check( 'R1-03: extra fields dropped', array( 'lead_type' => 'trade_enquiry' ) === envision_gtag_clean_params( 'generate_lead', array( 'lead_type' => 'trade_enquiry', 'email' => 'x@y.z', 'send_to' => 'G-ATTACKER1' ) ) );
check( 'R1-03: unknown lead type refused', null === envision_gtag_clean_params( 'generate_lead', array( 'lead_type' => 'spam' ) ) );
check( 'R1-03: purchase needs a positive bounded value', null === envision_gtag_clean_params( 'purchase', array( 'value' => -5, 'currency' => 'GBP' ) ) );
check( 'R1-03: purchase needs an ISO currency', null === envision_gtag_clean_params( 'purchase', array( 'value' => 10, 'currency' => 'pounds' ) ) );
check( 'R1-03: purchase rounded to pence', array( 'value' => 912.35, 'currency' => 'GBP' ) === envision_gtag_clean_params( 'purchase', array( 'value' => 912.345, 'currency' => 'gbp' ) ) );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );
check( 'R1-03: invalid params are not queued', false === envision_gtag_queue( 'generate_lead', 'ENQ-9', array( 'lead_type' => 'bad' ) ) && array() === cookie_events() );

/* 11. R1-01: the footer sends each destination only under its own current consent, GA4 routed to its own id */
$f = render( 'wp_footer' );
check( 'R1-01: GA4 events need analytics consent and a GA4 id', false !== strpos( $f, "ga:!!(k&&k[2]==='1'&&c.ga4)" ) );
check( 'R1-01: Ads conversions need marketing consent', false !== strpos( $f, "ad:!!(k&&k[3]==='1')" ) && false !== strpos( $f, 'if(ad&&de.ad===true&&to)' ) );
check( 'DEP-R3-01: consent is re-read from its cookie at each dispatch, not from a snapshot', false !== strpos( $f, 'cur=now(),ga=cur.ga,ad=cur.ad' ) && false === strpos( $f, 'w.xsConsent' ) );
check( 'R1-01: GA4 event routed to the measurement id', false !== strpos( $f, 'var g={send_to:c.ga4}' ) );
check( 'R1-01: nothing sent when neither consent is current', false !== strpos( $f, 'if(!ga&&!ad){' ) && false !== strpos( $f, ';return;}' ) );
check( 'R1-03: client rebuilds params from the schema', false !== strpos( $f, 'function clean(e,p)' ) && false !== strpos( $f, 'p=clean(ev.e,ev.p)' ) && false === strpos( $f, 'hasOwnProperty' ) );

/* 12. R1-04: purchase is marked sent only when it really was queued, only for a paid order with the right key */
class QA_Order {
	public $meta = array();
	public $paid;
	public $saves = 0;
	public function __construct( $paid ) { $this->paid = $paid; }
	public function get_order_key() { return 'wc_order_KEY123'; }
	public function is_paid() { return $this->paid; }
	public function get_meta( $k ) { return $this->meta[ $k ] ?? ''; }
	public function update_meta_data( $k, $v ) { $this->meta[ $k ] = $v; }
	public function save() { $this->saves++; }
	public function get_order_number() { return '10042'; }
	public function get_total() { return '1094.82'; }
	public function get_total_tax() { return '182.47'; }
	public function get_currency() { return 'GBP'; }
	public $items = array();
	public function get_items() { return $this->items; }
}
/* M12 fixtures: a product (or variation) with an optional SKU, and an order line that may point at a deleted product */
class QA_Product {
	public $id; public $sku;
	public function __construct( $id, $sku ) { $this->id = $id; $this->sku = $sku; }
	public function get_id() { return $this->id; }
	public function get_sku() { return $this->sku; }
}
class QA_Line {
	public $product; public $pid; public $qty; public $line_id;
	public function __construct( $product, $pid, $qty, $line_id = 1 ) { $this->product = $product; $this->pid = $pid; $this->qty = $qty; $this->line_id = $line_id; }
	public function get_product() { return $this->product; }
	public function get_product_id() { return $this->pid; }
	public function get_quantity() { return $this->qty; }
	public function get_id() { return $this->line_id; }
}
if ( true ) {
	function is_order_received_page() { return true; }
	function get_query_var( $k ) { return 'order-received' === $k ? 42 : ''; }
	function absint( $v ) { return abs( (int) $v ); }
	function sanitize_text_field( $v ) { return trim( (string) $v ); }
	function wc_get_order( $id ) { return 42 === $id ? $GLOBALS['qa']['order'] : false; }
	function wc_get_product( $id ) { return $GLOBALS['qa']['products'][ $id ] ?? false; }
	function wc_get_order_item_meta( $line_id, $key, $single ) { return '_product_id' === $key ? ( $GLOBALS['qa']['line_meta'][ $line_id ] ?? '' ) : ''; }
}
function thankyou( $order, string $key, array $consent ): void {
	$GLOBALS['qa']['order']   = $order;
	$GLOBALS['qa']['consent'] = $consent;
	$_GET['key']              = $key;
	unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
	do_action_qa( 'template_redirect' );
}
$o = new QA_Order( true );
thankyou( $o, 'wc_order_KEY123', array( 'analytics' => false, 'marketing' => false ) );
check( 'R1-04: no consent -> not queued and NOT marked', '' === $o->get_meta( '_envision_gtag_sent' ) && array() === cookie_events() );
thankyou( $o, 'wrong', array( 'analytics' => true, 'marketing' => true ) );
check( 'R1-04: wrong order key -> nothing', '' === $o->get_meta( '_envision_gtag_sent' ) );
$u = new QA_Order( false );
thankyou( $u, 'wc_order_KEY123', array( 'analytics' => true, 'marketing' => true ) );
check( 'R1-04: unpaid order -> nothing', '' === $u->get_meta( '_envision_gtag_sent' ) );
thankyou( $o, 'wc_order_KEY123', array( 'analytics' => true, 'marketing' => true ) );
$q = cookie_events();
check( 'R1-04: paid + consent -> queued once and marked', 1 === count( $q ) && 'purchase' === $q[0]['e'] && 1 === $o->get_meta( '_envision_gtag_sent' ) );
check( 'R1-04: value is ex VAT', array( 'value' => 912.35, 'currency' => 'GBP' ) === $q[0]['p'] );
thankyou( $o, 'wc_order_KEY123', array( 'analytics' => true, 'marketing' => true ) );
check( 'R1-04: a reload does not queue it again', array() === cookie_events() );

/* 13. R2-01 / R1-04: destinations are fixed at collection; an event with no eligible destination is not queued */
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => false );
envision_gtag_queue( 'generate_lead', 'ENQ-A', array( 'lead_type' => 'trade_enquiry' ) );
$q = cookie_events();
check( 'R2-01: analytics-only lead scoped to GA4 only', array( 'ga' => true, 'ad' => false ) === ( $q[0]['d'] ?? null ) );
check( 'R2-01: footer honours the recorded scope', false !== strpos( render( 'wp_footer' ), 'if(ga&&de.ga===true)' ) );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$GLOBALS['qa']['consent'] = array( 'analytics' => false, 'marketing' => true );
check( 'R1-04: marketing-only purchase is not queued (purchases are GA4-only)', false === envision_gtag_queue( 'purchase', '7', array( 'value' => 10, 'currency' => 'GBP' ) ) && array() === cookie_events() );
ids( array( 'envision_gtag_ads' => 'AW-123456789', 'envision_gtag_ads_lead' => 'AbCdEf123' ) );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );
check( 'R1-04: Ads-only configuration does not queue a purchase', false === envision_gtag_queue( 'purchase', '8', array( 'value' => 10, 'currency' => 'GBP' ) ) );
check( 'R1-04: Ads-only configuration still queues a lead with a label', true === envision_gtag_queue( 'generate_lead', 'ENQ-B', array( 'lead_type' => 'trade_enquiry' ) ) );
ids( array( 'envision_gtag_ads' => 'AW-123456789' ) );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
check( 'R1-04: Ads without a sign-up label does not queue a sign-up', false === envision_gtag_queue( 'sign_up', 'u9', array( 'method' => 'trade_account' ) ) );
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9', 'envision_gtag_ads' => 'AW-123456789', 'envision_gtag_ads_lead' => 'AbCdEf123', 'envision_gtag_ads_signup' => 'SiGnUp456' ) );

/* 14. R3-01: Google receives a cleaned URL (no order key, no other query values, no order number) */
$h = render( 'wp_head' );
check( 'R3-01: config uses a cleaned page_location', false !== strpos( $h, 'c.page_location=u.origin+pth' ) && false !== strpos( $h, "w.gtag('config',\"G-ABC123XYZ9\",c)" ) );
check( 'R3-01: only campaign params and click ids kept', false !== strpos( $h, "k=['utm_source','utm_medium','utm_campaign','utm_term','utm_content','gclid','gbraid','wbraid']" ) );
check( 'R3-01: order numbers stripped from order paths', 2 <= substr_count( $h, 'order-received|view-order|order-pay' ) );
check( 'R3-01: referrer reduced to origin (+ own path)', false !== strpos( $h, 'c.page_referrer=r?(r.origin+' ) );

/* 15. M12 (UPI contract section 6): item id = live Woo SKU verbatim, else the Woo product id; GA4 only; never product_key */
check( 'M12: SKU verbatim, case kept', 'Archer T3U Plus' === envision_gtag_item_id( new QA_Product( 52675, 'Archer T3U Plus' ) ) );
check( 'M12: empty SKU -> product id, no wc- prefix', '52910' === envision_gtag_item_id( new QA_Product( 52910, '' ) ) );
check( 'M12: deleted product -> stored product id', '81723' === envision_gtag_item_id( null, '81723' ) );
check( 'M12: no product and no fallback -> no id', '' === envision_gtag_item_id( null, 0 ) );
check( 'M12: items keep only item_id + quantity', array( array( 'item_id' => 'U7-PRO', 'quantity' => 2 ) ) === envision_gtag_clean_items( array( array( 'item_id' => 'U7-PRO', 'quantity' => 2, 'product_key' => 99, 'price' => 1 ) ), 5 ) );
check( 'M12: control characters, long ids, bad quantities dropped', array() === envision_gtag_clean_items( array( array( 'item_id' => "a\nb", 'quantity' => 1 ), array( 'item_id' => str_repeat( 'x', 101 ), 'quantity' => 1 ), array( 'item_id' => 'ok', 'quantity' => 0 ), array( 'item_id' => 'ok', 'quantity' => '2' ), array( 'item_id' => 7, 'quantity' => 1 ) ), 5 ) );
check( 'M12: items capped', 2 === count( envision_gtag_clean_items( array_fill( 0, 9, array( 'item_id' => 'A', 'quantity' => 1 ) ), 2 ) ) );
check( 'M12: a lead carries at most one item', 1 === count( envision_gtag_clean_params( 'generate_lead', array( 'lead_type' => 'trade_enquiry', 'items' => array( array( 'item_id' => 'A', 'quantity' => 1 ), array( 'item_id' => 'B', 'quantity' => 1 ) ) ) )['items'] ) );

$GLOBALS['qa']['products'] = array( 52675 => new QA_Product( 52675, 'Archer T3U Plus' ), 67224 => new QA_Product( 67224, '' ) );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );
do_action_qa( 'envision_enquiry_sent', array( 'enquiry_id' => 'ENQ-261130-AAAAAA', 'intent' => 'quote', 'product_id' => 52675, 'quantity' => 3 ) );
$q = cookie_events();
check( 'M12: product enquiry carries the item id', array( 'lead_type' => 'trade_enquiry', 'items' => array( array( 'item_id' => 'Archer T3U Plus', 'quantity' => 3 ) ) ) === ( end( $q )['p'] ?? null ) );
do_action_qa( 'envision_enquiry_sent', array( 'enquiry_id' => 'ENQ-261130-BBBBBB', 'intent' => 'contact', 'product_id' => 0 ) );
$q = cookie_events();
check( 'M12: enquiry without a product carries no items', array( 'lead_type' => 'trade_enquiry' ) === ( end( $q )['p'] ?? null ) );

/* R1 (2 Dec 2026): the Ads lead conversion is the trade enquiry only; a product question still reaches GA4. */
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9', 'envision_gtag_ads' => 'AW-123456789', 'envision_gtag_ads_lead' => 'AbCdEf123', 'envision_gtag_ads_signup' => 'SiGnUp456' ) );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );
check( 'R1: trade enquiry -> GA4 and the Ads lead', array( 'ga' => true, 'ad' => true ) === envision_gtag_destinations( 'generate_lead', array( 'lead_type' => 'trade_enquiry' ) ) );
check( 'R1: product question -> GA4 only, never the Ads lead', array( 'ga' => true, 'ad' => false ) === envision_gtag_destinations( 'generate_lead', array( 'lead_type' => 'product_question' ) ) );
check( 'R1: a lead with no lead_type never reaches Ads', false === envision_gtag_destinations( 'generate_lead' )['ad'] );
check( 'R1: sign-up still reaches the Ads sign-up label', true === envision_gtag_destinations( 'sign_up' )['ad'] );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
do_action_qa( 'envision_enquiry_sent', array( 'enquiry_id' => 'ENQ-261202-CCCCCC', 'intent' => 'question', 'product_id' => 0 ) );
$q = cookie_events();
check( 'R1: a product question is queued with ad=false', false === ( end( $q )['d']['ad'] ?? null ) && true === ( end( $q )['d']['ga'] ?? null ) );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
do_action_qa( 'envision_enquiry_sent', array( 'enquiry_id' => 'ENQ-261202-DDDDDD', 'intent' => 'quote', 'product_id' => 0 ) );
$q = cookie_events();
check( 'R1: a trade enquiry carries its ENQ id and ad=true', 'ENQ-261202-DDDDDD' === ( end( $q )['t'] ?? null ) && true === ( end( $q )['d']['ad'] ?? null ) );

$m = new QA_Order( true );
$GLOBALS['qa']['line_meta'] = array( 3 => '81723' );
$m->items = array( new QA_Line( $GLOBALS['qa']['products'][52675], 52675, 2, 1 ), new QA_Line( $GLOBALS['qa']['products'][67224], 67224, 1, 2 ), new QA_Line( null, 0, 4, 3 ) );
thankyou( $m, 'wc_order_KEY123', array( 'analytics' => true, 'marketing' => true ) );
$q = cookie_events();
check( 'M12: purchase lines -> SKU, product id, stored id of a deleted product', array( array( 'item_id' => 'Archer T3U Plus', 'quantity' => 2 ), array( 'item_id' => '67224', 'quantity' => 1 ), array( 'item_id' => '81723', 'quantity' => 4 ) ) === ( $q[0]['p']['items'] ?? null ) );
check( 'M12: purchase value unchanged by items', 912.35 === ( $q[0]['p']['value'] ?? null ) );

// The cookie limit: when items would push the queue over 3000 bytes, the conversion is still queued, without items.
$found_drop = false;
$found_keep = false;
$many       = array_fill( 0, 10, array( 'item_id' => str_repeat( 'S', 90 ), 'quantity' => 1 ) );
for ( $len = 2400; $len >= 100 && ! ( $found_drop && $found_keep ); $len -= 25 ) {
	$_COOKIE[ ENVISION_GTAG_QUEUE ] = base64_encode( json_encode( array( envision_gtag_seal( array( 'e' => 'sign_up', 't' => 'u1', 'p' => array( 'method' => str_repeat( 'f', $len ) ), 'd' => array( 'ga' => true, 'ad' => false ) ) ) ) ) );
	$ok   = envision_gtag_queue( 'purchase', '9', array( 'value' => 10, 'currency' => 'GBP', 'items' => $many ) );
	$all  = cookie_events();
	$last = $all ? $all[ count( $all ) - 1 ] : array();
	if ( $ok && 'purchase' === ( $last['e'] ?? '' ) && ! isset( $last['p']['items'] ) ) {
		$found_drop = true;
	}
	if ( $ok && isset( $last['p']['items'] ) ) {
		$found_keep = true;
	}
}
check( 'M12: an over-size queue keeps the conversion and drops only the items', $found_drop && $found_keep );

$f = render( 'wp_footer' );
check( 'M12: footer rebuilds items from the schema', false !== strpos( $f, 'function items(a,max)' ) && false !== strpos( $f, 'r.items=it' ) );
check( 'M12: items go to GA4 only, never to the Ads conversion', false !== strpos( $f, 'var a={send_to:to};if(t)a.transaction_id=t;' ) && false === strpos( $f, 'a.items' ) );
check( 'M12: no product_key or universal id is sent', false === stripos( (string) file_get_contents( __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-google-tag.php' ), "'product_key'" ) );

/* DEP-R1-02: the queue cookie is only a carrier. Forged, altered, expired and replayed entries never reach the page. */
function put_cookie( array $entries ): void { $_COOKIE[ ENVISION_GTAG_QUEUE ] = base64_encode( (string) json_encode( $entries ) ); }
/** What the visitor's browser gets from the uncached endpoint for the current cookie (the page itself carries no events). */
function footer_events( $unused = null ): array {
	$r = envision_gtag_events_response();
	return (array) $r->data['events'];
}
ids( array( 'envision_gtag_ga4' => 'G-ABC123XYZ9', 'envision_gtag_ads' => 'AW-123456789', 'envision_gtag_ads_lead' => 'AbCdEf123', 'envision_gtag_ads_signup' => 'SiGnUp456' ) );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );
$forged = array( 'e' => 'generate_lead', 't' => 'ENQ-FAKE', 'p' => array( 'lead_type' => 'trade_enquiry' ), 'd' => array( 'ga' => true, 'ad' => true ) );
put_cookie( array( $forged ) );
check( 'DEP-02: an unsigned fabricated entry is not read', array() === envision_gtag_read_queue() );
check( 'DEP-02: an unsigned fabricated entry fires nothing in the footer', array() === footer_events( render( 'wp_footer' ) ) );
$bad = $forged; $bad['x'] = time() + 300; $bad['k'] = str_repeat( 'a', 64 );
put_cookie( array( $bad ) );
check( 'DEP-02: a made-up signature is refused', array() === envision_gtag_read_queue() );
$real = envision_gtag_seal( array( 'e' => 'generate_lead', 't' => 'ENQ-REAL', 'p' => array( 'lead_type' => 'product_question' ), 'd' => array( 'ga' => true, 'ad' => false ) ) );
$alt = $real; $alt['p']['lead_type'] = 'trade_enquiry'; $alt['d']['ad'] = true;
put_cookie( array( $alt ) );
check( 'DEP-02: an altered signed entry (question turned into a trade enquiry) is refused', array() === envision_gtag_read_queue() );
$alt = $real; $alt['t'] = 'ENQ-OTHER';
put_cookie( array( $alt ) );
check( 'DEP-02: an altered transaction id is refused', array() === envision_gtag_read_queue() );
$old = $real; $old['x'] = time() - 5; $old['k'] = envision_gtag_mac( $old );
put_cookie( array( $old ) );
check( 'DEP-02: an expired entry, even with a valid signature, is refused', array() === envision_gtag_read_queue() );
$far = $real; $far['x'] = time() + 86400; $far['k'] = envision_gtag_mac( $far );
put_cookie( array( $far ) );
check( 'DEP-02: an entry with an expiry far beyond the queue lifetime is refused', array() === envision_gtag_read_queue() );
put_cookie( array( $real, $forged ) );
$ev = footer_events( render( 'wp_footer' ) );
check( 'DEP-02: a genuine entry is sent once; the forged one beside it is not', 1 === count( $ev ) && 'ENQ-REAL' === ( $ev[0]['t'] ?? '' ) && ! isset( $ev[0]['k'] ) && ! isset( $ev[0]['x'] ) );
put_cookie( array( $real ) );
check( 'DEP-02: restoring the same cookie afterwards does not fire again (replay)', array() === envision_gtag_read_queue() && array() === footer_events( render( 'wp_footer' ) ) );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$GLOBALS['qa']['transients'] = array();
envision_gtag_queue( 'generate_lead', 'ENQ-OWN', array( 'lead_type' => 'trade_enquiry' ) );
put_cookie( array_merge( array( $forged ), cookie_events() ) );
envision_gtag_queue( 'sign_up', 'u5', array( 'method' => 'trade_account' ) );
check( 'DEP-02: queueing keeps genuine entries and drops forged ones from the cookie', array( 'ENQ-OWN', 'u5' ) === array_column( cookie_events(), 't' ) );
$tags = (string) file_get_contents( __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-google-tag.php' );
check( 'DEP-02: the footer never parses the cookie in JavaScript', false === strpos( $tags, 'atob(' ) );
check( 'DEP-02: the events are never embedded in the page', false === strpos( $tags, 'JSON_HEX_TAG' ) && false === strpos( $tags, "wp_json_encode( \$events" ) );

/* DEP-R2-01: nothing visitor-specific in the page; events come from an uncached endpoint */
$GLOBALS['qa']['claims'] = array();
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
$page_without = render( 'wp_footer' );
envision_gtag_queue( 'generate_lead', 'ENQ-PAGE', array( 'lead_type' => 'trade_enquiry' ) );
$page_with = render( 'wp_footer' );
check( 'DEP-R2-01: the footer HTML is identical with and without a queued conversion (safe in a shared cache)', $page_without === $page_with && false === strpos( $page_with, 'ENQ-PAGE' ) );
check( 'DEP-R2-01: the footer points at the REST endpoint', false !== strpos( $page_with, 'envision\/v1\/gtq' ) );
do_action_qa( 'rest_api_init' );
check( 'DEP-R2-01: route registered as GET envision/v1/gtq', 'GET' === ( $GLOBALS['qa']['routes']['envision/v1/gtq']['methods'] ?? '' ) );
$GLOBALS['qa']['did'] = array();
$resp = envision_gtag_events_response();
check( 'DEP-R2-01: the response is marked uncacheable (header and LiteSpeed)', false !== strpos( $resp->headers['Cache-Control'] ?? '', 'no-store' ) && in_array( 'litespeed_control_set_nocache', $GLOBALS['qa']['did'], true ) );
check( 'DEP-R2-01: the endpoint returns the visitor events and clears the cookie', 1 === count( $resp->data['events'] ) && 'ENQ-PAGE' === $resp->data['events'][0]['t'] && ! isset( $_COOKIE[ ENVISION_GTAG_QUEUE ] ) );

/* DEP-R2-02: one signed entry copied into every slot fires once; the claim is atomic */
$GLOBALS['qa']['claims'] = array();
$one = envision_gtag_seal( array( 'e' => 'generate_lead', 't' => 'ENQ-DUP', 'p' => array( 'lead_type' => 'trade_enquiry' ), 'd' => array( 'ga' => true, 'ad' => true ) ) );
put_cookie( array( $one, $one, $one, $one, $one ) );
check( 'DEP-R2-02: five copies of one signed entry are read once', 1 === count( envision_gtag_read_queue() ) );
check( 'DEP-R2-02: five copies fire exactly once', 1 === count( footer_events() ) );
put_cookie( array( $one ) );
check( 'DEP-R2-02: the same entry sent again (second tab or a restored cookie) fires nothing', array() === footer_events() );
check( 'DEP-R2-02: the claim is atomic - the second claim of the same entry loses', false === envision_gtag_claim( $one['k'] ) );
$two = envision_gtag_seal( array( 'e' => 'generate_lead', 't' => 'ENQ-TWO', 'p' => array( 'lead_type' => 'trade_enquiry' ), 'd' => array( 'ga' => true, 'ad' => true ) ) );
check( 'DEP-R2-02: a different entry still claims once', true === envision_gtag_claim( $two['k'] ) && false === envision_gtag_claim( $two['k'] ) );
put_cookie( array( $two ) );
check( 'DEP-R2-02: an entry another request already claimed is not returned (concurrent request)', array() === footer_events() );

/* DEP-R3-01: the endpoint cuts each entry down to the consent that holds NOW, per category */
$GLOBALS['qa']['claims'] = array();
$GLOBALS['qa']['consent'] = array( 'analytics' => false, 'marketing' => true );
$both = envision_gtag_seal( array( 'e' => 'generate_lead', 't' => 'ENQ-CUT', 'p' => array( 'lead_type' => 'trade_enquiry' ), 'd' => array( 'ga' => true, 'ad' => true ) ) );
put_cookie( array( $both ) );
$ev = footer_events();
check( 'DEP-R3-01: analytics withdrawn, marketing kept -> only the Ads destination is returned', 1 === count( $ev ) && false === $ev[0]['d']['ga'] && true === $ev[0]['d']['ad'] );
$GLOBALS['qa']['claims'] = array();
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => false );
put_cookie( array( $both ) );
$ev = footer_events();
check( 'DEP-R3-01: marketing withdrawn, analytics kept -> only GA4 is returned', 1 === count( $ev ) && true === $ev[0]['d']['ga'] && false === $ev[0]['d']['ad'] );
$GLOBALS['qa']['claims'] = array();
$ga_only = envision_gtag_seal( array( 'e' => 'generate_lead', 't' => 'ENQ-GAO', 'p' => array( 'lead_type' => 'product_question' ), 'd' => array( 'ga' => true, 'ad' => false ) ) );
$GLOBALS['qa']['consent'] = array( 'analytics' => false, 'marketing' => true );
put_cookie( array( $ga_only ) );
check( 'DEP-R3-01: an entry with no currently allowed destination is neither returned nor claimed', array() === footer_events() && array() === $GLOBALS['qa']['claims'] );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );

/* no consent on the endpoint: nothing claimed, nothing returned, cookie dropped */
$GLOBALS['qa']['claims'] = array();
$GLOBALS['qa']['consent'] = array( 'analytics' => false, 'marketing' => false );
$three = envision_gtag_seal( array( 'e' => 'generate_lead', 't' => 'ENQ-NOC', 'p' => array( 'lead_type' => 'trade_enquiry' ), 'd' => array( 'ga' => true, 'ad' => true ) ) );
put_cookie( array( $three ) );
check( 'DEP-R2-01: without consent the endpoint returns nothing and claims nothing', array() === footer_events() && array() === $GLOBALS['qa']['claims'] );
$GLOBALS['qa']['consent'] = array( 'analytics' => true, 'marketing' => true );
unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );

/* 7b. claim rows have a cleanup path (final QA sweep P2) */
$GLOBALS['qa']['claims'] = array();
$exp = time() + ENVISION_GTAG_QUEUE_TTL;
envision_gtag_claim( 'fresh', $exp );
check( 'claim row value is the entry expiry, not a bare 1', (string) $exp === $GLOBALS['qa']['claims'][ envision_gtag_used_key( 'fresh' ) ] );
check( 'a repeated claim still loses', false === envision_gtag_claim( 'fresh', $exp ) );
$GLOBALS['qa']['claims'][ 'envision_gtu_old1' ] = (string) ( time() - ENVISION_GTAG_CLAIM_GRACE - 100 );
$GLOBALS['qa']['claims'][ 'envision_gtu_legacy' ] = '1';
$GLOBALS['qa']['claims'][ 'envision_gtu_recent' ] = (string) ( time() - 60 );
$GLOBALS['qa']['claims'][ 'other_option' ] = '1';
check( 'cleanup deletes the expired and legacy claim rows', 2 === envision_gtag_cleanup_claims() );
check( 'cleanup keeps live claims (fresh, recent) and every other option', isset( $GLOBALS['qa']['claims'][ envision_gtag_used_key( 'fresh' ) ], $GLOBALS['qa']['claims']['envision_gtu_recent'], $GLOBALS['qa']['claims']['other_option'] ) && ! isset( $GLOBALS['qa']['claims']['envision_gtu_old1'] ) );
check( 'a claimed entry is still not replayable before its expiry', false === envision_gtag_claim( 'fresh', $exp ) );
$GLOBALS['qa']['claims'] = array();
for ( $i = 0; $i < 7; $i++ ) { $GLOBALS['qa']['claims'][ 'envision_gtu_x' . $i ] = '1'; }
$GLOBALS['wpdb']->calls = 0;
check( 'cleanup works in bounded batches and clears them all', 7 === envision_gtag_cleanup_claims( 3, 20 ) && 3 === $GLOBALS['wpdb']->calls );
for ( $i = 0; $i < 7; $i++ ) { $GLOBALS['qa']['claims'][ 'envision_gtu_y' . $i ] = '1'; }
check( 'the batch loop is capped', 2 === envision_gtag_cleanup_claims( 1, 2 ) );
$sv = $GLOBALS['wpdb']; unset( $GLOBALS['wpdb'] ); check( 'no $wpdb: cleanup is a safe no-op', 0 === envision_gtag_cleanup_claims() ); $GLOBALS['wpdb'] = $sv;
do_action_qa( 'init' );
check( 'daily cron scheduled two hours out, once', isset( $GLOBALS['qa']['sched'][ ENVISION_GTAG_CLAIM_CRON ] ) && 'daily' === $GLOBALS['qa']['sched'][ ENVISION_GTAG_CLAIM_CRON ][1] && $GLOBALS['qa']['sched'][ ENVISION_GTAG_CLAIM_CRON ][0] >= time() + 2 * HOUR_IN_SECONDS - 5 );
check( 'cron hook is wired to the cleanup', isset( $GLOBALS['qa']['actions'][ ENVISION_GTAG_CLAIM_CRON ] ) );
$GLOBALS['qa']['claims'] = array();

/* 8. negative control: the checker itself rejects an unparked loader */
check( 'negative control: parked_loaders catches a parked loader', 1 === count( parked_loaders( '<script type="text/plain" data-xs-consent="marketing">var s="https://www.googletagmanager.com/gtag/js?id=G-X";</script>' ) ) );

ob_end_clean();
foreach ( $log as $l ) {
	echo $l, "\n";
}
echo 'GOOGLE TAG ' . ( $runs - $fails ) . "/$runs\n";
exit( $fails ? 1 : 0 );
