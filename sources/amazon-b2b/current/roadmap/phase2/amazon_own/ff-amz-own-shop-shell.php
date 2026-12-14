<?php
/**
 * ff-amz-own-shop-shell.php  --  shop.exsel.ai OWN Amazon search-results shell
 * Task card: amz-own-001  (electro-child theme, STRATEGY PIVOT)
 *
 * Shared, self-contained implementation required by BOTH theme-root templates
 * `taxonomy-product_cat.php` (category pages) and `archive-product.php` (the
 * /shop page). Deploying the SAME content function for both (as the task card
 * requests) is done here literally -- both template files just `require` this
 * one file, so there is exactly ONE implementation, never two copies to drift
 * out of sync (DRY). This file is NOT itself a template WordPress ever selects
 * directly (it is not named after any template-hierarchy filename Woo/WP look
 * for), so it is inert unless required by one of the two wrapper templates.
 *
 * SAFETY RULE (absolute, two prior incidents -- see
 * reports/incidents/2026-07-13-electro-archive-500.md): NEVER calls
 * get_header() / get_footer() / get_sidebar(). Fully self-contained document
 * shell (doctype -> wp_head -> body -> wp_body_open -> ... -> wp_footer ->
 * /body -> /html) -- the wp_body_open()/wp_footer() calls are what fire the
 * already-deployed site-wide chrome (roadmap/phase2/amazon_exact/
 * ff-amz-chrome.php), unchanged by this file.
 *
 * Geometry/colour source of truth: reports/roadmap/phase2/amazon_measured_spec.json
 * (.category_search key) + the task card's own explicit numbers (sidebar 286px,
 * container 1485px = 286 sidebar + 21 gap + 1178 results column (matches the
 * measured spec .category_search.results_col_px=1178 exactly, and the PDP's own
 * 1485px container -- amz-own-006 fidelity pass); row grid
 * 175px / 1fr / 240px). All markup/CSS/copy are our own.
 *
 * Runs on the WordPress/WooCommerce MAIN QUERY only (no secondary WP_Query) --
 * WC_Query::product_query() (hooked on pre_get_posts) has already resolved
 * pagination, the current taxonomy term, and the Fairfields-rank default
 * ordering (roadmap/phase2/pdp_build/ff-pdp-functions.php's
 * `woocommerce_default_catalog_orderby` / `woocommerce_get_catalog_ordering_args`
 * filters) BEFORE this template file is even selected -- using the untouched
 * main loop is what "keeps the Fairfields-rank default ordering untouched" for
 * free, with zero extra code.
 *
 * REUSES (does not duplicate, does not modify): ff_loop_unit_line() (the
 * "£X/unit at N+" line, roadmap/phase2/pdp_build/ff-pdp-functions.php) for the
 * MOQ line in each row; woocommerce_get_product_thumbnail(),
 * woocommerce_template_loop_add_to_cart() (native AJAX add-to-cart markup --
 * automatically renders "Read more"/variation-safe markup for non-purchasable
 * or variable products), woocommerce_result_count(), woocommerce_catalog_ordering(),
 * woocommerce_pagination(), wc_setup_loop(), wc_get_template() -- all native,
 * public WooCommerce template functions, called directly (no Electro loop
 * template `content-product.php` is ever invoked, so there is no shared DOM
 * with Electro's card/hover-clone markup -- the exact class of bug this build
 * exists to eliminate).
 *
 * No stars, no was-price/.onsale badge anywhere (DMCC 2024) -- CSS backstop
 * below; the sitewide `woocommerce_product_get_rating_html` => '' filter from
 * ff-pdp-functions.php already guarantees no rating HTML is ever produced.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* ------------------------------------------------------------------ helpers */

/** Shop URL for the "All Departments" drill-up (native WooCommerce shop page,
 *  fail-open to /shop/). */
if ( ! function_exists( 'ffo_shop_url' ) ) {
	function ffo_shop_url() {
		if ( function_exists( 'wc_get_page_permalink' ) ) {
			$u = wc_get_page_permalink( 'shop' );
			if ( $u ) { return $u; }
		}
		return home_url( '/shop/' );
	}
}

/** A product_cat term is a PROMO COLLECTION (not a real department) when the
 *  founder-set term meta ff_is_collection === 1. Such terms are excluded from
 *  the Department refinement entirely (they are surfaced elsewhere -- the nav's
 *  single deliberate "Bulk Buy Deals" item). Fail-open: no meta => treated as a
 *  real department. */
if ( ! function_exists( 'ffo_is_collection_term' ) ) {
	function ffo_is_collection_term( $term_id ) {
		return 1 === (int) get_term_meta( (int) $term_id, 'ff_is_collection', true );
	}
}

/** Department refinement, Amazon drill anatomy (measured spec
 *  category_search.sidebar: "refinement groups: department tree ..."). Context:
 *    - inside a category/subcategory: a drill-UP trail (All Departments ->
 *      ancestors...) then the CURRENT term (bold, not a link) then its CHILDREN
 *      as drill-down links. One branch serves both a top-level dept (no
 *      ancestors => current + children) and a deep subcategory.
 *    - on /shop or search (no current term): the flat list of top-level
 *      DEPARTMENTS.
 *  EXCLUDES ff_is_collection terms and 0-count terms (hide_empty) everywhere.
 *  Counts shown per term. Built from core term APIs only -- no widget, no
 *  secondary WP_Query. Fail-open on any error. */
/** Sort product_cat term objects by product count DESC, then name ASC. Applied
 *  in PHP because WooCommerce's `wc_terms_clauses` filter overrides get_terms'
 *  `orderby=count` on product_cat with the admin drag-sort (term menu_order),
 *  which scrambled the by-count order live (proven 2026-07-17: /shop showed
 *  4107, 1415, 10, 231, 3, 1... instead of count-desc). Sorting the returned
 *  objects here is immune to that hijack. */
if ( ! function_exists( 'ffo_sort_terms_by_count' ) ) {
	function ffo_sort_terms_by_count( $terms ) {
		usort( $terms, function ( $a, $b ) {
			$c = (int) $b->count <=> (int) $a->count;
			return $c !== 0 ? $c : strcasecmp( (string) $a->name, (string) $b->name );
		} );
		return $terms;
	}
}

/** Inclusive product count for a term, read the SAME way the department LIST
 *  reads it (get_terms), so the bold current-term count matches the /shop list
 *  and the results header. get_queried_object()->count returns the DIRECT count
 *  for parents (e.g. Computers & Accessories 19) whereas get_terms returns the
 *  descendant-inclusive count (4107) -- this reconciles the two. */
if ( ! function_exists( 'ffo_term_inclusive_count' ) ) {
	function ffo_term_inclusive_count( $term_id, $fallback = 0 ) {
		$t = get_terms( array( 'taxonomy' => 'product_cat', 'include' => array( (int) $term_id ), 'hide_empty' => false, 'number' => 1 ) );
		if ( ! is_wp_error( $t ) && $t ) { return (int) $t[0]->count; }
		return (int) $fallback;
	}
}

