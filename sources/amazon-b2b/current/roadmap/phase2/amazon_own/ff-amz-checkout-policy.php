<?php
/**
 * ff-amz-checkout-policy.php -- theme2exsel checkout policy layer
 * Task card: pod-005 (strategy 4 checkout rules)
 *
 * Implements the three strategy-4 checkout rules that had no implementation:
 *
 *   1. DENOMINATION-FRIENDLY CASH TOTALS. A POD total the courier cannot make
 *      change for converts a delivery into a refusal, which costs c_forward +
 *      c_return. Applies to the POD lane ONLY -- rounding a prepaid card total
 *      would be a price change for no benefit.
 *
 *   2. NEVER SURCHARGE REGULATED CARDS. The POD fee is a genuine incremental
 *      cost on a specific lane, disclosed and counsel-passed; a card/wallet/A2A
 *      surcharge is a different thing and is forbidden in-corridor. This file
 *      enforces that the fee can only ever attach to the POD gateway, so a
 *      future config edit cannot quietly turn it into a card surcharge.
 *
 *   3. METHOD-RANKING RANDOMIZATION SLICE. A small share of sessions get a
 *      randomized gateway order, which is what identifies presentation effects.
 *      It uses its OWN assignment key so it cannot contaminate the POD ITT
 *      contrast running alongside it.
 *
 * House rules (verify_amazon_own_build.py): ABSPATH guard, no get_header()/
 * get_footer()/get_sidebar(), every definition guarded, rollback = remove the
 * single require in functions.php.
 *
 * Configuration comes ONLY from wp-config.php constants (F11 config
 * discipline). With none defined this file registers NOTHING:
 *   define( 'FF_CHECKOUT_POLICY_ENABLED', true );
 *   define( 'FF_CHECKOUT_DENOM_STEP_MINOR', 500 );   // RON 5.00
 *   define( 'FF_CHECKOUT_RANK_SHARE', 5 );           // percent, 0 disables
 *   define( 'FF_CHECKOUT_RANK_SALT', '<secret>' );   // required for ranking
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* ------------------------------------------------------------------ *
 *  0. Master switch
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_checkout_policy_configured' ) ) {
	/**
	 * Gates EVERY hook registration below. Deploying this file with no
	 * constants set must be a no-op, so the file can ship ahead of the
	 * decision to enable it (same posture as ff-amz-pod.php).
	 */
	function ff_checkout_policy_configured() {
		return defined( 'FF_CHECKOUT_POLICY_ENABLED' ) && FF_CHECKOUT_POLICY_ENABLED
			&& function_exists( 'WC' );
	}
}

/* ------------------------------------------------------------------ *
 *  1. Denomination-friendly cash totals (POD lane only)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_checkout_denom_step_minor' ) ) {
	function ff_checkout_denom_step_minor() {
		if ( ! defined( 'FF_CHECKOUT_DENOM_STEP_MINOR' ) ) { return 0; }
		$step = (int) FF_CHECKOUT_DENOM_STEP_MINOR;
		return $step > 0 ? $step : 0;
	}
}

if ( ! function_exists( 'ff_checkout_denom_adjustment_minor' ) ) {
	/**
	 * Returns the minor-unit adjustment that lands $total_minor on the next
	 * denomination step. ALWAYS ROUNDS DOWN, never up.
	 *
	 * Rounding up would charge the customer more than the displayed cart for
	 * the convenience of the courier, which is a price increase at the door --
	 * exactly the surprise POD exists to avoid. Rounding down is a small,
	 * bounded discount (< one step) and is booked as such.
	 *
	 * @return int  <= 0. Zero when already on a step or when disabled.
	 */
	function ff_checkout_denom_adjustment_minor( $total_minor, $step_minor = null ) {
		$step  = ( null === $step_minor ) ? ff_checkout_denom_step_minor() : (int) $step_minor;
		$total = (int) $total_minor;
		if ( $step <= 0 || $total <= 0 ) { return 0; }
		$remainder = $total % $step;
		if ( 0 === $remainder ) { return 0; }
		// Never round a small order away to nothing.
		if ( $total - $remainder <= 0 ) { return 0; }
		return -$remainder;
	}
}

