<?php
/**
 * Plugin Name: Envision Unsubscribe
 * Description: One-click unsubscribe for Envision Connect campaign email (S13). The link in each email carries an opaque
 *              token (an HMAC of the recipient's address made on the sender's PC); this site never learns the address.
 *              GET shows a confirm page and changes nothing (mail scanners open links); POST records the token
 *              (RFC 8058 one-click or the confirm button). The sender's PC mirrors the opaque list and matches it locally.
 * Version:     1.1.0
 *
 * Residual risk (accepted, documented): a token cannot be verified here, so anyone can add junk tokens. They match
 * nobody (the key stays on the PC), and are bounded by a per-IP rate limit and a hard cap. "Reply STOP" always works.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_UNSUB_PATH     = '/envision-unsubscribe/';
const ENVISION_UNSUB_PREFIX   = 'envision_unsub_t_';
const ENVISION_UNSUB_MAX      = 50000;
const ENVISION_UNSUB_RATE_MAX = 120; // POSTs per IP per hour.

function envision_unsub_valid_token( $token ): bool {
	return is_string( $token ) && 1 === preg_match( '/^[0-9a-f]{32}$/', $token );
}

function envision_unsub_count(): int {
	global $wpdb;
	return (int) $wpdb->get_var( $wpdb->prepare( "SELECT COUNT(*) FROM {$wpdb->options} WHERE option_name LIKE %s", $wpdb->esc_like( ENVISION_UNSUB_PREFIX ) . '%' ) );
}

/** 'new' | 'exists' | 'full' | 'error'. add_option is atomic, so two simultaneous unsubscribes never lose one. */
function envision_unsub_record( string $token ): string {
	$name = ENVISION_UNSUB_PREFIX . $token;
	if ( false !== get_option( $name, false ) ) {
		return 'exists';
	}
	if ( envision_unsub_count() >= ENVISION_UNSUB_MAX ) {
		return 'full';
	}
	if ( add_option( $name, gmdate( 'Y-m-d\TH:i:s\Z' ), '', 'no' ) ) {
		return 'new';
	}
	// A failed insert is 'exists' only if the row is really there (a simultaneous request won); otherwise it is an error.
	return false !== get_option( $name, false ) ? 'exists' : 'error';
}

function envision_unsub_rate_ok( string $ip ): bool {
	$key   = 'envision_unsub_rl_' . md5( $ip );
	$count = (int) get_transient( $key );
	if ( $count >= ENVISION_UNSUB_RATE_MAX ) {
		return false;
	}
	set_transient( $key, $count + 1, HOUR_IN_SECONDS );
	return true;
}

function envision_unsub_page( string $title, string $inner, int $status ): array {
	$html = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
		. '<meta name="robots" content="noindex,nofollow"><meta name="referrer" content="no-referrer"><title>' . esc_html( $title ) . '</title>'
		. '<style>body{font:16px/1.5 system-ui,sans-serif;margin:0;padding:24px;color:#1a1a1a}main{max-width:32rem;margin:8vh auto}'
		. 'button{font:inherit;padding:.6em 1.2em;border:0;border-radius:6px;background:#1a3a5c;color:#fff;cursor:pointer}</style></head><body><main>'
		. '<h1>' . esc_html( $title ) . '</h1>' . $inner . '</main></body></html>';
	return array( 'status' => $status, 'body' => $html, 'headers' => array( 'Content-Type' => 'text/html; charset=utf-8' ) );
}

/**
 * Pure request handler (no output): returns array( status, body, headers ).
 *
 * @param array<string,mixed> $get  Query string.
 * @param array<string,mixed> $post Form body.
 */
function envision_unsub_handle( string $method, array $get, array $post, string $ip ): array {
	$token = $post['t'] ?? ( $get['t'] ?? '' ); // RFC 8058 one-click posts to the URL, so the token is in the query.
	if ( ! envision_unsub_valid_token( $token ) ) {
		return envision_unsub_page( 'This link is not valid', '<p>The link is incomplete. Reply STOP to any email from us and we will remove you.</p>', 400 );
	}
	$method = strtoupper( $method );
	if ( 'GET' === $method || 'HEAD' === $method ) {
		$form = '<p>Stop emails from Envision Connect to this address?</p><form method="post" action="' . esc_url( ENVISION_UNSUB_PATH ) . '">'
			. '<input type="hidden" name="t" value="' . esc_attr( $token ) . '"><input type="hidden" name="confirm" value="1">'
			. '<button type="submit">Unsubscribe</button></form><p>You can also reply STOP to any of our emails.</p>';
		return envision_unsub_page( 'Unsubscribe', $form, 200 );
	}
	if ( 'POST' !== $method ) {
		$r                       = envision_unsub_page( 'Method not allowed', '<p>Use the Unsubscribe button.</p>', 405 );
		$r['headers']['Allow']   = 'GET, HEAD, POST';
		return $r;
	}
	$one_click = 'One-Click' === ( $post['List-Unsubscribe'] ?? '' );
	if ( ! $one_click && '1' !== ( $post['confirm'] ?? '' ) ) {
		return envision_unsub_page( 'Confirm to unsubscribe', '<p>Open the link from your email and press Unsubscribe.</p>', 400 );
	}
	if ( ! envision_unsub_rate_ok( $ip ) ) {
		$r                         = envision_unsub_page( 'Too many requests', '<p>Please try again later, or reply STOP to any of our emails.</p>', 429 );
		$r['headers']['Retry-After'] = '3600';
		return $r;
	}
	$recorded = envision_unsub_record( $token );
	if ( 'full' === $recorded || 'error' === $recorded ) {
		return envision_unsub_page( 'Please reply STOP', '<p>We could not record this just now. Reply STOP to any of our emails and we will remove you.</p>', 503 );
	}
	return envision_unsub_page( 'You are unsubscribed', '<p>We will not send you further campaign emails. If you were in the middle of an order or a quote, that is not affected.</p>', 200 );
}

