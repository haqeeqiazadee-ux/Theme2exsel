<?php
/**
 * Plugin Name: Envision Unsubscribe Sync Key (hash only)
 * Description: SHA-256 of the key the sender's PC sends to read /wp-json/envision/v1/unsub-list. Not the key itself. The hash is not secret (the key is 256-bit random and stays in the sender PC's Credential Manager); rotate with `init-sync-key --rotate`, then change the hash here.
 */
defined( 'ABSPATH' ) || exit;
if ( ! defined( 'ENVISION_UNSUB_SYNC_KEY_SHA256' ) ) {
	define( 'ENVISION_UNSUB_SYNC_KEY_SHA256', 'ea60b7d4cfafa3fc888ee269110248f68683cb87854b21aae7677c753a7f898f' );
}
