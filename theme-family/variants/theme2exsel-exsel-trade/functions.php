<?php
/**
 * exsel.trade child theme of theme2exsel (P9).
 *
 * Declares the family layer; everything else is the parent plus site-profile.json.
 *
 * @package theme2exsel-exsel-trade
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'after_setup_theme',
	static function () {
		add_theme_support( 'theme2exsel-family' );
	},
	1
);
