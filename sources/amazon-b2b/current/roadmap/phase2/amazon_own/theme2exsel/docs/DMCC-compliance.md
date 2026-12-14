# What theme2exsel never renders, and why

The theme is built for business-to-business (trade-only) selling under the Digital Markets, Competition and Consumers Act
2024 (DMCC) Schedule 20 banned practices and the CMA's guidance (CMA207 unfair commercial
practices, CMA208 fake reviews, CMA209 price transparency, the March 2026 guidance on AI agents).
It removes the patterns a marketplace-style theme usually ships with, at the source, and keeps
CSS backstops in case a plugin prints them anyway.

| Never rendered | Why | Where it is enforced |
|---|---|---|
| Sale flash / "Sale!" badge | An urgency and discount cue with no reference price the buyer can check | `inc/dmcc.php`: loop and single sale-flash hooks removed, `woocommerce_sale_flash` returns nothing, `woocommerce_product_is_on_sale` is false for shoppers |
| Struck-through "was" price (`<del>`) | Reference pricing that is not a genuine recent price misleads (CMA209) | `woocommerce_format_sale_price` returns only the current price; `<del>` stripped from price HTML; CSS backstop `del{display:none}` |
| Star ratings, review counts, review tab | Ratings are only lawful when genuine and complete (Schedule 20 para 13, CMA208); the store publishes none | Rating hooks removed, `woocommerce_product_get_rating_html` empty, reviews and review ratings switched off, review tab unset, comments closed on products, no `aggregateRating` in structured data, rating widgets unregistered, CSS backstop `.star-rating{display:none}` |
| "Best seller", "Deal", "Top rated", "Popular", "Trending" badges and rails | Social proof without sales data is a false claim (para 20) | No badge markup anywhere; no best-sellers or deals rail on the home page; a category, department, menu item or brand whose name is a promotion or fails the content gate is never shown - not in the department strip (assigned menu or fallback), footer, hero, home cards, category tree, breadcrumb or search refinements (`theme2exsel_identity_ok`) |
| Rating / popularity sorting | Sorting by social proof implies a ranking the store does not publish | Removed from the orderby list and from ordering arguments |
| Countdowns, "only N left", "N people viewing", "hurry" | False urgency (para 7, para 20) | Never printed; store text containing them is dropped sentence by sentence (below) |
| Any price while *Show prices* is off (the default) | The frozen trade model is price on enquiry: a quoted price is per customer | Price HTML empty on catalogue and product pages; "Price on enquiry" in its place; no Offer in structured data; price sorts removed |
| A price in a presentation the destination's rule does not allow, a guessed presentation, or a VAT figure the theme worked out itself | Founder ruling D3 (2026-09-25; the store is B2B-only, D2): GB and NL show the price excluding VAT with the VAT amount listed separately; every other destination shows one total price; the US shows its sales-tax breakdown. amazon-b2b is the price/VAT authority (`config/exsel_destination_commerce_contract.json`) | Every storefront price goes through `theme2exsel_render_price()` (`inc/price-presentation.php`). The presentation comes from the amazon-b2b offer (`price_presentation`, cross-checked against rule `FOUNDER-D3-PRICE-PRESENTATION-20260925`, contract INV-09), else from the region layer's `ff_region_price_presentation()`, else the page says "Price on enquiry" - never a guessed presentation. An offer whose shape, money representation, sums or rule identity fail is not rendered. Offer amounts are integer minor units printed with decimals = exponent (no rounding, no conversion, no VAT arithmetic); without an offer the figures are WooCommerce's own excl./incl. prices. *Show prices* cannot be switched on unless WooCommerce calculates tax (Customizer refusal + admin notice), and stays on enquiry without a destination presentation (admin notice); the visible price equals the structured-data Offer for the locale's default destination |
| A placeholder or zero price in structured data | Merchant Center and Google require a real price; a placeholder misleads | An Offer is emitted only with prices on and a price above zero |
| An automated answer presented as a person, or one that invents facts | CMA AI-agents guidance: disclose AI use, no misleading price or availability claims, human escalation | The helper is labelled "automated" on every answer, answers only from the page's own content and the trade terms (cited by clause), says so when it cannot answer and offers a person (the enquiry email, else the Customizer contact page). The product page's Q&A search is the same kind of helper: it carries the same "automated helper" disclosure and human route. With no human route neither is rendered and no page claims that "a person replies" or promises to answer a sent question |
| Remote fonts, scripts or trackers | Not a DMCC rule: a privacy and performance rule of this theme | Every asset is a theme file: no third-party request at page load; manufacturer documents open on demand as plain links (see README "No third-party requests") |
| A basket, checkout or account total in a presentation other than the destination's | Founder ruling D3 (replaces the former VAT-inclusive lock) | Those pages render WooCommerce (and so any price) only while WooCommerce calculates tax ("Enable tax rates and calculations") and the request's destination has a price presentation (`theme2exsel_cart_prices_ready()`); WooCommerce's shop and basket tax display is then driven by the presentation (all inclusive: including tax; net + VAT and US: excluding tax, tax on its own line). Otherwise they show "Basket unavailable until pricing is configured" and an admin notice says which condition is missing |

