<?php
/**
 * yousell.online data-report delivery bridge (2026-10-28). Run by scripts/oneshot/yousell_e5_fulfil.py:
 *   wp eval-file e5_orders.php <payload.json>
 * payload.mode:
 *   list     paid orders (status processing) holding a data package (_ys_class A or B) not yet claimed;
 *   claim    mark one order item as running (stops a second worker picking it up);
 *   deliver  email the report with its attachments, note the order, mark the item done, complete the order when
 *            every item is done and none needs a person;
 *   hold     email the buyer what is missing, note the order, mark the item held, alert the shop inbox;
 *   reset    clear an item's state (operator use, after fixing a held order).
 * Echoes one JSON object. Writes nothing in list mode.
 */

$d    = json_decode( file_get_contents( $args[0] ), true );
$mode = $d['mode'];
$out  = array( 'mode' => $mode, 'ok' => true );

if ( ! function_exists( 'ys_item_key' ) ) {
function ys_item_key( $item ) {
	$pid = $item->get_product_id();
	return array( (string) get_post_meta( $pid, '_ys_key', true ), (string) get_post_meta( $pid, '_ys_class', true ) );
}

function ys_mail( $to, $subject, $html, $files = array() ) {
	$headers = array( 'Content-Type: text/html; charset=UTF-8', 'From: YouSell.Online <reports@yousell.online>',
		'Reply-To: YouSell.Online <admin@yousell.online>' );
	return wp_mail( $to, $subject, $html, $headers, $files );
}
}

if ( 'list' === $mode ) {
	$orders = wc_get_orders( array( 'status' => array( 'processing' ), 'limit' => 50, 'orderby' => 'date', 'order' => 'ASC' ) );
	if ( ! empty( $d['order_id'] ) ) {
		$one    = wc_get_order( (int) $d['order_id'] );
		$orders = $one ? array( $one ) : array();
	}
	$out['orders'] = array();
	foreach ( $orders as $o ) {
		if ( ! $o->is_paid() || ! $o->get_date_paid() ) { continue; }
        if ( function_exists( 'ys_order_start_due' ) && ! ys_order_start_due( $o ) ) { continue; }
		$items = array();
		foreach ( $o->get_items() as $item_id => $item ) {
			list( $key, $cls ) = ys_item_key( $item );
			if ( '' === $key ) {
				continue;
			}
			$state   = (string) $o->get_meta( '_ys_fulfil_' . $key );
            if ( empty( $d['read_only'] ) && 'running' === $state && (int) $o->get_meta( '_ys_fulfil_' . $key . '_at_unix' ) < time() - 35 * MINUTE_IN_SECONDS ) {
                $o->delete_meta_data( '_ys_fulfil_' . $key ); $o->save(); $state = '';
            }
            $structured = null; $input_error = '';
            if ( $item->get_meta( '_ys_intake_ref' ) ) {
                try {
                    if ( (int) $item->get_meta( '_ys_intake_owner' ) !== (int) $o->get_customer_id() ) { throw new Exception( 'Input ownership mismatch.' ); }
                    $entry = ys_intake_load( (string) $item->get_meta( '_ys_intake_ref' ), (int) $o->get_customer_id(), $key );
                    $structured = $entry['data'];
                } catch ( Exception $e ) { $input_error = 'Your secure report inputs are unavailable. Please contact us to upload them again.'; }
            }
            $weekly = null;
            if ( 'wholesale-block' === $key && 'done' === $state ) {
                $schedule = (array) $o->get_meta( '_ys_wholesale_schedule' );
                foreach ( $schedule as $index => $checkpoint ) {
                    if ( empty( $d['read_only'] ) && 'running' === $checkpoint['state'] && (int) $o->get_meta( '_ys_fulfil_wholesale-block_week_' . $index . '_at_unix' ) < time() - 35 * MINUTE_IN_SECONDS ) {
                        $checkpoint['state'] = 'pending'; $schedule[$index] = $checkpoint;
                        $o->delete_meta_data( '_ys_fulfil_wholesale-block_week_' . $index ); $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); $o->save();
                    }
                    if ( in_array( $checkpoint['state'], array( 'pending', 'email_pending' ), true ) && (int) $checkpoint['due'] <= time() ) { $weekly = $index; break; }
                }
                if ( null !== $weekly ) { $state = 'email_pending' === $schedule[$weekly]['state'] ? 'email_pending' : ''; }
            }
            $finish = null === $weekly && 'wholesale-block' === $key && 'done' === $state && $o->get_meta( '_ys_wholesale_started' ) && time() >= (int) $o->get_meta( '_ys_wholesale_started' ) + 30 * DAY_IN_SECONDS;
            if ( $finish ) { $state = ''; }
			$items[] = array( 'item_id' => $item_id, 'key' => $key, 'cls' => $cls, 'name' => $item->get_name(), 'state' => $state, 'inputs_note' => (string) $item->get_meta( '_ys_search_note' ), 'workflow_inputs' => $structured, 'input_error' => $input_error, 'weekly' => $weekly, 'finish_service' => $finish, 'monitor_identifiers' => 'wholesale-block' === $key ? json_decode( (string) $o->get_meta( '_ys_wholesale_monitored' ), true ) : null );
		}
		if ( ! $items ) {
			continue;
		}
        if ( empty( $d['read_only'] ) && 'processing' === $o->get_status() && function_exists( 'ys_order_support_open' ) && ! ys_order_support_open( $o ) ) {
            $o->update_status( 'completed', 'All report deliveries and included service obligations are complete.' );
            continue;
        }
		$out['orders'][] = array( 'id' => $o->get_id(), 'number' => $o->get_order_number(), 'status' => $o->get_status(),
			'email' => $o->get_billing_email(), 'first_name' => $o->get_billing_first_name(), 'note' => $o->get_customer_note(),
			'paid' => $o->get_date_paid() ? $o->get_date_paid()->date( 'c' ) : null, 'items' => $items );
	}
	echo wp_json_encode( $out );
	return;
}

