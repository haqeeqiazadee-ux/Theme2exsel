<?php
/**
 * Envision catalogue fix 2026-11-26. Input: the file named by CF2_DATA (wprun.py sets it), else ~/cf2_data.json:
 *   moves:  [[pid, to_cat, from_cat, [exported cat ids]?], ...]  (refused unless the product's categories still equal the export)
 *   brands: [[pid, "Brand name"], ...]        (exactly one brand per product)
 *   brand_create: ["Name", ...]
 *   private: [pid, ...]                        (services: set to private, founder rule 2026-11-11)
 *   mode: "dry" | "live"
 * Dutch (Polylang) translations of a changed product get the matching NL category and the same brand.
 */
$in   = json_decode( (string) file_get_contents( getenv( 'CF2_DATA' ) ?: getenv( 'HOME' ) . '/cf2_data.json' ), true );
if ( ! is_array( $in ) || ! in_array( $in['mode'] ?? '', array( 'dry', 'live' ), true ) ) {
	WP_CLI::error( 'input missing or mode is not dry|live' );
}
foreach ( array( 'moves', 'brands', 'brand_create', 'private' ) as $k ) {   // whole schema checked before any write
	if ( ! isset( $in[ $k ] ) || ! is_array( $in[ $k ] ) ) {
		WP_CLI::error( "input field '$k' missing or not a list" );
	}
}
// every element is checked here, before any write: one malformed value refuses the whole payload
$pos_id = function ( $v ) {
	return ( is_int( $v ) || ( is_string( $v ) && ctype_digit( $v ) ) ) && (int) $v > 0;
};
foreach ( $in['moves'] as $m ) {
	$ok = is_array( $m ) && count( $m ) >= 3 && $pos_id( $m[0] ?? null ) && $pos_id( $m[1] ?? null ) && $pos_id( $m[2] ?? null );
	if ( $ok && isset( $m[3] ) ) {
		$ok = is_array( $m[3] ) && count( $m[3] ) > 0 && count( array_filter( $m[3], $pos_id ) ) === count( $m[3] );
	}
	if ( ! $ok ) {
		WP_CLI::error( 'bad move row: ' . wp_json_encode( $m ) );
	}
}
foreach ( $in['brands'] as $b ) {
	if ( ! is_array( $b ) || count( $b ) < 2 || ! $pos_id( $b[0] ?? null ) || ! is_string( $b[1] ?? null ) || '' === trim( $b[1] ) ) {
		WP_CLI::error( 'bad brand row: ' . wp_json_encode( $b ) );
	}
}
foreach ( $in['brand_create'] as $name ) {
	if ( ! is_string( $name ) || '' === trim( $name ) ) {
		WP_CLI::error( 'bad brand_create value: ' . wp_json_encode( $name ) );
	}
}
foreach ( $in['private'] as $pid ) {
	if ( ! $pos_id( $pid ) ) {
		WP_CLI::error( 'bad private id: ' . wp_json_encode( $pid ) );
	}
}
$is_product = function ( $id ) {
	return $id > 0 && 'product' === get_post_type( $id );
};
// a write counts only when WordPress confirms it
$set_terms = function ( $id, $terms, $tax ) use ( &$r ) {
	$res = wp_set_object_terms( $id, $terms, $tax, false );
	if ( is_wp_error( $res ) ) {
		$r['errors'][] = array( $id, $tax . ': ' . $res->get_error_message() );
		return false;
	}
	return true;
};
$live = 'live' === $in['mode'];
$r    = array( 'mode' => $in['mode'], 'moved' => 0, 'nl_moved' => 0, 'brand_set' => 0, 'nl_brand_set' => 0, 'brand_created' => array(),
	'privated' => 0, 'errors' => array(), 'reindexed' => 0 );
wp_defer_term_counting( true );
$touched = array();
$nl_of = function ( $pid ) {
	if ( ! function_exists( 'pll_get_post' ) ) {
		return 0;
	}
	$t = (int) pll_get_post( $pid, 'nl' );
	return ( $t && $t !== $pid ) ? $t : 0;
};

