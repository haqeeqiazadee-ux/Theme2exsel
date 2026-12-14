<?php
/**
 * DMCC / CMA backstops. What the theme never renders: sale flashes, was-prices (<del>),
 * star ratings, review tabs, "best seller" / "deal" badges, rating or popularity sorting,
 * and (by default) any price at all. Prices, when on, come only from the price component
 * (inc/price-presentation.php). See docs/DMCC-compliance.md.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Is this a storefront render (not admin, not REST, not cron)? Admin screens and the REST
 * API keep WooCommerce's own data untouched; only what shoppers see is filtered.
 *
 * @return bool
 */
function theme2exsel_is_storefront() {
	if ( is_admin() && ! wp_doing_ajax() ) {
		return false;
	}
	if ( ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || wp_doing_cron() ) {
		return false;
	}
	return true;
}

/**
 * Unhook WooCommerce's sale flash, rating and review outputs (shop loop and single product).
 */
function theme2exsel_dmcc_unhook() {
	remove_action( 'woocommerce_before_shop_loop_item_title', 'woocommerce_show_product_loop_sale_flash', 10 );
	remove_action( 'woocommerce_before_single_product_summary', 'woocommerce_show_product_sale_flash', 10 );
	remove_action( 'woocommerce_after_shop_loop_item_title', 'woocommerce_template_loop_rating', 5 );
	remove_action( 'woocommerce_single_product_summary', 'woocommerce_template_single_rating', 10 );
	remove_action( 'woocommerce_after_single_product_summary', 'woocommerce_output_product_data_tabs', 10 );
	remove_action( 'woocommerce_after_single_product_summary', 'woocommerce_upsell_display', 15 );
	remove_action( 'woocommerce_after_single_product_summary', 'woocommerce_output_related_products', 20 );
	if ( ! theme2exsel_show_prices() ) {
		remove_action( 'woocommerce_after_shop_loop_item_title', 'woocommerce_template_loop_price', 10 );
		remove_action( 'woocommerce_single_product_summary', 'woocommerce_template_single_price', 10 );
	}
	// WooCommerce's own Product structured data carries offers and ratings; the theme emits
	// its own graph (inc/seo.php) that never carries a rating, and an offer only with prices on.
	if ( theme2exsel_wc_active() && isset( WC()->structured_data ) ) {
		remove_action( 'wp_footer', array( WC()->structured_data, 'output_structured_data' ), 10 );
		remove_action( 'woocommerce_single_product_summary', array( WC()->structured_data, 'generate_product_data' ), 60 );
	}
}
add_action( 'wp', 'theme2exsel_dmcc_unhook', 20 );

add_filter( 'woocommerce_sale_flash', '__return_empty_string', 99 );
add_filter( 'woocommerce_product_get_rating_html', '__return_empty_string', 99 );
add_filter( 'woocommerce_structured_data_product', '__return_empty_array', 99 );
add_filter( 'pre_option_woocommerce_enable_reviews', 'theme2exsel_option_no' );
add_filter( 'pre_option_woocommerce_enable_review_rating', 'theme2exsel_option_no' );

/**
 * "no" for a WooCommerce yes/no option.
 *
 * @return string
 */
function theme2exsel_option_no() {
	return 'no';
}

/**
 * No review tab (defence in depth: the theme's product template renders no tabs).
 *
 * @param array $tabs Tabs.
 * @return array
 */
function theme2exsel_product_tabs( $tabs ) {
	unset( $tabs['reviews'] );
	return $tabs;
}
add_filter( 'woocommerce_product_tabs', 'theme2exsel_product_tabs', 99 );

/**
 * Comments and pings closed on products.
 *
 * @param bool $open    Open.
 * @param int  $post_id Post.
 * @return bool
 */
function theme2exsel_close_product_comments( $open, $post_id ) {
	return ( 'product' === get_post_type( $post_id ) ) ? false : $open;
}
add_filter( 'comments_open', 'theme2exsel_close_product_comments', 99, 2 );
add_filter( 'pings_open', 'theme2exsel_close_product_comments', 99, 2 );

