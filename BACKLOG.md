# Backlog (not blocking 2.0.0 build; listed so nothing is lost)

## From Codex QA round 1 (2026-11-30)
- **Q4 (P2)** `build/e2e_fresh_site.py`: the product-page gate checks the six structure-v2 layout markers only.
  Sections that need data (accessories, manufacturer content, videos, Q&A, documents) are not exercised because
  the demo catalogue carries no such data. Next: add demo meta for those blocks in `make_demo.py` and assert them.
- (P1 Q1–Q3 fixed in the one allowed fix round; Q5 fixed.)

## Theme gate (`prototype/scripts/package_theme.py`) failures in files this work did not touch
Before this work the gate stopped at 160/301 with every smoke render fatal (stub set incomplete). After the stub
completion it is 284/301, smoke 20/20 renders clean. The remaining 17 are in other lanes' code:
`template-parts/category-v2.php`, `template-parts/results-v2.php`, `inc/category-v2.php`, `inc/results-v2.php`,
`inc/m360.php`, `inc/pdp-v2.php` probes (anatomy, videos, similar, documents), the locale packs, `theme2exsel_mailto`,
price-presentation and identity-gate checks. They need their owning lanes.

## Before listing on ThemeForest (founder-side or next session)
- Replace `screenshot.png` (1200x900) with a render of the demo store: the current one shows a real manufacturer
  product photo. Needs a browser for screenshots (Donut CDP; set `T2X_CDP` for `e2e_fresh_site.py`).
- Run the WordPress Theme Check plugin and Lighthouse on the demo site (BUILD-SPEC gates 4 and 6).
- Visual check of the consent bar and docs at 375 px (no browser was available to this session).
- Preview hosting, item page, ThemeForest account: founder.

## Codex round 4 (FINAL, 2026-12-01, suite at 0a9868b): REJECT, held for the founder
Round-3 fixes S1/S2 held (no finding against them). Open:
- **T1 (P1)** `plugin/theme2exsel-core/modules/checkout.php` ~733: hidden-price mode relies on the theme's
  `theme2exsel_show_prices` hook. With a different WooCommerce theme active, WooCommerce's own price HTML and
  Product structured-data offers still show. With theme2exsel active (the sold configuration) the theme
  suppresses them. Fix: plugin-owned filters on `woocommerce_get_price_html` and
  `woocommerce_structured_data_product_offer` when prices are hidden.
- **T2 (P2)** same file ~85: the plain-permalink order-pay check accepts only `/` or `/index.php`, so a store
  installed in a subdirectory with plain permalinks loses the legitimate order-pay exception. Fix: compare with the
  install-relative checkout path.
Founder (via Master Controller, 2026-12-01 ~10:45 UTC): "do more reviews until it passes". T1 and T2 fixed in the
next commit; regression probes in build/probe_hidden_prices.py (62 checks, PASS).
