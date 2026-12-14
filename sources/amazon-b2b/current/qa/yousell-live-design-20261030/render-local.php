<?php
/** Local visual harness only. Actual shortcode markup; no accounts/API/payment. */
define('ABSPATH', __DIR__.'/');
$theme=dirname(__DIR__,2).'/integrations/yousell/theme2exsel-services';
$hooks=array();$shortcodes=array();$scripts=array();
function add_action($name,$callback,$priority=10,$argc=1){global $hooks;$hooks[$name][$priority][]=$callback;}
function add_filter(...$args){}
function add_shortcode($name,$callback){global $shortcodes;$shortcodes[$name]=$callback;}
function do_shortcode($text){global $shortcodes;return isset($shortcodes['yousell_product_search']) ? $shortcodes['yousell_product_search']() : '';}
function home_url($path='/'){return 'http://127.0.0.1:8771'.$path;}
function admin_url($path=''){return '/local-endpoint-unavailable';}
function get_stylesheet_directory_uri(){return '';}
function get_stylesheet_uri(){return '/style.css';}
function esc_url($v){return htmlspecialchars($v,ENT_QUOTES,'UTF-8');}
function esc_attr($v){return htmlspecialchars($v,ENT_QUOTES,'UTF-8');}
function esc_html($v){return htmlspecialchars($v,ENT_QUOTES,'UTF-8');}
function wp_kses_post($v){return $v;}
function wp_strip_all_tags($v){return strip_tags($v);}
function wp_json_encode($v){return json_encode($v);}
function checked($a,$b){if($a===$b)echo 'checked';}
function is_user_logged_in(){return false;}
function language_attributes(){echo 'lang="en"';}
function bloginfo($key){echo 'UTF-8';}
function body_class($class){echo 'class="'.esc_attr($class).'"';}
function wp_body_open(){echo '<p style="margin:0;padding:8px;text-align:center;background:#28263a;color:#fff;font:12px sans-serif">LOCAL integration layout · no live search, signup, payment or delivery connection</p>';}
function wp_date($v){return '2026';}
function wp_enqueue_style(...$args){}
function wp_enqueue_script($name,$url,...$args){global $scripts;$scripts[$name]=$url;}
function run_hooks($name){global $hooks;if(empty($hooks[$name]))return;ksort($hooks[$name]);foreach($hooks[$name] as $group)foreach($group as $cb)$cb();}
function wp_head(){run_hooks('wp_enqueue_scripts');run_hooks('wp_head');}
function wp_footer(){global $scripts;foreach($scripts as $url)echo '<script src="'.esc_url($url).'" defer></script>';}
function get_header(){global $theme;require $theme.'/header.php';}
function get_footer(){global $theme;require $theme.'/footer.php';}
function get_posts($args){if(($args['post_type']??'')==='wpcf7_contact_form')return array();$keys=array_keys(ys_search_catalog());$index=array_search($args['meta_value']??'',$keys,true);return $index===false?array():array($index+1);}
class VisualProduct{public $id;function __construct($id){$this->id=$id;}function get_regular_price(){return array(49,79,79,79,39,49,99,179)[$this->id-1];}function is_purchasable(){return $this->id<=2;}}
function wc_get_product($id){return new VisualProduct($id);}
function ys_e5_gated($p){return !$p->is_purchasable();}
function wc_price($v){return '<span class="woocommerce-Price-amount amount">£'.number_format($v,0).'</span>';}
require dirname(__DIR__,2).'/integrations/yousell/mu-plugins/yousell-search.php';
require dirname(__DIR__,2).'/integrations/yousell/mu-plugins/yousell-workflows.php';
require $theme.'/functions.php';
require $theme.'/front-page.php';