/**
 * A sale price is shown as the one current price: never a struck-through regular price.
 *
 * @param string $price         Formatted HTML.
 * @param mixed  $regular_price Regular.
 * @param mixed  $sale_price    Sale.
 * @return string
 */
function theme2exsel_format_sale_price( $price, $regular_price, $sale_price ) {
	return is_numeric( $sale_price ) ? wc_price( $sale_price ) : wp_strip_all_tags( (string) $sale_price );
}
add_filter( 'woocommerce_format_sale_price', 'theme2exsel_format_sale_price', 99, 3 );

/**
 * Shoppers never see a product flagged "on sale" (no badge, no sale class, no was-price path).
 *
 * @param bool $on_sale On sale.
 * @return bool
 */
function theme2exsel_is_on_sale( $on_sale ) {
	return theme2exsel_is_storefront() ? false : $on_sale;
}
add_filter( 'woocommerce_product_is_on_sale', 'theme2exsel_is_on_sale', 99 );

/**
 * Price HTML a shopper sees: nothing while prices are off or nothing authoritative can be
 * rendered; otherwise the price in its destination's presentation from the price component
 * (inc/price-presentation.php: net + VAT for GB and NL, one total price elsewhere, US sales
 * tax for the US). WooCommerce's own price HTML, which can carry a struck-through regular
 * price, is not used, so the visible price always equals the Product Offer in the JSON-LD
 * (inc/seo.php reads the same view).
 *
 * @param string     $html    Price HTML.
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_price_html( $html, $product ) {
	if ( ! theme2exsel_is_storefront() ) {
		return $html;
	}
	if ( ! $product instanceof WC_Product ) {
		return '';
	}
	if ( ! theme2exsel_page_is_priced() ) {
		return theme2exsel_price_enquiry_html();
	}
	return theme2exsel_price_or_enquiry_html( $product, 'listing' );
}
// Last word on the storefront price (2026-11-11): the Tier Pricing Table plugin's CatalogPricesService also
// filters this hook at 99, after the theme, and turned every unpriced product into "£0.00 excl. VAT".
add_filter( 'woocommerce_get_price_html', 'theme2exsel_price_html', 100000, 2 );

/**
 * The suffix after a price for a presentation: "excl. VAT", the localisable total-price label,
 * or "plus applicable sales tax".
 *
 * @param string $presentation net_plus_vat|all_inclusive|us_tax_breakdown.
 * @return string HTML ('' for an unknown presentation).
 */
function theme2exsel_presentation_suffix_html( $presentation ) {
	switch ( $presentation ) {
		case 'net_plus_vat':
			$label = __( 'excl. VAT', 'theme2exsel' );
			break;
		case 'all_inclusive':
			$label = theme2exsel_total_price_label();
			break;
		case 'us_tax_breakdown':
			$label = __( 'plus applicable sales tax', 'theme2exsel' );
			break;
		default:
			return '';
	}
	return ' <small class="woocommerce-price-suffix">' . esc_html( $label ) . '</small>';
}

/**
 * WooCommerce's price suffix, where it is still used, follows the destination's presentation
 * when the store sets no suffix of its own.
 *
 * @param string $suffix Suffix HTML.
 * @return string
 */
function theme2exsel_price_suffix( $suffix ) {
	if ( '' !== trim( (string) $suffix ) || ! theme2exsel_tax_enabled() ) {
		return $suffix;
	}
	return theme2exsel_presentation_suffix_html( theme2exsel_current_presentation() );
}
add_filter( 'woocommerce_get_price_suffix', 'theme2exsel_price_suffix', 99 );

/**
 * Sorting: no rating or popularity sort (social proof); no price sort while prices are off.
 *
 * @param array $options Orderby options.
 * @return array
 */
