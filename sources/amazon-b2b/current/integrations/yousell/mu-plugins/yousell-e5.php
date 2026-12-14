<?php
/**
 * Plugin Name: YouSell E5 services
 * Description: yousell.online services support (2026-10-27, design system 2026-10-28): stylesheet and fonts, the
 *   independence line, redirects for retired pages, the per-package sale gate, and the early-start checkbox at
 *   checkout (Consumer Contracts Regulations 2013 reg 36). Installed by scripts/oneshot/yousell_e5_build.py; source
 *   in the amazon-dropship-scoring repo. Edit pages through yousell_e5_content.py, not the WordPress editor, which
 *   strips the inline icons.
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/** Retired URLs, written by the build as option ys_e5_redirects (path => target path). */
add_action( 'template_redirect', function () {
	$path = trailingslashit( (string) strtok( isset( $_SERVER['REQUEST_URI'] ) ? wp_unslash( $_SERVER['REQUEST_URI'] ) : '', '?' ) );
	$map  = (array) get_option( 'ys_e5_redirects', array() );
	if ( isset( $map[ $path ] ) ) {
		wp_safe_redirect( home_url( $map[ $path ] ), 301 );
		exit;
	}
}, 1 );

/** A package is gated until its meta _ys_on_sale is 'yes' (card checkout, licence, real-data run, VA places). */
function ys_e5_gated( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return false;
	}
	$id = $product->get_parent_id() ? $product->get_parent_id() : $product->get_id();
	return '' !== (string) get_post_meta( $id, '_ys_key', true ) && 'yes' !== get_post_meta( $id, '_ys_on_sale', true );
}

add_filter( 'woocommerce_is_purchasable', function ( $purchasable, $product ) {
	return ys_e5_gated( $product ) ? false : $purchasable;
}, 10, 2 );

add_action( 'woocommerce_single_product_summary', function () {
	global $product;
	if ( ! ys_e5_gated( $product ) ) {
		return;
	}
	$subject = rawurlencode( 'Tell me when this opens: ' . $product->get_name() );
	echo '<div class="ys-gate"><strong>Opening soon.</strong> This package is not on sale yet. '
		. '<a href="mailto:admin@yousell.online?subject=' . esc_attr( $subject ) . '">Email us</a> and we will tell you when it opens.</div>';
}, 31 );

/** Services have no reviews yet; an empty "Reviews (0)" tab reads as a dead page. */
add_filter( 'woocommerce_product_tabs', function ( $tabs ) {
	global $product;
	if ( $product instanceof WC_Product && '' !== (string) get_post_meta( $product->get_id(), '_ys_key', true ) ) {
		unset( $tabs['reviews'] );
	}
	return $tabs;
}, 98 );

/** Our pages are finished HTML; wpautop would wrap buttons and icons in stray paragraphs. */
add_filter( 'the_content', function ( $content ) {
	if ( false !== strpos( $content, 'class="ys' ) ) {
		remove_filter( 'the_content', 'wpautop' );
		add_filter( 'the_content', function ( $c ) {
			add_filter( 'the_content', 'wpautop' );
			return $c;
		}, 12 );
	}
	return $content;
}, 9 );

/** Passport form inputs (2026-11-14). Bots typed crypto and casino lures into the name field with a stranger's email
 *  address, so our reply carried their text to that stranger. The form now takes only a plain name and a product ID
 *  the worker can read: a B0 ASIN, an 8/12/13/14-digit barcode, or an Amazon link holding an ASIN. Each is a subset
 *  of what scripts/oneshot/yousell_e5_inputs.py product_id() parses. */
function ys_passport_name_ok( string $v ): bool {
	// Letters plus the punctuation real names use: straight and curly apostrophes, hyphens, dots, spaces. A dot directly
	// followed by a letter reads as a domain ("evil.xyz"), so initials need a space ("J. R. Smith").
	return (bool) preg_match( "/^(?!.*\\.\\p{L})[\\p{L}\\p{M}][\\p{L}\\p{M} .'\\x{2018}\\x{2019}\\x{02BC}\\-\\x{2010}\\x{2011}]{0,59}$/u", trim( $v ) );
}
function ys_passport_product_ok( string $v ): bool {
	$v = trim( $v );
	if ( strlen( $v ) > 500 ) {
		return false;
	}
	if ( preg_match( '#^https?://(?:www\.)?amazon\.[a-z.]{2,8}(?:/\S*?)?/(?:dp|gp/product|product)/[A-Z0-9]{10}(?![A-Z0-9])#i', $v ) ) {
		return true;
	}
	return (bool) preg_match( '/^(?:B0[A-Z0-9]{8}|\d{8}|\d{12,14})$/i', $v );
}
add_filter( 'wpcf7_validate_text*', function ( $result, $tag ) {
	$sub  = class_exists( 'WPCF7_Submission' ) ? WPCF7_Submission::get_instance() : null;
	$form = $sub ? $sub->get_contact_form() : null;
	if ( ! $form || 'passport' !== get_post_meta( $form->id(), '_ys_form', true ) ) {
		return $result;
	}
	$raw = $_POST[ $tag->name ] ?? '';   // phpcs:ignore WordPress.Security.NonceVerification -- CF7 checks its own nonce
	$v   = is_scalar( $raw ) ? wp_unslash( (string) $raw ) : '';
	if ( 'your-name' === $tag->name && ! ys_passport_name_ok( $v ) ) {
		$result->invalidate( $tag, 'Please enter your name using letters only.' );
	} elseif ( 'product' === $tag->name && ! ys_passport_product_ok( $v ) ) {
		$result->invalidate( $tag, 'Please enter an Amazon UK ASIN (starts B0), a barcode (EAN or UPC), or an Amazon product link.' );
	}
	return $result;
}, 20, 2 );

