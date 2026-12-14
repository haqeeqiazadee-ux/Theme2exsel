<?php
/**
 * Product page (PDP) builders: gallery, bullets, spec groups, documents, buy box, sections,
 * and the overlays (mobile quote bar, lightbox) printed outside <main>.
 *
 * Data contract (all optional; a section with no data is omitted, never rendered empty):
 *   WooCommerce       title, SKU, GTIN (_global_unique_id, _ean fallback), images, short
 *                     description (About bullets), description, attributes (at a glance, specs)
 *   pa_brand / product_brand   brand
 *   ff_reasons        JSON array of strings - "In <Brand>'s words"
 *   ff_specs          JSON [{"group": "...", "specs": [{"name": "...", "value": "..."}]}]
 *   ff_documents      JSON [{"label": "...", "href": "<https URL>", "meta": "PDF, 1.7 MB"}]
 *   ff_box_contents   JSON array of strings - "What's in the box"
 *   ff_moq, ff_delivery   plain text / number
 *   ff_faq            JSON [{"q": "...", "a": "..."}] - product questions answered from the
 *                     manufacturer's specification
 *   ff_videos         JSON [{"src": "<https MP4>", "title": "...", "lang": "EN"}] (any poster is ignored)
 *   ff_similar        JSON [{"ean": "...", "why": "..."}] - resolved to published products at render
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Gallery images: featured image then the gallery, each with its written alt (or a positional one).
 *
 * @param WC_Product $product Product.
 * @return array[] id, alt
 */
function theme2exsel_pdp_images( $product ) {
	$ids   = array_values( array_unique( array_filter( array_map( 'intval', array_merge( array( $product->get_image_id() ), $product->get_gallery_image_ids() ) ) ) ) );
	$title = theme2exsel_product_title( $product );
	$n     = count( $ids );
	$out   = array();
	foreach ( $ids as $i => $id ) {
		$alt = trim( (string) get_post_meta( $id, '_wp_attachment_image_alt', true ) );
		/* translators: 1: product name, 2: photo number, 3: photo count */
		$out[] = array( 'id' => $id, 'alt' => '' !== $alt ? $alt : sprintf( __( '%1$s, photo %2$d of %3$d', 'theme2exsel' ), $title, $i + 1, $n ) );
	}
	return $out;
}

/**
 * The gallery: two-column thumbnail rail, the stage, zoom and the count.
 *
 * @param array[]         $images  From theme2exsel_pdp_images().
 * @param WC_Product|null $product Product, for the "image not available yet" tile when there are no photos.
 * @return string Escaped HTML.
 */
function theme2exsel_pdp_gallery_html( $images, $product = null ) {
	if ( ! $images ) {
		if ( ! $product ) {
			return '';
		}
		return '<div class="gal gal--none" id="gallery" aria-label="' . esc_attr__( 'Product photos', 'theme2exsel' ) . '"><div class="gal__stage" id="gal-stage">'
			. theme2exsel_noimage_html( $product, theme2exsel_product_title( $product ) ) . '</div></div>';
	}
	$sizes  = '(min-width:1100px) 620px, (min-width:768px) 45vw, 92vw';
	$thumbs = '';
	foreach ( $images as $i => $img ) {
		$large  = wp_get_attachment_image_src( $img['id'], 'woocommerce_single' );
		$full   = wp_get_attachment_image_url( $img['id'], 'full' );
		$srcset = (string) wp_get_attachment_image_srcset( $img['id'], 'woocommerce_single' );
		$thumb  = wp_get_attachment_image_url( $img['id'], 'woocommerce_gallery_thumbnail' );
		if ( ! $large ) {
			continue;
		}
		/* translators: %s: image description */
		$thumbs .= '<button type="button" class="gal__thumb' . ( 0 === $i ? ' is-on' : '' ) . '" data-i="' . esc_attr( (string) $i ) . '" data-src="' . esc_url( $large[0] ) . '" data-srcset="' . esc_attr( $srcset ) . '" data-full="' . esc_url( $full ? $full : $large[0] ) . '" data-w="' . esc_attr( (string) $large[1] ) . '" data-h="' . esc_attr( (string) $large[2] ) . '" data-alt="' . esc_attr( $img['alt'] ) . '" aria-label="' . esc_attr( sprintf( __( 'Show: %s', 'theme2exsel' ), $img['alt'] ) ) . '" aria-pressed="' . ( 0 === $i ? 'true' : 'false' ) . '">'
			. '<img src="' . esc_url( $thumb ? $thumb : $large[0] ) . '" alt="" loading="lazy" decoding="async" width="56" height="56"></button>';
	}
	$hero = theme2exsel_image_html( $images[0]['id'], 'woocommerce_single', $sizes, true, $images[0]['alt'] );
	$hero = preg_replace( '/^<img /', '<img id="gal-main" ', $hero );
	return '<div class="gal" id="gallery" aria-label="' . esc_attr__( 'Product photos', 'theme2exsel' ) . '">'
		. '<div class="gal__thumbs" id="gal-thumbs">' . $thumbs . '</div>'
		. '<div class="gal__stage" id="gal-stage">' . $hero
		. '<button type="button" class="gal__zoom" id="gal-zoom" aria-label="' . esc_attr__( 'Zoom: open full-size photo', 'theme2exsel' ) . '">' . esc_html__( 'Zoom', 'theme2exsel' ) . '</button>'
		. '<span class="gal__count" id="gal-count" aria-live="polite">1 / ' . esc_html( (string) count( $images ) ) . '</span></div></div>';
}

