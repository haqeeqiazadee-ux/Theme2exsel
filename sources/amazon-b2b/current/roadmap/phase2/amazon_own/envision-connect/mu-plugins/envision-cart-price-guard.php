<?php
/**
 * Plugin Name: Envision Connect — cart price guard
 * Description: Keep products without a positive numeric price out of the live checkout. Any priced product can be bought; a quote stays available on all of them.
 */

defined( 'ABSPATH' ) || exit;

/** A catalogue item is sellable only when WooCommerce has a real numeric price. */
function envision_cart_has_sellable_price( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return false;
	}
	$price = $product->get_price( 'edit' );
	return is_numeric( $price ) && (float) $price > 0;
}

add_filter( 'woocommerce_is_purchasable', 'envision_cart_require_price', 30, 2 );
add_filter( 'woocommerce_variation_is_purchasable', 'envision_cart_require_price', 30, 2 );
function envision_cart_require_price( $purchasable, $product ) {
	return (bool) $purchasable && envision_cart_has_sellable_price( $product );
}

/** Repair carts saved before this guard so quantity plugins never see bad prices. */
add_action( 'woocommerce_cart_loaded_from_session', 'envision_cart_remove_unpriced', 20 );
add_action( 'woocommerce_check_cart_items', 'envision_cart_remove_unpriced', 0 );
function envision_cart_remove_unpriced( $cart = null ) {
	if ( ! $cart && function_exists( 'WC' ) && WC() ) {
		$cart = WC()->cart;
	}
	if ( ! $cart instanceof WC_Cart ) {
		return;
	}
	foreach ( $cart->get_cart() as $key => $item ) {
		if ( ! envision_cart_has_sellable_price( $item['data'] ?? null ) ) {
			$cart->remove_cart_item( $key );
		}
	}
}

/* ---- Draft-then-pay guard (2026-12-13) ---------------------------------------------------------------------------------------------
 * The basket guards above run on the basket, but an order is paid from the order itself: a Store API checkout-draft the checkout refused
 * stays saved, a delivery-country switch before PUT /checkout can leave it with another country's or zero goods prices, and WooCommerce
 * lists checkout-draft as payable, so the classic order-pay page or POST /wc/store/v1/checkout/<id> could pay it. So, on every pay path:
 *  - a checkout-draft can be paid only inside POST /wc/store/v1/checkout (which rebuilds it from the validated basket first);
 *  - every order except credentialed admin/REST-created orders is paid only while each line's product is sellable to the order's
 *    own delivery country and its goods subtotal equals that country's price (or its volume-ladder price) times the quantity. An order
 *    that passed this at checkout is stamped, so a retry after a failed payment still pays if the shelf price moved since, as long as
 *    its lines are unchanged. Orders an admin created (pay links) are priced by staff and are not checked. Fail closed. */
const ENVISION_PAY_STAMP_KEY = '_envision_pay_checked';
const ENVISION_PAY_TOLERANCE = 0.015;
/** Server-set only: both origins require authenticated store credentials and are not accepted from buyer request payloads. */
const ENVISION_PAY_TRUSTED_ORIGINS = array( 'admin', 'rest-api' );

/** Remember the REST route this request dispatched (method + route), so the pay checks know whether they run in POST /checkout. */
add_filter( 'rest_pre_dispatch', 'envision_pay_note_route', 0, 3 );
function envision_pay_note_route( $result, $server = null, $request = null ) {
	if ( is_object( $request ) && is_callable( array( $request, 'get_route' ) ) ) {
		$GLOBALS['envision_pay_route'] = strtoupper( (string) $request->get_method() ) . ' ' . rtrim( (string) $request->get_route(), '/' );
	}
	return $result;
}

function envision_pay_in_checkout_post() {
	return (bool) preg_match( '#^POST /wc/store(?:/v\d+)?/checkout$#', (string) ( $GLOBALS['envision_pay_route'] ?? '' ) );
}