function theme2exsel_catalog_orderby( $options ) {
	unset( $options['rating'], $options['popularity'] );
	if ( ! theme2exsel_show_prices() ) {
		unset( $options['price'], $options['price-desc'] );
	}
	return $options;
}
add_filter( 'woocommerce_catalog_orderby', 'theme2exsel_catalog_orderby', 99 );
add_filter( 'woocommerce_default_catalog_orderby_options', 'theme2exsel_catalog_orderby', 99 );

/**
 * A default or requested sort the theme does not offer falls back to the store's own order.
 *
 * @param string $orderby Orderby.
 * @return string
 */
function theme2exsel_default_orderby( $orderby ) {
	$allowed = theme2exsel_catalog_orderby( array_flip( array( 'menu_order', 'date', 'price', 'price-desc', 'title', 'relevance' ) ) );
	return array_key_exists( $orderby, $allowed ) ? $orderby : 'menu_order';
}
add_filter( 'woocommerce_default_catalog_orderby', 'theme2exsel_default_orderby', 99 );

/**
 * Ordering args: a rating / popularity / (prices off) price request is served in the store's order.
 *
 * @param array  $args    Ordering args.
 * @param string $orderby Requested.
 * @return array
 */
function theme2exsel_ordering_args( $args, $orderby = '' ) {
	$blocked = array( 'rating', 'popularity' );
	if ( ! theme2exsel_show_prices() ) {
		$blocked[] = 'price';
		$blocked[] = 'price-desc';
	}
	if ( in_array( (string) $orderby, $blocked, true ) ) {
		return array(
			'orderby'  => 'menu_order title',
			'order'    => 'ASC',
			'meta_key' => '', // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_key
		);
	}
	return $args;
}
add_filter( 'woocommerce_get_catalog_ordering_args', 'theme2exsel_ordering_args', 99, 2 );

/**
 * Rating and review widgets are not offered.
 */
function theme2exsel_unregister_widgets() {
	global $wp_widget_factory;
	if ( ! $wp_widget_factory || ! method_exists( $wp_widget_factory, 'unregister' ) ) {
		return;
	}
	foreach ( array( 'WC_Widget_Top_Rated_Products', 'WC_Widget_Rating_Filter', 'WC_Widget_Recent_Reviews' ) as $widget ) {
		if ( class_exists( $widget ) ) {
			$wp_widget_factory->unregister( $widget );
		}
	}
}
add_action( 'widgets_init', 'theme2exsel_unregister_widgets', 99 );

/**
 * Store-entered free text the theme prints (short descriptions, bullets, summaries, excerpts,
 * category descriptions): the certified gate's scrub_text() (inc/dmcc-gate.php). A sentence
 * that carries money, a discount, a rating, rank, urgency or social proof, or a number that
 * binds to no unit, count noun or identifier, is dropped whole - never rewritten.
 *
 * @param string $text Text or HTML.
 * @return string Plain text (escape on output).
 */
function theme2exsel_dmcc_clean( $text, $locale = null ) {
	$text = html_entity_decode( wp_strip_all_tags( (string) $text ), ENT_QUOTES, 'UTF-8' );
	if ( '' === trim( $text ) ) {
		return '';
	}
	$locale = null === $locale && function_exists( 'theme2exsel_locale_current' ) ? theme2exsel_locale_current() : $locale;
	return theme2exsel_gate_production_scrub( $text, null === $locale ? 'en_GB' : (string) $locale );
}

/**
 * Does one sentence carry a banned concept (the gate's flagged(), after normalisation)?
 *
 * @param string $sentence Sentence.
 * @return bool
 */
function theme2exsel_dmcc_flagged( $sentence, $locale = null ) {
	return ! theme2exsel_dmcc_text_ok( $sentence, $locale );
}

/**
 * The gate's text_is_clean(): no sentence flagged and every number bound.
 *
 * @param string $text Text or HTML.
 * @return bool
 */
