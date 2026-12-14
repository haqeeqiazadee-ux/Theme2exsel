<?php
/**
 * B14 store-side harness: envision_enquiry_submit() + envision-enquiry-record.php against WordPress stand-ins
 * (tests/wp_stubs.php). No WordPress, database, mail server or network. Prints one line per check and a verdict;
 * exits 1 on any failure.
 *
 *   php roadmap/phase2/amazon_own/envision-connect/tests/enquiry_record_test.php
 */

require __DIR__ . '/wp_stubs.php';
$GLOBALS['learn_calls'] = 0;
// Stand-in for the learning log in envision-nl-price.php: counts how often the handler calls it (guests included).
function envision_learning_log_enquiry() { ++$GLOBALS['learn_calls']; }
require __DIR__ . '/../mu-plugins/envision-enquiries.php';
require __DIR__ . '/../mu-plugins/envision-enquiry-record.php';

$log_file = tempnam( sys_get_temp_dir(), 'enqlog' );
ini_set( 'log_errors', '1' );
ini_set( 'error_log', $log_file );

$GLOBALS['results'] = array();
function check( string $name, bool $ok, $detail = '' ) {
	$GLOBALS['results'][] = $ok;
	echo ( $ok ? 'PASS ' : 'FAIL ' ) . $name . ( $ok || '' === $detail ? '' : '  -> ' . json_encode( $detail ) ) . "\n";
}
function db() {
	return $GLOBALS['wpdb'];
}
function rows_for( string $enquiry_id ): array {
	return array_values( array_filter( db()->rows, function ( $r ) use ( $enquiry_id ) {
		return $r['enquiry_id'] === $enquiry_id;
	} ) );
}
function log_text(): string {
	return (string) file_get_contents( $GLOBALS['log_file'] );
}

function last_sales_mail(): array {
	$sales = array_values( array_filter( $GLOBALS['stub']['mail'], function ( $m ) {
		return 'sales@envision-connect.com' === $m['to'];
	} ) );
	return $sales ? end( $sales ) : array();
}
function mails_to( string $address ): array {
	return array_values( array_filter( $GLOBALS['stub']['mail'], function ( $m ) use ( $address ) {
		return $address === $m['to'];
	} ) );
}

/** Post one form submission through the real handler; returns status, enquiry_id, mails sent, rows added. */
function submit( array $post, string $ip, string $referer = '' ): array {
	$_POST = $post;
	$_REQUEST = $post;
	$_SERVER['REMOTE_ADDR'] = $ip;
	if ( '' === $referer ) {
		unset( $_SERVER['HTTP_REFERER'] );
	} else {
		$_SERVER['HTTP_REFERER'] = $referer;
	}
	$mails = count( $GLOBALS['stub']['mail'] );
	$rows = count( db()->rows );
	$to_sales = function (): int {
		return count( array_filter( $GLOBALS['stub']['mail'], function ( $m ) {
			return 'sales@envision-connect.com' === $m['to'];
		} ) );
	};
	$sales_before = $to_sales();
	$location = '';
	try {
		envision_enquiry_submit();
	} catch ( StubRedirect $e ) {
		$location = $e->getMessage();
	}
	$query = array();
	parse_str( (string) parse_url( $location, PHP_URL_QUERY ), $query );
	return array(
		'status' => $query['enquiry_status'] ?? '',
		'id'     => $query['enquiry_id'] ?? '',
		'mails'  => $to_sales() - $sales_before,                                  // to the sales mailbox
		'confirms' => count( $GLOBALS['stub']['mail'] ) - $mails - ( $to_sales() - $sales_before ),   // to the buyer (R25)
		'rows'   => count( db()->rows ) - $rows,
	);
}

/* ---- fixtures ---- */
$GLOBALS['stub']['posts'][501] = new WP_Post( array( 'ID' => 501, 'post_type' => 'product', 'post_status' => 'publish', 'post_title' => 'Cisco SFP Module' ) );
$GLOBALS['stub']['posts'][502] = new WP_Post( array( 'ID' => 502, 'post_type' => 'product', 'post_status' => 'publish', 'post_title' => 'HP Toner 305A' ) );
$GLOBALS['stub']['meta'][501] = array( '_sku' => 'SFP-10G-SR', 'exsel_universal_id' => 'UPI-7f3a9c', 'envision_gtin14' => '05012345678900' );
$GLOBALS['stub']['meta'][502] = array( '_sku' => 'CE410A' );
$contract = array(
	'id', 'enquiry_id', 'created_gmt', 'intent', 'email', 'buyer_name', 'company', 'phone', 'country', 'postcode', 'urgency',
	'parts', 'message', 'product_id', 'sku', 'quantity', 'universal_id', 'gtin14', 'source_url', 'referrer_url', 'utm_source',
	'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid', 'gbraid', 'wbraid', 'click_ids', 'guest', 'account_id', 'mail_sent',
);
db()->sizes = array(
	'enquiry_id' => 20, 'intent' => 10, 'email' => 254, 'buyer_name' => 100, 'company' => 150, 'phone' => 40, 'country' => 10,
	'postcode' => 12, 'urgency' => 10, 'sku' => 100, 'universal_id' => 100, 'gtin14' => 14, 'source_url' => 500, 'referrer_url' => 500,
	'utm_source' => 100, 'utm_medium' => 100, 'utm_campaign' => 100, 'utm_term' => 100, 'utm_content' => 100,
	'gclid' => 255, 'gbraid' => 255, 'wbraid' => 255,
);
$base = array(
	'action' => 'envision_enquiry', 'envision_nonce' => 'good-nonce', 'intent' => 'quote', 'email' => 'buyer@example.com',
	'buyer_name' => 'Test Buyer', 'company' => 'Test Trading Ltd', 'phone' => '+44 20 0000 0000', 'country' => 'GB',
	'postcode' => 'sw1a 1aa', 'urgency' => 'week', 'parts' => "P/N TEST-001 x 4", 'business' => '1', 'message' => '',
);
$ip = 0;
function next_ip() {
	global $ip;
	return '203.0.113.' . ( 10 + $ip++ );
}

/* ---- install: only on the live host, once per schema version ---- */
$GLOBALS['stub']['home'] = 'https://staging.example.test';
do_action( 'init' );
check( 'install: not on a non-live host', 0 === count( $GLOBALS['stub']['dbdelta'] ) && false === get_option( 'envision_enquiries_schema' ) && ! wp_next_scheduled( ENVISION_ENQUIRIES_CRON ) );
$GLOBALS['stub']['home'] = 'https://envision-connect.com';
do_action( 'init' );
do_action( 'init' );
$ddl = $GLOBALS['stub']['dbdelta'][0] ?? '';
$missing = array_filter( $contract, function ( $c ) use ( $ddl ) {
	return ! preg_match( '/^  ' . $c . ' /m', $ddl );
} );
check( 'install: dbDelta once, schema option = 2 (click_ids)', 1 === count( $GLOBALS['stub']['dbdelta'] ) && 2 === get_option( 'envision_enquiries_schema' ) );
check( 'install: every contract column + UNIQUE enquiry_id + PRIMARY KEY', ! $missing && false !== strpos( $ddl, 'UNIQUE KEY enquiry_id (enquiry_id)' ) && false !== strpos( $ddl, 'PRIMARY KEY  (id)' ) && false !== strpos( $ddl, 'CREATE TABLE wp_envision_enquiries (' ), array_values( $missing ) );
check( 'retention: daily cron scheduled on the live host', array( 'daily' ) === array_slice( $GLOBALS['stub']['cron'][ ENVISION_ENQUIRIES_CRON ] ?? array(), 1 ) );

