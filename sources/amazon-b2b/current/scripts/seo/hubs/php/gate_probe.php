<?php
/**
 * SEO hubs (read-only): runs the theme's DMCC gate over each snippet in probe.json (a JSON list of HTML strings) and reports
 * whether each survives unchanged. Writes nothing. Output: @@JSON@@ {prefix, rows: [{i, passes, kept}]}
 */
global $wpdb;
$items = json_decode( (string) file_get_contents( __DIR__ . '/probe.json' ), true );
$norm  = static function ( $h ) {
	return trim( wp_strip_all_tags( (string) $h ) ); // byte-exact, as envision_seo_buying_guide() compares
};
$out = array();
foreach ( (array) $items as $i => $html ) {
	$html  = wpautop( wp_kses_post( $html ) );
	$clean = function_exists( 'theme2exsel_dmcc_clean_html' ) ? theme2exsel_dmcc_clean_html( $html ) : $html;
	$out[] = array( 'i' => $i, 'passes' => $norm( $clean ) === $norm( $html ), 'kept' => $norm( $clean ) );
}
echo '@@JSON@@' . wp_json_encode( array( 'prefix' => $wpdb->prefix, 'rows' => $out ) );
