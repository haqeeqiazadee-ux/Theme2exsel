<?php
/**
 * Remove the plugin's own options and user meta when it is deleted. Orders, invoices numbers on orders, enquiries,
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

// Plugin-owned user meta: social sign-in links (_t2xc_sl_sub_<provider>, _t2xc_sl_last, _t2xc_sl_signup).
$t2xc_meta = $wpdb->get_col( "SELECT DISTINCT meta_key FROM {$wpdb->usermeta} WHERE meta_key LIKE '\_t2xc\_%'" ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- uninstall only.
foreach ( (array) $t2xc_meta as $t2xc_key ) {
	delete_metadata( 'user', 0, $t2xc_key, '', true );
}
