<?php
/**
 * Product page structure v2 (founder 2026-11-08): the approved Media-360 data on a marketplace layout.
 * Reference: reports/envision_bestseller_b2b/20261108_structure_v2/product_page_structure_v2.html.
 *
 * Builders for the v2 parts of the product page. Every builder returns '' when it has nothing to show,
 * so a product without the data never gets an empty block.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Price line under the title: the price for a priced view, else the sign-in prompt for guests.
 *
 * @param WC_Product $product Product.
 * @return string Escaped HTML.
 */
function theme2exsel_v2_price_line( $product ) {
	$view = theme2exsel_show_prices() ? theme2exsel_price_view( $product, 'buybox' ) : array( 'state' => 'price_on_enquiry' );
	if ( 'price' === $view['state'] && theme2exsel_price_view_positive( $view ) ) {
		// The minimum order is read together with the price (phone-size check 2 Dec 2026): the line sits directly under it, in the
		// initial HTML, not further down in the buy box. A site may extend the sentence (gettext filter) with the minimum lot's total.
		return '<div class="v2price">' . theme2exsel_price_view_html( $view, 'buybox' ) . theme2exsel_pdp_moq_line( $product, 'v2price__moq bb__note' ) . '</div>';
	}
	// A product without a price is "Price on enquiry" in the buy box only (founder 2026-12-02: one, not two).
	return '';
}

/**
 * Versions as buttons: this product first, then each version the manufacturer lists. A version we sell
 * links to its page; one we do not sell is shown greyed out, never linked elsewhere.
 *
 * @param WC_Product $product Product.
 * @return string Escaped HTML.
 */
function theme2exsel_v2_variant_chips( $product ) {
	if ( ! function_exists( 'theme2exsel_m360' ) ) {
		return '';
	}
	$data  = theme2exsel_m360( $product->get_id() );
	$chips = '';
	foreach ( is_array( $data['variants'] ?? null ) ? $data['variants'] : array() as $r ) {
		if ( ! is_array( $r ) ) {
			continue;
		}
		$mpn  = theme2exsel_m360_str( $r['mpn'] ?? '' );
		$what = theme2exsel_m360_str( $r['attribute'] ?? '' );
		$what = theme2exsel_m360_fact_ok( $what ) ? $what : theme2exsel_dmcc_clean( $what );
		if ( ! preg_match( '/^[A-Za-z0-9][A-Za-z0-9+._\/ -]{1,39}$/', $mpn ) || '' === trim( $what ) ) {
			continue;
		}
		$id = theme2exsel_m360_store_id( $mpn );
		if ( $id === $product->get_id() ) {
			continue;
		}
		$chips .= $id
			? '<a class="v2chip" href="' . esc_url( get_permalink( $id ) ) . '" title="' . esc_attr( $mpn ) . '">' . esc_html( $what ) . '</a>'
			/* translators: %s: part number */
			: '<span class="v2chip v2chip--off" title="' . esc_attr( sprintf( __( '%s is not sold on this site', 'theme2exsel' ), $mpn ) ) . '">' . esc_html( $what ) . '</span>';
	}
	if ( '' === $chips ) {
		return '';
	}
	$self = (string) $product->get_sku();
	return '<div class="v2var" id="versions"><p class="v2var__h">' . esc_html__( 'Versions', 'theme2exsel' ) . '</p><div class="v2var__row">'
		/* translators: %s: part number */
		. '<span class="v2chip v2chip--on" aria-current="true">' . esc_html( '' !== $self ? sprintf( __( 'This item (%s)', 'theme2exsel' ), $self ) : __( 'This item', 'theme2exsel' ) ) . '</span>'
		. $chips . '</div><p class="v2var__note">' . esc_html__( 'Versions with a link are sold here. Check the part number before you order.', 'theme2exsel' ) . '</p></div>';
}

/**
 * Key facts as a two-column table (up to six rows, from the specification).
 *
 * @param array[] $facts label, value.
 * @return string Escaped HTML.
 */
function theme2exsel_v2_facts_table( $facts ) {
	$rows = '';
	foreach ( array_slice( (array) $facts, 0, 6 ) as $f ) {
		$rows .= '<tr><th scope="row">' . esc_html( $f['label'] ) . '</th><td>' . esc_html( $f['value'] ) . '</td></tr>';
	}
	return '' === $rows ? '' : '<div class="v2facts" id="at-a-glance"><h2 class="v2facts__h">' . esc_html__( 'Key facts', 'theme2exsel' ) . '</h2><table><tbody>' . $rows . '</tbody></table></div>';
}

/**
 * The buy box's short rows: who sells it, where it delivers to, returns, warranty, payment. Never where goods ship from
 * (founder 2026-11-11: the dispatch origin is not shown to customers).
 * Each is one line; the clause sits behind its link.
 *
 * @return string Escaped HTML.
 */
