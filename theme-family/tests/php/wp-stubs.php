<?php
/**
 * Minimal WordPress stand-ins so the real parent theme, family layer, child templates and bridge
 * plugin code load and render under the PHP CLI. Behaviour that matters (hooks, filters, escaping,
 * theme_mod filters, template lookup) is implemented, not faked as no-ops. This is NOT a
 * WordPress runtime; see docs/TEST-RESULTS.md for what still needs one.
 */
define( 'ABSPATH', sys_get_temp_dir() . '/t2x-wp-' . getmypid() . '/public/' );
define( 'DAY_IN_SECONDS', 86400 );
define( 'HOUR_IN_SECONDS', 3600 );
define( 'OBJECT', 'OBJECT' );
define( 'ARRAY_A', 'ARRAY_A' );
define( 'ARRAY_N', 'ARRAY_N' );
define( 'MINUTE_IN_SECONDS', 60 );
define( 'WEEK_IN_SECONDS', 604800 );
define( 'MONTH_IN_SECONDS', 2592000 );
define( 'YEAR_IN_SECONDS', 31536000 );
$GLOBALS['t2x_hooks']   = array();
$GLOBALS['t2x_support'] = array();
$GLOBALS['t2x_state']   = array( 'user' => 0, 'can' => array(), 'meta' => array(), 'transients' => array(), 'options' => array(), 'pages' => array(), 'request_uri' => '/', 'post_name' => '', 'front' => false, 'env' => 'staging' );

