<?php
/**
 * Search results, the shop page and the other product archives (tags, attributes) in the
 * department page v2 layout (founder 2026-11-13): the same filter rail, sort, result cards and
 * live filtering (t2x_partial) as a department page, scoped to the search engine's ranked results,
 * the whole catalogue or the archive's term. Replaces the old list layout, whose sidebar only hid
 * rows already loaded on the page.
 *
 * A scope is an array:
 *   kind  'term' | 'search' | 'shop'
 *   term  WP_Term or null
 *   tax   tax_query clauses that bound the scope
 *   ids   ranked product ids (search) or null
 *   name  label for the heading and the results count
 *   base  the page URL the filters are added to (a search keeps s, post_type, product_cat)
 *   keep  the query args the base carries
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/** Most ranked search results the layout pages through (the search engine's own ceiling). */
const THEME2EXSEL_LISTV2_MAX = 1000;

/**
 * The scope of a department or brand page (also used by any product taxonomy archive).
 *
 * @param WP_Term $term Term.
 * @return array Scope.
 */
function theme2exsel_catv2_term_scope( $term ) {
	$link = get_term_link( $term );
	return array(
		'kind' => 'term',
		'term' => $term,
		'tax'  => array(
			array( 'taxonomy' => $term->taxonomy, 'field' => 'term_id', 'terms' => (int) $term->term_id, 'include_children' => 'product_cat' === $term->taxonomy ),
		),
		'ids'  => null,
		'name' => theme2exsel_term_label( $term, __( 'This department', 'theme2exsel' ) ),
		'base' => is_wp_error( $link ) ? home_url( '/' ) : $link,
		'keep' => array(),
	);
}

/**
 * The scope of a product search: the engine's ranked ids (WordPress's own search when the engine
 * has no index yet), inside the department chosen in the search bar when there is one.
 *
 * @return array|null Scope, or null for an empty query.
 */
function theme2exsel_listv2_search_scope() {
	$q = trim( (string) get_search_query( false ) );
	if ( '' === $q ) {
		return null;
	}
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- a read-only search.
	$slug = isset( $_GET['product_cat'] ) && is_string( $_GET['product_cat'] ) ? sanitize_title( wp_unslash( $_GET['product_cat'] ) ) : '';
	$dept = '' !== $slug ? get_term_by( 'slug', $slug, 'product_cat' ) : false;
	$cat  = $dept ? (int) $dept->term_id : 0;
	$meta = isset( $GLOBALS['theme2exsel_search_meta']['ids'] ) ? $GLOBALS['theme2exsel_search_meta'] : null;   // the main query already ran the engine
	$run  = $meta ? $meta : ( function_exists( 'theme2exsel_search_run' ) ? theme2exsel_search_run( $q, $cat, THEME2EXSEL_LISTV2_MAX ) : null );
	if ( null === $run ) {
		$args = array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			's'              => $q,
			'posts_per_page' => THEME2EXSEL_LISTV2_MAX,
			'fields'         => 'ids',
			'no_found_rows'  => true,
		);
		if ( $cat ) {
			$args['tax_query'] = array( array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => $cat, 'include_children' => true ) ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
		}
		$ids = get_posts( $args );
	} else {
		$ids = $run['ids'];
	}
	$keep = array( 's' => $q, 'post_type' => 'product' );
	if ( $cat ) {
		$keep['product_cat'] = $dept->slug;
	}
	$home = home_url( '/' );
	return array(
		'kind' => 'search',
		'term' => null,
		'tax'  => array(),
		'ids'  => array_slice( array_values( array_unique( array_map( 'intval', (array) $ids ) ) ), 0, THEME2EXSEL_LISTV2_MAX ),
		/* translators: %s: search words */
		'name' => sprintf( __( '“%s”', 'theme2exsel' ), theme2exsel_dmcc_clean( $q ) ),
		'base' => $home . ( false === strpos( $home, '?' ) ? '?' : '&' ) . http_build_query( $keep, '', '&', PHP_QUERY_RFC3986 ),
		'keep' => $keep,
	);
}

