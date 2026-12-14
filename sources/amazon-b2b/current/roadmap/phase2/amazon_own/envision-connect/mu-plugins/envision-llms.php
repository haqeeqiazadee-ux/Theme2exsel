<?php
/**
 * Plugin Name: Envision llms.txt
 * Description: Serves /llms.txt, a plain-text summary of envision-connect.com for AI assistants (llmstxt.org format).
 *
 * Every fact comes from pages already published on the site: the Terms and Conditions of Sale, the Returns & RMA Policy,
 * How trade buying works and the company block on the legal pages. Links point only at published pages. A page that is
 * missing or unpublished is left out, so the file never links to a 404; the Delivery line appears once /delivery/ is
 * published. Departments are the live top-level product categories that hold published products. Two groups are left
 * out: the non-IT departments envision-home-departments.php keeps off the home page, and the services the store does
 * not sell.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

/** Top-level department slugs never listed (not IT, or services the store does not sell). */
const ENVISION_LLMS_SKIP_DEPARTMENTS = array( 'consumer-other', 'other-it-hardware', 'software-licensing', 'smart-home-iot', 'point-of-sale-barcode', 'uncategorized' );

/** "- [Title](url): note" for a published page, or null when the page is missing or not published. */
function envision_llms_page_line( $path, $title, $note = '' ) {
	$page = get_page_by_path( $path );
	if ( ! ( $page instanceof WP_Post ) || 'publish' !== $page->post_status ) {
		return null;
	}
	return '- [' . $title . '](' . get_permalink( $page ) . ')' . ( '' !== $note ? ': ' . $note : '' );
}

/** The live top-level departments that hold published products, largest first. */
function envision_llms_departments() {
	$terms = get_terms(
		array(
			'taxonomy'   => 'product_cat',
			'parent'     => 0,
			'hide_empty' => false,
		)
	);
	if ( is_wp_error( $terms ) || ! is_array( $terms ) ) {
		return array();
	}
	$rows = array();
	foreach ( $terms as $term ) {
		if ( in_array( $term->slug, ENVISION_LLMS_SKIP_DEPARTMENTS, true ) ) {
			continue;
		}
		// term->count is direct products only; WooCommerce keeps the total including sub-departments in term meta.
		$num = max( (int) $term->count, (int) get_term_meta( $term->term_id, 'product_count_product_cat', true ) );
		if ( $num < 1 ) {
			continue;
		}
		$link = get_term_link( $term );
		if ( is_wp_error( $link ) ) {
			continue;
		}
		$rows[] = array( $num, '- [' . html_entity_decode( $term->name, ENT_QUOTES, 'UTF-8' ) . '](' . $link . ')' );
	}
	usort(
		$rows,
		static function ( $a, $b ) {
			return $b[0] <=> $a[0];
		}
	);
	return array_column( $rows, 1 );
}

/** The whole file. */
function envision_llms_text() {
	$lines = array(
		'# Envision Connect',
		'',
		'> Envision Connect BV is a trade-only supplier of IT hardware, networking, storage, components and print supplies to businesses in the United Kingdom and the Netherlands. Each product page shows its part number and minimum order quantity. Trade prices are shown to signed-in business accounts; anyone can request a quote by part number.',
		'',
		'Facts:',
		'',
		'- Buyers: businesses only. Consumer withdrawal rights do not apply.',
		'- Delivery: business addresses in the United Kingdom and the Netherlands.',
		'- Ordering: each product has a minimum order quantity, stated on its page. Send part numbers and quantities for a quote.',
		'- Returns: faulty, dead-on-arrival and wrongly supplied goods go through an RMA process. Other returns are at our discretion. See the Returns & RMA Policy.',
		'- Company: Envision Connect BV, Campus Seven Cities, Lange Kleiweg 62 B, Rijswijk, the Netherlands. KvK 42063966.',
		'- Not sold: software, licences, care packs, warranties and support services.',
		'',
		'## Buying',
		'',
		envision_llms_page_line( 'how-trade-buying-works', 'How trade buying works', 'accounts, quotes, minimum orders and payment' ),
		envision_llms_page_line( 'trade-enquiry', 'Trade enquiry', 'send a parts list for a quote' ),
		envision_llms_page_line( 'faqs', 'FAQs', 'trade buying questions answered' ),
		envision_llms_page_line( 'delivery', 'Delivery', 'where we deliver, order-by dates and holiday hours' ),
		envision_llms_page_line( 'returns-policy', 'Returns & RMA Policy' ),
		envision_llms_page_line( 'terms-and-conditions-of-sale', 'Terms and Conditions of Sale' ),
		'',
		'## Departments',
		'',
	);
	$lines   = array_merge( $lines, envision_llms_departments() );
	$lines[] = envision_llms_page_line( 'brands', 'All brands' );
	$lines   = array_merge(
		$lines,
		array(
			'',
			'## Company',
			'',
			envision_llms_page_line( 'about-us', 'About us' ),
			envision_llms_page_line( 'contact-us', 'Contact us' ),
			envision_llms_page_line( 'privacy-policy', 'Privacy Policy' ),
		)
	);
	if ( function_exists( 'envision_consumer_terms_llms_lines' ) ) {
		$lines = envision_consumer_terms_llms_lines( $lines ); // R48: private buyers may buy; changes only once the amended Terms are live.
	}
	// Unpublished pages (null) are dropped; the blank separator lines ('') stay.
	$out = array_filter(
		$lines,
		static function ( $line ) {
			return null !== $line;
		}
	);
	return rtrim( implode( "\n", $out ) ) . "\n";
}

add_action( 'parse_request', 'envision_llms_serve', 0 );
/** Answer GET/HEAD /llms.txt with the summary; every other request passes through. */
function envision_llms_serve() {
	$uri  = isset( $_SERVER['REQUEST_URI'] ) ? (string) wp_unslash( $_SERVER['REQUEST_URI'] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- compared with a fixed path only.
	$path = wp_parse_url( $uri, PHP_URL_PATH );
	if ( '/llms.txt' !== $path ) {
		return;
	}
	$method = isset( $_SERVER['REQUEST_METHOD'] ) ? strtoupper( (string) $_SERVER['REQUEST_METHOD'] ) : 'GET'; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- compared only.
	if ( 'GET' !== $method && 'HEAD' !== $method ) {
		return;
	}
	$text = envision_llms_text();
	status_header( 200 );
	header( 'Content-Type: text/plain; charset=utf-8' );
	header( 'X-Robots-Tag: noindex' );
	header( 'Cache-Control: public, max-age=3600' );
	if ( 'HEAD' !== $method ) {
		echo $text; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- plain text from fixed strings, core permalinks and term names.
	}
	exit;
}
