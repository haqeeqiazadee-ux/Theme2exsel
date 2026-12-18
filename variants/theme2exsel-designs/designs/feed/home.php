<?php
/** Feed home: intro, category strip, tall tiles, how quotes work (quote mode). @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

$t2xd_all = t2xd_products( 20 );
if ( ! $t2xd_all ) {
	t2xd_empty_home();
	return;
}
?>
<section class="t2xd-intro">
	<h1><?php echo esc_html( theme2exsel_site_name() ); ?></h1>
	<p><?php echo esc_html( t2xd_quote_only() ? __( 'Pick a product, tell us the quantity and we send you a quote. Delivery details come with the quote.', 'theme2exsel-designs' ) : __( 'Pick a product and order it online.', 'theme2exsel-designs' ) ); ?></p>
</section>
<?php
t2xd_feed_categories();
?>
<section class="t2xd-feed" id="feed" aria-labelledby="t2xd-feed-h">
	<h2 id="t2xd-feed-h"><?php esc_html_e( 'Products', 'theme2exsel-designs' ); ?></h2>
	<?php echo t2xd_retail() && theme2exsel_show_prices() ? '<p class="t2xd-delivery">' . esc_html( t2xd_delivery() ) . '</p>' : ''; ?>
	<ul class="t2xd-tiles">
		<?php array_map( 't2xd_feed_tile', $t2xd_all ); ?>
	</ul>
</section>
<?php if ( t2xd_quote_only() ) : ?>
	<section class="t2xd-how" id="how" aria-labelledby="t2xd-how-h">
		<h2 id="t2xd-how-h"><?php esc_html_e( 'How quotes work', 'theme2exsel-designs' ); ?></h2>
		<ol>
			<li><h3><?php esc_html_e( 'Pick a product', 'theme2exsel-designs' ); ?></h3><p><?php esc_html_e( 'Open any tile and choose how many you need.', 'theme2exsel-designs' ); ?></p></li>
			<li><h3><?php esc_html_e( 'Ask for a quote', 'theme2exsel-designs' ); ?></h3><p><?php esc_html_e( 'Send the request. No payment is taken.', 'theme2exsel-designs' ); ?></p></li>
			<li><h3><?php esc_html_e( 'Get your quote', 'theme2exsel-designs' ); ?></h3><p><?php esc_html_e( 'We reply with the price. Delivery details come with the quote.', 'theme2exsel-designs' ); ?></p></li>
		</ol>
	</section>
<?php endif; ?>
