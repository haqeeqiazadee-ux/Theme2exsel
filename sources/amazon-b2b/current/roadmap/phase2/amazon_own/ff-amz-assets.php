<?php
/**
 * ff-amz-assets.php — per-template dequeue of render-blocking assets.
 *
 * WP-N Wave 5. After the homepage image work took page weight 32.4 MB -> 1.12 MB,
 * LCP stopped being image-bound: the remaining cost is 36 scripts (383 KB) plus
 * 35 stylesheets (364 KB) = 71 render-blocking assets, against only 291 KB of
 * images. This dequeues the ones PROVEN unused on the storefront templates.
 *
 * EVIDENCE, not assumption. Every handle below was verified by stripping
 * <script>/<style>/<link> from the rendered HTML of home, category, PDP, cart and
 * my-account and counting the widget markup the plugin must emit if it is doing
 * anything:
 *
 *   elementskit-lite ............ 0 `ekit-*` elements on every page tested
 *   metform ..................... 0 `metform`/`mf-*` elements
 *   contact-form-7 .............. 0 `wpcf7` elements
 *   perfect-woocommerce-brands .. 0 `pwb-*` elements
 *   popup-builder-block ......... 0 `popup-builder`/`pbb-*` elements
 *   elementor ................... body CLASSES only (elementor-default,
 *                                 elementor-kit-21, elementor-page-193706) and
 *                                 ZERO `elementor-*` widget elements — the same
 *                                 orphaned-bundle finding WP-I recorded
 *   font-awesome ................ 0 `fa-*` classes on home, category and PDP
 *
 * SCOPE IS DELIBERATELY NARROW. This runs ONLY on the storefront browse/detail
 * templates. It never touches cart, checkout or my-account:
 *   - cart and checkout are protected transactional surfaces;
 *   - my-account genuinely DOES use Elementor (13 widget elements measured), so
 *     dequeuing there would break it.
 * Contact Form 7 is likewise only dequeued here, so a real contact page elsewhere
 * on the site keeps its form working.
 *
 * Rollback = delete this file (or its require line in functions.php); every
 * asset returns immediately.
 *
 * @package electro-child
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_amz_is_storefront_view' ) ) {
	/**
	 * True only on the browse/detail templates this optimisation covers.
	 * Fails CLOSED: anything unrecognised keeps every asset.
	 */
	function ff_amz_is_storefront_view() {
		if ( is_admin() ) { return false; }
		// Never on transactional or account surfaces.
		if ( function_exists( 'is_cart' ) && ( is_cart() || is_checkout() || is_account_page() ) ) {
			return false;
		}
		if ( is_front_page() || is_home() ) { return true; }
		if ( function_exists( 'is_shop' ) && ( is_shop() || is_product_taxonomy() || is_product() ) ) {
			return true;
		}
		if ( is_search() && 'product' === get_query_var( 'post_type' ) ) { return true; }
		return false;
	}
}

if ( ! function_exists( 'ff_amz_dequeue_unused_assets' ) ) {
	/** Handles proven to have zero corresponding markup on these templates. */
	function ff_amz_dequeue_unused_assets() {
		if ( ! ff_amz_is_storefront_view() ) { return; }

		$styles = array(
			// Elementor: orphaned bundle, zero widgets on the storefront.
			'elementor-frontend',
			'elementor-post-21',
			'elementor-post-193706',   // both of these also 404 on the clone (N-10)
			'elementor-gf-local-roboto',
			'elementor-gf-local-robotoslab',
			'widget-heading',
			'widget-video',
			'electro-elementor-style',
			// Font Awesome ships only for Elementor widgets; 0 `fa-*` classes here.
			'font-awesome-5-all',
			'font-awesome-4-shim',
			// ElementsKit / Metform: Elementor widget addons, nothing to render.
			'ekit-responsive',
			'ekit-widget-styles',
			'cute-alert',
			'text-editor-style',
			// Contact Form 7: no form on these templates.
			'contact-form-7',
			// Brand plugin: zero pwb-* markup.
			'pwb-styles-frontend',
			// Popup builder compatibility shim: zero popup markup.
			'gutenkit-third-party-editor-compatibility',
		);
		$scripts = array(
			/* NOTE: 'elementor-waypoints' was in this list and was REMOVED after the
			   content-invariant check caught the regression it caused:
			   `TypeError: Cannot set properties of undefined (setting 'Sticky')` on
			   home, category and PDP. Despite living under the elementor-* handle
			   prefix it is Electro's own jQuery Waypoints copy, and Electro's JS
			   calls Waypoint.Sticky. The markup probe that cleared every other
			   handle here searched for CSS classes — which can never prove a JS
			   LIBRARY is unused, because a library leaves no class footprint.
			   Any future JS dequeue must be validated by console errors, not markup. */
			'font-awesome-4-shim',
			'ekit-widget-scripts',
			'cute-alert',
			'contact-form-7',
			'swv',
			'pwb-functions-frontend',
		);

		foreach ( $styles as $h )  { wp_dequeue_style( $h );  wp_deregister_style( $h ); }
		foreach ( $scripts as $h ) { wp_dequeue_script( $h ); wp_deregister_script( $h ); }
	}
}
/* Priority 9999: after every plugin has enqueued, so nothing re-adds them. */
add_action( 'wp_enqueue_scripts', 'ff_amz_dequeue_unused_assets', 9999 );

