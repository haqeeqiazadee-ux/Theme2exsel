<?php
/**
 * theme2exsel functions and definitions.
 *
 * A standalone WordPress + WooCommerce trade-catalogue theme: Amazon's page anatomy in
 * its own design tokens, price on enquiry by default, a client-side quote list, a
 * first-party automated helper and no third-party requests of any kind.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

if ( ! defined( 'THEME2EXSEL_VERSION' ) ) {
	define( 'THEME2EXSEL_VERSION', '2.0.0' );
}
if ( ! defined( 'THEME2EXSEL_DIR' ) ) {
	define( 'THEME2EXSEL_DIR', get_template_directory() );
}
if ( ! defined( 'THEME2EXSEL_URI' ) ) {
	define( 'THEME2EXSEL_URI', get_template_directory_uri() );
}

/**
 * Theme version, for cache busting and the manifest.
 *
 * @return string
 */
function theme2exsel_version() {
	return THEME2EXSEL_VERSION;
}

$theme2exsel_includes = array(
	'inc/locale-content.php',
	'inc/setup.php',
	'inc/customizer.php',
	'inc/enqueue.php',
	'inc/dmcc-gate.php',
	'inc/dmcc.php',
	'inc/catalogue-data.php',
	'inc/template-tags.php',
	'inc/home.php',
	'inc/locale-home.php',
	'inc/product.php',
	'inc/m360.php',
	'inc/pdp-v2.php',
	'inc/category-v2.php',
	'inc/search-ai.php',
	'inc/quote.php',
	'inc/assistant.php',
	'inc/payment-presentation.php',
);
foreach ( $theme2exsel_includes as $theme2exsel_file ) {
	require_once THEME2EXSEL_DIR . '/' . $theme2exsel_file;
}
unset( $theme2exsel_includes, $theme2exsel_file );

// Search/structured data and VAT-number capture are plugin territory. In the packaged theme they ship in the
// companion plugin theme2exsel Core, which loads them before this file runs; the theme loads its own copy
// only when the plugin has not and the file is present (the development tree always has it).
foreach ( array(
	'theme2exsel_head_tags'          => 'inc/seo.php',
	'theme2exsel_vat_number_formats' => 'inc/checkout-fields.php',
) as $theme2exsel_sentinel => $theme2exsel_file ) {
	if ( ! function_exists( $theme2exsel_sentinel ) && file_exists( THEME2EXSEL_DIR . '/' . $theme2exsel_file ) ) {
		require_once THEME2EXSEL_DIR . '/' . $theme2exsel_file;
	}
}
unset( $theme2exsel_sentinel, $theme2exsel_file );

if ( ! function_exists( 'theme2exsel_canonical' ) ) {
	/**
	 * Canonical URL of the current view (fallback when the search layer is not installed).
	 *
	 * @return string
	 */
	function theme2exsel_canonical() {
		if ( is_singular() ) {
			return (string) wp_get_canonical_url();
		}
		$url = is_front_page() ? home_url( '/' ) : get_pagenum_link( max( 1, (int) get_query_var( 'paged' ) ), false );
		return (string) remove_query_arg( array( 'orderby', 'filter', 'add-to-cart' ), $url );
	}
}

// NL-LOC-THEME-G2-20260925: the locale registry (language N+1 as config). Guarded so a build
// without it (pre-registry) keeps working exactly as before.
if ( file_exists( THEME2EXSEL_DIR . '/inc/locale-registry.php' ) ) {
	require_once THEME2EXSEL_DIR . '/inc/locale-registry.php';
}
