<?php
/**
 * yousell.online E5 services build (2026-10-27). Run by scripts/oneshot/yousell_e5_build.py:
 *   wp eval-file e5_build.php <payload.json>
 * payload.mode: dry-run (read and plan only), apply (write), rollback (restore payload.receipt).
 * Echoes one JSON object: before-state, planned/applied operations, created ids.
 */

$d     = json_decode( file_get_contents( $args[0] ), true );
$mode  = $d['mode'];
$apply = 'apply' === $mode;
$out   = array( 'mode' => $mode, 'before' => array(), 'ops' => array(), 'created' => array(), 'warnings' => array() );
kses_remove_filters(); // CLI has no user; keep our markup (classes, details/summary) intact.

function ys_page_state( $id ) {
	$p = get_post( $id );
	if ( ! $p ) {
		return null;
	}
	return array( 'id' => $id, 'title' => $p->post_title, 'status' => $p->post_status, 'name' => $p->post_name,
		'content' => $p->post_content, 'edit_mode' => get_post_meta( $id, '_elementor_edit_mode', true ),
		'template' => get_post_meta( $id, '_wp_page_template', true ) );
}

function ys_resolve( $html, $links, $forms ) {
	return preg_replace_callback( '/\{\{(product|form):([a-z0-9-]+)\}\}/', function ( $m ) use ( $links, $forms ) {
		$map = 'product' === $m[1] ? $links : $forms;
		return isset( $map[ $m[2] ] ) ? $map[ $m[2] ] : $m[0];
	}, $html );
}

function ys_find( $post_type, $meta_key, $value ) {
	$ids = get_posts( array( 'post_type' => $post_type, 'post_status' => 'any', 'meta_key' => $meta_key,
		'meta_value' => $value, 'numberposts' => 1, 'fields' => 'ids' ) );
	return $ids ? (int) $ids[0] : 0;
}

function ys_purge() {
	if ( class_exists( '\Elementor\Plugin' ) ) {
		\Elementor\Plugin::$instance->files_manager->clear_cache();
	}
	do_action( 'litespeed_purge_all' );
	if ( function_exists( 'wp_cache_clear_cache' ) ) {
		wp_cache_clear_cache();
	}
	if ( function_exists( 'wc_delete_product_transients' ) ) {
		wc_delete_product_transients();
	}
}

/* ------------------------------------------------------------------ rollback */
if ( 'rollback' === $mode ) {
	$r = $d['receipt'];
	foreach ( $r['before']['options'] as $k => $v ) {
		false === $v ? delete_option( $k ) : update_option( $k, $v );
	}
	foreach ( $r['before']['pages'] as $pg ) {
		wp_update_post( array( 'ID' => $pg['id'], 'post_title' => $pg['title'], 'post_content' => $pg['content'], 'post_status' => $pg['status'], 'post_name' => $pg['name'] ) );
		'' === $pg['edit_mode'] ? delete_post_meta( $pg['id'], '_elementor_edit_mode' ) : update_post_meta( $pg['id'], '_elementor_edit_mode', $pg['edit_mode'] );
		update_post_meta( $pg['id'], '_wp_page_template', $pg['template'] );
	}
	foreach ( $r['before']['retired_products'] as $id => $status ) {
		wp_update_post( array( 'ID' => (int) $id, 'post_status' => $status ) );
	}
	foreach ( $r['before']['elementor'] as $id => $data ) {
		update_post_meta( (int) $id, '_elementor_data', wp_slash( $data ) );
	}
	foreach ( (array) ( $r['before']['menu_order'] ?? array() ) as $id => $pos ) {
		wp_update_post( array( 'ID' => (int) $id, 'menu_order' => (int) $pos ) );
	}
	foreach ( (array) ( $r['before']['theme_options'] ?? array() ) as $t ) {
		$arr = (array) get_option( $t['option'] );
		$arr[ $t['key'] ] = $t['value'];
		update_option( $t['option'], $arr );
	}
	foreach ( (array) ( $r['before']['seo'] ?? array() ) as $id => $s ) {
		update_post_meta( (int) $id, '_yoast_wpseo_title', $s['title'] );
		update_post_meta( (int) $id, '_yoast_wpseo_metadesc', $s['desc'] );
	}
	foreach ( array( 'products', 'pages', 'forms', 'menu_items' ) as $kind ) {
		foreach ( (array) ( $r['created'][ $kind ] ?? array() ) as $id ) {
			wp_trash_post( (int) $id );
		}
	}
	ys_purge();
	$out['ops'][] = 'rolled back';
	echo wp_json_encode( $out );
	return;
}

