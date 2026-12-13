<?php
// Run directly with PHP; no WordPress or WooCommerce installation required.
define('ABSPATH', __DIR__);
$hooks = $options = array();
$context = array('admin' => false, 'ajax' => false, 'feed' => false, 'product' => true);
function add_filter($tag, $callback, $priority = 10, $args = 1) {
    global $hooks;
    $hooks[$tag][$priority][] = array($callback, $args);
}
function add_action($tag, $callback, $priority = 10, $args = 1) { add_filter($tag, $callback, $priority, $args); }
function add_shortcode($tag, $callback) { $GLOBALS['shortcodes'][$tag] = $callback; }
function apply_filters($tag, $value, ...$args) {
    global $hooks;
    $callbacks = $hooks[$tag] ?? array();
    ksort($callbacks);
    foreach ($callbacks as $group) {
        foreach ($group as [$callback, $count]) {
            $value = $callback(...array_slice(array_merge(array($value), $args), 0, $count));
        }
    }
    return $value;
}
function __return_empty_string() { return ''; }
function wc_price($price) { return 'GBP ' . number_format((float) $price, 2); }
function get_option($key, $default = '') { return $GLOBALS['options'][$key] ?? $default; }
function esc_html($text) { return htmlspecialchars($text, ENT_QUOTES, 'UTF-8'); }
function is_email($email) { return filter_var($email, FILTER_VALIDATE_EMAIL); }
function is_admin() { return $GLOBALS['context']['admin']; }
function wp_doing_ajax() { return $GLOBALS['context']['ajax']; }
function is_feed() { return $GLOBALS['context']['feed']; }
function is_product() { return $GLOBALS['context']['product']; }
function check($condition, $message) {
    if (!$condition) { fwrite(STDERR, "FAIL: $message\n"); exit(1); }
}
require __DIR__ . '/../mu-plugins/vb-gateb.php';

check(apply_filters('woocommerce_format_sale_price', '<del>20</del><ins>10</ins>', 20, 10) === 'GBP 10.00', 'numeric current price');
check(apply_filters('woocommerce_format_sale_price', 'old', 'regular', '<span>10–15</span>') === '<span>10–15</span>', 'formatted price range preserved');
check(apply_filters('woocommerce_format_sale_price', 'old', 10, 0) === 'GBP 0.00', 'zero sale price');
check(apply_filters('woocommerce_sale_flash', '<span>Sale!</span>') === '', 'sale badge removed');
foreach (array(true, false) as $stock) {
    $product = new class($stock) {
        private $stock;
        function __construct($stock) { $this->stock = $stock; }
        function is_in_stock() { return $this->stock; }
    };
    check(apply_filters('woocommerce_get_availability_text', 'Original', $product) === ($stock ? 'Available to order' : 'Original'), 'availability');
}
$sentence = 'Free delivery on trade orders. Returns accepted within 30 days.';
$source = '<p>' . $sentence . '</p><p>Other 30 days. Keep everything.</p>';
$expected = '<p>Free delivery on trade orders. Returns accepted within 14 days.</p><p>Other 30 days. Keep everything.</p>';
check(vb_gateb_returns_copy($source) === $expected, 'only exact sentence changed');
check(vb_gateb_returns_copy('Returns accepted within 30 days.') === 'Returns accepted within 30 days.', 'partial sentence untouched');
foreach (array('admin', 'ajax', 'feed', 'product') as $flag) {
    $context[$flag] = $flag !== 'product';
    $level = ob_get_level();
    vb_gateb_buffer_product();
    check(ob_get_level() === $level, 'buffer excluded: ' . $flag);
    $context[$flag] = $flag === 'product';
}
ob_start();
vb_gateb_buffer_product();
echo $source;
ob_end_flush();
check(ob_get_clean() === $expected, 'product output buffer');

$_COOKIE = array();
check(apply_filters('wc_order_attribution_allow_tracking', true) === false, 'no consent API denies');
$_COOKIE['wp_consent_marketing'] = 'allow';
check(apply_filters('wc_order_attribution_allow_tracking', true) === false, 'cookie without API denies');
// Conditional declaration lets the preceding checks exercise the missing API path.
if (!function_exists('wp_has_consent')) {
    function wp_has_consent($category) { return $GLOBALS['api_consent']; }
}
$api_consent = true;
unset($_COOKIE['wp_consent_marketing']);
check(!vb_gateb_allow_tracking(true), 'API default without explicit grant denies');
foreach (array('deny', 'yes', array('allow')) as $cookie) {
    $_COOKIE['wp_consent_marketing'] = $cookie;
    check(!vb_gateb_allow_tracking(true), 'invalid or denied cookie');
}
$_COOKIE['wp_consent_marketing'] = 'allow';
$api_consent = false;
check(!vb_gateb_allow_tracking(true), 'API denial');
$api_consent = true;
check(vb_gateb_allow_tracking(true), 'explicit API grant');
check(!vb_gateb_allow_tracking(false), 'upstream denial preserved');

$form = $GLOBALS['shortcodes']['vb_cancellation_form'];
check($form() === '', 'missing company hides whole form');
$options['vb_company_name'] = 'Example <Trader>';
check($form() === '', 'missing address hides whole form');
$options['vb_company_address'] = "1 Example Street\nExample Town";
$html = $form();
check(strpos($html, 'Example &lt;Trader&gt;') !== false && strpos($html, '<br') !== false, 'company escaped and multiline');
check(strpos($html, 'VAT number:') === false, 'empty VAT omitted');
foreach (array('following goods', 'following service', 'Ordered on', 'received on', 'Name of consumer(s)', 'Address of consumer(s)', 'Signature', 'Date:', 'Delete as appropriate') as $field) {
    check(strpos($html, $field) !== false, 'model field: ' . $field);
}
check(strpos($html, 'Example Town</p>') !== false, 'missing email omitted from To line');
foreach (array('', '   ', 'invalid-email', 'trader@example.com<script>') as $email) {
    $options['vb_company_email'] = $email;
    check(strpos($form(), 'Example Town</p>') !== false, 'empty or invalid email omitted');
}
$options['vb_company_email'] = '  trader@example.com  ';
check(strpos($form(), 'Example Town<br>trader@example.com</p>') !== false, 'valid email trimmed and included in To line');
$options['vb_company_email'] = "o'reilly@example.com";
check(strpos($form(), 'Example Town<br>o&#039;reilly@example.com</p>') !== false, 'valid email escaped in To line');
$options['vb_company_vat'] = '<VAT>';
check(strpos($form(), 'VAT number: &lt;VAT&gt;') !== false, 'VAT escaped');
$options['vb_company_name'] = '   ';
check($form() === '', 'blank name hides whole form');
$options['vb_company_name'] = 'Example';
$options['vb_company_address'] = " \n ";
check($form() === '', 'blank address hides whole form');
echo "PASS: vb-gateb\n";
