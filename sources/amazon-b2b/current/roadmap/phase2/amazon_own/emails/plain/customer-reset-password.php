<?php
/**
 * Plain-text alternative for customer-reset-password.php (email id
 * 'customer_reset_password'). Real Woo variables in scope: $user_login,
 * $reset_key.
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
echo ff_amz_email_plain_wrapper( $ctx, ff_amz_email_render_sections_plain( $sections ) );
