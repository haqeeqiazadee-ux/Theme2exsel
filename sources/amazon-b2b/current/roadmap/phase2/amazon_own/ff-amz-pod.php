<?php
/**
 * ff-amz-pod.php -- theme2exsel POD (Pay on Delivery) integration layer
 * Task card: pod-001  (slices S2.1-client / S2.2 / S1.7 of the Payment plan)
 *
 * Implements the WordPress/WooCommerce side of the Unified Payment Strategy
 * v7.5 (yousell-admin: docs/strategy/cod-risk-module/) per implementation plan
 * v1.1 decisions D1-D6:
 *   - WordPress NEVER decides. This file renders decisions made by the external
 *     Payment Policy Engine (services/pod-engine/) and reports events back.
 *   - Eligibility is fetched server-side with a hard timeout and a FAIL-SAFE
 *     default: engine unreachable => POD is simply ABSENT (silent HIDE).
 *     There is no code path that fails open to POD.
 *   - No reasons, caps, or scores are ever exposed to the browser -- the
 *     response this file consumes carries only {decision, fee_band, cap_tier,
 *     decision_id} (strategy F10 oracle hardening).
 *
 * House rules honored (verify_amazon_own_build.py): ABSPATH guard, no
 * get_header()/get_footer()/get_sidebar(), every definition wrapped in
 * function_exists/class_exists guards, rollback = remove the single require
 * in functions.php (checkout reverts to prepaid-only instantly -- which is
 * exactly the strategy's fail-safe posture, so rollback is always safe).
 *
 * Configuration comes ONLY from wp-config.php constants (never the options
 * table -- strategy F11 config discipline):
 *   define( 'FF_POD_ENGINE_URL',  'https://engine.internal.example/pod' );
 *   define( 'FF_POD_ENGINE_HMAC', '<shared-secret>' );
 *   define( 'FF_POD_ENABLED', true );   // master kill switch, default FALSE
 * Absent or false FF_POD_ENABLED => this file registers nothing visible:
 * safe to deploy dark ahead of Track P clearance.
 *
 * AUTHORIZED EDIT -- S3P revision 2, Codex finding S3P-R2 (HIGH). This file is
 * integrity-pinned by config/s3_protected_file_hashes.json and is normally
 * out of scope for presentation slices. Codex mandated the fix and the pinned
 * baseline is updated in the SAME change, which is that gate's documented
 * procedure. Scope of the edit, and nothing else: eligibility geography now
 * comes from the SHIPPING destination (ff_pod_destination_address()) instead of
 * billing, and the eligibility cache key covers it. Discovery note: the
 * eligibility payload passes through no filter or hook, so there was no
 * non-invasive route -- this file contains no apply_filters() call at all.
 *
 * AUTHORIZED EDIT -- S3P revision 3, Codex finding S3P-R3 (MEDIUM). Same
 * pinned-file procedure, baseline updated in the SAME change. THE DEFECT:
 * with POD constants configured but country policy disabled or rejecting the
 * resolved shipping destination, is_available() below still called
 * ff_pod_eligibility() -- one signed POST to /pod/eligibility carrying
 * destination and billing contact fields -- and only the LATER priority-100
 * presentation filter (ff-amz-payment-presentation.php) discarded the result.
 * Data left the browser boundary for a rail that could never render. Scope of
 * the edit, and nothing else: a new ff_pod_country_policy_permits() boolean
 * gate (composes the existing ff-amz-country-policy.php authority and the
 * S3P-R2 ff_pod_destination_address() helper, duplicates neither) is
 * consulted in is_available() AFTER the existing is_admin() early return and
 * BEFORE the eligibility call, so admin-context availability (settings
 * screens) is untouched and the network call is the thing gated -- the
 * earliest point precise enough not to also block scenarios where a later
 * filter (not is_available()) is the intended authority. No money logic
 * (scoring, caps, fee bands) is added or duplicated.
 *
 * AUTHORIZED EDIT -- S3P revision 4, Codex finding S3P-R4 (CRITICAL). Same
 * pinned-file procedure, baseline updated in the SAME change. THE DEFECT: the
 * S3P-R3 gate above only covers is_available(). get_description(),
 * process_payment() and ff_pod_apply_fee() all call ff_pod_eligibility()
 * directly, so a stale/forged chosen POD method could still transmit PII to
 * the engine for a refused destination, and process_payment() could accept an
 * engine SHOW/CONFIRM answer without ever rechecking country policy -- three
 * routes around a gate that was only ever consulted from one caller. Scope of
 * the edit, and nothing else: the SAME ff_pod_country_policy_permits() check
 * moves INSIDE ff_pod_eligibility() itself, as the first substantive step --
 * after the master-switch/empty-cart guard that already exists, but before
 * the cart-hash computation, the session cache read, payload construction,
 * and ff_pod_signed_post() (the only line that reaches the network). A policy
 * refusal now returns the SAME canonical fail-safe $hide shape every other
 * branch of this function returns, with zero POST and zero session write, so
 * every caller -- present or future -- is covered by construction rather than
 * by remembering to call the gate first. The is_available() early return from
 * S3P-R3 is left in place as a cheap short-circuit (it still saves the
 * function-call overhead on the most common path and its own regressions
 * still hold), but it is no longer the only enforcement point; the check
 * inside ff_pod_eligibility() is now authoritative. No money logic (scoring,
 * caps, fee bands) is added or duplicated.
 *
 * AUTHORIZED EDIT -- HUF-MONEY-BOUNDARY (2026-09-26). The previous x100
 * conversion on cart, line, fee and event values silently mismatched the
 * engine's whole-forint HUF convention. The shared ff-amz-money.php converter
 * now covers every WooCommerce-to-engine amount; unknown currencies and
 * fractional forints return HIDE before any eligibility POST. Stripe charge
 * conversion remains owned by services/pod-engine/stripe_rail.py.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* ------------------------------------------------------------------ *
 *  0. Master switch + config accessors
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_configured' ) ) {
	/**
	 * Constants-only check, safe at theme-load time (wp-config constants are
	 * defined before any theme code runs). Codex QA H5: EVERY hook in this
	 * file registers behind this -- unconfigured means genuinely dark: no
	 * statuses, no VAT field, no event hooks, nothing customer-visible.
	 */
	function ff_pod_configured() {
		return defined( 'FF_POD_ENABLED' ) && FF_POD_ENABLED
			&& defined( 'FF_POD_ENGINE_URL' ) && FF_POD_ENGINE_URL
			&& defined( 'FF_POD_ENGINE_HMAC' ) && FF_POD_ENGINE_HMAC;
	}
}

