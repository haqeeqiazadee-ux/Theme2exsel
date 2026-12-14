<?php
/**
 * B14 (2026-12-02): every trade enquiry sent from the /trade-enquiry/ form is kept on the store under the ENQ id the
 * visitor sees, and the CRM's crm-sync step reads the rows through the WooCommerce REST API with its existing key.
 *
 * - Table {prefix}envision_enquiries, created with dbDelta once per schema version (option envision_enquiries_schema),
 *   on init and only on the live host (the same guard as the page seeding in envision-enquiries.php).
 * - envision_enquiry_submit() calls envision_enquiry_record_save() after nonce, honeypot, validation and rate limit pass,
 *   BEFORE the mail, so a failed mail never loses a lead; envision_enquiry_record_mail_sent() marks the row afterwards.
 * - Attribution (utm_*, gclid, gbraid, wbraid) comes only from the form's attr_<name> fields, filled by
 *   envision-enquiries.js from the form page's own URL, else from the query of a same-site Referer. No cookie, no storage.
 * - GET /wp-json/wc/envision/v1/enquiries?after_id=&limit= for manage_woocommerce only (WooCommerce key auth applies
 *   to the wc/ namespace).
 * - A daily cron deletes rows older than ENVISION_ENQUIRIES_RETENTION_MONTHS (24, filter envision_enquiries_retention_months).
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_ENQUIRIES_SCHEMA = 2;   // 2: click_ids
const ENVISION_ENQUIRIES_CRON    = 'envision_enquiries_retention';
if ( ! defined( 'ENVISION_ENQUIRIES_RETENTION_MONTHS' ) ) {
	define( 'ENVISION_ENQUIRIES_RETENTION_MONTHS', 24 );
}

function envision_enquiries_table(): string {
	global $wpdb;
	return $wpdb->prefix . 'envision_enquiries';
}

/** The live store only (the guard the page seeding in envision-enquiries.php uses). */
function envision_enquiries_on_live_host(): bool {
	return 'envision-connect.com' === wp_parse_url( home_url(), PHP_URL_HOST ) && 'theme2exsel' === get_stylesheet();
}

/** The table can take enquiries: it exists at schema 1 or later (schema 2 only adds click_ids). */
function envision_enquiries_installed(): bool {
	return (int) get_option( 'envision_enquiries_schema' ) >= 1;
}

/** The click_ids column exists (schema 2 reached); only then does an insert name it. */
function envision_enquiries_has_click_ids(): bool {
	return (int) get_option( 'envision_enquiries_schema' ) >= 2;
}

/** Column => wpdb placeholder, in table order (id is the auto-increment key and is never written). */
function envision_enquiry_record_columns(): array {
	return array(
		'enquiry_id' => '%s', 'created_gmt' => '%s', 'intent' => '%s', 'email' => '%s', 'buyer_name' => '%s', 'company' => '%s',
		'phone' => '%s', 'country' => '%s', 'postcode' => '%s', 'urgency' => '%s', 'parts' => '%s', 'message' => '%s',
		'product_id' => '%d', 'sku' => '%s', 'quantity' => '%d', 'universal_id' => '%s', 'gtin14' => '%s',
		'source_url' => '%s', 'referrer_url' => '%s', 'utm_source' => '%s', 'utm_medium' => '%s', 'utm_campaign' => '%s',
		'utm_term' => '%s', 'utm_content' => '%s', 'gclid' => '%s', 'gbraid' => '%s', 'wbraid' => '%s', 'guest' => '%d',
		'account_id' => '%d', 'mail_sent' => '%d', 'click_ids' => '%s',
	);
}

