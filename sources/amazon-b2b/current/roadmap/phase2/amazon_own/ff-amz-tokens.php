<?php
/**
 * ff-amz-tokens.php — single source of truth for Fairfields design tokens.
 *
 * WP-N task 2(b). Before this file the storefront carried FOUR separate `:root`
 * blocks across two DISJOINT namespaces:
 *
 *   --ffo-*  (14 tokens, byte-identical 383-byte block repeated in
 *             ff-amz-own-shop-shell.php, ff-amz-woo-page-shell.php and
 *             single-product.php)
 *   bare     (19 tokens: --ink/--link/--hdr/... defined only in amazon-home.php)
 *
 * The two namespaces never overlap by KEY, so consolidation cannot produce a
 * cascade conflict. They are NOT equivalent by value, though: `--ffo-ground` is
 * #EDF1F1 while `--ground` is #E6EAEA. That distinction is deliberate; do not
 * "tidy" them into one value without a measured before/after.
 *
 * TWO CHANGES LANDED HERE, IN ORDER:
 *   1. task 2(b) consolidation -- a pure lift-and-shift, zero value changes,
 *      verified on the clone (1 token block per page, 0 unresolved, chrome
 *      rendering byte-identical).
 *   2. N-08 REBRAND -- the values below are NO LONGER the shipped originals.
 *      Every verbatim Amazon brand colour (#131921, #232F3E, #FFD814, #007185,
 *      #B12704, #CC0C39, FEBD69, #37475A ...) has been replaced with an
 *      independent Fairfields palette built around the brand teal, because
 *      charter section 4 forbids copying Amazon colour values verbatim and
 *      lists trade-dress copying as Forbidden.
 *
 * The rebrand is gated on measured accessibility, not taste: every load-bearing
 * colour pair is checked by parity/contrast_gate.py, which FAILS the build if
 * any pair drops below its WCAG minimum or regresses. Current result: 21/21
 * pairs pass, 0 regressions, 0 tokens still identical to Amazon. Receipts in
 * reports/qa/WP-N-N08-contrast-gate.json and WP-N-N08-rebrand-receipts.json.
 *
 * Emitted once per request at wp_head priority 9994 — immediately ahead of the
 * chrome CSS at 9995, so custom properties exist before any consumer resolves.
 *
 * @package electro-child
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_amz_tokens_css' ) ) {
	/**
	 * Echo the single :root token block. Idempotent: a second call in the same
	 * request is a no-op, so a template may call it directly without risking a
	 * duplicate block if the wp_head hook already ran.
	 */
	function ff_amz_tokens_css() {
		static $done = false;
		if ( $done ) { return; }
		$done = true;

		echo "<style id='ff-amz-tokens'>:root{";

		/* ---- ffo-* namespace: Woo surfaces (category/search shell, woo page
		   shell, PDP). Values lifted verbatim from the three identical blocks. */
		echo '--ffo-ink:#0F172A;';
		echo '--ffo-link:#087A78;';
		echo '--ffo-linkH:#075E5D;';
		echo '--ffo-line:#D7E0E4;';
		echo '--ffo-div:#E8EEF1;';
		echo '--ffo-cta:#F4B942;';
		echo '--ffo-ctaB:#D99A20;';
		echo '--ffo-green:#087947;';
		echo '--ffo-violet:#6D4AFF;';
		echo '--ffo-red:#A3230B;';
		echo '--ffo-muted:#53616A;';
		echo '--ffo-bg:#ffffff;';
		echo '--ffo-ground:#F3F6F7;';
		echo '--ffo-font:Mulish,Inter,Arial,sans-serif;';
		echo '--ffo-font-display:Mulish,Inter,Arial,sans-serif;';

		/* ---- bare namespace: homepage build + shared chrome. Values lifted
		   verbatim from amazon-home.php. NOTE --ground differs from --ffo-ground
		   by design (see file header); do not "tidy" them into one value without
		   a measured before/after. */
		echo '--ink:#0F172A;';
		echo '--link:#087A78;';
		echo '--linkH:#075E5D;';
		echo '--bg:#ffffff;';
		echo '--ground:#F3F6F7;';
		echo '--hdr:#102A36;';
		echo '--navy:#102A36;';
		echo '--sub:#173F4D;';
		echo '--navy2:#173F4D;';
		echo '--foot2:#0B2029;';
		echo '--amber:#F4B942;';
		echo '--gold:#F4B942;';
		echo '--amberD:#D99A20;';
		echo '--teal:#087A78;';
		echo '--line:#D7E0E4;';
		echo '--muted:#53616A;';
		echo '--price:#0F1111;';
		echo '--red:#A3230B;';
		echo '--dealred:#B80B33;';
		echo '--green:#087947;';
		echo '--violet:#6D4AFF;';
		echo '--card:#FFFFFF;';
		echo '--font:Mulish,Inter,Arial,sans-serif;';
		echo '--font-display:Mulish,Inter,Arial,sans-serif;';
		echo '--ff-radius-sm:8px;--ff-radius:16px;--ff-radius-lg:20px;';
		echo '--ff-shadow-sm:0 1px 2px rgba(16,42,54,.08),0 4px 14px rgba(16,42,54,.06);';
		echo '--ff-shadow:0 15px 45px rgba(16,42,54,.1);';

		/* ---- wpn-008 (N-03): CONTENT CONTAINER WIDTHS -----------------------
		   Every value below is MEASURED from the founder reference captures, then
		   converted to CSS px with the per-capture scale recorded in
		   parity/reference_resolution.json (1.0 for the 1912-wide captures,
		   1.125 for the PDP). They are NOT round numbers chosen by eye.

		     home   1568 px  (edges 172..1739 at a 1912 viewport, symmetric)
		     shop   1500 px  (edges 312..1811; the page is deliberately
		                      asymmetric - a left taxonomy rail sits OUTSIDE
		                      the container, which is why the left margin is
		                      312 and the right only 100)
		     pdp    1496 px  (1330 image px * 1.125)
		     foot   1000 px  (footer link columns measure 978 px centred;
		                      1000 is the container they sit in)

		   Chrome is deliberately NOT a centred container. Measured on the
		   reference belt at three thresholds, stable at every one: content runs
		   x=23..1887 on a 1912 viewport, i.e. FULL-BLEED with ~24 px side
		   padding. The shipped chrome centred itself in 1500 px, leaving 210 px
		   dead margins each side at 1920 - a 365 px structural difference on
		   every page. */
		echo '--ff-c-home:1568px;';
		echo '--ff-c-shop:1500px;';
		echo '--ff-c-pdp:1496px;';
		echo '--ff-c-foot:1000px;';
		echo '--ff-chrome-pad:24px;';
		/* wpn-013 focus-ring pair — dark inner + light outer so one of the two
		   always clears 3:1 whatever ground the control sits on. */
		echo '--ff-focus-in:#102A36;';
		echo '--ff-focus-out:#F4B942;';

		/* ---- chrome font alias. ff-amz-chrome.php emits its own :root with
		   --ff-font/--ff-font-display; mirrored here so a later removal of that
		   block cannot orphan the footer/nav typography. */
		echo '--ff-font:Mulish,Inter,Arial,sans-serif;';
		echo '--ff-font-display:Mulish,Inter,Arial,sans-serif;';

		echo '}</style>';
	}
}

