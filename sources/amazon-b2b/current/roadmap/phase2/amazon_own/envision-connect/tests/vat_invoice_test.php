<?php
/**
 * Test orders get no number of the VAT invoice sequence (envision-vat-invoice.php). Stand-ins only: no WordPress, database or network.
 *
 *   php roadmap/phase2/amazon_own/envision-connect/tests/vat_invoice_test.php
 *
 * Negative controls: a real order, a company called "Test Equipment Ltd" and a "TEST Equipment" company with a real first name must
 * still take the next EC-INV number; an order that already holds an EC-INV number keeps it.
 */

define( 'ABSPATH', __DIR__ . '/' );
$GLOBALS['stub'] = array( 'options' => array( 'envision_invoice_counter' => '4' ), 'filters' => array() );

function add_action( ...$a ) {}
function add_filter( ...$a ) {}
function apply_filters( $hook, $value, ...$args ) { return $value; }
function get_option( $key, $default = false ) { return $GLOBALS['stub']['options'][ $key ] ?? $default; }
function add_option( $key, $value ) { $GLOBALS['stub']['options'][ $key ] = $value; return true; }
function wp_cache_delete( ...$a ) {}
function absint( $v ) { return abs( (int) $v ); }

class FakeInvoiceDb {
	public $prefix  = 'wp_';
	public $options = 'wp_options';
	public $postmeta = 'wp_postmeta';
	public $stored = '';
	public $counter = 4; // the live counter stood at 4 after the four test orders
	public function prepare( $sql, ...$args ) { return $sql . '|' . implode( ',', $args ); }
	public function get_var( $sql ) {
		if ( false !== strpos( $sql, 'GET_LOCK' ) ) { return 1; }
		if ( false !== strpos( $sql, 'LAST_INSERT_ID' ) ) { return $this->counter; }
		return $this->stored; // stored_number
	}
	public function query( $sql ) {
		if ( 0 === strpos( $sql, 'UPDATE' ) ) { $this->counter++; return 1; }
		return 1;
	}
}
$GLOBALS['wpdb'] = new FakeInvoiceDb();
define( 'DB_NAME', 'test' );

class WC_Order {
	public $meta = array();
	public $notes = array();
	public $saved = 0;
	public function __construct( public int $id, public string $company = '', public string $first = '', array $meta = array(), public bool $paid = true ) { $this->meta = $meta; }
	public function get_type() { return 'shop_order'; }
	public function get_id() { return $this->id; }
	public function get_meta( $k, $single = true ) { return $this->meta[ $k ] ?? ''; }
	public function update_meta_data( $k, $v ) { $this->meta[ $k ] = $v; }
	public function save() { $this->saved++; }
	public function add_order_note( $n ) { $this->notes[] = $n; }
	public function get_billing_company() { return $this->company; }
	public function get_billing_first_name() { return $this->first; }
	public function is_paid() { return $this->paid; }
}

require __DIR__ . '/../mu-plugins/envision-vat-invoice.php';

$results = array();
function check( string $name, bool $ok, $detail = '' ) {
	$GLOBALS['results'][] = $ok;
	echo ( $ok ? 'PASS ' : 'FAIL ' ) . $name . ( $ok || '' === $detail ? '' : '  -> ' . json_encode( $detail ) ) . "\n";
}
function counter() { return $GLOBALS['wpdb']->counter; }

// 1 negative control: a real customer still takes the next sequential number.
$real = new WC_Order( 200, 'Acme Components Ltd', 'Jo' );
$n = Envision_VAT_Invoice::assign( $real );
check( 'real order gets EC-INV-000005', 'EC-INV-000005' === $n, $n );
check( 'real order moved the counter to 5', 5 === counter(), counter() );

// 2 the _test_order flag.
$flagged = new WC_Order( 136310, 'Anything Ltd', 'Pat', array( '_test_order' => 'B18R-20261202' ) );
$n = Envision_VAT_Invoice::assign( $flagged );
check( 'flagged test order gets TEST-136310', 'TEST-136310' === $n, $n );
check( 'flagged test order left the counter alone', 5 === counter(), counter() );
check( 'flagged test order stored the TEST ref as its number', 'TEST-136310' === $flagged->meta['_envision_invoice_number'] );
check( 'flagged test order has a note saying no sequence number was used', (bool) preg_grep( '/no number of the VAT invoice sequence/', $flagged->notes ), $flagged->notes );

// 3 the checkout name fields are customer-typed and must NOT dodge a legal number (Codex P2 negative control).
$named = new WC_Order( 136152, 'TEST PPC Trading Ltd', 'TEST' );
check( 'first TEST + company TEST ... WITHOUT the flag is not a test order', ! Envision_VAT_Invoice::is_test_order( $named ) );
$n = Envision_VAT_Invoice::assign( $named );
check( 'such a real buyer takes the next legal number EC-INV-000006', 'EC-INV-000006' === $n, $n );
$eq = new WC_Order( 201, 'Test Equipment Ltd', 'Jo' );
check( '"Test Equipment Ltd" is not a test order', ! Envision_VAT_Invoice::is_test_order( $eq ) );
$n = Envision_VAT_Invoice::assign( $eq );
check( 'it takes EC-INV-000007', 'EC-INV-000007' === $n, $n );

// 4 the stale-object race: the database already holds an issued number the in-memory order does not know about.
$GLOBALS['wpdb']->stored = 'EC-INV-000002';
$stale = new WC_Order( 136098, 'x', 'y', array( '_test_order' => 'PPC-20261202' ) );
$n = Envision_VAT_Invoice::assign( $stale );
check( 'a stale TEST-flagged order returns the stored EC-INV number, writes nothing', 'EC-INV-000002' === $n && ! isset( $stale->meta['_envision_invoice_number'] ) && 0 === $stale->saved, array( $n, $stale->meta ) );
$GLOBALS['wpdb']->stored = '';

// 5 an order that already holds an EC-INV number keeps it, even when it is a test order.
$old = new WC_Order( 136098, 'TEST PPC Trading Ltd', 'TEST', array( '_envision_invoice_number' => 'EC-INV-000002', '_test_order' => 'PPC-20261202' ) );
check( 'an issued EC-INV number is never replaced', 'EC-INV-000002' === Envision_VAT_Invoice::assign( $old ) && 'EC-INV-000002' === $old->meta['_envision_invoice_number'] );
check( 'and the counter did not move', 7 === counter(), counter() );

// 6 labels never present a TEST reference as a VAT invoice.
check( 'label of a TEST-numbered order is "TEST invoice"', 'TEST invoice' === Envision_VAT_Invoice::label( $flagged ), Envision_VAT_Invoice::label( $flagged ) );
check( 'label of a real numbered order is "VAT invoice"', 'VAT invoice' === Envision_VAT_Invoice::label( $real ) );
check( 'is_test_number only matches the TEST- prefix', Envision_VAT_Invoice::is_test_number( 'TEST-1' ) && ! Envision_VAT_Invoice::is_test_number( 'EC-INV-000001' ) );

$failed = count( array_filter( $results, fn( $r ) => ! $r ) );
echo ( $failed ? "FAIL: $failed check(s)\n" : 'ALL ' . count( $results ) . " CHECKS PASS\n" );
exit( $failed ? 1 : 0 );
