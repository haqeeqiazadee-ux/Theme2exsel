<?php
/** Verify that static-page links stay in the visitor's Polylang language. */
define( 'ABSPATH', __DIR__ );
class Walker_Category {}

$language = 'nl';
$posts = array(
	10 => (object) array( 'ID' => 10, 'post_type' => 'page', 'post_status' => 'publish', 'post_content' => 'Exsel policy' ),
	11 => (object) array( 'ID' => 11, 'post_type' => 'page', 'post_status' => 'publish', 'post_content' => 'Exsel policy' ),
	12 => (object) array( 'ID' => 12, 'post_type' => 'page', 'post_status' => 'draft', 'post_content' => 'Exsel policy' ),
);
$translations = array( 'en' => 10, 'nl' => 11, 'de' => 12 );

function theme2exsel_wc_active() { return true; }
function wc_terms_and_conditions_page_id() { return 10; }
function get_option( $name ) { return 'wp_page_for_privacy_policy' === $name ? 10 : 0; }
function pll_current_language( $field ) { global $language; return $language; }
function pll_get_post( $id, $lang ) { global $translations; return 10 === (int) $id ? ( $translations[ $lang ] ?? 0 ) : 0; }
function get_post( $id ) { global $posts; return $posts[ $id ] ?? null; }
function get_permalink( $id ) { return 'https://example.test/' . (int) $id . '/'; }
function get_page_by_path( $path ) { global $posts; return in_array( $path, array( 'terms-and-conditions', 'about-us' ), true ) ? $posts[10] : null; }

require dirname( __DIR__ ) . '/inc/template-tags.php';

function assert_route( $label, $actual, $expected ) {
	if ( $actual !== $expected ) {
		fwrite( STDERR, "$label: expected $expected, got $actual\n" );
		exit( 1 );
	}
}

assert_route( 'Dutch terms', theme2exsel_route( 'terms' ), 'https://example.test/11/' );
assert_route( 'Dutch privacy', theme2exsel_route( 'privacy' ), 'https://example.test/11/' );
assert_route( 'Dutch about', theme2exsel_route( 'about' ), 'https://example.test/11/' );
$language = 'de';
assert_route( 'Unpublished German terms', theme2exsel_route( 'terms' ), '' );
assert_route( 'Unpublished German about', theme2exsel_route( 'about' ), '' );
$language = 'en';
assert_route( 'English terms', theme2exsel_route( 'terms' ), 'https://example.test/10/' );
$posts[10]->post_content = 'Legacy Fairfields policy';
assert_route( 'Legacy seller policy hidden', theme2exsel_route( 'terms' ), '' );
echo "Localized page routes PASS\n";
