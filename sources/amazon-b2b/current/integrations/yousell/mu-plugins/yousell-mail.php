<?php
/** Plugin Name: YouSell authenticated email */
defined( 'ABSPATH' ) || exit;

add_action( 'phpmailer_init', function ( $mailer ) {
	// Keep the credential outside public_html and out of WordPress options/exports.
	$path = dirname( rtrim( ABSPATH, '/\\' ) ) . '/ys-private-mail.php';
	$config = is_readable( $path ) ? require $path : array();
	if ( ! is_array( $config ) || empty( $config['password'] ) ) {
		throw new \PHPMailer\PHPMailer\Exception( 'Authenticated email configuration is unavailable.' );
	}
	$mailer->isSMTP();
	$mailer->Host = 'smtp.resend.com';
	$mailer->Port = 465;
	$mailer->SMTPSecure = 'ssl';
	$mailer->SMTPAuth = true;
	$mailer->Username = 'resend';
	$mailer->Password = $config['password'];
	$mailer->SMTPDebug = 0;
	$mailer->Timeout = 20;
	$mailer->SMTPOptions = array( 'ssl' => array(
		'verify_peer' => true, 'verify_peer_name' => true, 'allow_self_signed' => false,
	) );
	$mailer->setFrom( 'reports@notify.yousell.online', 'YouSell.Online', false );
	$mailer->Sender = 'reports@notify.yousell.online';
	if ( ! $mailer->getReplyToAddresses() ) {
		$mailer->addReplyTo( 'admin@yousell.online', 'YouSell.Online' );
	}
}, 100 );
