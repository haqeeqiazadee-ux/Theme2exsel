<?php
/**
 * ff-amz-prepaid.php -- theme2exsel PREPAID conversion signal (control-arm rail)
 * Task card: prepaid-001 (companion to pod-001 gateway layer and pod-002 /
 * S4.1 assignment layer). Implements the WordPress side of the Unified Payment
 * Strategy v7.5 + Implementation Plan v1.2 (yousell-admin:
 * docs/strategy/cod-risk-module/).
 *
 * WHY THIS FILE EXISTS
 * --------------------
 * pod-001 Codex QA R2-2 correctly narrowed lifecycle emission to POD orders
 * only: prepaid completions were corrupting the POD trust ladder (a Stripe
 * completion moved T0 -> T1 through settled_count()), and shipping non-POD
 * customer data to the POD engine breached data minimisation. That fix is
 * right and NOTHING here reopens it -- ff-amz-pod.php is untouched, its
 * /events stream still carries POD orders only, and this file never writes a
 * POD meta key or posts to a POD endpoint.
 *
 * But that fix left the experiment layer half-wired. S4.1 (pod-002) makes a
 * permanent prepaid-only HOLDOUT the cannibalization control: holdout sessions
 * are deterministically HIDden from POD precisely so their outcomes can be
 * contrasted against the treated arm ("Identifiability" property in
 * POD_INTEGRATION.md -- no provenance, no ITT contrast later). A control arm
 * that emits no outcomes is not a control arm. With POD conversions reaching
 * the engine and prepaid conversions reaching nothing, the contrast has a
 * treated numerator and an empty control denominator: cannibalization becomes
 * UNIDENTIFIABLE and POD ends up justified by its own conversion rate -- the
 * exact error the strategy's experiment layer exists to prevent, failing
 * silently because an absent signal raises no alarm.
 *
 * This file restores the control arm's outcome stream and NOTHING else. It is
 * an outcome tap, not a second gateway: it renders no UI, changes no checkout
 * behaviour, adds no fee, blocks no order, and has no failure mode that can
 * reach a customer (dispatch is queued, never inline on the money path).
 *
 * DPIA COMMITMENT -- THE MINIMAL PAYLOAD IS THE POINT
 * ---------------------------------------------------
 * The control arm needs conversion and contribution. It does not need to know
 * WHO converted. Data minimisation is the reason R2-2 was raised in the first
 * place, so re-opening a prepaid firehose to fix R2-2's side effect would be
 * self-defeating. This file therefore sends, deliberately and exhaustively:
 *
 *   schema, event_id, ts, decision_id (only if one exists), order_id,
 *   order_key, converted, contribution_minor, currency, country,
 *   gateway_class, method_class, vat_id_present
 *
 * and NEVER sends: name, phone, email, billing or shipping address, postcode,
 * IP, user agent, user_id, session id, line items, SKUs, product ids,
 * quantities, coupon codes, or any free-text field. Country is an ISO-3166
 * alpha-2 code (lane-level, not identifying) and both *_class fields are
 * closed low-cardinality vocabularies, so no arbitrary third-party gateway
 * string can leak through them. order_id / order_key are pseudonymous
 * join keys held by the merchant, carried so a later reconciliation can be
 * audited without the engine ever holding an identity.
 *
 * Consequence, stated plainly: the prepaid engine endpoint CANNOT build an
 * identity graph, a velocity counter, or a trust ladder from this stream. It
 * can only count conversions and sum contribution per arm. That is the whole
 * intended capability.
 *
 * CONFIGURATION -- wp-config.php constants ONLY (strategy F11 config
 * discipline; never the options table):
 *   FF_POD_ENABLED / FF_POD_ENGINE_URL / FF_POD_ENGINE_HMAC
 * The SAME three constants that gate ff-amz-pod.php gate this file. It
 * introduces no constant of its own: one experiment, one switch, so the arms
 * can never be half-instrumented (treated arm reporting while the control arm
 * is dark is worse than both being dark -- it produces a confident, wrong
 * cannibalization number instead of an obviously missing one).
 *
 * DARK BY DEFAULT (pod-001 QA H5 -- "dark means dark"): with those constants
 * undefined this file defines functions and registers ZERO hooks. No capture,
 * no emission, no meta writes, nothing customer-visible. Deploying it changes
 * nothing until Track P clearance.
 *
 * ROLLBACK: delete this file, or remove the single file_exists-guarded require
 * from functions.php. Either leaves checkout, the POD layer and the /events
 * stream byte-for-byte unchanged -- this file is purely additive and holds no
 * state anything else reads. The only consequence of rollback is that the
 * control arm stops reporting, which is the status quo ante.
 *
 * House rules honored (verify_amazon_own_build.py): ABSPATH guard, no
 * get_header/get_footer/get_sidebar-family calls, every definition wrapped in
 * a function_exists guard, balanced braces/parens, ASCII only.
 *
 * NOT RUN HERE: php -l (no PHP runtime on the build box). Structural checks
 * only -- on-box lint remains a mandatory pre-flight, as for pod-001.
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/* ------------------------------------------------------------------ *
 *  0. Master switch + transport availability
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_prepaid_configured' ) ) {
	/**
	 * Constants-only check, safe at theme-load time, gating EVERY hook
	 * registration below (QA H5).
	 *
	 * It prefers ff_pod_configured() -- one definition of "configured" -- but
	 * falls back to reading the same three constants directly, deliberately.
	 * Hook registration happens while functions.php is still executing its
	 * require list, so depending on ff_pod_configured() existing would make
	 * this file's behaviour depend on require ORDER: placed above the
	 * ff-amz-pod.php require it would silently register nothing, and a
	 * silently dark control arm is the precise failure this file was built to
	 * prevent. The constants are identical, so the two paths cannot disagree.
	 */
	function ff_prepaid_configured() {
		if ( function_exists( 'ff_pod_configured' ) ) { return ff_pod_configured(); }
		return defined( 'FF_POD_ENABLED' ) && FF_POD_ENABLED
			&& defined( 'FF_POD_ENGINE_URL' ) && FF_POD_ENGINE_URL
			&& defined( 'FF_POD_ENGINE_HMAC' ) && FF_POD_ENGINE_HMAC;
	}
}

