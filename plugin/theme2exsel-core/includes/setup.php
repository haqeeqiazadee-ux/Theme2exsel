<?php
/**
 * Launch in minutes: the setup wizard (Appearance → theme2exsel Setup), the WP-CLI command
 * `wp theme2exsel setup` and the demo importer. Both front doors call theme2exsel_core_setup_run(),
 * so a store set up from the wizard and one set up from the command line end up identical.
 * Every step is idempotent: running setup twice changes nothing the first run already did.
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

/* ------------------------------------------------------------------------------------------------
 * Config
 * --------------------------------------------------------------------------------------------- */

/**
 * The config setup runs with when a key is not given.
 *
 * @return array
 */
function theme2exsel_core_setup_defaults() {
	return array(
		'identity'    => array(),
		'pricing'     => array(
			'model'          => 'public',
			'guest_checkout' => true,
		),
		'store'       => array(
			'country'            => 'GB',
			'currency'           => 'GBP',
			'tax'                => true,
			'prices_include_tax' => true,
			'deliver_to'         => '',
		),
		'modules'     => array(),
		'theme'       => array(),
		'demo'        => false,
		'install_woo' => true,
		'pages'       => true,
		'menus'       => true,
		'replace_front_page' => false,
	);
}

/**
 * Merge a user config over the defaults (one level deep for the array sections).
 *
 * @param array $cfg User config.
 * @return array
 */
function theme2exsel_core_setup_config( array $cfg ) {
	$out = theme2exsel_core_setup_defaults();
	foreach ( $cfg as $key => $value ) {
		if ( isset( $out[ $key ] ) && is_array( $out[ $key ] ) && is_array( $value ) ) {
			$out[ $key ] = array_merge( $out[ $key ], $value );
		} else {
			$out[ $key ] = $value;
		}
	}
	return $out;
}

/* ------------------------------------------------------------------------------------------------
 * The run
 * --------------------------------------------------------------------------------------------- */

/**
 * Run every setup step. Returns a log of [ status, message ] rows; status is ok|skip|warn|error.
 *
 * @param array $cfg Config (see theme2exsel_core_setup_defaults()).
 * @return array[]
 */
function theme2exsel_core_setup_run( array $cfg ) {
	$cfg = theme2exsel_core_setup_config( $cfg );
	$log = array();

	$log[] = theme2exsel_core_setup_identity( (array) $cfg['identity'] );
	$log[] = theme2exsel_core_setup_modules( (array) $cfg['modules'], (array) $cfg['pricing'] );
	if ( $cfg['install_woo'] ) {
		$log[] = theme2exsel_core_setup_woocommerce();
	}
	if ( class_exists( 'WooCommerce' ) ) {
		$log[] = theme2exsel_core_setup_store( (array) $cfg['store'], (array) $cfg['pricing'] );
	} else {
		$log[] = array( 'warn', __( 'WooCommerce is not active, so store settings, shop pages and demo products were skipped.', 'theme2exsel-core' ) );
	}
	$log[] = theme2exsel_core_setup_permalinks();
	$pages = array();
	if ( $cfg['pages'] ) {
		list( $row, $pages ) = theme2exsel_core_setup_pages( ! empty( $cfg['replace_front_page'] ) );
		$log[]               = $row;
	}
	if ( $cfg['demo'] && class_exists( 'WooCommerce' ) ) {
		$log = array_merge( $log, theme2exsel_core_demo_import() );
	}
	if ( $cfg['menus'] ) {
		$log[] = theme2exsel_core_setup_menus( $pages );
	}
	$log[] = theme2exsel_core_setup_theme_mods( (array) $cfg['theme'], (array) $cfg['store'], (array) $cfg['pricing'], $pages );

	// Setup counts as done only when no step failed (Codex r12 Z25): a failed step leaves the reminder in place and
	// the wizard shows "Setup incomplete", so the store owner can fix the cause and run it again.
	$failed = array_filter(
		$log,
		static function ( $row ) {
			return is_array( $row ) && 'error' === ( $row[0] ?? '' );
		}
	);
	if ( $failed ) {
		delete_option( 't2xc_setup_done' );
	} else {
		update_option( 't2xc_setup_done', gmdate( 'c' ) );
	}
	flush_rewrite_rules( false );
	do_action( 'theme2exsel_core_setup_complete', $cfg, $log );
	return $log;
}

/**
 * Step: store identity.
 *
 * @param array $in Identity values keyed as theme2exsel_core_identity_fields().
 * @return array
 */
function theme2exsel_core_setup_identity( array $in ) {
	$old = get_option( 't2xc_identity', array() );
	$old = is_array( $old ) ? $old : array();
	$new = $old;
	foreach ( theme2exsel_core_identity_fields() as $field ) {
		if ( array_key_exists( $field['key'], $in ) ) {
			$new[ $field['key'] ] = theme2exsel_core_sanitize_field( $field, $in[ $field['key'] ], $old[ $field['key'] ] ?? '' );
		}
	}
	update_option( 't2xc_identity', $new );
	if ( ! empty( $new['store_name'] ) ) {
		update_option( 'blogname', $new['store_name'] );
	}
	return array( 'ok', __( 'Store identity saved.', 'theme2exsel-core' ) );
}

/**
 * Step: module switches and the buying model.
 *
 * @param array $switches id => bool.
 * @param array $pricing  model, guest_checkout.
 * @return array
 */
function theme2exsel_core_setup_modules( array $switches, array $pricing ) {
	$current = theme2exsel_core_switches();
	foreach ( $switches as $id => $on ) {
		if ( array_key_exists( $id, $current ) ) {
			$current[ $id ] = (bool) $on;
		}
	}
	update_option( 't2xc_modules', array_map( 'intval', $current ) );

	$model                       = in_array( $pricing['model'] ?? '', array( 'enquiry', 'login', 'public' ), true ) ? $pricing['model'] : 'public';
	$opt                         = get_option( 't2xc_pricing', array() );
	$opt                         = is_array( $opt ) ? $opt : array();
	$opt['model']                = $model;
	$opt['guest_checkout']       = ! empty( $pricing['guest_checkout'] ) ? 1 : 0;
	$opt['vat_field']            = isset( $pricing['vat_field'] ) ? ( $pricing['vat_field'] ? 1 : 0 ) : ( $opt['vat_field'] ?? 1 );
	update_option( 't2xc_pricing', $opt );
	/* translators: %s: buying model key */
	return array( 'ok', sprintf( __( 'Modules saved; buying model: %s.', 'theme2exsel-core' ), $model ) );
}

/**
 * Step: install and activate WooCommerce from wordpress.org when it is missing.
 *
 * @return array
 */
