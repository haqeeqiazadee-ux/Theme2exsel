<?php
/**
 * The first-party automated helper ("Help from Fairfields - automated").
 *
 * Server-side: the launcher, the non-modal panel and one <template> per terms intent, each
 * answering verbatim from the trade-term options with the clause cited. Client-side
 * (assets/js/theme.js): answers ONLY from the page's own DOM and those templates; anything else
 * is handed to a person by email with the question prefilled. No LLM, no network, no
 * third-party code. The panel's data-assistant-endpoint (an option, empty by default) is the
 * hook for a same-origin server-backed helper later; its contract is in theme.js.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Every string the helper can show (translatable).
 *
 * @return array
 */
function theme2exsel_assist_copy() {
	return array(
		/* translators: %s: the site name (Settings > General) */
		'title'         => sprintf( __( 'Help from %s — automated', 'theme2exsel' ), theme2exsel_site_name() ),
		'disclosure'    => __( "This is an automated helper; it answers from this page and our published terms. A person replies to anything it can't:", 'theme2exsel' ),
		'launcher'      => __( 'Help', 'theme2exsel' ),
		'close'         => __( 'Close help', 'theme2exsel' ),
		'intents_label' => __( 'Common questions', 'theme2exsel' ),
		'ask_label'     => __( 'Ask a question about this page', 'theme2exsel' ),
		'ask_btn'       => __( 'Ask', 'theme2exsel' ),
		'you'           => __( 'You asked', 'theme2exsel' ),
		'from_page'     => __( 'Automated answer from this page', 'theme2exsel' ),
		'from_terms'    => __( 'Automated answer from our published terms', 'theme2exsel' ),
		'from_server'   => __( 'Automated answer', 'theme2exsel' ),
		'find_prompt'   => __( 'Type what you are looking for: a product name, brand, part number or EAN.', 'theme2exsel' ),
		'find_hits'     => __( 'Matching products loaded on this page:', 'theme2exsel' ),
		'find_depts'    => __( 'Matching departments on this page:', 'theme2exsel' ),
		'find_none'     => __( 'Nothing loaded on this page matches that.', 'theme2exsel' ),
		'find_search'   => __( 'Search the whole catalogue for it', 'theme2exsel' ),
		'ask_person'    => __( 'Ask a person', 'theme2exsel' ),
		'more'          => __( 'Not what you needed? Ask a person', 'theme2exsel' ),
		'unsure'        => __( "I can't answer that from this page or our terms, and I won't guess. A person can: send us the question and we reply.", 'theme2exsel' ),
		'email_q'       => __( 'Send your question to a person', 'theme2exsel' ),
		'quote_holds'   => __( 'Your quote list holds', 'theme2exsel' ),
		'quote_empty'   => __( 'Your quote list is empty. Use Add to quote list on any product.', 'theme2exsel' ),
		'quote_saved'   => __( 'It is saved in this browser only.', 'theme2exsel' ),
		'quote_open'    => __( 'Open your quote list', 'theme2exsel' ),
		'mail_subject'  => __( 'Question from the website', 'theme2exsel' ),
		'foot'          => __( 'Ask a person instead', 'theme2exsel' ),
	);
}

/**
 * The English keyword lists (unchanged - this is exactly what theme2exsel_assist_intents()
 * inlined before NL-LOC-THEME-G2-20260925), keyed by intent id so a per-locale set can be
 * looked up the same way.
 *
 * @return array[] intent id => keywords.
 */
