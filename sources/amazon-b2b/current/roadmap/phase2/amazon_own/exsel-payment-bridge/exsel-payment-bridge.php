<?php
/**
 * Plugin Name: Exsel Payment Bridge
 * Description: Connects the reviewed Exsel payment policy modules to WooCommerce.
 * Version: 0.1.0
 * Requires Plugins: woocommerce
 * Requires PHP: 8.1
 * Text Domain: theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * The reviewed checkout policy converts amounts with a fixed 100 multiplier.
 * Until that policy accepts currency exponents, keep it dark for HUF and every
 * unrecognised or zero-decimal collection currency. This guard is evaluated both
 * when hooks register and when callbacks run, so a later currency switch closes
 * the path too. POD itself uses the exact ff-amz-money.php converter below.
 */
if ( ! function_exists( 'ff_checkout_policy_configured' ) ) {
	function ff_checkout_policy_configured() {
		if ( ! defined( 'FF_CHECKOUT_POLICY_ENABLED' ) || ! FF_CHECKOUT_POLICY_ENABLED
			|| ! function_exists( 'WC' ) || ! function_exists( 'get_woocommerce_currency' )
			|| ! function_exists( 'ff_money_internal_exponents' ) ) {
			return false;
		}
		$exponents = ff_money_internal_exponents();
		$currency  = strtoupper( (string) get_woocommerce_currency() );
		return isset( $exponents[ $currency ] ) && 2 === $exponents[ $currency ];
	}
}

/** Load the existing policy source after WooCommerce defines its APIs. */
function exsel_payment_bridge_load() {
	if ( ! class_exists( 'WooCommerce' ) || ! function_exists( 'WC' ) ) {
		return;
	}
	$directory = __DIR__ . '/module/';
	$files     = array(
		'ff-amz-money.php',
		'ff-amz-pod.php',
		'ff-amz-prepaid.php',
		'ff-amz-checkout-policy.php',
		'ff-amz-country-policy.php',
		'ff-amz-verify.php',
		'ff-amz-payment-presentation.php',
	);
	foreach ( $files as $file ) {
		if ( ! is_readable( $directory . $file ) ) {
			return; // Incomplete package: no partial payment policy.
		}
	}
	foreach ( $files as $file ) {
		if ( 'ff-amz-payment-presentation.php' === $file ) {
			continue;
		}
		require_once $directory . $file;
	}
	// Its copy override is relevant only to a configured POD lane. Leaving it
	// unloaded otherwise preserves each prepaid provider's native translations.
	if ( function_exists( 'ff_pod_configured' ) && ff_pod_configured() ) {
		require_once $directory . 'ff-amz-payment-presentation.php';
	}
}
add_action( 'plugins_loaded', 'exsel_payment_bridge_load', 20 );
