<?php
/**
 * Plugin Name: Envision Connect shop - trade enquiry flow
 * Description: The first-party trade-enquiry flow of the main Envision store, ported for envisionconnect.shop (Envision Connect
 *              B.V., business customers only, quote-only, UK and NL). Guests can send a quote request or a product
 *              question; the lead is stored on the store (envc-enquiry-record.php) BEFORE the mail to sales is sent.
 *
 * Ported from roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-enquiries.php (2 Dec 2026). Every function is
 * prefixed envc_ and every constant ENVC_, so this file and the the main Envision store family can load on one site without a
 * name collision. Per-store facts live in envc_enquiries_facts() and nowhere else.
 *
 * Founder rulings applied: no phone number other than the one WhatsApp/sales number of ruling R23 (2 Dec 2026), no UK
 * address, no prices, no stock claims, no tracking or third-party request, no cookie or browser storage, no account needed.
 * The page template lives in envc-templates/ so WordPress does not autoload it.
 */

defined( 'ABSPATH' ) || exit;

/**
 * Staff notification mailbox: option envc_staff_mailbox when it holds a valid address, else the shop mailbox.
 */
function envc_enquiries_mailbox(): string {
	$opt = function_exists( 'get_option' ) ? get_option( 'envc_staff_mailbox' ) : '';
	return ( is_string( $opt ) && function_exists( 'is_email' ) && is_email( $opt ) ) ? $opt : 'hello@envisionconnect.shop';
}

/**
 * The per-store facts of this flow. Everything shop-specific is here.
 *
 * - mailbox: STAFF NOTIFICATIONS ONLY. Read from the WordPress option envc_staff_mailbox; falls back to the shop mailbox
 *   (hello@envisionconnect.shop), which is not yet proven to be a working account (MX exists, no account check). Until the
 *   founder names the shop mailbox the live option points at the sales team's existing mailbox (controller ruling 2 Dec 2026),
 *   kept in the option so no other business's address lives in this code. The enquiry is also stored (envc-enquiry-record.php),
 *   so nothing depends on this mailbox. No buyer-facing email is sent by this flow.
 * - whatsapp / phone: founder ruling R23 (2 Dec 2026): +44 20 4646 7221 is the only WhatsApp number and may be used on the
 *   shop. No other phone number is used (no NL line, no second number).
 * - host: envisionconnect.shop; the staging copy at /stg-envc/ shares the host, so the guard holds there too.
 *
 * @return array
 */
function envc_enquiries_facts(): array {
	return array(
		'host'             => 'envisionconnect.shop',
		'brand'            => 'Envision Connect',
		'mailbox'          => envc_enquiries_mailbox(), // Staff notification only (see above).
		'channel'          => 'shop',
		'id_prefix'        => 'ENQ-',
		'table'            => 'envc_enquiries',              // Without the WordPress table prefix.
		'retention_months' => 24,
		'whatsapp'         => '442046467221',                // wa.me form of the one number (ruling R23).
		'phone_tel'        => '+442046467221',               // E.164 of the same number.
		'phone_shown'      => '+44 (0) 20 4646 7221',        // As printed (founder 2 Dec 2026); tel: / wa.me / JSON-LD use the E.164 form above.
	);
}

/** True when this request is on the shop's host (live or the /stg-envc/ staging copy). */
function envc_enquiries_on_shop_host(): bool {
	$host = wp_parse_url( home_url(), PHP_URL_HOST );
	return is_string( $host ) && strtolower( $host ) === envc_enquiries_facts()['host'];
}

/**
 * The sales lines a buyer can call: the one number of ruling R23, nothing else.
 *
 * @return array[] label, tel (E.164), shown.
 */
function envc_sales_phones(): array {
	$facts = envc_enquiries_facts();
	return array(
		array( 'label' => 'Call our sales team', 'tel' => $facts['phone_tel'], 'shown' => $facts['phone_shown'] ),
	);
}

/** A wa.me link to the sales WhatsApp, with an optional first message. */
function envc_whatsapp_url( string $text = '' ): string {
	$url = 'https://wa.me/' . envc_enquiries_facts()['whatsapp'];
	return '' === $text ? $url : $url . '?text=' . rawurlencode( $text );
}

