<?php
/**
 * Offline tests for envc-footer-facts.php (envisionconnect.shop Phase 1): the four Electro demo blocks are switched off with the
 * theme's own filters, the address block carries the company's own address, no phone number and no London address survive,
 * and the file changes nothing else (no extra hooks, no stored state). Stubbed WordPress, no database, no live store.
 * Run: php qa/envisionconnect-shop/test_footer_facts.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );

$fails = 0;
$runs  = 0;
$log   = array();
function check( string $name, bool $ok ): void {
	global $fails, $runs, $log;
	$runs++;
	if ( ! $ok ) {
		$fails++;
		$log[] = "FAIL $name";
	}
}

$GLOBALS['hooks'] = array();
function add_filter( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['hooks'][ $hook ][] = array( $cb, $prio ); return true; }
function add_action( $hook, $cb, $prio = 10, $args = 1 ) { return add_filter( $hook, $cb, $prio, $args ); }
function __return_false() { return false; }
function __return_empty_string() { return ''; }
function apply_qa( $hook, $value ) {
	$list = $GLOBALS['hooks'][ $hook ] ?? array();
	usort( $list, static fn( $a, $b ) => $a[1] <=> $b[1] );
	foreach ( $list as $h ) {
		$value = call_user_func( $h[0], $value );
	}
	return $value;
}

require dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envisionconnect-shop/mu-plugins/envc-footer-facts.php';

// The theme's defaults, as footer.php passes them to the filters.
$demo_phone   = '(800) 8001-8588, (0600) 874 548';
$demo_address = '17 Princess Road, London, Greater London NW1 8JR, UK';

check( 'newsletter band is off', false === apply_qa( 'electro_footer_newsletter', true ) );
check( 'call-us block is off', false === apply_qa( 'electro_footer_call_us', true ) );
check( 'call-us number is empty (the theme shows the block only for a non-empty number)', '' === apply_qa( 'electro_call_us_number', $demo_phone ) );
check( 'social icons are off', false === apply_qa( 'electro_footer_social_icons', true ) );

$addr = (string) apply_qa( 'electro_footer_address_content', $demo_address );
check( 'address block shows the company name', false !== strpos( $addr, 'Envision Connect B.V.' ) );
check( 'address block shows the Rijswijk address', false !== strpos( $addr, 'Campus Seven Cities, Lange Kleiweg 62 B' ) && false !== strpos( $addr, 'Rijswijk, The Netherlands' ) );
check( 'no London demo address survives', false === stripos( $addr, 'London' ) && false === stripos( $addr, 'Princess Road' ) );
check( 'no phone number appears in the address block', 1 !== preg_match( '/\d{3}[\s\-)]*\d{3,}/', $addr ));
check( 'address has no markup (the theme runs nl2br and wp_kses on it)', $addr === strip_tags( $addr ) );

// Only the five documented hooks are used, each once, at priority 99 so they override the theme's own value.
$expected = array( 'electro_footer_newsletter', 'electro_footer_call_us', 'electro_call_us_number', 'electro_footer_social_icons', 'electro_footer_address_content' );
$registered = array_keys( $GLOBALS["hooks"] );
sort( $expected );
sort( $registered );
check( 'exactly the five documented hooks are registered', $registered === $expected );
$one = true;
$p99 = true;
foreach ( $GLOBALS['hooks'] as $list ) {
	$one = $one && 1 === count( $list );
	foreach ( $list as $h ) {
		$p99 = $p99 && 99 === $h[1];
	}
}
check( 'each hook is registered once', $one );
check( 'every hook runs at priority 99', $p99 );

foreach ( $log as $line ) {
	echo $line . "\n";
}
echo ( $fails ? 'FAILED' : 'OK' ) . " ($runs checks, $fails failures)\n";
exit( $fails ? 1 : 0 );
