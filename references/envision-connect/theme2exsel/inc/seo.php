<?php
/**
 * Search, AI search and crawler surface: one JSON-LD @graph per page, canonical and
 * rel prev/next on paginated archives, meta description, noindex on the commerce pages and
 * on sort/filter/internal-search variants, and a robots.txt that names the AI search crawlers.
 *
 * Structured data never carries a rating, a review or (while prices are off) an offer. When a
 * dedicated SEO plugin is active the head tags step aside; the JSON-LD graph stays unless the
 * theme2exsel_output_jsonld filter returns false.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Is a dedicated SEO plugin handling titles, canonicals and descriptions?
 *
 * @return bool
 */
function theme2exsel_seo_plugin_active() {
	return defined( 'WPSEO_VERSION' ) || defined( 'RANK_MATH_VERSION' ) || defined( 'AIOSEO_VERSION' ) || defined( 'SEOPRESS_VERSION' ) || class_exists( 'The_SEO_Framework\Load' );
}

/**
 * Gated document title for metadata and JSON-LD.
 *
 * @return string
 */
function theme2exsel_document_title() {
	return theme2exsel_display_identity( wp_get_document_title(), theme2exsel_site_name() );
}

/**
 * Canonical URL of the current view (self-canonical on every archive page, never page 1).
 *
 * @return string
 */
function theme2exsel_canonical() {
	if ( is_singular() ) {
		return (string) wp_get_canonical_url();
	}
	if ( is_front_page() ) {
		return home_url( '/' );
	}
	if ( is_search() ) {
		return '';
	}
	$paged = max( 1, (int) get_query_var( 'paged' ) );
	return get_pagenum_link( $paged, false );
}

/**
 * Head tags for archives and the home page: canonical, prev/next, description, Open Graph.
 * (WordPress prints the canonical for singular views itself.)
 */
function theme2exsel_head_tags() {
	global $wp_query;
	if ( theme2exsel_seo_plugin_active() ) {
		return;
	}
	$desc = theme2exsel_meta_description();
	if ( '' !== $desc ) {
		echo '<meta name="description" content="' . esc_attr( $desc ) . '">' . "\n";
	}
	if ( ! is_singular() && ! is_search() && ! is_404() ) {
		$canonical = theme2exsel_canonical();
		if ( $canonical ) {
			echo '<link rel="canonical" href="' . esc_url( $canonical ) . '">' . "\n";
		}
	}
	if ( ( is_archive() || is_home() || is_search() ) && $wp_query->max_num_pages > 1 ) {
		$paged = max( 1, (int) get_query_var( 'paged' ) );
		if ( $paged > 1 ) {
			echo '<link rel="prev" href="' . esc_url( get_pagenum_link( $paged - 1 ) ) . '">' . "\n";
		}
		if ( $paged < (int) $wp_query->max_num_pages ) {
			echo '<link rel="next" href="' . esc_url( get_pagenum_link( $paged + 1 ) ) . '">' . "\n";
		}
	}
	$title = theme2exsel_document_title();
	$url   = is_singular() ? (string) wp_get_canonical_url() : theme2exsel_canonical();
	echo '<meta property="og:type" content="' . esc_attr( theme2exsel_wc_active() && is_product() ? 'product' : 'website' ) . '">' . "\n";
	echo '<meta property="og:title" content="' . esc_attr( $title ) . '">' . "\n";
	if ( $url ) {
		echo '<meta property="og:url" content="' . esc_url( $url ) . '">' . "\n";
	}
	if ( '' !== $desc ) {
		echo '<meta property="og:description" content="' . esc_attr( $desc ) . '">' . "\n";
	}
	echo '<meta property="og:site_name" content="' . esc_attr( theme2exsel_site_name() ) . '">' . "\n";
	echo '<meta property="og:locale" content="' . esc_attr( str_replace( '-', '_', get_bloginfo( 'language' ) ) ) . '">' . "\n";
	if ( is_singular() && has_post_thumbnail() ) {
		$img = wp_get_attachment_image_url( get_post_thumbnail_id(), 'full' );
		if ( $img ) {
			echo '<meta property="og:image" content="' . esc_url( $img ) . '">' . "\n";
		}
	}
	echo '<meta name="twitter:card" content="' . esc_attr( is_singular() && has_post_thumbnail() ? 'summary_large_image' : 'summary' ) . '">' . "\n";
}
add_action( 'wp_head', 'theme2exsel_head_tags', 5 );

/**
 * A factual meta description (at most 155 characters).
 *
 * @return string
 */
