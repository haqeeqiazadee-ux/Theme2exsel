<?php
/**
 * Privacy modules: cookie consent (`consent`) and marketing pixels (`pixels`).
 *
 * Consent follows UK PECR regulation 6 and ICO guidance: a non-blocking bar with "Essential only" and "Accept all",
 * equally easy to choose; essential cookies are always on; nothing non-essential runs before "Accept all"; the choice is
 * remembered for 182 days and can be changed from a "Cookie settings" link. It works on cached pages: the choice lives in
 * a first-party cookie and is applied in the browser, so the server never has to vary a cached page by visitor.
 *
 * Pixels (Meta Pixel, OpenAI Ads pixel) print nothing at all unless an ID is set and marketing is allowed, or the visitor
 * has not chosen yet and the consent module is on. In the consent case every pixel script is printed "parked" as
 * text/plain and started by assets/privacy.js only once the visitor accepts all (on load, or on the t2xc:consent event),
 * so a cached page can never start a pixel for a visitor who chose "Essential only".
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

/** Consent cookie: "v1.<1 all | 0 essential>.<unix time>". PHP and assets/privacy.js must agree on this format exactly. */
const THEME2EXSEL_CORE_CONSENT_COOKIE  = 't2xc_consent';
const THEME2EXSEL_CORE_CONSENT_RE      = 'v1\.([01])\.(\d{9,11})';
const THEME2EXSEL_CORE_CONSENT_MAX_AGE = 15724800; // 182 days; the choice is asked again after that.
/** Pixel event queue cookie (one visitor's own events, fired by the browser on the next page). */
const THEME2EXSEL_CORE_PIXELS_QUEUE = 't2xc_px';
/** JSON printed inside a script element: < > & ' " hex-escaped, so product or order data cannot end or re-open the element. */
const THEME2EXSEL_CORE_PIXELS_JSON = JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT;

/* ------------------------------------------------------------------------------------------------------------------
 * Shared helpers (both modules)
 * ---------------------------------------------------------------------------------------------------------------- */

/**
 * The visitor's consent choice from the cookie: 'all', 'essential', or '' when no (valid) choice was made yet.
 * Called by the bootstrap's theme2exsel_core_marketing_allowed(). Never used to vary cacheable page output on its own:
 * consent-gated output is always re-checked in the browser.
 *
 * @return string
 */
function theme2exsel_core_consent_level(): string {
	$raw = isset( $_COOKIE[ THEME2EXSEL_CORE_CONSENT_COOKIE ] ) ? sanitize_text_field( wp_unslash( $_COOKIE[ THEME2EXSEL_CORE_CONSENT_COOKIE ] ) ) : '';
	if ( ! preg_match( '/^' . THEME2EXSEL_CORE_CONSENT_RE . '$/', $raw, $m ) ) {
		return '';
	}
	return '1' === $m[1] ? 'all' : 'essential';
}

/**
 * A front-end page view (not admin, AJAX, cron, REST, CLI, feed or embed).
 *
 * @return bool
 */
function theme2exsel_core_consent_front(): bool {
	return ! is_admin() && ! wp_doing_ajax() && ! wp_doing_cron() && ! ( defined( 'REST_REQUEST' ) && REST_REQUEST )
		&& ! ( defined( 'WP_CLI' ) && WP_CLI ) && ! is_feed() && ! is_embed();
}

/**
 * Text colour for a button filled with $hex: whichever of near-black and white gives the higher WCAG contrast, and only
 * when that reaches 4.5:1 (AA for normal text). '' means no ink is readable on this fill (a mid grey, or a malformed
 * value), and the caller then keeps the default accent.
 *
 * @param string $hex A #rrggbb colour.
 * @return string
 */
function theme2exsel_core_consent_ink( string $hex ): string {
	if ( ! preg_match( '/^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i', $hex, $m ) ) {
		return '';
	}
	$lin   = static function ( string $h ): float {
		$c = hexdec( $h ) / 255;
		return $c <= 0.04045 ? $c / 12.92 : ( ( $c + 0.055 ) / 1.055 ) ** 2.4;
	};
	$l     = 0.2126 * $lin( $m[1] ) + 0.7152 * $lin( $m[2] ) + 0.0722 * $lin( $m[3] );
	$dark  = ( $l + 0.05 ) / ( $lin( '11' ) + 0.05 );
	$light = 1.05 / ( $l + 0.05 );
	if ( max( $dark, $light ) < 4.5 ) {
		return '';
	}
	return $dark >= $light ? '#111111' : '#ffffff';
}

/**
 * A #rrggbb colour, or '' (the accent is printed into a style attribute, so nothing else is allowed through).
 *
 * @param string $v Raw value.
 * @return string
 */
function theme2exsel_core_consent_hex( string $v ): string {
	$v = strtolower( trim( $v ) );
	return preg_match( '/^#[0-9a-f]{6}$/', $v ) ? $v : '';
}

/**
 * Whether Facebook for WooCommerce is active; its own pixel is then held behind the same consent.
 *
 * @return bool
 */
function theme2exsel_core_consent_has_fb_plugin(): bool {
	return class_exists( 'WC_Facebookcommerce' ) || (bool) apply_filters( 'theme2exsel_core_consent_has_meta', false );
}

