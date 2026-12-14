<?php
/**
 * Plugin Name: Envision Connect Search Intent
 * Description: Trade search titles and descriptions for Envision Connect.
 */

defined( 'ABSPATH' ) || exit;

function envision_search_intent_metadata() {
	if ( 'envision-connect.com' !== wp_parse_url( home_url(), PHP_URL_HOST ) || is_search() || is_404() ) {
		return array();
	}

	$pages = array(
		'home'                   => array( 'Trade IT Hardware Supplier', 'Source business IT hardware, networking, storage and printers. Request trade pricing, availability and lead times for delivery to the UK or Netherlands.' ),
		'trade-enquiry'          => array( 'Request a Trade IT Hardware Quote', 'Request a business quote for IT hardware from Envision Connect. Get trade pricing, product availability and delivery lead times for your requirements.' ),
		'request-quote'          => array( 'Contact Trade Sales for a Custom Quote', 'Contact Envision Connect trade sales for custom IT hardware quotes and sourcing enquiries in the UK and Netherlands.' ),
		'how-trade-buying-works' => array( 'How to Buy Trade IT Hardware', 'Learn how resellers and businesses can request quotes, open a trade account and order IT hardware from Envision Connect.' ),
		'brands'                 => array( 'IT Hardware Brands for Trade Buyers', 'Browse IT hardware brands supplied by Envision Connect and request trade pricing and lead times for UK and Netherlands delivery.' ),
		'about-us'               => array( 'About Envision Connect BV', 'Meet Envision Connect BV, an IT hardware supplier for resellers and businesses buying for delivery to the UK and Netherlands.' ),
		'contact-us'             => array( 'Contact Envision Connect Trade Sales', 'Contact Envision Connect for help with IT hardware sourcing, trade orders and enquiries in the UK and Netherlands.' ),
		'faqs'                   => array( 'Trade IT Hardware Buying FAQs', 'Find answers about buying IT hardware from Envision Connect, including trade quotes, delivery, returns and ordering as a business.' ),
		'returns-policy'         => array( 'Trade Order Returns and RMA Policy', 'Read Envision Connect’s returns and RMA policy for trade hardware orders.' ),
	);

	if ( is_front_page() ) {
		return $pages['home'];
	}
	if ( is_page() ) {
		$slug = get_post_field( 'post_name', get_queried_object_id() );
		return 'home' === $slug ? array() : ( $pages[ $slug ] ?? array() );
	}

	if ( is_tax( array( 'product_cat', 'product_brand' ) ) ) {
		$term = get_queried_object();
		$categories = array(
			'networking'               => array( 'Business Networking Equipment for Trade', 'Source switches, wireless access points, routers and network modules. Request trade pricing and lead times for UK or Netherlands delivery.' ),
			'storage-2'                => array( 'Business Storage Hardware for Trade', 'Browse SSDs, hard drives and network storage for business use. Request trade pricing, availability and delivery lead times.' ),
			'memory-ram'               => array( 'Server, Desktop and Laptop RAM for Trade', 'Source server ECC memory, desktop RAM and laptop memory. Request trade pricing and confirm availability for the part you need.' ),
			'server-parts-accessories' => array( 'Server Replacement Parts and Accessories', 'Source server replacement parts by manufacturer part number. Request trade pricing, availability and lead times for your requirements.' ),
			'printers-consumables'      => array( 'Business Printers, Ink and Toner for Trade', 'Browse office printers, toner, ink and printer consumables. Request a trade quote with availability and delivery lead times.' ),
		);
		$name = wp_strip_all_tags( $term->name );
		if ( 'product_brand' === $term->taxonomy ) {
			return array( $name . ' Products for Trade', sprintf( 'Browse %s products from Envision Connect. Request a trade quote for pricing, availability and lead time.', $name ) );
		}
		return $categories[ $term->slug ] ?? array( $name . ' for Trade', sprintf( 'Browse %s from Envision Connect. Request trade pricing, availability and lead times.', $name ) );
	}

	return array();
}

add_filter( 'wpseo_title', static function ( $title ) {
	$metadata = envision_search_intent_metadata();
	if ( ! $metadata ) {
		return $title;
	}
	$page = (int) get_query_var( 'paged' );
	$suffix = $page > 1 ? ' | Page ' . $page : '';
	if ( 'About Envision Connect BV' === $metadata[0] || 'Contact Envision Connect Trade Sales' === $metadata[0] ) {
		return $metadata[0] . $suffix;
	}
	return $metadata[0] . $suffix . ' | Envision Connect';
} );

add_filter( 'wpseo_metadesc', static function ( $description ) {
	$metadata = envision_search_intent_metadata();
	if ( $metadata ) {
		return $metadata[1];
	}
	if ( '' === trim( (string) $description ) && 'envision-connect.com' === wp_parse_url( home_url(), PHP_URL_HOST ) && is_singular( 'product' ) ) {
		$name = wp_strip_all_tags( get_the_title( get_queried_object_id() ) );
		if ( '' !== $name ) {
			return sprintf( 'Request a trade quote for %s. Confirm pricing, availability and lead time with Envision Connect.', $name );
		}
	}
	return $description;
} );

add_filter( 'wpseo_robots_array', static function ( $robots ) {
	if ( 'envision-connect.com' === wp_parse_url( home_url(), PHP_URL_HOST ) && is_page( array( 'thank-you', 'track-your-order' ) ) ) {
		$robots['index'] = 'noindex';
	}
	return $robots;
} );
