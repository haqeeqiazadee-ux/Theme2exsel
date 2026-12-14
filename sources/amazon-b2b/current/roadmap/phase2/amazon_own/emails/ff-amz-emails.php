<?php
/**
 * ff-amz-emails.php — S3E localized WooCommerce transactional email wiring.
 *
 * SCOPE (per the S3E brief): the 11 WooCommerce core WC_Email_* classes --
 * new order (admin), cancelled order (admin), failed order (admin),
 * customer on-hold order, customer processing order, customer completed
 * order, customer refunded order (full + partial share one template, the
 * real Woo convention), customer invoice, customer note, customer reset
 * password, customer new account. No custom WC_Email subclass or
 * `add_action( 'woocommerce_email', ... )` hook was found anywhere in this
 * repository's theme/plugin PHP at build time (grepped
 * roadmap/phase2/**\/*.php) -- see reports/qa/s3e-email/inventory.json,
 * derivation_state=verified_current_static for that specific negative
 * result, vs derivation_state=unknown for "is this list exhaustive against
 * the LIVE runtime", which is an explicit external gate (no WordPress
 * runtime exists to read woocommerce_email_classes() from).
 *
 * WHAT THIS FILE DOES
 *  1. Loads the email design-token layer + base layout (email-tokens.php,
 *     base-email-layout.php).
 *  2. Redirects WooCommerce's OWN template-locate mechanism
 *     (`woocommerce_locate_template`) from the stock `emails/<name>.php` /
 *     `emails/plain/<name>.php` paths to the files under THIS directory --
 *     the real, supported WooCommerce override convention, just pointed at
 *     roadmap/phase2/amazon_own/emails/ instead of a
 *     `<theme>/woocommerce/emails/` folder (this child theme does not keep a
 *     `woocommerce/` subtree; every other storefront override in this repo
 *     already lives at the theme root, see functions.php's require list).
 *  3. Registers the three C0-APPROVED subject strings (order received /
 *     shipped / refund issued -- microcopy.md, "Transactional email"
 *     section) via the real `woocommerce_email_subject_{id}` filter. The
 *     other 8 subjects have NO approved copy yet: they are derived, neutral,
 *     factual, and explicitly flagged `needs_copy_review` in the inventory
 *     evidence rather than silently presented as locked.
 *  4. Exposes the order/account -> normalized-context adapter
 *     (ff_amz_email_context_from_order / ff_amz_email_context_from_account)
 *     that EVERY template file under emails/*.php and emails/plain/*.php
 *     calls. It reads ONLY real WC_Order / WC_Order_Item_Product /
 *     WC_Order_Refund accessor methods (get_id, get_status, get_currency,
 *     get_items, get_total, get_payment_method_title, get_billing_*,
 *     needs_shipping_address, get_refunds, ...) -- see the method_exists()
 *     guard on every read. It NEVER infers settlement, delivery, refund,
 *     POD approval or fulfilment completion from anything other than these
 *     authoritative fields (the S3E brief's hardest rule); the per-status
 *     copy map below states, per row, exactly which claim each status is
 *     and is not allowed to make.
 *  5. Exposes the section-builder (ff_amz_email_sections_for) and the two
 *     renderers (…_render_sections_html / …_render_sections_plain) shared by
 *     every HTML/plain template pair, so the plain-text alternative is
 *     GENERATED from the same section data the HTML uses, not hand-written
 *     twice (S3E brief item 2's "complete plain-text alternative generator").
 *
 * RESEND / IDEMPOTENCY: 9 of the 11 hooks behind these emails can
 * LEGITIMATELY fire more than once for the same order (e.g. multiple
 * partial refunds, multiple order-status round-trips, an explicit "resend
 * order details" admin action, a customer requesting a second password
 * reset). Only `customer_new_account` is expected to be single-fire outside
 * an explicit resend action. None of this file de-duplicates sends -- that
 * policy belongs to whatever dispatches WC_Email, not to the template layer
 * -- see reports/qa/s3e-email/resend_idempotency.json for the full per-hook
 * table this paragraph summarizes.
 *
 * S3E REVISION-3 (R6/R7, response-S3E.json request_revision=2): the items
 * table, order totals and billing/shipping addresses are now rendered
 * EXACTLY ONCE, by WooCommerce's own canonical hook callbacks
 * (woocommerce_email_order_details / _customer_details, fired by
 * ff_amz_email_woo_extension_html/plain() below) -- ff_amz_email_order_
 * detail_sections() no longer reconstructs that content by hand (R6). The
 * buffered output of ALL THREE hooks is treated as untrusted third-party
 * content and passed through ff_amz_email_sanitize_hook_html/plain() -- the
 * same wp_kses_post()+<img>-strip / sanitize_textarea_field() policy already
 * used for the admin additional_content setting -- before it is concatenated
 * into either email body, for both admin and customer audiences (R7).
 *
 * @package exsel-emails
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

$__ff_amz_emails_dir = __DIR__;
if ( ! function_exists( 'ff_amz_email_tokens' ) ) { require $__ff_amz_emails_dir . '/email-tokens.php'; }
if ( ! function_exists( 'ff_amz_email_layout' ) ) { require $__ff_amz_emails_dir . '/base-email-layout.php'; }

/* ========================================================================
 * 0. Woo email-id -> template-file map (the 11 in-scope emails).
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_registry' ) ) {
	/**
	 * @return array<string,array> keyed by the real WooCommerce email id.
	 *   file       relative "emails/<x>.php" path Woo would already resolve
	 *              via wc_get_template() for this email id -- used for the
	 *              woocommerce_locate_template redirect below.
	 *   audience   'admin' | 'customer'
	 *   copy_state 'approved_locked' (verbatim C0 microcopy.md string) or
	 *              'derived_neutral' (no approved copy exists yet; derived
	 *              strictly from Woo's own field semantics, flagged for
	 *              copy review -- never a guess dressed as a fact).
	 */
	function ff_amz_email_registry() {
		return array(
			'new_order'                => array(
				'class' => 'WC_Email_New_Order', 'file' => 'admin-new-order.php',
				'audience' => 'admin', 'copy_state' => 'derived_neutral',
			),
			'cancelled_order'          => array(
				'class' => 'WC_Email_Cancelled_Order', 'file' => 'admin-cancelled-order.php',
				'audience' => 'admin', 'copy_state' => 'derived_neutral',
			),
			'failed_order'             => array(
				'class' => 'WC_Email_Failed_Order', 'file' => 'admin-failed-order.php',
				'audience' => 'admin', 'copy_state' => 'derived_neutral',
			),
			'customer_on_hold_order'   => array(
				'class' => 'WC_Email_Customer_On_Hold_Order', 'file' => 'customer-on-hold-order.php',
				'audience' => 'customer', 'copy_state' => 'derived_neutral',
			),
			'customer_processing_order' => array(
				'class' => 'WC_Email_Customer_Processing_Order', 'file' => 'customer-processing-order.php',
				'audience' => 'customer', 'copy_state' => 'approved_locked',
			),
			'customer_completed_order' => array(
				'class' => 'WC_Email_Customer_Completed_Order', 'file' => 'customer-completed-order.php',
				'audience' => 'customer', 'copy_state' => 'approved_locked',
			),
			'customer_refunded_order'  => array(
				'class' => 'WC_Email_Customer_Refunded_Order', 'file' => 'customer-refunded-order.php',
				'audience' => 'customer', 'copy_state' => 'approved_locked',
			),
			'customer_invoice'         => array(
				'class' => 'WC_Email_Customer_Invoice', 'file' => 'customer-invoice.php',
				'audience' => 'customer', 'copy_state' => 'derived_neutral',
			),
			'customer_note'            => array(
				'class' => 'WC_Email_Customer_Note', 'file' => 'customer-note.php',
				'audience' => 'customer', 'copy_state' => 'derived_neutral',
			),
			'customer_reset_password'  => array(
				'class' => 'WC_Email_Customer_Reset_Password', 'file' => 'customer-reset-password.php',
				'audience' => 'customer', 'copy_state' => 'derived_neutral',
			),
			'customer_new_account'     => array(
				'class' => 'WC_Email_Customer_New_Account', 'file' => 'customer-new-account.php',
				'audience' => 'customer', 'copy_state' => 'derived_neutral',
			),
		);
	}
}

