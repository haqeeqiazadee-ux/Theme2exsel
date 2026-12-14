<?php
/**
 * Plugin Name: Envision order attribution waits for consent
 * Description: WooCommerce Order Attribution (sourcebuster.js) set its sbjs_* cookies on the first page view, before any
 *              consent. This holds it until the visitor has accepted (ruling R2: nothing is set before opt-in, and a
 *              missing consent signal means no).
 *
 * How, with WooCommerce's own switches:
 *  - Server: the filter wc_order_attribution_allow_tracking always returns false, so every page, cached or not, is
 *    printed with allowTracking=false (the HTML never depends on the visitor).
 *  - Browser, before WooCommerce starts: a small script printed just before order-attribution.js reads the Exsel Consent
 *    cookie (xs_consent) and sets wc_order_attribution.params.allowTracking from it. A visitor who has accepted keeps
 *    tracking on every page (cookies are never deleted between pages, so a campaign source survives to checkout); a visitor
 *    who has not accepted gets false, so WooCommerce starts nothing and sets no sbjs_* cookie.
 *  - Browser, after: a footer script follows the xs:consent event (consent given or withdrawn on this page) and calls
 *    wc_order_attribution.setOrderTracking(). One pending retry at most, always acting on the latest consent state.
 *  - Fail closed: no cookie, a malformed cookie, a missing Exsel Consent, or a missing WooCommerce script all mean no tracking.
 *
 * Exsel Consent shows one optional choice on this store (Marketing, which covers campaign measurement), so attribution
 * follows analytics OR marketing consent.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

add_filter( 'wc_order_attribution_allow_tracking', '__return_false', 99 );

/** Runs immediately before WooCommerce's order-attribution.js, after its params are printed. Plain JS so the QA test can run it as printed. */
function envision_attribution_consent_pre_js(): string {
	return <<<'JS'
(function(w,d){
var RE=/(?:^|; )xs_consent=v1\.([01])([01])([01])\.(\d{9,11})(?:;|$)/,o=w.wc_order_attribution;
if(!o||!o.params){return;}
var m=d.cookie.match(RE);
o.params.allowTracking=!!m&&(m[2]==='1'||m[3]==='1');
})(window,document);
JS;
}

/** Runs after the page's other footer scripts: follows consent changes made on this page. */
function envision_attribution_consent_js(): string {
	return <<<'JS'
(function(w,d){
var RE=/(?:^|; )xs_consent=v1\.([01])([01])([01])\.(\d{9,11})(?:;|$)/,want=null,timer=null,tries=0;
function stored(){var m=d.cookie.match(RE);return !!m&&(m[2]==='1'||m[3]==='1');}
function flush(){
if(want===null){return true;}
var o=w.wc_order_attribution;
if(!o||!o.params){return false;}
if(typeof o.setOrderTracking!=='function'){o.params.allowTracking=want;return false;}
if(o.params.allowTracking!==want){o.setOrderTracking(want);}
return true;
}
function go(allow){
want=allow;tries=0;
if(flush()){if(timer){clearInterval(timer);timer=null;}return;}
if(timer){return;}
timer=setInterval(function(){if(flush()||++tries>40){clearInterval(timer);timer=null;}},250);
}
go(stored());
d.addEventListener('xs:consent',function(e){var c=(e&&e.detail)||{};go(c.set===true&&(c.a===true||c.m===true));});
})(window,document);
JS;
}

add_action(
	'wp_enqueue_scripts',
	static function () {
		// After WooCommerce registers its script (priority 10). Without the script there is nothing to hold back.
		if ( wp_script_is( 'wc-order-attribution', 'registered' ) ) {
			wp_add_inline_script( 'wc-order-attribution', envision_attribution_consent_pre_js(), 'before' );
		}
	},
	99
);

add_action(
	'wp_footer',
	static function () {
		if ( is_admin() || wp_doing_ajax() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) ) {
			return;
		}
		// After WooCommerce prints its footer scripts (priority 20) and Exsel Consent's footer script (100), so the
		// order-attribution object exists. A retry loop in the script covers a late load.
		echo "<script id=\"envision-attribution-consent\">\n" . envision_attribution_consent_js() . "\n</script>\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed string, no input.
	},
	110
);