function theme2exsel_v2_buy_rows() {
	$rows   = array();
	$seller = function_exists( 'theme2exsel_m360_seller' ) ? theme2exsel_m360_seller() : array( 'identity' => array() );
	$name   = theme2exsel_m360_str( $seller['identity']['name'] ?? '' );
	if ( '' !== $name ) {
		$rows[] = array( __( 'Sold by', 'theme2exsel' ), esc_html( $name ) );
	}
	$delivery = theme2exsel_term( 2 );
	if ( $delivery ) {
		$to     = function_exists( 'pll_current_language' ) && 'en' !== pll_current_language( 'slug' ) ? trim( (string) get_theme_mod( 't2x_deliver_to', '' ) ) : theme2exsel_delivery_phrase();
		$rows[] = array( __( 'Delivery', 'theme2exsel' ), ( '' !== $to ? esc_html( $to ) : '' ) . ( $delivery['url'] ? ( '' !== $to ? ' · ' : '' ) . '<a href="' . esc_url( $delivery['url'] ) . '">' . esc_html__( 'Delivery terms', 'theme2exsel' ) . '</a>' : '' ) );
	}
	foreach ( array( 3 => __( 'Returns', 'theme2exsel' ), 7 => __( 'Warranty', 'theme2exsel' ) ) as $i => $label ) {
		$t = theme2exsel_term( $i );
		if ( $t ) {
			$rows[] = array( $label, $t['url'] ? '<a href="' . esc_url( $t['url'] ) . '">' . esc_html( $t['cite'] ? $t['cite'] : $label ) . '</a>' : esc_html( $t['cite'] ) );
		}
	}
	if ( function_exists( 'WC' ) && WC()->payment_gateways() ) {
		$names = array();
		foreach ( WC()->payment_gateways()->get_available_payment_gateways() as $gw ) {
			$title = trim( wp_strip_all_tags( (string) $gw->get_title() ) );
			if ( '' !== $title && theme2exsel_dmcc_text_ok( $title ) ) {
				$names[] = $title;
			}
		}
		if ( $names ) {
			$rows[] = array( __( 'Payment', 'theme2exsel' ), esc_html( implode( ', ', array_slice( array_unique( $names ), 0, 3 ) ) ) );
		}
	}
	$html = '';
	foreach ( $rows as $r ) {
		$html .= '<tr><th scope="row">' . esc_html( $r[0] ) . '</th><td>' . $r[1] . '</td></tr>';
	}
	return '' === $html ? '' : '<table class="bb__rows"><tbody>' . $html . '</tbody></table>';
}

/**
 * Card data for a product on this site.
 *
 * @param WC_Product $p Product.
 * @return array url, title, image
 */
function theme2exsel_v2_card( $p ) {
	return array(
		'url'   => get_permalink( $p->get_id() ),
		'title' => theme2exsel_product_title( $p ),
		'image' => (string) wp_get_attachment_image_url( $p->get_image_id(), 'woocommerce_thumbnail' ),
	);
}

/**
 * Published, visible products for a row, by a tax query; never the current product or excluded ids.
 *
 * @param array $tax_query Tax query.
 * @param int[] $exclude   Product ids to leave out.
 * @param int   $limit     Most cards.
 * @return array[] cards
 */
