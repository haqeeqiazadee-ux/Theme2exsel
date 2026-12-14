<?php
/**
 * WooCommerce template override for WC_Email_Customer_Invoice (id
 * 'customer_invoice'; also used by the store's "resend order details" admin
 * action). Extract()'d variable: $order. copy_state: derived_neutral. The
 * "Complete payment" button is shown ONLY when $order->needs_payment() is
 * true (authoritative), never inferred from status alone.
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : false;
$email         = isset( $email ) ? $email : null;

$ctx      = ff_amz_email_context_from_order( $order, array( 'email_key' => 'customer_invoice' ) );
$sections = ff_amz_email_sections_for( 'customer_invoice', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_invoice', $ctx, $sections );
$body     = ff_amz_email_render_sections_html( $sections );
$body    .= ff_amz_email_woo_extension_html( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_layout( $ctx, $body );
