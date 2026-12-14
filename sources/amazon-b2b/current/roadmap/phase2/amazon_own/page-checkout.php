<?php
/**
 * page-checkout.php  --  shop.exsel.ai OWN Amazon-anatomy Checkout page
 * Task card: amz-own-005  (KNOWN GAP #3)
 *
 * Selected by WordPress ONLY for the page whose slug is "checkout" (the
 * WooCommerce default Checkout page slug). Every other page keeps rendering
 * through Electro. Different slug => never selected => Electro fallback
 * (fail-open, never fatal).
 *
 * Delegates to the shared self-contained ff-amz-woo-page-shell.php. The native
 * [woocommerce_checkout] shortcode/block renders inside the_content() with the
 * billing/shipping form, order review, payment box (#payment) and Place-order
 * button, nonces and AJAX intact -- this build only wraps + styles them into
 * the two-column (details / order-summary) Amazon layout. Prices come from Woo
 * VAT-inclusive; no VAT text or price recomputation is added.
 *
 * SAFETY RULE: never calls get_header()/get_footer()/get_sidebar().
 * Rollback = delete this file (checkout reverts instantly to Electro rendering).
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

$ffw_body_mod = 'ffo-woo--checkout';
require get_stylesheet_directory() . '/ff-amz-woo-page-shell.php';
