# theme2exsel 2.0 — the sellable, launch-in-minutes suite

**Status:** contract, 2026-11-30. Founder brief: make theme2exsel a full clone of the theme that runs
envision-connect.com, minus what is unique to that store (logo, content, identity), so a new store can be
launched in minutes; quality bar = what Envato (ThemeForest) would accept as a sellable WooCommerce theme.

## 1. What envision-connect.com actually runs (measured, read-only)

| Layer | Source read | Finding |
|---|---|---|
| Theme | live tree via `fetch_tree.py` snapshot, fetched 2026-11-29T22:16Z (`E:/t2x-env/full/envision`) | `theme2exsel` 1.2.5-dev. 4,282 files, of which 4,115 are server-side `.bak` copies. Real source = repo `main` (6229334f) **plus** the PR 441 identity fix (own-brand numbers, multiplier claims), which was merged into the build copy `reports/envision_bestseller_b2b/20261107_m360_build/theme_new` and never into the canonical theme. `main` is otherwise **ahead** of live (guest checkout filter, "ordered with" row, data-nosnippet, folded PDP polish CSS). Only live-unique file: `assets/img/envision-connect-logo-white.png` (identity, excluded). |
| Must-use plugins | same snapshot, `wp-content/mu-plugins` | 31 PHP + 2 JS + 1 CSS + 2 folders (front-page/page template overrides, 11 MB Tesseract OCR bundle). This layer, not the theme, carries most of what makes the Envision store look and behave as it does. Inventory: `S:/q/t2x-envato-work/mu_inventory.json`. |
| Code Snippets | `wp_snippets`, read-only `wp eval-file` | 56 snippets, 7 active. Theme-relevant: #57 "page landmarks" (legal / quote / track page wrapper, centred 1180 px legal layout), #55 product FAQ schema, #5 hide price for guests. |
| Theme mods / options | `wp option get theme_mods_theme2exsel`, `t2x_*` | Six hero tiles, nine trade terms, answer block, catalogue v2 flag, show-prices, enquiry email, locale pills, custom logo, seller block `t2x_pdp_seller`. |
| Plugins | `wp plugin list` | 37 active (Woo, Elementor/Pro, Polylang Pro, Yoast, tier pricing, min-max, Stripe/PayPal/WooPayments/Amazon Pay, Email Template Customizer, LiteSpeed, …). The suite depends only on WooCommerce; others are optional integrations. |

Secrets read during this survey (catalogue secret, assistant endpoint) stayed in the local scratch folder
and are never copied into the suite.

## 2. Product shape

Founder decision 2026-11-30: the sellable parts live in their own product repo
`C:/Users/PC/Projects/theme2exsel-suite` (clean history, no private store data). The theme itself stays single-source
in `amazon-dropship-scoring/roadmap/phase2/amazon_own/theme2exsel` and is pulled in by the packager.

```
theme2exsel-suite/                 (product repo)
  BUILD-SPEC.md                    this file
  plugin/theme2exsel-core/         companion plugin (Envato "plugin territory"), installed by the setup wizard
  child/theme2exsel-child/         child theme
  demo/                            licence-clean demo: demo.json (products, pages, menus, customizer), images
  docs/documentation/              HTML documentation (Envato format) + screenshots
  licensing/                       GPL texts, credits (Mulish OFL 1.1, own icons, generated images)
  build/package_suite.py           builds every zip + the Envato bundle; runs all gates
  build/make_demo.py, build/e2e_fresh_site.py
theme source  = amazon-dropship-scoring/roadmap/phase2/amazon_own/theme2exsel (2.0.0), env T2X_THEME_SRC
```

## 3. The theme (2.0.0)

1. Fold in PR 441 (`theme2exsel_identity_own_name_ok`, `theme2exsel_identity_has_multiplier`) from the build copy.
2. Page templates from snippet 57 + `envision-pages.css`: **Legal page** (centred 1180 px, header block,
   sticky contents list, card) and **Centred page** (quote, tracking, contact). Legal text is never run
   through the DMCC scrubber (snippet 57 lesson: it can delete clauses).
