<?php
/**
 * Write the Media-360 page data built by build_m360_sections.py (run with wp eval-file).
 *
 *   wp eval-file m360_meta_worker.php <dir> [dry-run]
 *
 * <dir>/<ean>.json holds ean, sku, ff_m360 (public sections) and _t2x_m360_staff (staff panel), annotated by upi_publish.py
 * (M10b): product_key and the UPI-decided listing. Per product: take that listing (never a GTIN or SKU lookup; no listing
 * or any refusal writes nothing), record both fields' previous values, write them as JSON, read them back.
 * Nothing else is touched. One JSON receipt line per product on stdout.
 *
 * @package theme2exsel
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit( 1 );
}
$args = isset( $args ) ? $args : array();
$dir  = rtrim( (string) ( $args[0] ?? '' ), '/' );
$dry  = in_array( 'dry-run', $args, true );
if ( ! $dir || ! is_dir( $dir ) ) {
	WP_CLI::error( 'data dir required' );
}

/**
 * M10b (2026-11-30): the product this payload may write, as decided on the PC through the UPI (upi_publish.decide()):
 * never a lookup by GTIN or SKU. Returns the post id to update, or 0 to create (full mode only); throws on every refusal
 * (AMBIGUOUS, CONFLICT, UNKNOWN, INVALID, a missing decision, or a decided listing that is no longer a live product).
 */
function m360_upi_target( $p, $mode ) {
	$u      = ( isset( $p['upi'] ) && is_array( $p['upi'] ) ) ? $p['upi'] : array();
	$status = (string) ( $u['status'] ?? 'MISSING' );
	$reason = (string) ( $u['reason'] ?? '' );
	if ( 'RESOLVED' !== $status || empty( $p['product_key'] ) ) {
		throw new Exception( 'UPI ' . $status . ': ' . ( '' !== $reason ? $reason : 'no resolved product_key' ) . '; nothing written' );
	}
	$action = (string) ( $u['action'] ?? '' );
	if ( 'update' === $action ) {
		$id   = (int) ( $u['post_id'] ?? 0 );
		$post = $id > 0 ? get_post( $id ) : null;
		if ( ! $post || 'product' !== $post->post_type || in_array( $post->post_status, array( 'trash', 'auto-draft' ), true ) ) {
			throw new Exception( 'UPI listing ' . $id . ' is not a live product on this store; nothing written' );
		}
		// the listing must still carry the identity the census read when the UPI decided (Codex M10b r1)
		$now = array( 'sku' => (string) get_post_meta( $id, '_sku', true ), 'stamp' => (string) get_post_meta( $id, 'exsel_universal_id', true ),
			'gtins' => array() );
		foreach ( array( '_global_unique_id', 'ff_ean', 'envision_gtin14', 'exsel_gtin14' ) as $key ) {
			$v = trim( (string) get_post_meta( $id, $key, true ) );
			if ( '' !== $v ) {
				$now['gtins'][ $key ] = $v;
			}
		}
		$then = ( isset( $u['fingerprint'] ) && is_array( $u['fingerprint'] ) ) ? $u['fingerprint'] : null;
		if ( null === $then || (string) ( $then['sku'] ?? '' ) !== $now['sku'] || (string) ( $then['stamp'] ?? '' ) !== $now['stamp']
			|| (array) ( $then['gtins'] ?? array() ) != $now['gtins'] ) {
			throw new Exception( 'UPI listing ' . $id . ' changed identity since the census; nothing written' );
		}
		return $id;
	}
	if ( 'create' === $action && 'full' === $mode ) {
		return 0;
	}
	throw new Exception( 'UPI decision ' . ( '' === $action ? 'missing' : $action ) . ' in ' . $mode . ' mode: ' . $reason . '; nothing written' );
}

foreach ( glob( $dir . '/*.json' ) as $file ) {
	if ( '_' === basename( $file )[0] ) {
		continue;
	}
	$doc = json_decode( (string) file_get_contents( $file ), true );
	$out = array( 'file' => basename( $file ), 'ok' => false );
	try {
		if ( ! is_array( $doc ) || empty( $doc['ean'] ) ) {
			throw new Exception( 'bad payload' );
		}
		$out['ean']         = $doc['ean'];
		$out['product_key'] = $doc['product_key'] ?? null;
		$id                 = m360_upi_target( $doc, 'update-only' );
		$out['id']        = $id;
		$out['permalink'] = get_permalink( $id );
		$out['before']    = array();
		foreach ( array( 'ff_m360', '_t2x_m360_staff' ) as $meta ) {
			$out['before'][ $meta ] = get_post_meta( $id, $meta, true );
			$json = wp_json_encode( $doc[ $meta ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
			if ( ! $dry ) {
				update_post_meta( $id, $meta, wp_slash( $json ) );
				if ( json_decode( (string) get_post_meta( $id, $meta, true ), true ) !== json_decode( $json, true ) ) {
					throw new Exception( $meta . ' did not read back as the JSON written' );
				}
			}
			$out['bytes'][ $meta ] = strlen( $json );
		}
		if ( ! $dry ) {
			clean_post_cache( $id );
		}
		$out['ok'] = true;
	} catch ( Exception $e ) {
		$out['error'] = $e->getMessage();
	}
	echo wp_json_encode( $out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) . "\n";
}
