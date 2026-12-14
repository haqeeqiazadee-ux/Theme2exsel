<?php
/**
 * Price presentation / VAT-number / separator harness (card NL-LOC-THEME-G1-20260925).
 *
 * Run: php roadmap/phase2/amazon_own/theme2exsel/tests/price_presentation_harness.php
 * Loads the REAL region layer (ff-amz-region.php, read-only), inc/customizer.php (which
 * requires inc/price-presentation.php) and inc/checkout-fields.php against minimal WordPress /
 * WooCommerce stubs, then asserts:
 *   - every golden envelope in tests/fixtures/destination_commerce_golden.json renders exactly
 *     its expected price / price_on_enquiry per sku, and the negatives fail closed where the
 *     storefront can see the violation (INV-07, INV-09);
 *   - the three renderings (net_plus_vat, all_inclusive, us_tax_breakdown), listing and buy box;
 *   - the fail-closed paths (prices off, no region layer, tax off, bridge refusal, invalid
 *     bridge offer, destination mismatch);
 *   - the four locale separator formats and the registry filter;
 *   - the storefront's presentation-rule copy == contract == region layer;
 *   - per-country VAT-number validators, the checkout validation hook and the VIES filter.
 * Prints one line per assertion group and a final "RESULT passed/total"; exit 1 on any failure.
 *
 * @package theme2exsel
 */

error_reporting( E_ALL );
ini_set( 'display_errors', '1' );
define( 'ABSPATH', __DIR__ . '/' );

$T2X_THEME = dirname( __DIR__ );
$T2X_REPO  = dirname( $T2X_THEME, 4 );

/* ------------------------------------------------------------------ stubs -- */
$GLOBALS['t2x_hooks']   = array();
$GLOBALS['t2x_mods']    = array( 't2x_show_prices' => true );
$GLOBALS['t2x_options'] = array( 'date_format' => 'j F Y' );
$GLOBALS['t2x_tax']     = true;
$GLOBALS['t2x_locale']  = 'nl_NL';

function add_filter( $tag, $cb, $prio = 10, $n = 1 ) {
	$GLOBALS['t2x_hooks'][ $tag ][ $prio ][] = array( $cb, $n );
	return true;
}
function add_action( $tag, $cb, $prio = 10, $n = 1 ) {
	return add_filter( $tag, $cb, $prio, $n );
}
function has_action( $tag, $cb = false ) {
	return ! empty( $GLOBALS['t2x_hooks'][ $tag ] );
}
function do_action( $tag, ...$args ) {}
function did_action( $tag ) {
	return 'init' === $tag ? 1 : 0;
}
function apply_filters( $tag, $value, ...$args ) {
	if ( empty( $GLOBALS['t2x_hooks'][ $tag ] ) ) {
		return $value;
	}
	$hooks = $GLOBALS['t2x_hooks'][ $tag ];
	ksort( $hooks );
	foreach ( $hooks as $list ) {
		foreach ( $list as $h ) {
			$value = call_user_func_array( $h[0], array_slice( array_merge( array( $value ), $args ), 0, max( 1, $h[1] ) ) );
		}
	}
	return $value;
}
function t2x_on( $tag, $cb, $n = 1 ) {
	add_filter( $tag, $cb, 50, $n );
}
function t2x_off( $tag ) {
	foreach ( array_keys( $GLOBALS['t2x_hooks'][ $tag ] ?? array() ) as $prio ) {
		if ( 50 === $prio ) {
			unset( $GLOBALS['t2x_hooks'][ $tag ][ $prio ] );
		}
	}
}
function __( $s, $d = 'default' ) { return $s; }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_attr( $s ) { return esc_html( $s ); }
function esc_html__( $s, $d = 'default' ) { return esc_html( $s ); }
function esc_url( $u, $p = null ) { return (string) $u; }
function wp_unslash( $v ) { return $v; }
function sanitize_text_field( $s ) { return trim( (string) $s ); }
function sanitize_key( $k ) { return strtolower( preg_replace( '/[^a-z0-9_\-]/i', '', (string) $k ) ); }
function wp_json_encode( $v, $f = 0 ) { return json_encode( $v, $f ); }
function home_url( $p = '' ) { return 'https://shop.test' . $p; }
function admin_url( $p = '' ) { return 'https://shop.test/wp-admin/' . $p; }
function is_admin() { return false; }
function wp_doing_ajax() { return false; }
function wp_doing_cron() { return false; }
function is_ssl() { return true; }
function is_user_logged_in() { return false; }
function get_current_user_id() { return 0; }
function get_user_meta( $id, $k = '', $s = false ) { return ''; }
function get_theme_mod( $k, $d = false ) { return array_key_exists( $k, $GLOBALS['t2x_mods'] ) ? $GLOBALS['t2x_mods'][ $k ] : $d; }
function get_option( $k, $d = false ) { return array_key_exists( $k, $GLOBALS['t2x_options'] ) ? $GLOBALS['t2x_options'][ $k ] : $d; }
function update_option( $k, $v, $a = null ) { $GLOBALS['t2x_options'][ $k ] = $v; return true; }
function delete_option( $k ) { unset( $GLOBALS['t2x_options'][ $k ] ); return true; }
function determine_locale() { return $GLOBALS['t2x_locale']; }
class WP_Error {
	public $errors = array();
	public function add( $code, $message, $data = '' ) { $this->errors[ $code ][] = $message; }
}
function is_wp_error( $x ) { return $x instanceof WP_Error; }

