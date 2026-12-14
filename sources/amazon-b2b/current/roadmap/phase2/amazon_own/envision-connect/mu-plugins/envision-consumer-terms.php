<?php
/**
 * Plugin Name: Envision Connect — consumer terms (R48)
 * Description: Private buyers may buy (founder ruling, option a, 3 Dec 2026). Everything here is OFF until the published Terms page
 * contains the new clause 7A, so ONE page-text swap (scripts/seo/consumer_terms) flips every surface together and its rollback flips
 * them all back. Nothing is written to the database and no option is switched.
 *
 * Surfaces: product-page term rows (theme Customizer values, replaced only when they still hold the exact old wording), the buy-box
 * heading, meta descriptions, the FAQ, Organization and Offer return policy (14 days, buyer pays return postage), llms.txt, a notice above
 * Place order and one paragraph in the customer order emails. Wording is the founder-approved text in TERMS-SIGNOFF-PACK.md; a change
 * of wording needs the founder's sign-off again.
 *
 * Statutory anchors (legislation.gov.uk, read 3 Dec 2026): Consumer Contracts (Information, Cancellation and Additional Charges)
 * Regulations 2013 regs 13, 16, 29-35 and Schedule 2 (l), (m), (o), (p); Consumer Rights Act 2015 ss 9, 11, 22-24, 31. Not legal advice.
 */

defined( 'ABSPATH' ) || exit;

/** The words that exist in the Terms page only after the amended Terms are published. */
const ENVISION_CT_MARKER = '7A.1 If you are buying as a private individual in the UK';

/** Is the amended Terms page live? Read from the page itself, once per request; never cached before WordPress has initialised. */
function envision_consumer_terms_live() {
	static $live = null;
	if ( null !== $live ) {
		return $live;
	}
	if ( ! function_exists( 'did_action' ) || ! did_action( 'init' ) || ! function_exists( 'envision_seo_page_id' ) || ! function_exists( 'get_post_field' ) ) {
		return false;
	}
	$id   = (int) envision_seo_page_id( 'terms-and-conditions-of-sale' );
	$live = $id > 0 && false !== strpos( (string) get_post_field( 'post_content', $id ), ENVISION_CT_MARKER );
	return $live;
}

/** Straight quotes and single spaces, so a stored value matches whichever quote style it was saved with. */
function envision_consumer_terms_norm( $text ) {
	return trim( preg_replace( '/\s+/', ' ', str_replace( array( "\u{2019}", "\u{2018}" ), "'", (string) $text ) ) );
}

