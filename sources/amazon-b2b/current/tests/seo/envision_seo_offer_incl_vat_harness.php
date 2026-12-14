<?php
/**
 * Merchant Center harness: a priced page's Product Offer carries the price INCLUDING VAT, the figure the page prints as "Total incl. VAT".
 * php envision_seo_offer_incl_vat_harness.php <envision-seo.php>   Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
$GLOBALS['view'] = array();
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function get_theme_mod( $k ) { return 0; }
function wp_get_attachment_image_url( ...$a ) { return ''; }
function theme2exsel_price_view( $p, $ctx = 'listing', $args = array() ) { $GLOBALS['ctx'] = $ctx; return $GLOBALS['view']; }
require $argv[1];

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }

/** What the page prints on the "Total incl. VAT" line: the gross of the same view (theme2exsel_price_view_html). */
function printed_incl_vat( $view ) { return (string) $view['gross'][0]; }
/** The test's judge: schema price and spec price must both equal the printed incl-VAT figure and say VAT is included. */
function schema_matches_printed( $offer, $view ) {
	return (string) $offer['price'] === printed_incl_vat( $view )
		&& (string) $offer['priceSpecification']['price'] === printed_incl_vat( $view )
		&& true === $offer['priceSpecification']['valueAddedTaxIncluded']
		&& 'GBP' === $offer['priceCurrency'];
}
function theme_offer( $price ) {
	return array(
		'@type' => 'Offer', 'price' => $price, 'priceCurrency' => 'GBP',
		'priceSpecification' => array( '@type' => 'UnitPriceSpecification', 'price' => $price, 'priceCurrency' => 'GBP', 'valueAddedTaxIncluded' => false ),
		'availability' => 'https://schema.org/InStock',
	);
}
function view( $net, $vat, $gross, $extra = array() ) {
	return array_merge( array( 'state' => 'price', 'presentation' => 'net_plus_vat', 'currency' => 'GBP', 'reverse_charge' => false, 'net' => array( $net ), 'vat' => $vat, 'gross' => array( $gross ) ), $extra );
}

// The founder's example: 211.52 ex, 42.30 VAT, 253.82 inc.
$GLOBALS['view'] = view( '211.52', '42.30', '253.82' );
$raw = theme_offer( '211.52' );
ok( false === schema_matches_printed( $raw, $GLOBALS['view'] ), 'NEGATIVE CONTROL: the theme\'s ex-VAT offer fails the check (ex-VAT number in schema must fail)' );
$out = envision_seo_offer_incl_vat( $raw, new stdClass() );
ok( '253.82' === $out['price'], 'offer price is the incl-VAT figure 253.82' );
ok( 'buybox' === $GLOBALS['ctx'], 'the view is read with the buybox context, the same call the page makes' );
ok( schema_matches_printed( $out, $GLOBALS['view'] ), 'schema price == printed incl-VAT price, spec price equal, valueAddedTaxIncluded true, GBP' );
ok( 'https://schema.org/InStock' === $out['availability'], 'availability untouched' );

// MOQ: the unit price is kept, eligibleQuantity is added after, never multiplied.
$moq = envision_seo_offer_min_quantity( $out, 5 );
ok( '253.82' === $moq['price'] && '253.82' === $moq['priceSpecification']['price'], 'MOQ 5: price stays per unit' );
ok( 5 === $moq['priceSpecification']['eligibleQuantity']['minValue'], 'MOQ 5: eligibleQuantity.minValue = 5' );

// Cases that must NOT be changed.
$GLOBALS['view'] = view( '211.52', '42.30', '253.82', array( 'reverse_charge' => true ) );
ok( '211.52' === envision_seo_offer_incl_vat( theme_offer( '211.52' ), new stdClass() )['price'], 'reverse charge: unchanged' );
$GLOBALS['view'] = view( '211.52', '42.30', '253.82', array( 'presentation' => 'all_inclusive' ) );
ok( '211.52' === envision_seo_offer_incl_vat( theme_offer( '211.52' ), new stdClass() )['price'], 'other presentation: unchanged' );
$GLOBALS['view'] = view( '211.52', '42.30', '253.82', array( 'state' => 'price_on_enquiry' ) );
ok( '211.52' === envision_seo_offer_incl_vat( theme_offer( '211.52' ), new stdClass() )['price'], 'price on enquiry: unchanged' );
$GLOBALS['view'] = view( '200.00', '40.00', '240.00' );
ok( '211.52' === envision_seo_offer_incl_vat( theme_offer( '211.52' ), new stdClass() )['price'], 'view net differs from the offer price (different source): unchanged' );
$GLOBALS['view'] = array_merge( view( '211.52', '42.30', '253.82' ), array( 'net' => array( '1.00', '2.00' ), 'gross' => array( '1.20', '2.40' ) ) );
ok( '211.52' === envision_seo_offer_incl_vat( theme_offer( '211.52' ), new stdClass() )['price'], 'a range is never turned into one price: unchanged' );
$GLOBALS['view'] = view( '211.52', '0.00', '211.52' );
ok( false === envision_seo_offer_incl_vat( theme_offer( '211.52' ), new stdClass() )['priceSpecification']['valueAddedTaxIncluded'], 'zero VAT: not claimed as VAT-inclusive' );
ok( array( '@type' => 'Thing' ) === envision_seo_quote_only_node( array( '@type' => 'Product' ) ), 'quote-only node still collapses to Thing (PR 718 untouched)' );

// Organization address carries the postcode.
$org = envision_seo_org_facts( array( '@type' => 'Organization' ) );
ok( '2288 GK' === ( $org['address']['postalCode'] ?? '' ), 'Organization address has postalCode 2288 GK' );

echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
