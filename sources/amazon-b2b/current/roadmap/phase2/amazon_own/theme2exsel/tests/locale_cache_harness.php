<?php
/** Verify that catalogue transients cannot cross Polylang language boundaries. */
define( 'ABSPATH', __DIR__ );
define( 'THEME2EXSEL_VERSION', 'test' );
define( 'HOUR_IN_SECONDS', 3600 );
$GLOBALS['test_options']    = array( 'theme2exsel_cache_ver' => 31 );
$GLOBALS['test_transients'] = array();
$GLOBALS['test_language']   = 'en_GB';
function add_action( ...$args ) {}
function add_filter( ...$args ) {}
function get_option( $key, $default = null ) { return $GLOBALS['test_options'][ $key ] ?? $default; }
function update_option( $key, $value, ...$args ) { $GLOBALS['test_options'][ $key ] = $value; }
function get_transient( $key ) { return $GLOBALS['test_transients'][ $key ] ?? false; }
function set_transient( $key, $value, $ttl ) { $GLOBALS['test_transients'][ $key ] = $value; }
function pll_current_language( $format ) { return $GLOBALS['test_language']; }
function get_locale() { return 'en_GB'; }
require dirname( __DIR__ ) . '/inc/setup.php';
$calls = 0;
$build = static function () use ( &$calls ) { ++$calls; return $GLOBALS['test_language']; };
function expect_cache( $actual, $wanted ) { if ( $actual !== $wanted ) { throw new RuntimeException( "Expected {$wanted}, got {$actual}" ); } }
expect_cache( theme2exsel_cached( 'top_departments', $build ), 'en_GB' );
$GLOBALS['test_language'] = 'nl_NL';
expect_cache( theme2exsel_cached( 'top_departments', $build ), 'nl_NL' );
$GLOBALS['test_language'] = 'en_GB';
expect_cache( theme2exsel_cached( 'top_departments', $build ), 'en_GB' );
expect_cache( $calls, 2 );
theme2exsel_cache_bump();
expect_cache( theme2exsel_cached( 'top_departments', $build ), 'en_GB' );
expect_cache( $calls, 3 );
echo "locale cache isolation PASS\n";
