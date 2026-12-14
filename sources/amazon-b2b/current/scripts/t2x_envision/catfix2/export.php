<?php
$out = [];
foreach (get_terms(['taxonomy'=>'product_cat','hide_empty'=>false]) as $t) $out['cats'][] = ['id'=>$t->term_id,'name'=>html_entity_decode($t->name),'slug'=>$t->slug,'parent'=>$t->parent,'count'=>$t->count];
foreach (get_terms(['taxonomy'=>'product_brand','hide_empty'=>false]) as $t) $out['brands'][] = ['id'=>$t->term_id,'name'=>html_entity_decode($t->name),'slug'=>$t->slug,'count'=>$t->count];
$ids = get_posts(['post_type'=>'product','post_status'=>'publish','numberposts'=>-1,'fields'=>'ids']);
foreach ($ids as $id) {
  $pa = [];
  foreach (['pa_brand','pa_manufacturer'] as $tx) { $n = wp_get_object_terms($id,$tx,['fields'=>'names']); if ($n && !is_wp_error($n)) $pa[$tx] = $n; }
  $out['prods'][] = ['id'=>$id,'t'=>html_entity_decode(get_the_title($id)),'sku'=>get_post_meta($id,'_sku',true),
   'cat'=>wp_get_object_terms($id,'product_cat',['fields'=>'ids']),'br'=>wp_get_object_terms($id,'product_brand',['fields'=>'ids']),
   'pa'=>$pa,'gt'=>get_post_meta($id,'envision_gtin14',true),'img'=>(int)get_post_thumbnail_id($id),
   'pr'=>get_post_meta($id,'_price',true),'rp'=>get_post_meta($id,'_regular_price',true),'ss'=>get_post_meta($id,'_stock_status',true),
   'sq'=>get_post_meta($id,'_stock',true),'ms'=>get_post_meta($id,'_manage_stock',true),'vis'=>wp_get_object_terms($id,'product_visibility',['fields'=>'slugs']),
   'ty'=>wp_get_object_terms($id,'product_type',['fields'=>'slugs']),'lang'=>function_exists('pll_get_post_language')?pll_get_post_language($id):'',
   'slug'=>get_post_field('post_name',$id),'dlen'=>strlen(get_post_field('post_content',$id))];
}
echo "@@JSON@@".wp_json_encode($out);