/* ========================================================================
 * 1. Template-locate redirect + approved subject/heading wiring.
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_locate_template' ) ) {
	function ff_amz_email_locate_template( $template, $template_name, $template_path ) {
		foreach ( ff_amz_email_registry() as $reg ) {
			if ( 'emails/' . $reg['file'] === $template_name ) {
				return __DIR__ . '/' . $reg['file'];
			}
			if ( 'emails/plain/' . $reg['file'] === $template_name ) {
				return __DIR__ . '/plain/' . $reg['file'];
			}
		}
		return $template;
	}
}
if ( function_exists( 'add_filter' ) && ! ( function_exists( 'has_filter' ) && has_filter( 'woocommerce_locate_template', 'ff_amz_email_locate_template' ) ) ) {
	add_filter( 'woocommerce_locate_template', 'ff_amz_email_locate_template', 20, 3 );
}

if ( ! function_exists( 'ff_amz_email_subject_map' ) ) {
	/**
	 * Verbatim subjects from microcopy.md's "Transactional email (subjects +
	 * tone anchors)" section for the three C0-approved rows; {order_number}
	 * is a literal token this function substitutes, matching the brief's own
	 * `{order number}` placeholder notation. The other 8 ids are
	 * intentionally ABSENT from this map -- ff_amz_email_subject_filter()
	 * falls through to Woo's own default subject for any id not listed here,
	 * so an unapproved string is never invented as a "subject override".
	 */
	function ff_amz_email_subject_map() {
		return array(
			'customer_processing_order' => 'We have your order — {order_number}',
			'customer_completed_order'  => 'Your order is on its way — {order_number}',
			'customer_refunded_order'   => 'Your refund for {order_number}',
		);
	}
}

if ( ! function_exists( 'ff_amz_email_subject_filter' ) ) {
	function ff_amz_email_subject_filter( $subject, $order, $email ) {
		$id  = is_object( $email ) && isset( $email->id ) ? $email->id : '';
		$map = ff_amz_email_subject_map();
		if ( ! isset( $map[ $id ] ) ) { return $subject; }
		$number = ( is_object( $order ) && method_exists( $order, 'get_order_number' ) ) ? $order->get_order_number() : '';
		return str_replace( '{order_number}', (string) $number, $map[ $id ] );
	}
}
if ( function_exists( 'add_filter' ) ) {
	foreach ( array_keys( ff_amz_email_subject_map() ) as $__ff_amz_id ) {
		add_filter( 'woocommerce_email_subject_' . $__ff_amz_id, 'ff_amz_email_subject_filter', 20, 3 );
	}
}
unset( $__ff_amz_id, $__ff_amz_emails_dir );

