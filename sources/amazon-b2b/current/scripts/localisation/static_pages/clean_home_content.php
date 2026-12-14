<?php
/** Replace stale catalogue notices with localized Exsel storefront descriptions. WP-CLI only. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) { exit( 2 ); }
if ( 'shop.exsel.ai' !== parse_url( home_url(), PHP_URL_HOST ) ) { WP_CLI::error( 'Wrong WordPress site.' ); }
$languages = (array) pll_languages_list( array( 'fields' => 'slug' ) );
$home_source = (int) get_option( 'page_on_front' );
$about_source = 17865;
$rows = array();
foreach ( $languages as $language ) {
    $home_id = (int) pll_get_post( $home_source, $language );
    $about_id = (int) pll_get_post( $about_source, $language );
    $home = $home_id ? get_post( $home_id ) : null;
    $about = $about_id ? get_post( $about_id ) : null;
    if ( ! $home || ! $about || 'publish' !== $home->post_status || 'publish' !== $about->post_status ) {
        WP_CLI::error( 'Missing published home/about: ' . $language );
    }
    $picker = strpos( $home->post_content, '<details><summary>Choose a language</summary>' );
    if ( false === $picker ) { WP_CLI::error( 'Unknown home content: ' . $language ); }
    $prefix = trim( wp_strip_all_tags( substr( $home->post_content, 0, $picker ) ) );
    if ( '' !== $prefix && 'The product catalogue is available in English. Browse the English catalogue.' !== $prefix ) {
        WP_CLI::error( 'Unexpected home prefix: ' . $language );
    }
    if ( ! preg_match( '/<p>(.*?)<\/p>/s', $about->post_content, $match ) ) {
        WP_CLI::error( 'No localized About summary: ' . $language );
    }
    $description = trim( preg_replace( '/\s+/', ' ', wp_strip_all_tags( $match[1] ) ) );
    if ( mb_strlen( $description ) < 50 ) { WP_CLI::error( 'Short localized summary: ' . $language ); }
    $rows[] = array(
        'language' => $language, 'id' => $home_id, 'content' => $home->post_content,
        'excerpt' => $home->post_excerpt, 'title' => $home->post_title,
        'yoast_description' => get_post_meta( $home_id, '_yoast_wpseo_metadesc', true ),
        'description' => mb_substr( $description, 0, 155 ),
    );
}
if ( 31 !== count( $rows ) ) { WP_CLI::error( 'Expected 31 homepages.' ); }
$backup = dirname( ABSPATH ) . '/theme2exsel-handover-20260926/before-home-content-20260927.json';
if ( file_exists( $backup ) ) { WP_CLI::error( 'Backup exists; refusing to rerun.' ); }
$json = wp_json_encode( $rows, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT );
if ( false === file_put_contents( $backup, $json ) ) { WP_CLI::error( 'Backup write failed.' ); }
chmod( $backup, 0600 );
$changed = array();
foreach ( $rows as $row ) {
    $updated = wp_update_post( array(
        'ID' => $row['id'], 'post_title' => 'Exsel AI',
        'post_content' => '', 'post_excerpt' => $row['description'],
    ), true );
    if ( is_wp_error( $updated ) ) { WP_CLI::error( 'Home update failed: ' . $row['language'] . ': ' . $updated->get_error_message() ); }
    update_post_meta( $row['id'], '_yoast_wpseo_metadesc', $row['description'] );
    $changed[] = $row['language'];
}
echo wp_json_encode( array( 'changed' => count( $changed ), 'languages' => $changed, 'backup_sha256' => hash_file( 'sha256', $backup ) ) ), "\n";
