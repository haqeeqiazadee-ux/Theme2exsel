<?php
/**
 * Plugin Name: Envision Meta Pixel
 * Description: Meta Pixel 2195615131023213 (ad account 1856527428814958) base code (PageView) in the head of every front-end page.
 * Founder 2026-11-11 (first pixel 1682995716744377) and 2026-11-26 (2195615131023213 added, then the first pixel removed), placed as
 * given and without a consent gate by the founder's choice (UK PECR / EU ePrivacy expect consent first: add a banner to comply).
 * Steps aside when Facebook for WooCommerce is connected, because that plugin prints its own pixel and both would count each view.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_META_PIXEL_ID = '2195615131023213';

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
 * The pixel id for this store: the option envision_meta_pixel_id, else the built-in id on envision-connect.com only.
 * Any other host gets '', whatever is stored, and nothing is printed.
 */
function envision_meta_pixel_id() {
	$id = envision_store_value( 'envision_meta_pixel_id' );
	if ( preg_match( '/^[0-9]{10,20}$/', $id ) ) {
		return $id;
	}
	$host = envision_store_host();
	return in_array( $host, array( 'envision-connect.com', 'www.envision-connect.com' ), true ) ? ENVISION_META_PIXEL_ID : '';
}

/**
 * Opening <script> tag for every pixel script. With Exsel Consent installed (security/exsel-consent) the scripts are
 * printed parked as text/plain and started by the consent script only after marketing consent, in page order, whatever
 * caching or optimisation does to them. Fail closed (ruling R2, 2 Dec 2026): without that plugin nothing starts them, so a
 * missing consent function means "no", never "run as before".
 */
function envision_meta_pixel_script_tag() {
	return '<script type="text/plain" data-xs-consent="marketing">';
}

function envision_meta_pixel_should_print() {
	if ( is_admin() || wp_doing_ajax() || wp_doing_cron() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) ) {
		return false;
	}
	if ( '' === envision_meta_pixel_id() ) {
		return false;
	}
	return ! envision_meta_pixel_yields();
}

/**
 * Whether this pixel steps aside for Facebook for WooCommerce: only on the main site. Elsewhere that plugin's settings came with
 * a copied database and never run (Exsel Consent). The one rule for the base pixel and for the events.
 */
function envision_meta_pixel_yields() {
	return in_array( envision_store_host(), array( 'envision-connect.com', 'www.envision-connect.com' ), true ) && envision_meta_pixel_fb_plugin_tracks();
}

/**
 * Whether Facebook for WooCommerce prints a pixel of its own: it is connected, or it holds a pixel id. Never fatal: any API change
 * in that plugin falls back to "it does not track", so this pixel keeps printing.
 */
function envision_meta_pixel_fb_plugin_tracks() {
	if ( '' !== trim( (string) get_option( 'wc_facebook_pixel_id', '' ) ) ) {
		return true;
	}
	if ( ! function_exists( 'facebook_for_woocommerce' ) ) {
		return false;
	}
	try {
		$fb = facebook_for_woocommerce();
		$handler = ( is_object( $fb ) && is_callable( array( $fb, 'get_connection_handler' ) ) ) ? $fb->get_connection_handler() : null;
		return is_object( $handler ) && is_callable( array( $handler, 'is_connected' ) ) && true === (bool) $handler->is_connected();
	} catch ( Throwable $e ) {
		return false;
	}
}

add_action(
	'wp_head',
	static function () {
		if ( ! envision_meta_pixel_should_print() ) {
			return;
		}
		$ids = array( envision_meta_pixel_id() ); // one id only: a second init would double-count PageView
		?>
<!-- Meta Pixel Code -->
<?php echo envision_meta_pixel_script_tag(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed markup ?>
!function(f,b,e,v,n,t,s)
{if(f.fbq)return;n=f.fbq=function(){n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)};
if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];
s.parentNode.insertBefore(t,s)}(window, document,'script',
'https://connect.facebook.net/en_US/fbevents.js');
<?php foreach ( $ids as $id ) : ?>
fbq('init', '<?php echo esc_js( $id ); ?>');
<?php endforeach; ?>
fbq('track', 'PageView');
</script>
<?php if ( false ) : // a visitor without JavaScript can never give consent, so no noscript image is printed (R2) ?>
<?php foreach ( $ids as $id ) : ?>
<noscript><img height="1" width="1" style="display:none"
src="https://www.facebook.com/tr?id=<?php echo esc_attr( $id ); ?>&ev=PageView&noscript=1"
/></noscript>
<?php endforeach; ?>
<?php endif; ?>
<!-- End Meta Pixel Code -->
		<?php
	},
	1
);

