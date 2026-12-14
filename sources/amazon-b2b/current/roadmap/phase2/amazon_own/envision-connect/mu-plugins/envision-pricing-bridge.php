<?php
/**
 * Plugin Name: Envision Connect — pricing bridge (prices after login)
 * Description: Supplies theme2exsel the small region-layer contract it needs to show prices (destination and price presentation), and switches priced mode on only for logged-in trade accounts. Guests keep "Price on enquiry" and the quote list; signed-in buyers see net + VAT prices, add to basket and the WooCommerce checkout. Installed 2026-10-16 for envision-connect.com.
 * Version: 1.0.0
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/** Tenant launch scope, independent of the merchant's legal address. */
function envision_uk_launch() {
	return 'yes' === get_option( 'envision_uk_launch', 'no' );
}

function envision_launch_customer_location( $location ) {
	return envision_uk_launch() ? 'GB' : $location;
}
add_filter( 'woocommerce_customer_default_location', 'envision_launch_customer_location' );

/** Add-ons load Elementor on native product pages without its usual document setup. */
add_action( 'wp_print_footer_scripts', static function () {
	if ( function_exists( 'is_product' ) && is_product() && class_exists( '\Elementor\Plugin' )
		&& ! did_action( 'elementor/frontend/after_enqueue_scripts' ) ) {
		$frontend = \Elementor\Plugin::instance()->frontend;
		if ( $frontend ) { $frontend->enqueue_scripts(); }
	}
}, 5 );


/** EU routes (founder 2026-11-23): the EU members other than the NL. They are sold B2B only, to a VIES-verified business
 * in the delivery country (reverse charge), at the per-country price Set Prices proves (envision-nl-price.php, EU section). */
function envision_eu_b2b_countries() {
	return array( 'AT', 'BE', 'BG', 'CY', 'CZ', 'DE', 'DK', 'EE', 'ES', 'FI', 'FR', 'GR', 'HR', 'HU', 'IE', 'IT', 'LT', 'LU', 'LV', 'MT',
		'PL', 'PT', 'RO', 'SE', 'SI', 'SK' );
}

function envision_eu_b2b_country( $country ) {
	return in_array( strtoupper( (string) $country ), envision_eu_b2b_countries(), true );
}

/** Store destination: UK launch, otherwise customer country or merchant base. */
function envision_store_destination() {
	if ( envision_uk_launch() ) {
		// The store sells to the UK and the Netherlands, each at its own VAT rate, and to businesses in the other EU members
		// (reverse charge). Goods are taxed where they are delivered.
		$customer = ( function_exists( 'WC' ) && WC() && isset( WC()->customer ) ) ? WC()->customer : null;
		$country  = strtoupper( $customer ? (string) ( $customer->get_shipping_country() ?: $customer->get_billing_country() ) : '' );
		if ( 'NL' === $country ) {
			return 'NL';
		}
		return envision_eu_b2b_country( $country ) ? $country : 'GB';
	}
	$dest = '';
	if ( function_exists( 'WC' ) && WC() && isset( WC()->customer ) && WC()->customer ) {
		$dest = (string) WC()->customer->get_billing_country();
	}
	if ( ! preg_match( '/^[A-Z]{2}$/', $dest ) && function_exists( 'wc_get_base_location' ) ) {
		$base = wc_get_base_location();
		$dest = isset( $base['country'] ) ? (string) $base['country'] : '';
	}
	return preg_match( '/^[A-Z]{2}$/', $dest ) ? $dest : 'NL';
}

