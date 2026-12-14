<?php
/**
 * WordPress + WooCommerce stubs for the theme2exsel smoke test (package_theme.py).
 *
 * Not shipped in the theme. Every function here is a real WordPress / WooCommerce API name the
 * theme calls; each returns a plausible value so a template can be included and rendered end to
 * end without WordPress. A call to a function that is NOT defined here, in the theme or in PHP
 * itself is a fatal "Call to undefined function" - that is the typo the smoke test exists to
 * catch. Hooks are real enough to run: add_action/add_filter store callbacks; do_action,
 * apply_filters, wp_head(), wp_footer() and wp_body_open() run them in priority order.
 *
 * Context: $GLOBALS['__t2x_ctx'] (flags for the conditional tags), $GLOBALS['__t2x_mods']
 * (theme_mod overrides), $GLOBALS['__t2x_loop'] (how many posts the main loop yields).
 */

define( 'ABSPATH', __DIR__ . '/' );
define( 'HOUR_IN_SECONDS', 3600 );
define( 'T2X_STUB_HOME', 'https://example.test' );

$GLOBALS['__t2x_hooks'] = array();
$GLOBALS['__t2x_ctx']   = isset( $GLOBALS['__t2x_ctx'] ) ? $GLOBALS['__t2x_ctx'] : array();
$GLOBALS['__t2x_mods']  = isset( $GLOBALS['__t2x_mods'] ) ? $GLOBALS['__t2x_mods'] : array();

function __t2x( $flag ) {
	return ! empty( $GLOBALS['__t2x_ctx'][ $flag ] );
}

// ---- hooks ----------------------------------------------------------------------------
function add_filter( $tag, $cb, $prio = 10, $args = 1 ) {
	$GLOBALS['__t2x_hooks'][ $tag ][ $prio ][] = array( $cb, $args );
	return true;
}
function add_action( $tag, $cb, $prio = 10, $args = 1 ) {
	return add_filter( $tag, $cb, $prio, $args );
}
function remove_action( $tag, $cb, $prio = 10 ) {
	if ( empty( $GLOBALS['__t2x_hooks'][ $tag ][ $prio ] ) ) {
		return false;
	}
	foreach ( $GLOBALS['__t2x_hooks'][ $tag ][ $prio ] as $i => $h ) {
		if ( $h[0] === $cb ) {
			unset( $GLOBALS['__t2x_hooks'][ $tag ][ $prio ][ $i ] );
		}
	}
	return true;
}
function apply_filters( $tag, $value, ...$rest ) {
	if ( empty( $GLOBALS['__t2x_hooks'][ $tag ] ) ) {
		return $value;
	}
	$hooks = $GLOBALS['__t2x_hooks'][ $tag ];
	ksort( $hooks );
	foreach ( $hooks as $list ) {
		foreach ( $list as $h ) {
			$value = call_user_func_array( $h[0], array_slice( array_merge( array( $value ), $rest ), 0, max( 1, (int) $h[1] ) ) );
		}
	}
	return $value;
}
function do_action( $tag, ...$args ) {
	if ( empty( $GLOBALS['__t2x_hooks'][ $tag ] ) ) {
		return;
	}
	$hooks = $GLOBALS['__t2x_hooks'][ $tag ];
	ksort( $hooks );
	foreach ( $hooks as $list ) {
		foreach ( $list as $h ) {
			call_user_func_array( $h[0], array_slice( $args, 0, (int) $h[1] ) );
		}
	}
}
function __return_empty_string() {
	return '';
}
function __return_empty_array() {
	return array();
}
function wp_head() {
	do_action( 'wp_head' );
}
function wp_footer() {
	do_action( 'wp_footer' );
}
function wp_body_open() {
	do_action( 'wp_body_open' );
}

// ---- i18n + escaping ------------------------------------------------------------------
function __( $s, $d = 'default' ) {
	return $s;
}
function _n( $s, $p, $n, $d = 'default' ) {
	return 1 === (int) $n ? $s : $p;
}
function _x( $s, $c, $d = 'default' ) {
	return $s;
}
function esc_html( $s ) {
	return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' );
}
function esc_attr( $s ) {
	return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' );
}
function esc_html__( $s, $d = 'default' ) {
	return esc_html( $s );
}
function esc_attr__( $s, $d = 'default' ) {
	return esc_attr( $s );
}
function esc_html_e( $s, $d = 'default' ) {
	echo esc_html( $s );
}
function esc_attr_e( $s, $d = 'default' ) {
	echo esc_attr( $s );
}
function esc_url( $u, $protocols = null ) {
	return htmlspecialchars( (string) $u, ENT_QUOTES, 'UTF-8' );
}
function esc_url_raw( $u, $protocols = null ) {
	return (string) $u;
}
function wp_kses_post( $s ) {
	return (string) $s;
}
function wp_kses( $s, $allowed_html, $allowed_protocols = array() ) {
	return (string) $s;
}
function wp_strip_all_tags( $s ) {
	return trim( strip_tags( (string) $s ) );
}
function wp_unslash( $v ) {
	return $v;
}
function sanitize_key( $k ) {
	return strtolower( preg_replace( '/[^a-z0-9_\-]/i', '', (string) $k ) );
}
function sanitize_text_field( $s ) {
	return trim( strip_tags( (string) $s ) );
}
function sanitize_title( $s ) {
	return strtolower( preg_replace( '/[^a-z0-9]+/i', '-', (string) $s ) );
}
function sanitize_email( $s ) {
	return filter_var( (string) $s, FILTER_VALIDATE_EMAIL ) ? (string) $s : '';
}
function absint( $n ) {
	return abs( (int) $n );
}
function wp_json_encode( $v, $flags = 0 ) {
	return json_encode( $v, $flags );
}
function wp_parse_url( $u, $c = -1 ) {
	return parse_url( (string) $u, $c );
}
function untrailingslashit( $value ) { return rtrim( (string) $value, '/\\' ); }
function wp_create_nonce( $action = -1 ) { return 'stub-nonce-' . substr( md5( (string) $action ), 0, 10 ); }
function add_query_arg( $args, $url = '' ) {
	$q = http_build_query( (array) $args );
	return $url . ( false === strpos( (string) $url, '?' ) ? '?' : '&' ) . $q;
}
function wp_parse_args( $args, $defaults = array() ) {
	return array_merge( $defaults, (array) $args );
}
function wp_list_pluck( $list, $field ) {
	return array_column( $list, $field );
}
function wp_rand( $a = 0, $b = 999 ) {
	return mt_rand( $a, $b );
}
function wp_trim_words( $s, $n = 55, $more = '...' ) {
	$w = preg_split( '/\s+/', trim( (string) $s ) );
	return count( $w ) > $n ? implode( ' ', array_slice( $w, 0, $n ) ) . $more : (string) $s;
}
function wp_date( $f, $ts = null ) {
	return date( $f, $ts ? $ts : time() );
}
function number_format_i18n( $n, $d = 0 ) {
	return number_format( (float) $n, $d );
}
function selected( $a, $b, $echo = true ) {
	$r = ( (string) $a === (string) $b ) ? ' selected="selected"' : '';
	if ( $echo ) {
		echo $r;
	}
	return $r;
}
if ( ! function_exists( 'mb_substr' ) ) {
	function mb_substr( $s, $start, $len = null, $enc = null ) { // WordPress ships the same compat shim.
		return null === $len ? substr( (string) $s, $start ) : substr( (string) $s, $start, $len );
	}
}

