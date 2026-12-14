<?php
/**
 * Price presentation per destination (founder ruling D3, 2026-09-25; strategy v2 sec 3.2).
 *
 * The store is B2B-only. How a price is laid out depends on the destination:
 *   net_plus_vat     - GB and NL (the seller's VAT registrations): the price excluding VAT, the
 *                      VAT amount on its own line and, in the buy box, the total including VAT.
 *   all_inclusive    - every other destination: one total price, labelled with a translatable
 *                      "total price" wording that each locale localises to its legal term.
 *   us_tax_breakdown - US: the price plus "plus applicable sales tax"; sales tax and total
 *                      lines when the offer carries them.
 *
 * Authority: amazon-b2b decides the presentation and every amount
 * (config/exsel_destination_commerce_contract.json). This file RENDERS: it never derives a
 * VAT amount from a rate, never rounds an offer amount and never converts a currency. Offer
 * money is integer minor units + exponent and is formatted with decimals = exponent.
 *
 * Presentation source, in order: the offer's price_presentation (when an offer is given or the
 * amazon-b2b bridge supplies one through `theme2exsel_destination_offer`); else the region
 * layer's display fallback ff_region_price_presentation( current destination ); else price on
 * enquiry. The theme never guesses a presentation.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * The three presentations the contract allows (contract enums.price_presentation).
 *
 * @return string[]
 */
function theme2exsel_price_presentations() {
	return array( 'net_plus_vat', 'all_inclusive', 'us_tax_breakdown' );
}

/**
 * The storefront's copy of the presentation rule (contract presentation_rule), used to
 * cross-check offers (contract INV-09): an offer citing any other rule id or effective date,
 * or a presentation other than the table's for its destination, is not rendered.
 * tests/price_presentation_harness.php asserts this copy equals the contract.
 *
 * @return array{rule_id:string,effective_date:string,table:array<string,string>}
 */
function theme2exsel_presentation_rule() {
	return array(
		'rule_id'        => 'FOUNDER-D3-PRICE-PRESENTATION-20260925',
		'effective_date' => '2026-09-25',
		'table'          => array(
			'GB' => 'net_plus_vat',
			'NL' => 'net_plus_vat',
			'US' => 'us_tax_breakdown',
			'*'  => 'all_inclusive',
		),
	);
}

/**
 * ISO-4217 currency => exponent the contract admits (contract money.currencies).
 *
 * @return array<string,int>
 */
function theme2exsel_currency_exponents() {
	return array(
		'EUR' => 2,
		'GBP' => 2,
		'USD' => 2,
		'PLN' => 2,
		'CZK' => 2,
		'RON' => 2,
		'SEK' => 2,
		'DKK' => 2,
		'CHF' => 2,
		'NOK' => 2,
		'HUF' => 0,
	);
}

/**
 * The offer fields the contract requires (contract offer_fields).
 *
 * @return string[]
 */
function theme2exsel_offer_fields() {
	return array(
		'sku', 'gtin14', 'destination_country', 'currency', 'exponent',
		'item_net', 'item_vat', 'item_gross', 'shipping_net', 'shipping_vat', 'shipping_gross',
		'total_net', 'total_vat', 'total_gross', 'vat_jurisdiction', 'vat_rate_bp', 'vat_rate_evidence',
		'place_of_supply_rule', 'seller_vat_id', 'ship_from_country', 'b2b_validation_state',
		'reverse_charge', 'price_presentation', 'presentation_rule_id', 'presentation_effective_date',
		'fx_rate_source', 'fx_rate_timestamp', 'shipping_promise', 'cache_ttl_s', 'audit_receipt_id',
	);
}

/* ---------------------------------------------------------------------------
 * Destination and locale
 * ------------------------------------------------------------------------ */

/**
 * The active WordPress locale (nl_NL, en_GB, ...), or '' outside WordPress.
 *
 * @return string
 */
function theme2exsel_current_locale() {
	if ( function_exists( 'determine_locale' ) ) {
		return (string) determine_locale();
	}
	return function_exists( 'get_locale' ) ? (string) get_locale() : '';
}

/**
 * Is the region layer's display fallback available? The filter lets tests and staged
 * installs switch it off; it cannot switch on a function that does not exist.
 *
 * @return bool
 */
function theme2exsel_region_available() {
	return function_exists( 'ff_region_price_presentation' ) && (bool) apply_filters( 'theme2exsel_use_region_layer', true );
}

