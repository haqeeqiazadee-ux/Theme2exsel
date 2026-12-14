<?php
/**
 * S11 harness: runs envision_seo_quote_only_node() over the sampled live Product nodes and prints the result as JSON.
 * php envision_seo_quote_only_harness.php <envision-seo.php> <fixture.json>
 */
define( 'ABSPATH', '/' );
define( 'DAY_IN_SECONDS', 86400 );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
foreach ( array( 'mb_strlen' => 'strlen', 'mb_stripos' => 'stripos', 'mb_substr' => 'substr', 'mb_strrpos' => 'strrpos', 'mb_strtolower' => 'strtolower' ) as $mb => $plain ) {
	if ( ! function_exists( $mb ) ) {
		eval( "function $mb( \$a, ...\$r ) { return $plain( \$a, ...\$r ); }" );
	}
}
require $argv[1];
$fx  = json_decode( file_get_contents( $argv[2] ), true );
$out = array( 'quote_only' => array(), 'priced' => array() );
foreach ( array( 'quote_only', 'priced' ) as $k ) {
	foreach ( $fx[ $k ] as $node ) {
		$out[ $k ][] = envision_seo_quote_only_node( $node );
	}
}
$out['edge'] = array(
	'list_offers'  => envision_seo_quote_only_node( array( '@type' => 'Product', 'name' => 'A', 'offers' => array( array( '@type' => 'Offer', 'price' => '5', 'priceCurrency' => 'GBP' ) ) ) ),
	'empty_fields' => envision_seo_quote_only_node( array( '@type' => 'Product', 'name' => 'B', 'offers' => array(), 'review' => '', 'sku' => '', 'brand' => array( 'name' => '' ), 'description' => '', 'image' => '' ) ),
	'no_gtin'      => envision_seo_quote_only_node( array( '@type' => 'Product', 'name' => 'C', 'mpn' => 'X1', 'brand' => 'Acme' ) ),
);
echo json_encode( $out, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE );
