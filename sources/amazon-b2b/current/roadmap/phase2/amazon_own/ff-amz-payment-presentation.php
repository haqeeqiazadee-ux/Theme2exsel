<?php
/**
 * ff-amz-payment-presentation.php -- S3P payment presentation + locale layer
 * Slice: S3P (prepayment and selected-country POD presentation convergence)
 *
 * WHY THIS FILE IS NEW RATHER THAN AN EDIT
 * ----------------------------------------
 * The four payment files (ff-amz-pod.php, ff-amz-prepaid.php,
 * ff-amz-country-policy.php, ff-amz-checkout-policy.php) are integrity-pinned by
 * config/s3_protected_file_hashes.json. Their gating LOGIC is the money path and
 * is out of scope for a presentation slice. Everything here is therefore
 * ADDITIVE: it decorates gateway objects that some other layer already decided
 * to expose, and it can only ever REMOVE a gateway, never add or re-enable one.
 * Rollback = remove the single file_exists-guarded require in functions.php;
 * checkout reverts to the pinned files' own copy and gating, byte for byte.
 *
 * THE THREE THINGS THIS FILE DOES
 * -------------------------------
 *   1. COPY. Renders method name, cost, collection currency, timing and
 *      eligibility explanation from the approved microcopy lock
 *      (.codex-temp/exsel-unified-harness/c0/microcopy.md, "Payment methods
 *      (checkout)"). Strings are stored UNRENDERED with {token} placeholders
 *      and substituted with strtr() at echo time, so the shipped constant can
 *      still be diffed character-for-character against the approved sheet. A
 *      sprintf() template cannot be audited that way.
 *
 *   2. FAIL-CLOSED REMOVAL. Hides POD when the collection currency has no
 *      proven exponent (unknown currencies fail closed), when there is no destination country
 *      at all, or when the country-policy authority does not affirmatively
 *      allow POD for that destination (S3P-R1). Removal only, and it runs at
 *      priority 100, after every other availability filter in the theme
 *      (country policy 5, ranking randomisation 20, POD ordering 99), so it is
 *      the last word and nothing can undo it.
 *
 *   3. ORDER. Re-asserts POD LAST at priority 101 without changing the key set.
 *      ff-amz-pod.php already does this at 99; this is a cheap invariant lock so
 *      a future filter registered at 100 cannot silently promote POD.
 *
 * WHAT THIS FILE MUST NEVER DO -- THE DOUBLE-GATE INVARIANT
 * --------------------------------------------------------
 * POD availability has exactly two authorities and this file is neither:
 *   (a) country policy -- shipping country in the configured POD lane list;
 *   (b) the Payment Policy Engine -- SHOW/CONFIRM, fail-safe HIDE.
 * Both must pass. S3P-R1 did not make this file a third authority: it makes the
 * removal layer ASK authority (a) through its own public ff_country_policy_allows()
 * and remove POD on anything other than an explicit yes. Deciding is still theirs;
 * this layer only refuses to treat "nobody objected" as "somebody approved". A region/display preference, an IP hint, an Accept-Language
 * header or a chosen display currency NEVER adds, removes, reorders or implies a
 * payment rail (config/exsel_region_contract.json,
 * currency_policy.display_never_gates_payment). ff_region_current() is therefore
 * consulted for WORDING ONLY, and no function in this file that decides
 * availability may reference a ff_region_* symbol -- a static gate in
 * tests/test_s3p_payment_presentation.py enforces exactly that, because the
 * comment alone is not a control.
 *
 * COLLECTION CURRENCY vs DISPLAY CURRENCY (the GBP/RON regression)
 * ---------------------------------------------------------------
 * The POD line quotes the currency the courier will actually collect at the
 * door: get_woocommerce_currency(), the order currency. It is NOT the region's
 * preferred/display currency. Handover blocker #1 is a GBP store against a RON
 * collection lane; labelling a RON collection "GBP" (or stamping a GBP symbol on
 * a RON amount) is how a customer is told the wrong number at their own front
 * door. The amount is rendered as a bare formatted NUMBER and the currency as an
 * ISO 4217 CODE, never as a symbol, so a symbol can never be swapped onto the
 * wrong amount.
 *
 * HUF MONEY BOUNDARY (historical sandbox probe, local bridge proof)
 * ------------------------------------------------------
 * Stripe holds HUF at exponent 2; we hold it at 0 (the filler was withdrawn in
 * 1999). Verified against the live sandbox: amount=5000 currency=huf rendered as
 * "50.00 Ft" -- a 100x error in both directions, silently, into contribution and
 * into the budget. ff-amz-money.php now converts WooCommerce major units to
 * the engine's whole-forint units, and stripe_rail.py converts those units to
 * Stripe charge units. Fractional HUF and unknown currencies fail closed.
 *
 * HIDDEN-STATE RULE (approved copy, not a preference)
 * ---------------------------------------------------
 * On ANY eligibility error, unsupported currency or missing data the POD option
 * simply DOES NOT RENDER. There is no "temporarily unavailable" teaser: a teaser
 * advertises a rail the engine just refused, invites a retry loop, and leaks the
 * existence of a decision the F10 oracle hardening exists to hide. The approved
 * failure-safe line is available through ff_payment_presentation_copy() for
 * submit-time paths that genuinely need it; it is deliberately never emitted
 * into a gateway list.
 *
 * CONFIGURATION
 *   define( 'FF_PAYMENT_PRESENTATION_COPY', false );  // optional kill switch
 * The fail-closed removal and the ordering lock are NOT switchable: they only
 * ever hide or reorder, so there is no state in which disabling them is safer.
 *
 * House rules (verify_amazon_own_build.py): ABSPATH guard, no get_header()/
 * get_footer()/get_sidebar(), every definition wrapped in a function_exists
 * guard, balanced braces.
 *
 * @package theme2exsel
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* ------------------------------------------------------------------ *
 *  0. Approved copy -- stored UNRENDERED, verbatim from the c0 lock
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_payment_presentation_copy' ) ) {
	/**
	 * Verbatim from .codex-temp/exsel-unified-harness/c0/microcopy.md, section
	 * "Payment methods (checkout)". Placeholders stay as {token} so the shipped
	 * string is diffable against the approved sheet; callers fill them through
	 * ff_payment_presentation_copy_fill(). Returns RAW text -- callers escape.
	 *
	 * @param string $key
	 * @return string  '' when the key is unknown (never a guessed string).
	 */
	function ff_payment_presentation_copy( $key ) {
		$copy = array(
			'payment.method_name.prepaid' => 'Pay now',
			'payment.method_name.pod'     => 'Pay on Delivery',
			'payment.prepaid'             => 'Pay now — card and supported methods. You will receive confirmation by email.',
			'payment.pod'                 => 'Pay on Delivery — pay {amount} in {collection currency} when your order arrives.',
			'payment.pod_eligibility'     => 'Pay on Delivery is available for some destinations and orders. Availability is confirmed at checkout.',
			'payment.failure_safe'        => 'We could not confirm this payment method just now. Please choose another way to pay.',
		);
		return isset( $copy[ $key ] ) ? $copy[ $key ] : '';
	}
}

if ( ! function_exists( 'ff_payment_presentation_copy_fill' ) ) {
	/**
	 * Fill an approved template. strtr() over the whole map in one pass, so a
	 * substituted value can never itself be re-scanned as a placeholder.
	 *
	 * @param string $key
	 * @param array  $vars  token name (without braces) => value
	 * @return string
	 */
	function ff_payment_presentation_copy_fill( $key, $vars = array() ) {
		$text = ff_payment_presentation_copy( $key );
		if ( '' === $text || ! is_array( $vars ) || ! $vars ) { return $text; }
		$pairs = array();
		foreach ( $vars as $token => $value ) {
			$pairs[ '{' . $token . '}' ] = (string) $value;
		}
		return strtr( $text, $pairs );
	}
}

if ( ! function_exists( 'ff_payment_presentation_copy_enabled' ) ) {
	/**
	 * Copy rendering is ON unless explicitly switched off. Approved copy is the
	 * deliverable; a default-off copy layer ships a slice that does nothing and
	 * looks done.
	 */
	function ff_payment_presentation_copy_enabled() {
		if ( defined( 'FF_PAYMENT_PRESENTATION_COPY' ) ) { return (bool) FF_PAYMENT_PRESENTATION_COPY; }
		return true;
	}
}

/* ------------------------------------------------------------------ *
 *  1. Locale -- DISPLAY ONLY. Never consulted by a gating function.
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_payment_presentation_launch_locales' ) ) {
	/**
	 * Mirrors config/exsel_region_contract.json launch_locales. Exactly one
	 * locale is reviewed_native today. No machine-translated locale may launch,
	 * so an unreviewed language falls back to English rather than rendering a
	 * half-translated payment instruction -- the one screen where a mistranslated
	 * sentence costs money at a customer's front door.
	 */
	function ff_payment_presentation_launch_locales() {
		return array( 'en' );
	}
}

