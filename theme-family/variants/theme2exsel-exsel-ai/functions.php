<?php
/**
 * exsel.ai child theme of theme2exsel (P5).
 *
 * Declares the family layer; everything else is the parent plus site-profile.json.
 *
 * @package theme2exsel-exsel-ai
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'after_setup_theme',
	static function () {
		add_theme_support( 'theme2exsel-family' );
	},
	1
);
