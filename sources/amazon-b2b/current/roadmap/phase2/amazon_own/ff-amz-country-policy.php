<?php
/**
 * ff-amz-country-policy.php -- per-country payment method availability
 * Task card: pod-006 (strategy 4 market posture, made executable)
 *
 * WHY THIS FILE EXISTS AT ALL
 *   WooCommerce core does NOT restrict payment gateways by country.
 *   WC_Payment_Gateway::is_available() checks the enabled flag and the
 *   min/max order amount; there is no $countries property, and shipping
 *   zones govern SHIPPING methods only. The supported mechanism is the
 *   `woocommerce_available_payment_gateways` filter, which is what this file
 *   uses -- the same hook ff-amz-pod.php already orders gateways with.
 *
 *   (Classic checkout only. WooCommerce documents that this filter is just
 *   "partially supported" under Cart/Checkout BLOCKS -- unsetting a gateway
 *   may not take effect there. theme2exsel runs the classic shortcode
 *   checkout, verified in ff-amz-woo-page-shell.php, so the filter is
 *   authoritative here. If this store ever migrates to blocks, this file
 *   must be re-implemented against the Store API or the rules become
 *   decorative -- which is far worse than absent, because they would still
 *   LOOK enforced in the admin screen.)
 *
 * THE TWO-TIER MODEL (the important design decision)
 *   Methods split into two tiers with OPPOSITE defaults:
 *
 *     BASELINE  (card, wallet) -- allowed everywhere unless explicitly denied.
 *     CONDITIONAL (pod, bank/A2A, bnpl, other) -- DENIED everywhere unless the
 *                 country is explicitly listed.
 *
 *   The asymmetry is deliberate and load-bearing. Deny-by-default on every
 *   tier would mean one unconfigured country leaves a customer with no payment
 *   method at all -- a broken checkout, silently, in production. Allow-by-
 *   default on every tier would let POD leak into a country with no carrier
 *   lane, no cash handling and no 3PL, which is the expensive failure. So the
 *   tier that can only cost a conversion fails open, and the tier that can cost
 *   real money fails closed.
 *
 * POD IS NEVER WIDENED HERE
 *   The engine is authoritative for POD. This layer can only ever REMOVE it.
 *   `ff_country_policy_allows()` returning true is a NECESSARY condition, never
 *   a sufficient one -- ff-amz-pod.php still calls the engine, and a HIDE from
 *   the engine stands regardless of what any country rule or admin setting
 *   says. Two independent gates, both must pass.
 *
 * WHICH COUNTRY (subtle, and easy to get wrong)
 *   POD is keyed on the SHIPPING country: cash is collected at the door, so the
 *   delivery address is what determines whether a lane, a carrier and a cash
 *   process exist. Everything else is keyed on the BILLING country, because a
 *   local bank rail (iDEAL, BLIK, EPS) is a property of the customer's own
 *   bank, not of where the parcel goes. Using one country for both would
 *   either offer BLIK to a German buyer shipping to Poland, or refuse POD to a
 *   Romanian buyer with a foreign billing address.
 *
 * House rules (verify_amazon_own_build.py): ABSPATH guard, no get_header()/
 * get_footer()/get_sidebar(), every definition guarded, rollback = remove the
 * single require in functions.php (all rules lapse, engine gating stands).
 *
 * CONFIGURATION -- constants outrank the admin screen (F11 config discipline):
 *   define( 'FF_COUNTRY_POLICY_ENABLED', true );
 *   define( 'FF_COUNTRY_POD_LOCK', 'RO,BG' );  // optional: pins POD countries,
 *                                              // admin screen becomes read-only
 * Money-critical POD geography can be pinned in wp-config so a compromised or
 * mistaken admin session cannot widen it; the merchandising decisions (which
 * local rail shows in which market) stay editable in the admin, where they
 * belong.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

if ( ! function_exists( 'ff_country_policy_configured' ) ) {
	function ff_country_policy_configured() {
		return defined( 'FF_COUNTRY_POLICY_ENABLED' ) && FF_COUNTRY_POLICY_ENABLED
			&& function_exists( 'WC' );
	}
}

/* ------------------------------------------------------------------ *
 *  1. Tiers and defaults (strategy 4 market posture)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_country_policy_baseline_classes' ) ) {
	/**
	 * Rail classes that are allowed everywhere unless explicitly denied.
	 * Cards and wallets work in every launch-corridor market; restricting
	 * them is the exception, not the rule.
	 */
	function ff_country_policy_baseline_classes() {
		return array( 'card', 'wallet' );
	}
}

