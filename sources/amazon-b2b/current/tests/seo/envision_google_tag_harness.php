<?php
/**
 * Founder order 2026-12-03 (tag coverage): the Google tag (gtag.js for GA4 and Google Ads) must be present on every page BEFORE consent,
 * unparked, with Consent Mode v2 defaults denied ahead of it. php envision_google_tag_harness.php <envision-google-tag.php>
 * Prints "OK n/n" last; exit 1 on any failure.
 */
define( 'ABSPATH', '/' );
$GLOBALS['hooks'] = array(); $GLOBALS['opts'] = array( 'envision_gtag_ga4' => 'G-KTZJ2B3JFH', 'envision_gtag_ads' => 'AW-18544229843' ); $GLOBALS['admin'] = false;
function add_action( $t, $cb, ...$r ) { $GLOBALS['hooks'][ $t ][] = $cb; }
function add_filter( $t, $cb, ...$r ) { $GLOBALS['hooks'][ $t ][] = $cb; }
function get_option( $k, $d = '' ) { return $GLOBALS['opts'][ $k ] ?? $d; }
function is_admin() { return $GLOBALS['admin']; } function wp_doing_ajax() { return false; } function wp_doing_cron() { return false; }
function wp_json_encode( $v ) { return json_encode( $v ); } function esc_attr( $v ) { return $v; }
function exsel_consent_allows( $c ) { return false; }   // a visitor with NO consent
$n = 0; $bad = 0;
function ok( $c, $m ) { global $n, $bad; $n++; if ( ! $c ) { $bad++; echo "FAIL $m\n"; } else { echo "PASS $m\n"; } }
require $argv[1];
function head() { ob_start(); foreach ( $GLOBALS['hooks']['wp_head'] as $cb ) { $cb(); } return ob_get_clean(); }
$h = head();
ok( 1 === preg_match( '/<script data-no-optimize[^>]*>[^<]*gtag\/js\?id=" ?\'?|googletagmanager\.com\/gtag\/js\?id=G-KTZJ2B3JFH/', $h ), 'visitor with no consent: the GA4 gtag.js loader is in the page' );
ok( false !== strpos( $h, 'googletagmanager.com/gtag/js?id=AW-18544229843' ), 'visitor with no consent: the Google Ads gtag.js loader is in the page' );
ok( false === strpos( $h, 'type="text/plain"' ) && false === strpos( $h, 'data-xs-consent' ), 'NEGATIVE CONTROL: no parked (text/plain, data-xs-consent) tag script is left' );
ok( false !== strpos( $h, "gtag('config',\"G-KTZJ2B3JFH\"" ) && false !== strpos( $h, "gtag('config',\"AW-18544229843\"" ), 'both tags are configured (config calls present)' );
ok( false !== strpos( $h, "ad_storage:'denied'" ) && false !== strpos( $h, "ad_user_data:'denied'" ) && false !== strpos( $h, "ad_personalization:'denied'" ) && false !== strpos( $h, "analytics_storage:'denied'" ), 'Consent Mode v2: all four signals default denied in the page' );
ok( strpos( $h, "'consent','default'" ) < strpos( $h, 'googletagmanager.com/gtag/js' ), 'the denied default comes BEFORE the library loads' );
ok( false !== strpos( $h, "gtag('set','ads_data_redaction',true)" ), 'ads_data_redaction on while ad_storage is denied' );
ok( false === strpos( $h, 'document.cookie' ), 'this file writes no cookie itself in the head' );
$GLOBALS['admin'] = true; ok( '' === head(), 'admin pages print nothing' ); $GLOBALS['admin'] = false;
$GLOBALS['opts'] = array(); ok( '' === head(), 'no tag ids configured: nothing is printed (safe before the accounts exist)' );
$GLOBALS['opts'] = array( 'envision_gtag_ga4' => 'G-KTZJ2B3JFH', 'envision_gtag_ads' => 'bad id' ); $h2 = head();
ok( false !== strpos( $h2, 'gtag/js?id=G-KTZJ2B3JFH' ) && false === strpos( $h2, 'bad id' ), 'a malformed id prints nothing for that tag' );
echo "OK $n/$n\n"; exit( $bad ? 1 : 0 );
