<?php
/**
 * Plugin Name: Envision Connect shop - suite glue (theme2exsel 2.0.0)
 * Description: The small per-store layer envisionconnect.shop needs on top of the theme2exsel 2.0.0 suite: one JSON-LD graph per
 *              page (the theme's, with Yoast's own graph off), a meta description for pages where Yoast has none, and the
 *              company line the descriptions end with. Every value comes from one facts function so another store only
 *              changes that function. Removing this file restores the previous behaviour (two graphs, no fallback description).
 *
 * Board item: SHOP Phase 2 (R19). Nothing here prices, sells or tracks anything: the shop stays quote-only (D4).
 */

defined( 'ABSPATH' ) || exit;

/**
 * The per-store facts. Keep this the only place a store name or market appears in this file.
 *
 * @return array{name:string,market:string,audience:string}
 */
function envc_suite_facts() {
	return array(
		'name'     => 'Envision Connect B.V.',
		'market'   => 'the UK and the Netherlands',
		'audience' => 'business customers',
	);
}

// One graph per page: the theme prints its own JSON-LD graph (Organization, WebSite, BreadcrumbList, Product without a price);
// Yoast's second graph repeats every node, so Yoast's is switched off.
add_filter( 'wpseo_json_ld_output', '__return_false', 99 );

// The shop writes British English and sells in the UK: the page language is en-GB (no WordPress language pack is installed,
// so the locale itself stays en_US and only the declared language changes).
add_filter(
	'language_attributes',
	static function ( $output ) {
		return preg_replace( '/lang="en-US"/', 'lang="en-GB"', (string) $output );
	},
	99
);

/**
 * A name with one closing full stop ("Envision Connect B.V." already has it).
 *
 * @param string $name Name.
 * @return string
 */
function envc_suite_sentence( $name ) {
	return '.' === substr( $name, -1 ) ? $name : $name . '.';
}

/**
 * A meta description of up to 155 characters for the page being viewed, when Yoast has none.
 *
 * @param string $text Text so far.
 * @return string
 */
function envc_suite_clip( $text ) {
	$text = trim( preg_replace( '/\s+/u', ' ', wp_strip_all_tags( (string) $text ) ) );
	if ( mb_strlen( $text, 'UTF-8' ) <= 155 ) {
		return $text;
	}
	$cut = mb_substr( $text, 0, 152, 'UTF-8' );
	// Back up to the last space so no word is cut, unless that would drop more than a third of the text.
	$base = preg_match( '/^(.*)\s\S*$/us', $cut, $m ) && mb_strlen( $m[1], 'UTF-8' ) > 90 ? $m[1] : $cut;
	return $base . '...';
}

/**
 * Build the fallback description from what the page is.
 *
 * @return string Empty when nothing sensible can be said.
 */
function envc_suite_description() {
	$f    = envc_suite_facts();
	$tail = ' Quotations for ' . $f['audience'] . ', delivered across ' . $f['market'] . '.';
	if ( is_front_page() ) {
		return envc_suite_clip( $f['name'] . ' supplies trade products to ' . $f['audience'] . ' by written quotation, delivered across ' . $f['market'] . '.' );
	}
	if ( function_exists( 'is_product' ) && is_product() ) {
		$p = function_exists( 'wc_get_product' ) ? wc_get_product( get_queried_object_id() ) : null;
		if ( $p ) {
			$title = function_exists( 'theme2exsel_product_title' ) ? theme2exsel_product_title( $p ) : $p->get_name();
			return envc_suite_clip( $title . ' from ' . envc_suite_sentence( $f['name'] ) . $tail );
		}
		return '';
	}
	if ( is_tax( array( 'product_cat', 'product_brand' ) ) ) {
		$t = get_queried_object();
		return $t && ! empty( $t->name ) ? envc_suite_clip( $t->name . ' from ' . envc_suite_sentence( $f['name'] ) . $tail ) : '';
	}
	if ( is_page() ) {
		$title = single_post_title( '', false );
		return '' !== $title ? envc_suite_clip( $title . ' - ' . envc_suite_sentence( $f['name'] ) ) : '';
	}
	return '';
}

// Only fills a gap: Yoast's own per-page description, when one exists, always wins.
add_filter(
	'wpseo_metadesc',
	static function ( $desc ) {
		return '' !== trim( (string) $desc ) ? $desc : envc_suite_description();
	},
	20
);
