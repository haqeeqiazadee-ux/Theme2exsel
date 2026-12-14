<?php
/**
 * Offline checks for the 2 Dec 2026 design feedback on the theme2exsel listing and product templates:
 *  - one delivery sentence from one helper, used by cards, header chip, product page and filter note;
 *  - quote-only cards show the quote button and no visible "Price on enquiry" line (the words stay for screen readers);
 *  - priced cards keep their price line;
 *  - the product page's middle column prints no price line for a quote-only product (the buy box keeps the only one);
 *  - card title, meta and price type sizes agree (price no larger than the title) on desktop and mobile;
 *  - the mobile Filters sheet script and styles are present, safe-area aware and keyboard/aria wired.
 * Function bodies are lifted from the real source files and run against stubs: no WordPress, no database.
 * Run: php qa/envision-connect/test_cards_filters_delivery.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );
$T = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/theme2exsel/';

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
function lift( string $file, string $fn ): string {
	$src = (string) file_get_contents( $file );
	if ( ! preg_match( '/^function ' . preg_quote( $fn, '/' ) . '\(.*?^}\n/ms', $src, $m ) ) {
		throw new RuntimeException( "function $fn not found in $file" );
	}
	return $m[0];
}

// ---- stubs -------------------------------------------------------------------------------------
$GLOBALS['mods'] = array();
function __( $s, $d = '' ) { return $s; }
function esc_html__( $s, $d = '' ) { return $s; }
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function theme2exsel_opt( $key ) { return $GLOBALS['mods'][ $key ] ?? ''; }
function theme2exsel_product_has_price( $p, $ctx ) { return (bool) $p->priced; }
function theme2exsel_price_or_enquiry_html( $p, $ctx ) { return '<span class="t2x-price">&pound;10.00 excl. VAT</span>'; }
function theme2exsel_quote_button_html( $p, $args ) { return '<a class="' . $args['class'] . '">' . ( $args['label'] ?? 'Add to quote list' ) . '</a>'; }
function theme2exsel_show_prices() { return false; }
function theme2exsel_price_view( $p, $c ) { return array( 'state' => 'price_on_enquiry' ); }
function theme2exsel_price_view_positive( $v ) { return false; }

eval( lift( $T . 'inc/customizer.php', 'theme2exsel_delivery_region' ) );
eval( lift( $T . 'inc/customizer.php', 'theme2exsel_delivery_phrase' ) );
eval( lift( $T . 'inc/category-v2.php', 'theme2exsel_catv2_cta' ) );
eval( lift( $T . 'inc/pdp-v2.php', 'theme2exsel_v2_price_line' ) );

// ---- delivery phrase ---------------------------------------------------------------------------
$GLOBALS['mods']['t2x_delivery_region'] = 'UK and the Netherlands';
check( 'phrase uses the one option', 'Delivers across the whole UK and the Netherlands' === theme2exsel_delivery_phrase() );
$GLOBALS['mods']['t2x_delivery_region'] = 'Netherlands';
check( 'phrase follows the option', 'Delivers across the whole Netherlands' === theme2exsel_delivery_phrase() );
$GLOBALS['mods']['t2x_delivery_region'] = '   ';
$GLOBALS['mods']['t2x_deliver_to']      = 'UK & Netherlands';
check( 'blank option falls back to the header label', 'Delivers across the whole UK & Netherlands' === theme2exsel_delivery_phrase() );
$GLOBALS['mods'] = array();
check( 'nothing set: generic fallback, no store name in the code', 'Delivers across the whole country' === theme2exsel_delivery_phrase() );
$GLOBALS['mods']['t2x_delivery_region'] = 'UK and the Netherlands';

// ---- cards -------------------------------------------------------------------------------------
$quote_only = (object) array( 'priced' => false );
$priced     = (object) array( 'priced' => true );
$q          = theme2exsel_catv2_cta( $quote_only );
check( 'quote-only card has the yellow Ask for a quote button', false !== strpos( $q, 'btn btn--primary cv2-btn' ) && false !== strpos( $q, 'Ask for a quote' ) );
check( 'quote-only card says "Price on enquiry" only in a visually hidden line', 1 === substr_count( $q, 'Price on enquiry' ) && false !== strpos( $q, 'cv2-price cv2-price--enquiry vh' ) );
check( 'quote-only card prints no price amount', false === strpos( $q, '&pound;' ) );
$p = theme2exsel_catv2_cta( $priced );
check( 'priced card keeps its price line', false !== strpos( $p, '<p class="cv2-price"><span class="t2x-price">' ) && false === strpos( $p, ' vh' ) );
check( 'priced card keeps the secondary quote button', false !== strpos( $p, 'btn btn--secondary cv2-btn' ) );

// ---- product page ------------------------------------------------------------------------------
check( 'middle column prints no price line for a quote-only product', '' === theme2exsel_v2_price_line( $quote_only ) );
$tpl = (string) file_get_contents( $T . 'woocommerce/content-single-product.php' );
check( 'template skips the empty middle price wrapper', false !== strpos( $tpl, "if ( '' !== \$theme2exsel_price_line )" ) );
$buy = (string) file_get_contents( $T . 'inc/product.php' );
check( 'buy box still carries "Price on enquiry"', false !== strpos( $buy, 'theme2exsel_price_enquiry_html()' ) );

// ---- one delivery wording across the templates -------------------------------------------------
$cat  = (string) file_get_contents( $T . 'inc/category-v2.php' );
$hdr  = (string) file_get_contents( $T . 'inc/template-tags.php' );
$pdp  = (string) file_get_contents( $T . 'inc/pdp-v2.php' );
$tc   = (string) file_get_contents( $T . 'template-parts/category-v2.php' );
$tr   = (string) file_get_contents( $T . 'template-parts/results-v2.php' );
$brd  = (string) file_get_contents( $T . 'page-brands.php' );
foreach ( array( 'cards' => $cat, 'category template' => $tc, 'results template' => $tr, 'brands page' => $brd ) as $name => $src ) {
	check( "$name has no hand-written delivery wording left", 1 !== preg_match( '/(Delivers? to the UK|delivered to the UK|delivery to the UK|delivered to the United Kingdom)/', $src ) );
}
check( 'header chip uses the delivery region and the shared words', false !== strpos( $hdr, 'Delivers across the whole' ) && false !== strpos( $hdr, 'theme2exsel_delivery_region()' ) );
check( 'product page delivery row uses the phrase', false !== strpos( $pdp, 'theme2exsel_delivery_phrase()' ) );
check( 'cards use the phrase', substr_count( $cat, 'theme2exsel_delivery_phrase()' ) >= 2 );

// ---- type scale --------------------------------------------------------------------------------
$css = (string) file_get_contents( $T . 'assets/css/category-v2.css' );
preg_match( '/\.cv2-res__t\{font-size:(\d+)px/', $css, $t );
preg_match( '/\.cv2-price\{[^}]*font-size:(\d+)px/', $css, $pr );
check( 'desktop: price line is no larger than the title', isset( $t[1], $pr[1] ) && (int) $pr[1] <= (int) $t[1] );
preg_match( '/@media \(max-width:767px\)\{.*?\.cv2-res__t\{font-size:(\d+)px\}\s*\.cv2-price\{font-size:(\d+)px\}/s', $css, $m );
check( 'mobile: price line equals the title size', isset( $m[1], $m[2] ) && $m[1] === $m[2] );
check( 'quote button is content-width and flush left', false !== strpos( $css, '.cv2-res .cv2-btn{display:inline-flex;width:auto' ) );

// ---- mobile Filters sheet ----------------------------------------------------------------------
$js = (string) file_get_contents( $T . 'assets/js/category-v2.js' );
check( 'sheet: button announces dialog and expanded state', false !== strpos( $js, "'aria-haspopup', 'dialog'" ) && false !== strpos( $js, "'aria-expanded'" ) );
check( 'sheet: Escape closes and Tab is trapped', false !== strpos( $js, "e.key === 'Escape'" ) && false !== strpos( $js, "e.key === 'Tab'" ) );
check( 'sheet: Space opens the role=button link as well as Enter', false !== strpos( $js, "e.key === ' '" ) && false !== strpos( $js, "btn.addEventListener('keydown'" ) );
check( 'sheet: focus returns to the opener', false !== strpos( $js, 'lastFocus.focus' ) );
check( 'sheet: active-filter count excludes the fixed delivery boxes', false !== strpos( $js, 'input:not([disabled]):not([type="hidden"])' ) );
check( 'sheet: results do not scroll away behind an open sheet', false !== strpos( $js, "cv2-sheet-open')) {" ) );
check( 'sheet styles: sticky bar, safe-area insets, no desktop effect', false !== strpos( $css, 'position:sticky;top:0;z-index:40' ) && false !== strpos( $css, 'env(safe-area-inset-bottom)' ) && false !== strpos( $css, '.cv2-fbar,.cv2-sheet__head,.cv2-sheet__foot{display:none}' ) );
check( 'sheet sits under the Help launcher (z 65) and leaves its band free', false !== strpos( $css, 'z-index:62' ) && false !== strpos( $css, 'bottom:calc(72px + env(safe-area-inset-bottom))' ) );
check( 'the Filters bar is in the page markup (no layout shift when the script runs)', false !== strpos( $tc, 'class="cv2-fbar"' ) && false !== strpos( $tr, 'class="cv2-fbar"' ) && false !== strpos( $tc, 'id="cv2-rail"' ) && false !== strpos( $tr, 'id="cv2-rail"' ) );
check( 'rail is hidden on mobile only after the script has run (plain form without it)', false !== strpos( $css, '.cv2-ready .cv2-rail{display:none}' ) && false === strpos( $css, '.cv2-rail{display:none}
	.cv2-ready' ) );
check( 'script upgrades the existing link to a dialog button', false !== strpos( $js, "btn.setAttribute('role', 'button')" ) && false !== strpos( $js, 'e.preventDefault(); open();' ) );
check( 'sheet labels come from the page language', false !== strpos( $tc, 'data-t2x-show=' ) && false !== strpos( $tr, 'data-t2x-show=' ) );

foreach ( $log as $line ) {
	echo $line . "\n";
}
echo ( $fails ? 'FAILED' : 'OK' ) . " ($runs checks, $fails failures)\n";
exit( $fails ? 1 : 0 );