/** The shown form of the WhatsApp number. */
function envc_whatsapp_shown(): string {
	return envc_enquiries_facts()['phone_shown'];
}

/** The two native WordPress pages of the flow (slug => title). */
function envc_enquiry_pages(): array {
	return array(
		'how-trade-buying-works' => 'How trade buying works',
		'trade-enquiry'          => 'Trade enquiry',
	);
}

/** Seed the two pages once, only where missing, published (as the source does). */
add_action( 'init', 'envc_enquiry_seed_pages', 20 );
function envc_enquiry_seed_pages() {
	if ( get_option( 'envc_enquiry_pages_seeded' ) || ! envc_enquiries_on_shop_host() ) {
		return;
	}
	$complete = true;
	foreach ( envc_enquiry_pages() as $slug => $title ) {
		if ( get_page_by_path( $slug, OBJECT, 'page' ) ) {
			continue;
		}
		$id = wp_insert_post(
			array(
				'post_type'    => 'page',
				'post_status'  => 'publish',
				'post_name'    => $slug,
				'post_title'   => $title,
				'post_content' => 'Contact Envision Connect for details.',
			),
			true
		);
		if ( is_wp_error( $id ) || ! $id ) {
			$complete = false;
			continue;
		}
		if ( function_exists( 'pll_set_post_language' ) && function_exists( 'pll_default_language' ) ) {
			pll_set_post_language( $id, pll_default_language( 'slug' ) );
		}
	}
	if ( $complete ) {
		update_option( 'envc_enquiry_pages_seeded', '1', false );
	}
}

/**
 * A published product by ID only (the ID is the sole product authority on the form).
 *
 * @return array|false id, name, sku.
 */
function envc_public_product_context( $id ) {
	$id   = absint( $id );
	$post = $id ? get_post( $id ) : null;
	if ( ! $post instanceof WP_Post || 'product' !== $post->post_type || 'publish' !== $post->post_status ) {
		return false;
	}
	$wc_product = function_exists( 'wc_get_product' ) ? wc_get_product( $id ) : false;
	$name       = (string) get_the_title( $id );
	if ( $wc_product instanceof WC_Product ) {
		// A title that fails the theme's name gate must not reach the form: use the theme's safe name when it has one.
		$name = function_exists( 'theme2exsel_product_title' ) ? (string) theme2exsel_product_title( $wc_product ) : (string) $wc_product->get_name();
	}
	return array(
		'id'   => $id,
		'name' => $name,
		'sku'  => $wc_product instanceof WC_Product ? (string) $wc_product->get_sku() : (string) get_post_meta( $id, '_sku', true ),
	);
}

/** The enquiry form URL for a product (or the current product or page). */
function envc_enquiry_url( $product = null, $intent = 'quote' ) {
	$args = array( 'intent' => in_array( $intent, array( 'quote', 'question' ), true ) ? $intent : 'quote' );
	if ( $product instanceof WC_Product ) {
		$args['product_id'] = $product->get_id();
	} elseif ( function_exists( 'is_product' ) && is_product() ) {
		$args['product_id'] = get_queried_object_id();
	} elseif ( is_singular() ) {
		$args['source_id'] = get_queried_object_id();
	}
	return add_query_arg( $args, home_url( '/trade-enquiry/' ) );
}

/* theme2exsel's hooks (no-ops under any other theme). */
add_filter(
	'theme2exsel_person_url',
	static function () {
		return envc_enquiry_url();
	},
	10,
	1
);
add_filter(
	'theme2exsel_product_enquiry_url',
	static function ( $url, $product, $intent ) {
		return envc_enquiry_url( $product, $intent );
	},
	10,
	3
);
add_filter(
	'theme2exsel_trade_buying_url',
	static function () {
		return home_url( '/how-trade-buying-works/' );
	}
);
add_filter(
	'theme2exsel_help_chip_url',
	static function ( $url, $key ) {
		return in_array( $key, array( 'delivery', 'returns', 'warranty', 'price', 'business' ), true )
			? home_url( '/how-trade-buying-works/#' . $key ) : $url;
	},
	10,
	2
);

/**
 * The flow's two pages use this plugin's template: the theme prints page content through wp_kses_post, which strips the
 * form's inputs, so the form cannot live in the page content.
 */
