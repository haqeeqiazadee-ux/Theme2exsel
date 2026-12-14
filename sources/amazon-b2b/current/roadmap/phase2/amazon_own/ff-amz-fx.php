<?php
/**
 * ff-amz-fx.php — DISPLAY-ONLY currency conversion for the region layer.
 *
 * Founder directive 2026-08-21 ("region switch must change product prices"):
 * this file supplies the authoritative conversion contract that
 * config/exsel_region_contract.json reserved a slot for, and nothing more:
 *
 *   source      ECB euro foreign-exchange reference rates (eurofxref-daily.xml),
 *               refreshed by WP-cron daily plus a lazy, lock-guarded refresh
 *               when stale. Rates are stored in ONE wp_option, GBP-based.
 *   staleness   Rates older than 72h fail CLOSED: display falls back to GBP
 *               with the approved fallback copy. No rate, no conversion.
 *   rounding    Round-half-up to the currency exponent (2). No charm pricing.
 *   spread      None. Converted figures are marked "≈" (approximate) because
 *               they are reference-rate conversions, not quoted prices.
 *   charge      NEVER converted. WooCommerce order currency stays GBP on every
 *               cart/checkout/order/email surface (currency_policy.
 *               display_never_gates_payment is unchanged). Catalog surfaces
 *               only: home, shop, category, search, PDP.
 *
 * The region file's preference machinery is untouched — this reads the bundle
 * through ff_region_current() and converts what the customer SEES, exactly the
 * scope FF_REGION_CONVERSION_ENABLED gates.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

define( 'FF_FX_OPTION', 'ff_fx_rates_v1' );
define( 'FF_FX_STALE_HOURS', 72 );
define( 'FF_FX_SOURCE_URL', 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml' );

if ( ! function_exists( 'ff_fx_refresh' ) ) {
	/**
	 * Fetch ECB daily reference rates (EUR base) and store GBP-based crosses
	 * for every display-supported currency. Returns true on a stored update.
	 * Any failure leaves the previous option in place (stale beats poisoned).
	 */
	function ff_fx_refresh() {
		$resp = wp_remote_get( FF_FX_SOURCE_URL, array( 'timeout' => 12 ) );
		if ( is_wp_error( $resp ) || 200 !== (int) wp_remote_retrieve_response_code( $resp ) ) { return false; }
		$body = (string) wp_remote_retrieve_body( $resp );
		if ( '' === $body ) { return false; }

		// One flat element set; a regex read keeps libxml (and XXE surface) out.
		if ( ! preg_match_all( "/currency='([A-Z]{3})'\s+rate='([0-9.]+)'/", $body, $m, PREG_SET_ORDER ) ) { return false; }
		$eur_base = array();
		foreach ( $m as $row ) { $eur_base[ $row[1] ] = (float) $row[2]; }
		if ( empty( $eur_base['GBP'] ) || $eur_base['GBP'] <= 0 ) { return false; }

		$gbp_per_eur = $eur_base['GBP'];
		$rates       = array( 'EUR' => 1 / $gbp_per_eur );
		foreach ( array( 'USD', 'PLN', 'RON', 'CZK' ) as $code ) {
			if ( ! empty( $eur_base[ $code ] ) ) { $rates[ $code ] = $eur_base[ $code ] / $gbp_per_eur; }
		}
		// Reference-rate sanity gate: a GBP→EUR outside these bounds means a
		// parse or source fault, and a wrong rate is worse than no rate.
		if ( $rates['EUR'] < 0.8 || $rates['EUR'] > 1.8 ) { return false; }

		update_option( FF_FX_OPTION, array(
			'base'       => 'GBP',
			'rates'      => $rates,
			'fetched_at' => time(),
			'source'     => 'ecb-eurofxref-daily',
		), false );
		return true;
	}
}

