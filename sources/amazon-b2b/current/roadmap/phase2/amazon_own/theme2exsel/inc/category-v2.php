<?php
/**
 * Department and brand pages v2 (founder-approved design, 2026-11-10): title and intro, a left
 * filter rail, a hero, featured categories (2 x 6), six product shelves, a featured-brand banner
 * (departments only), a results grid that the rail filters live, department copy and "Back to top".
 *
 * The rail is a real GET form: changing a filter fetches the filtered results from the server
 * (same URL + t2x_partial=1, JSON) and swaps the grid in place; the URL keeps the filters, so a
 * filtered page can be shared and reloads to the same result. The old list view ("view=all",
 * "orderby", /page/N/) is retired while v2 is on: those URLs 301 to the v2 page (orderby=date and
 * orderby=title become the v2 sort), so every department and brand URL shows the same page and the
 * same working filters (founder 2026-11-13).
 *
 * No ratings, reviews, ranks, discounts or sales claims: shelves are built from facts the store
 * holds (date added, online price present, stock quantity, category, brand).
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/** Shelf length: 6 visible, the rest reached with the arrows. */
const THEME2EXSEL_CATV2_SHELF = 18;
/** Results per load. */
const THEME2EXSEL_CATV2_PER = 12;

/**
 * Is this a department (product_cat) or brand (product_brand) archive?
 *
 * @return string 'product_cat', the brand taxonomy, or ''.
 */
function theme2exsel_catv2_context() {
	if ( is_search() ) {
		return '';   // a search inside a department (?s=&product_cat=) is a search, not the department page
	}
	if ( function_exists( 'is_product_category' ) && is_product_category() ) {
		return 'product_cat';
	}
	$btax = theme2exsel_brand_taxonomy();
	if ( $btax && is_tax( $btax ) ) {
		return $btax;
	}
	return '';
}

/**
 * Is the v2 layout switched on for this department or brand archive? Theme mod t2x_catv2, or
 * ?catv2=1 to preview.
 *
 * @return bool
 */
function theme2exsel_catv2_enabled() {
	if ( '' === theme2exsel_catv2_context() ) {
		return false;
	}
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only preview switch.
	$preview = isset( $_GET['catv2'] ) && '1' === sanitize_text_field( wp_unslash( $_GET['catv2'] ) );
	return $preview || (bool) get_theme_mod( 't2x_catv2', false );
}

/**
 * Does this request render the v2 page? On and on page 1; the legacy list URLs are redirected
 * to page 1 by theme2exsel_catv2_legacy_redirect() before the template is chosen.
 *
 * @return bool
 */
function theme2exsel_catv2_active() {
	return theme2exsel_catv2_enabled() && ! is_paged();
}

/**
 * Send the old list view URLs ("view=all", "orderby", /page/N/) to the v2 page, keeping the
 * t2x_* filters and mapping the old sort onto the v2 sort.
 */
function theme2exsel_catv2_legacy_redirect() {
	// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only view switches.
	if ( ! theme2exsel_catv2_enabled() || ! ( is_paged() || isset( $_GET['view'] ) || isset( $_GET['orderby'] ) ) ) {
		return;
	}
	$term = get_queried_object();
	if ( ! $term instanceof WP_Term ) {
		return;
	}
	$link = get_term_link( $term );
	if ( is_wp_error( $link ) ) {
		return;
	}
	$args = theme2exsel_catv2_kept_args( wp_unslash( $_GET ) );
	$old  = isset( $_GET['orderby'] ) && is_string( $_GET['orderby'] ) ? sanitize_key( wp_unslash( $_GET['orderby'] ) ) : '';
	// phpcs:enable
	$map = array( 'date' => 'newest', 'title' => 'name' );
	if ( ! isset( $args['t2x_sort'] ) && isset( $map[ $old ] ) ) {
		$args['t2x_sort'] = $map[ $old ];
	}
	$url = $args ? add_query_arg( urlencode_deep( $args ), $link ) : $link;
	wp_safe_redirect( $url . '#cv2-results', 301 );
	exit;
}
add_action( 'template_redirect', 'theme2exsel_catv2_legacy_redirect', 4 );

/**
 * The preview switch and t2x_* filters of a request, sanitised, for a redirect to the v2 page.
 *
 * @param array $get Unslashed query args.
 * @return array
 */
function theme2exsel_catv2_kept_args( $get ) {
	$keep = array( 'catv2', 't2x_brand', 't2x_cat', 't2x_instock', 't2x_ready', 't2x_new', 't2x_minstock', 't2x_pmin', 't2x_pmax', 't2x_sort' );
	$args = array();
	foreach ( array_intersect_key( (array) $get, array_flip( $keep ) ) as $k => $v ) {
		if ( is_array( $v ) ) {
			$v = array_values( array_map( 'sanitize_text_field', array_filter( $v, 'is_string' ) ) );
			if ( $v ) {
				$args[ $k ] = $v;
			}
		} elseif ( is_string( $v ) && '' !== $v ) {
			$args[ $k ] = sanitize_text_field( $v );
		}
	}
	return $args;
}

