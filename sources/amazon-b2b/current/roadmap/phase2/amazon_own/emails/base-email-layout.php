<?php
/**
 * base-email-layout.php — shared responsive HTML shell for every S3E
 * transactional email, plus the plain-text wrapper counterpart.
 *
 * Constraints honoured (S3E brief item 2):
 *  - 600px fluid, table-based (role="presentation" throughout).
 *  - Dark text on a light ground; no CSS position/flex/grid anywhere.
 *  - Every style is INLINE (see email-tokens.php header for why). The one
 *    <style> block below is progressive enhancement only (narrow-viewport
 *    single-column collapse + link hover) -- nothing load-bearing depends on
 *    it resolving in a client that strips <style>.
 *  - No <img> tag anywhere in the shell: the wordmark is styled text, so
 *    "alt text on every img" is satisfied vacuously and no remote asset or
 *    tracking-pixel-shaped request is introduced. If a raster logo is added
 *    later, it MUST carry alt text and MUST NOT be the only way to identify
 *    the sender (a text wordmark must remain in the <title>/preheader).
 *  - No external CSS/font link. No JavaScript (rejected by every mail
 *    client and stripped here to avoid the false signal of authoring it).
 *
 * @package exsel-emails
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_amz_email_esc' ) ) {
	/** Local esc_html wrapper so the templates read as intent, not a WP call. */
	function ff_amz_email_esc( $text ) {
		return function_exists( 'esc_html' ) ? esc_html( (string) $text ) : htmlspecialchars( (string) $text, ENT_QUOTES, 'UTF-8' );
	}
}

if ( ! function_exists( 'ff_amz_email_site_host' ) ) {
	/**
	 * Serving-domain brand string for the email chrome (wordmark, footer
	 * legal line, "on <host>" copy). Falls back to the canonical storefront
	 * host in the fixture harness, where home_url() does not exist -- same
	 * pattern as ff_amz_email_password_reset_url()'s harness fallback.
	 *
	 * Primary email rule (2 Dec 2026): this shared set is installed on several
	 * businesses' stores, so it must NEVER carry one store's host as a default.
	 * The host is the serving site's own (home_url); only where WordPress is
	 * absent (the fixture harness) is it taken from the FF_AMZ_EMAIL_HOST
	 * constant that the harness defines, else a neutral reserved name.
	 */
	function ff_amz_email_site_host() {
		if ( function_exists( 'home_url' ) && function_exists( 'wp_parse_url' ) ) {
			$host = (string) wp_parse_url( home_url( '/' ), PHP_URL_HOST );
			if ( '' !== $host ) { return $host; }
		}
		return defined( 'FF_AMZ_EMAIL_HOST' ) ? (string) FF_AMZ_EMAIL_HOST : 'store.invalid';
	}
}

