<?php
/** Offline contract tests: no orders, network calls or deployed WordPress required. */
define('ABSPATH', __DIR__ . '/');
$GLOBALS['filters'] = array();
$GLOBALS['cache'] = array();
$GLOBALS['http_calls'] = 0;
$GLOBALS['http_response'] = null;
function add_filter($tag, $callback, $priority = 10, $args = 1) { $GLOBALS['filters'][$tag][] = $callback; }
function add_action($tag, $callback, $priority = 10, $args = 1) { add_filter($tag, $callback, $priority, $args); }
function __($text, $domain = '') { return $text; }
function is_user_logged_in() { return true; }
function is_admin() { return false; }
function get_option($key, $default = false) { return $GLOBALS['options'][$key] ?? $default; }
function sanitize_text_field($text) { return strip_tags((string)$text); }
function wp_unslash($x) { return $x; }
function wp_salt($scheme = '') { return 'test-only-salt'; }
function wp_json_encode($value) { return json_encode($value); }
function wp_parse_str($text, &$result) { parse_str($text, $result); }
function esc_html($x) { return htmlspecialchars($x, ENT_QUOTES, 'UTF-8'); }
function wc_get_base_location() { return array('country' => 'NL'); }
function get_transient($key) { return $GLOBALS['cache'][$key] ?? false; }
function set_transient($key, $value, $ttl) { $GLOBALS['cache'][$key] = $value; }
function envision_vies_http_request($payload) { $GLOBALS['http_calls']++; $GLOBALS['last_payload'] = $payload; return $GLOBALS['http_response']; }
function is_wp_error($x) { return $x instanceof WP_Error; }
function wp_remote_retrieve_response_code($x) { return $x['response']['code'] ?? 0; }
function wp_remote_retrieve_body($x) { return $x['body'] ?? ''; }
class WP_Error { public $errors = array(); public function __construct($code = '', $message = '') { if ($code) $this->add($code, $message); } public function add($code, $message, $data = array()) { $this->errors[$code] = $message; } }
class QASession { public $data = array(); public function get($key, $default = null) { return $this->data[$key] ?? $default; } public function set($key, $value) { $this->data[$key] = $value; } }
class QACustomer { public $exempt = false; public $country = 'DE'; public $shipping = 'DE'; public $company = 'QA TEST'; public function set_is_vat_exempt($x) { $this->exempt = $x; } public function get_is_vat_exempt() { return $this->exempt; } public function get_billing_country() { return $this->country; } public function get_shipping_country() { return $this->shipping; } public function get_billing_company() { return $this->company; } public function set_billing_company($x) { $this->company = $x; } }
class QACountries { public function get_european_union_countries() { return array('NL','DE','BE','FR','AT','BG','HR','CY','CZ','DK','EE','FI','GR','HU','IE','IT','LV','LT','LU','MT','PL','PT','RO','SK','SI','ES','SE'); } }
class QACart { public function needs_shipping() { return true; } }
$GLOBALS['wc'] = (object)array('session' => new QASession(), 'customer' => new QACustomer(), 'countries' => new QACountries(), 'cart' => new QACart());
function WC() { return $GLOBALS['wc']; }
require __DIR__ . '/../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-pricing-bridge.php';
require __DIR__ . '/../../roadmap/phase2/amazon_own/theme2exsel/inc/checkout-fields.php';
if (!function_exists('envision_vies_check')) { fwrite(STDERR, "FAIL: existing VIES hook has no service connector\n"); exit(1); }
function check($label, $condition) { if (!$condition) { fwrite(STDERR, "FAIL: $label\n"); exit(1); } $GLOBALS['passed'] = ($GLOBALS['passed'] ?? 0) + 1; }
function response($country = 'DE', $vat = '123456789', $valid = true) { return array('response' => array('code' => 200), 'body' => json_encode(array('countryCode' => $country, 'vatNumber' => $vat, 'valid' => $valid, 'requestDate' => gmdate('c'), 'requestIdentifier' => 'QA-RECEIPT'))); }
function reset_case() { $GLOBALS['cache'] = array(); $GLOBALS['http_calls'] = 0; $GLOBALS['wc']->session->data = array(); $GLOBALS['wc']->customer = new QACustomer(); $GLOBALS['http_response'] = response(); }
reset_case();
$r = envision_vies_check('DE123456789', 'DE');
check('valid registry response accepted', $r['status'] === 'valid');
check('only country and national number sent', $GLOBALS['last_payload'] === array('countryCode'=>'DE','vatNumber'=>'123456789'));
envision_vies_check('DE123456789', 'DE'); check('fresh response cached', $GLOBALS['http_calls'] === 1);
foreach (array('true', 1, null) as $bad) { reset_case(); $GLOBALS['http_response'] = response('DE','123456789',$bad); check('non-boolean valid rejected', envision_vies_check('DE123456789','DE')['status'] === 'unavailable'); }
foreach (array(response('NL','123456789'), response('DE','999999999'), array('response'=>array('code'=>500),'body'=>'{}'), array('response'=>array('code'=>200),'body'=>'not-json'), new WP_Error('http_request_failed','offline')) as $bad) { reset_case(); $GLOBALS['http_response'] = $bad; check('untrusted/unavailable response rejected', envision_vies_check('DE123456789','DE')['status'] === 'unavailable'); }
reset_case(); $GLOBALS['http_response'] = response('DE','123456789',false); check('registry invalid distinct from outage', envision_vies_check('DE123456789','DE')['status'] === 'invalid');
reset_case(); check('bad format does not call provider', envision_vies_check('x','DE')['status'] === 'invalid' && $GLOBALS['http_calls'] === 0);
reset_case(); check('non-EU is not validated or exempt', envision_vies_check('GB123456789','GB')['status'] === 'unsupported' && $GLOBALS['http_calls'] === 0);
reset_case(); $GLOBALS['http_response'] = response('EL','123456789'); check('Greece maps to VIES EL', envision_vies_check('EL123456789','GR')['status'] === 'valid');
reset_case(); $GLOBALS['http_response'] = response('IE','8*79739I'); check('existing legacy Irish format reaches registry', envision_vies_check('IE8*79739I','IE')['status'] === 'valid');
$posted = array('billing_country'=>'DE','billing_company'=>'QA TEST','billing_vat_number'=>'DE123456789','ship_to_different_address'=>0);
reset_case(); envision_vies_update_customer($posted); check('verified cross-border goods eligible', WC()->customer->get_is_vat_exempt());
$posted['billing_vat_number']=''; envision_vies_update_customer($posted); check('clearing VAT removes exemption', !WC()->customer->get_is_vat_exempt());
reset_case(); $posted['billing_vat_number']='DE123456789';$posted['ship_to_different_address']=1;$posted['shipping_country']='NL';envision_vies_update_customer($posted);check('domestic shipping never exempt', !WC()->customer->get_is_vat_exempt());
reset_case();$posted['shipping_country']='FR';envision_vies_update_customer($posted);check('mismatching shipping country requires ordinary VAT', !WC()->customer->get_is_vat_exempt());
reset_case();$posted['ship_to_different_address']=0;$posted['billing_company']='';envision_vies_update_customer($posted);check('no company means ordinary VAT', !WC()->customer->get_is_vat_exempt());
reset_case();$GLOBALS['http_response']=response('NL','869541894B01');$posted=array('billing_country'=>'NL','billing_company'=>'QA TEST','billing_vat_number'=>'NL869541894B01');envision_vies_update_customer($posted);check('domestic VAT number remains taxed', !WC()->customer->get_is_vat_exempt());
reset_case();$GLOBALS['http_response']=new WP_Error('offline','unavailable');$posted=array('billing_country'=>'DE','billing_company'=>'QA TEST','billing_vat_number'=>'DE123456789');envision_vies_update_customer($posted);check('outage never grants exemption', !WC()->customer->get_is_vat_exempt());
check('existing validation hook connected', in_array('envision_vies_theme_result',$GLOBALS['filters']['theme2exsel_vat_number_vies_result']??array(),true));

