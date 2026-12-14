<?php
/**
 * Plain-text alternative for customer-refunded-order.php (email id
 * 'customer_refunded_order'). Real Woo variables in scope: $order, $refund
 * (the triggering WC_Order_Refund -- S3E-R4), $partial_refund, $sent_to_admin,
 * $plain_text, $email. The refund reason is never rendered (S3E-R5) -- see
 * the HTML sibling's header comment.
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : true;
$email         = isset( $email ) ? $email : null;

$triggering_refund = null;
if ( isset( $refund ) && is_object( $refund ) ) {
	$triggering_refund = array(
		'amount' => method_exists( $refund, 'get_amount' ) ? (float) $refund->get_amount() : 0.0,
		'reason' => method_exists( $refund, 'get_reason' ) ? (string) $refund->get_reason() : '',
	);
}

$ctx = ff_amz_email_context_from_order( $order, array(
	'email_key'         => 'customer_refunded_order',
	'partial_refund'    => isset( $partial_refund ) ? (bool) $partial_refund : false,
	'triggering_refund' => $triggering_refund,
) );
$sections = ff_amz_email_sections_for( 'customer_refunded_order', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_refunded_order', $ctx, $sections );
$body     = ff_amz_email_render_sections_plain( $sections );
$body    .= ff_amz_email_woo_extension_plain( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_plain_wrapper( $ctx, $body );
