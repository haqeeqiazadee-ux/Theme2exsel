<?php
// Read-only: every product's id, status, SKU, GTIN, brand names, title and existing identity meta.
global $wpdb;
$p = $wpdb->prefix;
$rows = $wpdb->get_results("SELECT ID id, post_status st, post_title t FROM {$p}posts WHERE post_type='product'", ARRAY_A);
$out = [];
foreach ($rows as $r) {
  $id = (int) $r['id'];
  $out[] = [
    'id' => $id, 'st' => $r['st'], 't' => html_entity_decode($r['t']),
    'sku' => get_post_meta($id, '_sku', true),
    'gtin' => get_post_meta($id, '_global_unique_id', true),
    'ff_ean' => get_post_meta($id, 'ff_ean', true),
    'mid' => get_post_meta($id, 'envision_master_product_id', true),
    'br' => wp_get_object_terms($id, 'product_brand', ['fields' => 'names']),
  ];
}
echo "@@JSON@@" . wp_json_encode($out);