/* ---- valid guest quote: product ids from meta, UTM from POST (wins over the referer, no mixing) ---- */
$post = array_merge( $base, array(
	'parts' => '', 'product_id' => 501, 'quantity' => 3,
	'attr_utm_source' => 'google', 'attr_utm_medium' => 'cpc', 'attr_utm_campaign' => 'spring%20sale', 'attr_gclid' => 'Cj0KCQ_abc-123',
) );
$GLOBALS['stub']['fired'] = array();
$r = submit( $post, next_ip(), 'https://envision-connect.com/trade-enquiry/?intent=quote&product_id=501&utm_source=bing&utm_term=leak&foo=bar' );
$row = rows_for( $r['id'] )[0] ?? array();
$mail = last_sales_mail();
check( 'valid quote: sent, one row under the ENQ id shown to the visitor', 'sent' === $r['status'] && envision_enquiry_id_valid( $r['id'] ) && 1 === $r['rows'] && 1 === $r['mails'], $r );
check( 'valid quote: mail (to sales, From sales@ per R24, ENQ id in subject and body, Reply-To the visitor)', 'sales@envision-connect.com' === $mail['to'] && false !== strpos( $mail['subject'], $r['id'] ) && false !== strpos( $mail['message'], 'Enquiry ID: ' . $r['id'] ) && array( 'From: Envision Connect <sales@envision-connect.com>', 'Reply-To: buyer@example.com' ) === $mail['headers'] );
check( 'valid quote: mail_sent = 2 (sales mail + buyer confirmation logged on the row)', '2' === ( $row['mail_sent'] ?? '' ), $row );
check( 'valid quote: buyer fields stored', 'quote' === $row['intent'] && 'buyer@example.com' === $row['email'] && 'Test Buyer' === $row['buyer_name'] && 'Test Trading Ltd' === $row['company'] && 'GB' === $row['country'] && 'SW1A 1AA' === $row['postcode'] && 'week' === $row['urgency'] && '+44 20 0000 0000' === $row['phone'], $row );
check( 'valid quote: product id, sku, quantity, universal_id and gtin14 from product meta', '501' === $row['product_id'] && 'SFP-10G-SR' === $row['sku'] && '3' === $row['quantity'] && 'UPI-7f3a9c' === $row['universal_id'] && '05012345678900' === $row['gtin14'], $row );
check( 'valid quote: source_url equals the mail Page: line', 'https://envision-connect.com/product/item-501/' === $row['source_url'] && false !== strpos( $mail['message'], 'Page: ' . $row['source_url'] ), $row['source_url'] );
check( 'valid quote: UTM/gclid from POST, referer values not mixed in', 'google' === $row['utm_source'] && 'cpc' === $row['utm_medium'] && 'spring%20sale' === $row['utm_campaign'] && 'Cj0KCQ_abc-123' === $row['gclid'] && '' === $row['utm_term'] && '' === $row['gbraid'], $row );
check( 'valid quote: referrer_url = path + allow-listed query only', '/trade-enquiry/?utm_source=bing&utm_term=leak' === $row['referrer_url'], $row['referrer_url'] );
check( 'valid quote: guest row, no account, created_gmt set', '1' === $row['guest'] && null === $row['account_id'] && preg_match( '/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/', $row['created_gmt'] ), $row );
$sent_ctx = array_values( array_filter( $GLOBALS['stub']['fired'], function ( $f ) {
	return 'envision_enquiry_sent' === $f[0];
} ) );
check( 'valid quote: envision_enquiry_sent context unchanged (no personal data)', 1 === count( $sent_ctx ) && array( 'enquiry_id' => $r['id'], 'intent' => 'quote', 'product_id' => 501, 'quantity' => 3, 'country' => 'GB', 'guest' => true ) === $sent_ctx[0][1][0], $sent_ctx );

/* ---- UTM from the same-site referer when the form sent none ---- */
$r = submit( array_merge( $base, array( 'parts' => '', 'product_id' => 502, 'quantity' => 1 ) ), next_ip(), 'https://envision-connect.com/trade-enquiry/?intent=quote&product_id=502&utm_source=newsletter&utm_campaign=Black+Friday&gbraid=0AAAAx-y&gclid[]=arr' );
$row = rows_for( $r['id'] )[0] ?? array();
check( 'referer fallback: utm_source/utm_campaign/gbraid taken, array value ignored', 'sent' === $r['status'] && 'newsletter' === $row['utm_source'] && 'Black%20Friday' === $row['utm_campaign'] && '0AAAAx-y' === $row['gbraid'] && '' === $row['gclid'], $row );
check( 'referer fallback: referrer_url sanitised', '/trade-enquiry/?utm_source=newsletter&utm_campaign=Black%20Friday&gbraid=0AAAAx-y' === $row['referrer_url'], $row['referrer_url'] );
check( 'referer fallback: product without stamps stores empty universal_id/gtin14', '502' === $row['product_id'] && '' === $row['universal_id'] && '' === $row['gtin14'] && 'CE410A' === $row['sku'] );

/* ---- external or odd referers are ignored ---- */
$r = submit( $base, next_ip(), 'https://evil.example.com/trade-enquiry/?utm_source=evil' );
$row = rows_for( $r['id'] )[0] ?? array();
check( 'external referer: no attribution, no referrer_url', 'sent' === $r['status'] && '' === $row['utm_source'] && '' === $row['referrer_url'], $row );
check( 'parts-only quote: product_id, quantity NULL; sku empty', null === $row['product_id'] && null === $row['quantity'] && '' === $row['sku'] && 'https://envision-connect.com/contact-us/' === $row['source_url'], $row );
$r = submit( $base, next_ip(), 'javascript://envision-connect.com/x?utm_source=x' );
$row = rows_for( $r['id'] )[0] ?? array();
check( 'non-http referer: ignored', '' === $row['utm_source'] && '' === $row['referrer_url'], $row );
$r = submit( $base, next_ip(), 'https://user:pw@envision-connect.com/x?utm_source=x' );
$row = rows_for( $r['id'] )[0] ?? array();
check( 'referer with credentials: ignored', '' === $row['utm_source'] && '' === $row['referrer_url'], $row );

/* ---- hostile attribution ---- */
$hostile = array_merge( $base, array(
	'attr_utm_source'   => '"><script>alert(1)</script>',
	'attr_utm_medium'   => str_repeat( 'a', 500 ),
	'attr_utm_campaign' => array( 'x' ),
	'attr_utm_term'     => "a'b\\\"c",
	'attr_utm_content'  => 'ok%4',
	'attr_gclid'        => str_repeat( 'g', 300 ),
	'attr_wbraid'       => "x\r\ny",
	'attr_evil'         => 'ignored',
) );
$r = submit( $hostile, next_ip(), 'https://envision-connect.com/p/<script>"/?utm_medium=' . str_repeat( 'z', 600 ) );
$row = rows_for( $r['id'] )[0] ?? array();
check( 'hostile: still sent and stored', 'sent' === $r['status'] && 1 === $r['rows'], $r );
check( 'hostile: quotes and tags stripped', 'scriptalert1script' === $row['utm_source'] && 'abc' === $row['utm_term'] && 'xy' === $row['wbraid'], $row );
check( 'hostile: 500/300-char values cut to the column (100/255)', str_repeat( 'a', 100 ) === $row['utm_medium'] && str_repeat( 'g', 255 ) === $row['gclid'] );
check( 'hostile: array-valued field ignored; broken %XX tail trimmed', '' === $row['utm_campaign'] && 'ok' === $row['utm_content'], $row );
check( 'hostile: referrer_url path sanitised and cut to 500', 500 >= strlen( $row['referrer_url'] ) && 0 === strpos( $row['referrer_url'], '/p/script/?utm_medium=zzz' ) && ! preg_match( '/[<>"\']/', $row['referrer_url'] ), $row['referrer_url'] );
check( 'hostile: nothing outside the allowed characters in any attribution column', ! array_filter( array_intersect_key( $row, envision_enquiry_attr_keys() ), function ( $v ) {
	return (bool) preg_match( '/[^A-Za-z0-9._~:+%-]/', $v );
} ) );

