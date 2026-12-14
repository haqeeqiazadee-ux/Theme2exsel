<?php
/**
 * Phase 2 harness: a product sold from a minimum order of N units prints, in the initial HTML, the lot total ("Minimum order: N units,
 * total £X incl. VAT (£Y excl. VAT)") and its Product Offer carries that same lot total incl. VAT with the unit count in referenceQuantity.
 * php envision_seo_moq_lot_harness.php <envision-seo.php>   Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function get_theme_mod( $k ) { return 0; }
function wp_get_attachment_image_url( ...$a ) { return ''; }
function wc_get_product( $id = 0 ) { return $GLOBALS['current_product'] ?? false; }
function get_queried_object_id() { return 77; }
function absint( $v ) { return abs( (int) $v ); }
class WC_Product {
	public $meta = array();
	public function get_id() { return 77; }
	public function get_meta( $k, $single = true ) { return $this->meta[ $k ] ?? ''; }
	public function get_sku() { return 'SKU77'; }
	public function get_name() { return 'Test product'; }
}
$GLOBALS['view'] = array();
$GLOBALS['postmeta'] = array();
function get_post_meta( $id, $k, $single = true ) { return $GLOBALS['postmeta'][ $k ] ?? ''; }
function theme2exsel_price_view( $p, $ctx = 'listing', $args = array() ) { $GLOBALS['ctx'] = $ctx; return $GLOBALS['view']; }
/** WooCommerce's wc_get_price_including_tax for a taxable product, round-at-subtotal off: the tax is taken on the WHOLE line (price x qty) and rounded once. Rate is the customer's UK 20%. */
$GLOBALS['rate'] = 0.20;
if ( 'nowc' !== ( $argv[2] ?? '' ) ) {
	function wc_get_price_including_tax( $product, $args = array() ) {
		$qty = isset( $args['qty'] ) ? (float) $args['qty'] : 1; $price = isset( $args['price'] ) ? (float) $args['price'] : 0.0;
		$line = $price * $qty; $tax = round( $line * $GLOBALS['rate'], 2 );
		return round( $line + $tax, 2 );
	}
}
require $argv[1];

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function view( $net, $vat, $gross, $extra = array() ) {
	return array_merge( array( 'state' => 'price', 'presentation' => 'net_plus_vat', 'currency' => 'GBP', 'reverse_charge' => false, 'net' => array( $net ), 'vat' => $vat, 'gross' => array( $gross ) ), $extra );
}
function product( $moq ) { $p = new WC_Product(); $p->meta['ff_moq'] = $moq; $GLOBALS['postmeta']['ff_moq'] = $moq; return $p; }
/** The checkout total for one lot, worked out independently in whole pence (not by the code under test): net line + 20% of the net line, tax rounded half up once. */
function checkout_lot_total( $net_unit, $qty ) { $line = (int) round( (float) $net_unit * 100 ) * $qty; return number_format( ( $line + (int) floor( $line * 0.20 + 0.5 ) ) / 100, 2, '.', '' ); }
/** What the page's theme prints before the plugin: the ex-VAT unit offer. */
function theme_offer( $net ) {
	return array( '@type' => 'Offer', 'price' => $net, 'priceCurrency' => 'GBP', 'availability' => 'https://schema.org/InStock',
		'priceSpecification' => array( '@type' => 'UnitPriceSpecification', 'price' => $net, 'priceCurrency' => 'GBP', 'valueAddedTaxIncluded' => false ) );
}
/** The offer as the whole plugin chain produces it (incl-VAT step, lot step, eligibleQuantity step), the order envision_seo_product_node uses. */
function chain( $offer, $product, $moq ) {
	$o = envision_seo_offer_incl_vat( $offer, $product );
	$o = envision_seo_offer_moq_lot( $o, $product, $moq );
	return envision_seo_offer_min_quantity( $o, $moq );
}
/** The judge: schema price and spec price == the lot total the page prints, VAT flagged included, unit count in referenceQuantity == MOQ. */
function schema_matches_page( $offer, $text, $moq ) {
	if ( ! preg_match( '/total £([0-9,]+\.[0-9]{2}) incl\. VAT/', $text, $m ) ) { return false; }
	$printed = str_replace( ',', '', $m[1] );
	$s = $offer['priceSpecification'];
	return (string) $offer['price'] === $printed && (string) $s['price'] === $printed && true === $s['valueAddedTaxIncluded']
		&& $moq === ( $s['referenceQuantity']['value'] ?? null ) && 'C62' === ( $s['referenceQuantity']['unitCode'] ?? '' ) && 'GBP' === $offer['priceCurrency'];
}

