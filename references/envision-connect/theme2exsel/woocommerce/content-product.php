<?php
/**
 * One product in a listing: the theme's list row (not WooCommerce's grid card).
 * Overrides woocommerce/templates/content-product.php.
 *
 * @package theme2exsel
 * @version 9.4.0
 */

defined( 'ABSPATH' ) || exit;

global $product, $wp_query;

if ( empty( $product ) || ! $product->is_visible() ) {
	return;
}

if ( in_the_loop() && $wp_query->is_main_query() ) {
	$theme2exsel_pos   = theme2exsel_loop_position();
	$theme2exsel_eager = 0 === (int) $wp_query->current_post && max( 1, (int) get_query_var( 'paged' ) ) === 1;
} else {
	$theme2exsel_pos   = max( 1, (int) wc_get_loop_prop( 'loop' ) );
	$theme2exsel_eager = false;
}

echo theme2exsel_row_card_html( $product, $theme2exsel_pos, $theme2exsel_eager ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
