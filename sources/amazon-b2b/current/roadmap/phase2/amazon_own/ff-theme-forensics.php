<?php
/**
 * Plugin Name: FF Theme Forensics (mu)
 * Description: Logs every theme switch, theme deletion, and bevesi-core
 *              (de)activation with actor context + backtrace, so automated
 *              interventions (Hostinger managed jobs, remote tooling) can be
 *              identified. Log: wp-content/uploads/ff-forensics.log
 *              Installed 2026-07-16 after the electro themes were deleted by
 *              an unidentified non-human actor. Read-only diagnostics: this
 *              plugin never blocks or reverts anything.
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

if ( ! function_exists( 'ff_forensics_log' ) ) {
    function ff_forensics_log( $event, $detail ) {
        $upload = wp_upload_dir( null, false );
        $file   = trailingslashit( $upload['basedir'] ) . 'ff-forensics.log';

        $actor = array(
            'time'      => gmdate( 'c' ),
            'event'     => $event,
            'detail'    => $detail,
            'user'      => function_exists( 'wp_get_current_user' ) ? ( wp_get_current_user()->user_login ?: '(none)' ) : '(early)',
            'is_cli'    => defined( 'WP_CLI' ) && WP_CLI ? 1 : 0,
            'is_cron'   => defined( 'DOING_CRON' ) && DOING_CRON ? 1 : 0,
            'uri'       => isset( $_SERVER['REQUEST_URI'] ) ? substr( (string) $_SERVER['REQUEST_URI'], 0, 200 ) : '(cli)',
            'ip'        => isset( $_SERVER['REMOTE_ADDR'] ) ? (string) $_SERVER['REMOTE_ADDR'] : '',
            'ua'        => isset( $_SERVER['HTTP_USER_AGENT'] ) ? substr( (string) $_SERVER['HTTP_USER_AGENT'], 0, 160 ) : '',
        );

        $trace = array();
        foreach ( debug_backtrace( DEBUG_BACKTRACE_IGNORE_ARGS, 25 ) as $frame ) {
            if ( isset( $frame['file'] ) ) {
                $trace[] = str_replace( ABSPATH, '', $frame['file'] ) . ':' . ( $frame['line'] ?? '?' )
                    . ' ' . ( $frame['class'] ?? '' ) . ( $frame['type'] ?? '' ) . ( $frame['function'] ?? '' );
            }
        }

        $line = wp_json_encode( array( 'actor' => $actor, 'trace' => array_slice( $trace, 0, 15 ) ) );
        @file_put_contents( $file, $line . "\n", FILE_APPEND | LOCK_EX );
    }
}

add_action( 'switch_theme', function ( $new_name, $new_theme = null, $old_theme = null ) {
    ff_forensics_log( 'switch_theme', array(
        'new' => is_object( $new_theme ) ? $new_theme->get_stylesheet() : (string) $new_name,
        'old' => is_object( $old_theme ) ? $old_theme->get_stylesheet() : '',
    ) );
}, 10, 3 );

add_action( 'deleted_theme', function ( $stylesheet, $deleted ) {
    ff_forensics_log( 'deleted_theme', array( 'stylesheet' => (string) $stylesheet, 'deleted' => (bool) $deleted ) );
}, 10, 2 );

add_action( 'activated_plugin', function ( $plugin ) {
    if ( false !== strpos( (string) $plugin, 'bevesi' ) ) {
        ff_forensics_log( 'activated_plugin', array( 'plugin' => (string) $plugin ) );
    }
} );

add_action( 'deactivated_plugin', function ( $plugin ) {
    if ( false !== strpos( (string) $plugin, 'bevesi' ) ) {
        ff_forensics_log( 'deactivated_plugin', array( 'plugin' => (string) $plugin ) );
    }
} );

add_action( 'upgrader_process_complete', function ( $upgrader, $extra ) {
    if ( isset( $extra['type'] ) && 'theme' === $extra['type'] ) {
        ff_forensics_log( 'theme_upgraded', array(
            'themes' => isset( $extra['themes'] ) ? (array) $extra['themes'] : array(),
            'action' => $extra['action'] ?? '',
        ) );
    }
}, 10, 2 );
