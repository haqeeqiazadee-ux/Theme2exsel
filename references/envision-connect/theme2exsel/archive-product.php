<?php
/**
 * Product archive (the shop page): the listing layout. Product searches are routed to search.php (inc/setup.php).
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();
if ( function_exists( 'theme2exsel_catv2_active' ) && theme2exsel_catv2_active() ) {
	get_template_part( 'template-parts/category-v2' );
} elseif ( function_exists( 'theme2exsel_listv2_active' ) && theme2exsel_listv2_active() ) {
	get_template_part( 'template-parts/results-v2' );       // the shop page and tag/attribute archives
} else {
	get_template_part( 'template-parts/product-listing' );
}
get_footer();