if ( ! function_exists( 'ff_prepaid_transport_ready' ) ) {
	/**
	 * Runtime check, evaluated long after every require has run.
	 *
	 * ff_pod_signed_post() is the ONE HMAC path in this theme: same secret,
	 * same X-FF-Signature construction, same hex(hmac_sha256(secret, raw
	 * body)) contract, same WP_Error-not-throw discipline. A second signer
	 * here would be a second thing to get wrong and a second thing to rotate.
	 * If the POD layer is absent (manifest slip, rollback), this file no-ops
	 * SILENTLY -- it must never be the reason a page or an order fails.
	 */
	function ff_prepaid_transport_ready() {
		return ff_prepaid_configured() && function_exists( 'ff_pod_signed_post' );
	}
}

if ( ! function_exists( 'ff_prepaid_is_prepaid_order' ) ) {
	/**
	 * Prepaid == any gateway that is NOT the POD gateway. POD orders have
	 * their own lifecycle path in ff-amz-pod.php and must never be double
	 * counted: an order appearing in both streams would land in the treated
	 * AND the control arm, biasing the contrast in both directions at once.
	 *
	 * Reuses ff_pod_is_pod_order() when present so "is POD" has exactly one
	 * definition; the literal id is only a fallback for the rollback case.
	 */
	function ff_prepaid_is_prepaid_order( $order ) {
		if ( ! $order ) { return false; }
		if ( function_exists( 'ff_pod_is_pod_order' ) ) { return ! ff_pod_is_pod_order( $order ); }
		return 'exsel_pod' !== (string) $order->get_payment_method();
	}
}

