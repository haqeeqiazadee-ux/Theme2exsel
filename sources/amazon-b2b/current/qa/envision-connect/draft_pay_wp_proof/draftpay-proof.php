<?php
/**
 * Throwaway local proof (WordPress Playground, SQLite): loads the Envision store plugins from /envision/<set> (old = origin/main,
 * new = this branch) and exposes fixtures and read-backs for the draft-then-pay proof (exploit.sh / legit.sh). Synthetic products and
 * prices only; no live store, no credentials, no customer data.
 */
defined( 'ABSPATH' ) || exit;

$dp_set = ( isset( $_GET['set'] ) && 'old' === $_GET['set'] ) ? 'old' : 'new';
foreach ( array( 'envision-pricing-bridge.php', 'envision-nl-price.php', 'envision-cart-price-guard.php', 'envision-shipping.php' ) as $dp_f ) {
	require_once "/envision/{$dp_set}/{$dp_f}";
}

register_shutdown_function( static function () {
	$e = error_get_last();
	if ( $e && in_array( $e['type'], array( E_ERROR, E_CORE_ERROR, E_COMPILE_ERROR, E_USER_ERROR, E_RECOVERABLE_ERROR ), true ) && function_exists( 'update_option' ) ) {
		update_option( 'dp_last_fatal', substr( $e['message'], 0, 600 ) . ' @' . basename( $e['file'] ) . ':' . $e['line'] );
	}
} );

// One PHP worker: a loopback request to the site itself (WP-Cron spawn, Action Scheduler's async runner) would wait on the very worker
// that sent it and stall the proof for minutes. The throwaway site needs neither.
if ( ! defined( 'DISABLE_WP_CRON' ) ) {
	define( 'DISABLE_WP_CRON', true );
}
add_filter( 'action_scheduler_allow_async_request_runner', '__return_false' );
add_filter( 'pre_http_request', static function ( $pre, $args, $url ) {
	return 0 === strpos( (string) $url, home_url() ) || false !== strpos( (string) $url, '127.0.0.1' ) ? new WP_Error( 'dp_no_loopback', 'loopback disabled' ) : $pre;
}, 10, 3 );

/* Classic checkout evidence: what woocommerce_checkout_create_order sees (line items count, read just after the guard at 30), and an
 * optional cart-price fault (?dp_cartprice=1 sets every basket line to 1.00, as a faulty pricing plugin would) that only an order-level
 * check can catch, since the basket guards see a positive price. */
add_action( 'woocommerce_checkout_create_order', static function ( $order ) {
	$order->update_meta_data( '_dp_lines_at_create', count( $order->get_items( 'line_item' ) ) );
}, 31 );
if ( ! empty( $_GET['dp_cartprice'] ) ) {
	add_action( 'woocommerce_before_calculate_totals', static function ( $cart ) {
		foreach ( $cart->get_cart() as $item ) {
			$item['data']->set_price( 1.00 );
		}
	}, 999 );
}

if ( ! empty( $_GET['noship'] ) ) {   // no shipping step on the throwaway site, so a Store API order can complete
	add_filter( 'woocommerce_cart_needs_shipping', '__return_false', 999 );
}

/** Synthetic products, each with the meta a Set Prices write leaves. */
function dp_fixtures() {
	$moq = array( 'ff_moq' => '10', '_wcmmq_min_qty' => '10', '_wcmmq_enable' => 'yes', 'ff_moq_status' => 'set_prices', '_wcmmq_max_qty' => '100' );
	return array(
		'B_uk_and_nl_priced' => array( '120.00', $moq + array( 'ff_price_ex_ship' => '118.00', 'ff_ship_unit_ex' => '2.00',
			'envision_nl_price_ex' => '110.00', 'envision_nl_ship_unit_ex' => '3.00' ) ),
		'D_uk_priced_no_nl'  => array( '120.00', $moq + array( 'ff_price_ex_ship' => '118.00', 'ff_ship_unit_ex' => '2.00',
			'envision_nl_price_ex' => '', 'envision_nl_ship_unit_ex' => '' ) ),
		'K_uk_nl_eu_priced'  => array( '90.00', $moq + array( 'ff_price_ex_ship' => '88.00', 'ff_ship_unit_ex' => '2.00',
			'envision_nl_price_ex' => '84.00', 'envision_nl_ship_unit_ex' => '3.00' ) ),
	);
}

