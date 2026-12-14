<?php
/**
 * Envision Connect's account-first, first-party trade enquiry flow.
 * Keep the page template in envision-templates/ so WordPress does not autoload it.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_ENQUIRY_MAILBOX = 'sales@envision-connect.com';
// Founder 2026-11-20: "Ask a person" offers a WhatsApp Business chat on the UK sales number or a call to either office.
const ENVISION_SALES_WHATSAPP = '442046467221';
// The UK sales number as it is PRINTED for visitors and in e-mails (founder 2 Dec 2026: "+44 (0) 2046467221"). tel: links, wa.me and JSON-LD use the E.164 form +442046467221.
const ENVISION_UK_PHONE_SHOWN = '+44 (0) 20 4646 7221';

/** The printed form of the UK sales number: the one place the other mu-plugins read it from. */
function envision_uk_phone_shown(): string {
	return ENVISION_UK_PHONE_SHOWN;
}

/**
 * The sales offices a buyer can call, UK first.
 *
 * @return array[] label, tel (E.164), shown (as printed in the e-mail footer)
 */
function envision_sales_phones(): array {
	return array(
		array( 'label' => 'Call UK sales', 'tel' => '+442046467221', 'shown' => ENVISION_UK_PHONE_SHOWN ),
		array( 'label' => 'Call NL sales', 'tel' => '+3197006548145', 'shown' => '+31 970 065 481 45' ),
	);
}

/** A wa.me link to the sales WhatsApp, with an optional first message. */
function envision_whatsapp_url( string $text = '' ): string {
	$url = 'https://wa.me/' . ENVISION_SALES_WHATSAPP;
	return '' === $text ? $url : $url . '?text=' . rawurlencode( $text );
}

/** The shown form of the WhatsApp number (the UK sales line). */
function envision_whatsapp_shown(): string {
	return envision_sales_phones()[0]['shown'];
}

/** Seed the two native WordPress pages once, before the main request is parsed. */
add_action( 'init', function () {
	if ( get_option( 'envision_enquiry_pages_seeded' )
		|| 'envision-connect.com' !== wp_parse_url( home_url(), PHP_URL_HOST )
		|| 'theme2exsel' !== get_stylesheet() ) {
		return;
	}
	$pages = array(
		'how-trade-buying-works' => 'How trade buying works',
		'trade-enquiry'           => 'Trade enquiry',
	);
	$complete = true;
	foreach ( $pages as $slug => $title ) {
		if ( get_page_by_path( $slug, OBJECT, 'page' ) ) {
			continue;
		}
		$id = wp_insert_post( array(
			'post_type'    => 'page',
			'post_status'  => 'publish',
			'post_name'    => $slug,
			'post_title'   => $title,
			'post_content' => 'Contact Envision Connect for details.',
		), true );
		if ( is_wp_error( $id ) || ! $id ) {
			$complete = false;
			continue;
		}
		if ( function_exists( 'pll_set_post_language' ) && function_exists( 'pll_default_language' ) ) {
			pll_set_post_language( $id, pll_default_language( 'slug' ) );
		}
	}
	if ( $complete ) {
		update_option( 'envision_enquiry_pages_seeded', '1', false );
	}
}, 20 );

/** Build a same-site form URL using only a product ID as the product authority. */
function envision_public_product_context( $id ) {
	$id = absint( $id );
	$post = $id ? get_post( $id ) : null;
	if ( ! $post instanceof WP_Post || 'product' !== $post->post_type || 'publish' !== $post->post_status ) {
		return false;
	}
	$wc_product = function_exists( 'wc_get_product' ) ? wc_get_product( $id ) : false;
	$name       = (string) get_the_title( $id );
	if ( $wc_product instanceof WC_Product ) {
		// A title that fails the theme's name gate must not reach the form: use the theme's safe name.
		$name = function_exists( 'theme2exsel_product_title' ) ? (string) theme2exsel_product_title( $wc_product ) : (string) $wc_product->get_name();
	}
	return array(
		'id'   => $id,
		'name' => $name,
		'sku'  => $wc_product instanceof WC_Product ? (string) $wc_product->get_sku() : (string) get_post_meta( $id, '_sku', true ),
	);
}

