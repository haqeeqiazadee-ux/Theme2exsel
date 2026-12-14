<?php
/**
 * Plugin Name: Envision Connect — email blocks
 * Description: Fills the [[env:name]] markers in the Email Template Customizer templates with blocks that depend on the order:
 * progress, bank, refund, note, order_note, invoice. Called from the woocommerce_mail_callback_params filter in envision-store-fixes.php.
 *
 * The template copy lives in the viwec_template posts (built by roadmap/phase2/amazon_own/envision-connect/emails/build_email_templates.py).
 * Nothing here promises a delivery date, tracking number or refund timing: the store records none of them.
 */

defined( 'ABSPATH' ) || exit;

/** Inline styles shared by the blocks, so every email client shows the same thing. */
function envision_email_block_style( $key ) {
	$styles = array(
		'font'  => 'font-family:Helvetica,Arial,sans-serif;',
		'card'  => 'margin:22px 0 0;padding:18px 20px;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;',
		'title' => 'margin:0 0 10px;font-size:16px;line-height:22px;font-weight:700;color:#0f172a;',
		'body'  => 'margin:0;font-size:15px;line-height:24px;color:#334155;',
	);
	return $styles[ $key ] ?? '';
}

/** Amazon-style tracker: Order placed, Payment received, Dispatched, Delivered. $done steps are ticked, the next one is current. */
function envision_email_progress_html( $email_id ) {
	$done_by_email = array(
		'customer_on_hold_order'    => 1,
		'customer_processing_order' => 2,
		'customer_completed_order'  => 3,
	);
	if ( ! isset( $done_by_email[ $email_id ] ) ) {
		return '';
	}
	$done  = $done_by_email[ $email_id ];
	$steps = array( 'Order placed', 'Payment received', 'Dispatched', 'Delivered' );
	$cells = '';
	foreach ( $steps as $i => $label ) {
		$n       = $i + 1;
		$is_done = $n <= $done;
		$is_next = $n === $done + 1;
		// Future steps: #475569 on #e2e8f0 (6.2:1) and on the #f8fafc hero (7.2:1), so 12px labels stay readable.
		$dot_bg  = $is_done ? '#0f766e' : ( $is_next ? '#ffffff' : '#e2e8f0' );
		$dot_bd  = $is_done ? '#0f766e' : ( $is_next ? '#0f766e' : '#e2e8f0' );
		$dot_tx  = $is_done ? '#ffffff' : ( $is_next ? '#0f766e' : '#475569' );
		$text    = $is_done || $is_next ? '#0f172a' : '#475569';
		$mark    = $is_done ? '&#10003;' : (string) $n;
		$cells  .= '<td align="center" valign="top" width="25%" style="' . envision_email_block_style( 'font' ) . 'padding:0 4px;">'
			. '<div style="width:28px;height:28px;line-height:28px;margin:0 auto;border-radius:14px;background:' . $dot_bg . ';border:2px solid ' . $dot_bd . ';color:' . $dot_tx . ';font-size:14px;font-weight:700;text-align:center;">' . $mark . '</div>'
			. '<div style="margin-top:6px;font-size:12px;line-height:16px;color:' . $text . ';' . ( $is_next ? 'font-weight:700;' : '' ) . '">' . esc_html( $label ) . '</div></td>';
	}
	return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:26px 0 0;border-collapse:collapse;"><tr>' . $cells . '</tr></table>';
}

/** The refund this email is about: the latest refund for a partial refund email, everything refunded for a full refund email. */
function envision_email_refund_amount_html( $order, $email ) {
	if ( ! $order instanceof WC_Order ) {
		return '';
	}
	$partial = is_object( $email ) && ! empty( $email->partial_refund );
	$refunds = $order->get_refunds();
	$amount  = ( $partial && $refunds ) ? (float) reset( $refunds )->get_amount() : (float) $order->get_total_refunded();
	return wc_price( $amount, array( 'currency' => $order->get_currency() ) );
}

/** The buyer's note from checkout, when there is one. */
function envision_email_customer_note_html( $order ) {
	if ( ! $order instanceof WC_Order || '' === trim( (string) $order->get_customer_note() ) ) {
		return '';
	}
	return '<div style="' . envision_email_block_style( 'font' ) . 'margin:18px 0 0;padding:12px 16px;background:#f8fafc;border-left:3px solid #0f766e;">'
		. '<p style="margin:0 0 4px;font-size:13px;line-height:18px;font-weight:700;color:#0f172a;">Note on this order</p>'
		. '<p style="' . envision_email_block_style( 'body' ) . '">' . nl2br( esc_html( $order->get_customer_note() ) ) . '</p></div>';
}

