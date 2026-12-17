<?php
/**
 * Home page: the chosen design, otherwise the parent's.
 *
 * @package theme2exsel-designs
 */

defined( 'ABSPATH' ) || exit;

$t2xd_translated = function_exists( 'pll_current_language' ) && 'en' !== pll_current_language( 'slug' );
if ( '' === t2xd_design() || $t2xd_translated || ! function_exists( 'wc_get_products' ) ) {
	require get_template_directory() . '/front-page.php';
	return;
}

get_header();
echo '<main id="main" class="home t2xd">';
get_template_part( 'designs/' . t2xd_design() . '/home' );
// The text and forms of the page chosen as the home page.
while ( is_page() && have_posts() ) {
	the_post();
	$t2xd_text = t2xd_description();
	echo '' === $t2xd_text ? '' : '<div class="t2xd-panel entry-content">' . $t2xd_text . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cleaned by the parent gate.
	echo t2xd_forms_html(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- form plugin output.
}
if ( '' !== t2xd_seller() ) {
	echo '<p>' . esc_html( t2xd_seller() ) . '</p>';
}
echo '</main>';
get_footer();
