<?php
/**
 * Plugin Name: Envision OpenAI Ads Pixel
 * Description: OpenAI Ads pixel setup script (pixel 6Uv3q2cFLRe3YALM1i7shf), placed as given by the founder 2026-11-24,
 *   once per front-end page at the top of wp_head (priority 0, before the Meta pixel). It is always printed parked as
 *   text/plain and started only after marketing consent, like the Meta pixel. Fail-closed (ruling R2, 2026-12-02): when the
 *   Exsel Consent function is missing or throws, nothing is printed at all, so nothing can load or fire without opt-in.
 *   debug was true as supplied by OpenAI's setup screen; switched off 2026-12-02 (board S2, controller order).
 *   Also fires order_created on the thank-you page (2026-11-24). Remove this file to uninstall.
 *   page_viewed (2026-11-29): the SDK sends no page view by itself (init sends only diagnostics), so each page measures
 *   page_viewed right after init, inside the same consent-gated script. Minimal valid data is {"type":"contents"}.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_OPENAI_PIXEL_ID    = '6Uv3q2cFLRe3YALM1i7shf';
const ENVISION_OPENAI_PIXEL_DEBUG = false;
/** JSON printed inside a script element: < > & ' " hex-escaped, so order data cannot end or re-open the element. */
const ENVISION_OPENAI_PIXEL_JSON = JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT;

if ( ! function_exists( 'envision_store_host' ) ) {
	/**
	 * This store's host, or '' when the request is served on a different one: a copied database keeps the main site's home URL.
	 */
	function envision_store_host(): string {
		$home   = strtolower( (string) wp_parse_url( home_url(), PHP_URL_HOST ) );
		$served = rtrim( strtolower( preg_replace( '/:[0-9]+$/', '', (string) ( $_SERVER['HTTP_HOST'] ?? '' ) ) ), '.' );
		if ( '' !== $served && preg_replace( '/^www[.]/', '', $served ) !== preg_replace( '/^www[.]/', '', $home ) ) {
			return '';
		}
		return ( '' === $served && ! empty( $_SERVER['REMOTE_ADDR'] ) ) ? '' : $home; // web requests without Host fail closed; system cron trusts home
	}
}

if ( ! function_exists( 'envision_store_value' ) ) {
	/**
	 * A tracking option as it applies to this store: only envision-connect.com has tracking. Every other host gets '' whatever
	 * is stored (MC ruling on PR 1002, fail closed); a clone's own tags are a later change, when its marketing starts.
	 * The same function is in the Google tag, Meta pixel and OpenAI pixel plugins, which deploy separately.
	 */
	function envision_store_value( string $option ): string {
		if ( ! in_array( envision_store_host(), array( 'envision-connect.com', 'www.envision-connect.com' ), true ) ) {
			return '';
		}
		return trim( (string) get_option( $option, '' ) );
	}
}

/**
 * The pixel id for this store: the option envision_openai_pixel_id, else the built-in id on envision-connect.com only.
 * Any other host gets '', whatever is stored, and nothing is printed.
 */
function envision_openai_pixel_id() {
	$id = envision_store_value( 'envision_openai_pixel_id' );
	if ( preg_match( '/^[A-Za-z0-9]{10,40}$/', $id ) ) {
		return $id;
	}
	$host = envision_store_host();
	return in_array( $host, array( 'envision-connect.com', 'www.envision-connect.com' ), true ) ? ENVISION_OPENAI_PIXEL_ID : '';
}

/**
 * Ruling R2 (fail-closed): the pixel may be printed only when the consent gate works. A missing or erroring
 * exsel_consent_allows() means "no". The answer is never used to decide per visitor (pages are cached); the visitor's choice
 * is applied in the browser by the parked script. This only proves the gate is installed and callable.
 */
function envision_openai_pixel_gate_ready() {
	if ( ! function_exists( 'exsel_consent_allows' ) ) {
		return false;
	}
	try {
		exsel_consent_allows( 'marketing' );
	} catch ( \Throwable $e ) {
		return false;
	}
	return true;
}

/** The opening tag of every script this plugin prints: parked behind marketing consent, or '' when the gate is not ready or this store has no pixel id. */
function envision_openai_pixel_script_open() {
	return envision_openai_pixel_gate_ready() && '' !== envision_openai_pixel_id() ? '<script type="text/plain" data-xs-consent="marketing">' : '';
}

/* Tell Exsel Consent this pixel needs the marketing category, so the banner is offered whenever the pixel can print (like the Google tag). */
add_filter(
	'exsel_consent_categories_in_use',
	static function ( $used ) {
		$used = (array) $used;
		if ( '' !== envision_openai_pixel_script_open() ) {
			$used['marketing'] = true;
		}
		return $used;
	}
);