reset_case(); WC()->session->set('envision_vies_budget',array('start'=>time(),'count'=>8)); check('uncached lookups are session-rate-limited', envision_vies_check('DE123456789','DE')['status']==='unavailable' && $GLOBALS['http_calls']===0);
reset_case(); $e=new WP_Error('existing_rejection','blocked'); check('existing validator refusal preserved', envision_vies_theme_result($e,'DE123456789','DE')===$e && $GLOBALS['http_calls']===0);
reset_case(); $GLOBALS['http_response']['body']=json_encode(array('countryCode'=>'DE','vatNumber'=>'123456789','valid'=>true,'requestDate'=>'1999-01-01','requestIdentifier'=>'old'));check('stale provider evidence refused',envision_vies_check('DE123456789','DE')['status']==='unavailable');
class QAOrder { public $meta=array();public function update_meta_data($k,$v){$this->meta[$k]=$v;}public function get_meta($k){return $this->meta[$k]??null;} }
reset_case();$posted=array('billing_country'=>'DE','billing_company'=>'QA TEST','billing_vat_number'=>'DE123456789');envision_vies_update_customer($posted);$order=new QAOrder();envision_vies_order_evidence($order,$posted);check('order keeps minimal verified tax evidence',$order->meta['_envision_vies']['reverse_charge']==='yes' && $order->meta['_envision_vies']['vat_number']==='DE123456789');$fields=envision_vies_email_fields(array(),false,$order);check('invoice email carries tax treatment',isset($fields['envision_vat_treatment'],$fields['envision_vat_number'],$fields['envision_vies_date']));
$posted['billing_vat_number']='';try{envision_vies_order_evidence(new QAOrder(),$posted);check('changed VAT blocked before order persistence',false);}catch(Exception $e){check('changed VAT blocked before order persistence',true);}
$ctx=WC()->session->get('envision_vies_context');$ctx['result']['checked_at']=time()-901;WC()->session->set('envision_vies_context',$ctx);envision_vies_cart_exemption(WC()->cart);check('expired session exemption revoked',!WC()->customer->get_is_vat_exempt());
reset_case();$posted['billing_vat_number']='DE123456789';envision_vies_update_customer($posted);WC()->customer->shipping='NL';envision_vies_cart_exemption(WC()->cart);check('changed destination revokes session exemption',!WC()->customer->get_is_vat_exempt());
$fragments=envision_vies_review_fragments(array());check('VAT status and tax-neutral intro refresh together',isset($fragments['#envision-vat-status'],$fragments['.cx--checkout .cx__head .answer']));