/**
 * Lower-case text (mbstring when present).
 *
 * @param string $s Text.
 * @return string
 */
function theme2exsel_catv2_lower( $s ) {
	return function_exists( 'mb_strtolower' ) ? mb_strtolower( (string) $s ) : strtolower( (string) $s );
}

/**
 * One request value as a list of strings (accepts name[] arrays and comma lists).
 *
 * @param string $key Query key.
 * @return string[]
 */
function theme2exsel_catv2_list( $key ) {
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only filter.
	if ( ! isset( $_GET[ $key ] ) ) {
		return array();
	}
	$raw = wp_unslash( $_GET[ $key ] ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended, WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- sanitised below.
	$raw = is_array( $raw ) ? $raw : explode( ',', (string) $raw );
	$out = array();
	foreach ( array_slice( $raw, 0, 30 ) as $v ) {
		if ( is_string( $v ) ) {
			$v = trim( sanitize_text_field( $v ) );
			if ( '' !== $v ) {
				$out[] = $v;
			}
		}
	}
	return array_values( array_unique( $out ) );
}

/**
 * The filters in the request, validated. Price bounds only count for a signed-in buyer.
 *
 * @return array brand (names), cat (ids), instock, ready, new (days), minstock, sort ('' featured,
 *               'newest', 'name'), pmin, pmax
 */
function theme2exsel_catv2_request_filters() {
	// phpcs:disable WordPress.Security.NonceVerification.Recommended -- read-only filters.
	$num = function ( $k ) {
		if ( ! isset( $_GET[ $k ] ) || ! is_string( $_GET[ $k ] ) || ! is_numeric( $_GET[ $k ] ) ) {
			return null;
		}
		$v = (float) $_GET[ $k ];
		return ( is_finite( $v ) && $v >= 0 ) ? $v : null;
	};
	$f = array(
		'brand'    => theme2exsel_catv2_list( 't2x_brand' ),
		'cat'      => array_values( array_filter( array_map( 'absint', theme2exsel_catv2_list( 't2x_cat' ) ) ) ),
		'instock'  => isset( $_GET['t2x_instock'] ),
		'ready'    => isset( $_GET['t2x_ready'] ),
		'new'      => isset( $_GET['t2x_new'] ) ? min( 365, max( 1, absint( $_GET['t2x_new'] ) ) ) : 0,
		'minstock' => isset( $_GET['t2x_minstock'] ) ? min( 1000000, absint( $_GET['t2x_minstock'] ) ) : 0,
		'sort'     => ( isset( $_GET['t2x_sort'] ) && is_string( $_GET['t2x_sort'] ) && in_array( $_GET['t2x_sort'], array( 'newest', 'name' ), true ) ) ? sanitize_key( $_GET['t2x_sort'] ) : '',
		'pmin'     => null,
		'pmax'     => null,
	);
	// phpcs:enable
	if ( theme2exsel_show_prices() ) {   // public prices (founder 2026-11-11): filtering by price is open to guests too
		$f['pmin'] = $num( 't2x_pmin' );
		$f['pmax'] = $num( 't2x_pmax' );
		if ( null !== $f['pmin'] && null !== $f['pmax'] && $f['pmin'] > $f['pmax'] ) {
			$f['pmin'] = null;
			$f['pmax'] = null;
		}
	}
	return $f;
}

/**
 * Does the request carry any filter?
 *
 * @param array $f Filters.
 * @return bool
 */
function theme2exsel_catv2_has_filters( $f ) {
	return $f['brand'] || $f['cat'] || $f['instock'] || $f['ready'] || $f['new'] || $f['minstock'] || '' !== $f['sort'] || null !== $f['pmin'] || null !== $f['pmax'];
}

/**
 * Filters as WP_Query tax/meta/date clauses.
 *
 * @param array $f Filters.
 * @return array tax, meta, date
 */
function theme2exsel_catv2_clauses( $f ) {
	$tax  = array();
	$meta = array();
	$date = array();
	$btax = theme2exsel_brand_taxonomy();
	if ( $f['brand'] && $btax ) {
		$tax[] = array( 'taxonomy' => $btax, 'field' => 'name', 'terms' => $f['brand'] );
	}
	if ( $f['cat'] ) {
		$tax[] = array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => $f['cat'], 'include_children' => true );
	}
	if ( $f['instock'] ) {
		$meta[] = array( 'key' => '_stock_status', 'value' => 'instock' );
	}
	if ( $f['minstock'] ) {
		$meta[] = array( 'key' => '_stock', 'value' => $f['minstock'], 'type' => 'NUMERIC', 'compare' => '>=' );
	}
	if ( $f['ready'] ) {
		$meta[] = array( 'key' => '_price', 'value' => '', 'compare' => '!=' );
	}
	if ( null !== $f['pmin'] ) {
		$meta[] = array( 'key' => '_price', 'value' => $f['pmin'], 'type' => 'DECIMAL(12,2)', 'compare' => '>=' );
	}
	if ( null !== $f['pmax'] ) {
		$meta[] = array( 'key' => '_price', 'value' => $f['pmax'], 'type' => 'DECIMAL(12,2)', 'compare' => '<=' );
	}
	if ( $f['new'] ) {
		$date[] = array( 'after' => $f['new'] . ' days ago', 'inclusive' => true );
	}
	return array( 'tax' => $tax, 'meta' => $meta, 'date' => $date );
}