/* ------------------------------------------------------------------------------------------------------------------
 * consent
 * ---------------------------------------------------------------------------------------------------------------- */

if ( theme2exsel_core_enabled( 'consent' ) ) {

	/**
	 * Script handles (other plugins' enqueued scripts) parked until the visitor accepts all.
	 *
	 * @return string[]
	 */
	function theme2exsel_core_consent_gated_handles(): array {
		return array_values( array_filter( array_map( 'strval', (array) apply_filters( 'theme2exsel_core_consent_gated_handles', array() ) ) ) );
	}

	/**
	 * Park every <script> in a tag string as text/plain until consent. The original type is kept in data-t2xc-type, so a
	 * module stays a module when it is started.
	 *
	 * @param string $tag Script tag HTML (an enqueued script plus any inline before/after parts).
	 * @return string
	 */
	function theme2exsel_core_consent_park_tag( string $tag ): string {
		return (string) preg_replace_callback(
			'/<script\b([^>]*)>/i',
			static function ( $m ) {
				$type  = preg_match( '/\stype\s*=\s*(["\'])([^"\']*)\1/i', $m[1], $t ) ? strtolower( trim( $t[2] ) ) : '';
				$attrs = preg_replace( '/\s+type\s*=\s*(["\'])[^"\']*\1/i', '', $m[1] );
				$keep  = ( '' !== $type && 'text/javascript' !== $type ) ? ' data-t2xc-type="' . esc_attr( $type ) . '"' : '';
				return '<script type="text/plain" data-t2xc-consent="marketing"' . $keep . $attrs . '>';
			},
			$tag
		);
	}

	add_filter(
		'script_loader_tag',
		static function ( $tag, $handle ) {
			return in_array( (string) $handle, theme2exsel_core_consent_gated_handles(), true ) ? theme2exsel_core_consent_park_tag( (string) $tag ) : $tag;
		},
		99,
		2
	);

	/*
	 * Facebook for WooCommerce: server events and its _fbp cookie are held without consent (only requests that reach PHP
	 * are affected; cached pages are covered by the parked scripts). Its pixel scripts are printed parked, whatever order
	 * or optimiser runs them, and its <noscript> image is taken off the hook: a visitor without JavaScript can never consent.
	 */
	add_filter(
		'facebook_signals_held',
		static function ( $held ) {
			return $held || 'all' !== theme2exsel_core_consent_level();
		},
		99
	);
	add_filter(
		'wc_facebook_pixel_script_attributes',
		static function ( $attrs ) {
			$attrs = (array) $attrs;
			unset( $attrs['type'], $attrs['data-t2xc-consent'] );
			return array(
				'type'              => 'text/plain',
				'data-t2xc-consent' => 'marketing',
			) + $attrs;
		},
		99
	);
	add_action(
		'wp_footer',
		static function () {
			global $wp_filter;
			if ( ! theme2exsel_core_consent_front() || ! isset( $wp_filter['wp_footer'] ) ) {
				return;
			}
			foreach ( (array) ( $wp_filter['wp_footer']->callbacks[10] ?? array() ) as $cb ) {
				$fn = $cb['function'] ?? null;
				if ( is_array( $fn ) && isset( $fn[0], $fn[1] ) && is_object( $fn[0] ) && 'inject_base_pixel_noscript' === $fn[1] ) {
					remove_action( 'wp_footer', $fn, 10 );
				}
			}
		},
		1
	);

	/*
	 * First thing in <head>: read the choice, set Google Consent Mode v2 defaults (denied until "Accept all"), and, with
	 * Facebook for WooCommerce, a Meta queue held behind Meta's consent switch. The Meta library is only downloaded once
	 * the visitor accepts all.
	 */
	add_action(
		'wp_head',
		static function () {
			if ( ! theme2exsel_core_consent_front() ) {
				return;
			}
			$js = '(function(w,d){var T=w.t2xc=w.t2xc||{},m=d.cookie.match(new RegExp("(?:^|; )"+' . wp_json_encode( THEME2EXSEL_CORE_CONSENT_COOKIE ) . '+"="+' . wp_json_encode( THEME2EXSEL_CORE_CONSENT_RE ) . '+"(?:;|$)")),all=!!m&&m[1]==="1";'
				. 'T.consentLevel=m?(all?"all":"essential"):"";'
				. 'w.dataLayer=w.dataLayer||[];function g(){w.dataLayer.push(arguments);}var y=all?"granted":"denied";'
				. 'g("consent","default",{ad_storage:y,ad_user_data:y,ad_personalization:y,analytics_storage:y,functionality_storage:"granted",security_storage:"granted",wait_for_update:500});';
			if ( theme2exsel_core_consent_has_fb_plugin() ) {
				$js .= 'T.loadFbq=function(){if(T.fbqLoaded)return;T.fbqLoaded=1;var t=d.createElement("script");t.async=!0;t.src="https://connect.facebook.net/en_US/fbevents.js";var s=d.getElementsByTagName("script")[0];s.parentNode.insertBefore(t,s);};'
					. 'if(!w.fbq){var n=w.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments);};if(!w._fbq)w._fbq=n;n.push=n;n.loaded=!0;n.version="2.0";n.queue=[];}'
					. 'w.fbq("consent",all?"grant":"revoke");if(all)T.loadFbq();';
			}
			$js .= '})(window,document);';
			wp_print_inline_script_tag(
				$js,
				array(
					'id'               => 't2xc-consent-head',
					'data-no-optimize' => '1',
					'data-no-defer'    => '1',
					'data-cfasync'     => 'false',
				)
			);
		},
		-1000
	);

	add_action(
		'wp_enqueue_scripts',
		static function () {
			if ( ! theme2exsel_core_consent_front() || ! (bool) apply_filters( 'theme2exsel_core_consent_show', true ) ) {
				return;
			}
			wp_enqueue_style( 't2xc-privacy', THEME2EXSEL_CORE_URL . 'assets/privacy.css', array(), THEME2EXSEL_CORE_VERSION );
			wp_enqueue_script( 't2xc-privacy', THEME2EXSEL_CORE_URL . 'assets/privacy.js', array(), THEME2EXSEL_CORE_VERSION, true );
			$cfg = array(
				'cookie'     => THEME2EXSEL_CORE_CONSENT_COOKIE,
				're'         => THEME2EXSEL_CORE_CONSENT_RE,
				'maxAge'     => THEME2EXSEL_CORE_CONSENT_MAX_AGE,
				// Cookies removed whenever marketing is not allowed (on every load, not only when the choice changes).
				'wipe'       => array_values( array_map( 'strval', (array) apply_filters( 'theme2exsel_core_consent_marketing_cookies', array( '_fbp', '_fbc', 't2xc_px', '_ga', '_ga_*', '_gid', '_gcl_*' ) ) ) ),
				'fb'         => theme2exsel_core_consent_has_fb_plugin(),
				'footerList' => (string) apply_filters( 'theme2exsel_core_consent_footer_list', '.ftz__legal-links' ),
				'i18n'       => array( 'settings' => __( 'Cookie settings', 'theme2exsel-core' ) ),
			);
			wp_add_inline_script( 't2xc-privacy', 'window.t2xc=window.t2xc||{};window.t2xc.consentCfg=' . wp_json_encode( $cfg ) . ';', 'before' );
		}
	);

	/* The bar at the end of every front-end page (cached ones too); assets/privacy.js decides from the cookie whether to show it. */
	add_action(
		'wp_footer',
		static function () {
			if ( ! theme2exsel_core_consent_front() || ! (bool) apply_filters( 'theme2exsel_core_consent_show', true ) ) {
				return;
			}
			$accent = theme2exsel_core_consent_hex( (string) theme2exsel_core_get( 'consent', 'accent', '' ) );
			$ink    = '' !== $accent ? theme2exsel_core_consent_ink( $accent ) : '';
			$style  = '' !== $ink ? '--t2xc-accent:' . $accent . ';--t2xc-on-accent:' . $ink : '';   // unreadable colour: keep the stylesheet default
			$policy = (string) theme2exsel_core_get( 'consent', 'policy_url', '' );
			$policy = '' !== $policy ? $policy : (string) get_privacy_policy_url();
			$text   = (string) theme2exsel_core_get( 'consent', 'text', '' );
			$store  = wp_specialchars_decode( (string) theme2exsel_core_identity( 'store_name' ), ENT_QUOTES );
			?>
<section id="t2xc-consent" class="t2xc-consent" role="region" aria-labelledby="t2xc-consent-title" aria-describedby="t2xc-consent-text" hidden<?php echo '' !== $style ? ' style="' . esc_attr( $style ) . '"' : ''; ?>>
	<div class="t2xc-consent__in">
		<div class="t2xc-consent__copy">
			<p id="t2xc-consent-title" class="t2xc-consent__title">
			<?php
			/* translators: %s: store name */
			echo esc_html( '' !== $store ? sprintf( __( 'Cookies on %s', 'theme2exsel-core' ), $store ) : __( 'Cookies on this site', 'theme2exsel-core' ) );
			?>
			</p>
			<p id="t2xc-consent-text" class="t2xc-consent__text"><?php echo esc_html( $text ); ?>
			<?php if ( '' !== $policy ) : ?>
				<a class="t2xc-consent__link" href="<?php echo esc_url( $policy ); ?>"><?php esc_html_e( 'Cookie policy', 'theme2exsel-core' ); ?></a>
			<?php endif; ?>
			</p>
		</div>
		<div class="t2xc-consent__actions">
			<button type="button" class="t2xc-consent__btn t2xc-consent__btn--outline" data-t2xc-choice="essential"><?php esc_html_e( 'Essential only', 'theme2exsel-core' ); ?></button>
			<button type="button" class="t2xc-consent__btn t2xc-consent__btn--solid" data-t2xc-choice="all"><?php esc_html_e( 'Accept all', 'theme2exsel-core' ); ?></button>
		</div>
	</div>
</section>
<button type="button" id="t2xc-consent-fab" class="t2xc-consent-fab" aria-label="<?php esc_attr_e( 'Cookie settings', 'theme2exsel-core' ); ?>" title="<?php esc_attr_e( 'Cookie settings', 'theme2exsel-core' ); ?>" hidden><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><path fill="currentColor" d="M12 2a10 10 0 1 0 10 10 4 4 0 0 1-4.6-4.9A4 4 0 0 1 12.1 2H12Zm-3.5 6a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3Zm7 6a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3Zm-6 2.5a1 1 0 1 1 0 2 1 1 0 0 1 0-2Z"/></svg></button>
			<?php
		},
		100
	);
}

