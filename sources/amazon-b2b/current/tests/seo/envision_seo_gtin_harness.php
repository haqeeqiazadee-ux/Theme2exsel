<?php
/**
 * UPI M14 harness for envision-seo.php's Product node GTIN. php envision_seo_gtin_harness.php <envision-seo.php>
 * Prints one line per check and "M14 n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
define( 'DAY_IN_SECONDS', 86400 );
$G = array( 'meta' => array(), 'p' => null );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
function wp_strip_all_tags( $s ) { return strip_tags( (string) $s ); } function absint( $v ) { return abs( (int) $v ); }
function get_queried_object_id() { return 7; }
function get_post_meta( $id, $k, $s = true ) { return $GLOBALS['G']['meta'][ $k ] ?? ''; }
function envision_guard_minimum_order( $id ) { return 1; }
class WC_Product { public $n, $s; function __construct( $n, $s ) { $this->n = $n; $this->s = $s; } function get_id() { return 7; } function get_name() { return $this->n; } function get_sku() { return $this->s; } }
function wc_get_product( $id ) { return $GLOBALS['G']['p']; }
require $argv[1];

$n = 0;
$fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function gtins( $node ) { return array_intersect_key( $node, array_flip( array( 'gtin', 'gtin8', 'gtin12', 'gtin13', 'gtin14' ) ) ); }
function node_for( array $meta, array $node ) {
	$GLOBALS['G']['meta'] = $meta;
	$GLOBALS['G']['p']    = new WC_Product( 'Crucial 32GB DDR5 4800 UDIMM', 'CT32G48C40U5' );
	return envision_seo_product_node( $node + array( '@type' => 'Product', 'description' => 'x' ) );
}
$theme = array( 'gtin13' => '0649528929648' );

// Before the first M14 run (no state meta): today's behaviour, unchanged.
ok( gtins( node_for( array(), $theme ) ) === $theme, 'no UPI state: theme GTIN kept' );
ok( gtins( node_for( array( 'envision_gtin14' => '00649528929648' ), array() ) ) === array( 'gtin12' => '649528929648' ), 'no UPI state, no theme GTIN: stamp GTIN as before' );

// UPI resolved one GTIN: it wins over the theme's (contract 4.6), under the property for its real length.
ok( gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '04006381333931' ), $theme ) ) === array( 'gtin13' => '4006381333931' ), 'UPI GTIN replaces the theme GTIN (gtin13)' );
ok( gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '10614141000415' ), array() ) ) === array( 'gtin14' => '10614141000415' ), 'UPI GTIN-14 with an indicator digit stays gtin14' );
ok( gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '00000096385074' ), $theme ) ) === array( 'gtin8' => '96385074' ), 'UPI GTIN-8 published as gtin8' );
ok( gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '00012345678905' ), array() ) ) === array( 'gtin12' => '012345678905' ), 'UPI UPC-A published as gtin12' );

// UPI gives no publishable GTIN: no barcode at all, whatever the theme or the old stamp say.
foreach ( array( 'none|unknown', 'none|ambiguous', 'none|conflict', 'none|multi_gtin', 'none|no_gtin' ) as $st ) {
	$out = node_for( array( 'exsel_upi_gtin_state' => $st, 'exsel_upi_gtin14' => '', 'envision_gtin14' => '00649528929648' ), $theme + array( 'gtin' => '649528929648' ) );
	ok( array() === gtins( $out ), "state $st: no GTIN published" );
}
// A damaged value never reaches the page.
ok( array() === gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '04006381333932' ), $theme ) ), 'bad check digit: no GTIN' );
ok( array() === gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '00000000000000' ), $theme ) ), 'all zeros: no GTIN' );
ok( array() === gtins( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '4006381333931' ), $theme ) ), '13 digits in the 14-digit key: no GTIN' );
ok( array() === gtins( node_for( array( 'exsel_upi_gtin_state' => 'GTIN', 'exsel_upi_gtin14' => '04006381333931' ), $theme ) ), 'unknown state spelling: no GTIN' );

// Nothing internal leaks: no product_key, Universal ID or state text in the node.
$j = json_encode( node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '04006381333931', 'exsel_universal_id' => 'GTIN-04006381333931' ), $theme ) );
ok( false === strpos( $j, 'GTIN-' ) && false === strpos( $j, 'exsel' ) && false === strpos( $j, 'product_key' ), 'no Universal ID or internal key in the JSON-LD' );
// Other node fields are untouched.
$o = node_for( array( 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '04006381333931' ), $theme + array( 'mpn' => 'CT32G48C40U5', 'sku' => 'CT32G48C40U5' ) );
ok( 'CT32G48C40U5' === $o['mpn'] && 'CT32G48C40U5' === $o['sku'] && 'x' === $o['description'], 'mpn, sku and description untouched' );

echo "M14 " . ( $n - $fails ) . "/$n\n";
exit( $fails ? 1 : 0 );
