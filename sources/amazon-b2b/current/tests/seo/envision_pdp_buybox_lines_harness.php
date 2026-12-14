<?php
/**
 * R47-B: the delivery estimate beside stock and the seller line on a priced lot's buy box (envision-pdp-polish.php).
 * php envision_pdp_buybox_lines_harness.php <envision-pdp-polish.php>   Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
$GLOBALS['filters'] = array();
function add_filter( $tag, $cb, ...$r ) { $GLOBALS['filters'][ $tag ][] = $cb; }
function add_action( ...$a ) {} function add_shortcode( ...$a ) {}
function is_admin() { return false; }
function did_action( $t ) { return 0; }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_url( $u ) { return htmlspecialchars( (string) $u, ENT_QUOTES, 'UTF-8' ); }
$GLOBALS['term3'] = array( 'url' => 'https://envision-connect.com/returns-policy/', 'cite' => 'Terms 7.1 and 7.2' );
function theme2exsel_term( $i ) { return 3 === $i ? $GLOBALS['term3'] : null; }
require $argv[1];
$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }
function run_filter( $html ) { foreach ( $GLOBALS['filters']['theme2exsel_pdp_buybox_html'] ?? array() as $cb ) { $html = $cb( $html, 'PRODUCT' ); } return $html; }
$box = '<aside class="bb" id="buybox"><div class="bb__price">£ 60.43</div><p class="bb__note bb__ship">Free delivery: the price includes delivery.</p><div class="bb__avail">In stock</div><div class="bb__cart">Add to basket</div>'
	. '<table class="bb__rows"><tbody><tr><th scope="row">Sold by</th><td>Envision Connect BV</td></tr><tr><th scope="row">Delivery</th><td>Delivers across the whole UK and the Netherlands</td></tr></tbody></table></aside>';
$out = run_filter( $box );
ok( 1 === count( $GLOBALS['filters']['theme2exsel_pdp_buybox_html'] ?? array() ), 'the filter is registered once' );
ok( false !== strpos( $out, '<div class="bb__avail">In stock</div><p class="bb__eta">Estimated delivery: 1-6 working days, UK mainland</p>' ), 'in-stock priced lot: the estimate sits directly beside the stock line' );
ok( false !== strpos( $out, '<td>Envision Connect BV, an independent reseller. <a href="https://envision-connect.com/returns-policy/">Returns and cancellation terms</a></td>' ), 'seller row: legal name, independent reseller, link to the returns and cancellation terms' );
ok( run_filter( $out ) === $out, 'idempotent: a second pass changes nothing' );
ok( substr_count( $out, 'bb__eta' ) === 1 && substr_count( $out, 'independent reseller' ) === 1, 'one estimate and one reseller statement' );
$on_request = str_replace( '<div class="bb__avail">In stock</div>', '<div class="bb__avail">Availability on request</div>', $box );
ok( false === strpos( run_filter( $on_request ), 'bb__eta' ), 'NEGATIVE CONTROL: an "Availability on request" lot makes no delivery promise' );
$quote = '<aside class="bb" id="buybox"><div class="bb__price"><span>Price on enquiry</span></div><p class="bb__note">Ask for a quote and we reply with trade pricing, availability and lead time.</p>'
	. '<table class="bb__rows"><tbody><tr><th scope="row">Sold by</th><td>Envision Connect BV</td></tr></tbody></table></aside>'; // the theme's real quote-only branch also prints bb__price
ok( run_filter( $quote ) === $quote, 'NEGATIVE CONTROL: the real quote-only box (it prints bb__price too) is returned untouched' );
$GLOBALS['term3'] = null;
$noterm = run_filter( $box );
ok( false !== strpos( $noterm, '<td>Envision Connect BV, an independent reseller.</td>' ) && false === strpos( $noterm, '<a href' ), 'no returns page recorded: the statement stays, no empty or invented link' );
$nosold = str_replace( '<tr><th scope="row">Sold by</th><td>Envision Connect BV</td></tr>', '', $box );
ok( false === strpos( run_filter( $nosold ), 'independent reseller' ), 'no seller row: nothing is invented' );
$xss = str_replace( 'Envision Connect BV', 'A &amp; B BV', $box );
ok( false !== strpos( run_filter( $xss ), 'A &amp; B BV, an independent reseller.' ), 'the seller name is kept exactly as the theme escaped it' );
echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