function theme2exsel_core_setup_woocommerce() {
	if ( class_exists( 'WooCommerce' ) ) {
		return array( 'skip', __( 'WooCommerce is already active.', 'theme2exsel-core' ) );
	}
	if ( ! current_user_can( 'install_plugins' ) && ! ( defined( 'WP_CLI' ) && WP_CLI ) ) {
		return array( 'warn', __( 'You may not install plugins. Ask an administrator to install WooCommerce.', 'theme2exsel-core' ) );
	}
	require_once ABSPATH . 'wp-admin/includes/plugin.php';
	$file = 'woocommerce/woocommerce.php';
	if ( ! file_exists( WP_PLUGIN_DIR . '/' . $file ) ) {
		require_once ABSPATH . 'wp-admin/includes/plugin-install.php';
		require_once ABSPATH . 'wp-admin/includes/class-wp-upgrader.php';
		require_once ABSPATH . 'wp-admin/includes/file.php';
		$api = plugins_api( 'plugin_information', array( 'slug' => 'woocommerce', 'fields' => array( 'sections' => false ) ) );
		if ( is_wp_error( $api ) ) {
			return array( 'error', __( 'Could not reach wordpress.org to download WooCommerce: ', 'theme2exsel-core' ) . $api->get_error_message() );
		}
		$upgrader = new Plugin_Upgrader( new Automatic_Upgrader_Skin() );
		$result   = $upgrader->install( $api->download_link );
		if ( true !== $result ) {
			return array( 'error', __( 'WooCommerce could not be installed. Install it from Plugins → Add New, then run setup again.', 'theme2exsel-core' ) );
		}
	}
	$activated = activate_plugin( $file, '', false, true );
	if ( is_wp_error( $activated ) ) {
		return array( 'error', __( 'WooCommerce could not be activated: ', 'theme2exsel-core' ) . $activated->get_error_message() );
	}
	// Load it for the rest of this request so the next steps can use it.
	if ( ! class_exists( 'WooCommerce' ) && file_exists( WP_PLUGIN_DIR . '/' . $file ) ) {
		include_once WP_PLUGIN_DIR . '/' . $file;
		if ( function_exists( 'WC' ) ) {
			WC();
			do_action( 'woocommerce_loaded' );
		}
	}
	if ( class_exists( 'WC_Install' ) ) {
		WC_Install::install();
	}
	return array( 'ok', __( 'WooCommerce installed and activated.', 'theme2exsel-core' ) );
}

/**
 * Step: WooCommerce store settings that matter for the theme.
 *
 * @param array $store   country, currency, tax, prices_include_tax.
 * @param array $pricing model, guest_checkout.
 * @return array
 */
function theme2exsel_core_setup_store( array $store, array $pricing ) {
	$country  = strtoupper( preg_replace( '/[^A-Za-z:]/', '', (string) ( $store['country'] ?? 'GB' ) ) );
	$currency = strtoupper( preg_replace( '/[^A-Za-z]/', '', (string) ( $store['currency'] ?? 'GBP' ) ) );
	if ( function_exists( 'get_woocommerce_currencies' ) && ! array_key_exists( $currency, get_woocommerce_currencies() ) ) {
		$currency = 'GBP';
	}
	update_option( 'woocommerce_default_country', $country );
	update_option( 'woocommerce_currency', $currency );
	update_option( 'woocommerce_calc_taxes', ! empty( $store['tax'] ) ? 'yes' : 'no' );
	update_option( 'woocommerce_prices_include_tax', ! empty( $store['prices_include_tax'] ) ? 'yes' : 'no' );
	update_option( 'woocommerce_tax_display_shop', ! empty( $store['prices_include_tax'] ) ? 'incl' : 'excl' );
	update_option( 'woocommerce_tax_display_cart', ! empty( $store['prices_include_tax'] ) ? 'incl' : 'excl' );
	update_option( 'woocommerce_enable_guest_checkout', ( ! empty( $pricing['guest_checkout'] ) && 'public' === ( $pricing['model'] ?? '' ) ) ? 'yes' : 'no' );
	update_option( 'woocommerce_enable_myaccount_registration', 'yes' );
	update_option( 'woocommerce_coming_soon', 'no' );
	update_option( 'woocommerce_store_pages_only', 'no' );
	$profile = get_option( 'woocommerce_onboarding_profile', array() );
	$profile = is_array( $profile ) ? $profile : array();
	if ( empty( $profile['completed'] ) && empty( $profile['skipped'] ) ) {
		$profile['skipped'] = true;
		update_option( 'woocommerce_onboarding_profile', $profile );
	}
	if ( class_exists( 'WC_Install' ) ) {
		WC_Install::create_pages();
	}
	// A standard tax rate for the store country, once, only when tax is on, a rate is given and none exists yet.
	$rate = isset( $store['tax_rate'] ) && '' !== (string) $store['tax_rate'] ? (float) $store['tax_rate'] : null;
	if ( ! empty( $store['tax'] ) && null !== $rate && $rate >= 0 && $rate < 100 && class_exists( 'WC_Tax' ) ) {
		$base = strtoupper( substr( $country, 0, 2 ) );
		if ( ! WC_Tax::find_rates( array( 'country' => $base, 'tax_class' => '' ) ) ) {
			WC_Tax::_insert_tax_rate(
				array(
					'tax_rate_country'  => $base,
					'tax_rate'          => wc_format_decimal( $rate, 4 ),
					'tax_rate_name'     => sanitize_text_field( (string) ( $store['tax_name'] ?? __( 'VAT', 'theme2exsel-core' ) ) ),
					'tax_rate_priority' => 1,
					'tax_rate_compound' => 0,
					'tax_rate_shipping' => 1,
					'tax_rate_order'    => 0,
					'tax_rate_class'    => '',
				)
			);
		}
	}
	/* translators: 1: country code, 2: currency code */
	return array( 'ok', sprintf( __( 'Store set to %1$s, %2$s; WooCommerce pages in place.', 'theme2exsel-core' ), $country, $currency ) );
}

/**
 * Step: pretty permalinks (the theme's links and the llms.txt route need them).
 *
 * @return array
 */
function theme2exsel_core_setup_permalinks() {
	if ( '' !== (string) get_option( 'permalink_structure' ) ) {
		return array( 'skip', __( 'Permalinks already set.', 'theme2exsel-core' ) );
	}
	global $wp_rewrite;
	$wp_rewrite->set_permalink_structure( '/%postname%/' );
	return array( 'ok', __( 'Permalinks set to post name.', 'theme2exsel-core' ) );
}

/* ------------------------------------------------------------------------------------------------
 * Pages
 * --------------------------------------------------------------------------------------------- */

/**
 * The pages setup creates. `legal` pages start from neutral templates and carry a review flag until the owner
 * marks them reviewed. `template` names a theme page template file; it is applied only if the theme has it.
 *
 * @return array[] key => title, slug, content, legal, template
 */
