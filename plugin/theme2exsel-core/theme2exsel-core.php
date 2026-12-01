<?php
/**
 * Plugin Name:       theme2exsel Core
 * Plugin URI:        https://exsel.ai/theme2exsel/
 * Description:       Companion plugin for the theme2exsel WooCommerce theme: store identity, setup wizard and demo import, cookie consent, security, search and AI visibility, invoices, shipment tracking, trade enquiries, checkout safeguards, buying model, social sign-in and more. Every feature is a module you can switch off.
 * Version:           2.0.0
 * Requires at least: 6.5
 * Requires PHP:      8.1
 * Author:            Exsel AI Inc.
 * Author URI:        https://exsel.ai/
 * License:           GPL-2.0-or-later
 * License URI:       https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:       theme2exsel-core
 * Domain Path:       /languages
 * WC requires at least: 9.0
 * WC tested up to:   11.3
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

define( 'THEME2EXSEL_CORE_VERSION', '2.0.0' );
define( 'THEME2EXSEL_CORE_FILE', __FILE__ );
define( 'THEME2EXSEL_CORE_DIR', plugin_dir_path( __FILE__ ) );
define( 'THEME2EXSEL_CORE_URL', plugin_dir_url( __FILE__ ) );

/**
 * True when this plugin is loaded. The theme calls it to hand plugin-territory features over.
 *
 * @return bool
 */
function theme2exsel_core_active() {
	return true;
}

/* ------------------------------------------------------------------------------------------------
 * Module registry
 * --------------------------------------------------------------------------------------------- */

/**
 * Registered modules, keyed by id.
 *
 * @return array
 */
function &theme2exsel_core_modules() {
	static $modules = array();
	return $modules;
}

/**
 * Register a module. Called from the bootstrap's module table only.
 *
 * @param string $id   Module id (a-z, 0-9, underscore).
 * @param array  $args label, description, default (bool), file (absolute path), settings (field specs).
 */
function theme2exsel_core_register_module( $id, array $args ) {
	$modules        = &theme2exsel_core_modules();
	$modules[ $id ] = wp_parse_args(
		$args,
		array(
			'label'       => $id,
			'description' => '',
			'default'     => false,
			'file'        => '',
			'settings'    => array(),
			'needs_woo'   => true,
		)
	);
}

/**
 * Module on/off switches, stored together so the Modules screen is one form.
 *
 * @return array id => bool
 */
function theme2exsel_core_switches() {
	$saved = get_option( 't2xc_modules', array() );
	$out   = array();
	foreach ( theme2exsel_core_modules() as $id => $m ) {
		$out[ $id ] = isset( $saved[ $id ] ) ? (bool) $saved[ $id ] : (bool) $m['default'];
	}
	return $out;
}

/**
 * Whether a module is switched on.
 *
 * @param string $id Module id.
 * @return bool
 */
function theme2exsel_core_enabled( $id ) {
	$switches = theme2exsel_core_switches();
	return ! empty( $switches[ $id ] );
}

/**
 * A module setting.
 *
 * @param string $id       Module id.
 * @param string $key      Setting key.
 * @param mixed  $fallback Returned when the setting is unset and the field has no default.
 * @return mixed
 */
function theme2exsel_core_get( $id, $key, $fallback = null ) {
	$values = get_option( 't2xc_' . $id, array() );
	if ( is_array( $values ) && array_key_exists( $key, $values ) && '' !== $values[ $key ] ) {
		return $values[ $key ];
	}
	$modules = theme2exsel_core_modules();
	if ( isset( $modules[ $id ] ) ) {
		foreach ( $modules[ $id ]['settings'] as $field ) {
			if ( $field['key'] === $key && array_key_exists( 'default', $field ) ) {
				return $field['default'];
			}
		}
	}
	return $fallback;
}

/* ------------------------------------------------------------------------------------------------
 * Store identity (shared by every module, the legal templates and the theme)
 * --------------------------------------------------------------------------------------------- */

/**
 * Identity fields.
 *
 * @return array[]
 */
function theme2exsel_core_identity_fields() {
	return array(
		array( 'key' => 'store_name', 'label' => __( 'Store name', 'theme2exsel-core' ), 'type' => 'text', 'help' => __( 'Shown in the header when no logo is set, in emails and on invoices. Defaults to the site title.', 'theme2exsel-core' ) ),
		array( 'key' => 'legal_name', 'label' => __( 'Legal company name', 'theme2exsel-core' ), 'type' => 'text', 'help' => __( 'The registered name of the business that sells. Used on invoices and in the legal page templates.', 'theme2exsel-core' ) ),
		array( 'key' => 'address', 'label' => __( 'Registered address', 'theme2exsel-core' ), 'type' => 'textarea' ),
		array( 'key' => 'country', 'label' => __( 'Country', 'theme2exsel-core' ), 'type' => 'text' ),
		array( 'key' => 'company_no', 'label' => __( 'Company number', 'theme2exsel-core' ), 'type' => 'text' ),
		array( 'key' => 'vat_no', 'label' => __( 'VAT number', 'theme2exsel-core' ), 'type' => 'text' ),
		array( 'key' => 'email', 'label' => __( 'Customer email', 'theme2exsel-core' ), 'type' => 'email', 'help' => __( 'Where enquiries and quote requests go. Defaults to the site admin email.', 'theme2exsel-core' ) ),
		array( 'key' => 'phone', 'label' => __( 'Phone', 'theme2exsel-core' ), 'type' => 'text' ),
		array( 'key' => 'whatsapp', 'label' => __( 'WhatsApp number', 'theme2exsel-core' ), 'type' => 'text', 'help' => __( 'International format, digits only after the plus sign. Leave empty to hide WhatsApp links.', 'theme2exsel-core' ) ),
		array( 'key' => 'support_hours', 'label' => __( 'Support hours', 'theme2exsel-core' ), 'type' => 'text' ),
		array( 'key' => 'logo_id', 'label' => __( 'Invoice and email logo (attachment ID)', 'theme2exsel-core' ), 'type' => 'number', 'help' => __( 'Leave empty to use the site logo set in the Customizer.', 'theme2exsel-core' ) ),
	);
}

