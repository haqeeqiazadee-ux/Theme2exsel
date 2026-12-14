<?php
/** WP-CLI only: remove review-draft title suffixes after validating approved copy. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}

$handover = dirname( ABSPATH ) . '/theme2exsel-handover-20260926';
$manifest_path = $handover . '/legal_publication_labels_20261010.json';
$manifest = json_decode( (string) file_get_contents( $manifest_path ), true );
$approval = get_option( 't2x_legal_founder_approval', false );
if ( ! is_array( $manifest ) || 279 !== (int) ( $manifest['expected_count'] ?? 0 )
	|| 279 !== count( $manifest['rows'] ?? array() ) || ! is_array( $approval )
	|| 'founder_approved_public_display_with_gaps' !== ( $approval['state'] ?? '' ) ) {
	WP_CLI::error( 'Legal manifest or founder approval is missing.' );
}

$posts = get_posts( array(
	'post_type' => 'page',
	'post_status' => 'publish',
	'numberposts' => -1,
	'meta_key' => '_exsel_legal_review_version',
	'meta_value' => '20260928-v2',
	'suppress_filters' => true,
) );
if ( 279 !== count( $posts ) ) {
	WP_CLI::error( 'Expected 279 published legal pages.' );
}
$by_id = array();
foreach ( $posts as $post ) {
	$by_id[ $post->ID ] = $post;
}

$plan = array();
$wpdb = $GLOBALS['wpdb'];
foreach ( $manifest['rows'] as $row ) {
	$id = (int) ( $row['id'] ?? 0 );
	$post = $by_id[ $id ] ?? null;
	if ( ! $post || isset( $plan[ $id ] )
		|| (string) ( $row['key'] ?? '' ) !== get_post_meta( $id, '_exsel_legal_key', true )
		|| 'public_review_draft' !== get_post_meta( $id, '_exsel_legal_publication_status', true )
		|| ( $approval['source_sha256'] ?? '' ) !== get_post_meta( $id, '_exsel_legal_source_sha256', true ) ) {
		WP_CLI::error( 'Legal page identity or approval drift at ID ' . $id );
	}
	$current_title = html_entity_decode( $post->post_title, ENT_QUOTES | ENT_HTML5, 'UTF-8' );
	$old_title = (string) ( $row['old_title'] ?? '' );
	$new_title = (string) ( $row['new_title'] ?? '' );
	$target_slug = 'exsel-review-' . str_replace( '_', '-', (string) $row['key'] );
	if ( $post->post_name !== $target_slug
		&& ! preg_match( '/^' . preg_quote( $target_slug, '/' ) . '-(?:[2-9]|[1-9][0-9]+)$/', $post->post_name ) ) {
		WP_CLI::error( 'Unexpected localized legal slug at ID ' . $id );
	}
	if ( '' === $new_title || ( $current_title !== $old_title && $current_title !== $new_title ) ) {
		WP_CLI::error( 'Legal title drift at ID ' . $id );
	}
	$stored_hash = (string) get_post_meta( $id, '_exsel_legal_public_content_sha256', true );
	$current_hash = hash( 'sha256', $post->post_content );
	$former_domain_hash = hash( 'sha256', str_replace( 'exsel.shop', 'shop.exsel.ai', $post->post_content ) );
	if ( ! hash_equals( $stored_hash, $current_hash ) && ! hash_equals( $stored_hash, $former_domain_hash ) ) {
		WP_CLI::error( 'Legal body has changed beyond the approved domain migration at ID ' . $id );
	}
	$plan[ $id ] = array(
		'id' => $id,
		'old_title' => $post->post_title,
		'new_title' => $new_title,
		'old_slug' => $post->post_name,
		'new_slug' => $target_slug,
		'old_hash' => $stored_hash,
		'new_hash' => $current_hash,
		'title_change' => $current_title !== $new_title,
		'slug_change' => $post->post_name !== $target_slug,
		'hash_change' => $stored_hash !== $current_hash,
	);
}
if ( 279 !== count( $plan ) ) {
	WP_CLI::error( 'Manifest does not cover every published legal page.' );
}
$titles = count( array_filter( $plan, function ( $row ) { return $row['title_change']; } ) );
$slugs = count( array_filter( $plan, function ( $row ) { return $row['slug_change']; } ) );
$hashes = count( array_filter( $plan, function ( $row ) { return $row['hash_change']; } ) );
if ( ! in_array( 'apply', $args, true ) ) {
	echo wp_json_encode( array( 'validated' => count( $plan ), 'title_changes' => $titles,
		'slug_repairs' => $slugs, 'domain_only_hash_changes' => $hashes, 'writes' => 0 ) ), "\n";
	return;
}

$backup_dir = $handover . '/legal-publication-backups';
if ( ! wp_mkdir_p( $backup_dir ) ) {
	WP_CLI::error( 'Could not create legal backup directory.' );
}
$backup_path = $backup_dir . '/before-label-promotion-' . gmdate( 'Ymd-His' ) . '.json';
if ( false === file_put_contents( $backup_path, wp_json_encode( array_values( $plan ), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ), LOCK_EX ) ) {
	WP_CLI::error( 'Could not save previous legal titles and hashes.' );
}
@chmod( $backup_path, 0600 );
foreach ( $plan as $row ) {
	if ( $row['title_change'] ) {
		$result = wp_update_post( array( 'ID' => $row['id'], 'post_title' => wp_slash( $row['new_title'] ) ), true );
		if ( is_wp_error( $result ) || (int) $result !== $row['id'] ) {
			WP_CLI::error( 'Title update failed at ID ' . $row['id'] . '; restore from ' . $backup_path );
		}
	}
	if ( $row['slug_change'] ) {
		$updated = $wpdb->update( $wpdb->posts, array( 'post_name' => $row['new_slug'] ),
			array( 'ID' => $row['id'] ), array( '%s' ), array( '%d' ) );
		if ( false === $updated ) {
			WP_CLI::error( 'Slug repair failed at ID ' . $row['id'] . '; restore from ' . $backup_path );
		}
		clean_post_cache( $row['id'] );
	}
	if ( $row['hash_change'] ) {
		update_post_meta( $row['id'], '_exsel_legal_public_content_sha256', $row['new_hash'] );
	}
}
foreach ( $plan as $row ) {
	$post = get_post( $row['id'] );
	if ( html_entity_decode( $post->post_title, ENT_QUOTES | ENT_HTML5, 'UTF-8' ) !== $row['new_title']
		|| $post->post_name !== $row['new_slug']
		|| hash( 'sha256', $post->post_content ) !== get_post_meta( $row['id'], '_exsel_legal_public_content_sha256', true ) ) {
		WP_CLI::error( 'Legal readback failed at ID ' . $row['id'] . '; restore from ' . $backup_path );
	}
}
echo wp_json_encode( array( 'validated' => count( $plan ), 'title_changes' => $titles,
	'slug_repairs' => $slugs, 'domain_only_hash_changes' => $hashes, 'backup' => $backup_path ) ), "\n";