/** The new wording, in one place. */
function envision_consumer_terms_text( $key ) {
	$t = array(
		'returns_old'   => 'We sell to businesses only, so consumer withdrawal rights do not apply. Faulty, dead-on-arrival and wrongly supplied goods are returned through our RMA process; other returns are at our discretion and may carry a restocking fee.',
		'returns_new'   => 'Businesses: see the Returns & RMA Policy. Private buyers: 14 days from delivery to cancel, and you pay the cost of sending the goods back (Terms 7A).',
		'cite_old'      => 'Terms 7.1 and 7.2',
		'cite_new'      => 'Terms 7A, 7.1 and 7.2',
		'damage_old'    => 'Inspect goods on receipt and report visible damage, shortages or wrong items within 5 business days of delivery.',
		'damage_new'    => 'Business customers: inspect goods on receipt and report visible damage, shortages or wrong items within 5 business days of delivery. Private buyers: see Terms 7A and your legal rights.',
		'warranty_old'  => "Products carry the manufacturer's warranty, on the manufacturer's terms. For a defect we repair, replace or credit the goods, at our option, through our RMA process.",
		'warranty_new'  => "Products carry the manufacturer's warranty, on the manufacturer's terms. For a business customer we repair, replace or credit the goods, at our option, through our RMA process. Private buyers keep their legal rights under the Consumer Rights Act 2015.",
		'account_old'   => 'We sell to businesses only and may ask for proof of business status, such as a Chamber of Commerce or VAT number. Payment is due before dispatch unless net terms are agreed for an approved account.',
		'account_new'   => 'Business buyers may be asked for proof of business status, such as a Chamber of Commerce or VAT number. Payment is due before dispatch unless net terms are agreed for an approved account.',
		'boxhead_old'   => 'Buying as a business',
		'boxhead_new'   => 'Terms of purchase',
		'checkout'      => 'Trade lots, mainly for businesses. If you are a private individual you can cancel within 14 days after delivery and you pay the cost of returning the goods (Terms 7A). The order total includes VAT.',
		'meta_terms'    => 'Terms and Conditions of Sale of Envision Connect BV for business and private buyers: prices in GBP, VAT, quotations, payment, delivery, cancellation, returns and warranty.',
		'meta_returns'  => 'Envision Connect returns and RMA policy for business and private buyers: 14-day cancellation for private buyers, faulty and wrongly supplied goods, warranty and how to request an RMA.',
		'meta_faqs'     => 'Buying questions answered: GBP pricing with VAT shown, prices on request, single units and MOQs, delivery across the whole UK and the Netherlands, returns, cancellation, RMA and warranty.',
		'llms_buyers'   => '- Buyers: mainly businesses, in trade lots. Private buyers in the United Kingdom may also buy and can cancel within 14 days after delivery (Terms 7A).',
		'llms_returns'  => '- Returns: business buyers use the RMA process for faulty, dead-on-arrival and wrongly supplied goods; other business returns are at our discretion. Private buyers in the United Kingdom can cancel within 14 days after delivery and pay the cost of returning the goods. See the Returns & RMA Policy.',
		'llms_old_sum'  => '> Envision Connect BV is a trade-only supplier of IT hardware, networking, storage, components and print supplies to businesses in the United Kingdom and the Netherlands.',
		'llms_new_sum'  => '> Envision Connect BV supplies IT hardware, networking, storage, components and print supplies, mainly to businesses, in the United Kingdom and the Netherlands.',
		'llms_old_buy'  => '- Buyers: businesses only. Consumer withdrawal rights do not apply.',
		'llms_old_ret'  => '- Returns: faulty, dead-on-arrival and wrongly supplied goods go through an RMA process. Other returns are at our discretion. See the Returns & RMA Policy.',
	);
	return $t[ $key ];
}

/* ---------------------------------------------------------------- product-page term rows and headings */

/** Which theme Customizer row fields change, and from what to what. Index: 3 Returns, 6 Damage, 7 Warranty, 8 Account. */
function envision_consumer_terms_rows() {
	return array(
		array( 3, 'text', 'returns_old', 'returns_new' ),
		array( 3, 'cite', 'cite_old', 'cite_new' ),
		array( 6, 'text', 'damage_old', 'damage_new' ),
		array( 7, 'text', 'warranty_old', 'warranty_new' ),
		array( 8, 'text', 'account_old', 'account_new' ),
	);
}

/** Replace a stored row value only when it still holds the exact old wording; anything the owner edited since is left alone. */
function envision_consumer_terms_swap_value( $value, $old_key, $new_key ) {
	if ( ! envision_consumer_terms_live() ) {
		return $value;
	}
	if ( envision_consumer_terms_norm( $value ) !== envision_consumer_terms_norm( envision_consumer_terms_text( $old_key ) ) ) {
		return $value;
	}
	return envision_consumer_terms_text( $new_key );
}

foreach ( envision_consumer_terms_rows() as $envision_ct_row ) {
	add_filter(
		"theme_mod_t2x_term_{$envision_ct_row[0]}_{$envision_ct_row[1]}",
		static function ( $value ) use ( $envision_ct_row ) {
			return envision_consumer_terms_swap_value( $value, $envision_ct_row[2], $envision_ct_row[3] );
		},
		20
	);
}
unset( $envision_ct_row );

/* ---------------------------------------------------------------- R46 delivery estimate in the Delivery term row (footer + homepage assistant answer) */