/* ========================================================================
 * 2. Money formatting -- ISO-code-aware, never re-denominated.
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_money' ) ) {
	/**
	 * Formats an amount that is ALREADY in the order's authoritative
	 * currency -- this function performs no conversion, no exponent
	 * re-derivation beyond the currency's own documented decimal digits
	 * (e.g. 0 for JPY/HUF/KRW), and no re-denomination. It exists only to
	 * turn (amount, currency) into a human string; it is not a pricing
	 * engine.
	 */
	function ff_amz_email_money( $amount, $currency ) {
		$currency = strtoupper( (string) $currency );
		$symbols  = array( 'GBP' => '£', 'USD' => '$', 'EUR' => '€', 'CAD' => 'CA$', 'AUD' => 'A$' );
		$zero_decimal = array( 'JPY', 'HUF', 'KRW', 'VND', 'CLP' );
		$decimals = in_array( $currency, $zero_decimal, true ) ? 0 : 2;
		$formatted = number_format( (float) $amount, $decimals );
		if ( isset( $symbols[ $currency ] ) ) {
			return $symbols[ $currency ] . $formatted;
		}
		return $currency . ' ' . $formatted;
	}
}

if ( ! function_exists( 'ff_amz_email_password_reset_url' ) ) {
	/**
	 * Prefers WooCommerce's own wc_lostpassword_url()/add_query_arg() when a
	 * real runtime provides them (the correct, authoritative link). Falls
	 * back to the serving site's /my-account route only when those WP/WC
	 * functions are absent, e.g. in the fixture harness.
	 *
	 * S3E-R3 fix: add_query_arg() (both WordPress' real implementation and
	 * this repo's fixture stub -- see tests/php_harness/render_email.php)
	 * ALREADY percent-encodes every key/value it is given exactly once. Pass
	 * $reset_key/$user_login RAW here -- pre-encoding them with
	 * rawurlencode() before handing them to add_query_arg() double-encodes
	 * any login/key containing '@', '+', a space, or a non-ASCII character
	 * (e.g. '+' -> '%2B' -> '%252B'), which breaks the reset link on
	 * decode. The manual fallback branch below is NOT built with
	 * add_query_arg(), so it still must encode itself exactly once.
	 */
	function ff_amz_email_password_reset_url( $user_login, $reset_key ) {
		if ( '' === (string) $reset_key ) { return ''; }
		if ( function_exists( 'wc_lostpassword_url' ) && function_exists( 'add_query_arg' ) ) {
			return add_query_arg(
				array( 'key' => $reset_key, 'login' => $user_login ),
				wc_lostpassword_url()
			);
		}
		return 'https://' . ff_amz_email_site_host() . '/my-account?reset_key=' . rawurlencode( $reset_key ) . '&login=' . rawurlencode( $user_login );
	}
}

if ( ! function_exists( 'ff_amz_email_account_url' ) ) {
	/**
	 * My-account URL on the serving site. Harness fallback mirrors the live
	 * shape (no wc_get_page_permalink() in the fixture harness).
	 */
	function ff_amz_email_account_url() {
		if ( function_exists( 'wc_get_page_permalink' ) ) {
			$url = (string) wc_get_page_permalink( 'myaccount' );
			if ( '' !== $url ) { return $url; }
		}
		return 'https://' . ff_amz_email_site_host() . '/my-account/';
	}
}

if ( ! function_exists( 'ff_amz_email_support_url' ) ) {
	/**
	 * Founder directive 2026-08-19: every email links support to the store
	 * admin mailbox. Resolved from the serving site's admin_email so each
	 * install stays self-consistent. Primary email rule (2 Dec 2026): the
	 * fallback is never another business's address -- the FF_AMZ_EMAIL_SUPPORT_MAILTO
	 * constant (defined by the fixture harness), else hello@ the serving host.
	 */
	function ff_amz_email_support_url() {
		if ( function_exists( 'get_option' ) ) {
			$mail = (string) get_option( 'admin_email' );
			if ( '' !== $mail ) { return 'mailto:' . $mail; }
		}
		return defined( 'FF_AMZ_EMAIL_SUPPORT_MAILTO' ) ? (string) FF_AMZ_EMAIL_SUPPORT_MAILTO : 'mailto:hello@' . ff_amz_email_site_host();
	}
}