/* =====================================================================
 * WP-R Finding A: marketing/tracking script handles.
 *
 * ff-amz-privacy.php removes `fca_pc_maybe_add_pixel` from `wp_head`. That
 * callback is where facebook-conversion-pixel BOTH prints its inline base
 * snippet AND calls wp_enqueue_script() for its two client bundles, so in
 * principle one remove_action() takes all of it. In practice that single
 * removal is not a sufficient control, for three measured reasons:
 *
 *   1. HOOK ORDER. `wp_enqueue_scripts` fires from inside `wp_head` at
 *      priority 1, and `fca_pc_maybe_add_pixel` is ALSO priority 1 (registered
 *      later, so it runs after). A dequeue registered only on
 *      `wp_enqueue_scripts` therefore runs BEFORE the plugin enqueues and can
 *      never see these handles. This is why the perf dequeue above -- correct
 *      for plugins that enqueue normally -- cannot close this hole.
 *   2. SECOND ENTRY POINT. The handles are registered separately on `init`
 *      (`fca_pc_register_scripts`), and eleven integration files call
 *      wp_localize_script() against `fca_pc_client_js`. Any one of those, or a
 *      plugin update that adds an `wp_enqueue_scripts` path, re-opens the leak
 *      behind the wp_head removal.
 *   3. PAYLOAD, NOT JUST TRANSPORT. The `-js-extra` block the plugin localises
 *      onto `fca_pc_client_js` carries `fcaPcOptions` (admin-ajax URL + nonce)
 *      into cached public HTML. Only deregistering the handle drops that data;
 *      dequeuing alone would not.
 *
 * Scope is DELIBERATELY WIDER than ff_amz_is_storefront_view(). The perf
 * dequeue above is a per-template optimisation and must stay narrow. This is a
 * privacy control, and it mirrors ff-amz-privacy.php's unconditional removal:
 * a marketing pixel is no more permissible on /cart/ than on the homepage, and
 * a scope mismatch between the two mechanisms would itself be the defect (the
 * inline snippet gone but the bundles still loading, or the reverse).
 * Removing a tracking bundle cannot break commerce -- nothing in the theme or
 * WooCommerce declares these handles as a dependency.
 *
 * Rollback = delete this block; the pixel returns on the next request.
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_marketing_script_handles' ) ) {
	/**
	 * Enqueued handles whose payload is third-party marketing/tracking.
	 *
	 * @return string[]
	 */
	function ff_amz_marketing_script_handles() {
		return array(
			// facebook-conversion-pixel -> pixel-cat.min.js (+ localized fcaPc* data)
			'fca_pc_client_js',
			// facebook-conversion-pixel -> video.js (video engagement events)
			'fca_pc_video_js',
		);
	}
}

if ( ! function_exists( 'ff_amz_dequeue_marketing_assets' ) ) {
	/**
	 * Drop marketing script handles and their localized data on every public
	 * response. Deregister (not just dequeue) so wp_localize_script() has
	 * nothing to attach to and WP_Dependencies::do_item() refuses the handle
	 * even if it already reached the print queue.
	 */
	function ff_amz_dequeue_marketing_assets() {
		if ( is_admin() ) { return; }
		foreach ( ff_amz_marketing_script_handles() as $handle ) {
			wp_dequeue_script( $handle );
			wp_deregister_script( $handle );
		}
	}
}

/*
 * Three registration points, each closing a different window. All are
 * idempotent, so running the same removal three times costs nothing:
 *   wp_enqueue_scripts @ 9999 -- anything enqueued on the normal frontend path;
 *   wp_head @ 2               -- immediately after fca_pc_maybe_add_pixel (1);
 *   wp_print_footer_scripts @ 1 -- final backstop before _wp_footer_scripts
 *                                  prints group-1 (footer) handles.
 */
add_action( 'wp_enqueue_scripts', 'ff_amz_dequeue_marketing_assets', 9999 );
add_action( 'wp_head', 'ff_amz_dequeue_marketing_assets', 2 );
add_action( 'wp_print_footer_scripts', 'ff_amz_dequeue_marketing_assets', 1 );