3. Home options that Envision implements in mu-plugins, as Customizer settings:
   `home_priced_only` (envision-home-priced), department allow/deny list (envision-home-departments),
   help-button offset above the sticky bar (envision-help-above-sticky).
4. Brand neutrality: no Envision / Fairfields / exsel hostnames, names, numbers or logos in code, CSS or
   comments that ship; wordmark from site title; colour presets in the Customizer.
5. Envato hygiene: every output escaped, every input sanitised and nonce-checked, `theme2exsel_` prefix,
   text domain on every string, no remote requests at page load, no plugin territory (SEO/robots, pixels,
   social login, invoices, tracking, security) left active in the theme when the companion plugin is
   active (theme copies stay as fallbacks guarded by `theme2exsel_core_active()` so live sites are unaffected).
6. `readme.txt` (WP format), `style.css` header (Version 2.0.0, Requires at least 6.5, Tested up to 7.1,
   Requires PHP 8.1, WC tested), screenshot 1200x900 from a demo render (no third-party product imagery).
7. **Product page = structure v2, the only and default layout** (founder 2026-11-30, reference
   `C:/Users/PC/Downloads/product_page_structure_v2.html`, the same document `inc/pdp-v2.php` cites). Order:
   header, breadcrumb, gallery (videos in the strip), title block (brand, title, EAN, part number), price line,
   version/kit buttons, key facts (≤ 8 rows), About this item, short buy box (price or "Sign in to see your price",
   delivery, stock, quantity, Add to basket, Buy now, one-line term links), bought together / accessories, related in
   the same category, more from the brand, two side-by-side spec tables with one-row sections folded into lines,
   image-led manufacturer section, one video player with a list, questions + ranking disclosure where reviews would
   be (no stars, no counts), documents on our own site, bottom bar on phones. Blocks with no data are omitted. The
   demo import must give at least one product data for every block, and the fresh-site E2E checks each block's id.
8. Fix the packaging gate's stub set (`untrailingslashit`, `wp_create_nonce`, …) so the smoke stage runs again.

## 4. The companion plugin `theme2exsel-core`

One settings screen (WooCommerce → theme2exsel), one option per module (`t2xc_<module>`), one shared
identity record (`t2xc_identity`: store name, legal name, address, company number, VAT number, email,
phone, WhatsApp, logo id) that every module and the legal templates read. Text domain
`theme2exsel-core`. Each module is a file under `modules/`, registered with
`theme2exsel_core_register_module( id, label, default_on, file )`, loaded only when enabled.

| Module (default) | Ported from | Generalisation |
|---|---|---|
| `consent` (on) | exsel-consent.php | wording + categories from settings; Accept all / Essential only; gates pixels |
| `shield` (on) | exsel-shield.php | same rules, allow-list and limits as settings; no hard-coded hosts |
| `seo` (on) | envision-seo.php, envision-llms.php, snippet 55, polylang REST default | yields to Yoast/Rank Math for titles; JSON-LD, robots (AI crawlers), llms.txt, IndexNow key, FAQ schema from site data |
| `pixels` (off) | envision-meta-pixel.php, envision-openai-pixel.php | IDs as settings, only after consent |
| `social_login` (off) | envision-social-login.php | Google / Facebook / Amazon client id+secret settings |
| `invoices` (on) | envision-vat-invoice.php | number prefix + start, seller block from identity |
| `tracking` (on) | envision-dhl-tracking.php | carrier list with URL templates (DHL, UPS, FedEx, DPD, Royal Mail, custom) |
| `enquiries` (on) | envision-enquiries.php/.js | trade-enquiry page + form block/shortcode, reference ids, email to identity email |
| `order_notes` (on) | envision-emails.php, envision-email-blocks.php | MOQ and delivery notes in order emails; Email Template Customizer markers when that plugin is active |
| `checkout_guards` (on) | envision-cart-session.php, envision-cart-price-guard.php, envision-checkout-guards.php | basket-merge, unpriced-item guard, express-pay guard as toggles |
| `pricing` (on) | envision-pricing-bridge.php, snippet 5 | buying model: price on enquiry / prices after sign-in / prices for all; guest checkout for priced items (`theme2exsel_guest_can_buy`) |
| `content` (on) | envision-display-names.php, envision-description-clean.php, envision-store-fixes.php, envision-show-password.php, envision-redirects.php | display-name override field, configurable import clean-up patterns (none by default), store fixes, password eye, admin-managed 301 list (empty by default) |
| `assistant` (off) | envision-assistant-widget.php/.js, envision-assistant-bridge.php | endpoint + shared secret settings; signed read-only catalogue API; the theme's rule-based helper stays the default |