function theme2exsel_dmcc_text_ok( $text, $locale = null ) {
	$locale = null === $locale && function_exists( 'theme2exsel_locale_current' ) ? theme2exsel_locale_current() : $locale;
	return theme2exsel_gate_production_text_ok( html_entity_decode( wp_strip_all_tags( (string) $text ), ENT_QUOTES, 'UTF-8' ), null === $locale ? 'en_GB' : (string) $locale );
}

/**
 * A spec / attribute value: is_clean() and value_ok() (a bare measurement is exempt; its row
 * name carries the unit).
 *
 * @param string $value Value.
 * @return bool
 */
function theme2exsel_dmcc_value_ok( $value, $locale = null ) {
	$value = html_entity_decode( wp_strip_all_tags( (string) $value ), ENT_QUOTES, 'UTF-8' );
	$locale = null === $locale && function_exists( 'theme2exsel_locale_current' ) ? theme2exsel_locale_current() : $locale;
	$key = theme2exsel_gate_production_locale_key( null === $locale ? 'en_GB' : (string) $locale );
	if ( 'en_GB' === $key ) {
		// is_clean, not text_ok: text_ok runs the number binder first, which refused every bare measurement before value_ok could exempt it.
		return theme2exsel_gate_is_clean( $value ) && theme2exsel_gate_value_ok( $value );
	}
	return theme2exsel_gate_production_text_ok( $value, (string) $locale );
}

/**
 * A spec / attribute row that names a price, rating, review, rank or MSRP is never shown.
 *
 * @param string $name Row name.
 * @return bool
 */
function theme2exsel_is_tier_d_row( $name ) {
	return (bool) preg_match( '/^\s*(?:price|prices|rating|ratings|review|reviews|rank|ranking|score|msrp|rrp)\b|best\s*sellers?\s*rank|customer\s*reviews?|star\s*rating/i', (string) $name );
}

/**
 * A NAME that is a promotion ("Daily Deals", "Best Sellers", "Clearance").
 *
 * @param string $name Name.
 * @return bool
 */
function theme2exsel_is_promo_name( $name ) {
	return (bool) preg_match( '/\b(?:deals?|best\w*|offers?|sale|bargains?|clearance|trending|popular)\b/i', theme2exsel_gate_norm( (string) $name ) );
}

/**
 * An identity string (product title, category / department / menu name, brand) may render only
 * when it is not a promotion name and passes the certified gate whole. A failing name is never
 * shown scrubbed: the caller leaves the item out or shows a neutral label.
 *
 * @param string   $name  Name.
 * @param string[] $leads This product's own brand / model strings (identifier leads).
 * @return bool
 */
function theme2exsel_identity_ok( $name, $leads = array() ) {
	$name = trim( html_entity_decode( wp_strip_all_tags( (string) $name ), ENT_QUOTES, 'UTF-8' ) );
	// A multiplier claim ("35x faster", "Eight times stronger") is refused for every identity string, which the
	// frozen gate does not do (2026-11-28 live scan: 4 of 13,652 titles match, all private, none published).
	if ( '' === $name || theme2exsel_is_promo_name( $name ) || theme2exsel_identity_has_multiplier( theme2exsel_gate_norm( $name ) ) ) {
		return false;
	}
	$leads = array_map( 'strval', (array) $leads );
	$saved = theme2exsel_gate_leads();
	theme2exsel_gate_leads( $leads );
	$ok = theme2exsel_dmcc_text_ok( $name ) || theme2exsel_identity_own_name_ok( $name, $leads );
	theme2exsel_gate_leads( $saved );
	return $ok;
}

/**
 * Founder ruling 2026-11-28 ("fix it"): a number that is part of the product's own brand or model name
 * ("It's a 10", "Eight & Bob") is a name, not a claim, so the number binder must not withhold it.
 * The whole text must still pass every claim check (theme2exsel_gate_is_clean, which keeps the
 * price-next-to-a-number rule). Then each of this product's own names that holds a number is masked to a
 * neutral word, and what is left must pass the full gate, numbers included. Only the names passed in as
 * this product's leads are masked, and never one that is itself a promotion name or fails a claim check.
 *
 * @param string   $name  Identity string (already decoded and trimmed).
 * @param string[] $leads This product's own brand / model strings.
 * @return bool
 */
