<?php
/**
 * WooCommerce template override for WC_Email_Customer_Completed_Order (id
 * 'customer_completed_order'). Extract()'d variable: $order. copy_state:
 * approved_locked -- subject verbatim from microcopy.md "Order shipped".
 * No delivery-date/carrier claim is made (the email state rule: no such
 * claim unless the carrier fact exists on the order; it does not here).
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : false;
$email         = isset( $email ) ? $email : null;

$ctx      = ff_amz_email_context_from_order( $order, array( 'email_key' => 'customer_completed_order' ) );
$sections = ff_amz_email_sections_for( 'customer_completed_order', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_completed_order', $ctx, $sections );
$body     = ff_amz_email_render_sections_html( $sections );
$body    .= ff_amz_email_woo_extension_html( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_layout( $ctx, $body );
