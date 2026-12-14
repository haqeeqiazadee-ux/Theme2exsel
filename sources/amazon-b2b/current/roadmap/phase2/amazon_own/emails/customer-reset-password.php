<?php
/**
 * WooCommerce template override for WC_Email_Customer_Reset_Password (id
 * 'customer_reset_password'). Real Woo variables in scope: $user_login,
 * $reset_key (no $order -- this is an account-only email). copy_state:
 * derived_neutral. No order context exists for this template, so
 * ff_amz_email_context_from_account() is used instead of the order adapter.
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$reset_url = ff_amz_email_password_reset_url(
	isset( $user_login ) ? $user_login : '',
	isset( $reset_key ) ? $reset_key : ''
);

$ctx = ff_amz_email_context_from_account(
	array(
		'user_login' => isset( $user_login ) ? $user_login : '',
		'reset_url'  => $reset_url,
	),
	array( 'email_key' => 'customer_reset_password' )
);
$sections = ff_amz_email_sections_for( 'customer_reset_password', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_reset_password', $ctx, $sections );
echo ff_amz_email_layout( $ctx, ff_amz_email_render_sections_html( $sections ) );