/**
 * About bullets from the short description: its list items, else its lines; each cleaned.
 *
 * @param WC_Product $product Product.
 * @return string[]
 */
function theme2exsel_pdp_bullets( $product ) {
	$raw   = (string) $product->get_short_description();
	$items = array();
	if ( preg_match_all( '#<li\b[^>]*>(.*?)</li>#is', $raw, $m ) ) {
		$items = $m[1];
	} else {
		$items = preg_split( '#(?:<br\s*/?>|</p>|\r?\n)+#i', $raw );
	}
	$out = array();
	foreach ( (array) $items as $item ) {
		$clean = theme2exsel_dmcc_clean( html_entity_decode( wp_strip_all_tags( (string) $item ), ENT_QUOTES, 'UTF-8' ) );
		if ( '' !== $clean ) {
			$out[] = $clean;
		}
	}
	return array_slice( $out, 0, 10 );
}

/**
 * Spec groups: "Product details" from the visible attributes, then any ff_specs groups; rows
 * that name a price, rating, review, rank or MSRP never appear.
 *
 * @param WC_Product $product Product.
 * @return array[] group, specs[] (name, value)
 */
function theme2exsel_pdp_spec_groups( $product ) {
	$groups = array();
	$attrs  = array();
	foreach ( theme2exsel_product_facts( $product ) as $f ) {
		$attrs[] = array( 'name' => $f['label'], 'value' => $f['value'] );
	}
	$dims = array();
	if ( $product->has_weight() ) {
		$dims[] = array( 'name' => __( 'Weight', 'theme2exsel' ), 'value' => wc_format_weight( $product->get_weight() ) );
	}
	if ( $product->has_dimensions() ) {
		$dims[] = array( 'name' => __( 'Dimensions', 'theme2exsel' ), 'value' => html_entity_decode( wc_format_dimensions( $product->get_dimensions( false ) ), ENT_QUOTES, 'UTF-8' ) );
	}
	if ( $attrs || $dims ) {
		$groups[] = array( 'group' => __( 'Product details', 'theme2exsel' ), 'specs' => array_merge( $attrs, $dims ) );
	}
	foreach ( theme2exsel_json_meta( $product->get_id(), 'ff_specs' ) as $g ) {
		if ( ! is_array( $g ) || empty( $g['group'] ) || empty( $g['specs'] ) || ! is_array( $g['specs'] ) ) {
			continue;
		}
		$group = theme2exsel_display_identity( $g['group'] );
		if ( '' === $group ) {
			continue;
		}
		$rows = array();
		foreach ( $g['specs'] as $s ) {
			$name  = isset( $s['name'] ) ? trim( wp_strip_all_tags( (string) $s['name'] ) ) : '';
			$value = isset( $s['value'] ) ? trim( wp_strip_all_tags( (string) $s['value'] ) ) : '';
			if ( '' === $name || '' === $value || ! theme2exsel_identity_ok( $name ) || theme2exsel_is_tier_d_row( $name ) || ! theme2exsel_dmcc_value_ok( $value ) ) {
				continue;
			}
			$rows[] = array( 'name' => $name, 'value' => $value );
		}
		if ( $rows ) {
			$groups[] = array( 'group' => $group, 'specs' => $rows );
		}
	}
	return $groups;
}

