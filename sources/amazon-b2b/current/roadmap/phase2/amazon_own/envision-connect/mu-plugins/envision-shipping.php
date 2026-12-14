<?php
/**
 * Plugin Name: Envision Connect — DHL shipping
 * Description: Thin shipping method. Prices come from the private DHL sheet engine over a signed call, cached per cart. On any failure the zone's own flat rates above zero stay; a zone without one shows "Shipping by quote". Never a zero price.
 *
 * The site sends only product id, quantity, weight, dimensions, sell price, the internal UPI product_key when stamped, and destination. It receives only a price, a currency and a service name.
 * Endpoint and secret live in wp-config.php (ENVISION_DHL_ENDPOINT, ENVISION_DHL_SECRET). Without them the method offers no rate.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_DHL_METHOD = 'envision_dhl';
const ENVISION_DHL_CACHE_SECONDS = 21600;
const ENVISION_DHL_FAIL_CACHE_SECONDS = 120;
const ENVISION_DHL_TIMEOUT_SECONDS = 12;
/** SH-2 round 3: how long a full-postcode "ordinary" verdict from a real DHL answer may stand in for the quote when DHL is down: 30 days (DHL changes its remote-area list at most a few times a year; a month keeps the evidence fresh while covering a long outage). */
const ENVISION_DHL_VERDICT_SECONDS = 2592000;
/** Shown, with an enquiry link, when checkout is paused for a basket because delivery could not be confirmed (SH-2; Master Controller ruling 3 Dec 2026). */
const ENVISION_DHL_HELP_PHONE = '020 4646 7221';
/**
 * Bulk jobs (WP-CLI: the Set Prices quote worker, catalogue pricing) may ask at most this many new DHL quotes a day.
 * Every quote is one call to the quote web app, whose Google account allows about 20,000 web fetches a day for every
 * script it runs; on 2026-11-10 a catalogue pricing run asked about 52,000 and every checkout went to "Shipping by quote"
 * for the rest of the day. Shoppers' quotes are never capped. Cached answers do not count.
 */
const ENVISION_DHL_CLI_DAILY_CAP = 10000;   // founder 2026-11-26: raised from 3000 for the pricing catch-up; the rest of the ~20,000 Google fetches stay for shoppers
/**
 * The engine refuses a line without three dimensions (it has no fallback box set), and over half the catalogue has none.
 * A light item with no dimensions is sent as this box instead: big enough for anything up to the weight cap, so the price
 * can be a little high but never too low. A heavier item without dimensions stays by-quote.
 */
const ENVISION_DHL_FALLBACK_CM = array( 30.0, 20.0, 15.0 );
const ENVISION_DHL_FALLBACK_MAX_KG = 2.0;

function envision_dhl_configured() {
	return defined( 'ENVISION_DHL_ENDPOINT' ) && defined( 'ENVISION_DHL_SECRET' ) && '' !== (string) ENVISION_DHL_ENDPOINT && '' !== (string) ENVISION_DHL_SECRET;
}

/**
 * One line per cart item. Null when any item lacks a real weight, because a guessed weight would be a wrong price.
 * A light item with no dimensions gets the fallback box (see ENVISION_DHL_FALLBACK_CM); its real weight is still sent.
 */
function envision_dhl_lines( $package ) {
	$lines = array();
	foreach ( (array) ( $package['contents'] ?? array() ) as $item ) {
		$product = $item['data'] ?? null;
		if ( ! $product instanceof WC_Product ) {
			return null;
		}
		$weight = (float) wc_get_weight( (float) $product->get_weight(), 'kg' );
		$qty = (int) ( $item['quantity'] ?? 0 );
		$price = (float) $product->get_price( 'edit' );
		if ( $weight <= 0 || $qty <= 0 || $price <= 0 ) {
			return null;
		}
		$cm = array_map( 'floatval', array( $product->get_length(), $product->get_width(), $product->get_height() ) );
		if ( min( $cm ) <= 0 && $weight <= ENVISION_DHL_FALLBACK_MAX_KG ) {
			$cm = ENVISION_DHL_FALLBACK_CM;
		}
		$lines[] = array(
			'id' => (int) $product->get_id(),
			'qty' => $qty,
			'kg' => round( $weight, 3 ),
			'cm' => $cm,
			'value' => round( $price, 2 ),
			'hs' => (string) $product->get_meta( 'hs_code', true ),
		);
		$upi = envision_dhl_upi_key( $product );
		if ( null !== $upi ) {
			$lines[ count( $lines ) - 1 ]['product_key'] = $upi;
		}
	}
	return $lines ?: null;
}

function envision_dhl_signature( $secret, $time, $body ) {
	return 't=' . $time . ',v1=' . hash_hmac( 'sha256', $time . '.' . $body, $secret );
}

/** Reads only ok, total, currency and service from the answer. Anything else in it is ignored. */
function envision_dhl_parse_answer( $code, $raw ) {
	$data = 200 === (int) $code ? json_decode( (string) $raw, true ) : null;
	if ( ! is_array( $data ) || true !== ( $data['ok'] ?? false ) ) {
		return null;
	}
	$total = $data['total'] ?? null;
	if ( ! is_numeric( $total ) || (float) $total <= 0 || get_woocommerce_currency() !== ( $data['currency'] ?? '' ) ) {
		return null;
	}
	$answer = array( 'total' => round( (float) $total, 2 ), 'service' => sanitize_text_field( (string) ( $data['service'] ?? '' ) ) );
	if ( array_key_exists( 'insurance', $data ) ) {
		// present only on an insured request: DHL's own insurance price, or null = "insurance not priced" (the total then carries none)
		$answer['insurance'] = ( is_numeric( $data['insurance'] ) && (float) $data['insurance'] > 0 ) ? round( (float) $data['insurance'], 2 ) : null;
	}
	return $answer;
}

