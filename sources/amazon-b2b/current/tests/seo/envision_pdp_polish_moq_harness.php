<?php
/**
 * The buy box's "Minimum order: %s" string, as envision-pdp-polish.php rewrites it: with the lot total on a product page, plain otherwise.
 * php envision_pdp_polish_moq_harness.php <envision-pdp-polish.php>   Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
$GLOBALS['filters'] = array();
function add_filter( $tag, $cb, ...$r ) { $GLOBALS['filters'][ $tag ][] = $cb; }
function add_action( ...$a ) {} function add_shortcode( ...$a ) {}
function is_admin() { return false; }
function did_action( $t ) { return 0; }
$GLOBALS['is_product'] = true;
function is_product() { return $GLOBALS['is_product']; }
function get_queried_object_id() { return 5; }
function wc_get_product( $id ) { return 'PRODUCT'; }
$GLOBALS['suffix'] = ', total £1,234.20 incl. VAT (£1,028.40 excl. VAT)';
function envision_seo_moq_lot_text( $p ) { return 'PRODUCT' === $p ? $GLOBALS['suffix'] : ''; }
require $argv[1];
$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function gettext_out( $text ) { $v = 'orig'; foreach ( $GLOBALS['filters']['gettext_theme2exsel'] ?? array() as $cb ) { $v = $cb( $v, $text, 'theme2exsel' ); } return $v; }
$line = sprintf( gettext_out( 'Minimum order: %s' ), '60' );
ok( 'Minimum order: 60 units, total £1,234.20 incl. VAT (£1,028.40 excl. VAT)' === $line, 'product page: "Minimum order: 60 units, total £1,234.20 incl. VAT (£1,028.40 excl. VAT)"' );
ok( 'Minimum order: %s units' === ( $GLOBALS['suffix'] = '' ) . gettext_out( 'Minimum order: %s' ), 'no lot figures: the plain "Minimum order: N units" as before' );
$GLOBALS['suffix'] = ', total £1.00 incl. VAT (£0.80 excl. VAT)'; $GLOBALS['is_product'] = false;
ok( 'Minimum order: %s units' === gettext_out( 'Minimum order: %s' ), 'not a product page: no lot text' );
ok( 'orig' === gettext_out( 'Some other string' ), 'other strings untouched' );
echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
