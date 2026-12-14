<?php
/**
 * Offline checks for the "Image not available yet" tile (2 Dec 2026 founder feedback): products without a photo get a clean,
 * labelled tile with their department icon instead of a blank grey box, on listing cards and on the product page; one small
 * sprite is reused; the tile never reaches Product structured data. Function bodies are lifted from the real source and run
 * against stubs: no WordPress, no database.
 * Run: php qa/envision-connect/test_image_placeholder.php   (exit 0 = all pass)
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

$GLOBALS['terms'] = array();
$tt = (string) file_get_contents( $T . 'inc/template-tags.php' );
function __( $s, $d = '' ) { return $s; }
function esc_html__( $s, $d = '' ) { return $s; }
function esc_attr( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function esc_url( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES ); }
function get_template_directory() { global $T; return rtrim( $T, '/' ); }
function get_template_directory_uri() { return 'https://example.test/wp-content/themes/theme2exsel'; }
function get_the_terms( $id, $tax ) { return $GLOBALS['terms'][ $id ] ?? array(); }
function get_ancestors( $id, $tax, $type ) { return $GLOBALS['ancestors'][ $id ] ?? array(); }
function get_term( $id, $tax ) { return $GLOBALS['termobj'][ $id ] ?? null; }
function is_wp_error( $x ) { return false; }
function wp_get_attachment_image( $id, $size, $icon, $attr ) { return $id ? '<img src="x.jpg" alt="' . esc_attr( $attr['alt'] ) . '">' : ''; }
function theme2exsel_image_html( $attachment_id, $size, $sizes, $eager = false, $alt = '' ) { return $attachment_id ? '<img src="x.jpg">' : ''; }

eval( lift( $T . 'inc/template-tags.php', 'theme2exsel_noimage_kind' ) );
eval( lift( $T . 'inc/template-tags.php', 'theme2exsel_noimage_html' ) );
eval( lift( $T . 'inc/template-tags.php', 'theme2exsel_product_image_html' ) );

function product( int $id, int $img ) {
	return new class( $id, $img ) {
		public function __construct( private int $id, private int $img ) {}
		public function get_id() { return $this->id; }
		public function get_image_id() { return $this->img; }
	};
}
function term( int $id, string $slug, string $name ) { return (object) array( 'term_id' => $id, 'slug' => $slug, 'name' => $name ); }

// department icon
$GLOBALS['terms'][1] = array( term( 11, 'internal-ssds-storage-2', 'Internal SSDs' ) );
$GLOBALS['terms'][2] = array( term( 12, 'ddr4-modules', 'DDR4' ) );
$GLOBALS['ancestors'][12] = array( 99 );
$GLOBALS['termobj'][99]   = term( 99, 'memory-components', 'Memory' );
$GLOBALS['terms'][3] = array( term( 13, 'rack-servers', 'Rack servers' ) );
$GLOBALS['terms'][4] = array( term( 14, 'gaskets', 'Gaskets' ) );
check( 'SSD category gets the storage icon', 'storage' === theme2exsel_noimage_kind( product( 1, 0 ) ) );
check( 'icon follows the parent department', 'memory' === theme2exsel_noimage_kind( product( 2, 0 ) ) );
check( 'server category gets the server icon', 'server' === theme2exsel_noimage_kind( product( 3, 0 ) ) );
check( 'anything else gets the plain box', 'generic' === theme2exsel_noimage_kind( product( 4, 0 ) ) );
$GLOBALS['terms'][6] = array( term( 16, 'antennas', 'Antennas' ), term( 17, 'networking-gear', 'Networking' ) );
$GLOBALS['terms'][7] = array( term( 18, 'wireless-antennas', 'Antennas' ) );
$GLOBALS['terms'][8] = array( term( 19, 'external-hard-drives', 'External Hard Drives' ) );
check( 'antennas is not NAS', 'network' === theme2exsel_noimage_kind( product( 6, 0 ) ) );
check( 'wireless antennas is network', 'network' === theme2exsel_noimage_kind( product( 7, 0 ) ) );
check( 'hyphenated slugs and plurals still match', 'storage' === theme2exsel_noimage_kind( product( 8, 0 ) ) );
check( 'no category gets the plain box', 'generic' === theme2exsel_noimage_kind( product( 5, 0 ) ) );

// the tile
$html = theme2exsel_noimage_html( product( 1, 0 ), 'Samsung PM893 960 GB' );
check( 'tile says "Image not available yet"', false !== strpos( $html, '>Image not available yet<' ) );
check( 'tile has an accessible name with the product', false !== strpos( $html, 'role="img" aria-label="Samsung PM893 960 GB: image not available yet"' ) );
check( 'tile reuses the one sprite with the department symbol, attached lazily (data-href, no eager href)', 1 === preg_match( '#<use data-href="https://example\.test/wp-content/themes/theme2exsel/assets/img/no-image\.svg\?ver=\d+\#storage"/>#', $html ) );
check( 'the visible words are hidden from screen readers (the label carries them once)', false !== strpos( $html, '<span aria-hidden="true">Image not available yet</span>' ) );
check( 'styles are printed once', 1 === substr_count( $html, '<style id="t2x-noimg-css">' ) && 0 === substr_count( theme2exsel_noimage_html( product( 2, 0 ), 'x' ), '<style' ) );
check( 'no eager sprite reference in the markup', false === strpos( $html, ' href=' ) && false === strpos( $html, '<script' ) );
check( 'lazy loader is a persistent footer script that watches for tiles inserted later (live filter, load-more)', false !== strpos( $tt, "add_action( 'wp_footer', 'theme2exsel_noimage_loader'" ) && false !== strpos( $tt, 'new MutationObserver' ) && false !== strpos( $tt, 'new IntersectionObserver' ) );
check( 'empty PDP gallery takes the full width at desktop (no 68px thumbnail column)', false !== strpos( $tt, '.single-product .pdp--v2 .gal.gal--none{display:block}' ) );
check( 'tile keeps a square box (no layout shift)', false !== strpos( $html, 'aspect-ratio:1/1' ) );
check( 'tile carries no markup from the product name', false === strpos( theme2exsel_noimage_html( product( 1, 0 ), '<b>x</b>' ), '<b>x</b>' ) );

// listings
check( 'a product with a photo keeps its photo', '<img src="x.jpg">' === theme2exsel_product_image_html( product( 1, 7 ), 'medium', '', false, 'n' ) );
check( 'a product without a photo gets the tile', false !== strpos( theme2exsel_product_image_html( product( 1, 0 ), 'medium', '', false, 'n' ), 't2x-noimg' ) );

// sprite file
$svg = (string) file_get_contents( $T . 'assets/img/no-image.svg' );
foreach ( array( 'storage', 'memory', 'server', 'network', 'computer', 'generic' ) as $id ) {
	check( "sprite has symbol $id", false !== strpos( $svg, '<symbol id="' . $id . '"' ) );
}
check( 'sprite is valid XML and small', false !== simplexml_load_string( $svg ) && strlen( $svg ) < 4000 );

// call sites and structured data
$cat = (string) file_get_contents( $T . 'inc/category-v2.php' );
$pr  = (string) file_get_contents( $T . 'inc/product.php' );
$tpl = (string) file_get_contents( $T . 'woocommerce/content-single-product.php' );
$seo = (string) file_get_contents( $T . 'inc/seo.php' );
check( 'both card renderers use the tile', 2 === substr_count( $cat, 'theme2exsel_product_image_html(' ) );
check( 'the listing row uses the tile', false !== strpos( $tt, "theme2exsel_product_image_html( \$product, 'woocommerce_thumbnail'" ) );
check( 'the product page gallery shows the tile when there are no photos (no zoom, no count)', false !== strpos( $pr, 'gal gal--none' ) && false !== strpos( $tpl, 'theme2exsel_pdp_gallery_html( $theme2exsel_images, $product )' ) );
check( 'structured data never sees the tile', false === strpos( $seo, 'noimage' ) && false !== strpos( $seo, "\$img = \$product->get_image_id() ? wp_get_attachment_image_url( \$product->get_image_id(), 'full' ) : '';" ) );

foreach ( $log as $line ) {
	echo $line . "\n";
}
echo ( $fails ? 'FAILED' : 'OK' ) . " ($runs checks, $fails failures)\n";
exit( $fails ? 1 : 0 );