/**
 * Manufacturer documents from ff_documents (https only). A document is embeddable (iframe,
 * loaded when its row is opened) only when it is same-origin; a manufacturer's document on any
 * other host is a plain link the buyer opens on demand - never prefetched or framed.
 *
 * @param WC_Product $product Product.
 * @return array[] label, href, meta, embed
 */
function theme2exsel_pdp_documents( $product ) {
	$out = array();
	foreach ( theme2exsel_json_meta( $product->get_id(), 'ff_documents' ) as $d ) {
		$href  = isset( $d['href'] ) ? esc_url_raw( (string) $d['href'], array( 'https' ) ) : '';
		$label = isset( $d['label'] ) ? theme2exsel_display_identity( $d['label'] ) : '';
		if ( $href && $label ) {
			$out[] = array(
				'label' => $label,
				'href'  => $href,
				'meta'  => isset( $d['meta'] ) ? theme2exsel_dmcc_clean( $d['meta'] ) : '',
				'embed' => theme2exsel_document_embeddable( $href ),
			);
		}
	}
	return $out;
}

/**
 * The Q&A hand-off to a person. By email the question goes with the product reference in the
 * subject (and the typed question in the body), so the copy may say it is attached. By contact
 * page nothing is carried over, so the copy says so and shows the reference as copyable text
 * (a <code> with a copy button; without the Clipboard API the button selects the text).
 *
 * @param string $route Human route (mailto: URL or contact page URL), '' = none.
 * @param string $ref   Product reference (EAN, else SKU).
 * @return string Escaped HTML ('' without a route).
 */
function theme2exsel_pdp_ask_html( $route, $ref ) {
	if ( '' === $route ) {
		return '';
	}
	if ( 0 === strpos( $route, 'mailto:' ) ) {
		return '<div class="qa__ask"><p id="qa-ask-note">' . esc_html__( 'Not answered here? Send us the question with the product reference attached and we will answer it with your quotation.', 'theme2exsel' ) . '</p>'
			. '<a class="btn btn--secondary" id="qa-send" href="' . esc_url( $route, array( 'mailto' ) ) . '">' . esc_html__( 'Email this question', 'theme2exsel' ) . '</a></div>';
	}
	return '<div class="qa__ask"><p id="qa-ask-note">'
		/* translators: %s: the product reference (EAN or SKU), shown as copyable code */
		. sprintf( esc_html__( 'Ask a person on our contact page - quote the product reference %s in your message.', 'theme2exsel' ), '<code id="qa-ref" class="qa__ref">' . esc_html( $ref ) . '</code>' )
		. ' <button type="button" class="btn btn--secondary qa__copy" data-copy="qa-ref" hidden>' . esc_html__( 'Copy reference', 'theme2exsel' ) . '</button>'
		. '<span class="qa__copied" id="qa-copy-status" aria-live="polite"></span></p>'
		. '<a class="btn btn--secondary" id="qa-send" href="' . esc_url( $route, array( 'http', 'https' ) ) . '">' . esc_html__( 'Ask a person', 'theme2exsel' ) . '</a></div>';
}

/**
 * Product questions from ff_faq. Every answer restates the manufacturer's specification on this
 * page; a row whose question or answer fails the content gate is dropped whole, never trimmed.
 *
 * @param WC_Product $product Product.
 * @return array[] q, a, src
 */
function theme2exsel_pdp_product_faq( $product ) {
	$out = array();
	foreach ( theme2exsel_json_meta( $product->get_id(), 'ff_faq' ) as $r ) {
		$q = is_array( $r ) && isset( $r['q'] ) ? trim( wp_strip_all_tags( (string) $r['q'] ) ) : '';
		$a = is_array( $r ) && isset( $r['a'] ) ? trim( wp_strip_all_tags( (string) $r['a'] ) ) : '';
		if ( '' === $q || '' === $a || ! theme2exsel_dmcc_text_ok( $q ) || ! theme2exsel_dmcc_text_ok( $a ) ) {
			continue;
		}
		$out[] = array( 'q' => $q, 'a' => $a, 'src' => __( 'manufacturer specification', 'theme2exsel' ) );
	}
	return array_slice( $out, 0, 20 );
}

/**
 * Manufacturer videos from ff_videos: https MP4 files only, played in the page with
 * preload="none" so nothing downloads until the buyer presses play; the poster is the product's
 * own image, never the manufacturer's, so the page makes no third-party request before play. A
 * video whose language is not the page's language is not shown (content stays in its market's
 * language).
 *
 * @param WC_Product $product Product.
 * @return array[] src, title
 */
