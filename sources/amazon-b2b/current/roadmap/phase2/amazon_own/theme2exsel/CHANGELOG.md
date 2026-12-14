> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Changelog

All notable changes to theme2exsel. Versions follow semantic versioning.

## 1.2.5-dev - 2026-09-28

- Use truthful browsing links for locale-only footers and connect the returns route to its localized legal review page.

## 1.2.4-dev - 2026-09-28

- Restore a balanced footer with buying routes when inherited trade clauses are withheld.
- Show the nine published legal review drafts in a separate, localized document section.
- Keep the copyright strip compact and make the stocked department list shorter on phones.

## 1.2.3-dev - 2026-09-28

- Add a WooCommerce payment heading with the actual collection currency and style available payment methods with the theme's existing type, colour and spacing tokens.
- Keep payment availability with the Exsel Payment Bridge; the theme never creates or enables a gateway.
- Fill the footer's full width when legal trade clauses are withheld, and align all 29 locale packs with the current source catalogue.
- Add standard post comments, featured images and tags, plus marketplace installation and licensing documentation.
- Support an optional custom logo and matching editor typography for store owners.

## 1.2.2-dev - 2026-09-28

- Widen desktop page content and let the header search and department strip use the viewport width.
- Tighten home hero and card spacing, including translated country homepages, while retaining responsive layouts.

## 1.2.1-dev - 2026-09-28

- Require explicit approval before showing inherited trade clauses.
- Require an explicitly configured public enquiry address; never expose the WordPress administrator address by fallback.
- Update the theme's publisher metadata to Exsel AI Inc.

## 1.2.0-dev - 2026-09-25

- Added a 30-row CLDR-driven locale registry for EU market languages plus CH/NO.
- Added registry-driven currency, number, date, gettext pack, assistant-intent and per-locale DMCC data.
- Added deterministic locale gates, pack review states, PO/MO round-trip checks and multilingual handover tooling.

## 1.1.0-dev - 2026-09-25

NL-LOC-THEME-G1/G2/G3: per-destination price presentation, locale registry, nl_NL pack, Dutch
B2B gate.

### Changed
- The founder's VAT-inclusive-only price lock is replaced by a per-destination price
  presentation (`inc/price-presentation.php`, founder ruling D3): GB and NL show the price
  excluding VAT with the VAT amount and VAT-inclusive total shown separately, US shows the
  price plus applicable sales tax, and every other destination shows one total price. The
  presentation comes from an authoritative amazon-b2b offer first, else the region layer's
  display fallback (`ff_region_price_presentation()`); with neither, pages fail closed to
  "Price on enquiry" and the basket/checkout/account shell stays locked
  (`theme2exsel_cart_prices_ready()`).
- A locale registry (`inc/locale-registry.php`) drives per-locale number formatting, the
  rendered language and the Dutch (`nl_NL`) translation pack.
- Dutch (nl_NL) B2B gate: destination/locale-aware checkout and VAT-number handling for the
  Netherlands.
- `inc/home.php`, `page-cart.php` and `page-checkout.php` no longer state a single "prices
  include VAT" claim; each reads `theme2exsel_current_presentation()` and shows the sentence
  for the resolved presentation.
- `prototype/scripts/package_theme.py`: the packager's self-test no longer asserts the old
  VAT-inclusive-only lock; it asserts the price-presentation component is present, ships no
  hardcoded VAT-inclusive claim, and fails closed when no destination presentation resolves.

## 1.0.4 - 2026-09-24

Repair round 4 after Codex re-verification R3.

