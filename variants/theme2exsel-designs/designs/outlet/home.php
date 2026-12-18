<?php
/** Outlet home: department strip, one wide lead product, then a dense five-across grid. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

$t2xd_all  = t2xd_products( 21 );
$t2xd_lead = array_shift( $t2xd_all );
if ( ! $t2xd_lead ) {
	t2xd_empty_home();
	return;
}
t2xd_departments( 't2xd-chips t2xd-strip' );
?>
<div class="t2xd-lead">
	<?php echo theme2exsel_product_image_html( $t2xd_lead, 'woocommerce_single', '(max-width:800px) 100vw, 520px', true ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
	<div>
		<p class="t2xd-kicker"><?php echo esc_html( get_bloginfo( 'name' ) ); ?></p>
		<h1><?php echo esc_html( theme2exsel_product_title( $t2xd_lead ) ); ?></h1>
		<?php echo wp_kses_post( t2xd_price( $t2xd_lead ) . t2xd_moq_html( $t2xd_lead ) ); ?>
		<?php t2xd_hero_delivery( $t2xd_lead ); ?>
		<p><a class="btn btn--primary" href="<?php echo esc_url( get_permalink( $t2xd_lead->get_id() ) ); ?>"><?php esc_html_e( 'View product', 'theme2exsel-designs' ); ?></a></p>
	</div>
</div>
<?php
t2xd_grid( array_slice( $t2xd_all, 0, max( 5, count( $t2xd_all ) - count( $t2xd_all ) % 5 ) ), __( 'All products', 'theme2exsel-designs' ) );
