<?php
/** WP-CLI only: save the three source pages and their metadata outside public_html. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 2 );
}
$target = (string) ( $args[0] ?? '' );
if ( ! $target || ! str_starts_with( $target, dirname( ABSPATH ) . '/theme2exsel-handover-20260926/' ) ) {
	WP_CLI::error( 'Backup path must be in the private theme2exsel handover directory.' );
}
$backup = array();
foreach ( array( 17865, 17866, 135098 ) as $id ) {
	$post = get_post( $id );
	if ( ! $post || 'page' !== $post->post_type ) {
		WP_CLI::error( 'Source page missing: ' . $id );
	}
	$backup[ $id ] = array( 'post' => $post->to_array(), 'meta' => get_post_meta( $id ) );
}
$json = wp_json_encode( $backup, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
if ( false === file_put_contents( $target, $json ) ) {
	WP_CLI::error( 'Backup write failed.' );
}
chmod( $target, 0600 );
echo wp_json_encode( array( 'pages' => count( $backup ), 'sha256' => hash( 'sha256', $json ), 'bytes' => strlen( $json ) ) ), "\n";
