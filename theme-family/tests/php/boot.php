<?php
/**
 * Boot one family child under the stubs: child functions.php, the real parent functions.php,
 * optionally the bridge plugin, then after_setup_theme / init / wp_enqueue_scripts.
 *
 * Options (JSON in argv[1]): slug, bridge (bool), site_id, mode, user, can[], grants, pages[],
 * post_name, front (bool), lang, env, extra_gates_close[].
 */
$opt = json_decode( $argv[1] ?? '{}', true );
$root = dirname( __DIR__, 2 );
define( 'T2X_TEST_CHILD', ! empty( $opt['child_dir'] ) ? $opt['child_dir'] : $root . '/variants/' . $opt['slug'] );
define( 'T2X_TEST_PARENT', ! empty( $opt['parent_dir'] ) ? $opt['parent_dir'] : $root . '/base/theme2exsel' );
require __DIR__ . '/wp-stubs.php';
$GLOBALS['t2x_state'] = array_merge( $GLOBALS['t2x_state'], array(
	'user' => (int) ( $opt['user'] ?? 0 ), 'can' => (array) ( $opt['can'] ?? array() ), 'pages' => (array) ( $opt['pages'] ?? array() ),
	'post_name' => (string) ( $opt['post_name'] ?? '' ), 'front' => ! empty( $opt['front'] ), 'env' => (string) ( $opt['env'] ?? 'staging' ),
	'request_uri' => '/' . ( $opt['post_name'] ?? '' ),
) );
if ( isset( $opt['grants'] ) ) {
	$GLOBALS['t2x_state']['meta'][ (int) $opt['user'] ]['t2xb_entitlements'] = $opt['grants'];
}
if ( isset( $opt['results'] ) ) {
	$GLOBALS['t2x_state']['meta'][ (int) $opt['user'] ][ 't2xb_results_' . $opt['site_id'] ] = $opt['results'];
}
if ( ! empty( $opt['products'] ) ) {
	// WooCommerce stand-in: product objects and post meta for t2xb_products().
	class T2X_Test_Product {
		public $r;
		public function __construct( $r ) { $this->r = $r; }
		public function get_id() { return (int) $this->r['id']; }
		public function get_name() { return (string) $this->r['name']; }
		public function get_meta( $k ) { return $this->r['meta'][ $k ] ?? ''; }
	}
	function wc_get_products( $args ) { return array_map( static function ( $r ) { return new T2X_Test_Product( $r ); }, $GLOBALS['t2x_products'] ); }
	$GLOBALS['t2x_products'] = $opt['products'];
	foreach ( $opt['products'] as $r ) {
		$GLOBALS['t2x_postmeta'][ (int) $r['id'] ] = $r['meta'];
	}
}
if ( isset( $opt['lang'] ) ) {
	$_GET['t2xlang'] = $opt['lang'];
}
$_SERVER['REQUEST_URI'] = $GLOBALS['t2x_state']['request_uri'];
if ( ! empty( $opt['site_id'] ) ) {
	define( 'T2XB_SITE_ID', $opt['site_id'] );
}
if ( ! empty( $opt['mode'] ) ) {
	define( 'T2XB_MODE', $opt['mode'] );
}
define( 'THEME2EXSEL_DIR', T2X_TEST_PARENT );
define( 'THEME2EXSEL_URI', get_template_directory_uri() );
require T2X_TEST_CHILD . '/functions.php';
require T2X_TEST_PARENT . '/functions.php';
if ( ! empty( $opt['bridge'] ) ) {
	require $root . '/plugins/theme2exsel-platform-bridge/theme2exsel-platform-bridge.php';
}
foreach ( (array) ( $opt['extra_gates_close'] ?? array() ) as $g ) {
	add_filter( 'theme2exsel_family_gate', static function ( $open, $key ) use ( $g ) { return $key === $g ? false : $open; }, 99, 2 );
}
do_action( 'after_setup_theme' );
do_action( 'init' );
do_action( 'wp_enqueue_scripts' );
