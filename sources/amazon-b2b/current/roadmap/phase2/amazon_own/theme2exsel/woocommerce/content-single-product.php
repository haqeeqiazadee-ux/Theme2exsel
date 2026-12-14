<?php
/**
 * The product page, structure v2 (founder 2026-11-08): the approved Media-360 data on a marketplace layout.
 * Reference: reports/envision_bestseller_b2b/20261108_structure_v2/product_page_structure_v2.html.
 *
 * Top: gallery (with video thumbnails) · title, price or sign-in, versions, key facts, about this item · a short buy box.
 * Then: accessories · similar products in the same category · product information (two tables) · smaller sections as
 * lines that open in place · from the manufacturer (with images) · description · videos (one player and a list) ·
 * more from the brand · how we rank and buying from us beside questions and answers · recently viewed · sign-in strip
 * (guests) · provenance · (staff only) the Media-360 panel.
 * A section with no data is omitted, never rendered empty. No rating, no review, no rank, no off-site link.
 * Overrides woocommerce/templates/content-single-product.php.
 *
 * @package theme2exsel
 * @version 4.0.0
 */

defined( 'ABSPATH' ) || exit;

global $product;
if ( ! $product instanceof WC_Product ) {
	$product = wc_get_product( get_the_ID() ); // phpcs:ignore WordPress.WP.GlobalVariablesOverride.Prohibited -- WooCommerce's own global.
}
if ( ! $product ) {
	return;
}

do_action( 'woocommerce_before_single_product' );

if ( post_password_required() ) {
	echo get_the_password_form(); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- core markup.
	return;
}

$theme2exsel_title  = theme2exsel_product_title( $product );          // the SKU when the title fails the gate
$theme2exsel_tok    = theme2exsel_product_title_ok( $product );
$theme2exsel_brand  = theme2exsel_product_brand( $product );
$theme2exsel_gtin   = theme2exsel_product_gtin( $product );
$theme2exsel_sku    = (string) $product->get_sku();
$theme2exsel_images = theme2exsel_pdp_images( $product );
$theme2exsel_facts  = theme2exsel_product_facts( $product, 6 );
$theme2exsel_bull   = theme2exsel_pdp_bullets( $product );
$theme2exsel_groups = theme2exsel_pdp_spec_groups( $product );
$theme2exsel_docs   = theme2exsel_pdp_documents( $product );
$theme2exsel_box    = array_filter( array_map( 'theme2exsel_dmcc_clean', array_map( 'strval', theme2exsel_json_meta( $product->get_id(), 'ff_box_contents' ) ) ) );
$theme2exsel_reason = array_values( array_filter( array_map( 'theme2exsel_dmcc_clean', array_map( 'strval', theme2exsel_json_meta( $product->get_id(), 'ff_reasons' ) ) ) ) );
$theme2exsel_vids   = theme2exsel_pdp_videos( $product );

