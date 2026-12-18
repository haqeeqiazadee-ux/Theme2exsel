<?php
/** Feed product: media first, chips, quote panel or basket, phone bar, specs, more like it. @package theme2exsel-designs */
defined( 'ABSPATH' ) || exit;

global $product;
$t2xd_price = t2xd_price( $product, 'buybox' );
$t2xd_desc  = t2xd_description();
$t2xd_cats  = t2xd_term_names( $product, 'product_cat', 6 );
$t2xd_tags  = t2xd_term_names( $product, 'product_tag', 6 );
$t2xd_short = wp_trim_words( wp_strip_all_tags( theme2exsel_dmcc_clean( (string) $product->get_short_description() ) ), 30 );
// The phone bar points at the buy box: only when there is a quote button or something to buy.
$t2xd_bar = t2xd_quote_only() ? __( 'Ask for a quote', 'theme2exsel-designs' ) : ( '' !== $t2xd_price && $product->is_purchasable() && $product->is_in_stock() && ! $product->is_type( array( 'grouped', 'external' ) ) ? __( 'Add to basket', 'theme2exsel-designs' ) : '' );
theme2exsel_breadcrumb();
?>
<div class="t2xd-pdp">
	<div class="t2xd-media"><?php t2xd_gallery( $product ); ?></div>
	<div class="t2xd-info">
		<?php echo $t2xd_cats ? '<span class="t2xd-eyebrow">' . esc_html( $t2xd_cats[0] ) . '</span>' : ''; ?>
		<h1><?php echo esc_html( theme2exsel_product_title( $product ) ); ?></h1>
		<?php echo '' === $t2xd_short ? '' : '<p class="t2xd-lede">' . esc_html( $t2xd_short ) . '</p>'; ?>
		<?php echo wp_kses_post( $t2xd_price . t2xd_moq_html( $product, 'buybox' ) ); ?>
		<?php if ( $t2xd_cats || $t2xd_tags ) : ?>
			<h2><?php esc_html_e( 'Key points', 'theme2exsel-designs' ); ?></h2>
			<ul class="t2xd-chips">
				<?php
				foreach ( array_unique( array_merge( $t2xd_cats, $t2xd_tags ) ) as $t2xd_chip ) {
					echo '<li><span>' . esc_html( $t2xd_chip ) . '</span></li>';
				}
				?>
			</ul>
		<?php endif; ?>
		<div class="t2xd-buybox">
			<?php t2xd_buy( $product ); ?>
			<?php t2xd_product_tools(); ?>
			<?php if ( t2xd_quote_only() ) : ?>
				<p class="t2xd-note"><?php esc_html_e( 'No payment is taken now. We reply with a quote; delivery details come with the quote.', 'theme2exsel-designs' ); ?></p>
			<?php endif; ?>
		</div>
		<?php if ( '' !== $t2xd_desc ) : ?>
			<h2><?php esc_html_e( 'About it', 'theme2exsel-designs' ); ?></h2>
			<div class="t2xd-panel"><?php echo $t2xd_desc; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cleaned by the parent gate. ?></div>
		<?php endif; ?>
		<?php
		if ( $product->get_attributes() ) {
			t2xd_specs( $product );
		}
		t2xd_more( $product );
		?>
	</div>
</div>
<?php if ( '' !== $t2xd_bar ) : ?>
	<div class="t2xd-bar" role="region" aria-label="<?php esc_attr_e( 'Quick action', 'theme2exsel-designs' ); ?>">
		<span class="t2xd-bar__name" aria-hidden="true"><?php echo esc_html( theme2exsel_product_title( $product ) ); ?></span>
		<a class="btn btn--primary" href="#col-buybox"><?php echo esc_html( $t2xd_bar ); ?></a>
	</div>
<?php
endif;
t2xd_grid( t2xd_related( $product, 4 ), __( 'More like this', 'theme2exsel-designs' ) );
