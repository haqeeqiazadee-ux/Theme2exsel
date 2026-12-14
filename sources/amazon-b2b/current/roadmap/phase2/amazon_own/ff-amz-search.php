<?php
/**
 * Exact product-identifier search bridge.
 *
 * Advanced Woo Search serves useful title/brand/fuzzy results on Fairfields,
 * but its normal results-page query does not search WooCommerce SKU or the
 * catalogue's EAN/GTIN metadata. For exact identifier-shaped searches only,
 * resolve matching published product IDs before the main query executes.
 *
 * @package electro-child
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_amz_exact_identifier_kind' ) ) {
	/**
	 * Return the identifier kind supported by the bridge, or an empty string.
	 *
	 * Keeping this narrow avoids an extra metadata lookup for ordinary brand,
	 * title, category, misspelling and long-tail searches.
	 */
	function ff_amz_exact_identifier_kind( $term ) {
		$term = trim( (string) $term );
		if ( preg_match( '/^B[A-Z0-9]{9}$/i', $term ) ) {
			return 'sku';
		}
		if ( preg_match( '/^[0-9]{8,14}$/', $term ) ) {
			return 'gtin';
		}
		return '';
	}
}

if ( ! function_exists( 'ff_amz_resolve_exact_identifier_ids' ) ) {
	/**
	 * Resolve an exact SKU/EAN/GTIN to a bounded product-ID list.
	 *
	 * The main WP_Query still owns post type/status/visibility enforcement.
	 */
	function ff_amz_resolve_exact_identifier_ids( $term, $kind ) {
		global $wpdb;

		$term = trim( (string) $term );
		$id = ( 'sku' === $kind && function_exists( 'wc_get_product_id_by_sku' ) )
			? absint( wc_get_product_id_by_sku( $term ) )
			: 0;
		if ( ! $id && 'gtin' === $kind && function_exists( 'wc_get_product_id_by_global_unique_id' ) ) {
			$id = absint( wc_get_product_id_by_global_unique_id( $term ) );
		}
		if ( $id ) {
			if ( 'product_variation' === get_post_type( $id ) ) {
				$id = absint( wp_get_post_parent_id( $id ) );
			}
			return $id ? array( $id ) : array();
		}

		/*
		 * Advanced Woo Search's `term` column is indexed. This allows future
		 * EAN/GTIN index ingestion without exposing an unindexed postmeta scan
		 * to arbitrary public numeric requests.
		 */
		$table = $wpdb->prefix . 'aws_index';
		$id = absint( $wpdb->get_var( $wpdb->prepare(
			"SELECT id FROM {$table}
			 WHERE term = %s
			   AND term_source IN ('sku','ean','gtin','fb_gtin','global_unique_id')
			 LIMIT 1",
			strtolower( $term )
		) ) );
		if ( $id && 'product_variation' === get_post_type( $id ) ) {
			$id = absint( wp_get_post_parent_id( $id ) );
		}
		return $id ? array( $id ) : array();
	}
}

if ( ! function_exists( 'ff_amz_bridge_exact_identifier_search' ) ) {
	/**
	 * Amend only the public, main product search query.
	 */
	function ff_amz_bridge_exact_identifier_search( $query ) {
		if ( is_admin() || ! $query instanceof WP_Query || ! $query->is_main_query() || ! $query->is_search() ) {
			return;
		}

		$post_type = $query->get( 'post_type' );
		if ( 'product' !== $post_type && ! ( is_array( $post_type ) && in_array( 'product', $post_type, true ) ) ) {
			return;
		}

		$term = trim( (string) $query->get( 's' ) );
		$kind = ff_amz_exact_identifier_kind( $term );
		if ( '' === $kind ) {
			return;
		}

		$ids = ff_amz_resolve_exact_identifier_ids( $term, $kind );
		if ( ! $ids ) {
			return; // Preserve native/AWS zero-result recovery.
		}

		$query->set( 'post__in', $ids );
		$query->set( 'orderby', 'post__in' );
		$query->set( 's', '' );
	}
}
add_action( 'pre_get_posts', 'ff_amz_bridge_exact_identifier_search', 9 );
