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

/** Register optional editor styles and a reusable content pattern. */
function theme2exsel_editor_blocks() {
	if ( ! function_exists( 'register_block_style' ) || ! function_exists( 'register_block_pattern' ) ) {
		return;
	}
	register_block_style( 'core/group', array(
		'name' => 'exsel-surface',
		'label' => __( 'At a glance', 'theme2exsel' ),
		'inline_style' => '.wp-block-group.is-style-exsel-surface{background:#fff;border:1px solid #d5d9d9;border-radius:8px;padding:clamp(1rem,2vw,2rem)}',
	) );
	register_block_pattern( 'theme2exsel/information-card', array(
		'title' => __( 'Product information', 'theme2exsel' ),
		'content' => '<!-- wp:group {"className":"is-style-exsel-surface"} --><div class="wp-block-group is-style-exsel-surface"><!-- wp:heading --><h2 class="wp-block-heading">' . esc_html__( 'Product information', 'theme2exsel' ) . '</h2><!-- /wp:heading --><!-- wp:paragraph --><p></p><!-- /wp:paragraph --></div><!-- /wp:group -->',
	) );
}
add_action( 'init', 'theme2exsel_editor_blocks' );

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
