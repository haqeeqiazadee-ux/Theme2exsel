<?php
/**
 * Plugin Name: Envision SEO and AI search
 * Description: Applies the theme2exsel search, AI search and crawler rules on envision-connect.com while Yoast SEO is active,
 *              and adds the buying-intent search work from the Envision Connect growth strategy v2 (section 4).
 *
 * What it does:
 *  - One JSON-LD graph per page. Yoast's graph is switched off and the theme's graph stays. The theme's Organization node
 *    gains the company facts already published on the legal pages: legal name, address, phones, VAT and KvK numbers, logo.
 *    WebPage nodes gain the page's meta description, and the trade FAQ page gains a FAQPage built from the same answers it shows.
 *  - Titles and meta descriptions for the home page, the pages, departments and brands. Yoast's templates left these
 *    empty or as "X Archives". Product titles and descriptions stay Yoast's, except where the supplier import left none,
 *    one over 70 characters, or the import boilerplate ("fast delivery, volume discounts on 5+", "Bulk B2B EU"): those get a
 *    factual line built from the product name, part number and minimum order (2026-11-25).
 *  - Product nodes gain the GTIN from the identity stamp (envision_gtin14, check digit verified) when the theme found none,
 *    and the minimum order quantity as a PropertyValue, so search and AI assistants can read both.
 *  - noindex,follow on thank-you, order tracking, order-received, sort/filter/price variants and add-to-cart URLs.
 *  - Sitemap: drops the basket, checkout, account, thank-you, tracking and /home/ alias pages, and the departments and
 *    brands that belong to an inactive Polylang language (they print the English URL and duplicate it).
 *  - robots.txt: one group that names the search and AI search crawlers and carries the same commerce/filter rules,
 *    pointing at Yoast's sitemap index only.
 *  - hreflang: self-referencing en + x-default while the page has no published translation in an active language
 *    (only the page's own URL, so it never points at the /de/ or /fr/ addresses envision-store-fixes.php removed).
 *  - IndexNow (Bing, Copilot and the engines that share it): pings changed product and page URLs, at most once a day per URL.
 *  - First-touch source (landing page, referrer host, utm) on website enquiries, so AI-assistant referrals can be counted.
 *    Marketing consent only (Exsel Consent): the cookie is never set, read or kept without it, and nothing runs when
 *    Exsel Consent is missing.
 *  - [envision_trade_faq]: the trade FAQ, every answer taken from the published Terms of Sale and Returns policy.
 *  - 2026-11-29 (SEO, AIO and GEO plan S2): internal search results are noindex,follow; /shop/ gets a title and description;
 *    department and brand titles stay within 65 characters; the Organization node is typed OnlineStore and carries the KvK
 *    number as iso6523Code (ICD 0106); a Product node with no description gets the factual product line; a priced Offer's
 *    unit price states the minimum order as eligibleQuantity; site-verification metas for Search Console and Bing
 *    Webmaster Tools print from the option envision_seo_verify (no token is kept in code).
 *  - 2026-11-30 (UPI migration M14): once a listing has been read from UPI (scripts/seo/envision_upi_gtin), its Product node
 *    publishes only the GTIN UPI holds for it, or no GTIN when UPI gives none; the theme's and the stamp's barcodes no longer
 *    apply to it. Listings not read yet keep the behaviour above, except that a stamp GTIN-8 now prints as gtin8 (was a
 *    zero-padded gtin12) and an all-zero stamp prints nothing.
 *  - 2026-12-02 (board B24, claims the Terms do not back): a stored product description that promises returns, delivery,
 *    prices or markets the Terms of Sale do not (365-day returns, free delivery over EUR 50, fast EU dispatch, EU-wide,
 *    fixed volume discounts) is replaced by the factual line, and its delivery sentence now says it delivers across the whole
 *    UK and the Netherlands (Terms 6.2 as amended on 2 Dec 2026, rulings R21). The hidden FAQPage on every product page (Code Snippets #55, which promised EU-wide
 *    shipping and reverse-charge VAT) is retired: ec_emit_product_schema is defined here first and prints nothing, because its
 *    answers were never visible on the page. scripts/t2x_envision/page_gate/claims.py is the matching page-gate check (C01).
 *  - 2026-12-02 (R20, IT-only store): a department or brand page with no published product in or below it is noindex,follow
 *    (the non-IT products went private); the sitemaps already leave empty terms out, and the delivery FAQ says that orders for
 *    Northern Ireland, BFPO and the Netherlands are confirmed by quote.
 *  - 2026-12-02 (S11): a quote-only product page (no offer, review or rating) prints its node as Thing with identifier
 *    PropertyValues instead of an invalid Product; priced pages are unchanged. No placeholder price, rating or review.
 *  - 2026-12-02 (hubs): the printed buying guide also covers brand pages (term description, same gate), heading "<Brand> for trade buyers".
 *  - Store indexing (multi-store), option envision_seo_indexing: index, noindex or canonical (to envision-connect.com, same
 *    path, never with noindex). Unset: envision-connect.com is unchanged; any other host is noindex,follow.
 *
 * @package envision-connect
 */

defined( 'ABSPATH' ) || exit;

const ENVISION_SEO_SITE      = 'Envision Connect';
const ENVISION_SEO_INDEXNOW  = 'https://api.indexnow.org/indexnow';
const ENVISION_SEO_FT_COOKIE = 'envision_ft';
const ENVISION_SEO_PRIMARY   = 'https://envision-connect.com';

/** Published company facts (Terms of Sale header, Returns policy section 8, Request a Quote page). */
function envision_seo_company() {
	return array(
		'legalName' => 'Envision Connect BV',
		'street'    => 'Campus Seven Cities, Lange Kleiweg 62 B',
		'postal'    => '2288 GK',                  // Merchant Center business address (Master 2026-12-02)
		'locality'  => 'Rijswijk',
		'country'   => 'NL',
		'email'     => 'sales@envision-connect.com',
		'phone_uk'  => '+442046467221',            // E.164, used in the JSON-LD telephone fields; the printed form is envision_uk_phone_shown().
		'phone_uk_shown' => function_exists( 'envision_uk_phone_shown' ) ? envision_uk_phone_shown() : '+442046467221', // printed form
		'phone_nl'  => '+31 970 065 481 45',
		'vat_nl'    => 'NL869541894B01',
		'vat_uk'    => 'GB526156202',
		'kvk'       => '42063966',
		'founded'   => '2026',                       // founder 2026-12-02
	);
}

/** Page IDs by path, cached for the request. */
function envision_seo_page_id( $path ) {
	static $ids = array();
	if ( ! array_key_exists( $path, $ids ) ) {
		$page         = get_page_by_path( $path );
		$ids[ $path ] = $page ? (int) $page->ID : 0;
	}
	return $ids[ $path ];
}

/** The page slug for the current singular page, else ''. */
function envision_seo_current_slug() {
	if ( ! is_page() ) {
		return '';
	}
	$post = get_queried_object();
	return ( $post instanceof WP_Post ) ? (string) $post->post_name : '';
}

/**
 * Trim to a meta-description length at a word boundary.
 *
 * Tags are stripped BEFORE entities are decoded, so a literal "<" the text carries as "&lt;" (a name such as
 * "Patch cable <1m Cat6") is kept, not mistaken for the start of a tag (Codex backlog R2-01). The cut falls on a word
 * boundary unless that would throw away more than half the allowance (a very long first word); it never leaves an
 * unclosed "(" fragment at the end (R2-02).
 */
function envision_seo_trim( $text, $max = 155 ) {
	$text = trim( preg_replace( '/\s+/', ' ', html_entity_decode( wp_strip_all_tags( (string) $text ), ENT_QUOTES, 'UTF-8' ) ) );
	if ( mb_strlen( $text ) <= $max ) {
		return $text;
	}
	$cut = mb_substr( $text, 0, $max - 1 );
	$sp  = mb_strrpos( $cut, ' ' );
	if ( $sp && $sp >= (int) floor( $max / 2 ) ) {
		$cut = mb_substr( $cut, 0, $sp );
	}
	$open = mb_strrpos( $cut, '(' );
	if ( false !== $open && $open > 0 && mb_substr_count( $cut, '(' ) > mb_substr_count( $cut, ')' ) ) {
		$cut = mb_substr( $cut, 0, $open );   // an unclosed "(" and what follows it is dropped.
	}
	return rtrim( $cut, ' ,;:-' ) . '…';
}

/** A term's display name. */
function envision_seo_term_name( $term ) {
	return trim( html_entity_decode( (string) $term->name, ENT_QUOTES, 'UTF-8' ) );
}

/** True on the WooCommerce shop archive (/shop/). */
function envision_seo_is_shop() {
	return function_exists( 'is_shop' ) && is_shop();
}

const ENVISION_SEO_TITLE_MAX = 65;

/**
 * The first candidate title that fits in ENVISION_SEO_TITLE_MAX characters. When none fits, the bare name is cut at a word
 * boundary so that name + pagination stay within the cap.
 */
function envision_seo_fit_title( array $candidates, $name, $page ) {
	foreach ( $candidates as $c ) {
		if ( mb_strlen( $c ) <= ENVISION_SEO_TITLE_MAX ) {
			return $c;
		}
	}
	return envision_seo_trim( $name, ENVISION_SEO_TITLE_MAX - mb_strlen( $page ) ) . $page;
}

/* ---------------------------------------------------------------- titles and descriptions */

/** Hand-written descriptions for the site's own pages (visible facts only). */
function envision_seo_page_descriptions() {
	$d = array(
		'about-us'                     => 'Envision Connect BV sources IT hardware for resellers, MSPs and businesses: components, memory, storage, networking, monitors and printers. Rijswijk, NL.',
		'contact-us'                   => 'Contact Envision Connect trade sales: UK ' . ( function_exists( 'envision_uk_phone_shown' ) ? envision_uk_phone_shown() : '+442046467221' ) . ', NL +31 970 065 481 45, sales@envision-connect.com. Send part numbers and quantities for a quote.',
		'faqs'                         => 'Trade buying questions answered: ex-VAT GBP pricing, prices on request, single units and MOQs, delivery across the whole UK and the Netherlands, returns, RMA and warranty.',
		'how-trade-buying-works'       => 'How to buy IT hardware on trade terms from Envision Connect: find the part, request a written quote with price, availability and lead time, then order.',
		'trade-enquiry'                => 'Send a trade enquiry: part numbers or a parts list with quantities. We reply in writing with trade price, availability and lead time for your destination.',
		'request-quote'                => 'Contact Envision Connect trade sales for a custom quote on IT hardware: servers, networking, memory, storage, components and printers. UK and NL offices.',
		'brands'                       => 'IT hardware brands supplied to trade buyers by Envision Connect, including HPE, Dell, IBM, HP, Lenovo, Canon and Epson. Open a brand to see its range.',
		'delivery'                     => 'Envision Connect delivers across the whole UK and the Netherlands. UK mainland delivery is included in shown trade prices; remote postcodes may pay a supplement.',
		'returns-policy'               => 'Envision Connect returns and RMA policy for business buyers: faulty, dead-on-arrival and wrongly supplied goods, warranty and how to request an RMA.',
		'terms-and-conditions-of-sale' => 'Terms and Conditions of Sale of Envision Connect BV for business customers: prices in GBP ex VAT, quotations, payment, delivery, returns and warranty.',
		'privacy-policy'               => 'How Envision Connect BV collects, uses and protects personal data of trade customers and website visitors, and how to exercise your data protection rights.',
	);
	if ( function_exists( 'envision_consumer_terms_description' ) ) {
		foreach ( array( 'terms-and-conditions-of-sale', 'returns-policy', 'faqs' ) as $slug ) {
			$d[ $slug ] = envision_consumer_terms_description( $slug, $d[ $slug ] ); // R48: amended Terms live.
		}
	}
	return $d;
}

/** Top brands in a department, by product count among its first products (cached a day). */
function envision_seo_term_brands( $term, $limit = 3 ) {
	$key = 'envision_seo_tb_' . $term->term_id;
	$hit = get_transient( $key );
	if ( is_array( $hit ) ) {
		return $hit;
	}
	$ids   = get_posts( array( 'post_type' => 'product', 'post_status' => 'publish', 'posts_per_page' => 200, 'fields' => 'ids', 'no_found_rows' => true, 'tax_query' => array( array( 'taxonomy' => $term->taxonomy, 'terms' => $term->term_id ) ) ) ); // phpcs:ignore WordPress.DB.SlowDBQuery.slow_db_query_tax_query
	$count = array();
	foreach ( $ids as $id ) {
		$names = wp_get_post_terms( $id, 'product_brand', array( 'fields' => 'names' ) );
		if ( is_wp_error( $names ) ) {
			continue;
		}
		foreach ( $names as $name ) {
			$name           = html_entity_decode( $name, ENT_QUOTES, 'UTF-8' );
			$count[ $name ] = ( $count[ $name ] ?? 0 ) + 1;
		}
	}
	arsort( $count );
	$top = array_slice( array_keys( $count ), 0, $limit );
	set_transient( $key, $top, DAY_IN_SECONDS );
	return $top;
}