/**
 * The same filters on the full listing (view=all, /page/N/) of a department or brand.
 *
 * @param WP_Query $q Query.
 */
function theme2exsel_catv2_filters( $q ) {
	if ( is_admin() || ! $q->is_main_query() ) {
		return;
	}
	$btax = theme2exsel_brand_taxonomy();
	if ( ! $q->is_tax( 'product_cat' ) && ! ( $btax && $q->is_tax( $btax ) ) ) {
		return;
	}
	$c = theme2exsel_catv2_clauses( theme2exsel_catv2_request_filters() );
	if ( $c['tax'] ) {
		$q->set( 'tax_query', array_merge( (array) $q->get( 'tax_query' ), $c['tax'] ) ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
	}
	if ( $c['meta'] ) {
		$q->set( 'meta_query', array_merge( (array) $q->get( 'meta_query' ), $c['meta'] ) ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
	}
	if ( $c['date'] ) {
		$q->set( 'date_query', $c['date'] );
	}
}
add_action( 'pre_get_posts', 'theme2exsel_catv2_filters', 20 );

/**
 * Brand counts for a department, largest first (names that fail the identity gate left out).
 *
 * @param WP_Term $term Department.
 * @return array name => count
 */
function theme2exsel_catv2_brands( $term ) {
	$tax = theme2exsel_brand_taxonomy();
	if ( '' === $tax || 'product_cat' !== $term->taxonomy ) {
		return array();
	}
	return theme2exsel_catv2_term_counts( $term, $tax, 30, 'name' );
}

/**
 * Counts of another taxonomy's terms over the products of a term (e.g. brands in a department,
 * departments of a brand), largest first.
 *
 * @param WP_Term $term  Context term.
 * @param string  $tax   Taxonomy to count.
 * @param int     $limit How many.
 * @param string  $key   'name' (brand names) or 'id' (term ids).
 * @return array key => count
 */
function theme2exsel_catv2_term_counts( $term, $tax, $limit, $key ) {
	$ids    = get_posts(
		array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			'posts_per_page' => -1,
			'fields'         => 'ids',
			'no_found_rows'  => true,
			'tax_query'      => array( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
				array( 'taxonomy' => $term->taxonomy, 'field' => 'term_id', 'terms' => (int) $term->term_id, 'include_children' => 'product_cat' === $term->taxonomy ),
				array( 'taxonomy' => 'product_visibility', 'field' => 'name', 'terms' => array( 'exclude-from-catalog' ), 'operator' => 'NOT IN' ),
			),
		)
	);
	return theme2exsel_catv2_count_terms( $ids, $tax, $limit, $key );
}

/**
 * Counts of a taxonomy's terms over a list of products, largest first.
 *
 * @param int[]  $ids   Product ids.
 * @param string $tax   Taxonomy to count.
 * @param int    $limit How many.
 * @param string $key   'name' (brand names) or 'id' (term ids).
 * @return array key => count
 */
function theme2exsel_catv2_count_terms( $ids, $tax, $limit, $key ) {
	$counts = array();
	foreach ( array_chunk( (array) $ids, 500 ) as $chunk ) {
		$rows = wp_get_object_terms( $chunk, $tax, array( 'fields' => 'all_with_object_id' ) );
		if ( is_wp_error( $rows ) ) {
			continue;
		}
		foreach ( $rows as $row ) {
			if ( 'name' === $key ) {
				$k = html_entity_decode( $row->name, ENT_QUOTES, 'UTF-8' );
				if ( ! theme2exsel_identity_ok( $k, array( $k ) ) ) {
					continue;
				}
			} else {
				$k = (int) $row->term_id;
			}
			$counts[ $k ] = isset( $counts[ $k ] ) ? $counts[ $k ] + 1 : 1;
		}
	}
	arsort( $counts );
	return array_slice( $counts, 0, $limit, true );
}

/**
 * Stylesheet and the page script, only where the layout renders.
 */
function theme2exsel_catv2_enqueue() {
	if ( ! theme2exsel_catv2_active() && ! is_page( 'brands' ) && ! theme2exsel_listv2_active() ) {
		return;
	}
	$css = 'assets/css/category-v2.css';
	$js  = 'assets/js/category-v2.js';
	wp_enqueue_style( 'theme2exsel-catv2', THEME2EXSEL_URI . '/' . $css, array( 'theme2exsel' ), (string) filemtime( THEME2EXSEL_DIR . '/' . $css ) );
	wp_enqueue_script( 'theme2exsel-catv2', THEME2EXSEL_URI . '/' . $js, array(), (string) filemtime( THEME2EXSEL_DIR . '/' . $js ), array( 'in_footer' => true, 'strategy' => 'defer' ) );
}
add_action( 'wp_enqueue_scripts', 'theme2exsel_catv2_enqueue', 20 );

/**
 * Product ids for a department or brand (published, visible, with a photo) matching extra args.
 *
 * @param WP_Term|int $term  Context term (an int is a product_cat id).
 * @param array       $extra WP_Query args merged in (tax_query / meta_query are appended).
 * @param int         $limit How many.
 * @return int[]
 */
function theme2exsel_catv2_ids( $term, $extra, $limit = THEME2EXSEL_CATV2_SHELF ) {
	$tid = is_object( $term ) ? (int) $term->term_id : (int) $term;
	$tx  = is_object( $term ) ? $term->taxonomy : 'product_cat';
	$tax = array(
		array( 'taxonomy' => $tx, 'field' => 'term_id', 'terms' => $tid, 'include_children' => 'product_cat' === $tx ),
		array( 'taxonomy' => 'product_visibility', 'field' => 'name', 'terms' => array( 'exclude-from-catalog' ), 'operator' => 'NOT IN' ),
	);
	$meta = array( array( 'key' => '_thumbnail_id', 'compare' => 'EXISTS' ) );
	if ( isset( $extra['tax_query'] ) ) {
		$tax = array_merge( $tax, $extra['tax_query'] );
		unset( $extra['tax_query'] );
	}
	if ( isset( $extra['meta_query'] ) ) {
		$meta = array_merge( $meta, $extra['meta_query'] );
		unset( $extra['meta_query'] );
	}
	$args = array_merge(
		array(
			'post_type'           => 'product',
			'post_status'         => 'publish',
			'posts_per_page'      => (int) $limit,
			'fields'              => 'ids',
			'no_found_rows'       => true,
			'ignore_sticky_posts' => true,
			'orderby'             => 'date',
			'order'               => 'DESC',
		),
		$extra
	);
	$args['tax_query']  = $tax; // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
	$args['meta_query'] = $meta; // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
	$q = new WP_Query( $args );
	return array_map( 'intval', (array) $q->posts );
}

/**
 * Everything above the results for one department or brand, cached with the catalogue cache.
 *
 * @param WP_Term $term Department or brand.
 * @return array
 */
function theme2exsel_catv2_data( $term ) {
	$tid = (int) $term->term_id;
	return theme2exsel_cached(
		'catv2f_' . $term->taxonomy . '_' . $tid,
		function () use ( $term, $tid ) {
			$is_cat   = 'product_cat' === $term->taxonomy;
			$btax     = theme2exsel_brand_taxonomy();
			$link     = get_term_link( $term );
			$name     = theme2exsel_term_label( $term );
			$brands   = theme2exsel_catv2_brands( $term );
			$children = array();
			if ( $is_cat ) {
				foreach ( theme2exsel_child_departments( $tid ) as $c ) {
					$children[] = array( 'id' => (int) $c->term_id, 'name' => theme2exsel_term_label( $c ), 'url' => get_term_link( $c ), 'count' => theme2exsel_term_count( $c ), 'img' => theme2exsel_term_image( $c->term_id ) );
				}
			} else {
				foreach ( theme2exsel_catv2_term_counts( $term, 'product_cat', 40, 'id' ) as $cid => $n ) {
					$c = get_term( $cid, 'product_cat' );
					if ( ! $c || is_wp_error( $c ) || '' === theme2exsel_term_label( $c ) ) {
						continue;
					}
					$img       = theme2exsel_catv2_ids( $term, array( 'tax_query' => array( array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => (int) $cid ) ) ), 1 );
					$children[] = array( 'id' => (int) $cid, 'name' => theme2exsel_term_label( $c ), 'url' => add_query_arg( 't2x_cat', (int) $cid, $link ), 'count' => (int) $n, 'img' => $img ? (int) get_post_thumbnail_id( $img[0] ) : 0 );
					if ( count( $children ) >= 20 ) {
						break;
					}
				}
			}
			$circles = array();
			foreach ( $children as $c ) {
				if ( count( $circles ) >= 12 ) {
					break;
				}
				$circles[] = array( 'name' => $c['name'], 'url' => $c['url'], 'img' => $c['img'] );
			}
			foreach ( array_keys( $brands ) as $b ) {
				if ( count( $circles ) >= 12 || ! $btax ) {
					break;
				}
				$ids = theme2exsel_catv2_ids( $term, array( 'tax_query' => array( array( 'taxonomy' => $btax, 'field' => 'name', 'terms' => array( $b ) ) ) ), 1 );
				if ( $ids ) {
					$circles[] = array( 'name' => $b, 'url' => add_query_arg( 't2x_brand', $b, $link ), 'img' => (int) get_post_thumbnail_id( $ids[0] ) );
				}
			}
			$acc_terms = array();
			foreach ( $children as $c ) {
				if ( preg_match( '/accessor|cable|adapter|module|transceiver|spare|mount|bracket|kit|part/i', $c['name'] ) ) {
					$acc_terms[] = (int) $c['id'];
				}
			}
			$acc_terms = array_slice( $acc_terms, 0, 30 );
			$acc       = $acc_terms ? theme2exsel_catv2_ids( $term, array( 'tax_query' => array( array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => $acc_terms ) ) ) ) : array();
			$picks     = array_map( 'intval', array_filter( explode( ',', (string) get_term_meta( $tid, 't2x_picks', true ) ) ) );
			if ( ! $picks ) {
				$top   = array_slice( array_keys( $brands ), 0, 3 );
				$picks = ( $top && $btax ) ? theme2exsel_catv2_ids( $term, array( 'orderby' => 'title', 'order' => 'ASC', 'tax_query' => array( array( 'taxonomy' => $btax, 'field' => 'name', 'terms' => $top ) ) ) ) : theme2exsel_catv2_ids( $term, array( 'orderby' => 'title', 'order' => 'ASC' ) );
			}
			$qty   = theme2exsel_catv2_ids( $term, array( 'orderby' => 'title', 'order' => 'ASC', 'meta_query' => array( array( 'key' => '_stock', 'value' => 100, 'type' => 'NUMERIC', 'compare' => '>=' ) ) ) );
			$spot  = $children ? $children[0] : null;
			$promo = null;
			if ( $is_cat && $btax ) {
				foreach ( array_keys( $brands ) as $b ) {
					$ids = theme2exsel_catv2_ids( $term, array( 'meta_key' => '_stock', 'orderby' => 'meta_value_num', 'order' => 'DESC', 'tax_query' => array( array( 'taxonomy' => $btax, 'field' => 'name', 'terms' => array( $b ) ) ) ), 1 ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_key
					if ( $ids ) {
						$bt    = get_term_by( 'name', $b, $btax );
						$promo = array( 'brand' => $b, 'product' => $ids[0], 'url' => $bt ? get_term_link( $bt ) : add_query_arg( 't2x_brand', $b, $link ) );
						break;
					}
				}
			}
			$spot_ids = array();
			if ( $spot ) {
				$spot_ids = theme2exsel_catv2_ids( $term, array( 'orderby' => 'title', 'order' => 'ASC', 'tax_query' => array( array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => (int) $spot['id'] ) ) ) );
			}
			return array(
				'children' => $children,
				'brands'   => $brands,
				'stocked'  => theme2exsel_catv2_ids( $term, array( 'meta_key' => '_stock', 'orderby' => 'meta_value_num', 'order' => 'DESC' ), 2 ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_key
				'circles'  => $circles,
				'shelves'  => array(
					array( 'id' => 'ready', 'title' => __( 'Ready to order online', 'theme2exsel' ), 'ids' => theme2exsel_catv2_ids( $term, array( 'meta_query' => array( array( 'key' => '_price', 'value' => '', 'compare' => '!=' ) ) ) ), 'more' => array( 't2x_ready' => 1 ) ),
					array( 'id' => 'new', 'title' => __( 'New to our range', 'theme2exsel' ), 'ids' => theme2exsel_catv2_ids( $term, array() ), 'more' => array( 't2x_sort' => 'newest' ) ),
					array( 'id' => 'acc', 'title' => __( 'Accessories and spares', 'theme2exsel' ), 'ids' => $acc, 'more' => array( 't2x_cat' => implode( ',', $acc_terms ) ) ),
					/* translators: %s: department or brand */
					array( 'id' => 'picks', 'title' => sprintf( $is_cat ? __( 'Our picks in %s', 'theme2exsel' ) : __( 'Our picks from %s', 'theme2exsel' ), $name ), 'ids' => $picks, 'more' => array() ),
					array( 'id' => 'qty', 'title' => __( 'Available in quantity', 'theme2exsel' ), 'ids' => $qty, 'more' => array( 't2x_minstock' => 100 ) ),
					/* translators: %s: sub-department */
					array( 'id' => 'spot', 'title' => $spot ? sprintf( __( 'Spotlight: %s', 'theme2exsel' ), $spot['name'] ) : '', 'ids' => $spot_ids, 'more' => $spot ? array( 't2x_cat' => (int) $spot['id'] ) : array() ),
				),
				'promo'    => $promo,
			);
		}
	);
}

