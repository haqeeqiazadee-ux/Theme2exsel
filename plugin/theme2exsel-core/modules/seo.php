<?php
/**
 * Module `seo`: search and AI visibility on top of the theme's own search layer.
 *
 * The theme's search layer (includes/theme-seo.php in the packaged suite, inc/seo.php in the theme) prints titles,
 * canonicals, meta descriptions, Open Graph and one JSON-LD graph, and steps aside for Yoast SEO / Rank Math
 * (theme2exsel_seo_plugin_active()). Nothing here redefines it. This module adds:
 *
 *  - One JSON-LD graph per page: the theme's graph stays, an SEO plugin's own graph is switched off while the theme's
 *    prints, and the theme's graph is enriched on the way out: Organization gains the store identity (legal name,
 *    address, phone, VAT and company numbers, logo), WebSite and WebPage gain their descriptions, the product page's
 *    Product gains its minimum order, and the product page gains a FAQPage built from the same answers it shows.
 *  - Yoast SEO / Rank Math integration: empty descriptions filled with the theme's factual one, department and brand
 *    titles without "Archives", over-long product titles shortened (never where the owner set a title or description
 *    by hand), noindex,follow on order pages and sort/filter/add-to-cart variants, and the basket, checkout and account
 *    pages kept out of the sitemaps.
 *  - robots.txt: one group naming the search and AI search crawlers, with the commerce and filter rules.
 *  - /llms.txt (llmstxt.org format) built from the site's own departments and pages.
 *  - IndexNow pings when a product is published or updated (off by default), with the key served at /<key>.txt.
 *  - Google and Bing site verification tags.
 *  - With Polylang: WooCommerce REST product lists that name no language return the default language only.
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

const THEME2EXSEL_CORE_SEO_INDEXNOW = 'https://api.indexnow.org/indexnow';
const THEME2EXSEL_CORE_SEO_RULES    = array(
	'llms\.txt$'          => 'index.php?t2xc_llms=1',
	'([a-f0-9]{32})\.txt$' => 'index.php?t2xc_inx=$matches[1]',
);

/* ------------------------------------------------------------------------------------------------
 * Small helpers
 * --------------------------------------------------------------------------------------------- */

/**
 * Plain text trimmed to a meta-description length at a word boundary.
 *
 * @param string $text Text or HTML.
 * @param int    $max  Characters.
 * @return string
 */
function theme2exsel_core_seo_trim( $text, $max = 155 ) {
	$text = trim( (string) preg_replace( '/\s+/u', ' ', wp_strip_all_tags( html_entity_decode( (string) $text, ENT_QUOTES, 'UTF-8' ) ) ) );
	if ( mb_strlen( $text ) <= $max ) {
		return $text;
	}
	$cut = mb_substr( $text, 0, $max - 1 );
	$sp  = strrpos( $cut, ' ' ); // Byte offset of an ASCII space: a safe UTF-8 cut (mb_strrpos is not polyfilled by WordPress).
	return rtrim( $sp ? substr( $cut, 0, $sp ) : $cut, ' ,;:-' ) . '…';
}

/**
 * A term's display name.
 *
 * @param WP_Term $term Term.
 * @return string
 */
function theme2exsel_core_seo_term_name( $term ) {
	if ( function_exists( 'theme2exsel_term_label' ) ) {
		$label = (string) theme2exsel_term_label( $term );
		if ( '' !== $label ) {
			return $label;
		}
	}
	return trim( html_entity_decode( (string) $term->name, ENT_QUOTES, 'UTF-8' ) );
}

/**
 * Is this a product department or brand archive?
 *
 * @return bool
 */
function theme2exsel_core_seo_is_product_term() {
	return is_tax( 'product_cat' ) || is_tax( 'product_brand' ) || is_tax( 'pa_brand' );
}

/**
 * Is the current view a single product page?
 *
 * @return bool
 */
function theme2exsel_core_seo_is_product() {
	return function_exists( 'is_product' ) && is_product();
}

/**
 * Did the site owner write this view's title or description by hand in Yoast SEO or Rank Math?
 * Hand-written values are never replaced.
 *
 * @param string $field title|desc.
 * @return bool
 */
function theme2exsel_core_seo_owner_set( $field ) {
	$obj = get_queried_object();
	if ( $obj instanceof WP_Post ) {
		$keys = 'title' === $field ? array( '_yoast_wpseo_title', 'rank_math_title' ) : array( '_yoast_wpseo_metadesc', 'rank_math_description' );
		foreach ( $keys as $key ) {
			if ( '' !== trim( (string) get_post_meta( $obj->ID, $key, true ) ) ) {
				return true;
			}
		}
		return false;
	}
	if ( $obj instanceof WP_Term ) {
		if ( class_exists( 'WPSEO_Taxonomy_Meta' ) && method_exists( 'WPSEO_Taxonomy_Meta', 'get_term_meta' ) ) {
			$v = WPSEO_Taxonomy_Meta::get_term_meta( $obj, $obj->taxonomy, 'title' === $field ? 'title' : 'desc' );
			if ( is_string( $v ) && '' !== trim( $v ) ) {
				return true;
			}
		}
		return '' !== trim( (string) get_term_meta( $obj->term_id, 'title' === $field ? 'rank_math_title' : 'rank_math_description', true ) );
	}
	return false;
}

/**
 * The product's storefront name (the theme's gate-safe title when available).
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_core_seo_product_name( $product ) {
	$name = function_exists( 'theme2exsel_product_title' ) ? theme2exsel_product_title( $product ) : $product->get_name();
	return trim( (string) preg_replace( '/\s+/u', ' ', html_entity_decode( wp_strip_all_tags( (string) $name ), ENT_QUOTES, 'UTF-8' ) ) );
}

/**
 * The minimum order quantity the store enforces for a product (0 when none).
 *
 * @param WC_Product $product Product.
 * @return int
 */
function theme2exsel_core_seo_product_moq( $product ) {
	$moq = function_exists( 'theme2exsel_catv2_min_order' ) ? (int) theme2exsel_catv2_min_order( $product ) : 0;
	return max( 0, (int) apply_filters( 'theme2exsel_core_min_order', $moq, $product ) );
}

/**
 * The store name for titles.
 *
 * @return string
 */
function theme2exsel_core_seo_store_name() {
	return (string) theme2exsel_core_identity( 'store_name' );
}

/* ------------------------------------------------------------------------------------------------
 * Titles and descriptions inside Yoast SEO / Rank Math
 * --------------------------------------------------------------------------------------------- */

/**
 * The theme's factual description for this view ('' when the theme layer is not loaded).
 *
 * @return string
 */
function theme2exsel_core_seo_description() {
	return function_exists( 'theme2exsel_meta_description' ) ? (string) theme2exsel_meta_description() : '';
}

