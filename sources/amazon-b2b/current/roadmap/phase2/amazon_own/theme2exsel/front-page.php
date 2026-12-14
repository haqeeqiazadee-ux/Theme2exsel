<?php
/**
 * The home page (home v4 anatomy): hero strip, quad-card rows from the store's own product
 * categories, the answer card, the new-in rail and the trade-account sign-in strip.
 *
 * With the Customizer option "priced products only" on (theme2exsel_home_priced_active(): at least four
 * priced products with a photo), the department and brand cards are re-filled from priced products, cards
 * that show prices come first, the tall card is the newest priced product, the rail lists priced products
 * and the hero uses the current departments. Otherwise this is the normal home.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

get_header();

// Locale storefront content is independent of the separately translated product catalogue.
if ( function_exists( 'pll_current_language' ) && 'en' !== pll_current_language( 'slug' ) ) {
	theme2exsel_locale_home_demo();
	get_footer();
	return;
}

theme2exsel_provenance( theme2exsel_catalogue_provenance() );
$theme2exsel_priced        = theme2exsel_home_priced_active();
$theme2exsel_pool          = $theme2exsel_priced ? theme2exsel_home_priced_pool() : array();                        // The priced rail lists it.
$theme2exsel_photos        = $theme2exsel_priced ? theme2exsel_home_priced_card_pool( $theme2exsel_pool ) : array(); // Card tiles need a photo.
$theme2exsel_used          = array();
$theme2exsel_priced_brands = array();
$theme2exsel_tops  = theme2exsel_top_departments( 0, true );
$theme2exsel_cards = theme2exsel_home_cards( 11 );
if ( $theme2exsel_priced ) {
	$theme2exsel_cards         = theme2exsel_home_priced_cards( $theme2exsel_cards, $theme2exsel_photos, $theme2exsel_used );
	$theme2exsel_priced_brands = theme2exsel_home_priced_brand_cards( $theme2exsel_photos, $theme2exsel_used );
	$theme2exsel_cards         = theme2exsel_home_priced_fill_extras( $theme2exsel_cards, $theme2exsel_photos, $theme2exsel_used );
}
$theme2exsel_lead  = array_slice( $theme2exsel_cards, 0, 3 );
$theme2exsel_rest  = array_slice( $theme2exsel_cards, 3 );
?>
<main id="main" class="home">
	<?php
	if ( $theme2exsel_priced ) {
		theme2exsel_home_priced_hero();
	} else {
		theme2exsel_hero();
	}
	?>
	<div class="gd gd--lead"><div class="wrap">
		<?php
		$theme2exsel_lead_html = theme2exsel_quote_card_html( $theme2exsel_cards );
		foreach ( $theme2exsel_lead as $theme2exsel_card ) {
			$theme2exsel_lead_html .= theme2exsel_quad_card_html( $theme2exsel_card );
		}
		if ( '' !== $theme2exsel_lead_html ) {
			echo '<div class="cds cds--lead">' . $theme2exsel_lead_html . '</div>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builders.
		}
		theme2exsel_answer_card( $theme2exsel_tops );

		$theme2exsel_more = array();
		if ( $theme2exsel_priced ) {
			// Cards showing priced products first, then the brand cards, then cards of category tiles only, so
			// the no-orphan-row trim below drops category-only cards before any card that shows a price.
			$theme2exsel_plain = array();
			foreach ( $theme2exsel_rest as $theme2exsel_card ) {
				if ( ! empty( $theme2exsel_card['priced'] ) ) {
					$theme2exsel_more[] = theme2exsel_quad_card_html( $theme2exsel_card );
				} else {
					$theme2exsel_plain[] = theme2exsel_quad_card_html( $theme2exsel_card );
				}
			}
			foreach ( $theme2exsel_priced_brands as $theme2exsel_brand_card ) {
				$theme2exsel_more[] = theme2exsel_quad_card_html( $theme2exsel_brand_card );
			}
			$theme2exsel_more = array_merge( $theme2exsel_more, $theme2exsel_plain );
			$theme2exsel_tall = theme2exsel_home_priced_tall_html( $theme2exsel_photos );
		} else {
			foreach ( $theme2exsel_rest as $theme2exsel_card ) {
				$theme2exsel_more[] = theme2exsel_quad_card_html( $theme2exsel_card );
			}
			$theme2exsel_brands = theme2exsel_approved_home_available() ? array() : theme2exsel_home_brands();
			if ( theme2exsel_approved_home_available() ) {
				$theme2exsel_brand_cards = array();
				foreach ( theme2exsel_approved_brand_cards() as $theme2exsel_brand_card ) {
					$theme2exsel_brand_cards[] = theme2exsel_quad_card_html( $theme2exsel_brand_card );
				}
				array_splice( $theme2exsel_more, min( 4, count( $theme2exsel_more ) ), 0, $theme2exsel_brand_cards );
			} elseif ( $theme2exsel_brands ) {
				$theme2exsel_brand_items = array();
				foreach ( $theme2exsel_brands as $theme2exsel_b ) {
					$theme2exsel_brand_items[] = array(
						'name'  => $theme2exsel_b['name'],
						'url'   => $theme2exsel_b['url'],
						'count' => 0,
						'image' => $theme2exsel_b['image'],
						'dept'  => false,
					);
				}
				array_splice(
					$theme2exsel_more,
					min( 4, count( $theme2exsel_more ) ),
					0,
					array(
						theme2exsel_quad_card_html(
							array(
								'id'    => 'brands',
								'title' => __( 'Shop by brand', 'theme2exsel' ),
								'items' => $theme2exsel_brand_items,
							),
							array(
								'more_label' => __( 'See all departments', 'theme2exsel' ),
								'more_url'   => theme2exsel_route( 'shop' ),
								'class'      => 'cd cd--brands',
								'id'         => 'cd-brands',
							)
						),
					)
				);
			}
			$theme2exsel_tall = theme2exsel_new_in_card_html();
		}
		// The new-in rail follows this grid; add its teaser only when it completes a desktop row.
		if ( $theme2exsel_tall && 3 === count( $theme2exsel_more ) % 4 ) {
			array_splice( $theme2exsel_more, min( 8, count( $theme2exsel_more ) ), 0, array( $theme2exsel_tall ) );
		}
		// Founder 2026-11-11: no card left alone on a row. The grid is 4 across on desktop (2 on tablet), so
		// drop the trailing cards of an incomplete row (they are the smallest departments, e.g. "Computers").
		if ( count( $theme2exsel_more ) > 4 && 0 !== count( $theme2exsel_more ) % 4 ) {
			$theme2exsel_more = array_slice( $theme2exsel_more, 0, count( $theme2exsel_more ) - count( $theme2exsel_more ) % 4 );
		}
		if ( $theme2exsel_more ) {
			echo '<section class="cds" id="departments" aria-labelledby="dept-h"><h2 class="vh" id="dept-h">' . esc_html__( 'Shop by department', 'theme2exsel' ) . '</h2>'
				. implode( '', $theme2exsel_more ) // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builders.
				. '</section>';
		}
		if ( $theme2exsel_priced ) {
			theme2exsel_home_priced_rail( $theme2exsel_pool );
		} elseif ( theme2exsel_wc_active() ) {
			theme2exsel_new_in_rail();
		}

		// A static front page's own content (Settings > Reading), when it has any.
		if ( is_page() ) {
			while ( have_posts() ) {
				the_post();
				$theme2exsel_content = theme2exsel_dmcc_clean_html( apply_filters( 'the_content', get_the_content() ) ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core filter.
				if ( '' !== trim( wp_strip_all_tags( $theme2exsel_content ) ) ) {
					echo '<section class="ab ab--content entry-content">';
					echo wp_kses_post( $theme2exsel_content ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- sanitised and gated above.
					echo '</section>';
				}
			}
		}
		?>
	</div></div>
	<?php theme2exsel_signin_strip(); ?>
</main>
<?php
theme2exsel_assistant_slot( 'home' );
get_footer();