if ( ! function_exists( 'ff_country_policy_defaults' ) ) {
	/**
	 * Ships the strategy's own market posture as the default, so the feature
	 * is correct on activation rather than correct only once someone fills in
	 * a settings screen.
	 *
	 * `allow` is a per-class map of ISO-3166-1 alpha-2 country codes.
	 * An EMPTY list for a conditional class means "nowhere" -- which is the
	 * right launch state for bnpl (P3) and for any rail not yet earned.
	 */
	function ff_country_policy_defaults() {
		return array(
			// POD lanes (strategy 4). RO is the wedge-market pilot.
			'pod'    => array( 'RO', 'BG', 'PL', 'HU', 'CZ', 'SK', 'GR' ),
			/* Local A2A / bank rails, added per market AS EARNED (strategy 4).
			 * LIVE-PROBED against the connected Stripe account 2026-08-01
			 * (POST /v1/payment_intents per currency, which is the FACT --
			 * the dashboard's enabled list is only a preference):
			 *   EUR -> bancontact (BE), eps (AT), mb_way (PT), satispay (IT)
			 *   PLN -> blik (PL)
			 *   RON -> card + link only, no local rail in the pilot market
			 * NL is retained as strategy intent even though iDEAL is NOT yet
			 * enabled on the account: listing a country whose rail is absent
			 * is harmless (WooCommerce only renders gateways that exist),
			 * whereas OMITTING it would silently hide the method on the day
			 * it is switched on. Re-probe with POST /prepaid/methods. */
			'bank'   => array( 'NL', 'BE', 'PL', 'AT', 'PT', 'IT' ),
			// BNPL is P3 and never preselected; empty until a live cell opens.
			'bnpl'   => array(),
			// Unclassified rails stay off until someone decides where they run.
			'other'  => array(),
			// Baseline tier: an explicit DENY list, empty by default.
			'deny'   => array( 'card' => array(), 'wallet' => array() ),
		);
	}
}

if ( ! function_exists( 'ff_country_policy_get' ) ) {
	/**
	 * Merged policy: defaults <- saved options <- wp-config lock.
	 * The lock is applied LAST so a constant can never be overridden by a
	 * database row.
	 */
	function ff_country_policy_get() {
		$policy = ff_country_policy_defaults();
		$saved  = get_option( 'ff_country_policy', array() );
		if ( is_array( $saved ) ) {
			foreach ( array( 'pod', 'bank', 'bnpl', 'other' ) as $class ) {
				if ( isset( $saved[ $class ] ) && is_array( $saved[ $class ] ) ) {
					$policy[ $class ] = ff_country_policy_clean( $saved[ $class ] );
				}
			}
			if ( isset( $saved['deny'] ) && is_array( $saved['deny'] ) ) {
				foreach ( ff_country_policy_baseline_classes() as $class ) {
					if ( isset( $saved['deny'][ $class ] ) ) {
						$policy['deny'][ $class ] = ff_country_policy_clean( $saved['deny'][ $class ] );
					}
				}
			}
		}
		if ( defined( 'FF_COUNTRY_POD_LOCK' ) ) {
			$policy['pod']      = ff_country_policy_clean( FF_COUNTRY_POD_LOCK );
			$policy['pod_lock'] = true;
		}
		return $policy;
	}
}

if ( ! function_exists( 'ff_country_policy_clean' ) ) {
	/**
	 * Normalises a country list from a CSV string or array to uppercase
	 * alpha-2 codes. Anything that is not two letters is DROPPED, not
	 * repaired: a malformed code that silently becomes a real country is how a
	 * typo turns into a live POD lane.
	 */
	function ff_country_policy_clean( $value ) {
		if ( is_string( $value ) ) { $value = explode( ',', $value ); }
		if ( ! is_array( $value ) ) { return array(); }
		$out = array();
		foreach ( $value as $code ) {
			$code = strtoupper( trim( (string) $code ) );
			if ( 1 === preg_match( '/^[A-Z]{2}$/', $code ) ) { $out[ $code ] = true; }
		}
		return array_keys( $out );
	}
}

/* ------------------------------------------------------------------ *
 *  2. The decision
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_country_policy_class_for' ) ) {
	/**
	 * Rail class for a gateway id. Reuses ff_prepaid_gateway_class() rather
	 * than restating the token table -- two copies of a classifier drift, and
	 * a drifted classifier silently reclassifies a whole rail.
	 */
	function ff_country_policy_class_for( $gateway_id ) {
		$id = strtolower( trim( (string) $gateway_id ) );
		if ( 'exsel_pod' === $id ) { return 'pod'; }
		if ( false !== strpos( $id, 'klarna' ) || false !== strpos( $id, 'afterpay' )
			|| false !== strpos( $id, 'clearpay' ) || false !== strpos( $id, 'affirm' ) ) {
			return 'bnpl';
		}
		if ( function_exists( 'ff_prepaid_gateway_class' ) ) {
			return (string) ff_prepaid_gateway_class( $id );
		}
		return 'other';
	}
}