add_action( 'init', 'envision_enquiries_maybe_install', 21 );
function envision_enquiries_maybe_install() {
	// Up to date, or not the live host, or a failed upgrade is waiting out its hour (dbDelta on every request would be heavy).
	if ( (int) get_option( 'envision_enquiries_schema' ) >= ENVISION_ENQUIRIES_SCHEMA || ! envision_enquiries_on_live_host() || get_transient( 'envision_enquiries_install_retry' ) ) {
		return;
	}
	global $wpdb;
	$table = envision_enquiries_table();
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
	if ( $table === $wpdb->get_var( $wpdb->prepare( 'SHOW TABLES LIKE %s', $table ) ) ) {
		// Advance to the schema only for what is really there: a table that lacks click_ids (an ALTER dbDelta could not run)
		// stays at schema 1, keeps taking enquiries without that column, and is retried in an hour.
		$has_column = (bool) $wpdb->get_var( $wpdb->prepare( 'SHOW COLUMNS FROM ' . $table . ' LIKE %s', 'click_ids' ) );
		update_option( 'envision_enquiries_schema', $has_column ? ENVISION_ENQUIRIES_SCHEMA : 1, false );
		if ( ! $has_column ) {
			set_transient( 'envision_enquiries_install_retry', 1, HOUR_IN_SECONDS );
			error_log( 'envision-enquiry-record: click_ids column missing, still schema 1' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		}
	}
}

/** The attribution keys the CRM reads, with their column lengths. */
function envision_enquiry_attr_keys(): array {
	return array(
		'utm_source' => 100, 'utm_medium' => 100, 'utm_campaign' => 100, 'utm_term' => 100, 'utm_content' => 100,
		'gclid' => 255, 'gbraid' => 255, 'wbraid' => 255, 'fbclid' => 255, 'msclkid' => 255,
	);
}

/** One attribution value: scalars only, characters [A-Za-z0-9._~:+%-], cut to $max with no broken %XX left at the end. */
function envision_enquiry_attr_clean( $raw, int $max ): string {
	if ( ! is_string( $raw ) && ! is_int( $raw ) ) {
		return '';
	}
	$value = substr( (string) preg_replace( '/[^A-Za-z0-9._~:+%-]/', '', (string) $raw ), 0, $max );
	return (string) preg_replace( '/%[0-9A-Fa-f]?$/', '', $value );
}

/** Allow-listed attribution from a raw query string, each value percent-encoded the way the form's script sends it. */
function envision_enquiry_attr_from_query( string $query ): array {
	$params = array();
	parse_str( $query, $params );
	$out = array();
	foreach ( envision_enquiry_attr_keys() as $key => $max ) {
		$value = isset( $params[ $key ] ) && is_string( $params[ $key ] ) ? envision_enquiry_attr_clean( rawurlencode( $params[ $key ] ), $max ) : '';
		if ( '' !== $value ) {
			$out[ $key ] = $value;
		}
	}
	return $out;
}

/** Allow-listed attribution from the form's attr_<name> fields (filled by envision-enquiries.js). */
function envision_enquiry_attr_from_post(): array {
	$out = array();
	foreach ( envision_enquiry_attr_keys() as $key => $max ) {
		$raw   = $_POST[ 'attr_' . $key ] ?? ''; // phpcs:ignore WordPress.Security.NonceVerification -- checked in envision_enquiry_submit()
		$value = is_string( $raw ) ? envision_enquiry_attr_clean( wp_unslash( $raw ), $max ) : '';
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
function envision_enquiry_same_site_referer() {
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
		'attr' => envision_enquiry_attr_from_query( (string) ( $parts['query'] ?? '' ) ),
	);
}

/**
 * The ad click ids of one enquiry, one generic set (vendor => id), each present only when its source returned a value:
 * the click ids the visitor's URL carried (gclid, gbraid, wbraid, fbclid, msclkid; the allow-listed attribution already
 * validated above) and OpenAI's `oppref`, which comes only from the consent-gated getter envision_openai_pixel_click_id()
 * (openai-ads session). When that function does not exist, or returns nothing, no oppref is stored. Nothing is read from a cookie here.
 *
 * @param array $attr the allow-listed attribution of this enquiry.
 * @return array vendor => id (empty when there is none).
 */
function envision_enquiry_click_ids( array $attr ): array {
	$ids = array();
	foreach ( array( 'gclid', 'gbraid', 'wbraid', 'fbclid', 'msclkid' ) as $key ) {
		if ( isset( $attr[ $key ] ) && '' !== (string) $attr[ $key ] ) {
			$ids[ $key ] = (string) $attr[ $key ];
		}
	}
	if ( function_exists( 'envision_openai_pixel_click_id' ) ) {
		try {
			$value = envision_openai_pixel_click_id();
		} catch ( Throwable $e ) {
			$value = '';
		}
		$value = envision_enquiry_attr_clean( $value, 255 );
		if ( '' !== $value ) {
			$ids['oppref'] = $value;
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
function envision_enquiry_record_row( array $in ): array {
	$referer = envision_enquiry_same_site_referer();
	$attr    = envision_enquiry_attr_from_post();
	if ( ! $attr && $referer ) {
		$attr = $referer['attr'];   // the whole set from one source, never a mix of two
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
	$cut          = function ( $value, int $max ): string {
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
	foreach ( envision_enquiry_attr_keys() as $key => $max ) {
		$row[ $key ] = $attr[ $key ] ?? '';
	}
	$ids = envision_enquiry_click_ids( $attr );
	$row['click_ids'] = $ids ? wp_json_encode( $ids ) : null;
	return $row;
}

/**
 * INSERT IGNORE one row (the enquiry_id unique key makes a repeat a no-op).
 *
 * @return int|false 1 inserted, 0 already there, false on a database error.
 */
function envision_enquiry_record_insert( array $row ) {
	global $wpdb;
	$names = array();
	$slots = array();
	$args  = array();
	foreach ( envision_enquiry_record_columns() as $column => $format ) {
		if ( 'click_ids' === $column && ! envision_enquiries_has_click_ids() ) {
			continue;   // schema 1 table: every other column is written, nothing is lost (the set is rebuilt from the same URL values on the legacy columns)
		}
		$names[] = $column;
		$value   = $row[ $column ] ?? null;
		if ( null === $value ) {
			$slots[] = 'NULL';
			continue;
		}
		$slots[] = $format;
		$args[]  = '%d' === $format ? (int) $value : (string) $value;
	}
	$sql      = $wpdb->prepare( 'INSERT IGNORE INTO ' . envision_enquiries_table() . ' (' . implode( ', ', $names ) . ') VALUES (' . implode( ', ', $slots ) . ')', $args );
	$suppress = $wpdb->suppress_errors( true );
	$done     = $wpdb->query( $sql );
	$wpdb->suppress_errors( $suppress );
	return false === $done ? false : (int) $done;
}

/**
 * Keep one accepted enquiry. Never throws and never stops the visitor flow or the mail; a failure is logged without
 * any personal data.
 */
function envision_enquiry_record_save( array $in ): bool {
	try {
		if ( ! envision_enquiries_installed() ) {
			error_log( 'envision-enquiry-record: table not installed, enquiry not stored' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			return false;
		}
		if ( false === envision_enquiry_record_insert( envision_enquiry_record_row( $in ) ) ) {
			error_log( 'envision-enquiry-record: insert failed' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			return false;
		}
		return true;
	} catch ( Throwable $e ) {
		error_log( 'envision-enquiry-record: insert failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		return false;
	}
}

/**
 * R47 final QA WC-2: an enquiry whose table insert failed is kept in a spool and replayed on a later request, so the buyer is
 * told "sent" only when the enquiry is recoverable. One wp_options row per enquiry (INSERT IGNORE on the unique option_name), so
 * concurrent requests never overwrite each other; INSERT IGNORE on the unique enquiry_id makes a replay safe (no duplicate row,
 * and a replay never resends the sales mail or the buyer's confirmation). Entries older than 30 days are dropped (retention).
 */
const ENVISION_ENQUIRY_SPOOL_PREFIX = 'envision_enq_spool_';
const ENVISION_ENQUIRY_SPOOL_MAX    = 50;
const ENVISION_ENQUIRY_SPOOL_DAYS   = 30;

function envision_enquiry_spool_like(): string {
	global $wpdb;
	return $wpdb->esc_like( ENVISION_ENQUIRY_SPOOL_PREFIX ) . '%';
}

function envision_enquiry_spool_read( string $name ): ?array {
	global $wpdb;
	$raw = $wpdb->get_var( $wpdb->prepare( "SELECT option_value FROM {$wpdb->options} WHERE option_name = %s", $name ) );
	$row = is_string( $raw ) ? json_decode( $raw, true ) : null;
	return is_array( $row ) ? $row : null;
}

/** @return string[] option names of the spooled enquiries (at most the cap). */
function envision_enquiry_spool_names(): array {
	global $wpdb;
	$names = $wpdb->get_col( $wpdb->prepare( "SELECT option_name FROM {$wpdb->options} WHERE option_name LIKE %s LIMIT " . ENVISION_ENQUIRY_SPOOL_MAX, envision_enquiry_spool_like() ) );
	return is_array( $names ) ? array_map( 'strval', $names ) : array();
}

/** Keep one row; true only when it can be read back (a repeat of the same enquiry id counts as kept). */
function envision_enquiry_spool_add( array $row ): bool {
	try {
		global $wpdb;
		$id = (string) ( $row['enquiry_id'] ?? '' );
		if ( '' === $id || count( envision_enquiry_spool_names() ) >= ENVISION_ENQUIRY_SPOOL_MAX ) {
			return false;
		}
		$row['spooled_at'] = time();
		$name = ENVISION_ENQUIRY_SPOOL_PREFIX . $id;
		$suppress = $wpdb->suppress_errors( true );
		$done = $wpdb->query( $wpdb->prepare( "INSERT IGNORE INTO {$wpdb->options} (option_name, option_value, autoload) VALUES (%s, %s, 'no')", $name, wp_json_encode( $row ) ) );
		$wpdb->suppress_errors( $suppress );
		return false !== $done && null !== envision_enquiry_spool_read( $name );
	} catch ( Throwable $e ) {
		return false;
	}
}

/** The sales mail went out for a spooled enquiry: carry that into the spooled copy, and into the table row if a replay already stored it. */
function envision_enquiry_spool_mark_mailed( string $enquiry_id ): void {
	try {
		global $wpdb;
		$name = ENVISION_ENQUIRY_SPOOL_PREFIX . $enquiry_id;
		$row  = envision_enquiry_spool_read( $name );
		if ( $row ) {
			$row['mail_sent'] = 1;
			$wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->options} SET option_value = %s WHERE option_name = %s", wp_json_encode( $row ), $name ) );
		}
		envision_enquiry_record_mail_sent( $enquiry_id );   // a replay that won the race stored mail_sent = 0; this is a no-op while the row is not there
	} catch ( Throwable $e ) {
		error_log( 'envision-enquiry-record: spool mark failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
}

/** Insert what the spool holds; an entry leaves the spool only after its insert succeeded (or the row already exists). Returns entries cleared. */
function envision_enquiry_spool_replay(): int {
	global $wpdb;
	if ( ! envision_enquiries_installed() ) {
		return 0;
	}
	$cleared = 0;
	foreach ( envision_enquiry_spool_names() as $name ) {
		try {
			$row = envision_enquiry_spool_read( $name );
			if ( null === $row ) {
				continue;
			}
			$stale = (int) ( $row['spooled_at'] ?? 0 ) < time() - ENVISION_ENQUIRY_SPOOL_DAYS * DAY_IN_SECONDS;
			if ( $stale ) {
				error_log( 'envision-enquiry-record: spooled enquiry expired unstored' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
			} elseif ( false === envision_enquiry_record_insert( $row ) ) {
				continue;
			}
			$wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->options} WHERE option_name = %s", $name ) );
			++$cleared;
		} catch ( Throwable $e ) {
			error_log( 'envision-enquiry-record: spool replay failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		}
	}
	return $cleared;
}
add_action( 'init', function () {
	if ( false === get_transient( 'envision_enquiry_spool_replay' ) && envision_enquiry_spool_names() ) {
		set_transient( 'envision_enquiry_spool_replay', 1, 60 );
		envision_enquiry_spool_replay();
	}
}, 22 );

/** Keep one accepted enquiry durably: 'recorded' (table row), 'spooled' (table failed, the replayable spool holds it) or 'lost'. */
function envision_enquiry_record_keep( array $in ): string {
	if ( envision_enquiry_record_save( $in ) ) {
		return 'recorded';
	}
	try {
		return envision_enquiry_spool_add( envision_enquiry_record_row( $in ) ) ? 'spooled' : 'lost';
	} catch ( Throwable $e ) {
		return 'lost';
	}
}

/** The mail to sales went out: mark the row. */
function envision_enquiry_record_mail_sent( string $enquiry_id ): void {
	try {
		global $wpdb;
		$suppress = $wpdb->suppress_errors( true );
		$done     = $wpdb->query( $wpdb->prepare( 'UPDATE ' . envision_enquiries_table() . ' SET mail_sent = 1 WHERE enquiry_id = %s', $enquiry_id ) );
		$wpdb->suppress_errors( $suppress );
		if ( false === $done ) {
			error_log( 'envision-enquiry-record: mail_sent update failed' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		}
	} catch ( Throwable $e ) {
		error_log( 'envision-enquiry-record: mail_sent update failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
}

/**
 * The buyer's confirmation email (R25) is logged on the same row without a schema change: mail_sent 1 = the mail to sales went out,
 * 2 = the buyer's confirmation was also sent. The REST item and the CRM read mail_sent as a boolean, so 2 is still "mailed".
 * Claim first, then send: one atomic UPDATE, so a repeat for the same ENQ id can never send a second confirmation.
 */
function envision_enquiry_record_claim_confirmation( string $enquiry_id ): bool {
	try {
		global $wpdb;
		$suppress = $wpdb->suppress_errors( true );
		$done     = $wpdb->query( $wpdb->prepare( 'UPDATE ' . envision_enquiries_table() . ' SET mail_sent = 2 WHERE enquiry_id = %s AND mail_sent = 1', $enquiry_id ) );
		$wpdb->suppress_errors( $suppress );
		return 1 === (int) $done;
	} catch ( Throwable $e ) {
		error_log( 'envision-enquiry-record: confirmation claim failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
		return false;
	}
}

/** The confirmation could not be sent: give the claim back (2 -> 1) so the row says what really happened. */
function envision_enquiry_record_release_confirmation( string $enquiry_id ): void {
	try {
		global $wpdb;
		$suppress = $wpdb->suppress_errors( true );
		$wpdb->query( $wpdb->prepare( 'UPDATE ' . envision_enquiries_table() . ' SET mail_sent = 1 WHERE enquiry_id = %s AND mail_sent = 2', $enquiry_id ) );
		$wpdb->suppress_errors( $suppress );
	} catch ( Throwable $e ) {
		error_log( 'envision-enquiry-record: confirmation release failed (' . get_class( $e ) . ')' ); // phpcs:ignore WordPress.PHP.DevelopmentFunctions
	}
}

/* ---- REST: GET /wp-json/wc/envision/v1/enquiries (read-only, manage_woocommerce) ---- */

add_action( 'rest_api_init', function () {
	register_rest_route( 'wc/envision/v1', '/enquiries', array(
		'methods'             => 'GET',
		'callback'            => 'envision_enquiries_rest_list',
		'permission_callback' => 'envision_enquiries_rest_permission',
		'args'                => array(
			'after_id' => array( 'type' => 'integer', 'default' => 0 ),
			'limit'    => array( 'type' => 'integer', 'default' => 100 ),
		),
	) );
} );

/** @return true|WP_Error 401 for no credentials, 403 for an account without manage_woocommerce. */
function envision_enquiries_rest_permission() {
	if ( current_user_can( 'manage_woocommerce' ) ) {
		return true;
	}
	return new WP_Error( 'envision_enquiries_forbidden', 'Not allowed.', array( 'status' => rest_authorization_required_code() ) );
}

/** One table row in the CRM contract's types. */
function envision_enquiries_rest_item( array $r ): array {
	$int_or_null = function ( $value ) {
		return null === $value || '' === $value ? null : (int) $value;
	};
	$item = array(
		'id'          => (int) $r['id'],
		'enquiry_id'  => (string) $r['enquiry_id'],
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
	$item['click_ids']  = is_array( $decoded ) && $decoded ? (object) $decoded : (object) array();   // always a JSON object
	$item['guest']      = (bool) (int) ( $r['guest'] ?? 1 );
	$item['account_id'] = $int_or_null( $r['account_id'] ?? null );
	$item['mail_sent']  = (bool) (int) ( $r['mail_sent'] ?? 0 );
	return $item;
}

function envision_enquiries_rest_list( $request ) {
	global $wpdb;
	$after_id = max( 0, (int) $request->get_param( 'after_id' ) );
	$limit    = min( 100, max( 1, (int) ( $request->get_param( 'limit' ) ?? 100 ) ) );
	$rows     = array();
	if ( envision_enquiries_installed() ) {
		$rows = (array) $wpdb->get_results( $wpdb->prepare( 'SELECT * FROM ' . envision_enquiries_table() . ' WHERE id > %d ORDER BY id ASC LIMIT %d', $after_id, $limit ), ARRAY_A );
	}
	$items  = array_map( 'envision_enquiries_rest_item', $rows );
	$max_id = $after_id;
	foreach ( $items as $item ) {
		$max_id = max( $max_id, $item['id'] );
	}
	return rest_ensure_response( array( 'enquiries' => $items, 'max_id' => $max_id ) );
}

/* ---- Retention: a daily cron deletes rows older than the retention window, nothing else ---- */

add_action( 'init', function () {
	if ( envision_enquiries_on_live_host() && envision_enquiries_installed() && ! wp_next_scheduled( ENVISION_ENQUIRIES_CRON ) ) {
		wp_schedule_event( time() + HOUR_IN_SECONDS, 'daily', ENVISION_ENQUIRIES_CRON );
	}
}, 22 );
add_action( ENVISION_ENQUIRIES_CRON, 'envision_enquiries_purge' );
function envision_enquiries_purge() {
	global $wpdb;
	$months = (int) apply_filters( 'envision_enquiries_retention_months', ENVISION_ENQUIRIES_RETENTION_MONTHS );
	if ( $months < 1 || ! envision_enquiries_installed() ) {
		return;
	}
	// The first day of the month N months back (never later than N months ago), so a leap day or a short month can never delete a row early.
	$cutoff = gmdate( 'Y-m-d 00:00:00', (int) strtotime( 'first day of -' . $months . ' months' ) );
	$wpdb->query( $wpdb->prepare( 'DELETE FROM ' . envision_enquiries_table() . ' WHERE created_gmt < %s', $cutoff ) );
}
