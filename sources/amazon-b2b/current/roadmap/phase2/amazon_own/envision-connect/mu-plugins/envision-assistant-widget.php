<?php
/**
 * Plugin Name: Envision assistant widget
 * Description: Plan P3: the storefront's chat panel and search-bar entry for the Envision assistant. Turns the theme's
 *              automated helper into the assistant's front door, behind a staff-first switch.
 *
 * Built on (nothing here re-implements them):
 *  - The panel: theme2exsel's own helper (inc/assistant.php theme2exsel_assistant_panel_html(), bound by the "automated
 *    helper" part of assets/js/theme.js). envision-assistant-widget.js takes over that form's submit and sends the
 *    question to the assistant; when the assistant cannot answer, the theme's local answer runs as before. On a page
 *    whose template has no helper slot (product and catalogue pages) the same theme markup is offered in a <template>.
 *  - The routes: envision-assistant-bridge.php (t2x-assistant/v1 /session, /turn, /order/*, /cart/confirm, /forget) with
 *    its session cookie, CSRF token, origin and rate checks. This file adds one route, /cards, on the same gate.
 *  - Card facts: the bridge's t2x_bridge_live_facts() (the theme's uniform price view, stock as a band, minimum order),
 *    t2x_bridge_public_product(), t2x_bridge_live_ids() and t2x_bridge_prime_page(): what the product page shows to the
 *    viewer who asks, never a count, a cost or a supplier.
 *  - Asset loading: the pattern of envision-enquiries.php (a script beside the plugin, versioned by its mtime).
 *  - Order tracking links: Envision_DHL_Tracking::LINK (envision-dhl-tracking.php).
 *
 * The theme itself keeps its helper endpoint closed (theme2exsel_assistant_endpoint() returns ''), because a remote
 * answer cannot pass the theme's per-locale content gate. This store-specific plugin is the deliberate, switchable
 * exception for envision-connect.com (one locale, plan v4.2 P3): every assistant answer is labelled as AI in the panel.
 *
 * Switch: option t2x_widget_mode (or constant T2X_WIDGET_MODE): "off" (default), "staff" (only signed-in shop managers
 * see it; their pages are never served from the public cache) or "on" (every visitor). The page HTML this adds is the
 * same for every visitor and holds nothing personal; the script fetches the session and the answers (never cached).
 * Kill switch: set the mode to "off", or define( 'T2X_BRIDGE_OFF', true ) to remove the routes as well.
 *
 * Contract added here:
 *   POST /wp-json/t2x-assistant/v1/cards  {"ids":[1-6 product ids]}  with the session cookie and X-T2X-CSRF, as /turn.
 *   200 {"cards":[{id,title,url,image,price_label,purchasable,stock:none|low|ok,moq}],"missing":[ids]}.
 *
 * Tests: qa/envision-connect/test_assistant_widget.php (this file) and test_assistant_widget.js (the script).
 */

defined( 'ABSPATH' ) || exit;

const T2X_WIDGET_CARD_MAX   = 6;
const T2X_WIDGET_TITLE_MAX  = 200;
const T2X_WIDGET_SCRIPT     = 'envision-assistant-widget.js';
const T2X_WIDGET_THEME_HAND = 'theme2exsel';
const T2X_WIDGET_OCR_DIR    = 'envision-assistant-ocr';   // the OCR library's files, beside this plugin (scripts/t2x_envision/fetch_ocr_vendor.py)
const T2X_WIDGET_MEDIA_MAX_BODY   = 2000000;   // bytes of one /media request
const T2X_WIDGET_MEDIA_MAX_B64    = 1400000;   // the service's own limit on data_b64 (about 1 MB of audio)
const T2X_WIDGET_MEDIA_IP_1M      = 10;        // voice notes a minute from one IP
const T2X_WIDGET_MEDIA_SESSION_1H = 30;        // voice notes an hour in one session
const T2X_WIDGET_MEDIA_MIMES      = array( 'audio/webm', 'audio/ogg', 'audio/mp4', 'audio/mpeg', 'audio/wav' );

/* ---- 1. pure helpers (no WordPress state) ---- */