/**
 * The store identity, or one field of it. Empty string when unset: callers omit, never print placeholders.
 *
 * @param string|null $key Field key, or null for the whole record.
 * @return array|string
 */
function theme2exsel_core_identity( $key = null ) {
	$saved = get_option( 't2xc_identity', array() );
	$saved = is_array( $saved ) ? $saved : array();
	$id    = array();
	foreach ( theme2exsel_core_identity_fields() as $field ) {
		$id[ $field['key'] ] = isset( $saved[ $field['key'] ] ) ? (string) $saved[ $field['key'] ] : '';
	}
	if ( '' === $id['store_name'] ) {
		$id['store_name'] = (string) get_bloginfo( 'name' );
	}
	if ( '' === $id['email'] || ! is_email( $id['email'] ) ) {
		$admin       = (string) get_option( 'admin_email' );
		$id['email'] = is_email( $admin ) ? $admin : '';
	}
	if ( '' === $id['logo_id'] ) {
		$id['logo_id'] = (string) get_theme_mod( 'custom_logo', '' );
	}
	$id = apply_filters( 'theme2exsel_core_identity', $id );
	if ( null === $key ) {
		return $id;
	}
	return isset( $id[ $key ] ) ? (string) $id[ $key ] : '';
}

/* ------------------------------------------------------------------------------------------------
 * The module table
 * --------------------------------------------------------------------------------------------- */

/**
 * Register the bundled modules.
 */
