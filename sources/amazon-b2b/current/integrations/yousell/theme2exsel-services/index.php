<?php defined( 'ABSPATH' ) || exit; get_header(); ?>
<main id="main" class="ys-document"><h1><?php echo is_search() ? 'Search results' : 'Seller notes'; ?></h1>
<?php while ( have_posts() ) : the_post(); ?>
<article class="ys-index-item"><h2><a href="<?php the_permalink(); ?>"><?php the_title(); ?></a></h2><?php the_excerpt(); ?></article>
<?php endwhile; the_posts_pagination(); ?></main><?php get_footer(); ?>