function theme2exsel_v2_query_cards( $tax_query, $exclude, $limit ) {
	$q   = new WP_Query(
		array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			'posts_per_page' => $limit * 2,
			'post__not_in'   => array_map( 'intval', $exclude ),
			'fields'         => 'ids',
			'no_found_rows'  => true,
			'orderby'        => 'date',
			'order'          => 'DESC',
			'tax_query'      => $tax_query, // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query -- one indexed term lookup per page view.
			'meta_query'     => array( array( 'key' => '_thumbnail_id', 'compare' => 'EXISTS' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query -- cards need an image.
		)
	);
	$out = array();
	foreach ( $q->posts as $pid ) {
		$p = wc_get_product( $pid );
		if ( $p && $p->is_visible() && theme2exsel_product_title_ok( $p ) ) {
			$out[ $pid ] = theme2exsel_v2_card( $p );
		}
		if ( count( $out ) >= $limit ) {
			break;
		}
	}
	return $out;
}

/**
 * The product's deepest category ids (leaf first).
 *
 * @param WC_Product $product Product.
 * @return int[]
 */
function theme2exsel_v2_leaf_cats( $product ) {
	$ids   = array_map( 'intval', (array) $product->get_category_ids() );
	$leaf  = array();
	foreach ( $ids as $id ) {
		$has_child = false;
		foreach ( $ids as $other ) {
			if ( $other !== $id && term_is_ancestor_of( $id, $other, 'product_cat' ) ) {
				$has_child = true;
				break;
			}
		}
		if ( ! $has_child ) {
			$leaf[] = $id;
		}
	}
	return $leaf ? $leaf : $ids;
}

/**
 * Similar products: the curated list (ff_similar) kept only where it shares a category with this
 * product, then topped up from the same leaf category, then the parent department. Never another department.
 *
 * @param WC_Product $product Product.
 * @param int        $limit   Most cards.
 * @return array[] id => card
 */
function theme2exsel_v2_similar( $product, $limit = 8 ) {
	$cats = array_map( 'intval', (array) $product->get_category_ids() );
	if ( ! $cats ) {
		return array();
	}
	$out = array();
	$curated = array();
	foreach ( theme2exsel_pdp_similar( $product ) as $card ) {
		$pid = isset( $card['id'] ) ? (int) $card['id'] : url_to_postid( $card['url'] );
		if ( $pid && array_intersect( $cats, array_map( 'intval', wc_get_product_cat_ids( $pid ) ) ) ) {
			$curated[ $pid ] = $card;
		}
	}
	$out = theme2exsel_v2_ranked( $product, $curated, $limit );
	$leaf = theme2exsel_v2_leaf_cats( $product );
	if ( count( $out ) < $limit ) {
		$out += theme2exsel_v2_ranked( $product, theme2exsel_v2_query_cards( array( array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => $leaf, 'include_children' => false ) ), array_merge( array( $product->get_id() ), array_keys( $out ) ), 40 ), $limit - count( $out ) );
	}
	if ( count( $out ) < $limit ) {
		$parents = array();
		foreach ( $leaf as $l ) {
			$t = get_term( $l, 'product_cat' );
			if ( $t && ! is_wp_error( $t ) && $t->parent ) {
				$parents[] = (int) $t->parent;
			}
		}
		if ( $parents ) {
			$out += theme2exsel_v2_ranked( $product, theme2exsel_v2_query_cards( array( array( 'taxonomy' => 'product_cat', 'field' => 'term_id', 'terms' => array_unique( $parents ) ) ), array_merge( array( $product->get_id() ), array_keys( $out ) ), 40 ), $limit - count( $out ) );
		}
	}
	return array_slice( $out, 0, $limit, true );
}

/**
 * Title words that say what a product is (letters and digits split apart; generic words dropped).
 *
 * @param string $title Title.
 * @return string[]
 */
function theme2exsel_v2_words( $title ) {
	preg_match_all( '/[a-z]+|\d+/', strtolower( $title ), $m );
	$stop = array( 'gb', 'mb', 'tb', 'memory', 'module', 'modules', 'ram', 'the', 'and', 'for', 'with', 'of', 'in', 'pc', 'box', 'boxed', 'retail', 'black', 'white', 'x' );
	return array_values( array_unique( array_diff( $m[0], $stop ) ) );
}

/**
 * Cards ranked by how many title words they share with this product; a card sharing none is dropped.
 *
 * @param WC_Product $product Product.
 * @param array[]    $cards   id => card.
 * @param int        $limit   Most cards.
 * @return array[] id => card
 */
function theme2exsel_v2_ranked( $product, $cards, $limit ) {
	// The brand's own name says nothing about what a product is (a Logitech webcam is no substitute for a Logitech controller).
	$mine   = array_diff( theme2exsel_v2_words( theme2exsel_product_title( $product ) ), theme2exsel_v2_words( theme2exsel_product_brand( $product ) ), array( 'tp', 'link', 'amd', 'intel' ) );
	// Store titles can mislabel an item ("… Processor (CPU)" on a laptop or a food processor). Its web address keeps
	// the original name, so a candidate whose address names a different kind of product is dropped, and so is one
	// whose weight is more than five times off (Codex acceptance QA F04).
	$types  = array( 'laptop', 'notebook', 'chromebook', 'win11', 'win10', 'windows', 'tpm', 'food', 'kitchen', 'blender', 'monitor', 'printer', 'toner', 'ink', 'mouse', 'keyboard', 'headset', 'tablet', 'phone', 'case', 'cooler', 'motherboard', 'win', 'pc', 'tower', 'probook', 'elitebook', 'thinkpad', 'ideapad', 'mini', 'kb' );
	$self_s = strtolower( (string) get_post_field( 'post_name', $product->get_id() ) . ' ' . theme2exsel_product_title( $product ) );
	$self_w = (float) $product->get_weight();
	$scored = array();
	foreach ( $cards as $id => $c ) {
		$slug = strtolower( (string) get_post_field( 'post_name', $id ) );
		foreach ( $types as $t ) {
			if ( preg_match( '/(?:^|[^a-z])' . $t . '(?:[^a-z]|$)/', $slug ) && ! preg_match( '/(?:^|[^a-z])' . $t . '(?:[^a-z]|$)/', $self_s ) ) {
				continue 2;
			}
		}
		$w = (float) get_post_meta( $id, '_weight', true );
		if ( $self_w > 0 && $w > 0 && max( $w, $self_w ) / min( $w, $self_w ) > 5 ) {
			continue;
		}
		$n = count( array_intersect( $mine, theme2exsel_v2_words( $c['title'] ) ) );
		if ( $n > 0 ) {
			$scored[ $id ] = $n;
		}
	}
	arsort( $scored );
	$out = array();
	foreach ( array_slice( array_keys( $scored ), 0, max( 0, $limit ) ) as $id ) {
		$out[ $id ] = $cards[ $id ];
	}
	return $out;
}

