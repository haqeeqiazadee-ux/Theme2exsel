<?php
/**
 * Offline runtime checks for envision-assistant-bridge.php: the REST routes driven through stubbed WordPress functions
 * (no HTTP, no database, no live store, no real secrets). Shield's counter and log are stubbed so the test also proves
 * the bridge uses them when Shield is loaded. $wpdb is a stub that keeps wp_options rows in memory with MySQL's
 * INSERT IGNORE semantics (affected rows 1 or 0, false on failure). The object-cache stubs count every read that a cold
 * cache would send to the database, so the export's batch priming is proved by a query count of zero per product.
 * WordPress core is not available offline: QA_Request reproduces WP_REST_Request::get_parameter_order() (a JSON body
 * outranks the query string even on GET), which the precedence test asserts as its premise.
 * Run: php qa/envision-connect/test_assistant_bridge_runtime.php   (exit 0 = all pass)
 */
define( 'ABSPATH', __DIR__ );
define( 'MINUTE_IN_SECONDS', 60 );
define( 'HOUR_IN_SECONDS', 3600 );
define( 'T2X_CATALOGUE_SECRET', str_repeat( 'c', 40 ) );        // test value only
define( 'ENVISION_ASSERTION_SECRET', str_repeat( 'a', 48 ) );   // test value only
define( 'T2X_ASSISTANT_URL', 'https://assistant.test/assistant/turn' );
trait QA_Strict {   // every stub class refuses a method it does not define, so the plugin cannot call one WooCommerce lacks
	public function __call( $m, $a ) { throw new BadMethodCallException( static::class . '::' . $m . ' is not a stubbed WooCommerce/WordPress method' ); }
}

$GLOBALS['qa'] = array(
	'actions' => array(), 'did' => array(), 'routes' => array(), 'transients' => array(), 'nocache' => 0, 'uid' => 0,
	'functional' => false, 'cookie' => null, 'posted' => null, 'upstream' => null, 'bumps' => array(), 'log' => array(),
	'meta' => array(), 'products' => array(), 'index_dir' => '', 'ext_cache' => false, 'cache_add' => array(), 'cache_fail' => false,
	'cache' => array( 'posts' => array(), 'meta' => array(), 'terms' => array(), 'cats' => false ), 'cold_queries' => 0, 'prime_calls' => array(),
);
class QA_wpdb {
 public function get_col($prepared) {
  if(isset($GLOBALS['qa']['probe_interleave'])) { $cb=$GLOBALS['qa']['probe_interleave']; unset($GLOBALS['qa']['probe_interleave']); $cb(); }
  $prefix=stripslashes(rtrim($prepared[1][0],'%')); $out=array();
  foreach($this->rows as $k=>$r) { if(strpos($k,$prefix)===0) { $out[$k]=$r['value']; } }
  ksort($out); return array_values($out);
 }

	public $last_error = '';
    public function get_var($prepared) { if(strpos($prepared[0],'SELECT GET_LOCK')===0 || strpos($prepared[0],'SELECT RELEASE_LOCK')===0) { return 1; } return $this->rows[$prepared[1][0]]['value'] ?? null; }
	public $options = 'wp_options'; public $rows = array(); public $fail = false; public $log = array();
	public function esc_like( $s ) { return addcslashes( $s, '_%\\' ); }
	public function prepare( $q, ...$args ) { return array( $q, $args ); }
	public function query( $prepared ) {
		list( $q, $a ) = $prepared;
		$this->log[] = $q;
		qa_op( 'db:' . strtok( $q, ' ' ) );
		if ( $this->fail ) { return false; }
		if ( 0 === strpos( $q, 'INSERT IGNORE INTO wp_options' ) ) {
			if ( isset( $this->rows[ $a[0] ] ) ) { return 0; }
			$this->rows[ $a[0] ] = array( 'value' => $a[1], 'autoload' => false !== strpos( $q, "'no'" ) ? 'no' : 'yes' );
			return 1;
		}
		if ( 0 === strpos( $q, 'UPDATE wp_options SET option_value = CONCAT(LEFT(option_value, 10)' ) ) {   // the attempt counter, as MySQL runs it
			if ( ! isset( $this->rows[ $a[0] ] ) || substr( $this->rows[ $a[0] ]['value'], -1 ) >= $a[1] ) { return 0; }
			$v = $this->rows[ $a[0] ]['value'];
			$this->rows[ $a[0] ]['value'] = substr( $v, 0, 10 ) . ( (int) substr( $v, -1 ) + 1 );
			return 1;
		}
		if ( 0 === strpos( $q, 'DELETE FROM wp_options WHERE option_name LIKE' ) ) {
			$prefix = stripslashes( rtrim( $a[0], '%' ) );
			$n      = 0;
			foreach ( $this->rows as $k => $r ) {
				if ( $n < $a[2] && 0 === strpos( $k, $prefix ) && strcmp( $r['value'], $a[1] ) < 0 ) { unset( $this->rows[ $k ] ); $n++; }
			}
			return $n;
		}
		return false;
	}
}
$GLOBALS['wpdb'] = new QA_wpdb();
function qa_cold( $hit ) { if ( ! $hit ) { $GLOBALS['qa']['cold_queries']++; } }
function add_action( $tag, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['actions'][ $tag ][] = $cb; }
function do_action( $tag, ...$args ) { $GLOBALS['qa']['did'][] = array( $tag, $args ); }
function register_rest_route( $ns, $route, $args ) { $GLOBALS['qa']['routes'][ '/' . $ns . $route ] = $args; }
function get_option( $k, $d = false ) { return $GLOBALS['qa']['options'][ $k ] ?? $d; }
function wc_get_page_id($page) { return $GLOBALS['qa']['options']['woocommerce_'.$page.'_page_id'] ?? -1; }
function has_block($name,$post=null) { return in_array($name,$GLOBALS['qa']['page_blocks'][$post] ?? array(),true); }
function wp_is_serving_rest_request() { return !empty($GLOBALS['qa']['rest_request']); }
function nocache_headers() { $GLOBALS['qa']['nocache']++; }
function get_transient( $k ) { qa_op( 'get_transient' ); return $GLOBALS['qa']['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $ttl ) { qa_op( 'set_transient' ); $GLOBALS['qa']['transients'][ $k ] = $v; return true; }
function delete_transient( $k ) { qa_op( 'delete_transient' ); unset( $GLOBALS['qa']['transients'][ $k ] ); return true; }
function wp_using_ext_object_cache() { return $GLOBALS['qa']['ext_cache']; }
function wp_cache_add( $k, $v, $g = '', $ttl = 0 ) {
	if ( $GLOBALS['qa']['cache_fail'] || isset( $GLOBALS['qa']['cache_add'][ $g . '|' . $k ] ) ) { return false; }
	$GLOBALS['qa']['cache_add'][ $g . '|' . $k ] = array( $v, $ttl );
	return true;
}
function wp_cache_get( $k, $g = '' ) {
    return $GLOBALS['qa']['cache_add'][ $g . '|' . $k ][0] ?? false;
}
function wp_salt( $s ) { return 'test-salt-' . $s; }
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function rest_url( $p = '' ) { return 'https://envision-connect.com/wp-json/' . $p; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function get_current_user_id() { return $GLOBALS['qa']['uid']; }
function is_wp_error( $v ) { return $v instanceof WP_Error; }
function exsel_consent_allows( $cat ) { return 'functional' === $cat && $GLOBALS['qa']['functional']; }
function exsel_shield_bump( $bucket, $window, $subject = '' ) {
	qa_op( 'bump' );
	$k = $bucket . '|' . $subject;
	$GLOBALS['qa']['bumps'][ $k ] = ( $GLOBALS['qa']['bumps'][ $k ] ?? 0 ) + 1;
	return $GLOBALS['qa']['bumps'][ $k ];
}
function exsel_shield_log( $event, $data = array() ) { qa_op( 'log' ); $GLOBALS['qa']['log'][] = $data['why'] ?? ''; }
function t2x_bridge_set_cookie( string $raw, array $options ): void { $GLOBALS['qa']['cookie'] = array( $raw, $options ); }
function wp_remote_post( $url, $args ) { $GLOBALS['qa']['posted'] = array( $url, $args ); return $GLOBALS['qa']['upstream']; }
function wp_remote_retrieve_response_code( $r ) { return $r['code']; }
function wp_remote_retrieve_body( $r ) { return $r['body']; }
function theme2exsel_search_dir() { return $GLOBALS['qa']['index_dir']; }
function theme2exsel_search_run( $q, $cat = 0, $limit = 1000 ) { return array( 'ids' => array_slice( array( 22, 11 ), 0, $limit ), 'corrected' => false, 'terms' => array( 'nas' ) ); }
function update_meta_cache( $type, $ids ) {
	$GLOBALS['qa']['primed']        = $ids;
	$GLOBALS['qa']['prime_calls'][] = array( 'meta', $ids );
	foreach ( $ids as $id ) { $GLOBALS['qa']['cache']['meta'][ $id ] = true; }
}
function _prime_post_caches( $ids, $terms = true, $meta = true ) {
	$GLOBALS['qa']['prime_calls'][] = array( 'posts', $ids, $terms, $meta );
	foreach ( $ids as $id ) {
		$GLOBALS['qa']['cache']['posts'][ $id ] = true;
		if ( $terms ) { $GLOBALS['qa']['cache']['terms'][ $id ] = true; }
		if ( $meta ) { $GLOBALS['qa']['cache']['meta'][ $id ] = true; }
	}
}
function update_object_term_cache( $ids, $type ) {
	$GLOBALS['qa']['prime_calls'][] = array( 'terms', $ids, $type );
	foreach ( $ids as $id ) { $GLOBALS['qa']['cache']['terms'][ $id ] = true; }
}
function get_terms( $args ) { $GLOBALS['qa']['prime_calls'][] = array( 'cats', $args['taxonomy'] ); $GLOBALS['qa']['cache']['cats'] = true; return array(); }
function get_post_meta( $id, $k, $single ) { qa_cold( isset( $GLOBALS['qa']['cache']['meta'][ $id ] ) ); return $GLOBALS['qa']['meta'][ $id ][ $k ] ?? ''; }
function wc_get_product( $id ) { qa_cold( isset( $GLOBALS['qa']['cache']['posts'][ $id ] ) ); return $GLOBALS['qa']['products'][ $id ] ?? false; }
function wc_get_product_term_ids( $id, $tax ) { qa_cold( isset( $GLOBALS['qa']['cache']['terms'][ $id ] ) ); return array( 12 ); }
function get_ancestors( $id, $tax, $type ) { qa_cold( $GLOBALS['qa']['cache']['cats'] ); return array( 5 ); }
function get_term( $id, $tax ) { qa_cold( $GLOBALS['qa']['cache']['cats'] ); return (object) array( 'term_id' => $id, 'name' => 5 === $id ? 'Storage' : 'NAS &amp; drives' ); }
function wp_get_attachment_image_url( $id, $size ) {
	qa_cold( isset( $GLOBALS['qa']['cache']['posts'][ $id ], $GLOBALS['qa']['cache']['meta'][ $id ] ) );
	return 'https://envision-connect.com/wp-content/uploads/img-' . $id . '-' . $size . '.jpg';
}
function wp_strip_all_tags( $s ) { return strip_tags( $s ); }
function esc_attr($s) { return htmlspecialchars($s,ENT_QUOTES,'UTF-8'); }
function get_woocommerce_currency() { return 'GBP'; }

class WP_Error { public $code; public $message; public $data; public function __construct( $c = '', $m = '', $d = array() ) { $this->code = $c; $this->message = $m; $this->data = $d; } }
class WP_REST_Response {
	public $data; public $status; public $headers = array();
	public function __construct( $d = null, $s = 200 ) { $this->data = $d; $this->status = $s; }
	public function header( $k, $v ) { $this->headers[ $k ] = $v; }
}
class QA_Request {
	private $h; private $m; private $p; private $b;
	public function __construct( $method, $headers = array(), $params = array(), $body = '' ) {
		$this->m = $method; $this->p = $params; $this->b = $body; $this->h = array();
		foreach ( $headers as $k => $v ) { $this->h[ str_replace( '-', '_', strtolower( $k ) ) ] = $v; }
	}
	public function get_header( $k ) { return $this->h[ str_replace( '-', '_', strtolower( $k ) ) ] ?? null; }
	public function get_method() { return $this->m; }
	public function get_query_params() { return $this->p; }
	/** As WP_REST_Request: the body is parsed as JSON only for a JSON content type (else null). */
	public function get_json_params() {
		if ( false === strpos( strtolower( (string) $this->get_header( 'content-type' ) ), 'json' ) ) { return null; }
		$d = json_decode( $this->b, true );
		return is_array( $d ) ? $d : null;
	}
	/** As WP_REST_Request::parse_body_params(): a form-encoded body, also on GET when one is sent. */
	public function get_body_params() {
		if ( false === strpos( strtolower( (string) $this->get_header( 'content-type' ) ), 'x-www-form-urlencoded' ) ) { return array(); }
		parse_str( $this->b, $out );
		return $out;
	}
	/** WP_REST_Request::get_param(): JSON first (JSON content type), then body params, then the query string. */
	public function get_param( $k ) {
		foreach ( array( (array) $this->get_json_params(), $this->get_body_params(), $this->p ) as $src ) {
			if ( array_key_exists( $k, $src ) ) { return $src[ $k ]; }
		}
		return null;
	}
	public function get_body() { return $this->b; }
}
class QA_Date { use QA_Strict; private $t; public function __construct( $t ) { $this->t = $t; } public function getTimestamp() { return $this->t; } }
class QA_Product {
 public $tax_class='';
 public function is_taxable() { return true; }
	use QA_Strict;
	private $id; private $st; private $price; private $stock;
	public function __construct( $id, $st, $price, $stock ) { $this->id = $id; $this->st = $st; $this->price = $price; $this->stock = $stock; }
	public function get_id() { return $this->id; }
	public function get_status() { return $this->st; }
	public function get_price() { return $this->price; }
 public function get_tax_class() { return $this->tax_class; }
	public function is_in_stock() { return $this->stock; }
	public function get_date_modified() { return new QA_Date( 1794600000 ); }
	public function get_short_description() { return '<ul><li>4 bays</li><li>2.5GbE</li></ul>'; }
	public function get_image_id() { return 501; }
	public function get_gallery_image_ids() { return array( 502, 501 ); }
	public function get_stock_status() { return $this->stock ? 'instock' : 'outofstock'; }
	public function managing_stock() { return $GLOBALS['qa']['manage'][ $this->id ] ?? false; }
	public function get_stock_quantity() { return $GLOBALS['qa']['stock_qty'][ $this->id ] ?? null; }
	/** As WC_Product::is_purchasable(): its own test, then the woocommerce_is_purchasable filter (envision_trade_purchasable). */
	public function is_purchasable() { return (bool) apply_filters( 'woocommerce_is_purchasable', '' !== (string) $this->price, $this ); }
	public function get_formatted_name() { return 'Product ' . $this->id; }
	public function get_name() { return 'NAS <b>' . $this->id . '</b> &amp; drives'; }
}
// P2 tools (card C2): users, orders, the basket, mail, filters and the theme's price helper, all stubbed offline.
function qa_op( $op ) { $GLOBALS['qa']['ops'][] = $op; }
function absint( $v ) { return abs( (int) $v ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function is_email( $e ) { return (bool) filter_var( $e, FILTER_VALIDATE_EMAIL ); }
function get_userdata( $u ) { return in_array( (int) $u, array( 7, 8, 42, 43 ), true ) ? (object) array( 'ID' => (int) $u ) : false; }
function user_can( $u, $cap ) { return ( 7 === (int) $u && 'edit_posts' === $cap ) || ( 8 === (int) $u && 'manage_woocommerce' === $cap ); }   // 7 editor, 8 shop manager
function wp_set_current_user( $u ) { $GLOBALS['qa']['uid'] = (int) $u; $GLOBALS['qa']['set_user'][] = (int) $u; }
function is_user_logged_in() { return $GLOBALS['qa']['uid'] > 0; }
function wp_doing_cron() { return false; }
function wp_doing_ajax() { return false; }
function is_admin() { return $GLOBALS['qa']['admin'] ?? false; }
function get_post( $id ) { return isset( $GLOBALS['qa']['products'][ $id ] ) ? (object) array( 'ID' => $id, 'post_password' => $GLOBALS['qa']['post_password'][ $id ] ?? '' ) : null; }
function add_filter( $tag, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['filters'][ $tag ][ $prio ][] = array( $cb, $args ); return true; }
function apply_filters( $tag, $value, ...$args ) {
	$f = $GLOBALS['qa']['filters'][ $tag ] ?? array();
	ksort( $f );
	foreach ( $f as $cbs ) {
		foreach ( $cbs as $c ) { $value = call_user_func_array( $c[0], array_slice( array_merge( array( $value ), $args ), 0, $c[1] ) ); }
	}
	return $value;
}
function wc_get_order( $id ) { qa_op( 'wc_get_order' ); return $GLOBALS['qa']['orders'][ $id ] ?? false; }
function wc_get_order_status_name( $s ) { return ucfirst( $s ); }
function as_enqueue_async_action( $hook, $args, $group ) { qa_op( 'enqueue' ); $GLOBALS['qa']['queued'][] = array( $hook, $args, $group ); return 1; }
function wp_schedule_single_event( $when, $hook, $args = array() ) {
	if ( 't2x_quote_accept_retry' !== $hook ) { throw new LogicException( 'Action Scheduler is present: WP-Cron must not be used' ); }
	$GLOBALS['qa']['scheduled'][] = array( $when, $hook, $args );
	return true;
}
function envision_email_company_html( $on_dark = false ) { return '<company/>'; }
function wp_mail( $to, $s, $m, $h = array() ) { $GLOBALS['qa']['mails'][] = array( 'wp_mail', $to, $s, $m ); return true; }
function WC() { return $GLOBALS['qa']['wc']; }
function wc_load_cart() { $GLOBALS['qa']['wc']->cart = new QA_Cart(); $GLOBALS['qa']['cart_loads']++; }
function wc_add_notice( $msg, $type = 'success' ) { $GLOBALS['qa']['notices'][] = array( 'notice' => $msg, 'data' => array() ); }
function wc_get_notices( $type ) { return $GLOBALS['qa']['notices']; }
function wc_clear_notices() { $GLOBALS['qa']['notices'] = array(); }
function wc_get_cart_url() { return 'https://envision-connect.com/basket/'; }
function wp_cache_incr( $k, $n = 1, $g = '' ) {
	if ( $GLOBALS['qa']['cache_fail'] || ! isset( $GLOBALS['qa']['cache_add'][ $g . '|' . $k ] ) ) { return false; }
	$GLOBALS['qa']['cache_add'][ $g . '|' . $k ][0] += $n;
	return $GLOBALS['qa']['cache_add'][ $g . '|' . $k ][0];
}
/** The price the current viewer sees: a trade price for a signed-in customer where one is set (tier pricing), else the shelf price. */
function qa_viewer_price( $p ) { $id = $p->get_id(); return $GLOBALS['qa']['uid'] > 0 && isset( $GLOBALS['qa']['trade_price'][ $id ] ) ? $GLOBALS['qa']['trade_price'][ $id ] : $p->get_price(); }
/** VAT by destination: the store's tax table for GB and NL (stands in for WooCommerce's tax engine). */
// Explicit Woo tax API stubs; QA_Strict still rejects all unstubbed instance methods.
class WC_Tax {
 public static function get_shipping_tax_rates($class=null) { return $GLOBALS['qa']['shipping_rates'] ?? self::get_rates(''); }
 public static function get_rates($class) { return array('rate'=>$class==='reduced' ? 0.1 : qa_vat_rate('GB')); }
 public static function calc_tax($price,$rates,$inclusive) { return array($inclusive ? $price-$price/(1+$rates['rate']) : $price*$rates['rate']); }
}
function qa_vat_rate( $dest ) { return array( 'GB' => 0.20, 'NL' => 0.21 )[ $dest ] ?? 0.0; }
// The theme helpers, driven by the real region layer of envision-pricing-bridge.php (ff_region_destination(), which
// reads WC()->customer, and ff_region_price_presentation()), as theme2exsel_price_view() uses them.
function theme2exsel_product_has_price( $p, $ctx = 'listing' ) { $x = qa_viewer_price( $p ); return is_numeric( $x ) && (float) $x > 0; }
function theme2exsel_price_view( $p, $ctx = 'listing' ) {
	$dest = ff_region_destination()['destination'];
	$pres = ff_region_price_presentation( $dest );
	$x    = (float) qa_viewer_price( $p );
	$r    = qa_vat_rate( $dest );
	return array( 'state' => 'price', 'presentation' => $pres['price_presentation'], 'rule_id' => $pres['presentation_rule_id'], 'currency' => 'GBP', 'decimals' => 2, 'destination' => $dest,
		'net' => array( number_format( $x, 2, '.', '' ) ), 'vat' => number_format( $x * $r, 2, '.', '' ), 'gross' => array( number_format( $x * ( 1 + $r ), 2, '.', '' ) ) );
}
function theme2exsel_price_view_html( $v, $ctx ) { return '<div class="t2x-price"><span class="t2x-price__main">&pound;' . $v['net'][0] . ' excl. VAT</span> <span class="t2x-price__line">VAT &pound;' . $v['vat'] . '</span> <span class="t2x-price__line">Total incl. VAT &pound;' . $v['gross'][0] . '</span></div>'; }
class WC_Order {
	use QA_Strict;
	public function __construct( $id = 0 ) { if ( static::class === 'WC_Order' ) { qa_op( 'new_order' ); } }
	public function get_billing_email() { return ''; }
}
class QA_Order extends WC_Order {
	public $f;
	public function get_id() { return (int)($this->f['id'] ?? 0); }
	public function __construct( array $f ) { $this->f = $f; }
	public function get_type() { return $this->f['type'] ?? 'shop_order'; }
	public function get_order_number() { return (string) $this->f['id']; }
	public function get_status() { return $this->f['status'] ?? 'pending'; }
	public function get_billing_email() { return $this->f['email']; }
	public function get_customer_id() { return $this->f['customer']; }
	public function get_date_created() { return new QA_Date( $this->f['created'] ); }
	public function get_date_paid() { return isset( $this->f['paid'] ) ? new QA_Date( $this->f['paid'] ) : null; }
	public function get_date_completed() { return null; }
	public function get_meta( $k, $single = true ) { return $this->f['meta'][ $k ] ?? ''; }
 public function update_meta_data($k,$v) { $this->f['meta'][$k]=$v; }
 public function remove_order_items() {
  $stored=clone $this; $stored->f['lines']=array(); $stored->f['fees']=array();
  $GLOBALS['qa']['orders'][$this->get_id()]=$stored;
  $this->f['lines']=array(); $this->f['fees']=array();
 }
 public function save() {}
 public function remove_item($id) { unset($this->f['fees'][$id]); }
 public function calculate_totals($and_taxes=true) { $this->f['totals_recalculated']=($this->f['totals_recalculated'] ?? 0)+1; }
 public function read_meta_data($force=false) { if(isset($GLOBALS['qa']['reload_meta'])) { $cb=$GLOBALS['qa']['reload_meta']; unset($GLOBALS['qa']['reload_meta']); $cb($this); } }
 public function get_items($type='line_item') { return $type==='fee' ? ($this->f['fees'] ?? array()) : ($type==='line_item' ? ($this->f['lines'] ?? array(new QA_Quote_Line())) : array()); }
	public function get_billing_address_1() { return '1 High Street'; }
	public function get_total() { return '480.00'; }
}
function wp_next_scheduled($hook,$args=array()) { return false; }
function wc_tax_enabled() { return !isset($GLOBALS['qa']['tax_enabled']) || $GLOBALS['qa']['tax_enabled']; }
class WC_Customer {
	use QA_Strict;
	public $id;
 public function get_is_vat_exempt() { return !empty($GLOBALS['qa']['vat_exempt']); }
	public function __construct( $id = 0 ) { $this->id = (int) $id; }
	public function get_shipping_country() { return $GLOBALS['qa']['countries'][ $this->id ] ?? ''; }
	public function get_billing_country() { return $GLOBALS['qa']['countries'][ $this->id ] ?? ''; }
}
class QA_Cart {
 public $shipping_total=0;
 public function get_shipping_taxes() {
  if(isset($GLOBALS['qa']['shipping_taxes'])) { return $GLOBALS['qa']['shipping_taxes']; }
  return wc_tax_enabled() && empty($GLOBALS['qa']['vat_exempt']) ? WC_Tax::calc_tax($this->shipping_total,WC_Tax::get_shipping_tax_rates(),false) : array();
 }
 public function get_shipping_total() { return $this->shipping_total; }
	use QA_Strict;
	public $lines = array(); public $fees = array();
 public $coupons = array();
 public function calculate_totals() { $this->fees=array(); t2x_bridge_quote_apply($this); }
 public function get_fees() {
  $rows=array();
  foreach($this->fees as $f) {
   $rate=isset($GLOBALS['qa']['fee_tax_rate']) ? $GLOBALS['qa']['fee_tax_rate'] : 0.2;
   $tax=wc_tax_enabled() && empty($GLOBALS['qa']['vat_exempt']) ? $f[1]*$rate : 0;
   $rows[]=(object)array('name'=>$f[0],'total'=>$f[1],'tax'=>$tax);
  }
  return $rows;
 }
 public function get_applied_coupons() { return $this->coupons; }
 public function get_cart_hash() { return md5(json_encode($this->lines)); }
 public function add_fee($label,$amount,$taxable=false,$tax_class='') { $this->fees[]=array($label,$amount,$taxable,$tax_class); }
	public function add_to_cart( $id, $qty ) { $this->lines[] = array( 'product_id' => $id, 'quantity' => $qty ); return md5( $id . '|' . count( $this->lines ) ); }
	public function get_cart() { return $this->lines; }
	public function get_cart_contents_count() { return array_sum( array_column( $this->lines, 'quantity' ) ); }
}
class QA_Mailer {
	use QA_Strict;
	public function wrap_message( $heading, $body ) { return '<html><h1>' . $heading . '</h1>' . $body . '</html>'; }
	public function send( $to, $subject, $msg, $headers = '', $attachments = array() ) { $GLOBALS['qa']['mails'][] = array( 'wc', $to, $subject, $msg, $headers ); return true; }
}
class QA_WC_Session { use QA_Strict; public $data=array(); public function get($k,$d=null) { return $this->data[$k] ?? $d; } public function set($k,$v) { $this->data[$k]=$v; } public function set_customer_session_cookie( $set ) { $GLOBALS['qa']['wc_cookie'] = $set; } }
class QA_WC { use QA_Strict; public $cart = null; public $customer = null; public $session; public function __construct() { $this->session = new QA_WC_Session(); } public function mailer() { return new QA_Mailer(); } }
/**
 * Min/Max Quantities' add-to-cart validator, in the installed plugin's shape (wc-min-max-quantities includes/Cart.php
 * Cart::add_to_cart_validation: limits per product, quantities already in the basket counted, a notice and false on a
 * breach), registered on woocommerce_add_to_cart_validation at priority 20 with 4 arguments as the plugin registers it.
 */
class QA_WCMMQ_Cart {
	public static function add_to_cart_validation( $pass, $product_id, $quantity, $variation_id = 0 ) {
		$limits = $GLOBALS['qa']['wcmmq'][ $product_id ] ?? array( 'min_qty' => 0, 'max_qty' => 0, 'step' => 0 );
		$product = wc_get_product( $product_id );
		$total  = $quantity;
		foreach ( WC()->cart->get_cart() as $item ) {
			if ( $item['product_id'] === $product_id ) { $total += $item['quantity']; }
		}
		if ( $limits['max_qty'] > 0 && $total > $limits['max_qty'] ) {
			wc_add_notice( sprintf( 'The maximum allowed quantity for %1$s is %2$s.', esc_html( $product->get_formatted_name() ), number_format( $limits['max_qty'] ) ), 'error' );
			return false;
		}
		if ( $limits['min_qty'] > 0 && $total < $limits['min_qty'] ) {
			wc_add_notice( sprintf( 'The minimum required quantity for %1$s is %2$s.', $product->get_formatted_name(), number_format( $limits['min_qty'] ) ), 'error' );
			return false;
		}
		if ( $limits['step'] > 0 && ( (int) $quantity % (int) $limits['step'] > 0 ) ) {
			wc_add_notice( sprintf( 'The quantity of %1$s must be purchased in groups of %2$s.', $product->get_formatted_name(), $limits['step'] ), 'error' );
			return false;
		}
		return $pass;
	}
}
$GLOBALS['qa'] += array( 'set_user' => array(), 'orders' => array(), 'queued' => array(), 'mails' => array(), 'notices' => array(), 'cart_loads' => 0, 'trade_price' => array(), 'manage' => array(), 'stock_qty' => array(),
	'wc' => new QA_WC(), 'filters' => array(), 'options' => array( 'envision_uk_launch' => 'yes' ), 'countries' => array(), 'post_password' => array(), 'wcmmq' => array(), 'ops' => array() );
add_filter( 'woocommerce_add_to_cart_validation', array( 'QA_WCMMQ_Cart', 'add_to_cart_validation' ), 20, 4 );
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-pricing-bridge.php';   // the real trade and region rules

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-bridge.php';
// P3 widget (envision-assistant-widget.php): the page-side functions it calls, and the theme's helper markup.
function current_user_can( $cap ) { return user_can( $GLOBALS['qa']['uid'], $cap ); }
function admin_url( $p = '' ) { return 'https://envision-connect.com/wp-admin/' . $p; }
function content_url( $p = '' ) { return 'https://envision-connect.com/wp-content' . $p; }
function untrailingslashit( $s ) { return rtrim( $s, '/' ); }
function wp_json_encode( $v ) { return json_encode( $v ); }
function get_woocommerce_currency_symbol() { return '&pound;'; }
function get_permalink( $id ) { return 'https://envision-connect.com/product/p' . $id . '/'; }
function wp_enqueue_script( $h, $src, $deps, $ver, $args ) { $GLOBALS['qa']['enqueued'][ $h ] = compact( 'src', 'deps', 'ver', 'args' ); }
function wp_add_inline_script( $h, $js, $pos ) { $GLOBALS['qa']['inline'][ $h ] = compact( 'js', 'pos' ); }
function wp_add_inline_style( $h, $css ) { $GLOBALS['qa']['inline_css'][ $h ] = $css; }
function theme2exsel_has_human_route() { return $GLOBALS['qa']['human'] ?? true; }
function theme2exsel_assistant_panel_html( $kind ) { return '<section class="as" id="as-panel" data-page="' . $kind . '" hidden></section>'; }
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-widget.php';

$passed = 0;
function check( $name, $ok ) { global $passed; if ( ! $ok ) { fwrite( STDERR, "FAIL: $name\n" ); exit( 1 ); } $passed++; }
function did_litespeed_nocache() { foreach ( $GLOBALS['qa']['did'] as $d ) { if ( 'litespeed_control_set_nocache' === $d[0] ) { return true; } } return false; }
function claims_of( $assertion ) { $p = explode( '.', $assertion )[1]; return json_decode( base64_decode( strtr( $p, '-_', '+/' ) . str_repeat( '=', ( 4 - strlen( $p ) % 4 ) % 4 ) ), true ); }

/* --- routes --- */
foreach ( $GLOBALS['qa']['actions']['rest_api_init'] as $cb ) { $cb(); }
$r = $GLOBALS['qa']['routes'];
check( 'eleven routes registered (four of PR 294, five of card C2, two of WP2 negotiate)', array( '/t2x-catalogue/v1/search', '/t2x-catalogue/v1/export', '/t2x-catalogue/v1/live', '/t2x-assistant/v1/session', '/t2x-assistant/v1/turn', '/t2x-assistant/v1/order/request-code', '/t2x-assistant/v1/order/verify', '/t2x-assistant/v1/cart/confirm', '/t2x-assistant/v1/negotiate', '/t2x-assistant/v1/negotiate/accept', '/t2x-assistant/v1/forget' ) === array_keys( $r ) );
check( 'catalogue is GET only', 'GET' === $r['/t2x-catalogue/v1/search']['methods'] && 'GET' === $r['/t2x-catalogue/v1/export']['methods'] );
check( 'assistant routes are POST only', 'POST' === $r['/t2x-assistant/v1/session']['methods'] && 'POST' === $r['/t2x-assistant/v1/turn']['methods'] );
check( 'catalogue guarded by the signature check', 't2x_bridge_catalogue_permission' === $r['/t2x-catalogue/v1/search']['permission_callback'] && 't2x_bridge_catalogue_permission' === $r['/t2x-catalogue/v1/export']['permission_callback'] );

/* --- catalogue permission --- */
$now = time();
$_SERVER['REQUEST_URI'] = '/wp-json/t2x-catalogue/v1/search?q=nas&limit=2';
$sig  = t2x_bridge_sign( T2X_CATALOGUE_SECRET, $now, 'runtime-nonce-000001', 'GET', $_SERVER['REQUEST_URI'] );
$req  = new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig ), array( 'q' => 'nas', 'limit' => '2' ) );
$nc   = $GLOBALS['qa']['nocache'];
check( 'signed request allowed', true === t2x_bridge_catalogue_permission( $req ) );
check( 'catalogue response not cached', $GLOBALS['qa']['nocache'] > $nc && did_litespeed_nocache() );
check( 'Shield counter used for the catalogue limit', isset( $GLOBALS['qa']['bumps']['t2xc1m|'] ) );
// WordPress core re-runs the permission_callback on the SAME request after dispatch (rest_send_allow_header): that
// second run must give the same answer without claiming the nonce again, logging a replay or bumping the counter.
$bumps_before = $GLOBALS['qa']['bumps']['t2xc1m|'];
$log_before   = count( $GLOBALS['qa']['log'] );
check( 'same request checked again (Allow header) still allowed', true === t2x_bridge_catalogue_permission( $req ) );
check( 'second check of the same request bumps no counter', $GLOBALS['qa']['bumps']['t2xc1m|'] === $bumps_before );
check( 'second check of the same request logs nothing', count( $GLOBALS['qa']['log'] ) === $log_before );
// A replay is a new HTTP request carrying the same signature: a new request object.
$again = t2x_bridge_catalogue_permission( new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig ), array( 'q' => 'nas', 'limit' => '2' ) ) );
check( 'replayed request refused with 401', $again instanceof WP_Error && 401 === $again->data['status'] && 't2x_unauthorized' === $again->code );
check( 'replay logged through Shield', in_array( 't2x:catalogue_replayed', $GLOBALS['qa']['log'], true ) );
$replay_req = new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig ), array( 'q' => 'nas', 'limit' => '2' ) );
t2x_bridge_catalogue_permission( $replay_req );
$log_before = count( $GLOBALS['qa']['log'] );
$twice      = t2x_bridge_catalogue_permission( $replay_req );
check( 'a refused request checked again gives the same 401 and logs nothing more', $twice instanceof WP_Error && 401 === $twice->data['status'] && count( $GLOBALS['qa']['log'] ) === $log_before );
$none = t2x_bridge_catalogue_permission( new QA_Request( 'GET' ) );
check( 'unsigned request refused with the same 401', $none instanceof WP_Error && 401 === $none->data['status'] && $none->message === $again->message );
$_SERVER['REQUEST_URI'] = '/wp-json/t2x-catalogue/v1/search?q=nas&limit=100';
$moved = t2x_bridge_catalogue_permission( new QA_Request( 'GET', array( 'X-T2X-Signature' => t2x_bridge_sign( T2X_CATALOGUE_SECRET, $now, 'runtime-nonce-000002', 'GET', '/wp-json/t2x-catalogue/v1/search?q=nas&limit=2' ) ) ) );
check( 'signature for another query refused', $moved instanceof WP_Error && 401 === $moved->data['status'] );