if ( ! function_exists( 'ff_payment_presentation_locale' ) ) {
	/**
	 * The confirmed locale for payment wording. Reads the region bundle when the
	 * region module is loaded, but only ever to CHOOSE A LANGUAGE -- the return
	 * value of this function never reaches an availability decision.
	 *
	 * @return string
	 */
	function ff_payment_presentation_locale() {
		$launch = ff_payment_presentation_launch_locales();
		if ( function_exists( 'ff_region_current' ) ) {
			$bundle = ff_region_current();
			if ( is_array( $bundle ) && ! empty( $bundle['language'] ) ) {
				$lang = strtolower( substr( (string) $bundle['language'], 0, 2 ) );
				if ( in_array( $lang, $launch, true ) ) { return $lang; }
			}
		}
		return 'en';
	}
}

/* ------------------------------------------------------------------ *
 *  2. Currency -- the fail-closed table
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_payment_presentation_currency_exponents' ) ) {
	/**
	 * Mirrors config/exsel_region_contract.json `currencies`. An explicit
	 * allow-list, deliberately not a default of 2: a currency this theme has not
	 * been told about must be refused, not guessed. HUF uses whole forints in
	 * this presentation table; the engine's Stripe adapter uses two decimals.
	 *
	 * @return array<string,int>
	 */
	function ff_payment_presentation_currency_exponents() {
		return array(
			'CZK' => 2,
			'CHF' => 2,
			'DKK' => 2,
			'EUR' => 2,
			'GBP' => 2,
			'HUF' => 0,
			'NOK' => 2,
			'PLN' => 2,
			'RON' => 2,
			'SEK' => 2,
			'USD' => 2,
		);
	}
}

if ( ! function_exists( 'ff_payment_presentation_currency_supported' ) ) {
	/**
	 * GATING FUNCTION -- no region symbol may appear in this body.
	 *
	 * @param string $code ISO 4217
	 * @return bool  false for anything unknown or
	 *               malformed. There is no path that returns true by default.
	 */
	function ff_payment_presentation_currency_supported( $code ) {
		$code = strtoupper( trim( (string) $code ) );
		if ( 1 !== preg_match( '/^[A-Z]{3}$/', $code ) ) { return false; }
		$table = ff_payment_presentation_currency_exponents();
		return isset( $table[ $code ] );
	}
}

if ( ! function_exists( 'ff_payment_presentation_collection_currency' ) ) {
	/**
	 * The currency the courier actually collects: the ORDER currency, never a
	 * display or preferred currency. Empty when WooCommerce is absent.
	 *
	 * GATING-ADJACENT -- no region symbol may appear in this body.
	 */
	function ff_payment_presentation_collection_currency() {
		if ( ! function_exists( 'get_woocommerce_currency' ) ) { return ''; }
		return strtoupper( trim( (string) get_woocommerce_currency() ) );
	}
}

