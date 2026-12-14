<?php
/**
 * Apply the category + brand label plan staged next to this file (apply_input.json).
 * args: dry|live. Prints one @@JSON@@ receipt. Rollback data is the pre-change export kept locally.
 */
$mode = isset( $args[0] ) ? $args[0] : 'dry';
$live = 'live' === $mode;
$in   = json_decode( file_get_contents( __DIR__ . '/apply_input.json' ), true );
$r    = array( 'mode' => $mode, 'new_cats' => array(), 'renamed_cats' => 0, 'moved' => 0, 'move_errors' => array(), 'images_copied' => 0,
	'menu' => 0, 'brand_created' => array(), 'brand_renamed' => 0, 'brand_set' => 0, 'brand_errors' => array() );
wp_defer_term_counting( true );

// 1. new category leaves
$new_ids = array();
foreach ( $in['new_cats'] as $key => $c ) {
	$found = 0;
	foreach ( get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => false, 'parent' => (int) $c['parent'] ) ) as $t ) {
		if ( html_entity_decode( $t->name ) === $c['name'] ) {
			$found = $t->term_id;
		}
	}
	if ( ! $found && $live ) {
		$res = wp_insert_term( $c['name'], 'product_cat', array( 'parent' => (int) $c['parent'], 'slug' => $c['slug'] ) );
		if ( is_wp_error( $res ) ) {
			$res = wp_insert_term( $c['name'], 'product_cat', array( 'parent' => (int) $c['parent'], 'slug' => $c['slug'] . '-dept' ) );
		}
		$found = is_wp_error( $res ) ? 0 : (int) $res['term_id'];
	}
	$new_ids[ $key ] = $found ? $found : -1;
	$r['new_cats'][ $key ] = $found ? ( get_term( $found )->slug ?? '' ) . ':' . $found : 'would-create';
}

// 2. category label fixes (slugs unchanged, so links keep working)
foreach ( $in['cat_rename'] as $id => $name ) {
	$t = get_term( (int) $id, 'product_cat' );
	if ( $t && ! is_wp_error( $t ) && html_entity_decode( $t->name ) !== $name ) {
		if ( $live ) {
			wp_update_term( (int) $id, 'product_cat', array( 'name' => $name ) );
		}
		$r['renamed_cats']++;
	}
}

// 3. product moves (one category each, as every product has today)
foreach ( $in['moves'] as $m ) {
	$to = is_numeric( $m[1] ) ? (int) $m[1] : ( $new_ids[ $m[1] ] ?? -1 );
	$cur = wp_get_object_terms( (int) $m[0], 'product_cat', array( 'fields' => 'ids' ) );
	if ( is_wp_error( $cur ) || array( (int) $m[2] ) !== array_map( 'intval', $cur ) ) {
		$r['move_errors'][] = array( $m[0], 'current category changed since export' );
		continue;
	}
	if ( $to > 0 && ! term_exists( $to, 'product_cat' ) ) {
		$r['move_errors'][] = array( $m[0], 'target term does not exist ' . $to );
		continue;
	}
	if ( $to <= 0 && $live ) {
		$r['move_errors'][] = array( $m[0], 'target missing ' . $m[1] );
		continue;
	}
	if ( $live ) {
		$res = wp_set_object_terms( (int) $m[0], array( $to ), 'product_cat', false );
		if ( is_wp_error( $res ) ) {
			$r['move_errors'][] = array( $m[0], $res->get_error_message() );
			continue;
		}
		clean_post_cache( (int) $m[0] );
	}
	$r['moved']++;
}

// 4. category images: a canonical leaf without a thumbnail takes the one its legacy twin had
foreach ( $in['image_copy'] as $pair ) {
	$to = is_numeric( $pair[1] ) ? (int) $pair[1] : ( $new_ids[ $pair[1] ] ?? -1 );
	$img = (int) get_term_meta( (int) $pair[0], 'thumbnail_id', true );
	if ( $img && $to > 0 && ! (int) get_term_meta( $to, 'thumbnail_id', true ) ) {
		if ( $live ) {
			update_term_meta( $to, 'thumbnail_id', $img );
		}
		$r['images_copied']++;
	}
}

