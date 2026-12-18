<?php
/** Shopfront home: one hero product, departments, three-across cards. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

$t2xd_all  = t2xd_products( 13 );
$t2xd_hero = array_shift( $t2xd_all );
if ( ! $t2xd_hero ) {
	t2xd_empty_home();
	return;
}
?>
<div class="t2xd-stage">
	<div>
		<p class="t2xd-kicker"><?php echo esc_html( get_bloginfo( 'name' ) ); ?></p>
		<h1><?php echo esc_html( theme2exsel_product_title( $t2xd_hero ) ); ?></h1>
		<?php echo wp_kses_post( t2xd_price( $t2xd_hero ) ); ?>
		<?php t2xd_hero_delivery( $t2xd_hero ); ?>
		<p><a class="btn btn--primary" href="<?php echo esc_url( get_permalink( $t2xd_hero->get_id() ) ); ?>"><?php esc_html_e( 'View product', 'theme2exsel-designs' ); ?></a></p>
	</div>
	<?php echo theme2exsel_product_image_html( $t2xd_hero, 'woocommerce_single', '(max-width:800px) 100vw, 640px', true ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
</div>
<?php
t2xd_departments();
t2xd_grid( array_slice( $t2xd_all, 0, max( 3, count( $t2xd_all ) - count( $t2xd_all ) % 3 ) ), __( 'Products', 'theme2exsel-designs' ) );