if ( ! function_exists( 'ffo_department_tree' ) ) {
	/** One drill-down child row (link + count; bold when it is the current term). */
	function ffo_dept_child_li( $c, $current_id ) {
		$cur   = ( (int) $c->term_id === (int) $current_id );
		$clink = get_term_link( $c );
		if ( is_wp_error( $clink ) ) { return; }
		echo '<li' . ( $cur ? ' class="is-current"' : '' ) . '><a href="' . esc_url( $clink ) . '">'
			. esc_html( $c->name ) . '</a> <span class="ffo-deptree__count">(' . (int) $c->count . ')</span></li>';
	}

	function ffo_dept_children( $parent_id, $current_id ) {
		// Fetch ALL children (no SQL LIMIT) THEN sort by count in PHP. A LIMIT here
		// is applied by WooCommerce's wc_terms_clauses using menu_order (not count),
		// so a low `number` silently truncated the highest-count children before our
		// sort ran -- e.g. Printers & Scanners (1159) / Networking (342) vanished from
		// the Computers & Accessories drill (proven live sb2B, 2026-07-17). Unlimited
		// fetch + PHP count-sort + a display cap is the correct, hijack-proof order.
		$children = get_terms( array(
			'taxonomy'   => 'product_cat',
			'parent'     => (int) $parent_id,
			'hide_empty' => true,
			'number'     => 0, // 0 = no limit
		) );
		if ( is_wp_error( $children ) || ! $children ) { return; }
		$children = ffo_sort_terms_by_count( $children );

		// Drop promo collections up front so the display cap counts only real
		// departments (a collection never consumes one of the top-15 slots).
		$depts = array();
		foreach ( $children as $c ) {
			if ( ffo_is_collection_term( $c->term_id ) ) { continue; }
			$depts[] = $c;
		}
		if ( ! $depts ) { return; }

		$max_show = 15; // Amazon-style top-refinements cap.

		// Partition into an always-visible head (top-15 by count, PLUS the current
		// child pinned even when it ranks below the cap) and an overflow tail that a
		// native <details> "See more" discloses on demand. Native <details> is chosen
		// over a checkbox-hack/bespoke JS because it is dependency-free, cache-safe
		// (open state is URL-driven only, never per-user server state), carries
		// implicit aria expanded/collapsed semantics, and degrades perfectly with no
		// JS (collapsed == the prior certified hard-cap behaviour, zero regression).
		$visible = array();
		$more    = array();
		$idx     = 0;
		foreach ( $depts as $c ) {
			$cur = ( (int) $c->term_id === (int) $current_id );
			if ( $idx < $max_show || $cur ) {
				$visible[] = $c;
			} else {
				$more[] = $c;
			}
			$idx++;
		}

		echo '<ul class="ffo-deptree__children">';
		foreach ( $visible as $c ) {
			ffo_dept_child_li( $c, $current_id );
		}
		if ( $more ) {
			// ?ff_dept=open renders the disclosure expanded so the full list can be
			// captured headless (cache-safe: keyed by URL, not by user).
			$open = ( isset( $_GET['ff_dept'] ) && 'open' === $_GET['ff_dept'] ) ? ' open' : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			echo '<li class="ffo-deptree__moreli"><details class="ffo-deptree__more"' . $open . '>';
			echo '<summary class="ffo-deptree__morebtn">'
				. '<span class="ffo-more-on">See more (' . (int) count( $more ) . ')</span>'
				. '<span class="ffo-more-off">See less</span></summary>';
			echo '<ul class="ffo-deptree__moreitems">';
			foreach ( $more as $c ) {
				ffo_dept_child_li( $c, $current_id );
			}
			echo '</ul></details></li>';
		}
		echo '</ul>';
	}

	function ffo_department_tree( $current_term ) {
		if ( ! taxonomy_exists( 'product_cat' ) ) { return; }
		$current_id = ( $current_term && ! is_wp_error( $current_term ) ) ? (int) $current_term->term_id : 0;

		echo '<nav class="ffo-side__block" aria-label="Department"><h2 class="ffo-side__h">Department</h2>';

		if ( $current_id ) {
			echo '<ul class="ffo-deptree ffo-deptree--drill">';
			// drill-up: All Departments, then ancestors top-down.
			echo '<li class="ffo-deptree__up"><a href="' . esc_url( ffo_shop_url() ) . '">&lsaquo; All Departments</a></li>';
			$anc = array_reverse( get_ancestors( $current_id, 'product_cat', 'taxonomy' ) );
			foreach ( $anc as $aid ) {
				$at = get_term( (int) $aid, 'product_cat' );
				if ( ! $at || is_wp_error( $at ) ) { continue; }
				$al = get_term_link( $at );
				if ( is_wp_error( $al ) ) { continue; }
				echo '<li class="ffo-deptree__anc"><a href="' . esc_url( $al ) . '">&lsaquo; ' . esc_html( $at->name ) . '</a></li>';
			}
			// current department (bold, self reference, not a link). Count read via
			// get_terms so a parent department shows its inclusive total (matches
			// the results header), not the direct-only count.
			echo '<li class="ffo-deptree__cur">' . esc_html( $current_term->name )
				. ' <span class="ffo-deptree__count">(' . ffo_term_inclusive_count( $current_id, $current_term->count ) . ')</span></li>';
			// children of the current term (drill-down).
			ffo_dept_children( $current_id, $current_id );
			echo '</ul>';
		} else {
			$top = get_terms( array(
				'taxonomy'   => 'product_cat',
				'parent'     => 0,
				'hide_empty' => true,
				'number'     => 60,
			) );
			if ( ! is_wp_error( $top ) && $top ) {
				$top = ffo_sort_terms_by_count( $top );
				echo '<ul class="ffo-deptree">';
				foreach ( $top as $t ) {
					if ( ffo_is_collection_term( $t->term_id ) ) { continue; }
					$link = get_term_link( $t );
					if ( is_wp_error( $link ) ) { continue; }
					echo '<li class="ffo-deptree__item"><a href="' . esc_url( $link ) . '">' . esc_html( $t->name )
						. '</a> <span class="ffo-deptree__count">(' . (int) $t->count . ')</span></li>';
				}
				echo '</ul>';
			}
		}
		echo '</nav>';
	}
}

/** Active brand slugs from the URL (?filter_brand=slug1,slug2). Sanitised to
 *  slug shape; whitelisting against real pwb-brand terms happens in the query
 *  hook (ff_amz_brand_filter, ff-amz-chrome.php) -- here we only need the set to
 *  render checked state, so cheap sanitisation is sufficient. */
if ( ! function_exists( 'ffo_active_brands' ) ) {
	function ffo_active_brands() {
		if ( empty( $_GET['filter_brand'] ) ) { return array(); } // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		$raw = sanitize_text_field( wp_unslash( $_GET['filter_brand'] ) ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		$out = array();
		foreach ( explode( ',', $raw ) as $s ) {
			$s = sanitize_title( $s );
			if ( $s !== '' ) { $out[ $s ] = true; }
		}
		return array_keys( $out );
	}
}

/** Keep the mobile filter drawer expanded across sidebar filter mutations when
 *  the current request explicitly opted into the URL-driven open state. */
if ( ! function_exists( 'ffo_keep_drawer' ) ) {
	function ffo_keep_drawer( $url ) {
		$keep = isset( $_GET['ff_filters'] ) && 'open' === $_GET['ff_filters']; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		return $keep ? add_query_arg( 'ff_filters', 'open', $url ) : $url;
	}
}

