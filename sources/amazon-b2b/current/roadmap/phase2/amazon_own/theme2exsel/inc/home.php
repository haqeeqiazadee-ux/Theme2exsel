<?php
/**
 * Home page parts (home v4 anatomy): hero strip, quad cards, answer card, new-in rail and the
 * trade-account sign-in strip. No deals rail and no best-sellers rail, ever (DMCC; R&D Q5).
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * The hero strip: six flat tiles, three photos each, pause / dots / arrows (shown by the
 * script only), autoplay only without reduced motion.
 */
function theme2exsel_hero() {
	$tiles = theme2exsel_hero_tiles();
	if ( ! $tiles ) {
		return;
	}
	$n    = count( $tiles );
	$dots = '';
	$body = '';
	foreach ( $tiles as $i => $t ) {
		/* translators: 1: slide number, 2: slide count, 3: title */
		$dots .= '<button type="button" class="hx__dot" data-go="' . esc_attr( (string) $i ) . '" aria-controls="hx-track" aria-label="' . esc_attr( sprintf( __( 'Show slide %1$d of %2$d: %3$s', 'theme2exsel' ), $i + 1, $n, $t['title'] ) ) . '"' . ( 0 === $i ? ' aria-current="true"' : '' ) . '></button>';
		$light = in_array( $t['colour'], array( 'blue', 'purple', 'ink' ), true );
		$art   = '';
		foreach ( array_slice( $t['images'], 0, 3 ) as $k => $img ) {
			$sizes = 0 === $k ? '(min-width:1100px) 260px, (min-width:768px) 22vw, 60vw' : '(min-width:1100px) 130px, (min-width:768px) 11vw, 30vw';
			$load  = ( 0 === $i && 0 === $k ) ? true : ( $i < 3 ? 'eager' : false );
			$pic   = theme2exsel_image_html( $img, 0 === $k ? 'woocommerce_single' : 'woocommerce_thumbnail', $sizes, $load );
			$art .= $pic ? '<figure>' . $pic . '</figure>' : '';
		}
		$cta   = isset( $t['cta'] ) ? $t['cta'] : __( 'Shop now', 'theme2exsel' );
		$copy  = '<div class="hx__copy"><h2 class="hx__h">' . esc_html( $t['title'] ) . '</h2>'
			. ( $t['sub'] ? '<p class="hx__p">' . esc_html( $t['sub'] ) . '</p>' : '' )
			. ( $t['url'] ? '<a class="btn hx__cta hx__cta--' . ( $light ? 'light' : 'ink' ) . '" href="' . esc_url( $t['url'] ) . '">' . esc_html( $cta ) . '<span class="vh"> ' . esc_html( $t['title'] ) . '</span></a>' : '' )
			. '</div>';
		/* translators: 1: slide number, 2: slide count, 3: title */
		$label = sprintf( __( '%1$d of %2$d: %3$s', 'theme2exsel' ), $i + 1, $n, $t['title'] );
		$body .= '<div class="hx__tile hx--' . esc_attr( $t['colour'] ) . ( $art ? '' : ' hx__tile--type' ) . '" id="hx-' . esc_attr( (string) ( $i + 1 ) ) . '" role="group" aria-roledescription="' . esc_attr__( 'slide', 'theme2exsel' ) . '" aria-label="' . esc_attr( $label ) . '">'
			. $copy . ( $art ? '<div class="hx__art hx__art--n' . esc_attr( (string) min( 3, count( $t['images'] ) ) ) . '" aria-hidden="true">' . $art . '</div>' : '' ) . '</div>';
	}
	$html = '<section class="hx" id="featured" aria-roledescription="' . esc_attr__( 'carousel', 'theme2exsel' ) . '" aria-label="' . esc_attr__( 'Featured departments', 'theme2exsel' ) . '">'
		. '<div class="hx__bar" data-hx-ctl hidden><button type="button" class="hx__btn hx__pause" id="hx-pause" aria-controls="hx-track" aria-label="' . esc_attr__( 'Pause slideshow', 'theme2exsel' ) . '">'
		. theme2exsel_icon( 'pause', 'i-pause' ) . theme2exsel_icon( 'play', 'i-play' ) . '</button>'
		. '<span class="hx__dots" role="group" aria-label="' . esc_attr__( 'Choose a slide', 'theme2exsel' ) . '">' . $dots . '</span></div>'
		. '<button type="button" class="hx__nav hx__prev" data-hx-ctl hidden aria-controls="hx-track" aria-label="' . esc_attr__( 'Previous slide', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>'
		. '<button type="button" class="hx__nav hx__next" data-hx-ctl hidden aria-controls="hx-track" aria-label="' . esc_attr__( 'Next slide', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>'
		. '<div class="hx__vp" id="hx-track" aria-live="off">' . $body . '</div></section>';
	printf( '%s', $html ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- every dynamic tile value and image is escaped by the builders above.
}

/**
 * One quad card (four pictures with captions, a "See more" link).
 *
 * @param array $card id, title, url, kind, items[] (name, url, count, image, dept).
 * @param array $args more_label, more_url, class, id, heading_attr.
 * @return string Escaped HTML.
 */
function theme2exsel_quad_card_html( $card, $args = array() ) {
	$args  = wp_parse_args(
		$args,
		array(
			/* translators: %s: card title */
			'more_label' => __( 'See more', 'theme2exsel' ),
			'more_url'   => isset( $card['url'] ) ? $card['url'] : '',
			'class'      => 'cd cd--' . ( isset( $card['kind'] ) ? $card['kind'] : 'depts' ),
			'id'         => 'cd-' . ( isset( $card['id'] ) ? $card['id'] : wp_rand() ),
			'heading'    => '',
		)
	);
	$items = '';
	foreach ( array_slice( $card['items'], 0, 4 ) as $it ) {
		$pic   = theme2exsel_image_html( $it['image'], 'woocommerce_thumbnail', '(min-width:1100px) 140px, (min-width:768px) 22vw, 42vw', false );
		$count = ! empty( $it['count'] ) ? '<small> &middot; ' . esc_html(
			/* translators: %s: number of items */
			sprintf( __( '%s items', 'theme2exsel' ), number_format_i18n( (int) $it['count'] ) )
		) . '</small>' : '';
		$dept  = ! empty( $it['dept'] ) ? ' data-dept="' . esc_attr( $it['name'] ) . '"' : '';
		// A product tile carries the same price line as every other product tile (founder 2026-11-11):
		// the price, or "Price on enquiry". Department and brand tiles resolve to no product and stay as they are.
		$pid   = isset( $it['product_id'] ) ? (int) $it['product_id'] : ( empty( $it['dept'] ) && function_exists( 'wc_get_product' ) ? url_to_postid( $it['url'] ) : 0 );
		$prod  = $pid && 'product' === get_post_type( $pid ) ? wc_get_product( $pid ) : null;
		$price = $prod ? '<span class="cd__cap"><b>' . esc_html( trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $prod, 'listing' ) ) ) ) . '</b></span>' : '';
		$items .= '<li><a href="' . esc_url( $it['url'] ) . '"' . $dept . '><span class="cd__img">' . $pic . '</span><span class="cd__cap">' . esc_html( $it['name'] ) . $count . '</span>' . $price . '</a></li>';
	}
	$more = $args['more_url'] ? '<a class="cd__more" href="' . esc_url( $args['more_url'] ) . '">' . esc_html( $args['more_label'] )
		. ( __( 'See more', 'theme2exsel' ) === $args['more_label'] ? '<span class="vh"> ' . esc_html(
			/* translators: %s: card title */
			sprintf( __( 'in %s', 'theme2exsel' ), $card['title'] )
		) . '</span>' : '' ) . '</a>' : '';
	return '<div class="' . esc_attr( $args['class'] ) . '" id="' . esc_attr( (string) $args['id'] ) . '"><h2 class="cd__h"' . $args['heading'] . '>' . esc_html( $card['title'] ) . '</h2><ul class="cd__quad">' . $items . '</ul>' . $more . '</div>';
}

