<?php
/**
 * Plugin Name: Envision Connect — Netherlands price (Set Prices v4)
 * Description: NL deliveries are sold at the Netherlands price Set Prices writes (envision_nl_price_ex + envision_nl_ship_unit_ex, ex VAT,
 * delivery to the NL included), with NL VAT added by WooCommerce as today. A Set Prices product without a verified NL price cannot be
 * bought for NL delivery (price on enquiry), including when the buyer switches the delivery country to the NL at checkout.
 * Founder 2026-11-23: points 2 and 4 of the pricing build (NL pricing on the founder VAT rule; volume ladder on the price shown).
 * EU routes (founder 2026-11-23): delivery to the other EU members is B2B only, at the per-country price set_prices_eu.py proves daily
 * (envision_eu_prices: expires after 26 hours and is void once the product's price, MOQ, maximum or ladder changes).
 * Version: 1.1.0
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_NL_PRICE_KEY = 'envision_nl_price_ex';
const ENVISION_NL_SHIP_KEY  = 'envision_nl_ship_unit_ex';

/** True when this request delivers to the Netherlands (the pricing bridge's own destination). */
function envision_nl_is_nl() {
	return function_exists( 'envision_store_destination' ) && 'NL' === envision_store_destination();
}

/** The product whose meta holds the Set Prices fields (a variation reads its parent). */
function envision_nl_source_id( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return 0;
	}
	return $product->is_type( 'variation' ) ? (int) $product->get_parent_id() : (int) $product->get_id();
}

/** A Set Prices product: it carries the UK shipping-per-piece part. Only these are re-priced for the NL. */
function envision_nl_managed( $product ) {
	$id = envision_nl_source_id( $product );
	return $id > 0 && '' !== (string) get_post_meta( $id, 'ff_ship_unit_ex', true );
}

/** The NL shelf price ex VAT (goods + NL delivery per piece), or null when the product has no verified NL price. */
function envision_nl_shelf_ex( $product ) {
	$id    = envision_nl_source_id( $product );
	$price = (string) get_post_meta( $id, ENVISION_NL_PRICE_KEY, true );
	$ship  = (string) get_post_meta( $id, ENVISION_NL_SHIP_KEY, true );
	if ( ! is_numeric( $price ) || ! is_numeric( $ship ) || (float) $price <= 0 || (float) $ship < 0 ) {
		return null;
	}
	return wc_format_decimal( (float) $price + (float) $ship, 2 );
}

/** NL delivery: the NL shelf price, or no price at all (enquiry) for a Set Prices product without one. Runs before the tier plugin (99). */
function envision_nl_price( $price, $product ) {
	if ( ! envision_nl_is_nl() || ! envision_nl_managed( $product ) ) {
		return $price;
	}
	$nl = envision_nl_shelf_ex( $product );
	return null === $nl ? '' : $nl;
}
add_filter( 'woocommerce_product_get_price', 'envision_nl_price', 5, 2 );
add_filter( 'woocommerce_product_get_regular_price', 'envision_nl_price', 5, 2 );
add_filter( 'woocommerce_product_variation_get_price', 'envision_nl_price', 5, 2 );
add_filter( 'woocommerce_product_variation_get_regular_price', 'envision_nl_price', 5, 2 );

/** No sale price for an NL delivery of a Set Prices product (Set Prices never sets one; this keeps the NL price the price paid). */
function envision_nl_sale_price( $price, $product ) {
	return envision_nl_is_nl() && envision_nl_managed( $product ) ? '' : $price;
}
add_filter( 'woocommerce_product_get_sale_price', 'envision_nl_sale_price', 5, 2 );
add_filter( 'woocommerce_product_variation_get_sale_price', 'envision_nl_sale_price', 5, 2 );

/** Prices vary by delivery country: keep WooCommerce's variation/price caches apart per destination. */
add_filter( 'woocommerce_get_variation_prices_hash', static function ( $hash ) {
	$eu     = envision_eu_dest();
	$hash[] = envision_nl_is_nl() ? 'envision-nl' : ( '' !== $eu ? 'envision-' . strtolower( $eu ) : 'envision-gb' );   // EU routes
	return $hash;
} );

/** Not purchasable for NL delivery without a verified NL price. */
function envision_nl_purchasable( $purchasable, $product ) {
	if ( $purchasable && envision_nl_is_nl() && envision_nl_managed( $product ) && null === envision_nl_shelf_ex( $product ) ) {
		return false;
	}
	return $purchasable;
}
add_filter( 'woocommerce_is_purchasable', 'envision_nl_purchasable', 40, 2 );
add_filter( 'woocommerce_variation_is_purchasable', 'envision_nl_purchasable', 40, 2 );