if ( 'nowc' === ( $argv[2] ?? '' ) ) {
	$GLOBALS['view'] = view( '17.14', '3.43', '20.57' ); $pn = product( 60 );
	ok( '' === envision_seo_moq_lot_text( $pn ) && '20.57' === chain( theme_offer( '17.14' ), $pn, 60 )['price'], 'NEGATIVE CONTROL: without the WooCommerce tax function there is no lot (fail closed, unit price stays)' );
	echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "
"; exit( $fails ? 1 : 0 );
}
// MOQ 60 at 17.14 ex / 3.43 VAT / 20.57 inc per unit.
$GLOBALS['view'] = view( '17.14', '3.43', '20.57' );
$p    = product( 60 );
$text = envision_seo_moq_lot_text( $p );
ok( ', total £1,234.08 incl. VAT (£1,028.40 excl. VAT)' === $text, 'visible line: checkout total of 60 x 17.14 = 1,028.40 + 205.68 VAT = 1,234.08 (not 60 x 20.57 = 1,234.20)' );
ok( 'buybox' === $GLOBALS['ctx'], 'figures come from the buybox price view, the call the page makes' );
$out = chain( theme_offer( '17.14' ), $p, 60 );
ok( '1234.08' === $out['price'] && '1234.08' === $out['priceSpecification']['price'], 'schema price = lot total incl. VAT 1234.08 (offer and spec)' );
ok( schema_matches_page( $out, $text, 60 ), 'schema == page: lot total, VAT included, referenceQuantity 60 piece' );
ok( 60 === $out['priceSpecification']['eligibleQuantity']['minValue'], 'eligibleQuantity.minValue stays 60' );
ok( 'GBP' === $out['priceCurrency'] && 'https://schema.org/InStock' === $out['availability'], 'currency and availability untouched' );

// NEGATIVE CONTROLS: each wrong shape must fail the judge.
$phase1 = envision_seo_offer_min_quantity( envision_seo_offer_incl_vat( theme_offer( '17.14' ), $p ), 60 );
ok( false === schema_matches_page( $phase1, $text, 60 ), 'NEGATIVE CONTROL: unit price (20.57) in schema on an MOQ>1 page fails the check' );
$bad = $out; $bad['price'] = $bad['priceSpecification']['price'] = '1028.40';
ok( false === schema_matches_page( $bad, $text, 60 ), 'NEGATIVE CONTROL: lot total ex VAT in schema fails the check' );
$bad = $out; unset( $bad['priceSpecification']['referenceQuantity'] );
ok( false === schema_matches_page( $bad, $text, 60 ), 'NEGATIVE CONTROL: no unit count (referenceQuantity) fails the check' );
$bad = $out; $bad['priceSpecification']['referenceQuantity']['value'] = 6;
ok( false === schema_matches_page( $bad, $text, 60 ), 'NEGATIVE CONTROL: wrong unit count fails the check' );
$bad = $out; $bad['priceSpecification']['valueAddedTaxIncluded'] = false;
ok( false === schema_matches_page( $bad, $text, 60 ), 'NEGATIVE CONTROL: VAT flag false fails the check' );

// Rounding: 7 x 17.14 = 119.98 net, VAT 24.00 (23.996 rounded once), total 143.98 (floats must not leak).
$GLOBALS['view'] = view( '17.14', '3.43', '20.57' ); $p7 = product( 7 );
ok( ', total £143.98 incl. VAT (£119.98 excl. VAT)' === envision_seo_moq_lot_text( $p7 ), 'rounding to the penny, no float noise' );
$GLOBALS['view'] = view( '0.33', '0.07', '0.40' ); $p3 = product( 3 );
ok( ', total £1.19 incl. VAT (£0.99 excl. VAT)' === envision_seo_moq_lot_text( $p3 ), 'small amounts: 0.99 net + 0.20 VAT = 1.19, 3 x 0.40 = 1.20 would be wrong' );

// Cases that must NOT change.
$GLOBALS['view'] = view( '17.14', '3.43', '20.57' );
$p1 = product( 1 );
ok( '' === envision_seo_moq_lot_text( $p1 ) && theme_offer( '17.14' ) === envision_seo_offer_moq_lot( theme_offer( '17.14' ), $p1, 1 ), 'MOQ 1: no line, offer untouched' );
$p = product( 60 );
$GLOBALS['view'] = view( '17.14', '3.43', '20.57', array( 'reverse_charge' => true ) );
ok( '' === envision_seo_moq_lot_text( $p ), 'reverse charge: no line' );
$GLOBALS['view'] = view( '17.14', '3.43', '20.57', array( 'currency' => 'EUR' ) );
ok( '' === envision_seo_moq_lot_text( $p ), 'not GBP: no line' );
$GLOBALS['view'] = view( '17.14', '3.43', '20.57', array( 'presentation' => 'all_inclusive' ) );
ok( '' === envision_seo_moq_lot_text( $p ), 'other presentation: no line' );
$GLOBALS['view'] = view( '17.14', '3.43', '20.57', array( 'state' => 'price_on_enquiry' ) );
ok( '' === envision_seo_moq_lot_text( $p ), 'price on enquiry: no line' );
$GLOBALS['view'] = array_merge( view( '17.14', '3.43', '20.57' ), array( 'net' => array( '1', '2' ), 'gross' => array( '1.2', '2.4' ) ) );
ok( '' === envision_seo_moq_lot_text( $p ), 'a range: no line' );
$GLOBALS['view'] = view( '17.14', '0.00', '17.14' );
ok( '' === envision_seo_moq_lot_text( $p ), 'zero VAT (gross not above net): no line' );
$GLOBALS['view'] = view( '17.14', '3.43', '20.57' );
$pm = new WC_Product(); $pm->meta['ff_moq'] = 40; $GLOBALS['postmeta']['ff_moq'] = 60; // the page note prints ff_moq 40, the checkout minimum is 60
ok( '' === envision_seo_moq_lot_text( $pm ), 'ff_moq differs from the checkout minimum: no line (note and lot cannot disagree)' );
$mm = chain( theme_offer( '17.14' ), $pm, 60 );
ok( '20.57' === $mm['price'] && '20.57' === $mm['priceSpecification']['price'] && ! isset( $mm['priceSpecification']['referenceQuantity'] ), 'NEGATIVE CONTROL: ff_moq differs from the checkout minimum: the Offer is NOT lot-priced either (page and schema stay in step)' );
$GLOBALS['current_product'] = $pm;
$node = envision_seo_product_node( array( '@type' => 'Product', 'name' => 'Test product', 'description' => 'd', 'offers' => theme_offer( '17.14' ) ) );
ok( '20.57' === $node['offers']['price'] && ! isset( $node['offers']['priceSpecification']['referenceQuantity'] ), 'NEGATIVE CONTROL: same through the product node (no lot in JSON-LD while the page prints none)' );
$unit_net = theme_offer( '17.14' );
ok( $unit_net === envision_seo_offer_moq_lot( $unit_net, $p, 60 ), 'an offer still at the ex-VAT unit price (incl-VAT step did not apply) is not turned into a lot' );
ok( '' === envision_seo_moq_lot_text( new stdClass() ), 'a non-product yields no line' );