if ( ! function_exists( 'ff_amz_email_layout' ) ) {
	/**
	 * @param array  $ctx        context built by ff_amz_email_context_from_order()
	 *                           or ff_amz_email_context_from_account(). Must
	 *                           carry 'preheader', 'my_exsel_url', 'support_url'.
	 * @param string $body_html  already-rendered inner content (see
	 *                           ff_amz_email_render_sections_html()).
	 * @return string full HTML document.
	 */
	function ff_amz_email_layout( array $ctx, $body_html ) {
		$t = ff_amz_email_tokens();
		$preheader = isset( $ctx['preheader'] ) ? (string) $ctx['preheader'] : '';
		$my_exsel  = isset( $ctx['my_exsel_url'] ) ? esc_url( $ctx['my_exsel_url'] ) : '';
		$support   = isset( $ctx['support_url'] ) ? esc_url( $ctx['support_url'] ) : '';
		$host      = ff_amz_email_site_host();
		$dot       = strrpos( $host, '.' );
		$host_left = false === $dot ? $host : substr( $host, 0, $dot );
		$host_tld  = false === $dot ? '' : substr( $host, $dot + 1 );

		ob_start();
		?>
<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="X-UA-Compatible" content="IE=edge">
<!--[if mso]>
<noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript>
<![endif]-->
<title><?php echo ff_amz_email_esc( $ctx['subject'] ?? $host ); ?></title>
<style>
  body,table,td,a{-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%;}
  table,td{mso-table-lspace:0pt;mso-table-rspace:0pt;}
  img{-ms-interpolation-mode:bicubic;border:0;line-height:100%;outline:none;text-decoration:none;}
  body{margin:0;padding:0;width:100%!important;background-color:<?php echo esc_attr( $t['ground'] ); ?>;}
  a.ffe-link{color:<?php echo esc_attr( $t['teal'] ); ?>;}
  a.ffe-link:hover{color:<?php echo esc_attr( $t['teal_hover'] ); ?>;}
  @media only screen and (max-width:620px){
    .ffe-container{width:100%!important;max-width:100%!important;}
    .ffe-fluid{width:100%!important;max-width:100%!important;}
    .ffe-stack td{display:block!important;width:100%!important;box-sizing:border-box;}
    .ffe-pad{padding-left:16px!important;padding-right:16px!important;}
  }
</style>
</head>
<body style="margin:0;padding:0;background-color:<?php echo esc_attr( $t['ground'] ); ?>;font-family:<?php echo esc_attr( $t['font'] ); ?>;">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;line-height:1px;color:<?php echo esc_attr( $t['ground'] ); ?>;">
<?php echo ff_amz_email_esc( $preheader ); ?>
</div>
<center role="article" aria-roledescription="email" lang="en" style="width:100%;background-color:<?php echo esc_attr( $t['ground'] ); ?>;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:<?php echo esc_attr( $t['ground'] ); ?>;">
<tr><td align="center" style="padding:24px 12px;">

<table role="presentation" class="ffe-container" width="600" cellpadding="0" cellspacing="0" border="0" style="width:600px;max-width:600px;">
  <tr>
    <td align="center" style="background-color:<?php echo esc_attr( $t['navy'] ); ?>;border-radius:16px 16px 0 0;padding:22px 24px;">
      <span style="font-family:<?php echo esc_attr( $t['font'] ); ?>;font-size:20px;font-weight:800;letter-spacing:-0.02em;color:<?php echo esc_attr( $t['white'] ); ?>;">
        <?php echo ff_amz_email_esc( $host_left ); ?><?php if ( '' !== $host_tld ) : ?><span style="color:<?php echo esc_attr( $t['gold'] ); ?>;">.</span><?php echo ff_amz_email_esc( $host_tld ); ?><?php endif; ?>
      </span>
    </td>
  </tr>
  <tr>
    <td class="ffe-pad" style="background-color:<?php echo esc_attr( $t['white'] ); ?>;padding:32px 24px;border-left:1px solid <?php echo esc_attr( $t['line'] ); ?>;border-right:1px solid <?php echo esc_attr( $t['line'] ); ?>;">
      <?php echo $body_html; /* phpcs:ignore -- already-escaped section HTML, see ff_amz_email_render_sections_html() */ ?>
    </td>
  </tr>
  <tr>
    <td class="ffe-pad" style="background-color:<?php echo esc_attr( $t['white'] ); ?>;padding:0 24px 28px 24px;border-left:1px solid <?php echo esc_attr( $t['line'] ); ?>;border-right:1px solid <?php echo esc_attr( $t['line'] ); ?>;border-radius:0 0 16px 16px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-top:1px solid <?php echo esc_attr( $t['line'] ); ?>;padding-top:18px;">
        <tr><td style="font-family:<?php echo esc_attr( $t['font'] ); ?>;font-size:13px;line-height:20px;color:<?php echo esc_attr( $t['muted'] ); ?>;">
          <?php if ( $my_exsel ) : ?>
          <a class="ffe-link" href="<?php echo $my_exsel; ?>" style="color:<?php echo esc_attr( $t['teal'] ); ?>;text-decoration:underline;">My account</a>
          &nbsp;&middot;&nbsp;
          <?php endif; ?>
          <?php if ( $support ) : ?>
          <a class="ffe-link" href="<?php echo $support; ?>" style="color:<?php echo esc_attr( $t['teal'] ); ?>;text-decoration:underline;">Help &amp; support</a>
          <?php endif; ?>
          <br><br>
          You are receiving this email because it relates to an order or account activity on <?php echo ff_amz_email_esc( $host ); ?>.
          <br>
          &copy; <?php echo esc_attr( gmdate( 'Y' ) ); ?> <?php echo ff_amz_email_esc( $host ); ?>. This is a transactional email, not marketing.
        </td></tr>
      </table>
    </td>
  </tr>
</table>

</td></tr>
</table>
</center>
</body>
</html>
		<?php
		return (string) ob_get_clean();
	}
}

if ( ! function_exists( 'ff_amz_email_plain_wrapper' ) ) {
	/**
	 * Plain-text envelope matching the HTML layout's structural pieces
	 * (wordmark line, body, My Exsel + support links, legal footer) so the
	 * HTML/plain parity test can compare like-for-like sections.
	 *
	 * @param array  $ctx
	 * @param string $body_plain already-rendered plain body (see
	 *                           ff_amz_email_render_sections_plain()).
	 * @return string
	 */
	function ff_amz_email_plain_wrapper( array $ctx, $body_plain ) {
		$host    = ff_amz_email_site_host();
		$lines   = array();
		$lines[] = strtoupper( $host );
		$lines[] = str_repeat( '-', 40 );
		$lines[] = '';
		$lines[] = trim( (string) $body_plain );
		$lines[] = '';
		$lines[] = str_repeat( '-', 40 );
		if ( ! empty( $ctx['my_exsel_url'] ) ) {
			$lines[] = 'My account: ' . $ctx['my_exsel_url'];
		}
		if ( ! empty( $ctx['support_url'] ) ) {
			$lines[] = 'Help & support: ' . $ctx['support_url'];
		}
		$lines[] = '';
		$lines[] = 'You are receiving this email because it relates to an order or account activity on ' . $host . '.';
		$lines[] = '(c) ' . gmdate( 'Y' ) . ' ' . $host . '. This is a transactional email, not marketing.';
		return implode( "\n", $lines ) . "\n";
	}
}
