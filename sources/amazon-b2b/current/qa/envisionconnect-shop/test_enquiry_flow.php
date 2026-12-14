<?php
/**
 * Offline tests for the envisionconnect.shop trade enquiry flow (envc-enquiries.php, envc-enquiry-record.php,
 * envc-enquiries.js, envc-templates/page.php). The real files are loaded against stubbed WordPress and a fake $wpdb that
 * only records calls: no database, no mail, no network, no live store.
 * Run: php qa/envisionconnect-shop/test_enquiry_flow.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
define( 'OBJECT', 'OBJECT' );
define( 'ARRAY_A', 'ARRAY_A' );
define( 'MINUTE_IN_SECONDS', 60 );
define( 'HOUR_IN_SECONDS', 3600 );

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

/* ---- mbstring may be missing on this PHP: minimal UTF-8 stand-ins ---- */
if ( ! function_exists( 'mb_substr' ) ) {
	function mb_substr( $s, $start, $len = null ) {
		preg_match_all( '/./us', (string) $s, $m );
		return implode( '', array_slice( $m[0], $start, $len ) );
	}
}
if ( ! function_exists( 'mb_strlen' ) ) {
	function mb_strlen( $s ) {
		return (int) preg_match_all( '/./us', (string) $s );
	}
}

/* ---- WordPress stubs ---- */
$GLOBALS['hooks']      = array();
$GLOBALS['events']     = array();
$GLOBALS['transients'] = array();
$GLOBALS['options']    = array( 'envc_enquiries_schema' => 2 );
$GLOBALS['home']       = 'https://envisionconnect.shop';
$GLOBALS['logged_in']  = false;
$GLOBALS['caps']       = array();
$GLOBALS['mail_ok']    = true;
$GLOBALS['nonce_ok']   = true;
$GLOBALS['mails']      = array();

