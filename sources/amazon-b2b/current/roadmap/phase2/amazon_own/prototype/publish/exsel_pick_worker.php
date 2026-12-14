<?php
/**
 * Publish one batch of built pick pages into WooCommerce (run with wp eval-file).
 *
 *   wp eval-file exsel_pick_worker.php <staging_dir> [dry-run] --user=<admin id>
 *
 * <staging_dir>/payloads/<ean>.json  one payload per product (written by publish_pick_pages.py)
 * <staging_dir>/media/<ean>/img-NN.jpg  the optimised 1600 px gallery
 *
 * Per product (M10b, 2026-11-30): the target is the one decided on the PC through the UPI (upi_publish.py: product_key
 * first, then the store's listing of that product); a simple product is created only for a RESOLVED product with no
 * listing on this store. Nothing is found by GTIN or SKU here; every refusal writes nothing. Write the theme2exsel data contract (title, short description =
 * bullets, description, GTIN, ff_specs, ff_documents, ff_box_contents, ff_reasons, brand,
 * category, gallery) and publish. No price is ever written (enquiry-only). The values a field
 * held before are returned in the receipt so every change can be undone; every product touched
 * carries _exsel_pick_batch. One JSON receipt line per product on stdout.
 *
 * @package theme2exsel
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit( 1 );
}

$args    = isset( $args ) ? $args : array();
$dir     = rtrim( (string) ( $args[0] ?? '' ), '/' );
$dry_run = in_array( 'dry-run', $args, true );
// meta-only (2026-10-10): rewrite the ff_* data fields of products that already exist; nothing else
$meta_only = in_array( 'meta-only', $args, true );
$rights_only = in_array( 'rights-only', $args, true );
// hold (controller 2026-11-30): no page is public before it passes the page gate. A new product is created PRIVATE and an
// existing one keeps whatever status it has; release_passed.py publishes the pages the gate passes
$hold = in_array( 'hold', $args, true );
if ( ! $dir || ! is_dir( $dir . '/payloads' ) ) {
	WP_CLI::error( 'staging dir with payloads/ required' );
}
require_once ABSPATH . 'wp-admin/includes/file.php';
require_once ABSPATH . 'wp-admin/includes/media.php';
require_once ABSPATH . 'wp-admin/includes/image.php';

$batch = basename( $dir );

// 2026-11-30: a SKU from a source record is often a model number or a placeholder ("1", "123", "Does Not Apply",
// "Vinyl Ink"), shared by unrelated products or by every shade of one range. Such a SKU identifies nothing.
function exsel_sku_usable( $sku ) {
	$s = strtolower( trim( (string) $sku ) );
	if ( strlen( $s ) < 4 || ! preg_match( '/[0-9]/', $s ) ) {
		return false;
	}
	return ! in_array( $s, array( 'does not apply', 'not applicable', 'n/a', 'none', 'null', 'unknown' ), true );
}

/**
 * M10b (2026-11-30): the product this payload may write, as decided on the PC through the UPI (upi_publish.decide()):
 * never a lookup by GTIN or SKU. Returns the post id to update, or 0 to create (full mode only); throws on every refusal
 * (AMBIGUOUS, CONFLICT, UNKNOWN, INVALID, a missing decision, or a decided listing that is no longer a live product).
 */