function theme2exsel_identity_own_name_ok( $name, $leads ) {
	$fold = static function ( $s ) {
		return (string) preg_replace( '/[\x{2018}\x{2019}\x{02BC}]/u', "'", theme2exsel_gate_norm( (string) $s ) );
	};
	$text = $fold( $name );
	if ( '' === trim( $text ) || ! theme2exsel_gate_is_clean( $text ) ) {
		return false;
	}
	$g      = theme2exsel_gate_res();
	$masked = $text;
	$hit    = false;
	foreach ( $leads as $lead ) {
		$lead = trim( $fold( html_entity_decode( wp_strip_all_tags( (string) $lead ), ENT_QUOTES, 'UTF-8' ) ) );
		if ( (int) preg_match_all( '/./u', $lead ) < 3 || theme2exsel_is_promo_name( $lead ) || ! theme2exsel_gate_is_clean( $lead )
			|| theme2exsel_identity_has_multiplier( $lead ) ) {
			continue;
		}
		$numeric = (bool) preg_match( '/(*UCP)\d/u', $lead );
		foreach ( (array) preg_split( '/(*UCP)\s+/u', $lead, -1, PREG_SPLIT_NO_EMPTY ) as $tok ) {
			$numeric = $numeric || (bool) preg_match( $g['numword'], trim( (string) $tok, ".,:;()\"'&" ) );
		}
		if ( ! $numeric ) {
			continue;
		}
		$re  = '/(*UCP)(?<![\p{L}\p{N}])' . preg_quote( $lead, '/' ) . '(?![\p{L}\p{N}])/iu';
		$new = preg_replace( $re, 'Brand', $masked, -1, $count );
		if ( null !== $new && $count > 0 ) {
			$masked = $new;
			$hit    = true;
		}
	}
	// The multiplier check runs on the text before masking too, so a lead such as "Eight times" or "10 x"
	// can never swallow a claim (Codex PR441-001), and again after masking as a second line of defence.
	return $hit && ! theme2exsel_identity_has_multiplier( $text ) && ! theme2exsel_identity_has_multiplier( $masked )
		&& theme2exsel_dmcc_text_ok( $masked );
}

/**
 * A multiplier claim: a number or number word, then x / × / times, then a comparative ("10x stronger",
 * "Eight times faster", "3 × more"). theme2exsel_identity_ok() refuses it for every identity string, which is
 * stricter than the frozen gate (that gate passes "10x stronger"). A dimension ("10 x 20 cm"), a pack count
 * ("2 x 120 ml") or a part name ("HDMI to 2x Adapter", "3x optischer Zoom") is not one: only a listed
 * comparative after the multiplier counts.
 *
 * @param string $s Normalised text.
 * @return bool
 */
function theme2exsel_identity_has_multiplier( $s ) {
	$g = theme2exsel_gate_res();
	// Separators do not hide the grammar (Codex PR441-002): "10x-stronger", "10x, stronger", "Eight-times-stronger".
	// Every run of punctuation, symbols or whitespace other than "×" splits tokens, and a digit glued to x / × is
	// split from it. A decimal ("1.5x") splits too, which still leaves "5 x <comparative>".
	$flat = (string) preg_replace( '/(*UCP)[^\p{L}\p{N}\x{00d7}]+/u', ' ', (string) $s );
	$flat = (string) preg_replace( '/(*UCP)(\d)([x\x{00d7}])(?=\s|$)/u', '$1 $2', $flat );
	$flat = (string) preg_replace( '/(*UCP)\x{00d7}/u', ' x ', $flat );
	$toks = preg_split( '/(*UCP)\s+/u', $flat, -1, PREG_SPLIT_NO_EMPTY );
	$toks = is_array( $toks ) ? array_values( $toks ) : array();
	for ( $i = 0, $n = count( $toks ); $i + 2 < $n; $i++ ) {
		$num  = $toks[ $i ];
		$mult = strtolower( $toks[ $i + 1 ] );
		$next = strtolower( $toks[ $i + 2 ] );
		if ( ( preg_match( '/(*UCP)^\d+$/u', $num ) || preg_match( $g['numword'], $num ) )
			&& in_array( $mult, array( 'x', "\u{00d7}", 'times' ), true )
			&& preg_match( '/^(?:more|less|better|worse|as|faster|quicker|stronger|longer|brighter|bigger|larger|smaller|lighter|cheaper|louder|quieter|clearer|sharper|higher|lower|greater|wider|easier|safer|cleaner|softer|harder|thicker|thinner|tougher|hotter|cooler|deeper|richer|smoother|healthier|whiter)$/', $next ) ) {
			return true;
		}
	}
	return false;
}

