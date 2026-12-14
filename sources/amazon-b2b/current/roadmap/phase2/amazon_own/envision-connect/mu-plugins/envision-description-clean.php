<?php
/**
 * Plugin Name: Envision description clean-up
 * Description: Removes the import template from product descriptions as they are shown. About 4,200 products carry a
 * template body that says "supplied in bulk to EU businesses ... with volume discounts and fast delivery", a "Why buy
 * from Envision Connect" list (volume discount percentages, "Fast UK delivery", VAT wording) and a closing "Typical use
 * cases" line. The store makes none of those offers in that form and sells to the UK and the Netherlands. The theme's
 * wording gate already strips part of it, which leaves an empty "Key specifications" heading and a lone "Fast UK
 * delivery" line on the page. Only those template parts are removed; the stored description, real specification
 * lines and any other text stay untouched. If nothing real is left, the theme omits the description section
 * (content-single-product.php). Storefront only: the admin, REST and exports see the stored text.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

add_filter( 'the_content', 'envision_desc_clean_filter', 5 );

/**
 * Filter: clean a product description on a storefront request.
 *
 * @param string $content Content.
 * @return string
 */
function envision_desc_clean_filter( $content ) {
	if ( is_admin() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || 'product' !== get_post_type() ) {
		return $content;
	}
	return envision_desc_clean( (string) $content );
}

/**
 * The description without the import template parts.
 *
 * @param string $html Stored description HTML.
 * @return string
 */
function envision_desc_clean( $html ) {
	$out = (string) $html;
	if ( false === stripos( $out, 'Envision Connect' ) && false === stripos( $out, 'Typical use cases' ) && false === stripos( $out, 'Key specifications' ) ) {
		return $out;
	}
	$patterns = array(
		// Opening sentence: "The <brand> is a <type>, supplied in bulk to EU businesses by Envision Connect at ...".
		'#<p>\s*(?:(?!</p>).){0,400}?supplied in bulk to EU businesses by Envision Connect(?:(?!</p>).)*</p>#isu',
		// "Why buy from Envision Connect" heading and the list that follows it.
		'#<h[2-4][^>]*>\s*Why buy from Envision Connect\s*</h[2-4]>\s*(?:<ul[^>]*>.*?</ul>)?#isu',
		// Closing filler line.
		'#<p>\s*(?:<em>)?\s*Typical use cases:(?:(?!</p>).)*</p>#isu',
	);
	// The template list also states the condition. "New" goes with the list; any other condition (Refurbished) is a
	// disclosure the buyer needs, so it is kept as its own line. The condition is read ONLY from the template block that the
	// second pattern removes (heading h2-h4 plus its own list): a Condition line in some later real list is never lifted, and
	// when the block is not removed (other heading level) nothing is captured, so the line cannot appear twice.
	$condition = '';
	if ( preg_match( $patterns[1], $out, $block )
		&& preg_match( '#<li>\s*<strong>\s*Condition:\s*</strong>\s*((?:(?!</li>).)+?)\s*</li>#isu', $block[0], $m )
		&& ! preg_match( '#^New\.?$#i', trim( wp_strip_all_tags( $m[1] ) ) ) ) {
		$condition = '<p><strong>Condition:</strong> ' . esc_html( trim( wp_strip_all_tags( $m[1] ) ) ) . '</p>';
	}
	$clean = preg_replace( $patterns, '', $out );
	if ( null === $clean ) {
		return $out; // A regex failure (backtrack limit) leaves the description as stored.
	}
	if ( $clean === $out ) {
		return $out; // Not the import template: nothing else is touched.
	}
	// A "Key specifications" heading the template left with nothing under it (another heading or the end follows).
	$clean2 = preg_replace( '#<h[2-4][^>]*>\s*Key specifications\s*</h[2-4]>\s*(?=<h[1-6]|$)#isu', '', $clean );
	return trim( $condition . ( null === $clean2 ? $clean : $clean2 ) );
}