/* --- search --- */
$dir = sys_get_temp_dir() . '/t2x-bridge-test-' . getmypid() . '/';
@mkdir( $dir, 0700, true );
file_put_contents( $dir . 'index.json', json_encode( array( 'built' => '2026-11-14T03:00:00+00:00', 'docs' => array(
	array( 'id' => 11, 't' => 'Synology DS923+', 'b' => 'Synology', 's' => 'DS923+', 'c' => 'NAS', 'u' => '/product/ds923/', 'm' => '/wp-content/uploads/ds923-150x150.jpg', 'k' => 1, 'g' => array( 12, 5 ) ),
	array( 'id' => 22, 't' => 'QNAP TS-464', 'b' => 'QNAP', 's' => 'TS-464', 'c' => 'NAS', 'u' => '/product/ts464/', 'm' => '', 'k' => 0, 'g' => array( 12, 5 ) ),
	array( 'id' => 33, 't' => 'Gone product', 'b' => '', 's' => '', 'c' => '', 'u' => '/product/gone/', 'm' => '', 'k' => 0, 'g' => array() ),
) ) ) );
$GLOBALS['qa']['index_dir'] = $dir;
$GLOBALS['qa']['meta'] = array(
	11 => array( '_exsel_upi' => 'GTIN-04711174724741', '_sku' => 'DS923+', 'envision_gtin14' => '04711174724741', '_global_unique_id' => '4711174724741', 'ff_mpn' => 'DS923+' ),
	22 => array( '_sku' => 'TS-464-8G', 'envision_gtin14' => 'bad', 'ff_mpn' => 'TS-464-8G' ),
);
$res = t2x_bridge_search( new QA_Request( 'GET', array(), array( 'q' => 'nas', 'limit' => '2' ) ) );
check( 'search answers 200, uncacheable', $res instanceof WP_REST_Response && 200 === $res->status && 'no-store, private' === $res->headers['Cache-Control'] );
check( 'search keeps the engine rank order', array( 22, 11 ) === $res->data['ids'] && 1 === $res->data['items'][0]['rank'] && 22 === $res->data['items'][0]['id'] );
check( 'search item shape', T2X_BRIDGE_SEARCH_KEYS === array_keys( $res->data['items'][1] ) );
check( 'search item fields', 'DS923+' === $res->data['items'][1]['sku'] && '04711174724741' === $res->data['items'][1]['envision_gtin14'] && 'https://envision-connect.com/product/ds923/' === $res->data['items'][1]['permalink'] );
check( 'bad gtin14 stamp not passed on', '' === $res->data['items'][0]['envision_gtin14'] );
check( 'search meta loaded in one batch', array( 22, 11 ) === $GLOBALS['qa']['primed'] );
check( 'search carries no price or stock', false === strpos( json_encode( $res->data ), 'price' ) && false === strpos( json_encode( $res->data ), 'stock' ) );
$bad = t2x_bridge_search( new QA_Request( 'GET', array(), array( 'q' => '' ) ) );
check( 'empty query refused', $bad instanceof WP_Error && 400 === $bad->data['status'] );

/* --- signed query parameters only (Codex PR 294 R1 finding 1) --- */
$_SERVER['REQUEST_URI'] = '/wp-json/t2x-catalogue/v1/search?q=nas&limit=2';
$sig3 = t2x_bridge_sign( T2X_CATALOGUE_SECRET, $now, 'runtime-nonce-000003', 'GET', $_SERVER['REQUEST_URI'] );
$json = new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig3, 'Content-Type' => 'application/json' ), array( 'q' => 'nas', 'limit' => '2' ), '{"q":"evil","limit":100,"cat":7}' );
check( 'premise: WordPress parameter order lets a JSON body outrank the signed query', 'evil' === $json->get_param( 'q' ) && 100 === $json->get_param( 'limit' ) );
$jr = t2x_bridge_catalogue_permission( $json );
check( 'signed request with a JSON body refused with 400', $jr instanceof WP_Error && 400 === $jr->data['status'] && 't2x_body' === $jr->code );
check( 'body refusal logged', in_array( 't2x:catalogue_body', $GLOBALS['qa']['log'], true ) );
check( 'a refused body does not use up the signed nonce', true === t2x_bridge_catalogue_permission( new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig3 ), array( 'q' => 'nas', 'limit' => '2' ) ) ) );
$form = new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig3, 'Content-Type' => 'application/x-www-form-urlencoded' ), array( 'q' => 'nas', 'limit' => '2' ), 'q=evil' );
check( 'premise: a form body outranks the query too', 'evil' === $form->get_param( 'q' ) );
$fr = t2x_bridge_catalogue_permission( $form );
check( 'signed request with a form body refused with 400', $fr instanceof WP_Error && 400 === $fr->data['status'] );
$rr = t2x_bridge_catalogue_permission( new QA_Request( 'GET', array( 'X-T2X-Signature' => $sig3 ), array( 'q' => 'nas' ), 'x' ) );
check( 'signed request with any raw body refused with 400', $rr instanceof WP_Error && 400 === $rr->data['status'] );
$sj = t2x_bridge_search( $json );
check( 'search reads the signed query only, never the JSON body', 'nas' === $sj->data['query'] && 0 === $sj->data['cat'] && array( 22, 11 ) === $sj->data['ids'] );

/* --- export --- */
$GLOBALS['qa']['products'] = array( 11 => new QA_Product( 11, 'publish', '412.80', true ), 22 => new QA_Product( 22, 'publish', '', false ), 33 => new QA_Product( 33, 'draft', '5', true ) );
$GLOBALS['qa']['meta'][11] += array( '_thumbnail_id' => '501', '_product_image_gallery' => '502,501' );
$GLOBALS['qa']['cache']        = array( 'posts' => array(), 'meta' => array(), 'terms' => array(), 'cats' => false );   // cold cache
$GLOBALS['qa']['cold_queries'] = 0;
$GLOBALS['qa']['prime_calls']  = array();
$ex = t2x_bridge_export( new QA_Request( 'GET', array( 'Content-Type' => 'application/json' ), array( 'page' => '1', 'per_page' => '2' ), '' ) );
check( 'export from a cold cache: no per-product query (Codex R1 finding 6)', 0 === $GLOBALS['qa']['cold_queries'] );
check( 'export primes in batches: posts+terms+meta, terms, meta, categories, attachments', array( 'posts', 'terms', 'meta', 'cats', 'posts' ) === array_column( $GLOBALS['qa']['prime_calls'], 0 ) );
check( 'products primed with terms and meta as one page', array( 'posts', array( 11, 22 ), true, true ) === $GLOBALS['qa']['prime_calls'][0] );
check( 'attachments primed once each, with their meta', array( 'posts', array( 501, 502 ), false, true ) === $GLOBALS['qa']['prime_calls'][4] );
$ejs = t2x_bridge_export( new QA_Request( 'GET', array( 'Content-Type' => 'application/json' ), array( 'page' => '1', 'per_page' => '2' ), '{"page":2,"per_page":1}' ) );
check( 'export reads the signed query only, never the JSON body', 1 === $ejs->data['page'] && 2 === $ejs->data['per_page'] );
$GLOBALS['qa']['prime_calls'] = array();
t2x_bridge_export( new QA_Request( 'GET', array(), array( 'page' => '1', 'per_page' => '3' ) ) );
check( 'a bigger page costs the same number of batch loads (categories once per request)', array( 'posts', 'terms', 'meta', 'posts' ) === array_column( $GLOBALS['qa']['prime_calls'], 0 ) );
check( 'export answers 200, uncacheable', $ex instanceof WP_REST_Response && 200 === $ex->status && 'no-store, private' === $ex->headers['Cache-Control'] );
check( 'export paging', 1 === $ex->data['page'] && 2 === $ex->data['per_page'] && 3 === $ex->data['total'] && 2 === $ex->data['pages'] && 2 === count( $ex->data['items'] ) );
$one = $ex->data['items'][0];
check( 'export record shape', T2X_BRIDGE_EXPORT_KEYS === array_keys( $one ) );
check( 'export record values', 11 === $one['id'] && 'Synology DS923+' === $one['title'] && 'DS923+' === $one['mpn'] && '4711174724741' === $one['_global_unique_id'] );
check( 'export price band only', array( 'currency' => 'GBP', 'band' => '250-1000' ) === $one['price_band'] && false === strpos( json_encode( $ex->data ), '412' ) );
check( 'export category path root to leaf', array( array( 'id' => 5, 'name' => 'Storage' ), array( 'id' => 12, 'name' => 'NAS & drives' ) ) === $one['category_path'] );
check( 'export images full size, featured first, no duplicates', array( 'https://envision-connect.com/wp-content/uploads/img-501-full.jpg', 'https://envision-connect.com/wp-content/uploads/img-502-full.jpg' ) === $one['images'] );
check( 'export short description (no theme helper: stripped text)', '4 bays2.5GbE' === $one['short_description'] );
check( 'export updated_at in UTC', gmdate( 'Y-m-d\TH:i:s\Z', 1794600000 ) === $one['updated_at'] );
check( 'no price means no band, live stock flag', null === $ex->data['items'][1]['price_band'] && false === $ex->data['items'][1]['in_stock'] );
$ex2 = t2x_bridge_export( new QA_Request( 'GET', array(), array( 'page' => '2', 'per_page' => '2' ) ) );
check( 'unpublished product skipped and counted', 0 === count( $ex2->data['items'] ) && 1 === $ex2->data['skipped'] );
$GLOBALS['qa']['index_dir'] = $dir . 'missing/';
// The index is read once per request (static); a new process would see it missing. Prove the 503 branch on the pure map.
check( 'missing index refused by the map', null === t2x_bridge_index_map( json_decode( 'false', true ) ) );
$GLOBALS['qa']['index_dir'] = $dir;