if ( ! function_exists( 'ff_pod_enabled' ) ) {
	function ff_pod_enabled() {
		return ff_pod_configured() && function_exists( 'WC' );
	}
}

/* ------------------------------------------------------------------ *
 *  1. Eligibility client (S2.1 client side)
 *     One engine call per (session x cart-hash); cached in the Woo
 *     session. Timeout 2s hard. Fail-safe: HIDE.
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_destination_address' ) ) {
	/**
	 * S3P-R2 (Codex, HIGH) -- the address the POD decision is about.
	 *
	 * POD is cash collected AT THE DOOR, so the parcel's destination is the
	 * authority for scoring, capping and fee banding; the billing address is
	 * where the card statement goes. Sending billing meant a customer billed in
	 * RO and shipped to DE was scored, capped and fee-banded as a Romanian
	 * order. Country and postcode are returned TOGETHER from ONE source so the
	 * pair can never be mixed -- a DE country carrying an RO postcode is worse
	 * than either alone.
	 *
	 * FALLBACK TO BILLING, exactly two conditions and no others:
	 *   1. the cart is genuinely non-shippable -- WC()->cart->needs_shipping()
	 *      is false (all-virtual/downloadable basket). There is no door, so
	 *      there is no shipping address to be authoritative.
	 *   2. no shipping country has been entered yet (empty). WooCommerce copies
	 *      billing into shipping when "ship to a different address" is off, so
	 *      an empty shipping country means "not typed yet", not "elsewhere";
	 *      refusing to fall back would score a blank geography.
	 * In every other case the shipping address wins, including when it diverges
	 * from billing -- which is the whole point of the finding.
	 *
	 * @return array{country:string,postcode:string,source:string}
	 *         source is 'shipping', 'billing' or 'none' (diagnostic only; it is
	 *         NOT added to the engine payload -- the engine contract is
	 *         unchanged by this fix).
	 */
	function ff_pod_destination_address() {
		$none = array( 'country' => '', 'postcode' => '', 'source' => 'none' );
		if ( ! function_exists( 'WC' ) ) { return $none; }
		$cust = WC()->customer;
		if ( ! $cust ) { return $none; }

		$billing = array(
			'country'  => trim( (string) $cust->get_billing_country() ),
			'postcode' => trim( (string) $cust->get_billing_postcode() ),
			'source'   => 'billing',
		);

		$cart = WC()->cart;
		if ( $cart && method_exists( $cart, 'needs_shipping' ) && ! $cart->needs_shipping() ) {
			return $billing; // condition 1: nothing to deliver.
		}
		if ( ! method_exists( $cust, 'get_shipping_country' ) ) { return $billing; }
		$country = trim( (string) $cust->get_shipping_country() );
		if ( '' === $country ) { return $billing; } // condition 2: not typed yet.

		return array(
			'country'  => $country,
			'postcode' => method_exists( $cust, 'get_shipping_postcode' )
				? trim( (string) $cust->get_shipping_postcode() )
				: '',
			'source'   => 'shipping',
		);
	}
}