if ( ! function_exists( 'ff_region_price_presentation' ) ) {
	/**
	 * Price presentation per destination. Mirrors the theme's own table
	 * (theme2exsel_presentation_rule(), founder ruling D3, 2026-09-25) so the cross-check passes.
	 *
	 * @param string $destination Two-letter country code.
	 * @return array{price_presentation:string,presentation_rule_id:string}
	 */
	function ff_region_price_presentation( $destination ) {
		$table = array(
			'GB' => 'net_plus_vat',
			'NL' => 'net_plus_vat',
			'US' => 'us_tax_breakdown',
		);
		$code  = strtoupper( (string) $destination );
		return array(
			'price_presentation'   => isset( $table[ $code ] ) ? $table[ $code ] : 'all_inclusive',
			'presentation_rule_id' => 'FOUNDER-D3-PRICE-PRESENTATION-20260925',
		);
	}
}

if ( ! function_exists( 'ff_region_destination' ) ) {
	/** The current request's destination. */
	function ff_region_destination() {
		return array( 'destination' => envision_store_destination() );
	}
}

if ( ! function_exists( 'ff_region_locale_default_destination' ) ) {
	/** Default destination for crawlers and no-cookie visitors: the shop base. */
	function ff_region_locale_default_destination( $slug = '' ) {
		return envision_store_destination();
	}
}

if ( ! function_exists( 'ff_region_locale_from_request' ) ) {
	/** No language routing on this store; let the theme fall back to its default locale. */
	function ff_region_locale_from_request() {
		return '';
	}
}

/*
 * Prices are public (founder 2026-11-11: "show the prices without login ... difficult to gain traction without showing
 * prices"), replacing the 2026-11-08 ruling that only signed-in customers saw them. Buying still needs a trade account:
 * products are purchasable only when signed in (below), and the basket and checkout APIs stay behind the login.
 */
add_filter(
	'theme2exsel_show_prices',
	function ( $on ) {
		return (bool) $on;
	},
	10,
	1
);

/** The trade login gate on the Store API's basket and checkout routes (product data, prices included, is public). */
function envision_trade_store_api_access( $result, $server, $request ) {
	if ( 'OPTIONS' === $request->get_method()
		|| ! preg_match( '#^/wc/store/(?:(?:v[0-9]+|__experimental)/)?(?:cart|checkout|batch)(?:/|$)#i', $request->get_route() ) ) {
		return $result;
	}
	nocache_headers();
	if ( ! is_user_logged_in() && ! envision_guest_checkout_on() ) {
		return is_wp_error( $result ) ? $result : new WP_Error( 'envision_trade_account_required',
			'Sign in to your Trade account to access prices and the basket.', array( 'status' => 401 ) );
	}
	return $result;
}
add_filter( 'rest_pre_dispatch', 'envision_trade_store_api_access', 99, 3 );

/**
 * Guest checkout for priced lots (founder decision 2026-11-29; marketing strategy v3). Off unless the option
 * envision_guest_checkout is exactly 'yes', so the code can ship dark and be switched on at launch. Quote-only
 * (unpriced) products stay unbuyable for everyone: envision-cart-price-guard.php still requires a positive price.
 */
function envision_guest_checkout_on(): bool {
	return 'yes' === get_option( 'envision_guest_checkout', 'no' ) || envision_guest_test_cookie_valid();
}

/**
 * Private test path (ruling R6, 2 Dec 2026): proves guest checkout on the live store WITHOUT switching it on for the public.
 * A request that carries the signed cookie envision_gc_test behaves as if the flag were on for that request only. The cookie is
 * "<expiry>.<nonce>.<hmac>": HMAC-SHA256 of "guest-checkout-test|<expiry>|<nonce>" under the server-side option
 * envision_guest_test_secret (at least 32 characters; absent or short = the path is closed), valid for at most 2 hours from now.
 * Replay protection (Codex DEP-R1-01): the cookie is bound to the first client that presents it. The server durably remembers a keyed hash of
 * that client's address under the nonce; the same cookie from any other address is refused, so a copied or
 * leaked cookie is useless to anyone else once the tester has used it, and closing the path (deleting the secret) kills every cookie.
 * Only the keyed hash is stored, never the address, in two small non-autoloaded option rows per test cookie (envision_gct_<nonce>[_b]).
 */
