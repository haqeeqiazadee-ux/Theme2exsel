<?php
/**
 * R20 harness for envision_seo_empty_archive(): a department or brand with no published product in or below it is noindex,follow;
 * a populated one, a paged one and any non-archive view are not. php envision_seo_empty_archive_harness.php <envision-seo.php>
 * Prints one line per check and "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
define( 'DAY_IN_SECONDS', 86400 );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
class WP_Term { public $term_id = 1; public $taxonomy = 'product_cat'; public $count = 0; }
class WP_Error {}
function is_wp_error( $v ) { return $v instanceof WP_Error; }
function is_paged() { return $GLOBALS['t_paged'] ?? false; }
function is_tax( $tax ) { return ( $GLOBALS['t_tax'] ?? '' ) === $tax; }
function get_queried_object() { return $GLOBALS['t_term'] ?? null; }
function is_search() { return false; } function is_page() { return false; }
function is_wc_endpoint_url( $e = '' ) { return false; }
function get_terms( $args ) { $GLOBALS['t_terms_args'] = $args; return $GLOBALS['t_kids'] ?? array(); }
foreach ( array( 'mb_strlen' => 'strlen', 'mb_stripos' => 'stripos', 'mb_substr' => 'substr', 'mb_strrpos' => 'strrpos', 'mb_strtolower' => 'strtolower' ) as $mb => $plain ) {
	if ( ! function_exists( $mb ) ) {
		eval( "function $mb( \$a, ...\$r ) { return $plain( \$a, ...\$r ); }" );
	}
}
require $argv[1];

$n = 0;
$fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function setup( $tax, $count, $kids = array(), $paged = false ) {
	$t = new WP_Term(); $t->taxonomy = $tax ?: 'product_cat'; $t->count = $count;
	$GLOBALS['t_tax'] = $tax; $GLOBALS['t_term'] = $tax ? $t : null; $GLOBALS['t_kids'] = $kids; $GLOBALS['t_paged'] = $paged;
}

setup( 'product_cat', 0 );
ok( true === envision_seo_empty_archive(), 'empty department is an empty archive' );
ok( true === envision_seo_noindex(), 'empty department is noindex' );
ok( true === $GLOBALS['t_terms_args']['hide_empty'] && 'ids' === $GLOBALS['t_terms_args']['fields'], 'children are looked up hiding empty ones' );
setup( 'product_brand', 0 );
ok( true === envision_seo_empty_archive(), 'empty brand is an empty archive' );
setup( 'product_cat', 0, array( 77 ) );
ok( false === envision_seo_empty_archive(), 'a department with no direct product but a populated child is kept indexable' );
setup( 'product_cat', 5 );
ok( false === envision_seo_empty_archive(), 'a populated department is indexable' );
setup( 'product_brand', 1 );
ok( false === envision_seo_empty_archive(), 'a brand with one product is indexable' );
setup( 'product_cat', 0, array(), true );
ok( false === envision_seo_empty_archive(), 'a paged view is left to the existing rules' );
setup( '', 0 );
ok( false === envision_seo_empty_archive(), 'a view that is not a department or brand is untouched' );

echo ( $fails ? "FAILED $fails of $n\n" : "OK $n/$n\n" );
exit( $fails ? 1 : 0 );
