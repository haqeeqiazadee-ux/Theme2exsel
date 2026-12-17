<?php
/**
 * theme2exsel Designs: three storefront designs on the theme2exsel parent.
 *
 * Settings (Appearance > Customise > Design):
 *   t2xd_design    '' (parent look) | 'trade' | 'shopfront' | 'finds'
 *   t2xd_colourway 'berry' | 'aqua' (finds only)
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
	return in_array( $design, array( 'trade', 'shopfront', 'finds' ), true ) ? $design : '';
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
			't2xd_design'    => array( __( 'Design', 'theme2exsel-designs' ), 'select', '', array( '' => __( 'theme2exsel default', 'theme2exsel-designs' ), 'trade' => __( 'Trade desk (quote only)', 'theme2exsel-designs' ), 'shopfront' => __( 'Shopfront', 'theme2exsel-designs' ), 'finds' => __( 'Finds', 'theme2exsel-designs' ) ) ),
			't2xd_colourway' => array( __( 'Finds colours', 'theme2exsel-designs' ), 'select', 'berry', array( 'berry' => __( 'Berry and yellow', 'theme2exsel-designs' ), 'aqua' => __( 'Black and aqua', 'theme2exsel-designs' ) ) ),
			't2xd_seller'    => array( __( 'Seller line', 'theme2exsel-designs' ), 'text', '', array() ),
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

/**
 * Is the active design a retail shop (guests buy, all-inclusive prices, no trade wording)?
 *
 * @return bool
 */
function t2xd_retail() {
	return in_array( t2xd_design(), array( 'shopfront', 'finds' ), true );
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

add_filter( 'theme2exsel_guest_can_buy', function ( $can ) {
	return t2xd_retail() ? true : $can;
} );

add_filter( 'theme2exsel_show_prices', function ( $show ) {
	return 'trade' === t2xd_design() ? false : $show;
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
			if ( 'trade' === t2xd_design() ) {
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

// Consumer wording: the parent speaks to trade buyers.
add_filter(
	'gettext_theme2exsel',
	function ( $translation, $text ) {
		if ( ! t2xd_retail() || $translation !== $text ) {
			return $translation;
		}
		static $words = null;
		if ( null === $words ) {
			$words = array();   // the list itself is translated: no re-entry.
			$words = require __DIR__ . '/wording.php';
		}
		return isset( $words[ $text ] ) ? $words[ $text ] : $translation;
	},
	10,
	2
);

// Quote only: no offer in structured data, no basket or checkout pages.
add_filter(
	'woocommerce_structured_data_product',
	function ( $data ) {
		if ( 'trade' === t2xd_design() ) {
			unset( $data['offers'] );
		}
		return $data;
	},
	99
);

add_action(
	'template_redirect',
	function () {
		if ( 'trade' === t2xd_design() && function_exists( 'is_cart' ) && ( is_cart() || is_checkout() ) ) {
			wp_safe_redirect( home_url( '/' ) );
			exit;
		}
	}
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
	echo wp_kses_post( t2xd_price( $product ) );
	if ( 'trade' === t2xd_design() ) {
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
	echo '<h2>' . esc_html( $heading ) . '</h2><ul class="t2xd-grid">';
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
		echo '<li><a href="' . esc_url( get_term_link( $term ) ) . '">' . esc_html( $term->name ) . '</a></li>';
	}
	echo '</ul>';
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
 * Buy controls, or a plain note when the product cannot be bought.
 *
 * @param WC_Product $product Product.
 */
function t2xd_buy( $product ) {
	if ( '' !== t2xd_price( $product ) && $product->is_purchasable() ) {
		echo '<div id="t2xd-buy" class="bb__cart">';
		woocommerce_template_single_add_to_cart();
		echo '</div>';
		return;
	}
	echo '<p id="t2xd-buy">' . esc_html__( 'This product is not available to order online yet.', 'theme2exsel-designs' ) . '</p>';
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
 * Form shortcodes found in the page text, kept out of the parent's text check (it removes scripts and inputs, so a
 * form comes out as plain text) and printed whole after the text.
 *
 * @param string|null $add Shortcode to remember; null returns and empties the list.
 * @return string[]
 */
function t2xd_forms( $add = null ) {
	static $forms = array();
	if ( null !== $add ) {
		$forms[] = $add;
		return $forms;
	}
	$out   = $forms;
	$forms = array();
	return $out;
}

add_filter(
	'the_content',
	function ( $content ) {
		if ( '' === t2xd_design() || is_admin() || ! is_page() || ! in_the_loop() || ! is_main_query() ) {
			return $content;
		}
		$tags = array_filter( array( 'metform', 'contact-form-7', 'wpforms', 'fluentform', 'gravityform' ), 'shortcode_exists' );
		if ( ! $tags ) {
			return $content;
		}
		return preg_replace_callback(
			'/' . get_shortcode_regex( $tags ) . '/s',
			function ( $m ) {
				if ( '[' === $m[1] && ']' === $m[6] ) {
					return $m[0];   // escaped [[shortcode]].
				}
				t2xd_forms( $m[0] );
				return '';
			},
			$content
		);
	},
	1
);

/**
 * The remembered forms as HTML.
 *
 * @return string
 */
function t2xd_forms_html() {
	$html = '';
	foreach ( t2xd_forms() as $form ) {
		$html .= '<div class="t2xd-form">' . do_shortcode( $form ) . '</div>';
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
