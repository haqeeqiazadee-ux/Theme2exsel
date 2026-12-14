<?php
/**
 * Plugin Name: Envision NL storefront
 * Description: The Dutch (/nl/) storefront looks and works like the English one. Founder defect report 2026-12-09:
 * the Dutch home had no products, the header and footer had no departments, and the translated information pages
 * had no page layout. Causes: (1) Polylang filters every product query to the page language and no product is
 * translated; (2) the theme serves a placeholder "locale home", header strip and footer to every non-English
 * language; (3) the page layouts (Code Snippets #57 "page landmarks") are keyed on the English page ids; (4) the
 * about and contact pages are English-only templates. For /nl/ requests only this file shares the catalogue,
 * serves the English home template, rebuilds the header strip and footer as the English ones, gives the Dutch twins
 * of the legal, quote and tracking pages the same layout, and serves Dutch about and contact templates.
 * Nothing changes on English URLs. Rollback: delete this file (and envision-templates/page-nl.php).
 *
 * PREVIEW GATE: while ENVISION_NLSF_PREVIEW_TOKEN is not empty the code runs only for requests that carry
 * ?nlprev=<token> (or the cookie it sets); everyone else sees the pages as before.
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_NLSF_PREVIEW_TOKEN = '';
const ENVISION_NLSF_SHELL_IDS     = array( 69636, 47791, 17024, 17026, 2181 );   // English page ids Code Snippets #57 gives a shell
const ENVISION_NLSF_LEGAL_CSS = <<<'CSS'
.env-legal{max-width:1180px;padding-bottom:var(--s-7)}
.env-legal__head{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--r-s);padding:clamp(24px,4vw,44px);margin:0 0 var(--s-5)}
.env-legal__eyebrow{font-size:.82rem;font-weight:800;letter-spacing:.11em;text-transform:uppercase;color:var(--link);margin:0 0 var(--s-2)}
.env-legal__head h1{font:800 clamp(1.75rem,1.2rem + 1.9vw,2.75rem)/1.12 var(--display);letter-spacing:-.025em;color:var(--ink);margin:0}
.env-legal__meta{margin-top:var(--s-4);color:var(--ink-2);font-size:var(--fs-1);line-height:1.6}
.env-legal__meta p{margin:var(--s-2) 0 0}
.env-legal__meta a{color:var(--link)}
.env-legal__meta a[href^="tel:"]{white-space:nowrap}
.env-legal__layout{display:block}
.env-legal--toc .env-legal__layout{display:grid;grid-template-columns:270px minmax(0,1fr);gap:var(--s-5);align-items:start}
.env-legal__toc{position:sticky;top:120px;max-height:calc(100vh - 136px);overflow:auto;border:1px solid var(--line);border-radius:var(--r-s);padding:var(--s-4);background:var(--surface);font-size:var(--fs-1);line-height:1.35}
.env-legal__toc p{font-weight:800;color:var(--ink);margin:0 0 var(--s-2)}
.env-legal__toc ol{list-style:none;margin:0;padding:0}
.env-legal__toc li{margin:0}
.env-legal__toc a{display:block;padding:6px 8px;margin:0 -8px;border-radius:6px;color:var(--ink-2);text-decoration:none}
.env-legal__toc a:hover{background:var(--surface-2);color:var(--link)}
.env-legal__body{min-width:0;border:1px solid var(--line);border-radius:var(--r-s);background:var(--surface);padding:clamp(20px,3.5vw,44px)}
.env-legal__body h2{font-size:1.35rem;margin-top:var(--s-6);padding-top:var(--s-5);border-top:1px solid var(--div);scroll-margin-top:124px}
.admin-bar .env-legal__toc{top:152px;max-height:calc(100vh - 168px)}
.admin-bar .env-legal__body h2{scroll-margin-top:156px}
.env-legal__body h2:first-child{margin-top:0;padding-top:0;border-top:0}
.env-legal__body ul,.env-legal__body ol{padding-left:1.4em}
.env-legal__body hr{display:none}
@media(max-width:900px){.env-legal--toc .env-legal__layout{display:block}.env-legal__toc{display:none}}
.page-id-69636 #main{max-width:1180px}
.page-id-2181 #main{max-width:640px;padding-bottom:var(--s-7)}
.page-id-2181 .woocommerce-form-track-order{margin-top:var(--s-4);padding:clamp(20px,3vw,32px);border:1px solid var(--line);border-radius:var(--r-s);background:var(--surface)}
.page-id-2181 .woocommerce-form-track-order p{margin:0 0 var(--s-4);float:none;width:auto}
.page-id-2181 .woocommerce-form-track-order label{display:block;font-weight:700;margin-bottom:6px}
.page-id-2181 .woocommerce-form-track-order input.input-text{display:block;width:100%;min-height:44px;padding:10px 12px;border:1px solid var(--line-strong);border-radius:6px;background:var(--surface);color:var(--ink)}
.page-id-2181 .woocommerce-form-track-order button{min-height:44px;padding:10px 24px;border:0;border-radius:999px;background:#f8ba3c;color:#101827;font-weight:700;cursor:pointer}
.page-id-2181 .woocommerce-form-track-order button:hover{background:#e4a71d}
CSS;
const ENVISION_NLSF_PAGE_IDS      = array( 17030, 307, 3134, 3135, 60733, 60856, 3854, 17024, 69636, 17026, 47791, 83037, 2181 );

/** True for a /nl/ front-end request (and, while previewing, only for the holder of the token). */
function envision_nlsf_on(): bool {
	static $on = null;
	if ( null !== $on ) {
		return $on;
	}
	$on = false;
	if ( is_admin() || wp_doing_cron() || wp_doing_ajax() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) || ( defined( 'WP_CLI' ) && WP_CLI ) ) {
		return $on;
	}
	$uri  = isset( $_SERVER['REQUEST_URI'] ) && is_string( $_SERVER['REQUEST_URI'] ) ? $_SERVER['REQUEST_URI'] : '';
	$path = (string) wp_parse_url( $uri, PHP_URL_PATH );
	if ( ! preg_match( '#^/nl(/|$)#', $path ) ) {
		return $on;
	}
	if ( '' !== ENVISION_NLSF_PREVIEW_TOKEN ) {
		$given = isset( $_GET['nlprev'] ) && is_string( $_GET['nlprev'] ) ? $_GET['nlprev'] : ( isset( $_COOKIE['envnlsfprev'] ) && is_string( $_COOKIE['envnlsfprev'] ) ? $_COOKIE['envnlsfprev'] : '' );
		if ( ! hash_equals( ENVISION_NLSF_PREVIEW_TOKEN, $given ) ) {
			return $on;
		}
		if ( ! defined( 'DONOTCACHEPAGE' ) ) {
			define( 'DONOTCACHEPAGE', true );   // a preview is never stored in the page cache
		}
		if ( ! headers_sent() ) {
			header( 'X-LiteSpeed-Cache-Control: no-cache' );
		}
		if ( isset( $_GET['nlprev'] ) && ! headers_sent() ) {
			setcookie( 'envnlsfprev', ENVISION_NLSF_PREVIEW_TOKEN, 0, '/', '', true, true );
		}
	}
	$on = true;
	return $on;
}