/* ------------------------------------------------------------------ *
 *  1. Closed classification vocabularies
 *     Rail family and provider family are the only two facts about the
 *     payment instrument that leave the site. Both map to fixed sets, so
 *     an unrecognised third-party gateway degrades to 'other' rather than
 *     leaking its raw id (bounded cardinality is also what keeps the arm
 *     comparison readable -- 40 gateway ids is not an analysis).
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_prepaid_gateway_class' ) ) {
	/**
	 * RAIL family: how the money moved. card | wallet | bank | other.
	 * Order of tests matters -- bank markers first (stripe_sepa, *_ideal),
	 * then card markers (ppcp-credit-card-gateway is a card rail despite the
	 * PayPal provider prefix), then wallet markers. BNPL (klarna, afterpay,
	 * affirm) deliberately falls to 'other': its economics match neither a
	 * card nor a wallet, and quietly filing it under one of them would
	 * corrupt the per-rail contribution comparison.
	 */
	function ff_prepaid_gateway_class( $method ) {
		$m = strtolower( trim( (string) $method ) );
		if ( '' === $m ) { return 'other'; }

		$exact = array(
			'stripe'               => 'card',
			'woocommerce_payments' => 'card',
			'square_credit_card'   => 'card',
			'bacs'                 => 'bank',
			'cheque'               => 'other',
			'paypal'               => 'wallet',
			'ppec_paypal'          => 'wallet',
			'ppcp-gateway'         => 'wallet',
		);
		if ( isset( $exact[ $m ] ) ) { return $exact[ $m ]; }

		$sets = array(
			/* Short tokens are anchored ('_ach', '_eps') rather than bare: a
			 * three-letter substring test is one obscure gateway id away from
			 * silently misfiling a whole rail, and a misclassified rail is
			 * indistinguishable from a real mix difference between the arms. */
			'bank'   => array( 'sepa', 'ideal', 'sofort', 'bancontact', 'giropay', 'przelewy', 'p24', '_eps', 'multibanco', 'trustly', 'banktransfer', 'bank_transfer', 'bank-transfer', 'directdebit', 'direct_debit', 'becs', '_ach', 'us_bank' ),
			'card'   => array( 'credit-card', 'credit_card', 'creditcard', 'debitcard', 'cardpayment', '_cc', 'card' ),
			'wallet' => array( 'paypal', 'ppcp', 'ppec', 'applepay', 'apple_pay', 'googlepay', 'google_pay', 'wechat', 'alipay', 'venmo', 'cashapp', 'amazon_payments', 'stripe_link' ),
		);
		foreach ( $sets as $class => $tokens ) {
			foreach ( $tokens as $token ) {
				if ( false !== strpos( $m, $token ) ) { return $class; }
			}
		}
		return 'other';
	}
}

if ( ! function_exists( 'ff_prepaid_method_class' ) ) {
	/**
	 * PROVIDER family: who moved the money. Complements gateway_class (the
	 * rail) -- the pair separates "cards convert better than bank transfer"
	 * from "this processor is failing", which a single field cannot. Also a
	 * closed set; unknown providers report 'other', absent gateway (a fully
	 * discounted zero-total order) reports 'none'.
	 */
	function ff_prepaid_method_class( $method ) {
		$m = strtolower( trim( (string) $method ) );
		if ( '' === $m ) { return 'none'; }

		$map = array(
			'stripe'               => 'stripe',
			'woocommerce_payments' => 'woopayments',
			'ppcp'                 => 'paypal',
			'ppec'                 => 'paypal',
			'paypal'               => 'paypal',
			'mollie'               => 'mollie',
			'square'               => 'square',
			'braintree'            => 'braintree',
			'authorize'            => 'authorize_net',
			'adyen'                => 'adyen',
			'checkout_com'         => 'checkout_com',
			'klarna'               => 'klarna',
			'razorpay'             => 'razorpay',
			'payfast'              => 'payfast',
			'bacs'                 => 'bacs',
			'cheque'               => 'cheque',
		);
		foreach ( $map as $token => $class ) {
			if ( false !== strpos( $m, $token ) ) { return $class; }
		}
		return 'other';
	}
}

/* ------------------------------------------------------------------ *
 *  2. decision_id linkage -- the field the whole contrast depends on
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_prepaid_session_decision_id' ) ) {
	/**
	 * Reads the decision id out of the eligibility decision ff-amz-pod.php
	 * cached in the Woo session under 'ff_pod_decision' (read-only -- this
	 * file never writes that key).
	 */
	function ff_prepaid_session_decision_id() {
		if ( ! function_exists( 'WC' ) ) { return ''; }
		$wc = WC();
		if ( ! $wc || ! isset( $wc->session ) || null === $wc->session ) { return ''; }
		$cached = $wc->session->get( 'ff_pod_decision' );
		if ( is_array( $cached ) && isset( $cached['data']['decision_id'] ) ) {
			return (string) $cached['data']['decision_id'];
		}
		return '';
	}
}