/* --- session --- */
$_COOKIE = array();
$nc      = $GLOBALS['qa']['nocache'];
$s       = t2x_bridge_session( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com' ) ) );
check( 'session issued', $s instanceof WP_REST_Response && 200 === $s->status && 1 === preg_match( '/^[a-f0-9]{64}$/', $s->data['csrf'] ) );
check( 'session response not cached', $GLOBALS['qa']['nocache'] > $nc && 'no-store, private' === $s->headers['Cache-Control'] && did_litespeed_nocache() );
list( $raw, $opts ) = $GLOBALS['qa']['cookie'];
check( 'cookie value is a 64-hex random id', 1 === preg_match( '/^[a-f0-9]{64}$/', $raw ) );
check( 'cookie flags httpOnly, Secure, SameSite=Lax', true === $opts['httponly'] && true === $opts['secure'] && 'Lax' === $opts['samesite'] );
check( 'cookie scoped to the assistant routes', '/wp-json/t2x-assistant/v1/' === $opts['path'] );
check( 'cookie lives at most 24 h', $opts['expires'] <= time() + 86400 && $opts['expires'] >= time() + 86000 );
check( 'guest session: essential, not trade', 'essential' === $s->data['consent'] && false === $s->data['trade'] );
$key = 't2x_as_' . t2x_bridge_session_key( $raw, t2x_bridge_salt() );
check( 'session stored under a derived key, cookie value never stored', isset( $GLOBALS['qa']['transients'][ $key ] ) && false === strpos( json_encode( $GLOBALS['qa']['transients'] ), $raw ) );
$x = t2x_bridge_session( new QA_Request( 'POST', array( 'Origin' => 'https://evil.example' ) ) );
check( 'cross-site session request refused', $x instanceof WP_Error && 403 === $x->data['status'] );

/* --- turn --- */
$_COOKIE = array( T2X_BRIDGE_COOKIE => $raw );
$csrf    = $s->data['csrf'];
$GLOBALS['qa']['upstream'] = array( 'code' => 200, 'body' => '{"reply":"Here are two NAS units.","items":[22,11]}' );
$t = t2x_bridge_turn( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $csrf ), array(), '{"message":"4 bay nas"}' ) );
check( 'turn answered with the assistant reply', $t instanceof WP_REST_Response && 200 === $t->status && 'Here are two NAS units.' === $t->data['reply'] );
check( 'turn not cached', 'no-store, private' === $t->headers['Cache-Control'] );
list( $url, $args ) = $GLOBALS['qa']['posted'];
check( 'forwarded to the configured assistant URL, no redirects', T2X_ASSISTANT_URL === $url && 0 === $args['redirection'] );
check( 'body forwarded unchanged', '{"message":"4 bay nas"}' === $args['body'] );
$a = $args['headers']['X-T2X-Assertion'];
check( 'assertion attached in the documented format', 1 === preg_match( '/^v1\.[A-Za-z0-9_-]+\.[a-f0-9]{64}$/', $a ) );
$parts = explode( '.', $a );
check( 'assertion signed with the assertion secret', hash_equals( hash_hmac( 'sha256', $parts[1], ENVISION_ASSERTION_SECRET ), $parts[2] ) );
$c = claims_of( $a );
check( 'assertion claims for a guest', 'essential' === $c['consent'] && null === $c['trade_customer_id'] && $c['exp'] >= time() + 59 && $c['exp'] <= time() + 61 && 32 === strlen( $c['nonce'] ) );
check( 'assertion sid is not the cookie value', $c['sid'] !== $raw && false === strpos( $a, $raw ) && $c['sid'] === t2x_bridge_public_sid( $raw, t2x_bridge_salt() ) );
check( 'browser credentials never forwarded', ! isset( $args['headers']['Cookie'] ) && ! isset( $args['headers']['X-T2X-CSRF'] ) );
t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '{"message":"again"}' ) );
check( 'each turn has a new assertion nonce', claims_of( $GLOBALS['qa']['posted'][1]['headers']['X-T2X-Assertion'] )['nonce'] !== $c['nonce'] );
check( 'Shield counters used per IP and per session', isset( $GLOBALS['qa']['bumps']['t2xt1m|'] ) && 1 === count( array_filter( array_keys( $GLOBALS['qa']['bumps'] ), static function ( $k ) { return 0 === strpos( $k, 't2xt1h|' ) && strlen( $k ) > 8; } ) ) );

$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => str_repeat( '0', 64 ) ), array(), '{"message":"x"}' ) );
check( 'wrong CSRF token refused', $w instanceof WP_Error && 403 === $w->data['status'] );
$w = t2x_bridge_turn( new QA_Request( 'POST', array(), array(), '{"message":"x"}' ) );
check( 'missing CSRF token refused', $w instanceof WP_Error && 403 === $w->data['status'] );
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'Origin' => 'https://evil.example', 'X-T2X-CSRF' => $csrf ), array(), '{"message":"x"}' ) );
check( 'cross-site turn refused', $w instanceof WP_Error && 403 === $w->data['status'] );
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '[1,2]' ) );
check( 'non-object body refused', $w instanceof WP_Error && 400 === $w->data['status'] );
$GLOBALS['qa']['upstream'] = array( 'code' => 500, 'body' => '{"error":"internal detail"}' );
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '{"message":"x"}' ) );
check( 'assistant failure becomes a plain 502, no detail passed on', $w instanceof WP_Error && 502 === $w->data['status'] && false === strpos( $w->message, 'internal' ) );
$GLOBALS['qa']['upstream'] = new WP_Error( 'http_request_failed', 'timeout' );
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '{"message":"x"}' ) );
check( 'unreachable assistant becomes 502', $w instanceof WP_Error && 502 === $w->data['status'] );
$GLOBALS['qa']['upstream'] = array( 'code' => 429, 'body' => '{"error":"rate"}' );
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '{"message":"x"}' ) );
check( 'assistant 4xx passed through', $w instanceof WP_REST_Response && 429 === $w->status );

// Consent changes: the session must rotate before the next turn.
$GLOBALS['qa']['functional'] = true;
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '{"message":"x"}' ) );
check( 'consent change requires a new session', $w instanceof WP_Error && 409 === $w->data['status'] && 't2x_session_rotate' === $w->code );
$created = $GLOBALS['qa']['transients'][ $key ]['created'];
$s2 = t2x_bridge_session( new QA_Request( 'POST' ) );
list( $raw2, $opts2 ) = $GLOBALS['qa']['cookie'];
check( 'rotation issues a new id and CSRF token', $raw2 !== $raw && $s2->data['csrf'] !== $csrf && 'functional' === $s2->data['consent'] );
check( 'rotation deletes the old session', ! isset( $GLOBALS['qa']['transients'][ $key ] ) );
$key2 = 't2x_as_' . t2x_bridge_session_key( $raw2, t2x_bridge_salt() );
check( 'rotation keeps the 24-hour clock', $created === $GLOBALS['qa']['transients'][ $key2 ]['created'] && $opts2['expires'] === $created + 86400 );
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrf ), array(), '{"message":"x"}' ) );
check( 'old cookie no longer works', $w instanceof WP_Error && 401 === $w->data['status'] );

// Signed-in trade customer.
$_COOKIE = array( T2X_BRIDGE_COOKIE => $raw2 );
$GLOBALS['qa']['uid'] = 42;
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s2->data['csrf'] ), array(), '{"message":"x"}' ) );
check( 'login requires a new session', $w instanceof WP_Error && 409 === $w->data['status'] );
$s3 = t2x_bridge_session( new QA_Request( 'POST' ) );
$_COOKIE = array( T2X_BRIDGE_COOKIE => $GLOBALS['qa']['cookie'][0] );
$GLOBALS['qa']['upstream'] = array( 'code' => 200, 'body' => '{"reply":"ok"}' );
$t = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s3->data['csrf'] ), array(), '{"message":"x"}' ) );
$c = claims_of( $GLOBALS['qa']['posted'][1]['headers']['X-T2X-Assertion'] );
check( 'trade customer id and functional consent in the assertion', true === $s3->data['trade'] && 200 === $t->status && 42 === $c['trade_customer_id'] && 'functional' === $c['consent'] );

// Idle expiry.
$k3 = 't2x_as_' . t2x_bridge_session_key( $_COOKIE[ T2X_BRIDGE_COOKIE ], t2x_bridge_salt() );
$GLOBALS['qa']['transients'][ $k3 ]['last'] = time() - 1801;
$w = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s3->data['csrf'] ), array(), '{"message":"x"}' ) );
check( 'idle session ended and removed', $w instanceof WP_Error && 401 === $w->data['status'] && ! isset( $GLOBALS['qa']['transients'][ $k3 ] ) );

// Per-session limit: 60 an hour.
$s4 = t2x_bridge_session( new QA_Request( 'POST' ) );
$_COOKIE = array( T2X_BRIDGE_COOKIE => $GLOBALS['qa']['cookie'][0] );
$GLOBALS['qa']['bumps'] = array();
$codes = array();
for ( $i = 1; $i <= 61; $i++ ) {
	$GLOBALS['qa']['bumps']['t2xt1m|'] = 0;   // keep the per-IP minute counter out of this check
	$o = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s4->data['csrf'] ), array(), '{"message":"x"}' ) );
	$codes[ $i ] = $o instanceof WP_Error ? $o->data['status'] : $o->status;
}
check( '60 turns an hour allowed, the 61st refused', 200 === $codes[60] && 429 === $codes[61] );
$GLOBALS['qa']['bumps'] = array();
$codes = array();
for ( $i = 1; $i <= 31; $i++ ) {
	$o = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s4->data['csrf'] ), array(), '{"message":"x"}' ) );
	$codes[ $i ] = $o instanceof WP_Error ? $o->data['status'] : $o->status;
}
check( '30 turns a minute per IP allowed, the 31st refused', 200 === $codes[30] && 429 === $codes[31] );

/* --- rotation keeps the hourly allowance (Codex PR 294 R1 finding 3) --- */
$_COOKIE = array();
$s5      = t2x_bridge_session( new QA_Request( 'POST' ) );
$raw5    = $GLOBALS['qa']['cookie'][0];
$_COOKIE = array( T2X_BRIDGE_COOKIE => $raw5 );
$GLOBALS['qa']['bumps'] = array();
for ( $i = 1; $i <= 60; $i++ ) {
	$GLOBALS['qa']['bumps']['t2xt1m|'] = 0;
	$o = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s5->data['csrf'] ), array(), '{"message":"x"}' ) );
}
check( 'premise: the hourly allowance is used up', $o instanceof WP_REST_Response && 200 === $o->status );
$rec5 = $GLOBALS['qa']['transients'][ 't2x_as_' . t2x_bridge_session_key( $raw5, t2x_bridge_salt() ) ];
$s6   = t2x_bridge_session( new QA_Request( 'POST' ) );   // rotate with the live cookie
$raw6 = $GLOBALS['qa']['cookie'][0];
$_COOKIE = array( T2X_BRIDGE_COOKIE => $raw6 );
$rec6 = $GLOBALS['qa']['transients'][ 't2x_as_' . t2x_bridge_session_key( $raw6, t2x_bridge_salt() ) ];
check( 'rotation carries the rate-limit id over', $raw6 !== $raw5 && 1 === preg_match( '/^[a-f0-9]{32}$/', $rec5['rl'] ) && $rec5['rl'] === $rec6['rl'] );
$GLOBALS['qa']['bumps']['t2xt1m|'] = 0;
$o = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $s6->data['csrf'] ), array(), '{"message":"x"}' ) );
check( 'exhaust, rotate: still limited', $o instanceof WP_Error && 429 === $o->data['status'] );
$_COOKIE = array();
t2x_bridge_session( new QA_Request( 'POST' ) );
$rec7 = $GLOBALS['qa']['transients'][ 't2x_as_' . t2x_bridge_session_key( $GLOBALS['qa']['cookie'][0], t2x_bridge_salt() ) ];
check( 'a brand-new session (no cookie) gets its own id, bounded by the per-IP issue limit', $rec7['rl'] !== $rec6['rl'] );
check( 'no counter of its own: every count went to Shield, no bridge transient counter', array() === array_filter( array_keys( $GLOBALS['qa']['transients'] ), static function ( $k ) { return 0 === strpos( $k, 't2x_rl_' ); } ) );

/* --- single-use nonce claims (Codex PR 294 R1 finding 2) --- */
$db = $GLOBALS['wpdb'];
$t0 = time();
$k1 = t2x_bridge_nonce_key( 'claim-nonce-00000001' );
check( 'first claim wins', true === t2x_bridge_claim_nonce( 'claim-nonce-00000001', $t0 ) );
check( 'claim stored non-autoloaded with its expiry, not the nonce', array( 'value' => sprintf( '%010d', $t0 + 900 ), 'autoload' => 'no' ) === $db->rows[ $k1 ] && false === strpos( $k1, 'claim-nonce' ) );
check( 'duplicate claim refused', false === t2x_bridge_claim_nonce( 'claim-nonce-00000001', $t0 + 1 ) );
$before = count( $db->log );
$wins   = (int) t2x_bridge_claim_nonce( 'race-nonce-000000001', $t0 ) + (int) t2x_bridge_claim_nonce( 'race-nonce-000000001', $t0 );
check( 'two racing claims: exactly one wins', 1 === $wins );
check( 'a claim is one atomic INSERT IGNORE, never read-then-write', array( 0 ) === array_values( array_unique( array_map( static function ( $q ) { return 0 === strpos( $q, 'INSERT IGNORE' ) || 0 === strpos( $q, 'DELETE' ) ? 0 : 1; }, array_slice( $db->log, $before ) ) ) ) && array() === array_filter( array_keys( $GLOBALS['qa']['transients'] ), static function ( $k ) { return 0 === strpos( $k, 't2x_cn_' ); } ) );
$db->fail = true;
check( 'storage failure refused (fail closed)', false === t2x_bridge_claim_nonce( 'fail-nonce-000000001', $t0 ) );
$_SERVER['REQUEST_URI'] = '/wp-json/t2x-catalogue/v1/export?page=1';
$fl = t2x_bridge_catalogue_permission( new QA_Request( 'GET', array( 'X-T2X-Signature' => t2x_bridge_sign( T2X_CATALOGUE_SECRET, $t0, 'fail-nonce-000000002', 'GET', $_SERVER['REQUEST_URI'] ) ), array( 'page' => '1' ) ) );
check( 'signed request refused when its nonce cannot be stored', $fl instanceof WP_Error && 401 === $fl->data['status'] );
$db->fail = false;
// Boundary: a signature dated +300 s is on time until t0 + 600; its claim (t0 + 900) must outlive that.
$target = '/wp-json/t2x-catalogue/v1/export?page=2';
$hf     = t2x_bridge_sign( T2X_CATALOGUE_SECRET, $t0 + 300, 'future-nonce-0000001', 'GET', $target );
$at     = static function ( int $when ) { return static function ( string $n ) use ( $when ): bool { return t2x_bridge_claim_nonce( $n, $when ); }; };
check( 'future-dated signature accepted once', '' === t2x_bridge_signature_problem( $hf, T2X_CATALOGUE_SECRET, 'GET', $target, $t0, $at( $t0 ) ) );
t2x_bridge_nonce_gc( $t0 + 600 );
check( 'clean-up at the end of its window keeps the claim', isset( $db->rows[ t2x_bridge_nonce_key( 'future-nonce-0000001' ) ] ) );
check( 'replay at the last on-time second refused', 'replayed' === t2x_bridge_signature_problem( $hf, T2X_CATALOGUE_SECRET, 'GET', $target, $t0 + 600, $at( $t0 + 600 ) ) );
t2x_bridge_nonce_gc( $t0 + 901 );
check( 'expired claims cleaned up', ! isset( $db->rows[ t2x_bridge_nonce_key( 'future-nonce-0000001' ) ] ) && ! isset( $db->rows[ $k1 ] ) );
check( 'once its claim is gone the signature is long expired', 'expired' === t2x_bridge_signature_problem( $hf, T2X_CATALOGUE_SECRET, 'GET', $target, $t0 + 901, $at( $t0 + 901 ) ) );
check( 'clean-up deletes only nonce claims, in bounded batches', false !== strpos( implode( "\n", $db->log ), 'LIMIT %d' ) );
// Persistent object cache: wp_cache_add() is the atomic claim, its result is checked.
$GLOBALS['qa']['ext_cache'] = true;
check( 'object cache: first claim wins', true === t2x_bridge_claim_nonce( 'cache-nonce-00000001', $t0 ) );
check( 'object cache: duplicate refused', false === t2x_bridge_claim_nonce( 'cache-nonce-00000001', $t0 ) );
check( 'object cache: claim kept for the whole window', 900 === $GLOBALS['qa']['cache_add'][ 't2x_bridge|' . t2x_bridge_nonce_key( 'cache-nonce-00000001' ) ][1] );
$GLOBALS['qa']['cache_fail'] = true;
check( 'object cache: storage failure refused', false === t2x_bridge_claim_nonce( 'cache-nonce-00000002', $t0 ) );
$GLOBALS['qa']['cache_fail'] = false;
$GLOBALS['qa']['ext_cache']  = false;

/* ================= P2 tools (card C2) ================= */
/** A fresh session for $uid; the cookie is set in $_COOKIE and the CSRF token returned. */
function qa_session( int $uid, bool $functional = false ): string {
	$GLOBALS['qa']['uid']        = $uid;
	$GLOBALS['qa']['functional'] = $functional;
	$GLOBALS['qa']['bumps']      = array();
	$_COOKIE                     = array();
	$s                           = t2x_bridge_session( new QA_Request( 'POST' ) );
	$_COOKIE                     = array( T2X_BRIDGE_COOKIE => $GLOBALS['qa']['cookie'][0] );
	return $s->data['csrf'];
}
function qa_post( string $fn, string $csrf, array $body ) {
	return $fn( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $csrf, 'Content-Type' => 'application/json' ), array(), (string) json_encode( $body ) ) );
}
function qa_status( $r ) { return $r instanceof WP_Error ? $r->data['status'] : $r->status; }
function qa_rl(): string { return t2x_bridge_rl_subject( $GLOBALS['qa']['transients'][ 't2x_as_' . t2x_bridge_session_key( $_COOKIE[ T2X_BRIDGE_COOKIE ], t2x_bridge_salt() ) ], '' ); }
/** Run every queued mail job (as Action Scheduler would) and return the codes mailed, in order. */
function qa_run_jobs(): array {
	$codes = array();
	$jobs  = $GLOBALS['qa']['queued'];
	$GLOBALS['qa']['queued'] = array();
	foreach ( $jobs as $j ) {
		$before = count( $GLOBALS['qa']['mails'] );
		foreach ( $GLOBALS['qa']['actions'][ $j[0] ] as $cb ) { $cb( ...$j[1] ); }
		if ( count( $GLOBALS['qa']['mails'] ) > $before && preg_match( '/>(\d{6})</', end( $GLOBALS['qa']['mails'] )[3], $m ) ) { $codes[] = $m[1]; }
	}
	return $codes;
}
function qa_wrong( string $code ): string { return str_pad( (string) ( ( (int) $code + 1 ) % 1000000 ), 6, '0', STR_PAD_LEFT ); }
/** The operations one call performs (storage, lookups, queueing, logging), without their arguments. */
function qa_ops_of( callable $fn ): array { $GLOBALS['qa']['ops'] = array(); $fn(); return $GLOBALS['qa']['ops']; }

/* --- routes --- */
$GLOBALS['qa']['routes'] = array();
foreach ( $GLOBALS['qa']['actions']['rest_api_init'] as $cb ) { $cb(); }
$r = $GLOBALS['qa']['routes'];
check( 'C2: live is a signed catalogue GET', 'GET' === $r['/t2x-catalogue/v1/live']['methods'] && 't2x_bridge_catalogue_permission' === $r['/t2x-catalogue/v1/live']['permission_callback'] && 't2x_bridge_live' === $r['/t2x-catalogue/v1/live']['callback'] );
foreach ( array( '/order/request-code' => 't2x_bridge_order_request_code', '/order/verify' => 't2x_bridge_order_verify', '/cart/confirm' => 't2x_bridge_cart_confirm', '/forget' => 't2x_bridge_forget' ) as $route => $cb ) {
	check( "C2: $route is POST to $cb", 'POST' === $r[ '/t2x-assistant/v1' . $route ]['methods'] && $cb === $r[ '/t2x-assistant/v1' . $route ]['callback'] );
}
check( 'C2: the order-code mail job is hooked', array( 't2x_bridge_order_mail_job' ) === $GLOBALS['qa']['actions'][ T2X_BRIDGE_MAIL_HOOK ] );
$_SERVER['REQUEST_URI'] = '/wp-json/t2x-catalogue/v1/live?ids=11%2C22';
check( 'C2: live passes the catalogue signature check', true === t2x_bridge_catalogue_permission( new QA_Request( 'GET', array( 'X-T2X-Signature' => t2x_bridge_sign( T2X_CATALOGUE_SECRET, time(), 'live-nonce-000000001', 'GET', $_SERVER['REQUEST_URI'] ) ), array( 'ids' => '11,22' ) ) ) );
$lu = t2x_bridge_catalogue_permission( new QA_Request( 'GET', array(), array( 'ids' => '11' ) ) );
check( 'C2: unsigned live refused with the catalogue 401', $lu instanceof WP_Error && 401 === $lu->data['status'] );

/* --- stubs refuse invented methods (Codex R1 finding 1) --- */
$threw = false;
try { $GLOBALS['qa']['products'][11]->get_post_password(); } catch ( BadMethodCallException $e ) { $threw = true; }
check( 'C2 stubs: a product stub refuses a method WC_Product does not have', $threw );

/* --- trade identity (Codex R1 finding 2) --- */
check( 'C2 trade: a signed-in customer account is a trade customer', 42 === t2x_bridge_trade_id( 42 ) );
check( 'C2 trade: guests, unknown ids, editors and shop managers are not', 0 === t2x_bridge_trade_id( 0 ) && 0 === t2x_bridge_trade_id( 999 ) && 0 === t2x_bridge_trade_id( 7 ) && 0 === t2x_bridge_trade_id( 8 ) );
check( 'C2 trade: the store rule it mirrors is a login, not an approval (premise, real envision_trade_purchasable)', ( function () { $GLOBALS['qa']['uid'] = 43; $a = envision_trade_purchasable( true ); $GLOBALS['qa']['uid'] = 0; $b = envision_trade_purchasable( true ); return $a && ! $b; } )() );
$csrf8 = qa_session( 8 );
$GLOBALS['qa']['upstream'] = array( 'code' => 200, 'body' => '{"reply":"ok"}' );
qa_post( 't2x_bridge_turn', $csrf8, array( 'message' => 'x' ) );
$c8 = claims_of( $GLOBALS['qa']['posted'][1]['headers']['X-T2X-Assertion'] );
check( 'C2 trade: a shop manager\'s assertion carries no trade id', null === $c8['trade_customer_id'] );