/* Free profit passport requests (queued by the mu-plugin from the Contact Form 7 form). */
if ( in_array( $mode, array( 'requests', 'request_claim', 'request_release', 'request_deliver', 'request_hold', 'request_spam' ), true ) ) {
	$queue = (array) get_option( 'ys_passport_queue', array() );
	if ( 'requests' === $mode ) {
		$out['requests'] = array_values( array_filter( $queue, function ( $r ) { return 'new' === $r['state']; } ) );
		echo wp_json_encode( $out );
		return;
	}
	$hit = null;
	foreach ( $queue as $i => $r ) {
		if ( $r['id'] === $d['id'] ) {
			$hit = $i;
		}
	}
	if ( null === $hit ) {
		echo wp_json_encode( array( 'mode' => $mode, 'ok' => false, 'error' => 'request not found' ) );
		return;
	}
	$r  = $queue[ $hit ];
	$to = ! empty( $d['to'] ) ? $d['to'] : $r['email'];
	if ( 'request_claim' === $mode ) {
		$out['ok'] = 'new' === $r['state'];
		$queue[ $hit ]['state'] = $out['ok'] ? 'running' : $r['state'];
	} elseif ( 'request_spam' === $mode ) {
		$queue[ $hit ]['state'] = 'spam';   // not from the form: no mail to anyone (2026-11-14)
		$out['ok']              = true;
	} elseif ( 'request_release' === $mode ) {
		$queue[ $hit ]['state'] = 'new'; // Keepa was short of tokens; the next pass retries
	} elseif ( 'request_deliver' === $mode ) {
		$out['sent'] = (bool) ys_mail( $to, $d['subject'], $d['html'], (array) $d['files'] );
		$queue[ $hit ]['state'] = $out['sent'] ? 'done' : 'manual';
		foreach ( (array) $d['files'] as $f ) {
			if ( is_file( $f ) ) {
				wp_delete_file( $f );
			}
		}
	} else {
		$queue[ $hit ]['state'] = 'manual';
		$out['buyer_mailed'] = ! empty( $d['customer_html'] ) ? (bool) ys_mail( $to, $d['customer_subject'], $d['customer_html'] ) : false;
		$out['shop_mailed']  = (bool) ys_mail( 'admin@yousell.online', 'Free passport needs a person',
			'<p>' . esc_html( $d['reason'] ) . '</p><p>Request ' . esc_html( $r['id'] ) . ' from ' . esc_html( $r['email'] ) . '.</p>' );
	}
	$queue[ $hit ]['at_done'] = gmdate( 'c' );
	update_option( 'ys_passport_queue', $queue, false );
	echo wp_json_encode( $out );
	return;
}