/**
 * The minimum the store enforces for a product: the Set Prices MOQ when the product has an online
 * price (ff_moq), and the WooCommerce Min/Max Quantities rule (minimum_allowed_quantity) when the
 * product carries one. 0 when neither applies: the card then states no minimum.
 *
 * @param WC_Product $p Product.
 * @return int
 */
function theme2exsel_catv2_min_order( $p ) {
	$moq = '' !== (string) $p->get_price() ? absint( $p->get_meta( 'ff_moq', true ) ) : 0;
	$mmq = 'yes' === (string) $p->get_meta( 'min_max_rules', true ) ? absint( $p->get_meta( 'minimum_allowed_quantity', true ) ) : 0;
	$min = max( $moq, $mmq );
	return $min > 1 ? $min : 0;
}

/**
 * The buy line for a card: price for a priced viewer, "Sign in for price" for a guest when an
 * online price exists, else the quote button.
 *
 * @param WC_Product $product Product.
 * @return string Escaped HTML.
 */
function theme2exsel_catv2_cta( $product ) {
	// A priced card shows its price; a quote-only card shows the quote button alone (founder 2026-12-02: "Price on
	// enquiry" and "Ask for a quote" said the same thing twice). The words stay in the page for screen readers.
	if ( theme2exsel_product_has_price( $product, 'listing' ) ) {
		return '<p class="cv2-price">' . theme2exsel_price_or_enquiry_html( $product, 'listing' ) . '</p>'
			. theme2exsel_quote_button_html( $product, array( 'class' => 'btn btn--secondary cv2-btn' ) );
	}
	return '<p class="cv2-price cv2-price--enquiry vh">' . esc_html__( 'Price on enquiry', 'theme2exsel' ) . '</p>'
		. theme2exsel_quote_button_html( $product, array( 'class' => 'btn btn--primary cv2-btn', 'label' => __( 'Ask for a quote', 'theme2exsel' ) ) );
}