function envision_enquiry_url( $product = null, $intent = 'quote' ) {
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

add_filter( 'theme2exsel_person_url', function ( $url ) {
	return envision_enquiry_url();
}, 10, 1 );
add_filter( 'theme2exsel_product_enquiry_url', function ( $url, $product, $intent ) {
	return envision_enquiry_url( $product, $intent );
}, 10, 3 );
add_filter( 'theme2exsel_trade_buying_url', function () {
	return home_url( '/how-trade-buying-works/' );
} );
add_filter( 'theme2exsel_help_chip_url', function ( $url, $key ) {
	return in_array( $key, array( 'delivery', 'returns', 'warranty', 'price', 'business' ), true )
		? home_url( '/how-trade-buying-works/#' . $key ) : $url;
}, 10, 2 );

/** Use the site's shell while replacing the inherited builder and overlapping MetForm page. */
add_filter( 'template_include', function ( $template ) {
	if ( is_page( array( 'about-us', 'contact-us', 'how-trade-buying-works', 'trade-enquiry' ) ) ) {
		$path = __DIR__ . '/envision-templates/page.php';
		return is_readable( $path ) ? $path : $template;
	}
	return $template;
}, 99 );

add_action( 'wp_enqueue_scripts', function () {
	if ( ! is_admin() ) {   // every page: it also styles the "Talk to our sales team" dialog the helper opens anywhere
		$path = __DIR__ . '/envision-pages.css';
		wp_enqueue_style( 'envision-pages', content_url( '/mu-plugins/envision-pages.css' ), array(), (string) filemtime( $path ) );
	}
	if ( ! is_admin() ) {
		$path = __DIR__ . '/envision-enquiries.js';
		wp_enqueue_script( 'envision-enquiries', content_url( '/mu-plugins/envision-enquiries.js' ), array(), (string) filemtime( $path ), true );
		wp_add_inline_script( 'envision-enquiries', 'window.ENVC_ENQUIRY_URL = ' . wp_json_encode( home_url( '/trade-enquiry/' ) ) . ';'
			. 'window.ENVC_PERSON = ' . wp_json_encode( array(
				'whatsapp' => envision_whatsapp_url(),
				'wa_shown' => envision_whatsapp_shown(),
				'phones'   => envision_sales_phones(),
				'enquiry'  => home_url( '/trade-enquiry/' ),
			) ) . ';', 'before' );
	}
} );

/** Accept only a same-site return to the dedicated enquiry form after account creation. */
function envision_enquiry_return_url( $raw ) {
	$url = esc_url_raw( wp_unslash( (string) $raw ) );
	$parts = wp_parse_url( $url );
	$home = wp_parse_url( home_url() );
	if ( ! is_array( $parts ) || ! is_array( $home ) || ( $parts['host'] ?? '' ) !== ( $home['host'] ?? '' )
		|| ( $parts['scheme'] ?? '' ) !== ( $home['scheme'] ?? '' )
		|| ( $parts['port'] ?? null ) !== ( $home['port'] ?? null )
		|| '/trade-enquiry/' !== ( $parts['path'] ?? '' ) ) {
		return '';
	}
	return $url;
}

/**
 * Founder 2026-11-11: a buyer who signs up (or signs in) goes back to the page they came from, not to their account page.
 * Accept only a page on this site, never the account, login, admin, cart-action or AJAX endpoints, so a crafted link
 * cannot send a new account anywhere else.
 */
function envision_page_return_url( $raw ) {
	$url = esc_url_raw( wp_unslash( (string) $raw ) );
	$parts = wp_parse_url( $url );
	$home = wp_parse_url( home_url() );
	if ( ! is_array( $parts ) || ! is_array( $home ) || ( $parts['host'] ?? '' ) !== ( $home['host'] ?? '' )
		|| ( $parts['scheme'] ?? '' ) !== ( $home['scheme'] ?? '' )
		|| ( $parts['port'] ?? null ) !== ( $home['port'] ?? null ) || isset( $parts['user'] ) || isset( $parts['pass'] ) ) {
		return '';
	}
	// Judge what the server will see: the decoded path (no dot segments, no backslashes, no leftover escapes) and the decoded keys.
	$path = rawurldecode( (string) ( $parts['path'] ?? '/' ) );
	if ( '' === $path || '/' !== $path[0] || false !== strpos( $path, '\\' ) || false !== strpos( $path, '%' )
		|| preg_match( '#(?:^|/)\.{1,2}(?:/|$)#', $path ) ) {
		return '';
	}
	$account = rtrim( (string) wp_parse_url( (string) get_permalink( wc_get_page_id( 'myaccount' ) ), PHP_URL_PATH ), '/' ); // not wc_get_page_permalink: its filter below calls this
	$lower = strtolower( rtrim( $path, '/' ) );
	if ( ( '' !== $account && ( strtolower( $account ) === $lower || 0 === strpos( $lower . '/', strtolower( $account ) . '/' ) ) )
		|| preg_match( '#^/(?:wp-login\.php|wp-admin|wp-json|xmlrpc\.php|wp-cron\.php)#i', $path ) ) {
		return '';
	}
	$query = array();
	parse_str( (string) ( $parts['query'] ?? '' ), $query );
	// Allow-list, not deny-list: WordPress routes on query keys (page_id, p, pagename, an endpoint name...), so any key outside the
	// shop's own filter, sort, search and paging parameters could reach the account page or an endpoint.
	foreach ( array_keys( $query ) as $key ) {
		if ( ! preg_match( '/^(?:t2x_[a-z0-9_]+|orderby|order|view|paged|s|product_cat|product_brand|post_type|filter_[a-z0-9_-]+|query_type_[a-z0-9_-]+|min_price|max_price|catv2)$/', strtolower( (string) $key ) ) ) {
			return '';
		}
	}
	if ( isset( $query['post_type'] ) && 'product' !== $query['post_type'] ) {
		return '';
	}
	return $url;
}

/** The page this sign-in or sign-up form should return to: the form's own field on a re-shown form, a ?return= link, else the referring page. */
function envision_page_return_for_form() {
	if ( function_exists( 'is_wc_endpoint_url' ) && is_wc_endpoint_url() ) {
		return '';   // the form is on an account page such as Orders: signing in shows that page (WooCommerce returns to the referrer)
	}
	foreach ( array( $_POST['envision_return'] ?? '', $_GET['return'] ?? '', $_SERVER['HTTP_REFERER'] ?? '' ) as $raw ) { // phpcs:ignore WordPress.Security.NonceVerification
		$url = is_scalar( $raw ) ? envision_page_return_url( $raw ) : '';
		if ( $url ) {
			return $url;
		}
	}
	return '';
}

foreach ( array( 'woocommerce_login_form_end', 'woocommerce_register_form_end' ) as $hook ) {
	add_action( $hook, function () {
		$raw = isset( $_GET['enquiry_return'] ) ? $_GET['enquiry_return'] : '';
		$url = is_scalar( $raw ) ? envision_enquiry_return_url( $raw ) : '';
		if ( $url ) {
			echo '<input type="hidden" name="enquiry_return" value="' . esc_attr( $url ) . '">';
		}
		$page = envision_page_return_for_form();
		if ( $page ) {
			echo '<input type="hidden" name="envision_return" value="' . esc_attr( $page ) . '">';
		}
	} );
}

foreach ( array( 'woocommerce_login_redirect', 'woocommerce_registration_redirect' ) as $hook ) {
	add_filter( $hook, function ( $redirect ) {
		$raw = isset( $_REQUEST['enquiry_return'] ) ? $_REQUEST['enquiry_return'] : '';
		$url = is_scalar( $raw ) ? envision_enquiry_return_url( $raw ) : '';
		if ( $url ) {
			return $url;
		}
		$raw = isset( $_POST['envision_return'] ) ? $_POST['envision_return'] : '';  // phpcs:ignore WordPress.Security.NonceVerification -- WooCommerce verified the form nonce
		$page = is_scalar( $raw ) ? envision_page_return_url( $raw ) : '';
		return $page ? $page : $redirect;
	}, 20 );
}

/* Account links on every page carry that page, so the return works even when a browser sends no referrer. */
add_filter( 'woocommerce_get_myaccount_page_permalink', function ( $link ) {
	if ( is_user_logged_in() || is_admin() || wp_doing_ajax() || is_account_page() ) {
		return $link;
	}
	$here = envision_page_return_url( home_url( wp_unslash( (string) ( $_SERVER['REQUEST_URI'] ?? '/' ) ) ) );
	return $here ? add_query_arg( 'return', rawurlencode( $here ), $link ) : $link;
} );

/** Delivery countries a trade quote can name (the store serves the UK; the Netherlands and others are by quotation). */
function envision_enquiry_countries(): array {
	return array( 'GB' => 'United Kingdom', 'NL' => 'Netherlands', 'OTHER' => 'Another country' );
}

/** How soon the buyer needs the items. */
function envision_enquiry_urgencies(): array {
	return array(
		'urgent'   => 'Urgent: within 1-2 working days',
		'week'     => 'Needed this week',
		'standard' => 'Standard timing',
		'planning' => 'Planning or budget quote',
	);
}

/** A one-line field from the POST body, sanitised and cut to $max characters ('' when absent). */
/**
 * The hidden trap field. Named so browser identity autofill (which fills "website", "url", "company site") does not fill it
 * for a real visitor and silently drop their lead (Codex backlog GUEST-FORM-02).
 */
const ENVISION_ENQUIRY_TRAP_FIELD = 'envision_hp_ref';
function envision_enquiry_trap_hit(): bool {
	return ! empty( $_POST[ ENVISION_ENQUIRY_TRAP_FIELD ] ); // phpcs:ignore WordPress.Security.NonceVerification -- read-only check before the handler's own checks
}

function envision_enquiry_post_line( string $key, int $max ): string {
	$raw = isset( $_POST[ $key ] ) && is_scalar( $_POST[ $key ] ) ? wp_unslash( $_POST[ $key ] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- checked in envision_enquiry_submit()
	return mb_substr( trim( sanitize_text_field( (string) $raw ) ), 0, $max );
}

/** The reference a buyer is shown and sales sees in the email subject: ENQ-YYMMDD-XXXXXX. */
function envision_enquiry_new_id(): string {
	return 'ENQ-' . gmdate( 'ymd' ) . '-' . strtoupper( bin2hex( random_bytes( 3 ) ) );
}

function envision_enquiry_id_valid( string $id ): bool {
	return (bool) preg_match( '/^ENQ-\d{6}-[0-9A-F]{6}$/', $id );
}

/* The enquiry forms carry a nonce, so their pages are never served from the page cache, where the nonce would expire. */
add_action( 'template_redirect', function () {
	if ( is_page( array( 'trade-enquiry', 'contact-us' ) ) ) {
		do_action( 'litespeed_control_set_nocache', 'envision enquiry form' );
		nocache_headers();
	}
} );

/** R47-E: an optional field counts as given when it is in the POST and is not blank text (an array is given). */
function envision_enquiry_given( string $key ): bool {
	return isset( $_POST[ $key ] ) && ( ! is_scalar( $_POST[ $key ] ) || '' !== trim( (string) $_POST[ $key ] ) ); // phpcs:ignore WordPress.Security.NonceVerification
}

/** R47-E: a product quantity is a whole number from 1 to 999 and nothing else (no sign, fraction, array or trailing text). */
function envision_enquiry_quantity_ok() {
	return isset( $_POST['quantity'] ) && is_scalar( $_POST['quantity'] ) && 1 === preg_match( '/^[0-9]{1,3}$/', (string) $_POST['quantity'] ) && (int) $_POST['quantity'] >= 1;
}

/**
 * Founder 2026-11-24 (growth strategy, guest enquiry blocker): quote requests and product questions no longer need an
 * account. A guest quote names the company, delivery country and postcode, urgency and the parts (or the product), and
 * confirms a business purchase. No mail goes to the visitor's address, so the form cannot be used as a mail relay; spam
 * is held by the honeypot, the per-visitor rate limit and Exsel Shield.
 */
add_action( 'admin_post_envision_enquiry', 'envision_enquiry_submit' );
add_action( 'admin_post_nopriv_envision_enquiry', 'envision_enquiry_submit' );
function envision_enquiry_submit() {
	$intent_raw = isset( $_POST['intent'] ) && is_scalar( $_POST['intent'] ) ? wp_unslash( $_POST['intent'] ) : '';
	$intent = in_array( $intent_raw, array( 'quote', 'question', 'contact' ), true ) ? $intent_raw : '';
	$product_id = isset( $_POST['product_id'] ) ? absint( $_POST['product_id'] ) : 0;
	$source_id = isset( $_POST['source_id'] ) ? absint( $_POST['source_id'] ) : 0;
	$target = 'contact' === $intent ? home_url( '/contact-us/' ) : add_query_arg(
		array_filter( array( 'intent' => $intent, 'product_id' => $product_id, 'source_id' => $source_id ) ),
		home_url( '/trade-enquiry/' )
	);
	if ( ! $intent || ! isset( $_POST['envision_nonce'] ) || ! is_scalar( $_POST['envision_nonce'] )
		|| ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['envision_nonce'] ) ), 'envision_enquiry' ) ) {
		// An old or expired form: its own message (not "check the required fields"), see envision-templates/page.php.
		wp_safe_redirect( add_query_arg( 'enquiry_status', 'expired', $target ) );
		exit;
	}
	if ( envision_enquiry_trap_hit() ) {
		// A bot filled the hidden field. It is told "sent" and nothing is stored or mailed; the flag keeps the Meta Lead
		// event (queued on any "sent" redirect) from being counted for it.
		$GLOBALS['envision_enquiry_trap'] = true;
		wp_safe_redirect( add_query_arg( 'enquiry_status', 'sent', $target ) );
		exit;
	}
	$email_raw = isset( $_POST['email'] ) && is_scalar( $_POST['email'] ) ? wp_unslash( $_POST['email'] ) : '';
	$message_raw = isset( $_POST['message'] ) && is_scalar( $_POST['message'] ) ? wp_unslash( $_POST['message'] ) : '';
	$email = sanitize_email( $email_raw );
	$message = trim( sanitize_textarea_field( str_replace( array( "\r\n", "\r" ), "\n", (string) $message_raw ) ) );   // one character per line break, as the browser counts
	$product = envision_public_product_context( $product_id );
	$is_quote = 'quote' === $intent;
	$name = 'contact' === $intent ? '' : envision_enquiry_post_line( 'buyer_name', 100 );
	$company = $is_quote ? envision_enquiry_post_line( 'company', 150 ) : '';
	$phone = $is_quote ? (string) preg_replace( '/[^0-9+()\s.xX-]/', '', envision_enquiry_post_line( 'phone', 40 ) ) : '';
	$country = $is_quote ? envision_enquiry_post_line( 'country', 10 ) : '';
	$postcode = $is_quote ? strtoupper( envision_enquiry_post_line( 'postcode', 12 ) ) : '';
	$urgency = $is_quote ? envision_enquiry_post_line( 'urgency', 10 ) : '';
	$parts = $is_quote ? envision_enquiry_plain_text( 'parts', 5000 ) : '';
	$valid = is_email( $email ) && mb_strlen( $message ) <= 5000;
	if ( $is_quote ) {
		// R47-E: a quote needs only what the buyer needs (the product or a parts list), the quantity (a product's quantity box) and
		// an email. Company, phone, delivery country, postcode, timing and the business tick are optional; a value that is given
		// must still be a valid one.
		// "Given" is judged on the raw POST (an array, or text that sanitises to nothing, is given and invalid), not on the cleaned value.
		$postcode_ok = ! envision_enquiry_given( 'postcode' ) || ( '' !== $postcode && (bool) preg_match( '/^[A-Z0-9][A-Z0-9 -]{1,11}$/', $postcode ) );
		$country_ok  = ! envision_enquiry_given( 'country' ) || isset( envision_enquiry_countries()[ $country ] );
		$urgency_ok  = ! envision_enquiry_given( 'urgency' ) || isset( envision_enquiry_urgencies()[ $urgency ] );
		$text_ok     = ! envision_enquiry_given( 'company' ) || ( '' !== $company && is_scalar( $_POST['company'] ) );
		$text_ok     = $text_ok && ( ! envision_enquiry_given( 'business' ) || ( is_scalar( $_POST['business'] ) && '1' === trim( (string) $_POST['business'] ) ) );
		$text_ok     = $text_ok && ( ! envision_enquiry_given( 'phone' ) || ( '' !== $phone && is_scalar( $_POST['phone'] ) ) );
		$valid = $valid && $country_ok && $postcode_ok && $urgency_ok && $text_ok && ( $product || mb_strlen( $parts ) >= 3 )
			&& ( ! $product || envision_enquiry_quantity_ok() );
	} else {
		$valid = $valid && mb_strlen( $message ) >= 10;
	}
	if ( ! $valid ) {
		wp_safe_redirect( add_query_arg( 'enquiry_status', 'invalid', $target ) );
		exit;
	}
	$rate_key = 'envision_enquiry_' . ( is_user_logged_in() ? get_current_user_id() : hash( 'sha256', envision_enquiry_rate_subject( (string) ( $_SERVER['REMOTE_ADDR'] ?? '' ) ) ) );
	$count = (int) get_transient( $rate_key );
	if ( $count >= 4 ) {
		wp_safe_redirect( add_query_arg( 'enquiry_status', 'rate', $target ) );
		exit;
	}
	set_transient( $rate_key, $count + 1, 10 * MINUTE_IN_SECONDS );
	$quantity = envision_enquiry_quantity_ok() ? (int) $_POST['quantity'] : 1;
	$source = $product ? get_permalink( $product_id ) : ( $source_id && 'publish' === get_post_status( $source_id ) ? get_permalink( $source_id ) : home_url( '/contact-us/' ) );
	$label = array( 'quote' => 'Quote request', 'question' => 'Product question', 'contact' => 'Contact request' );
	$enquiry_id = envision_enquiry_new_id();
	// B14: keep the lead on the store before the mail, so a failed send never loses it (envision-enquiry-record.php).
	$kept = function_exists( 'envision_enquiry_record_keep' ) ? envision_enquiry_record_keep( array(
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
	) ) : 'lost';
	$recorded = 'recorded' === $kept;
	$subject = ( $recorded ? '' : '[NOT RECORDED] ' ) . '[Envision website] ' . $label[ $intent ] . ' ' . $enquiry_id . ( $product ? ': ' . wp_strip_all_tags( $product['name'] ) : '' );
	$lines = array();
	if ( ! $recorded ) {
		$lines[] = 'NOT RECORDED in the enquiry table (database insert failed). ' . ( 'spooled' === $kept ? 'A copy is spooled and will be stored on a later request.' : 'No copy is stored: this email is the only record.' );
	}
	$lines = array_merge( $lines, array(
		'Enquiry ID: ' . $enquiry_id,
		'Enquiry type: ' . $label[ $intent ],
		'Customer email: ' . $email,
	) );
	foreach ( array( 'Name' => $name, 'Company' => $company, 'Phone' => $phone ) as $field => $value ) {
		if ( '' !== $value ) {
			$lines[] = $field . ': ' . $value;
		}
	}
	$lines[] = 'Account ID: ' . ( is_user_logged_in() ? get_current_user_id() : 'guest (no account; email address not verified)' );
	$lines[] = 'Page: ' . $source;
	if ( $is_quote ) {
		$lines[] = 'Deliver to: ' . ( isset( envision_enquiry_countries()[ $country ] ) ? envision_enquiry_countries()[ $country ] : 'not given' ) . ( '' !== $postcode ? ', ' . $postcode : ( '' !== $country ? ' (no postcode given)' : '' ) );
		$lines[] = 'Urgency: ' . ( isset( envision_enquiry_urgencies()[ $urgency ] ) ? envision_enquiry_urgencies()[ $urgency ] : 'not given' );
		$lines[] = 'Business purchase: ' . ( envision_enquiry_given( 'business' ) ? 'confirmed by the buyer' : 'not stated' );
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
	$sent = wp_mail( ENVISION_ENQUIRY_MAILBOX, $subject, implode( "\n", $lines ), array( 'From: Envision Connect <' . ENVISION_ENQUIRY_MAILBOX . '>', 'Reply-To: ' . $email ) );
	if ( $sent && 'lost' === $kept ) {
		// Nothing durable holds this enquiry besides the sales email: the buyer is not told "sent" and gets no confirmation.
		$sent = false;
	}
	if ( $sent ) {
		if ( $recorded && function_exists( 'envision_enquiry_record_mail_sent' ) ) {
			envision_enquiry_record_mail_sent( $enquiry_id );
		} elseif ( 'spooled' === $kept && function_exists( 'envision_enquiry_spool_mark_mailed' ) ) {
			envision_enquiry_spool_mark_mailed( $enquiry_id );
		}
		// R25 (founder, 2 Dec 2026): the buyer gets one confirmation, only after the enquiry is accepted and mailed to sales
		// (the honeypot and the rate limit exit above, so they never reach here), once per ENQ id (envision_enquiry_confirm).
		envision_enquiry_confirm( array(
			'enquiry_id'   => $enquiry_id,
			'intent'       => $intent,
			'email'        => $email,
			'buyer_name'   => $name,
			'product_name' => $product ? wp_strip_all_tags( $product['name'] ) : '',
			'sku'          => $product ? (string) $product['sku'] : '',
			'quantity'     => $product ? $quantity : 0,
			'parts'        => $parts,
			'message'      => $message,
		), $recorded );
		// The pricing learning log counts a signed-in quote only once it is accepted and mailed (review of PR 384).
		if ( function_exists( 'envision_learning_log_enquiry' ) ) {
			envision_learning_log_enquiry();
		}
		/**
		 * An enquiry was accepted and mailed to sales. Context carries no email, name, phone or message.
		 *
		 * @param array $context enquiry_id, intent, product_id, quantity, country (GB|NL|OTHER|''), guest (bool).
		 */
		do_action( 'envision_enquiry_sent', array(
			'enquiry_id' => $enquiry_id,
			'intent'     => $intent,
			'product_id' => $product ? (int) $product['id'] : 0,
			'quantity'   => $product ? $quantity : 0,
			'country'    => $country,
			'guest'      => ! is_user_logged_in(),
		) );
	}
	wp_safe_redirect( add_query_arg( $sent ? array( 'enquiry_status' => 'sent', 'enquiry_id' => $enquiry_id ) : array( 'enquiry_status' => 'error' ), $target ) );
	exit;
}

