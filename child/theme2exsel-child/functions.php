<?php
/**
 * theme2exsel Child functions. Add your own PHP below; the parent theme loads first.
 *
 * @package theme2exsel-child
 */

defined( 'ABSPATH' ) || exit;

/**
 * Load the child stylesheet after the parent theme's styles.
 */
function theme2exsel_child_enqueue() {
	wp_enqueue_style(
		'theme2exsel-child',
		get_stylesheet_uri(),
		array(),
		wp_get_theme()->get( 'Version' )
	);
}
add_action( 'wp_enqueue_scripts', 'theme2exsel_child_enqueue', 30 );