/*
 * ---------------------------------------------------------------------------------------------------------------- events
 * Founder 2026-11-11: track every activity the pixel can see. Standard events: ViewContent, Search, AddToCart,
 * InitiateCheckout, AddPaymentInfo, Purchase, CompleteRegistration, Lead, Contact; custom: ViewCategory.
 *
 * Cache safety: guest pages are page-cached, so a page only prints what is the same for every guest (product id, name,
 * category). Prices (trade prices, shown only to signed-in buyers) go into an event only for a signed-in user, whose pages
 * are not shared. Events that belong to one visitor (an add to basket, a new account, an enquiry sent) are queued in a
 * short-lived first-party cookie by the server and fired by the browser on the next page, so they never enter a cached page.
 * Every event carries an eventID, ready for Conversions API de-duplication. No personal data is sent (no advanced matching).
 */
const ENVISION_META_PIXEL_QUEUE = 'envision_fbq';

/**
 * One product as Meta content: id = SKU (else the post id), the store's catalogue key (UPI contract section 6, the same ID as
 * the Meta catalogue's retailer_id). $fallback_id is the Woo product ID to use when the product no longer exists (an order line
 * whose product was deleted), so Meta never gets an empty ID; '' only when there is no product and no fallback.
 */
function envision_meta_pixel_content_id( $product, $fallback_id = 0 ) {
	if ( ! $product instanceof WC_Product ) {
		return absint( $fallback_id ) > 0 ? (string) absint( $fallback_id ) : '';
	}
	$sku = (string) $product->get_sku();
	return '' !== $sku ? $sku : (string) $product->get_id();
}

function envision_meta_pixel_category( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return '';
	}
	$terms = get_the_terms( $product->get_parent_id() ? $product->get_parent_id() : $product->get_id(), 'product_cat' );
	return ( is_array( $terms ) && $terms ) ? html_entity_decode( $terms[0]->name, ENT_QUOTES, 'UTF-8' ) : '';
}

/** A price may go into an event only for a signed-in buyer (guests never see prices, and guest pages are cached). */
function envision_meta_pixel_price_ok() {
	// prices are public since 2026-11-11, so an event may carry the price whenever the store shows it
	return function_exists( 'theme2exsel_show_prices' ) ? (bool) theme2exsel_show_prices() : is_user_logged_in();
}

/** Queue an event in the visitor's own cookie; the browser fires it on the next page and clears it. */
function envision_meta_pixel_queue( $event, array $params, $custom = false ) {
	if ( headers_sent() || ! envision_meta_pixel_should_print_events() ) {
		return;
	}
	// Marketing cookie: only with the visitor's marketing consent (Exsel Consent, security/exsel-consent, 2026-11-14).
	// Fail closed (R2): a missing consent function means "no".
	if ( ! function_exists( 'exsel_consent_allows' ) || ! exsel_consent_allows( 'marketing' ) ) {
		return;
	}
	$raw   = isset( $_COOKIE[ ENVISION_META_PIXEL_QUEUE ] ) ? (string) wp_unslash( $_COOKIE[ ENVISION_META_PIXEL_QUEUE ] ) : '';
	$queue = json_decode( base64_decode( $raw, true ) ?: '[]', true );
	$queue = is_array( $queue ) ? array_slice( $queue, -9 ) : array();
	$queue[] = array( 'e' => (string) $event, 'c' => (bool) $custom, 'p' => $params, 'id' => wp_generate_uuid4() );
	$value = base64_encode( wp_json_encode( $queue ) );
	if ( strlen( $value ) > 3500 ) {
		return;
	}
	$_COOKIE[ ENVISION_META_PIXEL_QUEUE ] = $value;
	// path "/" exactly as the browser clears it, so a queued event can never outlive its one firing
	setcookie( ENVISION_META_PIXEL_QUEUE, $value, array( 'expires' => time() + 600, 'path' => '/', 'secure' => is_ssl(), 'httponly' => false, 'samesite' => 'Lax' ) );
}