/** Brands present IN THE CURRENT VIEW, with per-brand product counts, via one
 *  indexed star-join (no WP_Query). Scope = the given product_cat term IDs
 *  (current term + all descendants). Published products only. Ordered by count
 *  DESC then name; caller caps + alphabetises for display. Injection-safe: the
 *  only interpolated values are intval'd term IDs; the LIMIT is bound via
 *  $wpdb->prepare. Empty array on any failure. */
if ( ! function_exists( 'ffo_brands_in_scope' ) ) {
	function ffo_brands_in_scope( array $term_ids, $limit = 40 ) {
		global $wpdb;
		$ids = array_filter( array_map( 'intval', $term_ids ) );
		if ( ! $ids ) { return array(); }
		$in  = implode( ',', $ids );
		$sql = "SELECT tb.term_id, tb.name, tb.slug, COUNT(DISTINCT p.ID) AS cnt
			FROM {$wpdb->term_relationships} trc
			INNER JOIN {$wpdb->term_taxonomy} ttc ON ttc.term_taxonomy_id = trc.term_taxonomy_id
				AND ttc.taxonomy = 'product_cat' AND ttc.term_id IN ($in)
			INNER JOIN {$wpdb->posts} p ON p.ID = trc.object_id
				AND p.post_type = 'product' AND p.post_status = 'publish'
			INNER JOIN {$wpdb->term_relationships} trb ON trb.object_id = p.ID
			INNER JOIN {$wpdb->term_taxonomy} ttb ON ttb.term_taxonomy_id = trb.term_taxonomy_id
				AND ttb.taxonomy = 'pwb-brand'
			INNER JOIN {$wpdb->terms} tb ON tb.term_id = ttb.term_id
			GROUP BY tb.term_id, tb.name, tb.slug
			ORDER BY cnt DESC, tb.name ASC
			LIMIT %d";
		$rows = $wpdb->get_results( $wpdb->prepare( $sql, (int) $limit ) ); // phpcs:ignore WordPress.DB.PreparedSQL
		return is_array( $rows ) ? $rows : array();
	}
}

/** Brand refinement: checkbox list (Amazon anatomy) of the brands that actually
 *  have products in the current view. Each row is a crawlable, cache-safe GET
 *  toggle (adds/removes its slug in ?filter_brand=csv, resets paged). Checked
 *  state survives pagination + sort because pagination/sort links preserve the
	 *  URL query. Top 12 by count (+ checked brands pinned) stay visible; up to 28
	 *  more are disclosed natively and each group is alphabetised. Fail-open: renders
 *  nothing when pwb-brand is absent or the view has no branded products. */
if ( ! function_exists( 'ffo_brand_facets' ) ) {
	function ffo_brand_facets( $current_term ) {
		$tax = 'pwb-brand';
		if ( ! taxonomy_exists( $tax ) ) { return; }

		$current_id = ( $current_term && ! is_wp_error( $current_term ) ) ? (int) $current_term->term_id : 0;
		$rows       = array();
		if ( $current_id ) {
			$kids = get_term_children( $current_id, 'product_cat' );
			$kids = is_wp_error( $kids ) ? array() : (array) $kids;
			$rows = ffo_brands_in_scope( array_merge( array( $current_id ), $kids ), 40 );
		} else {
			// /shop or search: the whole catalogue is in view -> top brands overall.
			$terms = get_terms( array( 'taxonomy' => $tax, 'hide_empty' => true, 'orderby' => 'count', 'order' => 'DESC', 'number' => 40 ) );
			if ( ! is_wp_error( $terms ) && $terms ) {
				foreach ( $terms as $t ) {
					$rows[] = (object) array( 'term_id' => $t->term_id, 'name' => $t->name, 'slug' => $t->slug, 'cnt' => $t->count );
				}
			}
		}
		if ( ! $rows ) { return; }

		$active = ffo_active_brands();
		$visible = array();
		$more    = array();
		foreach ( $rows as $idx => $r ) {
			$slug = sanitize_title( $r->slug );
			if ( $idx < 12 || in_array( $slug, $active, true ) ) {
				$visible[] = $r;
			} else {
				$more[] = $r;
			}
		}
		$alpha = function ( $a, $b ) { return strcasecmp( $a->name, $b->name ); };
		usort( $visible, $alpha );
		usort( $more, $alpha );

		echo '<nav class="ffo-side__block" aria-label="Brand"><h2 class="ffo-side__h">Brand</h2><ul class="ffo-brandlist">';
		$render_brand = function ( $r ) use ( $active ) {
			$slug  = sanitize_title( $r->slug );
			if ( $slug === '' ) { return; }
			$is_on = in_array( $slug, $active, true );
			$next  = $is_on ? array_values( array_diff( $active, array( $slug ) ) ) : array_values( array_unique( array_merge( $active, array( $slug ) ) ) );
			if ( $next ) {
				$href = add_query_arg( 'filter_brand', implode( ',', $next ) );
			} else {
				$href = remove_query_arg( 'filter_brand' );
			}
			$href = remove_query_arg( 'paged', $href );
			$href = ffo_keep_drawer( $href );
			echo '<li><a class="ffo-check' . ( $is_on ? ' is-on' : '' ) . '" href="' . esc_url( $href ) . '"'
				. ( $is_on ? ' aria-pressed="true"' : ' aria-pressed="false"' ) . '>'
				. '<span class="ffo-check__box" aria-hidden="true"></span>'
				. '<span class="ffo-check__label">' . esc_html( $r->name ) . '</span>'
				. ' <span class="ffo-deptree__count">(' . (int) $r->cnt . ')</span></a></li>';
		};
		foreach ( $visible as $r ) {
			$render_brand( $r );
		}
		if ( $more ) {
			$open = ( isset( $_GET['ff_brands'] ) && 'open' === $_GET['ff_brands'] ) ? ' open' : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			echo '<li class="ffo-brands__moreli"><details class="ffo-brands__more"' . $open . '>';
			echo '<summary><span class="ffo-more-on">See more (' . (int) count( $more ) . ')</span>'
				. '<span class="ffo-more-off">See less</span></summary><ul class="ffo-brands__moreitems">';
			foreach ( $more as $r ) {
				$render_brand( $r );
			}
			echo '</ul></details></li>';
		}
		echo '</ul></nav>';
	}
}

/** Preserve non-price GET params as hidden inputs inside the price GET form so
 *  applying a price range never wipes the active sort/brand/search context. */
if ( ! function_exists( 'ffo_preserve_hidden' ) ) {
	function ffo_preserve_hidden( array $except = array() ) {
		$keep = array( 'orderby', 'filter_brand', 's', 'post_type', 'product_cat' );
		foreach ( $keep as $k ) {
			if ( in_array( $k, $except, true ) ) { continue; }
			if ( ! isset( $_GET[ $k ] ) || is_array( $_GET[ $k ] ) ) { continue; } // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			$v = sanitize_text_field( wp_unslash( $_GET[ $k ] ) ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			if ( $v === '' ) { continue; }
			echo '<input type="hidden" name="' . esc_attr( $k ) . '" value="' . esc_attr( $v ) . '">';
		}
	}
}

