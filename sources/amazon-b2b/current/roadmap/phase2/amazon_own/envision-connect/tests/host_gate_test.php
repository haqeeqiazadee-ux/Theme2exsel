<?php
/**
 * Host gate for tracking: a clone store whose database was copied from envision-connect.com (same tracking options) must
 * emit nothing. It fires only values bound to its own host ("<host>=<id>"). Real Exsel Consent, Google tag and pixels.
 * php host_gate_test.php  -> prints "OK n/n" last, exit 1 on a failure.
 */
define( 'ABSPATH', '/' );
$GLOBALS['hooks']   = array();
$GLOBALS['options'] = array();
$GLOBALS['home']    = 'https://envision-connect.com';
function add_action( $tag, $fn, $prio = 10, $args = 1 ) { $GLOBALS['hooks'][ $tag ][ $prio ][] = $fn; }
function add_filter( $tag, $fn, $prio = 10, $args = 1 ) { add_action( $tag, $fn, $prio, $args ); }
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
function is_feed() { return false; }
function is_embed() { return false; }
function is_search() { return false; }
function is_page( $p = '' ) { return false; }
function is_singular( $p = '' ) { return false; }
function is_tax( $t = '' ) { return false; }
function wp_script_is( $h, $s ) { return false; }
function get_privacy_policy_url() { return ''; }
function get_bloginfo( $k ) { return 'Shop'; }
function wp_specialchars_decode( $s, $q = 0 ) { return (string) $s; }
function sanitize_key( $k ) { return strtolower( preg_replace( '/[^a-zA-Z0-9_\-]/', '', (string) $k ) ); }
function esc_js( $s ) { return addslashes( (string) $s ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_url( $s ) { return (string) $s; }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function rest_url( $p = '' ) { return $GLOBALS['home'] . '/wp-json/' . $p; }

$root = dirname( __DIR__, 5 );
$mu   = dirname( __DIR__ ) . '/mu-plugins/';
require $root . '/security/exsel-consent/mu/exsel-consent.php';
require $mu . 'envision-google-tag.php';
require $mu . 'envision-meta-pixel.php';
require $mu . 'envision-openai-pixel.php';
$_COOKIE['xs_consent'] = 'v1.111.1794659528';

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function store( $home, array $options = array() ) { $GLOBALS['home'] = $home; $GLOBALS['options'] = $options; }
$page = static function () { return printed( 'wp_head' ) . printed( 'wp_footer' ); };
/* Anything that loads or starts a tracker. */
$vendor = '/fbevents|connect\.facebook|facebook\.com\/tr|fbq\(\'init\'|xsLoadFbq=function|oaiq|bzrcdn|googletagmanager|Envision Google tag/';
$main   = array(
	'envision_gtag_ga4'        => 'G-MAINSITE01',
	'envision_gtag_ads'        => 'AW-111111111',
	'envision_gtag_ads_lead'   => 'MainLeadLabel',
	'envision_gtag_ads_signup' => 'MainSignupLabel',
	'envision_meta_pixel_id'   => '3333333333333333',
	'envision_openai_pixel_id' => 'MainOpenAiPixel12345',
);
$bind   = static function ( string $host, array $values ) { return array_map( static function ( $v ) use ( $host ) { return "$host=$v"; }, $values ); };
$leaks  = static function ( string $html ) use ( $main ) {
	foreach ( array_merge( array_values( $main ), array( ENVISION_META_PIXEL_ID, ENVISION_OPENAI_PIXEL_ID ) ) as $id ) {
		if ( false !== strpos( $html, $id ) ) { return true; }
	}
	return false;
};
$silent = static function ( string $why ) use ( $page, $vendor, $leaks ) {
	$html = $page();
	ok( ! preg_match( $vendor, $html ) && ! $leaks( $html ), "$why: no tracker code and no id in the page" );
	ok( array( 'ga4' => '', 'ads' => '', 'lead' => '', 'signup' => '' ) === envision_gtag_ids() && '' === envision_meta_pixel_id() && '' === envision_openai_pixel_id(), "$why: no id resolves" );
	ok( array( 'ga' => false, 'ad' => false ) === envision_gtag_destinations( 'generate_lead', array( 'lead_type' => 'trade_enquiry' ) ) && ! envision_meta_pixel_should_print_events(), "$why: no event destination" );
	ok( array() === apply_filters( 'exsel_consent_categories_in_use', array() ) && ! exsel_consent_has_meta(), "$why: no consent category from the trackers" );
};

/* no Host: web requests fail closed; system cron trusts the primary home URL */
$server = $_SERVER;
store( 'https://envision-connect.com', $main );
$_SERVER['REMOTE_ADDR'] = '192.0.2.1';
unset( $_SERVER['HTTP_HOST'] );
ok( '' === envision_store_host(), 'web request, Host unset: no store host' );
$silent( 'web request, Host unset' );
$_SERVER['HTTP_HOST'] = '';
ok( '' === envision_store_host(), 'web request, Host empty: no store host' );
$silent( 'web request, Host empty' );
unset( $_SERVER['HTTP_HOST'], $_SERVER['REMOTE_ADDR'] );
ok( 'envision-connect.com' === envision_store_host(), 'system cron, Host unset: trusts primary home' );
$html = $page();
ok( false !== strpos( $html, 'G-MAINSITE01' ) && false !== strpos( $html, 'AW-111111111' ) && false !== strpos( $html, "fbq('init', '3333333333333333')" ) && false !== strpos( $html, 'MainOpenAiPixel12345' ), 'system cron, Host unset: primary plain options fire' );
ok( array( 'ga' => true, 'ad' => true ) === envision_gtag_destinations( 'generate_lead', array( 'lead_type' => 'trade_enquiry' ) ) && envision_meta_pixel_should_print_events(), 'system cron, Host unset: primary event destinations resolve' );
$_SERVER = $server;

/* copied database */
foreach ( array( 'https://envisionconnect.shop', 'https://shop.envision-connect.com', 'https://envision-connect.com.evil.example', 'http://127.0.0.1:8090', '' ) as $home ) {
	store( $home, $main );
	$silent( "'$home', options copied from the main site" );
}
$clone = 'https://envisionconnect.shop';
store( $clone );
$silent( 'clone, no options' );
store( $clone, $bind( 'envision-connect.com', $main ) );
$silent( 'clone, options bound to the main host' );
store( $clone, $bind( '', $main ) );
$silent( 'clone, empty host binding' );
store( '', $bind( '', $main ) );
$silent( 'no home host, empty binding' );

/* the clone's own, bound to its host */
$own = array(
	'envision_gtag_ga4'        => 'G-CLONE00001',
	'envision_gtag_ads'        => 'AW-222222222',
	'envision_gtag_ads_lead'   => 'CloneLeadLabel',
	'envision_gtag_ads_signup' => 'CloneSignupLabel',
	'envision_meta_pixel_id'   => '4444444444444444',
	'envision_openai_pixel_id' => 'CloneOpenAiPixel1234',
);
store( $clone, $bind( 'EnvisionConnect.shop', $own ) );
$html = $page();
ok( false === strpos( $html, 'googletagmanager' ) && false === strpos( $html, 'fbevents' ) && false === strpos( $html, 'fbq(' ) && false === strpos( $html, 'oaiq' ), 'clone, own bound ids: nothing prints' );
ok( '' === envision_meta_pixel_id() && '' === envision_openai_pixel_id() && ! exsel_consent_has_meta() && ! $leaks( $html ), 'clone, own bound ids: no id, no Meta loader' );
ok( array( 'ga' => false, 'ad' => false ) === envision_gtag_destinations( 'generate_lead', array( 'lead_type' => 'trade_enquiry' ) ), 'clone, own bound ids: events have no destination' );

/* one binding unlocks only its own value */
store( $clone, array_merge( $main, array( 'envision_gtag_ga4' => 'envisionconnect.shop=G-CLONE00001' ) ) );
$html = $page();
ok( false === strpos( $html, 'googletagmanager' ) && false === strpos( $html, 'fbevents' ) && false === strpos( $html, 'fbq(' ) && false === strpos( $html, 'oaiq' ) && ! $leaks( $html ), 'clone, one bound value: nothing prints' );

/* primary: plain values as before, bound values only for its own host */
foreach ( array( 'https://envision-connect.com', 'https://www.envision-connect.com' ) as $home ) {
	store( $home, $main );
	$html = $page();
	ok( false !== strpos( $html, 'G-MAINSITE01' ) && false !== strpos( $html, 'AW-111111111' ) && false !== strpos( $html, "fbq('init', '3333333333333333')" ) && false !== strpos( $html, 'MainOpenAiPixel12345' ), "$home: plain options fire" );
	ok( false !== strpos( $html, 'if(1){w.xsLoadFbq=function' ), "$home: Meta consent loader present" );
}
store( 'https://envision-connect.com' );
$html = $page();
ok( false !== strpos( $html, "fbq('init', '" . ENVISION_META_PIXEL_ID . "')" ) && false !== strpos( $html, ENVISION_OPENAI_PIXEL_ID ) && false === strpos( $html, 'googletagmanager' ), 'primary, no options: built-in pixels, no Google tag' );
$_SERVER['HTTP_HOST'] = 'clone.example';
ok( '' === envision_store_value( 'envision_meta_pixel_id' ) && '' === envision_meta_pixel_id() && '' === envision_openai_pixel_id(), 'copied home URL served on another host: nothing' );
$_SERVER['HTTP_HOST'] = 'www.envision-connect.com:443';
ok( ENVISION_META_PIXEL_ID === envision_meta_pixel_id(), 'primary served with www and port: built-in id' );
unset( $_SERVER['HTTP_HOST'] );
store( 'https://envision-connect.com', $bind( 'envisionconnect.shop', $own ) );
$html = $page();
ok( false === strpos( $html, 'CLONE' ) && false === strpos( $html, '4444444444444444' ), 'primary ignores another host\'s bound values' );

/* the three mu-plugins deploy separately, so each carries the same helper */
$copies = array();
foreach ( array( 'envision-google-tag.php', 'envision-meta-pixel.php', 'envision-openai-pixel.php' ) as $f ) {
	preg_match( '/^if \( ! function_exists\( \'envision_store_value\' \) \) \{.*?^\}/ms', str_replace( "\r", '', (string) file_get_contents( $mu . $f ) ), $m );
	$copies[] = $m[0] ?? $f;
}
ok( 1 === count( array_unique( $copies ) ), 'envision_store_value is identical in all three plugins' );

echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . "/$n\n";
exit( $fails ? 1 : 0 );
