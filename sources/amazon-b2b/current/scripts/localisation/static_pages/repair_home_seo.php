<?php
/** Finish the localized homepage metadata after the backed-up content migration. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) { exit( 2 ); }
if ( 'shop.exsel.ai' !== parse_url( home_url(), PHP_URL_HOST ) ) { WP_CLI::error( 'Wrong WordPress site.' ); }
$backup = dirname( ABSPATH ) . '/theme2exsel-handover-20260926/before-home-content-20260927.json';
if ( ! is_file( $backup ) ) { WP_CLI::error( 'Required pre-migration backup missing.' ); }
$source = (int) get_option( 'page_on_front' );
$about_source = 17865;
$changed = 0;
foreach ( (array) pll_languages_list( array( 'fields' => 'slug' ) ) as $slug ) {
    $id = (int) pll_get_post( $source, $slug );
    $post = $id ? get_post( $id ) : null;
    if ( ! $post || 'Exsel AI' !== $post->post_title || '' !== $post->post_content ) { WP_CLI::error( 'Unexpected home page: ' . $slug ); }
    $about_id = (int) pll_get_post( $about_source, $slug );
    $about = $about_id ? get_post( $about_id ) : null;
    if ( ! $about || ! preg_match( '/<p>(.*?)<\/p>/s', $about->post_content, $match ) ) { WP_CLI::error( 'Missing About description: ' . $slug ); }
    $full = trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $match[1] ) ) );
    $short = mb_substr( $full, 0, 155 );
    if ( mb_strlen( $full ) > 155 ) {
        $cut = mb_strrpos( $short, ' ' );
        if ( false !== $cut && $cut > 110 ) { $short = mb_substr( $short, 0, $cut ); }
    }
    $short = trim( $short );
    if ( mb_strlen( $short ) < 110 ) { WP_CLI::error( 'Short SEO description: ' . $slug ); }
    if ( $short !== trim( $post->post_excerpt ) || $short !== get_post_meta( $id, '_yoast_wpseo_metadesc', true ) ) {
        wp_update_post( array( 'ID' => $id, 'post_excerpt' => $short ) );
        update_post_meta( $id, '_yoast_wpseo_metadesc', $short );
        ++$changed;
    }
}
$uk = get_page_by_path( 'uk', OBJECT, 'page' );
if ( ! $uk || 'en' !== pll_get_post_language( $uk->ID ) ) { WP_CLI::error( 'UK country page missing.' ); }
$source_description = (string) get_post_meta( $source, '_yoast_wpseo_metadesc', true );
wp_update_post( array( 'ID' => $uk->ID, 'post_title' => 'Exsel AI — United Kingdom' ) );
update_post_meta( $uk->ID, '_yoast_wpseo_metadesc', $source_description );
echo wp_json_encode( array( 'trimmed_descriptions' => $changed, 'uk_page' => $uk->ID, 'backup_sha256' => hash_file( 'sha256', $backup ) ) ), "\n";