/**
 * Description filter for Yoast SEO and Rank Math. An empty description is filled; a department or brand without a
 * hand-written description gets the theme's short one, because the plugins otherwise fall back to the whole term
 * description (a long buying guide).
 *
 * @param string $desc Plugin description.
 * @return string
 */
function theme2exsel_core_seo_filter_desc( $desc ) {
	$own = theme2exsel_core_seo_is_product_term() && ! theme2exsel_core_seo_owner_set( 'desc' );
	if ( '' !== trim( (string) $desc ) && ! $own ) {
		return $desc;
	}
	$mine = theme2exsel_core_seo_description();
	return '' !== $mine ? $mine : $desc;
}

/**
 * "<name> (<part>) | <store>" within 65 characters, the name cut at a word.
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_core_seo_product_title( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return '';
	}
	$name  = theme2exsel_core_seo_product_name( $product );
	$sku   = trim( (string) $product->get_sku() );
	$part  = ( '' !== $sku && mb_strlen( $sku ) <= 24 && false === stripos( $name, $sku ) ) ? $sku : '';
	$store = theme2exsel_core_seo_store_name();
	$tail  = '' !== $store ? ' | ' . $store : '';
	$sfx   = ( '' !== $part ? ' (' . $part . ')' : '' ) . $tail;
	if ( 65 - mb_strlen( $sfx ) < 20 ) {
		// A long part number would leave too little of the name; the name matters more, so the part is left out.
		$sfx = $tail;
	}
	$room = max( 20, 65 - mb_strlen( $sfx ) );
	if ( mb_strlen( $name ) > $room ) {
		$cut  = mb_substr( $name, 0, $room );
		$sp   = strrpos( $cut, ' ' );
		$name = rtrim( $sp ? substr( $cut, 0, $sp ) : $cut, ' ,;:-(/' );
	}
	return '' !== $name ? $name . $sfx : '';
}

/**
 * Title filter for Yoast SEO and Rank Math: departments and brands without "Archives", over-long product titles
 * shortened. Hand-written titles are left alone.
 *
 * @param string $title Plugin title.
 * @return string
 */
function theme2exsel_core_seo_filter_title( $title ) {
	if ( theme2exsel_core_seo_owner_set( 'title' ) ) {
		return $title;
	}
	if ( theme2exsel_core_seo_is_product() ) {
		$plain = trim( html_entity_decode( wp_strip_all_tags( (string) $title ), ENT_QUOTES, 'UTF-8' ) );
		if ( '' !== $plain && mb_strlen( $plain ) <= 70 ) {
			return $title;
		}
		$mine = theme2exsel_core_seo_product_title( wc_get_product( get_queried_object_id() ) );
		return '' !== $mine ? $mine : $title;
	}
	if ( theme2exsel_core_seo_is_product_term() ) {
		$term = get_queried_object();
		if ( ! $term instanceof WP_Term ) {
			return $title;
		}
		$paged = max( 1, (int) get_query_var( 'paged' ) );
		/* translators: %d: page number */
		$page  = $paged > 1 ? ' – ' . sprintf( __( 'Page %d', 'theme2exsel-core' ), $paged ) : '';
		$store = theme2exsel_core_seo_store_name();
		return theme2exsel_core_seo_term_name( $term ) . $page . ( '' !== $store ? ' | ' . $store : '' );
	}
	return $title;
}

/* ------------------------------------------------------------------------------------------------
 * Robots meta
 * --------------------------------------------------------------------------------------------- */

/**
 * Should the current view be noindex,follow? Order pages and sort / filter / add-to-cart variants of a listing.
 *
 * @return bool
 */
function theme2exsel_core_seo_noindex() {
	$noindex = false;
	if ( function_exists( 'is_wc_endpoint_url' ) && ( is_wc_endpoint_url( 'order-received' ) || is_wc_endpoint_url( 'order-pay' ) ) ) {
		$noindex = true;
	}
	if ( function_exists( 'is_cart' ) && ( is_cart() || is_checkout() || is_account_page() ) ) {
		$noindex = true;
	}
	foreach ( array_keys( $_GET ) as $key ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- keys only, read-only.
		$key = sanitize_key( $key );
		if ( in_array( $key, array( 'orderby', 'min_price', 'max_price', 'add-to-cart', 'rating_filter', 'per_page', 'view' ), true ) || 0 === strpos( $key, 'filter_' ) || 0 === strpos( $key, 'query_type_' ) ) {
			$noindex = true;
		}
	}
	if ( is_page() && in_array( (int) get_queried_object_id(), array_map( 'intval', (array) apply_filters( 'theme2exsel_core_seo_noindex_page_ids', array() ) ), true ) ) {
		$noindex = true;
	}
	return (bool) apply_filters( 'theme2exsel_core_seo_noindex', $noindex );
}

/**
 * WordPress core robots (no SEO plugin): adds the views above to the theme's own rule.
 *
 * @param array $robots Directives.
 * @return array
 */
function theme2exsel_core_seo_wp_robots( $robots ) {
	if ( ! theme2exsel_core_seo_noindex() ) {
		return $robots;
	}
	unset( $robots['index'], $robots['max-image-preview'], $robots['max-snippet'], $robots['max-video-preview'] );
	$robots['noindex'] = true;
	$robots['follow']  = true;
	return $robots;
}

/**
 * Yoast SEO string form.
 *
 * @param string $robots Robots value.
 * @return string
 */
function theme2exsel_core_seo_yoast_robots( $robots ) {
	return theme2exsel_core_seo_noindex() ? 'noindex, follow' : $robots;
}

/**
 * Yoast SEO array form and Rank Math (both keyed index / follow).
 *
 * @param array $robots Robots values.
 * @return array
 */
function theme2exsel_core_seo_plugin_robots_array( $robots ) {
	if ( ! theme2exsel_core_seo_noindex() ) {
		return $robots;
	}
	$robots = (array) $robots;
	unset( $robots['max-snippet'], $robots['max-image-preview'], $robots['max-video-preview'] );
	$robots['index']  = 'noindex';
	$robots['follow'] = 'follow';
	return $robots;
}

/* ------------------------------------------------------------------------------------------------
 * Sitemaps
 * --------------------------------------------------------------------------------------------- */

/**
 * Page IDs that never belong in a sitemap: basket, checkout and account (never the front page).
 *
 * @return int[]
 */
function theme2exsel_core_seo_sitemap_excluded() {
	$out = array();
	if ( function_exists( 'wc_get_page_id' ) ) {
		foreach ( array( 'cart', 'checkout', 'myaccount' ) as $page ) {
			$out[] = (int) wc_get_page_id( $page );
		}
	}
	$out   = array_merge( $out, array_map( 'intval', (array) apply_filters( 'theme2exsel_core_seo_noindex_page_ids', array() ) ) );
	$front = (int) get_option( 'page_on_front' );
	return array_values(
		array_unique(
			array_filter(
				$out,
				static function ( $id ) use ( $front ) {
					return $id > 0 && $id !== $front;
				}
			)
		)
	);
}

