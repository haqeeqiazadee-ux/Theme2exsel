<?php
/**
 * Undo one apply_stamp.php run from its journal (journal.jsonl staged next to this file), newest entry first.
 *
 * Only "done" entries are undone (intent lines without a matching done line were never committed). For each key the
 * current value must still equal what this run wrote; otherwise the key is left alone and reported as a conflict, so a
 * later edit is never destroyed and a second rollback of the same journal changes nothing. Undo restores the exact
 * prior state: the old value if the row existed, else no row; the lookup column gets its exact prior value.
 * Each product is one locked transaction. Arg: ARG:dry (default) or ARG:apply.
 */
global $wpdb;
$mode  = isset( $args[0] ) ? $args[0] : 'dry';
$apply = ( 'apply' === $mode );
$pm    = $wpdb->postmeta;
$look  = $wpdb->prefix . 'wc_product_meta_lookup';
$lines = array_reverse( file( __DIR__ . '/journal.jsonl', FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES ) );
$c     = array( 'entries' => 0, 'keys_restored' => 0, 'gtins_restored' => 0, 'already_undone' => 0, 'conflicts' => 0, 'failed' => 0 );
$conf  = array();
if ( '1' !== (string) $wpdb->get_var( "SELECT GET_LOCK('envision_identity_stamp', 10)" ) ) {
	echo '@@JSON@@' . wp_json_encode( array( 'error' => 'another identity run holds the lock' ) );
	return;
}

/** Locked current value of one key, or null when there is no row. */
function idstamp_rb_get( $id, $key ) {
	global $wpdb;
	$v = $wpdb->get_col( $wpdb->prepare( "SELECT meta_value FROM {$wpdb->postmeta} WHERE post_id=%d AND meta_key=%s FOR UPDATE", $id, $key ) );
	return count( $v ) ? (string) $v[0] : null;
}

/** Put one key back to its prior state; true when the change landed. */
function idstamp_rb_restore( $id, $key, $prev_present, $prev, $written ) {
	global $wpdb;
	if ( $prev_present ) {
		return false !== $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->postmeta} SET meta_value=%s WHERE post_id=%d AND meta_key=%s AND meta_value=%s", $prev, $id, $key, $written ) )
			&& $wpdb->rows_affected >= 1;
	}
	return false !== $wpdb->query( $wpdb->prepare( "DELETE FROM {$wpdb->postmeta} WHERE post_id=%d AND meta_key=%s AND meta_value=%s", $id, $key, $written ) )
		&& $wpdb->rows_affected >= 1;
}

foreach ( $lines as $line ) {
	$e = json_decode( $line, true );
	if ( ! is_array( $e ) || 'done' !== ( isset( $e['phase'] ) ? $e['phase'] : '' ) ) { continue; }
	$id = (int) $e['id'];
	$c['entries']++;
	if ( $apply ) { $wpdb->query( 'START TRANSACTION' ); }
	$fail = false;
	$did  = 0;
	foreach ( $e['meta'] as $key => $m ) {
		$cur = idstamp_rb_get( $id, $key );
		$is_prior = $m['prev_present'] ? ( $cur === (string) $m['prev'] ) : ( null === $cur );
		if ( $is_prior ) { $c['already_undone']++; continue; }
		if ( $cur !== (string) $m['written'] ) { $c['conflicts']++; $conf[] = array( $id, $key ); continue; }
		if ( $apply && ! idstamp_rb_restore( $id, $key, $m['prev_present'], $m['prev'], $m['written'] ) ) { $fail = true; break; }
		$did++;
		$c['keys_restored']++;
	}
	if ( ! $fail && ! empty( $e['gtin'] ) ) {
		$g    = $e['gtin'];
		$cur  = idstamp_rb_get( $id, '_global_unique_id' );
		$lcur = $wpdb->get_var( $wpdb->prepare( "SELECT global_unique_id FROM {$look} WHERE product_id=%d FOR UPDATE", $id ) );
		if ( ( $g['meta_prev_present'] ? '' === $cur : null === $cur ) && (string) $lcur === (string) $g['lookup_prev'] ) {
			$c['already_undone']++;
		} elseif ( $cur !== (string) $g['written'] || (string) $lcur !== (string) $g['written'] ) {
			$c['conflicts']++;
			$conf[] = array( $id, '_global_unique_id' );
		} elseif ( $apply ) {
			$ok = idstamp_rb_restore( $id, '_global_unique_id', $g['meta_prev_present'], '', $g['written'] );
			$lk = $ok ? $wpdb->query( null === $g['lookup_prev']
				? $wpdb->prepare( "UPDATE {$look} SET global_unique_id=NULL WHERE product_id=%d AND global_unique_id=%s", $id, $g['written'] )
				: $wpdb->prepare( "UPDATE {$look} SET global_unique_id=%s WHERE product_id=%d AND global_unique_id=%s", $g['lookup_prev'], $id, $g['written'] ) ) : false;
			if ( ! $ok || 1 !== $lk ) { $fail = true; } else { $did++; $c['gtins_restored']++; }
		} else {
			$c['gtins_restored']++;
		}
	}
	if ( $apply ) {
		if ( $fail ) { $wpdb->query( 'ROLLBACK' ); $c['failed']++; continue; }
		$wpdb->query( 'COMMIT' );
		if ( $did ) { clean_post_cache( $id ); wc_delete_product_transients( $id ); }
	}
}
$wpdb->query( "SELECT RELEASE_LOCK('envision_identity_stamp')" );
echo '@@JSON@@' . wp_json_encode( array( 'mode' => $mode, 'counts' => $c, 'conflicts_sample' => array_slice( $conf, 0, 20 ) ) );