function envision_guest_test_cookie_valid(): bool {
	static $memo = null;
	$cookie = isset( $_COOKIE['envision_gc_test'] ) && is_string( $_COOKIE['envision_gc_test'] ) ? $_COOKIE['envision_gc_test'] : '';
	$addr   = isset( $_SERVER['REMOTE_ADDR'] ) && is_string( $_SERVER['REMOTE_ADDR'] ) ? $_SERVER['REMOTE_ADDR'] : '';
	$secret = get_option( 'envision_guest_test_secret', '' );
	$id     = $cookie . '|' . $addr . '|' . ( is_string( $secret ) ? $secret : '' );
	if ( null !== $memo && $memo[0] === $id ) {
		return $memo[1];   // one request, one verdict: this is called for every product the page checks
	}
	$ok   = envision_guest_test_cookie_check( $cookie );
	$memo = array( $id, $ok );
	return $ok;
}

function envision_guest_test_cookie_check( string $cookie ): bool {
	$secret = get_option( 'envision_guest_test_secret', '' );
	if ( ! is_string( $secret ) || strlen( $secret ) < 32 || '' === $cookie ) {
		return false;
	}
	$parts = explode( '.', wp_unslash( $cookie ) );
	if ( 3 !== count( $parts ) || ! ctype_digit( $parts[0] ) || ! preg_match( '/^[0-9a-f]{16}$/', $parts[1] ) || ! preg_match( '/^[0-9a-f]{64}$/', $parts[2] ) ) {
		return false;
	}
	$expiry = (int) $parts[0];
	if ( $expiry <= time() || $expiry > time() + 7200 ) {
		return false;
	}
	if ( ! hash_equals( hash_hmac( 'sha256', 'guest-checkout-test|' . $expiry . '|' . $parts[1], $secret ), $parts[2] ) ) {
		return false;
	}
	$addr = isset( $_SERVER['REMOTE_ADDR'] ) && is_string( $_SERVER['REMOTE_ADDR'] ) ? $_SERVER['REMOTE_ADDR'] : '';
	if ( '' === $addr ) {
		return false;
	}
	$bind  = hash_hmac( 'sha256', 'client|' . $addr, $secret );
	$claim = 'envision_gct_' . $parts[1];
	// First use (Codex DEP-R2-03): an atomic, durable claim. add_option inserts the row only once, with a constant value, so of two
	// concurrent first uses exactly one wins; the binding is a second row written by the winner. Nothing is evicted before the
	// cookie expires, and ANY storage failure (claim or binding not written) refuses access instead of opening it.
	if ( add_option( $claim, '1', '', 'no' ) ) {
		return (bool) add_option( $claim . '_b', $bind, '', 'no' );
	}
	$seen = get_option( $claim . '_b', false );
	return is_string( $seen ) && hash_equals( $seen, $bind );
}

/* A test-path response is never cached, so a cached "Sign in to buy" page cannot hide the guest basket form. */
add_action(
	'send_headers',
	static function () {
		if ( envision_guest_test_cookie_valid() ) {
			nocache_headers();
			do_action( 'litespeed_control_set_nocache', 'envision guest checkout test path' );
		}
	}
);

/** A guest may buy this product: the flag is on and the product has a positive price. */
function envision_guest_can_buy( $product ): bool {
	if ( ! envision_guest_checkout_on() || ! is_object( $product ) || ! is_callable( array( $product, 'get_price' ) ) ) {
		return false;
	}
	$price = $product->get_price();
	return is_numeric( $price ) && (float) $price > 0;
}

