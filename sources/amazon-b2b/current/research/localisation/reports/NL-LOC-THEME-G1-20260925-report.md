# NL-LOC-THEME-G1-20260925 - run report (Lane 2, Opus 5.5)

Card: `.control-room/cards/NL-LOC-THEME-G1-20260925.md` (it did not exist at dispatch; written first from the brief).
Theme source: `roadmap/phase2/amazon_own/theme2exsel/` (paths below are relative to it). `dist/` untouched. No git operations.

## Verdict

G1, G2, G3, G7, G8 implemented inside the mutation boundary. Harness 203/203, `php -l` clean on all 11 touched/new PHP files, DMCC runner 548/548 with no failures. **Two blockers** are outside this lane's boundary: the packager's hardcoded checks and the strings left in files owned by other lanes (see Blockers).

## Changes (file:line)

### G1 price presentation
- `inc/price-presentation.php` (NEW, 739 lines). Contains:
  - `theme2exsel_render_price($offer_or_product, $context)` at :682. The view model `theme2exsel_price_view()` is at :563 and the HTML is built in `theme2exsel_price_view_html()` at :624.
  - The presentation comes from the offer's `price_presentation` first. If there is no offer, it comes from `ff_region_price_presentation(current destination)` (:166). If neither exists, the page shows "Price on enquiry" (reason `no_presentation`).
  - Offer checks in `theme2exsel_offer_problems()` (:331):
    - every contract field is present
    - amounts are non-negative integers
    - currency and exponent match
    - the sums hold (INV-01/02/03), plus INV-05 and INV-12
    - rule id, effective date and presentation match the D3 table (INV-09)
    - an optional destination match
  - VAT is never computed from a rate. INV-04/06 remain the contract gate's job.
  - `theme2exsel_envelope_offer()` (:403) closes for the whole envelope when status is error. It also returns no offer for an errored or missing sku, a duplicate offer, an inconsistent envelope, or a non-identity FX rate older than 72 h (INV-07).
  - Money is printed from minor units with `decimals = exponent` (`theme2exsel_minor_to_decimal`, :288). It goes through `wc_price()` (:306) using the locale arguments.
  - The amazon-b2b bridge hook is `theme2exsel_destination_offer`:
    - an array is rendered as an offer, or refused. It is never replaced by store figures.
    - false or a WP_Error means price on enquiry.
    - null means the store fallback: WooCommerce's own excl./incl. prices. The VAT line is its incl. figure minus its excl. figure. Ranges show no VAT line.
  - Renderings:
    - net_plus_vat: `%s excl. VAT`, then `VAT %s` and `Total incl. VAT %s` (the last two in the buy box only)
    - all_inclusive: one gross price plus the gettext label `total price`, with a translator note to localise it to the legal wording. It never says "incl. VAT", because a reverse-charged total contains no VAT.
    - us_tax_breakdown: price plus `plus applicable sales tax`. When an offer is present, the buy box adds `Sales tax %s` and `Total %s`.
    - A reverse-charge line is added in the buy box.
  - The WooCommerce shop and cart tax display follows the presentation (:724). The `option_woocommerce_tax_display_*` filters apply only after init.
- `inc/customizer.php`:
  - :16 requires the component. This is loaded here because `functions.php` is owned by another lane.
  - :150 `theme2exsel_prices_switched_on()`
  - :162 `theme2exsel_prices_configured()` (tax enabled)
  - :183 `theme2exsel_cart_prices_ready()` (tax enabled + a presentation)
  - :205 `theme2exsel_show_prices()` (switch + tax + presentation)
  - Deprecated aliases are kept: `theme2exsel_prices_inclusive()` and `theme2exsel_cart_prices_inclusive()`. They are needed because `inc/setup.php` still calls them.
  - The refusal message, the new no-presentation notice (:223/:270) and the control description (:516) are rewritten.
- `inc/dmcc.php`:
  - :129 `theme2exsel_price_html` now renders through the component.
  - `theme2exsel_price_range_incl` and `theme2exsel_vat_suffix_html` are removed.
  - :148 `theme2exsel_presentation_suffix_html`; :172 the suffix follows the presentation.
  - All DMCC hooks are unchanged.
- `inc/product.php:228-233`: the buy box uses the component in `buybox` context.
- `inc/template-tags.php`:
  - :378-380 the listing row uses the component.
  - :951 the trust band says the presentation sentence.
  - :988-994 the shell is gated on `cart_prices_ready`, with neutral lock text.
- Strings that assumed VAT-inclusive prices now use a presentation sentence (`theme2exsel_price_basis_sentence`): `search.php:77`, `template-parts/product-listing.php:31`, `woocommerce/content-single-product.php:60`.
- `assets/css/src/theme-extra.css`: new `.t2x-price*` rules.

### DMCC exception (in `docs/DMCC-compliance.md`)
- The price rows for tables 18 and 22 are rewritten, and there is a new section "B2B-only exception: GB prices excluding VAT".
- Rationale: the Price Marking Order and CMA209 require a VAT-inclusive total for **consumers**. The founder has ruled that the store is B2B-only (D2) and that GB and NL show net + VAT (D3). The exception is recorded as a founder ruling, not a counsel opinion. If consumer sales ever return, GB goes back to inclusive pricing through the amazon-b2b rule table, with no theme change.
- Every other refusal stays in force, including the content gate refusing "89.50 + VAT" and "99.99 excl. VAT" in product copy.
- `docs/theme-anatomy.md` is updated for the buy box and the VAT field.

