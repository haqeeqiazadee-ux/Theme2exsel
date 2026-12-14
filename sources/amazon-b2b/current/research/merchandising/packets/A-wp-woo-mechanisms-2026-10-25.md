> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# R&D packet (T2): showing products picked live from Supabase on WordPress + WooCommerce (theme2exsel)

Checked on: 2026-10-25. Lane: external R&D, web only. I did not contact any of the founder's sites or Hostinger accounts. No secrets are in this file.
Labels: **VERIFIED** means I fetched the primary page and checked the claim on 2026-10-25 (URL given). **REPORTED** means it comes from a secondary source, a search extract, or my own engineering inference (source given). **UNKNOWN** means it needs a probe (see section 10).

Target chain: Supabase <-> Connector (selection/promotion) <-> WordPress <-> theme2exsel (a classic PHP theme).

---

## 0. Bottom line

- Do not try to make WooCommerce read products straight from Supabase by replacing its product data store. WooCommerce's own docs say the product admin screens still list products through WordPress queries (WP_Query), and its storefront Store API does too. The core product store also runs about 16 direct SQL queries against wp_posts, postmeta and the lookup table.
- The fresh, non-static design that fits Hostinger is **push plus local render**:
  1. The Connector picks products for each slot and pushes a signed, versioned "slot manifest" to each site.
  2. WordPress stores the manifest locally and renders the slots from local data.
  3. LiteSpeed caches the pages, each tagged by slot, and purges a slot's tag whenever its manifest changes.
  4. Woo product posts are created just in time (keyed by GTIN), and only for products that some manifest actually allocates.
- For the few slots that really must change per request, add one of two layers on top:
  - an **ESI** block (Edge Side Includes, a cached page fragment). This is only possible if Hostinger's server has ESI turned on, which is UNKNOWN;
  - or a **client-side JSON slot**: a REST endpoint cached by LiteSpeed for 60-300 s, with a server-rendered default kept in the HTML for crawlers.
- Supabase stays the source of truth and the place the selection runs. It is never called on the page-render hot path.

---

## 1. Custom WooCommerce data stores (`woocommerce_data_stores`)