/* ---------------------------------------------------------------------------------------------------------------
 * 1. The catalogue is shared: products and their taxonomies are not tied to one language on /nl/.
 * ------------------------------------------------------------------------------------------------------------- */
add_filter( 'pll_get_post_types', static function ( $types, $is_settings ) {
	if ( $is_settings || ! envision_nlsf_on() ) {
		return $types;
	}
	return array_diff( $types, array( 'product', 'product_variation' ) );   // by value: Polylang's list may be keyed by name or by position
}, 99, 2 );

add_filter( 'pll_get_taxonomies', static function ( $taxonomies, $is_settings ) {
	if ( $is_settings || ! envision_nlsf_on() ) {
		return $taxonomies;
	}
	return array_filter( $taxonomies, static function ( $name ) {
		return ! ( 'product_cat' === $name || 'product_tag' === $name || 'product_brand' === $name || 0 === strpos( (string) $name, 'pa_' ) );
	} );
}, 99, 2 );

/** Dutch names for the departments (slug => name). Departments not listed keep their English name. */
function envision_nlsf_term_names(): array {
	return array(
		'printers-consumables' => 'Printers & verbruiksartikelen',
		'storage-2' => 'Opslag',
		'peripherals' => 'Randapparatuur',
		'toner-cartridges-printers-consumables' => 'Tonercartridges',
		'components' => 'Componenten',
		'internal-hard-drives-hdd' => 'Interne harde schijven (HDD)',
		'networking' => 'Netwerk',
		'ink-cartridges' => 'Inktcartridges',
		'memory-ram' => 'Geheugen (RAM)',
		'servers-components' => 'Servers & componenten',
		'server-ecc-memory' => 'Server- & ECC-geheugen',
		'power-supplies-psu' => 'Voedingen (PSU)',
		'cables-adapters' => 'Kabels & adapters',
		'headsets-audio' => 'Headsets & audio',
		'cooling-fans' => 'Koeling & ventilatoren',
		'raid-controllers' => 'RAID & controllers',
		'desktop-laptop-memory' => 'Desktop- & laptopgeheugen',
		'network-cards-adapters' => 'Netwerkkaarten & adapters',
		'monitors-displays' => 'Monitoren & beeldschermen',
		'monitors-monitors-displays' => 'Monitoren',
		'mice-peripherals' => 'Muizen',
		'switches' => 'Switches',
		'internal-ssds-storage-2' => 'Interne SSD\'s',
		'power-ups' => 'Voeding & UPS',
		'server-parts-accessories' => 'Serveronderdelen & accessoires',
		'memory-cards-flash' => 'Geheugenkaarten & flash',
		'usb-flash-drives-storage-2' => 'USB-sticks',
		'computers' => 'Computers',
		'ups-power-protection' => 'UPS & stroombeveiliging',
		'processors-cpu' => 'Processors (CPU)',
		'consumer-other' => 'Consument & overig',
		'external-hard-drives-storage' => 'Externe harde schijven',
		'drum-units' => 'Drumunits',
		'motherboards-components' => 'Moederborden',
		'chargers-power-banks' => 'Opladers & powerbanks',
		'labels-tapes' => 'Labels & tapes',
		'wireless-access-points' => 'Draadloze toegangspunten',
		'nvme-ssds' => 'NVMe-SSD\'s',
		'docking-stations-peripherals' => 'Dockingstations & hubs',
		'graphics-cards-gpu' => 'Videokaarten (GPU)',
		'transceivers-modules' => 'Transceivers & modules',
		'keyboards-peripherals' => 'Toetsenborden',
		'inkjet-printers-printers-consumables' => 'Inkjetprinters',
		'batteries-power-ups' => 'Batterijen',
		'keyboard-mouse-sets' => 'Toetsenbord- & muissets',
		'mesh-wifi-extenders-powerline' => 'Mesh-wifi, repeaters & powerline',
		'bags-cases' => 'Tassen & hoezen',
		'routers-networking' => 'Routers',
		'other-it-hardware' => 'Overige IT-hardware',
		'webcams-peripherals' => 'Webcams',
		'external-ssds-storage' => 'Externe SSD\'s',
		'maintenance-fuser-kits' => 'Onderhouds- & fuserkits',
		'monitor-mounts-stands' => 'Monitorsteunen & -standaarden',
		'laser-printers-printers-consumables' => 'Laserprinters',
		'rack-tower-servers' => 'Rack- & towerservers',
		'wearables' => 'Wearables',
		'nas-network-storage' => 'NAS & netwerkopslag',
		'games-consoles' => 'Games & consoles',
		'laptop-tablet-accessories' => 'Laptop- & tabletaccessoires',
		'expansion-cards' => 'Uitbreidingskaarten',
		'printer-accessories' => 'Printeraccessoires',
		'tablets-computers' => 'Tablets',
		'barcode-scanners-point-of-sale-barcode' => 'Barcodescanners',
		'laptops-computers' => 'Laptops',
		'point-of-sale-barcode' => 'Kassa- & barcodehardware',
		'racks-cabinets-networking' => 'Racks & kasten',
		'ip-cameras' => 'IP-camera\'s',
		'pc-cases' => 'Pc-behuizingen',
		'card-readers-security' => 'Kaartlezers & beveiliging',
		'desktops-computers' => 'Desktops',
		'label-receipt-printers' => 'Label- & bonprinters',
		'scanners-printers-consumables' => 'Scanners',
		'streaming-media' => 'Streaming & media',
		'tape-backup-media' => 'Tape- & back-upmedia',
		'printers' => 'Printers',
		'projectors-monitors-displays' => 'Projectors',
		'mobile-phones' => 'Mobiele telefoons',
		'mouse-pads-wrist-rests' => 'Muismatten & polssteunen',
		'voip-ip-phones' => 'Telefoons & VoIP',
		'firewalls-security' => 'Firewalls & beveiliging',
		'mini-pcs' => 'Mini-pc\'s',
		'network-controllers-gateways' => 'Netwerkcontrollers & gateways',
		'optical-drives' => 'Optische stations',
		'paper-photo-media' => 'Papier & fotomedia',
		'appliances-consumer-other' => 'Apparaten',
		'privacy-filters-peripherals' => 'Privacyfilters',
		'graphics-tablets' => 'Tekentablets',
		'workstations' => 'Workstations',
		'health-beauty' => 'Gezondheid & verzorging',
		'smart-home-iot' => 'Slimme woning & IoT',
	);
}

add_filter( 'get_term', static function ( $term, $taxonomy ) {
	if ( 'product_cat' !== $taxonomy || ! $term instanceof WP_Term || ! envision_nlsf_on() ) {
		return $term;
	}
	$names = envision_nlsf_term_names();
	if ( ! isset( $names[ $term->slug ] ) ) {
		return $term;
	}
	$copy       = clone $term;
	$copy->name = $names[ $term->slug ];
	return $copy;
}, 10, 2 );

