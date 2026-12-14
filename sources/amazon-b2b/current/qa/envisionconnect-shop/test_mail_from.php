<?php
/**
 * Offline tests for envc-mail-from.php. Run: php qa/envisionconnect-shop/test_mail_from.php
 */
define( 'ABSPATH', __DIR__ );
$GLOBALS['options'] = array();
$GLOBALS['filters'] = array();
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function is_email( $v ) { return (bool) filter_var( $v, FILTER_VALIDATE_EMAIL ); }
function add_filter( $t, $cb, $p = 10, $n = 1 ) { $GLOBALS['filters'][ $t ][] = $cb; }
function network_home_url( $p = '' ) { return 'https://www.shop.test' . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function apply( $t, $v ) { foreach ( $GLOBALS['filters'][ $t ] ?? array() as $cb ) { $v = $cb( $v ); } return $v; }
$pass = 0; $fail = 0;
function check( $name, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $name\n"; } }
$file = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-mail-from.php';
require $file;

check( 'no option: default kept', 'wordpress@shop.test' === apply( 'wp_mail_from', 'wordpress@shop.test' ) );
$GLOBALS['options']['woocommerce_email_from_address'] = 'not-an-email';
check( 'invalid option: default kept', 'wordpress@shop.test' === apply( 'wp_mail_from', 'wordpress@shop.test' ) );
$GLOBALS['options']['woocommerce_email_from_address'] = 'hello@shop.test';
check( 'default wordpress@ replaced by the shop mailbox', 'hello@shop.test' === apply( 'wp_mail_from', 'wordpress@shop.test' ) );
check( 'case-insensitive wordpress@ replaced', 'hello@shop.test' === apply( 'wp_mail_from', 'WordPress@shop.test' ) );
check( 'wordpress@ on another domain is left alone', 'wordpress@another-domain.test' === apply( 'wp_mail_from', 'wordpress@another-domain.test' ) );
check( 'a From set on purpose is left alone', 'billing@shop.test' === apply( 'wp_mail_from', 'billing@shop.test' ) );
check( 'non-string input is returned as is', 7 === apply( 'wp_mail_from', 7 ) );
$src = (string) file_get_contents( $file );
check( 'no other business address in code', false === stripos( $src, 'envision-connect.com' ) && false === stripos( $src, 'sales@' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
