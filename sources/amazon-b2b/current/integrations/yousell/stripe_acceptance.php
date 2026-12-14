<?php
/** Operator-only isolated Stripe TEST acceptance fixture. Never accepts a live secret. */
if ( ! defined('WP_CLI') || ! WP_CLI || home_url() !== 'https://yousell.online' ) { exit; }
global $state, $state_path;
$state_path = getenv('HOME') . '/ys_e5/acceptance-state.json';
$mode = $args[0] ?? 'status';
$state = is_file($state_path) ? json_decode(file_get_contents($state_path), true) : array();
function ys_accept_save() { global $state, $state_path; file_put_contents($state_path, wp_json_encode($state)); chmod($state_path,0600); }
function ys_accept_api($path,$data=array(),$method='POST') {
    $settings=(array)get_option('woocommerce_stripe_settings',array());$key=$settings['test_secret_key']??'';
    if(!preg_match('/^[sr]k_test_/', $key)){throw new Exception('Test credentials unavailable');}
    $r=wp_remote_request('https://api.stripe.com/v1/'.$path,array('method'=>$method,'timeout'=>60,'headers'=>array('Authorization'=>'Bearer '.$key,'Stripe-Version'=>WC_Stripe_API::STRIPE_API_VERSION),'body'=>http_build_query($data)));
    if(is_wp_error($r)){throw new Exception('Stripe test transport failed');}
    $body=json_decode(wp_remote_retrieve_body($r),true);
    if(wp_remote_retrieve_response_code($r)>=300){$message=preg_replace(array('~(?:[spr]k_(?:live|test)_|whsec_)[A-Za-z0-9_]+~','~https?://\S+~'), '[REDACTED]', (string)($body['error']['message']??''));throw new Exception('Stripe test API rejected request: '.sanitize_key($body['error']['code']??$body['error']['type']??'unknown').' '.substr($message,0,400));}
    return $body;
}
if('init'===$mode){
    if($state && empty($state['cleaned']) && (!empty($state['webhook_id'])||!empty($state['owner'])||!empty($state['order']))){throw new Exception('Existing fixture must be resumed or cleaned');}
    $state=array('tag'=>'ys_accept_'.gmdate('YmdHis'),'expires'=>time()+3600,'token'=>bin2hex(random_bytes(24)),'live_mode_before'=>get_option('woocommerce_stripe_settings')['testmode']??'no');ys_accept_save();
    $endpoint=ys_accept_api('webhook_endpoints',array('api_version'=>WC_Stripe_API::STRIPE_API_VERSION,'url'=>home_url('/?wc-api=wc_stripe&ys_accept='.$state['token']),'enabled_events'=>array('payment_intent.succeeded','payment_intent.payment_failed')));
    $state['webhook_id']=$endpoint['id'];$state['webhook_secret']=$endpoint['secret'];ys_accept_save();
    foreach(array('owner','other') as $who){
        $id=wp_insert_user(array('user_login'=>$state['tag'].'_'.$who,'user_pass'=>wp_generate_password(40),'user_email'=>$state['tag'].'_'.$who.'@example.invalid','role'=>'customer'));
        if(is_wp_error($id)){throw new Exception('Fixture customer creation failed');}$state[$who]=(int)$id;ys_accept_save();
    }
    $ids=get_posts(array('post_type'=>'product','post_status'=>'publish','meta_key'=>'_ys_key','meta_value'=>'profit-passports','fields'=>'ids','numberposts'=>1));
    $order=wc_create_order(array('customer_id'=>$state['owner'],'created_via'=>'yousell_stripe_acceptance'));
    $order->set_billing_email('admin@yousell.online');$order->set_billing_first_name('Website acceptance test');$order->set_payment_method('stripe');
    $item=new WC_Order_Item_Product();$item->set_product(wc_get_product($ids[0]));$item->set_quantity(1);$item->set_subtotal(49);$item->set_total(49);$item->add_meta_data('_ys_search_note','B0CHX3QBCH, 6.50');$item->add_meta_data('Target country','UK');$order->add_item($item);
    $order->set_currency('GBP');$order->set_total(49);$order->update_meta_data('_ys_acceptance_test',true);$order->update_meta_data('_wc_other/yousell/early-start',true);$order->save();$state['order']=$order->get_id();ys_accept_save();
    $pi=ys_accept_api('payment_intents',array('amount'=>4900,'currency'=>'gbp','payment_method_types'=>array('card'),'metadata'=>array('order_id'=>(string)$state['order'],'acceptance_fixture'=>$state['tag'])));
    if(!empty($pi['livemode'])){throw new Exception('Live intent refused');}
    $state['intent']=$pi['id'];$order->update_meta_data('_stripe_intent_id',$pi['id']);$order->update_meta_data('_stripe_upe_payment_type','card');$order->save();ys_accept_save();
    echo wp_json_encode(array('order'=>$state['order'],'test_intent_created'=>true,'live_store_mode_unchanged'=>true));return;
}
if(!$state){throw new Exception('No fixture');}
if('confirm'===$mode){
    $pi=ys_accept_api('payment_intents/'.$state['intent'].'/confirm',array('payment_method'=>'pm_card_visa'));
    if(!empty($pi['livemode'])||$pi['status']!=='succeeded'){throw new Exception('Test payment did not succeed');}
    $state['test_payment_succeeded']=true;ys_accept_save();echo wp_json_encode(array('test_payment'=>'succeeded','livemode'=>false,'order'=>$state['order']));return;
}
if('cleanup'===$mode){
    if(!empty($state['intent'])&&!empty($state['test_payment_succeeded'])&&empty($state['refunded'])){ys_accept_api('refunds',array('payment_intent'=>$state['intent']));$state['refunded']=true;ys_accept_save();}
    if(!empty($state['webhook_id'])){ys_accept_api('webhook_endpoints/'.$state['webhook_id'],array(),'DELETE');unset($state['webhook_id']);ys_accept_save();}
    $order=wc_get_order($state['order']??0);
    if($order&&$order->get_meta('_ys_acceptance_test')){$order->update_status('refunded','Stripe test fixture refunded; no real funds.');$state['refunded_access_denied']=!ys_report_allowed($order,$state['owner']);
        wp_set_current_user($state['owner']);$cookie=wp_generate_auth_cookie($state['owner'],time()+180,'logged_in');$_COOKIE[LOGGED_IN_COOKIE]=$cookie;
        $url=html_entity_decode(wp_nonce_url(admin_url('admin-post.php?action=ys_report_download&order='.$state['order'].'&report=profit-passports'),'ys_report_'.$state['order'].'_profit-passports'),ENT_QUOTES,'UTF-8');
        $r=wp_remote_get($url,array('timeout'=>60,'headers'=>array('Cookie'=>LOGGED_IN_COOKIE.'='.$cookie)));$state['refunded_owner_http']=is_wp_error($r)?0:wp_remote_retrieve_response_code($r);wp_set_current_user(0);
        foreach(ys_order_reports($order) as $report){if(preg_match('/^[a-f0-9]{32}\.xlsx$/D',$report['file'])){wp_delete_file(ys_report_directory().'/'.$report['file']);}}$order->delete(false);}
    if(!empty($state['unpaid_order'])){$unpaid=wc_get_order($state['unpaid_order']);if($unpaid&&$unpaid->get_meta('_ys_acceptance_test')){$unpaid->delete(false);}}
    require_once ABSPATH.'wp-admin/includes/user.php';
    foreach(array('owner','other') as $who){$u=get_user_by('id',$state[$who]??0);if($u&&strpos($u->user_login,$state['tag'].'_')===0){wp_delete_user($u->ID);}}
    $state['cleaned']=true;ys_accept_save();echo wp_json_encode(array('test_refunded'=>!empty($state['refunded']),'order_trashed'=>true,'fixture_users_removed'=>true,'refunded_access_denied'=>$state['refunded_access_denied']??false,'refunded_owner_http'=>$state['refunded_owner_http']??0));return;
}
$order=wc_get_order($state['order']);$reports=ys_order_reports($order);
$out=array('order'=>$state['order'],'status'=>$order->get_status(),'paid'=>(bool)$order->get_date_paid(),'worker_state'=>$order->get_meta('_ys_fulfil_profit-passports'),'reports'=>count($reports),'webhook_received'=>!empty($state['webhook_received']),'test_payment_succeeded'=>!empty($state['test_payment_succeeded']),'store_live_unchanged'=>(get_option('woocommerce_stripe_settings')['testmode']??'no')===$state['live_mode_before']);
if('verify'===$mode){
    $out['owner_guard']=ys_report_allowed($order,$state['owner']);$out['other_guard_denied']=!ys_report_allowed($order,$state['other']);$out['anonymous_guard_denied']=!ys_report_allowed($order,0);
    if(!$reports){throw new Exception('Report not ready');}$report=$reports['profit-passports'];$file=ys_report_directory().'/'.$report['file'];$out['report_file_exists']=is_file($file);$out['xlsx_zip_signature']=substr(file_get_contents($file),0,2)==='PK';
    foreach(array('owner','other') as $who){wp_set_current_user($state[$who]);$cookie=wp_generate_auth_cookie($state[$who],time()+180,'logged_in');$_COOKIE[LOGGED_IN_COOKIE]=$cookie;$url=wp_nonce_url(admin_url('admin-post.php?action=ys_report_download&order='.$state['order'].'&report=profit-passports'),'ys_report_'.$state['order'].'_profit-passports');$r=wp_remote_get(html_entity_decode($url,ENT_QUOTES,'UTF-8'),array('timeout'=>60,'headers'=>array('Cookie'=>LOGGED_IN_COOKIE.'='.$cookie)));$out[$who.'_http']=is_wp_error($r)?0:wp_remote_retrieve_response_code($r);if('owner'===$who&&!is_wp_error($r)){$out['owner_download_hash_matches']=hash('sha256',wp_remote_retrieve_body($r))===hash_file('sha256',$file);}}
    // Exercise the real waiting-for-report page without changing payment or firing emails.
    wp_set_current_user($state['owner']);$cookie=wp_generate_auth_cookie($state['owner'],time()+180,'logged_in');$_COOKIE[LOGGED_IN_COOKIE]=$cookie;
    $order->delete_meta_data('_ys_reports');$order->save();
    try{$page=wp_remote_get($order->get_view_order_url(),array('timeout'=>60,'headers'=>array('Cookie'=>LOGGED_IN_COOKIE.'='.$cookie)));$out['pending_page_http']=is_wp_error($page)?0:wp_remote_retrieve_response_code($page);$out['pending_message_visible']=!is_wp_error($page)&&strpos(wp_remote_retrieve_body($page),'Your report will appear here when it is ready')!==false;}
    finally{$order->update_meta_data('_ys_reports',$reports);$order->save();}
    if(empty($state['unpaid_order'])){$unpaid=wc_create_order(array('customer_id'=>$state['owner'],'created_via'=>'yousell_stripe_acceptance'));$unpaid->update_meta_data('_ys_acceptance_test',true);$unpaid->update_meta_data('_ys_reports',$reports);$unpaid->save();$state['unpaid_order']=$unpaid->get_id();ys_accept_save();}
    $url=html_entity_decode(wp_nonce_url(admin_url('admin-post.php?action=ys_report_download&order='.$state['unpaid_order'].'&report=profit-passports'),'ys_report_'.$state['unpaid_order'].'_profit-passports'),ENT_QUOTES,'UTF-8');$r=wp_remote_get($url,array('timeout'=>60,'headers'=>array('Cookie'=>LOGGED_IN_COOKIE.'='.$cookie)));$out['unpaid_owner_http']=is_wp_error($r)?0:wp_remote_retrieve_response_code($r);
    wp_set_current_user(0);$r=wp_remote_get(admin_url('admin-post.php?action=ys_report_download&order='.$state['order'].'&report=profit-passports'),array('timeout'=>60));$out['anonymous_http']=is_wp_error($r)?0:wp_remote_retrieve_response_code($r);
}
echo wp_json_encode($out);
