<?php
/**
 * Plugin Name: Envision language URLs stay dark until launch
 * Description: Polylang has Dutch and French defined, and its language home and language archives (/nl/, /fr/, /nl/shop/)
 *              answer HTTP 200 with a "Page not found" body, which search engines read as a soft 404. Until the
 *              founder launches a language, those URLs return a real 404 with noindex. Translated single pages keep
 *              Polylang's own redirect to the English page.
 *
 * Launch switch: set the option envision_language_urls_live to 1 (or add the filter envision_language_urls_live
 * returning true). Nothing else changes at launch: the language home and archives then answer as Polylang builds them.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

/**
 * True when a request for a language that has not launched must be answered with a 404.
 *
 * @param string $lang        Polylang language slug of the request ('' when none).
 * @param string $default     Default language slug.
 * @param bool   $is_singular Whether the main query is a single post/page.
 * @param bool   $is_live     Whether the language URLs have been launched.
 */
function envision_language_404_applies( string $lang, string $default, bool $is_singular, bool $is_live ): bool {
	if ( $is_live || '' === $lang || $lang === $default ) {
		return false;
	}
	return ! $is_singular;
}

add_action(
	'template_redirect',
	static function () {
		if ( is_admin() || wp_doing_ajax() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || ! function_exists( 'pll_default_language' ) ) {
			return;
		}
		$lang = get_query_var( 'lang' );
		$live = (bool) apply_filters( 'envision_language_urls_live', (bool) get_option( 'envision_language_urls_live' ) );
		if ( ! is_string( $lang ) || ! envision_language_404_applies( $lang, (string) pll_default_language(), is_singular(), $live ) ) {
			return;
		}
		global $wp_query;
		$wp_query->set_404();
		status_header( 404 );
		nocache_headers();
		header( 'X-Robots-Tag: noindex, nofollow', true );
	},
	0
);
