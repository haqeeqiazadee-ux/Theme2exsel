<?php
/** Offline test: the list-row layout shows "Price on enquiry" for a zero-valued price view (Codex backlog PR 236 P2). Run: php qa/theme2exsel/test_row_price_guard.php */
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$t   = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/theme2exsel/inc/';
$pp  = (string) file_get_contents( $t . 'price-presentation.php' );
$tt  = (string) file_get_contents( $t . 'template-tags.php' );
check( 'positive-guard found', 1 === preg_match( '/function theme2exsel_price_view_positive\(.*?\n}\n/s', $pp, $m ) );
eval( $m[0] );
check( 'zero net and gross is no price', false === theme2exsel_price_view_positive( array( 'state' => 'price', 'net' => array( 0 ), 'gross' => array( '0.00' ) ) ) );
check( 'a positive amount is a price', true === theme2exsel_price_view_positive( array( 'state' => 'price', 'net' => array( 0 ), 'gross' => array( 12.5 ) ) ) );
check( 'missing amounts is no price', false === theme2exsel_price_view_positive( array( 'state' => 'price' ) ) );
$needle = "'price' === \$view['state'] && theme2exsel_price_view_positive( \$view ) ) {";
check( 'row price render is behind the guard', false !== strpos( $tt, $needle ) );
check( 'no unguarded listing price_view_html in template-tags', 1 === substr_count( $tt, "theme2exsel_price_view_html( \$view, 'listing' )" ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
