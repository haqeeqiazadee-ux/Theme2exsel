<?php
/** Offline checks for envc-suite.php (shop suite glue). Run: php qa/envisionconnect-shop/test_suite_glue.php */
declare(strict_types=1);
define( 'ABSPATH', __DIR__ . '/' );
$filters = array();
// WordPress ships mb_strlen/mb_substr polyfills (wp-includes/compat.php); this CLI may have no mbstring, so mimic them.
if ( ! function_exists( 'mb_strlen' ) ) { function mb_strlen( $s, $e = null ) { return preg_match_all( '/./us', $s ); } }
if ( ! function_exists( 'mb_substr' ) ) { function mb_substr( $s, $st, $l = null, $e = null ) { preg_match_all( '/./us', $s, $m ); return implode( '', array_slice( $m[0], $st, $l ) ); } }
function add_filter( $tag, $fn, $prio = 10 ) { $GLOBALS['filters'][ $tag ][] = array( $prio, $fn ); }
function wp_strip_all_tags( $s ) { return strip_tags( (string) $s ); }
$GLOBALS['ctx'] = array( 'front' => false, 'product' => false, 'tax' => false, 'page' => false );
function is_front_page() { return $GLOBALS['ctx']['front']; }
function is_product() { return $GLOBALS['ctx']['product']; }
function is_tax( $t = '' ) { return $GLOBALS['ctx']['tax']; }
function is_page() { return $GLOBALS['ctx']['page']; }
function get_queried_object_id() { return 5; }
function get_queried_object() { return (object) array( 'name' => 'Internal SSDs' ); }
function single_post_title( $p = '', $d = true ) { return 'Delivery'; }
function wc_get_product( $id ) { return new class { public function get_name() { return 'Kingston A400 240GB'; } }; }
require dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-suite.php';
$f = 0; $n = 0;
function check( $name, $ok ) { global $f, $n; $n++; if ( ! $ok ) { $f++; echo "FAIL $name\n"; } }
function apply_filter_stub( $tag, $v ) { foreach ( $GLOBALS['filters'][ $tag ] as $h ) { $v = ( $h[1] )( $v ); } return $v; }
function apply_desc( $d ) { $v = $d; foreach ( $GLOBALS['filters']['wpseo_metadesc'] as $h ) { $v = ( $h[1] )( $v ); } return $v; }
check( 'Yoast graph is switched off', isset( $GLOBALS['filters']['wpseo_json_ld_output'] ) && '__return_false' === $GLOBALS['filters']['wpseo_json_ld_output'][0][1] );
check( 'page language is declared en-GB', 'lang="en-GB"' === apply_filter_stub( 'language_attributes', 'lang="en-US"' ) && 'dir="rtl" lang="de-DE"' === apply_filter_stub( 'language_attributes', 'dir="rtl" lang="de-DE"' ) );
check( 'Yoast description wins when it exists', 'Mine' === apply_desc( 'Mine' ) );
$GLOBALS['ctx']['front'] = true;
$d = apply_desc( '' );
check( 'front page gets a description with the company and market', false !== strpos( $d, 'Envision Connect B.V.' ) && false !== strpos( $d, 'the UK and the Netherlands' ) );
check( 'description is at most 155 characters', strlen( $d ) <= 155 );
$GLOBALS['ctx'] = array( 'front' => false, 'product' => true, 'tax' => false, 'page' => false );
$d = apply_desc( '' );
check( 'product description names the product', 0 === strpos( $d, 'Kingston A400 240GB from Envision Connect B.V.' ) && strlen( $d ) <= 155 );
check( 'product description makes no price or stock claim', ! preg_match( '/(£|€|\$|in stock|free delivery|cheap|best price)/i', $d ) );
$GLOBALS['ctx'] = array( 'front' => false, 'product' => false, 'tax' => true, 'page' => false );
check( 'category description names the category', 0 === strpos( apply_desc( '' ), 'Internal SSDs from' ) );
$GLOBALS['ctx'] = array( 'front' => false, 'product' => false, 'tax' => false, 'page' => true );
check( 'page description uses the page title', 'Delivery - Envision Connect B.V.' === apply_desc( '' ) );
$GLOBALS['ctx'] = array( 'front' => false, 'product' => false, 'tax' => false, 'page' => false );
check( 'unknown view gets no invented description', '' === apply_desc( '' ) );
check( 'clip never exceeds 155', strlen( envc_suite_clip( str_repeat( 'word ', 80 ) ) ) <= 155 );
$long = str_repeat( 'Zubehör für Äpfel ', 30 ); $c = envc_suite_clip( $long );
check( 'accented text clips to valid UTF-8 within 155 characters', preg_match( '//u', $c ) && mb_strlen( $c, 'UTF-8' ) <= 155 );
$one = envc_suite_clip( str_repeat( 'é', 400 ) );
check( 'long unbroken multibyte title clips to valid UTF-8 within 155 characters', preg_match( '//u', $one ) && mb_strlen( $one, 'UTF-8' ) <= 155 && '...' === mb_substr( $one, -3, 3, 'UTF-8' ) );
echo ( $f ? 'FAILED' : 'OK' ) . " ($n checks, $f failures)\n";
exit( $f ? 1 : 0 );
