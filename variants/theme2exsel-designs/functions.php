<?php
/**
 * theme2exsel Designs: four storefront designs on the theme2exsel parent.
 *
 * Settings (Appearance > Customise > Design):
 *   t2xd_design    '' (parent look) | 'trade' | 'shopfront' | 'finds' | 'feed' | 'outlet'
 *   t2xd_colourway 'berry' | 'aqua' (finds only)
 *   t2xd_selling   'quote' (no prices, no buying; the default) | 'online' (shopfront, finds, feed and outlet only)
 *   t2xd_company   legal name of the seller, named in the basket and checkout
 *   t2xd_footer_note one plain line under the footer (any design), '' for none
 *   t2xd_price_label the words after an all-inclusive price in Online mode (for example "incl. VAT"), '' for the parent's "total price"
 *   t2xd_seller    seller line shown on the home and product pages
 *
 * @package theme2exsel-designs
 */

defined( 'ABSPATH' ) || exit;

/**
 * The active design, '' when none is chosen.
 *
 * @return string
 */
function t2xd_design() {
	$design = (string) get_theme_mod( 't2xd_design', '' );
	return in_array( $design, array( 'trade', 'shopfront', 'finds', 'feed', 'outlet' ), true ) ? $design : '';
}

/**
 * Does this shop sell online (guests buy, prices shown, no trade wording)?
 *
 * @return bool
 */
function t2xd_retail() {
	return in_array( t2xd_design(), array( 'shopfront', 'finds', 'feed', 'outlet' ), true ) && 'online' === get_theme_mod( 't2xd_selling', 'quote' );
}

/**
 * Is this shop quote only: no price and nothing to buy?
 *
 * @return bool
 */
function t2xd_quote_only() {
	return '' !== t2xd_design() && ! t2xd_retail();
}

/**
 * The seller line.
 *
 * @return string
 */
function t2xd_seller() {
	return (string) get_theme_mod( 't2xd_seller', '' );
}

add_action(
	'wp_enqueue_scripts',
	function () {
		if ( '' === t2xd_design() ) {
			return;
		}
		wp_enqueue_style( 'theme2exsel-designs', get_stylesheet_uri(), array( 'theme2exsel' ), (string) filemtime( get_stylesheet_directory() . '/style.css' ) );
	},
	30
);

add_filter(
	'body_class',
	function ( $classes ) {
		$design = t2xd_design();
		if ( '' !== $design ) {
			$classes[] = 't2xd-' . $design;
			$classes[] = t2xd_retail() ? 't2xd-online' : 't2xd-quoteonly';
			if ( 'finds' === $design && 'aqua' === get_theme_mod( 't2xd_colourway', 'berry' ) ) {
				$classes[] = 't2xd-aqua';
			}
		}
		return $classes;
	}
);

add_action(
	'customize_register',
	function ( $wp_customize ) {
		$wp_customize->add_section( 't2xd', array( 'title' => __( 'Design', 'theme2exsel-designs' ) ) );
		$fields = array(
			't2xd_design'    => array( __( 'Design', 'theme2exsel-designs' ), 'select', '', array( '' => __( 'theme2exsel default', 'theme2exsel-designs' ), 'trade' => __( 'Trade desk (quote only)', 'theme2exsel-designs' ), 'shopfront' => __( 'Shopfront', 'theme2exsel-designs' ), 'finds' => __( 'Finds', 'theme2exsel-designs' ), 'feed' => __( 'Feed', 'theme2exsel-designs' ), 'outlet' => __( 'Outlet', 'theme2exsel-designs' ) ) ),
			't2xd_colourway' => array( __( 'Finds colours', 'theme2exsel-designs' ), 'select', 'berry', array( 'berry' => __( 'Berry and yellow', 'theme2exsel-designs' ), 'aqua' => __( 'Black and aqua', 'theme2exsel-designs' ) ) ),
			't2xd_selling'   => array( __( 'Selling (Shopfront, Finds, Feed and Outlet)', 'theme2exsel-designs' ), 'select', 'quote', array( 'quote' => __( 'Quote only: no prices', 'theme2exsel-designs' ), 'online' => __( 'Online: prices and basket', 'theme2exsel-designs' ) ) ),
			't2xd_company'   => array( __( 'Company name of the seller', 'theme2exsel-designs' ), 'text', '', array() ),
			't2xd_seller'    => array( __( 'Seller line', 'theme2exsel-designs' ), 'text', '', array() ),
			't2xd_footer_note' => array( __( 'Footer note (for example, not affiliated with a platform)', 'theme2exsel-designs' ), 'text', '', array() ),
			't2xd_price_label' => array( __( 'Price label in Online mode (for example, incl. VAT)', 'theme2exsel-designs' ), 'text', '', array() ),
		);
		foreach ( $fields as $id => $field ) {
			$choices = $field[3];
			$wp_customize->add_setting(
				$id,
				array(
					'default'           => $field[2],
					'sanitize_callback' => $choices ? function ( $value ) use ( $choices, $field ) {
						return array_key_exists( $value, $choices ) ? $value : $field[2];
					} : 'sanitize_text_field',
				)
			);
			$wp_customize->add_control( $id, array( 'section' => 't2xd', 'label' => $field[0], 'type' => $field[1], 'choices' => $choices ) );
		}
	}
);

