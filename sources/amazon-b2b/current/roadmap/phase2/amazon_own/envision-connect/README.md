# envision-connect.com on theme2exsel

Supporting files for the EU IT store envision-connect.com, which runs `theme2exsel` 1.2.5-dev
(same source as exsel.trade, `../theme2exsel/`) since 2026-10-16.

## Where it lives

Hostinger account `u589424892`, docroot `~/domains/xtreme-sols.com/public_html` (the domain is
mapped onto that install). SSH lane: `.env.local` `WP_SSH_HOST_TRADE/PORT_TRADE/USER_TRADE` +
`WP_SSH_PASSWORD_TRADE`. The old `WP_SSH_*` + `WP_SSH_PASSWORD_ENVISION` login is rejected since the
November 2026 move, and `integrations/wp_theme/theme_deploy.py`'s `envision` entry still uses it. Theme
files: `prototype/publish/live_theme_sync.py ... --site envision`, which checks each pushed file by SHA-256.
WP-CLI there needs `--skip-plugins=one-click-demo-import` (Electro's demo-import code fatals in
CLI). SFTP drops connections on this host; upload with `base64 -d` over the exec channel.

## mu-plugins (copied to `wp-content/mu-plugins/`)

| File | Does |
|---|---|
| `mu-plugins/envision-home-departments.php` | Keeps non-IT top-level categories (audio/video, gaming, bags, cameras, household) out of the theme's department queries so the home page, department strip defaults and footer are IT only. Remaps the theme's two hard-coded UK strings to EU via `gettext_theme2exsel`. |
| `mu-plugins/envision-pricing-bridge.php` | Provides the four `ff_region_*` functions theme2exsel needs to resolve a price presentation (table mirrors `theme2exsel_presentation_rule()`), and filters `theme2exsel_show_prices` to logged-in users only. Guests: price on enquiry + quote list. Signed in: prices, add to basket, WooCommerce checkout. |
| `mu-plugins/envision-seo.php` | Search and AI search on top of Yoast (2026-11-21): one JSON-LD graph (Yoast's off, the theme's kept and given the company facts from the legal pages), titles and meta descriptions for home, pages, departments and brands, noindex on thank-you/tracking/filter URLs, sitemap without commerce pages, the `/home/` alias or inactive-language (nl) term duplicates, one robots.txt group naming the AI search crawlers, self hreflang, IndexNow pings, a department buying guide after the product grid, the `[envision_trade_faq]` trade FAQ (+ FAQPage) and first-touch source lines on enquiry emails. Content changes and receipts: `C:/q/icqa/envision_seo_20261121`. |
| `mu-plugins/envision-pdp-polish.php` | Product page fixes (2026-11-14): one "Debit and credit cards" entry in the buy box Payment row, the sticky bar price on two lines, an inline minimum-order message at the quantity box, uncropped images in the product card rows, a 30px title on desktop, the cookie button lifted off the sticky bar, "Minimum order: N units", and an "Order received" heading on the thank-you page. |
| `mu-plugins/envision-display-names.php` | Clean English display names (meta `envision_display_name`) for products whose supplier name fails the theme name gate; storefront only, so admin, REST, WP-CLI and syncs keep the supplier name. 818 set on 2026-11-14 (`reports/t2x_envision/pdp_polish_20261114/followups/`). |
| `scripts/t2x_envision/display_names_audit.py` | Read-only check that every published product shows a name passing the theme gate (its own or a display name); `--export` lists the failures for naming. Run after catalogue imports. |
| `mu-plugins/envision-openai-pixel.php` | OpenAI Ads pixel `6Uv3q2cFLRe3YALM1i7shf` (founder, 2026-11-24): the setup script once per front-end page at the top of `wp_head`, parked behind marketing consent when Exsel Consent is installed (like the Meta pixel), plus `order_created` on the thank-you page for the buyer holding the order key, for processing/completed/on-hold orders, with amounts in minor units and `event_id` = `order-<order ID>`; data inside the script is hex-escaped (`JSON_HEX_TAG` and friends), so an order line name cannot end or re-open the script element. `debug:true` stays as OpenAI supplied it until events are confirmed (`ENVISION_OPENAI_PIXEL_DEBUG`). Live since 2026-11-24 (server sha256 `c95d2f0e…977a`, the version before the escaping fix). The escaping fix from Codex PR 444 round 1 is in this copy and still has to be uploaded: back up the server file, `php -l`, replace, purge the cache. Tests: `tests/t2x_envision/test_openai_pixel_clone.py`. |
| `mu-plugins/envision-social-login.php` | Sign in / sign up with Google, Facebook or Amazon on the account page (OAuth code flow, state bound to a browser cookie, PKCE for Google and Amazon). A button shows only when that provider's client id and secret are set: wp-config constants `ENVISION_<PROVIDER>_CLIENT_ID/SECRET`, or the `envision_social_login` option written by `scripts/t2x_envision/social_login_keys.py`. Never matches an existing account by e-mail: a signed-in customer connects a provider under Sign-in options on the dashboard; a password change or reset drops links; staff accounts are refused. Redirect URIs: `https://envision-connect.com/social-login/<google|facebook|amazon>/callback`. |

## Site settings applied (not files)

- Theme `theme2exsel` active; Electro and `electro-extensions` installed but inactive
  (`electro-extensions` must stay off: its Elementor widgets call Electro functions and 500 the home).
- `WPLANG` cleared (en_US). With `en_GB` the theme switches to its hard-coded exsel.trade
  "approved home" and ignores the Customizer hero tiles.
- Front page: blank page 111226 (old Elementor home 5132 untouched).
- Customizer: `t2x_show_prices` on (gated to login by the bridge), enquiry email
  `sales@envision-connect.com`, deliver-to `Netherlands`, six IT hero tiles with product thumbnail
  ids, answer card copy, menu 32617 "Departments" on `primary`.
- Backups on the host: `~/backups/envision-connect-pre-theme2exsel-<ts>.sql` + sidebars and
  `theme_mods_electro` json.

## Rollback

```
wp theme activate electro
wp option update page_on_front 5132
wp option update WPLANG en_GB
wp plugin activate electro-extensions
rm wp-content/mu-plugins/envision-*.php
```

## Also removed on 2026-10-16

A legacy "Header Footer Code Manager" snippet (wp_hfcm_scripts id 1, location footer, 21 KB
of `footer-jd` markup: logo, phone, Find it fast / Policy / Categories menus) printed a second
footer under the theme's own. It is set to `inactive`, not deleted; re-activate it in HFCM to
restore.