// ---- cron (the theme schedules its daily search-index rebuild on init) --------------------
function wp_next_scheduled( $hook, $args = array() ) {
	return time() + 3600;
}
function wp_schedule_event( $ts, $rec, $hook, $args = array(), $wp_error = false ) {
	return true;
}
function wp_clear_scheduled_hook( $hook, $args = array(), $wp_error = false ) {
	return 0;
}

// ---- options, mods, transients ----------------------------------------------------------
function get_option( $k, $d = false ) {
	$o = array(
		'woocommerce_tax_display_cart' => __t2x( 'excl' ) ? 'excl' : 'incl',
		'woocommerce_tax_display_shop' => __t2x( 'excl' ) ? 'excl' : 'incl',
		'thread_comments'              => 0,
		'theme2exsel_cache_ver'        => 1,
		'default_product_cat'          => 0,
		'admin_email'                  => __t2x( 'no_email' ) ? 'not-an-address' : 'trade@example.test',
	);
	return array_key_exists( $k, $o ) ? $o[ $k ] : $d;
}
function update_option( $k, $v, $autoload = null ) {
	return true;
}
function delete_option( $k ) {
	return true;
}
function is_email( $e ) {
	return filter_var( (string) $e, FILTER_VALIDATE_EMAIL ) ? (string) $e : false;
}
function current_user_can( $cap ) {
	return __t2x( 'admin' );
}
function get_theme_mod( $k, $d = false ) {
	return array_key_exists( $k, $GLOBALS['__t2x_mods'] ) ? $GLOBALS['__t2x_mods'][ $k ] : $d;
}
function get_transient( $k ) {
	return false;
}
function set_transient( $k, $v, $e = 0 ) {
	return true;
}

// ---- site ---------------------------------------------------------------------------------
function home_url( $path = '' ) {
	return T2X_STUB_HOME . ( '' !== $path ? '/' . ltrim( $path, '/' ) : '' );
}
function rest_url( $p = '' ) {
	return home_url( '/wp-json/' . ltrim( $p, '/' ) );
}
function get_bloginfo( $k = 'name' ) {
	$m = array( 'name' => 'Example Trade', 'description' => 'Trade supplies', 'language' => 'en-GB', 'charset' => 'UTF-8' );
	return isset( $m[ $k ] ) ? $m[ $k ] : '';
}
function bloginfo( $k = 'name' ) {
	echo esc_html( get_bloginfo( $k ) );
}
function language_attributes() {
	echo 'lang="en-GB"';
}
function body_class( $c = '' ) {
	echo 'class="stub ' . esc_attr( is_array( $c ) ? implode( ' ', $c ) : $c ) . '"';
}
function post_class( $c = '' ) {
	echo 'class="post ' . esc_attr( is_array( $c ) ? implode( ' ', $c ) : $c ) . '"';
}
function get_template_directory() {
	return T2X_THEME;
}
function get_template_directory_uri() {
	return home_url( '/wp-content/themes/theme2exsel' );
}
function load_theme_textdomain( $d, $p = '' ) {
	return true;
}
function add_theme_support( ...$a ) {
	$GLOBALS['__t2x_supports'][ $a[0] ] = true;
}
function add_editor_style( $stylesheet = 'editor-style.css' ) {
}
function remove_theme_support( $f ) {
	unset( $GLOBALS['__t2x_supports'][ $f ] );
}
function register_nav_menus( $m ) {
	$GLOBALS['__t2x_menus'] = $m;
}
function register_sidebar( $args ) {
	return isset( $args['id'] ) ? $args['id'] : '';
}
function is_active_sidebar( $id ) {
	return false;
}
function dynamic_sidebar( $id ) {
	return false;
}
function get_header_image() {
	return false;
}
function register_block_style( $block, $args ) {
	return true;
}
function register_block_pattern( $name, $args ) {
	return true;
}
function unregister_widget( $w ) {
}
function wp_enqueue_style( $h, $src = '', $deps = array(), $ver = false, $media = 'all' ) {
	$GLOBALS['__t2x_enqueued'][] = $src;
}
function wp_enqueue_script( $h, $src = '', $deps = array(), $ver = false, $args = array() ) {
	$GLOBALS['__t2x_enqueued'][] = $src;
}
function locate_template( $names, $load = false ) {
	foreach ( (array) $names as $n ) {
		if ( file_exists( T2X_THEME . '/' . $n ) ) {
			return T2X_THEME . '/' . $n;
		}
	}
	return '';
}
function get_header( $name = null ) {
	require T2X_THEME . '/header.php';
}
function get_footer( $name = null ) {
	require T2X_THEME . '/footer.php';
}
function get_template_part( $slug, $name = null ) {
	require T2X_THEME . '/' . $slug . ( $name ? '-' . $name : '' ) . '.php';
}
function get_search_form( $args = array() ) {
	require T2X_THEME . '/searchform.php';
}
function get_search_query( $escaped = true ) {
	return isset( $GLOBALS['__t2x_ctx']['q'] ) ? (string) $GLOBALS['__t2x_ctx']['q'] : 'printer';
}
function get_page_template_slug( $p = null ) {
	return '';
}
function wp_login_url() {
	return home_url( '/wp-login.php' );
}
function get_privacy_policy_url() {
	return home_url( '/privacy-policy/' );
}
function is_user_logged_in() {
	return __t2x( 'logged_in' );
}
function wp_get_current_user() {
	return (object) array( 'display_name' => 'Alex Morgan' );
}
function wp_doing_ajax() {
	return false;
}
function wp_doing_cron() {
	return false;
}
function is_admin() {
	return false;
}
function get_nav_menu_locations() {
	return array();
}
function wp_get_nav_menu_items( $m ) {
	return array();
}
function wp_get_document_title() {
	return 'Stub title';
}
function wp_get_canonical_url( $p = null ) {
	return home_url( '/product/stub/' );
}
function wp_link_pages( $a = array() ) {
}
function the_posts_pagination( $a = array() ) {
}
function comments_template() {
	include THEME2EXSEL_DIR . '/comments.php';
}
function comments_number() {
	echo '1 Comment';
}
function have_comments() {
	return __t2x( 'comments' );
}
function wp_list_comments( $args = array() ) {
	echo '<li class="comment bypostauthor"><article class="comment-body">Stub comment</article></li>';
}
function the_comments_navigation() {
	echo '<nav class="comment-navigation">Comments navigation</nav>';
}
function comment_form( $args = array() ) {
	echo '<form class="comment-form"><input type="text"><button class="submit">Submit</button></form>';
}
function comments_open( $p = null ) {
	return __t2x( 'comments' );
}
function has_tag( $tag = '', $post = null ) {
	return false;
}
function the_tags( $before = '', $sep = '', $after = '' ) {
}
function get_comments_number( $p = 0 ) {
	return 0;
}
function post_password_required( $p = null ) {
	return false;
}
function get_the_password_form() {
	return '';
}
function do_shortcode( $s ) {
	return '<div class="woocommerce">' . esc_html( $s ) . '</div>';
}

