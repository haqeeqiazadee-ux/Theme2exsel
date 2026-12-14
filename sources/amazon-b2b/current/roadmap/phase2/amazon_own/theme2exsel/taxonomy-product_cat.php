<?php
/**
 * Product category archive: the same listing layout as the shop page.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();
get_template_part( function_exists( 'theme2exsel_catv2_active' ) && theme2exsel_catv2_active() ? 'template-parts/category-v2' : 'template-parts/product-listing' );
get_footer();
