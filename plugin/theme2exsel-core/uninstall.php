<?php
/**
 * Remove the plugin's own options when it is deleted. Orders, invoices numbers on orders, enquiries,
 * pages and products are store records and are kept.
 *
 * @package theme2exsel-core
 */

defined( 'WP_UNINSTALL_PLUGIN' ) || exit;

global $wpdb;
$t2xc_options = $wpdb->get_col( "SELECT option_name FROM {$wpdb->options} WHERE option_name LIKE 't2xc\_%'" ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- uninstall only.
foreach ( (array) $t2xc_options as $t2xc_option ) {
	delete_option( $t2xc_option );
}
delete_transient( 't2xc_activation_redirect' );
