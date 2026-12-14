<?php
/**
 * Plugin Name: Envision home - priced products only
 * Description: Founder 2026-11-20: every product on the envision-connect.com home page has a price, and every priced
 * product appears there. The English home is served from envision-templates/front-page.php (a copy of the live
 * theme's front page, see that file); this file builds the product data it shows. Department and brand tiles stay.
 *
 * The pool is every published, catalogue-visible product the theme itself shows with a price
 * (theme2exsel_product_has_price), in any stock state and with or without a photo, newest first. Prices reach
 * products only through WooCommerce's own _price index (envision-pricing-bridge.php sets presentation, not prices),
 * so a positive _price narrows the query and the theme's predicate decides. The rail lists the whole pool; cards use
 * pool products that have a photo. When fewer than four pool products have a photo, the theme's own front page is
 * used unchanged, so a pricing outage can never leave the home page empty.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_HOME_POOL_MIN = 4;      // fewer priced products than one card: fall back to the theme's own home
const ENVISION_HOME_POOL_PAGE = 200;   // query page size; every page is read, so this is not a cap
const ENVISION_HOME_BRAND_CARDS = 4;   // the theme shows four brand cards

/** The theme functions the priced home calls; all exist in the live theme (checked 2026-11-20). */
function envision_home_priced_theme_ready(): bool {
	foreach ( array( 'theme2exsel_home_cards', 'theme2exsel_quad_card_html', 'theme2exsel_quote_card_html', 'theme2exsel_product_has_price',
		'theme2exsel_price_or_enquiry_html', 'theme2exsel_product_title_ok', 'theme2exsel_product_title', 'theme2exsel_product_brand',
		'theme2exsel_image_html', 'theme2exsel_approved_home_available', 'theme2exsel_product_search_url', 'theme2exsel_icon',
		'theme2exsel_hero', 'theme2exsel_answer_card', 'theme2exsel_signin_strip', 'theme2exsel_top_departments', 'theme2exsel_provenance',
		'theme2exsel_catalogue_provenance', 'theme2exsel_dmcc_clean_html', 'theme2exsel_assistant_slot', 'theme2exsel_approved_term', 'theme2exsel_term_image', 'theme2exsel_products_with_image',
		'theme2exsel_term_count', 'theme2exsel_route', 'theme2exsel_cached', 'wc_get_product' ) as $fn ) {
		if ( ! function_exists( $fn ) ) {
			return false;
		}
	}
	return true;
}

/**
 * Product ids the home must show: every published, catalogue-visible product with a shown price, newest first.
 *
 * @return int[]
 */
