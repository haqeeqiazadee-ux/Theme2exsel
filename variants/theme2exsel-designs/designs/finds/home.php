<?php
/** Finds home: one large find, departments, four-across cards. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

$t2xd_all  = t2xd_products( 13 );
$t2xd_hero = array_shift( $t2xd_all );
if ( ! $t2xd_hero ) {
	t2xd_empty_home();
	return;
}
$t2xd_url = get_permalink( $t2xd_hero->get_id() );
?>
<div class="t2xd-spot">
	<a href="<?php echo esc_url( $t2xd_url ); ?>" tabindex="-1" aria-hidden="true"><?php echo theme2exsel_product_image_html( $t2xd_hero, 'woocommerce_single', '(max-width:800px) 100vw, 660px', true ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></a>
	<div>
		<span class="t2xd-tag"><?php esc_html_e( 'Featured', 'theme2exsel-designs' ); ?></span>
		<h1><?php echo esc_html( theme2exsel_product_title( $t2xd_hero ) ); ?></h1>
		<?php echo wp_kses_post( t2xd_price( $t2xd_hero ) ); ?>
		<?php t2xd_hero_delivery( $t2xd_hero ); ?>
		<a class="btn btn--primary" href="<?php echo esc_url( $t2xd_url ); ?>"><?php esc_html_e( 'View product', 'theme2exsel-designs' ); ?></a>
	</div>
</div>
<?php
t2xd_departments();
t2xd_grid( array_slice( $t2xd_all, 0, max( 4, count( $t2xd_all ) - count( $t2xd_all ) % 4 ) ), __( 'More finds', 'theme2exsel-designs' ) );
