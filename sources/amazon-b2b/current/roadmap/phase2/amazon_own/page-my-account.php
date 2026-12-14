<?php
/**
 * page-my-account.php  --  shop.exsel.ai OWN Amazon-anatomy My Account page
 * Task card: amz-own-005  (KNOWN GAP #3)
 *
 * Selected by WordPress ONLY for the page whose slug is "my-account" (the
 * WooCommerce default My Account page slug). Every other page keeps rendering
 * through Electro. Different slug (e.g. "account") => never selected => Electro
 * fallback (fail-open, never fatal) until renamed.
 *
 * Delegates to the shared self-contained ff-amz-woo-page-shell.php. The native
 * [woocommerce_my_account] shortcode/block renders inside the_content(): the
 * login/register forms when logged out, and the endpoint navigation + content
 * (orders, addresses, account details, logout) when logged in -- all endpoints,
 * forms and nonces intact. This build only wraps + styles them (sidebar-nav +
 * content-card Amazon layout; styled sign-in/register cards when logged out).
 *
 * SAFETY RULE: never calls get_header()/get_footer()/get_sidebar().
 * Rollback = delete this file (account reverts instantly to Electro rendering).
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* S3 amz-own-011: Seller Passport teaser (quiet .ff-card) on the My Account
   dashboard only. Copy is VERBATIM from the C0 content lock
   (.codex-temp/exsel-unified-harness/c0/microcopy.md, "Client dashboard (My
   Exsel) labels" -> Upgrade card (shopping-only)). Hooked on
   woocommerce_account_dashboard, which WooCommerce fires ONLY inside the
   native My Account DASHBOARD endpoint (templates/myaccount/dashboard.php,
   logged-in users only) -- never on Orders/Downloads/Addresses/Edit-account,
   so the teaser cannot leak onto cart/checkout (this page's shared shell also
   renders those) or onto any other My Account tab. Additive: does not alter
   the native [woocommerce_my_account] markup, forms, nonces or endpoints.
   No per-product decision-analysis content anywhere in this block -- see
   FF_SHOP_PRODUCT_ANALYZE in single-product.php for that (separate, off).
   Link target: https://exsel.ai/passport -- the unified Exsel domain
   (.codex-temp/exsel-unified-harness/c0/vocabulary.md: "Exsel ... the brand
   and unified web experience at exsel.ai") + the public Passport landing
   route (route_content_matrix.json "/passport", surface "public Passport
   landing"). No shop.exsel.ai-local Passport route exists in this repo --
   Passport is a separate system (config/exsel_unified_workspace.json
   "passport" repo, status "discover_and_verify"), so this link is external.
   No footer-shell teaser variant is added: public_copy.md's footer column
   list (Passport: "How it works" / "What you need" / "Example output") and
   microcopy.md carry no approved copy for a shop-shell-footer placement, and
   the brief says not to invent one. */
if ( ! function_exists( 'ffw_account_passport_teaser' ) ) {
	function ffw_account_passport_teaser() {
		echo '<section class="ff-card ffw-passport-teaser" aria-labelledby="ffw-passport-teaser-h">';
		echo '<p id="ffw-passport-teaser-h" class="ffw-passport-teaser__h">Sell online? The Product-to-Profit Passport helps you investigate a product of your own.</p>';
		echo '<a class="ff-btn-secondary ffw-passport-teaser__cta" href="https://exsel.ai/passport">Learn about Passport</a>';
		echo '</section>';
	}
}
if ( ! has_action( 'woocommerce_account_dashboard', 'ffw_account_passport_teaser' ) ) {
	add_action( 'woocommerce_account_dashboard', 'ffw_account_passport_teaser', 20 );
}

/* Teaser-specific layout only -- .ff-card / .ff-btn-secondary geometry,
   colour and typography already come from the shared S1 primitives in
   ff-amz-tokens.php (ff_exsel_design_system_css); nothing here duplicates
   them. Loads on every My Account endpoint (is_account_page() is endpoint-
   agnostic); harmless on tabs where the markup above never prints -- a
   selector with no matching element is a silent no-op, same discipline used
   project-wide. */
if ( ! function_exists( 'ffw_account_passport_teaser_css' ) ) {
	function ffw_account_passport_teaser_css() {
		if ( ! function_exists( 'is_account_page' ) || ! is_account_page() ) { return; }
		echo '<style id="ffw-passport-teaser">';
		echo '.ffw-passport-teaser{padding:18px 20px;margin:0 0 20px;display:flex;flex-wrap:wrap;align-items:center;gap:14px;justify-content:space-between}';
		echo '.ffw-passport-teaser__h{margin:0;font:500 14px/1.5 var(--ffo-font,Mulish,Inter,Arial,sans-serif);color:var(--ffo-ink,#0F172A);flex:1 1 260px}';
		echo '.ffw-passport-teaser__cta{flex:0 0 auto}';
		echo '</style>';
	}
}
if ( ! has_action( 'wp_head', 'ffw_account_passport_teaser_css' ) ) {
	add_action( 'wp_head', 'ffw_account_passport_teaser_css', 99996 );
}

$ffw_body_mod = 'ffo-woo--account';
require get_stylesheet_directory() . '/ff-amz-woo-page-shell.php';
