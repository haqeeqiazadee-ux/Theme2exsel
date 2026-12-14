# Envision page gate

Checklist version 1.1 (2026-11-27): added D16 (one row per price key). Version 1.0 (2026-11-27): first release.

Owner: the "Product Page data integrity" session. Reader: the Media360 page-construction session, which builds pages
to these rules. Every new or re-published product page on envision-connect.com goes through this gate. A page is
**certified** (eligible for ads, counted as done) only when it has no FAIL. Warnings never block.

Product identity: products are identified by the UPI (full & final product identifier; GTIN-<14> | ASIN-<CC>-<10> | MPN-<BRAND2>-<part>), computed only by upi.gtin14/brand_key/mpn_key and resolved via upi.resolve_product / app.product_upi_final_20261211. ASIN, EAN, SKU, MPN and store IDs are attributes looked up from/to the UPI; a page is certified per UPI product. Authority: docs/upi-v5/UPI-CONSUMER-CONTRACT.md.

- Gate code: `scripts/t2x_envision/page_gate/` in amazon-dropship-scoring (branch `feat/envision-page-gate`, runtime
  copy in `S:/q/wt-pagegate`): `page_gate.py` (checks), `collect.php` (read-only WP-CLI collector), `catrules.py`
  (category and brand rules). Tests: `tests/t2x_envision/test_page_gate.py` (61 tests: one real live page passes, and
  every rule is shown failing on a deliberately broken copy).
- Run it: `python page_gate.py --ids 79676,122661` | `--batch <batch folder>` (newest live publish receipts) |
  `--since "2026-11-27 09:00"` | `--since-state <file>` (hourly sweep). Options: `--verdicts-csv
  C:/q/page-qa/VERDICTS.csv`, `--certify-file C:/q/envision-48h-launch/certified_pages.json`, `--out <report.json>`.
- Exit codes: 0 every product PASS, 1 at least one FAIL, 2 the gate could not run (never a pass). A run that checked
  nothing is NONE (sweep, nothing changed) or ERROR, never PASS.
- How it sees the page: the collector renders each page as a **guest** on the store server (fresh render, cache
  bypassed), reads the catalogue data, and asks the theme's own builder functions which optional blocks this
  product's data fills. Read-only: it never changes the store.
- QA history: Codex round 1 (6 P1) and round 2 (5 P1) were all fixed; each fix has a test.

## A. Data integrity (catalogue)

| ID | Rule | FAIL when | WARN when | How |
|---|---|---|---|---|
| D01 | The page is a published product | status is not `publish`, or the id is not a product | | collector `get_post_status` |
| D02 | Exactly one category | 0 or 2+ product categories | | `wp_get_object_terms(product_cat)` |
| D03 | The category is a leaf of the department tree | it is a department (has children); a legacy flat top-level bucket (e.g. "Other IT Hardware", "Accessories"); or under the retired duplicate branches Components > Memory (> RAM) / Components > Storage. Allowed childless department: Smart Home & IoT | | category tree from the collector; `catrules.CHILDLESS_DEPARTMENTS`, `LEGACY_BRANCHES` |
| D04 | Category language = product language | an English product in a Dutch term or the reverse (Polylang) | | `pll_get_term_language` vs `pll_get_post_language` |
| D05 | The category fits what the product IS | a beauty / personal-care product (lipstick, perfume, eau de parfum, shampoo, hair conditioner, serum, moisturiser, aftershave, body spray, EDP/EDT ...) in any category other than Health & Beauty. This is the "Revlon Satin **Ink** Lipstick in Ink Cartridges" and "Murad Essential-C **Toner** in Toner Cartridges" rule | the title's head noun (text before " for ", " with ", "(", ",", " - ") names a product type in another department (English titles only) | `catrules.BEAUTY_TITLE`, `catrules.head_rule` |
| D06 | Exactly one brand | 2+ brands | no brand | `product_brand` terms |
| D07 | The brand is canonical | an alias merged on 2026-11-26 (Logitech G -> Logitech, ASUS ROG / ASUS TUF Gaming -> ASUS, WD / WD_BLACK / WD_BLACK (Sandisk) -> Western Digital, INSTAX -> Fujifilm, Patriot -> Patriot Memory, StarTech -> StarTech.com) or a non-brand (Diverse Hersteller, Generic, Unbranded, Tape, Raid) | | `catrules.BRAND_ALIASES`, `NON_BRANDS` |
| D09 | No services on sale (founder 2026-11-11) | the product IS a service, software or licence (care pack, extended warranty, support contract, subscription, licence key, Microsoft Windows / Office, Path Failover, "1-year IT Hardware"), judged on the head noun so "laptop with 3-year warranty" is fine; or it sits in Software & Licensing / Warranty & Care Packs | | `catrules.is_service`, `SERVICE_CATS` |
| D10 | GTIN | present but fails the GS1 check digit (GTIN-8/12/13/14) | no GTIN | `catrules.gtin_ok` on `_global_unique_id` / `ff_ean` |
| D11 | SKU unique | the SKU is on another published product (a product and its own translations may share it) | | collector SQL, grouped by Polylang translation group |
| D12 | Clean title | empty; broken characters (U+FFFD, mojibake such as "Ã©", "â€") | longer than 200 characters; placeholder "... IT Hardware" title | `catrules.MOJIBAKE` |
| D13 | Dutch copy in the matching category | the NL translation's categories are not the NL translations of the EN categories | | `pll_get_post`, `pll_get_term` |
| D14 | Price sanity | `_price` is 0 | a price without a regular price | post meta |
| D15 | A photo | no main photo (featured image) | | `get_post_thumbnail_id` |
| D16 | One row per price key (`_price`, `_regular_price`, `_sale_price`) | a key stored 2+ times with different values (the page may show the wrong price) | a key stored 2+ times with the same or empty value | collector SQL on `wp_postmeta` |

