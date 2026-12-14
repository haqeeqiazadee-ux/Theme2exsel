<?php
/**
 * Media-360 product page sections (2026-11-07): the sections the Media-360 page structure adds below the
 * specification table, and the staff-only 360 panel.
 *
 * Public data: post meta ff_m360 (JSON), written by publish/build_m360_sections.py. Every row names its source and
 * passes the DMCC gate again here; a section with no surviving row is omitted, never rendered empty.
 *   variants       [{mpn, attribute, ean?, url}]                 Versions and variants
 *   accessories    [{mpn, name, url}]                            Accessories and spares
 *   compliance     [{label, value, source, url}]                 Safety and compliance
 *   sustainability [{label, value, source, url}]                 Sustainability and repair
 *   warranty       [{label, value, source, url}]                 the manufacturer half of Warranty, returns and support
 *   security       [{label, value, source, url}]                 Security and support life
 *   licence        [{label, value, source, url}]                 Licence and delivery (digital products and services only)
 * Seller half of "Warranty, returns and support": the approved trade terms (returns, damage, cancellation, resold
 * goods, warranty) by clause, and the seller identity and legal pages from option t2x_pdp_seller (JSON).
 * Staff panel: protected meta _t2x_m360_staff (JSON), rendered only for users who can edit products and never cached.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * The decoded ff_m360 block, or an empty array.
 *
 * @param int $product_id Product id.
 * @return array
 */
function theme2exsel_m360( $product_id ) {
	$raw  = theme2exsel_m360_str( get_post_meta( $product_id, 'ff_m360', true ) );
	$data = '' !== $raw ? json_decode( $raw, true ) : null;
	return is_array( $data ) ? $data : array();
}

/**
 * A stored value as display text: strings and numbers only. An array, object, bool or null is not text and becomes
 * '' rather than "Array" or a PHP warning, so a malformed record drops the cell instead of printing a placeholder.
 *
 * @param mixed $value Raw value.
 * @return string
 */
function theme2exsel_m360_str( $value ) {
	return ( is_string( $value ) || is_int( $value ) || is_float( $value ) ) ? (string) $value : '';
}

/**
 * Staff viewing a product page get an uncacheable response. Set before any output, so the HTTP headers and the
 * LiteSpeed exclusion both apply; the panel itself checks the capability again when it renders.
 */
