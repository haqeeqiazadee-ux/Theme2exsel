<?php
/**
 * Theme setup: supports, menus, text domain, template routing and a small cache layer.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Is WooCommerce loaded? Every template degrades to a plain page without it.
 *
 * @return bool
 */
function theme2exsel_wc_active() {
	return class_exists( 'WooCommerce' ) && function_exists( 'WC' );
}

/**
 * Register theme supports, menus and the text domain.
 */
function theme2exsel_setup() {
	load_theme_textdomain( 'theme2exsel', THEME2EXSEL_DIR . '/languages' );

	add_theme_support( 'title-tag' );
	add_theme_support( 'post-thumbnails' );
	add_theme_support( 'custom-logo', array( 'height' => 42, 'width' => 220, 'flex-height' => true, 'flex-width' => true ) );
	add_theme_support( 'custom-header', array( 'width' => 1400, 'height' => 180, 'flex-width' => true, 'flex-height' => true, 'header-text' => false ) );
	add_theme_support( 'custom-background', array( 'default-color' => 'f3f5f6' ) );
	add_theme_support( 'automatic-feed-links' );
	add_theme_support( 'responsive-embeds' );
	add_theme_support( 'align-wide' );
	add_theme_support( 'wp-block-styles' );
	add_editor_style( 'assets/css/editor.css' );
	add_theme_support(
		'html5',
		array( 'search-form', 'comment-form', 'comment-list', 'gallery', 'caption', 'style', 'script', 'navigation-widgets' )
	);

	// WooCommerce: declared, with its gallery zoom / lightbox / slider left OFF - the theme ships
	// its own gallery and lightbox (no third-party scripts on the product page).
	add_theme_support(
		'woocommerce',
		array(
			'thumbnail_image_width' => 320,
			'single_image_width'    => 800,
			'product_grid'          => array(
				'default_rows'    => 12,
				'min_rows'        => 1,
				'default_columns' => 4,
				'min_columns'     => 1,
				'max_columns'     => 4,
			),
		)
	);
	remove_theme_support( 'wc-product-gallery-zoom' );
	remove_theme_support( 'wc-product-gallery-lightbox' );
	remove_theme_support( 'wc-product-gallery-slider' );

	register_nav_menus(
		array(
			'primary'  => __( 'Department strip (under the header belt)', 'theme2exsel' ),
			'footer-1' => __( 'Footer column 1', 'theme2exsel' ),
			'footer-2' => __( 'Footer column 2', 'theme2exsel' ),
			'footer-3' => __( 'Footer column 3', 'theme2exsel' ),
			'footer-4' => __( 'Footer column 4', 'theme2exsel' ),
		)
	);
}
add_action( 'after_setup_theme', 'theme2exsel_setup' );

