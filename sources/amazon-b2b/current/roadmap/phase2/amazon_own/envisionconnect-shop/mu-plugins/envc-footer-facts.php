<?php
/**
 * Plugin Name: Envision Connect shop - truthful footer (no demo content)
 * Description: The Electro parent theme prints demo footer content when no value is set: a demo phone number, a London
 *              address, a "$20 coupon" newsletter box whose form does nothing, and six social icons that all link to "#".
 *              On envisionconnect.shop (Envision Connect B.V., business customers only) that is a misleading claim, so this
 *              file turns those four blocks off and prints the company's own address in the address block. It uses the
 *              theme's own filters, so no theme file is edited, and removing this file restores the theme's behaviour.
 *
 * Facts used: the company address recorded on the shop's own Terms, Returns policy and Contact page. No phone number and no
 * UK address are shown (founder ruling D6, 2 Dec 2026: nothing is used until he supplies them).
 * Board item: SHOP Phase 1 (R19); ad-policy risk removal, 2 Dec 2026.
 */

defined( 'ABSPATH' ) || exit;

/** The company address as the shop's own pages publish it. */
function envc_footer_address() {
	return 'Envision Connect B.V.' . "\n" . 'Campus Seven Cities, Lange Kleiweg 62 B' . "\n" . 'Rijswijk, The Netherlands';
}

// The newsletter band: its form has no action and its button does nothing, and the marketing line promises a "$20 coupon".
add_filter( 'electro_footer_newsletter', '__return_false', 99 );

// The call-us block: a demo number. The block is shown only when the number is not empty.
add_filter( 'electro_footer_call_us', '__return_false', 99 );
add_filter( 'electro_call_us_number', '__return_empty_string', 99 );

// The social icons: every network is a "#" link.
add_filter( 'electro_footer_social_icons', '__return_false', 99 );

// The address block: the company's own address instead of the demo London address.
add_filter(
	'electro_footer_address_content',
	static function () {
		return envc_footer_address();
	},
	99
);
