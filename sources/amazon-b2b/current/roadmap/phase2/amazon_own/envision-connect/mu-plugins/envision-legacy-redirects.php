<?php
/**
 * Plugin Name: Envision - Legacy product redirects
 * Description: A retired duplicate product page (set private, never deleted) 301-redirects to the product page that
 *              replaced it. Data driven (controller 2026-12-02): the map lives in ONE option, envision_legacy_redirects
 *              (autoload = no), as {"<legacy slug or id>": <survivor product id>}. Adding a row is a data write, not a deploy.
 *
 * Safety rules (every one has a test in tests/t2x_envision/test_legacy_redirects.py):
 *  - only on a front-end GET/HEAD request that WordPress itself resolved to a 404 (a private page a logged-in editor can
 *    still see is never redirected);
 *  - only when the legacy product exists, is NOT published, and the survivor is a PUBLISHED product (else it falls
 *    through to the normal 404);
 *  - the target is get_permalink( survivor id ): no URL is ever stored or taken from the request, so it cannot be an open redirect;
 *  - loop guard: a survivor that is itself a legacy key, or that is the legacy product, is never followed, and no chain is
 *    followed (one hop only).
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_LEGACY_REDIRECTS_OPTION = 'envision_legacy_redirects';

/**
 * Pure decision: returns the survivor product id to redirect to, or 0 for "do not redirect".
 *
 * @param mixed    $map            raw option value.
 * @param string   $slug           product slug from the request ('' when none).
 * @param int      $pid            ?p= id from the request (0 when none).
 * @param callable $status_of      fn( string $kind, string|int $key ): array{id:int,status:string}|null  (kind 'slug'|'id')
 * @param callable $survivor_ok    fn( int $id ): bool  (published product).
 */
function envision_legacy_redirect_target( $map, $slug, $pid, $status_of, $survivor_ok ) {
	if ( ! is_array( $map ) || ! $map ) {
		return 0;
	}
	$clean = array();
	foreach ( $map as $k => $v ) {
		$k = (string) $k;
		// a survivor id is a positive integer or its canonical decimal string (options may come back either way)
		if ( is_string( $v ) && 1 === preg_match( '/^[1-9][0-9]{0,9}$/', $v ) ) {
			$v = (int) $v;
		}
		if ( '' !== $k && is_int( $v ) && $v > 0 ) {
			$clean[ $k ] = $v;
		}
	}
	$hits = array();
	if ( '' !== $slug && isset( $clean[ $slug ] ) ) {
		$hits[] = array( 'slug', $slug, $clean[ $slug ] );
	}
	if ( $pid > 0 && isset( $clean[ (string) $pid ] ) ) {
		$hits[] = array( 'id', $pid, $clean[ (string) $pid ] );
	}
	if ( ! $hits ) {
		return 0;
	}
	list( $kind, $key, $survivor ) = $hits[0];
	$legacy = call_user_func( $status_of, $kind, $key );
	if ( ! is_array( $legacy ) || empty( $legacy['id'] ) || 'publish' === ( $legacy['status'] ?? '' ) ) {
		return 0; // unknown legacy product, or it is live: never redirect a live page.
	}
	if ( (int) $legacy['id'] === $survivor ) {
		return 0; // points at itself.
	}
	// no chains / loops: the survivor must not itself be a legacy key (by id), nor map back to the legacy product.
	if ( isset( $clean[ (string) $survivor ] ) ) {
		return 0;
	}
	if ( ! call_user_func( $survivor_ok, $survivor ) ) {
		return 0; // survivor not a published product: fall through to 404.
	}
	return $survivor;
}

add_action(
	'template_redirect',
	static function () {
		if ( is_admin() || ! is_404() ) {
			return;
		}
		$method = isset( $_SERVER['REQUEST_METHOD'] ) ? strtoupper( (string) $_SERVER['REQUEST_METHOD'] ) : 'GET'; // phpcs:ignore
		if ( 'GET' !== $method && 'HEAD' !== $method ) {
			return;
		}
		$slug = (string) get_query_var( 'product' );
		$pid  = (int) get_query_var( 'p' );
		if ( '' === $slug && $pid <= 0 ) {
			return;
		}
		global $wpdb;
		$survivor = envision_legacy_redirect_target(
			get_option( ENVISION_LEGACY_REDIRECTS_OPTION, array() ),
			$slug,
			$pid,
			static function ( $kind, $key ) use ( $wpdb ) {
				$row = 'slug' === $kind
					? $wpdb->get_row( $wpdb->prepare( "SELECT ID, post_status FROM {$wpdb->posts} WHERE post_type = 'product' AND post_name = %s LIMIT 1", $key ), ARRAY_A ) // phpcs:ignore
					: $wpdb->get_row( $wpdb->prepare( "SELECT ID, post_status FROM {$wpdb->posts} WHERE post_type = 'product' AND ID = %d LIMIT 1", $key ), ARRAY_A ); // phpcs:ignore
				return $row ? array( 'id' => (int) $row['ID'], 'status' => (string) $row['post_status'] ) : null;
			},
			static function ( $id ) {
				return 'product' === get_post_type( $id ) && 'publish' === get_post_status( $id );
			}
		);
		if ( $survivor <= 0 ) {
			return;
		}
		$target = get_permalink( $survivor );
		if ( ! $target || ! wp_http_validate_url( $target ) ) {
			return;
		}
		header( 'X-Redirect-By: envision-legacy-redirects' );
		wp_safe_redirect( $target, 301 );
		exit;
	},
	1
);
