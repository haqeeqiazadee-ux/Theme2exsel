<?php
/**
 * Single product: the theme's product page anatomy inside the site shell.
 * Overrides woocommerce/templates/single-product.php.
 *
 * @package theme2exsel
 * @version 1.6.4
 */

defined( 'ABSPATH' ) || exit;

get_header();
?>
<main id="main" class="wrap">
	<?php
	while ( have_posts() ) {
		the_post();
		wc_get_template_part( 'content', 'single-product' );
	}
	?>
</main>
<?php
theme2exsel_pdp_overlays( wc_get_product( get_queried_object_id() ) );
get_footer();
