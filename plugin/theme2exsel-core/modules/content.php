<?php
/**
 * Catalogue tools (`content`): 301 redirects, display-name overrides, clean-up of imported descriptions, the
 * show-password button and small store fixes.
 *
 * @package theme2exsel-core
 */

defined( 'ABSPATH' ) || exit;

if ( theme2exsel_core_enabled( 'content' ) && ! function_exists( 'theme2exsel_core_redirect_map' ) ) {

	/* ------------------------------------------------------------------------------------------
	 * 301 redirects (content.redirects: "old-path|new-url", one per line)
	 * --------------------------------------------------------------------------------------- */

	/**
	 * A path normalised for comparison: lower case, leading and trailing slash.
	 *
	 * @param string $path Path.
	 * @return string
	 */
	function theme2exsel_core_redirect_norm( $path ) {
		$path = '/' . ltrim( strtolower( trim( (string) $path ) ), '/' );
		return trailingslashit( $path );
	}

	/**
	 * The redirect map: old path => target (a path on this site or an absolute URL). Lines that do not parse are skipped.
	 *
	 * @return array<string,string>
	 */
	function theme2exsel_core_redirect_map() {
		static $map = null;
		if ( null !== $map ) {
			return $map;
		}
		$map = array();
		foreach ( theme2exsel_core_lines( 'content', 'redirects' ) as $line ) {
			$parts = array_map( 'trim', explode( '|', $line, 2 ) );
			if ( 2 !== count( $parts ) || '' === $parts[0] || '' === $parts[1] ) {
				continue;
			}
			$from = wp_parse_url( $parts[0], PHP_URL_PATH );
			$to   = $parts[1];
			if ( ! is_string( $from ) || '' === $from ) {
				continue;
			}
			if ( '/' !== $to[0] && ! preg_match( '#^https?://#i', $to ) ) {
				continue;
			}
			$map[ theme2exsel_core_redirect_norm( $from ) ] = $to;
		}
		return $map;
	}

	/**
	 * The path of a target when it is on this site, else null.
	 *
	 * @param string $target Target.
	 * @return string|null
	 */
	function theme2exsel_core_redirect_local_path( $target ) {
		if ( '/' === $target[0] && ( ! isset( $target[1] ) || '/' !== $target[1] ) ) {
			return (string) wp_parse_url( $target, PHP_URL_PATH );
		}
		$host = wp_parse_url( $target, PHP_URL_HOST );
		$home = wp_parse_url( home_url(), PHP_URL_HOST );
		return is_string( $host ) && is_string( $home ) && strtolower( $host ) === strtolower( $home ) ? (string) wp_parse_url( $target, PHP_URL_PATH ) : null;
	}

	/**
	 * Follow the chain from a path to its final target. Loop-safe: a chain that comes back to a path already seen,
	 * or a target that is the request path itself, yields no redirect.
	 *
	 * @param string $path Normalised request path.
	 * @return string '' when there is nothing to do.
	 */
	function theme2exsel_core_redirect_resolve( $path ) {
		$map    = theme2exsel_core_redirect_map();
		$seen   = array( $path => true );
		$target = '';
		$at     = $path;
		for ( $hop = 0; $hop < 10 && isset( $map[ $at ] ); $hop++ ) {
			$target = $map[ $at ];
			$local  = theme2exsel_core_redirect_local_path( $target );
			if ( null === $local ) {
				return $target; // Another site: the chain ends here.
			}
			$at = theme2exsel_core_redirect_norm( '' !== $local ? $local : '/' );
			if ( isset( $seen[ $at ] ) ) {
				return '';
			}
			$seen[ $at ] = true;
		}
		return isset( $map[ $at ] ) ? '' : $target; // Ten hops and still mapped: treat as a loop.
	}

	/** Send a mapped old path to its new home with a 301. The query string is kept. */
	function theme2exsel_core_redirect_run() {
		if ( ! theme2exsel_core_redirect_map() ) {
			return;
		}
		$uri  = isset( $_SERVER['REQUEST_URI'] ) ? (string) wp_unslash( $_SERVER['REQUEST_URI'] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- compared against the configured map only.
		$path = wp_parse_url( $uri, PHP_URL_PATH );
		if ( ! is_string( $path ) || '' === $path ) {
			return;
		}
		// A site installed in a sub-folder: compare the path below the home path.
		$home_path = (string) wp_parse_url( home_url( '/' ), PHP_URL_PATH );
		if ( '/' !== $home_path && 0 === stripos( $path, untrailingslashit( $home_path ) ) ) {
			$path = substr( $path, strlen( untrailingslashit( $home_path ) ) );
		}
		$target = theme2exsel_core_redirect_resolve( theme2exsel_core_redirect_norm( $path ) );
		if ( '' === $target ) {
			return;
		}
		$url   = '/' === $target[0] && ( ! isset( $target[1] ) || '/' !== $target[1] ) ? home_url( $target ) : $target;
		$query = wp_parse_url( $uri, PHP_URL_QUERY );
		if ( is_string( $query ) && '' !== $query && false === strpos( $url, '?' ) ) {
			$url .= '?' . $query;
		}
		$host = wp_parse_url( $url, PHP_URL_HOST );
		if ( is_string( $host ) ) {
			// The site owner configured this target: allow its host for this one redirect.
			add_filter(
				'allowed_redirect_hosts',
				static function ( $hosts ) use ( $host ) {
					$hosts[] = $host;
					return $hosts;
				}
			);
		}
		wp_safe_redirect( $url, 301, 'theme2exsel' );
		exit;
	}
	add_action( 'template_redirect', 'theme2exsel_core_redirect_run', 1 );

	/* ------------------------------------------------------------------------------------------
	 * Display names (product meta _t2xc_display_name)
	 * --------------------------------------------------------------------------------------- */

	/**
	 * True on a storefront request: not admin screens, REST, cron or WP-CLI, so catalogue syncs, exports and the
	 * admin keep the stored product name and never see or overwrite the display name.
	 *
	 * @return bool
	 */
	function theme2exsel_core_display_names_active() {
		if ( ( defined( 'WP_CLI' ) && WP_CLI ) || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || wp_doing_cron() ) {
			return false;
		}
		if ( ! is_admin() ) {
			return true; // Storefront pages and WooCommerce's wc-ajax endpoints (basket, checkout).
		}
		// admin-ajax.php: only a storefront visitor's call qualifies. Staff, and any call made from an admin screen
		// (product search, adding an order line), keep the stored name so no display name is written into order data.
		if ( ! wp_doing_ajax() || current_user_can( 'edit_products' ) || current_user_can( 'edit_shop_orders' ) ) {
			return false;
		}
		$referer = (string) wp_get_raw_referer();
		return '' === $referer || false === strpos( $referer, '/wp-admin/' );
	}

	/**
	 * The display name stored for a product id, or ''.
	 *
	 * @param int $product_id Product id.
	 * @return string
	 */
	function theme2exsel_core_display_name_for( $product_id ) {
		return trim( wp_strip_all_tags( (string) get_post_meta( (int) $product_id, '_t2xc_display_name', true ) ) );
	}

	/*
	 * Product name everywhere the storefront reads it: headings, listings, basket, checkout and the order lines created
	 * there. The theme's name gate (theme2exsel_product_title) reads get_name(), so a display name still passes
	 * through that gate before it is shown.
	 */
	add_filter(
		'woocommerce_product_get_name',
		static function ( $name, $product ) {
			if ( ! is_object( $product ) || ! theme2exsel_core_display_names_active() ) {
				return $name;
			}
			$clean = theme2exsel_core_display_name_for( $product->get_id() );
			return '' !== $clean ? $clean : $name;
		},
		10,
		2
	);

	/* Breadcrumbs, related links and anything else that reads a product's post title. Plain text, escaped by callers. */
	add_filter(
		'the_title',
		static function ( $title, $post_id = 0 ) {
			if ( ! $post_id || 'product' !== get_post_type( $post_id ) || ! theme2exsel_core_display_names_active() ) {
				return $title;
			}
			$clean = theme2exsel_core_display_name_for( $post_id );
			return '' !== $clean ? $clean : $title;
		},
		10,
		2
	);

	/*
	 * The page <title> and share titles under Yoast SEO: %%title%% is filled from the raw post title, so that one
	 * variable is replaced where Yoast builds it; a hand-written SEO title is never touched.
	 */
	add_filter(
		'wpseo_replacements',
		static function ( $replacements ) {
			if ( ! is_array( $replacements ) || ! array_key_exists( '%%title%%', $replacements ) || ! function_exists( 'is_product' ) || ! is_product() || ! theme2exsel_core_display_names_active() ) {
				return $replacements;
			}
			$clean = theme2exsel_core_display_name_for( get_queried_object_id() );
			if ( '' !== $clean ) {
				$replacements['%%title%%'] = $clean;
			}
			return $replacements;
		}
	);

	/** The "Display name" field on the product edit screen (General tab). */
	function theme2exsel_core_display_name_field() {
		if ( ! function_exists( 'woocommerce_wp_text_input' ) ) {
			return;
		}
		echo '<div class="options_group">';
		woocommerce_wp_text_input(
			array(
				'id'          => '_t2xc_display_name',
				'label'       => __( 'Display name', 'theme2exsel-core' ),
				'desc_tip'    => true,
				'description' => __( 'Shown to shoppers instead of the product name (headings, listings, basket, checkout and new orders). The admin, imports and the REST API keep the product name. Leave empty to show the product name.', 'theme2exsel-core' ),
				'custom_attributes' => array( 'maxlength' => 200 ),
			)
		);
		echo '</div>';
	}
	add_action( 'woocommerce_product_options_general_product_data', 'theme2exsel_core_display_name_field' );

	/**
	 * Save the field. WooCommerce has verified its product-data nonce before this hook; the capability is checked here.
	 *
	 * @param WC_Product $product Product.
	 */
	function theme2exsel_core_display_name_save( $product ) {
		if ( ! is_object( $product ) || ! isset( $_POST['_t2xc_display_name'] ) || ! current_user_can( 'edit_post', $product->get_id() ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Missing -- WooCommerce verified woocommerce_meta_nonce.
			return;
		}
		if ( ! isset( $_POST['woocommerce_meta_nonce'] ) || ! wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['woocommerce_meta_nonce'] ) ), 'woocommerce_save_data' ) ) {
			return;
		}
		$name = mb_substr( trim( sanitize_text_field( wp_unslash( $_POST['_t2xc_display_name'] ) ) ), 0, 200 );
		if ( '' === $name ) {
			$product->delete_meta_data( '_t2xc_display_name' );
		} else {
			$product->update_meta_data( '_t2xc_display_name', $name );
		}
	}
	add_action( 'woocommerce_admin_process_product_object', 'theme2exsel_core_display_name_save' );

	/* ------------------------------------------------------------------------------------------
	 * Description clean-up (content.clean_patterns: one regular expression per line, none by default)
	 * --------------------------------------------------------------------------------------- */

	/**
	 * The configured patterns that compile. An invalid line is skipped, never run.
	 *
	 * @return string[]
	 */
	function theme2exsel_core_clean_patterns() {
		static $patterns = null;
		if ( null !== $patterns ) {
			return $patterns;
		}
		$patterns = array();
		foreach ( theme2exsel_core_lines( 'content', 'clean_patterns' ) as $line ) {
			if ( false !== @preg_match( $line, '' ) ) { // phpcs:ignore WordPress.PHP.NoSilencedErrors.Discouraged -- testing whether a site-owner pattern compiles.
				$patterns[] = $line;
			}
		}
		return $patterns;
	}

	/**
	 * Remove the configured patterns from a product description as it is shown. Storefront only: the admin, REST and
	 * exports see the stored text. If a pattern fails at run time (backtrack limit), the description stays as stored.
	 *
	 * @param string $content Content.
	 * @return string
	 */
	function theme2exsel_core_clean_description( $content ) {
		if ( is_admin() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || 'product' !== get_post_type() ) {
			return $content;
		}
		$patterns = theme2exsel_core_clean_patterns();
		if ( ! $patterns ) {
			return $content;
		}
		$clean = preg_replace( $patterns, '', (string) $content );
		return null === $clean ? $content : trim( $clean );
	}
	add_filter( 'the_content', 'theme2exsel_core_clean_description', 5 );

	/* ------------------------------------------------------------------------------------------
	 * Store fixes
	 * --------------------------------------------------------------------------------------- */

	/*
	 * A blank display name shows as "Hello," and "Signed in as ." across the account pages. Fall back to the
	 * customer's name, then the login, which is WordPress's own default.
	 */
	add_filter(
		'wp_pre_insert_user_data',
		static function ( $data, $update, $user_id, $userdata = array() ) {
			if ( ! is_array( $data ) || '' !== trim( (string) ( $data['display_name'] ?? '' ) ) ) {
				return $data;
			}
			$first = (string) ( $userdata['first_name'] ?? '' );
			$last  = (string) ( $userdata['last_name'] ?? '' );
			if ( $user_id ) {
				$first = '' !== trim( $first ) ? $first : (string) get_user_meta( $user_id, 'first_name', true );
				$last  = '' !== trim( $last ) ? $last : (string) get_user_meta( $user_id, 'last_name', true );
			}
			$name                 = trim( $first . ' ' . $last );
			$data['display_name'] = '' !== $name ? $name : (string) ( $userdata['user_login'] ?? $data['user_login'] ?? '' );
			return $data;
		},
		10,
		4
	);

	/* The show-password button styles apply only while content.password_eye is on. */
	add_filter(
		'body_class',
		static function ( $classes ) {
			if ( theme2exsel_core_get( 'content', 'password_eye', true ) ) {
				$classes[] = 't2xc-eye';
			}
			return $classes;
		}
	);

	/**
	 * Front styles: the account page grid fix and the show-password eye (WooCommerce adds the button; the theme does
	 * not load WooCommerce's stylesheet, so it showed as an empty grey bar under the field).
	 */
	function theme2exsel_core_content_assets() {
		wp_enqueue_style( 't2xc-content', THEME2EXSEL_CORE_URL . 'assets/content.css', array(), THEME2EXSEL_CORE_VERSION );
	}
	add_action( 'wp_enqueue_scripts', 'theme2exsel_core_content_assets' );
}