/** An answer URL must stay on the endpoint's own host, or be Apps Script's answer host over https. */
function envision_dhl_answer_url_ok( $url ) {
	$host = (string) wp_parse_url( $url, PHP_URL_HOST );
	$scheme = (string) wp_parse_url( $url, PHP_URL_SCHEME );
	if ( 'https' === $scheme && 'script.googleusercontent.com' === $host ) {
		return true;
	}
	return '' !== $host && $host === wp_parse_url( ENVISION_DHL_ENDPOINT, PHP_URL_HOST ) && $scheme === wp_parse_url( ENVISION_DHL_ENDPOINT, PHP_URL_SCHEME );
}

/**
 * Apps Script runs doPost on the POST, then hands over the answer at a one-time URL that must be read by GET.
 * WordPress would POST to that URL again and Google answers 400, so the redirect is followed here. Both calls share one time limit.
 */
function envision_dhl_post( $payload ) {
	$start = microtime( true );
	$response = wp_remote_post( ENVISION_DHL_ENDPOINT, array(
		'timeout' => ENVISION_DHL_TIMEOUT_SECONDS,
		'redirection' => 0,
		'headers' => array( 'Content-Type' => 'application/json' ),
		'body' => $payload,
	) );
	if ( is_wp_error( $response ) || ! in_array( (int) wp_remote_retrieve_response_code( $response ), array( 301, 302, 303 ), true ) ) {
		return $response;
	}
	$location = (string) wp_remote_retrieve_header( $response, 'location' );
	$left = ENVISION_DHL_TIMEOUT_SECONDS - ( microtime( true ) - $start );
	if ( $left < 1 || ! envision_dhl_answer_url_ok( $location ) ) {
		return new WP_Error( 'envision_dhl_redirect', 'No usable answer URL.' );
	}
	return wp_remote_get( $location, array( 'timeout' => $left, 'redirection' => 0 ) );
}

/**
 * True when this request may call the quote web app. Command-line (bulk) callers draw on a daily budget (UTC day);
 * everyone else always may. The counter is a non-autoloaded option per day; older days are removed when a new day starts.
 */
function envision_dhl_cli_budget_ok() {
	if ( ! ( defined( 'WP_CLI' ) && WP_CLI ) ) {
		return true;
	}
	global $wpdb;
	$key = 'envision_dhl_cli_' . gmdate( 'Ymd' );
	if ( add_option( $key, '0', '', false ) ) {     // first bulk quote of the UTC day: drop every older day's counter
		$wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND option_name < %s", $wpdb->esc_like( 'envision_dhl_cli_' ) . '%', $key ) );
	}
	// One conditional increment in the database, so concurrent workers can never pass the cap together.
	$won = $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->options} SET option_value = CAST(option_value AS UNSIGNED) + 1 WHERE option_name = %s AND CAST(option_value AS UNSIGNED) < %d", $key, ENVISION_DHL_CLI_DAILY_CAP ) );
	wp_cache_delete( $key, 'options' );
	return 1 === (int) $won;
}

/**
 * Adding to, or removing from, the basket recalculates the cart, and that used to fetch a live DHL price (3.7-4.8 s on
 * the Apps Script engine) on every click. The price is only shown on the basket and checkout pages, which calculate it
 * themselves, so these requests skip shipping (founder 2026-11-11: "Add to Cart is extremely slow").
 */
/* Only the recalculation WooCommerce runs inside the add itself (WC_Cart hooks calculate_totals on woocommerce_add_to_cart
   at priority 20) skips shipping. Any later calculation in the same request - a cart or checkout page, the order review,
   the Store API, an order being placed - quotes as before. */
$GLOBALS['envision_dhl_in_add'] = false;
add_action( 'woocommerce_add_to_cart', static function () { $GLOBALS['envision_dhl_in_add'] = true; }, 19 );
add_action( 'woocommerce_add_to_cart', static function () { $GLOBALS['envision_dhl_in_add'] = false; }, 21 );
add_filter(
	'woocommerce_cart_ready_to_calc_shipping',
	static function ( $ready ) {
		return $ready && empty( $GLOBALS['envision_dhl_in_add'] );
	},
	20
);

/**
 * Founder 2026-11-11: shipping is part of each product's price (Set Prices writes the shelf price and keeps the shipping per piece in
 * ff_ship_unit_ex), so a basket whose every line carries it is delivered free, in every zone (a remote GB postcode pays only the supplement below,
 * the one case that asks DHL). A line without it
 * (a product priced before the change) keeps the live DHL quote as before.
 */
const ENVISION_SHIP_INCLUDED_META = 'ff_ship_unit_ex';
const ENVISION_FREE_RATE_ID = 'envision_dhl:included';

function envision_dhl_shipping_included( $package ) {
	// Every line of the whole basket, not only this package (Codex R1 P2: a split basket must not free one package while another
	// still holds a product without shipping in its price). Outside a cart (no WC()->cart) the package's own lines are used.
	$lines = ( function_exists( 'WC' ) && WC()->cart ) ? WC()->cart->get_cart() : (array) ( $package['contents'] ?? array() );
	if ( ! $lines ) {
		return false;
	}
	foreach ( $lines as $line ) {
		$product = $line['data'] ?? null;
		if ( ! $product instanceof WC_Product ) {
			return false;
		}
		$owner = $product->get_parent_id() ? $product->get_parent_id() : $product->get_id();
		if ( '' === trim( (string) get_post_meta( $owner, ENVISION_SHIP_INCLUDED_META, true ) ) ) {
			return false;
		}
	}
	return true;
}

function envision_dhl_free_rate() {
	$rate = new WC_Shipping_Rate( ENVISION_FREE_RATE_ID, __( 'Free delivery', 'theme2exsel' ), 0, array(), ENVISION_DHL_METHOD, 'included' );
	$rate->add_meta_data( 'shipping_included', 'yes' );
	return $rate;
}

/**
 * Founder 2026-11-24: a remote UK postcode pays the actual DHL price for that postcode above the delivery already in the product
 * prices. Set Prices puts DHL to the reference postcode (EC1A 1BB, see set_prices_quote_worker.php) into each price as ff_ship_unit_ex
 * per piece. The supplement is the real DHL total for the buyer's postcode less the larger of (a) the delivery included in the basket
 * (ff_ship_unit_ex x quantity, every line) and (b) the DHL total for the same basket to the reference postcode, so an ordinary
 * postcode never pays, whatever the carton steps. Anything unknown (not GB, no postcode yet, inside an add to cart, either DHL quote
 * missing) is by quote, never free (R21).
 */
