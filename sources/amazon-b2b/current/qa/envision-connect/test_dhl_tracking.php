<?php
/**
 * Offline tests for envision-dhl-tracking.php: parsing, merging, the save handler (nonce, capability, notes), the
 * customer and admin output (escaping), and the round trip into the assistant bridge's order-status reader.
 * Stubbed WordPress/WooCommerce, no database, no live store.
 * Run: php qa/envision-connect/test_dhl_tracking.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
define( 'EXSEL_SHIELD_TEST', true );
define( 'T2X_BRIDGE_TEST', true );
define( 'ENVISION_DHL_TRACKING_TEST', true );
require __DIR__ . '/../../security/exsel-shield/mu/exsel-shield.php';
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-bridge.php';
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-dhl-tracking.php';

$fails = 0;
$runs  = 0;
function check( string $name, bool $ok ): void {
	global $fails, $runs;
	$runs++;
	if ( ! $ok ) {
		$fails++;
		echo "FAIL $name\n";
	}
}

$GLOBALS['qa'] = array( 'can' => true, 'nonce_ok' => true, 'orders' => array() );

if ( ! function_exists( 'esc_html' ) ) {
	function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
}
if ( ! function_exists( 'esc_attr' ) ) {
	function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
}
if ( ! function_exists( 'esc_textarea' ) ) {
	function esc_textarea( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
}
if ( ! function_exists( 'esc_url' ) ) {
	function esc_url( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
}
if ( ! function_exists( 'wp_unslash' ) ) {
	function wp_unslash( $s ) { return is_string( $s ) ? stripslashes( $s ) : $s; }
}
if ( ! function_exists( 'sanitize_text_field' ) ) {
	function sanitize_text_field( $s ) { return trim( preg_replace( '/[\r\n\t ]+/', ' ', strip_tags( (string) $s ) ) ); }
}
if ( ! function_exists( 'sanitize_textarea_field' ) ) {
	function sanitize_textarea_field( $s ) { return trim( strip_tags( (string) $s ) ); }
}
if ( ! function_exists( 'current_user_can' ) ) {
	function current_user_can( $cap ) { return 'edit_shop_orders' === $cap && $GLOBALS['qa']['can']; }
}
if ( ! function_exists( 'wp_verify_nonce' ) ) {
	function wp_verify_nonce( $nonce, $action ) { return $GLOBALS['qa']['nonce_ok'] && 'good' === $nonce && 'woocommerce_save_data' === $action ? 1 : false; }
}
if ( ! function_exists( 'wc_get_order' ) ) {
	function wc_get_order( $id ) { return $GLOBALS['qa']['orders'][ $id ] ?? false; }
}

final class QA_Order {
	public $meta = array(); public $notes = array(); public $saves = 0; public $status = 'processing'; public $paid = true;
	public function get_status() { return $this->status; }
	public function is_paid() { return $this->paid; }
	public function get_meta( $key, $single = true ) { return $this->meta[ $key ] ?? ''; }
	public function update_meta_data( $key, $value ) { $this->meta[ $key ] = $value; }
	public function delete_meta_data( $key ) { unset( $this->meta[ $key ] ); }
	public function save() { $this->saves++; return 1; }
	public function add_order_note( $note, $is_customer_note = 0, $added_by_user = false ) {
		$this->notes[] = array( 'note' => $note, 'customer' => (int) $is_customer_note );
		return count( $this->notes );
	}
	public function __call( $m, $a ) { throw new BadMethodCallException( "QA_Order::$m is not stubbed" ); }
}

function post_save( QA_Order $order, array $post ): void {
	$GLOBALS['qa']['orders'][77] = $order;
	$_POST = $post;
	Envision_DHL_Tracking::save( 77 );
	$_POST = array();
}
function out( callable $fn ): string { ob_start(); $fn(); return (string) ob_get_clean(); }
$F = Envision_DHL_Tracking::FIELD;
$N = Envision_DHL_Tracking::NOTIFY;
$M = Envision_DHL_Tracking::META;

// parse
list( $nums, $rej ) = Envision_DHL_Tracking::parse( " 1234567890\njjd0001234567890, 1234567890 ; " );
check( 'parse: upper-cases, dedupes, splits on newline/comma/semicolon', array( '1234567890', 'JJD0001234567890' ) === $nums && array() === $rej );
list( $nums, $rej ) = Envision_DHL_Tracking::parse( '12345 <script>alert(1)</script> ABC-123456' );
check( 'parse: short, markup and punctuation tokens are rejected, never kept', array() === $nums && 3 <= count( $rej ) );
list( $nums, $rej ) = Envision_DHL_Tracking::parse( str_repeat( 'A', 36 ) . ' ' . str_repeat( '9', 8 ) );
check( 'parse: 36 chars rejected, 8 chars kept', array( '99999999' ) === $nums && 1 === count( $rej ) );
list( $nums, $rej ) = Envision_DHL_Tracking::parse( implode( ' ', array_map( fn( $i ) => sprintf( '10000000%02d', $i ), range( 1, 12 ) ) ) );
check( 'parse: more than MAX numbers keeps MAX and reports the rest', Envision_DHL_Tracking::MAX === count( $nums ) && 2 === count( $rej ) );
check( 'parse: empty input gives nothing', array( array(), array() ) === Envision_DHL_Tracking::parse( "  \n " ) );

// merge
list( $items, $added ) = Envision_DHL_Tracking::merge( array(), array( '1234567890' ), 1700000000 );
check( 'merge: new number gets a DHL row in Shipment Tracking shape', 1 === count( $items ) && array( '1234567890' ) === $added
	&& 'DHL' === $items[0]['custom_tracking_provider'] && '' === $items[0]['tracking_provider'] && '1234567890' === $items[0]['tracking_number']
	&& 1700000000 === $items[0]['date_shipped'] && 32 === strlen( $items[0]['tracking_id'] )
	&& str_contains( $items[0]['custom_tracking_link'], 'tracking-id=1234567890' ) );
$old = $items;
list( $items2, $added2 ) = Envision_DHL_Tracking::merge( $old, array( '1234567890', 'JJD0001234567890' ), 1800000000 );
check( 'merge: an existing number keeps its row unchanged; only the new one is added', $old[0] === $items2[0] && array( 'JJD0001234567890' ) === $added2 && 2 === count( $items2 ) );
list( $items3, $added3 ) = Envision_DHL_Tracking::merge( $items2, array( 'JJD0001234567890' ), 1900000000 );
check( 'merge: a number removed by staff is dropped', 1 === count( $items3 ) && 'JJD0001234567890' === $items3[0]['tracking_number'] && array() === $added3 );
$rm = array( 'tracking_provider' => 'royal-mail', 'tracking_number' => 'ab123456789gb', 'date_shipped' => 5 );
list( $items4, $added4 ) = Envision_DHL_Tracking::merge( array( $rm ), array( '1234567890' ), 1 );
check( 'merge: another carrier row is kept unchanged beside the new DHL row', $rm === $items4[0] && '1234567890' === $items4[1]['tracking_number'] && array( '1234567890' ) === $added4 );
list( $items5, $added5 ) = Envision_DHL_Tracking::merge( array( $rm ), array(), 1 );
check( 'merge: clearing the DHL box never drops another carrier row', array( $rm ) === $items5 && array() === $added5 );
list( $items6, $added6 ) = Envision_DHL_Tracking::merge( array( $rm ), array( 'AB123456789GB' ), 1 );
check( 'merge: a number stored under another carrier is not duplicated as DHL', array( $rm ) === $items6 && array() === $added6 );
check( 'is_dhl: ours, the Shipment Tracking dhl slug and DHL Express are DHL; Royal Mail and junk are not',
	Envision_DHL_Tracking::is_dhl( array( 'custom_tracking_provider' => 'DHL' ) ) && Envision_DHL_Tracking::is_dhl( array( 'tracking_provider' => 'dhl' ) )
	&& Envision_DHL_Tracking::is_dhl( array( 'custom_tracking_provider' => 'DHL Express' ) ) && ! Envision_DHL_Tracking::is_dhl( $rm )
	&& ! Envision_DHL_Tracking::is_dhl( array( 'custom_tracking_provider' => 'dhlx' ) ) && ! Envision_DHL_Tracking::is_dhl( 'x' ) );
$o = new QA_Order();
$o->meta[ $M ] = array( $rm, array( 'custom_tracking_provider' => 'DHL', 'tracking_number' => '1234567890' ) );
check( 'numbers: only DHL rows are shown and edited', array( '1234567890' ) === Envision_DHL_Tracking::numbers( $o ) );
check( 'customer view: no DHL link for another carrier number', ! str_contains( out( fn() => Envision_DHL_Tracking::customer_view( $o ) ), 'AB123456789GB' ) );
post_save( $o, array( $F => '', $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: clearing the box keeps the other carrier row', array( $rm ) === $o->meta[ $M ] );

// save: guards
$o = new QA_Order();
post_save( $o, array( $F => '1234567890', $N => '1' ) );
check( 'save: no nonce, nothing written', array() === $o->meta && array() === $o->notes );
$o = new QA_Order();
post_save( $o, array( $F => '1234567890', $N => '1', 'woocommerce_meta_nonce' => 'bad' ) );
check( 'save: wrong nonce, nothing written', array() === $o->meta && array() === $o->notes );
$GLOBALS['qa']['can'] = false;
$o = new QA_Order();
post_save( $o, array( $F => '1234567890', $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: user without edit_shop_orders, nothing written', array() === $o->meta && array() === $o->notes );
$GLOBALS['qa']['can'] = true;
$o = new QA_Order();
post_save( $o, array( 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: field absent (other order forms), nothing touched', array() === $o->meta && 0 === $o->saves );

// save: happy path
$o = new QA_Order();
post_save( $o, array( $F => "1234567890\nJJD0001234567890", $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: two numbers stored', array( '1234567890', 'JJD0001234567890' ) === Envision_DHL_Tracking::numbers( $o ) && 1 === $o->saves );
check( 'save: one customer note listing both with links', 1 === count( $o->notes ) && 1 === $o->notes[0]['customer']
	&& str_contains( $o->notes[0]['note'], '2 parcels' ) && str_contains( $o->notes[0]['note'], 'tracking-id=JJD0001234567890' ) );
post_save( $o, array( $F => "1234567890\nJJD0001234567890", $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: re-saving the same numbers sends no second email and does not re-save', 1 === count( $o->notes ) && 1 === $o->saves );
post_save( $o, array( $F => "1234567890\nJJD0001234567890\n9876543210", $N => '', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: notify unticked stores the new number without a customer email', 3 === count( Envision_DHL_Tracking::numbers( $o ) ) && 1 === count( $o->notes ) );
post_save( $o, array( $F => "1234567890\nnot-valid!", $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: invalid token gives a private note and is not stored', array( '1234567890' ) === Envision_DHL_Tracking::numbers( $o )
	&& 0 === end( $o->notes )['customer'] && str_contains( end( $o->notes )['note'], 'NOT-VALID!' ) );
post_save( $o, array( $F => '', $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: clearing the box deletes the meta', ! array_key_exists( $M, $o->meta ) );
$o = new QA_Order();
post_save( $o, array( $F => "1234567890\\'", $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'save: slashed input is unslashed before parsing', array() === Envision_DHL_Tracking::numbers( $o ) );

// SH-3: the "on its way" email only for a paid order in processing or completed; any other status saves the number, sends nothing, tells staff
foreach ( array( 'processing' => true, 'completed' => true, 'on-hold' => false, 'pending' => false, 'failed' => false, 'cancelled' => false, 'refunded' => false ) as $status => $emails ) {
	$o = new QA_Order(); $o->status = $status;
	post_save( $o, array( $F => '1234567890', $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
	$customer = array_filter( $o->notes, fn( $n ) => 1 === $n['customer'] );
	check( "SH-3 $status: number saved, customer email " . ( $emails ? 'sent' : 'held with a private reason' ),
		array( '1234567890' ) === Envision_DHL_Tracking::numbers( $o ) && ( $emails ? 1 === count( $customer ) : ( 0 === count( $customer ) && 1 === count( $o->notes ) && str_contains( $o->notes[0]['note'], 'No "on its way" email was sent' ) ) ) );
}
$o = new QA_Order(); $o->paid = false;
post_save( $o, array( $F => '1234567890', $N => '1', 'woocommerce_meta_nonce' => 'good' ) );
check( 'SH-3 processing but not paid: no customer email', 0 === count( array_filter( $o->notes, fn( $n ) => 1 === $n['customer'] ) ) );

// output
$o = new QA_Order();
$o->meta[ $M ] = array( array( 'custom_tracking_provider' => 'DHL', 'tracking_number' => '"><script>x</script>' ), array( 'tracking_provider' => 'dhl', 'tracking_number' => '1234567890' ) );
$html = out( fn() => Envision_DHL_Tracking::customer_view( $o ) );
check( 'customer view: links each number to DHL', str_contains( $html, 'tracking-id=1234567890' ) );
check( 'customer view: stored markup is escaped', false === stripos( $html, '<script>' ) && false !== stripos( $html, '&lt;script&gt;' ) );
$html = out( fn() => Envision_DHL_Tracking::customer_view( new QA_Order() ) );
check( 'customer view: prints nothing without numbers', '' === $html );
$html = out( fn() => Envision_DHL_Tracking::admin_field( $o ) );
check( 'admin field: textarea and notify box present, markup escaped', str_contains( $html, 'name="' . $F . '"' ) && str_contains( $html, 'name="' . $N . '"' ) && false === stripos( $html, '<script>' ) );
check( 'admin/customer: tolerate a non-order', '' === out( fn() => Envision_DHL_Tracking::admin_field( null ) ) . out( fn() => Envision_DHL_Tracking::customer_view( false ) ) );

// round trip into the assistant bridge's order-status reader
list( $items ) = Envision_DHL_Tracking::merge( array(), array( 'JJD0001234567890' ), 1700000000 );
$bridged = t2x_bridge_tracking( $items );
check( 'bridge: reads the stored row as carrier DHL with the number', array( array( 'number' => 'JJD0001234567890', 'carrier' => 'DHL' ) ) === $bridged );

echo "$runs checks, $fails failed\n";
exit( $fails ? 1 : 0 );
