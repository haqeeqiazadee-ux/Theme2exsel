<?php
/**
 * UPI M14 store worker (envision-connect.com only). Run with `wp eval-file upi_gtin_meta.php <mode>` from the staging folder
 * that also holds plan_live.json (and, for rollback, journal_in.jsonl). Writes two post meta keys and nothing else:
 *   exsel_upi_gtin14       the GTIN-14 that UPI holds for this listing's product ('' when none is publishable)
 *   exsel_upi              the product's UPI, the key enquiry exports and the hub builder join on (removed when UPI gives none)
 *   exsel_upi_gtin_state   "gtin" (publish exsel_upi_gtin14) or "none|<reason>" (publish no GTIN); the run is in the journal
 * envision-seo.php reads them for the product page's JSON-LD. product_key and the Universal ID are never written here.
 *
 * Modes:
 *   dry       count what apply would change; writes nothing
 *   apply     write the changed rows; journal_<run>.jsonl holds one "intent" line (prior values) per product before its
 *             write and one "done" line after it
 *   readback  return the current value of both keys for every plan row; writes nothing
 *   rollback  restore the prior values recorded in journal_in.jsonl, only where the key still holds the value that run wrote
 *
 * Safety: the plan must name this site's host, database and table prefix; one run at a time (GET_LOCK); only post IDs whose
 * post type is 'product' are touched; a key with more than one meta row is never touched. Output: @@JSON@@ {mode, run, ...}
 */
global $wpdb;
$mode = isset( $args[0] ) ? (string) $args[0] : 'dry';
$dir  = __DIR__;
$plan = json_decode( (string) file_get_contents( $dir . '/plan_live.json' ), true );
$keys = array( 'gtin' => 'exsel_upi_gtin14', 'state' => 'exsel_upi_gtin_state', 'upi' => 'exsel_upi' );

/** Print the result after the marker the PC side looks for, and stop. */
function upig_out( array $res ) {
	echo '@@JSON@@' . wp_json_encode( $res );
	exit;
}

/** All meta rows of one key on one post (a duplicate key is ambiguous and is never touched). */
function upig_rows( $id, $key ) {
	global $wpdb;
	return $wpdb->get_col( $wpdb->prepare( "SELECT meta_value FROM {$wpdb->postmeta} WHERE post_id = %d AND meta_key = %s", $id, $key ) );
}

/** Append one journal line and flush it; false unless every byte reached the file (fail closed: no write without its record). */
function upig_journal( $fh, array $line ) {
	$txt = wp_json_encode( $line ) . "\n";
	if ( defined( 'UPIG_TEST_FAIL_JOURNAL_LINE' ) ) { // Fault injection, defined only by tests/seo/wp_meta_mock.php.
		$GLOBALS['upig_lines'] = ( $GLOBALS['upig_lines'] ?? 0 ) + 1;
		if ( UPIG_TEST_FAIL_JOURNAL_LINE === $GLOBALS['upig_lines'] ) {
			fwrite( $fh, substr( $txt, 0, (int) ( strlen( $txt ) / 2 ) ) ); // A real torn append: half the line reaches the file.
			return false;
		}
	}
	return strlen( $txt ) === fwrite( $fh, $txt ) && fflush( $fh );
}

/** Set one key to $value (null removes it); true on success. */
function upig_set( $id, $key, $value ) {
	if ( null === $value ) {
		delete_post_meta( $id, $key );
		return 0 === count( upig_rows( $id, $key ) );
	}
	update_post_meta( $id, $key, $value );
	$now = upig_rows( $id, $key );
	return 1 === count( $now ) && (string) $now[0] === (string) $value;
}

