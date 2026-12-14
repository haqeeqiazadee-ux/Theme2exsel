<?php
/**
 * Search results. While the department page v2 layout is on, product results render in it
 * (template-parts/results-v2.php: filter rail, sort, live filtering over every result) followed by
 * the "Didn't find it?" band (founder 2026-11-13). Otherwise: product rows, a refinement sidebar
 * built from the results on this page and the same band. No results: a state that offers other
 * words, the largest departments and a person.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();

global $wp_query;
$theme2exsel_q     = theme2exsel_dmcc_clean( get_search_query( false ) );
$theme2exsel_total = (int) $wp_query->found_posts;
$theme2exsel_wc    = theme2exsel_wc_active();
theme2exsel_provenance( theme2exsel_catalogue_provenance() );

// Brands and departments among the results on this page (the refinements narrow what is loaded).
$theme2exsel_brands = array();
$theme2exsel_depts  = array();
$theme2exsel_in     = 0;
if ( $theme2exsel_wc ) {
	foreach ( (array) $wp_query->posts as $theme2exsel_post ) {
		$theme2exsel_p = wc_get_product( $theme2exsel_post );
		if ( ! theme2exsel_product_listable( $theme2exsel_p ) ) {
			continue;
		}
		$theme2exsel_b = theme2exsel_product_brand( $theme2exsel_p );
		if ( $theme2exsel_b ) {
			$theme2exsel_brands[ $theme2exsel_b ] = isset( $theme2exsel_brands[ $theme2exsel_b ] ) ? $theme2exsel_brands[ $theme2exsel_b ] + 1 : 1;
		}
		$theme2exsel_in += $theme2exsel_p->is_in_stock() ? 1 : 0;
		$theme2exsel_terms = wc_get_product_terms( $theme2exsel_p->get_id(), 'product_cat', array( 'orderby' => 'parent', 'order' => 'DESC' ) );
		if ( $theme2exsel_terms && '' !== theme2exsel_term_label( $theme2exsel_terms[0] ) ) {
			$theme2exsel_t = $theme2exsel_terms[0];
			if ( ! isset( $theme2exsel_depts[ $theme2exsel_t->term_id ] ) ) {
				$theme2exsel_depts[ $theme2exsel_t->term_id ] = array( 'term' => $theme2exsel_t, 'n' => 0 );
			}
			++$theme2exsel_depts[ $theme2exsel_t->term_id ]['n'];
		}
	}
	arsort( $theme2exsel_brands );
	uasort(
		$theme2exsel_depts,
		function ( $a, $b ) {
			return $b['n'] - $a['n'];
		}
	);
}
$theme2exsel_top_dept = $theme2exsel_depts ? reset( $theme2exsel_depts ) : null;
$theme2exsel_page_url = theme2exsel_product_search_url( $theme2exsel_q );
$theme2exsel_v2       = have_posts() && function_exists( 'theme2exsel_listv2_active' ) && theme2exsel_listv2_active() && ! empty( theme2exsel_listv2_scope()['ids'] );
/* translators: %s: search query */
$theme2exsel_subj = sprintf( __( 'Product enquiry: %s', 'theme2exsel' ), $theme2exsel_q );
?>
<?php if ( $theme2exsel_v2 ) : ?>
	<?php ob_start(); // the help band, printed after the v2 results. ?>
<?php else : ?>
<main id="main" class="wrap">
	<?php theme2exsel_breadcrumb(); ?>