function theme2exsel_core_setup_page_specs() {
	$id    = theme2exsel_core_identity();
	$name  = '' !== $id['legal_name'] ? $id['legal_name'] : $id['store_name'];
	$email = $id['email'];
	$contact_lines = array_filter(
		array(
			'' !== $name ? '<strong>' . esc_html( $name ) . '</strong>' : '',
			'' !== $id['address'] ? nl2br( esc_html( $id['address'] ) ) : '',
			'' !== $id['company_no'] ? esc_html__( 'Company number:', 'theme2exsel-core' ) . ' ' . esc_html( $id['company_no'] ) : '',
			'' !== $id['vat_no'] ? esc_html__( 'VAT number:', 'theme2exsel-core' ) . ' ' . esc_html( $id['vat_no'] ) : '',
			'' !== $email ? esc_html__( 'Email:', 'theme2exsel-core' ) . ' <a href="mailto:' . esc_attr( $email ) . '">' . esc_html( $email ) . '</a>' : '',
			'' !== $id['phone'] ? esc_html__( 'Phone:', 'theme2exsel-core' ) . ' ' . esc_html( $id['phone'] ) : '',
			'' !== $id['support_hours'] ? esc_html__( 'Hours:', 'theme2exsel-core' ) . ' ' . esc_html( $id['support_hours'] ) : '',
		)
	);
	$who = '<!-- wp:paragraph --><p>' . implode( '<br>', $contact_lines ) . '</p><!-- /wp:paragraph -->';
	$p   = static function ( $text ) {
		return '<!-- wp:paragraph --><p>' . esc_html( $text ) . '</p><!-- /wp:paragraph -->';
	};
	$h   = static function ( $text ) {
		return '<!-- wp:heading --><h2 class="wp-block-heading">' . esc_html( $text ) . '</h2><!-- /wp:heading -->';
	};

	return array(
		'about'    => array(
			'title'    => __( 'About us', 'theme2exsel-core' ),
			'slug'     => 'about',
			'template' => 'page-templates/template-centred.php',
			'content'  => $p( __( 'Tell your customers who you are, what you sell and why they can rely on you. Replace this text from Pages → About us.', 'theme2exsel-core' ) ) . $who,
		),
		'contact'  => array(
			'title'    => __( 'Contact us', 'theme2exsel-core' ),
			'slug'     => 'contact',
			'template' => 'page-templates/template-centred.php',
			'content'  => $p( __( 'We reply to every message within one working day.', 'theme2exsel-core' ) ) . $who,
		),
		'enquiry'  => array(
			'title'    => __( 'Trade enquiry', 'theme2exsel-core' ),
			'slug'     => 'trade-enquiry',
			'template' => 'page-templates/template-centred.php',
			'content'  => '<!-- wp:shortcode -->[theme2exsel_enquiry]<!-- /wp:shortcode -->',
		),
		'delivery' => array(
			'title'    => __( 'Delivery', 'theme2exsel-core' ),
			'slug'     => 'delivery',
			'legal'    => true,
			'template' => 'page-templates/template-legal.php',
			'content'  => $h( __( 'Where we deliver', 'theme2exsel-core' ) ) . $p( __( 'State the countries you deliver to, the carriers you use and any areas you exclude.', 'theme2exsel-core' ) )
				. $h( __( 'Delivery times and costs', 'theme2exsel-core' ) ) . $p( __( 'State when orders are dispatched, how long delivery takes and how delivery is charged.', 'theme2exsel-core' ) )
				. $h( __( 'Tracking', 'theme2exsel-core' ) ) . $p( __( 'Tracking numbers appear in your account and in the dispatch email as soon as your order ships.', 'theme2exsel-core' ) ),
		),
		'returns'  => array(
			'title'    => __( 'Returns and refunds', 'theme2exsel-core' ),
			'slug'     => 'returns',
			'legal'    => true,
			'template' => 'page-templates/template-legal.php',
			'content'  => $h( __( 'How to return an item', 'theme2exsel-core' ) ) . $p( __( 'Explain how a customer starts a return, the time limit, the condition items must be in and who pays for return postage.', 'theme2exsel-core' ) )
				. $h( __( 'Faulty or damaged items', 'theme2exsel-core' ) ) . $p( __( 'Explain how to report a fault or damage and what you will do about it.', 'theme2exsel-core' ) )
				. $h( __( 'Refunds', 'theme2exsel-core' ) ) . $p( __( 'Explain when and how refunds are paid.', 'theme2exsel-core' ) ) . $who,
		),
		'terms'    => array(
			'title'    => __( 'Terms and conditions', 'theme2exsel-core' ),
			'slug'     => 'terms-and-conditions',
			'legal'    => true,
			'template' => 'page-templates/template-legal.php',
			'content'  => $h( __( 'Who we are', 'theme2exsel-core' ) ) . $who
				. $h( __( 'Orders and contract', 'theme2exsel-core' ) ) . $p( __( 'Set out when a contract is formed, how prices and taxes are shown and how payment is taken.', 'theme2exsel-core' ) )
				. $h( __( 'Delivery, risk and ownership', 'theme2exsel-core' ) ) . $p( __( 'Set out when risk and ownership pass to the customer.', 'theme2exsel-core' ) )
				. $h( __( 'Cancellation and returns', 'theme2exsel-core' ) ) . $p( __( 'Set out the cancellation rights that apply to your customers and link to your returns page.', 'theme2exsel-core' ) )
				. $h( __( 'Liability and governing law', 'theme2exsel-core' ) ) . $p( __( 'Set out your liability terms and the law and courts that apply.', 'theme2exsel-core' ) ),
		),
		'privacy'  => array(
			'title'    => __( 'Privacy policy', 'theme2exsel-core' ),
			'slug'     => 'privacy-policy',
			'legal'    => true,
			'template' => 'page-templates/template-legal.php',
			'content'  => $h( __( 'Who is responsible for your data', 'theme2exsel-core' ) ) . $who
				. $h( __( 'What we collect and why', 'theme2exsel-core' ) ) . $p( __( 'List the personal data you collect (orders, accounts, enquiries, analytics), the purpose and legal basis for each, and how long you keep it.', 'theme2exsel-core' ) )
				. $h( __( 'Who we share it with', 'theme2exsel-core' ) ) . $p( __( 'List your processors: payment providers, carriers, email and hosting services, and any advertising partners.', 'theme2exsel-core' ) )
				. $h( __( 'Your rights', 'theme2exsel-core' ) ) . $p( __( 'Explain how customers can access, correct, delete or export their data and how to complain to the regulator.', 'theme2exsel-core' ) ),
		),
		'cookies'  => array(
			'title'    => __( 'Cookie policy', 'theme2exsel-core' ),
			'slug'     => 'cookie-policy',
			'legal'    => true,
			'template' => 'page-templates/template-legal.php',
			'content'  => $h( __( 'Essential cookies', 'theme2exsel-core' ) ) . $p( __( 'The basket, checkout, sign-in and your cookie choice use essential cookies. They are always on.', 'theme2exsel-core' ) )
				. $h( __( 'Analytics and marketing cookies', 'theme2exsel-core' ) ) . $p( __( 'With your consent we use analytics and advertising cookies. List each provider here. You can change your choice at any time from the cookie settings link in the footer.', 'theme2exsel-core' ) ),
		),
	);
}

/**
 * WordPress's default privacy-policy text for this site in its locale, line endings normalised; '' when WordPress
 * cannot build it.
 *
 * @return string
 */
function theme2exsel_core_default_privacy_content() {
	if ( ! class_exists( 'WP_Privacy_Policy_Content' ) ) {
		$file = ABSPATH . 'wp-admin/includes/class-wp-privacy-policy-content.php';
		if ( ! is_readable( $file ) ) {
			return '';
		}
		require_once $file;
	}
	$switched = function_exists( 'switch_to_locale' ) && switch_to_locale( get_locale() );
	$content  = (string) WP_Privacy_Policy_Content::get_default_content();
	if ( $switched ) {
		restore_previous_locale();
	}
	return trim( str_replace( "\r\n", "\n", $content ) );
}

/**
 * Is this WordPress's own untouched privacy-policy draft, the one the installer writes? Every condition must hold,
 * so a draft a person made, wrote or changed is never replaced (Codex r12 Z23): it is the site's privacy page, not
 * made by this setup, has no revisions, keeps the installer's template meta, and carries the installer's exact row
 * (see theme2exsel_core_privacy_installer_fingerprint()).
 *
 * @param WP_Post|null $post Candidate page.
 * @return bool
 */
function theme2exsel_core_is_untouched_privacy_stub( $post ) {
	if ( ! $post instanceof WP_Post || 'page' !== $post->post_type || 'draft' !== $post->post_status ) {
		return false;
	}
	if ( (int) get_option( 'wp_page_for_privacy_policy' ) !== (int) $post->ID || get_post_meta( $post->ID, '_t2xc_setup', true ) ) {
		return false;
	}
	if ( wp_get_post_revisions( $post->ID, array( 'fields' => 'ids' ) ) || 'default' !== get_post_meta( $post->ID, '_wp_page_template', true ) ) {
		return false;
	}
	return theme2exsel_core_privacy_installer_fingerprint( $post, theme2exsel_core_default_privacy_content() );
}