if ( ! function_exists( 'ff_prepaid_capture_decision_id' ) ) {
	/**
	 * Copies the session's decision id onto the order at checkout time.
	 *
	 * WHY CAPTURE HERE AND NOT AT CONVERSION: a prepaid order frequently
	 * COMPLETES in a request that has no Woo session at all -- a Stripe
	 * webhook, a PayPal IPN, a bank-transfer order marked paid by an admin
	 * days later, a WP-Cron pass. Reading the session at completion time
	 * therefore succeeds only for synchronous gateways, so the decision_id
	 * would be present for card redirects and missing for exactly the
	 * asynchronous rails -- and the holdout contrast would then be computed
	 * on a non-random subset of the control arm, which is a worse failure
	 * than no data at all because it looks like data. Capturing while the
	 * session is provably alive makes the linkage rail-independent.
	 *
	 * This is NOT a repeat of pod-001 QA R2-3. R2-3 forbade EMITTING a
	 * lifecycle event from woocommerce_checkout_order_processed because that
	 * hook runs BEFORE payment processing, so it recorded exposure for orders
	 * that might never complete. Nothing is emitted here: a session value is
	 * copied to a private meta key, and if the order never completes the meta
	 * simply dies with it, unreported.
	 *
	 * Own meta key (_ff_prepaid_decision_id). Writing POD's key would forge
	 * POD provenance on a prepaid order.
	 */
	function ff_prepaid_capture_decision_id( $order_id ) {
		if ( ! function_exists( 'wc_get_order' ) ) { return; }
		$order = wc_get_order( $order_id );
		if ( ! $order || ! ff_prepaid_is_prepaid_order( $order ) ) { return; }
		if ( '' !== (string) $order->get_meta( '_ff_prepaid_decision_id' ) ) { return; }
		$decision_id = ff_prepaid_session_decision_id();
		if ( '' === $decision_id ) { return; }
		$order->update_meta_data( '_ff_prepaid_decision_id', $decision_id );
		$order->save();
	}
	if ( ff_prepaid_configured() ) { add_action( 'woocommerce_checkout_order_processed', 'ff_prepaid_capture_decision_id', 10, 1 ); } // QA H5
}

if ( ! function_exists( 'ff_prepaid_decision_id' ) ) {
	/**
	 * Resolution order: POD's own key (an order that was scored and then paid
	 * by another rail) -> our checkout capture -> a live session, as a last
	 * resort for synchronous completions that skipped the capture hook (pay
	 * for order, Store API). Returns '' when the session never received a
	 * decision, in which case the field is OMITTED from the payload rather
	 * than sent empty -- absent and unknown must stay distinguishable.
	 *
	 * WITHOUT THIS LINK THE HOLDOUT CONTRAST CANNOT BE COMPUTED. The engine
	 * knows which arm a session was assigned to only through the decision row
	 * that recorded the assignment (pod-002 persists arm, epoch, epsilon and
	 * order value on that row). An unlinked prepaid conversion is a conversion
	 * of unknown arm: it cannot be added to the control numerator, cannot be
	 * excluded from it either, and so silently biases the cannibalization
	 * estimate. The linkage rate is the health metric for this whole rail --
	 * an unlinked share that drifts up means the contrast is quietly rotting.
	 */
	function ff_prepaid_decision_id( $order ) {
		$id = (string) $order->get_meta( '_ff_pod_decision_id' );
		if ( '' !== $id ) { return $id; }
		$id = (string) $order->get_meta( '_ff_prepaid_decision_id' );
		if ( '' !== $id ) { return $id; }
		return ff_prepaid_session_decision_id();
	}
}

/* ------------------------------------------------------------------ *
 *  3. Payload construction
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_prepaid_event_id' ) ) {
	/**
	 * DETERMINISTIC event id, derived from the order -- not a fresh UUID.
	 *
	 * pod-001 mints a random uuid4 because an order legitimately emits many
	 * events; a prepaid conversion is ONE event per order by definition, so
	 * deriving the id from (order_id, order_key) gives the engine a dedupe
	 * axis that survives things a local marker cannot: a restored database, a
	 * wiped meta table, a deliberate replay. That is pod-001 QA R3-2's lesson
	 * (transport dedupe and logical dedupe are different axes and you need
	 * both) applied at construction time instead of retrofitted.
	 *
	 * order_key is included so two sites sharing an engine cannot collide on
	 * sequential order ids. Shaped as a UUID so an endpoint column typed as
	 * UUID accepts it unchanged.
	 */
	function ff_prepaid_event_id( $order ) {
		$seed = 'ff-prepaid-conversion-v1|' . (string) $order->get_id() . '|' . (string) $order->get_order_key();
		$hex  = md5( $seed );
		return substr( $hex, 0, 8 ) . '-' . substr( $hex, 8, 4 ) . '-' . substr( $hex, 12, 4 )
			. '-' . substr( $hex, 16, 4 ) . '-' . substr( $hex, 20, 12 );
	}
}