if ( ! function_exists( 'ff_fx_rates' ) ) {
	/** Stored rate blob, lazily refreshed (lock-guarded) when stale/absent. */
	function ff_fx_rates() {
		$opt   = get_option( FF_FX_OPTION );
		$stale = empty( $opt['fetched_at'] ) || ( time() - (int) $opt['fetched_at'] ) > FF_FX_STALE_HOURS * 3600;
		if ( $stale && false === get_transient( 'ff_fx_refresh_lock' ) ) {
			set_transient( 'ff_fx_refresh_lock', 1, 10 * MINUTE_IN_SECONDS );
			if ( ff_fx_refresh() ) { $opt = get_option( FF_FX_OPTION ); }
		}
		return is_array( $opt ) ? $opt : array();
	}
}

if ( ! function_exists( 'ff_fx_rate' ) ) {
	/** GBP→$code rate, or null when absent/stale (callers fail closed). */
	function ff_fx_rate( $code ) {
		$opt = ff_fx_rates();
		if ( empty( $opt['rates'][ $code ] ) ) { return null; }
		if ( ( time() - (int) $opt['fetched_at'] ) > FF_FX_STALE_HOURS * 3600 ) { return null; }
		return (float) $opt['rates'][ $code ];
	}
}

if ( ! function_exists( 'ff_fx_display_state' ) ) {
	/**
	 * The single question every render path asks: are we converting, and how?
	 * Answers null unless EVERY gate passes — conversion flag, a non-baseline
	 * preferred currency, contract display support, and a fresh rate.
	 */
	function ff_fx_display_state() {
		static $state = false;
		if ( false !== $state ) { return $state; }
		$state = null;
		if ( ! function_exists( 'ff_region_current' ) || ! ff_region_conversion_enabled() ) { return $state; }
		$bundle = ff_region_current();
		$cur    = isset( $bundle['preferred_currency'] ) ? $bundle['preferred_currency'] : 'GBP';
		if ( 'GBP' === $cur || ! ff_region_currency_display_supported( $cur ) ) { return $state; }
		$rate = ff_fx_rate( $cur );
		if ( null === $rate ) { return $state; }
		$meta  = ff_region_currencies();
		$state = array(
			'cur'    => $cur,
			'symbol' => $meta[ $cur ]['symbol'],
			'rate'   => $rate,
		);
		return $state;
	}
}

if ( ! function_exists( 'ff_fx_catalog_context' ) ) {
	/**
	 * Converted display is CATALOG-ONLY. Money surfaces (cart, checkout,
	 * account/orders, emails, admin, feeds/REST) always render the charged
	 * currency. Fail closed: an unrecognised context is not a catalog.
	 */
	function ff_fx_catalog_context() {
		if ( is_admin() || wp_doing_ajax() || wp_doing_cron() ) { return false; }
		if ( defined( 'REST_REQUEST' ) && REST_REQUEST ) { return false; }
		if ( did_action( 'woocommerce_email_header' ) ) { return false; }
		if ( ! function_exists( 'is_cart' ) ) { return false; }
		if ( is_cart() || is_checkout() || is_account_page() ) { return false; }
		return is_front_page() || is_shop() || is_product_taxonomy() || is_product() || is_search();
	}
}

if ( ! function_exists( 'ff_fx_format' ) ) {
	/** "≈ €12.34" — the approximation marker is part of the contract. */
	function ff_fx_format( $gbp_amount, $state ) {
		$v = round( (float) $gbp_amount * $state['rate'], 2 );
		return '&asymp;&nbsp;' . $state['symbol'] . number_format( $v, 2, '.', ',' );
	}
}

if ( ! function_exists( 'ff_fx_filter_wc_price' ) ) {
	/**
	 * The one conversion hook: WooCommerce's final formatted-price filter.
	 * $unformatted is the true GBP float, so this never re-parses HTML and the
	 * stored/charged amount is untouched by construction.
	 */
	function ff_fx_filter_wc_price( $return, $price, $args, $unformatted ) {
		$state = ff_fx_display_state();
		if ( null === $state || ! ff_fx_catalog_context() ) { return $return; }
		if ( ! is_numeric( $unformatted ) ) { return $return; }
		return '<span class="woocommerce-Price-amount amount ff-fx-approx">'
			. ff_fx_format( $unformatted, $state ) . '</span>';
	}
}