/** The description for the current view, or '' to leave Yoast's. */
function envision_seo_description() {
	if ( is_front_page() ) {
		return 'Envision Connect is a trade IT hardware supplier for MSPs, IT resellers and business buyers: servers, networking, memory, storage and printers. UK and NL sales.';
	}
	if ( is_page() ) {
		$map  = envision_seo_page_descriptions();
		$slug = envision_seo_current_slug();
		return isset( $map[ $slug ] ) ? $map[ $slug ] : '';
	}
	if ( function_exists( 'is_product' ) && is_product() ) {
		return envision_seo_product_description( wc_get_product( get_queried_object_id() ) );
	}
	if ( envision_seo_is_shop() ) {
		$num = envision_seo_public_product_count();
		return envision_seo_trim( sprintf( 'All %s IT hardware products for trade buyers: servers, networking, memory, storage, components and printers. Search by part number for a trade quote.', number_format_i18n( $num ) ) );
	}
	if ( is_tax( 'product_cat' ) || is_tax( 'product_brand' ) ) {
		$term = get_queried_object();
		if ( ! $term instanceof WP_Term ) {
			return '';
		}
		$name = envision_seo_term_name( $term );
		// WooCommerce keeps a department's total including its sub-departments in term meta; term->count is direct only.
		$num   = max( (int) $term->count, (int) get_term_meta( $term->term_id, 'product_count_' . $term->taxonomy, true ) );
		$count = $num > 0 ? number_format_i18n( $num ) . ' products' : 'products';
		if ( 'product_brand' === $term->taxonomy ) {
			$text = sprintf( '%1$s for trade buyers: %2$s at Envision Connect. Send part numbers and quantities for trade price, availability and lead time.', $name, $count );
		} else {
			$brands = envision_seo_term_brands( $term );
			$from   = $brands ? ' from ' . implode( ', ', $brands ) : '';
			$text   = sprintf( '%1$s for trade buyers: %2$s%3$s. Send part numbers and quantities for trade price, availability and lead time.', $name, $count, $from );
		}
		return envision_seo_trim( $text );
	}
	return '';
}

add_filter( 'wpseo_metadesc', 'envision_seo_filter_desc', 20 );
add_filter( 'wpseo_opengraph_desc', 'envision_seo_filter_desc', 20 );
add_filter( 'wpseo_twitter_description', 'envision_seo_filter_desc', 20 );
/**
 * Fill an empty description; keep any description Yoast already has (products, edited pages). The home page, departments
 * and brands always get ours: for terms Yoast falls back to the whole term description, which is the long buying guide.
 */
function envision_seo_filter_desc( $desc ) {
	$own = is_front_page() || is_tax( 'product_cat' ) || is_tax( 'product_brand' ) || envision_seo_is_shop();
	if ( function_exists( 'is_product' ) && is_product() && envision_seo_import_boilerplate( $desc ) ) {
		$own = true;
	}
	if ( '' !== trim( (string) $desc ) && ! $own ) {
		return $desc;
	}
	$mine = envision_seo_description();
	return '' !== $mine ? $mine : $desc;
}

/** The title for the current view, or '' to leave Yoast's. */
function envision_seo_title() {
	$paged = max( 1, (int) get_query_var( 'paged' ) );
	$page  = $paged > 1 ? ' – Page ' . $paged : '';
	if ( is_front_page() ) {
		return 'Trade IT Hardware Supplier – UK & Netherlands | ' . ENVISION_SEO_SITE;
	}
	if ( is_tax( 'product_cat' ) || is_tax( 'product_brand' ) ) {
		$term = get_queried_object();
		if ( ! $term instanceof WP_Term ) {
			return '';
		}
		$name = envision_seo_term_name( $term );
		if ( 'product_brand' === $term->taxonomy ) {
			return envision_seo_fit_title( array(
				$name . ' IT Hardware' . $page . ' | Trade Supplier | ' . ENVISION_SEO_SITE,
				$name . ' IT Hardware' . $page . ' | ' . ENVISION_SEO_SITE,
				$name . $page . ' | ' . ENVISION_SEO_SITE,
			), $name, $page );
		}
		return envision_seo_fit_title( array(
			$name . $page . ' | Trade IT Hardware Supplier | ' . ENVISION_SEO_SITE,
			$name . $page . ' | Trade Supplier | ' . ENVISION_SEO_SITE,
			$name . $page . ' | ' . ENVISION_SEO_SITE,
		), $name, $page );
	}
	if ( envision_seo_is_shop() ) {
		return 'All IT Hardware Products' . $page . ' | Trade Supplier | ' . ENVISION_SEO_SITE;
	}
	return '';
}

add_filter( 'wpseo_title', 'envision_seo_filter_title', 20 );
add_filter( 'wpseo_opengraph_title', 'envision_seo_filter_title', 20 );
add_filter( 'wpseo_twitter_title', 'envision_seo_filter_title', 20 );
/** Replace "Home - Envision Connect" and "X Archives - Envision Connect". */
function envision_seo_filter_title( $title ) {
	if ( function_exists( 'is_product' ) && is_product() ) {
		$plain = trim( html_entity_decode( wp_strip_all_tags( (string) $title ), ENT_QUOTES, 'UTF-8' ) );
		if ( '' !== $plain && mb_strlen( $plain ) <= 70 && ! envision_seo_import_boilerplate( $plain ) ) {
			return $title;
		}
		$mine = envision_seo_product_title( wc_get_product( get_queried_object_id() ) );
		return '' !== $mine ? $mine : $title;
	}
	$mine = envision_seo_title();
	return '' !== $mine ? $mine : $title;
}

/* ---------------------------------------------------------------- products (2026-11-25) */

/** True for supplier-import boilerplate that claims what the store does not offer or names the wrong market. */
function envision_seo_import_boilerplate( $text ) {
	return envision_seo_has_unbacked_claim( $text );
}

/**
 * Promises the Terms of Sale do not back (board B24): returns windows and free returns (Terms 7), free or fast delivery and
 * EU-wide shipping (Terms 6.1, 6.2), fixed volume discounts and price claims (Terms 3.1, 3.3), reverse-charge VAT (Terms 4.3),
 * EU-only business supply (Terms 4.1), reviews the store does not publish. The list is generated from
 * scripts/t2x_envision/page_gate/claims.py (RULES) and tests/t2x_envision/test_claims.py fails if the two ever differ.
 */