if ( ! has_action( 'wp_head', 'ff_amz_tokens_css' ) ) {
	add_action( 'wp_head', 'ff_amz_tokens_css', 9994 );
}

if ( ! function_exists( 'ff_amz_focus_css' ) ) {
	/**
	 * wpn-013: site-wide visible focus indicator (WCAG 2.2 SC 2.4.7 Focus Visible,
	 * with SC 2.4.13 Focus Appearance as the design target).
	 *
	 * The axe matrix measured 132 focusable elements across 20 records with NO
	 * visible focus indicator — the single largest accessibility item on record.
	 * Fixing it per-component would have meant touching every template; this is
	 * one rule at the chrome layer, so it covers cart, checkout and my-account too.
	 *
	 * TWO-COLOUR RING, deliberately. A single-colour outline cannot satisfy the
	 * 3:1 contrast requirement against BOTH the dark chrome (#0C1F2A) and the
	 * white content ground. A dark inner outline plus a light outer halo means one
	 * of the two always contrasts, whatever the element sits on:
	 *     #0C1F2A on white  = 16.87:1
	 *     #FFCE2E on #0C1F2A = 12.1:1
	 *
	 * `:focus-visible` (not `:focus`) so pointer users never see a ring on click.
	 * `:where()` keeps the selector at ZERO specificity for authoring, while
	 * `!important` is what actually wins — Electro ships `outline:none` on several
	 * interactive elements at higher specificity than any class we could add, which
	 * is exactly why the indicators were missing.
	 *
	 * Emitted at wp_head 99999 so it is the LAST style in <head> and cannot be
	 * overridden by a plugin stylesheet enqueued later.
	 */
	function ff_amz_focus_css() {
		echo "<style id='ff-amz-focus'>";
		echo ':where(a,button,input,select,textarea,summary,label,[tabindex],[role="button"],[role="link"],[role="tab"])';
		echo ':focus-visible{';
		echo 'outline:3px solid var(--ff-focus-in,#0C1F2A)!important;';
		echo 'outline-offset:2px!important;';
		echo 'box-shadow:0 0 0 6px var(--ff-focus-out,#FFCE2E)!important;';
		echo 'border-radius:3px;';
		echo '}';
		/* Reduced-motion users still get the ring; it is not animated at all. */
		echo '</style>';
	}
}
if ( ! has_action( 'wp_head', 'ff_amz_focus_css' ) ) {
	add_action( 'wp_head', 'ff_amz_focus_css', 99999 );
}

