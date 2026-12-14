<?php
/** WP-CLI only: verify every linked Exsel legal review page is still a draft. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}
$root = dirname( ABSPATH ) . '/theme2exsel-handover-20260926';
$source_path = $root . '/legal_source.json';
$source = json_decode( (string) file_get_contents( $source_path ), true );
$source_sha = hash_file( 'sha256', $source_path );
$slugs = (array) pll_languages_list( array( 'fields' => 'slug' ) );
$posts = get_posts( array(
	'post_type' => 'page', 'post_status' => array( 'draft', 'private', 'publish' ),
	'numberposts' => -1, 'meta_key' => '_exsel_legal_review_version',
	'meta_value' => '20260928-v2', 'suppress_filters' => true,
) );
$index = array();
foreach ( $posts as $post ) {
	$key = (string) get_post_meta( $post->ID, '_exsel_legal_key', true );
	$lang = (string) pll_get_post_language( $post->ID, 'slug' );
	$identity = $key . '|' . $lang;
	if ( isset( $index[ $identity ] ) ) {
		WP_CLI::error( 'Duplicate legal review page: ' . $identity );
	}
	$index[ $identity ] = $post;
}
$checked = 0;
foreach ( $source as $key => $english ) {
	$first = null;
	foreach ( $slugs as $slug ) {
		$identity = $key . '|' . $slug;
		if ( ! isset( $index[ $identity ] ) ) {
			WP_CLI::error( 'Missing legal review page: ' . $identity );
		}
		$post = $index[ $identity ];
		$expected = 'en' === $slug ? $english['content'] : null;
		if ( null === $expected ) {
			$draft = json_decode( (string) file_get_contents( $root . '/legal-drafts-v2/' . $slug . '.json' ), true );
			$expected = $draft['pages'][ $key ]['content'] ?? null;
		}
		if ( 'draft' !== $post->post_status ||
			(string) get_post_meta( $post->ID, '_exsel_legal_source_sha256', true ) !== $source_sha ||
			$post->post_content !== $expected ) {
			WP_CLI::error( 'Status, source or content mismatch: ' . $identity );
		}
		if ( null === $first ) {
			$first = (int) $post->ID;
		}
		$checked++;
	}
	$linked = pll_get_post_translations( $first );
	if ( count( $linked ) !== count( $slugs ) ) {
		WP_CLI::error( 'Incomplete Polylang legal group: ' . $key );
	}
	foreach ( $slugs as $slug ) {
		if ( (int) ( $linked[ $slug ] ?? 0 ) !== (int) $index[ $key . '|' . $slug ]->ID ) {
			WP_CLI::error( 'Polylang mapping mismatch: ' . $key . '/' . $slug );
		}
	}
}
if ( $checked !== count( $source ) * count( $slugs ) || count( $index ) !== $checked ) {
	WP_CLI::error( 'Legal review page count mismatch.' );
}
echo wp_json_encode( array( 'languages' => count( $slugs ), 'policies' => count( $source ), 'draft_pages' => $checked, 'linked_groups' => count( $source ), 'source_sha256' => $source_sha, 'published' => 0 ) ), "\n";
