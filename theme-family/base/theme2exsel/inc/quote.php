<?php
/**
 * Quote list buttons. The list itself stays client-side on the certified contract:
 * localStorage key "ff_quote_list", items {ean, title, qty}, qty 1-999 per line, coalesced by
 * EAN on read (assets/js/theme.js). PHP only prints the buttons with the product's GTIN.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * A mailto: link to the enquiry mailbox with a subject (and optional body).
 *
 * @param string $subject Subject.
 * @param string $body    Body.
 * @return string Raw URL (escape on output with esc_url( $url, array( 'mailto' ) )), or '' when
 *                there is no valid recipient - callers then render no enquiry link.
 */
function theme2exsel_mailto( $subject, $body = '' ) {
	$email = theme2exsel_enquiry_email();
	if ( '' === $email ) {
		return '';
	}
	$url = 'mailto:' . $email . '?subject=' . rawurlencode( $subject );
	if ( '' !== $body ) {
		$url .= '&body=' . rawurlencode( $body );
	}
	return $url;
}

/**
 * "Add to quote list" for a product with a GTIN; "Ask for a quote" (mailto) without one.
 *
 * @param WC_Product $product Product.
 * @param array      $args    row (bool): listing row (+1 per click); qty_from (string): input id
 *                            the quantity is read from; label (string); class (string).
 * @return string Escaped HTML.
 */
function theme2exsel_quote_button_html( $product, $args = array() ) {
	if ( ! $product ) {
		return '';
	}
	$args  = wp_parse_args(
		$args,
		array(
			'row'      => false,
			'qty_from' => '',
			'label'    => __( 'Add to quote list', 'theme2exsel' ),
			'class'    => 'btn btn--primary',
		)
	);
	$gtin  = theme2exsel_product_gtin( $product );
	$title = mb_substr( theme2exsel_product_title( $product ), 0, 200 );
	if ( $gtin ) {
		return '<button type="button" class="' . esc_attr( $args['class'] ) . ' js-quote" data-ean="' . esc_attr( $gtin ) . '" data-title="' . esc_attr( $title ) . '"'
			. ( $args['qty_from'] ? ' data-qty-from="' . esc_attr( $args['qty_from'] ) . '"' : '' ) . '>' . esc_html( $args['label'] ) . '</button>';
	}
	$sku = (string) $product->get_sku();
	/* translators: 1: product name, 2: SKU suffix */
	$subject = sprintf( __( 'Quote request: %1$s%2$s', 'theme2exsel' ), mb_substr( $title, 0, 120 ), $sku ? ' (SKU ' . $sku . ')' : '' );
	$contact = (string) apply_filters( 'theme2exsel_product_enquiry_url', theme2exsel_person_url( $subject ), $product, 'quote' );
	if ( '' === $contact ) {
		return '';
	}
	return '<a class="' . esc_attr( $args['class'] ) . '" href="' . esc_url( $contact, array( 'mailto', 'http', 'https' ) ) . '" rel="nofollow">' . esc_html__( 'Ask for a quote', 'theme2exsel' ) . '</a>';
}