function theme2exsel_pdp_videos( $product ) {
	$page_lang = strtolower( substr( function_exists( 'theme2exsel_locale_current' ) ? (string) theme2exsel_locale_current() : get_locale(), 0, 2 ) );
	$out       = array();
	foreach ( theme2exsel_json_meta( $product->get_id(), 'ff_videos' ) as $v ) {
		// Envision 2026-11-08 (founder: "embed YouTube"): a manufacturer's own YouTube video by its 11-character id,
		// played click-to-load from youtube-nocookie.com.
		$yt = is_array( $v ) && isset( $v['youtube'] ) ? trim( (string) $v['youtube'] ) : '';
		if ( preg_match( '/^[A-Za-z0-9_-]{11}$/', $yt ) ) {
			$title = isset( $v['title'] ) ? trim( wp_strip_all_tags( (string) $v['title'] ) ) : '';
			// The still frame is a copy in our own media library (poster = attachment id), never i.ytimg.com,
			// so nothing is requested from YouTube until play is pressed.
			$poster = isset( $v['poster'] ) && is_numeric( $v['poster'] ) ? (string) wp_get_attachment_image_url( (int) $v['poster'], 'large' ) : '';
			$out[]  = array( 'youtube' => $yt, 'src' => '', 'poster' => $poster, 'title' => ( '' !== $title && theme2exsel_dmcc_text_ok( $title ) ) ? $title : '' );
			continue;
		}
		$src = is_array( $v ) && isset( $v['src'] ) ? trim( (string) $v['src'] ) : '';
		if ( 0 !== strpos( $src, 'https://' ) || ! preg_match( '#\.mp4(\?|$)#i', $src ) ) {
			continue;
		}
		$lang = isset( $v['lang'] ) ? strtolower( substr( preg_replace( '/[^A-Za-z]/', '', (string) $v['lang'] ), 0, 2 ) ) : '';
		if ( '' !== $lang && $lang !== $page_lang ) {
			continue;
		}
		$title = isset( $v['title'] ) ? trim( wp_strip_all_tags( (string) $v['title'] ) ) : '';
		if ( '' !== $title && ! theme2exsel_dmcc_text_ok( $title ) ) {
			$title = '';
		}
		$out[] = array( 'src' => $src, 'title' => $title );
	}
	return array_slice( $out, 0, 6 );
}

/**
 * Similar products from ff_similar: the listed EANs resolved, at render time, to products that
 * are published and visible on this store in the current language, so a card never points at a
 * page that does not exist. A product whose title fails the content gate is left out.
 *
 * @param WC_Product $product Product.
 * @return array[] url, title, image
 */
