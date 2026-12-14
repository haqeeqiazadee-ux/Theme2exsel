<?php
/**
 * Roll the catalogue re-categorisation back from rollback_input.json (built from the pre-change export):
 * every product's categories and brands as they were, brand and category names as they were, the menu
 * links and the hero link as they were. Terms created by the change are left in place (empty).
 * args: dry|live. Prints one @@JSON@@ receipt.
 */
$live = isset( $args[0] ) && 'live' === $args[0];
$in   = json_decode( file_get_contents( __DIR__ . '/rollback_input.json' ), true );
$r    = array( 'mode' => $live ? 'live' : 'dry', 'products' => 0, 'errors' => array(), 'names' => 0, 'menu' => 0 );
wp_defer_term_counting( true );
foreach ( $in['products'] as $p ) {
	if ( $live ) {
		$a = wp_set_object_terms( (int) $p[0], array_map( 'intval', $p[1] ), 'product_cat', false );
		$b = wp_set_object_terms( (int) $p[0], array_map( 'intval', $p[2] ), 'product_brand', false );
		if ( is_wp_error( $a ) || is_wp_error( $b ) ) {
			$r['errors'][] = $p[0];
			continue;
		}
	}
	$r['products']++;
}
foreach ( array( 'product_cat', 'product_brand' ) as $tax ) {
	foreach ( $in['names'][ $tax ] as $id => $name ) {
		$t = get_term( (int) $id, $tax );
		if ( $t && ! is_wp_error( $t ) && html_entity_decode( $t->name ) !== $name ) {
			if ( $live ) {
				wp_update_term( (int) $id, $tax, array( 'name' => $name ) );
			}
			$r['names']++;
		}
	}
}
foreach ( $in['menu'] as $item_id => $m ) {
	if ( $live ) {
		update_post_meta( (int) $item_id, '_menu_item_object_id', (int) $m[0] );
		wp_update_post( array( 'ID' => (int) $item_id, 'post_title' => $m[1] ) );
	}
	$r['menu']++;
}
if ( $live && array_key_exists( 'hero_1_link', $in ) ) {
	if ( null === $in['hero_1_link'] ) {
		remove_theme_mod( 't2x_hero_1_link' );
	} else {
		set_theme_mod( 't2x_hero_1_link', (string) $in['hero_1_link'] );
	}
}
wp_defer_term_counting( false );
if ( $live ) {
	foreach ( array( 'product_cat', 'product_brand' ) as $tax ) {
		wp_update_term_count_now( get_terms( array( 'taxonomy' => $tax, 'hide_empty' => false, 'fields' => 'ids' ) ), $tax );
	}
	delete_transient( 'wc_term_counts' );
	global $wpdb;
	$wpdb->query( "DELETE FROM {$wpdb->options} WHERE option_name LIKE '\_transient\_catv2f\_%' OR option_name LIKE '\_transient\_timeout\_catv2f\_%' OR option_name LIKE '\_transient\_t2x\_%' OR option_name LIKE '\_transient\_timeout\_t2x\_%'" );
	wp_cache_flush();
}
$r['errors'] = array_slice( $r['errors'], 0, 50 );
echo '@@JSON@@' . wp_json_encode( $r );
