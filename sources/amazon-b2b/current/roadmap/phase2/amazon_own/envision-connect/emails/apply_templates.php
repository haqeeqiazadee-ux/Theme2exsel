<?php
/**
 * Applies, dumps or restores the Envision Connect email templates (viwec_template posts). Run with wp eval-file.
 *
 *   ENVC_MODE=dump    writes the live templates to ENVC_OUT (default ~/envc_templates_live.json)
 *   ENVC_MODE=apply   backs the live templates up to ENVC_BACKUP, then writes ENVC_IN (from build_email_templates.py)
 *   ENVC_MODE=restore writes an ENVC_IN backup back exactly: subject, status and the raw stored structure
 *
 * Only posts of type viwec_template whose stored type matches the input are touched. Prints one JSON receipt line.
 */

defined( 'ABSPATH' ) || exit;

$envc_mode = getenv( 'ENVC_MODE' ) ?: 'dump';
$envc_home = getenv( 'HOME' );

/** The live templates: id => subject, status, type, structure (decoded JSON). */
function envc_dump_templates() {
	$out = array();
	foreach ( get_posts( array( 'post_type' => 'viwec_template', 'post_status' => 'any', 'numberposts' => -1, 'orderby' => 'ID', 'order' => 'ASC' ) ) as $p ) {
		$raw              = (string) get_post_meta( $p->ID, 'viwec_email_structure', true );
		$out[ $p->ID ] = array(
			'subject'   => $p->post_title,
			'status'    => $p->post_status,
			'type'      => (string) get_post_meta( $p->ID, 'viwec_settings_type', true ),
			'structure' => json_decode( html_entity_decode( $raw, ENT_QUOTES ), true ),
			'raw'       => $raw,
			'raw_sha'   => hash( 'sha256', $raw ),
		);
	}
	return $out;
}

/**
 * Writes one template. The structure is stored the way the plugin stores it: JSON text, then htmlspecialchars with ENT_QUOTES.
 * Apply takes the builder's JSON text as is; restore takes the raw stored value from a backup.
 */
function envc_write_template( $id, $tpl ) {
	$raw = isset( $tpl['raw'] ) ? (string) $tpl['raw'] : htmlspecialchars( (string) ( $tpl['structure_json'] ?? '' ), ENT_QUOTES );
	$json = html_entity_decode( $raw, ENT_QUOTES );
	if ( ! is_array( json_decode( $json, true ) ) ) {
		return 'bad structure';
	}
	// wp_update_post unslashes its input, so the title is slashed first; otherwise a backslash would be lost on restore.
	$res = wp_update_post( wp_slash( array( 'ID' => (int) $id, 'post_title' => (string) $tpl['subject'], 'post_status' => (string) $tpl['status'] ) ), true );
	if ( is_wp_error( $res ) ) {
		return $res->get_error_message();
	}
	update_post_meta( (int) $id, 'viwec_email_structure', wp_slash( $raw ) );
	clean_post_cache( (int) $id );
	$post = get_post( (int) $id );
	if ( ! $post || $post->post_title !== (string) $tpl['subject'] || $post->post_status !== (string) $tpl['status'] ) {
		return 'read-back mismatch: subject or status';
	}
	return (string) get_post_meta( (int) $id, 'viwec_email_structure', true ) === $raw ? 'ok' : 'read-back mismatch: structure';
}

$live = envc_dump_templates();
if ( 'dump' === $envc_mode ) {
	$path = getenv( 'ENVC_OUT' ) ?: $envc_home . '/envc_templates_live.json';
	file_put_contents( $path, wp_json_encode( array( 'templates' => $live ), JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) );
	echo wp_json_encode( array( 'mode' => 'dump', 'templates' => count( $live ), 'out' => $path ) ) . "\n";
	return;
}

$in_path = getenv( 'ENVC_IN' );
$input   = $in_path && is_readable( $in_path ) ? json_decode( file_get_contents( $in_path ), true ) : null;
if ( isset( $input['templates'] ) ) {
	$input = $input['templates'];
}
if ( ! is_array( $input ) || ! $input ) {
	echo wp_json_encode( array( 'mode' => $envc_mode, 'verdict' => 'FAIL', 'detail' => 'ENVC_IN missing or empty' ) ) . "\n";
	return;
}
foreach ( $input as $id => $tpl ) {
	if ( ! isset( $live[ $id ] ) || ( $live[ $id ]['type'] !== ( $tpl['type'] ?? '' ) ) || ( ! isset( $tpl['raw'] ) && ! isset( $tpl['structure_json'] ) ) ) {
		echo wp_json_encode( array( 'mode' => $envc_mode, 'verdict' => 'FAIL', 'detail' => "template $id does not match a live template of the same type" ) ) . "\n";
		return;
	}
}
if ( 'apply' === $envc_mode ) {
	$backup = getenv( 'ENVC_BACKUP' ) ?: $envc_home . '/envc_templates_backup_' . gmdate( 'Ymd\THis\Z' ) . '.json';
	if ( false === file_put_contents( $backup, wp_json_encode( array( 'templates' => $live ), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ) ) ) {
		echo wp_json_encode( array( 'mode' => 'apply', 'verdict' => 'FAIL', 'detail' => 'backup not written' ) ) . "\n";
		return;
	}
} elseif ( 'restore' !== $envc_mode ) {
	echo wp_json_encode( array( 'mode' => $envc_mode, 'verdict' => 'FAIL', 'detail' => 'unknown mode' ) ) . "\n";
	return;
}
$results = array();
foreach ( $input as $id => $tpl ) {
	$results[ $id ] = envc_write_template( $id, $tpl );
}
$ok = count( array_filter( $results, static function ( $r ) { return 'ok' === $r; } ) );
echo wp_json_encode( array( 'mode' => $envc_mode, 'verdict' => $ok === count( $results ) ? 'PASS' : 'FAIL', 'written' => $ok, 'results' => $results, 'backup' => $backup ?? null ) ) . "\n";
