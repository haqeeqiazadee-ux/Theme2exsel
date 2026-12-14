<?php
/** Offline tests for the pricing learning log (Codex backlog GUEST-LEARN-01; LEARN-01 per-buyer cap). Run: php qa/envision-connect/test_learning_log.php */
define( 'DAY_IN_SECONDS', 86400 );
$GLOBALS['t'] = array( 'user' => 0, 'opt' => array(), 'post' => array(), 'is_nl' => false, 'eu' => '' );
function is_user_logged_in() { return $GLOBALS['t']['user'] > 0; }
function get_current_user_id() { return $GLOBALS['t']['user']; }
function wp_salt() { return 'salt'; }
function sanitize_email( $e ) { return filter_var( trim( (string) $e ), FILTER_VALIDATE_EMAIL ) ?: ''; }
function is_email( $e ) { return (bool) filter_var( $e, FILTER_VALIDATE_EMAIL ); }
function wp_unslash( $v ) { return $v; }
function sanitize_text_field( $v ) { return trim( strip_tags( (string) $v ) ); }
function wp_verify_nonce( $n, $a ) { return 'good' === $n; }
function absint( $v ) { return abs( (int) $v ); }
function get_post_type( $id ) { return $id >= 1 && $id <= 60 ? 'product' : 'post'; }
function get_option( $k, $d = false ) { return $GLOBALS['t']['opt'][ $k ] ?? $d; }
function update_option( $k, $v ) { $GLOBALS['t']['opt'][ $k ] = $v; return true; }
function envision_nl_is_nl() { return $GLOBALS['t']['is_nl']; }
function envision_eu_dest() { return $GLOBALS['t']['eu']; }
function envision_enquiry_trap_hit() { return ! empty( $_POST['envision_hp_ref'] ); }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$src = (string) file_get_contents( dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-nl-price.php' );
$a = strpos( $src, 'const ENVISION_LEARNING_OPTION' ); $b = strpos( $src, '// Called by envision_enquiry_submit() after an accepted' );
check( 'learning block found', false !== $a && false !== $b );
eval( substr( $src, $a, $b - $a ) );
function post( array $p ) { $_POST = array_merge( array( 'intent' => 'quote', 'envision_nonce' => 'good', 'product_id' => 7, 'quantity' => 12, 'email' => 'Buyer@Example.com', 'country' => 'GB' ), $p ); }
function events() { return get_option( ENVISION_LEARNING_OPTION, array() ); }

/* guest quote is logged, keyed by an HMAC of the email, dest from the form */
post( array() ); envision_learning_log_enquiry();
$e = events();
check( 'guest quote logged', 1 === count( $e ) && 7 === $e[0]['id'] && 12 === $e[0]['qty'] && 'GB' === $e[0]['dest'] );
check( 'buyer is a 16-char hash, no email', 16 === strlen( $e[0]['buyer'] ) && false === stripos( json_encode( $e ), 'example.com' ) );
post( array( 'email' => 'buyer@example.com' ) ); envision_learning_log_enquiry();
check( 'same guest, same product, same day: not counted twice (case-insensitive email)', 1 === count( events() ) );
post( array( 'product_id' => 8, 'country' => 'NL' ) ); envision_learning_log_enquiry();
check( 'second product + NL destination from the form', 2 === count( events() ) && 'NL' === events()[1]['dest'] && events()[0]['buyer'] === events()[1]['buyer'] );
/* guard cases */
$n = count( events() );
post( array( 'country' => 'OTHER', 'product_id' => 7, 'email' => 'x@y.test' ) ); envision_learning_log_enquiry();
check( 'another country is not logged', $n === count( events() ) );
post( array( 'email' => 'not-an-email', 'product_id' => 7 ) ); envision_learning_log_enquiry();
check( 'guest without a usable email is not logged', $n === count( events() ) );
post( array( 'intent' => 'question', 'email' => 'q@y.test' ) ); envision_learning_log_enquiry();
check( 'a question is not a quote', $n === count( events() ) );
post( array( 'envision_nonce' => 'bad', 'email' => 'q@y.test' ) ); envision_learning_log_enquiry();
check( 'bad nonce not logged', $n === count( events() ) );
post( array( 'envision_hp_ref' => 'x', 'email' => 'q@y.test' ) ); envision_learning_log_enquiry();
check( 'trap hit not logged', $n === count( events() ) );
post( array( 'product_id' => 99, 'email' => 'q@y.test' ) ); envision_learning_log_enquiry();
check( 'non-product not logged', $n === count( events() ) );
/* signed in: keyed by account, dest falls back to the store route when the form gave none */
$GLOBALS['t']['user'] = 5; $GLOBALS['t']['is_nl'] = true;
post( array( 'country' => '', 'email' => 'a@b.test' ) ); envision_learning_log_enquiry();
$last = end( $GLOBALS['t']['opt'][ ENVISION_LEARNING_OPTION ] );
check( 'signed-in buyer logged with the store route', 'NL' === $last['dest'] && $last['buyer'] === substr( hash_hmac( 'sha256', '5', 'salt' ), 0, 16 ) );
/* LEARN-01: one buyer cannot flood the buffer: at most 20 a day */
$GLOBALS['t']['opt'][ ENVISION_LEARNING_OPTION ] = array();
post( array( 'country' => 'GB', 'email' => 'flood@y.test' ) ); $GLOBALS['t']['user'] = 0;
for ( $i = 1; $i <= 40; $i++ ) { post( array( 'product_id' => $i, 'email' => 'flood@y.test' ) ); envision_learning_log_enquiry(); }
check( 'LEARN-01: one buyer adds at most 20 events a day', 20 === count( events() ) );
check( 'cap constant is 5000 buffer and 20 per buyer in code', false !== strpos( $src, '++$today >= 20' ) && 5000 === ENVISION_LEARNING_CAP );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
