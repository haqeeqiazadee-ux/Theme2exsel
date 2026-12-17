<?php
/** Trade desk product: image, specification sheet, quote panel. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

global $product;
theme2exsel_breadcrumb();
?>
<p class="t2xd-kicker"><?php echo wp_kses_post( wc_get_product_category_list( $product->get_id() ) ); ?></p>
<h1><?php echo esc_html( theme2exsel_product_title( $product ) ); ?></h1>
<div class="t2xd-sheet">
	<div class="t2xd-panel"><?php t2xd_gallery( $product ); ?></div>
	<div class="t2xd-panel"><?php t2xd_specs( $product ); ?><?php echo t2xd_description(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cleaned by the parent gate. ?></div>
	<div class="t2xd-panel t2xd-quote">
		<h2><?php esc_html_e( 'Request a quote', 'theme2exsel-designs' ); ?></h2>
		<p><?php esc_html_e( 'Quoted to order. The minimum quantity is confirmed in the quote.', 'theme2exsel-designs' ); ?></p>
		<label for="t2xd-qty"><?php esc_html_e( 'Quantity', 'theme2exsel-designs' ); ?></label>
		<input id="t2xd-qty" type="number" min="1" value="10">
		<?php echo theme2exsel_quote_button_html( $product, array( 'qty_from' => 't2xd-qty' ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
		<?php if ( '' !== t2xd_seller() ) : ?><p><?php echo esc_html( t2xd_seller() ); ?></p><?php endif; ?>
	</div>
</div>
<?php
t2xd_more( $product );
t2xd_grid( t2xd_related( $product, 4 ), __( 'Also in the catalogue', 'theme2exsel-designs' ) );
