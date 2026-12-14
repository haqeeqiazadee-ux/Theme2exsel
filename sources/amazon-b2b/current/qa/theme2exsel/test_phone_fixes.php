<?php
/**
 * Offline tests for the 2 Dec 2026 phone-size fixes: one "Minimum order" line under the price, the sticky-bar action matching the
 * page, and room under the footer for the Help launcher. Run: php qa/theme2exsel/test_phone_fixes.php
 */
$pass = 0; $fail = 0;
function check( $name, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $name\n"; } }
$root = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/';
$t    = $root . 'theme2exsel/';
$prod = (string) file_get_contents( $t . 'inc/product.php' );

/* --- extract and run the real builder --- */
class WC_Product { public $id; public $moq; function __construct( $i, $m ) { $this->id = $i; $this->moq = $m; } function get_id() { return $this->id; } function get_meta( $k ) { return 'ff_moq' === $k ? $this->moq : ''; } }
function absint( $v ) { return abs( (int) $v ); }
function esc_attr( $v ) { return htmlspecialchars( (string) $v, ENT_QUOTES ); }
function esc_html( $v ) { return htmlspecialchars( (string) $v, ENT_QUOTES ); }
function __( $s ) { return $s; }
function number_format_i18n( $n ) { return number_format( $n ); }
check( 'builder found', 1 === preg_match( '/function theme2exsel_pdp_moq_line\(.*?\n}\n/s', $prod, $m ) );
eval( $m[0] );
$p = new WC_Product( 7, '24' );
$a = theme2exsel_pdp_moq_line( $p, 'v2price__moq bb__note' );
check( 'first call prints the line under the price', '<p class="v2price__moq bb__note">Minimum order: 24</p>' === $a );
check( 'second call for the same product prints nothing (one line per page)', '' === theme2exsel_pdp_moq_line( $p ) );
check( 'another product still prints', '' !== theme2exsel_pdp_moq_line( new WC_Product( 8, 5 ) ) );
check( 'moq 1 prints nothing', '' === theme2exsel_pdp_moq_line( new WC_Product( 9, 1 ) ) );
check( 'moq 0 prints nothing', '' === theme2exsel_pdp_moq_line( new WC_Product( 10, 0 ) ) );
check( 'non-product prints nothing', '' === theme2exsel_pdp_moq_line( null ) );

/* --- wiring --- */
$v2 = (string) file_get_contents( $t . 'inc/pdp-v2.php' );
check( 'price block calls the builder right after the price', false !== strpos( $v2, "theme2exsel_price_view_html( \$view, 'buybox' ) . theme2exsel_pdp_moq_line(" ) );
check( 'priced buy box note goes through the builder', false !== strpos( $prod, "\$html .= theme2exsel_pdp_moq_line( \$product );" ) );
check( 'only the builder and the unpriced (no price block) branch hold the sentence', 2 === substr_count( $prod, 'Minimum order: %s' ) );
$sf = (string) file_get_contents( $root . 'envision-connect/mu-plugins/envision-store-fixes.php' );
check( 'quantity-field note uses the builder when present', false !== strpos( $sf, "function_exists( 'theme2exsel_pdp_moq_line' )" ) );

/* --- sticky bar: action matches the page --- */
check( 'unpriced bar action is Ask for a quote', false !== strpos( $prod, 'Ask for a quote' ) );
check( 'bar thumbnail (44px) is eager, not lazy', false !== strpos( $prod, 'width="44" height="44" loading="eager"' ) && false === strpos( $prod, 'width="44" height="44" loading="lazy"' ) );
check( 'bar has a priced branch and a sign-in branch', false !== strpos( $prod, 'Buy now' ) && false !== strpos( $prod, 'Sign in to buy' ) );

/* --- Help launcher room, in all three stylesheets --- */
foreach ( array( 'assets/css/theme.css', 'assets/css/theme.min.css', 'assets/css/src/theme-extra.css' ) as $f ) {
	$c = (string) file_get_contents( $t . $f );
	check( "footer room rule in $f", false !== strpos( $c, 'body:has(.as-launch) .ft::after{content:"";display:block;height:calc(var(--tap,44px) + 32px + env(safe-area-inset-bottom))}' ) );
}
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
