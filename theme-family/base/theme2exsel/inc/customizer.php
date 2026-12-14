<?php
/**
 * Customizer options with the certified defaults, and their getters.
 *
 * Every option is a theme_mod. Defaults are the frozen theme2exsel values: price on enquiry,
 * enquiries to the site's own admin email, the nine trade terms verbatim (site-relative links),
 * "United Kingdom", hero tiles derived from the store's own largest categories, documents
 * embedded only when same-origin, a contact page as the optional human route.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

// The price component every price gate below reads (loaded here: functions.php is another lane's file).
require_once __DIR__ . '/price-presentation.php';

/**
 * The nine trade terms, verbatim from the store's published pages (checked 2026-09-22).
 * Links are site-relative so the theme stays portable; they resolve against home_url().
 *
 * @return array[]
 */
function theme2exsel_default_terms() {
	return array(
		array(
			'label' => __( 'Pricing', 'theme2exsel' ),
			'text'  => __( 'This page carries no price: trade terms are quoted per customer. A quoted price is exclusive of VAT, and VAT is charged on our VAT invoice.', 'theme2exsel' ),
			'cite'  => __( 'Terms 9.3', 'theme2exsel' ),
			'url'   => '/terms-and-conditions/',
		),
		array(
			'label' => __( 'Quantity', 'theme2exsel' ),
			'text'  => __( 'Single units welcome; any quantity quoted.', 'theme2exsel' ),
			'cite'  => __( 'Dropshipping page', 'theme2exsel' ),
			'url'   => '/dropshipping/',
		),
		array(
			'label' => __( 'Delivery', 'theme2exsel' ),
			'text'  => __( 'To your address, or direct to your end customer. The contract forms when we email a Dispatch Confirmation - or, for goods sent straight to your customer, a Reservation Confirmation.', 'theme2exsel' ),
			'cite'  => __( 'Terms 5.4, 5.5 and 6.1', 'theme2exsel' ),
			'url'   => '/terms-and-conditions/',
		),
		array(
			'label' => __( 'Returns', 'theme2exsel' ),
			'text'  => __( 'Request a return within 14 days of delivery, by email, quoting the invoice number. Authorised hardware returns must be unused and complete in unopened original packaging, returned at your cost within 28 business days of authorisation.', 'theme2exsel' ),
			'cite'  => __( 'Returns policy and Terms 12', 'theme2exsel' ),
			'url'   => '/refund-and-returns-policy/',
		),
		array(
			'label' => __( 'Cancellation', 'theme2exsel' ),
			'text'  => __( 'An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms.', 'theme2exsel' ),
			'cite'  => __( 'Terms 6', 'theme2exsel' ),
			'url'   => '/terms-and-conditions/',
		),
		array(
			'label' => __( 'Resold goods', 'theme2exsel' ),
			'text'  => __( 'Once you have resold an item you cannot return it, unless it is found defective within 7 days of delivery.', 'theme2exsel' ),
			'cite'  => __( 'Terms 12', 'theme2exsel' ),
			'url'   => '/terms-and-conditions/',
		),
		array(
			'label' => __( 'Damage', 'theme2exsel' ),
			'text'  => __( 'Report faulty, damaged or wrong items within 3 working days of receipt.', 'theme2exsel' ),
			'cite'  => __( 'Returns policy', 'theme2exsel' ),
			'url'   => '/refund-and-returns-policy/',
		),
		array(
			'label' => __( 'Warranty', 'theme2exsel' ),
			'text'  => __( 'We assign to you whatever guarantee or warranty rights we hold against the manufacturer. That transfers our rights; it does not add to them.', 'theme2exsel' ),
			'cite'  => __( 'Terms 10.1', 'theme2exsel' ),
			'url'   => '/terms-and-conditions/',
		),
		array(
			'label' => __( 'Account', 'theme2exsel' ),
			'text'  => __( 'You must register an account and pass our credit checks before you can place an order; a credit account can be applied for and may be refused.', 'theme2exsel' ),
			'cite'  => __( 'Terms 4.1 and 9.8', 'theme2exsel' ),
			'url'   => '/terms-and-conditions/',
		),
	);
}

/**
 * The hero ground colours (hero-only accent tokens; see assets/css/theme.css :root).
 *
 * @return array slug => label
 */
