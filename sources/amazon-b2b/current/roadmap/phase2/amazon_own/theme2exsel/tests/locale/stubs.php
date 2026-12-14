<?php
/**
 * The minimal WordPress stub set tests/locale/run.php needs to load inc/locale-registry.php,
 * inc/assistant.php and inc/dmcc-gate.php standalone (no WordPress, no region layer, no
 * Polylang) - deliberately self-contained so this suite runs from inside a packaged theme
 * zip, not only from the source tree (unlike inc/dmcc-tests.php, which the build's own
 * packager runs against prototype/scripts/theme_stubs.php).
 *
 * @package theme2exsel
 */

if ( ! defined( 'ABSPATH' ) ) {
	define( 'ABSPATH', __DIR__ . '/' );
}

if ( ! function_exists( '__' ) ) {
	function __( $s, $d = 'default' ) { // phpcs:ignore
		return $s;
	}
}
if ( ! function_exists( 'esc_html' ) ) {
	function esc_html( $s ) {
		return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' );
	}
}
if ( ! function_exists( 'esc_attr' ) ) {
	function esc_attr( $s ) {
		return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' );
	}
}
if ( ! function_exists( 'esc_url' ) ) {
	function esc_url( $s ) {
		return (string) $s;
	}
}
if ( ! function_exists( 'home_url' ) ) {
	function home_url( $path = '' ) {
		return 'https://example.test' . $path;
	}
}
if ( ! function_exists( 'untrailingslashit' ) ) {
	function untrailingslashit( $value ) {
		return rtrim( $value, '/\\' );
	}
}
if ( ! function_exists( 'wp_unslash' ) ) {
	function wp_unslash( $v ) {
		return $v;
	}
}
if ( ! function_exists( 'add_filter' ) ) {
	function add_filter( $tag, $cb, $prio = 10, $args = 1 ) { // phpcs:ignore
		return true;
	}
}
if ( ! function_exists( 'add_action' ) ) {
	function add_action( $tag, $cb, $prio = 10, $args = 1 ) { // phpcs:ignore
		return true;
	}
}
if ( ! function_exists( 'apply_filters' ) ) {
	function apply_filters( $tag, $value ) { // phpcs:ignore
		return $value;
	}
}
