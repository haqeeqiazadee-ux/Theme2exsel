<?php
/**
 * Catalogue data the templates read: departments, product identity (brand, GTIN, facts),
 * hero defaults, home cards, facets, most stocked departments. Read-only queries, cached
 * per cache version (inc/setup.php), no network.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Top-level product categories by item count (non-empty; the default "Uncategorized" left out;
 * a name that is a promotion or fails the DMCC gate is always left out - department strip,
 * footer, hero, home cards and search alike).
 *
 * @param int  $limit     Max.
 * @param bool $no_promos Kept for compatibility: promotion names are always left out.
 * @return array[] id, name, slug, count, url
 */
function theme2exsel_top_departments( $limit = 0, $no_promos = false ) {
	if ( ! theme2exsel_wc_active() ) {
		return array();
	}
	$all = theme2exsel_cached(
		'top_departments',
		function () {
			$default = (int) get_option( 'default_product_cat', 0 );
			$terms   = get_terms(
				array(
					'taxonomy'   => 'product_cat',
					'parent'     => 0,
					'hide_empty' => true,
					'orderby'    => 'count',
					'order'      => 'DESC',
				)
			);
			$out     = array();
			if ( is_wp_error( $terms ) ) {
				return $out;
			}
			foreach ( $terms as $t ) {
				if ( (int) $t->term_id === $default && 'uncategorized' === $t->slug ) {
					continue;
				}
				$link = get_term_link( $t );
				if ( is_wp_error( $link ) || '' === theme2exsel_term_label( $t ) ) {
					continue;
				}
				$out[] = array(
					'id'    => (int) $t->term_id,
					'name'  => html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' ),
					'slug'  => $t->slug,
					'count' => (int) theme2exsel_term_count( $t ),
					'url'   => $link,
				);
			}
			usort(
				$out,
				function ( $a, $b ) {
					return $b['count'] - $a['count'];
				}
			);
			return $out;
		}
	);
	return $limit ? array_slice( $all, 0, $limit ) : $all;
}

/**
 * Item count of a category including its descendants (WooCommerce keeps it in term meta).
 *
 * @param WP_Term $term Term.
 * @return int
 */
function theme2exsel_term_count( $term ) {
	$count = function_exists( 'get_term_meta' ) ? get_term_meta( $term->term_id, 'product_count_product_cat', true ) : '';
	return '' !== $count && null !== $count ? (int) $count : (int) $term->count;
}

/**
 * Child categories by item count (a name that is a promotion or fails the gate left out).
 *
 * @param int $parent Parent term id.
 * @param int $limit  Max (0 = all).
 * @return WP_Term[]
 */
function theme2exsel_child_departments( $parent, $limit = 0 ) {
	$terms = get_terms(
		array(
			'taxonomy'   => 'product_cat',
			'parent'     => (int) $parent,
			'hide_empty' => true,
			'orderby'    => 'count',
			'order'      => 'DESC',
			'number'     => $limit ? (int) $limit : 0,
		)
	);
	if ( is_wp_error( $terms ) ) {
		return array();
	}
	return array_values(
		array_filter(
			(array) $terms,
			function ( $t ) {
				return '' !== theme2exsel_term_label( $t );
			}
		)
	);
}

/**
 * The newest product in a category (or anywhere) that has a featured image.
 *
 * @param int   $term_id  Category (0 = any).
 * @param int   $limit    How many.
 * @param int[] $exclude  Product ids to skip.
 * @return int[] Product ids.
 */