### G2 VAT-number validation
In `inc/checkout-fields.php`:
- :24 per-country formats for GB (plus XI), NL, DE, FR, BE, AT, IE (both formats), IT, ES, PL, PT, SE, DK, FI, CZ, HU and LU.
- :54 normalise: uppercase, strip spaces, dots and dashes, and add the country prefix when it is missing.
- :72 other countries get a format-only check: 8-15 letters and digits.
- :88 the gettext error names the country (the WooCommerce country name) and gives a format example.
- :154 the country is taken from `billing_country`.
- :161 `theme2exsel_vat_number_vies_result` filter: null means not checked; false or a WP_Error adds an error. VIES is never called.
- The field description is made generic and maxlength is raised to 20.

### G3 JSON-LD
In `inc/seo.php`:
- :203 Organization `areaServed` and :218 `applicableCountry` now use `theme2exsel_offer_default_destination()` instead of the hardcoded `GB`.
- :310-330 the Offer uses the default destination's view:
  - the headline price is net, or gross when the presentation is all_inclusive
  - `priceCurrency` comes from the offer
  - `priceSpecification.valueAddedTaxIncluded` is added (left out for reverse charge)
  - `areaServed` is set
- `inLanguage` is unchanged.

### G7 separators
- `theme2exsel_price_money_args()` (`price-presentation.php:226`) uses the locale registry's `theme2exsel_price_format_args()` when it is loaded. Otherwise it uses the default map (:201) through the `theme2exsel_price_format_args` filter:
  - nl_NL: `€ 1.234,56`
  - en_GB: `£1,234.56`
  - de_DE: `1.234,56 €`
  - fr_FR: `1 234,56 €` with U+202F
- Both the registry shape and the WooCommerce shape are accepted. Unsafe values are dropped.
- The `wc_price_args` hook applies the locale formatting to the whole storefront.

### G8 dates
- `inc/template-tags.php:538` and `woocommerce/content-single-product.php:250` now use `wp_date(get_option('date_format'))`.
- `content-single-product.php:241` `get_the_modified_date(date_format)`.
- New `theme2exsel_format_ymd()` (`template-tags.php:553`) formats the cached catalogue date at :574 and at `product-listing.php:56`.

## Collision fixed during the run
The THEME-G2 lane's `inc/locale-registry.php` appeared mid-run. It defines `theme2exsel_default_destination()` and `theme2exsel_price_format_args()`. My first draft used the same names, which would have caused a fatal redeclare.

I renamed mine to `theme2exsel_offer_default_destination()` and `theme2exsel_price_money_args()`. They now use the registry's functions and filter signature `($value, $row, $locale)`.

Default destination precedence:
1. The region layer. Its resolution wins, as the registry itself documents.
2. The registry.
3. `GB`.

The harness loads both files in one process to prove they no longer collide.

**Deviation from the brief:** the brief's literal `apply_filters('theme2exsel_default_destination', 'GB', $locale)` was changed to the registry's filter signature, and the region layer takes precedence.

## Tests
- `php tests/price_presentation_harness.php` returned exit 0 with these lines:
  ```
  rule_copy 7/7 · golden 36/36 · render_net_plus_vat 9/9 · render_all_inclusive 15/15 · render_us_tax_breakdown 5/5
  fail_closed 11/11 · store_path 20/20 · default_destination 8/8 · separators 11/11 · vat_validators 66/66
  vat_checkout 6/6 · registry 9/9 · RESULT 203/203
  ```
  Golden coverage:
  - Every `expect.render` sku in all 12 fixture cases matches.
  - INV-07 and INV-09 negatives fail closed.
  - The INV-04 bankers-rounding negative renders, by design: the theme does not recompute VAT.
- `php -l`: no syntax errors in all 11 files.
- `php dist/_build_theme2exsel/dmcc_runner.php <theme>` returned `{"passed":548,"total":548,"failures":[]}`. At dispatch it was 482/482. Another lane grew the corpus from 109 to 175 phrases via `dmcc-gate.php`, `dmcc-tests.php` and `dmcc-corpus.json`. There are still no failures.
- Full-theme stub smoke (`dist/_build_theme2exsel/runner.php`) ran on the PDP, the archive, the cart, the checkout and the front page. None produced a fatal, warning or notice. Without the region layer they all fail closed as designed: priced pages show "Price on enquiry" and the cart and checkout show `cx-locked`.

## Blockers / not done (outside the boundary)
1. **`prototype/scripts/package_theme.py` will fail the build.** It asserts the old lock by source string and by stub smoke output:
   - `prices_vat_inclusive_only`
   - `inclusive_gates_require_tax_enabled`
   - `commerce_fail_closed_unless_cart_incl`
   - `probe_tax_disabled_refuses_prices` (expects "(inc. VAT)")
   - `smoke_*_fails_closed` (expects "...for VAT-inclusive display")
   - the priced smoke contexts, whose stubs have no region layer

   The packager owner must update these checks and give the smoke stubs `ff_region_*`, or hook `theme2exsel_destination_offer`.
2. Strings that still say prices include VAT, in files outside this boundary:
   - `inc/home.php:190` "Prices include VAT"
   - `page-cart.php:21`
   - `page-checkout.php:17`
   - `README.md:64-107`

   `languages/*` and the `.pot` are stale. The strings lane must re-extract, because new msgids were added: `%s excl. VAT`, `VAT %s`, `Total incl. VAT %s`, `total price`, `plus applicable sales tax`, `Sales tax %s`, `Total %s`, the three basis sentences, and the VAT errors.
3. Hardcoded `Y-m-d` remains outside the boundary at `inc/catalogue-data.php:804` (the cached value, formatted at display in my files) and at `index.php:39`.
4. `functions.php` does not list `inc/price-presentation.php`. It loads through `customizer.php`, so the owner may add it to the include list; `require_once` makes that safe.
5. Cart, checkout and email totals still use WooCommerce's figures. Rendering amazon-b2b offers in the cart is future work for the bridge.
