<?php
defined( 'ABSPATH' ) || exit;
get_header();
while ( have_posts() ) :
	the_post();
	$content = get_the_content();
	$is_service_layout = false !== strpos( $content, 'class="ys' );
	$is_commerce = function_exists( 'is_woocommerce' ) && ( is_cart() || is_checkout() || is_account_page() );
	?>
<main id="main" class="<?php echo $is_service_layout ? 'ys-page' : ( $is_commerce ? 'ys-commerce' : 'ys-document' ); ?>">
<?php if ( ! $is_service_layout ) : ?><h1><?php the_title(); ?></h1><?php endif; ?>
<div class="entry-content"><?php the_content(); ?></div>
</main>
<?php endwhile; get_footer(); ?>