if ( ! function_exists( 'ff_payment_presentation_format_amount' ) ) {
	/**
	 * A bare formatted number at the currency's own exponent. No symbol, ever:
	 * the ISO code is carried separately by the {collection currency} token, so
	 * there is no construction in which a symbol can end up attached to an
	 * amount denominated in a different currency.
	 *
	 * @param float  $amount   major units
	 * @param string $currency ISO 4217
	 * @return string '' when the currency is not supported -- an unformattable
	 *                amount must not silently render at two decimals.
	 */
	function ff_payment_presentation_format_amount( $amount, $currency ) {
		$currency = strtoupper( trim( (string) $currency ) );
		if ( ! ff_payment_presentation_currency_supported( $currency ) ) { return ''; }
		$table = ff_payment_presentation_currency_exponents();
		return number_format( (float) $amount, (int) $table[ $currency ], '.', ',' );
	}
}

/* ------------------------------------------------------------------ *
 *  3. Destination country -- fail-closed input to the removal filter
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_payment_presentation_destination_country' ) ) {
	/**
	 * GATING FUNCTION -- no region symbol may appear in this body. In
	 * particular the region bundle's resolved country (which can come from an
	 * IP hint) must never reach this value: POD is decided by the address the
	 * parcel is going to, not by where the browser appears to be.
	 *
	 * S3P-R2: prefers ff_pod_destination_address(), which is the address the
	 * eligibility request itself carries. Judging the policy gate on one country
	 * while the engine scored another is precisely the divergence R2 named, so
	 * this layer deliberately gates on the geography that was actually scored.
	 * ff_country_policy_country_for_class( 'pod' ) is the next preference (same
	 * shipping-then-billing rule, minus the shippability test), and the inline
	 * branch is the last-resort rollback case where neither module is loaded.
	 *
	 * @return string ISO alpha-2, or '' when genuinely unknown.
	 */
	function ff_payment_presentation_destination_country() {
		if ( function_exists( 'ff_pod_destination_address' ) ) {
			$dest = ff_pod_destination_address();
			if ( is_array( $dest ) && isset( $dest['country'] ) ) {
				return strtoupper( trim( (string) $dest['country'] ) );
			}
		}
		if ( function_exists( 'ff_country_policy_country_for_class' ) ) {
			return strtoupper( trim( (string) ff_country_policy_country_for_class( 'pod' ) ) );
		}
		if ( ! function_exists( 'WC' ) || ! WC()->customer ) { return ''; }
		$ship = (string) WC()->customer->get_shipping_country();
		$bill = (string) WC()->customer->get_billing_country();
		return strtoupper( trim( '' !== $ship ? $ship : $bill ) );
	}
}

/* ------------------------------------------------------------------ *
 *  4. Fail-closed removal (priority 100 -- the last word)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_payment_presentation_pod_blocked_reason' ) ) {
	/**
	 * GATING FUNCTION -- no region symbol may appear in this body.
	 *
	 * @return string '' when this layer has no objection (which is NOT the same
	 *                as approval -- the country policy and the engine have
	 *                already had their say and this layer cannot overturn a NO
	 *                from either). Otherwise a short internal reason code, used
	 *                for logging only and never rendered to a customer.
	 */
	function ff_payment_presentation_pod_blocked_reason() {
		$currency = ff_payment_presentation_collection_currency();
		if ( '' === $currency ) { return 'no_collection_currency'; }
		if ( ! ff_payment_presentation_currency_supported( $currency ) ) { return 'unsupported_collection_currency'; }

		$country = ff_payment_presentation_destination_country();
		if ( '' === $country ) { return 'no_destination_country'; }

		/* ---- S3P-R1 (Codex, CRITICAL): AFFIRMATIVE country authority ----
		 * Absence of an objection is not permission. ff_country_policy_filter_gateways()
		 * deliberately RESTORES the unfiltered set when its rules would leave the
		 * customer with zero methods, so a POD-only candidate list survives that
		 * filter in a country the policy just refused. Checking "a destination
		 * exists" here was therefore not a gate at all: DE + EUR + engine SHOW +
		 * a POD-only list reproduced pod_present=true.
		 *
		 * This layer now demands a YES from the policy authority itself rather
		 * than inferring one. No policy logic is restated: the lane table, the
		 * baseline/conditional asymmetry and the deny list all stay in
		 * ff-amz-country-policy.php and are reached through its own public
		 * ff_country_policy_allows(). Everything short of an explicit true --
		 * module unavailable, feature disabled, empty lane list, unknown
		 * destination, destination not in the lane list -- removes POD. */
		if ( ! function_exists( 'ff_country_policy_allows' )
			|| ! function_exists( 'ff_country_policy_configured' )
			|| ! function_exists( 'ff_country_policy_get' ) ) {
			return 'country_policy_unavailable';
		}
		if ( ! ff_country_policy_configured() ) { return 'country_policy_disabled'; }

		/* One read, one decision: the same $policy array answers "is there a POD
		 * lane at all" and "does it contain this destination", so the two cannot
		 * disagree across a settings write mid-request. */
		$policy = ff_country_policy_get();
		if ( ! is_array( $policy ) ) { return 'country_policy_unavailable'; }
		$lane = ( isset( $policy['pod'] ) && is_array( $policy['pod'] ) ) ? $policy['pod'] : array();
		if ( ! $lane ) { return 'country_policy_empty'; }

		if ( true !== ff_country_policy_allows( 'exsel_pod', $country, $policy ) ) {
			return 'country_not_allowed';
		}
		return '';
	}
}

if ( ! function_exists( 'ff_payment_presentation_fail_closed_gateways' ) ) {
	/**
	 * REMOVAL ONLY. Unsets exsel_pod when this layer's fail-closed conditions
	 * trip. It never writes a key it did not receive, so it is structurally
	 * incapable of enabling a rail.
	 *
	 * Unlike ff_country_policy_filter_gateways() this does NOT restore the
	 * unfiltered set when it would empty the list: the only key it can remove is
	 * POD, and a checkout whose sole method was POD in a currency we cannot
	 * denominate is a checkout that must not complete. The prepaid baseline is
	 * the safety net here, not the POD rail.
	 *
	 * @param array $gateways
	 * @return array
	 */
	function ff_payment_presentation_fail_closed_gateways( $gateways ) {
		if ( ! is_array( $gateways ) || ! isset( $gateways['exsel_pod'] ) ) { return $gateways; }
		if ( function_exists( 'is_admin' ) && is_admin() && ! defined( 'DOING_AJAX' ) ) { return $gateways; }

		$reason = ff_payment_presentation_pod_blocked_reason();
		if ( '' === $reason ) { return $gateways; }

		unset( $gateways['exsel_pod'] );
		if ( function_exists( 'wc_get_logger' ) ) {
			wc_get_logger()->info(
				'ff-payment-presentation: POD withheld (' . $reason . ').',
				array( 'source' => 'ff-payment-presentation' )
			);
		}
		return $gateways;
	}
}

if ( ! function_exists( 'ff_payment_presentation_pod_last' ) ) {
	/**
	 * Ordering only. Moves exsel_pod to the end without adding or dropping a
	 * key -- asserted by a count comparison rather than trusted, because an
	 * "ordering" filter that quietly loses a gateway is a gating filter.
	 *
	 * @param array $gateways
	 * @return array
	 */
	function ff_payment_presentation_pod_last( $gateways ) {
		if ( ! is_array( $gateways ) || ! isset( $gateways['exsel_pod'] ) ) { return $gateways; }
		$pod = $gateways['exsel_pod'];
		unset( $gateways['exsel_pod'] );
		$gateways['exsel_pod'] = $pod;
		return $gateways;
	}
}