/**
 * The locale's default destination (strategy v2 sec 3.3): what crawlers, no-cookie visitors and
 * JSON-LD see. Order: the region layer's locale table when it is active (its resolution wins,
 * as the locale registry documents); else the locale registry's theme2exsel_default_destination()
 * (inc/locale-registry.php, another lane's file, which applies the filter itself); else 'GB',
 * the theme's historical market. The `theme2exsel_default_destination` filter is applied with
 * the registry's signature ($destination, $registry_row, $locale). Anything that is not a
 * two-letter code falls back to 'GB'.
 *
 * Named differently from the registry's function so both files can load together.
 *
 * @param string|null $locale Locale key or code (null = the current request's).
 * @return string Two-letter country code.
 */
function theme2exsel_offer_default_destination( $locale = null ) {
	if ( theme2exsel_region_available() && function_exists( 'ff_region_locale_default_destination' ) ) {
		$slug = null === $locale
			? ( function_exists( 'ff_region_locale_from_request' ) ? (string) ff_region_locale_from_request() : strtolower( substr( theme2exsel_current_locale(), 0, 2 ) ) )
			: strtolower( substr( (string) $locale, 0, 2 ) );
		$row  = function_exists( 'theme2exsel_locale_row' ) ? theme2exsel_locale_row( $locale ) : array();
		$dest = apply_filters( 'theme2exsel_default_destination', (string) ff_region_locale_default_destination( $slug ), $row, $locale );
	} elseif ( function_exists( 'theme2exsel_default_destination' ) ) {
		$dest = theme2exsel_default_destination( $locale );
	} else {
		$dest = apply_filters( 'theme2exsel_default_destination', 'GB', array(), $locale );
	}
	$dest = strtoupper( (string) $dest );
	return preg_match( '/^[A-Z]{2}$/', $dest ) ? $dest : 'GB';
}

/**
 * The destination this request shows offers for: the region layer's (a confirmed choice, else
 * the locale default), else the locale default.
 *
 * @return string Two-letter country code.
 */
function theme2exsel_current_destination() {
	if ( theme2exsel_region_available() && function_exists( 'ff_region_destination' ) ) {
		$d = ff_region_destination();
		if ( is_array( $d ) && isset( $d['destination'] ) && preg_match( '/^[A-Z]{2}$/', (string) $d['destination'] ) ) {
			return (string) $d['destination'];
		}
	}
	return theme2exsel_offer_default_destination();
}

/**
 * Display-fallback presentation for a destination, from the region layer only. Null when the
 * region layer is absent or answers anything outside the three presentations.
 *
 * @param string $destination Two-letter country code.
 * @return array{price_presentation:string,presentation_rule_id:string}|null
 */
function theme2exsel_fallback_presentation( $destination ) {
	if ( ! theme2exsel_region_available() ) {
		return null;
	}
	$p = ff_region_price_presentation( $destination );
	if ( ! is_array( $p ) || ! isset( $p['price_presentation'] ) || ! in_array( $p['price_presentation'], theme2exsel_price_presentations(), true ) ) {
		return null;
	}
	return array(
		'price_presentation'   => $p['price_presentation'],
		'presentation_rule_id' => isset( $p['presentation_rule_id'] ) ? (string) $p['presentation_rule_id'] : '',
	);
}

/**
 * The current request's presentation (display fallback), or '' when none can be resolved.
 *
 * @return string
 */
function theme2exsel_current_presentation() {
	$p = theme2exsel_fallback_presentation( theme2exsel_current_destination() );
	return $p ? $p['price_presentation'] : '';
}

/* ---------------------------------------------------------------------------
 * Number formatting (G7)
 * ------------------------------------------------------------------------ */

/**
 * Default per-locale separators and currency position, in the locale registry's shape. Used
 * only when the registry (inc/locale-registry.php) is not loaded; locales not listed keep the
 * WooCommerce settings.
 *
 * @return array<string,array{thousand:string,decimal:string,currency_position:string}>
 */
function theme2exsel_price_format_defaults() {
	return array(
		'nl_NL' => array( 'thousand' => '.', 'decimal' => ',', 'currency_position' => 'before_space' ),
		'en_GB' => array( 'thousand' => ',', 'decimal' => '.', 'currency_position' => 'before' ),
		'de_DE' => array( 'thousand' => '.', 'decimal' => ',', 'currency_position' => 'after_space' ),
		// U+202F narrow no-break space groups thousands in French.
		'fr_FR' => array( 'thousand' => "\u{202F}", 'decimal' => ',', 'currency_position' => 'after_space' ),
	);
}

