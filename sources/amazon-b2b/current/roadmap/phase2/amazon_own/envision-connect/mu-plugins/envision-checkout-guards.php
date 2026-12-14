<?php
/**
 * Plugin Name: Envision Connect — checkout guards
 * Description: Two guards on the buying path. Stripe's express checkout (Apple Pay, Google Pay, Link, Amazon Pay) is not
 * started on the page of a product that cannot be bought: with no price it started at an amount of 0, which Stripe
 * rejects with a script error. A basket update below a product's minimum order is refused with the minimum-order
 * message, instead of being saved below the minimum and raised again by the next basket read.
 */

defined( 'ABSPATH' ) || exit;

/** The product shown on the current single-product page, or null on any other page. */
function envision_guard_page_product( $post = null ) {
	if ( ! function_exists( 'is_product' ) || ! is_product() ) {
		return null;
	}
	$product = wc_get_product( $post instanceof WP_Post ? $post->ID : get_queried_object_id() );
	return $product instanceof WC_Product ? $product : null;
}

/** A product can go in the basket only when it is purchasable at a positive price (the cart price guard sets both). */
function envision_guard_is_sellable( WC_Product $product ) {
	$price = $product->get_price();
	return $product->is_purchasable() && is_numeric( $price ) && (float) $price > 0;
}

/*
 * Stripe's own switch for express checkout on product pages. When it returns true the plugin neither prints the
 * button nor enqueues express-checkout.js, so Stripe is never asked for a payment sheet of 0.
 */
add_filter( 'wc_stripe_hide_payment_request_on_product_page', 'envision_guard_hide_express_checkout', 20, 2 );
function envision_guard_hide_express_checkout( $hide, $post = null ) {
	if ( $hide ) {
		return $hide;
	}
	$product = envision_guard_page_product( $post );
	return $product ? ! envision_guard_is_sellable( $product ) : $hide;
}

/** The product's minimum order: the larger of the store MOQ (ff_moq) and the min-max quantity plugin's minimum. */
function envision_guard_minimum_order( $product_id ) {
	$moq = absint( get_post_meta( $product_id, 'ff_moq', true ) );
	if ( function_exists( 'wcmmq_get_product_limits' ) && ! ( function_exists( 'wcmmq_is_product_excluded' ) && wcmmq_is_product_excluded( $product_id ) ) ) {
		$limits = wcmmq_get_product_limits( $product_id );
		$moq    = max( $moq, absint( is_array( $limits ) ? ( $limits['min_qty'] ?? 0 ) : 0 ) );
	}
	return $moq;
}

/** The quantity the basket form being processed submits for a line, else $fallback (the stored quantity). */
function envision_guard_pending_quantity( $cart_item_key, $fallback ) {
	$cart = isset( $_POST['cart'] ) && is_array( $_POST['cart'] ) ? $_POST['cart'] : array(); // phpcs:ignore WordPress.Security.NonceVerification -- WooCommerce verified its cart nonce before this filter runs
	if ( isset( $cart[ $cart_item_key ] ) && is_array( $cart[ $cart_item_key ] ) && isset( $cart[ $cart_item_key ]['qty'] ) && is_scalar( $cart[ $cart_item_key ]['qty'] ) ) {
		$qty = wp_unslash( $cart[ $cart_item_key ]['qty'] );
		return is_numeric( $qty ) ? max( 0.0, (float) $qty ) : (float) $fallback;
	}
	return (float) $fallback;
}

/*
 * The basket form accepted any quantity: the only update check (tier pricing) subtracts the line's own quantity from
 * its minimum, and the min-max plugin only warns afterwards. The basket was saved below the minimum with
 * "Cart updated.", then raised by the Store API on the next read. Refuse the update instead; 0 still removes the line.
 */
add_filter( 'woocommerce_update_cart_validation', 'envision_guard_update_below_moq', 20, 4 );
function envision_guard_update_below_moq( $passed, $cart_item_key, $values, $quantity ) {
	if ( ! $passed || (float) $quantity <= 0 || ! is_array( $values ) ) {
		return $passed;
	}
	$product_id = (int) ( $values['product_id'] ?? 0 );
	$minimum    = $product_id ? envision_guard_minimum_order( $product_id ) : 0;
	if ( $minimum < 2 ) {
		return $passed;
	}
	// The minimum counts every line of the product, as the min-max plugin's basket check does.
	$total = (float) $quantity;
	foreach ( WC()->cart->get_cart() as $key => $item ) {
		if ( $key !== $cart_item_key && (int) ( $item['product_id'] ?? 0 ) === $product_id ) {
			// A sibling line is counted at the quantity THIS form submits for it (it may be lowered or emptied in the same
			// update), not the stored one; the stored quantity only when the form carries no value for that line.
			$total += envision_guard_pending_quantity( $key, (float) $item['quantity'] );
		}
	}
	if ( $total >= $minimum ) {
		return $passed;
	}
	$product = $values['data'] ?? null;
	$name    = $product instanceof WC_Product ? $product->get_name() : get_the_title( $product_id );
	/* translators: 1: product name, 2: minimum order quantity */
	$message = sprintf( __( 'The minimum required quantity for %1$s is %2$s.', 'theme2exsel' ), esc_html( $name ), number_format_i18n( $minimum ) );
	if ( ! wc_has_notice( $message, 'error' ) ) {
		wc_add_notice( $message, 'error' );
	}
	return false;
}