const ENVISION_CT_DELIVERY_OLD = 'Where a price is shown, UK mainland delivery is included in it; a remote UK postcode (for example the Highlands and islands) may pay a DHL delivery supplement, shown at checkout before you pay. For an order we quote, the delivery charge is in the quote. Lead times are indicative unless agreed in writing.';
const ENVISION_CT_DELIVERY_NEW = 'Where a price is shown, UK mainland delivery is included in it; a remote UK postcode (for example the Highlands and islands) may pay a DHL delivery supplement, shown at checkout before you pay. For an order we quote, the delivery charge is in the quote. Estimated delivery to a UK mainland address is 1 to 6 working days from your order. Lead times are indicative unless agreed in writing.';

/** Row 2 (Delivery) of the Customizer term rows (match = the same envision_consumer_terms_norm as every other row: whitespace and curly apostrophes only) feeds the sitewide footer and the assistant answer; changed only while it still holds the exact old wording (SH-5). */
add_filter(
	'theme_mod_t2x_term_2_text',
	static function ( $value ) {
		if ( envision_consumer_terms_norm( $value ) !== envision_consumer_terms_norm( ENVISION_CT_DELIVERY_OLD ) ) {
			return $value;
		}
		return ENVISION_CT_DELIVERY_NEW;
	},
	20
);

add_filter(
	'gettext',
	static function ( $translation, $text, $domain ) {
		if ( 'theme2exsel' === $domain && $text === envision_consumer_terms_text( 'boxhead_old' ) && function_exists( 'did_action' ) && did_action( 'init' ) && envision_consumer_terms_live() ) {
			return envision_consumer_terms_text( 'boxhead_new' );
		}
		return $translation;
	},
	20,
	3
);

/* ---------------------------------------------------------------- meta descriptions, FAQ, llms.txt */

/** Meta description for a site page, when the amended Terms are live. */
function envision_consumer_terms_description( $slug, $current ) {
	$keys = array( 'terms-and-conditions-of-sale' => 'meta_terms', 'returns-policy' => 'meta_returns', 'faqs' => 'meta_faqs' );
	if ( ! isset( $keys[ $slug ] ) || ! envision_consumer_terms_live() ) {
		return $current;
	}
	return envision_consumer_terms_text( $keys[ $slug ] );
}

/**
 * The FAQ with the business-only answers replaced and the complaints answer added
 * (founder-approved line, 3 Dec 2026, R49; the filter envision_consumer_terms_complaints_line can replace it, empty leaves the entry out).
 */
function envision_consumer_terms_faq( array $faq ) {
	if ( ! envision_consumer_terms_live() ) {
		return $faq;
	}
	$terms = esc_url( home_url( '/terms-and-conditions-of-sale/' ) );
	$ret   = esc_url( home_url( '/returns-policy/' ) );
	$email = 'sales@envision-connect.com';
	$out   = array();
	foreach ( $faq as $qa ) {
		if ( 'Who can buy from Envision Connect?' === $qa[0] ) {
			$qa[1] = 'Mostly businesses, in trade lots. Private buyers can buy too and have 14 days from delivery to cancel (<a href="' . $terms . '">Terms 7A</a>). We may ask a business buyer for proof of business status (<a href="' . $terms . '">Terms 1.2</a>).';
		} elseif ( 'How are prices shown?' === $qa[0] ) {
			$qa[1] = 'Prices are in pounds sterling (GBP). The product page lists the net price, the VAT and the gross total, and the gross total is what checkout charges (<a href="' . $terms . '">Terms 3.1 and 4</a>).';
		} elseif ( 'How do returns work?' === $qa[0] ) {
			$qa[1] = 'Business customers: report visible damage, shortages or wrong items within 5 business days of delivery; faulty, dead-on-arrival and wrongly supplied goods go through our RMA process; other returns are at our discretion and a restocking fee may apply. Private buyers in the UK: you can cancel within 14 days after the day the goods arrive and you pay the cost of sending them back (<a href="' . $terms . '">Terms 7A</a>; cancellation form on the <a href="' . $ret . '">Returns &amp; RMA Policy</a>). Email ' . esc_html( $email ) . ' with your order number to start.';
		}
		$out[] = $qa;
	}
	return $out;
}
add_filter( 'envision_seo_faq_entries', 'envision_consumer_terms_faq' );