if ( ! function_exists( 'ff_country_policy_allows' ) ) {
	/**
	 * @param string $gateway_id
	 * @param string $country  ISO alpha-2, already selected for this class
	 * @param array  $policy   optional, for testing
	 * @return bool
	 *
	 * An EMPTY country is treated as unknown. Baseline classes still pass
	 * (the customer has not typed an address yet and must still see cards);
	 * conditional classes do not. That is the same asymmetry as above, applied
	 * to the pre-address render of the checkout page.
	 */
	function ff_country_policy_allows( $gateway_id, $country, $policy = null ) {
		$policy  = ( null === $policy ) ? ff_country_policy_get() : $policy;
		$class   = ff_country_policy_class_for( $gateway_id );
		$country = strtoupper( trim( (string) $country ) );

		if ( in_array( $class, ff_country_policy_baseline_classes(), true ) ) {
			$deny = isset( $policy['deny'][ $class ] ) ? (array) $policy['deny'][ $class ] : array();
			return ! in_array( $country, $deny, true );
		}
		if ( '' === $country ) { return false; }
		$allow = isset( $policy[ $class ] ) ? (array) $policy[ $class ] : array();
		return in_array( $country, $allow, true );
	}
}

if ( ! function_exists( 'ff_country_policy_country_for_class' ) ) {
	/**
	 * SHIPPING country for POD (cash is collected at the door); BILLING for
	 * everything else (a local bank rail belongs to the customer's bank).
	 * Each falls back to the other rather than to nothing -- a virtual order
	 * has no shipping address, and refusing POD on a missing shipping country
	 * when a billing country is present would be wrong for the wrong reason.
	 */
	function ff_country_policy_country_for_class( $class ) {
		if ( ! function_exists( 'WC' ) || ! WC()->customer ) { return ''; }
		$ship = (string) WC()->customer->get_shipping_country();
		$bill = (string) WC()->customer->get_billing_country();
		if ( 'pod' === $class ) { return '' !== $ship ? $ship : $bill; }
		return '' !== $bill ? $bill : $ship;
	}
}

/* ------------------------------------------------------------------ *
 *  3. Enforcement
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_country_policy_filter_gateways' ) ) {
	/**
	 * Priority 5: runs BEFORE ff_checkout_randomize_ranking (20) and
	 * ff_pod_gateway_ordering (99). Removing a gateway before those run means
	 * neither the randomizer nor the POD orderer ever has to reason about a
	 * gateway that should not be on the page.
	 *
	 * FAILS CLOSED. If every rule together leaves zero methods, rejected rails
	 * must stay rejected; restoring them would bypass the country policy.
	 */
	function ff_country_policy_filter_gateways( $gateways ) {
		if ( ! ff_country_policy_configured() || ! is_array( $gateways ) || ! $gateways ) {
			return $gateways;
		}
		if ( is_admin() && ! defined( 'DOING_AJAX' ) ) { return $gateways; }

		$policy = ff_country_policy_get();
		$kept   = array();
		foreach ( $gateways as $id => $gw ) {
			$class   = ff_country_policy_class_for( $id );
			$country = ff_country_policy_country_for_class( $class );
			if ( ff_country_policy_allows( $id, $country, $policy ) ) {
				$kept[ $id ] = $gw;
			}
		}
		if ( ! $kept ) {
			if ( function_exists( 'wc_get_logger' ) ) {
				wc_get_logger()->warning(
					'ff-country-policy: rules left zero payment methods; '
					. 'failing closed. Check the country policy settings.',
					array( 'source' => 'ff-country-policy' ) );
			}
			if ( function_exists( 'wc_add_notice' ) ) {
				wc_add_notice(
					__( 'No payment method is currently available for your country. Please contact support.', 'ff-pod' ),
					'error'
				);
			}
			return array();
		}
		return $kept;
	}
}
if ( ff_country_policy_configured() ) {
	add_filter( 'woocommerce_available_payment_gateways', 'ff_country_policy_filter_gateways', 5 );
}

