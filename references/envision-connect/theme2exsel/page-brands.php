<?php
/**
 * The A-Z brands page (page slug "brands"): every brand with products, grouped by first letter,
 * each linking to its brand page; the largest brands first in a featured row.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();
$theme2exsel_tax   = theme2exsel_brand_taxonomy();
$theme2exsel_terms = $theme2exsel_tax ? get_terms( array( 'taxonomy' => $theme2exsel_tax, 'hide_empty' => true ) ) : array();
$theme2exsel_terms = is_wp_error( $theme2exsel_terms ) ? array() : array_values(
	array_filter(
		(array) $theme2exsel_terms,
		function ( $t ) {
			$n = html_entity_decode( $t->name, ENT_QUOTES, 'UTF-8' );
			return theme2exsel_identity_ok( $n, array( $n ) );
		}
	)
);
$theme2exsel_top = $theme2exsel_terms;
usort( $theme2exsel_top, function ( $a, $b ) { return (int) $b->count - (int) $a->count; } );
$theme2exsel_top = array_slice( $theme2exsel_top, 0, 12 );
$theme2exsel_az  = array();
foreach ( $theme2exsel_terms as $theme2exsel_t ) {
	$theme2exsel_n = html_entity_decode( $theme2exsel_t->name, ENT_QUOTES, 'UTF-8' );
	$theme2exsel_l = strtoupper( substr( remove_accents( $theme2exsel_n ), 0, 1 ) );
	$theme2exsel_l = preg_match( '/[A-Z]/', $theme2exsel_l ) ? $theme2exsel_l : '#';
	$theme2exsel_az[ $theme2exsel_l ][] = $theme2exsel_t;
}
ksort( $theme2exsel_az );
?>
<main id="main" class="wrap brands">
	<?php theme2exsel_breadcrumb(); ?>
	<h1 class="ttl"><?php esc_html_e( 'Brands', 'theme2exsel' ); ?></h1>
	<p class="answer">
		<?php
		/* translators: %s: number of brands */
		echo esc_html( sprintf( __( '%s brands supplied to trade, delivered to the UK and the Netherlands. Open a brand to see its products by department.', 'theme2exsel' ), number_format_i18n( count( $theme2exsel_terms ) ) ) );
		?>
	</p>
	<?php if ( $theme2exsel_top ) : ?>
	<section class="brands__top" aria-labelledby="brands-top-h">
		<h2 class="sec__h" id="brands-top-h"><?php esc_html_e( 'Brands with the most products', 'theme2exsel' ); ?></h2>
		<ul class="brands__grid">
			<?php foreach ( $theme2exsel_top as $theme2exsel_t ) : ?>
			<li><a href="<?php echo esc_url( get_term_link( $theme2exsel_t ) ); ?>"><b><?php echo esc_html( html_entity_decode( $theme2exsel_t->name, ENT_QUOTES, 'UTF-8' ) ); ?></b><small>
				<?php
				/* translators: %s: products */
				echo esc_html( sprintf( _n( '%s product', '%s products', (int) $theme2exsel_t->count, 'theme2exsel' ), number_format_i18n( (int) $theme2exsel_t->count ) ) );
				?>
			</small></a></li>
			<?php endforeach; ?>
		</ul>
	</section>
	<?php endif; ?>
	<nav class="brands__jump" aria-label="<?php esc_attr_e( 'Brands by letter', 'theme2exsel' ); ?>">
		<?php foreach ( array_keys( $theme2exsel_az ) as $theme2exsel_l ) : ?>
		<a href="#brands-<?php echo esc_attr( '#' === $theme2exsel_l ? 'num' : $theme2exsel_l ); ?>"><?php echo esc_html( $theme2exsel_l ); ?></a>
		<?php endforeach; ?>
	</nav>
	<?php foreach ( $theme2exsel_az as $theme2exsel_l => $theme2exsel_list ) : ?>
	<section class="brands__letter" id="brands-<?php echo esc_attr( '#' === $theme2exsel_l ? 'num' : $theme2exsel_l ); ?>">
		<h2><?php echo esc_html( $theme2exsel_l ); ?></h2>
		<ul>
			<?php foreach ( $theme2exsel_list as $theme2exsel_t ) : ?>
			<li><a href="<?php echo esc_url( get_term_link( $theme2exsel_t ) ); ?>"><?php echo esc_html( html_entity_decode( $theme2exsel_t->name, ENT_QUOTES, 'UTF-8' ) ); ?></a> <small><?php echo esc_html( number_format_i18n( (int) $theme2exsel_t->count ) ); ?></small></li>
			<?php endforeach; ?>
		</ul>
	</section>
	<?php endforeach; ?>
</main>
<?php
get_footer();
