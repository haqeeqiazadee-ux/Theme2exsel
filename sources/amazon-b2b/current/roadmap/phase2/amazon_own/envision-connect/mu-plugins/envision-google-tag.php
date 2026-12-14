<?php
/**
 * Plugin Name: Envision Google Tag
 * Description: GA4 and Google Ads tag (gtag.js) with lead, sign-up and purchase conversions, behind Exsel Consent.
 *
 * Marketing strategy v3 (reports/marketing/Envision_LongTerm_Marketing_Strategy_20261129.md, week 1 item 1). The 48h test had
 * no Google tag at all (post-mortem E3), so Google clicks and conversions were never measured on the site.
 *
 * - IDs come from options, never from code: envision_gtag_ga4 (G-XXXXXXXX), envision_gtag_ads (AW-123456789),
 *   envision_gtag_ads_lead (lead conversion label), envision_gtag_ads_signup (sign-up conversion label). An empty or
 *   malformed option prints nothing for that part, so the file is safe to deploy before the accounts exist. Nothing at all prints
 *   on any host other than envision-connect.com (see envision_store_value()).
 * - Consent (UK PECR reg. 6, EU ePrivacy), Consent Mode v2 "advanced" (founder order 2026-12-03: every landing page must be tagged
 *   before consent, which is how Google's tag checker sees a page): gtag.js now loads on every page for both ids, NOT parked. Exsel
 *   Consent has already set ad_storage, ad_user_data, ad_personalization and analytics_storage to denied (and updates them on consent),
 *   so with the defaults denied the library writes no cookies and sends only cookieless pings, and ads_data_redaction is on. Our own
 *   fire-on-consent conversions below are unchanged: they still need the matching consent. Without Exsel Consent loaded nothing is
 *   printed (fail closed), and if its defaults were somehow missing this file sets them denied before the library loads.
 * - Conversions that belong to one visitor (an enquiry sent, a new account, an order) are queued server-side in a short-lived
 *   first-party cookie, only with analytics or marketing consent, and fired by the footer script on the next page, so they never
 *   enter a page-cached response. No personal data is sent; enquiry ids and order numbers are used only as transaction ids.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_GTAG_QUEUE  = 'envision_gtq';
const ENVISION_GTAG_EVENTS = array( 'generate_lead', 'sign_up', 'purchase' );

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

/** Validated tag ids from options. Anything malformed becomes ''. */
function envision_gtag_ids(): array {
	$get = static function ( string $opt, string $re ): string {
		$v = envision_store_value( $opt );
		return preg_match( $re, $v ) ? $v : '';
	};
	return array(
		'ga4'    => $get( 'envision_gtag_ga4', '/^G-[A-Z0-9]{6,14}$/' ),
		'ads'    => $get( 'envision_gtag_ads', '/^AW-[0-9]{6,14}$/' ),
		'lead'   => $get( 'envision_gtag_ads_lead', '/^[A-Za-z0-9_-]{6,40}$/' ),
		'signup' => $get( 'envision_gtag_ads_signup', '/^[A-Za-z0-9_-]{6,40}$/' ),
	);
}

/** Front-end page views only, with Exsel Consent loaded and at least one tag id configured. */
function envision_gtag_should_print(): bool {
	if ( is_admin() || wp_doing_ajax() || wp_doing_cron() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) ) {
		return false;
	}
	if ( ! function_exists( 'exsel_consent_allows' ) ) {
		return false;
	}
	$ids = envision_gtag_ids();
	return '' !== $ids['ga4'] || '' !== $ids['ads'];
}

