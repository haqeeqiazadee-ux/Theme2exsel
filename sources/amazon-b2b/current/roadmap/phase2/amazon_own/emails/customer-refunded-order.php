<?php
/**
 * WooCommerce template override for WC_Email_Customer_Refunded_Order (id
 * 'customer_refunded_order'). Real Woo variables in scope: $order,
 * $refund (the WC_Order_Refund instance that TRIGGERED this specific send --
 * WC_Email_Customer_Refunded_Order::trigger() passes it explicitly),
 * $partial_refund (bool), $sent_to_admin, $plain_text, $email -- the SAME
 * template file handles both full and partial refunds in stock WooCommerce,
 * and this override keeps that convention rather than splitting it.
 * copy_state: approved_locked -- subject verbatim from microcopy.md "Refund
 * issued".
 *
 * S3E-R4: the refund AMOUNT comes from the passed $refund object, not from
 * scanning $order->get_refunds() and grabbing the last one -- with multiple
 * refunds those are not the same thing.
 * S3E-R5 (privacy): the admin-authored refund REASON is never rendered here
 * regardless of source -- see ff_amz_email_sections_for()'s
 * 'customer_refunded_order' case in ff-amz-emails.php.
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$sent_to_admin = isset( $sent_to_admin ) ? (bool) $sent_to_admin : false;
$plain_text    = isset( $plain_text ) ? (bool) $plain_text : false;
$email         = isset( $email ) ? $email : null;

$triggering_refund = null;
if ( isset( $refund ) && is_object( $refund ) ) {
	$triggering_refund = array(
		'amount' => method_exists( $refund, 'get_amount' ) ? (float) $refund->get_amount() : 0.0,
		'reason' => method_exists( $refund, 'get_reason' ) ? (string) $refund->get_reason() : '',
	);
}

$ctx      = ff_amz_email_context_from_order( $order, array(
	'email_key'         => 'customer_refunded_order',
	'partial_refund'    => isset( $partial_refund ) ? (bool) $partial_refund : false,
	'triggering_refund' => $triggering_refund,
) );
$sections = ff_amz_email_sections_for( 'customer_refunded_order', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_refunded_order', $ctx, $sections );
$body     = ff_amz_email_render_sections_html( $sections );
$body    .= ff_amz_email_woo_extension_html( $order, $email, $sent_to_admin, $plain_text );
echo ff_amz_email_layout( $ctx, $body );
