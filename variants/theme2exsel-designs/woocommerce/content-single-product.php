<?php
/**
 * Product page: the chosen design, otherwise the parent's.
 *
 * @package theme2exsel-designs
 * @version 4.0.0
 */

defined( 'ABSPATH' ) || exit;

global $product;
if ( '' === t2xd_design() || ! $product instanceof WC_Product ) {
	require get_template_directory() . '/woocommerce/content-single-product.php';
	return;
}

do_action( 'woocommerce_before_single_product' );
if ( post_password_required() ) {
	echo get_the_password_form(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- core markup.
	return;
}
echo '<div id="product-' . (int) $product->get_id() . '" ';
wc_product_class( 't2xd', $product );
echo '>';
get_template_part( 'designs/' . t2xd_design() . '/product' );
echo '</div>';
do_action( 'woocommerce_after_single_product' );