function theme2exsel_assist_intent_keywords_en() {
	return array(
		'find'     => array( 'find', 'looking', 'search', 'sell', 'stock', 'stocked', 'product', 'products', 'item', 'items', 'buy' ),
		'delivery' => array( 'delivery', 'deliver', 'delivered', 'dispatch', 'dispatched', 'ship', 'shipping', 'shipped', 'carriage', 'courier', 'postage', 'dropship', 'dropshipping', 'direct' ),
		'returns'  => array( 'return', 'returns', 'returned', 'refund', 'faulty', 'fault', 'damaged', 'damage', 'broken', 'wrong', 'exchange', 'resold', 'defective' ),
		'warranty' => array( 'warranty', 'guarantee', 'guaranteed', 'repair', 'manufacturer' ),
		'price'    => array( 'price', 'prices', 'pricing', 'cost', 'costs', 'quote', 'quotation', 'vat', 'cheap', 'discount', 'single', 'unit', 'units', 'quantity', 'moq', 'minimum' ),
		'business' => array( 'account', 'business', 'trade', 'credit', 'register', 'registration', 'company', 'invoice', 'terms', 'cancel', 'cancellation', 'restocking', 'order', 'ordering' ),
		'quote'    => array( 'list', 'basket', 'cart', 'saved' ),
	);
}

/**
 * The Dutch keyword lists (NL-LOC-THEME-G2-20260925), the card's own word groups placed on
 * the closest existing intent: delivery gets levering/bezorging/verzending plus
 * voorraad/levertijd (stock and lead time are asked alongside delivery); returns gets
 * retour/retourneren; warranty gets garantie; price gets prijs/offerte/korting/btw/factuur
 * (an invoice question is a pricing question here - the theme has no separate billing
 * intent); business gets account/zakelijk/bedrijf; find gets the general contact/vraag
 * words, since 'find' is this helper's catch-all query intent.
 *
 * @return array[] intent id => keywords.
 */
function theme2exsel_assist_intent_keywords_nl() {
	return array(
		'find'     => array( 'vinden', 'zoeken', 'zoekt', 'product', 'producten', 'artikel', 'artikelen', 'kopen', 'contact', 'vraag' ),
		'delivery' => array( 'levering', 'leveren', 'geleverd', 'bezorging', 'bezorgen', 'bezorgd', 'verzending', 'verzenden', 'verzonden', 'dropshipping', 'rechtstreeks', 'voorraad', 'levertijd' ),
		'returns'  => array( 'retour', 'retourneren', 'retourneert', 'geretourneerd', 'terugsturen', 'kapot', 'beschadigd', 'defect', 'omruilen' ),
		'warranty' => array( 'garantie', 'garanties', 'fabrieksgarantie', 'reparatie' ),
		'price'    => array( 'prijs', 'prijzen', 'offerte', 'korting', 'kosten', 'btw', 'factuur', 'facturen', 'tarief', 'hoeveelheid', 'minimum' ),
		'business' => array( 'account', 'zakelijk', 'bedrijf', 'registratie', 'registreren', 'krediet', 'voorwaarden', 'annuleren', 'bestelling', 'bestellen' ),
		'quote'    => array( 'lijst', 'winkelwagen', 'mandje', 'bewaard' ),
	);
}

/**
 * Registered per-locale keyword sets, by the locale registry's assistant_keyword_key
 * (inc/locale-registry.php). Add a locale's set here and give its registry row that key to
 * switch it on; every locale without one keeps matching English - a plain code fallback
 * rather than gettext, because these are literal matcher tokens, not user-facing strings.
 * translators: a locale row with no keyword set below runs theme2exsel_assist_intent_
 * keywords_en() - the assistant still understands English questions on that locale.
 *
 * @return array[] keyword_key ('en', 'nl', ...) => intent id => keywords.
 */
function theme2exsel_assist_intent_keyword_sets() {
	$sets = array(
		'en' => theme2exsel_assist_intent_keywords_en(),
		'nl' => theme2exsel_assist_intent_keywords_nl(),
		'nl_NL' => theme2exsel_assist_intent_keywords_nl(),
	);
	if ( function_exists( 'theme2exsel_generated_assistant_keyword_sets' ) ) {
		$sets = array_merge( $sets, theme2exsel_generated_assistant_keyword_sets() );
	}
	return $sets;
}

/**
 * The keyword set for a locale (registry key or code); falls back to English.
 *
 * @param string|null $locale A locale-registry key/code, or null for the current request.
 * @return array[] intent id => keywords.
 */