function theme2exsel_hero_palette() {
	return array(
		'blue'   => __( 'Blue (white type)', 'theme2exsel' ),
		'orange' => __( 'Orange (ink type)', 'theme2exsel' ),
		'purple' => __( 'Purple (white type)', 'theme2exsel' ),
		'lilac'  => __( 'Lilac (ink type)', 'theme2exsel' ),
		'lime'   => __( 'Lime (ink type)', 'theme2exsel' ),
		'ink'    => __( 'Ink (white type)', 'theme2exsel' ),
	);
}

/**
 * Scalar option defaults.
 *
 * @return array
 */
function theme2exsel_option_defaults() {
	return array(
		't2x_show_prices'        => false,
		't2x_enquiry_email'      => '',
		't2x_contact_page'       => 0,
		't2x_deliver_to'         => __( 'United Kingdom', 'theme2exsel' ),
		't2x_locale_pills'       => __( 'United Kingdom, English', 'theme2exsel' ),
		't2x_assistant_endpoint' => '',
		't2x_answer_kicker'      => __( 'Trade supply · UK', 'theme2exsel' ),
		't2x_answer_heading'     => '',
		't2x_answer_text'        => '',
		't2x_new_in_count'       => 12,
		't2x_footer_h1'          => __( 'Get to know us', 'theme2exsel' ),
		't2x_footer_h2'          => __( 'Trade with us', 'theme2exsel' ),
		't2x_footer_h3'          => __( 'Shop by department', 'theme2exsel' ),
		't2x_footer_h4'          => __( 'Let us help you', 'theme2exsel' ),
	);
}

/**
 * Read one option with its certified default.
 *
 * @param string $key Option key (t2x_*).
 * @return mixed
 */
function theme2exsel_opt( $key ) {
	$defaults = theme2exsel_option_defaults();
	$default  = array_key_exists( $key, $defaults ) ? $defaults[ $key ] : '';
	return get_theme_mod( $key, $default );
}

/**
 * Is WooCommerce calculating tax ("Enable tax rates and calculations")? Without it WooCommerce
 * has no excl./incl. figures for the store fallback, so no price gate below may open.
 *
 * @return bool
 */
function theme2exsel_tax_enabled() {
	return function_exists( 'wc_tax_enabled' ) && wc_tax_enabled();
}

/**
 * The founder's master switch ("Show prices", default off = price on enquiry everywhere).
 *
 * @return bool
 */
function theme2exsel_prices_switched_on() {
	return (bool) apply_filters( 'theme2exsel_show_prices', (bool) theme2exsel_opt( 't2x_show_prices' ) );
}

/**
 * Can WooCommerce supply the store figures the presentations need (its excl. and incl. price)?
 * Replaces the former VAT-inclusive-only lock: how a price is laid out now follows the
 * destination's presentation (inc/price-presentation.php, founder ruling D3), not the
 * WooCommerce tax-display settings, which the theme drives per destination.
 *
 * @return bool
 */
function theme2exsel_prices_configured() {
	return theme2exsel_tax_enabled();
}

/**
 * Former name of theme2exsel_prices_configured(), kept for callers outside this file.
 *
 * @deprecated NL-LOC-THEME-G1 (2026-09-25) The VAT-inclusive-only lock was replaced by per-destination presentation.
 * @return bool
 */
function theme2exsel_prices_inclusive() {
	return theme2exsel_prices_configured();
}

/**
 * May the basket, checkout and account pages show money? Only while WooCommerce calculates tax
 * and the request's destination has a price presentation (the region layer); otherwise those
 * pages fail closed (theme2exsel_commerce_shell()).
 *
 * @return bool
 */
function theme2exsel_cart_prices_ready() {
	return theme2exsel_prices_configured() && '' !== theme2exsel_current_presentation();
}

/**
 * Former name of theme2exsel_cart_prices_ready(), kept for callers outside this file
 * (inc/setup.php theme2exsel_page_is_priced()).
 *
 * @deprecated NL-LOC-THEME-G1 (2026-09-25) The VAT-inclusive-only lock was replaced by per-destination presentation.
 * @return bool
 */
