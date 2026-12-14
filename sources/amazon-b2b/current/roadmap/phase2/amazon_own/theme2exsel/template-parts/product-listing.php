<?php
/**
 * Product listing body (shop page and product categories): answer-first head with key facts,
 * the refinement sidebar, the info strip, list rows, SEO-safe infinite scroll over the real
 * /page/N/ URLs with a crawlable pager, the "Need help choosing?" band and the trade FAQ.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

global $wp_query;
$theme2exsel_term    = ( function_exists( 'is_product_taxonomy' ) && is_product_taxonomy() ) ? get_queried_object() : null;
$theme2exsel_term_id = ( $theme2exsel_term && 'product_cat' === $theme2exsel_term->taxonomy ) ? (int) $theme2exsel_term->term_id : 0;
$theme2exsel_name    = $theme2exsel_term ? theme2exsel_term_label( $theme2exsel_term, __( 'This department', 'theme2exsel' ) ) : __( 'All departments', 'theme2exsel' );
$theme2exsel_total   = (int) $wp_query->found_posts;
$theme2exsel_brands  = theme2exsel_brand_facet( $theme2exsel_term_id );
$theme2exsel_depts   = $theme2exsel_term_id ? count( theme2exsel_child_departments( $theme2exsel_term_id ) ) : count( theme2exsel_top_departments() );
$theme2exsel_instock = theme2exsel_instock_count( $theme2exsel_term_id );
$theme2exsel_updated = theme2exsel_catalogue_updated();
theme2exsel_provenance( theme2exsel_catalogue_provenance() );

if ( $theme2exsel_brands ) {
	/* translators: 1: department, 2: site, 3: products, 4: brands */
	$theme2exsel_answer = sprintf( __( '%1$s at %2$s: %3$s products from %4$s brands', 'theme2exsel' ), $theme2exsel_name, theme2exsel_site_name(), number_format_i18n( $theme2exsel_total ), number_format_i18n( count( $theme2exsel_brands ) ) );
} else {
	/* translators: 1: department, 2: site, 3: products */
	$theme2exsel_answer = sprintf( __( '%1$s at %2$s: %3$s products', 'theme2exsel' ), $theme2exsel_name, theme2exsel_site_name(), number_format_i18n( $theme2exsel_total ) );
}
$theme2exsel_answer .= theme2exsel_show_prices()
	? __( '. Browse by department or brand, add to your basket, or build a quote list and we reply with trade terms.', 'theme2exsel' ) . ' ' . theme2exsel_price_basis_sentence()
	: __( ', supplied to trade with pricing on enquiry. Browse by department or brand, add what you need to a quote list, and we reply with trade pricing, availability and lead time.', 'theme2exsel' );
