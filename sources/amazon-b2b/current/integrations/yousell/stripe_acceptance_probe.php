<?php
/** Temporary probe: install only for the controlled test; remove on cleanup. */
defined('ABSPATH')||exit;
$ys_accept_path=dirname(rtrim(ABSPATH,'/'),3).'/ys_e5/acceptance-state.json';
if(!is_file($ys_accept_path)){return;}
$ys_accept_state=json_decode(file_get_contents($ys_accept_path),true);
if(empty($ys_accept_state['token'])||time()>($ys_accept_state['expires']??0)||!hash_equals($ys_accept_state['token'],(string)($_GET['ys_accept']??''))){return;}
add_filter('option_woocommerce_stripe_settings',function($settings)use($ys_accept_state){$settings['testmode']='yes';$settings['test_webhook_secret']=$ys_accept_state['webhook_secret'];return $settings;});
add_filter('wc_stripe_process_payment_intent_webhook_async','__return_false');
add_action('wc_stripe_webhook_received',function($type,$notification,$order)use($ys_accept_path,$ys_accept_state){
    if($order&&(int)$order->get_id()===(int)($ys_accept_state['order']??0)&&empty($notification->livemode)){
        $state=json_decode(file_get_contents($ys_accept_path),true);$state['webhook_received']=true;file_put_contents($ys_accept_path,wp_json_encode($state));chmod($ys_accept_path,0600);
    }
},10,3);