// ---- conditional tags --------------------------------------------------------------------
function is_front_page() { return __t2x( 'front' ); }
function is_home() { return __t2x( 'home' ); }
function is_page( $p = '' ) { return __t2x( 'page' ); }
function is_singular( $t = '' ) { return __t2x( 'singular' ); }
function is_search() { return __t2x( 'search' ); }
function is_archive() { return __t2x( 'archive' ); }
function is_404() { return __t2x( '404' ); }
function is_category( $c = '' ) { return false; }
function is_tag( $t = '' ) { return false; }
function is_tax( $t = '', $term = '' ) { return __t2x( 'tax' ); }
function is_product() { return __t2x( 'product' ); }
function is_product_category( $t = '' ) { return __t2x( 'tax' ); }
function is_product_tag( $t = '' ) { return false; }
function is_product_taxonomy() { return __t2x( 'tax' ); }
function is_shop() { return __t2x( 'shop' ); }
function is_cart() { return __t2x( 'cart' ); }
function is_checkout() { return __t2x( 'checkout' ); }
function is_account_page() { return __t2x( 'account' ); }
function in_the_loop() { return ! empty( $GLOBALS['__t2x_in_loop'] ); }

// ---- posts, terms, loop -----------------------------------------------------------------
class WP_Error {
}
function is_wp_error( $x ) {
	return $x instanceof WP_Error;
}
class WP_Term {
	public $term_id;
	public $name;
	public $slug;
	public $count;
	public $parent = 0;
	public $taxonomy = 'product_cat';
	public $description = '';
	public $object_id   = 0;
	public function __construct( $id, $name, $count = 10, $parent = 0, $tax = 'product_cat' ) {
		$this->term_id  = $id;
		$this->name     = $name;
		$this->slug     = strtolower( preg_replace( '/[^a-z0-9]+/i', '-', $name ) );
		$this->count    = $count;
		$this->parent   = $parent;
		$this->taxonomy = $tax;
	}
}
class WP_Post {
	public $ID;
	public $post_type   = 'product';
	public $post_status = 'publish';
	public function __construct( $id, $type = 'product' ) {
		$this->ID        = $id;
		$this->post_type = $type;
	}
}
class WP_Query {
	public $posts         = array();
	public $found_posts   = 0;
	public $max_num_pages = 3;
	public $current_post  = -1;
	public $query_vars    = array( 'posts_per_page' => 48 );
	public function __construct( $args = array() ) {
		$n                 = isset( $args['posts_per_page'] ) && $args['posts_per_page'] > 0 ? min( 2, (int) $args['posts_per_page'] ) : 2;
		$this->posts       = range( 1, $n );
		$this->found_posts = 120;
	}
	public function get( $k ) {
		return isset( $this->query_vars[ $k ] ) ? $this->query_vars[ $k ] : '';
	}
	public function is_main_query() {
		return true;
	}
}
function get_terms( $args = array() ) {
	return array( new WP_Term( 11, 'Computers & Accessories', 400 ), new WP_Term( 12, 'Printers', 120, 11 ), new WP_Term( 13, 'Bulk Buy Deals', 20 ) );
}
function get_term( $id, $tax = '' ) {
	return new WP_Term( (int) $id, 'Term ' . (int) $id, 10, 0, $tax ? $tax : 'product_cat' );
}
function get_term_by( $f, $v, $tax ) {
	return new WP_Term( 21, (string) $v, 5, 0, $tax );
}
function get_term_link( $t, $tax = '' ) {
	return home_url( '/product-category/' . ( is_object( $t ) ? $t->slug : (string) $t ) . '/' );
}
function get_term_meta( $id, $k = '', $single = false ) {
	return 'thumbnail_id' === $k ? 7 : '';
}
function term_description( $id = 0, $tax = '' ) {
	return '<p>Trade department. Hurry, only 3 left!</p><p>Factual description.</p>';
}
function get_ancestors( $id, $obj = '', $type = '' ) {
	return array();
}
function get_taxonomy( $t ) {
	return (object) array( 'public' => true );
}
function taxonomy_exists( $t ) {
	return 'pa_brand' === $t;
}
function get_the_terms( $p, $tax ) {
	return array( new WP_Term( 12, 'Printers', 120, 11 ) );
}
function wp_get_object_terms( $ids, $tax, $args = array() ) {
	$t            = new WP_Term( 31, 'Acme', 5, 0, $tax );
	$t->object_id = 1;
	return array( $t );
}
function wp_list_categories( $args = array() ) {
	if ( isset( $args['walker'] ) && is_object( $args['walker'] ) ) {
		$out = '';
		$args['walker']->start_el( $out, new WP_Term( 12, 'Printers', 120, 11 ), 0, $args );
		$args['walker']->end_el( $out, new WP_Term( 12, 'Printers', 120, 11 ), 0, $args );
		echo $out;
	}
}
/**
 * WordPress core's Walker (walk, display_element, unset_children), reduced to what the theme's
 * category walker exercises; the logic follows wp-includes/class-wp-walker.php.
 */
