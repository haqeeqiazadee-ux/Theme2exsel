<?php
/** Checkout payment heading; WooCommerce owns the methods and submission. */
defined( 'ABSPATH' ) || exit;

function theme2exsel_payment_heading() {
	if ( ! function_exists( 'get_woocommerce_currency' ) || ! theme2exsel_cart_prices_ready() ) {
		return;
	}
	$currency = strtoupper( (string) get_woocommerce_currency() );
	if ( 1 !== preg_match( '/^[A-Z]{3}$/', $currency ) ) {
		return;
	}
	echo '<div class="t2x-pay-intro"><h3 class="t2x-pay-intro__title">'
		. esc_html__( 'Payment', 'theme2exsel' )
		. '</h3><span class="t2x-pay-intro__currency">'
		. esc_html( $currency ) . '</span></div>';
}
add_action( 'woocommerce_review_order_before_payment', 'theme2exsel_payment_heading', 5 );