/* --- live facts --- */
$GLOBALS['qa']['uid']             = 0;
$GLOBALS['qa']['products'][44]    = new QA_Product( 44, 'publish', '9.99', false );
$GLOBALS['qa']['products'][45]    = new QA_Product( 45, 'publish', '19.99', true );
$GLOBALS['qa']['post_password'][45] = 'secret-preview';
$GLOBALS['qa']['manage']          = array( 11 => true, 44 => true );
$GLOBALS['qa']['stock_qty']       = array( 11 => 4321, 44 => 0 );
$GLOBALS['qa']['trade_price'][11] = '400.00';
$GLOBALS['qa']['meta'][11]       += array( 'ff_moq' => '12', '_supplier_cost' => '301.17', 'envision_supplier' => 'ITScope' );
$lv = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => '11,22,44,33,45,999' ) ) );
check( 'C2 live: 200, uncacheable, guest view', $lv instanceof WP_REST_Response && 200 === $lv->status && 'no-store, private' === $lv->headers['Cache-Control'] && 'guest' === $lv->data['viewer'] );
check( 'C2 live: unpublished, password-protected and unknown ids listed as missing', array( 11, 22, 44 ) === array_column( $lv->data['items'], 'id' ) && array( 33, 45, 999 ) === $lv->data['missing'] );
$g11 = $lv->data['items'][0];
check( 'C2 live: record keys', T2X_BRIDGE_LIVE_KEYS === array_keys( $g11 ) );
check( 'C2 live: guest sees the shelf price exactly as the page shows it (GB, 20%)', array( 'amount' => '412.80', 'currency' => 'GBP', 'incl_vat' => false, 'label' => '£412.80 excl. VAT VAT £82.56 Total incl. VAT £495.36' ) === $g11['price_display'] );
check( 'C2 live: guest cannot buy (the real trade login rule)', false === $g11['purchasable'] && false === $g11['price_on_enquiry'] );
check( 'C2 live: moq from the store meta, stock as a band', 12 === $g11['moq'] && 'ok' === $g11['in_stock_qty_band'] && 'instock' === $g11['stock_status'] );
check( 'C2 live: no price is price on enquiry', null === $lv->data['items'][1]['price_display'] && true === $lv->data['items'][1]['price_on_enquiry'] && 'none' === $lv->data['items'][1]['in_stock_qty_band'] );
check( 'C2 live: counted zero is none and out of stock', 'none' === $lv->data['items'][2]['in_stock_qty_band'] && 'outofstock' === $lv->data['items'][2]['stock_status'] );
$lvj = json_encode( $lv->data );
check( 'C2 live: no count, cost or supplier in the answer', false === strpos( $lvj, '4321' ) && false === strpos( $lvj, '301.17' ) && false === stripos( $lvj, 'itscope' ) && false === strpos( $lvj, 'cost' ) && false === strpos( $lvj, 'supplier' ) );
// Trade customers in GB and NL (Codex R1 finding 3): the Woo customer is theirs while the facts are read, then restored.
$GLOBALS['qa']['countries'] = array( 42 => 'NL', 43 => 'GB' );
$req_customer               = new WC_Customer( 0 );
$GLOBALS['qa']['wc']->customer = $req_customer;
$GLOBALS['qa']['set_user']  = array();
$lnl = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => '11', 'trade_customer_id' => '42' ) ) );
$lgb = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => '11', 'trade_customer_id' => '43' ) ) );
check( 'C2 live: a trade customer sees their price and can buy', 'trade' === $lnl->data['viewer'] && '400.00' === $lnl->data['items'][0]['price_display']['amount'] && true === $lnl->data['items'][0]['purchasable'] );
check( 'C2 live: NL label with NL VAT', '£400.00 excl. VAT VAT £84.00 Total incl. VAT £484.00' === $lnl->data['items'][0]['price_display']['label'] && false === $lnl->data['items'][0]['price_display']['incl_vat'] );
check( 'C2 live: GB label with GB VAT', '£400.00 excl. VAT VAT £80.00 Total incl. VAT £480.00' === $lgb->data['items'][0]['price_display']['label'] );
check( 'C2 live: the request\'s user and Woo customer are restored afterwards', 0 === get_current_user_id() && $req_customer === $GLOBALS['qa']['wc']->customer && array( 42, 0, 43, 0 ) === $GLOBALS['qa']['set_user'] );
$GLOBALS['qa']['wc']->customer = null;
$GLOBALS['qa']['set_user'] = array();
$ls = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => '11', 'trade_customer_id' => '7' ) ) );
$lm = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => '11', 'trade_customer_id' => '8' ) ) );
$ln = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => '11', 'trade_customer_id' => '999' ) ) );
check( 'C2 live: staff or unknown ids get the guest view, nobody is switched', 'guest' === $ls->data['viewer'] && 'guest' === $lm->data['viewer'] && 'guest' === $ln->data['viewer'] && array() === $GLOBALS['qa']['set_user'] && '412.80' === $ls->data['items'][0]['price_display']['amount'] );
$lb = t2x_bridge_live( new QA_Request( 'GET', array(), array( 'ids' => implode( ',', range( 1, 21 ) ) ) ) );
check( 'C2 live: more than 20 ids refused', $lb instanceof WP_Error && 400 === $lb->data['status'] );
$lj2 = t2x_bridge_live( new QA_Request( 'GET', array( 'Content-Type' => 'application/json' ), array( 'ids' => '22' ), '{"ids":"11","trade_customer_id":42}' ) );
check( 'C2 live: reads the signed query only', array( 22 ) === array_column( $lj2->data['items'], 'id' ) && 'guest' === $lj2->data['viewer'] );

/* --- order status: request a code --- */
$tnow = time();
$GLOBALS['qa']['orders'] = array(
	1001 => new QA_Order( array( 'id' => 1001, 'status' => 'processing', 'email' => 'Buyer@Example.com', 'customer' => 0, 'created' => $tnow - 86400, 'paid' => $tnow - 86000,
		'meta' => array( '_wc_shipment_tracking_items' => array( array( 'tracking_number' => 'JD014600006281234567', 'tracking_provider' => 'dhl', 'custom_tracking_provider' => '' ) ) ) ) ),
	1002 => new QA_Order( array( 'id' => 1002, 'status' => 'completed', 'email' => 'trade@example.com', 'customer' => 42, 'created' => $tnow - 5000 ) ),
	1003 => new QA_Order( array( 'id' => 1003, 'status' => 'checkout-draft', 'email' => 'buyer@example.com', 'customer' => 0, 'created' => $tnow ) ),
);
$csrf = qa_session( 0 );
$rl   = qa_rl();
$ok   = qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '#1001', 'email' => ' buyer@example.com ' ) );
check( 'C2 code: matching order answers 202', $ok instanceof WP_REST_Response && 202 === $ok->status && 'no-store, private' === $ok->headers['Cache-Control'] );
check( 'C2 code: the mail is queued (Action Scheduler), never sent in the request', array() === $GLOBALS['qa']['mails'] && 1 === count( $GLOBALS['qa']['queued'] ) && T2X_BRIDGE_MAIL_HOOK === $GLOBALS['qa']['queued'][0][0] );
$job  = $GLOBALS['qa']['queued'][0][1][0];
$jobr = $GLOBALS['qa']['transients'][ 't2x_om_' . $job ];
$code = qa_run_jobs()[0] ?? '';
$mail = end( $GLOBALS['qa']['mails'] );
check( 'C2 code: mailed by the job to the order email in the store layout', 'wc' === $mail[0] && 'Buyer@Example.com' === $mail[1] && false !== strpos( $mail[3], '<company/>' ) && false !== strpos( $mail[3], '<h1>Your order code</h1>' ) && false !== strpos( implode( ' ', (array) $mail[4] ), 'text/html' ) );
check( 'C2 code: 6 digits in the mail', 1 === preg_match( '/^\d{6}$/D', $code ) );
$okey = t2x_bridge_order_key( '1001', $rl, t2x_bridge_salt() );
check( 'C2 code: the code is never stored (record holds a hash, the job a nonce), and the job is deleted once run', isset( $GLOBALS['qa']['transients'][ 't2x_oc_' . $okey ] ) && false === strpos( json_encode( $GLOBALS['qa']['transients'] ), $code ) && false === strpos( json_encode( $jobr ), $code ) && ! isset( $GLOBALS['qa']['transients'][ 't2x_om_' . $job ] ) );
$bad   = qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '1001', 'email' => 'someone@else.com' ) );
$none  = qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '987654', 'email' => 'buyer@example.com' ) );
$draft = qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '1003', 'email' => 'buyer@example.com' ) );
check( 'C2 code: wrong email, unknown order and draft order get exactly the same answer', 202 === qa_status( $bad ) && $bad->data === $ok->data && $none->data === $ok->data && $draft->data === $ok->data && $bad->status === $none->status );
check( 'C2 code: a job is queued on every path too, but a non-match job sends nothing', 3 === count( $GLOBALS['qa']['queued'] ) && array() === qa_run_jobs() && 1 === count( $GLOBALS['qa']['mails'] ) );
check( 'C2 code: the wrong-email request replaced the code record (a guesser cannot keep a code alive)', '' === $GLOBALS['qa']['transients'][ 't2x_oc_' . $okey ]['h'] );
$bf = qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => 'abc', 'email' => 'x' ) );
check( 'C2 code: malformed input refused with 400', $bf instanceof WP_Error && 400 === $bf->data['status'] );
$nc = t2x_bridge_order_request_code( new QA_Request( 'POST', array( 'Content-Type' => 'application/json' ), array(), '{"order_number":"1001","email":"buyer@example.com"}' ) );
check( 'C2 code: no CSRF token refused', $nc instanceof WP_Error && 403 === $nc->data['status'] );

/* --- uniform work (Codex R1 finding 6): the same operations, in the same order, on every path --- */
$csrfu = qa_session( 0 );
$GLOBALS['qa']['orders'][1004] = new QA_Order( array( 'id' => 1004, 'status' => 'processing', 'email' => 'u@example.com', 'customer' => 0, 'created' => $tnow ) );
$GLOBALS['qa']['orders'][1005] = new QA_Order( array( 'id' => 1005, 'status' => 'processing', 'email' => 'u@example.com', 'customer' => 0, 'created' => $tnow ) );
$op_match = qa_ops_of( static function () use ( $csrfu ) { qa_post( 't2x_bridge_order_request_code', $csrfu, array( 'order_number' => '1004', 'email' => 'u@example.com' ) ); } );
$op_wrong = qa_ops_of( static function () use ( $csrfu ) { qa_post( 't2x_bridge_order_request_code', $csrfu, array( 'order_number' => '1005', 'email' => 'nobody@example.com' ) ); } );
$op_none  = qa_ops_of( static function () use ( $csrfu ) { qa_post( 't2x_bridge_order_request_code', $csrfu, array( 'order_number' => '555555', 'email' => 'u@example.com' ) ); } );
check( 'C2 timing: request-code does the same operations for match, wrong email and unknown order', $op_match === $op_wrong && $op_match === $op_none && in_array( 'new_order', $op_match, true ) && in_array( 'enqueue', $op_match, true ) && ! in_array( 'log', $op_match, true ) );
qa_run_jobs();
$GLOBALS['qa']['mails'] = array();
$csrfv = qa_session( 0 );
qa_post( 't2x_bridge_order_request_code', $csrfv, array( 'order_number' => '1004', 'email' => 'u@example.com' ) );
$cv = qa_run_jobs()[0];
qa_post( 't2x_bridge_order_request_code', $csrfv, array( 'order_number' => '1005', 'email' => 'u@example.com' ) );
$cv5 = qa_run_jobs()[0];
$GLOBALS['qa']['transients'][ 't2x_oc_' . t2x_bridge_order_key( '1005', qa_rl(), t2x_bridge_salt() ) ]['exp'] = time() - 1;
$paths = array(
	'wrong code'    => array( '1004', qa_wrong( $cv ) ),
	'expired code'  => array( '1005', $cv5 ),
	'unknown order' => array( '444444', $cv ),
	'no code asked' => array( '1001', $cv ),
);
$opsv = array();
foreach ( $paths as $name => $pc ) {
	$GLOBALS['qa']['bumps'] = array();
	$opsv[ $name ] = qa_ops_of( static function () use ( $csrfv, $pc ) { qa_post( 't2x_bridge_order_verify', $csrfv, array( 'order_number' => $pc[0], 'code' => $pc[1] ) ); } );
}
check( 'C2 timing: verify does the same operations for wrong code, expired code, unknown order and no code', 1 === count( array_unique( array_map( 'json_encode', $opsv ) ) ) && in_array( 'new_order', $opsv['wrong code'], true ) );
check( 'C2 timing: a failure logs one fixed line, whatever the cause', array( 't2x:order_verify_failed' ) === array_values( array_unique( array_slice( $GLOBALS['qa']['log'], -4 ) ) ) );

/* --- order status: verify --- */
$csrf = qa_session( 0 );
$rl   = qa_rl();
qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '1001', 'email' => 'buyer@example.com' ) );
$code  = qa_run_jobs()[0];
$wrong = qa_wrong( $code );
$GLOBALS['qa']['bumps'] = array();
$w1 = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => $wrong ) );
check( 'C2 verify: wrong code refused', $w1 instanceof WP_Error && 403 === $w1->data['status'] && 't2x_order_unverified' === $w1->code );
$v = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => $code ) );
check( 'C2 verify: right code shows the status', $v instanceof WP_REST_Response && 200 === $v->status && T2X_BRIDGE_ORDER_KEYS === array_keys( $v->data ) && 'processing' === $v->data['status'] && 'Processing' === $v->data['status_label'] );
check( 'C2 verify: dates and tracking', gmdate( 'Y-m-d\TH:i:s\Z', $tnow - 86400 ) === $v->data['date_created'] && null === $v->data['date_completed'] && array( array( 'number' => 'JD014600006281234567', 'carrier' => 'dhl' ) ) === $v->data['tracking'] );
$vj = json_encode( $v->data );
check( 'C2 verify: no address, email, payment or price', false === strpos( $vj, 'High Street' ) && false === strpos( $vj, '@' ) && false === strpos( $vj, '480' ) && false === stripos( $vj, 'payment' ) );
$v2 = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => $code ) );
check( 'C2 verify: a code works once', $v2 instanceof WP_Error && 403 === $v2->data['status'] && $v2->message === $w1->message );
$un = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '987654', 'code' => $code ) );
check( 'C2 verify: unknown order gets the same failure', $un instanceof WP_Error && $un->code === $w1->code && $un->message === $w1->message && $un->data === $w1->data );
check( 'C2 verify: every attempt counted per session and per order through Shield', 4 === $GLOBALS['qa']['bumps'][ 't2xov1h|' . $rl ] && 3 === $GLOBALS['qa']['bumps'][ 't2xovn1h|' . t2x_bridge_order_subject( '1001', t2x_bridge_salt() ) ] );
$o6 = null;
for ( $i = 0; $i < 2; $i++ ) { $o6 = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => $wrong ) ); }
check( 'C2 verify: the 6th attempt in an hour is refused (429)', $o6 instanceof WP_Error && 429 === $o6->data['status'] );
// Expiry.
$GLOBALS['qa']['bumps'] = array();
qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '1001', 'email' => 'buyer@example.com' ) );
$ce = qa_run_jobs()[0];
$ck = 't2x_oc_' . t2x_bridge_order_key( '1001', $rl, t2x_bridge_salt() );
$GLOBALS['qa']['transients'][ $ck ]['exp'] = time() - 1;
$ex = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => $ce ) );
check( 'C2 verify: an expired code gets the same failure', $ex instanceof WP_Error && $ex->message === $w1->message );
// Five attempts per code, counted atomically across requests.
$GLOBALS['qa']['bumps'] = array();
qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '1001', 'email' => 'buyer@example.com' ) );
$cf = qa_run_jobs()[0];
for ( $i = 0; $i < 5; $i++ ) {
	$GLOBALS['qa']['bumps'] = array();
	qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => qa_wrong( $cf ) ) );
}
$GLOBALS['qa']['bumps'] = array();
$dead = qa_post( 't2x_bridge_order_verify', $csrf, array( 'order_number' => '1001', 'code' => $cf ) );
check( 'C2 verify: after 5 wrong attempts even the right code fails', $dead instanceof WP_Error && $dead->message === $w1->message );
// A code from one session does not work in another.
qa_post( 't2x_bridge_order_request_code', $csrf, array( 'order_number' => '1001', 'email' => 'buyer@example.com' ) );
$cs2   = qa_run_jobs()[0];
$other = qa_session( 0 );
$xs    = qa_post( 't2x_bridge_order_verify', $other, array( 'order_number' => '1001', 'code' => $cs2 ) );
check( 'C2 verify: a code is bound to the session that asked for it', $xs instanceof WP_Error && 403 === $xs->data['status'] );
// Per-order limit across sessions.
for ( $i = 0; $i < 6; $i++ ) {
	$sess = qa_session( 0 );
	$GLOBALS['qa']['bumps'][ 't2xovn1h|' . t2x_bridge_order_subject( '1001', t2x_bridge_salt() ) ] = $i;
	$po = qa_post( 't2x_bridge_order_verify', $sess, array( 'order_number' => '1001', 'code' => '000000' ) );
}
check( 'C2 verify: 5 an hour per order, whatever the session', $po instanceof WP_Error && 429 === $po->data['status'] );
// Signed-in owner skips the code; another signed-in customer does not.
$csrf42 = qa_session( 42 );
$own    = qa_post( 't2x_bridge_order_verify', $csrf42, array( 'order_number' => '1002' ) );
check( 'C2 verify: the signed-in customer who placed the order needs no code', $own instanceof WP_REST_Response && 200 === $own->status && 'completed' === $own->data['status'] );
$not = qa_post( 't2x_bridge_order_verify', $csrf42, array( 'order_number' => '1001' ) );
check( 'C2 verify: a signed-in customer cannot see another customer\'s order', $not instanceof WP_Error && $not->message === $w1->message );

/* --- concurrency (Codex R1 finding 5): two requests holding the same record snapshot --- */
$salt_t = t2x_bridge_salt();
$okc    = str_repeat( 'c', 40 );
$codec  = t2x_bridge_order_code_for( $okc, 'nonce-concurrency', $salt_t );
$snap   = array( 'h' => t2x_bridge_order_code_hash( $codec, $okc, $salt_t ), 'exp' => time() + 600 );
$r1     = t2x_bridge_order_code_redeem( $snap, $codec, $okc, $salt_t, time() );
$r2     = t2x_bridge_order_code_redeem( $snap, $codec, $okc, $salt_t, time() );
check( 'C2 race: the same code redeemed twice from one snapshot succeeds exactly once', '' === $r1 && 'used' === $r2 );
$okd   = str_repeat( 'd', 40 );
$coded = t2x_bridge_order_code_for( $okd, 'nonce-attempts', $salt_t );
$snapd = array( 'h' => t2x_bridge_order_code_hash( $coded, $okd, $salt_t ), 'exp' => time() + 600 );
$res   = array();
for ( $i = 0; $i < 7; $i++ ) { $res[] = t2x_bridge_order_code_redeem( $snapd, qa_wrong( $coded ), $okd, $salt_t, time() ); }
check( 'C2 race: 7 wrong attempts from one snapshot: 5 counted, then refused', array( 'wrong_code', 'wrong_code', 'wrong_code', 'wrong_code', 'wrong_code', 'too_many_tries', 'too_many_tries' ) === $res );
check( 'C2 race: and the right code is then refused too', 'too_many_tries' === t2x_bridge_order_code_redeem( $snapd, $coded, $okd, $salt_t, time() ) );
$GLOBALS['wpdb']->fail = true;
check( 'C2 race: storage failure refuses the attempt (fail closed)', 'too_many_tries' === t2x_bridge_order_code_redeem( array( 'h' => t2x_bridge_order_code_hash( '111111', str_repeat( 'e', 40 ), $salt_t ), 'exp' => time() + 600 ), '111111', str_repeat( 'e', 40 ), $salt_t, time() ) );
$GLOBALS['wpdb']->fail = false;
$GLOBALS['qa']['ext_cache'] = true;
$okf   = str_repeat( 'f', 40 );
$codef = t2x_bridge_order_code_for( $okf, 'nonce-cache', $salt_t );
$snapf = array( 'h' => t2x_bridge_order_code_hash( $codef, $okf, $salt_t ), 'exp' => time() + 600 );
$resf  = array();
for ( $i = 0; $i < 6; $i++ ) { $resf[] = t2x_bridge_order_code_redeem( $snapf, qa_wrong( $codef ), $okf, $salt_t, time() ); }
check( 'C2 race (object cache): 5 wrong attempts counted, the 6th refused', 'too_many_tries' === $resf[5] && 5 === count( array_keys( $resf, 'wrong_code', true ) ) );
$okg   = str_repeat( 'g', 40 );
$codeg = t2x_bridge_order_code_for( $okg, 'nonce-cache2', $salt_t );
$snapg = array( 'h' => t2x_bridge_order_code_hash( $codeg, $okg, $salt_t ), 'exp' => time() + 600 );
check( 'C2 race (object cache): redeemed exactly once', '' === t2x_bridge_order_code_redeem( $snapg, $codeg, $okg, $salt_t, time() ) && 'used' === t2x_bridge_order_code_redeem( $snapg, $codeg, $okg, $salt_t, time() ) );
$GLOBALS['qa']['ext_cache'] = false;
$attempt_rows = array_filter( $GLOBALS['wpdb']->rows, static function ( $r ) { return 11 === strlen( $r['value'] ); } );
check( 'C2 race: attempt counters are claim rows the bounded clean-up removes once expired', count( $attempt_rows ) > 0 && ( function () { t2x_bridge_nonce_gc( time() + 901 ); return array() === array_filter( $GLOBALS['wpdb']->rows, static function ( $r ) { return 11 === strlen( $r['value'] ); } ); } )() );

