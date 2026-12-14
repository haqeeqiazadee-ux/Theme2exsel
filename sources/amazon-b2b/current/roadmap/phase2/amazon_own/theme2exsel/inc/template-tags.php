<?php
/**
 * Template tags: the header belt, department strip, breadcrumb, listing row card, strip,
 * pager, infinite-scroll controls, footer bands and provenance line.
 *
 * Markup is the certified theme2exsel anatomy (build_pdp_v2.site_header_html /
 * site_footer_html, catalogue_shell.row_html / strip_html / pager_html / scroll_html) fed
 * from WordPress and WooCommerce data. Functions named *_html return escaped markup.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * An inline SVG icon (our own paths).
 *
 * @param string $name  Icon.
 * @param string $class Class.
 * @return string
 */
function theme2exsel_icon( $name, $class = 'hd__ico' ) {
	$icons = array(
		'pin'    => '<path d="M12 21s-6-5.6-6-11a6 6 0 0 1 12 0c0 5.4-6 11-6 11z"/><circle cx="12" cy="10" r="2.2"/>',
		'search' => '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
		'user'   => '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.2-4 4.3-6 8-6s6.8 2 8 6"/>',
		'list'   => '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4.5h6M9 10h6M9 14h6M9 18h3"/>',
		'cart'   => '<path d="M3 4h2.5l2.2 10.5h10.6L20.5 7H7"/><circle cx="9.5" cy="19" r="1.5"/><circle cx="17" cy="19" r="1.5"/>',
		'menu'   => '<path d="M4 7h16M4 12h16M4 17h16"/>',
		'chev'   => '<path d="M9 5l7 7-7 7"/>',
		'pause'  => '<path d="M9 5v14M15 5v14"/>',
		'play'   => '<path d="M8 5l11 7-11 7z"/>',
		'help'   => '<path d="M4 5h16v11H9l-5 4z"/><path d="M9 9.5h6M9 12.5h4"/>',
	);
	$paths = isset( $icons[ $name ] ) ? $icons[ $name ] : '';
	return '<svg class="' . esc_attr( $class ) . '" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' . $paths . '</svg>';
}

/**
 * The text wordmark: the site's host split at its first dot ("example<span>.com</span>"),
 * or the site name. No logo image, no third-party mark.
 *
 * @return string Escaped HTML.
 */
function theme2exsel_wordmark_html() {
	$logo_id = (int) get_theme_mod( 'custom_logo', 0 );
	if ( $logo_id > 0 ) {
		$logo = wp_get_attachment_image( $logo_id, 'full', false, array( 'class' => 't2x-custom-logo', 'alt' => theme2exsel_site_name() ) );
		if ( $logo ) {
			return $logo;
		}
	}
	$host = (string) wp_parse_url( home_url(), PHP_URL_HOST );
	$host = preg_replace( '/^www\./', '', $host );
	if ( $host && false !== strpos( $host, '.' ) && ! filter_var( $host, FILTER_VALIDATE_IP ) ) {
		$dot = strpos( $host, '.' );
		return esc_html( substr( $host, 0, $dot ) ) . '<span>' . esc_html( substr( $host, $dot ) ) . '</span>';
	}
	return esc_html( theme2exsel_site_name() );
}

/**
 * Store routes with WordPress fallbacks.
 *
 * @param string $which shop|account|cart|checkout|orders|terms|privacy|returns|about|contact|dropship.
 * @return string URL or ''.
 */
function theme2exsel_route( $which ) {
	$wc = theme2exsel_wc_active();
	switch ( $which ) {
		case 'shop':
			return $wc ? wc_get_page_permalink( 'shop' ) : home_url( '/' );
		case 'account':
			return $wc ? wc_get_page_permalink( 'myaccount' ) : wp_login_url();
		case 'cart':
			return $wc ? wc_get_cart_url() : '';
		case 'checkout':
			return $wc ? wc_get_checkout_url() : '';
		case 'orders':
			return $wc ? wc_get_account_endpoint_url( 'orders' ) : '';
		case 'terms':
			$id = $wc ? (int) wc_terms_and_conditions_page_id() : 0;
			if ( $id ) {
				return theme2exsel_localized_page_url( $id );
			}
			return theme2exsel_page_url( array( 'terms-and-conditions', 'terms' ) );
		case 'privacy':
			$id = (int) get_option( 'wp_page_for_privacy_policy' );
			return $id ? theme2exsel_localized_page_url( $id ) : '';
		case 'cookies':
			return theme2exsel_page_url( array( 'cookies-policy', 'cookie-policy', 'cookies' ) );
		case 'returns':
			return theme2exsel_page_url( array( 'refund-and-returns-policy', 'refund_returns', 'returns' ) );
		case 'about':
			return theme2exsel_page_url( array( 'about-us', 'about' ) );
		case 'contact':
			return theme2exsel_page_url( array( 'contact-us', 'contact' ) );
		case 'dropship':
			return theme2exsel_page_url( array( 'dropshipping' ) );
	}
	return '';
}

/**
 * Link to a published translation of a source page in the current language.
 * Missing translations have no link: a locale footer must not silently send
 * visitors to the English legal text.
 *
 * @param int $source_id Source page ID.
 * @return string
 */
function theme2exsel_localized_page_url( $source_id ) {
	$id = (int) $source_id;
	if ( ! $id ) {
		return '';
	}
	if ( function_exists( 'pll_current_language' ) && function_exists( 'pll_get_post' ) ) {
		$language = pll_current_language( 'slug' );
		$id = $language ? (int) pll_get_post( $id, $language ) : 0;
	}
	$page = $id ? get_post( $id ) : null;
	// A policy page the owner has flagged (Customizer → Trade terms → "Do not link policy pages containing")
	// is never advertised by the theme.
	if ( ! $page || 'page' !== $page->post_type || 'publish' !== $page->post_status ) {
		return '';
	}
	$body = isset( $page->post_content ) ? (string) $page->post_content : '';
	foreach ( array_filter( array_map( 'trim', explode( ',', (string) get_theme_mod( 't2x_policy_block_words', '' ) ) ) ) as $word ) {
		if ( false !== stripos( $body, $word ) ) {
			return '';
		}
	}
	return get_permalink( $id );
}

/**
 * URL of the first published page that exists at one of these paths.
 *
 * @param string[] $paths Page paths.
 * @return string
 */
function theme2exsel_page_url( $paths ) {
	foreach ( (array) $paths as $path ) {
		$page = get_page_by_path( $path );
		if ( $page && 'publish' === $page->post_status ) {
			$url = theme2exsel_localized_page_url( $page->ID );
			if ( $url ) {
				return $url;
			}
		}
	}
	return '';
}

/** Published, explicitly labelled legal review pages for this installation. */
function theme2exsel_public_legal_reviews() {
	$source_ids = get_option( 't2x_legal_review_pages', array() );
	if ( ! is_array( $source_ids ) || ! function_exists( 'pll_current_language' ) || ! function_exists( 'pll_get_post' ) ) {
		return array();
	}
	$language = pll_current_language( 'slug' );
	$pages = array();
	foreach ( $source_ids as $key => $source_id ) {
		$id = (int) pll_get_post( (int) $source_id, $language );
		$post = $id ? get_post( $id ) : null;
		if ( $post && 'page' === $post->post_type && 'publish' === $post->post_status
			&& 'public_review_draft' === get_post_meta( $id, '_exsel_legal_publication_status', true ) ) {
			$pages[ $key ] = $post;
		}
	}
	return $pages;
}

/** Show the relevant, language-matched public review drafts beside a buying task. */
function theme2exsel_context_legal_links( $keys ) {
	$reviews = theme2exsel_public_legal_reviews();
	$links = array();
	foreach ( array_unique( (array) $keys ) as $key ) {
		if ( ! isset( $reviews[ $key ] ) ) {
			continue;
		}
		$post = $reviews[ $key ];
		$links[] = '<li><a href="' . esc_url( get_permalink( $post ) ) . '">' . esc_html( get_the_title( $post ) ) . '</a></li>';
	}
	if ( ! $links ) {
		return;
	}
	echo '<nav class="legal-context" aria-labelledby="legal-context-h"><h2 id="legal-context-h">' . esc_html__( 'Legal information', 'theme2exsel' ) . '</h2><ul>' . implode( '', $links ) . '</ul></nav>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- each URL and title is escaped above.
}

/**
 * The header: belt (wordmark, deliver-to, department search, account, orders, quote list,
 * basket) and the department strip; on a product page, the light "In this department" row.
 */