/**
 * The brand of a product as a link to its brand page (plain text when there is no page).
 *
 * @param WC_Product $p     Product.
 * @param string     $class CSS class.
 * @param bool       $link  Link it (false inside another link).
 * @return string Escaped HTML.
 */
function theme2exsel_catv2_brand_html( $p, $class, $link = true ) {
	$brand = theme2exsel_product_brand( $p );
	if ( '' === $brand ) {
		return '';
	}
	$url = $link ? theme2exsel_brand_url( $p ) : '';
	return $url ? '<a class="' . esc_attr( $class ) . '" href="' . esc_url( $url ) . '">' . esc_html( $brand ) . '</a>' : '<span class="' . esc_attr( $class ) . '">' . esc_html( $brand ) . '</span>';
}

/**
 * Shelf card: photo, minimum order (when the store enforces one), title, brand.
 *
 * @param int $id Product id.
 * @return string Escaped HTML.
 */
function theme2exsel_catv2_shelf_card( $id ) {
	$p = wc_get_product( $id );
	if ( ! $p || ! theme2exsel_product_listable( $p ) ) {
		return '';
	}
	$min  = theme2exsel_catv2_min_order( $p );
	$name = theme2exsel_product_title( $p );
	/* translators: %s: minimum order quantity */
	$pill = $min ? '<span class="cv2-pill">' . esc_html( sprintf( __( 'Min order %s', 'theme2exsel' ), number_format_i18n( $min ) ) ) . '</span>' : '';
	return '<div class="cv2-card"><a class="cv2-card__img" href="' . esc_url( $p->get_permalink() ) . '" tabindex="-1" aria-hidden="true">'
		. theme2exsel_product_image_html( $p, 'medium', '(max-width:767px) 45vw, 190px', false, $name ) . '</a>'
		. '<span class="cv2-card__body">' . $pill . '<a class="cv2-card__t" href="' . esc_url( $p->get_permalink() ) . '">' . esc_html( $name ) . '</a>'
		. theme2exsel_catv2_brand_html( $p, 'cv2-card__b' )
		. '<span class="cv2-card__p">' . theme2exsel_price_or_enquiry_html( $p, 'listing' ) . '</span></span></div>';
}

