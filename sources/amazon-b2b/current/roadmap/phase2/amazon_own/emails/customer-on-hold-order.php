<?php
/**
 * WooCommerce template override for WC_Email_Customer_On_Hold_Order (id
 * 'customer_on_hold_order'). Extract()'d variable: $order. copy_state:
 * derived_neutral -- deliberately does NOT claim the order is "confirmed"
 * (see ff_amz_email_sections_for()'s case 'customer_on_hold_order').
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : false;
$email         = isset( $email ) ? $email : null;

$ctx      = ff_amz_email_context_from_order( $order, array( 'email_key' => 'customer_on_hold_order' ) );
$sections = ff_amz_email_sections_for( 'customer_on_hold_order', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_on_hold_order', $ctx, $sections );
$body     = ff_amz_email_render_sections_html( $sections );
$body    .= ff_amz_email_woo_extension_html( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_layout( $ctx, $body );
