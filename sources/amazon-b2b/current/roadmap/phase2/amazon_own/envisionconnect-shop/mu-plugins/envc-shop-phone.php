<?php
/**
 * Plugin Name: Envision Connect shop - the shop's phone number (one option)
 * Description: Shows the shop's phone number in every place the theme and the main site show one, from ONE option
 *              (envc_shop_phone): the footer (every page, the Contact page included), the seller block on product pages (theme option t2x_pdp_seller, field phone) and a telephone / ContactPoint
 *              entry on the Organization in the JSON-LD graph. An empty option shows nothing anywhere. The number itself
 *              lives only in the option, never in code. It is a telephone number, not a WhatsApp link (ruling R23).
 *              Page content is not used: the theme's DMCC gate removes any paragraph holding a phone-like number.
 *              Removing this file removes the number from all three places.
 *
 * Founder answer 2 Dec 2026 (via the Master Controller): the founder gave the shop phone number (D6, phone part); it is set in the option on the live site, not here.
 * The shop's UK address and mailbox are still the founder's to give.
 */

defined( 'ABSPATH' ) || exit;

/** The one option, as typed, or '' when it is not a usable number (8 to 15 digits). */
function envc_shop_phone(): string {
	$raw = get_option( 'envc_shop_phone', '' );
	$raw = is_string( $raw ) ? trim( $raw ) : '';
	if ( ! preg_match( '/^\+?[0-9][0-9 ().\-]{6,30}$/', $raw ) ) {
		return '';                                   // digits, spaces and + ( ) . - only: no markup.
	}
	$n = strlen( (string) preg_replace( '/\D/', '', $raw ) );
	return ( $n >= 8 && $n <= 15 ) ? $raw : '';
}

/** The number as a tel: URI (+ and digits only). */
function envc_shop_phone_tel(): string {
	return preg_replace( '/[^+0-9]/', '', envc_shop_phone() );
}

/** The phone as a link, or '' when there is none. */
function envc_shop_phone_link(): string {
	$p = envc_shop_phone();
	return '' === $p ? '' : '<a href="tel:' . esc_attr( envc_shop_phone_tel() ) . '">' . esc_html( $p ) . '</a>';
}

// Footer: the theme's footer widget area ("extras") is printed inside the footer; the number is added to it.
add_filter(
	'is_active_sidebar',
	static function ( $active, $index ) {
		return ( 'theme2exsel-footer-extras' === $index && '' !== envc_shop_phone() ) ? true : $active;
	},
	10,
	2
);
add_action(
	'dynamic_sidebar_before',
	static function ( $index ) {
		if ( 'theme2exsel-footer-extras' === $index && '' !== envc_shop_phone() ) {
			echo '<p class="envc-phone">' . esc_html__( 'Phone', 'theme2exsel' ) . ': ' . envc_shop_phone_link() . '</p>'; // phpcs:ignore WordPress.Security.EscapeOutput -- link is built from escaped parts.
		}
	}
);

// Seller block: the theme reads the seller from option t2x_pdp_seller; the phone field follows the one option.
add_filter(
	'option_t2x_pdp_seller',
	static function ( $value ) {
		$phone = envc_shop_phone();
		$data  = is_array( $value ) ? $value : json_decode( is_string( $value ) ? $value : '', true );
		if ( ! is_array( $data ) || empty( $data['name'] ) ) {
			return $value;
		}
		if ( '' === $phone ) {
			unset( $data['phone'] );                 // one option only: no phone when it is empty.
			return $data;
		}
		$data['phone'] = $phone;
		return $data;
	}
);

// JSON-LD: the theme's Organization node has no telephone; the same @id node is repeated with it (nodes with one @id merge).
add_action(
	'wp_footer',
	static function () {
		$tel = envc_shop_phone_tel();
		if ( '' === $tel ) {
			return;
		}
		$org = array(
			'@context'     => 'https://schema.org',
			'@type'        => 'Organization',
			'@id'          => home_url( '/' ) . '#org',
			'telephone'    => envc_shop_phone(),
			'contactPoint' => array(
				array(
					'@type'       => 'ContactPoint',
					'contactType' => 'sales',
					'telephone'   => envc_shop_phone(),
				),
			),
		);
		echo '<script type="application/ld+json">' . wp_json_encode( $org, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP ) . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput
	},
	50
);