/**
 * Yoast SEO: excluded post IDs.
 *
 * @param array $ids IDs.
 * @return int[]
 */
function theme2exsel_core_seo_yoast_sitemap_posts( $ids ) {
	return array_values( array_unique( array_merge( array_map( 'intval', (array) $ids ), theme2exsel_core_seo_sitemap_excluded() ) ) );
}

/**
 * Rank Math: drop an excluded page's sitemap entry.
 *
 * @param array|false $url    Entry.
 * @param string      $type   Object type.
 * @param mixed       $object Object.
 * @return array|false
 */
function theme2exsel_core_seo_rank_math_entry( $url, $type, $object ) {
	if ( 'post' === $type && $object instanceof WP_Post && in_array( (int) $object->ID, theme2exsel_core_seo_sitemap_excluded(), true ) ) {
		return false;
	}
	return $url;
}

/**
 * WordPress core sitemap: excluded pages.
 *
 * @param array  $args      WP_Query args.
 * @param string $post_type Post type.
 * @return array
 */
function theme2exsel_core_seo_core_sitemap( $args, $post_type ) {
	if ( 'page' === $post_type ) {
		$args['post__not_in'] = array_merge( isset( $args['post__not_in'] ) ? (array) $args['post__not_in'] : array(), theme2exsel_core_seo_sitemap_excluded() );
	}
	return $args;
}

/**
 * Term IDs of departments and brands that belong to an inactive Polylang language (cached 12 h).
 *
 * @return int[]
 */