/**
 * More from the same brand, newest first.
 *
 * @param WC_Product $product Product.
 * @param int[]      $exclude Ids already shown.
 * @param int        $limit   Most cards.
 * @return array[] id => card
 */
function theme2exsel_v2_brand_cards( $product, $exclude, $limit = 8 ) {
	$brand = theme2exsel_product_brand( $product );
	if ( '' === $brand ) {
		return array();
	}
	// The brand can sit in either brand taxonomy; use the one that actually holds products.
	foreach ( array( 'product_brand', 'pa_brand' ) as $tax ) {
		$term = taxonomy_exists( $tax ) ? get_term_by( 'name', $brand, $tax ) : false;
		if ( $term && (int) $term->count > 1 ) {
			return theme2exsel_v2_query_cards( array( array( 'taxonomy' => $tax, 'field' => 'term_id', 'terms' => array( (int) $term->term_id ) ) ), array_merge( array( $product->get_id() ), $exclude ), $limit );
		}
	}
	return array();
}

/**
 * A scrolling row of product cards as a page section.
 *
 * @param array[] $cards   Cards.
 * @param string  $id      Section id.
 * @param string  $heading Plain heading.
 * @param string  $note    Plain note.
 * @return string Escaped HTML.
 */
function theme2exsel_v2_card_row( $cards, $id, $heading, $note = '' ) {
	$html = '';
	foreach ( $cards as $c ) {
		$html .= '<a class="v2card" href="' . esc_url( $c['url'] ) . '">'
			. ( '' !== $c['image'] ? '<img src="' . esc_url( $c['image'] ) . '" alt="" loading="lazy" decoding="async" width="200" height="200">' : '<span class="v2card__ph"></span>' )
			. '<span>' . esc_html( $c['title'] ) . '</span></a>';
	}
	return '' === $html ? '' : theme2exsel_pdp_section( $id, esc_html( $heading ), '<div class="v2row">' . $html . '</div>', esc_html( $note ) );
}

/**
 * Specifications as two tables side by side: technical details, and additional information
 * (identifiers, size, weight, colour, series, warranty).
 *
 * @param WC_Product $product Product.
 * @param array[]    $groups  From theme2exsel_pdp_spec_groups().
 * @return string Escaped HTML.
 */
function theme2exsel_v2_spec_tables( $product, $groups ) {
	$add_re = '/^(?:weight|item weight|dimensions?|package\w*|colou?r|series|warranty\b.*|ean|gtin\w*|mpn|part number|model)$/i';
	$tech   = '';
	$add    = '';
	$n      = 0;
	$sku    = (string) $product->get_sku();
	$gtin   = theme2exsel_product_gtin( $product );
	if ( '' !== $sku ) {
		$add .= '<tr><th scope="row">' . esc_html__( 'Part number', 'theme2exsel' ) . '</th><td>' . esc_html( $sku ) . '</td></tr>';
	}
	if ( $gtin ) {
		$add .= '<tr><th scope="row">' . esc_html__( 'EAN', 'theme2exsel' ) . '</th><td>' . esc_html( $gtin ) . '</td></tr>';
	}
	$seen = array();
	foreach ( $groups as $g ) {
		$rows = '';
		foreach ( $g['specs'] as $s ) {
			$key = strtolower( $s['name'] . '|' . $s['value'] );
			// Part number and EAN are already the first two rows of Additional information (Codex PR review P3).
			$is_id = preg_match( '/^(?:part number|mpn|sku|ean|gtin\w*)$/i', trim( $s['name'] ) ) && in_array( trim( $s['value'] ), array( $sku, (string) $gtin ), true );
			if ( isset( $seen[ $key ] ) || $is_id ) {
				continue;
			}
			$seen[ $key ] = true;
			$tr           = '<tr><th scope="row">' . esc_html( $s['name'] ) . '</th><td>' . esc_html( $s['value'] ) . '</td></tr>';
			if ( preg_match( $add_re, trim( $s['name'] ) ) ) {
				$add .= $tr;
			} else {
				$rows .= $tr;
				++$n;
			}
		}
		if ( '' !== $rows ) {
			$tech .= ( count( $groups ) > 1 ? '<tr class="v2spec__grp"><th colspan="2" scope="rowgroup">' . esc_html( $g['group'] ) . '</th></tr>' : '' ) . $rows;
		}
	}
	if ( '' === $tech && '' === $add ) {
		return '';
	}
	$filter = $n > 8 ? '<div class="specfilter"><label for="spec-q2">' . esc_html__( 'Filter specifications', 'theme2exsel' ) . '</label><input id="spec-q2" type="search" placeholder="' . esc_attr__( 'e.g. speed, voltage, size', 'theme2exsel' ) . '" autocomplete="off"><span id="spec-count2" aria-live="polite"></span></div>' : '';
	return $filter . '<div class="v2spec">'
		. ( '' !== $tech ? '<div><h3 class="v2spec__h">' . esc_html__( 'Technical details', 'theme2exsel' ) . '</h3><div class="spec__wrap"><table class="v2spec__t"><tbody>' . $tech . '</tbody></table></div></div>' : '' )
		. ( '' !== $add ? '<div><h3 class="v2spec__h">' . esc_html__( 'Additional information', 'theme2exsel' ) . '</h3><div class="spec__wrap"><table class="v2spec__t"><tbody>' . $add . '</tbody></table></div></div>' : '' )
		. '</div>';
}