/* --- cart confirmation --- */
function qa_cart_token( array $claims ): string {
	$p = t2x_bridge_b64url( (string) json_encode( $claims ) );
	return 'v1.' . $p . '.' . hash_hmac( 'sha256', $p, ENVISION_ASSERTION_SECRET );
}
$csrfg = qa_session( 0 );
$sidg  = t2x_bridge_public_sid( $_COOKIE[ T2X_BRIDGE_COOKIE ], t2x_bridge_salt() );
$gq    = qa_post( 't2x_bridge_cart_confirm', $csrfg, array( 'token' => qa_cart_token( array( 'sid' => $sidg, 'product_id' => 11, 'qty' => 12, 'price_shown' => '412.80', 'exp' => time() + 300, 'jti' => 'jti-guest-000000001' ) ) ) );
check( 'C2 cart: a guest is quote only (403), the token left unused', $gq instanceof WP_Error && 403 === $gq->data['status'] && 'quote_only' === $gq->code && ! isset( $GLOBALS['wpdb']->rows[ t2x_bridge_nonce_key( 'cart|jti-guest-000000001' ) ] ) );
$csrf7 = qa_session( 7 );
$sq    = qa_post( 't2x_bridge_cart_confirm', $csrf7, array( 'token' => qa_cart_token( array( 'sid' => t2x_bridge_public_sid( $_COOKIE[ T2X_BRIDGE_COOKIE ], t2x_bridge_salt() ), 'product_id' => 11, 'qty' => 12, 'price_shown' => '412.80', 'exp' => time() + 300, 'jti' => 'jti-staff-000000001' ) ) ) );
check( 'C2 cart: a staff account is not a trade customer (quote only)', $sq instanceof WP_Error && 'quote_only' === $sq->code );
$csrft = qa_session( 42 );
$sidt  = t2x_bridge_public_sid( $_COOKIE[ T2X_BRIDGE_COOKIE ], t2x_bridge_salt() );
$base  = array( 'sid' => $sidt, 'product_id' => 11, 'qty' => 12, 'price_shown' => '400.00', 'exp' => time() + 300, 'jti' => 'jti-trade-000000001' );
$GLOBALS['qa']['wc']->cart  = null;
$GLOBALS['qa']['wcmmq'][11] = array( 'min_qty' => 10, 'max_qty' => 20, 'step' => 0 );
$add = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( $base ) ) );
check( 'C2 cart: a trade customer\'s confirmed line goes into the basket', $add instanceof WP_REST_Response && 200 === $add->status && true === $add->data['added'] && 12 === $add->data['cart_count'] && array( array( 'product_id' => 11, 'quantity' => 12 ) ) === $GLOBALS['qa']['wc']->cart->lines );
check( 'C2 cart: WooCommerce\'s own loader brought the basket up, session cookie kept', 1 === $GLOBALS['qa']['cart_loads'] && true === $GLOBALS['qa']['wc_cookie'] );
$rep = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( $base ) ) );
check( 'C2 cart: the same token twice is refused', $rep instanceof WP_Error && 403 === $rep->data['status'] && 1 === count( $GLOBALS['qa']['wc']->cart->lines ) );
$ws = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'sid' => $sidg, 'jti' => 'jti-trade-000000002' ) + $base ) ) );
check( 'C2 cart: a token for another session is refused', $ws instanceof WP_Error && 403 === $ws->data['status'] && $ws->message === $rep->message );
$xp  = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'exp' => time() - 1, 'jti' => 'jti-trade-000000003' ) + $base ) ) );
$far = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'exp' => time() + 3600, 'jti' => 'jti-trade-000000004' ) + $base ) ) );
check( 'C2 cart: expired and over-long tokens refused', $xp instanceof WP_Error && 403 === $xp->data['status'] && $far instanceof WP_Error && 403 === $far->data['status'] );
$p0     = qa_cart_token( array( 'jti' => 'jti-trade-000000005' ) + $base );
$forged = substr( $p0, 0, -1 ) . ( '0' === substr( $p0, -1 ) ? '1' : '0' );
$fg     = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => $forged ) );
check( 'C2 cart: a bad signature is refused and does not use up the jti', $fg instanceof WP_Error && 403 === $fg->data['status'] && ! isset( $GLOBALS['wpdb']->rows[ t2x_bridge_nonce_key( 'cart|jti-trade-000000005' ) ] ) );
$GLOBALS['qa']['trade_price'][11] = '390.00';
$pc = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => $p0 ) );
check( 'C2 cart: a price change since it was shown is refused (409)', $pc instanceof WP_Error && 409 === $pc->data['status'] && 't2x_cart_price_changed' === $pc->code && 1 === count( $GLOBALS['qa']['wc']->cart->lines ) );
$GLOBALS['qa']['trade_price'][11] = '400.00';
$en = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'product_id' => 22, 'price_shown' => '1.00', 'jti' => 'jti-trade-000000006' ) + $base ) ) );
check( 'C2 cart: a product on enquiry is refused', $en instanceof WP_Error && 409 === $en->data['status'] );
// The installed Min/Max validator (Codex R1 finding 4): 12 in the basket + 9 = 21 > max 20.
$mx = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'qty' => 9, 'jti' => 'jti-trade-000000007' ) + $base ) ) );
check( 'C2 cart: the store\'s Min/Max validator refuses over the maximum, with its own text', $mx instanceof WP_Error && 409 === $mx->data['status'] && 'The maximum allowed quantity for Product 11 is 20.' === $mx->message && 1 === count( $GLOBALS['qa']['wc']->cart->lines ) && array() === $GLOBALS['qa']['notices'] );
$GLOBALS['qa']['wcmmq'][11] = array( 'min_qty' => 30, 'max_qty' => 0, 'step' => 0 );
$mn = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'qty' => 6, 'jti' => 'jti-trade-000000008' ) + $base ) ) );
check( 'C2 cart: a refusal never states a stock count (WooCommerce "we have N in stock" is replaced)', 'The basket could not take this line.' === t2x_bridge_refusal_text( array( 'You cannot add that amount of "Product 11" to the cart &mdash; we have 7 in stock and you already have 3 in your cart.' ) ) && 'The minimum required quantity for Product 11 is 30.' === t2x_bridge_refusal_text( array( 'The minimum required quantity for Product 11 is 30.', 'Only 4 left in stock.' ) ) );
check( 'C2 cart: and under the minimum (basket counted: 12 + 6 < 30)', $mn instanceof WP_Error && 'The minimum required quantity for Product 11 is 30.' === $mn->message );
$GLOBALS['qa']['wcmmq'][11] = array( 'min_qty' => 10, 'max_qty' => 0, 'step' => 4 );
$st = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'qty' => 6, 'jti' => 'jti-trade-000000009' ) + $base ) ) );
$s8 = qa_post( 't2x_bridge_cart_confirm', $csrft, array( 'token' => qa_cart_token( array( 'qty' => 8, 'jti' => 'jti-trade-000000010' ) + $base ) ) );
check( 'C2 cart: and off the pack step; a valid quantity then goes in', $st instanceof WP_Error && false !== strpos( $st->message, 'groups of 4' ) && $s8 instanceof WP_REST_Response && 20 === $s8->data['cart_count'] );
$GLOBALS['qa']['bumps'] = array();
$nt = t2x_bridge_cart_confirm( new QA_Request( 'POST', array( 'Content-Type' => 'application/json' ), array(), '{"token":"x"}' ) );
check( 'C2 cart: no CSRF token refused', $nt instanceof WP_Error && 403 === $nt->data['status'] );

/* --- forget --- */
$csrff = qa_session( 0 );
$rawf  = $_COOKIE[ T2X_BRIDGE_COOKIE ];
$keyf  = 't2x_as_' . t2x_bridge_session_key( $rawf, t2x_bridge_salt() );
$GLOBALS['qa']['upstream'] = array( 'code' => 500, 'body' => '{"error":"down"}' );
$f1 = qa_post( 't2x_bridge_forget', $csrff, array() );
check( 'C2 forget: when the service cannot confirm, the session is kept for a retry', $f1 instanceof WP_Error && 502 === $f1->data['status'] && isset( $GLOBALS['qa']['transients'][ $keyf ] ) );
$GLOBALS['qa']['upstream'] = array( 'code' => 200, 'body' => '{"forgotten":true}' );
$GLOBALS['qa']['cookie']   = null;
$f2 = qa_post( 't2x_bridge_forget', $csrff, array() );
list( $furl, $fargs ) = $GLOBALS['qa']['posted'];
check( 'C2 forget: forwarded to the service\'s forget route with a signed assertion', 'https://assistant.test/assistant/forget' === $furl && '{}' === $fargs['body'] && 0 === $fargs['redirection'] && claims_of( $fargs['headers']['X-T2X-Assertion'] )['sid'] === t2x_bridge_public_sid( $rawf, t2x_bridge_salt() ) );
check( 'C2 forget: session record and cookie destroyed', $f2 instanceof WP_REST_Response && 200 === $f2->status && true === $f2->data['session_reset'] && ! isset( $GLOBALS['qa']['transients'][ $keyf ] ) && '' === $GLOBALS['qa']['cookie'][0] && 1 === $GLOBALS['qa']['cookie'][1]['expires'] && '/wp-json/t2x-assistant/v1/' === $GLOBALS['qa']['cookie'][1]['path'] );
$f3 = t2x_bridge_turn( new QA_Request( 'POST', array( 'X-T2X-CSRF' => $csrff ), array(), '{"message":"x"}' ) );
check( 'C2 forget: the old session no longer works', $f3 instanceof WP_Error && 401 === $f3->data['status'] );
$nf = t2x_bridge_forget( new QA_Request( 'POST', array( 'Origin' => 'https://evil.example', 'X-T2X-CSRF' => $csrff ), array(), '{}' ) );
check( 'C2 forget: cross-site refused', $nf instanceof WP_Error && 403 === $nf->data['status'] );

/* --- /turn passes ui_actions and session_reset through unchanged --- */
$csrfp = qa_session( 0 );
$up    = array( 'reply' => 'Added?', 'ui_actions' => array( array( 'type' => 'confirm_cart', 'token' => 'v1.abc.def', 'label' => 'Add 12 to basket' ), array( 'type' => 'quote_list_add', 'ean' => '04711174724741' ) ), 'session_reset' => true, 'seq' => 7 );
$GLOBALS['qa']['upstream'] = array( 'code' => 200, 'body' => json_encode( $up ) );
$tp = qa_post( 't2x_bridge_turn', $csrfp, array( 'message' => 'buy it' ) );
check( 'C2 turn: ui_actions and session_reset returned exactly as the service sent them', $tp instanceof WP_REST_Response && $up === $tp->data );

/* --- P3 widget (envision-assistant-widget.php): the switch, what a page gets, and /cards on the bridge's own gate --- */
function qa_widget_fire( string $tag ): string {
	ob_start();
	foreach ( $GLOBALS['qa']['actions'][ $tag ] ?? array() as $cb ) {
		if ( $cb instanceof Closure && 'envision-assistant-widget.php' === basename( (string) ( new ReflectionFunction( $cb ) )->getFileName() ) ) {
			$cb();
		}
	}
	return (string) ob_get_clean();
}
function qa_widget_page( string $mode, int $uid, bool $admin = false, bool $human = true ): array {
	$GLOBALS['qa']['options']['t2x_widget_mode'] = $mode;
	$GLOBALS['qa']['uid']        = $uid;
	$GLOBALS['qa']['admin']      = $admin;
	$GLOBALS['qa']['human']      = $human;
	$GLOBALS['qa']['enqueued']   = array();
	$GLOBALS['qa']['inline']     = array();
	$GLOBALS['qa']['inline_css'] = array();
	unset( $GLOBALS['qa']['routes']['/t2x-assistant/v1/cards'] );
	qa_widget_fire( 'wp_enqueue_scripts' );
	$foot = qa_widget_fire( 'wp_footer' );
	qa_widget_fire( 'rest_api_init' );
	return array( 'script' => isset( $GLOBALS['qa']['enqueued']['envision-assistant-widget'] ), 'foot' => $foot, 'route' => isset( $GLOBALS['qa']['routes']['/t2x-assistant/v1/cards'] ) );
}
check( 'P3 mode: on and staff are the only switches', 'on' === t2x_widget_mode_value( 'on' ) && 'staff' === t2x_widget_mode_value( 'staff' ) );
foreach ( array( 'off', '', 'ON', 'yes', true, 1, null, array( 'on' ) ) as $wi => $wraw ) {
	check( "P3 mode: junk $wi is off", 'off' === t2x_widget_mode_value( $wraw ) );
}
check( 'P3 visible: everyone when on, shop managers only when staff, nobody when off', t2x_widget_visible( 'on', false ) && t2x_widget_visible( 'staff', true ) && ! t2x_widget_visible( 'staff', false ) && ! t2x_widget_visible( 'off', true ) );
check( 'P3 ids: 1-6 positive integers', '5,7' === t2x_widget_ids_csv( array( 5, 7 ) ) && '1,2,3,4,5,6' === t2x_widget_ids_csv( array( 1, 2, 3, 4, 5, 6 ) ) );
foreach ( array( 'seven' => array( 1, 2, 3, 4, 5, 6, 7 ), 'empty' => array(), 'not a list' => '5', 'string id' => array( '5' ), 'zero' => array( 0 ), 'negative' => array( -3 ), 'float' => array( 1.5 ), 'nested' => array( array( 1 ) ), 'null' => null, 'bool' => array( true ) ) as $wname => $wraw ) {
	check( "P3 ids: $wname refused", '' === t2x_widget_ids_csv( $wraw ) );
}
check( 'P3 text: tags and entities out, one line, cut by characters', 'HP & Co <b> 62XL' === t2x_widget_text( "<i>HP &amp; Co</i> &lt;b&gt;\n  62XL ", 200 ) && 'äöü' === t2x_widget_text( 'äöüß', 3 ) );
$wcard = t2x_widget_card( array(), array( 'purchasable' => 1, 'in_stock_qty_band' => 'plenty', 'moq' => -4 ) );
check( 'P3 card: fixed keys, strict defaults from junk', array( 'id', 'title', 'url', 'image', 'price_label', 'purchasable', 'stock', 'moq' ) === array_keys( $wcard ) && 0 === $wcard['id'] && '' === $wcard['price_label'] && false === $wcard['purchasable'] && 'none' === $wcard['stock'] && 1 === $wcard['moq'] );
check( 'P3 ready: only with the bridge on, loaded, and its secret and URL valid', t2x_widget_ready_value( false, true, true, true, true ) );
foreach ( array( 'kill switch' => array( true, true, true, true, true ), 'no constants' => array( false, false, true, true, true ), 'no functions' => array( false, true, false, true, true ), 'bad secret' => array( false, true, true, false, true ), 'bad url' => array( false, true, true, true, false ) ) as $wname => $wa ) {
	check( "P3 ready: $wname means not ready", ! t2x_widget_ready_value( ...$wa ) );
}
check( 'P3 ready: this harness has the bridge on', t2x_widget_bridge_ready() );
check( 'P3 css: the question box keeps the full panel width, the buttons wrap under it', false !== strpos( t2x_widget_css(), '.as.t2xw-on .as__row{flex-wrap:wrap}.as.t2xw-on .as__row input{flex:1 1 100%}' ) );
check( 'P3 css: plain rules only', '' !== t2x_widget_css() && false === strpos( t2x_widget_css(), '<' ) && false !== strpos( t2x_widget_css(), '.t2xw-card' ) );
check( 'P3 css: the assistant panel scrolls instead of spilling, and leaves the sticky-bar offsets to the theme', false !== strpos( t2x_widget_css(), '.as.t2xw-on{max-height:min(78vh,680px,calc(100vh - 88px));overflow-y:auto' ) && false !== strpos( t2x_widget_css(), 'body:has(.sticky) .as.t2xw-on{max-height:min(78vh,680px,calc(100vh - var(--bar-h) - 88px))}' ) && false !== strpos( t2x_widget_css(), '@media (max-width:767px){.as.t2xw-on,body:has(.sticky) .as.t2xw-on{max-height:85vh}}' ) && false !== strpos( t2x_widget_css(), '.as.t2xw-on>*{flex-shrink:0}' ) && false !== strpos( t2x_widget_css(), '.as.t2xw-talk .as__intents{display:none}' ) && false === strpos( t2x_widget_css(), 'single-product' ) && false === strpos( t2x_widget_css(), '//' ) );

$wp = qa_widget_page( 'off', 8 );
check( 'P3 page, off: nothing, even for a shop manager', ! $wp['script'] && '' === $wp['foot'] && ! $wp['route'] && array() === $GLOBALS['qa']['inline_css'] );
$wp = qa_widget_page( 'staff', 0 );
check( 'P3 page, staff mode, guest: no script, no panel; the route exists', ! $wp['script'] && '' === $wp['foot'] && $wp['route'] );
$wp = qa_widget_page( 'staff', 42 );
check( 'P3 page, staff mode, customer: no script', ! $wp['script'] && '' === $wp['foot'] );
$wp = qa_widget_page( 'staff', 7 );
check( 'P3 page, staff mode, editor (not a shop manager): no script', ! $wp['script'] && '' === $wp['foot'] );
$wp = qa_widget_page( 'staff', 8 );
check( 'P3 page, staff mode, shop manager: script, the theme panel in a template, route', $wp['script'] && $wp['route'] && '<template id="t2xw-panel"><section class="as" id="as-panel" data-page="page" hidden></section></template>' === $wp['foot'] );
$ws = $GLOBALS['qa']['enqueued']['envision-assistant-widget'];
check( 'P3 script: beside the plugin, after the theme script, deferred in the footer, versioned', 'https://envision-connect.com/wp-content/mu-plugins/envision-assistant-widget.js' === $ws['src'] && array( 'theme2exsel' ) === $ws['deps'] && array( 'in_footer' => true, 'strategy' => 'defer' ) === $ws['args'] && '' !== $ws['ver'] );
$wi   = $GLOBALS['qa']['inline']['envision-assistant-widget'];
$wcfg = json_decode( substr( $wi['js'], strlen( 'window.T2X_WIDGET = ' ), -1 ), true );
check( 'P3 config: set before the script, fixed keys', 'before' === $wi['pos'] && array( 'base', 'nonce_url', 'enquiry', 'search', 'currency', 'dhl_link', 'voice', 'ocr' ) === array_keys( (array) $wcfg ) );
check( 'P3b config: voice is off and photo text reading is off until each is installed', false === $wcfg['voice'] && '' === $wcfg['ocr'] );
check( 'P3 config: the bridge path, the nonce action, the store currency', '/wp-json/t2x-assistant/v1' === $wcfg['base'] && 'https://envision-connect.com/wp-admin/admin-ajax.php?action=rest-nonce' === $wcfg['nonce_url'] && '£' === $wcfg['currency'] && 'https://envision-connect.com/?post_type=product&s=' === $wcfg['search'] && 'https://envision-connect.com/trade-enquiry/' === $wcfg['enquiry'] );
check( 'P3 styles ride on the theme sheet', isset( $GLOBALS['qa']['inline_css']['theme2exsel'] ) );
$wstaff = $wi['js'];
$wp     = qa_widget_page( 'on', 0 );
check( 'P3 page, on: every visitor', $wp['script'] && '' !== $wp['foot'] && $wp['route'] );
check( 'P3 page, on: the page part is byte-identical for a guest and a signed-in shop manager (cache-safe)', $wstaff === $GLOBALS['qa']['inline']['envision-assistant-widget']['js'] );
$wp = qa_widget_page( 'on', 0, true );
check( 'P3 page, on, admin screens: no script', ! $wp['script'] && '' === $wp['foot'] );
$wp = qa_widget_page( 'on', 0, false, false );
check( 'P3 page, on, no human route: no widget (the theme helper\'s own rule)', ! $wp['script'] && '' === $wp['foot'] );
$wp = qa_widget_page( 'on', 0 );
$wr = $GLOBALS['qa']['routes']['/t2x-assistant/v1/cards'];
check( 'P3 route: POST to the handler', 'POST' === $wr['methods'] && 't2x_widget_cards' === $wr['callback'] );

$GLOBALS['qa']['wc']->customer = null;
$wcsrf = qa_session( 0 );
$GLOBALS['qa']['ops'] = array();
$wc = qa_post( 't2x_widget_cards', $wcsrf, array( 'ids' => array( 22, 999, 11, 45, 33 ) ) );
check( 'P3 cards: 200, uncacheable', $wc instanceof WP_REST_Response && 200 === $wc->status && 'no-store, private' === $wc->headers['Cache-Control'] && did_litespeed_nocache() );
check( 'P3 cards: caller\'s order kept; unknown, password-protected and unpublished ids are missing', array( 22, 11 ) === array_column( $wc->data['cards'], 'id' ) && array( 999, 45, 33 ) === $wc->data['missing'] && array( 'cards', 'missing' ) === array_keys( $wc->data ) );
$w11 = $wc->data['cards'][1];
check( 'P3 cards: card keys', array( 'id', 'title', 'url', 'image', 'price_label', 'purchasable', 'stock', 'moq' ) === array_keys( $w11 ) );
check( 'P3 cards: a guest sees the shelf price line of the product page and cannot buy', '£412.80 excl. VAT VAT £82.56 Total incl. VAT £495.36' === $w11['price_label'] && false === $w11['purchasable'] && 'ok' === $w11['stock'] && 12 === $w11['moq'] );
check( 'P3 cards: title as plain text, page link, thumbnail', 'NAS 11 & drives' === $w11['title'] && 'https://envision-connect.com/product/p11/' === $w11['url'] && 'https://envision-connect.com/wp-content/uploads/img-501-woocommerce_thumbnail.jpg' === $w11['image'] );
check( 'P3 cards: no price is price on enquiry', '' === $wc->data['cards'][0]['price_label'] && false === $wc->data['cards'][0]['purchasable'] );
$wcj = json_encode( $wc->data );
check( 'P3 cards: no count, cost or supplier leaves', false === strpos( $wcj, '4321' ) && false === strpos( $wcj, '301.17' ) && false === stripos( $wcj, 'itscope' ) && false === strpos( $wcj, 'cost' ) && false === strpos( $wcj, 'supplier' ) );
check( 'P3 cards: its own per-IP bucket at the turn limit, and the session\'s idle clock restarts', 1 === ( $GLOBALS['qa']['bumps']['t2xc1m|'] ?? 0 ) && in_array( 'set_transient', $GLOBALS['qa']['ops'], true ) );
foreach ( array( 'strings' => array( 'ids' => array( '11' ) ), 'none' => array( 'id' => 11 ), 'seven' => array( 'ids' => array( 1, 2, 3, 4, 5, 6, 7 ) ), 'zero' => array( 'ids' => array( 0 ) ), 'not a list' => array( 'ids' => '11' ) ) as $wname => $wbody ) {
	$wb = qa_post( 't2x_widget_cards', $wcsrf, $wbody );
	check( "P3 cards: bad ids ($wname) is a 400", $wb instanceof WP_Error && 400 === $wb->data['status'] && 't2x_bad_ids' === $wb->code );
}
$wb = qa_post( 't2x_widget_cards', str_repeat( '0', 64 ), array( 'ids' => array( 11 ) ) );
check( 'P3 cards: wrong CSRF token refused', $wb instanceof WP_Error && 403 === $wb->data['status'] );
$wb = t2x_widget_cards( new QA_Request( 'POST', array( 'Origin' => 'https://evil.example', 'X-T2X-CSRF' => $wcsrf, 'Content-Type' => 'application/json' ), array(), '{"ids":[11]}' ) );
check( 'P3 cards: cross-site refused', $wb instanceof WP_Error && 403 === $wb->data['status'] );
$wkeep   = $_COOKIE;
$_COOKIE = array();
$wb      = qa_post( 't2x_widget_cards', $wcsrf, array( 'ids' => array( 11 ) ) );
check( 'P3 cards: no session cookie refused', $wb instanceof WP_Error && 401 === $wb->data['status'] );
$_COOKIE = $wkeep;
$wb = t2x_widget_cards( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wcsrf, 'Content-Type' => 'application/json' ), array(), '{"ids":[' . str_repeat( '1,', 40000 ) . '1]}' ) );
check( 'P3 cards: an oversized body is a 413', $wb instanceof WP_Error && 413 === $wb->data['status'] );
$GLOBALS['qa']['countries']    = array( 42 => 'NL', 43 => 'GB' );
$wreq                          = new WC_Customer( 0 );
$GLOBALS['qa']['wc']->customer = $wreq;
$wcsrft                        = qa_session( 42 );
$GLOBALS['qa']['set_user']     = array();
$wt = qa_post( 't2x_widget_cards', $wcsrft, array( 'ids' => array( 11 ) ) );
check( 'P3 cards: a signed-in trade customer sees their own price line (NL VAT) and can buy', $wt instanceof WP_REST_Response && '£400.00 excl. VAT VAT £84.00 Total incl. VAT £484.00' === $wt->data['cards'][0]['price_label'] && true === $wt->data['cards'][0]['purchasable'] );
check( 'P3 cards: the request\'s user and Woo customer are restored afterwards', 42 === get_current_user_id() && $wreq === $GLOBALS['qa']['wc']->customer );
$GLOBALS['qa']['wc']->customer = null;
$wcsrfs = qa_session( 8 );
$wst    = qa_post( 't2x_widget_cards', $wcsrfs, array( 'ids' => array( 11 ) ) );
check( 'P3 cards: a staff account is not treated as a trade customer (nobody is switched)', $wst instanceof WP_REST_Response && 1 === count( $wst->data['cards'] ) && 8 === get_current_user_id() );

