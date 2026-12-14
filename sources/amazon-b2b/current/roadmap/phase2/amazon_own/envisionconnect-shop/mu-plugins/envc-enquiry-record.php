<?php
/**
 * Plugin Name: Envision Connect shop - trade enquiry record
 * Description: Every trade enquiry sent from the shop's /trade-enquiry/ form is kept on the store under the ENQ id the
 *              visitor sees, and the CRM's crm-sync step can read the rows through the WooCommerce REST API with the same
 *              code it uses for the main Envision store. Ported from envision-connect/mu-plugins/envision-enquiry-record.php.
 *
 * - Table {prefix}envc_enquiries (the table name is in envc_enquiries_facts()), created with dbDelta once per schema version
 *   (option envc_enquiries_schema), on init and only on the shop's host (live or the /stg-envc/ staging copy).
 * - envc_enquiry_process() calls envc_enquiry_record_save() after nonce, honeypot, validation and rate limit pass, BEFORE the
 *   mail, so a failed mail never loses a lead; envc_enquiry_record_mail_sent() marks the row afterwards.
 * - Attribution (utm_*, gclid, gbraid, wbraid, fbclid, msclkid) comes only from the form's attr_<name> fields, filled by
 *   envc-enquiries.js from the visitor's own URL, else from the query of a same-site Referer. No cookie, no storage, no
 *   third-party request.
 * - GET /wp-json/wc/envision/v1/enquiries?after_id=&limit= for manage_woocommerce only (the same path as the main Envision store,
 *   so crm-sync reads both stores with one client); each item and the response carry channel 'shop'.
 * - A daily cron deletes rows older than the retention window (24 months, filter envc_enquiries_retention_months).
 */

defined( 'ABSPATH' ) || exit;

const ENVC_ENQUIRIES_SCHEMA = 2;   // 2: the install is verified (columns + keys) before it is marked done; version 1 shops re-check once.
const ENVC_ENQUIRIES_CRON   = 'envc_enquiries_retention';

/** The facts live in envc-enquiries.php; this copy keeps the record working if that file is missing. */
function envc_enquiry_record_facts(): array {
	if ( function_exists( 'envc_enquiries_facts' ) ) {
		return envc_enquiries_facts();
	}
	return array( 'host' => 'envisionconnect.shop', 'channel' => 'shop', 'table' => 'envc_enquiries', 'retention_months' => 24 );
}

function envc_enquiries_table(): string {
	global $wpdb;
	return $wpdb->prefix . envc_enquiry_record_facts()['table'];
}

/** The shop's host only (live or staging). */
function envc_enquiries_record_on_host(): bool {
	$host = wp_parse_url( home_url(), PHP_URL_HOST );
	return is_string( $host ) && strtolower( $host ) === envc_enquiry_record_facts()['host'];
}

/** The table can take enquiries. */
function envc_enquiries_installed(): bool {
	return (int) get_option( 'envc_enquiries_schema' ) >= ENVC_ENQUIRIES_SCHEMA;   // a version-1 shop is not installed until the verified install has run (same request, init 21).
}

/** Column => wpdb placeholder, in table order (id is the auto-increment key and is never written). */
function envc_enquiry_record_columns(): array {
	return array(
		'enquiry_id' => '%s', 'created_gmt' => '%s', 'intent' => '%s', 'email' => '%s', 'buyer_name' => '%s', 'company' => '%s',
		'phone' => '%s', 'country' => '%s', 'postcode' => '%s', 'urgency' => '%s', 'parts' => '%s', 'message' => '%s',
		'product_id' => '%d', 'sku' => '%s', 'quantity' => '%d', 'universal_id' => '%s', 'gtin14' => '%s',
		'source_url' => '%s', 'referrer_url' => '%s', 'utm_source' => '%s', 'utm_medium' => '%s', 'utm_campaign' => '%s',
		'utm_term' => '%s', 'utm_content' => '%s', 'gclid' => '%s', 'gbraid' => '%s', 'wbraid' => '%s', 'guest' => '%d',
		'account_id' => '%d', 'mail_sent' => '%d', 'click_ids' => '%s',
	);
}