| # | Finding | Label |
|---|---|---|
| 1.1 | The `woocommerce_data_stores` filter maps store slugs to classes. You replace a store by reassigning its slug. The official example swaps the **coupon** store, not the product store. | VERIFIED: https://developer.woocommerce.com/docs/how-to-manage-woocommerce-data-stores/ |
| 1.2 | The docs say core stores can be swapped for "a different database structure, type, or even be powered by an external API". They give no API-backed example. | VERIFIED (same URL) |
| 1.3 | The same docs warn that several WooCommerce screens still use WordPress to list objects, and name products. WP_Query cannot see data outside the meta tables, so admin lists and filters break. | VERIFIED (same URL) |
| 1.4 | There are separate store slugs for `product`, `product-grouped`, `product-variable` and `product-variation`. All four would need replacing. | VERIFIED (same URL) |
| 1.5 | `WC_Product_Data_Store_CPT::read()` calls `get_post()` and throws "Invalid product." when no product post exists. | VERIFIED: https://raw.githubusercontent.com/woocommerce/woocommerce/trunk/plugins/woocommerce/includes/data-stores/class-wc-product-data-store-cpt.php |
| 1.6 | The same class runs direct `$wpdb` SQL against posts, postmeta and the lookup table in about 16 methods, including `search_products`, `get_product_id_by_sku`, `get_product_id_by_global_unique_id`, `is_existing_global_unique_id`, `get_on_sale_products`, `get_related_products`, `find_matching_product_variation` and the stock and sales updates. An external store must re-implement all of them. | VERIFIED (same URL) |
| 1.7 | `WC_Product_Factory::get_product()` primes WordPress post caches and resolves the product type through `WC_Data_Store::load('product')->get_product_type()`, unless a plugin overrides it with the `woocommerce_product_type_query` filter. It also uses `get_post_type()` to resolve IDs. Products are therefore assumed to be integer post IDs. | VERIFIED: https://raw.githubusercontent.com/woocommerce/woocommerce/trunk/plugins/woocommerce/includes/class-wc-product-factory.php |
| 1.8 | The Store API product listing (which the Cart/Checkout blocks and product blocks rely on) runs `new \WP_Query()` with `post_type` = `product`. Products that are not posts are invisible to it. | VERIFIED: https://raw.githubusercontent.com/woocommerce/woocommerce/trunk/plugins/woocommerce/src/StoreApi/Utilities/ProductQuery.php |
| 1.9 | When the cart reloads from the session, it calls `wc_get_product(variation_id ?: product_id)` and silently drops items whose product does not exist. So the cart needs a stable, resolvable integer ID. | VERIFIED: https://raw.githubusercontent.com/woocommerce/woocommerce/trunk/plugins/woocommerce/includes/class-wc-cart-session.php |
| 1.10 | Real-world evidence is thin. The only public example found, `coderkevin/woocommerce-product-inventory-datastore`, overrides just the inventory count from an external API. Its README calls it demo code that is not close to production-ready, and it was archived in June 2020. | VERIFIED: https://github.com/coderkevin/woocommerce-product-inventory-datastore |
| 1.11 | WooCommerce's own "Custom Product Tables" replacement store was released as a beta in 2018 with a "do not use on a live store" warning. Its repo lists no releases. The custom-tables effort shipped for orders only (HPOS). | VERIFIED: https://developer.woocommerce.com/2018/07/17/woocommerce-custom-product-tables-beta/ and https://github.com/woocommerce/woocommerce-product-tables-feature-plugin |
| 1.12 | HPOS (High-Performance Order Storage) concerns order tables only. Order line items store `_product_id`, so orders keep needing a resolvable product post if you want admin links, analytics (`wc_order_product_lookup`) and re-orders. | REPORTED (inference from WooCommerce's architecture; HPOS plan at https://developer.woocommerce.com/2022/01/17/the-plan-for-the-woocommerce-custom-order-table/) |

**Verdict:** this is not production-viable for this stack. Even a read-through store would still need a post row per product for search, the Store API, the cart, admin, sitemaps and the SEO plugins. At that point it is just materialisation with extra risk. The sites are enquiry-only, so nothing needs Woo's cart for display at all.

---

## 2. Just-in-time materialisation (create the Woo post only when first needed)

| # | Finding | Label |
|---|---|---|
| 2.1 | I found no off-the-shelf plugin that creates WooCommerce products when a page is first viewed or an item is first added to the cart. miniOrange Product Sync, WPGetAPI "API to Posts" and Anysync are all scheduled or manual batch importers. A JIT layer would be custom code, roughly 300-600 lines in a mu-plugin. | REPORTED: https://wpgetapi.com/downloads/api-to-posts/ , https://plugins.miniorange.com/?p=229576 (search extracts) |
| 2.2 | Core already has a database-level guard against concurrent duplicate SKUs: the private method `obtain_lock_on_sku_for_concurrent_requests`. It inserts a placeholder lookup row first (filter `wc_product_pre_lock_on_sku`, since 9.3.0). Setting SKU = GTIN-14 lets JIT creation reuse it. | VERIFIED (method exists in the CPT store source, 1.5 URL); behaviour detail REPORTED via https://wp-kama.ru/plugin/woocommerce/function/WC_Product_Data_Store_CPT::obtain_lock_on_sku_for_concurrent_requests |
| 2.3 | Core can look products up by GTIN: `get_product_id_by_global_unique_id` and `is_existing_global_unique_id`. That fits the `_global_unique_id` key the theme already uses. | VERIFIED (1.5 URL) |
| 2.4 | The Store API add-to-cart route accepts only a real product or variation `id`. The filter `woocommerce_store_api_add_to_cart_data` (WooCommerce Blocks 8.8, with access to the request) can rewrite the request data before the item is added. That is the hook point for "GTIN in, then materialise, then product ID". | VERIFIED (add-item contract): https://developer.woocommerce.com/docs/apis/store-api/resources-endpoints/cart/ ; filter REPORTED: https://developer.woocommerce.com/2022/10/25/woocommerce-blocks-8-8-0-release-notes/ (search extract) |
| 2.5 | Recommended trigger points, all of them **allow-listed**, meaning only GTINs present in a pushed manifest for that site: (a) when a manifest arrives, which pre-materialises only that manifest's products; (b) when a request for an unknown product slug matches a manifest entry; (c) on enquiry or add-to-cart. Never materialise from arbitrary GTINs in a URL, or crawlers and bots can mass-create posts. | REPORTED (design inference) |
| 2.6 | Risks and mitigations. **Race:** use the SKU lock, or MySQL `GET_LOCK('mat_'.gtin)`, then upsert. **Orphans:** posts whose product has rotated out of every manifest go to a "parked" state (still published but delisted, see §5) rather than being deleted; a cron reaper handles posts that were never viewed. **Latency:** a first view that materialises costs about one `wp_insert_post` plus meta writes (tens of ms). That is acceptable because pre-materialising on manifest push takes the cost off the visitor's path. **Cache:** set `litespeed_tag_add('gtin_'.$gtin)` on the product page so a refresh of that product's content purges exactly that page. | REPORTED (engineering inference) |
| 2.7 | Rendering virtual pages with no post at all (a rewrite rule plus `template_redirect` / `template_include`, optionally with a fake WP_Post) is a known WordPress pattern. It would bypass Woo's `single-product.php` and the product globals that theme2exsel relies on, so it means more template rework than JIT posts. | REPORTED: https://metabox.io/how-to-create-a-virtual-page-in-wordpress/ , https://tomjn.com/2013/07/26/content-without-posts/ |

---

## 3. Fresh blocks inside a cached page

### 3a. LiteSpeed ESI

| # | Finding | Label |
|---|---|---|
| 3.1 | ESI splits a page into fragments that can each be cached privately, cached publicly with their own TTL, or not cached. **OpenLiteSpeed does not support ESI.** It needs LiteSpeed Web Server Enterprise, LiteSpeed Web ADC or the QUIC.cloud CDN. On shared hosting, the hosting company must enable cache and ESI at server level. | VERIFIED: https://docs.litespeedtech.com/lscache/lscwp/cache/ |
| 3.2 | ESI is off by default when LiteSpeed is installed and must be enabled server-wide by the hosting company. | REPORTED: https://docs.litespeedtech.com/cp/cpanel/lscache/ (search extract) |
| 3.3 | Plugin API: `apply_filters('litespeed_esi_url', $block_id, $wrapper, $params, $control='private,no-vary', ...)` emits the include tag. `do_action('litespeed_esi_load-{block}')` renders the block body, and inside it `litespeed_control_set_ttl` / `litespeed_control_set_nocache` set its caching. Each **uncached** ESI block costs its own subrequest, so keep the count low. | VERIFIED: https://docs.litespeedtech.com/lscache/lscwp/api/ |
| 3.4 | Tags and purge: `do_action('litespeed_tag_add', $tags)`, `do_action('litespeed_purge', $tags)`, `litespeed_purge_esi` and `litespeed_purge_private_esi`. At server level the headers are `X-LiteSpeed-Tag` and `X-LiteSpeed-Purge: tag=...` (tags must be ASCII with no spaces or commas; no wildcards). A `stale` marker lets stale copies be served while the cache rebuilds. | VERIFIED (plugin API, same URL); header syntax REPORTED: https://docs.litespeedtech.com/lscache/devguide/controls/ (search extract) |
| 3.5 | `X-LiteSpeed-Cache-Control` overrides `Cache-Control`, and `esi=on` turns on ESI parsing for that response. The raw include tag is `<esi:include src=... cache-control='public' cache-tag=.../>`, with up to 10 levels of nesting. | VERIFIED: https://docs.litespeedtech.com/lscache/devguide/advanced/ |
| 3.6 | Hostinger runs LiteSpeed web servers. A Hostinger tutorial describes the LSCWP ESI setting. **No Hostinger page says whether its Web/Cloud servers are LSWS Enterprise with ESI turned on.** | VERIFIED (LiteSpeed in use): https://www.hostinger.com/tutorials/how-to-use-hostinger ; ESI setting described: https://www.hostinger.com/tutorials/wordpress-litespeed-website-optimization-tool/ (search extract); server ESI status **UNKNOWN**, so probe P1 is needed |
| 3.7 | Caveats: ESI widgets do not work on WordPress 5.8 and later. Cloudflare APO must be off when ESI is used. | VERIFIED: https://docs.litespeedtech.com/lscache/lscwp/cache/ |
| 3.8 | The LSCWP plugin reads a server variable `$_SERVER['X-LSCACHE']`, which holds a list of server cache capabilities (its source checks it for the `crawler` value). Reading this variable from a web request is the cheapest way to see what the server offers. | VERIFIED: https://raw.githubusercontent.com/litespeedtech/lscache_wp/master/src/router.cls.php ; that it lists `esi` REPORTED |

### 3b. Alternatives

| # | Finding | Label |
|---|---|---|
| 3.9 | LSCWP can cache WordPress REST API responses ("Cache REST API"), with its own "Default REST TTL". So a `/wp-json/exsel/v1/slot/{id}` endpoint can be cached by LiteSpeed for 60-300 s and purged by tag, with no external CDN. | VERIFIED: https://docs.litespeedtech.com/lscache/lscwp/cache/ |
| 3.10 | LSCWP's "Serve Stale" setting makes visitors get the most recently purged copy while a fresh one is generated. In effect this gives stale-while-revalidate behaviour after a tag purge. | VERIFIED (same URL) |
| 3.11 | Default public TTL is one week; private TTL ranges from 60 to 3600 s. | VERIFIED (same URL) |
| 3.12 | Hostinger CDN caches **static assets only**. Dynamic content (PHP pages, form posts, API responses) is never cached on the CDN and always goes to the origin. There is no purge API, only a dashboard button. HTML caching is the server-side LiteSpeed cache (Cache Manager, which can purge everything or a single URL). | VERIFIED: https://docs.hostinger.com/websites/cdn , https://docs.hostinger.com/websites/cache . **CONTRADICTED 2026-10-25 by P0 probe P2 on dev.fairfields.shop:** the CDN cached HTML that the origin marked public (copies up to 12 s old), and an origin tag purge did not clear them; see `../probes/P0-Hosting-Probe-Results-2026-10-25.md` |
| 3.13 | The WordPress Interactivity API can be used from a classic theme by calling `wp_interactivity_process_directives( $html )` (since WP 6.5). A Trac ticket reports module-preload failures in classic themes unless the script module is enqueued correctly. Note that it does **not** bypass page cache: its initial state is baked into the cached HTML. It is only a UI layer on top of a JSON fetch. | VERIFIED (function): https://developer.wordpress.org/reference/functions/wp_interactivity_process_directives/ ; classic-theme issue REPORTED: https://lists.wordpress.org/pipermail/wp-trac/2024-June/522589.html |
| 3.14 | Option: server-side render from a local transient or object cache, with a short page TTL. Hostinger's object cache is LiteSpeed Memcached (LSMCD), turned on via hPanel and the LSCache plugin. | VERIFIED: https://www.hostinger.com/support/6099689-how-to-manage-object-cache-for-wordpress-websites-at-hostinger/ |

---

## 4. Supabase as the serving layer

| # | Finding | Label |
|---|---|---|
| 4.1 | Edge Function limits: 2 s CPU, 256 MB memory, 150 s request idle timeout (504 after that), 150 s wall clock on Free and 400 s on paid plans. Nested calls are capped at 30 per trace per 60 s. | VERIFIED: https://supabase.com/docs/guides/functions/limits |
| 4.2 | Edge Functions run in the region closest to the caller unless pinned with the `x-region` header or the `forceFunctionRegion` query parameter. EU regions are eu-central-1, eu-central-2, eu-west-1, eu-west-2 and eu-west-3. Supabase advises pinning to the database's region for database-heavy functions. | VERIFIED: https://supabase.com/docs/guides/functions/regional-invocation |
| 4.3 | pg_net sends HTTP asynchronously from Postgres. Requests start only **after the transaction commits**. It is designed for about 200 requests per second; the default timeout is 2000 ms; responses are kept for 6 h. It uses unlogged tables, so queued requests are lost on a crash. No retries are documented. | VERIFIED: https://supabase.com/docs/guides/database/extensions/pg_net |
| 4.4 | Database Webhooks are triggers on INSERT, UPDATE or DELETE built on pg_net. They fire after the row change and send a JSON payload `{type, table, schema, record, old_record}`. The feature is still beta. A secret typed into the Dashboard ends up in the trigger definition, so keep it in Vault and call it from a `security definer` function. | VERIFIED: https://supabase.com/docs/guides/database/webhooks ; beta status VERIFIED via the Supabase docs feature table (supabase.com/docs/guides/getting-started/features) |
| 4.5 | Realtime (Postgres Changes, Broadcast) needs a persistent WebSocket client. Hostinger Web and Cloud plans allow only outgoing WebSockets, and there are no long-running daemons on the host (fixed context), so server-side Realtime in WordPress is not workable. It works only in the browser, where it would expose the publishable key and need row-level security (RLS). | VERIFIED: https://www.hostinger.com/support/1583736-what-ports-are-open-at-hostinger |
| 4.6 | Data API (PostgREST) rate limits per plan: no primary source found. Third-party pages claim about 500 requests/s on Free and about 1000 on Pro. Treat as unconfirmed. | REPORTED: rapidevelopers.com tutorials (search extract) |
| 4.7 | Pooler client limits depend on compute size. An April 2024 changelog raised Supavisor client limits (Small 400, Medium 600, Large 800, XL 1000). This matters little if WordPress talks HTTPS to PostgREST, which pools for you. | REPORTED: https://supabase.com/changelog/22457-increased-supavisor-client-connection-limits-across-paid-plans (search extract) |
| 4.8 | PostgREST lets a function set response headers, including Cache-Control, through `set_config('response.headers', ...)`. Whether Supabase's gateway passes those through to a shared cache is not documented. Putting Cloudflare in front of a supabase.co endpoint would need a Worker with the Cache API, or a Supabase custom domain, which adds a vendor and a purge path. | REPORTED (PostgREST docs returned HTTP 429 during the check); Supabase CDN docs cover Storage only: https://supabase.com/docs/guides/storage/cdn/fundamentals |
| 4.9 | Latency: no primary numbers. PHP under LiteSpeed's PHP handler (LSAPI) opens a fresh TLS connection on each request (no reuse across requests), so each Supabase call made during a render costs roughly a TCP+TLS setup plus the query, likely 40-150 ms within the EU. This is why Supabase should stay off the hot path. | REPORTED (inference); probe P3 |

---

## 5. SEO when the products on a page are chosen dynamically

| # | Finding | Label |
|---|---|---|
| 5.1 | Google's crawler does not click buttons or fire JavaScript that needs a user action. It discovers URLs from `<a href>`. Use `<a href>` pagination and sitemaps. Slots that only appear after JavaScript runs on a user action will not be found. | VERIFIED: https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading |
| 5.2 | Google renders JavaScript after a render queue that can take longer than a few seconds. It still recommends server-side rendering or pre-rendering. | VERIFIED: https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics |
| 5.3 | Structured data must match visible content: do not mark up content that is not visible to readers. If JSON-LD lists slot products, the same products must be in the visible HTML of that response. A cached page plus a JavaScript-swapped slot can drift from the cached schema, so emit `ItemList` schema only from the server-rendered default. | VERIFIED: https://developers.google.com/search/docs/appearance/structured-data/sd-policies |
| 5.4 | Merchant listing rich results require a price above zero and a page where the shopper can actually buy. Enquiry-only, price-less pages are **not eligible**; use product snippet markup instead (it accepts `Offer` or `AggregateOffer`, with no price requirement stated). | VERIFIED: https://developers.google.com/search/docs/appearance/structured-data/merchant-listing |
| 5.5 | Product URLs that come and go. A temporarily unavailable product should keep its page and be marked out of stock; do not use the Removals tool. For a permanently removed product, deleting the page (404/410) is fine. Redirect only to a genuine replacement, not to a category or the homepage. An empty category page can return 404 (when removed from browse and search) or carry `noindex`. | REPORTED from Google primaries via search extract: https://developers.google.com/search/docs/crawling-indexing/pause-online-business , https://developers.google.com/search/help/office-hours/2024/august , https://developers.google.com/search/help/office-hours/2022/november ; category-404 guidance VERIFIED: https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites |
| 5.6 | Same product on several of our own domains. A cross-domain duplicate is supported (the duplicate can sit on a different domain from its canonical). `rel=canonical` is a strong signal but a hint; Google may pick another canonical, and you cannot see traffic for a canonical in a property you do not own. | REPORTED: https://support.google.com/webmasters/answer/10347851 ; "strong signal" VERIFIED: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls |
| 5.7 | Country sites. hreflang alternates may be on different domains. Localised versions count as duplicates only if the main content is left untranslated. Same-language regional variants (for example UK and IE in English) should carry hreflang. For the DE/FR/ES/IT/UK sites, translated content plus hreflang beats cross-domain canonicals. | VERIFIED: https://developers.google.com/search/docs/specialty/international/localized-versions |
| 5.8 | Listing pages whose product set rotates: there is no Google rule against it. Practical guidance is to keep a stable, crawlable core (category intro and a server-rendered default set), rotate within that set, and keep product URLs permanent (stable slug per GTIN per site). A rotated-out product goes to a "parked" state: the page stays live, it is labelled as not currently offered here, alternatives are linked, and it is removed from listings and the sitemap, rather than being deleted or 301-redirected. | REPORTED (inference from 5.1-5.5) |
| 5.9 | Merchant Center: Content API for Shopping was sunset on 2026-08-18, with progressive errors from 2026-09-01. Use the Merchant API (`productInputs.insert` / `productInputs.patch`). Updates typically show within a few minutes. Products must be refreshed at least every 30 days. Do not mix patch and supplemental sources for the same data. | VERIFIED: https://developers.google.com/merchant/api/latest-updates , https://developers.google.com/merchant/api/guides/products/frequent-updates ; 30-day rule REPORTED via search extract of https://developers.google.com/shopping-content/guides/best-practices |
| 5.10 | Merchant Center free listings require a price. Price-less enquiry-only products cannot be fed. Merchant feeds apply only to sites or products that show prices. | REPORTED: https://support.google.com/merchants/answer/7052112 (search extract) |

---

## 6. Hybrid / headless: keep Woo for cart, checkout and orders, take the catalogue from outside

| # | Finding | Label |
|---|---|---|
| 6.1 | The Store API `cart/add-item` route needs a product or variation ID plus a Nonce or Cart-Token, so external IDs need a mapping step (see 2.4). | VERIFIED: https://developer.woocommerce.com/docs/apis/store-api/resources-endpoints/cart/ |
| 6.2 | "Placeholder product" pattern: one generic Woo product, with each cart line carrying `cart_item_data` (GTIN, name, price), price set in `woocommerce_before_calculate_totals`, and meta copied to the order line. It is widely used, but tutorials report price-persistence and AJAX pitfalls, and all lines share one product ID, which hurts analytics, stock and refunds. | REPORTED: https://rudrastyh.com/woocommerce/change-product-prices-in-cart.html , https://www.businessbloomer.com/woocommerce-set-override-product-price-programmatically/ |
| 6.3 | The CoCart plugin's `cocart/v2/cart/add-item` accepts `price` and `item_data` overrides (per the plugin author in forum replies). It still needs a real product ID. | REPORTED: wordpress.org support threads (search extract) |
| 6.4 | For enquiry-only sites none of this is needed. An enquiry form can carry the GTIN and slot context and post straight to the Connector or Supabase, through a WordPress REST proxy so the service key stays server-side. Woo's cart becomes relevant only where a site sells, and there the JIT post (§2) gives a real product ID. | REPORTED (design inference) |

---

## 7. Hostinger Cloud limits that matter here

| # | Finding | Label |
|---|---|---|
| 7.1 | Cloud Startup / Professional / Enterprise / Enterprise Plus: PHP workers 100 / 200 / 300 / 300; PHP max execution time 480 s; max input time 480 s; PHP memory limit 3072 / 6144 / 12288 / 15360 MB; MySQL max connections 500 (global); MySQL max connections per user 100 / 125 / 150 / 175; up to 100 websites; CPU 4 / 5 / 6 / 8 cores; RAM 4 / 6 / 12 / 15 GB; inodes 2M / 3M / 4M / 5M. Hostinger says limits are fixed per plan and can change without notice. | VERIFIED (the page was extracted by a small model; values were consistent across two passes): https://www.hostinger.com/support/6976044-hosting-plans-parameters-and-limits |
| 7.2 | Outbound connections: all outgoing ports are open except 0 and 25. WebSockets are outgoing only on Web and Cloud. HTTPS calls from WordPress to Supabase or Railway are therefore fine. | VERIFIED: https://www.hostinger.com/support/1583736-what-ports-are-open-at-hostinger |
| 7.3 | Cron: hPanel cron jobs (PHP or custom command, run in UTC). Hostinger docs list `* * * * *` (every minute) as a common schedule. The job-count article (about 7 years old) says Premium and above are unlimited. | VERIFIED (UTC, PHP or custom): https://www.hostinger.com/support/1583465-how-to-set-up-a-cron-job-at-hostinger/ ; every-minute VERIFIED: https://docs.hostinger.com/websites/cron-jobs ; count REPORTED: https://www.hostinger.com/support/1583765-how-many-cron-jobs-can-you-set-up-in-hostinger/ |
| 7.4 | Object cache is LiteSpeed Memcached (LSMCD), on Web Business and above (Cloud included). No Redis is documented. One user report describes LSMCD connection-test failures on a Hostinger server. | VERIFIED (LSMCD, Business and above): https://www.hostinger.com/support/6099689-how-to-manage-object-cache-for-wordpress-websites-at-hostinger/ ; failure report REPORTED: https://wordpress.org/support/?p=18928675 |
| 7.5 | Remote MySQL: hPanel > Databases > Remote MySQL lets you whitelist an IPv4 or IPv6 address, or "any host". The Railway runner could write straight into each WordPress database, but Railway egress IPs need its static-IP feature, and this couples the schemas. HTTPS push is better. | VERIFIED (Hostinger feature): https://www.hostinger.com/tutorials/how-to-grant-remote-access-mysql/ ; Railway static IP REPORTED |
| 7.6 | `pdo_pgsql` / `pgsql` PHP extensions: there is a per-version extensions list in hPanel; these two are not confirmed. Not needed if WordPress uses HTTPS (PostgREST or an Edge Function). | UNKNOWN: https://www.hostinger.com/support/4667515-how-to-manage-php-extensions-and-options-in-hostinger/ |
| 7.7 | Whether ESI is turned on for LiteSpeed on Hostinger Cloud. | UNKNOWN, probe P1 |

---

## 8. Ranked mechanism options

Cost is build effort for about 10 sites. Risk is production risk on the target stack.

| Rank | Mechanism | Freshness | Cost | Complexity | Risk | Where it plugs into the chain |
|---|---|---|---|---|---|---|
| **1** | **Push manifest + local render + LiteSpeed tag purge.** Connector POSTs a signed, versioned slot manifest (`{site, slot_id, version, items:[gtin, rank, badges, cta, payload_hash]}`) to a WordPress REST endpoint (HMAC or JWT, replay window, idempotent on version). WordPress writes it to a small custom table or an autoload-off option. The theme's slot renderer (front-page, archive, taxonomy and search templates) reads it locally. Pages carry `X-LiteSpeed-Tag: slot_<id>`; a new manifest version fires `litespeed_purge('slot_<id>')`; Serve Stale is on. A WordPress cron job every 1-5 min pulls `manifest_version` as a **reconciliation backstop**, because the pg_net/webhook queue is lossy. | seconds to about 1 min after the Connector decides | Medium (1 mu-plugin plus a renderer partial plus Connector push) | Low: no per-request external dependency, and if Supabase is down the site keeps serving | Connector (Railway Python or an Edge Function) -> WordPress REST -> theme partial |
| **2** | **JIT Woo product posts, allow-listed by manifest.** On manifest receipt, upsert the Woo product for each new GTIN (SKU = GTIN-14, `_global_unique_id`, the `ff_*` meta); posts that rotate out become parked (§5.8). This keeps `single-product.php`, Woo search, sitemaps, schema and any future cart working. Content refresh is pushed per GTIN, with purge tag `gtin_<gtin>`. | same as #1 | Medium | Low to medium (orphans, duplicate GTINs are handled by the SKU lock) | WordPress mu-plugin (same as #1); the Woo post is a projection, not the source of truth |
| **3** | **LiteSpeed-cached REST slot endpoint + client fetch**, for slots that must vary per request or per visitor segment (for example a "trending now" strip or a rotation seed). `/wp-json/exsel/v1/slot/{id}?seg=` is cached by LiteSpeed (Cache REST API, TTL 60-300 s, tag `slot_<id>`). The HTML still server-renders a default set, so crawlers and JSON-LD stay consistent. | 60-300 s, or immediate on purge | Low | Low | WordPress REST + small JavaScript in the theme (optionally the Interactivity API) |
| **4** | **ESI public block per slot**, if probe P1 shows server ESI. `litespeed_esi_url('slot_x', ..., 'public')` plus `litespeed_esi_load-slot_x` reading the local manifest; per-block TTL (for example 120 s) while the page TTL stays long. Gives server-side, per-request freshness with no JavaScript and is SEO-safe. Keep to 1-3 blocks per page (each uncached block is a subrequest). | per block TTL | Low (if ESI is available) | Medium (debugging ESI, nonce interplay) | Medium (depends on the hosting company; off on OpenLiteSpeed) | WordPress + LiteSpeed server |
| 5 | **Server-side render from Supabase on cache miss** (RPC call via `wp_remote_post` with a 1-2 s timeout, result kept in a transient or LSMCD for N minutes, page TTL short). | N minutes | Low | Low | Medium: cold misses add latency, and an outage blanks slots unless a fallback exists | WordPress -> PostgREST RPC directly |
| 6 | Placeholder-product cart (§6.2), only if a priced site must sell externally selected products before #2 exists. | n/a | Low | Medium | Medium to high (analytics, refunds, Store API quirks) | Woo cart hooks |
| 7 | Replace the Woo product data store with an external API store (§1). | per request | High | High | **High** | WooCommerce core (not recommended) |

**Recommended build: #1 + #2, then #3 or #4 for the few truly per-request slots.** Freshness is set by Connector cadence, not cron: the Connector can re-rank every few minutes, or on events such as a stock or price change in Supabase, and each push changes only the slots that moved. That avoids the rejected "copy all products every 15 min" design. Woo holds only the allocated working set (a projection), and Supabase stays the single source of truth for both selection and content.

Freshness path (example): a supplier stock change in Supabase triggers the Connector's ranking function (Railway job or Edge Function), which bumps that slot's manifest version. That push reaches WordPress in about 1 s, purges the `slot_<id>` tag, and the next visitor gets the re-rendered page (Serve Stale covers the gap).

---

## 9. Avoid list (looks attractive, fails here)

1. **Replacing the product data store with a Supabase-backed one.** WP_Query is used by admin lists, the Store API and blocks; about 16 direct-SQL methods; `read()` throws when no post exists; the official custom-tables effort never shipped.
2. **Supabase Realtime subscriptions in WordPress.** There is no daemon, and Hostinger allows only outbound WebSockets.
3. **Calling Supabase on every page render** without a local cache. It adds a TLS handshake plus query per call, ties uptime to an external service, and burns PHP workers under bot load.
4. **Relying only on pg_net / Database Webhooks for invalidation.** Its queue is unlogged (lost on crash), retries are not documented and Webhooks are still beta. Always pair it with a version-reconciling pull.
5. **Listing slots rendered only by JavaScript.** Google does not trigger user-action JavaScript, and the JSON-LD would drift from what users see. Always server-render a default set.
6. **Merchant listing schema or Merchant Center feeds on price-less enquiry-only pages.** These need a price above zero and a page where the shopper can buy.
7. **The Content API for Shopping.** Sunset on 2026-08-18; use the Merchant API.
8. **301-redirecting or 410-ing products every time they rotate out.** Redirect only to a genuine replacement. Park the page instead, because it may be allocated again.
9. **Cross-domain canonicals as the main fix for the same product on 10 domains.** They are a hint, and you lose visibility of that page's traffic on the other domain. Use translated content plus hreflang across the country sites, and unique per-site copy where language is the same.
10. **Counting on the Hostinger CDN for HTML or API caching** (the P0 probe found it does hold short-lived HTML
    copies that survive an origin purge; send `Cache-Control: no-cache, private` to keep it out). It caches static files only and has no purge API. The LiteSpeed server cache is the layer to use.
11. **ESI widgets, or ESI with Cloudflare APO.** Both are documented as broken.
12. **Materialising posts from arbitrary GTINs in URLs.** Bots will mass-create posts. Allow-list by manifest only.
13. **The placeholder-product cart as a permanent design.** It hides products from analytics and reporting and causes refund and stock issues.
14. **Direct remote-MySQL writes from Railway into each WordPress database.** It couples schemas, needs static egress IPs, and goes around WordPress hooks, so caches never purge.

---

## 10. Open unknowns and probes (run read-only on ONE staging site, founder-approved)

- **P1 ESI availability.** Option one: on a staging site, have a mu-plugin that runs only on a web request echo `$_SERVER['X-LSCACHE']` and look for an `esi` token. Option two, which settles it: serve a test page with the header `X-LiteSpeed-Cache-Control: public,max-age=60,esi=on` and a body containing `<esi:include src="/esi-probe.php"/>`. If the include is replaced in the output, ESI works; if the raw tag shows, it does not. The fallback is option #3.
- **P2 LSCache REST caching + tag purge.** Enable "Cache REST API", hit `/wp-json/exsel/v1/slot/test` twice and check `X-LiteSpeed-Cache: hit`. Then fire `litespeed_purge('slot_test')` from the webhook route and check the next request is a `miss` (or stale with Serve Stale on).
- **P3 Supabase latency from Hostinger.** Over SSH, run `curl -w "%{time_connect} %{time_appconnect} %{time_starttransfer}\n"` 50 times each against a PostgREST RPC and an Edge Function pinned to the database region. Record p50 and p95. This decides whether option #5 is ever acceptable.
- **P4 LSMCD health.** Check the LSCWP object-cache connection test on Cloud (there is a user report of failures).
- **P5** Hostinger Cloud PHP extension list (`pgsql`), the current cron job-count limit, and any WAF rules against inbound POSTs from Supabase or Railway IPs (the webhook endpoint must not be blocked).
- **P6** Supabase Data API rate limits for the current plan (no primary source found).
- **P7** The theme2exsel template audit: which templates read `WC_Product` globals versus raw meta. This decides how much of #2 is mandatory versus optional.

---

## 11. Sources (all checked 2026-10-25)

WooCommerce: developer.woocommerce.com/docs/how-to-manage-woocommerce-data-stores/ ; github.com/woocommerce/woocommerce (class-wc-product-data-store-cpt.php, class-wc-product-factory.php, class-wc-cart-session.php, StoreApi/Utilities/ProductQuery.php) ; developer.woocommerce.com/docs/apis/store-api/resources-endpoints/cart/ ; developer.woocommerce.com/2018/07/17/woocommerce-custom-product-tables-beta/ ; github.com/woocommerce/woocommerce-product-tables-feature-plugin ; github.com/coderkevin/woocommerce-product-inventory-datastore ; developer.woocommerce.com/2022/10/25/woocommerce-blocks-8-8-0-release-notes/
LiteSpeed: docs.litespeedtech.com/lscache/lscwp/cache/ ; /lscache/lscwp/api/ ; /lscache/devguide/advanced/ ; /lscache/devguide/controls/ ; /lscache/lscwp/cli/ ; raw.githubusercontent.com/litespeedtech/lscache_wp/master/src/router.cls.php
WordPress: developer.wordpress.org/reference/functions/wp_interactivity_process_directives/ ; core.trac.wordpress.org #61387 (via wp-trac list)
Supabase: supabase.com/docs/guides/functions/limits ; /functions/regional-invocation ; /database/extensions/pg_net ; /database/webhooks ; /getting-started/features ; /storage/cdn/fundamentals
Google: developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading ; /designing-a-url-structure-for-ecommerce-sites ; /crawling-indexing/javascript/javascript-seo-basics ; /appearance/structured-data/sd-policies ; /appearance/structured-data/merchant-listing ; /crawling-indexing/consolidate-duplicate-urls ; /specialty/international/localized-versions ; support.google.com/webmasters/answer/10347851 ; developers.google.com/merchant/api/latest-updates ; /merchant/api/guides/products/frequent-updates
Hostinger: hostinger.com/support/6976044-hosting-plans-parameters-and-limits ; /support/1583736-what-ports-are-open-at-hostinger ; /support/6099689-how-to-manage-object-cache-for-wordpress-websites-at-hostinger/ ; /support/1583465-how-to-set-up-a-cron-job-at-hostinger/ ; /support/1583765-how-many-cron-jobs-can-you-set-up-in-hostinger/ ; docs.hostinger.com/websites/cdn ; docs.hostinger.com/websites/cache ; docs.hostinger.com/websites/cron-jobs ; hostinger.com/tutorials/how-to-grant-remote-access-mysql/ ; hostinger.com/tutorials/how-to-use-hostinger

Method note: the exa MCP returned 401 (invalid API key), so all fetches used WebSearch and WebFetch plus Supabase docs search. Some WebFetch extractions go through a small summariser model; table values in 7.1 were cross-checked in two passes. The PostgREST docs returned 429, so 4.8 stays REPORTED.