function theme2exsel_meta_description() {
	$text = '';
	if ( is_front_page() ) {
		$text = theme2exsel_dmcc_clean( get_bloginfo( 'description' ) );
	} elseif ( theme2exsel_wc_active() && is_product() ) {
		$product = wc_get_product( get_the_ID() );
		$text    = $product ? theme2exsel_dmcc_clean( $product->get_short_description() ) : '';
		if ( '' === $text && $product ) {
			/* translators: %s: product name */
			$text = sprintf( __( '%s: specifications, documents and trade terms. Pricing on enquiry.', 'theme2exsel' ), theme2exsel_product_title( $product ) );
		}
	} elseif ( is_category() || is_tag() || is_tax() ) {
		$term = get_queried_object();
		$text = $term ? theme2exsel_dmcc_clean( term_description( $term->term_id, $term->taxonomy ) ) : '';
		if ( '' === $text && $term ) {
			/* translators: 1: department, 2: site name */
			$text = sprintf( __( '%1$s at %2$s: browse by department or brand and build a quote list; we reply with trade pricing, availability and lead time.', 'theme2exsel' ), theme2exsel_term_label( $term, __( 'This department', 'theme2exsel' ) ), theme2exsel_site_name() );
		}
	} elseif ( is_singular() ) {
		$text = theme2exsel_dmcc_clean( get_the_excerpt() );
	}
	$text = theme2exsel_dmcc_clean( trim( preg_replace( '/\s+/', ' ', (string) $text ) ) );
	if ( strlen( $text ) > 155 ) {
		$text = rtrim( mb_substr( $text, 0, 152 ), " ,;:-" ) . '…';
	}
	return $text;
}

/**
 * Robots meta: noindex,follow on the basket, checkout and account pages, on internal search
 * results, and on sort / filter variants of a listing (R&D Q1 rec 5).
 *
 * @param array $robots Directives.
 * @return array
 */
function theme2exsel_wp_robots( $robots ) {
	$noindex = false;
	if ( is_page() && 'public_review_draft' === get_post_meta( get_queried_object_id(), '_exsel_legal_publication_status', true ) ) {
		$noindex = true;
	}
	if ( theme2exsel_wc_active() && ( is_cart() || is_checkout() || is_account_page() ) ) {
		$noindex = true;
	}
	if ( is_search() ) {
		$noindex = true;
	}
	foreach ( array_keys( $_GET ) as $key ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- keys only, read-only.
		$key = sanitize_key( $key );
		if ( 'orderby' === $key || 'min_price' === $key || 'max_price' === $key || 0 === strpos( $key, 'filter_' ) || 0 === strpos( $key, 'query_type_' ) ) {
			$noindex = true;
		}
	}
	if ( $noindex ) {
		unset( $robots['index'], $robots['max-image-preview'] );
		$robots['noindex'] = true;
		$robots['follow']  = true;
	} else {
		$robots['max-image-preview'] = 'large';
	}
	return $robots;
}
add_filter( 'wp_robots', 'theme2exsel_wp_robots', 20 );

/**
 * robots.txt (served by WordPress only when the web root has no physical robots.txt): the
 * search and AI search crawlers named and allowed, the commerce routes disallowed, the sitemap.
 *
 * @param string $output Default output.
 * @param bool   $public Site is public.
 * @return string
 */
function theme2exsel_robots_txt( $output, $public ) {
	if ( ! $public ) {
		return $output;
	}
	$lines = array( '', '# theme2exsel: search and AI search crawlers, allowed explicitly' );
	foreach ( array( 'Googlebot', 'Bingbot', 'OAI-SearchBot', 'PerplexityBot', 'ClaudeBot' ) as $bot ) {
		$lines[] = 'User-agent: ' . $bot;
		$lines[] = 'Allow: /';
		$lines[] = '';
	}
	$lines[] = 'User-agent: *';
	foreach ( array( 'cart', 'checkout', 'myaccount' ) as $page ) {
		$id = theme2exsel_wc_active() ? (int) wc_get_page_id( $page ) : 0;
		if ( $id > 0 ) {
			$path = wp_parse_url( get_permalink( $id ), PHP_URL_PATH );
			if ( $path ) {
				$lines[] = 'Disallow: ' . $path;
			}
		}
	}
	$lines[] = 'Disallow: /*?*orderby=';
	$lines[] = 'Disallow: /*?*filter_';
	$lines[] = '';
	$lines[] = 'Sitemap: ' . home_url( '/wp-sitemap.xml' );
	return rtrim( $output ) . "\n" . implode( "\n", $lines ) . "\n";
}
add_filter( 'robots_txt', 'theme2exsel_robots_txt', 20, 2 );

/**
 * Organization (with the returns-policy link) and WebSite (with SearchAction). areaServed and
 * applicableCountry are the locale's default destination (theme2exsel_offer_default_destination()).
 *
 * @return array[]
 */