function theme2exsel_core_seo_inactive_language_terms() {
	if ( ! function_exists( 'PLL' ) || ! isset( PLL()->model ) ) {
		return array();
	}
	$cached = get_transient( 't2xc_seo_inactive_terms' );
	if ( is_array( $cached ) ) {
		return $cached;
	}
	// Polylang files each term under a "pll_<language>" term of the term_language taxonomy. get_objects_in_term() reads
	// that link straight from the database: get_terms( 'lang' => ... ) returns nothing for an inactive language on a
	// front-end request, which is when the sitemap is built. The language list is read the same way: on a front-end
	// request Polylang leaves inactive languages out of it.
	global $wpdb;
	$active = array();
	foreach ( PLL()->model->get_languages_list() as $lang ) {
		if ( ! empty( $lang->active ) ) {
			$active[] = 'pll_' . $lang->slug;
		}
	}
	if ( ! $active ) {
		return array();
	}
	$groups = $wpdb->get_results( "SELECT t.slug, tt.term_id FROM {$wpdb->terms} t JOIN {$wpdb->term_taxonomy} tt ON tt.term_id = t.term_id WHERE tt.taxonomy = 'term_language'" ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- read-only, cached below.
	$ids    = array();
	foreach ( (array) $groups as $group ) {
		if ( in_array( (string) $group->slug, $active, true ) ) {
			continue;
		}
		$found = get_objects_in_term( (int) $group->term_id, 'term_language' );
		if ( is_array( $found ) ) {
			$ids = array_merge( $ids, array_map( 'intval', $found ) );
		}
	}
	$ids = array_values( array_unique( $ids ) );
	set_transient( 't2xc_seo_inactive_terms', $ids, $ids ? 12 * HOUR_IN_SECONDS : 5 * MINUTE_IN_SECONDS );
	return $ids;
}

/**
 * Yoast SEO: drop inactive-language departments and brands (they print the default-language URL a second time).
 * Yoast compares with in_array( ..., true ) against term IDs that come back from its own query as strings, so each ID
 * is listed both as an integer and as a string.
 *
 * @param array $ids IDs.
 * @return array
 */
function theme2exsel_core_seo_yoast_sitemap_terms( $ids ) {
	$ints = array_values( array_unique( array_merge( array_map( 'intval', (array) $ids ), theme2exsel_core_seo_inactive_language_terms() ) ) );
	return array_merge( $ints, array_map( 'strval', $ints ) );
}

/**
 * The sitemap index URL of whichever generator is on ('' when none).
 *
 * @return string
 */
function theme2exsel_core_seo_sitemap_url() {
	if ( defined( 'WPSEO_VERSION' ) ) {
		$on = class_exists( 'WPSEO_Options' ) ? (bool) WPSEO_Options::get( 'enable_xml_sitemap', true ) : true;
		if ( $on ) {
			return home_url( '/sitemap_index.xml' );
		}
	}
	if ( defined( 'RANK_MATH_VERSION' ) ) {
		return home_url( '/sitemap_index.xml' );
	}
	$core = function_exists( 'get_sitemap_url' ) ? get_sitemap_url( 'index' ) : false;
	return is_string( $core ) ? $core : '';
}

/* ------------------------------------------------------------------------------------------------
 * robots.txt
 * --------------------------------------------------------------------------------------------- */

/**
 * One group for every crawler. A crawler obeys only the most specific group that names it, so a separate
 * "User-agent: Googlebot / Allow: /" group would let Googlebot ignore the basket and filter rules. Runs last and
 * replaces the generated file (WordPress serves it only when the web root has no physical robots.txt).
 *
 * @param string $output Generated robots.txt.
 * @param bool   $public Site is public.
 * @return string
 */
function theme2exsel_core_seo_robots_txt( $output, $public ) {
	if ( ! $public ) {
		return $output;
	}
	$bots  = (array) apply_filters( 'theme2exsel_core_seo_robots_agents', array( '*', 'Googlebot', 'Bingbot', 'OAI-SearchBot', 'ChatGPT-User', 'PerplexityBot', 'Perplexity-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'Applebot' ) );
	$lines = array( '# Search and AI search crawlers are welcome; basket, account and filter URLs are not for crawling.' );
	foreach ( $bots as $bot ) {
		$bot = preg_replace( '/[^A-Za-z0-9*._-]/', '', (string) $bot );
		if ( '' !== $bot ) {
			$lines[] = 'User-agent: ' . $bot;
		}
	}
	$path    = (string) wp_parse_url( home_url( '/' ), PHP_URL_PATH );
	$path    = '' !== $path ? trailingslashit( $path ) : '/';
	$lines[] = 'Allow: ' . $path;
	$lines[] = 'Allow: ' . (string) wp_parse_url( admin_url( 'admin-ajax.php' ), PHP_URL_PATH );
	$lines[] = 'Disallow: ' . (string) wp_parse_url( admin_url( '/' ), PHP_URL_PATH );
	$up      = wp_get_upload_dir();
	$uploads = ! empty( $up['baseurl'] ) ? wp_parse_url( (string) $up['baseurl'], PHP_URL_PATH ) : '';
	if ( $uploads ) {
		foreach ( array( 'wc-logs/', 'woocommerce_transient_files/', 'woocommerce_uploads/' ) as $dir ) {
			$lines[] = 'Disallow: ' . trailingslashit( $uploads ) . $dir;
		}
	}
	if ( function_exists( 'wc_get_page_id' ) ) {
		foreach ( array( 'cart', 'checkout', 'myaccount' ) as $page ) {
			$id = (int) wc_get_page_id( $page );
			if ( $id > 0 && $id !== (int) get_option( 'page_on_front' ) ) {
				$p = wp_parse_url( (string) get_permalink( $id ), PHP_URL_PATH );
				if ( $p && $p !== $path ) {
					$lines[] = 'Disallow: ' . $p;
				}
			}
		}
	}
	foreach ( array( 'add-to-cart=', 'orderby=', 'filter_', 'min_price=', 'max_price=' ) as $param ) {
		$lines[] = 'Disallow: /*?*' . $param;
	}
	$map = theme2exsel_core_seo_sitemap_url();
	if ( '' !== $map ) {
		$lines[] = '';
		$lines[] = 'Sitemap: ' . $map;
	}
	return implode( "\n", $lines ) . "\n";
}

/* ------------------------------------------------------------------------------------------------
 * Structured data: one graph
 * --------------------------------------------------------------------------------------------- */

/**
 * Will the theme's graph print on this request?
 *
 * @return bool
 */
function theme2exsel_core_seo_theme_graph() {
	return function_exists( 'theme2exsel_jsonld' ) && ( false !== has_action( 'wp_footer', 'theme2exsel_jsonld' ) || false !== has_action( 'wp_footer', 'theme2exsel_core_seo_jsonld' ) ) && (bool) apply_filters( 'theme2exsel_output_jsonld', true );
}

/**
 * Print the theme's graph through the enricher instead of directly.
 */
function theme2exsel_core_seo_swap_graph() {
	if ( function_exists( 'theme2exsel_jsonld' ) && false !== has_action( 'wp_footer', 'theme2exsel_jsonld' ) ) {
		remove_action( 'wp_footer', 'theme2exsel_jsonld', 20 );
		add_action( 'wp_footer', 'theme2exsel_core_seo_jsonld', 20 );
	}
}

/**
 * The store identity merged into the theme's Organization node. Empty identity fields add nothing.
 *
 * @param array $org Organization node.
 * @return array
 */
function theme2exsel_core_seo_org_facts( array $org ) {
	$id   = theme2exsel_core_identity();
	$home = home_url( '/' );
	if ( '' !== $id['legal_name'] ) {
		$org['legalName'] = $id['legal_name'];
	}
	$intro = trim( (string) theme2exsel_core_get( 'seo', 'llms_intro', '' ) );
	$desc  = theme2exsel_core_seo_trim( '' !== $intro ? $intro : (string) get_bloginfo( 'description' ), 300 );
	if ( '' !== $desc ) {
		$org['description'] = $desc;
	}
	if ( empty( $org['email'] ) && '' !== $id['email'] ) {
		$org['email'] = $id['email'];
	}
	if ( '' !== $id['phone'] ) {
		$org['telephone'] = $id['phone'];
	}
	if ( '' !== $id['vat_no'] ) {
		$org['vatID'] = $id['vat_no'];
	}
	if ( '' !== $id['company_no'] ) {
		$org['identifier'] = array(
			array(
				'@type'      => 'PropertyValue',
				'propertyID' => __( 'Company number', 'theme2exsel-core' ),
				'value'      => $id['company_no'],
			),
		);
	}
	$street = trim( implode( ', ', array_filter( array_map( 'trim', preg_split( '/\r\n|\r|\n/', $id['address'] ) ), 'strlen' ) ) );
	if ( '' !== $street || '' !== $id['country'] ) {
		$addr = array( '@type' => 'PostalAddress' );
		if ( '' !== $street ) {
			$addr['streetAddress'] = $street;
		}
		if ( '' !== $id['country'] ) {
			$addr['addressCountry'] = $id['country'];
		}
		$org['address'] = $addr;
	}
	if ( '' !== $id['phone'] || '' !== $id['email'] ) {
		$cp = array(
			'@type'       => 'ContactPoint',
			'contactType' => 'customer service',
		);
		if ( '' !== $id['phone'] ) {
			$cp['telephone'] = $id['phone'];
		}
		if ( '' !== $id['email'] ) {
			$cp['email'] = $id['email'];
		}
		$org['contactPoint'] = array( $cp );
	}
	$logo = '' !== $id['logo_id'] ? wp_get_attachment_image_url( (int) $id['logo_id'], 'full' ) : '';
	if ( $logo ) {
		$org['logo']  = array(
			'@type'      => 'ImageObject',
			'@id'        => $home . '#logo',
			'url'        => $logo,
			'contentUrl' => $logo,
		);
		$org['image'] = array( '@id' => $home . '#logo' );
	}
	return (array) apply_filters( 'theme2exsel_core_seo_organization', $org );
}

/**
 * The product page's own Product node: the minimum order as a PropertyValue.
 *
 * @param array $node Product node.
 * @return array
 */
function theme2exsel_core_seo_product_node( array $node ) {
	$product = wc_get_product( get_queried_object_id() );
	if ( ! $product instanceof WC_Product ) {
		return $node;
	}
	$moq = theme2exsel_core_seo_product_moq( $product );
	if ( $moq > 1 ) {
		$props                      = ( isset( $node['additionalProperty'] ) && is_array( $node['additionalProperty'] ) ) ? $node['additionalProperty'] : array();
		$props[]                    = array(
			'@type'    => 'PropertyValue',
			'name'     => __( 'Minimum order quantity', 'theme2exsel-core' ),
			'value'    => $moq,
			'unitText' => __( 'units', 'theme2exsel-core' ),
		);
		$node['additionalProperty'] = $props;
	}
	return $node;
}

/**
 * The questions and answers the product page shows: the theme's product answers and its trade answers. A FAQPage
 * that says anything the page does not show is not allowed, so nothing else goes in.
 *
 * @param WC_Product $product Product.
 * @return array[] q, a
 */
function theme2exsel_core_seo_product_faq_rows( $product ) {
	$rows = array();
	if ( function_exists( 'theme2exsel_pdp_product_faq' ) ) {
		$rows = array_merge( $rows, (array) theme2exsel_pdp_product_faq( $product ) );
	}
	if ( function_exists( 'theme2exsel_trade_faq' ) ) {
		$rows = array_merge( $rows, (array) theme2exsel_trade_faq() );
	}
	return (array) apply_filters( 'theme2exsel_core_seo_product_faq', $rows, $product );
}

/**
 * FAQPage node for the product page ('' rows: null).
 *
 * @return array|null
 */
function theme2exsel_core_seo_faq_node() {
	$product = theme2exsel_core_seo_is_product() ? wc_get_product( get_queried_object_id() ) : null;
	if ( ! $product instanceof WC_Product ) {
		return null;
	}
	$main = array();
	$seen = array();
	foreach ( theme2exsel_core_seo_product_faq_rows( $product ) as $row ) {
		$q = is_array( $row ) && isset( $row['q'] ) ? trim( wp_strip_all_tags( (string) $row['q'] ) ) : '';
		$a = is_array( $row ) && isset( $row['a'] ) ? trim( wp_strip_all_tags( (string) $row['a'] ) ) : '';
		if ( '' === $q || '' === $a || isset( $seen[ $q ] ) ) {
			continue;
		}
		$seen[ $q ] = true;
		$main[]     = array(
			'@type'          => 'Question',
			'name'           => html_entity_decode( $q, ENT_QUOTES, 'UTF-8' ),
			'acceptedAnswer' => array(
				'@type' => 'Answer',
				'text'  => html_entity_decode( $a, ENT_QUOTES, 'UTF-8' ),
			),
		);
	}
	if ( ! $main ) {
		return null;
	}
	$url = (string) get_permalink( $product->get_id() );
	return array(
		'@type'      => 'FAQPage',
		'@id'        => $url . '#faq',
		'url'        => $url,
		'isPartOf'   => array( '@id' => home_url( '/' ) . '#site' ),
		'mainEntity' => $main,
	);
}

/**
 * The description printed for this view: the SEO plugin's when it has one, else the theme's.
 *
 * @return string
 */
function theme2exsel_core_seo_current_description() {
	$desc = '';
	if ( function_exists( 'YoastSEO' ) ) {
		try {
			$meta = YoastSEO()->meta->for_current_page();
			$desc = $meta ? (string) $meta->description : '';
		} catch ( Throwable $e ) {
			$desc = '';
		}
	}
	return theme2exsel_core_seo_filter_desc( $desc );
}

/**
 * Capture the theme's graph, enrich it, print it once. Falls back to the theme's own output untouched.
 */
function theme2exsel_core_seo_jsonld() {
	ob_start();
	theme2exsel_jsonld();
	$html = (string) ob_get_clean();
	if ( ! preg_match( '#<script type="application/ld\+json">(.*)</script>#s', $html, $m ) ) {
		echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- the theme's own escaped output.
		return;
	}
	$ld = json_decode( $m[1], true );
	if ( ! is_array( $ld ) || empty( $ld['@graph'] ) || ! is_array( $ld['@graph'] ) ) {
		echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- the theme's own escaped output.
		return;
	}
	$desc    = theme2exsel_core_seo_trim( theme2exsel_core_seo_current_description(), 300 );
	$tagline = theme2exsel_core_seo_trim( (string) get_bloginfo( 'description' ), 300 );
	foreach ( $ld['@graph'] as $i => $node ) {
		$type = ( is_array( $node ) && isset( $node['@type'] ) ) ? $node['@type'] : '';
		if ( 'Organization' === $type ) {
			$ld['@graph'][ $i ] = theme2exsel_core_seo_org_facts( $node );
		} elseif ( 'Product' === $type && theme2exsel_core_seo_is_product() && isset( $node['@id'] ) && '#product' === substr( (string) $node['@id'], -8 ) ) {
			$ld['@graph'][ $i ] = theme2exsel_core_seo_product_node( $node );
		} elseif ( 'WebSite' === $type && '' !== $tagline && empty( $node['description'] ) ) {
			$ld['@graph'][ $i ]['description'] = $tagline;
		} elseif ( in_array( $type, array( 'WebPage', 'CollectionPage' ), true ) && '' !== $desc && empty( $node['description'] ) ) {
			$ld['@graph'][ $i ]['description'] = $desc;
		}
	}
	$faq = theme2exsel_core_seo_faq_node();
	if ( $faq ) {
		$ld['@graph'][] = $faq;
	}
	$ld = apply_filters( 'theme2exsel_core_seo_graph', $ld );
	echo '<script type="application/ld+json">' . wp_json_encode( $ld, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP ) . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- JSON with JSON_HEX_TAG.
}

/**
 * Without the theme's graph and without an SEO plugin (another theme is active): a minimal Organization + WebSite
 * graph from the store identity, so the identity still reaches search engines. WooCommerce prints its own Product and
 * BreadcrumbList data in that case.
 */
function theme2exsel_core_seo_fallback_graph() {
	if ( theme2exsel_core_seo_theme_graph() || ( function_exists( 'theme2exsel_seo_plugin_active' ) ? theme2exsel_seo_plugin_active() : ( defined( 'WPSEO_VERSION' ) || defined( 'RANK_MATH_VERSION' ) ) ) || ! is_front_page() ) {
		return;
	}
	$home = home_url( '/' );
	$org  = theme2exsel_core_seo_org_facts(
		array(
			'@type' => 'Organization',
			'@id'   => $home . '#org',
			'name'  => theme2exsel_core_seo_store_name(),
			'url'   => $home,
		)
	);
	$site = array(
		'@type'     => 'WebSite',
		'@id'       => $home . '#site',
		'url'       => $home,
		'name'      => theme2exsel_core_seo_store_name(),
		'publisher' => array( '@id' => $home . '#org' ),
	);
	$ld   = array(
		'@context' => 'https://schema.org',
		'@graph'   => array( $org, $site ),
	);
	echo '<script type="application/ld+json">' . wp_json_encode( $ld, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP ) . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- JSON with JSON_HEX_TAG.
}

/* ------------------------------------------------------------------------------------------------
 * Site verification
 * --------------------------------------------------------------------------------------------- */

/**
 * A verification code as typed: the bare code, or the content of a pasted meta tag.
 *
 * @param string $raw Setting value.
 * @return string
 */
function theme2exsel_core_seo_verify_code( $raw ) {
	$raw = trim( (string) $raw );
	if ( preg_match( '/content\s*=\s*["\']([^"\']+)["\']/i', $raw, $m ) ) {
		$raw = $m[1];
	}
	return (string) preg_replace( '/[^A-Za-z0-9_\-=+\/.]/', '', $raw );
}

/**
 * Google and Bing verification tags.
 */
function theme2exsel_core_seo_verify_tags() {
	$tags = array(
		'google-site-verification' => theme2exsel_core_seo_verify_code( (string) theme2exsel_core_get( 'seo', 'verify_google', '' ) ),
		'msvalidate.01'            => theme2exsel_core_seo_verify_code( (string) theme2exsel_core_get( 'seo', 'verify_bing', '' ) ),
	);
	foreach ( $tags as $name => $code ) {
		if ( '' !== $code ) {
			echo '<meta name="' . esc_attr( $name ) . '" content="' . esc_attr( $code ) . '">' . "\n";
		}
	}
}

/* ------------------------------------------------------------------------------------------------
 * Rewrite rules for /llms.txt and the IndexNow key file
 * --------------------------------------------------------------------------------------------- */

/**
 * Register the rules; flush once when they are new or missing (never on every load).
 */
function theme2exsel_core_seo_rewrites() {
	foreach ( THEME2EXSEL_CORE_SEO_RULES as $regex => $query ) {
		add_rewrite_rule( $regex, $query, 'top' );
	}
	if ( '' === (string) get_option( 'permalink_structure' ) ) {
		return; // Plain permalinks: no rewrite rules exist to flush.
	}
	$sig   = md5( (string) wp_json_encode( THEME2EXSEL_CORE_SEO_RULES ) );
	$rules = get_option( 'rewrite_rules' );
	// The presence check catches a flush made while the module was off (rules dropped, flag still set).
	if ( get_option( 't2xc_seo_rewrite' ) !== $sig || ! is_array( $rules ) || ! isset( $rules['llms\.txt$'] ) ) {
		flush_rewrite_rules( false );
		update_option( 't2xc_seo_rewrite', $sig, false );
	}
}

/**
 * Query variables for the rules.
 *
 * @param string[] $vars Vars.
 * @return string[]
 */
function theme2exsel_core_seo_query_vars( $vars ) {
	$vars[] = 't2xc_llms';
	$vars[] = 't2xc_inx';
	return $vars;
}

/**
 * Answer /llms.txt and /<key>.txt; every other request passes through.
 *
 * @param WP $wp Request.
 */
function theme2exsel_core_seo_serve( $wp ) {
	$llms = ! empty( $wp->query_vars['t2xc_llms'] );
	$key  = isset( $wp->query_vars['t2xc_inx'] ) ? (string) $wp->query_vars['t2xc_inx'] : '';
	if ( ! $llms && '' === $key ) {
		return;
	}
	$method = isset( $_SERVER['REQUEST_METHOD'] ) ? strtoupper( sanitize_key( wp_unslash( $_SERVER['REQUEST_METHOD'] ) ) ) : 'GET';
	if ( 'GET' !== $method && 'HEAD' !== $method ) {
		return;
	}
	// A matched route that is switched off or does not carry the stored key is an explicit 404 - not a fall-through
	// that WordPress might render as the home page with 200 (Codex r12 Z22).
	$not_found = static function () {
		status_header( 404 );
		nocache_headers();
		header( 'Content-Type: text/plain; charset=utf-8' );
		header( 'X-Robots-Tag: noindex' );
		exit( esc_html__( 'Not found.', 'theme2exsel-core' ) );
	};
	if ( $llms ) {
		if ( ! theme2exsel_core_get( 'seo', 'llms', true ) ) {
			$not_found();
		}
		$body = theme2exsel_core_seo_llms_text();
		$age  = HOUR_IN_SECONDS;
	} else {
		$stored = (string) get_option( 't2xc_indexnow_key', '' );
		if ( ! theme2exsel_core_get( 'seo', 'indexnow', false ) || ! preg_match( '/^[a-f0-9]{32}$/', $stored ) || ! hash_equals( $stored, $key ) ) {
			$not_found();
		}
		$body = $stored;
		$age  = DAY_IN_SECONDS;
	}
	status_header( 200 );
	header( 'Content-Type: text/plain; charset=utf-8' );
	header( 'X-Robots-Tag: noindex' );
	header( 'Cache-Control: public, max-age=' . (int) $age );
	if ( 'HEAD' !== $method ) {
		echo $body; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- text/plain: site names, permalinks and a hex key; no HTML context.
	}
	exit;
}

/* ------------------------------------------------------------------------------------------------
 * llms.txt
 * --------------------------------------------------------------------------------------------- */

/**
 * One markdown text, safe for a link label (no brackets or line breaks).
 *
 * @param string $text Text.
 * @return string
 */
function theme2exsel_core_seo_md( $text ) {
	return trim( (string) preg_replace( '/[\[\]\r\n]+/', ' ', html_entity_decode( wp_strip_all_tags( (string) $text ), ENT_QUOTES, 'UTF-8' ) ) );
}

/**
 * "- [Title](url)" for a published page, or null.
 *
 * @param int    $id    Page ID.
 * @param string $title Label ('' = the page title).
 * @return string|null
 */
function theme2exsel_core_seo_llms_page( $id, $title = '' ) {
	$id = (int) $id;
	if ( $id <= 0 || 'publish' !== get_post_status( $id ) || '' !== (string) get_post_field( 'post_password', $id ) ) {
		return null;
	}
	$label = theme2exsel_core_seo_md( '' !== $title ? $title : get_the_title( $id ) );
	return '' !== $label ? '- [' . $label . '](' . esc_url_raw( (string) get_permalink( $id ) ) . ')' : null;
}

/**
 * The live top-level departments that hold published products, largest first.
 *
 * @return string[]
 */
function theme2exsel_core_seo_llms_departments() {
	if ( ! taxonomy_exists( 'product_cat' ) ) {
		return array();
	}
	$terms = get_terms(
		array(
			'taxonomy'   => 'product_cat',
			'parent'     => 0,
			'hide_empty' => false,
		)
	);
	if ( is_wp_error( $terms ) || ! is_array( $terms ) ) {
		return array();
	}
	$skip = array_map( 'intval', (array) apply_filters( 'theme2exsel_core_llms_skip_departments', array( (int) get_option( 'default_product_cat' ) ) ) );
	$rows = array();
	foreach ( $terms as $term ) {
		if ( in_array( (int) $term->term_id, $skip, true ) ) {
			continue;
		}
		// term->count is direct products only; WooCommerce keeps the total including sub-departments in term meta.
		$num = max( (int) $term->count, (int) get_term_meta( $term->term_id, 'product_count_product_cat', true ) );
		if ( $num < 1 ) {
			continue;
		}
		$link = get_term_link( $term );
		if ( is_wp_error( $link ) ) {
			continue;
		}
		$rows[] = array( $num, '- [' . theme2exsel_core_seo_md( theme2exsel_core_seo_term_name( $term ) ) . '](' . esc_url_raw( $link ) . ')' );
	}
	usort(
		$rows,
		static function ( $a, $b ) {
			return $b[0] <=> $a[0];
		}
	);
	return array_slice( array_column( $rows, 1 ), 0, 50 );
}

/**
 * The store's own pages: shop, terms, returns, privacy, contact, then the other published top-level pages.
 *
 * @return array{0: string[], 1: string[]} Buying lines, company lines.
 */
function theme2exsel_core_seo_llms_pages() {
	$used   = array();
	$buying = array();
	$about  = array();
	$woo    = function_exists( 'wc_get_page_id' );
	$add    = static function ( &$list, $id, $label = '' ) use ( &$used ) {
		$id = (int) $id;
		if ( $id <= 0 || isset( $used[ $id ] ) ) {
			return;
		}
		$line = theme2exsel_core_seo_llms_page( $id, $label );
		if ( null !== $line ) {
			$used[ $id ] = true;
			$list[]      = $line;
		}
	};
	if ( $woo ) {
		$add( $buying, wc_get_page_id( 'shop' ), __( 'All products', 'theme2exsel-core' ) );
		$add( $buying, wc_get_page_id( 'terms' ) );
		$add( $buying, (int) get_option( 'woocommerce_refund_returns_page_id' ) );
		foreach ( array( 'cart', 'checkout', 'myaccount' ) as $skip ) {
			$used[ (int) wc_get_page_id( $skip ) ] = true;
		}
	}
	$contact = function_exists( 'theme2exsel_contact_page_url' ) ? (string) theme2exsel_contact_page_url() : '';
	if ( '' !== $contact ) {
		$cid = url_to_postid( $contact );
		if ( $cid ) {
			$add( $about, $cid );
		}
	}
	$add( $about, (int) get_option( 'wp_page_for_privacy_policy' ) );
	$used[ (int) get_option( 'page_on_front' ) ]  = true;
	$used[ (int) get_option( 'page_for_posts' ) ] = true;
	$pages = get_pages(
		array(
			'parent'      => 0,
			'sort_column' => 'menu_order,post_title',
			'number'      => 40,
			'post_status' => 'publish',
		)
	);
	foreach ( (array) $pages as $page ) {
		if ( count( $about ) >= 20 ) {
			break;
		}
		$add( $about, $page->ID );
	}
	return array( $buying, $about );
}

/**
 * The whole llms.txt.
 *
 * @return string
 */
function theme2exsel_core_seo_llms_text() {
	$id    = theme2exsel_core_identity();
	$name  = theme2exsel_core_seo_md( $id['store_name'] );
	$intro = trim( (string) theme2exsel_core_get( 'seo', 'llms_intro', '' ) );
	$intro = theme2exsel_core_seo_md( '' !== $intro ? $intro : (string) get_bloginfo( 'description' ) );
	$lines = array( '# ' . ( '' !== $name ? $name : theme2exsel_core_seo_md( (string) wp_parse_url( home_url(), PHP_URL_HOST ) ) ), '' );
	if ( '' !== $intro ) {
		$lines[] = '> ' . $intro;
		$lines[] = '';
	}
	$facts = array();
	if ( '' !== $id['legal_name'] ) {
		$addr    = trim( implode( ', ', array_filter( array_map( 'trim', preg_split( '/\r\n|\r|\n/', $id['address'] ) ), 'strlen' ) ) );
		$company = $id['legal_name'] . ( '' !== $addr ? ', ' . $addr : '' ) . ( '' !== $id['country'] ? ', ' . $id['country'] : '' ) . '.';
		if ( '' !== $id['company_no'] ) {
			/* translators: %s: company registration number */
			$company .= ' ' . sprintf( __( 'Company number %s.', 'theme2exsel-core' ), $id['company_no'] );
		}
		/* translators: %s: legal name, address and company number */
		$facts[] = '- ' . sprintf( __( 'Seller: %s', 'theme2exsel-core' ), theme2exsel_core_seo_md( $company ) );
	}
	if ( '' !== $id['email'] ) {
		/* translators: %s: email address */
		$facts[] = '- ' . sprintf( __( 'Email: %s', 'theme2exsel-core' ), theme2exsel_core_seo_md( $id['email'] ) );
	}
	if ( '' !== $id['phone'] ) {
		/* translators: %s: phone number */
		$facts[] = '- ' . sprintf( __( 'Phone: %s', 'theme2exsel-core' ), theme2exsel_core_seo_md( $id['phone'] ) );
	}
	if ( $facts ) {
		$lines   = array_merge( $lines, array( __( 'Facts:', 'theme2exsel-core' ), '' ), $facts, array( '' ) );
	}
	list( $buying, $about ) = theme2exsel_core_seo_llms_pages();
	$departments            = theme2exsel_core_seo_llms_departments();
	foreach ( array(
		array( __( 'Buying', 'theme2exsel-core' ), $buying ),
		array( __( 'Departments', 'theme2exsel-core' ), $departments ),
		array( __( 'Company', 'theme2exsel-core' ), $about ),
	) as $section ) {
		if ( $section[1] ) {
			$lines = array_merge( $lines, array( '## ' . $section[0], '' ), $section[1], array( '' ) );
		}
	}
	$lines = (array) apply_filters( 'theme2exsel_core_llms_lines', $lines );
	return rtrim( implode( "\n", array_map( 'strval', $lines ) ) ) . "\n";
}

/* ------------------------------------------------------------------------------------------------
 * IndexNow
 * --------------------------------------------------------------------------------------------- */

/**
 * The IndexNow key (32 hex), created once and stored in t2xc_indexnow_key.
 *
 * @return string
 */
function theme2exsel_core_seo_indexnow_key() {
	$key = (string) get_option( 't2xc_indexnow_key', '' );
	if ( ! preg_match( '/^[a-f0-9]{32}$/', $key ) ) {
		$key = bin2hex( random_bytes( 16 ) );
		update_option( 't2xc_indexnow_key', $key, false );
	}
	return $key;
}

/**
 * URLs queued for IndexNow in this request, keyed by URL with their post ID.
 *
 * @param string|null $url     URL to add.
 * @param int         $post_id Its post ID.
 * @return array
 */
function theme2exsel_core_seo_indexnow_queue( $url = null, $post_id = 0 ) {
	static $queue = array();
	if ( null !== $url ) {
		$queue[ $url ] = (int) $post_id;
	}
	return $queue;
}

/**
 * Queue a published product URL, at most once a day per URL.
 *
 * @param int     $post_id Post ID.
 * @param WP_Post $post    Post.
 */
function theme2exsel_core_seo_indexnow_on_save( $post_id, $post ) {
	if ( ! $post instanceof WP_Post || 'product' !== $post->post_type || wp_is_post_revision( $post_id ) || wp_is_post_autosave( $post_id ) || 'publish' !== $post->post_status ) {
		return;
	}
	if ( 'production' !== wp_get_environment_type() || ! get_option( 'blog_public' ) || '' !== (string) $post->post_password || '' === (string) get_option( 'permalink_structure' ) ) {
		return; // The key file is served at /<key>.txt, which needs pretty permalinks.
	}
	// Only edits made in the admin, REST API, cron or WP-CLI. A visitor's checkout also saves products (stock), and the
	// send must never add time to a visitor's request. REST counts only for a signed-in editor (the Store API a visitor's
	// checkout uses is REST too).
	$editor = ( is_admin() && ! wp_doing_ajax() ) || ( defined( 'REST_REQUEST' ) && REST_REQUEST && current_user_can( 'edit_products' ) ) || wp_doing_cron() || ( defined( 'WP_CLI' ) && WP_CLI );
	if ( ! $editor ) {
		return;
	}
	if ( function_exists( 'pll_get_post_language' ) && function_exists( 'pll_default_language' ) ) {
		$lang = pll_get_post_language( $post_id );
		if ( $lang && pll_default_language() !== $lang ) {
			return;
		}
	}
	if ( get_transient( 't2xc_inx_' . $post_id ) ) {
		return;
	}
	theme2exsel_core_seo_indexnow_queue( (string) get_permalink( $post_id ), $post_id );
}

/**
 * Send everything queued at the end of the request, in batches of 10,000 (the IndexNow limit). Only admin, REST, cron
 * and CLI saves are queued, so the short blocking request costs no visitor time. A URL is marked as sent for a day only
 * when IndexNow accepted its batch, so a failed send is retried on the next save.
 */
function theme2exsel_core_seo_indexnow_flush() {
	$queue = theme2exsel_core_seo_indexnow_queue();
	if ( ! $queue ) {
		return;
	}
	$host = (string) wp_parse_url( home_url(), PHP_URL_HOST );
	$key  = theme2exsel_core_seo_indexnow_key();
	foreach ( array_chunk( $queue, 10000, true ) as $batch ) {
		$res  = wp_remote_post(
			THEME2EXSEL_CORE_SEO_INDEXNOW,
			array(
				'timeout' => 5,
				'headers' => array( 'Content-Type' => 'application/json; charset=utf-8' ),
				'body'    => wp_json_encode(
					array(
						'host'        => $host,
						'key'         => $key,
						'keyLocation' => home_url( '/' . $key . '.txt' ),
						'urlList'     => array_keys( $batch ),
					)
				),
			)
		);
		$code = is_wp_error( $res ) ? 0 : (int) wp_remote_retrieve_response_code( $res );
		if ( 200 === $code || 202 === $code ) {
			foreach ( $batch as $post_id ) {
				set_transient( 't2xc_inx_' . $post_id, 1, DAY_IN_SECONDS );
			}
		}
		update_option(
			't2xc_indexnow_last',
			array(
				'at'   => gmdate( 'c' ),
				'urls' => count( $batch ),
				'http' => $code,
			),
			false
		);
	}
}

/* ------------------------------------------------------------------------------------------------
 * Polylang: WooCommerce REST product lists default to the default language
 * --------------------------------------------------------------------------------------------- */

/**
 * WooCommerce REST product lists that do not name a language return only the default language, so stock, price and
 * import jobs that look products up by ID, SKU or page never see a translation as a second product. A request with
 * ?lang=<slug> (or lang=all) keeps Polylang's own behaviour.
 *
 * @param array           $args    WP_Query arguments built by WooCommerce.
 * @param WP_REST_Request $request The REST request.
 * @return array
 */
function theme2exsel_core_seo_pll_rest_default_lang( $args, $request ) {
	if ( ! function_exists( 'pll_default_language' ) || ! $request instanceof WP_REST_Request ) {
		return $args;
	}
	$asked = $request->get_param( 'lang' );
	if ( null !== $asked && '' !== $asked ) {
		if ( 'all' === $asked ) {
			$args['lang'] = '';
		}
		return $args;
	}
	$default = pll_default_language();
	if ( $default ) {
		$args['lang'] = $default;
	}
	return $args;
}

/* ------------------------------------------------------------------------------------------------
 * Hooks
 * --------------------------------------------------------------------------------------------- */

if ( theme2exsel_core_enabled( 'seo' ) ) {
	// Titles and descriptions inside SEO plugins.
	foreach ( array( 'wpseo_metadesc', 'wpseo_opengraph_desc', 'wpseo_twitter_description', 'rank_math/frontend/description' ) as $theme2exsel_core_hook ) {
		add_filter( $theme2exsel_core_hook, 'theme2exsel_core_seo_filter_desc', 20 );
	}
	foreach ( array( 'wpseo_title', 'wpseo_opengraph_title', 'wpseo_twitter_title', 'rank_math/frontend/title' ) as $theme2exsel_core_hook ) {
		add_filter( $theme2exsel_core_hook, 'theme2exsel_core_seo_filter_title', 20 );
	}
	unset( $theme2exsel_core_hook );

	// Robots meta.
	add_filter( 'wp_robots', 'theme2exsel_core_seo_wp_robots', 30 );
	add_filter( 'wpseo_robots', 'theme2exsel_core_seo_yoast_robots', 20 );
	add_filter( 'wpseo_robots_array', 'theme2exsel_core_seo_plugin_robots_array', 20 );
	add_filter( 'rank_math/frontend/robots', 'theme2exsel_core_seo_plugin_robots_array', 20 );

	// Sitemaps.
	add_filter( 'wpseo_exclude_from_sitemap_by_post_ids', 'theme2exsel_core_seo_yoast_sitemap_posts' );
	add_filter( 'wpseo_exclude_from_sitemap_by_term_ids', 'theme2exsel_core_seo_yoast_sitemap_terms' );
	add_filter( 'rank_math/sitemap/entry', 'theme2exsel_core_seo_rank_math_entry', 10, 3 );
	add_filter( 'wp_sitemaps_posts_query_args', 'theme2exsel_core_seo_core_sitemap', 10, 2 );

	// robots.txt: last, so the single group replaces the theme's per-crawler groups.
	add_filter( 'robots_txt', 'theme2exsel_core_seo_robots_txt', PHP_INT_MAX, 2 );

	// One graph: the theme's, enriched; the SEO plugin's own graph off while the theme's prints.
	add_action( 'wp', 'theme2exsel_core_seo_swap_graph' );
	add_filter(
		'wpseo_json_ld_output',
		static function ( $on ) {
			return theme2exsel_core_seo_theme_graph() ? false : $on;
		},
		20
	);
	add_filter(
		'rank_math/json_ld',
		static function ( $data ) {
			return theme2exsel_core_seo_theme_graph() ? array() : $data;
		},
		99
	);
	add_action( 'wp_footer', 'theme2exsel_core_seo_fallback_graph', 21 );

	// Site verification.
	add_action( 'wp_head', 'theme2exsel_core_seo_verify_tags', 1 );

	// llms.txt and the IndexNow key file.
	add_action( 'init', 'theme2exsel_core_seo_rewrites', 20 );
	add_filter( 'query_vars', 'theme2exsel_core_seo_query_vars' );
	add_action( 'parse_request', 'theme2exsel_core_seo_serve', 0 );

	// IndexNow pings (off by default).
	if ( theme2exsel_core_get( 'seo', 'indexnow', false ) ) {
		add_action(
			'init',
			static function () {
				theme2exsel_core_seo_indexnow_key(); // The key file must exist before the first ping.
			},
			21
		);
		add_action( 'save_post', 'theme2exsel_core_seo_indexnow_on_save', 99, 2 );
		add_action( 'shutdown', 'theme2exsel_core_seo_indexnow_flush' );
	}

	// Polylang only.
	add_action(
		'init',
		static function () {
			if ( function_exists( 'pll_default_language' ) ) {
				add_filter( 'woocommerce_rest_product_object_query', 'theme2exsel_core_seo_pll_rest_default_lang', 20, 2 );
			}
		},
		0
	);
}
