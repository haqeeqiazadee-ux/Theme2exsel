<?php
/**
 * Stamp identity meta on envision-connect.com products from plan_live.json (staged next to this file).
 *
 * Keys: envision_gtin14, envision_crm_master_id, envision_fms_master_id, envision_asin, envision_identity_basis,
 * envision_identity_stamp - each written only when absent or empty. _global_unique_id (postmeta and
 * wc_product_meta_lookup) is filled only when the plan says so, both are empty, the lookup row exists, and no product
 * holds the same canonical GTIN-14 in either store.
 *
 * Safety: one run at a time (MySQL GET_LOCK); each product is one transaction whose checks are re-read with
 * SELECT ... FOR UPDATE just before writing, every write result is checked, and any failure rolls the product back.
 * Journal journal_<stamp>.jsonl: an "intent" line before the transaction and a "done" line after COMMIT holding the
 * prior state and the written value of every key. rollback_stamp.php undoes only "done" entries.
 * Arg: ARG:dry (default) or ARG:apply.
 */
global $wpdb;
$mode  = isset( $args[0] ) ? $args[0] : 'dry';
$apply = ( 'apply' === $mode );
$dir   = __DIR__;
$plan  = json_decode( file_get_contents( $dir . '/plan_live.json' ), true );
$stamp = gmdate( 'Ymd\THis\Z' );
$tag   = 'identity-stamp-2026-11-12';
$pm    = $wpdb->postmeta;
$look  = $wpdb->prefix . 'wc_product_meta_lookup';
$keys  = array(
	'envision_gtin14'         => 'gtin14',
	'envision_crm_master_id'  => 'crm_master_id',
	'envision_fms_master_id'  => 'fms_master_id',
	'envision_asin'           => 'asin',
	'envision_identity_basis' => 'basis',
);

/** Digits only, left-padded to 14; '' when not 8-14 digits. */
function idstamp_canon( $v ) {
	$d = preg_replace( '/\D/', '', (string) $v );
	return ( strlen( $d ) >= 8 && strlen( $d ) <= 14 ) ? str_pad( $d, 14, '0', STR_PAD_LEFT ) : '';
}

/** Every spelling of one canonical GTIN-14 (leading zeros stripped down to 8 digits). */
function idstamp_spellings( $canon ) {
	$out  = array();
	$core = ltrim( $canon, '0' );
	for ( $n = max( 8, strlen( $core ) ); $n <= 14; $n++ ) { $out[] = str_pad( $core, $n, '0', STR_PAD_LEFT ); }
	return $out;
}

/** Write one complete line and push it to disk; false on any short write. */
function idstamp_journal( $fh, $entry ) {
	$line = wp_json_encode( $entry ) . "\n";
	$len  = strlen( $line );
	for ( $done = 0; $done < $len; $done += $n ) {
		$n = fwrite( $fh, substr( $line, $done ) );
		if ( false === $n || 0 === $n ) { return false; }
	}
	if ( ! fflush( $fh ) ) { return false; }
	if ( function_exists( 'fsync' ) && ! fsync( $fh ) ) { return false; }
	return true;
}

/** Locked read of one meta value: array(present, value). */
function idstamp_meta_locked( $id, $key ) {
	global $wpdb;
	$v = $wpdb->get_col( $wpdb->prepare( "SELECT meta_value FROM {$wpdb->postmeta} WHERE post_id=%d AND meta_key=%s FOR UPDATE", $id, $key ) );
	return array( count( $v ) > 0, count( $v ) ? (string) $v[0] : '' );
}

/** Set one meta value inside the open transaction; true only when exactly the expected rows changed. */
function idstamp_meta_set( $id, $key, $val, $present ) {
	global $wpdb;
	if ( $present ) {
		return false !== $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->postmeta} SET meta_value=%s WHERE post_id=%d AND meta_key=%s AND meta_value=''", $val, $id, $key ) )
			&& $wpdb->rows_affected >= 1;
	}
	return 1 === $wpdb->insert( $wpdb->postmeta, array( 'post_id' => $id, 'meta_key' => $key, 'meta_value' => $val ) );
}

$c = array( 'products' => 0, 'missing_product' => 0, 'committed' => 0, 'meta_written' => 0, 'meta_kept_existing' => 0,
	'gtin_written' => 0, 'gtin_kept_existing' => 0, 'gtin_taken_elsewhere' => 0, 'gtin_no_lookup_row' => 0,
	'gtin_lookup_not_empty' => 0, 'rolled_back' => 0 );