/**
 * Smaller sections as one list of lines that open in place. Each line keeps its section id, so links to it still work.
 *
 * @param string[] $sections id => section HTML (from theme2exsel_pdp_section()).
 * @param string[] $keys     Ids to fold, in order.
 * @return array{html: string, used: string[]}
 */
function theme2exsel_v2_lines( $sections, $keys ) {
	$html = '';
	$used = array();
	foreach ( $keys as $k ) {
		if ( empty( $sections[ $k ] ) ) {
			continue;
		}
		$s = $sections[ $k ];
		if ( ! preg_match( '#^<section class="sec" id="([^"]+)"[^>]*>(?:<span class="sec__kick">.*?</span>)?<h2 class="sec__h" id="[^"]+">(.*?)</h2>(.*)</section>$#s', $s, $m ) ) {
			continue;
		}
		$body    = $m[3];
		$summary = '';
		if ( preg_match( '#<td[^>]*>(.*?)</td>#s', $body, $c ) || preg_match( '#<li[^>]*>(.*?)</li>#s', $body, $c ) || preg_match( '#<summary[^>]*>(.*?)<#s', $body, $c ) ) {
			$summary = trim( html_entity_decode( wp_strip_all_tags( $c[1] ), ENT_QUOTES, 'UTF-8' ) );
			$summary = mb_strlen( $summary ) > 60 ? mb_substr( $summary, 0, 57 ) . '…' : $summary;
		}
		$html  .= '<details class="v2line" id="' . esc_attr( $m[1] ) . '"><summary><span class="v2line__t">' . $m[2] . '</span>'
			. ( '' !== $summary ? '<span class="v2line__s">' . esc_html( $summary ) . '</span>' : '' ) . '</summary><div class="v2line__b">' . $body . '</div></details>';
		$used[] = $k;
	}
	return array( 'html' => '' === $html ? '' : '<div class="v2lines">' . $html . '</div>', 'used' => $used );
}

/**
 * From the manufacturer: the maker's own reasons as picture tiles (each with one of the maker's images),
 * and a wide image as a banner when the gallery has one. Text-only tiles when there are no spare images.
 *
 * @param string[] $reasons Cleaned reasons.
 * @param array[]  $images  From theme2exsel_pdp_images().
 * @param string   $brand   Brand.
 * @return string Escaped HTML (the section) or ''.
 */
function theme2exsel_v2_maker( $reasons, $images, $brand ) {
	if ( ! $reasons || '' === $brand ) {
		return '';
	}
	$pool   = array_slice( $images, 1 );
	$banner = '';
	foreach ( $pool as $bi => $img ) {
		$meta = wp_get_attachment_metadata( $img['id'] );
		if ( ! empty( $meta['width'] ) && ! empty( $meta['height'] ) && $meta['width'] / $meta['height'] >= 1.6 ) {
			$banner = '<figure class="v2ban">' . theme2exsel_image_html( $img['id'], 'large', '(min-width:1100px) 1200px, 100vw', false, $img['alt'] ) . '</figure>';
			unset( $pool[ $bi ] );
			$pool = array_values( $pool );
			break;
		}
	}
	$tiles = '';
	foreach ( array_values( $reasons ) as $i => $r ) {
		// A heading only where the first sentence really ends (a stop, then a space and a capital): never inside
		// "4.4 GHz", "PCIe 5.0" or "802.3at" (Codex acceptance QA F03).
		$head  = preg_match( '/^(.{8,120}?[.!?])\s+(?=[A-Z])/u', $r, $hm ) ? $hm[1] : '';
		$text  = '' !== $head ? trim( substr( $r, strlen( $head ) ) ) : $r;
		$img   = $pool[ $i ] ?? null; // each image once; later tiles are text only
		$tiles .= '<div class="v2tile">' . ( $img ? '<div class="v2tile__img">' . theme2exsel_image_html( $img['id'], 'woocommerce_single', '(min-width:1100px) 300px, 45vw', false, $img['alt'] ) . '</div>' : '' )
			. ( '' !== $head ? '<h3>' . esc_html( $head ) . '</h3>' : '' ) . '<p>' . esc_html( $text ) . '</p></div>';
	}
	return theme2exsel_pdp_section(
		'frommaker',
		esc_html__( 'From the manufacturer', 'theme2exsel' ),
		$banner . '<div class="v2tiles">' . $tiles . '</div>',
		/* translators: %s: brand */
		esc_html( sprintf( __( 'In %s’s words, from its product data, with its own images. Claims with conditions attached, and any not supported by the specification table, are omitted.', 'theme2exsel' ), $brand ) )
	);
}