function theme2exsel_m360_staff_nocache() {
	if ( is_singular( 'product' ) && is_user_logged_in() && current_user_can( 'edit_products' ) ) {
		do_action( 'litespeed_control_set_nocache', 'theme2exsel staff 360 panel' ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed's own hook.
		nocache_headers();
	}
}
add_action( 'template_redirect', 'theme2exsel_m360_staff_nocache', 1 );

/**
 * Founder 2026-11-08: no link on a product page may take a buyer off this site. Every anchor to another host keeps its
 * text and loses the link; "open in a new tab" lines for documents on another host are dropped. mailto: and tel: stay.
 *
 * @param string $html Whole page.
 * @return string
 */
function theme2exsel_m360_internal_links_only( $html ) {
	if ( ! is_string( $html ) || '' === $html ) {
		return $html;
	}
	$own = strtolower( preg_replace( '/^www\./', '', (string) wp_parse_url( home_url(), PHP_URL_HOST ) ) );
	// Raw-text blocks (scripts, JSON, styles, templates, textareas) pass through byte for byte.
	// A block that is never closed runs to the end of the page and is protected too (Codex backlog PR 186 N1).
	$parts = preg_split( '#(<(script|style|textarea|template)\b.*?(?:</\2\s*>|\z))#is', $html, -1, PREG_SPLIT_DELIM_CAPTURE );
	if ( ! is_array( $parts ) ) {
		return $html;
	}
	$is_off = static function ( $host ) use ( $own ) {
		return strtolower( preg_replace( '/^www\./', '', $host ) ) !== $own;
	};
	$anchor = '#<a\s[^>]*?href\s*=\s*(["\'])(?:https?:)?//([^/"\'?\#:]+)[^"\']*\1[^>]*>(.*?)</a>#is';
	$out    = '';
	for ( $i = 0, $n = count( $parts ); $i < $n; $i++ ) {
		$seg = $parts[ $i ];
		if ( 1 === $i % 3 ) {
			$out .= $seg;         // the raw-text block itself
			++$i;                 // skip the captured tag name
			continue;
		}
		// A document "open in a new tab" line goes only when EVERY link on it leaves the site; a line that also holds a
		// same-site link stays, and its off-site anchors lose their link below (Codex backlog PR 186 N2).
		$seg2 = preg_replace_callback(
			'#<p class="doc__links">.*?</p>#s',
			static function ( $m ) use ( $anchor, $is_off ) {
				// Every anchor on the line counts, relative, mailto and tel ones too: it goes only if all of them leave the site.
				$total = preg_match_all( '#<a\s#i', $m[0] );
				$off   = 0;
				if ( preg_match_all( $anchor, $m[0], $all, PREG_SET_ORDER ) ) {
					foreach ( $all as $a ) {
						$off += $is_off( $a[2] ) ? 1 : 0;
					}
				}
				return ( $off > 0 && $off === $total ) ? '' : $m[0];
			},
			$seg
		);
		if ( ! is_string( $seg2 ) ) {
			return $html;
		}
		$seg3 = preg_replace_callback(
			$anchor,
			static function ( $m ) use ( $is_off ) {
				return $is_off( $m[2] ) ? '<span class="extl">' . $m[3] . '</span>' : $m[0];
			},
			$seg2
		);
		if ( ! is_string( $seg3 ) ) {
			return $html;
		}
		$out .= $seg3;
	}
	return $out;
}

/**
 * Product pages only: buffer the page so theme2exsel_m360_internal_links_only() sees every anchor.
 */
function theme2exsel_m360_links_buffer() {
	if ( is_singular( 'product' ) && ! is_admin() && ! wp_doing_ajax() ) {
		ob_start( 'theme2exsel_m360_internal_links_only' );
	}
}
add_action( 'template_redirect', 'theme2exsel_m360_links_buffer', 2 );

/**
 * Founder 2026-11-08 "pages hang whilst scrolling": a product page loaded ~110 scripts, among them page-builder,
 * slider, form and checkout libraries the product template never uses (no Elementor, slider or form markup on it).
 * Dequeued on product pages only; payment, cart and WooCommerce product scripts stay.
 */
function theme2exsel_m360_trim_assets() {
	if ( ! is_singular( 'product' ) ) {
		return;
	}
	$drop = array( '/plugins/revslider/', '/plugins/elementor/', '/plugins/elementskit-lite/', '/plugins/pro-elements/', '/plugins/metform/',
		'/js/frontend/checkout.min.js', '/js/frontend/country-select.min.js', '/js/frontend/address-i18n.min.js', '/utils/custom-place-order-button.min.js' );
	foreach ( array( wp_scripts(), wp_styles() ) as $deps ) {
		foreach ( (array) $deps->queue as $handle ) {
			$src = isset( $deps->registered[ $handle ] ) ? (string) $deps->registered[ $handle ]->src : '';
			foreach ( $drop as $needle ) {
				if ( '' !== $src && false !== strpos( $src, $needle ) ) {
					$deps instanceof WP_Scripts ? wp_dequeue_script( $handle ) : wp_dequeue_style( $handle );
					break;
				}
			}
		}
	}
}
add_action( 'wp_enqueue_scripts', 'theme2exsel_m360_trim_assets', 9999 );

/**
 * Backstop for assets enqueued after wp_enqueue_scripts (Elementor adds its frontend in the footer): drop the tag.
 *
 * @param string $tag    Tag HTML.
 * @param string $handle Handle.
 * @param string $src    Source URL.
 * @return string
 */
function theme2exsel_m360_trim_tag( $tag, $handle, $src ) {
	if ( ! is_singular( 'product' ) || is_admin() ) {
		return $tag;
	}
	foreach ( array( '/plugins/revslider/', '/plugins/elementor/', '/plugins/elementskit-lite/', '/plugins/pro-elements/', '/plugins/metform/', '/js/frontend/checkout.min.js', '/js/frontend/country-select.min.js', '/js/frontend/address-i18n.min.js', '/utils/custom-place-order-button.min.js' ) as $needle ) {
		if ( false !== strpos( (string) $src, $needle ) ) {
			return '';
		}
	}
	return $tag;
}
add_filter( 'script_loader_tag', 'theme2exsel_m360_trim_tag', 99, 3 );
add_filter( 'style_loader_tag', static function ( $tag, $handle, $href ) {
	return theme2exsel_m360_trim_tag( $tag, $handle, $href );
}, 99, 3 );

/**
 * The price bar: the phone quote bar (.sticky) also shows on desktop once the buy box has scrolled out of view, and on
 * every width it carries the buy box's price line (signed-in customers with a price only; guests see the sign-in button).
 */
function theme2exsel_m360_price_bar_js() {
	if ( ! is_singular( 'product' ) ) {
		return;
	}
	echo '<script>(function(){var s=document.querySelector(".sticky"),b=document.getElementById("col-buybox");if(!s||!b)return;'
		. 'var p=b.querySelector(".bb__price");if(p&&/[0-9]/.test(p.textContent)&&!s.querySelector(".sticky__price")){var e=document.createElement("span");e.className="sticky__price";'
		. 'e.textContent=p.textContent.replace(/\s+/g," ").trim();var k=s.querySelector(".btn");s.insertBefore(e,k||null);}'
		. 'if(!("IntersectionObserver" in window)){s.classList.add("is-on");return;}'
		. 'new IntersectionObserver(function(n){s.classList.toggle("is-on",!n[0].isIntersecting);},{rootMargin:"-120px 0px 0px 0px"}).observe(b);})();</script>';
}
add_action( 'wp_footer', 'theme2exsel_m360_price_bar_js', 99 );

/**
 * Click-to-load YouTube (founder 2026-11-08 "embed YouTube"): the button holds a still frame; pressing it swaps in the
 * youtube-nocookie player, so nothing from YouTube loads with the page.
 */
function theme2exsel_m360_youtube_js() {
	if ( ! is_singular( 'product' ) ) {
		return;
	}
	echo '<script>document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".ytf");if(!b)return;'
		. 'var id=b.getAttribute("data-yt");if(!/^[A-Za-z0-9_-]{11}$/.test(id))return;var f=document.createElement("iframe");'
		. 'f.src="https://www.youtube-nocookie.com/embed/"+id+"?autoplay=1&rel=0&modestbranding=1&playsinline=1";'
		. 'f.title=b.getAttribute("data-title")||"Product video";f.allow="autoplay; encrypted-media; picture-in-picture; fullscreen";'
		. 'f.setAttribute("allowfullscreen","");f.className="ytf__frame";b.replaceWith(f);});</script>';
}
add_action( 'wp_footer', 'theme2exsel_m360_youtube_js', 99 );

/**
 * Only https links leave the page; anything else drops the link but keeps the text.
 *
 * @param string $url URL.
 * @return string
 */
function theme2exsel_m360_url( $url ) {
	$url = trim( theme2exsel_m360_str( $url ) );
	return 0 === strpos( $url, 'https://' ) ? $url : '';
}

/**
 * Host name for a source link label, e.g. "ui.com".
 *
 * @param string $url URL.
 * @return string
 */
function theme2exsel_m360_host( $url ) {
	$host = (string) wp_parse_url( $url, PHP_URL_HOST );
	return preg_replace( '/^www\./', '', $host );
}

/**
 * A manufacturer fact cell: structured data with its source linked beside it. The sentence number binder (built for
 * marketing copy, where an unbound number may be a price) refuses dates, street numbers and warranty terms, so a cell
 * passes on the concept gate (money, rating, rank, urgency, social proof) plus a currency check; else it is scrubbed.
 *
 * @param string $value Cell text.
 * @return bool
 */
function theme2exsel_m360_fact_ok( $value ) {
	$value = html_entity_decode( wp_strip_all_tags( (string) $value ), ENT_QUOTES, 'UTF-8' );
	if ( theme2exsel_dmcc_value_ok( $value ) ) {
		return true;
	}
	return function_exists( 'theme2exsel_gate_is_clean' ) && theme2exsel_gate_is_clean( $value )
		&& ! preg_match( '/[£$€¥]|\b(?:GBP|EUR|USD)\b|\b(?:price[sd]?|costs?|cheap\w*|discount\w*|save|saving|free of charge)\b/i', $value );
}

/**
 * Rows of label / value / source that survive the gate.
 *
 * @param array $rows Raw rows.
 * @return array[]
 */
function theme2exsel_m360_rows( $rows ) {
	$out = array();
	foreach ( is_array( $rows ) ? $rows : array() as $r ) {
		if ( ! is_array( $r ) ) {
			continue;
		}
		$label = theme2exsel_dmcc_clean( theme2exsel_m360_str( $r['label'] ?? '' ) );
		$value = theme2exsel_m360_str( $r['value'] ?? '' );
		$value = theme2exsel_m360_fact_ok( $value ) ? $value : theme2exsel_dmcc_clean( $value );
		if ( '' === trim( $label ) || '' === trim( $value ) ) {
			continue;
		}
		// Founder 2026-11-08: nothing sends the buyer to another site, in words either. A row that names a web address,
		// or exists only to point at the maker's own pages, stays in the stored record and the staff panel.
		if ( preg_match( '/\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|co\.uk|uk|eu|net|org|de|fr|nl|io)\b/i', $value )
			|| preg_match( '/^(?:product page|support page|source)$/i', trim( $label ) ) ) {
			continue;
		}
		$out[] = array(
			'label'  => $label,
			'value'  => $value,
			'source' => theme2exsel_m360_str( $r['source'] ?? '' ),
			'url'    => theme2exsel_m360_url( $r['url'] ?? '' ),
		);
	}
	return $out;
}

/**
 * A three-column fact table: what, the fact, where it is published.
 *
 * @param array[] $rows    Gated rows.
 * @param string  $caption Table caption.
 * @return string Escaped HTML.
 */
function theme2exsel_m360_table( $rows, $caption ) {
	$body = '';
	// Founder 2026-11-08: no source column on the page; the source stays in the stored record and the staff panel.
	foreach ( $rows as $r ) {
		$body .= '<tr><th scope="row">' . esc_html( $r['label'] ) . '</th><td>' . esc_html( $r['value'] ) . '</td></tr>';
	}
	if ( '' === $body ) {
		return '';
	}
	return '<div class="spec__wrap m360t"><table><caption>' . esc_html( $caption ) . '</caption><thead><tr><th scope="col">' . esc_html__( 'Item', 'theme2exsel' ) . '</th><th scope="col">' . esc_html__( 'Detail', 'theme2exsel' ) . '</th></tr></thead><tbody>' . $body . '</tbody></table></div>';
}

/**
 * A published product on this store with this part number, or 0.
 *
 * @param string $mpn Part number.
 * @return int
 */
function theme2exsel_m360_store_id( $mpn ) {
	$mpn = trim( (string) $mpn );
	if ( '' === $mpn ) {
		return 0;
	}
	$id = (int) wc_get_product_id_by_sku( $mpn );
	return ( $id && 'publish' === get_post_status( $id ) ) ? $id : 0;
}

/**
 * Part-number rows (variants, accessories) with a link to our own page when we list the part.
 *
 * @param array  $rows    Raw rows: mpn plus attribute or name, url.
 * @param string $key     'attribute' or 'name'.
 * @param string $caption Caption.
 * @param int    $self    Current product id (never linked to itself).
 * @return string Escaped HTML.
 */
function theme2exsel_m360_parts( $rows, $key, $caption, $self ) {
	$body = '';
	foreach ( is_array( $rows ) ? $rows : array() as $r ) {
		if ( ! is_array( $r ) ) {
			continue;
		}
		$mpn  = theme2exsel_m360_str( $r['mpn'] ?? '' );
		$what = theme2exsel_m360_str( $r[ $key ] ?? '' );
		$what = theme2exsel_m360_fact_ok( $what ) ? $what : theme2exsel_dmcc_clean( $what );
		// A part number is shape-checked, not scrubbed: letters, digits, joiners and single spaces ("OC200 V3").
		if ( ! preg_match( '/^[A-Za-z0-9][A-Za-z0-9+._\/ -]{1,39}$/', $mpn ) || '' === trim( $what ) ) {
			continue;
		}
		// Founder 2026-11-08: no "Our page" or "Listed by" columns. A part we sell links from its name instead.
		$id    = theme2exsel_m360_store_id( $mpn );
		$name  = ( $id && $id !== (int) $self ) ? '<a href="' . esc_url( get_permalink( $id ) ) . '">' . esc_html( $what ) . '</a>' : esc_html( $what );
		$body .= '<tr><th scope="row">' . esc_html( $mpn ) . '</th><td>' . $name . '</td></tr>';
	}
	if ( '' === $body ) {
		return '';
	}
	return '<div class="spec__wrap m360t"><table><caption>' . esc_html( $caption ) . '</caption><thead><tr><th scope="col">' . esc_html__( 'Part number', 'theme2exsel' ) . '</th><th scope="col">' . esc_html__( 'What it is', 'theme2exsel' ) . '</th></tr></thead><tbody>' . $body . '</tbody></table></div>';
}

/**
 * The store's own seller identity (option t2x_pdp_seller) and its legal pages.
 *
 * @return array{identity: array, links: array[]}
 */
function theme2exsel_m360_seller() {
	$raw  = get_option( 't2x_pdp_seller', '' );
	$data = is_array( $raw ) ? $raw : json_decode( theme2exsel_m360_str( $raw ), true );
	if ( ! is_array( $data ) || empty( $data['name'] ) ) {
		return array( 'identity' => array(), 'links' => array() );
	}
	$links = array();
	foreach ( (array) ( $data['pages'] ?? array() ) as $page_id ) {
		$page_id = (int) $page_id;
		if ( $page_id && 'publish' === get_post_status( $page_id ) ) {
			$links[] = array( 'url' => get_permalink( $page_id ), 'title' => get_the_title( $page_id ) );
		}
	}
	return array( 'identity' => $data, 'links' => $links );
}

/**
 * Every Media-360 section for one product, keyed by section id, in page order.
 *
 * @param WC_Product $product Product.
 * @return string[] id => section HTML.
 */
function theme2exsel_m360_sections( $product ) {
	$id   = $product->get_id();
	$data = theme2exsel_m360( $id );
	$out  = array();

	$variants = theme2exsel_m360_parts( $data['variants'] ?? array(), 'attribute', __( 'Other versions in this product family', 'theme2exsel' ), $id );
	if ( '' !== $variants ) {
		$out['variants'] = theme2exsel_pdp_section( 'variants', esc_html__( 'Versions and variants', 'theme2exsel' ), $variants, esc_html__( 'Versions the manufacturer lists in the same family. Check the part number before you order: specifications differ between versions.', 'theme2exsel' ) );
	}
	$acc = theme2exsel_m360_parts( $data['accessories'] ?? array(), 'name', __( 'Accessories and spares', 'theme2exsel' ), $id );
	if ( '' !== $acc ) {
		$out['accessories'] = theme2exsel_pdp_section( 'accessories', esc_html__( 'Accessories and spares', 'theme2exsel' ), $acc, esc_html__( 'Parts the manufacturer lists for this model. Parts we sell link to their page.', 'theme2exsel' ) );
	}
	$map = array(
		'compliance'     => array( 'compliance', __( 'Safety and compliance', 'theme2exsel' ), __( 'Conformity, safety and origin details as the manufacturer publishes them.', 'theme2exsel' ) ),
		'sustainability' => array( 'sustainability', __( 'Sustainability and repair', 'theme2exsel' ), __( 'Only statements the manufacturer makes for this product or its family.', 'theme2exsel' ) ),
	);
	foreach ( $map as $key => $def ) {
		$table = theme2exsel_m360_table( theme2exsel_m360_rows( $data[ $key ] ?? array() ), $def[1] );
		if ( '' !== $table ) {
			$out[ $def[0] ] = theme2exsel_pdp_section( $def[0], esc_html( $def[1] ), $table, esc_html( $def[2] ) );
		}
	}

	// Warranty, returns and support: the manufacturer's warranty and support, then our own terms by clause.
	$maker  = theme2exsel_m360_table( theme2exsel_m360_rows( $data['warranty'] ?? array() ), __( 'Manufacturer warranty and support', 'theme2exsel' ) );
	$seller = theme2exsel_m360_seller();
	$ours   = '';
	// Our own terms: the approved trade terms (Customizer), the same rows the buy box shows, so they cannot drift.
	$dl = '';
	foreach ( array( 3, 6, 4, 5, 7 ) as $theme2exsel_i ) {
		$t = theme2exsel_term( $theme2exsel_i );
		if ( ! $t ) {
			continue;
		}
		/* translators: %s: clause */
		$src = '' !== $t['cite'] ? sprintf( __( 'Source: %s', 'theme2exsel' ), $t['cite'] ) : '';
		$src = '' === $src ? '' : ( $t['url'] ? '<a href="' . esc_url( $t['url'] ) . '">' . esc_html( $src ) . '</a>' : esc_html( $src ) );
		$dl .= '<dt>' . esc_html( $t['label'] ) . '</dt><dd>' . esc_html( theme2exsel_term_text( $t ) ) . ( '' !== $src ? '<span class="faq__src">' . $src . '</span>' : '' ) . '</dd>';
	}
	if ( '' !== $dl ) {
		$ours = '<div class="faq"><h3 class="faq__h">' . esc_html__( 'Our terms for this product', 'theme2exsel' ) . '</h3><dl>' . $dl . '</dl></div>';
	}
	$who = '';
	if ( $seller['identity'] ) {
		$s     = $seller['identity'];
		$lines = array_filter(
			array(
				theme2exsel_m360_str( $s['name'] ?? '' ),
				theme2exsel_m360_str( $s['address'] ?? '' ),
				theme2exsel_m360_str( $s['registration'] ?? '' ),
				theme2exsel_m360_str( $s['vat'] ?? '' ),
				theme2exsel_m360_str( $s['vat_uk'] ?? '' ),
			)
		);
		$contact = '';
		$email   = theme2exsel_m360_str( $s['email'] ?? '' );
		if ( '' !== $email && is_email( $email ) ) {
			$contact .= '<a href="mailto:' . esc_attr( $email ) . '">' . esc_html( $email ) . '</a>';
		}
		// NL phone, then the UK phone (founder 2026-11-08), each as its own tel: link.
		foreach ( array( 'phone', 'phone_uk' ) as $theme2exsel_k ) {
			$phone = theme2exsel_m360_str( $s[ $theme2exsel_k ] ?? '' );
			$tel   = preg_replace( '/[^+0-9]/', '', $phone );
			if ( strlen( $tel ) >= 8 ) {
				$contact .= ( '' !== $contact ? ' · ' : '' ) . '<a href="tel:' . esc_attr( $tel ) . '">' . esc_html( $phone ) . '</a>';
			}
		}
		$links = '';
		foreach ( $seller['links'] as $l ) {
			$links .= '<li><a href="' . esc_url( $l['url'] ) . '">' . esc_html( $l['title'] ) . '</a></li>';
		}
		$who = '<div class="m360seller"><h3 class="faq__h">' . esc_html__( 'Who you are buying from', 'theme2exsel' ) . '</h3><p>' . implode( '<br>', array_map( 'esc_html', $lines ) ) . ( '' !== $contact ? '<br>' . $contact : '' ) . '</p>' . ( '' !== $links ? '<ul class="m360seller__links">' . $links . '</ul>' : '' ) . '</div>';
	}
	if ( '' !== $maker || '' !== $ours || '' !== $who ) {
		$out['care'] = theme2exsel_pdp_section( 'care', esc_html__( 'Warranty, returns and support', 'theme2exsel' ), $maker . $ours . $who, esc_html__( 'Our terms restate the clause they cite; the full text is on the linked page.', 'theme2exsel' ) );
	}

	$sec = theme2exsel_m360_table( theme2exsel_m360_rows( $data['security'] ?? array() ), __( 'Security updates and support life', 'theme2exsel' ) );
	if ( '' !== $sec ) {
		$out['security'] = theme2exsel_pdp_section( 'security', esc_html__( 'Security and support life', 'theme2exsel' ), $sec, esc_html__( 'How long the manufacturer supports this product and, for connected products, its security updates and how to report a vulnerability.', 'theme2exsel' ) );
	}
	$lic = theme2exsel_m360_table( theme2exsel_m360_rows( $data['licence'] ?? array() ), __( 'Licence and delivery', 'theme2exsel' ) );
	if ( '' !== $lic ) {
		$out['licence'] = theme2exsel_pdp_section( 'licence', esc_html__( 'Licence and delivery', 'theme2exsel' ), $lic );
	}

	// How we rank products: true of every page, from the theme's own sort rules (founder 2026-11-08: no reviews line).
	$rank = '<ul class="m360trust">'
		. '<li>' . esc_html__( 'Product lists use the store’s own catalogue order by default, and can also be sorted by newest.', 'theme2exsel' ) . '</li>'
		. '<li>' . esc_html__( 'No list is ordered by sales or popularity.', 'theme2exsel' ) . '</li>'
		. '<li>' . esc_html__( 'Similar products are chosen by category and brand, not by sales.', 'theme2exsel' ) . '</li>'
		. '</ul>';
	$out['trust'] = theme2exsel_pdp_section( 'trust', esc_html__( 'How we rank products', 'theme2exsel' ), $rank );
	return $out;
}

/**
 * The staff-only Media-360 panel: every contract field with its value or the reason it has none.
 * Rendered only for users who can edit products, and the response is marked uncacheable.
 *
 * @param WC_Product $product Product.
 * @return string HTML, '' for everyone else.
 */
function theme2exsel_m360_staff_panel( $product ) {
	if ( ! is_user_logged_in() || ! current_user_can( 'edit_products' ) ) {
		return '';
	}
	// Belt and braces: the uncacheable response is set early by theme2exsel_m360_staff_nocache(); repeat the LiteSpeed
	// exclusion here in case the template is rendered outside template_redirect.
	do_action( 'litespeed_control_set_nocache', 'theme2exsel staff 360 panel' ); // phpcs:ignore WordPress.NamingConventions.PrefixAllGlobals.NonPrefixedHooknameFound -- LiteSpeed's own hook.
	$raw  = theme2exsel_m360_str( get_post_meta( $product->get_id(), '_t2x_m360_staff', true ) );
	$data = '' !== $raw ? json_decode( $raw, true ) : null;
	if ( ! is_array( $data ) || empty( $data['dims'] ) ) {
		return '<aside class="m360staff" aria-label="' . esc_attr__( 'Staff only: Media-360 data', 'theme2exsel' ) . '"><h2>' . esc_html__( 'Staff only: Media-360 data', 'theme2exsel' ) . '</h2><p>' . esc_html__( 'No 360 record has been written for this product.', 'theme2exsel' ) . '</p></aside>';
	}
	$c    = (array) ( $data['counts'] ?? array() );
	$head = sprintf(
		/* translators: 1: fields, 2: with a value, 3: read time */
		__( '%1$d contract fields, %2$d with a value. Read %3$s.', 'theme2exsel' ),
		(int) ( $c['fields'] ?? 0 ),
		(int) ( $c['with_value'] ?? 0 ),
		theme2exsel_m360_str( $data['read_utc'] ?? '' )
	);
	$body = '';
	foreach ( is_array( $data['dims'] ) ? $data['dims'] : array() as $dim ) {
		if ( ! is_array( $dim ) ) {
			continue;
		}
		$rows  = '';
		$held  = 0;
		$count = 0;
		foreach ( is_array( $dim['rows'] ?? null ) ? $dim['rows'] : array() as $r ) {
			if ( ! is_array( $r ) ) {
				continue;
			}
			++$count;
			$value = theme2exsel_m360_str( $r['value'] ?? '' );
			$has   = '' !== $value;
			$held += $has ? 1 : 0;
			$rows .= '<tr class="' . ( $has ? 'is-v' : 'is-n' ) . '"><th scope="row">' . esc_html( theme2exsel_m360_str( $r['el'] ?? '' ) ) . '<small>' . esc_html( theme2exsel_m360_str( $r['sub'] ?? '' ) ) . '</small></th>'
				. '<td>' . esc_html( $has ? $value : theme2exsel_m360_str( $r['reason'] ?? '' ) ) . '</td>'
				. '<td>' . esc_html( theme2exsel_m360_str( $r['source'] ?? '' ) ) . '</td>'
				. '<td>' . esc_html( theme2exsel_m360_str( $r['tier'] ?? '' ) ) . '</td>'
				. '<td>' . esc_html( theme2exsel_m360_str( $r['place'] ?? '' ) ) . '</td></tr>';
		}
		/* translators: 1: dimension, 2: fields, 3: with a value */
		$sum   = sprintf( __( '%1$s: %2$d fields, %3$d with a value', 'theme2exsel' ), theme2exsel_m360_str( $dim['name'] ?? '' ), $count, $held );
		$body .= '<details><summary>' . esc_html( $sum ) . '</summary><div class="spec__wrap"><table><thead><tr><th scope="col">' . esc_html__( 'Field', 'theme2exsel' ) . '</th><th scope="col">' . esc_html__( 'Value, or why there is none', 'theme2exsel' ) . '</th><th scope="col">' . esc_html__( 'Source', 'theme2exsel' ) . '</th><th scope="col">' . esc_html__( 'Tier', 'theme2exsel' ) . '</th><th scope="col">' . esc_html__( 'Shown in', 'theme2exsel' ) . '</th></tr></thead><tbody>' . $rows . '</tbody></table></div></details>';
	}
	$market = '';
	foreach ( is_array( $data['marketplace'] ?? null ) ? $data['marketplace'] : array() as $m ) {
		if ( ! is_array( $m ) ) {
			continue;
		}
		$market .= '<tr><th scope="row">' . esc_html( theme2exsel_m360_str( $m['label'] ?? '' ) ) . '</th><td>' . esc_html( theme2exsel_m360_str( $m['value'] ?? '' ) ) . '</td><td>' . esc_html( theme2exsel_m360_str( $m['source'] ?? '' ) ) . '</td></tr>';
	}
	if ( '' !== $market ) {
		$body .= '<details><summary>' . esc_html__( 'Marketplace listing facts (seller-entered, unverified, never shown to buyers)', 'theme2exsel' ) . '</summary><div class="spec__wrap"><table><tbody>' . $market . '</tbody></table></div></details>';
	}
	return '<aside class="m360staff" id="staff-360" aria-labelledby="staff-360-h"><h2 id="staff-360-h">' . esc_html__( 'Staff only: Media-360 data', 'theme2exsel' ) . '</h2>'
		. '<p class="m360staff__lead">' . esc_html__( 'Visible only to signed-in staff who can edit products. Buyers and search engines never receive this panel.', 'theme2exsel' ) . ' ' . esc_html( $head ) . '</p>'
		. $body . '</aside>';
}