function envision_seo_unbacked_claim_patterns() {
	return array(
		'~\b\d+[- ]?days?\b[^.]{0,40}\breturns?\b|\breturns?\b[^.]{0,40}\b\d+[- ]?days?\b~i',
		'~\bfree returns?\b|\bmoney[- ]?back\b|\bhassle[- ]?free\s+(?:returns?|refunds?|exchanges?)\b|\bno[- ]?quibble\b|\bfull refund\b~i',
		'~\bfree\s+(?:uk\s+|eu\s+|express\s+|standard\s+)?(?:delivery|shipping|dispatch)\b~i',
		'~\b(?:fast|quick|rapid|express|speedy|next[- ]day|same[- ]day|overnight)\s+(?:(?:uk|eu|european)\s+)?(?:delivery|dispatch|shipping)\b|\bfast\s+(?:and\s+\w+\s+)?(?:delivery|dispatch)\b~i',
		'~\b(?:ships?|shipped|shipments?|shipping|deliver(?:y|ies|s|ing|ed)?|dispatch(?:ed|es)?)\s+(?:\w+\s+){0,2}(?:to|across|throughout)\s+(?:the\s+)?(?:eu\b|europe|european union|worldwide|international)|\beu[- ]wide\b|\beurope[- ]wide\b|\bpan[- ]european\b|\bworldwide\s+(?:delivery|shipping|dispatch)\b~i',
		'~\b(?:(?:ships?(?!\s+with\b)|shipped|shipments?|shipping|dispatch(?:ed|es)?|we\s+suppl(?:y|ies)|suppl(?:y|ies|ying)\s+(?:to|across|throughout)|serves?|serving)\b[^.!?\n<>]{0,90}?|deliver(?:y|ies|s|ing|ed)?\b(?:\s+(?:[^\s.!?<>]+\s+){0,3}?(?:to|across|throughout|in|into|within|for)\b[^.!?\n<>]{0,90}?|\s+(?:[^\s.!?<>]+\s+){0,2}))(?<!northern )\b(?:south georgia & south sandwich islands|british indian ocean territory|french southern territories|saint vincent & grenadines|st\. vincent & grenadines|central african republic|heard & mcdonald islands|northern mariana islands|palestinian territories|saint pierre & miquelon|st vincent & grenadines|u\.s\. outlying islands|british virgin islands|st\. pierre & miquelon|turks & caicos islands|caribbean netherlands|cocos keeling islands|u\.s\. virgin islands|bosnia & herzegovina|st pierre & miquelon|svalbard & jan mayen|united arab emirates|congo - brazzaville|hong kong sar china|saint kitts & nevis|sao tome & principe|dominican republic|st\. kitts & nevis|antigua & barbuda|clipperton island|equatorial guinea|trinidad & tobago|ascension island|christmas island|congo - kinshasa|falkland islands|french polynesia|marshall islands|papua new guinea|pitcairn islands|saint barthelemy|st kitts & nevis|tristan da cunha|ceuta & melilla|macao sar china|north macedonia|solomon islands|st\. barthelemy|wallis & futuna|american samoa|canary islands|cayman islands|cote d.?ivoire|norfolk island|western sahara|aland islands|bouvet island|cocos islands|faroe islands|french guiana|guinea-bissau|liechtenstein|myanmar burma|new caledonia|st barthelemy|united states|burkina faso|cook islands|diego garcia|saint helena|saint martin|saudi arabia|sierra leone|sint maarten|south africa|turkmenistan|vatican city|afghanistan|el salvador|isle of man|new zealand|north korea|philippines|puerto rico|saint lucia|south korea|south sudan|st\. helena|st\. martin|switzerland|timor-leste|antarctica|azerbaijan|bangladesh|cape verde|costa rica|guadeloupe|kazakhstan|kyrgyzstan|luxembourg|madagascar|martinique|mauritania|micronesia|montenegro|montserrat|mozambique|san marino|seychelles|st\. lucia|tajikistan|uzbekistan|argentina|australia|gibraltar|greenland|guatemala|hong kong|indonesia|lithuania|mauritius|nicaragua|singapore|sri lanka|st helena|st martin|venezuela|anguilla|barbados|botswana|bulgaria|cambodia|cameroon|colombia|djibouti|dominica|eswatini|ethiopia|guernsey|honduras|kiribati|malaysia|maldives|mongolia|pakistan|paraguay|portugal|slovakia|slovenia|st lucia|suriname|tanzania|thailand|zimbabwe|albania|algeria|andorra|armenia|austria|bahamas|bahrain|belarus|belgium|bermuda|bolivia|burundi|comoros|croatia|curacao|czechia|denmark|ecuador|eritrea|estonia|finland|georgia|germany|grenada|hungary|iceland|ireland|jamaica|keeling|lebanon|lesotho|liberia|mayotte|moldova|morocco|myanmar|namibia|nigeria|reunion|romania|senegal|somalia|tokelau|tunisia|turkiye|ukraine|uruguay|vanuatu|vietnam|angola|belize|bhutan|brazil|brunei|canada|cyprus|france|gambia|greece|guinea|guyana|israel|jersey|jordan|kosovo|kuwait|latvia|malawi|mexico|monaco|norway|panama|poland|russia|rwanda|serbia|sweden|taiwan|tuvalu|uganda|zambia|aruba|benin|burma|chile|china|congo|egypt|gabon|ghana|haiti|india|italy|japan|kenya|libya|macao|malta|nauru|nepal|niger|palau|qatar|samoa|spain|sudan|syria|tonga|yemen|chad|cuba|fiji|guam|iran|iraq|laos|mali|niue|oman|peru|sark|togo|c.{1,2}te d.{1,3}ivoire|cura.{1,2}ao|r.{1,2}union|s.{1,2}o tom.{1,2}|saint barth.{1,2}lemy|st\.? barth.{1,2}lemy|.{1,2}land islands|t.{1,2}rkiye|(?<!for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)|(?<=for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)(?![^.!?\n<>]{0,60}quot)|abroad|czech|usa|uae|u\.s|america|americas|asia|africa|middle east|scandinavia|nordics?|benelux|emea|apac|mainland europe|burma|ivory coast|macau|turkiye|bosnia|trinidad|vatican|palestine|russia|south korea|north korea|south africa|the gambia|swaziland|east timor|cape verde|republic of ireland|eire|overseas|cross[- ]border|global(?:ly)?|world[- ]?wide|internationally|anywhere|all over (?:the )?world|rest of (?:the )?(?:world|eu|europe)|europe|european union|eu)\b~i',
		'~\b(?:deliver(?:y|ies|s|ing|ed)?|ships?|shipped|shipments?|shipping|dispatch(?:ed|es)?|we\s+suppl(?:y|ies)|suppl(?:y|ies|ying)\s+(?:to|across|throughout)|serves?|serving)\b[^.!?\n<>]{0,90}?(?:\b(?:(?:to|in|across|throughout|within|for)\s+the\s+us|(?:to|in|across|throughout|within|for)\s+us-\w+|(?:to|in|across|throughout|within|for)\s+us\s+(?:\w+\s+){0,2}(?:customers?|clients?|businesses|business|buyers?|addresses|address|market|mainland|orders?|locations?|sites?|companies|company))|(?:,|&|/|\band\b|\bor\b|\b(?:to|in|across|throughout|within)\b)\s*(?:the\s+)?us(?=\s+(?:and|or|is|are|available|only|too|as\s+well)\b|\s*(?:[.,;:!?)/&]|$)))\b~i',
		'~\b(?:global|international|overseas|world[- ]?wide|cross[- ]border|multi[- ]?country|pan[- ]?european|european|eu|nationwide\s+and\s+international)\s+(?:\w+\s+)?(?:delivery|deliveries|shipping|shipments?|dispatch|fulfil+ment|logistics)\b~i',
		'~(?<!northern )\b(?:south georgia & south sandwich islands|british indian ocean territory|french southern territories|saint vincent & grenadines|st\. vincent & grenadines|central african republic|heard & mcdonald islands|northern mariana islands|palestinian territories|saint pierre & miquelon|st vincent & grenadines|u\.s\. outlying islands|british virgin islands|st\. pierre & miquelon|turks & caicos islands|caribbean netherlands|cocos keeling islands|u\.s\. virgin islands|bosnia & herzegovina|st pierre & miquelon|svalbard & jan mayen|united arab emirates|congo - brazzaville|hong kong sar china|saint kitts & nevis|sao tome & principe|dominican republic|st\. kitts & nevis|antigua & barbuda|clipperton island|equatorial guinea|trinidad & tobago|ascension island|christmas island|congo - kinshasa|falkland islands|french polynesia|marshall islands|papua new guinea|pitcairn islands|saint barthelemy|st kitts & nevis|tristan da cunha|ceuta & melilla|macao sar china|north macedonia|solomon islands|st\. barthelemy|wallis & futuna|american samoa|canary islands|cayman islands|cote d.?ivoire|norfolk island|western sahara|aland islands|bouvet island|cocos islands|faroe islands|french guiana|guinea-bissau|liechtenstein|myanmar burma|new caledonia|st barthelemy|united states|burkina faso|cook islands|diego garcia|saint helena|saint martin|saudi arabia|sierra leone|sint maarten|south africa|turkmenistan|vatican city|afghanistan|el salvador|isle of man|new zealand|north korea|philippines|puerto rico|saint lucia|south korea|south sudan|st\. helena|st\. martin|switzerland|timor-leste|antarctica|azerbaijan|bangladesh|cape verde|costa rica|guadeloupe|kazakhstan|kyrgyzstan|luxembourg|madagascar|martinique|mauritania|micronesia|montenegro|montserrat|mozambique|san marino|seychelles|st\. lucia|tajikistan|uzbekistan|argentina|australia|gibraltar|greenland|guatemala|hong kong|indonesia|lithuania|mauritius|nicaragua|singapore|sri lanka|st helena|st martin|venezuela|anguilla|barbados|botswana|bulgaria|cambodia|cameroon|colombia|djibouti|dominica|eswatini|ethiopia|guernsey|honduras|kiribati|malaysia|maldives|mongolia|pakistan|paraguay|portugal|slovakia|slovenia|st lucia|suriname|tanzania|thailand|zimbabwe|albania|algeria|andorra|armenia|austria|bahamas|bahrain|belarus|belgium|bermuda|bolivia|burundi|comoros|croatia|curacao|czechia|denmark|ecuador|eritrea|estonia|finland|georgia|germany|grenada|hungary|iceland|ireland|jamaica|keeling|lebanon|lesotho|liberia|mayotte|moldova|morocco|myanmar|namibia|nigeria|reunion|romania|senegal|somalia|tokelau|tunisia|turkiye|ukraine|uruguay|vanuatu|vietnam|angola|belize|bhutan|brazil|brunei|canada|cyprus|france|gambia|greece|guinea|guyana|israel|jersey|jordan|kosovo|kuwait|latvia|malawi|mexico|monaco|norway|panama|poland|russia|rwanda|serbia|sweden|taiwan|tuvalu|uganda|zambia|aruba|benin|burma|chile|china|congo|egypt|gabon|ghana|haiti|india|italy|japan|kenya|libya|macao|malta|nauru|nepal|niger|palau|qatar|samoa|spain|sudan|syria|tonga|yemen|chad|cuba|fiji|guam|iran|iraq|laos|mali|niue|oman|peru|sark|togo|c.{1,2}te d.{1,3}ivoire|cura.{1,2}ao|r.{1,2}union|s.{1,2}o tom.{1,2}|saint barth.{1,2}lemy|st\.? barth.{1,2}lemy|.{1,2}land islands|t.{1,2}rkiye|(?<!for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)|(?<=for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)(?![^.!?\n<>]{0,60}quot)|abroad|czech|usa|uae|u\.s|america|americas|asia|africa|middle east|scandinavia|nordics?|benelux|emea|apac|mainland europe|burma|ivory coast|macau|turkiye|bosnia|trinidad|vatican|palestine|russia|south korea|north korea|south africa|the gambia|swaziland|east timor|cape verde|republic of ireland|eire|overseas|cross[- ]border|global(?:ly)?|world[- ]?wide|internationally|anywhere|all over (?:the )?world|rest of (?:the )?(?:world|eu|europe)|europe|european union|eu)\b(?:\s*(?:,|and|&|or|/)\s*(?:south georgia & south sandwich islands|british indian ocean territory|french southern territories|saint vincent & grenadines|st\. vincent & grenadines|central african republic|heard & mcdonald islands|northern mariana islands|palestinian territories|saint pierre & miquelon|st vincent & grenadines|u\.s\. outlying islands|british virgin islands|st\. pierre & miquelon|turks & caicos islands|caribbean netherlands|cocos keeling islands|u\.s\. virgin islands|bosnia & herzegovina|st pierre & miquelon|svalbard & jan mayen|united arab emirates|congo - brazzaville|hong kong sar china|saint kitts & nevis|sao tome & principe|dominican republic|st\. kitts & nevis|antigua & barbuda|clipperton island|equatorial guinea|trinidad & tobago|ascension island|christmas island|congo - kinshasa|falkland islands|french polynesia|marshall islands|papua new guinea|pitcairn islands|saint barthelemy|st kitts & nevis|tristan da cunha|ceuta & melilla|macao sar china|north macedonia|solomon islands|st\. barthelemy|wallis & futuna|american samoa|canary islands|cayman islands|cote d.?ivoire|norfolk island|western sahara|aland islands|bouvet island|cocos islands|faroe islands|french guiana|guinea-bissau|liechtenstein|myanmar burma|new caledonia|st barthelemy|united states|burkina faso|cook islands|diego garcia|saint helena|saint martin|saudi arabia|sierra leone|sint maarten|south africa|turkmenistan|vatican city|afghanistan|el salvador|isle of man|new zealand|north korea|philippines|puerto rico|saint lucia|south korea|south sudan|st\. helena|st\. martin|switzerland|timor-leste|antarctica|azerbaijan|bangladesh|cape verde|costa rica|guadeloupe|kazakhstan|kyrgyzstan|luxembourg|madagascar|martinique|mauritania|micronesia|montenegro|montserrat|mozambique|san marino|seychelles|st\. lucia|tajikistan|uzbekistan|argentina|australia|gibraltar|greenland|guatemala|hong kong|indonesia|lithuania|mauritius|nicaragua|singapore|sri lanka|st helena|st martin|venezuela|anguilla|barbados|botswana|bulgaria|cambodia|cameroon|colombia|djibouti|dominica|eswatini|ethiopia|guernsey|honduras|kiribati|malaysia|maldives|mongolia|pakistan|paraguay|portugal|slovakia|slovenia|st lucia|suriname|tanzania|thailand|zimbabwe|albania|algeria|andorra|armenia|austria|bahamas|bahrain|belarus|belgium|bermuda|bolivia|burundi|comoros|croatia|curacao|czechia|denmark|ecuador|eritrea|estonia|finland|georgia|germany|grenada|hungary|iceland|ireland|jamaica|keeling|lebanon|lesotho|liberia|mayotte|moldova|morocco|myanmar|namibia|nigeria|reunion|romania|senegal|somalia|tokelau|tunisia|turkiye|ukraine|uruguay|vanuatu|vietnam|angola|belize|bhutan|brazil|brunei|canada|cyprus|france|gambia|greece|guinea|guyana|israel|jersey|jordan|kosovo|kuwait|latvia|malawi|mexico|monaco|norway|panama|poland|russia|rwanda|serbia|sweden|taiwan|tuvalu|uganda|zambia|aruba|benin|burma|chile|china|congo|egypt|gabon|ghana|haiti|india|italy|japan|kenya|libya|macao|malta|nauru|nepal|niger|palau|qatar|samoa|spain|sudan|syria|tonga|yemen|chad|cuba|fiji|guam|iran|iraq|laos|mali|niue|oman|peru|sark|togo|c.{1,2}te d.{1,3}ivoire|cura.{1,2}ao|r.{1,2}union|s.{1,2}o tom.{1,2}|saint barth.{1,2}lemy|st\.? barth.{1,2}lemy|.{1,2}land islands|t.{1,2}rkiye|(?<!for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)|(?<=for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)(?![^.!?\n<>]{0,60}quot)|abroad|czech|usa|uae|u\.s|america|americas|asia|africa|middle east|scandinavia|nordics?|benelux|emea|apac|mainland europe|burma|ivory coast|macau|turkiye|bosnia|trinidad|vatican|palestine|russia|south korea|north korea|south africa|the gambia|swaziland|east timor|cape verde|republic of ireland|eire|overseas|cross[- ]border|global(?:ly)?|world[- ]?wide|internationally|anywhere|all over (?:the )?world|rest of (?:the )?(?:world|eu|europe)|europe|european union|eu))*(?:\s*[:\-,;]\s*|\s+)(?:delivery|deliveries|delivers|shipping|shipments?|dispatch)\b~i',
		'~(?<!northern )(?<![/-])\b(?:south georgia & south sandwich islands|british indian ocean territory|french southern territories|saint vincent & grenadines|st\. vincent & grenadines|central african republic|heard & mcdonald islands|northern mariana islands|palestinian territories|saint pierre & miquelon|st vincent & grenadines|u\.s\. outlying islands|british virgin islands|st\. pierre & miquelon|turks & caicos islands|caribbean netherlands|cocos keeling islands|u\.s\. virgin islands|bosnia & herzegovina|st pierre & miquelon|svalbard & jan mayen|united arab emirates|congo - brazzaville|hong kong sar china|saint kitts & nevis|sao tome & principe|dominican republic|st\. kitts & nevis|antigua & barbuda|clipperton island|equatorial guinea|trinidad & tobago|ascension island|christmas island|congo - kinshasa|falkland islands|french polynesia|marshall islands|papua new guinea|pitcairn islands|saint barthelemy|st kitts & nevis|tristan da cunha|ceuta & melilla|macao sar china|north macedonia|solomon islands|st\. barthelemy|wallis & futuna|american samoa|canary islands|cayman islands|cote d.?ivoire|norfolk island|western sahara|aland islands|bouvet island|cocos islands|faroe islands|french guiana|guinea-bissau|liechtenstein|myanmar burma|new caledonia|st barthelemy|united states|burkina faso|cook islands|diego garcia|saint helena|saint martin|saudi arabia|sierra leone|sint maarten|south africa|turkmenistan|vatican city|afghanistan|el salvador|isle of man|new zealand|north korea|philippines|puerto rico|saint lucia|south korea|south sudan|st\. helena|st\. martin|switzerland|timor-leste|antarctica|azerbaijan|bangladesh|cape verde|costa rica|guadeloupe|kazakhstan|kyrgyzstan|luxembourg|madagascar|martinique|mauritania|micronesia|montenegro|montserrat|mozambique|san marino|seychelles|st\. lucia|tajikistan|uzbekistan|argentina|australia|gibraltar|greenland|guatemala|hong kong|indonesia|lithuania|mauritius|nicaragua|singapore|sri lanka|st helena|st martin|venezuela|anguilla|barbados|botswana|bulgaria|cambodia|cameroon|colombia|djibouti|dominica|eswatini|ethiopia|guernsey|honduras|kiribati|malaysia|maldives|mongolia|pakistan|paraguay|portugal|slovakia|slovenia|st lucia|suriname|tanzania|thailand|zimbabwe|albania|algeria|andorra|armenia|austria|bahamas|bahrain|belarus|belgium|bermuda|bolivia|burundi|comoros|croatia|curacao|czechia|denmark|ecuador|eritrea|estonia|finland|georgia|germany|grenada|hungary|iceland|ireland|jamaica|keeling|lebanon|lesotho|liberia|mayotte|moldova|morocco|myanmar|namibia|nigeria|reunion|romania|senegal|somalia|tokelau|tunisia|turkiye|ukraine|uruguay|vanuatu|vietnam|angola|belize|bhutan|brazil|brunei|canada|cyprus|france|gambia|greece|guinea|guyana|israel|jersey|jordan|kosovo|kuwait|latvia|malawi|mexico|monaco|norway|panama|poland|russia|rwanda|serbia|sweden|taiwan|tuvalu|uganda|zambia|aruba|benin|burma|chile|china|congo|egypt|gabon|ghana|haiti|india|italy|japan|kenya|libya|macao|malta|nauru|nepal|niger|palau|qatar|samoa|spain|sudan|syria|tonga|yemen|chad|cuba|fiji|guam|iran|iraq|laos|mali|niue|oman|peru|sark|togo|c.{1,2}te d.{1,3}ivoire|cura.{1,2}ao|r.{1,2}union|s.{1,2}o tom.{1,2}|saint barth.{1,2}lemy|st\.? barth.{1,2}lemy|.{1,2}land islands|t.{1,2}rkiye|(?<!for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)|(?<=for )(?:all|every|any|other|many|most|different|multiple|foreign|more|further)\s+(?:other\s+)?(?:countries|country)(?![^.!?\n<>]{0,60}quot)|abroad|czech|usa|uae|u\.s|america|americas|asia|africa|middle east|scandinavia|nordics?|benelux|emea|apac|mainland europe|burma|ivory coast|macau|turkiye|bosnia|trinidad|vatican|palestine|russia|south korea|north korea|south africa|the gambia|swaziland|east timor|cape verde|republic of ireland|eire|overseas|cross[- ]border|global(?:ly)?|world[- ]?wide|internationally|anywhere|all over (?:the )?world|rest of (?:the )?(?:world|eu|europe)|europe|european union|eu)\b[^.!?\n<>]{0,60}?\b(?:deliver(?:y|ies|s|ing|ed)?|ships?(?!\s+with\b)|shipped|shipments?|shipping|dispatch(?:ed|es)?)\b~i',
		'~(?:^|[.!?:;,(]\s*|\b(?:and|or)\s+)us\s*[:\-,;]?\s*(?:delivery|deliveries|delivers|shipping|shipments?|dispatch)\b~i',
		'~\b(?:deliver(?:ed|y)|dispatch(?:ed)?|ship(?:s|ped)?)\s+(?:within|in)\s+\d+|\b(?:guaranteed|guarantee[sd]?)\s+(?:next[- ]day\s+|same[- ]day\s+)?(?:delivery|dispatch|shipping|tomorrow|today)\b|\bdelivery\s+(?:is\s+)?guaranteed\b|\b(?:deliver(?:ed|y)?|dispatch(?:ed)?|ship(?:s|ped)?)\s+(?:\w+\s+){0,2}(?:tomorrow|today)\b~i',
		'~\bvolume discounts?\s+(?:on|from|at|of|over)\b|\btiered\s+(?:pricing|discounts?)\s+from\s+\d|-?\d+\s?%\s*(?:off|discount)\b|\b\d+\s?%\s*/\s*\d+\s?%|\bdiscounts?\s+(?:on|from|at)\s+\d+\s?\+|\bsave\s+(?:up\s+to\s+)?(?:\d+\s?%|(?:£|€|\$)\s?\d)|\b\d+\s?%\s*(?:saving|savings|cheaper|reduction)\b~i',
		'~\b(?:best|lowest|cheapest)\s+price\b|\bprice[- ]?match\b~i',
		'~reverse[- ]charge|VAT ID at checkout|0\s?%\s*VAT~i',
		'~\b(?:to|for|serving|supply(?:ing)?)\s+EU\s+(?:business(?:es)?|customers?|buyers?)\b|\bEU businesses\b~i',
		'~\b\d+\s?%\s+positive\b|\bpositive\s+feedbacks?\b~i'
	);
}