if ( ! function_exists( 'ff_checkout_apply_denomination' ) ) {
	/**
	 * Applies the rounding as a negative fee on the POD lane only.
	 *
	 * Gateway check is deliberate: the same cart paid by card keeps its exact
	 * total, because the change-making problem does not exist there.
	 */
	function ff_checkout_apply_denomination( $cart ) {
		if ( ! ff_checkout_policy_configured() ) { return; }
		if ( is_admin() && ! defined( 'DOING_AJAX' ) ) { return; }
		if ( ! function_exists( 'WC' ) || ! WC()->session ) { return; }
		if ( 'exsel_pod' !== WC()->session->get( 'chosen_payment_method' ) ) { return; }

		$step = ff_checkout_denom_step_minor();
		if ( $step <= 0 ) { return; }

		$total_minor = (int) round( ( (float) $cart->get_subtotal()
			+ (float) $cart->get_subtotal_tax()
			+ (float) $cart->get_shipping_total()
			+ (float) $cart->get_shipping_tax() ) * 100 );
		$adj = ff_checkout_denom_adjustment_minor( $total_minor, $step );
		if ( 0 === $adj ) { return; }

		$cart->add_fee(
			__( 'Cash rounding (pay on delivery)', 'ff-pod' ),
			$adj / 100,
			false   // not taxable: a rounding concession, not a discounted good
		);
	}
}
if ( ff_checkout_policy_configured() ) {
	add_action( 'woocommerce_cart_calculate_fees', 'ff_checkout_apply_denomination', 20 );
}

/* ------------------------------------------------------------------ *
 *  2. No surcharge on regulated cards
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_checkout_surcharge_forbidden' ) ) {
	/**
	 * Method classes that may NEVER carry a surcharge. Hard-coded rather than
	 * config-driven on purpose: this is a legal boundary in the launch
	 * corridor, not a tuning parameter, and a config key invites relaxing it.
	 */
	function ff_checkout_surcharge_forbidden() {
		return array( 'card', 'wallet', 'a2a', 'bank', 'bnpl' );
	}
}

if ( ! function_exists( 'ff_checkout_strip_illegal_surcharges' ) ) {
	/**
	 * Removes any positive fee whose name marks it a payment surcharge when the
	 * chosen method is a regulated class.
	 *
	 * Runs LATE (priority 99) so it sees fees added by every other extension,
	 * including ones installed later. This is a backstop, not the primary
	 * control: nothing in this theme adds such a fee. It exists because the
	 * failure is silent, corridor-illegal, and would otherwise be discovered
	 * by a regulator rather than by us.
	 */
	function ff_checkout_strip_illegal_surcharges( $cart ) {
		if ( ! ff_checkout_policy_configured() ) { return; }
		if ( ! function_exists( 'WC' ) || ! WC()->session ) { return; }
		$method = (string) WC()->session->get( 'chosen_payment_method' );
		if ( '' === $method || 'exsel_pod' === $method ) { return; }

		$class = 'card';
		if ( function_exists( 'ff_prepaid_method_class' ) ) {
			$class = (string) ff_prepaid_method_class( $method );
		}
		if ( ! in_array( $class, ff_checkout_surcharge_forbidden(), true ) ) { return; }

		$fees = $cart->get_fees();
		$kept = array();
		$removed = false;
		foreach ( $fees as $key => $fee ) {
			$name = isset( $fee->name ) ? strtolower( (string) $fee->name ) : '';
			$amt  = isset( $fee->amount ) ? (float) $fee->amount : 0.0;
			$is_surcharge = ( $amt > 0 ) && (
				false !== strpos( $name, 'surcharge' )
				|| false !== strpos( $name, 'payment fee' )
				|| false !== strpos( $name, 'card fee' )
			);
			if ( $is_surcharge ) {
				$removed = true;
				continue;
			}
			$kept[ $key ] = $fee;
		}
		if ( $removed ) {
			$cart->fees_api()->set_fees( $kept );
		}
	}
}
if ( ff_checkout_policy_configured() ) {
	add_action( 'woocommerce_cart_calculate_fees', 'ff_checkout_strip_illegal_surcharges', 99 );
}