if ( ! function_exists( 'ff_prepaid_contribution_minor' ) ) {
	/**
	 * Order total minus refunds, in integer minor units, floored at 0.
	 *
	 * Both payment arms use ff-amz-money.php's explicit internal exponent.
	 * HUF is whole forints in the engine; Stripe charges use two decimals and
	 * are converted separately by services/pod-engine/stripe_rail.py.
	 *
	 * Refunds are subtracted as of emission. A refund issued LATER is not
	 * re-reported (no refund event is in this slice's scope), so contribution
	 * is an as-of-conversion figure -- the endpoint reconciles later
	 * adjustments from the merchant side using order_id.
	 */
	function ff_prepaid_contribution_minor( $order ) {
		if ( ! function_exists( 'ff_money_to_internal_minor' ) ) { return null; }
		$currency = $order->get_currency();
		$total = ff_money_to_internal_minor( $order->get_total(), $currency );
		$refunded = ff_money_to_internal_minor( $order->get_total_refunded(), $currency );
		if ( null === $total || null === $refunded ) { return null; }
		return max( 0, $total - $refunded );
	}
}

if ( ! function_exists( 'ff_prepaid_conversion_payload' ) ) {
	/**
	 * The complete wire format. Every field present here is listed in the
	 * DPIA commitment at the top of this file; adding a field to this array
	 * without amending that commitment is a governance defect, not a feature.
	 */
	function ff_prepaid_conversion_payload( $order ) {
		$method = (string) $order->get_payment_method();

		$payload = array(
			'schema'   => 'prepaid-conversion-v1',
			'event_id' => ff_prepaid_event_id( $order ),
			'ts'       => gmdate( 'c' ),
		);

		$decision_id = ff_prepaid_decision_id( $order );
		if ( '' !== $decision_id ) { $payload['decision_id'] = $decision_id; }

		$payload['order_id']           = (string) $order->get_id();
		$payload['order_key']          = (string) $order->get_order_key();
		$payload['converted']          = true;
		$payload['contribution_minor'] = ff_prepaid_contribution_minor( $order );
		$payload['currency']           = (string) $order->get_currency();
		$payload['country']            = (string) $order->get_billing_country();
		$payload['gateway_class']      = ff_prepaid_gateway_class( $method );
		$payload['method_class']       = ff_prepaid_method_class( $method );
		$payload['vat_id_present']     = '' !== (string) $order->get_meta( '_ff_vat_id' );

		return $payload;
	}
}

/* ------------------------------------------------------------------ *
 *  4. Dispatch -- one HMAC path, the POD layer's retry policy
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_prepaid_send_conversion' ) ) {
	/**
	 * Action Scheduler callback. $attempt is 1-based; max 5 with the same
	 * 60 * 4^attempt backoff ladder pod-001 uses, so there is one retry
	 * POLICY to reason about even though there are two queues.
	 *
	 * Why a separate action rather than ff_pod_queue_event(): that helper is
	 * bound to ff_pod_send_event(), which posts to '/events' -- the POD trust
	 * ladder's ingestion endpoint. Routing prepaid conversions there is
	 * literally the R2-2 defect (prepaid traffic entering the POD ladder) and
	 * would in any case be rejected, since /events validates against the
	 * POD event models and 400s on an unknown type, producing a pure retry
	 * storm. Signing stays shared via ff_pod_signed_post(); only the
	 * destination differs, which is the one thing that must differ.
	 */
	function ff_prepaid_send_conversion( $payload, $attempt = 1 ) {
		if ( ! ff_prepaid_transport_ready() ) { return; }
		$resp = ff_pod_signed_post( '/prepaid/conversion', $payload, 5 );
		if ( is_wp_error( $resp ) && $attempt < 5 && function_exists( 'as_schedule_single_action' ) ) {
			as_schedule_single_action(
				time() + ( 60 * pow( 4, $attempt ) ),
				'ff_prepaid_send_conversion',
				array( $payload, $attempt + 1 ),
				'ff-prepaid'
			);
		}
	}
	if ( ff_prepaid_configured() ) { add_action( 'ff_prepaid_send_conversion', 'ff_prepaid_send_conversion', 10, 2 ); } // QA H5
}

