<?php
/**
 * WooCommerce order stand-ins (orders, line items with meta, pagination) and loading of the REAL
 * YouSell mu-plugins from sources/ (read-only). One substitution is made in a temporary copy:
 * is_uploaded_file() -> t2x_test_is_uploaded_file(), because PHP cannot mark a CLI fixture as an
 * HTTP upload. Everything else in those files runs as committed.
 */
class T2X_Test_Date { public $t; public function __construct( $t ) { $this->t = $t; } public function date( $f ) { return gmdate( $f, $this->t ); } public function getTimestamp() { return $this->t; } }
class T2X_Test_Item {
	public $p; public $meta = array(); public $saved = 0;
	public function __construct( $p, $meta = array() ) { $this->p = $p; $this->meta = $meta; }
	public function get_product_id() { return $this->p; }
	public function get_meta( $k ) { return $this->meta[ $k ] ?? ''; }
	public function add_meta_data( $k, $v, $unique = false ) { if ( $unique && isset( $this->meta[ $k ] ) ) { return; } $this->meta[ $k ] = $v; }
	public function save() { $this->saved++; $GLOBALS['t2x_item_saves'][] = $this->meta; return true; }
}
class T2X_Test_Order {
	public $o; public $items = array();
	public function __construct( $o ) { $this->o = $o; foreach ( $o['items'] as $i => $p ) { $this->items[ $o['id'] * 10 + $i ] = new T2X_Test_Item( $p, $o['item_meta'][ $i ] ?? array() ); } }
	public function get_id() { return (int) $this->o['id']; }
	public function get_customer_id() { return (int) $this->o['customer']; }
	public function is_paid() { return ! empty( $this->o['paid'] ); }
	public function get_date_paid() { return empty( $this->o['paid'] ) ? null : new T2X_Test_Date( 1764547200 + (int) $this->o['id'] ); }
	public function get_date_created() { return new T2X_Test_Date( 1764547200 + (int) $this->o['id'] ); }
	public function has_status( $s ) { return in_array( $this->o['status'], (array) $s, true ); }
	public function get_status() { return $this->o['status']; }
	public function get_meta( $k ) { return $this->o['meta'][ $k ] ?? ''; }
	public function get_items() { return $this->items; }
}
$GLOBALS['t2x_order_objects'] = array();
foreach ( (array) ( $GLOBALS['t2x_orders'] ?? array() ) as $o ) {
	$GLOBALS['t2x_order_objects'][ (int) $o['id'] ] = new T2X_Test_Order( $o );
}
function wc_get_order( $id ) { return $GLOBALS['t2x_order_objects'][ (int) $id ] ?? false; }
function wc_get_orders( $a ) {
	$all = array_values( array_filter( $GLOBALS['t2x_order_objects'], static function ( $o ) use ( $a ) { return $o->get_customer_id() === (int) $a['customer_id']; } ) );
	usort( $all, static function ( $x, $y ) { return $y->get_id() <=> $x->get_id(); } );
	$limit = (int) ( $a['limit'] ?? 10 );
	return array_slice( $all, ( max( 1, (int) ( $a['page'] ?? 1 ) ) - 1 ) * $limit, $limit );
}
function wc_get_order_status_name( $s ) { return ucfirst( $s ); }
function t2x_test_is_uploaded_file( $p ) { return is_file( $p ) && 0 === strpos( realpath( $p ), realpath( sys_get_temp_dir() ) ); }
$ys = dirname( __DIR__, 3 ) . '/sources/amazon-b2b/current/integrations/yousell/mu-plugins';
$tmp = sys_get_temp_dir() . '/t2x-yousell-' . getmypid();
@mkdir( $tmp );
foreach ( array( 'yousell-e5.php', 'yousell-mail.php', 'yousell-search.php', 'yousell-workflows.php' ) as $f ) {
	$code = file_get_contents( "$ys/$f" );
	if ( 'yousell-workflows.php' === $f ) {
		$code = str_replace( 'is_uploaded_file(', 't2x_test_is_uploaded_file(', $code );
	}
	file_put_contents( "$tmp/$f", $code );
	require "$tmp/$f";
}