// ---- sections, each '' when it has no data.
$theme2exsel_sections = array();
$theme2exsel_sections['frommaker'] = theme2exsel_v2_maker( $theme2exsel_reason, $theme2exsel_images, $theme2exsel_brand );
$theme2exsel_desc = theme2exsel_dmcc_clean_html( apply_filters( 'the_content', get_the_content() ) ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- core filter.
if ( '' !== trim( wp_strip_all_tags( $theme2exsel_desc ) ) ) {
	$theme2exsel_sections['description'] = theme2exsel_pdp_section( 'description', esc_html__( 'Product description', 'theme2exsel' ), '<div id="desc-body">' . $theme2exsel_desc . '</div>' );
}
$theme2exsel_sections['videos'] = theme2exsel_v2_videos( $theme2exsel_vids, $theme2exsel_brand, (string) wp_get_attachment_image_url( $product->get_image_id(), 'large' ) );
$theme2exsel_spec = theme2exsel_v2_spec_tables( $product, $theme2exsel_groups );
if ( '' !== $theme2exsel_spec ) {
	$theme2exsel_sections['specs'] = theme2exsel_pdp_section(
		'specs',
		esc_html__( 'Product information', 'theme2exsel' ),
		$theme2exsel_spec,
		esc_html__( 'Specifications as listed in our catalogue. Rows naming a price, rating, review or rank are never shown.', 'theme2exsel' )
	);
}
// Documents open on this site only (founder 2026-11-08: nothing sends the buyer to another site).
$theme2exsel_d = '';
foreach ( $theme2exsel_docs as $theme2exsel_doc ) {
	if ( $theme2exsel_doc['embed'] ) {
		$theme2exsel_d .= '<details class="doc"><summary>' . esc_html( $theme2exsel_doc['label'] ) . '<span>' . esc_html( $theme2exsel_doc['meta'] ) . '</span></summary><div class="doc__wrap">'
			. '<iframe class="doc__view" data-src="' . esc_url( $theme2exsel_doc['href'] ) . '" title="' . esc_attr( $theme2exsel_doc['label'] ) . '" loading="lazy" referrerpolicy="no-referrer"></iframe>'
			/* translators: %s: document name */
			. '<p class="doc__links"><a href="' . esc_url( $theme2exsel_doc['href'] ) . '" rel="noopener" target="_blank">' . esc_html( sprintf( __( 'Open %s in a new tab', 'theme2exsel' ), $theme2exsel_doc['label'] ) ) . '</a></p></div></details>';
	}
}
if ( '' !== $theme2exsel_d ) {
	$theme2exsel_sections['docs'] = theme2exsel_pdp_section( 'docs', esc_html__( 'Product guides & documents', 'theme2exsel' ), '<div class="docs">' . $theme2exsel_d . '</div>', esc_html__( 'Manufacturer documents, opened here and loaded only when you open them.', 'theme2exsel' ) );
}
if ( $theme2exsel_box ) {
	$theme2exsel_li = '';
	foreach ( $theme2exsel_box as $theme2exsel_b ) {
		$theme2exsel_li .= '<li>' . esc_html( wp_strip_all_tags( $theme2exsel_b ) ) . '</li>';
	}
	$theme2exsel_sections['box'] = theme2exsel_pdp_section( 'box', esc_html__( 'What’s in the box', 'theme2exsel' ), '<ul>' . $theme2exsel_li . '</ul>', esc_html__( 'Package contents for this part number.', 'theme2exsel' ) );
}

// Questions and answers: the helper and the product answers. "Buying from us" moves beside it, under How we rank.
$theme2exsel_pfaq     = theme2exsel_pdp_product_faq( $product );
$theme2exsel_faq_rows = theme2exsel_trade_faq();
$theme2exsel_trade    = $theme2exsel_faq_rows ? '<div class="faq v2trade" id="buying"><h3 class="faq__h">' . esc_html__( 'Buying from us', 'theme2exsel' ) . '</h3>' . str_replace( '<dl class="faq">', '<dl>', theme2exsel_faq_html( $theme2exsel_faq_rows ) ) . '</div>' : '';
if ( $theme2exsel_faq_rows || $theme2exsel_pfaq ) {
	/* translators: 1: product name, 2: reference */
	$theme2exsel_qsubj  = sprintf( __( 'Question: %1$s (%2$s)', 'theme2exsel' ), mb_substr( $theme2exsel_title, 0, 60 ), $theme2exsel_gtin ? $theme2exsel_gtin : $theme2exsel_sku );
	$theme2exsel_qroute = theme2exsel_person_url( $theme2exsel_qsubj );
	$theme2exsel_faq    = ( '' !== $theme2exsel_qroute && $theme2exsel_faq_rows ? '<div class="qa">' . theme2exsel_assist_disclosure_html( 'qa__disc' ) . '<label class="qa__label" for="qa-q">' . esc_html__( 'Ask the automated helper about this product', 'theme2exsel' ) . '</label>'
		. '<input id="qa-q" type="search" autocomplete="off" placeholder="' . esc_attr__( 'e.g. which interfaces, can you deliver to my customer', 'theme2exsel' ) . '" data-subject="' . esc_attr( $theme2exsel_qsubj ) . '" data-ref="' . esc_attr( $theme2exsel_title . ( $theme2exsel_gtin ? ' / EAN ' . $theme2exsel_gtin : '' ) . ( $theme2exsel_sku ? ' / SKU ' . $theme2exsel_sku : '' ) ) . '">'
		. '<p class="qa__status" id="qa-status" aria-live="polite"></p><ol class="qa__results" id="qa-results"></ol></div>' : '' )
		. ( $theme2exsel_pfaq ? '<div class="faq"><h3 class="faq__h">' . esc_html__( 'About this product', 'theme2exsel' ) . '</h3>' . str_replace( '<dl class="faq">', '<dl>', theme2exsel_faq_html( $theme2exsel_pfaq ) ) . '</div>' : '' )
		. theme2exsel_pdp_ask_html( $theme2exsel_qroute, $theme2exsel_gtin ? $theme2exsel_gtin : ( $theme2exsel_sku ? $theme2exsel_sku : (string) $product->get_id() ) );
	$theme2exsel_sections['faq'] = theme2exsel_pdp_section(
		'faq',
		esc_html__( 'Questions and answers', 'theme2exsel' ),
		$theme2exsel_faq,
		esc_html__( 'Product answers restate the manufacturer’s specification; trade answers restate our published terms. We do not publish other customers’ questions or answers.', 'theme2exsel' )
	);
}

// Media-360 sections (inc/m360.php): variants, accessories, compliance, sustainability, care, security, licence, trust.
if ( function_exists( 'theme2exsel_m360_sections' ) ) {
	$theme2exsel_sections = array_merge( $theme2exsel_sections, theme2exsel_m360_sections( $product ) );
}
$theme2exsel_sections = array_filter( $theme2exsel_sections );
unset( $theme2exsel_sections['variants'] ); // shown as version buttons at the top.

// Product rows: similar (same category only), then more from the brand.
$theme2exsel_sim       = theme2exsel_v2_similar( $product, 8 );
$theme2exsel_sim_row   = theme2exsel_v2_card_row( $theme2exsel_sim, 'similar', __( 'Similar products', 'theme2exsel' ), __( 'From the same category on this site. Compare the specifications before you order.', 'theme2exsel' ) );
/* translators: %s: brand */
$theme2exsel_brand_row = $theme2exsel_brand ? theme2exsel_v2_card_row( theme2exsel_v2_brand_cards( $product, array_keys( $theme2exsel_sim ), 8 ), 'morebrand', sprintf( __( 'More from %s', 'theme2exsel' ), $theme2exsel_brand ) ) : '';

// Smaller sections fold into lines that open in place.
$theme2exsel_lines = theme2exsel_v2_lines( $theme2exsel_sections, array( 'box', 'docs', 'compliance', 'sustainability', 'care', 'security', 'licence' ) );

// "On this page": five links, to the sections that exist.
$theme2exsel_jump = '';
foreach ( array(
	'specs'     => __( 'Details', 'theme2exsel' ),
	'frommaker' => __( 'From the manufacturer', 'theme2exsel' ),
	'videos'    => __( 'Videos', 'theme2exsel' ),
	'faq'       => __( 'Questions', 'theme2exsel' ),
	'care'      => __( 'Warranty and returns', 'theme2exsel' ),
) as $theme2exsel_id => $theme2exsel_label ) {
	if ( isset( $theme2exsel_sections[ $theme2exsel_id ] ) ) {
		$theme2exsel_jump .= '<a href="#' . esc_attr( $theme2exsel_id ) . '">' . esc_html( $theme2exsel_label ) . '</a>';
	}
}
$theme2exsel_pick = function ( $key ) use ( $theme2exsel_sections ) {
	return isset( $theme2exsel_sections[ $key ] ) ? $theme2exsel_sections[ $key ] : '';
};
$theme2exsel_gal_vids = array();
foreach ( $theme2exsel_vids as $theme2exsel_v ) {
	if ( ! empty( $theme2exsel_v['youtube'] ) && '' !== $theme2exsel_v['poster'] ) {
		$theme2exsel_gal_vids[] = $theme2exsel_v;
	}
}
?>
<?php theme2exsel_breadcrumb(); ?>
<div id="product-<?php the_ID(); ?>" <?php wc_product_class( 'pdp pdp--v2', $product ); ?>>
	<div class="pdp__gal" id="col-gallery">
		<?php echo theme2exsel_pdp_gallery_html( $theme2exsel_images, $product ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?>
		<?php if ( $theme2exsel_gal_vids ) : ?>
		<div class="gal__vids" aria-label="<?php esc_attr_e( 'Product videos', 'theme2exsel' ); ?>">
			<?php foreach ( array_slice( $theme2exsel_gal_vids, 0, 3 ) as $theme2exsel_v ) : ?>
			<a class="gal__vid" href="#videos"><img src="<?php echo esc_url( $theme2exsel_v['poster'] ); ?>" alt="" width="96" height="54" loading="lazy" decoding="async"><span class="gal__vidplay" aria-hidden="true"></span><span class="screen-reader-text"><?php echo esc_html( sprintf( /* translators: %s: video title */ __( 'Video: %s', 'theme2exsel' ), $theme2exsel_v['title'] ) ); ?></span></a>
			<?php endforeach; ?>
		</div>
		<?php endif; ?>
	</div>
	<div class="pdp__mid" id="col-center">
		<div class="pdp__head" id="col-head">
			<?php if ( $theme2exsel_brand ) : ?>
			<p class="byline"><a href="<?php echo esc_url( theme2exsel_brand_url( $product ) ); ?>"><?php echo esc_html( sprintf( /* translators: %s: brand */ __( 'Brand: %s · more from %s', 'theme2exsel' ), $theme2exsel_brand, $theme2exsel_brand ) ); ?></a></p>
			<?php endif; ?>
			<h1 class="ttl"><?php echo esc_html( $theme2exsel_title ); ?></h1>
			<?php if ( ! $theme2exsel_tok && current_user_can( 'edit_products' ) ) : ?>
			<p class="t2x-admin-note" role="note"><?php esc_html_e( 'Only you can see this note: the product title is not shown to shoppers because it fails the theme’s DMCC content gate (a promotion name, a price, rating, rank or urgency claim, or a number that binds to no unit). Shoppers see the SKU as the heading and the product is hidden from listings until the title is edited.', 'theme2exsel' ); ?></p>
			<?php endif; ?>
			<p class="codes">
				<?php if ( $theme2exsel_gtin ) : ?>
				<span><b><?php esc_html_e( 'EAN', 'theme2exsel' ); ?></b> <?php echo esc_html( $theme2exsel_gtin ); ?></span>
				<?php endif; ?>
				<?php if ( $theme2exsel_sku ) : ?>
				<span><b><?php esc_html_e( 'Part number', 'theme2exsel' ); ?></b> <?php echo esc_html( $theme2exsel_sku ); ?></span>
				<?php endif; ?>
			</p>
		</div>
		<?php $theme2exsel_price_line = theme2exsel_v2_price_line( $product ); ?>
		<?php if ( '' !== $theme2exsel_price_line ) : ?>
		<div class="v2mid__price"><?php echo $theme2exsel_price_line; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></div>
		<?php endif; ?>
		<?php echo theme2exsel_v2_variant_chips( $product ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?>
		<?php echo theme2exsel_v2_facts_table( $theme2exsel_facts ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?>
		<?php if ( $theme2exsel_bull ) : ?>
		<div class="about" id="about"><h2><?php esc_html_e( 'About this item', 'theme2exsel' ); ?></h2><ul>
			<?php foreach ( $theme2exsel_bull as $theme2exsel_b ) : ?>
			<li><?php echo esc_html( $theme2exsel_b ); ?></li>
			<?php endforeach; ?>
		</ul><?php if ( '' !== $theme2exsel_jump ) : ?><p class="about__more"><a href="#specs"><?php esc_html_e( 'See more product details', 'theme2exsel' ); ?></a></p><?php endif; ?></div>
		<?php endif; ?>
	</div>
	<div class="pdp__bb" id="col-buybox"><?php echo theme2exsel_pdp_buybox_html( $product ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder. ?></div>
	<div class="pdp__below" id="below">
		<?php
		// phpcs:disable WordPress.Security.EscapeOutput.OutputNotEscaped -- every part below is escaped in its builder.
		echo $theme2exsel_pick( 'accessories' ) . $theme2exsel_sim_row;
		if ( '' !== $theme2exsel_jump ) {
			echo '<nav class="jump" id="jump" aria-label="' . esc_attr__( 'On this page', 'theme2exsel' ) . '"><span class="jump__lbl">' . esc_html__( 'On this page', 'theme2exsel' ) . '</span>' . wp_kses( $theme2exsel_jump, array( 'a' => array( 'href' => true ) ) ) . '</nav>';
		}
		echo $theme2exsel_pick( 'specs' ) . $theme2exsel_lines['html'];
		echo $theme2exsel_pick( 'frommaker' ) . $theme2exsel_pick( 'description' ) . $theme2exsel_pick( 'videos' ) . $theme2exsel_brand_row;
		$theme2exsel_left = $theme2exsel_pick( 'trust' ) . $theme2exsel_trade;
		if ( '' !== $theme2exsel_left || isset( $theme2exsel_sections['faq'] ) ) {
			echo '<div class="v2two"><div class="v2two__l">' . $theme2exsel_left . '</div><div class="v2two__r">' . $theme2exsel_pick( 'faq' ) . '</div></div>';
		}
		// Anything not placed above (a section added later) still shows, at the end.
		$theme2exsel_placed = array_merge( array( 'accessories', 'specs', 'frommaker', 'description', 'videos', 'trust', 'faq' ), $theme2exsel_lines['used'] );
		foreach ( $theme2exsel_sections as $theme2exsel_k => $theme2exsel_html ) {
			if ( ! in_array( $theme2exsel_k, $theme2exsel_placed, true ) ) {
				echo $theme2exsel_html;
			}
		}
		// Structure v2: our own order pairs, hidden until at least five different customers ordered both products.
		echo theme2exsel_v2_card_row( theme2exsel_v2_ordered_with( $product, array_keys( $theme2exsel_sim ) ), 'ordered', __( 'Customers who ordered this also ordered', 'theme2exsel' ), __( 'From our own orders: shown once at least five different customers have ordered both products.', 'theme2exsel' ) );
		echo theme2exsel_v2_recent_html( $product ) . theme2exsel_v2_signin_strip();
		// phpcs:enable WordPress.Security.EscapeOutput.OutputNotEscaped
		theme2exsel_context_legal_links( array( 'product_info', 'delivery', 'returns', 'international', 'terms' ) );
		$theme2exsel_mod = get_the_modified_date( get_option( 'date_format' ) );
		?>
		<footer class="fresh" id="freshness">
			<b><?php esc_html_e( 'Data provenance.', 'theme2exsel' ); ?></b>
			<?php
			/* translators: %s: date */
			echo esc_html( sprintf( __( 'Product data from our catalogue, last updated %s.', 'theme2exsel' ), $theme2exsel_mod ) );
			echo ' ';
			/* translators: %s: date */
			echo esc_html( sprintf( __( 'Page generated %s.', 'theme2exsel' ), wp_date( get_option( 'date_format' ) ) ) );
			echo ' ';
			esc_html_e( 'No ratings and no reviews of any kind are shown on this page.', 'theme2exsel' );
			if ( ! theme2exsel_show_prices() ) {
				echo ' ';
				esc_html_e( 'Prices are shown to signed-in business customers.', 'theme2exsel' );
			}
			?>
		</footer>
		<?php echo function_exists( 'theme2exsel_m360_staff_panel' ) ? theme2exsel_m360_staff_panel( $product ) : ''; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder; staff only. ?>
	</div>
</div>
<?php
do_action( 'woocommerce_after_single_product' );
