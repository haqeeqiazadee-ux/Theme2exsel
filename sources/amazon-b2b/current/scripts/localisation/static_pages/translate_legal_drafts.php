<?php
/** WP-CLI only: use the site's existing DeepL connection to create private legal drafts. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}
$locale = (string) ( $args[0] ?? '' );
$page_filter = (string) ( $args[1] ?? '' );
$configured = (array) pll_languages_list( array( 'fields' => 'slug' ) );
if ( ! in_array( $locale, $configured, true ) || 'en' === $locale ) {
	WP_CLI::error( 'Unknown target locale.' );
}
$source = json_decode( (string) file_get_contents( __DIR__ . '/legal_source.json' ), true );
if ( ! is_array( $source ) || count( $source ) !== 9 ) {
	WP_CLI::error( 'Invalid legal source.' );
}
if ( $page_filter && ! isset( $source[ $page_filter ] ) ) {
	WP_CLI::error( 'Unknown policy page.' );
}
$target_dir = dirname( ABSPATH ) . '/theme2exsel-handover-20260926/legal-drafts-v2';
if ( ! is_dir( $target_dir ) && ! mkdir( $target_dir, 0700, true ) ) {
	WP_CLI::error( 'Cannot create private draft directory.' );
}
$result = array(
	'locale' => $locale,
	'review_state' => in_array( $locale, array( 'en-ie', 'us' ), true ) ? 'source_variant_draft_not_published' : 'machine_draft_not_published',
	'source_sha256' => hash_file( 'sha256', __DIR__ . '/legal_source.json' ),
	'sources' => array(
		'https://www.qogita.com/legal/terms-buyer/',
		'https://www.qogita.com/legal/privacy/',
		'https://www.qogita.com/legal/cookies/',
		'https://help.qogita.com/claims-refunds-returns',
	),
	'pages' => array(),
);
$provider = in_array( $locale, array( 'en-ie', 'us' ), true ) ? null : new AUTOLINGO_Provider_DeepL();
foreach ( $source as $key => $page ) {
	if ( $page_filter && $page_filter !== $key ) {
		continue;
	}
	if ( $provider ) {
		$translated = $provider->translate_batch( array( $page['title'], $page['content'] ), $locale );
		if ( ! is_array( $translated ) || count( $translated ) !== 2 || ! $translated[0] || ! $translated[1] ) {
			WP_CLI::error( 'DeepL draft failed: ' . $locale . '/' . $key );
		}
		$title = (string) $translated[0];
		$body = (string) $translated[1];
	} else {
		$title = (string) $page['title'];
		$body = (string) $page['content'];
		if ( 'us' === $locale ) {
			$body = str_replace( array( 'organisation', 'organisations', 'authorisation', 'recognised' ), array( 'organization', 'organizations', 'authorization', 'recognized' ), $body );
		}
	}
	$result['pages'][ $key ] = array(
		'title' => $title,
		'content' => $body,
		'preserves_email' => false !== strpos( $body, 'admin@shop.exsel.ai' ),
		'preserves_entity' => false !== strpos( $body, 'Exsel AI Inc.' ),
		'headings' => substr_count( $body, '<h2>' ),
	);
}
$target = $target_dir . '/' . $locale . ( $page_filter ? '-' . $page_filter : '' ) . '.json';
$json = wp_json_encode( $result, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT );
if ( false === file_put_contents( $target, $json ) ) {
	WP_CLI::error( 'Private draft write failed.' );
}
chmod( $target, 0600 );
echo wp_json_encode( array( 'locale' => $locale, 'pages' => count( $result['pages'] ), 'bytes' => strlen( $json ), 'sha256' => hash( 'sha256', $json ), 'published' => false ) ), "\n";
