<?php
/**
 * The fallback template: posts and archives in the site shell.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();
?>
<main id="main" class="wrap page-main">
	<?php theme2exsel_breadcrumb(); ?>
	<h1 class="ttl">
		<?php
		if ( is_home() && ! is_front_page() ) {
			echo esc_html( theme2exsel_display_identity( get_the_title(), __( 'Articles', 'theme2exsel' ) ) );
		} elseif ( is_archive() ) {
			echo esc_html( theme2exsel_display_identity( get_the_archive_title(), __( 'Archive', 'theme2exsel' ) ) );
		} elseif ( is_singular() ) {
			echo esc_html( theme2exsel_display_identity( get_the_title(), __( 'Article', 'theme2exsel' ) ) );
		} else {
			echo esc_html( theme2exsel_site_name() );
		}
		?>
	</h1>
	<?php if ( have_posts() ) : ?>
	<div class="rows posts">
		<?php
		while ( have_posts() ) :
			the_post();
			?>
		<article id="post-<?php the_ID(); ?>" <?php post_class( 'row row--post' ); ?>>
			<?php if ( has_post_thumbnail() ) : ?>
				<a class="row__post-image" href="<?php the_permalink(); ?>"><?php the_post_thumbnail( 'medium_large' ); ?></a>
			<?php endif; ?>
			<div class="row__body">
				<?php if ( is_singular() ) : ?>
				<div class="entry-content"><?php echo theme2exsel_dmcc_clean_html( apply_filters( 'the_content', get_the_content() ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped,WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- sanitised and gated. ?></div>
				<?php wp_link_pages( array( 'before' => '<nav class="pager">', 'after' => '</nav>' ) ); ?>
				<?php if ( 'post' === get_post_type() && has_tag() ) : ?>
					<?php the_tags( '<div class="post-tags">', ' ', '</div>' ); ?>
				<?php endif; ?>
				<?php else : ?>
				<h2 class="row__ttl"><a href="<?php the_permalink(); ?>"><?php echo esc_html( theme2exsel_display_identity( get_the_title(), __( 'Article', 'theme2exsel' ) ) ); ?></a></h2>
				<p class="row__facts"><span><small><?php esc_html_e( 'Published', 'theme2exsel' ); ?></small><b><?php echo esc_html( get_the_date( 'Y-m-d' ) ); ?></b></span></p>
				<p class="row__sum"><?php echo esc_html( theme2exsel_dmcc_clean( get_the_excerpt() ) ); ?></p>
				<?php endif; ?>
			</div>
		</article>
			<?php
			if ( is_singular() && ( comments_open() || get_comments_number() ) ) {
				comments_template();
			}
		endwhile;
		?>
	</div>
		<?php
		the_posts_pagination(
			array(
				'class'     => 'pager',
				'prev_text' => '&larr; ' . esc_html__( 'Previous', 'theme2exsel' ),
				'next_text' => esc_html__( 'Next', 'theme2exsel' ) . ' &rarr;',
			)
		);
	else :
		?>
	<p class="answer"><?php esc_html_e( 'Nothing is published here yet.', 'theme2exsel' ); ?></p>
		<?php
		get_template_part( 'searchform' );
	endif;
	?>
</main>
<?php
get_footer();