/**
 * wc_price() arguments for a locale: thousand_separator, decimal_separator and price_format.
 * Source: the locale registry's theme2exsel_price_format_args() when it is loaded (it applies
 * the `theme2exsel_price_format_args` filter itself); else the defaults above through the same
 * filter, with the registry's signature ($format, $registry_row, $locale). Both the registry
 * shape (thousand / decimal / currency_position before|before_space|after|after_space) and the
 * WooCommerce shape (thousand_separator / decimal_separator / currency_pos left|left_space|
 * right|right_space) are accepted; unsafe values are dropped and whatever is missing keeps the
 * WooCommerce setting.
 *
 * Named differently from the registry's function so both files can load together.
 *
 * @param string|null $locale Locale key or code (null = the current request's).
 * @return array
 */
function theme2exsel_price_money_args( $locale = null ) {
	if ( function_exists( 'theme2exsel_price_format_args' ) ) {
		$raw = theme2exsel_price_format_args( $locale );
	} else {
		$key      = null === $locale ? theme2exsel_current_locale() : (string) $locale;
		$defaults = theme2exsel_price_format_defaults();
		$raw      = apply_filters( 'theme2exsel_price_format_args', isset( $defaults[ $key ] ) ? $defaults[ $key ] : array(), array(), $key );
	}
	$out = array();
	if ( ! is_array( $raw ) ) {
		return $out;
	}
	$keys = array(
		'thousand_separator' => array( 'thousand', 'thousand_separator' ),
		'decimal_separator'  => array( 'decimal', 'decimal_separator' ),
	);
	foreach ( $keys as $wc_key => $names ) {
		foreach ( $names as $name ) {
			if ( isset( $raw[ $name ] ) && is_string( $raw[ $name ] ) && strlen( $raw[ $name ] ) <= 8 && ! preg_match( '/[0-9<>&"\']/', $raw[ $name ] ) ) {
				$out[ $wc_key ] = $raw[ $name ];
			}
		}
	}
	$formats  = array(
		'before'       => '%1$s%2$s',
		'left'         => '%1$s%2$s',
		'after'        => '%2$s%1$s',
		'right'        => '%2$s%1$s',
		'before_space' => '%1$s&nbsp;%2$s',
		'left_space'   => '%1$s&nbsp;%2$s',
		'after_space'  => '%2$s&nbsp;%1$s',
		'right_space'  => '%2$s&nbsp;%1$s',
	);
	$position = isset( $raw['currency_position'] ) ? $raw['currency_position'] : ( isset( $raw['currency_pos'] ) ? $raw['currency_pos'] : '' );
	if ( is_string( $position ) && isset( $formats[ $position ] ) ) {
		$out['price_format'] = $formats[ $position ];
	}
	return $out;
}

/**
 * Every wc_price() on the storefront follows the locale's separators (basket, checkout and
 * WooCommerce's own templates included). Admin and REST keep the store settings.
 *
 * @param array $args wc_price() arguments.
 * @return array
 */
function theme2exsel_wc_price_args( $args ) {
	if ( function_exists( 'theme2exsel_is_storefront' ) && ! theme2exsel_is_storefront() ) {
		return $args;
	}
	return array_merge( (array) $args, theme2exsel_price_money_args() );
}
add_filter( 'wc_price_args', 'theme2exsel_wc_price_args', 20 );

/**
 * Integer minor units => exact decimal string ("123456", 2 => "1234.56"). No rounding.
 *
 * @param int $minor    Amount in minor units (non-negative).
 * @param int $exponent Currency exponent.
 * @return string
 */
function theme2exsel_minor_to_decimal( $minor, $exponent ) {
	$minor    = (int) $minor;
	$exponent = (int) $exponent;
	if ( $exponent <= 0 ) {
		return (string) $minor;
	}
	$digits = str_pad( (string) $minor, $exponent + 1, '0', STR_PAD_LEFT );
	return substr( $digits, 0, -$exponent ) . '.' . substr( $digits, -$exponent );
}

/**
 * One formatted amount through wc_price() with the locale's separators.
 *
 * @param string $decimal  Decimal string with '.' as separator.
 * @param string $currency ISO-4217 code.
 * @param int    $decimals Decimals to print (the currency exponent for an offer).
 * @return string HTML.
 */
