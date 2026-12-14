<?php
/**
 * email-tokens.php — email-safe design-token layer for S3E transactional
 * emails.
 *
 * Derived from config/exsel_design_tokens.json (approved_tokens) and the
 * canonical hex values already emitted by ff-amz-tokens.php's :root block, NOT
 * re-derived independently. Every hex literal below is copy-checked against
 * that source (see the assertions in tests/test_s3e_email_templates.py
 * test_email_tokens_match_the_approved_source_of_truth).
 *
 * Why literal hex, not CSS custom properties: email clients (Outlook desktop
 * / Windows Mail in particular) do not resolve `var(--x)` reliably, and some
 * strip <style> blocks in specific contexts (forwarded mail, some webmail
 * proxies). Every colour used in the email templates is therefore a literal
 * hex value applied via an INLINE style attribute — the one layout technique
 * (see base-email-layout.php) proven to survive across Gmail, Outlook and
 * Apple Mail. A <style> block is still emitted for progressive enhancement
 * (hover states, media-query single-column collapse) but nothing load-bearing
 * depends on it resolving.
 *
 * Font stack: "system font stack with Mulish listed first but safe
 * fallbacks; NO remote font loading in email" (S3E brief, item 1). No
 * @font-face, no <link> to a font host, no Google Fonts import — Mulish is
 * listed first only for the rare client where it happens to already be an
 * installed system font; every other client falls through to a standard
 * web-safe sans-serif stack.
 *
 * @package exsel-emails
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_amz_email_tokens' ) ) {
	/**
	 * @return array<string,string> email-safe token map (hex / font-stack
	 *         strings only — no CSS var() references, see file header).
	 */
	function ff_amz_email_tokens() {
		return array(
			'navy'         => '#102A36', // header band, footer band
			'navy2'        => '#173F4D', // secondary dark surface
			'ink'          => '#0F172A', // primary body text, button text on gold
			'muted'        => '#53616A', // secondary text, footer copy
			'line'         => '#D7E0E4', // hairline borders / dividers
			'ground'       => '#F3F6F7', // outer page background
			'white'        => '#FFFFFF', // content card background
			'gold'         => '#F4B942', // primary button background
			'gold_border'  => '#D99A20', // primary button border (bulletproof outline)
			'teal'         => '#087A78', // links
			'teal_hover'   => '#075E5D',
			'green'        => '#087947', // confirmation / success status text
			'red'          => '#A3230B', // cancelled / failed status text
			'violet'       => '#6D4AFF', // reserved: not used in email v1 (kept for
			                              // parity with the sitewide token map; no
			                              // email surface currently needs it)
			// No @font-face / remote font: Mulish listed first for the rare
			// client that has it locally installed, web-safe stack after it.
			'font'         => 'Mulish,-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif',
		);
	}
}

if ( ! function_exists( 'ff_amz_email_button' ) ) {
	/**
	 * Bulletproof CTA button (Campaign Monitor / Litmus pattern): an Outlook
	 * VML fallback (rounded rect, exact px sizing) wrapped around a real
	 * padded, inline-styled <a> for every other client. No background image,
	 * no <button>, no CSS-only border-radius relied on as the only rounding
	 * mechanism (Outlook desktop ignores it).
	 *
	 * @param string $href     absolute URL (never a relative admin path).
	 * @param string $label    visible button text (already escaped by caller
	 *                         via ff_amz_email_esc — this function does not
	 *                         re-escape so it can also render escaped HTML
	 *                         entities intentionally, e.g. currency symbols).
	 * @param string $variant  'primary' (gold) | 'secondary' (outline).
	 * @return string
	 */
	function ff_amz_email_button( $href, $label, $variant = 'primary' ) {
		$t = ff_amz_email_tokens();
		$href = esc_url( $href );
		$is_primary = ( 'primary' === $variant );
		$bg     = $is_primary ? $t['gold'] : $t['white'];
		$text   = $is_primary ? $t['ink'] : $t['teal'];
		$border = $is_primary ? $t['gold_border'] : $t['teal'];

		$vml = '<!--[if mso]>'
			. '<v:roundrect xmlns:v="urn:schemas-microsoft-com:vml" xmlns:w="urn:schemas-microsoft-com:office:word" href="' . $href . '" '
			. 'style="height:44px;v-text-anchor:middle;width:220px;" arcsize="18%" strokecolor="' . $border . '" fillcolor="' . $bg . '">'
			. '<w:anchorlock/>'
			. '<center style="color:' . $text . ';font-family:Arial,sans-serif;font-size:15px;font-weight:bold;">' . $label . '</center>'
			. '</v:roundrect>'
			. '<![endif]-->';

		$html = '<!--[if !mso]><!-- -->'
			. '<a href="' . $href . '" target="_blank" rel="noopener" '
			. 'style="background-color:' . $bg . ';border:1px solid ' . $border . ';border-radius:8px;'
			. 'color:' . $text . ';display:inline-block;font-family:Arial,Helvetica,sans-serif;'
			. 'font-size:15px;font-weight:bold;line-height:44px;text-align:center;text-decoration:none;'
			. 'width:220px;-webkit-text-size-adjust:none;mso-hide:all;">' . $label . '</a>'
			. '<!--<![endif]-->';

		return '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:0 auto;">'
			. '<tr><td>' . $vml . $html . '</td></tr></table>';
	}
}