/** Buying needs a trade account (a guest sees the price and is asked to sign in), unless guest checkout is on for a priced lot. */
function envision_trade_purchasable( $purchasable, $product = null ) {
	if ( ( defined( 'WP_CLI' ) && WP_CLI ) || wp_doing_cron() || ( is_admin() && ! wp_doing_ajax() ) ) {
		return $purchasable;
	}
	if ( ! is_user_logged_in() && envision_guest_can_buy( $product ) ) {
		// A guest the flag (or the private test cookie) lets buy a priced lot. The live store carries a legacy Code Snippet ("Hide
		// Price Login", priority 10) that answers false for every signed-out visitor, so $purchasable cannot be trusted here: for a
		// plain (simple) product apply WooCommerce's own rule (exists, published, has a price) instead. Any other product type keeps
		// the answer it already had, and later filters (price guard, NL price) still run after this one.
		if ( is_callable( array( $product, 'is_type' ) ) && $product->is_type( 'simple' ) && is_callable( array( $product, 'exists' ) ) ) {
			$core = $product->exists() && 'publish' === $product->get_status() && '' !== $product->get_price();
			return $core && (bool) apply_filters( 'theme2exsel_show_prices', true );
		}
	}
	$may_buy = is_user_logged_in() || envision_guest_can_buy( $product );
	return (bool) $purchasable && $may_buy && (bool) apply_filters( 'theme2exsel_show_prices', true );
}
add_filter( 'woocommerce_is_purchasable', 'envision_trade_purchasable', 20, 2 );
add_filter( 'woocommerce_variation_is_purchasable', 'envision_trade_purchasable', 20, 2 );

/* One switch: while the flag is on, WooCommerce's own guest-checkout setting reads 'yes', so checkout does not demand a login. */
add_filter(
	'pre_option_woocommerce_enable_guest_checkout',
	static function ( $pre ) {
		return envision_guest_checkout_on() ? 'yes' : $pre;
	}
);

/* The theme asks before it swaps "Sign in to buy" for the basket form (theme2exsel/inc/product.php). */
add_filter(
	'theme2exsel_guest_can_buy',
	static function ( $can, $product ) {
		return (bool) $can || envision_guest_can_buy( $product );
	},
	10,
	2
);

/** Canonical VAT input for the existing theme field; VIES owns registry validity. */
function envision_vies_identity( $raw, $country ) {
	$country = strtoupper( (string) $country );
	$eu = function_exists( 'WC' ) && WC()->countries ? WC()->countries->get_european_union_countries() : array();
	if ( ! in_array( $country, $eu, true ) ) { return null; }
	if ( ! is_string( $raw ) || strlen( $raw ) > 80 ) { return false; }
	$vat = strtoupper( preg_replace( '/[\s.\-]+/', '', $raw ) );
	$prefix = 'GR' === $country ? 'EL' : $country;
	if ( substr( $vat, 0, 2 ) === $prefix || ( 'GR' === $country && substr( $vat, 0, 2 ) === 'GR' ) ) {
		$number = substr( $vat, 2 );
	} else {
		$number = $vat;
	}
	$pattern = 'IE' === $country ? '/^[A-Z0-9+*]{6,14}$/' : '/^[A-Z0-9]{6,14}$/';
	if ( ! preg_match( $pattern, $number ) ) { return false; }
	if ( function_exists( 'theme2exsel_vat_number_valid' ) && ! theme2exsel_vat_number_valid( $raw, $country ) ) { return false; }
	return array( 'country' => $prefix, 'number' => $number, 'vat' => $prefix . $number );
}