add_filter(
	'template_include',
	static function ( $template ) {
		if ( envc_enquiries_on_shop_host() && is_page( array_keys( envc_enquiry_pages() ) ) ) {
			$path = __DIR__ . '/envc-templates/page.php';
			return is_readable( $path ) ? $path : $template;
		}
		return $template;
	},
	99
);

/** The dialog and form styles: the shop does not load the main store's envision-pages.css. */
function envc_enquiries_css(): string {
	return '.envc-trap{position:absolute!important;left:-10000px!important;width:1px;height:1px;overflow:hidden}'
		. '.envc-enquiry{display:grid;gap:24px;margin:24px 0}@media(min-width:900px){.envc-enquiry{grid-template-columns:2fr 1fr}}'
		. '.envc-enquiry__card{border:1px solid #ddd;border-radius:8px;padding:20px}'
		. '.envc-enquiry__card label{display:block;margin:12px 0 4px;font-weight:600}'
		. '.envc-enquiry__card input:not([type=checkbox]),.envc-enquiry__card select,.envc-enquiry__card textarea{width:100%;box-sizing:border-box}'
		. '.envc-enquiry__fields{display:grid;gap:12px}@media(min-width:600px){.envc-enquiry__fields{grid-template-columns:repeat(auto-fit,minmax(180px,1fr))}}'
		. '.envc-enquiry__check{display:flex!important;gap:8px;align-items:center}'
		. '.envc-enquiry__small{font-size:.875em;opacity:.85}'
		. '.envc-enquiry__notice{padding:12px 16px;border-radius:6px;background:#fff4e5}.envc-enquiry__notice--success{background:#e8f5e9}'
		. '.envc-person{max-width:420px;border:0;border-radius:10px;padding:24px}.envc-person::backdrop{background:rgba(0,0,0,.45)}'
		. '.envc-person__x{position:absolute;top:8px;right:12px;background:none;border:0;font-size:24px;cursor:pointer}'
		. '.envc-person__opts{display:grid;gap:10px;margin:12px 0}'
		. '.envc-person__opt{display:flex;gap:12px;align-items:center;padding:12px;border:1px solid #ddd;border-radius:8px;text-decoration:none;color:inherit}'
		. '.envc-person__ico{width:24px;height:24px;flex:none;fill:currentColor}.envc-person__txt{display:flex;flex-direction:column}';
}

add_action(
	'wp_enqueue_scripts',
	static function () {
		if ( is_admin() || ! envc_enquiries_on_shop_host() ) {
			return;
		}
		wp_register_style( 'envc-enquiries', false, array(), '1' );
		wp_enqueue_style( 'envc-enquiries' );
		wp_add_inline_style( 'envc-enquiries', envc_enquiries_css() );
		$path = __DIR__ . '/envc-enquiries.js';
		wp_enqueue_script( 'envc-enquiries', content_url( '/mu-plugins/envc-enquiries.js' ), array(), is_readable( $path ) ? (string) filemtime( $path ) : '1', true );
		wp_add_inline_script(
			'envc-enquiries',
			'window.ENVC_SHOP_PERSON = ' . wp_json_encode(
				array(
					'whatsapp' => envc_whatsapp_url(),
					'wa_shown' => envc_whatsapp_shown(),
					'phones'   => envc_sales_phones(),
					'enquiry'  => home_url( '/trade-enquiry/' ),
					'brand'    => envc_enquiries_facts()['brand'],
				)
			) . ';',
			'before'
		);
	}
);

/** Delivery countries a trade quote can name (the shop serves the UK and the Netherlands; others by quotation). */
function envc_enquiry_countries(): array {
	return array( 'GB' => 'United Kingdom', 'NL' => 'Netherlands', 'OTHER' => 'Another country' );
}

/** How soon the buyer needs the items. */
function envc_enquiry_urgencies(): array {
	return array(
		'urgent'   => 'Urgent: within 1-2 working days',
		'week'     => 'Needed this week',
		'standard' => 'Standard timing',
		'planning' => 'Planning or budget quote',
	);
}