/* ---------------------------------------------------------------------------------------------------------------
 * 2. The home is the English home (real products, departments, brands), not the theme's placeholder locale home.
 * ------------------------------------------------------------------------------------------------------------- */
add_filter( 'template_include', static function ( $template ) {
	if ( ! envision_nlsf_on() || ! is_front_page() || ! function_exists( 'envision_home_priced_theme_ready' ) || ! envision_home_priced_theme_ready() ) {
		return $template;
	}
	if ( count( envision_home_card_pool( envision_home_priced_pool() ) ) < ENVISION_HOME_POOL_MIN ) {
		return $template;
	}
	$path = WPMU_PLUGIN_DIR . '/envision-templates/front-page.php';
	return is_readable( $path ) ? $path : $template;
}, 100 );

/* ---------------------------------------------------------------------------------------------------------------
 * 3. Header strip and footer: the theme builds a reduced one for every non-English language. Build the English
 *    one (the theme asks Polylang for the current language) while keeping the Dutch routes, text and language box.
 * ------------------------------------------------------------------------------------------------------------- */

/** Run $fn with Polylang's current language switched to English; always restored. */
function envision_nlsf_as_english( callable $fn ) {
	$pll = function_exists( 'PLL' ) ? PLL() : null;
	if ( ! $pll || empty( $pll->curlang ) || empty( $pll->model ) ) {
		return $fn();
	}
	$english = $pll->model->get_language( 'en' );
	if ( ! $english ) {
		return $fn();
	}
	$saved        = $pll->curlang;
	$pll->curlang = $english;
	try {
		return $fn();
	} finally {
		$pll->curlang = $saved;
	}
}

/** preg_replace_callback that keeps the subject when PCRE fails (backtrack or JIT limit on a very large page) instead of returning null. */
function envision_nlsf_pcre_cb( string $pattern, callable $callback, string $subject, int $limit = -1 ): string {
	$result = preg_replace_callback( $pattern, $callback, $subject, $limit );
	return null === $result ? $subject : $result;
}

/** preg_replace with the same fallback. */
function envision_nlsf_pcre( string $pattern, string $replacement, string $subject ): string {
	$result = preg_replace( $pattern, $replacement, $subject );
	return null === $result ? $subject : $result;
}

/** English page url => Dutch twin url, for the pages that have a twin. */
function envision_nlsf_page_url_map(): array {
	static $map = null;
	if ( null !== $map ) {
		return $map;
	}
	$map = array();
	if ( ! function_exists( 'pll_get_post' ) ) {
		return $map;
	}
	foreach ( ENVISION_NLSF_PAGE_IDS as $en_id ) {
		$nl_id = (int) pll_get_post( $en_id, 'nl' );
		if ( $nl_id && 'publish' === get_post_status( $nl_id ) && 'publish' === get_post_status( $en_id ) ) {
			$map[ trailingslashit( (string) get_permalink( $en_id ) ) ] = (string) get_permalink( $nl_id );
		}
	}
	$home_nl = function_exists( 'pll_home_url' ) ? (string) pll_home_url( 'nl' ) : '';
	if ( '' !== $home_nl ) {
		$map[ trailingslashit( home_url( '/' ) ) ] = $home_nl;
	}
	return $map;
}

/** Point links to English pages at their Dutch twin. Language-switch links (lang / hreflang) are left alone. */
function envision_nlsf_rewrite_links( string $html ): string {
	$map = envision_nlsf_page_url_map();
	if ( ! $map ) {
		return $html;
	}
	$home = trailingslashit( home_url( '/' ) );
	return envision_nlsf_pcre_cb( '#<a\b[^>]*>#i', static function ( $m ) use ( $map, $home ) {
		$tag = $m[0];
		if ( preg_match( '#\s(?:hreflang|lang)\s*=#i', $tag ) || ! preg_match( '#\shref="([^"]*)"#i', $tag, $h ) ) {
			return $tag;
		}
		$url   = html_entity_decode( $h[1], ENT_QUOTES );
		$abs   = 0 === strpos( $url, '/' ) && 0 !== strpos( $url, '//' ) ? untrailingslashit( $home ) . $url : $url;
		$parts = explode( '#', $abs, 2 );
		$key   = trailingslashit( $parts[0] );
		if ( ! isset( $map[ $key ] ) ) {
			return $tag;
		}
		$target = $map[ $key ] . ( isset( $parts[1] ) ? '#' . $parts[1] : '' );
		return str_replace( $h[0], ' href="' . esc_url( $target ) . '"', $tag );
	}, $html );
}

/**
 * The English strip and footer are built once the page is complete (wp_footer, before the response is sent), so the
 * result does not depend on which template printed the page (some print their own header and footer markup).
 */
add_action( 'wp_footer', static function () {
	if ( ! envision_nlsf_on() || isset( $GLOBALS['envision_nlsf_footer'] ) ) {
		return;
	}
	if ( function_exists( 'theme2exsel_department_strip_html' ) ) {
		$GLOBALS['envision_nlsf_nav'] = (string) envision_nlsf_as_english( 'theme2exsel_department_strip_html' );
	}
	if ( function_exists( 'theme2exsel_footer' ) ) {
		ob_start();
		envision_nlsf_as_english( 'theme2exsel_footer' );
		$GLOBALS['envision_nlsf_footer'] = (string) ob_get_clean();
	}
}, 0 );

/* ---------------------------------------------------------------------------------------------------------------
 * 4. The Dutch twins of the legal, quote and tracking pages get the page shell Code Snippets #57 gives the English ones.
 *    This is that snippet's layout, with Dutch labels, applied to the twin of each page it lists.
 * ------------------------------------------------------------------------------------------------------------- */

/** The English page id a Dutch page is the twin of (0 when none). */
function envision_nlsf_source_id( int $nl_id ): int {
	return function_exists( 'pll_get_post' ) ? (int) pll_get_post( $nl_id, 'en' ) : 0;
}

add_filter( 'body_class', static function ( $classes ) {
	if ( envision_nlsf_on() && is_page() ) {
		$source = envision_nlsf_source_id( (int) get_queried_object_id() );
		if ( in_array( $source, ENVISION_NLSF_SHELL_IDS, true ) ) {
			$classes[] = 'page-id-' . $source;   // the snippet's per-page rules are keyed on the English id
		}
	}
	return $classes;
} );

add_action( 'wp_head', static function () {
	if ( ! envision_nlsf_on() || ! is_page() || ! in_array( envision_nlsf_source_id( (int) get_queried_object_id() ), ENVISION_NLSF_SHELL_IDS, true ) ) {
		return;
	}
	echo '<style id="env-legal-css">' . ENVISION_NLSF_LEGAL_CSS . '</style>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- static stylesheet.
} );

