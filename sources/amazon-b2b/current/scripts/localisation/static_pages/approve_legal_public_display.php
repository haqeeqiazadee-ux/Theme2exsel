<?php
/** WP-CLI only: record founder approval of the published review wording and its open gaps. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}

$root = dirname( ABSPATH ) . '/theme2exsel-handover-20260926';
$source_path = $root . '/legal_source.json';
$source = json_decode( (string) file_get_contents( $source_path ), true );
$source_sha = hash_file( 'sha256', $source_path );
$approved_source_sha = '16e48ba013169398457b9061e91dd31257086f1c26bb26b8a9f1e05ad5361921';
$approved_viewer_sha = '05a6e41d66e8e0e3897f0cba079dcB6deaE0d39b5c0eafb57e48b85be05be107';
$slugs = (array) pll_languages_list( array( 'fields' => 'slug' ) );
if ( ! is_array( $source ) || count( $source ) !== 9 || count( $slugs ) !== 31 || $source_sha !== $approved_source_sha ) {
	WP_CLI::error( 'The approved legal source or locale registry has changed.' );
}

$posts = get_posts( array(
	'post_type' => 'page',
	'post_status' => 'publish',
	'numberposts' => -1,
	'meta_key' => '_exsel_legal_review_version',
	'meta_value' => '20260928-v2',
	'suppress_filters' => true,
) );
$seen = array();
foreach ( $posts as $post ) {
	$key = (string) get_post_meta( $post->ID, '_exsel_legal_key', true );
	$slug = (string) pll_get_post_language( $post->ID, 'slug' );
	$identity = $key . '|' . $slug;
	$expected_hash = (string) get_post_meta( $post->ID, '_exsel_legal_public_content_sha256', true );
	if ( ! isset( $source[ $key ] ) || ! in_array( $slug, $slugs, true ) || isset( $seen[ $identity ] )
		|| 'public_review_draft' !== get_post_meta( $post->ID, '_exsel_legal_publication_status', true )
		|| $source_sha !== get_post_meta( $post->ID, '_exsel_legal_source_sha256', true )
		|| ! $expected_hash || ! hash_equals( $expected_hash, hash( 'sha256', $post->post_content ) ) ) {
		WP_CLI::error( 'Published legal page differs from approved copy: ' . $identity );
	}
	$seen[ $identity ] = true;
}
if ( count( $seen ) !== 279 ) {
	WP_CLI::error( 'Expected 279 published legal pages; found ' . count( $seen ) );
}

$approval = array(
	'state' => 'founder_approved_public_display_with_gaps',
	'source_sha256' => $source_sha,
	'viewer_sha256' => strtolower( $approved_viewer_sha ),
	'approved_at_utc' => '2026-09-29',
	'open_gaps' => array(
		'company_registration_number_and_jurisdiction',
		'registered_or_service_address_confirmation',
		'dedicated_privacy_and_legal_contact',
		'third_party_seller_invoice_and_payment_roles',
		'country_specific_legal_schedules_and_translation_review',
	),
	'scope' => 'Public display of the approved review wording; not checkout acceptance or country-by-country legal clearance.',
);
if ( in_array( 'validate-only', $args, true ) ) {
	echo wp_json_encode( array( 'validated' => count( $seen ), 'approval' => $approval, 'writes' => 0 ) ), "\n";
	return;
}

$existing = get_option( 't2x_legal_founder_approval', false );
if ( false !== $existing && $existing !== $approval ) {
	WP_CLI::error( 'An existing approval record differs; inspect it before replacing.' );
}
if ( false === $existing ) {
	$backup_path = $root . '/legal-publication-backups/founder-approval-before-' . gmdate( 'Ymd-His' ) . '.json';
	if ( ! wp_mkdir_p( dirname( $backup_path ) )
		|| false === file_put_contents( $backup_path, wp_json_encode( array( 'previous' => $existing, 'new' => $approval ) ), LOCK_EX ) ) {
		WP_CLI::error( 'Could not record prior approval state.' );
	}
	@chmod( $backup_path, 0600 );
	if ( ! update_option( 't2x_legal_founder_approval', $approval, false ) ) {
		WP_CLI::error( 'Could not save approval state.' );
	}
}
if ( get_option( 't2x_legal_founder_approval', false ) !== $approval ) {
	WP_CLI::error( 'Approval readback failed.' );
}
echo wp_json_encode( array( 'validated' => count( $seen ), 'state' => $approval['state'], 'source_sha256' => $source_sha ) ), "\n";