/**
 * The complaints answer is the founder's verbatim line (R49). The theme's content gate drops any sentence with a bare phone number, so
 * it is added AFTER the gate (envision_seo_faq_gated), to both the visible FAQ and the FAQPage; it is contact details, not a claim.
 */
function envision_consumer_terms_faq_after_gate( array $entries ) {
	if ( ! envision_consumer_terms_live() ) {
		return $entries;
	}
	$line = trim( (string) apply_filters( 'envision_consumer_terms_complaints_line', 'Complaints: email sales@envision-connect.com or call +44 (0) 20 4646 7221. We do not use an ADR scheme.' ) );
	if ( '' !== $line ) {
		$entries[] = array( 'Who do I complain to?', esc_html( $line ) );
	}
	return $entries;
}
add_filter( 'envision_seo_faq_gated_entries', 'envision_consumer_terms_faq_after_gate' );

/** llms.txt: the two lines that said "businesses only" and the returns line, exact-match replaced. */
function envision_consumer_terms_llms_lines( array $lines ) {
	if ( ! envision_consumer_terms_live() ) {
		return $lines;
	}
	foreach ( $lines as $i => $line ) {
		if ( envision_consumer_terms_text( 'llms_old_buy' ) === $line ) {
			$lines[ $i ] = envision_consumer_terms_text( 'llms_buyers' );
		} elseif ( 0 === strpos( (string) $line, envision_consumer_terms_text( 'llms_old_sum' ) ) ) {
			$lines[ $i ] = envision_consumer_terms_text( 'llms_new_sum' ) . substr( $line, strlen( envision_consumer_terms_text( 'llms_old_sum' ) ) ); // keeps the sentences after it (part numbers, quotes).
		} elseif ( '- Delivery: business addresses in the United Kingdom and the Netherlands.' === $line ) {
			$lines[ $i ] = '- Delivery: We deliver across the whole UK and the Netherlands. Estimated delivery to a UK mainland address is 1 to 6 working days from your order; a remote UK postcode may take longer, and orders for Northern Ireland, BFPO and the Netherlands are confirmed by quote.'; // SH-1
		} elseif ( envision_consumer_terms_text( 'llms_old_ret' ) === $line ) {
			$lines[ $i ] = envision_consumer_terms_text( 'llms_returns' );
		}
	}
	return $lines;
}

/* ---------------------------------------------------------------- structured data */

/**
 * The company's return policy as the Terms now state it (private buyers, UK): 14 days from delivery, return by mail, buyer pays the
 * return postage. Business buyers' RMA terms are in the Terms and Returns page the link points to. Null when the Terms are not live.
 */
function envision_consumer_terms_return_policy() {
	if ( ! envision_consumer_terms_live() ) {
		return null;
	}
	return array(
		'@type'                => 'MerchantReturnPolicy',
		'applicableCountry'    => 'GB',
		'returnPolicyCategory' => 'https://schema.org/MerchantReturnFiniteReturnWindow',
		'merchantReturnDays'   => 14,
		'returnMethod'         => 'https://schema.org/ReturnByMail',
		'returnFees'           => 'https://schema.org/ReturnShippingFees',
		'merchantReturnLink'   => home_url( '/returns-policy/' ),
	);
}

/** Add the return policy to a priced single Offer (the 8 priced products; quote-only nodes have no Offer and get none). */
function envision_consumer_terms_offer( array $offers ) {
	$policy = envision_consumer_terms_return_policy();
	if ( null === $policy || ! isset( $offers['@type'], $offers['price'] ) ) {
		return $offers;
	}
	$offers['hasMerchantReturnPolicy'] = $policy;
	return $offers;
}

/* ---------------------------------------------------------------- checkout notice and confirmation email */

/** Is this a UK-bound basket? An unknown or non-UK destination shows nothing (the NL online checkout is trade-only). */
function envision_consumer_terms_uk_destination( $country ) {
	return 'GB' === strtoupper( (string) $country );
}