/**
 * Product videos: one player with the other videos listed beside it. Nothing loads from YouTube until play is pressed.
 *
 * @param array[] $vids  From theme2exsel_pdp_videos().
 * @param string  $brand Brand.
 * @param string  $poster Poster for MP4 files.
 * @return string Escaped HTML (the section) or ''.
 */
function theme2exsel_v2_videos( $vids, $brand, $poster ) {
	if ( ! $vids ) {
		return '';
	}
	$main   = '';
	$list   = '';
	$is_yt  = false;
	$all_yt = count( array_filter( $vids, function ( $v ) { return ! empty( $v['youtube'] ); } ) ) === count( $vids );
	$stack  = '';
	foreach ( $vids as $i => $v ) {
		$title = '' !== $v['title'] ? $v['title'] : _x( 'Product video', 'video title', 'theme2exsel' );
		if ( ! empty( $v['youtube'] ) ) {
			$is_yt = true;
			$img   = '' !== $v['poster'] ? '<img src="' . esc_url( $v['poster'] ) . '" alt="" width="480" height="360" loading="lazy" decoding="async">' : '';
			if ( 0 === $i ) {
				/* translators: %s: video title */
				$main = '<figure class="video video--yt v2vid__main"><button type="button" class="ytf" data-yt="' . esc_attr( $v['youtube'] ) . '" data-title="' . esc_attr( $title ) . '" aria-label="' . esc_attr( sprintf( __( 'Play video: %s', 'theme2exsel' ), $title ) ) . '">' . $img . '<span class="ytf__play" aria-hidden="true"></span></button><figcaption>' . esc_html( $title ) . '</figcaption></figure>';
			}
			/* translators: %s: video title */
			$list .= '<li><button type="button" class="v2vid__item' . ( 0 === $i ? ' is-on' : '' ) . '" data-yt="' . esc_attr( $v['youtube'] ) . '" data-title="' . esc_attr( $title ) . '" data-poster="' . esc_url( $v['poster'] ) . '" aria-label="' . esc_attr( sprintf( __( 'Play video: %s', 'theme2exsel' ), $title ) ) . '">'
				. ( '' !== $v['poster'] ? '<img src="' . esc_url( $v['poster'] ) . '" alt="" width="120" height="68" loading="lazy" decoding="async">' : '<span class="v2vid__ph"></span>' ) . '<span>' . esc_html( $title ) . '</span></button></li>';
			continue;
		}
		$stack .= '<figure class="video"><video controls playsinline width="1920" height="1080"' . ( '' !== $poster ? ' poster="' . esc_url( $poster ) . '"' : '' ) . ' preload="none"><source src="' . esc_url( $v['src'] ) . '" type="video/mp4"></video><figcaption>' . esc_html( $title ) . '</figcaption></figure>';
	}
	if ( ! $all_yt ) {
		// Mixed files: every video shown, one under another (YouTube ones still load only on play).
		$main = '';
		foreach ( $vids as $v ) {
			if ( ! empty( $v['youtube'] ) ) {
				$t     = '' !== $v['title'] ? $v['title'] : _x( 'Product video', 'video title', 'theme2exsel' );
				/* translators: %s: video title */
				$main .= '<figure class="video video--yt"><button type="button" class="ytf" data-yt="' . esc_attr( $v['youtube'] ) . '" data-title="' . esc_attr( $t ) . '" aria-label="' . esc_attr( sprintf( __( 'Play video: %s', 'theme2exsel' ), $t ) ) . '">' . ( '' !== $v['poster'] ? '<img src="' . esc_url( $v['poster'] ) . '" alt="" width="480" height="360" loading="lazy" decoding="async">' : '' ) . '<span class="ytf__play" aria-hidden="true"></span></button><figcaption>' . esc_html( $t ) . '</figcaption></figure>';
			}
		}
		$main .= $stack;
	}
	$side = $all_yt && count( $vids ) > 1 ? '<ol class="v2vid__list">' . $list . '</ol>' : '';
	return theme2exsel_pdp_section(
		'videos',
		esc_html( _n( 'Product video', 'Product videos', count( $vids ), 'theme2exsel' ) ),
		'<div class="v2vid' . ( '' !== $side ? ' v2vid--list' : '' ) . '">' . $main . $side . '</div>',
		$is_yt ? esc_html__( 'From the manufacturer’s own YouTube channel. Nothing loads from YouTube until you press play.', 'theme2exsel' ) : esc_html__( 'Played from the manufacturer’s own file, only when you press play.', 'theme2exsel' ),
		/* translators: %s: brand */
		$brand ? esc_html( sprintf( __( '%s’s own product video', 'theme2exsel' ), $brand ) ) : ''
	);
}