add_filter( 'the_content', static function ( $content ) {
	if ( ! envision_nlsf_on() || is_feed() || ! in_the_loop() || ! is_main_query() || ! is_page() ) {
		return $content;
	}
	$nl_id   = (int) get_the_ID();
	$source  = envision_nlsf_source_id( $nl_id );
	if ( ! in_array( $source, ENVISION_NLSF_SHELL_IDS, true ) || 'elementor_header_footer' !== get_page_template_slug( $nl_id ) ) {
		return $content;
	}
	if ( preg_match( '/<main(?:\s|>)/i', $content ) ) {
		return $content;
	}
	$crumb = '';
	if ( function_exists( 'theme2exsel_breadcrumb' ) ) {
		ob_start();
		theme2exsel_breadcrumb();
		$crumb = str_replace( '>' . __( 'Page', 'theme2exsel' ) . '<', '>' . esc_html( get_the_title() ) . '<', ob_get_clean() );
	}
	if ( ! in_array( $source, array( 47791, 17024, 17026 ), true ) ) {
		$title = preg_match( '/<h1(?:\s|>)/i', $content ) ? '' : '<h1 class="ttl">' . esc_html( get_the_title() ) . '</h1>';
		return '<main id="main" class="wrap page-main">' . $crumb . $title . $content . '</main>';
	}
	$clean   = preg_replace( '#^\s*<blockquote>\s*<p>(?:&nbsp;|\xC2\xA0|\s)*</p>\s*</blockquote>\s*#i', '', $content );
	$content = null === $clean ? $content : $clean;
	$clean   = preg_replace( '/\s+style="text-align:\s*justify;?"/i', '', $content );
	$content = null === $clean ? $content : $clean;
	$split   = stripos( $content, '<h2' );
	$head    = false === $split ? '' : substr( $content, 0, $split );
	$rest    = false === $split ? $content : substr( $content, $split );
	$title   = esc_html( get_the_title() );
	if ( preg_match( '#<h1[^>]*>(.*?)</h1>#si', $head, $m ) ) {
		$title = $m[1];
		$head  = str_replace( $m[0], '', $head );
	}
	$clean = preg_replace( '#<hr\b[^>]*>\s*$#i', '', trim( $head ) );
	$head  = null === $clean ? $head : $clean;
	$toc   = array();
	$clean = preg_replace_callback( '#<h2\b([^>]*)>(.*?)</h2>#si', static function ( $h ) use ( &$toc ) {
		if ( preg_match( '/\sid=["\']([^"\']+)["\']/i', $h[1], $found ) ) {
			$id = $found[1];
			$at = $h[1];
		} else {
			$id = 'section-' . ( count( $toc ) + 1 );
			$at = $h[1] . ' id="' . $id . '"';
		}
		$toc[] = '<li><a href="#' . esc_attr( $id ) . '">' . esc_html( trim( wp_strip_all_tags( $h[2] ) ) ) . '</a></li>';
		return '<h2' . $at . '>' . $h[2] . '</h2>';
	}, $rest );
	$rest  = null === $clean ? $rest : $clean;
	$label = 'Op deze pagina';
	$nav   = count( $toc ) > 1 ? '<nav class="env-legal__toc" aria-label="' . esc_attr( $label ) . '"><p>' . esc_html( $label ) . '</p><ol>' . implode( '', $toc ) . '</ol></nav>' : '';
	return '<main id="main" class="wrap env-legal' . ( $nav ? ' env-legal--toc' : '' ) . '">' . $crumb
		. '<header class="env-legal__head"><p class="env-legal__eyebrow">Juridisch</p><h1>' . $title . '</h1>'
		. ( '' !== trim( $head ) ? '<div class="env-legal__meta">' . $head . '</div>' : '' ) . '</header>'
		. '<div class="env-legal__layout">' . $nav . '<article class="env-legal__body entry-content">' . $rest . '</article></div></main>';
}, 99 );

/* ---------------------------------------------------------------------------------------------------------------
 * 5. Dutch about and contact pages (the English ones are English-only templates in envision-templates/page.php).
 * ------------------------------------------------------------------------------------------------------------- */
add_filter( 'template_include', static function ( $template ) {
	if ( ! envision_nlsf_on() || ! is_page() ) {
		return $template;
	}
	$source = envision_nlsf_source_id( (int) get_queried_object_id() );
	$slug   = $source ? (string) get_post_field( 'post_name', $source ) : '';
	$path   = WPMU_PLUGIN_DIR . '/envision-templates/page-nl.php';
	if ( in_array( $slug, array( 'about-us', 'contact-us' ), true ) && is_readable( $path ) ) {
		$GLOBALS['envision_nlsf_page_slug'] = $slug;
		return $path;
	}
	return $template;
}, 100 );

/** A Dutch contact form comes back to the Dutch contact page, not the English one. */
add_filter( 'wp_redirect', static function ( $location ) {
	if ( ! isset( $_POST['action'], $_POST['envision_lang'], $_POST['intent'] ) || 'envision_enquiry' !== $_POST['action'] || 'nl' !== $_POST['envision_lang'] || 'contact' !== $_POST['intent'] || ! function_exists( 'pll_get_post' ) ) {
		return $location;
	}
	$contact    = get_page_by_path( 'contact-us' );
	$en_contact = $contact ? (int) $contact->ID : 0;
	$nl_contact = $en_contact ? (int) pll_get_post( $en_contact, 'nl' ) : 0;
	$english    = trailingslashit( home_url( '/contact-us/' ) );
	if ( $nl_contact && 0 === strpos( (string) $location, $english ) ) {
		return (string) get_permalink( $nl_contact ) . substr( (string) $location, strlen( $english ) );
	}
	return $location;
} );

/* ---------------------------------------------------------------------------------------------------------------
 * 6. Whole-page pass for /nl/: the English header strip, footer and links, and Dutch labels for the few English
 *    literals the home template prints (they are plain strings, not translatable ones).
 * ------------------------------------------------------------------------------------------------------------- */
