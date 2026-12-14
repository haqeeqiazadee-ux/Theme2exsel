<?php
/**
 * Fairfields default-deny boundary for legacy theme/plugin marketing emitters.
 *
 * WHAT THIS FILE ACTUALLY DOES (WP-R Finding F correction)
 * -------------------------------------------------------
 * It removes two legacy server-side emitters from EVERY request, unconditionally.
 * It is NOT consent-aware and deliberately must not be: both emitters change the
 * server-rendered HTML or set cookies, and those responses enter a SHARED public
 * page cache. Any server-side branch on a consent cookie would make the cached
 * document vary by a value the cache key does not contain, so a consented
 * visitor's warm entry could be served to an anonymous one. Unconditional
 * removal is therefore the stronger guarantee, not a weaker one.
 *
 * An earlier revision of this file carried `ff_amz_has_consent()`, a fail-closed
 * parser for an `ffo_consent=analytics,personalisation,marketing` cookie. It had
 * zero callers repo-wide and, per the paragraph above, no correct server-side
 * caller could exist. It has been REMOVED rather than left in place, because
 * dead compliance code advertises a control that is not running. When an
 * approved CMP arrives, consented marketing must hydrate CLIENT-SIDE from that
 * cookie so the cached HTML stays byte-invariant; the parser belongs in that
 * client bundle, not here.
 *
 * The script-handle half of the same boundary lives in ff-amz-assets.php
 * (`ff_amz_dequeue_marketing_assets`), which deregisters the pixel plugin's
 * enqueued bundles. `remove_action` alone cannot reach those; see the comment
 * block there. The two mechanisms are deliberately the same scope -- every
 * public response -- so neither can leave the other half of the payload behind.
 *
 * @package electro-child
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_amz_enforce_default_deny_consent' ) ) {
	/**
	 * Remove known legacy nonessential emitters from every response.
	 *
	 * Runs after plugins and both parent/child themes have registered callbacks.
	 * Essential cart, account, search, checkout and enquiry behavior is untouched.
	 *
	 * `fca_pc_maybe_add_pixel` is the facebook-conversion-pixel entry point: it
	 * prints the inline `fbq('init')` base snippet AND enqueues the plugin's two
	 * client bundles. Removing it kills the inline snippet with certainty; the
	 * bundles are additionally deregistered in ff-amz-assets.php because they are
	 * also registered on `init` and localised from eleven integration files.
	 */
	function ff_amz_enforce_default_deny_consent() {
		remove_action( 'wp_head', 'fca_pc_maybe_add_pixel', 1 );
		remove_action( 'template_redirect', 'electro_wc_track_product_view', 10 );
	}
}
add_action( 'wp_loaded', 'ff_amz_enforce_default_deny_consent', 999 );