/** Validate every order except the two server-set, credentialed creation origins above. */
function envision_pay_needs_validation( $order ) {
	return $order instanceof WC_Order && ! in_array( (string) $order->get_created_via(), ENVISION_PAY_TRUSTED_ORIGINS, true );
}

function envision_pay_country( $order ) {
	return strtoupper( (string) ( $order->get_shipping_country() ?: $order->get_billing_country() ) );
}

/** Run $fn with the customer delivering to $country, so the store's own price filters answer for the order's country. */
function envision_pay_as_country( $country, callable $fn ) {
	$wc    = WC();
	$saved = $wc->customer ?? null;
	$tmp   = new WC_Customer( 0 );
	$tmp->set_billing_country( $country );
	$tmp->set_shipping_country( $country );
	$wc->customer = $tmp;
	try {
		return $fn();
	} finally {
		$wc->customer = $saved;
	}
}

/** The unit prices a line of $qty may carry: the country price and, when a volume ladder is set, the ladder price for $qty. */
function envision_pay_unit_prices( $product, $qty ) {
	$price = $product->get_price();
	if ( ! is_numeric( $price ) || (float) $price <= 0 ) {
		return array();
	}
	$units = array( (float) $price );
	$id    = (int) $product->get_id();
	$type  = (string) get_post_meta( $id, '_tiered_price_rules_type', true );
	$rules = get_post_meta( $id, 'percentage' === $type ? '_percentage_price_rules' : '_fixed_price_rules', true );
	$best  = null;
	foreach ( is_array( $rules ) ? $rules : array() as $min => $value ) {
		if ( (int) $min <= $qty && is_numeric( $value ) && ( null === $best || (int) $min > $best[0] ) ) {
			$best = array( (int) $min, (float) $value );
		}
	}
	if ( null !== $best ) {
		$unit = 'percentage' === $type ? (float) $price * ( 1 - $best[1] / 100 ) : $best[1];
		if ( $unit > 0 ) {
			array_push( $units, $unit, round( $unit, 2 ) );
		}
	}
	return $units;
}

/** '' when the line is sellable to $country at that country's price, else the reason. Call inside envision_pay_as_country(). */
function envision_pay_line_error( $item, $country, $incl_tax ) {
	if ( ! $item instanceof WC_Order_Item_Product ) {
		return __( 'This order has a line that is not a product. Please contact us.', 'envision' );
	}
	$qty     = (float) $item->get_quantity();
	$product = $item->get_product();
	$name    = $product instanceof WC_Product ? $product->get_name() : $item->get_name();
	$units   = $qty > 0 && $product instanceof WC_Product ? envision_pay_unit_prices( $product, $qty ) : array();
	if ( ! $units ) {
		/* translators: 1: product name, 2: country code */
		return sprintf( __( '%1$s is not available at a listed price for delivery to %2$s. Please request a quote.', 'envision' ), $name, $country );
	}
	$paid = (float) $item->get_subtotal() + ( $incl_tax ? (float) $item->get_subtotal_tax() : 0.0 );
	foreach ( $units as $unit ) {
		if ( abs( $paid - $unit * $qty ) < ENVISION_PAY_TOLERANCE ) {
			return '';
		}
	}
	/* translators: 1: product name, 2: country code */
	return sprintf( __( 'The price of %1$s in this order is not the listed price for delivery to %2$s. Please place the order again.', 'envision' ), $name, $country );
}

/** What the stamp binds: tax mode, country, currency, total and every line value read by validation. */
function envision_pay_fingerprint( $order ) {
	$lines = array();
	foreach ( $order->get_items( 'line_item' ) as $item ) {
		$lines[] = array( (int) $item->get_product_id(), (int) $item->get_variation_id(), (string) $item->get_quantity(),
			round( (float) $item->get_subtotal(), 4 ), round( (float) $item->get_subtotal_tax(), 4 ), round( (float) $item->get_total(), 4 ) );
	}
	return hash( 'sha256', (string) wp_json_encode( array( (bool) $order->get_prices_include_tax(), envision_pay_country( $order ),
		$order->get_currency(), round( (float) $order->get_total(), 4 ), $lines ) ) );
}