/* ========================================================================
 * 3. Order/account -> normalized-context adapter (authoritative fields only)
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_address_lines' ) ) {
	function ff_amz_email_address_lines( $order, $prefix ) {
		$get = function ( $suffix ) use ( $order, $prefix ) {
			$m = 'get_' . $prefix . '_' . $suffix;
			return method_exists( $order, $m ) ? trim( (string) $order->$m() ) : '';
		};
		return array_values( array_filter( array(
			$get( 'address_1' ),
			$get( 'address_2' ),
			trim( implode( ', ', array_filter( array( $get( 'city' ), $get( 'state' ), $get( 'postcode' ) ) ) ) ),
			$get( 'country' ),
		) ) );
	}
}

if ( ! function_exists( 'ff_amz_email_refunds' ) ) {
	function ff_amz_email_refunds( $order ) {
		$out = array();
		if ( ! method_exists( $order, 'get_refunds' ) ) { return $out; }
		foreach ( (array) $order->get_refunds() as $r ) {
			$out[] = array(
				'amount' => method_exists( $r, 'get_amount' ) ? (float) $r->get_amount() : 0.0,
				'reason' => method_exists( $r, 'get_reason' ) ? (string) $r->get_reason() : '',
			);
		}
		return $out;
	}
}

if ( ! function_exists( 'ff_amz_email_context_from_order' ) ) {
	/**
	 * @param object $order real WC_Order (or a duck-typed harness stub with
	 *                      the same method names, see
	 *                      tests/php_harness/render_email.php).
	 * @param array  $meta  email_key, plus any per-template extras
	 *                      ($partial_refund, $customer_note, ...).
	 * @return array normalized context. 'valid' => false when $order is not
	 *               an object -- callers must check this before rendering,
	 *               so a missing order degrades to an honest blocked state
	 *               rather than a template fatal or an invented order.
	 */
	function ff_amz_email_context_from_order( $order, array $meta = array() ) {
		if ( ! is_object( $order ) ) {
			return array( 'valid' => false, 'reason' => 'no_order_object' );
		}
		$currency = method_exists( $order, 'get_currency' ) ? (string) $order->get_currency() : 'GBP';
		$items    = array();
		if ( method_exists( $order, 'get_items' ) ) {
			foreach ( (array) $order->get_items() as $item ) {
				$items[] = array(
					'name'       => method_exists( $item, 'get_name' ) ? (string) $item->get_name() : '',
					'quantity'   => method_exists( $item, 'get_quantity' ) ? (int) $item->get_quantity() : 0,
					'line_total' => method_exists( $item, 'get_total' ) ? (float) $item->get_total() : 0.0,
				);
			}
		}
		$date_created = null;
		if ( method_exists( $order, 'get_date_created' ) ) {
			$d = $order->get_date_created();
			if ( is_object( $d ) && method_exists( $d, 'date_i18n' ) ) { $date_created = $d->date_i18n( 'j F Y' ); }
		}
		$needs_shipping = method_exists( $order, 'needs_shipping_address' ) ? (bool) $order->needs_shipping_address() : false;

		$ctx = array(
			'valid'                   => true,
			'kind'                    => 'order',
			'order_id'                => method_exists( $order, 'get_id' ) ? (int) $order->get_id() : 0,
			'order_number'            => method_exists( $order, 'get_order_number' ) ? (string) $order->get_order_number() : '',
			'date_created'            => $date_created,
			'status'                  => method_exists( $order, 'get_status' ) ? (string) $order->get_status() : '',
			'currency'                => $currency,
			'items'                   => $items,
			'subtotal'                => method_exists( $order, 'get_subtotal' ) ? (float) $order->get_subtotal() : null,
			'shipping_total'          => method_exists( $order, 'get_shipping_total' ) ? (float) $order->get_shipping_total() : null,
			'tax_total'               => method_exists( $order, 'get_total_tax' ) ? (float) $order->get_total_tax() : null,
			'total'                   => method_exists( $order, 'get_total' ) ? (float) $order->get_total() : null,
			'payment_method_id'       => method_exists( $order, 'get_payment_method' ) ? (string) $order->get_payment_method() : '',
			'payment_method_title'    => method_exists( $order, 'get_payment_method_title' ) ? (string) $order->get_payment_method_title() : '',
			'needs_payment'           => method_exists( $order, 'needs_payment' ) ? (bool) $order->needs_payment() : false,
			// S3E-R1: the authoritative signed WooCommerce order-pay URL
			// (WC_Order::get_checkout_payment_url() -- includes the order key
			// and pay_for_order=true). Never the generic My Exsel URL. Empty
			// when the order object cannot produce one (e.g. missing method).
			'checkout_payment_url'    => method_exists( $order, 'get_checkout_payment_url' ) ? (string) $order->get_checkout_payment_url() : '',
			'billing_name'            => trim(
				( method_exists( $order, 'get_billing_first_name' ) ? $order->get_billing_first_name() : '' ) . ' ' .
				( method_exists( $order, 'get_billing_last_name' ) ? $order->get_billing_last_name() : '' )
			),
			'billing_address_lines'   => ff_amz_email_address_lines( $order, 'billing' ),
			'billing_email'           => method_exists( $order, 'get_billing_email' ) ? (string) $order->get_billing_email() : '',
			'needs_shipping_address'  => $needs_shipping,
			'shipping_address_lines'  => $needs_shipping ? ff_amz_email_address_lines( $order, 'shipping' ) : array(),
			'refunds'                 => ff_amz_email_refunds( $order ),
			'my_exsel_url'            => ff_amz_email_account_url(),
			'support_url'             => ff_amz_email_support_url(),
		);
		return array_merge( $ctx, $meta );
	}
}

if ( ! function_exists( 'ff_amz_email_context_from_account' ) ) {
	/**
	 * Reset-password / new-account templates have no order object in the
	 * real Woo template contract -- they receive $user_login/$reset_key or
	 * $user_login/$user_email/$set_password_url directly. This wraps those
	 * few fields into the same normalized shape the layout/section renderers
	 * expect, so there is exactly one layout call site.
	 */
	function ff_amz_email_context_from_account( array $fields, array $meta = array() ) {
		$ctx = array_merge(
			array(
				'valid'        => true,
				'kind'         => 'account',
				'my_exsel_url' => ff_amz_email_account_url(),
				'support_url'  => ff_amz_email_support_url(),
			),
			$fields
		);
		return array_merge( $ctx, $meta );
	}
}

/* ========================================================================
 * 4. Section builders (per email_key) -- the one place per-status COPY and
 *    the "never infer settlement/fulfilment" rule are decided.
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_order_detail_sections' ) ) {
	/**
	 * S3E-R6: payment-method explanation ONLY. This function used to also
	 * build an items table, an order-totals table and billing/shipping
	 * address blocks by hand -- but every order-bearing template ALSO fires
	 * WooCommerce's own canonical hook contract
	 * (woocommerce_email_order_details -> _order_meta -> _customer_details,
	 * see ff_amz_email_woo_extension_html/plain() below), and Woo's own
	 * core callbacks on those hooks are what actually render items, totals
	 * and addresses in a real store. Reconstructing the same content here
	 * meant every real order email rendered its items/totals/addresses
	 * TWICE. Woo core does not own the payment-method explainer (POD vs.
	 * prepaid wording is this store's own approved copy, S3E brief item 3),
	 * so that is the one thing this function still builds -- items, totals
	 * and addresses now have exactly one renderer: the canonical hook.
	 */
	function ff_amz_email_order_detail_sections( array $ctx ) {
		$s = array();
		if ( '' !== $ctx['payment_method_title'] ) {
			$s[] = array( 'type' => 'payment_line', 'text' => ff_amz_email_payment_line( $ctx ) );
		}
		return $s;
	}
}

