<?php
/**
 * Plugin Name: Envision Connect — IT-only departments
 * Description: Keeps non-IT product categories out of theme2exsel's department lists (hero defaults, home cards, department strip defaults, footer, search). Products and category URLs are untouched; the categories stay browsable. Installed 2026-10-16 for envision-connect.com.
 * Version: 1.0.0
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/** Top-level category slugs that are not IT hardware and must not appear on the home page. */
function envision_non_it_department_slugs() {
	return array(
		'audio-video',
		'gaming-consoles',
		'gaming',
		'bags-backpacks',
		'consumer-other',
		'construction-supplies-tools',
		'full-size-dishwashers',
		'cd-dvd',
		'blu-ray',
		'cameras',
		'headphones',
		'microphones',
		'condenser',
		'speakers',
		'phones',
		'phones-mobiles',
		'smartwatches',
		'photo-video',
		'smart-home-iot',
		'office-supplies',
		'papers',
		'shredders',
	);
}

/**
 * The theme ships UK wording in two hard-coded strings; this store supplies the EU from the
 * Netherlands. Remap them without touching theme files (customizer-backed strings are set
 * in the Customizer instead).
 */
add_filter(
	'gettext_theme2exsel',
	function ( $translation, $text ) {
		static $map = array(
			'UK business supplier'                      => 'EU business supplier',
			'%1$s supplies UK trade buyers: %2$s. %3$s' => '%1$s supplies trade buyers across Europe: %2$s. %3$s',
		);
		return isset( $map[ $text ] ) ? $map[ $text ] : $translation;
	},
	10,
	2
);

/** The top-level ancestor slug of a product category (the term itself when it is top level). */
function envision_department_root_slug( $term_id ) {
	static $cache = array();
	$term_id = (int) $term_id;
	if ( isset( $cache[ $term_id ] ) ) {
		return $cache[ $term_id ];
	}
	$slug    = '';
	$id      = $term_id;
	$visited = array();
	while ( $id && ! isset( $visited[ $id ] ) ) {
		$visited[ $id ] = true;
		if ( isset( $cache[ $id ] ) ) {
			$slug = $cache[ $id ];
			break;
		}
		$t = get_term( $id, 'product_cat' );
		if ( ! $t || is_wp_error( $t ) ) {
			break;
		}
		$slug = (string) $t->slug;
		$id   = (int) $t->parent;
	}
	foreach ( array_keys( $visited ) as $seen ) {
		$cache[ $seen ] = $slug;
	}
	return $slug;
}

/** True only while theme2exsel's two department builders are on the call stack. */
function envision_called_from_theme_departments() {
	foreach ( debug_backtrace( DEBUG_BACKTRACE_IGNORE_ARGS, 25 ) as $frame ) {
		if ( isset( $frame['function'] ) && in_array( $frame['function'], array( 'theme2exsel_top_departments', 'theme2exsel_most_stocked' ), true ) ) {
			return true;
		}
	}
	return false;
}

/** "Toner Cartridges (Printers & Consumables)" and "Toner Cartridges" are the same shelf to a buyer. */
function envision_department_name_key( $name ) {
	$name = html_entity_decode( (string) $name, ENT_QUOTES, 'UTF-8' );
	$name = preg_replace( '/\s*\([^)]*\)\s*/', ' ', $name );
	$name = preg_replace( '/[^a-z0-9]+/', ' ', strtolower( $name ) );
	return trim( $name );
}

/**
 * theme2exsel builds its department lists from two get_terms() shapes on product_cat:
 *  - parent 0, hide_empty, ordered by count (hero defaults, home cards, strip, footer columns);
 *  - hide_empty with no parent and no orderby (theme2exsel_most_stocked(): the footer's
 *    "most stocked" leaf list).
 * Both drop every term whose top-level department is non-IT. The second also collapses leaf
 * categories that differ only by a parenthetical suffix, keeping the better-stocked one, so the
 * footer does not list the same shelf twice.
 */
add_filter(
	'get_terms',
	function ( $terms, $taxonomies, $args ) {
		if ( is_admin() || ! is_array( $terms ) || empty( $terms ) ) {
			return $terms;
		}
		$tax = (array) $taxonomies;
		if ( array( 'product_cat' ) !== array_values( $tax ) || empty( $args['hide_empty'] ) ) {
			return $terms;
		}
		// WP_Term_Query hands the filter its parsed args: 'parent' is '' when the caller did not
		// set it and 0/'0' when the caller asked for top-level terms. WooCommerce rewrites the
		// default orderby of product_cat queries to meta_value_num (its category order), so the
		// whole-taxonomy shape is recognised by what it does NOT set: no parent, no child_of,
		// no number, not count-ordered.
		$parent     = $args['parent'] ?? '';
		$orderby    = (string) ( $args['orderby'] ?? 'name' );
		$top_shape  = ( 0 === $parent || '0' === $parent ) && 'count' === $orderby;
		$leaf_shape = '' === (string) $parent && empty( $args['child_of'] ) && empty( $args['number'] ) && 'count' !== $orderby;
		if ( ! $top_shape && ! $leaf_shape ) {
			return $terms;
		}
		// The theme's queries carry no marker of their own, so bind the filter to its callers:
		// WooCommerce category widgets, facets and other plugins issue the same shapes and must
		// keep seeing every category.
		if ( ! envision_called_from_theme_departments() ) {
			return $terms;
		}
		$skip = array_flip( envision_non_it_department_slugs() );
		$kept = array();
		foreach ( $terms as $t ) {
			if ( ! is_object( $t ) || ! isset( $t->slug ) ) {
				$kept[] = $t;
				continue;
			}
			$root = $top_shape ? $t->slug : envision_department_root_slug( $t->term_id );
			if ( isset( $skip[ $root ] ) ) {
				continue;
			}
			$kept[] = $t;
		}
		if ( ! $leaf_shape ) {
			return array_values( $kept );
		}
		// Collapse duplicate leaf names: keep the one with more products.
		$parents = array();
		foreach ( $kept as $t ) {
			$parents[ (int) $t->parent ] = true;
		}
		$best = array();
		foreach ( $kept as $i => $t ) {
			if ( isset( $parents[ (int) $t->term_id ] ) ) {
				continue; // not a leaf
			}
			$key = envision_department_name_key( $t->name );
			if ( '' === $key ) {
				continue;
			}
			if ( ! isset( $best[ $key ] ) || (int) $kept[ $best[ $key ] ]->count < (int) $t->count ) {
				$best[ $key ] = $i;
			}
		}
		$winners = array_flip( $best );
		$out     = array();
		foreach ( $kept as $i => $t ) {
			$is_leaf = ! isset( $parents[ (int) $t->term_id ] );
			if ( $is_leaf && '' !== envision_department_name_key( $t->name ) && ! isset( $winners[ $i ] ) ) {
				continue;
			}
			$out[] = $t;
		}
		return array_values( $out );
	},
	10,
	3
);
