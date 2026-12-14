<?php
/** Offline checks: no HTTP, cookies, accounts, orders or financial actions. */
define( 'ABSPATH', __DIR__ );
$GLOBALS['qa_user'] = false;
$GLOBALS['qa_admin'] = false;
$GLOBALS['qa_ajax'] = false;
$GLOBALS['qa_cron'] = false;
$GLOBALS['qa_headers'] = 0;
$GLOBALS['qa_options'] = array();
$GLOBALS['qa_filters'] = array();
function add_filter($tag,$callback,$priority=10,$args=1){$GLOBALS['qa_filters'][$tag][$priority][]=array($callback,$args);}
function add_action($tag,$callback,$priority=10,$args=1){add_filter($tag,$callback,$priority,$args);}
function apply_filters($tag,$value,...$args){$filters=$GLOBALS['qa_filters'][$tag]??array();ksort($filters);foreach($filters as $group){foreach($group as [$callback,$accepted]){$value=$callback(...array_slice(array_merge(array($value),$args),0,$accepted));}}return $value;}
function get_option($key,$default=false){return $GLOBALS['qa_options'][$key]??$default;}
function is_user_logged_in(){return $GLOBALS['qa_user'];}
function is_admin(){return $GLOBALS['qa_admin'];}
function wp_doing_ajax(){return $GLOBALS['qa_ajax'];}
function wp_doing_cron(){return $GLOBALS['qa_cron'];}
function nocache_headers(){$GLOBALS['qa_headers']++;}
function is_wp_error($value){return $value instanceof WP_Error;}
class WP_Error {public function __construct(public $code,public $message,public $data=array()) {}}
class QARequest {public function __construct(private string $route,private string $method='GET'){}public function get_route(){return $this->route;}public function get_method(){return $this->method;}}
require __DIR__.'/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-pricing-bridge.php';
$passed=0;
function check($name,$condition){global $passed;if(!$condition){fwrite(STDERR,"FAIL: $name\n");exit(1);}$passed++;}
/* Founder 2026-11-11: prices are public, so the product routes are NOT gated; the trade login gates the basket and checkout routes. */
foreach(array('/wc/store/v1/cart','/wc/store/v1/cart/add-item','/wc/store/v1/checkout','/wc/store/v1/batch','/wc/store/__experimental/cart','/wc/store/v2/cart','/wc/store/cart/items','/WC/STORE/V1/CART/ADD-ITEM') as $route){
    $before=$GLOBALS['qa_headers'];$result=apply_filters('rest_pre_dispatch',null,null,new QARequest($route));
    check('guest basket/checkout route blocked '.$route,$result instanceof WP_Error&&$result->data['status']===401);
    check('protected route gets no-cache headers',$GLOBALS['qa_headers']===$before+1);
}
foreach(array('/wc/store/v1/products','/wc/store/v1/products/70039','/wc/store/v1/products/collection-data','/wc/store/v2/products','/wc/store/products/70039','/WC/STORE/V1/PRODUCTS/70039') as $route){
    $before=$GLOBALS['qa_headers'];$sentinel=(object)array('existing'=>'response');
    check('public price route open to guests '.$route,apply_filters('rest_pre_dispatch',null,null,new QARequest($route))===null&&apply_filters('rest_pre_dispatch',$sentinel,null,new QARequest($route))===$sentinel&&$GLOBALS['qa_headers']===$before);
}
foreach(array('/paypal/v1/incoming','/wc-stripe/v1/webhook','/exsel-pod/v1/callback','/wc/v3/products','/wp/v2/pages','/wc/store/v1/orders/123','/wc/store/v1/cartography','/wc/store/v1/products-extra') as $route){
    $before=$GLOBALS['qa_headers'];$sentinel=(object)array('existing'=>'response');
    check('unrelated route unchanged '.$route,apply_filters('rest_pre_dispatch',$sentinel,null,new QARequest($route))===$sentinel&&$GLOBALS['qa_headers']===$before);
}
$request=new QARequest('/wc/store/v1/cart');$existing=new WP_Error('existing','denied',array('status'=>403));
check('schema preflight remains available',apply_filters('rest_pre_dispatch',null,null,new QARequest('/wc/store/v1/cart','OPTIONS'))===null);
check('HEAD does not bypass the account gate',apply_filters('rest_pre_dispatch',null,null,new QARequest('/wc/store/v1/cart','HEAD')) instanceof WP_Error);
check('prior refusal preserved',apply_filters('rest_pre_dispatch',$existing,null,$request)===$existing);
check('prior cached payload cannot bypass guest basket gate',apply_filters('rest_pre_dispatch',array('prices'=>'cached'),null,$request) instanceof WP_Error);
check('prices are public by the 2026-11-11 ruling: the price switch stays on for guests',apply_filters('theme2exsel_show_prices',true)===true);
check('the public-price switch cannot be turned on by the plugin when the theme turned it off',apply_filters('theme2exsel_show_prices',false)===false);
check('guest simple-product purchase blocked',apply_filters('woocommerce_is_purchasable',true)===false);
check('guest variation purchase blocked',apply_filters('woocommerce_variation_is_purchasable',true)===false);
$GLOBALS['qa_options']['envision_guest_checkout']='yes';
check('guest checkout flag on opens the basket routes',apply_filters('rest_pre_dispatch',null,null,$request)===null);
$GLOBALS['qa_options']=array();
check('guest checkout flag off closes them again',apply_filters('rest_pre_dispatch',null,null,$request) instanceof WP_Error);
$GLOBALS['qa_user']=true;$sentinel=(object)array('prices'=>'trade');
check('Trade API result preserved',apply_filters('rest_pre_dispatch',$sentinel,null,$request)===$sentinel);
check('Trade route dispatch continues',apply_filters('rest_pre_dispatch',null,null,$request)===null);
check('Trade can purchase',apply_filters('woocommerce_is_purchasable',true)===true);
check('existing non-purchasable product preserved',apply_filters('woocommerce_is_purchasable',false)===false);
$GLOBALS['qa_user']=false;$GLOBALS['qa_admin']=true;
check('native admin workflow preserved',apply_filters('woocommerce_is_purchasable',true)===true);
$GLOBALS['qa_ajax']=true;
check('anonymous admin-ajax is not an admin bypass',apply_filters('woocommerce_is_purchasable',true)===false);
$GLOBALS['qa_admin']=false;$GLOBALS['qa_ajax']=false;$GLOBALS['qa_cron']=true;
check('native cron workflow preserved',apply_filters('woocommerce_is_purchasable',true)===true);
$GLOBALS['qa_cron']=false;define('WP_CLI',true);
check('native CLI workflow preserved',apply_filters('woocommerce_is_purchasable',true)===true);
echo json_encode(array('passed'=>$passed,'network'=>'none','orders_created'=>0)),"\n";
