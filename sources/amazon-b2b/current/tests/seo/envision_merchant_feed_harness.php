<?php
/**
 * R44 harness: envision-merchant-feed.php. A row's price is the product page's own JSON-LD price (lot total incl. VAT for MOQ > 1), because
 * the feed runs the page's functions. Negative controls: change a price in a fixture and feed AND page output both change to the same
 * figure; a decoy price on any other path (get_price, a sale price) never reaches the feed.
 *
 *   php envision_merchant_feed_harness.php <envision-merchant-feed.php> <envision-seo.php>             all checks, "OK n/n" last
 *   php envision_merchant_feed_harness.php <feed.php> <seo.php> serve <scenario>                       one request, prints HDR/BODY lines
 */
define( 'ABSPATH', '/' );
$FEED = $argv[1];
$SEO  = $argv[2];
$MODE = $argv[3] ?? 'all';

/* ---------------------------------------------------------------- WordPress / WooCommerce stand-ins */
$GLOBALS['hooks']      = array();
$GLOBALS['postmeta']   = array();
$GLOBALS['options']    = array();
$GLOBALS['transients'] = array();
$GLOBALS['products']   = array(); // id => fixture array
$GLOBALS['queries']    = array();
$GLOBALS['queried']    = 0;
$GLOBALS['guard']      = array();
$GLOBALS['filters_on'] = array();
$GLOBALS['dest_now']   = 'GB';
$GLOBALS['status']     = 0;
function add_action( $h, $cb = null, ...$a ) { $GLOBALS['hooks'][ $h ][] = $cb; }
function add_filter( ...$a ) {}
function add_shortcode( ...$a ) {}
function do_action( ...$a ) {}
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function get_theme_mod( $k ) { return 0; }
function wp_get_attachment_image_url( ...$a ) { return ''; }
function get_queried_object_id() { return $GLOBALS['queried']; }
function wc_get_product( $id = 0 ) { if ( ! empty( $GLOBALS['on_fetch'] ) ) { $cb = $GLOBALS['on_fetch']; $GLOBALS['on_fetch'] = null; $cb(); } return $GLOBALS['products'][ $id ]['obj'] ?? false; }
function absint( $v ) { return abs( (int) $v ); }
function get_post_meta( $id, $k, $single = true ) { return $GLOBALS['products'][ $id ]['meta'][ $k ] ?? ''; }
function get_post_status( $id ) { return $GLOBALS['products'][ $id ]['status'] ?? false; }
function get_post_field( $f, $id ) { return 'post_password' === $f ? ( $GLOBALS['products'][ $id ]['password'] ?? '' ) : ''; }
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function update_option( $k, $v, $a = null ) { $GLOBALS['options'][ $k ] = $v; return true; }
function get_transient( $k ) { return $GLOBALS['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t = 0 ) { $GLOBALS['transients'][ $k ] = $v; return true; }
function has_filter( $h ) { return ! empty( $GLOBALS['filters_on'][ $h ] ); }
function add_option( $k, $v, $d = '', $a = 'yes' ) { if ( isset( $GLOBALS['options'][ $k ] ) ) { return false; } $GLOBALS['options'][ $k ] = $v; return true; }
function delete_option( $k ) { unset( $GLOBALS['options'][ $k ] ); return true; }
function theme2exsel_current_destination() { return $GLOBALS['dest_now'] ?? 'GB'; }
function theme2exsel_offer_default_destination() { return 'GB'; }
class Wpdb_Stub {
	public $options = 'wp_options';
	public function prepare( $q, ...$a ) { $GLOBALS['sql'][] = array( $q, $a ); return array( $q, $a ); }
	public function get_var( $p ) { return $GLOBALS['options']['envision_feed_lock'] ?? null; }
	public function query( $p ) {
		list( $q, $a ) = $p;
		if ( 0 === strpos( $q, 'INSERT IGNORE' ) ) { if ( isset( $GLOBALS['options'][ $a[0] ] ) ) { return 0; } $GLOBALS['options'][ $a[0] ] = $a[1]; return 1; }
		if ( 0 === strpos( $q, 'DELETE' ) ) { if ( ( $GLOBALS['options']['envision_feed_lock'] ?? null ) === $a[1] ) { unset( $GLOBALS['options']['envision_feed_lock'] ); return 1; } return 0; }
		if ( ( $GLOBALS['options']['envision_feed_lock'] ?? null ) === $a[2] ) { $GLOBALS['options']['envision_feed_lock'] = $a[0]; return 1; }
		return 0;
	}
}
$GLOBALS['wpdb'] = new Wpdb_Stub();
function wp_salt( $s = '' ) { return 'salt'; }
function wp_strip_all_tags( $t ) { return strip_tags( (string) $t ); }
function status_header( $c ) { $GLOBALS['status'] = $c; echo "STATUS:$c\n"; }
function nocache_headers() {}
function envision_guard_minimum_order( $id ) { return $GLOBALS['guard'][ $id ] ?? absint( $GLOBALS['products'][ $id ]['meta']['ff_moq'] ?? 0 ); }
function wc_get_product_id_by_sku( $sku ) { foreach ( $GLOBALS['products'] as $id => $p ) { if ( $p['sku'] === $sku ) { return $id; } } return 0; }
class WP_Query {
	public $posts = array();
	public function __construct( $args ) {
		$GLOBALS['queries'][] = $args;
		foreach ( $GLOBALS['products'] as $id => $p ) {
			if ( 'publish' === ( $p['status'] ?? '' ) && (float) ( $p['get_price'] ?? 0 ) > 0 ) { $this->posts[] = $id; }
		}
	}
}
class WC_Product {
	public $f;
	public function __construct( $f ) { $this->f = $f; }
	public function get_id() { return $this->f['id']; }
	public function get_sku() { return $this->f['sku']; }
	public function get_name() { return $this->f['name']; }
	public function get_meta( $k, $single = true ) { return $this->f['meta'][ $k ] ?? ''; }
	public function is_type( $t ) { return ( $this->f['type'] ?? 'simple' ) === $t; }
	public function get_catalog_visibility() { return $this->f['visibility'] ?? 'visible'; }
	public function managing_stock() { return isset( $this->f['stock'] ); }
	public function get_stock_quantity() { return $this->f['stock'] ?? null; }
	public function is_in_stock() { return $this->f['in_stock'] ?? true; }
	public function get_permalink() { return 'https://envision-connect.com/product/' . $this->f['slug'] . '/'; }
	public function get_short_description() { return $this->f['desc'] ?? ''; }
	public function get_image_id() { return 1; }
	public function get_price() { return $this->f['get_price'] ?? ''; }   // DECOY for the feed: only the page's price view may supply the figure.
}
/** WooCommerce's own tax function: tax on the whole line (price x qty), rounded once, UK 20%. The lot total is what this returns for qty = MOQ. */
function wc_get_price_including_tax( $product, $args = array() ) { $line = (float) ( $args['price'] ?? 0 ) * (float) ( $args['qty'] ?? 1 ); return round( $line + round( $line * 0.20, 2 ), 2 ); }
/** Theme stand-ins: the price view the page's buy box and JSON-LD read, and the theme's Product node. */
function theme2exsel_price_view( $p, $ctx = 'listing', $args = array() ) {
	$v = $GLOBALS['products'][ $p->get_id() ]['view'] ?? array( 'state' => 'price_on_enquiry' );
	return $v;
}
function theme2exsel_ld_product( $product, $full = false ) {
	$f    = $GLOBALS['products'][ $product->get_id() ];
	$view = theme2exsel_price_view( $product, 'listing' );
	$node = array( '@type' => 'Product', 'name' => $f['name'], 'url' => $product->get_permalink(), 'sku' => $f['sku'], 'mpn' => $f['sku'], '@id' => $product->get_permalink() . '#product' );
	if ( ! empty( $f['image'] ) ) { $node['image'] = $f['image']; }
	if ( ! empty( $f['brand'] ) ) { $node['brand'] = array( '@type' => 'Brand', 'name' => $f['brand'] ); }
	if ( ! empty( $f['theme_gtin'] ) ) { $node['gtin13'] = $f['theme_gtin']; }
	if ( $full && ! empty( $f['desc'] ) ) { $node['description'] = $f['desc']; }
	if ( 'price' === ( $view['state'] ?? '' ) ) {
		$head = $view['net'];
		$node['offers'] = array(
			'@type' => 'Offer', 'price' => $head[0], 'priceCurrency' => $view['currency'],
			'priceSpecification' => array( '@type' => 'UnitPriceSpecification', 'price' => $head[0], 'priceCurrency' => $view['currency'], 'valueAddedTaxIncluded' => false ),
			'availability' => $product->is_in_stock() ? 'https://schema.org/InStock' : 'https://schema.org/OutOfStock', 'url' => $product->get_permalink(),
		);
	}
	return $node;
}
require $SEO;
require $FEED;

function view( $net, $gross ) { return array( 'state' => 'price', 'presentation' => 'net_plus_vat', 'currency' => 'GBP', 'reverse_charge' => false, 'net' => array( $net ), 'vat' => number_format( $gross - $net, 2, '.', '' ), 'gross' => array( number_format( $gross, 2, '.', '' ) ) ); }
function fixture( $id, $sku, $net, $gross, $moq, $extra = array() ) {
	$f = array_merge( array(
		'id' => $id, 'sku' => $sku, 'name' => "Product $sku", 'slug' => 'p-' . $id, 'status' => 'publish', 'image' => "https://envision-connect.com/img/$id.jpg", 'brand' => 'Acme',
		'desc' => "Plain description $sku", 'view' => view( $net, $gross ), 'get_price' => '9999.99', // decoy
		'meta' => array( 'ff_moq' => (string) $moq, 'exsel_upi_gtin_state' => 'gtin', 'exsel_upi_gtin14' => '05099206111998', 'cost_price' => '1.11', 'supplier' => 'SecretSupplier', 'margin' => '33%' ),
	), $extra );
	$f['obj'] = new WC_Product( $f );
	return $f;
}
function put( $f ) { $f['obj'] = new WC_Product( $f ); $GLOBALS['products'][ $f['id'] ] = $f; }
function reset_catalogue() {
	$GLOBALS['products'] = array();
	put( fixture( 101, '910-007119', 10.02, 12.02, 60 ) );          // MOQ 60 lot: WooCommerce charges 601.20 + 120.24 = 721.44 (the old 60 x 12.02 = 721.20 was wrong)
	put( fixture( 102, 'SDDDC3-128G-G46', 20.00, 24.00, 80 ) );     // MOQ 80 lot: 1920.00
	put( fixture( 103, 'SIP-T58W Pro', 400.00, 480.00, 2 ) );
	put( fixture( 104, 'BX1600MI-GR', 300.00, 360.00, 2 ) );
	put( fixture( 105, '006R04384', 10.00, 12.00, 12 ) );
	put( fixture( 106, 'UNIT-1', 50.00, 60.00, 1 ) );               // MOQ 1: the unit price
	put( fixture( 107, 'NOGTIN', 25.00, 30.00, 3, array( 'brand' => '', 'meta' => array( 'ff_moq' => '3', 'exsel_upi_gtin_state' => 'none|cleared' ) ) ) ); // GTIN-cleared, no brand
	put( fixture( 108, 'CLEARED-BRAND', 25.00, 30.00, 1, array( 'meta' => array( 'ff_moq' => '1', 'exsel_upi_gtin_state' => 'none|cleared' ) ) ) );
}
$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function feed_rows( $set = 'all' ) { $b = envision_feed_build( $set ); $o = array(); foreach ( $b['rows'] as $r ) { $o[ $r['id'] ] = $r; } return array( $o, $b['skipped'] ); }
/** The page's JSON-LD price for a product: the page chain exactly as envision_seo_jsonld runs it (product node, then quote-only). */
function page_price( $id ) {
	$GLOBALS['queried'] = $id;
	$p = wc_get_product( $id );
	$node = envision_seo_quote_only_node( envision_seo_product_node( theme2exsel_ld_product( $p, true ) ) );
	return $node['offers']['price'] ?? null;
}

/* ---------------------------------------------------------------- serve scenarios (one request per process) */
if ( 'serve' === $MODE ) {
	// header() cannot be stubbed in a global function of a loaded file in CLI; the plugin calls header(), so run through a wrapper namespace-free override:
	reset_catalogue();
	ob_start();
	register_shutdown_function( function () { while ( ob_get_level() ) { ob_end_flush(); } } );
	$scn = $argv[4];
	$_SERVER['REQUEST_METHOD'] = 'GET';
	$_SERVER['REMOTE_ADDR']    = '203.0.113.9';
	$_SERVER['REQUEST_URI']    = '/feeds/merchant-uk.tsv';
	if ( 'canary' === $scn ) { $_GET['set'] = 'canary'; }
	if ( 'inject' === $scn ) { $_GET['set'] = "canary' OR 1=1 --"; $_SERVER['REQUEST_URI'] = '/feeds/merchant-uk.tsv?set=x%27'; }
	if ( 'head' === $scn ) { $_SERVER['REQUEST_METHOD'] = 'HEAD'; }
	if ( 'post' === $scn ) { $_SERVER['REQUEST_METHOD'] = 'POST'; }
	if ( 'other' === $scn ) { $_SERVER['REQUEST_URI'] = '/product/x/'; }
	if ( 'ratelimit' === $scn ) { $ip = hash_hmac( 'sha256', '203.0.113.9', 'salt' ); $GLOBALS['transients'][ 'envision_feed_rl_' . substr( $ip, 0, 32 ) ] = ENVISION_FEED_RATE_MAX; }
	if ( 'empty' === $scn ) { $GLOBALS['products'] = array(); }
	if ( 'dest' === $scn ) { $GLOBALS['dest_now'] = 'NL'; }
	if ( 'bridge' === $scn ) { $GLOBALS['filters_on']['theme2exsel_destination_offer'] = true; }
	if ( 'epochrace' === $scn ) { $GLOBALS['on_fetch'] = function () { usleep( 2000 ); envision_feed_bump_epoch(); }; } if ( 'lockheld' === $scn ) { $GLOBALS['options']['envision_feed_lock'] = (string) time(); }
	if ( 'lockstale' === $scn ) { $GLOBALS['options']['envision_feed_lock'] = (string) ( time() - 600 ); }
	if ( 'canary_partial' === $scn ) { $_GET['set'] = 'canary'; unset( $GLOBALS['products'][105] ); }
	envision_feed_serve();
	echo "RETURNED\n"; // only for a request that is not the feed
	exit( 0 );
}

/* ---------------------------------------------------------------- 1. prices: feed == page JSON-LD */
reset_catalogue();
list( $rows, $skipped ) = feed_rows();
ok( '721.44 GBP' === $rows['910-007119']['price'] && '60' === $rows['910-007119']['multipack'], 'MOQ 60: price is the checkout total of one lot incl. VAT 721.44 (not 60 x 12.02 = 721.20), multipack 60' );
ok( '60.00 GBP' === $rows['UNIT-1']['price'] && '' === $rows['UNIT-1']['multipack'], 'MOQ 1: the unit price incl. VAT, no multipack' );
ok( '(60-pack)' === substr( $rows['910-007119']['title'], -9 ) && 'Product UNIT-1' === $rows['UNIT-1']['title'], 'MOQ title carries the pack size in words (60-pack); MOQ 1 title is plain' );
$all_same = true;
foreach ( $rows as $r ) {
	$pid = wc_get_product_id_by_sku( $r['id'] );
	$all_same = $all_same && ( $r['price'] === page_price( $pid ) . ' GBP' );
}
ok( $all_same && count( $rows ) === 8, 'every row price equals the page JSON-LD price (8/8)' );

/* ---------------------------------------------------------------- 2. NEGATIVE CONTROL: change a price, both move together */
$before_feed = $rows['910-007119']['price']; $before_page = page_price( 101 );
put( fixture( 101, '910-007119', 18.00, 21.60, 60 ) ); // 60 x 21.60 = 1296.00
list( $rows2 ) = feed_rows();
ok( '1296.00 GBP' === $rows2['910-007119']['price'] && '1296.00' === page_price( 101 ), 'NEGATIVE CONTROL: price changed in the fixture: feed AND page output both change to 1296.00' );
ok( $rows2['910-007119']['price'] !== $before_feed && page_price( 101 ) !== $before_page, 'NEGATIVE CONTROL: both differ from before the change' );
put( fixture( 106, 'UNIT-1', 50.00, 60.00, 1, array( 'get_price' => '1.23' ) ) ); // decoy on the product object / sale-like figure
list( $rows3 ) = feed_rows();
ok( '60.00 GBP' === $rows3['UNIT-1']['price'], 'NEGATIVE CONTROL: a decoy WooCommerce get_price()/sale figure never reaches the feed' );
reset_catalogue();

/* ---------------------------------------------------------------- 3. eligibility */
put( fixture( 201, 'ENQ', 10, 12, 1, array( 'view' => array( 'state' => 'price_on_enquiry' ) ) ) );
put( fixture( 202, 'ENQMETA', 10, 12, 1, array( 'meta' => array( 'ff_moq' => '1', 'envision_enquiry_only' => 'yes' ) ) ) );
put( fixture( 66909, 'HELD1', 10, 12, 1 ) );
put( fixture( 113546, 'HELD2', 10, 12, 1 ) );
put( fixture( 203, 'DRAFT', 10, 12, 1, array( 'status' => 'draft' ) ) );
put( fixture( 204, 'PRIVATE', 10, 12, 1, array( 'status' => 'private' ) ) );
put( fixture( 205, 'PW', 10, 12, 1, array( 'password' => 'x' ) ) );
put( fixture( 206, 'HIDDEN', 10, 12, 1, array( 'visibility' => 'hidden' ) ) );
put( fixture( 207, 'NOIMG', 10, 12, 1, array( 'image' => '' ) ) );
put( fixture( 208, 'LOTMISMATCH', 10, 12, 4, array() ) ); $GLOBALS['guard'][208] = 5; // checkout minimum 5, page prints ff_moq 4: no lot for either
put( fixture( 209, 'REVERSE', 10, 12, 1, array( 'view' => array_merge( view( 10, 12 ), array( 'reverse_charge' => true ) ) ) ) );
put( fixture( 210, 'VARIABLE', 10, 12, 1, array( 'type' => 'variable' ) ) );
put( fixture( 211, 'HOURLY1', 10, 12, 1, array( 'meta' => array( 'ff_moq' => '1', 'envision_hourly_priced' => '1' ) ) ) );
put( fixture( 212, 'HOURLY0', 10, 12, 1, array( 'meta' => array( 'ff_moq' => '1', 'envision_hourly_priced' => '' ) ) ) );
put( fixture( 213, 'HOURLYLOT', 10, 12, 8, array( 'meta' => array( 'ff_moq' => '8', 'envision_hourly_priced' => 'yes' ) ) ) );
list( $rows4, $skipped4 ) = feed_rows();
foreach ( array( 'ENQ', 'ENQMETA', 'HELD1', 'HELD2', 'DRAFT', 'PRIVATE', 'PW', 'HIDDEN', 'NOIMG', 'REVERSE', 'VARIABLE', 'LOTMISMATCH' ) as $sku ) {
	ok( ! isset( $rows4[ $sku ] ), "left out: $sku" );
}
ok( isset( $skipped4['hold'] ) && 2 === $skipped4['hold'], 'both holds (66909, 113546) counted as hold' );
ok( 9 === count( $rows4 ), 'the 8 clean products stay in, plus the unmarked lot (rest of the catalogue unaffected)' );
reset_catalogue();

/* ---------------------------------------------------------------- 4. identifiers and availability */
list( $rows5 ) = feed_rows();
ok( '5099206111998' === $rows5['910-007119']['gtin'] && 'yes' === $rows5['910-007119']['identifier_exists'], 'GTIN from UPI state, identifier_exists yes' );
ok( '' === $rows5['NOGTIN']['gtin'] && 'no' === $rows5['NOGTIN']['identifier_exists'], 'GTIN-cleared page without brand: no gtin, identifier_exists no' );
ok( '' === $rows5['CLEARED-BRAND']['gtin'] && 'yes' === $rows5['CLEARED-BRAND']['identifier_exists'], 'GTIN-cleared page with brand+mpn: no gtin, identifier_exists yes' );
put( fixture( 301, 'LOWSTOCK', 10, 12, 10, array( 'stock' => 4 ) ) );
put( fixture( 302, 'OOS', 10, 12, 1, array( 'in_stock' => false ) ) );
put( fixture( 303, 'ENOUGH', 10, 12, 10, array( 'stock' => 25 ) ) );
list( $rows6 ) = feed_rows();
ok( 'out_of_stock' === $rows6['LOWSTOCK']['availability'], 'stock below the minimum lot: out_of_stock' );
ok( 'out_of_stock' === $rows6['OOS']['availability'] && 'in_stock' === $rows6['ENOUGH']['availability'] && 'in_stock' === $rows6['UNIT-1']['availability'], 'availability follows the page (in stock / out of stock)' );
reset_catalogue();

/* ---------------------------------------------------------------- 5. public data only, TSV safety */
put( fixture( 401, 'EVIL', 10, 12, 1, array( 'name' => "Bad\tname\nwith <b>tags</b> &amp; breaks", 'desc' => "Line1\r\nLine2\tTabbed <script>x</script>" ) ) );
list( $rows7 ) = feed_rows();
$tsv = envision_feed_tsv( array_values( $rows7 ) );
$lines = explode( "\n", rtrim( $tsv, "\n" ) );
ok( count( $lines ) === count( $rows7 ) + 1, 'one line per row plus the header (no stray line breaks)' );
$cols_ok = true; foreach ( $lines as $l ) { $cols_ok = $cols_ok && 13 === count( explode( "\t", $l ) ); }
ok( $cols_ok, 'every line has exactly 13 tab-separated cells (no stray tabs)' );
ok( false === strpos( $tsv, '<b>' ) && false === strpos( $tsv, '<script>' ), 'no tags in the output' );
ok( "id\ttitle\tdescription\tlink\timage_link\tprice\tavailability\tbrand\tgtin\tmpn\tidentifier_exists\tcondition\tmultipack" === $lines[0], 'header is the agreed column list; no shipping or handling column (R41)' );
ok( false === stripos( $tsv, 'SecretSupplier' ) && false === strpos( $tsv, '1.11' ) && false === strpos( $tsv, '33%' ) && false === stripos( $tsv, 'cost' ) && false === stripos( $tsv, 'margin' ) && false === stripos( $tsv, 'supplier' ), 'no cost, margin or supplier anywhere in the output' );
ok( false === strpos( $tsv, "\r" ), 'no carriage returns' );
reset_catalogue();

/* ---------------------------------------------------------------- 5b. Codex round 1 fixes */
ok( ! isset( $rows4['HOURLY1'] ) && ! isset( $rows4['HOURLYLOT'] ) && isset( $rows4['HOURLY0'] ) && 2 === ( $skipped4['hourly_priced'] ?? 0 ), 'hourly-priced lots (meta set) are left out, an unmarked or cleared one stays in (both ways)' );
put( fixture( 211, 'HOURLY1', 10, 12, 1, array( 'meta' => array( 'ff_moq' => '1', 'envision_hourly_priced' => '' ) ) ) );
put( fixture( 212, 'HOURLY0', 10, 12, 1, array( 'meta' => array( 'ff_moq' => '1', 'envision_hourly_priced' => '1' ) ) ) );
list( $rows4b ) = feed_rows();
ok( isset( $rows4b['HOURLY1'] ) && ! isset( $rows4b['HOURLY0'] ), 'NEGATIVE CONTROL: clearing the marker puts the lot back, setting it takes another out (the feed follows the marker, not a list)' );
put( fixture( 601, '', 10, 12, 1 ) );
put( fixture( 602, 'LONGNAME', 10, 12, 60, array( 'name' => str_repeat( 'N', 200 ) ) ) );
put( fixture( 603, '=SUM(A1)', 10, 12, 1, array( 'name' => '=HYPERLINK("http://x")', 'brand' => '@evil', 'desc' => '-2+3' ) ) );
list( $rows8, $skipped8 ) = feed_rows();
ok( ! isset( $rows8[''] ) && ! in_array( '601', array_column( $rows8, 'id' ), true ) && 1 === ( $skipped8['no_sku'] ?? 0 ), 'a SKU-less product is left out: the internal post id is never published as an item id' );
ok( mb_strlen( $rows8['LONGNAME']['title'] ) <= 150 && '(60-pack)' === substr( $rows8['LONGNAME']['title'], -9 ), 'title with the pack-size suffix stays within 150 characters' );
$x = $rows8[' =SUM(A1)'] ?? null;
ok( $x && ' =' === substr( $x['title'], 0, 2 ) && ' @' === substr( $x['brand'], 0, 2 ) && ' -' === substr( $x['description'], 0, 2 ), 'cells starting = + - @ are neutralised (no spreadsheet formula)' );
$G = array(); foreach ( range( 1, ENVISION_FEED_MAX_ROWS + 1 ) as $i ) { $G[] = $i + 10000; }
$GLOBALS['products'] = array(); foreach ( $G as $gid ) { put( fixture( $gid, "S$gid", 10, 12, 1 ) ); }
$ob = envision_feed_build( 'all' );
ok( array() === $ob['rows'] && false === $ob['complete'] && 1 === ( $ob['skipped']['over_cap'] ?? 0 ), 'more qualifying products than the cap: build fails closed (nothing served), never a silently cut feed' );
reset_catalogue(); unset( $GLOBALS['products'][105] );
$cb = envision_feed_build( 'canary' );
ok( 4 === count( $cb['rows'] ) && false === $cb['complete'], 'canary with a missing item is incomplete (4 of 5)' );
reset_catalogue(); $cb = envision_feed_build( 'canary' ); ok( 5 === count( $cb['rows'] ) && true === $cb['complete'], 'canary complete when all five are clean' );
reset_catalogue();

/* ---------------------------------------------------------------- 6. canary */
put( fixture( 501, 'EXTRA-PRICED', 10, 12, 1 ) );
list( $can ) = feed_rows( 'canary' );
ok( array( '910-007119', 'SDDDC3-128G-G46', 'SIP-T58W Pro', 'BX1600MI-GR', '006R04384' ) === array_keys( $can ), 'canary: exactly the 5 agreed rows, in order' );
ok( ! isset( $can['EXTRA-PRICED'] ) && ! isset( $can['UNIT-1'] ), 'canary: no other priced product' );
ok( '721.44 GBP' === $can['910-007119']['price'], 'canary row carries the page lot total' );
reset_catalogue();

/* ---------------------------------------------------------------- 7. request handling, nothing from the request reaches a query */
$_SERVER['REQUEST_URI'] = '/feeds/merchant-uk.tsv'; ok( true === envision_feed_is_request(), 'path matches' );
$_SERVER['REQUEST_URI'] = '/feeds/merchant-uk.tsv?set=canary&x=1'; ok( true === envision_feed_is_request(), 'path matches with a query string' );
$_SERVER['REQUEST_URI'] = '/feeds/merchant-uk.tsv/'; ok( false === envision_feed_is_request(), 'no match on a trailing slash or any other path' );
$_SERVER['REQUEST_URI'] = '/product/x/?a=/feeds/merchant-uk.tsv'; ok( false === envision_feed_is_request(), 'no match when the path is only inside the query' );
$_GET = array( 'set' => 'canary' ); ok( 'canary' === envision_feed_requested_set(), 'set=canary' );
foreach ( array( 'CANARY', "canary' OR 1=1", array( 'canary' ), '', 'all', "1; DROP TABLE wp_posts" ) as $bad ) { $_GET = array( 'set' => $bad ); if ( 'all' !== envision_feed_requested_set() ) { ok( false, 'unexpected set accepted' ); } }
ok( true, 'anything but the exact word canary means the full set' );
$GLOBALS['queries'] = array(); $_GET = array(); $_SERVER['REQUEST_URI'] = '/feeds/merchant-uk.tsv'; envision_feed_build( 'all' ); $q_clean = json_encode( $GLOBALS['queries'] );
$GLOBALS['queries'] = array(); $_GET = array( 'set' => "x' OR 1=1 --", 'orderby' => 'rand', 'posts_per_page' => '-1', 's' => 'evil' ); $_SERVER['REQUEST_URI'] = "/feeds/merchant-uk.tsv?set=x'&s=evil"; envision_feed_build( envision_feed_requested_set() ); $q_dirty = json_encode( $GLOBALS['queries'] );
ok( $q_clean === $q_dirty && false === strpos( $q_dirty, 'evil' ), 'the catalogue query is identical whatever the request carries (no parameter reaches SQL)' );
$ids_args = json_decode( $q_clean, true )[0];
ok( 'publish' === $ids_args['post_status'] && 'product' === $ids_args['post_type'] && ENVISION_FEED_MAX_ROWS + 1 === $ids_args['posts_per_page'], 'fixed query: published products, capped' );
$_GET = array();

/* ---------------------------------------------------------------- 8. cache epoch purged with the page cache */
foreach ( array( 'litespeed_purged_all', 'woocommerce_update_product', 'woocommerce_product_set_stock', 'updated_post_meta', 'added_post_meta', 'deleted_post_meta' ) as $h ) { ok( ! empty( $GLOBALS['hooks'][ $h ] ), "epoch bump hooked to $h" ); }
$e0 = envision_feed_epoch(); usleep( 2000 ); envision_feed_bump_epoch(); ok( envision_feed_epoch() !== $e0, 'bumping the epoch changes the cache key' );
$meta_cb = $GLOBALS['hooks']['updated_post_meta'][0]; $e1 = envision_feed_epoch(); usleep( 2000 );
$meta_cb( 1, 2, 'unrelated_key' ); ok( envision_feed_epoch() === $e1, 'unrelated meta does not purge' );
$meta_cb( 1, 2, '_price' ); ok( envision_feed_epoch() !== $e1, 'a _price change purges' );

/* ---------------------------------------------------------------- 9. serve() scenarios (own processes) */
function serve( $scn ) { global $argv; $ext = ( 'Windows' === PHP_OS_FAMILY && extension_loaded( 'mbstring' ) ) ? ' -d extension_dir=' . escapeshellarg( ini_get( 'extension_dir' ) ) . ' -d extension=mbstring' : ''; $cmd = escapeshellarg( PHP_BINARY ) . $ext . ' ' . escapeshellarg( __FILE__ ) . ' ' . escapeshellarg( $argv[1] ) . ' ' . escapeshellarg( $argv[2] ) . ' serve ' . escapeshellarg( $scn ) . ' 2>&1'; return (string) shell_exec( $cmd ); }
$o = serve( 'all' );
ok( false !== strpos( $o, 'STATUS:200' ) && false !== strpos( $o, "id\ttitle" ) && 1 === substr_count( $o, "\n910-007119\t" ), 'GET: 200 and the feed body' );
$o = serve( 'canary' ); ok( false !== strpos( $o, "\n006R04384\t" ) && false === strpos( $o, "\nUNIT-1\t" ), 'GET ?set=canary: the canary body only' );
$o = serve( 'inject' ); ok( false !== strpos( $o, "\nUNIT-1\t" ), 'a hostile set value gives the normal full feed (never an error, never different SQL)' );
$o = serve( 'head' ); ok( false !== strpos( $o, 'STATUS:200' ) && false === strpos( $o, "id\ttitle" ), 'HEAD: 200, no body' );
$o = serve( 'post' ); ok( false !== strpos( $o, 'STATUS:405' ), 'POST: 405' );
$o = serve( 'ratelimit' ); ok( false !== strpos( $o, 'STATUS:429' ), 'over the rate limit: 429' );
$o = serve( 'empty' ); ok( false !== strpos( $o, 'STATUS:503' ) && false === strpos( $o, "id\ttitle" ), 'EMPTY catalogue: 503, never an empty feed' );
$o = serve( 'dest' ); ok( false !== strpos( $o, 'STATUS:503' ) && false === strpos( $o, "id	title" ), 'a request whose destination is not the default one: 503, nothing served (cannot fill the shared cache with another region price)' );
$o = serve( 'bridge' ); ok( false !== strpos( $o, 'STATUS:503' ), 'an offer bridge hooked on the site: 503 (pages could be priced from bridge offers this feed does not read)' );
$o = serve( 'epochrace' ); ok( false !== strpos( $o, 'STATUS:503' ) && false === strpos( $o, 'id	title' ) && false === strpos( $o, '910-007119' ), 'R47 PR-2: the epoch changed during the build: 503, the mixed snapshot is neither served nor cached' ); $o = serve( 'lockheld' ); ok( false !== strpos( $o, 'STATUS:503' ) && false === strpos( $o, "id	title" ), 'a build already running: 503 + Retry-After, no second build (no stampede)' );
$o = serve( 'lockstale' ); ok( false !== strpos( $o, 'STATUS:200' ), 'a stale build lock (older than 60 s) does not block the feed' );
// compare-and-swap: two requests that saw the same stale lock value - exactly one wins
$GLOBALS['options']['envision_feed_lock'] = (string) ( time() - 600 );
$first = envision_feed_lock(); $second = envision_feed_lock();
ok( true === $first && false === $second, 'stale lock takeover is atomic: of two requests holding the same stale value, one builds, one is refused' );
// ownership: build A outlives its lease, B takes over; A's release must not delete B's lock
unset( $GLOBALS['options']['envision_feed_lock'] );
$GLOBALS['options']['envision_feed_lock'] = ( time() - 600 ) . ':old';
envision_feed_lock(); $mine_a = $GLOBALS['options']['envision_feed_lock'];            // this process takes the stale lock (A)
$GLOBALS['options']['envision_feed_lock'] = time() . ':other-owner-B';                 // another request B has since taken over
envision_feed_unlock();
ok( time() . ':other-owner-B' === ( $GLOBALS['options']['envision_feed_lock'] ?? null ), 'NEGATIVE CONTROL: a predecessor build releasing its lock does not delete the successor lock (owner-matched release)' );
$GLOBALS['options']['envision_feed_lock'] = $mine_a; envision_feed_unlock();
ok( ! isset( $GLOBALS['options']['envision_feed_lock'] ), 'the owner releases its own lock' );
$o = serve( 'canary_partial' ); ok( false !== strpos( $o, 'STATUS:503' ) && false === strpos( $o, "id	title" ), 'canary with one of the five missing: 503, never four rows with 200' );
$o = serve( 'other' ); ok( false !== strpos( $o, 'RETURNED' ) && false === strpos( $o, 'STATUS:' ), 'any other URL: untouched' );

echo ( $fails ? "FAILED $fails of $n\n" : "OK $n/$n\n" );
exit( $fails ? 1 : 0 );