### Fixed
- T2X-003 (gate): the theme-stricter layer covers fees and subscriptions ("N per user / seat /
  licence / month", "N a month", "the annual fee is", "subscription is N"), deadlines ("placed
  by Friday", "valid through Sunday", "order by Monday"), scarcity ("act now", "before stock runs
  out", "stock is nearly exhausted", "stock is running low", "last few") and endorsements
  ("endorsed by", "applaud", "acclaimed by", "the preferred / first choice of", "scores it
  ten-out-of-ten", "rated 9/10"). Hyphenated count nouns ("12-seat", "10-pack") are technical;
  "single" no longer defeats a denial ("Not a single review is displayed here." keeps) while an
  evaluative word still does ("Not a single bad review" drops).
- Corpus frozen: `docs/dmcc-corpus.json` holds every adversarial phrase used so far (109:
  Codex R1/R2/R3, the coder's R2/R3 sets and R4 technical controls) with phrase, expected,
  source and class; `inc/dmcc-tests.php` loads and runs it; `docs/DMCC-compliance.md` gains
  "Scope of the gate" and the corpus table, and the packager fails if the two disagree.
- T2X-017 (Q&A hand-off): with a contact-page route the copy reads "Ask a person on our contact
  page - quote the product reference <EAN/SKU> in your message." with the reference as a
  copyable `<code>` and a copy button (Clipboard API, else it selects the text); only the email
  route says the question is attached. Probes assert the exact copy per route and click the
  button in headless Chrome.

## 1.0.3 - 2026-09-24

Repair round 3 after Codex re-verification R2.

### Fixed
- T2X-003 (gate): the theme-stricter layer now covers currency-free price wording ("costs ten
  per item", "priced at", "for only", "from just", N per item / unit / seat), deadlines
  ("available until", "until Friday", "final day", "buy before", "before midnight", "today
  only", "this week only") and endorsements ("praised by", "acclaimed", "rated by", "favourite
  of", "chosen by", "preferred by", "industry-leading", "five-star"). The absence exemption is
  token-aware (a negator within six tokens, hyphenated modifiers, articles and verbs allowed; or
  "... are not displayed"), so "No one-star ratings are displayed." and "We do not publish
  customer feedback." survive while "No reviews but cheapest online" still fails. Codex's R2
  twenty phrases and twenty new ones are regression cases and are tabled against the Python gate.
- T2X-010 (HTML gate): inside a container that also has block children, each contiguous run of
  text and inline elements is gated as one passage and kept or dropped together.
- T2X-015 (tax enabled): both VAT-inclusive gates also require WooCommerce tax calculation
  (`wc_tax_enabled()`); notices name "Enable tax rates and calculations"; taxes-disabled smoke
  runs added for cart and checkout, and a probe for catalogue priced mode.
- T2X-016 (product Q&A): the PDP Q&A search is labelled as an automated helper with the same
  disclosure line, uses the same human route (email, else contact page), and is omitted - with
  every "send us the question" promise, script strings included - when no route exists.

## 1.0.2 - 2026-09-24

Repair round 2 after the independent re-verification (Codex R1).

### Fixed
- T2X-003 (gate): a documented THEME-STRICTER layer on top of the certified port (deadlines,
  endorsement, social proof: "ends tomorrow", "offer expires", "customers love", "trusted by",
  "join N buyers", "award-winning"...); the absence exemption is applied per match before any
  hard or urgency rejection ("No star ratings or customer reviews are displayed." survives).
  Codex's twenty phrases and twenty new adversarial phrases are regression cases; the Python
  gate is unchanged and the differences are recorded in docs/DMCC-compliance.md.
- T2X-010 (HTML gate): `theme2exsel_dmcc_clean_html()` sanitises with `wp_kses_post()` first,
  then gates every text node through the DOM, whatever the element (div, h1, th, span,
  figcaption, nested blocks); cases for each.
- T2X-011 (commerce pricing): basket, checkout and account render WooCommerce (and any price)
  only while cart / checkout prices display including tax; otherwise they fail closed with
  "Basket unavailable until pricing is configured for VAT-inclusive display" and an admin notice
  naming the two settings. Tax-exclusive cart and checkout smoke runs added.
- T2X-012 (helper): every `#as-mail` dereference is guarded; a Customizer contact page is the
  alternative human route; with neither an enquiry email nor a contact page the helper is not
  rendered and no page claims that a person replies. The packager submits the helper form in
  headless Chrome.
- T2X-005 (documents): the third-party host allow-list is removed; only same-origin documents are
  framed. DOCUMENTED DEVIATION (controller arbitration): a manufacturer's document on its own
  host remains a plain `noopener noreferrer nofollow` link marked "opens the manufacturer's site"
  (no iframe, no prefetch), because the frozen PDP contract section 3.3 permits the
  manufacturer's own PDFs and videos on demand as the only remote resources. README, style.css
  and the DMCC document now say: no third-party request at page load; manufacturer documents
  open on demand as plain links.
- T2X-013 (category walker): a rejected parent's whole branch is skipped (`display_element`),
  so list nesting stays valid; tested with a rejected parent that has an allowed child.
- T2X-014 (packager): any PHP lint failure or failed pre-package check stops the build before
  the zip, and a stale zip of that version is removed.
- T2X-004 (screenshot): `screenshot.png` is shot by headless Chrome from the theme's own stubbed
  home render; the packager fails if that render's department strip holds a promotion name.

## 1.0.1 - 2026-09-24

Repair round after the independent QA (nine findings, each fixed as specified).

### Fixed
- T2X-001 (security): enquiries go to the site's own validated `admin_email` by default; the
  hard-coded Fairfields mailbox is gone from every code path; with no valid recipient the theme
  renders no enquiry link (mailto buttons, footer, quote panel, helper, commerce band, JSON-LD).
- T2X-002 (business): storefront prices are computed with `wc_get_price_including_tax()`
  (variable / grouped: lowest-highest) and always carry "(inc. VAT)"; *Show prices* is refused
  (Customizer sanitize + validation message + admin notice) unless both WooCommerce tax-display
  settings are "Including tax".
- T2X-003 (business): `theme2exsel_dmcc_clean()` is now a faithful port of the certified gate
  (`inc/dmcc-gate.php`: normalisation, currency symbols / codes / words, spelled-out numbers,
  money, discount, rating, rank and urgency vocabulary, the per-match absence exemption, numeric
  binding with identifier leads), with a PHP regression suite (`inc/dmcc-tests.php`) the
  packager runs on every build.
- T2X-004 (business): product titles, category / department / menu names and brands pass the
  promotion-name check and the gate before render; a failing title hides the product from
  listings and shows the SKU on its page, with an admin-only note saying why.
- T2X-005 (security): product documents embed only from this site or a Customizer allow-listed
  host (empty by default); any other host is a plain `noopener noreferrer nofollow` link marked
  "opens the manufacturer's site"; README wording on requests made exact.
- T2X-006 (logic): recycled listing rows use `content-visibility:auto` (never hidden), so they
  repaint on scroll-back and stay in the accessibility tree.
- T2X-007 (logic): product search URLs are encoded exactly once (no pre-encoded values handed to
  `add_query_arg()`); the packager rejects any pre-encoded `add_query_arg()` argument.
- T2X-008 (logic): the packager re-hashes every zip member (size + SHA-256) against the embedded
  manifest and rejects duplicate, extra and missing names.
- T2X-009 (semantic): every non-inline control (department links, refinement rows, facet
  labels, sort select, footer and legal links, account buttons, slide dots) is at least 44 px in
  both dimensions.

### Changed
- `manifest.json` records the `php -l` count and the DMCC suite result; derived-list caches are
  keyed by theme version so an upgrade never serves lists built by the previous gate.

## 1.0.0 - 2026-09-24

First release: the certified theme2exsel static pages ported to a standalone WordPress +
WooCommerce theme.

### Added
- Standalone parent theme: its own `header.php` / `footer.php`; no dependency on any theme or
  plugin other than WooCommerce; no external requests (fonts, scripts and styles are local).
- Header belt (wordmark, "Deliver to", department search, account, orders, quote list, basket)
  and department strip (the `primary` menu, or the seven largest product categories).
- Footer: back to top, most stocked departments, the nine trade terms with clause links, four
  link columns (`footer-1..4` menus, or the store pages that exist), locale pills, legal strip
  with the provenance line.
- Home (`front-page.php`): six-tile hero strip, quad-card rows from product categories, answer
  card, new-in rail, trade-account sign-in strip.
- Listings (`archive-product.php`, `taxonomy-product_cat.php`): answer-first head with key facts,
  refinement sidebar (category tree, brand facet, availability), list rows, SEO-safe infinite
  scroll over the real `/page/N/` URLs with a crawlable pager, "Need help choosing?" band,
  trade FAQ.
- Search (`search.php`): product rows, refinements from the results, "Didn't find it?" band,
  zero-results state.
- Product page (`woocommerce/single-product.php`, `content-single-product.php`): the certified
  anatomy from WooCommerce data, own gallery and lightbox, buy box (price on enquiry + quote list,
  or the add-to-basket form with prices on), spec table with filter, documents, trade Q&A.
- Basket, checkout and account shells around the classic WooCommerce shortcodes; optional PO
  and UK VAT number fields.
- First-party automated helper (answers from the page and the trade terms only).
- Customizer panel: prices on/off, enquiry email, trade terms, hero tiles, answer card, footer
  headings, deliver-to label, locale pills, helper endpoint.
- DMCC backstops, JSON-LD graph, robots.txt AI-crawler allow list, noindex on commerce, search
  and sort/filter variants.
- `languages/theme2exsel.pot`, `manifest.json`, docs.
