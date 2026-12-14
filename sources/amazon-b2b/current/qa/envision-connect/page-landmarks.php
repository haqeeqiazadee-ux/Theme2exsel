<?php
/** Restore page landmarks around the existing Elementor full-width content. */
add_filter( 'the_content', function ( $content ) {
    $page_ids = array( 60733, 69636, 47791, 17024, 17026, 69665, 2181 );
    if ( is_admin() || is_feed() || ! in_the_loop() || ! is_main_query()
        || ! is_page( $page_ids ) || ! in_array( get_the_ID(), $page_ids, true )
        || 'elementor_header_footer' !== get_page_template_slug( get_the_ID() ) ) {
        return $content;
    }
    // Preserve a content template that already supplies its own main landmark.
    if ( preg_match( '/<main(?:\s|>)/i', $content ) ) {
        return $content;
    }
    $title = preg_match( '/<h1(?:\s|>)/i', $content ) ? ''
        : '<h1 class="wrap ttl">' . esc_html( get_the_title() ) . '</h1>';
    return '<main id="main">' . $title . $content . '</main>';
}, 99 );
