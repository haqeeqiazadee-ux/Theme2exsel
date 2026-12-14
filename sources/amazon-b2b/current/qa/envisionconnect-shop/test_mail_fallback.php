<?php
/**
 * Offline tests for envc-mail-fallback.php. Run: php qa/envisionconnect-shop/test_mail_fallback.php
 */
define( 'ABSPATH', __DIR__ );
$GLOBALS['filters'] = array();
function add_filter( $t, $cb, $p = 10, $n = 1 ) { $GLOBALS['filters'][ $t ][] = array( $p, $cb, $n ); }
$GLOBALS['options'] = array( 'woocommerce_email_from_address' => 'hello@shop.test' );
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function is_email( $v ) { return (bool) filter_var( $v, FILTER_VALIDATE_EMAIL ); }
function home_url( $p = '' ) { return 'https://www.shop.test' . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
class Fake_Mailer { public $calls = array(); public $from = null; public $replyto = array();
	function setFrom( $a, $n = '', $auto = true ) { $this->from = array( $a, $n ); $this->calls[] = 'setFrom'; }
	function getReplyToAddresses() { return $this->replyto; }
	function addReplyTo( $a, $n = '' ) { $this->replyto[ $a ] = array( $a, $n ); $this->calls[] = 'addReplyTo'; } public $Sender = ''; public $SMTPKeepAlive = true; public $throw = false; public $ok = true;
	function isMail() { $this->calls[] = 'isMail'; } function send() { $this->calls[] = 'send'; if ( $this->throw ) { throw new Exception( 'boom' ); } return $this->ok; } }
class Fake_Handler { public $m; function __construct( $m ) { $this->m = $m; } function getPhpMailer() { return $this->m; } }
class Fake_Db { public $prefix = 'ec_'; public $updates = array(); function update( $t, $d, $w ) { $this->updates[] = array( $t, $d, $w ); return 1; } }
$pass = 0; $fail = 0;
function check( $name, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $name\n"; } }
$file = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-mail-fallback.php';
require $file;

check( 'hooked on fluentmail_email_sending_failed AFTER the FluentSMTP handler (priority 10)', 1 === count( $GLOBALS['filters']['fluentmail_email_sending_failed'] ?? array() ) && 20 === $GLOBALS['filters']['fluentmail_email_sending_failed'][0][0] );
$GLOBALS['wpdb'] = new Fake_Db();

// primary succeeded: untouched
$m = new Fake_Mailer(); check( 'primary success: no retry', true === envc_mail_fallback_retry( true, 5, new Fake_Handler( $m ) ) && array() === $m->calls );
// primary failed, fallback ok
$m = new Fake_Mailer(); $r = envc_mail_fallback_retry( false, 7, new Fake_Handler( $m ) );
check( 'failed -> retried once via mail()', true === $r && array( 'isMail', 'setFrom', 'addReplyTo', 'send' ) === $m->calls && false === $m->SMTPKeepAlive );
check( 'From is noreply@ shop domain, name Envision Connect', array( 'noreply@shop.test', 'Envision Connect' ) === $m->from );
check( 'envelope sender (Return-Path) is the same noreply@ shop address as From', 'noreply@shop.test' === $m->Sender );
$ms = new Fake_Mailer(); $ms->Sender = 'hello@shop.test'; envc_mail_fallback_retry( false, 12, new Fake_Handler( $ms ) ); array_pop( $GLOBALS['wpdb']->updates );
check( 'an envelope sender already set by the primary path is replaced', 'noreply@shop.test' === $ms->Sender );
check( 'Reply-To is the shop mailbox', isset( $m->replyto['hello@shop.test'] ) );
$m2 = new Fake_Mailer(); $m2->replyto = array( 'buyer@x.test' => array( 'buyer@x.test', '' ) ); envc_mail_fallback_retry( false, 11, new Fake_Handler( $m2 ) ); array_pop( $GLOBALS['wpdb']->updates );
check( 'a Reply-To the caller set is kept', 1 === count( $m2->replyto ) && isset( $m2->replyto['buyer@x.test'] ) );
check( 'log row marked sent by fallback', 1 === count( $GLOBALS['wpdb']->updates ) && 'ec_fsmpt_email_logs' === $GLOBALS['wpdb']->updates[0][0] && 'sent' === $GLOBALS['wpdb']->updates[0][1]['status'] && 7 === $GLOBALS['wpdb']->updates[0][2]['id'] );
// fallback also fails
$GLOBALS['wpdb']->updates = array(); $m = new Fake_Mailer(); $m->ok = false;
check( 'fallback fails: status stays false, row untouched', false === envc_mail_fallback_retry( false, 8, new Fake_Handler( $m ) ) && array() === $GLOBALS['wpdb']->updates );
$m = new Fake_Mailer(); $m->throw = true;
check( 'fallback throws: status stays false (no fatal)', false === envc_mail_fallback_retry( false, 9, new Fake_Handler( $m ) ) );
// bad handler
check( 'no handler: unchanged', false === envc_mail_fallback_retry( false, 1, null ) && false === envc_mail_fallback_retry( false, 1, new stdClass() ) );
// no loop: nested call inside send() is ignored
$m = new class() extends Fake_Mailer { function send() { $this->calls[] = 'send'; $inner = envc_mail_fallback_retry( false, 3, new Fake_Handler( new Fake_Mailer() ) ); $this->inner = $inner; return true; } public $inner = null; };
envc_mail_fallback_retry( false, 3, new Fake_Handler( $m ) );
check( 'no re-entry loop', false === $m->inner );
$src = (string) file_get_contents( $file );
check( 'no credential, no other business address', false === stripos( $src, 'password' ) && false === stripos( $src, 'envision-connect.com' ) && false === stripos( $src, 'sales@' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