$o = wc_get_order( (int) $d['order_id'] );
if ( ! $o ) {
	echo wp_json_encode( array( 'mode' => $mode, 'ok' => false, 'error' => 'order not found' ) );
	return;
}
if ( in_array( $mode, array( 'claim', 'deliver', 'resend' ), true ) && ( ! $o->is_paid() || ! $o->get_date_paid() ) ) {
 echo wp_json_encode( array( 'mode' => $mode, 'ok' => false, 'error' => 'Payment required' ) ); return;
}
$meta = '_ys_fulfil_' . $d['key'];
if ( in_array( $mode, array( 'claim', 'deliver', 'resend' ), true ) && function_exists( 'ys_order_start_due' ) && ! ys_order_start_due( $o ) ) {
    echo wp_json_encode( array( 'mode' => $mode, 'ok' => false, 'error' => 'The requested service start date has not arrived.' ) ); return;
}
$weekly = isset( $d['weekly'] ) && null !== $d['weekly'] ? (int) $d['weekly'] : null;
if ( null !== $weekly ) {
    $schedule = (array) $o->get_meta( '_ys_wholesale_schedule' );
    if ( 'wholesale-block' !== $d['key'] || ! isset( $schedule[$weekly] ) || (int) $schedule[$weekly]['due'] > time() || ! in_array( $schedule[$weekly]['state'], 'reset' === $mode ? array( 'pending', 'running', 'held', 'email_pending' ) : array( 'pending', 'running', 'email_pending' ), true ) ) { echo wp_json_encode( array( 'mode' => $mode, 'ok' => false, 'error' => 'Invalid or completed checkpoint' ) ); return; }
    $meta .= '_week_' . $weekly;
}
if ( 'resend' === $mode ) {
    if ( 'email_pending' !== $o->get_meta( $meta ) ) { echo wp_json_encode( array( 'mode' => 'resend', 'ok' => false, 'error' => 'No pending email' ) ); return; }
    $report_key = $d['key'] . ( null !== $weekly ? '-week-' . ( $weekly + 1 ) : '' );
    $reports = ys_order_reports( $o ); $report = $reports[$report_key] ?? array();
    if ( ! preg_match( '/^[a-f0-9]{32}\.xlsx$/D', $report['file'] ?? '' ) ) { throw new Exception( 'No saved report for email retry.' ); }
    $source = ys_report_directory() . '/' . $report['file'];
    $staged = dirname( rtrim( ABSPATH, '/' ), 3 ) . '/ys_e5/reports/' . bin2hex( random_bytes( 12 ) ) . '.xlsx';
    if ( ! is_file( $source ) || ! copy( $source, $staged ) ) { throw new Exception( 'Could not stage the saved report for retry.' ); }
    chmod( $staged, 0600 ); $d['files'] = array( $staged ); $d['subject'] = $report['title']; $d['html'] = $report['html']; $mode = 'deliver';
}

