<?php
/** WP-CLI only: publish the 31 x 9 explicitly labelled Exsel review drafts. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}
$root = dirname( ABSPATH ) . '/theme2exsel-handover-20260926';
$source_path = $root . '/legal_source.json';
$source = json_decode( (string) file_get_contents( $source_path ), true );
$source_sha = hash_file( 'sha256', $source_path );
$slugs = (array) pll_languages_list( array( 'fields' => 'slug' ) );
if ( ! is_array( $source ) || count( $source ) !== 9 || count( $slugs ) !== 31 || ! in_array( 'en', $slugs, true ) ) {
	WP_CLI::error( 'Unexpected legal source or language registry.' );
}
$posts = get_posts( array(
	'post_type' => 'page',
	'post_status' => array( 'draft', 'publish' ),
	'numberposts' => -1,
	'meta_key' => '_exsel_legal_review_version',
	'meta_value' => '20260928-v2',
	'suppress_filters' => true,
) );
$index = array();
foreach ( $posts as $post ) {
	$key = (string) get_post_meta( $post->ID, '_exsel_legal_key', true );
	$language = (string) pll_get_post_language( $post->ID, 'slug' );
	$identity = $key . '|' . $language;
	if ( isset( $index[ $identity ] ) ) {
		WP_CLI::error( 'Duplicate legal page: ' . $identity );
	}
	$index[ $identity ] = $post;
}
$plan = array();
$english_ids = array();
foreach ( $source as $key => $english ) {
	foreach ( $slugs as $slug ) {
		$identity = $key . '|' . $slug;
		if ( ! isset( $index[ $identity ] ) ) {
			WP_CLI::error( 'Missing legal page: ' . $identity );
		}
		$post = $index[ $identity ];
		$expected = $english['content'];
		if ( 'en' !== $slug ) {
			$draft_path = $root . '/legal-drafts-v2/' . $slug . '.json';
			$draft = json_decode( (string) file_get_contents( $draft_path ), true );
			if ( ! is_array( $draft ) || ( $draft['source_sha256'] ?? '' ) !== $source_sha ) {
				WP_CLI::error( 'Missing or stale translation: ' . $slug );
			}
			$expected = $draft['pages'][ $key ]['content'] ?? '';
		}
		$contact_id = (int) pll_get_post( 17866, $slug );
		$contact = $contact_id ? get_post( $contact_id ) : null;
		if ( ! $contact || 'publish' !== $contact->post_status ) {
			WP_CLI::error( 'No published contact page: ' . $slug );
		}
		$contact_url = get_permalink( $contact_id );
		if ( wp_parse_url( $contact_url, PHP_URL_HOST ) !== wp_parse_url( home_url(), PHP_URL_HOST ) ) {
			WP_CLI::error( 'Unexpected contact host: ' . $slug );
		}
		$public_content = str_replace( 'admin@shop.exsel.ai', esc_url( $contact_url ), $expected );
		$public_hash = hash( 'sha256', $public_content );
		$already_public = 'publish' === $post->post_status
			&& 'public_review_draft' === get_post_meta( $post->ID, '_exsel_legal_publication_status', true )
			&& $post->post_content === $public_content
			&& get_post_meta( $post->ID, '_exsel_legal_public_content_sha256', true ) === $public_hash;
		if ( ! $already_public && ( 'draft' !== $post->post_status || $post->post_content !== $expected ) ) {
			WP_CLI::error( 'Source, status or content drift: ' . $identity );
		}
		if ( get_post_meta( $post->ID, '_exsel_legal_source_sha256', true ) !== $source_sha
			|| ! $public_content || false !== stripos( $public_content, 'Fairfields' )
			|| false !== stripos( $public_content, 'Qogita' )
			|| false !== strpos( $public_content, 'admin@shop.exsel.ai' ) ) {
			WP_CLI::error( 'Unsafe legal content: ' . $identity );
		}
		$plan[] = array( 'id' => (int) $post->ID, 'key' => $key, 'slug' => $slug,
			'original_status' => $post->post_status, 'original_content' => $post->post_content,
			'original_excerpt' => $post->post_excerpt, 'content' => $public_content,
			'hash' => $public_hash, 'already_public' => $already_public );
		if ( 'en' === $slug ) {
			$english_ids[ $key ] = (int) $post->ID;
		}
	}
}
if ( count( $plan ) !== 279 || count( $index ) !== 279 || count( $english_ids ) !== 9 ) {
	WP_CLI::error( 'Legal page count mismatch.' );
}
foreach ( $english_ids as $key => $id ) {
	$translations = pll_get_post_translations( $id );
	if ( count( $translations ) !== 31 ) {
		WP_CLI::error( 'Incomplete translations: ' . $key );
	}
	foreach ( $slugs as $slug ) {
		if ( (int) ( $translations[ $slug ] ?? 0 ) !== (int) $index[ $key . '|' . $slug ]->ID ) {
			WP_CLI::error( 'Translation mapping drift: ' . $key . '/' . $slug );
		}
	}
}
if ( in_array( 'validate-only', $args, true ) ) {
	echo wp_json_encode( array( 'validated' => 279, 'already_public' => count( array_filter( $plan, function ( $row ) { return $row['already_public']; } ) ), 'source_sha256' => $source_sha, 'writes' => 0 ) ), "\n";
	return;
}
$backup_dir = $root . '/legal-publication-backups';
if ( ! wp_mkdir_p( $backup_dir ) ) {
	WP_CLI::error( 'Could not make backup directory.' );
}
$backup_path = $backup_dir . '/before-' . gmdate( 'Ymd-His' ) . '.json';
$backup = array( 'source_sha256' => $source_sha, 'rows' => $plan, 'previous_index' => get_option( 't2x_legal_review_pages', array() ) );
if ( false === file_put_contents( $backup_path, wp_json_encode( $backup, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES ), LOCK_EX ) ) {
	WP_CLI::error( 'Could not write publication backup.' );
}
@chmod( $backup_path, 0600 );
$changed = 0;
foreach ( $plan as $row ) {
	if ( $row['already_public'] ) {
		continue;
	}
	$id = $row['id'];
	update_post_meta( $id, '_exsel_legal_publication_status', 'public_review_draft' );
	update_post_meta( $id, '_exsel_legal_public_content_sha256', $row['hash'] );
	$result = wp_update_post( array( 'ID' => $id, 'post_content' => wp_slash( $row['content'] ),
		'post_excerpt' => '', 'post_status' => 'publish' ), true );
	if ( is_wp_error( $result ) || (int) $result !== $id ) {
		WP_CLI::error( 'Publication failed at ' . $row['key'] . '/' . $row['slug'] . '; restore from ' . $backup_path );
	}
	$changed++;
}
update_option( 't2x_legal_review_pages', $english_ids, false );
foreach ( $plan as $row ) {
	$post = get_post( $row['id'] );
	if ( ! $post || 'publish' !== $post->post_status || $post->post_content !== $row['content']
		|| get_post_meta( $row['id'], '_exsel_legal_public_content_sha256', true ) !== $row['hash'] ) {
		WP_CLI::error( 'Public readback failed at ' . $row['key'] . '/' . $row['slug'] . '; restore from ' . $backup_path );
	}
}
echo wp_json_encode( array( 'published' => count( $plan ), 'changed' => $changed, 'languages' => 31,
	'policies' => 9, 'source_sha256' => $source_sha, 'backup' => $backup_path ) ), "\n";