// Tools that work on the product shown (for example a fee calculator), set as shortcodes; printed under the buy box.
add_action(
	'customize_register',
	function ( $wp_customize ) {
		$wp_customize->add_setting( 't2xd_product_tools', array( 'default' => '', 'sanitize_callback' => 'sanitize_text_field' ) );
		$wp_customize->add_control( 't2xd_product_tools', array( 'section' => 't2xd', 'label' => __( 'Product page tools (shortcodes, for example [s15_fee_calculator])', 'theme2exsel-designs' ), 'type' => 'text' ) );
	},
	20
);

/**
 * The product page tools box; nothing when no tool is set or every tool prints nothing for this visitor.
 */
function t2xd_product_tools() {
	$codes = trim( (string) get_theme_mod( 't2xd_product_tools', '' ) );
	if ( '' === $codes || '' === t2xd_design() ) {
		return;
	}
	// Only self-closing shortcodes that an active plugin provides: a switched-off plugin must not leave its raw [tag] on the page.
	preg_match_all( '/\[([A-Za-z0-9_-]+)[^\]]*\]/', $codes, $found, PREG_SET_ORDER );
	$codes = '';
	foreach ( $found as $code ) {
		$codes .= shortcode_exists( $code[1] ) ? $code[0] : '';
	}
	$html = '' === $codes ? '' : do_shortcode( $codes );
	$text = (string) preg_replace( '/[\s\p{Z}\x{200B}\x{FEFF}]+/u', '', html_entity_decode( wp_strip_all_tags( $html, true ), ENT_QUOTES | ENT_HTML5, 'UTF-8' ) );
	if ( '' !== $text || preg_match( '/<form[\s>]/i', $html ) ) {
		echo '<div class="t2xd-tools">' . $html . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- shortcode output, escaped by the plugin that prints it.
	}
}

// The parent lays prices out by destination through a region layer. A single-market retail shop has none, so this
// supplies the parent's own rule for it: one total price, or the US form when the store is in the United States.
if ( t2xd_retail() && ! function_exists( 'ff_region_price_presentation' ) ) {
	/**
	 * Price presentation of this shop.
	 *
	 * @param string $destination Two-letter country code.
	 * @return array{price_presentation:string,presentation_rule_id:string}
	 */
	function ff_region_price_presentation( $destination ) {
		return array(
			'price_presentation'   => 'US' === $destination ? 'us_tax_breakdown' : 'all_inclusive',
			'presentation_rule_id' => 't2xd-retail',
		);
	}
	add_filter(
		'theme2exsel_default_destination',
		function () {
			return strtoupper( substr( (string) get_option( 'woocommerce_default_country', 'GB' ), 0, 2 ) );
		},
		20
	);
}

/*
 * The design decides the buying model of the theme2exsel Core pricing module: quote only, or prices and guest
 * buying. The module then withholds prices everywhere (pages, APIs, variations, filters) on a quote-only shop.
 */
$t2xd_model = function ( $values ) {
	$values = is_array( $values ) ? $values : array();
	if ( is_admin() && ! wp_doing_ajax() ) {
		return $values;   // the settings screens show and save the stored values, not the design's.
	}
	if ( t2xd_quote_only() ) {
		return array( 'model' => 'enquiry', 'guest_checkout' => false ) + $values;
	}
	return t2xd_retail() ? array( 'model' => 'public', 'guest_checkout' => true ) + $values : $values;
};
add_filter( 'option_t2xc_pricing', $t2xd_model );
add_filter( 'default_option_t2xc_pricing', $t2xd_model );
unset( $t2xd_model );

/**
 * Is the Core pricing module missing or switched off?
 *
 * @return bool
 */
function t2xd_no_pricing_module() {
	return ! function_exists( 'theme2exsel_core_pricing_withheld' );
}

add_action(
	'admin_notices',
	function () {
		if ( '' !== t2xd_design() && t2xd_no_pricing_module() && current_user_can( 'activate_plugins' ) ) {
			echo '<div class="notice notice-error"><p>' . esc_html__( 'This design needs the theme2exsel Core plugin with its Pricing module switched on. A quote-only shop stays closed to visitors until then.', 'theme2exsel-designs' ) . '</p></div>';
		}
	}
);

