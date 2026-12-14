<?php
/**
 * A page: breadcrumb, title and content in the site shell.
 *
 * Two page layouts are offered in the editor's Template menu (registered in inc/setup.php):
 * "Legal page" (a titled header and an "On this page" contents list built from the h2 headings; the wording
 * is printed as written, only sanitised) and "Centred page" (one centred, readable column for About,
 * Contact, enquiry and block-pattern pages). WordPress has no separate file for either, so it renders this
 * file, which picks the layout from the page's template setting.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

if ( file_exists( get_template_directory() . '/inc/legal-review-notices.php' ) ) {
	require_once get_template_directory() . '/inc/legal-review-notices.php';
}

$theme2exsel_layout = theme2exsel_page_layout();

get_header();

if ( 'legal' === $theme2exsel_layout ) :
	while ( have_posts() ) :
		the_post();
		list( $theme2exsel_html, $theme2exsel_toc ) = theme2exsel_legal_contents( apply_filters( 'the_content', get_the_content() ) ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core content filter.
		$theme2exsel_nav = count( $theme2exsel_toc ) > 1;
		?>
<main id="main" class="<?php echo esc_attr( 'wrap t2x-legal' . ( $theme2exsel_nav ? ' t2x-legal--toc' : '' ) ); ?>">
		<?php theme2exsel_breadcrumb(); ?>
	<header class="t2x-legal__head">
		<p class="t2x-legal__eyebrow"><?php esc_html_e( 'Legal', 'theme2exsel' ); ?></p>
		<h1><?php echo esc_html( get_the_title() ); ?></h1>
		<p class="t2x-legal__meta">
			<?php
			/* translators: %s: date the page was last changed */
			printf( esc_html__( 'Last updated %s', 'theme2exsel' ), esc_html( get_the_modified_date() ) );
			?>
		</p>
	</header>
	<div class="t2x-legal__layout">
		<?php if ( $theme2exsel_nav ) : ?>
		<nav class="t2x-legal__toc" aria-label="<?php esc_attr_e( 'On this page', 'theme2exsel' ); ?>">
			<p><?php esc_html_e( 'On this page', 'theme2exsel' ); ?></p>
			<ol>
				<?php foreach ( $theme2exsel_toc as $theme2exsel_item ) : ?>
				<li><a href="#<?php echo esc_attr( $theme2exsel_item[0] ); ?>"><?php echo esc_html( $theme2exsel_item[1] ); ?></a></li>
				<?php endforeach; ?>
			</ol>
		</nav>
		<?php endif; ?>
		<article id="post-<?php the_ID(); ?>" <?php post_class( 't2x-legal__body entry-content' ); ?>>
			<?php echo wp_kses_post( $theme2exsel_html ); ?>
		</article>
	</div>
</main>
		<?php
	endwhile;
else :
	?>
<main id="main" class="<?php echo esc_attr( 'centred' === $theme2exsel_layout ? 'wrap t2x-centred' : 'wrap page-main' ); ?>">
	<?php theme2exsel_breadcrumb(); ?>
	<?php
	while ( have_posts() ) :
		the_post();
		$is_legal_review = function_exists( 'theme2exsel_legal_review_notice' )
			&& 'public_review_draft' === get_post_meta( get_the_ID(), '_exsel_legal_publication_status', true );
		$content         = apply_filters( 'the_content', get_the_content() ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core content filter.
		?>
	<article id="post-<?php the_ID(); ?>" <?php post_class( 'entry' ); ?>>
		<?php if ( $is_legal_review ) : ?>
			<div class="legal-review-notice" role="note">
				<strong><?php echo esc_html( get_the_title() ); ?></strong>
				<p><?php echo esc_html( theme2exsel_legal_review_notice( function_exists( 'pll_current_language' ) ? pll_current_language( 'slug' ) : 'en' ) ); ?></p>
			</div>
		<?php endif; ?>
		<?php if ( 'centred' !== $theme2exsel_layout || ! preg_match( '/<h1[\s>]/i', $content ) ) : ?>
		<h1 class="ttl"><?php echo esc_html( $is_legal_review ? get_the_title() : theme2exsel_display_identity( get_the_title(), __( 'Page', 'theme2exsel' ) ) ); ?></h1>
		<?php endif; ?>
		<div class="entry-content">
			<?php
			if ( $is_legal_review ) {
				// Legal clauses must not be removed by the catalogue claim scrubber.
				echo wp_kses_post( $content );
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
endif;

theme2exsel_assistant_slot( 'page' );
get_footer();
