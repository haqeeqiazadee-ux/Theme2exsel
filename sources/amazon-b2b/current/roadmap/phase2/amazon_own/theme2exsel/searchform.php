<?php
/**
 * Search form: department select, input and the amber button. Product search when
 * WooCommerce is active (?s=&post_type=product&product_cat=). Unique ids per instance.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

$theme2exsel_sf_n   = isset( $GLOBALS['theme2exsel_sf_n'] ) ? (int) $GLOBALS['theme2exsel_sf_n'] + 1 : 1;
$GLOBALS['theme2exsel_sf_n'] = $theme2exsel_sf_n;
$theme2exsel_sf_id  = 'hd-cat' . ( $theme2exsel_sf_n > 1 ? '-' . $theme2exsel_sf_n : '' );
$theme2exsel_sf_wc  = theme2exsel_wc_active();
$theme2exsel_sf_cur = isset( $_GET['product_cat'] ) ? sanitize_title( wp_unslash( $_GET['product_cat'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- a read-only search.
$theme2exsel_sf_ph  = sprintf(
	/* translators: %s: site host or name */
	__( 'Search %s', 'theme2exsel' ),
	wp_parse_url( home_url(), PHP_URL_HOST ) ? preg_replace( '/^www\./', '', (string) wp_parse_url( home_url(), PHP_URL_HOST ) ) : theme2exsel_site_name()
);
?>
<form class="hd__search" role="search" action="<?php echo esc_url( function_exists( 'pll_home_url' ) ? pll_home_url() : home_url( '/' ) ); ?>" method="get">
	<?php if ( $theme2exsel_sf_wc ) : ?>
	<label class="vh" for="<?php echo esc_attr( $theme2exsel_sf_id ); ?>"><?php esc_html_e( 'Search in department', 'theme2exsel' ); ?></label><select class="hd__cat" id="<?php echo esc_attr( $theme2exsel_sf_id ); ?>" name="product_cat"><option value=""><?php esc_html_e( 'All Departments', 'theme2exsel' ); ?></option>
		<?php foreach ( theme2exsel_top_departments( 13 ) as $theme2exsel_sf_d ) : ?>
		<option value="<?php echo esc_attr( $theme2exsel_sf_d['slug'] ); ?>"<?php selected( $theme2exsel_sf_cur, $theme2exsel_sf_d['slug'] ); ?>><?php echo esc_html( $theme2exsel_sf_d['name'] ); ?></option>
		<?php endforeach; ?>
	</select>
	<?php endif; ?>
	<input type="search" name="s" value="<?php echo esc_attr( get_search_query() ); ?>" aria-label="<?php echo esc_attr( $theme2exsel_sf_ph ); ?>" placeholder="<?php echo esc_attr( $theme2exsel_sf_ph ); ?>">
	<?php if ( function_exists( 'pll_current_language' ) ) : ?>
	<input type="hidden" name="lang" value="<?php echo esc_attr( pll_current_language( 'slug' ) ); ?>">
	<?php endif; ?>
	<?php if ( $theme2exsel_sf_wc ) : ?>
	<input type="hidden" name="post_type" value="product">
	<?php endif; ?>
	<button type="submit" aria-label="<?php esc_attr_e( 'Search', 'theme2exsel' ); ?>"><?php echo theme2exsel_icon( 'search' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG. ?></button>
</form>
