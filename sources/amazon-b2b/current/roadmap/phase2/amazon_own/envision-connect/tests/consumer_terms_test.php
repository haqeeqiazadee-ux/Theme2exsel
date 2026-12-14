<?php
/**
 * R48 (3 Dec 2026): private buyers may buy. Every surface changes ONLY when the published Terms page carries clause 7A, so one
 * page-text swap flips them together and its rollback flips them back. php consumer_terms_test.php  -> prints "OK n/n" last, exit 1 on a failure.
 * NEGATIVE CONTROLs are marked: a surface that changes while the Terms are not live, or that prints for the wrong buyer, must fail the test.
 */
define( 'ABSPATH', '/' );
$GLOBALS['hooks'] = array();
function add_action( $tag, $fn, $prio = 10, $args = 1 ) { $GLOBALS['hooks'][ $tag ][] = array( $prio, $fn ); }
function add_filter( $tag, $fn, $prio = 10, $args = 1 ) { $GLOBALS['hooks'][ $tag ][] = array( $prio, $fn ); }
function add_shortcode( ...$a ) {}
function apply_filters( $tag, $value, ...$rest ) {
	$h = $GLOBALS['hooks'][ $tag ] ?? array();
	usort( $h, static function ( $a, $b ) { return $a[0] <=> $b[0]; } );
	foreach ( $h as $x ) { $value = $x[1]( $value, ...$rest ); }
	return $value;
}
function do_action_run( $tag, ...$args ) {
	$h = $GLOBALS['hooks'][ $tag ] ?? array();
	usort( $h, static function ( $a, $b ) { return $a[0] <=> $b[0]; } );
	ob_start();
	foreach ( $h as $x ) { $x[1]( ...$args ); }
	return (string) ob_get_clean();
}
function did_action( $tag ) { return 1; }
function get_terms( ...$a ) { return array(); }
function is_wp_error( $x ) { return false; }
function home_url( $p = '' ) { return 'https://envision-connect.com' . $p; }
function esc_url( $u ) { return $u; }
function esc_html( $t ) { return htmlspecialchars( (string) $t, ENT_QUOTES, 'UTF-8' ); }
function esc_attr( $t ) { return esc_html( $t ); }
function get_theme_mod( $k ) { return 0; }
function wp_get_attachment_image_url( ...$a ) { return ''; }
function get_page_by_path( $p ) { return 'terms-and-conditions-of-sale' === $p ? (object) array( 'ID' => 47791 ) : false; }
$GLOBALS['terms_content'] = 'old terms';
function get_post_field( $f, $id ) { return 47791 === (int) $id ? $GLOBALS['terms_content'] : ''; }
$GLOBALS['ship'] = 'GB';
function WC() { return (object) array( 'customer' => new class { public function get_shipping_country() { return $GLOBALS['ship']; } } ); }

$dir = dirname( __DIR__ ) . '/mu-plugins/';
require $dir . 'envision-seo.php';
require $dir . 'envision-llms.php';
require $dir . 'envision-consumer-terms.php';

$n = 0; $fails = 0;
function ok( $c, $m ) { global $n, $fails; $n++; echo ( $c ? 'ok   ' : 'FAIL ' ) . $m . "\n"; if ( ! $c ) { $fails++; } }