class WP_Post {}
class WC_Product {}
class WP_Error {
	public $code;
	public $data;
	public function __construct( $code = '', $message = '', $data = array() ) {
		$this->code = $code;
		$this->data = $data;
	}
}
function add_filter( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['hooks'][ $hook ][] = array( $cb, $prio ); return true; }
function add_action( $hook, $cb, $prio = 10, $args = 1 ) { return add_filter( $hook, $cb, $prio, $args ); }
function do_action( $hook, ...$args ) { $GLOBALS['events'][] = 'action:' . $hook; }
function apply_filters( $hook, $value ) { return $value; }
function home_url( $path = '' ) { return rtrim( $GLOBALS['home'], '/' ) . $path; }
function wp_parse_url( $url, $component = -1 ) { return -1 === $component ? parse_url( $url ) : parse_url( $url, $component ); }
function add_query_arg( ...$a ) {
	if ( is_array( $a[0] ) ) {
		list( $args, $url ) = $a;
	} else {
		$args = array( $a[0] => $a[1] );
		$url  = $a[2];
	}
	return $url . ( false === strpos( $url, '?' ) ? '?' : '&' ) . http_build_query( $args );
}
function wp_unslash( $v ) { return is_string( $v ) ? stripslashes( $v ) : $v; }
function sanitize_text_field( $v ) { return trim( preg_replace( '/[\r\n\t ]+/', ' ', strip_tags( (string) $v ) ) ); }
function sanitize_textarea_field( $v ) { return trim( strip_tags( (string) $v ) ); }
function sanitize_email( $v ) { return trim( (string) $v ); }
function is_email( $v ) { return (bool) filter_var( $v, FILTER_VALIDATE_EMAIL ); }
function sanitize_key( $v ) { return strtolower( preg_replace( '/[^a-z0-9_\-]/i', '', (string) $v ) ); }
function absint( $v ) { return abs( (int) $v ); }
function wp_check_invalid_utf8( $s ) { return (string) $s; }
function wp_strip_all_tags( $s ) { return strip_tags( (string) $s ); }
function wp_verify_nonce( $n, $a ) { return $GLOBALS['nonce_ok'] && 'envc_enquiry' === $a ? 1 : false; }
function get_post( $id ) { return null; }
function get_post_status( $id ) { return false; }
function get_permalink( $id ) { return home_url( '/?p=' . $id ); }
function get_post_meta( $id, $k, $s ) { return ''; }
function is_user_logged_in() { return $GLOBALS['logged_in']; }
function get_current_user_id() { return $GLOBALS['logged_in'] ? 7 : 0; }
function get_transient( $k ) { return $GLOBALS['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t ) { $GLOBALS['transients'][ $k ] = $v; return true; }
function get_option( $k ) { return $GLOBALS['options'][ $k ] ?? false; }
function esc_url_raw( $u ) { return (string) $u; }
function wp_json_encode( $v ) { return json_encode( $v ); }
function current_user_can( $cap ) { return in_array( $cap, $GLOBALS['caps'], true ); }
function rest_authorization_required_code() { return $GLOBALS['logged_in'] ? 403 : 401; }
function rest_ensure_response( $v ) { return $v; }
function wp_mail( $to, $subject, $body, $headers ) {
	$GLOBALS['events'][] = 'mail';
	$GLOBALS['mails'][]  = array( $to, $subject, $body, $headers );
	return $GLOBALS['mail_ok'];
}

class Fake_WPDB {
	public $prefix = 'ec_';
	public $queries = array();
	public $rows = array();
	public $fail = false;
	public $ignore_inserts = 0;
	public function prepare( $sql, ...$args ) {
		if ( 1 === count( $args ) && is_array( $args[0] ) ) {
			$args = $args[0];
		}
		$this->queries[] = array( 'prepare', $sql, $args );
		return $sql;
	}
	public function query( $sql ) {
		$GLOBALS['events'][] = 0 === strpos( $sql, 'INSERT' ) ? 'insert' : ( 0 === strpos( $sql, 'UPDATE' ) ? 'update' : 'query' );
		$this->queries[]     = array( 'query', $sql );
		if ( 0 === strpos( $sql, 'INSERT' ) && $this->ignore_inserts > 0 ) {
			$this->ignore_inserts--;
			return 0;
		}
		return $this->fail ? false : 1;
	}
	public function suppress_errors( $on ) { return false; }
	public function get_results( $sql, $mode ) { return $this->rows; }
}
$GLOBALS['wpdb'] = new Fake_WPDB();

$dir = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins';
require $dir . '/envc-enquiries.php';
require $dir . '/envc-enquiry-record.php';

/* ---- facts ---- */
$f = envc_enquiries_facts();
check( 'facts: mailbox', 'hello@envisionconnect.shop' === $f['mailbox'] );
$GLOBALS['options']['envc_staff_mailbox'] = 'staff@example.test';
check( 'facts: mailbox option overrides', 'staff@example.test' === envc_enquiries_facts()['mailbox'] );
$GLOBALS['options']['envc_staff_mailbox'] = 'not-an-email';
check( 'facts: invalid option falls back', 'hello@envisionconnect.shop' === envc_enquiries_facts()['mailbox'] );
unset( $GLOBALS['options']['envc_staff_mailbox'] );
check( 'facts: channel shop', 'shop' === $f['channel'] );
check( 'facts: ENQ- prefix', 'ENQ-' === $f['id_prefix'] );
check( 'facts: host', 'envisionconnect.shop' === $f['host'] );
check( 'facts: table', 'envc_enquiries' === $f['table'] && 'ec_envc_enquiries' === envc_enquiries_table() );
check( 'facts: retention 24 months', 24 === $f['retention_months'] );
check( 'facts: one WhatsApp number (R23)', '442046467221' === $f['whatsapp'] && 'https://wa.me/442046467221' === envc_whatsapp_url() );
check( 'facts: shown number is the printed (0) form', '+44 (0) 20 4646 7221' === envc_whatsapp_shown() && '+44 (0) 20 4646 7221' === envc_sales_phones()[0]['shown'] );
check( 'phones: exactly one line, the R23 number', 1 === count( envc_sales_phones() ) && '+442046467221' === envc_sales_phones()[0]['tel'] );
check( 'whatsapp text is url-encoded', 'https://wa.me/442046467221?text=a%20b%26c' === envc_whatsapp_url( 'a b&c' ) );

/* ---- host guard ---- */
check( 'host guard: live', envc_enquiries_on_shop_host() && envc_enquiries_record_on_host() );
$GLOBALS['home'] = 'https://envisionconnect.shop/stg-envc';
check( 'host guard: staging /stg-envc/ passes', envc_enquiries_on_shop_host() && envc_enquiries_record_on_host() );
$GLOBALS['home'] = 'https://example.com';
check( 'host guard: other host refused', ! envc_enquiries_on_shop_host() && ! envc_enquiries_record_on_host() );
$GLOBALS['home'] = 'https://envisionconnect.shop';

/* ---- id format ---- */
$id = envc_enquiry_new_id();
check( 'id format ENQ-YYMMDD-XXXXXX', 1 === preg_match( '/^ENQ-\d{6}-[0-9A-F]{6}$/', $id ) && 0 === strpos( $id, 'ENQ-' . gmdate( 'ymd' ) . '-' ) );
check( 'id valid accepts a new id', envc_enquiry_id_valid( $id ) );
foreach ( array( 'ENQ-12345-ABCDEF', 'ENQ-123456-abcdef', 'XYZ-123456-ABCDEF', 'ENQ-123456-ABCDEF<script>', '' ) as $bad ) {
	check( "id valid rejects '$bad'", ! envc_enquiry_id_valid( $bad ) );
}

/* ---- validation (rules of the source) ---- */
$ok_quote = array( 'quote', 'a@b.co', '', 'ACME Ltd', 'GB', 'SW1A 1AA', 'week', 'ABC123 x2', true, false );
check( 'valid quote passes', envc_enquiry_fields_valid( ...$ok_quote ) );
$cases = array(
	'bad email'            => array( 1, 'not-an-email' ),
	'no company'           => array( 3, '' ),
	'unknown country'      => array( 4, 'FR' ),
	'GB without postcode'  => array( 5, '' ),
	'bad postcode'         => array( 5, '<SW1>' ),
	'unknown urgency'      => array( 6, 'now' ),
	'parts too short'      => array( 7, 'ab' ),
	'not a business'       => array( 8, false ),
	'message over 5000'    => array( 2, str_repeat( 'x', 5001 ) ),
);
foreach ( $cases as $name => $c ) {
	$args          = $ok_quote;
	$args[ $c[0] ] = $c[1];
	check( "validation rejects quote: $name", ! envc_enquiry_fields_valid( ...$args ) );
}
$other = $ok_quote;
$other[4] = 'OTHER';
$other[5] = '';
check( 'OTHER country without postcode passes', envc_enquiry_fields_valid( ...$other ) );
$prod = $ok_quote;
$prod[7] = '';
$prod[9] = true;
check( 'product quote needs no parts list', envc_enquiry_fields_valid( ...$prod ) );
check( 'question with 10+ chars passes', envc_enquiry_fields_valid( 'question', 'a@b.co', 'Is this new?', '', '', '', '', '', false, true ) );
check( 'question under 10 chars rejected', ! envc_enquiry_fields_valid( 'question', 'a@b.co', 'short', '', '', '', '', '', false, true ) );
check( 'contact intent is not accepted on the shop', ! envc_enquiry_fields_valid( 'contact', 'a@b.co', 'Long enough message', '', '', '', '', '', false, false ) );

/* ---- the handler ---- */
function quote_post(): array {
	return array(
		'intent' => 'quote', 'envc_nonce' => 'n', 'email' => 'buyer@acme.test', 'company' => 'ACME Ltd', 'country' => 'GB',
		'postcode' => 'sw1a 1aa', 'urgency' => 'week', 'parts' => "ABC123 x2\nXYZ9 x1", 'business' => '1', 'buyer_name' => 'Pat',
	);
}
function reset_run(): void {
	$GLOBALS['events'] = array();
	$GLOBALS['mails']  = array();
	$GLOBALS['wpdb']->queries = array();
}
$_SERVER['REMOTE_ADDR'] = '203.0.113.5';

reset_run();
$_POST = quote_post();
$GLOBALS['nonce_ok'] = false;
$url = envc_enquiry_process();
check( 'bad nonce -> invalid, nothing stored or sent', false !== strpos( $url, 'enquiry_status=invalid' ) && array() === $GLOBALS['events'] );
$GLOBALS['nonce_ok'] = true;

reset_run();
$_POST = quote_post();
unset( $_POST['envc_nonce'] );
check( 'missing nonce -> invalid', false !== strpos( envc_enquiry_process(), 'enquiry_status=invalid' ) && array() === $GLOBALS['events'] );

reset_run();
$_POST = quote_post();
$_POST['website'] = 'http://spam.test';
$url = envc_enquiry_process();
check( 'honeypot -> told sent, nothing stored or mailed, no rate count', false !== strpos( $url, 'enquiry_status=sent' ) && false === strpos( $url, 'enquiry_id=' ) && array() === $GLOBALS['events'] && array() === $GLOBALS['transients'] );

reset_run();
$_POST = quote_post();
$_POST['company'] = '';
check( 'invalid form -> invalid, nothing stored', false !== strpos( envc_enquiry_process(), 'enquiry_status=invalid' ) && array() === $GLOBALS['events'] );

$GLOBALS['home'] = 'https://example.com';
reset_run();
$_POST = quote_post();
check( 'handler refuses off the shop host', false !== strpos( envc_enquiry_process(), 'enquiry_status=invalid' ) && array() === $GLOBALS['events'] );
$GLOBALS['home'] = 'https://envisionconnect.shop';

reset_run();
$_POST = quote_post();
$url = envc_enquiry_process();
$ins = array_search( 'insert', $GLOBALS['events'], true );
$mai = array_search( 'mail', $GLOBALS['events'], true );
check( 'record saved BEFORE mail', false !== $ins && false !== $mai && $ins < $mai );
check( 'mail_sent marked after mail', array_search( 'update', $GLOBALS['events'], true ) > $mai );
check( 'mail goes to the shop mailbox only', 'hello@envisionconnect.shop' === $GLOBALS['mails'][0][0] );
check( 'mail carries channel shop and reply-to buyer', false !== strpos( $GLOBALS['mails'][0][2], 'Channel: shop' ) && array( 'Reply-To: buyer@acme.test' ) === $GLOBALS['mails'][0][3] );
check( 'success redirect carries a valid ENQ id', 1 === preg_match( '/enquiry_status=sent&enquiry_id=(ENQ-\d{6}-[0-9A-F]{6})/', $url ) );
check( 'postcode upper-cased', false !== strpos( $GLOBALS['mails'][0][2], 'SW1A 1AA' ) );
check( 'sent action fired', in_array( 'action:envc_enquiry_sent', $GLOBALS['events'], true ) );
$insert_sql = '';
foreach ( $GLOBALS['wpdb']->queries as $q ) {
	if ( 'prepare' === $q[0] && 0 === strpos( $q[1], 'INSERT IGNORE INTO ec_envc_enquiries' ) ) {
		$insert_sql = $q[1];
		$insert_args = $q[2];
	}
}
check( 'insert is a prepared statement with placeholders only', '' !== $insert_sql && false === strpos( $insert_sql, 'buyer@acme.test' ) && in_array( 'buyer@acme.test', $insert_args, true ) );

reset_run();
$GLOBALS['transients'] = array();
$GLOBALS['mail_ok'] = false;
$_POST = quote_post();
$url = envc_enquiry_process();
check( 'mail failure: lead still stored and the visitor gets the reference', in_array( 'insert', $GLOBALS['events'], true ) && false !== strpos( $url, 'enquiry_status=sent&enquiry_id=ENQ-' ) && ! in_array( 'update', $GLOBALS['events'], true ) );
reset_run();
$GLOBALS['wpdb']->fail = true;
$_POST = quote_post();
$url = envc_enquiry_process();
check( 'store AND mail failure -> error', false !== strpos( $url, 'enquiry_status=error' ) );
$GLOBALS['wpdb']->fail = false;
$GLOBALS['mail_ok'] = true;

/* ---- an ignored INSERT (enquiry id collision) is not a stored enquiry: retry with a fresh id, never report success for it ---- */
reset_run();
$GLOBALS['transients'] = array();
$GLOBALS['wpdb']->ignore_inserts = 1;
$_POST = quote_post();
$url = envc_enquiry_process();
$n_ins = count( array_keys( $GLOBALS['events'], 'insert', true ) );
check( 'id collision: retried with a fresh id and stored on the second insert', 2 === $n_ins && false !== strpos( $url, 'enquiry_status=sent' ) && in_array( 'update', $GLOBALS['events'], true ) && false === strpos( $GLOBALS['mails'][0][2], 'only copy' ) );
reset_run();
$GLOBALS['transients'] = array();
$GLOBALS['wpdb']->ignore_inserts = 3;
$_POST = quote_post();
$url = envc_enquiry_process();
check( 'id collision x3: nothing stored, mail says it is the only copy, mail_sent never marked', 3 === count( array_keys( $GLOBALS['events'], 'insert', true ) ) && false !== strpos( $GLOBALS['mails'][0][2], 'only copy' ) && ! in_array( 'update', $GLOBALS['events'], true ) );
$GLOBALS['wpdb']->ignore_inserts = 0;

/* ---- rate limit: 4 per visitor per 10 minutes ---- */
$GLOBALS['transients'] = array();
$statuses = array();
for ( $i = 0; $i < 5; $i++ ) {
	reset_run();
	$_POST = quote_post();
	$statuses[] = false !== strpos( envc_enquiry_process(), 'enquiry_status=rate' ) ? 'rate' : 'ok';
}
check( 'rate limit: 4 accepted then refused', array( 'ok', 'ok', 'ok', 'ok', 'rate' ) === $statuses );
check( 'rate-limited request stores and mails nothing', array() === $GLOBALS['events'] );
$_SERVER['REMOTE_ADDR'] = '198.51.100.9';
reset_run();
$_POST = quote_post();
check( 'another visitor is not limited', false === strpos( envc_enquiry_process(), 'enquiry_status=rate' ) );
check( 'rate subject: IPv6 /64', envc_enquiry_rate_subject( '2001:db8:1:2:3:4:5:6' ) === envc_enquiry_rate_subject( '2001:db8:1:2:ffff::1' ) );
check( 'rate subject: IPv4-mapped is the IPv4', '192.0.2.1' === envc_enquiry_rate_subject( '::ffff:192.0.2.1' ) );
$keys = implode( ',', array_keys( $GLOBALS['transients'] ) );
check( 'rate key holds no raw IP', false === strpos( $keys, '203.0.113.5' ) && 0 === strpos( $keys, 'envc_enquiry_' ) );

/* ---- REST ---- */
$GLOBALS['logged_in'] = false;
$GLOBALS['caps'] = array();
$p = envc_enquiries_rest_permission();
check( 'REST: anonymous -> 401', $p instanceof WP_Error && 401 === $p->data['status'] );
$GLOBALS['logged_in'] = true;
$GLOBALS['caps'] = array( 'read', 'edit_posts' );
$p = envc_enquiries_rest_permission();
check( 'REST: account without manage_woocommerce -> 403', $p instanceof WP_Error && 403 === $p->data['status'] );
$GLOBALS['caps'] = array( 'manage_woocommerce' );
check( 'REST: manage_woocommerce -> allowed', true === envc_enquiries_rest_permission() );
$GLOBALS['logged_in'] = false;
$GLOBALS['hooks']['rest_api_init'] = array();
function register_rest_route( $ns, $route, $args, $override = false ) { $GLOBALS['registered_route'] = array( $ns, $route, $args ); }
envc_enquiries_rest_register();
$r = $GLOBALS['registered_route'] ?? null;
check( 'REST: same path as the main store', is_array( $r ) && 'wc/envision/v1' === $r[0] && '/enquiries' === $r[1] && 'GET' === $r[2]['methods'] && 'envc_enquiries_rest_permission' === $r[2]['permission_callback'] );
class Fake_Request {
	public $p;
	public function __construct( $p ) { $this->p = $p; }
	public function get_param( $k ) { return $this->p[ $k ] ?? null; }
}
$GLOBALS['wpdb']->rows = array(
	array( 'id' => '11', 'enquiry_id' => 'ENQ-261202-ABC123', 'created_gmt' => '2026-12-02 10:00:00', 'intent' => 'quote', 'email' => 'a@b.co', 'product_id' => null, 'quantity' => null, 'guest' => '1', 'account_id' => null, 'mail_sent' => '1', 'click_ids' => '{"gclid":"x1"}' ),
);
$GLOBALS['wpdb']->queries = array();
$res = envc_enquiries_rest_list( new Fake_Request( array( 'after_id' => 10, 'limit' => 500 ) ) );
check( 'REST: response carries channel shop', 'shop' === $res['channel'] && 'shop' === $res['enquiries'][0]['channel'] );
check( 'REST: max_id and types', 11 === $res['max_id'] && 11 === $res['enquiries'][0]['id'] && true === $res['enquiries'][0]['mail_sent'] && null === $res['enquiries'][0]['product_id'] );
check( 'REST: created_gmt ISO Z', '2026-12-02T10:00:00Z' === $res['enquiries'][0]['created_gmt'] );
$sel = $GLOBALS['wpdb']->queries[0];
check( 'REST: prepared select, limit capped at 100', 'prepare' === $sel[0] && false !== strpos( $sel[1], 'WHERE id > %d ORDER BY id ASC LIMIT %d' ) && array( 10, 100 ) === $sel[2] );

/* ---- retention ---- */
$now = gmmktime( 12, 0, 0, 12, 2, 2026 );
check( 'retention cutoff: 24 months back, first of month', '2024-12-01 00:00:00' === envc_enquiries_retention_cutoff( 24, $now ) );
$leap = gmmktime( 3, 0, 0, 2, 29, 2028 );
check( 'retention cutoff: leap day never deletes early', '2026-02-01 00:00:00' === envc_enquiries_retention_cutoff( 24, $leap ) );
$GLOBALS['wpdb']->queries = array();
envc_enquiries_purge();
$del = $GLOBALS['wpdb']->queries[0] ?? array();
check( 'purge: prepared DELETE on the shop table only', isset( $del[1] ) && 'DELETE FROM ec_envc_enquiries WHERE created_gmt < %s' === $del[1] && 1 === preg_match( '/^\d{4}-\d{2}-01 00:00:00$/', (string) $del[2][0] ) );

/* ---- static content scans over every new file ---- */
$files = array(
	$dir . '/envc-enquiries.php',
	$dir . '/envc-enquiry-record.php',
	$dir . '/envc-enquiries.js',
	$dir . '/envc-templates/page.php',
);
$allowed_digits = '442046467221';
foreach ( $files as $file ) {
	$src  = (string) file_get_contents( $file );
	$name = basename( $file );
	check( "$name: no envision-connect.com", false === stripos( $src, 'envision-connect.com' ) );
	check( "$name: no sales@ mailbox", false === stripos( $src, 'sales@' ) );
	check( "$name: no Dutch (+31) number", ! preg_match( '/\+\s*31/', $src ) );
	check( "$name: no UK address words", ! preg_match( '/\b(London|Princess Road|Greater London)\b/i', $src ) );
	check( "$name: no third-party script/pixel host", ! preg_match( '/googletagmanager|google-analytics|connect\.facebook|gtag\(|fbq\(|localStorage|sessionStorage|document\.cookie|setcookie/i', $src ) );
	check( "$name: no 'ships today' claim", false === stripos( $src, 'ships today' ) && false === stripos( $src, 'in stock' ) );
	// Every phone-like run (9+ digits, spaces/dashes/dots/brackets between) must be the one R23 number. SVG icon path
	// data (d="M..." attributes and the script's 'M...z' strings) is drawing coordinates, not numbers, and is left out.
	$scan = (string) preg_replace( array( '/\bd="M[^"]*"/', "/'M[0-9][^']*z'/" ), '', $src );
	check( "$name: icon paths are the only stripped text", strlen( $scan ) > strlen( $src ) / 2 );
	preg_match_all( '/\+?\d[\d\s().\-]{7,}\d/', $scan, $m );
	$bad = array();
	foreach ( $m[0] as $run ) {
		$digits = preg_replace( '/\D/', '', str_replace( '(0)', '', $run ) );   // the printed UK form carries a (0) trunk prefix.
		if ( strlen( $digits ) >= 9 && $allowed_digits !== $digits ) {
			// Dates and timestamps are not phone numbers.
			if ( preg_match( '/^\d{4}-\d{2}-\d{2}/', trim( $run ) ) ) {
				continue;
			}
			$bad[] = $run;
		}
	}
	check( "$name: the only phone/WhatsApp digits are 442046467221", array() === $bad );
	preg_match_all( '/\+44[\d\s()]*/', $src, $plus44 );
	$plus_ok = true;
	foreach ( $plus44[0] as $hit ) {
		$plus_ok = $plus_ok && $allowed_digits === preg_replace( '/\D/', '', str_replace( '(0)', '', $hit ) );
	}
	check( "$name: every +44 is the one UK number (+44 20 4646 7221 or +44 (0) 20 4646 7221)", $plus_ok );
	preg_match_all( '#wa\.me/(\d+)#', $src, $wa );
	check( "$name: every wa.me link is wa.me/442046467221", array() === array_diff( $wa[1], array( $allowed_digits ) ) );
}
$all = '';
foreach ( $files as $file ) {
	$all .= (string) file_get_contents( $file );
}
check( 'the number is written in exactly one place (the facts function)', 1 === substr_count( $all, "'442046467221'" ) && 1 === substr_count( $all, "'+44 (0) 20 4646 7221'" ) && 1 === substr_count( $all, "'+442046467221'" ) );
check( 'no price output in the template', false === strpos( (string) file_get_contents( $dir . '/envc-templates/page.php' ), 'price_html' ) && false === strpos( (string) file_get_contents( $dir . '/envc-templates/page.php' ), 'price_or_enquiry' ) );
check( 'no function or constant left with the envision_ / ENVISION_ prefix', ! preg_match( '/function\s+envision_|const\s+ENVISION_|define\(\s*\'ENVISION_/', $all ) );
check( 'honeypot field present and hidden in template', false !== strpos( $all, 'name="website" tabindex="-1"' ) && false !== strpos( $all, '.envc-trap{position:absolute' ) );
check( 'nonce field in template', false !== strpos( $all, "wp_nonce_field( 'envc_enquiry', 'envc_nonce' )" ) );

foreach ( $log as $line ) {
	echo $line . "\n";
}
echo ( $fails ? 'FAILED' : 'OK' ) . " ($runs checks, $fails failures)\n";
exit( $fails ? 1 : 0 );
