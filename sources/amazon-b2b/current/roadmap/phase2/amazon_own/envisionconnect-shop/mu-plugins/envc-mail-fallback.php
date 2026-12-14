<?php
/**
 * Plugin Name: Envision Connect shop - PHP-mail fallback behind FluentSMTP
 * Description: FluentSMTP is the shop's only mailer (Microsoft 365 SMTP). When that sign-in is refused or the relay is down, FluentSMTP
 *              logs the send as failed and the mail is lost. This file retries the SAME message once through the host's own PHP
 *              mail(), From the same shop sender, so order, enquiry and account-recovery mail still leaves. It never touches the
 *              M365 connection or its credential, never fires when the primary send worked, retries once only (no loop), and
 *              marks the FluentSMTP log row "sent by PHP-mail fallback". Mail sent this way is SPF-aligned through the host
 *              but not DKIM-signed for the shop domain. Removing this file restores FluentSMTP's own behaviour.
 *
 * Founder-delegated order 2 Dec 2026 (via the Master Controller): order mail must leave tonight; the M365 sign-in fix stays the founder's.
 */

defined( 'ABSPATH' ) || exit;

/** noreply@ + this site's host (no www.), or '' when the host is unknown. */
function envc_mail_fallback_sender(): string {
	$host = preg_replace( '/^www\./i', '', (string) wp_parse_url( home_url(), PHP_URL_HOST ) );
	return '' === $host ? '' : 'noreply@' . $host;
}

/**
 * Retry a failed FluentSMTP send once through PHP mail().
 *
 * @param bool|mixed $status  Send status so far (false = failed).
 * @param int|string $log_id  FluentSMTP log row id.
 * @param object     $handler FluentSMTP provider handler (has getPhpMailer()).
 * @return bool|mixed True when the fallback delivered the message, else the status unchanged.
 */
function envc_mail_fallback_retry( $status, $log_id = 0, $handler = null ) {
	static $busy = false;
	if ( $status || $busy || ! is_object( $handler ) || ! method_exists( $handler, 'getPhpMailer' ) ) {
		return $status;
	}
	$mailer = $handler->getPhpMailer();
	if ( ! is_object( $mailer ) || ! method_exists( $mailer, 'send' ) ) {
		return $status;
	}
	$busy = true;
	try {
		$mailer->isMail();                 // the host's own sender, not the failed SMTP relay.
		$from = envc_mail_fallback_sender();
		if ( '' !== $from ) {
			$mailer->setFrom( $from, 'Envision Connect', false );   // a no-reply identity: the host is not the mailbox's provider.
			$mailer->Sender = $from;   // envelope sender (Return-Path): PHPMailer passes it to hsendmail as -f, so SPF is checked for the shop's own domain, aligned with From.
		}
		$reply = get_option( 'woocommerce_email_from_address', '' );
		if ( empty( $mailer->getReplyToAddresses() ) && is_string( $reply ) && is_email( $reply ) ) {
			$mailer->addReplyTo( $reply, 'Envision Connect B.V.' );   // replies still reach the shop mailbox; a Reply-To a caller set is kept.
		}
		$mailer->SMTPKeepAlive = false;
		$sent = (bool) $mailer->send();
	} catch ( \Throwable $e ) {
		$sent = false;
	}
	$busy = false;
	if ( ! $sent ) {
		return $status;
	}
	global $wpdb;
	if ( $log_id && isset( $wpdb ) && is_object( $wpdb ) ) {
		$table = $wpdb->prefix . 'fsmpt_email_logs';
		$wpdb->update(
			$table,
			array(
				'status'   => 'sent',
				'response' => serialize( array( 'fallback' => 'Sent by PHP-mail fallback (envc-mail-fallback) after the primary connection failed.' ) ), // phpcs:ignore WordPress.PHP.DiscouragedPHPFunctions.serialize_serialize -- FluentSMTP stores its log response serialised.
			),
			array( 'id' => (int) $log_id )
		);
	}
	return true;
}

// AFTER FluentSMTP's own handler (priority 10): with no fallback connection set it records the failure and returns false whatever the status
// it was given, so this must run last to have the final say; returning true makes wp_mail() report the delivery.
add_filter( 'fluentmail_email_sending_failed', 'envc_mail_fallback_retry', 20, 3 );
