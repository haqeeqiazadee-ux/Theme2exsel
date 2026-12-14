<?php
/** Product-independent country homepage for translated storefront themes. */
defined( 'ABSPATH' ) || exit;

function theme2exsel_locale_home_demo() {
	$shop = theme2exsel_route( 'shop' );
	$account = theme2exsel_route( 'account' );
	$about = theme2exsel_route( 'about' );
	$contact = theme2exsel_route( 'contact' );
	$delivery = theme2exsel_route( 'dropship' );
	$home = function_exists( 'pll_home_url' ) ? pll_home_url( pll_current_language( 'slug' ) ) : home_url( '/' );
	$features = array(
		array( __( 'Find a product', 'theme2exsel' ), $shop, '01', 'blue' ),
		array( __( 'Request a quote', 'theme2exsel' ), $contact, '02', 'orange' ),
		array( __( 'Trade account', 'theme2exsel' ), $account, '03', 'purple' ),
		array( __( 'How trade buying works', 'theme2exsel' ), $delivery, '04', 'lavender' ),
		array( __( 'About us', 'theme2exsel' ), $about, '05', 'ink' ),
		array( __( 'Contact us', 'theme2exsel' ), $contact, '06', 'teal' ),
	);
	$cards = array(
		array( __( 'Shop by department', 'theme2exsel' ), array( $features[0], $features[1], $features[2], $features[3] ) ),
		array( __( 'How trade buying works', 'theme2exsel' ), array( $features[3], $features[4], $features[5], $features[1] ) ),
		array( __( 'Trade account', 'theme2exsel' ), array( $features[2], $features[0], $features[5], $features[4] ) ),
		array( __( 'About us', 'theme2exsel' ), array( $features[4], $features[5], $features[3], $features[2] ) ),
	);
	?>
<main id="main" class="home locale-home">
	<section class="locale-home__hero wrap" aria-label="<?php esc_attr_e( 'Featured departments', 'theme2exsel' ); ?>">
		<?php foreach ( $features as $feature ) : ?>
		<a class="locale-home__tile locale-home__tile--<?php echo esc_attr( $feature[3] ); ?>" href="<?php echo esc_url( $feature[1] ?: $home ); ?>">
			<span class="locale-home__tile-copy"><strong><?php echo esc_html( $feature[0] ); ?></strong><span class="locale-home__cta"><?php esc_html_e( 'See more', 'theme2exsel' ); ?> →</span></span>
			<span class="locale-home__tile-art" aria-hidden="true"><span><?php echo esc_html( $feature[2] ); ?></span></span>
		</a>
		<?php endforeach; ?>
	</section>
	<div class="gd gd--lead"><div class="wrap">
		<section class="locale-home__cards" id="departments" aria-label="<?php esc_attr_e( 'Shop by department', 'theme2exsel' ); ?>">
		<?php foreach ( $cards as $card ) : ?>
		<div class="locale-home__card"><h2><?php echo esc_html( $card[0] ); ?></h2><div class="locale-home__links">
			<?php foreach ( $card[1] as $item ) : ?>
			<a href="<?php echo esc_url( $item[1] ?: $home ); ?>"><span class="locale-home__link-art" aria-hidden="true"><?php echo esc_html( $item[2] ); ?></span><span><?php echo esc_html( $item[0] ); ?></span></a>
			<?php endforeach; ?>
		</div></div>
		<?php endforeach; ?>
		</section>
		<section class="ab locale-home__intro" aria-labelledby="locale-intro"><div class="ab__main">
			<p class="ab__kick"><?php echo esc_html( (string) wp_parse_url( home_url(), PHP_URL_HOST ) ); ?></p><h1 id="locale-intro"><?php echo esc_html( get_bloginfo( 'name' ) ); ?></h1>
			<p class="answer"><?php esc_html_e( 'Price on enquiry, single units welcome: build a quote list and we reply with trade pricing.', 'theme2exsel' ); ?></p>
			<p class="ab__cta"><a class="btn btn--primary" href="<?php echo esc_url( $shop ); ?>"><?php esc_html_e( 'Find a product', 'theme2exsel' ); ?></a>
			<a class="btn btn--secondary" href="<?php echo esc_url( $delivery ); ?>"><?php esc_html_e( 'How trade buying works', 'theme2exsel' ); ?></a></p>
		</div><div class="ab__help"><h2 class="ab__h2"><?php esc_html_e( 'How can we help?', 'theme2exsel' ); ?></h2>
			<p class="help__chips"><a class="help__chip" href="<?php echo esc_url( $about ); ?>"><?php esc_html_e( 'About us', 'theme2exsel' ); ?></a>
			<a class="help__chip" href="<?php echo esc_url( $contact ); ?>"><?php esc_html_e( 'Contact us', 'theme2exsel' ); ?></a></p>
		</div></section>
	</div></div>
	<?php theme2exsel_signin_strip(); ?>
</main>
	<?php
	theme2exsel_assistant_slot( 'home' );
}
