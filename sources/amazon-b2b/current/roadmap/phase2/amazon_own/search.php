<?php
/**
 * search.php  --  shop.exsel.ai OWN Amazon search-results page (?s=...)
 * Task card: amz-own-004  (KNOWN GAP #1 -- product search results)
 *
 * WordPress routes product SEARCH results (?s=...&post_type=product, the query
 * the sitewide chrome search form POSTs) through the standard `search.php`
 * template hierarchy -- WC_Template_Loader::get_template_loader_default_file()
 * has no is_search() branch, so it returns WordPress's own search.php/index.php
 * (previously Electro's, styled nothing like the category anatomy). This
 * theme-root search.php takes precedence (locate_template() checks the theme
 * root for `search.php` before falling back), and reuses the IDENTICAL shared,
 * self-contained shell that taxonomy-product_cat.php and archive-product.php
 * use -- so the search page renders with the exact same 286px department
 * sidebar, 175/1fr/240 result rows, info strip, and pagination. ZERO
 * duplication (DRY): all layout/markup/CSS lives once in the shell.
 *
 * The shell already branches on is_search() for (a) the "Results for \"X\""
 * heading and (b) loop props derived from the main $wp_query (WC_Query does not
 * set them for is_search()), so result-count and pagination are correct here.
 *
 * SAFETY RULE: never calls get_header()/get_footer()/get_sidebar() -- see
 * ff-amz-own-shop-shell.php's header for the full incident history. Fully
 * self-contained shell; the sitewide chrome fires via wp_body_open()/wp_footer().
 *
 * SCOPE NOTE (documented, not silently assumed): search.php serves ALL front-end
 * searches. The chrome form scopes searches to post_type=product, so the main
 * query returns products and each row renders via the product-gated
 * ffo_result_row() (which no-ops on any non-product post). A hypothetical
 * unscoped site search would therefore list only its product hits, with
 * non-products silently skipped -- graceful, never fatal. Restricting the query
 * to products for every search would be a functions.php pre_get_posts change
 * (out of this template's scope) if the founder ever wants that guarantee.
 *
 * Rollback = delete this file (search reverts instantly to Electro rendering).
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

require get_stylesheet_directory() . '/ff-amz-own-shop-shell.php';
