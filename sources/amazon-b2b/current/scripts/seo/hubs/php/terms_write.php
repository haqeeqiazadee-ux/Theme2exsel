<?php
/**
 * Hub copy writer (envision-connect.com only), run by scripts/seo/hubs/hubs.py over StoreLink (wp eval-file).
 * Sets the description of department (product_cat) and brand (product_brand) terms.
 *
 *   dry      read only: per edit, the term id, whether it exists once and whether its description equals the expected old text
 *   apply    journal first, then ONE UPDATE per edit guarded on the description still being the expected old text (compare-and-write)
 *   rollback each journaled description restored only while the term still holds the text this run wrote; nothing is deleted
 *
 * Prints one line, "@@JSON@@{...}".
 */
if ( ! defined( 'ABSPATH' ) ) {
	exit;
}
global $wpdb; // not $args: wp eval-file passes the positional arguments in a local $args

function th_out( array $res ) {
	echo '@@JSON@@' . wp_json_encode( $res );
	exit;
}

/** Append one journal line and flush it; false unless every byte reached the file (no write without its record). */
function th_journal( $fh, array $line ) {
	if ( ! is_resource( $fh ) ) {
		return false;
	}
	$txt = wp_json_encode( $line ) . "\n";
	return strlen( $txt ) === fwrite( $fh, $txt ) && fflush( $fh );
}

/** The current description of the term, or null if the term is not there exactly once. */
function th_current( $wpdb, $term_id, $tx ) {
	$rows = $wpdb->get_col( $wpdb->prepare( "SELECT description FROM {$wpdb->term_taxonomy} WHERE term_id = %d AND taxonomy = %s", (int) $term_id, (string) $tx ) );
	return 1 === count( $rows ) ? (string) $rows[0] : null;
}

/** True when the new text would print: the guide function runs wpautop + wp_kses_post + the theme DMCC gate and prints nothing if the gate changes the text. */
function th_gate_ok( $text ) {
	if ( ! function_exists( 'theme2exsel_dmcc_clean_html' ) ) {
		return false; // no gate to prove against: not provable, not ok
	}
	$html  = wpautop( wp_kses_post( $text ) );
	$clean = theme2exsel_dmcc_clean_html( $html );
	return trim( wp_strip_all_tags( $clean ) ) === trim( wp_strip_all_tags( $html ) );
}

if ( defined( 'TH_LIB_ONLY' ) ) {
	return;
}
$mode = isset( $args[0] ) ? (string) $args[0] : 'dry';
$dir  = __DIR__;
$plan = json_decode( (string) file_get_contents( $dir . '/plan_live.json' ), true );
$base = array( 'mode' => $mode, 'run' => is_array( $plan ) && isset( $plan['run'] ) ? (string) $plan['run'] : '' );
if ( ! is_array( $plan ) || ! preg_match( '/^[A-Za-z0-9T_\-]{6,64}$/', $base['run'] ) || empty( $plan['edits'] ) || ! is_array( $plan['edits'] ) ) {
	th_out( $base + array( 'error' => 'plan_live.json missing, without a valid run or without edits' ) );
}
$host = strtolower( (string) wp_parse_url( home_url(), PHP_URL_HOST ) );
$host = 0 === strpos( $host, 'www.' ) ? substr( $host, 4 ) : $host;
if ( 'envision-connect.com' !== $plan['site'] || $host !== $plan['site'] || DB_NAME !== $plan['db'] || $wpdb->prefix !== $plan['prefix'] ) {
	th_out( $base + array( 'error' => 'plan is for another site' ) );
}
if ( ! in_array( $mode, array( 'dry', 'apply', 'rollback' ), true ) ) {
	th_out( $base + array( 'error' => 'unknown mode' ) );
}
$ok_tx = array( 'product_cat', 'product_brand' );

if ( 'dry' === $mode ) {
	$rows = array();
	foreach ( $plan['edits'] as $e ) {
		$cur    = in_array( $e['tx'], $ok_tx, true ) ? th_current( $wpdb, $e['term_id'], $e['tx'] ) : null;
		$rows[] = array(
			'slug'        => (string) $e['slug'],
			'term_id'     => (int) $e['term_id'],
			'found'       => null !== $cur,
			'matches_old' => null !== $cur && $cur === (string) $e['old'],
			'already_new' => null !== $cur && $cur === (string) $e['new'],
			'gate_ok_new' => th_gate_ok( (string) $e['new'] ),
		);
	}
	th_out( $base + array( 'edits' => $rows ) );
}

