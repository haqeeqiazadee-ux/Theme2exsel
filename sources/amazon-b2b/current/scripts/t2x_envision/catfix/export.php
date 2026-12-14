<?php
$terms = get_terms(['taxonomy'=>'product_cat','hide_empty'=>false]);
$cats = [];
foreach ($terms as $t) { $cats[] = ['id'=>$t->term_id,'name'=>html_entity_decode($t->name),'slug'=>$t->slug,'parent'=>$t->parent,'count'=>$t->count]; }
$bterms = get_terms(['taxonomy'=>'product_brand','hide_empty'=>false]);
$brands = [];
foreach ($bterms as $t) { $brands[] = ['id'=>$t->term_id,'name'=>html_entity_decode($t->name),'slug'=>$t->slug,'count'=>$t->count]; }
$ids = get_posts(['post_type'=>'product','post_status'=>['publish','private'],'numberposts'=>-1,'fields'=>'ids']);
$prods = [];
foreach ($ids as $id) {
  $prods[] = ['id'=>$id,'st'=>get_post_status($id),'t'=>html_entity_decode(get_the_title($id)),'sku'=>get_post_meta($id,'_sku',true),
   'cat'=>wp_get_object_terms($id,'product_cat',['fields'=>'ids']),'br'=>wp_get_object_terms($id,'product_brand',['fields'=>'ids'])];
}
echo "@@JSON@@".wp_json_encode(['cats'=>$cats,'brands'=>$brands,'prods'=>$prods]);
