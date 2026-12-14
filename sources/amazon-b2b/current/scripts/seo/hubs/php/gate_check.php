<?php
/**
 * SEO hubs (read-only): runs the theme's DMCC gate (theme2exsel_dmcc_clean_html) over the description of every department and
 * brand term that has one, exactly as envision_seo_buying_guide() does, and reports which would print and which would be
 * silently dropped, with the dropped segments. Writes nothing. Output: @@JSON@@ {prefix, gate_fn, rows: [...]}
 */
global $wpdb;
$p    = $wpdb->prefix;
$rows = $wpdb->get_results(
	"SELECT t.term_id id, tt.taxonomy tx, t.slug slug, tt.description d FROM {$p}term_taxonomy tt JOIN {$p}terms t ON t.term_id=tt.term_id WHERE tt.taxonomy IN ('product_cat','product_brand') AND tt.description <> ''",
	ARRAY_A
);
$norm = static function ( $h ) {
	return trim( wp_strip_all_tags( (string) $h ) );
};
$out = array();
foreach ( $rows as $r ) {
	$html  = wpautop( wp_kses_post( $r['d'] ) );
	$clean = function_exists( 'theme2exsel_dmcc_clean_html' ) ? theme2exsel_dmcc_clean_html( $html ) : $html;
	$ok    = $norm( $clean ) === $norm( $html );
	$row   = array( 'id' => (int) $r['id'], 'tx' => $r['tx'], 'slug' => $r['slug'], 'prints' => $ok );
	if ( ! $ok ) {
		$kept = html_entity_decode( $norm( $clean ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
		$drop = array();
		foreach ( preg_split( '#</(?:p|li|h2)>|<br\s*/?>#i', $html ) as $seg ) {
			$s = trim( html_entity_decode( wp_strip_all_tags( $seg ), ENT_QUOTES | ENT_HTML5, 'UTF-8' ) );
			if ( '' !== $s && false === strpos( $kept, $s ) ) {
				$drop[] = $s;
			}
		}
		$row['dropped'] = array_slice( $drop, 0, 6 );
	}
	$out[] = $row;
}
echo '@@JSON@@' . wp_json_encode( array( 'prefix' => $p, 'gate_fn' => function_exists( 'theme2exsel_dmcc_clean_html' ), 'rows' => $out ) );