/**
 * Does this post carry the exact row WordPress's installer writes for the privacy page (wp_install_defaults() in
 * wp-admin/includes/upgrade.php)? The installer inserts it directly into the posts table as page ID 3 with guid
 * "<home>/?page_id=3", WordPress's translated title and slug ("Privacy Policy", "privacy-policy"), a real GMT
 * creation date equal to its modified date, and WordPress's default privacy text. A draft made through any
 * WordPress API (the editor, REST, Settings > Privacy > Create, wp_insert_post) gets an empty slug and a floating
 * GMT date of 0000-00-00 00:00:00 instead, so it can never match, whatever its text (Codex r12 Z23 closure). Pure:
 * reads only the post and the given default text, so fixtures can test it directly.
 *
 * @param WP_Post|null $post    Candidate page.
 * @param string       $default WordPress's default privacy text for this site ('' = unknown: never matches).
 * @return bool
 */
function theme2exsel_core_privacy_installer_fingerprint( $post, $default ) {
	if ( ! $post instanceof WP_Post || 'page' !== $post->post_type || 'draft' !== $post->post_status || 3 !== (int) $post->ID ) {
		return false;
	}
	if ( '/?page_id=3' !== substr( (string) $post->guid, -11 ) ) {
		return false;
	}
	// phpcs:ignore WordPress.WP.I18n.MissingArgDomain -- WordPress core's own strings, as the installer wrote them.
	if ( __( 'Privacy Policy' ) !== $post->post_title || __( 'privacy-policy' ) !== $post->post_name ) {
		return false;
	}
	if ( '0000-00-00 00:00:00' === $post->post_date_gmt || '' === (string) $post->post_date_gmt || $post->post_modified_gmt !== $post->post_date_gmt ) {
		return false;
	}
	$default = (string) $default;
	return '' !== $default && hash_equals( hash( 'sha256', $default ), hash( 'sha256', trim( str_replace( "\r\n", "\n", (string) $post->post_content ) ) ) );
}

/**
 * Step: create the pages that do not exist yet. Returns [ log row, key => page id ].
 *
 * @param bool $replace_front Make the setup Home page the front page even if the store already has one.
 * @return array
 */
function theme2exsel_core_setup_pages( $replace_front = false ) {
	$ids     = get_option( 't2xc_pages', array() );
	$ids     = is_array( $ids ) ? $ids : array();
	$made    = 0;
	$theme   = wp_get_theme();
	$tpls    = array_keys( (array) $theme->get_page_templates() );
	foreach ( theme2exsel_core_setup_page_specs() as $key => $spec ) {
		if ( ! empty( $ids[ $key ] ) && get_post( (int) $ids[ $key ] ) && 'trash' !== get_post_status( (int) $ids[ $key ] ) ) {
			continue;
		}
		$existing = get_page_by_path( $spec['slug'] );
		if ( 'privacy' === $key && ! $existing ) {
			$wp_privacy = (int) get_option( 'wp_page_for_privacy_policy' );
			$existing   = $wp_privacy ? get_post( $wp_privacy ) : null;
			if ( $existing && 'trash' === $existing->post_status ) {
				$existing = null;
			}
		}
		if ( $existing ) {
			$ids[ $key ] = (int) $existing->ID;
			// Only WordPress's own untouched privacy-policy draft is replaced by the template. A draft or private
			// policy someone has written keeps its text and status (Codex r12 Z23).
			if ( 'privacy' === $key && theme2exsel_core_is_untouched_privacy_stub( $existing ) ) {
				wp_update_post( array( 'ID' => $existing->ID, 'post_status' => 'publish', 'post_content' => $spec['content'] ) );
				update_post_meta( $existing->ID, '_t2xc_setup', 1 );
				update_post_meta( $existing->ID, '_t2xc_legal_review', 1 );
			}
			continue;
		}
		$page_id = wp_insert_post(
			array(
				'post_type'    => 'page',
				'post_status'  => 'publish',
				'post_title'   => $spec['title'],
				'post_name'    => $spec['slug'],
				'post_content' => $spec['content'],
			),
			true
		);
		if ( is_wp_error( $page_id ) ) {
			continue;
		}
		update_post_meta( $page_id, '_t2xc_setup', 1 );
		if ( ! empty( $spec['legal'] ) ) {
			update_post_meta( $page_id, '_t2xc_legal_review', 1 );
		}
		if ( ! empty( $spec['template'] ) && in_array( $spec['template'], $tpls, true ) ) {
			update_post_meta( $page_id, '_wp_page_template', $spec['template'] );
		}
		$ids[ $key ] = (int) $page_id;
		++$made;
	}
	update_option( 't2xc_pages', $ids );
	if ( ! empty( $ids['privacy'] ) ) {
		update_option( 'wp_page_for_privacy_policy', (int) $ids['privacy'] );
	}
	if ( ! empty( $ids['terms'] ) && class_exists( 'WooCommerce' ) ) {
		update_option( 'woocommerce_terms_page_id', (int) $ids['terms'] );
	}
	// The theme's front-page.php renders the home page; the static front page keeps "Home" in menus and breadcrumbs.
	$home = get_page_by_path( 'home' );
	if ( ! $home ) {
		$home_id = wp_insert_post( array( 'post_type' => 'page', 'post_status' => 'publish', 'post_title' => __( 'Home', 'theme2exsel-core' ), 'post_name' => 'home', 'post_content' => '' ) );
		if ( ! is_wp_error( $home_id ) ) {
			update_post_meta( $home_id, '_t2xc_setup', 1 );
			$home = get_post( $home_id );
		}
	}
	if ( $home ) {
		$ids['home'] = (int) $home->ID;
		// Set the front page only on a fresh store (latest-posts front page with at most WordPress's sample post) or
		// when the current setting is broken, or when the config asks for it; an existing choice is kept (Codex r12 Z24).
		$front    = (int) get_option( 'page_on_front' );
		$broken   = 'page' === get_option( 'show_on_front' ) && ( ! $front || 'publish' !== get_post_status( $front ) );
		$counts   = wp_count_posts( 'post' );
		$is_fresh = 'posts' === get_option( 'show_on_front' ) && (int) ( $counts->publish ?? 0 ) <= 1;
		if ( $replace_front || $broken || $is_fresh ) {
			update_option( 'show_on_front', 'page' );
			update_option( 'page_on_front', (int) $home->ID );
		}
	}
	/* translators: %d: number of pages */
	return array( array( 'ok', sprintf( _n( '%d page created; the rest already existed.', '%d pages created; the rest already existed.', $made, 'theme2exsel-core' ), $made ) ), $ids );
}

/* ------------------------------------------------------------------------------------------------
 * Menus and theme options
 * --------------------------------------------------------------------------------------------- */

/**
 * Create a menu once and assign it to a location (an existing assignment is left alone).
 *
 * @param string $location Theme location.
 * @param string $name     Menu name.
 * @param array  $items    Rows: [ 'page' => id ] or [ 'term' => id ] or [ 'url' => ..., 'title' => ... ].
 * @return bool True when a menu was created.
 */
function theme2exsel_core_setup_menu( $location, $name, array $items ) {
	$locations = get_theme_mod( 'nav_menu_locations', array() );
	$locations = is_array( $locations ) ? $locations : array();
	if ( ! empty( $locations[ $location ] ) && wp_get_nav_menu_object( $locations[ $location ] ) ) {
		return false;
	}
	$menu    = wp_get_nav_menu_object( $name );
	$menu_id = $menu ? (int) $menu->term_id : (int) wp_create_nav_menu( $name );
	if ( ! $menu_id || is_wp_error( $menu_id ) ) {
		return false;
	}
	if ( ! $menu || ! wp_get_nav_menu_items( $menu_id ) ) {
		foreach ( $items as $item ) {
			if ( ! empty( $item['page'] ) ) {
				wp_update_nav_menu_item( $menu_id, 0, array( 'menu-item-object-id' => (int) $item['page'], 'menu-item-object' => 'page', 'menu-item-type' => 'post_type', 'menu-item-status' => 'publish' ) );
			} elseif ( ! empty( $item['term'] ) ) {
				wp_update_nav_menu_item( $menu_id, 0, array( 'menu-item-object-id' => (int) $item['term'], 'menu-item-object' => 'product_cat', 'menu-item-type' => 'taxonomy', 'menu-item-status' => 'publish' ) );
			} elseif ( ! empty( $item['url'] ) ) {
				wp_update_nav_menu_item( $menu_id, 0, array( 'menu-item-title' => $item['title'], 'menu-item-url' => $item['url'], 'menu-item-status' => 'publish' ) );
			}
		}
	}
	$locations[ $location ] = $menu_id;
	set_theme_mod( 'nav_menu_locations', $locations );
	return true;
}