function theme2exsel_cart_prices_inclusive() {
	return theme2exsel_cart_prices_ready();
}

/**
 * Prices shown? Off by default: price on enquiry, the frozen PDP behaviour. On only while the
 * switch is on, WooCommerce calculates tax, and the request's destination has a price
 * presentation - otherwise the theme stays on price on enquiry and an admin notice says why.
 *
 * @return bool
 */
function theme2exsel_show_prices() {
	return theme2exsel_prices_switched_on() && theme2exsel_prices_configured() && '' !== theme2exsel_current_presentation();
}

/**
 * Why priced mode is refused.
 *
 * @return string
 */
function theme2exsel_prices_refused_message() {
	return __( 'theme2exsel shows prices only while WooCommerce calculates tax. Switch on WooCommerce > Settings > General > "Enable tax rates and calculations", then switch Show prices on. How each price is laid out (excluding VAT with VAT listed separately, one total price, or US sales tax) follows the destination and is set by the theme. Until then every page stays on price on enquiry.', 'theme2exsel' );
}

/**
 * Why priced pages stay on enquiry although prices are on: no destination price presentation.
 *
 * @return string
 */
function theme2exsel_prices_no_presentation_message() {
	return __( 'theme2exsel: prices are switched on, but no destination price presentation is available (the region layer is not active), so every page stays on price on enquiry and the basket, checkout and account pages are closed.', 'theme2exsel' );
}

/**
 * Sanitize "Show prices": refused (stored off) unless WooCommerce calculates tax.
 *
 * @param mixed $value Raw.
 * @return bool
 */
function theme2exsel_sanitize_show_prices( $value ) {
	$on = (bool) $value;
	if ( $on && ! theme2exsel_prices_configured() ) {
		update_option( 'theme2exsel_prices_refused', 1, false );
		return false;
	}
	delete_option( 'theme2exsel_prices_refused' );
	return $on;
}

/**
 * Customizer validation for "Show prices": the refusal is shown on the control itself.
 *
 * @param WP_Error $validity Validity.
 * @param mixed    $value    Raw.
 * @return WP_Error
 */
function theme2exsel_validate_show_prices( $validity, $value ) {
	if ( $value && ! theme2exsel_prices_configured() ) {
		$validity->add( 't2x_tax_display', theme2exsel_prices_refused_message() );
	}
	return $validity;
}

/**
 * Admin notices: prices wanted but WooCommerce calculates no tax; the basket, checkout and
 * account closed; prices on but no destination price presentation.
 */
function theme2exsel_prices_admin_notice() {
	if ( ! current_user_can( 'edit_theme_options' ) ) {
		return;
	}
	if ( theme2exsel_wc_active() && ! theme2exsel_prices_configured() ) {
		echo '<div class="notice notice-error"><p>' . esc_html__( 'theme2exsel: the basket, checkout and account pages are closed to shoppers ("Basket unavailable until pricing is configured"). Switch on WooCommerce > Settings > General > "Enable tax rates and calculations".', 'theme2exsel' ) . '</p></div>';
	}
	if ( theme2exsel_prices_configured() ) {
		if ( get_theme_mod( 't2x_show_prices', false ) && '' === theme2exsel_current_presentation() ) {
			echo '<div class="notice notice-warning"><p>' . esc_html( theme2exsel_prices_no_presentation_message() ) . '</p></div>';
		}
		return;
	}
	if ( ! get_theme_mod( 't2x_show_prices', false ) && ! get_option( 'theme2exsel_prices_refused' ) ) {
		return;
	}
	echo '<div class="notice notice-warning"><p>' . esc_html( theme2exsel_prices_refused_message() ) . '</p></div>';
}
add_action( 'admin_notices', 'theme2exsel_prices_admin_notice' );

/**
 * The enquiry mailbox must be explicitly configured for public buyer contact.
 * Never expose the WordPress administrator's personal address as a fallback.
 *
 * @return string
 */
function theme2exsel_enquiry_email() {
	$email = sanitize_email( trim( (string) theme2exsel_opt( 't2x_enquiry_email' ) ) );
	return '' !== $email && is_email( $email ) ? $email : '';
}