/** Wording the Terms themselves use (matched after the same normalisation as claims.py ALLOWED). */
function envision_seo_allowed_claim_phrases() {
	return array(
		'free delivery: the price includes delivery.',
		'volume discounts never exceed 10%',
		'reverse-charge validation is not used'
	);
}

/** True when the text carries a promise the Terms do not back. A regex error counts as a promise (fail closed). */
function envision_seo_has_unbacked_claim( $text ) {
	$t = strtolower( trim( preg_replace( '/\s+/', ' ', html_entity_decode( (string) $text, ENT_QUOTES, 'UTF-8' ) ) ) );
	foreach ( envision_seo_allowed_claim_phrases() as $phrase ) {
		$t = str_replace( $phrase, ' ', $t );
	}
	foreach ( envision_seo_unbacked_claim_patterns() as $rx ) {
		if ( 0 !== preg_match( $rx, $t ) ) {
			return true;
		}
	}
	return false;
}

/** The product's storefront name (display name when set, the gate-safe title otherwise). */
function envision_seo_product_name( $product ) {
	$name = function_exists( 'theme2exsel_product_title' ) ? theme2exsel_product_title( $product ) : $product->get_name();
	return trim( preg_replace( '/\s+/', ' ', html_entity_decode( wp_strip_all_tags( (string) $name ), ENT_QUOTES, 'UTF-8' ) ) );
}

/** The part number to show, when the name does not already carry it. */
function envision_seo_product_part( $product, $name ) {
	$sku = trim( (string) $product->get_sku() );
	if ( '' === $sku || mb_strlen( $sku ) > 24 || false !== mb_stripos( $name, $sku ) ) {
		return '';
	}
	return $sku;
}

/** The minimum order quantity (the checkout guard's figure, else ff_moq). */
function envision_seo_product_moq( $product ) {
	$id = $product->get_id();
	return function_exists( 'envision_guard_minimum_order' ) ? (int) envision_guard_minimum_order( $id ) : absint( get_post_meta( $id, 'ff_moq', true ) );
}

/** "<name> (<part>) | Trade | Envision Connect", the name cut at a word so the whole title stays within 65 characters. */
function envision_seo_product_title( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return '';
	}
	$name   = envision_seo_product_name( $product );
	$part   = envision_seo_product_part( $product, $name );
	$suffix = ( '' !== $part ? ' (' . $part . ')' : '' ) . ' | Trade | ' . ENVISION_SEO_SITE;
	if ( 65 - mb_strlen( $suffix ) < 20 ) {
		// A long part number would leave too little of the name; the name matters more, so the part is left out.
		$suffix = ' | Trade | ' . ENVISION_SEO_SITE;
	}
	$room = 65 - mb_strlen( $suffix );
	if ( mb_strlen( $name ) > $room ) {
		$cut  = mb_substr( $name, 0, $room );
		$sp   = mb_strrpos( $cut, ' ' );
		$name = rtrim( $sp ? mb_substr( $cut, 0, $sp ) : $cut, ' ,;:-(/' );
	}
	return $name . $suffix;
}

/** A factual description: name, part number, minimum order, how to buy, where we deliver. No price, stock or speed claims. */
function envision_seo_product_description( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return '';
	}
	$name = envision_seo_product_name( $product );
	$part = envision_seo_product_part( $product, $name );
	$delivery = 'Delivers across the whole UK and the Netherlands.'; // always fits: the name is trimmed to leave room for it (R21)
	$part_txt = '' !== $part ? ' (' . $part . ')' : '';
	$tail     = ' for trade buyers.';
	$room     = min( 80, max( 20, 155 - 1 - mb_strlen( $delivery ) - mb_strlen( $part_txt ) - mb_strlen( $tail ) ) );
	if ( mb_strlen( $name ) > $room ) {
		$name = rtrim( envision_seo_trim( $name, $room ), '…' );
	}
	$moq  = envision_seo_product_moq( $product );
	$text = $name . $part_txt . $tail;
	$more = array( $delivery, $moq > 1 ? 'Minimum order ' . $moq . ' units.' : '', 'Request a trade quote by part number.' );
	foreach ( array_filter( $more ) as $sentence ) {
		if ( mb_strlen( $text ) + 1 + mb_strlen( $sentence ) <= 155 ) {
			$text .= ' ' . $sentence; // Whole sentences only, so the description never ends mid-sentence.
		}
	}
	return envision_seo_trim( $text );
}

/**
 * A stored GTIN-14 keyed by the schema property for its real length; empty unless it is 14 digits, not all zeros, with the
 * right check digit (the UPI contract's one GTIN rule, C2).
 */
function envision_seo_gtin_property( $raw ) {
	$raw = (string) $raw;
	if ( ! preg_match( '/^\d{14}$/', $raw ) || '' === trim( $raw, '0' ) ) {
		return array();
	}
	$sum = 0;
	for ( $i = 0; $i < 13; $i++ ) {
		$sum += (int) $raw[ $i ] * ( 0 === $i % 2 ? 3 : 1 );
	}
	if ( ( 10 - $sum % 10 ) % 10 !== (int) $raw[13] ) {
		return array();
	}
	if ( '000000' === substr( $raw, 0, 6 ) ) {
		return array( 'gtin8' => substr( $raw, 6 ) );
	}
	if ( '00' === substr( $raw, 0, 2 ) ) {
		return array( 'gtin12' => substr( $raw, 2 ) );
	}
	if ( '0' === $raw[0] ) {
		return array( 'gtin13' => substr( $raw, 1 ) );
	}
	return array( 'gtin14' => $raw );
}

/** A GTIN from the identity stamp (envision_gtin14); used only until the listing has been read from UPI. */
function envision_seo_stamp_gtin( $product ) {
	return envision_seo_gtin_property( get_post_meta( $product->get_id(), 'envision_gtin14', true ) );
}

/**
 * UPI migration M14: the GTIN UPI holds for this listing. scripts/seo/envision_upi_gtin resolves the Woo product through the
 * store link (upi.resolve_store_listing, RESOLVED only), takes the product's GTIN from upi.v_product_identifier and writes
 * exsel_upi_gtin_state ("gtin" or "none|<reason>") and exsel_upi_gtin14. Returns null while the listing has no state (not
 * read yet: the old behaviour stands), array() when UPI gives no publishable GTIN, else the schema property. product_key
 * and the Universal ID are never read or printed here (contract section 6).
 */
function envision_seo_upi_gtin( $product ) {
	$state = (string) get_post_meta( $product->get_id(), 'exsel_upi_gtin_state', true );
	if ( '' === $state ) {
		return null;
	}
	return 'gtin' === $state ? envision_seo_gtin_property( get_post_meta( $product->get_id(), 'exsel_upi_gtin14', true ) ) : array();
}

/** The product page's own Product node: the GTIN from UPI (else, before UPI was read, the stamp's), and the minimum order. */
function envision_seo_product_node( array $node ) {
	$product = wc_get_product( get_queried_object_id() );
	if ( ! $product instanceof WC_Product ) {
		return $node;
	}
	return envision_seo_product_node_for( $node, $product );
}

/**
 * The node of ONE product, whichever page asks: the product page (above) and the Merchant feed (envision-merchant-feed.php, R44) both
 * call this, so the price, lot, GTIN and minimum order the feed carries are the ones the page's JSON-LD carries, by construction.
 */
function envision_seo_product_node_for( array $node, $product ) {
	if ( ! $product instanceof WC_Product ) {
		return $node;
	}
	$keys = array( 'gtin8', 'gtin12', 'gtin13', 'gtin14', 'gtin' );
	$upi  = envision_seo_upi_gtin( $product );
	if ( null !== $upi ) {
		$node = array_merge( array_diff_key( $node, array_flip( $keys ) ), $upi ); // UPI wins over the theme's barcode (contract 4.6).
	} else {
		$has = false;
		foreach ( $keys as $k ) {
			$has = $has || ! empty( $node[ $k ] );
		}
		if ( ! $has ) {
			$node = array_merge( $node, envision_seo_stamp_gtin( $product ) );
		}
	}
	if ( ! isset( $node['description'] ) || '' === trim( (string) $node['description'] ) ) {
		$line = envision_seo_product_description( $product );
		if ( '' !== $line ) {
			$node['description'] = $line; // The same factual line as the meta description: name, part number, minimum order.
		}
	}
	if ( isset( $node['offers'] ) && is_array( $node['offers'] ) ) {
		$node['offers'] = envision_seo_offer_incl_vat( $node['offers'], $product );
	}
	$moq = envision_seo_product_moq( $product );
	if ( $moq > 1 ) {
		$props   = ( isset( $node['additionalProperty'] ) && is_array( $node['additionalProperty'] ) ) ? $node['additionalProperty'] : array();
		$props[] = array( '@type' => 'PropertyValue', 'name' => 'Minimum order quantity', 'value' => $moq, 'unitText' => 'units' );
		$node['additionalProperty'] = $props;
		if ( isset( $node['offers'] ) && is_array( $node['offers'] ) ) {
			$node['offers'] = envision_seo_offer_moq_lot( $node['offers'], $product, $moq ); // Phase 2: the price is for the minimum lot, as the page prints it.
			$node['offers'] = envision_seo_offer_min_quantity( $node['offers'], $moq );
		}
	}
	if ( isset( $node['offers'] ) && is_array( $node['offers'] ) && function_exists( 'envision_consumer_terms_offer' ) ) {
		$node['offers'] = envision_consumer_terms_offer( $node['offers'] ); // R48: return policy on the priced Offer once the amended Terms are live.
	}
	return $node;
}

/**
 * Merchant Center (UK) needs the price INCLUDING VAT, the figure the landing page shows. The theme prints a net_plus_vat page
 * (price excl. VAT, VAT, "Total incl. VAT") but its Product JSON-LD carries the net figure. Here the Offer price becomes the gross
 * figure of the SAME price view the page prints (theme2exsel_price_view: net, vat and gross come from one store call), the
 * UnitPriceSpecification says valueAddedTaxIncluded true, and nothing is recomputed. The unit price is kept (no multiplication by
 * the MOQ; eligibleQuantity is added afterwards). Left unchanged unless the view is a single, non-reverse-charge net_plus_vat
 * price whose net equals the offer's current price, so a page that is not what we expect never gets a made-up number.
 */
function envision_seo_offer_incl_vat( array $offers, $product ) {
	if ( ! function_exists( 'theme2exsel_price_view' ) || ! isset( $offers['@type'], $offers['price'] ) ) {
		return $offers;
	}
	$view = theme2exsel_price_view( $product, 'buybox' ); // exactly the call the page's price block makes (theme2exsel_pdp_buybox_html, v2 price line).
	if ( ! is_array( $view ) || 'price' !== ( $view['state'] ?? '' ) || 'net_plus_vat' !== ( $view['presentation'] ?? '' ) || ! empty( $view['reverse_charge'] ) ) {
		return $offers;
	}
	$net   = (array) ( $view['net'] ?? array() );
	$gross = (array) ( $view['gross'] ?? array() );
	if ( 1 !== count( $net ) || 1 !== count( $gross ) || (string) $net[0] !== (string) $offers['price'] || (float) $gross[0] <= (float) $net[0] || (string) ( $view['currency'] ?? '' ) !== (string) ( $offers['priceCurrency'] ?? '' ) ) {
		return $offers;
	}
	$offers['price'] = (string) $gross[0];
	$spec            = ( isset( $offers['priceSpecification'] ) && is_array( $offers['priceSpecification'] ) && isset( $offers['priceSpecification']['@type'] ) ) ? $offers['priceSpecification'] : array( '@type' => 'UnitPriceSpecification', 'priceCurrency' => $offers['priceCurrency'] );
	$spec['price']   = (string) $gross[0];
	$spec['valueAddedTaxIncluded'] = true;
	$offers['priceSpecification']  = $spec;
	return $offers;
}