/** A proven EU price for DE on product $id (the fingerprint set_prices_eu.py writes, from the product as it is now). */
function dp_eu_prove( $id ) {
	$m  = static fn( $k ) => (string) get_post_meta( $id, $k, true );
	$fp = array( 'regular_price' => $m( '_regular_price' ), 'ff_price_ex_ship' => $m( 'ff_price_ex_ship' ), 'ff_ship_unit_ex' => $m( 'ff_ship_unit_ex' ),
		'ff_moq' => $m( 'ff_moq' ), 'min' => $m( '_wcmmq_min_qty' ), 'enable' => $m( '_wcmmq_enable' ), 'max' => $m( '_wcmmq_max_qty' ),
		'tier_type' => $m( '_tiered_price_rules_type' ), 'weight' => $m( '_weight' ), 'length' => $m( '_length' ), 'width' => $m( '_width' ),
		'height' => $m( '_height' ), 'global_unique_id' => $m( '_global_unique_id' ), 'ladder' => array() );
	update_post_meta( $id, 'envision_eu_prices', wp_json_encode( array( 'v' => 1, 'valid_until' => time() + 86400, 'deadline' => time() + 86400,
		'fp' => $fp, 'top' => 100, 'prices' => array( 'DE' => array( 'price_ex' => '85.00', 'ship_unit_ex' => '4.00', 'dhl' => array( '100' => 99 ) ) ) ) ) );
}

function dp_setup() {
	update_option( 'envision_uk_launch', 'yes' );
	update_option( 'envision_guest_checkout', 'yes' );
	update_option( 'woocommerce_allowed_countries', 'all' );
	update_option( 'woocommerce_ship_to_countries', '' );
	update_option( 'woocommerce_calc_taxes', 'yes' );
	update_option( 'woocommerce_prices_include_tax', 'no' );
	update_option( 'woocommerce_tax_based_on', 'shipping' );
	update_option( 'woocommerce_currency', 'GBP' );
	foreach ( array( 'GB' => '20.0000', 'NL' => '21.0000' ) as $cc => $rate ) {
		WC_Tax::_insert_tax_rate( array( 'tax_rate_country' => $cc, 'tax_rate' => $rate, 'tax_rate_name' => "VAT $cc", 'tax_rate_priority' => 1,
			'tax_rate_compound' => 0, 'tax_rate_shipping' => 1, 'tax_rate_order' => 0, 'tax_rate_class' => '' ) );
	}
	$ids = array();
	foreach ( dp_fixtures() as $name => $spec ) {
		$p = new WC_Product_Simple();
		$p->set_name( $name );
		$p->set_status( 'publish' );
		$p->set_regular_price( $spec[0] );
		$p->set_manage_stock( true );
		$p->set_stock_quantity( 1000 );
		foreach ( $spec[1] as $k => $v ) {
			$p->update_meta_data( $k, $v );
		}
		$ids[ $name ] = $p->save();
	}
	dp_eu_prove( $ids['K_uk_nl_eu_priced'] );
	$c = new WC_Coupon();
	$c->set_code( 'tenoff' );
	$c->set_discount_type( 'percent' );
	$c->set_amount( 10 );
	$c->save();
	update_option( 'woocommerce_cod_settings', array( 'enabled' => 'yes', 'title' => 'COD', 'enable_for_methods' => array(), 'enable_for_virtual' => 'yes' ) );
	update_option( 'dp_ids', $ids );
	return array( 'ids' => $ids, 'checkout_page' => wc_get_page_id( 'checkout' ), 'wp' => get_bloginfo( 'version' ), 'wc' => WC()->version );
}

/** An order's state for the receipt: status, origin, country, goods lines (name, qty, subtotal ex VAT), total, pay URL and key. */
function dp_order( $id ) {
	$o = wc_get_order( $id );
	if ( ! $o ) {
		return null;
	}
	return array( 'id' => $o->get_id(), 'status' => $o->get_status(), 'created_via' => $o->get_created_via(),
		'country' => $o->get_shipping_country() ?: $o->get_billing_country(), 'total' => $o->get_total(), 'paid_method' => $o->get_payment_method(),
		'lines' => array_values( array_map( static fn( $i ) => array( $i->get_name(), $i->get_quantity(), $i->get_subtotal() ), $o->get_items() ) ),
		'key' => $o->get_order_key(), 'pay_url' => $o->get_checkout_payment_url(),
		'lines_at_create' => $o->get_meta( '_dp_lines_at_create', true ), 'stamped' => '' !== (string) $o->get_meta( '_envision_pay_checked', true ) );
}

/** An order an admin created (pay link): GB, B at 10 x 120, pending. */
function dp_admin_order() {
	$ids   = get_option( 'dp_ids', array() );
	$order = wc_create_order( array( 'created_via' => 'admin' ) );
	$order->add_product( wc_get_product( $ids['B_uk_and_nl_priced'] ), 10, array( 'subtotal' => 1200, 'total' => 1200 ) );
	foreach ( array( 'first_name' => 'T', 'last_name' => 'T', 'address_1' => '1 Test St', 'city' => 'Test', 'postcode' => 'EC1A 1BB',
		'country' => 'GB', 'email' => 't@example.test', 'phone' => '1' ) as $k => $v ) {
		$order->{"set_billing_$k"}( $v );
	}
	$order->set_created_via( 'admin' );
	$order->calculate_totals( true );
	$order->set_status( 'pending' );
	$order->save();
	return dp_order( $order->get_id() );
}