/* ------------------------------------------------------------------ options */
$opt_keys = array( 'ys_e5_redirects', 'woocommerce_price_display_suffix', 'woocommerce_terms_page_id', 'wp_page_for_privacy_policy',
	'woocommerce_feature_order_attribution_enabled', 'apply_airlift_optimizations' );
foreach ( $opt_keys as $k ) {
	$out['before']['options'][ $k ] = get_option( $k );
}

/* ------------------------------------------------------------------ retire old products and pages (paths captured while published) */
$redirects = array_merge( (array) get_option( 'ys_e5_redirects', array() ), (array) $d['redirects'] ); // re-runs keep earlier paths
$out['before']['retired_products'] = array();
foreach ( $d['retire_products'] as $id ) {
	$p = get_post( $id );
	if ( ! $p || 'product' !== $p->post_type ) {
		$out['warnings'][] = "retire product $id not found";
		continue;
	}
	$out['before']['retired_products'][ $id ] = $p->post_status;
	if ( 'publish' === $p->post_status ) {
		$redirects[ trailingslashit( wp_make_link_relative( get_permalink( $id ) ) ) ] = '/price-plans/';
	}
	$out['ops'][] = "draft product $id {$p->post_name}";
	if ( $apply ) {
		wp_update_post( array( 'ID' => $id, 'post_status' => 'draft' ) );
	}
}
$out['before']['pages'] = array();
foreach ( $d['retire_pages'] as $id ) {
	$st = ys_page_state( $id );
	if ( ! $st ) {
		$out['warnings'][] = "retire page $id not found";
		continue;
	}
	$out['before']['pages'][] = $st;
	$redirects[ '/' . $st['name'] . '/' ] = '/price-plans/';
	$out['ops'][] = "draft page $id {$st['name']}";
	if ( $apply ) {
		wp_update_post( array( 'ID' => $id, 'post_status' => 'draft' ) );
	}
}

/* ------------------------------------------------------------------ product category */
$term = term_exists( 'services', 'product_cat' );
if ( ! $term && $apply ) {
	$term = wp_insert_term( 'Services', 'product_cat', array( 'slug' => 'services' ) );
	$out['created']['term'] = is_wp_error( $term ) ? null : (int) $term['term_id'];
}
$term_id = $term && ! is_wp_error( $term ) ? (int) $term['term_id'] : 0;

/* ------------------------------------------------------------------ products (pass 1: create/update without links) */
$ids = array();
foreach ( $d['products'] as $p ) {
	$id = ys_find( 'product', '_ys_key', $p['key'] );
	$out['ops'][] = ( $id ? "update product $id " : 'create product ' ) . $p['key'] . ' £' . $p['price'];
	if ( ! $apply ) {
		$ids[ $p['key'] ] = $id;
		continue;
	}
	$prod = $id ? wc_get_product( $id ) : new WC_Product_Simple();
	$prod->set_name( $p['name'] );
	$prod->set_slug( $p['slug'] );
	$prod->set_status( 'publish' );
	$prod->set_regular_price( (string) $p['price'] );
	$prod->set_virtual( true );
	$prod->set_sold_individually( true );
	$prod->set_tax_status( 'taxable' );
	$prod->set_catalog_visibility( $p['hidden'] ? 'hidden' : 'visible' );
	$prod->set_menu_order( (int) $p['order'] );
	if ( $term_id ) {
		$prod->set_category_ids( array( $term_id ) );
	}
	$new_id = $prod->save();
	if ( ! $id ) {
		$out['created']['products'][] = $new_id;
		update_post_meta( $new_id, '_ys_on_sale', 'no' );
	}
	update_post_meta( $new_id, '_ys_key', $p['key'] );
	update_post_meta( $new_id, '_ys_class', $p['cls'] );
	$ids[ $p['key'] ] = $new_id;
}
$links = array();
foreach ( $ids as $k => $id ) {
	$links[ $k ] = $id ? wp_make_link_relative( get_permalink( $id ) ) : '/product/' . $k . '/';
}

