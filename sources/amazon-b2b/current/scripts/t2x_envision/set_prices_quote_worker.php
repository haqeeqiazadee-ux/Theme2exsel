<?php
/**
 * Set Prices DHL quote worker (read-only). Run by set_prices.py through `wp eval-file <this> <base64 json>`.
 *
 * Input:  {"jobs": {"<product id>": [q, ...]}, "value": {"<product id>": <price ex VAT>}, "dest": {"country": "NL", "postcode": "..."}}
 * "dest" is optional (pricing v4, 2026-11-23: the Netherlands price); without it every quote goes to the UK reference postcode.
 * Output: one JSON line {"<product id>": {"<q>": total|null, "_reason": "..."}}
 *
 * Each quote is envision_dhl_quote() for a package of q units of the product to the UK reference postcode EC1A 1BB,
 * exactly as the checkout asks it, so the DHL secret never leaves the server. The value is set on the in-memory
 * product only (customs value for an unpriced product); nothing is saved. The engine's own transient cache applies.
 */

$set_prices_in = json_decode( base64_decode( (string) ( $args[0] ?? '' ) ), true );
$set_prices_out = array();
$set_prices_dest = array( 'country' => 'GB', 'postcode' => 'EC1A 1BB' );
$set_prices_want = (array) ( $set_prices_in['dest'] ?? array() );
if ( isset( $set_prices_want['country'], $set_prices_want['postcode'] ) && preg_match( '/^[A-Z]{2}$/', (string) $set_prices_want['country'] )
	&& preg_match( '/^[A-Za-z0-9 -]{3,10}$/', (string) $set_prices_want['postcode'] ) ) {   // a hyphen for PL 00-001 / PT 1100-148 (EU routes)
	$set_prices_dest = array( 'country' => (string) $set_prices_want['country'], 'postcode' => (string) $set_prices_want['postcode'] );
}
foreach ( (array) ( $set_prices_in['jobs'] ?? array() ) as $set_prices_id => $set_prices_qtys ) {
	$set_prices_key = (string) (int) $set_prices_id;
	$set_prices_product = wc_get_product( (int) $set_prices_id );
	if ( ! $set_prices_product ) {
		$set_prices_out[ $set_prices_key ] = array( '_reason' => 'no_product' );
		continue;
	}
	$set_prices_value = (float) ( $set_prices_in['value'][ $set_prices_key ] ?? 0 );
	if ( $set_prices_value > 0 ) {
		$set_prices_product->set_price( $set_prices_value );
	}
	$set_prices_row = array();
	foreach ( (array) $set_prices_qtys as $set_prices_q ) {
		$set_prices_q = (int) $set_prices_q;
		if ( $set_prices_q < 1 ) {
			continue;
		}
		$set_prices_pkg = array(
			'contents' => array( 'k' . $set_prices_key => array( 'data' => $set_prices_product, 'quantity' => $set_prices_q ) ),
			'destination' => $set_prices_dest,
		);
		if ( ! envision_dhl_lines( $set_prices_pkg ) ) {
			$set_prices_row[ (string) $set_prices_q ] = null;
			$set_prices_row['_reason'] = 'no_weight_or_price';
			continue;
		}
		$set_prices_quote = envision_dhl_quote( $set_prices_pkg );
		$set_prices_row[ (string) $set_prices_q ] = is_array( $set_prices_quote ) ? (float) $set_prices_quote['total'] : null;
		if ( ! is_array( $set_prices_quote ) ) {
			$set_prices_row['_reason'] = 'no_dhl_quote';
		}
	}
	$set_prices_out[ $set_prices_key ] = $set_prices_row;
}
echo wp_json_encode( $set_prices_out ) . "\n";