/** English department name => Dutch name, for the lists the theme caches in English. */
function envision_nlsf_department_names(): array {
	return array(
		'Appliances' => 'Apparaten',
		'Bags & Cases' => 'Tassen & hoezen',
		'Barcode Scanners' => 'Barcodescanners',
		'Batteries' => 'Batterijen',
		'Cables & Adapters' => 'Kabels & adapters',
		'Card Readers & Security' => 'Kaartlezers & beveiliging',
		'Chargers & Power Banks' => 'Opladers & powerbanks',
		'Consumer & Other' => 'Consument & overig',
		'Cooling & Fans' => 'Koeling & ventilatoren',
		'Desktop & Laptop Memory' => 'Desktop- & laptopgeheugen',
		'Docking Stations & Hubs' => 'Dockingstations & hubs',
		'Drum Units' => 'Drumunits',
		'Drum Units' => 'Drumunits',
		'Expansion Cards' => 'Uitbreidingskaarten',
		'External Hard Drives' => 'Externe harde schijven',
		'External SSDs' => 'Externe SSD\'s',
		'Firewalls & Security' => 'Firewalls & beveiliging',
		'Games & Consoles' => 'Games & consoles',
		'Graphics Cards (GPU)' => 'Videokaarten (GPU)',
		'Graphics Tablets' => 'Tekentablets',
		'Headsets & Audio' => 'Headsets & audio',
		'Health & Beauty' => 'Gezondheid & verzorging',
		'Ink Cartridges' => 'Inktcartridges',
		'Ink Cartridges' => 'Inktcartridges',
		'Inkjet Printers' => 'Inkjetprinters',
		'Internal Hard Drives (HDD)' => 'Interne harde schijven (HDD)',
		'Internal SSDs' => 'Interne SSD\'s',
		'IP Cameras' => 'IP-camera\'s',
		'Keyboard & Mouse Sets' => 'Toetsenbord- & muissets',
		'Label & Receipt Printers' => 'Label- & bonprinters',
		'Label & Receipt Printers' => 'Label- & bonprinters',
		'Labels & Tapes' => 'Labels & tapes',
		'Labels & Tapes' => 'Labels & tapes',
		'Laptop & Tablet Accessories' => 'Laptop- & tabletaccessoires',
		'Laser Printers' => 'Laserprinters',
		'Laser Printers' => 'Laserprinters',
		'Maintenance & Fuser Kits' => 'Onderhouds- & fuserkits',
		'Maintenance & Fuser Kits' => 'Onderhouds- & fuserkits',
		'Memory (RAM)' => 'Geheugen (RAM)',
		'Memory Cards & Flash' => 'Geheugenkaarten & flash',
		'Mesh Wi-Fi, Extenders & Powerline' => 'Mesh-wifi, repeaters & powerline',
		'Mini PCs' => 'Mini-pc\'s',
		'Mobile Phones' => 'Mobiele telefoons',
		'Monitor Mounts & Stands' => 'Monitorsteunen & -standaarden',
		'Monitors' => 'Monitoren',
		'Monitors & Displays' => 'Monitoren & beeldschermen',
		'Motherboards' => 'Moederborden',
		'Mouse Pads & Wrist Rests' => 'Muismatten & polssteunen',
		'NAS & Network Storage' => 'NAS & netwerkopslag',
		'Network Cards & Adapters' => 'Netwerkkaarten & adapters',
		'Network Controllers & Gateways' => 'Netwerkcontrollers & gateways',
		'Networking' => 'Netwerk',
		'NVMe SSDs' => 'NVMe-SSD\'s',
		'Optical Drives' => 'Optische stations',
		'Other IT Hardware' => 'Overige IT-hardware',
		'Other IT Hardware' => 'Overige IT-hardware',
		'Paper & Photo Media' => 'Papier & fotomedia',
		'PC Cases' => 'Pc-behuizingen',
		'Phones & VoIP' => 'Telefoons & VoIP',
		'POS & Barcode Hardware' => 'Kassa- & barcodehardware',
		'Power & UPS' => 'Voeding & UPS',
		'Power Supplies (PSU)' => 'Voedingen (PSU)',
		'Printer Accessories' => 'Printeraccessoires',
		'Printer Accessories' => 'Printeraccessoires',
		'Printers & Consumables' => 'Printers & verbruiksartikelen',
		'Printers & Consumables' => 'Printers & verbruiksartikelen',
		'Privacy Filters' => 'Privacyfilters',
		'Rack & Tower Servers' => 'Rack- & towerservers',
		'Racks & Cabinets' => 'Racks & kasten',
		'RAID & Controllers' => 'RAID & controllers',
		'Server & ECC Memory' => 'Server- & ECC-geheugen',
		'Server Parts & Accessories' => 'Serveronderdelen & accessoires',
		'Servers & Components' => 'Servers & componenten',
		'Smart Home & IoT' => 'Slimme woning & IoT',
		'Storage' => 'Opslag',
		'Streaming & Media' => 'Streaming & media',
		'Tape & Backup Media' => 'Tape- & back-upmedia',
		'Toner Cartridges' => 'Tonercartridges',
		'Toner Cartridges' => 'Tonercartridges',
		'Transceivers & Modules' => 'Transceivers & modules',
		'UPS & Power Protection' => 'UPS & stroombeveiliging',
		'USB Flash Drives' => 'USB-sticks',
		'Wireless Access Points' => 'Draadloze toegangspunten',
		'Components' => 'Componenten',
		'Keyboards' => 'Toetsenborden',
		'Mice' => 'Muizen',
		'Peripherals' => 'Randapparatuur',
	);
}

/** Long unique English strings replaced wherever they occur (cookie banner, assistant notice, footer address, account text). */
function envision_nlsf_sentences(): array {
	return array(
		'We use essential cookies to run this store: your basket, sign-in, checkout and security. They are always on. With your permission we also use cookies to measure our ads and show you more relevant offers.'
			=> 'We gebruiken essentiële cookies om deze winkel te laten werken: je winkelwagen, inloggen, afrekenen en beveiliging. Die staan altijd aan. Met je toestemming gebruiken we ook cookies om onze advertenties te meten en je relevantere aanbiedingen te tonen.',
		'Basket, sign-in, checkout and security. Needed for the store to work, so they are always on.'
			=> 'Winkelwagen, inloggen, afrekenen en beveiliging. Nodig voor de werking van de winkel, dus altijd aan.',
		'Anonymous statistics about how the site is used.' => 'Anonieme statistieken over hoe de site wordt gebruikt.',
		'Measure our ads and show you relevant offers on Meta and Google.' => 'Onze advertenties meten en je relevante aanbiedingen tonen op Meta en Google.',
		'What you type or photograph here is sent to our AI service providers and answered by AI from our catalogue and published terms. It can be wrong: check anything important with us.'
			=> 'Wat je hier typt of fotografeert, wordt naar onze AI-dienstverleners gestuurd en door AI beantwoord op basis van onze catalogus en gepubliceerde voorwaarden. Het kan onjuist zijn: controleer belangrijke zaken bij ons.',
		'Your personal data will be used to support your experience throughout this website, to manage access to your account, and for other purposes described in our <a href='
			=> 'Je persoonsgegevens worden gebruikt om je ervaring op deze website te ondersteunen, om de toegang tot je account te beheren en voor andere doeleinden die worden beschreven in ons <a href=',
		'Rijswijk, The Netherlands'     => 'Rijswijk, Nederland',
		'KvK (Chamber of Commerce)'     => 'KvK (Kamer van Koophandel)',
		' VAT NL'                       => ' btw NL',
		' UK VAT GB'                    => ' Britse btw GB',
		'>UK +44 (0) 20 4646 7221<'     => '>VK +44 (0) 20 4646 7221<',
	);
}

