<?php
/** Offline tests: the draft-then-pay guard in envision-cart-price-guard.php (2026-12-13). Stubs stand in for WordPress and WooCommerce;
 * the country price comes from a stub table keyed by the customer's country, as the store's price filters would answer. */
define( 'ABSPATH', __DIR__ );
$GLOBALS['meta'] = array(); $GLOBALS['notices'] = array(); $GLOBALS['prices'] = array();
function add_filter() {} function add_action() {}
function __( $s ) { return $s; } function esc_html( $s ) { return $s; }
function wp_json_encode( $v ) { return json_encode( $v ); }
function get_post_meta( $id, $k ) { return $GLOBALS['meta'][ $id ][ $k ] ?? ''; }
function wc_add_notice( $m ) { $GLOBALS['notices'][] = $m; }
class WP_Error { public $e = array(); function add( $c, $m ) { $this->e[] = $m; } function has_errors() { return (bool) $this->e; } }
class WC_Customer { public $c = ''; function __construct( $id = 0 ) {} function set_billing_country( $c ) { $this->c = $c; } function set_shipping_country( $c ) { $this->c = $c; } }
class WC_Product {
	function __construct( public $id, public $name = 'P' ) {}
	function get_id() { return $this->id; } function get_name() { return $this->name; }
	function get_price() { return $GLOBALS['prices'][ $this->id ][ WC()->customer->c ?? '' ] ?? ''; }
}
class WC_Order_Item_Product {
	function __construct( public $p, public $qty, public $sub, public $tax = 0.0 ) {}
	function get_product() { return $this->p; } function get_quantity() { return $this->qty; } function get_name() { return 'line'; }
	function get_subtotal() { return $this->sub; } function get_subtotal_tax() { return $this->tax; } function get_total() { return $this->sub; }
	function get_product_id() { return $this->p ? $this->p->id : 0; } function get_variation_id() { return 0; }
}
class WC_Order {
	public $meta = array();
	function __construct( public $via, public $cc, public $items, public $status = 'pending', public $incl = false ) {}
	function get_created_via() { return $this->via; } function get_shipping_country() { return $this->cc; } function get_billing_country() { return $this->cc; }
	function get_items( $t = '' ) { return $this->items; } function get_prices_include_tax() { return $this->incl; } function get_currency() { return 'GBP'; }
	function get_total() { return array_sum( array_map( fn( $i ) => $i->sub, $this->items ) ); }
	function has_status( $s ) { return in_array( $this->status, (array) $s, true ); }
	function get_meta( $k ) { return $this->meta[ $k ] ?? ''; } function update_meta_data( $k, $v ) { $this->meta[ $k ] = $v; }
}
$GLOBALS['wc'] = (object) array( 'customer' => null );
function WC() { return $GLOBALS['wc']; }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
require dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-cart-price-guard.php';

// product 1: GB 120, NL 113, DE 89; product 2: GB 120 only (no NL / EU price)
$GLOBALS['prices'] = array( 1 => array( 'GB' => '120.00', 'NL' => '113.00', 'DE' => '89.00' ), 2 => array( 'GB' => '120.00', 'NL' => '', 'DE' => '' ) );
$p1 = new WC_Product( 1 ); $p2 = new WC_Product( 2 );
$ok = fn( $o ) => array() === envision_pay_order_errors( $o );
$store = fn( $cc, ...$items ) => new WC_Order( 'store-api', $cc, $items );

check( 'GB basket at GB price pays', $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 10, 1200.0 ) ) ) );
check( 'NL basket at NL price pays', $ok( $store( 'NL', new WC_Order_Item_Product( $p1, 10, 1130.0 ) ) ) );
check( 'DE basket at proven EU price pays', $ok( $store( 'DE', new WC_Order_Item_Product( $p1, 10, 890.0 ) ) ) );
check( 'NL order carrying the GB price is refused', ! $ok( $store( 'NL', new WC_Order_Item_Product( $p1, 10, 1200.0 ) ) ) );
check( 'NL order with a zero line (no NL price) is refused', ! $ok( $store( 'NL', new WC_Order_Item_Product( $p1, 10, 1130.0 ), new WC_Order_Item_Product( $p2, 10, 0.0 ) ) ) );
check( 'product with no price for DE is refused even at the GB price', ! $ok( $store( 'DE', new WC_Order_Item_Product( $p2, 10, 1200.0 ) ) ) );
check( 'GB line below the GB price is refused', ! $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 10, 1199.0 ) ) ) );
check( 'GB line above the GB price is refused (wrong price)', ! $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 10, 1201.0 ) ) ) );
check( 'rounding within a penny pays', $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 3, 360.01 ) ) ) );
check( 'deleted product is refused', ! $ok( $store( 'GB', new WC_Order_Item_Product( null, 10, 1200.0 ) ) ) );
check( 'zero quantity is refused', ! $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 0, 0.0 ) ) ) );
check( 'no lines is refused', ! $ok( $store( 'GB' ) ) );
check( 'no country is refused', ! $ok( $store( '', new WC_Order_Item_Product( $p1, 10, 1200.0 ) ) ) );
check( 'classic checkout order is checked too', ! $ok( new WC_Order( 'checkout', 'NL', array( new WC_Order_Item_Product( $p2, 10, 0.0 ) ) ) ) );
check( 'admin-created order is not checked', $ok( new WC_Order( 'admin', 'NL', array( new WC_Order_Item_Product( $p2, 10, 1.0 ) ) ) ) );
check( 'credentialed REST-created order is not checked', $ok( new WC_Order( 'rest-api', 'NL', array( new WC_Order_Item_Product( $p2, 10, 1.0 ) ) ) ) );
check( 'empty created_via fails closed', ! $ok( new WC_Order( '', 'NL', array( new WC_Order_Item_Product( $p2, 10, 1.0 ) ) ) ) );
check( 'unknown created_via fails closed', ! $ok( new WC_Order( 'buyer-supplied', 'NL', array( new WC_Order_Item_Product( $p2, 10, 1.0 ) ) ) ) );
check( 'prices incl. tax: subtotal + tax compared', $ok( new WC_Order( 'store-api', 'GB', array( new WC_Order_Item_Product( $p1, 10, 1000.0, 200.0 ) ), 'pending', true ) ) );
check( 'customer restored after the check', null === WC()->customer );