/** A basket switched to NL delivery may not keep a product that has no NL price: it is removed with a notice before checkout. */
function envision_nl_check_cart() {
	if ( ! envision_nl_is_nl() || ! function_exists( 'WC' ) || ! WC()->cart ) {
		return;
	}
	foreach ( WC()->cart->get_cart() as $key => $item ) {
		$product = $item['data'] ?? null;
		if ( $product instanceof WC_Product && envision_nl_managed( $product ) && null === envision_nl_shelf_ex( $product ) ) {
			WC()->cart->remove_cart_item( $key );
			wc_add_notice(
				sprintf(
					/* translators: %s: product name */
					__( '%s is not available at a listed price for delivery to the Netherlands. Please request a quote.', 'envision' ),
					$product->get_name()
				),
				'error'
			);
		}
	}
}
add_action( 'woocommerce_check_cart_items', 'envision_nl_check_cart', 1 );   // cart page, checkout page and order placement

/* ------------------------------------------------------------------------------------------------ EU routes (founder 2026-11-23) ----
 * Delivery to an EU member other than the NL (envision_eu_b2b_countries(), envision-pricing-bridge.php) is B2B only, at the per-country
 * price Set Prices proves once a day (scripts/t2x_envision/set_prices_eu.py): meta envision_eu_prices = {v, valid_until, fp, top,
 * prices {CC: {price_ex, ship_unit_ex, dhl {segment top: reference DHL total}}}, utc}. Fail closed throughout (Codex PR 371 R1):
 *  - a price is used only while valid_until has not passed and fp still matches the product (price, MOQ fields, maximum, percentage
 *    ladder, tier mode, fixed rules, weight and dimensions); any product without one cannot be bought for delivery there (#6, #7);
 *  - an order needs a VIES-verified business in that country (reverse charge), whatever it holds (#7), at most `top` units a product;
 *  - the real DHL total for the buyer's address may not exceed the reference totals the prices were proven on (#8). */
const ENVISION_EU_PRICES_KEY = 'envision_eu_prices';

/** The EU B2B delivery country of this request, or '' (UK, NL, or the bridge not loaded). */
function envision_eu_dest() {
	if ( ! function_exists( 'envision_store_destination' ) || ! function_exists( 'envision_eu_b2b_country' ) ) {
		return '';
	}
	$dest = envision_store_destination();
	return envision_eu_b2b_country( $dest ) ? $dest : '';
}

function envision_eu_same( $a, $b ) {
	$a = (string) $a;
	$b = (string) $b;
	return is_numeric( $a ) && is_numeric( $b ) ? abs( (float) $a - (float) $b ) < 0.005 : $a === $b;
}

/** True when a tier-rule meta value holds no rules (WooCommerce stores '' or an empty array). */
function envision_eu_no_rules( $value ) {
	return '' === $value || null === $value || array() === $value;
}

/** The proven entry for this product and country, array( 'shelf' => price ex VAT incl. delivery, 'top' => max units an order,
 * 'dhl' => array( segment top => reference DHL total ) ), or null when there is none, it has expired, or the product changed since. */