$got = $wpdb->get_var( $wpdb->prepare( 'SELECT GET_LOCK(%s, 0)', 'envision_hub_terms' ) );
if ( '1' !== (string) $got ) {
	th_out( $base + array( 'error' => 'another run holds the lock' ) );
}
$release = static function () use ( $wpdb ) {
	$wpdb->query( $wpdb->prepare( 'SELECT RELEASE_LOCK(%s)', 'envision_hub_terms' ) );
};

if ( 'apply' === $mode ) {
	$jpath = $dir . '/journal_' . $plan['run'] . '.jsonl';
	$fh    = @fopen( $jpath, 'x' );
	if ( ! $fh || ! th_journal( $fh, array( 't' => 'header', 'run' => $plan['run'], 'site' => $plan['site'], 'db' => $plan['db'], 'prefix' => $plan['prefix'] ) ) ) {
		$release();
		th_out( $base + array( 'error' => 'journal cannot be created' ) );
	}
	$res = array( 'written' => 0, 'skipped_changed_since' => 0, 'failed' => 0, 'stopped' => '' );
	foreach ( $plan['edits'] as $i => $e ) {
		$cur = in_array( $e['tx'], $ok_tx, true ) ? th_current( $wpdb, $e['term_id'], $e['tx'] ) : null;
		if ( null === $cur || $cur !== (string) $e['old'] ) {
			$res['skipped_changed_since']++;
			continue; // the term is not as read: leave it, carry on with the others
		}
		$intent = array( 't' => 'intent', 'k' => 'term', 'i' => $i, 'tx' => (string) $e['tx'], 'id' => (int) $e['term_id'], 'slug' => (string) $e['slug'], 'prev' => $cur, 'prev_md5' => md5( $cur ), 'new_md5' => md5( (string) $e['new'] ) );
		if ( ! th_journal( $fh, $intent ) ) {
			$res['failed']++;
			$res['stopped'] = 'journal write failed before edit ' . $i . ': nothing further written';
			break;
		}
		$n = $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->term_taxonomy} SET description = %s WHERE term_id = %d AND taxonomy = %s AND MD5(description) = %s", (string) $e['new'], (int) $e['term_id'], (string) $e['tx'], md5( $cur ) ) );
		clean_term_cache( (int) $e['term_id'], (string) $e['tx'] );
		if ( false === $n ) { // a database error is a failure, never a skip: false must not reach the (int) comparisons
			$res['failed']++;
			$res['stopped'] = 'database error on edit ' . $i;
			break;
		}
		if ( 1 === (int) $n ) {
			$res['written']++;
			th_journal( $fh, array( 't' => 'done', 'i' => $i ) );
		} else {
			$res['skipped_changed_since']++;
		}
	}
	fclose( $fh );
	$release();
	th_out( $base + $res + array( 'journal' => basename( $jpath ) ) );
}

// rollback: newest first, each only while the term still holds the text this run wrote
$lines = file( $dir . '/journal_in.jsonl', FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES );
$head  = is_array( $lines ) && $lines ? json_decode( $lines[0], true ) : null;
if ( ! is_array( $head ) || 'header' !== ( $head['t'] ?? '' ) || $head['site'] !== $plan['site'] || $head['db'] !== $plan['db'] || $head['prefix'] !== $plan['prefix'] ) {
	$release();
	th_out( $base + array( 'error' => 'journal missing, or for another site, database or prefix: nothing restored' ) );
}
$cnt = array( 'restored' => 0, 'skipped_changed_since' => 0, 'failed' => 0 );
foreach ( array_reverse( $lines ) as $line ) {
	$j = json_decode( $line, true );
	if ( ! is_array( $j ) || 'intent' !== ( $j['t'] ?? '' ) || 'term' !== ( $j['k'] ?? '' ) || ! in_array( $j['tx'], $ok_tx, true ) ) {
		continue;
	}
	$n = $wpdb->query( $wpdb->prepare( "UPDATE {$wpdb->term_taxonomy} SET description = %s WHERE term_id = %d AND taxonomy = %s AND MD5(description) = %s", (string) $j['prev'], (int) $j['id'], (string) $j['tx'], (string) $j['new_md5'] ) );
	clean_term_cache( (int) $j['id'], (string) $j['tx'] );
	false === $n ? $cnt['failed']++ : ( 0 === (int) $n ? $cnt['skipped_changed_since']++ : $cnt['restored']++ );
}
$release();
th_out( $base + $cnt );
