<?php
/** Temporary private acceptance context. Install only during QA, remove on cleanup. */
defined( 'ABSPATH' ) || exit;
global $ys_qa_file, $ys_qa;
$ys_qa_file = dirname( rtrim( ABSPATH, '/' ), 3 ) . '/ys_e5/launch-qa-state.json';
$ys_qa = is_file( $ys_qa_file ) ? json_decode( file_get_contents( $ys_qa_file ), true ) : array();
if ( ! is_array( $ys_qa ) || empty( $ys_qa['token'] ) || (int) ( $ys_qa['expires'] ?? 0 ) < time() ) { return; }
$ys_qa_cookie = 'ys_launch_qa';
if ( isset( $_GET['ys_qa'] ) && is_string( $_GET['ys_qa'] ) && hash_equals( $ys_qa['token'], $_GET['ys_qa'] ) ) {
    setcookie( $ys_qa_cookie, $ys_qa['token'], array( 'expires' => $ys_qa['expires'], 'path' => '/', 'secure' => true, 'httponly' => true, 'samesite' => 'Lax' ) );
    $_COOKIE[$ys_qa_cookie] = $ys_qa['token'];
}
function ys_launch_fixture_context() {
    global $ys_qa;
    $cookie = $_COOKIE['ys_launch_qa'] ?? '';
    $webhook = $_GET['ys_qa_hook'] ?? '';
    return ( is_string( $cookie ) && hash_equals( $ys_qa['token'], $cookie ) ) || ( is_string( $webhook ) && hash_equals( $ys_qa['token'], $webhook ) );
}
add_filter( 'option_woocommerce_stripe_settings', function( $settings ) {
    global $ys_qa;
    if ( ys_launch_fixture_context() ) { $settings['testmode'] = 'yes'; $settings['test_webhook_secret'] = $ys_qa['webhook_secret'] ?? ''; }
    return $settings;
} );
add_filter( 'get_post_metadata', function( $value, $id, $key, $single ) {
    global $ys_qa;
    if ( '_ys_on_sale' === $key && ys_launch_fixture_context() && in_array( (int) $id, array_values( $ys_qa['products'] ?? array() ), true ) ) { return $single ? 'yes' : array( 'yes' ); }
    return $value;
}, 10, 4 );
add_action( 'woocommerce_created_customer', function( $id ) {
    global $ys_qa_file;
    if ( ys_launch_fixture_context() ) {
        update_user_meta( $id, '_ys_launch_fixture', true );
        $state = json_decode( file_get_contents( $ys_qa_file ), true );
        $state['users']['browser'] = (int) $id;
        file_put_contents( $ys_qa_file, wp_json_encode( $state ), LOCK_EX ); chmod( $ys_qa_file, 0600 );
    }
} );
add_filter( 'wp_mail', function( $mail ) {
    if ( ys_launch_fixture_context() ) { $mail['to'] = 'admin@yousell.online'; }
    return $mail;
} );
add_action( 'woocommerce_checkout_create_order', function( $order ) {
    if ( ys_launch_fixture_context() ) {
        $order->update_meta_data( '_ys_launch_fixture', true );
        $order->set_billing_email( 'admin@yousell.online' );
    }
}, 30 );
add_action( 'woocommerce_checkout_order_processed', function( $id ) {
    global $ys_qa_file;
    $order = wc_get_order( $id );
    if ( ys_launch_fixture_context() && $order && $order->get_meta( '_ys_launch_fixture' ) ) {
        $state = json_decode( file_get_contents( $ys_qa_file ), true );
        $state['orders']['browser'] = (int) $id;
        file_put_contents( $ys_qa_file, wp_json_encode( $state ), LOCK_EX ); chmod( $ys_qa_file, 0600 );
    }
} );
add_action( 'woocommerce_store_api_checkout_order_processed', function( $order ) {
    global $ys_qa_file;
    if ( ! ys_launch_fixture_context() || ! get_user_meta( $order->get_customer_id(), '_ys_launch_fixture', true ) ) { return; }
    $order->update_meta_data( '_ys_launch_fixture', true ); $order->set_billing_email( 'admin@yousell.online' ); $order->save();
    $state = json_decode( file_get_contents( $ys_qa_file ), true ); $state['orders']['browser'] = $order->get_id();
    file_put_contents( $ys_qa_file, wp_json_encode( $state ), LOCK_EX ); chmod( $ys_qa_file, 0600 );
} );
add_filter( 'wc_stripe_process_payment_intent_webhook_async', function( $async ) { return ys_launch_fixture_context() ? false : $async; } );
add_action( 'wc_stripe_webhook_received', function( $type, $event, $order ) {
    global $ys_qa_file;
    if ( ! ys_launch_fixture_context() || ! $order || ! $order->get_meta( '_ys_launch_fixture' ) || ! empty( $event->livemode ) ) { return; }
    $state = json_decode( file_get_contents( $ys_qa_file ), true );
    $state['webhooks'][(string) $order->get_id()] = $type;
    file_put_contents( $ys_qa_file, wp_json_encode( $state ), LOCK_EX ); chmod( $ys_qa_file, 0600 );
}, 10, 3 );
