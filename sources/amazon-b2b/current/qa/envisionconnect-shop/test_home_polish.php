<?php
/**
 * Offline tests for envc-home-polish.php. Run: php qa/envisionconnect-shop/test_home_polish.php
 */
define( 'ABSPATH', __DIR__ );
$GLOBALS['actions'] = array();
function add_action( $t, $cb, $p = 10, $n = 1 ) { $GLOBALS['actions'][ $t ][] = array( $p, $cb ); }
$pass = 0; $fail = 0;
function check( $name, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $name\n"; } }
$file = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-home-polish.php';
require $file;

check( 'hooked on wp_head late', 1 === count( $GLOBALS['actions']['wp_head'] ?? array() ) && 99 === $GLOBALS['actions']['wp_head'][0][0] );
ob_start(); ( $GLOBALS['actions']['wp_head'][0][1] )(); $css = ob_get_clean();
check( 'one style element', 1 === substr_count( $css, '<style' ) && 1 === substr_count( $css, '</style>' ) );
check( 'captions wrap', false !== strpos( $css, '.cd__quad .cd__cap{white-space:normal' ) );
check( 'count on its own line', false !== strpos( $css, '.cd__quad .cd__cap small{display:block}' ) );
check( 'footer phone under the columns', false !== strpos( $css, 'max-width:1060px' ) && false !== strpos( $css, '.envc-phone' ) );
check( 'braces balance', substr_count( $css, '{' ) === substr_count( $css, '}' ) );
$src = (string) file_get_contents( $file );
check( 'no digits-run phone, no other business address', ! preg_match( '/\d[\d\s\-\.\(\)]{7,}\d/', $src ) && false === stripos( $src, 'envision-connect.com' ) && false === stripos( $src, 'sales@' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
