<?php
/**
 * Template Name: theme2exsel checkout
 * Description: Checkout on one page in the theme shell around WooCommerce's classic
 * [woocommerce_checkout]; optional PO and VAT numbers (inc/checkout-fields.php). Used
 * automatically on the checkout page (inc/setup.php) unless another template is assigned.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();

// Presentation-aware: never hardcode one destination's VAT/tax wording
// (theme2exsel_cart_prices_ready() / theme2exsel_current_presentation(), inc/price-presentation.php).
if ( theme2exsel_cart_prices_ready() ) {
	switch ( theme2exsel_current_presentation() ) {
		case 'net_plus_vat':
			$theme2exsel_answer = __( 'Your details, delivery and payment on one page. Prices excl. VAT; VAT shown separately at checkout, and delivery availability and the final total are shown below.', 'theme2exsel' );
			break;
		case 'us_tax_breakdown':
			$theme2exsel_answer = __( 'Your details, delivery and payment on one page. Sales tax calculated at checkout, and delivery availability and the final total are shown below.', 'theme2exsel' );
			break;
		default:
			$theme2exsel_answer = __( 'Your details, delivery and payment on one page. Total prices shown, and delivery availability and the final total are shown below.', 'theme2exsel' );
	}
} else {
	$theme2exsel_answer = __( 'Your details, delivery and payment on one page. Review delivery availability and the final total below.', 'theme2exsel' );
}

theme2exsel_commerce_shell( 'checkout', __( 'Checkout', 'theme2exsel' ), esc_html( $theme2exsel_answer ) );
theme2exsel_commerce_trust( array( 2, 3, 4, 7 ) );
?>
</main>
<?php
theme2exsel_assistant_slot( 'checkout' );
get_footer();
