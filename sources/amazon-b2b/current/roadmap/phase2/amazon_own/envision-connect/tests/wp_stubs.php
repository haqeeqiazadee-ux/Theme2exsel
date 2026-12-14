<?php
if ( ! defined( 'DAY_IN_SECONDS' ) ) {
	define( 'DAY_IN_SECONDS', 86400 );
}
/**
 * Minimal WordPress stand-ins for the enquiry-record harness (no WordPress install, no database, no network).
 * Only what envision-enquiries.php and envision-enquiry-record.php call is modelled; mail is captured, redirects throw.
 */

define( 'ABSPATH', __DIR__ . '/fake-abspath/' );
define( 'MINUTE_IN_SECONDS', 60 );
define( 'HOUR_IN_SECONDS', 3600 );
define( 'ARRAY_A', 'ARRAY_A' );

$GLOBALS['stub'] = array(
	'hooks'     => array(),
	'options'   => array( 'envision_enquiry_pages_seeded' => '1' ),
	'transient' => array(),
	'meta'      => array(),
	'posts'     => array(),
	'user'      => 0,
	'caps'      => array(),
	'mail'      => array(),
	'mail_ok'   => true,
	'routes'    => array(),
	'cron'      => array(),
	'dbdelta'   => array(),
	'home'      => 'https://envision-connect.com',
	'theme'     => 'theme2exsel',
);

class StubRedirect extends Exception {}

class WP_Post {
	public $ID;
	public $post_type;
	public $post_status;
	public $post_title;
	public function __construct( array $a ) {
		foreach ( $a as $k => $v ) {
			$this->$k = $v;
		}
	}
}

class WP_Error {
	public $code;
	public $message;
	public $data;
	public function __construct( $code = '', $message = '', $data = '' ) {
		$this->code = $code;
		$this->message = $message;
		$this->data = $data;
	}
	public function get_error_data() {
		return $this->data;
	}
}

class WP_REST_Response {
	public $data;
	public $status = 200;
	public function __construct( $data = null, $status = 200 ) {
		$this->data = $data;
		$this->status = $status;
	}
	public function get_data() {
		return $this->data;
	}
}

class StubRequest {
	private $params;
	public function __construct( array $params ) {
		$this->params = $params;
	}
	public function get_param( $key ) {
		return $this->params[ $key ] ?? null;
	}
}

/** In-memory stand-in for $wpdb: prepare() returns a token; query/get_var/get_results read the template and its args. */
class FakeWpdb {
	public $prefix = 'wp_';
	public $options = 'wp_options';
	public $option_guard = array();
	public $rows = array();
	public $next_id = 1;
	public $fail = false;
	public $table_exists = true;
	public $has_click_col = true;
	public $sizes = array();
	private $suppress = false;
	private $prepared = array();

