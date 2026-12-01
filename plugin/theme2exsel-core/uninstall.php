<?php
/**
 * Remove the plugin's own settings, transients and user meta when it is deleted.
 *
 * Kept, because they are store records: orders and the invoice numbers stored on them, enquiries, pages, products,
 * and the invoice and enquiry sequence counters - a reinstall must never reissue INV-000001 or ENQ-000001 while
 * documents carrying those references still exist (Codex r12 Z9). On multisite every site is cleaned, in bounded
 * batches, and the network's shared user meta once (Codex r12 Z10).
 *
 * @package theme2exsel-core
 */

defined( 'WP_UNINSTALL_PLUGIN' ) || exit;

/**
 * Clean the current site's options and transients (sequence counters are kept).
 */
function theme2exsel_core_uninstall_site() {
	global $wpdb;
	$keep = array( 't2xc_invoice_counter', 't2xc_enquiry_counter' );
	// phpcs:ignore WordPress.DB.DirectDatabaseQuery -- uninstall only.
	$names = $wpdb->get_col(
		"SELECT option_name FROM {$wpdb->options} WHERE option_name LIKE 't2xc\\_%' OR option_name LIKE '\\_transient\\_t2xc\\_%' OR option_name LIKE '\\_transient\\_timeout\\_t2xc\\_%' OR option_name LIKE '\\_site\\_transient\\_t2xc\\_%' OR option_name LIKE '\\_site\\_transient\\_timeout\\_t2xc\\_%'"
	);
	foreach ( (array) $names as $name ) {
		if ( in_array( $name, $keep, true ) ) {
			continue;
		}
		if ( 0 === strpos( $name, '_transient_timeout_' ) || 0 === strpos( $name, '_site_transient_timeout_' ) ) {
			continue; // Removed together with its transient below.
		}
		if ( 0 === strpos( $name, '_site_transient_' ) ) {
			delete_site_transient( substr( $name, strlen( '_site_transient_' ) ) );
		} elseif ( 0 === strpos( $name, '_transient_' ) ) {
			delete_transient( substr( $name, strlen( '_transient_' ) ) );
		} else {
			delete_option( $name );
		}
	}
	delete_transient( 't2xc_activation_redirect' );
}

if ( is_multisite() ) {
	$theme2exsel_core_offset = 0;
	do {
		$theme2exsel_core_sites = get_sites(
			array(
				'fields' => 'ids',
				'number' => 100,
				'offset' => $theme2exsel_core_offset,
			)
		);
		foreach ( $theme2exsel_core_sites as $theme2exsel_core_site ) {
			switch_to_blog( (int) $theme2exsel_core_site );
			theme2exsel_core_uninstall_site();
			restore_current_blog();
		}
		$theme2exsel_core_offset += 100;
	} while ( count( $theme2exsel_core_sites ) === 100 && $theme2exsel_core_offset < 100000 );
} else {
	theme2exsel_core_uninstall_site();
}

// Plugin-owned user meta (social sign-in links: _t2xc_sl_sub_<provider>, _t2xc_sl_last, _t2xc_sl_signup). User meta is
// shared by every site of a network, so this runs once.
global $wpdb;
// phpcs:ignore WordPress.DB.DirectDatabaseQuery -- uninstall only.
$theme2exsel_core_meta = $wpdb->get_col( "SELECT DISTINCT meta_key FROM {$wpdb->usermeta} WHERE meta_key LIKE '\\_t2xc\\_%'" );
foreach ( (array) $theme2exsel_core_meta as $theme2exsel_core_key ) {
	delete_metadata( 'user', 0, $theme2exsel_core_key, '', true );
}
