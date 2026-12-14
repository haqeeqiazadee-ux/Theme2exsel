<?php
/**
 * Envision's English home page: the live theme2exsel front-page.php (fetched 2026-11-20) with its product data taken
 * from envision-home-priced.php, so every product shown has a price and every priced product is shown.
 * Kept in envision-templates/ so WordPress does not autoload it; envision-home-priced.php serves it only when
 * envision_home_priced_active() holds (English home, theme functions present, at least four priced products with a photo).
 * Changes from the theme's file: the department and brand cards are re-filled from the priced products that have a
 * photo, cards with no priced product in their departments become "Trade prices" cards, cards with prices come first,
 * the tall card is the newest priced product, the rail ("Trade prices") lists every priced product, and the hero
 * slider uses the current department slugs (envision_home_hero). Quote card, answer card, the no-orphan-row rule and the sign-in strip are the theme's own.
 */

defined( 'ABSPATH' ) || exit;

get_header();

$envision_pool  = envision_home_priced_pool();                  // the rail lists all of it
$envision_cards = envision_home_card_pool( $envision_pool );      // card tiles need a photo
$envision_used  = array();
theme2exsel_provenance( theme2exsel_catalogue_provenance() );
$theme2exsel_tops  = theme2exsel_top_departments( 0, true );
$theme2exsel_cards = envision_home_priced_cards( theme2exsel_home_cards( 11 ), $envision_cards, $envision_used );
$envision_brands   = envision_home_priced_brand_cards( $envision_cards, $envision_used );
$theme2exsel_cards = envision_home_fill_extras( $theme2exsel_cards, $envision_cards, $envision_used );
$theme2exsel_lead  = array_slice( $theme2exsel_cards, 0, 3 );
$theme2exsel_rest  = array_slice( $theme2exsel_cards, 3 );
?>
<main id="main" class="home">
	<?php envision_home_hero(); ?>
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

		// Cards showing priced products first, then the brand cards, then cards of category tiles only, so the
		// no-orphan-row trim below drops category-only cards before any card that shows a price.
		$theme2exsel_more  = array();
		$envision_plain    = array();
		foreach ( $theme2exsel_rest as $theme2exsel_card ) {
			if ( ! empty( $theme2exsel_card['priced'] ) ) {
				$theme2exsel_more[] = theme2exsel_quad_card_html( $theme2exsel_card );
			} else {
				$envision_plain[] = theme2exsel_quad_card_html( $theme2exsel_card );
			}
		}
		foreach ( $envision_brands as $theme2exsel_brand_card ) {
			$theme2exsel_more[] = theme2exsel_quad_card_html( $theme2exsel_brand_card );
		}
		$theme2exsel_more = array_merge( $theme2exsel_more, $envision_plain );
		$theme2exsel_tall = envision_home_priced_tall_html( $envision_cards );
		// The rail follows this grid; add its teaser only when it completes a desktop row.
		if ( $theme2exsel_tall && 3 === count( $theme2exsel_more ) % 4 ) {
			array_splice( $theme2exsel_more, min( 8, count( $theme2exsel_more ) ), 0, array( $theme2exsel_tall ) );
		}
		// Founder 2026-11-11: no card left alone on a row. The grid is 4 across on desktop (2 on tablet), so
		// drop the trailing cards of an incomplete row.
		if ( count( $theme2exsel_more ) > 4 && 0 !== count( $theme2exsel_more ) % 4 ) {
			$theme2exsel_more = array_slice( $theme2exsel_more, 0, count( $theme2exsel_more ) - count( $theme2exsel_more ) % 4 );
		}
		if ( $theme2exsel_more ) {
			echo '<section class="cds" id="departments" aria-labelledby="dept-h"><h2 class="vh" id="dept-h">' . esc_html__( 'Shop by department', 'theme2exsel' ) . '</h2>'
				. implode( '', $theme2exsel_more ) // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builders.
				. '</section>';
		}
		envision_home_priced_rail( $envision_pool );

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