/**
 * Result card: photo, title, brand and part number, stock, minimum order and delivery, buy line.
 *
 * @param int  $id    Product id.
 * @param bool $eager First card.
 * @return string Escaped HTML.
 */
function theme2exsel_catv2_result_card( $id, $eager = false ) {
	$p = wc_get_product( $id );
	if ( ! $p || ! theme2exsel_product_listable( $p ) ) {
		return '';
	}
	$name = theme2exsel_product_title( $p );
	$sku  = (string) $p->get_sku();
	$min  = theme2exsel_catv2_min_order( $p );
	$qty  = $p->managing_stock() ? (int) $p->get_stock_quantity() : 0;
	if ( $p->is_in_stock() ) {
		/* translators: %s: units */
		$stock = $qty > 0 ? sprintf( __( 'In stock · %s available', 'theme2exsel' ), number_format_i18n( $qty ) ) : __( 'In stock', 'theme2exsel' );
		$stock = '<p class="cv2-ok">' . esc_html( $stock ) . '</p>';
	} else {
		$stock = '<p class="cv2-meta">' . esc_html__( 'Lead time on quote', 'theme2exsel' ) . '</p>';
	}
	$brand = theme2exsel_catv2_brand_html( $p, 'cv2-res__brand' );
	/* translators: %s: part number */
	$ident = trim( $brand . ( $brand && $sku ? ' · ' : '' ) . ( $sku ? esc_html( sprintf( __( 'Part no. %s', 'theme2exsel' ), $sku ) ) : '' ) );
	$moq_line = $min
		/* translators: 1: minimum order quantity, 2: the delivery sentence */
		? sprintf( __( 'Min order %1$s · %2$s', 'theme2exsel' ), number_format_i18n( $min ), theme2exsel_delivery_phrase() )
		: theme2exsel_delivery_phrase();
	return '<article class="cv2-res"><a class="cv2-res__img" href="' . esc_url( $p->get_permalink() ) . '" tabindex="-1" aria-hidden="true">'
		. theme2exsel_product_image_html( $p, 'medium', '(max-width:767px) 45vw, 280px', $eager, $name ) . '</a>'
		. '<h3 class="cv2-res__t"><a href="' . esc_url( $p->get_permalink() ) . '">' . esc_html( $name ) . '</a></h3>'
		. ( $ident ? '<p class="cv2-meta">' . $ident . '</p>' : '' ) . $stock
		. '<p class="cv2-meta">' . esc_html( $moq_line ) . '</p><p class="cv2-meta">' . esc_html__( 'Delivery priced at checkout or with your quote', 'theme2exsel' ) . '</p>'
		. theme2exsel_catv2_cta( $p ) . '</article>';
}

