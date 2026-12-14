<?php
/**
 * Multi-store options: pixel IDs from options, and the store indexing setting. A clone store on another host must never
 * send data to envision-connect.com's pixels and must not be indexed by default; envision-connect.com is unchanged.
 * php store_options_test.php  -> prints "OK n/n" last, exit 1 on a failure.
 */
define( 'ABSPATH', '/' );
$GLOBALS['hooks']   = array();
$GLOBALS['options'] = array();
$GLOBALS['home']    = 'https://envision-connect.com';
$GLOBALS['search']  = false;
function add_action( $tag, $fn, $prio = 10, $args = 1 ) { $GLOBALS['hooks'][ $tag ][ $prio ][] = $fn; }
function add_filter( $tag, $fn, $prio = 10, $args = 1 ) { add_action( $tag, $fn, $prio, $args ); }
function add_shortcode( ...$a ) {}
function apply_filters( $tag, $value, ...$rest ) {
	$h = $GLOBALS['hooks'][ $tag ] ?? array();
	ksort( $h );
	foreach ( $h as $fns ) { foreach ( $fns as $fn ) { $value = $fn( $value, ...$rest ); } }
	return $value;
}
function printed( $tag ) {
	$h = $GLOBALS['hooks'][ $tag ] ?? array();
	ksort( $h );
	ob_start();
	foreach ( $h as $fns ) { foreach ( $fns as $fn ) { $fn(); } }
	return (string) ob_get_clean();
}
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function home_url( $p = '' ) { return $GLOBALS['home'] . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function is_admin() { return false; }
function wp_doing_ajax() { return false; }
function wp_doing_cron() { return false; }
function is_search() { return $GLOBALS['search']; }
function is_page( $p = '' ) { return false; }
function is_tax( $t = '' ) { return false; }
function is_paged() { return false; }
function is_front_page() { return false; }
function is_404() { return false; }
function is_singular() { return true; }
function wp_get_canonical_url() { return $GLOBALS['home'] . '/product/x/'; }
function get_search_query( $e = true ) { return ''; }
function sanitize_key( $k ) { return strtolower( preg_replace( '/[^a-zA-Z0-9_\-]/', '', (string) $k ) ); }
function esc_js( $s ) { return addslashes( (string) $s ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_url( $s ) { return (string) $s; }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function exsel_consent_allows( $c ) { return true; }

$dir = dirname( __DIR__ ) . '/mu-plugins/';
require $dir . 'envision-meta-pixel.php';
require $dir . 'envision-openai-pixel.php';
require $dir . 'envision-seo.php';

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function store( $home, array $options = array() ) { $GLOBALS['home'] = $home; $GLOBALS['options'] = $options; }
$primary = 'https://envision-connect.com';
$clone   = 'https://envisionconnect.shop';
$meta_id = '2195615131023213';
$oai_id  = '6Uv3q2cFLRe3YALM1i7shf';
$pages   = static function () { return printed( 'wp_head' ) . printed( 'wp_footer' ); };
$cats    = static function () { return apply_filters( 'exsel_consent_categories_in_use', array() ); };

/* pixels */
foreach ( array( $primary, 'https://www.envision-connect.com', 'https://WWW.Envision-Connect.com' ) as $home ) {
	store( $home );
	$html = $pages();
	ok( false !== strpos( $html, "fbq('init', '$meta_id')" ), "$home, no option: the current Meta pixel" );
	ok( false !== strpos( $html, $oai_id ), "$home, no option: the current OpenAI pixel" );
}
foreach ( array( $clone, 'https://envision-connect.com.evil.example', 'https://shop.envision-connect.com' ) as $home ) {
	store( $home );
	$html = $pages();
	ok( false === strpos( $html, $meta_id ) && false === strpos( $html, 'fbq' ) && false === strpos( $html, 'facebook' ), "$home, no option: nothing from the Meta pixel" );
	ok( false === strpos( $html, 'oaiq' ) && false === strpos( $html, $oai_id ), "$home, no option: nothing from the OpenAI pixel" );
}
store( $clone );
ok( false === envision_meta_pixel_should_print_events(), 'clone, no option: no Meta event is queued' );
ok( '' === envision_openai_pixel_script_open(), 'clone, no option: no OpenAI script, order or lead events included' );

store( $clone, array( 'envision_meta_pixel_id' => 'envisionconnect.shop=1111111111111111', 'envision_openai_pixel_id' => 'envisionconnect.shop=CloneOpenAiPixel1234' ) );
$html = $pages();
ok( false === strpos( $html, '1111111111111111' ) && false === strpos( $html, $meta_id ) && false === strpos( $html, 'fbq' ), 'clone, option set: no Meta pixel' );
ok( false === strpos( $html, 'CloneOpenAiPixel1234' ) && false === strpos( $html, $oai_id ) && false === strpos( $html, 'oaiq' ), 'clone, option set: no OpenAI pixel' );
ok( false === envision_meta_pixel_should_print_events() && '' === envision_openai_pixel_script_open(), 'clone, option set: no events' );

store( $primary, array( 'envision_meta_pixel_id' => '2222222222222222' ) );
ok( false !== strpos( $pages(), "fbq('init', '2222222222222222')" ), 'primary: the option wins over the fallback' );
store( $clone, array( 'envision_meta_pixel_id' => "envisionconnect.shop=1');alert(1);//", 'envision_openai_pixel_id' => 'envisionconnect.shop=<script>' ) );
ok( '' === envision_meta_pixel_id() && '' === envision_openai_pixel_id(), 'malformed option on a clone: no pixel' );

/* consent categories */
store( $clone );
ok( array( 'marketing' => true ) === $cats(), 'clone: envision-seo first-touch still asks for marketing, consent behaviour unchanged' );

/* indexing */
$yoast_index = 'index, follow';
$canon       = static function ( $u ) { return apply_filters( 'wpseo_canonical', $u ); };
$robots      = static function () use ( $yoast_index ) { return apply_filters( 'wpseo_robots', $yoast_index ); };
$core        = static function () { return apply_filters( 'wp_robots', array( 'max-image-preview' => 'large' ) ); };

store( $primary );
ok( $yoast_index === $robots() && "$primary/a/" === $canon( "$primary/a/" ), 'primary, no option: robots and canonical unchanged' );
ok( array( 'max-image-preview' => 'large' ) === $core(), 'primary, no option: core robots unchanged' );
ok( false !== strpos( envision_seo_robots_txt( '', true ), 'Sitemap: ' ), 'primary: robots.txt keeps the sitemap' );
ok( false !== strpos( printed( 'wp_head' ), 'hreflang="en"' ), 'primary: hreflang unchanged' );

store( $clone );
ok( 'noindex, follow' === $robots(), 'clone, no option: noindex,follow' );
$c = $core();
ok( ! empty( $c['noindex'] ) && ! empty( $c['follow'] ), 'clone, no option: core robots noindex,follow (no Yoast)' );
ok( false === strpos( printed( 'wp_head' ), 'hreflang' ), 'clone noindex: no hreflang' );
$txt = envision_seo_robots_txt( '', true );
ok( false === strpos( $txt, 'Sitemap: ' ) && false === strpos( $txt, "Disallow: /\n" ), 'clone noindex: no sitemap line, crawling stays allowed' );
store( $clone, array( 'envision_seo_indexing' => 'bogus' ) );
ok( 'noindex, follow' === $robots(), 'clone, unknown value: noindex' );
store( $primary, array( 'envision_seo_indexing' => 'bogus' ) );
ok( $yoast_index === $robots(), 'primary, unknown value: unchanged' );
store( $primary, array( 'envision_seo_indexing' => 'noindex' ) );
ok( 'noindex, follow' === $robots(), 'primary, noindex set: honoured' );
store( $clone, array( 'envision_seo_indexing' => 'index' ) );
ok( $yoast_index === $robots() && "$clone/a/" === $canon( "$clone/a/" ), 'clone, index: normal behaviour' );
ok( false !== strpos( envision_seo_robots_txt( '', true ), 'Sitemap: ' ), 'clone, index: sitemap line' );

store( $clone, array( 'envision_seo_indexing' => 'canonical' ) );
ok( "$primary/product/x/" === $canon( "$clone/product/x/" ), 'canonical: primary domain, same path' );
ok( "$primary/shop/page/2/" === apply_filters( 'get_canonical_url', "$clone/shop/page/2/" ), 'canonical: core canonical too' );
ok( "$primary/?p=5" === $canon( "$clone/?p=5" ), 'canonical: a query that is part of the canonical is kept' );
ok( '' === $canon( '' ), 'canonical: an empty canonical stays empty' );
ok( $yoast_index === $robots() && array( 'max-image-preview' => 'large' ) === $core(), 'canonical: never adds noindex' );
ok( false === strpos( printed( 'wp_head' ), 'hreflang' ), 'canonical: no hreflang pointing at the duplicate' );
$GLOBALS['search'] = true;
ok( 'noindex, follow' === $robots() && false === $canon( "$clone/?s=x" ), 'canonical: an already-noindex view gets no cross-domain canonical' );
$GLOBALS['search'] = false;
store( $primary, array( 'envision_seo_indexing' => 'canonical' ) );
ok( "$primary/a/" === $canon( "$primary/a/" ) && false !== strpos( printed( 'wp_head' ), 'hreflang="en"' ), 'primary, canonical: nothing changes' );

echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . "/$n\n";
exit( $fails ? 1 : 0 );