add_action( 'init', 'envc_enquiries_maybe_install', 21 );
function envc_enquiries_maybe_install() {
	if ( (int) get_option( 'envc_enquiries_schema' ) >= ENVC_ENQUIRIES_SCHEMA || ! envc_enquiries_record_on_host() || get_transient( 'envc_enquiries_install_retry' ) ) {
		return;
	}
	global $wpdb;
	$table = envc_enquiries_table();
	require_once ABSPATH . 'wp-admin/includes/upgrade.php';
	// dbDelta format: one column per line, two spaces after PRIMARY KEY, KEY not INDEX.
	dbDelta( "CREATE TABLE {$table} (
  id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  enquiry_id varchar(20) NOT NULL,
  created_gmt datetime NOT NULL,
  intent varchar(10) NOT NULL DEFAULT '',
  email varchar(254) NOT NULL DEFAULT '',
  buyer_name varchar(100) NOT NULL DEFAULT '',
  company varchar(150) NOT NULL DEFAULT '',
  phone varchar(40) NOT NULL DEFAULT '',
  country varchar(10) NOT NULL DEFAULT '',
  postcode varchar(12) NOT NULL DEFAULT '',
  urgency varchar(10) NOT NULL DEFAULT '',
  parts text NULL,
  message text NULL,
  product_id bigint(20) unsigned NULL,
  sku varchar(100) NOT NULL DEFAULT '',
  quantity int(11) NULL,
  universal_id varchar(100) NOT NULL DEFAULT '',
  gtin14 varchar(14) NOT NULL DEFAULT '',
  source_url varchar(500) NOT NULL DEFAULT '',
  referrer_url varchar(500) NOT NULL DEFAULT '',
  utm_source varchar(100) NOT NULL DEFAULT '',
  utm_medium varchar(100) NOT NULL DEFAULT '',
  utm_campaign varchar(100) NOT NULL DEFAULT '',
  utm_term varchar(100) NOT NULL DEFAULT '',
  utm_content varchar(100) NOT NULL DEFAULT '',
  gclid varchar(255) NOT NULL DEFAULT '',
  gbraid varchar(255) NOT NULL DEFAULT '',
  wbraid varchar(255) NOT NULL DEFAULT '',
  guest tinyint(1) NOT NULL DEFAULT 1,
  account_id bigint(20) unsigned NULL,
  mail_sent tinyint(1) NOT NULL DEFAULT 0,
  click_ids longtext NULL,
  PRIMARY KEY  (id),
  UNIQUE KEY enquiry_id (enquiry_id),
  KEY created_gmt (created_gmt)
) " . $wpdb->get_charset_collate() . ';' );
	$missing = $table === $wpdb->get_var( $wpdb->prepare( 'SHOW TABLES LIKE %s', $table ) ) ? envc_enquiries_schema_missing( $table ) : array( 'table' );
	if ( array() === $missing ) {
		update_option( 'envc_enquiries_schema', ENVC_ENQUIRIES_SCHEMA, false );
	} else {
		set_transient( 'envc_enquiries_install_retry', 1, HOUR_IN_SECONDS );   // dbDelta on every request would be heavy.
		error_log( 'envc-enquiry-record: table incomplete, missing: ' . implode( ',', $missing ) ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
}

/**
 * What the table is still missing after dbDelta: required columns (id + every column the saver writes) and the three keys (unique where required, on the right column).
 * An empty array means the table is complete; the schema version is only recorded then.
 *
 * @return string[] e.g. ['click_ids', 'key:enquiry_id'], or ['unreadable'] when the structure cannot be read.
 */
function envc_enquiries_schema_missing( string $table ): array {
	global $wpdb;
	$columns = $wpdb->get_col( "SHOW COLUMNS FROM `{$table}`", 0 ); // phpcs:ignore WordPress.DB.PreparedSQL.InterpolatedNotPrepared -- the table name is the site prefix plus a fixed name.
	$index   = $wpdb->get_results( "SHOW INDEX FROM `{$table}`", ARRAY_A ); // phpcs:ignore WordPress.DB.PreparedSQL.InterpolatedNotPrepared
	if ( ! is_array( $columns ) || ! is_array( $index ) || array() === $columns ) {
		return array( 'unreadable' );
	}
	$missing = array_values( array_diff( array_merge( array( 'id' ), array_keys( envc_enquiry_record_columns() ) ), $columns ) );
	// Each key by name: whether it is unique, and its columns in order (a key of the right name on the wrong column is not the key).
	$keys = array();
	foreach ( $index as $row ) {
		if ( ! is_array( $row ) || ! isset( $row['Key_name'], $row['Column_name'] ) ) {
			continue;
		}
		$keys[ (string) $row['Key_name'] ]['unique']                         = 0 === (int) ( $row['Non_unique'] ?? 1 );
		$keys[ (string) $row['Key_name'] ]['cols'][ (int) ( $row['Seq_in_index'] ?? 1 ) ] = (string) $row['Column_name'];
	}
	foreach ( array( 'PRIMARY' => array( true, 'id' ), 'enquiry_id' => array( true, 'enquiry_id' ), 'created_gmt' => array( false, 'created_gmt' ) ) as $name => $want ) {
		$have = $keys[ $name ] ?? null;
		if ( null === $have ) {
			$missing[] = 'key:' . $name;
			continue;
		}
		ksort( $have['cols'] );
		if ( array( $want[1] ) !== array_values( $have['cols'] ) || ( $want[0] && ! $have['unique'] ) ) {
			$missing[] = 'key:' . $name . ':wrong';
		}
	}
	return $missing;
}

/** The attribution keys the CRM reads, with their column lengths. */
function envc_enquiry_attr_keys(): array {
	return array(
		'utm_source' => 100, 'utm_medium' => 100, 'utm_campaign' => 100, 'utm_term' => 100, 'utm_content' => 100,
		'gclid' => 255, 'gbraid' => 255, 'wbraid' => 255, 'fbclid' => 255, 'msclkid' => 255,
	);
}

/** One attribution value: scalars only, characters [A-Za-z0-9._~:+%-], cut to $max with no broken %XX left at the end. */
function envc_enquiry_attr_clean( $raw, int $max ): string {
	if ( ! is_string( $raw ) && ! is_int( $raw ) ) {
		return '';
	}
	$value = substr( (string) preg_replace( '/[^A-Za-z0-9._~:+%-]/', '', (string) $raw ), 0, $max );
	return (string) preg_replace( '/%[0-9A-Fa-f]?$/', '', $value );
}

/** Allow-listed attribution from a raw query string, each value percent-encoded the way the form's script sends it. */
function envc_enquiry_attr_from_query( string $query ): array {
	$params = array();
	parse_str( $query, $params );
	$out = array();
	foreach ( envc_enquiry_attr_keys() as $key => $max ) {
		$value = isset( $params[ $key ] ) && is_string( $params[ $key ] ) ? envc_enquiry_attr_clean( rawurlencode( $params[ $key ] ), $max ) : '';
		if ( '' !== $value ) {
			$out[ $key ] = $value;
		}
	}
	return $out;
}

/** Allow-listed attribution from the form's attr_<name> fields (filled by envc-enquiries.js). */
function envc_enquiry_attr_from_post(): array {
	$out = array();
	foreach ( envc_enquiry_attr_keys() as $key => $max ) {
		$raw   = $_POST[ 'attr_' . $key ] ?? ''; // phpcs:ignore WordPress.Security.NonceVerification -- checked in envc_enquiry_process()
		$value = is_string( $raw ) ? envc_enquiry_attr_clean( wp_unslash( $raw ), $max ) : '';
		if ( '' !== $value ) {
			$out[ $key ] = $value;
		}
	}
	return $out;
}

/**
 * The Referer when it is a page of this site: its path (safe characters only) and its allow-listed attribution.
 *
 * @return array|null path, attr
 */
function envc_enquiry_same_site_referer() {
	$raw = $_SERVER['HTTP_REFERER'] ?? '';
	if ( ! is_string( $raw ) || '' === $raw ) {
		return null;
	}
	$parts = wp_parse_url( $raw );
	$home  = wp_parse_url( home_url() );
	if ( ! is_array( $parts ) || ! is_array( $home ) || isset( $parts['user'] ) || isset( $parts['pass'] )
		|| ! in_array( strtolower( (string) ( $parts['scheme'] ?? '' ) ), array( 'http', 'https' ), true )
		|| '' === (string) ( $home['host'] ?? '' ) || strtolower( (string) ( $parts['host'] ?? '' ) ) !== strtolower( (string) $home['host'] ) ) {
		return null;
	}
	return array(
		'path' => (string) preg_replace( '/[^A-Za-z0-9._~:+%\/-]/', '', (string) ( $parts['path'] ?? '/' ) ),
		'attr' => envc_enquiry_attr_from_query( (string) ( $parts['query'] ?? '' ) ),
	);
}

/**
 * The ad click ids the visitor's URL carried (vendor => id). The shop has no consent-gated pixel, so unlike the source no
 * OpenAI `oppref` is ever read. Nothing is read from a cookie.
 */
function envc_enquiry_click_ids( array $attr ): array {
	$ids = array();
	foreach ( array( 'gclid', 'gbraid', 'wbraid', 'fbclid', 'msclkid' ) as $key ) {
		if ( isset( $attr[ $key ] ) && '' !== (string) $attr[ $key ] ) {
			$ids[ $key ] = (string) $attr[ $key ];
		}
	}
	return $ids;
}

/**
 * The row for one accepted enquiry: the handler's validated fields plus attribution, product stamps and account.
 *
 * @param array $in enquiry_id, intent, email, buyer_name, company, phone, country, postcode, urgency, parts, message,
 *                  product_id (0 = none), sku, quantity, source_url.
 */
function envc_enquiry_record_row( array $in ): array {
	$referer = envc_enquiry_same_site_referer();
	$attr    = envc_enquiry_attr_from_post();
	if ( ! $attr && $referer ) {
		$attr = $referer['attr'];   // The whole set from one source, never a mix of two.
	}
	$referrer_url = '';
	if ( $referer ) {
		$pairs = array();
		foreach ( $referer['attr'] as $key => $value ) {
			$pairs[] = $key . '=' . $value;
		}
		$referrer_url = $referer['path'] . ( $pairs ? '?' . implode( '&', $pairs ) : '' );
	}
	$product_id   = absint( $in['product_id'] ?? 0 );
	$universal_id = $product_id ? (string) get_post_meta( $product_id, 'exsel_universal_id', true ) : '';
	$gtin14       = $product_id ? (string) get_post_meta( $product_id, 'envision_gtin14', true ) : '';
	$cut          = static function ( $value, int $max ): string {
		return mb_substr( (string) $value, 0, $max );
	};
	$row = array(
		'enquiry_id'   => (string) $in['enquiry_id'],
		'created_gmt'  => gmdate( 'Y-m-d H:i:s' ),
		'intent'       => $cut( $in['intent'] ?? '', 10 ),
		'email'        => $cut( $in['email'] ?? '', 254 ),
		'buyer_name'   => $cut( $in['buyer_name'] ?? '', 100 ),
		'company'      => $cut( $in['company'] ?? '', 150 ),
		'phone'        => $cut( $in['phone'] ?? '', 40 ),
		'country'      => $cut( $in['country'] ?? '', 10 ),
		'postcode'     => $cut( $in['postcode'] ?? '', 12 ),
		'urgency'      => $cut( $in['urgency'] ?? '', 10 ),
		'parts'        => (string) ( $in['parts'] ?? '' ),
		'message'      => (string) ( $in['message'] ?? '' ),
		'product_id'   => $product_id ? $product_id : null,
		'sku'          => $cut( $product_id ? ( $in['sku'] ?? '' ) : '', 100 ),
		'quantity'     => $product_id ? (int) ( $in['quantity'] ?? 1 ) : null,
		'universal_id' => $cut( trim( $universal_id ), 100 ),
		'gtin14'       => preg_match( '/^\d{8,14}$/', trim( $gtin14 ) ) ? trim( $gtin14 ) : '',
		'source_url'   => $cut( esc_url_raw( (string) ( $in['source_url'] ?? '' ) ), 500 ),
		'referrer_url' => $cut( $referrer_url, 500 ),
		'guest'        => is_user_logged_in() ? 0 : 1,
		'account_id'   => is_user_logged_in() ? get_current_user_id() : null,
		'mail_sent'    => 0,
	);
	foreach ( envc_enquiry_attr_keys() as $key => $max ) {
		$row[ $key ] = $attr[ $key ] ?? '';
	}
	$ids              = envc_enquiry_click_ids( $attr );
	$row['click_ids'] = $ids ? wp_json_encode( $ids ) : null;
	return $row;
}

/**
 * INSERT IGNORE one row (the enquiry_id unique key makes a repeat a no-op), as one prepared statement.
 *
 * @return int|false 1 inserted, 0 already there, false on a database error.
 */
function envc_enquiry_record_insert( array $row ) {
	global $wpdb;
	$names = array();
	$slots = array();
	$args  = array();
	foreach ( envc_enquiry_record_columns() as $column => $format ) {
		$names[] = $column;
		$value   = $row[ $column ] ?? null;
		if ( null === $value ) {
			$slots[] = 'NULL';
			continue;
		}
		$slots[] = $format;
		$args[]  = '%d' === $format ? (int) $value : (string) $value;
	}
	$sql      = $wpdb->prepare( 'INSERT IGNORE INTO ' . envc_enquiries_table() . ' (' . implode( ', ', $names ) . ') VALUES (' . implode( ', ', $slots ) . ')', $args ); // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared -- table and column names are this file's own constants.
	$suppress = $wpdb->suppress_errors( true );
	$done     = $wpdb->query( $sql ); // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared -- prepared above.
	$wpdb->suppress_errors( $suppress );
	return false === $done ? false : (int) $done;
}

/**
 * Keep one accepted enquiry. Never throws and never stops the visitor flow or the mail; a failure is logged without any
 * personal data.
 */
function envc_enquiry_record_save( array $in ): bool {
	try {
		if ( ! envc_enquiries_installed() ) {
			error_log( 'envc-enquiry-record: table not installed, enquiry not stored' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			return false;
		}
		$done = envc_enquiry_record_insert( envc_enquiry_record_row( $in ) );
		if ( 1 !== $done ) {
			// false = database error; 0 = the INSERT IGNORE was ignored (an enquiry_id collision): this enquiry is NOT stored.
			error_log( 'envc-enquiry-record: ' . ( 0 === $done ? 'enquiry id already taken, not stored' : 'insert failed' ) ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			return false;
		}
		return true;
	} catch ( Throwable $e ) {
		error_log( 'envc-enquiry-record: insert failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		return false;
	}
}

/** The mail to sales went out: mark the row. */
function envc_enquiry_record_mail_sent( string $enquiry_id ): void {
	try {
		global $wpdb;
		$suppress = $wpdb->suppress_errors( true );
		$done     = $wpdb->query( $wpdb->prepare( 'UPDATE ' . envc_enquiries_table() . ' SET mail_sent = 1 WHERE enquiry_id = %s', $enquiry_id ) ); // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared
		$wpdb->suppress_errors( $suppress );
		if ( false === $done ) {
			error_log( 'envc-enquiry-record: mail_sent update failed' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		}
	} catch ( Throwable $e ) {
		error_log( 'envc-enquiry-record: mail_sent update failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
}

/* ---- REST: GET /wp-json/wc/envision/v1/enquiries (read-only, manage_woocommerce) ---- */

add_action( 'rest_api_init', 'envc_enquiries_rest_register' );
function envc_enquiries_rest_register() {
	if ( ! envc_enquiries_record_on_host() ) {
		return;   // Never shadow the main store's own route if this file were ever copied there.
	}
	register_rest_route(
		'wc/envision/v1',
		'/enquiries',
		array(
			'methods'             => 'GET',
			'callback'            => 'envc_enquiries_rest_list',
			'permission_callback' => 'envc_enquiries_rest_permission',
			'args'                => array(
				'after_id' => array( 'type' => 'integer', 'default' => 0 ),
				'limit'    => array( 'type' => 'integer', 'default' => 100 ),
			),
		),
		true
	);
}

/** @return true|WP_Error 401 for no credentials, 403 for an account without manage_woocommerce. */
function envc_enquiries_rest_permission() {
	if ( current_user_can( 'manage_woocommerce' ) ) {
		return true;
	}
	return new WP_Error( 'envc_enquiries_forbidden', 'Not allowed.', array( 'status' => rest_authorization_required_code() ) );
}

/** One table row in the CRM contract's types, plus the channel tag. */
function envc_enquiries_rest_item( array $r ): array {
	$int_or_null = static function ( $value ) {
		return null === $value || '' === $value ? null : (int) $value;
	};
	$item = array(
		'id'          => (int) $r['id'],
		'enquiry_id'  => (string) $r['enquiry_id'],
		'channel'     => envc_enquiry_record_facts()['channel'],
		'created_gmt' => gmdate( 'Y-m-d\TH:i:s\Z', (int) strtotime( (string) $r['created_gmt'] . ' UTC' ) ),
	);
	foreach ( array( 'intent', 'email', 'buyer_name', 'company', 'phone', 'country', 'postcode', 'urgency', 'parts', 'message' ) as $key ) {
		$item[ $key ] = (string) ( $r[ $key ] ?? '' );
	}
	$item['product_id'] = $int_or_null( $r['product_id'] ?? null );
	$item['sku']        = (string) ( $r['sku'] ?? '' );
	$item['quantity']   = $int_or_null( $r['quantity'] ?? null );
	foreach ( array( 'universal_id', 'gtin14', 'source_url', 'referrer_url', 'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid', 'gbraid', 'wbraid' ) as $key ) {
		$item[ $key ] = (string) ( $r[ $key ] ?? '' );
	}
	$decoded            = isset( $r['click_ids'] ) && is_string( $r['click_ids'] ) && '' !== $r['click_ids'] ? json_decode( $r['click_ids'], true ) : null;
	$item['click_ids']  = is_array( $decoded ) && $decoded ? (object) $decoded : (object) array();   // Always a JSON object.
	$item['guest']      = (bool) (int) ( $r['guest'] ?? 1 );
	$item['account_id'] = $int_or_null( $r['account_id'] ?? null );
	$item['mail_sent']  = (bool) (int) ( $r['mail_sent'] ?? 0 );
	return $item;
}

function envc_enquiries_rest_list( $request ) {
	global $wpdb;
	$after_id = max( 0, (int) $request->get_param( 'after_id' ) );
	$limit    = min( 100, max( 1, (int) ( $request->get_param( 'limit' ) ?? 100 ) ) );
	$rows     = array();
	if ( envc_enquiries_installed() ) {
		$rows = (array) $wpdb->get_results( $wpdb->prepare( 'SELECT * FROM ' . envc_enquiries_table() . ' WHERE id > %d ORDER BY id ASC LIMIT %d', $after_id, $limit ), ARRAY_A ); // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared
	}
	$items  = array_map( 'envc_enquiries_rest_item', $rows );
	$max_id = $after_id;
	foreach ( $items as $item ) {
		$max_id = max( $max_id, $item['id'] );
	}
	return rest_ensure_response( array( 'channel' => envc_enquiry_record_facts()['channel'], 'enquiries' => $items, 'max_id' => $max_id ) );
}

/* ---- Retention: a daily cron deletes rows older than the retention window, nothing else ---- */

add_action(
	'init',
	static function () {
		if ( envc_enquiries_record_on_host() && envc_enquiries_installed() && ! wp_next_scheduled( ENVC_ENQUIRIES_CRON ) ) {
			wp_schedule_event( time() + HOUR_IN_SECONDS, 'daily', ENVC_ENQUIRIES_CRON );
		}
	},
	22
);
add_action( ENVC_ENQUIRIES_CRON, 'envc_enquiries_purge' );

/**
 * The purge cutoff: midnight UTC on the first day of the month $months back, so a leap day or a short month can never delete
 * a row early (a row is kept at least $months months). Computed in UTC whatever the server's timezone.
 */
function envc_enquiries_retention_cutoff( int $months, int $now ): string {
	$then = new DateTimeImmutable( '@' . $now );
	return $then->modify( 'first day of -' . $months . ' months' )->format( 'Y-m-d 00:00:00' );
}

function envc_enquiries_purge() {
	global $wpdb;
	$months = (int) apply_filters( 'envc_enquiries_retention_months', (int) envc_enquiry_record_facts()['retention_months'] );
	if ( $months < 1 || ! envc_enquiries_installed() ) {
		return;
	}
	$wpdb->query( $wpdb->prepare( 'DELETE FROM ' . envc_enquiries_table() . ' WHERE created_gmt < %s', envc_enquiries_retention_cutoff( $months, time() ) ) ); // phpcs:ignore WordPress.DB.PreparedSQL.NotPrepared
}