## B. Page format (Product page structure v2, founder spec 2026-11-08; live theme `theme2exsel`)

The guest-rendered page. Block ids are the theme's own.

| ID | Rule | FAIL when | WARN when |
|---|---|---|---|
| S01 | The page renders with the v2 template | HTTP status not 200, or no `pdp pdp--v2` / `product-<id>` | |
| S02 | Required blocks present | missing any of: breadcrumb `crumb`, gallery `col-gallery` + `gallery`, title block `col-head`, buy box `col-buybox`, "How we rank products" `trust`, data provenance line `freshness` | |
| S03 | Spec order, top to bottom | blocks out of this order: crumb, gallery, title block, versions, key facts (`at-a-glance`), about, buy box, accessories, similar, on-this-page (`jump`), product information (`specs`), expandable lines (`box`, `docs`, `compliance`, `sustainability`, `care`, `security`, `licence`), from the manufacturer (`frommaker`), description, videos, more from the brand (`morebrand`), `trust`, `buying`, questions (`faq`), recently viewed, `freshness` | |
| S04 | Breadcrumb = the product's category path | the crumb trail after Home is not the department > leaf names of the product's category; or it shows Uncategorized | |
| S05 | Byline names and links the brand | the byline does not link to the brand's own page (`theme2exsel_brand_url`) or does not contain the brand name (language-independent; typographic quotes folded) | |
| S06 | EAN shown = the product's GTIN | the EAN in the title block differs from the GTIN | GTIN present but no EAN shown |
| S07 | A block with content to show is on the page | the theme's builder says the product's data fills a block (versions, key facts, about, specs, box, docs, from the manufacturer, description, videos) but the live page lacks it. Documents count only when hosted on envision-connect.com (off-site documents are dropped by design) | the theme could not be asked (then raw data counts are used) |
| S08 | Empty blocks are left out | a block on the page has no content beyond its heading; a block is shown that the theme says has nothing; key facts has more than 8 rows | |
| S09 | Similar products never from another department | a card in "Similar products" is in another department; a card repeats; the product itself is shown | a card does not resolve to a product |
| S10 | "More from <brand>" only that brand | a card of another brand | |
| S11 | No ratings or reviews (no-reviews rule) | `aggregateRating` or `Review` in JSON-LD, star-rating markup, "out of 5 stars", "customer reviews" | |
| S12 | Nothing sends the buyer to another site | any link in the product area (breadcrumb to provenance line) whose host is not envision-connect.com or its subdomain (absolute and protocol-relative links) | |
| S13 | Videos load only on click | an `<iframe>` from YouTube / youtu.be / Vimeo in the initial page | |
| S14 | Staff panel never public | staff markers (`m360-staff`, `t2x-staff`, "Staff only", `_t2x_m360_staff`) in the guest page | |
| S15 | Photos | no main photo `gal-main` with src; a photo without alt text (thumbnail buttons need `data-alt` + `aria-label`; the main image needs `alt`) | fewer than 6 photos (spec target 6+) |
| S16 | The page never names Amazon | "Amazon" anywhere in the product-area text | |
| S17 | No zero price | "£0.00" in the product area | |
| S18 | Guest price rule | spec v2 hid prices from guests; the founder made prices public on 2026-11-11 (theme setting `theme2exsel_show_prices()`, currently true). FAIL if the setting is off and a guest sees a price, or if the setting cannot be read | |
| S19 | "On this page" links work | a `#target` with no element on the page | |
| S20 | One page title | not exactly one `<h1>` in the product area | the h1 differs from the product title (display name or the theme's DMCC title gate) |
| S21 | Buy box offers a next step | no basket / quote / sign-in control (`btn`, `button`, `single_add_to_cart_button`), or under 20 characters of text | |
| C01 | No promise the Terms of Sale do not back (board B24, 2026-12-02) | on the meta/social description, any JSON-LD string or the visible product copy: a returns window or free returns, free/fast/EU-wide delivery or dispatch, fixed volume discounts or price-match, reverse-charge VAT, EU-only supply, "positive feedback" claims; JSON-LD that cannot be parsed. Rules and the Terms clause each answers are in `claims.py`; wording the Terms back is listed there verbatim | |

## C. Rules for building (so pages pass first time)

1. **Category from the product's own source category, never from title keywords.** Use
   `C:/q/m360_t0t2/assign_cats.py` (rewritten 2026-11-26): learned source-category map first, then category-text
   rules, then beauty words / beauty-only brands (`beauty_brands.json`), then the title's head noun only; otherwise
   HOLD the product out of the batch (`held_for_category.json`) rather than guess.
2. One brand per product, canonical spelling (D07 list). `rebuild_v2.sh` still maps to WD_BLACK / INSTAX: use
   Western Digital / Fujifilm.
3. No services, software or licences.
4. Re-publishing never changes an existing product's category or brand: `exsel_pick_worker.php` (uncommitted on
   `feat/m360-t0t2-batch1`) keeps them unless the payload sets `force_category` / `force_brand`.
5. Documents: host them on envision-connect.com, or they will not show.
6. At least one photo with alt text; aim for 6+.
7. Leave a block out rather than ship it empty.

## D. Known open issues outside the builder

- Dutch product pages (`/nl/product/...`) return HTTP 404 on the live store (S01). All three sampled NL pages and NL
  product 112449 are affected. Not caused by page building.