function theme2exsel_ld_site() {
	$home = home_url( '/' );
	$dest = theme2exsel_offer_default_destination();
	$org  = array(
		'@type'      => 'Organization',
		'@id'        => $home . '#org',
		'name'       => theme2exsel_site_name(),
		'url'        => $home,
		'areaServed' => $dest,
	);
	if ( '' !== theme2exsel_enquiry_email() ) {
		$org['email'] = theme2exsel_enquiry_email();
	}
	$returns = theme2exsel_term( 3 );
	if ( $returns && $returns['url'] ) {
		$org['hasMerchantReturnPolicy'] = array(
			'@type'              => 'MerchantReturnPolicy',
			'applicableCountry'  => $dest,
			'merchantReturnLink' => $returns['url'],
		);
	}
	$site = array(
		'@type'           => 'WebSite',
		'@id'             => $home . '#site',
		'url'             => $home,
		'name'            => theme2exsel_site_name(),
		'inLanguage'      => get_bloginfo( 'language' ),
		'publisher'       => array( '@id' => $home . '#org' ),
		'potentialAction' => array(
			'@type'       => 'SearchAction',
			'target'      => array(
				'@type'       => 'EntryPoint',
				'urlTemplate' => $home . '?s={search_term_string}&post_type=product',
			),
			'query-input' => 'required name=search_term_string',
		),
	);
	return array( $org, $site );
}

/**
 * BreadcrumbList from the theme's breadcrumb trail.
 *
 * @param string $page_url Current URL (the last crumb's item).
 * @return array
 */
function theme2exsel_ld_breadcrumb( $page_url ) {
	$list  = array();
	$items = theme2exsel_breadcrumb_items();
	foreach ( $items as $i => $item ) {
		$entry = array(
			'@type'    => 'ListItem',
			'position' => $i + 1,
			'name'     => $item[0],
		);
		$url   = $item[1] ? $item[1] : ( count( $items ) - 1 === $i ? $page_url : '' );
		if ( $url ) {
			$entry['item'] = $url;
		}
		$list[] = $entry;
	}
	return array(
		'@type'           => 'BreadcrumbList',
		'@id'             => $page_url . '#crumbs',
		'itemListElement' => $list,
	);
}

/**
 * Product entity: identity, image, brand; an Offer only when prices are shown and the price is
 * real (never a placeholder); never a rating or a review.
 *
 * @param WC_Product $product Product.
 * @param bool       $full    Include description and offers (the product page itself).
 * @return array
 */
function theme2exsel_ld_product( $product, $full = false ) {
	$item = array(
		'@type' => 'Product',
		'name'  => theme2exsel_product_title( $product ),
		'url'   => $product->get_permalink(),
	);
	$img = $product->get_image_id() ? wp_get_attachment_image_url( $product->get_image_id(), 'full' ) : '';
	if ( $img ) {
		$item['image'] = $img;
	}
	if ( $product->get_sku() ) {
		$item['sku'] = $product->get_sku();
		$item['mpn'] = $product->get_sku();
	}
	$gtin = theme2exsel_product_gtin( $product );
	if ( $gtin && in_array( strlen( $gtin ), array( 8, 12, 13, 14 ), true ) ) {
		$item[ 'gtin' . strlen( $gtin ) ] = $gtin;
	}
	$brand = theme2exsel_product_brand( $product );
	if ( $brand ) {
		$item['brand'] = array( '@type' => 'Brand', 'name' => $brand );
	}
	if ( ! $full ) {
		return $item;
	}
	$item['@id'] = $product->get_permalink() . '#product';
	$desc        = theme2exsel_dmcc_clean( $product->get_short_description() );
	if ( $desc ) {
		$item['description'] = $desc;
	}
	// The enquiry funnel, machine-readable without implying a price (PDP non-negotiable).
	// The same human routes as the page's "Ask a question": the contact page, else the enquiry email.
	$contact = function_exists( 'theme2exsel_contact_page_url' ) ? theme2exsel_contact_page_url() : '';
	if ( '' === $contact && function_exists( 'theme2exsel_enquiry_email' ) && '' !== theme2exsel_enquiry_email() ) {
		$contact = 'mailto:' . theme2exsel_enquiry_email();
	}
	if ( '' !== $contact ) {
		$item['potentialAction'] = array(
			'@type'    => 'CommunicateAction',
			'name'     => __( 'Ask about this product', 'theme2exsel' ),
			'target'   => array( '@type' => 'EntryPoint', 'urlTemplate' => $contact ),
			'provider' => array( '@id' => home_url( '/' ) . '#org' ),
		);
	}
	if ( theme2exsel_show_prices() ) {
		// The locale's default-destination offer (strategy v2 sec 3.3), in its presentation:
		// the headline figure a no-cookie visitor sees, currency from the offer.
		$dest  = theme2exsel_offer_default_destination();
		$view  = theme2exsel_price_view( $product, 'listing', array( 'destination' => $dest ) );
		$head  = 'price' === $view['state'] ? ( 'all_inclusive' === $view['presentation'] ? $view['gross'] : $view['net'] ) : array( '0' );
		$price = (float) $head[0];
		if ( $price > 0 ) {
			$spec = array(
				'@type'         => 'UnitPriceSpecification',
				'price'         => $head[0],
				'priceCurrency' => $view['currency'],
			);
			if ( ! $view['reverse_charge'] ) {
				$spec['valueAddedTaxIncluded'] = 'all_inclusive' === $view['presentation'];
			}
			$item['offers'] = array(
				'@type'              => 'Offer',
				'price'              => $head[0],
				'priceCurrency'      => $view['currency'],
				'priceSpecification' => $spec,
				'areaServed'         => $dest,
				'availability'       => $product->is_in_stock() ? 'https://schema.org/InStock' : 'https://schema.org/OutOfStock',
				'url'                => $product->get_permalink(),
				'seller'             => array( '@id' => home_url( '/' ) . '#org' ),
			);
		}
	}
	return $item;
}