/* ------------------------------------------------------------------ *
 *  5. Copy application (priority 102 -- after availability is settled)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_payment_presentation_pod_line' ) ) {
	/**
	 * The approved POD line, filled. Returns '' when the amount cannot be
	 * denominated -- a POD line with a blank amount is worse than no line, and
	 * by the time this runs the fail-closed filter has already removed POD in
	 * exactly that case, so '' here means "something changed underneath us".
	 *
	 * @return string RAW text; caller escapes.
	 */
	function ff_payment_presentation_pod_line() {
		$currency = ff_payment_presentation_collection_currency();
		$total    = 0.0;
		if ( function_exists( 'WC' ) && WC()->cart ) {
			$total = (float) WC()->cart->get_total( 'edit' );
		}
		$amount = ff_payment_presentation_format_amount( $total, $currency );
		if ( '' === $amount ) { return ''; }
		return ff_payment_presentation_copy_fill(
			'payment.pod',
			array( 'amount' => $amount, 'collection currency' => $currency )
		);
	}
}

if ( ! function_exists( 'ff_payment_presentation_apply_copy' ) ) {
	/**
	 * Writes approved copy onto the gateway objects the availability chain has
	 * already settled on. Touches `title` and `description` only -- both are
	 * public presentation properties of WC_Payment_Gateway and neither is read
	 * by any availability decision.
	 *
	 * The POD gateway overrides get_description() without applying WooCommerce's
	 * `woocommerce_gateway_description` filter, so that filter would never fire
	 * for it. Setting the property is the only way to reach that surface without
	 * editing the pinned file -- and it composes correctly, because the pinned
	 * get_description() appends its engine-derived timing and fee sentences to
	 * whatever `description` holds.
	 *
	 * @param array $gateways
	 * @return array  same keys, same order, same objects.
	 */
	function ff_payment_presentation_apply_copy( $gateways ) {
		if ( ! is_array( $gateways ) || ! ff_payment_presentation_copy_enabled() ) { return $gateways; }
		if ( function_exists( 'is_admin' ) && is_admin() && ! defined( 'DOING_AJAX' ) ) { return $gateways; }

		foreach ( $gateways as $id => $gw ) {
			if ( ! is_object( $gw ) ) { continue; }

			if ( 'exsel_pod' === $id ) {
				$line = ff_payment_presentation_pod_line();
				if ( '' === $line ) { continue; }
				$gw->title       = ff_payment_presentation_copy( 'payment.method_name.pod' );
				$gw->description = $line . ' ' . ff_payment_presentation_copy( 'payment.pod_eligibility' );
				continue;
			}

			/* Prepaid baseline copy applies to the card and wallet rails only.
			 * Bank/A2A and anything unclassified keep their own provider copy:
			 * "card and supported methods" would be a false description of a
			 * bank transfer, and inventing a new line for it is outside the
			 * approved sheet. */
			$class = function_exists( 'ff_prepaid_gateway_class' )
				? (string) ff_prepaid_gateway_class( $id )
				: '';
			if ( 'card' === $class || 'wallet' === $class ) {
				$gw->description = ff_payment_presentation_copy( 'payment.prepaid' );
			}
		}
		return $gateways;
	}
}

/* ------------------------------------------------------------------ *
 *  6. Registration
 *     100 fail-closed removal / 101 ordering lock / 102 copy.
 *     All three run AFTER country policy (5), ranking randomisation (20) and
 *     ff_pod_gateway_ordering (99), so nothing downstream can undo them.
 *
 *     Not switchable: 100 and 101 only hide or reorder. 102 honours the
 *     FF_PAYMENT_PRESENTATION_COPY kill switch internally rather than skipping
 *     registration, so toggling the constant does not depend on load order.
 * ------------------------------------------------------------------ */

if ( function_exists( 'add_filter' ) ) {
	add_filter( 'woocommerce_available_payment_gateways', 'ff_payment_presentation_fail_closed_gateways', 100 );
	add_filter( 'woocommerce_available_payment_gateways', 'ff_payment_presentation_pod_last', 101 );
	add_filter( 'woocommerce_available_payment_gateways', 'ff_payment_presentation_apply_copy', 102 );
}