<?php endif; ?>
	<?php if ( have_posts() ) : ?>
		<?php if ( ! $theme2exsel_v2 ) : ?>
	<div class="<?php echo esc_attr( ( $theme2exsel_depts || $theme2exsel_brands ) ? 'cat' : 'cat cat--no-ref' ); ?>">
		<div class="cat__head">
			<h1 class="ttl">
				<?php
				/* translators: %s: search query */
				echo esc_html( sprintf( __( 'Results for “%s”', 'theme2exsel' ), $theme2exsel_q ) );
				?>
			</h1>
			<p class="answer">
				<?php
				/* translators: 1: number of results, 2: query, 3: site */
				$theme2exsel_line = sprintf( _n( '%1$s result for “%2$s” at %3$s', '%1$s results for “%2$s” at %3$s', $theme2exsel_total, 'theme2exsel' ), number_format_i18n( $theme2exsel_total ), $theme2exsel_q, theme2exsel_site_name() );
				if ( $theme2exsel_brands ) {
					/* translators: %s: brand names */
					$theme2exsel_line .= sprintf( __( ', led by %s', 'theme2exsel' ), implode( ', ', array_slice( array_keys( $theme2exsel_brands ), 0, 3 ) ) );
				}
				$theme2exsel_line .= theme2exsel_show_prices()
					? __( '. Add to your basket, or build a quote list and we reply with trade terms.', 'theme2exsel' ) . ' ' . theme2exsel_price_basis_sentence()
					: __( '. Pricing is on enquiry: add items to a quote list and we reply with trade pricing.', 'theme2exsel' );
				echo esc_html( $theme2exsel_line );
				?>
			</p>
			<div class="kf" aria-label="<?php esc_attr_e( 'Key facts', 'theme2exsel' ); ?>">
				<div><small><?php esc_html_e( 'Results', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( $theme2exsel_total ) ); ?></b></div>
				<?php if ( $theme2exsel_brands ) : ?>
				<div><small><?php esc_html_e( 'Brands on this page', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( count( $theme2exsel_brands ) ) ); ?></b></div>
				<?php endif; ?>
				<?php if ( $theme2exsel_depts ) : ?>
				<div><small><?php esc_html_e( 'Departments on this page', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( count( $theme2exsel_depts ) ) ); ?></b></div>
				<?php endif; ?>
				<?php if ( $theme2exsel_wc ) : ?>
				<div><small><?php esc_html_e( 'In stock on this page', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( $theme2exsel_in ) ); ?></b></div>
				<?php endif; ?>
			</div>
		</div>
		<?php if ( $theme2exsel_depts || $theme2exsel_brands ) : ?>
		<button type="button" class="btn btn--secondary ref__toggle" id="ref-toggle" aria-expanded="false" aria-controls="ref"><?php esc_html_e( 'Refine results', 'theme2exsel' ); ?></button>
		<aside class="ref" id="ref" aria-label="<?php esc_attr_e( 'Refine results', 'theme2exsel' ); ?>">
			<?php if ( $theme2exsel_depts ) : ?>
			<h2 class="ref__h"><?php esc_html_e( 'Department', 'theme2exsel' ); ?></h2>
			<ul class="tree">
				<?php foreach ( array_slice( $theme2exsel_depts, 0, 12 ) as $theme2exsel_d ) : ?>
					<?php $theme2exsel_link = get_term_link( $theme2exsel_d['term'] ); ?>
					<?php if ( ! is_wp_error( $theme2exsel_link ) ) : ?>
				<li><a href="<?php echo esc_url( $theme2exsel_link ); ?>"><?php echo esc_html( theme2exsel_term_label( $theme2exsel_d['term'] ) ); ?><small><?php echo esc_html( number_format_i18n( $theme2exsel_d['n'] ) ); ?></small></a></li>
					<?php endif; ?>
				<?php endforeach; ?>
			</ul>
			<?php endif; ?>
			<?php if ( $theme2exsel_brands ) : ?>
			<details class="ref__grp" open><summary><?php esc_html_e( 'Brand', 'theme2exsel' ); ?></summary><ul class="facet">
				<?php foreach ( array_slice( $theme2exsel_brands, 0, 14, true ) as $theme2exsel_brand => $theme2exsel_n ) : ?>
				<li><label><input type="checkbox" name="brand" value="<?php echo esc_attr( $theme2exsel_brand ); ?>" data-facet="brand"> <?php echo esc_html( $theme2exsel_brand ); ?><small><?php echo esc_html( number_format_i18n( $theme2exsel_n ) ); ?></small></label></li>
				<?php endforeach; ?>
			</ul></details>
			<?php endif; ?>
			<details class="ref__grp" open><summary><?php esc_html_e( 'Availability', 'theme2exsel' ); ?></summary><ul class="facet">
				<li><label><input type="checkbox" name="instock" value="1" data-facet="instock"> <?php esc_html_e( 'In stock now', 'theme2exsel' ); ?><small><?php echo esc_html( number_format_i18n( $theme2exsel_in ) ); ?></small></label></li>
			</ul></details>
			<p class="ref__note"><?php esc_html_e( 'Filters narrow the results already loaded on this page; the links above open the full department lists.', 'theme2exsel' ); ?></p>
		</aside>
		<?php endif; ?>
		<section class="results" id="results" aria-labelledby="results-h">
			<h2 class="vh" id="results-h"><?php esc_html_e( 'Results', 'theme2exsel' ); ?></h2>
			<?php
			/* translators: %s: search query */
			theme2exsel_listing_strip( sprintf( __( 'results for “%s”', 'theme2exsel' ), $theme2exsel_q ) );
			?>
			<div class="rows" id="rows">
				<?php
				while ( have_posts() ) {
					the_post();
					if ( $theme2exsel_wc && 'product' === get_post_type() ) {
						wc_get_template_part( 'content', 'product' );
					} else {
						echo '<article class="row row--post" data-pos="' . esc_attr( (string) theme2exsel_loop_position() ) . '"><div class="row__body"><h3 class="row__ttl"><a href="' . esc_url( get_permalink() ) . '">' . esc_html( theme2exsel_display_identity( get_the_title(), __( 'Article', 'theme2exsel' ) ) ) . '</a></h3><p class="row__sum">' . esc_html( theme2exsel_dmcc_clean( get_the_excerpt() ) ) . '</p></div></article>';
					}
				}
				?>
			</div>
			<?php
			theme2exsel_scroll_controls();
			theme2exsel_pager();
			?>
		</section>
	</div>
		<?php endif; ?>
	<section class="help" id="not-found" aria-labelledby="nf-h">
		<h2 class="band__h" id="nf-h"><?php esc_html_e( 'Didn’t find it?', 'theme2exsel' ); ?></h2>
		<p class="band__sub"><?php theme2exsel_has_human_route() ? esc_html_e( 'Narrow these results, browse the department, or ask a person.', 'theme2exsel' ) : esc_html_e( 'Narrow these results or browse the department.', 'theme2exsel' ); ?></p>
		<div class="help__grid">
			<div><h3><?php esc_html_e( 'Refine within these results', 'theme2exsel' ); ?></h3>
				<form class="help__form" action="<?php echo esc_url( function_exists( 'pll_home_url' ) ? pll_home_url() : home_url( '/' ) ); ?>" method="get"><label for="refine-q"><?php esc_html_e( 'Add words to narrow these results', 'theme2exsel' ); ?></label><div class="as__row"><input id="refine-q" type="search" name="s" value="<?php echo esc_attr( $theme2exsel_q . ' ' ); ?>" data-q="<?php echo esc_attr( $theme2exsel_q ); ?>" autocomplete="off"><?php if ( $theme2exsel_wc ) : ?><input type="hidden" name="post_type" value="product"><?php endif; ?><?php if ( function_exists( 'pll_current_language' ) ) : ?><input type="hidden" name="lang" value="<?php echo esc_attr( pll_current_language( 'slug' ) ); ?>"><?php endif; ?><button type="submit" class="btn btn--secondary"><?php esc_html_e( 'Refine', 'theme2exsel' ); ?></button></div><p class="help__status" id="refine-status" aria-live="polite"></p></form>
			</div>
			<?php if ( $theme2exsel_top_dept ) : ?>
				<?php $theme2exsel_link = get_term_link( $theme2exsel_top_dept['term'] ); ?>
				<?php if ( ! is_wp_error( $theme2exsel_link ) ) : ?>
			<div><h3><?php esc_html_e( 'Browse the department', 'theme2exsel' ); ?></h3><p class="help__acts"><a class="btn btn--secondary" href="<?php echo esc_url( $theme2exsel_link ); ?>">
					<?php
					/* translators: %s: department */
					echo esc_html( sprintf( __( 'Browse all of %s', 'theme2exsel' ), theme2exsel_term_label( $theme2exsel_top_dept['term'] ) ) );
					?>
			</a></p></div>
				<?php endif; ?>
			<?php endif; ?>
			<?php
			/* translators: %s: search query */
			$theme2exsel_body = sprintf( __( 'I searched for “%s” and need help finding the right item.', 'theme2exsel' ), $theme2exsel_q ) . "\r\n\r\n" . __( 'Page:', 'theme2exsel' ) . ' ' . $theme2exsel_page_url;
			$theme2exsel_person = theme2exsel_person_url( $theme2exsel_subj, $theme2exsel_body );
			?>
			<?php if ( '' !== $theme2exsel_person ) : ?>
			<div><h3><?php esc_html_e( 'Ask a person', 'theme2exsel' ); ?></h3><p><?php esc_html_e( 'Tell us what you need; a person replies.', 'theme2exsel' ); ?></p><p class="help__acts">
				<a class="btn btn--secondary" href="<?php echo esc_url( $theme2exsel_person, array( 'mailto', 'http', 'https' ) ); ?>" rel="nofollow">
					<?php
					/* translators: %s: search query */
					echo esc_html( sprintf( __( 'Ask us about “%s”', 'theme2exsel' ), $theme2exsel_q ) );
					?>
				</a><button type="button" class="btn btn--secondary" data-as-open="find" hidden><?php esc_html_e( 'Ask the automated helper', 'theme2exsel' ); ?></button></p></div>
			<?php endif; ?>
		</div>
	</section>
	<?php else : ?>
	<div class="cat__head">
		<h1 class="ttl">
			<?php
			/* translators: %s: search query */
			echo esc_html( sprintf( __( 'Results for “%s”', 'theme2exsel' ), $theme2exsel_q ) );
			?>
		</h1>
		<p class="answer">
			<?php
			/* translators: 1: query, 2: site */
			echo esc_html(
				theme2exsel_has_human_route()
					/* translators: 1: query, 2: site */
					? sprintf( __( 'No products match “%1$s” at %2$s. Try different words or a department below, or ask a person: we reply.', 'theme2exsel' ), $theme2exsel_q, theme2exsel_site_name() )
					/* translators: 1: query, 2: site */
					: sprintf( __( 'No products match “%1$s” at %2$s. Try different words or a department below.', 'theme2exsel' ), $theme2exsel_q, theme2exsel_site_name() )
			);
			?>
		</p>
	</div>
	<section class="results" id="results" aria-labelledby="results-h"><h2 class="vh" id="results-h"><?php esc_html_e( 'Results', 'theme2exsel' ); ?></h2><div class="rows" id="rows"></div></section>
	<section class="help" id="no-results" aria-labelledby="nr-h">
		<h2 class="band__h" id="nr-h">
			<?php
			/* translators: %s: search query */
			echo esc_html( sprintf( __( 'Nothing matched “%s”', 'theme2exsel' ), $theme2exsel_q ) );
			?>
		</h2>
		<p class="band__sub"><?php theme2exsel_has_human_route() ? esc_html_e( 'Try different words, start from a department, or ask a person.', 'theme2exsel' ) : esc_html_e( 'Try different words or start from a department.', 'theme2exsel' ); ?></p>
		<div class="help__grid">
			<div><h3><?php esc_html_e( 'Search again', 'theme2exsel' ); ?></h3>
				<form class="help__form" action="<?php echo esc_url( function_exists( 'pll_home_url' ) ? pll_home_url() : home_url( '/' ) ); ?>" method="get"><label for="again-q"><?php esc_html_e( 'Try fewer or different words', 'theme2exsel' ); ?></label><div class="as__row"><input id="again-q" type="search" name="s" value="<?php echo esc_attr( $theme2exsel_q ); ?>" autocomplete="off"><?php if ( $theme2exsel_wc ) : ?><input type="hidden" name="post_type" value="product"><?php endif; ?><?php if ( function_exists( 'pll_current_language' ) ) : ?><input type="hidden" name="lang" value="<?php echo esc_attr( pll_current_language( 'slug' ) ); ?>"><?php endif; ?><button type="submit" class="btn btn--secondary"><?php esc_html_e( 'Search', 'theme2exsel' ); ?></button></div></form>
			</div>
			<?php $theme2exsel_largest = theme2exsel_top_departments( 8 ); ?>
			<?php if ( $theme2exsel_largest ) : ?>
			<div><h3><?php esc_html_e( 'Largest departments by item count', 'theme2exsel' ); ?></h3><ul class="tree">
				<?php foreach ( $theme2exsel_largest as $theme2exsel_d ) : ?>
				<li><a href="<?php echo esc_url( $theme2exsel_d['url'] ); ?>"><?php echo esc_html( $theme2exsel_d['name'] ); ?><small><?php echo esc_html( number_format_i18n( $theme2exsel_d['count'] ) ); ?></small></a></li>
				<?php endforeach; ?>
			</ul></div>
			<?php endif; ?>
			<?php
			/* translators: %s: search query */
			$theme2exsel_body = sprintf( __( 'I searched for “%s” and could not find what I need.', 'theme2exsel' ), $theme2exsel_q ) . "\r\n\r\n" . __( 'Page:', 'theme2exsel' ) . ' ' . $theme2exsel_page_url;
			$theme2exsel_person = theme2exsel_person_url( $theme2exsel_subj, $theme2exsel_body );
			?>
			<?php if ( '' !== $theme2exsel_person ) : ?>
			<div><h3><?php esc_html_e( 'Ask a person', 'theme2exsel' ); ?></h3><p><?php esc_html_e( 'Tell us what you need; a person replies.', 'theme2exsel' ); ?></p><p class="help__acts">
				<a class="btn btn--primary" href="<?php echo esc_url( $theme2exsel_person, array( 'mailto', 'http', 'https' ) ); ?>" rel="nofollow">
					<?php
					/* translators: %s: search query */
					echo esc_html( sprintf( __( 'Ask us about “%s”', 'theme2exsel' ), $theme2exsel_q ) );
					?>
				</a><button type="button" class="btn btn--secondary" data-as-open="find" hidden><?php esc_html_e( 'Ask the automated helper', 'theme2exsel' ); ?></button></p></div>
			<?php endif; ?>
		</div>
	</section>
	<?php endif; ?>
<?php if ( $theme2exsel_v2 ) : ?>
	<?php get_template_part( 'template-parts/results-v2', null, array( 'after' => ob_get_clean() ) ); ?>
<?php else : ?>
</main>
<?php endif; ?>
<?php
theme2exsel_assistant_slot( 'search', array( 'q' => $theme2exsel_q ) );
get_footer();
