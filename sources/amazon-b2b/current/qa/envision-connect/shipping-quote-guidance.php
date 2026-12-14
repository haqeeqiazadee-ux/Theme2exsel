<?php
/** Keep native shipping validation and add the delivery-quote route. */
function envision_qa_delivery_quote_guidance( $html ) {
    return $html . ' <p>Please <a href="'
        . esc_url( home_url( '/request-quote/' ) )
        . '">request a delivery quote</a> before ordering.</p>';
}
add_filter( 'woocommerce_no_shipping_available_html', 'envision_qa_delivery_quote_guidance' );
add_filter( 'woocommerce_cart_no_shipping_available_html', 'envision_qa_delivery_quote_guidance' );
