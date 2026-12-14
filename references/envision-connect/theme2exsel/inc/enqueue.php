<?php
/**
 * Assets: one stylesheet, one deferred script, the critical CSS slice inline, and the
 * page data the script reads (a JSON island, never an inline executable script).
 *
 * Every src is a file inside this theme. No CDN fonts, no analytics, no third-party scripts.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Minified asset when present (the packager writes both), readable one otherwise.
 *
 * @param string $rel  Path under the theme, e.g. assets/css/theme.css.
 * @return string Path relative to the theme.
 */
function theme2exsel_asset( $rel ) {
	$min = preg_replace( '/\.(css|js)$/', '.min.$1', $rel );
	if ( ! ( defined( 'SCRIPT_DEBUG' ) && SCRIPT_DEBUG ) && file_exists( THEME2EXSEL_DIR . '/' . $min ) ) {
		return $min;
	}
	return $rel;
}

/**
 * Enqueue the theme stylesheet and script.
 */
function theme2exsel_enqueue() {
	$asset_version = THEME2EXSEL_VERSION . '.' . theme2exsel_cache_version();
	$style_asset   = theme2exsel_asset( 'assets/css/theme.css' );
	$style_mtime   = filemtime( THEME2EXSEL_DIR . '/' . $style_asset );
	$style_version = $asset_version . '.' . ( $style_mtime ? $style_mtime : 0 );
	wp_enqueue_style( 'theme2exsel', THEME2EXSEL_URI . '/' . $style_asset, array(), $style_version );
	wp_enqueue_script(
		'theme2exsel',
		THEME2EXSEL_URI . '/' . theme2exsel_asset( 'assets/js/theme.js' ),
		array(),
		$asset_version,
		array(
			'in_footer' => true,
			'strategy'  => 'defer',
		)
	);
	if ( is_singular() && comments_open() && get_option( 'thread_comments' ) ) {
		wp_enqueue_script( 'comment-reply' );
	}
}
add_action( 'wp_enqueue_scripts', 'theme2exsel_enqueue' );

/**
 * Preload the display face the header wordmark uses (a theme file, same origin).
 */
function theme2exsel_preload_font() {
	printf(
		'<link rel="preload" href="%s" as="font" type="font/woff2" crossorigin>' . "\n",
		esc_url( THEME2EXSEL_URI . '/assets/fonts/mulish-800.woff2' )
	);
}
add_action( 'wp_head', 'theme2exsel_preload_font', 2 );

/**
 * Critical CSS (tokens + base + header), inline in the head so the belt paints before the
 * full stylesheet arrives. The packager writes assets/css/critical.min.css.
 */
