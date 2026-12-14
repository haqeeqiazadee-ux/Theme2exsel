<?php
/**
 * Plugin Name: Page shell for plain content pages
 * Description: Founder defect report 2026-12-09: pages such as About, FAQs, Terms and Contact on the theme2exsel sites ran as a
 * narrow column hugging the left edge with a large empty area to the right and cramped headings. Cause: the theme gives a
 * plain page (main.wrap.page-main > article.entry) `.entry{max-width:78ch}` inside a full-width wrap, with no container.
 * This stylesheet centres the article in a readable card and gives its headings, lists and links proper spacing, using the
 * theme's own variables. Pages with their own layout (legal pages, cart, account, home) do not use .page-main > .entry and are untouched.
 * Rollback: delete this file.
 *
 * PREVIEW GATE: while EXSEL_PSHELL_TOKEN is not empty the stylesheet is printed only for requests carrying ?psprev=<token>.
 */

defined( 'ABSPATH' ) || exit;

const EXSEL_PSHELL_TOKEN = '';

add_action( 'wp_head', static function () {
	if ( is_admin() || ! is_page() ) {
		return;
	}
	if ( '' !== EXSEL_PSHELL_TOKEN ) {
		$given = isset( $_GET['psprev'] ) && is_string( $_GET['psprev'] ) ? $_GET['psprev'] : '';
		if ( ! hash_equals( EXSEL_PSHELL_TOKEN, $given ) ) {
			return;
		}
		if ( ! defined( 'DONOTCACHEPAGE' ) ) {
			define( 'DONOTCACHEPAGE', true );
		}
		if ( ! headers_sent() ) {
			header( 'X-LiteSpeed-Cache-Control: no-cache' );
		}
	}
	echo '<style id="exsel-page-shell">'
		. '.page-main>.entry{max-width:960px;margin:var(--s-5,24px) auto 0;background:var(--surface,#fff);border:1px solid var(--line,#d6dce5);border-radius:var(--r-s,8px);padding:clamp(20px,3.5vw,44px)}'
		. '.page-main>.entry>.ttl{margin:0 0 var(--s-4,16px)}'
		. '.page-main>.entry .entry-content{font-size:var(--fs-2,1rem);line-height:1.7}'
		. '.page-main>.entry .entry-content>*+*{margin-top:var(--s-4,16px)}'
		. '.page-main>.entry .entry-content h2{font-size:1.35rem;margin-top:var(--s-6,32px);padding-top:var(--s-5,24px);border-top:1px solid var(--div,#e5e9ef)}'
		. '.page-main>.entry .entry-content h2:first-child{margin-top:0;padding-top:0;border-top:0}'
		. '.page-main>.entry .entry-content h3{font-size:1.1rem;margin-top:var(--s-5,24px)}'
		. '.page-main>.entry .entry-content ul,.page-main>.entry .entry-content ol{padding-left:1.4em}'
		. '.page-main>.entry .entry-content li+li{margin-top:var(--s-2,8px)}'
		. '.page-main>.entry .entry-content table{width:100%;border-collapse:collapse}'
		. '.page-main>.entry .entry-content th,.page-main>.entry .entry-content td{padding:8px 10px;border-bottom:1px solid var(--div,#e5e9ef);text-align:left;vertical-align:top}'
		. '.page-main>.entry .entry-content hr{border:0;border-top:1px solid var(--div,#e5e9ef);margin:var(--s-5,24px) 0}'
		. '</style>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static stylesheet.
}, 99 );
