<?php
/** WP-CLI only: create linked private Exsel review pages for every configured language. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}
$root = dirname( ABSPATH ) . '/theme2exsel-handover-20260926';
$source_path = $root . '/legal_source.json';
$source = json_decode( (string) file_get_contents( $source_path ), true );
$source_sha = hash_file( 'sha256', $source_path );
if ( ! is_array( $source ) || count( $source ) !== 9 || ! $source_sha ) {
	WP_CLI::error( 'Invalid legal source.' );
}
$slugs = (array) pll_languages_list( array( 'fields' => 'slug' ) );
if ( count( $slugs ) !== 31 || ! in_array( 'en', $slugs, true ) ) {
	WP_CLI::error( 'Unexpected Polylang language registry.' );
}
$drafts = array();
foreach ( $slugs as $slug ) {
	if ( 'en' === $slug ) {
		$drafts[ $slug ] = $source;
		continue;
	}
	$path = $root . '/legal-drafts-v2/' . $slug . '.json';
	if ( ! is_file( $path ) ) {
		WP_CLI::error( 'Missing private legal draft: ' . $slug );
	}
	$draft = json_decode( (string) file_get_contents( $path ), true );
	if ( ! is_array( $draft ) || ( $draft['locale'] ?? '' ) !== $slug ||
		( $draft['source_sha256'] ?? '' ) !== $source_sha ||
		array_keys( (array) ( $draft['pages'] ?? array() ) ) !== array_keys( $source ) ) {
		WP_CLI::error( 'Invalid private legal draft: ' . $slug );
	}
	$drafts[ $slug ] = $draft['pages'];
}

foreach ( $source as $key => $english ) {
	foreach ( $slugs as $slug ) {
		$page = $drafts[ $slug ][ $key ];
		$title = (string) $page['title'];
		$content = (string) $page['content'];
		if ( ! $title || false !== strpos( $title, '<' ) || ! $content || substr_count( $content, '<h2>' ) !== substr_count( $english['content'], '<h2>' ) ) {
			WP_CLI::error( 'Malformed legal page: ' . $slug . '/' . $key );
		}
		$allowed = array( 'h2' => array(), 'p' => array() );
		if ( wp_kses( $content, $allowed ) !== $content ||
			( false !== strpos( $english['content'], 'Exsel AI Inc.' ) && false === strpos( $content, 'Exsel AI Inc.' ) ) ||
			( false !== strpos( $english['content'], 'admin@shop.exsel.ai' ) && false === strpos( $content, 'admin@shop.exsel.ai' ) ) ||
			false !== strpos( $content, 'Qogita' ) ) {
			WP_CLI::error( 'Unsafe or fact-changing legal page: ' . $slug . '/' . $key );
		}
	}
}
if ( in_array( 'validate-only', $args, true ) ) {
	echo wp_json_encode( array( 'validated' => count( $slugs ) * count( $source ), 'source_sha256' => $source_sha, 'writes' => 0 ) ), "\n";
	return;
}

$version = '20260928-v2';
$existing = get_posts( array(
	'post_type' => 'page',
	'post_status' => array( 'draft', 'private', 'publish' ),
	'numberposts' => -1,
	'meta_key' => '_exsel_legal_review_version',
	'meta_value' => $version,
	'suppress_filters' => true,
) );
$index = array();
foreach ( $existing as $post ) {
	$key = (string) get_post_meta( $post->ID, '_exsel_legal_key', true );
	$lang = (string) pll_get_post_language( $post->ID, 'slug' );
	$identity = $key . '|' . $lang;
	if ( isset( $index[ $identity ] ) ) {
		WP_CLI::error( 'Duplicate existing legal review page: ' . $identity );
	}
	$index[ $identity ] = (int) $post->ID;
}

$created = 0;
$updated = 0;
$linked = 0;
foreach ( $source as $key => $english ) {
	$translations = array();
	foreach ( $slugs as $slug ) {
		$page = $drafts[ $slug ][ $key ];
		$title = (string) $page['title'];
		$content = (string) $page['content'];
		if ( ! $title || ! $content || substr_count( $content, '<h2>' ) !== substr_count( $english['content'], '<h2>' ) ) {
			WP_CLI::error( 'Malformed legal page: ' . $slug . '/' . $key );
		}
		$identity = $key . '|' . $slug;
		$data = array(
			'post_type' => 'page',
			'post_status' => 'draft',
			'post_title' => wp_slash( $title ),
			'post_content' => wp_slash( $content ),
			'post_name' => 'exsel-review-' . str_replace( '_', '-', $key ),
			'post_excerpt' => 'Private Exsel legal wording draft; no public effect.',
		);
		if ( isset( $index[ $identity ] ) ) {
			$data['ID'] = $index[ $identity ];
			$id = wp_update_post( $data, true );
			$updated++;
		} else {
			$id = wp_insert_post( $data, true );
			$created++;
		}
		if ( is_wp_error( $id ) || ! $id ) {
			WP_CLI::error( 'Page write failed: ' . $identity );
		}
		pll_set_post_language( $id, $slug );
		update_post_meta( $id, '_exsel_legal_review_version', $version );
		update_post_meta( $id, '_exsel_legal_key', $key );
		update_post_meta( $id, '_exsel_legal_source_sha256', $source_sha );
		$translations[ $slug ] = $id;
	}
	pll_save_post_translations( $translations );
	$linked++;
}
echo wp_json_encode( array( 'version' => $version, 'source_sha256' => $source_sha, 'languages' => count( $slugs ), 'policies' => count( $source ), 'created' => $created, 'updated' => $updated, 'linked_groups' => $linked, 'publications' => 0 ) ), "\n";
