<?php
/**
 * Plain-text alternative for customer-new-account.php (email id
 * 'customer_new_account'). Real Woo variables in scope: $user_login,
 * $user_email, $set_password_url.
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
echo ff_amz_email_plain_wrapper( $ctx, ff_amz_email_render_sections_plain( $sections ) );