function envision_nlsf_phrases(): array {
	return array(
		'Computers & Accessories'                                   => 'Computers & accessoires',
		'Printers & ink'                                            => 'Printers & inkt',
		'Networking & Wi-Fi'                                        => 'Netwerk & wifi',
		'Storage & drives'                                          => 'Opslag & schijven',
		'Monitors & displays'                                       => 'Monitoren & beeldschermen',
		'Trade account'                                             => 'Zakelijk account',
		'Browse printers, ink and toner'                            => 'Bekijk printers, inkt en toner',
		'Trade prices shown online, with a quote for anything else.' => 'Zakelijke prijzen online, met een offerte voor al het andere.',
		'Trade supply · UK & Netherlands'                           => 'Zakelijke levering · Verenigd Koninkrijk & Nederland',
		'Trade IT Hardware Supplier'                                => 'Leverancier van IT-hardware voor bedrijven',
		'Envision Connect supplies IT hardware to MSPs, IT resellers, integrators and business buyers in the United Kingdom and the Netherlands: servers and server parts, networking, memory and storage, components, computers, monitors, printers and consumables. Priced products show trade prices online. For anything else, send the part number or your parts list with quantities and we reply with trade price, availability and lead time.'
			=> 'Envision Connect levert IT-hardware aan MSP\'s, IT-wederverkopers, integrators en zakelijke inkopers in het Verenigd Koninkrijk en Nederland: servers en serveronderdelen, netwerkapparatuur, geheugen en opslag, componenten, computers, monitoren, printers en verbruiksartikelen. Producten met een prijs tonen online zakelijke prijzen. Stuur voor al het andere het onderdeelnummer of je stuklijst met aantallen, dan antwoorden wij met zakelijke prijs, beschikbaarheid en levertijd.',
		'More trade prices'                                         => 'Meer zakelijke prijzen',
		'Trade prices'                                              => 'Zakelijke prijzen',
		'Every product with a live price, checked every hour.'      => 'Elk product met een actuele prijs, elk uur gecontroleerd.',
		'All brands'                                                => 'Alle merken',
		'REQUEST A QUOTE '                                          => 'OFFERTE AANVRAGEN ',
		'Sign in with Google'                                       => 'Inloggen met Google',
		'privacy policy'                                            => 'privacybeleid',
		'Cookies on Envision Connect.'                              => 'Cookies op Envision Connect.',
		'Cookie policy'                                             => 'Cookiebeleid',
		'Manage preferences'                                        => 'Voorkeuren beheren',
		'Essential cookies only'                                    => 'Alleen essentiële cookies',
		'Accept all cookies'                                        => 'Alle cookies accepteren',
		'Essential'                                                 => 'Essentieel',
		'Always active'                                             => 'Altijd actief',
		'Analytics'                                                 => 'Analyse',
		'Save my choices'                                           => 'Mijn keuzes opslaan',
		'Call UK sales'                                             => 'Bel verkoop Verenigd Koninkrijk',
		'Call NL sales'                                             => 'Bel verkoop Nederland',
		'Pricing' => 'Prijzen',
		'Where a price is shown, it excludes VAT; VAT is shown separately at checkout and on the VAT invoice. Products with a price can be ordered online for UK delivery, with or without a trade account; Netherlands orders are confirmed by quote. A trade account gives you order history and approved-account terms. Products without a price are priced on enquiry: send us an enquiry and we will quote.' => 'Waar een prijs wordt getoond, is die exclusief btw; de btw wordt apart getoond bij het afrekenen en op de btw-factuur. Producten met een prijs kunnen online worden besteld voor levering in het Verenigd Koninkrijk, met of zonder zakelijk account; bestellingen voor Nederland worden bevestigd via een offerte. Met een zakelijk account heb je een bestelgeschiedenis en goedgekeurde accountvoorwaarden. Voor producten zonder prijs geldt prijs op aanvraag: stuur ons een aanvraag en wij sturen je een offerte.',
		'Terms 3.1, 4.2, 4.3' => 'Voorwaarden 3.1, 4.2, 4.3',
		'Quantity' => 'Aantallen',
		'Consumable products can carry a minimum order quantity, and we may limit order quantities.' => 'Verbruiksartikelen kunnen een minimale bestelhoeveelheid hebben en wij kunnen bestelhoeveelheden beperken.',
		'Terms 2.4' => 'Voorwaarden 2.4',
		'Delivery' => 'Levering',
		'Where a price is shown, UK mainland delivery is included in it; a remote UK postcode (for example the Highlands and islands) may pay a DHL delivery supplement, shown at checkout before you pay. For an order we quote, the delivery charge is in the quote. Estimated delivery to a UK mainland address is 1 to 6 working days from your order. Lead times are indicative unless agreed in writing.' => 'Waar een prijs wordt getoond, is levering op het Britse vasteland daarin inbegrepen; voor een afgelegen Brits postcodegebied (bijvoorbeeld de Highlands en eilanden) kan een DHL-leveringstoeslag gelden, die vóór betaling bij het afrekenen wordt getoond. Bij een bestelling waarvoor wij een offerte maken, staan de leveringskosten in de offerte. De geschatte levertijd naar een adres op het Britse vasteland is 1 tot 6 werkdagen na je bestelling. Levertijden zijn indicatief, tenzij schriftelijk anders overeengekomen.',
		'Terms 6.1 and 6.2' => 'Voorwaarden 6.1 en 6.2',
		'Returns' => 'Retourneren',
		'Businesses: see the Returns & RMA Policy. Private buyers: 14 days from delivery to cancel, and you pay the cost of sending the goods back (Terms 7A).' => 'Bedrijven: zie het Retour- en RMA-beleid. Particuliere kopers: 14 dagen na levering om te annuleren; de kosten voor het terugsturen van de goederen zijn voor jou (Voorwaarden 7A).',
		'Terms 7A, 7.1 and 7.2' => 'Voorwaarden 7A, 7.1 en 7.2',
		'Cancellation' => 'Annulering',
		'A contract is formed when we confirm your order in writing or when we start to perform it. Lead times are indicative, not fixed deadlines, unless agreed in writing, and late delivery does not entitle you to cancel, except where mandatory law provides otherwise.' => 'Een overeenkomst komt tot stand wanneer wij je bestelling schriftelijk bevestigen of wanneer wij beginnen met de uitvoering. Levertijden zijn indicatief en geen vaste deadlines, tenzij schriftelijk anders overeengekomen, en late levering geeft je geen recht om te annuleren, tenzij dwingend recht anders bepaalt.',
		'Terms 2.2 and 6.1' => 'Voorwaarden 2.2 en 6.1',
		'Resold goods' => 'Doorverkochte goederen',
		'Apart from faulty, dead-on-arrival, wrongly supplied and warranty returns, an item you have sold, transferred, hired or lent to another person or company cannot be returned.' => 'Behalve bij defecte, direct bij aankomst defecte, verkeerd geleverde en garantieretouren kan een artikel dat je hebt verkocht, overgedragen, verhuurd of uitgeleend aan een andere persoon of een ander bedrijf niet worden geretourneerd.',
		'Returns & RMA Policy, section 6' => 'Retour- en RMA-beleid, sectie 6',
		'Damage' => 'Schade',
		'Business customers: inspect goods on receipt and report visible damage, shortages or wrong items within 5 business days of delivery. Private buyers: see Terms 7A and your legal rights.' => 'Zakelijke klanten: controleer de goederen bij ontvangst en meld zichtbare schade, tekorten of verkeerde artikelen binnen 5 werkdagen na levering. Particuliere kopers: zie Voorwaarden 7A en je wettelijke rechten.',
		'Terms 6.5' => 'Voorwaarden 6.5',
		'Warranty' => 'Garantie',
		'Products carry the manufacturer\'s warranty, on the manufacturer\'s terms. For a business customer we repair, replace or credit the goods, at our option, through our RMA process. Private buyers keep their legal rights under the Consumer Rights Act 2015.' => 'Producten hebben de garantie van de fabrikant, onder de voorwaarden van de fabrikant. Voor een zakelijke klant repareren of vervangen wij de goederen, of crediteren wij ze, naar onze keuze, via ons RMA-proces. Particuliere kopers behouden hun wettelijke rechten op grond van de Consumer Rights Act 2015.',
		'Terms 8.1 and 8.2' => 'Voorwaarden 8.1 en 8.2',
		'Account' => 'Account',
		'Business buyers may be asked for proof of business status, such as a Chamber of Commerce or VAT number. Payment is due before dispatch unless net terms are agreed for an approved account.' => 'Zakelijke kopers kunnen worden gevraagd om bewijs van hun bedrijfsstatus, zoals een KvK- of btw-nummer. Betaling is verschuldigd vóór verzending, tenzij voor een goedgekeurd account netto betalingstermijnen zijn overeengekomen.',
		'Terms 1.2 and 5.2' => 'Voorwaarden 1.2 en 5.2',
	);
}