$base = array( 'mode' => $mode, 'run' => isset( $plan['run'] ) ? (string) $plan['run'] : '' );
if ( ! is_array( $plan ) || '' === $base['run'] || ! preg_match( '/^[A-Za-z0-9T_\-]{6,64}$/', $base['run'] ) ) {
	upig_out( $base + array( 'error' => 'plan_live.json missing or without a valid run' ) );
}
$host = strtolower( (string) wp_parse_url( home_url(), PHP_URL_HOST ) );
$host = 0 === strpos( $host, 'www.' ) ? substr( $host, 4 ) : $host;
if ( 'envision-connect.com' !== $plan['site'] || $host !== $plan['site'] || DB_NAME !== $plan['db'] || $wpdb->prefix !== $plan['prefix'] ) {
	upig_out( $base + array( 'error' => 'plan is for another site' ) );
}
if ( ! in_array( $mode, array( 'dry', 'apply', 'readback', 'rollback' ), true ) ) {
	upig_out( $base + array( 'error' => 'unknown mode' ) );
}

if ( 'readback' === $mode ) {
	$live = array();
	foreach ( $plan['rows'] as $row ) {
		$id = (int) $row['id'];
		$g  = upig_rows( $id, $keys['gtin'] );
		$s  = upig_rows( $id, $keys['state'] );
		$u  = upig_rows( $id, $keys['upi'] );
		$live[] = array( 'id' => $id, 'gtin' => count( $g ) ? $g : null, 'state' => count( $s ) ? $s : null, 'upi' => count( $u ) ? $u : null );
	}
	upig_out( $base + array( 'live' => $live ) );
}

if ( '1' !== (string) $wpdb->get_var( "SELECT GET_LOCK('envision_upi_gtin', 0)" ) ) {
	upig_out( $base + array( 'error' => 'another run holds the lock' ) );
}

$c = array( 'rows' => 0, 'not_a_product' => 0, 'duplicate_meta' => 0, 'unchanged' => 0, 'changed' => 0, 'written' => 0,
	'restored' => 0, 'already_prior' => 0, 'skipped_changed_since' => 0, 'failed' => 0 );

if ( 'rollback' === $mode ) {
	$lines = file( $dir . '/journal_in.jsonl', FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES );
	$head  = $lines ? json_decode( $lines[0], true ) : null;
	if ( ! is_array( $head ) || 'header' !== $head['phase'] || $head['site'] !== $plan['site'] || $head['db'] !== $plan['db'] || $head['prefix'] !== $plan['prefix'] ) {
		$wpdb->get_var( "SELECT RELEASE_LOCK('envision_upi_gtin')" );
		upig_out( $base + array( 'error' => 'journal is for another site' ) );
	}
	$intents = array();
	$done    = array();
	$body = array_slice( $lines, 1 );
	$torn = 0;
	foreach ( $body as $i => $ln ) {
		$r = json_decode( $ln, true );
		if ( ! is_array( $r ) || ! isset( $r['phase'] ) ) {
			if ( count( $body ) - 1 === $i ) {
				$torn = 1; // A torn LAST line is an append cut short (failed write or crash): every complete line before it stands.
				continue;
			}
			$wpdb->get_var( "SELECT RELEASE_LOCK('envision_upi_gtin')" );
			upig_out( $base + array( 'error' => 'journal has a malformed line before its end: nothing restored' ) );
		}
		if ( 'intent' === $r['phase'] ) {
			$intents[ (int) $r['id'] ] = $r;
		} elseif ( 'done' === $r['phase'] ) {
			$done[ (int) $r['id'] ] = true;
		}
	}
	foreach ( $intents as $id => $r ) {
		$c['rows']++;
		if ( 'product' !== get_post_type( $id ) ) {
			$c['not_a_product']++; // Rollback touches products only, like apply.
			continue;
		}
		foreach ( $keys as $f => $k ) {
			if ( ! array_key_exists( $f, $r['new'] ) ) {
				continue; // This run never touched the key.
			}
			$now = upig_rows( $id, $k );
			$wrote = $r['new'][ $f ];
			$held  = 1 === count( $now ) ? (string) $now[0] : null;
			$was   = $r['prev'][ $f ];
			if ( count( $now ) <= 1 && $held === ( null === $was ? null : (string) $was ) ) {
				$c['already_prior']++; // Never written (the run stopped between the two keys): nothing to undo.
				continue;
			}
			if ( count( $now ) > 1 || $held !== ( null === $wrote ? null : (string) $wrote ) ) {
				$c['skipped_changed_since']++; // Someone (or a later run) changed it: leave it alone.
				continue;
			}
			if ( upig_set( $id, $k, $r['prev'][ $f ] ) ) {
				$c['restored']++;
			} else {
				$c['failed']++;
			}
		}
	}
	$wpdb->get_var( "SELECT RELEASE_LOCK('envision_upi_gtin')" );
	upig_out( $base + array( 'counts' => $c, 'journal_had_done' => count( $done ), 'journal_torn_tail' => $torn ) );
}