/**
 * The quote card: the four largest departments; the script swaps in the visitor's own quote
 * list ("Continue with your quote list") when this browser holds one.
 *
 * @param array[] $cards Department cards (their first picture is reused).
 * @return string Escaped HTML.
 */
function theme2exsel_quote_card_html( $cards ) {
	$items = array();
	if ( theme2exsel_approved_home_available() ) {
		foreach ( $cards as $c ) {
			if ( count( $items ) >= 4 ) {
				break;
			}
			$items[] = array( 'name' => $c['title'], 'url' => $c['url'], 'count' => 0, 'image' => $c['items'][0]['image'], 'dept' => true );
		}
	}
	foreach ( theme2exsel_approved_home_available() ? array() : theme2exsel_top_departments( 0, true ) as $d ) {
		if ( count( $items ) >= 4 ) {
			break;
		}
		$img = theme2exsel_term_image( $d['id'] );
		if ( $img ) {
			$items[] = array(
				'name'  => $d['name'],
				'url'   => $d['url'],
				'count' => 0,
				'image' => $img,
				'dept'  => true,
			);
		}
	}
	if ( count( $items ) < 4 ) {
		foreach ( $cards as $c ) {
			if ( count( $items ) >= 4 ) {
				break;
			}
			$items[] = array(
				'name'  => $c['title'],
				'url'   => $c['url'],
				'count' => 0,
				'image' => $c['items'][0]['image'],
				'dept'  => true,
			);
		}
	}
	if ( count( $items ) < 4 ) {
		return '';
	}
	return theme2exsel_quad_card_html(
		array(
			'id'    => 'quote',
			'title' => __( 'Start a quote list', 'theme2exsel' ),
			'items' => $items,
		),
		array(
			'more_label' => __( 'How trade buying works', 'theme2exsel' ),
			'more_url'   => (string) apply_filters( 'theme2exsel_trade_buying_url', '#ft-terms' ),
			'class'      => 'cd cd--quote',
			'id'         => 'quote-card',
			'heading'    => ' data-qc-h',
		)
	);
}

/**
 * The tall "New in" card: the newest product with a photo.
 *
 * @return string Escaped HTML.
 */
function theme2exsel_new_in_card_html() {
	$pid = 0;
	foreach ( theme2exsel_new_in( 6 ) as $id ) {
		$p = wc_get_product( $id );
		if ( $p && theme2exsel_product_title_ok( $p ) ) {
			$pid = (int) $id;
			break;
		}
	}
	if ( ! $pid ) {
		return '';
	}
	$pic = theme2exsel_image_html( (int) get_post_thumbnail_id( $pid ), 'woocommerce_single', '(min-width:1100px) 300px, (min-width:768px) 45vw, 90vw', false );
	return '<div class="cd cd--tall" id="cd-new"><h2 class="cd__h">' . esc_html__( 'New in', 'theme2exsel' ) . '</h2><a class="cd__one" href="' . esc_url( get_permalink( $pid ) ) . '"><span class="cd__img">' . $pic . '</span><span class="cd__cap">'
		. esc_html( theme2exsel_product_title( wc_get_product( $pid ) ) ) . '</span></a><a class="cd__more" href="#new">' . esc_html__( 'See all new in', 'theme2exsel' ) . '</a></div>';
}

/**
 * The answer card: kicker, H1, the answer paragraph, two buttons and the helper intents.
 *
 * @param array[] $tops Top departments.
 */