function envision_eu_entry( $product, $cc ) {
	$id  = envision_nl_source_id( $product );
	$map = $id > 0 ? json_decode( (string) get_post_meta( $id, ENVISION_EU_PRICES_KEY, true ), true ) : null;
	if ( ! is_array( $map ) || 1 !== (int) ( $map['v'] ?? 0 ) || time() > (int) ( $map['valid_until'] ?? 0 )
		|| time() > (int) ( $map['deadline'] ?? 0 ) || ! is_array( $map['fp'] ?? null ) ) {   // the daily run's deadline (Codex R3 #1)
		return null;
	}
	$fp  = $map['fp'];
	$now = array(
		'regular_price' => get_post_meta( $id, '_regular_price', true ),
		'ff_price_ex_ship' => get_post_meta( $id, 'ff_price_ex_ship', true ),
		'ff_ship_unit_ex'  => get_post_meta( $id, 'ff_ship_unit_ex', true ),
		'ff_moq'        => get_post_meta( $id, 'ff_moq', true ),
		'min'           => get_post_meta( $id, '_wcmmq_min_qty', true ),
		'enable'        => get_post_meta( $id, '_wcmmq_enable', true ),
		'max'           => get_post_meta( $id, '_wcmmq_max_qty', true ),
		'tier_type'     => get_post_meta( $id, '_tiered_price_rules_type', true ),
		'weight'        => get_post_meta( $id, '_weight', true ),
		'length'        => get_post_meta( $id, '_length', true ),
		'width'         => get_post_meta( $id, '_width', true ),
		'height'        => get_post_meta( $id, '_height', true ),
		'global_unique_id' => get_post_meta( $id, '_global_unique_id', true ),
	);
	foreach ( $now as $key => $value ) {
		if ( ! array_key_exists( $key, $fp ) || ! envision_eu_same( $value, $fp[ $key ] ) ) {
			return null;
		}
	}
	if ( ! envision_eu_no_rules( get_post_meta( $id, '_fixed_price_rules', true ) ) ) {
		return null;                                                       // a fixed-price tier was never proven
	}
	foreach ( (array) get_post_meta( $id ) as $key => $values ) {          // role-based tier copies were never proven (Codex R2 #3)
		if ( preg_match( '/^_.+_(?:percentage|fixed)_price_rules$/', (string) $key ) ) {
			$value = is_array( $values ) ? ( $values[0] ?? '' ) : $values;
			$value = function_exists( 'maybe_unserialize' ) ? maybe_unserialize( $value ) : $value;
			if ( ! envision_eu_no_rules( $value ) ) {
				return null;
			}
		}
	}
	$rules = get_post_meta( $id, '_percentage_price_rules', true );
	$rules = envision_eu_no_rules( $rules ) ? array() : $rules;
	$want  = is_array( $fp['ladder'] ?? null ) ? $fp['ladder'] : array();
	if ( ! is_array( $rules ) || count( $rules ) !== count( $want ) || ( $rules && 'percentage' !== $now['tier_type'] ) ) {
		return null;
	}
	foreach ( $rules as $qty => $pct ) {
		if ( ! array_key_exists( (string) $qty, $want ) || ! envision_eu_same( $pct, $want[ (string) $qty ] ) ) {
			return null;
		}
	}
	$p = $map['prices'][ $cc ] ?? null;
	if ( ! is_array( $p ) || ! is_numeric( $p['price_ex'] ?? null ) || ! is_numeric( $p['ship_unit_ex'] ?? null ) || ! is_array( $p['dhl'] ?? null )
		|| ! $p['dhl'] || (float) $p['price_ex'] <= 0 || (float) $p['ship_unit_ex'] < 0 || (int) ( $map['top'] ?? 0 ) < 1 ) {
		return null;
	}
	return array( 'shelf' => wc_format_decimal( (float) $p['price_ex'] + (float) $p['ship_unit_ex'], 2 ), 'top' => (int) $map['top'], 'dhl' => $p['dhl'] );
}

/** EU delivery: the proven country price for a Set Prices product; no price at all (enquiry) for anything else. Before the tier plugin. */
function envision_eu_price( $price, $product ) {
	$cc = envision_eu_dest();
	if ( '' === $cc || ! $product instanceof WC_Product ) {
		return $price;
	}
	$entry = envision_nl_managed( $product ) ? envision_eu_entry( $product, $cc ) : null;
	return null === $entry ? '' : $entry['shelf'];
}
add_filter( 'woocommerce_product_get_price', 'envision_eu_price', 6, 2 );
add_filter( 'woocommerce_product_get_regular_price', 'envision_eu_price', 6, 2 );
add_filter( 'woocommerce_product_variation_get_price', 'envision_eu_price', 6, 2 );
add_filter( 'woocommerce_product_variation_get_regular_price', 'envision_eu_price', 6, 2 );

function envision_eu_sale_price( $price, $product ) {
	return '' !== envision_eu_dest() ? '' : $price;
}
add_filter( 'woocommerce_product_get_sale_price', 'envision_eu_sale_price', 6, 2 );
add_filter( 'woocommerce_product_variation_get_sale_price', 'envision_eu_sale_price', 6, 2 );

function envision_eu_purchasable( $purchasable, $product ) {
	$cc = envision_eu_dest();
	if ( $purchasable && '' !== $cc && ( ! envision_nl_managed( $product ) || null === envision_eu_entry( $product, $cc ) ) ) {
		return false;
	}
	return $purchasable;
}
add_filter( 'woocommerce_is_purchasable', 'envision_eu_purchasable', 40, 2 );
add_filter( 'woocommerce_variation_is_purchasable', 'envision_eu_purchasable', 40, 2 );