function theme2exsel_products_with_image( $term_id = 0, $limit = 1, $exclude = array() ) {
	$args = array(
		'post_type'           => 'product',
		'post_status'         => 'publish',
		'posts_per_page'      => (int) $limit,
		'fields'              => 'ids',
		'no_found_rows'       => true,
		'ignore_sticky_posts' => true,
		'post__not_in'        => array_map( 'intval', (array) $exclude ),
		'meta_query'          => array( array( 'key' => '_thumbnail_id', 'compare' => 'EXISTS' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
		'tax_query'           => array(), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
		'orderby'             => 'date',
		'order'               => 'DESC',
	);
	if ( $term_id ) {
		$args['tax_query'][] = array(
			'taxonomy' => 'product_cat',
			'field'    => 'term_id',
			'terms'    => (int) $term_id,
		);
	}
	$args['tax_query'][] = array(
		'taxonomy' => 'product_visibility',
		'field'    => 'name',
		'terms'    => array( 'exclude-from-catalog' ),
		'operator' => 'NOT IN',
	);
	$q = new WP_Query( $args );
	return array_map( 'intval', (array) $q->posts );
}

/**
 * A category's picture: its own thumbnail, else the newest product photo inside it.
 *
 * @param int $term_id Category.
 * @return int Attachment id (0 = none).
 */
function theme2exsel_term_image( $term_id ) {
	$thumb = (int) get_term_meta( (int) $term_id, 'thumbnail_id', true );
	if ( $thumb ) {
		return $thumb;
	}
	$ids = theme2exsel_products_with_image( $term_id, 1 );
	return $ids ? (int) get_post_thumbnail_id( $ids[0] ) : 0;
}

/**
 * The brand taxonomy in use: the pa_brand attribute, else WooCommerce core Brands
 * (product_brand, WooCommerce 9.6+), else none.
 *
 * @return string Taxonomy name or ''.
 */
function theme2exsel_brand_taxonomy() {
	static $tax = null;
	if ( null !== $tax ) {
		return $tax;
	}
	$tax = '';
	// The taxonomy products actually carry wins: a store can hold pa_brand terms that no product uses
	// (a store may hold many pa_brand terms with none attached; brands live in product_brand).
	foreach ( array( 'product_brand', 'pa_brand' ) as $candidate ) {
		if ( ! taxonomy_exists( $candidate ) ) {
			continue;
		}
		$used = get_terms( array( 'taxonomy' => $candidate, 'hide_empty' => true, 'number' => 1, 'fields' => 'ids' ) );
		if ( ! is_wp_error( $used ) && $used ) {
			$tax = $candidate;
			break;
		}
		if ( '' === $tax ) {
			$tax = $candidate;
		}
	}
	return $tax;
}

/**
 * A product's brand name ('' when it has none, or when the name is a promotion or fails the gate).
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_product_brand( $product ) {
	if ( ! $product ) {
		return '';
	}
	$id = $product->get_parent_id() ? $product->get_parent_id() : $product->get_id();
	foreach ( array( 'pa_brand', 'product_brand' ) as $tax ) {
		if ( ! taxonomy_exists( $tax ) ) {
			continue;
		}
		$names = wc_get_product_terms( $id, $tax, array( 'fields' => 'names' ) );
		if ( $names ) {
			$name = html_entity_decode( (string) $names[0], ENT_QUOTES, 'UTF-8' );
			return theme2exsel_identity_ok( $name, array( $name ) ) ? $name : '';
		}
	}
	$attr = (string) $product->get_attribute( 'brand' );
	return ( '' !== $attr && theme2exsel_identity_ok( $attr, array( $attr ) ) ) ? $attr : '';
}

/**
 * The brand's archive link (a public brand term), else a product search for the name.
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_brand_url( $product ) {
	$brand = theme2exsel_product_brand( $product );
	if ( '' === $brand ) {
		return '';
	}
	$tax = theme2exsel_brand_taxonomy();
	if ( $tax ) {
		$term = get_term_by( 'name', $brand, $tax );
		$tobj = get_taxonomy( $tax );
		if ( $term && $tobj && $tobj->public ) {
			$link = get_term_link( $term );
			if ( ! is_wp_error( $link ) ) {
				return $link;
			}
		}
	}
	return theme2exsel_product_search_url( $brand );
}

/**
 * A product search URL for raw text. The query is encoded exactly once, here (RFC 3986), so the
 * link is right under WordPress core - whose add_query_arg() does not encode values - and never
 * double-encoded ("Acme Office" -> s=Acme%20Office).
 *
 * @param string $q Raw search text.
 * @return string
 */
function theme2exsel_product_search_url( $q ) {
	$home = home_url( '/' );
	$qs   = http_build_query( array( 's' => (string) $q, 'post_type' => 'product' ), '', '&', PHP_QUERY_RFC3986 );
	return $home . ( false === strpos( $home, '?' ) ? '?' : '&' ) . $qs;
}

/**
 * GTIN: WooCommerce's own field (_global_unique_id, WooCommerce 9.2+), else _ean meta, else an
 * "ean"/"gtin" attribute. 8 to 14 digits or nothing - never a guessed code.
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_product_gtin( $product ) {
	if ( ! $product ) {
		return '';
	}
	$candidates = array();
	if ( method_exists( $product, 'get_global_unique_id' ) ) {
		$candidates[] = $product->get_global_unique_id();
	} else {
		$candidates[] = $product->get_meta( '_global_unique_id', true );
	}
	$candidates[] = $product->get_meta( '_ean', true );
	$candidates[] = $product->get_attribute( 'ean' );
	$candidates[] = $product->get_attribute( 'gtin' );
	foreach ( $candidates as $raw ) {
		$digits = preg_replace( '/\D/', '', (string) $raw );
		if ( strlen( $digits ) >= 8 && strlen( $digits ) <= 14 && strlen( $digits ) === strlen( trim( (string) $raw ) ) ) {
			return $digits;
		}
	}
	return '';
}

/**
 * Visible attributes as (label, value) facts, brand and tier-D names left out.
 *
 * @param WC_Product $product Product.
 * @param int        $limit   Max (0 = all).
 * @return array[] label, value
 */
function theme2exsel_product_facts( $product, $limit = 0 ) {
	$out = array();
	if ( ! $product ) {
		return $out;
	}
	foreach ( $product->get_attributes() as $key => $attr ) {
		if ( ! is_object( $attr ) || ! $attr->get_visible() ) {
			continue;
		}
		$name = $attr->get_name();
		if ( in_array( $name, array( 'pa_brand', 'brand', 'pa_ean', 'ean', 'pa_gtin', 'gtin' ), true ) ) {
			continue;
		}
		$label = wc_attribute_label( $name, $product );
		if ( theme2exsel_is_tier_d_row( $label ) ) {
			continue;
		}
		if ( $attr->is_taxonomy() ) {
			$values = wc_get_product_terms( $product->get_id(), $name, array( 'fields' => 'names' ) );
		} else {
			$values = $attr->get_options();
		}
		$value = trim( implode( ', ', array_map( 'strval', (array) $values ) ) );
		if ( '' === $value || ! theme2exsel_dmcc_value_ok( $value ) ) {
			continue;
		}
		$out[] = array(
			'label' => html_entity_decode( $label, ENT_QUOTES, 'UTF-8' ),
			'value' => html_entity_decode( $value, ENT_QUOTES, 'UTF-8' ),
		);
		if ( $limit && count( $out ) >= $limit ) {
			break;
		}
	}
	return $out;
}

/**
 * Decode a JSON meta value (the ff_* contract) into an array, or an empty array.
 *
 * @param int    $post_id Post.
 * @param string $key     Meta key.
 * @return array
 */
function theme2exsel_json_meta( $post_id, $key ) {
	$raw = get_post_meta( (int) $post_id, $key, true );
	if ( is_array( $raw ) ) {
		return $raw;
	}
	if ( ! is_string( $raw ) || '' === trim( $raw ) ) {
		return array();
	}
	$data = json_decode( $raw, true );
	return is_array( $data ) ? $data : array();
}

/**
 * Brand facet for a listing: brand name => product count within the current category (or the
 * whole shop). Empty when the store has no brand taxonomy - the facet is then not rendered.
 *
 * @param int $term_id Category (0 = shop).
 * @return array
 */
function theme2exsel_brand_facet( $term_id ) {
	$tax = theme2exsel_brand_taxonomy();
	if ( '' === $tax ) {
		return array();
	}
	return theme2exsel_cached(
		'brand_facet_' . $tax . '_' . (int) $term_id,
		function () use ( $tax, $term_id ) {
			$args = array(
				'post_type'      => 'product',
				'post_status'    => 'publish',
				'posts_per_page' => 5000,
				'fields'         => 'ids',
				'no_found_rows'  => true,
			);
			if ( $term_id ) {
				$args['tax_query'] = array( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
					array(
						'taxonomy'         => 'product_cat',
						'field'            => 'term_id',
						'terms'            => (int) $term_id,
						'include_children' => true,
					),
				);
			}
			$ids    = get_posts( $args );
			$counts = array();
			foreach ( array_chunk( (array) $ids, 500 ) as $chunk ) {
				$rows = wp_get_object_terms( $chunk, $tax, array( 'fields' => 'all_with_object_id' ) );
				if ( is_wp_error( $rows ) ) {
					continue;
				}
				foreach ( $rows as $row ) {
					$name = html_entity_decode( $row->name, ENT_QUOTES, 'UTF-8' );
					if ( ! theme2exsel_identity_ok( $name, array( $name ) ) ) {
						continue;
					}
					$counts[ $name ] = isset( $counts[ $name ] ) ? $counts[ $name ] + 1 : 1;
				}
			}
			arsort( $counts );
			return array_slice( $counts, 0, 14, true );
		}
	);
}

/**
 * In-stock product count for a category (or the whole shop).
 *
 * @param int $term_id Category (0 = shop).
 * @return int
 */
function theme2exsel_instock_count( $term_id ) {
	return (int) theme2exsel_cached(
		'instock_' . (int) $term_id,
		function () use ( $term_id ) {
			$tax = array(
				array(
					'taxonomy' => 'product_visibility',
					'field'    => 'name',
					'terms'    => array( 'outofstock' ),
					'operator' => 'NOT IN',
				),
			);
			if ( $term_id ) {
				$tax[] = array(
					'taxonomy' => 'product_cat',
					'field'    => 'term_id',
					'terms'    => (int) $term_id,
				);
			}
			$q = new WP_Query(
				array(
					'post_type'      => 'product',
					'post_status'    => 'publish',
					'posts_per_page' => 1,
					'fields'         => 'ids',
					'tax_query'      => $tax, // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
				)
			);
			return (int) $q->found_posts;
		}
	);
}

/**
 * Footer "Most stocked departments": leaf categories by the store's own item count, largest
 * first, 26 of them; promotion names left out; two leaves with one name carry their parent's.
 *
 * @return array[] name, count, url
 */
function theme2exsel_most_stocked() {
	if ( ! theme2exsel_wc_active() ) {
		return array();
	}
	return theme2exsel_cached(
		'most_stocked',
		function () {
			$terms = get_terms(
				array(
					'taxonomy'   => 'product_cat',
					'hide_empty' => true,
				)
			);
			if ( is_wp_error( $terms ) ) {
				return array();
			}
			$parents = array();
			$names   = array();
			foreach ( $terms as $t ) {
				$parents[ (int) $t->parent ] = true;
				$names[ (int) $t->term_id ]  = html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' );
			}
			$leaves = array();
			foreach ( $terms as $t ) {
				if ( isset( $parents[ (int) $t->term_id ] ) || 'uncategorized' === $t->slug ) {
					continue;
				}
				$name = $names[ (int) $t->term_id ];
				if ( ! theme2exsel_identity_ok( $name ) ) {
					continue;
				}
				$link = get_term_link( $t );
				if ( is_wp_error( $link ) ) {
					continue;
				}
				$leaves[] = array(
					'name'   => $name,
					'parent' => isset( $names[ (int) $t->parent ] ) ? $names[ (int) $t->parent ] : '',
					'count'  => (int) $t->count,
					'url'    => $link,
				);
			}
			usort(
				$leaves,
				function ( $a, $b ) {
					return ( $b['count'] - $a['count'] ) ? $b['count'] - $a['count'] : strcmp( $a['name'], $b['name'] );
				}
			);
			$leaves = array_slice( $leaves, 0, 26 );
			$seen   = array_count_values( wp_list_pluck( $leaves, 'name' ) );
			foreach ( $leaves as $i => $leaf ) {
				if ( $seen[ $leaf['name'] ] > 1 && '' !== $leaf['parent'] && theme2exsel_identity_ok( $leaf['parent'] ) ) {
					$leaves[ $i ]['name'] = $leaf['name'] . ' (' . $leaf['parent'] . ')';
				}
			}
			return $leaves;
		}
	);
}

/** The approved IT catalogue home applies only to the English source catalogue. */
function theme2exsel_approved_home_available() {
	$locale = function_exists( 'pll_current_language' ) ? pll_current_language( 'locale' ) : '';
	$locale = $locale ? $locale : ( function_exists( 'get_locale' ) ? get_locale() : 'en_GB' );
	if ( ! theme2exsel_wc_active() || 'en_GB' !== $locale ) {
		return false;
	}
	// The fixed reference home only applies to a store that carries its departments (at least three of the five,
	// stocked). Any other store gets the home built from its own largest departments.
	static $has = null;
	if ( null === $has ) {
		$found = 0;
		foreach ( array( 'computers-accessories', 'laser-printers-printers-consumables', 'networking', 'hard-drives', 'monitors' ) as $slug ) {
			$found += theme2exsel_approved_term( $slug ) ? 1 : 0;
		}
		$has = $found >= 3;
	}
	return (bool) apply_filters( 'theme2exsel_approved_home_available', $has );
}

/** Resolve one real, stocked source category by slug. */
function theme2exsel_approved_term( $slug ) {
	$term = get_term_by( 'slug', $slug, 'product_cat' );
	return $term && ! is_wp_error( $term ) && theme2exsel_term_count( $term ) > 0 ? $term : null;
}

/** The six departments and trade tile from the founder-approved home reference. */
function theme2exsel_approved_hero_tiles() {
	return theme2exsel_cached( 'approved_hero_tiles', function () {
	$definitions = array(
		array( 'computers-accessories', 'Computers & Accessories', 'blue', array( 'computer-components', 'motherboards-components', 'laptops-computers' ) ),
		array( 'laser-printers-printers-consumables', 'Printers & ink', 'orange', array( 'laser-printers-printers-consumables', 'ink-cartridges', 'toner-cartridges-printers-consumables' ) ),
		array( 'networking', 'Networking & Wi-Fi', 'purple', array( 'networking', 'router', 'network-switches-computers-accessories' ) ),
		array( 'hard-drives', 'Storage & drives', 'lilac', array( 'hard-drives', 'data-storage', 'internal-hard-drives-hdd' ) ),
		array( '', 'Trade account', 'ink', array() ),
		array( 'monitors', 'Monitors & displays', 'lime', array( 'monitors', 'flat-screen', 'computer-monitors' ) ),
	);
	$out = array();
	foreach ( $definitions as $def ) {
		$term = $def[0] ? theme2exsel_approved_term( $def[0] ) : null;
		if ( $def[0] && ! $term ) {
			continue;
		}
		$images = array();
		foreach ( $def[3] as $slug ) {
			$source = theme2exsel_approved_term( $slug );
			if ( $source ) {
				$image = theme2exsel_term_image( $source->term_id );
				if ( $image && ! in_array( $image, $images, true ) ) {
					$images[] = $image;
				}
			}
		}
		if ( $term && count( $images ) < 3 ) {
			foreach ( theme2exsel_products_with_image( $term->term_id, 3 ) as $pid ) {
				$image = (int) get_post_thumbnail_id( $pid );
				if ( $image && ! in_array( $image, $images, true ) ) {
					$images[] = $image;
				}
			}
		}
		$link = $term ? get_term_link( $term ) : theme2exsel_route( 'account' );
		if ( 'Printers & ink' === $def[1] ) {
			$link = theme2exsel_product_search_url( 'printer' );
		}
		if ( is_wp_error( $link ) ) {
			continue;
		}
		$out[] = array(
			'title'  => $def[1],
			'sub'    => 'Printers & ink' === $def[1] ? 'Browse printers, ink and toner' : ( $term ? sprintf( __( '%s items for trade buyers', 'theme2exsel' ), number_format_i18n( theme2exsel_term_count( $term ) ) ) : 'Single units, trade pricing on enquiry.' ),
			'colour' => $def[2],
			'url'    => $link,
			'cta'    => $term ? __( 'Shop now', 'theme2exsel' ) : __( 'Open a trade account', 'theme2exsel' ),
			'images' => array_slice( $images, 0, 3 ),
		);
	}
	return $out;
	} );
}

/** Build a four-photo card from real stocked categories in the approved order. */
function theme2exsel_approved_card( $id, $title, $more_slug, $slugs ) {
	$items = array();
	foreach ( in_array( $id, array( 'ink', 'cables' ), true ) ? array() : $slugs as $slug ) {
		$term = theme2exsel_approved_term( $slug );
		if ( ! $term ) {
			continue;
		}
		$link  = get_term_link( $term );
		$image = theme2exsel_term_image( $term->term_id );
		if ( ! is_wp_error( $link ) && $image ) {
			$items[] = array( 'name' => html_entity_decode( $term->name, ENT_QUOTES, 'UTF-8' ), 'url' => $link, 'count' => theme2exsel_term_count( $term ), 'image' => $image, 'dept' => true );
		}
		if ( count( $items ) >= 4 ) {
			break;
		}
	}
	$seen_products = array();
	foreach ( $slugs as $slug ) {
		if ( count( $items ) >= 4 ) {
			break;
		}
		$term = theme2exsel_approved_term( $slug );
		if ( ! $term ) {
			continue;
		}
		foreach ( theme2exsel_products_with_image( $term->term_id, 8 ) as $pid ) {
			if ( count( $items ) >= 4 ) {
				break;
			}
			if ( isset( $seen_products[ $pid ] ) ) {
				continue;
			}
			$seen_products[ $pid ] = true;
			$product = wc_get_product( $pid );
			if ( ! $product || ! theme2exsel_product_title_ok( $product ) ) {
				continue;
			}
			$items[] = array( 'name' => theme2exsel_product_title( $product ), 'url' => get_permalink( $pid ), 'count' => 0, 'image' => (int) get_post_thumbnail_id( $pid ), 'dept' => false );
		}
	}
	$more = theme2exsel_approved_term( $more_slug );
	$link = $more ? get_term_link( $more ) : theme2exsel_route( 'shop' );
	if ( 'printers' === $id ) {
		$link = theme2exsel_product_search_url( 'printer' );
	}
	if ( count( $items ) < 4 || is_wp_error( $link ) ) {
		return null;
	}
	return array( 'id' => $id, 'title' => $title, 'url' => $link, 'kind' => 'depts', 'items' => $items );
}

/** The department rows of the approved source-catalogue home. */
function theme2exsel_approved_home_cards() {
	return theme2exsel_cached( 'approved_home_cards', function () {
		$definitions = array(
			array( 'computers', 'Computers & Accessories', 'computers-accessories', array( 'computer-components', 'motherboards-components', 'memory', 'laptops-computers', 'monitors' ) ),
			array( 'printers', 'Printers & ink', 'laser-printers-printers-consumables', array( 'laser-printers-printers-consumables', 'inkjet-printers-printers-consumables', 'ink-cartridges', 'toner-cartridges-printers-consumables', 'ink-cartridge' ) ),
			array( 'networking', 'Networking & Wi-Fi', 'networking', array( 'router', 'wireless-access-points-computers-accessories', 'network-switches-computers-accessories', 'network-camera', 'networking' ) ),
			array( 'storage', 'Storage & drives', 'hard-drives', array( 'hard-drives', 'data-storage', 'external-hard-drives-storage', 'internal-hard-drives-hdd', 'external-solid-state-drives' ) ),
			array( 'monitors', 'Monitors & displays', 'monitors', array( 'monitors', 'flat-screen', 'computer-monitors', 'flatscreen-accessory', 'display-accessory' ) ),
			array( 'input', 'Keyboards & mice', 'data-input-devices', array( 'keyboard', 'mice-peripherals', 'data-input-devices', 'keyboard-mouse-combos', 'computer-keyboards' ) ),
			array( 'power', 'Power & cooling', 'power-supplies', array( 'power-supplies', 'case-fans', 'cpu-coolers', 'fans-cooling', 'chargers-power-banks' ) ),
			array( 'ink', 'Ink & toner', 'ink-cartridges', array( 'ink-cartridges', 'ink-cartridge', 'toner-cartridges-printers-consumables', 'toner-ink', 'drum-units' ) ),
			array( 'cables', 'Cables & adapters', 'computer-cables', array( 'computer-cables', 'cables-adaptors', 'cable-adapter', 'cable', 'peripherals' ) ),
			array( 'essentials', 'Trade essentials', 'computers-accessories', array( 'consumer-audio-video-equipment', 'graphics-cards-gpu', 'headsets-audio', 'desktop-cpu', 'data-input-devices' ) ),
		);
		$out = array();
		foreach ( $definitions as $def ) {
			$card = theme2exsel_approved_card( $def[0], $def[1], $def[2], $def[3] );
			if ( $card ) {
				$out[] = $card;
			}
		}
		return $out;
	} );
}

/** Four image-led product cards for the brands shown in the approved reference. */
function theme2exsel_approved_brand_cards() {
	return theme2exsel_cached( 'approved_brand_cards', function () {
		$out = array();
		foreach ( array( 'HP', 'Epson', 'StarTech.com', 'TP-Link' ) as $brand ) {
			$q = new WP_Query( array(
				'post_type' => 'product', 'post_status' => 'publish', 'posts_per_page' => 40,
				'fields' => 'ids', 'no_found_rows' => true, 's' => 'StarTech.com' === $brand ? 'StarTech' : $brand,
				'meta_query' => array( array( 'key' => '_thumbnail_id', 'compare' => 'EXISTS' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
			) );
			$items = array();
			foreach ( $q->posts as $pid ) {
				$product = wc_get_product( $pid );
				if ( ! $product || ! theme2exsel_product_title_ok( $product ) ) {
					continue;
				}
				$name = theme2exsel_product_title( $product );
				if ( ! preg_match( '/(?<![\pL\pN])' . preg_quote( $brand, '/' ) . '(?![\pL\pN])/iu', $name ) ) {
					continue;
				}
				$image = (int) get_post_thumbnail_id( $pid );
				if ( ! $image ) {
					continue;
				}
				$items[] = array( 'name' => $name, 'url' => get_permalink( $pid ), 'count' => 0, 'image' => $image, 'dept' => false );
				if ( count( $items ) >= 4 ) {
					break;
				}
			}
			if ( count( $items ) >= 4 ) {
				$out[] = array( 'id' => 'brand-' . sanitize_title( $brand ), 'title' => 'Shop ' . $brand, 'url' => theme2exsel_product_search_url( $brand ), 'kind' => 'products', 'items' => $items );
			}
		}
		return $out;
	} );
}

/**
 * The six hero tiles: each field from the Customizer, else from the six largest categories
 * that have a thumbnail (then the largest without). Images: Customizer picks, else the
 * category thumbnail and the newest product photos inside it (three per tile).
 *
 * @return array[] title, sub, colour, url, images[]
 */
function theme2exsel_hero_tiles() {
	if ( theme2exsel_approved_home_available() ) {
		return theme2exsel_approved_hero_tiles();
	}
	$derived = theme2exsel_wc_active() ? theme2exsel_cached(
		'hero_defaults',
		function () {
			$tops  = theme2exsel_top_departments( 0, true );
			$pool  = array();
			$later = array();
			foreach ( $tops as $d ) {
				if ( (int) get_term_meta( $d['id'], 'thumbnail_id', true ) ) {
					$pool[] = $d;
				} else {
					$later[] = $d;
				}
			}
			if ( count( $pool ) < 6 ) {
				foreach ( $tops as $d ) {
					foreach ( theme2exsel_child_departments( $d['id'], 6 ) as $child ) {
						if ( (int) get_term_meta( $child->term_id, 'thumbnail_id', true ) ) {
							$link = get_term_link( $child );
							if ( ! is_wp_error( $link ) ) {
								$pool[] = array(
									'id'    => (int) $child->term_id,
									'name'  => html_entity_decode( $child->name, ENT_QUOTES, 'UTF-8' ),
									'count' => theme2exsel_term_count( $child ),
									'url'   => $link,
								);
							}
						}
					}
				}
				usort(
					$pool,
					function ( $a, $b ) {
						return $b['count'] - $a['count'];
					}
				);
			}
			$pool = array_slice( array_merge( $pool, $later ), 0, 6 );
			$out  = array();
			foreach ( $pool as $d ) {
				$imgs  = array();
				$thumb = (int) get_term_meta( $d['id'], 'thumbnail_id', true );
				if ( $thumb ) {
					$imgs[] = $thumb;
				}
				foreach ( theme2exsel_products_with_image( $d['id'], 3 - count( $imgs ) ) as $pid ) {
					$imgs[] = (int) get_post_thumbnail_id( $pid );
				}
				$out[] = array(
					'title'  => $d['name'],
					'count'  => (int) $d['count'],
					'url'    => $d['url'],
					'images' => array_values( array_filter( $imgs ) ),
				);
			}
			return $out;
		}
	) : array();

	$palette = array( 'blue', 'orange', 'purple', 'lilac', 'lime', 'ink' );
	$tiles   = array();
	for ( $i = 0; $i < 6; $i++ ) {
		$def   = isset( $derived[ $i ] ) ? $derived[ $i ] : array( 'title' => '', 'count' => 0, 'url' => '', 'images' => array() );
		$title = trim( (string) get_theme_mod( "t2x_hero_{$i}_title", '' ) );
		$title = ( '' !== $title && theme2exsel_identity_ok( $title ) ) ? $title : $def['title'];
		if ( '' === $title || ! theme2exsel_identity_ok( $title ) ) {
			continue;
		}
		$sub = trim( (string) get_theme_mod( "t2x_hero_{$i}_sub", '' ) );
		$sub = ( '' !== $sub && theme2exsel_dmcc_text_ok( $sub ) ) ? $sub : '';
		if ( '' === $sub && $def['count'] ) {
			/* translators: %s: number of items */
			$sub = sprintf( __( '%s items for trade buyers', 'theme2exsel' ), number_format_i18n( $def['count'] ) );
		}
		$url    = theme2exsel_resolve_url( (string) get_theme_mod( "t2x_hero_{$i}_link", '' ) );
		$url    = '' !== $url ? $url : $def['url'];
		$colour = theme2exsel_sanitize_hero_colour( (string) get_theme_mod( "t2x_hero_{$i}_colour", $palette[ $i ] ) );
		$images = array();
		for ( $k = 0; $k < 3; $k++ ) {
			$img = absint( get_theme_mod( "t2x_hero_{$i}_img{$k}", 0 ) );
			if ( $img ) {
				$images[] = $img;
			}
		}
		$tiles[] = array(
			'title'  => $title,
			'sub'    => $sub,
			'colour' => $colour ? $colour : $palette[ $i ],
			'url'    => $url,
			'images' => $images ? $images : $def['images'],
		);
	}
	return $tiles;
}

/**
 * Home quad cards: for each large department (top level first, then the largest
 * sub-departments), four children with pictures, filled with products when short; a card
 * that still has fewer than four pictures is dropped, never rendered with empty slots.
 *
 * @param int $max Max cards.
 * @return array[] id, title, url, kind (depts|products), items[] (name, url, count, image)
 */
function theme2exsel_home_cards( $max = 11 ) {
	if ( ! theme2exsel_wc_active() ) {
		return array();
	}
	if ( theme2exsel_approved_home_available() ) {
		return array_slice( theme2exsel_approved_home_cards(), 0, $max );
	}
	return theme2exsel_cached(
		'home_cards_' . (int) $max,
		function () use ( $max ) {
			$tops   = theme2exsel_top_departments( 0, true );
			$queue  = $tops;
			$seen   = array();
			$cards  = array();
			$second = array();
			foreach ( $tops as $d ) {
				foreach ( theme2exsel_child_departments( $d['id'], 8 ) as $child ) {
					$link = get_term_link( $child );
					if ( is_wp_error( $link ) ) {
						continue;
					}
					$second[] = array(
						'id'    => (int) $child->term_id,
						'name'  => html_entity_decode( $child->name, ENT_QUOTES, 'UTF-8' ),
						'count' => theme2exsel_term_count( $child ),
						'url'   => $link,
					);
				}
			}
			usort(
				$second,
				function ( $a, $b ) {
					return $b['count'] - $a['count'];
				}
			);
			$queue = array_merge( $queue, $second );
			foreach ( $queue as $d ) {
				if ( count( $cards ) >= $max || isset( $seen[ $d['id'] ] ) ) {
					continue;
				}
				$seen[ $d['id'] ] = true;
				$items            = array();
				foreach ( theme2exsel_child_departments( $d['id'], 12 ) as $child ) {
					if ( count( $items ) >= 4 ) {
						continue;
					}
					$img  = theme2exsel_term_image( $child->term_id );
					$link = get_term_link( $child );
					if ( $img && ! is_wp_error( $link ) ) {
						$items[] = array(
							'name'  => html_entity_decode( $child->name, ENT_QUOTES, 'UTF-8' ),
							'url'   => $link,
							'count' => theme2exsel_term_count( $child ),
							'image' => $img,
							'dept'  => true,
						);
					}
				}
				$kind = 'depts';
				if ( count( $items ) < 4 ) {
					$kind = $items ? 'depts' : 'products';
					foreach ( theme2exsel_products_with_image( $d['id'], 8 ) as $pid ) {
						$p = wc_get_product( $pid );
						if ( count( $items ) >= 4 || ! $p || ! theme2exsel_product_title_ok( $p ) ) {
							continue;
						}
						$items[] = array(
							'name'  => html_entity_decode( theme2exsel_product_title( $p ), ENT_QUOTES, 'UTF-8' ),
							'url'   => get_permalink( $pid ),
							'count' => 0,
							'image' => (int) get_post_thumbnail_id( $pid ),
							'dept'  => false,
						);
					}
				}
				if ( count( $items ) < 4 ) {
					continue;
				}
				$cards[] = array(
					'id'    => $d['id'],
					'title' => $d['name'],
					'url'   => $d['url'],
					'kind'  => $kind,
					'items' => $items,
				);
			}
			return $cards;
		}
	);
}

/**
 * Home "Shop by brand" card: the four brands with the most products, each with a photo.
 *
 * @return array[] name, url, image
 */
function theme2exsel_home_brands() {
	$tax = theme2exsel_brand_taxonomy();
	if ( '' === $tax ) {
		return array();
	}
	return theme2exsel_cached(
		'home_brands_' . $tax,
		function () use ( $tax ) {
			$terms = get_terms(
				array(
					'taxonomy'   => $tax,
					'hide_empty' => true,
					'orderby'    => 'count',
					'order'      => 'DESC',
					'number'     => 8,
				)
			);
			$out   = array();
			if ( is_wp_error( $terms ) ) {
				return $out;
			}
			foreach ( $terms as $t ) {
				if ( count( $out ) >= 4 ) {
					break;
				}
				$q = new WP_Query(
					array(
						'post_type'      => 'product',
						'post_status'    => 'publish',
						'posts_per_page' => 1,
						'fields'         => 'ids',
						'no_found_rows'  => true,
						'meta_query'     => array( array( 'key' => '_thumbnail_id', 'compare' => 'EXISTS' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
						'tax_query'      => array( array( 'taxonomy' => $tax, 'field' => 'term_id', 'terms' => (int) $t->term_id ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
					)
				);
				if ( ! $q->posts ) {
					continue;
				}
				$name = html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' );
				if ( ! theme2exsel_identity_ok( $name, array( $name ) ) ) {
					continue;
				}
				$tobj = get_taxonomy( $tax );
				$link = ( $tobj && $tobj->public ) ? get_term_link( $t ) : '';
				if ( ! $link || is_wp_error( $link ) ) {
					$link = theme2exsel_product_search_url( $name );
				}
				$out[] = array(
					'name'  => $name,
					'url'   => $link,
					'image' => (int) get_post_thumbnail_id( (int) $q->posts[0] ),
				);
			}
			return count( $out ) >= 4 ? $out : array();
		}
	);
}

/**
 * The newest products (visible, published).
 *
 * @param int $limit How many.
 * @return int[] Product ids.
 */
function theme2exsel_new_in( $limit ) {
	if ( ! theme2exsel_wc_active() ) {
		return array();
	}
	// The rail is image-led. Recent imports may have no featured image, and showing
	// those products first leaves a row of empty grey boxes on the home page.
	$department = theme2exsel_approved_home_available() ? theme2exsel_approved_term( 'computers-accessories' ) : null;
	return theme2exsel_products_with_image( $department ? $department->term_id : 0, max( 1, (int) $limit ) * 3 );
}

/**
 * The date the catalogue last changed (newest product modification), for provenance lines.
 *
 * @return string Y-m-d or ''.
 */
function theme2exsel_catalogue_updated() {
	if ( ! theme2exsel_wc_active() ) {
		return '';
	}
	return (string) theme2exsel_cached(
		'catalogue_updated',
		function () {
			$ids = get_posts(
				array(
					'post_type'      => 'product',
					'post_status'    => 'publish',
					'posts_per_page' => 1,
					'orderby'        => 'modified',
					'order'          => 'DESC',
					'fields'         => 'ids',
				)
			);
			return $ids ? get_the_modified_date( 'Y-m-d', (int) $ids[0] ) : '';
		}
	);
}