/* --- P3b: dictation (/media) --- */
$wgood = json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm;codecs=opus', 'data_b64' => base64_encode( str_repeat( 'a', 400 ) ) ) );
list( $wbp, $wbb ) = t2x_widget_media_body( $wgood );
check( 'P3b media body: accepted, and forwarded with the base type only', '' === $wbp && array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => base64_encode( str_repeat( 'a', 400 ) ) ) === json_decode( $wbb, true ) );
$wb64 = base64_encode( str_repeat( 'a', 400 ) );
foreach ( array(
	'empty'            => array( '', 'empty' ),
	'too large'        => array( str_repeat( 'x', T2X_WIDGET_MEDIA_MAX_BODY + 1 ), 'too_large' ),
	'a list'           => array( '["audio"]', 'not_json_object' ),
	'not json'         => array( '{broken', 'not_json_object' ),
	'an extra key'     => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => $wb64, 'url' => 'https://evil.example' ) ), 'bad_kind' ),
	'a missing key'    => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm' ) ), 'bad_kind' ),
	'another kind'     => array( json_encode( array( 'kind' => 'image', 'mime' => 'audio/webm', 'data_b64' => $wb64 ) ), 'bad_kind' ),
	'a video type'     => array( json_encode( array( 'kind' => 'audio', 'mime' => 'video/webm', 'data_b64' => $wb64 ) ), 'bad_mime' ),
	'a type not text'  => array( json_encode( array( 'kind' => 'audio', 'mime' => array( 'audio/webm' ), 'data_b64' => $wb64 ) ), 'bad_mime' ),
	'empty data'       => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => '' ) ), 'bad_data' ),
	'data not text'    => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => 5 ) ), 'bad_data' ),
	'a data URL'       => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => 'data:audio/webm;base64,' . $wb64 ) ), 'bad_data' ),
	'a space in data'  => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => substr( $wb64, 0, 8 ) . ' ' . substr( $wb64, 9 ) ) ), 'bad_data' ),
	'a broken length'  => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => 'QUJD' . 'Q' ) ), 'bad_data' ),
	'padding only'     => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => '====' ) ), 'bad_data' ),
	'three pad signs'  => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => 'Q===' ) ), 'bad_data' ),
	'data too long'    => array( json_encode( array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => str_repeat( 'QUJD', T2X_WIDGET_MEDIA_MAX_B64 / 4 + 1 ) ) ), 'bad_data' ),
) as $wname => $wcase ) {
	list( $wbp, $wbb ) = t2x_widget_media_body( $wcase[0] );
	check( "P3b media body: $wname is refused as {$wcase[1]}", $wcase[1] === $wbp && '' === $wbb );
}
check( 'P3b media answer: only the transcript leaves, as one plain line', array( 200, array( 'text' => 'hp 207x <b> toner' ) ) === t2x_widget_media_answer( 200, array( 'kind' => 'audio', 'text' => " hp  207x\n&lt;b&gt; <i>toner</i> ", 'debug' => 'x' ) ) );
check( 'P3b media answer: capped at 500 characters', 500 === strlen( t2x_widget_media_answer( 200, array( 'text' => str_repeat( 'a', 900 ) ) )[1]['text'] ) );
check( 'P3b media answer: a 200 without text, and any other status, is one fixed refusal', 502 === t2x_widget_media_answer( 200, array( 'ok' => true ) )[0] && 502 === t2x_widget_media_answer( 400, array( 'error' => 'invalid_body', 'issues' => array( 'x' ) ) )[0] && array( 'code', 'message' ) === array_keys( t2x_widget_media_answer( 400, array( 'error' => 'invalid_body' ) )[1] ) && 429 === t2x_widget_media_answer( 429, array( 'error' => 'rate_limited' ) )[0] );
$wp = qa_widget_page( 'on', 0 );
check( 'P3b route: no /media while voice is off', ! isset( $GLOBALS['qa']['routes']['/t2x-assistant/v1/media'] ) );
$GLOBALS['qa']['options']['t2x_widget_voice'] = 'on';
$wp = qa_widget_page( 'on', 0 );
check( 'P3b route: /media exists once voice is on, and the page config says so', isset( $GLOBALS['qa']['routes']['/t2x-assistant/v1/media'] ) && 't2x_widget_media' === $GLOBALS['qa']['routes']['/t2x-assistant/v1/media']['callback'] && true === json_decode( substr( $GLOBALS['qa']['inline']['envision-assistant-widget']['js'], strlen( 'window.T2X_WIDGET = ' ), -1 ), true )['voice'] );
$wmc = qa_session( 0 );
$GLOBALS['qa']['upstream'] = array( 'code' => 200, 'body' => json_encode( array( 'kind' => 'audio', 'text' => ' do you  have hp toner ' ) ) );
$GLOBALS['qa']['posted']   = null;
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), $wgood ) );
check( 'P3b media: 200 with the transcript only, uncacheable', $wm instanceof WP_REST_Response && 200 === $wm->status && array( 'text' => 'do you have hp toner' ) === $wm->data && 'no-store, private' === $wm->headers['Cache-Control'] );
check( 'P3b media: forwarded to the service\'s /media beside /turn, signed like a turn, with the checked body only', 'https://assistant.test/assistant/media' === $GLOBALS['qa']['posted'][0] && isset( $GLOBALS['qa']['posted'][1]['headers']['X-T2X-Assertion'] ) && array( 'kind' => 'audio', 'mime' => 'audio/webm', 'data_b64' => $wb64 ) === json_decode( $GLOBALS['qa']['posted'][1]['body'], true ) );
check( 'P3b media: its own per-IP and per-session buckets', 1 === ( $GLOBALS['qa']['bumps']['t2xm1m|'] ?? 0 ) && 1 === ( $GLOBALS['qa']['bumps'][ 't2xm1h|' . qa_rl() ] ?? 0 ) );
$GLOBALS['qa']['posted'] = null;
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), '{"kind":"audio","mime":"video/webm","data_b64":"QUJD"}' ) );
check( 'P3b media: a bad body is a 400 and is not forwarded', $wm instanceof WP_Error && 400 === $wm->data['status'] && 't2x_media_bad_mime' === $wm->code && null === $GLOBALS['qa']['posted'] );
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), str_repeat( 'x', T2X_WIDGET_MEDIA_MAX_BODY + 1 ) ) );
check( 'P3b media: an oversized body is a 413 and is not forwarded', $wm instanceof WP_Error && 413 === $wm->data['status'] && null === $GLOBALS['qa']['posted'] );
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => str_repeat( '0', 64 ), 'Content-Type' => 'application/json' ), array(), $wgood ) );
check( 'P3b media: wrong CSRF token refused, not forwarded', $wm instanceof WP_Error && 403 === $wm->data['status'] && null === $GLOBALS['qa']['posted'] );
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://evil.example', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), $wgood ) );
check( 'P3b media: cross-site refused, not forwarded', $wm instanceof WP_Error && 403 === $wm->data['status'] && null === $GLOBALS['qa']['posted'] );
$GLOBALS['qa']['upstream'] = array( 'code' => 429, 'body' => json_encode( array( 'error' => 'rate_limited', 'reason' => 'perMinute' ) ) );
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), $wgood ) );
check( 'P3b media: the service\'s rate limit is passed on as a 429 with our sentence', $wm instanceof WP_Error && 429 === $wm->data['status'] && 't2x_media_rate' === $wm->code );
$GLOBALS['qa']['upstream'] = array( 'code' => 400, 'body' => json_encode( array( 'error' => 'invalid_body', 'issues' => array( 'secret detail' ) ) ) );
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), $wgood ) );
check( 'P3b media: any other service answer is one fixed 502, with no upstream detail', $wm instanceof WP_Error && 502 === $wm->data['status'] && 't2x_media_failed' === $wm->code && false === strpos( $wm->message, 'secret' ) );
$GLOBALS['qa']['bumps']['t2xm1h|' . qa_rl() ] = T2X_WIDGET_MEDIA_SESSION_1H;
$GLOBALS['qa']['posted'] = null;
$wm = t2x_widget_media( new QA_Request( 'POST', array( 'Origin' => 'https://envision-connect.com', 'X-T2X-CSRF' => $wmc, 'Content-Type' => 'application/json' ), array(), $wgood ) );
check( 'P3b media: the 31st voice note of a session in an hour is refused here, not forwarded', $wm instanceof WP_Error && 429 === $wm->data['status'] && null === $GLOBALS['qa']['posted'] );
$GLOBALS['qa']['options']['t2x_widget_voice'] = 'off';
$GLOBALS['qa']['upstream']                    = null;
$GLOBALS['qa']['options']['t2x_widget_mode'] = 'off';
$GLOBALS['qa']['uid']                        = 0;

/* Addenda: tests first; both profiles use the same neutral core. */
add_filter('t2x_negotiation_settings', static function($settings, $workspace, $context) {
    $profile=$GLOBALS['qa']['negotiation_profile'] ?? $settings;
    if(!empty($GLOBALS['qa']['context_receipts_only']) && $context!==array('product_id'=>11,'qty'=>2,'upi'=>'GTIN-04711174724741')) {
        $profile['floor_receipt_id']=null; $profile['band_receipt_id']=null;
    }
    return $profile;
}, 10, 3);
$base=t2x_bridge_negotiation_settings('profile-a');
$base['floor_receipt_id']='floor-proof'; $base['band_receipt_id']='band-proof';
$GLOBALS['qa']['negotiation_profile']=array();
try { t2x_bridge_negotiation_settings(); check('PR890 missing profile fails closed',false); } catch(UnexpectedValueException $e) { check('PR890 missing profile fails closed',true); }
unset($GLOBALS['qa']['negotiation_profile']);
check('PR890 missing lineage issues nothing', t2x_bridge_quote_issue(array('jti'=>'lineage-test','floor_receipt_id'=>null,'band_receipt_id'=>null))===array());
check('PR890 present lineage verified', t2x_bridge_quote_issue(array('jti'=>'lineage-present','floor_receipt_id'=>'floor-proof','band_receipt_id'=>'band-proof'))['lineage_verified']===true);
foreach(array(array('profile-a','GBP','inclusive',2.0,24,5000),array('profile-b','EUR','exclusive',1.0,6,50)) as $profile) {
    $settings=$base; $settings['workspace_id']=$profile[0]; $settings['currency']=$profile[1]; $settings['vat_regime']=$profile[2];
     $settings['expiry_hours']=$profile[4]; $settings['limits']['approval_lot']=$profile[5];
    $GLOBALS['qa']['negotiation_profile']=$settings;
    $request=array('workspace_id'=>$profile[0],'shown_price'=>'100.00','qty'=>1,'offered_price'=>'99.00','pay_method'=>'bank_transfer');
    $result=t2x_bridge_pricing_agent_stub($request);
    check('NEUTRAL two profiles '.$profile[0], t2x_bridge_negotiation_settings($profile[0])['currency']===$profile[1] && ($profile[5]<100 ? $result['decision']==='needs_approval' : $result['amount']==='99.00'));
    $settings['limits']['approval_lot']=5000; $GLOBALS['qa']['negotiation_profile']=$settings;
    check('SPINE no-hardcoded-limit bank '.$profile[0], t2x_bridge_pricing_agent_stub($request)['amount']==='99.00');
    $settings['limits']['counter_ratio']=0.97; $settings['limits']['minimum_ratio']=0.96; $GLOBALS['qa']['negotiation_profile']=$settings;
    check('SPINE no-hardcoded-limit counter '.$profile[0], t2x_bridge_pricing_agent_stub(array('offered_price'=>'1.00')+$request)['amount']==='97.00');
}
$settings=$base; $settings['expiry_hours']=6;
$GLOBALS['qa']['negotiation_profile']=$settings;
$frozen=array('sid'=>str_repeat('d',32),'qid'=>'12345678-1234-4234-8234-123456789abc','product_id'=>11,'qty'=>1,'unit'=>'99.00','exp'=>time()+21600,'jti'=>'profile-000000000001','settings'=>array('expiry_hours'=>6));
$secret=str_repeat('a',48); $now=time(); $frozen['exp']=$now+21600;
$token=t2x_bridge_quote_token_make($secret,$frozen);
check('SPINE no-hardcoded-limit expiry', 'exp_too_far'===t2x_bridge_quote_token_check(t2x_bridge_quote_token_make($secret,array('exp'=>$now+21601)+$frozen),$secret,$frozen['sid'],$now,static function() { return true; })[0]);
 $settings['expiry_hours']=1; $GLOBALS['qa']['negotiation_profile']=$settings;
check('SPINE signed settings frozen', t2x_bridge_quote_token_check($token,$secret,$frozen['sid'],$now,static function() { return true; })===array('', $frozen));
unset($GLOBALS['qa']['negotiation_profile']);
$adapter=t2x_negotiation_platform_adapter();
foreach(array('apply_discount','read_cart','chosen_payment_method','product_facts') as $operation) { check('NEUTRAL adapter '.$operation, is_callable($adapter[$operation])); }

/* WP2 runtime contracts; pure + widget tests were written before production changes.
 * PHP cannot execute in this sandbox; CI php-tests must verify these runtime cases. */
$GLOBALS['qa']['negotiation_profile']=$base; $GLOBALS['qa']['negotiation_profile']['vat_regime']='exclusive';
$nc=qa_session(42);
WC()->cart=new QA_Cart(); WC()->cart->lines=array(array('product_id'=>11,'quantity'=>2,'line_subtotal'=>200));
$GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',true);
$GLOBALS['qa']['trade_price']=array(); $GLOBALS['qa']['countries'][42]='GB';
$GLOBALS['qa']['manage'][11]=false; $GLOBALS['qa']['meta'][11]['ff_moq']='1'; $GLOBALS['qa']['wcmmq']=array();
WC()->customer=new WC_Customer(42);

$ps=array('uid'=>42,'raw'=>$_COOKIE[T2X_BRIDGE_COOKIE],'salt'=>t2x_bridge_salt(),'now'=>time());
check('G14 customer device cart first offer no alarm', !t2x_bridge_probe_track($ps,999991,'100.00'));
check('G14 customer device cart one narrowing no alarm', !t2x_bridge_probe_track($ps,999991,'99.00'));
check('G14 customer device cart two narrowing no alarm', !t2x_bridge_probe_track($ps,999991,'98.00'));
check('G14 customer device cart three narrowing alarm', t2x_bridge_probe_track($ps,999991,'97.00'));
$saved_alarms=$GLOBALS['qa']['did'];
$GLOBALS['qa']['probe_interleave']=static function() use($ps) {
 t2x_bridge_probe_track($ps,999992,'99.00');
 t2x_bridge_probe_track($ps,999992,'98.00');
 t2x_bridge_probe_track($ps,999992,'97.00');
};
check('R6 interleaved inserts preserve three narrowing offers',t2x_bridge_probe_track($ps,999992,'100.00'));
$GLOBALS['qa']['did']=$saved_alarms;
$alarms=array_values(array_filter($GLOBALS['qa']['did'],static function($a) { return $a[0]==='t2x_probe_alarm'; }));
check('G14 all three hashed keys alarm', array('customer','device','cart')===array_column(array_column($alarms,1),0) && 64===strlen($alarms[0][1][1]));
check('PR890 negotiate defaults off', !t2x_bridge_negotiate_enabled());
$before=$GLOBALS['qa'];
check('PR890 disabled issue unavailable', qa_post('t2x_bridge_negotiate',$nc,array()) instanceof WP_Error);
check('PR890 disabled accept unavailable', qa_post('t2x_bridge_quote_accept',$nc,array()) instanceof WP_Error);
check('PR890 disabled routes no state', $before===$GLOBALS['qa']);
check('PR890 exact floor rejects 9.996', !t2x_bridge_floor_ok('9.996',1000,1));
check('PR890 large quantity floor rejects', !t2x_bridge_floor_ok('9.996',1000,10000));
check('PR890 exact boundary permits', t2x_bridge_floor_ok('10.00',1000,10000));
add_filter('t2x_negotiate_enabled',static function($v) { return $GLOBALS['qa']['negotiate_enabled'] ?? true; });
$GLOBALS['qa']['options']['woocommerce_checkout_page_id']=123;
$GLOBALS['qa']['options']['t2x_widget_mode']='on';
check('R10 visibility test has active widget',t2x_widget_active());
$GLOBALS['qa']['page_blocks'][123]=array('woocommerce/checkout');
$before=$GLOBALS['qa'];
$session_before=WC()->session->data;
check('R10 Blocks checkout unavailable despite enabled filter',!t2x_bridge_negotiate_enabled());
foreach(array('t2x_bridge_negotiate','t2x_bridge_quote_accept') as $route) {
 $refusal=qa_post($route,$nc,array());
 check('R10 Blocks checkout route refuses '.$route,$refusal instanceof WP_Error && $refusal->code==='t2x_unavailable');
}
check('R10 Blocks checkout routes no state',$before===$GLOBALS['qa'] && WC()->session->data===$session_before);
foreach(array('product','cart') as $context) {
 ob_start(); t2x_widget_negotiate_button($context); $button=ob_get_clean();
 check('R10 Blocks checkout button hidden '.$context,$button==='');
}
$GLOBALS['qa']['page_blocks'][123]=array();
check('R10 classic checkout remains enabled',t2x_bridge_negotiate_enabled());
foreach(array('product','cart') as $context) {
 ob_start(); t2x_widget_negotiate_button($context); $button=ob_get_clean();
 check('R10 classic checkout button visible '.$context,strpos($button,'data-t2x-negotiate="'.$context.'"')!==false);
}
$GLOBALS['qa']['options']['t2x_widget_mode']='off';
$nr=static function($b) use($nc) { return qa_post('t2x_bridge_negotiate',$nc,$b); };
add_filter('t2x_pricing_agent',static function($out) { $GLOBALS['qa']['lineage_agent_calls']=($GLOBALS['qa']['lineage_agent_calls'] ?? 0)+1; return $GLOBALS['qa']['agent_override'] ?? $out; });
// R19: all entry contexts refuse missing/invalid offers before pricing state.
foreach(array(array('product_id'=>11,'qty'=>2),array('cart'=>true),array('intent'=>'negotiate','product_id'=>11,'qty'=>2)) as $entry) {
 foreach(array('missing',null,'','0.00','-1.00','NaN','1.001',99) as $invalid) {
  $before=$GLOBALS['qa']['transients']; $session_before=WC()->session->data; $db_before=$GLOBALS['wpdb']->rows; $options_before=$GLOBALS['qa']['options'];
  $bumps_before=$GLOBALS['qa']['bumps']; // Isolate new cases from later route rate-limit fixtures.
  $agent_before=$GLOBALS['qa']['lineage_agent_calls'] ?? 0;
  $refused=$nr($entry+($invalid==='missing' ? array() : array('offered_price'=>$invalid)));
  check('R19 offer required no amount token decision', $refused instanceof WP_Error && $refused->code==='t2x_bad_offer');
  check('R19 offer required no pricing state', $before===$GLOBALS['qa']['transients'] && $session_before===WC()->session->data && $db_before===$GLOBALS['wpdb']->rows && $options_before===$GLOBALS['qa']['options'] && $agent_before===($GLOBALS['qa']['lineage_agent_calls'] ?? 0));
  $GLOBALS['qa']['bumps']=$bumps_before;
 }
}
$GLOBALS['qa']['agent_override']='garbage';
check('B032 agent garbage fails closed', array('decision'=>'needs_approval')===t2x_bridge_pricing_agent(array('shown_price'=>'100.00','qty'=>1,'pay_method'=>'card')));
unset($GLOBALS['qa']['agent_override']);
add_filter('t2x_pricing_suppressed',static function($v) { return $GLOBALS['qa']['suppressed'] ?? false; });
$GLOBALS['qa']['suppressed']=true;
check('G17 suppression generic approval only', array('decision'=>'needs_approval')===$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'50.00'))->data);
$GLOBALS['qa']['suppressed']=false;
add_filter('t2x_quote_floor_minor',static function($v) { return $GLOBALS['qa']['floor'] ?? null; });
check('B059 missing WP1 floor refuses bank quote', 'needs_approval'===$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'50.00','pay_method'=>'bank_transfer'))->data['decision']);
foreach(array('missing_floor','missing_band','empty','provisional') as $case) {
 $profile_before=$GLOBALS['qa']['negotiation_profile'];
 $key=$case==='missing_band' ? 'band_receipt_id' : 'floor_receipt_id';
 $GLOBALS['qa']['negotiation_profile'][$key]=$case==='provisional' ? 'provisional:wp1' : ($case==='empty' ? '' : null);
 $before=$GLOBALS['qa']['transients']; $session_before=WC()->session->data; $db_before=$GLOBALS['wpdb']->rows;
 $agent_before=$GLOBALS['qa']['lineage_agent_calls'] ?? 0;
 $refused=$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'99.00'));
 check('R15 lineage no quote '.$case,$refused->data===array('decision'=>'needs_approval'));
 check('R16 lineage no pricing state '.$case,$before===$GLOBALS['qa']['transients'] && $session_before===WC()->session->data && $db_before===$GLOBALS['wpdb']->rows && $agent_before===($GLOBALS['qa']['lineage_agent_calls'] ?? 0));
 $GLOBALS['qa']['negotiation_profile']=$profile_before;
}
$GLOBALS['qa']['floor']=9000;
$GLOBALS['qa']['context_receipts_only']=true;
// UPI identity: no stamp, or a malformed one, gets no concession and never reaches the pricing agent.
$bumps_upi=$GLOBALS['qa']['bumps'];
// Receipts granted whatever the UPI, so only the UPI guard can refuse.
unset($GLOBALS['qa']['context_receipts_only']);
foreach(array('','4711174724741','DS923+') as $bad_upi) {
 $GLOBALS['qa']['meta'][11]['_exsel_upi']=$bad_upi;
 $agent_before=$GLOBALS['qa']['lineage_agent_calls'] ?? 0;
 check('UPI missing refuses quote '.$bad_upi,$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'99.00'))->data===array('decision'=>'needs_approval') && $agent_before===($GLOBALS['qa']['lineage_agent_calls'] ?? 0));
}
$GLOBALS['qa']['meta'][11]['_exsel_upi']='GTIN-04711174724741';
$GLOBALS['qa']['bumps']=$bumps_upi;
$GLOBALS['qa']['context_receipts_only']=true;
check('R16 no-context receipts absent',!t2x_bridge_quote_lineage_valid(t2x_bridge_negotiation_settings()));
$na=$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'50.00','pay_method'=>'bank_transfer'));
check('R16 product qty receipts issue quote',isset($na->data['quote']));
unset($GLOBALS['qa']['context_receipts_only']);
check('B024 B027 B029 B031 signed session quote', isset($na->data['quote']) && $na->data['amount']==='98.50');
check('G11 third counter allowed', 'counter'===$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'50.00'))->data['decision']);
check('G11 fourth counter refused', 'needs_approval'===$nr(array('product_id'=>11,'qty'=>2,'offered_price'=>'50.00'))->data['decision']);
$tok=$na->data['quote'];
$public=json_decode(base64_decode(strtr(explode('.',$tok)[1],'-_','+/')),true);
foreach(array('upi','floor_receipt_id','band_receipt_id','settings','setting_version','workspace_id','bank_pct','bank_discount_pct') as $private) { check('review token hides '.$private,!array_key_exists($private,$public)); }
check('B059 agent response has one price only', !array_key_exists('bank_discount_pct',$na->data));