function envision_unsub_emit( array $r ): void {
	status_header( $r['status'] );
	nocache_headers();
	header( 'X-Robots-Tag: noindex, nofollow' );
	header( 'Referrer-Policy: no-referrer' );
	foreach ( $r['headers'] as $name => $value ) {
		header( $name . ': ' . $value );
	}
	if ( 'HEAD' !== ( $_SERVER['REQUEST_METHOD'] ?? '' ) ) {
		echo $r['body']; // phpcs:ignore WordPress.Security.EscapeOutput -- built from escaped parts in envision_unsub_page().
	}
	exit;
}

add_action(
	'init',
	static function () {
		$path = (string) wp_parse_url( (string) ( $_SERVER['REQUEST_URI'] ?? '' ), PHP_URL_PATH ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput
		if ( rtrim( $path, '/' ) !== rtrim( ENVISION_UNSUB_PATH, '/' ) ) {
			return;
		}
		if ( ! defined( 'DONOTCACHEPAGE' ) ) {
			define( 'DONOTCACHEPAGE', true );
		}
		$method = (string) ( $_SERVER['REQUEST_METHOD'] ?? 'GET' );
		$ip     = (string) ( $_SERVER['REMOTE_ADDR'] ?? '' );
		envision_unsub_emit( envision_unsub_handle( $method, wp_unslash( $_GET ), wp_unslash( $_POST ), $ip ) ); // phpcs:ignore WordPress.Security.NonceVerification -- the token is the capability.
	},
	0
);

/** Opaque tokens only, for the sender's PC to mirror: { v:1, tokens:[ {t, ts} ] }. */
function envision_unsub_list(): array {
	global $wpdb;
	$rows   = (array) $wpdb->get_results(
		$wpdb->prepare( "SELECT option_name, option_value FROM {$wpdb->options} WHERE option_name LIKE %s ORDER BY option_id ASC LIMIT %d", $wpdb->esc_like( ENVISION_UNSUB_PREFIX ) . '%', ENVISION_UNSUB_MAX ),
		ARRAY_A
	);
	$tokens = array();
	foreach ( $rows as $row ) {
		$token = substr( (string) $row['option_name'], strlen( ENVISION_UNSUB_PREFIX ) );
		if ( envision_unsub_valid_token( $token ) ) {
			$tokens[] = array( 't' => $token, 'ts' => (string) $row['option_value'] );
		}
	}
	return array( 'v' => 1, 'tokens' => $tokens );
}

/**
 * The list is for the sender's PC only. Access needs the sync key in the X-Envision-Sync-Key header (never the URL, which gets logged).
 * Only the SHA-256 of the key lives on the site: ENVISION_UNSUB_SYNC_KEY_SHA256, defined in the separate mu-plugin
 * envision-unsubscribe-key.php (hash only, in the repository). No constant = closed for everyone.
 * 401 = no key sent, 403 = wrong key or the site has no key configured.
 */
function envision_unsub_sync_authorised( $request ) {
	$expected = defined( 'ENVISION_UNSUB_SYNC_KEY_SHA256' ) ? strtolower( (string) ENVISION_UNSUB_SYNC_KEY_SHA256 ) : '';
	if ( 1 !== preg_match( '/^[0-9a-f]{64}$/', $expected ) ) {
		return new WP_Error( 'envision_unsub_closed', 'Not available.', array( 'status' => 403 ) );
	}
	$given = (string) $request->get_header( 'x_envision_sync_key' );
	if ( '' === $given ) {
		return new WP_Error( 'envision_unsub_unauthenticated', 'Authentication required.', array( 'status' => 401 ) );
	}
	if ( ! hash_equals( $expected, hash( 'sha256', $given ) ) ) {
		return new WP_Error( 'envision_unsub_forbidden', 'Forbidden.', array( 'status' => 403 ) );
	}
	return true;
}

add_action(
	'rest_api_init',
	static function () {
		register_rest_route(
			'envision/v1',
			'/unsub-list',
			array(
				'methods'             => 'GET',
				'permission_callback' => 'envision_unsub_sync_authorised',
				'callback'            => static function () {
					$response = new WP_REST_Response( envision_unsub_list() );
					$response->header( 'Cache-Control', 'no-store' );
					return $response;
				},
			)
		);
	}
);