if ( 'claim' === $mode ) {
	$state = (string) $o->get_meta( $meta );
	if ( '' !== $state && empty( $d['force'] ) ) {
		$out['ok']    = false;
		$out['error'] = "already $state";
	} else {
		$o->update_meta_data( $meta, 'running' );
        if ( null !== $weekly ) { $schedule[$weekly]['state'] = 'running'; $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
		$o->update_meta_data( $meta . '_at', gmdate( 'c' ) );
        $o->update_meta_data( $meta . '_at_unix', time() );
		$o->save();
	}
} elseif ( 'deliver' === $mode ) {
    // Frozen at the first delivery (saved before the email, so an email retry keeps it); never overwritten.
    if ( 'wholesale-block' === $d['key'] && null === $weekly && isset( $d['monitor'] ) && is_array( $d['monitor'] ) && '' === (string) $o->get_meta( '_ys_wholesale_monitored' ) ) {
        $o->update_meta_data( '_ys_wholesale_monitored', wp_json_encode( array_values( array_map( 'strval', array_slice( $d['monitor'], 0, 20 ) ) ) ) );
        $o->save();
    }
    // Account copies live outside public_html and are served only by the owner/payment-checked handler.
    if ( function_exists( 'ys_report_directory' ) && ! empty( $d['files'][0] ) ) {
        $source = realpath( $d['files'][0] );
        $allowed = realpath( dirname( rtrim( ABSPATH, '/' ), 3 ) . '/ys_e5/reports' );
        if ( ! $source || ! $allowed || strpos( $source, $allowed . DIRECTORY_SEPARATOR ) !== 0 || strtolower( pathinfo( $source, PATHINFO_EXTENSION ) ) !== 'xlsx' ) { throw new Exception( 'Invalid report source' ); }
        $dir = ys_report_directory();
        if ( ! is_dir( $dir ) && ! mkdir( $dir, 0700, true ) ) { throw new Exception( 'Private report storage unavailable' ); }
        $file = bin2hex( random_bytes( 16 ) ) . '.xlsx';
        if ( ! copy( $source, $dir . '/' . $file ) ) { throw new Exception( 'Private report copy failed' ); }
        chmod( $dir . '/' . $file, 0600 );
        $reports = ys_order_reports( $o );
        $report_key = $d['key'] . ( null !== $weekly ? '-week-' . ( $weekly + 1 ) : '' );
        $old_file = $reports[$report_key]['file'] ?? '';
        $reports[$report_key] = array( 'title' => sanitize_text_field( $d['subject'] ), 'html' => wp_kses_post( $d['html'] ), 'file' => $file );
        $o->update_meta_data( '_ys_reports', $reports ); $o->save();
        if ( preg_match( '/^[a-f0-9]{32}\.xlsx$/D', $old_file ) ) { wp_delete_file( $dir . '/' . $old_file ); }
    }
	$sent = ys_mail( $d['to'] ? $d['to'] : $o->get_billing_email(), $d['subject'], $d['html'], (array) $d['files'] );
	$out['sent'] = (bool) $sent;
	if ( $sent ) {
		$o->update_meta_data( $meta, 'done' );
        if ( 'wholesale-block' === $d['key'] ) {
            if ( null === $weekly && ! $o->get_meta( '_ys_wholesale_schedule' ) ) {
                $schedule = array();
                for ( $week = 1; $week <= 4; $week++ ) { $schedule[] = array( 'due' => time() + 7 * $week * DAY_IN_SECONDS, 'state' => 'pending' ); }
                $o->update_meta_data( '_ys_wholesale_started', time() );
                $o->update_meta_data( '_ys_wholesale_schedule', $schedule );
            } elseif ( null !== $weekly ) { $schedule[$weekly]['state'] = 'done'; $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
        }
		$o->update_meta_data( $meta . '_at', gmdate( 'c' ) );
		$o->add_order_note( 'Data report emailed automatically: ' . $d['subject'] );
		$open = function_exists( 'ys_order_support_open' ) ? ys_order_support_open( $o ) : true;
		$o->save();
		if ( ! $open && ! empty( $d['complete'] ) ) {
			$o->update_status( 'completed', 'Every data report has been delivered.' );
		}
		$out['completed'] = ! $open && ! empty( $d['complete'] );
	} else {
        $tries = (int) $o->get_meta( $meta . '_mail_tries' ) + 1;
        $o->update_meta_data( $meta . '_mail_tries', $tries );
        $o->update_meta_data( $meta, $tries < 3 ? 'email_pending' : 'held' );
        if ( null !== $weekly ) { $schedule[$weekly]['state'] = $tries < 3 ? 'email_pending' : 'held'; $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
		$o->add_order_note( $tries < 3 ? 'Email delivery failed; the saved report will be retried without repeating product research.' : 'Email delivery failed three times. The paid report remains available in the customer account; operator follow-up required.' );
		$o->save();
		$out['ok'] = false;
	}
	foreach ( (array) $d['files'] as $f ) {
		if ( empty( $d['keep_files'] ) && is_file( $f ) ) {
			wp_delete_file( $f ); // the emailed copy is the delivery; the worker keeps its own copy
		}
	}
} elseif ( 'hold' === $mode ) {
	$o->update_meta_data( $meta, 'held' );
    if ( null !== $weekly ) { $schedule[$weekly]['state'] = 'held'; $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
	$o->update_meta_data( $meta . '_at', gmdate( 'c' ) );
	$o->add_order_note( 'Data report on hold: ' . $d['reason'] );
	$o->save();
	$out['buyer_mailed'] = ! empty( $d['customer_html'] ) ? (bool) ys_mail( $d['to'] ? $d['to'] : $o->get_billing_email(),
		$d['customer_subject'], $d['customer_html'] ) : false;
	$out['shop_mailed']  = (bool) ys_mail( 'admin@yousell.online', 'Data report on hold: order #' . $o->get_order_number(),
		'<p>' . esc_html( $d['reason'] ) . '</p><p>Order #' . esc_html( $o->get_order_number() ) . ', item ' . esc_html( $d['key'] ) . '.</p>' );
} elseif ( 'release' === $mode ) {
	$o->delete_meta_data( $meta ); // Keepa was short of tokens; the next pass retries, with no order note each time
    if ( null !== $weekly ) { $schedule[$weekly]['state'] = 'pending'; $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
	$o->delete_meta_data( $meta . '_at' );
	$o->save();
} elseif ( 'reset' === $mode ) {
    if ( null !== $weekly ) { $schedule[$weekly]['state'] = 'pending'; $o->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
	$o->delete_meta_data( $meta );
	$o->delete_meta_data( $meta . '_at' );
	$o->add_order_note( 'Data report state reset for a new run: ' . $d['key'] );
	$o->save();
} elseif ( 'finish_service' === $mode && 'wholesale-block' === $d['key'] ) {
    $schedule = (array) $o->get_meta( '_ys_wholesale_schedule' );
    $ready = count( $schedule ) === 4 && $o->is_paid() && $o->get_meta( '_ys_wholesale_started' ) && time() >= (int) $o->get_meta( '_ys_wholesale_started' ) + 30 * DAY_IN_SECONDS;
    foreach ( $schedule as $checkpoint ) { $ready = $ready && 'done' === $checkpoint['state']; }
    foreach ( $o->get_items() as $item ) { list( $key, $cls ) = ys_item_key( $item ); if ( $key !== 'wholesale-block' && ( 'C' === $cls || 'done' !== (string) $o->get_meta( '_ys_fulfil_' . $key ) ) ) { $ready = false; } }
    if ( function_exists( 'ys_order_support_open' ) ) { $ready = $ready && ! ys_order_support_open( $o ); }
    if ( $ready ) { $o->update_status( 'completed', 'The 30-day wholesale period and all four weekly reports are complete.' ); }
    $out['completed'] = $ready;
}
echo wp_json_encode( $out );