/**
 * A term's name for display, or $fallback when the name fails the identity gate.
 *
 * @param WP_Term|null $term     Term.
 * @param string       $fallback Neutral label ('' = leave the item out).
 * @return string
 */
function theme2exsel_term_label( $term, $fallback = '' ) {
	$name = ( $term && isset( $term->name ) ) ? html_entity_decode( (string) $term->name, ENT_QUOTES, 'UTF-8' ) : '';
	return theme2exsel_identity_ok( $name ) ? $name : $fallback;
}

/**
 * A site-controlled identity string with a neutral fallback.
 *
 * @param string $name     Candidate.
 * @param string $fallback Fallback.
 * @return string
 */
function theme2exsel_display_identity( $name, $fallback = '' ) {
	$name = trim( html_entity_decode( wp_strip_all_tags( (string) $name ), ENT_QUOTES, 'UTF-8' ) );
	return theme2exsel_identity_ok( $name ) ? $name : $fallback;
}

/**
 * Gated store name for headings, metadata, JSON-LD and email-facing strings.
 *
 * @return string
 */
function theme2exsel_site_name() {
	return theme2exsel_display_identity( get_bloginfo( 'name' ), __( 'Trade catalogue', 'theme2exsel' ) );
}

/**
 * Does this product's title pass the identity gate (its own brand and SKU as leads)?
 *
 * @param WC_Product $product Product.
 * @return bool
 */
function theme2exsel_product_title_ok( $product ) {
	static $cache = array();
	if ( ! $product ) {
		return false;
	}
	$id = (int) $product->get_id();
	if ( ! isset( $cache[ $id ] ) ) {
		$cache[ $id ] = theme2exsel_identity_ok( $product->get_name(), array( theme2exsel_product_brand( $product ), (string) $product->get_sku() ) );
	}
	return $cache[ $id ];
}

/**
 * Whether a product may appear in a listing. By default a title that fails the gate is hidden. A store
 * can list such products instead with this filter; they then show theme2exsel_product_title(), so the
 * failed title itself is still never displayed.
 *
 * @param WC_Product $product Product.
 * @return bool
 */
function theme2exsel_product_listable( $product ) {
	if ( ! $product ) {
		return false;
	}
	return theme2exsel_product_title_ok( $product ) || (bool) apply_filters( 'theme2exsel_list_gated_titles', false, $product );
}

/**
 * The product name a page may show: the title when it passes the gate, else the SKU (else the
 * GTIN, else "Product <id>"). Never a scrubbed title.
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_product_title( $product ) {
	if ( ! $product ) {
		return '';
	}
	if ( theme2exsel_product_title_ok( $product ) ) {
		return wp_strip_all_tags( $product->get_name() );
	}
	$sku = trim( (string) $product->get_sku() );
	if ( '' !== $sku ) {
		return $sku;
	}
	$gtin = theme2exsel_product_gtin( $product );
	/* translators: %d: product ID */
	return '' !== $gtin ? $gtin : sprintf( __( 'Product %d', 'theme2exsel' ), (int) $product->get_id() );
}

