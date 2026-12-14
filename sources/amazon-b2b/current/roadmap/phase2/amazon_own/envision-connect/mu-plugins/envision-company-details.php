<?php
/**
 * Plugin Name: Envision - Company details in the footer and on the contact page
 * Description: Shows who the business is where a visitor and an ad reviewer look for it: legal name, address, Chamber of
 *              Commerce (KvK) number, NL and UK VAT numbers, phones and email, in the footer on every page and as a block on
 *              the contact page (Ads / DMCC "easy to find" business details, board item B12, 2 Dec 2026).
 *
 * Source of truth: envision_seo_company() in envision-seo.php, the company facts already published on the Terms of Sale,
 * the Returns policy and the Request a Quote page. Nothing is entered here, so a detail that is not recorded there is simply not shown, never invented. Without that function this file prints nothing.
 *
 * Footer: the theme prints the footer-extras widget area inside its footer when it is active. This file makes that area
 * active and prints the block at its start (dynamic_sidebar_before fires even when no widget is placed there), so the
 * block sits in the theme's own footer markup and styling; any widget placed there later still shows after it.
 * Contact page: a block printed after the main content of /contact-us/ (get_footer), not added to the page content, because
 * the theme's claim scrubber removes plain address and phone text from page content.
 * Rollback: delete this file; nothing else is changed and nothing is stored.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_COMPANY_SIDEBAR = 'theme2exsel-footer-extras';
const ENVISION_COMPANY_CONTACT = 'contact-us';

/** The recorded company facts, trimmed, empty ones dropped. [] when the source function is missing. */
function envision_company_facts() {
	if ( ! function_exists( 'envision_seo_company' ) ) {
		return array();
	}
	$facts = (array) envision_seo_company();
	$out   = array();
	foreach ( $facts as $key => $value ) {
		$value = is_scalar( $value ) ? trim( (string) $value ) : '';
		if ( '' !== $value ) {
			$out[ (string) $key ] = $value;
		}
	}
	return $facts && isset( $out['legalName'] ) ? $out : array();
}

/** "NL" to "The Netherlands"; any other recorded country code is shown as recorded. */
function envision_company_country( $code ) {
	$names = array(
		'NL' => 'The Netherlands',
		'GB' => 'United Kingdom',
	);
	return $names[ strtoupper( (string) $code ) ] ?? (string) $code;
}

/** The postal address as one line: street, place, country, only the parts that are recorded. */
function envision_company_address( array $f ) {
	$parts = array_filter(
		array(
			$f['street'] ?? '',
			trim( ( $f['postal'] ?? '' ) . ' ' . ( $f['locality'] ?? '' ) ), // Dutch order: postcode, then place.
			isset( $f['country'] ) ? envision_company_country( $f['country'] ) : '',
		),
		'strlen'
	);
	return implode( ', ', $parts );
}

/** A tel: link for a recorded phone number (digits and a leading +). */
function envision_company_tel( $label, $phone, $shown = null ) {
	$digits = preg_replace( '/[^0-9+]/', '', (string) $phone );
	return '<a href="' . esc_url( 'tel:' . $digits, array( 'tel' ) ) . '">' . esc_html( $label . ' ' . ( null !== $shown && '' !== $shown ? $shown : $phone ) ) . '</a>';
}

/** The register and tax numbers that are recorded, as plain labelled text. */
function envision_company_numbers( array $f ) {
	$numbers = array();
	if ( isset( $f['kvk'] ) ) {
		$numbers[] = 'KvK (Chamber of Commerce) ' . $f['kvk'];
	}
	if ( isset( $f['vat_nl'] ) ) {
		$numbers[] = 'VAT ' . $f['vat_nl'];
	}
	if ( isset( $f['vat_uk'] ) ) {
		$numbers[] = 'UK VAT ' . $f['vat_uk'];
	}
	return $numbers;
}

/** Phone and email links for the recorded contact details. */
function envision_company_contact_links( array $f ) {
	$links = array();
	if ( isset( $f['phone_uk'] ) ) {
		$links[] = envision_company_tel( 'UK', $f['phone_uk'], $f['phone_uk_shown'] ?? null );
	}
	if ( isset( $f['phone_nl'] ) ) {
		$links[] = envision_company_tel( 'NL', $f['phone_nl'] );
	}
	if ( isset( $f['email'] ) ) {
		$links[] = '<a href="' . esc_url( 'mailto:' . $f['email'], array( 'mailto' ) ) . '">' . esc_html( $f['email'] ) . '</a>';
	}
	return $links;
}

/** The footer block: one compact paragraph. */
function envision_company_footer_html() {
	$f = envision_company_facts();
	if ( ! $f ) {
		return '';
	}
	$bits = array( '<strong>' . esc_html( $f['legalName'] ) . '</strong>' );
	$addr = envision_company_address( $f );
	if ( '' !== $addr ) {
		$bits[] = esc_html( $addr );
	}
	foreach ( envision_company_numbers( $f ) as $number ) {
		$bits[] = esc_html( $number );
	}
	$bits = array_merge( $bits, envision_company_contact_links( $f ) );
	return '<p class="envision-company" style="margin:0 0 .75rem;font-size:.8125rem;line-height:1.6">' . implode( ' &middot; ', $bits ) . '</p>';
}

/** The contact-page block: a short labelled list. */
function envision_company_contact_html() {
	$f = envision_company_facts();
	if ( ! $f ) {
		return '';
	}
	$rows = array( array( 'Company', esc_html( $f['legalName'] ) ) );
	$addr = envision_company_address( $f );
	if ( '' !== $addr ) {
		$rows[] = array( 'Address', esc_html( $addr ) );
	}
	$numbers = envision_company_numbers( $f );
	if ( $numbers ) {
		$rows[] = array( 'Registration and tax', implode( '<br>', array_map( 'esc_html', $numbers ) ) );
	}
	$links = envision_company_contact_links( $f );
	if ( $links ) {
		$rows[] = array( 'Phone and email', implode( '<br>', $links ) );
	}
	$html = '';
	foreach ( $rows as $row ) {
		$html .= '<dt style="font-weight:600;margin-top:.75rem">' . esc_html( $row[0] ) . '</dt><dd style="margin:0">' . $row[1] . '</dd>';
	}
	return '<section class="envision-company-card" aria-labelledby="envision-company-h" style="margin-top:2rem">'
		. '<h2 id="envision-company-h">Company details</h2><dl>' . $html . '</dl></section>';
}

// Footer: make the theme's footer-extras area render, then print the block at its start.
add_filter(
	'is_active_sidebar',
	static function ( $is_active, $index ) {
		return ( ENVISION_COMPANY_SIDEBAR === $index && envision_company_facts() ) ? true : $is_active;
	},
	10,
	2
);
add_action(
	'dynamic_sidebar_before',
	static function ( $index ) {
		if ( ENVISION_COMPANY_SIDEBAR === $index ) {
			echo envision_company_footer_html(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- every value is escaped where the HTML is built.
		}
	}
);

// Contact page: printed between the page's main content and the footer. The theme runs page content through its claim
// scrubber, which removes plain address and phone text, so the block is not added to the content; get_footer fires before
// the footer template, after the main element has closed.
add_action(
	'get_footer',
	static function () {
		if ( ! function_exists( 'is_page' ) || ! is_page( ENVISION_COMPANY_CONTACT ) ) {
			return;
		}
		$block = envision_company_contact_html();
		if ( '' !== $block ) {
			echo '<div class="wrap">' . $block . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- every value is escaped where the HTML is built.
		}
	}
);
