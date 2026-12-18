<?php
/** Shopfront product: large image beside a buy column. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

global $product;
theme2exsel_breadcrumb();
?>
<div class="t2xd-shoppdp">
	<div class="t2xd-panel"><?php t2xd_gallery( $product ); ?></div>
	<div class="t2xd-buy">
		<p class="t2xd-kicker"><?php echo wp_kses_post( wc_get_product_category_list( $product->get_id() ) ); ?></p>
		<h1><?php echo esc_html( theme2exsel_product_title( $product ) ); ?></h1>
		<?php echo wp_kses_post( t2xd_price( $product, 'buybox' ) . t2xd_moq_html( $product, 'buybox' ) ); ?>
		<?php t2xd_buy( $product ); ?>
		<?php t2xd_product_tools(); ?>
		<?php if ( '' !== t2xd_seller() ) : ?><p><?php echo esc_html( t2xd_seller() ); ?></p><?php endif; ?>
		<?php echo t2xd_description(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cleaned by the parent gate. ?>
		<?php t2xd_specs( $product ); ?>
	</div>
</div>
<?php
t2xd_more( $product );
t2xd_grid( t2xd_related( $product, 3 ), __( 'You may also like', 'theme2exsel-designs' ) );