function theme2exsel_assist_intent_keywords_locale( $locale = null ) {
	$en   = theme2exsel_assist_intent_keywords_en();
	if ( ! function_exists( 'theme2exsel_locale_row' ) ) {
		return $en;                                       // registry not loaded: unchanged English behaviour
	}
	$row  = theme2exsel_locale_row( $locale );
	$key  = isset( $row['assistant_keyword_key'] ) ? (string) $row['assistant_keyword_key'] : 'en';
	$sets = theme2exsel_assist_intent_keyword_sets();
	return isset( $sets[ $key ] ) ? $sets[ $key ] : $en;
}

/**
 * Intents: id, label, the trade-term rows (by position) answered verbatim, and the keywords
 * a typed question maps on (per-locale since NL-LOC-THEME-G2-20260925; see
 * theme2exsel_assist_intent_keywords_locale()). Positions survive relabelling in the
 * Customizer.
 *
 * @return array[]
 */
function theme2exsel_assist_intents() {
	$kw = theme2exsel_assist_intent_keywords_locale();
	return array(
		array( 'find', __( 'Find a product', 'theme2exsel' ), array(), $kw['find'] ),
		array( 'delivery', __( 'Delivery', 'theme2exsel' ), array( 2 ), $kw['delivery'] ),
		array( 'returns', __( 'Returns', 'theme2exsel' ), array( 3, 6, 5 ), $kw['returns'] ),
		array( 'warranty', __( 'Warranty', 'theme2exsel' ), array( 7 ), $kw['warranty'] ),
		array( 'price', __( 'Getting a price', 'theme2exsel' ), array( 0, 1 ), $kw['price'] ),
		array( 'business', __( 'Ordering as a business', 'theme2exsel' ), array( 8, 0, 4 ), $kw['business'] ),
		array( 'quote', __( 'My quote list', 'theme2exsel' ), array(), $kw['quote'] ),
	);
}

/**
 * Intents as the script reads them.
 *
 * @return array[]
 */
function theme2exsel_assist_intents_public() {
	$out = array();
	foreach ( theme2exsel_assist_intents() as $it ) {
		$out[] = array(
			'id'    => $it[0],
			'label' => $it[1],
			'kw'    => $it[3],
		);
	}
	return $out;
}

/**
 * The same-origin endpoint for a future server-backed helper ('' = inactive).
 *
 * @return string
 */
function theme2exsel_assistant_endpoint() {
	// Remote answers cannot satisfy the in-process locale gate contract, so fail closed.
	return '';
}

/**
 * One verbatim term inside a helper answer.
 *
 * @param array $t Term row.
 * @return string Escaped HTML.
 */
function theme2exsel_assist_term_html( $t ) {
	$cite = $t['url'] ? '<a href="' . esc_url( $t['url'] ) . '">' . esc_html( $t['cite'] ) . '</a>' : esc_html( $t['cite'] );
	return '<div class="as__term"><p><b data-label>' . esc_html( $t['label'] ) . '.</b> <span data-text>' . esc_html( theme2exsel_term_text( $t ) ) . '</span></p>'
		/* translators: %s: clause link */
		. '<p class="as__cite">' . sprintf( esc_html__( 'Source: %s', 'theme2exsel' ), $cite ) . '</p></div>';
}

/**
 * The automated-helper disclosure with the human route (the enquiry email, else the contact
 * page) - shared by the floating helper and the product page Q&A. '' when no route exists.
 *
 * @param string $class Paragraph class.
 * @return string Escaped HTML.
 */
function theme2exsel_assist_disclosure_html( $class = 'as__disc' ) {
	$email = theme2exsel_enquiry_email();
	$route = '' !== $email ? 'mailto:' . $email : theme2exsel_contact_page_url();
	if ( '' === $route ) {
		return '';
	}
	$c     = theme2exsel_assist_copy();
	$label = '' !== $email ? $email : __( 'our contact page', 'theme2exsel' );
	return '<p class="' . esc_attr( $class ) . '">' . esc_html( $c['disclosure'] ) . ' <a href="' . esc_url( $route, array( 'mailto', 'http', 'https' ) ) . '">' . esc_html( $label ) . '</a></p>';
}