/** The EU business gate: a VIES-verified business in the delivery country (the bridge sets the customer VAT-exempt). */
function envision_eu_b2b_error() {
	$cc = envision_eu_dest();
	return '' === $cc || ( WC()->customer && WC()->customer->get_is_vat_exempt() ) ? '' : sprintf(
		/* translators: %s: country code */
		__( 'Delivery to %s is for VAT-registered businesses: enter your company name and a valid EU VAT number for that country.', 'envision' ),
		$cc
	);
}

/** The reference DHL total a line's quantity was proven on: the smallest proven segment top at or above it, or null. */
function envision_eu_line_allowance( $entry, $qty ) {
	$best = null;
	foreach ( (array) $entry['dhl'] as $top => $total ) {
		if ( (int) $top >= $qty && is_numeric( $total ) && ( null === $best || (int) $top < $best[0] ) ) {
			$best = array( (int) $top, (float) $total );
		}
	}
	return null === $best ? null : $best[1];
}

/** Codex R1 #8: the real DHL total for this basket to the buyer's address may not exceed the sum of the reference totals its lines were
 * proven on. '' when it holds, else the reason. */
function envision_eu_delivery_error( $cc ) {
	if ( ! function_exists( 'envision_dhl_quote' ) || ! WC()->cart || ! WC()->customer ) {
		return __( 'Delivery to this address cannot be priced right now. Please request a quote.', 'envision' );
	}
	$allowed = 0.0;
	foreach ( WC()->cart->get_cart() as $item ) {
		$product = $item['data'] ?? null;
		$entry   = $product instanceof WC_Product ? envision_eu_entry( $product, $cc ) : null;
		$limit   = null === $entry ? null : envision_eu_line_allowance( $entry, (int) ( $item['quantity'] ?? 0 ) );
		if ( null === $limit ) {
			return __( 'Delivery to this address cannot be priced right now. Please request a quote.', 'envision' );
		}
		$allowed += $limit;
	}
	$package = array(
		'contents'    => WC()->cart->get_cart(),
		'destination' => array( 'country' => $cc, 'postcode' => (string) WC()->customer->get_shipping_postcode() ),
	);
	$quote = envision_dhl_quote( $package );
	if ( ! is_array( $quote ) || ! is_numeric( $quote['total'] ?? null ) || (float) $quote['total'] > $allowed + 0.005 ) {
		/* translators: %s: country code */
		return sprintf( __( 'Delivery to this address in %s is outside the listed price. Please request a quote.', 'envision' ), $cc );
	}
	return '';
}

/** A basket for EU delivery keeps only Set Prices products with a proven price for that country, at most `top` units each. Over the
 * Store API the business and delivery gates are checked here too (the classic checkout checks them at validation, after the VAT number
 * and address are entered). */
function envision_eu_check_cart() {
	$cc = envision_eu_dest();
	if ( '' === $cc || ! function_exists( 'WC' ) || ! WC()->cart ) {
		return;
	}
	foreach ( WC()->cart->get_cart() as $key => $item ) {
		$product = $item['data'] ?? null;
		$entry   = $product instanceof WC_Product && envision_nl_managed( $product ) ? envision_eu_entry( $product, $cc ) : null;
		if ( null === $entry ) {
			WC()->cart->remove_cart_item( $key );
			$name = $product instanceof WC_Product ? $product->get_name() : __( 'A product', 'envision' );
			/* translators: 1: product name, 2: country code */
			wc_add_notice( sprintf( __( '%1$s is not available at a listed price for delivery to %2$s. Please request a quote.', 'envision' ), $name, $cc ), 'error' );
		} elseif ( (int) ( $item['quantity'] ?? 0 ) > $entry['top'] ) {
			/* translators: 1: product name, 2: units, 3: country code */
			wc_add_notice( sprintf( __( '%1$s: at most %2$d units per order for delivery to %3$s. Please request a quote for more.', 'envision' ), $product->get_name(), $entry['top'], $cc ), 'error' );
		}
	}
	if ( defined( 'REST_REQUEST' ) && REST_REQUEST && ! WC()->cart->is_empty() ) {
		foreach ( array( envision_eu_b2b_error(), envision_eu_delivery_error( $cc ) ) as $error ) {
			if ( '' !== $error ) {
				wc_add_notice( $error, 'error' );
			}
		}
	}
}
add_action( 'woocommerce_check_cart_items', 'envision_eu_check_cart', 1 );