if ( ! function_exists( 'ff_amz_email_payment_line' ) ) {
	/**
	 * "payment-method explanation (approved strings; POD email wording ONLY
	 * from approved microcopy and ONLY presenting authoritative order/
	 * payment fields — never inferring settlement/fulfilment)" (S3E brief
	 * item 3). `exsel_pod` is the POD gateway id ff-amz-pod.php registers
	 * (WC_Gateway_Exsel_POD::$id); every other gateway id renders the
	 * generic prepaid explainer, ALSO an approved microcopy.md string
	 * ("Payment methods (checkout)" section). Neither branch invents an
	 * amount or a settlement claim beyond the order's own total/currency.
	 */
	function ff_amz_email_payment_line( array $ctx ) {
		if ( 'exsel_pod' === $ctx['payment_method_id'] ) {
			$amount = ff_amz_email_money( $ctx['total'], $ctx['currency'] );
			return 'Pay on Delivery — pay ' . $amount . ' in ' . $ctx['currency'] . ' when your order arrives.';
		}
		return 'Payment method: ' . $ctx['payment_method_title'] . '.';
	}
}

if ( ! function_exists( 'ff_amz_email_sections_for' ) ) {
	/**
	 * @param string $key one of the 11 registry keys in
	 *                    ff_amz_email_registry(), matching Woo's own email
	 *                    id (e.g. 'customer_processing_order').
	 * @param array  $ctx from ff_amz_email_context_from_order() or
	 *                    …_from_account().
	 * @return array section list consumed by both renderers below.
	 */
	function ff_amz_email_sections_for( $key, array $ctx ) {
		if ( empty( $ctx['valid'] ) ) {
			return array( array( 'type' => 'paragraph', 'text' => 'This email could not be generated: no order or account context was supplied.' ) );
		}

		$order_meta = array();
		if ( 'order' === ( $ctx['kind'] ?? '' ) ) {
			$order_meta[] = array(
				'type'         => 'order_meta',
				'order_number' => $ctx['order_number'],
				'date'         => $ctx['date_created'],
			);
		}

		switch ( $key ) {

			// ---- admin, derived_neutral -------------------------------------
			case 'new_order':
				return array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'New order received' ),
						array( 'type' => 'paragraph', 'text' => 'A new order was placed on ' . ff_amz_email_site_host() . '.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);

			case 'cancelled_order':
				return array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'Order cancelled' ),
						array( 'type' => 'status_chip', 'text' => 'Cancelled', 'tone' => 'danger' ),
						array( 'type' => 'paragraph', 'text' => 'Order ' . $ctx['order_number'] . ' was cancelled.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);

			case 'failed_order':
				return array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'Payment failed' ),
						array( 'type' => 'status_chip', 'text' => 'Payment failed', 'tone' => 'danger' ),
						array( 'type' => 'paragraph', 'text' => 'Payment failed for order ' . $ctx['order_number'] . '. No charge was completed.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);

			// ---- customer, derived_neutral ------------------------------
			case 'customer_on_hold_order':
				// Deliberately DOES NOT say "confirmed" -- on-hold means
				// payment has not yet settled (typical cause: an offline
				// payment method awaiting manual confirmation). Claiming
				// confirmation here would be exactly the inferred-settlement
				// failure mode the brief prohibits.
				return array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'Your order is on hold' ),
						array( 'type' => 'status_chip', 'text' => 'On hold', 'tone' => 'warning' ),
						array( 'type' => 'paragraph', 'text' => 'We have received order ' . $ctx['order_number'] . '. It is on hold pending payment confirmation. We will email you again once that is complete.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);

			// ---- customer, approved_locked (microcopy.md verbatim) ------
			case 'customer_processing_order':
				return array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'We have your order — ' . $ctx['order_number'] ),
						array( 'type' => 'status_chip', 'text' => 'Confirmed', 'tone' => 'success' ),
						array( 'type' => 'paragraph', 'text' => 'Thank you. Your order is confirmed and we will email you when it ships.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);

			case 'customer_completed_order':
				return array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'Your order is on its way — ' . $ctx['order_number'] ),
						array( 'type' => 'status_chip', 'text' => 'Completed', 'tone' => 'success' ),
						// No carrier/date claim: the order object carries no
						// tracking/carrier field in this slice, so none is stated.
						array( 'type' => 'paragraph', 'text' => 'Order ' . $ctx['order_number'] . ' has been completed.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);

			case 'customer_refunded_order':
				// S3E-R4: use the TRIGGERING WC_Order_Refund instance Woo's
				// own WC_Email_Customer_Refunded_Order::trigger() passes as
				// $refund (wired through by the template into
				// $ctx['triggering_refund'], see customer-refunded-order.php),
				// never end($order->get_refunds()) -- with multiple refunds,
				// "last in the array" and "the one that just triggered this
				// send" are NOT the same refund. end() is kept only as an
				// explicit degraded fallback for a caller that has not been
				// updated to pass $refund, never silently preferred over it.
				$partial    = ! empty( $ctx['partial_refund'] );
				$triggering = $ctx['triggering_refund'] ?? null;
				$chosen     = $triggering ? $triggering : ( ! empty( $ctx['refunds'] ) ? end( $ctx['refunds'] ) : null );
				$amount_text = $chosen ? ff_amz_email_money( $chosen['amount'], $ctx['currency'] ) : ff_amz_email_money( $ctx['total'], $ctx['currency'] );
				$intro = $partial
					? 'A partial refund of ' . $amount_text . ' has been issued for order ' . $ctx['order_number'] . '.'
					: 'A refund of ' . $amount_text . ' has been issued for order ' . $ctx['order_number'] . '.';
				$sections = array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'Your refund for ' . $ctx['order_number'] ),
						array( 'type' => 'status_chip', 'text' => $partial ? 'Partially refunded' : 'Refunded', 'tone' => 'success' ),
						array( 'type' => 'paragraph', 'text' => $intro ),
					),
					$order_meta
				);
				// S3E-R5 (privacy): the admin-authored refund reason is NEVER
				// rendered into a CUSTOMER-facing email -- there is no
				// separately governed customer-visible reason field, so it is
				// omitted entirely rather than paraphrased or partially shown.
				// (No admin-facing template in this registry renders a refund
				// reason today; if one is added later it owns this decision
				// independently -- see the S3E-R5 finding.)
				return array_merge( $sections, ff_amz_email_order_detail_sections( $ctx ) );

			// ---- customer, derived_neutral -------------------------------
			case 'customer_invoice':
				$sections = array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'Your order details' ),
						array( 'type' => 'paragraph', 'text' => 'Here are the details of order ' . $ctx['order_number'] . '.' ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);
				// S3E-R1: the CTA renders ONLY when $order->needs_payment() is
				// authoritatively true, and its href is the signed
				// WC_Order::get_checkout_payment_url() (order key +
				// pay_for_order params), never the generic My Exsel URL.
				if ( ! empty( $ctx['needs_payment'] ) && '' !== $ctx['checkout_payment_url'] ) {
					$sections[] = array( 'type' => 'button', 'label' => 'Complete payment', 'href' => $ctx['checkout_payment_url'], 'variant' => 'primary' );
				}
				return $sections;

			case 'customer_note':
				$sections = array_merge(
					array(
						array( 'type' => 'heading', 'text' => 'A note has been added to your order' ),
						array( 'type' => 'paragraph', 'text' => 'A note has been added to order ' . $ctx['order_number'] . ':' ),
						array( 'type' => 'note_quote', 'text' => (string) ( $ctx['customer_note'] ?? '' ) ),
					),
					$order_meta,
					ff_amz_email_order_detail_sections( $ctx )
				);
				return $sections;

			// ---- account-only, derived_neutral ---------------------------
			case 'customer_reset_password':
				$sections = array(
					array( 'type' => 'heading', 'text' => 'Reset your password' ),
					array( 'type' => 'paragraph', 'text' => 'A request to reset the password for the account "' . ( $ctx['user_login'] ?? '' ) . '" has been made.' ),
				);
				if ( ! empty( $ctx['reset_url'] ) ) {
					$sections[] = array( 'type' => 'button', 'label' => 'Reset password', 'href' => $ctx['reset_url'], 'variant' => 'primary' );
				}
				$sections[] = array( 'type' => 'footnote', 'text' => 'If you did not make this request, ignore this email — your password will not change.' );
				return $sections;

			case 'customer_new_account':
				$sections = array(
					array( 'type' => 'heading', 'text' => 'Welcome to ' . ff_amz_email_site_host() ),
					array( 'type' => 'paragraph', 'text' => 'An account has been created for you at ' . ff_amz_email_site_host() . ' using ' . ( $ctx['user_email'] ?? '' ) . '.' ),
				);
				if ( ! empty( $ctx['set_password_url'] ) ) {
					$sections[] = array( 'type' => 'button', 'label' => 'Set your password', 'href' => $ctx['set_password_url'], 'variant' => 'primary' );
				}
				return $sections;

			default:
				return array( array( 'type' => 'paragraph', 'text' => 'Unknown email template.' ) );
		}
	}
}

