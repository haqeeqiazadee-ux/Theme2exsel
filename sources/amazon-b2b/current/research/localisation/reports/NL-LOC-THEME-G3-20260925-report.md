# NL-LOC-THEME-G3-20260925 - run report (Lane 1, Sonnet)

Card: `.control-room/cards/NL-LOC-THEME-G3-20260925.md` (did not exist at dispatch; written first
from the brief). Theme source: `roadmap/phase2/amazon_own/theme2exsel/` (paths below are relative
to it unless stated). `dist/theme2exsel-1.0.4.zip` untouched. No git operations.

## Verdict

Both G1 blockers closed inside the mutation boundary. The packager's stale VAT-inclusive-lock
invariants are replaced, the three theme files + README no longer claim one price presentation,
the .pot is regenerated, all 36 new/changed msgids are translated into nl_NL and compiled, and the
version is bumped to 1.1.0-dev. `php -l` is clean on every file (38/38) and the DMCC runner stays
548/548. The packager's zip stage stays blocked by 11 self-test failures that are outside this
lane's boundary and pre-date it (none VAT/price/version related) - confirmed by diffing a
from-scratch packager run taken *before* any edit in this card against the final run: the failing
check names are an exact subset of that original run's, i.e. this card introduced zero new
failures and cleared the VAT-lock ones.

## Changes (file:line)

### Packager (blocker 1)
`prototype/scripts/package_theme.py`:
- Self-test invariants: `prices_vat_inclusive_only` -> `prices_per_destination_presentation`
  (price component present: `theme2exsel_render_price`/`theme2exsel_price_view_html` in
  `inc/price-presentation.php`, used by `inc/dmcc.php`'s price filter; no shipped gettext msgid
  hardcodes an "includes VAT" claim, checked against the PHP-scanner's own `gettext` list, not raw
  file text, so CHANGELOG history and the `languages/*` build outputs don't false-positive; fails
  closed to "Price on enquiry" via `theme2exsel_price_enquiry_view('no_presentation')` when no
  destination presentation resolves, with the sanitize/validate/admin-notice machinery intact).
  `inclusive_gates_require_tax_enabled` -> `prices_configured_requires_tax_enabled`
  (`theme2exsel_prices_configured() == wc_tax_enabled()`; `theme2exsel_cart_prices_ready()`
  additionally requires a resolved presentation). `commerce_fail_closed_unless_cart_incl` ->
  `commerce_fail_closed_unless_cart_ready` (the commerce shell gates on
  `theme2exsel_cart_prices_ready()`; `inc/setup.php`'s `theme2exsel_page_is_priced()`, outside this
  boundary, still resolves through the kept `theme2exsel_cart_prices_inclusive()` deprecated alias,
  which now forwards to it).
- `smoke_page_checks()`: the isolated PHP harness (`theme_stubs.php`) never defines the region
  layer's `ff_region_price_presentation()` (only a real WordPress install loads
  `roadmap/phase2/amazon_own/ff-amz-region.php`), so `theme2exsel_current_presentation()` is
  unconditionally `''` in this harness regardless of `t2x_show_prices` or the WooCommerce tax
  context a smoke/probe label toggles (verified by reading `theme2exsel_store_view()` /
  `theme2exsel_fallback_presentation()`). Updated every priced/cart/checkout/account smoke check
  to assert that verified fail-closed reality (`Price on enquiry`, no `offers` in JSON-LD,
  `cx-locked` + "Basket unavailable until pricing is configured", no shortcode) instead of the old
  happy-path assertions, and fixed the stale "...for VAT-inclusive display" text match. A
  region-layer-aware fixture to exercise the real priced/open-shortcode path is out of this card's
  boundary (`theme_stubs.php` is not in it).
- `STYLE_HEADER['Version']` bumped to `1.1.0-dev` to match the bumped `style.css`.

### Presentation-aware copy (blocker 2)
- `inc/home.php:189-201`: the hero "prices" sentence switches on
  `theme2exsel_current_presentation()` (net_plus_vat / us_tax_breakdown / default->all_inclusive)
  instead of a single "Prices include VAT" claim gated on `theme2exsel_show_prices()` alone.
- `page-cart.php:15-33`: dropped the removed WC-tax-display-based `$theme2exsel_incl` gate; now
  gates on `theme2exsel_cart_prices_ready()` and switches the price sentence on the resolved
  presentation.
- `page-checkout.php:13-27`: same correction for the checkout answer line.
- `README.md`: the Tax settings bullet and the Customizer "Store and prices" walkthrough item
  rewritten to describe the per-destination presentation (`inc/price-presentation.php`, founder
  ruling D3) instead of the old "Including tax" / `wc_get_price_including_tax()` / "(inc. VAT)"
  lock.
- `functions.php:15` (one line, declared exception - see card): `THEME2EXSEL_VERSION` bumped to
  `1.1.0-dev` to match `style.css`, else the packager's own `script_deferred_and_versioned` check
  fails on an internally-inconsistent version.

### Version bump
`style.css` `Version: 1.0.4` -> `1.1.0-dev`. `CHANGELOG.md`: new `## 1.1.0-dev - 2026-09-25` entry
(per-destination price presentation, locale registry, nl_NL pack, Dutch B2B gate).

