<?php
// Read-only: identity meta + lookup GTIN for every product.
global $wpdb;
$p = $wpdb->prefix;
$rows = $wpdb->get_results("SELECT post_id, meta_key, meta_value FROM {$p}postmeta WHERE meta_key IN ('envision_gtin14','envision_crm_master_id','envision_fms_master_id','envision_asin','envision_identity_basis','envision_identity_stamp','_global_unique_id')", ARRAY_A);
$lk = $wpdb->get_results("SELECT product_id, global_unique_id FROM {$p}wc_product_meta_lookup WHERE global_unique_id <> ''", ARRAY_A);
echo "@@JSON@@" . wp_json_encode(['meta' => $rows, 'lookup' => $lk]);