if ( ! function_exists( 'ff_amz_email_finalize_ctx' ) ) {
	/**
	 * Fills $ctx['subject'] (used for the <title> tag -- the actual delivery
	 * subject line is set independently via ff_amz_email_subject_filter() on
	 * the real WC_Email object) and $ctx['preheader'] (the hidden preview
	 * snippet most clients show next to the subject in an inbox list) from
	 * the section data itself, so neither can drift from what the email body
	 * actually says.
	 */
	function ff_amz_email_finalize_ctx( $key, array $ctx, array $sections ) {
		$subject_map = ff_amz_email_subject_map();
		$heading = '';
		$intro   = '';
		foreach ( $sections as $s ) {
			if ( '' === $heading && 'heading' === $s['type'] ) { $heading = $s['text']; }
			if ( '' === $intro && in_array( $s['type'], array( 'paragraph', 'status_chip' ), true ) ) { $intro = $s['text']; }
		}
		if ( isset( $subject_map[ $key ] ) ) {
			$number = $ctx['order_number'] ?? '';
			$ctx['subject'] = str_replace( '{order_number}', (string) $number, $subject_map[ $key ] );
		} else {
			$ctx['subject'] = '' !== $heading ? $heading : ff_amz_email_site_host();
		}
		$ctx['preheader'] = '' !== $intro ? $intro : $ctx['subject'];
		return $ctx;
	}
}

