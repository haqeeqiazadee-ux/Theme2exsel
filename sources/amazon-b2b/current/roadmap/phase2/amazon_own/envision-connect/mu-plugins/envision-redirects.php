<?php
/**
 * Plugin Name: Envision redirects
 * Description: 301 redirects for envision-connect.com URLs that no longer hold what they used to.
 *
 *  - The 11 Nov 2026 re-categorisation emptied 88 department pages and merged 18 brands. Their URLs still answered 200 with
 *    an empty listing (soft 404s). Each now goes to the department or brand that received most of its products, or,
 *    where that page is not the equivalent (17 cases, reviewed by name; Uncategorized is left alone), to the page that is. The map
 *    was generated from the before/after catalogue exports (C:/q/icqa/catfix) by S:/q/envision-seo/build_301_map.py.
 *  - /shipping/ and /delivery-information/ go to /delivery/, but only while a published /delivery/ page exists, so they
 *    never send anyone to a 404.
 *  - A source is skipped while its own term, or any of its sub-departments, holds published products again (a refilled
 *    department is never hidden). Parent departments that still list products through their sub-departments are not in the map.
 *  Product URLs (/product/<slug>/) did not change; renamed products keep WordPress core's _wp_old_slug redirect.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

/** Old path => new path (lower case, trailing slash). */
function envision_redirects_map() {
	return array(
		'/brand/advanced-micro-devices/' => '/brand/amd/',
		'/brand/apple-computer/' => '/brand/apple/',
		'/brand/asustek/' => '/brand/asus/',
		'/brand/bequiet_/' => '/brand/be-quiet/',
		'/brand/datalogi/' => '/brand/datalogic/',
		'/brand/delonghi/' => '/brand/delonghi-3/',
		'/brand/diverse-hersteller/' => '/brands/',
		'/brand/hewlett-packard/' => '/brand/hp/',
		'/brand/kioxia-holdings-corporation/' => '/brand/kioxia/',
		'/brand/neomount/' => '/brand/neomounts/',
		'/brand/plantronics-poly/' => '/brand/poly/',
		'/brand/pny-technologies/' => '/brand/pny/',
		'/brand/raid/' => '/brand/broadcom/',
		'/brand/razer___/' => '/brand/razer/',
		'/brand/sas/' => '/brand/supermicro/',
		'/brand/tape/' => '/brand/hpe/',
		'/brand/ubiquiti-networks/' => '/brand/ubiquiti/',
		'/brand/wd/' => '/brand/western-digital/',
		'/product-category/acces-points/' => '/product-category/networking/wireless-access-points/',
		'/product-category/accesories/' => '/product-category/accessories/',
		'/product-category/adapters/' => '/product-category/peripherals/cables-adapters/',
		'/product-category/all-in-one-printers/' => '/product-category/printers-consumables/inkjet-printers-printers-consumables/',
		'/product-category/audio-video/' => '/product-category/peripherals/headsets-audio/',
		'/product-category/bags-backpacks/' => '/product-category/peripherals/bags-cases/',
		'/product-category/barcode-scanners/' => '/product-category/point-of-sale-barcode/barcode-scanners-point-of-sale-barcode/',
		'/product-category/bridges-routers/' => '/product-category/networking/routers-networking/',
		'/product-category/cables/' => '/product-category/peripherals/cables-adapters/',
		'/product-category/cameras/' => '/product-category/networking/ip-cameras/',
		'/product-category/cases-housings/' => '/product-category/components/pc-cases/',
		'/product-category/cd-dvd/' => '/product-category/components/optical-drives/',
		'/product-category/chargers-power-supplies/' => '/product-category/peripherals/chargers-power-banks/',
		'/product-category/components/storage/internal-hard-drives-hdd-storage/' => '/product-category/storage-2/internal-hard-drives-hdd/',
		'/product-category/components/storage/internal-ssds-storage/' => '/product-category/storage-2/internal-ssds-storage-2/',
		'/product-category/components/storage/memory-cards-flash-storage/' => '/product-category/storage-2/memory-cards-flash/',
		'/product-category/components/storage/nvme-ssds-storage/' => '/product-category/storage-2/nvme-ssds/',
		'/product-category/components/storage/tape-backup-media-storage/' => '/product-category/storage-2/tape-backup-media/',
		'/product-category/components/storage/usb-flash-drives/' => '/product-category/storage-2/usb-flash-drives-storage-2/',
		'/product-category/computer-accessories/' => '/product-category/accessories/',
		'/product-category/condenser/' => '/product-category/peripherals/headsets-audio/',
		'/product-category/consumer-other/streaming-media/' => '/product-category/smart-home-iot/',
		'/product-category/cooling-components/' => '/product-category/components/cooling-fans/',
		'/product-category/cpus/' => '/product-category/components/processors-cpu/',
		'/product-category/display-ports/' => '/product-category/peripherals/cables-adapters/',
		'/product-category/docking-stations/' => '/product-category/peripherals/docking-stations-peripherals/',
		'/product-category/drum-kits/' => '/product-category/printers-consumables/drum-units/',
		'/product-category/ethernet-patch-panels/' => '/product-category/networking/racks-cabinets-networking/',
		'/product-category/extenal-ssds/' => '/product-category/storage-2/external-ssds-storage/',
		'/product-category/external-hard-drives/' => '/product-category/storage-2/external-hard-drives-storage/',
		'/product-category/external-storage-devices/' => '/product-category/storage-2/external-hard-drives-storage/',
		'/product-category/gaming-consoles/' => '/product-category/consumer-other/games-consoles/',
		'/product-category/gaming/' => '/product-category/consumer-other/games-consoles/',
		'/product-category/graphics-cards/' => '/product-category/components/graphics-cards-gpu/',
		'/product-category/headphones/' => '/product-category/peripherals/headsets-audio/',
		'/product-category/headsets/' => '/product-category/peripherals/headsets-audio/',
		'/product-category/ink-tank-printers/' => '/product-category/printers-consumables/inkjet-printers-printers-consumables/',
		'/product-category/inkjet-ink-cartridges/' => '/product-category/printers-consumables/ink-cartridges/',
		'/product-category/internal-hard-drives/' => '/product-category/storage-2/internal-hard-drives-hdd/',
		'/product-category/internal-ssds/' => '/product-category/storage-2/internal-ssds-storage-2/',
		'/product-category/keyboards/' => '/product-category/peripherals/keyboards-peripherals/',
		'/product-category/label-printers/' => '/product-category/printers-consumables/label-receipt-printers/',
		'/product-category/laser-printers/' => '/product-category/printers-consumables/laser-printers-printers-consumables/',
		'/product-category/lto-tapes/' => '/product-category/storage-2/tape-backup-media/',
		'/product-category/maintenance-kits/' => '/product-category/printers-consumables/maintenance-fuser-kits/',
		'/product-category/memory-cards/' => '/product-category/storage-2/memory-cards-flash/',
		'/product-category/mice/' => '/product-category/peripherals/mice-peripherals/',
		'/product-category/mobile-broadband-devices/' => '/product-category/networking/routers-networking/',
		'/product-category/motherboards/' => '/product-category/components/motherboards-components/',
		'/product-category/mouse-pads/' => '/product-category/peripherals/mouse-pads-wrist-rests/',
		'/product-category/network-hubs/' => '/product-category/networking/switches/',
		'/product-category/network-switches/' => '/product-category/networking/switches/',
		'/product-category/network-transceivers/' => '/product-category/networking/transceivers-modules/',
		'/product-category/networking-switches/' => '/product-category/networking/switches/',
		'/product-category/numeric-keypads/' => '/product-category/peripherals/keyboards-peripherals/',
		'/product-category/papers/' => '/product-category/printers-consumables/paper-photo-media/',
		'/product-category/pcs/' => '/product-category/computers/',
		'/product-category/phones-mobiles/' => '/product-category/networking/voip-ip-phones/',
		'/product-category/phones/' => '/product-category/networking/voip-ip-phones/',
		'/product-category/photo-video/' => '/product-category/printers-consumables/paper-photo-media/',
		'/product-category/printer-accesories/' => '/product-category/printers-consumables/printer-accessories/',
		'/product-category/printer-inks/' => '/product-category/printers-consumables/ink-cartridges/',
		'/product-category/printer-labels/' => '/product-category/printers-consumables/labels-tapes/',
		'/product-category/printheads/' => '/product-category/printers-consumables/ink-cartridges/',
		'/product-category/privacy-filters/' => '/product-category/peripherals/privacy-filters-peripherals/',
		'/product-category/projectors/' => '/product-category/monitors-displays/projectors-monitors-displays/',
		'/product-category/rackmount-cabinets/' => '/product-category/networking/racks-cabinets-networking/',
		'/product-category/racks-mounts/' => '/product-category/networking/racks-cabinets-networking/',
		'/product-category/repeaters/' => '/product-category/networking/mesh-wifi-extenders-powerline/',
		'/product-category/roller-cases/' => '/product-category/peripherals/bags-cases/',
		'/product-category/routers/' => '/product-category/networking/routers-networking/',
		'/product-category/scanners/' => '/product-category/printers-consumables/scanners-printers-consumables/',
		'/product-category/screens-displays/' => '/product-category/monitors-displays/monitors-monitors-displays/',
		'/product-category/scsi-port-cards/' => '/product-category/components/expansion-cards/',
		'/product-category/security-locks/' => '/product-category/peripherals/card-readers-security/',
		'/product-category/sleeves/' => '/product-category/peripherals/bags-cases/',
		'/product-category/speakers/' => '/product-category/peripherals/headsets-audio/',
		'/product-category/tablets/' => '/product-category/computers/tablets-computers/',
		'/product-category/thermal-pastes/' => '/product-category/components/cooling-fans/',
		'/product-category/toner-cartridges/' => '/product-category/printers-consumables/toner-cartridges-printers-consumables/',
		'/product-category/trackballs/' => '/product-category/peripherals/mice-peripherals/',
		'/product-category/transfer-uds/' => '/product-category/printers-consumables/maintenance-fuser-kits/',
		'/product-category/uninterruptible-psds/' => '/product-category/power-ups/ups-power-protection/',
		'/product-category/usb-devices/' => '/product-category/storage-2/usb-flash-drives-storage-2/',
		'/product-category/webcams/' => '/product-category/peripherals/webcams-peripherals/',
		'/product-category/whole-hmwds/' => '/product-category/networking/mesh-wifi-extenders-powerline/',
		'/product-category/wireles-access-points/' => '/product-category/networking/wireless-access-points/',
		'/product-category/wrist-rests/' => '/product-category/peripherals/mouse-pads-wrist-rests/',
		'/delivery-information/' => '/delivery/',
		'/shipping/' => '/delivery/',
	);
}

