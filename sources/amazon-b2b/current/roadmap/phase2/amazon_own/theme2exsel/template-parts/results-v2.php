<?php
/**
 * Results page v2 body: product search, the shop page and the other product archives, in the
 * department page layout (see inc/results-v2.php). The rail filters the results live; Sort sits
 * on the results bar. $args['after'] is HTML printed after the results (the search help band).
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

$theme2exsel_scope  = theme2exsel_listv2_scope();
$theme2exsel_f      = theme2exsel_catv2_request_filters();
$theme2exsel_res    = theme2exsel_catv2_results( $theme2exsel_scope, $theme2exsel_f, 1 );
$theme2exsel_facets = theme2exsel_listv2_facets( $theme2exsel_scope );
$theme2exsel_base   = $theme2exsel_scope['base'];
$theme2exsel_search = 'search' === $theme2exsel_scope['kind'];
$theme2exsel_all    = $theme2exsel_search ? count( $theme2exsel_scope['ids'] ) : theme2exsel_catv2_results_total( $theme2exsel_scope );
$theme2exsel_chk    = function ( $name, $value, $on, $label, $count = null ) {
	return '<label class="cv2-chk"><input type="checkbox" name="' . esc_attr( $name ) . '" value="' . esc_attr( $value ) . '"' . ( $on ? ' checked' : '' ) . '> '
		. esc_html( $label ) . ( null !== $count ? '<small>' . esc_html( number_format_i18n( (int) $count ) ) . '</small>' : '' ) . '</label>';
};
$theme2exsel_sorts = array(
	''       => $theme2exsel_search ? __( 'Best match', 'theme2exsel' ) : __( 'Featured', 'theme2exsel' ),
	'newest' => __( 'Newest arrivals', 'theme2exsel' ),
	'name'   => __( 'Name A to Z', 'theme2exsel' ),
);
if ( $theme2exsel_search ) {
	/* translators: %s: search words */
	$theme2exsel_title = sprintf( __( 'Results for %s', 'theme2exsel' ), $theme2exsel_scope['name'] );
	/* translators: 1: number of products, 2: search words */
	$theme2exsel_intro = sprintf( _n( '%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.', '%1$s products match %2$s. Narrow them with the filters, or ask us for anything you cannot find.', $theme2exsel_all, 'theme2exsel' ), number_format_i18n( $theme2exsel_all ), $theme2exsel_scope['name'] );
} else {
	$theme2exsel_title = $theme2exsel_scope['name'];
	/* translators: %s: product count */
	$theme2exsel_intro = sprintf( __( '%1$s products, supplied to trade with pricing on enquiry. %2$s.', 'theme2exsel' ), number_format_i18n( $theme2exsel_all ), theme2exsel_delivery_phrase() );
}
theme2exsel_provenance( theme2exsel_catalogue_provenance() );
?>
<main id="main" class="cv2 cv2--list<?php echo theme2exsel_catv2_has_filters( $theme2exsel_f ) ? ' is-filtered' : ''; ?>" data-cv2-base="<?php echo esc_url( $theme2exsel_base ); ?>" data-t2x-close="<?php echo esc_attr__( 'Close', 'theme2exsel' ); ?>" data-t2x-show="<?php echo esc_attr__( 'Show results', 'theme2exsel' ); ?>">
	<div class="cv2-wrap">
		<?php theme2exsel_breadcrumb(); ?>
		<div class="cv2-cols">
			<aside class="cv2-rail" id="cv2-rail" aria-label="<?php esc_attr_e( 'Filters', 'theme2exsel' ); ?>">
				<h2><?php esc_html_e( 'Trade services', 'theme2exsel' ); ?></h2>
				<a href="<?php echo esc_url( theme2exsel_route( 'account' ) ); ?>"><?php esc_html_e( 'Open a trade account', 'theme2exsel' ); ?></a>
				<a href="<?php echo esc_url( home_url( '/trade-enquiry/' ) ); ?>"><?php esc_html_e( 'Ask for a quote', 'theme2exsel' ); ?></a>
				<form class="cv2-filters" id="cv2-filters" method="get" action="<?php echo esc_url( strtok( $theme2exsel_base, '?' ) ); ?>">
					<?php foreach ( $theme2exsel_scope['keep'] as $theme2exsel_k => $theme2exsel_v ) : ?>
					<input type="hidden" name="<?php echo esc_attr( $theme2exsel_k ); ?>" value="<?php echo esc_attr( $theme2exsel_v ); ?>">
					<?php endforeach; ?>
					<?php if ( $theme2exsel_facets['cats'] ) : ?>
					<h2><?php esc_html_e( 'Department', 'theme2exsel' ); ?></h2>
						<?php
						foreach ( $theme2exsel_facets['cats'] as $theme2exsel_c ) {
							echo $theme2exsel_chk( 't2x_cat[]', $theme2exsel_c['id'], in_array( (int) $theme2exsel_c['id'], $theme2exsel_f['cat'], true ), $theme2exsel_c['name'], $theme2exsel_search ? $theme2exsel_c['count'] : null ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure.
						}
						?>
					<?php endif; ?>
					<h2><?php esc_html_e( 'Ready to order', 'theme2exsel' ); ?></h2>
					<?php echo $theme2exsel_chk( 't2x_ready', 1, $theme2exsel_f['ready'], __( 'Online price available', 'theme2exsel' ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure. ?>
					<h2><?php esc_html_e( 'Delivery', 'theme2exsel' ); ?></h2>
					<label class="cv2-chk is-fixed"><input type="checkbox" checked disabled> <?php esc_html_e( 'United Kingdom', 'theme2exsel' ); ?></label>
					<label class="cv2-chk is-fixed"><input type="checkbox" checked disabled> <?php esc_html_e( 'Netherlands', 'theme2exsel' ); ?></label>
					<p class="cv2-rail__note"><?php echo esc_html( theme2exsel_delivery_phrase() . '; ' ); esc_html_e( 'delivery is priced at checkout or with your quote.', 'theme2exsel' ); ?></p>
					<?php if ( $theme2exsel_facets['brands'] ) : ?>
					<h2><?php esc_html_e( 'Brands', 'theme2exsel' ); ?></h2>
						<?php
						$theme2exsel_i = 0;
						foreach ( $theme2exsel_facets['brands'] as $theme2exsel_b => $theme2exsel_bc ) {
							$theme2exsel_on = in_array( (string) $theme2exsel_b, $theme2exsel_f['brand'], true );
							echo ( $theme2exsel_i >= 10 && ! $theme2exsel_on ) ? '<span class="cv2-more-brand" hidden>' : '<span>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static markup.
							echo $theme2exsel_chk( 't2x_brand[]', $theme2exsel_b, $theme2exsel_on, (string) $theme2exsel_b, $theme2exsel_bc ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure.
							echo '</span>';
							++$theme2exsel_i;
						}
						if ( $theme2exsel_i > 10 ) {
							echo '<button type="button" class="cv2-link cv2-brand-more">' . esc_html__( 'See more', 'theme2exsel' ) . '</button>';
						}
						?>
					<?php endif; ?>
					<?php if ( theme2exsel_show_prices() ) : ?>
					<h2><?php esc_html_e( 'Price', 'theme2exsel' ); ?></h2>
					<p class="cv2-price-in">
						<label><span class="vh"><?php esc_html_e( 'Minimum price', 'theme2exsel' ); ?></span><input type="number" name="t2x_pmin" min="0" step="1" placeholder="£ min" value="<?php echo null !== $theme2exsel_f['pmin'] ? esc_attr( (string) $theme2exsel_f['pmin'] ) : ''; ?>"></label>
						<label><span class="vh"><?php esc_html_e( 'Maximum price', 'theme2exsel' ); ?></span><input type="number" name="t2x_pmax" min="0" step="1" placeholder="£ max" value="<?php echo null !== $theme2exsel_f['pmax'] ? esc_attr( (string) $theme2exsel_f['pmax'] ) : ''; ?>"></label>
					</p>
					<?php endif; ?>
					<h2><?php esc_html_e( 'Condition', 'theme2exsel' ); ?></h2>
					<label class="cv2-chk is-fixed"><input type="checkbox" checked disabled> <?php esc_html_e( 'New', 'theme2exsel' ); ?></label>
					<?php if ( $theme2exsel_f['new'] || theme2exsel_catv2_has_recent( $theme2exsel_scope, 90 ) ) : ?>
					<h2><?php esc_html_e( 'New arrivals', 'theme2exsel' ); ?></h2>
					<label class="cv2-chk"><input type="radio" name="t2x_new" value="30"<?php checked( 30, $theme2exsel_f['new'] ); ?>> <?php esc_html_e( 'Last 30 days', 'theme2exsel' ); ?></label>
					<label class="cv2-chk"><input type="radio" name="t2x_new" value="90"<?php checked( 90, $theme2exsel_f['new'] ); ?>> <?php esc_html_e( 'Last 90 days', 'theme2exsel' ); ?></label>
					<?php endif; ?>
					<h2><?php esc_html_e( 'Stock', 'theme2exsel' ); ?></h2>
					<?php echo $theme2exsel_chk( 't2x_instock', 1, $theme2exsel_f['instock'], __( 'In stock now', 'theme2exsel' ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure. ?>
					<?php echo $theme2exsel_chk( 't2x_minstock', 100, (bool) $theme2exsel_f['minstock'], __( '100 or more available', 'theme2exsel' ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure. ?>
					<p class="cv2-filters__acts"><button type="submit" class="btn btn--secondary cv2-apply"><?php esc_html_e( 'Apply filters', 'theme2exsel' ); ?></button>
						<a class="cv2-link cv2-clear" href="<?php echo esc_url( $theme2exsel_base . '#cv2-results' ); ?>"<?php echo theme2exsel_catv2_has_filters( $theme2exsel_f ) ? '' : ' hidden'; ?>><?php esc_html_e( 'Clear all filters', 'theme2exsel' ); ?></a></p>
				</form>
			</aside>
			<div class="cv2-main">
				<div class="cv2-fbar"><a class="cv2-fbtn" href="#cv2-rail"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M3 6h18M6 12h12M10 18h4"/></svg><span><?php esc_html_e( 'Filters', 'theme2exsel' ); ?></span><span class="cv2-fcount" hidden></span></a></div>
				<h1 class="cv2-ttl"><?php echo esc_html( $theme2exsel_title ); ?></h1>
				<p class="cv2-intro"><?php echo esc_html( $theme2exsel_intro ); ?></p>
				<section class="cv2-results" id="cv2-results" aria-labelledby="cv2-results-h" aria-live="polite">
					<div class="cv2-resbar">
						<h2 class="cv2-count" id="cv2-results-h"><?php echo theme2exsel_catv2_count_html( 1, $theme2exsel_res['shown'], $theme2exsel_res['total'], $theme2exsel_scope['name'] ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></h2>
						<label class="cv2-sort"><?php esc_html_e( 'Sort by', 'theme2exsel' ); ?>
							<select name="t2x_sort" form="cv2-filters" id="cv2-sort">
								<?php foreach ( $theme2exsel_sorts as $theme2exsel_sv => $theme2exsel_sl ) : ?>
								<option value="<?php echo esc_attr( $theme2exsel_sv ); ?>"<?php selected( $theme2exsel_sv, $theme2exsel_f['sort'] ); ?>><?php echo esc_html( $theme2exsel_sl ); ?></option>
								<?php endforeach; ?>
							</select>
						</label>
					</div>
					<div class="cv2-grid" id="cv2-grid"><?php echo $theme2exsel_res['html']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></div>
					<button type="button" class="cv2-all cv2-loadmore" data-page="1"<?php echo $theme2exsel_res['more'] ? '' : ' hidden'; ?>><?php esc_html_e( 'See more results', 'theme2exsel' ); ?></button>
				</section>
			</div>
		</div>
	</div>
	<?php
	if ( ! empty( $args['after'] ) ) {
		echo '<div class="wrap">' . $args['after'] . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- theme template output, escaped where it was built.
	}
	?>
	<a class="cv2-top" href="#top"><?php esc_html_e( 'Back to top', 'theme2exsel' ); ?></a>
</main>