/* ========================================================================
 * 4b. S3E-R2/R7: the WooCommerce email-extension hook contract + admin
 *     additional_content -- restored for all 9 order-bearing templates,
 *     with buffered hook output sanitized before it reaches the body.
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_sanitize_hook_html' ) ) {
	/**
	 * S3E-R7: the ONE HTML sanitizer applied to every piece of THIRD-PARTY
	 * or store-admin-authored content that reaches an email body --
	 * WooCommerce's own woocommerce_email_order_details/_order_meta/
	 * _customer_details hook callbacks (any fulfilment/tracking/loyalty
	 * plugin can register on these) AND the admin-configured
	 * WC_Email::get_additional_content() setting. wp_kses_post() (WordPress'
	 * own "post content" allow-list -- strips <script>/<style>/<iframe>/
	 * event-handler attributes/javascript: URIs), THEN a hard <img> strip:
	 * this layout's own no-raster-image / no-tracking-pixel invariant
	 * (base-email-layout.php's header) must hold no matter what a
	 * third-party callback echoes or an administrator pastes. Applied
	 * IDENTICALLY for admin and customer audiences -- a hostile/careless
	 * extension does not become trustworthy because the recipient is staff.
	 */
	function ff_amz_email_sanitize_hook_html( $raw ) {
		$raw = trim( (string) $raw );
		if ( '' === $raw ) { return ''; }
		$safe = function_exists( 'wp_kses_post' ) ? wp_kses_post( $raw ) : ff_amz_email_esc( $raw );
		return preg_replace( '#<img\b[^>]*>#i', '', $safe );
	}
}

if ( ! function_exists( 'ff_amz_email_sanitize_hook_plain' ) ) {
	/**
	 * Plain-text counterpart: tags (and <script>/<style> CONTENT) stripped
	 * entirely, never re-interpreted -- same audience-agnostic rule as
	 * ff_amz_email_sanitize_hook_html(). Prefers sanitize_textarea_field()
	 * over sanitize_text_field(): both strip tags, but sanitize_text_field()
	 * additionally COLLAPSES '\r\n\t ' runs to a single space (WordPress'
	 * own _sanitize_text_fields( $str, $keep_newlines = false ) contract),
	 * which would flatten a multi-line hook block (e.g. an items list, one
	 * per line) onto one line. sanitize_textarea_field() passes
	 * $keep_newlines = true and is exactly WordPress' own function for
	 * multi-line admin-authored content (WooCommerce's own additional_content
	 * setting is a <textarea>) -- it is not a stronger sanitizer, only a
	 * newline-preserving one.
	 */
	function ff_amz_email_sanitize_hook_plain( $raw ) {
		$raw = trim( (string) $raw );
		if ( '' === $raw ) { return ''; }
		if ( function_exists( 'sanitize_textarea_field' ) ) { return sanitize_textarea_field( $raw ); }
		if ( function_exists( 'sanitize_text_field' ) ) { return sanitize_text_field( $raw ); }
		return trim( strip_tags( $raw ) );
	}
}

if ( ! function_exists( 'ff_amz_email_additional_content_html' ) ) {
	/** Safely renders the store's admin-configured
	 *  WC_Email::get_additional_content() into the HTML body via
	 *  ff_amz_email_sanitize_hook_html() -- admin input is trusted for
	 *  WORDING only, never for introducing markup/execution/a remote-asset
	 *  request. */
	function ff_amz_email_additional_content_html( $email ) {
		if ( ! is_object( $email ) || ! method_exists( $email, 'get_additional_content' ) ) { return ''; }
		$safe = ff_amz_email_sanitize_hook_html( $email->get_additional_content() );
		if ( '' === $safe ) { return ''; }
		$t = ff_amz_email_tokens();
		return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:16px 0 0 0;"><tr><td style="border-top:1px solid ' . $t['line'] . ';padding-top:14px;font-family:' . $t['font'] . ';font-size:13px;line-height:20px;color:' . $t['muted'] . ';">' . nl2br( $safe ) . '</td></tr></table>';
	}
}

if ( ! function_exists( 'ff_amz_email_additional_content_plain' ) ) {
	/** Plain-text counterpart, via ff_amz_email_sanitize_hook_plain(). */
	function ff_amz_email_additional_content_plain( $email ) {
		if ( ! is_object( $email ) || ! method_exists( $email, 'get_additional_content' ) ) { return ''; }
		$safe = ff_amz_email_sanitize_hook_plain( $email->get_additional_content() );
		if ( '' === $safe ) { return ''; }
		return "\n" . $safe . "\n";
	}
}

if ( ! function_exists( 'ff_amz_email_woo_extension_html' ) ) {
	/**
	 * Fires WooCommerce's standard email-extension hook contract in Woo's own
	 * canonical order -- woocommerce_email_order_details ->
	 * woocommerce_email_order_meta -> woocommerce_email_customer_details --
	 * with the REAL argument shape ($order, $sent_to_admin, $plain_text,
	 * $email) every third-party plugin hooking these actions expects
	 * (fulfilment/tracking add-ons, fee/tax plugins, loyalty points, ...).
	 * Since S3E-R6, this IS the single source of the items table, order
	 * totals and billing/shipping addresses in the rendered email --
	 * WooCommerce's own core callbacks on woocommerce_email_order_details/
	 * _customer_details render that content; this file no longer
	 * reconstructs it.
	 *
	 * S3E-R7: the buffered hook output is UNTRUSTED third-party content --
	 * any registered callback can echo arbitrary markup -- so it is run
	 * through ff_amz_email_sanitize_hook_html() BEFORE being concatenated
	 * with anything else, exactly like the admin additional_content setting
	 * below. Callbacks are expected to echo (the real WordPress do_action()
	 * contract), so output is buffered via ob_start()/ob_get_clean() first.
	 */
	function ff_amz_email_woo_extension_html( $order, $email, $sent_to_admin, $plain_text ) {
		$hooked = '';
		if ( function_exists( 'do_action' ) ) {
			ob_start();
			do_action( 'woocommerce_email_order_details', $order, $sent_to_admin, $plain_text, $email );
			do_action( 'woocommerce_email_order_meta', $order, $sent_to_admin, $plain_text, $email );
			do_action( 'woocommerce_email_customer_details', $order, $sent_to_admin, $plain_text, $email );
			$hooked = (string) ob_get_clean();
		}
		$hooked = ff_amz_email_sanitize_hook_html( $hooked );
		return $hooked . ff_amz_email_additional_content_html( $email );
	}
}

