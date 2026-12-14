<?php
/**
 * page-cart.php  --  shop.exsel.ai OWN Amazon-anatomy Cart page
 * Task card: amz-own-005  (KNOWN GAP #3)
 *
 * Selected by WordPress ONLY for the page whose slug is "cart" (the WooCommerce
 * default Cart page slug). Every other page keeps rendering through Electro. If
 * this store's cart slug differs, this template is simply never selected (the
 * page falls through to Electro -- fail-open, never fatal) until renamed.
 *
 * Delegates to the shared self-contained ff-amz-woo-page-shell.php (ONE
 * implementation for cart/checkout/account -- DRY). The native
 * [woocommerce_cart] shortcode/block renders inside the_content() with its cart
 * form, quantity/update, coupon, and Proceed-to-checkout button all intact --
 * this build only wraps + styles them.
 *
 * SAFETY RULE: never calls get_header()/get_footer()/get_sidebar().
 * Rollback = delete this file (cart reverts instantly to Electro rendering).
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

$ffw_body_mod = 'ffo-woo--cart';
require get_stylesheet_directory() . '/ff-amz-woo-page-shell.php';