/**
 * Current page URL for the graph.
 *
 * @return string
 */
function theme2exsel_ld_page_url() {
	if ( is_search() ) {
		return theme2exsel_product_search_url( get_search_query( false ) );
	}
	$url = theme2exsel_canonical();
	return $url ? $url : home_url( '/' );
}

/**
 * The JSON-LD @graph for the current page, printed at the end of the body (crawlers read it
 * anywhere; it stays out of the critical path).
 */
function theme2exsel_jsonld() {
	global $wp_query;
	if ( ! apply_filters( 'theme2exsel_output_jsonld', true ) || is_404() ) {
		return;
	}
	$graph = theme2exsel_ld_site();
	$url   = theme2exsel_ld_page_url();
	$wc    = theme2exsel_wc_active();
	if ( ! is_front_page() ) {
		$graph[] = theme2exsel_ld_breadcrumb( $url );
	}
	$listing = is_search() || ( $wc && ( is_shop() || is_product_taxonomy() ) );
	if ( $listing ) {
		$paged    = max( 1, (int) get_query_var( 'paged' ) );
		$per_page = max( 1, (int) $wp_query->get( 'posts_per_page' ) );
		$elements = array();
		foreach ( (array) $wp_query->posts as $i => $post ) {
			$product = $wc ? wc_get_product( $post ) : null;
			if ( $product && ! theme2exsel_product_title_ok( $product ) ) {
				continue;                             // hidden from listings: not in the ItemList either
			}
			$entry   = array(
				'@type'    => 'ListItem',
				'position' => ( $paged - 1 ) * $per_page + $i + 1,
			);
			if ( $product ) {
				$entry['item'] = theme2exsel_ld_product( $product );
			} else {
				$entry['url'] = get_permalink( $post );
			}
			$elements[] = $entry;
		}
		$graph[] = array(
			'@type'      => is_search() ? 'SearchResultsPage' : 'CollectionPage',
			'@id'        => $url . '#webpage',
			'url'        => $url,
			'name'       => theme2exsel_document_title(),
			'isPartOf'   => array( '@id' => home_url( '/' ) . '#site' ),
			'breadcrumb' => array( '@id' => $url . '#crumbs' ),
			'inLanguage' => get_bloginfo( 'language' ),
			'mainEntity' => array(
				'@type'           => 'ItemList',
				'numberOfItems'   => (int) $wp_query->found_posts,
				'itemListElement' => $elements,
			),
		);
	} elseif ( $wc && is_product() ) {
		$product = wc_get_product( get_the_ID() );
		if ( $product ) {
			$graph[] = theme2exsel_ld_product( $product, true );
		}
		$graph[] = array(
			'@type'      => 'WebPage',
			'@id'        => $url . '#webpage',
			'url'        => $url,
			'name'       => theme2exsel_document_title(),
			'isPartOf'   => array( '@id' => home_url( '/' ) . '#site' ),
			'breadcrumb' => array( '@id' => $url . '#crumbs' ),
			'mainEntity' => array( '@id' => $url . '#product' ),
		);
	} else {
		$page = array(
			'@type'      => 'WebPage',
			'@id'        => $url . '#webpage',
			'url'        => $url,
			'name'       => theme2exsel_document_title(),
			'isPartOf'   => array( '@id' => home_url( '/' ) . '#site' ),
			'inLanguage' => get_bloginfo( 'language' ),
		);
		if ( ! is_front_page() ) {
			$page['breadcrumb'] = array( '@id' => $url . '#crumbs' );
		}
		$graph[] = $page;
	}
	$ld = array(
		'@context' => 'https://schema.org',
		'@graph'   => $graph,
	);
	echo '<script type="application/ld+json">' . wp_json_encode( $ld, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP ) . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- JSON with JSON_HEX_TAG.
}
add_action( 'wp_footer', 'theme2exsel_jsonld', 20 );