// WooCommerce.
function wc_tax_enabled() { return $GLOBALS['t2x_tax']; }
function get_woocommerce_currency() { return 'EUR'; }
function get_woocommerce_currency_symbol( $c = '' ) {
	$map = array(
		'EUR' => '€', 'GBP' => '£', 'USD' => '$', 'PLN' => 'zł', 'CZK' => 'Kč',
		'HUF' => 'Ft', 'RON' => 'RON', 'SEK' => 'kr', 'DKK' => 'kr.', 'CHF' => 'CHF', 'NOK' => 'kr',
	);
	return $map[ $c ] ?? $c;
}
function wc_get_price_decimals() { return 2; }
function wc_price( $price, $args = array() ) {
	// WooCommerce 9 wc_price(): defaults from the store settings (here '.', ',', left), then the
	// wc_price_args filter, number_format, price_format sprintf.
	$args  = apply_filters(
		'wc_price_args',
		array_merge(
			array( 'currency' => '', 'decimal_separator' => '.', 'thousand_separator' => ',', 'decimals' => 2, 'price_format' => '%1$s%2$s' ),
			$args
		)
	);
	$neg   = $price < 0;
	$num   = number_format( abs( (float) $price ), $args['decimals'], $args['decimal_separator'], $args['thousand_separator'] );
	$fmt   = ( $neg ? '-' : '' ) . sprintf( $args['price_format'], '<span class="woocommerce-Price-currencySymbol">' . get_woocommerce_currency_symbol( $args['currency'] ?: get_woocommerce_currency() ) . '</span>', $num );
	return '<span class="woocommerce-Price-amount amount"><bdi>' . $fmt . '</bdi></span>';
}
class WC_Product {
	public $id; public $type; public $net; public $gross; public $children;
	public function __construct( $id, $net, $gross, $type = 'simple', $children = array() ) {
		$this->id = $id; $this->net = $net; $this->gross = $gross; $this->type = $type; $this->children = $children;
	}
	public function is_type( $t ) { return $t === $this->type; }
	public function get_children() { return $this->children; }
	public function get_price() { return null === $this->net ? '' : (string) $this->net; }
}
$GLOBALS['t2x_products'] = array();
function wc_get_product( $id ) { return $GLOBALS['t2x_products'][ $id ] ?? false; }
function wc_get_price_excluding_tax( $p ) { return $p->net; }
function wc_get_price_including_tax( $p ) { return $p->gross; }
class T2X_Countries { public $countries = array( 'NL' => 'Netherlands', 'GB' => 'United Kingdom (UK)', 'DE' => 'Germany', 'NO' => 'Norway' ); }
class T2X_WC { public $countries; public function __construct() { $this->countries = new T2X_Countries(); } }
function WC() { static $wc = null; if ( null === $wc ) { $wc = new T2X_WC(); } return $wc; }

$_SERVER = array( 'REQUEST_METHOD' => 'GET', 'HTTP_HOST' => 'shop.test', 'REQUEST_URI' => '/nl/' );
$GLOBALS['wp'] = (object) array( 'request' => 'nl/' );
$_COOKIE = array();

require $T2X_REPO . '/roadmap/phase2/amazon_own/ff-amz-region.php';
require $T2X_THEME . '/inc/customizer.php';
require $T2X_THEME . '/inc/checkout-fields.php';

