<?php
/**
 * Offline tests for envision-company-details.php (board item B12): the block shows only the recorded company facts, in the
 * theme's footer-extras area and on /contact-us/ only (printed on get_footer, the page content is never touched); everything is
 * escaped; a missing source function or a missing detail prints nothing (never an invented postcode).
 * Stubbed WordPress, no database, no live store.
 * Run: php qa/envision-connect/test_company_details.php   (exit 0 = all pass)
 */
declare(strict_types=1);

define( 'ABSPATH', __DIR__ . '/' );

$fails = 0;
$runs  = 0;
$log   = array();
function check( string $name, bool $ok ): void {
	global $fails, $runs, $log;
	$runs++;
	if ( ! $ok ) {
		$fails++;
		$log[] = "FAIL $name";
	}
}

$GLOBALS['qa'] = array( 'hooks' => array(), 'page' => '', 'loop' => true, 'main' => true );

function add_action( $hook, $cb, $prio = 10, $args = 1 ) { $GLOBALS['qa']['hooks'][ $hook ][] = array( $cb, $prio, $args ); return true; }
function add_filter( $hook, $cb, $prio = 10, $args = 1 ) { return add_action( $hook, $cb, $prio, $args ); }
function apply_qa( $hook, $value, ...$rest ) {
	$list = $GLOBALS['qa']['hooks'][ $hook ] ?? array();
	usort( $list, static fn( $a, $b ) => $a[1] <=> $b[1] );
	foreach ( $list as $h ) {
		$value = call_user_func_array( $h[0], array_slice( array_merge( array( $value ), $rest ), 0, $h[2] ) );
	}
	return $value;
}
function do_qa( $hook, ...$args ) {
	ob_start();
	foreach ( $GLOBALS['qa']['hooks'][ $hook ] ?? array() as $h ) {
		call_user_func_array( $h[0], array_slice( $args, 0, $h[2] ) );
	}
	return (string) ob_get_clean();
}
function esc_html( $s ) { return htmlspecialchars( (string) $s, ENT_QUOTES, 'UTF-8' ); }
function esc_url( $u, $protocols = null ) {
	$u = (string) $u;
	$scheme = strtolower( (string) strtok( $u, ':' ) );
	return ( null === $protocols || in_array( $scheme, $protocols, true ) ) ? htmlspecialchars( $u, ENT_QUOTES, 'UTF-8' ) : '';
}
function is_page( $slug = '' ) { return $GLOBALS['qa']['page'] === $slug; }
function in_the_loop() { return $GLOBALS['qa']['loop']; }
function is_main_query() { return $GLOBALS['qa']['main']; }

$GLOBALS['facts'] = array(
	'legalName' => 'Envision Connect BV',
	'street'    => 'Campus Seven Cities, Lange Kleiweg 62 B',
	'locality'  => 'Rijswijk',
	'country'   => 'NL',
	'email'     => 'sales@envision-connect.com',
	'phone_uk'  => '+442046467221',
	'phone_uk_shown' => '+44 (0) 20 4646 7221',
	'phone_nl'  => '+31 970 065 481 45',
	'vat_nl'    => 'NL869541894B01',
	'vat_uk'    => 'GB526156202',
	'kvk'       => '42063966',
);

$file = dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-company-details.php';

// 1. Without the source function the file prints nothing and changes nothing.
require $file;
check( 'no source: footer block empty', '' === envision_company_footer_html() );
check( 'no source: contact block empty', '' === envision_company_contact_html() );
check( 'no source: sidebar state unchanged (false stays false)', false === apply_qa( 'is_active_sidebar', false, 'theme2exsel-footer-extras' ) );
check( 'no source: footer hook prints nothing', '' === do_qa( 'dynamic_sidebar_before', 'theme2exsel-footer-extras' ) );
$GLOBALS['qa']['page'] = 'contact-us';
check( 'no source: contact get_footer prints nothing at all (no empty wrapper)', '' === do_qa( 'get_footer' ) );

// 2. With the recorded facts.
if ( true ) { // conditional, so the function only exists from here on (top-level declarations are hoisted)
	function envision_seo_company() { return $GLOBALS['facts']; }
}
check( 'facts: sidebar made active for the footer-extras area only', true === apply_qa( 'is_active_sidebar', false, 'theme2exsel-footer-extras' ) && false === apply_qa( 'is_active_sidebar', false, 'sidebar-1' ) );
check( 'facts: an already active other sidebar stays active', true === apply_qa( 'is_active_sidebar', true, 'sidebar-1' ) );
$foot = do_qa( 'dynamic_sidebar_before', 'theme2exsel-footer-extras' );
foreach ( array( 'Envision Connect BV', 'Campus Seven Cities, Lange Kleiweg 62 B, Rijswijk, The Netherlands', 'KvK (Chamber of Commerce) 42063966', 'VAT NL869541894B01', 'UK VAT GB526156202' ) as $needle ) {
	check( "footer shows: $needle", false !== strpos( $foot, $needle ) );
}
check( 'footer: UK phone is a tel link', false !== strpos( $foot, 'href="tel:+442046467221"' ) && false !== strpos( $foot, 'UK +44 (0) 20 4646 7221' ) );
check( 'footer: NL phone is a tel link with the digits only', false !== strpos( $foot, 'href="tel:+3197006548145"' ) && false !== strpos( $foot, 'NL +31 970 065 481 45' ) );
check( 'footer: email is a mailto link', false !== strpos( $foot, 'href="mailto:sales@envision-connect.com"' ) );
check( 'footer: nothing is printed for another sidebar', '' === do_qa( 'dynamic_sidebar_before', 'sidebar-1' ) );
check( 'footer: no postcode is invented', 1 !== preg_match( '/\b\d{4}\s?[A-Z]{2}\b/', $foot ) );
check( 'footer: one paragraph with the class', 1 === substr_count( $foot, '<p class="envision-company"' ) );