const ENVISION_DHL_REFERENCE_POSTCODE = 'EC1A 1BB';
/** The ordinary-postcode reference per country the supplement is measured against (R21, 2 Dec 2026: the Dutch Wadden islands are priced by DHL as a remote area too). */
const ENVISION_DHL_REFERENCE_POSTCODES = array( 'GB' => ENVISION_DHL_REFERENCE_POSTCODE, 'NL' => '1011 AB' );

/** A forces-mail address (BFPO): DHL prices it as mainland but cannot deliver there, so it is never quoted and never free. */
function envision_dhl_is_bfpo( $country, $postcode ) {
	return 'GB' === strtoupper( (string) $country ) && 1 === preg_match( '/^\s*(BFPO|BF\s*\d)/i', (string) $postcode );
}

function envision_dhl_included_total( $package ) {
	$total = 0.0;
	foreach ( (array) ( $package['contents'] ?? array() ) as $line ) {
		$product = $line['data'] ?? null;
		if ( ! $product instanceof WC_Product ) {
			return null;
		}
		$owner = $product->get_parent_id() ? $product->get_parent_id() : $product->get_id();
		$unit = (string) get_post_meta( $owner, ENVISION_SHIP_INCLUDED_META, true );
		if ( ! is_numeric( $unit ) || (float) $unit < 0 ) {
			return null;
		}
		$total += (float) $unit * (int) ( $line['quantity'] ?? 0 );
	}
	return $total;
}

function envision_dhl_remote_surcharge( $package ) {
	$country = strtoupper( (string) ( $package['destination']['country'] ?? '' ) );
	$postcode = strtoupper( trim( (string) ( $package['destination']['postcode'] ?? '' ) ) );
	if ( ! isset( ENVISION_DHL_REFERENCE_POSTCODES[ $country ] ) || '' === $postcode || ! empty( $GLOBALS['envision_dhl_in_add'] ) ) {
		return 0.0;
	}
	$included = envision_dhl_included_total( $package );
	if ( null === $included ) {
		return 0.0;
	}
	$actual = envision_dhl_quote( $package );
	if ( ! is_array( $actual ) || ! is_numeric( $actual['total'] ?? null ) ) {
		return envision_dhl_unpriced_supplement( $country, $postcode );   // DHL has no price (Northern Ireland, forces mail) or is down (SH-2): by quote, unless this exact postcode has a durable ordinary carrier verdict
	}
	$reference_package = $package;
	$reference_package['destination']['postcode'] = ENVISION_DHL_REFERENCE_POSTCODES[ $country ];
	$reference = envision_dhl_quote( $reference_package );
	if ( ! is_array( $reference ) || ! is_numeric( $reference['total'] ?? null ) ) {
		return envision_dhl_unpriced_supplement( $country, $postcode );   // without the reference the supplement cannot be told from the ordinary price: by quote, never free (Codex R1 P1)
	}
	$supplement = max( 0.0, round( (float) $actual['total'] - max( $included, (float) $reference['total'] ), 2 ) );
	envision_dhl_verdict_remember( $country, $postcode, (float) $actual['total'], (float) $reference['total'] );
	return $supplement;
}

/**
 * SH-2 round 3 (Master Controller ruling 3 Dec 2026, OPTION B): a DHL outage must never waive a supplement on a guess. There is no static
 * list and no inference from a postcode area: the only thing that lets checkout proceed with the delivery already in the price during an
 * outage is a DURABLE CARRIER VERDICT for that exact full postcode, stored every time DHL really priced it (and the reference postcode) for
 * a basket: "ordinary" if DHL's price was within the tolerance of the ordinary reference, otherwise "remote". A verdict is kept in a
 * non-autoloaded option (it survives cache flushes, unlike a transient), stands for 30 days, and the newest real answer replaces it. A
 * postcode DHL has not priced in that time, a malformed one, Northern Ireland, forces mail, the Crown dependencies, the Isle of Wight and
 * the Isles of Scilly have no ordinary verdict: checkout stays closed with the phone notice. Why not DHL's published remote-area list
 * (option A): it is a spreadsheet download the store does not hold, its sector/range format could not be read with certainty here, and an
 * approximation of it is exactly the failure this round removes.
 */
function envision_dhl_gb_parts( $postcode ) {
	// Strict shape only: letters, digits and whitespace, nothing else ("L$S1 4AB" is not LS1 4AB).
	if ( 1 !== preg_match( '/^([A-Z]{1,2})(\d{1,2})([A-Z]?)\s*(\d[ABD-HJLNP-UW-Z]{2})$/', strtoupper( trim( (string) $postcode ) ), $m ) ) {
		return null;
	}
	return array( 'area' => $m[1], 'num' => (int) $m[2], 'raw_num' => $m[2], 'suffix' => $m[3], 'inward' => $m[4] );
}

/** Canonical GB outward-code grammar (BS 7666): A9, A9A, A99, AA9, AA9A, AA99 with the letters each position may use. */
function envision_dhl_gb_outward_valid( $outward ) {
	return 1 === preg_match( '/^(?:[A-PR-UWYZ][0-9][A-HJKSTUW]?|[A-PR-UWYZ][A-HK-Y][0-9][ABEHMNPRV-Y]?|[A-PR-UWYZ][0-9]{2}|[A-PR-UWYZ][A-HK-Y][0-9]{2})$/', $outward );
}