/* ------------------------------------------------------------------ contact forms */
$forms = array();
foreach ( $d['forms'] as $key => $f ) {
	$id = ys_find( 'wpcf7_contact_form', '_ys_form', $key );
	$out['ops'][] = ( $id ? "update form $id " : 'create form ' ) . $key;
	if ( ! $apply || ! class_exists( 'WPCF7_ContactForm' ) ) {
		$forms[ $key ] = '[form:' . $key . ']';
		continue;
	}
	$cf = $id ? WPCF7_ContactForm::get_instance( $id ) : WPCF7_ContactForm::get_template( array( 'title' => $f['title'] ) );
	$cf->set_title( $f['title'] );
	$cf->set_properties( array(
		'form' => $f['form'],
		'mail' => array( 'active' => true, 'subject' => $f['subject'], 'sender' => '[_site_title] <wordpress@yousell.online>',
			'recipient' => 'admin@yousell.online', 'body' => $f['body'], 'additional_headers' => 'Reply-To: [your-email]',
			'attachments' => '', 'use_html' => false, 'exclude_blank' => false ),
	) );
	$fid = $cf->save();
	if ( ! $id ) {
		$out['created']['forms'][] = $fid;
	}
	update_post_meta( $fid, '_ys_form', $key );
	$forms[ $key ] = WPCF7_ContactForm::get_instance( $fid )->shortcode();
}

/* ------------------------------------------------------------------ products (pass 2: descriptions with links) */
if ( $apply ) {
	foreach ( $d['products'] as $p ) {
		$prod = wc_get_product( $ids[ $p['key'] ] );
		$prod->set_description( ys_resolve( $p['description'], $links, $forms ) );
		$prod->set_short_description( ys_resolve( $p['short'], $links, $forms ) );
		$prod->save();
	}
}

/* ------------------------------------------------------------------ pages */
$admins = get_users( array( 'role' => 'administrator', 'number' => 1, 'fields' => 'ID' ) );
foreach ( $d['pages'] as $pg ) {
	$id = isset( $pg['id'] ) ? (int) $pg['id'] : 0;
	if ( ! $id ) {
		$found = get_page_by_path( $pg['slug'], OBJECT, 'page' );
		$id    = $found ? $found->ID : 0;
	}
	if ( $id ) {
		$out['before']['pages'][] = ys_page_state( $id );
	}
	$out['ops'][] = ( $id ? "update page $id " : 'create page ' ) . $pg['slug'];
	if ( ! $apply ) {
		continue;
	}
	$content = ys_resolve( $pg['content'], $links, $forms );
	if ( $id ) {
		wp_update_post( array( 'ID' => $id, 'post_title' => $pg['title'], 'post_content' => $content, 'post_status' => 'publish' ) );
	} else {
		$id = wp_insert_post( array( 'post_type' => 'page', 'post_title' => $pg['title'], 'post_name' => $pg['slug'],
			'post_content' => $content, 'post_status' => 'publish', 'post_author' => $admins ? (int) $admins[0] : 1 ) );
		$out['created']['pages'][] = $id;
	}
	delete_post_meta( $id, '_elementor_edit_mode' );
	update_post_meta( $id, '_wp_page_template', $pg['template'] );
	$out['page_ids'][ $pg['slug'] ] = $id;
}

