<?php
/**
 * B24 harness for envision-seo.php: stored descriptions that promise what the Terms do not back are replaced, the generated
 * line is clean, and the retired product FAQ prints nothing. php envision_seo_claims_harness.php <envision-seo.php> <strings.json>
 * <strings.json> = {"bad": [...], "good": [...]}. Prints one line per check and "B24 n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
define( 'DAY_IN_SECONDS', 86400 );
function add_action( ...$a ) {} function add_filter( ...$a ) {} function add_shortcode( ...$a ) {}
function wp_strip_all_tags( $s ) { return strip_tags( (string) $s ); } function absint( $v ) { return abs( (int) $v ); }
function get_post_meta( $id, $k, $s = true ) { return ''; }
function envision_guard_minimum_order( $id ) { return 6; }
class WC_Product { function get_id() { return 7; } function get_name() { return $GLOBALS['t_name'] ?? 'Microsoft Surface Dock'; } function get_sku() { return $GLOBALS['t_sku'] ?? '1661'; } }
// Stand-ins for mbstring where the CLI lacks it (the harness text is ASCII).
foreach ( array( 'mb_strlen' => 'strlen', 'mb_stripos' => 'stripos', 'mb_substr' => 'substr', 'mb_strrpos' => 'strrpos', 'mb_strtolower' => 'strtolower' ) as $mb => $plain ) {
	if ( ! function_exists( $mb ) ) {
		eval( "function $mb( \$a, ...\$r ) { return $plain( \$a, ...\$r ); }" );
	}
}
require $argv[1];
$strings = json_decode( file_get_contents( $argv[2] ), true );

$n = 0;
$fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }

foreach ( $strings['bad'] as $s ) {
	ok( envision_seo_import_boilerplate( $s ), 'replaced: ' . substr( $s, 0, 70 ) );
}
foreach ( $strings['good'] as $s ) {
	ok( ! envision_seo_import_boilerplate( $s ), 'kept: ' . substr( $s, 0, 70 ) );
}
$line = envision_seo_product_description( new WC_Product() );
ok( ! envision_seo_import_boilerplate( $line ), 'generated line is clean: ' . $line );
ok( false !== strpos( $line, 'Delivers across the whole UK and the Netherlands' ), 'generated line says it delivers across the whole UK and the Netherlands' );
// R21: the delivery sentence is never squeezed out of the generated line, whatever the name and part number lengths (Codex PR 678 R1).
foreach ( array( array( str_repeat( 'Dell Ultra Wide Docking Station ', 3 ), 'ABC1234567' ), array( 'X', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123' ), array( str_repeat( 'Samsung Portable SSD ', 5 ), '' ) ) as $case ) {
	$GLOBALS['t_name'] = rtrim( $case[0] );
	$GLOBALS['t_sku']  = $case[1];
	$l = envision_seo_product_description( new WC_Product() );
	ok( false !== strpos( $l, 'Delivers across the whole UK and the Netherlands.' ) && strlen( $l ) <= 155, 'delivery sentence kept within 155 characters: ' . strlen( $l ) . ' ' . substr( $l, 0, 50 ) );
	ok( ! envision_seo_import_boilerplate( $l ), 'long-name line is clean' );
}
unset( $GLOBALS['t_name'], $GLOBALS['t_sku'] );
ob_start();
ec_emit_product_schema();
ok( '' === ob_get_clean(), 'retired product FAQ prints nothing' );

echo "B24 " . ( $n - $fails ) . "/$n\n";
exit( $fails ? 1 : 0 );