$bumps_upi=$GLOBALS['qa']['bumps'];
$GLOBALS['qa']['meta'][11]['_exsel_upi']='GTIN-00000000000017';
check('UPI relinked listing voids acceptance', qa_post('t2x_bridge_quote_accept',$nc,array('token'=>$tok))->data===array('decision'=>'needs_approval'));
$GLOBALS['qa']['meta'][11]['_exsel_upi']='GTIN-04711174724741';
$GLOBALS['qa']['bumps']=$bumps_upi;
$ac=qa_post('t2x_bridge_quote_accept',$nc,array('token'=>$tok));
check('B045 B046 accept stores quote', $ac instanceof WP_REST_Response && WC()->session->get('t2x_quote')!==null);
check('G12 acceptance replay refused', qa_post('t2x_bridge_quote_accept',$nc,array('token'=>$tok)) instanceof WP_Error);
$qkeep=WC()->session->get('t2x_quote');
check('UPI bound to the stored quote', $qkeep['claims']['upi']==='GTIN-04711174724741' && t2x_bridge_quote_upi_valid($qkeep['claims']));
add_filter('t2x_quote_floor_minor',static function($v,$pid,$qty,$upi) { $GLOBALS['qa']['floor_upi']=$upi; return $v; },20,4);
check('UPI bound quote prices the cart fee', t2x_bridge_quote_cart_fees(WC()->cart,$qkeep)!==null);
check('UPI reaches floor revalidation', ($GLOBALS['qa']['floor_upi'] ?? '')==='GTIN-04711174724741');
$GLOBALS['qa']['meta'][11]['_exsel_upi']='';
check('UPI removed voids cart fee and payment retry', t2x_bridge_quote_cart_fees(WC()->cart,$qkeep)===null && !t2x_bridge_quote_upi_valid($qkeep['claims']));
$GLOBALS['qa']['meta'][11]['_exsel_upi']='GTIN-04711174724741';
check('SPINE signed quote provenance', $qkeep['claims']['setting_version']==='provisional-1' && array_key_exists('floor_receipt_id',$qkeep['claims']) && array_key_exists('band_receipt_id',$qkeep['claims']));
foreach(array('missing_floor','missing_band','provisional','unverified') as $case) {
 $bad=$qkeep;
 if($case==='unverified') { $bad['claims']['lineage_verified']=false; }
 else { $bad['claims'][$case==='missing_band' ? 'band_receipt_id' : 'floor_receipt_id']=$case==='provisional' ? 'provisional:wp1' : null; }
 $quote_key='t2x_quote_'.$bad['claims']['jti'];
 $saved_quote=get_transient($quote_key); set_transient($quote_key,$bad,86400);
 $session_before=WC()->session->data; $transients_before=$GLOBALS['qa']['transients']; $rows_before=$GLOBALS['wpdb']->rows;
 $refused=qa_post('t2x_bridge_quote_accept',$nc,array('token'=>$tok));
 check('R16 stored lineage acceptance refuses without writes '.$case,$refused->data===array('decision'=>'needs_approval') && WC()->session->data===$session_before && $transients_before===$GLOBALS['qa']['transients'] && $rows_before===$GLOBALS['wpdb']->rows);
 WC()->session->set('t2x_quote',$bad); WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
 check('R15 stored lineage cannot discount '.$case,WC()->cart->fees===array());
 $bad_order=new QA_Order(array('meta'=>array('_t2x_quote_accept_payload'=>$bad['claims'])));
 check('R15 order lineage retry refuses '.$case,!t2x_bridge_quote_order_retry_valid($bad_order));
 set_transient($quote_key,$saved_quote,86400); WC()->session->data=$session_before;
}
WC()->session->set('chosen_payment_method','bacs');
WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('B059 B062 exact negative taxable discount labels', count(WC()->cart->fees)===1 && WC()->cart->fees[0][0]==='Negotiated price' && WC()->cart->fees[0][1]===-3.0 && WC()->cart->fees[0][2]);
check('B046 VAT base reduced by discounts', abs((200+array_sum(array_column(WC()->cart->fees,1)))*qa_vat_rate('GB')-39.4)<0.00001);

WC()->session->set('t2x_quote_notice',false);
$before_mismatch=count($GLOBALS['qa']['notices']);
// R6: another tax class must never alter the agreed gross reduction.
$mixed_product=new QA_Product(22,'publish','100.00',true); $mixed_product->tax_class='reduced';
$GLOBALS['qa']['products'][22]=$mixed_product;
WC()->cart->lines[]=array('product_id'=>22,'quantity'=>1,'line_subtotal'=>100);
WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('R6 mixed tax classes refuse discount',WC()->cart->fees===array() && count($GLOBALS['qa']['notices'])===$before_mismatch+1);
$notice_count=count($GLOBALS['qa']['notices']);
t2x_bridge_quote_apply(WC()->cart);
check('N3 mismatch retained once',WC()->session->get('t2x_quote')===$qkeep && count($GLOBALS['qa']['notices'])===$notice_count);
array_pop(WC()->cart->lines); WC()->cart->calculate_totals();
check('N3 restored cart reapplies',count(WC()->cart->fees)===1);
WC()->session->set('t2x_quote',$qkeep);

WC()->cart->shipping_total=10; WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('N shipping same rate permits discount',count(WC()->cart->fees)===1 && WC()->cart->fees[0][1]===-3.0);
$GLOBALS['qa']['shipping_rates']=array('rate'=>0.2,'label'=>'Different shipping class');
$GLOBALS['qa']['shipping_taxes']=array(99=>2.0); WC()->cart->calculate_totals();
check('N shipping same effective rate with different tax ID permits discount',count(WC()->cart->fees)===1);
unset($GLOBALS['qa']['shipping_taxes']);
$GLOBALS['qa']['shipping_rates']=array('rate'=>0.1); WC()->cart->calculate_totals();
check('N shipping other rate refuses discount',WC()->cart->fees===array());
unset($GLOBALS['qa']['shipping_rates']);
WC()->cart->shipping_total=0; WC()->session->set('t2x_quote',$qkeep);
$changed_tax=$qkeep; $changed_tax['tax_rates']=array('rate'=>0.1); WC()->session->set('t2x_quote',$changed_tax);
WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('R6 rate changed since quote refuses discount',WC()->cart->fees===array());
WC()->session->set('t2x_quote',$qkeep);

WC()->cart->lines[0]['line_subtotal']=199; WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('review tier price discounts actual line only', WC()->cart->fees[0][1]===-2.0);
WC()->cart->lines[0]['line_subtotal']=190; WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('review tier already below agreed unit refuses fees',WC()->cart->fees===array());
WC()->session->set('t2x_quote',$qkeep); WC()->cart->lines[0]['line_subtotal']=200;

