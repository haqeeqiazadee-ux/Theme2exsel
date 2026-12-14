<?php
defined( 'ABSPATH' ) || exit;
get_header();
while ( have_posts() ) :
	the_post();
	global $product;
	$product = wc_get_product( get_the_ID() );
	if ( ! $product ) { continue; }
	?>
<main id="main">
<?php do_action( 'woocommerce_before_single_product' ); ?>
<?php if ( post_password_required() ) : echo get_the_password_form(); else : ?>
<div class="ys-service-heading"><nav aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/price-plans/">Services & prices</a> / <?php the_title(); ?></nav><h1><?php the_title(); ?></h1>
<div class="ys-service-short"><?php echo apply_filters( 'woocommerce_short_description', $product->get_short_description() ); ?></div>
<?php if ( function_exists( 'ys_e5_gated' ) && ys_e5_gated( $product ) ) : ?>
<div class="ys-gate"><strong>Opening soon.</strong> Paid packages are not on sale yet. <a href="mailto:admin@yousell.online">Ask us about this package</a>, or try the <a href="/free-profit-passport/">free profit passport</a>.</div>
<?php elseif ( $product->is_purchasable() ) : woocommerce_template_single_add_to_cart(); endif; ?>
</div>
<?php the_content(); endif; ?>
</main>
<?php do_action( 'woocommerce_after_single_product' ); endwhile; get_footer(); ?>