/**
 * A product whose title fails the gate is hidden from every WooCommerce loop for shoppers.
 *
 * @param bool $visible    Visible.
 * @param int  $product_id Product.
 * @return bool
 */
function theme2exsel_product_is_visible( $visible, $product_id ) {
	if ( ! $visible || ! theme2exsel_is_storefront() || ! theme2exsel_wc_active() ) {
		return $visible;
	}
	$product = wc_get_product( $product_id );
	return $product ? theme2exsel_product_listable( $product ) : $visible;
}
add_filter( 'woocommerce_product_is_visible', 'theme2exsel_product_is_visible', 99, 2 );

/**
 * The document title of a product page uses the display name (the SKU when the title fails).
 *
 * @param string  $title Title.
 * @param WP_Post $post  Post.
 * @return string
 */
function theme2exsel_single_post_title( $title, $post = null ) {
	if ( ! $post || ! isset( $post->ID ) || ! theme2exsel_is_storefront() || ! theme2exsel_wc_active() || 'product' !== get_post_type( $post ) ) {
		return $title;
	}
	$product = wc_get_product( $post->ID );
	return $product ? theme2exsel_product_title( $product ) : $title;
}
add_filter( 'single_post_title', 'theme2exsel_single_post_title', 20, 2 );

/**
 * Store-entered HTML (the product description, category descriptions): sanitised with
 * wp_kses_post() first, then every text node is gated whatever element holds it - p, div, h1,
 * th, span, figcaption, nested blocks alike. An element that holds running text (text plus
 * inline markup) is judged on its whole text: a failing sentence is dropped from plain text, and
 * an element whose failing sentence runs through inline markup is removed whole. Text sitting
 * directly in a block container is gated node by node. Without the DOM extension the whole
 * fragment is reduced to gated plain text (fail closed).
 *
 * @param string $html HTML.
 * @return string
 */
function theme2exsel_dmcc_clean_html( $html ) {
	$html = wp_kses_post( (string) $html );
	if ( '' === trim( $html ) ) {
		return '';
	}
	if ( ! class_exists( 'DOMDocument' ) ) {
		$text = theme2exsel_dmcc_clean( $html );
		return '' !== $text ? '<p>' . esc_html( $text ) . '</p>' : '';
	}
	$doc  = new DOMDocument();
	$prev = libxml_use_internal_errors( true );
	$ok   = $doc->loadHTML( '<?xml encoding="utf-8" ?><div id="t2x-gate-root">' . $html . '</div>', LIBXML_HTML_NOIMPLIED | LIBXML_HTML_NODEFDTD | LIBXML_NONET );
	libxml_clear_errors();
	libxml_use_internal_errors( $prev );
	$root = $ok ? $doc->getElementById( 't2x-gate-root' ) : null;
	if ( ! $root ) {
		$text = theme2exsel_dmcc_clean( $html );
		return '' !== $text ? '<p>' . esc_html( $text ) . '</p>' : '';
	}
	theme2exsel_dmcc_gate_node( $root, true );
	$out = '';
	foreach ( iterator_to_array( $root->childNodes ) as $child ) {
		$out .= $doc->saveHTML( $child );
	}
	return wp_kses_post( $out );
}

/**
 * Inline (phrasing) elements: they carry part of a sentence, so they are judged with their parent.
 *
 * @return string[]
 */
function theme2exsel_dmcc_inline_tags() {
	return array( 'a', 'abbr', 'b', 'bdi', 'bdo', 'br', 'cite', 'code', 'data', 'del', 'dfn', 'em', 'i', 'img', 'ins', 'kbd', 'mark', 'q', 's', 'samp', 'small', 'span', 'strong', 'sub', 'sup', 'time', 'u', 'var', 'wbr' );
}

/**
 * Gate one element in place (see theme2exsel_dmcc_clean_html()).
 *
 * @param DOMElement $el   Element.
 * @param bool       $root The fragment root (never removed).
 */
