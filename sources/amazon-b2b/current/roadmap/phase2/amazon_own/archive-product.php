<?php
/**
 * archive-product.php  --  shop.exsel.ai OWN Amazon search-results page (/shop)
 * Task card: amz-own-001  (electro-child theme, STRATEGY PIVOT)
 *
 * Thin theme-root template covering the WooCommerce Shop page and any other
 * `product` post-type archive. WC_Template_Loader resolves `archive-product.php`
 * for `is_shop()` / `is_post_type_archive('product')`, and locate_template()
 * checks the theme root for that exact filename first -- same precedence
 * mechanism as taxonomy-product_cat.php (see that file's header comment).
 *
 * NOTE (scope limitation, documented rather than silently assumed): WordPress
 * routes PRODUCT SEARCH RESULTS (`?s=...&post_type=product`) through the
 * standard `search.php` template hierarchy, NOT through `archive-product.php`
 * -- WC_Template_Loader::get_template_loader_default_file() has no `is_search()`
 * branch, so on a search results page it returns the original `$template`
 * unchanged (i.e. WordPress's own `search.php`/`index.php`, still Electro's).
 * This build therefore covers /shop and every `product_cat` term archive, but
 * NOT product search-results listings -- a `search.php` override would be a
 * separate, explicit follow-up task if the founder wants search results to
 * match too (flagged in DEPLOY.md and the task return's risks[]).
 *
 * SAFETY RULE: never calls get_header()/get_footer()/get_sidebar(). Requires
 * the same shared shell as taxonomy-product_cat.php -- ONE implementation,
 * zero duplication (DRY). See ff-amz-own-shop-shell.php for the full
 * architecture/reuse notes.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

require get_stylesheet_directory() . '/ff-amz-own-shop-shell.php';