function envision_home_priced_pool(): array {
	static $pool = null;
	if ( null !== $pool ) {
		return $pool;
	}
	$pool = array();
	if ( ! function_exists( 'theme2exsel_product_has_price' ) || ! function_exists( 'wc_get_product' ) ) {
		return $pool;
	}
	for ( $page = 1; ; ++$page ) {
		$q = new WP_Query( array(
			'post_type'           => 'product',
			'post_status'         => 'publish',
			'posts_per_page'      => ENVISION_HOME_POOL_PAGE,
			'paged'               => $page,
			'fields'              => 'ids',
			'no_found_rows'       => true,
			'ignore_sticky_posts' => true,
			'orderby'             => array( 'date' => 'DESC', 'ID' => 'DESC' ),
			'meta_query'          => array( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
				array( 'key' => '_price', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(12,2)' ),
			),
			'tax_query'           => array( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
				array( 'taxonomy' => 'product_visibility', 'field' => 'name', 'terms' => array( 'exclude-from-catalog' ), 'operator' => 'NOT IN' ),
			),
		) );
		foreach ( $q->posts as $pid ) {
			$product = wc_get_product( (int) $pid );
			if ( $product && $product->is_visible() && theme2exsel_product_has_price( $product, 'listing' ) ) {
				$pool[] = (int) $pid;
			}
		}
		if ( count( $q->posts ) < ENVISION_HOME_POOL_PAGE ) {
			break;
		}
	}
	$pool = array_values( array_unique( $pool ) );
	return $pool;
}

/** A pool product can be a card tile: it has a photo. Products without one still appear in the rail. */
function envision_home_has_photo( int $pid ): bool {
	$product = wc_get_product( $pid );
	return $product && (int) $product->get_image_id() > 0 && '' !== (string) wp_get_attachment_url( (int) $product->get_image_id() );
}

/** The pool products that can be card tiles. */
function envision_home_card_pool( array $pool ): array {
	return array_values( array_filter( $pool, 'envision_home_has_photo' ) );
}

/**
 * theme2exsel 2.0.0 applies its fixed reference home only to a store that stocks at least three of five named departments;
 * theme2exsel 1.2.5 answered true for every English WooCommerce store. This store's home is built here from its own departments, so it
 * keeps the 1.2.5 answer through the filter 2.0.0 offers (the filter does not exist in 1.2.5, so this is inert there).
 */
add_filter( 'theme2exsel_approved_home_available', static function ( $has ) {
	return 'envision-connect.com' === wp_parse_url( home_url(), PHP_URL_HOST ) ? true : $has;
} );

/** The priced home serves this request: English home, theme functions present, enough priced products. */
function envision_home_priced_active(): bool {
	return ! is_admin() && is_front_page() && envision_home_priced_theme_ready() && theme2exsel_approved_home_available()
		&& count( envision_home_card_pool( envision_home_priced_pool() ) ) >= ENVISION_HOME_POOL_MIN;
}

add_filter( 'template_include', function ( $template ) {
	if ( ! envision_home_priced_active() ) {
		return $template;
	}
	$path = __DIR__ . '/envision-templates/front-page.php';
	return is_readable( $path ) ? $path : $template;
}, 99 );

/** The department a category belongs to: its top-level ancestor, or itself at the top. */
function envision_home_root_term( int $tid ): int {
	$up = get_ancestors( $tid, 'product_cat', 'taxonomy' );
	return $up ? (int) end( $up ) : $tid;
}

/** The product category a theme tile links to (its URL ends in the category slug), or 0. */
function envision_home_url_term( string $url ): int {
	$slug = basename( trim( (string) wp_parse_url( $url, PHP_URL_PATH ), '/' ) );
	$term = '' !== $slug ? get_term_by( 'slug', $slug, 'product_cat' ) : false;
	return $term ? (int) $term->term_id : 0;
}

/**
 * The departments of a product.
 *
 * @return int[] top-level product_cat term ids
 */
function envision_home_product_roots( int $pid ): array {
	$roots = array();
	foreach ( wc_get_product_term_ids( $pid, 'product_cat' ) as $tid ) {
		$roots[ envision_home_root_term( (int) $tid ) ] = true;
	}
	return array_keys( $roots );
}

/** A tile for one pool product, in the shape theme2exsel_quad_card_html() takes (product_id gives it its price line). */
function envision_home_product_item( int $pid ): array {
	$product = wc_get_product( $pid );
	return array(
		'name'       => theme2exsel_product_title( $product ),
		'url'        => get_permalink( $pid ),
		'count'      => 0,
		'image'      => (int) $product->get_image_id(),
		'dept'       => false,
		'product_id' => $pid,
	);
}

/**
 * Category tiles from the given departments that the card does not show yet, largest first.
 *
 * @param int[] $roots Department term ids.
 * @param array $shown Term id => true for categories already on the card.
 * @param int   $need  How many tiles are wanted.
 * @return array[]
 */
function envision_home_category_tiles( array $roots, array $shown, int $need ): array {
	$cands = array();
	foreach ( $roots as $root ) {
		$terms = get_terms( array( 'taxonomy' => 'product_cat', 'parent' => $root, 'hide_empty' => true ) );
		if ( is_wp_error( $terms ) || ! is_array( $terms ) ) {
			continue;
		}
		foreach ( $terms as $term ) {
			if ( ! isset( $shown[ $term->term_id ] ) ) {
				$cands[] = $term;
			}
		}
	}
	usort( $cands, function ( $a, $b ) {
		return ( (int) $b->count - (int) $a->count ) ?: strcmp( $a->name, $b->name );
	} );
	$out = array();
	foreach ( $cands as $term ) {
		if ( count( $out ) >= $need ) {
			break;
		}
		$image = function_exists( 'theme2exsel_term_image' ) ? (int) theme2exsel_term_image( $term->term_id ) : 0;
		$link  = get_term_link( $term );
		if ( $image && ! is_wp_error( $link ) ) {
			$out[] = array( 'name' => html_entity_decode( $term->name, ENT_QUOTES, 'UTF-8' ), 'url' => $link, 'count' => (int) $term->count, 'image' => $image, 'dept' => true );
		}
	}
	return $out;
}

/**
 * The theme's department cards with every product tile replaced by a priced product from the same department.
 * A card's departments are those of its category tiles, its "See more" link and the products the theme picked for it.
 * Category tiles stay. A card short of priced products is topped up with more category tiles from its departments;
 * a card that still has fewer than four tiles is dropped, as the theme does.
 *
 * A card whose products all came from departments with no priced product is returned marked 'filler'.
 *
 * @param array[] $cards theme2exsel_home_cards() output.
 * @param int[]   $pool  Priced product ids, newest first.
 * @param array   $used  Product id => true, shared across cards so a product is shown on one department card only.
 * @return array[]
 */
function envision_home_priced_cards( array $cards, array $pool, array &$used ): array {
	$out = array();
	foreach ( $cards as $card ) {
		$roots = array();
		$shown = array();
		$items = array();
		$wants = 0;
		$asked = 0;
		$more  = envision_home_url_term( isset( $card['url'] ) ? (string) $card['url'] : '' );
		if ( $more ) {
			$roots[ envision_home_root_term( $more ) ] = true;
		}
		foreach ( (array) $card['items'] as $it ) {
			if ( ! empty( $it['dept'] ) ) {
				$tid = envision_home_url_term( (string) $it['url'] );
				if ( $tid ) {
					$roots[ envision_home_root_term( $tid ) ] = true;
					$shown[ $tid ] = true;
				}
				$items[] = $it;
				continue;
			}
			++$wants;
			++$asked;
			$pid = isset( $it['product_id'] ) ? (int) $it['product_id'] : url_to_postid( (string) $it['url'] );
			foreach ( $pid ? envision_home_product_roots( $pid ) : array() as $root ) {
				$roots[ $root ] = true;
			}
		}
		foreach ( $pool as $pid ) {
			if ( $wants <= 0 ) {
				break;
			}
			if ( ! isset( $used[ $pid ] ) && array_intersect( envision_home_product_roots( $pid ), array_keys( $roots ) ) ) {
				$items[] = envision_home_product_item( $pid );
				$used[ $pid ] = true;
				--$wants;
			}
		}
		if ( $asked > 0 && $wants === $asked ) {
			// The theme filled this card with products and none of its departments has a priced one: it becomes an
			// "Trade prices" card (envision_home_fill_extras), not a card of loosely related category tiles.
			$card['filler'] = true;
			$card['priced'] = 0;
			$out[] = $card;
			continue;
		}
		if ( count( $items ) < 4 ) {
			$items = array_merge( $items, envision_home_category_tiles( array_keys( $roots ), $shown, 4 - count( $items ) ) );
		}
		if ( count( $items ) >= 4 ) {
			$card['items']  = array_slice( $items, 0, 4 );
			$card['priced'] = count( array_filter( $card['items'], function ( $it ) {
				return ! empty( $it['product_id'] );
			} ) );
			$out[] = $card;
		}
	}
	return $out;
}

/**
 * "Shop <brand>" cards built from the priced products: brands with four or more, the largest first.
 *
 * Products not already shown in a department card come first.
 *
 * @param int[] $pool Priced product ids.
 * @param array $used Product id => true for products already shown; the brand cards' products are added.
 * @return array[]
 */
function envision_home_priced_brand_cards( array $pool, array &$used ): array {
	$rank = array_flip( $pool );
	usort( $pool, function ( $a, $b ) use ( $rank, $used ) {
		return ( (int) isset( $used[ $a ] ) - (int) isset( $used[ $b ] ) ) ?: ( $rank[ $a ] - $rank[ $b ] );
	} );
	$by = array();
	foreach ( $pool as $pid ) {
		$brand = trim( (string) theme2exsel_product_brand( wc_get_product( $pid ) ) );
		if ( '' !== $brand ) {
			$by[ $brand ][] = $pid;
		}
	}
	uksort( $by, function ( $a, $b ) use ( $by ) {
		return ( count( $by[ $b ] ) - count( $by[ $a ] ) ) ?: strcmp( $a, $b );
	} );
	$out = array();
	foreach ( $by as $brand => $ids ) {
		if ( count( $ids ) < 4 || count( $out ) >= ENVISION_HOME_BRAND_CARDS ) {
			continue;
		}
		foreach ( array_slice( $ids, 0, 4 ) as $pid ) {
			$used[ $pid ] = true;
		}
		$out[] = array(
			'id'    => 'brand-' . sanitize_title( $brand ),
			'title' => 'Shop ' . $brand,
			'url'   => theme2exsel_product_search_url( $brand ),
			'kind'  => 'products',
			'items' => array_map( 'envision_home_product_item', array_slice( $ids, 0, 4 ) ),
		);
	}
	return $out;
}

/**
 * Replace each 'filler' card with a "Trade prices" card of four priced products, those not shown yet first.
 *
 * @param array[] $cards envision_home_priced_cards() output.
 * @param int[]   $pool  Priced product ids, newest first (at least ENVISION_HOME_POOL_MIN).
 * @param array   $used  Product id => true for products already shown; the new cards' products are added.
 * @return array[]
 */
function envision_home_fill_extras( array $cards, array $pool, array &$used ): array {
	$n = 0;
	foreach ( $cards as $i => $card ) {
		if ( empty( $card['filler'] ) ) {
			continue;
		}
		$pick = array();
		foreach ( array( true, false ) as $fresh_only ) {
			foreach ( $pool as $pid ) {
				if ( count( $pick ) < 4 && ! in_array( $pid, $pick, true ) && ( ! $fresh_only || ! isset( $used[ $pid ] ) ) ) {
					$pick[] = $pid;
				}
			}
		}
		foreach ( $pick as $pid ) {
			$used[ $pid ] = true;
		}
		$cards[ $i ] = array(
			'id'     => 'instock-' . ( ++$n ),
			'title'  => 1 === $n ? 'Trade prices' : 'More trade prices',
			'url'    => '#new',
			'kind'   => 'products',
			'items'  => array_map( 'envision_home_product_item', $pick ),
			'priced' => count( $pick ),
		);
	}
	return $cards;
}

/** The tall card: the newest priced product. */
function envision_home_priced_tall_html( array $pool ): string {
	$pid = (int) ( $pool[0] ?? 0 );
	$product = $pid ? wc_get_product( $pid ) : null;
	if ( ! $product ) {
		return '';
	}
	$pic   = theme2exsel_image_html( (int) $product->get_image_id(), 'woocommerce_single', '(min-width:1100px) 300px, (min-width:768px) 45vw, 90vw', false );
	$price = trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $product, 'listing' ) ) );
	return '<div class="cd cd--tall" id="cd-new"><h2 class="cd__h">' . esc_html__( 'New in', 'theme2exsel' ) . '</h2><a class="cd__one" href="' . esc_url( get_permalink( $pid ) ) . '"><span class="cd__img">' . $pic . '</span><span class="cd__cap">'
		. esc_html( theme2exsel_product_title( $product ) ) . '</span><span class="cd__cap"><b>' . esc_html( $price ) . '</b></span></a><a class="cd__more" href="#new">' . esc_html__( 'See every priced product', 'theme2exsel' ) . '</a></div>';
}

