<?php
/**
 * Plugin Name: Envision Connect — email order notes
 * Description: Adds the MOQ and delivery notes to every order email. Branding and layout stay with the Email Template Customizer templates already live on this store.
 *
 * The note hook is woocommerce_order_item_meta_end: core WooCommerce order tables and both Customizer order-item styles call it.
 * It reads only the product's public MOQ and the order's shipping. Nothing here reads a cost, because Woo holds none.
 */

defined( 'ABSPATH' ) || exit;

/** The notes for one order line. The delivery note goes on the first line only. */
function envision_email_line_notes( $item, $order ) {
	if ( ! $item instanceof WC_Order_Item_Product || ! $order instanceof WC_Order ) {
		return array();
	}
	$notes = array();
	$product = $item->get_product();
	$moq = $product ? absint( $product->get_meta( 'ff_moq', true ) ) : 0;
	if ( $moq > 1 ) {
		$notes[] = sprintf( /* translators: %d: quantity */ __( 'Minimum order: %d units.', 'theme2exsel' ), $moq );
	}
	$items = $order->get_items();
	if ( $items && (int) array_key_first( $items ) === (int) $item->get_id() && ! $order->get_shipping_method() ) {
		$notes[] = __( 'Delivery is priced by quote. We will confirm the delivered price before dispatch.', 'theme2exsel' );
	}
	return $notes;
}

add_action( 'woocommerce_order_item_meta_end', 'envision_email_line_note_output', 20, 4 );
function envision_email_line_note_output( $item_id, $item, $order, $plain_text = false ) {
	foreach ( envision_email_line_notes( $item, $order ) as $note ) {
		if ( $plain_text ) {
			echo "\n" . esc_html( $note );
		} else {
			echo '<br><small class="envision-email-note">' . esc_html( $note ) . '</small>';
		}
	}
}