function theme2exsel_pdp_similar( $product ) {
	$eans = array();
	foreach ( theme2exsel_json_meta( $product->get_id(), 'ff_similar' ) as $r ) {
		$e = is_array( $r ) && isset( $r['ean'] ) ? preg_replace( '/\D/', '', (string) $r['ean'] ) : '';
		if ( strlen( $e ) >= 8 && strlen( $e ) <= 14 ) {
			$eans[] = $e;
		}
	}
	$eans = array_values( array_unique( $eans ) );
	if ( ! $eans ) {
		return array();
	}
	$q  = new WP_Query(
		array(
			'post_type'      => 'product',
			'post_status'    => 'publish',
			'posts_per_page' => count( $eans ),
			'post__not_in'   => array( $product->get_id() ),
			'fields'         => 'ids',
			'no_found_rows'  => true,
			'meta_query'     => array( array( 'key' => '_global_unique_id', 'value' => $eans, 'compare' => 'IN' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query -- at most a dozen EANs, one indexed lookup per page view.
		)
	);
	$by = array();
	foreach ( $q->posts as $pid ) {
		$p = wc_get_product( $pid );
		if ( $p && $p->is_visible() && theme2exsel_product_title_ok( $p ) ) {
			$by[ (string) get_post_meta( $pid, '_global_unique_id', true ) ] = $p;
		}
	}
	$out = array();
	foreach ( $eans as $e ) {
		if ( isset( $by[ $e ] ) ) {
			$out[] = array(
				'id'    => $by[ $e ]->get_id(),
				'url'   => get_permalink( $by[ $e ]->get_id() ),
				'title' => theme2exsel_product_title( $by[ $e ] ),
				'image' => (string) wp_get_attachment_image_url( $by[ $e ]->get_image_id(), 'woocommerce_thumbnail' ),
			);
		}
	}
	return $out;
}

/**
 * A hairline section band.
 *
 * @param string $id      Section id.
 * @param string $heading Escaped heading HTML.
 * @param string $inner   Escaped inner HTML.
 * @param string $note    Escaped note HTML.
 * @param string $kick    Escaped kicker HTML.
 * @return string
 */
function theme2exsel_pdp_section( $id, $heading, $inner, $note = '', $kick = '' ) {
	return '<section class="sec" id="' . esc_attr( $id ) . '" aria-labelledby="' . esc_attr( $id ) . '-h">'
		. ( $kick ? '<span class="sec__kick">' . $kick . '</span>' : '' )
		. '<h2 class="sec__h" id="' . esc_attr( $id ) . '-h">' . $heading . '</h2>' . $inner
		. ( $note ? '<p class="sec__note">' . $note . '</p>' : '' ) . '</section>';
}

/**
 * The enquiry subject for this product ("Enquiry: name (reference)"), shared by the buy box and the phone bar.
 *
 * @param WC_Product $product Product.
 * @return string
 */
function theme2exsel_pdp_enquiry_subject( $product ) {
	$title = theme2exsel_product_title( $product );
	$gtin  = theme2exsel_product_gtin( $product );
	$ref   = $gtin ? $gtin : (string) $product->get_sku();
	/* translators: 1: product name, 2: reference */
	return sprintf( __( 'Enquiry: %1$s (%2$s)', 'theme2exsel' ), mb_substr( $title, 0, 70 ), $ref ? $ref : $product->get_id() );
}

/**
 * The "Minimum order: N" line, printed ONCE per product page: the first caller prints it (the price block, directly under the
 * price) and later callers (buy box, quantity field) get ''. 0 or 1 means no minimum.
 *
 * @param WC_Product $product Product.
 * @param string     $class   CSS classes of the paragraph.
 * @return string Escaped HTML, or ''.
 */
function theme2exsel_pdp_moq_line( $product, $class = 'bb__note' ) {
	static $shown = array();
	$id  = $product instanceof WC_Product ? $product->get_id() : 0;
	$moq = $id ? absint( $product->get_meta( 'ff_moq', true ) ) : 0;
	if ( ! $id || $moq <= 1 || isset( $shown[ $id ] ) ) {
		return '';
	}
	$shown[ $id ] = true;
	/* translators: %s: minimum order quantity */
	return '<p class="' . esc_attr( $class ) . '">' . esc_html( sprintf( __( 'Minimum order: %s', 'theme2exsel' ), number_format_i18n( $moq ) ) ) . '</p>';
}

/**
 * Whether the buy box shows a real price for this product (a zero amount is no price). One answer for the buy box
 * and the phone bar, so the two always offer the same action.
 *
 * @param WC_Product $product Product.
 * @return bool
 */
function theme2exsel_pdp_is_priced( $product ) {
	$view = theme2exsel_show_prices() ? theme2exsel_price_view( $product, 'buybox' ) : array( 'state' => 'price_on_enquiry' );
	return 'price' === $view['state'] && theme2exsel_price_view_positive( $view );
}

/**
 * The buy box. Prices off (default): "Price on enquiry", quantity, Add to quote list, Ask a
 * question, the enquiry reference, trust line and the trade terms with clause cites. Prices on:
 * the price in its destination's presentation (theme2exsel_render_price(): net + VAT lines and the
 * total for GB and NL, one total price elsewhere, US sales tax lines for the US) and
 * WooCommerce's add-to-basket form, with the quote list beside it.
 *
 * @param WC_Product $product Product.
 * @return string Escaped HTML.
 */
function theme2exsel_pdp_buybox_html( $product ) {
	$title   = theme2exsel_product_title( $product );
	$gtin    = theme2exsel_product_gtin( $product );
	$ref     = $gtin ? $gtin : (string) $product->get_sku();
	$subject = theme2exsel_pdp_enquiry_subject( $product );
	$terms   = '';
	foreach ( theme2exsel_terms() as $t ) {
		$terms .= '<div><dt>' . esc_html( $t['label'] ) . '</dt><dd>' . esc_html( theme2exsel_term_text( $t ) ) . ( $t['url'] ? ' <a href="' . esc_url( $t['url'] ) . '">' . esc_html( $t['cite'] ) . '</a>' : '' ) . '</dd></div>';
	}
	$view   = theme2exsel_show_prices() ? theme2exsel_price_view( $product, 'buybox' ) : array( 'state' => 'price_on_enquiry' );
	$priced = 'price' === $view['state'] && theme2exsel_price_view_positive( $view );   // a zero amount is no price
	$moq    = absint( $product->get_meta( 'ff_moq', true ) );
	// Envision 2026-11-08 (founder): an online shop with live sign-up. Signed-in customers see the price and buy;
	// guests are asked to sign in or open an account. No quote list and no "price on enquiry".
	$acct   = function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'myaccount' ) : wp_login_url();
	$html   = '<aside class="bb" id="buybox" aria-label="' . esc_attr__( 'Buy this product', 'theme2exsel' ) . '">';
	if ( $priced ) {
		$html .= '<div class="bb__price">' . theme2exsel_price_view_html( $view, 'buybox' ) . '</div>';
		// Founder 2026-11-11: the price includes delivery (Set Prices adds shipping per piece and keeps it in ff_ship_unit_ex); checkout is free.
		if ( '' !== trim( (string) $product->get_meta( 'ff_ship_unit_ex', true ) ) ) {
			$html .= '<p class="bb__note bb__ship">' . esc_html__( 'Free delivery: the price includes delivery.', 'theme2exsel' ) . '</p>';
		}
		// One availability line (E2E 2026-11-08 found "In stock" twice): simple products show the theme's line and
		// WooCommerce's own stock line inside the add-to-basket form is blanked for this render only. Variable
		// products keep WooCommerce's per-variation line, which changes with the chosen option.
		$variable = $product->is_type( 'variable' );
		$no_stock = static function () {
			return '';
		};
		if ( ! $variable ) {
			$html .= '<div class="bb__avail">' . esc_html( $product->is_in_stock() ? __( 'In stock', 'theme2exsel' ) : __( 'Availability on request', 'theme2exsel' ) ) . '</div>';
			add_filter( 'woocommerce_get_stock_html', $no_stock, 99 );
		}
		if ( is_user_logged_in() ) {
			ob_start();
			woocommerce_template_single_add_to_cart();
			$html .= '<div class="bb__cart">' . ob_get_clean() . '</div>';
		} elseif ( theme2exsel_guest_can_buy( $product ) ) {
			// A site plugin may let guests buy priced lots (filter theme2exsel_guest_can_buy, default false). The page is the
			// same for every guest, so it stays page-cacheable; a trade account is still offered for account pricing.
			ob_start();
			woocommerce_template_single_add_to_cart();
			$html .= '<div class="bb__cart">' . ob_get_clean() . '</div>';
			$html .= '<a class="btn btn--secondary bb__signup" href="' . esc_url( $acct ) . '">' . esc_html__( 'Create a trade account', 'theme2exsel' ) . '</a>';
		} else {
			// Prices are public (founder 2026-11-11); buying needs a trade account, opened in a minute.
			$html .= theme2exsel_pdp_moq_line( $product );   // normally already printed under the price.
			$html .= '<a class="btn btn--primary bb__signin" href="' . esc_url( $acct ) . '">' . esc_html__( 'Sign in to buy', 'theme2exsel' ) . '</a>';
			$html .= '<a class="btn btn--secondary bb__signup" href="' . esc_url( $acct ) . '">' . esc_html__( 'Create a trade account', 'theme2exsel' ) . '</a>';
		}
		remove_filter( 'woocommerce_get_stock_html', $no_stock, 99 );
	} else {
		// Founder 2026-11-11: one price display site-wide. Prices are public, so an unpriced product is
		// "Price on enquiry" for guests and signed-in buyers alike, with the same quote button as the listings.
		$html .= '<div class="bb__price">' . theme2exsel_price_enquiry_html() . '</div>';
		$html .= '<p class="bb__note">' . esc_html__( 'Ask for a quote and we reply with trade pricing, availability and lead time.', 'theme2exsel' ) . '</p>';
		if ( $moq ) {
			/* translators: %s: minimum order quantity */
			$html .= '<p class="bb__note">' . esc_html( sprintf( __( 'Minimum order: %s', 'theme2exsel' ), number_format_i18n( $moq ) ) ) . '</p>';
		}
		$quote = (string) apply_filters( 'theme2exsel_product_enquiry_url', theme2exsel_person_url( $subject ), $product, 'quote' );
		if ( '' !== $quote ) {
			$html .= '<a class="btn btn--primary bb__signup bb__quote" href="' . esc_url( $quote, array( 'mailto', 'http', 'https' ) ) . '">' . esc_html__( 'Ask for a quote', 'theme2exsel' ) . '</a>';
		}
		if ( ! is_user_logged_in() ) {
			$html .= '<a class="btn btn--secondary bb__signin" href="' . esc_url( $acct ) . '">' . esc_html__( 'Sign in', 'theme2exsel' ) . '</a>';
		}
	}
	$ask   = (string) apply_filters( 'theme2exsel_product_enquiry_url', theme2exsel_person_url( $subject ), $product, 'question' );
	if ( '' !== $ask ) {
		$html .= '<a class="btn btn--secondary" href="' . esc_url( $ask, array( 'mailto', 'http', 'https' ) ) . '">' . esc_html__( 'Ask a question', 'theme2exsel' ) . '</a>';
	}
	$html .= '<p class="bb__toast" id="bb-toast" aria-live="polite"></p>';
	if ( $ref ) {
		/* translators: %s: EAN or SKU */
		$html .= '<p class="bb__meta">' . esc_html( sprintf( __( 'Product reference: %s', 'theme2exsel' ), $ref ) ) . '</p>';
	}
	// Structure v2 (founder 2026-11-08): the buy box keeps one line each for seller, dispatch, returns, warranty and
	// payment, each linking to its clause. The full trade terms are under Buying from us and Warranty, returns and support.
	if ( function_exists( 'theme2exsel_v2_buy_rows' ) ) {
		$html .= theme2exsel_v2_buy_rows();
	} else {
		$html .= '<div class="bb__trust"><span>' . esc_html__( 'UK business supplier', 'theme2exsel' ) . '</span><span>' . esc_html__( 'Manufacturer-supplied specifications', 'theme2exsel' ) . '</span></div>';
		if ( $terms ) {
			$html .= '<p class="bb__terms-h" id="bb-terms-h">' . esc_html__( 'Buying as a business', 'theme2exsel' ) . '</p><dl class="bb__terms" aria-labelledby="bb-terms-h">' . $terms . '</dl>';
		}
	}
	// Site plugins may add lines to the buy box (envision-pdp-polish.php: delivery estimate beside stock, seller line).
	return (string) apply_filters( 'theme2exsel_pdp_buybox_html', $html . '</aside>', $product );
}

/**
 * Printed after </main> on the product page: the phone quote bar and the lightbox (outside
 * <main> so the page behind can be made inert while the lightbox is open).
 *
 * @param WC_Product $product Product.
 */
function theme2exsel_pdp_overlays( $product ) {
	if ( ! $product ) {
		return;
	}
	$images = theme2exsel_pdp_images( $product );
	$thumb  = $images ? wp_get_attachment_image_url( $images[0]['id'], 'woocommerce_gallery_thumbnail' ) : '';
	$title  = theme2exsel_product_title( $product );
	// The bar offers what the page offers (phone-size check 2 Dec 2026): a priced product buys or signs in; a product without
	// a price asks for a quote, to the same address as the buy box button.
	if ( ! theme2exsel_pdp_is_priced( $product ) ) {
		$quote  = (string) apply_filters( 'theme2exsel_product_enquiry_url', theme2exsel_person_url( theme2exsel_pdp_enquiry_subject( $product ) ), $product, 'quote' );
		$action = '' !== $quote ? '<a class="btn btn--primary" href="' . esc_url( $quote, array( 'mailto', 'http', 'https' ) ) . '">' . esc_html__( 'Ask for a quote', 'theme2exsel' ) . '</a>' : '';
	} elseif ( is_user_logged_in() || theme2exsel_guest_can_buy( $product ) ) {
		$action = '<a class="btn btn--primary" href="#col-buybox">' . esc_html__( 'Buy now', 'theme2exsel' ) . '</a>';
	} else {
		$action = '<a class="btn btn--primary" href="' . esc_url( function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'myaccount' ) : wp_login_url() ) . '">' . esc_html__( 'Sign in to buy', 'theme2exsel' ) . '</a>';
	}
	// The thumbnail loads eagerly: a fixed bar never scrolls into view, so a lazy image stayed an empty square.
	echo '<div class="sticky" role="region" aria-label="' . esc_attr__( 'Quick actions', 'theme2exsel' ) . '">'
		. ( $thumb ? '<img src="' . esc_url( $thumb ) . '" alt="" width="44" height="44" loading="eager" decoding="async">' : '' )
		. '<b>' . esc_html( $title ) . '</b>'
		. $action
		. '<p class="sticky__toast" id="sticky-toast" aria-hidden="true"></p></div>';
	if ( $images ) {
		echo '<div class="lbx" id="lbx" role="dialog" aria-modal="true" aria-label="' . esc_attr__( 'Full-size product photo', 'theme2exsel' ) . '" hidden>'
			. '<button type="button" class="lbx__btn lbx__close" id="lbx-close" aria-label="' . esc_attr__( 'Close', 'theme2exsel' ) . '">&#10005;</button>'
			. '<img id="lbx-img" src="data:," alt="" width="1600" height="1600">'
			. '<div class="lbx__bar"><button type="button" class="lbx__btn" id="lbx-prev" aria-label="' . esc_attr__( 'Previous photo', 'theme2exsel' ) . '">&#8592;</button><span id="lbx-count"></span>'
			. '<button type="button" class="lbx__btn" id="lbx-next" aria-label="' . esc_attr__( 'Next photo', 'theme2exsel' ) . '">&#8594;</button></div></div>';
	}
}

