<?php
/**
 * Offline checks for the Codex-backlog form fixes (GUEST-FORM-02/03, expired message, Meta Lead for a bot).
 * Run: php qa/envision-connect/test_enquiry_form_backlog.php
 */
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$mu   = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/';
$page = (string) file_get_contents( $mu . 'envision-templates/page.php' );
$enq  = (string) file_get_contents( $mu . 'envision-enquiries.php' );
$meta = (string) file_get_contents( $mu . 'envision-meta-pixel.php' );
$nl   = (string) file_get_contents( $mu . 'envision-nl-price.php' );

check( 'trap field renamed in the form', false !== strpos( $page, 'name="envision_hp_ref"' ) && false === strpos( $page, 'name="website"' ) );
check( 'handler and learning log read the same trap helper', false !== strpos( $enq, "const ENVISION_ENQUIRY_TRAP_FIELD = 'envision_hp_ref'" ) && false !== strpos( $nl, 'envision_enquiry_trap_hit()' ) );
check( 'no code still reads $_POST[website]', false === strpos( $enq . $nl, "\$_POST['website']" ) );
check( 'Meta Lead is skipped for a trap hit', false !== strpos( $meta, "empty( \$GLOBALS['envision_enquiry_trap'] )" ) && false !== strpos( $enq, "\$GLOBALS['envision_enquiry_trap'] = true;" ) );
check( 'expired nonce has its own status and message', false !== strpos( $enq, "'enquiry_status', 'expired'" ) && false !== strpos( $page, "'expired' === \$status" ) );

/* Browser patterns (HTML anchors them: ^(?:pattern)$) must agree with the server rules on the same input. */
preg_match( '/id="envision-postcode"[^>]*pattern="([^"]+)"/', $page, $m );
$bp = html_entity_decode( $m[1] ?? '' );
preg_match( '/name="company"[^>]*pattern="([^"]+)"/', $page, $m );
$bc = html_entity_decode( $m[1] ?? '' );
check( 'patterns found', '' !== $bp && '' !== $bc );
$browser_pc = function ( $v ) use ( $bp ) { return (bool) preg_match( '/^(?:' . str_replace( '/', '\/', $bp ) . ')$/', $v ); };
$server_pc  = function ( $v ) { $v = strtoupper( trim( $v ) ); return (bool) preg_match( '/^[A-Z0-9][A-Z0-9 -]{1,11}$/', $v ); };
foreach ( array( 'SW1A 1AA', '1011 AB', 'A1', 'A ', 'A', ' A ', 'EC1-', '  ', '1011  AB', 'AB' ) as $v ) {
	check( "postcode '" . $v . "': browser == server", $browser_pc( $v ) === $server_pc( $v ) );
}
check( "postcode 'A ' is rejected by the browser too (GUEST-FORM-03)", false === $browser_pc( 'A ' ) );
$bc_ok = function ( $v ) use ( $bc ) { return (bool) preg_match( '/^(?:' . str_replace( '/', '\/', $bc ) . ')$/', $v ); };
check( "company '<Acme>' rejected by the browser (the server would empty it)", false === $bc_ok( '<Acme>' ) );
check( 'company "Acme Ltd" accepted', true === $bc_ok( 'Acme Ltd' ) );
check( 'company only spaces rejected', false === $bc_ok( '   ' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
