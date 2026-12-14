<?php
/**
 * Organization facts harness: foundingDate 2026 and 24/7 hours on both contact points; no authorised/partner wording.
 * php envision_seo_org_facts_harness.php <envision-seo.php>   Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function get_theme_mod( $k ) { return 0; }
function wp_get_attachment_image_url( ...$a ) { return ''; }
require $argv[1];

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }

$org = envision_seo_org_facts( array( '@type' => 'Organization' ) );
ok( '2026' === ( $org['foundingDate'] ?? null ), 'foundingDate is 2026' );
ok( 2 === count( $org['contactPoint'] ), 'two contact points' );
foreach ( $org['contactPoint'] as $i => $cp ) {
	$h = $cp['hoursAvailable'] ?? array();
	ok( 'OpeningHoursSpecification' === ( $h['@type'] ?? '' ), "contact point $i has an OpeningHoursSpecification" );
	ok( 7 === count( $h['dayOfWeek'] ?? array() ), "contact point $i is open all seven days" );
	ok( '00:00' === ( $h['opens'] ?? '' ) && '23:59' === ( $h['closes'] ?? '' ), "contact point $i is open 00:00 to 23:59" );
}
ok( ! isset( $org['openingHours'] ) && ! isset( $org['openingHoursSpecification'] ), 'no opening hours property on the Organization itself (not valid there)' );
ok( 'Envision Connect BV' === $org['legalName'] && '+442046467221' === $org['telephone'], 'legal name and UK phone unchanged' );
ok( 1 !== preg_match( '/authori[sz]ed|official|partner|certified reseller/i', json_encode( $org ) ), 'no authorised/official/partner wording in the Organization graph' );
echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