/**
 * Guests only: a sign-in strip above the footer.
 *
 * @return string Escaped HTML.
 */
function theme2exsel_v2_signin_strip() {
	if ( is_user_logged_in() ) {
		return '';
	}
	$acct = function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'myaccount' ) : wp_login_url();
	return '<div class="v2sign"><p>' . esc_html__( 'Sign in or open a trade account to order online.', 'theme2exsel' ) . '</p><a class="btn btn--primary" href="' . esc_url( $acct ) . '">' . esc_html__( 'Sign in', 'theme2exsel' ) . '</a>'
		. '<a class="btn btn--secondary" href="' . esc_url( $acct ) . '">' . esc_html__( 'Create an account', 'theme2exsel' ) . '</a></div>';
}


/** Customers who ordered this also ordered: at least this many different customers must have ordered both products. */
const THEME2EXSEL_V2_PAIR_MIN = 5;

/**
 * "Customers who ordered this also ordered" (structure v2): from this site's own paid orders only. A product is shown
 * only when at least THEME2EXSEL_V2_PAIR_MIN different customers (WooCommerce analytics customer ids) ordered both,
 * so one buyer's repeat orders cannot make the claim and the row stays hidden until real pairs exist. The pair ids are cached for 12 hours per product; cards are built fresh, so a hidden product never shows.
 *
 * @param WC_Product $product Product.
 * @param int[]      $exclude Product ids already shown in another row.
 * @param int        $limit   Most cards.
 * @return array[] cards keyed by product id
 */
function theme2exsel_v2_ordered_with( $product, $exclude = array(), $limit = 8 ) {
	global $wpdb;
	$pid = (int) $product->get_id();
	$key = 't2x_v2_pairs_' . $pid;
	$ids = get_transient( $key );
	if ( ! is_array( $ids ) ) {
		$ids    = array();
		$lookup = $wpdb->prefix . 'wc_order_product_lookup';
		$stats  = $wpdb->prefix . 'wc_order_stats';
		if ( $lookup === $wpdb->get_var( $wpdb->prepare( 'SHOW TABLES LIKE %s', $lookup ) ) ) {
			// phpcs:disable WordPress.DB.PreparedSQL.InterpolatedNotPrepared -- table names come from $wpdb->prefix only.
			$rows = $wpdb->get_col(
				$wpdb->prepare(
					"SELECT b.product_id FROM {$lookup} a
					 JOIN {$lookup} b ON b.order_id = a.order_id AND b.product_id <> a.product_id
					 JOIN {$stats} s ON s.order_id = a.order_id AND s.status IN ('wc-completed','wc-processing') AND s.customer_id > 0
					 WHERE a.product_id = %d
					 GROUP BY b.product_id HAVING COUNT(DISTINCT s.customer_id) >= %d
					 ORDER BY COUNT(DISTINCT s.customer_id) DESC LIMIT %d",
					$pid,
					THEME2EXSEL_V2_PAIR_MIN,
					$limit * 2
				)
			);
			// phpcs:enable WordPress.DB.PreparedSQL.InterpolatedNotPrepared
			$ids = array_map( 'intval', (array) $rows );
		}
		set_transient( $key, $ids, 12 * HOUR_IN_SECONDS );
	}
	$exclude = array_map( 'intval', (array) $exclude );
	$cards   = array();
	foreach ( $ids as $id ) {
		if ( $id === $pid || in_array( $id, $exclude, true ) ) {
			continue;
		}
		$p = wc_get_product( $id );
		if ( $p && $p->is_visible() && theme2exsel_product_title_ok( $p ) ) {
			$cards[ $id ] = theme2exsel_v2_card( $p );
		}
		if ( count( $cards ) >= $limit ) {
			break;
		}
	}
	return $cards;
}

/**
 * Recently viewed: an empty row the browser fills from its own storage. Nothing is sent to us.
 *
 * @param WC_Product $product Product.
 * @return string Escaped HTML.
 */
function theme2exsel_v2_recent_html( $product ) {
	$card = theme2exsel_v2_card( $product );
	return '<section class="sec" id="recent" aria-labelledby="recent-h" hidden data-self="' . esc_attr( wp_json_encode( array( 'u' => $card['url'], 't' => $card['title'], 'i' => $card['image'] ) ) ) . '">'
		. '<h2 class="sec__h" id="recent-h">' . esc_html__( 'Recently viewed', 'theme2exsel' ) . '</h2><div class="v2row" id="recent-row"></div>'
		. '<p class="sec__note">' . esc_html__( 'Kept in this browser only, for 30 days.', 'theme2exsel' ) . ' <button type="button" class="linkbtn" id="recent-clear">' . esc_html__( 'Clear this list', 'theme2exsel' ) . '</button></p></section>';
}