function theme2exsel_format_money( $decimal, $currency, $decimals ) {
	$args = array_merge(
		theme2exsel_price_money_args(),
		array(
			'currency' => (string) $currency,
			'decimals' => (int) $decimals,
		)
	);
	return wc_price( (float) $decimal, $args );
}

/* ---------------------------------------------------------------------------
 * Offer and envelope checks (render-time defence; the contract gate is the authority)
 * ------------------------------------------------------------------------ */

/**
 * Why an offer cannot be rendered ([] = renderable). Checks shape, money representation, the
 * sum identities, the rule identity and presentation (INV-09), the reverse-charge coupling and,
 * when given, that the offer is for the destination being shown. It never recomputes a VAT
 * amount from a rate (INV-04/06 belong to scripts/oneshot/check_destination_commerce_contract.py).
 *
 * @param mixed  $offer       Offer array (contract offer).
 * @param string $destination Expected destination ('' = any).
 * @return string[] Problem codes.
 */
function theme2exsel_offer_problems( $offer, $destination = '' ) {
	if ( ! is_array( $offer ) ) {
		return array( 'not_an_offer' );
	}
	$problems = array();
	foreach ( theme2exsel_offer_fields() as $field ) {
		if ( ! array_key_exists( $field, $offer ) ) {
			$problems[] = 'missing:' . $field;
		}
	}
	if ( $problems ) {
		return $problems;
	}
	$amounts = array( 'item_net', 'item_vat', 'item_gross', 'shipping_net', 'shipping_vat', 'shipping_gross', 'total_net', 'total_vat', 'total_gross' );
	foreach ( $amounts as $field ) {
		if ( ! is_int( $offer[ $field ] ) || $offer[ $field ] < 0 ) {
			$problems[] = 'amount:' . $field;
		}
	}
	if ( $problems ) {
		return $problems;
	}
	$exponents = theme2exsel_currency_exponents();
	if ( ! is_string( $offer['currency'] ) || ! isset( $exponents[ $offer['currency'] ] ) || $offer['exponent'] !== $exponents[ $offer['currency'] ] ) {
		$problems[] = 'currency_exponent';
	}
	if ( $offer['item_gross'] !== $offer['item_net'] + $offer['item_vat'] ) {
		$problems[] = 'INV-01';
	}
	if ( $offer['shipping_gross'] !== $offer['shipping_net'] + $offer['shipping_vat'] ) {
		$problems[] = 'INV-02';
	}
	if ( $offer['total_net'] !== $offer['item_net'] + $offer['shipping_net'] || $offer['total_vat'] !== $offer['item_vat'] + $offer['shipping_vat'] || $offer['total_gross'] !== $offer['item_gross'] + $offer['shipping_gross'] ) {
		$problems[] = 'INV-03';
	}
	if ( true === $offer['reverse_charge'] && ( 0 !== $offer['item_vat'] || 0 !== $offer['shipping_vat'] || 'approved' !== $offer['b2b_validation_state'] ) ) {
		$problems[] = 'INV-05';
	}
	if ( 'approved' !== $offer['b2b_validation_state'] && false !== $offer['reverse_charge'] ) {
		$problems[] = 'INV-12';
	}
	if ( ! in_array( $offer['b2b_validation_state'], array( 'approved', 'pending', 'rejected' ), true ) ) {
		$problems[] = 'b2b_validation_state';
	}
	$country = is_string( $offer['destination_country'] ) ? $offer['destination_country'] : '';
	if ( ! preg_match( '/^[A-Z]{2}$/', $country ) ) {
		$problems[] = 'destination_country';
	}
	$rule = theme2exsel_presentation_rule();
	if ( ! in_array( $offer['price_presentation'], theme2exsel_price_presentations(), true ) ) {
		$problems[] = 'price_presentation';
	}
	$expected = isset( $rule['table'][ $country ] ) ? $rule['table'][ $country ] : $rule['table']['*'];
	if ( $offer['presentation_rule_id'] !== $rule['rule_id'] || $offer['presentation_effective_date'] !== $rule['effective_date'] || $offer['price_presentation'] !== $expected ) {
		$problems[] = 'INV-09';
	}
	if ( '' !== (string) $destination && strtoupper( (string) $destination ) !== $country ) {
		$problems[] = 'destination_mismatch';
	}
	return $problems;
}