class Walker {
	public $db_fields = array( 'parent' => 'parent', 'id' => 'term_id' );
	public $has_children;
	public function start_lvl( &$output, $depth = 0, $args = array() ) {}
	public function end_lvl( &$output, $depth = 0, $args = array() ) {}
	public function start_el( &$output, $data_object, $depth = 0, $args = array(), $current_object_id = 0 ) {}
	public function end_el( &$output, $data_object, $depth = 0, $args = array() ) {}
	public function display_element( $element, &$children_elements, $max_depth, $depth, $args, &$output ) {
		if ( ! $element ) {
			return;
		}
		$id_field           = $this->db_fields['id'];
		$id                 = $element->$id_field;
		$this->has_children = ! empty( $children_elements[ $id ] );
		$this->start_el( $output, $element, $depth, ...array_values( $args ) );
		if ( ( 0 == $max_depth || $max_depth > $depth + 1 ) && isset( $children_elements[ $id ] ) ) {
			foreach ( $children_elements[ $id ] as $child ) {
				if ( ! isset( $newlevel ) ) {
					$newlevel = true;
					$this->start_lvl( $output, $depth, ...array_values( $args ) );
				}
				$this->display_element( $child, $children_elements, $max_depth, $depth + 1, $args, $output );
			}
			unset( $children_elements[ $id ] );
		}
		if ( isset( $newlevel ) && $newlevel ) {
			$this->end_lvl( $output, $depth, ...array_values( $args ) );
		}
		$this->end_el( $output, $element, $depth, ...array_values( $args ) );
	}
	public function walk( $elements, $max_depth, ...$args ) {
		$output = '';
		$parent_field = $this->db_fields['parent'];
		$top = array();
		$children = array();
		foreach ( $elements as $e ) {
			if ( empty( $e->$parent_field ) ) {
				$top[] = $e;
			} else {
				$children[ $e->$parent_field ][] = $e;
			}
		}
		foreach ( $top as $e ) {
			$this->display_element( $e, $children, $max_depth, 0, $args, $output );
		}
		if ( ( 0 == $max_depth ) && count( $children ) > 0 ) {        // orphans are displayed regardless
			$empty = array();
			foreach ( $children as $orphans ) {
				foreach ( $orphans as $op ) {
					$this->display_element( $op, $empty, 1, 0, $args, $output );
				}
			}
		}
		return $output;
	}
	public function unset_children( $element, &$children_elements ) {
		if ( ! $element || ! $children_elements ) {
			return;
		}
		$id_field = $this->db_fields['id'];
		$id       = $element->$id_field;
		if ( ! empty( $children_elements[ $id ] ) && is_array( $children_elements[ $id ] ) ) {
			foreach ( (array) $children_elements[ $id ] as $child ) {
				$this->unset_children( $child, $children_elements );
			}
		}
		unset( $children_elements[ $id ] );
	}
}
class Walker_Category extends Walker {
}
function get_posts( $args = array() ) {
	return array( 1, 2 );
}
function get_page_by_path( $p ) {
	return new WP_Post( 99, 'page' );
}
function get_post( $p = 0 ) {
	return $p ? new WP_Post( (int) $p, 'page' ) : null;
}
function get_post_field( $field, $post_id = null ) {
	return 'post_content' === $field ? get_the_content() : '';
}
function get_permalink( $p = 0 ) {
	return home_url( '/product/stub-' . ( is_object( $p ) ? $p->ID : (int) $p ) . '/' );
}
function get_post_type( $p = null ) {
	return __t2x( 'product' ) || __t2x( 'tax' ) || __t2x( 'shop' ) || __t2x( 'search' ) ? 'product' : 'page';
}
function get_post_meta( $id, $k = '', $single = false ) {
	$m = array(
		'ff_specs'        => '[{"group":"Printing","specs":[{"name":"Print speed","value":"20 ppm"},{"name":"Price","value":"99"},{"name":"Colour","value":"Rated 4.5 stars"}]}]',
		'ff_documents'    => __t2x( 'ext_doc' ) ? '[{"label":"Datasheet","href":"https://manufacturer.example/datasheet.pdf","meta":"PDF"}]' : '[{"label":"Datasheet","href":"https://example.test/datasheet.pdf","meta":"PDF"}]',
		'ff_box_contents' => '["Printer","Power cable"]',
		'ff_reasons'      => '["Quiet. Prints quietly.","Save up to 70% on ink."]',
		// 2026-10-10 sections: each fixture carries a row the gate must refuse
		'ff_faq'          => '[{"q":"How big is it?","a":"It measures 30 cm by 20 cm."},{"q":"Is it a bargain?","a":"Now only £79, save 20% today."}]',
		'ff_videos'       => '[{"src":"https://manufacturer.example/overview.mp4","poster":"https://manufacturer.example/overview.png","title":"Product overview","lang":"EN"},{"src":"http://manufacturer.example/insecure.mp4","title":"Insecure copy","lang":"EN"},{"src":"https://manufacturer.example/presentation-fr.mp4","title":"Présentation","lang":"FR"}]',
		'ff_similar'      => '[{"ean":"5901234123457","why":"same category"},{"ean":"4006381333931","why":"also by Stub"}]',
		// only post 2 carries a GTIN listed in ff_similar; the second EAN has no published page
		'_global_unique_id' => 2 === (int) $id ? '5901234123457' : '',
	);
	return isset( $m[ $k ] ) ? $m[ $k ] : '';
}
function get_post_thumbnail_id( $p = null ) {
	return 7;
}
function has_post_thumbnail( $p = null ) {
	return true;
}
function the_post_thumbnail( $size = 'post-thumbnail', $attr = array() ) {
	echo '<img src="https://example.test/stub-photo.jpg" alt="Stub product">';
}
function get_queried_object() {
	return __t2x( 'tax' ) ? new WP_Term( 11, 'Computers & Accessories', 400 ) : null;
}
function get_queried_object_id() {
	return __t2x( 'tax' ) ? 11 : 1;
}
function get_query_var( $k, $d = '' ) {
	return 'paged' === $k ? ( isset( $GLOBALS['__t2x_ctx']['paged'] ) ? $GLOBALS['__t2x_ctx']['paged'] : 0 ) : $d;
}
function get_pagenum_link( $n = 1, $escape = true ) {
	return home_url( $n > 1 ? '/product-category/stub/page/' . $n . '/' : '/product-category/stub/' );
}
function have_posts() {
	global $wp_query;
	if ( $wp_query->current_post + 1 < count( $wp_query->posts ) ) {
		return true;
	}
	$GLOBALS['__t2x_in_loop'] = false;
	return false;
}
function the_post() {
	global $wp_query, $post, $product;
	$wp_query->current_post++;
	$GLOBALS['__t2x_in_loop'] = true;
	$item    = $wp_query->posts[ $wp_query->current_post ];
	$post    = $item instanceof WP_Post ? $item : new WP_Post( (int) $item, get_post_type() );
	$product = wc_get_product( $post );
}
function get_the_ID() {
	return 1;
}
function the_ID() {
	echo 1;
}
function get_the_title( $p = 0 ) {
	return 'Stub Printer 4220e';
}
function the_title() {
	echo esc_html( get_the_title() );
}
function single_post_title() {
	echo esc_html( get_the_title() );
}
function the_permalink() {
	echo esc_url( get_permalink() );
}
function get_the_content() {
	return __t2x( 'product' ) ? '<p>Save 20% today on this printer.</p><p>A plain factual sentence.</p>' : '<p>A page paragraph.</p>';
}
function the_content() {
	echo get_the_content();
}
function get_the_excerpt( $p = null ) {
	return 'Excerpt text.';
}
function get_the_date( $f = '' ) {
	return '2026-09-24';
}
function get_the_modified_date( $f = '', $p = null ) {
	return '2026-09-24';
}
function get_the_archive_title() {
	return 'Archive';
}