/** The switch value as one of off | staff | on; anything else is off. */
function t2x_widget_mode_value( $raw ): string {
	return in_array( $raw, array( 'staff', 'on' ), true ) ? $raw : 'off';
}

/** Who sees the widget: everyone when on, shop managers only when staff. */
function t2x_widget_visible( string $mode, bool $is_staff ): bool {
	return 'on' === $mode || ( 'staff' === $mode && $is_staff );
}

/** The ids of a /cards request as the bridge's own id list ("1,2,3"), or '' when the value is not 1-6 positive integers. */
function t2x_widget_ids_csv( $raw ): string {
	if ( ! is_array( $raw ) || array() === $raw || count( $raw ) > T2X_WIDGET_CARD_MAX ) {
		return '';
	}
	$parts = array();
	foreach ( $raw as $v ) {
		if ( ! is_int( $v ) || $v <= 0 ) {
			return '';
		}
		$parts[] = (string) $v;
	}
	return implode( ',', $parts );
}

/** Plain one-line text of at most $max characters. */
function t2x_widget_text( string $raw, int $max ): string {
	$text = trim( (string) preg_replace( '/\s+/u', ' ', html_entity_decode( strip_tags( $raw ), ENT_QUOTES, 'UTF-8' ) ) );
	return 1 === preg_match( '/^.{0,' . max( 0, $max ) . '}/us', $text, $m ) ? $m[0] : '';   // whole characters; '' when not valid UTF-8
}

/**
 * One card: the product's name, page and thumbnail with the bridge's live record ($live, t2x_bridge_live_record keys).
 * Fixed keys; the price is the page's own line or '' for "Price on enquiry".
 */
function t2x_widget_card( array $f, array $live ): array {
	$display = is_array( $live['price_display'] ?? null ) ? $live['price_display'] : null;
	$band    = (string) ( $live['in_stock_qty_band'] ?? '' );
	return array(
		'id'          => (int) ( $live['id'] ?? 0 ),
		'title'       => t2x_widget_text( (string) ( $f['title'] ?? '' ), T2X_WIDGET_TITLE_MAX ),
		'url'         => (string) ( $f['url'] ?? '' ),
		'image'       => (string) ( $f['image'] ?? '' ),
		'price_label' => null !== $display ? t2x_widget_text( (string) ( $display['label'] ?? '' ), 120 ) : '',
		'purchasable' => true === ( $live['purchasable'] ?? false ),
		'stock'       => in_array( $band, array( 'none', 'low', 'ok' ), true ) ? $band : 'none',
		'moq'         => max( 1, (int) ( $live['moq'] ?? 1 ) ),
	);
}

/**
 * A /media request body as the assistant service takes it: {"kind":"audio","mime":<base type>,"data_b64":<base64>}.
 * Returns [problem, body]: problem is '' and body the JSON to forward, or problem names the refusal
 * (empty, too_large, not_json_object, bad_kind, bad_mime, bad_data) and body is ''.
 */