/** The normalised full postcode a verdict is filed under, or '' when none may be: malformed, NI, BFPO, Crown dependencies, Isle of Wight, Scilly. */
function envision_dhl_postcode_norm( $country, $postcode ) {
	$text = strtoupper( trim( (string) $postcode ) );
	if ( 'GB' === $country ) {
		$p = envision_dhl_gb_parts( $text );
		if ( null === $p || (string) $p['num'] !== $p['raw_num'] || $p['num'] < 1 || in_array( $p['area'], array( 'BT', 'IM', 'JE', 'GY' ), true ) || envision_dhl_is_bfpo( 'GB', $text ) ) {
			return '';
		}
		$outward = $p['area'] . $p['raw_num'] . $p['suffix'];
		if ( ! envision_dhl_gb_outward_valid( $outward ) ) {
			return '';                                // a shape that is not a real UK outward code (Q1, AI1, LS1Z ...)
		}
		if ( 'PO' === $p['area'] && $p['num'] >= 30 && $p['num'] <= 41 && '' === $p['suffix'] ) {
			return '';                                // Isle of Wight
		}
		if ( 'TR' === $p['area'] && $p['num'] >= 21 && $p['num'] <= 25 && '' === $p['suffix'] ) {
			return '';                                // Isles of Scilly
		}
		return 'GB:' . $outward . $p['inward'];
	}
	// Dutch postcode: 1000-9999, letters from A-E G H J-N P R-T V-X Z only (no F I O Q U Y), never SA, SD or SS.
	return 1 === preg_match( '/^([1-9]\d{3})\s?(?!SA|SD|SS)([A-EGHJ-NPR-TV-XZ]{2})$/', $text, $m ) ? $country . ':' . $m[1] . $m[2] : '';
}

const ENVISION_DHL_VERDICT_PREFIX = 'envision_dhl_pc_';
const ENVISION_DHL_ORDINARY_TOLERANCE = 1.00;   // GBP: ordinary postcodes differ from the London reference by pennies (11.95 vs 11.80 measured); DHL's remote-area charge is many pounds (39.60 vs 11.80)

function envision_dhl_verdict_key( $country, $postcode ) {
	$norm = envision_dhl_postcode_norm( $country, $postcode );
	return '' === $norm ? '' : ENVISION_DHL_VERDICT_PREFIX . md5( $norm );
}

/** Stored value "O:<unix time>" (ordinary) or "R:<unix time>" (remote), so expired rows can be removed with one query. */
function envision_dhl_verdict_read( $key ) {
	$raw = '' === $key ? '' : get_option( $key, '' );
	if ( ! is_string( $raw ) || 1 !== preg_match( '/^([OR]):(\d{1,12})$/', $raw, $m ) ) {
		return null;
	}
	$at = (int) $m[2];
	if ( $at < time() - ENVISION_DHL_VERDICT_SECONDS || $at > time() ) {
		return null;                                  // expired, or dated in the future: no evidence
	}
	return array( 'ordinary' => 'O' === $m[1], 'at' => $at );
}

/**
 * Called after DHL really priced the postcode AND the reference postcode for the same basket. What is stored is DHL's own classification of
 * the postcode, never this basket's supplement (which also depends on how much delivery the basket has in its price).
 */
function envision_dhl_verdict_remember( $country, $postcode, $actual_total, $reference_total ) {
	$key = envision_dhl_verdict_key( $country, $postcode );
	if ( '' === $key ) {
		return;
	}
	$ordinary = $actual_total <= $reference_total + ENVISION_DHL_ORDINARY_TOLERANCE;
	$old = envision_dhl_verdict_read( $key );
	if ( null !== $old && $old['ordinary'] === $ordinary && $old['at'] > time() - 86400 ) {
		return;                                       // unchanged and under a day old: no write on every quote
	}
	update_option( $key, ( $ordinary ? 'O:' : 'R:' ) . time(), false );
	if ( 1 === mt_rand( 1, 100 ) ) {
		envision_dhl_verdict_prune();
	}
}