if ( ! function_exists( 'ff_pod_country_policy_permits' ) ) {
	/**
	 * S3P-R3 (Codex, MEDIUM) -- narrow boolean gate consulted by is_available()
	 * BEFORE ff_pod_eligibility() is allowed to fire its engine POST.
	 *
	 * Composes the EXISTING ff-amz-country-policy.php authority
	 * (ff_country_policy_configured(), ff_country_policy_allows()) and the
	 * S3P-R2 ff_pod_destination_address() helper above; duplicates none of
	 * their allow/deny logic, it only asks the same question one call
	 * earlier. Fails CLOSED (no engine call) in every ambiguous case: the
	 * policy subsystem is absent or disabled, the destination is unresolved,
	 * or ff_country_policy_allows() does not return a literal true.
	 *
	 * @return bool
	 */
	function ff_pod_country_policy_permits() {
		if ( ! function_exists( 'ff_country_policy_configured' ) || ! ff_country_policy_configured() ) {
			return false; // policy subsystem absent/disabled -> POD stays dark.
		}
		if ( ! function_exists( 'ff_country_policy_allows' ) ) {
			return false; // dependency missing -> fail-closed, never fail open.
		}
		$dest    = ff_pod_destination_address();
		$country = isset( $dest['country'] ) ? (string) $dest['country'] : '';
		if ( '' === $country ) {
			return false; // unresolved destination -> no engine call, no exposure.
		}
		return true === ff_country_policy_allows( 'exsel_pod', $country );
	}
}

if ( ! function_exists( 'ff_pod_cart_hash' ) ) {
	function ff_pod_cart_hash() {
		if ( null === WC()->cart ) { return ''; }
		$parts = array( 'money-v2', get_woocommerce_currency() );
		$cust  = WC()->customer;
		if ( $cust ) {
			/* Codex QA H6: identity-bearing fields are part of the cache key,
			 * so changing phone/email/postcode/country invalidates the cached
			 * decision instead of reusing a decision made for someone else. */
			$parts[] = (string) $cust->get_billing_country();
			$parts[] = (string) $cust->get_billing_postcode();
			$parts[] = (string) $cust->get_billing_phone();
			$parts[] = strtolower( (string) $cust->get_billing_email() );
			/* S3P-R2: the DESTINATION now decides the request, so it must also
			 * key the cache. Without this, editing only the shipping address
			 * leaves the billing-derived key unchanged and the customer keeps a
			 * decision scored for the previous geography. Added to the billing
			 * fields rather than replacing them: strictly more invalidation. */
			$dest    = ff_pod_destination_address();
			$parts[] = $dest['country'];
			$parts[] = $dest['postcode'];
			$parts[] = $dest['source'];
		}
		foreach ( WC()->cart->get_cart() as $item ) {
			$p       = $item['data'];
			$parts[] = $p ? $p->get_sku() . ':' . $item['quantity'] . ':' . $item['line_total'] : '';
		}
		return md5( implode( '|', $parts ) );
	}
}

if ( ! function_exists( 'ff_pod_signed_post' ) ) {
	/**
	 * Signed POST to the engine. Body is JSON; signature is
	 * hex( hmac_sha256( secret, raw_body ) ) in X-FF-Signature.
	 * Returns decoded array or WP_Error. Never throws.
	 */
	function ff_pod_signed_post( $path, array $payload, $timeout = 2 ) {
		$body = wp_json_encode( $payload );
		$sig  = hash_hmac( 'sha256', $body, FF_POD_ENGINE_HMAC );
		$resp = wp_remote_post(
			rtrim( FF_POD_ENGINE_URL, '/' ) . $path,
			array(
				'timeout' => $timeout,
				'headers' => array(
					'Content-Type'   => 'application/json',
					'X-FF-Signature' => $sig,
				),
				'body'    => $body,
			)
		);
		if ( is_wp_error( $resp ) ) { return $resp; }
		$code = wp_remote_retrieve_response_code( $resp );
		if ( 200 !== (int) $code ) {
			return new WP_Error( 'ff_pod_http_' . $code, 'engine non-200' );
		}
		$data = json_decode( wp_remote_retrieve_body( $resp ), true );
		return is_array( $data ) ? $data : new WP_Error( 'ff_pod_badjson', 'engine bad body' );
	}
}

