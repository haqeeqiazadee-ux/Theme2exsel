<?php
/**
 * Exsel decision-assistance layer.
 *
 * The first harness slice is intentionally deterministic: it turns existing,
 * authoritative WooCommerce/catalogue fields into short reason chips. It does
 * not call an AI provider, profile a visitor, write cookies, or invent claims.
 * Network AI remains a separate, default-off future gate.
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_exsel_assist_enabled' ) ) {
	function ff_exsel_assist_enabled() {
		return (bool) apply_filters( 'ff_exsel_assist_enabled', true );
	}
}

if ( ! function_exists( 'ff_exsel_product_reason_codes' ) ) {
	function ff_exsel_product_reason_codes( $product ) {
		if ( ! $product || ! is_a( $product, 'WC_Product' ) ) { return array(); }

		$reasons = array();
		if ( $product->is_in_stock() && $product->is_purchasable() ) {
			$reasons['purchasable'] = __( 'Currently purchasable', 'electro-child' );
		}

		$specs = $product->get_meta( 'ff_specs', true );
		if ( ! empty( $specs ) ) {
			$reasons['documented'] = __( 'Detailed specifications', 'electro-child' );
		}

		$moq_price = $product->get_meta( 'ff_moq_price', true );
		if ( '' !== (string) $moq_price ) {
			$reasons['business-pricing'] = __( 'Business quantity pricing', 'electro-child' );
		}

		if ( $product->get_sku() ) {
			$reasons['traceable'] = __( 'Traceable product reference', 'electro-child' );
		}

		return apply_filters( 'ff_exsel_product_reason_codes', $reasons, $product );
	}
}

if ( ! function_exists( 'ff_exsel_render_product_reasons' ) ) {
	function ff_exsel_render_product_reasons() {
		if ( ! ff_exsel_assist_enabled() || ! function_exists( 'wc_get_product' ) ) { return; }
		global $product;
		if ( ! $product ) { $product = wc_get_product( get_the_ID() ); }
		$reasons = ff_exsel_product_reason_codes( $product );
		if ( ! $reasons ) { return; }

		echo '<section class="ff-exsel-reasons" aria-labelledby="ff-exsel-reasons-title">';
		echo '<h2 id="ff-exsel-reasons-title">' . esc_html__( 'Why it may fit', 'electro-child' ) . '</h2>';
		echo '<p class="ff-exsel-reasons__note">' . esc_html__( 'Based on available catalogue fields', 'electro-child' ) . '</p>';
		echo '<ul>';
		foreach ( $reasons as $code => $label ) {
			echo '<li data-reason-code="' . esc_attr( $code ) . '">' . esc_html( $label ) . '</li>';
		}
		echo '</ul></section>';
	}
}
add_action( 'woocommerce_single_product_summary', 'ff_exsel_render_product_reasons', 11 );

if ( ! function_exists( 'ff_exsel_assist_css' ) ) {
	function ff_exsel_assist_css() {
		if ( ! function_exists( 'is_product' ) || ! is_product() ) { return; }
		echo '<style id="ff-exsel-assist">';
		echo '.ff-exsel-reasons{margin:14px 0 18px;padding:14px 16px;border:1px solid var(--ff-border,#d8e1e5);border-radius:var(--ff-radius-md,12px);background:var(--ff-surface-soft,#f4f8f9)}';
		echo '.ff-exsel-reasons h2{display:inline;margin:0;color:var(--ff-ink,#102a36);font:800 15px/1.35 var(--ff-font-display,Arial,sans-serif)}';
		echo '.ff-exsel-reasons__note{display:inline;margin:0 0 0 7px;color:var(--ff-muted,#52656d);font:500 12px/1.35 var(--ff-font,Arial,sans-serif)}';
		echo '.ff-exsel-reasons ul{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 0;padding:0;list-style:none}';
		echo '.ff-exsel-reasons li{margin:0;padding:6px 10px;border:1px solid var(--ff-border-strong,#b8c7cd);border-radius:999px;background:var(--ff-surface,#fff);color:var(--ff-ink,#102a36);font:700 12px/1.25 var(--ff-font,Arial,sans-serif)}';
		echo '@media (prefers-reduced-motion:reduce){.ff-exsel-reasons *{scroll-behavior:auto!important;transition:none!important}}';
		echo '</style>';
	}
}
add_action( 'wp_head', 'ff_exsel_assist_css', 99997 );

if ( ! function_exists( 'ff_exsel_browse_intents' ) ) {
	function ff_exsel_browse_intents() {
		return apply_filters( 'ff_exsel_browse_intents', array(
			'default'    => __( 'Default sorting', 'electro-child' ),
			'popularity' => __( 'Popular first', 'electro-child' ),
			'price'      => __( 'Lowest price', 'electro-child' ),
			'date'       => __( 'Newest', 'electro-child' ),
		) );
	}
}

if ( ! function_exists( 'ff_exsel_is_browse_route' ) ) {
	function ff_exsel_is_browse_route() {
		return ( function_exists( 'is_shop' ) && is_shop() )
			|| ( function_exists( 'is_product_category' ) && is_product_category() )
			|| ( function_exists( 'is_product_tag' ) && is_product_tag() )
			|| ( function_exists( 'is_product_taxonomy' ) && is_product_taxonomy() )
			|| ( function_exists( 'is_search' ) && is_search() );
	}
}

if ( ! function_exists( 'ff_exsel_render_browse_intents' ) ) {
	function ff_exsel_render_browse_intents() {
		if ( ! ff_exsel_assist_enabled() || ! ff_exsel_is_browse_route() ) { return; }
		$active = isset( $_GET['orderby'] ) ? sanitize_key( wp_unslash( $_GET['orderby'] ) ) : 'default';
		if ( ! array_key_exists( $active, ff_exsel_browse_intents() ) ) { $active = 'default'; }
		$base_url = remove_query_arg( 'orderby' );

		echo '<nav class="ff-exsel-intents" aria-label="' . esc_attr__( 'Explore this result set', 'electro-child' ) . '"><span>' . esc_html__( 'Quick views', 'electro-child' ) . '</span><ul>';
		foreach ( ff_exsel_browse_intents() as $key => $label ) {
			$url = 'default' === $key ? $base_url : add_query_arg( 'orderby', $key, $base_url );
			echo '<li><a href="' . esc_url( $url ) . '"' . ( $key === $active ? ' aria-current="page"' : '' ) . '>' . esc_html( $label ) . '</a></li>';
		}
		echo '</ul></nav>';
	}
}
add_action( 'woocommerce_before_shop_loop', 'ff_exsel_render_browse_intents', 7 );

if ( ! function_exists( 'ff_exsel_browse_intents_css' ) ) {
	function ff_exsel_browse_intents_css() {
		if ( ! ff_exsel_is_browse_route() ) { return; }
		echo '<style id="ff-exsel-intents">';
		echo '.ff-exsel-intents{display:flex;align-items:center;gap:12px;clear:both;margin:0 0 14px;padding:10px 12px;border:1px solid var(--ff-border,#d8e1e5);border-radius:var(--ff-radius-md,12px);background:var(--ff-surface-soft,#f4f8f9);overflow-x:auto;scrollbar-width:thin}';
		echo '.ff-exsel-intents>span{flex:0 0 auto;color:var(--ff-muted,#52656d);font:800 12px/1.2 var(--ff-font,Arial,sans-serif);text-transform:uppercase;letter-spacing:.04em}';
		echo '.ff-exsel-intents ul{display:flex;gap:7px;margin:0;padding:0;list-style:none}.ff-exsel-intents li{margin:0}';
		echo '.ff-exsel-intents a{display:block;min-height:36px;padding:9px 12px;border:1px solid var(--ff-border-strong,#b8c7cd);border-radius:999px;background:var(--ff-surface,#fff);color:var(--ff-ink,#102a36);font:750 13px/1.2 var(--ff-font,Arial,sans-serif);text-decoration:none;white-space:nowrap}';
		echo '.ff-exsel-intents a:hover{border-color:var(--ff-accent,#087f8c)}.ff-exsel-intents a[aria-current="page"]{border-color:var(--ff-accent,#087f8c);background:var(--ff-accent-soft,#e5f5f4);color:var(--ff-ink,#102a36)}';
		echo '.ff-exsel-intents a:focus-visible{outline:3px solid var(--ff-focus,#ffbf47);outline-offset:2px}';
		echo '</style>';
	}
}
add_action( 'wp_head', 'ff_exsel_browse_intents_css', 99997 );