/** Price refinement: Min/Max GET form using WooCommerce's NATIVE min_price /
 *  max_price params -- WC_Query::price_filter_post_clauses (wired on the main
 *  product query's posts_clauses) applies the range server-side whenever those
 *  params are present, so no custom query code is needed here. VAT-safe: this is
 *  a filter input, never a price display. */
if ( ! function_exists( 'ffo_price_filter' ) ) {
	function ffo_price_filter() {
		// phpcs:disable WordPress.Security.NonceVerification.Recommended
		$min = isset( $_GET['min_price'] ) ? esc_attr( (string) floatval( wp_unslash( $_GET['min_price'] ) ) ) : '';
		$max = isset( $_GET['max_price'] ) ? esc_attr( (string) floatval( wp_unslash( $_GET['max_price'] ) ) ) : '';
		// treat a bare 0 as empty so the field reads blank, not "0".
		if ( '0' === $min ) { $min = ''; }
		if ( '0' === $max ) { $max = ''; }
		// phpcs:enable WordPress.Security.NonceVerification.Recommended
		echo '<div class="ffo-side__block" aria-label="Price"><h2 class="ffo-side__h">Price (&pound;)</h2>';
		echo '<form class="ffo-price" method="get">';
		ffo_preserve_hidden( array( 'min_price', 'max_price' ) );
		if ( isset( $_GET['ff_filters'] ) && 'open' === $_GET['ff_filters'] ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			echo '<input type="hidden" name="ff_filters" value="open">';
		}
		echo '<span class="ffo-price__row">';
		echo '<input type="number" min="0" step="1" inputmode="numeric" name="min_price" value="' . $min . '" placeholder="Min" aria-label="Minimum price" class="ffo-price__in">';
		echo '<span class="ffo-price__dash" aria-hidden="true">&ndash;</span>';
		echo '<input type="number" min="0" step="1" inputmode="numeric" name="max_price" value="' . $max . '" placeholder="Max" aria-label="Maximum price" class="ffo-price__in">';
		echo '<button type="submit" class="ffo-price__go">Go</button>';
		echo '</span>';
		echo '</form></div>';
	}
}

/** "Clear filters" reset link -- rendered above the refinements only when a
 *  brand or price filter is active. Strips filter params + paged, keeps sort. */
if ( ! function_exists( 'ffo_clear_filters' ) ) {
	function ffo_clear_filters() {
		// phpcs:disable WordPress.Security.NonceVerification.Recommended
		$active = ! empty( $_GET['filter_brand'] ) || isset( $_GET['min_price'] ) || isset( $_GET['max_price'] );
		// phpcs:enable WordPress.Security.NonceVerification.Recommended
		if ( ! $active ) { return; }
		$href = ffo_keep_drawer( remove_query_arg( array( 'filter_brand', 'min_price', 'max_price', 'paged' ) ) );
		echo '<div class="ffo-side__clear"><a href="' . esc_url( $href ) . '">Clear filters</a></div>';
	}
}

/** Sidebar orchestrator: clear-all (conditional) -> Department -> Brand ->
 *  Price. NO ratings filter, NO deals/discount filter (DMCC). */
if ( ! function_exists( 'ffo_sidebar' ) ) {
	function ffo_sidebar( $current_term ) {
		ffo_clear_filters();
		ffo_department_tree( $current_term );
		ffo_brand_facets( $current_term );
		ffo_price_filter();
	}
}

/** Amazon price treatment (small raised currency symbol + large whole pounds +
 *  small raised pence), applied to WooCommerce's own get_price_html() output.
 *  DISPLAY-ONLY, VAT-SAFE: the numeric value and the "(inc. VAT)" suffix are
 *  never touched -- the two pence digits before the amount's own </bdi> close
 *  are wrapped in a <span class="ffo-frac"> that CSS raises/shrinks; the full
 *  "£21.13" text stays intact in the DOM for assistive tech. Applies ONLY when
 *  the html carries exactly one amount (one </bdi>): ranges / "From £X" /
 *  variable products are returned byte-for-byte unchanged (fail-open), so no
 *  price is ever mis-split. The currency symbol is raised purely in CSS via its
 *  existing .woocommerce-Price-currencySymbol node -- no markup change needed. */
if ( ! function_exists( 'ffo_price_amz' ) ) {
	function ffo_price_amz( $product ) {
		$html = (string) $product->get_price_html();
		if ( '' === trim( $html ) ) { return $html; }
		if ( substr_count( $html, '</bdi>' ) !== 1 ) { return $html; }
		return preg_replace(
			'/(\d)([.,])(\d{2})<\/bdi>/',
			'$1<span class="ffo-dec">$2</span><span class="ffo-frac">$3</span></bdi>',
			$html,
			1
		);
	}
}

/** One Amazon.com grid CARD (founder pivot 2026-07-17: results area moved from
 *  the amazon.co.uk list rows to the amazon.com card-grid model). Card anatomy,
 *  top-to-bottom, our legal DMCC subset: contained product image on white ->
 *  clamped title (ink, orange hover) -> split price + (inc. VAT) -> honest trade
 *  unit line -> muted SKU -> full-width native AJAX Add-to-cart pinned to the
 *  card bottom. NO ratings, NO review counts, NO best-seller/%-off/list-price/
 *  Prime/delivery-promise/"More Buying Choices" (all present in the reference,
 *  all excluded here). Uses `global $product` (set by WooCommerce's the_post
 *  hook in the main loop). */
if ( ! function_exists( 'ffo_result_card' ) ) {
	function ffo_result_card() {
		global $product;
		if ( ! $product ) { return; }
		$pid  = $product->get_id();
		$link = get_permalink( $pid );
		$sku  = $product->get_sku();

		echo '<div class="ffo-card">';

		echo '<a class="ffo-card__img" href="' . esc_url( $link ) . '">'
			. woocommerce_get_product_thumbnail( 'woocommerce_thumbnail' ) . '</a>';

		echo '<a class="ffo-card__title" href="' . esc_url( $link ) . '">' . esc_html( $product->get_name() ) . '</a>';
		echo '<div class="ffo-card__price"><span class="ffo-card__price-html">' . wp_kses_post( ffo_price_amz( $product ) ) . '</span></div>';
		if ( function_exists( 'ff_loop_unit_line' ) ) { ff_loop_unit_line(); }
		if ( $sku ) { echo '<div class="ffo-card__sku">SKU: ' . esc_html( $sku ) . '</div>'; }

		echo '<div class="ffo-card__cta">';
		woocommerce_template_loop_add_to_cart();
		echo '</div>';

		echo '</div>';
	}
}

/* ------------------------------------------------------------------ context */

