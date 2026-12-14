<?php
/**
 * Offline tests for the shop enquiry table installer (envc-enquiry-record.php): the schema version is recorded only
 * after dbDelta left a table with every required column and key. Run: php qa/envisionconnect-shop/test_enquiry_schema.php
 */
declare(strict_types=1);
$tmp = sys_get_temp_dir() . '/envc_schema_' . getmypid() . '/';
mkdir( $tmp . 'wp-admin/includes', 0777, true );
file_put_contents( $tmp . 'wp-admin/includes/upgrade.php', "<?php\n" );
define( 'ABSPATH', $tmp );
define( 'HOUR_IN_SECONDS', 3600 );
define( 'ARRAY_A', 'ARRAY_A' );
$GLOBALS['options'] = array(); $GLOBALS['transients'] = array(); $GLOBALS['dbdelta'] = 0;
function add_action( ...$a ) {}
function home_url() { return 'https://envisionconnect.shop'; }
function wp_parse_url( $u, $c = -1 ) { return parse_url( $u, $c ); }
function get_option( $k, $d = false ) { return $GLOBALS['options'][ $k ] ?? $d; }
function update_option( $k, $v, $a = null ) { $GLOBALS['options'][ $k ] = $v; return true; }
function get_transient( $k ) { return $GLOBALS['transients'][ $k ] ?? false; }
function set_transient( $k, $v, $t ) { $GLOBALS['transients'][ $k ] = $v; return true; }
function dbDelta( $sql ) { $GLOBALS['dbdelta']++; }
ini_set( 'error_log', $tmp . 'err.log' ); ini_set( 'log_errors', '1' );
function errlog_lines() { $f = ABSPATH . 'err.log'; return is_file( $f ) ? array_values( array_filter( explode( "
", (string) file_get_contents( $f ) ) ) ) : array(); }
class Fake_WPDB {
	public $prefix = 'ec_'; public $table_exists = true; public $cols = null; public $keys = null;
	function prepare( $sql, ...$a ) { return $sql; }
	function get_charset_collate() { return 'DEFAULT CHARSET=utf8mb4'; }
	function get_var( $sql ) { return $this->table_exists ? 'ec_envc_enquiries' : null; }
	function get_col( $sql, $i = 0 ) { return $this->cols; }
	function get_results( $sql, $mode = null ) { return $this->keys ?? good_keys(); }
}
function key_row( $name, $col, $unique, $seq = 1 ) { return array( 'Key_name' => $name, 'Column_name' => $col, 'Non_unique' => $unique ? 0 : 1, 'Seq_in_index' => $seq ); }
function good_keys() { return array( key_row( 'PRIMARY', 'id', true ), key_row( 'enquiry_id', 'enquiry_id', true ), key_row( 'created_gmt', 'created_gmt', false ) ); }
$GLOBALS['wpdb'] = new Fake_WPDB();
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
require dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-enquiry-record.php';
$all = array_merge( array( 'id' ), array_keys( envc_enquiry_record_columns() ) );
function run_install( $cols, $keys = null, $exists = true ) {
	global $wpdb; $GLOBALS['options'] = array(); $GLOBALS['transients'] = array(); $GLOBALS['dbdelta'] = 0; @unlink( ABSPATH . 'err.log' );
	$wpdb->cols = $cols; $wpdb->table_exists = $exists; $wpdb->keys = $keys;
	envc_enquiries_maybe_install();
}

check( 'schema constant bumped so version-1 shops re-verify', 2 === ENVC_ENQUIRIES_SCHEMA );
run_install( $all );
check( 'complete table: version recorded', 2 === ( $GLOBALS['options']['envc_enquiries_schema'] ?? 0 ) && 1 === $GLOBALS['dbdelta'] && array() === errlog_lines() );
run_install( array_values( array_diff( $all, array( 'click_ids' ) ) ) );
check( 'missing click_ids: NOT marked done, retry throttle set, named in the log', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) && ! empty( $GLOBALS['transients']['envc_enquiries_install_retry'] ) && false !== strpos( ( errlog_lines()[0] ?? '' ), 'click_ids' ) );
check( 'missing column: installed() stays false (no silent failed inserts)', false === envc_enquiries_installed() );
run_install( $all, array( key_row( 'PRIMARY', 'id', true ), key_row( 'created_gmt', 'created_gmt', false ) ) );
check( 'missing unique key enquiry_id: NOT marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) && false !== strpos( ( errlog_lines()[0] ?? '' ), 'key:enquiry_id' ) );
run_install( $all, array( key_row( 'PRIMARY', 'id', true ), key_row( 'enquiry_id', 'enquiry_id', true ) ) );
check( 'missing created_gmt key: NOT marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) );
run_install( array(), null, true );
check( 'unreadable structure: NOT marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) && false !== strpos( ( errlog_lines()[0] ?? '' ), 'unreadable' ) );
run_install( $all, null, false );
check( 'no table: NOT marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) && ! empty( $GLOBALS['transients']['envc_enquiries_install_retry'] ) );
run_install( $all, array( key_row( 'PRIMARY', 'id', true ), key_row( 'enquiry_id', 'enquiry_id', false ), key_row( 'created_gmt', 'created_gmt', false ) ) );
check( 'enquiry_id key present but NOT unique: not marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) && false !== strpos( ( errlog_lines()[0] ?? '' ), 'key:enquiry_id:wrong' ) );
run_install( $all, array( key_row( 'PRIMARY', 'id', true ), key_row( 'enquiry_id', 'email', true ), key_row( 'created_gmt', 'created_gmt', false ) ) );
check( 'enquiry_id key on the wrong column: not marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) );
run_install( $all, array( key_row( 'PRIMARY', 'id', true ), key_row( 'enquiry_id', 'enquiry_id', true ), key_row( 'created_gmt', 'created_gmt', false, 1 ), key_row( 'created_gmt', 'email', false, 2 ) ) );
check( 'created_gmt key covering two columns: not marked done', ! isset( $GLOBALS['options']['envc_enquiries_schema'] ) );
// version-1 shop whose verification fails stays NOT installed (no inserts into a broken table)
$GLOBALS['options'] = array( 'envc_enquiries_schema' => 1 ); $GLOBALS['transients'] = array(); $wpdb->cols = array_values( array_diff( $all, array( 'click_ids' ) ) ); $wpdb->keys = null; $wpdb->table_exists = true;
check( 'version-1 option alone no longer counts as installed', false === envc_enquiries_installed() );
envc_enquiries_maybe_install();
check( 'version-1 shop with a broken table stays not installed after the install pass', false === envc_enquiries_installed() && 1 === $GLOBALS['options']['envc_enquiries_schema'] );
$GLOBALS['options'] = array(); 
// a shop already on version 1 re-runs the check once
$GLOBALS['options'] = array( 'envc_enquiries_schema' => 1 ); $GLOBALS['transients'] = array(); $GLOBALS['dbdelta'] = 0; $wpdb->cols = $all; $wpdb->table_exists = true; $wpdb->keys = null;
envc_enquiries_maybe_install();
check( 'version-1 shop re-verifies once and moves to 2', 1 === $GLOBALS['dbdelta'] && 2 === $GLOBALS['options']['envc_enquiries_schema'] );
envc_enquiries_maybe_install();
check( 'version-2 shop: no further dbDelta', 1 === $GLOBALS['dbdelta'] );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
