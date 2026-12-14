<?php
/**
 * Plugin Name: Envision - Help button above the quick-actions bar
 * Description: On product pages the quick-actions bar (price + Sign in / Add to basket) shows at every screen width once the
 *              buy box scrolls away, but the theme lifts the floating Help button above it only below 1100px, so on a
 *              desktop the Help button covered the bar's Sign in button (founder 2026-11-27). This lifts Help above the bar
 *              whenever the bar is showing (.sticky.is-on), at any width, and lets it drop back when the bar hides.
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'wp_head',
	static function () {
		if ( ! function_exists( 'is_product' ) || ! is_product() ) {
			return;
		}
		echo '<style id="envision-help-above-sticky">'
			. 'body.single-product .as-launch{transition:bottom .2s ease}'
			. 'body.single-product:has(.sticky.is-on) .as-launch{bottom:calc(var(--bar-h,72px) + 16px + env(safe-area-inset-bottom))}'
			. '</style>' . "\n";
	},
	99
);
