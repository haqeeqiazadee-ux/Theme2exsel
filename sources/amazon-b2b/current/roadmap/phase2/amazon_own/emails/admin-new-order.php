<?php
/**
 * WooCommerce template override: emails/new-order.php equivalent for
 * WC_Email_New_Order (id 'new_order', audience: shop admin).
 * Real Woo extract()'d variable in scope: $order.
 * copy_state: derived_neutral (no approved admin-facing copy exists yet;
 * see reports/qa/s3e-email/inventory.json).
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : true;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : false;
$email         = isset( $email ) ? $email : null;

$ctx      = ff_amz_email_context_from_order( $order, array( 'email_key' => 'new_order' ) );
$sections = ff_amz_email_sections_for( 'new_order', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'new_order', $ctx, $sections );
$body     = ff_amz_email_render_sections_html( $sections );
$body    .= ff_amz_email_woo_extension_html( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_layout( $ctx, $body );
