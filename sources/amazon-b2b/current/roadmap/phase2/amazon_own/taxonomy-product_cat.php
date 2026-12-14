<?php
/**
 * taxonomy-product_cat.php  --  shop.exsel.ai OWN Amazon search-results page
 * Task card: amz-own-001  (electro-child theme, STRATEGY PIVOT)
 *
 * Thin theme-root template. WordPress/WooCommerce give a theme-root
 * `taxonomy-product_cat.php` precedence over Woo's own
 * `woocommerce/taxonomy-product_cat.php` (WC_Template_Loader::template_loader()
 * -> get_template_loader_default_file() resolves `taxonomy-product_cat.php` for
 * any `product_cat` term archive, then locate_template() checks the theme root
 * for that exact filename FIRST). Placed at electro-child theme root.
 *
 * SAFETY RULE: never calls get_header()/get_footer()/get_sidebar() -- see
 * ff-amz-own-shop-shell.php's header comment for the full incident history and
 * rationale. This file only requires the shared, self-contained shell/content
 * implementation so `archive-product.php` (the /shop page) can run the
 * IDENTICAL content function with zero duplication (DRY) -- see that file's
 * header comment for the complete reuse/architecture notes.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

require get_stylesheet_directory() . '/ff-amz-own-shop-shell.php';