/** The loader + config for one tag id, printed unparked (Consent Mode v2 gates what it may store). The library is fetched once even when both tags are configured. */
function envision_gtag_loader( string $id, array $config ): string {
	$js = "(function(w,d){if(!w.envGtagLoaded){w.envGtagLoaded=1;var t=d.createElement('script');t.async=true;"
		. "t.src='https://www.googletagmanager.com/gtag/js?id=" . rawurlencode( $id ) . "';d.head.appendChild(t);}"
		. 'var c=' . wp_json_encode( (object) $config ) . ';'
		// Codex PR 498 R3-01: Google gets a cleaned URL. Only campaign parameters and Google click ids survive; order keys, any
		// other query value and the order number in /order-received/<n>/ are removed. The referrer keeps origin + path only.
		. "var u=new URL(w.location.href),k=['utm_source','utm_medium','utm_campaign','utm_term','utm_content','gclid','gbraid','wbraid'],s=new URLSearchParams();"
		. "k.forEach(function(n){var v=u.searchParams.get(n);if(v)s.set(n,v.slice(0,100));});"
		. "var pth=u.pathname.replace(/(order-received|view-order|order-pay)\/\d+/g,'$1');"
		. "c.page_location=u.origin+pth+(s.toString()?'?'+s.toString():'');"
		. "try{var r=d.referrer?new URL(d.referrer):null;c.page_referrer=r?(r.origin+(r.origin===u.origin?r.pathname.replace(/(order-received|view-order|order-pay)\/\d+/g,'$1'):'')):'';}catch(e){c.page_referrer='';}"
		. "w.gtag('config'," . wp_json_encode( $id ) . ',c);})(window,document);';
	return '<script data-no-optimize="1" data-no-defer="1" data-cfasync="false">' . $js . "</script>\n";
}

