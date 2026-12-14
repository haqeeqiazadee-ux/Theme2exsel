<?php
/**
 * Adapters: fixture (labelled preview only), HTTP (proposed contract, unconfigured in this kit)
 * or blocked. Production mode never falls back to fixtures.
 *
 * @package theme2exsel-platform-bridge
 */

defined( 'ABSPATH' ) || exit;

final class T2XB_Adapters {
	/**
	 * Call a contract operation.
	 *
	 * @param string $contract Contract key (config/module-contracts.json).
	 * @param array  $params   Request params.
	 * @param array  $env      site, mode preview|production, fixtures (array), endpoints (contract => url),
	 *                         secret, http (callable url, headers, body, timeout => [code, body] | null), now.
	 * @return array status ok|blocked|error, data, fetched_at, preview
	 */
	public static function call( $contract, $params, $env ) {
		$out = array( 'status' => 'blocked', 'data' => array(), 'fetched_at' => 0, 'preview' => false, 'error' => '' );
		$endpoint = $env['endpoints'][ $contract ] ?? '';
		if ( 'preview' === ( $env['mode'] ?? 'production' ) ) {
			if ( isset( $env['fixtures'][ $contract ] ) && is_array( $env['fixtures'][ $contract ] ) ) {
				$out['status']     = 'ok';
				$out['data']       = $env['fixtures'][ $contract ];
				$out['fetched_at'] = (int) ( $env['fixtures'][ $contract ]['fetched_at'] ?? ( $env['now'] ?? time() ) );
				$out['preview']    = true;
			}
			return $out;
		}
		if ( '' === $endpoint || 0 !== strpos( $endpoint, 'https://' ) || empty( $env['secret'] ) || ! is_callable( $env['http'] ?? null ) ) {
			return $out; // blocked: no configured backend.
		}
		$now  = (int) ( $env['now'] ?? time() );
		$body = json_encode( array( 'schema' => 't2x.contract.v1', 'site' => $env['site'], 'operation' => $contract, 'params' => $params, 'request_id' => $params['request_id'] ?? bin2hex( random_bytes( 16 ) ) ) );
		$headers = array(
			'Content-Type'    => 'application/json',
			'X-T2X-Site'      => $env['site'],
			'X-T2X-Timestamp' => (string) $now,
			'X-T2X-Signature' => hash_hmac( 'sha256', $now . '.' . $body, (string) $env['secret'] ),
		);
		$res = call_user_func( $env['http'], $endpoint, $headers, $body, 5 );
		if ( ! is_array( $res ) || 200 !== (int) ( $res[0] ?? 0 ) ) {
			$out['status'] = 'error';
			$out['error']  = is_array( $res ) ? 'http_' . (int) $res[0] : 'timeout';
			return $out;
		}
		$json = json_decode( (string) $res[1], true );
		if ( ! is_array( $json ) || 't2x.contract.v1' !== ( $json['schema'] ?? '' ) ) {
			$out['status'] = 'error';
			$out['error']  = 'schema_mismatch';
			return $out;
		}
		if ( ( $json['site'] ?? '' ) !== $env['site'] ) {
			$out['status'] = 'error';
			$out['error']  = 'forbidden_site';
			return $out;
		}
		$out['status']     = 'ok';
		$out['data']       = is_array( $json['data'] ?? null ) ? $json['data'] : array();
		$out['fetched_at'] = (int) ( $json['fetched_at'] ?? 0 );
		return $out;
	}
}
