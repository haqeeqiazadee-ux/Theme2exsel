<?php
/**
 * exsel.shop child theme of theme2exsel (P10).
 *
 * Declares the family layer; everything else is the parent plus site-profile.json.
 *
 * @package theme2exsel-exsel-shop
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'after_setup_theme',
	static function () {
		add_theme_support( 'theme2exsel-family' );
	},
	1
);