	public function get_charset_collate() {
		return 'DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_520_ci';
	}
	public function suppress_errors( $suppress = true ) {
		$old = $this->suppress;
		$this->suppress = (bool) $suppress;
		return $old;
	}
	public function prepare( $sql, ...$args ) {
		if ( 1 === count( $args ) && is_array( $args[0] ) ) {
			$args = $args[0];
		}
		if ( preg_match_all( '/%[sdf]/', $sql ) !== count( $args ) ) {
			throw new RuntimeException( 'placeholder/argument count mismatch' );
		}
		$key = '__PREPARED_' . count( $this->prepared ) . '__';
		$this->prepared[ $key ] = array( $sql, array_values( $args ) );
		return $key;
	}
	private function take( $key ) {
		if ( ! isset( $this->prepared[ $key ] ) ) {
			throw new RuntimeException( 'unprepared SQL reached the database' );
		}
		return $this->prepared[ $key ];
	}
	public function get_var( $key ) {
		list( $sql, $args ) = $this->take( $key );
		if ( 0 === strpos( $sql, 'SHOW TABLES LIKE' ) ) {
			return $this->table_exists ? $args[0] : null;
		}
		if ( 0 === strpos( $sql, 'SHOW COLUMNS FROM' ) ) {
			return $this->has_click_col ? $args[0] : null;
		}
		if ( 0 === strpos( $sql, 'SELECT option_value FROM wp_options' ) ) {
			return $this->option_guard[ $args[0] ] ?? null;
		}
		throw new RuntimeException( 'unexpected get_var' );
	}
	public function esc_like( $text ) {
		return addcslashes( $text, '_%\\' );
	}
	public function get_col( $key ) {
		list( $sql, $args ) = $this->take( $key );
		if ( 0 === strpos( $sql, 'SELECT option_name FROM wp_options WHERE option_name LIKE' ) ) {
			$prefix = rtrim( str_replace( '\\', '', $args[0] ), '%' );
			return array_values( array_filter( array_keys( $this->option_guard ), function ( $n ) use ( $prefix ) {
				return 0 === strpos( $n, $prefix );
			} ) );
		}
		throw new RuntimeException( 'unexpected get_col' );
	}
	public function query( $key ) {
		list( $sql, $args ) = $this->take( $key );
		if ( $this->fail && false === strpos( $sql, 'wp_options' ) ) {
			return false;   // the enquiries table is failing; the core options table still works
		}
		if ( 0 === strpos( $sql, 'DELETE FROM wp_options WHERE option_name' ) ) {
			$had = isset( $this->option_guard[ $args[0] ] );
			unset( $this->option_guard[ $args[0] ] );
			return $had ? 1 : 0;
		}
		if ( 0 === strpos( $sql, 'UPDATE wp_options SET option_value' ) ) {
			if ( ! isset( $this->option_guard[ $args[1] ] ) ) {
				return 0;
			}
			$this->option_guard[ $args[1] ] = $args[0];
			return 1;
		}
		if ( preg_match( '/^INSERT IGNORE INTO wp_options \(option_name, option_value, autoload\) VALUES \(%s, %s, \'no\'\)$/', $sql ) ) {
			if ( isset( $this->option_guard[ $args[0] ] ) ) {
				return 0;
			}
			$this->option_guard[ $args[0] ] = $args[1];
			return 1;
		}
		if ( preg_match( '/^INSERT IGNORE INTO wp_envision_enquiries \((.+?)\) VALUES \((.+)\)$/s', $sql, $m ) ) {
			$cols  = explode( ', ', $m[1] );
			$slots = explode( ', ', $m[2] );
			$row   = array();
			foreach ( $cols as $i => $col ) {
				$slot = $slots[ $i ];
				$row[ $col ] = 'NULL' === $slot ? null : ( '%d' === $slot ? (int) array_shift( $args ) : (string) array_shift( $args ) );
			}
			foreach ( $this->rows as $existing ) {
				if ( $existing['enquiry_id'] === $row['enquiry_id'] ) {
					return 0;   // the unique key: INSERT IGNORE keeps the first row
				}
			}
			foreach ( $this->sizes as $col => $max ) {
				if ( isset( $row[ $col ] ) && is_string( $row[ $col ] ) && mb_strlen( $row[ $col ] ) > $max ) {
					throw new RuntimeException( "value too long for {$col}" );
				}
			}
			$row = array( 'id' => (string) $this->next_id ) + array_map( function ( $v ) {
				return null === $v ? null : (string) $v;   // MySQL hands every value back as a string
			}, $row );
			$this->rows[ $this->next_id++ ] = $row;
			return 1;
		}
		if ( preg_match( '/^UPDATE wp_envision_enquiries SET mail_sent = (2|1) WHERE enquiry_id = %s AND mail_sent = (1|2)$/', $sql, $mm ) ) {
			$n = 0;   // R25: the confirmation claim (1 -> 2) and its release (2 -> 1) are conditional on the current value
			foreach ( $this->rows as $id => $row ) {
				if ( $row['enquiry_id'] === $args[0] && (string) $row['mail_sent'] === $mm[2] ) {
					$this->rows[ $id ]['mail_sent'] = $mm[1];
					$n++;
				}
			}
			return $n;
		}
		if ( preg_match( '/^UPDATE wp_envision_enquiries SET mail_sent = 1 WHERE enquiry_id = %s$/', $sql ) ) {
			$n = 0;
			foreach ( $this->rows as $id => $row ) {
				if ( $row['enquiry_id'] === $args[0] ) {
					$this->rows[ $id ]['mail_sent'] = '1';
					$n++;
				}
			}
			return $n;
		}
		if ( preg_match( '/^DELETE FROM wp_envision_enquiries WHERE created_gmt < %s$/', $sql ) ) {
			$n = 0;
			foreach ( $this->rows as $id => $row ) {
				if ( $row['created_gmt'] < $args[0] ) {
					unset( $this->rows[ $id ] );
					$n++;
				}
			}
			return $n;
		}
		throw new RuntimeException( 'unexpected query: ' . $sql );
	}
	public function get_results( $key, $output ) {
		list( $sql, $args ) = $this->take( $key );
		if ( ! preg_match( '/^SELECT \* FROM wp_envision_enquiries WHERE id > %d ORDER BY id ASC LIMIT %d$/', $sql ) || ARRAY_A !== $output ) {
			throw new RuntimeException( 'unexpected select' );
		}
		$out = array();
		foreach ( $this->rows as $id => $row ) {
			if ( $id > $args[0] ) {
				$out[] = $row;
			}
		}
		ksort( $out );
		return array_slice( $out, 0, $args[1] );
	}
}
$GLOBALS['wpdb'] = new FakeWpdb();