/**
 * The filtered results for a department, brand, search or the shop: the cards, how many show
 * and the total.
 *
 * @param WP_Term|array $scope Department or brand, or a scope (inc/results-v2.php).
 * @param array         $f     Filters.
 * @param int           $page  1-based page.
 * @return array html, shown, total, more
 */
function theme2exsel_catv2_results( $scope, $f, $page = 1 ) {
	if ( $scope instanceof WP_Term ) {
		$scope = theme2exsel_catv2_term_scope( $scope );
	}
	$c                      = theme2exsel_catv2_clauses( $f );
	$args                   = theme2exsel_catv2_scope_args( $scope );
	$args['posts_per_page'] = THEME2EXSEL_CATV2_PER;
	$args['paged']          = max( 1, (int) $page );
	$args['fields']         = 'ids';
	$args['orderby']        = theme2exsel_catv2_orderby( $f['sort'], null !== $scope['ids'] );
	$args['tax_query']      = array_merge( $args['tax_query'], $c['tax'] ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
	if ( $c['meta'] ) {
		$args['meta_query'] = $c['meta']; // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
	}
	if ( $c['date'] ) {
		$args['date_query'] = $c['date'];
	}
	$q     = new WP_Query( $args );
	$html  = '';
	$shown = 0;
	foreach ( (array) $q->posts as $i => $id ) {
		$card = theme2exsel_catv2_result_card( (int) $id, 1 === (int) $page && 0 === $i );
		if ( '' !== $card ) {
			$html .= $card;
			++$shown;
		}
	}
	return array(
		'html'  => $html,
		'shown' => $shown,
		'total' => (int) $q->found_posts,
		'more'  => (int) $page < (int) $q->max_num_pages,
	);
}

/**
 * Base WP_Query args for a scope: visible published products inside the scope.
 *
 * @param array $scope Scope (theme2exsel_catv2_term_scope / theme2exsel_listv2_scope).
 * @return array
 */
function theme2exsel_catv2_scope_args( $scope ) {
	$args = array(
		'post_type'           => 'product',
		'post_status'         => 'publish',
		'ignore_sticky_posts' => true,
		'tax_query'           => array_merge( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
			$scope['tax'],
			// A search shows "search results only" products and hides "shop only" ones, like WooCommerce.
			array( array( 'taxonomy' => 'product_visibility', 'field' => 'name', 'terms' => array( 'search' === $scope['kind'] ? 'exclude-from-search' : 'exclude-from-catalog' ), 'operator' => 'NOT IN' ) )
		),
	);
	if ( null !== $scope['ids'] ) {
		$args['post__in'] = $scope['ids'] ? $scope['ids'] : array( 0 );
	}
	return $args;
}

/**
 * Does the scope hold a visible product added in the last N days? The "New arrivals" filter is
 * only offered when it can return something.
 *
 * @param WP_Term|array $scope Department or brand, or a scope.
 * @param int           $days  Days.
 * @return bool
 */
function theme2exsel_catv2_has_recent( $scope, $days ) {
	if ( $scope instanceof WP_Term ) {
		$scope = theme2exsel_catv2_term_scope( $scope );
	}
	$args                   = theme2exsel_catv2_scope_args( $scope );
	$args['posts_per_page'] = 1;
	$args['fields']         = 'ids';
	$args['no_found_rows']  = true;
	$args['date_query']     = array( array( 'after' => (int) $days . ' days ago', 'inclusive' => true ) );
	$q                      = new WP_Query( $args );
	return ! empty( $q->posts );
}

/**
 * How many products the scope holds, before filters.
 *
 * @param array $scope Scope.
 * @return int
 */
function theme2exsel_catv2_results_total( $scope ) {
	$args                   = theme2exsel_catv2_scope_args( $scope );
	$args['posts_per_page'] = 1;
	$args['fields']         = 'ids';
	$q                      = new WP_Query( $args );
	return (int) $q->found_posts;
}

/**
 * WP_Query orderby for the v2 sort.
 *
 * @param string $sort   '' (featured, or best match on a search), 'newest' or 'name'.
 * @param bool   $ranked The scope is a ranked id list (a search).
 * @return array|string
 */
function theme2exsel_catv2_orderby( $sort, $ranked = false ) {
	if ( 'newest' === $sort ) {
		return array( 'date' => 'DESC', 'ID' => 'DESC' );
	}
	if ( 'name' === $sort ) {
		return array( 'title' => 'ASC', 'ID' => 'ASC' );
	}
	if ( $ranked ) {
		return 'post__in';
	}
	return array( 'menu_order' => 'ASC', 'title' => 'ASC' );
}

/**
 * The results heading: "1-12 of 283 results for Networking".
 *
 * @param int    $from  First shown.
 * @param int    $to    Last shown.
 * @param int    $total Total.
 * @param string $name  Department or brand.
 * @return string Escaped HTML.
 */
function theme2exsel_catv2_count_html( $from, $to, $total, $name ) {
	if ( ! $total ) {
		/* translators: %s: department or brand */
		return esc_html( sprintf( __( 'No products match these filters in %s', 'theme2exsel' ), $name ) );
	}
	/* translators: 1: first, 2: last, 3: total */
	return esc_html( sprintf( __( '%1$s-%2$s of %3$s results for', 'theme2exsel' ), number_format_i18n( $from ), number_format_i18n( $to ), number_format_i18n( $total ) ) ) . ' <b>' . esc_html( $name ) . '</b>';
}

/**
 * Live filtering: the same page URL with t2x_partial=1 answers JSON with the filtered results.
 */
function theme2exsel_catv2_partial() {
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only.
	if ( ! isset( $_GET['t2x_partial'] ) ) {
		return;
	}
	$scope = null;
	if ( theme2exsel_catv2_active() ) {
		$term  = get_queried_object();
		$scope = $term instanceof WP_Term ? theme2exsel_catv2_term_scope( $term ) : null;
	} elseif ( theme2exsel_listv2_active() ) {
		$scope = theme2exsel_listv2_scope();
	}
	if ( null === $scope ) {
		return;
	}
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only.
	$page = isset( $_GET['t2x_page'] ) ? max( 1, min( 500, absint( $_GET['t2x_page'] ) ) ) : 1;
	// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only.
	$before = ( $page > 1 && isset( $_GET['t2x_shown'] ) ) ? min( 6000, absint( $_GET['t2x_shown'] ) ) : 0;
	$r    = theme2exsel_catv2_results( $scope, theme2exsel_catv2_request_filters(), $page );
	$name = $scope['name'];
	$from = $r['total'] ? ( $page - 1 ) * THEME2EXSEL_CATV2_PER + 1 : 0;
	nocache_headers();
	wp_send_json(
		array(
			'html'  => $r['html'],
			'count' => theme2exsel_catv2_count_html( 1, $before + $r['shown'], $r['total'], $name ),
			'total' => $r['total'],
			'more'  => $r['more'],
			'from'  => $from,
		)
	);
}
add_action( 'template_redirect', 'theme2exsel_catv2_partial', 5 );

/**
 * One shelf (hidden under 3 products that render).
 *
 * @param array   $shelf Shelf.
 * @param WP_Term $term  Department or brand.
 * @return string Escaped HTML.
 */
function theme2exsel_catv2_shelf_html( $shelf, $term ) {
	if ( '' === $shelf['title'] ) {
		return '';
	}
	$cards = '';
	$n     = 0;
	foreach ( array_values( array_unique( $shelf['ids'] ) ) as $id ) {
		$card = theme2exsel_catv2_shelf_card( $id );
		if ( '' !== $card ) {
			$cards .= $card;
			++$n;
		}
		if ( $n >= THEME2EXSEL_CATV2_SHELF ) {
			break;
		}
	}
	if ( $n < 3 ) {
		return '';
	}
	$base = get_term_link( $term );
	$more = ( $shelf['more'] ? add_query_arg( $shelf['more'], $base ) : $base ) . '#cv2-results';
	$hid = 'cv2-' . $shelf['id'];
	return '<section class="cv2-shelf" aria-labelledby="' . esc_attr( $hid ) . '"><h2 class="cv2-h" id="' . esc_attr( $hid ) . '">' . esc_html( $shelf['title'] )
		. ' <a class="cv2-more" href="' . esc_url( $more ) . '">' . esc_html__( 'See more', 'theme2exsel' ) . '</a></h2>'
		. '<div class="cv2-shelf__wrap"><button type="button" class="cv2-arrow cv2-arrow--prev" aria-label="' . esc_attr__( 'Previous', 'theme2exsel' ) . '" hidden>&lsaquo;</button>'
		. '<div class="cv2-shelf__row">' . $cards . '</div>'
		. '<button type="button" class="cv2-arrow cv2-arrow--next" aria-label="' . esc_attr__( 'Next', 'theme2exsel' ) . '" hidden>&rsaquo;</button></div></section>';
}

require_once __DIR__ . '/results-v2.php';