/**
 * Product-page scripts for v2: video list, specification filter, gallery dots and swipe on phones, recently viewed.
 */
function theme2exsel_v2_js() {
	if ( ! function_exists( 'is_product' ) || ! is_product() ) {
		return;
	}
	?>
<script>
(function(){
  var main=document.querySelector('.v2vid__main');
  document.querySelectorAll('.v2vid__item').forEach(function(b){b.addEventListener('click',function(){
    if(!main)return;
    document.querySelectorAll('.v2vid__item').forEach(function(x){x.classList.toggle('is-on',x===b);});
    var f=document.createElement('button');f.type='button';f.className='ytf';f.setAttribute('data-yt',b.getAttribute('data-yt'));
    f.setAttribute('data-title',b.getAttribute('data-title'));f.setAttribute('aria-label',b.getAttribute('aria-label'));
    var p=b.getAttribute('data-poster');if(p){var im=document.createElement('img');im.src=p;im.alt='';f.appendChild(im);}
    var s=document.createElement('span');s.className='ytf__play';f.appendChild(s);
    var old=main.querySelector('.ytf,.ytf__frame');if(old){old.replaceWith(f);}
    var cap=main.querySelector('figcaption');if(cap){cap.textContent=b.getAttribute('data-title');}
    f.click();main.scrollIntoView({block:'nearest'});
  });});
  var q=document.getElementById('spec-q2');
  if(q){var rows=[].slice.call(document.querySelectorAll('.v2spec__t tr:not(.v2spec__grp)')),cnt=document.getElementById('spec-count2');
    q.addEventListener('input',function(){var t=q.value.trim().toLowerCase(),n=0;rows.forEach(function(r){var ok=!t||r.textContent.toLowerCase().indexOf(t)>-1;r.hidden=!ok;if(ok)n++;});
      if(cnt)cnt.textContent=t?(n+' of '+rows.length):'';});}
  var stage=document.getElementById('gal-stage'),thumbs=[].slice.call(document.querySelectorAll('#gal-thumbs .gal__thumb'));
  if(stage&&thumbs.length>1){
    var dots=document.createElement('div');dots.className='gal__dots';
    thumbs.forEach(function(t,i){var d=document.createElement('button');d.type='button';d.setAttribute('aria-label',t.getAttribute('aria-label')||('Photo '+(i+1)));d.addEventListener('click',function(){t.click();sync();});dots.appendChild(d);});
    stage.parentNode.appendChild(dots);
    function cur(){for(var i=0;i<thumbs.length;i++){if(thumbs[i].classList.contains('is-on'))return i;}return 0;}
    function sync(){setTimeout(function(){var c=cur();[].forEach.call(dots.children,function(d,i){d.classList.toggle('is-on',i===c);});},0);}
    sync();thumbs.forEach(function(t){t.addEventListener('click',sync);});
    var x0=null;stage.addEventListener('touchstart',function(e){x0=e.touches[0].clientX;},{passive:true});
    stage.addEventListener('touchend',function(e){if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;x0=null;if(Math.abs(dx)<40)return;
      var c=cur(),n=dx<0?Math.min(c+1,thumbs.length-1):Math.max(c-1,0);if(n!==c){thumbs[n].click();sync();}},{passive:true});
  }
  var rec=document.getElementById('recent');
  if(rec){try{var self=JSON.parse(rec.getAttribute('data-self')),key='t2x_recent',list=JSON.parse(localStorage.getItem(key)||'[]');
    var now=Date.now(),max=30*864e5;if(!Array.isArray(list))list=[];list=list.filter(function(x){return x&&x.u&&x.u!==self.u&&x.d&&now-x.d<max;});
    var clr=document.getElementById('recent-clear');if(clr)clr.addEventListener('click',function(){try{localStorage.removeItem(key);}catch(e){}rec.hidden=true;});
    var row=document.getElementById('recent-row');
    list.slice(0,8).forEach(function(x){if(!/^https?:\/\//.test(x.u)||new URL(x.u).host!==location.host)return;var a=document.createElement('a');a.className='v2card';a.href=x.u;
      if(x.i&&/^https?:\/\//.test(x.i)){var im=document.createElement('img');im.src=x.i;im.alt='';im.loading='lazy';im.width=200;im.height=200;a.appendChild(im);}
      var s=document.createElement('span');s.textContent=x.t||'';a.appendChild(s);row.appendChild(a);});
    if(row.children.length)rec.hidden=false;
    self.d=now;list.unshift(self);localStorage.setItem(key,JSON.stringify(list.slice(0,12)));}catch(e){}}
})();
</script>
	<?php
}
add_action( 'wp_footer', 'theme2exsel_v2_js', 31 );