/* hooks */
function add_action( $hook, $cb, $prio = 10, $n = 1 ) {
	$GLOBALS['stub']['hooks'][ $hook ][ $prio ][] = $cb;
	return true;
}
function add_filter( $hook, $cb, $prio = 10, $n = 1 ) {
	return add_action( $hook, $cb, $prio, $n );
}
function remove_action( $hook, $cb, $prio = 10 ) {
	foreach ( $GLOBALS['stub']['hooks'][ $hook ][ $prio ] ?? array() as $i => $existing ) {
		if ( $existing === $cb ) {
			unset( $GLOBALS['stub']['hooks'][ $hook ][ $prio ][ $i ] );
		}
	}
	return true;
}
function has_action( $hook, $cb = false ) {
	return false;
}
function do_action( $hook, ...$args ) {
	$GLOBALS['stub']['fired'][] = array( $hook, $args );
	$all = $GLOBALS['stub']['hooks'][ $hook ] ?? array();
	ksort( $all );
	foreach ( $all as $cbs ) {
		foreach ( $cbs as $cb ) {
			call_user_func_array( $cb, $args );
		}
	}
}
function apply_filters( $hook, $value, ...$args ) {
	$all = $GLOBALS['stub']['hooks'][ $hook ] ?? array();
	ksort( $all );
	foreach ( $all as $cbs ) {
		foreach ( $cbs as $cb ) {
			$value = call_user_func_array( $cb, array_merge( array( $value ), $args ) );
		}
	}
	return $value;
}

/* site */
function home_url( $path = '' ) {
	return $GLOBALS['stub']['home'] . $path;
}
function admin_url( $path = '' ) {
	return home_url( '/wp-admin/' . $path );
}
function content_url( $path = '' ) {
	return home_url( '/wp-content' . $path );
}
function get_stylesheet() {
	return $GLOBALS['stub']['theme'];
}
function wp_parse_url( $url, $component = -1 ) {
	return -1 === $component ? parse_url( $url ) : parse_url( $url, $component );
}
function get_option( $key, $default = false ) {
	return $GLOBALS['stub']['options'][ $key ] ?? $default;
}
function update_option( $key, $value, $autoload = null ) {
	$GLOBALS['stub']['options'][ $key ] = $value;
	return true;
}
function get_transient( $key ) {
	return $GLOBALS['stub']['transient'][ $key ] ?? false;
}
function set_transient( $key, $value, $ttl = 0 ) {
	$GLOBALS['stub']['transient'][ $key ] = $value;
	return true;
}
function delete_transient( $key ) {
	unset( $GLOBALS['stub']['transient'][ $key ] );
	return true;
}

/* users */
function is_user_logged_in() {
	return $GLOBALS['stub']['user'] > 0;
}
function get_current_user_id() {
	return $GLOBALS['stub']['user'];
}
function current_user_can( $cap ) {
	return in_array( $cap, $GLOBALS['stub']['caps'], true );
}
function wp_verify_nonce( $nonce, $action ) {
	return 'good-nonce' === $nonce && 'envision_enquiry' === $action ? 1 : false;
}