if ( ! function_exists( 'ff_pod_eligibility' ) ) {
	/**
	 * Returns the eligibility decision array for the current session+cart:
	 *   { decision: SHOW|CONFIRM|HIDE, fee_band: {label, amount_minor}|null,
	 *     cap_tier: string|null, decision_id: string }
	 * FAIL-SAFE: any error, timeout, or missing config => array with
	 * decision=HIDE. Cached per cart hash in the Woo session so cosmetic
	 * re-renders never re-score (strategy F10).
	 */
	function ff_pod_eligibility( $force = false ) {
		$hide = array( 'decision' => 'HIDE', 'fee_band' => null, 'cap_tier' => null, 'decision_id' => '' );
		if ( ! ff_pod_enabled() || null === WC()->cart || WC()->cart->is_empty() ) { return $hide; }

		/* S3P-R4 (Codex, CRITICAL) -- the authoritative gate. Every caller of
		 * this function (is_available, get_description, process_payment,
		 * ff_pod_apply_fee) reaches here, so checking it ONCE, HERE, before the
		 * cart-hash/session cache read, the payload build and the signed POST
		 * below, closes every route -- including a stale/forged chosen POD
		 * method at process_payment() and a direct get_description() call --
		 * not just the is_available() path S3P-R3 gated. Fails CLOSED with the
		 * same $hide shape every other fail-safe branch here returns, and
		 * returns before the session cache is ever read OR written, so a
		 * policy-refused lookup never pollutes it. */
		if ( ! ff_pod_country_policy_permits() ) { return $hide; }
		if ( ! function_exists( 'ff_money_to_internal_minor' ) ) { return $hide; }
		$currency = get_woocommerce_currency();
		$cart_total_minor = ff_money_to_internal_minor( WC()->cart->get_total( 'edit' ), $currency );
		if ( null === $cart_total_minor ) { return $hide; }
		$lines = array();
		foreach ( WC()->cart->get_cart() as $item ) {
			$p = $item['data'];
			if ( ! $p ) { continue; }
			$line_minor = ff_money_to_internal_minor( $item['line_total'], $currency );
			if ( null === $line_minor ) { return $hide; }
			$lines[] = array(
				'sku' => (string) $p->get_sku(),
				'product_id' => (int) $p->get_id(),
				'qty' => (int) $item['quantity'],
				'line_total_minor' => $line_minor,
			);
		}

		$hash    = ff_pod_cart_hash();
		$session = WC()->session;
		/* Codex QA H6: cached decisions age out (10 min TTL) and $force=true
		 * (used at process_payment) always re-consults the engine so a fresh
		 * velocity trip or blacklist entry between render and submit is seen. */
		if ( ! $force && $session ) {
			$cached = $session->get( 'ff_pod_decision' );
			if ( is_array( $cached )
				&& isset( $cached['hash'], $cached['ts'] ) && $cached['hash'] === $hash
				&& ( time() - (int) $cached['ts'] ) < 600 ) {
				return $cached['data'];
			}
		}

		$cust  = WC()->customer;
		$user_id = get_current_user_id();
		/* S3P-R2: geography comes from the DESTINATION (shipping, falling back
		 * to billing only for a non-shippable cart or an unentered shipping
		 * country -- see ff_pod_destination_address()). Identity fields below
		 * stay BILLING on purpose: Codex QA C2 requires the eligibility request
		 * and the lifecycle events to resolve the same identity_key, and the
		 * event payload is built from billing phone/email. Splitting geography
		 * from identity is deliberate, not an oversight. */
		$dest    = ff_pod_destination_address();
		$payload = array(
			'schema'          => 'pod-eligibility-v1',
			'session_id'      => $session ? (string) $session->get_customer_id() : '',
			'user_id'         => $user_id ? (string) $user_id : null,
			'phone'           => $cust ? (string) $cust->get_billing_phone() : '',
			'email'           => $cust ? strtolower( (string) $cust->get_billing_email() ) : '',
			'country'         => $dest['country'],
			'postcode'        => $dest['postcode'],
			'currency'        => $currency,
			'cart_total_minor'=> $cart_total_minor,
			'lines'           => $lines,
			'ip'              => isset( $_SERVER['REMOTE_ADDR'] ) ? sanitize_text_field( wp_unslash( $_SERVER['REMOTE_ADDR'] ) ) : '',
			'user_agent'      => isset( $_SERVER['HTTP_USER_AGENT'] ) ? substr( sanitize_text_field( wp_unslash( $_SERVER['HTTP_USER_AGENT'] ) ), 0, 200 ) : '',
			'acq_source'      => isset( $_COOKIE['ff_acq'] ) ? sanitize_text_field( wp_unslash( $_COOKIE['ff_acq'] ) ) : '',
			'cart_hash'       => $hash,
		);

		$data = ff_pod_signed_post( '/pod/eligibility', $payload, 2 );
		if ( is_wp_error( $data )
			|| ! isset( $data['decision'] )
			|| ! in_array( $data['decision'], array( 'SHOW', 'CONFIRM', 'HIDE' ), true ) ) {
			$data = $hide; // FAIL-SAFE: never fail open.
		}
		if ( $session ) {
			$session->set( 'ff_pod_decision', array( 'hash' => $hash, 'ts' => time(), 'data' => $data ) );
		}
		return $data;
	}
}

/* ------------------------------------------------------------------ *
 *  2. Custom order statuses (plan D5 -- projections of engine labels)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_register_statuses' ) ) {
	function ff_pod_register_statuses() {
		register_post_status( 'wc-pod-confirm', array(
			'label'                     => 'POD confirmation pending',
			'public'                    => false,
			'internal'                  => true,
			'exclude_from_search'       => true,
			'show_in_admin_all_list'    => true,
			'show_in_admin_status_list' => true,
			/* translators: %s: count */
			'label_count'               => _n_noop( 'POD confirm pending <span class="count">(%s)</span>', 'POD confirm pending <span class="count">(%s)</span>' ),
		) );
		register_post_status( 'wc-pod-approved', array(
			'label'                     => 'POD approved for fulfilment',
			'public'                    => false,
			'internal'                  => true,
			'exclude_from_search'       => true,
			'show_in_admin_all_list'    => true,
			'show_in_admin_status_list' => true,
			/* translators: %s: count */
			'label_count'               => _n_noop( 'POD approved <span class="count">(%s)</span>', 'POD approved <span class="count">(%s)</span>' ),
		) );
	}
	if ( ff_pod_configured() ) { add_action( 'init', 'ff_pod_register_statuses' ); } // QA H5: dark means dark
}