// Wiring: the product node the page emits runs the same chain (node -> incl-VAT -> lot -> eligibleQuantity).
$GLOBALS['view'] = view( '17.14', '3.43', '20.57' );
$GLOBALS['current_product'] = product( 60 );
$node = envision_seo_product_node( array( '@type' => 'Product', 'name' => 'Test product', 'description' => 'd', 'offers' => theme_offer( '17.14' ) ) );
ok( schema_matches_page( $node['offers'], envision_seo_moq_lot_text( $GLOBALS['current_product'] ), 60 ), 'product node: Offer is the lot total the page prints (wired into envision_seo_product_node)' );
$GLOBALS['current_product'] = product( 1 );
$node = envision_seo_product_node( array( '@type' => 'Product', 'name' => 'Test product', 'description' => 'd', 'offers' => theme_offer( '17.14' ) ) );
ok( '20.57' === $node['offers']['price'] && ! isset( $node['offers']['priceSpecification']['referenceQuantity'] ), 'product node, MOQ 1: unit incl-VAT price, no lot' );

// CHECKOUT PARITY (3 Dec 2026): the lot total is what WooCommerce charges for one lot, in both directions.
foreach ( array(
	array( '10.02', 60, '721.44', '721.20', 'UP: 51414 (60 x 12.02 = 721.20 on the old code, the checkout charges 721.44)' ),
	array( '17.14', 60, '1234.08', '1234.20', 'DOWN: 17.14 x 60 (old 60 x 20.57 = 1234.20, the checkout charges 1234.08)' ),
	array( '34.99', 12, '503.86', '503.88', 'DOWN: 34.99 x 12 (old 12 x 41.99 = 503.88, checkout 503.86)' ),
	array( '8.34', 30, '300.24', '300.30', 'DOWN: 8.34 x 30 (old 30 x 10.01 = 300.30, checkout 300.24)' ),
) as $row ) {
	list( $unit, $moq, , $old, $label ) = $row;
	$expected = checkout_lot_total( $unit, $moq );
	$gross_unit = number_format( round( (float) $unit * 1.2, 2 ), 2, '.', '' );
	$GLOBALS['view'] = view( $unit, number_format( (float) $gross_unit - (float) $unit, 2, '.', '' ), $gross_unit );
	$pp = product( $moq ); $t = envision_seo_moq_lot_text( $pp ); $o = chain( theme_offer( $unit ), $pp, $moq );
	$old_formula = number_format( round( $moq * (float) $gross_unit, 2 ), 2, '.', '' );
	ok( $expected === $o['price'] && $expected === $o['priceSpecification']['price'] && schema_matches_page( $o, $t, $moq ), $label . ': page, JSON-LD and checkout all ' . $expected );
	ok( $old_formula !== $expected && $old_formula !== $o['price'], 'NEGATIVE CONTROL: the old MOQ x rounded-unit-gross figure ' . $old_formula . ' is not what is printed' );
	preg_match( '/\(£([0-9,]+\.[0-9]{2}) excl\. VAT\)/', $t, $mm );
	$net_expected = number_format( (int) round( (float) $unit * 100 ) * $moq / 100, 2, '.', '' );
	ok( str_replace( ',', '', $mm[1] ) === $net_expected && number_format( (float) $expected - (float) $net_expected, 2, '.', '' ) === number_format( round( (float) $net_expected * 0.2, 2 ), 2, '.', '' ), 'ex-VAT line + 20% VAT = the printed total' );
}

echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