if ( ! function_exists( 'envision_vies_http_request' ) ) {
	/**
	 * Fixed official endpoint. Hostinger's WP Requests transport closes this connection;
	 * its native verified-TLS HTTP/1.1 cURL transport was tested successfully instead.
	 * No redirects, retries, credentials, customer names or addresses are sent.
	 */
	function envision_vies_http_request( $payload ) {
		if ( ! function_exists( 'curl_init' ) ) { return new WP_Error( 'vies_transport', 'VAT service unavailable.' ); }
		$body = '';
		$handle = curl_init( 'https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number' );
		if ( false === $handle ) { return new WP_Error( 'vies_transport', 'VAT service unavailable.' ); }
		curl_setopt_array( $handle, array(
			CURLOPT_POST => true, CURLOPT_POSTFIELDS => wp_json_encode( $payload ),
			CURLOPT_HTTPHEADER => array( 'Content-Type: application/json', 'Accept: application/json' ),
			CURLOPT_HTTP_VERSION => CURL_HTTP_VERSION_1_1,
			CURLOPT_CONNECTTIMEOUT => 4, CURLOPT_TIMEOUT => 8,
			CURLOPT_FOLLOWLOCATION => false, CURLOPT_MAXREDIRS => 0,
			CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2,
			CURLOPT_WRITEFUNCTION => static function ( $curl, $chunk ) use ( &$body ) {
				if ( strlen( $body ) + strlen( $chunk ) > 16384 ) { return 0; }
				$body .= $chunk;
				return strlen( $chunk );
			},
		) );
		$ok = curl_exec( $handle );
		$status = (int) curl_getinfo( $handle, CURLINFO_HTTP_CODE );
		curl_close( $handle );
		return false === $ok ? new WP_Error( 'vies_transport', 'VAT service unavailable.' )
			: array( 'response' => array( 'code' => $status ), 'body' => $body );
	}
}

/** Return valid, invalid, unsupported or unavailable; never turn an outage into approval. */
function envision_vies_check( $raw, $country ) {
	$id = envision_vies_identity( $raw, $country );
	$result = array( 'status' => null === $id ? 'unsupported' : 'invalid', 'checked_at' => time(), 'vat' => '', 'country' => '', 'reference' => '' );
	if ( ! is_array( $id ) ) { return $result; }
	$result['vat'] = $id['vat'];
	$result['country'] = $id['country'];
	$key = 'envision_vies_' . hash_hmac( 'sha256', $id['vat'], wp_salt( 'auth' ) );
	$cached = get_transient( $key );
	if ( is_array( $cached ) && ( $cached['vat'] ?? '' ) === $id['vat']
		&& ( $cached['country'] ?? '' ) === $id['country'] && is_string( $cached['reference'] ?? null )
		&& in_array( $cached['status'] ?? '', array( 'valid', 'invalid', 'unavailable' ), true )
		&& is_int( $cached['checked_at'] ?? null ) && $cached['checked_at'] <= time()
		&& time() - $cached['checked_at'] < ( 'valid' === $cached['status'] ? 900 : ( 'invalid' === $cached['status'] ? 300 : 30 ) ) ) {
		return $cached;
	}
	$result['status'] = 'unavailable';
	// Bound uncached provider calls per signed Woo session; cached lookups cost no call.
	if ( WC()->session ) {
		$budget = WC()->session->get( 'envision_vies_budget', array() );
		if ( ! is_array( $budget ) || (int) ( $budget['start'] ?? 0 ) < time() - 60 ) { $budget = array( 'start' => time(), 'count' => 0 ); }
		if ( (int) ( $budget['count'] ?? 0 ) >= 8 ) { return $result; }
		$budget['count'] = (int) ( $budget['count'] ?? 0 ) + 1;
		WC()->session->set( 'envision_vies_budget', $budget );
	}
	$response = envision_vies_http_request( array( 'countryCode' => $id['country'], 'vatNumber' => $id['number'] ) );
	if ( ! is_wp_error( $response ) && 200 === wp_remote_retrieve_response_code( $response ) ) {
		$data = json_decode( wp_remote_retrieve_body( $response ), true );
		$date = is_array( $data ) && is_string( $data['requestDate'] ?? null ) ? strtotime( $data['requestDate'] ) : false;
		if ( is_array( $data ) && is_bool( $data['valid'] ?? null )
			&& ( $data['countryCode'] ?? '' ) === $id['country'] && ( $data['vatNumber'] ?? '' ) === $id['number']
			&& false !== $date && abs( time() - $date ) < 900 ) {
			$result['status'] = $data['valid'] ? 'valid' : 'invalid';
			$result['reference'] = is_string( $data['requestIdentifier'] ?? null ) ? substr( sanitize_text_field( $data['requestIdentifier'] ), 0, 256 ) : '';
		}
	}
	set_transient( $key, $result, 'valid' === $result['status'] ? 900 : ( 'invalid' === $result['status'] ? 300 : 30 ) );
	return $result;
}