if ( ! function_exists( 'ff_pod_order_statuses' ) ) {
	function ff_pod_order_statuses( $statuses ) {
		$statuses['wc-pod-confirm']  = 'POD confirmation pending';
		$statuses['wc-pod-approved'] = 'POD approved for fulfilment';
		return $statuses;
	}
	if ( ff_pod_configured() ) { add_filter( 'wc_order_statuses', 'ff_pod_order_statuses' ); } // QA H5
}

/* ------------------------------------------------------------------ *
 *  3. The POD gateway (S2.2)
 *     Deliberately NOT extending WC_Gateway_COD: the stock COD gateway is
 *     an unconditional toggle; ours exists only when the engine says so.
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_register_gateway' ) ) {
	function ff_pod_register_gateway( $gateways ) {
		if ( ! ff_pod_enabled() ) { return $gateways; }
		if ( ! class_exists( 'WC_Gateway_Exsel_POD' ) && class_exists( 'WC_Payment_Gateway' ) ) {

			class WC_Gateway_Exsel_POD extends WC_Payment_Gateway {

				public function __construct() {
					$this->id                 = 'exsel_pod';
					$this->method_title       = 'Pay on Delivery (Exsel POD)';
					$this->method_description = 'Engine-gated Pay on Delivery. Availability, fees and caps are decided by the Payment Policy Engine; this gateway only renders the decision.';
					$this->has_fields         = false;
					$this->init_form_fields();
					$this->init_settings();
					$this->enabled     = $this->get_option( 'enabled', 'yes' );
					$this->title       = $this->get_option( 'title', __( 'Pay on Delivery', 'ff-pod' ) );
					/* Trust microcopy does the conversion work (strategy Section 4). */
					$this->description = __( 'Pay only when your order arrives - by card, QR, or cash at your door.', 'ff-pod' );
					add_action( 'woocommerce_update_options_payment_gateways_' . $this->id, array( $this, 'process_admin_options' ) );
				}

				public function init_form_fields() {
					$this->form_fields = array(
						'enabled' => array(
							'title'   => 'Enable within engine decisions',
							'type'    => 'checkbox',
							'default' => 'yes',
							'description' => 'Even when enabled, the gateway appears only when the Payment Policy Engine returns SHOW or CONFIRM. Engine URL/secret live in wp-config.php, never here.',
						),
						'title'   => array(
							'title'   => 'Customer-facing title',
							'type'    => 'text',
							'default' => 'Pay on Delivery',
						),
					);
				}

				public function is_available() {
					if ( 'yes' !== $this->enabled || ! ff_pod_enabled() ) { return false; }
					if ( is_admin() ) { return true; } // settings screens
					/* S3P-R3 (Codex, MEDIUM), retained as a cheap short-circuit after
					 * S3P-R4: country policy must actively allow the RESOLVED
					 * shipping destination before the engine is ever consulted. This
					 * runs AFTER the is_admin() return (admin/settings behaviour is
					 * unchanged) and BEFORE the only line that reaches the network.
					 * S3P-R4 (Codex, CRITICAL) made the same policy check, run again
					 * as the first step of the function this file's eligibility
					 * client exposes, the AUTHORITATIVE enforcement -- this one is a
					 * redundant fast path for the common render call, not the only
					 * thing standing between a refused destination and the engine. */
					if ( ! ff_pod_country_policy_permits() ) { return false; }
					$d = ff_pod_eligibility();
					return in_array( $d['decision'], array( 'SHOW', 'CONFIRM' ), true );
				}

				public function get_description() {
					$d    = ff_pod_eligibility();
					$desc = $this->description;
					if ( 'CONFIRM' === $d['decision'] ) {
						$desc .= ' ' . __( 'We will send you a one-tap confirmation before your order ships.', 'ff-pod' );
					}
					if ( ! empty( $d['fee_band']['label'] ) ) {
						$desc .= ' ' . sprintf( __( 'Service fee: %s.', 'ff-pod' ), esc_html( $d['fee_band']['label'] ) );
					}
					return $desc;
				}

				public function process_payment( $order_id ) {
					$order = wc_get_order( $order_id );
					$d     = ff_pod_eligibility( true /* Codex QA H6: FRESH engine call, never the render-time cache */ );
					/* Re-check at submission: a HIDE decision between render and
					 * submit (cart edit, velocity trip) must not slip through. */
					if ( ! in_array( $d['decision'], array( 'SHOW', 'CONFIRM' ), true ) ) {
						wc_add_notice( __( 'Pay on Delivery is not available for this order. Please choose another payment method.', 'ff-pod' ), 'error' );
						return array( 'result' => 'failure' );
					}
					$order->update_meta_data( '_ff_pod_band', $d['decision'] );
					$order->update_meta_data( '_ff_pod_decision_id', $d['decision_id'] );
					$order->update_meta_data( '_ff_pod_cap_tier', (string) $d['cap_tier'] );
					$order->save();

					/* CONFIRM band: order is HELD before warehouse release until the
					 * engine-driven confirmation resolves (strategy Section 6.1).
					 * SHOW band: approved for fulfilment; day-of-delivery confirm is
					 * engine-side and needs no gate here. POD is UNPAID at this
					 * point -- payment_complete() is deliberately never called;
					 * collection posts via the engine's carrier/reconciliation path. */
					$status = ( 'CONFIRM' === $d['decision'] ) ? 'pod-confirm' : 'pod-approved';
					$previous_status = $order->get_status();

					/* Codex QA R2-3 + R3-3 (outbox ordering): the engine learns of
					 * POD exposure ONLY after this order has genuinely and fully
					 * come into existence -- decision authorised, meta persisted,
					 * status transitioned, stock reduced. Emitting earlier (or on
					 * woocommerce_checkout_order_processed, which WooCommerce fires
					 * before payment processing) recorded exposure for orders that
					 * might never finish processing, and captured the PRE-transition
					 * status. If either operation throws, no event is queued and the
					 * engine holds no phantom exposure. */
					try {
						$order->update_status( $status, 'Exsel POD: engine decision ' . $d['decision'] . ' (' . $d['decision_id'] . ')' );
						if ( function_exists( 'wc_reduce_stock_levels' ) ) { wc_reduce_stock_levels( $order_id ); }
						/* The status hook above runs synchronously, but remains
						 * suppressed until this marker is saved. Only now have
						 * both the status transition and stock operation passed. */
						$committed = wc_get_order( $order_id );
						if ( ! $committed ) {
							throw new RuntimeException( 'order unavailable after POD transition' );
						}
						$committed->update_meta_data( '_ff_pod_exposure_committed', 'yes' );
						$committed->save();
					} catch ( Throwable $e ) {
						/* Compensate any partial stock/status work. WooCommerce's
						 * stock helpers are idempotent via the order stock flag. */
						if ( function_exists( 'wc_increase_stock_levels' ) ) {
							wc_increase_stock_levels( $order_id );
						}
						$failed = wc_get_order( $order_id );
						if ( $failed ) {
							$failed->delete_meta_data( '_ff_pod_exposure_committed' );
							if ( $failed->get_status() !== $previous_status ) {
								$failed->set_status( $previous_status );
							}
							$failed->save();
						}
						wc_get_logger()->error(
							'POD order processing failed after decision; no exposure event emitted: ' . $e->getMessage(),
							array( 'source' => 'ff-pod', 'order_id' => $order_id )
						);
						wc_add_notice( __( 'We could not complete your order. Please try again.', 'ff-pod' ), 'error' );
						return array( 'result' => 'failure' );
					}

					/* Re-read so the payload carries the POST-transition status. */
					$fresh = wc_get_order( $order_id );
					ff_pod_queue_event( ff_pod_event_payload( $fresh ? $fresh : $order, 'order_created' ) );

					WC()->cart->empty_cart();
					return array(
						'result'   => 'success',
						'redirect' => $this->get_return_url( $order ),
					);
				}
			}
		}
		$gateways[] = 'WC_Gateway_Exsel_POD';
		return $gateways;
	}
	if ( ff_pod_configured() ) { add_filter( 'woocommerce_payment_gateways', 'ff_pod_register_gateway' ); } // QA H5
}