// ---- media ------------------------------------------------------------------------------
function wp_get_attachment_image( $id, $size = 'thumbnail', $icon = false, $attr = array() ) {
	$a = '';
	foreach ( (array) $attr as $k => $v ) {
		if ( false !== $v ) {
			$a .= ' ' . $k . '="' . esc_attr( $v ) . '"';
		}
	}
	return '<img src="' . esc_url( home_url( '/wp-content/uploads/a.jpg' ) ) . '" width="800" height="800"' . $a . '>';
}
function wp_get_attachment_image_src( $id, $size = 'thumbnail' ) {
	return array( home_url( '/wp-content/uploads/a.jpg' ), 800, 800 );
}
function wp_get_attachment_image_srcset( $id, $size = 'medium' ) {
	return home_url( '/wp-content/uploads/a.jpg' ) . ' 800w';
}
function wp_get_attachment_image_url( $id, $size = 'thumbnail' ) {
	return home_url( '/wp-content/uploads/a.jpg' );
}

// ---- WooCommerce --------------------------------------------------------------------------
class T2X_Stub_Attr {
	public function get_visible() { return true; }
	public function get_name() { return 'pa_colour'; }
	public function is_taxonomy() { return false; }
	public function get_options() { return array( 'Black' ); }
}
class WC_Product {
	private $id;
	public function __construct( $id ) { $this->id = (int) $id; }
	public function get_id() { return $this->id; }
	public function get_parent_id() { return 0; }
	public function get_name() { return __t2x( 'bad_title' ) ? 'Limited stock - buy now' : 'Stub Printer 4220e'; }
	public function get_permalink() { return get_permalink( $this->id ); }
	public function get_sku() { return '588K4B#629'; }
	public function get_category_ids() { return array( 21 ); }
	public function get_tag_ids() { return array(); }
	public function get_short_description() { return '<ul><li>Prints, copies and scans.</li><li>Was £99, now £79.</li></ul>'; }
	public function get_image_id() { return 7; }
	public function get_gallery_image_ids() { return array( 8 ); }
	public function get_attributes() { return array( 'pa_colour' => new T2X_Stub_Attr() ); }
	public function get_meta( $k, $single = true ) { return array( 'ff_moq' => '2', 'ff_delivery' => '5 to 7 days', '_global_unique_id' => '', '_ean' => '0196337379985' )[ $k ] ?? ''; }
	public function get_attribute( $k ) { return ''; }
	public function get_global_unique_id() { return '0196337379985'; }
	public function is_in_stock() { return true; }
	public function managing_stock() { return true; }
	public function get_stock_quantity() { return 12; }
	public function is_purchasable() { return true; }
	public function is_type( $t ) { return 'simple' === $t; }
	public function is_visible() { return true; }
	public function add_to_cart_url() { return home_url( '/?add-to-cart=' . $this->id ); }
	public function has_weight() { return true; }
	public function get_weight() { return '5.1'; }
	public function has_dimensions() { return false; }
	public function get_dimensions( $f = true ) { return array(); }
	public function get_price_html() { return apply_filters( 'woocommerce_get_price_html', '<del>£99.00</del> <ins>£79.00</ins>', $this ); }
	public function get_price() { return '79'; }
	public function get_children() { return array(); }
}
class T2X_Stub_Cart {
	public function get_cart_contents_count() { return 2; }
	public function get_cart() { return array( 'k1' => array( 'data' => new WC_Product( 1 ), 'quantity' => 2 ) ); }
}
/** The WooCommerce instance the theme reads: basket, gateways, countries (stub site: no gateways, GB base). */
class T2X_Stub_WC {
	public $session         = null;
	public $cart            = null;
	public $structured_data = null;
	public $countries       = null;
	public function __construct() {
		$this->cart      = new T2X_Stub_Cart();
		$this->countries = new T2X_Stub_Countries();
	}
	public function payment_gateways() {
		return new T2X_Stub_Gateways();
	}
}
class T2X_Stub_Gateways {
	public function get_available_payment_gateways() { return array(); }
	public function payment_gateways() { return array(); }
}
class T2X_Stub_Countries {
	public function get_base_country() { return 'GB'; }
	public function get_countries() { return array( 'GB' => 'United Kingdom', 'NL' => 'Netherlands', 'US' => 'United States (US)' ); }
}
function WC() {
	static $wc = null;
	if ( null === $wc ) {
		$wc = new T2X_Stub_WC();
	}
	return $wc;
}
class WooCommerce {
}
function wc_get_product( $p = false ) {
	$id = is_object( $p ) ? $p->ID : (int) $p;
	return new WC_Product( $id ? $id : 1 );
}
function wc_get_products( $args = array() ) {
	return array( 1, 2 );
}
function wc_get_product_terms( $id, $tax, $args = array() ) {
	if ( isset( $args['fields'] ) && 'names' === $args['fields'] ) {
		return 'pa_brand' === $tax ? array( 'Acme' ) : array( 'Printers' );
	}
	return array( new WP_Term( 12, 'Printers', 120, 11, $tax ) );
}
function wc_get_template_part( $slug, $name = '' ) {
	require T2X_THEME . '/woocommerce/' . $slug . ( $name ? '-' . $name : '' ) . '.php';
}
function wc_get_page_permalink( $p ) {
	return home_url( '/' . $p . '/' );
}
function wc_get_page_id( $p ) {
	return 5;
}
function wc_get_cart_url() {
	return home_url( '/cart/' );
}
function wc_get_checkout_url() {
	return home_url( '/checkout/' );
}
function wc_get_account_endpoint_url( $e ) {
	return home_url( '/my-account/' . $e . '/' );
}
function wc_terms_and_conditions_page_id() {
	return 0;
}
function wc_get_loop_prop( $p, $d = '' ) {
	return 1;
}
function wc_print_notices( $return = false ) {
}
function woocommerce_output_all_notices() {
}
function wc_product_class( $c = '', $p = null ) {
	echo 'class="' . esc_attr( is_array( $c ) ? implode( ' ', $c ) : $c ) . ' product"';
}
function woocommerce_template_single_add_to_cart() {
	echo '<form class="cart"><input type="number" class="input-text qty" value="1"><button type="submit" class="single_add_to_cart_button button alt">Add to basket</button></form>';
}
function wc_attribute_label( $n, $p = null ) {
	return 'Colour';
}
function wc_format_weight( $w ) {
	return $w . ' kg';
}
function wc_format_dimensions( $d ) {
	return implode( ' × ', (array) $d ) . ' cm';
}
function wc_format_decimal( $n, $dp = false ) {
	return number_format( (float) $n, (int) $dp, '.', '' );
}
function wc_get_price_decimals() {
	return 2;
}
function wc_get_price_including_tax( $p, $a = array() ) {
	return 79.0;
}
function wc_get_price_excluding_tax( $p, $a = array() ) {
	// NL-LOC-FIX-M2A-20260925 (NLQ2-003): 79.00 / 1.2 (20% UK VAT) - net stays below the
	// wc_get_price_including_tax() stub's flat 79.00 gross, so theme2exsel_store_view()'s VAT
	// line (gross - net) is a real, non-zero figure under the smoke run, not a false 0.00.
	return 65.83;
}
function get_woocommerce_currency() {
	return 'GBP';
}
function wc_price( $n, $a = array() ) {
	return '<span class="woocommerce-Price-amount amount">£' . number_format( (float) $n, 2 ) . '</span>';
}
function wc_tax_enabled() {
	return ! __t2x( 'notax' );
}
function get_post_status( $id = null ) {
	return 'publish';
}
function wc_format_price_range( $from, $to ) {
	return wc_price( $from ) . ' &ndash; ' . wc_price( $to );
}