/**
 * PRIMARY-EMAIL-RULE (fail closed): no word the visitor typed is ever written into the confirmation. A regex cannot prove that a
 * typed token carries no meaning (Codex found "PAY-100-TO1-ACME1" after every tighter rule), so the parts list is reported as
 * COUNTS only: how many lines the visitor submitted and the total of the integers they gave as quantities. Everything else the
 * email says is fixed wording, the ENQ id, and the store's own product name, SKU and the quantity integer. The visitor's name and
 * message are not used either; the team has the full text (the enquiry record).
 *
 * @return string e.g. "3 lines, 17 units in total", or '' when there is no parts list.
 */
function envision_enquiry_confirmation_parts_summary( string $parts ): string {
	$lines = 0;
	$units = 0;
	foreach ( array_slice( preg_split( '/\r\n|\r|\n/', $parts ) ?: array(), 0, 200 ) as $line ) {
		$line = trim( (string) $line );
		if ( '' === $line ) {
			continue;
		}
		++$lines;
		if ( preg_match( '/(?:^|[\s,;:])(?:x|qty|quantity)\s*[:=]?\s*([0-9]{1,6})\s*$/i', $line, $m ) ) {
			$units += (int) $m[1];
		}
	}
	if ( 0 === $lines ) {
		return '';
	}
	return $lines . ( 1 === $lines ? ' line' : ' lines' ) . ( $units > 0 ? ', ' . $units . ( 1 === $units ? ' unit' : ' units' ) . ' in total where a quantity was given' : '' );
}