function add_filter( $tag, $cb, $prio = 10, $args = 1 ) { $GLOBALS['t2x_hooks'][ $tag ][ $prio ][] = array( $cb, $args ); return true; }
function add_action( $tag, $cb, $prio = 10, $args = 1 ) { return add_filter( $tag, $cb, $prio, $args ); }
function remove_filter( $tag, $cb, $prio = 10 ) { foreach ( $GLOBALS['t2x_hooks'][ $tag ][ $prio ] ?? array() as $i => $c ) { if ( $c[0] === $cb ) { unset( $GLOBALS['t2x_hooks'][ $tag ][ $prio ][ $i ] ); return true; } } return false; }
function remove_action( $tag, $cb, $prio = 10 ) { return remove_filter( $tag, $cb, $prio ); }
function has_filter( $tag, $cb = false ) { return ! empty( $GLOBALS['t2x_hooks'][ $tag ] ); }
function has_action( $tag, $cb = false ) { return has_filter( $tag, $cb ); }
function apply_filters( $tag, $value, ...$rest ) {
	if ( empty( $GLOBALS['t2x_hooks'][ $tag ] ) ) { return $value; }
	ksort( $GLOBALS['t2x_hooks'][ $tag ] );
	foreach ( $GLOBALS['t2x_hooks'][ $tag ] as $cbs ) {
		foreach ( $cbs as $c ) { $value = call_user_func_array( $c[0], array_slice( array_merge( array( $value ), $rest ), 0, max( 1, $c[1] ) ) ); }
	}
	return $value;
}
function do_action( $tag, ...$args ) {
	if ( empty( $GLOBALS['t2x_hooks'][ $tag ] ) ) { return; }
	ksort( $GLOBALS['t2x_hooks'][ $tag ] );
	foreach ( $GLOBALS['t2x_hooks'][ $tag ] as $cbs ) { foreach ( $cbs as $c ) { call_user_func_array( $c[0], array_slice( $args, 0, $c[1] ) ); } }
}
function add_theme_support( $f, ...$a ) { $GLOBALS['t2x_support'][ $f ] = true; }
function remove_theme_support( $f ) { unset( $GLOBALS['t2x_support'][ $f ] ); }
function current_theme_supports( $f ) { return ! empty( $GLOBALS['t2x_support'][ $f ] ); }
$GLOBALS['t2x_shortcodes'] = array();
function add_shortcode( $t, $c ) { $GLOBALS['t2x_shortcodes'][ $t ] = $c; }
function get_stylesheet_uri() { return get_stylesheet_directory_uri() . '/style.css'; }
function shortcode_atts( $d, $a ) { return array_merge( $d, (array) $a ); }
function do_shortcode( $content ) {
	return preg_replace_callback( '/\[([a-z0-9_-]+)([^\]]*)\]/', static function ( $m ) {
		if ( ! isset( $GLOBALS['t2x_shortcodes'][ $m[1] ] ) ) { return $m[0]; }
		preg_match_all( '/(\w+)="([^"]*)"/', $m[2], $kv, PREG_SET_ORDER );
		$atts = array(); foreach ( $kv as $p ) { $atts[ $p[1] ] = $p[2]; }
		return (string) call_user_func( $GLOBALS['t2x_shortcodes'][ $m[1] ], $atts );
	}, (string) $content );
}
function checked( $a, $b = true, $echo = true ) { $o = ( (string) $a === (string) $b ) ? ' checked=\'checked\'' : ''; if ( $echo ) { echo $o; } return $o; }
function selected( $a, $b = true, $echo = true ) { $o = ( (string) $a === (string) $b ) ? ' selected=\'selected\'' : ''; if ( $echo ) { echo $o; } return $o; }
function get_template() { return basename( T2X_TEST_PARENT ); }
function plugins_url( $p = '', $f = '' ) { return 'https://example.test/wp-content/plugins/x/' . $p; }
function wp_rand( $a = 0, $b = 0 ) { return 4242; }
function get_stylesheet() { return basename( T2X_TEST_CHILD ); }
function get_stylesheet_directory() { return T2X_TEST_CHILD; }
function get_template_directory() { return T2X_TEST_PARENT; }
function get_template_directory_uri() { return 'https://example.test/wp-content/themes/theme2exsel'; }
function get_stylesheet_directory_uri() { return 'https://example.test/wp-content/themes/' . get_stylesheet(); }
function locate_template( $names ) { foreach ( (array) $names as $n ) { foreach ( array( T2X_TEST_CHILD, T2X_TEST_PARENT ) as $d ) { if ( is_file( "$d/$n" ) ) { return "$d/$n"; } } } return ''; }
function get_template_part( $slug, $name = null ) { $f = locate_template( array( $name ? "$slug-$name.php" : "$slug.php" ) ); if ( $f ) { require $f; } }
function get_header() { require locate_template( 'header.php' ); }
function get_footer() { require locate_template( 'footer.php' ); }
function __( $s, $d = '' ) { return $s; }
function _x( $s, $c, $d = '' ) { return $s; }
function _e( $s, $d = '' ) { echo $s; }
function _n( $a, $b, $n, $d = '' ) { return 1 === (int) $n ? $a : $b; }
function esc_html__( $s, $d = '' ) { return esc_html( $s ); }
function esc_attr__( $s, $d = '' ) { return esc_attr( $s ); }
function esc_html_e( $s, $d = '' ) { echo esc_html( $s ); }
function esc_attr_e( $s, $d = '' ) { echo esc_attr( $s ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_textarea( $s ) { return esc_html( $s ); }
function esc_url( $u, $p = null ) { $u = (string) $u; if ( '' === $u ) { return ''; } if ( preg_match( '#^(javascript|data|vbscript):#i', $u ) ) { return ''; } return htmlspecialchars( $u, ENT_QUOTES, 'UTF-8' ); }
function esc_url_raw( $u, $p = null ) { return (string) $u; }
function sanitize_key( $k ) { return preg_replace( '/[^a-z0-9_\-]/', '', strtolower( (string) $k ) ); }
function sanitize_title( $t ) { return trim( preg_replace( '/[^a-z0-9]+/', '-', strtolower( (string) $t ) ), '-' ); }
function sanitize_html_class( $c ) { return preg_replace( '/[^A-Za-z0-9_-]/', '', (string) $c ); }
function sanitize_text_field( $s ) { return trim( strip_tags( (string) $s ) ); }
function sanitize_textarea_field( $s ) { return trim( strip_tags( (string) $s ) ); }
function sanitize_file_name( $s ) { return preg_replace( '/[^A-Za-z0-9._-]/', '', (string) $s ); }
function wp_unslash( $s ) { return $s; }
function wp_strip_all_tags( $s ) { return trim( strip_tags( (string) $s ) ); }
function wp_kses_post( $s ) { return (string) $s; }
function wp_json_encode( $d, $f = 0 ) { return json_encode( $d, $f ); }
function wp_parse_args( $a, $d = array() ) { return array_merge( $d, (array) $a ); }
function wp_parse_url( $u, $c = -1 ) { return parse_url( (string) $u, $c ); }
function home_url( $p = '' ) { return 'https://' . ( $GLOBALS['t2x_host'] ?? 'example.test' ) . ( $p ? '/' . ltrim( $p, '/' ) : '/' ); }
function site_url( $p = '' ) { return home_url( $p ); }
function rest_url( $p = '' ) { return 'https://example.test/wp-json/' . ltrim( $p, '/' ); }
function add_query_arg( $k, $v = null, $u = null ) { if ( is_array( $k ) ) { $u = $v; $q = $k; } else { $q = array( $k => $v ); } $u = $u ?? $GLOBALS['t2x_state']['request_uri']; return $u . ( false === strpos( $u, '?' ) ? '?' : '&' ) . http_build_query( $q ); }
function get_page_by_path( $p ) { return in_array( $p, $GLOBALS['t2x_state']['pages'], true ) ? (object) array( 'ID' => crc32( $p ), 'post_name' => $p, 'post_status' => 'publish' ) : null; }
function get_permalink( $p = 0 ) { return is_object( $p ) ? home_url( '/' . $p->post_name . '/' ) : home_url( '/?p=' . (int) $p ); }
function get_post_field( $f, $id ) { return $GLOBALS['t2x_state']['post_name']; }
function get_queried_object_id() { return 1; }
function get_queried_object() { return null; }
function get_search_query() { return ''; }
function is_user_logged_in() { return $GLOBALS['t2x_state']['user'] > 0; }
function get_current_user_id() { return $GLOBALS['t2x_state']['user']; }
function wp_get_current_user() { return (object) array( 'ID' => $GLOBALS['t2x_state']['user'], 'display_name' => 'Test User' ); }
function current_user_can( $cap ) { return in_array( $cap, $GLOBALS['t2x_state']['can'], true ); }
function get_user_meta( $u, $k, $s = false ) { return $GLOBALS['t2x_state']['meta'][ $u ][ $k ] ?? ''; }
function update_user_meta( $u, $k, $v ) { $GLOBALS['t2x_state']['meta'][ $u ][ $k ] = $v; return true; }
function get_theme_mods() { return (array) get_option( 'theme_mods_' . get_stylesheet() ); }
function get_theme_mod( $k, $d = false ) { $m = get_theme_mods(); return apply_filters( 'theme_mod_' . $k, array_key_exists( $k, $m ) ? $m[ $k ] : $d ); }
function get_option( $k, $d = false ) { return array_key_exists( $k, $GLOBALS['t2x_state']['options'] ) ? apply_filters( 'option_' . $k, $GLOBALS['t2x_state']['options'][ $k ] ) : apply_filters( 'default_option_' . $k, $d ); }
function esc_js( $s ) { return addslashes( htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ) ); }
function content_url( $p = '' ) { return 'https://' . ( $GLOBALS['t2x_host'] ?? 'example.test' ) . '/wp-content/' . ltrim( $p, '/' ); }
function update_option( $k, $v, $a = null ) { $GLOBALS['t2x_state']['options'][ $k ] = $v; return true; }
function add_option( $k, $v = '', $d = '', $a = null ) { if ( array_key_exists( $k, $GLOBALS['t2x_state']['options'] ) ) { return false; } $GLOBALS['t2x_state']['options'][ $k ] = $v; return true; }
function delete_option( $k ) { unset( $GLOBALS['t2x_state']['options'][ $k ] ); return true; }
@mkdir( ABSPATH . 'wp-admin/includes', 0777, true );
file_put_contents( ABSPATH . 'wp-admin/includes/upgrade.php', "<?php\nif ( ! function_exists( 'dbDelta' ) ) { function dbDelta( \$q ) { \$GLOBALS['t2x_dbdelta'][] = \$q; return array(); } }\n" );
function get_transient( $k ) { return $GLOBALS['t2x_state']['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t = 0 ) { $GLOBALS['t2x_state']['transients'][ $k ] = $v; return true; }
function wp_date( $f, $t = null ) { return gmdate( $f, $t ?? 1765670400 ); }
function wp_create_nonce( $a = -1 ) { return 'nonce-' . md5( $a . '|' . $GLOBALS['t2x_state']['user'] ); }
function wp_verify_nonce( $n, $a = -1 ) { return hash_equals( wp_create_nonce( $a ), (string) $n ) ? 1 : false; }
function wp_salt( $s = 'auth' ) { return 'test-salt-' . $s; }
function wp_get_environment_type() { return $GLOBALS['t2x_state']['env']; }
function is_front_page() { return $GLOBALS['t2x_state']['front']; }
function is_search() { return false; }
function is_page( $p = '' ) { return ! $GLOBALS['t2x_state']['front']; }
function is_singular( $t = '' ) { return false; }
function is_404() { return false; }
function is_admin() { return false; }
function is_rtl() { return false; }
function get_nav_menu_locations() { return array(); }
function get_header_image() { return ''; }
function is_active_sidebar( $s ) { return false; }
function get_bloginfo( $s = '' ) { return 'Test site'; }
function bloginfo( $s = '' ) { echo 'charset' === $s ? 'UTF-8' : 'Test site'; }
function language_attributes() { echo apply_filters( 'language_attributes', 'lang="en-US"' ); }
function body_class( $c = '' ) { echo 'class="' . esc_attr( implode( ' ', apply_filters( 'body_class', array() ) ) ) . '"'; }
function get_body_class() { return apply_filters( 'body_class', array() ); }
function wp_head() { do_action( 'wp_head' ); }
function wp_body_open() { do_action( 'wp_body_open' ); }
function wp_footer() { do_action( 'wp_footer' ); }
function wp_enqueue_style( $h, $src = '', $d = array(), $v = false ) { $GLOBALS['t2x_state']['styles'][ $h ] = $src; }
function wp_enqueue_script( $h, $src = '', $d = array(), $v = false, $a = array() ) { $GLOBALS['t2x_state']['scripts'][ $h ] = $src; }
function load_theme_textdomain() { return true; }
function add_editor_style() {}
function register_nav_menus() {}
function register_sidebar() {}
function sanitize_hex_color( $c ) { return $c; }
function absint( $n ) { return abs( (int) $n ); }
function number_format_i18n( $n, $d = 0 ) { return number_format( (float) $n, $d ); }
function trailingslashit( $s ) { return rtrim( $s, '/' ) . '/'; }
function is_wp_error( $x ) { return $x instanceof WP_Error; }
class WP_Error { public $code; public function __construct( $c = '', $m = '' ) { $this->code = $c; } }
class Walker {}
class Walker_Category extends Walker {}
class WP_REST_Response { public $data; public $status; public function __construct( $d = null, $s = 200 ) { $this->data = $d; $this->status = $s; } }
function untrailingslashit( $s ) { return rtrim( (string) $s, '/' ); }
function sanitize_email( $e ) { return trim( (string) $e ); }
function is_email( $e ) { return false !== filter_var( (string) $e, FILTER_VALIDATE_EMAIL ) ? $e : false; }
function wp_upload_dir() { return array( 'basedir' => sys_get_temp_dir() . '/t2xb-test-uploads', 'baseurl' => 'https://example.test/wp-content/uploads' ); }
function wp_login_url( $r = '' ) { return home_url( '/wp-login.php' ); }
function wp_get_document_title() { return 'Test'; }
function is_archive() { return false; }
if ( ! function_exists( 'get_post_meta' ) && empty( $GLOBALS['t2x_rest_harness'] ) ) {
	function get_post_meta( $id, $k = '', $s = false ) { return $GLOBALS['t2x_postmeta'][ (int) $id ][ $k ] ?? ''; }
}
function __return_false() { return false; }
function __return_true() { return true; }
function __return_empty_array() { return array(); }
$GLOBALS['t2x_loop'] = 0;
function have_posts() { return 0 === $GLOBALS['t2x_loop']; }
function the_post() { $GLOBALS['t2x_loop']++; }
function get_the_ID() { return 1; }
function the_ID() { echo 1; }
function get_the_title( $p = 0 ) { return 'About us'; }
function get_the_content() { return '<p>Page body.</p>'; }
function post_class( $c = '' ) { echo 'class="' . esc_attr( implode( ' ', apply_filters( 'post_class', array( 'page', 'type-page' ) ) ) ) . '"'; }
function comments_open() { return false; }
function get_comments_number() { return 0; }
function wp_link_pages( $a = array() ) {}
function get_the_date( $f = '', $p = null ) { return '2026-12-14'; }
function admin_url( $p = '' ) { return 'https://example.test/wp-admin/' . ltrim( $p, '/' ); }
function wp_nonce_url( $u, $a = -1 ) { return $u . '&_wpnonce=' . wp_create_nonce( $a ); }
function wp_mkdir_p( $d ) { return is_dir( $d ) || mkdir( $d, 0700, true ); }
function get_posts( $a = array() ) { return array(); }
function is_home() { return false; }
if ( empty( $GLOBALS['t2x_rest_harness'] ) ) {
	function wp_insert_post( $a, $e = false ) { $GLOBALS['t2x_inserted'][] = $a; return 1000 + count( $GLOBALS['t2x_inserted'] ); }
	$GLOBALS['wpdb'] = $GLOBALS['wpdb'] ?? new class() {
		public $prefix = 'wp_'; public $options = 'wp_options'; public $postmeta = 'wp_postmeta'; public $posts = 'wp_posts';
		public function prepare( $q, ...$a ) { return $q; }
		public function query( $q ) { return false; }
		public function get_var( $q ) { return null; }
		public function get_col( $q ) { return array(); }
		public function get_results( $q, $o = 'OBJECT' ) { return array(); }
		public function get_charset_collate() { return ''; }
		public function esc_like( $s ) { return $s; }
	};
}
require __DIR__ . '/wp-autostubs.php';
