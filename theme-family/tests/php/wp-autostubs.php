<?php
/** Load-time WordPress calls the stubs answer with false (no side effects in a CLI render). */
function wp_next_scheduled( ...$a ) { return false; }
function wp_schedule_event( ...$a ) { return false; }
function register_post_type( ...$a ) { return false; }
function taxonomy_exists( ...$a ) { return false; }
function is_category( ...$a ) { return false; }
function is_tag( ...$a ) { return false; }
function is_tax( ...$a ) { return false; }
function get_query_var( ...$a ) { return false; }
function get_pagenum_link( ...$a ) { return false; }
function get_the_archive_title( ...$a ) { return false; }
function wp_add_inline_script( ...$a ) { return false; }
function wp_script_is( ...$a ) { return false; }
function wp_doing_ajax( ...$a ) { return false; }
function wp_doing_cron( ...$a ) { return false; }
function is_paged( ...$a ) { return false; }
