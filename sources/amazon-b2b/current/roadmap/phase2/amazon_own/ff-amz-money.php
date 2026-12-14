<?php
/** Exact WooCommerce major-unit to POD-engine minor-unit boundary. */
if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_money_internal_exponents' ) ) {
	function ff_money_internal_exponents() {
		return array(
			'EUR' => 2, 'GBP' => 2, 'USD' => 2, 'PLN' => 2,
			'CZK' => 2, 'RON' => 2, 'BGN' => 2, 'SEK' => 2,
			'DKK' => 2, 'CHF' => 2, 'NOK' => 2,
			'HUF' => 0,
		);
	}
}

if ( ! function_exists( 'ff_money_to_internal_minor' ) ) {
	/** Return null for an unknown currency, fractional unit, or overflow. */
	function ff_money_to_internal_minor( $major, $currency ) {
		$table = ff_money_internal_exponents();
		$code = strtoupper( trim( (string) $currency ) );
		if ( ! isset( $table[ $code ] ) ) { return null; }
		if ( ! preg_match( '/^([0-9]+)(?:\.([0-9]+))?$/D', trim( (string) $major ), $parts ) ) { return null; }
		$exponent = $table[ $code ];
		$fraction = isset( $parts[2] ) ? rtrim( $parts[2], '0' ) : '';
		if ( strlen( $fraction ) > $exponent ) { return null; }
		$factor = 10 ** $exponent;
		$whole_digits = ltrim( $parts[1], '0' );
		$whole_digits = '' === $whole_digits ? '0' : $whole_digits;
		$max_whole = (string) intdiv( PHP_INT_MAX, $factor );
		if ( strlen( $whole_digits ) > strlen( $max_whole )
			|| ( strlen( $whole_digits ) === strlen( $max_whole ) && strcmp( $whole_digits, $max_whole ) > 0 ) ) { return null; }
		$fraction_minor = (int) str_pad( $fraction, $exponent, '0' );
		if ( (int) $whole_digits > intdiv( PHP_INT_MAX - $fraction_minor, $factor ) ) { return null; }
		$minor = (int) $whole_digits * $factor + $fraction_minor;
		return $minor >= 0 ? $minor : null;
	}
}

if ( ! function_exists( 'ff_money_from_internal_minor' ) ) {
	/** Exact decimal string for WooCommerce fee APIs; null fails closed. */
	function ff_money_from_internal_minor( $minor, $currency ) {
		$table = ff_money_internal_exponents();
		$code = strtoupper( trim( (string) $currency ) );
		if ( ! isset( $table[ $code ] ) || ! is_int( $minor ) || $minor < 0 ) { return null; }
		$factor = 10 ** $table[ $code ];
		$whole = (string) intdiv( $minor, $factor );
		if ( 0 === $table[ $code ] ) { return $whole; }
		return $whole . '.' . str_pad( (string) ( $minor % $factor ), $table[ $code ], '0', STR_PAD_LEFT );
	}
}