/** A Store API order whose payment failed: status failed. With bump=1 the shelf price of its products is raised afterwards (a daily
 * Set Prices change between the order and the retry). */
function dp_fail( $id, $bump ) {
	$o = wc_get_order( $id );
	$o->update_status( 'failed', 'proof: payment failed' );
	if ( $bump ) {
		foreach ( $o->get_items() as $i ) {
			$p = $i->get_product();
			$p->set_regular_price( wc_format_decimal( (float) $p->get_regular_price() + 5, 2 ) );
			$p->save();
		}
	}
	return dp_order( $id );
}

/** Undo dp_fail's price raise, so later cases see the fixture prices again. */
function dp_unbump( $id ) {
	foreach ( wc_get_order( $id )->get_items() as $i ) {
		$p = $i->get_product();
		$p->set_regular_price( wc_format_decimal( (float) $p->get_regular_price() - 5, 2 ) );
		$p->save();
	}
	return true;
}

/** In-process checks of the pay validator on orders built here (EU route needs VIES + DHL, which the throwaway site cannot reach). */
function dp_unit() {
	if ( ! function_exists( 'envision_pay_order_errors' ) ) {
		return array( 'skipped' => 'no pay validator in this plugin set' );
	}
	$ids = get_option( 'dp_ids', array() );
	$mk  = static function ( $country, $pid, $unit, $via = 'store-api' ) {
		$o = wc_create_order();
		$o->add_product( wc_get_product( $pid ), 10, array( 'subtotal' => 10 * $unit, 'total' => 10 * $unit ) );
		$o->set_billing_country( $country );
		$o->set_shipping_country( $country );
		$o->set_created_via( $via );
		$o->calculate_totals( false );
		$o->save();
		$r = envision_pay_order_errors( $o );
		$o->delete( true );
		return $r ? 'refused' : 'accepted';
	};
	$k = $ids['K_uk_nl_eu_priced'];
	$b = $ids['B_uk_and_nl_priced'];
	$d = $ids['D_uk_priced_no_nl'];
	return array(
		'eu_de_at_proven_price'   => $mk( 'DE', $k, 89.00 ),
		'eu_de_at_uk_price'       => $mk( 'DE', $k, 90.00 ),
		'eu_de_zero'              => $mk( 'DE', $k, 0 ),
		'eu_de_unproven_product'  => $mk( 'DE', $b, 120.00 ),
		'nl_at_nl_price'          => $mk( 'NL', $b, 113.00 ),
		'nl_at_uk_price'          => $mk( 'NL', $b, 120.00 ),
		'nl_no_nl_price'          => $mk( 'NL', $d, 120.00 ),
		'gb_at_uk_price'          => $mk( 'GB', $b, 120.00 ),
		'gb_below_uk_price'       => $mk( 'GB', $b, 100.00 ),
		'admin_order_any_price'   => $mk( 'NL', $d, 1.00, 'admin' ),
	);
}

add_action( 'wp_loaded', static function () {
	if ( ! isset( $_GET['dp'] ) ) {
		return;
	}
	$mode = (string) $_GET['dp'];
	try {
		switch ( $mode ) {
			case 'setup':
				$body = dp_setup();
				break;
			case 'order':
				$body = dp_order( (int) ( $_GET['id'] ?? 0 ) );
				break;
			case 'adminorder':
				$body = dp_admin_order();
				break;
			case 'fail':
				$body = dp_fail( (int) ( $_GET['id'] ?? 0 ), ! empty( $_GET['bump'] ) );
				break;
			case 'nonce':   // the classic checkout nonce for the calling session (same value the checkout form prints)
				$body = array( 'nonce' => wp_create_nonce( 'woocommerce-process_checkout' ) );
				break;
			case 'lastorder':
				$ids  = wc_get_orders( array( 'limit' => 1, 'orderby' => 'ID', 'order' => 'DESC', 'return' => 'ids', 'status' => array_keys( wc_get_order_statuses() ) ) );
				$body = $ids ? dp_order( $ids[0] ) : null;
				break;
			case 'ids':
				$body = get_option( 'dp_ids', array() );
				break;
			case 'unbump':
				$body = dp_unbump( (int) ( $_GET['id'] ?? 0 ) );
				break;
			case 'unit':
				$body = array( 'set' => $GLOBALS['dp_set'], 'unit' => dp_unit() );
				break;
			case 'fatal':
				$body = get_option( 'dp_last_fatal', '' );
				break;
			default:
				$body = array( 'error' => 'unknown mode' );
		}
	} catch ( Throwable $e ) {
		$body = array( 'error' => $e->getMessage(), 'at' => basename( $e->getFile() ) . ':' . $e->getLine() );
	}
	header( 'Content-Type: application/json' );
	echo wp_json_encode( $body );
	exit;
}, 99 );