/**
 * May a document URL be embedded (iframe)? Only when its full origin - scheme, host and port -
 * is the site's own. There is no allow-list: a manufacturer's document elsewhere is a plain
 * link the buyer opens on demand (frozen PDP contract 3.3), never requested by the page.
 *
 * @param string $url URL.
 * @return bool
 */
function theme2exsel_document_embeddable( $url ) {
	$doc  = wp_parse_url( (string) $url );
	$home = wp_parse_url( home_url() );
	if ( ! is_array( $doc ) || ! is_array( $home ) || empty( $doc['host'] ) || empty( $home['host'] ) ) {
		return false;
	}
	$origin = function ( $u ) {
		$scheme = strtolower( isset( $u['scheme'] ) ? $u['scheme'] : '' );
		$port   = isset( $u['port'] ) ? (int) $u['port'] : ( 'https' === $scheme ? 443 : 80 );
		return $scheme . '://' . strtolower( $u['host'] ) . ':' . $port;
	};
	return $origin( $doc ) === $origin( $home );
}

/**
 * The contact page chosen in the Customizer (published), as the alternative human route.
 *
 * @return string URL or ''.
 */
function theme2exsel_contact_page_url() {
	$id = absint( theme2exsel_opt( 't2x_contact_page' ) );
	if ( ! $id || 'publish' !== get_post_status( $id ) ) {
		return '';
	}
	if ( function_exists( 'pll_get_post' ) && function_exists( 'pll_current_language' ) ) {
		$translated = absint( pll_get_post( $id, pll_current_language( 'slug' ) ) );
		if ( $translated && 'publish' === get_post_status( $translated ) ) {
			$id = $translated;
		}
	}
	return (string) get_permalink( $id );
}

/**
 * A human route for a question: the prefilled enquiry email, else the contact page, else ''.
 *
 * @param string $subject Subject.
 * @param string $body    Body.
 * @return string URL (escape with esc_url( $url, array( 'mailto', 'http', 'https' ) )) or ''.
 */
function theme2exsel_person_url( $subject, $body = '' ) {
	$mail = theme2exsel_mailto( $subject, $body );
	$route = '' !== $mail ? $mail : theme2exsel_contact_page_url();
	return (string) apply_filters( 'theme2exsel_person_url', $route, $subject, $body );
}

/**
 * Is there any human a shopper can reach (a valid enquiry email or a published contact page)?
 *
 * @return bool
 */
function theme2exsel_has_human_route() {
	return '' !== theme2exsel_enquiry_email() || '' !== theme2exsel_contact_page_url();
}

/**
 * Resolve a stored link: site-relative paths against home_url(), anything else as a URL.
 *
 * @param string $url Stored value.
 * @return string
 */
function theme2exsel_resolve_url( $url ) {
	$url = trim( (string) $url );
	if ( '' === $url ) {
		return '';
	}
	if ( '/' === substr( $url, 0, 1 ) && '//' !== substr( $url, 0, 2 ) ) {
		return home_url( $url );
	}
	return esc_url_raw( $url );
}

/**
 * The nine trade terms as the Customizer holds them (defaults verbatim). A row with no label
 * or no text is left out, never padded.
 *
 * @return array[] label, text, cite, url, index
 */
function theme2exsel_terms() {
	// Inherited trade clauses must not be presented as Exsel terms before review.
	if ( ! get_theme_mod( 't2x_terms_approved', false ) ) {
		return array();
	}
	$out = array();
	foreach ( theme2exsel_default_terms() as $i => $def ) {
		$row = array( 'index' => $i );
		foreach ( array( 'label', 'text', 'cite', 'url' ) as $field ) {
			$row[ $field ] = (string) get_theme_mod( "t2x_term_{$i}_{$field}", $def[ $field ] );
		}
		$row['url'] = theme2exsel_resolve_url( $row['url'] );
		$row['label'] = theme2exsel_display_identity( $row['label'] );
		$row['text']  = theme2exsel_dmcc_clean( $row['text'] );
		$row['cite']  = theme2exsel_display_identity( $row['cite'] );
		if ( '' !== trim( $row['label'] ) && '' !== trim( $row['text'] ) ) {
			$out[ $i ] = $row;
		}
	}
	return $out;
}