/* ------------------------------------------------------------------ terms & conditions: replace sections, append cancellation */
$tc = ys_page_state( (int) $d['terms']['page_id'] );
if ( $tc ) {
	$out['before']['pages'][] = $tc;
	$c = $tc['content'];
	foreach ( $d['terms']['sections'] as $num => $html ) {
		$pattern = '#(<h2[^>]*>\s*<strong>' . preg_quote( (string) $num, '#' ) . '\.\s[^<]*</strong>\s*</h2>)(.*?)(?=<h2)#s';
		$c       = preg_replace_callback( $pattern, function ( $m ) use ( $html ) { return $m[1] . "\n" . $html . "\n"; }, $c, 1, $n );
		$out['ops'][] = "terms section $num: " . ( $n ? 'replaced' : 'NOT FOUND' );
		if ( ! $n ) {
			$out['warnings'][] = "terms section $num not found";
		}
	}
	if ( false === strpos( $c, 'id="cancellation"' ) ) {
		$c .= "\n" . $d['terms']['append'];
		$out['ops'][] = 'terms: append section 17';
	}
	if ( $apply ) {
		wp_update_post( array( 'ID' => $tc['id'], 'post_content' => $c ) );
	}
}

/* ------------------------------------------------------------------ checkout notice */
$co = ys_page_state( (int) $d['checkout']['page_id'] );
if ( $co && false === strpos( $co['content'], 'ys-checkout-note' ) ) {
	$out['before']['pages'][] = $co;
	$pos = strpos( $co['content'], '<!-- wp:woocommerce/checkout' );
	$out['ops'][] = 'checkout notice: ' . ( false === $pos ? 'NO CHECKOUT BLOCK' : 'insert' );
	if ( $apply && false !== $pos ) {
		wp_update_post( array( 'ID' => $co['id'], 'post_content' => substr_replace( $co['content'], $d['checkout']['note'] . "\n\n", $pos, 0 ) ) );
	}
}

/* ------------------------------------------------------------------ menu */
$menu_id = (int) $d['menu']['id'];
$have    = array_map( function ( $it ) { return (int) $it->object_id; }, (array) wp_get_nav_menu_items( $menu_id ) );
foreach ( $d['menu']['add'] as $item ) {
	$obj = isset( $item['page_id'] ) ? (int) $item['page_id'] : (int) ( $out['page_ids'][ $item['slug'] ] ?? 0 );
	if ( ! $obj && ! $apply ) {
		$out['ops'][] = 'menu add ' . $item['title'] . ' (page created on apply)';
		continue;
	}
	if ( in_array( $obj, $have, true ) ) {
		continue;
	}
	$out['ops'][] = 'menu add ' . $item['title'];
	if ( $apply ) {
		$out['created']['menu_items'][] = wp_update_nav_menu_item( $menu_id, 0, array( 'menu-item-title' => $item['title'],
			'menu-item-object' => 'page', 'menu-item-object-id' => $obj, 'menu-item-type' => 'post_type',
			'menu-item-status' => 'publish', 'menu-item-position' => (int) $item['position'] ) );
	}
}

/* ------------------------------------------------------------------ menu order */
$order = array();
foreach ( $d['menu']['order'] as $i => $ref ) {
	$order[ is_int( $ref ) ? $ref : (int) ( $out['page_ids'][ $ref ] ?? 0 ) ] = $i + 1;
}
$out['before']['menu_order'] = array();
foreach ( (array) wp_get_nav_menu_items( $menu_id ) as $it ) {
	$pos = $order[ (int) $it->object_id ] ?? null;
	if ( null === $pos || (int) $it->menu_order === $pos ) {
		continue;
	}
	$out['before']['menu_order'][ $it->ID ] = (int) $it->menu_order;
	$out['ops'][] = "menu order {$it->title} -> $pos";
	if ( $apply ) {
		wp_update_post( array( 'ID' => $it->ID, 'menu_order' => $pos ) );
	}
}