function t2x_widget_media_body( string $raw ): array {
	if ( '' === $raw ) {
		return array( 'empty', '' );
	}
	if ( strlen( $raw ) > T2X_WIDGET_MEDIA_MAX_BODY ) {
		return array( 'too_large', '' );
	}
	$d = json_decode( $raw, true );
	if ( ! is_array( $d ) || ( array() !== $d && array_keys( $d ) === range( 0, count( $d ) - 1 ) ) ) {   // a JSON list is not an object
		return array( 'not_json_object', '' );
	}
	if ( array( 'data_b64', 'kind', 'mime' ) !== t2x_widget_sorted_keys( $d ) || 'audio' !== $d['kind'] ) {
		return array( 'bad_kind', '' );
	}
	$mime = is_string( $d['mime'] ) ? strtolower( trim( explode( ';', $d['mime'] )[0] ) ) : '';
	if ( ! in_array( $mime, T2X_WIDGET_MEDIA_MIMES, true ) ) {
		return array( 'bad_mime', '' );
	}
	$b64  = is_string( $d['data_b64'] ) ? $d['data_b64'] : '';
	$core = rtrim( $b64, '=' );
	$len  = strlen( $b64 );
	if ( $len < 1 || $len > T2X_WIDGET_MEDIA_MAX_B64 || 0 !== $len % 4 || $len - strlen( $core ) > 2 || '' === $core
		|| strlen( $core ) !== strspn( $core, 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/' ) ) {
		return array( 'bad_data', '' );
	}
	return array( '', (string) json_encode( array( 'kind' => 'audio', 'mime' => $mime, 'data_b64' => $b64 ) ) );
}

/** The keys of an array, sorted, as a list. */
function t2x_widget_sorted_keys( array $a ): array {
	$k = array_map( 'strval', array_keys( $a ) );
	sort( $k );
	return $k;
}

/** What the browser gets for a /media answer of the service: [status, body]. Only a transcript ever leaves. */
function t2x_widget_media_answer( int $status, $data ): array {
	if ( 200 === $status && is_array( $data ) && is_string( $data['text'] ?? null ) ) {
		return array( 200, array( 'text' => t2x_widget_text( $data['text'], 500 ) ) );
	}
	if ( 429 === $status ) {
		return array( 429, array( 'code' => 't2x_media_rate', 'message' => 'Too many voice notes. Please type your question.' ) );
	}
	return array( 502, array( 'code' => 't2x_media_failed', 'message' => 'We could not turn that into text. Please type your question.' ) );
}

/**
 * The bridge can serve the widget. Its functions exist even when T2X_BRIDGE_OFF returned early (PHP declares a file's
 * top-level functions before running it), so the kill switch and the bridge's constants are checked by name.
 */
function t2x_widget_ready_value( bool $bridge_off, bool $has_constants, bool $has_functions, bool $secret_ok, bool $url_ok ): bool {
	return ! $bridge_off && $has_constants && $has_functions && $secret_ok && $url_ok;
}

/** The widget's styles: additions to the theme's .as panel and its search form (theme.css custom properties). */
function t2x_widget_css(): string {
	return '.t2xw-ans{white-space:pre-wrap}'
		. '.t2xw-ref,.t2xw-src{margin-left:4px;font-size:var(--fs-0)}'
		. '.t2xw-wait{font-style:italic}'
		. '.t2xw-cards{list-style:none;margin:0 0 var(--s-2);padding:0}'
		. '.t2xw-cards li{border-top:1px solid var(--div);padding:8px 0}'
		. '.as a.t2xw-card{display:flex;gap:10px;align-items:center;color:var(--ink);text-decoration:none}'
		. '.t2xw-card img{flex:0 0 56px;width:56px;height:56px;object-fit:contain;background:#fff;border:1px solid var(--div);border-radius:var(--r-s)}'
		. '.t2xw-card__t{min-width:0}.t2xw-card__t b{display:block;overflow-wrap:anywhere}.t2xw-card__t small{display:block;color:var(--muted-aa)}'
		. '.t2xw-acts{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:6px}'
		. '.t2xw-acts input,.t2xw-order input{min-height:40px;border:1.5px solid var(--line-strong);border-radius:var(--r-s);padding:0 8px;font:inherit;font-size:16px;color:var(--ink);background:var(--surface)}'
		. '.t2xw-acts input{width:72px}'
		. '.t2xw .btn,.as__row .t2xw-cam{width:auto;min-height:40px;padding:0 12px}'
		. '.as__row .t2xw-cam{flex:0 0 auto;min-height:var(--tap)}'
		. '.t2xw-order{display:grid;gap:8px;margin:0 0 var(--s-2)}'
		. '.t2xw-order label{display:grid;gap:4px;font:700 var(--fs-0)/1.3 var(--body);color:var(--ink-2)}'
		. '.t2xw-order .btn{justify-self:start}'
		. '.t2xw-clear{margin-left:12px;padding:0;border:0;background:none;color:var(--link);font:inherit;text-decoration:underline;cursor:pointer}'
		. '.hd__search button.t2xw-ask{flex:0 0 auto;width:auto;padding:0 12px;border-left:1px solid var(--line);background:#fff;color:var(--link);font:700 var(--fs-0)/1 var(--body);white-space:nowrap}'
		. '.hd__search button.t2xw-ask:hover{background:#fff;text-decoration:underline}'
		. '.as__row .t2xw-mic{flex:0 0 auto;width:auto;min-height:var(--tap);padding:0 12px}'
		// With Photo and Speak beside Ask, the question box keeps the full width of the panel and the buttons sit under it.
		. '.as.t2xw-on .as__row{flex-wrap:wrap}.as.t2xw-on .as__row input{flex:1 1 100%}.as.t2xw-on .as__row .btn{flex:1 1 auto}'
		. '.as__row .t2xw-mic[aria-pressed="true"]{background:var(--ink);color:#fff;border-color:var(--ink)}'
		. '.t2xw-sa{margin:0 0 var(--s-4);padding:var(--s-3) var(--s-4);border:1px solid var(--line);border-left:4px solid var(--link);border-radius:var(--r);background:var(--surface)}'
		. '.t2xw-sa p{margin:0 0 var(--s-2)}.t2xw-sa .btn{width:auto;min-height:40px;padding:0 12px}'
		. '.t2xw-sa__l{list-style:none;margin:0 0 var(--s-2);padding:0}.t2xw-sa__l li{padding:2px 0}'
		// The panel with the assistant in it: every part keeps its height, the answers get the room, and the panel itself
		// scrolls when the window is too short (found live 2026-11-17: the form spilled below a 583 px panel).
		// Never taller than the room above its bottom offset (theme.css: 72 px, or the sticky bar + 72 px under 1100 px),
		// so the head and its close button stay on screen (Codex, PR 320); the phone bottom sheet keeps the theme's 85vh.
		. '.as.t2xw-on{max-height:min(78vh,680px,calc(100vh - 88px));overflow-y:auto;overscroll-behavior:contain}'
		. '@media (max-width:1099px){body:has(.sticky) .as.t2xw-on{max-height:min(78vh,680px,calc(100vh - var(--bar-h) - 88px))}}'
		. '@media (max-width:767px){.as.t2xw-on,body:has(.sticky) .as.t2xw-on{max-height:85vh}}'
		. '.as.t2xw-on>*{flex-shrink:0}'
		. '.as.t2xw-on .as__head{position:sticky;top:0;z-index:1;background:var(--surface)}'   // the close button stays reachable when the panel scrolls
		. '.as.t2xw-on .as__disc:not(.t2xw-disc){display:none}'            // our line replaces the theme's; "Ask a person" stays in the foot
		. '.as.t2xw-talk .as__intents{display:none}'                       // the shortcut chips make way once a conversation is on
		. '.as.t2xw-talk .as__log{flex:1 1 auto;min-height:min(38vh,260px)}';
}

/* ---- 2. WordPress glue ---- */

function t2x_widget_mode(): string {
	return t2x_widget_mode_value( defined( 'T2X_WIDGET_MODE' ) ? T2X_WIDGET_MODE : get_option( 't2x_widget_mode', 'off' ) );
}

/** The bridge is loaded and its assistant routes exist (same condition as the bridge's own route registration). */
function t2x_widget_bridge_ready(): bool {
	$off  = defined( 'T2X_BRIDGE_OFF' ) && T2X_BRIDGE_OFF;
	$cons = defined( 'T2X_BRIDGE_TURN_IP_1M' );
	$fns  = function_exists( 't2x_bridge_session_gate' ) && function_exists( 't2x_bridge_live_facts' );
	if ( $off || ! $cons || ! $fns ) {
		return false;
	}
	return t2x_widget_ready_value( $off, $cons, $fns, t2x_bridge_secret_ok( t2x_bridge_assertion_secret() ), t2x_bridge_upstream_ok( t2x_bridge_assistant_url() ) );
}

/** This front-end request shows the widget: switch, bridge, the theme's helper and a human route (the helper's own rule). */
function t2x_widget_active(): bool {
	return ! is_admin() && t2x_widget_bridge_ready()
		&& function_exists( 'theme2exsel_assistant_panel_html' ) && function_exists( 'theme2exsel_has_human_route' ) && theme2exsel_has_human_route()
		&& t2x_widget_visible( t2x_widget_mode(), is_user_logged_in() && current_user_can( 'manage_woocommerce' ) );
}

/** What the script needs to know. The same for every visitor: nothing personal, safe in a cached page. */
function t2x_widget_config(): array {
	return array(
		'base'      => untrailingslashit( (string) wp_parse_url( rest_url( 't2x-assistant/v1' ), PHP_URL_PATH ) ),
		'nonce_url' => admin_url( 'admin-ajax.php?action=rest-nonce' ),
		'enquiry'   => home_url( '/trade-enquiry/' ),
		'search'    => home_url( '/?post_type=product&s=' ),
		'currency'  => function_exists( 'get_woocommerce_currency_symbol' ) ? html_entity_decode( (string) get_woocommerce_currency_symbol(), ENT_QUOTES, 'UTF-8' ) : '',
		'dhl_link'  => class_exists( 'Envision_DHL_Tracking' ) ? Envision_DHL_Tracking::LINK : '',
		'voice'     => t2x_widget_voice_on(),
		'ocr'       => is_readable( __DIR__ . '/' . T2X_WIDGET_OCR_DIR . '/tesseract.min.js' ) ? content_url( '/mu-plugins/' . T2X_WIDGET_OCR_DIR ) : '',
	);
}

/** Dictation is its own switch (option t2x_widget_voice = "on"): the site must also allow the microphone to its own pages. */
function t2x_widget_voice_on(): bool {
	return 'on' === ( defined( 'T2X_WIDGET_VOICE' ) ? T2X_WIDGET_VOICE : get_option( 't2x_widget_voice', 'off' ) );
}

/**
 * POST /t2x-assistant/v1/media {kind:"audio", mime, data_b64}: one short voice note, forwarded to the assistant service's
 * speech-to-text (<assistant URL with its final /turn replaced by /media>, same signed assertion as a turn). Same gate
 * as /turn plus its own per-IP and per-session limits. The answer is the transcript only; the note itself is not kept here.
 */
function t2x_widget_media( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xm1m', T2X_WIDGET_MEDIA_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$rate = t2x_bridge_rate_refusal( 't2xm1h', HOUR_IN_SECONDS, T2X_WIDGET_MEDIA_SESSION_1H, t2x_bridge_rl_subject( $s['rec'], $s['skey'] ), 'Too many voice notes in this session. Please type your question.' );
	if ( null !== $rate ) {
		return $rate;
	}
	list( $bad, $body ) = t2x_widget_media_body( (string) $request->get_body() );
	if ( '' !== $bad ) {
		return t2x_bridge_error( 't2x_media_' . $bad, 'Send one short voice note (30 seconds at most).', 'too_large' === $bad ? 413 : 400 );
	}
	$url = t2x_bridge_sibling_url( t2x_bridge_assistant_url(), 'media' );
	if ( '' === $url ) {
		return t2x_bridge_error( 't2x_upstream', 'The assistant is not available just now.', 502 );
	}
	t2x_bridge_touch( $s );
	$out = t2x_bridge_forward( $url, $body, $s );
	if ( ! is_array( $out ) ) {
		return $out;
	}
	list( $status, $answer ) = t2x_widget_media_answer( (int) $out[0], $out[1] );
	return 200 === $status ? t2x_bridge_response( $answer ) : t2x_bridge_error( $answer['code'], $answer['message'], $status );
}

add_action( 'wp_enqueue_scripts', function () {
	$path = __DIR__ . '/' . T2X_WIDGET_SCRIPT;
	if ( ! t2x_widget_active() || ! is_readable( $path ) ) {
		return;
	}
	wp_enqueue_script( 'envision-assistant-widget', content_url( '/mu-plugins/' . T2X_WIDGET_SCRIPT ), array( T2X_WIDGET_THEME_HAND ), (string) filemtime( $path ), array( 'in_footer' => true, 'strategy' => 'defer' ) );
	wp_add_inline_script( 'envision-assistant-widget', 'window.T2X_WIDGET = ' . wp_json_encode( t2x_widget_config() ) . ';', 'before' );
	wp_add_inline_style( T2X_WIDGET_THEME_HAND, t2x_widget_css() );
}, 20 );

/** The theme's helper markup for a page that has no helper slot; the script uses it only when the slot is missing. */
add_action( 'wp_footer', function () {
	if ( ! t2x_widget_active() ) {
		return;
	}
	echo '<template id="t2xw-panel">' . theme2exsel_assistant_panel_html( 'page' ) . '</template>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the theme's builder.
}, 5 );

/**
 * POST /t2x-assistant/v1/cards {ids}: the cards of an answer's products, as the visitor who asks sees those products.
 * Same gate as /turn (session cookie, CSRF token, origin, per-IP rate); unknown or unpublished ids are listed in "missing".
 */
function t2x_widget_cards( $request ) {
	$s = t2x_bridge_session_gate( $request, 't2xc1m', T2X_BRIDGE_TURN_IP_1M );
	if ( ! is_array( $s ) ) {
		return $s;
	}
	$in = t2x_bridge_tool_body( $request );
	if ( ! is_array( $in ) ) {
		return $in;
	}
	$csv = t2x_widget_ids_csv( $in['ids'] ?? null );
	$ids = '' !== $csv ? t2x_bridge_live_ids( $csv ) : null;
	if ( null === $ids ) {
		return t2x_bridge_error( 't2x_bad_ids', 'ids is required: 1-6 product ids.', 400 );
	}
	t2x_bridge_touch( $s );
	t2x_bridge_prime_page( $ids );
	$now = time();
	// The same view /live gives the service for this visitor: a trade customer's own prices and country, else a guest's.
	return t2x_bridge_as_customer( (int) $s['uid'], static function ( bool $trade ) use ( $ids, $now ) {
		$cards   = array();
		$missing = array();
		foreach ( $ids as $id ) {
			$p = t2x_bridge_public_product( $id );
			if ( null === $p ) {
				$missing[] = $id;
				continue;
			}
			$thumb   = $p->get_image_id() ? wp_get_attachment_image_url( (int) $p->get_image_id(), 'woocommerce_thumbnail' ) : '';
			$cards[] = t2x_widget_card( array(
				'title' => (string) $p->get_name(),
				'url'   => (string) get_permalink( $id ),
				'image' => is_string( $thumb ) ? $thumb : '',
			), t2x_bridge_live_facts( $p, $now ) );
		}
		return t2x_bridge_response( array( 'cards' => $cards, 'missing' => $missing ) );
	} );
}

add_action( 'rest_api_init', function () {
	if ( 'off' === t2x_widget_mode() || ! t2x_widget_bridge_ready() ) {
		return;
	}
	register_rest_route( 't2x-assistant/v1', '/cards', array(
		'methods'             => 'POST',
		'permission_callback' => '__return_true',   // public by design, like /turn; session, CSRF, origin and rate checks run inside
		'callback'            => 't2x_widget_cards',
	) );
	if ( t2x_widget_voice_on() ) {
		register_rest_route( 't2x-assistant/v1', '/media', array(
			'methods'             => 'POST',
			'permission_callback' => '__return_true',   // public by design, like /turn; session, CSRF, origin and rate checks run inside
			'callback'            => 't2x_widget_media',
		) );
	}
} );


/** Journey entry points reuse the widget's visibility and the bridge's trade rule. */
function t2x_widget_negotiate_button( string $context ): void {
    if(!function_exists('t2x_bridge_negotiate_enabled') || !t2x_bridge_negotiate_enabled()) { return; }
    if(!t2x_widget_active()) { return; }
    global $product;
    $pid=$context==='product' && $product ? (int)$product->get_id() : 0;
    $trade=t2x_bridge_trade_id((int)get_current_user_id())>0;
    echo '<button type="button" class="button" data-t2x-negotiate="'.esc_attr($context).'" data-product-id="'.esc_attr((string)$pid).'" data-qty="1">Negotiate Now</button>';
    if(!$trade) { echo '<p>Sign in to your trade account to negotiate.</p>'; }
}
add_action('woocommerce_after_add_to_cart_button',static function() { t2x_widget_negotiate_button('product'); });
add_action('woocommerce_after_cart_totals',static function() { t2x_widget_negotiate_button('cart'); });
