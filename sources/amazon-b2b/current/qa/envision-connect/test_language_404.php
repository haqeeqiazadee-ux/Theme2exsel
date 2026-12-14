<?php
/**
 * Offline test for envision-language-404.php: the decision rule and the hook wiring (stubbed WordPress, no live store).
 * Run: php qa/envision-connect/test_language_404.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );

$GLOBALS['qa'] = array( 'hooks' => array(), 'lang' => '', 'singular' => false, 'opt' => 0, 'filter' => null, 'status' => null, 'set404' => 0, 'headers' => array() );

function add_action( $hook, $cb, $prio = 10 ) { $GLOBALS['qa']['hooks'][ $hook ][] = array( $cb, $prio ); }
function is_admin() { return false; }
function wp_doing_ajax() { return false; }
function pll_default_language() { return 'en'; }
function get_query_var( $k ) { return $GLOBALS['qa']['lang']; }
function is_singular() { return $GLOBALS['qa']['singular']; }
function get_option( $k ) { return $GLOBALS['qa']['opt']; }
function apply_filters( $tag, $v ) { return null === $GLOBALS['qa']['filter'] ? $v : $GLOBALS['qa']['filter']; }
function status_header( $c ) { $GLOBALS['qa']['status'] = $c; }
function nocache_headers() { $GLOBALS['qa']['headers'][] = 'nocache'; }
class QaQuery { public function set_404() { $GLOBALS['qa']['set404']++; } }
$GLOBALS['wp_query'] = new QaQuery();

require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-language-404.php';

$fails = 0;
$runs  = 0;
function check( string $name, bool $ok ): void {
	global $fails, $runs;
	$runs++;
	if ( ! $ok ) {
		$fails++;
		echo "FAIL $name\n";
	}
}

// Decision rule.
check( 'nl archive dark', true === envision_language_404_applies( 'nl', 'en', false, false ) );
check( 'fr archive dark', true === envision_language_404_applies( 'fr', 'en', false, false ) );
check( 'english untouched', false === envision_language_404_applies( 'en', 'en', false, false ) );
check( 'no language untouched', false === envision_language_404_applies( '', 'en', false, false ) );
check( 'translated single page untouched (Polylang redirects it)', false === envision_language_404_applies( 'nl', 'en', true, false ) );
check( 'launched language untouched', false === envision_language_404_applies( 'nl', 'en', false, true ) );

// Hook: registered once, on template_redirect, first in line (priority 0).
$h = $GLOBALS['qa']['hooks']['template_redirect'] ?? array();
check( 'one template_redirect hook', 1 === count( $h ) );
check( 'priority 0', isset( $h[0] ) && 0 === $h[0][1] );
$run = static function ( string $lang, bool $singular, $opt = 0, $filter = null ): array {
	$GLOBALS['qa'] = array_merge( $GLOBALS['qa'], array( 'lang' => $lang, 'singular' => $singular, 'opt' => $opt, 'filter' => $filter, 'status' => null, 'set404' => 0, 'headers' => array() ) );
	( $GLOBALS['qa']['hooks']['template_redirect'][0][0] )();
	return array( $GLOBALS['qa']['status'], $GLOBALS['qa']['set404'], $GLOBALS['qa']['headers'] );
};
$r = $run( 'nl', false );
check( '/nl/ gets 404 + set_404 + nocache', 404 === $r[0] && 1 === $r[1] && array( 'nocache' ) === $r[2] );
$r = $run( 'en', false );
check( 'english page: no status change', null === $r[0] && 0 === $r[1] );
$r = $run( 'nl', true );
check( 'translated single: no status change', null === $r[0] && 0 === $r[1] );
$r = $run( 'nl', false, 1 );
check( 'launch option on: no 404', null === $r[0] && 0 === $r[1] );
$r = $run( 'nl', false, 0, true );
check( 'launch filter true: no 404', null === $r[0] && 0 === $r[1] );
$r = $run( 'nl', false, 1, false );
check( 'filter false beats option: 404', 404 === $r[0] );

echo $fails ? "$fails of $runs FAILED\n" : "$runs passed\n";
exit( $fails ? 1 : 0 );