/**
 * Phase 2 (2 Dec 2026): a product sold only from a minimum order of N units. Google Merchant Center: "Submit the total price of the
 * minimum purchasable quantity. This total price should also be prominently displayed on the landing page" (support 7052112), and
 * "Don't submit the price for only one product if a user can't purchase only one product" (6324371). Search Central's merchant-listing
 * UnitPriceSpecification.referenceQuantity is "the quantity of the product offered for the given price".
 *
 * One function gives the lot figures, from the SAME price view the buy box prints (theme2exsel_price_view, buybox context): net = N times
 * the page's own unit net, rounded to the penny; gross = what WooCommerce's checkout charges for that line (wc_get_price_including_tax, 3 Dec 2026). The visible "Minimum order" line and the JSON-LD both read it,
 * so they cannot drift. Returns null (nothing changes, unit price stays) unless the page prints one GBP net-plus-VAT price, there is
 * no reverse charge, and the store MOQ the page prints (ff_moq) is the same figure as the checkout minimum (the guard sits here, so the
 * visible line and the schema can never disagree).
 *
 * @return array|null { moq, net, gross, unit_gross } with money as 2-decimal strings.
 */
function envision_seo_moq_lot( $product, $moq ) {
	$moq = (int) $moq;
	if ( $moq < 2 || ! $product instanceof WC_Product || ! function_exists( 'theme2exsel_price_view' ) ) {
		return null;
	}
	if ( $moq !== absint( $product->get_meta( 'ff_moq', true ) ) ) { // The page's note prints ff_moq: a larger checkout minimum (min-max rule) means page and lot would disagree, so neither carries a lot.
		return null;
	}
	$view = theme2exsel_price_view( $product, 'buybox' );
	if ( ! is_array( $view ) || 'price' !== ( $view['state'] ?? '' ) || 'net_plus_vat' !== ( $view['presentation'] ?? '' ) || ! empty( $view['reverse_charge'] ) || 'GBP' !== (string) ( $view['currency'] ?? '' ) ) {
		return null;
	}
	$net   = (array) ( $view['net'] ?? array() );
	$gross = (array) ( $view['gross'] ?? array() );
	if ( 1 !== count( $net ) || 1 !== count( $gross ) || ! is_numeric( $net[0] ) || ! is_numeric( $gross[0] ) || (float) $gross[0] <= (float) $net[0] || (float) $net[0] <= 0 ) {
		return null;
	}
	// The lot total is what the checkout charges for one lot: WooCommerce taxes the WHOLE line (MOQ x net), not MOQ x a penny-rounded unit
	// gross, and the two differ by up to a pound (51414: 60 x 12.02 = 721.20 but the checkout charges 721.44). Ask WooCommerce itself with the
	// page's own net unit price and the MOQ as quantity; the visible total, the JSON-LD price and the Merchant feed all read this one figure.
	// No WooCommerce tax function, or a figure that is not above the lot's net, means no lot (fail closed: the unit price stays).
	if ( ! function_exists( 'wc_get_price_including_tax' ) ) {
		return null;
	}
	$lot_net   = round( $moq * (float) $net[0], 2 );
	$lot_gross = round( (float) wc_get_price_including_tax( $product, array( 'qty' => $moq, 'price' => (float) $net[0] ) ), 2 );
	if ( $lot_gross <= $lot_net ) {
		return null;
	}
	return array(
		'moq'        => $moq,
		'net'        => number_format( $lot_net, 2, '.', '' ),
		'gross'      => number_format( $lot_gross, 2, '.', '' ),
		'unit_gross' => (string) $gross[0],
	);
}

/** The visible suffix for the buy box's "Minimum order: N units" line, or '' when the page has no lot figures. */
function envision_seo_moq_lot_text( $product ) {
	if ( ! $product instanceof WC_Product ) {
		return '';
	}
	$lot = envision_seo_moq_lot( $product, envision_seo_product_moq( $product ) ); // Same call, same guards, as the schema step.
	if ( ! $lot ) {
		return '';
	}
	return sprintf( ', total £%s incl. VAT (£%s excl. VAT)', number_format( (float) $lot['gross'], 2, '.', ',' ), number_format( (float) $lot['net'], 2, '.', ',' ) );
}

/**
 * The Offer carries the minimum lot's incl-VAT total, the unit count in referenceQuantity (C62 = piece) and the incl-VAT flag, exactly
 * what envision_seo_moq_lot_text() prints. Only an offer already at the page's incl-VAT unit price (envision_seo_offer_incl_vat) with one
 * UnitPriceSpecification is changed; anything else is returned as it came.
 */
function envision_seo_offer_moq_lot( array $offers, $product, $moq ) {
	if ( ! isset( $offers['@type'], $offers['price'], $offers['priceSpecification'] ) || ! is_array( $offers['priceSpecification'] ) || 'UnitPriceSpecification' !== ( $offers['priceSpecification']['@type'] ?? '' ) ) {
		return $offers;
	}
	$lot = envision_seo_moq_lot( $product, $moq );
	if ( ! $lot || (string) $offers['price'] !== $lot['unit_gross'] || true !== ( $offers['priceSpecification']['valueAddedTaxIncluded'] ?? null ) ) {
		return $offers;
	}
	$offers['price']                                   = $lot['gross'];
	$offers['priceSpecification']['price']             = $lot['gross'];
	$offers['priceSpecification']['referenceQuantity'] = array( '@type' => 'QuantitativeValue', 'value' => $lot['moq'], 'unitCode' => 'C62' );
	return $offers;
}

/**
 * S11 (2 Dec 2026): a quote-only product has no price, so it can carry no honest Offer, review or rating, and Google reports a
 * Product without one of those three as an invalid product snippet (459 pages in Search Console). Rather than a placeholder
 * price, rating or review, such a page's node is typed Thing: the page keeps its name, address, image, description, the
 * "Ask about this product" action and every identifier (SKU, MPN, GTIN, brand) as PropertyValue identifiers, and simply
 * makes no product-rich-result claim. A node that already has an offer, a review or a rating is returned unchanged.
 */
function envision_seo_quote_only_node( array $node ) {
	if ( ! empty( $node['offers'] ) || ! empty( $node['review'] ) || ! empty( $node['aggregateRating'] ) ) {
		return $node;
	}
	$out = array( '@type' => 'Thing' );
	foreach ( array( '@id', 'name', 'url', 'image', 'description', 'potentialAction' ) as $k ) {
		if ( isset( $node[ $k ] ) && '' !== $node[ $k ] && array() !== $node[ $k ] ) {
			$out[ $k ] = $node[ $k ];
		}
	}
	$ids = array();
	foreach ( array( 'sku', 'mpn', 'gtin8', 'gtin12', 'gtin13', 'gtin14', 'gtin' ) as $k ) {
		if ( isset( $node[ $k ] ) && is_scalar( $node[ $k ] ) && '' !== (string) $node[ $k ] ) {
			$ids[] = array( '@type' => 'PropertyValue', 'propertyID' => $k, 'value' => (string) $node[ $k ] );
		}
	}
	$brand = isset( $node['brand']['name'] ) ? $node['brand']['name'] : ( isset( $node['brand'] ) && is_string( $node['brand'] ) ? $node['brand'] : '' );
	if ( is_string( $brand ) && '' !== trim( $brand ) ) {
		$ids[] = array( '@type' => 'PropertyValue', 'propertyID' => 'brand', 'value' => $brand );
	}
	if ( $ids ) {
		$out['identifier'] = $ids;
	}
	return $out;
}

/**
 * A priced Offer's unit price applies from the minimum order up: eligibleQuantity (minValue = MOQ, unit C62 = piece) on each
 * UnitPriceSpecification. Offers without one are left as they are; quote-only products carry no Offer at all.
 */
function envision_seo_offer_min_quantity( array $offers, $moq ) {
	$list   = isset( $offers['@type'] ) ? array( $offers ) : $offers;
	$single = isset( $offers['@type'] );
	foreach ( $list as $i => $offer ) {
		if ( ! is_array( $offer ) || empty( $offer['priceSpecification'] ) || ! is_array( $offer['priceSpecification'] ) ) {
			continue;
		}
		$specs     = $offer['priceSpecification'];
		$one       = isset( $specs['@type'] );
		$spec_list = $one ? array( $specs ) : $specs;
		foreach ( $spec_list as $j => $spec ) {
			if ( is_array( $spec ) && 'UnitPriceSpecification' === ( $spec['@type'] ?? '' ) && ! isset( $spec['eligibleQuantity'] ) ) {
				$spec_list[ $j ]['eligibleQuantity'] = array( '@type' => 'QuantitativeValue', 'minValue' => (int) $moq, 'unitCode' => 'C62' );
			}
		}
		$list[ $i ]['priceSpecification'] = $one ? $spec_list[0] : $spec_list;
	}
	return $single ? $list[0] : $list;
}

/**
 * Published products that guests can reach: wp_count_posts() minus the products in a language Polylang has switched off
 * (nl and fr are active:false, so their product URLs 301 to a 404 and they are not in the sitemaps). One query, cached an hour.
 */
function envision_seo_public_product_count() {
	$cached = get_transient( 'envision_seo_public_products' );
	if ( false !== $cached ) {
		return (int) $cached;
	}
	global $wpdb;
	$total = (int) wp_count_posts( 'product' )->publish;
	$off   = array();
	if ( taxonomy_exists( 'language' ) ) {
		foreach ( (array) get_terms( array( 'taxonomy' => 'language', 'hide_empty' => false ) ) as $lang ) {
			$d = $lang instanceof WP_Term ? maybe_unserialize( $lang->description ) : null;
			if ( is_array( $d ) && array_key_exists( 'active', $d ) && ! $d['active'] ) {
				$off[] = (int) $lang->term_taxonomy_id;
			}
		}
	}
	if ( $off ) {
		$in    = implode( ',', array_fill( 0, count( $off ), '%d' ) );
		$total -= (int) $wpdb->get_var( $wpdb->prepare( "SELECT COUNT(DISTINCT p.ID) FROM {$wpdb->posts} p JOIN {$wpdb->term_relationships} r ON r.object_id = p.ID WHERE p.post_type = 'product' AND p.post_status = 'publish' AND r.term_taxonomy_id IN ($in)", $off ) ); // phpcs:ignore WordPress.DB.PreparedSQLPlaceholders.UnfinishedPrepare -- placeholders built from the ids above.
	}
	$total = max( 0, $total );
	set_transient( 'envision_seo_public_products', $total, HOUR_IN_SECONDS );
	return $total;
}

/* ---------------------------------------------------------------- department buying guide */

/**
 * True for the plain archive URL: no query parameter other than campaign and click-id tracking (utm_*, gclid, fbclid, msclkid).
 * A filtered, sorted or price-limited view (filter_*, min_price, orderby, ...) is a different page and prints no guide.
 */