function theme2exsel_dmcc_gate_node( $el, $root = false ) {
	theme2exsel_dmcc_gate_attributes( $el );
	$inline = theme2exsel_dmcc_inline_tags();
	$block  = false;
	foreach ( $el->childNodes as $c ) {
		if ( XML_ELEMENT_NODE === $c->nodeType && ! in_array( strtolower( $c->nodeName ), $inline, true ) ) {
			$block = true;
			break;
		}
	}
	if ( $block ) {
		// A container with block children: each contiguous run of text and inline elements between
		// them is ONE passage ("Customers <strong>love</strong> this printer.<p>..." is judged as
		// "Customers love this printer."), kept or dropped together; block children on their own.
		$run = array();
		foreach ( array_merge( iterator_to_array( $el->childNodes ), array( null ) ) as $c ) {
			$phrasing = $c && ( XML_TEXT_NODE === $c->nodeType || ( XML_ELEMENT_NODE === $c->nodeType && in_array( strtolower( $c->nodeName ), $inline, true ) ) );
			if ( $phrasing ) {
				$run[] = $c;
				continue;
			}
			theme2exsel_dmcc_gate_run( $run );
			$run = array();
			if ( $c && XML_ELEMENT_NODE === $c->nodeType ) {
				theme2exsel_dmcc_gate_node( $c );
			}
		}
		return;
	}
	// Running text: the element's whole text is one passage.
	$full = (string) $el->textContent;
	if ( '' === trim( $full ) || theme2exsel_dmcc_text_ok( $full ) ) {
		return;
	}
	$has_elements = false;
	foreach ( $el->childNodes as $c ) {
		$has_elements = $has_elements || XML_ELEMENT_NODE === $c->nodeType;
	}
	$clean = $has_elements ? '' : theme2exsel_dmcc_clean( $full );
	if ( '' !== $clean ) {
		$el->nodeValue = '';
		$el->appendChild( $el->ownerDocument->createTextNode( $clean ) );
		return;
	}
	if ( $root ) {
		while ( $el->firstChild ) {
			$el->removeChild( $el->firstChild );
		}
		return;
	}
	$el->parentNode->removeChild( $el );
}

/**
 * Gate customer-visible text attributes without judging the element body.
 *
 * @param DOMElement $el Element.
 */
function theme2exsel_dmcc_gate_attributes( $el ) {
	foreach ( array( 'alt', 'title', 'aria-label' ) as $attribute ) {
		if ( ! $el->hasAttribute( $attribute ) || '' === trim( $el->getAttribute( $attribute ) ) ) {
			continue;
		}
		$clean = theme2exsel_dmcc_clean( $el->getAttribute( $attribute ) );
		if ( '' === $clean ) {
			$el->removeAttribute( $attribute );
		} else {
			$el->setAttribute( $attribute, $clean );
		}
	}
}

/**
 * Gate one run of sibling text / inline nodes as a single passage: kept whole when it passes;
 * when it fails, a plain-text run keeps its passing sentences, and a run with inline markup is
 * removed together.
 *
 * @param DOMNode[] $run Sibling nodes.
 */
function theme2exsel_dmcc_gate_run( $run ) {
	if ( ! $run ) {
		return;
	}
	$text = '';
	$only = true;
	foreach ( $run as $n ) {
		if ( XML_ELEMENT_NODE === $n->nodeType ) {
			theme2exsel_dmcc_gate_attributes( $n );
		}
		$text .= $n->textContent;
		$only  = $only && XML_TEXT_NODE === $n->nodeType;
	}
	if ( '' === trim( $text ) || theme2exsel_dmcc_text_ok( $text ) ) {
		return;
	}
	$clean = $only ? theme2exsel_dmcc_clean( $text ) : '';
	$first = $run[0];
	if ( '' !== $clean ) {
		$first->parentNode->insertBefore( $first->ownerDocument->createTextNode( $clean ), $first );
	}
	foreach ( $run as $n ) {
		$n->parentNode->removeChild( $n );
	}
}
