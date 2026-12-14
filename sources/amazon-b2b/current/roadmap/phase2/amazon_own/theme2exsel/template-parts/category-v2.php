<?php
/**
 * Department and brand page v2 body (see inc/category-v2.php).
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

$theme2exsel_term   = get_queried_object();
$theme2exsel_is_cat = 'product_cat' === $theme2exsel_term->taxonomy;
$theme2exsel_name   = theme2exsel_term_label( $theme2exsel_term, __( 'This department', 'theme2exsel' ) );
$theme2exsel_d      = theme2exsel_catv2_data( $theme2exsel_term );
$theme2exsel_base   = get_term_link( $theme2exsel_term );
$theme2exsel_tot    = $theme2exsel_is_cat ? theme2exsel_term_count( $theme2exsel_term ) : (int) $theme2exsel_term->count;
$theme2exsel_bn     = array_slice( array_keys( $theme2exsel_d['brands'] ), 0, 4 );
$theme2exsel_f      = theme2exsel_catv2_request_filters();
$theme2exsel_res    = theme2exsel_catv2_results( $theme2exsel_term, $theme2exsel_f, 1 );
$theme2exsel_prices = theme2exsel_show_prices();   // public prices (founder 2026-11-11): the price filter is for everyone
$theme2exsel_chk    = function ( $name, $value, $on, $label, $count = null ) {
	return '<label class="cv2-chk"><input type="checkbox" name="' . esc_attr( $name ) . '" value="' . esc_attr( $value ) . '"' . ( $on ? ' checked' : '' ) . '> '
		. esc_html( $label ) . ( null !== $count ? '<small>' . esc_html( number_format_i18n( (int) $count ) ) . '</small>' : '' ) . '</label>';
};
$theme2exsel_sorts = array(
	''       => __( 'Featured', 'theme2exsel' ),
	'newest' => __( 'Newest arrivals', 'theme2exsel' ),
	'name'   => __( 'Name A to Z', 'theme2exsel' ),
);
theme2exsel_provenance( theme2exsel_catalogue_provenance() );
?>
<main id="main" class="cv2<?php echo theme2exsel_catv2_has_filters( $theme2exsel_f ) ? ' is-filtered' : ''; ?>" data-cv2-base="<?php echo esc_url( $theme2exsel_base ); ?>" data-t2x-close="<?php echo esc_attr__( 'Close', 'theme2exsel' ); ?>" data-t2x-show="<?php echo esc_attr__( 'Show results', 'theme2exsel' ); ?>">
	<?php if ( $theme2exsel_d['children'] ) : ?>
	<nav class="cv2-strip" aria-label="<?php echo esc_attr( $theme2exsel_is_cat ? __( 'In this department', 'theme2exsel' ) : __( 'Departments for this brand', 'theme2exsel' ) ); ?>"><b><?php echo esc_html( $theme2exsel_name ); ?></b>
		<?php foreach ( array_slice( $theme2exsel_d['children'], 0, 12 ) as $theme2exsel_c ) : ?>
		<a href="<?php echo esc_url( $theme2exsel_c['url'] ); ?>"><?php echo esc_html( $theme2exsel_c['name'] ); ?></a>
		<?php endforeach; ?>
	</nav>
	<?php endif; ?>
	<div class="cv2-wrap">
		<?php theme2exsel_breadcrumb(); ?>
		<div class="cv2-cols">
			<aside class="cv2-rail" id="cv2-rail" aria-label="<?php esc_attr_e( 'Filters', 'theme2exsel' ); ?>">
				<h2><?php esc_html_e( 'Trade services', 'theme2exsel' ); ?></h2>
				<a href="<?php echo esc_url( theme2exsel_route( 'account' ) ); ?>"><?php esc_html_e( 'Open a trade account', 'theme2exsel' ); ?></a>
				<a href="<?php echo esc_url( home_url( '/trade-enquiry/' ) ); ?>"><?php esc_html_e( 'Ask for a quote', 'theme2exsel' ); ?></a>
				<h2><?php esc_html_e( 'Discover', 'theme2exsel' ); ?></h2>
				<a href="<?php echo esc_url( add_query_arg( 't2x_sort', 'newest', $theme2exsel_base ) . '#cv2-results' ); ?>"><?php esc_html_e( 'New to our range', 'theme2exsel' ); ?></a>
				<a href="<?php echo esc_url( add_query_arg( 't2x_ready', 1, $theme2exsel_base ) . '#cv2-results' ); ?>"><?php esc_html_e( 'Ready to order online', 'theme2exsel' ); ?></a>
				<a href="#cv2-about"><?php esc_html_e( 'How trade buying works', 'theme2exsel' ); ?></a>
				<form class="cv2-filters" id="cv2-filters" method="get" action="<?php echo esc_url( $theme2exsel_base ); ?>">
					<h2><?php esc_html_e( 'Department', 'theme2exsel' ); ?></h2>
					<?php
					if ( $theme2exsel_is_cat ) {
						$theme2exsel_up = $theme2exsel_term->parent ? get_term( $theme2exsel_term->parent, 'product_cat' ) : null;
						if ( $theme2exsel_up && ! is_wp_error( $theme2exsel_up ) ) {
							echo '<a href="' . esc_url( get_term_link( $theme2exsel_up ) ) . '">&lsaquo; ' . esc_html( theme2exsel_term_label( $theme2exsel_up ) ) . '</a>';
						}
						echo '<span class="cv2-rail__cur">' . esc_html( $theme2exsel_name ) . '</span>';
					}
					foreach ( $theme2exsel_d['children'] as $theme2exsel_c ) {
						echo $theme2exsel_chk( 't2x_cat[]', $theme2exsel_c['id'], in_array( (int) $theme2exsel_c['id'], $theme2exsel_f['cat'], true ), $theme2exsel_c['name'], $theme2exsel_c['count'] ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure.
					}
					?>
					<h2><?php esc_html_e( 'Ready to order', 'theme2exsel' ); ?></h2>
					<?php echo $theme2exsel_chk( 't2x_ready', 1, $theme2exsel_f['ready'], __( 'Online price available', 'theme2exsel' ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the closure. ?>
					<h2><?php esc_html_e( 'Delivery', 'theme2exsel' ); ?></h2>
					<label class="cv2-chk is-fixed"><input type="checkbox" checked disabled> <?php esc_html_e( 'United Kingdom', 'theme2exsel' ); ?></label>
					<label class="cv2-chk is-fixed"><input type="checkbox" checked disabled> <?php esc_html_e( 'Netherlands', 'theme2exsel' ); ?></label>
					<p class="cv2-rail__note"><?php echo esc_html( theme2exsel_delivery_phrase() . '; ' ); esc_html_e( 'delivery is priced at checkout or with your quote.', 'theme2exsel' ); ?></p>
					<?php if ( $theme2exsel_d['brands'] ) : ?>
					<h2><?php esc_html_e( 'Brands', 'theme2exsel' ); ?></h2>
						<?php
						$theme2exsel_i = 0;
						foreach ( $theme2exsel_d['brands'] as $theme2exsel_b => $theme2exsel_bc ) {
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
					<h2><?php esc_html_e( 'Price', 'theme2exsel' ); ?></h2>
					<?php if ( $theme2exsel_prices ) : ?>
					<p class="cv2-price-in">
						<label><span class="vh"><?php esc_html_e( 'Minimum price', 'theme2exsel' ); ?></span><input type="number" name="t2x_pmin" min="0" step="1" placeholder="£ min" value="<?php echo null !== $theme2exsel_f['pmin'] ? esc_attr( (string) $theme2exsel_f['pmin'] ) : ''; ?>"></label>
						<label><span class="vh"><?php esc_html_e( 'Maximum price', 'theme2exsel' ); ?></span><input type="number" name="t2x_pmax" min="0" step="1" placeholder="£ max" value="<?php echo null !== $theme2exsel_f['pmax'] ? esc_attr( (string) $theme2exsel_f['pmax'] ) : ''; ?>"></label>
					</p>
					<?php else : ?>
					<p class="cv2-rail__note"><a href="<?php echo esc_url( theme2exsel_route( 'account' ) ); ?>"><?php esc_html_e( 'Sign in', 'theme2exsel' ); ?></a> <?php esc_html_e( 'to filter by trade price.', 'theme2exsel' ); ?></p>
					<?php endif; ?>
					<h2><?php esc_html_e( 'Condition', 'theme2exsel' ); ?></h2>
					<label class="cv2-chk is-fixed"><input type="checkbox" checked disabled> <?php esc_html_e( 'New', 'theme2exsel' ); ?></label>
					<?php if ( $theme2exsel_f['new'] || theme2exsel_catv2_has_recent( $theme2exsel_term, 90 ) ) : ?>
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
				<h1 class="cv2-ttl"><?php echo esc_html( $theme2exsel_name ); ?></h1>
				<p class="cv2-intro">
					<?php
					$theme2exsel_links = array();
					foreach ( array_slice( $theme2exsel_d['children'], 0, 8 ) as $theme2exsel_c ) {
						$theme2exsel_links[] = '<a href="' . esc_url( $theme2exsel_c['url'] ) . '">' . esc_html( theme2exsel_catv2_lower( $theme2exsel_c['name'] ) ) . '</a>';
					}
					if ( $theme2exsel_links ) {
						/* translators: %s: linked departments */
						echo wp_kses_post( sprintf( $theme2exsel_is_cat ? __( 'Browse our range of %s', 'theme2exsel' ) : __( 'Browse %s', 'theme2exsel' ), implode( ', ', $theme2exsel_links ) ) );
						if ( $theme2exsel_bn ) {
							/* translators: %s: brands */
							echo esc_html( sprintf( __( ', from %s and more.', 'theme2exsel' ), implode( ', ', $theme2exsel_bn ) ) );
						} else {
							echo '.';
						}
						echo ' ';
					}
					/* translators: %s: product count */
					echo esc_html( sprintf( __( '%1$s products, supplied to trade with pricing on enquiry. %2$s.', 'theme2exsel' ), number_format_i18n( $theme2exsel_tot ), theme2exsel_delivery_phrase() ) );
					?>
				</p>
				<div class="cv2-hero">
					<?php if ( ! empty( $theme2exsel_d['stocked'][0] ) ) : ?>
					<span class="cv2-hero__img"><?php echo theme2exsel_image_html( get_post_thumbnail_id( $theme2exsel_d['stocked'][0] ), 'medium', '140px', true ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped by wp_get_attachment_image. ?></span>
					<?php endif; ?>
					<div class="cv2-hero__txt">
						<p>
							<?php
							echo esc_html(
								$theme2exsel_is_cat
									/* translators: %s: department, lower case */
									? sprintf( __( 'Kit out your business with %s', 'theme2exsel' ), theme2exsel_catv2_lower( $theme2exsel_name ) )
									/* translators: %s: brand */
									: sprintf( __( '%s, supplied to trade', 'theme2exsel' ), $theme2exsel_name )
							);
							?>
						</p>
						<a href="#cv2-results"><?php esc_html_e( 'Shop now', 'theme2exsel' ); ?></a>
					</div>
					<?php if ( ! empty( $theme2exsel_d['stocked'][1] ) ) : ?>
					<span class="cv2-hero__img"><?php echo theme2exsel_image_html( get_post_thumbnail_id( $theme2exsel_d['stocked'][1] ), 'medium', '140px' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped by wp_get_attachment_image. ?></span>
					<?php endif; ?>
				</div>
				<?php if ( $theme2exsel_d['circles'] ) : ?>
				<section class="cv2-cats" aria-labelledby="cv2-cats-h">
					<h2 class="cv2-h" id="cv2-cats-h"><?php esc_html_e( 'Featured categories', 'theme2exsel' ); ?></h2>
					<div class="cv2-cats__grid">
						<?php foreach ( $theme2exsel_d['circles'] as $theme2exsel_c ) : ?>
						<a href="<?php echo esc_url( $theme2exsel_c['url'] ); ?>"><span class="cv2-cats__img"><?php echo theme2exsel_image_html( $theme2exsel_c['img'], 'medium', '160px' ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped by wp_get_attachment_image. ?></span><?php echo esc_html( $theme2exsel_c['name'] ); ?></a>
						<?php endforeach; ?>
					</div>
				</section>
				<?php endif; ?>
				<?php
				echo theme2exsel_catv2_shelf_html( $theme2exsel_d['shelves'][0], $theme2exsel_term ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
				if ( $theme2exsel_d['promo'] ) :
					$theme2exsel_pp = wc_get_product( $theme2exsel_d['promo']['product'] );
					?>
				<a class="cv2-promo" href="<?php echo esc_url( $theme2exsel_d['promo']['url'] ); ?>">
					<span class="cv2-promo__img"><?php echo $theme2exsel_pp ? theme2exsel_image_html( $theme2exsel_pp->get_image_id(), 'large', '(max-width:767px) 90vw, 520px' ) : ''; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped by wp_get_attachment_image. ?></span>
					<span class="cv2-promo__txt"><b><?php echo esc_html( $theme2exsel_d['promo']['brand'] ); ?></b>
						<?php /* translators: 1: brand, 2: department */ ?>
						<span><?php echo esc_html( sprintf( __( '%1$s %2$s, supplied to trade. %3$s.', 'theme2exsel' ), $theme2exsel_d['promo']['brand'], theme2exsel_catv2_lower( $theme2exsel_name ), theme2exsel_delivery_phrase() ) ); ?></span>
						<?php /* translators: %s: brand */ ?>
						<em><?php echo esc_html( sprintf( __( 'Shop %s', 'theme2exsel' ), $theme2exsel_d['promo']['brand'] ) ); ?></em></span>
				</a>
					<?php
				endif;
				foreach ( array_slice( $theme2exsel_d['shelves'], 1 ) as $theme2exsel_s ) {
					echo theme2exsel_catv2_shelf_html( $theme2exsel_s, $theme2exsel_term ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
				}
				?>
				<section class="cv2-results" id="cv2-results" aria-labelledby="cv2-results-h" aria-live="polite">
					<div class="cv2-resbar">
						<h2 class="cv2-count" id="cv2-results-h"><?php echo theme2exsel_catv2_count_html( 1, $theme2exsel_res['shown'], $theme2exsel_res['total'], $theme2exsel_name ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></h2>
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
	<section class="cv2-about" id="cv2-about" aria-labelledby="cv2-about-h">
		<?php /* translators: 1: department or brand, 2: site */ ?>
		<h2 id="cv2-about-h"><?php echo esc_html( sprintf( __( '%1$s at %2$s', 'theme2exsel' ), $theme2exsel_name, theme2exsel_site_name() ) ); ?></h2>
		<p>
			<?php
			/* translators: 1: department or brand, 2: product count */
			echo esc_html( sprintf( __( 'Our %1$s range lists %2$s products for trade buyers. Each product shows its online price where one exists, otherwise Price on enquiry. Add products to a quote list and we reply with trade pricing, availability and lead time; where the store sets a minimum order it is shown on each product. %3$s, with delivery priced at checkout or in your quote.', 'theme2exsel' ), $theme2exsel_name, number_format_i18n( $theme2exsel_tot ), theme2exsel_delivery_phrase() ) );
			?>
			<a href="#cv2-results"><?php esc_html_e( 'Browse every product', 'theme2exsel' ); ?></a>.
		</p>
	</section>
	<a class="cv2-top" href="#top"><?php esc_html_e( 'Back to top', 'theme2exsel' ); ?></a>
</main>
<?php
theme2exsel_assistant_slot( 'category', array( 'name' => $theme2exsel_name ) );