/* ------------------------------------------------------------------ Yoast titles and descriptions */
$out['before']['seo'] = array();
foreach ( $d['seo'] as $s ) {
	if ( is_int( $s['page'] ) ) {
		$id = $s['page'];
	} elseif ( 0 === strpos( $s['page'], 'product:' ) ) {
		$id = (int) ( $ids[ substr( $s['page'], 8 ) ] ?? 0 );
	} else {
		$id = (int) ( $out['page_ids'][ $s['page'] ] ?? 0 );
	}
	if ( ! $id ) {
		$out['ops'][] = "seo {$s['page']} (page created on apply)";
		continue;
	}
	$out['before']['seo'][ $id ] = array( 'title' => get_post_meta( $id, '_yoast_wpseo_title', true ),
		'desc' => get_post_meta( $id, '_yoast_wpseo_metadesc', true ) );
	$out['ops'][] = "seo page $id";
	if ( $apply ) {
		update_post_meta( $id, '_yoast_wpseo_title', $s['title'] );
		update_post_meta( $id, '_yoast_wpseo_metadesc', $s['desc'] );
	}
}

/* ------------------------------------------------------------------ header/footer templates (text and links) */
global $wpdb;
$out['before']['elementor'] = array();
$rows = $wpdb->get_results( "SELECT pm.post_id FROM {$wpdb->postmeta} pm JOIN {$wpdb->posts} p ON p.ID = pm.post_id
	WHERE pm.meta_key = '_elementor_data' AND p.post_type NOT IN ('page', 'product', 'revision') AND p.post_status = 'publish'", ARRAY_A );
foreach ( $rows as $row ) {
	$id   = (int) $row['post_id'];
	$data = (string) get_post_meta( $id, '_elementor_data', true );
	$new  = str_replace( array_keys( $d['elementor_replace'] ), array_values( $d['elementor_replace'] ), $data, $n );
	if ( $n && null !== json_decode( $new ) ) {
		$out['before']['elementor'][ $id ] = $data;
		$out['ops'][] = "template $id: $n replacements";
		if ( $apply ) {
			update_post_meta( $id, '_elementor_data', wp_slash( $new ) );
		}
	} elseif ( $n ) {
		$out['warnings'][] = "template $id: replacement broke JSON, skipped";
	}
}

/* ------------------------------------------------------------------ theme options (one key inside an options array) */
$out['before']['theme_options'] = array();
foreach ( (array) ( $d['theme_options'] ?? array() ) as $t ) {
	$arr = get_option( $t['option'] );
	if ( ! is_array( $arr ) ) {
		$out['warnings'][] = "theme option {$t['option']} is not an array";
		continue;
	}
	$out['before']['theme_options'][] = array( 'option' => $t['option'], 'key' => $t['key'], 'value' => $arr[ $t['key'] ] ?? null );
	$out['ops'][] = "theme option {$t['option']}[{$t['key']}]";
	if ( $apply ) {
		$arr[ $t['key'] ] = $t['value'];
		update_option( $t['option'], $arr );
	}
}

/* ------------------------------------------------------------------ options last (redirects include retired paths) */
$opts = array( 'ys_e5_redirects' => $redirects, 'woocommerce_price_display_suffix' => 'inc. VAT',
	'woocommerce_terms_page_id' => (string) $d['terms']['page_id'], 'wp_page_for_privacy_policy' => (string) $d['privacy_page_id'],
	// order attribution sets sourcebuster cookies without consent (PECR); the privacy policy says no analytics cookies
	'woocommerce_feature_order_attribution_enabled' => 'no',
	// AirLift delays every stylesheet (inline ones too) behind a critical-CSS snapshot of the old pages, so the new
	// pages painted unstyled for seconds; its plugin reads this option as the on/off switch ("true" = on)
	'apply_airlift_optimizations' => 'false' );
foreach ( $opts as $k => $v ) {
	$out['ops'][] = "option $k";
	if ( $apply ) {
		update_option( $k, $v );
	}
}
if ( $apply ) {
	ys_purge();
}
$out['links'] = $links;
$out['forms'] = $forms;
echo wp_json_encode( $out );
