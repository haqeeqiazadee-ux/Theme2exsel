<?php
/**
 * A page: a profile page when the slug is one, else the parent's page template.
 *
 * @package theme2exsel-envision-connect
 */

defined( 'ABSPATH' ) || exit;

$t2x_slug = (string) get_post_field( 'post_name', get_queried_object_id() );
if ( theme2exsel_family_page( $t2x_slug ) ) {
	get_header();
	theme2exsel_family_render_page( $t2x_slug );
	get_footer();
} else {
	require get_template_directory() . '/page.php';
}
