<?php
/**
 * Plugin Name: Envision Connect - store-only CSS
 * Description: Rules that belong to envision-connect.com alone and must not ship in the generic theme. Today: no quote list
 *              (founder 2026-11-08: "Envision sells online to signed-in accounts"), a rule that lived in the 1.2.5 theme.css and is
 *              not in theme2exsel 2.0.0, which other stores (a quote-only shop) use with their quote list shown. Prints nothing on any other host.
 */

defined( 'ABSPATH' ) || exit;

/** The store-only rules, one string. */
function envision_com_css(): string {
	return '.hd__act--quote,#quote-panel,[data-quote-open],li:has(>[data-quote-open]){display:none!important}';
}

add_action(
	'wp_head',
	static function () {
		if ( 'envision-connect.com' !== wp_parse_url( home_url(), PHP_URL_HOST ) ) {
			return;
		}
		echo '<style id="envision-com-css">' . envision_com_css() . "</style>\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- constant string.
	},
	99
);