/**
 * The renderable offer for one sku from a contract envelope, or null (=> price on enquiry).
 * status=error fails closed for every offer; an errored sku, a missing or duplicated offer, an
 * inconsistent envelope or a stale non-identity FX rate (INV-07) also return null.
 *
 * @param mixed  $envelope    Decoded contract envelope.
 * @param string $sku         Sku.
 * @param string $destination Destination ('' = any).
 * @return array|null
 */
function theme2exsel_envelope_offer( $envelope, $sku, $destination = '' ) {
	if ( ! is_array( $envelope ) || ( $envelope['schema_version'] ?? '' ) !== '1.0' ) {
		return null;
	}
	$status = $envelope['status'] ?? '';
	$errors = isset( $envelope['errors'] ) && is_array( $envelope['errors'] ) ? $envelope['errors'] : null;
	$offers = isset( $envelope['offers'] ) && is_array( $envelope['offers'] ) ? $envelope['offers'] : null;
	if ( null === $errors || null === $offers || 'error' === $status || ! in_array( $status, array( 'ok', 'partial' ), true ) ) {
		return null;
	}
	if ( 'ok' === $status && $errors ) {
		return null;
	}
	foreach ( $errors as $error ) {
		if ( ! is_array( $error ) || ! isset( $error['sku'] ) || (string) $error['sku'] === (string) $sku ) {
			return null;
		}
	}
	$found = array();
	foreach ( $offers as $offer ) {
		if ( is_array( $offer ) && isset( $offer['sku'] ) && (string) $offer['sku'] === (string) $sku && ( '' === (string) $destination || ( $offer['destination_country'] ?? '' ) === strtoupper( (string) $destination ) ) ) {
			$found[] = $offer;
		}
	}
	if ( 1 !== count( $found ) ) {
		return null;
	}
	$offer = $found[0];
	if ( 'identity' !== ( $offer['fx_rate_source'] ?? '' ) ) {
		$generated = strtotime( (string) ( $envelope['generated_at'] ?? '' ) );
		$fx        = strtotime( (string) ( $offer['fx_rate_timestamp'] ?? '' ) );
		if ( false === $generated || false === $fx || ( $generated - $fx ) > 72 * 3600 ) {
			return null;
		}
	}
	return $offer;
}

/* ---------------------------------------------------------------------------
 * The view model and the renderer
 * ------------------------------------------------------------------------ */

/**
 * A price-on-enquiry view.
 *
 * @param string $reason Machine reason (never shown).
 * @return array
 */
function theme2exsel_price_enquiry_view( $reason ) {
	return array(
		'state'        => 'price_on_enquiry',
		'reason'       => (string) $reason,
		'presentation' => '',
		'rule_id'      => '',
		'source'       => '',
		'currency'     => '',
		'decimals'     => 0,
		'net'          => array(),
		'vat'          => null,
		'gross'        => array(),
		'reverse_charge' => false,
	);
}

/**
 * The view of an authoritative offer (amounts as exact decimal strings).
 *
 * @param array  $offer       Offer.
 * @param string $destination Expected destination ('' = any).
 * @return array
 */
function theme2exsel_offer_view( $offer, $destination = '' ) {
	$problems = theme2exsel_offer_problems( $offer, $destination );
	if ( $problems ) {
		return theme2exsel_price_enquiry_view( 'offer_invalid:' . implode( ',', $problems ) );
	}
	$exp = $offer['exponent'];
	return array(
		'state'          => 'price',
		'reason'         => '',
		'presentation'   => $offer['price_presentation'],
		'rule_id'        => $offer['presentation_rule_id'],
		'source'         => 'offer',
		'currency'       => $offer['currency'],
		'decimals'       => $exp,
		'net'            => array( theme2exsel_minor_to_decimal( $offer['item_net'], $exp ) ),
		'vat'            => theme2exsel_minor_to_decimal( $offer['item_vat'], $exp ),
		'gross'          => array( theme2exsel_minor_to_decimal( $offer['item_gross'], $exp ) ),
		'reverse_charge' => true === $offer['reverse_charge'],
	);
}

/**
 * The view of a WooCommerce product with no authoritative offer: the region layer's
 * presentation and WooCommerce's own excl./incl. figures (its tax engine, the store's rates).
 * The VAT line is WooCommerce's incl. figure minus its excl. figure; the theme applies no rate.
 * A variable or grouped product shows the lowest-highest range and no VAT line.
 *
 * @param WC_Product $product     Product.
 * @param string     $destination Destination.
 * @return array
 */