if ( ! function_exists( 'ff_pod_gateway_ordering' ) ) {
	/**
	 * POD renders LAST among available gateways (strategy Section 4:
	 * prepaid first, POD as the trust fallback). HIDE needs no handling
	 * here -- is_available() already removed it silently.
	 */
	function ff_pod_gateway_ordering( $available ) {
		if ( isset( $available['exsel_pod'] ) ) {
			$pod = $available['exsel_pod'];
			unset( $available['exsel_pod'] );
			$available['exsel_pod'] = $pod;
		}
		return $available;
	}
	if ( ff_pod_configured() ) { add_filter( 'woocommerce_available_payment_gateways', 'ff_pod_gateway_ordering', 99 ); } // QA H5
}

/* ------------------------------------------------------------------ *
 *  4. POD fee (quantized band from the engine; only when POD selected)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_apply_fee' ) ) {
	function ff_pod_apply_fee( $cart ) {
		if ( is_admin() && ! defined( 'DOING_AJAX' ) ) { return; }
		if ( ! ff_pod_enabled() || null === WC()->session ) { return; }
		if ( 'exsel_pod' !== WC()->session->get( 'chosen_payment_method' ) ) { return; }
		$d = ff_pod_eligibility();
		if ( in_array( $d['decision'], array( 'SHOW', 'CONFIRM' ), true )
			&& isset( $d['fee_band']['amount_minor'] )
			&& is_int( $d['fee_band']['amount_minor'] )
			&& $d['fee_band']['amount_minor'] > 0
			&& function_exists( 'ff_money_from_internal_minor' ) ) {
			$fee = ff_money_from_internal_minor( $d['fee_band']['amount_minor'], get_woocommerce_currency() );
			if ( null === $fee ) { return; }
			$cart->add_fee(
				__( 'Pay on Delivery fee', 'ff-pod' ),
				$fee,
				false /* taxability pending counsel (Track P5) -- revisit before launch */
			);
		}
	}
	if ( ff_pod_configured() ) { add_action( 'woocommerce_cart_calculate_fees', 'ff_pod_apply_fee', 20 ); } // QA H5
}

