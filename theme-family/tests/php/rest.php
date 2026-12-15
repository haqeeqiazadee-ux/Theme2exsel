<?php
/**
 * Exercise the bridge REST handlers (real t2xb_rest_submit / t2xb_rest_download) under the
 * stubs. Options JSON argv[1]: boot options plus "calls": [{form, params, nonce, idem}] or
 * "download": token. Prints JSON results.
 */
$GLOBALS['t2x_rest_harness'] = true;
$GLOBALS['t2x_posts'] = array();
define( 'T2XB_TEST_HARNESS', true );
$t2x_pre = json_decode( $argv[1] ?? '{}', true );
/** Options-table stand-in with a real atomic insert (exclusive file create), shared across processes via store_dir. */
class T2X_Test_WPDB {
	public $options = 'wp_options'; public $prefix = 'wp_'; public $postmeta = 'wp_postmeta'; public $posts = 'wp_posts';
	public function get_charset_collate() { return ''; }
	public function get_col( $q ) { return array(); }
	public function get_results( $q, $o = 'OBJECT' ) { return array(); }
	public function esc_like( $s ) { return $s; }
	public $dir;
	public function __construct( $dir ) { $this->dir = $dir; if ( ! is_dir( $dir ) ) { mkdir( $dir, 0700, true ); } }
	private function f( $name ) { return $this->dir . '/' . hash( 'sha256', $name ); }
	public function prepare( $sql, ...$args ) { return array( $sql, isset( $args[0] ) && is_array( $args[0] ) ? $args[0] : $args ); }
	public function query( $q ) {
		if ( ! is_array( $q ) ) { return false; }
		list( $sql, $args ) = $q;
		if ( 0 === strpos( $sql, 'INSERT IGNORE' ) ) { $h = @fopen( $this->f( $args[0] ), 'x' ); if ( ! $h ) { return 0; } fwrite( $h, $args[1] ); fclose( $h ); return 1; }
		return false;
	}
	public function get_var( $q ) { if ( ! is_array( $q ) || ! isset( $q[1][0] ) ) { return null; } $f = $this->f( $q[1][0] ); return is_file( $f ) ? file_get_contents( $f ) : null; }
	public function update( $t, $data, $where ) { file_put_contents( $this->f( $where['option_name'] ), $data['option_value'] ); return 1; }
	public function delete( $t, $where ) { @unlink( $this->f( $where['option_name'] ) ); return 1; }
}
$GLOBALS['wpdb'] = new T2X_Test_WPDB( $t2x_pre['store_dir'] ?? ( sys_get_temp_dir() . '/t2xb-store-' . getmypid() ) );
require __DIR__ . '/boot.php';
class WP_REST_Request implements ArrayAccess {
	public $p; public $h; public $f;
	public function __construct( $p, $h, $f = array() ) { $this->p = $p; $this->h = $h; $this->f = $f; }
	public function get_param( $k ) { return $this->p[ $k ] ?? null; }
	public function get_header( $k ) { return $this->h[ $k ] ?? null; }
	public function get_file_params() { return $this->f; }
	public function offsetExists( $o ): bool { return isset( $this->p[ $o ] ); }
	public function offsetGet( $o ): mixed { return $this->p[ $o ] ?? null; }
	public function offsetSet( $o, $v ): void { $this->p[ $o ] = $v; }
	public function offsetUnset( $o ): void { unset( $this->p[ $o ] ); }
}
function wp_insert_post( $a, $e = false ) { $id = count( $GLOBALS['t2x_posts'] ) + 100; $GLOBALS['t2x_posts'][ $id ] = $a; return $id; }
function update_post_meta( $id, $k, $v ) { $GLOBALS['t2x_posts'][ $id ]['meta'][ $k ] = $v; return true; }
function get_post_meta( $id, $k, $s = false ) { return $GLOBALS['t2x_posts'][ $id ]['meta'][ $k ] ?? ( $GLOBALS['t2x_postmeta'][ (int) $id ][ $k ] ?? '' ); }
function get_post( $id ) { return isset( $GLOBALS['t2x_posts'][ $id ] ) ? (object) array( 'ID' => $id, 'post_type' => $GLOBALS['t2x_posts'][ $id ]['post_type'], 'post_author' => $GLOBALS['t2x_posts'][ $id ]['post_author'] ) : null; }
$out = array();
foreach ( (array) ( $opt['calls'] ?? array() ) as $c ) {
	$req = new WP_REST_Request( array_merge( array( 'form' => $c['form'] ), (array) ( $c['params'] ?? array() ) ), array( 'x_wp_nonce' => $c['nonce'] ?? wp_create_nonce( 'wp_rest' ), 'idempotency_key' => $c['idem'] ?? bin2hex( random_bytes( 16 ) ) ), (array) ( $c['files'] ?? array() ) );
	$res = t2xb_rest_submit( $req );
	$out[] = array( 'status' => $res->status, 'data' => $res->data );
}
if ( isset( $opt['download'] ) ) {
	$res = t2xb_download_serve( $opt['download'], get_current_user_id() );
	$out[] = array( 'status' => $res['status'], 'data' => array( 'message' => $res['message'], 'body' => $res['body'] ?? '' ) );
}
if ( isset( $opt['commerce'] ) ) {
	class T2X_Test_WC_Product { public $id; public function __construct( $id ) { $this->id = $id; } public function get_id() { return $this->id; } public function get_parent_id() { return 0; } }
	class T2X_Test_WC_Item { public $id; public function __construct( $id ) { $this->id = $id; } public function get_product_id() { return $this->id; } public function get_meta( $k ) { return ''; } }
	class T2X_Test_WC_Order { public $ids; public function __construct( $ids ) { $this->ids = $ids; } public function get_items() { return array_map( static function ( $i ) { return new T2X_Test_WC_Item( $i ); }, $this->ids ); } public function get_customer_id() { return 7; } }
	function wc_add_notice( $m, $t = '' ) {}
	$res = array();
	foreach ( (array) $opt['commerce'] as $pid ) {
		$threw = false;
		try { do_action( 'woocommerce_checkout_create_order', new T2X_Test_WC_Order( array( $pid ) ), array() ); } catch ( Exception $e ) { $threw = true; }
		$res[ $pid ] = array(
			'purchasable'   => apply_filters( 'woocommerce_is_purchasable', true, new T2X_Test_WC_Product( $pid ) ),
			'add_to_cart'   => apply_filters( 'woocommerce_add_to_cart_validation', true, $pid, 1 ),
			'order_blocked' => $threw,
			'needs_payment' => apply_filters( 'woocommerce_order_needs_payment', true, new T2X_Test_WC_Order( array( $pid ) ) ),
		);
	}
	$out[] = array( 'commerce' => $res );
}
if ( ! empty( $opt['mint_token'] ) ) {
	$out[] = array( 'token' => T2XB_Tokens::sign( $opt['mint_token'], t2xb_secret(), (int) ( $opt['ttl'] ?? 900 ), time() + (int) ( $opt['shift'] ?? 0 ) ) );
}
$out[] = array( 'item_saves' => $GLOBALS['t2x_item_saves'] ?? array(), 'intake_dir' => function_exists( 'ys_intake_directory' ) ? ys_intake_directory() : '', 'posts' => count( $GLOBALS['t2x_posts'] ), 'results' => $GLOBALS['t2x_state']['meta'][ (int) ( $opt['user'] ?? 0 ) ] ?? null );
echo json_encode( $out );