/** Removes verdicts older than the maximum age so the options table stays bounded. */
function envision_dhl_verdict_prune() {
	global $wpdb;
	if ( ! isset( $wpdb ) || ! is_object( $wpdb ) || ! method_exists( $wpdb, 'query' ) ) {
		return;
	}
	$wpdb->query( $wpdb->prepare(
		"DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND CAST(SUBSTRING_INDEX(option_value, ':', -1) AS UNSIGNED) < %d",
		$wpdb->esc_like( ENVISION_DHL_VERDICT_PREFIX ) . '%',
		time() - ENVISION_DHL_VERDICT_SECONDS
	) ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery
}

function envision_dhl_verdict_ordinary( $country, $postcode ) {
	$v = envision_dhl_verdict_read( envision_dhl_verdict_key( $country, $postcode ) );
	return null !== $v && true === $v['ordinary'];
}

/** One log line per area per request; the outward code (GB) or four digits (NL) only, never the full postcode. */
function envision_dhl_log_outage( $country, $postcode, $outcome ) {
	static $seen = array();
	$text = strtoupper( trim( (string) $postcode ) );
	$p = 'GB' === $country ? envision_dhl_gb_parts( $text ) : null;
	if ( null !== $p ) {
		$area = $p['area'] . $p['raw_num'] . $p['suffix'];
	} else {
		$area = 1 === preg_match( '/^(\d{4})\s?[A-Z]{2}$/', $text, $m ) && 'GB' !== $country ? $m[1] : 'area?';
	}
	$line = 'DHL quote unavailable after retry: ' . $country . ' ' . $area . ' -> ' . $outcome;
	if ( isset( $seen[ $line ] ) ) {
		return;
	}
	$seen[ $line ] = true;
	if ( function_exists( 'wc_get_logger' ) ) {
		wc_get_logger()->warning( $line, array( 'source' => 'envision-dhl' ) );
	} else {
		error_log( '[envision-dhl] ' . $line );   // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
}

/** The supplement when the actual or reference quote is missing: 0.0 only for a postcode with a durable ordinary carrier verdict during an outage, else null (by quote, never free). */
function envision_dhl_unpriced_supplement( $country, $postcode ) {
	if ( empty( $GLOBALS['envision_dhl_last_outage'] ) ) {
		return null;                                  // the engine answered and has no price for this address (Northern Ireland, ...): by quote (R21)
	}
	if ( envision_dhl_verdict_ordinary( $country, $postcode ) ) {
		envision_dhl_log_outage( $country, $postcode, 'delivery kept free on a durable ordinary carrier verdict for this postcode' );
		return 0.0;
	}
	$GLOBALS['envision_dhl_unavailable'] = true;     // by_quote_html explains it and gives the phone number
	envision_dhl_log_outage( $country, $postcode, 'checkout closed for this basket, no ordinary carrier verdict, by quote' );
	return null;
}

/**
 * DHL Express 12:00 as a paid upgrade (founder ruling 2 Dec 2026, B9): the delivery in the price is Economy Select; a buyer who wants
 * delivery by 12:00 pays the live Express 12:00 price less the live default price for the same basket and postcode. Offered only
 * for a GB basket, never inside an add to cart, never unless both quotes exist and the answer really is Express 12:00 (an engine
 * that ignores the service would answer Economy: then no upgrade is shown). DARK until wp-config defines ENVISION_DHL_EXPRESS_UPGRADE.
 */
const ENVISION_EXPRESS_RATE_ID = 'envision_dhl:express1200';
const ENVISION_EXPRESS_MIN_GBP = 0.50;

function envision_dhl_express_rate( $package ) {
	if ( ! defined( 'ENVISION_DHL_EXPRESS_UPGRADE' ) || ! ENVISION_DHL_EXPRESS_UPGRADE || ! empty( $GLOBALS['envision_dhl_in_add'] ) ) {
		return null;
	}
	if ( 'GB' !== strtoupper( (string) ( $package['destination']['country'] ?? '' ) ) || '' === trim( (string) ( $package['destination']['postcode'] ?? '' ) ) ) {
		return null;
	}
	$express = envision_dhl_quote( $package, 'express1200' );
	$base = envision_dhl_quote( $package );
	if ( ! is_array( $express ) || ! is_array( $base ) || ! is_numeric( $express['total'] ?? null ) || ! is_numeric( $base['total'] ?? null ) ) {
		return null;
	}
	if ( ! preg_match( '/EXPRESS\s+12[:.]?00/i', (string) ( $express['service'] ?? '' ) ) ) {
		return null;
	}
	$extra = round( (float) $express['total'] - (float) $base['total'], 2 );
	if ( $extra < ENVISION_EXPRESS_MIN_GBP ) {
		return null;
	}
	$exempt = function_exists( 'WC' ) && WC()->customer && WC()->customer->is_vat_exempt();
	$taxes = ( ! $exempt && function_exists( 'wc_tax_enabled' ) && wc_tax_enabled() && class_exists( 'WC_Tax' ) )
		? WC_Tax::calc_shipping_tax( $extra, WC_Tax::get_shipping_tax_rates() ) : array();
	$rate = new WC_Shipping_Rate( ENVISION_EXPRESS_RATE_ID, __( 'DHL Express 12:00 upgrade (delivered by 12:00)', 'theme2exsel' ), $extra, $taxes, ENVISION_DHL_METHOD, 'express1200' );
	$rate->add_meta_data( 'service', 'express1200' );
	return $rate;
}

/** The one delivery rate for a basket with delivery in its prices: free, or the remote-postcode supplement (VAT as any shipping). */
function envision_dhl_included_rate( $package ) {
	$supplement = envision_dhl_remote_surcharge( $package );
	if ( null === $supplement ) {
		return null;
	}
	if ( $supplement <= 0 ) {
		return envision_dhl_free_rate();
	}
	$exempt = function_exists( 'WC' ) && WC()->customer && WC()->customer->is_vat_exempt();
	$taxes = ( ! $exempt && function_exists( 'wc_tax_enabled' ) && wc_tax_enabled() && class_exists( 'WC_Tax' ) )
		? WC_Tax::calc_shipping_tax( $supplement, WC_Tax::get_shipping_tax_rates() ) : array();
	$rate = new WC_Shipping_Rate( ENVISION_FREE_RATE_ID, __( 'DHL delivery: remote postcode supplement', 'theme2exsel' ), $supplement, $taxes, ENVISION_DHL_METHOD, 'included' );
	$rate->add_meta_data( 'shipping_included', 'partial' );
	return $rate;
}

/**
 * Founder 2026-11-24 (DMCC: no charge the buyer was not told about): under the delivery line of the classic basket and checkout,
 * a basket with delivery in its prices says that UK mainland delivery is included and a remote UK postcode may pay a DHL supplement,
 * shown there before payment. Nothing for a basket that is priced by quote.
 */
const ENVISION_REMOTE_NOTE = 'UK mainland delivery is included in the prices. A remote UK postcode (for example the Highlands and islands) may pay a DHL delivery supplement, shown here before you pay.';

function envision_dhl_remote_note_row() {
	if ( ! function_exists( 'WC' ) || ! WC()->cart || WC()->cart->is_empty() || ! envision_dhl_shipping_included( array() ) ) {
		return;
	}
	echo '<tr class="envision-remote-note"><td colspan="2"><small>' . esc_html__( ENVISION_REMOTE_NOTE, 'theme2exsel' ) . '</small></td></tr>';
}
add_action( 'woocommerce_cart_totals_after_shipping', 'envision_dhl_remote_note_row' );
add_action( 'woocommerce_review_order_after_shipping', 'envision_dhl_remote_note_row' );

/**
 * The UPI product_key the M0c daily re-stamp keeps on this exact product (internal meta upi_product_key), or null.
 * A variation reads only its own meta: a parent's key is never borrowed, and nothing is parsed from exsel_universal_id
 * (UPI contract 4.8). The key goes only into the signed body for our private sheet endpoint, which drops it before DHL;
 * it is never rendered, put in a URL or a rate, or sent to a third party (contract 4.10). No resolve happens here.
 */
function envision_dhl_upi_key( $product ) {
	$key = trim( (string) $product->get_meta( 'upi_product_key', true ) );
	return ( ctype_digit( $key ) && '' !== ltrim( $key, '0' ) ) ? $key : null;   // a positive integer key only
}

/**
 * Insurance (founder ruling 2 Dec 2026, B9): DHL's own shipment insurance is added to the quote when the goods value of the
 * basket is above a threshold, so the delivery in the price covers what DHL charges. DARK until wp-config defines
 * ENVISION_DHL_INSURE_ABOVE_GBP (a number of pounds); the pricing session re-prices the catalogue only after the controller's gate.
 * The same threshold decides the "insured: yes/no" line the person booking the shipment sees on the order.
 */
function envision_dhl_insure_threshold() {
	if ( defined( 'ENVISION_DHL_INSURE_ABOVE_GBP' ) ) {
		return is_numeric( ENVISION_DHL_INSURE_ABOVE_GBP ) ? (float) ENVISION_DHL_INSURE_ABOVE_GBP : null;   // the constant wins; a non-number turns insurance off
	}
	$option = get_option( 'envision_dhl_insure_above_gbp', '' );                                            // wp option: changeable without code or a deploy
	return ( is_numeric( $option ) && (float) $option > 0 ) ? (float) $option : null;
}

function envision_dhl_insured_goods_value( $value ) {
	$threshold = envision_dhl_insure_threshold();
	return null !== $threshold && (float) $value > $threshold;
}

function envision_dhl_lines_value( $lines ) {
	$sum = 0.0;
	foreach ( (array) $lines as $line ) {
		$sum += (float) ( $line['value'] ?? 0 ) * (int) ( $line['qty'] ?? 0 );
	}
	return round( $sum, 2 );
}

/**
 * Quote for a package: array( total, service ), or null, which every caller treats as "by quote".
 * $service '' = the engine's default (the cheapest product, Economy Select on the UK lane); 'express1200' asks for DHL Express 12:00.
 */
function envision_dhl_quote( $package, $service = '' ) {
	$GLOBALS['envision_dhl_last_outage'] = false;      // set below only when this very call ended in a temporary DHL failure (SH-2)
	$country = (string) ( $package['destination']['country'] ?? '' );
	$lines = envision_dhl_lines( $package );
	if ( ! envision_dhl_configured() || ! $lines || '' === $country || envision_dhl_is_bfpo( $country, (string) ( $package['destination']['postcode'] ?? '' ) ) ) {
		return null;
	}
	$request = array( 'country' => $country, 'postcode' => (string) ( $package['destination']['postcode'] ?? '' ), 'lines' => $lines );
	if ( '' !== $service ) {
		$request['service'] = $service;
	}
	if ( envision_dhl_insured_goods_value( envision_dhl_lines_value( $lines ) ) ) {
		$request['insured'] = true;
	}
	$key = 'envision_dhl_' . md5( wp_json_encode( $request ) );
	$cached = get_transient( $key );
	if ( is_array( $cached ) ) {
		$GLOBALS['envision_dhl_last_outage'] = empty( $cached['quote'] ) && ( $cached['outage'] ?? true );   // an entry cached before the outage flag existed is treated as temporary, never as a definitive no-price
		return $cached['quote'] ?? null;
	}
	if ( ! envision_dhl_cli_budget_ok() ) {
		return null;                                  // bulk budget spent for today: by-quote, and not cached as a failure
	}
	list( $quote, $retryable ) = envision_dhl_fetch_quote( $request );
	if ( null === $quote && $retryable && ! ( defined( 'WP_CLI' ) && WP_CLI ) ) {
		list( $quote, $retryable ) = envision_dhl_fetch_quote( $request );   // SH-2: one retry for a timeout, a rate limit or an unusable answer (never for bulk jobs)
	}
	$outage = null === $quote && $retryable;
	set_transient( $key, array( 'quote' => $quote, 'outage' => $outage ), $quote ? ENVISION_DHL_CACHE_SECONDS : ENVISION_DHL_FAIL_CACHE_SECONDS );
	$GLOBALS['envision_dhl_last_outage'] = $outage;
	return $quote;
}

/**
 * One call to the quote engine. Returns array( quote|null, retryable ): retryable is true when the failure may be temporary (transport
 * error, timeout, HTTP 408/429/5xx, or a 200 that is not a well-formed engine answer) and false when the engine definitively has no price
 * for the address ({"ok":false}, other 4xx, a redirect to an unusable host).
 */
function envision_dhl_fetch_quote( $request ) {
	$body = wp_json_encode( array_merge( $request, array( 'nonce' => wp_generate_uuid4() ) ) );
	$response = envision_dhl_post( wp_json_encode( array( 'signature' => envision_dhl_signature( ENVISION_DHL_SECRET, time(), $body ), 'body' => $body ) ) );
	if ( is_wp_error( $response ) ) {
		$code = ( is_object( $response ) && method_exists( $response, 'get_error_code' ) ) ? $response->get_error_code() : '';
		return array( null, 'envision_dhl_redirect' !== $code );
	}
	$status = (int) wp_remote_retrieve_response_code( $response );
	$raw = wp_remote_retrieve_body( $response );
	$quote = envision_dhl_parse_answer( $status, $raw );
	if ( null !== $quote ) {
		return array( $quote, false );
	}
	if ( 0 === $status || 408 === $status || 429 === $status || $status >= 500 ) {
		return array( null, true );
	}
	if ( 200 === $status ) {
		$data = json_decode( (string) $raw, true );
		return array( null, ! ( is_array( $data ) && false === ( $data['ok'] ?? null ) ) );
	}
	return array( null, false );
}

add_action( 'woocommerce_shipping_init', 'envision_dhl_register_class' );
function envision_dhl_register_class() {
	if ( class_exists( 'Envision_DHL_Shipping_Method' ) || ! class_exists( 'WC_Shipping_Method' ) ) {
		return;
	}
	class Envision_DHL_Shipping_Method extends WC_Shipping_Method {
		public function __construct( $instance_id = 0 ) {
			parent::__construct( $instance_id );
			$this->id = ENVISION_DHL_METHOD;
			$this->method_title = 'Envision DHL';
			$this->method_description = 'Live DHL price from the private sheet engine. Shows by-quote on any failure.';
			$this->supports = array( 'shipping-zones', 'instance-settings' );
			$this->instance_form_fields = array();
			$this->title = 'DHL Express';
			$this->enabled = 'yes';
		}

		public function calculate_shipping( $package = array() ) {
			if ( envision_dhl_shipping_included( $package ) ) {
				return;                                    // the included rate (free or remote supplement) comes from envision_dhl_filter_rates
			}
			$quote = envision_dhl_quote( $package );
			if ( $quote ) {
				$this->add_rate( array(
					'id' => $this->get_rate_id(),
					'label' => $quote['service'] ?: $this->title,
					'cost' => $quote['total'],
					'package' => $package,
				) );
			} elseif ( ! empty( $GLOBALS['envision_dhl_last_outage'] ) ) {
				$GLOBALS['envision_dhl_unavailable'] = true;   // SH-2: the notice names the phone number instead of a bare "by quote"
				envision_dhl_log_outage( strtoupper( (string) ( $package['destination']['country'] ?? '' ) ), (string) ( $package['destination']['postcode'] ?? '' ), 'no rate offered, by quote' );
			}
		}
	}
}

add_filter( 'woocommerce_shipping_methods', 'envision_dhl_add_method' );
function envision_dhl_add_method( $methods ) {
	$methods[ ENVISION_DHL_METHOD ] = 'Envision_DHL_Shipping_Method';
	return $methods;
}

/**
 * Never a zero price, whichever method offered it. When DHL priced the package, DHL is the only rate shown. When it did not
 * (engine not configured, no price for that address, or a failed quote), the zone's own flat rates above zero stay, so an NL
 * buyer still sees the Standard parcel rate. A zone with no such rate, like the UK, shows by-quote.
 */
add_filter( 'woocommerce_package_rates', 'envision_dhl_filter_rates', 100, 2 );
function envision_dhl_filter_rates( $rates, $package ) {
	if ( envision_dhl_nl_guest_by_quote( $package ) ) {
		return array();                                                                         // NL guest basket: "we confirm your order by quote" (R21b)
	}
	if ( envision_dhl_shipping_included( $package ) ) {
		$rate = envision_dhl_included_rate( $package );
		if ( null === $rate ) {
			return array();                                                                     // DHL cannot price this address: "Delivery by quote", never free (R21)
		}
		$included = array( ENVISION_FREE_RATE_ID => $rate );                                    // shipping is in the price: the default rate, every zone
		$express = envision_dhl_express_rate( $package );
		if ( $express ) {
			$included[ ENVISION_EXPRESS_RATE_ID ] = $express;                               // the buyer may pay for DHL Express 12:00 on top
		}
		return $included;
	}
	$dhl_priced = false;
	foreach ( (array) $rates as $rate ) {
		if ( ENVISION_DHL_METHOD === $rate->get_method_id() && (float) $rate->get_cost() > 0 ) {
			$dhl_priced = true;
			break;
		}
	}
	$out = array();
	foreach ( (array) $rates as $key => $rate ) {
		if ( (float) $rate->get_cost() <= 0 ) {
			continue;
		}
		if ( $dhl_priced && ENVISION_DHL_METHOD !== $rate->get_method_id() ) {
			continue;
		}
		$out[ $key ] = $rate;
	}
	if ( $dhl_priced ) {
		$express = envision_dhl_express_rate( $package );
		if ( $express ) {
			$out[ ENVISION_EXPRESS_RATE_ID ] = $express;
		}
	}
	return $out;
}

/**
 * The enquiry form with the basket in it (R21): the form takes one product id and a message draft, so the first line is the product and
 * the message lists every line (quantity x name, part number) and the delivery country. No postcode, name or email goes into the link.
 */
function envision_dhl_basket_enquiry_url() {
	if ( ! function_exists( 'envision_enquiry_url' ) ) {
		return home_url( '/contact-us/' );
	}
	$cart = ( function_exists( 'WC' ) && WC()->cart ) ? WC()->cart->get_cart() : array();
	$first = null;
	$rows = array();
	foreach ( $cart as $line ) {
		$product = $line['data'] ?? null;
		if ( ! $product instanceof WC_Product ) {
			continue;
		}
		$first = $first ? $first : $product;
		$name = function_exists( 'theme2exsel_product_title' ) ? (string) theme2exsel_product_title( $product ) : (string) $product->get_name();
		$sku = (string) $product->get_sku();
		$rows[] = (int) ( $line['quantity'] ?? 0 ) . ' x ' . wp_strip_all_tags( $name ) . ( '' !== $sku ? ' (' . $sku . ')' : '' );
	}
	$url = envision_enquiry_url( $first );
	if ( ! $rows ) {
		return $url;
	}
	$country = function_exists( 'WC' ) && WC()->customer ? (string) WC()->customer->get_shipping_country() : '';
	$message = "Delivered price for this basket:\n" . implode( "\n", $rows ) . ( '' !== $country ? "\nDeliver to country: " . $country : '' );
	return add_query_arg( 'message', mb_substr( $message, 0, 1500 ), $url );
}

/**
 * Online checkout for delivery to the Netherlands is for trade accounts only until the founder's accountant has confirmed the Dutch VAT
 * rows and iDEAL (GBP store, EUR-only method) is settled (Master Controller ruling 2 Dec 2026): a guest basket whose delivery country is
 * NL gets no rate and the cart says "For delivery to the Netherlands we confirm your order by quote". A logged-in trade account, the WP-CLI
 * pricing jobs and every non-NL basket are unchanged. DARK until the option envision_nl_guest_by_quote is 'yes'; set it to 'no' (or delete
 * it) to give NL guests the normal rates again.
 */
function envision_dhl_nl_guest_by_quote( $package ) {
	if ( 'yes' !== get_option( 'envision_nl_guest_by_quote', 'no' ) || ( defined( 'WP_CLI' ) && WP_CLI ) ) {
		return false;
	}
	if ( 'NL' !== strtoupper( (string) ( $package['destination']['country'] ?? '' ) ) ) {
		return false;
	}
	return ! ( function_exists( 'is_user_logged_in' ) && is_user_logged_in() );
}

/**
 * WooCommerce caches the rates of a package under a hash of the package. Put the guest/NL verdict into the package so a guest who logs in
 * (or the option being switched) gets a fresh calculation, not the cached empty rate list (Codex R1 P2).
 */
add_filter( 'woocommerce_cart_shipping_packages', static function ( $packages ) {
	foreach ( (array) $packages as $i => $package ) {
		$packages[ $i ]['envision_nl_guest_by_quote'] = envision_dhl_nl_guest_by_quote( (array) $package ) ? 1 : 0;
	}
	return $packages;
}, 20 );

function envision_dhl_by_quote_html() {
	$country = ( function_exists( 'WC' ) && WC()->customer ) ? strtoupper( (string) WC()->customer->get_shipping_country() ) : '';
	if ( 'NL' === $country && envision_dhl_nl_guest_by_quote( array( 'destination' => array( 'country' => 'NL' ) ) ) ) {
		return '<p class="envision-by-quote">' . esc_html__( 'For delivery to the Netherlands we confirm your order by quote.', 'theme2exsel' ) . ' <a href="' . esc_url( envision_dhl_basket_enquiry_url() ) . '">' . esc_html__( 'Send us your basket for a delivered price', 'theme2exsel' ) . '</a></p>';
	}
	$call = ' ' . esc_html__( 'Or call', 'theme2exsel' ) . ' <a href="tel:+442046467221">' . esc_html( ENVISION_DHL_HELP_PHONE ) . '</a>.';
	if ( ! empty( $GLOBALS['envision_dhl_unavailable'] ) ) {
		// SH-2: the delivery price could not be confirmed just now; the basket stays closed, and says why and how to order.
		return '<p class="envision-by-quote">' . esc_html__( 'Delivery by quote. We could not confirm the delivery price for your postcode just now, so this basket cannot be paid for online yet.', 'theme2exsel' ) . ' <a href="' . esc_url( envision_dhl_basket_enquiry_url() ) . '">' . esc_html__( 'Send us your basket for a delivered price', 'theme2exsel' ) . '</a>.' . $call . '</p>';
	}
	return '<p class="envision-by-quote">' . esc_html__( 'Delivery by quote.', 'theme2exsel' ) . ' <a href="' . esc_url( envision_dhl_basket_enquiry_url() ) . '">' . esc_html__( 'Send us your basket for a delivered price', 'theme2exsel' ) . '</a>.' . $call . '</p>';
}
add_filter( 'woocommerce_no_shipping_available_html', 'envision_dhl_by_quote_html' );
add_filter( 'woocommerce_cart_no_shipping_available_html', 'envision_dhl_by_quote_html' );

/**
 * The booking instruction travels with the order (founder ruling 2 Dec 2026, B9): whoever books the DHL shipment books the service
 * the buyer paid for, insured or not. Order meta _envision_dhl_service ('economy' | 'express1200'), _envision_dhl_insured
 * ('yes' | 'no') and _envision_dhl_insured_value, plus one visible line on the order screen and in the new-order email to the shop:
 * "Book: DHL Economy Select, insured: no". Stamped only on orders that chose the DHL method; the insured rule is the quote's rule.
 */
const ENVISION_SERVICE_LABELS = array( 'economy' => 'DHL Economy Select', 'express1200' => 'DHL Express 12:00' );

add_action( 'woocommerce_checkout_create_order', 'envision_dhl_stamp_order', 20, 2 );
function envision_dhl_stamp_order( $order, $data = array() ) {
	if ( ! $order instanceof WC_Order ) {
		return;
	}
	$chosen = null;
	foreach ( $order->get_shipping_methods() as $item ) {
		if ( ENVISION_DHL_METHOD === $item->get_method_id() ) {
			$chosen = $item;
			break;
		}
	}
	if ( null === $chosen ) {
		return;
	}
	$service = ( 'express1200' === (string) $chosen->get_meta( 'service' ) || 'express1200' === (string) $chosen->get_instance_id() ) ? 'express1200' : 'economy';
	$value = envision_dhl_order_goods_value( $order );
	$order->update_meta_data( '_envision_dhl_service', $service );
	$order->update_meta_data( '_envision_dhl_insured', envision_dhl_insured_goods_value( $value ) ? 'yes' : 'no' );
	$order->update_meta_data( '_envision_dhl_insured_value', $value );
}

/**
 * SH-6: the goods value the booking instruction carries is the one the quote used: each product's price (the same get_price( 'edit' ) read
 * as envision_dhl_lines()) times quantity, summed by envision_dhl_lines_value(), not the order subtotal, which a coupon, a fee or a price
 * transformation can move. Only if an item has no product any more does it fall back to the subtotal.
 */
function envision_dhl_order_goods_value( $order ) {
	$lines = array();
	foreach ( $order->get_items() as $item ) {
		$product = is_object( $item ) && method_exists( $item, 'get_product' ) ? $item->get_product() : null;
		if ( ! $product instanceof WC_Product ) {
			return round( (float) $order->get_subtotal(), 2 );
		}
		$lines[] = array( 'value' => round( (float) $product->get_price( 'edit' ), 2 ), 'qty' => (int) $item->get_quantity() );
	}
	return $lines ? envision_dhl_lines_value( $lines ) : round( (float) $order->get_subtotal(), 2 );
}

function envision_dhl_book_line( $order ) {
	$service = (string) $order->get_meta( '_envision_dhl_service' );
	if ( ! isset( ENVISION_SERVICE_LABELS[ $service ] ) ) {
		return '';
	}
	return 'Book: ' . ENVISION_SERVICE_LABELS[ $service ] . ', insured: ' . ( 'yes' === $order->get_meta( '_envision_dhl_insured' ) ? 'yes' : 'no' );
}

add_action( 'woocommerce_admin_order_data_after_shipping_address', 'envision_dhl_admin_book_line' );
function envision_dhl_admin_book_line( $order ) {
	$line = $order instanceof WC_Order ? envision_dhl_book_line( $order ) : '';
	if ( '' !== $line ) {
		echo '<p class="envision-book-line"><strong>' . esc_html( $line ) . '</strong></p>';
	}
}

add_action( 'woocommerce_email_order_meta', 'envision_dhl_email_book_line', 5, 3 );
function envision_dhl_email_book_line( $order, $sent_to_admin = false, $plain_text = false ) {
	$line = ( $sent_to_admin && $order instanceof WC_Order ) ? envision_dhl_book_line( $order ) : '';
	if ( '' === $line ) {
		return;
	}
	echo $plain_text ? "\n" . esc_html( $line ) . "\n" : '<p><strong>' . esc_html( $line ) . '</strong></p>';   // phpcs:ignore WordPress.Security.EscapeOutput
}
