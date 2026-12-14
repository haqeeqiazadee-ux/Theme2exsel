<?php
/**
 * Template Name: theme2exsel basket
 * Description: The basket in the theme shell around WooCommerce's classic [woocommerce_cart],
 * with "Request a quote for this basket" and the trade terms. Used automatically on the cart
 * page (inc/setup.php) unless another template is assigned.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();

$theme2exsel_n     = ( function_exists( 'WC' ) && WC()->cart ) ? (int) WC()->cart->get_cart_contents_count() : 0;
if ( $theme2exsel_n ) {
	$theme2exsel_answer = __( 'Review the items in your basket.', 'theme2exsel' );
	// Presentation-aware: never hardcode one destination's VAT/tax wording
	// (theme2exsel_cart_prices_ready() / theme2exsel_current_presentation(), inc/price-presentation.php).
	if ( theme2exsel_cart_prices_ready() ) {
		switch ( theme2exsel_current_presentation() ) {
			case 'net_plus_vat':
				$theme2exsel_price_note = __( 'Prices excl. VAT; VAT shown separately at checkout, and delivery is shown here before checkout.', 'theme2exsel' );
				break;
			case 'us_tax_breakdown':
				$theme2exsel_price_note = __( 'Sales tax calculated at checkout, and delivery is shown here before checkout.', 'theme2exsel' );
				break;
			default:
				$theme2exsel_price_note = __( 'Total prices shown, and delivery is shown here before checkout.', 'theme2exsel' );
		}
	} else {
		$theme2exsel_price_note = __( 'Delivery is shown here before checkout.', 'theme2exsel' );
	}
	$theme2exsel_answer .= ' ' . $theme2exsel_price_note;
} else {
	$theme2exsel_answer = __( 'Your basket is empty. Add products from any department, or build a quote list instead.', 'theme2exsel' );
}

// "Request a quote for this basket": the basket lines as one prefilled email (no account needed).
$theme2exsel_after = '';
if ( $theme2exsel_n && '' !== theme2exsel_enquiry_email() ) {
	$theme2exsel_rows = array();
	foreach ( WC()->cart->get_cart() as $theme2exsel_item ) {
		$theme2exsel_p = isset( $theme2exsel_item['data'] ) ? $theme2exsel_item['data'] : null;
		if ( ! $theme2exsel_p ) {
			continue;
		}
		$theme2exsel_ean    = theme2exsel_product_gtin( $theme2exsel_p );
		$theme2exsel_ref    = $theme2exsel_ean ? 'EAN ' . $theme2exsel_ean : ( $theme2exsel_p->get_sku() ? 'SKU ' . $theme2exsel_p->get_sku() : '' );
		$theme2exsel_rows[] = (int) $theme2exsel_item['quantity'] . ' x ' . mb_substr( theme2exsel_product_title( $theme2exsel_p ), 0, 200 ) . ( $theme2exsel_ref ? ' (' . $theme2exsel_ref . ')' : '' );
	}
	$theme2exsel_count = count( $theme2exsel_rows );
	/* translators: %d: number of lines */
	$theme2exsel_subj  = sprintf( _n( 'Quote request for basket (%d item)', 'Quote request for basket (%d items)', $theme2exsel_count, 'theme2exsel' ), $theme2exsel_count );
	$theme2exsel_body  = implode( "\r\n", $theme2exsel_rows ) . "\r\n\r\n" . __( 'Please quote trade pricing, availability and lead time.', 'theme2exsel' )
		. "\r\n\r\n" . str_replace( "\n", "\r\n", __( "Company:\nContact name:\nDelivery postcode:\nVAT number:\nNeeded by:", 'theme2exsel' ) );
	$theme2exsel_after = '<div class="qb" id="quote-basket-box"><a class="btn btn--secondary" id="quote-basket" href="' . esc_url( theme2exsel_mailto( $theme2exsel_subj, $theme2exsel_body ), array( 'mailto' ) ) . '" rel="nofollow">'
		. esc_html__( 'Request a quote for this basket', 'theme2exsel' ) . '</a><p class="qb__note">' . esc_html__( 'We reply by email with trade pricing, availability and lead time.', 'theme2exsel' ) . '</p></div>';
}

theme2exsel_commerce_shell( 'cart', __( 'Your basket', 'theme2exsel' ), esc_html( $theme2exsel_answer ), $theme2exsel_after );
theme2exsel_commerce_trust( array( 2, 3, 6, 4 ) );
?>
</main>
<?php
theme2exsel_assistant_slot( 'cart' );
get_footer();
