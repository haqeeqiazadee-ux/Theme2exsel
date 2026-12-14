<?php
/**
 * Plugin Name: Envision Connect - Merchant Center feed endpoint (R44)
 * Description: Founder ruling 3 Dec 2026: ads and the website always show the same price, nothing downstream keeps its own copy. This is the
 *              Google Merchant Center feed, generated at request time from the live catalogue. A row is built from the product's own
 *              JSON-LD node (theme2exsel_ld_product, then envision_seo_product_node_for: the exact functions the product page's JSON-LD
 *              uses), so its price (lot total incl. VAT; MOQ > 1 = a merchant multipack, MOQ 1 = the unit), identifier, availability
 *              and link are the page's, by construction. A product whose node carries no clean incl-VAT price is left out and counted.
 *
 *              /feeds/merchant-uk.tsv            the priced, published, advertisable set
 *              /feeds/merchant-uk.tsv?set=canary the 5 agreed canary rows (R39)
 *
 *              Read-only and public data only (no cost, margin, supplier, stock depth). Nothing from the request reaches a query: the only
 *              parameter read is the word "canary". Short cache (5 min) keyed to an epoch that is bumped whenever the page cache is purged
 *              or a price, stock or minimum-order meta changes. Rate limited per (hashed) address. Never linked from the site and sent with
 *              noindex. An empty or failed build answers 503 and never an empty feed (an empty feed would delist everything).
 *              Shipping and handling columns stay out until the founder gives the handling days (R41).
 *              Removing this file removes the endpoint.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_FEED_PATH        = '/feeds/merchant-uk.tsv';
const ENVISION_FEED_TTL         = 300;
const ENVISION_FEED_RATE_MAX    = 30;
const ENVISION_FEED_RATE_WINDOW = 600;
const ENVISION_FEED_MAX_ROWS    = 3000;
/** The five canary rows agreed in R39 (item ids = live SKUs). */
const ENVISION_FEED_CANARY      = array( '910-007119', 'SDDDC3-128G-G46', 'SIP-T58W Pro', 'BX1600MI-GR', '006R04384' );
/** Listings held out of every ad surface until their owners clear them: 66909 (Canon 057H) and 113546 (no DHL rate). */
const ENVISION_FEED_HOLDS       = array( 66909, 113546 );
/** Product meta the hourly pricing job sets ('1') while a lot re-prices hourly and clears when it stops: marked lots stay out of the feed (R47 A; Google fetches a feed once a day, so an hourly price cannot be matched). */
const ENVISION_FEED_HOURLY_META = 'envision_hourly_priced';
const ENVISION_FEED_COLUMNS     = array( 'id', 'title', 'description', 'link', 'image_link', 'price', 'availability', 'brand', 'gtin', 'mpn', 'identifier_exists', 'condition', 'multipack' );

/** Is this request for the feed? Path only; the query string never matters here. */
function envision_feed_is_request() {
	$uri  = isset( $_SERVER['REQUEST_URI'] ) ? (string) $_SERVER['REQUEST_URI'] : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- compared to a constant below.
	$path = (string) strtok( $uri, '?' );
	return ENVISION_FEED_PATH === $path;
}

/** The set asked for: 'canary' only when the parameter is exactly that word, else 'all'. Nothing else is read. */
function envision_feed_requested_set() {
	return ( isset( $_GET['set'] ) && is_string( $_GET['set'] ) && 'canary' === $_GET['set'] ) ? 'canary' : 'all'; // phpcs:ignore WordPress.Security.NonceVerification, WordPress.Security.ValidatedSanitizedInput -- read-only public feed; one literal compared.
}