/* posts */
function get_post( $id ) {
	return $GLOBALS['stub']['posts'][ $id ] ?? null;
}
function get_post_status( $id ) {
	return isset( $GLOBALS['stub']['posts'][ $id ] ) ? $GLOBALS['stub']['posts'][ $id ]->post_status : false;
}
function get_the_title( $id ) {
	return isset( $GLOBALS['stub']['posts'][ $id ] ) ? $GLOBALS['stub']['posts'][ $id ]->post_title : '';
}
function get_post_meta( $id, $key, $single = false ) {
	return $GLOBALS['stub']['meta'][ $id ][ $key ] ?? '';
}
function get_permalink( $id ) {
	return home_url( '/product/item-' . (int) $id . '/' );
}

/* formatting */
function wp_unslash( $v ) {
	return is_array( $v ) ? array_map( 'wp_unslash', $v ) : stripslashes( (string) $v );
}
function absint( $v ) {
	return abs( (int) $v );
}
function sanitize_text_field( $s ) {
	$s = strip_tags( (string) $s );
	$s = preg_replace( '/[\r\n\t ]+/', ' ', $s );
	return trim( $s );
}
function sanitize_textarea_field( $s ) {
	return trim( strip_tags( (string) $s ) );
}
function sanitize_email( $s ) {
	return preg_replace( '/[^A-Za-z0-9.@_+\-]/', '', (string) $s );
}
function is_email( $s ) {
	return false !== filter_var( $s, FILTER_VALIDATE_EMAIL );
}
function wp_check_invalid_utf8( $s, $strip = false ) {
	return mb_check_encoding( $s, 'UTF-8' ) ? $s : '';
}
function wp_strip_all_tags( $s ) {
	return trim( strip_tags( (string) $s ) );
}
function esc_url_raw( $url ) {
	$url = trim( (string) $url );
	return preg_match( '#^https?://#i', $url ) ? str_replace( array( '"', "'", '<', '>', ' ' ), '', $url ) : '';
}
function esc_attr( $s ) {
	return htmlspecialchars( (string) $s, ENT_QUOTES );
}
function add_query_arg( $args, $url, $url3 = null ) {
	if ( ! is_array( $args ) ) {   // add_query_arg( key, value, url )
		$args = array( $args => $url );
		$url = $url3;
	}
	$parts = explode( '?', $url, 2 );
	$query = array();
	if ( isset( $parts[1] ) ) {
		parse_str( $parts[1], $query );
	}
	$query = array_merge( $query, $args );
	return $parts[0] . ( $query ? '?' . http_build_query( $query ) : '' );
}
function wp_json_encode( $v ) {
	return json_encode( $v );
}

/* flow */
function wp_safe_redirect( $location ) {
	throw new StubRedirect( (string) $location );
}
function wp_mail( $to, $subject, $message, $headers = array() ) {
	global $phpmailer;   // like WordPress: ONE mailer object reused across wp_mail() calls (the stub does not reset AltBody, so a leak shows)
	if ( ! is_object( $phpmailer ) ) {
		$phpmailer = new stdClass();
	}
	$mailer = $phpmailer;
	do_action( 'phpmailer_init', $mailer );
	$altbody = $mailer->AltBody ?? null;
	$GLOBALS['stub']['mail'][] = compact( 'to', 'subject', 'message', 'headers', 'altbody' );
	return $GLOBALS['stub']['mail_ok'];
}
function dbDelta( $sql ) {
	$GLOBALS['stub']['dbdelta'][] = $sql;
	return array();
}
function wp_next_scheduled( $hook ) {
	return $GLOBALS['stub']['cron'][ $hook ] ?? false;
}
function wp_schedule_event( $ts, $recurrence, $hook ) {
	$GLOBALS['stub']['cron'][ $hook ] = array( $ts, $recurrence );
	return true;
}

/* REST */
function register_rest_route( $ns, $route, $args ) {
	$GLOBALS['stub']['routes'][ '/' . $ns . $route ] = $args;
	return true;
}
function rest_authorization_required_code() {
	return is_user_logged_in() ? 403 : 401;
}
function rest_ensure_response( $data ) {
	return $data instanceof WP_REST_Response ? $data : new WP_REST_Response( $data );
}