/** True when the source's own term has published products again, so it must not be redirected. */
function envision_redirects_refilled( $path ) {
	if ( preg_match( '#^/product-category/(?:[^/]+/)*([^/]+)/$#', $path, $m ) ) {
		$term = get_term_by( 'slug', $m[1], 'product_cat' );
	} elseif ( preg_match( '#^/brand/([^/]+)/$#', $path, $m ) ) {
		$term = get_term_by( 'slug', $m[1], 'product_brand' );
	} else {
		return false;
	}
	if ( ! $term instanceof WP_Term ) {
		return false;
	}
	// term->count is direct products only; WooCommerce keeps the total including sub-departments in term meta.
	return max( (int) $term->count, (int) get_term_meta( $term->term_id, 'product_count_' . $term->taxonomy, true ) ) > 0;
}

/** True when a page target (anything outside departments and brands) is a published page. */
function envision_redirects_target_live( $target ) {
	if ( 0 === strpos( $target, '/product-category/' ) || 0 === strpos( $target, '/brand/' ) ) {
		return true;
	}
	$page = get_page_by_path( trim( $target, '/' ) );
	return ( $page instanceof WP_Post ) && 'publish' === $page->post_status;
}

add_action( 'template_redirect', 'envision_redirects_run', 1 );
/** Send a mapped old URL to its new home with a 301. Query strings are dropped: the old listings' filters no longer apply. */
function envision_redirects_run() {
	$uri  = isset( $_SERVER['REQUEST_URI'] ) ? (string) wp_unslash( $_SERVER['REQUEST_URI'] ) : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- compared against a fixed map only.
	$path = wp_parse_url( $uri, PHP_URL_PATH );
	if ( ! is_string( $path ) || '' === $path ) {
		return;
	}
	$path = preg_replace( '#/page/\d+/?$#', '/', strtolower( trailingslashit( $path ) ) );
	$map  = envision_redirects_map();
	if ( ! isset( $map[ $path ] ) || envision_redirects_refilled( $path ) || ! envision_redirects_target_live( $map[ $path ] ) ) {
		return;
	}
	wp_safe_redirect( home_url( $map[ $path ] ), 301, 'Envision redirects' );
	exit;
}