function theme2exsel_core_register_bundled_modules() {
	$dir = THEME2EXSEL_CORE_DIR . 'modules/';

	theme2exsel_core_register_module(
		'consent',
		array(
			'label'       => __( 'Cookie consent', 'theme2exsel-core' ),
			'description' => __( 'A consent bar with "Accept all" and "Essential only". Marketing pixels and the assistant memory run only after "Accept all".', 'theme2exsel-core' ),
			'default'     => true,
			'needs_woo'   => false,
			'file'        => $dir . 'privacy.php',
			'settings'    => array(
				array( 'key' => 'policy_url', 'label' => __( 'Cookie policy page URL', 'theme2exsel-core' ), 'type' => 'url', 'help' => __( 'Defaults to the privacy policy page.', 'theme2exsel-core' ) ),
				array( 'key' => 'text', 'label' => __( 'Banner text', 'theme2exsel-core' ), 'type' => 'textarea', 'default' => __( 'We use essential cookies to run this store. With your consent we also use analytics and marketing cookies to measure and improve our advertising.', 'theme2exsel-core' ) ),
				array( 'key' => 'accent', 'label' => __( 'Button colour', 'theme2exsel-core' ), 'type' => 'text', 'default' => '#0f172a', 'help' => __( 'A hex colour such as #0f172a.', 'theme2exsel-core' ) ),
			),
		)
	);

	theme2exsel_core_register_module(
		'pixels',
		array(
			'label'       => __( 'Marketing pixels', 'theme2exsel-core' ),
			'description' => __( 'Meta Pixel and OpenAI Ads pixel with standard e-commerce events. Nothing loads until a visitor accepts marketing cookies.', 'theme2exsel-core' ),
			'default'     => false,
			'file'        => $dir . 'privacy.php',
			'settings'    => array(
				array( 'key' => 'meta_pixel_id', 'label' => __( 'Meta Pixel ID', 'theme2exsel-core' ), 'type' => 'text' ),
				array( 'key' => 'openai_pixel_id', 'label' => __( 'OpenAI Ads pixel ID', 'theme2exsel-core' ), 'type' => 'text' ),
			),
		)
	);

	theme2exsel_core_register_module(
		'shield',
		array(
			'label'       => __( 'Security and anti-spam', 'theme2exsel-core' ),
			'description' => __( 'Bot and spam firewall for forms, sign-up and checkout, login throttling, user enumeration protection and safe WordPress hardening. Optional Cloudflare Turnstile.', 'theme2exsel-core' ),
			'default'     => true,
			'needs_woo'   => false,
			'file'        => $dir . 'security.php',
			'settings'    => array(
				array( 'key' => 'turnstile_site', 'label' => __( 'Turnstile site key', 'theme2exsel-core' ), 'type' => 'text' ),
				array( 'key' => 'turnstile_secret', 'label' => __( 'Turnstile secret key', 'theme2exsel-core' ), 'type' => 'secret' ),
				array( 'key' => 'allow_ips', 'label' => __( 'Always-allowed IP addresses', 'theme2exsel-core' ), 'type' => 'lines' ),
				array( 'key' => 'login_limit', 'label' => __( 'Failed logins before a 15-minute lock', 'theme2exsel-core' ), 'type' => 'number', 'default' => 5 ),
			),
		)
	);

	theme2exsel_core_register_module(
		'seo',
		array(
			'label'       => __( 'Search and AI visibility', 'theme2exsel-core' ),
			'description' => __( 'Structured data, crawler rules that welcome AI search engines, llms.txt, FAQ schema and IndexNow pings. Yields titles and meta to Yoast SEO or Rank Math when one is active.', 'theme2exsel-core' ),
			'default'     => true,
			'needs_woo'   => false,
			'file'        => $dir . 'seo.php',
			'settings'    => array(
				array( 'key' => 'llms', 'label' => __( 'Serve /llms.txt', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
				array( 'key' => 'llms_intro', 'label' => __( 'llms.txt introduction', 'theme2exsel-core' ), 'type' => 'textarea', 'help' => __( 'Two or three sentences on what the store sells and to whom. Defaults to the site tagline.', 'theme2exsel-core' ) ),
				array( 'key' => 'indexnow', 'label' => __( 'Send IndexNow pings when products change', 'theme2exsel-core' ), 'type' => 'bool', 'default' => false ),
				array( 'key' => 'verify_google', 'label' => __( 'Google site verification code', 'theme2exsel-core' ), 'type' => 'text' ),
				array( 'key' => 'verify_bing', 'label' => __( 'Bing site verification code', 'theme2exsel-core' ), 'type' => 'text' ),
			),
		)
	);

	theme2exsel_core_register_module(
		'social_login',
		array(
			'label'       => __( 'Social sign-in', 'theme2exsel-core' ),
			'description' => __( 'Sign in with Google, Facebook or Amazon on the account page. A button appears only when its keys are filled in.', 'theme2exsel-core' ),
			'default'     => false,
			'file'        => $dir . 'accounts.php',
			'settings'    => array(
				array( 'key' => 'google_id', 'label' => __( 'Google client ID', 'theme2exsel-core' ), 'type' => 'text' ),
				array( 'key' => 'google_secret', 'label' => __( 'Google client secret', 'theme2exsel-core' ), 'type' => 'secret' ),
				array( 'key' => 'facebook_id', 'label' => __( 'Facebook app ID', 'theme2exsel-core' ), 'type' => 'text' ),
				array( 'key' => 'facebook_secret', 'label' => __( 'Facebook app secret', 'theme2exsel-core' ), 'type' => 'secret' ),
				array( 'key' => 'amazon_id', 'label' => __( 'Login with Amazon client ID', 'theme2exsel-core' ), 'type' => 'text' ),
				array( 'key' => 'amazon_secret', 'label' => __( 'Login with Amazon client secret', 'theme2exsel-core' ), 'type' => 'secret' ),
			),
		)
	);

	theme2exsel_core_register_module(
		'invoices',
		array(
			'label'       => __( 'Invoices', 'theme2exsel-core' ),
			'description' => __( 'Numbers paid orders and serves a printable VAT invoice (a pro forma while unpaid) from the account page, the order emails and the admin order screen.', 'theme2exsel-core' ),
			'default'     => true,
			'file'        => $dir . 'orders.php',
			'settings'    => array(
				array( 'key' => 'prefix', 'label' => __( 'Invoice number prefix', 'theme2exsel-core' ), 'type' => 'text', 'default' => 'INV-' ),
				array( 'key' => 'digits', 'label' => __( 'Digits in the number', 'theme2exsel-core' ), 'type' => 'number', 'default' => 6 ),
				array( 'key' => 'footer', 'label' => __( 'Invoice footer text', 'theme2exsel-core' ), 'type' => 'textarea' ),
			),
		)
	);

	theme2exsel_core_register_module(
		'tracking',
		array(
			'label'       => __( 'Shipment tracking', 'theme2exsel-core' ),
			'description' => __( 'Staff add carrier tracking numbers on the order screen; customers see them with tracking links in their account and in the completed-order email.', 'theme2exsel-core' ),
			'default'     => true,
			'file'        => $dir . 'orders.php',
			'settings'    => array(
				array( 'key' => 'carriers', 'label' => __( 'Carriers (name|tracking URL with %s for the number)', 'theme2exsel-core' ), 'type' => 'lines', 'default' => "DHL|https://www.dhl.com/global-en/home/tracking.html?tracking-id=%s\nUPS|https://www.ups.com/track?tracknum=%s\nFedEx|https://www.fedex.com/fedextrack/?trknbr=%s\nDPD|https://www.dpd.co.uk/apps/tracking/?reference=%s\nRoyal Mail|https://www.royalmail.com/track-your-item#/tracking-results/%s" ),
				array( 'key' => 'notify', 'label' => __( 'Email the customer when a tracking number is added', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
			),
		)
	);

	theme2exsel_core_register_module(
		'order_notes',
		array(
			'label'       => __( 'Order email notes', 'theme2exsel-core' ),
			'description' => __( 'Adds minimum-order and delivery notes under each line in order emails, and fills order blocks in Email Template Customizer templates when that plugin is active.', 'theme2exsel-core' ),
			'default'     => true,
			'file'        => $dir . 'orders.php',
		)
	);

	theme2exsel_core_register_module(
		'enquiries',
		array(
			'label'       => __( 'Trade enquiries', 'theme2exsel-core' ),
			'description' => __( 'A trade-enquiry page and form (block and [theme2exsel_enquiry] shortcode) with reference numbers, a copy to the customer and an optional WhatsApp route.', 'theme2exsel-core' ),
			'default'     => true,
			'needs_woo'   => false,
			'file'        => $dir . 'enquiries.php',
			'settings'    => array(
				array( 'key' => 'prefix', 'label' => __( 'Reference prefix', 'theme2exsel-core' ), 'type' => 'text', 'default' => 'ENQ-' ),
				array( 'key' => 'guests', 'label' => __( 'Guests may send enquiries', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
				array( 'key' => 'intro', 'label' => __( 'Form introduction', 'theme2exsel-core' ), 'type' => 'textarea', 'default' => __( 'Tell us what you need, how many and where it should go. A person replies with trade pricing, availability and lead time.', 'theme2exsel-core' ) ),
			),
		)
	);

	theme2exsel_core_register_module(
		'checkout_guards',
		array(
			'label'       => __( 'Checkout safeguards', 'theme2exsel-core' ),
			'description' => __( 'Keeps unpriced items out of checkout, stops an out-of-date basket from overwriting a newer one, enforces minimum quantities and hides express-pay buttons where they would bypass those rules.', 'theme2exsel-core' ),
			'default'     => true,
			'file'        => $dir . 'checkout.php',
			'settings'    => array(
				array( 'key' => 'basket_merge', 'label' => __( 'Merge concurrent basket updates', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
				array( 'key' => 'unpriced_guard', 'label' => __( 'Remove items without a price from the basket', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
				array( 'key' => 'express_guard', 'label' => __( 'Hide express checkout on products that need a minimum quantity or a quote', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
			),
		)
	);

	theme2exsel_core_register_module(
		'pricing',
		array(
			'label'       => __( 'Buying model', 'theme2exsel-core' ),
			'description' => __( 'Who sees prices and who may buy: price on enquiry, prices after sign-in, or prices for everyone, with optional guest checkout for priced items and VAT-number capture.', 'theme2exsel-core' ),
			'default'     => true,
			'file'        => $dir . 'checkout.php',
			'settings'    => array(
				array(
					'key'     => 'model',
					'label'   => __( 'Buying model', 'theme2exsel-core' ),
					'type'    => 'select',
					'default' => 'enquiry',
					'choices' => array(
						'enquiry' => __( 'Price on enquiry (quote list)', 'theme2exsel-core' ),
						'login'   => __( 'Prices after sign-in', 'theme2exsel-core' ),
						'public'  => __( 'Prices for everyone', 'theme2exsel-core' ),
					),
				),
				array( 'key' => 'guest_checkout', 'label' => __( 'Guests may buy priced items', 'theme2exsel-core' ), 'type' => 'bool', 'default' => false ),
				array( 'key' => 'vat_field', 'label' => __( 'Ask business buyers for a VAT number at checkout', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
			),
		)
	);

	theme2exsel_core_register_module(
		'content',
		array(
			'label'       => __( 'Catalogue tools', 'theme2exsel-core' ),
			'description' => __( '301 redirects, display-name overrides for product names that fail the content rules, configurable clean-up of imported descriptions, and store fixes (blank display names, password eye, phone-friendly account page).', 'theme2exsel-core' ),
			'default'     => true,
			'file'        => $dir . 'content.php',
			'settings'    => array(
				array( 'key' => 'redirects', 'label' => __( '301 redirects (old path|new URL, one per line)', 'theme2exsel-core' ), 'type' => 'lines' ),
				array( 'key' => 'clean_patterns', 'label' => __( 'Remove from product descriptions (one regular expression per line)', 'theme2exsel-core' ), 'type' => 'lines', 'help' => __( 'For text an import template adds to every description. Leave empty to change nothing.', 'theme2exsel-core' ) ),
				array( 'key' => 'password_eye', 'label' => __( 'Show-password button on password fields', 'theme2exsel-core' ), 'type' => 'bool', 'default' => true ),
			),
		)
	);

	theme2exsel_core_register_module(
		'assistant',
		array(
			'label'       => __( 'External shopping assistant', 'theme2exsel-core' ),
			'description' => __( 'Connects the theme\'s help panel to your own assistant service and gives that service a signed, read-only catalogue API. The theme\'s built-in rule-based helper works without this.', 'theme2exsel-core' ),
			'default'     => false,
			'file'        => $dir . 'assistant.php',
			'settings'    => array(
				array( 'key' => 'endpoint', 'label' => __( 'Assistant endpoint (HTTPS)', 'theme2exsel-core' ), 'type' => 'url' ),
				array( 'key' => 'secret', 'label' => __( 'Shared secret for the catalogue API', 'theme2exsel-core' ), 'type' => 'secret' ),
				array( 'key' => 'voice', 'label' => __( 'Allow voice input', 'theme2exsel-core' ), 'type' => 'bool', 'default' => false ),
			),
		)
	);

	do_action( 'theme2exsel_core_register_modules' );
}

/* ------------------------------------------------------------------------------------------------
 * Boot
 * --------------------------------------------------------------------------------------------- */

/*
 * Modules load on after_setup_theme (priority 1): late enough that their translated labels never trigger
 * WordPress's "translation loaded too early" notice, early enough for every init, wp and WooCommerce hook.
 */
add_action(
	'after_setup_theme',
	static function () {
		load_plugin_textdomain( 'theme2exsel-core', false, dirname( plugin_basename( __FILE__ ) ) . '/languages' );
		theme2exsel_core_register_bundled_modules();
		$woo    = class_exists( 'WooCommerce' );
		$loaded = array();
		foreach ( theme2exsel_core_modules() as $id => $m ) {
			if ( ! theme2exsel_core_enabled( $id ) || ( $m['needs_woo'] && ! $woo ) || '' === $m['file'] ) {
				continue;
			}
			if ( ! isset( $loaded[ $m['file'] ] ) && is_readable( $m['file'] ) ) {
				require_once $m['file'];
				$loaded[ $m['file'] ] = true;
			}
		}
		require_once THEME2EXSEL_CORE_DIR . 'includes/setup.php';
	},
	1
);

/*
 * The theme's own search/structured-data and checkout-field code ships in this plugin in the packaged suite
 * (plugin territory). Plugins load before the theme's functions.php, so these files are loaded here, at plugin
 * load, when theme2exsel is the active parent theme; the theme then sees the functions and skips its own copies.
 * The files only define functions and register hooks: nothing in them runs before WordPress is ready.
 */
// Not in a request where the theme has already loaded (e.g. the plugin-activation request itself): the theme then
// runs its own copies for that one request, and from the next request on the plugin's copies load first.
/**
 * A module's on/off switch read straight from the stored option, usable at plugin load (before the module registry
 * exists). Unset switches take the bundled default.
 *
 * @param string $id      Module id.
 * @param bool   $default Default when unset.
 * @return bool
 */
function theme2exsel_core_switch_raw( $id, $default ) {
	$saved = get_option( 't2xc_modules', array() );
	return is_array( $saved ) && isset( $saved[ $id ] ) ? (bool) $saved[ $id ] : (bool) $default;
}

if ( 'theme2exsel' === get_option( 'template' ) && ! did_action( 'after_setup_theme' ) && ! function_exists( 'theme2exsel_canonical' ) ) {
	// The relocated search/structured-data layer belongs to the SEO module and loads only while it is on; with it
	// off, the theme falls back to its own minimal canonical URL (Codex r12 Z21). VAT-number capture is part of the
	// buying model's checkout fields.
	$theme2exsel_core_relocated = array();
	if ( theme2exsel_core_switch_raw( 'seo', true ) ) {
		$theme2exsel_core_relocated['theme2exsel_head_tags'] = 'includes/theme-seo.php';
	}
	if ( theme2exsel_core_switch_raw( 'pricing', true ) ) {
		$theme2exsel_core_relocated['theme2exsel_vat_number_formats'] = 'includes/theme-checkout-fields.php';
	}
	foreach ( $theme2exsel_core_relocated as $theme2exsel_core_sentinel => $theme2exsel_core_file ) {
		if ( ! function_exists( $theme2exsel_core_sentinel ) && is_readable( THEME2EXSEL_CORE_DIR . $theme2exsel_core_file ) ) {
			require_once THEME2EXSEL_CORE_DIR . $theme2exsel_core_file;
		}
	}
	unset( $theme2exsel_core_relocated, $theme2exsel_core_sentinel, $theme2exsel_core_file );
}

/*
 * When a setting changes what visitors may see (buying model, module switches, SEO routes), stored copies of pages
 * must not keep serving the old answer (Codex r12 Z4, Z22): supported page caches are purged, the theme's fragment
 * cache is bumped, and rewrite rules are refreshed on the next request. Sites behind an external cache (CDN,
 * Varnish, host cache) are told through the theme2exsel_core_visibility_changed action and the documentation.
 */

/**
 * Purge every page cache this plugin knows how to purge, then announce the change.
 *
 * @param string $reason Why.
 */
function theme2exsel_core_purge_page_caches( $reason = 'settings' ) {
	if ( function_exists( 'theme2exsel_cache_bump' ) ) {
		theme2exsel_cache_bump();
	}
	if ( function_exists( 'wp_cache_clear_cache' ) ) {
		wp_cache_clear_cache();                       // WP Super Cache.
	}
	if ( function_exists( 'w3tc_flush_all' ) ) {
		w3tc_flush_all();                             // W3 Total Cache.
	}
	if ( function_exists( 'rocket_clean_domain' ) ) {
		rocket_clean_domain();                        // WP Rocket.
	}
	if ( function_exists( 'sg_cachepress_purge_cache' ) ) {
		sg_cachepress_purge_cache();                  // SiteGround Optimizer.
	}
	if ( class_exists( 'WpFastestCache' ) && isset( $GLOBALS['wp_fastest_cache'] ) && method_exists( $GLOBALS['wp_fastest_cache'], 'deleteCache' ) ) {
		$GLOBALS['wp_fastest_cache']->deleteCache( true ); // WP Fastest Cache.
	}
	do_action( 'litespeed_purge_all' );               // LiteSpeed Cache.
	do_action( 'wphb_clear_page_cache' );             // Hummingbird.
	do_action( 'breeze_clear_all_cache' );            // Breeze.
	wp_cache_flush();
	do_action( 'theme2exsel_core_visibility_changed', $reason );
}

/**
 * Settings that change visibility: purge caches; settings that change routes: refresh rewrite rules.
 *
 * @param mixed  $old    Old value.
 * @param mixed  $value  New value.
 * @param string $option Option name.
 */
function theme2exsel_core_on_settings_change( $old, $value, $option ) {
	if ( $old === $value ) {
		return;
	}
	theme2exsel_core_purge_page_caches( (string) $option );
	if ( in_array( $option, array( 't2xc_modules', 't2xc_seo' ), true ) ) {
		update_option( 't2xc_flush_rewrites', 1, false );
	}
}
foreach ( array( 't2xc_pricing', 't2xc_modules', 't2xc_seo', 't2xc_checkout_guards' ) as $theme2exsel_core_opt ) {
	add_action( 'update_option_' . $theme2exsel_core_opt, 'theme2exsel_core_on_settings_change', 10, 3 );
	add_action(
		'add_option_' . $theme2exsel_core_opt,
		static function ( $option, $value ) {
			theme2exsel_core_on_settings_change( null, $value, $option );
		},
		10,
		2
	);
}
unset( $theme2exsel_core_opt );

add_action(
	'init',
	static function () {
		if ( get_option( 't2xc_flush_rewrites' ) ) {
			delete_option( 't2xc_flush_rewrites' );
			delete_option( 't2xc_seo_rewrite' );
			flush_rewrite_rules( false );
		}
	},
	PHP_INT_MAX
);

add_action(
	'before_woocommerce_init',
	static function () {
		if ( class_exists( '\Automattic\WooCommerce\Utilities\FeaturesUtil' ) ) {
			\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'custom_order_tables', __FILE__, true );
			\Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'cart_checkout_blocks', __FILE__, true );
		}
	}
);

/* ------------------------------------------------------------------------------------------------
 * Settings screen: WooCommerce → theme2exsel (falls back to Settings when WooCommerce is inactive)
 * --------------------------------------------------------------------------------------------- */

/**
 * The capability that may change these settings.
 *
 * @return string
 */
function theme2exsel_core_cap() {
	return class_exists( 'WooCommerce' ) ? 'manage_woocommerce' : 'manage_options';
}

add_action(
	'admin_menu',
	static function () {
		$parent = class_exists( 'WooCommerce' ) ? 'woocommerce' : 'options-general.php';
		add_submenu_page( $parent, __( 'theme2exsel', 'theme2exsel-core' ), __( 'theme2exsel', 'theme2exsel-core' ), theme2exsel_core_cap(), 'theme2exsel-core', 'theme2exsel_core_render_settings' );
	},
	60
);

add_action(
	'admin_enqueue_scripts',
	static function ( $hook ) {
		if ( false === strpos( (string) $hook, 'theme2exsel' ) ) {
			return;
		}
		$min = ( defined( 'SCRIPT_DEBUG' ) && SCRIPT_DEBUG ) ? '' : '.min';
		$css = file_exists( THEME2EXSEL_CORE_DIR . "assets/core{$min}.css" ) ? "assets/core{$min}.css" : 'assets/core.css';
		wp_enqueue_style( 'theme2exsel-core-admin', THEME2EXSEL_CORE_URL . $css, array(), THEME2EXSEL_CORE_VERSION );
	}
);

/**
 * Sanitize one field value by its type.
 *
 * @param array $field Field spec.
 * @param mixed $raw   Raw value from the form.
 * @param mixed $old   Previously saved value (secrets keep it when the box is left blank).
 * @return mixed
 */
function theme2exsel_core_sanitize_field( array $field, $raw, $old ) {
	$raw = is_string( $raw ) ? wp_unslash( $raw ) : $raw;
	switch ( $field['type'] ) {
		case 'bool':
			return ! empty( $raw ) ? 1 : 0;
		case 'number':
			return '' === $raw || null === $raw ? '' : (string) absint( $raw );
		case 'email':
			$v = sanitize_email( (string) $raw );
			return is_email( $v ) ? $v : '';
		case 'url':
			return esc_url_raw( trim( (string) $raw ), array( 'https', 'http' ) );
		case 'textarea':
			return sanitize_textarea_field( (string) $raw );
		case 'lines':
			// Lines hold URLs with %XX escapes, regular expressions and "name|URL" pairs, so sanitize_text_field()
			// (which strips tags and percent-escapes) would corrupt them. Keep each line's text, drop control
			// characters and invalid UTF-8; every consumer escapes on output. Only manage_woocommerce users save these.
			$lines = preg_split( '/\r\n|\r|\n/', (string) $raw );
			$clean = array();
			foreach ( (array) $lines as $line ) {
				$line = trim( (string) preg_replace( '/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', '', wp_check_invalid_utf8( (string) $line ) ) );
				if ( '' !== $line ) {
					$clean[] = $line;
				}
			}
			return implode( "\n", $clean );
		case 'select':
			$raw = (string) $raw;
			return isset( $field['choices'][ $raw ] ) ? $raw : ( $field['default'] ?? '' );
		case 'secret':
			$raw = trim( (string) $raw );
			return '' === $raw ? (string) $old : sanitize_text_field( $raw );
		default:
			return sanitize_text_field( (string) $raw );
	}
}

/**
 * Render one field.
 *
 * @param string $name  Input name.
 * @param array  $field Field spec.
 * @param mixed  $value Current value.
 */
function theme2exsel_core_render_field( $name, array $field, $value ) {
	$id = sanitize_html_class( str_replace( array( '[', ']' ), '-', $name ) );
	echo '<tr><th scope="row"><label for="' . esc_attr( $id ) . '">' . esc_html( $field['label'] ) . '</label></th><td>';
	switch ( $field['type'] ) {
		case 'bool':
			echo '<input type="hidden" name="' . esc_attr( $name ) . '" value="0"><input type="checkbox" id="' . esc_attr( $id ) . '" name="' . esc_attr( $name ) . '" value="1"' . checked( ! empty( $value ), true, false ) . '>';
			break;
		case 'textarea':
		case 'lines':
			echo '<textarea class="large-text" rows="5" id="' . esc_attr( $id ) . '" name="' . esc_attr( $name ) . '">' . esc_textarea( (string) $value ) . '</textarea>';
			break;
		case 'select':
			echo '<select id="' . esc_attr( $id ) . '" name="' . esc_attr( $name ) . '">';
			foreach ( $field['choices'] as $k => $label ) {
				echo '<option value="' . esc_attr( $k ) . '"' . selected( (string) $value, (string) $k, false ) . '>' . esc_html( $label ) . '</option>';
			}
			echo '</select>';
			break;
		case 'secret':
			$ph = '' !== (string) $value ? __( 'Saved. Type a new value to replace it.', 'theme2exsel-core' ) : '';
			echo '<input type="password" class="regular-text" autocomplete="new-password" id="' . esc_attr( $id ) . '" name="' . esc_attr( $name ) . '" value="" placeholder="' . esc_attr( $ph ) . '">';
			break;
		default:
			$type = in_array( $field['type'], array( 'email', 'url', 'number' ), true ) ? $field['type'] : 'text';
			echo '<input type="' . esc_attr( $type ) . '" class="regular-text" id="' . esc_attr( $id ) . '" name="' . esc_attr( $name ) . '" value="' . esc_attr( (string) $value ) . '">';
	}
	if ( ! empty( $field['help'] ) ) {
		echo '<p class="description">' . esc_html( $field['help'] ) . '</p>';
	}
	echo '</td></tr>';
}

add_action(
	'admin_post_theme2exsel_core_save',
	static function () {
		if ( ! current_user_can( theme2exsel_core_cap() ) ) {
			wp_die( esc_html__( 'You are not allowed to change these settings.', 'theme2exsel-core' ), 403 );
		}
		check_admin_referer( 'theme2exsel_core_save' );
		$tab = isset( $_POST['t2xc_tab'] ) ? sanitize_key( wp_unslash( $_POST['t2xc_tab'] ) ) : 'identity';
		if ( 'identity' === $tab ) {
			$raw = isset( $_POST['t2xc'] ) && is_array( $_POST['t2xc'] ) ? $_POST['t2xc'] : array(); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- sanitised per field below.
			$old = get_option( 't2xc_identity', array() );
			$new = array();
			foreach ( theme2exsel_core_identity_fields() as $field ) {
				$new[ $field['key'] ] = theme2exsel_core_sanitize_field( $field, $raw[ $field['key'] ] ?? '', $old[ $field['key'] ] ?? '' );
			}
			update_option( 't2xc_identity', $new );
		} elseif ( 'modules' === $tab ) {
			$raw = isset( $_POST['t2xc'] ) && is_array( $_POST['t2xc'] ) ? $_POST['t2xc'] : array(); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- booleans only.
			$new = array();
			foreach ( theme2exsel_core_modules() as $id => $m ) {
				$new[ $id ] = ! empty( $raw[ $id ] ) ? 1 : 0;
			}
			update_option( 't2xc_modules', $new );
		} else {
			$modules = theme2exsel_core_modules();
			if ( isset( $modules[ $tab ] ) ) {
				$raw = isset( $_POST['t2xc'] ) && is_array( $_POST['t2xc'] ) ? $_POST['t2xc'] : array(); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- sanitised per field below.
				$old = get_option( 't2xc_' . $tab, array() );
				$old = is_array( $old ) ? $old : array();
				$new = array();
				foreach ( $modules[ $tab ]['settings'] as $field ) {
					$new[ $field['key'] ] = theme2exsel_core_sanitize_field( $field, $raw[ $field['key'] ] ?? '', $old[ $field['key'] ] ?? '' );
				}
				update_option( 't2xc_' . $tab, $new );
			}
		}
		wp_safe_redirect( add_query_arg( array( 'page' => 'theme2exsel-core', 'tab' => $tab, 'updated' => 1 ), admin_url( class_exists( 'WooCommerce' ) ? 'admin.php' : 'options-general.php' ) ) );
		exit;
	}
);

/**
 * The settings screen.
 */
function theme2exsel_core_render_settings() {
	if ( ! current_user_can( theme2exsel_core_cap() ) ) {
		return;
	}
	$modules = theme2exsel_core_modules();
	$tab     = isset( $_GET['tab'] ) ? sanitize_key( wp_unslash( $_GET['tab'] ) ) : 'identity'; // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only tab switch.
	$tabs    = array(
		'identity' => __( 'Store identity', 'theme2exsel-core' ),
		'modules'  => __( 'Modules', 'theme2exsel-core' ),
	);
	foreach ( $modules as $id => $m ) {
		if ( ! empty( $m['settings'] ) && theme2exsel_core_enabled( $id ) ) {
			$tabs[ $id ] = $m['label'];
		}
	}
	if ( ! isset( $tabs[ $tab ] ) ) {
		$tab = 'identity';
	}
	$base = class_exists( 'WooCommerce' ) ? 'admin.php' : 'options-general.php';
	echo '<div class="wrap t2xc-wrap"><h1>' . esc_html__( 'theme2exsel', 'theme2exsel-core' ) . '</h1>';
	echo '<p><a class="button" href="' . esc_url( admin_url( 'themes.php?page=theme2exsel-setup' ) ) . '">' . esc_html__( 'Run the setup wizard', 'theme2exsel-core' ) . '</a></p>';
	if ( isset( $_GET['updated'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- display only.
		echo '<div class="notice notice-success is-dismissible"><p>' . esc_html__( 'Settings saved.', 'theme2exsel-core' ) . '</p></div>';
	}
	echo '<nav class="nav-tab-wrapper">';
	foreach ( $tabs as $id => $label ) {
		$url = add_query_arg( array( 'page' => 'theme2exsel-core', 'tab' => $id ), admin_url( $base ) );
		echo '<a class="nav-tab' . ( $id === $tab ? ' nav-tab-active' : '' ) . '" href="' . esc_url( $url ) . '">' . esc_html( $label ) . '</a>';
	}
	echo '</nav><form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '">';
	wp_nonce_field( 'theme2exsel_core_save' );
	echo '<input type="hidden" name="action" value="theme2exsel_core_save"><input type="hidden" name="t2xc_tab" value="' . esc_attr( $tab ) . '">';
	echo '<table class="form-table" role="presentation">';
	if ( 'identity' === $tab ) {
		$saved = get_option( 't2xc_identity', array() );
		foreach ( theme2exsel_core_identity_fields() as $field ) {
			theme2exsel_core_render_field( 't2xc[' . $field['key'] . ']', $field, $saved[ $field['key'] ] ?? '' );
		}
	} elseif ( 'modules' === $tab ) {
		$switches = theme2exsel_core_switches();
		foreach ( $modules as $id => $m ) {
			$field = array( 'key' => $id, 'label' => $m['label'], 'type' => 'bool', 'help' => $m['description'] . ( $m['needs_woo'] && ! class_exists( 'WooCommerce' ) ? ' ' . __( '(Needs WooCommerce.)', 'theme2exsel-core' ) : '' ) );
			theme2exsel_core_render_field( 't2xc[' . $id . ']', $field, $switches[ $id ] );
		}
	} else {
		$saved = get_option( 't2xc_' . $tab, array() );
		$saved = is_array( $saved ) ? $saved : array();
		echo '<p>' . esc_html( $modules[ $tab ]['description'] ) . '</p>';
		foreach ( $modules[ $tab ]['settings'] as $field ) {
			$value = array_key_exists( $field['key'], $saved ) ? $saved[ $field['key'] ] : ( $field['default'] ?? '' );
			theme2exsel_core_render_field( 't2xc[' . $field['key'] . ']', $field, $value );
		}
	}
	echo '</table>';
	submit_button();
	echo '</form></div>';
}

/* ------------------------------------------------------------------------------------------------
 * Small shared helpers
 * --------------------------------------------------------------------------------------------- */

/**
 * Whether the database offers real named locks (MySQL / MariaDB). The SQLite integration emulates GET_LOCK with a
 * dummy answer that must never be taken as a held lock.
 *
 * @return bool
 */
function theme2exsel_core_db_has_locks() {
	global $wpdb;
	if ( ( defined( 'DB_ENGINE' ) && 'sqlite' === strtolower( (string) DB_ENGINE ) ) || ( class_exists( 'WP_SQLite_DB' ) && $wpdb instanceof WP_SQLite_DB ) ) {
		return false;
	}
	return (bool) apply_filters( 'theme2exsel_core_db_has_locks', true );
}

/**
 * Take a named database lock. True only when the database really holds it for this connection.
 *
 * @param string $name    Lock name (64 chars max).
 * @param int    $timeout Seconds to wait.
 * @return bool
 */
function theme2exsel_core_db_lock( $name, $timeout = 5 ) {
	if ( ! theme2exsel_core_db_has_locks() ) {
		return false;
	}
	global $wpdb;
	$got = $wpdb->get_var( $wpdb->prepare( 'SELECT GET_LOCK(%s, %d)', substr( (string) $name, 0, 64 ), (int) $timeout ) );
	return '1' === (string) $got;
}

/**
 * Release a named database lock taken with theme2exsel_core_db_lock().
 *
 * @param string $name Lock name.
 */
function theme2exsel_core_db_unlock( $name ) {
	if ( theme2exsel_core_db_has_locks() ) {
		global $wpdb;
		$wpdb->query( $wpdb->prepare( 'SELECT RELEASE_LOCK(%s)', substr( (string) $name, 0, 64 ) ) );
	}
}

/**
 * Base64url-encode bytes (OAuth state, PKCE, signed tokens). Uses libsodium, which WordPress always provides
 * (natively or through its bundled sodium_compat).
 *
 * @param string $bin Bytes.
 * @return string
 */
function theme2exsel_core_b64url_encode( $bin ) {
	return '' === (string) $bin ? '' : sodium_bin2base64( (string) $bin, SODIUM_BASE64_VARIANT_URLSAFE_NO_PADDING );
}

/**
 * Decode base64url text (with or without padding). Returns '' for invalid input.
 *
 * @param string $text Encoded text.
 * @return string
 */
function theme2exsel_core_b64url_decode( $text ) {
	$text = rtrim( trim( (string) $text ), '=' );
	if ( '' === $text || ! preg_match( '/^[A-Za-z0-9_-]+$/', $text ) ) {
		return '';
	}
	try {
		return sodium_base642bin( $text, SODIUM_BASE64_VARIANT_URLSAFE_NO_PADDING );
	} catch ( \Throwable $e ) {
		return '';
	}
}

/**
 * The lines of a `lines` setting as an array.
 *
 * @param string $id  Module id.
 * @param string $key Setting key.
 * @return string[]
 */
function theme2exsel_core_lines( $id, $key ) {
	$raw = (string) theme2exsel_core_get( $id, $key, '' );
	return array_values( array_filter( array_map( 'trim', preg_split( '/\r\n|\r|\n/', $raw ) ), 'strlen' ) );
}

/**
 * Whether the visitor accepted marketing cookies (consent module). With the consent module off the site owner
 * is responsible for consent, so marketing tags follow the `theme2exsel_core_marketing_allowed` filter (default false).
 *
 * @return bool
 */
function theme2exsel_core_marketing_allowed() {
	$allowed = false;
	if ( theme2exsel_core_enabled( 'consent' ) && function_exists( 'theme2exsel_core_consent_level' ) ) {
		$allowed = 'all' === theme2exsel_core_consent_level();
	}
	return (bool) apply_filters( 'theme2exsel_core_marketing_allowed', $allowed );
}

register_activation_hook(
	__FILE__,
	static function () {
		add_option( 't2xc_installed', THEME2EXSEL_CORE_VERSION );
		set_transient( 't2xc_activation_redirect', 1, 60 );
	}
);
