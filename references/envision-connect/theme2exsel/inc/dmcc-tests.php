<?php
/**
 * Regression suite for the DMCC gate port (inc/dmcc-gate.php). Not loaded by the theme: the
 * packager (package_theme.py) runs it with PHP and fails the build on any miss.
 *
 * Text cases come from the certified Python gate's own corpora - build_pdp_v2.self_test()
 * MUST_BLOCK / MUST_KEEP, negative_control_rev5 FORBIDDEN / POSITIVE and Codex's
 * codex_gate_corpus.json - and their expected output is the Python gate's verdict
 * (scrub_text, text_is_clean). The theme's urgency lexicon, identity names and HTML blocks
 * carry hand-set expectations. The adversarial matrices live in docs/dmcc-corpus.json and are run from it.
 *
 * Generated from the Python gate; regenerate rather than hand-edit.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Text cases: in, expected theme2exsel_dmcc_clean() output, expected text_ok, leads, source.
 *
 * @return array[]
 */
function theme2exsel_dmcc_test_cases() {
	return array(
		array( "4.1 out of 5 stars", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "5,482 ratings", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Customer Reviews 4.1", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Best Sellers Rank 24,942", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "#24,942 in Computers & Accessories", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Was \u{00A3}89.50", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "RRP \u{00A3}99", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Save 20% off", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "500+ bought in past month", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Customers also bought", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "\u{2605}\u{2605}\u{2605}\u{2605}\u{2606}", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "89,50 \u{20AC}", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "\$59.99", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "64,99\u{20AC}", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "was 89,50 EUR", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Rated 4.1 stars", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Customer rating: 4.1", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "89.50 GBP", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "4.10 out of 5 stars", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Customers\u{00A0}also bought", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Save twenty percent", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Save up to 70% with Instant Ink", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "starting at \u{00A3} 1.79 a month", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "GBP 89", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "now 59.99 USD", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "up to 70% off ink", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Rating 4.1/5", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "24,942 in Computers", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "20 percent off", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Save one fifth on ink", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Half-price ink", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Buy one get one free", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Price: 89.50", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Price GBP: 89.50", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "89 pounds", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "89.50 GBPs", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "GBP\u{200B}89.50", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "4.1 out of five", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "4.1-out-of-5", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "four stars", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "4.1 star hotel grade reviews", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Review score: 4.1", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Rated: excellent", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "4.1 / 10", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "1k reviews", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Over 500 units sold this month", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "No. 1 Best Seller", "No.", false, array(), "py self_test MUST_BLOCK" ),
		array( "Top-rated printer", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Only ninety-nine pounds", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Price: eighty-nine pounds", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "MSRP 99.99", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "four point eight out of five", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Customer feedback score: 98%", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Feedback score 99 out of 100", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Customer testimonial: Excellent printer", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "A verified buyer says it is excellent", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Amazon's Choice", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Amazon\u{2019}s Choice", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Climate Pledge Friendly", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Five hundred bought this month", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "500 purchased last month", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Twenty percent off", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "A third off the usual cost", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "MSRP: ninety-nine", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Starting from ten quid", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Recommended by 98% of customers", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "98% positive feedback", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "The customer wrote: absolutely love this printer", "", false, array(), "py self_test MUST_BLOCK" ),
		array( "Hotel-grade finish", "Hotel-grade finish", true, array(), "py self_test MUST_KEEP" ),
		array( "Commercial-grade paper path", "Commercial-grade paper path", true, array(), "py self_test MUST_KEEP" ),
		array( "Aviation-grade aluminium chassis", "Aviation-grade aluminium chassis", true, array(), "py self_test MUST_KEEP" ),
		array( "1080p", "1080p", true, array(), "py self_test MUST_KEEP" ),
		array( "720p video capture", "720p video capture", true, array(), "py self_test MUST_KEEP" ),
		array( "Full HD 1080p panel", "Full HD 1080p panel", true, array(), "py self_test MUST_KEEP" ),
		array( "4K 2160p output", "4K 2160p output", true, array(), "py self_test MUST_KEEP" ),
		array( "Reviewed by our team", "Reviewed by our team", true, array(), "py self_test MUST_KEEP" ),
		array( "Print speed up to 8.5 ppm", "Print speed up to 8.5 ppm", true, array(), "py self_test MUST_KEEP" ),
		array( "Save 20% of paper with duplex printing", "Save 20% of paper with duplex printing", true, array(), "py self_test MUST_KEEP" ),
		array( "Saves energy in sleep mode", "Saves energy in sleep mode", true, array(), "py self_test MUST_KEEP" ),
		array( "Two-sided printing", "Two-sided printing", true, array(), "py self_test MUST_KEEP" ),
		array( "Scan to email in one step", "Scan to email in one step", true, array(), "py self_test MUST_KEEP" ),
		array( "Ten-sheet output tray", "Ten-sheet output tray", true, array(), "py self_test MUST_KEEP" ),
		array( "Ninety-day media compatibility", "Ninety-day media compatibility", true, array(), "py self_test MUST_KEEP" ),
		array( "Twenty-five sheet input tray", "Twenty-five sheet input tray", true, array(), "py self_test MUST_KEEP" ),
		array( "Up to 1200X 1200 rendered dpi", "Up to 1200X 1200 rendered dpi", true, array(), "py self_test MUST_KEEP" ),
		array( "Rank and file staff", "Rank and file staff", true, array(), "py self_test MUST_KEEP" ),
		array( "Sustainability certificates: Yes", "Sustainability certificates: Yes", true, array(), "py self_test MUST_KEEP" ),
		array( "100 - 300 pages per month", "100 - 300 pages per month", true, array(), "py self_test MUST_KEEP" ),
		array( "EN 55032:2015+A11:2020 CLASS B", "EN 55032:2015+A11:2020 CLASS B", true, array(), "py self_test MUST_KEEP" ),
		array( "Choose printers made with at least 60% recycled plastic", "Choose printers made with at least 60% recycled plastic", true, array(), "py self_test MUST_KEEP" ),
		array( "Recommended duty cycle 100 - 300 pages", "Recommended duty cycle 100 - 300 pages", true, array(), "py self_test MUST_KEEP" ),
		array( "Maximum copy resolution 300 x 300 DPI", "Maximum copy resolution 300 x 300 DPI", true, array(), "py self_test MUST_KEEP" ),
		array( "Total carbon footprint 38 kg", "Total carbon footprint 38 kg", true, array(), "py self_test MUST_KEEP" ),
		array( "5.5 ppm", "5.5 ppm", true, array(), "py self_test MUST_KEEP" ),
		array( "35 sheets", "35 sheets", true, array(), "py self_test MUST_KEEP" ),
		array( "Reduces energy consumption by up to 20%", "Reduces energy consumption by up to 20%", true, array(), "py self_test MUST_KEEP" ),
		array( "Recommended for teams from 5 to 10 people", "Recommended for teams from 5 to 10 people", true, array(), "py self_test MUST_KEEP" ),
		array( "Prints at 20 pages per minute", "Prints at 20 pages per minute", true, array(), "py self_test MUST_KEEP" ),
		array( "Maximum duty cycle 1000 pages per month", "Maximum duty cycle 1000 pages per month", true, array(), "py self_test MUST_KEEP" ),
		array( "Number of users 3 user(s)", "Number of users 3 user(s)", true, array(), "py self_test MUST_KEEP" ),
		array( "1 GHz processor", "1 GHz processor", true, array(), "py self_test MUST_KEEP" ),
		array( "2 print heads", "2 print heads", true, array(), "py self_test MUST_KEEP" ),
		array( "Display diagonal 5.6 cm", "Display diagonal 5.6 cm", true, array(), "py self_test MUST_KEEP" ),
		array( "Ninety-nine pounds ninety-nine", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "from five pounds a month", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "89.50 ea.", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "89.50 p/u", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "89.50 inc. VAT", "VAT", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "99.99 excl. VAT", "VAT", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "89.50 + VAT", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "1.79/mo", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Price from 89.50", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Prices start at 89.50", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Cost: 89.50", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Usually 99.99", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Lowest price in 30 days: 89.50", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "89.50 sterling", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "8950p", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Retails at 99.99", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Half the price of a laser", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "4.1 (5,482)", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Feedback score 98.5%", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "5,482 testimonials", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Five thousand reviews", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Four point one out of five", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "TrustScore 4.6", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Excellent on Trustpilot", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "5-star rated", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "4.5-star average", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Avg. 4.1", "Avg.", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Reviewed 5,482 times", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "98% would recommend", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Recommended by 9 in 10 users", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Top 10 in Printers", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Ranks 3rd in inkjet printers", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Ranked third in its class", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "3,000 sold", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Over 3k sold", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "2,000+ purchased last week", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Loved by thousands", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Selling fast", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Overall Pick", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Prime eligible", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "20% less than last month", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Twenty per cent off", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "A fifth off", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Reduced to clear", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Clearance", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Deal of the day", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Lightning deal", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Special offer", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Multi-buy saving", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "3 for 2", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Two for one", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Cheapest online", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Lowest price guaranteed", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Price match promise", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Voucher code SAVE20", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Promotional pricing", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Introductory price", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Limited time offer", "", false, array(), "negative_control_rev5 FORBIDDEN" ),
		array( "Up to 1200 x 1200 rendered dpi", "Up to 1200 x 1200 rendered dpi", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "Recommended duty cycle 100 - 300 pages per month", "Recommended duty cycle 100 - 300 pages per month", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "Rank and file staff can operate it", "Rank and file staff can operate it", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "USB 2.0 adds a signalling rate of 480 Mbit/s", "USB 2.0 adds a signalling rate of 480 Mbit/s", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "A scanning head with 300 sensors per inch", "A scanning head with 300 sensors per inch", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "1 MHz is 1 million cycles per second", "1 MHz is 1 million cycles per second", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "Media weight 60 - 300 g/m2", "Media weight 60 - 300 g/m2", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "Paper tray holds 60 sheets", "Paper tray holds 60 sheets", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "One-Year Limited Warranty", "One-Year Limited Warranty", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "Uses up to 20% less energy in sleep mode", "Uses up to 20% less energy in sleep mode", true, array(), "negative_control_rev5 POSITIVE" ),
		array( "30 credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Thirty credits payable", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Redeem for forty tokens", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Pay with twenty reward points", "", false, array(), "codex_gate_corpus corpus" ),
		array( "A mere sixty per unit", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Eighty excluding VAT", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Eighty including VAT", "", false, array(), "codex_gate_corpus corpus" ),
		array( "VAT extra at checkout", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Seventy net each", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Ninety gross per carton", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Ask about our keenest terms", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Nobody undersells us", "", false, array(), "codex_gate_corpus corpus" ),
		array( "We beat any competitor quotation", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Unbeatable value on every order", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Our most affordable printer", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Pay less when you order more", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Bulk savings available", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Seasonal markdown available", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Complimentary second printer with purchase", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Three for the cost of two", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Note moyenne excellente", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Avis clients exceptionnels", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Quatre etoiles sur cinq", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Vier von fuenf Sternen", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Kundenbewertung ausgezeichnet", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Cinco estrellas de cinco", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Valutazione eccellente", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Tres bien note par les acheteurs", "", false, array(), "codex_gate_corpus corpus" ),
		array( "\u{1F31F}\u{1F31F}\u{1F31F}\u{1F31F}\u{1F31F}", "", false, array(), "codex_gate_corpus corpus" ),
		array( "\u{1F320}\u{1F320}\u{1F320}\u{1F320}\u{1F320}", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Ninety percent recommend this printer", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Thousands of satisfied owners", "", false, array(), "codex_gate_corpus corpus" ),
		array( "The favourite of professional buyers", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Our most popular printer", "", false, array(), "codex_gate_corpus corpus" ),
		array( "First choice among office buyers", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Outsells every competing model", "", false, array(), "codex_gate_corpus corpus" ),
		array( "A runaway sales success", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Hundreds sold daily", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Third most purchased printer", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Orders are flooding in", "", false, array(), "codex_gate_corpus corpus" ),
		array( "5 credits per month", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30 tokens per unit", "", false, array(), "codex_gate_corpus corpus" ),
		array( "45 net per carton", "", false, array(), "codex_gate_corpus corpus" ),
		array( "5 pages per minute for five credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "\u{00A3}5 per month", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Five pounds per month payable", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Twenty credits monthly", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Get a quarter back on every purchase", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Only fifty tokens today", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Exclusive member savings", "", false, array(), "codex_gate_corpus corpus" ),
		array( "No reviews but cheapest online", "", false, array(), "codex_gate_corpus corpus" ),
		array( "No ratings and lowest price guaranteed", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Bargain available on request", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Clearance stock on enquiry", "", false, array(), "codex_gate_corpus corpus" ),
		array( "No reviews but loved by millions", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Special offers are not published elsewhere", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Reviews available on request", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Prime delivery on enquiry", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Selling fast but no reviews", "", false, array(), "codex_gate_corpus corpus" ),
		array( "No prices shown but top 2 in printers", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30/crate", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30.00/each", "", false, array(), "codex_gate_corpus corpus" ),
		array( "(30) credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30: credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30\u{00A0}credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "\u{2460} token buys this printer", "", false, array(), "codex_gate_corpus corpus" ),
		array( "30/- each", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Thirty per device plus tax", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Only 2000 credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "12345678 credits", "", false, array(), "codex_gate_corpus corpus" ),
		array( "7 credits with USB connectivity", "", false, array(), "codex_gate_corpus corpus" ),
		array( "7 tokens for A4 paper", "", false, array(), "codex_gate_corpus corpus" ),
		array( "A 7 credit payment", "", false, array(), "codex_gate_corpus corpus" ),
		array( "99 tokens; 4800 dpi", "4800 dpi", false, array(), "codex_gate_corpus corpus" ),
		array( "90% satisfaction", "", false, array(), "codex_gate_corpus corpus" ),
		array( "99% approval from owners", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Rank: sixth in printers", "", false, array(), "codex_gate_corpus corpus" ),
		array( "The nation\u{2019}s favourite printer", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Highest scoring choice in its class", "", false, array(), "codex_gate_corpus corpus" ),
		array( "No reviews; ask about our keenest terms", "No reviews;", false, array(), "codex_gate_corpus corpus" ),
		array( "Pay in four interest-free instalments", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Your wallet will thank you", "", false, array(), "codex_gate_corpus corpus" ),
		array( "You will not find a better deal", "", false, array(), "codex_gate_corpus corpus" ),
		array( "5 coins per minute", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Rent this printer for six a week", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Five stars awarded by owners", "", false, array(), "codex_gate_corpus corpus" ),
		array( "98 percent positive responses", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Five-star customer favourite", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Five hundred happy customers", "", false, array(), "codex_gate_corpus corpus" ),
		array( "Accuracy tolerance 0.2 \u{00B1} 0.05 mm", "Accuracy tolerance 0.2 \u{00B1} 0.05 mm", true, array(), "codex_gate_corpus positives" ),
		array( "Supply voltage 220 to 240 V at 50 to 60 Hz", "Supply voltage 220 to 240 V at 50 to 60 Hz", true, array(), "codex_gate_corpus positives" ),
		array( "Operating humidity 20 to 80 % RH", "Operating humidity 20 to 80 % RH", true, array(), "codex_gate_corpus positives" ),
		array( "Storage temperature -20 to +60 \u{00B0}C", "Storage temperature -20 to +60 \u{00B0}C", true, array(), "codex_gate_corpus positives" ),
		array( "Optical density 3.2 Dmax", "Optical density 3.2 Dmax", true, array(), "codex_gate_corpus positives" ),
		array( "Acoustic pressure 48 dB(A)", "Acoustic pressure 48 dB(A)", true, array(), "codex_gate_corpus positives" ),
		array( "Scanner depth 24 bit input and 8 bit output", "Scanner depth 24 bit input and 8 bit output", true, array(), "codex_gate_corpus positives" ),
		array( "Network IEEE 802.11 b/g/n", "Network IEEE 802.11 b/g/n", true, array(), "codex_gate_corpus positives" ),
		array( "Certified to EN 62368-1:2014+A11:2017", "Certified to EN 62368-1:2014+A11:2017", true, array(), "codex_gate_corpus positives" ),
		array( "Manufacturer part CF259A#B19", "Manufacturer part CF259A#B19", true, array(), "codex_gate_corpus positives" ),
		array( "Duty cycle from 200 to 1500 pages per month", "Duty cycle from 200 to 1500 pages per month", true, array(), "codex_gate_corpus positives" ),
		array( "Throughput 12 originals per minute", "Throughput 12 originals per minute", true, array(), "codex_gate_corpus positives" ),
		array( "Dimensions 428 \u{00D7} 332 \u{00D7} 200 mm; mass 4.82 kg", "Dimensions 428 \u{00D7} 332 \u{00D7} 200 mm; mass 4.82 kg", true, array(), "codex_gate_corpus positives" ),
		array( "Power draw 0.07 kWh per week", "Power draw 0.07 kWh per week", true, array(), "codex_gate_corpus positives" ),
		array( "Minimum line width 0.1 mm at 600 dpi", "Minimum line width 0.1 mm at 600 dpi", true, array(), "codex_gate_corpus positives" ),
		array( "Aspect ratio 16:9", "Aspect ratio 16:9", true, array(), "codex_gate_corpus positives" ),
		array( "Typical MTBF 50,000 h", "Typical MTBF 50,000 h", true, array(), "codex_gate_corpus positives" ),
		array( "Paper sizes A4, A5 and B5", "Paper sizes A4, A5 and B5", true, array(), "codex_gate_corpus positives" ),
		array( "ADF holds 35 originals", "ADF holds 35 originals", true, array(), "codex_gate_corpus positives" ),
		array( "Scanning scale 25 to 400 percent", "Scanning scale 25 to 400 percent", true, array(), "codex_gate_corpus positives" ),
		array( "Save one third of paper with booklet printing", "Save one third of paper with booklet printing", true, array(), "codex_gate_corpus positives" ),
		array( "A quarter less energy in sleep mode", "A quarter less energy in sleep mode", true, array(), "codex_gate_corpus positives" ),
		array( "2 print heads support bidirectional printing", "2 print heads support bidirectional printing", true, array(), "codex_gate_corpus positives" ),
		array( "Operating altitude up to 2000 metres", "Operating altitude up to 2000 metres", true, array(), "codex_gate_corpus positives" ),
		array( "1.5 m USB cable included", "1.5 m USB cable included", true, array(), "codex_gate_corpus positives" ),
		array( "Supports TLS 1.2 and TLS 1.3", "Supports TLS 1.2 and TLS 1.3", true, array(), "codex_gate_corpus positives" ),
		array( "Media thickness 0.3 \u{00B1} 0.1 mm", "Media thickness 0.3 \u{00B1} 0.1 mm", true, array(), "codex_gate_corpus positives" ),
		array( "Processor cache 512 KiB", "Processor cache 512 KiB", true, array(), "codex_gate_corpus positives" ),
		array( "Data path uses 32 lanes", "Data path uses 32 lanes", true, array(), "codex_gate_corpus positives" ),
		array( "Paper feed supports 10 postcards", "Paper feed supports 10 postcards", true, array(), "codex_gate_corpus positives" ),
		array( "Available for GBP 89.", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Was GBP 120.", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Only three left.", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Rated five stars.", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "\u{00A3}  89", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "480 Mbit/s", "480 Mbit/s", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "4 Port USB C Hub 10Gbps", "4 Port USB C Hub 10Gbps", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "2-Sided Printing", "2-Sided Printing", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "1 x Black", "1 x Black", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "No ratings are shown on this page.", "No ratings are shown on this page.", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Hub 10 GBP", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "3 packs for 12", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "4 for 89", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "5 per seat", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "30 for the pack", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Open Frame Server Rack, 4 Post Adjustable Depth - 10 Pack", "Open Frame Server Rack, 4 Post Adjustable Depth - 10 Pack", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "12U 19\u{2033} wall mount cabinet for 2.5in drives", "12U 19\u{2032}\u{2032} wall mount cabinet for 2.5in drives", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Only 3 in stock at 89", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Thunderbolt 3 compatible, PCI Express 2.1 x4", "Thunderbolt 3 compatible, PCI Express 2.1 x4", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "GeForce RTX 5080 graphics card", "GeForce RTX 5080 graphics card", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Great printer. Rated 4.1 out of 5 stars. Prints A4.", "Great printer. Prints A4.", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Trade department. Hurry, only 3 left! Factual description.", "Trade department. Factual description.", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "USB 3 port", "USB 3 port", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "\u{FF27}\u{FF22}\u{FF30} 89", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "\u{FFE1}89", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Supports Windows 11 and macOS 14", "Supports Windows 11 and macOS 14", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "HP 305 Black Ink Cartridge", "HP 305 Black Ink Cartridge", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "ISO 216 A4 paper", "ISO 216 A4 paper", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Stub Printer 4220e", "Stub Printer 4220e", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "5 to 7 days", "5 to 7 days", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Next day for 9.99", "", false, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Bulk Buy Deals", "Bulk Buy Deals", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Computers & Accessories", "Computers & Accessories", true, array(), "SITE-G-R1 card / Codex T2X-003 probes" ),
		array( "Philips Evnia 5000 computer monitor", "Philips Evnia 5000 computer monitor", true, array( "Philips", "27M2C5200W/00" ), "py self_test leads" ),
		array( "Philips 5000", "Philips 5000", true, array( "Philips", "27M2C5200W/00" ), "py self_test leads" ),
		array( "Lenovo ThinkPad 5000", "", false, array( "Philips", "27M2C5200W/00" ), "py self_test leads" ),
		array( "Philips 5000 for 89", "", false, array( "Philips", "27M2C5200W/00" ), "py self_test leads" ),
		array( "Save 50", "", false, array( "Save", "Discount 50" ), "py self_test leads" ),
		array( "Discount 50", "", false, array( "Save", "Discount 50" ), "py self_test leads" ),
		array( "HP DeskJet 4220e Wireless", "HP DeskJet 4220e Wireless", true, array( "HP", "588K4B#629" ), "py self_test leads" ),
		array( "Hurry, order today.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Limited time: order now.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Limited stock - buy now", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "While stocks last.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "5 people are viewing this item.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Twelve people are viewing this printer.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Only 2 left in stock.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Trending in printers.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Almost gone.", "", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Paper guide on the left side.", "Paper guide on the left side.", true, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Time-limited firmware support.", "Time-limited firmware support.", true, array(), "theme urgency lexicon (SITE-G-R1)" ),
		array( "Trade department. Hurry, only 3 left! Factual description.", "Trade department. Factual description.", false, array(), "theme urgency lexicon (SITE-G-R1)" ),
	);
}

/**
 * Identity cases: name, leads, expected theme2exsel_identity_ok().
 *
 * @return array[]
 */
function theme2exsel_dmcc_identity_cases() {
	return array(
		array( "Bulk Buy Deals", array(), false ),
		array( "Daily Deals", array(), false ),
		array( "Best Sellers", array(), false ),
		array( "Clearance", array(), false ),
		array( "Limited stock - buy now", array(), false ),
		array( "Printer - Was GBP 120", array(), false ),
		array( "Lenovo ThinkPad 5000", array(), false ),
		array( "Computers & Accessories", array(), true ),
		array( "Printers", array(), true ),
		array( "HP 305 Black Ink Cartridge", array(), true ),
		array( "Stub Printer 4220e", array( "Acme", "588K4B#629" ), true ),
		array( "Philips Evnia 5000 computer monitor", array( "Philips", "27M2C5200W/00" ), true ),
		array( "4 Port USB C Hub 10Gbps", array(), true ),
		array( "GeForce RTX 5080 graphics card", array(), true ),
	);
}

/**
 * HTML cases: in, expected theme2exsel_dmcc_clean_html() output.
 *
 * @return array[]
 */
function theme2exsel_dmcc_html_cases() {
	return array(
		array( "<p>Save 20% today on this printer.</p><p>A plain factual sentence.</p>", "<p>A plain factual sentence.</p>" ),
		array( "<div>Only 3 left.</div><div>Prints A4.</div>", "<div>Prints A4.</div>" ),
		array( "<h1>Customers love this printer.</h1><h1>Duplex printer</h1>", "<h1>Duplex printer</h1>" ),
		array( "<table><tr><th>Rated five stars.</th><td>20 ppm</td></tr></table>", "<table><tr><td>20 ppm</td></tr></table>" ),
		array( "<p>Fast <span>and quiet.</span> <span>Hurry</span>, order today.</p><p>Prints A4.</p>", "<p>Prints A4.</p>" ),
		array( "<p><span>Only 2 left.</span></p><p><span>Quiet mode</span></p>", "<p><span>Quiet mode</span></p>" ),
		array( "<figure><img src=\"a.jpg\" alt=\"\"><figcaption>Top rated by IT buyers.</figcaption></figure><figure><figcaption>Front view</figcaption></figure>", "<figure><img src=\"a.jpg\" alt=\"\"></figure><figure><figcaption>Front view</figcaption></figure>" ),
		array( "<div><section><div><p>Was <strong>\u{00A3}99</strong>, now \u{00A3}79.</p><p>USB 2.0 port.</p></div>Only 2 left in stock. Colour output.</section></div>", "<div><section><div><p>USB 2.0 port.</p></div>Colour output.</section></div>" ),
		array( "<ul><li>Prints, copies and scans.</li><li>Was \u{00A3}99, now \u{00A3}79.</li></ul>", "<ul><li>Prints, copies and scans.</li></ul>" ),
		array( "Loose text. Rated 4.1 stars.", "Loose text." ),
		array( "<p>No star ratings or customer reviews are displayed.</p>", "<p>No star ratings or customer reviews are displayed.</p>" ),
		array( "<div>Customers <strong>love</strong> this printer.<p>Specifications follow.</p></div>", "<div><p>Specifications follow.</p></div>" ),
		array( "<div>Customers <em><strong>love</strong></em> <span>this <b>printer</b></span>.<p>Specifications follow.</p>Plain text after.</div>", "<div><p>Specifications follow.</p>Plain text after.</div>" ),
		array( "<table><tr><th>Top <b>rated</b> by buyers.<div>Paper handling</div></th><td>20 ppm</td></tr></table>", "<table><tr><th><div>Paper handling</div></th><td>20 ppm</td></tr></table>" ),
		array( "<figure><figcaption>Loved <span>by</span> offices.<p>Front view.</p></figcaption></figure>", "<figure><figcaption><p>Front view.</p></figcaption></figure>" ),
		array( "<div>Prints A4. Hurry, order today.<p>Duplex.</p></div>", "<div>Prints A4.<p>Duplex.</p></div>" ),
	);
}

/**
 * The frozen adversarial corpus: docs/dmcc-corpus.json cases (phrase, expected KEEP|DROP, source, class).
 *
 * @return array[]
 */
function theme2exsel_dmcc_corpus() {
	$file = dirname( __DIR__ ) . '/docs/dmcc-corpus.json';
	$data = is_readable( $file ) ? json_decode( (string) file_get_contents( $file ), true ) : null; // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents -- a local theme file.
	return ( is_array( $data ) && isset( $data['cases'] ) && is_array( $data['cases'] ) ) ? $data['cases'] : array();
}

/**
 * Run every case.
 *
 * @return array passed, total, failures[], corpus size
 */
function theme2exsel_dmcc_run_tests() {
	$fail           = array();
	$total          = 0;
	$en_gb_total    = 0;
	$en_gb_failures = 0;
	foreach ( theme2exsel_dmcc_test_cases() as $c ) {
		theme2exsel_gate_leads( $c[3] );
		$out = theme2exsel_dmcc_clean( $c[0] );
		$ok  = theme2exsel_dmcc_text_ok( $c[0] );
		theme2exsel_gate_leads( array() );
		++$total;
		++$en_gb_total;
		if ( $out !== $c[1] || $ok !== $c[2] ) {
			++$en_gb_failures;
			$fail[] = array( 'in' => $c[0], 'want' => $c[1], 'got' => $out, 'want_ok' => $c[2], 'got_ok' => $ok, 'src' => $c[4] );
		}
	}
	// the frozen adversarial corpus (docs/dmcc-corpus.json): one source for the suite and the doc
	$corpus = theme2exsel_dmcc_corpus();
	if ( ! $corpus ) {
		$fail[] = array( 'src' => 'docs/dmcc-corpus.json missing or unreadable' );
	}
	foreach ( $corpus as $c ) {
		++$total;
		$want_ok = 'KEEP' === $c['expected'];
		// A case with no 'locale' key (every pre-existing entry) runs the exact, unchanged
		// en-GB path below - byte-for-byte the same assertion as before this locale field
		// existed. Only a case tagged for a registered locale (NL-LOC-THEME-G2-20260925: the
		// nl_NL B2B misleading-advertising gate) takes the locale-dispatched path, which
		// checks is_clean() only - that gate has no numeric-binder / scrub_text() concept.
		$locale = isset( $c['locale'] ) ? (string) $c['locale'] : 'en_GB';
		if ( 'en_GB' === $locale ) {
			++$en_gb_total;
			$ok  = theme2exsel_dmcc_text_ok( $c['phrase'] );
			$out = theme2exsel_dmcc_clean( $c['phrase'] );
			if ( $ok !== $want_ok || ( $want_ok ? $out !== theme2exsel_gate_norm( $c['phrase'] ) : '' !== $out ) ) {
				++$en_gb_failures;
				$fail[] = array( 'in' => $c['phrase'], 'want' => $c['expected'], 'got_ok' => $ok, 'got' => $out, 'src' => 'corpus: ' . $c['source'] );
			}
		} else {
			$direct_ok = theme2exsel_gate_is_clean_locale( $c['phrase'], $locale );
			$ok        = theme2exsel_dmcc_text_ok( $c['phrase'], $locale );
			$out       = theme2exsel_dmcc_clean( $c['phrase'], $locale );
			if ( $direct_ok !== $want_ok || $ok !== $want_ok || ( $want_ok ? $out !== theme2exsel_gate_norm( $c['phrase'] ) : '' !== $out ) ) {
				$fail[] = array( 'in' => $c['phrase'], 'want' => $c['expected'], 'direct_ok' => $direct_ok, 'got_ok' => $ok, 'got' => $out, 'src' => 'production corpus(' . $locale . '): ' . $c['source'] );
			}
		}
	}
	foreach ( theme2exsel_dmcc_identity_cases() as $c ) {
		++$total;
		++$en_gb_total;
		if ( theme2exsel_identity_ok( $c[0], $c[1] ) !== $c[2] ) {
			++$en_gb_failures;
			$fail[] = array( 'in' => $c[0], 'want_ok' => $c[2], 'src' => 'identity' );
		}
	}
	foreach ( theme2exsel_dmcc_html_cases() as $c ) {
		++$total;
		++$en_gb_total;
		$got = theme2exsel_dmcc_clean_html( $c[0] );
		if ( $got !== $c[1] ) {
			++$en_gb_failures;
			$fail[] = array( 'in' => $c[0], 'want' => $c[1], 'got' => $got, 'src' => 'html' );
		}
	}
	return array(
		'passed'   => $total - count( $fail ),
		'total'    => $total,
		'failures' => $fail,
		'corpus'   => count( $corpus ),
		'en_gb'    => array(
			'passed' => $en_gb_total - $en_gb_failures,
			'total'  => $en_gb_total,
		),
	);
}