/** A one-line field from the POST body, sanitised and cut to $max characters ('' when absent). */
function envc_enquiry_post_line( string $key, int $max ): string {
	$raw = isset( $_POST[ $key ] ) && is_scalar( $_POST[ $key ] ) ? wp_unslash( $_POST[ $key ] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- checked in envc_enquiry_process()
	return mb_substr( trim( sanitize_text_field( (string) $raw ) ), 0, $max );
}

/** A multi-line text field kept as typed (part numbers like "SFP <-> RJ45" survive): control characters removed, plain text. */
function envc_enquiry_plain_text( string $key, int $max ): string {
	$raw = isset( $_POST[ $key ] ) && is_scalar( $_POST[ $key ] ) ? (string) wp_unslash( $_POST[ $key ] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- checked in envc_enquiry_process()
	$raw = wp_check_invalid_utf8( str_replace( array( "\r\n", "\r" ), "\n", $raw ), true );
	$raw = (string) preg_replace( '/[^\P{C}\n\t]/u', '', $raw );
	return mb_substr( trim( $raw ), 0, $max );
}

/** The reference a buyer is shown and sales sees in the subject: ENQ-YYMMDD-XXXXXX (same visible format as the source). */
function envc_enquiry_new_id(): string {
	return envc_enquiries_facts()['id_prefix'] . gmdate( 'ymd' ) . '-' . strtoupper( bin2hex( random_bytes( 3 ) ) );
}

function envc_enquiry_id_valid( string $id ): bool {
	return (bool) preg_match( '/^' . preg_quote( envc_enquiries_facts()['id_prefix'], '/' ) . '\d{6}-[0-9A-F]{6}$/', $id );
}

/** The rate-limit subject for a guest: the IPv4 address, or the /64 network of an IPv6 address. */
function envc_enquiry_rate_subject( string $ip ): string {
	if ( preg_match( '/^::ffff:(\d{1,3}(?:\.\d{1,3}){3})$/i', $ip, $m ) ) {
		return $m[1];   // An IPv4-mapped address is that IPv4 guest, not a shared IPv6 /64.
	}
	$bin = filter_var( $ip, FILTER_VALIDATE_IP, FILTER_FLAG_IPV6 ) ? inet_pton( $ip ) : false;
	return false !== $bin && 16 === strlen( $bin ) ? bin2hex( substr( $bin, 0, 8 ) ) . '::/64' : $ip;
}

/* The form carries a nonce, so its page is never served from the page cache, where the nonce would expire. */
add_action(
	'template_redirect',
	static function () {
		if ( envc_enquiries_on_shop_host() && is_page( 'trade-enquiry' ) ) {
			do_action( 'litespeed_control_set_nocache', 'envc enquiry form' );
			nocache_headers();
		}
	}
);

/*
 * Quote requests and product questions need no account (as on the main Envision store since 2026-11-24). No mail goes to the
 * visitor's address, so the form cannot be used as a mail relay; spam is held by the honeypot and the per-visitor rate limit.
 */
add_action( 'admin_post_envc_enquiry', 'envc_enquiry_submit' );
add_action( 'admin_post_nopriv_envc_enquiry', 'envc_enquiry_submit' );
function envc_enquiry_submit() {
	wp_safe_redirect( envc_enquiry_process() );
	exit;
}

/**
 * Validate, rate-limit, store, then mail one enquiry. Returns the URL to redirect the visitor to.
 *
 * @return string
 */
function envc_enquiry_process(): string {
	// phpcs:disable WordPress.Security.NonceVerification -- the nonce is verified below before any field is used.
	$intent_raw = isset( $_POST['intent'] ) && is_scalar( $_POST['intent'] ) ? wp_unslash( $_POST['intent'] ) : '';
	$intent     = in_array( $intent_raw, array( 'quote', 'question' ), true ) ? $intent_raw : '';
	$product_id = isset( $_POST['product_id'] ) && is_scalar( $_POST['product_id'] ) ? absint( $_POST['product_id'] ) : 0;
	$source_id  = isset( $_POST['source_id'] ) && is_scalar( $_POST['source_id'] ) ? absint( $_POST['source_id'] ) : 0;
	$target     = add_query_arg(
		array_filter( array( 'intent' => $intent, 'product_id' => $product_id, 'source_id' => $source_id ) ),
		home_url( '/trade-enquiry/' )
	);
	if ( ! envc_enquiries_on_shop_host() || ! $intent || ! isset( $_POST['envc_nonce'] ) || ! is_scalar( $_POST['envc_nonce'] )
		|| ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['envc_nonce'] ) ), 'envc_enquiry' ) ) {
		return add_query_arg( 'enquiry_status', 'invalid', $target );
	}
	if ( ! empty( $_POST['website'] ) ) {
		return add_query_arg( 'enquiry_status', 'sent', $target );   // The honeypot: a bot is told it worked; nothing is kept or sent.
	}
	$email_raw   = isset( $_POST['email'] ) && is_scalar( $_POST['email'] ) ? wp_unslash( $_POST['email'] ) : '';
	$message_raw = isset( $_POST['message'] ) && is_scalar( $_POST['message'] ) ? wp_unslash( $_POST['message'] ) : '';
	$email       = sanitize_email( $email_raw );
	$message     = trim( sanitize_textarea_field( str_replace( array( "\r\n", "\r" ), "\n", (string) $message_raw ) ) );
	$product     = envc_public_product_context( $product_id );
	$is_quote    = 'quote' === $intent;
	$name        = envc_enquiry_post_line( 'buyer_name', 100 );
	$company     = $is_quote ? envc_enquiry_post_line( 'company', 150 ) : '';
	$phone       = $is_quote ? (string) preg_replace( '/[^0-9+()\s.xX-]/', '', envc_enquiry_post_line( 'phone', 40 ) ) : '';
	$country     = $is_quote ? envc_enquiry_post_line( 'country', 10 ) : '';
	$postcode    = $is_quote ? strtoupper( envc_enquiry_post_line( 'postcode', 12 ) ) : '';
	$urgency     = $is_quote ? envc_enquiry_post_line( 'urgency', 10 ) : '';
	$parts       = $is_quote ? envc_enquiry_plain_text( 'parts', 5000 ) : '';
	$business    = ! empty( $_POST['business'] );
	$quantity    = isset( $_POST['quantity'] ) && is_scalar( $_POST['quantity'] ) ? min( 999, max( 1, absint( $_POST['quantity'] ) ) ) : 1;
	// phpcs:enable
	$valid = envc_enquiry_fields_valid( $intent, $email, $message, $company, $country, $postcode, $urgency, $parts, $business, (bool) $product );
	if ( ! $valid ) {
		return add_query_arg( 'enquiry_status', 'invalid', $target );
	}
	$rate_key = 'envc_enquiry_' . ( is_user_logged_in() ? get_current_user_id() : hash( 'sha256', envc_enquiry_rate_subject( (string) ( $_SERVER['REMOTE_ADDR'] ?? '' ) ) ) );
	$count    = (int) get_transient( $rate_key );
	if ( $count >= 4 ) {
		return add_query_arg( 'enquiry_status', 'rate', $target );
	}
	set_transient( $rate_key, $count + 1, 10 * MINUTE_IN_SECONDS );
	$source     = $product ? get_permalink( $product_id ) : ( $source_id && 'publish' === get_post_status( $source_id ) ? get_permalink( $source_id ) : home_url( '/trade-enquiry/' ) );
	$label      = array( 'quote' => 'Quote request', 'question' => 'Product question' );
	// Keep the lead on the store before the mail, so a failed send never loses it (envc-enquiry-record.php). An id collision
	// stores nothing, so a fresh reference is drawn (up to 3 tries) rather than reporting someone else's enquiry as this one.
	$recorded   = false;
	$enquiry_id = '';
	for ( $attempt = 0; $attempt < 3 && ! $recorded; $attempt++ ) {
		$enquiry_id = envc_enquiry_new_id();
		$recorded   = function_exists( 'envc_enquiry_record_save' ) && envc_enquiry_record_save(
			array(
				'enquiry_id' => $enquiry_id,
				'intent'     => $intent,
				'email'      => $email,
				'buyer_name' => $name,
				'company'    => $company,
				'phone'      => $phone,
				'country'    => $country,
				'postcode'   => $postcode,
				'urgency'    => $urgency,
				'parts'      => $parts,
				'message'    => $message,
				'product_id' => $product ? (int) $product['id'] : 0,
				'sku'        => $product ? $product['sku'] : '',
				'quantity'   => $product ? $quantity : 0,
				'source_url' => (string) $source,
			)
		);
	}
	$subject = '[Envision Connect shop] ' . $label[ $intent ] . ' ' . $enquiry_id . ( $product ? ': ' . wp_strip_all_tags( $product['name'] ) : '' );
	$lines   = array(
		'Enquiry ID: ' . $enquiry_id,
		'Channel: ' . envc_enquiries_facts()['channel'],
		'Enquiry type: ' . $label[ $intent ],
		'Customer email: ' . $email,
	);
	foreach ( array( 'Name' => $name, 'Company' => $company, 'Phone' => $phone ) as $field => $value ) {
		if ( '' !== $value ) {
			$lines[] = $field . ': ' . $value;
		}
	}
	$lines[] = 'Account ID: ' . ( is_user_logged_in() ? get_current_user_id() : 'guest (no account; email address not verified)' );
	$lines[] = 'Page: ' . $source;
	if ( $is_quote ) {
		$lines[] = 'Deliver to: ' . envc_enquiry_countries()[ $country ] . ( '' !== $postcode ? ', ' . $postcode : ' (no postcode given)' );
		$lines[] = 'Urgency: ' . envc_enquiry_urgencies()[ $urgency ];
		$lines[] = 'Business purchase: confirmed by the buyer';
	}
	if ( $product ) {
		$lines[] = 'Product: ' . wp_strip_all_tags( $product['name'] );
		$lines[] = 'SKU: ' . $product['sku'];
		$lines[] = 'Quantity: ' . $quantity;
	}
	if ( '' !== $parts ) {
		$lines[] = '';
		$lines[] = $product ? 'Other parts and quantities:' : 'Parts and quantities:';
		$lines[] = $parts;
	}
	if ( '' !== $message ) {
		$lines[] = '';
		$lines[] = 'Message:';
		$lines[] = $message;
	}
	if ( ! $recorded ) {
		$lines[] = '';
		$lines[] = 'NOTE: this enquiry could not be stored on the shop; this email is the only copy.';
	}
	$sent = wp_mail( envc_enquiries_facts()['mailbox'], $subject, implode( "\n", $lines ), array( 'Reply-To: ' . $email ) );
	if ( $sent ) {
		if ( $recorded && function_exists( 'envc_enquiry_record_mail_sent' ) ) {
			envc_enquiry_record_mail_sent( $enquiry_id );
		}
		/**
		 * An enquiry was accepted and mailed to sales. Context carries no email, name, phone or message.
		 *
		 * @param array $context enquiry_id, channel, intent, product_id, quantity, country (GB|NL|OTHER|''), guest (bool).
		 */
		do_action(
			'envc_enquiry_sent',
			array(
				'enquiry_id' => $enquiry_id,
				'channel'    => envc_enquiries_facts()['channel'],
				'intent'     => $intent,
				'product_id' => $product ? (int) $product['id'] : 0,
				'quantity'   => $product ? $quantity : 0,
				'country'    => $country,
				'guest'      => ! is_user_logged_in(),
			)
		);
	}
	// A stored lead is not lost even when the mail fails: the visitor still gets the reference sales can find.
	if ( $sent || $recorded ) {
		return add_query_arg( array( 'enquiry_status' => 'sent', 'enquiry_id' => $enquiry_id ), $target );
	}
	return add_query_arg( array( 'enquiry_status' => 'error' ), $target );
}

/**
 * The validation rules of the source, unchanged. A quote needs a business, a destination, a timing and something to price
 * (the product or a parts list); the postcode is required for UK and Netherlands delivery. A question needs 10+ characters.
 */
function envc_enquiry_fields_valid( string $intent, string $email, string $message, string $company, string $country, string $postcode, string $urgency, string $parts, bool $business, bool $has_product ): bool {
	$valid = (bool) is_email( $email ) && mb_strlen( $message ) <= 5000;
	if ( 'quote' === $intent ) {
		$postcode_ok = '' === $postcode ? 'OTHER' === $country : (bool) preg_match( '/^[A-Z0-9][A-Z0-9 -]{1,11}$/', $postcode );
		return $valid && '' !== $company && isset( envc_enquiry_countries()[ $country ] ) && $postcode_ok
			&& isset( envc_enquiry_urgencies()[ $urgency ] ) && $business && ( $has_product || mb_strlen( $parts ) >= 3 );
	}
	return $valid && 'question' === $intent && mb_strlen( $message ) >= 10;
}
