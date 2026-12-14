<?php
/**
 * A page: breadcrumb, title and content in the site shell.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

require_once get_template_directory() . '/inc/legal-review-notices.php';

get_header();
?>
<main id="main" class="wrap page-main">
	<?php theme2exsel_breadcrumb(); ?>
	<?php
	while ( have_posts() ) :
		the_post();
		$is_legal_review = 'public_review_draft' === get_post_meta( get_the_ID(), '_exsel_legal_publication_status', true );
		?>
	<article id="post-<?php the_ID(); ?>" <?php post_class( 'entry' ); ?>>
		<?php if ( $is_legal_review ) : ?>
			<div class="legal-review-notice" role="note">
				<strong><?php echo esc_html( get_the_title() ); ?></strong>
				<p><?php echo esc_html( theme2exsel_legal_review_notice( function_exists( 'pll_current_language' ) ? pll_current_language( 'slug' ) : 'en' ) ); ?></p>
			</div>
		<?php endif; ?>
		<h1 class="ttl"><?php echo esc_html( $is_legal_review ? get_the_title() : theme2exsel_display_identity( get_the_title(), __( 'Page', 'theme2exsel' ) ) ); ?></h1>
		<div class="entry-content">
			<?php
			$content = apply_filters( 'the_content', get_the_content() ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core content filter.
			if ( $is_legal_review ) {
				// Legal clauses must not be removed by the catalogue claim scrubber.
				echo wp_kses_post( $content ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- sanitised legal HTML.
			} else {
				echo theme2exsel_dmcc_clean_html( $content ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- sanitised and gated.
			}
			wp_link_pages(
				array(
					'before' => '<nav class="pager" aria-label="' . esc_attr__( 'Page', 'theme2exsel' ) . '">',
					'after'  => '</nav>',
				)
			);
			?>
		</div>
	</article>
		<?php
		if ( comments_open() || get_comments_number() ) {
			comments_template();
		}
	endwhile;
	?>
</main>
<?php
theme2exsel_assistant_slot( 'page' );
get_footer();