$ffo_current_term = is_tax( 'product_cat' ) ? get_queried_object() : null;
if ( $ffo_current_term && ! is_wp_error( $ffo_current_term ) ) {
	$ffo_heading = $ffo_current_term->name;
} elseif ( is_search() ) {
	$ffo_search_q = get_search_query( false ); // raw; esc_html applied at output
	$ffo_heading  = $ffo_search_q !== '' ? sprintf( 'Results for "%s"', $ffo_search_q ) : 'Search results';
} else {
	$ffo_heading = 'All products';
}
?><!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo( 'charset' ); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?php echo esc_html( $ffo_heading . ' — ' . get_bloginfo( 'name' ) ); ?></title>
<?php wp_head(); ?>
<style>
/* ---- ffo design tokens: ONE canonical set (consolidated 2026-07-26) ----
   MIRROR of the authoritative block in ff-amz-woo-page-shell.php -- keep the
   two byte-identical; that file carries the full rationale. Headings and row
   titles on this surface use --ffo-font-display (Mulish, the chrome's face);
   body, prices and dense meta stay on --ffo-font (Arial), same split as the
   chrome. */
/* wpn-004 (task 2b): the :root block that stood here is now emitted ONCE by
   ff-amz-tokens.php at wp_head priority 9994 (see functions.php). Values were
   lifted verbatim -- this is a de-duplication, not a restyle. */

*{box-sizing:border-box}
html,body{margin:0;padding:0}
/* Fix 2026-07-26 (LIVE-DOM VERIFIED): display + margin are re-asserted here,
   not just in the `html,body` rule above, because the theme ships a
   page-state-scoped body rule -- measured live: `body.search{display:flex}`
   with a 6px margin -- whose class selector outranks that element selector.
   On EVERY search URL (`/?s=...&post_type=product`, results and no-results
   alike) that turned .ffo-cat into a shrink-to-fit flex item: .ffo-cat
   collapsed 1440 -> 347px, .ffo-cat__grid's minmax(0,1fr) results track
   collapsed to 0.5px, and the 240px min card/empty-state track then spilled
   ~191px past the viewport. Category pages were unaffected only because
   their body carries no `search` class -- same shell, same CSS, different
   body state, which is why the earlier audit saw category PASS and read the
   overflow as an empty-state bug. This one declaration restores the whole
   search surface (results AND no-results) to the category geometry. */
body.ffo-cat-body{font-family:var(--ffo-font)!important;font-size:14px;line-height:1.4;color:var(--ffo-ink)!important;background:var(--ffo-bg)!important;color-scheme:light;display:block!important;margin:0!important}
.ffo-cat a{color:var(--ffo-link);text-decoration:none}
.ffo-cat img{max-width:100%}
.ffo-cat .star-rating{display:none!important}
.ffo-cat .woocommerce-product-rating{display:none!important}
.ffo-cat .onsale{display:none!important}
.ffo-cat del{display:none!important}
.ffo-cat .price del{display:none!important}