/**
 * The scope of this request when it is a product search, the shop page or a product archive
 * that is not a department or brand (those have the full v2 department page). Null otherwise,
 * or while the v2 layout is off.
 *
 * @return array|null
 */
function theme2exsel_listv2_scope() {
	static $memo = array();
	if ( array_key_exists( 'scope', $memo ) ) {
		return $memo['scope'];
	}
	$scope = null;
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only preview switch.
	$preview = isset( $_GET['catv2'] ) && '1' === sanitize_text_field( wp_unslash( $_GET['catv2'] ) );
	if ( ! is_admin() && theme2exsel_wc_active() && ( $preview || (bool) get_theme_mod( 't2x_catv2', false ) ) ) {
		$pts = array_filter( (array) get_query_var( 'post_type' ) );
		// A product or site-wide search (none, 'any', or a list holding product) gets the layout; a post or page search keeps its own.
		if ( is_search() ) {
			$scope = ( ! $pts || in_array( 'product', $pts, true ) || in_array( 'any', $pts, true ) ) ? theme2exsel_listv2_search_scope() : null;
		} elseif ( function_exists( 'is_shop' ) && is_shop() ) {
			// The product archive's own URL (/shop/). Not the shop page's permalink: on this store
			// that resolves to the home page, so filters and redirects would leave the shop.
			$pto   = get_post_type_object( 'product' );
			$slug  = ( $pto && is_string( $pto->has_archive ) && '' !== $pto->has_archive ) ? $pto->has_archive : '';
			$link  = '' !== $slug ? home_url( user_trailingslashit( $slug ) ) : get_post_type_archive_link( 'product' );
			$scope = array(
				'kind' => 'shop',
				'term' => null,
				'tax'  => array(),
				'ids'  => null,
				'name' => __( 'All products', 'theme2exsel' ),
				'base' => $link ? $link : home_url( '/' ),
				'keep' => array(),
			);
		} elseif ( function_exists( 'is_product_taxonomy' ) && is_product_taxonomy() && '' === theme2exsel_catv2_context() ) {
			$term  = get_queried_object();
			$scope = $term instanceof WP_Term ? theme2exsel_catv2_term_scope( $term ) : null;
		}
	}
	$memo['scope'] = $scope;
	return $scope;
}

/**
 * Does this request render the v2 results layout (page 1 of a search, the shop or a tag)?
 *
 * @return bool
 */
function theme2exsel_listv2_active() {
	return null !== theme2exsel_listv2_scope() && ! is_paged();
}

/**
 * Old list URLs of these pages (/page/N/, orderby, view) go to page 1 of the v2 layout, keeping
 * the search words and the t2x_* filters and mapping the old sort onto the v2 sort.
 */
function theme2exsel_listv2_legacy_redirect() {
	$scope = theme2exsel_listv2_scope();
	// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only view switches.
	if ( null === $scope || ! ( is_paged() || isset( $_GET['view'] ) || isset( $_GET['orderby'] ) ) ) {
		return;
	}
	$args = theme2exsel_catv2_kept_args( wp_unslash( $_GET ) );
	$old  = isset( $_GET['orderby'] ) && is_string( $_GET['orderby'] ) ? sanitize_key( wp_unslash( $_GET['orderby'] ) ) : '';
	// phpcs:enable
	$map = array( 'date' => 'newest', 'title' => 'name' );
	if ( ! isset( $args['t2x_sort'] ) && isset( $map[ $old ] ) ) {
		$args['t2x_sort'] = $map[ $old ];
	}
	$url = $args ? add_query_arg( urlencode_deep( $args ), $scope['base'] ) : $scope['base'];
	wp_safe_redirect( $url . '#cv2-results', 301 );
	exit;
}
add_action( 'template_redirect', 'theme2exsel_listv2_legacy_redirect', 4 );

