<?php
/**
 * Electro Child
 *
 * @package electro-child
 */

/*
 * WP-N: direct-access guard. The captured production copy did NOT have one --
 * this is the single DELIBERATE divergence from the byte-identical live state
 * recorded below, added because verify_amazon_own_build.py requires it of every
 * shipped PHP file and the requirement is correct. It is a no-op under
 * WordPress (ABSPATH is always defined by the time a theme's functions.php
 * loads) and only blocks direct HTTP execution of the file.
 */
if ( ! defined( 'ABSPATH' ) ) { exit; }

/**
 * Include all your custom code here
 */

/*
 * WP-N governance note (2026-07-27)
 * ---------------------------------
 * This file is the wiring hub for every ff-* include in the child theme, yet it
 * was previously NOT in the repository and NOT in any deploy manifest -- it
 * existed only as live server state. That made 2(b)/2(c) unrepeatable on
 * production: any new include had to be wired by hand-editing a file nobody
 * tracked. It is now version-controlled here and shipped by
 * deploy_amazon_own.py, and verified by verify_amazon_own_build.py.
 *
 * When this file was captured, the clone and production copies were BYTE-
 * IDENTICAL (sha256 cad18ab4..., 922 bytes), so this is a faithful record of
 * production state, not a reconstruction.
 *
 * Highest-risk file in the stack: every template depends on these requires
 * resolving. Each require stays function_exists-guarded so a double-include can
 * never fatal, and the deployer runs an on-box `php -l` with auto-restore.
 *
 * NOTE: the seven required files below live in FIVE different roadmap
 * directories and are shipped by other DEPLOY.md processes, not by
 * deploy_amazon_own.py. That split remains an open governance gap -- recorded
 * in reports/WP-N-parity-rebuild-report.md rather than silently widened here.
 */

/* wpn-004 (task 2b): single source of truth for design tokens. Must load before
   any consumer so the :root custom properties exist when component CSS resolves;
   it self-registers on wp_head at priority 9994, immediately ahead of the chrome
   CSS at 9995. Guarded like every other include. */
if ( ! function_exists( 'ff_amz_tokens_css' ) ) { require get_stylesheet_directory() . '/ff-amz-tokens.php'; }

if ( ! function_exists('ff_chrome_departments') ) { require get_stylesheet_directory() . '/ff-chrome-functions.php'; }

if ( ! function_exists('ff_ui_topband') ) { require get_stylesheet_directory() . '/ff-ui-functions.php'; }

if ( ! function_exists('ff_pdp_bullets') ) { require get_stylesheet_directory() . '/ff-pdp-functions.php'; }

if ( ! function_exists('ff_amz_buybox_open') ) { require get_stylesheet_directory() . '/ff-amazon-pdp-functions.php'; }

if ( ! function_exists('ff_amz_pdp_overview_table') ) { require get_stylesheet_directory() . '/ff-amz-pdp-exact.php'; }

if ( ! function_exists('ff_amz_cat_force_list_columns') ) { require get_stylesheet_directory() . '/ff-amz-category.php'; }

if ( ! function_exists('ff_amz_render_header') ) { require get_stylesheet_directory() . '/ff-amz-chrome.php'; }

/* wpn-012 (Wave 5): per-template dequeue of render-blocking assets proven unused
   on the storefront browse/detail templates. Loaded last so it can see everything
   other includes registered. */
if ( ! function_exists( 'ff_amz_dequeue_unused_assets' ) ) { require get_stylesheet_directory() . '/ff-amz-assets.php'; }

/* Exact SKU/EAN results-page bridge. Narrow identifier shapes only; ordinary
   fuzzy/title/brand searches remain owned by Advanced Woo Search. */
if ( ! function_exists( 'ff_amz_bridge_exact_identifier_search' ) ) { require get_stylesheet_directory() . '/ff-amz-search.php'; }

/* Default-deny boundary for legacy marketing and recently-viewed emitters. */
if ( ! function_exists( 'ff_amz_enforce_default_deny_consent' ) ) { require get_stylesheet_directory() . '/ff-amz-privacy.php'; }

/* Exsel 2026 decision assistance: deterministic catalogue reason codes only.
   No provider call, cookie, profiling, or generated claim. */
if ( ! function_exists( 'ff_exsel_product_reason_codes' ) && file_exists( get_stylesheet_directory() . '/ff-exsel-assist.php' ) ) { require get_stylesheet_directory() . '/ff-exsel-assist.php'; }

/* pod-001 (Payment plan S2.1/S2.2/S1.7): theme2exsel POD integration layer.
   Deploys DARK by design -- registers nothing customer-visible until
   FF_POD_ENABLED + FF_POD_ENGINE_URL + FF_POD_ENGINE_HMAC are defined in
   wp-config.php (Track P clearance). Fail-safe posture: engine unreachable or
   this require removed => checkout is prepaid-only, exactly the strategy's
   conservative default. See POD_INTEGRATION.md in this directory.
   Codex QA C1 (2026-07-27): file_exists-guarded, unlike the seven includes
   above -- ff-amz-pod.php is NEW to the deploy manifest, and a manifest slip
   must degrade to prepaid-only, never fatal the storefront. */
if ( ! function_exists('ff_pod_enabled') && file_exists( get_stylesheet_directory() . '/ff-amz-pod.php' ) ) { require get_stylesheet_directory() . '/ff-amz-pod.php'; }

