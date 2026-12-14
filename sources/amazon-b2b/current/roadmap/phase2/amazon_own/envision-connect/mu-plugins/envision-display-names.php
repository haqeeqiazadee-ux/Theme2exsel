<?php
/**
 * Plugin Name: Envision Connect — clean display names
 * Description: About 800 supplier product names fail theme2exsel's name gate (German text, numbers with no unit, mangled
 * characters), so the theme showed the part number as the heading. A cleaned English name is stored per product in the
 * meta envision_display_name (written by a reviewed batch that ran every name through the same gate) and shown on the
 * storefront: headings, listings, basket, checkout and the order lines created there. The admin, REST API and WP-CLI
 * keep the supplier name, so catalogue syncs never see or overwrite the cleaned one.
 */

defined( 'ABSPATH' ) || exit;

/** True on a storefront request (not admin screens, REST, cron or WP-CLI). */
function envision_display_names_active() {
	if ( defined( 'WP_CLI' ) && WP_CLI ) {
		return false;
	}
	if ( defined( 'REST_REQUEST' ) && REST_REQUEST ) {
		return false;
	}
	if ( wp_doing_cron() ) {
		return false;
	}
	if ( ! is_admin() ) {
		return true; // storefront pages and WooCommerce's wc-ajax endpoints (basket, checkout)
	}
	// admin-ajax.php: only a storefront visitor's call qualifies. Staff, and any call made from an admin screen (product
	// search, adding an order line), keep the supplier name so nothing cleaned is written into admin or order data.
	if ( ! wp_doing_ajax() || current_user_can( 'edit_products' ) || current_user_can( 'edit_shop_orders' ) ) {
		return false;
	}
	$referer = (string) wp_get_raw_referer();
	return '' === $referer || false === strpos( $referer, '/wp-admin/' );
}

/** The stored display name for a product id, or ''. */
function envision_display_name_for( $product_id ) {
	$name = trim( (string) get_post_meta( (int) $product_id, 'envision_display_name', true ) );
	return '' !== $name ? $name : '';
}

add_filter(
	'woocommerce_product_get_name',
	static function ( $name, $product ) {
		if ( ! envision_display_names_active() || ! $product ) {
			return $name;
		}
		$clean = envision_display_name_for( $product->get_id() );
		return '' !== $clean ? $clean : $name;
	},
	10,
	2
);

/* Breadcrumbs, related links and anything else that reads the post title of a product. */
add_filter(
	'the_title',
	static function ( $title, $post_id = 0 ) {
		if ( ! $post_id || ! envision_display_names_active() || 'product' !== get_post_type( $post_id ) ) {
			return $title;
		}
		$clean = envision_display_name_for( $post_id );
		// Plain text, like a stored post title; callers escape at output.
		return '' !== $clean ? wp_strip_all_tags( $clean ) : $title;
	},
	10,
	2
);

/** The display name of the product being viewed, or ''. */
function envision_display_name_queried() {
	if ( ! envision_display_names_active() || ! function_exists( 'is_product' ) || ! is_product() ) {
		return '';
	}
	$post = get_queried_object();
	return ( $post && isset( $post->ID ) ) ? envision_display_name_for( $post->ID ) : '';
}

/*
 * The page <title> and the share titles. Yoast fills %%title%% from the raw post title, so that one variable is replaced
 * where Yoast builds it; a custom SEO or social title written by hand is never touched.
 */
add_filter(
	'wpseo_replacements',
	static function ( $replacements ) {
		$clean = envision_display_name_queried();
		if ( '' !== $clean && is_array( $replacements ) && array_key_exists( '%%title%%', $replacements ) ) {
			$replacements['%%title%%'] = $clean;
		}
		return $replacements;
	}
);