/*
 * Lead: queued by the enquiry handler's own successful redirect (envision-enquiries.php sends enquiry_status=sent only after the
 * message is accepted), one event per accepted submission - not by anyone loading a ?enquiry_status=sent address.
 */
add_filter(
	'wp_redirect',
	static function ( $location ) {
		$action = isset( $_POST['action'] ) ? sanitize_key( wp_unslash( $_POST['action'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification -- the handler verified its nonce
		if ( 'envision_enquiry' === $action && empty( $GLOBALS['envision_enquiry_trap'] ) && false !== strpos( (string) $location, 'enquiry_status=sent' ) ) {
			$intent = isset( $_POST['intent'] ) ? sanitize_key( wp_unslash( $_POST['intent'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
			envision_meta_pixel_queue( 'Lead', array( 'content_name' => 'question' === $intent ? 'Product question' : 'Trade enquiry' ) );
		}
		return $location;
	},
	10
);

/** Events print only where the base pixel prints (front end, and not while Facebook for WooCommerce runs its own). */
function envision_meta_pixel_should_print_events() {
	// admin-post.php (the enquiry form's handler) counts as admin, yet it is a visitor's own submission: it may queue a Lead
	$admin_post = 'admin-post.php' === basename( (string) ( $_SERVER['SCRIPT_NAME'] ?? '' ) );
	return ( ! is_admin() || wp_doing_ajax() || $admin_post ) && '' !== envision_meta_pixel_id() && ! envision_meta_pixel_yields();
}

/* AddToCart: every add (product-page form, AJAX, express buttons) passes through this hook. */
add_action(
	'woocommerce_add_to_cart',
	static function ( $cart_item_key, $product_id, $quantity, $variation_id ) {
		$product = wc_get_product( $variation_id ? $variation_id : $product_id );
		if ( ! $product ) {
			return;
		}
		$params = array( 'content_ids' => array( envision_meta_pixel_content_id( $product ) ), 'content_type' => 'product',
			'content_name' => wp_strip_all_tags( $product->get_name() ), 'contents' => array( array( 'id' => envision_meta_pixel_content_id( $product ), 'quantity' => (int) $quantity ) ),
			'num_items' => (int) $quantity );
		if ( envision_meta_pixel_price_ok() && '' !== (string) $product->get_price() ) {
			$params += array( 'value' => round( (float) $product->get_price() * (int) $quantity, 2 ), 'currency' => get_woocommerce_currency() );
		}
		envision_meta_pixel_queue( 'AddToCart', $params );
	},
	30,
	4
);

/* CompleteRegistration: a new customer account, from the account page or checkout. */
add_action(
	'woocommerce_created_customer',
	static function () {
		envision_meta_pixel_queue( 'CompleteRegistration', array( 'status' => true, 'content_name' => 'Trade account' ) );
	}
);

/* Lead: a trade enquiry or product question was sent (the enquiry handler returns with enquiry_status=sent). */
function envision_meta_pixel_page_events() {
	$events = array();
	if ( function_exists( 'is_product' ) && is_product() ) {
		$product = wc_get_product( get_queried_object_id() );
		if ( $product ) {
			$p = array( 'content_ids' => array( envision_meta_pixel_content_id( $product ) ), 'content_type' => 'product',
				'content_name' => wp_strip_all_tags( $product->get_name() ), 'content_category' => envision_meta_pixel_category( $product ) );
			if ( envision_meta_pixel_price_ok() && '' !== (string) $product->get_price() ) {
				$p += array( 'value' => round( (float) $product->get_price(), 2 ), 'currency' => get_woocommerce_currency() );
			}
			$events[] = array( 'ViewContent', $p, false );
		}
	} elseif ( function_exists( 'is_product_taxonomy' ) && is_product_taxonomy() ) {
		$term = get_queried_object();
		if ( $term instanceof WP_Term ) {
			$events[] = array( 'ViewCategory', array( 'content_category' => html_entity_decode( $term->name, ENT_QUOTES, 'UTF-8' ), 'content_type' => 'product_group' ), true );
		}
	} elseif ( is_search() ) {
		$events[] = array( 'Search', array( 'search_string' => mb_substr( wp_strip_all_tags( get_search_query( false ) ), 0, 100 ), 'content_type' => 'product' ), false );
	}
	if ( function_exists( 'is_checkout' ) && is_checkout() && ! is_wc_endpoint_url( 'order-received' ) && ! is_wc_endpoint_url( 'order-pay' ) && WC()->cart && ! WC()->cart->is_empty()
		&& envision_meta_pixel_private_page() ) {
		$ids = array();
		$qty = 0;
		foreach ( WC()->cart->get_cart() as $item ) {
			$ids[] = envision_meta_pixel_content_id( $item['data'] ?? null );
			$qty  += (int) ( $item['quantity'] ?? 0 );
		}
		$events[] = array( 'InitiateCheckout', array( 'content_ids' => array_values( array_filter( $ids ) ), 'content_type' => 'product', 'num_items' => $qty,
			'value' => round( (float) WC()->cart->get_total( 'edit' ), 2 ), 'currency' => get_woocommerce_currency() ), false );
	}
	return $events;
}

/**
 * A page that carries one buyer's basket or order (checkout, thank-you): only for a signed-in buyer (guests cannot buy here),
 * and marked uncacheable for WordPress, WooCommerce and LiteSpeed alike, so its event values can never be served to anyone else.
 */
function envision_meta_pixel_private_page() {
	if ( ! is_user_logged_in() ) {
		return false;
	}
	if ( ! defined( 'DONOTCACHEPAGE' ) ) {
		define( 'DONOTCACHEPAGE', true );
	}
	do_action( 'litespeed_control_set_nocache', 'envision pixel: per-buyer checkout data' );
	if ( function_exists( 'wc_nocache_headers' ) && ! headers_sent() ) {
		wc_nocache_headers();
	}
	return true;
}

/*
 * Purchase: on the order's thank-you page, with the order's own total and lines. Its eventID is the order number, so a reload
 * or a second visit to the page is de-duplicated by Meta instead of being suppressed here (marking the order before the browser
 * has fired the event could lose it). Paid, processing, completed and on-hold (bank transfer) orders count; pending, failed,
 * cancelled and refunded ones do not.
 */
function envision_meta_pixel_purchase_event() {
	if ( ! function_exists( 'is_wc_endpoint_url' ) || ! is_wc_endpoint_url( 'order-received' ) ) {
		return null;
	}
	$order_id = absint( get_query_var( 'order-received' ) );
	$order    = $order_id ? wc_get_order( $order_id ) : null;
	$key      = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
	if ( ! $order || ! hash_equals( (string) $order->get_order_key(), $key ) || ! $order->has_status( array( 'processing', 'completed', 'on-hold' ) )
		|| ! envision_meta_pixel_private_page() ) {
		return null;
	}
	$contents = array();
	foreach ( $order->get_items() as $item ) {
		// WooCommerce reports product ID 0 once the product post is gone, so the fallback reads the line's stored _product_id, which
		// survives the delete. A line with no ID at all is left out rather than sent as '' or '0'.
		$id = envision_meta_pixel_content_id( $item->get_product(), $item->get_product_id() ?: wc_get_order_item_meta( $item->get_id(), '_product_id', true ) );
		if ( '' !== $id ) {
			$contents[] = array( 'id' => $id, 'quantity' => (int) $item->get_quantity() );
		}
	}
	return array( 'Purchase', array( 'content_ids' => wp_list_pluck( $contents, 'id' ), 'contents' => $contents, 'content_type' => 'product',
		'num_items' => array_sum( wp_list_pluck( $contents, 'quantity' ) ), 'value' => round( (float) $order->get_total(), 2 ),
		'currency' => $order->get_currency() ), false, 'order-' . $order->get_id() );
}

add_action(
	'wp_head',
	static function () {
		if ( ! envision_meta_pixel_should_print() ) {
			return;
		}
		$events = envision_meta_pixel_page_events();
		$purchase = envision_meta_pixel_purchase_event();
		if ( $purchase ) {
			$events[] = $purchase;
		}
		// One eventID per occurrence, made in the browser (a cached page is shared, so the server cannot mint one per view);
		// Purchase keeps its order-number id.
		$lines = 'window.envFbqId=window.envFbqId||function(p){return p+"-"+((window.crypto&&crypto.randomUUID)?crypto.randomUUID():(Date.now().toString(36)+Math.random().toString(36).slice(2)));};' . "\n";
		foreach ( $events as $ev ) {
			$id     = isset( $ev[3] ) ? wp_json_encode( (string) $ev[3] ) : 'envFbqId(' . wp_json_encode( strtolower( $ev[0] ) ) . ')';
			$lines .= 'fbq(' . wp_json_encode( $ev[2] ? 'trackCustom' : 'track' ) . ',' . wp_json_encode( $ev[0] ) . ',' . wp_json_encode( $ev[1] ) . ',{eventID:' . $id . "});\n";
		}
		echo envision_meta_pixel_script_tag() . "\n" . $lines . "</script>\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_json_encode
	},
	2
);

/*
 * Browser side: fire the queued events (AddToCart, CompleteRegistration, Lead), also right after an AJAX add to basket, which
 * does not reload the page; AddPaymentInfo when an order is placed (again after a checkout error); Contact on any e-mail, phone,
 * contact or enquiry link.
 */
add_action(
	'wp_footer',
	static function () {
		if ( ! envision_meta_pixel_should_print() ) {
			return;
		}
		?>
<?php echo envision_meta_pixel_script_tag(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed markup ?>
(function(){
	if (typeof fbq !== 'function') { return; }
	var Q = <?php echo wp_json_encode( ENVISION_META_PIXEL_QUEUE ); ?>;
	var uid = window.envFbqId || function (p) { return p + '-' + Date.now().toString(36) + Math.random().toString(36).slice(2); };
	function flush() {
		var m = document.cookie.match(new RegExp('(?:^|; )' + Q + '=([^;]*)'));
		if (!m) { return; }
		var list = [];
		try { list = JSON.parse(atob(decodeURIComponent(m[1]))) || []; } catch (e) { list = []; }
		document.cookie = Q + '=; Max-Age=0; path=/; SameSite=Lax';
		list.forEach(function (ev) {
			if (!ev || !ev.e) { return; }
			fbq(ev.c ? 'trackCustom' : 'track', ev.e, ev.p || {}, { eventID: ev.id });
		});
	}
	flush();
	if (window.jQuery) {
		jQuery(document.body).on('added_to_cart', function () { setTimeout(flush, 50); });
		var paid = false;
		jQuery('form.checkout').on('checkout_place_order', function () {
			if (!paid) { paid = true; var m = jQuery('input[name="payment_method"]:checked').val() || ''; fbq('track', 'AddPaymentInfo', { payment_type: m }, { eventID: uid('addpaymentinfo') }); }
			return true;
		});
		jQuery(document.body).on('checkout_error', function () { paid = false; });   // a corrected attempt counts again
	}
	var contacted = false;
	document.addEventListener('click', function (e) {
		var a = e.target && e.target.closest ? e.target.closest('a[href^="mailto:"], a[href^="tel:"], a[href*="/contact-us"], a[href*="/trade-enquiry"]') : null;
		if (a && !contacted) { contacted = true; var h = a.getAttribute('href') || ''; fbq('track', 'Contact', { content_name: /^mailto:/.test(h) ? 'email' : (/^tel:/.test(h) ? 'phone' : 'contact page') }, { eventID: uid('contact') }); }
	}, true);
})();
</script>
		<?php
	},
	99
);