// 3. Contact page: printed on get_footer for /contact-us/ only; the page content is never touched.
$GLOBALS['qa']['page'] = 'contact-us';
check( 'contact: page content is not changed', '<p>Hello</p>' === apply_qa( 'the_content', '<p>Hello</p>' ) );
$out = do_qa( 'get_footer' );
check( 'contact: wrapped for the theme width', 0 === strpos( $out, '<div class="wrap"><section class="envision-company-card"' ) );
check( 'contact: heading and labels', false !== strpos( $out, '<h2 id="envision-company-h">Company details</h2>' ) && false !== strpos( $out, 'Registration and tax' ) && false !== strpos( $out, 'Phone and email' ) && false !== strpos( $out, '>Address<' ) );
check( 'contact: address, all numbers, phones and email present', false !== strpos( $out, 'Lange Kleiweg 62 B, Rijswijk, The Netherlands' ) && false !== strpos( $out, '42063966' ) && false !== strpos( $out, 'NL869541894B01' ) && false !== strpos( $out, 'GB526156202' ) && false !== strpos( $out, 'tel:+442046467221' ) && false !== strpos( $out, 'mailto:sales@envision-connect.com' ) );
$GLOBALS['qa']['page'] = 'about-us';
check( 'other page: nothing printed on get_footer', '' === do_qa( 'get_footer' ) );
$GLOBALS['qa']['page'] = '';
check( 'no page (archive, home): nothing printed on get_footer', '' === do_qa( 'get_footer' ) );
$GLOBALS['qa']['page'] = 'contact-us';

// 3b. A recorded postcode is shown, Dutch order (postcode before the place), in the footer and on the contact page.
$GLOBALS['facts']['postal'] = '2288 GK';
$foot_pc = do_qa( 'dynamic_sidebar_before', 'theme2exsel-footer-extras' );
check( 'postcode: footer shows it before the place', false !== strpos( $foot_pc, 'Lange Kleiweg 62 B, 2288 GK Rijswijk, The Netherlands' ) );
check( 'postcode: contact page shows it', false !== strpos( do_qa( 'get_footer' ), 'Lange Kleiweg 62 B, 2288 GK Rijswijk, The Netherlands' ) );
unset( $GLOBALS['facts']['postal'] );

// 4. Escaping.
$GLOBALS['facts']['legalName'] = 'Evil <script>alert(1)</script> BV';
$GLOBALS['facts']['street']    = '1 "Quote" & <b>Road</b>';
$GLOBALS['facts']['email']     = 'a"><script>x</script>@e.com';
$foot = envision_company_footer_html();
$page = envision_company_contact_html();
check( 'escape: no raw script in footer', false === strpos( $foot, '<script' ) );
check( 'escape: no raw script or tag in contact block', false === strpos( $page, '<script' ) && false === strpos( $page, '<b>Road' ) );
check( 'escape: ampersand and quote encoded', false !== strpos( $foot, '&amp;' ) && false !== strpos( $foot, '&quot;Quote&quot;' ) );

// 5. A detail that is not recorded is not shown, and the separators stay tidy.
$GLOBALS['facts'] = array( 'legalName' => 'Envision Connect BV', 'locality' => 'Rijswijk', 'country' => 'NL', 'kvk' => '42063966', 'vat_uk' => ' ' );
$foot = envision_company_footer_html();
check( 'partial: legal name and place shown', false !== strpos( $foot, 'Envision Connect BV' ) && false !== strpos( $foot, 'Rijswijk, The Netherlands' ) );
check( 'partial: missing VAT, phones and email are not shown', false === strpos( $foot, 'VAT' ) && false === strpos( $foot, 'tel:' ) && false === strpos( $foot, 'mailto:' ) );
check( 'partial: no empty separators', false === strpos( $foot, '&middot;  &middot;' ) && false === strpos( $foot, ', ,' ) );
$GLOBALS['facts'] = array( 'street' => 'x' );
check( 'no legal name: nothing printed', '' === envision_company_footer_html() && '' === envision_company_contact_html() );
check( 'no legal name: contact get_footer prints nothing at all (no empty wrapper)', '' === do_qa( 'get_footer' ) );
check( 'no legal name: sidebar not forced active', false === apply_qa( 'is_active_sidebar', false, 'theme2exsel-footer-extras' ) );
$GLOBALS['facts'] = array( 'legalName' => 'Envision Connect BV', 'country' => 'DE' );
check( 'unknown country code shown as recorded', false !== strpos( envision_company_footer_html(), 'DE' ) );

foreach ( $log as $line ) {
	echo $line . "\n";
}
echo ( $fails ? 'FAILED' : 'OK' ) . " ($runs checks, $fails failures)\n";
exit( $fails ? 1 : 0 );
