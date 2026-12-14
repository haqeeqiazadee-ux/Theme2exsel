<?php
/** Offline tests for envision-description-clean.php (Codex backlog R2-01, R2-02). Run: php qa/envision-connect/test_description_clean.php */
define( 'ABSPATH', __DIR__ );
function add_filter() {}
function wp_strip_all_tags( $s ) { return trim( strip_tags( (string) $s ) ); }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
require dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-description-clean.php';

$tpl = '<p>The X is a cable, supplied in bulk to EU businesses by Envision Connect at volume discounts.</p><h3>Why buy from Envision Connect</h3><ul><li><strong>Condition:</strong> %s</li><li>Fast UK delivery</li></ul><p><em>Typical use cases: offices.</em></p>';
$r = envision_desc_clean( sprintf( $tpl, 'New' ) );
check( 'New condition goes with the template', '' === $r );
$r = envision_desc_clean( sprintf( $tpl, 'Refurbished' ) );
check( 'Refurbished kept as its own line', '<p><strong>Condition:</strong> Refurbished</p>' === $r );
/* R2-01: template list without a Condition line + a later real list with one: not lifted */
$noCond = '<h3>Why buy from Envision Connect</h3><ul><li>Fast UK delivery</li></ul><h3>Details</h3><ul><li><strong>Condition:</strong> Refurbished</li></ul>';
$r = envision_desc_clean( $noCond );
check( 'R2-01 later real Condition line not duplicated at the top', 0 === strpos( $r, '<h3>Details</h3>' ) && 1 === substr_count( $r, 'Condition:' ) );
/* R2-02: heading is not h2-h4 -> nothing removed for the list, nothing captured */
$h5 = '<p>The X is a cable, supplied in bulk to EU businesses by Envision Connect.</p><h5>Why buy from Envision Connect</h5><ul><li><strong>Condition:</strong> Refurbished</li></ul>';
$r = envision_desc_clean( $h5 );
check( 'R2-02 no duplicate condition when the list stays', 1 === substr_count( $r, 'Condition:' ) );
check( 'non-template text untouched', 'Plain text.' === envision_desc_clean( 'Plain text.' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
