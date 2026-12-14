<?php
/**
 * Optional purchase-order and VAT numbers on the classic checkout, email first (Baymard),
 * company optional. Neither field is required. The VAT number is checked against the billing
 * country's format (theme2exsel_vat_number_formats(); unknown countries: 8-15 letters and
 * digits); a VIES lookup, if any, is a site integration on `theme2exsel_vat_number_vies_result`. WooCommerce saves any billing_* field it knows
 * about as order meta (_billing_po_number, _billing_vat_number) with no extra save hook.
 *
 * Ported from the certified ff-commerce-fields.php. Because this file loads with the theme on
 * every request - including the ?wc-ajax=checkout submission - no mu-plugin copy is needed.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * VAT-number format per billing country (the number WITH its country prefix, after
 * theme2exsel_vat_number_normalise()), plus a format example for the error message. Format only:
 * whether a number is registered is VIES's answer (theme2exsel_vat_number_vies_result filter).
 *
 * @return array<string,array{0:string,1:string}> Country => [regex, example].
 */
function theme2exsel_vat_number_formats() {
	return array(
		'GB' => array( '/^(GB|XI)(\d{9}|\d{12}|GD\d{3}|HA\d{3})$/', 'GB123456789' ),
		'NL' => array( '/^NL\d{9}B\d{2}$/', 'NL123456789B01' ),
		'DE' => array( '/^DE\d{9}$/', 'DE123456789' ),
		'FR' => array( '/^FR[0-9A-HJ-NP-Z]{2}\d{9}$/', 'FR12345678901' ),
		'BE' => array( '/^BE[01]\d{9}$/', 'BE0123456789' ),
		'AT' => array( '/^ATU\d{8}$/', 'ATU12345678' ),
		'IE' => array( '/^IE(\d{7}[A-W][A-IW]?|\d[A-Z+*]\d{5}[A-W])$/', 'IE1234567T' ),
		'IT' => array( '/^IT\d{11}$/', 'IT12345678901' ),
		'ES' => array( '/^ES[A-Z0-9]\d{7}[A-Z0-9]$/', 'ESX1234567X' ),
		'PL' => array( '/^PL\d{10}$/', 'PL1234567890' ),
		'PT' => array( '/^PT\d{9}$/', 'PT123456789' ),
		'SE' => array( '/^SE\d{10}01$/', 'SE123456789001' ),
		'DK' => array( '/^DK\d{8}$/', 'DK12345678' ),
		'FI' => array( '/^FI\d{8}$/', 'FI12345678' ),
		'CZ' => array( '/^CZ\d{8,10}$/', 'CZ12345678' ),
		'HU' => array( '/^HU\d{8}$/', 'HU12345678' ),
		'LU' => array( '/^LU\d{8}$/', 'LU12345678' ),
	);
}

/**
 * Uppercase, drop spaces, dots and dashes, and add the billing country's prefix when the buyer
 * typed the number without it.
 *
 * @param string $raw     As typed.
 * @param string $country Billing country code.
 * @return string
 */
function theme2exsel_vat_number_normalise( $raw, $country ) {
	$vat     = strtoupper( preg_replace( '/[\s.\-]+/', '', (string) $raw ) );
	$country = strtoupper( (string) $country );
	$own     = 'GB' === $country ? array( 'GB', 'XI' ) : array( $country );
	if ( '' !== $vat && isset( theme2exsel_vat_number_formats()[ $country ] ) && ! in_array( substr( $vat, 0, 2 ), $own, true ) ) {
		$vat = $country . $vat;
	}
	return $vat;
}

/**
 * Does a VAT number match the billing country's format? Countries without a listed format
 * get a format-only sanity check: 8 to 15 uppercase letters and digits.
 *
 * @param string $raw     As typed.
 * @param string $country Billing country code.
 * @return bool
 */
function theme2exsel_vat_number_valid( $raw, $country ) {
	$vat     = theme2exsel_vat_number_normalise( $raw, $country );
	$formats = theme2exsel_vat_number_formats();
	$country = strtoupper( (string) $country );
	if ( isset( $formats[ $country ] ) ) {
		return 1 === preg_match( $formats[ $country ][0], $vat );
	}
	return 1 === preg_match( '/^[A-Z0-9]{8,15}$/', $vat );
}

/**
 * The format error for a billing country.
 *
 * @param string $country Billing country code.
 * @return string
 */