.ffo-crumb{background:#fff;border-bottom:1px solid var(--ffo-div)}
.woocommerce-breadcrumb{max-width:var(--ff-c-shop,1500px);margin:0 auto;padding:10px 20px;font-size:12px;color:var(--ffo-muted)}
.woocommerce-breadcrumb a{color:var(--ffo-link)}

.ffo-notices{max-width:var(--ff-c-shop,1500px);margin:0 auto;padding:14px 20px 0}
.ffo-notices .woocommerce-message,.ffo-notices .woocommerce-error,.ffo-notices .woocommerce-info{
  list-style:none;margin:0 0 14px;padding:12px 16px;border-left:4px solid var(--ffo-link);
  background:#F0F8FF;color:var(--ffo-ink);font-size:14px}
.ffo-notices .woocommerce-error{border-color:var(--ffo-red)}

.ffo-cat__wrap{max-width:var(--ff-c-shop,1500px);margin:0 auto;padding:20px 20px 48px}
.ffo-cat__title{font:800 24px/1.3 var(--ffo-font-display);margin:0 0 16px;color:var(--ffo-ink);letter-spacing:-.01em}
.ffo-cat__grid{display:grid;grid-template-columns:286px minmax(0,1fr);gap:21px;align-items:start}
@media (max-width:900px){.ffo-cat__grid{grid-template-columns:1fr}}

/* ---- sidebar (own, no widgets) ---- */
.ffo-side{font-size:14px}
/* Amazon refinement anatomy (measured spec category_search.sidebar): bold 14/15px
   group header, a hairline #E5E8E8 divider closing each group (inter-group
   rhythm), tight refinement rows. Three honest groups from the live Woo DB --
   contextual Department drill, Brand checkboxes, Price. No ratings/deals facets
   (DMCC). No fabricated facets. */
.ffo-side__block{margin:0 0 18px;padding:0 0 16px;border-bottom:1px solid var(--ffo-div)}
.ffo-side__block:last-child{margin-bottom:0;padding-bottom:0;border-bottom:0}
.ffo-side__h{font:800 15px/1.3 var(--ffo-font-display);color:var(--ffo-ink);margin:0 0 10px}
.ffo-deptree,.ffo-deptree__children,.ffo-brandlist{list-style:none;margin:0;padding:0}
.ffo-deptree__item{margin:0 0 8px}
.ffo-deptree a,.ffo-brandlist a{color:var(--ffo-ink);font-size:13px}
.ffo-deptree a:hover,.ffo-brandlist a:hover{color:var(--ffo-linkH);text-decoration:underline}
.ffo-deptree__count{color:var(--ffo-muted);font-size:12px}
/* drill trail: All Departments + ancestors as muted drill-up links, current
   term bold/near-black (Amazon shows the active department in bold, not a link),
   children indented one level as drill-down links. */
.ffo-deptree--drill{margin:0}
.ffo-deptree__up a,.ffo-deptree__anc a{color:var(--ffo-link);font-size:13px}
.ffo-deptree__up{margin:0 0 8px}
.ffo-deptree__anc{margin:0 0 6px;padding-left:0}
.ffo-deptree__cur{font-weight:700;color:var(--ffo-ink);font-size:14px;margin:2px 0 8px}
.ffo-deptree__children{margin:0 0 0 12px;padding-left:10px;border-left:1px solid var(--ffo-div)}
.ffo-deptree__children li{margin:0 0 7px}
.ffo-deptree__children li.is-current a{font-weight:700;color:var(--ffo-ink)}
/* ---- "See more" disclosure for long child lists (native <details>, no JS) ----
   top-15 (+ pinned current) always shown; the overflow tail lives inside a
   <details> whose <summary> is the toggle. Marker stripped, own caret drawn,
   label swaps See more <-> See less on [open]. */
.ffo-deptree__moreli{list-style:none;margin:0}
.ffo-deptree__moreitems{list-style:none;margin:0;padding:0}
.ffo-deptree__moreitems li{margin:0 0 7px}
.ffo-deptree__moreitems li.is-current a{font-weight:700;color:var(--ffo-ink)}
.ffo-deptree__more{margin:1px 0 0}
.ffo-deptree__more>summary{list-style:none;cursor:pointer;color:var(--ffo-link);font-size:13px;
  display:inline-flex;align-items:center;gap:5px;padding:5px 0;min-height:24px;user-select:none}
.ffo-deptree__more>summary::-webkit-details-marker{display:none}
.ffo-deptree__more>summary::before{content:"";width:7px;height:7px;border:solid currentColor;
  border-width:0 1.5px 1.5px 0;transform:rotate(45deg);transition:transform .15s ease}
.ffo-deptree__more[open]>summary::before{transform:rotate(-135deg)}
.ffo-deptree__more>summary:hover{color:var(--ffo-linkH);text-decoration:underline}
.ffo-more-off{display:none}
.ffo-deptree__more[open] .ffo-more-on{display:none}
.ffo-deptree__more[open] .ffo-more-off{display:inline}
/* ---- brand checkboxes (crawlable GET toggles styled as Amazon check rows) ---- */
.ffo-brandlist li{margin:0 0 9px}
.ffo-check{display:flex;align-items:flex-start;gap:8px;color:var(--ffo-ink);font-size:13px;line-height:1.3}
.ffo-check__box{flex:0 0 auto;width:15px;height:15px;margin-top:1px;border:1px solid #888C8C;border-radius:2px;background:#fff;position:relative}
.ffo-check.is-on .ffo-check__box{background:var(--ffo-link);border-color:var(--ffo-link)}
.ffo-check.is-on .ffo-check__box::after{content:"";position:absolute;left:4px;top:1px;width:4px;height:8px;border:solid #fff;border-width:0 2px 2px 0;transform:rotate(45deg)}
/* Amazon renders brand facet labels near-black (only the box carries colour).
   Styling the label span DIRECTLY beats Electro's inherited link teal
   (body a{color:#036B72}) without !important -- an inherited value has zero
   specificity, so a direct .ffo-check__label rule wins. */
.ffo-check__label{flex:1 1 auto;min-width:0;color:var(--ffo-ink)}
.ffo-check:hover .ffo-check__label{color:var(--ffo-linkH);text-decoration:underline}
.ffo-check.is-on .ffo-check__label{font-weight:700}
/* ---- "See more" disclosure for brand facets (top-12 + pinned checked) ---- */
.ffo-brands__moreli{list-style:none;margin:0}
.ffo-brands__moreitems{list-style:none;margin:0;padding:0}
.ffo-brands__more{margin:1px 0 0}
.ffo-brands__more>summary{list-style:none;cursor:pointer;color:var(--ffo-link);font-size:13px;
  display:inline-flex;align-items:center;gap:5px;padding:5px 0;min-height:24px;user-select:none}
.ffo-brands__more>summary::-webkit-details-marker{display:none}
.ffo-brands__more>summary::before{content:"";width:7px;height:7px;border:solid currentColor;
  border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}
.ffo-brands__more[open]>summary::before{transform:rotate(-135deg)}
.ffo-brands__more>summary:hover{color:var(--ffo-linkH);text-decoration:underline}
.ffo-brands__more[open] .ffo-more-on{display:none}
.ffo-brands__more[open] .ffo-more-off{display:inline}
/* ---- price min/max GET form (native WC min_price/max_price) ---- */
.ffo-price__row{display:flex;align-items:center;gap:6px}
.ffo-price__in{width:64px;height:32px;border:1px solid #888C8C;border-radius:7px;padding:0 8px;font:400 13px/1 var(--ffo-font);color:var(--ffo-ink);background:#fff}
.ffo-price__in:focus{outline:2px solid var(--ffo-link);outline-offset:0;border-color:var(--ffo-link)}
.ffo-price__dash{color:var(--ffo-muted)}
.ffo-price__go{height:32px;padding:0 14px;border:1px solid #888C8C;border-radius:7px;background:#F0F2F2;color:var(--ffo-ink);font:700 12px/1 var(--ffo-font);cursor:pointer}
.ffo-price__go:hover{background:#E6EAEA}
/* ---- clear-all reset link ---- */
.ffo-side__clear{margin:0 0 14px}
.ffo-side__clear a{color:var(--ffo-link);font-size:13px;font-weight:700}
.ffo-side__clear a:hover{color:var(--ffo-linkH);text-decoration:underline}

/* ---- mobile filter drawer (<=640px) ----
   The sidebar content is wrapped in a native <details>; on desktop/tablet-stacked
   (>640) the panel is forced open and the toggle button is hidden, so the sidebar
   is byte-visually identical to the certified build. At <=640 the toggle becomes a
   >=44px "Filters" button (with an active-filter badge) that discloses the full
   drill+brand+price+clear as a push-down panel. Dependency-free, no-JS-safe,
   dismissable (tap the button again), implicit aria expanded/collapsed. */
.ffo-drawer{margin:0}
.ffo-drawer__btn{display:none}
.ffo-drawer__panel{display:block}
@media (min-width:641px){
  .ffo-drawer__btn{display:none!important}
  /* Force the sidebar visible regardless of the details open state, covering BOTH
     UA hiding models: legacy details:not([open])>*{display:none} (overridden on the
     panel) and the modern ::details-content{content-visibility:hidden} pseudo
     (overridden below; an unknown pseudo just drops this one rule on old engines). */
  .ffo-drawer__panel{display:block!important}
  .ffo-drawer::details-content{content-visibility:visible!important;display:block!important}
}
@media (max-width:640px){
  /* wpo-006 (harness D1, category@mobile): with the drawer CLOSED its 600px
     panel still PAINTED over the results grid (price "Go" occluded by the first
     "Add to cart" — measured, elementFromPoint-confirmed). The base
     .ffo-drawer__panel{display:block} plus engine differences in <details>
     hiding models let closed content leak. Pin the closed state across BOTH
     models explicitly; the open state keeps the push-down panel. */
  .ffo-drawer:not([open]) .ffo-drawer__panel{display:none!important}
  .ffo-drawer:not([open])::details-content{content-visibility:hidden!important}
  .ffo-drawer{border:1px solid var(--ffo-line);border-radius:8px;margin:0 0 4px;overflow:hidden;background:#fff}
  .ffo-drawer__btn{display:flex;align-items:center;gap:8px;min-height:44px;padding:0 14px;cursor:pointer;
    list-style:none;font:700 14px/1 var(--ffo-font);color:var(--ffo-ink);background:#F7FAFA;
    -webkit-tap-highlight-color:transparent;user-select:none}
  .ffo-drawer__btn::-webkit-details-marker{display:none}
  .ffo-drawer__btn-ic{width:16px;height:16px;flex:0 0 auto;
    background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none' stroke='%230F172A' stroke-width='1.5' stroke-linecap='round'%3E%3Cpath d='M1 3.5h14M3.5 8h9M6 12.5h4'/%3E%3C/svg%3E") no-repeat center/contain}
  .ffo-drawer__btn-tx{margin-right:auto}
  .ffo-drawer__badge{min-width:20px;height:20px;padding:0 6px;border-radius:999px;background:var(--ffo-link);
    color:#fff;font:700 12px/20px var(--ffo-font);text-align:center}
  .ffo-drawer__btn::after{content:"";width:9px;height:9px;border:solid var(--ffo-muted);
    border-width:0 2px 2px 0;transform:rotate(45deg);flex:0 0 auto;margin-left:8px;transition:transform .15s ease}
  .ffo-drawer[open] .ffo-drawer__btn{background:#fff;border-bottom:1px solid var(--ffo-line)}
  .ffo-drawer[open] .ffo-drawer__btn::after{transform:rotate(-135deg)}
  .ffo-drawer__panel{padding:16px 14px}
}
@media (prefers-reduced-motion:reduce){
  .ffo-deptree__more>summary::before,.ffo-drawer__btn::after{transition:none}
}

/* ---- info strip: 42px ---- */
.ffo-infostrip{height:42px;border-bottom:1px solid var(--ffo-div);margin:0 0 4px;display:flex;align-items:center}
.ffo-infostrip .woocommerce-result-count{margin:0!important;font-size:14px;color:var(--ffo-muted)}
.ffo-infostrip .woocommerce-ordering{margin:0 0 0 auto!important}
/* Amazon "Sort by" control is a LIGHT bordered pill; Electro ships a dark navy
   select with higher specificity, so force the light treatment + a custom caret
   (native appearance removed) to match the reference. Mechanics untouched. */
.ffo-infostrip .woocommerce-ordering select{height:34px;font:700 13px/1 var(--ffo-font);color:var(--ffo-ink)!important;
  border:1px solid var(--ffo-line)!important;border-radius:8px!important;padding:0 32px 0 12px;cursor:pointer;
  -webkit-appearance:none;-moz-appearance:none;appearance:none;
  background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' stroke='%230F172A' stroke-width='1.5' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") no-repeat right 11px center!important}

/* ---- rows: 175 image / 1fr text (price inline in text), divider #E5E8E8 ---- */
/* ---- results CARD GRID (amazon.com model, founder pivot 2026-07-17) ----
   auto-fill minmax(240px,1fr): at the 1178px results column this yields 4 cards
   per row (5th needs 1264px); tablet full-width ~728 -> 3-up; <=640 -> 2-up;
   <400 -> single. One breakpoint-free rule drives every viewport. gap 16px. */
.ffo-results{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px;margin:0}
.ffo-card{display:flex;flex-direction:column;min-width:0;background:#fff;border:1px solid var(--ffo-div);border-radius:var(--ff-radius,16px);padding:14px}
.ffo-card:hover{border-color:#C7CDD1}
/* image zone: contained on white, fixed 200px height so cards align top blocks */
.ffo-card__img{display:flex;align-items:center;justify-content:center;height:200px;margin:0 0 12px}
.ffo-card__img img{max-width:100%;max-height:200px;width:auto;height:auto;object-fit:contain;display:block}
/* Title: near-black --ffo-ink token / orange hover (title 14/20/400), Mulish. Live iter-1
   proved a scoped selector (0,2,1) still rendered teal -- Electro ships a link
   colour with !important (or > 0,2,1) on product-content anchors, so this needs
   element-level !important to win (the price-size GAP-2 lesson). Hover carries
   !important too, else the base !important colour would beat it. 3-line clamp. */
.ffo-cat a.ffo-card__title{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;
  font:400 14px/20px var(--ffo-font-display);color:var(--ffo-ink)!important;margin:0 0 6px;min-height:20px}
.ffo-cat a.ffo-card__title:hover{color:var(--ffo-linkH)!important;text-decoration:underline}
.ffo-card__price{margin:2px 0 4px}
.ffo-card__price-html{font:400 22px/1.2 var(--ffo-font);color:var(--ffo-ink)}
/* GAP-2: Electro ships .woocommerce-Price-amount at 16px with higher specificity
   than the wrapper rule, so the price rendered small. This scoped, element-level
   rule (with !important on the inner amount/bdi span) wins that specificity fight
   and restores the ~22px near-black --ffo-ink price. VAT text/markup untouched -- this only
   sets size/weight/colour on Woo's own price nodes. */
.ffo-cat .ffo-card__price-html .woocommerce-Price-amount,
.ffo-cat .ffo-card__price-html .amount,
.ffo-cat .ffo-card__price-html bdi{font-size:22px!important;line-height:1.2;font-weight:400;color:var(--ffo-ink)!important}
/* Amazon price split: small raised £ + large whole pounds + small raised pence.
   The decimal glyph stays in the DOM for a11y but is visually collapsed. */
.ffo-cat .ffo-card__price-html .woocommerce-Price-currencySymbol{font-size:12px;font-weight:400;vertical-align:0.5em;margin-right:1px}
.ffo-cat .ffo-card__price-html .ffo-frac{font-size:12px;font-weight:400;vertical-align:0.5em}
.ffo-cat .ffo-card__price-html .ffo-dec{font-size:0}
.ffo-card__sku{font-size:12px;color:var(--ffo-muted);margin:2px 0 0}
/* CTA pinned to the card bottom (margin-top:auto) so equal-height cards in a row
   align their yellow pills. Full-width native AJAX add-to-cart. */
.ffo-card__cta{margin-top:auto;padding-top:12px}
.ffo-card__cta .button,.ffo-card__cta .add_to_cart_button{
  display:block;width:100%;text-align:center;background:var(--ffo-cta)!important;border:1px solid var(--ffo-ctaB)!important;
  color:var(--ffo-ink)!important;border-radius:var(--ff-radius-sm,8px);font:700 13px/1 var(--ffo-font);padding:11px 14px;
  text-decoration:none;cursor:pointer}
.ffo-card__cta .button:hover,.ffo-card__cta .add_to_cart_button:hover{background:#E8B71C!important}
/* the honest trade unit line (ff_loop_unit_line) sits between price and SKU */
.ffo-card .ffo-loop-unit,.ffo-card .ff-loop-unit{font-size:12px;color:var(--ffo-muted);margin:0 0 2px}
/* phone viewport (<=600px): tighter card padding + >=40px ATC touch target */
@media (max-width:600px){
  .woocommerce-breadcrumb{padding:8px 14px}
  .ffo-cat__wrap{padding:14px 14px 36px}
  .ffo-cat__title{font-size:20px}
  .ffo-infostrip{height:auto;padding:8px 0;flex-wrap:wrap;gap:8px 14px}
  .ffo-infostrip .woocommerce-ordering{margin-left:0!important}
  .ffo-results{gap:12px}
  .ffo-card{padding:12px}
  .ffo-card__img{height:160px}
  .ffo-card__img img{max-height:160px}
  .ffo-cat .ffo-card__price-html,
  .ffo-cat .ffo-card__price-html .woocommerce-Price-amount,
  .ffo-cat .ffo-card__price-html .amount,
  .ffo-cat .ffo-card__price-html bdi{font-size:20px!important}
  .ffo-card__cta .button,.ffo-card__cta .add_to_cart_button{min-height:40px}
}

/* ---- "Results" header (bold label + a grey sub-line above the grid). ---- */
.ffo-results-head{padding:4px 0 12px}
.ffo-results-head__h{font:800 21px/1.3 var(--ffo-font-display);color:var(--ffo-ink);margin:0 0 2px;letter-spacing:-.01em}
.ffo-results-head__sub{font-size:13px;color:var(--ffo-muted);margin:0}

/* pagination: centered numbered bar per the reference */
.ffo-pagination{margin:28px 0 0}
.ffo-pagination .page-numbers{list-style:none;display:flex;justify-content:center;flex-wrap:wrap;gap:8px;margin:0;padding:0;font-size:14px}
.ffo-pagination .page-numbers a,.ffo-pagination .page-numbers span{display:inline-block;min-width:36px;text-align:center;padding:8px 12px;border:1px solid var(--ffo-line);border-radius:8px;color:var(--ffo-ink)}
.ffo-pagination .page-numbers a:hover{background:#f7fafa;border-color:#C7CDD1}
.ffo-pagination .page-numbers .current{background:#F0F2F2;font-weight:700;border-color:var(--ffo-line)}

/* Empty / no-results state. It is a child of the .ffo-results CARD grid, so
   without an explicit span it lands in a single auto-fill track whose
   minimum is 240px and cannot shrink below it -- fine at full width, but it
   made the body.search collapse above (0.5px container) present as a 190px
   overflow. `grid-column:1/-1` makes the notice span the whole results grid
   (which is also the correct reading order and appearance), and min-width:0
   lets it shrink with the container instead of forcing the 240px floor.
   Belt-and-braces with the body fix: either alone contains the overflow. */
.ffo-empty{padding:24px 0;font-size:14px;color:var(--ffo-muted)}
.ffo-results>.ffo-empty{grid-column:1/-1;min-width:0;max-width:100%}
</style>
</head>
<body <?php body_class( 'ffo-cat-body' ); ?>>
<?php wp_body_open(); ?>
<main id="main-content" class="ffo-cat" tabindex="-1">

<div class="ffo-crumb">
<?php
/*
 * Search pages use Yoast's truthful two-item BreadcrumbList:
 * Home -> "You searched for {query}". WooCommerce's default visible breadcrumb
 * adds a synthetic Shop item and uses different wording, leaving the visible
 * navigation out of sync with the structured data. Render the same two facts
 * here; category/shop pages keep WooCommerce's native taxonomy breadcrumb.
 */
if ( is_search() ) {
	$ffo_search_crumb = get_search_query( false );
	echo '<nav class="woocommerce-breadcrumb" aria-label="Breadcrumb">';
	echo '<a href="' . esc_url( home_url( '/' ) ) . '">Home</a>';
	echo '&nbsp;&rsaquo;&nbsp;';
	echo esc_html( sprintf( 'You searched for %s', $ffo_search_crumb ) );
	echo '</nav>';
} else {
	woocommerce_breadcrumb( array(
		'delimiter' => '&nbsp;&rsaquo;&nbsp;',
		'before'    => '',
		'after'     => '',
	) );
}
?>
</div>

<div class="ffo-notices">
<?php woocommerce_output_all_notices(); ?>
</div>

<div class="ffo-cat__wrap">
	<h1 class="ffo-cat__title"><?php echo esc_html( $ffo_heading ); ?></h1>

	<div class="ffo-cat__grid">
		<aside class="ffo-side">
			<?php
			// Active-filter count drives the mobile drawer badge (brand slugs + a
			// single price unit when a min or max is set). phpcs:disable WordPress.Security.NonceVerification.Recommended
			$ffo_filter_ct   = count( ffo_active_brands() )
				+ ( ( isset( $_GET['min_price'] ) || isset( $_GET['max_price'] ) ) ? 1 : 0 );
			// ?ff_filters=open renders the drawer expanded for headless capture at
			// <=640 (cache-safe: keyed by URL, not by user).
			$ffo_drawer_open = ( isset( $_GET['ff_filters'] ) && 'open' === $_GET['ff_filters'] ) ? ' open' : '';
			// phpcs:enable WordPress.Security.NonceVerification.Recommended
			?>
			<details class="ffo-drawer"<?php echo $ffo_drawer_open; ?>>
				<summary class="ffo-drawer__btn" aria-label="Filters">
					<span class="ffo-drawer__btn-ic" aria-hidden="true"></span>
					<span class="ffo-drawer__btn-tx">Filters</span>
					<?php if ( $ffo_filter_ct > 0 ) : ?>
						<span class="ffo-drawer__badge"><?php echo (int) $ffo_filter_ct; ?></span>
					<?php endif; ?>
				</summary>
				<div class="ffo-drawer__panel">
					<?php ffo_sidebar( $ffo_current_term ); ?>
				</div>
			</details>
		</aside>

		<div class="ffo-results-col">
			<?php
			if ( function_exists( 'wc_setup_loop' ) ) {
				if ( is_search() ) {
					// Product SEARCH runs on the WP main query. WC_Query only sets
					// loop props for is_post_type_archive/is_tax(product_cat), NOT
					// for is_search(), so result-count/pagination would show 0 here.
					// Derive props from the already-resolved main $wp_query. The
					// category/shop path (else) is byte-identical to prior behaviour,
					// so those live pages are provably unchanged.
					global $wp_query;
					$ffo_paged = get_query_var( 'paged' );
					wc_setup_loop( array(
						'is_search'    => true,
						'total'        => (int) $wp_query->found_posts,
						'total_pages'  => (int) $wp_query->max_num_pages,
						'per_page'     => (int) $wp_query->get( 'posts_per_page' ),
						'current_page' => max( 1, (int) ( $ffo_paged ? $ffo_paged : 1 ) ),
					) );
				} else {
					wc_setup_loop();
				}
			}
			?>
			<?php
			/* This custom shell intentionally renders Woo result-count and ordering
			   directly, so it does not fire woocommerce_before_shop_loop. Render the
			   Exsel no-JS intent navigation explicitly at the same semantic boundary. */
			if ( function_exists( 'ff_exsel_render_browse_intents' ) ) {
				ff_exsel_render_browse_intents();
			}
			?>
			<div class="ffo-infostrip">
				<?php
				woocommerce_result_count();
				woocommerce_catalog_ordering();
				?>
			</div>

			<?php if ( have_posts() ) : ?>
			<div class="ffo-results-head">
				<h2 class="ffo-results-head__h">Results</h2>
				<p class="ffo-results-head__sub">Prices shown include VAT. Volume pricing is applied on eligible lines.</p>
			</div>
			<?php endif; ?>

			<div class="ffo-results">
				<?php
				if ( have_posts() ) :
					while ( have_posts() ) :
						the_post();
						ffo_result_card();
					endwhile;
				else :
					echo '<div class="ffo-empty">';
					wc_get_template( 'loop/no-products-found.php' );
					echo '</div>';
				endif;
				?>
			</div>

			<div class="ffo-pagination">
				<?php woocommerce_pagination(); ?>
			</div>
		</div>
	</div>
</div>

</main>
<?php
/* Graceful broken-image fallback: a dead product-image URL (data-pipeline issue,
   not a template defect) otherwise renders the raw alt text in the row -- which
   Amazon never does. Swap any row image that fails to load (including one that
   already failed before this script ran: complete && naturalWidth===0) for
   WooCommerce's own honest "no image" placeholder. Mechanics untouched; the swap
   guards against a loop by not re-assigning once src is already the placeholder. */
$ffo_ph = function_exists( 'wc_placeholder_img_src' ) ? wc_placeholder_img_src( 'woocommerce_thumbnail' ) : '';
if ( $ffo_ph ) :
?>
<script>
(function(){var ph=<?php echo wp_json_encode( $ffo_ph ); ?>;
document.querySelectorAll('.ffo-card__img img').forEach(function(im){
 function bad(){ if(im.src!==ph){ im.src=ph; im.classList.add('ffo-img--ph'); } }
 if(im.complete && im.naturalWidth===0){ bad(); }
 im.addEventListener('error', bad);
});})();
</script>
<?php endif; ?>
<?php wp_footer(); ?>
</body>
</html>
