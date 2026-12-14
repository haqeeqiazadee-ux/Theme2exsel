<?php
/**
 * Offline tests for envc-shop-phone.php: one option drives the footer, the seller block and the JSON-LD
 * telephone; an empty or unusable option shows nothing; the number is never in code.
 * Run: php qa/envisionconnect-shop/test_shop_phone.php
 */
define( 'ABSPATH', __DIR__ );
$GLOBALS['options'] = array();
$GLOBALS['filters'] = array();
$GLOBALS['actions'] = array();
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function add_filter( $t, $cb, $p = 10, $n = 1 ) { $GLOBALS['filters'][ $t ][] = $cb; }
function add_action( $t, $cb, $p = 10, $n = 1 ) { $GLOBALS['actions'][ $t ][] = $cb; }
function esc_attr( $v ) { return htmlspecialchars( (string) $v, ENT_QUOTES ); }
function esc_html( $v ) { return htmlspecialchars( (string) $v, ENT_QUOTES ); }
function esc_html__( $v ) { return esc_html( $v ); }
function home_url( $p = '' ) { return 'https://shop.test' . $p; }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function apply( $t, $v, ...$a ) { foreach ( $GLOBALS['filters'][ $t ] ?? array() as $cb ) { $v = $cb( $v, ...$a ); } return $v; }
function fire( $t, ...$a ) { ob_start(); foreach ( $GLOBALS['actions'][ $t ] ?? array() as $cb ) { $cb( ...$a ); } return ob_get_clean(); }
$pass = 0; $fail = 0;
function check( $name, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $name\n"; } }

$file = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-shop-phone.php';
require $file;

/* ---- empty option: nothing anywhere ---- */
check( 'empty: phone ""', '' === envc_shop_phone() );
check( 'empty: footer not forced active', false === apply( 'is_active_sidebar', false, 'theme2exsel-footer-extras' ) );
check( 'empty: no footer text', '' === fire( 'dynamic_sidebar_before', 'theme2exsel-footer-extras' ) );
check( 'empty: seller keeps its other fields, loses a stored phone', array( 'name' => 'X' ) === apply( 'option_t2x_pdp_seller', '{"name":"X","phone":"+1 555 000 1234"}' ) );
check( 'empty: no JSON-LD', '' === fire( 'wp_footer' ) );
$GLOBALS['options']['envc_shop_phone'] = '12';
check( 'unusable (2 digits): ""', '' === envc_shop_phone() );
$GLOBALS['options']['envc_shop_phone'] = '</script><script>alert(1)</script> 12345678';
check( 'markup with 8 digits rejected', '' === envc_shop_phone() && '' === fire( 'wp_footer' ) );
$GLOBALS['options']['envc_shop_phone'] = 'call me';
check( 'unusable (no digits): ""', '' === envc_shop_phone() );

/* ---- number set ---- */
$GLOBALS['options']['envc_shop_phone'] = '+31 970 065 481 45';
check( 'phone as typed', '+31 970 065 481 45' === envc_shop_phone() );
check( 'tel uri', '+3197006548145' === envc_shop_phone_tel() );
check( 'link', '<a href="tel:+3197006548145">+31 970 065 481 45</a>' === envc_shop_phone_link() );
check( 'footer area forced active for extras only', true === apply( 'is_active_sidebar', false, 'theme2exsel-footer-extras' ) && false === apply( 'is_active_sidebar', false, 'other' ) );
$f = fire( 'dynamic_sidebar_before', 'theme2exsel-footer-extras' );
check( 'footer prints the link', false !== strpos( $f, 'tel:+3197006548145' ) );
check( 'footer silent for other sidebars', '' === fire( 'dynamic_sidebar_before', 'sidebar-1' ) );
$s = apply( 'option_t2x_pdp_seller', '{"name":"Envision Connect B.V.","address":"A"}' );
check( 'seller phone from option (json in)', is_array( $s ) && '+31 970 065 481 45' === $s['phone'] && 'Envision Connect B.V.' === $s['name'] );
$s = apply( 'option_t2x_pdp_seller', array( 'name' => 'N', 'phone' => 'old' ) );
check( 'seller phone overridden (array in)', '+31 970 065 481 45' === $s['phone'] );
check( 'seller without name untouched', '' === apply( 'option_t2x_pdp_seller', '' ) );
$ld = fire( 'wp_footer' );
preg_match( '/<script type="application\/ld\+json">(.*)<\/script>/', $ld, $m );
$j = json_decode( $m[1] ?? '', true );
check( 'JSON-LD is valid', is_array( $j ) );
check( 'JSON-LD Organization @id + telephone', 'https://shop.test/#org' === ( $j['@id'] ?? '' ) && '+31 970 065 481 45' === ( $j['telephone'] ?? '' ) );
check( 'JSON-LD ContactPoint', 'ContactPoint' === ( $j['contactPoint'][0]['@type'] ?? '' ) );

/* ---- the number is never in code; not a WhatsApp link ---- */
$src = (string) file_get_contents( $file );
check( 'no phone-like digit run in code', ! preg_match( '/\d[\d\s\-\.\(\)]{7,}\d/', $src ) );
check( 'no wa.me', false === stripos( $src, 'wa.me' ) && false === stripos( $src, 'whatsapp.com' ) );
check( 'no other business address', false === stripos( $src, 'envision-connect.com' ) && false === stripos( $src, 'sales@' ) );

echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