/**
 * Step: menus for the department strip and the four footer columns.
 *
 * @param array $pages key => page id from the pages step.
 * @return array
 */
function theme2exsel_core_setup_menus( array $pages ) {
	$depts = array();
	if ( taxonomy_exists( 'product_cat' ) ) {
		$terms = get_terms( array( 'taxonomy' => 'product_cat', 'parent' => 0, 'hide_empty' => false, 'number' => 10, 'exclude' => array( (int) get_option( 'default_product_cat' ) ) ) );
		foreach ( is_array( $terms ) ? $terms : array() as $term ) {
			$depts[] = array( 'term' => $term->term_id );
		}
	}
	$page = static function ( $key ) use ( $pages ) {
		return ! empty( $pages[ $key ] ) ? array( 'page' => (int) $pages[ $key ] ) : array();
	};
	$woo  = static function ( $name ) {
		$id = function_exists( 'wc_get_page_id' ) ? (int) wc_get_page_id( $name ) : 0;
		return $id > 0 ? array( 'page' => $id ) : array();
	};
	$made = 0;
	$made += (int) theme2exsel_core_setup_menu( 'primary', __( 'Departments', 'theme2exsel-core' ), $depts );
	$made += (int) theme2exsel_core_setup_menu( 'footer-1', __( 'Footer: about', 'theme2exsel-core' ), array_filter( array( $page( 'about' ), $page( 'contact' ) ) ) );
	$made += (int) theme2exsel_core_setup_menu( 'footer-2', __( 'Footer: trade', 'theme2exsel-core' ), array_filter( array( $page( 'enquiry' ), $page( 'delivery' ), $woo( 'shop' ) ) ) );
	$made += (int) theme2exsel_core_setup_menu( 'footer-3', __( 'Footer: departments', 'theme2exsel-core' ), array_slice( $depts, 0, 6 ) );
	$made += (int) theme2exsel_core_setup_menu( 'footer-4', __( 'Footer: help', 'theme2exsel-core' ), array_filter( array( $woo( 'myaccount' ), $page( 'returns' ), $page( 'terms' ), $page( 'privacy' ), $page( 'cookies' ) ) ) );
	/* translators: %d: number of menus */
	return array( 'ok', sprintf( _n( '%d menu created and assigned.', '%d menus created and assigned.', $made, 'theme2exsel-core' ), $made ) );
}

/**
 * Step: theme options that follow from identity, store and buying model. Explicit `theme` values win.
 *
 * @param array $theme   t2x_* => value overrides.
 * @param array $store   Store config.
 * @param array $pricing Pricing config.
 * @param array $pages   key => page id.
 * @return array
 */
function theme2exsel_core_setup_theme_mods( array $theme, array $store, array $pricing, array $pages ) {
	if ( 'theme2exsel' !== get_template() ) {
		return array( 'skip', __( 'The active theme is not theme2exsel, so theme options were left alone.', 'theme2exsel-core' ) );
	}
	$country = (string) ( $store['country'] ?? '' );
	$name    = $country;
	if ( function_exists( 'WC' ) && WC()->countries ) {
		$all  = WC()->countries->get_countries();
		$code = strtoupper( substr( $country, 0, 2 ) );
		$name = $all[ $code ] ?? $country;
	}
	$mods = array(
		't2x_show_prices'   => 'enquiry' !== ( $pricing['model'] ?? 'public' ),
		't2x_enquiry_email' => theme2exsel_core_identity( 'email' ),
		't2x_contact_page'  => (int) ( $pages['contact'] ?? 0 ),
	);
	if ( '' !== (string) ( $store['deliver_to'] ?? '' ) ) {
		$mods['t2x_deliver_to'] = sanitize_text_field( $store['deliver_to'] );
	} elseif ( '' !== $name ) {
		$mods['t2x_deliver_to'] = $name;
	}
	foreach ( $theme as $key => $value ) {
		if ( 0 === strpos( (string) $key, 't2x_' ) ) {
			$mods[ sanitize_key( $key ) ] = is_scalar( $value ) ? ( is_string( $value ) ? sanitize_text_field( $value ) : $value ) : '';
		}
	}
	foreach ( $mods as $key => $value ) {
		set_theme_mod( $key, $value );
	}
	if ( function_exists( 'theme2exsel_cache_bump' ) ) {
		theme2exsel_cache_bump();
	}
	return array( 'ok', __( 'Theme options set.', 'theme2exsel-core' ) );
}

/* ------------------------------------------------------------------------------------------------
 * Demo content
 * --------------------------------------------------------------------------------------------- */

/**
 * The demo data file shipped with the plugin.
 *
 * @return array|null
 */