// ---- Customizer -----------------------------------------------------------------------------
class WP_Customize_Media_Control {
	public function __construct( $m, $id, $args = array() ) {
	}
}
class T2X_Stub_Customizer {
	public $n = 0;
	public function add_panel( $id, $a = array() ) { $this->n++; }
	public function add_section( $id, $a = array() ) { $this->n++; }
	public function add_setting( $id, $a = array() ) { $this->n++; }
	public function add_control( $id, $a = array() ) { $this->n++; }
}

// ---- NL-LOC-FIX-M2A-20260925 (NLQ2-003): region-aware priced happy path -----------------------
// Neither ff_region_price_presentation() nor a theme2exsel_destination_offer bridge is stubbed
// above, so every priced template previously fell through to "no presentation" price-on-enquiry
// no matter the context flags - the packager smoke never actually rendered a price.
// theme2exsel_show_prices() also requires theme2exsel_current_presentation() to be non-empty,
// which only ever consults the region layer (ff_region_price_presentation/ff_region_destination)
// - an offer bridge alone can never satisfy it. These two stubs exist for every probe/smoke page
// from here on (function_exists() cannot be scoped per-process-per-flag), but each answers "no
// region layer" (null / the 'GB' default, exactly today's unstubbed behaviour) unless one of the
// two offer_* context flags below is set, so every OTHER probe's presentation stays empty and
// its behaviour is unchanged - only these two new probes ever see a non-null answer.
function ff_region_price_presentation( $destination ) {
	if ( __t2x( 'offer_net_plus_vat' ) ) {
		return array( 'price_presentation' => 'net_plus_vat', 'presentation_rule_id' => 'FOUNDER-D3-PRICE-PRESENTATION-20260925' );
	}
	if ( __t2x( 'offer_all_inclusive' ) ) {
		return array( 'price_presentation' => 'all_inclusive', 'presentation_rule_id' => 'FOUNDER-D3-PRICE-PRESENTATION-20260925' );
	}
	return null;
}
function ff_region_destination() {
	if ( __t2x( 'offer_net_plus_vat' ) ) {
		return array( 'destination' => 'NL' );
	}
	if ( __t2x( 'offer_all_inclusive' ) ) {
		return array( 'destination' => 'DE' );
	}
	return array( 'destination' => 'GB' );
}
// These fixtures are real, contract-valid offers (same shape/values as
// tests/fixtures/destination_commerce_golden.json's NL and DE rows, which the region drift and
// price-presentation harnesses already certify pass theme2exsel_offer_problems()'s invariants),
// wired in only when the probe context asks for them.
if ( __t2x( 'offer_net_plus_vat' ) ) {
	add_filter(
		'theme2exsel_destination_offer',
		function ( $default, $subject, $destination, $context ) {
			// Every theme2exsel_offer_fields() key - theme2exsel_offer_problems() rejects a
			// partial offer with 'missing:<field>' before it ever reaches the invariant checks.
			return array(
				'sku' => 'EXS-0001',
				'gtin14' => '08712345000011',
				'destination_country' => 'NL',
				'currency' => 'EUR',
				'exponent' => 2,
				'item_net' => 1250,
				'item_vat' => 263,
				'item_gross' => 1513,
				'shipping_net' => 495,
				'shipping_vat' => 104,
				'shipping_gross' => 599,
				'total_net' => 1745,
				'total_vat' => 367,
				'total_gross' => 2112,
				'vat_jurisdiction' => 'NL',
				'vat_rate_bp' => 2100,
				'vat_rate_evidence' => array( 'rule_id' => 'B2B-VAT-NL-STD', 'effective_date' => '2026-01-01' ),
				'place_of_supply_rule' => 'nl_domestic_supply',
				'seller_vat_id' => 'NL000000000B00',
				'ship_from_country' => 'NL',
				'b2b_validation_state' => 'approved',
				'reverse_charge' => false,
				'price_presentation' => 'net_plus_vat',
				'presentation_rule_id' => 'FOUNDER-D3-PRICE-PRESENTATION-20260925',
				'presentation_effective_date' => '2026-09-25',
				'fx_rate_source' => 'ecb-eurofxref-daily',
				'fx_rate_timestamp' => '2026-09-25T06:00:00Z',
				'shipping_promise' => 'ship.estimate_business_days',
				'cache_ttl_s' => 900,
				'audit_receipt_id' => 'b2b-audit-SYNTHETIC-EXS-0001-NL',
			);
		},
		10,
		4
	);
}
if ( __t2x( 'offer_all_inclusive' ) ) {
	add_filter(
		'theme2exsel_destination_offer',
		function ( $default, $subject, $destination, $context ) {
			return array(
				'sku' => 'EXS-0003',
				'gtin14' => '08712345000035',
				'destination_country' => 'DE',
				'currency' => 'EUR',
				'exponent' => 2,
				'item_net' => 2345,
				'item_vat' => 446,
				'item_gross' => 2791,
				'shipping_net' => 595,
				'shipping_vat' => 113,
				'shipping_gross' => 708,
				'total_net' => 2940,
				'total_vat' => 559,
				'total_gross' => 3499,
				'vat_jurisdiction' => 'DE',
				'vat_rate_bp' => 1900,
				'vat_rate_evidence' => array( 'rule_id' => 'B2B-VAT-DE-STD', 'effective_date' => '2026-01-01' ),
				'place_of_supply_rule' => 'eu_destination_vat',
				'seller_vat_id' => 'NL000000000B00',
				'ship_from_country' => 'NL',
				'b2b_validation_state' => 'approved',
				'reverse_charge' => false,
				'price_presentation' => 'all_inclusive',
				'presentation_rule_id' => 'FOUNDER-D3-PRICE-PRESENTATION-20260925',
				'presentation_effective_date' => '2026-09-25',
				'fx_rate_source' => 'ecb-eurofxref-daily',
				'fx_rate_timestamp' => '2026-09-25T06:00:00Z',
				'shipping_promise' => 'ship.estimate_business_days',
				'cache_ttl_s' => 900,
				'audit_receipt_id' => 'b2b-audit-SYNTHETIC-EXS-0003-DE',
			);
		},
		10,
		4
	);
}