/* ------------------------------------------------------------------ *
 *  5. VAT-ID field (S1.7 -- B2B evidence collector, zero behavior change)
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_vat_field' ) ) {
	function ff_pod_vat_field( $fields ) {
		$fields['billing']['billing_ff_vat_id'] = array(
			'label'    => __( 'VAT ID (business buyers, optional)', 'ff-pod' ),
			'required' => false,
			'class'    => array( 'form-row-wide' ),
			'priority' => 120,
		);
		return $fields;
	}
	/* G7-VAT-REACHABILITY -- 2026-08-11 (integrity harness gate G7).
	 * This file is HASH-PINNED in config/s3_protected_file_hashes.json; the
	 * matching authorization record is under that entry's `authorized_change`.
	 * The re-pin for this edit landed LATE (the change shipped in c6d48fc4 and
	 * the baseline was not moved until the pin failed) -- re-pin in the same
	 * commit as the edit next time.
	 *
	 * The VAT-ID field is strategy 7's ONLY mandated
	 * build, and it is PRE-TREATMENT evidence -- the section-7 reactivation
	 * trigger counts VAT-registered buyers placing repeat orders BEFORE anyone is
	 * exposed to credit terms. Gating it behind ff_pod_configured() meant that on
	 * the recommended PREPAID-ONLY storefront it never rendered, so the evidence
	 * the trigger depends on was never collected. It is an optional, inert text
	 * input: it changes no price, no gateway and no decision, so it carries none
	 * of the risk the POD dark-switch exists to contain.
	 *
	 * FF_VAT_FIELD_DISABLED is an explicit off switch for the day someone wants
	 * one; absence of POD configuration is no longer an accidental one. */
	if ( ! ( defined( 'FF_VAT_FIELD_DISABLED' ) && FF_VAT_FIELD_DISABLED ) ) {
		add_filter( 'woocommerce_checkout_fields', 'ff_pod_vat_field' );
	}
}

if ( ! function_exists( 'ff_pod_save_vat_field' ) ) {
	function ff_pod_save_vat_field( $order_id ) {
		if ( isset( $_POST['billing_ff_vat_id'] ) && '' !== $_POST['billing_ff_vat_id'] ) { // phpcs:ignore WordPress.Security.NonceVerification.Missing -- Woo checkout nonce already verified upstream.
			$order = wc_get_order( $order_id );
			if ( $order ) {
				$order->update_meta_data( '_ff_vat_id', sanitize_text_field( wp_unslash( $_POST['billing_ff_vat_id'] ) ) ); // phpcs:ignore WordPress.Security.NonceVerification.Missing
				$order->save();
			}
		}
	}
	if ( ff_pod_configured() ) { add_action( 'woocommerce_checkout_update_order_meta', 'ff_pod_save_vat_field' ); } // QA H5
}

/* ------------------------------------------------------------------ *
 *  6. Event emission to the engine (order lifecycle -> label pipeline)
 *     Uses Action Scheduler (bundled with WooCommerce) with bounded
 *     retries; falls back to a best-effort inline send if AS is absent.
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_pod_event_payload' ) ) {
	function ff_pod_event_payload( $order, $type, array $extra = array() ) {
		if ( ! function_exists( 'ff_money_to_internal_minor' ) ) { return null; }
		$currency = (string) $order->get_currency();
		$total_minor = ff_money_to_internal_minor( $order->get_total(), $currency );
		if ( null === $total_minor ) { return null; }
		/* Codex QA C3: line items ship with every event so the engine's
		 * per-SKU in-flight counters actually count. */
		$lines = array();
		foreach ( $order->get_items( 'line_item' ) as $item ) {
			$p       = $item->get_product();
			$line_minor = ff_money_to_internal_minor( $item->get_total(), $currency );
			if ( null === $line_minor ) { return null; }
			$lines[] = array(
				'sku'              => $p ? (string) $p->get_sku() : '',
				'product_id'       => (int) $item->get_product_id(),
				'qty'              => (int) $item->get_quantity(),
				'line_total_minor' => $line_minor,
			);
		}
		$user_id = $order->get_customer_id();
		return array_merge( array(
			'schema'     => 'pod-event-v1',
			'event_type' => $type,
			'ts'         => gmdate( 'c' ),
			'order_id'   => (string) $order->get_id(),
			'order_key'  => (string) $order->get_order_key(),
			'status'     => (string) $order->get_status(),
			'gateway'    => (string) $order->get_payment_method(),
			'currency'   => $currency,
			'total_minor'=> $total_minor,
			'country'    => (string) $order->get_billing_country(),
			/* Codex QA C2: the SAME identity fields the eligibility request
			 * carried, so engine.identity_key() resolves the SAME identity for
			 * decisions and lifecycle events (velocity + settled counters). */
			'phone'      => (string) $order->get_billing_phone(),
			'email'      => strtolower( (string) $order->get_billing_email() ),
			'user_id'    => $user_id ? (string) $user_id : null,
			'session_id' => (string) $order->get_order_key(),
			'lines'      => $lines,
			'pod_band'   => (string) $order->get_meta( '_ff_pod_band' ),
			'decision_id'=> (string) $order->get_meta( '_ff_pod_decision_id' ),
			'vat_id_present' => '' !== (string) $order->get_meta( '_ff_vat_id' ),
		), $extra );
	}
}