function envision_seo_plain_archive_url() {
	// The raw query string, not $_GET: a page cache or a rewrite can leave $_GET empty while the visitor asked for ?orderby=price.
	$qs = isset( $_SERVER['QUERY_STRING'] ) ? (string) $_SERVER['QUERY_STRING'] : ''; // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- read-only view check, never output.
	if ( '' === $qs && isset( $_SERVER['REQUEST_URI'] ) ) {
		$pos = strpos( (string) $_SERVER['REQUEST_URI'], '?' ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput -- read-only view check, never output.
		$qs  = false === $pos ? '' : (string) substr( (string) $_SERVER['REQUEST_URI'], $pos + 1 ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput
	}
	$keys = array_keys( (array) $_GET ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- read-only view check.
	foreach ( explode( '&', $qs ) as $pair ) {
		if ( '' !== $pair ) {
			$keys[] = urldecode( (string) strtok( $pair, '=' ) );
		}
	}
	foreach ( $keys as $key ) {
		if ( ! preg_match( '/^(?:utm_[a-z0-9_]+|gclid|fbclid|msclkid)$/i', (string) $key ) ) {
			return false;
		}
	}
	return true;
}

add_action( 'get_footer', 'envision_seo_buying_guide', 5 );
/**
 * The department's description (its buying guide) printed after the product grid. The category template
 * (theme2exsel category-v2.php) prints its own generated intro and never the term description, so without this the
 * guide would exist only in the database. Shown only when the text passes the theme's DMCC gate unchanged.
 */
function envision_seo_buying_guide() {
	if ( ! ( is_tax( 'product_cat' ) || is_tax( 'product_brand' ) ) || is_paged() || ! envision_seo_plain_archive_url() ) {
		return;
	}
	$term = get_queried_object();
	if ( ! $term instanceof WP_Term || '' === trim( (string) $term->description ) ) {
		return;
	}
	$html = wpautop( wp_kses_post( $term->description ) );
	if ( function_exists( 'theme2exsel_dmcc_clean_html' ) ) {
		$clean = theme2exsel_dmcc_clean_html( $html );
		if ( trim( wp_strip_all_tags( $clean ) ) !== trim( wp_strip_all_tags( $html ) ) ) {
			return;
		}
		$html = $clean;
	}
	echo '<section class="wrap env-guide" aria-labelledby="env-guide-h"><style>.env-guide{max-width:1180px;margin:40px auto 32px;padding:0 16px}.env-guide__box{border-top:1px solid #e3e6ea;padding-top:24px;max-width:860px}.env-guide h2{font-size:1.25rem;margin:1.2em 0 .5em}.env-guide p,.env-guide li{line-height:1.6}.env-guide ul{padding-left:1.2em;margin:0 0 1em}</style>';
	$title = is_tax( 'product_brand' ) ? sprintf( '%s for trade buyers', envision_seo_term_name( $term ) ) : sprintf( 'Buying %s on trade terms', envision_seo_term_name( $term ) );
	echo '<div class="env-guide__box"><h2 id="env-guide-h">' . esc_html( $title ) . '</h2>';
	echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- wp_kses_post, then the theme's gate.
	echo '</div></section>';
}

/* ---------------------------------------------------------------- robots meta */

/**
 * A department or brand page with no published product in it or below it (R20, 2 Dec 2026: the non-IT products went private,
 * which left Health & Beauty and about 600 perfume/beauty brand pages empty). The page stays reachable for old links but is
 * thin: noindex,follow, and Yoast leaves empty terms out of the sitemaps already. Uses the term's own product count, no query.
 */
function envision_seo_empty_archive() {
	if ( is_paged() || ! ( is_tax( 'product_cat' ) || is_tax( 'product_brand' ) ) ) {
		return false;
	}
	$term = get_queried_object();
	if ( ! $term instanceof WP_Term || (int) $term->count > 0 ) {
		return false;
	}
	$kids = get_terms( array( 'taxonomy' => $term->taxonomy, 'child_of' => (int) $term->term_id, 'hide_empty' => true, 'fields' => 'ids', 'number' => 1 ) );
	return ! is_wp_error( $kids ) && empty( $kids );
}

/**
 * The store-wide indexing override: '' (normal rules), 'noindex' or 'canonical'. On envision-connect.com only an explicit
 * 'noindex' changes anything (a canonical to itself is the normal rule); elsewhere an unset or unknown value is 'noindex'.
 */
function envision_seo_indexing() {
	$value = (string) get_option( 'envision_seo_indexing', '' );
	if ( 'index' === $value || 'noindex' === $value ) {
		return 'noindex' === $value ? 'noindex' : '';
	}
	$host = strtolower( (string) wp_parse_url( home_url(), PHP_URL_HOST ) );
	if ( in_array( $host, array( 'envision-connect.com', 'www.envision-connect.com' ), true ) ) {
		return '';
	}
	return 'canonical' === $value ? 'canonical' : 'noindex';
}

/** Should the current view be noindex,follow? */
function envision_seo_noindex() {
	if ( 'noindex' === envision_seo_indexing() ) {
		return true;
	}
	if ( is_search() ) {
		return true; // Internal search results: thin, unbounded URLs (Google's guidance is to keep them out of the index).
	}
	if ( envision_seo_empty_archive() ) {
		return true;
	}
	if ( is_page() && in_array( envision_seo_current_slug(), array( 'thank-you', 'track-your-order' ), true ) ) {
		return true;
	}
	if ( function_exists( 'is_wc_endpoint_url' ) && ( is_wc_endpoint_url( 'order-received' ) || is_wc_endpoint_url( 'order-pay' ) ) ) {
		return true;
	}
	foreach ( array_keys( $_GET ) as $key ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended -- keys only, read-only.
		$key = sanitize_key( $key );
		if ( in_array( $key, array( 'orderby', 'min_price', 'max_price', 'add-to-cart', 'rating_filter', 'per_page', 'view' ), true ) || 0 === strpos( $key, 'filter_' ) || 0 === strpos( $key, 'query_type_' ) ) {
			return true;
		}
	}
	return false;
}

add_filter( 'wpseo_robots', 'envision_seo_filter_robots', 20 );
/** noindex,follow on the views above; Yoast's value everywhere else. */
function envision_seo_filter_robots( $robots ) {
	return envision_seo_noindex() ? 'noindex, follow' : $robots;
}

add_filter( 'wpseo_robots_array', 'envision_seo_filter_robots_array', 20 );
/** The same rule for Yoast's array form (WordPress core's wp_robots output). */
function envision_seo_filter_robots_array( $robots ) {
	if ( ! envision_seo_noindex() ) {
		return $robots;
	}
	$robots = (array) $robots;
	unset( $robots['max-snippet'], $robots['max-image-preview'], $robots['max-video-preview'] );
	$robots['index']  = 'noindex';
	$robots['follow'] = 'follow';
	return $robots;
}

add_filter( 'wp_robots', 'envision_seo_filter_core_robots', 20 );
/** The store-wide noindex for WordPress core's own robots tag too, so a clone stays out of the index without Yoast. */
function envision_seo_filter_core_robots( $robots ) {
	if ( 'noindex' !== envision_seo_indexing() ) {
		return $robots;
	}
	unset( $robots['index'] );
	$robots['noindex'] = true;
	if ( empty( $robots['nofollow'] ) ) {
		$robots['follow'] = true;
	}
	return $robots;
}

/* ---------------------------------------------------------------- sitemap */

add_filter( 'wpseo_exclude_from_sitemap_by_post_ids', 'envision_seo_sitemap_post_ids' );
/** Basket, checkout, account, thank-you, tracking and the /home/ alias never belong in the sitemap. */
function envision_seo_sitemap_post_ids( $ids ) {
	$out = array();
	foreach ( array( 'cart', 'checkout', 'myaccount' ) as $page ) {
		$out[] = function_exists( 'wc_get_page_id' ) ? (int) wc_get_page_id( $page ) : 0;
	}
	foreach ( array( 'thank-you', 'track-your-order', 'home' ) as $path ) {
		$out[] = envision_seo_page_id( $path );
	}
	$front = (int) get_option( 'page_on_front' );
	$out   = array_filter(
		$out,
		function ( $id ) use ( $front ) {
			return $id > 0 && $id !== $front;
		}
	);
	return array_values( array_unique( array_merge( array_map( 'intval', (array) $ids ), $out ) ) );
}

/** Term IDs of departments and brands that belong to an inactive Polylang language (cached 12 h). */
function envision_seo_inactive_language_terms() {
	if ( ! function_exists( 'PLL' ) || ! isset( PLL()->model ) ) {
		return array();
	}
	$cached = get_transient( 'envision_seo_inactive_terms' );
	if ( is_array( $cached ) ) {
		return $cached;
	}
	// Polylang files each term under a "pll_<language>" term of the term_language taxonomy. get_objects_in_term() reads
	// that link straight from the database: get_terms( 'lang' => ... ) returns nothing for an inactive language on a
	// front-end request, which is when Yoast builds the sitemap.
	// The language list is read the same way: on a front-end request Polylang leaves inactive languages out of it.
	global $wpdb;
	$active = array();
	foreach ( PLL()->model->get_languages_list() as $lang ) {
		if ( ! empty( $lang->active ) ) {
			$active[] = 'pll_' . $lang->slug;
		}
	}
	if ( ! $active ) {
		return array();
	}
	$groups = $wpdb->get_results( "SELECT t.slug, tt.term_id FROM {$wpdb->terms} t JOIN {$wpdb->term_taxonomy} tt ON tt.term_id = t.term_id WHERE tt.taxonomy = 'term_language'" ); // phpcs:ignore WordPress.DB.DirectDatabaseQuery -- read-only, cached below.
	$ids    = array();
	foreach ( (array) $groups as $group ) {
		if ( in_array( (string) $group->slug, $active, true ) ) {
			continue;
		}
		$found = get_objects_in_term( (int) $group->term_id, 'term_language' );
		if ( is_array( $found ) ) {
			$ids = array_merge( $ids, array_map( 'intval', $found ) );
		}
	}
	$ids = array_values( array_unique( $ids ) );
	set_transient( 'envision_seo_inactive_terms', $ids, $ids ? 12 * HOUR_IN_SECONDS : 5 * MINUTE_IN_SECONDS );
	return $ids;
}

add_filter( 'wpseo_exclude_from_sitemap_by_term_ids', 'envision_seo_sitemap_term_ids' );
/**
 * Drop inactive-language departments and brands: they print the English URL a second time.
 * Yoast compares with in_array( ..., true ) against term IDs that come back from its own query as strings, so each ID is
 * listed both as an integer and as a string.
 */
function envision_seo_sitemap_term_ids( $ids ) {
	$ints = array_values( array_unique( array_merge( array_map( 'intval', (array) $ids ), envision_seo_inactive_language_terms() ) ) );
	return array_merge( $ints, array_map( 'strval', $ints ) );
}

/* ---------------------------------------------------------------- robots.txt */

add_filter( 'robots_txt', 'envision_seo_robots_txt', PHP_INT_MAX, 2 );
/**
 * One group for every crawler. A crawler obeys only the most specific group that names it, so a separate
 * "User-agent: Googlebot / Allow: /" group would let Googlebot ignore the basket and filter rules.
 */
function envision_seo_robots_txt( $output, $public ) {
	if ( ! $public ) {
		return $output;
	}
	$bots  = array( '*', 'Googlebot', 'Bingbot', 'OAI-SearchBot', 'ChatGPT-User', 'PerplexityBot', 'Perplexity-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'Applebot' );
	$lines = array( '# envision-connect.com: search and AI search crawlers are welcome; basket, account and filter URLs are not for crawling.' );
	foreach ( $bots as $bot ) {
		$lines[] = 'User-agent: ' . $bot;
	}
	$lines[] = 'Allow: /';
	$lines[] = 'Allow: /wp-admin/admin-ajax.php';
	$lines[] = 'Disallow: /wp-admin/';
	$lines[] = 'Disallow: /wp-content/uploads/wc-logs/';
	$lines[] = 'Disallow: /wp-content/uploads/woocommerce_transient_files/';
	$lines[] = 'Disallow: /wp-content/uploads/woocommerce_uploads/';
	foreach ( array( 'cart', 'checkout', 'myaccount' ) as $page ) {
		$id = function_exists( 'wc_get_page_id' ) ? (int) wc_get_page_id( $page ) : 0;
		if ( $id > 0 ) {
			$path = wp_parse_url( get_permalink( $id ), PHP_URL_PATH );
			if ( $path && '/' !== $path ) {
				$lines[] = 'Disallow: ' . $path;
			}
		}
	}
	foreach ( array( 'add-to-cart=', 'orderby=', 'filter_', 'min_price=', 'max_price=' ) as $param ) {
		$lines[] = 'Disallow: /*?*' . $param;
	}
	if ( '' === envision_seo_indexing() ) { // a noindex or canonicalised store does not advertise its sitemap
		$lines[] = '';
		$lines[] = 'Sitemap: ' . home_url( '/sitemap_index.xml' );
	}
	return implode( "\n", $lines ) . "\n";
}

/* ---------------------------------------------------------------- canonical and hreflang */

add_filter( 'wpseo_canonical', 'envision_seo_filter_canonical', 20 );
add_filter( 'get_canonical_url', 'envision_seo_filter_canonical', 20 );
/**
 * In 'canonical' mode: the same path on envision-connect.com. A view that is noindex gets no canonical at all, so the two
 * signals are never combined. An empty canonical stays empty.
 */
function envision_seo_filter_canonical( $url ) {
	if ( 'canonical' !== envision_seo_indexing() ) {
		return $url;
	}
	if ( envision_seo_noindex() ) {
		return false;
	}
	if ( '' === (string) $url ) {
		return $url;
	}
	$parts = (array) wp_parse_url( (string) $url );
	return ENVISION_SEO_PRIMARY . ( $parts['path'] ?? '/' ) . ( isset( $parts['query'] ) ? '?' . $parts['query'] : '' );
}

/** The canonical URL Yoast prints for this view ('' when none). */
function envision_seo_canonical() {
	if ( function_exists( 'YoastSEO' ) ) {
		try {
			$meta = YoastSEO()->meta->for_current_page();
			if ( $meta && $meta->canonical ) {
				return (string) $meta->canonical;
			}
		} catch ( Throwable $e ) {
			return '';
		}
	}
	return is_singular() ? (string) wp_get_canonical_url() : '';
}

/** Does the current object have a published translation in another active language? */
function envision_seo_has_translation() {
	if ( ! function_exists( 'pll_get_post_translations' ) || ! function_exists( 'PLL' ) ) {
		return false;
	}
	$active = array();
	foreach ( PLL()->model->get_languages_list() as $lang ) {
		if ( ! empty( $lang->active ) ) {
			$active[] = $lang->slug;
		}
	}
	$obj = get_queried_object();
	if ( $obj instanceof WP_Post ) {
		$tr = (array) pll_get_post_translations( $obj->ID );
		foreach ( $tr as $slug => $id ) {
			if ( (int) $id !== (int) $obj->ID && in_array( $slug, $active, true ) && 'publish' === get_post_status( (int) $id ) ) {
				return true;
			}
		}
		return false;
	}
	if ( $obj instanceof WP_Term && function_exists( 'pll_get_term_translations' ) ) {
		$tr = (array) pll_get_term_translations( $obj->term_id );
		foreach ( $tr as $slug => $id ) {
			if ( (int) $id === (int) $obj->term_id || ! in_array( $slug, $active, true ) ) {
				continue;
			}
			$term = get_term( (int) $id, $obj->taxonomy );
			if ( $term instanceof WP_Term && (int) $term->count > 0 ) {
				return true;
			}
		}
	}
	return false;
}

add_action( 'wp_head', 'envision_seo_verification_meta', 1 );
/**
 * Search Console and Bing Webmaster Tools verification. The tokens are public values but live in the option
 * envision_seo_verify (array: google, bing) so they can be set with WP-CLI without a code change.
 */
function envision_seo_verification_meta() {
	if ( ! is_front_page() ) {
		return;
	}
	$v = get_option( 'envision_seo_verify', array() );
	if ( ! is_array( $v ) ) {
		return;
	}
	$names = array( 'google' => 'google-site-verification', 'bing' => 'msvalidate.01' );
	foreach ( $names as $key => $meta ) {
		$token = isset( $v[ $key ] ) ? (string) $v[ $key ] : '';
		if ( preg_match( '/^[A-Za-z0-9_\-]{10,100}$/', $token ) ) {
			echo '<meta name="' . esc_attr( $meta ) . '" content="' . esc_attr( $token ) . '" />' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above.
		}
	}
}

add_action( 'wp_head', 'envision_seo_hreflang', 2 );
/** Self-referencing en + x-default while there is no live translation (Polylang prints the full set once there is). */
function envision_seo_hreflang() {
	if ( is_404() || is_search() || envision_seo_noindex() || 'canonical' === envision_seo_indexing() || envision_seo_has_translation() ) {
		return;
	}
	if ( function_exists( 'is_cart' ) && ( is_cart() || is_checkout() || is_account_page() ) ) {
		return;
	}
	$url = envision_seo_canonical();
	if ( '' === $url ) {
		return;
	}
	printf( '<link rel="alternate" hreflang="en" href="%1$s" />' . "\n" . '<link rel="alternate" hreflang="x-default" href="%1$s" />' . "\n", esc_url( $url ) );
}

/* ---------------------------------------------------------------- structured data: one graph */

add_filter( 'wpseo_json_ld_output', '__return_false' );

add_action( 'wp', 'envision_seo_swap_graph' );
/** Print the theme's graph through the enricher instead of directly. */
function envision_seo_swap_graph() {
	if ( function_exists( 'theme2exsel_jsonld' ) && false !== has_action( 'wp_footer', 'theme2exsel_jsonld' ) ) {
		remove_action( 'wp_footer', 'theme2exsel_jsonld', 20 );
		add_action( 'wp_footer', 'envision_seo_jsonld', 20 );
	}
}

/** Organization facts from the legal pages, merged into the theme's Organization node. */
function envision_seo_org_facts( array $org ) {
	$c    = envision_seo_company();
	$home = home_url( '/' );
	$org['@type']        = 'OnlineStore'; // Google's recommended Organization subtype for an online shop.
	$org['legalName']    = $c['legalName'];
	$org['description']  = 'Trade IT hardware supplier for MSPs, IT resellers, integrators and business buyers in the United Kingdom and the Netherlands.';
	$org['email']        = $c['email'];
	$org['telephone']    = $c['phone_uk'];
	$org['vatID']        = $c['vat_nl'];
	$org['areaServed']   = array(
		array( '@type' => 'Country', 'name' => 'United Kingdom' ),
		array( '@type' => 'Country', 'name' => 'Netherlands' ),
	);
	$org['address']      = array(
		'@type'           => 'PostalAddress',
		'streetAddress'   => $c['street'],
		'postalCode'      => $c['postal'],
		'addressLocality' => $c['locality'],
		'addressCountry'  => $c['country'],
	);
	$policy = function_exists( 'envision_consumer_terms_return_policy' ) ? envision_consumer_terms_return_policy() : null;
	if ( null !== $policy ) {
		$org['hasMerchantReturnPolicy'] = $policy; // R48: 14 days from delivery, buyer pays return postage (the amended Terms 7A).
	}
	$org['foundingDate'] = $c['founded'];
	$org['iso6523Code']  = '0106:' . $c['kvk']; // ISO 6523 ICD 0106 = Dutch Chamber of Commerce (KvK) number.
	$org['identifier']   = array(
		array( '@type' => 'PropertyValue', 'propertyID' => 'KvK', 'value' => $c['kvk'] ),
		array( '@type' => 'PropertyValue', 'propertyID' => 'UK VAT', 'value' => $c['vat_uk'] ),
	);
	// Hours as the founder gave them (2026-12-02): 24 hours, 7 days. schema.org has no opening hours on an Organization, so they sit on the contact points.
	$hours = array(
		'@type'     => 'OpeningHoursSpecification',
		'dayOfWeek' => array( 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday' ),
		'opens'     => '00:00',
		'closes'    => '23:59',
	);
	$org['contactPoint'] = array(
		array( '@type' => 'ContactPoint', 'contactType' => 'sales', 'telephone' => $c['phone_uk'], 'email' => $c['email'], 'areaServed' => 'GB', 'availableLanguage' => 'English', 'hoursAvailable' => $hours ),
		array( '@type' => 'ContactPoint', 'contactType' => 'sales', 'telephone' => $c['phone_nl'], 'email' => $c['email'], 'areaServed' => 'NL', 'availableLanguage' => array( 'English', 'Dutch' ), 'hoursAvailable' => $hours ),
	);
	$logo = wp_get_attachment_image_url( (int) get_theme_mod( 'custom_logo' ), 'full' );
	if ( $logo ) {
		$org['logo']  = array( '@type' => 'ImageObject', '@id' => $home . '#logo', 'url' => $logo, 'contentUrl' => $logo );
		$org['image'] = array( '@id' => $home . '#logo' );
	}
	return $org;
}

/** Capture the theme's graph, enrich it, print it once. Falls back to the theme's own output untouched. */
function envision_seo_jsonld() {
	ob_start();
	theme2exsel_jsonld();
	$html = (string) ob_get_clean();
	if ( ! preg_match( '#<script type="application/ld\+json">(.*)</script>#s', $html, $m ) ) {
		echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- the theme's own escaped output.
		return;
	}
	$ld = json_decode( $m[1], true );
	if ( ! is_array( $ld ) || empty( $ld['@graph'] ) || ! is_array( $ld['@graph'] ) ) {
		echo $html; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- the theme's own escaped output.
		return;
	}
	$desc = envision_seo_current_description();
	foreach ( $ld['@graph'] as $i => $node ) {
		$type = ( is_array( $node ) && isset( $node['@type'] ) ) ? $node['@type'] : '';
		if ( 'Organization' === $type ) {
			$ld['@graph'][ $i ] = envision_seo_org_facts( $node );
		} elseif ( 'Product' === $type && function_exists( 'is_product' ) && is_product() && isset( $node['@id'] ) && '#product' === substr( (string) $node['@id'], -8 ) ) {
			$ld['@graph'][ $i ] = envision_seo_quote_only_node( envision_seo_product_node( $node ) );
		} elseif ( 'WebSite' === $type ) {
			$ld['@graph'][ $i ]['description'] = 'Trade IT hardware supplier for the United Kingdom and the Netherlands.';
		} elseif ( in_array( $type, array( 'WebPage', 'CollectionPage' ), true ) && '' !== $desc ) {
			$ld['@graph'][ $i ]['description'] = $desc;
		}
	}
	if ( is_page() && has_shortcode( (string) get_post_field( 'post_content', get_queried_object_id() ), 'envision_trade_faq' ) ) {
		$ld['@graph'][] = envision_seo_faq_node();
	}
	echo '<script type="application/ld+json">' . wp_json_encode( $ld, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP ) . '</script>' . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- JSON with JSON_HEX_TAG.
}

/** The description printed for this view (Yoast's when set, else ours). */
function envision_seo_current_description() {
	$desc = '';
	if ( function_exists( 'YoastSEO' ) ) {
		try {
			$meta = YoastSEO()->meta->for_current_page();
			$desc = $meta ? (string) $meta->description : '';
		} catch ( Throwable $e ) {
			$desc = '';
		}
	}
	return envision_seo_filter_desc( $desc );
}

/* ---------------------------------------------------------------- trade FAQ */

/** The trade FAQ: every answer is a published term (clause cited) or a published contact route. */
function envision_seo_faq() {
	$c     = envision_seo_company();
	$terms = home_url( '/terms-and-conditions-of-sale/' );
	$ret   = home_url( '/returns-policy/' );
	$enq   = home_url( '/trade-enquiry/' );
	$how   = home_url( '/how-trade-buying-works/' );
	$faq   = array(
		array(
			'Who can buy from Envision Connect?',
			'Business customers only. Envision Connect BV sells business-to-business, and by ordering you confirm you are buying for a trade, business or profession; we may ask for proof of business status (<a href="' . esc_url( $terms ) . '">Terms 1.2</a>).',
		),
		array(
			'How are prices shown?',
			'Prices are in pounds sterling (GBP) and exclude VAT. UK VAT at 20% is shown separately in the basket and at checkout, and on the VAT invoice (<a href="' . esc_url( $terms ) . '">Terms 3.1 and 4</a>).',
		),
		array(
			'Why do some products show no price?',
			'Those items are priced on request. Send the product reference and quantity and we reply with price, availability and lead time for your request (<a href="' . esc_url( $how ) . '">How trade buying works</a>). Quotations are valid for 14 calendar days unless they say otherwise (<a href="' . esc_url( $terms ) . '">Terms 2.1</a>).',
		),
		array(
			'Can I order a single unit?',
			'You can ask for the quantity you need. We may limit order quantities and apply minimum order quantities on consumable products (<a href="' . esc_url( $terms ) . '">Terms 2.4</a>).',
		),
		array(
			'Can I get one quote for a mixed-brand parts list?',
			'Send the product references and quantities you need to <a href="mailto:' . esc_attr( $c['email'] ) . '">' . esc_html( $c['email'] ) . '</a> or through a <a href="' . esc_url( $enq ) . '">trade enquiry</a>, with the delivery destination. Prices, availability, delivery charges and lead times are confirmed for your request (<a href="' . esc_url( $how ) . '">How trade buying works</a>).',
		),
		array(
			'Where do you deliver?',
			'We deliver across the whole UK and the Netherlands, and delivery charges are shown at checkout. Online ordering is for UK mainland and island delivery addresses; orders for Northern Ireland, BFPO and the Netherlands are confirmed by quote. For other destinations, ask for a quotation (<a href="' . esc_url( $terms ) . '">Terms 6.2</a>). Our UK and Netherlands sales offices answer by phone and email (<a href="' . esc_url( home_url( '/contact-us/' ) ) . '">Contact us</a>).',
		),
		array(
			'How long does delivery take?',
			'Lead times are confirmed for your request (<a href="' . esc_url( $how ) . '">How trade buying works</a>). Delivery terms and lead times are indicative, not strict deadlines, unless agreed in writing (<a href="' . esc_url( $terms ) . '">Terms 6.1</a>).',
		),
		array(
			'How do returns work?',
			'Report visible damage, shortages or wrong items within 5 business days of delivery. Faulty, dead-on-arrival and wrongly supplied goods go through our RMA process. Other returns are at our discretion, a restocking fee may apply, and some consumables cannot be returned. Email ' . esc_html( $c['email'] ) . ' with your order number to start (<a href="' . esc_url( $ret ) . '">Returns &amp; RMA Policy</a>).',
		),
		array(
			'What warranty do products carry?',
			'The manufacturer’s warranty, on the manufacturer’s terms and duration. Warranty claims to us go through the RMA process (<a href="' . esc_url( $terms ) . '">Terms 8.1 and 8.2</a>).',
		),
		array(
			'How can I pay?',
			'Bank transfer (SEPA), credit and debit cards, PayPal, Apple Pay, Google Pay, Klarna and the other methods shown at checkout. Approved account customers may be granted net payment terms after a credit assessment; otherwise payment is due before dispatch (<a href="' . esc_url( $terms ) . '">Terms 5</a>).',
		),
	);
	return apply_filters( 'envision_seo_faq_entries', $faq ); // R48: the consumer-terms plugin edits entries once the amended Terms are live.
}

/**
 * The FAQ entries that pass the theme's DMCC content gate unchanged. The page template runs page content through
 * that gate, so an answer it would cut is left out of both the visible FAQ and the FAQPage, which keeps them identical.
 */
function envision_seo_faq_gated() {
	$out = array();
	foreach ( envision_seo_faq() as $qa ) {
		if ( function_exists( 'theme2exsel_dmcc_clean_html' ) ) {
			$want = trim( wp_strip_all_tags( $qa[1] ) );
			$got  = trim( wp_strip_all_tags( theme2exsel_dmcc_clean_html( '<p>' . $qa[1] . '</p>' ) ) );
			if ( $got !== $want ) {
				continue;
			}
		}
		$out[] = $qa;
	}
	return apply_filters( 'envision_seo_faq_gated_entries', $out ); // R49: founder-approved fixed lines (contact details) the content gate would drop for their phone number.
}

add_shortcode( 'envision_trade_faq', 'envision_seo_faq_shortcode' );
/** The visible FAQ: questions as headings, answers as paragraphs, then the routes to a person. */
function envision_seo_faq_shortcode() {
	$c    = envision_seo_company();
	$out  = '<div class="envision-faq">';
	$out .= '<p>Answers for trade buyers, taken from our <a href="' . esc_url( home_url( '/terms-and-conditions-of-sale/' ) ) . '">Terms and Conditions of Sale</a> and <a href="' . esc_url( home_url( '/returns-policy/' ) ) . '">Returns &amp; RMA Policy</a>. Browse <a href="' . esc_url( home_url( '/product-category/servers-components/' ) ) . '">servers and server parts</a>, <a href="' . esc_url( home_url( '/product-category/networking/' ) ) . '">networking</a>, <a href="' . esc_url( home_url( '/product-category/memory-ram/' ) ) . '">memory</a> and <a href="' . esc_url( home_url( '/product-category/storage-2/' ) ) . '">storage</a>.</p>';
	foreach ( envision_seo_faq_gated() as $qa ) {
		$out .= '<h2>' . esc_html( $qa[0] ) . '</h2><p>' . wp_kses_post( $qa[1] ) . '</p>';
	}
	$out .= '<h2>Still have a question?</h2><p>Our UK and Netherlands sales teams answer by phone and email: see <a href="' . esc_url( home_url( '/contact-us/' ) ) . '">Contact us</a> or write to <a href="mailto:' . esc_attr( $c['email'] ) . '">' . esc_html( $c['email'] ) . '</a>.</p>';
	return $out . '</div>';
}

/** FAQPage node from the same answers the page shows. */
function envision_seo_faq_node() {
	$url  = get_permalink( get_queried_object_id() );
	$main = array();
	foreach ( envision_seo_faq_gated() as $qa ) {
		$main[] = array(
			'@type'          => 'Question',
			'name'           => $qa[0],
			'acceptedAnswer' => array( '@type' => 'Answer', 'text' => html_entity_decode( wp_strip_all_tags( $qa[1] ), ENT_QUOTES, 'UTF-8' ) ),
		);
	}
	return array(
		'@type'      => 'FAQPage',
		'@id'        => $url . '#faq',
		'url'        => $url,
		'isPartOf'   => array( '@id' => home_url( '/' ) . '#site' ),
		'mainEntity' => $main,
	);
}

/* ---------------------------------------------------------------- IndexNow */

/** The IndexNow key (32 hex), created once. */
function envision_seo_indexnow_key() {
	$key = (string) get_option( 'envision_indexnow_key', '' );
	if ( ! preg_match( '/^[a-f0-9]{32}$/', $key ) ) {
		$key = bin2hex( random_bytes( 16 ) );
		update_option( 'envision_indexnow_key', $key, false );
	}
	return $key;
}

add_action( 'parse_request', 'envision_seo_indexnow_keyfile', 0 );
/** Serve /<key>.txt so the engines can verify the key. */
function envision_seo_indexnow_keyfile() {
	$key = (string) get_option( 'envision_indexnow_key', '' );
	if ( ! preg_match( '/^[a-f0-9]{32}$/', $key ) ) {
		return;
	}
	$path = (string) wp_parse_url( isset( $_SERVER['REQUEST_URI'] ) ? wp_unslash( $_SERVER['REQUEST_URI'] ) : '', PHP_URL_PATH ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- compared, never printed.
	if ( '/' . $key . '.txt' === $path ) {
		header( 'Content-Type: text/plain; charset=utf-8' );
		header( 'X-Robots-Tag: noindex' );
		echo esc_html( $key );
		exit;
	}
}

/** URLs queued for IndexNow in this request, keyed by URL with their post ID. */
function envision_seo_indexnow_queue( $url = null, $post_id = 0 ) {
	static $queue = array();
	if ( null !== $url ) {
		$queue[ $url ] = (int) $post_id;
	}
	return $queue;
}

add_action( 'save_post', 'envision_seo_indexnow_on_save', 99, 2 );
/** Queue a published English product or page URL, at most once a day per URL. */
function envision_seo_indexnow_on_save( $post_id, $post ) {
	if ( ! $post instanceof WP_Post || wp_is_post_revision( $post_id ) || wp_is_post_autosave( $post_id ) || 'publish' !== $post->post_status || ! in_array( $post->post_type, array( 'product', 'page' ), true ) ) {
		return;
	}
	if ( 'production' !== wp_get_environment_type() || ! get_option( 'blog_public' ) || '' !== (string) $post->post_password ) {
		return;
	}
	// Only edits made in the admin, REST API, cron or WP-CLI. A visitor's checkout also saves products (stock), and
	// the send must never add time to a visitor's request.
	// REST counts only for a signed-in editor (the store API a visitor's checkout uses is REST too).
	$editor = ( is_admin() && ! wp_doing_ajax() ) || ( defined( 'REST_REQUEST' ) && REST_REQUEST && current_user_can( 'edit_posts' ) ) || wp_doing_cron() || ( defined( 'WP_CLI' ) && WP_CLI );
	if ( ! $editor ) {
		return;
	}
	if ( function_exists( 'pll_get_post_language' ) && function_exists( 'pll_default_language' ) ) {
		$lang = pll_get_post_language( $post_id );
		if ( $lang && pll_default_language() !== $lang ) {
			return;
		}
	}
	if ( get_transient( 'envision_inx_' . $post_id ) ) {
		return;
	}
	envision_seo_indexnow_queue( get_permalink( $post_id ), $post_id );
}

add_action( 'shutdown', 'envision_seo_indexnow_flush' );
/**
 * Sends everything queued at the end of the request, in batches of 10,000 (the IndexNow limit). Only admin, REST, cron
 * and CLI saves are queued (envision_seo_indexnow_on_save), so the short blocking request costs no visitor time.
 * A URL is marked as sent for a day only when IndexNow accepted its batch, so a failed send is retried on the next save.
 */
function envision_seo_indexnow_flush() {
	$queue = envision_seo_indexnow_queue();
	if ( ! $queue ) {
		return;
	}
	$host = (string) wp_parse_url( home_url(), PHP_URL_HOST );
	$key  = envision_seo_indexnow_key();
	foreach ( array_chunk( $queue, 10000, true ) as $batch ) {
		$res  = wp_remote_post(
			ENVISION_SEO_INDEXNOW,
			array(
				'timeout' => 5,
				'headers' => array( 'Content-Type' => 'application/json; charset=utf-8' ),
				'body'    => wp_json_encode( array( 'host' => $host, 'key' => $key, 'keyLocation' => home_url( '/' . $key . '.txt' ), 'urlList' => array_keys( $batch ) ) ),
			)
		);
		$code = is_wp_error( $res ) ? 0 : (int) wp_remote_retrieve_response_code( $res );
		if ( 200 === $code || 202 === $code ) {
			foreach ( $batch as $post_id ) {
				set_transient( 'envision_inx_' . $post_id, 1, DAY_IN_SECONDS );
			}
		}
		update_option( 'envision_indexnow_last', array( 'at' => gmdate( 'c' ), 'urls' => count( $batch ), 'http' => $code ), false );
	}
}

/* ---------------------------------------------------------------- first-touch source on enquiries */

// Early in the footer, well before Exsel Consent's footer script (priority 100), which starts the parked scripts already
// in the page as soon as it runs for a visitor who consented earlier.
add_action( 'wp_footer', 'envision_seo_first_touch_js', 5 );

// The recorder needs the marketing choice on the consent card even if the Meta pixel is ever removed (the card only
// offers the categories in use).
add_filter(
	'exsel_consent_categories_in_use',
	static function ( $used ) {
		$used              = (array) $used;
		$used['marketing'] = true;
		return $used;
	}
);

/** True when Exsel Consent is installed and the visitor has given marketing consent (server side). */
function envision_seo_first_touch_allowed() {
	return function_exists( 'exsel_consent_allows' ) && exsel_consent_allows( 'marketing' );
}

/**
 * Records the first landing page, referrer host and utm values in a first-party cookie (90 days), in the browser so
 * cached pages record it too. Nothing is sent anywhere; only the enquiry email reads it.
 *
 * Consent (PECR reg. 6): the recorder is printed parked as text/plain with data-xs-consent="marketing", so Exsel Consent
 * starts it only after marketing consent (on the page where consent is given, so that page's referrer and utm still
 * count). A small cleaner runs on every page and deletes the cookie whenever marketing consent is absent, which covers
 * refusal and withdrawal (Exsel Consent reloads the page when a choice is narrowed). Without Exsel Consent the recorder
 * is not printed and the cleaner deletes any existing cookie: no consent mechanism, no cookie. Both scripts opt out of
 * JS optimisers (LiteSpeed delay/defer, Cloudflare Rocket Loader) so deletion is never postponed.
 */
function envision_seo_first_touch_js() {
	$gate = function_exists( 'exsel_consent_allows' );
	$re   = '/(?:^|; )' . ENVISION_SEO_FT_COOKIE . '=/';
	?>
<script data-no-optimize="1" data-no-defer="1" data-cfasync="false">(function(){try{var c=window.xsConsent,n=<?php echo wp_json_encode( ENVISION_SEO_FT_COOKIE ); ?>;if(!(<?php echo $gate ? 'c&&c.m' : 'false'; ?>)&&<?php echo $re; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed regex from a constant ?>.test(document.cookie)){document.cookie=n+'=;path=/;max-age=0;SameSite=Lax;Secure';}}catch(e){}})();</script>
	<?php
	if ( ! $gate ) {
		return;
	}
	?>
<script type="text/plain" data-xs-consent="marketing" data-no-optimize="1" data-no-defer="1" data-cfasync="false">(function(){try{var n=<?php echo wp_json_encode( ENVISION_SEO_FT_COOKIE ); ?>;if(<?php echo $re; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- fixed regex from a constant ?>.test(document.cookie))return;var r='';try{r=document.referrer?new URL(document.referrer).hostname:'';}catch(e){}if(r===location.hostname)return;var q=new URLSearchParams(location.search),v={l:location.pathname.slice(0,200),r:r.slice(0,100),s:(q.get('utm_source')||'').slice(0,60),m:(q.get('utm_medium')||'').slice(0,60),c:(q.get('utm_campaign')||'').slice(0,80),g:q.has('gclid')?1:0,t:new Date().toISOString().slice(0,10)};document.cookie=n+'='+encodeURIComponent(JSON.stringify(v))+';path=/;max-age=7776000;SameSite=Lax;Secure';}catch(e){}})();</script>
	<?php
}

/** Hosts of AI assistants and AI search engines that send visitors (a subdomain matches too). */
function envision_seo_ai_hosts() {
	return array( 'chatgpt.com', 'chat.openai.com', 'openai.com', 'perplexity.ai', 'claude.ai', 'gemini.google.com', 'copilot.microsoft.com', 'you.com', 'mistral.ai', 'deepseek.com', 'meta.ai', 'grok.com' );
}

/** The first-touch values from the cookie, sanitised; empty without marketing consent. */
function envision_seo_first_touch() {
	if ( ! envision_seo_first_touch_allowed() ) {
		return array();
	}
	if ( empty( $_COOKIE[ ENVISION_SEO_FT_COOKIE ] ) || ! is_string( $_COOKIE[ ENVISION_SEO_FT_COOKIE ] ) ) {
		return array();
	}
	$raw = json_decode( wp_unslash( $_COOKIE[ ENVISION_SEO_FT_COOKIE ] ), true ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput.InputNotSanitized -- every field sanitised below.
	if ( ! is_array( $raw ) ) {
		return array();
	}
	$out = array();
	foreach ( array( 'l' => 200, 'r' => 100, 's' => 60, 'm' => 60, 'c' => 80, 't' => 10 ) as $k => $max ) {
		$out[ $k ] = ( isset( $raw[ $k ] ) && is_scalar( $raw[ $k ] ) ) ? mb_substr( sanitize_text_field( (string) $raw[ $k ] ), 0, $max ) : '';
	}
	$out['g'] = ! empty( $raw['g'] );
	return $out;
}

add_filter( 'wp_mail', 'envision_seo_enquiry_source' );
/** Adds the first-touch source to the website enquiry handler's emails only. */
function envision_seo_enquiry_source( $args ) {
	if ( ! ( doing_action( 'admin_post_envision_enquiry' ) || doing_action( 'admin_post_nopriv_envision_enquiry' ) ) ) {
		return $args;
	}
	if ( ! isset( $args['subject'], $args['message'] ) || 0 !== strpos( (string) $args['subject'], '[Envision website]' ) || ! is_string( $args['message'] ) ) {
		return $args;
	}
	$ft = envision_seo_first_touch();
	if ( ! $ft ) {
		$args['message'] .= "\n\nFirst visit: not recorded";
		return $args;
	}
	$host = strtolower( $ft['r'] );
	$ai   = false;
	foreach ( envision_seo_ai_hosts() as $h ) {
		if ( '' !== $host && ( $host === $h || substr( $host, -strlen( '.' . $h ) ) === '.' . $h ) ) {
			$ai = true;
		}
	}
	$lines = array(
		'',
		'',
		'First visit: ' . ( $ft['t'] ? $ft['t'] : 'unknown date' ),
		'Landing page: ' . ( $ft['l'] ? $ft['l'] : '/' ),
		'Referrer: ' . ( $host ? $host : 'direct or not shared' ) . ( $ai ? ' (AI assistant)' : '' ),
	);
	if ( $ft['s'] || $ft['m'] || $ft['c'] ) {
		$lines[] = 'Campaign: ' . implode( ' / ', array_filter( array( $ft['s'], $ft['m'], $ft['c'] ) ) );
	}
	if ( $ft['g'] ) {
		$lines[] = 'Google Ads click: yes';
	}
	$args['message'] .= implode( "\n", $lines );
	return $args;
}

/* ---------------------------------------------------------------- retired product FAQ markup (board B24, 2026-12-02) */

/**
 * Code Snippets #55 ("Product FAQ Schema (CC)") printed a FAQPage on every product page whose answers promised EU-wide
 * shipping, free shipping above thresholds, tiered discounts and reverse-charge VAT: none of it is in the Terms of Sale, and
 * none of it was visible on the page (Google asks that FAQ markup match visible content). Mu-plugins load before plugins, so
 * defining the snippet's own function name here first makes its `function_exists` guard skip the whole snippet, add_action
 * included. The function prints nothing on purpose. The trade FAQ page keeps its visible, Terms-cited FAQPage (above).
 */
if ( ! function_exists( 'ec_emit_product_schema' ) ) {
	function ec_emit_product_schema() {
		return;
	}
}
