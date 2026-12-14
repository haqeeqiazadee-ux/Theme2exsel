# theme2exsel

A trade-catalogue theme for WordPress and WooCommerce. It takes the page anatomy that large
marketplaces have proven - a header belt with department search, a department strip, list-row
results beside a refinement sidebar, a datasheet product page with a sticky buy box, a home page
built from card rows - and renders it in its own teal-and-amber design system. It is built for
business-to-business selling: **price on enquiry by default**, a quote list the buyer emails to
you, and the WooCommerce basket and checkout when you switch prices on.

What it never shows: sale flashes, struck-through "was" prices, star ratings, reviews,
best-seller or deal badges, countdowns or "only N left" claims (see `docs/DMCC-compliance.md`).
Requests: no third-party request at page load; manufacturer documents open on demand as plain links. Fonts, scripts and styles are files in the theme; every
request a page makes is same-origin (the next page of a listing, the WooCommerce Store API basket
count, a helper endpoint only if you configure one, and a product document on this site opened in
its row). A manufacturer's document on its own site is a plain `rel="noopener noreferrer
nofollow"` link marked "opens the manufacturer's site" - never framed, prefetched or requested by
the page; the buyer's browser goes there only if they click it (the frozen PDP contract, section
3.3, allows the manufacturer's own PDFs and videos on demand as the only remote resources).

- Version 1.2.5-dev · GPL-2.0-or-later · text domain `theme2exsel`
- Requires WordPress 6.4+, PHP 8.1+, WooCommerce 9.0+ (tested on WordPress 7.0.6 and WooCommerce 11.1.0)

## Contents

```
style.css                 theme header
functions.php             loads inc/*
header.php / footer.php   the shell (belt, department strip / footer bands, quote panel)
front-page.php            home: hero strip, quad cards, answer card, new-in rail, sign-in strip
archive-product.php       shop page     } both render template-parts/product-listing.php
taxonomy-product_cat.php  categories    }
search.php                search results, "Didn't find it?" band, zero-results state
page.php, index.php, 404.php, searchform.php
page-cart.php, page-checkout.php, page-account.php   commerce shells around the WooCommerce shortcodes
woocommerce/single-product.php, content-single-product.php, content-product.php
inc/                      setup, customizer, enqueue, dmcc, seo, template-tags, catalogue-data,
                          home, product, quote, assistant, checkout-fields
assets/css/theme.css      compiled stylesheet (theme.min.css is enqueued; critical.min.css is inlined)
assets/css/src/theme-extra.css   theme glue source (compiled into theme.css)
assets/js/theme.js        the one script (theme.min.js is enqueued, deferred)
assets/fonts/             Mulish 400 and 800 (SIL OFL 1.1), served from the theme
languages/theme2exsel.pot
docs/                     DMCC-compliance.md, theme-anatomy.md
manifest.json             every file with its size and sha256
```

## Install

1. WordPress admin → Appearance → Themes → Add New → Upload Theme → choose
   `theme2exsel-1.2.5-dev.zip` → Install → Activate. (Or unzip into `wp-content/themes/` so that
   `wp-content/themes/theme2exsel/style.css` exists.)
2. Install and activate WooCommerce 9.0 or later. The theme runs without it (pages, posts, 404),
   but the catalogue, product and commerce templates need it.
3. Check the PHP on the server: `php -l` every file once after upload, as good practice:
   `find wp-content/themes/theme2exsel -name '*.php' -exec php -l {} \;`
   (The packager already lints every file with PHP 8.3 and renders every template against
   WordPress/WooCommerce stubs before it builds the zip; the receipt says so.)
4. Purge any page cache (LiteSpeed: `wp litespeed-purge all`).

The 1.2.5-dev archive includes 31 configured locale routes and 29 compiled non-default
language packs. Every destination's configured currency and format is in the locale registry.
The non-English catalogues are machine drafts with unresolved string-gate findings; their
receipts and review CSVs in `research/localisation/theme-strings/` record the remaining work.
Keep the locale launch-state and commerce eligibility gates in place until those findings and
the destination's payment and fulfilment checks are resolved.

