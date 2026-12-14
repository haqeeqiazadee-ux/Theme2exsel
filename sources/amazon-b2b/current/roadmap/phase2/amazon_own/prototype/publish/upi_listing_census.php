<?php
/**
 * Read-only store census for the UPI-first publish decision (migration step M10b, 2026-11-30).
 *
 *   wp eval-file upi_listing_census.php <dir>
 *
 * <dir>/*.json (or <dir>/payloads/*.json) are payloads annotated by upi_publish.annotate(): ean, asin or sku, and
 * upi.universal_ids. For each payload this prints every store product (not trashed) that carries one of its identifiers:
 * a GTIN field spelling of the EAN (leading zeros ignored), the SKU, or the product's store stamp (exsel_universal_id).
 * It reports candidates and their identity meta; it never picks one and writes nothing. The PC resolves each candidate
 * through the UPI (upi.resolve_store_listing) and decides the one listing to update, create or refuse.
 * One JSON line per payload: {"census": true, "ean": ..., "rows": [{id, type, status, sku, stamp, gtins}]}.
 *
 * @package theme2exsel
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit( 1 );
}
$args = isset( $args ) ? $args : array();
$dir  = rtrim( (string) ( $args[0] ?? '' ), '/' );
if ( is_dir( $dir . '/payloads' ) ) {
	$dir .= '/payloads';
}
if ( ! $dir || ! is_dir( $dir ) ) {
	WP_CLI::error( 'payload dir required' );
}

$upi_census_gtin_meta = array( '_global_unique_id', 'ff_ean', 'envision_gtin14', 'exsel_gtin14' );

function upi_census_ids( $sql, $params ) {
	global $wpdb;
	$ids = $wpdb->get_col( $wpdb->prepare( $sql, $params ) );
	if ( '' !== (string) $wpdb->last_error || ! is_array( $ids ) ) {
		// a failed lookup must never read as 'no listing' (that would authorise a create): fail this payload (Codex M10b r1)
		throw new Exception( 'census query failed' );
	}
	return array_map( 'intval', $ids );
}

function upi_census_payload( $p, $gtin_meta ) {
	global $wpdb;
	$ids  = array();
	$base = "SELECT DISTINCT pm.post_id FROM {$wpdb->postmeta} pm JOIN {$wpdb->posts} p ON p.ID = pm.post_id
		WHERE p.post_type IN ( 'product', 'product_variation' ) AND p.post_status NOT IN ( 'trash', 'auto-draft' )";
	// the payload's own GTIN and SKU plus every GTIN and ASIN UPI holds for the product (Codex M10b r2): a listing under
	// another registered identifier is found, never missed and duplicated
	$gtins = array_merge( array( (string) ( $p['ean'] ?? '' ) ), array_map( 'strval', (array) ( $p['upi']['gtins'] ?? array() ) ) );
	$norms = array_values( array_unique( array_filter( array_map( function ( $g ) {
		return ltrim( trim( $g ), '0' );
	}, $gtins ) ) ) );
	if ( $norms ) {
		$in  = implode( ',', array_fill( 0, count( $gtin_meta ), '%s' ) );
		$vin = implode( ',', array_fill( 0, count( $norms ), '%s' ) );
		$ids = array_merge( $ids, upi_census_ids( $base . " AND pm.meta_key IN ( $in ) AND TRIM(LEADING '0' FROM TRIM(pm.meta_value)) IN ( $vin )",
			array_merge( $gtin_meta, $norms ) ) );
	}
	$skus = array_merge( array( (string) ( $p['asin'] ?? '' ), (string) ( $p['sku'] ?? '' ) ), array_map( 'strval', (array) ( $p['upi']['asins'] ?? array() ) ) );
	foreach ( array_unique( array_filter( $skus ) ) as $sku ) {
		$ids = array_merge( $ids, upi_census_ids( $base . " AND pm.meta_key = '_sku' AND pm.meta_value = %s", array( $sku ) ) );
	}
	$stamps = array_values( array_filter( array_map( 'strval', (array) ( $p['upi']['universal_ids'] ?? array() ) ) ) );
	if ( $stamps ) {
		$in  = implode( ',', array_fill( 0, count( $stamps ), '%s' ) );
		$ids = array_merge( $ids, upi_census_ids( $base . " AND pm.meta_key = 'exsel_universal_id' AND pm.meta_value IN ( $in )", $stamps ) );
	}
	$ids  = array_values( array_unique( $ids ) );
	sort( $ids );
	$rows = array();
	foreach ( $ids as $id ) {
		$gtins = array();
		foreach ( $gtin_meta as $key ) {
			$v = trim( (string) get_post_meta( $id, $key, true ) );
			if ( '' !== $v ) {
				$gtins[ $key ] = $v;
			}
		}
		$rows[] = array(
			'id' => $id, 'type' => get_post_type( $id ), 'status' => get_post_status( $id ),
			'sku' => (string) get_post_meta( $id, '_sku', true ), 'stamp' => (string) get_post_meta( $id, 'exsel_universal_id', true ),
			'gtins' => $gtins,
			// Polylang: a listing that is the linked translation of another listing is the SAME product, never a second one
			// (2 Dec 2026, controller). Empty when Polylang is not active.
			'lang' => function_exists( 'pll_get_post_language' ) ? (string) pll_get_post_language( $id ) : '',
			'translations' => function_exists( 'pll_get_post_translations' ) ? array_map( 'intval', (array) pll_get_post_translations( $id ) ) : array(),
		);
	}
	return $rows;
}

$files = glob( $dir . '/*.json' );
sort( $files );
foreach ( $files as $file ) {
	if ( '_' === basename( $file )[0] ) {
		continue;
	}
	$p   = json_decode( (string) file_get_contents( $file ), true );
	$out = array( 'census' => true, 'file' => basename( $file ), 'ean' => (string) ( $p['ean'] ?? '' ) );
	try {
		if ( ! is_array( $p ) || '' === $out['ean'] ) {
			throw new Exception( 'bad payload' );
		}
		$out['rows'] = upi_census_payload( $p, $upi_census_gtin_meta );
	} catch ( Exception $e ) {
		$out['census'] = false;
		$out['error']  = $e->getMessage();
	}
	echo wp_json_encode( $out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) . "\n";
}