/** Free profit passport requests go to a queue the delivery worker reads (scripts/oneshot/yousell_e5_fulfil.py).
 *  At most YS_FREE_PER_DAY a day, and one per email address a day, run automatically; the rest are marked for a person. */
const YS_FREE_PER_DAY = 30;
add_action( 'wpcf7_before_send_mail', function ( $form ) {
	if ( 'passport' !== get_post_meta( $form->id(), '_ys_form', true ) || ! class_exists( 'WPCF7_Submission' ) ) {
		return;
	}
	$sub = WPCF7_Submission::get_instance();
	if ( ! $sub ) {
		return;
	}
	$d     = $sub->get_posted_data();
	$email = strtolower( sanitize_email( (string) ( $d['your-email'] ?? '' ) ) );
	$queue = (array) get_option( 'ys_passport_queue', array() );
	$today = gmdate( 'Y-m-d' );
	$used  = 0;
	$dup   = false;
	foreach ( $queue as $r ) {
		if ( 0 === strpos( $r['at'], $today ) ) {
			$used += 'new' === $r['state'] || 'done' === $r['state'] ? 1 : 0;
			$dup   = $dup || $r['email'] === $email;
		}
	}
	$market  = is_array( $d['marketplace'] ?? null ) ? (string) reset( $d['marketplace'] ) : (string) ( $d['marketplace'] ?? '' );
	if ( ! ys_passport_name_ok( (string) ( $d['your-name'] ?? '' ) ) || ! ys_passport_product_ok( (string) ( $d['product'] ?? '' ) )
		|| 'Amazon UK' !== $market ) {
		return;   // came round the form's own checks; never queued, so the worker never mails it
	}
	$queue[] = array( 'id' => wp_generate_uuid4(), 'at' => gmdate( 'c' ), 'name' => sanitize_text_field( (string) ( $d['your-name'] ?? '' ) ),
		'email' => $email, 'product' => sanitize_text_field( (string) ( $d['product'] ?? '' ) ),
		'buy' => sanitize_text_field( (string) ( $d['buy-price'] ?? '' ) ), 'market' => sanitize_text_field( $market ),
		'state' => ( $dup || $used >= YS_FREE_PER_DAY ) ? 'manual' : 'new' );
	update_option( 'ys_passport_queue', array_slice( $queue, -300 ), false );
} );

/** Independence line on every page (Amazon partner marketing guidelines). */
add_action( 'wp_footer', function () {
	echo '<div class="ys-indep">We are an independent service provider and are not affiliated with or endorsed by Amazon, eBay or TikTok.</div>';
} );

/** Early-start request for services (CCR 2013 reg 36): unticked, optional. */
add_action( 'woocommerce_init', function () {
	if ( ! function_exists( 'woocommerce_register_additional_checkout_field' ) ) {
		return;
	}
	woocommerce_register_additional_checkout_field(
		array(
			'id'       => 'yousell/early-start',
			'label'    => 'Please start my work now, within my 14-day cancellation period. I understand that if I cancel, I pay for the work done up to then, and that once the work is complete I can no longer cancel.',
			'location' => 'order',
			'type'     => 'checkbox',
			'required' => false,
		)
	);
} );

/** The theme's loading screen blanks each page until every asset has loaded; hide it before any stylesheet arrives. */
add_action( 'wp_head', function () {
	echo "<style id=\"ys-e5-critical\">#preloader{display:none!important}</style>\n";
}, 1 );

/** Design system: fonts, and the stylesheet next to this file printed inline. The AirLift optimiser delays linked
 *  stylesheets until after load, which showed the pages unstyled for seconds; an inline block applies at first paint. */
add_action( 'wp_head', function () {
    // Same-origin font supplied by the shared Theme2Exsel core; no font CDN request.
    $font = content_url( '/themes/theme2exsel/assets/fonts/mulish-800.woff2' );
    echo '<style>@font-face{font-family:Mulish;font-style:normal;font-weight:600 900;font-display:swap;src:url("' . esc_url( $font ) . '") format("woff2")}</style>';
}, 20 );
add_action( 'wp_head', function () {
	$css = __DIR__ . '/yousell-e5.css';
	if ( is_readable( $css ) ) {
		echo '<style id="ys-e5-css">' . file_get_contents( $css ) . "</style>\n"; // phpcs:ignore -- our own static stylesheet
	}
}, 99 );