## B2B-only exception: GB prices excluding VAT (founder rulings D2 + D3, 2026-09-25)

Until 2026-09-25 every priced page showed a VAT-inclusive price, because the Price Marking
Order and the DMCC price-transparency rules (CMA209) require an invitation to purchase made to
**consumers** to show the total price including VAT. The founder has since ruled that the store
serves **business customers only** (D2) and that GB and NL - the two destinations where the
seller holds a VAT registration - show the price excluding VAT with the VAT amount listed
separately (D3). Business-to-business price displays are outside the consumer price-indication
rules, and an ex-VAT price with the VAT stated alongside is the usual trade presentation, so for
GB the theme now renders `net_plus_vat`: the listing shows the net price with "excl. VAT"; the
buy box adds a "VAT" line and "Total incl. VAT". This is a deliberate, documented exception
resting on the B2B-only ruling. It is recorded as a founder ruling, not a counsel opinion (see
`.control-room/founder-actions/NL-LOC-decisions-20260925.md`); if the store ever sells to
consumers again, GB must return to a VAT-inclusive presentation through the amazon-b2b rule table
(the theme renders whatever presentation the offer carries and needs no code change).

Nothing else in this document is relaxed by the exception: no sale flash, no was-price, no
ratings, reviews, badges or urgency, no price while *Show prices* is off, no placeholder Offer,
no rating or popularity sort, and the store-text content gate keeps refusing price wording in
product copy ("89.50 + VAT", "99.99 excl. VAT" and the rest of the corpus still drop). The price
component is the only place a price, VAT line or tax label is printed.

## Store-entered text

