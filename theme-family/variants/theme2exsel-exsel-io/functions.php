<?php
/**
 * exsel.io child theme of theme2exsel (P8).
 *
 * Declares the family layer; everything else is the parent plus site-profile.json.
 *
 * @package theme2exsel-exsel-io
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'after_setup_theme',
	static function () {
		add_theme_support( 'theme2exsel-family' );
	},
	1
);