/**
 * A term row by its position (0 Pricing, 1 Quantity, 2 Delivery, 3 Returns, 4 Cancellation,
 * 5 Resold goods, 6 Damage, 7 Warranty, 8 Account).
 *
 * @param int $index Row index.
 * @return array|null
 */
function theme2exsel_term( $index ) {
	$terms = theme2exsel_terms();
	return isset( $terms[ $index ] ) ? $terms[ $index ] : null;
}

/**
 * A term's text as a page states it: verbatim, except that a page showing prices does not
 * claim to carry no price (the Pricing clause keeps every other word).
 *
 * @param array $term Term row.
 * @return string
 */
function theme2exsel_term_text( $term ) {
	$lead   = __( 'This page carries no price: trade terms are quoted per customer.', 'theme2exsel' );
	$priced = __( 'Trade terms are quoted per customer.', 'theme2exsel' );
	$text   = (string) $term['text'];
	if ( theme2exsel_page_is_priced() && 0 === strpos( $text, $lead ) ) {
		return theme2exsel_dmcc_clean( $priced . substr( $text, strlen( $lead ) ) );
	}
	return theme2exsel_dmcc_clean( $text );
}

/**
 * Sanitize a checkbox.
 *
 * @param mixed $value Raw.
 * @return bool
 */
function theme2exsel_sanitize_bool( $value ) {
	return (bool) $value;
}

/**
 * Sanitize a hero colour.
 *
 * @param string $value Raw.
 * @return string
 */
function theme2exsel_sanitize_hero_colour( $value ) {
	$value = (string) $value;
	return array_key_exists( $value, theme2exsel_hero_palette() ) ? $value : '';
}

/**
 * Sanitize a link that may be site-relative.
 *
 * @param string $value Raw.
 * @return string
 */
function theme2exsel_sanitize_link( $value ) {
	$value = trim( (string) $value );
	if ( '' === $value ) {
		return '';
	}
	if ( '/' === substr( $value, 0, 1 ) && '//' !== substr( $value, 0, 2 ) ) {
		return '/' . ltrim( sanitize_text_field( $value ), '/' );
	}
	return esc_url_raw( $value );
}

/**
 * The assistant endpoint must be same-origin (a site path or this site's own URL), or empty.
 *
 * @param string $value Raw.
 * @return string
 */
function theme2exsel_sanitize_endpoint( $value ) {
	$value = theme2exsel_sanitize_link( $value );
	if ( '' === $value || '/' === substr( $value, 0, 1 ) ) {
		return $value;
	}
	$host = wp_parse_url( home_url(), PHP_URL_HOST );
	return ( wp_parse_url( $value, PHP_URL_HOST ) === $host ) ? $value : '';
}

/**
 * Sanitize the new-in rail length (4 to 24).
 *
 * @param mixed $value Raw.
 * @return int
 */
function theme2exsel_sanitize_rail_count( $value ) {
	return max( 4, min( 24, absint( $value ) ) );
}

/**
 * Register the Customizer panel.
 *
 * @param WP_Customize_Manager $wp_customize Manager.
 */