/* ------------------------------------------------------------- assertions -- */
$GLOBALS['t2x_pass']  = 0;
$GLOBALS['t2x_total'] = 0;
$GLOBALS['t2x_fails'] = array();
function t2x_check( $group, $label, $ok, $detail = '' ) {
	$GLOBALS['t2x_total']++;
	$GLOBALS['t2x_groups'][ $group ][0] = ( $GLOBALS['t2x_groups'][ $group ][0] ?? 0 ) + ( $ok ? 1 : 0 );
	$GLOBALS['t2x_groups'][ $group ][1] = ( $GLOBALS['t2x_groups'][ $group ][1] ?? 0 ) + 1;
	if ( $ok ) {
		$GLOBALS['t2x_pass']++;
	} else {
		$GLOBALS['t2x_fails'][] = "$group :: $label" . ( '' !== $detail ? " :: $detail" : '' );
	}
}
/** Visible text of rendered HTML (entities decoded, NBSP / NNBSP kept). */
function t2x_text( $html ) {
	$t = html_entity_decode( strip_tags( (string) $html ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
	return trim( preg_replace( '/[ \t\r\n]+/', ' ', $t ) );
}
function t2x_has( $group, $label, $html, $needle ) {
	$t = t2x_text( $html );
	t2x_check( $group, $label, false !== strpos( $t, $needle ), 'want [' . $needle . '] in [' . $t . ']' );
}
function t2x_lacks( $group, $label, $html, $needle ) {
	$t = t2x_text( $html );
	t2x_check( $group, $label, false === strpos( $t, $needle ), 'unwanted [' . $needle . '] in [' . $t . ']' );
}
const NB  = "\u{00A0}";
const NNB = "\u{202F}";

$fixture = json_decode( file_get_contents( $T2X_REPO . '/tests/fixtures/destination_commerce_golden.json' ), true );
$contract = json_decode( file_get_contents( $T2X_REPO . '/config/exsel_destination_commerce_contract.json' ), true );

/* 1. presentation rule copy == contract == region layer */
$rule = theme2exsel_presentation_rule();
t2x_check( 'rule_copy', 'rule_id == contract', $rule['rule_id'] === $contract['presentation_rule']['rule_id'] );
t2x_check( 'rule_copy', 'effective_date == contract', $rule['effective_date'] === $contract['presentation_rule']['effective_date'] );
t2x_check( 'rule_copy', 'table == contract', $rule['table'] == $contract['presentation_rule']['table'] );
t2x_check( 'rule_copy', 'enum == contract', theme2exsel_price_presentations() === $contract['enums']['price_presentation'] );
t2x_check( 'rule_copy', 'offer_fields == contract', theme2exsel_offer_fields() === $contract['offer_fields'] );
t2x_check( 'rule_copy', 'currencies == contract', theme2exsel_currency_exponents() == $contract['money']['currencies'] );
$policy = ff_region_presentation_policy();
t2x_check( 'rule_copy', 'table == region layer', $rule['table'] == $policy['price_presentation'] && $rule['rule_id'] === $policy['rule_id'] && $rule['effective_date'] === $policy['effective_date'] );

/* 2. golden envelopes: every expected render, plus negatives fail closed where visible */
$locales = array( 'NL' => 'nl_NL', 'GB' => 'en_GB', 'DE' => 'de_DE', 'FR' => 'fr_FR', 'US' => 'en_US' );
$negative_expect = array( 'INV-07' => 'price_on_enquiry', 'INV-09' => 'price_on_enquiry', 'INV-04' => 'price' );
foreach ( $fixture['cases'] as $case ) {
	$env  = $case['envelope'];
	$want = $case['expect']['render'] ?? array();
	if ( ! $want ) {
		foreach ( $case['expect']['violations'] as $inv ) {
			foreach ( $env['offers'] as $o ) {
				$want[ $o['sku'] ] = $negative_expect[ $inv ];
			}
		}
	}
	foreach ( $want as $sku => $expected ) {
		$offer = theme2exsel_envelope_offer( $env, $sku );
		$view  = theme2exsel_price_view( null === $offer ? false : $offer, 'buybox' );
		$state = 'price' === $view['state'] ? 'price' : 'price_on_enquiry';
		t2x_check( 'golden', $case['id'] . '/' . $sku . ' => ' . $expected, $state === $expected, $state . ' ' . $view['reason'] );
		$html = theme2exsel_render_price( null === $offer ? false : $offer, 'buybox' );
		if ( 'price_on_enquiry' === $expected ) {
			t2x_has( 'golden', $case['id'] . '/' . $sku . ' enquiry text', $html, 'Price on enquiry' );
			t2x_lacks( 'golden', $case['id'] . '/' . $sku . ' no money', $html, '€' );
		}
	}
}

/* 3. the three renderings from the golden offers */
$g = array();
foreach ( $fixture['cases'][0]['envelope']['offers'] as $o ) {
	$g[ $o['destination_country'] ] = $o;
}
foreach ( $contract['money']['currencies'] as $currency => $exponent ) {
	$probe = $g['DE'];
	$probe['currency'] = $currency;
	$probe['exponent'] = $exponent;
	t2x_check( 'currency_contract', "$currency offer accepted", 'price' === theme2exsel_price_view( $probe )['state'] );
}
$wrong_huf = $g['DE'];
$wrong_huf['currency'] = 'HUF';
$wrong_huf['exponent'] = 2;
t2x_check( 'currency_contract', 'HUF wrong exponent fails closed', 'price_on_enquiry' === theme2exsel_price_view( $wrong_huf )['state'] );
$GLOBALS['t2x_locale'] = 'nl_NL';
$nl_list = theme2exsel_render_price( $g['NL'], 'listing' );
$nl_bb   = theme2exsel_render_price( $g['NL'], 'buybox' );
t2x_has( 'render_net_plus_vat', 'NL listing net + excl. VAT', $nl_list, '€' . NB . '12,50 excl. VAT' );
t2x_lacks( 'render_net_plus_vat', 'NL listing has no VAT line', $nl_list, 'Total' );
t2x_has( 'render_net_plus_vat', 'NL buybox net', $nl_bb, '€' . NB . '12,50 excl. VAT' );
t2x_has( 'render_net_plus_vat', 'NL buybox VAT line', $nl_bb, 'VAT €' . NB . '2,63' );
t2x_has( 'render_net_plus_vat', 'NL buybox gross', $nl_bb, 'Total incl. VAT €' . NB . '15,13' );
t2x_check( 'render_net_plus_vat', 'NL data-presentation', false !== strpos( $nl_bb, 'data-presentation="net_plus_vat"' ) && false !== strpos( $nl_bb, 'data-presentation-rule="FOUNDER-D3-PRICE-PRESENTATION-20260925"' ) );
$GLOBALS['t2x_locale'] = 'en_GB';
$gb_bb = theme2exsel_render_price( $g['GB'], 'buybox' );
t2x_has( 'render_net_plus_vat', 'GB buybox net', $gb_bb, '£23.45 excl. VAT' );
t2x_has( 'render_net_plus_vat', 'GB buybox VAT', $gb_bb, 'VAT £4.69' );
t2x_has( 'render_net_plus_vat', 'GB buybox gross', $gb_bb, 'Total incl. VAT £28.14' );
$GLOBALS['t2x_locale'] = 'de_DE';
foreach ( array( 'listing', 'buybox' ) as $ctx ) {
	$de = theme2exsel_render_price( $g['DE'], $ctx );
	t2x_has( 'render_all_inclusive', "DE $ctx one gross price", $de, '27,91' . NB . '€ total price' );
	t2x_lacks( 'render_all_inclusive', "DE $ctx no net figure", $de, '23,45' );
	t2x_lacks( 'render_all_inclusive', "DE $ctx no VAT wording", $de, 'VAT' );
}
$GLOBALS['t2x_locale'] = 'fr_FR';
t2x_has( 'render_all_inclusive', 'FR listing gross', theme2exsel_render_price( $g['FR'], 'listing' ), '11,99' . NB . '€ total price' );
foreach ( array( 'BE' => '52,28', 'AT' => '12,01', 'IE' => '9,56' ) as $cc => $gross ) {
	$v = theme2exsel_price_view( $g[ $cc ], 'listing' );
	t2x_check( 'render_all_inclusive', "$cc presentation all_inclusive", 'all_inclusive' === $v['presentation'] );
	t2x_has( 'render_all_inclusive', "$cc gross", theme2exsel_render_price( $g[ $cc ], 'listing' ), $gross . NB . '€ total price' );
}
$GLOBALS['t2x_locale'] = 'en_US';
$us_list = theme2exsel_render_price( $g['US'], 'listing' );
$us_bb   = theme2exsel_render_price( $g['US'], 'buybox' );
t2x_has( 'render_us_tax_breakdown', 'US listing price + note', $us_list, '$50.00 plus applicable sales tax' );
t2x_has( 'render_us_tax_breakdown', 'US buybox note', $us_bb, 'plus applicable sales tax' );
t2x_has( 'render_us_tax_breakdown', 'US buybox sales tax from offer', $us_bb, 'Sales tax $3.00' );
t2x_has( 'render_us_tax_breakdown', 'US buybox total from offer', $us_bb, 'Total $53.00' );
t2x_lacks( 'render_us_tax_breakdown', 'US no VAT wording', $us_bb, 'VAT' );
// Reverse charge (DE, all_inclusive, VAT 0) states it in the buy box.
$GLOBALS['t2x_locale'] = 'de_DE';
$rc = theme2exsel_envelope_offer( $fixture['cases'][1]['envelope'], 'EXS-0010' );
$rc_bb = theme2exsel_render_price( $rc, 'buybox' );
t2x_has( 'render_all_inclusive', 'reverse charge gross == net', $rc_bb, '23,45' . NB . '€ total price' );
t2x_has( 'render_all_inclusive', 'reverse charge line', $rc_bb, 'Reverse charge: VAT is accounted for by the buyer.' );

/* 4. offer-level fail-closed paths */
$bad = $g['NL'];
$bad['item_gross'] = 1514;
t2x_check( 'fail_closed', 'INV-01 broken sum', 'price_on_enquiry' === theme2exsel_price_view( $bad )['state'] );
$bad = $g['NL'];
$bad['item_net'] = 12.5;
t2x_check( 'fail_closed', 'float amount refused', 'price_on_enquiry' === theme2exsel_price_view( $bad )['state'] );
$bad = $g['NL'];
$bad['exponent'] = 3;
t2x_check( 'fail_closed', 'exponent mismatch', 'price_on_enquiry' === theme2exsel_price_view( $bad )['state'] );
$bad = $g['NL'];
unset( $bad['audit_receipt_id'] );
t2x_check( 'fail_closed', 'missing field', 'price_on_enquiry' === theme2exsel_price_view( $bad )['state'] );
$bad = $g['NL'];
$bad['price_presentation'] = 'guess';
t2x_check( 'fail_closed', 'unknown presentation', 'price_on_enquiry' === theme2exsel_price_view( $bad )['state'] );
t2x_check( 'fail_closed', 'destination mismatch', 'price_on_enquiry' === theme2exsel_price_view( $g['NL'], 'listing', array( 'destination' => 'DE' ) )['state'] );
t2x_check( 'fail_closed', 'destination match', 'price' === theme2exsel_price_view( $g['NL'], 'listing', array( 'destination' => 'nl' ) )['state'] );
t2x_check( 'fail_closed', 'nothing supplied', false !== strpos( theme2exsel_render_price( null ), 'Price on enquiry' ) );
$dup = $fixture['cases'][0]['envelope'];
$dup['offers'][] = $g['NL'];
t2x_check( 'fail_closed', 'duplicate sku offer', null === theme2exsel_envelope_offer( $dup, 'EXS-0001' ) );
$inc = $fixture['cases'][0]['envelope'];
$inc['errors'] = array( array( 'code' => 'offer_missing', 'message' => 'x', 'sku' => 'EXS-0077' ) );
t2x_check( 'fail_closed', 'status ok with errors', null === theme2exsel_envelope_offer( $inc, 'EXS-0001' ) );
$GLOBALS['t2x_mods']['t2x_show_prices'] = false;
t2x_check( 'fail_closed', 'prices switched off', 'prices_off' === theme2exsel_price_view( $g['NL'] )['reason'] );
$GLOBALS['t2x_mods']['t2x_show_prices'] = true;

/* 5. product (store) path: region fallback presentation, WooCommerce figures */
$GLOBALS['t2x_locale'] = 'nl_NL';
$simple = new WC_Product( 1, 100.0, 121.0 );
$v = theme2exsel_price_view( $simple, 'buybox', array( 'destination' => 'NL' ) );
t2x_check( 'store_path', 'NL presentation from region', 'net_plus_vat' === $v['presentation'] && 'store' === $v['source'] && 'FOUNDER-D3-PRICE-PRESENTATION-20260925' === $v['rule_id'] );
$html = theme2exsel_render_price( $simple, 'buybox', array( 'destination' => 'NL' ) );
t2x_has( 'store_path', 'NL net', $html, '€' . NB . '100,00 excl. VAT' );
t2x_has( 'store_path', 'NL VAT line', $html, 'VAT €' . NB . '21,00' );
t2x_has( 'store_path', 'NL gross', $html, 'Total incl. VAT €' . NB . '121,00' );
$GLOBALS['t2x_locale'] = 'de_DE';
t2x_has( 'store_path', 'DE all inclusive', theme2exsel_render_price( $simple, 'buybox', array( 'destination' => 'DE' ) ), '121,00' . NB . '€ total price' );
$GLOBALS['t2x_locale'] = 'en_US';
$us = theme2exsel_render_price( $simple, 'buybox', array( 'destination' => 'US' ) );
t2x_has( 'store_path', 'US note without offer values', $us, 'plus applicable sales tax' );
t2x_lacks( 'store_path', 'US no sales tax figure without offer', $us, 'Sales tax' );
$GLOBALS['t2x_products'] = array( 11 => new WC_Product( 11, 10.0, 12.1 ), 12 => new WC_Product( 12, 20.0, 24.2 ) );
$var = new WC_Product( 10, 0, 0, 'variable', array( 11, 12 ) );
$GLOBALS['t2x_locale'] = 'nl_NL';
t2x_has( 'store_path', 'variable range listing', theme2exsel_render_price( $var, 'listing', array( 'destination' => 'NL' ) ), '€' . NB . '10,00 – €' . NB . '20,00 excl. VAT' );
t2x_check( 'store_path', 'variable range no VAT line', false === strpos( theme2exsel_render_price( $var, 'buybox', array( 'destination' => 'NL' ) ), 't2x-price__line--vat' ) );
$GLOBALS['t2x_tax'] = false;
t2x_check( 'store_path', 'tax disabled => enquiry', 'tax_disabled' === theme2exsel_price_view( $simple, 'listing', array( 'destination' => 'NL' ) )['reason'] );
t2x_check( 'store_path', 'tax disabled => show_prices false', false === theme2exsel_show_prices() );
$GLOBALS['t2x_tax'] = true;
t2x_check( 'store_path', 'show_prices true with region + tax', true === theme2exsel_show_prices() && true === theme2exsel_cart_prices_ready() );
// Bridge: false => enquiry; invalid offer => enquiry (never store figures); valid => offer.
t2x_on( 'theme2exsel_destination_offer', function ( $o ) { return false; } );
t2x_check( 'store_path', 'bridge false => enquiry', 'offer_unavailable' === theme2exsel_price_view( $simple, 'listing', array( 'destination' => 'NL' ) )['reason'] );
t2x_off( 'theme2exsel_destination_offer' );
$broken = $g['NL'];
$broken['presentation_rule_id'] = 'UNRECOGNIZED';
t2x_on( 'theme2exsel_destination_offer', function ( $o ) use ( $broken ) { return $broken; } );
$bv = theme2exsel_price_view( $simple, 'listing', array( 'destination' => 'NL' ) );
t2x_check( 'store_path', 'bridge invalid => enquiry, not store figures', 'price_on_enquiry' === $bv['state'] && 0 === strpos( $bv['reason'], 'offer_invalid' ) );
t2x_off( 'theme2exsel_destination_offer' );
t2x_on( 'theme2exsel_destination_offer', function ( $o ) use ( $g ) { return $g['NL']; } );
t2x_check( 'store_path', 'bridge valid => offer figures', 'offer' === theme2exsel_price_view( $simple, 'listing', array( 'destination' => 'NL' ) )['source'] );
t2x_check( 'store_path', 'bridge offer for other destination => enquiry', 'price_on_enquiry' === theme2exsel_price_view( $simple, 'listing', array( 'destination' => 'DE' ) )['state'] );
t2x_off( 'theme2exsel_destination_offer' );
// No region layer => no presentation => fail closed everywhere (never a guessed one).
t2x_on( 'theme2exsel_use_region_layer', '__return_false_t2x' );
function __return_false_t2x() { return false; }
t2x_check( 'store_path', 'no region => enquiry', 'no_presentation' === theme2exsel_price_view( $simple, 'listing', array( 'destination' => 'NL' ) )['reason'] );
t2x_check( 'store_path', 'no region => render says Price on enquiry', false !== strpos( theme2exsel_render_price( $simple ), 'Price on enquiry' ) );
t2x_check( 'store_path', 'no region => show_prices false, cart closed', false === theme2exsel_show_prices() && false === theme2exsel_cart_prices_ready() );
t2x_check( 'store_path', 'no region => offers still render', 'price' === theme2exsel_price_view( $g['NL'] )['state'] );

/* 6. default destination (G3), pre-registry */
t2x_check( 'default_destination', 'no region, no registry => GB', 'GB' === theme2exsel_offer_default_destination( 'nl_NL' ) );
t2x_on( 'theme2exsel_default_destination', function ( $d, $row, $l ) { return 'nl_NL' === $l ? 'be' : $d; }, 3 );
t2x_check( 'default_destination', 'no region: filter answers (BE)', 'BE' === theme2exsel_offer_default_destination( 'nl_NL' ) );
t2x_off( 'theme2exsel_default_destination' );
t2x_off( 'theme2exsel_use_region_layer' );
t2x_check( 'default_destination', 'nl_NL => NL (region)', 'NL' === theme2exsel_offer_default_destination( 'nl_NL' ) );
t2x_check( 'default_destination', 'de_DE => DE (region)', 'DE' === theme2exsel_offer_default_destination( 'de_DE' ) );
t2x_check( 'default_destination', 'en_GB => NL (region: / is NL)', 'NL' === theme2exsel_offer_default_destination( 'en_GB' ) );
t2x_check( 'default_destination', 'current request /nl/ => NL', 'NL' === theme2exsel_offer_default_destination() );
t2x_on( 'theme2exsel_default_destination', function ( $d, $row, $l ) { return 'de_DE' === $l ? 'at' : $d; }, 3 );
t2x_check( 'default_destination', 'filter answers (AT)', 'AT' === theme2exsel_offer_default_destination( 'de_DE' ) );
t2x_off( 'theme2exsel_default_destination' );
t2x_on( 'theme2exsel_default_destination', function ( $d ) { return 'not-a-country'; } );
t2x_check( 'default_destination', 'invalid filter answer => GB', 'GB' === theme2exsel_offer_default_destination( 'de_DE' ) );
t2x_off( 'theme2exsel_default_destination' );

/* 7. separators (G7) */
$big = $g['NL'];
foreach ( array( 'item_net' => 123456, 'item_vat' => 25926, 'item_gross' => 149382 ) as $k => $val ) {
	$big[ $k ] = $val;
}
$big['total_net']   = $big['item_net'] + $big['shipping_net'];
$big['total_vat']   = $big['item_vat'] + $big['shipping_vat'];
$big['total_gross'] = $big['item_gross'] + $big['shipping_gross'];
$fmt = array(
	'nl_NL' => '€' . NB . '1.234,56',
	'en_GB' => '€1,234.56',
	'de_DE' => '1.234,56' . NB . '€',
	'fr_FR' => '1' . NNB . '234,56' . NB . '€',
	'en_US' => '€1,234.56',
);
foreach ( $fmt as $loc => $want ) {
	$GLOBALS['t2x_locale'] = $loc;
	t2x_has( 'separators', "$loc net", theme2exsel_render_price( $big, 'listing' ), $want . ' excl. VAT' );
}
$big_gb             = $big;
$big_gb['currency'] = 'GBP';
$GLOBALS['t2x_locale'] = 'en_GB';
t2x_has( 'separators', 'en_GB GBP net', theme2exsel_render_price( $big_gb, 'listing' ), '£1,234.56 excl. VAT' );
$GLOBALS['t2x_locale'] = 'nl_NL';
t2x_has( 'separators', 'nl_NL VAT line from offer (exact minor units)', theme2exsel_render_price( $big, 'buybox' ), 'VAT €' . NB . '259,26' );
t2x_check( 'separators', 'minor units exact', '1234.56' === theme2exsel_minor_to_decimal( 123456, 2 ) && '0.05' === theme2exsel_minor_to_decimal( 5, 2 ) && '7' === theme2exsel_minor_to_decimal( 7, 0 ) );
t2x_on( 'theme2exsel_price_format_args', function ( $a, $row, $l ) { return 'pl_PL' === $l ? array( 'thousand' => ' ', 'decimal' => ',', 'currency_position' => 'after_space' ) : $a; }, 3 );
$GLOBALS['t2x_locale'] = 'pl_PL';
t2x_has( 'separators', 'registry filter (pl_PL)', theme2exsel_render_price( $big, 'listing' ), '1 234,56' . NB . '€' );
t2x_off( 'theme2exsel_price_format_args' );
t2x_on( 'theme2exsel_price_format_args', function ( $a ) { return array( 'thousand' => '<b>', 'decimal_separator' => '9', 'currency_position' => 'nowhere' ); } );
$GLOBALS['t2x_locale'] = 'nl_NL';
t2x_check( 'separators', 'unsafe registry answer dropped', array() === theme2exsel_price_money_args( 'nl_NL' ) );
t2x_off( 'theme2exsel_price_format_args' );
t2x_check( 'separators', 'wc_price_args hook registered', ! empty( $GLOBALS['t2x_hooks']['wc_price_args'] ) );

/* 8. VAT-number validators (G2) */
// NL-LOC-FIX-M2A-20260925 (NLQ2-006): every country theme2exsel_vat_number_formats() lists gets
// at least 3 valid and 3 invalid cases (previously only GB and NL did). Each addition is
// verified against the exact same regex (see the card's Python cross-check) - not hand-guessed.
$vat_cases = array(
	'GB' => array( array( 'GB123456789', '123456789', 'GB123456789012', 'GBGD123', 'HA499', 'XI123456789', 'gb 123 4567 89' ), array( 'GB12345678', 'GB1234567890', 'NL123456789B01' ) ),
	'NL' => array( array( 'NL123456789B01', 'nl 1234.56789 b01', '123456789B01' ), array( 'NL123456789', 'NL123456789B1', 'DE123456789' ) ),
	'DE' => array( array( 'DE123456789', '123456789', 'de 123.456.789' ), array( 'DE12345678', 'DE1234567890', 'DE12345678A' ) ),
	'FR' => array( array( 'FR12345678901', 'FRAB123456789', 'FR 1X 123456789' ), array( 'FRIO123456789', 'FR1234567890', 'FR123456789' ) ),
	'BE' => array( array( 'BE0123456789', 'BE1123456789', 'be 0123.456.789' ), array( 'BE2123456789', 'BE123456789', 'BE01234567890' ) ),
	'AT' => array( array( 'ATU12345678', 'U12345678', 'at u 1234.5678' ), array( 'AT12345678', 'ATU1234567', 'ATU123456789' ) ),
	'IE' => array( array( 'IE1234567T', 'IE1234567TW', 'IE1A23456T' ), array( 'IE123456T', 'IE12345678', 'IE1234567X' ) ),
	'IT' => array( array( 'IT12345678901', '12345678901', 'it 123.456.789.01' ), array( 'IT1234567890', 'IT123456789012', 'IT1234567890A' ) ),
	'ES' => array( array( 'ESX1234567X', 'ESA12345678', 'es X1234567X' ), array( 'ES12345678', 'ESX123456X', 'ESX12345678X' ) ),
	'PL' => array( array( 'PL1234567890', '1234567890', 'pl 123.456.78.90' ), array( 'PL123456789', 'PL12345678901', 'PL123456789A' ) ),
	'PT' => array( array( 'PT123456789', '123456789', 'pt 123.456.789' ), array( 'PT12345678', 'PT1234567890', 'PT12345678A' ) ),
	'SE' => array( array( 'SE123456789001', '123456789001', 'se 1234.5678.9001' ), array( 'SE123456789012', 'SE12345678901', 'SE1234567890199' ) ),
	'DK' => array( array( 'DK12345678', '12345678', 'dk 12.34.56.78' ), array( 'DK1234567', 'DK123456789', 'DK1234567A' ) ),
	'FI' => array( array( 'FI12345678', '12345678', 'fi 12.34.56.78' ), array( 'FI1234567', 'FI123456789', 'FI1234567A' ) ),
	'CZ' => array( array( 'CZ12345678', 'CZ1234567890', '123456789' ), array( 'CZ1234567', 'CZ12345678901', 'CZ1234567A' ) ),
	'HU' => array( array( 'HU12345678', '12345678', 'hu 12.34.56.78' ), array( 'HU123456789', 'HU1234567', 'HU1234567A' ) ),
	'LU' => array( array( 'LU12345678', '12345678', 'lu 12.34.56.78' ), array( 'LU1234567', 'LU123456789', 'LU1234567A' ) ),
	'NO' => array( array( '123456789MVA', 'no 123 456 789' ), array( 'AB12', 'AB-12', 'ABCDEFGHIJKLMNOP', 'NO12345678!' ) ),
);
foreach ( $vat_cases as $cc => $pair ) {
	foreach ( $pair[0] as $num ) {
		t2x_check( 'vat_validators', "$cc valid $num", theme2exsel_vat_number_valid( $num, $cc ), theme2exsel_vat_number_normalise( $num, $cc ) );
	}
	foreach ( $pair[1] as $num ) {
		t2x_check( 'vat_validators', "$cc invalid $num", ! theme2exsel_vat_number_valid( $num, $cc ), theme2exsel_vat_number_normalise( $num, $cc ) );
	}
}
$e = new WP_Error();
theme2exsel_checkout_validate( array( 'billing_vat_number' => 'NL123456789', 'billing_country' => 'NL' ), $e );
t2x_check( 'vat_checkout', 'NL invalid => error names the country', isset( $e->errors['billing_vat_number_format'] ) && false !== strpos( $e->errors['billing_vat_number_format'][0], 'Netherlands' ) && false !== strpos( $e->errors['billing_vat_number_format'][0], 'NL123456789B01' ) );
$e = new WP_Error();
theme2exsel_checkout_validate( array( 'billing_vat_number' => 'AB12', 'billing_country' => 'NO' ), $e );
t2x_check( 'vat_checkout', 'unknown-country error names the country', isset( $e->errors['billing_vat_number_format'] ) && false !== strpos( $e->errors['billing_vat_number_format'][0], 'Norway' ) );
$e = new WP_Error();
theme2exsel_checkout_validate( array( 'billing_vat_number' => 'NL123456789B01', 'billing_country' => 'NL' ), $e );
t2x_check( 'vat_checkout', 'NL valid => no error, VIES unset => not checked', array() === $e->errors );
$e = new WP_Error();
theme2exsel_checkout_validate( array( 'billing_vat_number' => '', 'billing_country' => 'NL' ), $e );
t2x_check( 'vat_checkout', 'empty => optional, no error', array() === $e->errors );
$seen = array();
t2x_on( 'theme2exsel_vat_number_vies_result', function ( $r, $vat, $cc ) use ( &$seen ) { $seen = array( $vat, $cc ); return false; }, 3 );
$e = new WP_Error();
theme2exsel_checkout_validate( array( 'billing_vat_number' => 'nl 123456789 b01', 'billing_country' => 'NL' ), $e );
t2x_check( 'vat_checkout', 'VIES false => error, filter got normalised number', isset( $e->errors['billing_vat_number_vies'] ) && array( 'NL123456789B01', 'NL' ) === $seen );
t2x_off( 'theme2exsel_vat_number_vies_result' );
t2x_on( 'theme2exsel_vat_number_vies_result', function ( $r ) { return true; } );
$e = new WP_Error();
theme2exsel_checkout_validate( array( 'billing_vat_number' => 'DE123456789', 'billing_country' => 'DE' ), $e );
t2x_check( 'vat_checkout', 'VIES true => no error', array() === $e->errors );
t2x_off( 'theme2exsel_vat_number_vies_result' );

/* 9. with the locale registry loaded (inc/locale-registry.php, another lane's file): both files
 *    load in one process (no redeclared function), separators and default destination come from
 *    the registry, and the region layer still wins for the default destination. */
$registry_file = $T2X_THEME . '/inc/locale-registry.php';
if ( file_exists( $registry_file ) ) {
	require $registry_file;
	t2x_check( 'registry', 'price component + registry load together', function_exists( 'theme2exsel_price_format_args' ) && function_exists( 'theme2exsel_price_money_args' ) );
	foreach ( array( 'nl_NL', 'de_DE', 'fr_FR', 'en_GB' ) as $loc ) {
		$row = theme2exsel_locale_row( $loc );
		$nf  = $row['number_format'];
		$num = '1' . $nf['thousand'] . '234' . $nf['decimal'] . '56';
		$sym = 'en_GB' === $loc ? '£' : '€';
		$pos = array( 'before' => $sym . $num, 'before_space' => $sym . NB . $num, 'after' => $num . $sym, 'after_space' => $num . NB . $sym );
		// With the registry loaded the URL locale (via the region layer) is the formatting authority.
		$_SERVER['REQUEST_URI'] = 'en_GB' === $loc ? '/' : '/' . $row['slug'] . '/';
		$GLOBALS['wp']->request = ltrim( $_SERVER['REQUEST_URI'], '/' );
		$subject = 'en_GB' === $loc ? $big_gb : $big;
		t2x_has( 'registry', "$loc separators from registry", theme2exsel_render_price( $subject, 'listing', array() ), $pos[ $nf['currency_position'] ] . ' excl. VAT' );
	}
	$_SERVER['REQUEST_URI'] = '/nl/';
	$GLOBALS['wp']->request = 'nl/';
	$nl_row = theme2exsel_locale_row( 'nl_NL' );
	t2x_check( 'registry', 'nl_NL registry == brief (. , before_space)', '.' === $nl_row['number_format']['thousand'] && ',' === $nl_row['number_format']['decimal'] && 'before_space' === $nl_row['number_format']['currency_position'] );
	t2x_check( 'registry', 'region wins over registry (en_GB => NL)', 'NL' === theme2exsel_offer_default_destination( 'en_GB' ) );
	t2x_on( 'theme2exsel_use_region_layer', '__return_false_t2x' );
	t2x_check( 'registry', 'no region => registry (en_GB => ' . theme2exsel_default_destination( 'en_GB' ) . ')', theme2exsel_default_destination( 'en_GB' ) === theme2exsel_offer_default_destination( 'en_GB' ) );
	t2x_check( 'registry', 'no region => registry (de_DE => DE)', 'DE' === theme2exsel_offer_default_destination( 'de_DE' ) );
	t2x_off( 'theme2exsel_use_region_layer' );
}

/* 10. CLDR goldens: every registry currency across every presentation mode. */
$golden_path = $T2X_THEME . '/tests/fixtures/locale_price_golden.json';
$goldens = json_decode( file_get_contents( $golden_path ), true );
foreach ( $goldens['cases'] as $case ) {
	$_SERVER['REQUEST_URI'] = 'en' === $case['slug'] ? '/' : '/' . $case['slug'] . '/';
	$GLOBALS['wp']->request = ltrim( $_SERVER['REQUEST_URI'], '/' );
	$text = t2x_text( theme2exsel_format_money( $case['decimal'], $case['currency'], $case['decimals'] ) );
	t2x_check(
		'cldr_currency_matrix',
		$case['locale'] . ' ' . $case['currency'] . ' ' . $case['presentation'],
		$text === $case['expected'] && in_array( $case['presentation'], theme2exsel_price_presentations(), true ),
		$text
	);
}

/* ------------------------------------------------------------------ report -- */
foreach ( $GLOBALS['t2x_groups'] as $group => $c ) {
	echo str_pad( $group, 26 ) . $c[0] . '/' . $c[1] . "\n";
}
foreach ( $GLOBALS['t2x_fails'] as $f ) {
	echo 'FAIL ' . $f . "\n";
}
echo 'RESULT ' . $GLOBALS['t2x_pass'] . '/' . $GLOBALS['t2x_total'] . "\n";
exit( $GLOBALS['t2x_pass'] === $GLOBALS['t2x_total'] ? 0 : 1 );
