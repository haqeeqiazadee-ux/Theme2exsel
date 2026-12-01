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
