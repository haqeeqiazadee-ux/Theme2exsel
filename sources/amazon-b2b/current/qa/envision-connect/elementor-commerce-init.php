<?php
/** Initialize Elementor when an add-on queues its frontend on commerce pages. */
add_action( 'wp_footer', function () {
    if ( is_admin() || ! function_exists( 'is_checkout' )
        || ! ( is_cart() || is_checkout() || is_account_page() )
        || ! class_exists( '\Elementor\Plugin' )
        || ! wp_script_is( 'elementor-frontend', 'enqueued' )
        || did_action( 'elementor/frontend/after_enqueue_scripts' ) ) {
        return;
    }
    $frontend = \Elementor\Plugin::instance()->frontend;
    if ( is_object( $frontend ) && is_callable( array( $frontend, 'enqueue_scripts' ) ) ) {
        $frontend->enqueue_scripts();
    }
}, 19 );