function envision_nlsf_filter_html( $chunk, $phase = 0 ) {
	static $held = '';   // a plugin may flush the buffer part-way: hold every chunk and rewrite the whole page at the end
	$held .= (string) $chunk;
	if ( ! ( $phase & PHP_OUTPUT_HANDLER_FINAL ) ) {
		return '';
	}
	$html = $held;
	$held = '';
	return envision_nlsf_rewrite_page( $html );
}

/** The whole-page rewrite. Idempotent: it may run twice (output buffer, then the page cache's own buffer). */
function envision_nlsf_rewrite_page( string $html ): string {
	if ( false === strpos( $html, '<html' ) ) {
		return $html;
	}
	$brand = '#<div class="ftz__brand">.*?(?=<div class="ftz__(?:dir|legal)">)#s';
	if ( ! empty( $GLOBALS['envision_nlsf_nav'] ) ) {
		$nav  = envision_nlsf_rewrite_links( $GLOBALS['envision_nlsf_nav'] );
		$html = envision_nlsf_pcre_cb( '#(<div class="wrap hd__nav-inner">)(.*?)(</div></nav>)#s', static function ( $m ) use ( $nav ) {
			return $m[1] . $nav . $m[3];
		}, $html, 1 );
	}
	if ( ! empty( $GLOBALS['envision_nlsf_footer'] ) && preg_match( '#<footer class="ft ft--amz".*?</footer>#s', $html, $original ) ) {
		$footer = envision_nlsf_rewrite_links( $GLOBALS['envision_nlsf_footer'] );
		if ( preg_match( $brand, $original[0], $keep ) ) {
			$footer = envision_nlsf_pcre_cb( $brand, static function () use ( $keep ) {
				return $keep[0];   // the Dutch language box and destination chip
			}, $footer, 1 );
		}
		$html = str_replace( $original[0], $footer, $html );
	}
	$html = envision_nlsf_rewrite_links( $html );
	$pairs = envision_nlsf_phrases();
	foreach ( envision_nlsf_department_names() as $english => $dutch ) {
		$pairs[ $english ] = $dutch;
	}
	foreach ( $pairs as $english => $dutch ) {
		$html = str_replace( array( '>' . $english . '<', '>' . esc_html( $english ) . '<' ), array( '>' . $dutch . '<', '>' . esc_html( $dutch ) . '<' ), $html );
	}
	$html = str_replace( array_keys( envision_nlsf_sentences() ), array_values( envision_nlsf_sentences() ), $html );
	$labels = array(
		'REQUEST A QUOTE' => 'OFFERTE AANVRAGEN', 'Name' => 'Naam', 'Company Name' => 'Bedrijfsnaam', 'Email Address' => 'E-mailadres', 'Phone' => 'Telefoon',
		'Website ' => 'Website ', 'Website URL' => 'Website-URL', 'Message' => 'Bericht', 'Comments' => 'Opmerkingen', 'Write Your Name' => 'Schrijf je naam',
		'Add email' => 'Voeg e-mail toe', 'Number' => 'Nummer',
	);
	$html   = envision_nlsf_pcre_cb( '/decodeEntities\(`([^`]*)`\)/', static function ( $m ) use ( $labels ) {
		return isset( $labels[ $m[1] ] ) ? 'decodeEntities(`' . $labels[ $m[1] ] . '`)' : $m[0];
	}, $html );
	$html = envision_nlsf_pcre( '#(?<=>)Shop (?=[A-Z0-9])#', 'Bekijk ', $html );
	return $html;
}

add_action( 'template_redirect', static function () {
	if ( envision_nlsf_on() ) {
		ob_start( 'envision_nlsf_filter_html' );
	}
}, 0 );

/** LiteSpeed Cache rewrites the page in its own buffer, which can bypass ours: apply the same rewrite there. */
add_filter( 'litespeed_buffer_after', static function ( $buffer ) {
	return envision_nlsf_on() && is_string( $buffer ) ? envision_nlsf_rewrite_page( $buffer ) : $buffer;
} );

/* ---------------------------------------------------------------------------------------------------------------
 * 7. The FAQ page: the English page prints [envision_trade_faq] (English only). Dutch twin: the same answers in Dutch.
 * ------------------------------------------------------------------------------------------------------------- */