function exsel_upi_target( $p, $mode ) {
	$u      = ( isset( $p['upi'] ) && is_array( $p['upi'] ) ) ? $p['upi'] : array();
	$status = (string) ( $u['status'] ?? 'MISSING' );
	$reason = (string) ( $u['reason'] ?? '' );
	if ( 'RESOLVED' !== $status || empty( $p['product_key'] ) ) {
		throw new Exception( 'UPI ' . $status . ': ' . ( '' !== $reason ? $reason : 'no resolved product_key' ) . '; nothing written' );
	}
	$action = (string) ( $u['action'] ?? '' );
	if ( 'update' === $action ) {
		$id   = (int) ( $u['post_id'] ?? 0 );
		$post = $id > 0 ? get_post( $id ) : null;
		if ( ! $post || 'product' !== $post->post_type || in_array( $post->post_status, array( 'trash', 'auto-draft' ), true ) ) {
			throw new Exception( 'UPI listing ' . $id . ' is not a live product on this store; nothing written' );
		}
		// the listing must still carry the identity the census read when the UPI decided (Codex M10b r1)
		$now = array( 'sku' => (string) get_post_meta( $id, '_sku', true ), 'stamp' => (string) get_post_meta( $id, 'exsel_universal_id', true ),
			'gtins' => array() );
		foreach ( array( '_global_unique_id', 'ff_ean', 'envision_gtin14', 'exsel_gtin14' ) as $key ) {
			$v = trim( (string) get_post_meta( $id, $key, true ) );
			if ( '' !== $v ) {
				$now['gtins'][ $key ] = $v;
			}
		}
		$then = ( isset( $u['fingerprint'] ) && is_array( $u['fingerprint'] ) ) ? $u['fingerprint'] : null;
		if ( null === $then || (string) ( $then['sku'] ?? '' ) !== $now['sku'] || (string) ( $then['stamp'] ?? '' ) !== $now['stamp']
			|| (array) ( $then['gtins'] ?? array() ) != $now['gtins'] ) {
			throw new Exception( 'UPI listing ' . $id . ' changed identity since the census; nothing written' );
		}
		return $id;
	}
	if ( 'create' === $action && 'full' === $mode ) {
		return 0;
	}
	throw new Exception( 'UPI decision ' . ( '' === $action ? 'missing' : $action ) . ' in ' . $mode . ' mode: ' . $reason . '; nothing written' );
}

function exsel_term( $taxonomy, $name, $create ) {
	$name = trim( (string) $name );
	if ( '' === $name ) {
		return 0;
	}
	$t = get_term_by( 'name', $name, $taxonomy );
	if ( $t ) {
		return (int) $t->term_id;
	}
	if ( ! $create ) {
		return 0;
	}
	$r = wp_insert_term( $name, $taxonomy );
	return is_wp_error( $r ) ? 0 : (int) $r['term_id'];
}

function exsel_attachment( $file, $key, $post_id, $dry_run ) {
	$found = get_posts( array( 'post_type' => 'attachment', 'meta_key' => '_exsel_src', 'meta_value' => $key,
		'posts_per_page' => 1, 'fields' => 'ids', 'post_status' => 'any' ) );
	if ( $found ) {
		return (int) $found[0];
	}
	if ( $dry_run ) {
		return -1;
	}
	$tmp = wp_tempnam( basename( $file ) );
	copy( $file, $tmp );
	$id = media_handle_sideload( array( 'name' => basename( $file ), 'tmp_name' => $tmp ), $post_id );
	if ( is_wp_error( $id ) ) {
		@unlink( $tmp );
		return 0;
	}
	update_post_meta( $id, '_exsel_src', $key );
	return (int) $id;
}

function exsel_json( $value ) {
	return wp_json_encode( $value, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE );
}

// ff_* data fields => payload keys. ff_faq / ff_videos / ff_similar feed the theme's product
// questions, video and similar-products sections (2026-10-10).
$exsel_meta_map = array(
	'ff_specs' => 'specs', 'ff_documents' => 'documents', 'ff_box_contents' => 'box', 'ff_reasons' => 'reasons',
	'ff_faq' => 'faq', 'ff_videos' => 'videos', 'ff_similar' => 'similar',
);

/**
 * Write one JSON data field and read it back. update_post_meta() unslashes its value, which
 * turned every escaped quote (27\" and the like) into a bare one and broke the JSON of 22 products'
 * specifications on 2026-10-09; wp_slash() hands it the value it will unslash back to the JSON.
 * Returns true when the stored value decodes to the same data.
 */
function exsel_meta_write( $id, $meta, $value ) {
	$json = exsel_json( $value );
	update_post_meta( $id, $meta, wp_slash( $json ) );
	return json_decode( (string) get_post_meta( $id, $meta, true ), true ) === json_decode( $json, true );
}