function theme2exsel_header() {
	$acct  = theme2exsel_route( 'account' );
	$cart  = theme2exsel_route( 'cart' );
	$language = function_exists( 'pll_current_language' ) ? pll_current_language( 'slug' ) : 'en';
	$destination = ( 'en' !== $language && function_exists( 'theme2exsel_default_destination' ) ) ? theme2exsel_default_destination() : 'GB';
	$wc_instance = theme2exsel_wc_active() ? WC() : null;
	$countries = $wc_instance && isset( $wc_instance->countries ) && $wc_instance->countries ? $wc_instance->countries->get_countries() : array();
	$destination_label = ( 'en' !== $language && isset( $countries[ $destination ] ) ) ? $countries[ $destination ] : (string) theme2exsel_opt( 't2x_deliver_to' );
	$hello = is_user_logged_in()
		/* translators: %s: customer's display name */
		? sprintf( __( 'Hello, %s', 'theme2exsel' ), wp_get_current_user()->display_name )
		: __( 'Hello, sign in', 'theme2exsel' );
	?>
<header class="hd" id="top" role="banner">
	<div class="wrap hd__belt">
		<a class="hd__logo" href="<?php echo esc_url( function_exists( 'pll_home_url' ) ? pll_home_url( pll_current_language( 'slug' ) ) : home_url( '/' ) ); ?>"><?php echo theme2exsel_wordmark_html(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></a>
		<p class="hd__loc"><?php echo theme2exsel_icon( 'pin', 'hd__pin' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG. ?><?php if ( 'en' === $language ) : ?><span><small><?php esc_html_e( 'Delivers across the whole', 'theme2exsel' ); ?></small><b><?php echo esc_html( theme2exsel_delivery_region() ); ?></b></span><?php else : ?><span><small><?php esc_html_e( 'Deliver to', 'theme2exsel' ); ?></small><b><?php echo esc_html( $destination_label ); ?></b></span><?php endif; ?></p>
		<?php get_template_part( 'searchform' ); ?>
		<a class="hd__act hd__act--acct" href="<?php echo esc_url( $acct ); ?>"><?php echo theme2exsel_icon( 'user' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG. ?><span class="hd__txt"><small><?php echo esc_html( $hello ); ?></small><b><?php esc_html_e( 'Account & Lists', 'theme2exsel' ); ?></b></span></a>
		<a class="hd__act hd__act--orders" href="<?php echo esc_url( theme2exsel_route( 'orders' ) ? theme2exsel_route( 'orders' ) : $acct ); ?>"><span class="hd__txt"><small><?php esc_html_e( 'Returns', 'theme2exsel' ); ?></small><b><?php esc_html_e( '& Orders', 'theme2exsel' ); ?></b></span></a>
		<button type="button" class="hd__act hd__act--quote" id="quote-open" aria-haspopup="dialog" aria-controls="quote-panel"><?php echo theme2exsel_icon( 'list' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG. ?><span class="hd__txt"><small><?php esc_html_e( 'Your', 'theme2exsel' ); ?></small><b><span class="hd__lbl"><?php esc_html_e( 'Quote list', 'theme2exsel' ); ?></span> <span id="quote-count" aria-live="polite"></span></b></span></button>
		<?php if ( $cart ) : ?>
		<a class="hd__act hd__act--cart" href="<?php echo esc_url( $cart ); ?>"><?php echo theme2exsel_icon( 'cart' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG. ?><span class="hd__txt"><b><span class="hd__lbl"><?php esc_html_e( 'Basket', 'theme2exsel' ); ?></span> <span class="hd__count" data-cart-count aria-live="polite"></span></b></span></a>
		<?php endif; ?>
	</div>
	<nav class="hd__nav" aria-label="<?php esc_attr_e( 'Departments', 'theme2exsel' ); ?>"><div class="wrap hd__nav-inner"><?php echo theme2exsel_department_strip_html(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></div></nav>
	<?php if ( get_header_image() ) : ?>
		<img class="hd__custom-image" src="<?php echo esc_url( get_header_image() ); ?>" alt="" width="1400" height="180" loading="eager">
	<?php endif; ?>
</header>
	<?php
	if ( 'pdp' === theme2exsel_page_kind() ) {
		echo theme2exsel_subnav_html(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
	}
}

/**
 * The top-level department the current view sits in (term id, 0 = none).
 *
 * @return int
 */
function theme2exsel_current_department() {
	$term = null;
	if ( theme2exsel_wc_active() && is_product_category() ) {
		$term = get_queried_object();
	} elseif ( theme2exsel_wc_active() && is_product() ) {
		$terms = get_the_terms( get_the_ID(), 'product_cat' );
		$term  = ( $terms && ! is_wp_error( $terms ) ) ? $terms[0] : null;
	}
	if ( ! $term || empty( $term->term_id ) ) {
		return 0;
	}
	$ancestors = get_ancestors( $term->term_id, 'product_cat', 'taxonomy' );
	return $ancestors ? (int) end( $ancestors ) : (int) $term->term_id;
}

/**
 * The department strip: the "primary" menu when one is assigned, else "All", the store's
 * seven largest departments and "Trade account".
 *
 * @return string Escaped HTML.
 */
function theme2exsel_department_strip_html() {
	$out   = '<a class="hd__all" href="' . esc_url( theme2exsel_route( 'shop' ) ) . '">' . theme2exsel_icon( 'menu' ) . '<b>' . esc_html__( 'All', 'theme2exsel' ) . '</b></a>';
	$items = array();
	if ( function_exists( 'pll_current_language' ) && 'en' !== pll_current_language( 'slug' ) ) {
		$items = array(
			array( 'name' => __( 'Find a product', 'theme2exsel' ), 'url' => theme2exsel_route( 'shop' ), 'id' => 0 ),
			array( 'name' => __( 'How trade buying works', 'theme2exsel' ), 'url' => theme2exsel_route( 'dropship' ), 'id' => 0 ),
			array( 'name' => __( 'About us', 'theme2exsel' ), 'url' => theme2exsel_route( 'about' ), 'id' => 0 ),
			array( 'name' => __( 'Contact us', 'theme2exsel' ), 'url' => theme2exsel_route( 'contact' ), 'id' => 0 ),
		);
		foreach ( $items as $item ) {
			if ( $item['url'] ) {
				$out .= '<a href="' . esc_url( $item['url'] ) . '">' . esc_html( $item['name'] ) . '</a>';
			}
		}
		return $out . '<a class="hd__trade" href="' . esc_url( theme2exsel_route( 'account' ) ) . '">' . esc_html__( 'Trade account', 'theme2exsel' ) . '</a>';
	}
	$locs  = get_nav_menu_locations();
	if ( ! empty( $locs['primary'] ) ) {
		foreach ( (array) wp_get_nav_menu_items( $locs['primary'] ) as $item ) {
			if ( empty( $item->menu_item_parent ) && theme2exsel_identity_ok( $item->title ) ) {
				$items[] = array( 'name' => $item->title, 'url' => $item->url, 'id' => ( 'product_cat' === $item->object ) ? (int) $item->object_id : 0 );
			}
		}
	} else {
		foreach ( theme2exsel_top_departments( 7 ) as $d ) {
			$items[] = array( 'name' => $d['name'], 'url' => $d['url'], 'id' => $d['id'] );
		}
	}
	$current = theme2exsel_current_department();
	foreach ( $items as $item ) {
		$cur  = ( $current && $item['id'] === $current ) ? ' aria-current="page"' : '';
		$out .= '<a href="' . esc_url( $item['url'] ) . '"' . $cur . '>' . esc_html( wp_strip_all_tags( $item['name'] ) ) . '</a>';
	}
	$brands_url = theme2exsel_brands_index_url();
	if ( $brands_url ) {
		$out .= '<a href="' . esc_url( $brands_url ) . '"' . ( is_page( 'brands' ) ? ' aria-current="page"' : '' ) . '>' . esc_html__( 'Brands', 'theme2exsel' ) . '</a>';
	}
	$out .= '<a class="hd__trade" href="' . esc_url( theme2exsel_route( 'account' ) ) . '">' . esc_html__( 'Trade account', 'theme2exsel' ) . '</a>';
	return $out;
}

/**
 * The A-Z brands page (a published page with the slug "brands"), '' when there is none.
 *
 * @return string
 */
function theme2exsel_brands_index_url() {
	static $url = null;
	if ( null === $url ) {
		$page = get_page_by_path( 'brands' );
		$url  = ( $page && 'publish' === $page->post_status ) ? (string) get_permalink( $page ) : '';
	}
	return $url;
}

/**
 * Product page: the light "In this department" row (the product's department's own children).
 *
 * @return string Escaped HTML ('' when the department has no children).
 */
function theme2exsel_subnav_html() {
	$dept = theme2exsel_current_department();
	if ( ! $dept ) {
		return '';
	}
	$links = '';
	foreach ( theme2exsel_child_departments( $dept, 10 ) as $child ) {
		$link = get_term_link( $child );
		if ( ! is_wp_error( $link ) ) {
			$links .= '<a href="' . esc_url( $link ) . '">' . esc_html( html_entity_decode( $child->name, ENT_QUOTES, 'UTF-8' ) ) . '</a>';
		}
	}
	if ( '' === $links ) {
		return '';
	}
	return '<nav class="subnav" aria-label="' . esc_attr__( 'In this department', 'theme2exsel' ) . '"><div class="wrap subnav__in"><span class="subnav__lbl" aria-hidden="true">'
		. esc_html__( 'In this department', 'theme2exsel' ) . '</span>' . $links . '</div></nav>';
}

/**
 * Breadcrumb trail for the current view: [ [name, url], ... ], the last one current.
 *
 * @return array[]
 */
function theme2exsel_breadcrumb_items() {
	$items = array( array( __( 'Home', 'theme2exsel' ), function_exists( 'pll_home_url' ) ? pll_home_url( pll_current_language( 'slug' ) ) : home_url( '/' ) ) );
	$wc    = theme2exsel_wc_active();
	if ( is_front_page() ) {
		return $items;
	}
	if ( is_search() ) {
		/* translators: %s: search query */
		$items[] = array( sprintf( __( 'Results for “%s”', 'theme2exsel' ), theme2exsel_dmcc_clean( get_search_query( false ) ) ), '' );
		return $items;
	}
	if ( $wc && ( is_product_category() || is_product_tag() || is_tax() ) ) {
		$term = get_queried_object();
		if ( $term && ! empty( $term->term_id ) ) {
			foreach ( array_reverse( get_ancestors( $term->term_id, $term->taxonomy, 'taxonomy' ) ) as $aid ) {
				$a    = get_term( $aid, $term->taxonomy );
				$link = ( $a && ! is_wp_error( $a ) ) ? get_term_link( $a ) : '';
				if ( $a && ! is_wp_error( $a ) && ! is_wp_error( $link ) && '' !== theme2exsel_term_label( $a ) ) {
					$items[] = array( theme2exsel_term_label( $a ), $link );
				}
			}
			$items[] = array( theme2exsel_term_label( $term, __( 'This department', 'theme2exsel' ) ), '' );
		}
		return $items;
	}
	if ( $wc && is_shop() ) {
		$items[] = array( __( 'All departments', 'theme2exsel' ), '' );
		return $items;
	}
	if ( $wc && is_product() ) {
		$terms = wc_get_product_terms( get_the_ID(), 'product_cat', array( 'orderby' => 'parent', 'order' => 'DESC' ) );
		if ( $terms ) {
			$main = $terms[0];
			foreach ( array_reverse( get_ancestors( $main->term_id, 'product_cat', 'taxonomy' ) ) as $aid ) {
				$a    = get_term( $aid, 'product_cat' );
				$link = ( $a && ! is_wp_error( $a ) ) ? get_term_link( $a ) : '';
				if ( $a && ! is_wp_error( $a ) && ! is_wp_error( $link ) && '' !== theme2exsel_term_label( $a ) ) {
					$items[] = array( theme2exsel_term_label( $a ), $link );
				}
			}
			$link = get_term_link( $main );
			if ( ! is_wp_error( $link ) && '' !== theme2exsel_term_label( $main ) ) {
				$items[] = array( theme2exsel_term_label( $main ), $link );
			}
		}
		$current = wc_get_product( get_the_ID() );
		$items[] = array( $current ? theme2exsel_product_title( $current ) : theme2exsel_display_identity( get_the_title(), __( 'Product', 'theme2exsel' ) ), '' );
		return $items;
	}
	if ( is_singular() ) {
		$review = 'public_review_draft' === get_post_meta( get_queried_object_id(), '_exsel_legal_publication_status', true );
		$items[] = array( $review ? get_the_title() : theme2exsel_display_identity( get_the_title(), __( 'Page', 'theme2exsel' ) ), '' );
		return $items;
	}
	if ( is_404() ) {
		$items[] = array( __( 'Page not found', 'theme2exsel' ), '' );
		return $items;
	}
	$items[] = array( theme2exsel_display_identity( get_the_archive_title(), __( 'Archive', 'theme2exsel' ) ), '' );
	return $items;
}

/**
 * Print the breadcrumb.
 */
function theme2exsel_breadcrumb() {
	$items = theme2exsel_breadcrumb_items();
	$parts = array();
	$last  = count( $items ) - 1;
	foreach ( $items as $i => $item ) {
		if ( $i === $last ) {
			$parts[] = '<span aria-current="page">' . esc_html( $item[0] ) . '</span>';
		} elseif ( $item[1] ) {
			$parts[] = '<a href="' . esc_url( $item[1] ) . '">' . esc_html( $item[0] ) . '</a>';
		} else {
			$parts[] = '<span>' . esc_html( $item[0] ) . '</span>';
		}
	}
	echo '<nav class="crumb" id="crumb" aria-label="' . esc_attr__( 'Breadcrumb', 'theme2exsel' ) . '">' . implode( ' <span aria-hidden="true">&rsaquo;</span> ', $parts ) . '</nav>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- parts escaped above.
}

/**
 * A responsive product / term image.
 *
 * @param int    $attachment_id Attachment.
 * @param string $size          Registered size.
 * @param string $sizes         Sizes attribute.
 * @param bool|string $eager      true: the LCP image (no lazy, high priority); 'eager': above the fold (no lazy); false: lazy.
 * @param string $alt           Alt text.
 * @return string
 */
function theme2exsel_image_html( $attachment_id, $size, $sizes, $eager = false, $alt = '' ) {
	if ( ! $attachment_id ) {
		return '';
	}
	$attr = array(
		'sizes'    => $sizes,
		'alt'      => $alt,
		'decoding' => 'async',
		'loading'  => $eager ? false : 'lazy',
	);
	if ( true === $eager ) {
		$attr['fetchpriority'] = 'high';
	}
	return (string) wp_get_attachment_image( (int) $attachment_id, $size, false, $attr );
}

/**
 * Which department icon a product without a photo gets: storage, memory, server, network, computer, else a plain box.
 *
 * @param WC_Product $product Product.
 * @return string Symbol id in assets/img/no-image.svg.
 */
function theme2exsel_noimage_kind( $product ) {
	$words = '';
	$terms = $product ? get_the_terms( $product->get_id(), 'product_cat' ) : array();
	foreach ( is_array( $terms ) ? $terms : array() as $t ) {
		$words .= ' ' . $t->slug . ' ' . $t->name;
		foreach ( get_ancestors( (int) $t->term_id, 'product_cat', 'taxonomy' ) as $a ) {
			$p      = get_term( (int) $a, 'product_cat' );
			$words .= $p && ! is_wp_error( $p ) ? ' ' . $p->slug . ' ' . $p->name : '';
		}
	}
	// Whole words only (slugs are hyphenated, names have punctuation): 'antennas' must not match 'nas'.
	$words = ' ' . trim( preg_replace( '/[^a-z0-9]+/', ' ', strtolower( $words ) ) ) . ' ';
	foreach ( array( 'storage' => '/ (storage|ssds?|hdds?|hard drives?|disks?|nas) /', 'memory' => '/ (memory|ram|dimms?|sodimms?) /', 'server' => '/ servers? /', 'network' => '/ (network|networking|switch|switches|routers?|wireless|wifi|wi fi) /', 'computer' => '/ (computers?|laptops?|desktops?|monitors?|displays?|workstations?) /' ) as $kind => $re ) {
		if ( preg_match( $re, $words ) ) {
			return $kind;
		}
	}
	return 'generic';
}

/**
 * The tile shown where a product has no photo yet: the department icon and "Image not available yet". It reuses one
 * sprite (no per-product files), fills the same box a photo fills, and is never offered as the product's image in
 * structured data (theme2exsel_ld_product reads the real attachment only).
 *
 * @param WC_Product $product Product (for the department icon and the label).
 * @param string     $name    Product name for the accessible label.
 * @return string Escaped HTML.
 */
function theme2exsel_noimage_html( $product, $name = '' ) {
	static $styled = false;
	$style = '';
	if ( ! $styled ) {
		$styled = true;
		$style  = '<style id="t2x-noimg-css">.t2x-noimg{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;box-sizing:border-box;width:100%;aspect-ratio:1/1;color:#565959;background:#f7f8f8;text-align:center;font-size:12px;line-height:1.3;padding:8%}'
			. '.t2x-noimg svg{width:42%;max-width:72px;height:auto;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}'
			. '.cv2-res__img .t2x-noimg,.cv2-card__img .t2x-noimg{width:86%;height:86%;aspect-ratio:auto}'
			. '.gal__stage .t2x-noimg{height:100%;aspect-ratio:auto}.single-product .gal.gal--none,.single-product .pdp--v2 .gal.gal--none{display:block}.gal--none .gal__stage{cursor:default}</style>';
	}
	$file = get_template_directory() . '/assets/img/no-image.svg';
	$ver  = file_exists( $file ) ? (string) filemtime( $file ) : '1';
	$href = get_template_directory_uri() . '/assets/img/no-image.svg?ver=' . $ver . '#' . theme2exsel_noimage_kind( $product );
	/* translators: %s: product name */
	$label = '' !== $name ? sprintf( __( '%s: image not available yet', 'theme2exsel' ), $name ) : __( 'Image not available yet', 'theme2exsel' );
	return $style . '<span class="t2x-noimg" role="img" aria-label="' . esc_attr( $label ) . '"><svg viewBox="0 0 48 48" aria-hidden="true" focusable="false"><use data-href="' . esc_url( $href ) . '"/></svg><span aria-hidden="true">' . esc_html__( 'Image not available yet', 'theme2exsel' ) . '</span></span>';
}

/**
 * Lazy sprite loader for the "Image not available yet" tiles: a tile gets its sprite reference only when it is near the
 * viewport. Printed once in the footer of shop, category, product and search pages, and watches for tiles that live
 * filtering or load-more insert later (inline scripts inside inserted HTML do not run, so this cannot live in the tile).
 */
function theme2exsel_noimage_loader() {
	if ( ! ( ( function_exists( 'is_woocommerce' ) && is_woocommerce() ) || is_search() || is_page() ) ) {
		return;
	}
	echo '<script id="t2x-noimg-js">(function(){var o=null,io="IntersectionObserver" in window;function a(t){var u=t.querySelector("use[data-href]");if(u){u.setAttribute("href",u.getAttribute("data-href"));u.removeAttribute("data-href")}}'
		. 'function w(t){if(!io){a(t);return}if(!o){o=new IntersectionObserver(function(e){e.forEach(function(x){if(x.isIntersecting){a(x.target);o.unobserve(x.target)}})},{rootMargin:"200px"})}o.observe(t)}'
		. 'function s(n){if(n.nodeType!==1)return;if(n.classList.contains("t2x-noimg")){w(n)}else if(n.querySelectorAll){var l=n.querySelectorAll(".t2x-noimg"),i;for(i=0;i<l.length;i++)w(l[i])}}'
		. 's(document.body);if("MutationObserver" in window){new MutationObserver(function(m){m.forEach(function(r){for(var i=0;i<r.addedNodes.length;i++)s(r.addedNodes[i])})}).observe(document.body,{childList:true,subtree:true})}})();</script>' . "\n";
}
add_action( 'wp_footer', 'theme2exsel_noimage_loader', 30 );

/**
 * A product's listing image, or the "not available yet" tile when it has no photo.
 *
 * @param WC_Product $product Product.
 * @param string     $size    Image size.
 * @param string     $sizes   sizes attribute.
 * @param bool       $eager   First image (LCP).
 * @param string     $alt     Alt text and tile label.
 * @return string Escaped HTML.
 */
function theme2exsel_product_image_html( $product, $size, $sizes, $eager = false, $alt = '' ) {
	$img = theme2exsel_image_html( $product->get_image_id(), $size, $sizes, $eager, $alt );
	return '' !== $img ? $img : theme2exsel_noimage_html( $product, $alt );
}

/**
 * One listing row (list, not card): photo, title, datasheet facts, summary; the side column
 * carries the price (or "Price on enquiry"), availability, the quote button and the link.
 *
 * @param WC_Product $product  Product.
 * @param int        $position 1-based position in the whole listing (continues across pages).
 * @param bool       $eager    First row (LCP).
 * @return string Escaped HTML.
 */
function theme2exsel_row_card_html( $product, $position, $eager = false ) {
	if ( ! theme2exsel_product_listable( $product ) ) {
		return '';                                  // a title that fails the gate is hidden from listings unless the store lists it
	}
	$url   = $product->get_permalink();
	$name  = theme2exsel_product_title( $product );
	$brand = theme2exsel_product_brand( $product );
	$gtin  = theme2exsel_product_gtin( $product );
	$sku   = (string) $product->get_sku();
	$in    = $product->is_in_stock();
	$facts = array();
	if ( $brand ) {
		$facts[] = array( __( 'Brand', 'theme2exsel' ), $brand, '' );
	}
	if ( $sku ) {
		$facts[] = array( __( 'MPN / SKU', 'theme2exsel' ), $sku, '' );
	}
	if ( $gtin ) {
		$facts[] = array( __( 'EAN', 'theme2exsel' ), $gtin, '' );
	}
	if ( $product->managing_stock() && null !== $product->get_stock_quantity() && $product->get_stock_quantity() > 0 ) {
		$facts[] = array( __( 'Available', 'theme2exsel' ), number_format_i18n( (int) $product->get_stock_quantity() ), '' );
	}
	$delivery = (string) $product->get_meta( 'ff_delivery', true );
	if ( '' !== $delivery && theme2exsel_dmcc_text_ok( $delivery ) ) {
		$facts[] = array( __( 'Delivery', 'theme2exsel' ), $delivery, '' );
	}
	$moq = absint( $product->get_meta( 'ff_moq', true ) );
	if ( $moq ) {
		$facts[] = array( __( 'Min. order', 'theme2exsel' ), number_format_i18n( $moq ), '' );
	}
	foreach ( theme2exsel_product_facts( $product, 4 ) as $f ) {
		$facts[] = array( $f['label'], $f['value'], 'row__fact--spec' );
	}
	$facts_html = '';
	foreach ( $facts as $f ) {
		$facts_html .= '<span' . ( $f[2] ? ' class="' . esc_attr( $f[2] ) . '"' : '' ) . '><small>' . esc_html( $f[0] ) . '</small><b>' . esc_html( $f[1] ) . '</b></span>';
	}
	$summary = theme2exsel_dmcc_clean( $product->get_short_description() );
	if ( strlen( $summary ) > 240 ) {
		$summary = wp_trim_words( $summary, 36, '…' );
	}
	$view = theme2exsel_show_prices() ? theme2exsel_price_view( $product, 'listing' ) : array( 'state' => 'price_on_enquiry' );
	// A zero-valued bridge offer is no price (same guard as the cards and the buy box): it shows "Price on enquiry".
	if ( 'price' === $view['state'] && theme2exsel_price_view_positive( $view ) ) {
		$price_html = '<p class="row__price"><b>' . theme2exsel_price_view_html( $view, 'listing' ) . '</b></p>';
	} else {
		$price_html = '<p class="row__price"><b>' . esc_html__( 'Price on enquiry', 'theme2exsel' ) . '</b><small>' . esc_html__( 'Trade terms quoted per customer', 'theme2exsel' ) . '</small></p>';
	}
	$avail = $in
		? '<span class="row__avail is-in">' . esc_html__( 'In stock', 'theme2exsel' ) . '</span>'
		: '<span class="row__avail">' . esc_html__( 'Availability on request', 'theme2exsel' ) . '</span>';
	$cta   = theme2exsel_quote_button_html( $product, array( 'row' => true ) );
	if ( theme2exsel_show_prices() && $product->is_purchasable() && $in && $product->is_type( 'simple' ) ) {
		$cta .= '<a class="btn btn--secondary row__cart" href="' . esc_url( $product->add_to_cart_url() ) . '" rel="nofollow">' . esc_html__( 'Add to basket', 'theme2exsel' ) . '</a>';
	}
	$pic = theme2exsel_product_image_html( $product, 'woocommerce_thumbnail', '(max-width:767px) 96px, 175px', $eager, $name );
	$pic = $pic ? '<span class="row__img">' . $pic . '</span>' : '<span class="row__img row__img--none" aria-hidden="true"></span>';
	$attrs = ' data-pos="' . esc_attr( (string) $position ) . '"'
		. ( $gtin ? ' data-ean="' . esc_attr( $gtin ) . '"' : '' )
		. ( $brand ? ' data-brand="' . esc_attr( $brand ) . '"' : '' )
		. ' data-stock="' . ( $in ? 'in' : 'out' ) . '"';
	return '<article class="row"' . $attrs . '>'
		. '<a class="row__imglink" href="' . esc_url( $url ) . '" tabindex="-1" aria-hidden="true">' . $pic . '</a>'
		. '<div class="row__body"><h3 class="row__ttl"><a href="' . esc_url( $url ) . '">' . esc_html( $name ) . '</a></h3>'
		. ( $facts_html ? '<p class="row__facts">' . $facts_html . '</p>' : '' )
		. ( $summary ? '<p class="row__sum">' . esc_html( $summary ) . '</p>' : '' )
		. '</div><div class="row__side">' . $price_html . $avail . $cta
		. '<a class="row__more" href="' . esc_url( $url ) . '">' . esc_html__( 'Full specification', 'theme2exsel' ) . '</a></div></article>';
}

/**
 * 1-based position of the loop's current product in the whole listing.
 *
 * @return int
 */
function theme2exsel_loop_position() {
	global $wp_query;
	$paged    = max( 1, (int) get_query_var( 'paged' ) );
	$per_page = (int) $wp_query->get( 'posts_per_page' );
	$per_page = $per_page > 0 ? $per_page : theme2exsel_per_page();
	return ( $paged - 1 ) * $per_page + (int) $wp_query->current_post + 1;
}

/**
 * The info strip: "1–48 of 4,107 results in X" and the sort control (a real GET form).
 *
 * @param string $label Tail of the count line.
 */
function theme2exsel_listing_strip( $label ) {
	global $wp_query;
	$total    = (int) $wp_query->found_posts;
	$paged    = max( 1, (int) get_query_var( 'paged' ) );
	$per_page = max( 1, (int) $wp_query->get( 'posts_per_page' ) );
	$first    = $total ? ( $paged - 1 ) * $per_page + 1 : 0;
	$last     = min( $total, $paged * $per_page );
	$options  = theme2exsel_wc_active() ? apply_filters(
		'woocommerce_catalog_orderby',
		array(
			'menu_order' => __( 'Featured', 'theme2exsel' ),
			'date'       => __( 'Newest first', 'theme2exsel' ),
			'price'      => __( 'Price: low to high', 'theme2exsel' ),
			'price-desc' => __( 'Price: high to low', 'theme2exsel' ),
		)
	) : array();
	if ( is_search() ) {
		$options = array_merge( array( 'relevance' => __( 'Relevance', 'theme2exsel' ) ), $options );
		unset( $options['menu_order'] );
	}
	$current = isset( $_GET['orderby'] ) ? sanitize_key( wp_unslash( $_GET['orderby'] ) ) : ( is_search() ? 'relevance' : ( function_exists( 'wc_get_loop_prop' ) ? 'menu_order' : '' ) ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- a read-only sort.
	$action  = is_search() ? ( function_exists( 'pll_home_url' ) ? pll_home_url() : home_url( '/' ) ) : get_pagenum_link( 1, false );
	?>
<div class="strip" id="strip"><p class="strip__count" id="strip-count" aria-live="polite">
	<?php
	/* translators: 1: first result number, 2: last result number, 3: total, 4: where */
	printf( esc_html__( '%1$s of %2$s %3$s', 'theme2exsel' ), '<b>' . esc_html( number_format_i18n( $first ) ) . '&ndash;' . esc_html( number_format_i18n( $last ) ) . '</b>', '<b>' . esc_html( number_format_i18n( $total ) ) . '</b>', esc_html( $label ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- each part escaped.
	?>
</p>
	<?php if ( count( $options ) > 1 ) : ?>
<form class="strip__sort" method="get" action="<?php echo esc_url( $action ); ?>"><label for="sort"><?php esc_html_e( 'Sort by', 'theme2exsel' ); ?></label><select id="sort" name="orderby">
		<?php foreach ( $options as $value => $name ) : ?>
<option value="<?php echo esc_attr( $value ); ?>"<?php selected( $current, $value ); ?>><?php echo esc_html( $name ); ?></option>
		<?php endforeach; ?>
</select>
		<?php if ( is_search() ) : ?>
<input type="hidden" name="s" value="<?php echo esc_attr( get_search_query( false ) ); ?>"><input type="hidden" name="post_type" value="product"><?php if ( function_exists( 'pll_current_language' ) ) : ?><input type="hidden" name="lang" value="<?php echo esc_attr( pll_current_language( 'slug' ) ); ?>"><?php endif; ?>
		<?php endif; ?>
<noscript><button type="submit" class="btn btn--secondary"><?php esc_html_e( 'Go', 'theme2exsel' ); ?></button></noscript></form>
	<?php endif; ?>
</div>
	<?php
}

/**
 * The numbered pager: real links for crawlers and no-JS; the scroller hides it and drives
 * the same URLs.
 */
function theme2exsel_pager() {
	global $wp_query;
	$of   = (int) $wp_query->max_num_pages;
	$page = max( 1, (int) get_query_var( 'paged' ) );
	if ( $of <= 1 ) {
		return;
	}
	$links = array();
	if ( $page > 1 ) {
		$links[] = '<a rel="prev" href="' . esc_url( get_pagenum_link( $page - 1 ) ) . '">&larr; ' . esc_html__( 'Previous', 'theme2exsel' ) . '</a>';
	}
	for ( $n = max( 1, $page - 2 ); $n <= min( $of, $page + 2 ); $n++ ) {
		$links[] = ( $n === $page ) ? '<span aria-current="page">' . esc_html( number_format_i18n( $n ) ) . '</span>' : '<a href="' . esc_url( get_pagenum_link( $n ) ) . '">' . esc_html( number_format_i18n( $n ) ) . '</a>';
	}
	if ( $page < $of ) {
		$links[] = '<a rel="next" href="' . esc_url( get_pagenum_link( $page + 1 ) ) . '">' . esc_html__( 'Next', 'theme2exsel' ) . ' &rarr;</a>';
	}
	/* translators: 1: page number, 2: page count */
	$of_line = sprintf( __( 'Page %1$s of %2$s', 'theme2exsel' ), number_format_i18n( $page ), number_format_i18n( $of ) );
	echo '<nav class="pager" id="pager" aria-label="' . esc_attr__( 'Pagination', 'theme2exsel' ) . '"><p class="pager__of">' . esc_html( $of_line ) . '</p>' . implode( '', $links ) . '</nav>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- links escaped above.
}

/**
 * The unlimited-scroll controls: a visible Load more (a real link to the next page), the
 * status line and the sentinel. The script fetches that real /page/N/ URL, lifts its rows,
 * appends them and keeps the address bar in step (history.replaceState).
 */
function theme2exsel_scroll_controls() {
	global $wp_query;
	$of   = (int) $wp_query->max_num_pages;
	$page = max( 1, (int) get_query_var( 'paged' ) );
	if ( $page >= $of ) {
		if ( $of > 1 ) {
			echo '<p class="scroll__end" id="scroll-end">' . esc_html__( 'You have reached the end of the list.', 'theme2exsel' ) . '</p>';
		}
		return;
	}
	$next = get_pagenum_link( $page + 1 );
	echo '<div class="scroll" id="scroll" data-page="' . esc_attr( (string) $page ) . '" data-of="' . esc_attr( (string) $of ) . '" data-url="' . esc_url( $next ) . '">'
		. '<a class="btn btn--secondary scroll__more" id="scroll-more" href="' . esc_url( $next ) . '" rel="next">' . esc_html__( 'Load more', 'theme2exsel' ) . ' <span class="vh">' . esc_html__( 'results', 'theme2exsel' ) . '</span></a>'
		. '<p class="scroll__status" id="scroll-status" aria-live="polite"></p><div class="scroll__sentinel" id="scroll-sentinel" aria-hidden="true"></div></div>';
}

/**
 * Provenance lines registered by the template for the footer's legal strip.
 *
 * @param string[]|null $lines Set (array) or read (null).
 * @return string[]
 */
function theme2exsel_provenance( $lines = null ) {
	static $store = array();
	if ( is_array( $lines ) ) {
		$store = $lines;
	}
	return $store;
}

/**
 * The provenance paragraph: sources, the page date, and what the page never shows.
 *
 * @param string[] $lines Source lines.
 * @return string Escaped HTML.
 */
function theme2exsel_provenance_html( $lines ) {
	$body = implode( ' ', array_map( 'esc_html', (array) $lines ) );
	/* translators: %s: date */
	$gen  = sprintf( __( 'Page generated %s.', 'theme2exsel' ), wp_date( get_option( 'date_format' ) ) );
	$tail = esc_html__( 'No ratings and no reviews of any kind are shown on this page.', 'theme2exsel' );
	if ( ! theme2exsel_page_is_priced() ) {
		$tail .= ' ' . esc_html__( 'This page carries no price: trade terms are quoted per customer.', 'theme2exsel' );
	}
	return '<p class="fresh" id="freshness"><b>' . esc_html__( 'Data provenance.', 'theme2exsel' ) . '</b> ' . $body . ' ' . esc_html( $gen ) . ' ' . $tail . '</p>';
}

/**
 * A stored Y-m-d date (site timezone) in the site's date format for the reader's locale.
 * Anything that is not Y-m-d is returned unchanged.
 *
 * @param string $ymd Date as Y-m-d.
 * @return string
 */
function theme2exsel_format_ymd( $ymd ) {
	$ymd = (string) $ymd;
	if ( ! preg_match( '/^\d{4}-\d{2}-\d{2}$/', $ymd ) ) {
		return $ymd;
	}
	$tz   = function_exists( 'wp_timezone' ) ? wp_timezone() : new DateTimeZone( 'UTC' );
	$date = DateTimeImmutable::createFromFormat( '!Y-m-d', $ymd, $tz );
	return $date ? wp_date( get_option( 'date_format' ), $date->getTimestamp() ) : $ymd;
}

/**
 * The standard catalogue provenance source line.
 *
 * @return string[]
 */
function theme2exsel_catalogue_provenance() {
	$date = theme2exsel_catalogue_updated();
	if ( '' === $date ) {
		return array( __( 'Product data from our catalogue.', 'theme2exsel' ) );
	}
	/* translators: %s: date */
	return array( sprintf( __( 'Product data from our catalogue, last updated %s.', 'theme2exsel' ), theme2exsel_format_ymd( $date ) ) );
}

/**
 * One footer column: the menu at footer-N when assigned, else the fallback links.
 *
 * @param int      $n        Column (1-4).
 * @param string[] $fallback Escaped <a>/<button> items.
 * @param string   $heading  Optional localized heading.
 * @return string Escaped HTML.
 */
function theme2exsel_footer_column_html( $n, $fallback, $heading = '' ) {
	$ids   = array( 1 => 'ft-know', 2 => 'ft-trade', 3 => 'ft-shop', 4 => 'ft-help' );
	$items = array();
	$locs  = get_nav_menu_locations();
	if ( ! empty( $locs[ "footer-{$n}" ] ) ) {
		foreach ( (array) wp_get_nav_menu_items( $locs[ "footer-{$n}" ] ) as $item ) {
			if ( theme2exsel_identity_ok( $item->title ) ) {
				$items[] = '<a href="' . esc_url( $item->url ) . '">' . esc_html( wp_strip_all_tags( $item->title ) ) . '</a>';
			}
		}
	}
	if ( ! $items ) {
		$items = $fallback;
	}
	$items = array_values( array_filter( $items ) );
	if ( ! $items ) {
		return '';
	}
	return '<div class="ft__col"><h2 id="' . esc_attr( $ids[ $n ] ) . '">' . esc_html( $heading ? $heading : (string) theme2exsel_opt( "t2x_footer_h{$n}" ) ) . '</h2><ul><li>' . implode( '</li><li>', $items ) . '</li></ul></div>';
}

/**
 * A link item when the URL exists, else ''.
 *
 * @param string $url   URL.
 * @param string $label Label.
 * @param string $extra Extra attributes (static).
 * @return string
 */
function theme2exsel_link_item( $url, $label, $extra = '' ) {
	return $url ? '<a href="' . esc_url( $url ) . '"' . $extra . '>' . esc_html( $label ) . '</a>' : '';
}

/** Country homepage used by the storefront language selector. */
function theme2exsel_country_home_url( $slug ) {
	return 'en' === $slug ? home_url( '/uk/' ) : ( function_exists( 'pll_home_url' ) ? pll_home_url( $slug ) : home_url( '/' ) );
}

/** Native-name language choices lead to country homepages, regardless of catalog coverage. */
function theme2exsel_locale_switcher_html() {
	if ( ! function_exists( 'pll_the_languages' ) || ! function_exists( 'pll_current_language' ) ) {
		return '';
	}
	$languages = pll_the_languages( array( 'raw' => 1, 'hide_if_empty' => 0, 'hide_if_no_translation' => 0 ) );
	if ( ! is_array( $languages ) || count( $languages ) < 2 ) {
		return '';
	}
	$current = pll_current_language( 'slug' );
	$name = isset( $languages[ $current ]['name'] ) ? $languages[ $current ]['name'] : $current;
	$links = '';
	foreach ( $languages as $language ) {
		if ( empty( $language['slug'] ) || empty( $language['name'] ) ) {
			continue;
		}
		$slug = $language['slug'];
		$links .= '<li><a lang="' . esc_attr( str_replace( '_', '-', $language['locale'] ) ) . '" href="' . esc_url( theme2exsel_country_home_url( $slug ) ) . '"'
			. ( $slug === $current ? ' aria-current="page"' : '' ) . '>' . esc_html( $language['name'] ) . '</a></li>';
	}
	return '<div class="wrap ft__language"><details><summary><span aria-hidden="true">◎</span> ' . esc_html( $name ) . '</summary><ul>' . $links . '</ul></details></div>';
}

/**
 * The footer, on Amazon's anatomy (2026-10-09): a back-to-top bar; four centred link columns;
 * a brand line with the wordmark and bordered language and country boxes; a dense directory
 * band (departments with their item counts and the trade-buying routes, each a title over a
 * one-line descriptor); and one compact legal line with the provenance note and copyright.
 * Content and routes are unchanged from the previous footer; only the arrangement is new.
 * Kept hooks: footer.ft (theme.js inerts it under the quote panel), .ft__stock-list a span
 * (the assistant's department index), [data-quote-open] / [data-as-open] buttons, #top.
 */
function theme2exsel_footer() {
	$kind              = theme2exsel_page_kind();
	$theme_only_locale = function_exists( 'pll_current_language' ) && 'en' !== pll_current_language( 'slug' );
	$acct              = theme2exsel_route( 'account' );
	$delivery          = $theme_only_locale ? array( 'url' => theme2exsel_route( 'dropship' ) ) : theme2exsel_term( 2 );
	$quote             = theme2exsel_person_url( __( 'Quote request', 'theme2exsel' ) );
	$helper            = ( 'pdp' === $kind )
		? '<a href="#faq">' . esc_html__( 'Automated help', 'theme2exsel' ) . '</a>'
		: '<button type="button" class="ft__btn" data-as-open="" hidden>' . esc_html__( 'Automated help', 'theme2exsel' ) . '</button>';

	$col1 = array(
		theme2exsel_link_item( theme2exsel_route( 'about' ), __( 'About us', 'theme2exsel' ) ),
		theme2exsel_link_item( theme2exsel_route( 'contact' ), __( 'Contact us', 'theme2exsel' ) ),
		theme2exsel_link_item( theme2exsel_route( 'dropship' ), __( 'Dropshipping', 'theme2exsel' ) ),
	);
	$col2 = array(
		theme2exsel_link_item( $acct, __( 'Open a trade account', 'theme2exsel' ) ),
		theme2exsel_link_item( $acct, __( 'Sign in', 'theme2exsel' ) ),
		'' !== $quote ? '<a href="' . esc_url( $quote, array( 'mailto', 'http', 'https' ) ) . '" data-quote-open>' . esc_html__( 'Ask for a quote', 'theme2exsel' ) . '</a>' : '',
		theme2exsel_link_item( theme2exsel_route( 'cart' ), __( 'Basket', 'theme2exsel' ) ),
	);
	$col3 = array();
	if ( ! $theme_only_locale ) {
		foreach ( theme2exsel_top_departments( 6, true ) as $d ) {
			$col3[] = theme2exsel_link_item( $d['url'], $d['name'] );
		}
	}
	$col3[] = theme2exsel_link_item( theme2exsel_route( 'shop' ), __( 'All departments', 'theme2exsel' ) );
	if ( theme2exsel_brands_index_url() ) {
		$col3[] = theme2exsel_link_item( theme2exsel_brands_index_url(), __( 'All brands', 'theme2exsel' ) );
	}
	$col4   = array(
		theme2exsel_link_item( $delivery ? $delivery['url'] : '', __( 'Delivery', 'theme2exsel' ) ),
		theme2exsel_link_item( theme2exsel_route( 'returns' ), __( 'Returns policy', 'theme2exsel' ) ),
		theme2exsel_link_item( theme2exsel_route( 'orders' ), __( 'Your orders', 'theme2exsel' ) ),
		'<button type="button" class="ft__btn" data-quote-open hidden>' . esc_html__( 'Your quote list', 'theme2exsel' ) . '</button>',
		$helper,
	);
	$cols = theme2exsel_footer_column_html( 1, $col1 ) . theme2exsel_footer_column_html( 2, $col2 )
		. theme2exsel_footer_column_html( 3, $col3, $theme_only_locale ? __( 'Find a product', 'theme2exsel' ) : '' ) . theme2exsel_footer_column_html( 4, $col4 );
	$widgets = '';
	if ( is_active_sidebar( 'theme2exsel-footer-extras' ) ) {
		ob_start();
		dynamic_sidebar( 'theme2exsel-footer-extras' );
		$widgets = (string) ob_get_clean();
	}

	// Directory band: departments (name over item count), then the trade-buying routes (name over where it leads).
	$dir = '';
	foreach ( $theme_only_locale ? array() : theme2exsel_most_stocked() as $d ) {
		/* translators: %s: number of items in a department */
		$count = sprintf( _n( '%s item', '%s items', (int) $d['count'], 'theme2exsel' ), number_format_i18n( $d['count'] ) );
		$dir  .= '<li><a href="' . esc_url( $d['url'] ) . '"><span>' . esc_html( $d['name'] ) . '</span><small>' . esc_html( $count ) . '</small></a></li>';
	}
	$reviews     = theme2exsel_public_legal_reviews();
	$returns_url = isset( $reviews['returns'] ) ? get_permalink( $reviews['returns'] ) : theme2exsel_route( 'returns' );
	$routes      = array(
		array( __( 'Find a product', 'theme2exsel' ), theme2exsel_route( 'shop' ), __( 'Every department', 'theme2exsel' ) ),
		array( __( 'Start a quote list', 'theme2exsel' ), theme2exsel_route( 'shop' ), __( 'Price on enquiry', 'theme2exsel' ) ),
		array( __( 'Ask for a quote', 'theme2exsel' ), theme2exsel_route( 'contact' ), __( 'Trade pricing by reply', 'theme2exsel' ) ),
		array( __( 'Trade account', 'theme2exsel' ), $acct, __( 'Saved quotes and orders', 'theme2exsel' ) ),
		array( __( 'Dropshipping', 'theme2exsel' ), theme2exsel_route( 'dropship' ), __( 'Delivered to your customer', 'theme2exsel' ) ),
		array( __( 'Returns', 'theme2exsel' ), $returns_url, __( 'Policy and process', 'theme2exsel' ) ),
	);
	// Approved trade terms take the routes' place, as before; either way the section is #ft-terms
	// (the home page's delivery / returns / warranty links land on it).
	$terms = '';
	foreach ( $theme_only_locale ? array() : theme2exsel_terms() as $t ) {
		$terms .= '<div class="ft__term"><h3>' . esc_html( $t['label'] ) . '</h3><p>' . esc_html( theme2exsel_term_text( $t ) ) . '</p>'
			. ( $t['url'] ? '<a href="' . esc_url( $t['url'] ) . '">' . esc_html( $t['cite'] ) . '</a>' : '<span>' . esc_html( $t['cite'] ) . '</span>' ) . '</div>';
	}
	if ( $terms ) {
		$after = '<section class="ft__terms" id="ft-terms" aria-labelledby="ft-terms-h"><h2 id="ft-terms-h">' . esc_html__( 'How trade buying works', 'theme2exsel' ) . '</h2>'
			. '<div class="ft__term-grid">' . $terms . '</div></section>';
	} else {
		$route_html = '';
		foreach ( $routes as $r ) {
			if ( $r[1] ) {
				$route_html .= '<li class="ftz__route"><a href="' . esc_url( $r[1] ) . '"><span>' . esc_html( $r[0] ) . '</span><small>' . esc_html( $r[2] ) . '</small></a></li>';
			}
		}
		$after = $route_html ? '<section class="ft__routes" id="ft-terms" aria-labelledby="ft-terms-h"><h2 class="vh" id="ft-terms-h">' . esc_html__( 'Buying as a business', 'theme2exsel' ) . '</h2>'
			. '<ul class="ft__route-grid">' . $route_html . '</ul></section>' : '';
	}
	$dir_html = ( $dir || $after )
		? '<div class="ftz__dir"><div class="wrap">'
			. ( $dir ? '<h2 class="vh" id="ft-stocked">' . esc_html__( 'Most stocked departments', 'theme2exsel' ) . '</h2><ul class="ft__stock-list" aria-labelledby="ft-stocked">' . $dir . '</ul>' : '' )
			. $after . '</div></div>'
		: '';

	// Brand line: the wordmark, then bordered boxes for language and country (Amazon's locale chips).
	$globe        = '<svg class="ftz__ico" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M3 12h18M12 3c2.6 2.4 3.9 5.4 3.9 9s-1.3 6.6-3.9 9c-2.6-2.4-3.9-5.4-3.9-9S9.4 5.4 12 3Z" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>';
	$chips        = '';
	$locale_pills = $theme_only_locale ? array( theme2exsel_default_destination(), pll_current_language( 'name' ) ) : array_filter( array_map( 'trim', explode( ',', (string) theme2exsel_opt( 't2x_locale_pills' ) ) ) );
	foreach ( array_values( $locale_pills ) as $i => $pill ) {
		$chips .= '<span class="ftz__chip">' . ( 0 === $i ? $globe : '' ) . esc_html( $pill ) . '</span>';
	}
	$switcher = theme2exsel_locale_switcher_html();
	$switcher = $switcher ? str_replace( 'class="wrap ft__language"', 'class="ftz__lang ft__language"', $switcher ) : '';
	if ( $switcher ) {
		// the selector already names the language: keep only the first chip (the destination country)
		$chips = preg_replace( '#^(<span class="ftz__chip">.*?</span>).*$#s', '$1', $chips );
	}
	$home     = function_exists( 'pll_home_url' ) ? pll_home_url( pll_current_language( 'slug' ) ) : home_url( '/' );
	$brand    = '<div class="ftz__brand"><div class="wrap ftz__brand-in"><a class="ft__logo" href="' . esc_url( $home ) . '">' . theme2exsel_wordmark_html() . '</a>'
		. '<div class="ftz__chips">' . $switcher . $chips . '</div></div></div>';

	// Legal line: the published legal documents (or the three policies), copyright, provenance.
	$legal = array_values( array_filter( array(
		theme2exsel_link_item( theme2exsel_route( 'terms' ), __( 'Terms & conditions', 'theme2exsel' ) ),
		theme2exsel_link_item( theme2exsel_route( 'privacy' ), __( 'Privacy policy', 'theme2exsel' ) ),
		theme2exsel_link_item( theme2exsel_route( 'returns' ), __( 'Returns policy', 'theme2exsel' ) ),
	) ) );
	$review_links = array();
	foreach ( $reviews as $review ) {
		$review_links[] = theme2exsel_link_item( get_permalink( $review ), get_the_title( $review ) );
	}
	$review_links = array_values( array_filter( $review_links ) );
	if ( $review_links ) {
		$legal = $review_links;
	}
	$prov = theme2exsel_provenance();
	$html = '<footer class="ft ft--amz" role="contentinfo">'
		. '<a class="ft__top" href="#top">' . esc_html__( 'Back to top', 'theme2exsel' ) . '</a>'
		. '<div class="ftz__nav"><nav class="wrap ftz__cols" aria-label="' . esc_attr__( 'Footer', 'theme2exsel' ) . '">' . $cols . '</nav>'
		. ( $widgets ? '<div class="wrap ft__widgets">' . $widgets . '</div>' : '' ) . '</div>'
		. $brand
		. $dir_html
		. '<div class="ftz__legal"><div class="wrap">'
		. '<nav aria-label="' . esc_attr__( 'Legal', 'theme2exsel' ) . '"><ul class="ftz__legal-links"><li>' . implode( '</li><li>', $legal ) . '</li></ul></nav>'
		. '<p class="ftz__copy">&copy; ' . esc_html( wp_date( 'Y' ) . ' ' . theme2exsel_site_name() ) . '</p>'
		. ( $prov ? '<div class="ft__prov ftz__prov">' . theme2exsel_provenance_html( $prov ) . '</div>' : '' )
		. '</div></div>'
		. '</footer>';
	printf( '%s', $html ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- all theme-built values are escaped at their insertion sites; active widgets use the WordPress widget renderer.
}

/**
 * The quote-list panel (a modal dialog) and the page's one toast region.
 */
function theme2exsel_quote_panel() {
	$email = theme2exsel_enquiry_email();
	$contact = theme2exsel_contact_page_url();
	?>
<div class="qp" id="quote-panel" role="dialog" aria-modal="true" aria-labelledby="qp-h" hidden>
	<div class="qp__box">
		<h2 id="qp-h"><?php esc_html_e( 'Your quote list', 'theme2exsel' ); ?></h2>
		<ul id="qp-list" class="qp__list"></ul>
		<p id="qp-empty" class="qp__empty"><?php esc_html_e( 'Nothing saved yet. Use "Add to quote list" on any product.', 'theme2exsel' ); ?></p>
		<p id="qp-status" class="qp__status" aria-live="polite"></p>
		<div class="qp__actions">
		<?php if ( '' !== $email ) : ?>
		<a class="btn btn--primary" id="qp-send" href="#"><?php esc_html_e( 'Email this quote request', 'theme2exsel' ); ?></a>
		<?php elseif ( '' !== $contact ) : ?>
		<a class="btn btn--primary" id="qp-send" href="<?php echo esc_url( $contact ); ?>"><?php esc_html_e( 'Ask for a quote', 'theme2exsel' ); ?></a>
		<?php endif; ?>
		<button type="button" class="btn btn--secondary" id="qp-close"><?php esc_html_e( 'Close', 'theme2exsel' ); ?></button></div>
		<p class="sec__note">
		<?php
		if ( '' !== $email ) {
			/* translators: %s: enquiry email address */
			echo esc_html( sprintf( __( 'Saved in this browser only. The email goes to %s with your items listed; we reply with trade pricing and availability.', 'theme2exsel' ), $email ) );
		} else {
			esc_html_e( 'Saved in this browser only.', 'theme2exsel' );
		}
		?>
		</p>
	</div>
</div>
<p class="toast" id="toast" role="status" aria-live="polite"></p>
	<?php
}

/**
 * Category tree walker: our markup (name + count in <small>) inside wp_list_categories().
 */
class Theme2exsel_Cat_Walker extends Walker_Category {

	/**
	 * Terms left out because their name fails the identity gate (their end_el is skipped too).
	 *
	 * @var bool[]
	 */
	private $skipped = array();

	/**
	 * A term whose name fails the identity gate is left out with its whole branch: its
	 * descendants are removed from the pending children (so the Walker neither nests them under
	 * a missing parent nor prints them as orphans), and no level is opened for it.
	 *
	 * @param WP_Term $element           Term.
	 * @param array   $children_elements Children by parent id.
	 * @param int     $max_depth         Max depth.
	 * @param int     $depth             Depth.
	 * @param array   $args              Args.
	 * @param string  $output            Output.
	 */
	public function display_element( $element, &$children_elements, $max_depth, $depth, $args, &$output ) {
		if ( $element && '' === theme2exsel_term_label( $element ) ) {
			$this->unset_children( $element, $children_elements );
			return;
		}
		parent::display_element( $element, $children_elements, $max_depth, $depth, $args, $output );
	}

	/**
	 * Start a child list.
	 *
	 * @param string $output Output.
	 * @param int    $depth  Depth.
	 * @param array  $args   Args.
	 */
	public function start_lvl( &$output, $depth = 0, $args = array() ) {
		$output .= '<ul>';
	}

	/**
	 * End a child list.
	 *
	 * @param string $output Output.
	 * @param int    $depth  Depth.
	 * @param array  $args   Args.
	 */
	public function end_lvl( &$output, $depth = 0, $args = array() ) {
		$output .= '</ul>';
	}

	/**
	 * One category.
	 *
	 * @param string  $output            Output.
	 * @param WP_Term $data_object       Term.
	 * @param int     $depth             Depth.
	 * @param array   $args              Args.
	 * @param int     $current_object_id Current.
	 */
	public function start_el( &$output, $data_object, $depth = 0, $args = array(), $current_object_id = 0 ) {
		$link  = get_term_link( $data_object );
		$label = theme2exsel_term_label( $data_object );
		if ( is_wp_error( $link ) || '' === $label ) {
			$this->skipped[ (int) $data_object->term_id ] = true;
			return;
		}
		$current = ! empty( $args['current_category'] ) && (int) $args['current_category'] === (int) $data_object->term_id;
		$name    = esc_html( $label );
		$count   = '<small>' . esc_html( number_format_i18n( theme2exsel_term_count( $data_object ) ) ) . '</small>';
		$output .= '<li>' . ( $current
			? '<span aria-current="page">' . $name . $count . '</span>'
			: '<a href="' . esc_url( $link ) . '">' . $name . $count . '</a>' );
	}

	/**
	 * End one category.
	 *
	 * @param string  $output      Output.
	 * @param WP_Term $data_object Term.
	 * @param int     $depth       Depth.
	 * @param array   $args        Args.
	 */
	public function end_el( &$output, $data_object, $depth = 0, $args = array() ) {
		if ( isset( $this->skipped[ (int) $data_object->term_id ] ) ) {
			return;
		}
		$output .= '</li>';
	}
}

/**
 * The refinement sidebar: the department tree (wp_list_categories over product_cat, with
 * counts), the brand facet (only when the store has brand data) and availability.
 *
 * @param int $term_id Current category (0 = shop / search).
 */
function theme2exsel_refinements( $term_id ) {
	$brands  = theme2exsel_brand_facet( $term_id );
	$instock = theme2exsel_instock_count( $term_id );
	?>
<button type="button" class="btn btn--secondary ref__toggle" id="ref-toggle" aria-expanded="false" aria-controls="ref"><?php esc_html_e( 'Refine results', 'theme2exsel' ); ?></button>
<aside class="ref" id="ref" aria-label="<?php esc_attr_e( 'Refine results', 'theme2exsel' ); ?>">
	<h2 class="ref__h"><?php esc_html_e( 'Department', 'theme2exsel' ); ?></h2>
	<ul class="tree">
	<?php
	$parent = 0;
	if ( $term_id ) {
		$term   = get_term( $term_id, 'product_cat' );
		$parent = ( $term && ! is_wp_error( $term ) ) ? (int) $term->parent : 0;
		if ( $parent ) {
			$up = get_term( $parent, 'product_cat' );
			if ( $up && ! is_wp_error( $up ) && '' !== theme2exsel_term_label( $up ) ) {
				echo '<li><a class="tree__up" href="' . esc_url( get_term_link( $up ) ) . '">&lsaquo; ' . esc_html( theme2exsel_term_label( $up ) ) . '</a></li>';
			}
		}
	}
	$tree_args = array(
		'taxonomy'         => 'product_cat',
		'title_li'         => '',
		'show_count'       => true,
		'hide_empty'       => true,
		'depth'            => 1,
		'orderby'          => 'count',
		'order'            => 'DESC',
		'show_option_none' => '',
		'walker'           => new Theme2exsel_Cat_Walker(),
		'echo'             => true,
	);
	if ( $term_id && isset( $term ) && $term && ! is_wp_error( $term ) ) {
		echo '<li><span aria-current="page">' . esc_html( theme2exsel_term_label( $term, __( 'This department', 'theme2exsel' ) ) ) . '<small>' . esc_html( number_format_i18n( theme2exsel_term_count( $term ) ) ) . '</small></span><ul>';
		wp_list_categories( array_merge( $tree_args, array( 'child_of' => $term_id ) ) );
		echo '</ul></li>';
	} else {
		wp_list_categories( array_merge( $tree_args, array( 'parent' => 0 ) ) );
	}
	?>
	</ul>
	<?php if ( $brands ) : ?>
	<details class="ref__grp" open><summary><?php esc_html_e( 'Brand', 'theme2exsel' ); ?></summary><ul class="facet">
		<?php foreach ( $brands as $brand => $count ) : ?>
		<li><label><input type="checkbox" name="brand" value="<?php echo esc_attr( $brand ); ?>" data-facet="brand"> <?php echo esc_html( $brand ); ?><small><?php echo esc_html( number_format_i18n( (int) $count ) ); ?></small></label></li>
		<?php endforeach; ?>
	</ul></details>
	<?php endif; ?>
	<?php if ( $instock ) : ?>
	<details class="ref__grp" open><summary><?php esc_html_e( 'Availability', 'theme2exsel' ); ?></summary><ul class="facet">
		<li><label><input type="checkbox" name="instock" value="1" data-facet="instock"> <?php esc_html_e( 'In stock now', 'theme2exsel' ); ?><small><?php echo esc_html( number_format_i18n( $instock ) ); ?></small></label></li>
	</ul></details>
	<?php endif; ?>
	<p class="ref__note"><?php esc_html_e( 'Filters narrow the results already loaded on this page; the links above open the full department lists.', 'theme2exsel' ); ?></p>
</aside>
	<?php
}

/**
 * Trade FAQ rows built from the terms (question => term index), cited by clause.
 *
 * @param string $subject What is being bought ("this product", a department name).
 * @return array[] q, a, src
 */
function theme2exsel_trade_faq( $subject = '' ) {
	$subject = '' !== $subject ? $subject : __( 'this product', 'theme2exsel' );
	$map     = array(
		/* translators: %s: product or department */
		0 => sprintf( __( 'How do I get a price for %s?', 'theme2exsel' ), $subject ),
		1 => __( 'Can I order a single unit?', 'theme2exsel' ),
		2 => __( 'Can you deliver direct to my customer?', 'theme2exsel' ),
		3 => __( 'How do I return an item?', 'theme2exsel' ),
		7 => __( 'What warranty applies?', 'theme2exsel' ),
		8 => __( 'Do I need a trade account to order?', 'theme2exsel' ),
	);
	$out     = array();
	foreach ( $map as $index => $question ) {
		$t = theme2exsel_term( $index );
		if ( $t ) {
			$out[] = array(
				'q'   => $question,
				'a'   => theme2exsel_term_text( $t ),
				'src' => $t['cite'],
			);
		}
	}
	return $out;
}

/**
 * A <dl class="faq"> from rows.
 *
 * @param array[] $rows q, a, src.
 * @return string Escaped HTML.
 */
function theme2exsel_faq_html( $rows ) {
	$out = '';
	foreach ( $rows as $r ) {
		/* translators: %s: source / clause */
		$out .= '<dt>' . esc_html( $r['q'] ) . '</dt><dd>' . esc_html( $r['a'] ) . '<span class="faq__src">' . esc_html( sprintf( __( 'Source: %s', 'theme2exsel' ), $r['src'] ) ) . '</span></dd>';
	}
	return $out ? '<dl class="faq">' . $out . '</dl>' : '';
}

/**
 * The commerce pages' "Buying from us" band: who the buyer is buying from, VAT, and the
 * trade terms by position, each cited by clause.
 *
 * @param int[] $indexes Term positions.
 */
function theme2exsel_commerce_trust( $indexes ) {
	$email = theme2exsel_enquiry_email();
	$store = '<strong>' . esc_html( theme2exsel_site_name() ) . '</strong>';
	$cells = '<div><h3><b>' . esc_html__( 'Who you are buying from', 'theme2exsel' ) . '</b></h3><p>'
		. ( '' !== $email
			/* translators: 1: store name, 2: email link */
			? sprintf( esc_html__( 'You are buying from %1$s. Questions: %2$s.', 'theme2exsel' ), $store, '<a href="' . esc_url( 'mailto:' . $email, array( 'mailto' ) ) . '">' . esc_html( $email ) . '</a>' )
			/* translators: %s: store name */
			: sprintf( esc_html__( 'You are buying from %s.', 'theme2exsel' ), $store ) )
		. '</p></div>';
	$basis = theme2exsel_cart_prices_ready() ? theme2exsel_price_basis_sentence() : '';
	if ( '' !== $basis ) {
		$pricing = theme2exsel_term( 0 );
		$cells  .= '<div><h3><b>' . esc_html__( 'VAT', 'theme2exsel' ) . '</b></h3><p>' . esc_html( $basis . ' ' . __( 'VAT is shown on our VAT invoice.', 'theme2exsel' ) ) . '</p>'
			/* translators: %s: clause link */
			. ( $pricing && $pricing['url'] ? '<small>' . sprintf( esc_html__( 'Source: %s', 'theme2exsel' ), '<a href="' . esc_url( $pricing['url'] ) . '">' . esc_html( $pricing['cite'] ) . '</a>' ) . '</small>' : '' ) . '</div>';
	}
	foreach ( (array) $indexes as $index ) {
		$t = theme2exsel_term( $index );
		if ( ! $t ) {
			continue;
		}
		$cells .= '<div><h3><b>' . esc_html( $t['label'] ) . '</b></h3><p>' . esc_html( theme2exsel_term_text( $t ) ) . '</p>'
			/* translators: %s: clause link */
			. ( $t['url'] ? '<small>' . sprintf( esc_html__( 'Source: %s', 'theme2exsel' ), '<a href="' . esc_url( $t['url'] ) . '">' . esc_html( $t['cite'] ) . '</a>' ) . '</small>' : '' ) . '</div>';
	}
	echo '<section class="cx-trust" id="commerce-terms" aria-labelledby="commerce-terms-h"><h2 class="band__h" id="commerce-terms-h">' . esc_html__( 'Buying from us', 'theme2exsel' ) . '</h2><div class="trade">' . $cells . '</div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above.
}

/**
 * Open a commerce page shell (basket, checkout, account): breadcrumb, H1, answer line and the
 * WooCommerce classic shortcode inside .ff-woo, with notices printed first. The caller closes
 * </main> after its trust band. While WooCommerce calculates no tax or the destination has no price
 * presentation the shell fails closed: a notice instead of the shortcode, so no price is printed.
 *
 * @param string $kind   cart|checkout|account.
 * @param string $h1     Heading.
 * @param string $answer Escaped answer HTML.
 * @param string $after  Escaped HTML after the shortcode.
 */
function theme2exsel_commerce_shell( $kind, $h1, $answer, $after = '' ) {
	$shortcodes = array(
		'cart'     => '[woocommerce_cart]',
		'checkout' => '[woocommerce_checkout]',
		'account'  => '[woocommerce_my_account]',
	);
	$legal_keys = array(
		'cart'     => array( 'terms', 'delivery', 'returns', 'payments' ),
		'checkout' => array( 'terms', 'payments', 'delivery', 'returns', 'privacy', 'cookies' ),
		'account'  => array( 'terms', 'privacy', 'cookies', 'complaints' ),
	);
	echo '<main id="main" class="wrap cx cx--' . esc_attr( $kind ) . '">';
	if ( ! theme2exsel_cart_prices_ready() ) {
		// Fail closed: no WooCommerce basket, checkout or account output - and so no price - until
		// WooCommerce calculates tax and the destination has a price presentation.
		theme2exsel_provenance( array( __( 'This page shows no prices until pricing is configured for your destination.', 'theme2exsel' ) ) );
		theme2exsel_breadcrumb();
		echo '<header class="cx__head"><h1 class="ttl">' . esc_html( $h1 ) . '</h1></header>'
			. '<p class="cx-locked" id="cx-locked" role="status">' . esc_html__( 'Basket unavailable until pricing is configured', 'theme2exsel' ) . '</p>';
		theme2exsel_context_legal_links( $legal_keys[ $kind ] ?? array() );
		return;
	}
	theme2exsel_provenance( array( __( 'Prices, VAT and delivery come from the store at the moment this page is shown.', 'theme2exsel' ) ) );
	theme2exsel_breadcrumb();
	echo '<header class="cx__head"><h1 class="ttl">' . esc_html( $h1 ) . '</h1><p class="answer">' . wp_kses_post( $answer ) . '</p></header>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- sanitised at output.
	theme2exsel_context_legal_links( $legal_keys[ $kind ] ?? array() );
	echo '<div class="ff-woo ff-woo--' . esc_attr( $kind ) . '">';
	if ( function_exists( 'wc_print_notices' ) && function_exists( 'WC' ) && WC()->session ) {
		wc_print_notices();
	}
	echo do_shortcode( $shortcodes[ $kind ] ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- WooCommerce's own markup.
	echo wp_kses_post( $after ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- sanitised at output.
	echo '</div><p class="cx-status" id="' . esc_attr( $kind ) . '-status" role="status" aria-live="polite"></p>';
}