/* pod-003: prepaid-conversion bridge. The prepaid-only holdout is the
   cannibalization control -- without this feed the control arm produces NO
   outcomes and cannibalization is unmeasurable, which silently defeats the
   whole experiment layer. Minimal payload by design (no PII); posts to
   /prepaid/conversion, never /events (routing prepaid into the POD ladder was
   defect R2-2). Same dark-by-default rule: inert without the FF_POD_*
   constants. Rollback = remove this line. */
if ( ! function_exists('ff_prepaid_configured') && file_exists( get_stylesheet_directory() . '/ff-amz-prepaid.php' ) ) { require get_stylesheet_directory() . '/ff-amz-prepaid.php'; }

/* pod-005: checkout policy (strategy 4 -- denomination rounding, surcharge
   guard, ranking randomization) and the public "verify this message" lookup
   (strategy 4 messaging integrity / strategy 16 entry criterion). Both are
   file_exists-guarded for the same reason as the two above: a manifest slip
   must degrade to "feature absent", never to a fatal on every request. Both
   register NOTHING unless their wp-config constants are defined. */
if ( ! function_exists('ff_checkout_policy_configured') && file_exists( get_stylesheet_directory() . '/ff-amz-checkout-policy.php' ) ) { require get_stylesheet_directory() . '/ff-amz-checkout-policy.php'; }
if ( ! function_exists('ff_verify_configured') && file_exists( get_stylesheet_directory() . '/ff-amz-verify.php' ) ) { require get_stylesheet_directory() . '/ff-amz-verify.php'; }

/* pod-006: per-country payment availability (strategy 4 market posture).
   Loaded AFTER ff-amz-prepaid.php because it reuses ff_prepaid_gateway_class()
   for rail classification rather than restating the token table. */
if ( ! function_exists('ff_country_policy_configured') && file_exists( get_stylesheet_directory() . '/ff-amz-country-policy.php' ) ) { require get_stylesheet_directory() . '/ff-amz-country-policy.php'; }

/* s0r-b: region / language / currency display bootstrap (exsel_region_contract
   schema 1.0). DISPLAY ONLY -- it never adds, removes or reorders a payment
   rail, and it is loaded AFTER the country policy above precisely so that the
   ordering makes the dependency direction obvious: payment availability is
   settled before anything cosmetic reasons about a region. Kill switch is
   define( 'FF_REGION_DISABLED', true ); file_exists-guarded like every module
   added after the original capture, so a manifest slip degrades to "no banner,
   GBP baseline" rather than fataling the storefront. */
/* fx-001 (founder 2026-08-21 "region switch must change product prices"):
   display conversion is now CONTRACTED ON. The define must precede the region
   require (the region file's !defined guard would otherwise pin it false). The
   authoritative rate/rounding/staleness/charge contract lives in
   ff-amz-fx.php and config/exsel_region_contract.json currency_policy. */
if ( ! defined( 'FF_REGION_CONVERSION_ENABLED' ) ) { define( 'FF_REGION_CONVERSION_ENABLED', true ); }
if ( ! function_exists('ff_region_resolve') && file_exists( get_stylesheet_directory() . '/ff-amz-region.php' ) ) { require get_stylesheet_directory() . '/ff-amz-region.php'; }

/* fx-002: the conversion implementation itself (ECB daily reference rates,
   72h fail-closed staleness, catalog-display-only, GBP charge unchanged).
   Loaded straight after the region file whose gate it satisfies; a manifest
   slip degrades to "GBP + fallback line", exactly the pre-conversion state. */
if ( ! function_exists('ff_fx_display_state') && file_exists( get_stylesheet_directory() . '/ff-amz-fx.php' ) ) { require get_stylesheet_directory() . '/ff-amz-fx.php'; }

/* S3E: localized WooCommerce transactional email templates (design-token
   layer + base layout + 11 WC_Email_* template overrides under
   /emails/). file_exists-guarded like every module added after the original
   deploy manifest -- a manifest slip here degrades to WooCommerce's stock
   email templates (still functional, just unbranded), never a fatal on
   checkout or any storefront request. See roadmap/phase2/amazon_own/emails/
   ff-amz-emails.php for the template-locate wiring and
   reports/qa/s3e-email/ for the fixture-backed rendering evidence. */
if ( ! function_exists('ff_amz_email_tokens') && file_exists( get_stylesheet_directory() . '/emails/ff-amz-emails.php' ) ) { require get_stylesheet_directory() . '/emails/ff-amz-emails.php'; }

/* s3p: payment presentation + locale layer. Loaded LAST of the payment modules,
   which is load-bearing twice over: it reuses ff_prepaid_gateway_class() and
   ff_country_policy_country_for_class() rather than restating either, and its
   availability filters sit at priority 100/101/102 so they run after country
   policy (5), ranking randomisation (20) and POD ordering (99) and cannot be
   undone downstream. Additive and removal-only -- it decorates gateways some
   other layer already exposed, hides POD on an unsupported collection currency
   or a missing destination country, and can never enable a rail. Region context
   reaches wording only, never availability. Copy kill switch is
   define( 'FF_PAYMENT_PRESENTATION_COPY', false ); file_exists-guarded so a
   manifest slip degrades to "pinned files' own copy and gating", not a fatal. */
if ( ! function_exists('ff_payment_presentation_copy') && file_exists( get_stylesheet_directory() . '/ff-amz-payment-presentation.php' ) ) { require get_stylesheet_directory() . '/ff-amz-payment-presentation.php'; }