/**
 * The shop page has no title of its own on this store (the tab read "- Envision Connect"): give
 * the product archive the page's heading. Applies to the SEO plugin's title and to WordPress's.
 *
 * @param string|array $title Title string (wpseo_title) or parts (document_title_parts).
 * @return string|array
 */
function theme2exsel_listv2_shop_title( $title ) {
	if ( is_admin() || is_search() || ! function_exists( 'is_shop' ) || ! is_shop() ) {
		return $title;
	}
	$label = __( 'All products', 'theme2exsel' );
	if ( is_array( $title ) ) {
		if ( empty( $title['title'] ) ) {
			$title['title'] = $label;
		}
		return $title;
	}
	$text = trim( html_entity_decode( wp_strip_all_tags( (string) $title ), ENT_QUOTES, 'UTF-8' ) );
	if ( '' === $text ) {
		return $label . ' - ' . theme2exsel_site_name();
	}
	return preg_match( '/^[\-\x{2013}\x{2014}|]/u', $text ) ? $label . ' ' . $text : $title;
}
add_filter( 'wpseo_title', 'theme2exsel_listv2_shop_title', 20 );
add_filter( 'document_title_parts', 'theme2exsel_listv2_shop_title', 20 );

/**
 * Department and brand counts for the rail, largest first. A search counts its ranked results;
 * the shop lists the top-level departments and the largest brands; a tag counts its products.
 *
 * @param array $scope Scope.
 * @return array cats (list of id, name, count), brands (name => count)
 */
function theme2exsel_listv2_facets( $scope ) {
	$btax = theme2exsel_brand_taxonomy();
	if ( 'shop' === $scope['kind'] ) {
		$cats   = array_map(
			function ( $d ) {
				return array( 'id' => (int) $d['id'], 'name' => $d['name'], 'count' => (int) $d['count'] );
			},
			theme2exsel_top_departments( 14 )
		);
		$brands = '' === $btax ? array() : theme2exsel_cached(
			'listv2_shop_brands',
			function () use ( $btax ) {
				$terms = get_terms( array( 'taxonomy' => $btax, 'hide_empty' => true, 'orderby' => 'count', 'order' => 'DESC', 'number' => 40 ) );
				$out   = array();
				foreach ( is_wp_error( $terms ) ? array() : $terms as $t ) {
					$name = html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' );
					if ( theme2exsel_identity_ok( $name, array( $name ) ) ) {
						$out[ $name ] = (int) $t->count;
					}
				}
				return array_slice( $out, 0, 30, true );
			}
		);
		return array( 'cats' => $cats, 'brands' => $brands );
	}
	if ( 'search' === $scope['kind'] ) {
		$by_id  = theme2exsel_catv2_count_terms( $scope['ids'], 'product_cat', 14, 'id' );
		$brands = '' === $btax ? array() : theme2exsel_catv2_count_terms( $scope['ids'], $btax, 30, 'name' );
	} else {
		$by_id  = 'product_cat' === $scope['term']->taxonomy ? array() : theme2exsel_catv2_term_counts( $scope['term'], 'product_cat', 14, 'id' );
		$brands = ( '' === $btax || $btax === $scope['term']->taxonomy ) ? array() : theme2exsel_catv2_term_counts( $scope['term'], $btax, 30, 'name' );
	}
	$cats = array();
	foreach ( $by_id as $id => $n ) {
		$t     = get_term( (int) $id, 'product_cat' );
		$label = ( $t && ! is_wp_error( $t ) ) ? theme2exsel_term_label( $t ) : '';
		if ( '' !== $label ) {
			$cats[] = array( 'id' => (int) $id, 'name' => $label, 'count' => (int) $n );
		}
	}
	return array( 'cats' => $cats, 'brands' => $brands );
}