/** One cell: plain text, no tab or line break, bounded. */
function envision_feed_cell( $value, $limit = 0 ) {
	$text = html_entity_decode( wp_strip_all_tags( (string) $value ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
	$text = trim( preg_replace( '/[\x00-\x1F\x7F\s]+/u', ' ', $text ) );
	if ( $limit > 0 && mb_strlen( $text ) > $limit ) {
		$text = rtrim( mb_substr( $text, 0, $limit - 1 ) ) . '…';
	}
	if ( '' !== $text && false !== strpos( '=+-@', $text[0] ) ) {
		$text = ' ' . $text; // a cell is never read as a spreadsheet formula (Google trims the space).
	}
	return $text;
}

/** The GTIN the page's JSON-LD node carries, '' when it carries none (a GTIN-cleared page has none). */
function envision_feed_node_gtin( array $node ) {
	foreach ( array( 'gtin14', 'gtin13', 'gtin12', 'gtin8', 'gtin' ) as $k ) {
		if ( isset( $node[ $k ] ) && is_scalar( $node[ $k ] ) && preg_match( '/^\d{8,14}$/', (string) $node[ $k ] ) ) {
			return (string) $node[ $k ];
		}
	}
	return '';
}

/**
 * The page's Product node for this product: the theme's node (full, as the product page prints it) through the SEO plugin's product and
 * quote-only steps, the two the page runs. Same price code path, nothing recomputed here.
 */
function envision_feed_node( $product ) {
	if ( ! function_exists( 'theme2exsel_ld_product' ) || ! function_exists( 'envision_seo_product_node_for' ) || ! function_exists( 'envision_seo_quote_only_node' ) ) {
		return array();
	}
	$node = theme2exsel_ld_product( $product, true );
	if ( ! is_array( $node ) ) {
		return array();
	}
	$node = envision_seo_product_node_for( $node, $product );
	return envision_seo_quote_only_node( $node );
}

/**
 * One feed row for a product, or the reason it is left out.
 *
 * @return array { row: array|null, skip: string }
 */
function envision_feed_row( $product ) {
	$none = static function ( $why ) {
		return array( 'row' => null, 'skip' => $why );
	};
	if ( ! $product instanceof WC_Product ) {
		return $none( 'not_a_product' );
	}
	$id = (int) $product->get_id();
	if ( in_array( $id, ENVISION_FEED_HOLDS, true ) ) {
		return $none( 'hold' );
	}
	if ( 'publish' !== get_post_status( $id ) || '' !== (string) get_post_field( 'post_password', $id ) || 'hidden' === $product->get_catalog_visibility() || ! $product->is_type( 'simple' ) ) {
		return $none( 'not_advertisable' );
	}
	if ( 'yes' === (string) get_post_meta( $id, 'envision_enquiry_only', true ) ) {
		return $none( 'enquiry_only' );
	}
	if ( in_array( strtolower( trim( (string) get_post_meta( $id, ENVISION_FEED_HOURLY_META, true ) ) ), array( '1', 'yes', 'true' ), true ) ) {
		return $none( 'hourly_priced' ); // re-prices hourly: the feed cannot keep up with it, the product page stays the price surface.
	}
	$node = envision_feed_node( $product );
	if ( 'Product' !== ( $node['@type'] ?? '' ) ) {
		return $none( 'no_product_node' ); // quote-only pages are typed Thing: no price, no row.
	}
	$offer = ( isset( $node['offers'] ) && is_array( $node['offers'] ) ) ? $node['offers'] : array();
	$spec  = ( isset( $offer['priceSpecification'] ) && is_array( $offer['priceSpecification'] ) ) ? $offer['priceSpecification'] : array();
	$price = isset( $offer['price'] ) ? (string) $offer['price'] : '';
	if ( ! preg_match( '/^\d+\.\d{2}$/', $price ) || (float) $price <= 0 || 'GBP' !== ( $offer['priceCurrency'] ?? '' ) || true !== ( $spec['valueAddedTaxIncluded'] ?? null ) || (string) ( $spec['price'] ?? '' ) !== $price ) {
		return $none( 'no_incl_vat_price' );
	}
	$moq = function_exists( 'envision_seo_product_moq' ) ? (int) envision_seo_product_moq( $product ) : 1;
	$moq = max( 1, $moq );
	if ( $moq > 1 && (int) ( $spec['referenceQuantity']['value'] ?? 0 ) !== $moq ) {
		return $none( 'lot_price_unavailable' ); // the page carries a unit price here, which Google would read as the price of one.
	}
	$moq_suffix = $moq > 1 ? ' (' . $moq . '-pack)' : '';
	$name  = envision_feed_cell( $node['name'] ?? '', 150 - strlen( $moq_suffix ) );
	$link  = (string) ( $node['url'] ?? '' );
	$image = is_string( $node['image'] ?? null ) ? (string) $node['image'] : '';
	if ( '' === $name || '' === $link || '' === $image ) {
		return $none( 'incomplete' );
	}
	$sku   = trim( (string) $product->get_sku() );
	if ( '' === $sku ) {
		return $none( 'no_sku' ); // the item id is the part number; the internal post id is never published.
	}
	$brand = envision_feed_cell( is_array( $node['brand'] ?? null ) ? ( $node['brand']['name'] ?? '' ) : '', 70 );
	$gtin  = envision_feed_node_gtin( $node );
	$mpn   = envision_feed_cell( $node['mpn'] ?? '', 70 );
	$in    = 'https://schema.org/InStock' === ( $offer['availability'] ?? '' );
	if ( $in && $product->managing_stock() && null !== $product->get_stock_quantity() && (int) $product->get_stock_quantity() < $moq ) {
		$in = false; // fewer units than the minimum lot: not purchasable as listed.
	}
	$lot_note = $moq > 1 ? ' Sold in lots of ' . $moq . ' units; the price is for the whole lot of ' . $moq . ', including VAT.' : '';
	$desc     = envision_feed_cell( $node['description'] ?? $name, 4990 - strlen( $lot_note ) ) . $lot_note;
	$name    .= $moq_suffix;
	return array(
		'row'  => array(
			'id'                => envision_feed_cell( $sku, 50 ),
			'title'             => $name,
			'description'       => $desc,
			'link'              => $link,
			'image_link'        => $image,
			'price'             => $price . ' GBP',
			'availability'      => $in ? 'in_stock' : 'out_of_stock',
			'brand'             => $brand,
			'gtin'              => $gtin,
			'mpn'               => $mpn,
			'identifier_exists' => ( '' !== $gtin || ( '' !== $brand && '' !== $mpn ) ) ? 'yes' : 'no',
			'condition'         => 'new',
			'multipack'         => $moq > 1 ? (string) $moq : '',
		),
		'skip' => '',
	);
}

/** Candidate product ids. Fixed query, no request input: published products with a positive WooCommerce price (the figure the page prices from). */
function envision_feed_candidate_ids( $set ) {
	if ( 'canary' === $set ) {
		$ids = array();
		foreach ( ENVISION_FEED_CANARY as $sku ) {
			$pid = function_exists( 'wc_get_product_id_by_sku' ) ? (int) wc_get_product_id_by_sku( $sku ) : 0;
			if ( $pid > 0 ) {
				$ids[] = $pid;
			}
		}
		return $ids;
	}
	$q = new WP_Query(
		array(
			'post_type'              => 'product',
			'post_status'            => 'publish',
			'fields'                 => 'ids',
			'posts_per_page'         => ENVISION_FEED_MAX_ROWS + 1, // one over the cap, so truncation is detected
			'orderby'                => 'ID',
			'order'                  => 'ASC',
			'no_found_rows'          => true,
			'update_post_term_cache' => false,
			'meta_query'             => array( array( 'key' => '_price', 'value' => 0, 'compare' => '>', 'type' => 'DECIMAL(12,2)' ) ), // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query -- ~350 priced rows of ~8.7k.
		)
	);
	$ids = array_map( 'intval', (array) $q->posts );
	return count( $ids ) > ENVISION_FEED_MAX_ROWS ? false : $ids; // false = more qualifying products than the cap: fail closed, never a silently cut feed.
}

/**
 * Build the feed.
 *
 * @return array { rows: array[], skipped: array<string,int> }
 */
function envision_feed_build( $set ) {
	$rows    = array();
	$skipped = array();
	$ids = envision_feed_candidate_ids( $set );
	if ( false === $ids ) {
		return array( 'rows' => array(), 'skipped' => array( 'over_cap' => 1 ), 'complete' => false );
	}
	foreach ( $ids as $pid ) {
		$r = envision_feed_row( wc_get_product( $pid ) );
		if ( $r['row'] ) {
			$rows[ $r['row']['id'] ] = $r['row'];
		} else {
			$skipped[ $r['skip'] ] = ( $skipped[ $r['skip'] ] ?? 0 ) + 1;
		}
	}
	// The canary is five rows or nothing: a missing, held or unpriced canary item fails the request instead of serving four rows.
	$complete = 'canary' !== $set || count( $rows ) === count( ENVISION_FEED_CANARY );
	return array( 'rows' => array_values( $rows ), 'skipped' => $skipped, 'complete' => $complete );
}

/** The TSV text: header, then one line per row. */
function envision_feed_tsv( array $rows ) {
	$out = implode( "\t", ENVISION_FEED_COLUMNS ) . "\n";
	foreach ( $rows as $row ) {
		$cells = array();
		foreach ( ENVISION_FEED_COLUMNS as $col ) {
			$cells[] = envision_feed_cell( $row[ $col ] ?? '' );
		}
		$out .= implode( "\t", $cells ) . "\n";
	}
	return $out;
}

/** Cache epoch: bumped on a page-cache purge or a change to price, stock or minimum order, so the feed is rebuilt with the pages. */
function envision_feed_epoch() {
	return (string) get_option( 'envision_feed_epoch', '0' );
}
function envision_feed_bump_epoch() {
	update_option( 'envision_feed_epoch', (string) microtime( true ), false );
}
foreach ( array( 'litespeed_purged_all', 'litespeed_purge_post', 'litespeed_purge_posts', 'woocommerce_update_product', 'woocommerce_new_product', 'woocommerce_product_set_stock', 'woocommerce_trash_product', 'woocommerce_delete_product' ) as $envision_feed_hook ) {
	add_action( $envision_feed_hook, 'envision_feed_bump_epoch' );
}
unset( $envision_feed_hook );
foreach ( array( 'updated_post_meta', 'added_post_meta', 'deleted_post_meta' ) as $envision_feed_meta_hook ) {
	add_action(
		$envision_feed_meta_hook,
		static function ( $meta_id, $post_id, $key ) {
			if ( in_array( $key, array( '_price', '_regular_price', '_sale_price', '_stock', '_stock_status', 'ff_moq', 'envision_enquiry_only', ENVISION_FEED_HOURLY_META, 'exsel_upi_gtin_state', 'exsel_upi_gtin14', 'envision_gtin14' ), true ) ) {
				envision_feed_bump_epoch();
			}
		},
		10,
		3
	);
}
unset( $envision_feed_meta_hook );

/** Fixed-window request counter per hashed address (the address itself is never stored). True when this request is over the limit. */
function envision_feed_rate_limited() {
	$ip  = isset( $_SERVER['REMOTE_ADDR'] ) ? (string) $_SERVER['REMOTE_ADDR'] : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- only hashed.
	$key = 'envision_feed_rl_' . substr( hash_hmac( 'sha256', $ip, wp_salt( 'auth' ) ), 0, 32 );
	$n   = (int) get_transient( $key );
	if ( $n >= ENVISION_FEED_RATE_MAX ) {
		return true;
	}
	set_transient( $key, $n + 1, ENVISION_FEED_RATE_WINDOW );
	return false;
}

/**
 * The feed models exactly the store-price path the pages use on this site, in the default destination a cookie-less crawler gets. It refuses
 * (503, nothing cached) when an offer bridge is hooked (pages could then be priced from bridge offers this feed does not read) or when the
 * request's destination is not the default one (a visitor with a confirmed region would otherwise fill the shared cache with another region's price).
 */
function envision_feed_pricing_is_default() {
	if ( has_filter( 'theme2exsel_destination_offer' ) ) {
		return false;
	}
	if ( function_exists( 'theme2exsel_current_destination' ) && function_exists( 'theme2exsel_offer_default_destination' ) ) {
		return (string) theme2exsel_current_destination() === (string) theme2exsel_offer_default_destination();
	}
	return true;
}

/** This request's lock value: "<unix time>:<random owner token>". Only the owner's value releases the lock. */
function envision_feed_lock_value( $new = false ) {
	static $token = null;
	static $value = '';
	if ( $new || null === $token ) {
		$token = bin2hex( random_bytes( 8 ) );
	}
	if ( $new ) {
		$value = time() . ':' . $token;
	}
	return $value;
}

/**
 * One build at a time (a lock row that expires after 60 s). True when this request may build. An expired lock is taken over by one
 * compare-and-swap UPDATE (fixed literals only): of several requests that saw the same stale value, exactly one changes the row.
 */
function envision_feed_lock() {
	$mine = envision_feed_lock_value( true );
	global $wpdb;
	// Straight SQL for every step (the WordPress options API and its object cache are never involved): INSERT IGNORE is the atomic acquire.
	if ( 1 === (int) $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", 'envision_feed_lock', $mine ) ) ) {
		return true;
	}
	$old = (string) $wpdb->get_var( $wpdb->prepare( "SELECT option_value FROM {$wpdb->options} WHERE option_name = %s", 'envision_feed_lock' ) );
	if ( '' !== $old && time() - (int) $old > 60 ) {
		return 1 === (int) $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->options} SET option_value = %s WHERE option_name = %s AND option_value = %s", $mine, 'envision_feed_lock', $old ) );
	}
	return false;
}

/** Release only the lock this request owns: a build that outlived its lease cannot delete the lock of the build that took over. */
function envision_feed_unlock() {
	global $wpdb;
	$wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->options} WHERE option_name = %s AND option_value = %s", 'envision_feed_lock', envision_feed_lock_value() ) );
}