if ( '1' !== (string) $wpdb->get_var( "SELECT GET_LOCK('envision_identity_stamp', 10)" ) ) {
	echo '@@JSON@@' . wp_json_encode( array( 'error' => 'another identity run holds the lock' ) );
	return;
}
$journal = null;
if ( $apply ) {
	$journal = fopen( $dir . "/journal_{$stamp}.jsonl", 'a' );
	if ( ! $journal ) { echo '@@JSON@@' . wp_json_encode( array( 'error' => 'journal not writable' ) ); return; }
}
foreach ( $plan as $row ) {
	$id = (int) $row['id'];
	if ( 'product' !== get_post_type( $id ) ) { $c['missing_product']++; continue; }
	$c['products']++;
	if ( $apply ) {
		if ( ! idstamp_journal( $journal, array( 'phase' => 'intent', 'id' => $id ) ) ) {
			echo '@@JSON@@' . wp_json_encode( array( 'error' => 'journal write failed', 'at' => $id, 'counts' => $c ) );
			break;
		}
		$wpdb->query( 'START TRANSACTION' );
	}
	$done = array( 'phase' => 'done', 'id' => $id, 'run' => $stamp, 'meta' => array(), 'gtin' => null );
	$fail = false;
	$want = array();
	foreach ( $keys as $meta => $field ) {
		if ( isset( $row[ $field ] ) && '' !== (string) $row[ $field ] ) { $want[ $meta ] = (string) $row[ $field ]; }
	}
	foreach ( $want as $meta => $val ) {
		list( $present, $old ) = idstamp_meta_locked( $id, $meta );
		if ( '' !== $old ) {
			if ( $old !== $val ) { $c['meta_kept_existing']++; }
			continue;
		}
		if ( $apply && ! idstamp_meta_set( $id, $meta, $val, $present ) ) { $fail = true; break; }
		$done['meta'][ $meta ] = array( 'prev_present' => $present, 'prev' => $old, 'written' => $val );
	}
	if ( ! $fail && $done['meta'] ) {
		list( $sp, $sv ) = idstamp_meta_locked( $id, 'envision_identity_stamp' );
		if ( '' === $sv ) {
			if ( $apply && ! idstamp_meta_set( $id, 'envision_identity_stamp', $tag, $sp ) ) { $fail = true; }
			$done['meta']['envision_identity_stamp'] = array( 'prev_present' => $sp, 'prev' => $sv, 'written' => $tag );
		}
	}
	if ( ! $fail && ! empty( $row['set_global_unique_id'] ) && ! empty( $row['gtin14'] ) ) {
		$canon = idstamp_canon( $row['gtin14'] );
		$g     = ( '0' === substr( $canon, 0, 1 ) ) ? substr( $canon, 1 ) : $canon;
		$sp    = idstamp_spellings( $canon );
		$ph    = implode( ',', array_fill( 0, count( $sp ), '%s' ) );
		$held  = (int) $wpdb->get_var( $wpdb->prepare( "SELECT COUNT(*) FROM {$pm} WHERE meta_key='_global_unique_id' AND meta_value IN ($ph) AND post_id<>%d FOR UPDATE", array_merge( $sp, array( $id ) ) ) )
			+ (int) $wpdb->get_var( $wpdb->prepare( "SELECT COUNT(*) FROM {$look} WHERE global_unique_id IN ($ph) AND product_id<>%d FOR UPDATE", array_merge( $sp, array( $id ) ) ) );
		list( $gp, $gv ) = idstamp_meta_locked( $id, '_global_unique_id' );
		$lrow = $wpdb->get_row( $wpdb->prepare( "SELECT global_unique_id FROM {$look} WHERE product_id=%d FOR UPDATE", $id ), ARRAY_A );
		if ( '' !== $gv ) {
			$c['gtin_kept_existing']++;
		} elseif ( $held ) {
			$c['gtin_taken_elsewhere']++;
		} elseif ( null === $lrow ) {
			$c['gtin_no_lookup_row']++;
		} elseif ( '' !== (string) $lrow['global_unique_id'] ) {
			$c['gtin_lookup_not_empty']++;
		} else {
			if ( $apply ) {
				$ok = idstamp_meta_set( $id, '_global_unique_id', $g, $gp );
				$lk = $ok ? $wpdb->query( $wpdb->prepare( "UPDATE {$look} SET global_unique_id=%s WHERE product_id=%d AND (global_unique_id='' OR global_unique_id IS NULL)", $g, $id ) ) : false;
				if ( ! $ok || 1 !== $lk ) { $fail = true; }
			}
			$done['gtin'] = array( 'meta_prev_present' => $gp, 'lookup_prev' => $lrow['global_unique_id'], 'written' => $g );
		}
	}
	if ( $apply ) {
		if ( $fail || ! ( $done['meta'] || $done['gtin'] ) ) {
			$wpdb->query( 'ROLLBACK' );
			if ( $fail ) { $c['rolled_back']++; }
			continue;
		}
		if ( false === $wpdb->query( 'COMMIT' ) ) { $c['rolled_back']++; continue; }
		if ( ! idstamp_journal( $journal, $done ) ) {
			echo '@@JSON@@' . wp_json_encode( array( 'error' => 'journal write failed after commit', 'at' => $id, 'counts' => $c ) );
			break;
		}
		clean_post_cache( $id );
		wc_delete_product_transients( $id );
	}
	if ( $done['meta'] || $done['gtin'] ) { $c['committed']++; }
	$c['meta_written'] += count( $done['meta'] );
	if ( $done['gtin'] ) { $c['gtin_written']++; }
}
if ( $journal ) { fclose( $journal ); }
$wpdb->query( "SELECT RELEASE_LOCK('envision_identity_stamp')" );
echo '@@JSON@@' . wp_json_encode( array( 'mode' => $mode, 'stamp' => $stamp, 'counts' => $c ) );
