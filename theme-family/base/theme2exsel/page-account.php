<?php
/**
 * Template Name: theme2exsel trade account
 * Description: The account area in the theme shell around WooCommerce's classic
 * [woocommerce_my_account]. Used automatically on the My account page (inc/setup.php) unless
 * another template is assigned.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();

if ( is_user_logged_in() ) {
	$theme2exsel_user   = wp_get_current_user();
	$theme2exsel_answer = sprintf(
		/* translators: %s: customer's display name */
		esc_html__( 'Signed in as %s. Orders, addresses and account details are on the tabs below.', 'theme2exsel' ),
		'<b>' . esc_html( $theme2exsel_user->display_name ) . '</b>'
	);
} else {
	$theme2exsel_answer = esc_html__( 'Sign in, or register for a trade account, to see your orders, addresses and trade terms.', 'theme2exsel' );
}

theme2exsel_commerce_shell( 'account', __( 'Your trade account', 'theme2exsel' ), $theme2exsel_answer );
theme2exsel_commerce_trust( array( 2, 3, 7, 8 ) );
?>
</main>
<?php
theme2exsel_assistant_slot( 'account' );
get_footer();