/** The rail: every pool product with its price, newest first, photo or not (the theme's rail markup, so its scroll script works). */
function envision_home_priced_rail( array $pool ): void {
	$cards = '';
	foreach ( $pool as $pid ) {
		$product = wc_get_product( $pid );
		if ( ! $product ) {
			continue;
		}
		$pic = theme2exsel_image_html( $product->get_image_id(), 'woocommerce_thumbnail', '(min-width:768px) 180px, 44vw', false );
		if ( '' === $pic ) {   // no usable photo: the product is still listed, with an empty picture frame
			$pic = '<span class="envision-rl-nophoto" aria-hidden="true"></span>';
		}
		$meta  = implode( ' · ', array_filter( array( theme2exsel_product_brand( $product ), (string) $product->get_sku() ) ) );
		$price = trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $product, 'listing' ) ) );
		$cards .= '<li><a class="rl__card" href="' . esc_url( $product->get_permalink() ) . '"><span class="rl__img">' . $pic . '</span><span class="rl__ttl">' . esc_html( theme2exsel_product_title( $product ) ) . '</span>'
			. ( $meta ? '<span class="rl__meta">' . esc_html( $meta ) . '</span>' : '' )
			. '<span class="rl__meta"><b>' . esc_html( $price ) . '</b></span></a></li>';
	}
	if ( '' === $cards ) {
		return;
	}
	echo '<section class="rl" id="new" aria-labelledby="new-h"><div class="rl__head"><h2 id="new-h">' . esc_html__( 'Trade prices', 'theme2exsel' ) . '</h2><p>' . esc_html__( 'Every product with a live price, checked every hour.', 'theme2exsel' ) . '</p></div><div class="rl__wrap">'
		. '<button type="button" class="rl__nav rl__prev" hidden aria-controls="rl-track" aria-label="' . esc_attr__( 'Scroll left', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG.
		. '<button type="button" class="rl__nav rl__next" hidden aria-controls="rl-track" aria-label="' . esc_attr__( 'Scroll right', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG.
		. '<ul class="rl__track" id="rl-track">' . $cards . '</ul></div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above.
}

/**
 * The hero slider's six department tiles: the live theme's theme2exsel_approved_hero_tiles() (fetched 2026-11-20) with
 * the category slugs of the 2026-11-11 re-categorisation. The theme still names computers-accessories, hard-drives and
 * monitors, which no longer hold products, so it silently dropped those three slides and left the slider half empty.
 * The Trade account slide's subtitle no longer says "pricing on enquiry", because priced products now show their price
 * (2026-11-21). The cache key changed with it so the old subtitle is not served from the 12-hour transient.
 */
function envision_home_hero_tiles(): array {
	return theme2exsel_cached( 'envision_hero_tiles_v2', function () {
	$definitions = array(
		array( 'components', 'Computers & Accessories', 'blue', array( 'motherboards-components', 'processors-cpu', 'laptops-computers' ) ),
		array( 'laser-printers-printers-consumables', 'Printers & ink', 'orange', array( 'laser-printers-printers-consumables', 'ink-cartridges', 'toner-cartridges-printers-consumables' ) ),
		array( 'networking', 'Networking & Wi-Fi', 'purple', array( 'networking', 'router', 'network-switches-computers-accessories' ) ),
		array( 'storage-2', 'Storage & drives', 'lilac', array( 'internal-hard-drives-hdd', 'external-hard-drives-storage', 'nvme-ssds' ) ),
		array( '', 'Trade account', 'ink', array() ),
		array( 'monitors-displays', 'Monitors & displays', 'lime', array( 'monitors-monitors-displays' ) ),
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
			'sub'    => 'Printers & ink' === $def[1] ? 'Browse printers, ink and toner' : ( $term ? sprintf( __( '%s items for trade buyers', 'theme2exsel' ), number_format_i18n( theme2exsel_term_count( $term ) ) ) : 'Trade prices shown online, with a quote for anything else.' ),
			'colour' => $def[2],
			'url'    => $link,
			'cta'    => $term ? __( 'Shop now', 'theme2exsel' ) : __( 'Open a trade account', 'theme2exsel' ),
			'images' => array_slice( $images, 0, 3 ),
		);
	}
	return $out;
	} );
}