/** Classic checkout: the business and delivery gates on the whole basket, after the VAT number and address are in. */
function envision_eu_checkout_gates( $data, $errors ) {
	$cc = envision_eu_dest();
	if ( '' === $cc || ! WC()->cart || WC()->cart->is_empty() ) {
		return;
	}
	foreach ( array( 'envision_eu_b2b' => envision_eu_b2b_error(), 'envision_eu_delivery' => envision_eu_delivery_error( $cc ) ) as $code => $error ) {
		if ( '' !== $error ) {
			$errors->add( $code, $error );
		}
	}
}
add_action( 'woocommerce_after_checkout_validation', 'envision_eu_checkout_gates', 20, 2 );

/** Learning log (pricing v4, point 4b): each product quote request, from a signed-in buyer or a guest, is counted against the product,
 * quantity and destination (no name, email or message is kept; the buyer is a salted hash so repeat requests can be told apart: the
 * account id for a signed-in buyer, an HMAC of the lower-cased email for a guest). Read by pricing_learning.py. */
const ENVISION_LEARNING_OPTION = 'envision_pricing_enquiry_events';
const ENVISION_LEARNING_CAP    = 5000;

/** The salted, truncated buyer key: account id when signed in, else the email the guest typed ('' when unusable). */
function envision_learning_buyer_key() {
	if ( is_user_logged_in() ) {
		return substr( hash_hmac( 'sha256', (string) get_current_user_id(), wp_salt( 'auth' ) ), 0, 16 );
	}
	$email = isset( $_POST['email'] ) && is_scalar( $_POST['email'] ) ? strtolower( sanitize_email( wp_unslash( $_POST['email'] ) ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- the caller verified the nonce
	return is_email( $email ) ? substr( hash_hmac( 'sha256', 'guest:' . $email, wp_salt( 'auth' ) ), 0, 16 ) : '';
}

/** Destination of a quote: the delivery country the form asked for (GB|NL; the learner prices only those routes), else the store's route. */
function envision_learning_dest() {
	$form = isset( $_POST['country'] ) && is_scalar( $_POST['country'] ) ? strtoupper( sanitize_text_field( wp_unslash( $_POST['country'] ) ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
	if ( in_array( $form, array( 'GB', 'NL' ), true ) ) {
		return $form;
	}
	if ( 'OTHER' === $form ) {
		return '';   // another country: not a GB/NL route, nothing to learn for it
	}
	return envision_nl_is_nl() ? 'NL' : ( '' !== envision_eu_dest() ? envision_eu_dest() : 'GB' );
}

function envision_learning_log_enquiry() {
	if ( 'quote' !== ( isset( $_POST['intent'] ) && is_scalar( $_POST['intent'] ) ? wp_unslash( $_POST['intent'] ) : '' ) ) {
		return;
	}
	if ( ! isset( $_POST['envision_nonce'] ) || ! is_scalar( $_POST['envision_nonce'] )
		|| ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['envision_nonce'] ) ), 'envision_enquiry' ) || ( function_exists( 'envision_enquiry_trap_hit' ) ? envision_enquiry_trap_hit() : ! empty( $_POST['envision_hp_ref'] ) ) ) {
		return;
	}
	$buyer = envision_learning_buyer_key();
	$dest  = envision_learning_dest();
	if ( '' === $buyer || '' === $dest ) {
		return;
	}
	$product_id = isset( $_POST['product_id'] ) ? absint( $_POST['product_id'] ) : 0;
	if ( $product_id <= 0 || 'product' !== get_post_type( $product_id ) ) {
		return;
	}
	$events = get_option( ENVISION_LEARNING_OPTION, array() );
	$events = is_array( $events ) ? $events : array();
	$since  = time() - DAY_IN_SECONDS;
	$today  = 0;
	foreach ( $events as $e ) {   // the whole buffer: one request per buyer and product a day, at most 20 a buyer a day (Codex full QA)
		if ( ( $e['buyer'] ?? '' ) !== $buyer || strtotime( (string) ( $e['t'] ?? '' ) ) <= $since ) {
			continue;
		}
		if ( (int) ( $e['id'] ?? 0 ) === $product_id || ++$today >= 20 ) {
			return;
		}
	}
	$events[] = array(
		't'     => gmdate( 'c' ),
		'id'    => $product_id,
		'qty'   => isset( $_POST['quantity'] ) ? min( 999, max( 1, absint( $_POST['quantity'] ) ) ) : 1,
		'dest'  => $dest,
		'buyer' => $buyer,
	);
	update_option( ENVISION_LEARNING_OPTION, array_slice( $events, -ENVISION_LEARNING_CAP ), false );
}
// Called by envision_enquiry_submit() after an accepted, mailed enquiry (guests and signed-in buyers alike); not hooked on admin_post,
// which would count rejected requests and, for logged-out visitors (admin_post_nopriv_), never fire.
