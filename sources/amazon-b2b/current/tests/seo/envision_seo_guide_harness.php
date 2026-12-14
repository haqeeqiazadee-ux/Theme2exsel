<?php
/**
 * Hub harness for envision_seo_buying_guide(): a department or brand term with a description prints the guide box
 * (heading by taxonomy); no description, a paged view or another taxonomy prints nothing. php harness.php <envision-seo.php>
 */
define( 'ABSPATH', '/' );
define( 'DAY_IN_SECONDS', 86400 );
define( 'HOUR_IN_SECONDS', 3600 );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
class WP_Term { public $name = 'Logitech'; public $description = ''; public $term_taxonomy_id = 0; }
$GLOBALS['t_cache'] = false; $GLOBALS['t_langs'] = array(); $GLOBALS['t_off_count'] = 0;
function get_transient( $k ) { return $GLOBALS['t_cache']; }
function set_transient( $k, $v, $t ) { $GLOBALS['t_cache'] = $v; return true; }
function wp_count_posts( $t ) { return (object) array( 'publish' => 8656 ); }
function taxonomy_exists( $t ) { return true; }
function get_terms( $a ) { return $GLOBALS['t_langs']; }
function maybe_unserialize( $s ) { return is_string( $s ) ? @unserialize( $s ) : $s; }
class Fake_Db { public $posts = 'p'; public $term_relationships = 'r'; function prepare( $q, $a ) { return $q; } function get_var( $q ) { return $GLOBALS['t_off_count']; } }
$wpdb = new Fake_Db();
function is_tax( $tax ) { return ( $GLOBALS['t_tax'] ?? '' ) === $tax; }
function is_paged() { return $GLOBALS['t_paged'] ?? false; }
function get_queried_object() { return $GLOBALS['t_term'] ?? null; }
function wpautop( $s ) { return $s; }
function wp_kses_post( $s ) { return $s; }
function wp_strip_all_tags( $s ) { return strip_tags( $s ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
foreach ( array( 'mb_strlen' => 'strlen', 'mb_stripos' => 'stripos', 'mb_substr' => 'substr', 'mb_strrpos' => 'strrpos', 'mb_strtolower' => 'strtolower' ) as $mb => $plain ) {
	if ( ! function_exists( $mb ) ) {
		eval( "function $mb( \$a, ...\$r ) { return $plain( \$a, ...\$r ); }" );
	}
}
require $argv[1];

$n = 0;
$fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function render( $tax, $desc, $paged = false, $get = array() ) {
	$t = new WP_Term(); $t->description = $desc; $_GET = $get; $_SERVER['QUERY_STRING'] = http_build_query( $get );
	$GLOBALS['t_tax'] = $tax; $GLOBALS['t_term'] = $t; $GLOBALS['t_paged'] = $paged;
	ob_start(); envision_seo_buying_guide(); return ob_get_clean();
}

$out = render( 'product_brand', '<p>Hello</p>' );
ok( false !== strpos( $out, 'Logitech for trade buyers' ) && false !== strpos( $out, '<p>Hello</p>' ), 'a brand with a description prints its guide with the brand heading' );
$out = render( 'product_cat', '<p>Hello</p>' );
ok( false !== strpos( $out, 'Buying Logitech on trade terms' ), 'a department keeps its heading' );
ok( '' === render( 'product_brand', '' ), 'no description prints nothing' );
ok( '' === render( 'product_brand', '   ' ), 'a blank description prints nothing' );
ok( '' === render( 'product_brand', '<p>Hello</p>', true ), 'a paged brand view prints nothing' );
ok( '' === render( 'product_tag', '<p>Hello</p>' ), 'another taxonomy prints nothing' );
foreach ( array( 'filter_brand', 'min_price', 'max_price', 'orderby', 'rating_filter', 's' ) as $q ) {
	ok( '' === render( 'product_brand', '<p>Hello</p>', false, array( $q => 'x' ) ), "a view with ?$q prints nothing" );
}
ok( '' !== render( 'product_cat', '<p>Hello</p>', false, array( 'utm_source' => 'g', 'gclid' => 'abc' ) ), 'tracking parameters do not hide the guide' );

$GLOBALS['t_tax'] = 'product_brand'; $t = new WP_Term(); $t->description = '<p>Hello</p>'; $GLOBALS['t_term'] = $t; $GLOBALS['t_paged'] = false;
$_GET = array(); $_SERVER['QUERY_STRING'] = 'orderby=price'; ob_start(); envision_seo_buying_guide(); $o = ob_get_clean();
ok( '' === $o, 'a sorted view prints nothing even when $_GET is empty (raw query string)' );
$_SERVER['QUERY_STRING'] = 'utm_source=g&gclid=1'; ob_start(); envision_seo_buying_guide(); $o = ob_get_clean();
ok( '' !== $o, 'tracking-only raw query string still prints the guide' );
unset( $_SERVER['QUERY_STRING'] ); $_SERVER['REQUEST_URI'] = '/brand/hp/?orderby=popularity'; ob_start(); envision_seo_buying_guide(); $o = ob_get_clean();
ok( '' === $o, 'REQUEST_URI query is used when QUERY_STRING is missing' );

function lang( $id, $active ) { $t = new WP_Term(); $t->term_taxonomy_id = $id; $t->description = serialize( array( 'locale' => 'x', 'active' => $active ) ); return $t; }
$GLOBALS['t_langs'] = array( lang( 1, true ), lang( 2, false ) ); $GLOBALS['t_off_count'] = 223; $GLOBALS['t_cache'] = false;
ok( 8433 === envision_seo_public_product_count(), 'the public count leaves out products in a switched-off language (8656 - 223)' );
ok( 8433 === $GLOBALS['t_cache'], 'and caches it' );
$GLOBALS['t_langs'] = array( lang( 1, true ) ); $GLOBALS['t_cache'] = false;
ok( 8656 === envision_seo_public_product_count(), 'with every language active nothing is subtracted' );

echo ( $fails ? "FAILED $fails of $n\n" : "OK $n/$n\n" );
exit( $fails ? 1 : 0 );