/** The note the store added (customer note email), in a highlighted box under the intro. */
function envision_email_order_note_html( $email ) {
	$note = is_object( $email ) && isset( $email->customer_note ) ? (string) $email->customer_note : '';
	if ( '' === trim( $note ) ) {
		return '';
	}
	return '<div style="' . envision_email_block_style( 'font' ) . 'margin:16px 0 0;padding:16px 18px;background:#ffffff;border-left:4px solid #0f766e;border-radius:4px;">'
		. '<div style="' . envision_email_block_style( 'body' ) . 'font-size:16px;color:#0f172a;">' . wpautop( wptexturize( make_clickable( esc_html( $note ) ) ) ) . '</div></div>';
}

/** A button to the printable invoice (VAT invoice once paid, pro forma before), from the envision-vat-invoice mu-plugin. */
function envision_email_invoice_html( $order, $email ) {
	$allowed = array( 'customer_on_hold_order', 'customer_processing_order', 'customer_completed_order', 'customer_invoice' );
	if ( ! class_exists( 'Envision_VAT_Invoice' ) || ! $order instanceof WC_Order || ! is_object( $email ) || ! in_array( $email->id ?? '', $allowed, true ) || ! Envision_VAT_Invoice::linkable( $order ) ) {
		return '';
	}
	$label = Envision_VAT_Invoice::label( $order );
	$url   = Envision_VAT_Invoice::url( $order );
	return '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:22px 0 0;"><tr><td style="' . envision_email_block_style( 'font' ) . 'border:2px solid #162447;border-radius:6px;">'
		. '<a href="' . esc_url( $url ) . '" style="display:inline-block;padding:10px 22px;font-size:15px;line-height:20px;font-weight:700;color:#162447;text-decoration:none;">'
		. esc_html( 'VAT invoice' === $label ? 'Download your VAT invoice' : 'Download your pro forma invoice' ) . '</a></td></tr></table>';
}

/**
 * The customizer takes the refund subject from the full-refund template (17130) even for a partial refund, because
 * WooCommerce fires one subject filter for both. Keep this wording in step with the partial template's title.
 */
add_filter(
	'woocommerce_email_subject_customer_refunded_order',
	static function ( $subject, $order = null, $email = null ) {
		if ( is_object( $email ) && ! empty( $email->partial_refund ) && $order instanceof WC_Order ) {
			return sprintf( 'Partial refund issued for your order #%s', $order->get_order_number() );
		}
		return $subject;
	},
	100,
	3
);

/**
 * Replaces every [[env:name]] marker (with the paragraph TinyMCE wrapped it in) in a rendered email.
 * Returns array( html, filled ) where filled lists the markers that produced a block.
 */
function envision_email_fill_blocks( $html, $order, $email ) {
	$filled = array();
	$clean  = preg_replace_callback(
		// A marker alone in its paragraph replaces the whole paragraph; a marker inside other text is replaced on its own.
		'#<p\b[^>]*>\s*\[\[env:([a-z_]+)\]\]\s*</p>|\[\[env:([a-z_]+)\]\]#i',
		static function ( $m ) use ( $order, $email, &$filled ) {
			$name     = strtolower( isset( $m[2] ) && '' !== $m[2] ? $m[2] : $m[1] );
			$email_id = is_object( $email ) && isset( $email->id ) ? $email->id : '';
			switch ( $name ) {
				case 'progress':
					$block = envision_email_progress_html( $email_id );
					break;
				case 'bank':
					$block = function_exists( 'envision_email_bank_html' ) ? envision_email_bank_html( $order ) : '';
					break;
				case 'refund':
					$block = envision_email_refund_amount_html( $order, $email );
					break;
				case 'note':
					$block = envision_email_customer_note_html( $order );
					break;
				case 'order_note':
					$block = envision_email_order_note_html( $email );
					break;
				case 'invoice':
					$block = envision_email_invoice_html( $order, $email );
					break;
				default:
					$block = '';
			}
			if ( '' !== $block ) {
				$filled[] = $name;
			}
			return $block;
		},
		(string) $html
	);
	return array( null === $clean ? (string) $html : $clean, $filled );
}
