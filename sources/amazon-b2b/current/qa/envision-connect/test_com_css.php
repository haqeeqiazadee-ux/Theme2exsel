<?php
/** Offline test for envision-com-css.php. Run: php qa/envision-connect/test_com_css.php */
define( 'ABSPATH', __DIR__ );
$GLOBALS['host'] = 'envision-connect.com'; $GLOBALS['hooks'] = array();
function add_action( $t, $cb, $p = 10 ) { $GLOBALS['hooks'][ $t ][] = $cb; }
function home_url( $p = '' ) { return 'https://' . $GLOBALS['host'] . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
require dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-com-css.php';
function head() { ob_start(); foreach ( $GLOBALS['hooks']['wp_head'] ?? array() as $cb ) { $cb(); } return ob_get_clean(); }
$h = head();
check( 'prints one style tag on envision-connect.com', 1 === substr_count( $h, '<style id="envision-com-css">' ) );
check( 'hides the quote list', false !== strpos( $h, '[data-quote-open]' ) && false !== strpos( $h, 'display:none!important' ) );
$GLOBALS['host'] = 'envisionconnect.shop';
check( 'prints nothing on another host', '' === head() );
$GLOBALS['host'] = 'www.envision-connect.com';
check( 'prints nothing on a host that is not exactly envision-connect.com', '' === head() );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
