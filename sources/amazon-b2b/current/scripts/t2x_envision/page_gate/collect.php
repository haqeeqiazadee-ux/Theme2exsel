<?php
/**
 * Envision page gate collector (read-only). wp eval-file collect.php <ids-file>
 * <ids-file>: JSON {"ids":[...]} or {"since":"YYYY-MM-DD HH:MM:SS"} (published products modified since, UTC).
 * Prints one @@JSON@@ line: the products with their catalogue data, the category tree, duplicate SKUs, and each
 * product's guest-rendered page (gzip+base64) plus the card products the page links to.
 */
$req = json_decode( (string) file_get_contents( $args[0] ?? '' ), true );
if ( ! is_array( $req ) ) {
	WP_CLI::error( 'ids file required' );
}
global $wpdb;
if ( ! empty( $req['since'] ) ) {
	$ids = array_map( 'intval', $wpdb->get_col( $wpdb->prepare(
		"SELECT ID FROM {$wpdb->posts} WHERE post_type='product' AND post_status='publish' AND post_modified_gmt >= %s ORDER BY ID",
		$req['since'] ) ) );
} else {
	$ids = array_map( 'intval', (array) ( $req['ids'] ?? array() ) );
}
$lang = function ( $term_id ) {
	return function_exists( 'pll_get_term_language' ) ? (string) pll_get_term_language( $term_id ) : '';
};
$cats = array();
foreach ( get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => false ) ) as $t ) {
	$cats[ $t->term_id ] = array( 'name' => html_entity_decode( $t->name ), 'parent' => (int) $t->parent, 'slug' => $t->slug, 'lang' => $lang( $t->term_id ) );
}
$prod = function ( $id ) use ( $lang ) {
	$names = function ( $tax ) use ( $id ) {
		$t = wp_get_object_terms( $id, $tax, array( 'fields' => 'names' ) );
		return is_wp_error( $t ) ? array() : array_map( 'html_entity_decode', $t );
	};
	$meta_len = function ( $k ) use ( $id ) {
		$v = get_post_meta( $id, $k, true );
		$d = is_string( $v ) ? json_decode( $v, true ) : $v;
		return is_array( $d ) ? count( $d ) : ( '' === (string) $v ? 0 : 1 );
	};
	$short = (string) get_post_field( 'post_excerpt', $id );
	return array(
		'id' => $id, 'status' => get_post_status( $id ), 'title' => html_entity_decode( get_the_title( $id ) ),
		'lang' => function_exists( 'pll_get_post_language' ) ? (string) pll_get_post_language( $id ) : '',
		'sku' => (string) get_post_meta( $id, '_sku', true ),
		'gtin' => (string) ( get_post_meta( $id, '_global_unique_id', true ) ?: get_post_meta( $id, 'ff_ean', true ) ),
		'cats' => array_map( 'intval', (array) wp_get_object_terms( $id, 'product_cat', array( 'fields' => 'ids' ) ) ),
		'brands' => $names( 'product_brand' ),
		'price' => (string) get_post_meta( $id, '_price', true ), 'regular' => (string) get_post_meta( $id, '_regular_price', true ),
		'image' => (int) get_post_thumbnail_id( $id ),
		'bullets' => substr_count( $short, '<li' ),
		'meta' => array(
			'specs' => $meta_len( 'ff_specs' ), 'reasons' => $meta_len( 'ff_reasons' ), 'faq' => $meta_len( 'ff_faq' ),
			'documents' => $meta_len( 'ff_documents' ), 'box' => $meta_len( 'ff_box_contents' ), 'videos' => $meta_len( 'ff_videos' ),
		),
		// documents the page can show: the theme only opens documents hosted on this site
		'documents_onsite' => count( array_filter( (array) json_decode( (string) get_post_meta( $id, 'ff_documents', true ), true ), function ( $d ) {
			$h = is_array( $d ) ? (string) wp_parse_url( (string) ( $d['href'] ?? '' ), PHP_URL_HOST ) : '';
			return '' !== $h && ( $h === wp_parse_url( home_url(), PHP_URL_HOST ) );
		} ) ),
		// price meta rows (D16): a key stored twice can drift and show the wrong price
		'price_meta' => array_map( function ( $k ) use ( $id ) {
			global $wpdb;
			$v = $wpdb->get_col( $wpdb->prepare( "SELECT meta_value FROM {$wpdb->postmeta} WHERE post_id=%d AND meta_key=%s", $id, $k ) );
			return array( 'key' => $k, 'rows' => count( $v ), 'values' => array_values( array_unique( array_map( 'strval', $v ) ) ) );
		}, array( '_price', '_regular_price', '_sale_price' ) ),
		'nl' => function_exists( 'pll_get_post' ) ? (int) pll_get_post( $id, 'nl' ) : 0,
		'url' => get_permalink( $id ),
	);
};
/*
 * Which conditional v2 blocks the theme itself would render for this product, asked of the same builder functions
 * content-single-product.php uses (each block is '' when it has no data). true / false, or null when the theme
 * function is unavailable. The gate compares these with the live page: a block the theme would render but the page
 * lacks fails, and so does a block on the page that the theme says has nothing to show.
 */