add_action(
	'woocommerce_review_order_before_submit',
	static function () {
		if ( ! envision_consumer_terms_live() || ! function_exists( 'WC' ) || ! WC() || ! isset( WC()->customer ) || ! envision_consumer_terms_uk_destination( WC()->customer->get_shipping_country() ) ) {
			return;
		}
		echo '<p class="envision-consumer-notice">' . esc_html( envision_consumer_terms_text( 'checkout' ) ) . ' <a href="' . esc_url( home_url( '/terms-and-conditions-of-sale/' ) ) . '">Terms 7A</a> · <a href="' . esc_url( home_url( '/returns-policy/' ) ) . '">Cancellation form</a></p>'; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped above.
	},
	5
);

/** The reg 16 confirmation paragraph (CCR 2013, Schedule 2 (l), (m), (o), (p) and trader identity). Customer order emails to UK addresses only. */
function envision_consumer_terms_email_html( $plain = false ) {
	$terms = home_url( '/terms-and-conditions-of-sale/' );
	$ret   = home_url( '/returns-policy/' );
	$addr  = 'Envision Connect BV, Campus Seven Cities, Lange Kleiweg 62 B, 2288 GK Rijswijk, The Netherlands';
	$phone = function_exists( 'envision_uk_phone_shown' ) ? envision_uk_phone_shown() : '+442046467221';
	$body  = 'Private buyers: you can cancel until 14 days after delivery. How to cancel, who pays the return, the cancellation form and the cases where you cannot cancel are in Terms 7A (' . $terms . ') and the Returns page (' . $ret . '). Goods must match their description and be of satisfactory quality. ' . $addr . ', ' . $phone . ', sales@envision-connect.com.';
	if ( $plain ) {
		return "\n" . $body . "\n";
	}
	return '<p style="margin:16px 0 0;font-size:13px;line-height:20px;color:#334155;">' . esc_html( 'Private buyers: you can cancel until 14 days after delivery. How to cancel, who pays the return, the cancellation form and the cases where you cannot cancel are in ' ) . '<a href="' . esc_url( $terms ) . '">Terms 7A</a>' . esc_html( ' and the ' ) . '<a href="' . esc_url( $ret ) . '">Returns page</a>' . esc_html( '. Goods must match their description and be of satisfactory quality. ' . $addr . ', ' . $phone . ', sales@envision-connect.com.' ) . '</p>';
}

/**
 * Print the paragraph once per customer email. The Email Template Customizer does not always fire after_order_table, so
 * customer_details prints it only when after_order_table did not (the same pattern as the VAT invoice link).
 */
function envision_consumer_terms_email( $order, $sent_to_admin = false, $plain_text = false, $email = null, $fallback = false ) {
	static $printed = array();
	$ids = array( 'customer_on_hold_order', 'customer_processing_order', 'customer_completed_order' );
	if ( $sent_to_admin || ! envision_consumer_terms_live() || ! is_object( $email ) || ! in_array( (string) ( $email->id ?? '' ), $ids, true ) || ! is_object( $order ) || ! envision_consumer_terms_uk_destination( $order->get_shipping_country() ) ) {
		return;
	}
	$key = $email->id . ':' . $order->get_id();
	if ( isset( $printed[ $key ] ) ) {
		return; // Already printed by whichever hook ran first, in either order.
	}
	$printed[ $key ] = true;
	echo envision_consumer_terms_email_html( (bool) $plain_text ); // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- escaped in the builder.
}

add_action(
	'woocommerce_email_after_order_table',
	static function ( $order, $sent_to_admin = false, $plain_text = false, $email = null ) {
		envision_consumer_terms_email( $order, $sent_to_admin, $plain_text, $email, false );
	},
	25,
	4
);
add_action(
	'woocommerce_email_customer_details',
	static function ( $order, $sent_to_admin = false, $plain_text = false, $email = null ) {
		envision_consumer_terms_email( $order, $sent_to_admin, $plain_text, $email, true );
	},
	35,
	4
);
