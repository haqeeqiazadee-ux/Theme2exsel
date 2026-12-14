<?php
/**
 * WooCommerce template override for WC_Email_Customer_New_Account (id
 * 'customer_new_account'). Real Woo variables in scope: $user_login,
 * $user_email, and (only when the account was created with an
 * auto-generated password) a set-password link -- represented here as
 * $set_password_url when provided by the caller. copy_state: derived_neutral.
 *
 * @package exsel-emails
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

$ctx = ff_amz_email_context_from_account(
	array(
		'user_login'       => isset( $user_login ) ? $user_login : '',
		'user_email'       => isset( $user_email ) ? $user_email : '',
		'set_password_url' => isset( $set_password_url ) ? $set_password_url : '',
	),
	array( 'email_key' => 'customer_new_account' )
);
$sections = ff_amz_email_sections_for( 'customer_new_account', $ctx );
$ctx      = ff_amz_email_finalize_ctx( 'customer_new_account', $ctx, $sections );
echo ff_amz_email_layout( $ctx, ff_amz_email_render_sections_html( $sections ) );