/** Register optional editor styles and reusable content patterns. */
function theme2exsel_editor_blocks() {
	if ( ! function_exists( 'register_block_style' ) || ! function_exists( 'register_block_pattern' ) ) {
		return;
	}
	$theme2exsel_surface = 'background:#fff;border:1px solid #d5d9d9;border-radius:8px;padding:clamp(1rem,2vw,2rem)';
	register_block_style( 'core/group', array(
		'name' => 't2x-surface',
		'label' => __( 'At a glance', 'theme2exsel' ),
		// The older class name stays styled so content saved with it keeps its look.
		'inline_style' => '.wp-block-group.is-style-t2x-surface,.wp-block-group.is-style-exsel-surface{' . $theme2exsel_surface . '}',
	) );
	if ( function_exists( 'register_block_pattern_category' ) ) {
		register_block_pattern_category( 'theme2exsel', array( 'label' => __( 'theme2exsel', 'theme2exsel' ) ) );
	}
	$theme2exsel_shop = function_exists( 'wc_get_page_permalink' ) ? wc_get_page_permalink( 'shop' ) : home_url( '/' );
	register_block_pattern( 'theme2exsel/information-card', array(
		'title' => __( 'Product information', 'theme2exsel' ),
		'categories' => array( 'theme2exsel' ),
		'content' => '<!-- wp:group {"className":"is-style-t2x-surface"} --><div class="wp-block-group is-style-t2x-surface"><!-- wp:heading --><h2 class="wp-block-heading">' . esc_html__( 'Product information', 'theme2exsel' ) . '</h2><!-- /wp:heading --><!-- wp:paragraph --><p></p><!-- /wp:paragraph --></div><!-- /wp:group -->',
	) );
	register_block_pattern( 'theme2exsel/page-hero', array(
		'title' => __( 'Page hero', 'theme2exsel' ),
		'description' => __( 'An eyebrow line, a large heading, an introduction and two buttons.', 'theme2exsel' ),
		'categories' => array( 'theme2exsel' ),
		'content' => '<!-- wp:group {"className":"t2x-page__hero"} --><div class="wp-block-group t2x-page__hero">'
			. '<!-- wp:paragraph {"className":"t2x-page__eyebrow"} --><p class="t2x-page__eyebrow">' . esc_html__( 'About us', 'theme2exsel' ) . '</p><!-- /wp:paragraph -->'
			. '<!-- wp:heading {"level":1} --><h1 class="wp-block-heading">' . esc_html__( 'A short promise to your customers', 'theme2exsel' ) . '</h1><!-- /wp:heading -->'
			. '<!-- wp:paragraph --><p>' . esc_html__( 'Two or three sentences on what you sell, who you sell to and why they can rely on you.', 'theme2exsel' ) . '</p><!-- /wp:paragraph -->'
			. '<!-- wp:buttons {"className":"t2x-page__actions"} --><div class="wp-block-buttons t2x-page__actions">'
			. '<!-- wp:button {"className":"t2x-btn--primary"} --><div class="wp-block-button t2x-btn--primary"><a class="wp-block-button__link wp-element-button" href="' . esc_url( $theme2exsel_shop ) . '">' . esc_html__( 'Browse the catalogue', 'theme2exsel' ) . '</a></div><!-- /wp:button -->'
			. '<!-- wp:button {"className":"t2x-btn--secondary"} --><div class="wp-block-button t2x-btn--secondary"><a class="wp-block-button__link wp-element-button" href="' . esc_url( home_url( '/contact/' ) ) . '">' . esc_html__( 'Contact us', 'theme2exsel' ) . '</a></div><!-- /wp:button -->'
			. '</div><!-- /wp:buttons --></div><!-- /wp:group -->',
	) );
	$theme2exsel_step = static function ( $n, $title, $text ) {
		return '<!-- wp:group {"className":"t2x-page__card"} --><div class="wp-block-group t2x-page__card">'
			. '<!-- wp:paragraph {"className":"t2x-page__number"} --><p class="t2x-page__number">' . esc_html( $n ) . '</p><!-- /wp:paragraph -->'
			. '<!-- wp:heading --><h2 class="wp-block-heading">' . esc_html( $title ) . '</h2><!-- /wp:heading -->'
			. '<!-- wp:paragraph --><p>' . esc_html( $text ) . '</p><!-- /wp:paragraph --></div><!-- /wp:group -->';
	};
	register_block_pattern( 'theme2exsel/steps', array(
		'title' => __( 'Numbered steps', 'theme2exsel' ),
		'description' => __( 'Three numbered cards, for "how it works" pages.', 'theme2exsel' ),
		'categories' => array( 'theme2exsel' ),
		'content' => '<!-- wp:group {"className":"t2x-page__grid"} --><div class="wp-block-group t2x-page__grid">'
			. $theme2exsel_step( '01', __( 'Find the right product', 'theme2exsel' ), __( 'Search by department, brand or model.', 'theme2exsel' ) )
			. $theme2exsel_step( '02', __( 'Ask or order', 'theme2exsel' ), __( 'Buy online, or send us the items and quantities for a quote.', 'theme2exsel' ) )
			. $theme2exsel_step( '03', __( 'Delivered to you', 'theme2exsel' ), __( 'We confirm delivery and send tracking as soon as it ships.', 'theme2exsel' ) )
			. '</div><!-- /wp:group -->',
	) );
	register_block_pattern( 'theme2exsel/panel', array(
		'title' => __( 'Call-to-action panel', 'theme2exsel' ),
		'categories' => array( 'theme2exsel' ),
		'content' => '<!-- wp:group {"className":"t2x-page__panel"} --><div class="wp-block-group t2x-page__panel">'
			. '<!-- wp:heading --><h2 class="wp-block-heading">' . esc_html__( 'Talk to our team', 'theme2exsel' ) . '</h2><!-- /wp:heading -->'
			. '<!-- wp:paragraph --><p>' . esc_html__( 'Have a specific product or project in mind? Send us the details and a person will reply.', 'theme2exsel' ) . '</p><!-- /wp:paragraph -->'
			. '<!-- wp:buttons --><div class="wp-block-buttons"><!-- wp:button {"className":"t2x-btn--primary"} --><div class="wp-block-button t2x-btn--primary"><a class="wp-block-button__link wp-element-button" href="' . esc_url( home_url( '/contact/' ) ) . '">' . esc_html__( 'Contact us', 'theme2exsel' ) . '</a></div><!-- /wp:button --></div><!-- /wp:buttons -->'
			. '</div><!-- /wp:group -->',
	) );
}
add_action( 'init', 'theme2exsel_editor_blocks' );