function theme2exsel_answer_card( $tops ) {
	$site    = theme2exsel_site_name();
	$heading = trim( (string) theme2exsel_opt( 't2x_answer_heading' ) );
	if ( '' === $heading ) {
		$tag     = theme2exsel_dmcc_clean( get_bloginfo( 'description' ) );
		$heading = $tag ? $site . ': ' . $tag : $site;
	}
	$heading = theme2exsel_display_identity( $heading, $site );
	$kicker  = theme2exsel_dmcc_clean( (string) theme2exsel_opt( 't2x_answer_kicker' ) );
	$text = trim( (string) theme2exsel_opt( 't2x_answer_text' ) );
	if ( '' === $text ) {
		$parts = array();
		foreach ( array_slice( $tops, 0, 3 ) as $d ) {
			/* translators: 1: number of items, 2: department */
			$parts[] = sprintf( __( '%1$s items in %2$s', 'theme2exsel' ), number_format_i18n( $d['count'] ), $d['name'] );
		}
		$list = $parts ? implode( ', ', array_slice( $parts, 0, -1 ) ) . ( count( $parts ) > 1 ? ' ' . __( 'and', 'theme2exsel' ) . ' ' : '' ) . end( $parts ) : '';
		if ( theme2exsel_show_prices() ) {
			// Presentation-aware: never hardcode one destination's VAT/tax wording
			// (theme2exsel_current_presentation(), inc/price-presentation.php).
			switch ( theme2exsel_current_presentation() ) {
				case 'net_plus_vat':
					$tail = __( 'Prices excl. VAT; VAT shown separately at checkout. Add to your basket, or build a quote list and we reply with trade terms.', 'theme2exsel' );
					break;
				case 'us_tax_breakdown':
					$tail = __( 'Sales tax calculated at checkout. Add to your basket, or build a quote list and we reply with trade terms.', 'theme2exsel' );
					break;
				default:
					$tail = __( 'Total prices shown. Add to your basket, or build a quote list and we reply with trade terms.', 'theme2exsel' );
			}
		} else {
			$tail = __( 'Price on enquiry, single units welcome: build a quote list and we reply with trade pricing.', 'theme2exsel' );
		}
		/* translators: 1: site name, 2: department list, 3: closing sentence */
		$text = $list ? sprintf( __( '%1$s supplies UK trade buyers: %2$s. %3$s', 'theme2exsel' ), $site, $list, $tail ) : $site . '. ' . $tail;
	}
	$text  = theme2exsel_dmcc_clean( $text );
	$first = $tops ? $tops[0] : null;
	$chips = array(
		array( 'find', __( 'Find a product', 'theme2exsel' ), '#departments' ),
		array( 'delivery', __( 'Delivery', 'theme2exsel' ), '#ft-terms' ),
		array( 'returns', __( 'Returns', 'theme2exsel' ), '#ft-terms' ),
		array( 'warranty', __( 'Warranty', 'theme2exsel' ), '#ft-terms' ),
		array( 'price', __( 'Getting a price', 'theme2exsel' ), '#ft-terms' ),
		array( 'business', __( 'Ordering as a business', 'theme2exsel' ), '#ft-terms' ),
	);
	?>
<section class="ab" id="about" aria-labelledby="intro-h"><div class="ab__main">
	<?php if ( '' !== $kicker ) : ?>
	<p class="ab__kick"><?php echo esc_html( $kicker ); ?></p>
	<?php endif; ?>
	<h1 id="intro-h"><?php echo esc_html( $heading ); ?></h1>
	<p class="answer"><?php echo esc_html( $text ); ?></p>
	<p class="ab__cta">
		<?php if ( $first ) : ?>
		<a class="btn btn--primary" href="<?php echo esc_url( $first['url'] ); ?>">
			<?php
			/* translators: %s: department */
			echo esc_html( sprintf( __( 'Browse %s', 'theme2exsel' ), $first['name'] ) );
			?>
		</a>
		<?php endif; ?>
		<a class="btn btn--secondary" href="<?php echo esc_url( (string) apply_filters( 'theme2exsel_trade_buying_url', '#ft-terms' ) ); ?>"><?php esc_html_e( 'How trade buying works', 'theme2exsel' ); ?></a>
	</p>
</div><div class="ab__help" id="help"><h2 class="ab__h2" id="help-h"><?php esc_html_e( 'How can we help?', 'theme2exsel' ); ?></h2><p class="ab__sub"><?php theme2exsel_has_human_route() ? esc_html_e( 'Answers come from our published terms; a person replies to anything else.', 'theme2exsel' ) : esc_html_e( 'Answers come from our published terms.', 'theme2exsel' ); ?></p><p class="help__chips">
	<?php foreach ( $chips as $chip ) : $chip_link = (string) apply_filters( 'theme2exsel_help_chip_url', $chip[2], $chip[0] ); ?>
<a class="help__chip" href="<?php echo esc_url( $chip_link ); ?>"<?php if ( $chip_link === $chip[2] ) : ?> data-as-open="<?php echo esc_attr( $chip[0] ); ?>"<?php endif; ?>><?php echo esc_html( $chip[1] ); ?></a>
	<?php endforeach; ?>
<button type="button" class="help__chip" data-as-open="quote" hidden><?php esc_html_e( 'My quote list', 'theme2exsel' ); ?></button>
	<?php $theme2exsel_person = theme2exsel_person_url( __( 'Question from the website', 'theme2exsel' ), __( 'Page:', 'theme2exsel' ) . ' ' . home_url( '/' ) ); ?>
	<?php if ( '' !== $theme2exsel_person ) : ?>
<a class="help__chip" href="<?php echo esc_url( $theme2exsel_person, array( 'mailto', 'http', 'https' ) ); ?>" rel="nofollow"><?php esc_html_e( 'Ask a person', 'theme2exsel' ); ?></a>
	<?php endif; ?>
</p></div></section>
	<?php
}

/**
 * The new-in rail: the newest products, newest first.
 */
