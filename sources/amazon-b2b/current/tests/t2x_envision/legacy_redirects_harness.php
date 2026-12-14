<?php
// Offline harness for envision-legacy-redirects.php: WordPress functions are stubbed. Prints JSON {case: result}.
define( 'ABSPATH', '/' );
define( 'ARRAY_A', 'ARRAY_A' );
$GLOBALS['T'] = array();
$hooks = array();
function add_action( $n, $cb, $p = 10 ) { $GLOBALS['hooks'][ $n ][] = $cb; }
function is_admin() { return $GLOBALS['T']['admin'] ?? false; }
function is_404() { return $GLOBALS['T']['is404'] ?? true; }
function get_query_var( $k ) { return $GLOBALS['T']['qv'][ $k ] ?? ''; }
function get_option( $k, $d = array() ) { return $GLOBALS['T']['map'] ?? $d; }
function get_post_type( $id ) { return $GLOBALS['T']['posts'][ $id ]['type'] ?? false; }
function get_post_status( $id ) { return $GLOBALS['T']['posts'][ $id ]['status'] ?? false; }
function get_permalink( $id ) { return $GLOBALS['T']['posts'][ $id ]['url'] ?? false; }
function wp_http_validate_url( $u ) { return (bool) filter_var( $u, FILTER_VALIDATE_URL ); }
function wp_safe_redirect( $u, $c ) { throw new Exception( "REDIRECT $c $u" ); }
class FakeDb {
	public $posts = '';
	public function prepare( $q, ...$a ) { return array( $q, $a ); }
	public function get_row( $p, $o = null ) {
		foreach ( $GLOBALS['T']['posts'] as $id => $row ) {
			if ( false !== strpos( $p[0], 'post_name' ) && ( $row['slug'] ?? null ) === $p[1][0] && 'product' === $row['type'] ) {
				return array( 'ID' => $id, 'post_status' => $row['status'] );
			}
			if ( false !== strpos( $p[0], 'ID = %d' ) && $id === (int) $p[1][0] && 'product' === $row['type'] ) {
				return array( 'ID' => $id, 'post_status' => $row['status'] );
			}
		}
		return null;
	}
}
$wpdb = new FakeDb();
require $argv[1];
function run( $t ) {
	$GLOBALS['T'] = $t;
	$_SERVER['REQUEST_METHOD'] = $t['method'] ?? 'GET';
	try {
		( $GLOBALS['hooks']['template_redirect'][0] )();
		return 'none';
	} catch ( Exception $e ) {
		return $e->getMessage();
	}
}
$posts = array(
	10 => array( 'type' => 'product', 'status' => 'private', 'slug' => 'old-a', 'url' => 'https://envision-connect.com/product/old-a/' ),
	20 => array( 'type' => 'product', 'status' => 'publish', 'slug' => 'new-a', 'url' => 'https://envision-connect.com/product/new-a/' ),
	30 => array( 'type' => 'product', 'status' => 'private', 'slug' => 'new-priv', 'url' => 'https://envision-connect.com/product/new-priv/' ),
	40 => array( 'type' => 'product', 'status' => 'publish', 'slug' => 'live-old', 'url' => 'https://envision-connect.com/product/live-old/' ),
	50 => array( 'type' => 'page', 'status' => 'publish', 'slug' => 'a-page', 'url' => 'https://envision-connect.com/a-page/' ),
	60 => array( 'type' => 'product', 'status' => 'private', 'slug' => 'old-b', 'url' => 'https://envision-connect.com/product/old-b/' ),
	70 => array( 'type' => 'product', 'status' => 'publish', 'slug' => 'new-b', 'url' => 'https://envision-connect.com/product/new-b/' ),
);
$base = array( 'posts' => $posts, 'qv' => array( 'product' => 'old-a' ), 'map' => array( 'old-a' => 20 ) );
$out = array();
$out['positive_slug'] = run( $base );
$out['positive_id'] = run( array_merge( $base, array( 'qv' => array( 'p' => 10 ), 'map' => array( '10' => 20 ) ) ) );
$out['head_ok'] = run( array_merge( $base, array( 'method' => 'HEAD' ) ) );
$out['negative_private_survivor'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 30 ) ) ) );
$out['negative_missing_survivor'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 999 ) ) ) );
$out['negative_survivor_not_a_product'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 50 ) ) ) );
$out['negative_legacy_is_live'] = run( array_merge( $base, array( 'qv' => array( 'product' => 'live-old' ), 'map' => array( 'live-old' => 20 ) ) ) );
$out['negative_unknown_legacy'] = run( array_merge( $base, array( 'qv' => array( 'product' => 'nope' ), 'map' => array( 'nope' => 20 ) ) ) );
$out['negative_not_in_map'] = run( array_merge( $base, array( 'map' => array( 'other' => 20 ) ) ) );
$out['negative_not_404'] = run( array_merge( $base, array( 'is404' => false ) ) );
$out['negative_admin'] = run( array_merge( $base, array( 'admin' => true ) ) );
$out['negative_post_method'] = run( array_merge( $base, array( 'method' => 'POST' ) ) );
$out['negative_self_loop'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 10 ) ) ) );
$out['negative_chain'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 60, '60' => 70 ) ) ) );
$out['negative_survivor_is_legacy_key'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 20, '20' => 70 ) ) ) );
$out['negative_malformed_option_string'] = run( array_merge( $base, array( 'map' => 'garbage' ) ) );
$out['negative_malformed_value_url'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 'https://evil.example/' ) ) ) );
$out['positive_numeric_string_value'] = run( array_merge( $base, array( 'map' => array( 'old-a' => '20' ) ) ) );
$out['negative_value_float'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 20.5 ) ) ) );
$out['negative_value_true'] = run( array_merge( $base, array( 'map' => array( 'old-a' => true ) ) ) );
$out['negative_value_zero'] = run( array_merge( $base, array( 'map' => array( 'old-a' => 0 ) ) ) );
$out['negative_value_negative'] = run( array_merge( $base, array( 'map' => array( 'old-a' => -20 ) ) ) );
$out['negative_value_mixed_string'] = run( array_merge( $base, array( 'map' => array( 'old-a' => '20abc' ) ) ) );
$out['negative_value_leading_zero'] = run( array_merge( $base, array( 'map' => array( 'old-a' => '020' ) ) ) );
$out['negative_value_spaced'] = run( array_merge( $base, array( 'map' => array( 'old-a' => ' 20' ) ) ) );
$out['negative_empty_map'] = run( array_merge( $base, array( 'map' => array() ) ) );
$out['negative_no_query_var'] = run( array_merge( $base, array( 'qv' => array() ) ) );
echo json_encode( $out, JSON_PRETTY_PRINT );