/**
 * Checkout: WooCommerce PayPal Payments (SmartButton::dcc_renderer, priority 11 on the review-order and pay-order
 * submit hooks) prints a hidden card-fields button with a second id="place_order". Duplicate ids are invalid and its
 * own scripts find the real button with document.querySelector('#place_order'), which only ever returns the first.
 * The card-fields button is reached by its wrapper ('#ppcp-hosted-fields button'), so it does not need the id:
 * buffer that hook's output from priority 10 to 12 and drop the id from that one button only.
 */
function theme2exsel_ppcp_dcc_id_start() {
	ob_start();
	$GLOBALS['theme2exsel_ppcp_dcc_buffer'] = ob_get_level();
}

/**
 * Ends the buffer opened by theme2exsel_ppcp_dcc_id_start() and prints it without the clone's id.
 */
function theme2exsel_ppcp_dcc_id_end() {
	$level = isset( $GLOBALS['theme2exsel_ppcp_dcc_buffer'] ) ? (int) $GLOBALS['theme2exsel_ppcp_dcc_buffer'] : 0;
	unset( $GLOBALS['theme2exsel_ppcp_dcc_buffer'] );
	if ( ! $level || ob_get_level() !== $level ) {
		return;
	}
	$out = (string) ob_get_clean();
	echo preg_replace_callback( // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- other plugins' markup, already escaped by them.
		'/<button\b[^>]*>/i',
		static function ( $m ) {
			return preg_match( '/\bppcp-dcc-order-button\b/', $m[0] ) ? preg_replace( '/\s+id=(["\'])place_order\1/i', '', $m[0] ) : $m[0];
		},
		$out
	);
}