/** Attach to the existing format validator; non-EU numbers keep its existing behavior. */
function envision_vies_theme_result( $previous, $vat, $country ) {
	if ( envision_uk_launch() && ! envision_eu_b2b_country( $country ) ) { return $previous; }   // UK launch: VIES for EU B2B only
	if ( null !== $previous ) { return $previous; }
	$result = envision_vies_check( $vat, $country );
	if ( 'unsupported' === $result['status'] ) { return $previous; }
	if ( 'unavailable' === $result['status'] ) { return new WP_Error( 'vies_unavailable', 'VAT service unavailable. Retry or leave the optional VAT field blank.' ); }
	return 'valid' === $result['status'];
}

/** Apply only verified cross-border goods, matching billing/VAT and shipping country. */
function envision_vies_should_exempt( $context ) {
	if ( envision_uk_launch() && ! ( is_array( $context ) && envision_eu_b2b_country( $context['billing_country'] ?? '' ) ) ) {
		return false;   // UK launch: only a business in an EU member other than the NL is reverse-charged (EU routes 2026-11-23)
	}
	$base = wc_get_base_location();
	return is_array( $context ) && 'valid' === ( $context['result']['status'] ?? '' )
		&& (int) ( $context['result']['checked_at'] ?? 0 ) <= time()
		&& time() - (int) $context['result']['checked_at'] < 900
		&& ! empty( $context['company_present'] )
		&& ! empty( $context['billing_country'] ) && $context['billing_country'] !== ( $base['country'] ?? '' )
		&& $context['billing_country'] === ( $context['shipping_country'] ?? '' )
		&& WC()->cart && WC()->cart->needs_shipping();
}

/** Re-evaluate current input before totals/order validation; optional blank restores VAT. */
function envision_vies_update_customer( $posted ) {
	if ( ! WC()->session || ! WC()->customer || ! is_array( $posted ) ) { return; }
	$country = isset( $posted['billing_country'] ) && is_string( $posted['billing_country'] ) ? strtoupper( $posted['billing_country'] ) : '';
	if ( envision_uk_launch() && ! envision_eu_b2b_country( $country ) ) {   // UK launch: VIES for EU B2B only (EU routes 2026-11-23)
		WC()->session->set( 'envision_vies_context', null );
		WC()->customer->set_is_vat_exempt( false );
		return;
	}
	$vat = isset( $posted['billing_vat_number'] ) && is_string( $posted['billing_vat_number'] ) ? $posted['billing_vat_number'] : '';
	$company = isset( $posted['billing_company'] ) && is_string( $posted['billing_company'] ) ? substr( sanitize_text_field( $posted['billing_company'] ), 0, 200 ) : '';
	$ship = ! empty( $posted['ship_to_different_address'] ) ? ( $posted['shipping_country'] ?? '' ) : $country;
	$ship = is_string( $ship ) ? strtoupper( $ship ) : '';
	$context = array( 'billing_country' => $country, 'shipping_country' => $ship, 'company_present' => '' !== trim( $company ),
		'result' => '' === trim( $vat ) ? array( 'status' => 'empty', 'checked_at' => time(), 'vat' => '' ) : envision_vies_check( $vat, $country ) );
	WC()->customer->set_billing_company( $company );
	WC()->session->set( 'envision_vies_context', $context );
	WC()->customer->set_is_vat_exempt( envision_vies_should_exempt( $context ) );
}