add_action(
	'wp_head',
	static function () {
		if ( is_admin() || wp_doing_ajax() || wp_doing_cron() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) ) {
			return;
		}
		$open = envision_openai_pixel_script_open();
		if ( '' === $open ) {
			return;
		}
		$init = wp_json_encode(
			array(
				'pixelId' => envision_openai_pixel_id(),
				'debug'   => ENVISION_OPENAI_PIXEL_DEBUG,
			),
			ENVISION_OPENAI_PIXEL_JSON
		);
		echo "<!-- OpenAI Ads Pixel -->\n" . $open // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed markup
			. '!function(w,d,s,u){if(w.oaiq)return;var q=function(){q.q.push(arguments)};q.q=[];w.oaiq=q;var j=d.createElement(s);'
			. 'j.async=1;j.src=u;var f=d.getElementsByTagName(s)[0];f.parentNode.insertBefore(j,f);}'
			. '(window,document,"script","https://bzrcdn.openai.com/sdk/oaiq.min.js");'
			. 'oaiq("init",' . $init . ');' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- hex-escaped JSON
			. 'oaiq("measure","page_viewed",{"type":"contents"});'
			. "</script>\n<!-- End OpenAI Ads Pixel -->\n";
	},
	0
);

/** Money as an integer in the currency's minor unit, as the OpenAI pixel requires (EUR 25.99 -> 2599). */
function envision_openai_pixel_minor( $amount, $currency ) {
	$zero_decimal = array( 'BIF', 'CLP', 'DJF', 'GNF', 'ISK', 'JPY', 'KMF', 'KRW', 'PYG', 'RWF', 'UGX', 'VND', 'VUV', 'XAF', 'XOF', 'XPF' );
	$factor       = in_array( strtoupper( (string) $currency ), $zero_decimal, true ) ? 1 : 100;
	return (int) round( (float) $amount * $factor );
}

/*
 * order_created (founder 2026-11-24, OpenAI "Conversion event code"): on the order's thank-you page, with the order's own
 * total and lines, only for the buyer holding the order key. Counts paid, processing, completed and on-hold (bank transfer)
 * orders, like the Meta Purchase event. event_id is the order number, so a reload is de-duplicated by OpenAI (and matches a
 * future Conversions API send). Amount = order total incl. VAT and delivery; each line = unit price incl. VAT.
 */
function envision_openai_pixel_order_event() {
	if ( ! function_exists( 'is_wc_endpoint_url' ) || ! is_wc_endpoint_url( 'order-received' ) ) {
		return null;
	}
	$order_id = absint( get_query_var( 'order-received' ) );
	$order    = $order_id ? wc_get_order( $order_id ) : null;
	$key      = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
	if ( ! $order || '' === $key || ! hash_equals( (string) $order->get_order_key(), $key )
		|| ! $order->has_status( array( 'processing', 'completed', 'on-hold' ) ) ) {
		return null;
	}
	$currency = (string) $order->get_currency();
	$contents = array();
	foreach ( $order->get_items() as $item ) {
		$product = $item->get_product();
		$qty     = max( 1, (int) $item->get_quantity() );
		$sku     = $product instanceof WC_Product ? (string) $product->get_sku() : '';
		$line    = array(
			'id'           => '' !== $sku ? $sku : (string) ( $product instanceof WC_Product ? $product->get_id() : $item->get_product_id() ),
			'name'         => html_entity_decode( (string) $item->get_name(), ENT_QUOTES, 'UTF-8' ),
			'content_type' => 'product',
			'quantity'     => $qty,
			'amount'       => envision_openai_pixel_minor( ( (float) $item->get_total() + (float) $item->get_total_tax() ) / $qty, $currency ),
		);
		$contents[] = $line;
	}
	return array(
		'data'     => array(
			'type'     => 'contents',
			'amount'   => envision_openai_pixel_minor( $order->get_total(), $currency ),
			'currency' => $currency,
			'contents' => $contents,
		),
		'event_id' => 'order-' . $order->get_id(),
	);
}

add_action(
	'wp_head',
	static function () {
		if ( is_admin() ) {
			return;
		}
		$event = envision_openai_pixel_order_event();
		if ( ! $event ) {
			return;
		}
		$open = envision_openai_pixel_script_open();
		if ( '' === $open ) {
			return;
		}
		echo $open // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed markup
			. 'if(typeof oaiq==="function"){oaiq("measure","order_created",' . wp_json_encode( $event['data'], ENVISION_OPENAI_PIXEL_JSON ) // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- hex-escaped JSON
			. ',{event_id:' . wp_json_encode( $event['event_id'], ENVISION_OPENAI_PIXEL_JSON ) . '});}' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_json_encode
			. "</script>\n";
	},
	2
);