foreach ( array(
	(string) apply_filters( 'woocommerce_paypal_payments_checkout_dcc_renderer_hook', 'woocommerce_review_order_after_submit' ),
	(string) apply_filters( 'woocommerce_paypal_payments_pay_order_dcc_renderer_hook', 'woocommerce_pay_order_after_submit' ),
) as $theme2exsel_dcc_hook ) {
	add_action( $theme2exsel_dcc_hook, 'theme2exsel_ppcp_dcc_id_start', 10 );
	add_action( $theme2exsel_dcc_hook, 'theme2exsel_ppcp_dcc_id_end', 12 );
}
unset( $theme2exsel_dcc_hook );

/**
 * PayPal's product-page button renders on woocommerce_single_product_summary, which this theme's buy box never fires;
 * the buy box prints WooCommerce's add-to-basket form, so the button goes inside that form, under Add to cart, where the
 * Stripe Link button already sits (founder 2026-11-11: show PayPal wherever the other payment buttons show).
 */
function theme2exsel_ppcp_product_button_hook() {
	return 'woocommerce_after_add_to_cart_button';
}
add_filter( 'woocommerce_paypal_payments_single_product_renderer_hook', 'theme2exsel_ppcp_product_button_hook' );

/**
 * Whether a signed-out visitor may buy this product from the buy box. The theme never decides this itself: a site plugin
 * answers through the filter (Envision: envision-pricing-bridge.php, priced lots only, behind the envision_guest_checkout
 * option). Default false keeps "Sign in to buy" for every site that does not opt in.
 *
 * @param WC_Product $product Product.
 */
function theme2exsel_guest_can_buy( $product ) {
	if ( is_user_logged_in() || ! $product || ! $product->is_purchasable() ) {
		return false;
	}
	return (bool) apply_filters( 'theme2exsel_guest_can_buy', false, $product );
}