/**
 * The companion plugin. Store features (setup wizard, demo, invoices, consent, enquiries, search and
 * structured data …) live in theme2exsel Core so they survive a change of theme. The packaged theme (the sale
 * build made by theme2exsel-suite's build/package_suite.py) carries the plugin zip in plugins/; this source tree
 * does not. The notice below offers a one-click install only when that zip is present, or activation when the
 * plugin is already installed, and stays silent otherwise. Nothing is installed without the administrator's click.
 *
 * @return string Absolute path of the bundled plugin zip, or '' when this build carries none.
 */
function theme2exsel_companion_zip() {
	$zip = THEME2EXSEL_DIR . '/plugins/theme2exsel-core.zip';
	return is_readable( $zip ) ? $zip : '';
}

/** Admin notice: install or activate the companion plugin. */
function theme2exsel_companion_notice() {
	if ( function_exists( 'theme2exsel_core_active' ) || ! current_user_can( 'install_plugins' ) ) {
		return;
	}
	if ( get_user_meta( get_current_user_id(), 'theme2exsel_companion_dismissed', true ) ) {
		return;
	}
	$installed = file_exists( WP_PLUGIN_DIR . '/theme2exsel-core/theme2exsel-core.php' );
	if ( ! $installed && '' === theme2exsel_companion_zip() ) {
		return;
	}
	$url  = wp_nonce_url( admin_url( 'admin-post.php?action=theme2exsel_companion' ), 'theme2exsel_companion' );
	$hide = wp_nonce_url( admin_url( 'admin-post.php?action=theme2exsel_companion&dismiss=1' ), 'theme2exsel_companion' );
	echo '<div class="notice notice-info"><p><strong>' . esc_html__( 'theme2exsel works best with its companion plugin, theme2exsel Core.', 'theme2exsel' ) . '</strong> '
		. esc_html__( 'It adds the setup wizard, demo content, invoices, cookie consent, trade enquiries and search features.', 'theme2exsel' ) . '</p><p>'
		. '<a class="button button-primary" href="' . esc_url( $url ) . '">' . esc_html( $installed ? __( 'Activate theme2exsel Core', 'theme2exsel' ) : __( 'Install and activate theme2exsel Core', 'theme2exsel' ) ) . '</a> '
		. '<a class="button-link" href="' . esc_url( $hide ) . '">' . esc_html__( 'Dismiss', 'theme2exsel' ) . '</a></p></div>';
}
add_action( 'admin_notices', 'theme2exsel_companion_notice' );

/** Install (from the bundled zip) and activate the companion plugin, or dismiss the notice. */
function theme2exsel_companion_action() {
	if ( ! current_user_can( 'install_plugins' ) || ! current_user_can( 'activate_plugins' ) ) {
		wp_die( esc_html__( 'You are not allowed to install plugins.', 'theme2exsel' ), 403 );
	}
	check_admin_referer( 'theme2exsel_companion' );
	if ( isset( $_GET['dismiss'] ) ) {
		update_user_meta( get_current_user_id(), 'theme2exsel_companion_dismissed', 1 );
		wp_safe_redirect( wp_get_referer() ? wp_get_referer() : admin_url() );
		exit;
	}
	require_once ABSPATH . 'wp-admin/includes/plugin.php';
	$file = 'theme2exsel-core/theme2exsel-core.php';
	if ( ! file_exists( WP_PLUGIN_DIR . '/' . $file ) ) {
		$zip = theme2exsel_companion_zip();
		if ( '' === $zip ) {
			wp_die( esc_html__( 'The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.', 'theme2exsel' ) );
		}
		require_once ABSPATH . 'wp-admin/includes/class-wp-upgrader.php';
		require_once ABSPATH . 'wp-admin/includes/file.php';
		$upgrader = new Plugin_Upgrader( new Automatic_Upgrader_Skin() );
		if ( true !== $upgrader->install( $zip ) ) {
			wp_die( esc_html__( 'The plugin could not be installed. Upload theme2exsel-core.zip from Plugins → Add New.', 'theme2exsel' ) );
		}
	}
	$result = activate_plugin( $file );
	if ( is_wp_error( $result ) ) {
		wp_die( esc_html( $result->get_error_message() ) );
	}
	wp_safe_redirect( admin_url( 'themes.php?page=theme2exsel-setup' ) );
	exit;
}
add_action( 'admin_post_theme2exsel_companion', 'theme2exsel_companion_action' );

