<?php
/**
 * Plugin Name: Envision Connect shop - WordPress core mail From
 * Description: WordPress core mail (lost-password link from wp-login, user notices, comment mail) is sent From
 *              "wordpress@<host>" unless a plugin changes it. That address is not a mailbox. This file sends core mail From the
 *              address already set as the WooCommerce sender (option woocommerce_email_from_address), the shop's own mailbox,
 *              so every shop email shows one identity. Only WordPress's own default (wordpress@ + this site's host) is replaced; a From that another
 *              plugin or a caller sets on purpose is left alone. An invalid or empty option changes nothing.
 *              Removing this file restores WordPress's default.
 *
 * Founder answer 2 Dec 2026 (via the Master Controller, R30): the shop's mailbox is real; no wordpress@ address is used.
 */

defined( 'ABSPATH' ) || exit;

add_filter(
	'wp_mail_from',
	static function ( $from ) {
		// WordPress's own default is wordpress@<network host without www.>; only that exact address is replaced.
		$host = preg_replace( '/^www\./i', '', (string) wp_parse_url( network_home_url(), PHP_URL_HOST ) );
		if ( ! is_string( $from ) || '' === $host || 0 !== strcasecmp( $from, 'wordpress@' . $host ) ) {
			return $from;
		}
		$shop = get_option( 'woocommerce_email_from_address', '' );
		return ( is_string( $shop ) && is_email( $shop ) ) ? $shop : $from;
	},
	20
);