function theme2exsel_core_demo_data() {
	$file = THEME2EXSEL_CORE_DIR . 'demo/demo.json';
	if ( ! is_readable( $file ) ) {
		return null;
	}
	$data = json_decode( (string) file_get_contents( $file ), true ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents -- local packaged file.
	return is_array( $data ) ? $data : null;
}

/**
 * Demo structured data with every {"asset": "<packaged file>"} replaced by that file's URL on this site (documents
 * become "href", videos "src"); every other scalar is sanitised as text.
 *
 * @param mixed  $value Value.
 * @param string $title Title for uploaded media.
 * @return mixed
 */
function theme2exsel_core_demo_resolve_assets( $value, $title ) {
	if ( ! is_array( $value ) ) {
		return is_scalar( $value ) ? sanitize_text_field( (string) $value ) : '';
	}
	$out = array();
	foreach ( $value as $k => $v ) {
		if ( 'asset' === $k && is_string( $v ) ) {
			$att = theme2exsel_core_demo_image( $v, $title );
			$url = $att ? (string) wp_get_attachment_url( $att ) : '';
			$is_video = (bool) preg_match( '/\.mp4$/i', $v );
			$out[ $is_video ? 'src' : 'href' ] = $url;
			continue;
		}
		$out[ $k ] = theme2exsel_core_demo_resolve_assets( $v, $title );
	}
	return $out;
}

/**
 * Import one packaged file (image, PDF or MP4) into the media library (once; reused on later runs).
 *
 * @param string $rel   Path relative to demo/.
 * @param string $title Alt text and title.
 * @return int Attachment id or 0.
 */
function theme2exsel_core_demo_image( $rel, $title ) {
	$rel = ltrim( str_replace( array( '..', '\\' ), array( '', '/' ), (string) $rel ), '/' );
	if ( '' === $rel ) {
		return 0;
	}
	$found = get_posts( array( 'post_type' => 'attachment', 'post_status' => 'inherit', 'posts_per_page' => 1, 'fields' => 'ids', 'meta_key' => '_t2xc_demo_src', 'meta_value' => $rel ) ); // phpcs:ignore WordPress.DB.SlowDBQuery -- one-off import.
	if ( $found ) {
		return (int) $found[0];
	}
	$src = THEME2EXSEL_CORE_DIR . 'demo/' . $rel;
	if ( ! is_readable( $src ) ) {
		return 0;
	}
	require_once ABSPATH . 'wp-admin/includes/file.php';
	require_once ABSPATH . 'wp-admin/includes/media.php';
	require_once ABSPATH . 'wp-admin/includes/image.php';
	$tmp = wp_tempnam( basename( $src ) );
	if ( ! $tmp || ! copy( $src, $tmp ) ) {
		return 0;
	}
	$att = media_handle_sideload( array( 'name' => basename( $src ), 'tmp_name' => $tmp ), 0, $title );
	if ( is_wp_error( $att ) ) {
		wp_delete_file( $tmp );
		return 0;
	}
	update_post_meta( $att, '_t2xc_demo_src', $rel );
	update_post_meta( $att, '_t2xc_demo', 1 );
	update_post_meta( $att, '_wp_attachment_image_alt', sanitize_text_field( $title ) );
	return (int) $att;
}

/**
 * Import the demo departments and products. Products already imported (matched by SKU) are left alone.
 *
 * @return array[] log rows
 */
function theme2exsel_core_demo_import() {
	$data = theme2exsel_core_demo_data();
	if ( ! $data ) {
		return array( array( 'error', __( 'The demo data file is missing from the plugin.', 'theme2exsel-core' ) ) );
	}
	if ( function_exists( 'set_time_limit' ) ) {
		@set_time_limit( 300 ); // phpcs:ignore WordPress.PHP.NoSilencedErrors.Discouraged -- may be disabled by the host.
	}
	$terms = array();
	foreach ( (array) ( $data['departments'] ?? array() ) as $dept ) {
		$slug  = sanitize_title( $dept['slug'] ?? $dept['name'] ?? '' );
		$found = get_term_by( 'slug', $slug, 'product_cat' );
		if ( $found ) {
			$terms[ $slug ] = (int) $found->term_id;
			continue;
		}
		$made = wp_insert_term( sanitize_text_field( $dept['name'] ), 'product_cat', array( 'slug' => $slug, 'description' => sanitize_textarea_field( $dept['description'] ?? '' ) ) );
		if ( is_wp_error( $made ) ) {
			continue;
		}
		$terms[ $slug ] = (int) $made['term_id'];
		update_term_meta( $made['term_id'], 't2xc_demo', 1 );
		if ( ! empty( $dept['image'] ) ) {
			$img = theme2exsel_core_demo_image( $dept['image'], $dept['name'] );
			if ( $img ) {
				update_term_meta( $made['term_id'], 'thumbnail_id', $img );
			}
		}
	}

	$created = 0;
	$kept    = 0;
	foreach ( (array) ( $data['products'] ?? array() ) as $row ) {
		$sku = sanitize_text_field( $row['sku'] ?? '' );
		if ( '' === $sku || ! class_exists( 'WC_Product_Simple' ) ) {
			continue;
		}
		if ( wc_get_product_id_by_sku( $sku ) ) {
			++$kept;
			continue;
		}
		$product = new WC_Product_Simple();
		$product->set_name( sanitize_text_field( $row['name'] ?? $sku ) );
		$product->set_sku( $sku );
		$product->set_status( 'publish' );
		$product->set_catalog_visibility( 'visible' );
		$product->set_description( wp_kses_post( $row['description'] ?? '' ) );
		$product->set_short_description( wp_kses_post( $row['short'] ?? '' ) );
		if ( isset( $row['regular_price'] ) ) {
			$product->set_regular_price( wc_format_decimal( $row['regular_price'] ) );
		}
		if ( isset( $row['sale_price'] ) ) {
			$product->set_sale_price( wc_format_decimal( $row['sale_price'] ) );
		}
		if ( isset( $row['stock'] ) ) {
			$product->set_manage_stock( true );
			$product->set_stock_quantity( (int) $row['stock'] );
		}
		if ( isset( $row['weight'] ) ) {
			$product->set_weight( wc_format_decimal( $row['weight'] ) );
		}
		$slug = sanitize_title( $row['department'] ?? '' );
		if ( isset( $terms[ $slug ] ) ) {
			$product->set_category_ids( array( $terms[ $slug ] ) );
		}
		$attrs = array();
		foreach ( (array) ( $row['attributes'] ?? array() ) as $label => $value ) {
			$attr = new WC_Product_Attribute();
			$attr->set_name( sanitize_text_field( $label ) );
			$attr->set_options( array_map( 'sanitize_text_field', (array) $value ) );
			$attr->set_visible( true );
			$attrs[] = $attr;
		}
		if ( $attrs ) {
			$product->set_attributes( $attrs );
		}
		$gallery = array();
		foreach ( (array) ( $row['images'] ?? array() ) as $i => $rel ) {
			$img = theme2exsel_core_demo_image( $rel, $product->get_name() );
			if ( ! $img ) {
				continue;
			}
			if ( 0 === $i ) {
				$product->set_image_id( $img );
			} else {
				$gallery[] = $img;
			}
		}
		$product->set_gallery_image_ids( $gallery );
		foreach ( (array) ( $row['meta'] ?? array() ) as $key => $value ) {
			$product->update_meta_data( sanitize_key( $key ), sanitize_text_field( (string) $value ) );
		}
		if ( ! empty( $row['gtin'] ) && method_exists( $product, 'set_global_unique_id' ) ) {
			$product->set_global_unique_id( preg_replace( '/\D/', '', (string) $row['gtin'] ) );
		}
		// Structured product data the theme reads as JSON (ff_specs, ff_faq, ff_documents, ff_videos, ff_m360 ...),
		// stored with its own schema - never through the scalar text sanitiser (Codex r12 Z26). Packaged documents
		// and videos are uploaded to the media library and referenced by their own URL on this site.
		foreach ( (array) ( $row['meta_json'] ?? array() ) as $key => $value ) {
			$key = sanitize_key( $key );
			if ( 0 !== strpos( $key, 'ff_' ) || ! is_array( $value ) ) {
				continue;
			}
			$value = theme2exsel_core_demo_resolve_assets( $value, $product->get_name() );
			// WooCommerce's data store slashes meta itself when it saves; slashing here as well would store literal
			// backslashes and break the JSON.
			$product->update_meta_data( $key, (string) wp_json_encode( $value, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) );
		}
		$product->update_meta_data( '_t2xc_demo', 1 );
		$pid = $product->save();
		if ( $pid && ! empty( $row['brand'] ) && taxonomy_exists( 'product_brand' ) ) {
			wp_set_object_terms( $pid, sanitize_text_field( $row['brand'] ), 'product_brand' );
		}
		++$created;
	}
	update_option( 't2xc_demo_imported', gmdate( 'c' ) );
	if ( function_exists( 'theme2exsel_cache_bump' ) ) {
		theme2exsel_cache_bump();
	}
	return array(
		/* translators: 1: departments, 2: products created, 3: products already present */
		array( 'ok', sprintf( __( 'Demo: %1$d departments, %2$d products created, %3$d already present.', 'theme2exsel-core' ), count( $terms ), $created, $kept ) ),
	);
}

/**
 * Remove everything the demo importer created: products, departments and images marked as demo.
 *
 * @return array log row
 */
function theme2exsel_core_demo_remove() {
	$removed = 0;
	if ( function_exists( 'wc_get_products' ) ) {
		foreach ( wc_get_products( array( 'limit' => -1, 'status' => array( 'publish', 'draft', 'private', 'pending' ), 'meta_key' => '_t2xc_demo', 'meta_value' => 1, 'return' => 'objects' ) ) as $product ) { // phpcs:ignore WordPress.DB.SlowDBQuery -- admin action.
			$product->delete( true );
			++$removed;
		}
	}
	foreach ( get_posts( array( 'post_type' => 'attachment', 'post_status' => 'inherit', 'posts_per_page' => -1, 'fields' => 'ids', 'meta_key' => '_t2xc_demo', 'meta_value' => 1 ) ) as $att ) { // phpcs:ignore WordPress.DB.SlowDBQuery -- admin action.
		wp_delete_attachment( $att, true );
	}
	$terms = get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => false, 'meta_key' => 't2xc_demo', 'meta_value' => 1, 'fields' => 'ids' ) ); // phpcs:ignore WordPress.DB.SlowDBQuery -- admin action.
	foreach ( is_array( $terms ) ? $terms : array() as $term_id ) {
		wp_delete_term( $term_id, 'product_cat' );
	}
	delete_option( 't2xc_demo_imported' );
	if ( function_exists( 'theme2exsel_cache_bump' ) ) {
		theme2exsel_cache_bump();
	}
	/* translators: %d: number of products */
	return array( 'ok', sprintf( __( 'Demo content removed (%d products).', 'theme2exsel-core' ), $removed ) );
}

