<?php
/**
 * theme2exsel functions and definitions.
 *
 * A standalone WordPress + WooCommerce trade-catalogue theme: Amazon's page anatomy in
 * Exsel's own tokens, price on enquiry by default, a client-side quote list, a
 * first-party automated helper and no third-party requests of any kind.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

if ( ! defined( 'THEME2EXSEL_VERSION' ) ) {
	define( 'THEME2EXSEL_VERSION', '1.2.5-dev' );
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
	'inc/seo.php',
	'inc/checkout-fields.php',
	'inc/payment-presentation.php',
);
foreach ( $theme2exsel_includes as $theme2exsel_file ) {
	require_once THEME2EXSEL_DIR . '/' . $theme2exsel_file;
}
unset( $theme2exsel_includes, $theme2exsel_file );

// NL-LOC-THEME-G2-20260925: the locale registry (language N+1 as config). Guarded so a build
// without it (pre-registry) keeps working exactly as before.
if ( file_exists( THEME2EXSEL_DIR . '/inc/locale-registry.php' ) ) {
	require_once THEME2EXSEL_DIR . '/inc/locale-registry.php';
}

// theme-family delta D1: the family layer for site child themes; inert unless a child declares
// add_theme_support( 'theme2exsel-family' ).
require_once THEME2EXSEL_DIR . '/inc/family.php';