function theme2exsel_vat_number_error( $country ) {
	$country = strtoupper( (string) $country );
	$formats = theme2exsel_vat_number_formats();
	$name    = $country;
	if ( function_exists( 'WC' ) && WC() && isset( WC()->countries ) && isset( WC()->countries->countries[ $country ] ) ) {
		$name = html_entity_decode( (string) WC()->countries->countries[ $country ], ENT_QUOTES, 'UTF-8' );
	}
	if ( isset( $formats[ $country ] ) ) {
		/* translators: 1: billing country name, 2: format example such as NL123456789B01 */
		return sprintf( __( 'Enter a VAT number valid for %1$s, for example %2$s.', 'theme2exsel' ), $name, $formats[ $country ][1] );
	}
	/* translators: %s: billing country name */
	return sprintf( __( 'Enter a VAT number valid for %s: 8 to 15 letters and digits.', 'theme2exsel' ), $name );
}

if ( ! function_exists( 'ff_commerce_checkout_fields' ) ) {
	/**
	 * Add the fields (a site that still carries the old mu-plugin keeps its copy; the guard
	 * lets both coexist).
	 *
	 * @param array $fields Checkout fields.
	 * @return array
	 */
	function theme2exsel_checkout_fields( $fields ) {
		if ( isset( $fields['billing']['billing_email'] ) ) {
			$fields['billing']['billing_email']['priority'] = 5;
		}
		if ( isset( $fields['billing']['billing_company'] ) ) {
			$fields['billing']['billing_company']['required'] = false;
		}
		$fields['billing']['billing_po_number']  = array(
			'type'         => 'text',
			'label'        => __( 'Purchase order number', 'theme2exsel' ),
			'description'  => __( 'Printed on our invoice so your accounts team can match it.', 'theme2exsel' ),
			'required'     => false,
			'priority'     => 200,
			'class'        => array( 'form-row-first' ),
			'maxlength'    => 35,
			'autocomplete' => 'off',
		);
		$fields['billing']['billing_vat_number'] = array(
			'type'              => 'text',
			'label'             => __( 'VAT number', 'theme2exsel' ),
			'description'       => __( 'With the country prefix, for example NL123456789B01.', 'theme2exsel' ),
			'required'          => false,
			'priority'          => 210,
			'class'             => array( 'form-row-last' ),
			'maxlength'         => 20,
			'autocomplete'      => 'off',
			'custom_attributes' => array(
				'autocapitalize' => 'characters',
				'spellcheck'     => 'false',
			),
		);
		return $fields;
	}
	add_filter( 'woocommerce_checkout_fields', 'theme2exsel_checkout_fields' );

	/**
	 * Validate the formats (both optional).
	 *
	 * @param array    $data   Posted data.
	 * @param WP_Error $errors Errors.
	 */
	function theme2exsel_checkout_validate( $data, $errors ) {
		$raw     = isset( $data['billing_vat_number'] ) ? trim( (string) $data['billing_vat_number'] ) : '';
		$country = isset( $data['billing_country'] ) ? strtoupper( (string) $data['billing_country'] ) : '';
		if ( '' !== $raw ) {
			if ( ! theme2exsel_vat_number_valid( $raw, $country ) ) {
				$errors->add( 'billing_vat_number_format', theme2exsel_vat_number_error( $country ), array( 'id' => 'billing_vat_number' ) );
			} else {
				// VIES (or any registry) is a site integration: null = not checked; false or a
				// WP_Error = not confirmed. The theme itself never calls VIES.
				$vies = apply_filters( 'theme2exsel_vat_number_vies_result', null, theme2exsel_vat_number_normalise( $raw, $country ), $country );
				if ( false === $vies || is_wp_error( $vies ) ) {
					$errors->add( 'billing_vat_number_vies', __( 'This VAT number could not be confirmed with the EU VAT register (VIES). Check it, or leave the field empty and we will contact you.', 'theme2exsel' ), array( 'id' => 'billing_vat_number' ) );
				}
			}
		}
		$po = isset( $data['billing_po_number'] ) ? trim( (string) $data['billing_po_number'] ) : '';
		if ( '' !== $po && ! preg_match( '#^[A-Za-z0-9 ./_-]{1,35}$#', $po ) ) {
			$errors->add( 'billing_po_number_format', __( 'Use letters, numbers, spaces, dots, dashes and slashes only, up to 35 characters.', 'theme2exsel' ), array( 'id' => 'billing_po_number' ) );
		}
	}
	add_action( 'woocommerce_after_checkout_validation', 'theme2exsel_checkout_validate', 10, 2 );
}