/**
 * The launcher, panel and terms templates. The launcher is hidden until the script runs, so
 * a page without JavaScript never shows a button that does nothing. The panel and the launcher
 * label carry data-nosnippet (Google honours it on section and span, not button) so search
 * results never quote the hidden helper text as the page snippet.
 *
 * @param string $kind Page kind.
 * @return string Escaped HTML.
 */
function theme2exsel_assistant_panel_html( $kind ) {
	$c     = theme2exsel_assist_copy();
	$email = theme2exsel_enquiry_email();
	$route = '' !== $email ? 'mailto:' . $email : theme2exsel_contact_page_url();
	$chips = '';
	$tpls  = '';
	foreach ( theme2exsel_assist_intents() as $it ) {
		$chips .= '<button type="button" class="as__chip" data-intent="' . esc_attr( $it[0] ) . '">' . esc_html( $it[1] ) . '</button>';
		$rows   = '';
		foreach ( $it[2] as $index ) {
			$t = theme2exsel_term( $index );
			if ( $t ) {
				$rows .= theme2exsel_assist_term_html( $t );
			}
		}
		if ( $rows ) {
			$tpls .= '<template id="as-t-' . esc_attr( $it[0] ) . '" data-terms><p class="as__who">' . esc_html( $c['from_terms'] ) . '</p>' . $rows . '</template>';
		}
	}
	return '<button type="button" class="as-launch" id="as-launch" aria-expanded="false" aria-controls="as-panel" hidden>' . theme2exsel_icon( 'help', '' ) . '<span data-nosnippet>' . esc_html( $c['launcher'] ) . '</span></button>'
		. '<section class="as" id="as-panel" data-nosnippet role="region" aria-labelledby="as-h" data-assistant-endpoint="' . esc_attr( theme2exsel_assistant_endpoint() ) . '" data-page="' . esc_attr( $kind ) . '" hidden>'
		. '<div class="as__head"><h2 id="as-h">' . esc_html( $c['title'] ) . '</h2>'
		. '<button type="button" class="as__x" id="as-close" aria-label="' . esc_attr( $c['close'] ) . '"><span aria-hidden="true">&times;</span></button></div>'
		. theme2exsel_assist_disclosure_html()
		. '<div class="as__intents" role="group" aria-label="' . esc_attr( $c['intents_label'] ) . '">' . $chips . '</div>'
		. '<div class="as__log" id="as-log" role="log" aria-live="polite" aria-label="' . esc_attr( $c['title'] ) . '"></div>'
		. '<form class="as__form" id="as-form"><label for="as-q">' . esc_html( $c['ask_label'] ) . '</label>'
		. '<div class="as__row"><input id="as-q" type="text" maxlength="200" autocomplete="off" enterkeyhint="send">'
		. '<button type="submit" class="btn btn--primary">' . esc_html( $c['ask_btn'] ) . '</button></div></form>'
		. '<p class="as__foot"><a id="as-mail" href="' . esc_url( $route, array( 'mailto', 'http', 'https' ) ) . '">' . esc_html( $c['foot'] ) . '</a></p>'
		. $tpls . '</section>';
}

/**
 * The mount point every non-product page carries, with the panel rendered inside it - only while
 * a human route exists (a valid enquiry email or a published contact page), because the helper
 * promises that a person replies to anything it cannot answer.
 * ctx: optional page context for the helper and the future endpoint (q on search, name on a
 * department page).
 *
 * @param string $kind Page kind.
 * @param array  $ctx  Context.
 */
function theme2exsel_assistant_slot( $kind, $ctx = array() ) {
	if ( ! theme2exsel_has_human_route() ) {
		return;                                         // no human to hand over to: no helper at all
	}
	$safe = array();
	foreach ( (array) $ctx as $k => $v ) {
		if ( is_string( $v ) && strlen( $v ) <= 120 && theme2exsel_dmcc_text_ok( $v ) ) {
			$safe[ sanitize_key( $k ) ] = $v;
		}
	}
	echo '<div id="assistant-slot" data-page="' . esc_attr( $kind ) . '" data-ctx="' . esc_attr( (string) wp_json_encode( $safe ) ) . '">'
		. theme2exsel_assistant_panel_html( $kind ) // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
		. '</div>';
}