/*
 * lead_created (board S2, 2026-12-02): on the confirmation page of a trade enquiry (/trade-enquiry/?enquiry_status=sent&enquiry_id=ENQ-...),
 * only for an ENQ id that is on the store's enquiry record, was mailed to sales and is under a day old, so a made-up or old URL
 * fires nothing. event_id is "enquiry-<ENQ id>": the same id the visitor sees and the CRM row carries, and OpenAI de-duplicates on
 * it. The script runs only after marketing consent (parked), and a sessionStorage key keeps a reload from sending it twice.
 * No personal data is sent: the data is {"type":"contents"} like page_viewed.
 */
function envision_openai_pixel_lead_event() {
	if ( ! function_exists( 'is_page' ) || ! is_page( array( 'trade-enquiry', 'contact-us' ) ) ) {
		return null;
	}
	$status = isset( $_GET['enquiry_status'] ) && is_string( $_GET['enquiry_status'] ) ? sanitize_text_field( wp_unslash( $_GET['enquiry_status'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- read-only confirmation page
	$id     = isset( $_GET['enquiry_id'] ) && is_string( $_GET['enquiry_id'] ) ? sanitize_text_field( wp_unslash( $_GET['enquiry_id'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
	if ( 'sent' !== $status || ! preg_match( '/^ENQ-\d{6}-[0-9A-F]{6}$/', $id ) ) {
		return null;
	}
	if ( ! function_exists( 'envision_enquiries_table' ) || ! function_exists( 'envision_enquiries_installed' ) || ! envision_enquiries_installed() ) {
		return null; // fail closed: without the record there is nothing to prove the lead is real
	}
	global $wpdb;
	$found = $wpdb->get_var(
		$wpdb->prepare(
			'SELECT enquiry_id FROM ' . envision_enquiries_table() . ' WHERE enquiry_id = %s AND mail_sent = 1 AND created_gmt >= %s LIMIT 1', // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared -- table name from the record plugin
			$id,
			gmdate( 'Y-m-d H:i:s', time() - DAY_IN_SECONDS )
		)
	);
	if ( $found !== $id ) {
		return null;
	}
	return array(
		'data'     => array( 'type' => 'contents' ),
		'event_id' => 'enquiry-' . $id,
	);
}

add_action(
	'wp_head',
	static function () {
		if ( is_admin() ) {
			return;
		}
		$event = envision_openai_pixel_lead_event();
		if ( ! $event ) {
			return;
		}
		$open = envision_openai_pixel_script_open();
		if ( '' === $open ) {
			return;
		}
		$key = wp_json_encode( 'envc_oai_lead_' . $event['event_id'], ENVISION_OPENAI_PIXEL_JSON );
		echo $open // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed markup
			. '(function(){if(typeof oaiq!=="function")return;var k=' . $key . ';' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- hex-escaped JSON
			. 'try{if(window.sessionStorage.getItem(k))return;window.sessionStorage.setItem(k,"1");}catch(e){}'
			. 'oaiq("measure","lead_created",' . wp_json_encode( $event['data'], ENVISION_OPENAI_PIXEL_JSON ) // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- hex-escaped JSON
			. ',{event_id:' . wp_json_encode( $event['event_id'], ENVISION_OPENAI_PIXEL_JSON ) . '});})();' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_json_encode
			. "</script>\n";
	},
	3
);

/*
 * oppref (board S2, 2026-12-02): OpenAI's click id. Once the visitor has opted in, the pixel's own script keeps it in the
 * first-party cookie __oppref (30 days). The enquiry record (crm session, one writer per file) stores it next to gclid and the
 * UTMs by calling this function when an enquiry is saved. Returns '' unless the consent gate works AND the visitor currently
 * allows marketing, and unless the cookie holds only safe characters, so it can never be stored without consent.
 */
function envision_openai_pixel_click_id() {
	if ( ! envision_openai_pixel_gate_ready() ) {
		return '';
	}
	try {
		if ( ! exsel_consent_allows( 'marketing' ) ) {
			return '';
		}
	} catch ( \Throwable $e ) {
		return '';
	}
	$raw = isset( $_COOKIE['__oppref'] ) && is_string( $_COOKIE['__oppref'] ) ? wp_unslash( $_COOKIE['__oppref'] ) : '';
	$id  = substr( (string) preg_replace( '/[^A-Za-z0-9._~:+%-]/', '', $raw ), 0, 255 );
	return (string) preg_replace( '/%[0-9A-Fa-f]?$/', '', $id );
}