// Quote only without that module: shoppers still get no price from WooCommerce. Core loads its modules on this hook.
add_action( 'after_setup_theme', 't2xd_withhold_without_core', 99 );

/**
 * Blank the price getters on a quote-only shop that has no Core pricing module.
 */
function t2xd_withhold_without_core() {
	if ( ! t2xd_quote_only() || ! t2xd_no_pricing_module() ) {
		return;
	}
	foreach ( array( 'product_get_price', 'product_get_regular_price', 'product_get_sale_price', 'product_variation_get_price', 'product_variation_get_regular_price', 'product_variation_get_sale_price', 'variation_prices_price', 'variation_prices_regular_price', 'variation_prices_sale_price' ) as $t2xd_hook ) {
		add_filter(
			'woocommerce_' . $t2xd_hook,
			function ( $value ) {
				$staff = ( is_admin() && ! wp_doing_ajax() ) || wp_doing_cron() || ( defined( 'WP_CLI' ) && WP_CLI ) || ( did_action( 'set_current_user' ) && current_user_can( 'edit_products' ) );
				return $staff ? $value : '';
			},
			PHP_INT_MAX
		);
	}
	add_filter(
		'woocommerce_get_variation_prices_hash',
		function ( $hash ) {
			return array_merge( (array) $hash, array( 't2xd-trade', current_user_can( 'edit_products' ) ) );
		}
	);
	// Those getters do not cover price ranges, filters and sorting, which WooCommerce reads straight from a table in
	// many places. So until the module is back, the shop is closed to everybody but staff.
	add_action( 'template_redirect', 't2xd_close_shop', -1000 );
	add_filter( 'rest_pre_dispatch', 't2xd_close_rest', 99 );
}

/**
 * Show shoppers a short "back soon" page instead of the shop.
 */
function t2xd_close_shop() {
	if ( current_user_can( 'edit_products' ) ) {
		return;
	}
	nocache_headers();
	header( 'Retry-After: 3600' );
	wp_die( esc_html__( 'This shop is being updated. Please come back soon.', 'theme2exsel-designs' ), esc_html( get_bloginfo( 'name' ) ), array( 'response' => 503 ) );
}

/**
 * Refuse shoppers' API requests for the same reason.
 *
 * @param mixed $result Earlier answer.
 * @return mixed
 */
function t2xd_close_rest( $result ) {
	if ( ! defined( 'REST_REQUEST' ) || ! REST_REQUEST || current_user_can( 'edit_products' ) ) {
		return $result;
	}
	return new WP_Error( 't2xd_closed', __( 'This shop is being updated. Please come back soon.', 'theme2exsel-designs' ), array( 'status' => 503 ) );
}

add_filter( 'theme2exsel_guest_can_buy', function ( $can ) {
	return t2xd_retail() && t2xd_no_pricing_module() ? 'yes' === get_option( 'woocommerce_enable_guest_checkout' ) : $can;
} );

add_filter( 'theme2exsel_show_prices', function ( $show ) {
	return t2xd_quote_only() ? false : $show;
}, 99 );

/**
 * The price HTML, '' when the parent would not show a price (off, unpriced, zero).
 *
 * @param WC_Product $product Product.
 * @param string     $context listing|buybox.
 * @return string Safe HTML.
 */
function t2xd_price( $product, $context = 'listing' ) {
	return theme2exsel_show_prices() && theme2exsel_product_has_price( $product, $context ) ? theme2exsel_render_price( $product, $context ) : '';
}

// Quote only shops sell nothing online; a retail product without a positive price cannot be bought either.
foreach ( array( 'woocommerce_is_purchasable', 'woocommerce_variation_is_purchasable' ) as $t2xd_hook ) {
	add_filter(
		$t2xd_hook,
		function ( $purchasable, $product ) {
			if ( t2xd_quote_only() ) {
				return false;
			}
			return t2xd_retail() && ! $product->is_type( 'variable' ) && (float) $product->get_price() <= 0 ? false : $purchasable;
		},
		99,
		2
	);
}
unset( $t2xd_hook );

// A retail shop has no quote route.
add_filter(
	'theme2exsel_product_enquiry_url',
	function ( $url, $product = null, $kind = '' ) {
		return t2xd_retail() && 'quote' === $kind ? '' : $url;
	},
	99,
	3
);