### nl_NL translation
- Regenerated `languages/theme2exsel.pot` via the packager (444 entries, was 423). Diffed against
  `research/localisation/theme-strings/theme2exsel-1.0.4.pot.json`: 36 new msgids, 15 removed (net
  +21) - all from `inc/checkout-fields.php` (VAT-number validators, G2), `inc/customizer.php`,
  `inc/dmcc.php`, `inc/price-presentation.php` (G1's new component), `inc/template-tags.php`,
  `inc/home.php`, `page-cart.php`, `page-checkout.php`, `search.php`,
  `template-parts/product-listing.php`, `woocommerce/content-single-product.php`.
- Wrote nl_NL translations for all 36 (je-register, `btw`/`btw-nummer`/`offertelijst`/`winkelwagen`
  per `termbase_nl.tsv`, reusing established TM phrasing for the unchanged fragment halves),
  appended to `scripts/localisation/locales/nl_NL/drafter_opus_nl_NL.jsonl` (423 -> 459 lines).
- Ran the theme-string pipeline stage by stage (extract/config/draft/check-selftest/check/review/
  compile - the same stages `run_theme_strings.py` runs) against the packager's freshly regenerated
  `languages/theme2exsel.pot`, because `run_theme_strings.py`'s own extract stage requires a
  packaged release zip and the 1.1.0-dev build cannot produce one (see Blockers). Wrote
  `research/localisation/theme-strings/receipt-nl_NL.json` in the same shape `run_theme_strings.py`
  would, with a note explaining the substitution.
- Copied the compiled `nl_NL.po` (from `nl_NL.draft.po`, the pipeline's canonical PO), `.mo` and
  `.l10n.php` into `languages/`; sha256-verified identical to the pipeline outputs.

## Tests / verification
- `php -l`: 38/38 clean (packager's `php_lint_every_file`), including all touched/new files.
- DMCC runner (`dist/_build_theme2exsel/dmcc_runner.php`): `{"passed":548,"total":548}`, unchanged
  before/after this card.
- Packager receipt line: `THEME2EXSEL 1.1.0-dev | self-test 262/273 | php 8.3.33 lint 38/38 | dmcc
  tests 548/548 | smoke 20/20 | 59 files | zip 0 B -> (skipped)`. Baseline (before any edit in this
  card, same commands): `self-test 249/273`, 22 failing checks. The 11 still failing now are an
  exact subset of that original 22 (diffed by name); the other 11 (the 3 renamed VAT invariants
  plus 8 smoke/price-policy/shell/anatomy/fails-closed checks) now pass.
- nl_NL pipeline: `[check] verdict=PASS entries=444 translated=444 failures=0 warnings=30
  waived=2 flagged=123`; `[compile] verdict=PASS translated=444 mo_entries=444 php_messages=444
  php=php-ok`. `receipt-nl_NL.json` verdict PASS.
- `languages/nl_NL.po`/`.mo`/`.l10n.php` sha256 match their `research/localisation/theme-strings/`
  counterparts exactly (`d025403ece5b...`, `c527975d5f24...`, `8ab9fb39f70b...`).

## Blockers / not done (outside this lane's boundary)

Confirmed present in a from-scratch packager run *before* this card touched anything (so none are
introduced by this work, and none are VAT/price/version related):
1. `inc/locale-registry.php` uses a heredoc/nowdoc, which fails the packager's static
   balanced-code lexer (`php_balanced_outside_strings_comments`).
2. `tests/locale/run.php`, `tests/locale/stubs.php`, `tests/price_presentation_harness.php` fail
   the packager's production-code gates (ABSPATH guard, escaped echo, superglobal sanitisation, the
   `example.test`/`shop.test` URL allowlist) and leave `ff_region_*`, `get_locale`,
   `pll_current_language`, `wp_timezone` unresolved in the static call-resolution scan - these are
   dev/QA harness files the packager's production checks were not written for; whether `tests/`
   should be excluded from that scan is a packaging-policy decision outside this card.
3. `inc/seo.php`'s offer-emission source no longer matches `seo_offers_only_when_prices_shown`
   (its `$item['offers']` gate text changed, presumably to read the new price view, when G1 built
   `inc/price-presentation.php`).
4. `inc/customizer.php`'s `no_hardcoded_enquiry_address` check fails.
5. `docs/dmcc-corpus.json` (175 phrases) and `docs/DMCC-compliance.md` (109 doc rows) are out of
   sync (`dmcc_corpus_frozen_and_run`, `dmcc_doc_matches_corpus`, `dmcc_gate_suite_passes` - the
   raw DMCC runner itself is 548/548 clean; only the self-test's doc-sync wrapper fails).
6. Because `a.no_zip` trips on *any* failed self-test check, `dist/theme2exsel-1.1.0-dev.zip` could
   not be produced this run - "packager exit 0" is not fully achievable until items 1-5 are closed
   by their owning lanes. `dist/theme2exsel-1.0.4.zip` was left untouched throughout.
7. The compiled `languages/nl_NL.l10n.php` (from `scripts/localisation/compile_po.py`, outside this
   boundary) has no `defined('ABSPATH') || exit;` guard, so it is also named by
   `php_abspath_guard_everywhere` (folded into item 2's count) - a pipeline/packager contract gap,
   not a translation defect.

New/changed msgids translated: **36**.