/**
 * Page layouts offered in the editor's Template menu. There is no file per layout: page.php renders all of
 * them and reads the choice with theme2exsel_page_layout().
 *
 * @param array $templates file => name.
 * @return array
 */
function theme2exsel_page_templates( $templates ) {
	$templates['page-templates/template-legal.php']   = __( 'Legal page', 'theme2exsel' );
	$templates['page-templates/template-centred.php'] = __( 'Centred page', 'theme2exsel' );
	return $templates;
}
add_filter( 'theme_page_templates', 'theme2exsel_page_templates' );

/**
 * The layout the current page asked for: 'legal', 'centred' or 'default'.
 *
 * @return string
 */
function theme2exsel_page_layout() {
	$slug = (string) get_page_template_slug( get_queried_object_id() );
	if ( 'page-templates/template-legal.php' === $slug ) {
		return 'legal';
	}
	if ( 'page-templates/template-centred.php' === $slug ) {
		return 'centred';
	}
	return 'default';
}

/**
 * Give every h2 in a legal page an id and collect the contents list.
 *
 * @param string $html Rendered page content.
 * @return array [ html, [ [ id, label ], ... ] ]
 */
function theme2exsel_legal_contents( $html ) {
	$toc = array();
	$new = preg_replace_callback(
		'#<h2\b([^>]*)>(.*?)</h2>#si',
		static function ( $h ) use ( &$toc ) {
			if ( preg_match( '/\sid=["\']([^"\']+)["\']/i', $h[1], $found ) ) {
				$id    = $found[1];
				$attrs = $h[1];
			} else {
				$id    = 'section-' . ( count( $toc ) + 1 );
				$attrs = $h[1] . ' id="' . esc_attr( $id ) . '"';
			}
			$toc[] = array( $id, trim( wp_strip_all_tags( $h[2] ) ) );
			return '<h2' . $attrs . '>' . $h[2] . '</h2>';
		},
		(string) $html
	);
	return array( null === $new ? (string) $html : $new, $toc );
}

/** A buyer may add site-specific footer content without editing the theme. */
function theme2exsel_register_widget_area() {
	register_sidebar( array(
		'name' => __( 'Footer', 'theme2exsel' ),
		'id' => 'theme2exsel-footer-extras',
		'before_widget' => '<section id="%1$s" class="ft__widget %2$s">',
		'after_widget' => '</section>',
		'before_title' => '<h2 class="ft__widget-title">',
		'after_title' => '</h2>',
	) );
}
add_action( 'widgets_init', 'theme2exsel_register_widget_area' );

/**
 * Content width for embeds.
 */
function theme2exsel_content_width() {
	$GLOBALS['content_width'] = 1400;
}
add_action( 'after_setup_theme', 'theme2exsel_content_width', 0 );

/**
 * Forty-eight products per listing page (the prototype's page size).
 *
 * @return int
 */
function theme2exsel_per_page() {
	return 48;
}
add_filter( 'loop_shop_per_page', 'theme2exsel_per_page', 20 );

/**
 * A product search (?s=&post_type=product) is a product archive to WooCommerce, which would
 * load archive-product.php; the theme's search layout (search.php) renders it instead. The
 * commerce pages route to the theme's shells unless a different page template is assigned.
 *
 * @param string $template Template chosen so far.
 * @return string
 */
function theme2exsel_template_include( $template ) {
	if ( is_search() && ! is_admin() ) {
		$search = locate_template( 'search.php' );
		return $search ? $search : $template;
	}
	if ( ! theme2exsel_wc_active() || ! is_page() ) {
		return $template;
	}
	$assigned = get_page_template_slug();
	if ( $assigned && 'default' !== $assigned ) {
		return $template;
	}
	$map = array(
		'page-cart.php'     => function_exists( 'is_cart' ) && is_cart(),
		'page-checkout.php' => function_exists( 'is_checkout' ) && is_checkout(),
		'page-account.php'  => function_exists( 'is_account_page' ) && is_account_page(),
	);
	foreach ( $map as $file => $hit ) {
		if ( $hit ) {
			$found = locate_template( $file );
			return $found ? $found : $template;
		}
	}
	return $template;
}
add_filter( 'template_include', 'theme2exsel_template_include', 20 );

