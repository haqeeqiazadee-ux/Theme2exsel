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
if ( ! empty( $opt['ys_orders'] ) ) {
	// Stand-ins for WooCommerce orders plus the live YouSell mu-plugin's report functions
	// (same rules as sources/.../integrations/yousell/mu-plugins/yousell-search.php).
	class T2X_Test_Date { public $d; public function __construct( $d ) { $this->d = $d; } public function date( $f ) { return $this->d; } }
	class T2X_Test_Item { public $p; public function __construct( $p ) { $this->p = $p; } public function get_product_id() { return $this->p; } }
	class T2X_Test_Order {
		public $o;
		public function __construct( $o ) { $this->o = $o; }
		public function get_id() { return (int) $this->o['id']; }
		public function get_customer_id() { return (int) $this->o['customer']; }
		public function is_paid() { return ! empty( $this->o['paid'] ); }
		public function get_date_paid() { return empty( $this->o['paid'] ) ? null : new T2X_Test_Date( '2026-12-01' ); }
		public function get_date_created() { return new T2X_Test_Date( '2026-12-01' ); }
		public function has_status( $s ) { return in_array( $this->o['status'], (array) $s, true ); }
		public function get_status() { return $this->o['status']; }
		public function get_meta( $k ) { return $this->o['meta'][ $k ] ?? ''; }
		public function get_items() { return array_map( static function ( $p ) { return new T2X_Test_Item( $p ); }, $this->o['items'] ); }
	}
	function wc_get_orders( $a ) { return array_values( array_filter( array_map( static function ( $o ) { return new T2X_Test_Order( $o ); }, $GLOBALS['t2x_orders'] ), static function ( $o ) use ( $a ) { return $o->get_customer_id() === (int) $a['customer_id']; } ) ); }
	function wc_get_order_status_name( $s ) { return ucfirst( $s ); }
	function ys_report_allowed( $order, $user_id ) { return $order && $user_id > 0 && (int) $order->get_customer_id() === (int) $user_id && $order->is_paid() && $order->get_date_paid() && $order->has_status( array( 'processing', 'completed' ) ); }
	function ys_order_reports( $order ) { $r = $order->get_meta( '_ys_reports' ); return is_array( $r ) ? array_filter( $r, static function ( $x ) { return is_array( $x ) && isset( $x['title'], $x['html'], $x['file'] ); } ) : array(); }
	$GLOBALS['t2x_orders'] = $opt['ys_orders'];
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
if ( realpath( T2X_TEST_CHILD ) !== realpath( T2X_TEST_PARENT ) ) {
	require T2X_TEST_CHILD . '/functions.php';
}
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