$files = glob( $dir . '/payloads/*.json' );
sort( $files );
foreach ( $files as $pf ) {
	$p    = json_decode( file_get_contents( $pf ), true );
	$ean  = (string) ( $p['ean'] ?? '' );
	$asin = (string) ( $p['asin'] ?? '' );
	$out  = array( 'ean' => $ean, 'asin' => $asin, 'batch' => $batch, 'dry_run' => $dry_run,
		'product_key' => $p['product_key'] ?? null, 'upi_status' => $p['upi']['status'] ?? null );
	try {
		$id = exsel_upi_target( $p, $rights_only ? 'rights-only' : ( $meta_only ? 'meta-only' : 'full' ) );
		$out['action'] = $id ? 'update' : 'create';
		$out['found_by'] = 'upi';
		if ( $rights_only ) {
			if ( ! $id ) {
				throw new Exception( 'rights-only: existing product not found' );
			}
			$product = wc_get_product( $id );
			if ( ! $product ) {
				throw new Exception( 'rights-only: product could not be loaded' );
			}
			$rights = $p['rights'] ?? array();
			$changes = array();
			if ( array_key_exists( 'bullets', $rights ) ) {
				$expected = '<ul><li>' . implode( '</li><li>', array_map( 'esc_html', (array) $rights['bullets'] ) ) . '</li></ul>';
				$current = $product->get_short_description( 'edit' );
				if ( $current !== $expected && '' !== $current ) {
					throw new Exception( 'rights-only: bullets differ from the attributed source; manual review required' );
				}
				$out['before']['bullets'] = $current;
				if ( '' !== $current ) {
					$changes['bullets'] = '';
				}
			}
			if ( array_key_exists( 'description', $rights ) ) {
				$expected = wpautop( esc_html( (string) $rights['description'] ) );
				$current = $product->get_description( 'edit' );
				if ( $current !== $expected && '' !== $current ) {
					throw new Exception( 'rights-only: description differs from the attributed source; manual review required' );
				}
				$out['before']['description'] = $current;
				if ( '' !== $current ) {
					$changes['description'] = '';
				}
			}
			if ( array_key_exists( 'box', $rights ) ) {
				$current = (string) get_post_meta( $id, 'ff_box_contents', true );
				$box_data = json_decode( $current, true );
				if ( $box_data !== $rights['box'] && array() !== $box_data ) {
					throw new Exception( 'rights-only: box differs from the attributed source; manual review required' );
				}
				$out['before']['ff_box_contents'] = $current;
				if ( array() !== $box_data ) {
					$changes['box'] = array();
				}
				$faq_raw = (string) get_post_meta( $id, 'ff_faq', true );
				$faq = json_decode( $faq_raw, true );
				if ( ! is_array( $faq ) ) {
					throw new Exception( 'rights-only: live FAQ is not valid JSON' );
				}
				$faq_kept = array_values( array_filter( $faq, function ( $item ) {
					return ! is_array( $item ) || ( $item['q'] ?? '' ) !== 'What is in the box?';
				} ) );
				if ( count( $faq_kept ) < count( $faq ) ) {
					$out['before']['ff_faq'] = $faq_raw;
					$changes['faq'] = $faq_kept;
				}
			}
			if ( array_key_exists( 'specs', $rights ) ) {
				$current = (string) get_post_meta( $id, 'ff_specs', true );
				$groups = json_decode( $current, true );
				if ( ! is_array( $groups ) ) {
					throw new Exception( 'rights-only: live specs are not valid JSON' );
				}
				$kept = array_values( array_filter( $groups, function ( $group ) use ( $rights ) {
					return ! is_array( $group ) || ( $group['group'] ?? '' ) !== $rights['specs'];
				} ) );
				$out['before']['ff_specs'] = $current;
				if ( count( $kept ) < count( $groups ) ) {
					$changes['specs'] = $kept;
				}
			}
			$out['action'] = 'rights-only';
			$out['post_id'] = $id;
			$out['permalink'] = get_permalink( $id );
			$out['would_write'] = array_keys( $changes );
			if ( ! $dry_run ) {
				if ( array_key_exists( 'bullets', $changes ) ) {
					$product->set_short_description( '' );
				}
				if ( array_key_exists( 'description', $changes ) ) {
					$product->set_description( '' );
				}
				if ( array_key_exists( 'bullets', $changes ) || array_key_exists( 'description', $changes ) ) {
					$product->save();
				}
				if ( array_key_exists( 'box', $changes ) && ! exsel_meta_write( $id, 'ff_box_contents', $changes['box'] ) ) {
					throw new Exception( 'rights-only: box did not read back' );
				}
				if ( array_key_exists( 'specs', $changes ) && ! exsel_meta_write( $id, 'ff_specs', $changes['specs'] ) ) {
					throw new Exception( 'rights-only: specs did not read back' );
				}
				if ( array_key_exists( 'faq', $changes ) && ! exsel_meta_write( $id, 'ff_faq', $changes['faq'] ) ) {
					throw new Exception( 'rights-only: FAQ did not read back' );
				}
				clean_post_cache( $id );
			}
			$out['ok'] = true;
			echo exsel_json( $out ) . "\n";
			continue;
		}
		if ( $meta_only ) {
			if ( ! $id ) {
				throw new Exception( 'meta-only: no product found for this GTIN/SKU; nothing created' );
			}
			$out['action'] = 'meta-only';
			$fields = array();
			foreach ( $exsel_meta_map as $meta => $field ) {
				if ( ! empty( $p[ $field ] ) ) {
					$fields[ $meta ] = $p[ $field ];
					$out['before'][ $meta ] = get_post_meta( $id, $meta, true );
				}
			}
			if ( $dry_run ) {
				$out['would_write'] = array_keys( $fields );
				$out['ok'] = true;
				echo exsel_json( $out ) . "
";
				continue;
			}
			$out['written'] = array();
			foreach ( $fields as $meta => $value ) {
				if ( ! exsel_meta_write( $id, $meta, $value ) ) {
					throw new Exception( $meta . ' did not read back as the JSON written' );
				}
				$out['written'][] = $meta;
			}
			clean_post_cache( $id );
			$out['post_id']   = $id;
			$out['permalink'] = get_permalink( $id );
			$out['ok']        = true;
			echo exsel_json( $out ) . "
";
			continue;
		}
		$product = $id ? wc_get_product( $id ) : new WC_Product_Simple();
		if ( ! $product ) {
			throw new Exception( 'product ' . $id . ' could not be loaded' );
		}
		if ( $id ) {
			$out['before'] = array(
				'title' => $product->get_name(), 'status' => $product->get_status(),
				'short_description' => $product->get_short_description(), 'description' => $product->get_description(),
				'image_id' => $product->get_image_id(), 'gallery' => $product->get_gallery_image_ids(),
				'ff_specs' => get_post_meta( $id, 'ff_specs', true ), 'ff_documents' => get_post_meta( $id, 'ff_documents', true ),
				'ff_box_contents' => get_post_meta( $id, 'ff_box_contents', true ), 'ff_reasons' => get_post_meta( $id, 'ff_reasons', true ),
				'ff_faq' => get_post_meta( $id, 'ff_faq', true ), 'ff_videos' => get_post_meta( $id, 'ff_videos', true ), 'ff_similar' => get_post_meta( $id, 'ff_similar', true ),
				'categories' => wp_get_object_terms( $id, 'product_cat', array( 'fields' => 'ids' ) ),
				'gtin' => method_exists( $product, 'get_global_unique_id' ) ? $product->get_global_unique_id() : '',
			);
		}
		$product->set_name( (string) $p['title'] );
		if ( ! $id ) {
			// a new product takes the source SKU only when it is a real SKU nobody holds, else the EAN, else none
			$new_sku = '';
			foreach ( array( $asin, $ean ) as $cand ) {
				if ( '' !== $cand && exsel_sku_usable( $cand ) && wc_product_has_unique_sku( 0, $cand ) ) {
					$new_sku = $cand;
					break;
				}
			}
			if ( $new_sku !== $asin ) {
				$out['sku_note'] = '' === $new_sku ? 'no free usable SKU; created without one' : 'SKU set to the EAN';
			}
			if ( '' !== $new_sku ) {
				$product->set_sku( $new_sku );
			}
		}
		$bullets = array_values( array_filter( array_map( 'strval', (array) ( $p['bullets'] ?? array() ) ) ) );
		if ( $bullets ) {
			$product->set_short_description( '<ul><li>' . implode( '</li><li>', array_map( 'esc_html', $bullets ) ) . '</li></ul>' );
		}
		if ( ! empty( $p['description'] ) ) {
			$product->set_description( wpautop( esc_html( (string) $p['description'] ) ) );
		}
		if ( ! $id && ( '' === ltrim( $ean, '0' ) || ! method_exists( $product, 'set_global_unique_id' ) ) ) {
			throw new Exception( 'create needs a GTIN this store can hold; nothing written' );   // Codex M10b r1
		}
		if ( method_exists( $product, 'set_global_unique_id' ) && $ean ) {
			$current = $product->get_global_unique_id();
			if ( '' === $current || $current === $ean ) {
				try {
					$product->set_global_unique_id( $ean );
				} catch ( Exception $e ) {
					if ( ! $id ) {   // M10b: a new product never goes out without its GTIN (a duplicate GTIN is a store conflict)
						throw new Exception( 'GTIN ' . $ean . ' refused on create: ' . $e->getMessage() . '; nothing written' );
					}
					$out['gtin_note'] = $e->getMessage();
				}
			}
		}
		if ( ! $hold ) {
			$product->set_status( 'publish' );
		} elseif ( ! $id ) {
			$product->set_status( 'private' );
		}
		$product->set_catalog_visibility( 'visible' );
		// prices are never touched: a new product is created without one (enquiry-only) and an
		// existing product keeps whatever price it already has
		if ( $dry_run ) {
			$out['would_write'] = array_keys( array_filter( array(
				'bullets' => $bullets, 'description' => $p['description'] ?? '', 'specs' => $p['specs'] ?? array(),
				'documents' => $p['documents'] ?? array(), 'box' => $p['box'] ?? array(), 'images' => $p['images'] ?? array() ) ) );
			echo exsel_json( $out ) . "\n";
			continue;
		}
		$id = $product->save();
		$out['post_id'] = $id;
		foreach ( $exsel_meta_map as $meta => $field ) {
			if ( ! empty( $p[ $field ] ) && ! exsel_meta_write( $id, $meta, $p[ $field ] ) ) {
				throw new Exception( $meta . ' did not read back as the JSON written' );
			}
		}
		update_post_meta( $id, 'ff_ean', $ean );
		update_post_meta( $id, '_exsel_pick_batch', $batch );
		if ( 'create' === $out['action'] && ! empty( $p['upi']['universal_id'] ) ) {
			// the store stamp is the contract's listing link until J09 next runs; a rerun then finds this listing
			update_post_meta( $id, 'exsel_universal_id', (string) $p['upi']['universal_id'] );
			update_post_meta( $id, 'exsel_universal_id_stamp', 'm10b:' . $batch );
		}
		// 2026-11-26: an EXISTING product keeps the category and the single brand the store already gives it (the catalogue
		// was hand-corrected that day; re-publishing a batch had been reverting it and stacking a second brand). A batch
		// changes them on an existing product only with force_category / force_brand, or when the product has none.
		$is_new    = ! isset( $out['before']['title'] );   // the snapshot above is taken only for an existing product
		$has_brand = (bool) wp_get_object_terms( $id, 'product_brand', array( 'fields' => 'ids' ) );
		$cur_cats  = array_map( 'intval', (array) wp_get_object_terms( $id, 'product_cat', array( 'fields' => 'ids' ) ) );
		$has_cat   = (bool) array_diff( $cur_cats, array( (int) get_option( 'default_product_cat' ) ) );
		$brand_id  = exsel_term( 'product_brand', $p['brand'] ?? '', true );
		if ( $brand_id && ( $is_new || ! $has_brand || ! empty( $p['force_brand'] ) ) ) {
			wp_set_object_terms( $id, array( $brand_id ), 'product_brand', false );   // exactly one brand
		}
		$may_set_cat = $is_new || ! $has_cat || ! empty( $p['force_category'] );
		if ( $may_set_cat && empty( $p['category_ids'] ) ) {
			$cat_id = exsel_term( 'product_cat', $p['category'] ?? '', true );
			if ( $cat_id ) {
				wp_set_object_terms( $id, array( $cat_id ), 'product_cat', false );
			}
		}
		// Envision batch 2026-11-06, all optional: category, key-fact attributes, SEO text
		if ( ! empty( $p['category_ids'] ) && $may_set_cat ) {
			$out['before']['category_ids'] = $cur_cats;
			wp_set_object_terms( $id, array_map( 'intval', (array) $p['category_ids'] ), 'product_cat', false );
		} elseif ( ! empty( $p['category_ids'] ) || ! empty( $p['category'] ) ) {
			$out['category_kept'] = $cur_cats;
		}
		if ( ! empty( $p['facts'] ) ) {
			$fresh = wc_get_product( $id );
			$out['before']['attributes'] = array_keys( $fresh->get_attributes() );
			// The key-fact attributes are rewritten as a set, so a renamed fact leaves no stale row. Taxonomy attributes stay.
			$attrs = array_filter( $fresh->get_attributes(), static function ( $attr ) {
				return is_object( $attr ) && $attr->is_taxonomy();
			} );
			foreach ( (array) $p['facts'] as $fact ) {
				$attr = new WC_Product_Attribute();
				$attr->set_id( 0 );
				$attr->set_name( (string) $fact['name'] );
				$attr->set_options( array( (string) $fact['value'] ) );
				$attr->set_visible( true );
				$attr->set_variation( false );
				$attrs[ sanitize_title( (string) $fact['name'] ) ] = $attr;
			}
			$fresh->set_attributes( $attrs );
			$fresh->save();
		}
		foreach ( array( 'title' => '_yoast_wpseo_title', 'description' => '_yoast_wpseo_metadesc' ) as $seo_key => $seo_meta ) {
			if ( ! empty( $p['seo'][ $seo_key ] ) ) {
				$out['before'][ $seo_meta ] = get_post_meta( $id, $seo_meta, true );
				update_post_meta( $id, $seo_meta, wp_slash( (string) $p['seo'][ $seo_key ] ) );
			}
		}
		if ( ! empty( $p['enquiry_only'] ) && 'create' === $out['action'] ) {
			update_post_meta( $id, 'envision_enquiry_only', 'yes' );
		}
		$img_ids = array();
		$have = count( array_filter( array_merge( array( $product->get_image_id() ), $product->get_gallery_image_ids() ) ) );
		$imgs = (array) ( $p['images'] ?? array() );
		if ( count( $imgs ) > $have || ( ! empty( $p['replace_images'] ) && $imgs ) ) {
			foreach ( $imgs as $i => $rel ) {
				$aid = exsel_attachment( $dir . '/media/' . $ean . '/' . $rel, $ean . '/' . $rel, $id, false );
				if ( $aid > 0 ) {
					$img_ids[] = $aid;
					if ( ! empty( $p['image_alts'][ $rel ] ) ) {
						update_post_meta( $aid, '_wp_attachment_image_alt', wp_slash( (string) $p['image_alts'][ $rel ] ) );
					}
				}
			}
			if ( $img_ids ) {
				$product = wc_get_product( $id );
				$product->set_image_id( $img_ids[0] );
				$product->set_gallery_image_ids( array_slice( $img_ids, 1 ) );
				$product->save();
			}
		}
		$out['images_attached'] = count( $img_ids );
		$out['permalink'] = get_permalink( $id );
		$out['ok'] = true;
	} catch ( Exception $e ) {
		$out['ok'] = false;
		$out['error'] = $e->getMessage();
	}
	echo exsel_json( $out ) . "\n";
}
