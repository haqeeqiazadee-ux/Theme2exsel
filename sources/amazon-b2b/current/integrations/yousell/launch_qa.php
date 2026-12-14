<?php
/** Operator-only test-mode acceptance. Outputs no credentials or fixture auth cookies. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI || home_url() !== 'https://yousell.online' ) { exit; }
global $ys_launch_path, $ys_launch_state;
$ys_launch_path = getenv( 'HOME' ) . '/ys_e5/launch-qa-state.json';
$ys_launch_state = is_file( $ys_launch_path ) ? json_decode( file_get_contents( $ys_launch_path ), true ) : array();
$mode = $args[0] ?? 'status';
function ys_launch_api( $route, $data = array(), $method = 'POST' ) {
    global $ys_launch_state;
    $settings = get_option( 'woocommerce_stripe_settings' ); $key = $settings['test_secret_key'] ?? '';
    if ( ! preg_match( '/^[sr]k_test_/', $key ) ) { throw new Exception( 'Stripe TEST credentials unavailable.' ); }
    $headers = array( 'Authorization' => 'Bearer ' . $key, 'Stripe-Version' => WC_Stripe_API::STRIPE_API_VERSION );
    if ( 'refunds' === $route && 'POST' === $method ) { $headers['Idempotency-Key'] = hash( 'sha256', $ys_launch_state['token'] . $data['payment_intent'] ); }
    $r = wp_remote_request( 'https://api.stripe.com/v1/' . $route, array( 'method' => $method, 'timeout' => 60,
        'headers' => $headers, 'body' => http_build_query( $data ) ) );
    if ( is_wp_error( $r ) ) { throw new Exception( 'Stripe TEST transport failed.' ); }
    if ( wp_remote_retrieve_response_code( $r ) >= 300 ) {
        $error = json_decode( wp_remote_retrieve_body( $r ), true );
        throw new Exception( 'Stripe TEST API rejected the acceptance operation: ' . sanitize_key( $error['error']['code'] ?? $error['error']['type'] ?? 'unknown' ) . '; sensitive details omitted.' );
    }
    $out = json_decode( wp_remote_retrieve_body( $r ), true );
    if ( ! empty( $out['livemode'] ) ) { throw new Exception( 'Refusing a live Stripe resource.' ); }
    return $out;
}
function ys_launch_save() { global $ys_launch_path, $ys_launch_state; file_put_contents( $ys_launch_path, wp_json_encode( $ys_launch_state ), LOCK_EX ); chmod( $ys_launch_path, 0600 ); }
if ( 'init' === $mode ) {
    if ( $ys_launch_state && empty( $ys_launch_state['cleaned'] ) ) { throw new Exception( 'Resume or clean the existing acceptance fixture.' ); }
    $ys_launch_state = array( 'token' => bin2hex( random_bytes( 24 ) ), 'expires' => time() + 3 * HOUR_IN_SECONDS,
        'live_mode_before' => get_option( 'woocommerce_stripe_settings' )['testmode'] ?? 'no', 'products' => array(), 'orders' => array(), 'users' => array(), 'intents' => array(), 'webhooks' => array() );
    foreach ( array_merge( array( 'profit-passports', 'research-brief' ), ys_workflow_keys() ) as $key ) { $product = ys_search_product( $key ); if ( ! $product ) { throw new Exception( 'Missing report product.' ); } $ys_launch_state['products'][$key] = $product->get_id(); }
    ys_launch_save();
    $endpoint = ys_launch_api( 'webhook_endpoints', array( 'api_version' => WC_Stripe_API::STRIPE_API_VERSION,
        'url' => home_url( '/?wc-api=wc_stripe&ys_qa_hook=' . $ys_launch_state['token'] ), 'enabled_events' => array( 'payment_intent.succeeded', 'payment_intent.payment_failed' ) ) );
    $ys_launch_state['webhook_id'] = $endpoint['id']; $ys_launch_state['webhook_secret'] = $endpoint['secret']; ys_launch_save();
    echo wp_json_encode( array( 'fixture_initialized' => true, 'test_only' => true, 'live_settings_unchanged' => true ) ); return;
}
if ( 'fixture_order' === $mode ) {
    $input = json_decode( file_get_contents( $args[1] ), true );
    $key = $input['key'];
    if ( ! isset( $ys_launch_state['products'][$key] ) ) { throw new Exception( 'Unsupported acceptance product.' ); }
    if ( empty( $ys_launch_state['users'] ) ) {
        foreach ( array( 'owner', 'other' ) as $role ) {
            $id = wp_insert_user( array( 'user_login' => 'ys_launch_' . substr( $ys_launch_state['token'], 0, 10 ) . '_' . $role, 'user_pass' => wp_generate_password( 40 ), 'user_email' => 'ys-launch-' . substr( $ys_launch_state['token'], 0, 10 ) . '-' . $role . '@example.invalid', 'role' => 'customer' ) );
            if ( is_wp_error( $id ) ) { throw new Exception( 'Fixture user creation failed.' ); }
            update_user_meta( $id, '_ys_launch_fixture', true ); $ys_launch_state['users'][$role] = (int) $id; ys_launch_save();
        }
    }
    $owner = $ys_launch_state['users']['owner'];
    $product = wc_get_product( $ys_launch_state['products'][$key] );
    $order = wc_create_order( array( 'customer_id' => $owner, 'created_via' => 'yousell_launch_acceptance' ) );
    $order->set_billing_email( 'admin@yousell.online' ); $order->set_billing_first_name( 'Launch acceptance fixture' );
    $order->set_currency( 'GBP' ); $order->set_payment_method( 'stripe' ); $order->update_meta_data( '_ys_launch_fixture', true );
    $item = new WC_Order_Item_Product(); $item->set_product( $product ); $item->set_quantity( 1 );
    $item->set_subtotal( $product->get_regular_price() ); $item->set_total( $product->get_regular_price() );
    $item->add_meta_data( '_ys_search_note', $input['note'] ?? 'Validated acceptance inputs' ); $item->add_meta_data( 'Target country', 'UK' );
    if ( isset( $input['data'] ) ) {
        ys_workflow_validate( $key, $input['data'] );
        $ref = bin2hex( random_bytes( 16 ) ); $dir = ys_intake_directory(); if ( ! is_dir( $dir ) ) { mkdir( $dir, 0700, true ); }
        file_put_contents( $dir . '/' . $ref . '.json', wp_json_encode( array( 'owner' => $owner, 'service' => $key, 'created' => time(), 'expires' => time() + 35 * DAY_IN_SECONDS, 'data' => $input['data'] ) ) ); chmod( $dir . '/' . $ref . '.json', 0600 );
        $item->add_meta_data( '_ys_intake_ref', $ref ); $item->add_meta_data( '_ys_intake_owner', $owner ); $ys_launch_state['intakes'][] = $ref;
    }
    $order->add_item( $item ); $order->set_total( $product->get_regular_price() ); $order->save();
    $ys_launch_state['orders'][$key] = $order->get_id(); ys_launch_save();
    $intent = ys_launch_api( 'payment_intents', array( 'amount' => (int) round( (float) $order->get_total() * 100 ), 'currency' => 'gbp',
        'payment_method_types' => array( 'card' ), 'metadata' => array( 'order_id' => $order->get_id(), 'order_key' => $order->get_order_key(), 'site_url' => home_url(), 'payment_type' => 'single' ) ) );
    $ys_launch_state['intents'][$key] = $intent['id']; $order->update_meta_data( '_stripe_intent_id', $intent['id'] ); $order->update_meta_data( '_stripe_currency', 'GBP' ); $order->save(); ys_launch_save();
    echo wp_json_encode( array( 'order' => $order->get_id(), 'key' => $key, 'paid' => false ) ); return;
}
if ( 'pay' === $mode ) {
    $key = $args[1]; $intent = ys_launch_api( 'payment_intents/' . $ys_launch_state['intents'][$key] . '/confirm', array( 'payment_method' => 'pm_card_visa' ) );
    if ( 'succeeded' !== $intent['status'] ) { throw new Exception( 'TEST payment did not succeed.' ); }
    echo wp_json_encode( array( 'key' => $key, 'test_payment' => 'succeeded', 'livemode' => false ) ); return;
}
if ( 'decline' === $mode ) {
    $key = $args[1]; $declined = false;
    try { ys_launch_api( 'payment_intents/' . $ys_launch_state['intents'][$key] . '/confirm', array( 'payment_method' => 'pm_card_visa_chargeDeclined' ) ); }
    catch ( Exception $e ) { if ( str_contains( $e->getMessage(), 'card_declined' ) ) { $declined = true; } else { throw $e; } }
    $order = wc_get_order( $ys_launch_state['orders'][$key] );
    echo wp_json_encode( array( 'test_decline_observed' => $declined, 'paid' => (bool) $order->get_date_paid(),
        'report_access_denied' => ! ys_report_allowed( $order, $order->get_customer_id() ), 'reports' => count( ys_order_reports( $order ) ) ) ); return;
}
if ( 'advance_wholesale' === $mode ) {
    $order = wc_get_order( $ys_launch_state['orders']['wholesale-block'] ?? 0 );
    if ( ! $order || ! $order->get_meta( '_ys_launch_fixture' ) ) { throw new Exception( 'Not an acceptance fixture.' ); }
    $schedule = (array) $order->get_meta( '_ys_wholesale_schedule' ); $index = (int) ( $args[1] ?? 0 );
    if ( $index >= 0 && $index < 4 && isset( $schedule[$index] ) ) { $schedule[$index]['due'] = time() - 1; $order->update_meta_data( '_ys_wholesale_schedule', $schedule ); }
    elseif ( 4 === $index ) { $order->update_meta_data( '_ys_wholesale_started', time() - 31 * DAY_IN_SECONDS ); }
    else { throw new Exception( 'Invalid fixture checkpoint.' ); }
    $order->save(); echo wp_json_encode( array( 'fixture_due_date_advanced' => $index ) ); return;
}
if ( 'recovery_checks' === $mode ) {
    $test = new WC_Order(); $test->set_date_created( time() );
    $checks = array( 'no_early_start_waits' => ! ys_order_start_due( $test ) );
    $test->update_meta_data( '_wc_other/yousell/early-start', '1' );
    $checks['early_start_runs'] = ys_order_start_due( $test );
    $test->delete_meta_data( '_wc_other/yousell/early-start' ); $test->set_date_created( time() - 15 * DAY_IN_SECONDS );
    $checks['after_14_days_runs'] = ys_order_start_due( $test );
    $id = $ys_launch_state['orders']['route-plan']; $order = wc_get_order( $id );
    if ( ! $order || ! $order->get_meta( '_ys_launch_fixture' ) ) { throw new Exception( 'Not a QA fixture.' ); }
    $reports = ys_order_reports( $order ); $hash = hash_file( 'sha256', ys_report_directory() . '/' . $reports['route-plan']['file'] );
    $order->update_meta_data( '_ys_fulfil_route-plan', 'email_pending' ); $order->update_meta_data( '_ys_fulfil_route-plan_mail_tries', 0 ); $order->set_status( 'processing' ); $order->save();
    $path = getenv( 'HOME' ) . '/ys_e5/qa-retry.json';
    file_put_contents( $path, wp_json_encode( array( 'mode' => 'resend', 'order_id' => $id, 'key' => 'route-plan', 'to' => 'admin@yousell.online', 'complete' => true ) ) ); chmod( $path, 0600 );
    $invoke = function( $input ) { $args = array( $input ); ob_start(); include getenv( 'HOME' ) . '/ys_e5/e5_orders.php'; return json_decode( ob_get_clean(), true ); };
    $fail = function() { return false; }; add_filter( 'pre_wp_mail', $fail );
    $first = $invoke( $path ); remove_filter( 'pre_wp_mail', $fail );
    $order = wc_get_order( $id ); $checks['failed_email_pending'] = empty( $first['sent'] ) && 'email_pending' === $order->get_meta( '_ys_fulfil_route-plan' );
    $second = $invoke( $path ); $order = wc_get_order( $id ); $reports = ys_order_reports( $order );
    $checks['retry_sent'] = ! empty( $second['sent'] );
    $checks['retry_same_report'] = $hash === hash_file( 'sha256', ys_report_directory() . '/' . $reports['route-plan']['file'] );
    $checks['retry_completed'] = 'completed' === $order->get_status();
    unlink( $path ); echo wp_json_encode( $checks ); return;
}
if ( 'adopt_browser' === $mode ) {
    $order = wc_get_order( (int) $args[1] );
    if ( ! $order || ! get_user_meta( $order->get_customer_id(), '_ys_launch_fixture', true ) ) { throw new Exception( 'Not a fixture customer.' ); }
    $intent = ys_launch_api( 'payment_intents/' . $order->get_meta( '_stripe_intent_id' ), array(), 'GET' );
    if ( 'succeeded' !== $intent['status'] ) { throw new Exception( 'Browser test payment incomplete.' ); }
    $order->update_meta_data( '_ys_launch_fixture', true ); $order->set_billing_email( 'admin@yousell.online' ); $order->save();
    $ys_launch_state['orders']['browser'] = $order->get_id(); $ys_launch_state['intents']['browser'] = $intent['id']; ys_launch_save();
    echo wp_json_encode( array( 'browser_test_paid' => true, 'livemode' => false, 'order' => $order->get_id() ) ); return;
}
if ( 'refresh_expansion' === $mode ) {
    $order = wc_get_order( $ys_launch_state['orders']['expansion-check'] );
    if ( ! $order || ! $order->get_meta( '_ys_launch_fixture' ) || ! in_array( $args[1], array( 'UK', 'US' ), true ) || ! in_array( $args[2], array( 'UK', 'US' ), true ) || $args[1] === $args[2] ) { throw new Exception( 'Invalid acceptance refresh.' ); }
    foreach ( $order->get_items() as $item ) {
        $ref = $item->get_meta( '_ys_intake_ref' ); $entry = ys_intake_load( $ref, $order->get_customer_id(), 'expansion-check' );
        $entry['data']['market'] = $args[1]; $entry['data']['targets'] = array( $args[2] ); $entry['data']['identifiers'] = array( '0194253940296' );
        $entry['data']['fee_profile'] = 'standard_domestic';
        $entry['data']['tiktok_links'] = 'UK' === $args[2] ? array( array( 'identifier' => '0194253940296', 'country' => 'UK', 'url' => 'https://shop.tiktok.com/gb/pdp/1729840478908422780' ) ) : array();
        ys_workflow_validate( 'expansion-check', $entry['data'] );
        file_put_contents( ys_intake_directory() . '/' . $ref . '.json', wp_json_encode( $entry ), LOCK_EX );
        $item->update_meta_data( 'Target country', $args[1] ); $item->save();
    }
    $order->delete_meta_data( '_ys_fulfil_expansion-check' ); $order->set_status( 'processing' ); $order->save();
    echo wp_json_encode( array( 'fixture_report_reset' => true, 'source' => $args[1], 'target' => $args[2] ) ); return;
}
if ( 'obligations_checks' === $mode ) {
    $checks = array();
    foreach ( array( 'account-audit', 'wholesale-block' ) as $key ) {
        $order = wc_get_order( $ys_launch_state['orders'][$key] );
        if ( ! $order || ! $order->get_meta( '_ys_launch_fixture' ) ) { throw new Exception( 'Not an acceptance fixture.' ); }
        $order->set_status( 'processing' ); $order->save();
        $checks[$key . '_remains_open'] = ys_order_support_open( $order );
        do_action( 'woocommerce_order_action_' . ( 'account-audit' === $key ? 'ys_review_completed' : 'ys_wholesale_edits_completed' ), $order );
        $checks[$key . '_completes_after_simulated_operator_record'] = 'completed' === $order->get_status();
    }
    echo wp_json_encode( $checks ); return;
}
if ( 'http_context' === $mode ) {
    $id = $ys_launch_state['users']['owner'];
    if ( ! get_user_meta( $id, '_ys_launch_fixture', true ) ) { throw new Exception( 'Not a fixture owner.' ); }
    $path = getenv( 'HOME' ) . '/ys_e5/http-qa-context.json';
    file_put_contents( $path, wp_json_encode( array( 'cookies' => array( LOGGED_IN_COOKIE => wp_generate_auth_cookie( $id, time() + 600, 'logged_in' ), 'ys_launch_qa' => $ys_launch_state['token'] ) ) ) ); chmod( $path, 0600 );
    echo wp_json_encode( array( 'private_context_saved' => true ) ); return;
}
if ( 'intake_guards' === $mode ) {
    $ref = $ys_launch_state['intakes'][0]; $owner = $ys_launch_state['users']['owner'];
    $checks = array( 'owner_reads' => ! empty( ys_intake_load( $ref, $owner, 'supplier-analysis' )['data'] ) );
    foreach ( array( 'other_owner' => array( $ref, $ys_launch_state['users']['other'], 'supplier-analysis' ),
        'wrong_service' => array( $ref, $owner, 'account-audit' ), 'traversal' => array( '../../wp-config', $owner, 'supplier-analysis' ) ) as $name => $values ) {
        try { ys_intake_load( ...$values ); $checks[$name . '_denied'] = false; } catch ( Exception $e ) { $checks[$name . '_denied'] = true; }
    }
    $expired = bin2hex( random_bytes( 16 ) ); $path = ys_intake_directory() . '/' . $expired . '.json';
    file_put_contents( $path, wp_json_encode( array( 'owner' => $owner, 'service' => 'supplier-analysis', 'expires' => time() - 1, 'data' => array() ) ) ); chmod( $path, 0600 );
    try { ys_intake_load( $expired, $owner, 'supplier-analysis' ); $checks['expired_denied'] = false; } catch ( Exception $e ) { $checks['expired_denied'] = true; }
    unlink( $path ); echo wp_json_encode( $checks ); return;
}
if ( 'cleanup' === $mode ) {
    if ( ! empty( $ys_launch_state['webhook_id'] ) && empty( $ys_launch_state['webhook_deleted'] ) ) { ys_launch_api( 'webhook_endpoints/' . $ys_launch_state['webhook_id'], array(), 'DELETE' ); $ys_launch_state['webhook_deleted'] = true; ys_launch_save(); }
    foreach ( $ys_launch_state['users'] ?? array() as $user ) {
        if ( ! get_user_meta( $user, '_ys_launch_fixture', true ) ) { continue; }
        foreach ( wc_get_orders( array( 'customer_id' => $user, 'limit' => 100, 'status' => array( 'pending', 'failed', 'on-hold', 'processing', 'completed', 'refunded', 'cancelled', 'checkout-draft' ) ) ) as $extra ) {
            if ( ! in_array( $extra->get_id(), array_values( $ys_launch_state['orders'] ), true ) ) {
                $extra->update_meta_data( '_ys_launch_fixture', true ); $extra->save(); $ys_launch_state['orders']['extra-' . $extra->get_id()] = $extra->get_id();
            }
        }
    }
    foreach ( $ys_launch_state['orders'] ?? array() as $key => $id ) {
        $order = wc_get_order( $id ); if ( ! $order || ! $order->get_meta( '_ys_launch_fixture' ) ) { continue; }
        $intent_id = $ys_launch_state['intents'][$key] ?? $order->get_meta( '_stripe_intent_id' );
        if ( $order->is_paid() && $intent_id ) {
            $refund = ys_launch_api( 'refunds', array( 'payment_intent' => $intent_id ) );
            $ys_launch_state['refunds'][(string) $id] = array( 'status' => $refund['status'], 'livemode' => false ); ys_launch_save();
            $order->update_status( 'refunded', 'Stripe TEST acceptance fixture refunded.' );
        }
        foreach ( ys_order_reports( $order ) as $report ) { if ( preg_match( '/^[a-f0-9]{32}\.xlsx$/D', $report['file'] ) ) { wp_delete_file( ys_report_directory() . '/' . $report['file'] ); } }
        $order->delete( false );
    }
    foreach ( $ys_launch_state['intakes'] ?? array() as $ref ) { if ( preg_match( '/^[a-f0-9]{32}$/D', $ref ) ) { wp_delete_file( ys_intake_directory() . '/' . $ref . '.json' ); } }
    foreach ( glob( ys_intake_directory() . '/*.json' ) ?: array() as $path ) {
        $entry = json_decode( file_get_contents( $path ), true );
        if ( is_array( $entry ) && in_array( (int) ( $entry['owner'] ?? 0 ), array_values( $ys_launch_state['users'] ), true ) ) { wp_delete_file( $path ); }
    }
    require_once ABSPATH . 'wp-admin/includes/user.php';
    foreach ( $ys_launch_state['users'] ?? array() as $id ) { if ( get_user_meta( $id, '_ys_launch_fixture', true ) ) { wp_delete_user( $id ); } }
    $ys_launch_state['cleaned'] = true; ys_launch_save(); echo wp_json_encode( array( 'test_fixtures_cleaned' => true ) ); return;
}
$out = array( 'live_settings_unchanged' => ( get_option( 'woocommerce_stripe_settings' )['testmode'] ?? 'no' ) === ( $ys_launch_state['live_mode_before'] ?? 'no' ), 'orders' => array() );
foreach ( $ys_launch_state['orders'] ?? array() as $key => $id ) {
    $order = wc_get_order( $id ); if ( ! $order ) { continue; }
    $reports = ys_order_reports( $order );
    $row = array( 'order' => $id, 'status' => $order->get_status(), 'paid' => (bool) $order->get_date_paid(), 'worker' => $order->get_meta( '_ys_fulfil_' . ( 'browser' === $key ? 'profit-passports' : $key ) ), 'reports' => count( $reports ), 'webhook' => $ys_launch_state['webhooks'][(string) $id] ?? null );
    if ( 'verify' === $mode ) {
        $row['owner_allowed'] = ys_report_allowed( $order, $order->get_customer_id() );
        $row['other_denied'] = ! ys_report_allowed( $order, $ys_launch_state['users']['other'] ); $row['anonymous_denied'] = ! ys_report_allowed( $order, 0 );
        foreach ( $reports as $report_key => $report ) {
            $file = ys_report_directory() . '/' . $report['file']; $row['files'][$report_key] = array( 'exists' => is_file( $file ), 'xlsx' => is_file( $file ) && 'PK' === substr( file_get_contents( $file ), 0, 2 ), 'sha256' => is_file( $file ) ? hash_file( 'sha256', $file ) : null );
            foreach ( array( 'owner', 'other' ) as $who ) {
                $user = 'owner' === $who ? $order->get_customer_id() : $ys_launch_state['users']['other'];
                wp_set_current_user( $user );
                $cookie = wp_generate_auth_cookie( $user, time() + 180, 'logged_in' ); $_COOKIE[LOGGED_IN_COOKIE] = $cookie;
                $url = wp_nonce_url( admin_url( 'admin-post.php?action=ys_report_download&order=' . $id . '&report=' . $report_key ), 'ys_report_' . $id . '_' . $report_key );
                $response = wp_remote_get( html_entity_decode( $url, ENT_QUOTES, 'UTF-8' ), array( 'timeout' => 30, 'headers' => array( 'Cookie' => LOGGED_IN_COOKIE . '=' . $cookie ) ) );
                $row['downloads'][$report_key][$who . '_http'] = is_wp_error( $response ) ? 0 : wp_remote_retrieve_response_code( $response );
                if ( 'owner' === $who && ! is_wp_error( $response ) ) { $row['downloads'][$report_key]['owner_hash_matches'] = hash( 'sha256', wp_remote_retrieve_body( $response ) ) === hash_file( 'sha256', $file ); }
            }
            wp_set_current_user( 0 ); unset( $_COOKIE[LOGGED_IN_COOKIE] );
            $response = wp_remote_get( admin_url( 'admin-post.php?action=ys_report_download&order=' . $id . '&report=' . $report_key ), array( 'timeout' => 30 ) );
            $row['downloads'][$report_key]['anonymous_http'] = is_wp_error( $response ) ? 0 : wp_remote_retrieve_response_code( $response );
        }
    }
    $out['orders'][$key] = $row;
}
echo wp_json_encode( $out );