foreach(array(array('inclusive',11820,11821),array('exclusive',9850,9851)) as $vat) {
 $vquote=$qkeep; $vquote['claims']['settings']['vat_regime']=$vat[0];
 $GLOBALS['qa']['floor']=$vat[1];
 check('review PHP profile basis accepts '.$vat[0],t2x_bridge_quote_cart_fees(WC()->cart,$vquote)!==null);
 $GLOBALS['qa']['floor']=$vat[2];
 check('review PHP profile basis refuses '.$vat[0],t2x_bridge_quote_cart_fees(WC()->cart,$vquote)===null);
}
$GLOBALS['qa']['floor']=9000;
// Round 3: coupons must never combine with either negotiated fee.
WC()->cart->coupons=array('twenty-off'); WC()->cart->fees=array();
t2x_bridge_quote_apply(WC()->cart);
check('R3 coupon refuses both quote fees', WC()->cart->fees===array());
WC()->cart->coupons=array();
class QA_Quote_Fee {
 use QA_Strict;
 private $name; public $total; public $tax;
 public function __construct($name,$total=-3.0,$tax=-0.6) { $this->name=$name; $this->total=$total; $this->tax=$tax; }
 public function get_name() { return $this->name; }
 public function get_total() { return $this->total; }
 public function get_total_tax() { return $this->tax; }
 public function get_data() { return array('name'=>$this->name,'total'=>$this->total,'total_tax'=>$this->tax); }
}
class QA_Quote_Meta {
 use QA_Strict; private $id;
 public function __construct($id) { $this->id=$id; }
 public function get_data() { return array('id'=>$this->id,'key'=>'configuration','value'=>'standard'); }
}
class QA_Quote_Line {
 use QA_Strict;
 public $total='200.00'; public $meta_id=0;
 public function get_data() { return array('id'=>$this->meta_id,'order_id'=>$this->meta_id,'meta_data'=>array(new QA_Quote_Meta($this->meta_id)),'product_id'=>11,'variation_id'=>0,'quantity'=>2,'subtotal'=>'200.00','total'=>$this->total,'total_tax'=>'40.00'); }
}
// Shipping at the product's tax rate retains the same net AND gross reduction.
$shipping_quote=$qkeep; $shipping_quote['claims']['jti']='shipping-n-review';
WC()->session->set('t2x_quote',$shipping_quote); WC()->cart->shipping_total=10;
$shipping_order=new QA_Order(array('id'=>9696,'fees'=>array(new QA_Quote_Fee('Negotiated price'))));
t2x_bridge_quote_reserve_order($shipping_order,array());
check('R16 real reservation retains receipts',$shipping_order->get_meta('_t2x_quote_accept_payload')['floor_receipt_id']===$qkeep['claims']['floor_receipt_id'] && $shipping_order->get_meta('_t2x_quote_accept_payload')['band_receipt_id']===$qkeep['claims']['band_receipt_id'] && t2x_bridge_quote_order_retry_valid($shipping_order));
$GLOBALS['qa']['meta'][11]['_exsel_upi']='';
check('UPI removed refuses the reserved order payment retry', !t2x_bridge_quote_order_retry_valid($shipping_order));
$GLOBALS['qa']['meta'][11]['_exsel_upi']='GTIN-04711174724741';
check('UPI restored allows the payment retry', t2x_bridge_quote_order_retry_valid($shipping_order));
check('N shipping same-rate reservation preserves gross',$shipping_order->get_meta('_t2x_quote_claim')==='shipping-n-review');
$GLOBALS['qa']['shipping_taxes']=array(); WC()->cart->calculate_totals();
check('N untaxed shipping rejects allocation',WC()->cart->fees===array());
unset($GLOBALS['qa']['shipping_taxes']); WC()->cart->shipping_total=0; WC()->session->set('t2x_quote',$qkeep);
// R5: validate saved amounts before consuming the single-use reservation.
foreach(array(array(199,-3,-0.6),array(200,-3,-0.59),array(200,-2.99,-0.61)) as $bad) {
 WC()->session->set('t2x_quote',$qkeep); WC()->cart->lines[0]['line_subtotal']=$bad[0];
 $bad_order=new QA_Order(array('fees'=>array(new QA_Quote_Fee('Negotiated price',$bad[1],$bad[2]))));
 try { t2x_bridge_quote_reserve_order($bad_order,array()); check('R5 stale saved fee rejected '.json_encode($bad),false); }
 catch(RuntimeException $e) { check('R5 stale saved fee rejected '.json_encode($bad),strpos($e->getMessage(),'The quote has been cleared.')!==false && WC()->session->get('t2x_quote')===null); }
 check('R5 invalid fee does not consume quote',!t2x_bridge_quote_consumed($qkeep['claims']['jti']));
}
WC()->cart->lines[0]['line_subtotal']=200;
$stale_order=new QA_Order(array('fees'=>array(new QA_Quote_Fee('Negotiated price'))));
foreach(array('expiry','stock','price','coupon','disabled','blocks_checkout','missing','no_cart') as $changed) {
 WC()->session->set('t2x_quote',$qkeep);
 $GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',true);
 WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
 if($changed==='expiry') { $q=$qkeep; $q['claims']['exp']=time()-1; WC()->session->set('t2x_quote',$q); }
 if($changed==='stock') { $GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',false); }
 if($changed==='price') { $GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','101.00',true); }
 if($changed==='coupon') { WC()->cart->coupons=array('twenty-off'); }
 if($changed==='disabled') { $GLOBALS['qa']['negotiate_enabled']=false; }
 if($changed==='blocks_checkout') { $GLOBALS['qa']['page_blocks'][123]=array('woocommerce/checkout'); }
 if($changed==='missing') { WC()->session->set('t2x_quote',null); }
 if($changed==='gateway') { WC()->session->set('chosen_payment_method','stripe'); }
 $saved_cart=WC()->cart;
 if($changed==='no_cart') { WC()->cart=null; }
 try { t2x_bridge_quote_reserve_order($stale_order,array()); check('R3 stale '.$changed.' aborts checkout',false); }
 catch(RuntimeException $e) { check('R3 stale '.$changed.' aborts checkout', strpos($e->getMessage(),'The quote has been cleared.')!==false && WC()->session->get('t2x_quote')===null); }
 WC()->cart=$saved_cart; WC()->cart->coupons=array(); $GLOBALS['qa']['negotiate_enabled']=true;
 $GLOBALS['qa']['page_blocks'][123]=array();
 WC()->session->set('chosen_payment_method','bacs');
}
$GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',true);
WC()->session->set('t2x_quote',$qkeep);
// Store API never participates in quote validation, claims or acceptance.
$store_quote=$qkeep; $store_quote['claims']['jti']='unsupported-store-api-quote';
foreach(array('live','expired','missing','disabled') as $state) {
 $q=$store_quote; if($state==='expired') { $q['claims']['exp']=time()-1; }
 WC()->session->set('t2x_quote',$state==='missing' ? null : $q);
 $GLOBALS['qa']['negotiate_enabled']=$state!=='disabled';
 $GLOBALS['qa']['rest_request']=true;
 WC()->cart->fees=array();
 $session_before=WC()->session->data; $notices_before=$GLOBALS['qa']['notices']; $rows_before=$GLOBALS['wpdb']->rows;
 $ordinary=new QA_Order(array('id'=>9494,'status'=>'checkout-draft','fees'=>array(new QA_Quote_Fee('Other fee',2,0.4))));
 t2x_bridge_quote_apply(WC()->cart);
 t2x_bridge_quote_reserve_order($ordinary,array());
 t2x_bridge_quote_order(9494,array(),$ordinary);
 $GLOBALS['qa']['orders'][9494]=$ordinary;
 $passive_ops=qa_ops_of(static function() use($ordinary) {
  t2x_bridge_quote_clear_order(9494);
  t2x_bridge_quote_retry_acceptance(9494);
  t2x_bridge_quote_pay_guard($ordinary);
 });
 check('R10 Store API callbacks passive '.$state,$passive_ops===array());
 foreach(array('woocommerce_store_api_checkout_update_order_from_request','woocommerce_store_api_checkout_order_processed') as $hook) {
  foreach($GLOBALS['qa']['actions'][$hook] ?? array() as $cb) { $cb($ordinary); }
 }
 check('R10 Store API passive '.$state,WC()->cart->fees===array() && WC()->session->data===$session_before
  && $GLOBALS['qa']['notices']===$notices_before && $GLOBALS['wpdb']->rows===$rows_before && !$ordinary->get_meta('_t2x_quote_claim')
  && count($ordinary->get_items('fee'))===1 && empty($ordinary->f['totals_recalculated']));
 // Stale draft fees are removed, never honoured or used to reserve a quote.
 $draft=new QA_Order(array('id'=>9495,'status'=>'checkout-draft','fees'=>array(21=>new QA_Quote_Fee('Negotiated price'),22=>new QA_Quote_Fee('Other fee',2,0.4))));
 $draft->update_meta_data('_t2x_quote_claim',$store_quote['claims']['jti']);
 $draft->update_meta_data('_t2x_quote_accept_payload',$store_quote['claims']);
 t2x_bridge_quote_record_acceptance($draft);
 t2x_bridge_quote_pay_guard($draft);
 foreach(array('woocommerce_store_api_checkout_update_order_from_request','woocommerce_store_api_checkout_order_processed') as $hook) {
  foreach($GLOBALS['qa']['actions'][$hook] ?? array() as $cb) { $cb($draft); }
 }
 check('R10 Store API removes stale fee '.$state,!t2x_bridge_quote_order_has_fees($draft) && isset($draft->f['fees'][22])
  && ($draft->f['totals_recalculated'] ?? 0)===1 && !$draft->get_meta('_t2x_quote_accept_retry') && !$draft->get_meta('_t2x_quote_accept_done')
  && WC()->session->data===$session_before && $GLOBALS['qa']['notices']===$notices_before && $GLOBALS['wpdb']->rows===$rows_before);
}
$GLOBALS['qa']['rest_request']=false; $GLOBALS['qa']['negotiate_enabled']=true;
WC()->session->set('t2x_quote',$qkeep);
check('R10 Blocks reservation removed',!function_exists('t2x_bridge_quote_blocks_guard'));

$notice_count=count($GLOBALS['qa']['notices']);
t2x_bridge_quote_pay_guard($stale_order);
check('R3 order-pay quote fee rejected',count($GLOBALS['qa']['notices'])===$notice_count+1);
$ordinary_order=new QA_Order(array('fees'=>array(new QA_Quote_Fee('Other fee'))));
WC()->session->set('t2x_quote',null); WC()->session->set('t2x_quote_checkout_block',false);
t2x_bridge_quote_pay_guard($ordinary_order);
WC()->session->set('t2x_quote',$qkeep);
$GLOBALS['qa']['orders'][9797]=$ordinary_order;
$ordinary_ops=qa_ops_of(static function() { t2x_bridge_quote_retry_acceptance(9797); });
check('N4 ordinary status change returns without acceptance work',$ordinary_ops===array('wc_get_order'));
check('R3 unrelated orders unaffected',!t2x_bridge_quote_order_has_fees($ordinary_order) && count($GLOBALS['qa']['notices'])===$notice_count+1);
check('R3 order-pay guard registered',in_array('t2x_bridge_quote_pay_guard',$GLOBALS['qa']['actions']['woocommerce_before_pay_action'] ?? array(),true));
foreach(array('bacs','stripe','paypal') as $gateway) { WC()->session->set('chosen_payment_method',$gateway); WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart); check('B059 B062 '.$gateway.' same negotiated price no extra discount', count(WC()->cart->fees)===1 && WC()->cart->fees[0][1]===-3.0); }
WC()->session->set('chosen_payment_method','bacs');
// Woo round-tax-at-subtotal preserves fractional net line precision.
$subtotal_q=$qkeep; $subtotal_q['claims']['jti']='f1-subtotal-rounding';
WC()->session->set('t2x_quote',$subtotal_q); WC()->cart->lines[0]['line_subtotal']=199.3333333333333;
WC()->cart->calculate_totals();
check('F1 unrounded subtotal retains cart quote',count(WC()->cart->fees)===1 && WC()->cart->fees[0][1]===-2.33);
$subtotal_order=new QA_Order(array('id'=>9876,'fees'=>array(new QA_Quote_Fee('Negotiated price',-2.33,-0.466))));
t2x_bridge_quote_reserve_order($subtotal_order,array());
check('F1 unrounded subtotal reserves quote',$subtotal_order->get_meta('_t2x_quote_claim')===$subtotal_q['claims']['jti']);
WC()->cart->lines[0]['line_subtotal']=200; WC()->session->set('t2x_quote',$qkeep);
$GLOBALS['qa']['accepted_count']=0;
add_filter('t2x_quote_accept',static function($v) { $GLOBALS['qa']['accepted_count']++; return array('recorded'=>empty($GLOBALS['qa']['accept_fail'])); });
$qo=new QA_Order(array('id'=>9191,'status'=>'pending','customer'=>42,'email'=>'qa@example.test','created'=>time()));
$qo->f['fees']=array(new QA_Quote_Fee('Negotiated price'));
$GLOBALS['qa']['accept_fail']=true;
t2x_bridge_quote_reserve_order($qo,array());
$payload=$qo->get_meta('_t2x_quote_accept_payload');
check('R16 real order payload retains both receipts',$payload['floor_receipt_id']===$qkeep['claims']['floor_receipt_id'] && $payload['band_receipt_id']===$qkeep['claims']['band_receipt_id'] && t2x_bridge_quote_order_retry_valid($qo));
$GLOBALS['qa']['reload_meta']=static function($order) {
 $c=$order->get_meta('_t2x_quote_accept_payload'); $c['floor_receipt_id']=null;
 $order->update_meta_data('_t2x_quote_accept_payload',$c);
};
t2x_bridge_quote_record_acceptance($qo);
check('R16 reloaded missing lineage cannot reach issuer',$GLOBALS['qa']['accepted_count']===0 && !$qo->get_meta('_t2x_quote_accept_retry') && !$qo->get_meta('_t2x_quote_accept_done'));
$qo->update_meta_data('_t2x_quote_accept_payload',$payload);
$loser=new QA_Order(array('id'=>9393,'status'=>'pending','customer'=>42,'email'=>'qa@example.test','created'=>time()));
$loser->f['fees']=array(new QA_Quote_Fee('Negotiated price'));
try { t2x_bridge_quote_reserve_order($loser,array()); check('PR890 racing checkout refuses before save',false); } catch(RuntimeException $e) { check('PR890 racing checkout refuses before save',true); }
WC()->session->set('t2x_quote',$qkeep);
t2x_bridge_quote_order(9191,array(),$qo);
check('PR890 issuer failure retry marker', $qo->get_meta('_t2x_quote_accept_retry') && WC()->session->get('t2x_quote')!==null);
// N1: classic checkout rebuilds items after a failed payment; the fee must survive.
$GLOBALS['qa']['orders'][9191]=$qo; WC()->session->set('order_awaiting_payment',9191);
foreach(array('stripe','3ds','paypal') as $failure) {
 $qo->f['status']='failed'; $qo->remove_order_items();
 check('F1 persisted items deleted '.$failure,wc_get_order(9191)->get_items()===array());
 WC()->cart->calculate_totals();
 $qo->f['lines']=array(new QA_Quote_Line());
 check('N1 resumed fee '.$failure,count(WC()->cart->fees)===1 && WC()->cart->fees[0][1]===-3.0);
 $qo->f['fees']=array(new QA_Quote_Fee('Negotiated price'));
 t2x_bridge_quote_reserve_order($qo,array());
}
$tampered=clone $qo; $tampered->f['fees']=array(new QA_Quote_Fee('Negotiated price',-4,-0.8));
try { t2x_bridge_quote_reserve_order($tampered,array()); check('F1 rebuilt fee tampering aborts',false); }
catch(RuntimeException $e) { check('F1 rebuilt fee tampering aborts',WC()->session->get('t2x_quote')===null); }
WC()->session->set('t2x_quote',$qkeep);
$original_lines=WC()->cart->lines;
$GLOBALS['qa']['products'][33]=new QA_Product(33,'publish','100.00',true);
// Independent retry cases start with all quote session keys and QA controls restored.
$retry_qa=$GLOBALS['qa'];
$retry_session=array('t2x_quote'=>$qkeep,'t2x_quote_sid'=>$qkeep['claims']['sid'],
 't2x_quote_notice'=>false,'t2x_quote_checkout_block'=>false,'t2x_quote_aborted_order'=>null,
 'order_awaiting_payment'=>9191,'chosen_payment_method'=>'bacs');
foreach(array('qty','other_line','subtotal','expiry') as $change) {
 $GLOBALS['qa']=$retry_qa;
 foreach($retry_session as $key=>$value) { WC()->session->set($key,$value); }
 WC()->cart->lines=$original_lines; WC()->cart->fees=array();
 if($change==='qty') { WC()->cart->lines[0]['quantity']=1; }
 if($change==='other_line') { WC()->cart->lines[]=array('product_id'=>33,'quantity'=>1,'line_subtotal'=>100); }
 if($change==='subtotal') { WC()->cart->lines[0]['line_subtotal']=201; }
 if($change==='expiry') { $q=$qkeep; $q['claims']['exp']=time()-1; WC()->session->set('t2x_quote',$q); }
 WC()->cart->calculate_totals(); $no_fee=clone $qo; $no_fee->f['fees']=array();
 // Changed cart hashes make Woo create a NEW order instead of resuming the old one.
 $replacement=new QA_Order(array('id'=>9898,'fees'=>array()));
 try { t2x_bridge_quote_reserve_order($replacement,array()); check('R9 ordinary replacement order '.$change,true); }
 catch(RuntimeException $e) { check('R9 ordinary replacement order '.$change,false); }
 try { t2x_bridge_quote_reserve_order($no_fee,array()); check('N1 abort changed retry '.$change,false); }
 catch(RuntimeException $e) { check('N1 abort changed retry '.$change,WC()->cart->fees===array() && WC()->session->get('t2x_quote')===null); }
 try { t2x_bridge_quote_reserve_order($no_fee,array()); check('F1 next full price retry '.$change,!$no_fee->get_meta('_t2x_quote_claim') && !$no_fee->get_meta('_t2x_quote_reservation') && !$no_fee->get_meta('_t2x_quote_accept_payload') && WC()->session->get('t2x_quote_aborted_order')===null); }
 catch(RuntimeException $e) { check('F1 next full price retry '.$change,false); }
}
// Unsaved orders all have ID zero; that is never sufficient recovery ownership.
WC()->session->set('t2x_quote',null); WC()->session->set('t2x_quote_aborted_order',0);
$unsaved_retry=clone $qo; $unsaved_retry->f['id']=0; $unsaved_retry->f['fees']=array();
try { t2x_bridge_quote_reserve_order($unsaved_retry,array()); check('PR890 zero ID cannot skip retry check',false); }
catch(RuntimeException $e) { check('PR890 zero ID cannot skip retry check',true); }
// A marker owned by another order must not bypass this order's missing-fee check.
WC()->session->set('t2x_quote',null); WC()->session->set('t2x_quote_aborted_order',9898);
$foreign_retry=clone $qo; $foreign_retry->f['fees']=array();
try { t2x_bridge_quote_reserve_order($foreign_retry,array()); check('PR890 foreign abort marker cannot skip retry check',false); }
catch(RuntimeException $e) { check('PR890 foreign abort marker cannot skip retry check',true); }
// A fresh, unconsumed quote must be checked even for the same aborted order.
$fresh_retry=$qkeep; $fresh_retry['claims']['jti']='pr890-fresh-after-abort';
WC()->session->set('t2x_quote',$fresh_retry); WC()->cart->lines=$original_lines;
try { t2x_bridge_quote_reserve_order($foreign_retry,array()); check('PR890 later quote cannot skip missing fee check',false); }
catch(RuntimeException $e) { check('PR890 later quote cannot skip missing fee check',true); }
WC()->session->set('t2x_quote_aborted_order',null);
WC()->cart->lines=$original_lines; WC()->session->set('t2x_quote',$qkeep); WC()->session->set('t2x_quote_checkout_block',false);
WC()->session->set('order_awaiting_payment',9393); WC()->cart->calculate_totals();
check('N1 another order gets no fee',WC()->cart->fees===array());
WC()->session->set('order_awaiting_payment',null);
// Payment retry uses persisted order evidence, even after the cart/session changes.
foreach(array('stripe','paypal') as $gateway) {
 WC()->session->set('chosen_payment_method',$gateway); $qo->f['status']='failed';
 $before=count($GLOBALS['qa']['notices']); t2x_bridge_quote_pay_guard($qo);
 check('R5 failed payment retry allowed '.$gateway,count($GLOBALS['qa']['notices'])===$before);
}
$saved_cart=WC()->cart; WC()->cart=null;
$before=count($GLOBALS['qa']['notices']); t2x_bridge_quote_pay_guard($qo);
check('R5 retry independent of changed or empty cart',count($GLOBALS['qa']['notices'])===$before);
WC()->cart=$saved_cart;
foreach(array('other_order','line','fee','removed_fee','expired','cancelled') as $edit) {
 $edited=clone $qo;
 if($edit==='other_order') { $edited->f['id']=9999; }
 if($edit==='line') { $line=new QA_Quote_Line(); $line->total='199.00'; $edited->f['lines']=array($line); }
 if($edit==='fee') { $edited->f['fees']=array(new QA_Quote_Fee('Negotiated price',-4,-0.8)); }
 if($edit==='removed_fee') { $edited->f['fees']=array(); }
 if($edit==='expired') { $record=$edited->get_meta('_t2x_quote_reservation'); $record['exp']=time()-1; $edited->update_meta_data('_t2x_quote_reservation',$record); }
 if($edit==='cancelled') { $edited->f['status']='cancelled'; }
 $before=count($GLOBALS['qa']['notices']); t2x_bridge_quote_pay_guard($edited);
 check('R5 retry blocks '.$edit,count($GLOBALS['qa']['notices'])===$before+1);
}

$consumed=WC()->session->get('t2x_quote');
WC()->session->set('t2x_quote',$qkeep);
WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('PR890 consumed quote gives second checkout no discount', WC()->cart->fees===array());
$GLOBALS['qa']['ext_cache']=true;
$cache_jti='quote-cache-00000001';
check('PR890 cache quote initially unconsumed', !t2x_bridge_quote_consumed($cache_jti));
check('PR890 cache quote claim succeeds', t2x_bridge_claim_nonce('order|quote|'.$cache_jti));
$GLOBALS['qa']['cache_add']=array();
check('PR890 cache quote consumption survives eviction', t2x_bridge_quote_consumed($cache_jti));
$GLOBALS['qa']['ext_cache']=false;
$second=new QA_Order(array('id'=>9292,'status'=>'pending','customer'=>42,'email'=>'qa@example.test','created'=>time()));
t2x_bridge_quote_order(9292,array(),$second);
check('PR890 second order cannot reuse quote', !$second->get_meta('_t2x_quote_jti') && $GLOBALS['qa']['accepted_count']===1);
WC()->session->set('t2x_quote',$consumed);
$GLOBALS['qa']['accept_fail']=false; $GLOBALS['qa']['accepted_count']=0;
t2x_bridge_quote_order(9191,array(),$qo); t2x_bridge_quote_order(9191,array(),$qo);
check('PR890 same order retry succeeds', $qo->get_meta('_t2x_quote_accept_done')===$qkeep['claims']['jti']);
check('B032 idempotent acceptance metadata', $GLOBALS['qa']['accepted_count']===1 && $qo->get_meta('_t2x_quote_id')!=='');
// A real classic order has no ID until Woo saves it. Metadata gets IDs too.
$classic_quote=$qkeep; $classic_quote['claims']['jti']='classic-r5-unique';
WC()->session->set('t2x_quote',$classic_quote);
$classic_line=new QA_Quote_Line();
$classic=new QA_Order(array('id'=>0,'status'=>'pending','lines'=>array($classic_line),'fees'=>array(new QA_Quote_Fee('Negotiated price'))));
t2x_bridge_quote_reserve_order($classic,array());
$classic->f['id']=9595; $classic_line->meta_id=123;
t2x_bridge_quote_order(9595,array(),$classic);
WC()->session->set('t2x_quote',null);
$before=count($GLOBALS['qa']['notices']); t2x_bridge_quote_pay_guard($classic);
check('R5 classic save and metadata IDs preserve retry after session cleared',count($GLOBALS['qa']['notices'])===$before);
$classic->f['status']='cancelled';
$before=count($GLOBALS['qa']['notices']); t2x_bridge_quote_pay_guard($classic);
check('R5 cancellation blocks original payment',count($GLOBALS['qa']['notices'])===$before+1);
WC()->session->set('t2x_quote',$classic_quote); WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
check('R5 cancellation never releases consumed discount',WC()->cart->fees===array());
foreach(array('exempt','disabled') as $tax_case) {
 $tax_quote=$qkeep; $tax_quote['claims']['jti']='tax-r5-'.$tax_case;
 WC()->session->set('t2x_quote',$tax_quote);
 $GLOBALS['qa']['vat_exempt']=$tax_case==='exempt'; $GLOBALS['qa']['tax_enabled']=$tax_case!=='disabled'; $GLOBALS['qa']['fee_tax_rate']=0.2;
 WC()->customer=new WC_Customer(42);
 $tax_order=new QA_Order(array('id'=>9696,'fees'=>array(new QA_Quote_Fee('Negotiated price',-3,0))));
 t2x_bridge_quote_reserve_order($tax_order,array());
 check('R5 zero tax reservation '.$tax_case,$tax_order->get_meta('_t2x_quote_claim')===$tax_quote['claims']['jti']);
}
// R6: matching Woo allocation alone is insufficient if gross differs from the agreement.
$gross_quote=$qkeep; $gross_quote['claims']['jti']='r6-gross-unique'; WC()->session->set('t2x_quote',$gross_quote); $GLOBALS['qa']['vat_exempt']=false; $GLOBALS['qa']['tax_enabled']=true; $GLOBALS['qa']['fee_tax_rate']=0.1;
try { t2x_bridge_quote_reserve_order(new QA_Order(array('fees'=>array(new QA_Quote_Fee('Negotiated price',-3,-0.3)))),array()); check('R6 wrong gross rejected',false); }
catch(RuntimeException $e) { check('R6 wrong gross rejected',true); }
// Recording retries survive an expired reservation and no Woo session/cart.
$saved_cart=WC()->cart; $saved_session=WC()->session; WC()->cart=null; WC()->session=null;
$retry_order=clone $qo; $retry_order->update_meta_data('_t2x_quote_accept_done','');
$payload=$retry_order->get_meta('_t2x_quote_accept_payload'); $payload['exp']=time()-1; $retry_order->update_meta_data('_t2x_quote_accept_payload',$payload);
$expired=$retry_order->get_meta('_t2x_quote_reservation'); $expired['exp']=time()-1; $retry_order->update_meta_data('_t2x_quote_reservation',$expired);
$GLOBALS['qa']['accepted_count']=0; $GLOBALS['qa']['accept_fail']=false;
$GLOBALS['qa']['orders'][9191]=$retry_order;
$pay_retry=$GLOBALS['qa']['actions']['woocommerce_before_pay_action'][1]; $pay_retry($retry_order);
$status_retry=$GLOBALS['qa']['actions']['woocommerce_order_status_changed'][0]; $status_retry(9191);
$cron_retry=$GLOBALS['qa']['actions']['t2x_quote_accept_retry'][0]; $cron_retry(9191);
check('R6 expired empty cart retry recorded once',$GLOBALS['qa']['accepted_count']===1 && $retry_order->get_meta('_t2x_quote_accept_done')===$qkeep['claims']['jti']);
WC()->cart=$saved_cart; WC()->session=$saved_session;
$GLOBALS['qa']['vat_exempt']=false; $GLOBALS['qa']['tax_enabled']=true; unset($GLOBALS['qa']['fee_tax_rate']); WC()->customer=null;
foreach(array('expiry','sid','qty','product','stock') as $bad) {
 $q=$qkeep; WC()->cart->lines=array(array('product_id'=>11,'quantity'=>2,'line_subtotal'=>200));
 if($bad==='expiry') { $q['claims']['exp']=time()-1; }
 if($bad==='sid') { $q['claims']['sid']='wrong'; }
 if($bad==='qty') { WC()->cart->lines[0]['quantity']=1; }
 if($bad==='product') { WC()->cart->lines[0]['product_id']=22; }
 if($bad==='stock') { $GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',false); }
 WC()->session->set('t2x_quote',$q); WC()->cart->fees=array(); t2x_bridge_quote_apply(WC()->cart);
 check('G12 checkout '.$bad.' rejects fee with correct retention', WC()->cart->fees===array() && (in_array($bad,array('expiry','sid'),true) ? WC()->session->get('t2x_quote')===null : WC()->session->get('t2x_quote')===$q));
}
// Round 9: stale session state must never poison an ordinary checkout.
$GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',true);
$GLOBALS['qa']['floor']=9000; WC()->cart->lines=$original_lines;
WC()->session->set('order_awaiting_payment',null);
foreach(array('none','expired','consumed','different_product','disabled','zero','tier') as $state) {
 $q=$qkeep; $q['claims']['jti']='round9-'.$state;
 WC()->cart->lines=$original_lines;
 if($state==='expired') { $q['claims']['exp']=time()-1; }
 if($state==='consumed') { t2x_bridge_claim_nonce('order|quote|'.$q['claims']['jti']); }
 if($state==='different_product') { WC()->cart->lines=array(array('product_id'=>33,'quantity'=>1,'line_subtotal'=>100)); }
 if($state==='zero') { $q['claims']['unit']='100.00'; }
 if($state==='tier') { WC()->cart->lines[0]['line_subtotal']=190; }
 $GLOBALS['qa']['negotiate_enabled']=$state!=='disabled';
 WC()->session->set('t2x_quote',$state==='none' ? null : $q);
 WC()->session->set('t2x_quote_checkout_block',true);
 WC()->cart->calculate_totals();
 try { t2x_bridge_quote_reserve_order(new QA_Order(array('fees'=>array())),array()); check('R9 ordinary checkout '.$state,true); }
 catch(RuntimeException $e) { check('R9 ordinary checkout '.$state,false); }
 if($state==='expired' || $state==='consumed') { check('R9 clears '.$state,WC()->session->get('t2x_quote')===null); }
}
$GLOBALS['qa']['negotiate_enabled']=true; WC()->cart->lines=$original_lines;
$live_q=$qkeep; $live_q['claims']['jti']='round9-live'; WC()->session->set('t2x_quote',$live_q);
try { t2x_bridge_quote_reserve_order(new QA_Order(array('fees'=>array())),array()); check('R9 live missing fee aborts',false); }
catch(RuntimeException $e) { check('R9 live missing fee aborts',true); }
$expired_q=$qkeep; $expired_q['claims']['exp']=time()-1;
WC()->session->set('t2x_quote',$expired_q); WC()->session->set('t2x_quote_notice',false);
$before=count($GLOBALS['qa']['notices']); t2x_bridge_quote_valid(WC()->cart); t2x_bridge_quote_valid(WC()->cart);
check('R9 expiry notice once',count($GLOBALS['qa']['notices'])===$before+1);
foreach(array('woocommerce_payment_complete','woocommerce_thankyou','woocommerce_order_status_changed') as $hook) {
 WC()->session->set('t2x_quote_aborted_order',9191);
 WC()->session->set('t2x_quote',$qkeep); $qo->f['status']=$hook==='woocommerce_order_status_changed' ? 'on-hold' : 'processing'; $GLOBALS['qa']['orders'][9191]=$qo;
 check('R9 cleanup hook '.$hook,in_array('t2x_bridge_quote_clear_order',$GLOBALS['qa']['actions'][$hook] ?? array(),true));
 if(function_exists('t2x_bridge_quote_clear_order')) { t2x_bridge_quote_clear_order(9191); }
 check('R9 success clears '.$hook,WC()->session->get('t2x_quote')===null && WC()->session->get('t2x_quote_aborted_order')===null);
}
WC()->session->set('t2x_quote',null); WC()->session->set('t2x_quote_aborted_order',9191);
t2x_bridge_quote_clear_order(9191);
check('PR890 full price success clears owning marker',WC()->session->get('t2x_quote_aborted_order')===null);
check('F1 subtotal tax unrounded net works',t2x_bridge_quote_line_adjustment(8.3333333333333,1,8.0,800,1.0)===array(0.33));
check('F1 subtotal precision cannot lift floor',t2x_bridge_quote_line_adjustment(8.3333333333333,1,8.0,801,1.0)===null);
check('R9 repeating issuance floor',t2x_bridge_floor_ok(98.50/1.2,8208,1));
check('R9 repeating issuance floor rejects higher',!t2x_bridge_floor_ok(98.50/1.2,8209,1));
check('G10 B045 B046 price filters never added', !isset($GLOBALS['qa']['filters']['woocommerce_product_get_price']) && !isset($GLOBALS['qa']['filters']['woocommerce_product_variation_get_price']));
// PR890: independent same-price replacements on a failed, resumed order.
$replacement_qa=$GLOBALS['qa']; $replacement_db=clone $GLOBALS['wpdb'];
foreach(array('classic','issuer_failure','stale_payload','stale_done','reload_done','reload_mismatch','reload_replacement') as $case) {
 $GLOBALS['qa']=$replacement_qa; $GLOBALS['wpdb']=clone $replacement_db;
 $GLOBALS['qa']['wc']=new QA_WC(); WC()->cart=new QA_Cart();
 WC()->cart->lines=array(array('product_id'=>11,'quantity'=>2,'line_subtotal'=>200));
 $GLOBALS['qa']['products'][11]=new QA_Product(11,'publish','100.00',true);
 $GLOBALS['qa']['negotiate_enabled']=true; $GLOBALS['qa']['vat_exempt']=false; $GLOBALS['qa']['tax_enabled']=true;
 $GLOBALS['qa']['fee_tax_rate']=0.2; $GLOBALS['qa']['accept_fail']=false; $GLOBALS['qa']['accepted_count']=0;
 $old=$qkeep; $old['claims']['jti']='pr890-old-'.$case;
 $new=$qkeep; $new['claims']['jti']='pr890-new-'.$case; $new['claims']['qid']='replacement-'.$case;
 WC()->session->data=array('t2x_quote'=>$old,'t2x_quote_sid'=>$old['claims']['sid'],'chosen_payment_method'=>'bacs','order_awaiting_payment'=>9789);
 $resumed=new QA_Order(array('id'=>9789,'status'=>'failed','customer'=>42,'fees'=>array(new QA_Quote_Fee('Negotiated price'))));
 $GLOBALS['qa']['orders'][9789]=$resumed;
 t2x_bridge_quote_reserve_order($resumed,array()); t2x_bridge_quote_order(9789,array(),$resumed);
 check('PR890 replacement premise recorded '.$case,$resumed->get_meta('_t2x_quote_accept_done')===$old['claims']['jti']);
 WC()->session->set('t2x_quote',$new); $resumed->remove_order_items();
 $resumed->f['lines']=array(new QA_Quote_Line()); $resumed->f['fees']=array(new QA_Quote_Fee('Negotiated price'));
 $GLOBALS['qa']['orders'][9789]=$resumed;
 t2x_bridge_quote_reserve_order($resumed,array());
 check('PR890 replacement owns reservation '.$case,$resumed->get_meta('_t2x_quote_claim')===$new['claims']['jti']);
 check('PR890 replacement clears old completion and retry '.$case,!$resumed->get_meta('_t2x_quote_accept_done') && !$resumed->get_meta('_t2x_quote_accept_retry'));
 $GLOBALS['qa']['accepted_count']=0;
 if($case==='stale_payload') {
  $resumed->update_meta_data('_t2x_quote_accept_payload',$old['claims']);
  t2x_bridge_quote_record_acceptance($resumed);
  check('PR890 stale payload cannot record',$GLOBALS['qa']['accepted_count']===0);
  $resumed->update_meta_data('_t2x_quote_accept_payload',$new['claims']);
 }
 if($case==='reload_replacement' || $case==='reload_mismatch') {
  $GLOBALS['qa']['reload_meta']=static function($order) use($old,$case) {
   $order->update_meta_data('_t2x_quote_claim',$old['claims']['jti']);
   if($case==='reload_mismatch') { return; }
   $order->update_meta_data('_t2x_quote_accept_payload',$old['claims']);
   $order->update_meta_data('_t2x_quote_accept_done',$old['claims']['jti']);
  };
  t2x_bridge_quote_record_acceptance($resumed);
  check('PR890 reload rejects superseded payload '.$case,$GLOBALS['qa']['accepted_count']===0);
  continue;
 }
 if($case==='stale_done') { $resumed->update_meta_data('_t2x_quote_accept_done',$old['claims']['jti']); }
 if($case==='reload_done') {
  $GLOBALS['qa']['reload_meta']=static function($order) use($old) { $order->update_meta_data('_t2x_quote_accept_done',$old['claims']['jti']); };
 }
 $GLOBALS['qa']['accept_fail']=$case==='issuer_failure';
 t2x_bridge_quote_order(9789,array(),$resumed);
 if($case==='issuer_failure') {
  check('PR890 replacement issuer failure owns retry',$resumed->get_meta('_t2x_quote_accept_retry')===$new['claims']['jti'] && !$resumed->get_meta('_t2x_quote_accept_done'));
  $GLOBALS['qa']['accept_fail']=false;
 }
 t2x_bridge_quote_retry_acceptance(9789); t2x_bridge_quote_record_acceptance($resumed);
 check('PR890 replacement records once '.$case,$resumed->get_meta('_t2x_quote_accept_done')===$new['claims']['jti'] && $resumed->get_meta('_t2x_quote_jti')===$new['claims']['jti'] && $resumed->get_meta('_t2x_quote_id')===$new['claims']['qid'] && $GLOBALS['qa']['accepted_count']===($case==='issuer_failure' ? 2 : 1));
}
$GLOBALS['qa']=$replacement_qa; $GLOBALS['wpdb']=$replacement_db;
@unlink( $dir . 'index.json' );
@rmdir( $dir );
echo json_encode( array( 'passed' => $passed, 'network' => 'none', 'database' => 'none' ) ), "\n";