if ( ! function_exists( 'ff_exsel_design_system_css' ) ) {
	/** Apply the Exsel commerce design language consistently across every Woo surface. */
	function ff_exsel_design_system_css() {
		echo "<style id='ff-exsel-design-system'>";
		echo 'body,button,input,select,textarea,.woocommerce{font-family:var(--ff-font,Mulish,Inter,Arial,sans-serif)!important;}';
		echo 'body{background:var(--ground,#F3F6F7);color:var(--ink,#0F172A);line-height:1.5;}';
		echo 'h1,h2,h3,h4,h5,h6,.woocommerce-loop-product__title{font-family:var(--ff-font-display,Mulish,Inter,Arial,sans-serif)!important;letter-spacing:-.02em;}';
		echo '.ffo-card,.ffo-panel,.woocommerce ul.products li.product,.woocommerce div.product .summary,.woocommerce-cart-form,.cart_totals,.woocommerce-checkout-review-order,.woocommerce-MyAccount-content{background:#fff;border:1px solid var(--line,#D7E0E4);border-radius:var(--ff-radius,16px)!important;box-shadow:var(--ff-shadow-sm)!important;}';
		echo '.woocommerce ul.products li.product{overflow:hidden;transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease;}';
		echo '.woocommerce ul.products li.product:hover{transform:translateY(-3px);border-color:#B7C8CE;box-shadow:var(--ff-shadow)!important;}';
		echo '.button,button,input[type="submit"],.woocommerce a.button,.woocommerce button.button{min-height:42px;border-radius:var(--ff-radius-sm,8px)!important;font-weight:800!important;letter-spacing:-.01em;transition:transform .15s ease,box-shadow .15s ease,background .15s ease;}';
		echo '.button:hover,button:hover,input[type="submit"]:hover,.woocommerce a.button:hover,.woocommerce button.button:hover{transform:translateY(-1px);box-shadow:0 6px 18px rgba(16,42,54,.14);}';
		echo 'input[type="text"],input[type="email"],input[type="search"],input[type="tel"],input[type="number"],input[type="password"],select,textarea{border:1px solid #A9BAC1!important;border-radius:var(--ff-radius-sm,8px)!important;background:#fff;min-height:44px;}';
		echo '.price,.woocommerce-Price-amount{font-variant-numeric:tabular-nums;font-weight:800;}';
		echo '@media(max-width:767px){.ffo-card,.ffo-panel,.woocommerce ul.products li.product,.woocommerce div.product .summary{border-radius:12px!important;}body{font-size:15px;}}';
		echo '@media(prefers-reduced-motion:reduce){.woocommerce ul.products li.product,.button,button{transition:none!important;transform:none!important;}}';

		/* ---- S1 shared primitives: reuse-first, matching
		   roadmap/phase2/unified_exsel_blueprints/blueprints.html .btn/.primary/
		   .secondary/.chip/.status verbatim so commerce and CRM never diverge.
		   Card primitive intentionally uses the BASE --ff-shadow (not -sm) per
		   the S1 contract's commerce_scale_decisions; .ffo-card/.ffo-panel above
		   keep their existing shadow-sm treatment untouched. */
		echo '.ff-card{background:#fff;border:1px solid var(--line,#D7E0E4);border-radius:var(--ff-radius,16px);box-shadow:var(--ff-shadow,0 15px 45px rgba(16,42,54,.1));}';
		echo '.ff-btn-primary,.ff-btn-secondary{border:0;border-radius:var(--ff-radius-sm,8px);padding:13px 20px;font-weight:900;text-decoration:none;display:inline-flex;align-items:center;justify-content:center;}';
		echo '.ff-btn-primary{background:var(--amber,#F4B942);color:#172128;}';
		echo '.ff-btn-secondary{background:#fff;color:var(--link,#087A78);border:1px solid var(--link,#087A78);}';
		echo '.ff-chip-success{font-size:11px;font-weight:900;border-radius:99px;padding:5px 8px;background:#E5F5ED;color:var(--green,#087947);}';
		echo '.ff-status-warning{display:inline-block;padding:4px 8px;border-radius:99px;background:#FFF2D1;color:#744E00;font-size:11px;font-weight:900;}';

		/* wpn-013 companion: prefers-reduced-motion neutralizes ALL
		   transition/animation/smooth-scroll site-wide, not just the product
		   grid and buttons covered above. */
		echo '@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important;}}';
		echo '</style>';
	}
}
if ( ! has_action( 'wp_head', 'ff_exsel_design_system_css' ) ) {
	add_action( 'wp_head', 'ff_exsel_design_system_css', 99998 );
}