/**
 * The confirmation the buyer gets after an enquiry (founder ruling R25, 2 Dec 2026). Pure: returns subject, plain text and HTML.
 * One business only (Envision Connect), repeats what the buyer submitted, says a person will reply, gives the WhatsApp number and
 * nothing else: no price, no reply-time promise, no marketing, no other business (pc-maintenance/PRIMARY-EMAIL-RULE.md).
 *
 * @param array $d enquiry_id, intent, buyer_name, product_name, sku, quantity, parts, message (all as submitted).
 * @return array subject, text, html
 */
function envision_enquiry_confirmation( array $d ): array {
	$id      = (string) ( $d['enquiry_id'] ?? '' );
	$name    = trim( (string) ( $d['buyer_name'] ?? '' ) );
	$product = trim( (string) ( $d['product_name'] ?? '' ) );
	$sku     = trim( (string) ( $d['sku'] ?? '' ) );
	$qty     = (int) ( $d['quantity'] ?? 0 );
	$parts   = trim( (string) ( $d['parts'] ?? '' ) );
	$message = trim( (string) ( $d['message'] ?? '' ) );
	$is_quote = 'quote' === ( $d['intent'] ?? '' );

	// PRIMARY-EMAIL-RULE (fail closed): this email speaks only as Envision Connect and never repeats another business or a past dealing.
	// Nothing the visitor typed is repeated: the parts list is summarised as counts and the team has the full text (the enquiry record).
	$name = '';   // the visitor's typed name is never repeated (the team has it)
	$parts_summary  = envision_enquiry_confirmation_parts_summary( $parts );   // counts only, no typed word
	$echoed_blocked = '' !== $parts || '' !== $message;   // anything typed is left to the team: say so with fixed wording
	$message        = '';

	// Each block is array( label, value, multiline ) so the plain text and the HTML are built from the same facts.
	$facts = array();
	if ( '' !== $product ) {
		$facts[] = array( 'Product', $product . ( '' !== $sku ? ' (' . $sku . ')' : '' ), false );
	}
	if ( $qty > 0 ) {
		$facts[] = array( 'Quantity', (string) $qty, false );
	}
	if ( '' !== $parts_summary ) {
		$facts[] = array( 'Parts list', $parts_summary, false );
	}
	if ( $echoed_blocked ) {
		$facts[] = array( 'Your request', 'Our team has your full request, exactly as you typed it.', false );
	}
	$promise = $is_quote
		? 'A member of our team will reply to you by email with trade pricing, availability and lead time.'
		: 'A member of our team will reply to you by email.';
	$wa_line = 'You can also reach our sales team on WhatsApp: ' . envision_whatsapp_shown();
	$wa_url  = envision_whatsapp_url();

	$text = array( '' !== $name ? 'Hello ' . $name . ',' : 'Hello,', '', 'Thank you for your enquiry to Envision Connect. Your reference is ' . $id . '.', '' );
	if ( $facts ) {
		$text[] = 'What we received:';
		foreach ( $facts as $fact ) {
			$text[] = $fact[2] ? $fact[0] . ":\n" . $fact[1] : $fact[0] . ': ' . $fact[1];
		}
		$text[] = '';
	}
	$text[] = $promise;
	$text[] = '';
	$text[] = $wa_line . ' (' . $wa_url . ')';
	$text[] = '';
	$text[] = 'Envision Connect';
	$text[] = ENVISION_ENQUIRY_MAILBOX;

	$h = function ( string $v ): string {
		return htmlspecialchars( $v, ENT_QUOTES, 'UTF-8' );
	};
	$html = '<p>' . ( '' !== $name ? 'Hello ' . $h( $name ) . ',' : 'Hello,' ) . '</p>'
		. '<p>Thank you for your enquiry to Envision Connect. Your reference is <strong>' . $h( $id ) . '</strong>.</p>';
	if ( $facts ) {
		$html .= '<p><strong>What we received:</strong></p><ul>';
		foreach ( $facts as $fact ) {
			$html .= '<li>' . $h( $fact[0] ) . ': ' . ( $fact[2] ? nl2br( $h( $fact[1] ), false ) : $h( $fact[1] ) ) . '</li>';
		}
		$html .= '</ul>';
	}
	$html .= '<p>' . $h( $promise ) . '</p>'
		. '<p>' . $h( $wa_line ) . ' (<a href="' . $h( $wa_url ) . '">' . $h( $wa_url ) . '</a>)</p>'
		. '<p>Envision Connect<br>' . $h( ENVISION_ENQUIRY_MAILBOX ) . '</p>';

	return array(
		'subject' => 'Envision Connect: we have received your enquiry ' . $id,
		'text'    => implode( "\n", $text ),
		'html'    => $html,
	);
}