// Consumer wording: the parent speaks to trade buyers. English shops only; other languages keep their own pack.
foreach ( array( 'theme2exsel', 'theme2exsel-core' ) as $t2xd_domain ) {
	add_filter(
		'gettext_' . $t2xd_domain,
		function ( $translation, $text ) {
			static $words = null;
			if ( ! t2xd_retail() || 0 !== strpos( determine_locale(), 'en' ) ) {
				return $translation;
			}
			if ( null === $words ) {
				$words = array();   // the list itself is translated: no re-entry.
				$words = require __DIR__ . '/wording.php';
			}
			return isset( $words[ $text ] ) ? $words[ $text ] : $translation;
		},
		10,
		2
	);
}
unset( $t2xd_domain );

// The basket and checkout name the company that sells, not the site.
add_filter(
	'gettext_theme2exsel',
	function ( $translation, $text ) {
		if ( '' === t2xd_design() || ! in_array( $text, array( 'You are buying from %1$s. Questions: %2$s.', 'You are buying from %s.' ), true ) ) {
			return $translation;
		}
		$company = trim( (string) get_theme_mod( 't2xd_company', '' ) );
		return '' === $company ? $translation : str_replace( array( '%1$s', '%s' ), str_replace( '%', '%%', $company ), $translation );
	},
	20,
	2
);

// Quote only: no offer in structured data.
add_filter(
	'woocommerce_structured_data_product',
	function ( $data ) {
		if ( t2xd_quote_only() ) {
			unset( $data['offers'] );
		}
		return $data;
	},
	99
);

/**
 * Latest visible products, featured first.
 *
 * @param int $limit How many.
 * @return WC_Product[]
 */
function t2xd_products( $limit ) {
	if ( ! function_exists( 'wc_get_products' ) ) {
		return array();
	}
	$base     = array( 'status' => 'publish', 'visibility' => 'catalog', 'orderby' => 'date', 'order' => 'DESC' );
	$want     = $limit;
	$limit    = 3 * $limit;   // some may fail the parent's title check and are dropped below.
	$featured = wc_get_products( $base + array( 'featured' => true, 'limit' => $limit ) );
	$ids      = array_map(
		function ( $p ) {
			return $p->get_id();
		},
		$featured
	);
	if ( count( $featured ) < $limit ) {
		$featured = array_merge( $featured, wc_get_products( $base + array( 'limit' => $limit - count( $featured ), 'exclude' => $ids ) ) );
	}
	return array_slice( array_values( array_filter( $featured, 'theme2exsel_product_listable' ) ), 0, $want );
}

/**
 * One product card.
 *
 * @param WC_Product $product Product.
 */
function t2xd_card( $product ) {
	$url = get_permalink( $product->get_id() );
	echo '<li><a href="' . esc_url( $url ) . '" tabindex="-1" aria-hidden="true">' . theme2exsel_product_image_html( $product, 'woocommerce_single', '(max-width:800px) 50vw, 300px' ) . '</a>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
	echo '<h3><a href="' . esc_url( $url ) . '">' . esc_html( theme2exsel_product_title( $product ) ) . '</a></h3>';
	echo wp_kses_post( t2xd_price( $product ) . t2xd_moq_html( $product ) );
	if ( t2xd_quote_only() ) {
		echo theme2exsel_quote_button_html( $product, array( 'row' => true ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
	} else {
		echo '<a class="btn btn--primary" href="' . esc_url( $url ) . '">' . esc_html__( 'View product', 'theme2exsel-designs' ) . '</a>';
	}
	echo '</li>';
}

/**
 * A grid of product cards; nothing when empty.
 *
 * @param WC_Product[] $products Products.
 * @param string       $heading  Heading.
 */
function t2xd_grid( $products, $heading ) {
	if ( ! $products ) {
		return;
	}
	echo '<h2>' . esc_html( $heading ) . '</h2>';
	echo t2xd_retail() && theme2exsel_show_prices() ? '<p class="t2xd-delivery">' . esc_html( t2xd_delivery() ) . '</p>' : '';
	echo '<ul class="t2xd-grid">';
	array_map( 't2xd_card', $products );
	echo '</ul>';
}

/**
 * Department links.
 *
 * @param string $class List class.
 */
function t2xd_departments( $class = 't2xd-chips' ) {
	$terms = get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => true, 'parent' => 0, 'number' => 10, 'exclude' => array( (int) get_option( 'default_product_cat' ) ) ) );
	if ( is_wp_error( $terms ) || ! $terms ) {
		return;
	}
	echo '<ul class="' . esc_attr( $class ) . '">';
	foreach ( $terms as $term ) {
		$link  = get_term_link( $term );
		$label = theme2exsel_term_label( $term );
		if ( is_wp_error( $link ) || '' === $label ) {
			continue;
		}
		echo '<li><a href="' . esc_url( $link ) . '">' . esc_html( $label ) . '</a></li>';
	}
	echo '</ul>';
}

/**
 * Names of a product's own terms.
 *
 * @param WC_Product $product  Product.
 * @param string     $taxonomy product_cat|product_tag.
 * @param int        $limit    How many.
 * @return string[]
 */
