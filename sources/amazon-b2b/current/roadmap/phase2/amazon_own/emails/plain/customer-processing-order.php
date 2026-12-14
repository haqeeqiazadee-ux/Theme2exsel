<?php
/**
 * Plain-text alternative for customer-processing-order.php (email id 'customer_processing_order'). Generated from the
 * SAME section data as the HTML template via
 * ff_amz_email_render_sections_plain() -- see ff-amz-emails.php item 5 --
 * so the two can never drift independently (the plain-text-alternative
 * generator required by the S3E brief, item 2).
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : true;
$email         = isset( $email ) ? $email : null;

$ctx      = ff_amz_email_context_from_order( $order, array( 'email_key' => 'customer_processing_order' ) );
$sections = ff_amz_email_sections_for( 'customer_processing_order', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_processing_order', $ctx, $sections );
$body     = ff_amz_email_render_sections_plain( $sections );
$body    .= ff_amz_email_woo_extension_plain( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_plain_wrapper( $ctx, $body );