function theme2exsel_store_view( $product, $destination ) {
	$p = theme2exsel_fallback_presentation( $destination );
	if ( ! $p ) {
		return theme2exsel_price_enquiry_view( 'no_presentation' );
	}
	if ( ! function_exists( 'theme2exsel_tax_enabled' ) || ! theme2exsel_tax_enabled() ) {
		return theme2exsel_price_enquiry_view( 'tax_disabled' );
	}
	$items = array( $product );
	if ( $product->is_type( 'variable' ) || $product->is_type( 'grouped' ) ) {
		$items = array_filter( array_map( 'wc_get_product', (array) $product->get_children() ) );
	}
	$decimals = (int) wc_get_price_decimals();
	$rows     = array();
	foreach ( $items as $item ) {
		if ( ! $item || '' === (string) $item->get_price() ) {
			continue;
		}
		$net   = (float) wc_get_price_excluding_tax( $item );
		$gross = (float) wc_get_price_including_tax( $item );
		if ( $net > 0 && $gross > 0 ) {
			$rows[] = array( $net, $gross );
		}
	}
	if ( ! $rows ) {
		return theme2exsel_price_enquiry_view( 'no_price' );
	}
	$nets    = array_column( $rows, 0 );
	$grosses = array_column( $rows, 1 );
	$fmt     = function ( $x ) use ( $decimals ) {
		return number_format( (float) $x, $decimals, '.', '' );
	};
	$net     = array_values( array_unique( array( $fmt( min( $nets ) ), $fmt( max( $nets ) ) ) ) );
	$gross   = array_values( array_unique( array( $fmt( min( $grosses ) ), $fmt( max( $grosses ) ) ) ) );
	$single  = 1 === count( $rows );
	return array(
		'state'          => 'price',
		'reason'         => '',
		'presentation'   => $p['price_presentation'],
		'rule_id'        => $p['presentation_rule_id'],
		'source'         => 'store',
		'currency'       => (string) get_woocommerce_currency(),
		'decimals'       => $decimals,
		'net'            => $net,
		'vat'            => $single ? $fmt( $rows[0][1] - $rows[0][0] ) : null,
		'gross'          => $gross,
		'reverse_charge' => false,
	);
}

/**
 * The price view for an offer or a product.
 *
 * @param array|WC_Product|mixed $subject Contract offer, or a WooCommerce product.
 * @param string                 $context listing|buybox.
 * @param array                  $args    destination => override the current destination.
 * @return array View: state (price|price_on_enquiry), presentation, source, currency, amounts.
 */
function theme2exsel_price_view( $subject, $context = 'listing', $args = array() ) {
	if ( ! function_exists( 'theme2exsel_prices_switched_on' ) || ! theme2exsel_prices_switched_on() ) {
		return theme2exsel_price_enquiry_view( 'prices_off' );
	}
	$destination = isset( $args['destination'] ) && '' !== (string) $args['destination'] ? strtoupper( (string) $args['destination'] ) : '';
	if ( is_array( $subject ) ) {
		return theme2exsel_offer_view( $subject, $destination );
	}
	if ( ! ( class_exists( 'WC_Product' ) && $subject instanceof WC_Product ) ) {
		return theme2exsel_price_enquiry_view( 'no_subject' );
	}
	if ( '' === $destination ) {
		$destination = theme2exsel_current_destination();
	}
	// The amazon-b2b bridge may supply the authoritative offer: an array is rendered (or refused)
	// as an offer, never replaced by store figures; false / WP_Error = no offer => on enquiry.
	$bridge = apply_filters( 'theme2exsel_destination_offer', null, $subject, $destination, $context );
	if ( is_array( $bridge ) ) {
		return theme2exsel_offer_view( $bridge, $destination );
	}
	if ( null !== $bridge ) {
		return theme2exsel_price_enquiry_view( 'offer_unavailable' );
	}
	return theme2exsel_store_view( $subject, $destination );
}

/**
 * A formatted amount or range.
 *
 * @param string[] $values   One or two decimal strings.
 * @param array    $view     View.
 * @return string HTML.
 */
function theme2exsel_price_amount_html( $values, $view ) {
	$values = array_values( (array) $values );
	$first  = theme2exsel_format_money( $values[0], $view['currency'], $view['decimals'] );
	if ( count( $values ) < 2 ) {
		return $first;
	}
	/* translators: 1: lowest price, 2: highest price */
	return sprintf( esc_html__( '%1$s – %2$s', 'theme2exsel' ), $first, theme2exsel_format_money( $values[1], $view['currency'], $view['decimals'] ) );
}