/* ------------------------------------------------------------------ *
 *  3. Method-ranking randomization slice
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_checkout_rank_assignment' ) ) {
	/**
	 * Deterministic, secret-seeded assignment to the ranking-randomization
	 * slice.
	 *
	 * Uses its OWN salt, distinct from the POD experiment's assignment secret.
	 * Sharing one salt would correlate this slice with the POD band assignment
	 * and confound the ITT contrast the POD experiment is measuring -- two
	 * randomizations on one seed are one randomization wearing two names.
	 *
	 * @return array{in_slice:bool, order_seed:int, key:string}
	 */
	function ff_checkout_rank_assignment( $identity ) {
		$share = defined( 'FF_CHECKOUT_RANK_SHARE' ) ? (int) FF_CHECKOUT_RANK_SHARE : 0;
		$salt  = defined( 'FF_CHECKOUT_RANK_SALT' ) ? (string) FF_CHECKOUT_RANK_SALT : '';
		$out   = array( 'in_slice' => false, 'order_seed' => 0, 'key' => '' );
		// No salt => no randomization. An unsalted hash is predictable, and a
		// predictable assignment is a targetable one (F10).
		if ( $share <= 0 || '' === $salt || '' === (string) $identity ) { return $out; }

		$digest = hash_hmac( 'sha256', (string) $identity, $salt );
		$bucket = (int) hexdec( substr( $digest, 0, 8 ) ) % 100;
		$out['key']        = substr( $digest, 0, 16 );
		$out['in_slice']   = ( $bucket < min( $share, 100 ) );
		$out['order_seed'] = (int) hexdec( substr( $digest, 8, 8 ) );
		return $out;
	}
}

if ( ! function_exists( 'ff_checkout_randomize_ranking' ) ) {
	/**
	 * Reorders the gateway list for sessions in the slice.
	 *
	 * POD STAYS LAST regardless (strategy 4: "POD last"). The slice randomizes
	 * the PREPAID ranking only -- promoting POD up the list would change the
	 * treatment the POD experiment is measuring, turning a presentation study
	 * into an uncontrolled second intervention.
	 */
	function ff_checkout_randomize_ranking( $gateways ) {
		if ( ! ff_checkout_policy_configured() || ! is_array( $gateways ) ) { return $gateways; }
		if ( count( $gateways ) < 3 ) { return $gateways; }

		$identity = '';
		if ( function_exists( 'WC' ) && WC()->session ) {
			$identity = (string) WC()->session->get_customer_id();
		}
		$a = ff_checkout_rank_assignment( $identity );
		if ( empty( $a['in_slice'] ) ) { return $gateways; }

		$pod = array();
		$rest = array();
		foreach ( $gateways as $id => $gw ) {
			if ( 'exsel_pod' === $id ) { $pod[ $id ] = $gw; } else { $rest[ $id ] = $gw; }
		}
		$keys = array_keys( $rest );
		// Deterministic Fisher-Yates from the assignment seed: the same session
		// must see the same order on every render, or the "experiment" is just
		// a flickering checkout.
		$seed = (int) $a['order_seed'];
		for ( $i = count( $keys ) - 1; $i > 0; $i-- ) {
			$seed = ( $seed * 1103515245 + 12345 ) & 0x7FFFFFFF;
			$j = $seed % ( $i + 1 );
			$tmp = $keys[ $i ]; $keys[ $i ] = $keys[ $j ]; $keys[ $j ] = $tmp;
		}
		$ordered = array();
		foreach ( $keys as $k ) { $ordered[ $k ] = $rest[ $k ]; }
		foreach ( $pod as $k => $gw ) { $ordered[ $k ] = $gw; }   // POD last, always

		if ( function_exists( 'WC' ) && WC()->session ) {
			// Stamped so the analysis layer can EXCLUDE this slice from the POD
			// ITT denominator rather than silently pooling two experiments.
			WC()->session->set( 'ff_rank_assignment_key', $a['key'] );
		}
		return $ordered;
	}
}
if ( ff_checkout_policy_configured() ) {
	add_filter( 'woocommerce_available_payment_gateways', 'ff_checkout_randomize_ranking', 20 );
}