$GLOBALS['options']['envision_uk_launch']='yes';
/* EU routes (founder 2026-11-23): at the UK launch only a business in an EU member other than the NL is VIES-checked and reverse-charged;
 * every other billing country (UK, NL, non-EU) is cleared without a lookup. */
foreach(array('GB','NL','US') as $country){
    reset_case();WC()->customer->exempt=true;envision_vies_update_customer(array('billing_country'=>$country,'billing_company'=>'QA TEST','billing_vat_number'=>$country.'123456789'));check("UK launch clears previous exemption without VIES lookup ($country)",!WC()->customer->exempt && $GLOBALS['http_calls']===0 && WC()->session->get('envision_vies_context')===null);
}
reset_case();WC()->customer->country='GB';WC()->customer->shipping='GB';envision_vies_cart_exemption(WC()->cart);check('UK launch non-EU customer is never exempt',!WC()->customer->exempt);
reset_case();$posted=array('billing_country'=>'DE','billing_company'=>'QA TEST','billing_vat_number'=>'DE123456789');envision_vies_update_customer($posted);check('UK launch EU business is VIES-checked and reverse-charged',WC()->customer->exempt && $GLOBALS['http_calls']===1);
reset_case();$GLOBALS['http_response']=new WP_Error('offline','unavailable');envision_vies_update_customer($posted);check('UK launch EU business with VIES outage is never exempt',!WC()->customer->exempt);
reset_case();$GLOBALS['http_response']=response('DE','123456789',false);envision_vies_update_customer($posted);check('UK launch EU business with an invalid number is never exempt',!WC()->customer->exempt);
reset_case();$posted['billing_company']='';envision_vies_update_customer($posted);check('UK launch EU buyer without a company is never exempt',!WC()->customer->exempt);
check('customer default location preserves native string contract',envision_launch_customer_location('NL')==='GB');
reset_case();WC()->customer->country='GB';WC()->customer->shipping='GB';
check('UK launch presentation is GB for a UK customer without changing merchant NL',envision_store_destination()==='GB' && wc_get_base_location()['country']==='NL');
WC()->customer->country='DE';WC()->customer->shipping='DE';check('UK launch destination is the delivery country for an EU business route',envision_store_destination()==='DE');
WC()->customer->country='NL';WC()->customer->shipping='NL';check('UK launch destination is NL for a Dutch customer',envision_store_destination()==='NL');
WC()->customer->country='US';WC()->customer->shipping='US';check('UK launch destination falls back to GB for a non-EU customer',envision_store_destination()==='GB');
$uk_fields=envision_vies_checkout_fields(array('billing'=>array('billing_vat_number'=>array('class'=>array()),'billing_company'=>array('class'=>array()))));check('UK checkout keeps the VAT field for EU business, marked envision-eu-vat, optional',isset($uk_fields['billing']['billing_vat_number']) && in_array('envision-eu-vat',$uk_fields['billing']['billing_vat_number']['class'],true) && $uk_fields['billing']['billing_vat_number']['required']===false && isset($uk_fields['billing']['billing_company']));
reset_case();check('UK launch does not call the EU service for a non-EU number',envision_vies_theme_result(null,'GB123456789','GB')===null && $GLOBALS['http_calls']===0);
reset_case();check('UK launch EU number reaches the VIES service',envision_vies_theme_result(null,'DE123456789','DE')===true && $GLOBALS['http_calls']===1);
reset_case();WC()->customer->exempt=true;envision_vies_cart_exemption(WC()->cart);check('UK launch revokes stale exemption before calculating totals',!WC()->customer->exempt);
echo json_encode(array('passed'=>$GLOBALS['passed'],'network'=>'mocked','orders_created'=>0)), "\n";