/* ------------------------------------------------------------------------------------------------
 * Legal review reminder
 * --------------------------------------------------------------------------------------------- */

add_action(
	'wp_footer',
	static function () {
		if ( ! is_page() || ! current_user_can( 'edit_pages' ) || ! get_post_meta( get_queried_object_id(), '_t2xc_legal_review', true ) ) {
			return;
		}
		echo '<div class="t2xc-review-note" role="note">' . esc_html__( 'Only you can see this: this page started from a neutral template. Have it reviewed for your business and country, then tick "Reviewed" in the page editor sidebar.', 'theme2exsel-core' ) . '</div>';
	}
);

add_action(
	'add_meta_boxes_page',
	static function ( $post ) {
		if ( ! get_post_meta( $post->ID, '_t2xc_legal_review', true ) ) {
			return;
		}
		add_meta_box(
			't2xc-legal-review',
			__( 'Legal review', 'theme2exsel-core' ),
			static function ( $post ) {
				wp_nonce_field( 't2xc_legal_review', 't2xc_legal_review_nonce' );
				echo '<label><input type="checkbox" name="t2xc_legal_reviewed" value="1"> ' . esc_html__( 'Reviewed: this text is right for my business.', 'theme2exsel-core' ) . '</label>';
			},
			'page',
			'side'
		);
	}
);

add_action(
	'save_post_page',
	static function ( $post_id ) {
		if ( ! isset( $_POST['t2xc_legal_review_nonce'] ) || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['t2xc_legal_review_nonce'] ) ), 't2xc_legal_review' ) ) {
			return;
		}
		if ( ! current_user_can( 'edit_page', $post_id ) ) {
			return;
		}
		if ( ! empty( $_POST['t2xc_legal_reviewed'] ) ) {
			delete_post_meta( $post_id, '_t2xc_legal_review' );
		}
	}
);

/* ------------------------------------------------------------------------------------------------
 * The wizard screen
 * --------------------------------------------------------------------------------------------- */

add_action(
	'admin_menu',
	static function () {
		add_theme_page( __( 'theme2exsel Setup', 'theme2exsel-core' ), __( 'theme2exsel Setup', 'theme2exsel-core' ), 'manage_options', 'theme2exsel-setup', 'theme2exsel_core_render_wizard' );
	}
);