/**
 * The label after an all-inclusive price. Deliberately not "incl. VAT": each locale's
 * translation carries its own legal wording, and a reverse-charged total contains no VAT.
 *
 * @return string Plain text.
 */
function theme2exsel_total_price_label() {
	/* translators: label after a single all-inclusive price; localise to the legal wording for the locale (for example "incl. VAT", "inkl. MwSt.", "TTC") */
	return __( 'total price', 'theme2exsel' );
}

/**
 * The HTML of a price view (the view must be in state "price").
 *
 * @param array  $view    View.
 * @param string $context listing|buybox.
 * @return string HTML.
 */
function theme2exsel_price_view_html( $view, $context ) {
	$buybox = 'buybox' === $context;
	$lines  = array();
	switch ( $view['presentation'] ) {
		case 'net_plus_vat':
			/* translators: %s: price excluding VAT */
			$main = sprintf( esc_html__( '%s excl. VAT', 'theme2exsel' ), theme2exsel_price_amount_html( $view['net'], $view ) );
			if ( $buybox ) {
				if ( null !== $view['vat'] ) {
					/* translators: %s: VAT amount */
					$lines['vat'] = sprintf( esc_html__( 'VAT %s', 'theme2exsel' ), theme2exsel_price_amount_html( array( $view['vat'] ), $view ) );
				}
				/* translators: %s: price including VAT */
				$lines['gross'] = sprintf( esc_html__( 'Total incl. VAT %s', 'theme2exsel' ), theme2exsel_price_amount_html( $view['gross'], $view ) );
			}
			break;
		case 'all_inclusive':
			$main = theme2exsel_price_amount_html( $view['gross'], $view ) . ' <small class="woocommerce-price-suffix">' . esc_html( theme2exsel_total_price_label() ) . '</small>';
			break;
		case 'us_tax_breakdown':
			$main = theme2exsel_price_amount_html( $view['net'], $view );
			if ( ! $buybox ) {
				$main .= ' <small class="woocommerce-price-suffix">' . esc_html__( 'plus applicable sales tax', 'theme2exsel' ) . '</small>';
				break;
			}
			$lines['tax_note'] = esc_html__( 'plus applicable sales tax', 'theme2exsel' );
			if ( 'offer' === $view['source'] ) {
				/* translators: %s: sales tax amount */
				$lines['vat'] = sprintf( esc_html__( 'Sales tax %s', 'theme2exsel' ), theme2exsel_price_amount_html( array( $view['vat'] ), $view ) );
				/* translators: %s: total including sales tax */
				$lines['gross'] = sprintf( esc_html__( 'Total %s', 'theme2exsel' ), theme2exsel_price_amount_html( $view['gross'], $view ) );
			}
			break;
		default:
			return '';
	}
	if ( $buybox && $view['reverse_charge'] ) {
		$lines['reverse_charge'] = esc_html__( 'Reverse charge: VAT is accounted for by the buyer.', 'theme2exsel' );
	}
	$tag  = $buybox ? 'div' : 'span';
	$html = '<' . $tag . ' class="t2x-price t2x-price--' . esc_attr( $view['presentation'] ) . '" data-presentation="' . esc_attr( $view['presentation'] ) . '"'
		. ( '' !== $view['rule_id'] ? ' data-presentation-rule="' . esc_attr( $view['rule_id'] ) . '"' : '' ) . '>'
		. '<span class="t2x-price__main">' . $main . '</span>';
	foreach ( $lines as $key => $line ) {
		$html .= ' <span class="t2x-price__line t2x-price__line--' . esc_attr( $key ) . '">' . $line . '</span>';
	}
	return $html . '</' . $tag . '>';
}

/**
 * The price component. Renders the offer's or product's price in its destination's
 * presentation, or "Price on enquiry" when nothing authoritative can be rendered.
 *
 * @param array|WC_Product $offer_or_product Contract offer, or a WooCommerce product.
 * @param string           $context          listing (row / card) | buybox (product page).
 * @param array            $args             destination => override the current destination.
 * @return string HTML.
 */