/**
 * Send the confirmation once for this ENQ id, to the address the visitor typed. The row is claimed first (mail_sent 1 -> 2, one
 * atomic UPDATE), so a repeat can never send a second one; a failed send gives the claim back and is logged.
 *
 * @param array $d    see envision_enquiry_confirmation(), plus email.
 * @param bool  $recorded the enquiry row exists on the store.
 */
function envision_enquiry_confirm( array $d, bool $recorded ): bool {
	$to = (string) ( $d['email'] ?? '' );
	if ( ! is_email( $to ) ) {
		return false;
	}
	if ( $recorded && function_exists( 'envision_enquiry_record_claim_confirmation' ) ) {
		if ( ! envision_enquiry_record_claim_confirmation( (string) $d['enquiry_id'] ) ) {
			return false;   // already confirmed (or the row is not marked as mailed): never a second one
		}
	} else {
		// The enquiry row could not be stored (the lead is still in the mail to sales): the once-per-ENQ-id guard is one atomic INSERT IGNORE into the options table, and the
		// send is logged generically because there is no row to log it on.
		global $wpdb;
		$guard = 'envision_confirm_' . md5( (string) $d['enquiry_id'] );
		$won   = $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", $guard, gmdate( 'c' ) ) );
		if ( 1 !== (int) $won ) {
			return false;   // taken already (one atomic INSERT IGNORE, no expiry), or the database refused
		}
		error_log( 'envision-enquiries: confirmation sent for an enquiry with no stored row' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
	$m       = envision_enquiry_confirmation( $d );
	$prev    = null;   // WordPress reuses ONE PHPMailer object: put its AltBody back so this text can never ride on a later mail
	$altbody = function ( $mailer ) use ( $m, &$prev ) {
		$prev            = isset( $mailer->AltBody ) ? $mailer->AltBody : '';
		$mailer->AltBody = $m['text'];   // multipart/alternative: plain text plus the simple HTML
	};
	add_action( 'phpmailer_init', $altbody );
	try {
		$ok = wp_mail( $to, $m['subject'], $m['html'], array(
			'From: Envision Connect <' . ENVISION_ENQUIRY_MAILBOX . '>',
			'Reply-To: ' . ENVISION_ENQUIRY_MAILBOX,
			'Content-Type: text/html; charset=UTF-8',
		) );
	} finally {
		remove_action( 'phpmailer_init', $altbody );
		global $phpmailer;
		if ( null !== $prev && is_object( $phpmailer ) ) {
			$phpmailer->AltBody = $prev;
		}
	}
	if ( ! $ok ) {
		error_log( 'envision-enquiries: confirmation email failed' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		if ( $recorded && function_exists( 'envision_enquiry_record_release_confirmation' ) ) {
			envision_enquiry_record_release_confirmation( (string) $d['enquiry_id'] );
		}
	}
	return (bool) $ok;
}

/* The learning log (envision-nl-price.php) ran at admin_post priority 1, before validation, so rejected and rate-limited
   requests were counted. The handler now calls it after a successful send instead. */
add_action( 'init', function () {
	remove_action( 'admin_post_envision_enquiry', 'envision_learning_log_enquiry', 1 );
} );

/** A multi-line text field kept as typed (part numbers like "SFP <-> RJ45" survive): control characters removed, plain text only. */
function envision_enquiry_plain_text( string $key, int $max ): string {
	$raw = isset( $_POST[ $key ] ) && is_scalar( $_POST[ $key ] ) ? (string) wp_unslash( $_POST[ $key ] ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- checked in envision_enquiry_submit()
	$raw = wp_check_invalid_utf8( str_replace( array( "\r\n", "\r" ), "\n", $raw ), true );
	$raw = (string) preg_replace( '/[^\P{C}\n\t]/u', '', $raw );
	return mb_substr( trim( $raw ), 0, $max );
}

/** The rate-limit subject for a guest: the IPv4 address, or the /64 network of an IPv6 address. */
function envision_enquiry_rate_subject( string $ip ): string {
	if ( preg_match( '/^::ffff:(\d{1,3}(?:\.\d{1,3}){3})$/i', $ip, $m ) ) {
		return $m[1];   // an IPv4-mapped address is that IPv4 guest, not a shared IPv6 /64
	}
	$bin = filter_var( $ip, FILTER_VALIDATE_IP, FILTER_FLAG_IPV6 ) ? inet_pton( $ip ) : false;
	return false !== $bin && 16 === strlen( $bin ) ? bin2hex( substr( $bin, 0, 8 ) ) . '::/64' : $ip;
}
