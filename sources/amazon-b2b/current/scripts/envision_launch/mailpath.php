<?php
// READ-ONLY: how does this store send mail? Prints names, hosts and booleans only. No credentials, no sending.
defined( 'ABSPATH' ) || exit;
$rf = new ReflectionFunction( 'wp_mail' );
echo 'wp_mail_file=' . str_replace( ABSPATH, '', str_replace( '\\', '/', $rf->getFileName() ) ) . "\n";
$act = (array) get_option( 'active_plugins' );
echo 'mail_plugins_active=' . implode( ',', array_filter( $act, function ( $p ) { return (bool) preg_match( '/smtp|mail|postman|fluent|sendgrid|resend|brevo|mailgun|ses|post-smtp/i', $p ); } ) ) . "\n";
$mu = glob( WPMU_PLUGIN_DIR . '/*.php' ); $hits = array();
foreach ( (array) $mu as $f ) { $t = @file_get_contents( $f ); if ( $t && preg_match( '/phpmailer_init|wp_mail_from|pre_wp_mail|wp_mail_smtp|SMTPHost/i', $t ) ) { $hits[] = basename( $f ); } }
echo 'mu_plugins_touching_mail=' . implode( ',', $hits ) . "\n";
foreach ( array( 'WPMS_ON', 'WPMS_MAILER', 'WPMS_SMTP_HOST', 'WPMS_MAIL_FROM', 'POST_SMTP_ENDPOINT', 'FLUENTMAIL', 'ENVC_SMTP_HOST' ) as $c ) { if ( defined( $c ) ) { echo "const_defined=$c\n"; } }
foreach ( array( 'admin_email', 'woocommerce_email_from_address', 'woocommerce_new_order_email_recipient' ) as $o ) { $v = get_option( $o ); echo "opt $o=" . ( is_array( $v ) ? json_encode( $v ) : $v ) . "\n"; }
foreach ( array( 'wp_mail_smtp', 'fluentmail-settings', 'postman_options' ) as $o ) { $v = get_option( $o ); if ( $v ) { echo "opt_present=$o keys=" . ( is_array( $v ) ? implode( ',', array_keys( $v ) ) : 'scalar' ) . "\n"; if ( 'wp_mail_smtp' === $o && isset( $v['mail'] ) ) { echo '  mailer=' . ( $v['mail']['mailer'] ?? '' ) . ' from_email=' . ( $v['mail']['from_email'] ?? '' ) . ' force=' . ( ! empty( $v['mail']['from_email_force'] ) ? 1 : 0 ) . "\n"; } } }
require_once ABSPATH . WPINC . '/PHPMailer/PHPMailer.php'; require_once ABSPATH . WPINC . '/PHPMailer/SMTP.php'; require_once ABSPATH . WPINC . '/PHPMailer/Exception.php';
$m = new PHPMailer\PHPMailer\PHPMailer( true ); $m->setFrom( apply_filters( 'wp_mail_from', 'wordpress@envision-connect.com' ), 'x', false );
$m->isMail(); do_action_ref_array( 'phpmailer_init', array( &$m ) );
echo 'effective_mailer=' . $m->Mailer . ' host=' . $m->Host . ' port=' . $m->Port . ' smtpauth=' . ( $m->SMTPAuth ? 1 : 0 ) . ' secure=' . $m->SMTPSecure . ' from=' . $m->From . ' sender_envelope=' . ( $m->Sender ? $m->Sender : '(unset: PHP mail uses the account default)' ) . "\n";
echo 'wp_mail_from_filter=' . apply_filters( 'wp_mail_from', 'wordpress@' . wp_parse_url( home_url(), PHP_URL_HOST ) ) . "\n";
echo 'sendmail_path=' . ini_get( 'sendmail_path' ) . ' | server_addr=' . ( isset( $_SERVER['SERVER_ADDR'] ) ? $_SERVER['SERVER_ADDR'] : gethostbyname( gethostname() ) ) . ' | hostname=' . gethostname() . "\n";
