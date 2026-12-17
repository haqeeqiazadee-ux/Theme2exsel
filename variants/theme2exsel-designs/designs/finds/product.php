<?php
/** Finds product: full-width story band, at a glance, phone buy bar. @package theme2exsel-designs */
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
		<?php echo wp_kses_post( $t2xd_price ); ?>
		<?php t2xd_buy( $product ); ?>
	</div>
</div>
<h2><?php esc_html_e( 'At a glance', 'theme2exsel-designs' ); ?></h2>
<div class="t2xd-why">
	<div class="t2xd-panel"><h3><?php esc_html_e( 'Department', 'theme2exsel-designs' ); ?></h3><p><?php echo wp_kses_post( wc_get_product_category_list( $product->get_id() ) ); ?></p></div>
	<div class="t2xd-panel"><h3><?php esc_html_e( 'Availability', 'theme2exsel-designs' ); ?></h3><p><?php echo esc_html( $product->is_in_stock() ? __( 'In stock', 'theme2exsel-designs' ) : __( 'Out of stock', 'theme2exsel-designs' ) ); ?></p></div>
	<div class="t2xd-panel"><h3><?php esc_html_e( 'Delivery', 'theme2exsel-designs' ); ?></h3><p><?php esc_html_e( 'Shown at checkout.', 'theme2exsel-designs' ); ?></p></div>
</div>
<?php if ( '' !== $t2xd_desc ) : ?>
	<h2><?php esc_html_e( 'About it', 'theme2exsel-designs' ); ?></h2>
	<div class="t2xd-panel"><?php echo $t2xd_desc; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cleaned by the parent gate. ?></div>
<?php
endif;
t2xd_specs( $product );
t2xd_grid( t2xd_related( $product, 4 ), __( 'More like this', 'theme2exsel-designs' ) );
if ( '' !== $t2xd_price && $product->is_purchasable() ) :
	?>
	<div class="t2xd-buybar"><?php echo wp_kses_post( $t2xd_price ); ?><a class="btn btn--primary" href="#t2xd-buy"><?php esc_html_e( 'Buy', 'theme2exsel-designs' ); ?></a></div>
<?php endif; ?>