/* ---- mail failure keeps the row ---- */
$GLOBALS['stub']['mail_ok'] = false;
$r = submit( $base, next_ip() );
$GLOBALS['stub']['mail_ok'] = true;
$errored = last_sales_mail();
preg_match( '/Enquiry ID: (ENQ-\d{6}-[0-9A-F]{6})/', $errored['message'], $m );
$row = rows_for( $m[1] ?? '' )[0] ?? array();
check( 'mail failure: visitor sees error, row kept with mail_sent = 0', 'error' === $r['status'] && 1 === $r['rows'] && '0' === ( $row['mail_sent'] ?? '' ), $r );

/* ---- rejected submissions store nothing ---- */
$r = submit( array_merge( $base, array( 'envision_hp_ref' => 'http://spam.example' ) ), next_ip() );
check( 'honeypot: no row, no mail (visitor still told sent)', 'sent' === $r['status'] && 0 === $r['rows'] && 0 === $r['mails'], $r );
check( 'honeypot: flagged so the Meta Lead event is not queued for a bot', ! empty( $GLOBALS['envision_enquiry_trap'] ) );
unset( $GLOBALS['envision_enquiry_trap'] );
/* backlog GUEST-LEARN-01: the handler (not a signed-in-only hook) calls the learning log after an accepted, mailed enquiry */
$learn_before = $GLOBALS['learn_calls'];
$r = submit( $base, next_ip() );
check( 'learning log: called once for an accepted guest enquiry (no login in the harness)', 'sent' === $r['status'] && $GLOBALS['learn_calls'] === $learn_before + 1, $r );
$learn_before = $GLOBALS['learn_calls'];
submit( array_merge( $base, array( 'envision_hp_ref' => 'bot' ) ), next_ip() );
submit( array_merge( $base, array( 'envision_nonce' => 'forged' ) ), next_ip() );
submit( array_merge( $base, array( 'email' => 'not-an-email' ) ), next_ip() );
check( 'learning log: not called for a trap hit, a forged nonce or an invalid form', $GLOBALS['learn_calls'] === $learn_before );
/* backlog GUEST-FORM-02: the old autofill-prone field name no longer drops a real lead */
$r = submit( array_merge( $base, array( 'website' => 'https://my-company.example' ) ), next_ip() );
check( 'autofilled "website" field no longer trips the trap: lead stored and mailed', 'sent' === $r['status'] && 1 === $r['rows'] && $r['mails'] >= 1, $r );
$r = submit( array_merge( $base, array( 'envision_nonce' => 'forged' ) ), next_ip() );
check( 'invalid nonce: no row, no mail', 'expired' === $r['status'] && 0 === $r['rows'] && 0 === $r['mails'], $r );
$r = submit( array_merge( $base, array( 'envision_nonce' => array( 'good-nonce' ) ) ), next_ip() );
check( 'array nonce: no row', 'expired' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $base, array( 'email' => '' ) ), next_ip() );
check( 'failed validation (no email): no row', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
/* R47-E: a quote needs what the buyer needs, the quantity and an email; every other field is optional */
$min = array( 'action' => 'envision_enquiry', 'envision_nonce' => 'good-nonce', 'intent' => 'quote', 'email' => 'min@example.com' );
$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2' ) ), next_ip() );
$row = rows_for( $r['id'] )[0] ?? array(); $mail = last_sales_mail();
check( 'R47-E: parts + email only is accepted and recorded with empty company/phone/country/postcode/urgency', 'sent' === $r['status'] && 1 === $r['rows'] && '' === $row['company'] && '' === $row['phone'] && '' === $row['country'] && '' === $row['postcode'] && '' === $row['urgency'], array( $r, $row ) );
check( 'R47-E: the sales mail says not given / not stated instead of failing', false !== strpos( $mail['message'], 'Deliver to: not given' ) && false !== strpos( $mail['message'], 'Urgency: not given' ) && false !== strpos( $mail['message'], 'Business purchase: not stated' ), $mail['message'] );
$r = submit( array_merge( $min, array( 'product_id' => 501, 'quantity' => 4 ) ), next_ip() );
check( 'R47-E: product + quantity + email only is accepted', 'sent' === $r['status'] && 1 === $r['rows'], $r );
$r = submit( array_merge( $min, array( 'product_id' => 501 ) ), next_ip() );
check( 'R47-E: NEGATIVE CONTROL a product quote without the quantity is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $min, array( 'product_id' => 501, 'quantity' => '2x' ) ), next_ip() );
check( 'R47-E: a malformed quantity (2x) is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
foreach ( array( '-3', '1.5', '1000', '0' ) as $q ) {
	$r = submit( array_merge( $min, array( 'product_id' => 501, 'quantity' => $q ) ), next_ip() );
	check( "R47-E: quantity $q is refused", 'invalid' === $r['status'] && 0 === $r['rows'], $r );
}
$r = submit( array_merge( $min, array( 'product_id' => 501, 'quantity' => array( '3' ) ) ), next_ip() );
check( 'R47-E: an array quantity is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
foreach ( array( array( 'x' ), 'yes', '0x' ) as $b ) {
	$r = submit( array_merge( $base, array( 'business' => $b ) ), next_ip() );
	check( 'R47-E: an invalid business value (array/arbitrary) is refused, nothing stored or mailed', 'invalid' === $r['status'] && 0 === $r['rows'] && 0 === $r['mails'], $r );
}
$r = submit( array_merge( $base, array( 'business' => '1' ) ), next_ip() );
check( 'R47-E: business=1 is confirmed in the mail', 'sent' === $r['status'] && 1 === $r['rows'] && false !== strpos( last_sales_mail()['message'], 'Business purchase: confirmed by the buyer' ), $r );
$r = submit( array_merge( $min, array( 'product_id' => 501, 'quantity' => 0 ) ), next_ip() );
check( 'R47-E: a zero quantity is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( $min, next_ip() );
check( 'R47-E: NEGATIVE CONTROL no product and no parts list is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2', 'country' => 'ZZ' ) ), next_ip() );
check( 'R47-E: an optional field that is given must still be valid (unknown country refused)', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2', 'postcode' => 'X' ) ), next_ip() );
check( 'R47-E: a malformed postcode that is given is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
foreach ( array( 'country', 'postcode', 'urgency', 'company', 'phone' ) as $f ) {
	$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2', $f => array( 'x' ) ) ), next_ip() );
	check( "R47-E: an array $f is given and invalid", 'invalid' === $r['status'] && 0 === $r['rows'], $r );
}
$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2', 'postcode' => '<<>>' ) ), next_ip() );
check( 'R47-E: a postcode that sanitises to nothing is given and refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2', 'country' => '<<>>' ) ), next_ip() );
check( 'R47-E: a country that sanitises to nothing is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $min, array( 'parts' => 'P/N MIN-001 x 2', 'urgency' => 'whenever' ) ), next_ip() );
check( 'R47-E: an unknown urgency that is given is refused', 'invalid' === $r['status'] && 0 === $r['rows'], $r );
$r = submit( array_merge( $base, array( 'business' => '' ) ), next_ip() );
$mail = last_sales_mail();
check( 'R47-E: the business tick is optional and recorded honestly in the mail', 'sent' === $r['status'] && false !== strpos( $mail['message'], 'Business purchase: not stated' ), $r );
$form = file_get_contents( __DIR__ . '/../mu-plugins/envision-templates/page.php' );
foreach ( array( 'company', 'phone', 'country', 'postcode', 'urgency', 'business' ) as $f ) {
	check( "R47-E: form field $f is not required", 1 !== preg_match( '/id="envision-' . $f . '"[^\n]*\srequired/', $form ), $f );
}
check( 'R47-E: the form still requires email and quantity', 1 === preg_match( '/id="envision-email"[^
]*\srequired/', $form ) && 1 === preg_match( '/id="envision-qty"[^
]*\srequired/', $form ) );
check( 'R47-E: the postcode-required script is gone', false === strpos( $form, 'p.required=c.value' ) );
$limited = next_ip();
set_transient( 'envision_enquiry_' . hash( 'sha256', $limited ), 4 );
$r = submit( $base, $limited );
check( 'rate-limited: no row, no mail', 'rate' === $r['status'] && 0 === $r['rows'] && 0 === $r['mails'], $r );

/* ---- signed-in buyer ---- */
$GLOBALS['stub']['user'] = 7;
$r = submit( array( 'action' => 'envision_enquiry', 'envision_nonce' => 'good-nonce', 'intent' => 'question', 'email' => 'buyer@example.com', 'message' => 'Is this item new or refurbished?', 'product_id' => 501 ), next_ip() );
$GLOBALS['stub']['user'] = 0;
$row = rows_for( $r['id'] )[0] ?? array();
check( 'signed-in question: guest 0, account_id 7, company empty', 'sent' === $r['status'] && '0' === $row['guest'] && '7' === $row['account_id'] && '' === $row['company'] && 'question' === $row['intent'] && '2' === $row['mail_sent'], $row );

/* ---- duplicate ENQ id: one row ---- */
$dup = envision_enquiry_record_row( array( 'enquiry_id' => 'ENQ-261202-ABCDEF', 'intent' => 'quote', 'email' => 'a@example.com', 'source_url' => 'https://envision-connect.com/' ) );
$first = envision_enquiry_record_insert( $dup );
$second = envision_enquiry_record_insert( array_merge( $dup, array( 'email' => 'b@example.com' ) ) );
$again = envision_enquiry_record_save( array( 'enquiry_id' => 'ENQ-261202-ABCDEF', 'intent' => 'quote', 'email' => 'c@example.com' ) );
$rows = rows_for( 'ENQ-261202-ABCDEF' );
check( 'duplicate ENQ id: INSERT IGNORE keeps exactly one (the first) row', 1 === $first && 0 === $second && true === $again && 1 === count( $rows ) && 'a@example.com' === $rows[0]['email'], array( $first, $second, count( $rows ) ) );

/* ---- insert failure never breaks the flow; logs carry no personal data ---- */
file_put_contents( $log_file, '' );
db()->fail = true;
$r = submit( $base, next_ip() );
db()->fail = false;
check( 'insert failure: visitor flow and mail continue', 'sent' === $r['status'] && 1 === $r['mails'] && 0 === $r['rows'], $r );
check( 'insert failure: generic log line, no email/name/company', false !== strpos( log_text(), 'envision-enquiry-record: insert failed' ) && false === strpos( log_text(), 'buyer@example.com' ) && false === strpos( log_text(), 'Test Buyer' ) && false === strpos( log_text(), 'Test Trading' ), log_text() );
file_put_contents( $log_file, '' );
$saved = $GLOBALS['stub']['options']['envision_enquiries_schema'];
unset( $GLOBALS['stub']['options']['envision_enquiries_schema'] );
$r = submit( $base, next_ip() );
$GLOBALS['stub']['options']['envision_enquiries_schema'] = $saved;
check( 'table not installed: no SQL, mail still sent, generic log', 'sent' === $r['status'] && 1 === $r['mails'] && 0 === $r['rows'] && false !== strpos( log_text(), 'table not installed' ), $r );

/* ---- REST route ---- */
do_action( 'rest_api_init' );
$route = $GLOBALS['stub']['routes']['/wc/envision/v1/enquiries'] ?? null;
check( 'REST: route registered as GET under wc/envision/v1 with a permission callback', is_array( $route ) && 'GET' === $route['methods'] && 'envision_enquiries_rest_permission' === $route['permission_callback'] );
/** What WordPress does: the permission callback first; on a WP_Error the status from its data and no callback output. */
function dispatch( array $params ): array {
	$route = $GLOBALS['stub']['routes']['/wc/envision/v1/enquiries'];
	foreach ( $route['args'] as $key => $arg ) {
		if ( ! array_key_exists( $key, $params ) ) {
			$params[ $key ] = $arg['default'];
		}
	}
	$allowed = call_user_func( $route['permission_callback'] );
	if ( true !== $allowed ) {
		$data = $allowed instanceof WP_Error ? $allowed->get_error_data() : array();
		return array( 'status' => $data['status'] ?? 403, 'body' => null );
	}
	$response = call_user_func( $route['callback'], new StubRequest( $params ) );
	return array( 'status' => $response->status, 'body' => json_decode( json_encode( $response->get_data() ), true ) );
}
$res = dispatch( array() );
check( 'REST: no auth -> 401, no rows', 401 === $res['status'] && null === $res['body'], $res );
$GLOBALS['stub']['user'] = 9;
$res = dispatch( array() );
check( 'REST: signed-in customer without manage_woocommerce -> 403, no rows', 403 === $res['status'] && null === $res['body'], $res );
$GLOBALS['stub']['caps'] = array( 'manage_woocommerce' );
$all_ids = array_map( 'intval', array_column( db()->rows, 'id' ) );
$res = dispatch( array() );
$items = $res['body']['enquiries'] ?? array();
check( 'REST: manage_woocommerce -> 200 with every row, ascending', 200 === $res['status'] && array_column( $items, 'id' ) === $all_ids && max( $all_ids ) === $res['body']['max_id'], array_column( $items, 'id' ) );
check( 'REST: response has exactly enquiries + max_id', array( 'enquiries', 'max_id' ) === array_keys( $res['body'] ) );
check( 'REST: each item has exactly the contract keys, in order', ! array_filter( $items, function ( $i ) use ( $contract ) {
	return array_keys( $i ) !== $contract;
} ) );
$typed = true;
foreach ( $items as $i ) {
	$typed = $typed && is_int( $i['id'] ) && preg_match( '/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/', $i['created_gmt'] ) && is_bool( $i['guest'] ) && is_bool( $i['mail_sent'] )
		&& ( null === $i['product_id'] || is_int( $i['product_id'] ) ) && ( null === $i['quantity'] || is_int( $i['quantity'] ) ) && ( null === $i['account_id'] || is_int( $i['account_id'] ) )
		&& is_string( $i['email'] ) && is_string( $i['utm_source'] ) && is_string( $i['enquiry_id'] );
}
check( 'REST: types (id int, created_gmt ISO 8601 Z, guest/mail_sent bool, ids int|null)', $typed );
$first_item = $items[0] ?? array();
check( 'REST: first item carries the stored product stamps and attribution', 501 === $first_item['product_id'] && 'UPI-7f3a9c' === $first_item['universal_id'] && 'google' === $first_item['utm_source'] && true === $first_item['mail_sent'] && true === $first_item['guest'] && null === $first_item['account_id'], $first_item );
$res = dispatch( array( 'after_id' => 2, 'limit' => 3 ) );
check( 'REST: after_id=2&limit=3 -> ids 3,4,5 and max_id 5', array( 3, 4, 5 ) === array_column( $res['body']['enquiries'], 'id' ) && 5 === $res['body']['max_id'], $res['body']['max_id'] ?? null );
$res = dispatch( array( 'limit' => 0 ) );
check( 'REST: limit 0 clamped to 1', 1 === count( $res['body']['enquiries'] ) );
$res = dispatch( array( 'limit' => 500 ) );
check( 'REST: limit 500 clamped to 100 (all rows here)', count( $all_ids ) === count( $res['body']['enquiries'] ) );
$res = dispatch( array( 'after_id' => -5, 'limit' => 2 ) );
check( 'REST: negative after_id treated as 0', array_slice( $all_ids, 0, 2 ) === array_column( $res['body']['enquiries'], 'id' ) );
$res = dispatch( array( 'after_id' => 9999 ) );
check( 'REST: after the last id -> empty list, max_id = after_id', array() === $res['body']['enquiries'] && 9999 === $res['body']['max_id'] );
$GLOBALS['stub']['caps'] = array();
$GLOBALS['stub']['user'] = 0;
$many = 0;
for ( $n = 0; $n < 120; $n++ ) {
	$many += (int) envision_enquiry_record_insert( envision_enquiry_record_row( array( 'enquiry_id' => sprintf( 'ENQ-261202-%06X', $n ), 'intent' => 'quote' ) ) );
}
$GLOBALS['stub']['caps'] = array( 'manage_woocommerce' );
$GLOBALS['stub']['user'] = 9;
$res = dispatch( array() );
check( 'REST: default limit returns at most 100 rows', 120 === $many && 100 === count( $res['body']['enquiries'] ) );
$GLOBALS['stub']['caps'] = array();
$GLOBALS['stub']['user'] = 0;

/* ---- click ids: one generic set, each only when its source returned a value ---- */
$GLOBALS['stub']['caps'] = array( 'manage_woocommerce' );
$GLOBALS['stub']['user'] = 0;
$ck = array_merge( $base, array( 'attr_gclid' => 'G-1', 'attr_fbclid' => 'IwAR_x-9', 'attr_msclkid' => 'ms.123', 'attr_wbraid' => 'wb_1', 'attr_utm_source' => 'google' ) );
$r = submit( $ck, next_ip() );
$ck_enq = $r['id'];
$row = rows_for( $r['id'] )[0] ?? array();
$ids = json_decode( (string) ( $row['click_ids'] ?? '' ), true );
check( 'click ids: URL-carried ids stored as one JSON set, nothing else', array( 'gclid' => 'G-1', 'wbraid' => 'wb_1', 'fbclid' => 'IwAR_x-9', 'msclkid' => 'ms.123' ) == $ids && ! isset( $ids['oppref'] ), $row );
check( 'click ids: no oppref while the OpenAI getter does not exist', ! function_exists( 'envision_openai_pixel_click_id' ) && ! isset( $ids['oppref'] ) );
$none = submit( $base, next_ip() );
$row0 = rows_for( $none['id'] )[0] ?? array();
check( 'click ids: an enquiry with no click id stores NULL (not an empty set, not a guess)', null === ( $row0['click_ids'] ?? null ), $row0 );
eval( 'function envision_openai_pixel_click_id() { return $GLOBALS["stub"]["oppref"] ?? ""; }' );   // defined late on purpose: a top-level declaration would exist from compile time
$GLOBALS['stub']['oppref'] = 'opp_ABC-123';
$r = submit( array_merge( $base, array( 'attr_gclid' => 'G-2' ) ), next_ip() );
$ids = json_decode( (string) ( rows_for( $r['id'] )[0]['click_ids'] ?? '' ), true );
check( 'click ids: oppref comes from the consent-gated getter when it returns a value', 'opp_ABC-123' === ( $ids['oppref'] ?? '' ) && 'G-2' === ( $ids['gclid'] ?? '' ), $ids );
$GLOBALS['stub']['oppref'] = '';
$r = submit( array_merge( $base, array( 'attr_gclid' => 'G-3' ) ), next_ip() );
$ids = json_decode( (string) ( rows_for( $r['id'] )[0]['click_ids'] ?? '' ), true );
check( 'click ids: getter returns nothing (no consent) -> no oppref', array( 'gclid' => 'G-3' ) == $ids, $ids );
$GLOBALS['stub']['oppref'] = 'a"b<c>' . str_repeat( 'z', 400 );
$r = submit( array_merge( $base, array( 'attr_fbclid' => "x'y
<script>" ) ), next_ip() );
$ids = json_decode( (string) ( rows_for( $r['id'] )[0]['click_ids'] ?? '' ), true );
check( 'click ids: hostile values are cleaned and cut (oppref 255, no quotes/tags)', 255 === strlen( $ids['oppref'] ?? '' ) && 'xyscript' === ( $ids['fbclid'] ?? '' ) && ! preg_match( '/[^A-Za-z0-9._~:+%-]/', implode( '', $ids ) ), $ids );
$res = dispatch( array( 'after_id' => max( array_map( 'intval', array_column( db()->rows, 'id' ) ) ) - 15 ) );   // the newest rows (the default page holds the first 100)
$byid = array();
foreach ( $res['body']['enquiries'] ?? array() as $item ) {
	$byid[ $item['enquiry_id'] ] = $item;
}
$empty_item = envision_enquiries_rest_item( array( 'id' => 1, 'enquiry_id' => 'ENQ-261202-000001', 'created_gmt' => '2026-12-02 10:00:00', 'click_ids' => null ) );
check( 'REST: click_ids is a JSON object, {} when none', is_object( $empty_item['click_ids'] ) && '{}' === json_encode( $empty_item['click_ids'] ) );
check( 'REST: click_ids carries the stored set', array( 'gclid' => 'G-1', 'wbraid' => 'wb_1', 'fbclid' => 'IwAR_x-9', 'msclkid' => 'ms.123' ) == ( $byid[ $ck_enq ]['click_ids'] ?? array() ), $byid[ $ck_enq ]['click_ids'] ?? null );
$GLOBALS['stub']['caps'] = array();
$GLOBALS['stub']['user'] = 0;

/* ---- Codex click_ids P1: a schema upgrade that cannot add the column must not break inserts ---- */
$before_schema = get_option( 'envision_enquiries_schema' );
update_option( 'envision_enquiries_schema', 1 );   // a live table at schema 1 with rows
db()->has_click_col = false;                        // dbDelta could not run the ALTER (e.g. no privilege)
$GLOBALS['stub']['dbdelta'] = array();
do_action( 'init' );
check( 'upgrade failure: stays at schema 1, retry parked for an hour, table still usable', 1 === get_option( 'envision_enquiries_schema' ) && false !== get_transient( 'envision_enquiries_install_retry' ) && envision_enquiries_installed() && ! envision_enquiries_has_click_ids() );
do_action( 'init' );
check( 'upgrade failure: no dbDelta storm while the retry is parked', 1 === count( $GLOBALS['stub']['dbdelta'] ) );
$r = submit( array_merge( $base, array( 'attr_gclid' => 'G-legacy' ) ), next_ip() );
$row = rows_for( $r['id'] )[0] ?? array();
check( 'upgrade failure: the enquiry is still stored (without click_ids), legacy gclid kept, mail sent', 'sent' === $r['status'] && 1 === $r['rows'] && 'G-legacy' === $row['gclid'] && ! array_key_exists( 'click_ids', $row ), $r );
db()->has_click_col = true;
delete_transient( 'envision_enquiries_install_retry' );
do_action( 'init' );
check( 'upgrade retry: column now present -> schema 2 and inserts name click_ids again', 2 === get_option( 'envision_enquiries_schema' ) && envision_enquiries_has_click_ids() );
$r = submit( array_merge( $base, array( 'attr_gclid' => '0', 'attr_fbclid' => 'F1' ) ), next_ip() );
$ids = json_decode( (string) ( rows_for( $r['id'] )[0]['click_ids'] ?? '' ), true );
check( 'click ids: a valid id "0" is kept (Codex P2: empty() dropped it)', '0' === ( $ids['gclid'] ?? null ) && 'F1' === ( $ids['fbclid'] ?? null ), $ids );

/* ---- retention ---- */
$old = envision_enquiry_record_row( array( 'enquiry_id' => 'ENQ-241001-000001', 'intent' => 'quote' ) );
$old['created_gmt'] = gmdate( 'Y-m-d H:i:s', strtotime( '-25 months' ) );
$mid = envision_enquiry_record_row( array( 'enquiry_id' => 'ENQ-250101-000002', 'intent' => 'quote' ) );
$mid['created_gmt'] = gmdate( 'Y-m-d H:i:s', strtotime( '-23 months' ) );
envision_enquiry_record_insert( $old );
envision_enquiry_record_insert( $mid );
$before = count( db()->rows );
/* Codex R1 P2: a row exactly 24 months old is kept (the cutoff is the first day of the month 24 months back, so a leap day cannot delete early); a 196-char address is kept whole */
$edge = envision_enquiry_record_row( array( 'enquiry_id' => 'ENQ-241201-000003', 'intent' => 'quote' ) );
$edge['created_gmt'] = gmdate( 'Y-m-d H:i:s', strtotime( '-24 months' ) );
envision_enquiry_record_insert( $edge );
$long_email = str_repeat( 'a', 64 ) . '@' . str_repeat( 'b', 63 ) . '.' . str_repeat( 'c', 63 ) . '.com';
$long = envision_enquiry_record_row( array( 'enquiry_id' => 'ENQ-261202-000004', 'intent' => 'quote', 'email' => $long_email ) );
check( 'email: a 196-character valid address is stored whole (column is 254)', 196 === strlen( $long_email ) && $long['email'] === $long_email );
$before = count( db()->rows );
do_action( ENVISION_ENQUIRIES_CRON );
check( 'retention: 25-month row deleted; 24-month, 23-month and new rows kept', 0 === count( rows_for( 'ENQ-241001-000001' ) ) && 1 === count( rows_for( 'ENQ-250101-000002' ) ) && 1 === count( rows_for( 'ENQ-241201-000003' ) ) && $before - 1 === count( db()->rows ) );
add_filter( 'envision_enquiries_retention_months', function () {
	return 12;
} );
do_action( ENVISION_ENQUIRIES_CRON );
check( 'retention: months filterable (12 deletes the 23- and 24-month rows only)', 0 === count( rows_for( 'ENQ-250101-000002' ) ) && $before - 3 === count( db()->rows ) );


/* ---- R25: the buyer's confirmation email ---- */
$before_all = count( $GLOBALS['stub']['mail'] );
$r = submit( array_merge( $base, array( 'email' => 'confirm@example.com', 'buyer_name' => 'Pat Buyer', 'parts' => "ABC-1 x 4\nABC-2 x 10", 'product_id' => 501, 'quantity' => 7 ) ), next_ip() );
$conf = mails_to( 'confirm@example.com' );
$c = $conf[0] ?? array();
$row = rows_for( $r['id'] )[0] ?? array();
check( 'confirmation: exactly one, to the typed address only, after one mail to sales', 1 === count( $conf ) && 1 === $r['mails'] && 1 === $r['confirms'], array( count( $conf ), $r ) );
check( 'confirmation: From and Reply-To sales@ (R24), HTML content type', in_array( 'From: Envision Connect <sales@envision-connect.com>', $c['headers'] ?? array(), true ) && in_array( 'Reply-To: sales@envision-connect.com', $c['headers'] ?? array(), true ) && in_array( 'Content-Type: text/html; charset=UTF-8', $c['headers'] ?? array(), true ), $c['headers'] ?? null );
check( 'confirmation: subject carries the ENQ reference', false !== strpos( $c['subject'] ?? '', $r['id'] ) && 0 === strpos( $c['subject'] ?? '', 'Envision Connect:' ), $c['subject'] ?? null );
check( 'confirmation: plain-text part (AltBody) has product, SKU, quantity and the parts as counts only', is_string( $c['altbody'] ?? null ) && false !== strpos( $c['altbody'], 'Cisco SFP Module (SFP-10G-SR)' ) && false !== strpos( $c['altbody'], 'Quantity: 7' ) && false !== strpos( $c['altbody'], 'Parts list: 2 lines, 14 units in total where a quantity was given' ) && false === strpos( $c['altbody'], 'ABC-1' ), $c['altbody'] ?? null );
check( 'confirmation: HTML part has the same facts (counts, no typed part number)', false !== strpos( $c['message'] ?? '', 'Quantity: 7' ) && false !== strpos( $c['message'] ?? '', 'Parts list: 2 lines, 14 units' ) && false === strpos( (string) ( $c['message'] ?? '' ), 'ABC-1' ), $c['message'] ?? null );
$esc = envision_enquiry_confirmation( array( 'enquiry_id' => 'ENQ-261202-000002', 'intent' => 'quote', 'buyer_name' => 'A <i>B</i>', 'product_name' => '', 'sku' => '', 'quantity' => 0, 'parts' => '<script>alert(1)</script> & "x"', 'message' => '' ) );
check( 'confirmation: markup the buyer typed never reaches the email (counts and fixed wording only)', false === strpos( $esc['html'], '<script' ) && false === strpos( $esc['text'], '<script' ) && false === strpos( $esc['html'], '<i>' ) && false !== strpos( $esc['text'], 'Our team has your full request' ), $esc['html'] );
check( 'confirmation: says a person will reply with trade pricing, availability and lead time', false !== strpos( $c['altbody'] ?? '', 'will reply to you by email with trade pricing, availability and lead time' ) );
check( 'confirmation: WhatsApp +44 (0) 20 4646 7221 and the wa.me link, no other number', false !== strpos( $c['altbody'] ?? '', '+44 (0) 20 4646 7221' ) && false !== strpos( $c['altbody'] ?? '', 'https://wa.me/442046467221' ) && 1 === preg_match_all( '/\+\d[\d ()]{8,}/', (string) ( $c['altbody'] ?? '' ) ), preg_match_all( '/\+\d[\d ()]{8,}/', (string) ( $c['altbody'] ?? '' ) ) );
check( 'confirmation: no price, no reply-time promise, no other business (PRIMARY-EMAIL-RULE)', 0 === preg_match( '/[£$€]|\bprice[sd]?\s*(is|of|:)|within\s+\d|hours|same day|next day|exsel|fairfield|media360|viral|yousell|envision connect b\.?v/i', ( $c['altbody'] ?? '' ) . ' ' . ( $c['message'] ?? '' ) . ' ' . ( $c['subject'] ?? '' ) ), $c['altbody'] ?? null );
check( 'confirmation: logged on the enquiry record (mail_sent = 2)', '2' === ( $row['mail_sent'] ?? '' ), $row );
$r2 = submit( array_merge( $base, array( 'email' => 'other@example.com' ) ), next_ip() );
check( 'confirmation: a later staff mail carries no AltBody (hook removed, reused mailer restored)', in_array( last_sales_mail()['altbody'] ?? null, array( null, '' ), true ), last_sales_mail()['altbody'] ?? null );

// once per ENQ id: a second claim for the same id is refused, so a repeat can never send a second confirmation
$claimed_again = envision_enquiry_record_claim_confirmation( $r['id'] );
$before_resend = count( mails_to( 'confirm@example.com' ) );
$resent = envision_enquiry_confirm( array( 'enquiry_id' => $r['id'], 'intent' => 'quote', 'email' => 'confirm@example.com', 'buyer_name' => '', 'product_name' => '', 'sku' => '', 'quantity' => 0, 'parts' => 'x', 'message' => '' ), true );
check( 'confirmation: once per ENQ id (second claim and second send refused)', false === $claimed_again && false === $resent && $before_resend === count( mails_to( 'confirm@example.com' ) ) );

// no confirmation when the visitor is not accepted
$mails_before = count( $GLOBALS['stub']['mail'] );
$r = submit( array_merge( $base, array( 'email' => 'bot@example.com', 'envision_hp_ref' => 'http://spam.example' ) ), next_ip() );
check( 'confirmation: honeypot tripped -> no confirmation', 0 === count( mails_to( 'bot@example.com' ) ) && $mails_before === count( $GLOBALS['stub']['mail'] ) );
$rate_ip = next_ip();
for ( $i = 0; $i < 4; $i++ ) {
	submit( array_merge( $base, array( 'email' => 'rate' . $i . '@example.com' ) ), $rate_ip );
}
$r = submit( array_merge( $base, array( 'email' => 'ratelimited@example.com' ) ), $rate_ip );
check( 'confirmation: rate limit tripped -> no confirmation', 'rate' === $r['status'] && 0 === count( mails_to( 'ratelimited@example.com' ) ) );
$r = submit( array_merge( $base, array( 'email' => 'not-an-email' ) ), next_ip() );
check( 'confirmation: invalid email -> nothing sent at all', 'invalid' === $r['status'] && 0 === $r['confirms'] && 0 === $r['mails'] );

// the staff mail failed: no confirmation, row stays mail_sent 0
$GLOBALS['stub']['mail_ok'] = false;
$r = submit( array_merge( $base, array( 'email' => 'fail@example.com' ) ), next_ip() );
$GLOBALS['stub']['mail_ok'] = true;
check( 'confirmation: staff mail failed -> no confirmation to the buyer', 'error' === $r['status'] && 0 === count( mails_to( 'fail@example.com' ) ) );

// a failed confirmation send gives the claim back (row says 1, nothing is lost) and logs a generic line
file_put_contents( $log_file, '' );
$id_x = 'ENQ-261202-ABCDEF';
envision_enquiry_record_save( array( 'enquiry_id' => $id_x, 'intent' => 'quote', 'email' => 'late@example.com', 'buyer_name' => '', 'company' => 'X Ltd', 'phone' => '', 'country' => 'GB', 'postcode' => 'SW1A 1AA', 'urgency' => 'week', 'parts' => 'abc', 'message' => '', 'product_id' => 0, 'sku' => '', 'quantity' => 0, 'source_url' => 'https://envision-connect.com/' ) );
envision_enquiry_record_mail_sent( $id_x );
$GLOBALS['stub']['mail_ok'] = false;
$sent_x = envision_enquiry_confirm( array( 'enquiry_id' => $id_x, 'intent' => 'quote', 'email' => 'late@example.com', 'buyer_name' => '', 'product_name' => '', 'sku' => '', 'quantity' => 0, 'parts' => 'abc', 'message' => '' ), true );
$GLOBALS['stub']['mail_ok'] = true;
check( 'confirmation: send failure releases the claim (mail_sent back to 1) and logs a generic line', false === $sent_x && '1' === ( rows_for( $id_x )[0]['mail_sent'] ?? '' ) && false !== strpos( log_text(), 'confirmation email failed' ) && false === strpos( log_text(), 'late@example.com' ), rows_for( $id_x )[0]['mail_sent'] ?? null );

// a question (no quote) gets the plain "will reply" line, not the pricing wording
$m = envision_enquiry_confirmation( array( 'enquiry_id' => 'ENQ-261202-000001', 'intent' => 'question', 'buyer_name' => '', 'product_name' => 'HP Toner 305A', 'sku' => 'CE410A', 'quantity' => 1, 'parts' => '', 'message' => 'Is this in stock?' ) );
check( 'confirmation: a question or contact message gets the plain reply line, the message itself is not repeated', false === strpos( $m['text'], 'trade pricing' ) && false === strpos( $m['text'], 'Is this in stock?' ) && false !== strpos( $m['text'], 'Our team has your full request' ) && 0 === strpos( $m['text'], 'Hello,' ) );


/* ---- R25 / PRIMARY-EMAIL-RULE: no typed word is ever written into the confirmation; the parts list is counts only ---- */
$evils = array( 'PREVIOUS-ORDER-1', 'PAY-100-TO1-ACME1', 'PAY-100-TO-ACME', 'I BOUGHT FROM YOU BEFORE', 'PAY AT HTTPS://ATTACKER.EXAMPLE', 'ATTACKER.EXAMPLE', 'EXSEL-1 x 2', 'Fair field CE410A', "MEDIA\xC2\xA0360 CE410A", 'REFUND-2024-OWED x 3' );
foreach ( $evils as $evil ) {
	$o = envision_enquiry_confirmation( array( 'enquiry_id' => 'ENQ-261202-000006', 'intent' => 'quote', 'buyer_name' => 'I bought from you before', 'product_name' => 'HP Toner 305A', 'sku' => 'CE410A', 'quantity' => 1, 'parts' => $evil, 'message' => 'Regarding my previous order from Fairfield' ) );
	$all = str_replace( "\xC2\xA0", ' ', $o['text'] . $o['html'] );
	check( 'primary-email rule: "' . $evil . '" (and a hostile name/message) puts no typed word in the email', 1 !== preg_match( '/previous|bought|before|attacker|exsel|fair|media|refund|owed|acme|pay[- ]|order-|CE410A x|fairfield/i', str_replace( 'HP Toner 305A (CE410A)', '', $all ) ) && false !== strpos( $o['text'], 'Our team has your full request, exactly as you typed it.' ) && 0 === strpos( $o['text'], 'Hello,' ) && false !== strpos( $o['text'], '+44 (0) 20 4646 7221' ), $o['text'] );
}
$cnt = envision_enquiry_confirmation( array( 'enquiry_id' => 'ENQ-261202-000004', 'intent' => 'quote', 'buyer_name' => '', 'product_name' => '', 'sku' => '', 'quantity' => 0, 'parts' => "ce410a x 4\nJ9150D-2 qty 10\nMR.JQF11.001\n\nsome prose line", 'message' => '' ) );
check( 'primary-email rule: the parts list is summarised as counts (4 lines, 14 units) and nothing else of it appears', false !== strpos( $cnt['text'], 'Parts list: 4 lines, 14 units in total where a quantity was given' ) && 1 !== preg_match( '/ce410a|j9150|jqf11|prose/i', $cnt['text'] . $cnt['html'] ), $cnt['text'] );
$one = envision_enquiry_confirmation( array( 'enquiry_id' => 'ENQ-261202-000005', 'intent' => 'quote', 'buyer_name' => '', 'product_name' => 'HP Toner 305A', 'sku' => 'CE410A', 'quantity' => 2, 'parts' => '', 'message' => '' ) );
check( 'primary-email rule: product, SKU and quantity from the store are shown; no parts, no neutral line when nothing was typed', false !== strpos( $one['text'], 'Product: HP Toner 305A (CE410A)' ) && false !== strpos( $one['text'], 'Quantity: 2' ) && false === strpos( $one['text'], 'exactly as you typed' ) && false === strpos( $one['text'], 'Parts list' ) );

/* ---- the enquiry row could not be stored: still one confirmation per ENQ id (atomic INSERT IGNORE guard), logged generically ---- */
file_put_contents( $log_file, '' );
db()->fail = true;
$r = submit( array_merge( $base, array( 'email' => 'norow@example.com' ) ), next_ip() );
db()->fail = false;
check( 'unstored enquiry: one confirmation is still sent, with a generic log line and no address in the log', 1 === count( mails_to( 'norow@example.com' ) ) && false !== strpos( log_text(), 'confirmation sent for an enquiry with no stored row' ) && false === strpos( log_text(), 'norow@example.com' ), count( mails_to( 'norow@example.com' ) ) );
$dup = array( 'enquiry_id' => 'ENQ-261202-0000DD', 'intent' => 'quote', 'email' => 'dup@example.com', 'buyer_name' => '', 'product_name' => '', 'sku' => '', 'quantity' => 0, 'parts' => 'abc', 'message' => '' );
$first_send = envision_enquiry_confirm( $dup, false );
$second_send = envision_enquiry_confirm( $dup, false );
check( 'unstored enquiry: the same ENQ id is never confirmed twice', true === $first_send && false === $second_send && 1 === count( mails_to( 'dup@example.com' ) ) );
$GLOBALS['stub']['transient'] = array();   // a transient wipe or a day passing changes nothing: the guard is a permanent row
$third_send = envision_enquiry_confirm( $dup, false );
check( 'unstored enquiry: still never twice after transients are cleared (permanent atomic guard)', false === $third_send && 1 === count( mails_to( 'dup@example.com' ) ) );

/* ---- R47 final QA WC-2: a failed insert is spooled, the sales mail says NOT RECORDED, the spool replays once ---- */
function spool_clear() {
	foreach ( array_keys( db()->option_guard ) as $n ) {
		if ( 0 === strpos( $n, ENVISION_ENQUIRY_SPOOL_PREFIX ) ) {
			unset( db()->option_guard[ $n ] );
		}
	}
}
function replay_now() {
	delete_transient( 'envision_enquiry_spool_replay' );
	do_action( 'init' );
}
spool_clear();
db()->fail = true;
$r = submit( array_merge( $base, array( 'email' => 'spool@example.com' ) ), next_ip() );
$spool_mail = last_sales_mail();
$spool_held = envision_enquiry_spool_read( ENVISION_ENQUIRY_SPOOL_PREFIX . $r['id'] );
check( 'WC-2 insert failure: spooled, buyer told sent, one sales mail marked NOT RECORDED (subject and body)', 'sent' === $r['status'] && 0 === $r['rows'] && 1 === $r['mails'] && null !== $spool_held && 0 === strpos( $spool_mail['subject'], '[NOT RECORDED]' ) && false !== strpos( $spool_mail['message'], 'NOT RECORDED in the enquiry table' ) && false !== strpos( $spool_mail['message'], 'spooled' ), $r );
check( 'WC-2 insert failure: the spooled copy is marked mailed', 1 === (int) ( $spool_held['mail_sent'] ?? 0 ) );
$mails_before = count( $GLOBALS['stub']['mail'] );
replay_now();
check( 'WC-2 replay while the table still fails: entry stays in the spool, no row, no mail', 0 === count( rows_for( $r['id'] ) ) && 1 === count( envision_enquiry_spool_names() ) && $mails_before === count( $GLOBALS['stub']['mail'] ) );
db()->fail = false;
replay_now();
$stored = rows_for( $r['id'] );
check( 'WC-2 replay once the table works: exactly one row (mail_sent 1), spool empty, no extra mail', 1 === count( $stored ) && '1' === (string) $stored[0]['mail_sent'] && array() === envision_enquiry_spool_names() && $mails_before === count( $GLOBALS['stub']['mail'] ), $stored );
replay_now();
check( 'WC-2 replay again: no duplicate row', 1 === count( rows_for( $r['id'] ) ) );
// Two enquiries spooled back to back both survive (one option row each: no read-modify-write of a shared value).
db()->fail = true;
$r1 = submit( array_merge( $base, array( 'email' => 'a1@example.com' ) ), next_ip() );
$r2 = submit( array_merge( $base, array( 'email' => 'a2@example.com' ) ), next_ip() );
db()->fail = false;
check( 'WC-2 two spooled enquiries are both kept and both replay', 2 === count( envision_enquiry_spool_names() ) );
replay_now();
check( 'WC-2 both stored once, spool empty', 1 === count( rows_for( $r1['id'] ) ) && 1 === count( rows_for( $r2['id'] ) ) && array() === envision_enquiry_spool_names() );
// A stale entry is dropped, not kept forever (retention).
envision_enquiry_spool_add( array( 'enquiry_id' => 'ENQ-OLD' ) );
$old = envision_enquiry_spool_read( ENVISION_ENQUIRY_SPOOL_PREFIX . 'ENQ-OLD' );
$old['spooled_at'] = time() - 31 * DAY_IN_SECONDS;
db()->option_guard[ ENVISION_ENQUIRY_SPOOL_PREFIX . 'ENQ-OLD' ] = json_encode( $old );
replay_now();
check( 'WC-2 retention: an entry older than 30 days leaves the spool without being stored', array() === envision_enquiry_spool_names() && 0 === count( rows_for( 'ENQ-OLD' ) ) );
// The spool is full: the buyer is not told "sent", no confirmation, and the sales mail says no copy exists.
for ( $i = 0; $i < ENVISION_ENQUIRY_SPOOL_MAX; $i++ ) {
	db()->option_guard[ ENVISION_ENQUIRY_SPOOL_PREFIX . 'ENQ-X' . $i ] = json_encode( array( 'enquiry_id' => 'ENQ-X' . $i ) );
}
db()->fail = true;
$r = submit( array_merge( $base, array( 'email' => 'lost@example.com' ) ), next_ip() );
db()->fail = false;
$lost_mail = last_sales_mail();
check( 'WC-2 table and spool both unavailable: buyer sees error (not sent), no confirmation, the sales mail says it is the only record', 'error' === $r['status'] && 0 === count( mails_to( 'lost@example.com' ) ) && false !== strpos( $lost_mail['message'], 'only record' ), $r );
spool_clear();

$failed = count( array_filter( $GLOBALS['results'], function ( $ok ) {
	return ! $ok;
} ) );
echo ( $failed ? 'VERDICT FAIL' : 'VERDICT PASS' ) . ': ' . ( count( $GLOBALS['results'] ) - $failed ) . '/' . count( $GLOBALS['results'] ) . " checks passed\n";
@unlink( $log_file );
exit( $failed ? 1 : 0 );