function envision_vies_update_review( $post_data ) {
	$posted = array();
	wp_parse_str( $post_data, $posted );
	envision_vies_update_customer( $posted );
}

/** Do not let an old session exemption survive expiry or destination/company changes. */
function envision_vies_cart_exemption( $cart ) {
	if ( ! WC()->customer || ! WC()->session || ( is_admin() && ! defined( 'DOING_AJAX' ) ) ) { return; }
	$ctx = WC()->session->get( 'envision_vies_context' );
	$matches = is_array( $ctx ) && $ctx['billing_country'] === WC()->customer->get_billing_country()
		&& $ctx['shipping_country'] === WC()->customer->get_shipping_country()
		&& ! empty( trim( WC()->customer->get_billing_company() ) );
	WC()->customer->set_is_vat_exempt( $matches && envision_vies_should_exempt( $ctx ) );
}

function envision_vies_checkout_fields( $fields ) {
	if ( envision_uk_launch() && isset( $fields['billing']['billing_vat_number'] ) ) {
		// EU routes: the field is kept for an EU business (reverse charge) but hidden unless the billing country is one of the EU
		// members other than the NL (envision_vies_eu_field_script), so UK and NL checkouts look as before (Codex PR 371 R1 #9).
		$fields['billing']['billing_vat_number']['description'] = __( 'Required for delivery to your EU country (reverse charge).', 'envision' );
		$fields['billing']['billing_vat_number']['required']    = false;
		$fields['billing']['billing_vat_number']['class'][]     = 'envision-eu-vat';
	}
	foreach ( array( 'billing_vat_number', 'billing_company' ) as $key ) {
		if ( isset( $fields['billing'][ $key ] ) ) { $fields['billing'][ $key ]['class'][] = 'update_totals_on_change'; }
	}
	return $fields;
}

/** Preserve the minimum VIES audit evidence on the existing protected Woo order. */
function envision_vies_order_evidence( $order, $posted ) {
	$ctx = WC()->session ? WC()->session->get( 'envision_vies_context' ) : null;
	if ( WC()->customer->get_is_vat_exempt() ) {
		$id = envision_vies_identity( $posted['billing_vat_number'] ?? '', $posted['billing_country'] ?? '' );
		$ship = ! empty( $posted['ship_to_different_address'] ) ? ( $posted['shipping_country'] ?? '' ) : ( $posted['billing_country'] ?? '' );
		if ( ! envision_vies_should_exempt( $ctx ) || ! is_array( $id ) || $id['vat'] !== ( $ctx['result']['vat'] ?? '' )
			|| ( $posted['billing_country'] ?? '' ) !== $ctx['billing_country'] || $ship !== $ctx['shipping_country']
			|| empty( trim( (string) ( $posted['billing_company'] ?? '' ) ) ) ) {
			throw new Exception( 'Your VAT details changed. Review the checkout totals before paying.' );
		}
	}
	if ( ! is_array( $ctx ) || ! in_array( $ctx['result']['status'] ?? '', array( 'valid', 'invalid' ), true ) ) { return; }
	$order->update_meta_data( '_envision_vies', array( 'status' => $ctx['result']['status'], 'vat_number' => $ctx['result']['vat'],
		'checked_at' => gmdate( 'c', $ctx['result']['checked_at'] ), 'reference' => $ctx['result']['reference'],
		'reverse_charge' => WC()->customer->get_is_vat_exempt() ? 'yes' : 'no' ) );
}