add_action(
	'wp_head',
	static function () {
		if ( ! envision_gtag_should_print() ) {
			return;
		}
		$ids = envision_gtag_ids();
		echo "<!-- Envision Google tag -->\n<script data-no-optimize=\"1\" data-no-defer=\"1\" data-cfasync=\"false\">"
			. "window.dataLayer=window.dataLayer||[];window.gtag=window.gtag||function(){window.dataLayer.push(arguments);};"
			// Defaults are denied before any library loads (Exsel Consent sets them; this guard covers a missing default). No cookie is written until consent.
			. "if(!window.xsConsent){gtag('consent','default',{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'denied',wait_for_update:500});}"
			. "gtag('set','ads_data_redaction',true);gtag('js',new Date());</script>\n";
		if ( '' !== $ids['ga4'] ) {
			echo envision_gtag_loader( $ids['ga4'], array() ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- ids validated, json-encoded
		}
		if ( '' !== $ids['ads'] ) {
			echo envision_gtag_loader( $ids['ads'], array() ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
		}
		echo "<!-- End Envision Google tag -->\n";
	},
	2
);

/* --------------------------------------------------------------------------------------------------------- conversions */

/* Tell Exsel Consent which categories this tag needs, so the banner offers them (Codex PR 498 R1-02). */
add_filter(
	'exsel_consent_categories_in_use',
	static function ( $used ) {
		$used = (array) $used;
		$ids  = envision_gtag_ids();
		if ( '' !== $ids['ga4'] ) {
			$used['analytics'] = true;
		}
		if ( '' !== $ids['ads'] ) {
			$used['marketing'] = true;
		}
		return $used;
	}
);

const ENVISION_GTAG_MAX_ITEMS = 10;

/**
 * The public item id (UPI consumer contract section 6, migration step M12): the listing's live WooCommerce SKU verbatim, else the
 * WooCommerce product id, never "wc-<id>". The same rule as envision_meta_pixel_content_id() and the Merchant feed
 * (scripts/marketing/envision_merchant_feed.py), so a conversion joins back to one catalogue item. product_key and the Universal
 * ID are internal and never sent. For a product that no longer exists, the order line's stored product id is used.
 *
 * @param WC_Product|null $product The product or variation.
 * @param int|string      $fallback_id The stored product id when the product is gone.
 */
function envision_gtag_item_id( $product, $fallback_id = 0 ): string {
	if ( ! ( is_object( $product ) && method_exists( $product, 'get_sku' ) && method_exists( $product, 'get_id' ) ) ) {
		$fid = is_numeric( $fallback_id ) ? (int) $fallback_id : 0;
		return $fid > 0 ? (string) $fid : '';
	}
	$sku = (string) $product->get_sku();
	return '' !== $sku ? $sku : (string) $product->get_id();
}

/** Items rebuilt to {item_id, quantity}: ids 1-100 characters without control characters, whole quantities 1-100000. */
function envision_gtag_clean_items( $items, int $max ): array {
	$out = array();
	foreach ( is_array( $items ) ? $items : array() as $item ) {
		if ( count( $out ) >= $max ) {
			break;
		}
		$id  = is_array( $item ) && is_string( $item['item_id'] ?? null ) ? $item['item_id'] : '';
		$qty = is_array( $item ) && is_int( $item['quantity'] ?? null ) ? $item['quantity'] : 0;
		if ( '' === $id || strlen( $id ) > 100 || preg_match( '/[\x00-\x1F\x7F]/', $id ) || $qty < 1 || $qty > 100000 ) {
			continue;
		}
		$out[] = array( 'item_id' => $id, 'quantity' => $qty );
	}
	return $out;
}

/**
 * The only parameters each event may carry, rebuilt from trusted server values (Codex PR 498 R1-03). Anything else is dropped.
 *
 * @return array|null Clean params, or null when the input cannot be made valid.
 */
function envision_gtag_clean_params( string $event, array $params ) {
	if ( 'generate_lead' === $event ) {
		$type = (string) ( $params['lead_type'] ?? '' );
		if ( ! in_array( $type, array( 'trade_enquiry', 'product_question' ), true ) ) {
			return null;
		}
		$items = envision_gtag_clean_items( $params['items'] ?? array(), 1 );
		return $items ? array( 'lead_type' => $type, 'items' => $items ) : array( 'lead_type' => $type );
	}
	if ( 'sign_up' === $event ) {
		return array( 'method' => 'trade_account' );
	}
	if ( 'purchase' === $event ) {
		$value    = $params['value'] ?? null;
		$currency = strtoupper( (string) ( $params['currency'] ?? '' ) );
		if ( ! is_numeric( $value ) || (float) $value <= 0 || (float) $value > 1000000 || ! preg_match( '/^[A-Z]{3}$/', $currency ) ) {
			return null;
		}
		$items = envision_gtag_clean_items( $params['items'] ?? array(), ENVISION_GTAG_MAX_ITEMS );
		$out   = array( 'value' => round( (float) $value, 2 ), 'currency' => $currency );
		return $items ? $out + array( 'items' => $items ) : $out;
	}
	return null;
}

/**
 * Where an event may go right now: GA4 needs its id and analytics consent; Google Ads needs its id, a conversion label for this
 * event (lead or sign-up; purchases are GA4-only) and marketing consent. Ruling R1 (2 Dec 2026): the Ads lead conversion is the
 * trade enquiry only; a product question still goes to GA4 (lead_type tells them apart) but never counts as the Ads lead.
 *
 * @param array<string,mixed> $params Raw event parameters (only lead_type is read here).
 * @return array{ga: bool, ad: bool}
 */
function envision_gtag_destinations( string $event, array $params = array() ): array {
	$ids = envision_gtag_ids();
	$lbl = 'generate_lead' === $event ? $ids['lead'] : ( 'sign_up' === $event ? $ids['signup'] : '' );
	if ( 'generate_lead' === $event && 'trade_enquiry' !== (string) ( $params['lead_type'] ?? '' ) ) {
		$lbl = '';
	}
	return array(
		'ga' => '' !== $ids['ga4'] && exsel_consent_allows( 'analytics' ),
		'ad' => '' !== $ids['ads'] && '' !== $lbl && exsel_consent_allows( 'marketing' ),
	);
}

/*
 * Queue integrity (Codex DEP-R1-02): the queue cookie is readable and writable by the visitor, so it is only a carrier. Every entry is
 * sealed with an HMAC (server secret, expiry inside the MAC) when it is queued, and the footer re-verifies each entry on the server,
 * rejects forged, altered, expired or already-sent entries, and marks each sent entry used, so a fabricated or restored cookie fires nothing.
 */
const ENVISION_GTAG_QUEUE_TTL = 600;

function envision_gtag_mac( array $entry ): string {
	$body = array( (string) ( $entry['e'] ?? '' ), (string) ( $entry['t'] ?? '' ), $entry['p'] ?? array(), $entry['d'] ?? array(), (int) ( $entry['x'] ?? 0 ) );
	return hash_hmac( 'sha256', (string) wp_json_encode( $body ), (string) wp_salt( 'auth' ) );
}

function envision_gtag_seal( array $entry ): array {
	unset( $entry['k'] );
	$entry['x'] = time() + ENVISION_GTAG_QUEUE_TTL;
	$entry['k'] = envision_gtag_mac( $entry );
	return $entry;
}

function envision_gtag_used_key( string $mac ): string {
	return 'envision_gtu_' . substr( $mac, 0, 40 );
}

/**
 * Claim an entry exactly once (Codex DEP-R2-02). add_option inserts the row only the first time; the value is constant, so a second
 * or concurrent claim changes nothing and reports false. The row is tiny, never autoloaded, and exists only for a conversion this
 * server really signed.
 */
function envision_gtag_claim( string $mac, int $expires = 0 ): bool {
	// The value is the entry's own expiry (inside its MAC, so constant per entry): once that moment is past the entry is rejected on
	// expiry alone and its claim row is dead weight that the daily cleanup below removes.
	return (bool) add_option( envision_gtag_used_key( $mac ), (string) ( $expires > 0 ? $expires : time() + ENVISION_GTAG_QUEUE_TTL + 60 ), '', 'no' );
}

const ENVISION_GTAG_CLAIM_CRON  = 'envision_gtag_claim_cleanup';
const ENVISION_GTAG_CLAIM_GRACE = 3600;   // a claim row is kept this long after its entry expired.

/**
 * Delete the claim rows whose entry expired more than the grace period ago, in bounded batches, and return how many went.
 * A row with the pre-cleanup value '1' reads as long expired; the first run is scheduled two hours after install so every
 * such entry (queue lifetime 10 minutes) is already unusable by then.
 */
function envision_gtag_cleanup_claims( int $batch = 500, int $max_batches = 20 ): int {
	global $wpdb;
	if ( ! isset( $wpdb ) || ! is_object( $wpdb ) ) {
		return 0;
	}
	$like    = $wpdb->esc_like( 'envision_gtu_' ) . '%';
	$cutoff  = time() - ENVISION_GTAG_CLAIM_GRACE;
	$deleted = 0;
	for ( $i = 0; $i < $max_batches; $i++ ) {
		$n = (int) $wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->options} WHERE option_name LIKE %s AND CAST(option_value AS UNSIGNED) < %d LIMIT %d", $like, $cutoff, $batch ) ); // phpcs:ignore WordPress.DB.PreparedSQL.InterpolatedNotPrepared -- core table name.
		$deleted += $n;
		if ( $n < $batch ) {
			break;
		}
	}
	return $deleted;
}

add_action( ENVISION_GTAG_CLAIM_CRON, 'envision_gtag_cleanup_claims' );
add_action(
	'init',
	static function () {
		if ( ! wp_next_scheduled( ENVISION_GTAG_CLAIM_CRON ) ) {
			wp_schedule_event( time() + 2 * HOUR_IN_SECONDS, 'daily', ENVISION_GTAG_CLAIM_CRON );
		}
	},
	30
);

/** The queue cookie's entries that this server signed, that have not expired and were not sent before, once each. Anything else is dropped. */
function envision_gtag_read_queue(): array {
	$raw   = isset( $_COOKIE[ ENVISION_GTAG_QUEUE ] ) ? (string) wp_unslash( $_COOKIE[ ENVISION_GTAG_QUEUE ] ) : '';
	$queue = json_decode( (string) base64_decode( $raw, true ), true );
	$out   = array();
	foreach ( is_array( $queue ) ? array_slice( $queue, -5 ) : array() as $entry ) {
		if ( ! is_array( $entry ) || ! isset( $entry['k'], $entry['x'] ) || ! is_string( $entry['k'] ) || ! is_int( $entry['x'] ) ) {
			continue;
		}
		if ( $entry['x'] <= time() || $entry['x'] > time() + ENVISION_GTAG_QUEUE_TTL + 60 ) {
			continue;
		}
		if ( ! hash_equals( envision_gtag_mac( $entry ), $entry['k'] ) || isset( $out[ $entry['k'] ] ) || false !== get_option( envision_gtag_used_key( $entry['k'] ), false ) ) {
			continue;   // forged, altered, expired, a copy of an entry already listed, or already sent
		}
		$out[ $entry['k'] ] = $entry;
	}
	return array_values( $out );
}

/**
 * Queue one conversion for the visitor's next page. Requires analytics or marketing consent; never fatal.
 *
 * @return bool True only when the event was written to the queue cookie (Codex PR 498 R1-04).
 */
function envision_gtag_queue( string $event, string $txn = '', array $params = array() ): bool {
	if ( headers_sent() || ! function_exists( 'exsel_consent_allows' ) ) {
		return false;
	}
	if ( ! exsel_consent_allows( 'analytics' ) && ! exsel_consent_allows( 'marketing' ) ) {
		return false;
	}
	if ( ! in_array( $event, ENVISION_GTAG_EVENTS, true ) ) {
		return false;
	}
	// Destinations fixed at collection time (Codex PR 498 R2-01): each needs its id AND the visitor's consent NOW; an event
	// with no eligible destination is not queued at all, so a purchase is never marked sent for nobody (R1-04).
	$dest = envision_gtag_destinations( $event, $params );
	if ( ! $dest['ga'] && ! $dest['ad'] ) {
		return false;
	}
	$clean = envision_gtag_clean_params( $event, $params );
	if ( null === $clean ) {
		return false;
	}
	$queue = array_slice( envision_gtag_read_queue(), -4 );   // only entries this server signed, unexpired and not yet sent
	$txn   = substr( (string) preg_replace( '/[^A-Za-z0-9_-]/', '', $txn ), 0, 64 );
	$value = base64_encode( (string) wp_json_encode( array_merge( $queue, array( envision_gtag_seal( array( 'e' => $event, 't' => $txn, 'p' => $clean, 'd' => $dest ) ) ) ) ) );
	if ( strlen( $value ) > 3000 && isset( $clean['items'] ) ) {
		unset( $clean['items'] );   // M12: item ids are a bonus; the conversion itself must not be lost to the cookie limit
		$value = base64_encode( (string) wp_json_encode( array_merge( $queue, array( envision_gtag_seal( array( 'e' => $event, 't' => $txn, 'p' => $clean, 'd' => $dest ) ) ) ) ) );
	}
	if ( strlen( $value ) > 3000 ) {
		return false;
	}
	$_COOKIE[ ENVISION_GTAG_QUEUE ] = $value;
	return setcookie( ENVISION_GTAG_QUEUE, $value, array( 'expires' => time() + 600, 'path' => '/', 'secure' => is_ssl(), 'httponly' => false, 'samesite' => 'Lax' ) );
}

/* generate_lead: envision-enquiries.php fires this only after the enquiry was accepted and mailed to sales. */
add_action(
	'envision_enquiry_sent',
	static function ( $context ) {
		$context = is_array( $context ) ? $context : array();
		$intent  = isset( $context['intent'] ) ? sanitize_key( (string) $context['intent'] ) : '';
		$params  = array( 'lead_type' => 'question' === $intent ? 'product_question' : 'trade_enquiry' );
		$pid     = (int) ( $context['product_id'] ?? 0 );
		$product = ( $pid > 0 && function_exists( 'wc_get_product' ) ) ? wc_get_product( $pid ) : null;
		$item_id = $product ? envision_gtag_item_id( $product ) : '';
		if ( '' !== $item_id ) {
			$params['items'] = array( array( 'item_id' => $item_id, 'quantity' => max( 1, (int) ( $context['quantity'] ?? 1 ) ) ) );
		}
		envision_gtag_queue( 'generate_lead', (string) ( $context['enquiry_id'] ?? '' ), $params );
	},
	20
);

/* sign_up: a new trade account, from the account page or checkout. */
add_action(
	'woocommerce_created_customer',
	static function ( $customer_id ) {
		envision_gtag_queue( 'sign_up', 'u' . (int) $customer_id, array( 'method' => 'trade_account' ) );
	},
	30
);

/**
 * purchase: once per paid order, queued on template_redirect of the order-received page, before any output, so the cookie can
 * be written; the order is marked only when the event really was queued (Codex PR 498 R1-04). The value is ex VAT.
 */
add_action(
	'template_redirect',
	static function () {
		if ( ! function_exists( 'is_order_received_page' ) || ! is_order_received_page() || ! function_exists( 'wc_get_order' ) ) {
			return;
		}
		$order_id = absint( get_query_var( 'order-received' ) );
		$key      = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- WooCommerce's own order-key check
		$order    = $order_id ? wc_get_order( $order_id ) : false;
		if ( ! $order || '' === $key || ! hash_equals( (string) $order->get_order_key(), $key ) ) {
			return;
		}
		if ( $order->get_meta( '_envision_gtag_sent' ) || ! $order->is_paid() ) {
			return;
		}
		$items = array();
		foreach ( $order->get_items() as $line ) {
			if ( ! is_object( $line ) || ! method_exists( $line, 'get_product' ) ) {
				continue;
			}
			// WooCommerce reports product id 0 once the product post is gone; the line's stored _product_id keeps the real one.
			$fallback = $line->get_product_id() ?: ( function_exists( 'wc_get_order_item_meta' ) ? wc_get_order_item_meta( $line->get_id(), '_product_id', true ) : 0 );
			$item_id  = envision_gtag_item_id( $line->get_product(), $fallback );
			if ( '' !== $item_id ) {
				$items[] = array( 'item_id' => $item_id, 'quantity' => max( 1, (int) $line->get_quantity() ) );
			}
		}
		$queued = envision_gtag_queue( 'purchase', (string) $order->get_order_number(), array(
			'value'    => (float) $order->get_total() - (float) $order->get_total_tax(),
			'currency' => (string) $order->get_currency(),
			'items'    => $items,
		) );
		if ( $queued ) {
			$order->update_meta_data( '_envision_gtag_sent', 1 );
			$order->save();
		}
	},
	20
);

/*
 * Delivery (Codex DEP-R2-01): the page HTML is identical for every visitor, so it can sit in a shared cache. The visitor's own queued
 * conversions are fetched after load from an uncached REST endpoint that verifies, claims and returns them and expires the cookie.
 * Nothing visitor-specific is ever embedded in a page.
 */
function envision_gtag_events_response() {
	$events = array();
	$ids    = envision_gtag_ids();
	if ( ( '' !== $ids['ga4'] || '' !== $ids['ads'] ) && function_exists( 'exsel_consent_allows' ) && ( exsel_consent_allows( 'analytics' ) || exsel_consent_allows( 'marketing' ) ) ) {
		$now = array( 'ga' => '' !== $ids['ga4'] && exsel_consent_allows( 'analytics' ), 'ad' => '' !== $ids['ads'] && exsel_consent_allows( 'marketing' ) );
		foreach ( envision_gtag_read_queue() as $entry ) {
			// Codex DEP-R3-01: destinations are cut down to what the visitor's consent allows RIGHT NOW (each category on its own),
			// and an entry with none left is neither claimed nor returned.
			$dest = array( 'ga' => ! empty( $entry['d']['ga'] ) && $now['ga'], 'ad' => ! empty( $entry['d']['ad'] ) && $now['ad'] );
			if ( ! $dest['ga'] && ! $dest['ad'] ) {
				continue;
			}
			if ( envision_gtag_claim( $entry['k'], (int) $entry['x'] ) ) {   // atomic: a copied or concurrent entry loses the claim and is not returned
				$events[] = array( 'e' => $entry['e'] ?? '', 't' => $entry['t'] ?? '', 'p' => $entry['p'] ?? array(), 'd' => $dest );
			}
		}
	}
	if ( isset( $_COOKIE[ ENVISION_GTAG_QUEUE ] ) && ! headers_sent() ) {
		setcookie( ENVISION_GTAG_QUEUE, '', array( 'expires' => time() - 3600, 'path' => '/', 'secure' => is_ssl(), 'httponly' => false, 'samesite' => 'Lax' ) );
	}
	unset( $_COOKIE[ ENVISION_GTAG_QUEUE ] );
	do_action( 'litespeed_control_set_nocache', 'envision gtag conversion queue' );
	$res = new WP_REST_Response( array( 'events' => $events ) );
	$res->header( 'Cache-Control', 'no-store, private, max-age=0' );
	return $res;
}

add_action(
	'rest_api_init',
	static function () {
		register_rest_route(
			'envision/v1',
			'/gtq',
			array(
				'methods'             => 'GET',
				'callback'            => 'envision_gtag_events_response',
				'permission_callback' => '__return_true',
			)
		);
	}
);

/*
 * The footer flush: if the visitor has a queue cookie it asks the endpoint for the verified events and sends each only to
 * destinations the visitor's CURRENT consent allows: GA4 (routed to its own measurement id) needs analytics, Google Ads needs
 * marketing (Codex PR 498 R1-01). Parameters are rebuilt from a fixed schema per event (R1-03).
 */
add_action(
	'wp_footer',
	static function () {
		if ( ! envision_gtag_should_print() ) {
			return;
		}
		$ids = envision_gtag_ids();
		$cfg = array(
			'ga4'    => $ids['ga4'],
			'lead'   => ( '' !== $ids['ads'] && '' !== $ids['lead'] ) ? $ids['ads'] . '/' . $ids['lead'] : '',
			'signup' => ( '' !== $ids['ads'] && '' !== $ids['signup'] ) ? $ids['ads'] . '/' . $ids['signup'] : '',
			'u'      => rest_url( 'envision/v1/gtq' ),
		);
		?>
<script data-no-optimize="1" data-no-defer="1" data-cfasync="false">
(function(w,d,c){
	var n='<?php echo esc_js( ENVISION_GTAG_QUEUE ); ?>',m=d.cookie.match(new RegExp('(?:^|; )'+n+'=([^;]*)'));
	if(!m)return;
	// the visitor's consent is read from its cookie at the moment of each dispatch, never from a snapshot (Codex DEP-R3-01)
	function now(){var k=d.cookie.match(/(?:^|; )xs_consent=v1\.([01])([01])([01])\.\d+/);return {ga:!!(k&&k[2]==='1'&&c.ga4),ad:!!(k&&k[3]==='1')};}
	var x0=now(),ga=x0.ga,ad=x0.ad;
	if(!ga&&!ad){d.cookie=n+'=;path=/;max-age=0;SameSite=Lax'+(location.protocol==='https:'?';Secure':'');return;}
	function items(a,max){
		var o=[];if(!Array.isArray(a))return o;
		for(var i=0;i<a.length&&o.length<max;i++){var it=a[i]||{},id=it.item_id,q=it.quantity;
			if(typeof id!=='string'||id===''||id.length>100||/[\u0000-\u001F\u007F]/.test(id)||typeof q!=='number'||q%1!==0||q<1||q>100000)continue;
			o.push({item_id:id,quantity:q});}
		return o;
	}
	function clean(e,p){
		p=(p&&typeof p==='object')?p:{};
		var r=null,it;
		if(e==='generate_lead'){if(p.lead_type!=='trade_enquiry'&&p.lead_type!=='product_question')return null;r={lead_type:p.lead_type};it=items(p.items,1);}
		if(e==='sign_up')return {method:'trade_account'};
		if(e==='purchase'){var v=Number(p.value),cur=String(p.currency||'');if(!(isFinite(v)&&v>0&&v<=1000000&&/^[A-Z]{3}$/.test(cur)))return null;r={value:Math.round(v*100)/100,currency:cur};it=items(p.items,<?php echo (int) ENVISION_GTAG_MAX_ITEMS; ?>);}
		if(r&&it&&it.length)r.items=it;
		return r;
	}
	function send(ev){
		if(!ev||['generate_lead','sign_up','purchase'].indexOf(ev.e)<0)return;
		var t=String(ev.t||'').replace(/[^A-Za-z0-9_-]/g,'').slice(0,64),p=clean(ev.e,ev.p);
		if(!p)return;
		var de=(ev.d&&typeof ev.d==='object')?ev.d:{},cur=now(),ga=cur.ga,ad=cur.ad;
		if(ga&&de.ga===true){var g={send_to:c.ga4};for(var k in p){g[k]=p[k];}if(ev.e==='purchase'&&t)g.transaction_id=t;w.gtag('event',ev.e,g);}
		var to=ev.e==='generate_lead'?(p.lead_type==='trade_enquiry'?c.lead:''):(ev.e==='sign_up'?c.signup:'');
		if(ad&&de.ad===true&&to){var a={send_to:to};if(t)a.transaction_id=t;w.gtag('event','conversion',a);}
	}
	// the server verifies, claims (once) and returns this visitor's events from an uncached endpoint; the page itself carries none
	fetch(c.u+(c.u.indexOf('?')<0?'?':'&')+'_='+Date.now(),{credentials:'same-origin',cache:'no-store'})
		.then(function(r){return r.ok?r.json():null;})
		.then(function(j){if(j&&Array.isArray(j.events))j.events.slice(-5).forEach(send);})
		.catch(function(){});
})(window,document,<?php echo wp_json_encode( $cfg ); ?>);
</script>
		<?php
	},
	30
);