/* ------------------------------------------------------------------ *
 *  4. Admin screen (WooCommerce > Settings > Payments > Country policy)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_country_policy_add_section' ) ) {
	function ff_country_policy_add_section( $sections ) {
		$sections['ff_country_policy'] = __( 'Country policy', 'ff-pod' );
		return $sections;
	}
}

if ( ! function_exists( 'ff_country_policy_settings' ) ) {
	/**
	 * Every field is a country-multiselect backed by WooCommerce's own country
	 * list, so a code that does not exist cannot be entered in the first place.
	 */
	function ff_country_policy_settings( $settings, $current_section ) {
		if ( 'ff_country_policy' !== $current_section ) { return $settings; }
		$policy = ff_country_policy_get();
		$locked = ! empty( $policy['pod_lock'] );

		$pod_desc = __( 'Countries where Pay on Delivery may appear. This is a ceiling, not a switch: the risk engine still decides every individual checkout, and it can always say no.', 'ff-pod' );
		if ( $locked ) {
			$pod_desc .= ' <strong>' . esc_html__( 'Locked by FF_COUNTRY_POD_LOCK in wp-config.php. Edit that constant to change it.', 'ff-pod' ) . '</strong>';
		}

		$out = array(
			array(
				'title' => __( 'Payment availability by country', 'ff-pod' ),
				'type'  => 'title',
				'desc'  => __( 'Cards and wallets are available everywhere unless you deny them below. Pay on Delivery, local bank rails and BNPL are hidden everywhere <em>except</em> the countries you list — so a market you have not configured never gets them by accident.', 'ff-pod' ),
				'id'    => 'ff_country_policy_title',
			),
			array(
				'title'    => __( 'Pay on Delivery countries', 'ff-pod' ),
				'desc'     => $pod_desc,
				'id'       => 'ff_country_policy_pod',
				'type'     => 'multi_select_countries',
				'default'  => $policy['pod'],
				'custom_attributes' => $locked ? array( 'disabled' => 'disabled' ) : array(),
			),
			array(
				'title'   => __( 'Local bank / A2A countries', 'ff-pod' ),
				'desc'    => __( 'iDEAL, Bancontact, BLIK/P24, EPS, Multibanco and similar. Add a market once the method is actually enabled with your PSP.', 'ff-pod' ),
				'id'      => 'ff_country_policy_bank',
				'type'    => 'multi_select_countries',
				'default' => $policy['bank'],
			),
			array(
				'title'   => __( 'Buy Now Pay Later countries', 'ff-pod' ),
				'desc'    => __( 'Leave empty until a provider is contracted and live in that market.', 'ff-pod' ),
				'id'      => 'ff_country_policy_bnpl',
				'type'    => 'multi_select_countries',
				'default' => $policy['bnpl'],
			),
			array(
				'title'   => __( 'Deny cards in', 'ff-pod' ),
				'desc'    => __( 'Exception list. Normally empty.', 'ff-pod' ),
				'id'      => 'ff_country_policy_deny_card',
				'type'    => 'multi_select_countries',
				'default' => $policy['deny']['card'],
			),
			array(
				'title'   => __( 'Deny wallets in', 'ff-pod' ),
				'desc'    => __( 'Exception list. Normally empty.', 'ff-pod' ),
				'id'      => 'ff_country_policy_deny_wallet',
				'type'    => 'multi_select_countries',
				'default' => $policy['deny']['wallet'],
			),
			array( 'type' => 'sectionend', 'id' => 'ff_country_policy_title' ),
		);
		return $out;
	}
}

if ( ! function_exists( 'ff_country_policy_save' ) ) {
	/**
	 * Writes the whole policy as ONE option so a partial save cannot leave a
	 * half-applied geography. The POD list is ignored entirely when locked --
	 * a disabled input is a UI affordance, not a security control, and a
	 * hand-crafted POST must not be able to widen POD geography.
	 */
	function ff_country_policy_save() {
		if ( ! isset( $_POST['_wpnonce'] ) && ! isset( $_POST['save'] ) ) { return; }
		if ( ! current_user_can( 'manage_woocommerce' ) ) { return; }
		$section = isset( $_GET['section'] ) ? sanitize_text_field( wp_unslash( $_GET['section'] ) ) : '';
		if ( 'ff_country_policy' !== $section ) { return; }

		$existing = ff_country_policy_get();
		$read = static function ( $key ) {
			if ( ! isset( $_POST[ $key ] ) ) { return array(); }
			$raw = wp_unslash( $_POST[ $key ] );
			return ff_country_policy_clean( is_array( $raw ) ? $raw : (string) $raw );
		};

		$policy = array(
			'bank'  => $read( 'ff_country_policy_bank' ),
			'bnpl'  => $read( 'ff_country_policy_bnpl' ),
			'other' => isset( $existing['other'] ) ? $existing['other'] : array(),
			'deny'  => array(
				'card'   => $read( 'ff_country_policy_deny_card' ),
				'wallet' => $read( 'ff_country_policy_deny_wallet' ),
			),
		);
		$policy['pod'] = defined( 'FF_COUNTRY_POD_LOCK' )
			? ff_country_policy_clean( FF_COUNTRY_POD_LOCK )
			: $read( 'ff_country_policy_pod' );

		update_option( 'ff_country_policy', $policy );
	}
}

if ( ff_country_policy_configured() ) {
	add_filter( 'woocommerce_get_sections_checkout', 'ff_country_policy_add_section' );
	add_filter( 'woocommerce_get_settings_checkout', 'ff_country_policy_settings', 10, 2 );
	add_action( 'woocommerce_settings_save_checkout', 'ff_country_policy_save' );
}