if ( ! function_exists( 'ff_prepaid_queue_conversion' ) ) {
	function ff_prepaid_queue_conversion( array $payload ) {
		if ( function_exists( 'as_enqueue_async_action' ) ) {
			as_enqueue_async_action( 'ff_prepaid_send_conversion', array( $payload, 1 ), 'ff-prepaid' );
		} else {
			ff_prepaid_send_conversion( $payload, 5 ); // inline, no retry chain
		}
	}
}

/* ------------------------------------------------------------------ *
 *  5. Emission -- at-most-once locally, exactly-once end to end
 * ------------------------------------------------------------------ */

if ( ! function_exists( 'ff_prepaid_emit_conversion' ) ) {
	/**
	 * Both lifecycle hooks below funnel through here, and both routinely fire
	 * for the same order in the same request. Unguarded, one order would post
	 * several conversions and inflate the CONTROL arm's conversion count --
	 * which biases cannibalization towards "POD adds nothing", the opposite
	 * direction to the treated-arm bias R2-2 fixed, and just as wrong.
	 *
	 * Two independent guards, mirroring the pod-001 R3-2 two-axis lesson:
	 *   local  -- the _ff_prepaid_conversion_sent order marker;
	 *   remote -- the deterministic event_id, which the engine dedupes on.
	 *
	 * Queue BEFORE claiming the marker, deliberately. If the queue call
	 * succeeds and the marker save then fails, the worst case is a duplicate
	 * carrying an identical event_id, which the engine collapses. Claiming
	 * first would make the worst case a permanently LOST control-arm outcome
	 * -- and the entire reason this file exists is that a missing control
	 * outcome is invisible while a duplicate is not.
	 *
	 * Nothing here can fail a customer's order: it runs after payment, all
	 * network I/O is queued, and every exit is a silent return.
	 */
	function ff_prepaid_emit_conversion( $order ) {
		if ( ! $order || ! ff_prepaid_is_prepaid_order( $order ) ) { return; }
		if ( 'yes' === (string) $order->get_meta( '_ff_prepaid_conversion_sent' ) ) { return; }
		if ( ! ff_prepaid_transport_ready() ) { return; }

		$payload = ff_prepaid_conversion_payload( $order );
		if ( null === $payload['contribution_minor'] ) { return; }
		ff_prepaid_queue_conversion( $payload );

		$order->update_meta_data( '_ff_prepaid_conversion_sent', 'yes' );
		$order->save();
	}
}

if ( ! function_exists( 'ff_prepaid_on_payment_complete' ) ) {
	/**
	 * Rail 1: gateways that capture payment programmatically (Stripe, PayPal,
	 * and every gateway calling WC_Order::payment_complete(), including from
	 * a webhook or IPN with no session attached).
	 */
	function ff_prepaid_on_payment_complete( $order_id ) {
		if ( ! function_exists( 'wc_get_order' ) ) { return; }
		ff_prepaid_emit_conversion( wc_get_order( $order_id ) );
	}
	if ( ff_prepaid_configured() ) { add_action( 'woocommerce_payment_complete', 'ff_prepaid_on_payment_complete', 20, 1 ); } // QA H5
}

if ( ! function_exists( 'ff_prepaid_on_status_change' ) ) {
	/**
	 * Rail 2, and NOT redundant with rail 1: offline gateways never call
	 * payment_complete(). A bank transfer (bacs) goes pending -> on-hold and
	 * is moved to processing/completed by hand once the money lands; cheque
	 * behaves the same. On payment_complete alone the entire 'bank' rail
	 * would be structurally absent from the control arm -- not noisy, MISSING
	 * -- so the arms would differ by payment-method mix as well as by
	 * treatment, and the contrast would silently confound the two.
	 *
	 * Paid statuses come from wc_get_is_paid_statuses() so a site that has
	 * filtered them stays consistent with WooCommerce's own definition of
	 * paid; the literal pair is only a fallback.
	 */
	function ff_prepaid_on_status_change( $order_id, $from, $to ) {
		$paid = function_exists( 'wc_get_is_paid_statuses' )
			? (array) wc_get_is_paid_statuses()
			: array( 'processing', 'completed' );
		if ( ! in_array( (string) $to, $paid, true ) ) { return; }
		if ( ! function_exists( 'wc_get_order' ) ) { return; }
		ff_prepaid_emit_conversion( wc_get_order( $order_id ) );
	}
	if ( ff_prepaid_configured() ) { add_action( 'woocommerce_order_status_changed', 'ff_prepaid_on_status_change', 20, 3 ); } // QA H5
}
