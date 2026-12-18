<?php
/** Finds product: full-width story band, at a glance, more like it. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

global $product;
$t2xd_price = t2xd_price( $product, 'buybox' );
$t2xd_desc  = t2xd_description();
theme2exsel_breadcrumb();
?>
<div class="t2xd-story">
	<div class="t2xd-panel"><?php t2xd_gallery( $product ); ?></div>
	<div>
		<span class="t2xd-tag"><?php echo esc_html( wp_strip_all_tags( wc_get_product_category_list( $product->get_id() ) ) ); ?></span>
		<h1><?php echo esc_html( theme2exsel_product_title( $product ) ); ?></h1>
		<?php echo wp_kses_post( $t2xd_price . t2xd_moq_html( $product, 'buybox' ) ); ?>
		<?php t2xd_buy( $product ); ?>
		<?php t2xd_product_tools(); ?>
	</div>
</div>
<h2><?php esc_html_e( 'At a glance', 'theme2exsel-designs' ); ?></h2>
<div class="t2xd-why">
	<div class="t2xd-panel"><h3><?php esc_html_e( 'Department', 'theme2exsel-designs' ); ?></h3><p><?php echo wp_kses_post( wc_get_product_category_list( $product->get_id() ) ); ?></p></div>
	<div class="t2xd-panel"><h3><?php esc_html_e( 'Availability', 'theme2exsel-designs' ); ?></h3><p><?php echo esc_html( t2xd_stock( $product ) ); ?></p></div>
	<div class="t2xd-panel"><h3><?php esc_html_e( 'Delivery', 'theme2exsel-designs' ); ?></h3><p><?php echo esc_html( t2xd_quote_only() ? __( 'Delivery is priced in your quote.', 'theme2exsel-designs' ) : t2xd_delivery( $product ) ); ?></p></div>
</div>
<?php if ( '' !== $t2xd_desc ) : ?>
	<h2><?php esc_html_e( 'About it', 'theme2exsel-designs' ); ?></h2>
	<div class="t2xd-panel"><?php echo $t2xd_desc; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cleaned by the parent gate. ?></div>
<?php
endif;
t2xd_specs( $product );
t2xd_more( $product );
t2xd_grid( t2xd_related( $product, 4 ), __( 'More like this', 'theme2exsel-designs' ) );