add_action(
	'admin_init',
	static function () {
		if ( ! get_transient( 't2xc_activation_redirect' ) || wp_doing_ajax() || ! current_user_can( 'manage_options' ) ) {
			return;
		}
		delete_transient( 't2xc_activation_redirect' );
		if ( isset( $_GET['activate-multi'] ) || get_option( 't2xc_setup_done' ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- core flag only.
			return;
		}
		wp_safe_redirect( admin_url( 'themes.php?page=theme2exsel-setup' ) );
		exit;
	}
);

add_action(
	'admin_notices',
	static function () {
		if ( get_option( 't2xc_setup_done' ) || ! current_user_can( 'manage_options' ) ) {
			return;
		}
		$screen = function_exists( 'get_current_screen' ) ? get_current_screen() : null;
		if ( $screen && 'appearance_page_theme2exsel-setup' === $screen->id ) {
			return;
		}
		echo '<div class="notice notice-info"><p>' . esc_html__( 'Your store is not set up yet.', 'theme2exsel-core' ) . ' <a class="button button-primary" href="' . esc_url( admin_url( 'themes.php?page=theme2exsel-setup' ) ) . '">' . esc_html__( 'Run the theme2exsel setup', 'theme2exsel-core' ) . '</a></p></div>';
	}
);

add_action(
	'admin_post_theme2exsel_core_setup',
	static function () {
		if ( ! current_user_can( 'manage_options' ) ) {
			wp_die( esc_html__( 'You are not allowed to run setup.', 'theme2exsel-core' ), 403 );
		}
		check_admin_referer( 'theme2exsel_core_setup' );
		// phpcs:disable WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- each value is sanitised by the setup steps.
		$post = wp_unslash( $_POST );
		// phpcs:enable
		if ( isset( $post['t2xc_remove_demo'] ) ) {
			$log = array( theme2exsel_core_demo_remove() );
		} else {
			$cfg = array(
				'identity'    => isset( $post['identity'] ) && is_array( $post['identity'] ) ? $post['identity'] : array(),
				'pricing'     => array(
					'model'          => sanitize_key( $post['model'] ?? 'public' ),
					'guest_checkout' => ! empty( $post['guest_checkout'] ),
				),
				'store'       => array(
					'country'            => sanitize_text_field( $post['country'] ?? 'GB' ),
					'currency'           => sanitize_text_field( $post['currency'] ?? 'GBP' ),
					'tax'                => ! empty( $post['tax'] ),
					'prices_include_tax' => ! empty( $post['prices_include_tax'] ),
				),
				'demo'        => 'demo' === sanitize_key( $post['content'] ?? 'empty' ),
				'install_woo' => ! empty( $post['install_woo'] ),
			);
			$log = theme2exsel_core_setup_run( $cfg );
		}
		set_transient( 't2xc_setup_log_' . get_current_user_id(), $log, 10 * MINUTE_IN_SECONDS );
		wp_safe_redirect( admin_url( 'themes.php?page=theme2exsel-setup&done=1' ) );
		exit;
	}
);

/**
 * Render the wizard.
 */
function theme2exsel_core_render_wizard() {
	if ( ! current_user_can( 'manage_options' ) ) {
		return;
	}
	$id      = theme2exsel_core_identity();
	$saved   = get_option( 't2xc_identity', array() );
	$model   = (string) theme2exsel_core_get( 'pricing', 'model', 'public' );
	$country = (string) get_option( 'woocommerce_default_country', 'GB' );
	$curr    = (string) get_option( 'woocommerce_currency', 'GBP' );
	echo '<div class="wrap t2xc-wrap t2xc-wizard"><h1>' . esc_html__( 'Set up your store', 'theme2exsel-core' ) . '</h1>';

	$log = get_transient( 't2xc_setup_log_' . get_current_user_id() );
	if ( isset( $_GET['done'] ) && is_array( $log ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- display only.
		delete_transient( 't2xc_setup_log_' . get_current_user_id() );
		$failed = array_filter(
			$log,
			static function ( $row ) {
				return is_array( $row ) && 'error' === ( $row[0] ?? '' );
			}
		);
		if ( $failed ) {
			echo '<div class="notice notice-error"><p><strong>' . esc_html__( 'Setup incomplete: a step failed. Fix the cause shown below and run setup again.', 'theme2exsel-core' ) . '</strong></p><ul class="t2xc-log">';
		} else {
			echo '<div class="notice notice-success"><p><strong>' . esc_html__( 'Setup finished.', 'theme2exsel-core' ) . '</strong> <a href="' . esc_url( home_url( '/' ) ) . '" target="_blank" rel="noopener">' . esc_html__( 'View your store', 'theme2exsel-core' ) . '</a></p><ul class="t2xc-log">';
		}
		foreach ( $log as $row ) {
			echo '<li class="t2xc-log--' . esc_attr( $row[0] ) . '">' . esc_html( $row[1] ) . '</li>';
		}
		echo '</ul></div>';
	}

	echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '">';
	wp_nonce_field( 'theme2exsel_core_setup' );
	echo '<input type="hidden" name="action" value="theme2exsel_core_setup">';

	echo '<h2>' . esc_html__( '1. Your business', 'theme2exsel-core' ) . '</h2><table class="form-table" role="presentation">';
	foreach ( theme2exsel_core_identity_fields() as $field ) {
		if ( 'logo_id' === $field['key'] ) {
			continue;
		}
		$value = $saved[ $field['key'] ] ?? ( 'store_name' === $field['key'] ? $id['store_name'] : '' );
		theme2exsel_core_render_field( 'identity[' . $field['key'] . ']', $field, $value );
	}
	echo '</table>';

	echo '<h2>' . esc_html__( '2. How customers buy', 'theme2exsel-core' ) . '</h2><table class="form-table" role="presentation">';
	theme2exsel_core_render_field(
		'model',
		array(
			'key'     => 'model',
			'label'   => __( 'Buying model', 'theme2exsel-core' ),
			'type'    => 'select',
			'choices' => array(
				'public'  => __( 'Prices for everyone, buy online', 'theme2exsel-core' ),
				'login'   => __( 'Prices after sign-in (trade accounts)', 'theme2exsel-core' ),
				'enquiry' => __( 'Price on enquiry (quote list, no online payment)', 'theme2exsel-core' ),
			),
		),
		$model
	);
	theme2exsel_core_render_field( 'guest_checkout', array( 'key' => 'guest_checkout', 'label' => __( 'Guests may buy without an account', 'theme2exsel-core' ), 'type' => 'bool' ), (int) theme2exsel_core_get( 'pricing', 'guest_checkout', 1 ) );
	theme2exsel_core_render_field( 'country', array( 'key' => 'country', 'label' => __( 'Store country (code, e.g. GB, US, DE)', 'theme2exsel-core' ), 'type' => 'text' ), $country );
	theme2exsel_core_render_field( 'currency', array( 'key' => 'currency', 'label' => __( 'Currency (code, e.g. GBP, USD, EUR)', 'theme2exsel-core' ), 'type' => 'text' ), $curr );
	theme2exsel_core_render_field( 'tax', array( 'key' => 'tax', 'label' => __( 'Charge tax (VAT / sales tax)', 'theme2exsel-core' ), 'type' => 'bool' ), 'no' !== get_option( 'woocommerce_calc_taxes', 'yes' ) );
	theme2exsel_core_render_field( 'prices_include_tax', array( 'key' => 'prices_include_tax', 'label' => __( 'Prices I enter include tax', 'theme2exsel-core' ), 'type' => 'bool' ), 'no' !== get_option( 'woocommerce_prices_include_tax', 'yes' ) );
	echo '</table>';

	echo '<h2>' . esc_html__( '3. Content', 'theme2exsel-core' ) . '</h2><table class="form-table" role="presentation">';
	if ( ! class_exists( 'WooCommerce' ) ) {
		theme2exsel_core_render_field( 'install_woo', array( 'key' => 'install_woo', 'label' => __( 'Install and activate WooCommerce', 'theme2exsel-core' ), 'type' => 'bool', 'help' => __( 'Downloads WooCommerce from wordpress.org. The store needs it.', 'theme2exsel-core' ) ), 1 );
	}
	theme2exsel_core_render_field(
		'content',
		array(
			'key'     => 'content',
			'label'   => __( 'Start with', 'theme2exsel-core' ),
			'type'    => 'select',
			'choices' => array(
				'demo'  => __( 'Demo products (24 products in 6 departments; remove them later in one click)', 'theme2exsel-core' ),
				'empty' => __( 'An empty store (pages and menus only)', 'theme2exsel-core' ),
			),
		),
		get_option( 't2xc_demo_imported' ) ? 'empty' : 'demo'
	);
	echo '</table>';
	echo '<p>' . esc_html__( 'Setup also sets permalinks, creates the shop, legal and contact pages (from neutral templates you should have reviewed), builds the menus and sets the theme options. Running it again only fills in what is missing.', 'theme2exsel-core' ) . '</p>';
	submit_button( __( 'Set up my store', 'theme2exsel-core' ) );
	if ( get_option( 't2xc_demo_imported' ) ) {
		echo '<p><button type="submit" class="button button-link-delete" name="t2xc_remove_demo" value="1" onclick="return confirm(\'' . esc_js( __( 'Delete every demo product, department and image?', 'theme2exsel-core' ) ) . '\');">' . esc_html__( 'Remove demo content', 'theme2exsel-core' ) . '</button></p>';
	}
	echo '</form></div>';
}

/* ------------------------------------------------------------------------------------------------
 * WP-CLI
 * --------------------------------------------------------------------------------------------- */

if ( defined( 'WP_CLI' ) && WP_CLI && class_exists( 'WP_CLI' ) ) {
	/**
	 * Set up a theme2exsel store.
	 */
	class Theme2exsel_Core_CLI {

		/**
		 * Run the store setup non-interactively.
		 *
		 * ## OPTIONS
		 *
		 * [--config=<file>]
		 * : JSON file with identity, pricing, store, modules, theme sections (see the documentation).
		 *
		 * [--demo]
		 * : Import the demo departments and products.
		 *
		 * [--[no-]install-woo]
		 * : Download and activate WooCommerce when it is missing (default). Use --no-install-woo to skip.
		 *
		 * ## EXAMPLES
		 *
		 *     wp theme2exsel setup --config=site.json --demo
		 *
		 * @param array $args       Positional args.
		 * @param array $assoc_args Flags.
		 */
		public function setup( $args, $assoc_args ) {
			$cfg = array();
			if ( ! empty( $assoc_args['config'] ) ) {
				$file = (string) $assoc_args['config'];
				if ( ! is_readable( $file ) ) {
					WP_CLI::error( 'Config file not readable: ' . $file );
				}
				$cfg = json_decode( (string) file_get_contents( $file ), true ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents -- local CLI file.
				if ( ! is_array( $cfg ) ) {
					WP_CLI::error( 'Config file is not valid JSON: ' . $file );
				}
			}
			if ( \WP_CLI\Utils\get_flag_value( $assoc_args, 'demo', false ) ) {
				$cfg['demo'] = true;
			}
			if ( false === \WP_CLI\Utils\get_flag_value( $assoc_args, 'install-woo', true ) ) {
				$cfg['install_woo'] = false;
			}
			$start = microtime( true );
			$bad   = 0;
			foreach ( theme2exsel_core_setup_run( $cfg ) as $row ) {
				if ( 'error' === $row[0] ) {
					++$bad;
					WP_CLI::warning( $row[1] );
				} else {
					WP_CLI::log( '[' . $row[0] . '] ' . $row[1] );
				}
			}
			$secs = round( microtime( true ) - $start, 1 );
			if ( $bad ) {
				WP_CLI::error( sprintf( 'Setup finished with %d error(s) in %ss.', $bad, $secs ) );
			}
			WP_CLI::success( sprintf( 'Store set up in %ss.', $secs ) );
		}

		/**
		 * Delete the demo products, departments and images.
		 *
		 * @subcommand remove-demo
		 */
		public function remove_demo() {
			$row = theme2exsel_core_demo_remove();
			WP_CLI::success( $row[1] );
		}
	}
	WP_CLI::add_command( 'theme2exsel', 'Theme2exsel_Core_CLI' );
}