function envision_nlsf_faq_shortcode(): string {
	$terms   = esc_url( home_url( '/terms-and-conditions-of-sale/' ) );   // rewritten to the Dutch twin by the page pass
	$returns = esc_url( home_url( '/returns-policy/' ) );
	$contact = esc_url( home_url( '/contact-us/' ) );
	$how     = esc_url( home_url( '/how-trade-buying-works/' ) );
	$enquiry = esc_url( home_url( '/trade-enquiry/' ) );
	$company = function_exists( 'envision_seo_company' ) ? envision_seo_company() : array();
	$email   = isset( $company['email'] ) ? (string) $company['email'] : 'sales@envision-connect.com';
	$mail    = '<a href="mailto:' . esc_attr( $email ) . '">' . esc_html( $email ) . '</a>';
	$t       = static function ( $label ) use ( $terms ) {
		return '<a href="' . $terms . '">' . $label . '</a>';
	};
	$h       = '<a href="' . $how . '">Zo werkt zakelijk inkopen</a>';
	$qa      = array(
		array( 'Wie kan er kopen bij Envision Connect?', 'Vooral bedrijven, in zakelijke partijen. Particuliere kopers kunnen ook kopen en hebben 14 dagen na levering om te annuleren (' . $t( 'Voorwaarden 7A' ) . '). Wij kunnen een zakelijke koper vragen om bewijs van zijn bedrijfsstatus (' . $t( 'Voorwaarden 1.2' ) . ').' ),
		array( 'Hoe worden prijzen getoond?', 'Prijzen zijn in Britse ponden (GBP). De productpagina toont de nettoprijs, de btw en het brutototaal, en het brutototaal is wat bij het afrekenen wordt afgeschreven (' . $t( 'Voorwaarden 3.1 en 4' ) . ').' ),
		array( 'Waarom tonen sommige producten geen prijs?', 'Die artikelen hebben een prijs op aanvraag. Stuur de productreferentie en het aantal, dan antwoorden wij met prijs, beschikbaarheid en levertijd voor jouw aanvraag (' . $h . '). Offertes zijn 14 kalenderdagen geldig, tenzij erin anders staat (' . $t( 'Voorwaarden 2.1' ) . ').' ),
		array( 'Kan ik één stuk bestellen?', 'Je kunt het aantal vragen dat je nodig hebt. Wij kunnen bestelhoeveelheden beperken en minimale bestelhoeveelheden toepassen op verbruiksartikelen (' . $t( 'Voorwaarden 2.4' ) . ').' ),
		array( 'Kan ik één offerte krijgen voor een stuklijst met meerdere merken?', 'Stuur de productreferenties en aantallen die je nodig hebt naar ' . $mail . ' of via een <a href="' . $enquiry . '">zakelijke aanvraag</a>, met de leverbestemming. Prijs, beschikbaarheid, leveringskosten en levertijden worden voor jouw aanvraag bevestigd (' . $h . ').' ),
		array( 'Waar leveren jullie?', 'Wij leveren in het hele Verenigd Koninkrijk en Nederland, en de leveringskosten worden bij het afrekenen getoond. Online bestellen is voor afleveradressen op het Britse vasteland en de Britse eilanden; bestellingen voor Noord-Ierland, BFPO en Nederland worden bevestigd via een offerte. Vraag voor andere bestemmingen een offerte aan (' . $t( 'Voorwaarden 6.2' ) . '). Onze verkoopkantoren in het Verenigd Koninkrijk en Nederland antwoorden per telefoon en e-mail (<a href="' . $contact . '">Neem contact op</a>).' ),
		array( 'Hoe lang duurt de levering?', 'Levertijden worden voor jouw aanvraag bevestigd (' . $h . '). Leveringsvoorwaarden en levertijden zijn indicatief, geen strikte deadlines, tenzij schriftelijk anders overeengekomen (' . $t( 'Voorwaarden 6.1' ) . ').' ),
		array( 'Hoe werken retouren?', 'Zakelijke klanten: meld zichtbare schade, tekorten of verkeerde artikelen binnen 5 werkdagen na levering; defecte, direct bij aankomst defecte en verkeerd geleverde goederen lopen via ons RMA-proces; andere retouren zijn naar ons oordeel en er kunnen herbevoorradingskosten gelden. Particuliere kopers in het Verenigd Koninkrijk: je kunt annuleren binnen 14 dagen na de dag waarop de goederen aankomen en je betaalt de kosten van het terugsturen (' . $t( 'Voorwaarden 7A' ) . '; annuleringsformulier in het <a href="' . $returns . '">Retour- en RMA-beleid</a>). Mail ' . esc_html( $email ) . ' met je bestelnummer om te beginnen.' ),
		array( 'Welke garantie hebben producten?', 'De garantie van de fabrikant, onder de voorwaarden en met de looptijd van de fabrikant. Garantieclaims bij ons lopen via het RMA-proces (' . $t( 'Voorwaarden 8.1 en 8.2' ) . ').' ),
		array( 'Hoe kan ik betalen?', 'Bankoverschrijving (SEPA), credit- en debetkaarten, PayPal, Apple Pay, Google Pay, Klarna en de andere methoden die bij het afrekenen worden getoond. Klanten met een goedgekeurd account kunnen na een kredietbeoordeling netto betalingstermijnen krijgen; anders is betaling verschuldigd vóór verzending (' . $t( 'Voorwaarden 5' ) . ').' ),
		array( 'Bij wie kan ik een klacht indienen?', 'Klachten: mail ' . esc_html( $email ) . ' of bel +44 (0) 20 4646 7221. Wij gebruiken geen ADR-regeling.' ),
	);
	$out  = '<div class="envision-faq"><p>Antwoorden voor zakelijke kopers, afkomstig uit onze <a href="' . $terms . '">Algemene verkoopvoorwaarden</a> en ons <a href="' . $returns . '">Retour- en RMA-beleid</a>. Bekijk <a href="' . esc_url( home_url( '/product-category/servers-components/' ) ) . '">servers en serveronderdelen</a>, <a href="' . esc_url( home_url( '/product-category/networking/' ) ) . '">netwerkapparatuur</a>, <a href="' . esc_url( home_url( '/product-category/memory-ram/' ) ) . '">geheugen</a> en <a href="' . esc_url( home_url( '/product-category/storage-2/' ) ) . '">opslag</a>.</p>';
	foreach ( $qa as $row ) {
		$out .= '<h2>' . esc_html( $row[0] ) . '</h2><p>' . $row[1] . '</p>';
	}
	return $out . '<h2>Heb je nog een vraag?</h2><p>Onze verkoopteams in het Verenigd Koninkrijk en Nederland antwoorden per telefoon en e-mail: zie <a href="' . $contact . '">Neem contact op</a> of schrijf naar ' . $mail . '.</p></div>';
}

add_action( 'wp', static function () {
	if ( envision_nlsf_on() ) {
		add_shortcode( 'envision_trade_faq', 'envision_nlsf_faq_shortcode' );   // after envision-seo.php registered the English one
	}
} );

add_action( 'wp_footer', static function () {
	if ( ! envision_nlsf_on() ) {
		return;
	}
	// The match is on the start of the English sentence only: the page pass rewrites whole English sentences everywhere, including inside this script.
	$dutch = 'Wat je hier typt of fotografeert, wordt naar onze AI-dienstverleners gestuurd en door AI beantwoord op basis van onze catalogus en gepubliceerde voorwaarden. Het kan onjuist zijn: controleer belangrijke zaken bij ons.';
	echo '<script>(function(d){function fix(){var n=document.querySelectorAll(".as__disc");for(var i=0;i<n.length;i++){if(n[i].textContent.trim().indexOf("What you type or photograph")===0){n[i].textContent=d;}}}'
		. 'fix();if(window.MutationObserver){new MutationObserver(fix).observe(document.documentElement,{childList:true,subtree:true});}})(' . wp_json_encode( $dutch ) . ');</script>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- JSON of a static string.
}, 100 );
