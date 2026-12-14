<?php
/** Operator-only checkout precision correction and regression probe. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI || home_url() !== 'https://yousell.online' ) { exit; }
$before = get_option( 'woocommerce_price_num_decimals' );
$backup = getenv( 'HOME' ) . '/ys_e5/precision-before.json';
if ( ! is_file( $backup ) ) { file_put_contents( $backup, wp_json_encode( array( 'woocommerce_price_num_decimals' => $before ) ) ); chmod( $backup, 0600 ); }
$order = wc_get_order( 4422 );
$old_tax = $order && $order->get_meta( '_ys_launch_fixture' ) ? $order->get_total_tax() : null;
update_option( 'woocommerce_price_num_decimals', '2' );
$rates = WC_Tax::get_base_tax_rates( '' );
$tax = wc_round_tax_total( array_sum( WC_Tax::calc_tax( 49, $rates, true ) ) );
if ( 2 !== wc_get_price_decimals() || abs( $tax - 8.17 ) > 0.001 ) { throw new Exception( 'Checkout tax precision check failed.' ); }
echo wp_json_encode( array( 'before_decimals' => $before, 'after_decimals' => wc_get_price_decimals(),
    'earlier_fixture_tax' => $old_tax, 'inclusive_price' => 49, 'correct_tax' => $tax, 'correct_net' => 49 - $tax,
    'historical_orders_modified' => false ) );
