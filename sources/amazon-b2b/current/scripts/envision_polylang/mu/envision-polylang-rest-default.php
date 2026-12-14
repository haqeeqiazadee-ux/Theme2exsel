<?php
/**
 * Plugin Name: Envision Polylang REST default language
 * Description: WooCommerce REST product lists that do not name a language return only the default language, so the
 *              stock, price and MOQ jobs (which look products up by id, SKU or page) never see a translation as a
 *              second product. A request with ?lang=<slug> (or lang=all) keeps Polylang's own behaviour.
 * Version: 1.0.0
 *
 * Deployed by scripts/envision_polylang/envision_polylang.py (apply / rest-guard).
 */

defined( 'ABSPATH' ) || exit;

/**
 * Adds the default language to a REST product query that names no language.
 *
 * @param array           $args    WP_Query arguments built by WooCommerce.
 * @param WP_REST_Request $request The REST request.
 * @return array
 */
function envision_pll_rest_default_lang( $args, $request ) {
	if ( ! function_exists( 'pll_default_language' ) || ! $request instanceof WP_REST_Request ) {
		return $args;
	}
	$asked = $request->get_param( 'lang' );
	if ( null !== $asked && '' !== $asked ) {
		if ( 'all' === $asked ) {
			$args['lang'] = '';
		}
		return $args;
	}
	$default = pll_default_language();
	if ( $default ) {
		$args['lang'] = $default;
	}
	return $args;
}
add_filter( 'woocommerce_rest_product_object_query', 'envision_pll_rest_default_lang', 20, 2 );