function theme2exsel_render_price( $offer_or_product, $context = 'listing', $args = array() ) {
	$context = 'buybox' === $context ? 'buybox' : 'listing';
	$view    = theme2exsel_price_view( $offer_or_product, $context, $args );
	if ( 'price' === $view['state'] ) {
		$html = theme2exsel_price_view_html( $view, $context );
		if ( '' !== $html ) {
			return $html;
		}
	}
	return theme2exsel_price_enquiry_html();
}

/**
 * The one "no price" label on the storefront.
 *
 * @return string HTML.
 */
function theme2exsel_price_enquiry_html() {
	return '<span class="t2x-price t2x-price--enquiry">' . esc_html__( 'Price on enquiry', 'theme2exsel' ) . '</span>';
}

/**
 * The price line every product tile, rail, card and buy box shows (founder 2026-11-11: one uniform
 * display): the price where the product has one, else "Price on enquiry". Never an empty line and
 * never a zero amount: a product with no price, or a price of 0, is on enquiry.
 *
 * @param WC_Product|mixed $product Product.
 * @param string           $context listing|buybox.
 * @return string HTML.
 */
function theme2exsel_price_or_enquiry_html( $product, $context = 'listing' ) {
	if ( ! theme2exsel_product_has_price( $product, $context ) ) {
		return theme2exsel_price_enquiry_html();
	}
	return theme2exsel_render_price( $product, $context );
}

/**
 * True when a price view carries an amount above zero (a zero offer from a bridge is no price).
 *
 * @param array $view Price view.
 * @return bool
 */
function theme2exsel_price_view_positive( $view ) {
	foreach ( array( 'net', 'gross' ) as $key ) {
		foreach ( array_values( (array) ( isset( $view[ $key ] ) ? $view[ $key ] : array() ) ) as $amount ) {
			if ( is_numeric( $amount ) && (float) $amount > 0 ) {
				return true;
			}
		}
	}
	return false;
}

/**
 * True when the product shows a real price (state "price" with a renderable presentation).
 *
 * @param WC_Product|mixed $product Product.
 * @param string           $context listing|buybox.
 * @return bool
 */
function theme2exsel_product_has_price( $product, $context = 'listing' ) {
	if ( ! theme2exsel_show_prices() || ! ( class_exists( 'WC_Product' ) && $product instanceof WC_Product ) ) {
		return false;
	}
	$view = theme2exsel_price_view( $product, $context );
	return 'price' === $view['state'] && theme2exsel_price_view_positive( $view ) && '' !== theme2exsel_price_view_html( $view, $context );
}

/**
 * One sentence saying how prices on this request are presented ('' when prices cannot show).
 *
 * @param string|null $presentation Presentation (defaults to the current request's).
 * @return string Plain text.
 */
function theme2exsel_price_basis_sentence( $presentation = null ) {
	if ( null === $presentation ) {
		$presentation = theme2exsel_current_presentation();
	}
	switch ( $presentation ) {
		case 'net_plus_vat':
			return __( 'Prices are shown excluding VAT, with the VAT amount listed separately.', 'theme2exsel' );
		case 'all_inclusive':
			return __( 'Each price shown is the total price.', 'theme2exsel' );
		case 'us_tax_breakdown':
			return __( 'Prices exclude applicable sales tax, which is shown before you pay.', 'theme2exsel' );
	}
	return '';
}

/**
 * WooCommerce's shop and basket tax display follow the destination's presentation (all
 * inclusive => including tax; net + VAT and US => excluding tax, with tax on its own line), so
 * the basket and checkout lay money out the way the catalogue does. Unresolved presentation:
 * unchanged, and the basket / checkout gate stays closed (theme2exsel_cart_prices_ready()).
 *
 * @param mixed $value Stored option value.
 * @return mixed
 */
function theme2exsel_tax_display_by_presentation( $value ) {
	if ( function_exists( 'theme2exsel_is_storefront' ) && ! theme2exsel_is_storefront() ) {
		return $value;
	}
	// Before init the region layer cannot see the visitor's confirmed destination yet.
	if ( function_exists( 'did_action' ) && ! did_action( 'init' ) ) {
		return $value;
	}
	$presentation = theme2exsel_current_presentation();
	if ( '' === $presentation ) {
		return $value;
	}
	return 'all_inclusive' === $presentation ? 'incl' : 'excl';
}
add_filter( 'option_woocommerce_tax_display_shop', 'theme2exsel_tax_display_by_presentation', 20 );
add_filter( 'option_woocommerce_tax_display_cart', 'theme2exsel_tax_display_by_presentation', 20 );
