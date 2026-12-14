<?php
/** E5 presentation only. Orders, consent, prices and sale gates stay in WooCommerce and the E5 plugin. */
defined( 'ABSPATH' ) || exit;

add_action( 'after_setup_theme', function () {
	// The goods catalogue script has no controls in the services shell.
	remove_action( 'wp_enqueue_scripts', 'theme2exsel_enqueue' );
	remove_action( 'wp_head', 'theme2exsel_critical_css', 1 );
	remove_action( 'wp_footer', 'theme2exsel_print_script_data', 5 );
	// Yoast and WooCommerce already own this site's schema. Avoid a duplicate goods graph.
	add_filter( 'theme2exsel_output_jsonld', '__return_false' );
}, 20 );

add_action( 'wp_enqueue_scripts', function () {
	wp_enqueue_style( 'theme2exsel-services', get_stylesheet_uri(), array(), (string) filemtime( __DIR__ . '/style.css' ) );
}, 20 );

/** Route commerce pages to this edition's content renderer, without the trade-only catalogue shell. */
add_filter( 'template_include', function ( $template ) {
	if ( is_front_page() ) { return __DIR__ . '/front-page.php'; }
	if ( is_page() ) {
		return __DIR__ . '/page.php';
	}
	if ( function_exists( 'is_shop' ) && ( is_shop() || is_product_taxonomy() ) ) {
		return __DIR__ . '/archive-product.php';
	}
	return $template;
}, 30 );

/** Service records are retained for orders; their redirected URLs should not appear in the public sitemap. */
add_filter( 'wpseo_exclude_from_sitemap_by_post_ids', function ( $excluded ) {
	$ids = get_posts( array( 'post_type' => 'product', 'post_status' => 'publish', 'meta_key' => '_ys_key', 'numberposts' => -1, 'fields' => 'ids' ) );
	return array_values( array_unique( array_merge( (array) $excluded, $ids ) ) );
} );

function ys_services_nav() {
	$links = array( '/#services' => 'Services & prices', '/#about' => 'About', '/#contact' => 'Contact' );
	foreach ( $links as $path => $label ) {
		echo '<a href="' . esc_url( home_url( $path ) ) . '">' . esc_html( $label ) . '</a>';
	}
	echo '<a class="ys-nav-cta" href="' . esc_url( home_url( '/#product-search' ) ) . '">Find a report ↗</a>';
}


/** Same-page mobile links close their menu; legacy deep links reveal nested offer details. */
add_action( 'wp_enqueue_scripts', function () {
    wp_enqueue_script( 'yousell-onepage', get_stylesheet_directory_uri() . '/onepage.js', array(), (string) filemtime( __DIR__ . '/onepage.js' ), array( 'in_footer' => true, 'strategy' => 'defer' ) );
}, 30 );

/** Approved design at first paint, including commerce pages; no remote font dependency. */
add_action( 'wp_head', function () {
    $css = file_get_contents( __DIR__ . '/style.css' );
    $css = str_replace( "url('assets/", "url('" . esc_url( get_stylesheet_directory_uri() ) . "/assets/", $css );
    echo '<style id="yousell-approved">' . $css . file_get_contents( __DIR__ . '/live.css' ) . '</style>';
}, 101 );

add_action( 'wp_enqueue_scripts', function () {
    wp_enqueue_script( 'yousell-design', get_stylesheet_directory_uri() . '/design.js', array('yousell-onepage'), (string) filemtime(__DIR__.'/design.js'), array('in_footer'=>true,'strategy'=>'defer') );
}, 31 );

function ys_design_price( $key ) {
    $product = ys_search_product( $key );
    echo $product ? wp_kses_post( wc_price( (float)$product->get_regular_price() ) ) : 'Unavailable';
}

function ys_design_availability( $key ) {
    $product = ys_search_product( $key );
    $open = $product && $product->is_purchasable() && !ys_e5_gated($product);
    echo '<span class="availability '.($open ? 'is-available' : 'is-soon').'">'.esc_html($open ? (in_array($key,array('profit-passports','research-brief'),true) ? 'Available · Amazon UK' : 'Available · check scope') : 'Opening soon').'</span>';
}

/** Presentation adapter only: retain every real shortcode field, name and endpoint. */
function ys_design_search() {
    $markup=do_shortcode('[yousell_product_search]');
    $catalog=array();
    foreach(ys_search_catalog() as $key=>$info){
        $p=ys_search_product($key);
        $open=$p && $p->is_purchasable() && !ys_e5_gated($p);
        $catalog[$key]=array('scope'=>$info[2],'price'=>$p ? html_entity_decode(wp_strip_all_tags(wc_price((float)$p->get_regular_price())),ENT_QUOTES,'UTF-8') : 'Unavailable','availability'=>$open?'Available · check scope':'Opening soon');
    }
    $context='<p class="ys-live-context" aria-live="polite" data-catalog="'.esc_attr(wp_json_encode($catalog)).'"></p>';
    // Put the search before service choices in DOM and visual/keyboard order.
    $markup=preg_replace('~(<fieldset class="ys-search-tools">.*?</fieldset>)(\s*<div class="ys-search-pill">.*?</div>)~s','$2$1'.$context,$markup,1);
    return str_replace('Explore <span aria-hidden="true">↗</span>','See scope &amp; price <span aria-hidden="true">→</span>',$markup);
}

function ys_design_forms() {
    foreach(array('passport'=>'Free Amazon UK product check','warehouse'=>'Fulfilment warehouse enquiry') as $key=>$label) {
        $ids=get_posts(array('post_type'=>'wpcf7_contact_form','meta_key'=>'_ys_form','meta_value'=>$key,'numberposts'=>1,'fields'=>'ids'));
        if(!$ids) { continue; }
        echo '<details class="legacy-form wrap" id="'.esc_attr($key==='passport'?'free-check':'warehouse').'"><summary>'.esc_html($label).'</summary>';
        echo do_shortcode('[contact-form-7 id="'.(int)$ids[0].'"]');
        echo '</details>';
    }
}