function theme2exsel_new_in_rail() {
	$limit = (int) theme2exsel_opt( 't2x_new_in_count' );
	$ids   = theme2exsel_new_in( $limit );
	if ( ! $ids ) {
		return;
	}
	$cards = '';
	$shown = 0;
	foreach ( $ids as $pid ) {
		if ( $limit > 0 && $shown >= $limit ) {
			break;
		}
		$product = wc_get_product( $pid );
		if ( ! $product || ! theme2exsel_product_title_ok( $product ) ) {
			continue;
		}
		$name  = theme2exsel_product_title( $product );
		$brand = theme2exsel_product_brand( $product );
		$meta  = implode( ' · ', array_filter( array( $brand, (string) $product->get_sku() ) ) );
		$price = trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $product, 'listing' ) ) );
		$pic   = theme2exsel_image_html( $product->get_image_id(), 'woocommerce_thumbnail', '(min-width:768px) 180px, 44vw', false );
		if ( '' === $pic ) {
			continue;
		}
		$cards .= '<li><a class="rl__card" href="' . esc_url( $product->get_permalink() ) . '"><span class="rl__img">' . $pic . '</span><span class="rl__ttl">' . esc_html( $name ) . '</span>'
			. ( $meta ? '<span class="rl__meta">' . esc_html( $meta ) . '</span>' : '' )
			. '<span class="rl__meta"><b>' . esc_html( '' !== $price ? $price : __( 'Price on enquiry', 'theme2exsel' ) ) . '</b></span></a></li>';
		++$shown;
	}
	if ( '' === $cards ) {
		return;
	}
	$sub = theme2exsel_show_prices()
		? __( 'Recently added products, newest first.', 'theme2exsel' )
		: __( 'Recently added products, newest first. Every item is priced on enquiry.', 'theme2exsel' );
	echo '<section class="rl" id="new" aria-labelledby="new-h"><div class="rl__head"><h2 id="new-h">' . esc_html__( 'New in', 'theme2exsel' ) . '</h2><p>' . esc_html( $sub ) . '</p></div><div class="rl__wrap">'
		. '<button type="button" class="rl__nav rl__prev" hidden aria-controls="rl-track" aria-label="' . esc_attr__( 'Scroll left', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG.
		. '<button type="button" class="rl__nav rl__next" hidden aria-controls="rl-track" aria-label="' . esc_attr__( 'Scroll right', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG.
		. '<ul class="rl__track" id="rl-track">' . $cards . '</ul></div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cards escaped above.
}

/**
 * The trade-account sign-in strip.
 */
function theme2exsel_signin_strip() {
	$acct = theme2exsel_route( 'account' );
	if ( ! $acct ) {
		return;
	}
	?>
<section class="si" aria-labelledby="si-h"><h2 id="si-h"><?php esc_html_e( 'Trade account', 'theme2exsel' ); ?></h2><p><?php esc_html_e( 'Sign in for your saved quotes, orders and trade terms', 'theme2exsel' ); ?></p><a class="btn btn--primary si__btn" href="<?php echo esc_url( $acct ); ?>"><?php esc_html_e( 'Sign in', 'theme2exsel' ); ?></a><p class="si__new"><?php esc_html_e( 'New customer?', 'theme2exsel' ); ?> <a href="<?php echo esc_url( $acct ); ?>"><?php esc_html_e( 'Open a trade account', 'theme2exsel' ); ?></a></p></section>
	<?php
}

const THEME2EXSEL_HOME_PRICED_MIN         = 4;   // Fewer priced products with a photo than one card: normal home.
const THEME2EXSEL_HOME_PRICED_PAGE        = 200; // Pool query page size; every page is read, so this is not a cap.
const THEME2EXSEL_HOME_PRICED_BRAND_CARDS = 4;   // The home shows at most four brand cards.
const THEME2EXSEL_HOME_PRICED_RAIL_MAX    = 24;  // Upper bound for the priced rail (the rail-length option is 4 to 24).

/**
 * Is the "priced products only" home switched on in the Customizer?
 *
 * @return bool
 */
function theme2exsel_home_priced_enabled() {
	return (bool) theme2exsel_opt( 't2x_home_priced_only' );
}

/**
 * Product ids the priced home shows: every published, catalogue-visible, listable product the theme
 * shows with a price (theme2exsel_product_has_price), in any stock state, with or without a photo,
 * newest first. A positive WooCommerce _price narrows the query; the theme's predicate decides.
 * Built once per request and not cached across requests: prices and the price presentation can
 * change per request (destination) and without a product save.
 *
 * @return int[]
 */
function theme2exsel_home_priced_pool() {
	static $pool = null;
	if ( null !== $pool ) {
		return $pool;
	}
	$pool = array();
	if ( ! theme2exsel_wc_active() || ! function_exists( 'wc_get_product' ) || ! function_exists( 'theme2exsel_product_has_price' ) ) {
		return $pool;
	}
	for ( $page = 1; ; ++$page ) {
		$q = new WP_Query(
			array(
				'post_type'           => 'product',
				'post_status'         => 'publish',
				'posts_per_page'      => THEME2EXSEL_HOME_PRICED_PAGE,
				'paged'               => $page,
				'fields'              => 'ids',
				'no_found_rows'       => true,
				'ignore_sticky_posts' => true,
				'orderby'             => array(
					'date' => 'DESC',
					'ID'   => 'DESC',
				),
				'meta_query'          => array( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_meta_query
					array(
						'key'     => '_price',
						'value'   => 0,
						'compare' => '>',
						'type'    => 'DECIMAL(12,2)',
					),
				),
				'tax_query'           => array( // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
					array(
						'taxonomy' => 'product_visibility',
						'field'    => 'name',
						'terms'    => array( 'exclude-from-catalog' ),
						'operator' => 'NOT IN',
					),
				),
			)
		);
		foreach ( $q->posts as $pid ) {
			$product = wc_get_product( (int) $pid );
			if ( $product && $product->is_visible() && theme2exsel_product_listable( $product ) && theme2exsel_product_has_price( $product, 'listing' ) ) {
				$pool[] = (int) $pid;
			}
		}
		if ( count( $q->posts ) < THEME2EXSEL_HOME_PRICED_PAGE ) {
			break;
		}
	}
	$pool = array_values( array_unique( $pool ) );
	return $pool;
}

/**
 * A pool product can be a card tile when it has a photo. Products without one still appear in the rail.
 *
 * @param int $pid Product id.
 * @return bool
 */
function theme2exsel_home_priced_has_photo( $pid ) {
	$product = wc_get_product( (int) $pid );
	if ( ! $product ) {
		return false;
	}
	$image = (int) $product->get_image_id();
	return $image > 0 && '' !== (string) wp_get_attachment_url( $image );
}

/**
 * The pool products that can be card tiles (they have a photo), newest first.
 *
 * @param int[] $pool Priced product ids.
 * @return int[]
 */
function theme2exsel_home_priced_card_pool( $pool ) {
	return array_values( array_filter( (array) $pool, 'theme2exsel_home_priced_has_photo' ) );
}

/**
 * The priced home serves this request: switched on, the front page, WooCommerce active and at least
 * four priced products with a photo. Otherwise the theme's normal home is served.
 *
 * @return bool
 */
function theme2exsel_home_priced_active() {
	static $active = null;
	if ( null !== $active ) {
		return $active;
	}
	$active = ! is_admin() && is_front_page() && theme2exsel_home_priced_enabled() && theme2exsel_wc_active()
		&& function_exists( 'wc_get_product' )
		&& count( theme2exsel_home_priced_card_pool( theme2exsel_home_priced_pool() ) ) >= THEME2EXSEL_HOME_PRICED_MIN;
	return $active;
}

/**
 * The department a category belongs to: its top-level ancestor, or itself at the top.
 *
 * @param int $tid product_cat term id.
 * @return int
 */
function theme2exsel_home_priced_root_term( $tid ) {
	$up = get_ancestors( (int) $tid, 'product_cat', 'taxonomy' );
	return $up ? (int) end( $up ) : (int) $tid;
}

/**
 * The product category a tile links to (its URL path ends in the category slug), or 0.
 *
 * @param string $url Tile URL.
 * @return int
 */
function theme2exsel_home_priced_url_term( $url ) {
	$slug = basename( trim( (string) wp_parse_url( (string) $url, PHP_URL_PATH ), '/' ) );
	$term = '' !== $slug ? get_term_by( 'slug', $slug, 'product_cat' ) : false;
	return ( $term && ! is_wp_error( $term ) ) ? (int) $term->term_id : 0;
}

/**
 * The departments (top-level product_cat term ids) of a product.
 *
 * @param int $pid Product id.
 * @return int[]
 */
function theme2exsel_home_priced_product_roots( $pid ) {
	static $memo = array();
	$pid = (int) $pid;
	if ( isset( $memo[ $pid ] ) ) {
		return $memo[ $pid ];
	}
	$ids = function_exists( 'wc_get_product_term_ids' )
		? wc_get_product_term_ids( $pid, 'product_cat' )
		: wp_get_post_terms( $pid, 'product_cat', array( 'fields' => 'ids' ) );
	$roots = array();
	foreach ( is_wp_error( $ids ) ? array() : (array) $ids as $tid ) {
		$roots[ theme2exsel_home_priced_root_term( (int) $tid ) ] = true;
	}
	$memo[ $pid ] = array_keys( $roots );
	return $memo[ $pid ];
}

/**
 * A tile for one pool product, in the shape theme2exsel_quad_card_html() takes (product_id gives it
 * its price line).
 *
 * @param int $pid Product id.
 * @return array
 */
function theme2exsel_home_priced_product_item( $pid ) {
	$pid     = (int) $pid;
	$product = wc_get_product( $pid );
	return array(
		'name'       => theme2exsel_product_title( $product ),
		'url'        => get_permalink( $pid ),
		'count'      => 0,
		'image'      => $product ? (int) $product->get_image_id() : 0,
		'dept'       => false,
		'product_id' => $pid,
	);
}

/**
 * Category tiles from the given departments that the card does not show yet, largest first.
 *
 * @param int[] $roots Department term ids.
 * @param array $shown Term id => true for categories already on the card.
 * @param int   $need  How many tiles are wanted.
 * @return array[]
 */
function theme2exsel_home_priced_category_tiles( $roots, $shown, $need ) {
	$cands = array();
	foreach ( (array) $roots as $root ) {
		$terms = get_terms(
			array(
				'taxonomy'   => 'product_cat',
				'parent'     => (int) $root,
				'hide_empty' => true,
			)
		);
		if ( is_wp_error( $terms ) || ! is_array( $terms ) ) {
			continue;
		}
		foreach ( $terms as $term ) {
			if ( ! isset( $shown[ $term->term_id ] ) && '' !== theme2exsel_term_label( $term ) && ! theme2exsel_home_departments_term_excluded( $term ) ) {
				$cands[] = $term;
			}
		}
	}
	usort(
		$cands,
		function ( $a, $b ) {
			$diff = (int) $b->count - (int) $a->count;
			return $diff ? $diff : strcmp( $a->name, $b->name );
		}
	);
	$out = array();
	foreach ( $cands as $term ) {
		if ( count( $out ) >= (int) $need ) {
			break;
		}
		$image = (int) theme2exsel_term_image( $term->term_id );
		$link  = get_term_link( $term );
		if ( $image && ! is_wp_error( $link ) ) {
			$out[] = array(
				'name'  => html_entity_decode( $term->name, ENT_QUOTES, 'UTF-8' ),
				'url'   => $link,
				'count' => (int) $term->count,
				'image' => $image,
				'dept'  => true,
			);
		}
	}
	return $out;
}

/**
 * The theme's department cards with every product tile replaced by a priced product from the same
 * department. A card's departments are those of its category tiles, its "See more" link and the
 * products the theme picked for it. Category tiles stay. A card short of priced products is topped up
 * with more category tiles from its departments; a card that still has fewer than four tiles is
 * dropped, as the theme does. A card whose product tiles all came from departments with no priced
 * product is returned marked 'filler' (theme2exsel_home_priced_fill_extras() replaces it).
 *
 * @param array[] $cards theme2exsel_home_cards() output.
 * @param int[]   $pool  Priced product ids with a photo, newest first.
 * @param array   $used  Product id => true, shared across cards so a product shows on one card only.
 * @return array[]
 */
function theme2exsel_home_priced_cards( $cards, $pool, &$used ) {
	$out = array();
	foreach ( (array) $cards as $card ) {
		$roots = array();
		$shown = array();
		$items = array();
		$wants = 0;
		$asked = 0;
		$more  = theme2exsel_home_priced_url_term( isset( $card['url'] ) ? (string) $card['url'] : '' );
		if ( $more ) {
			$roots[ theme2exsel_home_priced_root_term( $more ) ] = true;
		}
		foreach ( (array) $card['items'] as $it ) {
			if ( ! empty( $it['dept'] ) ) {
				$tid = theme2exsel_home_priced_url_term( (string) $it['url'] );
				if ( $tid ) {
					$roots[ theme2exsel_home_priced_root_term( $tid ) ] = true;
					$shown[ $tid ] = true;
				}
				$items[] = $it;
				continue;
			}
			++$wants;
			++$asked;
			$pid = isset( $it['product_id'] ) ? (int) $it['product_id'] : url_to_postid( (string) $it['url'] );
			foreach ( $pid ? theme2exsel_home_priced_product_roots( $pid ) : array() as $root ) {
				$roots[ $root ] = true;
			}
		}
		foreach ( (array) $pool as $pid ) {
			if ( $wants <= 0 ) {
				break;
			}
			if ( ! isset( $used[ $pid ] ) && array_intersect( theme2exsel_home_priced_product_roots( $pid ), array_keys( $roots ) ) ) {
				$items[]      = theme2exsel_home_priced_product_item( $pid );
				$used[ $pid ] = true;
				--$wants;
			}
		}
		if ( $asked > 0 && $wants === $asked ) {
			// The theme filled this card with products and none of its departments has a priced one:
			// it becomes a priced-products card, not a card of loosely related category tiles.
			$card['filler'] = true;
			$card['priced'] = 0;
			$out[]          = $card;
			continue;
		}
		if ( count( $items ) < 4 ) {
			$items = array_merge( $items, theme2exsel_home_priced_category_tiles( array_keys( $roots ), $shown, 4 - count( $items ) ) );
		}
		if ( count( $items ) >= 4 ) {
			$card['items']  = array_slice( $items, 0, 4 );
			$card['priced'] = count(
				array_filter(
					$card['items'],
					function ( $it ) {
						return ! empty( $it['product_id'] );
					}
				)
			);
			$out[]          = $card;
		}
	}
	return $out;
}

/**
 * "Shop <brand>" cards from the priced products: brands with four or more, the largest first, at most
 * four cards. Products not already shown on a department card come first.
 *
 * @param int[] $pool Priced product ids with a photo, newest first.
 * @param array $used Product id => true for products already shown; the brand cards' products are added.
 * @return array[]
 */
function theme2exsel_home_priced_brand_cards( $pool, &$used ) {
	$pool  = array_values( (array) $pool );
	$rank  = array_flip( $pool );
	$taken = $used;
	usort(
		$pool,
		function ( $a, $b ) use ( $rank, $taken ) {
			$diff = (int) isset( $taken[ $a ] ) - (int) isset( $taken[ $b ] );
			return $diff ? $diff : $rank[ $a ] - $rank[ $b ];
		}
	);
	$by = array();
	foreach ( $pool as $pid ) {
		$brand = trim( (string) theme2exsel_product_brand( wc_get_product( $pid ) ) );
		if ( '' !== $brand ) {
			$by[ $brand ][] = $pid;
		}
	}
	uksort(
		$by,
		function ( $a, $b ) use ( $by ) {
			$diff = count( $by[ $b ] ) - count( $by[ $a ] );
			return $diff ? $diff : strcmp( (string) $a, (string) $b );
		}
	);
	$out = array();
	foreach ( $by as $brand => $ids ) {
		if ( count( $ids ) < 4 || count( $out ) >= THEME2EXSEL_HOME_PRICED_BRAND_CARDS ) {
			continue;
		}
		$four = array_slice( $ids, 0, 4 );
		foreach ( $four as $pid ) {
			$used[ $pid ] = true;
		}
		$out[] = array(
			'id'    => 'brand-' . sanitize_title( (string) $brand ),
			/* translators: %s: brand name */
			'title' => sprintf( __( 'Shop %s', 'theme2exsel' ), (string) $brand ),
			'url'   => theme2exsel_product_search_url( (string) $brand ),
			'kind'  => 'products',
			'items' => array_map( 'theme2exsel_home_priced_product_item', $four ),
		);
	}
	return $out;
}

/**
 * Replace each 'filler' card with a card of four priced products, those not shown yet first.
 *
 * @param array[] $cards theme2exsel_home_priced_cards() output.
 * @param int[]   $pool  Priced product ids with a photo, newest first (at least four).
 * @param array   $used  Product id => true for products already shown; the new cards' products are added.
 * @return array[]
 */
function theme2exsel_home_priced_fill_extras( $cards, $pool, &$used ) {
	$n = 0;
	foreach ( $cards as $i => $card ) {
		if ( empty( $card['filler'] ) ) {
			continue;
		}
		$pick = array();
		foreach ( array( true, false ) as $fresh_only ) {
			foreach ( (array) $pool as $pid ) {
				if ( count( $pick ) < 4 && ! in_array( $pid, $pick, true ) && ( ! $fresh_only || ! isset( $used[ $pid ] ) ) ) {
					$pick[] = $pid;
				}
			}
		}
		foreach ( $pick as $pid ) {
			$used[ $pid ] = true;
		}
		++$n;
		$cards[ $i ] = array(
			'id'     => 'priced-' . $n,
			'title'  => 1 === $n ? __( 'Priced products', 'theme2exsel' ) : __( 'More priced products', 'theme2exsel' ),
			'url'    => '#new',
			'kind'   => 'products',
			'items'  => array_map( 'theme2exsel_home_priced_product_item', $pick ),
			'priced' => count( $pick ),
		);
	}
	return $cards;
}

/**
 * The tall "New in" card: the newest priced product with a photo, with its price.
 *
 * @param int[] $pool Priced product ids with a photo, newest first.
 * @return string Escaped HTML.
 */
function theme2exsel_home_priced_tall_html( $pool ) {
	$pid     = (int) ( $pool[0] ?? 0 );
	$product = $pid ? wc_get_product( $pid ) : null;
	if ( ! $product ) {
		return '';
	}
	$pic   = theme2exsel_image_html( (int) $product->get_image_id(), 'woocommerce_single', '(min-width:1100px) 300px, (min-width:768px) 45vw, 90vw', false );
	$price = trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $product, 'listing' ) ) );
	return '<div class="cd cd--tall" id="cd-new"><h2 class="cd__h">' . esc_html__( 'New in', 'theme2exsel' ) . '</h2><a class="cd__one" href="' . esc_url( get_permalink( $pid ) ) . '"><span class="cd__img">' . $pic . '</span><span class="cd__cap">'
		. esc_html( theme2exsel_product_title( $product ) ) . '</span><span class="cd__cap"><b>' . esc_html( $price ) . '</b></span></a><a class="cd__more" href="#new">' . esc_html__( 'See priced products', 'theme2exsel' ) . '</a></div>';
}