// ---- harness completion (theme 2.0.0): API the theme calls that earlier stubs lacked ------
// Plain stand-ins: admin-only actions never run in a front-end smoke render; front-end
// helpers return the simplest truthful value for the stub site (T2X_STUB_HOME).
if ( ! function_exists( 'mb_strlen' ) ) {
	function mb_strlen( $s, $enc = null ) { return strlen( (string) $s ); }
}
if ( ! function_exists( 'mb_strtolower' ) ) {
	function mb_strtolower( $s, $enc = null ) { return strtolower( (string) $s ); }
}
if ( ! function_exists( 'opcache_invalidate' ) ) {
	function opcache_invalidate( $file, $force = false ) { return false; }
}
function activate_plugin( $plugin, $redirect = '', $network = false, $silent = false ) { return null; }
function add_option( $k, $v = '', $dep = '', $autoload = null ) { return true; }
function admin_url( $path = '', $scheme = 'admin' ) { return T2X_STUB_HOME . '/wp-admin/' . ltrim( (string) $path, '/' ); }
function check_admin_referer( $action = -1, $name = '_wpnonce' ) { return 1; }
function checked( $checked, $current = true, $display = true ) {
	$r = ( (string) $checked === (string) $current ) ? " checked='checked'" : '';
	if ( $display ) { echo $r; }
	return $r;
}
function get_current_user_id() { return 0; }
function get_post_type_archive_link( $type ) { return T2X_STUB_HOME . '/shop/'; }
function get_post_type_object( $type ) { return (object) array( 'name' => $type, 'labels' => (object) array( 'name' => ucfirst( (string) $type ) ) ); }
function get_user_meta( $user_id, $key = '', $single = false ) { return $single ? '' : array(); }
function update_user_meta( $user_id, $key, $value, $prev = '' ) { return true; }
function is_paged() { return false; }
function nocache_headers() {}
function register_block_pattern_category( $name, $props ) { return true; }
function remove_accents( $s, $locale = '' ) { return (string) $s; }
function remove_filter( $tag, $cb, $prio = 10 ) { return true; }
function remove_query_arg( $key, $url = false ) {
	$url  = false === $url ? T2X_STUB_HOME . '/' : (string) $url;
	$keys = (array) $key;
	$parts = explode( '?', $url, 2 );
	if ( 2 !== count( $parts ) ) { return $url; }
	parse_str( $parts[1], $q );
	foreach ( $keys as $k ) { unset( $q[ $k ] ); }
	return $parts[0] . ( $q ? '?' . http_build_query( $q ) : '' );
}
function term_is_ancestor_of( $t1, $t2, $tax ) { return false; }
function trailingslashit( $s ) { return rtrim( (string) $s, '/\\' ) . '/'; }
function user_trailingslashit( $s, $type = '' ) { return trailingslashit( $s ); }
function url_to_postid( $url ) { return 0; }
function urlencode_deep( $v ) { return is_array( $v ) ? array_map( 'urlencode_deep', $v ) : urlencode( (string) $v ); }
function wc_get_product_cat_ids( $id ) { return array(); }
function wc_get_product_term_ids( $id, $tax ) { return array(); }
function wc_get_product_id_by_sku( $sku ) { return 0; }
function wp_dequeue_script( $h ) {}
function wp_dequeue_style( $h ) {}
function wp_die( $msg = '', $title = '', $args = array() ) { throw new RuntimeException( 'wp_die: ' . (string) $msg ); }
function wp_generate_uuid4() { return sprintf( '%04x%04x-%04x-4%03x-a%03x-%04x%04x%04x', 1, 2, 3, 4, 5, 6, 7, 8 ); }
function wp_get_attachment_metadata( $id, $unfiltered = false ) { return array( 'width' => 800, 'height' => 800 ); }
function wp_get_attachment_url( $id ) { return T2X_STUB_HOME . '/wp-content/uploads/stub.jpg'; }
function wp_get_post_terms( $post_id, $tax = 'post_tag', $args = array() ) { return array(); }
function wp_get_referer() { return false; }
function wp_localize_script( $handle, $name, $data ) { return true; }
function wp_make_link_relative( $link ) { return (string) preg_replace( '|^(https?:)?//[^/]+(/?.*)|i', '$2', (string) $link ); }
function wp_mkdir_p( $dir ) { return true; }
function wp_nonce_url( $url, $action = -1, $name = '_wpnonce' ) { return (string) $url . ( false === strpos( (string) $url, '?' ) ? '?' : '&' ) . $name . '=stub'; }
function wp_safe_redirect( $loc, $status = 302, $by = 'WordPress' ) { return true; }
function wp_scripts() { return (object) array( 'registered' => array(), 'queue' => array() ); }
function wp_styles() { return (object) array( 'registered' => array(), 'queue' => array() ); }
function wp_send_json( $data, $status = null, $flags = 0 ) { echo json_encode( $data ); }
function wp_upload_dir( $time = null, $create = true, $refresh = false ) {
	$dir = sys_get_temp_dir() . '/t2x-stub-uploads';
	return array( 'path' => $dir, 'url' => T2X_STUB_HOME . '/wp-content/uploads', 'subdir' => '', 'basedir' => $dir, 'baseurl' => T2X_STUB_HOME . '/wp-content/uploads', 'error' => false );
}

/** $wpdb for the stub site: an empty database (every query finds nothing). */
class T2X_Stub_WPDB {
	public $prefix    = 'wp_';
	public $posts     = 'wp_posts';
	public $postmeta  = 'wp_postmeta';
	public $options   = 'wp_options';
	public $terms     = 'wp_terms';
	public $term_taxonomy      = 'wp_term_taxonomy';
	public $term_relationships = 'wp_term_relationships';
	public function prepare( $query, ...$args ) { return (string) $query; }
	public function get_var( $query = null, $x = 0, $y = 0 ) { return null; }
	public function get_col( $query = null, $x = 0 ) { return array(); }
	public function get_row( $query = null, $output = 'OBJECT', $y = 0 ) { return null; }
	public function get_results( $query = null, $output = 'OBJECT' ) { return array(); }
	public function query( $query ) { return 0; }
	public function esc_like( $text ) { return addcslashes( (string) $text, '_%\\' ); }
}
$GLOBALS['wpdb'] = new T2X_Stub_WPDB();