// 5. department menu: links that pointed at legacy categories now point at the canonical ones
$locs = get_nav_menu_locations();
if ( ! empty( $locs['primary'] ) ) {
	foreach ( (array) wp_get_nav_menu_items( $locs['primary'] ) as $it ) {
		$to = $in['menu'][ (string) $it->object_id ] ?? 0;
		if ( 'product_cat' === $it->object && $to ) {
			if ( $live ) {
				update_post_meta( $it->ID, '_menu_item_object_id', (int) $to );
				wp_update_post( array( 'ID' => $it->ID, 'post_title' => '' ) );
			}
			$r['menu']++;
		}
	}
}

// 6. brands: create, merge (products moved to the surviving term), rename, assign
$bid = function ( $name ) {
	foreach ( get_terms( array( 'taxonomy' => 'product_brand', 'hide_empty' => false, 'name' => $name ) ) as $t ) {
		return (int) $t->term_id;
	}
	return 0;
};
$brand_name_to_id = array();
foreach ( get_terms( array( 'taxonomy' => 'product_brand', 'hide_empty' => false ) ) as $t ) {
	$brand_name_to_id[ html_entity_decode( $t->name ) ] = (int) $t->term_id;
}
foreach ( $in['brand_create'] as $name ) {
	if ( isset( $brand_name_to_id[ $name ] ) ) {
		continue;
	}
	if ( $live ) {
		$res = wp_insert_term( $name, 'product_brand' );
		if ( ! is_wp_error( $res ) ) {
			$brand_name_to_id[ $name ] = (int) $res['term_id'];
		}
	}
	$r['brand_created'][] = $name;
}
foreach ( $in['brand_rename'] as $old => $new ) {
	if ( isset( $brand_name_to_id[ $old ] ) ) {
		if ( $live ) {
			wp_update_term( $brand_name_to_id[ $old ], 'product_brand', array( 'name' => $new ) );
		}
		$brand_name_to_id[ $new ] = $brand_name_to_id[ $old ];
		$r['brand_renamed']++;
	}
}
foreach ( $in['brand_set'] as $b ) {
	$pid = (int) $b[0];
	$ids = array();
	if ( null !== $b[1] ) {
		$id = $brand_name_to_id[ $b[1] ] ?? 0;
		if ( ! $id ) {
			if ( $live ) {
				$r['brand_errors'][] = array( $pid, 'no term ' . $b[1] );
				continue;
			}
		}
		$ids = array( $id );
	}
	if ( $live ) {
		$res = wp_set_object_terms( $pid, $ids, 'product_brand', false );
		if ( is_wp_error( $res ) ) {
			$r['brand_errors'][] = array( $pid, $res->get_error_message() );
			continue;
		}
	}
	$r['brand_set']++;
}

wp_defer_term_counting( false );
if ( $live ) {
	foreach ( array( 'product_cat', 'product_brand' ) as $tax ) {
		$all = get_terms( array( 'taxonomy' => $tax, 'hide_empty' => false, 'fields' => 'ids' ) );
		wp_update_term_count_now( $all, $tax );
	}
	if ( function_exists( '_wc_term_recount' ) ) {
		_wc_term_recount( get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => false ) ), get_taxonomy( 'product_cat' ), true, false );
	}
	delete_transient( 'wc_term_counts' );
	global $wpdb;
	$wpdb->query( "DELETE FROM {$wpdb->options} WHERE option_name LIKE '\\_transient\\_catv2f\\_%' OR option_name LIKE '\\_transient\\_timeout\\_catv2f\\_%' OR option_name LIKE '\\_transient\\_t2x\\_%' OR option_name LIKE '\\_transient\\_timeout\\_t2x\\_%'" );
	wp_cache_flush();
}
$r['move_errors'] = array_slice( $r['move_errors'], 0, 50 );
$r['brand_errors'] = array_slice( $r['brand_errors'], 0, 50 );
echo '@@JSON@@' . wp_json_encode( $r );