$expect = function ( $id ) {
	global $post, $product;
	$post = get_post( $id ); // phpcs:ignore WordPress.WP.GlobalVariablesOverride.Prohibited -- builder context, restored below.
	setup_postdata( $post );
	$product = wc_get_product( $id ); // phpcs:ignore WordPress.WP.GlobalVariablesOverride.Prohibited
	$e = array();
	$try = function ( $key, $fn ) use ( &$e ) {
		try {
			$e[ $key ] = $fn();
		} catch ( Throwable $t ) {
			$e[ $key ] = null;
		}
	};
	$f = function ( $name ) {
		return function_exists( $name );
	};
	$try( 'description', function () use ( $f ) {
		return $f( 'theme2exsel_dmcc_clean_html' ) ? '' !== trim( wp_strip_all_tags( theme2exsel_dmcc_clean_html( apply_filters( 'the_content', get_the_content() ) ) ) ) : null;
	} );
	$try( 'about', function () use ( $f, $product ) {
		return $f( 'theme2exsel_pdp_bullets' ) ? (bool) theme2exsel_pdp_bullets( $product ) : null;
	} );
	$try( 'at-a-glance', function () use ( $f, $product ) {
		return $f( 'theme2exsel_v2_facts_table' ) && $f( 'theme2exsel_product_facts' ) ? '' !== theme2exsel_v2_facts_table( theme2exsel_product_facts( $product, 6 ) ) : null;
	} );
	$try( 'versions', function () use ( $f, $product ) {
		return $f( 'theme2exsel_v2_variant_chips' ) ? '' !== theme2exsel_v2_variant_chips( $product ) : null;
	} );
	$try( 'specs', function () use ( $f, $product ) {
		return $f( 'theme2exsel_v2_spec_tables' ) && $f( 'theme2exsel_pdp_spec_groups' ) ? '' !== theme2exsel_v2_spec_tables( $product, theme2exsel_pdp_spec_groups( $product ) ) : null;
	} );
	$try( 'docs', function () use ( $f, $product ) {
		return $f( 'theme2exsel_pdp_documents' ) ? (bool) array_filter( (array) theme2exsel_pdp_documents( $product ), function ( $d ) {
			return ! empty( $d['embed'] );
		} ) : null;
	} );
	$try( 'box', function () use ( $f, $id ) {
		return $f( 'theme2exsel_json_meta' ) && $f( 'theme2exsel_dmcc_clean' ) ? (bool) array_filter( array_map( 'theme2exsel_dmcc_clean', array_map( 'strval', theme2exsel_json_meta( $id, 'ff_box_contents' ) ) ) ) : null;
	} );
	$try( 'frommaker', function () use ( $f, $product, $id ) {
		if ( ! $f( 'theme2exsel_v2_maker' ) || ! $f( 'theme2exsel_pdp_images' ) || ! $f( 'theme2exsel_product_brand' ) ) {
			return null;
		}
		$r = array_values( array_filter( array_map( 'theme2exsel_dmcc_clean', array_map( 'strval', theme2exsel_json_meta( $id, 'ff_reasons' ) ) ) ) );
		return '' !== theme2exsel_v2_maker( $r, theme2exsel_pdp_images( $product ), theme2exsel_product_brand( $product ) );
	} );
	$try( 'videos', function () use ( $f, $product ) {
		return $f( 'theme2exsel_v2_videos' ) && $f( 'theme2exsel_pdp_videos' ) ? '' !== theme2exsel_v2_videos( theme2exsel_pdp_videos( $product ), theme2exsel_product_brand( $product ), (string) wp_get_attachment_image_url( $product->get_image_id(), 'large' ) ) : null;
	} );
	$try( 'brand_url', function () use ( $f, $product ) {
		return $f( 'theme2exsel_brand_url' ) && $f( 'theme2exsel_product_brand' ) && theme2exsel_product_brand( $product ) ? (string) theme2exsel_brand_url( $product ) : null;
	} );
	wp_reset_postdata();
	return $e;
};
$out = array(
	'cats' => $cats, 'products' => array(), 'cards' => array(), 'dup_skus' => array(), 'requested' => $ids,
	// 2026-11-30 (D17): every store brand name, so the gate can see a title that leads with another brand
	'brand_terms' => array_values( array_map( 'html_entity_decode', (array) get_terms( array( 'taxonomy' => 'product_brand', 'hide_empty' => false, 'fields' => 'names' ) ) ) ),
	// founder 2026-11-11: prices are public; when this is false a guest must see no price at all
	'show_prices' => function_exists( 'theme2exsel_show_prices' ) ? (bool) theme2exsel_show_prices() : null,
);
$skus = array();
foreach ( $ids as $id ) {
	if ( 'product' !== get_post_type( $id ) ) {
		$out['products'][] = array( 'id' => $id, 'status' => 'missing' );
		continue;
	}
	$p = $prod( $id );
	if ( $p['nl'] && $p['nl'] !== $id ) {
		$p['nl_cats'] = array_map( 'intval', (array) wp_get_object_terms( $p['nl'], 'product_cat', array( 'fields' => 'ids' ) ) );
		$p['nl_status'] = get_post_status( $p['nl'] );
	}
	$p['cat_translations'] = array();
	foreach ( $p['cats'] as $c ) {
		$p['cat_translations'][ $c ] = function_exists( 'pll_get_term' ) ? (int) pll_get_term( $c, 'nl' ) : 0;
	}
	$html = '';
	$code = 0;
	if ( 'publish' === $p['status'] && empty( $req['no_render'] ) ) {
		$r = wp_remote_get( add_query_arg( 'pgate', wp_generate_password( 8, false ), $p['url'] ), array( 'timeout' => 60, 'redirection' => 2, 'user-agent' => 'Mozilla/5.0 (envision page gate)' ) );
		$code = is_wp_error( $r ) ? 0 : (int) wp_remote_retrieve_response_code( $r );
		$html = is_wp_error( $r ) ? '' : (string) wp_remote_retrieve_body( $r );
		// the products the page links to as cards (similar, more from the brand)
		if ( preg_match_all( '#<a class="v2card" href="([^"]+)"#', $html, $m ) ) {
			foreach ( array_unique( $m[1] ) as $u ) {
				if ( isset( $out['cards'][ $u ] ) ) {
					continue;
				}
				$cid = url_to_postid( $u );
				$out['cards'][ $u ] = $cid ? array( 'id' => $cid, 'cats' => array_map( 'intval', (array) wp_get_object_terms( $cid, 'product_cat', array( 'fields' => 'ids' ) ) ),
					'brands' => array_map( 'html_entity_decode', (array) wp_get_object_terms( $cid, 'product_brand', array( 'fields' => 'names' ) ) ) ) : array( 'id' => 0 );
			}
		}
	}
	$p['expect'] = $expect( $id );
	$p['http'] = $code;
	$p['html_gz'] = '' === $html ? '' : base64_encode( gzcompress( $html, 6 ) );
	if ( '' !== $p['sku'] ) {
		$skus[] = $p['sku'];
	}
	$out['products'][] = $p;
}
if ( $skus ) {
	$in = implode( ',', array_fill( 0, count( $skus ), '%s' ) );
	$rows = $wpdb->get_results( $wpdb->prepare(
		"SELECT m.meta_value sku, m.post_id id FROM {$wpdb->postmeta} m JOIN {$wpdb->posts} p ON p.ID=m.post_id AND p.post_type='product' AND p.post_status='publish' WHERE m.meta_key='_sku' AND m.meta_value IN ($in)",
		$skus ), ARRAY_A );
	// a product and its translations (Polylang) legitimately share a SKU: count translation groups, not posts
	$groups = array();
	foreach ( $rows as $r ) {
		$tr  = function_exists( 'pll_get_post_translations' ) ? (array) pll_get_post_translations( (int) $r['id'] ) : array();
		$key = $tr ? min( array_map( 'intval', $tr ) ) : (int) $r['id'];
		$groups[ $r['sku'] ][ $key ] = true;
	}
	foreach ( $groups as $sku => $g ) {
		if ( count( $g ) > 1 ) {
			$out['dup_skus'][ $sku ] = count( $g );
		}
	}
}
echo '@@JSON@@' . wp_json_encode( $out );