function envision_vies_email_fields( $fields, $sent_to_admin, $order ) {
	$evidence = $order->get_meta( '_envision_vies' );
	if ( is_array( $evidence ) && 'valid' === ( $evidence['status'] ?? '' ) ) {
		$fields['envision_vat_number'] = array( 'label' => 'VAT number', 'value' => $evidence['vat_number'] );
		$fields['envision_vies_date'] = array( 'label' => 'VIES verified at', 'value' => $evidence['checked_at'] );
		if ( 'yes' === ( $evidence['reverse_charge'] ?? '' ) ) {
			$fields['envision_vat_treatment'] = array( 'label' => 'VAT treatment', 'value' => 'VAT-exempt intra-community supply (Article 138).' );
		}
	}
	return $fields;
}

function envision_vies_status_html() {
	$ctx = WC()->session ? WC()->session->get( 'envision_vies_context' ) : null;
	$status = is_array( $ctx ) ? ( $ctx['result']['status'] ?? '' ) : '';
	$message = '';
	if ( 'valid' === $status ) {
		$message = envision_vies_should_exempt( $ctx ) ? 'VAT number verified. Cross-border VAT exemption applied; verification is recorded with your order.' : 'VAT number verified. VAT remains applicable for these billing and delivery details.';
	} elseif ( 'invalid' === $status ) {
		$message = 'VAT number not confirmed. Check the number or leave the optional field blank to continue with VAT.';
	} elseif ( 'unavailable' === $status ) {
		$message = 'VAT verification is temporarily unavailable. Retry, request a quote, or leave the optional field blank to continue with VAT.';
	}
	return '<div id="envision-vat-status" role="status" aria-live="polite">' . esc_html( $message ) . '</div>';
}

function envision_vies_review_fragments( $fragments ) {
	$fragments['#envision-vat-status'] = envision_vies_status_html();
	$fragments['.cx--checkout .cx__head .answer'] = '<p class="answer">Your details, delivery and payment on one page. Review the tax, delivery and final total below before paying.</p>';
	return $fragments;
}

add_filter( 'theme2exsel_vat_number_vies_result', 'envision_vies_theme_result', 10, 3 );
add_filter( 'woocommerce_checkout_fields', 'envision_vies_checkout_fields', 20 );

/** UK launch: show the VAT-number field only while the billing country is an EU member other than the NL, and follow country switches
 * on the checkout page (EU routes, Codex PR 371 R1 #9). The server ignores a VAT number for any other country (update_customer). */
function envision_vies_eu_field_script() {
	if ( ! envision_uk_launch() || ! function_exists( 'is_checkout' ) || ! is_checkout() ) {
		return;
	}
	$countries = wp_json_encode( envision_eu_b2b_countries() );
	echo "<script>(function(){var eu={$countries};function sync(){var c=document.getElementById('billing_country'),f=document.querySelector('.envision-eu-vat');"
		. "if(!f){return;}var on=!!c&&eu.indexOf(String(c.value||'').toUpperCase())>-1;f.style.display=on?'':'none';"
		. "if(!on){var i=document.getElementById('billing_vat_number');if(i){i.value='';}}}"
		. "document.addEventListener('change',function(e){if(e.target&&e.target.id==='billing_country'){sync();}});"
		. "if(window.jQuery){jQuery(document.body).on('updated_checkout country_to_state_changed',sync);}sync();})();</script>\n";
}
add_action( 'wp_footer', 'envision_vies_eu_field_script', 30 );
add_action( 'woocommerce_checkout_update_order_review', 'envision_vies_update_review', 5 );
add_action( 'woocommerce_before_checkout_process', static function () { envision_vies_update_customer( wp_unslash( $_POST ) ); }, 5 );
add_action( 'woocommerce_before_calculate_totals', 'envision_vies_cart_exemption', 5 );
add_action( 'woocommerce_checkout_create_order', 'envision_vies_order_evidence', 20, 2 );
add_filter( 'woocommerce_email_order_meta_fields', 'envision_vies_email_fields', 20, 3 );
add_action( 'woocommerce_checkout_after_customer_details', static function () { echo envision_vies_status_html(); } );
add_filter( 'woocommerce_update_order_review_fragments', 'envision_vies_review_fragments' );
