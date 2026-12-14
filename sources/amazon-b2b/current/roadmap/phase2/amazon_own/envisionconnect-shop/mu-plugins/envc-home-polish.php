<?php
/**
 * Plugin Name: Envision Connect shop - home page polish
 * Description: Two layout fixes for envisionconnect.shop that the shared theme does not need on the main site:
 *              (1) department-card captions ("Kitchen & Home Appliances - 42 items") were cut with an ellipsis on one line;
 *                  they now wrap and the item count sits on its own line, so every tile name is readable in full;
 *              (2) the footer phone line sat at the far left edge, outside the footer columns; it is centred under them.
 *              CSS only. No text, number, link or claim is added. Removing this file restores the theme's own layout.
 *
 * Founder request 2 Dec 2026 (via the Master Controller): fix the shop home page.
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'wp_head',
	static function () {
		echo '<style id="envc-home-polish">'
			. '.cd__quad .cd__cap{white-space:normal;overflow:visible;text-overflow:clip;overflow-wrap:anywhere}'
			. '.cd__quad .cd__cap small{display:block}'
			. '.ft.ft--amz .ft__widgets{display:block;max-width:1060px;margin:0 auto;padding-top:0;text-align:center}'
			. '.ft.ft--amz .ft__widgets .envc-phone{margin:0}'
			. '</style>' . "\n";
	},
	99
);