$journal = 'journal_' . $base['run'] . '.jsonl';
$fh      = null;
if ( 'apply' === $mode ) {
	$fh = fopen( $dir . '/' . $journal, 'x' ); // 'x': a run never appends to another run's journal.
	if ( ! $fh ) {
		$wpdb->get_var( "SELECT RELEASE_LOCK('envision_upi_gtin')" );
		upig_out( $base + array( 'error' => 'journal exists or cannot be created' ) );
	}
	if ( ! upig_journal( $fh, array( 'phase' => 'header', 'site' => $plan['site'], 'db' => $plan['db'], 'prefix' => $plan['prefix'], 'run' => $base['run'] ) ) ) {
		$wpdb->get_var( "SELECT RELEASE_LOCK('envision_upi_gtin')" );
		upig_out( $base + array( 'error' => 'journal header could not be written: nothing changed' ) );
	}
}

foreach ( $plan['rows'] as $row ) {
	$c['rows']++;
	$id  = (int) $row['id'];
	$new = array( 'gtin' => (string) $row['gtin14'], 'state' => (string) $row['state'] );
	if ( 'product' !== get_post_type( $id ) ) {
		$c['not_a_product']++;
		continue;
	}
	$active = $keys;
	if ( isset( $row['upi'] ) ) {
		$new['upi'] = '' === (string) $row['upi'] ? null : (string) $row['upi'];
		if ( null !== $new['upi'] && ! preg_match( '/^(GTIN-[0-9]{14}|ASIN-[A-Z]{2}-[A-Z0-9]{10}|MPN-[A-Z0-9]{2}-.+)$/', $new['upi'] ) ) {
			$c['failed']++;
			break;
		}
	} else {
		unset( $active['upi'] );
	}
	$prev = array();
	$dup  = false;
	foreach ( $active as $f => $k ) {
		$now        = upig_rows( $id, $k );
		$dup        = $dup || count( $now ) > 1;
		$prev[ $f ] = count( $now ) ? (string) $now[0] : null;
	}
	if ( $dup ) {
		$c['duplicate_meta']++;
		continue;
	}
	$same = true;
	foreach ( $active as $f => $k ) {
		$same = $same && $prev[ $f ] === $new[ $f ];
	}
	if ( $same ) {
		$c['unchanged']++;
		continue;
	}
	$c['changed']++;
	if ( 'apply' !== $mode ) {
		continue;
	}
	if ( ! upig_journal( $fh, array( 'phase' => 'intent', 'id' => $id, 'prev' => $prev, 'new' => $new ) ) ) {
		$c['failed']++;
		break; // No intent on disk, so this product is not touched.
	}
	$ok = true;
	foreach ( $active as $f => $k ) {
		$ok = $ok && upig_set( $id, $k, $new[ $f ] );
	}
	if ( ! $ok ) {
		$c['failed']++;
		break; // Fail closed: the journal holds every prior value written so far, so rollback can undo the run.
	}
	$c['written']++;
	if ( ! upig_journal( $fh, array( 'phase' => 'done', 'id' => $id ) ) ) {
		$c['failed']++;
		break; // The write happened and its intent is on disk: rollback can still undo it.
	}
}
if ( $fh ) {
	fclose( $fh );
}
$wpdb->get_var( "SELECT RELEASE_LOCK('envision_upi_gtin')" );
upig_out( $base + array( 'counts' => $c, 'journal' => 'apply' === $mode ? $journal : null ) );