## WooCommerce settings to set

- **Tax** (WooCommerce → Settings → Tax): enable taxes ("Enable tax rates and calculations").
  How each price is laid out no longer follows WooCommerce's "Display prices in the shop" /
  "during cart and checkout" settings: theme2exsel derives the layout per destination from the
  price-presentation component (`inc/price-presentation.php`, founder ruling D3) - GB and NL
  show the price excluding VAT with the VAT amount and the VAT-inclusive total shown
  separately (the store is B2B-only; see `docs/DMCC-compliance.md`), US shows the price plus
  applicable sales tax, and every other destination shows one total price. WooCommerce's tax
  settings only gate whether prices are computed at all.
- **Cart and checkout pages**: use the classic shortcodes. The theme's shells render
  `[woocommerce_cart]`, `[woocommerce_checkout]` and `[woocommerce_my_account]` whatever the page
  holds, but some extensions read the page content, so put the same shortcode in each page
  (block editor → Classic Shortcode, or "Switch to classic" on the Cart/Checkout block).
- **Brand**: create a global product attribute **Brand** (slug `pa_brand`) and set it on each
  product - it feeds the row facts, the product byline, the brand facet, the "Shop by brand"
  card and the Product structured data. WooCommerce's own Brands taxonomy (`product_brand`,
  WooCommerce 9.6+) is used when `pa_brand` does not exist. With neither, no brand facet or
  brand card is shown - never an empty one.
- **GTIN / EAN**: fill WooCommerce's "GTIN, UPC, EAN or ISBN" field (stored as
  `_global_unique_id`, WooCommerce 9.2+). The theme falls back to an `_ean` meta field, then to
  an attribute named `ean` or `gtin`. 8 to 14 digits or nothing. A product with a GTIN gets
  "Add to quote list"; one without gets "Ask for a quote" by email.
- **Reviews**: the theme switches product reviews and review ratings off and closes comments on
  products. Leave them off.
- **Sorting**: rating and popularity sorts are removed; price sorts appear only when prices are on.
- **Optional product data** (post meta, JSON): `ff_specs` (grouped spec rows), `ff_documents`
  (manufacturer PDFs, https), `ff_box_contents`, `ff_reasons` ("In the brand's words"), plus
  `ff_moq` and `ff_delivery`. See `docs/theme-anatomy.md`. A section with no data is omitted.

## Menus

Appearance → Menus (or Customizer → Menus):