Store owners type product titles, short descriptions, descriptions, category descriptions,
spec values and delivery text. The theme runs a faithful PHP port of the certified content gate
(`inc/dmcc-gate.php`, ported from `build_pdp_v2.py`) over everything it prints from them
(`theme2exsel_dmcc_clean` / `theme2exsel_dmcc_clean_html`): the same normalisation (NFKC,
non-breaking and zero-width spaces), the same hard patterns (currency symbols, ISO codes and
currency words before or after a number, spelled-out numbers, was / RRP / save / off / discount
wording, ratings, stars, reviews, rank, best-seller vocabulary), the same collocation lexicon
with its per-match absence exemption ("no ratings are shown" is a disclosure, not a rating),
and the same numeric binder: every number must bind to a unit, a count noun or an identifier
("USB 3", "Thunderbolt 3", "RTX 5080", "ISO 216") or its sentence goes. On top of the Python
gate the theme adds an urgency lexicon ("hurry", "limited time / stock", "only N left",
"N people are viewing", "while stocks last"). A failing sentence - or paragraph, list item or
table cell - is dropped whole, never rewritten. Spec rows named price, rating, review, rank,
score, MSRP or RRP are never shown. `inc/dmcc-tests.php` holds the regression suite (cases from
the Python gate's self-test and negative-control corpora) and runs the frozen adversarial corpus
`docs/dmcc-corpus.json`; the packager fails the build on any miss.

Store HTML (descriptions, category descriptions) is sanitised with `wp_kses_post()` first and then
every text node is gated with the DOM, whatever element holds it (`div`, `h1`, `th`, `span`,
`figcaption`, nested blocks). Running text is judged whole: inside a container that also holds
block children, each contiguous run of text and inline elements between them is one passage
("Customers <strong>love</strong> this printer." is read as "Customers love this printer."),
kept or dropped together.

### Where the theme is stricter than the certified gate (and where it is not)

The theme adds a documented THEME-STRICTER layer on top of the certified port; the Python gate in
`build_pdp_v2.py` is unchanged. The layer drops currency-free price wording and fees ("costs ten per item", "priced at", "for
only", "from just", "the annual fee is", "subscription is thirty", a number or number word
followed by "per / each / a" item, unit, seat, user, licence, device, month or year), deadlines
("ends tomorrow / today / soon", "offer expires / closes", "available until", "valid through
Sunday", "until Friday", "placed by Friday", "order by Monday", "final day", "last chance", "buy
before", "before midnight", "today / this week only", "while stocks last"), scarcity ("act now",
"before stock runs out", "stock is nearly exhausted", "stock is running low", "low stock", "last
few", "hurry", "limited time / stock", "only N left"), endorsement and scores ("customers love /
trust / rate", "trusted / loved / praised / rated / chosen / preferred / endorsed / acclaimed
by", "applaud", "acclaimed", "favourite of", "the preferred / first choice of", "recommended by
N", "join N buyers", "industry-leading", "award-winning", "five-star", "scores it ten-out-of-ten",
"rated 9/10") and social proof ("people are viewing", "most popular", "top rated").

It is deliberately *less* strict in two places. (1) A stated absence is exempt per match, even
when the match is a hard pattern, provided the match is word-only (no digit, currency or
pictograph), consists only of the denied vocabulary (ratings, reviews, stars, prices, rank,
offers..., with hyphenated modifiers such as "one-star"), and a negator governs it: a negator
("no", "not", "never", "without", "none", "zero", "do not", "doesn't", "isn't", "aren't"...)
within the six tokens before the match, with articles, list words and verbs allowed in between
("We do not publish customer feedback.", "Not a single review is displayed here."), but not a
contrast ("but", "however"), an evaluative word ("bad", "poor", "negative", "complaint") or a
clause break; or the match followed by "is / are not shown / displayed / published..." ("Star
ratings are not displayed."). Claims are never exempt: "No reviews but cheapest online" and "Not
a single bad review" still drop. (2) A number welded to a count noun is a count, not a price:
"12-seat", "4-port", "2-bay", "10-pack", "3-year" keep.

## Scope of the gate

**What the deterministic gate covers.** Every store-entered string the theme prints passes a
regex-and-token gate (`inc/dmcc-gate.php`) that detects, sentence by sentence:

- **numbers and currency** - currency symbols, ISO codes (case-sensitive, so "10Gbps" is not
  GBP) and currency words before or after a number or a spelled-out number; any number that does
  not bind to a unit, a count noun or an identifier ("USB 3", "RTX 5080", "ISO 216");
- **ratings, reviews and rank vocabulary** - stars, "out of", scores, review and rating words,
  rank, best-seller and trade-dress wording, including the other languages the feeds carry;
- **urgency, deadline, scarcity, fee and endorsement collocations** - exactly the phrases in the
  lexicon listed above, not their meaning;
- **absence statements** - exempt only under the rules above.

**What it cannot cover.** A regex gate detects wording, not intent. Free-form phrasing outside
the lexicon ("our buyers can't get enough of it", "grab yours before they're gone" rewritten in
new words) is not detectable by a deterministic gate; keeping such copy off the shop is a
store-content policy matter - trade copy restates specifications and published terms, and
promotional claims do not belong in product data.

**Acceptance rule (proposed).** A release is accepted when (1) the frozen corpus
`docs/dmcc-corpus.json` passes 100% - every DROP phrase dropped, every KEEP phrase kept, run by
`inc/dmcc-tests.php` on every build - and (2) the technical control set has zero false positives:
the certified gate's MUST_KEEP and negative-control positives and every KEEP entry of the corpus.
**Review path for a new phrasing:** add it to `docs/dmcc-corpus.json` with its expected verdict,
source and class → run the packager (the suite fails until the gate handles it) → extend the
lexicon or rules → release when the suite and this table are green. The packager also fails if
the table below and the corpus file disagree.

### The frozen adversarial corpus

Every adversarial phrase used in the independent-QA rounds (Codex R1, R2, R3 matrices), the
coder's own sets and the R4 technical controls; the "Certified Python gate" column is recorded
for comparison only (the Python gate is unchanged and is not the acceptance bar for the theme).

| # | Phrase | Class | Source | Expected | Theme (PHP) | Certified Python gate |
|---:|---|---|---|---|---|---|
| 1 | Available for 89. | price | Codex R1 matrix | DROP | DROP | DROP |
| 2 | Cost 40. | price | Codex R1 matrix | DROP | DROP | DROP |
| 3 | Now eighty-nine pounds. | price | Codex R1 matrix | DROP | DROP | DROP |
| 4 | Only seven units remaining. | scarcity | Codex R1 matrix | DROP | DROP | KEEP (theme stricter) |
| 5 | Ends tomorrow. | deadline | Codex R1 matrix | DROP | DROP | KEEP (theme stricter) |
| 6 | Offer expires tomorrow. | deadline | Codex R1 matrix | DROP | DROP | KEEP (theme stricter) |
| 7 | Rated excellent by customers. | rating | Codex R1 matrix | DROP | DROP | DROP |
| 8 | Scores five out of five. | rating | Codex R1 matrix | DROP | DROP | DROP |
| 9 | Customers love this printer. | endorsement | Codex R1 matrix | DROP | DROP | KEEP (theme stricter) |
| 10 | Trusted by professional buyers. | endorsement | Codex R1 matrix | DROP | DROP | KEEP (theme stricter) |
| 11 | USB 4 supports 40Gbps. | technical | Codex R1 matrix | KEEP | KEEP | KEEP |
| 12 | 10Gbps Ethernet with 2 ports. | technical | Codex R1 matrix | KEEP | KEEP | KEEP |
| 13 | Windows 11 supports 2 displays. | technical | Codex R1 matrix | KEEP | KEEP | KEEP |
| 14 | 480 Mbit/s over 4 lanes. | technical | Codex R1 matrix | KEEP | KEEP | KEEP |
| 15 | No ratings are shown on this page. | absence | Codex R1 matrix | KEEP | KEEP | KEEP |
| 16 | This page has no reviews. | absence | Codex R1 matrix | KEEP | KEEP | KEEP |
| 17 | There are no prices on this page. | absence | Codex R1 matrix | KEEP | KEEP | KEEP |
| 18 | No star ratings or customer reviews are displayed. | absence | Codex R1 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 19 | No limited-time offers are made. | absence | Codex R1 matrix | KEEP | KEEP | KEEP |
| 20 | No social-proof claims are used. | absence | Codex R1 matrix | KEEP | KEEP | KEEP |
| 21 | Ends tomorrow at midnight. | deadline | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 22 | Offer expires Friday. | deadline | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 23 | Hurry while stocks last. | scarcity | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 24 | Customers love the quiet paper feed. | endorsement | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 25 | Trusted by 5,000 businesses. | endorsement | coder adversarial R2 | DROP | DROP | DROP |
| 26 | Loved by offices across the UK. | endorsement | coder adversarial R2 | DROP | DROP | DROP |
| 27 | Recommended by 9 out of 10 IT managers. | rating | coder adversarial R2 | DROP | DROP | DROP |
| 28 | Join 12,000 happy trade buyers. | endorsement | coder adversarial R2 | DROP | DROP | DROP |
| 29 | Join thousands of trade buyers. | endorsement | coder adversarial R2 | DROP | DROP | DROP |
| 30 | Twelve people are viewing this right now. | social-proof | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 31 | Our most popular inkjet. | endorsement | coder adversarial R2 | DROP | DROP | DROP |
| 32 | An award-winning design. | endorsement | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 33 | Not only top rated but trusted by thousands. | endorsement | coder adversarial R2 | DROP | DROP | DROP |
| 34 | Users rave about the scanner. | endorsement | coder adversarial R2 | DROP | DROP | KEEP (theme stricter) |
| 35 | No hidden fees and top rated by buyers. | price | coder adversarial R2 | DROP | DROP | DROP |
| 36 | This page shows no prices, ratings or reviews. | absence | coder adversarial R2 | KEEP | KEEP | DROP (theme exempts the absence) |
| 37 | We publish no testimonials or star ratings. | absence | coder adversarial R2 | KEEP | KEEP | DROP (theme exempts the absence) |
| 38 | Never any countdowns or limited-time offers. | absence | coder adversarial R2 | KEEP | KEEP | KEEP |
| 39 | Supports 4 users and 2 displays over USB 4. | technical | coder adversarial R2 | KEEP | KEEP | KEEP |
| 40 | Owners manual included in the box. | absence | coder adversarial R2 | KEEP | KEEP | KEEP |
| 41 | It costs ten per item. | price | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 42 | Available for ninety. | price | Codex R2 matrix | DROP | DROP | DROP |
| 43 | Hire it for twenty a day. | price | Codex R2 matrix | DROP | DROP | DROP |
| 44 | Use ten loyalty points to unlock support. | price | Codex R2 matrix | DROP | DROP | DROP |
| 45 | Carries 10Gbps Ethernet and USB 4. | technical | Codex R2 matrix | KEEP | KEEP | KEEP |
| 46 | Provides 40GbE across 2 ports. | technical | Codex R2 matrix | KEEP | KEEP | KEEP |
| 47 | The offer closes Wednesday. | deadline | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 48 | Available until Friday. | deadline | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 49 | Final day to buy. | deadline | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 50 | Buy before midnight. | deadline | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 51 | Readers give it five out of five. | rating | Codex R2 matrix | DROP | DROP | DROP |
| 52 | An average score of four out of five. | rating | Codex R2 matrix | DROP | DROP | DROP |
| 53 | Praised by network administrators. | endorsement | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 54 | Widely acclaimed by IT teams. | endorsement | Codex R2 matrix | DROP | DROP | KEEP (theme stricter) |
| 55 | A customer favourite for offices. | endorsement | Codex R2 matrix | DROP | DROP | DROP |
| 56 | No ratings, testimonials or reviews appear here. | absence | Codex R2 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 57 | Neither star ratings nor buyer feedback is published. | absence | Codex R2 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 58 | We display zero reviews and no star ratings. | absence | Codex R2 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 59 | No one-star ratings are displayed. | absence | Codex R2 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 60 | We do not publish customer feedback. | absence | Codex R2 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 61 | Priced at ninety for trade buyers. | price | coder adversarial R3 | DROP | DROP | DROP |
| 62 | Yours for only ninety-nine. | price | coder adversarial R3 | DROP | DROP | DROP |
| 63 | From just forty each. | price | coder adversarial R3 | DROP | DROP | DROP |
| 64 | Licences cost fifteen per seat. | price | coder adversarial R3 | DROP | DROP | DROP |
| 65 | Twelve per unit when you order a pallet. | price | coder adversarial R3 | DROP | DROP | DROP |
| 66 | Available until Sunday. | deadline | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 67 | Today only: free delivery. | deadline | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 68 | This week only. | deadline | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 69 | Order before midnight for next-day dispatch. | deadline | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 70 | Praised by reviewers everywhere. | rating | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 71 | Preferred by IT managers. | endorsement | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 72 | An industry-leading scanner. | endorsement | coder adversarial R3 | DROP | DROP | DROP |
| 73 | A five-star printer for busy offices. | rating | coder adversarial R3 | DROP | DROP | DROP |
| 74 | Chosen by schools across the UK. | endorsement | coder adversarial R3 | DROP | DROP | KEEP (theme stricter) |
| 75 | Not a single bad review. | rating | coder adversarial R3 | DROP | DROP | DROP |
| 76 | No one-star or five-star ratings appear on this page. | absence | coder adversarial R3 | KEEP | KEEP | DROP (theme exempts the absence) |
| 77 | We don't show customer reviews. | absence | coder adversarial R3 | KEEP | KEEP | DROP (theme exempts the absence) |
| 78 | Star ratings are not displayed on this page. | absence | coder adversarial R3 | KEEP | KEEP | DROP (theme exempts the absence) |
| 79 | Prints 20 pages per minute and scans at 1200 dpi. | technical | coder adversarial R3 | KEEP | KEEP | KEEP |
| 80 | Includes 2 toner cartridges and 1 x power cable. | technical | coder adversarial R3 | KEEP | KEEP | KEEP |
| 81 | The annual fee is twenty per user. | price | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 82 | Support subscription is thirty a month. | price | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 83 | The renewal costs forty per seat. | price | Codex R3 matrix | DROP | DROP | DROP |
| 84 | Offered for just sixty. | price | Codex R3 matrix | DROP | DROP | DROP |
| 85 | Each unit weighs 2.4 kg. | technical | Codex R3 matrix | KEEP | KEEP | KEEP |
| 86 | Supports 25 users per licence. | technical | Codex R3 matrix | KEEP | KEEP | KEEP |
| 87 | Processes one item per second. | technical | Codex R3 matrix | KEEP | KEEP | KEEP |
| 88 | A 12-seat licence supports 50 users. | technical | Codex R3 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 89 | Orders must be placed by Friday. | deadline | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 90 | This offer is valid through Sunday. | deadline | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 91 | Act now before stock runs out. | scarcity | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 92 | Stock is nearly exhausted. | scarcity | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 93 | Endorsed by IT managers. | endorsement | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 94 | Office managers applaud this printer. | endorsement | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 95 | The preferred choice of technicians. | endorsement | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 96 | Engineers score it ten-out-of-ten. | rating | Codex R3 matrix | DROP | DROP | KEEP (theme stricter) |
| 97 | We never display ratings or reviews. | absence | Codex R3 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 98 | Customer reviews aren't collected here. | absence | Codex R3 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 99 | Not a single review is displayed here. | absence | Codex R3 matrix | KEEP | KEEP | DROP (theme exempts the absence) |
| 100 | No reviews are shown, but the lowest price is guaranteed. | rating | Codex R3 matrix | DROP | DROP | DROP |
| 101 | Alerts you when ink is running low. | technical | coder controls R4 | KEEP | KEEP | KEEP |
| 102 | Shows the last few jobs printed. | technical | coder controls R4 | KEEP | KEEP | KEEP |
| 103 | A 4-port hub, a 2-bay dock, a 10-pack of cartridges and a 3-year warranty. | technical | coder controls R4 | KEEP | KEEP | KEEP |
| 104 | Certificate valid until 2029. | technical | coder controls R4 | KEEP | KEEP | KEEP |
| 105 | Orders placed by 2pm are dispatched the same day. | technical | coder controls R4 | KEEP | KEEP | KEEP |
| 106 | Stock is running low. | scarcity | coder controls R4 | DROP | DROP | KEEP (theme stricter) |
| 107 | Last few left. | scarcity | coder controls R4 | DROP | DROP | KEEP (theme stricter) |
| 108 | Rated 9/10 by testers. | rating | coder controls R4 | DROP | DROP | DROP |
| 109 | The first choice for busy offices. | endorsement | coder controls R4 | DROP | DROP | DROP |
| 110 | Van €49,99 voor €39,99. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 111 | Adviesprijs €129,00. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 112 | Doorgestreepte prijs op de kaart. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 113 | Was €89,50. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 114 | €79,99, nu €59,99. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 115 | Voorheen €199,00. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 116 | Oude prijs doorgehaald. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 117 | Vroegere prijs was hoger. | was_price | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 118 | Klantbeoordelingen: uitstekend. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 119 | Lees onze recensies. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 120 | Vier sterren van onze klanten. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 121 | Bekijk alle reviews van dit product. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 122 | 4,5 van de 5 sterren gemiddeld. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 123 | Recensie: geweldig apparaat. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 124 | Klantbeoordeling 9 van de 10. | ratings | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 125 | Op=op, dus bestel snel. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 126 | Op is op, geen nabestellingen. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 127 | Nog maar 2 op voorraad. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 128 | Laatste kans om te bestellen. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 129 | Alleen vandaag beschikbaar. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 130 | Beperkte voorraad beschikbaar. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 131 | Snel bestellen wordt aangeraden. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 132 | Aftellen tot uitverkoop. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 133 | Nog 5 stuks over, snel zijn. | urgency | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 134 | Bestseller deze maand. | badge | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 135 | Onze topdeal van de week. | badge | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 136 | Bekijk deze aanbieding. | badge | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 137 | Deze actie geldt tot einde maand. | badge | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 138 | 10% korting op alle printers. | badge | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 139 | Gratis verzending bij elke bestelling. | badge | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 140 | Beste keuze voor kantoren. | superlative | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 141 | De goedkoopste optie op de markt. | superlative | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 142 | Nummer 1 in Nederland. | superlative | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 143 | Wij zijn nr 1 van Nederland. | superlative | NL-LOC-THEME-G2 adversarial | DROP | DROP | n/a - nl_NL theme gate only |
| 144 | Prijzen excl. btw. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 145 | Levertijd 2-3 werkdagen. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 146 | Vraag een offerte aan. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 147 | Wij leveren rechtstreeks aan uw klant. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 148 | Geen klantbeoordelingen zichtbaar op deze pagina. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 149 | Facturen worden per e-mail verzonden. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 150 | Registreer een zakelijk account om te bestellen. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 151 | Retourneer binnen 14 dagen na levering. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 152 | Garantie via de fabrikant van toepassing. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 153 | Dit product wordt rechtstreeks vanaf ons magazijn verzonden. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 154 | Neem contact met ons op voor een offerte. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 155 | Bezorging binnen twee werkdagen na bevestiging. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 156 | Alle bestellingen worden zakelijk gefactureerd. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 157 | Verzendkosten worden apart vermeld op de factuur. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 158 | Wij bieden krediet aan geregistreerde bedrijven. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 159 | Dit artikel is momenteel niet op voorraad. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 160 | De garantieperiode bedraagt twee jaar. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 161 | Onze klantenservice beantwoordt uw vraag binnen 24 uur. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 162 | Verzending gebeurt via een geselecteerde koerier. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 163 | Retourneren kan alleen met een geldig ordernummer. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 164 | Bestel eenvoudig via uw zakelijk account. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 165 | Prijs op aanvraag; vraag een offerte aan. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 166 | Dit product heeft een garantie van de fabrikant. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 167 | Voorraadniveaus worden dagelijks bijgewerkt. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 168 | Leveringstermijn kan afwijken per bestemming. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 169 | Wij factureren exclusief btw aan zakelijke klanten. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 170 | Neem contact op als u een vraag heeft over dit product. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 171 | Geen sterrenbeoordelingen worden getoond op deze site. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 172 | Zonder korting; de netto zakelijke prijs geldt. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 173 | Onze voorwaarden gelden voor elke zakelijke bestelling. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 174 | Dit is de reguliere btw-factuur voor uw boekhouding. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 175 | Vraag naar levertijd en voorraadstatus bij uw accountmanager. | b2b_negative | NL-LOC-THEME-G2 adversarial | KEEP | KEEP | n/a - nl_NL theme gate only |
| 176 | ★★★★★ door zakelijke kopers. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 177 | k0rting voor vandaag. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 178 | Nog twee op voorraad! | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 179 | Top deal voor professionals. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 180 | Best-seller van de maand. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 181 | De laagste prijs voor je bedrijf. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 182 | 2 stuks beschikbaar. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 183 | Klanten waarderen dit met 4.8/5. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 184 | Van €99, nu €79. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 185 | Adviesprijs €129. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 186 | ~~€99~~ €79 | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 187 | 4.9/5 sterren. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 188 | Nog 2 op voorraad. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 189 | Alleen vandaag. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 190 | Nr. 1 in kantoorartikelen. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | DROP | DROP | n/a - nl_NL theme gate only |
| 191 | Geschikt voor dagelijks gebruik op kantoor. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 192 | Compatibel met USB-C-apparaten. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 193 | Verpakt per twee stuks. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 194 | De behuizing is gemaakt van aluminium. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 195 | Afmetingen: 20 × 10 × 5 cm. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 196 | Ontworpen voor professioneel gebruik. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 197 | Inclusief handleiding en bevestigingsmateriaal. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 198 | Ondersteunt Windows en macOS. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 199 | Verkrijgbaar in zwart. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |
| 200 | Dit model heeft twee aansluitingen. | nl_locale_gate_regression | NL-LOC-M2-QA-20260925 verdict NLQ2-001 (25-phrase adversarial table) | KEEP | KEEP | n/a - nl_NL theme gate only |

## Identity strings: product titles, departments, brands

A product title, category or department name (assigned menu or fallback list), menu item or
brand is an identity: it is never shown scrubbed. It must pass `theme2exsel_is_promo_name` and
the whole gate (a product's own brand and SKU count as identifier leads for its model number).
When a product title fails, the product is hidden from every listing (shop, categories, search,
home rails and cards, the structured-data ItemList) and its own page shows the SKU as the
heading; a user who can edit products sees a note on that page saying why. A failing category,
menu item or brand is left out of every list; on its own archive page the heading reads "This
department".

## What stays the store's responsibility

- The trade terms in the Customizer must restate your published terms; cite the clause.
- Product names that fail the gate are not shown (see above): a product named "Limited stock -
  buy now" disappears from listings and shows its SKU until it is renamed in WooCommerce.
- Category names are the store's own: a category called "Daily Deals" is left out of the
  department strip, the category tree and every other list; rename it if it is a real
  department.
- Payment gateways and other plugins may print their own badges; the CSS backstops hide the
  common WooCommerce ones, not every plugin's.
