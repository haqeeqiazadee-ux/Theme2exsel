<?php
/**
 * theme2exsel family layer (theme-family parent delta D1).
 *
 * Inert unless the active child theme declares add_theme_support( 'theme2exsel-family' ) and
 * ships a site-profile.json. It renders the shared header belt, footer, profile pages, module
 * panels and gated forms in the parent's own classes and tokens. Data comes only from the
 * child's profile and, through the 'theme2exsel_family_module_view' filter, from the platform
 * bridge plugin. Without the bridge every module renders its disabled state.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/** Is a family child active? */
function theme2exsel_family_active() {
	return function_exists( 'current_theme_supports' ) && current_theme_supports( 'theme2exsel-family' );
}

/**
 * The active child's site profile (decoded site-profile.json), or array() when absent/invalid.
 *
 * @return array
 */
function theme2exsel_family_profile() {
	if ( isset( $GLOBALS['theme2exsel_family_profile'] ) ) {
		return $GLOBALS['theme2exsel_family_profile'];
	}
	$profile = array();
	$GLOBALS['theme2exsel_family_profile'] = &$profile;
	if ( ! theme2exsel_family_active() ) {
		return $profile;
	}
	$file = get_stylesheet_directory() . '/site-profile.json';
	if ( ! is_readable( $file ) ) {
		return $profile;
	}
	$data = json_decode( (string) file_get_contents( $file ), true ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents -- a local theme file.
	if ( is_array( $data ) && isset( $data['id'], $data['slug'] ) && '1.0' === ( $data['schema_version'] ?? '' ) && get_stylesheet() === $data['slug'] ) {
		$profile = $data;
	}
	return $profile;
}

/** Forget the cached profile (a test harness switches the active child between renders). */
function theme2exsel_family_reset() {
	unset( $GLOBALS['theme2exsel_family_profile'] );
}

/**
 * Gate state: open only when the profile opens it with a recorded approval, the gate is not
 * permanent, and no filter (the bridge) closes it. A filter can close a gate, never open it.
 *
 * @param string $key Gate key.
 * @return bool
 */
function theme2exsel_family_gate( $key ) {
	$profile = theme2exsel_family_profile();
	$gate    = isset( $profile['gates'][ $key ] ) && is_array( $profile['gates'][ $key ] ) ? $profile['gates'][ $key ] : null;
	if ( ! $gate || empty( $gate['open'] ) || ! empty( $gate['permanent'] ) ) {
		return false;
	}
	$approval = isset( $gate['approval'] ) && is_array( $gate['approval'] ) ? $gate['approval'] : array();
	foreach ( array( 'ref', 'approved_by', 'date' ) as $field ) {
		if ( empty( $approval[ $field ] ) ) {
			return false;
		}
	}
	return true === (bool) apply_filters( 'theme2exsel_family_gate', true, $key, $profile );
}

/**
 * Current interface language: a public language of this profile, chosen by ?t2xlang= or the
 * t2x_lang cookie; non-default languages only while their interface gate is open.
 *
 * @return string
 */
function theme2exsel_family_lang() {
	$profile = theme2exsel_family_profile();
	$langs   = isset( $profile['market']['public_languages'] ) ? (array) $profile['market']['public_languages'] : array( 'en' );
	$default = $langs ? (string) reset( $langs ) : 'en';
	$want    = '';
	if ( isset( $_GET['t2xlang'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- a display preference.
		$want = sanitize_key( wp_unslash( $_GET['t2xlang'] ) ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
	} elseif ( isset( $_COOKIE['t2x_lang'] ) ) {
		$want = sanitize_key( wp_unslash( $_COOKIE['t2x_lang'] ) );
	}
	if ( $want && $want !== $default && in_array( $want, $langs, true ) && theme2exsel_family_gate( 'urdu_interface' ) ) {
		return $want;
	}
	return $default;
}

/** Is the current interface language right-to-left? */
function theme2exsel_family_rtl() {
	$profile = theme2exsel_family_profile();
	return in_array( theme2exsel_family_lang(), isset( $profile['market']['rtl_languages'] ) ? (array) $profile['market']['rtl_languages'] : array(), true );
}

/**
 * Profile copy in the current interface language (the profile's own reviewed strings; English
 * when no translation is held).
 *
 * @param string $text English text.
 * @return string
 */
function theme2exsel_family_t( $text ) {
	$profile = theme2exsel_family_profile();
	$lang    = theme2exsel_family_lang();
	if ( isset( $profile['i18n'][ $lang ][ $text ] ) ) {
		return (string) $profile['i18n'][ $lang ][ $text ];
	}
	return (string) $text;
}

/**
 * Keys that never reach public output, whatever a provider returns (defence in depth; the
 * bridge applies its own allowlist server-side first).
 *
 * @return string[]
 */
function theme2exsel_family_forbidden_keys() {
	return array( 'upi', 'product_key', 'universal_id', 'supplier', 'supplier_id', 'supplier_name', 'cost', 'unit_cost', 'supplier_cost', 'landed_cost', 'internal_margin', 'margin_internal', 'score_weights', 'weights', 'signing_secret', 'secret', 'api_key', 'token', 'tenant_id', 'store_id' );
}

/**
 * Reduce a module view to the public view-model contract (t2x.view.v1).
 *
 * @param mixed $view Raw view.
 * @return array
 */
function theme2exsel_family_public_view( $view ) {
	$states = array( 'ok', 'empty', 'disabled', 'unavailable', 'error', 'loading' );
	$view   = is_array( $view ) ? $view : array();
	$out    = array(
		'state'      => isset( $view['state'] ) && in_array( $view['state'], $states, true ) ? $view['state'] : 'unavailable',
		'message'    => isset( $view['message'] ) && is_scalar( $view['message'] ) ? (string) $view['message'] : '',
		'preview'    => ! empty( $view['preview'] ),
		'fetched_at' => isset( $view['fetched_at'] ) && is_scalar( $view['fetched_at'] ) ? (string) $view['fetched_at'] : '',
		'stale'      => ! empty( $view['stale'] ),
		'columns'    => array(),
		'items'      => array(),
		'code'       => array(),
	);
	$forbidden = theme2exsel_family_forbidden_keys();
	foreach ( isset( $view['items'] ) && is_array( $view['items'] ) ? array_slice( $view['items'], 0, 100 ) : array() as $item ) {
		if ( ! is_array( $item ) ) {
			continue;
		}
		$row = array(
			'key'      => isset( $item['key'] ) && is_scalar( $item['key'] ) ? (string) $item['key'] : '',
			'title'    => isset( $item['title'] ) && is_scalar( $item['title'] ) ? (string) $item['title'] : '',
			'subtitle' => isset( $item['subtitle'] ) && is_scalar( $item['subtitle'] ) ? (string) $item['subtitle'] : '',
			'badges'   => array(),
			'fields'   => array(),
			'actions'  => array(),
		);
		foreach ( isset( $item['badges'] ) && is_array( $item['badges'] ) ? $item['badges'] : array() as $b ) {
			if ( is_array( $b ) && isset( $b['label'] ) && is_scalar( $b['label'] ) ) {
				$row['badges'][] = array( 'label' => (string) $b['label'], 'tone' => isset( $b['tone'] ) && in_array( $b['tone'], array( 'ok', 'warn', 'bad', 'info', 'muted' ), true ) ? $b['tone'] : 'info' );
			}
		}
		foreach ( isset( $item['fields'] ) && is_array( $item['fields'] ) ? $item['fields'] : array() as $f ) {
			if ( ! is_array( $f ) || ! isset( $f['label'], $f['value'] ) || ! is_scalar( $f['value'] ) ) {
				continue;
			}
			$name = isset( $f['name'] ) ? strtolower( (string) $f['name'] ) : '';
			if ( '' !== $name && in_array( $name, $forbidden, true ) ) {
				continue;
			}
			$row['fields'][] = array( 'label' => (string) $f['label'], 'value' => (string) $f['value'], 'name' => $name );
		}
		foreach ( isset( $item['actions'] ) && is_array( $item['actions'] ) ? $item['actions'] : array() as $a ) {
			if ( is_array( $a ) && isset( $a['label'] ) ) {
				$row['actions'][] = array(
					'label'   => (string) $a['label'],
					'action'  => isset( $a['action'] ) ? sanitize_key( (string) $a['action'] ) : '',
					'url'     => isset( $a['url'] ) ? (string) $a['url'] : '',
					'enabled' => ! empty( $a['enabled'] ),
					'reason'  => isset( $a['reason'] ) ? (string) $a['reason'] : '',
					'data'    => isset( $a['data'] ) && is_array( $a['data'] ) ? array_intersect_key( $a['data'], array_flip( array( 'ref', 'title', 'qty', 'moq' ) ) ) : array(),
				);
			}
		}
		$out['items'][] = $row;
	}
	foreach ( isset( $view['code'] ) && is_array( $view['code'] ) ? $view['code'] : array() as $c ) {
		if ( is_array( $c ) && isset( $c['label'], $c['body'] ) ) {
			$out['code'][] = array( 'label' => (string) $c['label'], 'body' => (string) $c['body'] );
		}
	}
	return $out;
}

/**
 * A module's view model: the bridge supplies it; without one the module is unavailable.
 *
 * @param string $module  Module key.
 * @param array  $context Section context.
 * @return array
 */
function theme2exsel_family_module_view( $module, $context = array() ) {
	$profile = theme2exsel_family_profile();
	$default = array(
		'state'   => 'unavailable',
		'message' => __( 'This feature is not connected yet.', 'theme2exsel' ),
	);
	if ( ! in_array( $module, isset( $profile['modules'] ) ? (array) $profile['modules'] : array(), true ) ) {
		return theme2exsel_family_public_view( $default );
	}
	$view = apply_filters( 'theme2exsel_family_module_view', $default, $module, $context, $profile );
	return theme2exsel_family_public_view( $view );
}

/**
 * URL of a profile nav/link target.
 *
 * @param array $target page|route|url.
 * @return string
 */
function theme2exsel_family_url( $target ) {
	if ( ! empty( $target['page'] ) ) {
		$page = get_page_by_path( (string) $target['page'] );
		return $page ? (string) get_permalink( $page ) : home_url( '/' . sanitize_title( (string) $target['page'] ) . '/' );
	}
	if ( ! empty( $target['route'] ) ) {
		return (string) theme2exsel_route( (string) $target['route'] );
	}
	return '';
}

/** The page entry of the profile for a slug, or null. */
function theme2exsel_family_page( $slug ) {
	$profile = theme2exsel_family_profile();
	foreach ( isset( $profile['pages'] ) ? (array) $profile['pages'] : array() as $page ) {
		if ( isset( $page['slug'] ) && $page['slug'] === $slug ) {
			return $page;
		}
	}
	return null;
}

/** Wordmark from the profile ("exsel<span>.trade</span>"). */
function theme2exsel_family_wordmark_html() {
	$profile = theme2exsel_family_profile();
	$parts   = isset( $profile['brand']['wordmark'] ) ? (array) $profile['brand']['wordmark'] : array();
	if ( 2 === count( $parts ) ) {
		return esc_html( $parts[0] ) . '<span>' . esc_html( $parts[1] ) . '</span>';
	}
	return esc_html( isset( $profile['brand']['name'] ) ? $profile['brand']['name'] : theme2exsel_site_name() );
}

/**
 * Theme options that carry market facts follow the profile, so a US child never inherits the
 * parent's UK defaults on parent templates (search, product pages).
 */
function theme2exsel_family_theme_mods() {
	$profile = theme2exsel_family_profile();
	if ( ! $profile ) {
		return;
	}
	// WordPress keeps Customizer values per stylesheet, so switching a live site from the parent
	// to its child would silently drop the site's logo, menus, enquiry mailbox and every t2x_*
	// setting. The child reads the parent's saved values underneath its own (its own win).
	$child  = get_stylesheet();
	$parent = get_template();
	if ( $child !== $parent ) {
		$inherit = static function ( $mods ) use ( $parent ) {
			$base = get_option( 'theme_mods_' . $parent, array() );
			return array_merge( is_array( $base ) ? $base : array(), is_array( $mods ) ? $mods : array() );
		};
		add_filter( 'option_theme_mods_' . $child, $inherit );
		add_filter( 'default_option_theme_mods_' . $child, $inherit );
	}
	$deliver = isset( $profile['header']['deliver_to'] ) ? (string) $profile['header']['deliver_to'] : '';
	$region  = isset( $profile['market']['region'] ) ? (string) $profile['market']['region'] : '';
	$map     = array(
		't2x_deliver_to'     => $deliver,
		't2x_locale_pills'   => trim( $deliver . ( $deliver ? ', ' : '' ) . 'English', ', ' ),
		't2x_terms_approved' => false,
		't2x_show_prices'    => theme2exsel_family_gate( 'prices_public' ),
	);
	foreach ( isset( $profile['home']['sections'] ) ? (array) $profile['home']['sections'] : array() as $section ) {
		if ( 'hero' === ( $section['type'] ?? '' ) && ! empty( $section['kicker'] ) ) {
			$map['t2x_answer_kicker'] = (string) $section['kicker'];
			break;
		}
	}
	if ( ! empty( $profile['seller']['contact_email'] ) ) {
		$map['t2x_enquiry_email'] = (string) $profile['seller']['contact_email'];
	}
	if ( 'parent' === ( $profile['home']['template'] ?? '' ) ) {
		// The reference site (P1) keeps its own Customizer values; only the price gate applies.
		$map = array( 't2x_show_prices' => $map['t2x_show_prices'] );
	}
	foreach ( $map as $key => $value ) {
		add_filter(
			'theme_mod_' . $key,
			static function () use ( $value ) {
				return $value;
			},
			20
		);
	}
	add_filter( 'theme2exsel_show_prices', 'theme2exsel_family_show_prices', 20 );
	// Structured data and offer destination follow the profile market, never the parent's GB default.
	$country = array( 'UK' => 'GB', 'US' => 'US', 'PK' => 'PK' );
	if ( isset( $country[ $region ] ) ) {
		$dest = $country[ $region ];
		add_filter(
			'theme2exsel_default_destination',
			static function () use ( $dest ) {
				return $dest;
			},
			20
		);
	} else {
		// A worldwide profile has no single areaServed country: publish no site-level JSON-LD
		// rather than the parent's GB fallback.
		add_filter( 'theme2exsel_output_jsonld', '__return_false', 20 );
	}
}

/** Prices render only while the profile's price gate is open. */
function theme2exsel_family_show_prices( $show ) {
	return $show && theme2exsel_family_gate( 'prices_public' );
}

/** Boot the family layer for a supporting child. */
function theme2exsel_family_boot() {
	if ( ! theme2exsel_family_active() || ! theme2exsel_family_profile() ) {
		return;
	}
	theme2exsel_family_theme_mods();
	add_action( 'wp_enqueue_scripts', 'theme2exsel_family_enqueue', 20 );
	add_filter( 'body_class', 'theme2exsel_family_body_class' );
	add_filter( 'language_attributes', 'theme2exsel_family_language_attributes' );
	add_filter( 'wp_robots', 'theme2exsel_family_robots' );
	add_action( 'wp_footer', 'theme2exsel_family_print_data', 6 );
	// The parent's 31-locale hreflang alternates are a language publication: a family site
	// publishes only its profile's public languages (P9 US English only; P1 EU locales wait for
	// the eu_routes gate), so the parent's alternates are removed here.
	remove_action( 'wp_head', 'theme2exsel_locale_hreflang_tags', 6 );
}
add_action( 'after_setup_theme', 'theme2exsel_family_boot', 30 );

/** Family stylesheet and script (only for family children). */
function theme2exsel_family_enqueue() {
	$ver = THEME2EXSEL_VERSION . '.family1';
	wp_enqueue_style( 'theme2exsel-family', THEME2EXSEL_URI . '/assets/css/family.css', array( 'theme2exsel' ), $ver );
	wp_enqueue_script( 'theme2exsel-family', THEME2EXSEL_URI . '/assets/js/family.js', array(), $ver, array( 'in_footer' => true, 'strategy' => 'defer' ) );
}

/** Body classes: the site id and mode. */
function theme2exsel_family_body_class( $classes ) {
	$profile   = theme2exsel_family_profile();
	$classes[] = 't2x-family';
	$classes[] = 't2x-site-' . sanitize_html_class( strtolower( $profile['id'] ) );
	$classes[] = 't2x-mode-' . sanitize_html_class( str_replace( '_', '-', (string) $profile['mode'] ) );
	if ( theme2exsel_family_rtl() ) {
		$classes[] = 't2x-rtl';
	}
	return $classes;
}

/** lang/dir for the chosen interface language. */
function theme2exsel_family_language_attributes( $output ) {
	$lang = theme2exsel_family_lang();
	$output = preg_replace( '/\s*(lang|dir)="[^"]*"/', '', (string) $output );
	return trim( $output . ' lang="' . esc_attr( 'ur' === $lang ? 'ur-PK' : str_replace( '_', '-', (string) ( theme2exsel_family_profile()['market']['default_locale'] ?? 'en' ) ) ) . '" dir="' . ( theme2exsel_family_rtl() ? 'rtl' : 'ltr' ) . '"' );
}

/** noindex for profiles that must stay out of search (P6 internal, P9 duplicate catalogue). */
function theme2exsel_family_robots( $robots ) {
	$profile = theme2exsel_family_profile();
	if ( ! empty( $profile['market']['noindex'] ) ) {
		$robots['noindex']  = true;
		$robots['nofollow'] = true;
	}
	return $robots;
}

/** Endpoints and copy the family script reads (JSON island, never inline executable code). */
function theme2exsel_family_script_data() {
	$profile = theme2exsel_family_profile();
	$data    = array(
		'site'      => (string) $profile['id'],
		'rest'      => '',
		'nonce'     => '',
		'lang'      => theme2exsel_family_lang(),
		'i18n'      => array(
			'sending'  => __( 'Sending...', 'theme2exsel' ),
			'sent'     => __( 'Received. Reference: %s', 'theme2exsel' ),
			'failed'   => __( 'Could not send. Nothing was saved. Please try again later.', 'theme2exsel' ),
			'saved'    => __( 'Saved in this browser.', 'theme2exsel' ),
			'removed'  => __( 'Removed from saved items.', 'theme2exsel' ),
			'empty'    => __( 'Nothing saved yet.', 'theme2exsel' ),
			'fileType' => __( 'Choose a CSV or XLSX file up to 5 MB.', 'theme2exsel' ),
			'shown'    => __( '%1$d of %2$d shown.', 'theme2exsel' ),
			'copied'   => __( 'Copied.', 'theme2exsel' ),
		),
	);
	if ( (bool) apply_filters( 'theme2exsel_family_rest_available', false ) ) {
		$data['rest']  = esc_url_raw( rest_url( 't2xb/v1/' ) );
		$data['nonce'] = wp_create_nonce( 'wp_rest' );
	}
	return $data;
}

/** Print the family data island. */
function theme2exsel_family_print_data() {
	echo '<script type="application/json" id="t2x-family-data">' . wp_json_encode( theme2exsel_family_script_data(), JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_UNESCAPED_UNICODE ) . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- JSON_HEX_TAG.
}

/** Header belt and nav strip for family children (parent classes, profile content). */
function theme2exsel_family_header() {
	$profile = theme2exsel_family_profile();
	$header  = isset( $profile['header'] ) ? (array) $profile['header'] : array();
	$actions = isset( $header['actions'] ) ? (array) $header['actions'] : array();
	$html    = '<header class="hd hd--family" id="top" role="banner"><div class="wrap hd__belt">';
	$html   .= '<a class="hd__logo" href="' . esc_url( home_url( '/' ) ) . '">' . theme2exsel_family_wordmark_html() . '</a>';
	if ( ! empty( $header['deliver_to'] ) ) {
		$html .= '<p class="hd__loc">' . theme2exsel_icon( 'pin', 'hd__pin' ) . '<span><small>' . esc_html__( 'Deliver to', 'theme2exsel' ) . '</small><b>' . esc_html( $header['deliver_to'] ) . '</b></span></p>';
	}
	if ( 'catalogue' === ( $header['search'] ?? '' ) ) {
		ob_start();
		get_template_part( 'searchform' );
		$html .= (string) ob_get_clean();
	} else {
		$label = sprintf( /* translators: %s: site name */ __( 'Search %s', 'theme2exsel' ), (string) $profile['brand']['name'] );
		$html .= '<form class="hd__search hd__search--site" role="search" action="' . esc_url( home_url( '/' ) ) . '" method="get"><input type="search" name="s" value="' . esc_attr( get_search_query() ) . '" aria-label="' . esc_attr( $label ) . '" placeholder="' . esc_attr( $label ) . '"><button type="submit" aria-label="' . esc_attr__( 'Search', 'theme2exsel' ) . '">' . theme2exsel_icon( 'search' ) . '</button></form>';
	}
	foreach ( $actions as $action ) {
		$html .= theme2exsel_family_header_action( (string) $action, $profile );
	}
	$html .= '</div><nav class="hd__nav" aria-label="' . esc_attr__( 'Site', 'theme2exsel' ) . '"><div class="wrap hd__nav-inner">';
	$current = trim( (string) wp_parse_url( isset( $_SERVER['REQUEST_URI'] ) ? esc_url_raw( wp_unslash( $_SERVER['REQUEST_URI'] ) ) : '', PHP_URL_PATH ), '/' );
	foreach ( isset( $profile['nav'] ) ? (array) $profile['nav'] : array() as $item ) {
		$url = theme2exsel_family_url( $item );
		if ( '' === $url ) {
			continue;
		}
		$is  = ! empty( $item['page'] ) && $current === $item['page'];
		$html .= '<a href="' . esc_url( $url ) . '"' . ( $is ? ' aria-current="page"' : '' ) . '>' . esc_html( theme2exsel_family_t( (string) $item['label'] ) ) . '</a>';
	}
	$html .= '</div></nav></header>';
	echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped at each insertion.
}

/**
 * One belt action.
 *
 * @param string $action  Action key.
 * @param array  $profile Profile.
 * @return string Escaped HTML.
 */
function theme2exsel_family_header_action( $action, $profile ) {
	$link = static function ( $url, $small, $big, $mod ) {
		if ( '' === $url ) {
			return '';
		}
		return '<a class="hd__act hd__act--' . esc_attr( $mod ) . '" href="' . esc_url( $url ) . '"><span class="hd__txt"><small>' . esc_html( $small ) . '</small><b>' . esc_html( $big ) . '</b></span></a>';
	};
	$hello = is_user_logged_in() ? sprintf( /* translators: %s: name */ __( 'Hello, %s', 'theme2exsel' ), wp_get_current_user()->display_name ) : __( 'Hello, sign in', 'theme2exsel' );
	switch ( $action ) {
		case 'account':
			return $link( (string) theme2exsel_route( 'account' ), $hello, __( 'Account', 'theme2exsel' ), 'acct' );
		case 'orders':
			return $link( (string) ( theme2exsel_route( 'orders' ) ? theme2exsel_route( 'orders' ) : theme2exsel_route( 'account' ) ), __( 'Returns', 'theme2exsel' ), __( '& Orders', 'theme2exsel' ), 'orders' );
		case 'quote_list':
			return '<button type="button" class="hd__act hd__act--quote" id="quote-open" aria-haspopup="dialog" aria-controls="quote-panel">' . theme2exsel_icon( 'list' ) . '<span class="hd__txt"><small>' . esc_html__( 'Your', 'theme2exsel' ) . '</small><b><span class="hd__lbl">' . esc_html__( 'Quote list', 'theme2exsel' ) . '</span> <span id="quote-count" aria-live="polite"></span></b></span></button>';
		case 'basket':
			return $link( (string) theme2exsel_route( 'cart' ), __( 'Your', 'theme2exsel' ), __( 'Basket', 'theme2exsel' ), 'cart' );
		case 'saved':
			return $link( theme2exsel_family_url( array( 'page' => 'saved-research' ) ), __( 'Your', 'theme2exsel' ), theme2exsel_family_t( 'Saved research' ), 'saved' );
		case 'saved_lists':
			return $link( theme2exsel_family_url( array( 'page' => 'saved-lists' ) ), __( 'Your', 'theme2exsel' ), __( 'Saved lists', 'theme2exsel' ), 'saved' );
		case 'workspace':
			return $link( theme2exsel_family_url( array( 'page' => 'workspace' ) ), __( 'Your', 'theme2exsel' ), __( 'Workspace', 'theme2exsel' ), 'workspace' );
		case 'usage':
			return $link( theme2exsel_family_url( array( 'page' => 'usage' ) ), __( 'Plan', 'theme2exsel' ), __( '& Usage', 'theme2exsel' ), 'usage' );
		case 'enquire':
			return $link( theme2exsel_family_url( array( 'page' => 'work-with-us' ) ), __( 'Agency', 'theme2exsel' ), __( 'Work with us', 'theme2exsel' ), 'enquire' );
		case 'language':
			$langs = isset( $profile['market']['public_languages'] ) ? (array) $profile['market']['public_languages'] : array();
			if ( count( $langs ) < 2 || ! theme2exsel_family_gate( 'urdu_interface' ) ) {
				return '';
			}
			$cur   = theme2exsel_family_lang();
			$other = $cur === $langs[0] ? $langs[1] : $langs[0];
			$names = array( 'en' => 'English', 'ur' => 'اردو' );
			return '<a class="hd__act hd__act--lang" href="' . esc_url( add_query_arg( 't2xlang', $other ) ) . '" hreflang="' . esc_attr( $other ) . '" lang="' . esc_attr( $other ) . '"><span class="hd__txt"><small>' . esc_html( theme2exsel_family_t( 'Language' ) ) . '</small><b>' . esc_html( $names[ $other ] ?? $other ) . '</b></span></a>';
	}
	return '';
}

/** Footer for family children: columns from the profile, seller line, preview label. */
function theme2exsel_family_footer() {
	$profile = theme2exsel_family_profile();
	$links   = array();
	foreach ( isset( $profile['nav'] ) ? (array) $profile['nav'] : array() as $item ) {
		$url = theme2exsel_family_url( $item );
		if ( '' !== $url ) {
			$links[] = '<li><a href="' . esc_url( $url ) . '">' . esc_html( theme2exsel_family_t( (string) $item['label'] ) ) . '</a></li>';
		}
	}
	$legal = array();
	foreach ( array( 'terms' => __( 'Terms', 'theme2exsel' ), 'privacy' => __( 'Privacy policy', 'theme2exsel' ) ) as $route => $label ) {
		$url = (string) theme2exsel_route( $route );
		if ( '' !== $url ) {
			$legal[] = '<li><a href="' . esc_url( $url ) . '">' . esc_html( $label ) . '</a></li>';
		}
	}
	$seller = ! empty( $profile['seller']['entity'] ) ? (string) $profile['seller']['entity'] : (string) $profile['brand']['name'];
	$email  = ! empty( $profile['seller']['contact_email'] ) ? (string) $profile['seller']['contact_email'] : '';
	$html   = '<footer class="ft ft--amz ft--family" role="contentinfo"><a class="ft__top" href="#top">' . esc_html__( 'Back to top', 'theme2exsel' ) . '</a>'
		. '<div class="ftz__nav"><nav class="wrap ftz__cols" aria-label="' . esc_attr__( 'Footer', 'theme2exsel' ) . '"><div class="ft__col"><h2>' . esc_html( (string) $profile['brand']['name'] ) . '</h2><ul>' . implode( '', $links ) . '</ul></div>'
		. ( $email ? '<div class="ft__col"><h2>' . esc_html__( 'Contact', 'theme2exsel' ) . '</h2><ul><li><a href="' . esc_url( 'mailto:' . $email, array( 'mailto' ) ) . '">' . esc_html( $email ) . '</a></li></ul></div>' : '' )
		. '</nav></div>'
		. '<div class="ftz__brand"><div class="wrap ftz__brand-in"><a class="ft__logo" href="' . esc_url( home_url( '/' ) ) . '">' . theme2exsel_family_wordmark_html() . '</a></div></div>'
		. '<div class="ftz__legal"><div class="wrap">' . ( $legal ? '<nav aria-label="' . esc_attr__( 'Legal', 'theme2exsel' ) . '"><ul class="ftz__legal-links">' . implode( '', $legal ) . '</ul></nav>' : '' )
		. '<p class="ftz__copy">&copy; ' . esc_html( wp_date( 'Y' ) . ' ' . $seller ) . '</p></div></div></footer>';
	echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped at each insertion.
	if ( in_array( 'quote_list', isset( $profile['header']['actions'] ) ? (array) $profile['header']['actions'] : array(), true ) ) {
		theme2exsel_quote_panel();
	} else {
		echo '<p class="toast" id="toast" role="status" aria-live="polite"></p>';
	}
}

/** Home page sections of the profile. */
function theme2exsel_family_render_home() {
	$profile = theme2exsel_family_profile();
	echo '<main id="main" class="fam fam--home">';
	foreach ( isset( $profile['home']['sections'] ) ? (array) $profile['home']['sections'] : array() as $i => $section ) {
		theme2exsel_family_section( (array) $section, 'home', $i );
	}
	echo '</main>';
}

/**
 * A profile page by slug.
 *
 * @param string $slug Page slug.
 * @return bool False when the profile has no such page.
 */
function theme2exsel_family_render_page( $slug ) {
	$page = theme2exsel_family_page( $slug );
	if ( ! $page ) {
		return false;
	}
	echo '<main id="main" class="fam fam--page wrap"><h1 class="ttl">' . esc_html( theme2exsel_family_t( (string) $page['title'] ) ) . '</h1>';
	foreach ( isset( $page['sections'] ) ? (array) $page['sections'] : array() as $i => $section ) {
		theme2exsel_family_section( (array) $section, $slug, $i );
	}
	echo '</main>';
	return true;
}

/**
 * One section.
 *
 * @param array  $s    Section.
 * @param string $page Page slug.
 * @param int    $i    Position.
 */
function theme2exsel_family_section( $s, $page, $i ) {
	$id = 'sec-' . sanitize_html_class( $page ) . '-' . (int) $i;
	$h  = isset( $s['heading'] ) ? theme2exsel_family_t( (string) $s['heading'] ) : '';
	switch ( $s['type'] ?? '' ) {
		case 'hero':
			echo '<section class="fam-hero" aria-labelledby="' . esc_attr( $id ) . '"><div class="wrap"><p class="fam-kicker">' . esc_html( theme2exsel_family_t( (string) ( $s['kicker'] ?? '' ) ) ) . '</p>'
				. ( 'home' === $page ? '<h1 id="' . esc_attr( $id ) . '">' : '<h2 id="' . esc_attr( $id ) . '">' ) . esc_html( theme2exsel_family_t( (string) $s['heading'] ) ) . ( 'home' === $page ? '</h1>' : '</h2>' )
				. '<p class="fam-lead">' . esc_html( theme2exsel_family_t( (string) ( $s['text'] ?? '' ) ) ) . '</p></div></section>';
			return;
		case 'notice':
			$tone = in_array( $s['tone'] ?? '', array( 'gate', 'info', 'preview' ), true ) ? $s['tone'] : 'info';
			if ( 'gate' === $tone && ! empty( $s['gate'] ) && theme2exsel_family_gate( (string) $s['gate'] ) ) {
				return; // the gate is open: the "not open yet" notice no longer applies.
			}
			echo '<div class="fam-notice fam-notice--' . esc_attr( $tone ) . ( 'home' === $page ? ' wrap' : '' ) . '" role="note"><p>' . esc_html( theme2exsel_family_t( (string) $s['text'] ) ) . '</p></div>';
			return;
		case 'points':
		case 'steps':
		case 'cards':
			$tag = 'steps' === $s['type'] ? 'ol' : 'ul';
			echo '<section class="fam-sec fam-' . esc_attr( $s['type'] ) . ( 'home' === $page ? ' wrap' : '' ) . '" aria-labelledby="' . esc_attr( $id ) . '"><h2 id="' . esc_attr( $id ) . '">' . esc_html( $h ) . '</h2><' . $tag . ' class="fam-grid">'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed tag.
			foreach ( isset( $s['items'] ) ? (array) $s['items'] : array() as $item ) {
				$url = ! empty( $item['page'] ) ? theme2exsel_family_url( array( 'page' => $item['page'] ) ) : '';
				$t   = esc_html( theme2exsel_family_t( (string) $item['title'] ) );
				echo '<li class="fam-card"><h3>' . ( $url ? '<a href="' . esc_url( $url ) . '">' . $t . '</a>' : $t ) . '</h3><p>' . esc_html( theme2exsel_family_t( (string) $item['text'] ) ) . '</p></li>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above.
			}
			echo '</' . $tag . '></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed tag.
			return;
		case 'link':
			$url = theme2exsel_family_url( $s );
			if ( $url ) {
				echo '<p class="fam-link"><a class="btn btn--secondary" href="' . esc_url( $url ) . '">' . esc_html( theme2exsel_family_t( (string) $s['label'] ) ) . '</a></p>';
			}
			return;
		case 'module':
			theme2exsel_family_module( (string) $s['module'], $h, $id, $s, $page );
			return;
		case 'form':
			theme2exsel_family_form( (string) $s['form'], $h, $id );
			return;
	}
}

/**
 * A module panel rendered from its view model, with explicit empty/disabled/error states.
 */
function theme2exsel_family_module( $module, $heading, $id, $section, $page ) {
	$view = theme2exsel_family_module_view( $module, array( 'page' => $page, 'section' => $section ) );
	echo '<section class="fam-sec fam-mod fam-mod--' . esc_attr( $view['state'] ) . ( 'home' === $page ? ' wrap' : '' ) . '" data-module="' . esc_attr( $module ) . '" aria-labelledby="' . esc_attr( $id ) . '"><h2 id="' . esc_attr( $id ) . '">' . esc_html( $heading ) . '</h2>';
	if ( $view['preview'] ) {
		echo '<p class="fam-badge fam-badge--preview">' . esc_html__( 'Preview data: example records, not live results.', 'theme2exsel' ) . '</p>';
	}
	if ( $view['stale'] ) {
		echo '<p class="fam-badge fam-badge--warn">' . esc_html__( 'This data is out of date.', 'theme2exsel' ) . '</p>';
	}
	if ( 'ok' !== $view['state'] || '' !== $view['message'] ) {
		echo '<p class="fam-state" role="status">' . esc_html( '' !== $view['message'] ? $view['message'] : __( 'Nothing to show yet.', 'theme2exsel' ) ) . '</p>';
	}
	if ( ! empty( $section['filters'] ) && $view['items'] ) {
		echo '<div class="fam-filter"><label for="' . esc_attr( $id ) . '-q">' . esc_html__( 'Filter', 'theme2exsel' ) . '</label><input type="search" id="' . esc_attr( $id ) . '-q" data-fam-filter="' . esc_attr( $id ) . '-list"><p class="fam-count" aria-live="polite" id="' . esc_attr( $id ) . '-count"></p></div>';
	}
	if ( $view['items'] ) {
		echo '<ul class="fam-list" id="' . esc_attr( $id ) . '-list">';
		foreach ( $view['items'] as $item ) {
			echo '<li class="fam-row" data-key="' . esc_attr( $item['key'] ) . '"><div class="fam-row__head"><h3>' . esc_html( theme2exsel_family_t( $item['title'] ) ) . '</h3>';
			foreach ( $item['badges'] as $b ) {
				echo '<span class="fam-chip fam-chip--' . esc_attr( $b['tone'] ) . '">' . esc_html( theme2exsel_family_t( $b['label'] ) ) . '</span>';
			}
			echo '</div>';
			if ( '' !== $item['subtitle'] ) {
				echo '<p class="fam-row__sub">' . esc_html( $item['subtitle'] ) . '</p>';
			}
			if ( $item['fields'] ) {
				echo '<dl class="fam-fields">';
				foreach ( $item['fields'] as $f ) {
					echo '<div><dt>' . esc_html( theme2exsel_family_t( $f['label'] ) ) . '</dt><dd>' . esc_html( theme2exsel_family_t( $f['value'] ) ) . '</dd></div>';
				}
				echo '</dl>';
			}
			if ( $item['actions'] ) {
				echo '<div class="fam-actions">';
				foreach ( $item['actions'] as $a ) {
					theme2exsel_family_action_html( $a, $item );
				}
				echo '</div>';
			}
			echo '</li>';
		}
		echo '</ul>';
	}
	foreach ( $view['code'] as $n => $c ) {
		$cid = $id . '-code-' . (int) $n;
		echo '<figure class="fam-code"><figcaption>' . esc_html( $c['label'] ) . '</figcaption><pre id="' . esc_attr( $cid ) . '" tabindex="0"><code>' . esc_html( $c['body'] ) . '</code></pre><button type="button" class="btn btn--secondary fam-copy" data-copy="' . esc_attr( $cid ) . '">' . esc_html__( 'Copy', 'theme2exsel' ) . '</button></figure>';
	}
	if ( 'ok' === $view['state'] && $view['fetched_at'] ) {
		echo '<p class="sec__note">' . esc_html( sprintf( /* translators: %s: timestamp */ __( 'Data as of %s.', 'theme2exsel' ), $view['fetched_at'] ) ) . '</p>';
	}
	echo '</section>';
}

/**
 * One row action: a real control when enabled, a visibly disabled control with its reason
 * otherwise (never a dead button that pretends to work).
 */
function theme2exsel_family_action_html( $a, $item ) {
	if ( ! $a['enabled'] ) {
		$rid = 'r-' . substr( md5( $item['key'] . $a['label'] ), 0, 8 );
		echo '<button type="button" class="btn btn--secondary" disabled aria-describedby="' . esc_attr( $rid ) . '">' . esc_html( theme2exsel_family_t( $a['label'] ) ) . '</button><small class="fam-reason" id="' . esc_attr( $rid ) . '">' . esc_html( $a['reason'] ) . '</small>';
		return;
	}
	if ( '' !== $a['url'] ) {
		echo '<a class="btn btn--primary" href="' . esc_url( $a['url'] ) . '">' . esc_html( theme2exsel_family_t( $a['label'] ) ) . '</a>';
		return;
	}
	$data = '';
	foreach ( $a['data'] as $k => $v ) {
		$data .= ' data-' . esc_attr( $k ) . '="' . esc_attr( (string) $v ) . '"';
	}
	echo '<button type="button" class="btn btn--primary" data-fam-action="' . esc_attr( $a['action'] ) . '"' . $data . '>' . esc_html( theme2exsel_family_t( $a['label'] ) ) . '</button>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above.
}

/** Field definitions the family forms know. */
function theme2exsel_family_field_defs() {
	return array(
		'company'      => array( __( 'Company', 'theme2exsel' ), 'text', 'organization', false ),
		'name'         => array( __( 'Your name', 'theme2exsel' ), 'text', 'name', true ),
		'email'        => array( __( 'Email', 'theme2exsel' ), 'email', 'email', true ),
		'postcode'     => array( __( 'Delivery postcode', 'theme2exsel' ), 'text', 'postal-code', false ),
		'zip'          => array( __( 'Delivery ZIP code', 'theme2exsel' ), 'text', 'postal-code', false ),
		'vat_number'   => array( __( 'VAT number', 'theme2exsel' ), 'text', 'off', false ),
		'order_number' => array( __( 'Order number', 'theme2exsel' ), 'text', 'off', true ),
		'links'        => array( __( 'Product links (one per line)', 'theme2exsel' ), 'textarea', 'off', false ),
		'notes'        => array( __( 'Notes', 'theme2exsel' ), 'textarea', 'off', false ),
		'message'      => array( __( 'Message', 'theme2exsel' ), 'textarea', 'off', false ),
		'file'         => array( __( 'File (CSV or XLSX, up to 5 MB)', 'theme2exsel' ), 'file', 'off', false ),
		'market'       => array( __( 'Marketplace country', 'theme2exsel' ), 'select', 'off', true, array( 'UK' => 'UK', 'US' => 'US', 'DE' => 'DE', 'FR' => 'FR', 'IT' => 'IT', 'ES' => 'ES' ) ),
		'establishment' => array( __( 'Where your seller business is established', 'theme2exsel' ), 'select', 'off', false, array( '' => __( 'Choose (needed for supplier analysis)', 'theme2exsel' ), 'UK' => 'UK', 'IT_ES' => 'Italy or Spain', 'OTHER' => __( 'Elsewhere', 'theme2exsel' ) ) ),
		'consent'      => array( __( 'I agree that my details are stored to answer this request.', 'theme2exsel' ), 'checkbox', 'off', true ),
	);
}

/**
 * A gated form. Enabled only when its gate is open and the bridge endpoint is available;
 * otherwise the whole fieldset is disabled and says why.
 */
function theme2exsel_family_form( $form, $heading, $id ) {
	$profile = theme2exsel_family_profile();
	$def     = isset( $profile['forms'][ $form ] ) ? (array) $profile['forms'][ $form ] : null;
	if ( ! $def ) {
		return;
	}
	$open    = theme2exsel_family_gate( (string) $def['gate'] ) && (bool) apply_filters( 'theme2exsel_family_rest_available', false );
	foreach ( isset( $def['requires'] ) ? (array) $def['requires'] : array() as $theme2exsel_req ) {
		$open = $open && theme2exsel_family_gate( (string) $theme2exsel_req );
	}
	$fields  = (array) $def['fields'];
	if ( 'quote' === $form || 'enquiry' === $form || 'feed_enquiry' === $form ) {
		$fields[] = 'consent';
	}
	$fields  = array_values( array_unique( $fields ) );
	$defs    = theme2exsel_family_field_defs();
	$has_file = in_array( 'file', $fields, true );
	echo '<section class="fam-sec fam-form-sec" aria-labelledby="' . esc_attr( $id ) . '"><h2 id="' . esc_attr( $id ) . '">' . esc_html( $heading ) . '</h2>';
	echo '<form class="fam-form" data-fam-form="' . esc_attr( $form ) . '" novalidate' . ( $has_file ? ' enctype="multipart/form-data"' : '' ) . '>';
	echo '<fieldset' . ( $open ? '' : ' disabled aria-describedby="' . esc_attr( $id ) . '-off"' ) . '><legend class="vh">' . esc_html( $heading ) . '</legend>';
	foreach ( $fields as $f ) {
		if ( ! isset( $defs[ $f ] ) ) {
			continue;
		}
		list( $label, $type, $auto, $req ) = $defs[ $f ];
		$options = $defs[ $f ][4] ?? array();
		$fid = $id . '-' . $f;
		$r   = $req ? ' required aria-required="true"' : '';
		echo '<div class="fam-field fam-field--' . esc_attr( $type ) . '">';
		if ( 'checkbox' === $type ) {
			echo '<input type="checkbox" id="' . esc_attr( $fid ) . '" name="' . esc_attr( $f ) . '" value="1"' . $r . '><label for="' . esc_attr( $fid ) . '">' . esc_html( $label ) . '</label>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed.
		} else {
			echo '<label for="' . esc_attr( $fid ) . '">' . esc_html( $label ) . ( $req ? ' <span aria-hidden="true">*</span>' : '' ) . '</label>';
			if ( 'textarea' === $type ) {
				echo '<textarea id="' . esc_attr( $fid ) . '" name="' . esc_attr( $f ) . '" rows="4" maxlength="4000"' . $r . '></textarea>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed.
			} elseif ( 'select' === $type ) {
				echo '<select id="' . esc_attr( $fid ) . '" name="' . esc_attr( $f ) . '"' . $r . '>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed.
				foreach ( $options as $value => $text ) {
					echo '<option value="' . esc_attr( $value ) . '">' . esc_html( $text ) . '</option>';
				}
				echo '</select>';
			} elseif ( 'file' === $type ) {
				echo '<input type="file" id="' . esc_attr( $fid ) . '" name="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"' . $r . '>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed.
			} else {
				echo '<input type="' . esc_attr( $type ) . '" id="' . esc_attr( $fid ) . '" name="' . esc_attr( $f ) . '" autocomplete="' . esc_attr( $auto ) . '" maxlength="200"' . $r . '>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed.
			}
		}
		echo '<p class="fam-err" id="' . esc_attr( $fid ) . '-err" hidden></p></div>';
	}
	echo '<button type="submit" class="btn btn--primary">' . esc_html__( 'Send', 'theme2exsel' ) . '</button></fieldset>';
	if ( ! $open ) {
		echo '<p class="fam-state" id="' . esc_attr( $id ) . '-off">' . esc_html__( 'Online sending is not available yet. Nothing you type here is sent or stored.', 'theme2exsel' ) . '</p>';
	}
	echo '<p class="fam-status" role="status" aria-live="polite"></p></form></section>';
}