Excluded (unique to envision-connect.com or host-specific): envision-shipping.php (private DHL sheet
engine), envision-nl-price.php (Set Prices meta), the Envision redirect list, display-name and
description pattern data, assistant OCR bundle (11 MB; may return as an optional add-on), hostinger-*.php,
the Railway assistant service URL and secrets, pixel IDs, logos, legal text, Polylang NL content.

### 4.1 Plugin code contract (binding for every module author)

Files (kept few on purpose: every new code file costs one ~10 min disk-first claim, run one at a time):

```
theme2exsel-core/
  theme2exsel-core.php        bootstrap: constants, registry, identity, settings screen, helpers   (controller)
  includes/setup.php          setup wizard, WP-CLI `wp theme2exsel setup`, demo importer
  modules/privacy.php         consent + pixels
  modules/security.php        shield
  modules/seo.php             seo + llms.txt + FAQ schema + Polylang REST default (+ theme seo.php relocated at build)
  modules/accounts.php        social login
  modules/orders.php          invoices + tracking + order-email notes
  modules/enquiries.php       trade enquiries
  modules/checkout.php        basket merge, unpriced guard, express-pay guard, buying model / guest buying
  modules/content.php         redirects, display names, import clean-up, store fixes, password eye
  modules/assistant.php       external assistant widget + signed catalogue API
  assets/core.css, core.js    front + admin (unminified source; .min built by the packager)
  languages/theme2exsel-core.pot, readme.txt, uninstall.php (options only)
```

API every module may call (defined in the bootstrap; nothing else is shared):

* `theme2exsel_core_register_module( string $id, array $args )` — args: `label`, `description`, `default` (bool),
  `file` (path), `settings` (array of field specs: `key`, `label`, `type` text|textarea|url|email|bool|select|
  number|secret|lines, `default`, `choices`, `help`). Called at file scope in the bootstrap's module table, not by modules.
* `theme2exsel_core_enabled( string $id ): bool`
* `theme2exsel_core_get( string $id, string $key, $fallback = null )` — module setting (option `t2xc_<id>`, array).
* `theme2exsel_core_identity( ?string $key = null )` — keys: `store_name, legal_name, address (multi-line),
  country, company_no, vat_no, email, phone, whatsapp, logo_id, support_hours`. Empty string when unset; callers
  omit, never print placeholders.
* `theme2exsel_core_active(): bool` (also used by the theme), `THEME2EXSEL_CORE_VERSION`, `THEME2EXSEL_CORE_DIR`,
  `THEME2EXSEL_CORE_URL`.
* Secrets (`type: secret`) are never echoed back into forms (placeholder "saved"), never sent to the browser.

Rules: prefix `theme2exsel_core_` / `t2xc_`; text domain `theme2exsel-core`; every echo escaped; every form
nonce + `manage_woocommerce` capability; REST routes with `permission_callback`; no remote request unless the
module is on and its endpoint/ID is configured; consent-gated tags print nothing until consent; no Envision,
Fairfields or exsel identity, ID, URL, number or wording anywhere; PHP 8.1+, WordPress 6.5+, WooCommerce 9+;
graceful no-op when WooCommerce is inactive; HPOS-compatible order meta (`$order->get_meta()`); declare
`custom_order_tables` compatibility.

