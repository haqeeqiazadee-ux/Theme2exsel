<?php
/** Redirect retired homepage and service plans to the current storefront. */
add_action( 'template_redirect', function () {
    $editor_preview = is_preview() && current_user_can( 'edit_post', get_queried_object_id() );
    if ( is_page( array( 5132, 69665 ) ) && ! $editor_preview && ! is_feed() ) {
        wp_safe_redirect( home_url( '/' ), 301, 'Envision launch QA' );
        exit;
    }
} );