function t2xd_term_names( $product, $taxonomy, $limit = 3 ) {
	$default = (int) get_option( 'default_product_cat' );
	$names   = array();
	foreach ( (array) wc_get_product_terms( $product->get_id(), $taxonomy, array( 'orderby' => 'name' ) ) as $term ) {
		if ( $term instanceof WP_Term && ( 'product_cat' !== $taxonomy || $term->term_id !== $default ) ) {
			$names[] = wp_strip_all_tags( theme2exsel_term_label( $term ) ); // '' when the parent's content gate rejects it.
		}
	}
	return array_slice( array_values( array_filter( $names ) ), 0, $limit );
}

/**
 * One feed tile: tall image, then category, title, a line from the product's own tags and "See it".
 *
 * @param WC_Product $product Product.
 */
function t2xd_feed_tile( $product ) {
	$url  = get_permalink( $product->get_id() );
	$cat  = t2xd_term_names( $product, 'product_cat', 1 );
	$tags = t2xd_term_names( $product, 'product_tag', 3 );
	$name = theme2exsel_product_title( $product );
	echo '<li class="t2xd-tile">' . theme2exsel_product_image_html( $product, 'woocommerce_single', '(max-width:759px) 50vw, (max-width:1023px) 33vw, 25vw' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
	echo '<div class="t2xd-tile__body">';
	echo $cat ? '<span class="t2xd-tile__cat">' . esc_html( $cat[0] ) . '</span>' : '';
	echo '<h3>' . esc_html( $name ) . '</h3>';
	echo $tags ? '<p>' . esc_html( implode( ' · ', $tags ) ) . '</p>' : '';
	echo wp_kses_post( t2xd_price( $product ) . t2xd_moq_html( $product ) );
	/* translators: %s: product name, read out by screen readers. */
	echo '<a class="t2xd-tile__link" href="' . esc_url( $url ) . '" aria-label="' . esc_attr( sprintf( __( 'See %s', 'theme2exsel-designs' ), $name ) ) . '">' . esc_html__( 'See it', 'theme2exsel-designs' ) . '</a>';
	echo '</div></li>';
}

/**
 * The "Shop by category" strip; nothing when the shop has no categories.
 */
function t2xd_feed_categories() {
	$terms = get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => true, 'parent' => 0, 'number' => 14, 'exclude' => array( (int) get_option( 'default_product_cat' ) ) ) );
	if ( is_wp_error( $terms ) || ! $terms ) {
		return;
	}
	echo '<section class="t2xd-strip" aria-labelledby="t2xd-strip-h"><h2 id="t2xd-strip-h">' . esc_html__( 'Shop by category', 'theme2exsel-designs' ) . '</h2><ul class="t2xd-chips">';
	foreach ( $terms as $term ) {
		$link  = get_term_link( $term );
		$label = theme2exsel_term_label( $term );
		if ( is_wp_error( $link ) || '' === $label ) {
			continue;
		}
		echo '<li><a href="' . esc_url( $link ) . '">' . esc_html( $label ) . '</a></li>';
	}
	echo '</ul></section>';
}

/**
 * Related products from the same categories.
 *
 * @param WC_Product $product Product.
 * @param int        $limit   How many.
 * @return WC_Product[]
 */
function t2xd_related( $product, $limit ) {
	$found = array_filter( array_filter( array_map( 'wc_get_product', wc_get_related_products( $product->get_id(), $limit ) ) ), 'theme2exsel_product_listable' );
	$seen  = array( $product->get_id() );
	foreach ( $found as $item ) {
		$seen[] = $item->get_id();
	}
	foreach ( count( $found ) < $limit ? t2xd_products( $limit + count( $seen ) ) : array() as $item ) {
		if ( count( $found ) < $limit && ! in_array( $item->get_id(), $seen, true ) ) {
			$found[] = $item;
		}
	}
	return $found;
}

/**
 * The product description after the parent's content gate.
 *
 * @return string Safe HTML.
 */