/** The hero slider: the live theme's theme2exsel_hero() markup, so its slider script works, with envision_home_hero_tiles(). */
function envision_home_hero(): void {
	$tiles = envision_home_hero_tiles();
	if ( ! $tiles ) {
		return;
	}
	$n    = count( $tiles );
	$dots = '';
	$body = '';
	foreach ( $tiles as $i => $t ) {
		/* translators: 1: slide number, 2: slide count, 3: title */
		$dots .= '<button type="button" class="hx__dot" data-go="' . esc_attr( (string) $i ) . '" aria-controls="hx-track" aria-label="' . esc_attr( sprintf( __( 'Show slide %1$d of %2$d: %3$s', 'theme2exsel' ), $i + 1, $n, $t['title'] ) ) . '"' . ( 0 === $i ? ' aria-current="true"' : '' ) . '></button>';
		$light = in_array( $t['colour'], array( 'blue', 'purple', 'ink' ), true );
		$art   = '';
		foreach ( array_slice( $t['images'], 0, 3 ) as $k => $img ) {
			$sizes = 0 === $k ? '(min-width:1100px) 260px, (min-width:768px) 22vw, 60vw' : '(min-width:1100px) 130px, (min-width:768px) 11vw, 30vw';
			$load  = ( 0 === $i && 0 === $k ) ? true : ( $i < 3 ? 'eager' : false );
			$pic   = theme2exsel_image_html( $img, 0 === $k ? 'woocommerce_single' : 'woocommerce_thumbnail', $sizes, $load );
			$art .= $pic ? '<figure>' . $pic . '</figure>' : '';
		}
		$cta   = isset( $t['cta'] ) ? $t['cta'] : __( 'Shop now', 'theme2exsel' );
		$copy  = '<div class="hx__copy"><h2 class="hx__h">' . esc_html( $t['title'] ) . '</h2>'
			. ( $t['sub'] ? '<p class="hx__p">' . esc_html( $t['sub'] ) . '</p>' : '' )
			. ( $t['url'] ? '<a class="btn hx__cta hx__cta--' . ( $light ? 'light' : 'ink' ) . '" href="' . esc_url( $t['url'] ) . '">' . esc_html( $cta ) . '<span class="vh"> ' . esc_html( $t['title'] ) . '</span></a>' : '' )
			. '</div>';
		/* translators: 1: slide number, 2: slide count, 3: title */
		$label = sprintf( __( '%1$d of %2$d: %3$s', 'theme2exsel' ), $i + 1, $n, $t['title'] );
		$body .= '<div class="hx__tile hx--' . esc_attr( $t['colour'] ) . ( $art ? '' : ' hx__tile--type' ) . '" id="hx-' . esc_attr( (string) ( $i + 1 ) ) . '" role="group" aria-roledescription="' . esc_attr__( 'slide', 'theme2exsel' ) . '" aria-label="' . esc_attr( $label ) . '">'
			. $copy . ( $art ? '<div class="hx__art hx__art--n' . esc_attr( (string) min( 3, count( $t['images'] ) ) ) . '" aria-hidden="true">' . $art . '</div>' : '' ) . '</div>';
	}
	$html = '<section class="hx" id="featured" aria-roledescription="' . esc_attr__( 'carousel', 'theme2exsel' ) . '" aria-label="' . esc_attr__( 'Featured departments', 'theme2exsel' ) . '">'
		. '<div class="hx__bar" data-hx-ctl hidden><button type="button" class="hx__btn hx__pause" id="hx-pause" aria-controls="hx-track" aria-label="' . esc_attr__( 'Pause slideshow', 'theme2exsel' ) . '">'
		. theme2exsel_icon( 'pause', 'i-pause' ) . theme2exsel_icon( 'play', 'i-play' ) . '</button>'
		. '<span class="hx__dots" role="group" aria-label="' . esc_attr__( 'Choose a slide', 'theme2exsel' ) . '">' . $dots . '</span></div>'
		. '<button type="button" class="hx__nav hx__prev" data-hx-ctl hidden aria-controls="hx-track" aria-label="' . esc_attr__( 'Previous slide', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>'
		. '<button type="button" class="hx__nav hx__next" data-hx-ctl hidden aria-controls="hx-track" aria-label="' . esc_attr__( 'Next slide', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>'
		. '<div class="hx__vp" id="hx-track" aria-live="off">' . $body . '</div></section>';
	printf( '%s', $html ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- every dynamic tile value and image is escaped by the builders above.
}