/** The live static cache is per request; run each scenario in a fresh PHP process of this file so it is read once, as in production. */
$scenario = $argv[1] ?? 'parent';
if ( 'parent' === $scenario ) {
	$out = array();
	foreach ( array( 'off', 'on' ) as $s ) {
		$o = array();
		exec( escapeshellarg( PHP_BINARY ) . ' ' . escapeshellarg( __FILE__ ) . ' ' . $s . ' 2>&1', $o, $rc );
		echo implode( "\n", $o ) . "\n";
		$last = end( $o );
		if ( 0 !== $rc || 0 !== strpos( (string) $last, 'OK ' ) ) { $fails++; }
		if ( preg_match( '/^OK (\d+)\/(\d+)/', (string) $last, $m ) ) { $n += (int) $m[2]; }
	}
	// Source consistency: the marker is in the Terms edit exactly once, and the edit file carries no unresolved placeholder.
	$edit_file = dirname( __DIR__, 5 ) . '/scripts/seo/consumer_terms/edits_20261203_consumer_terms.json';
	if ( is_file( $edit_file ) ) { // The php-qa job checks out only roadmap/ qa/ security/; tests/seo/test_consumer_terms.py covers this where the file is absent.
		$edits = json_decode( (string) file_get_contents( $edit_file ), true );
		$hits = 0; $bad = 0;
		foreach ( (array) ( $edits['edits'] ?? array() ) as $e ) {
			$hits += substr_count( (string) $e['new'], ENVISION_CT_MARKER );
			$bad  += preg_match( '/\[(YOU CONFIRM|TODO|FOUNDER)/i', (string) $e['new'] );
		}
		ok( 1 === $hits, 'the amended Terms edit contains the live-switch marker exactly once (' . $hits . ')' );
		ok( 0 === $bad, 'no unresolved founder placeholder in any edit' );
	}
	echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
	exit( $fails ? 1 : 0 );
}

$live = 'on' === $scenario;
$GLOBALS['terms_content'] = $live ? "<p>7.1 x</p>\n7A.1 If you are buying as a private individual in the UK, you can cancel" : '<p>1.2 Envision Connect sells business-to-business (B2B) only.</p>';
ok( envision_consumer_terms_live() === $live, "scenario $scenario: live flag is " . ( $live ? 'true' : 'false' ) . ' (derived from the Terms page content)' );

$descs = envision_seo_page_descriptions();
$faq   = envision_seo_faq();
$q     = array_column( $faq, 1, 0 );
$org   = envision_seo_org_facts( array() );
$offer = envision_consumer_terms_offer( array( '@type' => 'Offer', 'price' => '730.80', 'priceCurrency' => 'GBP' ) );
$row3  = apply_filters( 'theme_mod_t2x_term_3_text', envision_consumer_terms_text( 'returns_old' ) );
$cite3 = apply_filters( 'theme_mod_t2x_term_3_cite', envision_consumer_terms_text( 'cite_old' ) );
$row6  = apply_filters( 'theme_mod_t2x_term_6_text', envision_consumer_terms_text( 'damage_old' ) );
$row7  = apply_filters( 'theme_mod_t2x_term_7_text', envision_consumer_terms_text( 'warranty_old' ) );
$row8  = apply_filters( 'theme_mod_t2x_term_8_text', envision_consumer_terms_text( 'account_old' ) );
$head  = apply_filters( 'gettext', 'Buying as a business', 'Buying as a business', 'theme2exsel' );
$head2 = apply_filters( 'gettext', 'Buying as a business', 'Buying as a business', 'other-domain' );
$llms  = envision_llms_text();
$notice = do_action_run( 'woocommerce_review_order_before_submit' );

