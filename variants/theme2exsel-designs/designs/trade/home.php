<?php
/** Trade desk home: quote desk, departments, opportunities, line table. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

$t2xd_all  = t2xd_products( 16 );
$t2xd_mail = theme2exsel_mailto( __( 'Quote request', 'theme2exsel-designs' ), __( 'Part number x quantity, one per line:', 'theme2exsel-designs' ) );
?>
<div class="t2xd-desk">
	<div class="t2xd-panel">
		<h1><?php esc_html_e( 'Buy here, resell there', 'theme2exsel-designs' ); ?></h1>
		<p><?php esc_html_e( 'Add lines to your quote list, or send part numbers and quantities. We reply with a quote.', 'theme2exsel-designs' ); ?></p>
		<?php if ( $t2xd_mail ) : ?>
			<a class="btn btn--primary" href="<?php echo esc_url( $t2xd_mail, array( 'mailto' ) ); ?>"><?php esc_html_e( 'Send part numbers', 'theme2exsel-designs' ); ?></a>
		<?php endif; ?>
	</div>
	<div class="t2xd-panel">
		<h2><?php esc_html_e( 'Departments', 'theme2exsel-designs' ); ?></h2>
		<?php t2xd_departments( 't2xd-depts' ); ?>
	</div>
</div>
<?php
t2xd_grid( array_slice( $t2xd_all, 0, 4 ), __( 'Current opportunities', 'theme2exsel-designs' ) );
$t2xd_lines = array_slice( $t2xd_all, 4 );
if ( ! $t2xd_lines ) {
	return;
}
?>
<h2><?php esc_html_e( 'Wholesale lines', 'theme2exsel-designs' ); ?></h2>
<table class="t2xd-lots">
	<thead><tr><th><span class="screen-reader-text"><?php esc_html_e( 'Picture', 'theme2exsel-designs' ); ?></span></th><th><?php esc_html_e( 'Product', 'theme2exsel-designs' ); ?></th><th class="t2xd-hide"><?php esc_html_e( 'Department', 'theme2exsel-designs' ); ?></th><th><span class="screen-reader-text"><?php esc_html_e( 'Quote', 'theme2exsel-designs' ); ?></span></th></tr></thead>
	<?php foreach ( $t2xd_lines as $t2xd_p ) : ?>
		<tr>
			<td><?php echo theme2exsel_product_image_html( $t2xd_p, 'woocommerce_gallery_thumbnail', '64px' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td>
			<td><a href="<?php echo esc_url( get_permalink( $t2xd_p->get_id() ) ); ?>"><?php echo esc_html( theme2exsel_product_title( $t2xd_p ) ); ?></a></td>
			<td class="t2xd-hide"><?php echo wp_kses_post( wc_get_product_category_list( $t2xd_p->get_id() ) ); ?></td>
			<td><?php echo theme2exsel_quote_button_html( $t2xd_p, array( 'row' => true ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?></td>
		</tr>
	<?php endforeach; ?>
</table>