/** Send a short plain answer and stop. */
function envision_feed_stop( $status, $text, $headers = array() ) {
	status_header( $status );
	nocache_headers();
	header( 'Content-Type: text/plain; charset=utf-8' );
	header( 'X-Robots-Tag: noindex, nofollow' );
	foreach ( $headers as $h ) {
		header( $h );
	}
	echo $text . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed literal.
	exit;
}

add_action( 'parse_request', 'envision_feed_serve', 0 );
function envision_feed_serve() {
	if ( ! envision_feed_is_request() ) {
		return;
	}
	do_action( 'litespeed_control_set_nocache', 'envision merchant feed: built from the live catalogue' ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed's own hook.
	$method = isset( $_SERVER['REQUEST_METHOD'] ) ? (string) $_SERVER['REQUEST_METHOD'] : 'GET';
	if ( 'GET' !== $method && 'HEAD' !== $method ) {
		envision_feed_stop( 405, 'Method not allowed.', array( 'Allow: GET, HEAD' ) );
	}
	if ( envision_feed_rate_limited() ) {
		envision_feed_stop( 429, 'Too many requests.', array( 'Retry-After: ' . ENVISION_FEED_RATE_WINDOW ) );
	}
	if ( ! envision_feed_pricing_is_default() ) {
		envision_feed_stop( 503, 'Feed temporarily unavailable.', array( 'Retry-After: 300' ) ); // the price context is not the default one the pages' JSON-LD uses: never cached, never served.
	}
	$set   = envision_feed_requested_set();
	$epoch = envision_feed_epoch();
	$ckey  = 'envision_feed_' . $set . '_' . md5( $epoch );
	$cache = get_transient( $ckey );
	if ( ! is_array( $cache ) || ! isset( $cache['tsv'], $cache['count'] ) ) {
		if ( ! envision_feed_lock() ) {
			envision_feed_stop( 503, 'Feed is being rebuilt.', array( 'Retry-After: 30' ) ); // one build at a time: no stampede.
		}
		$built = envision_feed_build( $set );
		if ( ! $built['rows'] || ! $built['complete'] ) {
			envision_feed_unlock();
			envision_feed_stop( 503, 'Feed temporarily unavailable.', array( 'Retry-After: 300' ) ); // never an empty, cut or partial-canary feed.
		}
		// R47 final QA PR-2: a price, MOQ or stock update that landed while the rows were being built made this snapshot a mix of two
		// catalogue states. Never cache it and never serve it: the next request rebuilds under the new epoch.
		if ( envision_feed_epoch() !== $epoch ) {
			envision_feed_unlock();
			envision_feed_stop( 503, 'Feed is being rebuilt.', array( 'Retry-After: 30' ) );
		}
		$cache = array( 'tsv' => envision_feed_tsv( $built['rows'] ), 'count' => count( $built['rows'] ) );
		set_transient( $ckey, $cache, ENVISION_FEED_TTL );
		envision_feed_unlock(); // released only after the cache is published, so a request in between serves from it.
	}
	status_header( 200 );
	header( 'Content-Type: text/tab-separated-values; charset=utf-8' );
	header( 'Cache-Control: private, max-age=0, must-revalidate' );
	header( 'X-Robots-Tag: noindex, nofollow' );
	header( 'X-Content-Type-Options: nosniff' );
	header( 'X-Feed-Rows: ' . (int) $cache['count'] );
	if ( 'HEAD' !== $method ) {
		echo $cache['tsv']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- tab-separated plain text, cells stripped of tags and control characters.
	}
	exit;
}