/**
 * Keep the checkout information page reachable while purchasing is closed.
 * WooCommerce normally redirects an empty checkout to the basket before the
 * theme can render its pricing guard and buying terms.
 *
 * @param bool $redirect Whether WooCommerce should redirect to the basket.
 * @return bool
 */
function theme2exsel_checkout_redirect_empty_cart( $redirect ) {
	return theme2exsel_cart_prices_ready() ? $redirect : false;
}
add_filter( 'woocommerce_checkout_redirect_empty_cart', 'theme2exsel_checkout_redirect_empty_cart' );

/**
 * WordPress marks sticky posts with a "sticky" class; the theme's phone quote bar is .sticky,
 * so the post class is renamed to is-sticky.
 *
 * @param string[] $classes Post classes.
 * @return string[]
 */
function theme2exsel_post_class( $classes ) {
	$i = array_search( 'sticky', $classes, true );
	if ( false !== $i ) {
		$classes[ $i ] = 'is-sticky';
	}
	return $classes;
}
add_filter( 'post_class', 'theme2exsel_post_class' );

/**
 * The theme styles WooCommerce's markup itself (assets/css/theme.css, the .ff-woo part);
 * WooCommerce's generic float-and-48% stylesheets are not loaded.
 */
add_filter( 'woocommerce_enqueue_styles', '__return_empty_array' );

/**
 * Cache namespace: bumped whenever products, categories or theme options change, so every
 * derived list (hero defaults, footer departments, facet counts) rebuilds on the next view.
 *
 * @return int
 */
function theme2exsel_cache_version() {
	return (int) get_option( 'theme2exsel_cache_ver', 1 );
}

/**
 * Invalidate every derived list.
 */
function theme2exsel_cache_bump() {
	update_option( 'theme2exsel_cache_ver', theme2exsel_cache_version() + 1, false );
}
add_action( 'save_post_product', 'theme2exsel_cache_bump' );
add_action( 'created_product_cat', 'theme2exsel_cache_bump' );
add_action( 'edited_product_cat', 'theme2exsel_cache_bump' );
add_action( 'delete_product_cat', 'theme2exsel_cache_bump' );
add_action( 'customize_save_after', 'theme2exsel_cache_bump' );
add_action( 'switch_theme', 'theme2exsel_cache_bump' );

/**
 * Get-or-build a derived value (transient, twelve hours, namespaced by the cache version).
 *
 * @param string   $key      Short key.
 * @param callable $callback Builder.
 * @return mixed
 */
function theme2exsel_cached( $key, $callback ) {
	// Product/category queries are filtered by Polylang. A cache built while viewing one
	// language must never be reused by another language's home, navigation or facets.
	$language = function_exists( 'pll_current_language' ) ? pll_current_language( 'locale' ) : '';
	$language = $language ? $language : ( function_exists( 'get_locale' ) ? get_locale() : 'en_GB' );
	$name     = 't2x_' . theme2exsel_cache_version() . '_' . md5( THEME2EXSEL_VERSION . '|' . $language . '|' . $key );
	$hit  = get_transient( $name );
	if ( false !== $hit ) {
		return $hit;
	}
	$value = call_user_func( $callback );
	set_transient( $name, $value, 12 * HOUR_IN_SECONDS );
	return $value;
}

/**
 * The page kind the chrome renders for: pdp, cart, checkout, account, home, category, search or page.
 *
 * @return string
 */
function theme2exsel_page_kind() {
	if ( theme2exsel_wc_active() ) {
		if ( is_product() ) {
			return 'pdp';
		}
		if ( is_cart() ) {
			return 'cart';
		}
		if ( is_checkout() ) {
			return 'checkout';
		}
		if ( is_account_page() ) {
			return 'account';
		}
	}
	if ( is_front_page() ) {
		return 'home';
	}
	if ( is_search() ) {
		return 'search';
	}
	if ( theme2exsel_wc_active() && ( is_shop() || is_product_taxonomy() ) ) {
		return 'category';
	}
	return 'page';
}

/**
 * Does this page show money? Every page once prices are on; the basket, checkout and account
 * only while cart / checkout prices display including tax (otherwise they fail closed).
 *
 * @return bool
 */
function theme2exsel_page_is_priced() {
	if ( theme2exsel_show_prices() ) {
		return true;
	}
	return in_array( theme2exsel_page_kind(), array( 'cart', 'checkout', 'account' ), true ) && theme2exsel_cart_prices_inclusive();
}