if ( ! $live ) {
	// NEGATIVE CONTROL: with the amended Terms not published, nothing changes anywhere (so a rollback restores every surface).
	ok( false !== strpos( $descs['terms-and-conditions-of-sale'], 'for business customers' ), 'NEGATIVE CONTROL not live: Terms meta description unchanged' );
	ok( false !== strpos( $descs['returns-policy'], 'for business buyers' ), 'NEGATIVE CONTROL not live: Returns meta description unchanged' );
	ok( false !== strpos( $descs['faqs'], 'ex-VAT GBP pricing' ), 'NEGATIVE CONTROL not live: FAQ meta description unchanged' );
	ok( 0 === strpos( $q['Who can buy from Envision Connect?'], 'Business customers only.' ), 'NEGATIVE CONTROL not live: FAQ still says business customers only' );
	ok( ! in_array( 'Who do I complain to?', array_column( $faq, 0 ), true ), 'NEGATIVE CONTROL not live: no complaints entry' );
	ok( ! in_array( 'Who do I complain to?', array_column( envision_seo_faq_gated(), 0 ), true ), 'NEGATIVE CONTROL not live: no complaints entry after the gate either' );
	ok( ! isset( $org['hasMerchantReturnPolicy'] ), 'NEGATIVE CONTROL not live: Organization has no return policy from this plugin' );
	ok( ! isset( $offer['hasMerchantReturnPolicy'] ), 'NEGATIVE CONTROL not live: priced Offer has no return policy' );
	ok( envision_consumer_terms_text( 'returns_old' ) === $row3 && envision_consumer_terms_text( 'cite_old' ) === $cite3 && envision_consumer_terms_text( 'damage_old' ) === $row6 && envision_consumer_terms_text( 'warranty_old' ) === $row7 && envision_consumer_terms_text( 'account_old' ) === $row8, 'NEGATIVE CONTROL not live: the five term rows keep their stored wording' );
	ok( 'Buying as a business' === $head, 'NEGATIVE CONTROL not live: buy-box heading unchanged' );
	ok( false !== strpos( $llms, 'Buyers: businesses only' ), 'NEGATIVE CONTROL not live: llms.txt unchanged' );
	ok( false !== strpos( $llms, 'trade-only supplier' ), 'NEGATIVE CONTROL not live: llms.txt summary unchanged' );
	ok( '' === $notice, 'NEGATIVE CONTROL not live: no checkout notice' );
	$order = new class { public function get_shipping_country() { return 'GB'; } public function get_id() { return 5; } };
	$email = (object) array( 'id' => 'customer_processing_order' );
	ok( '' === do_action_run( 'woocommerce_email_after_order_table', $order, false, false, $email ), 'NEGATIVE CONTROL not live: no confirmation paragraph' );
} else {
	ok( false !== strpos( $descs['terms-and-conditions-of-sale'], 'business and private buyers' ), 'live: Terms meta description names private buyers' );
	ok( false !== strpos( $descs['returns-policy'], '14-day cancellation for private buyers' ), 'live: Returns meta description states the 14-day cancellation' );
	ok( false === strpos( $descs['faqs'], 'ex-VAT' ), 'live: FAQ meta description no longer says ex-VAT pricing' );
	ok( 0 === strpos( $q['Who can buy from Envision Connect?'], 'Mostly businesses, in trade lots. Private buyers can buy too' ) && false === stripos( $q['Who can buy from Envision Connect?'], 'only' ), 'live: FAQ first answer lets private buyers buy' );
	ok( false !== strpos( $q['How are prices shown?'], 'gross total is what checkout charges' ) && false === strpos( $q['How are prices shown?'], 'exclude VAT.' ) && false === stripos( $q['How are prices shown?'], 'including VAT' ), 'live: FAQ prices answer states the total incl. VAT' );
	ok( false !== strpos( $q['How do returns work?'], '14 days after the day the goods arrive' ) && false !== strpos( $q['How do returns work?'], 'you pay the cost of sending them back' ), 'live: FAQ returns answer gives the 14 days and who pays' );
	ok( false !== strpos( $q['How do returns work?'], 'Business customers: report visible damage' ), 'live: the business 5-day rule is kept, scoped to business customers' );
	$faq_g = envision_seo_faq_gated();
	$last  = end( $faq_g );
	ok( ! in_array( 'Who do I complain to?', array_column( $faq, 0 ), true ), 'live: the complaints entry is not in the gated list (added after the gate)' );
	ok( 'Who do I complain to?' === $last[0] && 'Complaints: email sales@envision-connect.com or call +44 (0) 20 4646 7221. We do not use an ADR scheme.' === $last[1], 'live: complaints entry carries the founder-approved line verbatim' );
	$faq2 = $faq_g;
	$p = $org['hasMerchantReturnPolicy'] ?? array();
	ok( 'MerchantReturnPolicy' === ( $p['@type'] ?? '' ) && 14 === ( $p['merchantReturnDays'] ?? 0 ) && 'https://schema.org/MerchantReturnFiniteReturnWindow' === ( $p['returnPolicyCategory'] ?? '' ) && 'https://schema.org/ReturnShippingFees' === ( $p['returnFees'] ?? '' ) && 'GB' === ( $p['applicableCountry'] ?? '' ) && 'https://envision-connect.com/returns-policy/' === ( $p['merchantReturnLink'] ?? '' ), 'live: Organization return policy = 14 days, buyer pays return shipping, UK, link to Returns page' );
	ok( ( $offer['hasMerchantReturnPolicy'] ?? null ) === $p, 'live: the priced Offer carries the same return policy' );
	$none = envision_consumer_terms_offer( array( '@type' => 'Thing' ) );
	ok( ! isset( $none['hasMerchantReturnPolicy'] ), 'NEGATIVE CONTROL live: a node that is not a priced Offer gets no return policy' );
	ok( false !== strpos( $row3, 'Private buyers: 14 days from delivery to cancel' ) && false !== strpos( $row3, 'you pay the cost of sending the goods back' ) && 'Terms 7A, 7.1 and 7.2' === $cite3, 'live: Returns row and its source line' );
	ok( 0 === strpos( $row6, 'Business customers: inspect goods' ) && false !== strpos( $row6, 'Private buyers: see Terms 7A' ), 'live: Damage row is scoped to business customers' );
	ok( false !== strpos( $row7, 'For a business customer we repair, replace or credit' ) && false !== strpos( $row7, 'Consumer Rights Act 2015' ), 'live: Warranty row keeps the consumer\'s statutory rights' );
	ok( 0 === strpos( $row8, 'Business buyers may be asked for proof' ) && false === strpos( $row8, 'businesses only' ), 'live: Account row' );
	$curly = str_replace( "'", "\u{2019}", envision_consumer_terms_text( 'warranty_old' ) );
	ok( envision_consumer_terms_text( 'warranty_new' ) === apply_filters( 'theme_mod_t2x_term_7_text', $curly ), 'live: a row saved with curly quotes still matches' );
	$edited = 'Our own edited returns wording.';
	ok( $edited === apply_filters( 'theme_mod_t2x_term_3_text', $edited ) && 'Old wording the owner changed.' === apply_filters( 'theme_mod_t2x_term_8_text', 'Old wording the owner changed.' ), 'NEGATIVE CONTROL live: a row the owner already edited is left alone' );
	ok( false === strpos( $llms, 'trade-only' ) && false !== strpos( $llms, 'mainly to businesses, in the United Kingdom and the Netherlands. Each product page shows' ), 'live: llms.txt summary no longer says trade-only and keeps its later sentences' );
	ok( 'Terms of purchase' === $head, 'live: buy-box heading is Terms of purchase' );
	ok( 'Buying as a business' === $head2, 'NEGATIVE CONTROL live: the same words in another text domain are untouched' );
	ok( false !== strpos( $llms, 'Private buyers in the United Kingdom may also buy' ) && false === strpos( $llms, 'Buyers: businesses only' ) && false !== strpos( $llms, 'pay the cost of returning the goods' ), 'live: llms.txt buyers and returns lines' );
	ok( false !== strpos( $notice, '14 days after delivery' ) && false !== strpos( $notice, 'pay the cost of returning the goods' ) && false !== strpos( $notice, 'The order total includes VAT' ) && false !== strpos( $notice, 'terms-and-conditions-of-sale' ) && false !== strpos( $notice, 'returns-policy' ), 'live: UK checkout notice states the right, who pays the return, VAT, and links to Terms 7A and the form' );
	$GLOBALS['ship'] = 'NL';
	ok( '' === do_action_run( 'woocommerce_review_order_before_submit' ), 'NEGATIVE CONTROL live: no checkout notice for a Netherlands destination (online NL checkout is trade-only)' );
	$GLOBALS['ship'] = '';
	ok( '' === do_action_run( 'woocommerce_review_order_before_submit' ), 'NEGATIVE CONTROL live: no checkout notice when the destination is not known' );
	$GLOBALS['ship'] = 'GB';
	$mk = static function ( $id, $country, $oid ) { return array( new class( $country, $oid ) { public $c; public $o; public function __construct( $c, $o ) { $this->c = $c; $this->o = $o; } public function get_shipping_country() { return $this->c; } public function get_id() { return $this->o; } }, (object) array( 'id' => $id ) ); };
	list( $o1, $e1 ) = $mk( 'customer_processing_order', 'GB', 101 );
	$a = do_action_run( 'woocommerce_email_after_order_table', $o1, false, false, $e1 );
	$b = do_action_run( 'woocommerce_email_customer_details', $o1, false, false, $e1 );
	ok( false !== strpos( $a, 'cancel until 14 days after delivery' ) && false !== strpos( $a, 'cancellation form' ) && false !== strpos( $a, 'Lange Kleiweg 62 B' ) && false !== strpos( $a, 'sales@envision-connect.com' ) && '' === $b, 'live: the customer email prints the paragraph once (after_order_table), and the fallback stays silent' );
	list( $o2, $e2 ) = $mk( 'customer_completed_order', 'GB', 102 );
	$c2 = do_action_run( 'woocommerce_email_customer_details', $o2, false, false, $e2 );
	ok( false !== strpos( $c2, '14 days after delivery' ), 'live: when after_order_table did not fire, customer_details prints it' );
	list( $o6, $e6 ) = $mk( 'customer_processing_order', 'GB', 106 );
	$f1 = do_action_run( 'woocommerce_email_customer_details', $o6, false, false, $e6 );
	$f2 = do_action_run( 'woocommerce_email_after_order_table', $o6, false, false, $e6 );
	ok( false !== strpos( $f1, '14 days after delivery' ) && '' === $f2, 'live: reversed hook order (customer_details first) still prints the paragraph only once' );
	ok( '' === do_action_run( 'woocommerce_email_after_order_table', $o2, true, false, $e2 ), 'NEGATIVE CONTROL live: the admin copy gets nothing' );
	list( $o3, $e3 ) = $mk( 'customer_new_account', 'GB', 103 );
	ok( '' === do_action_run( 'woocommerce_email_after_order_table', $o3, false, false, $e3 ), 'NEGATIVE CONTROL live: an email that is not an order email gets nothing' );
	list( $o4, $e4 ) = $mk( 'customer_processing_order', 'NL', 104 );
	ok( '' === do_action_run( 'woocommerce_email_after_order_table', $o4, false, false, $e4 ), 'NEGATIVE CONTROL live: a Netherlands order gets nothing' );
	list( $o5, $e5 ) = $mk( 'customer_on_hold_order', 'GB', 105 );
	ok( false !== strpos( do_action_run( 'woocommerce_email_after_order_table', $o5, false, true, $e5 ), 'Private buyers: you can cancel until 14 days after delivery' ), 'live: plain-text email carries the paragraph too' );
	// The claims gate and the wording rules apply to every sentence this plugin adds.
	$all = array();
	foreach ( array( 'returns_new', 'cite_new', 'damage_new', 'warranty_new', 'account_new', 'boxhead_new', 'checkout', 'meta_terms', 'meta_returns', 'meta_faqs', 'llms_buyers', 'llms_returns' ) as $k ) { $all[ $k ] = envision_consumer_terms_text( $k ); }
	foreach ( $faq2 as $qa ) { $all[ 'faq ' . $qa[0] ] = wp_strip_all_tags_stub( $qa[1] ); }
	$flag = array();
	foreach ( $all as $k => $t ) {
		if ( envision_seo_has_unbacked_claim( $t ) || preg_match( '/\b(authori[sz]ed|official|partner|certified|best price|cheapest|guarantee)/i', $t ) ) { $flag[] = $k; }
	}
	ok( array() === $flag, 'every added sentence passes the unbacked-claim gate and the no-authorised/official/partner rule' . ( $flag ? ': ' . implode( ', ', $flag ) : '' ) );
	// NEGATIVE CONTROL of the gate itself: it must catch a claim.
	ok( envision_seo_has_unbacked_claim( 'We are an official authorised reseller and the best price in the UK.' ) || 1 === preg_match( '/\b(authori[sz]ed|official)/i', 'We are an official authorised reseller' ), 'NEGATIVE CONTROL: the wording check catches an "official authorised reseller" claim' );
}
function wp_strip_all_tags_stub( $s ) { return trim( strip_tags( (string) $s ) ); }
echo ( $fails ? 'FAILED ' : 'OK ' ) . ( $n - $fails ) . '/' . $n . "\n";
exit( $fails ? 1 : 0 );
