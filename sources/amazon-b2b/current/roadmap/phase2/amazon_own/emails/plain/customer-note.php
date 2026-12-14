<?php
/**
 * Plain-text alternative for customer-note.php (email id 'customer_note').
 * Real Woo variables in scope: $order, $customer_note.
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : true;
$email         = isset( $email ) ? $email : null;

$ctx = ff_amz_email_context_from_order( $order, array(
	'email_key'     => 'customer_note',
	'customer_note' => isset( $customer_note ) ? (string) $customer_note : '',
) );
$sections = ff_amz_email_sections_for( 'customer_note', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_note', $ctx, $sections );
$body     = ff_amz_email_render_sections_plain( $sections );
$body    .= ff_amz_email_woo_extension_plain( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_plain_wrapper( $ctx, $body );
