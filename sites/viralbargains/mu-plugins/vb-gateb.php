<?php
/**
 * Plugin Name: ViralBargains Gate B
 * Description: Price, availability, returns and consent safeguards plus a cancellation form.
 */

defined('ABSPATH') || exit;

add_filter('woocommerce_format_sale_price', 'vb_gateb_sale_price', PHP_INT_MAX, 3);
function vb_gateb_sale_price($html, $regular, $sale) {
    return is_numeric($sale) ? wc_price($sale) : $sale;
}

add_filter('woocommerce_sale_flash', '__return_empty_string', PHP_INT_MAX);
add_filter('woocommerce_get_availability_text', 'vb_gateb_availability', PHP_INT_MAX, 2);
function vb_gateb_availability($text, $product) {
    return $product->is_in_stock() ? 'Available to order' : $text;
}

add_action('template_redirect', 'vb_gateb_buffer_product', PHP_INT_MAX);
function vb_gateb_buffer_product() {
    if (is_admin() || wp_doing_ajax() || (defined('REST_REQUEST') && REST_REQUEST)
        || is_feed() || !function_exists('is_product') || !is_product()) {
        return;
    }
    ob_start('vb_gateb_returns_copy');
}

function vb_gateb_returns_copy($html) {
    return str_replace(
        'Free delivery on trade orders. Returns accepted within 30 days.',
        'Free delivery on trade orders. Returns accepted within 14 days.',
        $html
    );
}

add_filter('wc_order_attribution_allow_tracking', 'vb_gateb_allow_tracking', PHP_INT_MAX);
function vb_gateb_allow_tracking($allowed) {
    // Require an explicit WP Consent API grant; its opt-out default alone is insufficient.
    $consent = isset($_COOKIE['wp_consent_marketing'])
        && $_COOKIE['wp_consent_marketing'] === 'allow'
        && function_exists('wp_has_consent') && wp_has_consent('marketing') === true;
    // Other CMPs may supply a server-verified grant here. Unknown integrations stay off.
    $consent = apply_filters('vb_gateb_attribution_consent', $consent) === true;
    return (bool) $allowed && $consent;
}

add_shortcode('vb_cancellation_form', 'vb_gateb_cancellation_form');
function vb_gateb_cancellation_form() {
    $name = trim((string) get_option('vb_company_name', ''));
    $address = trim((string) get_option('vb_company_address', ''));
    $vat = trim((string) get_option('vb_company_vat', ''));
    $email = trim((string) get_option('vb_company_email', ''));
    if ($name === '' || $address === '') {
        return '';
    }
    $html = '<section class="vb-cancellation-form"><h2>Model cancellation form</h2>';
    $html .= '<p>(Complete and return this form only if you wish to withdraw from the contract.)</p>';
    $html .= '<p>To ' . esc_html($name) . '<br>' . nl2br(esc_html($address));
    if ($email !== '' && is_email($email)) {
        $html .= '<br>' . esc_html($email);
    }
    $html .= '</p>';
    if ($vat !== '') {
        $html .= '<p>VAT number: ' . esc_html($vat) . '</p>';
    }
    $html .= '<p>I/We [*] hereby give notice that I/We [*] cancel my/our [*] contract of sale of the following goods [*]/for the supply of the following service [*]: ____________________</p>';
    $html .= '<p>Ordered on [*]/received on [*]: ____________________</p>';
    $html .= '<p>Name of consumer(s): ____________________</p>';
    $html .= '<p>Address of consumer(s): ____________________</p>';
    $html .= '<p>Signature of consumer(s) (only if this form is notified on paper): ____________________</p>';
    $html .= '<p>Date: ____________________</p><p>[*] Delete as appropriate.</p></section>';
    return $html;
}