## 5. Launch in minutes

* **Setup wizard** (core plugin, Appearance → theme2exsel Setup): identity → buying model → WooCommerce
  install/activate (official plugin installer API) → demo or empty start → finish (permalinks, Woo pages,
  legal pages from neutral templates with a "have this reviewed" banner, menus, home tiles, tax display incl.).
* **WP-CLI:** `wp theme2exsel setup --config=site.json [--demo]` does the same non-interactively; this is
  the "new store in minutes" path and the E2E test path.
* **Demo:** 24 products in 6 departments with generated, licence-clean images; pages; menus; widgets;
  hero tiles; trade terms. No supplier or manufacturer imagery, names of real people, or real company data.

## 6. Gates (all must pass before the founder sees "done")

1. `php -l` on every PHP file (PHP 8.3 local).
2. Theme gate `prototype/scripts/package_theme.py` green incl. smoke renders (stub set fixed).
3. Static Envato checks in `build/package_suite.py`: escaping on echo, nonce + capability on state change,
   prefixes, text domains, no remote URLs at load, no brand strings, licence headers, zip structure.
4. WordPress Theme Check plugin (wordpress.org) run on the local site: 0 REQUIRED.
5. **Fresh-site E2E:** blank WordPress 7.1 on SQLite (`S:/q/t2x-envato-work/wp`) → install the three zips →
   `wp theme2exsel setup --demo` → home, category, search, product, cart, checkout, account, legal,
   enquiry, 404 all 200 with zero PHP notices in `debug.log`; screenshots at 1440 and 375 px; time from
   blank to working store recorded.
6. Lighthouse on home, category and product of the demo site (served compressed).
7. Independent QA: one Codex pass + at most one fix round (founder cost cap 2026-10-19).

## 7. Out of scope here

Deploying to any live site; changing envision-connect.com or exsel.shop; publishing on ThemeForest
(account, item page and preview hosting are the founder's).

## 8. As built (2026-11-30)

* Module ids as shipped: consent, pixels, shield, seo, social_login, invoices, tracking, order_notes, enquiries,
  checkout_guards, pricing, content, assistant (display + redirects merged into `content`).
* Modules load on `after_setup_theme` priority 1 (no early-translation notices); the relocated theme files
  (`includes/theme-seo.php`, `includes/theme-checkout-fields.php`) load at plugin load, before the theme.
* Page layouts "Legal page" and "Centred page" are registered through `theme_page_templates` and rendered by
  `page.php` (no extra template files).
* Theme 2.0 adds: PR441 identity fix, block patterns (page hero, steps, panel) and the `t2x-surface` group style
  (old `exsel-surface` class still styled), companion-plugin one-click install from `plugins/theme2exsel-core.zip`,
  priced-only home + department exclusion (Customizer → Home), neutral defaults and a "Show the trade terms" switch,
  policy-page word filter replacing a hard-coded store name, GTIN read through the WooCommerce getter.

## 9. Hidden prices are fail-closed (2026-12-01, after Codex round 6)

While the buying model hides prices from a viewer (price on enquiry; prices after sign-in while signed out), the
companion plugin withholds the price at WooCommerce's data layer: product, variation and variation-range price
getters return no price and `is_on_sale` is false, with the variation price cache keyed by that state. Every
consumer (theme, blocks, widgets, feeds, pixels, Store API, REST, AJAX) therefore inherits "no price". Allowlist:
admin screens, staff (edit_products / manage_woocommerce), cron, WP-CLI, and the verified order-pay request.
Output-level guards (Store API stripping, structured data, price filters/ordering, price blocks) remain as defence
in depth. The regression gate is `build/probe_hidden_prices.py`: a path-agnostic crawl of every front-end response
type that fails on any known price form, plus behavioural checks for basket/checkout writes and order-pay.
