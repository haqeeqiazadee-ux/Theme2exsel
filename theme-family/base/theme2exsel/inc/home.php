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