// volume ladder: 10% off from 20 units
$GLOBALS['meta'][1] = array( '_tiered_price_rules_type' => 'percentage', '_percentage_price_rules' => array( 20 => '10' ) );
check( 'ladder price for 20 units pays', $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 20, 2160.0 ) ) ) );
check( 'ladder price below its threshold is refused', ! $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 19, 2052.0 ) ) ) );
check( 'shelf price at ladder quantity still pays', $ok( $store( 'GB', new WC_Order_Item_Product( $p1, 20, 2400.0 ) ) ) );
$GLOBALS['meta'][1] = array();

// stamp: a checked order still pays after the shelf price moved, unless its lines changed
$o = $store( 'GB', new WC_Order_Item_Product( $p1, 10, 1200.0 ) );
$GLOBALS['envision_pay_route'] = 'POST /wc/store/v1/checkout';
$e = new WP_Error(); envision_pay_validate_store_api( $o, $e );
check( 'POST /checkout accepts and stamps', ! $e->has_errors() && '' !== $o->get_meta( ENVISION_PAY_STAMP_KEY ) );
$GLOBALS['prices'][1]['GB'] = '125.00';
$GLOBALS['envision_pay_route'] = 'POST /wc/store/v1/checkout/9';
$e = new WP_Error(); envision_pay_validate_store_api( $o, $e );
check( 'retry after a price change pays (stamp)', ! $e->has_errors() );
$o->items[0]->sub = 0.0;
$e = new WP_Error(); envision_pay_validate_store_api( $o, $e );
check( 'lines changed after the stamp: re-checked and refused', $e->has_errors() );
$GLOBALS['prices'][1]['GB'] = '120.00';
$taxed = new WC_Order( 'store-api', 'GB', array( new WC_Order_Item_Product( $p1, 10, 1000.0, 200.0 ) ), 'pending', true );
$e = new WP_Error(); envision_pay_validate_store_api( $taxed, $e );
$taxed->items[0]->tax = 199.0;
$e = new WP_Error(); envision_pay_validate_store_api( $taxed, $e );
check( 'subtotal_tax changed after the stamp: re-checked and refused', $e->has_errors() );

// checkout-draft
$d = new WC_Order( 'store-api', 'GB', array( new WC_Order_Item_Product( $p1, 10, 1200.0 ) ), 'checkout-draft' );
$GLOBALS['envision_pay_route'] = 'POST /wc/store/v1/checkout/9';
$e = new WP_Error(); envision_pay_validate_store_api( $d, $e );
check( 'draft refused on POST /checkout/<id>', $e->has_errors() );
check( 'draft not payable outside POST /checkout', ! in_array( 'checkout-draft', envision_pay_drop_draft_status( array( 'pending', 'failed', 'checkout-draft' ) ), true ) );
unset( $GLOBALS['envision_pay_route'] );
$GLOBALS['notices'] = array(); envision_pay_validate_order_pay( $d );
check( 'draft refused on the order-pay page', 1 === count( $GLOBALS['notices'] ) );
$GLOBALS['notices'] = array(); envision_pay_validate_order_pay( new WC_Order( 'admin', 'GB', array( new WC_Order_Item_Product( $p1, 10, 5.0 ) ) ) );
check( 'admin pay link: no notice', array() === $GLOBALS['notices'] );
$GLOBALS['envision_pay_route'] = 'POST /wc/store/v1/checkout';
$e = new WP_Error(); envision_pay_validate_store_api( $d, $e );
check( 'draft accepted inside POST /checkout when priced right', ! $e->has_errors() );
check( 'draft payable inside POST /checkout', in_array( 'checkout-draft', envision_pay_drop_draft_status( array( 'pending', 'checkout-draft' ) ), true ) );
envision_pay_note_route( null, null, new class { function get_method() { return 'post'; } function get_route() { return '/wc/store/checkout/'; } } );
check( 'route recorded (unversioned alias, trailing slash)', envision_pay_in_checkout_post() );

// classic checkout create hook throws on a bad basket order
$threw = false;
try { envision_pay_validate_classic_checkout( new WC_Order( 'checkout', 'NL', array( new WC_Order_Item_Product( $p2, 10, 0.0 ) ) ) ); } catch ( Exception $ex ) { $threw = true; }
check( 'classic checkout refuses a zero-priced NL line', $threw );

echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
