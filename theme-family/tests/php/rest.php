<?php
/**
 * Exercise the bridge REST handlers (real t2xb_rest_submit / t2xb_rest_download) under the
 * stubs. Options JSON argv[1]: boot options plus "calls": [{form, params, nonce, idem}] or
 * "download": token. Prints JSON results.
 */
$GLOBALS['t2x_rest_harness'] = true;
require __DIR__ . '/boot.php';
class WP_REST_Request implements ArrayAccess {
	public $p; public $h; public $f;
	public function __construct( $p, $h, $f = array() ) { $this->p = $p; $this->h = $h; $this->f = $f; }
	public function get_param( $k ) { return $this->p[ $k ] ?? null; }
	public function get_header( $k ) { return $this->h[ $k ] ?? null; }
	public function get_file_params() { return $this->f; }
	public function offsetExists( $o ): bool { return isset( $this->p[ $o ] ); }
	public function offsetGet( $o ): mixed { return $this->p[ $o ] ?? null; }
	public function offsetSet( $o, $v ): void { $this->p[ $o ] = $v; }
	public function offsetUnset( $o ): void { unset( $this->p[ $o ] ); }
}
$GLOBALS['t2x_posts'] = array();
function wp_insert_post( $a, $e = false ) { $id = count( $GLOBALS['t2x_posts'] ) + 100; $GLOBALS['t2x_posts'][ $id ] = $a; return $id; }
function update_post_meta( $id, $k, $v ) { $GLOBALS['t2x_posts'][ $id ]['meta'][ $k ] = $v; return true; }
function get_post_meta( $id, $k, $s = false ) { return $GLOBALS['t2x_posts'][ $id ]['meta'][ $k ] ?? ''; }
function get_post( $id ) { return isset( $GLOBALS['t2x_posts'][ $id ] ) ? (object) array( 'ID' => $id, 'post_type' => $GLOBALS['t2x_posts'][ $id ]['post_type'], 'post_author' => $GLOBALS['t2x_posts'][ $id ]['post_author'] ) : null; }
$out = array();
foreach ( (array) ( $opt['calls'] ?? array() ) as $c ) {
	$req = new WP_REST_Request( array_merge( array( 'form' => $c['form'] ), (array) ( $c['params'] ?? array() ) ), array( 'x_wp_nonce' => $c['nonce'] ?? wp_create_nonce( 'wp_rest' ), 'idempotency_key' => $c['idem'] ?? bin2hex( random_bytes( 16 ) ) ), (array) ( $c['files'] ?? array() ) );
	$res = t2xb_rest_submit( $req );
	$out[] = array( 'status' => $res->status, 'data' => $res->data );
}
if ( isset( $opt['download'] ) ) {
	$res = t2xb_rest_download( new WP_REST_Request( array( 'token' => $opt['download'] ), array() ) );
	$out[] = array( 'status' => $res->status, 'data' => $res->data );
}
if ( ! empty( $opt['mint_token'] ) ) {
	$out[] = array( 'token' => T2XB_Tokens::sign( $opt['mint_token'], t2xb_secret(), (int) ( $opt['ttl'] ?? 900 ), time() + (int) ( $opt['shift'] ?? 0 ) ) );
}
$out[] = array( 'posts' => count( $GLOBALS['t2x_posts'] ) );
echo json_encode( $out );