function theme2exsel_customize_register( $wp_customize ) {
	$d = theme2exsel_option_defaults();

	$wp_customize->add_panel(
		'theme2exsel',
		array(
			'title'       => __( 'theme2exsel', 'theme2exsel' ),
			'description' => __( 'Store-wide options. Defaults are the certified theme2exsel values.', 'theme2exsel' ),
			'priority'    => 30,
		)
	);

	// ---- Store ----------------------------------------------------------------------------
	$wp_customize->add_section( 'theme2exsel_store', array( 'title' => __( 'Store and prices', 'theme2exsel' ), 'panel' => 'theme2exsel' ) );
	$wp_customize->add_setting(
		't2x_show_prices',
		array(
			'default'           => $d['t2x_show_prices'],
			'sanitize_callback' => 'theme2exsel_sanitize_show_prices',
			'validate_callback' => 'theme2exsel_validate_show_prices',
		)
	);
	$wp_customize->add_control(
		't2x_show_prices',
		array(
			'type'        => 'checkbox',
			'section'     => 'theme2exsel_store',
			'label'       => __( 'Show prices', 'theme2exsel' ),
			'description' => __( 'Off (default): every catalogue and product page says "Price on enquiry" and offers the quote list. On: the price in the presentation of the destination (excluding VAT with VAT listed separately for the United Kingdom and the Netherlands, one total price elsewhere, US sales tax for the United States), the add-to-basket form, and Product structured data with an offer. Needs WooCommerce tax calculation enabled and a destination price presentation; otherwise it stays off.', 'theme2exsel' ),
		)
	);
	$scalars = array(
		't2x_enquiry_email'      => array( 'Public enquiry email (empty = no enquiry email links)', 'email', 'sanitize_email' ),
		't2x_contact_page'       => array( __( 'Contact page (a human route for questions when there is no enquiry email; none = no automated helper without an email)', 'theme2exsel' ), 'dropdown-pages', 'absint' ),
		't2x_deliver_to'         => array( __( 'Deliver-to label (header)', 'theme2exsel' ), 'text', 'sanitize_text_field' ),
		't2x_locale_pills'       => array( __( 'Locale pills (footer, comma-separated)', 'theme2exsel' ), 'text', 'sanitize_text_field' ),
		't2x_assistant_endpoint' => array( __( 'Automated helper endpoint (same-origin path, empty = answers from the page only)', 'theme2exsel' ), 'text', 'theme2exsel_sanitize_endpoint' ),
	);
	foreach ( $scalars as $key => $spec ) {
		$wp_customize->add_setting( $key, array( 'default' => $d[ $key ], 'sanitize_callback' => $spec[2] ) );
		$wp_customize->add_control( $key, array( 'type' => $spec[1], 'section' => 'theme2exsel_store', 'label' => $spec[0] ) );
	}

	// ---- Trade terms ------------------------------------------------------------------------
	$wp_customize->add_section(
		'theme2exsel_terms',
		array(
			'title'       => __( 'Trade terms (nine rows)', 'theme2exsel' ),
			'panel'       => 'theme2exsel',
			'description' => __( 'Shown in the footer, the buy box, the trade FAQ and the automated helper. Restate your published terms only; cite the clause.', 'theme2exsel' ),
		)
	);
	foreach ( theme2exsel_default_terms() as $i => $def ) {
		$n      = $i + 1;
		$fields = array(
			'label' => array( 'text', 'sanitize_text_field' ),
			'text'  => array( 'textarea', 'sanitize_textarea_field' ),
			'cite'  => array( 'text', 'sanitize_text_field' ),
			'url'   => array( 'text', 'theme2exsel_sanitize_link' ),
		);
		foreach ( $fields as $field => $spec ) {
			$key = "t2x_term_{$i}_{$field}";
			$wp_customize->add_setting( $key, array( 'default' => $def[ $field ], 'sanitize_callback' => $spec[1] ) );
			$wp_customize->add_control(
				$key,
				array(
					'type'    => $spec[0],
					'section' => 'theme2exsel_terms',
					/* translators: 1: row number, 2: field name */
					'label'   => sprintf( __( 'Term %1$d: %2$s', 'theme2exsel' ), $n, $field ),
				)
			);
		}
	}

	// ---- Hero tiles -------------------------------------------------------------------------
	$wp_customize->add_section(
		'theme2exsel_hero',
		array(
			'title'       => __( 'Home hero tiles (six)', 'theme2exsel' ),
			'panel'       => 'theme2exsel',
			'description' => __( 'Leave a field empty to use the default: the six largest product categories that have a thumbnail, their item counts, links and product photos.', 'theme2exsel' ),
		)
	);
	$colours  = theme2exsel_hero_palette();
	$defaults = array( 'blue', 'orange', 'purple', 'lilac', 'lime', 'ink' );
	for ( $i = 0; $i < 6; $i++ ) {
		$n = $i + 1;
		$wp_customize->add_setting( "t2x_hero_{$i}_title", array( 'default' => '', 'sanitize_callback' => 'sanitize_text_field' ) );
		/* translators: %d: tile number */
		$wp_customize->add_control( "t2x_hero_{$i}_title", array( 'type' => 'text', 'section' => 'theme2exsel_hero', 'label' => sprintf( __( 'Tile %d title', 'theme2exsel' ), $n ) ) );
		$wp_customize->add_setting( "t2x_hero_{$i}_sub", array( 'default' => '', 'sanitize_callback' => 'sanitize_text_field' ) );
		/* translators: %d: tile number */
		$wp_customize->add_control( "t2x_hero_{$i}_sub", array( 'type' => 'text', 'section' => 'theme2exsel_hero', 'label' => sprintf( __( 'Tile %d line', 'theme2exsel' ), $n ) ) );
		$wp_customize->add_setting( "t2x_hero_{$i}_colour", array( 'default' => $defaults[ $i ], 'sanitize_callback' => 'theme2exsel_sanitize_hero_colour' ) );
		/* translators: %d: tile number */
		$wp_customize->add_control( "t2x_hero_{$i}_colour", array( 'type' => 'select', 'choices' => $colours, 'section' => 'theme2exsel_hero', 'label' => sprintf( __( 'Tile %d ground colour', 'theme2exsel' ), $n ) ) );
		$wp_customize->add_setting( "t2x_hero_{$i}_link", array( 'default' => '', 'sanitize_callback' => 'theme2exsel_sanitize_link' ) );
		/* translators: %d: tile number */
		$wp_customize->add_control( "t2x_hero_{$i}_link", array( 'type' => 'text', 'section' => 'theme2exsel_hero', 'label' => sprintf( __( 'Tile %d link', 'theme2exsel' ), $n ) ) );
		for ( $k = 0; $k < 3; $k++ ) {
			$key = "t2x_hero_{$i}_img{$k}";
			$wp_customize->add_setting( $key, array( 'default' => 0, 'sanitize_callback' => 'absint' ) );
			$wp_customize->add_control(
				new WP_Customize_Media_Control(
					$wp_customize,
					$key,
					array(
						'section'   => 'theme2exsel_hero',
						'mime_type' => 'image',
						/* translators: 1: tile number, 2: image number */
						'label'     => sprintf( __( 'Tile %1$d image %2$d', 'theme2exsel' ), $n, $k + 1 ),
					)
				)
			);
		}
	}

	// ---- Home answer card + rail ---------------------------------------------------------
	$wp_customize->add_section( 'theme2exsel_home', array( 'title' => __( 'Home answer card', 'theme2exsel' ), 'panel' => 'theme2exsel' ) );
	$home = array(
		't2x_answer_kicker'  => array( __( 'Kicker', 'theme2exsel' ), 'text', 'sanitize_text_field' ),
		't2x_answer_heading' => array( __( 'Heading (H1; empty = site name and tagline)', 'theme2exsel' ), 'text', 'sanitize_text_field' ),
		't2x_answer_text'    => array( __( 'Answer paragraph (empty = built from your largest departments)', 'theme2exsel' ), 'textarea', 'sanitize_textarea_field' ),
		't2x_new_in_count'   => array( __( 'New-in rail length (4 to 24)', 'theme2exsel' ), 'number', 'theme2exsel_sanitize_rail_count' ),
	);
	foreach ( $home as $key => $spec ) {
		$wp_customize->add_setting( $key, array( 'default' => $d[ $key ], 'sanitize_callback' => $spec[2] ) );
		$wp_customize->add_control( $key, array( 'type' => $spec[1], 'section' => 'theme2exsel_home', 'label' => $spec[0] ) );
	}

	// ---- Footer -------------------------------------------------------------------------
	$wp_customize->add_section(
		'theme2exsel_footer',
		array(
			'title'       => __( 'Footer link columns', 'theme2exsel' ),
			'panel'       => 'theme2exsel',
			'description' => __( 'Each column shows the menu assigned to Footer column N; with no menu it lists the store pages that exist (shop, account, basket, privacy policy, terms).', 'theme2exsel' ),
		)
	);
	for ( $c = 1; $c <= 4; $c++ ) {
		$key = "t2x_footer_h{$c}";
		$wp_customize->add_setting( $key, array( 'default' => $d[ $key ], 'sanitize_callback' => 'sanitize_text_field' ) );
		/* translators: %d: column number */
		$wp_customize->add_control( $key, array( 'type' => 'text', 'section' => 'theme2exsel_footer', 'label' => sprintf( __( 'Column %d heading', 'theme2exsel' ), $c ) ) );
	}
}
add_action( 'customize_register', 'theme2exsel_customize_register' );