if ( ! function_exists( 'ff_fx_charge_note' ) ) {
	/**
	 * The honesty line while conversion is live: catalog pages say what "≈"
	 * means; cart/checkout say what the card is actually charged. Replaces the
	 * pre-conversion fallback aside for converting customers (non-converting
	 * non-GBP preferences keep the original fallback line via the region file).
	 */
	function ff_fx_charge_note() {
		$state = ff_fx_display_state();
		if ( null === $state ) { return; }
		if ( function_exists( 'is_cart' ) && ( is_cart() || is_checkout() ) ) {
			$msg = sprintf( 'You\'ll be charged in GBP (£). Prices shown in %s elsewhere are approximate conversions at today\'s ECB reference rate.', $state['cur'] );
		} else {
			$msg = sprintf( 'Prices marked &asymp; are approximate %s conversions at today\'s ECB reference rate. You\'ll be charged in GBP (£).', $state['cur'] );
		}
		echo '<aside class="ff-region ff-region--fallback ff-fx-note" role="note">'
			. '<p class="ff-region__fallback">' . wp_kses( $msg, array() ) . '</p></aside>';
	}
}

if ( ! function_exists( 'ff_fx_homepage_js' ) ) {
	/**
	 * The homepage is BAKED static markup (generate_homepage.py): its prices
	 * are `.price[data-inc]` spans rewritten client-side by the VAT toggle, so
	 * server filters never see them. This observer converts any £-text price
	 * node once — idempotent ("≈" marks done) — and re-converts after the VAT
	 * toggle rewrites, without touching the baked script.
	 */
	function ff_fx_homepage_js() {
		$state = ff_fx_display_state();
		if ( null === $state || ! is_front_page() ) { return; }
		$cfg = wp_json_encode( array( 'symbol' => $state['symbol'], 'rate' => $state['rate'] ) );
		echo '<script>(function(){var FX=' . $cfg . ';'
			. 'function conv(el){var t=el.textContent;if(!t||t.charAt(0)==="≈")return;'
			. 'var m=t.match(/^£([0-9,]+\.?[0-9]*)$/);if(!m)return;'
			. 'var v=parseFloat(m[1].replace(/,/g,""))*FX.rate;'
			. 'el.textContent="≈ "+FX.symbol+v.toFixed(2);}'
			. 'function sweep(){document.querySelectorAll(".price").forEach(conv);}'
			. 'sweep();'
			. 'var mo=new MutationObserver(function(){mo.disconnect();sweep();observe();});'
			. 'function observe(){mo.observe(document.body,{subtree:true,childList:true,characterData:true});}'
			. 'observe();'
			. '})();</script>';
	}
}

if ( ! function_exists( 'ff_fx_cron_schedule' ) ) {
	function ff_fx_cron_schedule() {
		if ( ! wp_next_scheduled( 'ff_fx_refresh_daily' ) ) {
			wp_schedule_event( time() + HOUR_IN_SECONDS, 'daily', 'ff_fx_refresh_daily' );
		}
	}
}

if ( function_exists( 'ff_region_enabled' ) && ff_region_enabled() && ff_region_conversion_enabled() ) {
	add_filter( 'wc_price', 'ff_fx_filter_wc_price', 50, 4 );
	add_action( 'wp_footer', 'ff_fx_charge_note', 19 );
	add_action( 'wp_footer', 'ff_fx_homepage_js', 21 );
	add_action( 'init', 'ff_fx_cron_schedule', 30 );
	add_action( 'ff_fx_refresh_daily', 'ff_fx_refresh' );
}
