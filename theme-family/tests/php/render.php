<?php
/** Render a family page (home or a profile page) to stdout, or print a probe as JSON. */
require __DIR__ . '/boot.php';
if ( ! empty( $opt['probe'] ) ) {
	$probes = array(
		'robots' => static function () { return apply_filters( 'wp_robots', array() ); },
		'gates'  => static function () { $p = theme2exsel_family_profile(); $o = array(); foreach ( array_keys( (array) ( $p['gates'] ?? array() ) ) as $g ) { $o[ $g ] = theme2exsel_family_gate( $g ); } return $o; },
		'assets' => static function () { return array( 'styles' => $GLOBALS['t2x_state']['styles'] ?? array(), 'scripts' => $GLOBALS['t2x_state']['scripts'] ?? array() ); },
		'stylesheet' => static function () { return array( 'stylesheet' => get_stylesheet(), 'family' => theme2exsel_family_active() ); },
		'mods'   => static function () { return array( 'deliver' => get_theme_mod( 't2x_deliver_to', 'United Kingdom' ), 'pills' => get_theme_mod( 't2x_locale_pills', '' ), 'email' => get_theme_mod( 't2x_enquiry_email', '' ), 'prices' => get_theme_mod( 't2x_show_prices', false ), 'terms' => get_theme_mod( 't2x_terms_approved', false ) ); },
	);
	echo json_encode( $probes[ $opt['probe'] ]() );
	return;
}
ob_start();
require locate_template( ! empty( $opt['front'] ) ? 'front-page.php' : 'page.php' );
$html = ob_get_clean();
echo $html;
