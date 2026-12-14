<?php
/**
 * Not found: say so, offer the search, the largest departments and a person.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();
?>
<main id="main" class="wrap page-main">
	<?php theme2exsel_breadcrumb(); ?>
	<div class="cat__head">
		<h1 class="ttl"><?php esc_html_e( 'Page not found', 'theme2exsel' ); ?></h1>
		<p class="answer"><?php theme2exsel_has_human_route() ? esc_html_e( 'That address does not lead to a page on this store. Search the catalogue, start from a department, or ask a person.', 'theme2exsel' ) : esc_html_e( 'That address does not lead to a page on this store. Search the catalogue or start from a department.', 'theme2exsel' ); ?></p>
	</div>
	<section class="help" aria-labelledby="nf404-h">
		<h2 class="band__h" id="nf404-h"><?php esc_html_e( 'Find what you were looking for', 'theme2exsel' ); ?></h2>
		<div class="help__grid">
			<div><h3><?php esc_html_e( 'Search the catalogue', 'theme2exsel' ); ?></h3><?php get_template_part( 'searchform' ); ?></div>
			<?php $theme2exsel_largest = theme2exsel_top_departments( 8 ); ?>
			<?php if ( $theme2exsel_largest ) : ?>
			<div><h3><?php esc_html_e( 'Largest departments by item count', 'theme2exsel' ); ?></h3><ul class="tree">
				<?php foreach ( $theme2exsel_largest as $theme2exsel_d ) : ?>
				<li><a href="<?php echo esc_url( $theme2exsel_d['url'] ); ?>"><?php echo esc_html( $theme2exsel_d['name'] ); ?><small><?php echo esc_html( number_format_i18n( $theme2exsel_d['count'] ) ); ?></small></a></li>
				<?php endforeach; ?>
			</ul></div>
			<?php endif; ?>
			<?php $theme2exsel_person = theme2exsel_person_url( __( 'Question from the website', 'theme2exsel' ) ); ?>
			<?php if ( '' !== $theme2exsel_person ) : ?>
			<div><h3><?php esc_html_e( 'Ask a person', 'theme2exsel' ); ?></h3><p><?php esc_html_e( 'Tell us what you need; a person replies.', 'theme2exsel' ); ?></p><p class="help__acts"><a class="btn btn--secondary" href="<?php echo esc_url( $theme2exsel_person, array( 'mailto', 'http', 'https' ) ); ?>" rel="nofollow"><?php esc_html_e( 'Ask a person', 'theme2exsel' ); ?></a></p></div>
			<?php endif; ?>
		</div>
	</section>
</main>
<?php
theme2exsel_assistant_slot( 'page' );
get_footer();