if ( ! function_exists( 'ff_pod_send_event' ) ) {
	/** Action Scheduler callback. $attempt is 1-based; max 5 with backoff. */
	function ff_pod_send_event( $payload, $attempt = 1 ) {
		if ( ! ff_pod_enabled() ) { return; }
		$resp = ff_pod_signed_post( '/events', $payload, 5 );
		if ( is_wp_error( $resp ) && $attempt < 5 && function_exists( 'as_schedule_single_action' ) ) {
			as_schedule_single_action( time() + ( 60 * pow( 4, $attempt ) ), 'ff_pod_send_event', array( $payload, $attempt + 1 ), 'ff-pod' );
		}
	}
	if ( ff_pod_configured() ) { add_action( 'ff_pod_send_event', 'ff_pod_send_event', 10, 2 ); } // QA H5
}

if ( ! function_exists( 'ff_pod_queue_event' ) ) {
	function ff_pod_queue_event( $payload ) {
		if ( ! is_array( $payload ) || ! $payload ) { return; }
		/* Codex QA H4: event_id is minted ONCE here and rides through every
		 * retry unchanged -- the engine dedupes on it, so Action Scheduler
		 * retries and replayed captures can never double-insert. */
		if ( empty( $payload['event_id'] ) ) {
			$payload['event_id'] = function_exists( 'wp_generate_uuid4' )
				? wp_generate_uuid4()
				: md5( uniqid( 'ffpod', true ) );
		}
		if ( function_exists( 'as_enqueue_async_action' ) ) {
			as_enqueue_async_action( 'ff_pod_send_event', array( $payload, 1 ), 'ff-pod' );
		} else {
			ff_pod_send_event( $payload, 5 ); // inline, no retry chain
		}
	}
}

if ( ! function_exists( 'ff_pod_is_pod_order' ) ) {
	/**
	 * Codex QA R2-2: the POD engine hears about POD orders ONLY.
	 * Emitting every order's lifecycle (a) leaked prepaid completions into the
	 * POD cap ladder (Stripe completion raised T0 -> T1) and (b) shipped
	 * non-POD customer/order data to a service that has no business seeing it.
	 * Data minimisation is a DPIA commitment, not a nicety.
	 */
	function ff_pod_is_pod_order( $order ) {
		return $order && 'exsel_pod' === $order->get_payment_method();
	}
}

/* order_created is emitted from process_payment() (see the gateway above),
 * never from woocommerce_checkout_order_processed -- QA R2-3. */

if ( ! function_exists( 'ff_pod_on_status_change' ) ) {
	function ff_pod_on_status_change( $order_id, $from, $to ) {
		$order = wc_get_order( $order_id );
		/* process_payment changes the initial status before stock handling has
		 * completed. Do not publish that synchronous hook until the exposure
		 * commit marker proves the whole money-path transition succeeded. */
		if ( ff_pod_is_pod_order( $order )
			&& 'yes' === (string) $order->get_meta( '_ff_pod_exposure_committed' ) ) {
			ff_pod_queue_event( ff_pod_event_payload( $order, 'status_changed', array( 'from' => $from, 'to' => $to ) ) );
		}
	}
	if ( ff_pod_configured() ) { add_action( 'woocommerce_order_status_changed', 'ff_pod_on_status_change', 10, 3 ); } // QA H5
}

if ( ! function_exists( 'ff_pod_on_refund' ) ) {
	function ff_pod_on_refund( $order_id, $refund_id ) {
		$order = wc_get_order( $order_id );
		if ( ff_pod_is_pod_order( $order )
			&& 'yes' === (string) $order->get_meta( '_ff_pod_exposure_committed' ) ) {
			ff_pod_queue_event( ff_pod_event_payload( $order, 'refunded', array( 'refund_id' => (string) $refund_id ) ) );
		}
	}
	if ( ff_pod_configured() ) { add_action( 'woocommerce_order_refunded', 'ff_pod_on_refund', 10, 2 ); } // QA H5
}