/**
 * The priced rail: pool products with their price, newest first, photo or not, capped at the new-in
 * rail length (t2x_new_in_count, 4 to 24). The theme's rail markup, so its scroll script works.
 *
 * @param int[] $pool Priced product ids, newest first.
 */
function theme2exsel_home_priced_rail( $pool ) {
	$limit = max( THEME2EXSEL_HOME_PRICED_MIN, min( THEME2EXSEL_HOME_PRICED_RAIL_MAX, absint( theme2exsel_opt( 't2x_new_in_count' ) ) ) );
	$cards = '';
	$shown = 0;
	foreach ( (array) $pool as $pid ) {
		if ( $shown >= $limit ) {
			break;
		}
		$product = wc_get_product( $pid );
		if ( ! $product ) {
			continue;
		}
		$pic = theme2exsel_image_html( $product->get_image_id(), 'woocommerce_thumbnail', '(min-width:768px) 180px, 44vw', false );
		if ( '' === $pic ) {
			// No usable photo: the product is still listed, in the rail's empty picture frame.
			$pic = '<span class="rl__nophoto" aria-hidden="true"></span>';
		}
		$meta   = implode( ' · ', array_filter( array( theme2exsel_product_brand( $product ), (string) $product->get_sku() ) ) );
		$price  = trim( wp_strip_all_tags( theme2exsel_price_or_enquiry_html( $product, 'listing' ) ) );
		$cards .= '<li><a class="rl__card" href="' . esc_url( $product->get_permalink() ) . '"><span class="rl__img">' . $pic . '</span><span class="rl__ttl">' . esc_html( theme2exsel_product_title( $product ) ) . '</span>'
			. ( $meta ? '<span class="rl__meta">' . esc_html( $meta ) . '</span>' : '' )
			. '<span class="rl__meta"><b>' . esc_html( $price ) . '</b></span></a></li>';
		++$shown;
	}
	if ( '' === $cards ) {
		return;
	}
	echo '<section class="rl" id="new" aria-labelledby="new-h"><div class="rl__head"><h2 id="new-h">' . esc_html__( 'Priced products', 'theme2exsel' ) . '</h2><p>' . esc_html__( 'Products with a price, newest first.', 'theme2exsel' ) . '</p></div><div class="rl__wrap">'
		. '<button type="button" class="rl__nav rl__prev" hidden aria-controls="rl-track" aria-label="' . esc_attr__( 'Scroll left', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG.
		. '<button type="button" class="rl__nav rl__next" hidden aria-controls="rl-track" aria-label="' . esc_attr__( 'Scroll right', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>' // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static SVG.
		. '<ul class="rl__track" id="rl-track">' . $cards . '</ul></div></section>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- cards escaped above.
}

/**
 * Up to three hero pictures for a department: its sub-departments' pictures, then its newest
 * product photos.
 *
 * @param int $term_id Department term id.
 * @return int[] Attachment ids.
 */
function theme2exsel_home_priced_department_images( $term_id ) {
	$images = array();
	foreach ( theme2exsel_child_departments( (int) $term_id, 6 ) as $child ) {
		if ( count( $images ) >= 3 ) {
			break;
		}
		if ( theme2exsel_home_departments_term_excluded( $child ) ) {
			continue;
		}
		$image = (int) theme2exsel_term_image( $child->term_id );
		if ( $image && ! in_array( $image, $images, true ) ) {
			$images[] = $image;
		}
	}
	if ( count( $images ) < 3 ) {
		foreach ( theme2exsel_products_with_image( (int) $term_id, 3 ) as $pid ) {
			$image = (int) get_post_thumbnail_id( $pid );
			if ( $image && ! in_array( $image, $images, true ) ) {
				$images[] = $image;
			}
		}
	}
	return array_slice( $images, 0, 3 );
}

/**
 * Hero tiles from the store's current departments: the five largest top-level departments (the
 * exclusion list applies) and a "Trade account" tile in fifth place when the account page exists.
 *
 * @return array[] title, sub, colour, url, cta, images[]
 */
function theme2exsel_home_priced_hero_tiles() {
	return theme2exsel_cached(
		'home_priced_hero_tiles',
		function () {
			$palette = array( 'blue', 'orange', 'purple', 'lilac', 'lime' );
			$out     = array();
			foreach ( theme2exsel_top_departments( 0, true ) as $d ) {
				if ( count( $out ) >= count( $palette ) ) {
					break;
				}
				$out[] = array(
					'title'  => $d['name'],
					/* translators: %s: number of items */
					'sub'    => sprintf( __( '%s items for trade buyers', 'theme2exsel' ), number_format_i18n( (int) $d['count'] ) ),
					'colour' => $palette[ count( $out ) ],
					'url'    => $d['url'],
					'cta'    => __( 'Shop now', 'theme2exsel' ),
					'images' => theme2exsel_home_priced_department_images( (int) $d['id'] ),
				);
			}
			$account = theme2exsel_route( 'account' );
			if ( $out && $account ) {
				array_splice(
					$out,
					min( 4, count( $out ) ),
					0,
					array(
						array(
							'title'  => __( 'Trade account', 'theme2exsel' ),
							'sub'    => __( 'Trade prices shown online, with a quote for anything else.', 'theme2exsel' ),
							'colour' => 'ink',
							'url'    => $account,
							'cta'    => __( 'Open a trade account', 'theme2exsel' ),
							'images' => array(),
						),
					)
				);
			}
			return $out;
		}
	);
}

/**
 * The hero on the priced home. Where the theme's hero already derives its tiles from the current
 * departments (and the Customizer), it is used unchanged; where a fixed department list feeds it,
 * the tiles come from the current departments instead.
 */
function theme2exsel_home_priced_hero() {
	$fixed = function_exists( 'theme2exsel_approved_home_available' ) && theme2exsel_approved_home_available();
	if ( ! $fixed ) {
		theme2exsel_hero();
		return;
	}
	$tiles = theme2exsel_home_priced_hero_tiles();
	if ( ! $tiles ) {
		return;
	}
	printf( '%s', theme2exsel_home_priced_hero_html( $tiles ) ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
}

/**
 * Hero slider markup for the given tiles (the markup of theme2exsel_hero(), so its slider script works).
 *
 * @param array[] $tiles title, sub, colour, url, cta, images[].
 * @return string Escaped HTML.
 */
function theme2exsel_home_priced_hero_html( $tiles ) {
	$n    = count( $tiles );
	$dots = '';
	$body = '';
	foreach ( array_values( $tiles ) as $i => $t ) {
		/* translators: 1: slide number, 2: slide count, 3: title */
		$dots .= '<button type="button" class="hx__dot" data-go="' . esc_attr( (string) $i ) . '" aria-controls="hx-track" aria-label="' . esc_attr( sprintf( __( 'Show slide %1$d of %2$d: %3$s', 'theme2exsel' ), $i + 1, $n, $t['title'] ) ) . '"' . ( 0 === $i ? ' aria-current="true"' : '' ) . '></button>';
		$light = in_array( $t['colour'], array( 'blue', 'purple', 'ink' ), true );
		$art   = '';
		foreach ( array_slice( $t['images'], 0, 3 ) as $k => $img ) {
			$sizes = 0 === $k ? '(min-width:1100px) 260px, (min-width:768px) 22vw, 60vw' : '(min-width:1100px) 130px, (min-width:768px) 11vw, 30vw';
			$load  = ( 0 === $i && 0 === $k ) ? true : ( $i < 3 ? 'eager' : false );
			$pic   = theme2exsel_image_html( $img, 0 === $k ? 'woocommerce_single' : 'woocommerce_thumbnail', $sizes, $load );
			$art  .= $pic ? '<figure>' . $pic . '</figure>' : '';
		}
		$cta  = isset( $t['cta'] ) ? $t['cta'] : __( 'Shop now', 'theme2exsel' );
		$copy = '<div class="hx__copy"><h2 class="hx__h">' . esc_html( $t['title'] ) . '</h2>'
			. ( $t['sub'] ? '<p class="hx__p">' . esc_html( $t['sub'] ) . '</p>' : '' )
			. ( $t['url'] ? '<a class="btn hx__cta hx__cta--' . ( $light ? 'light' : 'ink' ) . '" href="' . esc_url( $t['url'] ) . '">' . esc_html( $cta ) . '<span class="vh"> ' . esc_html( $t['title'] ) . '</span></a>' : '' )
			. '</div>';
		/* translators: 1: slide number, 2: slide count, 3: title */
		$label = sprintf( __( '%1$d of %2$d: %3$s', 'theme2exsel' ), $i + 1, $n, $t['title'] );
		$body .= '<div class="hx__tile hx--' . esc_attr( $t['colour'] ) . ( $art ? '' : ' hx__tile--type' ) . '" id="hx-' . esc_attr( (string) ( $i + 1 ) ) . '" role="group" aria-roledescription="' . esc_attr__( 'slide', 'theme2exsel' ) . '" aria-label="' . esc_attr( $label ) . '">'
			. $copy . ( $art ? '<div class="hx__art hx__art--n' . esc_attr( (string) min( 3, count( $t['images'] ) ) ) . '" aria-hidden="true">' . $art . '</div>' : '' ) . '</div>';
	}
	return '<section class="hx" id="featured" aria-roledescription="' . esc_attr__( 'carousel', 'theme2exsel' ) . '" aria-label="' . esc_attr__( 'Featured departments', 'theme2exsel' ) . '">'
		. '<div class="hx__bar" data-hx-ctl hidden><button type="button" class="hx__btn hx__pause" id="hx-pause" aria-controls="hx-track" aria-label="' . esc_attr__( 'Pause slideshow', 'theme2exsel' ) . '">'
		. theme2exsel_icon( 'pause', 'i-pause' ) . theme2exsel_icon( 'play', 'i-play' ) . '</button>'
		. '<span class="hx__dots" role="group" aria-label="' . esc_attr__( 'Choose a slide', 'theme2exsel' ) . '">' . $dots . '</span></div>'
		. '<button type="button" class="hx__nav hx__prev" data-hx-ctl hidden aria-controls="hx-track" aria-label="' . esc_attr__( 'Previous slide', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>'
		. '<button type="button" class="hx__nav hx__next" data-hx-ctl hidden aria-controls="hx-track" aria-label="' . esc_attr__( 'Next slide', 'theme2exsel' ) . '">' . theme2exsel_icon( 'chev', '' ) . '</button>'
		. '<div class="hx__vp" id="hx-track" aria-live="off">' . $body . '</div></section>';
}

/*
 * ---- Department exclusion list -----------------------------------------------------------------
 */

/**
 * The product_cat slugs the store keeps out of the theme's department lists (Customizer option
 * t2x_home_departments_exclude, comma-separated).
 *
 * @return string[] Slugs.
 */
function theme2exsel_home_departments_excluded() {
	$raw   = (string) theme2exsel_opt( 't2x_home_departments_exclude' );
	$slugs = array();
	foreach ( explode( ',', $raw ) as $part ) {
		$slug = sanitize_title( trim( $part ) );
		if ( '' !== $slug ) {
			$slugs[ $slug ] = true;
		}
	}
	return array_keys( $slugs );
}

/**
 * Whether a product category is on the exclusion list, itself or through any ancestor.
 *
 * @param WP_Term|object $term product_cat term.
 * @return bool
 */
function theme2exsel_home_departments_term_excluded( $term ) {
	static $memo = array();
	if ( ! is_object( $term ) || ! isset( $term->term_id ) ) {
		return false;
	}
	$skip = theme2exsel_home_departments_excluded();
	if ( ! $skip ) {
		return false;
	}
	$skip = array_flip( $skip );
	$tid  = (int) $term->term_id;
	$key  = $tid . '|' . implode( ',', array_keys( $skip ) );
	if ( isset( $memo[ $key ] ) ) {
		return $memo[ $key ];
	}
	$hit = isset( $term->slug ) && isset( $skip[ (string) $term->slug ] );
	foreach ( $hit ? array() : get_ancestors( $tid, 'product_cat', 'taxonomy' ) as $ancestor ) {
		$up = get_term( (int) $ancestor, 'product_cat' );
		if ( $up && ! is_wp_error( $up ) && isset( $skip[ (string) $up->slug ] ) ) {
			$hit = true;
			break;
		}
	}
	$memo[ $key ] = $hit;
	return $hit;
}

/**
 * True only while one of the theme's department-list builders is on the call stack, so WooCommerce
 * widgets, facets and plugins issuing the same term queries keep seeing every category.
 *
 * @return bool
 */
function theme2exsel_home_departments_called_from_theme() {
	// phpcs:ignore WordPress.PHP.DevelopmentFunctions.error_log_debug_backtrace -- read-only caller check, no output.
	foreach ( debug_backtrace( DEBUG_BACKTRACE_IGNORE_ARGS, 25 ) as $frame ) {
		if ( isset( $frame['function'] ) && in_array( $frame['function'], array( 'theme2exsel_top_departments', 'theme2exsel_most_stocked' ), true ) ) {
			return true;
		}
	}
	return false;
}

/**
 * Keep the excluded departments (and their children) out of the theme's two department term queries
 * on product_cat:
 *  - parent 0, hide_empty, ordered by count (theme2exsel_top_departments(): hero defaults, home
 *    cards, department strip, footer columns, search scopes);
 *  - hide_empty with no parent, child_of, number or count order (theme2exsel_most_stocked(): the
 *    footer's most-stocked list).
 * Both lists are cached by theme2exsel_cached(); saving the Customizer bumps the cache version.
 *
 * @param array        $terms      Terms found.
 * @param string|array $taxonomies Taxonomies queried.
 * @param array        $args       Parsed query args.
 * @return array
 */
function theme2exsel_home_departments_filter_terms( $terms, $taxonomies, $args ) {
	if ( is_admin() || ! is_array( $terms ) || empty( $terms ) ) {
		return $terms;
	}
	if ( array( 'product_cat' ) !== array_values( (array) $taxonomies ) || empty( $args['hide_empty'] ) ) {
		return $terms;
	}
	if ( ! theme2exsel_home_departments_excluded() ) {
		return $terms;
	}
	// WP_Term_Query passes parsed args: 'parent' is '' when the caller did not set it and 0/'0' for
	// top-level terms. WooCommerce rewrites the default product_cat orderby, so the whole-taxonomy
	// shape is recognised by what it does not set.
	$parent     = $args['parent'] ?? '';
	$orderby    = (string) ( $args['orderby'] ?? 'name' );
	$top_shape  = ( 0 === $parent || '0' === $parent ) && 'count' === $orderby;
	$leaf_shape = '' === (string) $parent && empty( $args['child_of'] ) && empty( $args['number'] ) && 'count' !== $orderby;
	if ( ( ! $top_shape && ! $leaf_shape ) || ! theme2exsel_home_departments_called_from_theme() ) {
		return $terms;
	}
	$kept = array();
	foreach ( $terms as $t ) {
		if ( is_object( $t ) && isset( $t->term_id ) && theme2exsel_home_departments_term_excluded( $t ) ) {
			continue;
		}
		$kept[] = $t;
	}
	return $kept;
}
add_filter( 'get_terms', 'theme2exsel_home_departments_filter_terms', 10, 3 );