| Location | Shows | Without a menu |
|---|---|---|
| Department strip | under the header belt | "All", the seven largest product categories, "Trade account" |
| Footer column 1-4 | the four footer link columns | the store pages that exist: about, contact, dropshipping, account, basket, departments, delivery, returns, orders, privacy policy, terms (WooCommerce's terms page setting first) |

## Customizer walkthrough

Appearance → Customize → **theme2exsel**:

1. **Store and prices** - *Show prices* (off by default: "Price on enquiry" everywhere, quote
   list, no Offer in structured data; on: each price is laid out per its destination's price
   presentation (`inc/price-presentation.php`, founder ruling D3) - excluding VAT with VAT and
   the VAT-inclusive total shown separately (GB, NL), plus applicable sales tax (US), or one
   total price (every other destination) - with add-to-basket and Offer. It can only be
   switched on while WooCommerce calculates tax (Settings → General → "Enable tax rates and
   calculations"); otherwise the Customizer refuses it and an admin notice says why. The
   basket, checkout and account pages need tax calculation on AND a resolved destination price
   presentation whatever this switch says: otherwise they show "Basket unavailable until
   pricing is configured" and no price, and an admin notice names what is missing),
   *Public enquiry email* (where quote lists and questions go; empty = no email link; with neither
   an email address nor a contact page the theme renders no enquiry link),
   *Contact page* (optional: a page where a person answers; with neither a valid enquiry email
   nor a contact page the automated helper is not shown, because it promises a person replies),
   *Deliver-to label* ("United Kingdom"), *Locale pills* ("United Kingdom, English"),
   *Automated helper endpoint* (empty = the helper answers from the page only; a same-origin
   path enables the server-backed contract documented in `assets/js/theme.js`).
2. **Trade terms (nine rows)** - label, text, clause cite and link for Pricing, Quantity,
   Delivery, Returns, Cancellation, Resold goods, Damage, Warranty, Account. Inherited example
   terms stay hidden until `t2x_terms_approved` is enabled after review. They then feed the
   footer, the buy box, the trade FAQ, the commerce trust band and the helper. Enter only terms
   supported by your published policies before enabling them.
3. **Home hero tiles (six)** - title, line, ground colour (blue, orange, purple, lilac, lime,
   ink), link, up to three images. Empty fields default to the six largest product categories
   that have a thumbnail, their item counts, links and product photos.
4. **Home answer card** - kicker, H1 (default: site title and tagline), answer paragraph
   (default: built from your three largest departments), new-in rail length (4 to 24).
5. **Footer link columns** - the four column headings.

Set a category thumbnail on each top-level product category: the hero and home cards use it.

## Page templates

The basket, checkout and My account pages use the theme shells automatically. To assign by
hand (or to use them on other pages): edit the page → Template → *theme2exsel basket*,
*theme2exsel checkout* or *theme2exsel trade account*. A page with a different template assigned
keeps it.

## Search, AI search and crawlers

- One JSON-LD `@graph` per page: Organization (with the returns-policy link), WebSite with
  SearchAction, BreadcrumbList; CollectionPage + ItemList on product archives with positions
  continuing across pages; SearchResultsPage on search; Product (identity only while prices are
  off; with an Offer when prices are on). Never a rating or review. WooCommerce's own product
  structured data is switched off. Filter `theme2exsel_output_jsonld` to `false` if an SEO
  plugin should own the graph; the head tags (canonical, description, Open Graph) step aside
  automatically when Yoast, Rank Math, AIOSEO, SEOPress or The SEO Framework is active.
- Every archive page is self-canonical and links prev/next with real `<a href>` links; infinite
  scroll fetches those same URLs.
- `noindex,follow` on the basket, checkout, account, internal search results and sort/filter
  variants.
- **robots.txt**: when the web root has no physical `robots.txt`, WordPress serves one and the
  theme adds explicit `Allow` groups for Googlebot, Bingbot, OAI-SearchBot, PerplexityBot and
  ClaudeBot, disallows the commerce routes and sort/filter URLs, and names `wp-sitemap.xml`. If
  you keep a physical robots.txt, copy those lines into it. **LiteSpeed / hPanel**: make sure
  the firewall (WAF, bot protection) does not block those user agents either - robots.txt
  cannot unblock a firewall.

## No third-party requests

The theme enqueues exactly one stylesheet and one deferred script, both theme files; the Mulish
font files are in `assets/fonts/`; icons are inline SVG; there is no analytics, no CDN, no
chat widget, no font service: no third-party request at page load; manufacturer documents open on demand as plain links. The one embed is a product
document on this site; a manufacturer's document elsewhere is a plain `rel="noopener noreferrer
nofollow"` link the page never requests. The WooCommerce generic stylesheets are dequeued (the
theme styles WooCommerce markup itself); WooCommerce's scripts, nonces, notices and payment
gateways are untouched. Payment gateways you install may load their own scripts on checkout -
that is the gateway's choice, not the theme's.

## Development

The compiled assets, `screenshot.png`, `languages/theme2exsel.pot` and `manifest.json` are
built by `roadmap/phase2/amazon_own/prototype/scripts/package_theme.py` in the source
repository, which also runs `php -l` on every PHP file, runs the DMCC gate regression suite
(`inc/dmcc-tests.php`, cases from the certified Python gate; any miss stops the build), renders
every template against WordPress/WooCommerce stubs, runs behaviour probes and the structure
self-test, and writes the zip, re-hashing every member against the embedded manifest. Edit the sources
(`pdp_v2_styles.css`, the catalogue styles, `assets/css/src/theme-extra.css`, `theme.js`), not
the compiled files.

## Licence

GPL-2.0-or-later (see `LICENSE`). Mulish: SIL Open Font License 1.1.