?>
<main id="main" class="wrap">
	<?php theme2exsel_breadcrumb(); ?>
	<div class="cat">
		<div class="cat__head">
			<h1 class="ttl"><?php echo esc_html( $theme2exsel_name ); ?></h1>
			<p class="answer"><?php echo esc_html( $theme2exsel_answer ); ?></p>
			<?php
			$theme2exsel_desc = $theme2exsel_term ? term_description( $theme2exsel_term->term_id, $theme2exsel_term->taxonomy ) : '';
			if ( $theme2exsel_desc ) {
				echo '<div class="cat__desc">' . theme2exsel_dmcc_clean_html( $theme2exsel_desc ) . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post inside.
			}
			?>
			<div class="kf" aria-label="<?php esc_attr_e( 'Key facts', 'theme2exsel' ); ?>">
				<div><small><?php esc_html_e( 'Products', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( $theme2exsel_total ) ); ?></b></div>
				<?php if ( $theme2exsel_brands ) : ?>
				<div><small><?php esc_html_e( 'Brands', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( count( $theme2exsel_brands ) ) ); ?></b></div>
				<?php endif; ?>
				<?php if ( $theme2exsel_depts ) : ?>
				<div><small><?php esc_html_e( 'Departments', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( $theme2exsel_depts ) ); ?></b></div>
				<?php endif; ?>
				<div><small><?php esc_html_e( 'In stock', 'theme2exsel' ); ?></small><b><?php echo esc_html( number_format_i18n( $theme2exsel_instock ) ); ?></b></div>
				<?php if ( $theme2exsel_updated ) : ?>
				<div><small><?php esc_html_e( 'List updated', 'theme2exsel' ); ?></small><b><?php echo esc_html( theme2exsel_format_ymd( $theme2exsel_updated ) ); ?></b></div>
				<?php endif; ?>
			</div>
		</div>
		<?php theme2exsel_refinements( $theme2exsel_term_id ); ?>
		<section class="results" id="results" aria-labelledby="results-h">
			<h2 class="vh" id="results-h"><?php esc_html_e( 'Results', 'theme2exsel' ); ?></h2>
			<?php
			if ( function_exists( 'woocommerce_output_all_notices' ) ) {
				woocommerce_output_all_notices();
			}
			if ( have_posts() ) :
				/* translators: %s: department */
				theme2exsel_listing_strip( sprintf( __( 'results in %s', 'theme2exsel' ), $theme2exsel_name ) );
				?>
			<div class="rows" id="rows">
				<?php
				while ( have_posts() ) {
					the_post();
					wc_get_template_part( 'content', 'product' );
				}
				?>
			</div>
				<?php
				theme2exsel_scroll_controls();
				theme2exsel_pager();
			else :
				?>
			<div class="rows" id="rows"></div>
			<p class="scroll__end"><?php esc_html_e( 'No products are listed in this department yet. Ask us: we source trade products on request.', 'theme2exsel' ); ?></p>
			<?php endif; ?>
		</section>
	</div>
	<section class="help" id="help-choose" aria-labelledby="help-choose-h">
		<h2 class="band__h" id="help-choose-h"><?php esc_html_e( 'Need help choosing?', 'theme2exsel' ); ?></h2>
		<p class="band__sub"><?php esc_html_e( 'A short guide built only from the facts listed on this page.', 'theme2exsel' ); ?></p>
		<ul class="help__list">
			<?php if ( count( $theme2exsel_brands ) > 1 ) : ?>
			<li>
				<?php
				$theme2exsel_bn = array_slice( array_keys( $theme2exsel_brands ), 0, 3 );
				/* translators: %s: brand names */
				echo esc_html( sprintf( __( 'Narrow by brand under Refine results: this page lists %s and others.', 'theme2exsel' ), implode( ', ', $theme2exsel_bn ) ) );
				?>
			</li>
			<?php endif; ?>
			<?php if ( $theme2exsel_depts ) : ?>
			<li><?php esc_html_e( 'Open a department in the list on the left to see only that kind of product.', 'theme2exsel' ); ?></li>
			<?php endif; ?>
			<li><?php esc_html_e( 'Check availability on each row: In stock, or Availability on request, with the delivery time where the store publishes it.', 'theme2exsel' ); ?></li>
		</ul>
		<p class="help__acts">
			<button type="button" class="btn btn--secondary" data-as-open="find" hidden><?php esc_html_e( 'Ask the automated helper', 'theme2exsel' ); ?></button>
			<?php
			/* translators: %s: department */
			$theme2exsel_subj = sprintf( __( 'Product enquiry: %s', 'theme2exsel' ), $theme2exsel_name );
			/* translators: %s: department */
			$theme2exsel_body = sprintf( __( 'I need help choosing from %s.', 'theme2exsel' ), $theme2exsel_name ) . "\r\n\r\n" . __( 'Page:', 'theme2exsel' ) . ' ' . theme2exsel_canonical();
			?>
			<?php $theme2exsel_person = theme2exsel_person_url( $theme2exsel_subj, $theme2exsel_body ); ?>
			<?php if ( '' !== $theme2exsel_person ) : ?>
			<a class="btn btn--secondary" href="<?php echo esc_url( $theme2exsel_person, array( 'mailto', 'http', 'https' ) ); ?>" rel="nofollow"><?php esc_html_e( 'Ask a person', 'theme2exsel' ); ?></a>
			<?php endif; ?>
		</p>
	</section>
	<?php
	$theme2exsel_faq = theme2exsel_faq_html( theme2exsel_trade_faq( $theme2exsel_name ) );
	if ( $theme2exsel_faq ) :
		?>
	<section class="sec" id="faq" aria-labelledby="faq-h">
		<h2 class="sec__h" id="faq-h">
			<?php
			/* translators: %s: department */
			echo esc_html( sprintf( __( 'Buying %s from us', 'theme2exsel' ), $theme2exsel_name ) );
			?>
		</h2>
		<?php echo wp_kses_post( $theme2exsel_faq ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder and sanitised at output. ?>
	</section>
	<?php endif; ?>
</main>
<?php
theme2exsel_assistant_slot( 'category', array( 'name' => $theme2exsel_name ) );