foreach ( $in['moves'] as $m ) {
	$pid  = (int) $m[0];
	$to   = (int) $m[1];
	$want = isset( $m[3] ) ? array_map( 'intval', (array) $m[3] ) : array( (int) $m[2] );   // the exported category set
	if ( ! $is_product( $pid ) ) {
		$r['errors'][] = array( $pid, 'not a product' );
		continue;
	}
	$cur = array_map( 'intval', (array) wp_get_object_terms( $pid, 'product_cat', array( 'fields' => 'ids' ) ) );
	sort( $cur );
	sort( $want );
	if ( $cur !== $want ) {   // any change since the export (added, removed or replaced) is refused
		$r['errors'][] = array( $pid, 'category changed since export' );
		continue;
	}
	if ( ! get_term( $to, 'product_cat' ) ) {
		$r['errors'][] = array( $pid, 'target missing ' . $to );
		continue;
	}
	if ( $live && ! $set_terms( $pid, array( $to ), 'product_cat' ) ) {
		continue;
	}
	$r['moved']++;
	$touched[ $pid ] = 1;
	$nl = $nl_of( $pid );
	if ( $nl && $is_product( $nl ) ) {
		$nt = function_exists( 'pll_get_term' ) ? (int) pll_get_term( $to, 'nl' ) : 0;
		if ( ! $nt ) {   // never put an English term on the Dutch copy
			$r['errors'][] = array( $nl, 'no Dutch translation of category ' . $to . '; Dutch copy left unchanged' );
		} elseif ( ! $live || $set_terms( $nl, array( $nt ), 'product_cat' ) ) {
			$r['nl_moved']++;
			$touched[ $nl ] = 1;
		}
	}
}

$bid = array();
foreach ( get_terms( array( 'taxonomy' => 'product_brand', 'hide_empty' => false ) ) as $t ) {
	$bid[ html_entity_decode( $t->name ) ] = (int) $t->term_id;
}
foreach ( $in['brand_create'] as $name ) {
	if ( isset( $bid[ $name ] ) ) {
		continue;
	}
	if ( $live ) {
		$res = wp_insert_term( $name, 'product_brand' );
		if ( is_wp_error( $res ) ) {
			$r['errors'][] = array( 0, 'brand create ' . $name . ': ' . $res->get_error_message() );
			continue;
		}
		$bid[ $name ] = (int) $res['term_id'];
	} else {
		$bid[ $name ] = -1;
	}
	$r['brand_created'][] = $name;
}
foreach ( $in['brands'] as $b ) {
	$pid = (int) $b[0];
	if ( ! $is_product( $pid ) ) {
		$r['errors'][] = array( $pid, 'not a product' );
		continue;
	}
	if ( empty( $bid[ $b[1] ] ) ) {
		$r['errors'][] = array( $pid, 'no brand term ' . $b[1] );
		continue;
	}
	if ( $live && ! $set_terms( $pid, array( $bid[ $b[1] ] ), 'product_brand' ) ) {
		continue;
	}
	$r['brand_set']++;
	$touched[ $pid ] = 1;
	$nl = $nl_of( $pid );
	if ( $nl && $is_product( $nl ) && ( ! $live || $set_terms( $nl, array( $bid[ $b[1] ] ), 'product_brand' ) ) ) {
		$r['nl_brand_set']++;
		$touched[ $nl ] = 1;
	}
}

foreach ( $in['private'] as $pid ) {
	$pid = (int) $pid;
	if ( ! $is_product( $pid ) ) {
		$r['errors'][] = array( $pid, 'not a product' );
		continue;
	}
	if ( 'publish' !== get_post_status( $pid ) ) {
		continue;
	}
	if ( $live ) {
		$res = wp_update_post( array( 'ID' => $pid, 'post_status' => 'private' ), true );
		if ( is_wp_error( $res ) || 'private' !== get_post_status( $pid ) ) {
			$r['errors'][] = array( $pid, 'could not set private' );
			continue;
		}
	}
	$r['privated']++;
}

wp_defer_term_counting( false );
if ( $live ) {
	foreach ( array_keys( $touched ) as $pid ) {
		clean_post_cache( $pid );
		do_action( 'aws_force_reindex_product', $pid );
		$r['reindexed']++;
	}
	foreach ( array( 'product_cat', 'product_brand' ) as $tax ) {
		wp_update_term_count_now( get_terms( array( 'taxonomy' => $tax, 'hide_empty' => false, 'fields' => 'ids' ) ), $tax );
	}
	if ( function_exists( '_wc_term_recount' ) ) {
		_wc_term_recount( get_terms( array( 'taxonomy' => 'product_cat', 'hide_empty' => false ) ), get_taxonomy( 'product_cat' ), true, false );
	}
	delete_transient( 'wc_term_counts' );
	global $wpdb;
	$wpdb->query( "DELETE FROM {$wpdb->options} WHERE option_name LIKE '\\_transient\\_catv2f\\_%' OR option_name LIKE '\\_transient\\_timeout\\_catv2f\\_%' OR option_name LIKE '\\_transient\\_t2x\\_%' OR option_name LIKE '\\_transient\\_timeout\\_t2x\\_%'" );
	wp_cache_flush();
}
$r['errors'] = array_slice( $r['errors'], 0, 60 );
echo '@@JSON@@' . wp_json_encode( $r );
if ( $r['errors'] ) {
	exit( 1 );   // any refused or failed item makes the run non-zero
}