function t2xd_description() {
	$html = theme2exsel_dmcc_clean_html( apply_filters( 'the_content', get_the_content() ) ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core filter.
	return '' === trim( wp_strip_all_tags( $html ) ) ? '' : $html;
}

/**
 * The parent's specification tables and product videos; nothing when the product has none.
 *
 * @param WC_Product $product Product.
 */
function t2xd_specs( $product ) {
	$specs  = theme2exsel_v2_spec_tables( $product, theme2exsel_pdp_spec_groups( $product ) );
	$videos = theme2exsel_v2_videos( theme2exsel_pdp_videos( $product ), theme2exsel_product_brand( $product ), (string) wp_get_attachment_image_url( $product->get_image_id(), 'large' ) );
	echo '' === $specs ? '' : '<h2>' . esc_html__( 'Product information', 'theme2exsel-designs' ) . '</h2>' . $specs; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the parent builder.
	echo $videos; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the parent builder.
}

/**
 * The parent's photo gallery (thumbnails, zoom, count).
 *
 * @param WC_Product $product Product.
 */
function t2xd_gallery( $product ) {
	echo theme2exsel_pdp_gallery_html( theme2exsel_pdp_images( $product ), $product ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the parent builder.
}

/**
 * Availability in plain words.
 *
 * @param WC_Product $product Product.
 * @return string
 */
function t2xd_stock( $product ) {
	if ( 'onbackorder' === $product->get_stock_status() || ( $product->is_in_stock() && $product->is_on_backorder( 1 ) ) ) {
		return __( 'Available on back order', 'theme2exsel-designs' );
	}
	return $product->is_in_stock() ? __( 'In stock', 'theme2exsel-designs' ) : __( 'Out of stock', 'theme2exsel-designs' );
}

/**
 * What the shown price leaves out, for an online shop.
 *
 * @param WC_Product|null $product Product; null for a list.
 * @return string
 */
function t2xd_delivery( $product = null ) {
	if ( $product && theme2exsel_product_delivery_included( $product ) ) {
		return __( 'Delivery is included in the price.', 'theme2exsel-designs' );
	}
	return __( 'Any delivery charge is added at checkout.', 'theme2exsel-designs' );
}

/**
 * The delivery note beside a single price on the home page; nothing when that price is not shown.
 *
 * @param WC_Product $product Product.
 */
function t2xd_hero_delivery( $product ) {
	if ( t2xd_retail() && '' !== t2xd_price( $product ) ) {
		echo '<p class="t2xd-delivery">' . esc_html( t2xd_delivery( $product ) ) . '</p>';
	}
}

/**
 * Online shops with a minimum order: the minimum, and what that many cost, under the unit price.
 * Shown only for one all-inclusive price, so the total carries the same label as the price.
 *
 * @param WC_Product $product Product.
 * @param string     $context listing|buybox.
 * @return string HTML, or '' when there is no minimum above 1 or no single all-inclusive price.
 */
function t2xd_moq_html( $product, $context = 'listing' ) {
	if ( ! t2xd_retail() || ! function_exists( 'theme2exsel_catv2_min_order' ) || '' === t2xd_price( $product, $context ) ) {
		return '';
	}
	$min = theme2exsel_catv2_min_order( $product );
	if ( $min < 2 ) {
		return '';
	}
	$view  = theme2exsel_price_view( $product, $context );
	$gross = array_values( (array) ( isset( $view['gross'] ) ? $view['gross'] : array() ) );
	$tag   = 'buybox' === $context ? 'p' : 'span';
	/* translators: %s: minimum order quantity */
	$html = '<' . $tag . ' class="t2xd-moq"><span>' . esc_html( sprintf( __( 'Minimum order: %s', 'theme2exsel-designs' ), number_format_i18n( $min ) ) ) . '</span>';
	if ( 'price' === $view['state'] && 'all_inclusive' === $view['presentation'] && 1 === count( $gross ) && (float) $gross[0] > 0 ) {
		$total = number_format( round( (float) $gross[0] * $min, (int) $view['decimals'] ), (int) $view['decimals'], '.', '' );
		/* translators: 1: minimum order quantity, 2: price for that many, 3: price label such as incl. VAT */
		$html .= ' <span>' . sprintf( esc_html__( '%1$s for %2$s', 'theme2exsel-designs' ), theme2exsel_format_money( $total, $view['currency'], $view['decimals'] ), esc_html( number_format_i18n( $min ) ) ) . ' <small class="woocommerce-price-suffix">' . esc_html( theme2exsel_total_price_label() ) . '</small></span>';
	}
	return $html . '</' . $tag . '>';
}

/**
 * The parent's smaller sections: box contents, documents, safety and compliance, care, licence, warranty and returns.
 *
 * @param WC_Product $product Product.
 */
function t2xd_more( $product ) {
	$parts = function_exists( 'theme2exsel_m360_sections' ) ? array_filter( theme2exsel_m360_sections( $product ) ) : array();
	$box   = array_filter( array_map( 'theme2exsel_dmcc_clean', array_map( 'strval', theme2exsel_json_meta( $product->get_id(), 'ff_box_contents' ) ) ) );
	$docs  = '';
	foreach ( theme2exsel_pdp_documents( $product ) as $doc ) {
		$docs .= '<li><a href="' . esc_url( $doc['href'] ) . '" rel="noopener">' . esc_html( $doc['label'] ) . '</a> ' . esc_html( $doc['meta'] ) . '</li>';
	}
	if ( '' !== $docs ) {
		$parts['docs'] = theme2exsel_pdp_section( 'docs', esc_html__( 'Product guides & documents', 'theme2exsel-designs' ), '<ul>' . $docs . '</ul>' );
	}
	if ( $box ) {
		$parts['box'] = theme2exsel_pdp_section( 'box', esc_html__( 'What’s in the box', 'theme2exsel-designs' ), '<ul><li>' . implode( '</li><li>', array_map( 'esc_html', array_map( 'wp_strip_all_tags', $box ) ) ) . '</li></ul>' );
	}
	$lines = theme2exsel_v2_lines( $parts, array( 'box', 'docs', 'compliance', 'sustainability', 'care', 'security', 'licence' ) );
	echo $lines['html'] . ( isset( $parts['trust'] ) ? $parts['trust'] : '' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above and in the parent builders.
	theme2exsel_context_legal_links( array( 'product_info', 'delivery', 'returns', 'international', 'terms' ) );
}

/**
 * A home page with no products yet: its heading and the departments.
 */
function t2xd_empty_home() {
	echo '<h1>' . esc_html( theme2exsel_site_name() ) . '</h1>';
	t2xd_departments();
}

/**
 * Buy controls, or a plain note when the product cannot be bought.
 *
 * @param WC_Product $product Product.
 */
function t2xd_buy( $product ) {
	if ( t2xd_quote_only() ) {
		echo '<div id="col-buybox" class="t2xd-quote"><p>' . esc_html__( 'Price on enquiry. Choose a quantity and ask for a quote.', 'theme2exsel-designs' ) . '</p>'
			. '<label for="t2xd-qty">' . esc_html__( 'Quantity', 'theme2exsel-designs' ) . '</label><input id="t2xd-qty" type="number" min="1" value="1">'
			. theme2exsel_quote_button_html( $product, array( 'qty_from' => 't2xd-qty' ) ) . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the parent builder.
		return;
	}
	// Grouped and external products are never "purchasable" themselves; their own form handles buying.
	if ( '' !== t2xd_price( $product ) && ( $product->is_purchasable() || $product->is_type( array( 'grouped', 'external' ) ) ) ) {
		echo '<p class="t2xd-delivery">' . esc_html( t2xd_delivery( $product ) ) . '</p>';
		echo '<div id="col-buybox" class="bb__cart">';
		woocommerce_template_single_add_to_cart();
		echo '</div>';
		return;
	}
	echo '<p id="col-buybox">' . esc_html__( 'This product is not available to order online yet.', 'theme2exsel-designs' ) . '</p>';
}

// A part number that a spreadsheet turned into "8.81E+12" is not a part number: never show it to a shopper.
add_filter(
	'woocommerce_product_get_sku',
	function ( $sku ) {
		$page_view = ! is_admin() && ! wp_doing_ajax() && ! wp_doing_cron() && ! ( defined( 'REST_REQUEST' ) && REST_REQUEST ) && ! ( defined( 'WP_CLI' ) && WP_CLI );
		return $page_view && '' !== t2xd_design() && preg_match( '/^\d(?:\.\d+)?E\+\d+$/i', (string) $sku ) ? '' : $sku;
	}
);

/**
 * Forms of the current page. The parent's text check removes scripts and inputs, so a form printed inside the page
 * text comes out as plain text. The finished form is therefore taken out of the text and printed whole after it.
 *
 * @param string $key  Marker of the form ('' returns and empties the list).
 * @param string $html Finished form.
 * @return string[]
 */
function t2xd_forms( $key = '', $html = '' ) {
	static $forms = array();
	if ( '' !== $key ) {
		$forms[ $key ] = $html;   // the text may be rendered twice (for example for a description tag): one form.
		return $forms;
	}
	$out   = $forms;
	$forms = array();
	return $out;
}

/**
 * Finished forms by the marker that holds their place in the page text.
 *
 * @param string $marker Marker ('' only returns the list).
 * @param string $html   Finished form.
 * @return string[]
 */
function t2xd_form_markers( $marker = '', $html = '' ) {
	static $markers = array();
	if ( '' !== $marker ) {
		$markers[ $marker ] = $html;
	}
	return $markers;
}

// The marker stays in the text until all shortcodes have run, so conditions around the form (members only) decide.
add_filter(
	'do_shortcode_tag',
	function ( $output, $tag, $attr, $m ) {
		if ( '' === t2xd_design() || ! in_array( $tag, array( 'metform', 'contact-form-7', 'wpforms', 'fluentform', 'gravityform', 's15_public_calculator' ), true ) ) {
			return $output;
		}
		if ( is_admin() || ! doing_filter( 'the_content' ) || ! is_page() || ! in_the_loop() || ! is_main_query() ) {
			return $output;
		}
		$marker = 't2xdform' . wp_hash( $m[0] ) . 'x';
		t2xd_form_markers( $marker, $output );
		return $marker;
	},
	99,
	4
);
add_filter(
	'the_content',
	function ( $content ) {
		foreach ( t2xd_form_markers() as $marker => $html ) {
			if ( false !== strpos( (string) $content, $marker ) ) {
				$content = str_replace( $marker, '', $content );
				t2xd_forms( $marker, $html );
			}
		}
		return preg_replace( '/t2xdform[0-9a-f]{32}x/', '', (string) $content );   // a marker from cached text has no form.
	},
	PHP_INT_MAX
);

/**
 * The waiting forms as HTML.
 *
 * @return string
 */
function t2xd_forms_html() {
	$html = '';
	foreach ( t2xd_forms() as $form ) {
		$html .= '<div class="t2xd-form">' . $form . '</div>';
	}
	return $html;
}

// wp_link_pages() is the first thing page.php prints after the page text.
add_filter(
	'wp_link_pages',
	function ( $output ) {
		return is_page() && ! is_front_page() ? $output . t2xd_forms_html() : $output;
	}
);

// One plain line under the footer, set per shop: for example that the shop is independent of a platform it names.
add_action(
	'wp_footer',
	function () {
		$note = trim( (string) get_theme_mod( 't2xd_footer_note', '' ) );
		if ( '' !== $note && '' !== t2xd_design() ) {
			echo '<p class="t2xd-disclaimer">' . esc_html( $note ) . '</p>';
		}
	},
	1
);

// Page text may name the shop as {{site_name}}; it shows the Site Title, so a rename changes every page at once.
add_filter(
	'the_content',
	function ( $content ) {
		return false === strpos( (string) $content, '{{site_name}}' ) ? $content : str_replace( '{{site_name}}', esc_html( get_bloginfo( 'name' ) ), $content );
	},
	9
);

// Layouts that print no page links (legal pages, translated home pages) get their forms above the footer.
add_action(
	'get_footer',
	function () {
		echo t2xd_forms_html(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- form plugin output.
	}
);

/**
 * A new design or selling mode changes who sees prices: cached pages must not keep the old answer.
 *
 * @param mixed $old   Old theme settings.
 * @param mixed $value New theme settings.
 */
function t2xd_purge_on_change( $old, $value ) {
	foreach ( array( 't2xd_design', 't2xd_selling' ) as $name ) {
		$before = is_array( $old ) && isset( $old[ $name ] ) ? $old[ $name ] : '';
		$after  = is_array( $value ) && isset( $value[ $name ] ) ? $value[ $name ] : '';
		if ( $before !== $after ) {
			t2xd_purge();
			return;
		}
	}
}
add_action( 'update_option_theme_mods_' . get_stylesheet(), 't2xd_purge_on_change', 10, 2 );
add_action(
	'add_option_theme_mods_' . get_stylesheet(),
	function ( $option, $value ) {
		t2xd_purge_on_change( array(), $value );
	},
	10,
	2
);
add_action( 'after_switch_theme', 't2xd_purge', 20, 0 );
add_action( 'switch_theme', 't2xd_purge', 20, 0 );

/**
 * Empty the page caches the Core plugin knows; without Core, only the object cache.
 */
function t2xd_purge() {
	if ( function_exists( 'theme2exsel_core_purge_page_caches' ) ) {
		theme2exsel_core_purge_page_caches( 't2xd_design' );
		return;
	}
	wp_cache_flush();
}

// The parent keeps its settings (logo, enquiry address, terms) per theme: bring them along the first time.
add_action(
	'after_switch_theme',
	function ( $old_name, $old_theme = null ) {
		$mods = $old_theme instanceof WP_Theme && 'theme2exsel' === $old_theme->get_stylesheet() ? get_option( 'theme_mods_theme2exsel' ) : array();
		foreach ( is_array( $mods ) ? $mods : array() as $name => $value ) {
			if ( is_string( $name ) && ! in_array( $name, array( 'sidebars_widgets', 'custom_css_post_id' ), true ) && null === get_theme_mod( $name, null ) ) {
				set_theme_mod( $name, $value );
			}
		}
	},
	10,
	2
);

// Online mode: the shop's own words after an all-inclusive price (the parent's default is "total price").
add_filter(
	'gettext_theme2exsel',
	function ( $translation, $text ) {
		if ( 'total price' !== $text || '' === t2xd_design() || ! t2xd_retail() ) {
			return $translation;
		}
		$label = trim( (string) get_theme_mod( 't2xd_price_label', '' ) );
		return '' === $label ? $translation : $label;
	},
	10,
	2
);