/** The reasons this order may not be paid (empty: it may). Only trusted server-created orders skip this check. */
function envision_pay_order_errors( $order ) {
	if ( ! envision_pay_needs_validation( $order ) ) {
		return array();
	}
	if ( hash_equals( envision_pay_fingerprint( $order ), (string) $order->get_meta( ENVISION_PAY_STAMP_KEY, true ) ) ) {
		return array();                                                    // checked at checkout and unchanged since
	}
	$country = envision_pay_country( $order );
	$items   = $order->get_items( 'line_item' );
	if ( ! preg_match( '/^[A-Z]{2}$/', $country ) || ! $items ) {
		return array( __( 'This order cannot be paid. Please place the order again.', 'envision' ) );
	}
	$incl_tax = (bool) $order->get_prices_include_tax();
	return envision_pay_as_country( $country, static function () use ( $items, $country, $incl_tax ) {
		return array_values( array_filter( array_map( static fn( $item ) => envision_pay_line_error( $item, $country, $incl_tax ), $items ) ) );
	} );
}

function envision_pay_draft_error( $order ) {
	return $order->has_status( 'checkout-draft' ) && ! envision_pay_in_checkout_post()
		? __( 'This order is not complete. Please check out again from your basket.', 'envision' ) : '';
}

/** Store API: POST /checkout (before payment) and POST /checkout/<id> (pay for an existing order). */
add_action( 'woocommerce_checkout_validate_order_before_payment', 'envision_pay_validate_store_api', 10, 2 );
function envision_pay_validate_store_api( $order, $errors ) {
	if ( ! $errors instanceof WP_Error ) {
		return;
	}
	if ( ! $order instanceof WC_Order ) {
		$errors->add( 'envision_pay_refused', __( 'This order cannot be paid. Please place the order again.', 'envision' ) );
		return;
	}
	$draft    = envision_pay_draft_error( $order );
	$problems = '' !== $draft ? array( $draft ) : envision_pay_order_errors( $order );
	foreach ( $problems as $problem ) {
		$errors->add( 'envision_pay_refused', $problem );
	}
	if ( ! $problems && envision_pay_needs_validation( $order ) ) {
		$order->update_meta_data( ENVISION_PAY_STAMP_KEY, envision_pay_fingerprint( $order ) );
	}
}

/** Classic order-pay page: an error notice stops WooCommerce before process_payment(). */
add_action( 'woocommerce_before_pay_action', 'envision_pay_validate_order_pay', 1 );
function envision_pay_validate_order_pay( $order ) {
	if ( ! $order instanceof WC_Order ) {
		return;
	}
	$draft = envision_pay_draft_error( $order );
	foreach ( '' !== $draft ? array( $draft ) : envision_pay_order_errors( $order ) as $problem ) {
		wc_add_notice( $problem, 'error' );
	}
}

/** Classic checkout: the order built from the basket is checked (and stamped) before it is saved. */
add_action( 'woocommerce_checkout_create_order', 'envision_pay_validate_classic_checkout', 30 );
function envision_pay_validate_classic_checkout( $order ) {
	if ( ! envision_pay_needs_validation( $order ) ) {
		return;
	}
	$problems = envision_pay_order_errors( $order );
	if ( $problems ) {
		throw new Exception( esc_html( implode( ' ', $problems ) ) );
	}
	$order->update_meta_data( ENVISION_PAY_STAMP_KEY, envision_pay_fingerprint( $order ) );
}

/** WooCommerce lists checkout-draft as payable (DraftOrders, priority 999); outside POST /checkout it is not. */
add_filter( 'woocommerce_valid_order_statuses_for_payment', 'envision_pay_drop_draft_status', 1000 );
function envision_pay_drop_draft_status( $statuses ) {
	return envision_pay_in_checkout_post() ? $statuses : array_values( array_diff( (array) $statuses, array( 'checkout-draft' ) ) );
}
