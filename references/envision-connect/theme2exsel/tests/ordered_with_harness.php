<?php
/**
 * "Customers who ordered this also ordered" harness (structure v2, inc/pdp-v2.php).
 *
 * Run: php roadmap/phase2/amazon_own/theme2exsel/tests/ordered_with_harness.php
 * Loads the real inc/pdp-v2.php against minimal WordPress / WooCommerce stubs and checks:
 *   - the pair query needs at least THEME2EXSEL_V2_PAIR_MIN (5) different customers who ordered both products, in paid
 *     (completed or processing) orders with a known customer id, so one buyer's repeat orders never count twice;
 *   - no lookup table (WooCommerce analytics off) gives no row and never queries it;
 *   - the current product, excluded ids, hidden products and products failing the title gate are never shown;
 *   - the limit holds, and the 12 hour cache means a second render runs no query;
 *   - an empty pair list renders no section at all (the row stays hidden until real pairs exist).
 * Prints one line per check and a final "ORDERED WITH passed/total"; exit 1 on any failure.
 *
 * @package theme2exsel
 */

define( 'ABSPATH', __DIR__ );
define( 'HOUR_IN_SECONDS', 3600 );
$GLOBALS['t_transients'] = array();
$GLOBALS['t_products']   = array();

function add_action( ...$args ) {}
function add_filter( ...$args ) {}
function get_transient( $key ) { return $GLOBALS['t_transients'][ $key ] ?? false; }
function set_transient( $key, $value, $ttl ) { $GLOBALS['t_transients'][ $key ] = $value; $GLOBALS['t_ttl'][ $key ] = $ttl; }
function wc_get_product( $id ) { return $GLOBALS['t_products'][ $id ] ?? false; }
function get_permalink( $id ) { return 'https://shop.test/p/' . $id; }
function wp_get_attachment_image_url( $id, $size ) { return $id ? 'https://shop.test/i/' . $id . '.jpg' : ''; }
function esc_url( $u ) { return $u; }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function theme2exsel_product_title( $p ) { return $p->title; }
function theme2exsel_product_title_ok( $p ) { return 'BAD' !== $p->title; }
function theme2exsel_pdp_section( $id, $heading, $body, $note = '' ) { return '<section id="' . $id . '"><h2>' . $heading . '</h2>' . $body . '<p>' . $note . '</p></section>'; }

final class Fake_Product {
	public $title;
	private $id;
	private $visible;
	public function __construct( $id, $title = 'Product', $visible = true ) { $this->id = $id; $this->title = $title . ' ' . $id; $this->visible = $visible; if ( 'BAD' === $title ) { $this->title = 'BAD'; } }
	public function get_id() { return $this->id; }
	public function get_image_id() { return $this->id; }
	public function is_visible() { return $this->visible; }
}

final class Fake_WPDB {
	public $prefix = 'wp_';
	public $has_table = true;
	public $rows = array();
	public $queries = array();
	public function prepare( $sql, ...$args ) { return array( $sql, $args ); }
	public function get_var( $q ) { $this->queries[] = $q; return $this->has_table ? $q[1][0] : null; }
	public function get_col( $q ) { $this->queries[] = $q; return $this->rows; }
}
$GLOBALS['wpdb'] = new Fake_WPDB();

require ( getenv( 'T2X_THEME_DIR' ) ?: dirname( __DIR__ ) ) . '/inc/pdp-v2.php';

$pass  = 0;
$total = 0;
function check( $name, $ok ) {
	global $pass, $total;
	++$total;
	$pass += $ok ? 1 : 0;
	echo ( $ok ? 'PASS ' : 'FAIL ' ) . $name . "\n";
}
function reset_world( $rows, $has_table = true ) {
	$GLOBALS['t_transients'] = array();
	$GLOBALS['wpdb']->rows      = $rows;
	$GLOBALS['wpdb']->has_table = $has_table;
	$GLOBALS['wpdb']->queries   = array();
}

foreach ( array( 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 ) as $i ) {
	$GLOBALS['t_products'][ $i ] = new Fake_Product( $i );
}
$GLOBALS['t_products'][20] = new Fake_Product( 20, 'Hidden', false );
$GLOBALS['t_products'][21] = new Fake_Product( 21, 'BAD' );
$me = $GLOBALS['t_products'][1];

// 1. The query and its thresholds.
reset_world( array( '2', '3' ) );
$cards = theme2exsel_v2_ordered_with( $me );
$q     = end( $GLOBALS['wpdb']->queries );
check( 'pair minimum is five different customers', 5 === THEME2EXSEL_V2_PAIR_MIN && 5 === $q[1][1] );
check( 'query counts different customers, not orders', false !== strpos( $q[0], 'HAVING COUNT(DISTINCT s.customer_id) >= %d' ) && false === strpos( $q[0], 'COUNT(DISTINCT b.order_id)' ) );
check( 'query keeps paid orders with a known customer only', false !== strpos( $q[0], "s.status IN ('wc-completed','wc-processing') AND s.customer_id > 0" ) );
check( 'query is for this product and fetches twice the limit', 1 === $q[1][0] && 16 === $q[1][2] );
check( 'pairs come back as cards keyed by product id', array( 2, 3 ) === array_keys( $cards ) && 'https://shop.test/p/2' === $cards[2]['url'] );

// 2. No lookup table: no row and no pair query.
reset_world( array( '2' ), false );
$cards = theme2exsel_v2_ordered_with( $me );
check( 'no lookup table gives no row', array() === $cards );
check( 'no lookup table never runs the pair query', 1 === count( $GLOBALS['wpdb']->queries ) );

// 3. Filtering.
reset_world( array( '1', '2', '3', '20', '21', '99' ) );
$cards = theme2exsel_v2_ordered_with( $me, array( 3 ) );
check( 'self, excluded, hidden, title-gated and missing products are dropped', array( 2 ) === array_keys( $cards ) );

// 4. Limit.
reset_world( array( '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12' ) );
check( 'limit holds', 3 === count( theme2exsel_v2_ordered_with( $me, array(), 3 ) ) );

// 5. Cache.
reset_world( array( '2', '3' ) );
theme2exsel_v2_ordered_with( $me );
$n = count( $GLOBALS['wpdb']->queries );
theme2exsel_v2_ordered_with( $me );
check( 'second render runs no query', count( $GLOBALS['wpdb']->queries ) === $n );
check( 'pairs cached for 12 hours per product', 43200 === ( $GLOBALS['t_ttl']['t2x_v2_pairs_1'] ?? 0 ) && array( 2, 3 ) === $GLOBALS['t_transients']['t2x_v2_pairs_1'] );

// 6. Rendering.
reset_world( array() );
check( 'no pairs renders no section', '' === theme2exsel_v2_card_row( theme2exsel_v2_ordered_with( $me ), 'ordered', 'Customers who ordered this also ordered' ) );
reset_world( array( '2' ) );
$html = theme2exsel_v2_card_row( theme2exsel_v2_ordered_with( $me ), 'ordered', 'Customers who ordered this also ordered' );
check( 'pairs render the ordered section with a card', false !== strpos( $html, 'id="ordered"' ) && false !== strpos( $html, 'https://shop.test/p/2' ) );

echo "ORDERED WITH {$pass}/{$total}\n";
exit( $pass === $total ? 0 : 1 );