function theme2exsel_critical_css() {
	$file = THEME2EXSEL_DIR . '/assets/css/critical.min.css';
	if ( ! is_readable( $file ) ) {
		return;
	}
	$css = (string) file_get_contents( $file ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents -- a local theme file.
	$css = str_replace( '__T2X_FONTS__', THEME2EXSEL_URI . '/assets/fonts', $css );
	echo '<style id="theme2exsel-critical">' . wp_strip_all_tags( $css ) . '</style>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- our own stylesheet, tags stripped.
}
add_action( 'wp_head', 'theme2exsel_critical_css', 1 );

/**
 * The data the theme script reads: copy (translatable), the helper's intents, the enquiry
 * mailbox, the Store API cart route (same origin, only when WooCommerce is active).
 *
 * @return array
 */
function theme2exsel_script_data() {
	$store = '';
	if ( theme2exsel_wc_active() && theme2exsel_show_prices() ) {
		$store = esc_url_raw( rest_url( 'wc/store/v1/cart' ) );
	}
	return array(
		'email'   => theme2exsel_enquiry_email(),
		'contact' => theme2exsel_contact_page_url(),
		'site'    => home_url( '/' ),
		'search'  => add_query_arg( array( 'post_type' => 'product' ), home_url( '/' ) ),
		'store'   => $store,
		'storeNonce' => '' !== $store && is_user_logged_in() ? wp_create_nonce( 'wp_rest' ) : '',
		'kind'    => theme2exsel_page_kind(),
		'perPage' => theme2exsel_per_page(),
		'copy'    => theme2exsel_has_human_route() ? theme2exsel_assist_copy() : array(),    // no helper without a human route
		'intents' => theme2exsel_assist_intents_public(),
		'i18n'    => array(
			'added'       => __( 'Added to your quote list', 'theme2exsel' ),
			'addedQty'    => __( 'Added %d to your quote list.', 'theme2exsel' ),
			'maxLine'     => __( 'Your quote list already holds %d of this item; the maximum per line is 999.', 'theme2exsel' ),
			'qtyRule'     => __( 'Quantity must be a whole number from 1 to 999.', 'theme2exsel' ),
			'blocked'     => __( 'Could not save in this browser (storage blocked). Use "Ask a question" instead.', 'theme2exsel' ),
			'removed'     => __( 'Removed %s.', 'theme2exsel' ),
			'left'        => __( '%d items left.', 'theme2exsel' ),
			'qtySet'      => __( 'Quantity for %1$s set to %2$d.', 'theme2exsel' ),
			'remove'      => __( 'Remove', 'theme2exsel' ),
			'qtyFor'      => __( 'Quantity for %s', 'theme2exsel' ),
			'subject'     => __( 'Quote request (%d items)', 'theme2exsel' ),
			'bodyTail'    => __( 'Please quote trade pricing, availability and lead time.', 'theme2exsel' ),
			'bodyFields'  => __( "Company:\nContact name:\nDelivery postcode:\nVAT number:\nNeeded by:", 'theme2exsel' ),
			'loading'     => __( 'Loading page %1$d of %2$d...', 'theme2exsel' ),
			'showing'     => __( 'Showing page %1$d of %2$d.', 'theme2exsel' ),
			'loadFail'    => __( 'Could not load the next page. Use the button or the page links below.', 'theme2exsel' ),
			'end'         => __( 'You have reached the end of the list.', 'theme2exsel' ),
			'filtered'    => __( '%1$d of %2$d loaded results match your filters.', 'theme2exsel' ),
			'specMatch'   => __( '%1$d of %2$d rows match', 'theme2exsel' ),
			'qaAnswered'  => __( '%d answers on this page', 'theme2exsel' ),
			'copied'      => __( 'Reference copied.', 'theme2exsel' ),
			'copyManual'  => __( 'Reference selected - press Ctrl+C (Cmd+C on a Mac) to copy it.', 'theme2exsel' ),
			// the "send us the question" promises only while a human route exists (T2X-016)
			'qaNear'      => theme2exsel_has_human_route() ? __( 'Nothing on this page answers that. The closest facts we hold are below - send us the question and we will answer it.', 'theme2exsel' ) : __( 'Nothing on this page answers that. The closest facts we hold are below.', 'theme2exsel' ),
			'qaNone'      => theme2exsel_has_human_route() ? __( 'Nothing on this page answers that - send it to us below and we will.', 'theme2exsel' ) : __( 'Nothing on this page answers that.', 'theme2exsel' ),
			'pause'       => __( 'Pause slideshow', 'theme2exsel' ),
			'play'        => __( 'Play slideshow', 'theme2exsel' ),
			'continueQL'  => __( 'Continue with your quote list', 'theme2exsel' ),
			'openQL'      => __( 'Open your quote list (%d)', 'theme2exsel' ),
			'qty'         => __( 'Qty %d', 'theme2exsel' ),
			'refineMatch' => __( '%1$d of %2$d loaded results contain those words. Press Refine to search the whole catalogue.', 'theme2exsel' ),
		),
	);
}

/**
 * Print the JSON island the script reads.
 */
function theme2exsel_print_script_data() {
	$json = wp_json_encode( theme2exsel_script_data(), JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_UNESCAPED_UNICODE );
	echo '<script type="application/json" id="t2x-data">' . $json . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_json_encode with JSON_HEX_TAG.
}
add_action( 'wp_footer', 'theme2exsel_print_script_data', 5 );