if ( ! function_exists( 'ff_amz_email_woo_extension_plain' ) ) {
	/** Plain-text counterpart of ff_amz_email_woo_extension_html() -- same
	 *  three hooks, same canonical order, same real argument shape, same
	 *  S3E-R7 sanitize-before-concatenate rule via
	 *  ff_amz_email_sanitize_hook_plain(). */
	function ff_amz_email_woo_extension_plain( $order, $email, $sent_to_admin, $plain_text ) {
		$hooked = '';
		if ( function_exists( 'do_action' ) ) {
			ob_start();
			do_action( 'woocommerce_email_order_details', $order, $sent_to_admin, $plain_text, $email );
			do_action( 'woocommerce_email_order_meta', $order, $sent_to_admin, $plain_text, $email );
			do_action( 'woocommerce_email_customer_details', $order, $sent_to_admin, $plain_text, $email );
			$hooked = (string) ob_get_clean();
		}
		$hooked = ff_amz_email_sanitize_hook_plain( $hooked );
		return $hooked . ff_amz_email_additional_content_plain( $email );
	}
}

/* ========================================================================
 * 5. Renderers -- HTML and plain-text FROM THE SAME section data.
 * ===================================================================== */

if ( ! function_exists( 'ff_amz_email_render_sections_html' ) ) {
	function ff_amz_email_render_sections_html( array $sections ) {
		$t = ff_amz_email_tokens();
		$tone_colors = array( 'success' => $t['green'], 'warning' => $t['muted'], 'danger' => $t['red'], 'neutral' => $t['muted'] );
		$out = '';
		foreach ( $sections as $s ) {
			switch ( $s['type'] ) {
				case 'heading':
					$out .= '<h1 style="margin:0 0 12px 0;font-family:' . $t['font'] . ';font-size:22px;line-height:28px;font-weight:800;color:' . $t['ink'] . ';letter-spacing:-0.01em;">' . ff_amz_email_esc( $s['text'] ) . '</h1>';
					break;
				case 'paragraph':
					$out .= '<p style="margin:0 0 16px 0;font-family:' . $t['font'] . ';font-size:15px;line-height:22px;color:' . $t['ink'] . ';">' . ff_amz_email_esc( $s['text'] ) . '</p>';
					break;
				case 'status_chip':
					$color = $tone_colors[ $s['tone'] ] ?? $t['muted'];
					$out .= '<p style="margin:0 0 16px 0;"><span style="display:inline-block;font-family:' . $t['font'] . ';font-size:12px;font-weight:800;letter-spacing:0.02em;text-transform:uppercase;color:' . $color . ';border:1px solid ' . $color . ';border-radius:99px;padding:4px 10px;">' . ff_amz_email_esc( $s['text'] ) . '</span></p>';
					break;
				case 'order_meta':
					$date = $s['date'] ? ' &middot; ' . ff_amz_email_esc( $s['date'] ) : '';
					$out .= '<p style="margin:0 0 16px 0;font-family:' . $t['font'] . ';font-size:13px;color:' . $t['muted'] . ';">Order #' . ff_amz_email_esc( $s['order_number'] ) . $date . '</p>';
					break;
				case 'payment_line':
					$out .= '<p style="margin:0 0 16px 0;font-family:' . $t['font'] . ';font-size:13px;color:' . $t['muted'] . ';">' . ff_amz_email_esc( $s['text'] ) . '</p>';
					break;
				case 'note_quote':
					$out .= '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:0 0 16px 0;"><tr><td style="border-left:3px solid ' . $t['gold'] . ';background-color:' . $t['ground'] . ';padding:12px 14px;font-family:' . $t['font'] . ';font-size:14px;color:' . $t['ink'] . ';">' . nl2br( ff_amz_email_esc( $s['text'] ) ) . '</td></tr></table>';
					break;
				case 'button':
					$out .= '<div style="margin:8px 0 20px 0;">' . ff_amz_email_button( $s['href'], ff_amz_email_esc( $s['label'] ), $s['variant'] ) . '</div>';
					break;
				case 'footnote':
					$out .= '<p style="margin:0 0 8px 0;font-family:' . $t['font'] . ';font-size:12px;color:' . $t['muted'] . ';">' . ff_amz_email_esc( $s['text'] ) . '</p>';
					break;
			}
		}
		return $out;
	}
}

if ( ! function_exists( 'ff_amz_email_render_sections_plain' ) ) {
	function ff_amz_email_render_sections_plain( array $sections ) {
		$lines = array();
		foreach ( $sections as $s ) {
			switch ( $s['type'] ) {
				case 'heading':
					$lines[] = strtoupper( $s['text'] );
					$lines[] = str_repeat( '=', min( 60, strlen( $s['text'] ) ) );
					$lines[] = '';
					break;
				case 'paragraph':
				case 'payment_line':
				case 'footnote':
					$lines[] = $s['text'];
					$lines[] = '';
					break;
				case 'status_chip':
					$lines[] = 'Status: ' . $s['text'];
					$lines[] = '';
					break;
				case 'order_meta':
					$lines[] = 'Order #' . $s['order_number'] . ( $s['date'] ? ' — ' . $s['date'] : '' );
					$lines[] = '';
					break;
				case 'note_quote':
					$lines[] = '"' . $s['text'] . '"';
					$lines[] = '';
					break;
				case 'button':
					$lines[] = $s['label'] . ': ' . $s['href'];
					$lines[] = '';
					break;
			}
		}
		return implode( "\n", $lines );
	}
}
