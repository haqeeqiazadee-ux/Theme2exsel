<?php
/**
 * Shortcodes for sites that keep their existing theme (P4 Theme2Exsel Services): an order-linked
 * upload form on the existing YouSell intake contract, and a list of the customer's reports.
 * Neither changes the existing theme's pages; an editor places them where wanted.
 *
 * @package theme2exsel-platform-bridge
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'init',
	static function () {
		add_shortcode( 't2xb_order_upload', 't2xb_shortcode_order_upload' );
		add_shortcode( 't2xb_reports', 't2xb_shortcode_reports' );
	}
);

/** [t2xb_order_upload]: upload a file for a paid order of the signed-in customer. */
function t2xb_shortcode_order_upload() {
	$p = t2xb_profile();
	if ( ! t2xb_site_ok() || ! isset( $p['forms']['intake'] ) || ! T2XB_Config::gate_open( $p, (string) $p['forms']['intake']['gate'] ) ) {
		return '<p class="t2xb-note" role="status">' . esc_html__( 'Uploads are not available here.', 'theme2exsel-platform-bridge' ) . '</p>';
	}
	if ( ! is_user_logged_in() ) {
		return '<p class="t2xb-note">' . esc_html__( 'Sign in to the account that placed the order to upload its file.', 'theme2exsel-platform-bridge' ) . ' <a href="' . esc_url( wp_login_url( get_permalink() ) ) . '">' . esc_html__( 'Sign in', 'theme2exsel-platform-bridge' ) . '</a></p>';
	}
	wp_enqueue_script( 't2xb-forms', plugins_url( 'assets/t2xb-forms.js', T2XB_DIR . '/theme2exsel-platform-bridge.php' ), array(), T2XB_VERSION, array( 'in_footer' => true, 'strategy' => 'defer' ) );
	$id      = 't2xb-up-' . wp_rand( 1000, 9999 );
	$markets = array( 'UK', 'US', 'DE', 'FR', 'IT', 'ES' );
	$est     = array( '' => __( 'Choose (needed for supplier analysis)', 'theme2exsel-platform-bridge' ), 'UK' => 'UK', 'IT_ES' => __( 'Italy or Spain', 'theme2exsel-platform-bridge' ), 'OTHER' => __( 'Elsewhere', 'theme2exsel-platform-bridge' ) );
	$html    = '<form class="t2xb-form" data-t2xb-form="intake" data-endpoint="' . esc_url( rest_url( 't2xb/v1/submit/intake' ) ) . '" data-nonce="' . esc_attr( wp_create_nonce( 'wp_rest' ) ) . '" enctype="multipart/form-data" novalidate>';
	$html   .= '<p><label for="' . esc_attr( $id ) . '-o">' . esc_html__( 'Order number', 'theme2exsel-platform-bridge' ) . '</label><input id="' . esc_attr( $id ) . '-o" name="order_number" inputmode="numeric" required aria-required="true" maxlength="12"></p>';
	$html   .= '<p><label for="' . esc_attr( $id ) . '-m">' . esc_html__( 'Marketplace country', 'theme2exsel-platform-bridge' ) . '</label><select id="' . esc_attr( $id ) . '-m" name="market" required>';
	foreach ( $markets as $m ) {
		$html .= '<option value="' . esc_attr( $m ) . '">' . esc_html( $m ) . '</option>';
	}
	$html .= '</select></p><p><label for="' . esc_attr( $id ) . '-e">' . esc_html__( 'Where your seller business is established', 'theme2exsel-platform-bridge' ) . '</label><select id="' . esc_attr( $id ) . '-e" name="establishment">';
	foreach ( $est as $v => $label ) {
		$html .= '<option value="' . esc_attr( $v ) . '">' . esc_html( $label ) . '</option>';
	}
	$html .= '</select></p><p><label for="' . esc_attr( $id ) . '-f">' . esc_html__( 'File (CSV or XLSX, one worksheet, up to 500 rows and 5 MB)', 'theme2exsel-platform-bridge' ) . '</label><input id="' . esc_attr( $id ) . '-f" type="file" name="file" accept=".csv,.xlsx" required></p>';
	$html .= '<p><button type="submit">' . esc_html__( 'Upload', 'theme2exsel-platform-bridge' ) . '</button></p><p class="t2xb-status" role="status" aria-live="polite"></p></form>';
	return $html;
}

/** [t2xb_reports]: every report the existing YouSell authorisation allows this customer. */
function t2xb_shortcode_reports() {
	if ( ! t2xb_site_ok() ) {
		return '';
	}
	if ( ! is_user_logged_in() ) {
		return '<p class="t2xb-note">' . esc_html__( 'Sign in to see your reports.', 'theme2exsel-platform-bridge' ) . '</p>';
	}
	$rows = t2xb_user_reports( get_current_user_id() );
	if ( ! $rows ) {
		return '<p class="t2xb-note" role="status">' . esc_html__( 'No reports are ready yet.', 'theme2exsel-platform-bridge' ) . '</p>';
	}
	$html = '<ul class="t2xb-reports">';
	foreach ( $rows as $r ) {
		$html .= '<li><span>' . esc_html( $r['title'] ) . '</span> <small>' . esc_html( $r['date'] ) . '</small> <a href="' . esc_url( $r['url'] ) . '">' . esc_html__( 'Download', 'theme2exsel-platform-bridge' ) . '</a></li>';
	}
	return $html . '</ul>';
}
