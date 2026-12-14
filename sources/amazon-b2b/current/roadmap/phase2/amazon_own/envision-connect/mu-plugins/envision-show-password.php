<?php
/**
 * Plugin Name: Envision Connect — show-password eye
 * Description: WooCommerce adds a "Show password" button after every password field (login, register, checkout,
 * account details). The theme does not load WooCommerce's own stylesheet, so the button showed as an empty grey bar
 * under the field. This prints the missing styles: an eye icon inside the field on the right, crossed out while the
 * password is shown.
 */

defined( 'ABSPATH' ) || exit;

add_action( 'wp_head', 'envision_show_password_css', 99 );

/** Inline CSS for WooCommerce's show-password toggle (front end only). */
function envision_show_password_css() {
	if ( is_admin() ) {
		return;
	}
	$eye     = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%234a5568' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z'/%3E%3Ccircle cx='12' cy='12' r='3'/%3E%3C/svg%3E";
	$eye_off = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%234a5568' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24'/%3E%3Cline x1='1' y1='1' x2='23' y2='23'/%3E%3C/svg%3E";
	echo '<style id="envision-show-password">'
		. '.password-input{position:relative;display:block}'
		. '.password-input input[type=password],.password-input input[type=text]{padding-right:48px!important}'
		. '.password-input .show-password-input{position:absolute!important;top:0;bottom:0;right:4px;width:40px!important;height:auto!important;min-height:0!important;margin:0!important;padding:0!important;border:0!important;border-radius:6px;box-shadow:none!important;cursor:pointer;'
		. 'background:transparent url("' . $eye . '") no-repeat center/20px 20px!important}'
		. '.password-input .show-password-input.display-password{background-image:url("' . $eye_off . '")!important}'
		. '.password-input .show-password-input:hover{background-color:rgba(0,0,0,.05)!important}'
		. '.password-input .show-password-input:focus-visible{outline:2px solid #0a7d6f;outline-offset:-4px}'
		. '</style>' . "\n";
}