/* ------------------------------------------------------------------------------------------------------------------
 * pixels (needs WooCommerce; the file may be loaded for consent alone)
 * ---------------------------------------------------------------------------------------------------------------- */

if ( theme2exsel_core_enabled( 'pixels' ) && class_exists( 'WooCommerce' ) ) {

	/**
	 * The configured Meta Pixel ID (digits only), or ''.
	 *
	 * @return string
	 */
	function theme2exsel_core_pixels_meta_id(): string {
		return (string) preg_replace( '/[^0-9]/', '', (string) theme2exsel_core_get( 'pixels', 'meta_pixel_id', '' ) );
	}

	/**
	 * The configured OpenAI Ads pixel ID, or ''.
	 *
	 * @return string
	 */
	function theme2exsel_core_pixels_openai_id(): string {
		return (string) preg_replace( '/[^A-Za-z0-9_-]/', '', (string) theme2exsel_core_get( 'pixels', 'openai_pixel_id', '' ) );
	}

	/**
	 * How pixel scripts may print on this request: 'off' (print nothing), 'direct' (run now: the consent module is off and
	 * the site owner allowed marketing through the theme2exsel_core_marketing_allowed filter) or 'parked' (consent module on:
	 * printed as text/plain and started by assets/privacy.js once the visitor accepts all, so a cached page stays safe).
	 *
	 * @return string
	 */
	function theme2exsel_core_pixels_mode(): string {
		static $mode = null;
		if ( null !== $mode ) {
			return $mode;
		}
		$consent_on = theme2exsel_core_enabled( 'consent' ) && function_exists( 'theme2exsel_core_consent_gated_handles' );
		if ( $consent_on ) {
			// With consent on, every visitor gets the same parked (inert) scripts and the browser alone decides whether
			// to start them, so a page cached from an "Essential only" visit still works for a later "Accept all"
			// visitor and no server-side consent state ever varies cached HTML (Codex r12 Z15).
			$mode = 'parked';
		} elseif ( theme2exsel_core_marketing_allowed() ) {
			$mode = 'direct';
		} else {
			$mode = 'off';
		}
		return $mode;
	}

	/**
	 * Whether pixel scripts print on this page view at all.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pixels_front(): bool {
		return theme2exsel_core_consent_front() && 'off' !== theme2exsel_core_pixels_mode();
	}

	/**
	 * Print one pixel script, parked or direct by the current mode.
	 *
	 * @param string $js JavaScript (built from wp_json_encode'd data and fixed code only).
	 */
	function theme2exsel_core_pixels_print( string $js ) {
		$attrs = array( 'data-cfasync' => 'false' );
		if ( 'parked' === theme2exsel_core_pixels_mode() ) {
			$attrs = array(
				'type'              => 'text/plain',
				'data-t2xc-consent' => 'marketing',
			) + $attrs;
		}
		wp_print_inline_script_tag( $js, $attrs );
	}

	/**
	 * Whether Facebook for WooCommerce prints a pixel of its own: it is connected, or it holds a pixel id. The Meta pixel
	 * here then steps aside, because both would count each view. Never fatal: any API change in that plugin falls back to
	 * "it does not track".
	 *
	 * @return bool
	 */
	function theme2exsel_core_pixels_fb_plugin_tracks(): bool {
		if ( '' !== trim( (string) get_option( 'wc_facebook_pixel_id', '' ) ) ) {
			return true;
		}
		if ( ! function_exists( 'facebook_for_woocommerce' ) ) {
			return false;
		}
		try {
			$fb      = facebook_for_woocommerce();
			$handler = ( is_object( $fb ) && is_callable( array( $fb, 'get_connection_handler' ) ) ) ? $fb->get_connection_handler() : null;
			return is_object( $handler ) && is_callable( array( $handler, 'is_connected' ) ) && true === (bool) $handler->is_connected();
		} catch ( Throwable $e ) {
			return false;
		}
	}

	/**
	 * Whether the Meta pixel prints on this page view.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pixels_meta_on(): bool {
		return '' !== theme2exsel_core_pixels_meta_id() && theme2exsel_core_pixels_front() && ! theme2exsel_core_pixels_fb_plugin_tracks();
	}

	/**
	 * Whether the OpenAI pixel prints on this page view.
	 *
	 * @return bool
	 */
	function theme2exsel_core_pixels_openai_on(): bool {
		return '' !== theme2exsel_core_pixels_openai_id() && theme2exsel_core_pixels_front();
	}

	/**
	 * One product as Meta content: id = SKU (else the post id), the store's catalogue key.
	 *
	 * @param mixed $product Product.
	 * @return string
	 */
	function theme2exsel_core_pixels_content_id( $product ): string {
		if ( ! $product instanceof WC_Product ) {
			return '';
		}
		$sku = (string) $product->get_sku();
		return '' !== $sku ? $sku : (string) $product->get_id();
	}

	/**
	 * The product's first category name, or ''.
	 *
	 * @param mixed $product Product.
	 * @return string
	 */
	function theme2exsel_core_pixels_category( $product ): string {
		if ( ! $product instanceof WC_Product ) {
			return '';
		}
		$terms = get_the_terms( $product->get_parent_id() ? $product->get_parent_id() : $product->get_id(), 'product_cat' );
		return ( is_array( $terms ) && $terms ) ? html_entity_decode( $terms[0]->name, ENT_QUOTES, 'UTF-8' ) : '';
	}

	/**
	 * A price may go into an event only where the store shows prices to this visitor (with the theme's buying model, guests
	 * may not see prices, and guest pages are cached and shared).
	 *
	 * @return bool
	 */
	function theme2exsel_core_pixels_price_ok(): bool {
		// The plugin's own buying model decides first, under any theme; theme2exsel's own price switch can only
		// narrow it further. With neither present the store shows prices normally.
		$ok = function_exists( 'theme2exsel_core_pricing_visible' ) ? (bool) theme2exsel_core_pricing_visible() : true;
		if ( $ok && function_exists( 'theme2exsel_show_prices' ) ) {
			$ok = (bool) theme2exsel_show_prices();
		}
		return (bool) apply_filters( 'theme2exsel_core_pixels_price_ok', $ok );
	}

	/**
	 * Money as an integer in the currency's minor unit, as the OpenAI pixel requires (25.99 -> 2599).
	 *
	 * @param mixed  $amount   Amount.
	 * @param string $currency ISO currency code.
	 * @return int
	 */
	function theme2exsel_core_pixels_minor( $amount, $currency ): int {
		return (int) round( (float) $amount * ( 10 ** theme2exsel_core_pixels_precision( $currency ) ) );
	}

	/**
	 * ISO 4217 minor-unit digits of a currency: 0 (JPY, KRW ...), 3 (BHD, KWD, OMR ...) or 2 (Codex r12 Z16).
	 *
	 * @param string $currency ISO currency code.
	 * @return int
	 */
	function theme2exsel_core_pixels_precision( $currency ): int {
		$code = strtoupper( (string) $currency );
		if ( in_array( $code, array( 'BIF', 'CLP', 'DJF', 'GNF', 'ISK', 'JPY', 'KMF', 'KRW', 'PYG', 'RWF', 'UGX', 'VND', 'VUV', 'XAF', 'XOF', 'XPF' ), true ) ) {
			return 0;
		}
		if ( in_array( $code, array( 'BHD', 'IQD', 'JOD', 'KWD', 'LYD', 'OMR', 'TND' ), true ) ) {
			return 3;
		}
		return 2;
	}

	/**
	 * An event value rounded to the currency's own precision.
	 *
	 * @param float  $amount   Amount.
	 * @param string $currency ISO currency code (store currency when empty).
	 * @return float
	 */
	function theme2exsel_core_pixels_money( $amount, $currency = '' ): float {
		$currency = '' !== (string) $currency ? $currency : ( function_exists( 'get_woocommerce_currency' ) ? get_woocommerce_currency() : 'GBP' );
		return round( (float) $amount, theme2exsel_core_pixels_precision( $currency ) );
	}

	/**
	 * A page that carries one buyer's basket or order (checkout, thank-you): marked uncacheable for WordPress, WooCommerce
	 * and common page caches, so its event values can never be served to anyone else.
	 */
	function theme2exsel_core_pixels_private_page() {
		if ( ! defined( 'DONOTCACHEPAGE' ) ) {
			define( 'DONOTCACHEPAGE', true ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedConstantFound -- the shared page-cache convention.
		}
		do_action( 'litespeed_control_set_nocache', 'theme2exsel pixels: per-buyer checkout data' );
		if ( function_exists( 'wc_nocache_headers' ) && ! headers_sent() ) {
			wc_nocache_headers();
		}
	}

	/**
	 * Events that belong to one visitor (an add to basket, a new account, an enquiry sent) are queued in a short-lived
	 * first-party cookie by the server and fired by the browser on the next page, so they never enter a cached page.
	 * Queued only with the visitor's consent (the cookie is itself a marketing cookie).
	 *
	 * @param string $event  Event name.
	 * @param array  $params Event parameters.
	 * @param bool   $custom A custom (non-standard) Meta event.
	 */
	function theme2exsel_core_pixels_queue( $event, array $params = array(), $custom = false ) {
		if ( headers_sent() || '' === theme2exsel_core_pixels_meta_id() || theme2exsel_core_pixels_fb_plugin_tracks() || ! theme2exsel_core_marketing_allowed() ) {
			return;
		}
		// One encoding contract (Codex r12 Z14): the cookie carries JSON percent-encoded exactly once (setrawcookie +
		// rawurlencode); PHP decodes it once into $_COOKIE and the browser once with decodeURIComponent.
		$raw   = isset( $_COOKIE[ THEME2EXSEL_CORE_PIXELS_QUEUE ] ) ? (string) wp_unslash( $_COOKIE[ THEME2EXSEL_CORE_PIXELS_QUEUE ] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- decoded and structurally validated below.
		$queue = json_decode( '' !== $raw ? $raw : '[]', true );
		$queue = is_array( $queue ) ? array_values(
			array_filter(
				$queue,
				static function ( $ev ) {
					return is_array( $ev ) && isset( $ev['e'] ) && is_string( $ev['e'] ) && preg_match( '/^[A-Za-z][A-Za-z0-9_]{0,39}$/', $ev['e'] );
				}
			)
		) : array();
		$queue = array_slice( $queue, -9 );
		$queue[] = array(
			'e'  => (string) $event,
			'c'  => (bool) $custom,
			'p'  => $params,
			'id' => wp_generate_uuid4(),
		);
		$json = (string) wp_json_encode( $queue );
		if ( strlen( rawurlencode( $json ) ) > 3500 ) {
			return;
		}
		$_COOKIE[ THEME2EXSEL_CORE_PIXELS_QUEUE ] = $json;
		// Path "/" exactly as the browser clears it, so a queued event can never outlive its one firing.
		setrawcookie(
			THEME2EXSEL_CORE_PIXELS_QUEUE,
			rawurlencode( $json ),
			array(
				'expires'  => time() + 600,
				'path'     => '/',
				'secure'   => is_ssl(),
				'httponly' => false,
				'samesite' => 'Lax',
			)
		);
	}

	/*
	 * Other modules report a visitor action with do_action( 'theme2exsel_core_track_event', 'Lead', array( 'content_name' => ... ) ),
	 * fired from the handler's own successful path (for example after an enquiry is accepted, never from a page anyone can load).
	 */
	add_action(
		'theme2exsel_core_track_event',
		static function ( $event, $params = array(), $custom = false ) {
			if ( is_string( $event ) && preg_match( '/^[A-Za-z][A-Za-z0-9_]{0,39}$/', $event ) ) {
				theme2exsel_core_pixels_queue( $event, is_array( $params ) ? $params : array(), (bool) $custom );
			}
		},
		10,
		3
	);

	/* AddToCart: every add (product-page form, AJAX, express buttons) passes through this hook. */
	add_action(
		'woocommerce_add_to_cart',
		static function ( $cart_item_key, $product_id, $quantity, $variation_id ) {
			$product = wc_get_product( $variation_id ? $variation_id : $product_id );
			if ( ! $product ) {
				return;
			}
			$cid    = theme2exsel_core_pixels_content_id( $product );
			$params = array(
				'content_ids'  => array( $cid ),
				'content_type' => 'product',
				'content_name' => wp_strip_all_tags( $product->get_name() ),
				'contents'     => array(
					array(
						'id'       => $cid,
						'quantity' => (int) $quantity,
					),
				),
				'num_items'    => (int) $quantity,
			);
			if ( theme2exsel_core_pixels_price_ok() && '' !== (string) $product->get_price() ) {
				$params += array(
					'value'    => theme2exsel_core_pixels_money( (float) $product->get_price() * (int) $quantity ),
					'currency' => get_woocommerce_currency(),
				);
			}
			theme2exsel_core_pixels_queue( 'AddToCart', $params );
		},
		30,
		4
	);

	/* CompleteRegistration: a new customer account, from the account page, checkout or social sign-in. */
	add_action(
		'woocommerce_created_customer',
		static function () {
			theme2exsel_core_pixels_queue( 'CompleteRegistration', array( 'status' => true ) );
		}
	);

	/**
	 * Events for this page: ViewContent, ViewCategory (custom), Search, InitiateCheckout. Cache safety: a shared (cached)
	 * page only carries what is the same for every guest; checkout carries basket values and is marked uncacheable.
	 *
	 * @return array[] Each [ event, params, custom, fixed event id (optional) ].
	 */
	function theme2exsel_core_pixels_page_events(): array {
		$events = array();
		if ( function_exists( 'is_product' ) && is_product() ) {
			$product = wc_get_product( get_queried_object_id() );
			if ( $product ) {
				$p = array(
					'content_ids'      => array( theme2exsel_core_pixels_content_id( $product ) ),
					'content_type'     => 'product',
					'content_name'     => wp_strip_all_tags( $product->get_name() ),
					'content_category' => theme2exsel_core_pixels_category( $product ),
				);
				if ( theme2exsel_core_pixels_price_ok() && '' !== (string) $product->get_price() ) {
					$p += array(
						'value'    => theme2exsel_core_pixels_money( (float) $product->get_price() ),
						'currency' => get_woocommerce_currency(),
					);
				}
				$events[] = array( 'ViewContent', $p, false );
			}
		} elseif ( function_exists( 'is_product_taxonomy' ) && is_product_taxonomy() ) {
			$term = get_queried_object();
			if ( $term instanceof WP_Term ) {
				$events[] = array(
					'ViewCategory',
					array(
						'content_category' => html_entity_decode( $term->name, ENT_QUOTES, 'UTF-8' ),
						'content_type'     => 'product_group',
					),
					true,
				);
			}
		} elseif ( is_search() ) {
			$events[] = array(
				'Search',
				array(
					'search_string' => mb_substr( wp_strip_all_tags( get_search_query( false ) ), 0, 100 ),
					'content_type'  => 'product',
				),
				false,
			);
		}
		if ( function_exists( 'is_checkout' ) && is_checkout() && ! is_wc_endpoint_url( 'order-received' ) && ! is_wc_endpoint_url( 'order-pay' )
			&& WC()->cart && ! WC()->cart->is_empty() ) {
			theme2exsel_core_pixels_private_page();
			$ids = array();
			$qty = 0;
			foreach ( WC()->cart->get_cart() as $item ) {
				$ids[] = theme2exsel_core_pixels_content_id( $item['data'] ?? null );
				$qty  += (int) ( $item['quantity'] ?? 0 );
			}
			$events[] = array(
				'InitiateCheckout',
				array(
					'content_ids'  => array_values( array_filter( $ids ) ),
					'content_type' => 'product',
					'num_items'    => $qty,
					'value'        => theme2exsel_core_pixels_money( (float) WC()->cart->get_total( 'edit' ) ),
					'currency'     => get_woocommerce_currency(),
				),
				false,
			);
		}
		return $events;
	}

	/**
	 * The order on this thank-you page, when the visitor holds its key and it counts as a sale: processing, completed and
	 * on-hold (bank transfer) count; pending, failed, cancelled and refunded do not.
	 *
	 * @return WC_Order|null
	 */
	function theme2exsel_core_pixels_thankyou_order() {
		if ( ! function_exists( 'is_wc_endpoint_url' ) || ! is_wc_endpoint_url( 'order-received' ) ) {
			return null;
		}
		$order_id = absint( get_query_var( 'order-received' ) );
		$order    = $order_id ? wc_get_order( $order_id ) : null;
		$key      = isset( $_GET['key'] ) ? sanitize_text_field( wp_unslash( $_GET['key'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- the order key is the check.
		if ( ! $order instanceof WC_Order || '' === $key || ! hash_equals( (string) $order->get_order_key(), $key )
			|| ! $order->has_status( array( 'processing', 'completed', 'on-hold' ) ) ) {
			return null;
		}
		theme2exsel_core_pixels_private_page();
		return $order;
	}

	/**
	 * Purchase, with the order's own total and lines. Its eventID is the order number, so a reload or a second visit is
	 * de-duplicated by Meta instead of being suppressed here (marking the order before the browser has fired the event
	 * could lose it).
	 *
	 * @return array|null
	 */
	function theme2exsel_core_pixels_purchase_event() {
		$order = theme2exsel_core_pixels_thankyou_order();
		if ( ! $order ) {
			return null;
		}
		$contents = array();
		foreach ( $order->get_items() as $item ) {
			$contents[] = array(
				'id'       => theme2exsel_core_pixels_content_id( $item->get_product() ),
				'quantity' => (int) $item->get_quantity(),
			);
		}
		return array(
			'Purchase',
			array(
				'content_ids'  => wp_list_pluck( $contents, 'id' ),
				'contents'     => $contents,
				'content_type' => 'product',
				'num_items'    => array_sum( wp_list_pluck( $contents, 'quantity' ) ),
				'value'        => theme2exsel_core_pixels_money( (float) $order->get_total(), $order->get_currency() ),
				'currency'     => $order->get_currency(),
			),
			false,
			'order-' . $order->get_id(),
		);
	}

	/* OpenAI Ads pixel base code, once per page, before the Meta pixel. */
	add_action(
		'wp_head',
		static function () {
			if ( ! theme2exsel_core_pixels_openai_on() ) {
				return;
			}
			$init = wp_json_encode( array( 'pixelId' => theme2exsel_core_pixels_openai_id() ), THEME2EXSEL_CORE_PIXELS_JSON );
			theme2exsel_core_pixels_print(
				'!function(w,d,s,u){if(w.oaiq)return;var q=function(){q.q.push(arguments)};q.q=[];w.oaiq=q;var j=d.createElement(s);'
				. 'j.async=1;j.src=u;var f=d.getElementsByTagName(s)[0];f.parentNode.insertBefore(j,f);}'
				. '(window,document,"script","https://bzrcdn.openai.com/sdk/oaiq.min.js");'
				. 'oaiq("init",' . $init . ');'
			);
		},
		0
	);

	/*
	 * OpenAI order_created on the thank-you page, only for the buyer holding the order key. event_id is the order number, so
	 * a reload is de-duplicated. Amount = order total incl. tax and delivery; each line = unit price incl. tax.
	 */
	add_action(
		'wp_head',
		static function () {
			if ( ! theme2exsel_core_pixels_openai_on() ) {
				return;
			}
			$order = theme2exsel_core_pixels_thankyou_order();
			if ( ! $order ) {
				return;
			}
			$currency = (string) $order->get_currency();
			$contents = array();
			foreach ( $order->get_items() as $item ) {
				$product    = $item->get_product();
				$qty        = max( 1, (int) $item->get_quantity() );
				$sku        = $product instanceof WC_Product ? (string) $product->get_sku() : '';
				$contents[] = array(
					'id'           => '' !== $sku ? $sku : (string) ( $product instanceof WC_Product ? $product->get_id() : $item->get_product_id() ),
					'name'         => html_entity_decode( (string) $item->get_name(), ENT_QUOTES, 'UTF-8' ),
					'content_type' => 'product',
					'quantity'     => $qty,
					'amount'       => theme2exsel_core_pixels_minor( ( (float) $item->get_total() + (float) $item->get_total_tax() ) / $qty, $currency ),
				);
			}
			$data = array(
				'type'     => 'contents',
				'amount'   => theme2exsel_core_pixels_minor( $order->get_total(), $currency ),
				'currency' => $currency,
				'contents' => $contents,
			);
			theme2exsel_core_pixels_print(
				'if(typeof oaiq==="function"){oaiq("measure","order_created",' . wp_json_encode( $data, THEME2EXSEL_CORE_PIXELS_JSON )
				. ',{event_id:' . wp_json_encode( 'order-' . $order->get_id(), THEME2EXSEL_CORE_PIXELS_JSON ) . '});}'
			);
		},
		2
	);

	/* Meta Pixel base code (PageView). */
	add_action(
		'wp_head',
		static function () {
			if ( ! theme2exsel_core_pixels_meta_on() ) {
				return;
			}
			$id = theme2exsel_core_pixels_meta_id();
			theme2exsel_core_pixels_print(
				'!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};'
				. 'if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version="2.0";n.queue=[];t=b.createElement(e);t.async=!0;'
				. 't.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,"script","https://connect.facebook.net/en_US/fbevents.js");'
				. 'fbq("init",' . wp_json_encode( $id ) . ');fbq("track","PageView");'
			);
			if ( 'direct' === theme2exsel_core_pixels_mode() ) {
				// Only without the consent module: a visitor without JavaScript can never give consent.
				echo '<noscript><img height="1" width="1" style="display:none" alt="" src="' . esc_url( 'https://www.facebook.com/tr?id=' . rawurlencode( $id ) . '&ev=PageView&noscript=1' ) . '"></noscript>' . "\n";
			}
		},
		1
	);

	/* Meta page events. One eventID per occurrence, made in the browser (a cached page is shared); Purchase keeps its order id. */
	add_action(
		'wp_head',
		static function () {
			if ( ! theme2exsel_core_pixels_meta_on() ) {
				return;
			}
			$events   = theme2exsel_core_pixels_page_events();
			$purchase = theme2exsel_core_pixels_purchase_event();
			if ( $purchase ) {
				$events[] = $purchase;
			}
			if ( ! $events ) {
				return;
			}
			$js = 'window.t2xc=window.t2xc||{};t2xc.fbqId=t2xc.fbqId||function(p){return p+"-"+((window.crypto&&crypto.randomUUID)?crypto.randomUUID():(Date.now().toString(36)+Math.random().toString(36).slice(2)));};';
			foreach ( $events as $ev ) {
				$eid = isset( $ev[3] ) ? wp_json_encode( (string) $ev[3] ) : 't2xc.fbqId(' . wp_json_encode( strtolower( $ev[0] ) ) . ')';
				$js .= 'fbq(' . wp_json_encode( $ev[2] ? 'trackCustom' : 'track' ) . ',' . wp_json_encode( $ev[0] ) . ',' . wp_json_encode( $ev[1], THEME2EXSEL_CORE_PIXELS_JSON ) . ',{eventID:' . $eid . '});';
			}
			theme2exsel_core_pixels_print( $js );
		},
		2
	);

	/*
	 * Browser side: fire the queued events (AddToCart, CompleteRegistration, Lead), also right after an AJAX add to basket,
	 * which does not reload the page; AddPaymentInfo when an order is placed (again after a checkout error); Contact on any
	 * e-mail, phone or marked contact link.
	 */
	add_action(
		'wp_footer',
		static function () {
			if ( ! theme2exsel_core_pixels_meta_on() ) {
				return;
			}
			$contact = (string) apply_filters( 'theme2exsel_core_pixels_contact_selector', 'a[href^="mailto:"], a[href^="tel:"], [data-t2xc-contact]' );
			theme2exsel_core_pixels_print(
				'(function(){if(typeof fbq!=="function"){return;}var Q=' . wp_json_encode( THEME2EXSEL_CORE_PIXELS_QUEUE ) . ',SEL=' . wp_json_encode( $contact, THEME2EXSEL_CORE_PIXELS_JSON ) . ';'
				. 'var T=window.t2xc||{},uid=T.fbqId||function(p){return p+"-"+Date.now().toString(36)+Math.random().toString(36).slice(2);};'
				. 'function flush(){var m=document.cookie.match(new RegExp("(?:^|; )"+Q+"=([^;]*)"));if(!m){return;}var list=[];'
				. 'try{list=JSON.parse(decodeURIComponent(m[1]))||[];}catch(e){list=[];}'
				. 'document.cookie=Q+"=; Max-Age=0; path=/; SameSite=Lax";'
				. 'list.forEach(function(ev){if(!ev||!ev.e){return;}fbq(ev.c?"trackCustom":"track",ev.e,ev.p||{},{eventID:ev.id});});}'
				. 'flush();'
				. 'if(window.jQuery){jQuery(document.body).on("added_to_cart",function(){setTimeout(flush,50);});var paid=false;'
				. 'jQuery("form.checkout").on("checkout_place_order",function(){if(!paid){paid=true;var pm=jQuery("input[name=\"payment_method\"]:checked").val()||"";fbq("track","AddPaymentInfo",{payment_type:pm},{eventID:uid("addpaymentinfo")});}return true;});'
				. 'jQuery(document.body).on("checkout_error",function(){paid=false;});}'
				. 'var contacted=false;document.addEventListener("click",function(e){var a=null;try{a=e.target&&e.target.closest?e.target.closest(SEL):null;}catch(x){a=null;}'
				. 'if(a&&!contacted){contacted=true;var h=a.getAttribute("href")||"";fbq("track","Contact",{content_name:/^mailto:/.test(h)?"email":(/^tel:/.test(h)?"phone":"contact")},{eventID:uid("contact")});}},true);'
				. '})();'
			);
		},
		99
	);
}
