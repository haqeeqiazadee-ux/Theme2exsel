> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# NL-LOC-POLYLANG-SPIKE-20260925: multilingual staging spike (strategy v2 §3.5)

**Card:** `.control-room/cards/NL-LOC-POLYLANG-SPIKE-20260925.md` · **Date:** 2026-09-25 · **Lane:** 2 (Opus)
**Evidence:** `research/localisation/evidence/polylang-spike-v1.json` (built from `staging/polylang-spike/results/**`)
**Status:** READY FOR CODEX QA. No git operations were run. The theme source was not touched.

## 1. Verdict

| Architecture | PASS | FAIL | BLOCKED_NEEDS_PRO |
|---|---|---|---|
| **Free Polylang 3.8.9** (Pro and Polylang for WooCommerce not purchased) | 5 (t04, t06, t08\*, t09, t10) | 0 | 5 (t01, t02, t03, t05, t07) |
| **Fallback** (repo-owned translation-group table, mu-plugin, no multilingual plugin) | **10 / 10** | 0 | n/a |

\* t08 passes on free Polylang only with a two-line theme change (§5.4). Without it, t08 is FAIL.

**Recommendation: the fallback is viable.** It passed all ten tests and every numeric budget on this host, at 3,000 products × 2 languages and at 12,000 × 2. Free Polylang cannot pass the five WooCommerce data tests. Each one fails on a capability that Polylang for WooCommerce sells, so the free plugin is not an option. Buying Pro is **not needed to unblock the plan**. Buy the Business Pack (€139/yr) only if the founder would rather rent this layer than own about 600 lines of PHP. In that case, re-run the same harness against Pro before lock-in, because none of the Pro claims in this report were tested (§7).

## 2. What ran

- **Stack:** `staging/polylang-spike/docker-compose.yml` has one compose project per architecture (`plspike-pl` on :8081, `plspike-fb` on :8082). Each project has `wordpress:latest` (WordPress 7.1.2, PHP 8.3.33, Apache with opcache), `mariadb:11` (11.8.9, 1 GB buffer pool) and a `wordpress:cli` sidecar. The theme is twentytwentyfive 1.5. WooCommerce is 11.1.2, installed with wp-cli. The nl_NL language packs for WordPress core and WooCommerce are installed. Coming-soon mode is off and the currency is EUR. WP-Cron is disabled.
- **Theme stand-in:** `mu-plugins/exsel-theme-standin.php` is the same in both stacks. It reproduces the two theme2exsel `inc/seo.php` outputs that t08 depends on: the archive/front-page canonical, and one `WebSite` JSON-LD node with `url = home_url('/')` and `inLanguage`. It contains no multilingual logic.
- **Free Polylang configuration:** languages en (default, hidden at `/`) and nl (`/nl/`), no browser redirect (strategy §3.1). `product`, `product_cat` and `product_tag` are translatable. `product_brand` is not translatable, so it is shared.
- **Fallback:** `mu-plugins/exsel-i18n-fallback.php` provides:
  - `wp_exsel_translation_group(sku, locale, post_id)`, with PK (sku, locale), UNIQUE (post_id) and KEY (locale, post_id)
  - the `/nl/` URL prefix as the only language authority
  - SKU uniqueness scoped per locale
  - price and stock sync across a group
  - hreflang and locale-switch links emitted from the table
  - REST `lang`/`translations` fields
  - CSV importer `Language`/`Translation group` columns
  - admin locale views
- **Catalogue:** `scripts/gen_catalogue.py` generates a deterministic synthetic catalogue with seed 20260925. It contains no supplier, Icecat or Amazon content. Per language there are 3,000 products (750 of them variable, with 3 colour variations each, so 2,250 variations), 40 brands and 60 categories. The scale pass uses 12,000 products per language (9,000 variations).
- **Bulk importer:** `php/load_catalogue.php` is the same upsert code for both architectures, driven through `wp eval-file` in 250-product chunks. Only the language-linking step differs: `pll_*` API calls on Polylang, or the table on the fallback.
- **Host:** Intel i7-8700 (6 cores, 12 threads), 32 GB RAM, Windows 11. Docker Desktop 29.8 runs on WSL2 with 12 vCPU and 15.5 GiB. The load generator runs on the same machine, so there is no network latency, and it shares the CPU with the server. **These timings come from a developer workstation, not the staging or production host.**

## 3. Results: 10 tests × 2 architectures

| # | Test (§3.5) | Free Polylang | Fallback |
|---|---|---|---|
| 1 | REST `POST /wc/v3/products/batch` with `lang` + `translations` per item | **BLOCKED_NEEDS_PRO**. All 10 nl batch items were rejected with "Invalid or duplicated SKU". In a diagnostic batch with unique SKUs, `lang: nl` and `translations` were ignored and the items landed as en, unlinked. `lang` is honoured only on a single `POST /wc/v3/products` (free REST module). The nl variable parent returned 400. | PASS. 10/10 en and 10/10 nl items created with the same SKU and linked. The variation batch is linked per language. |
| 2 | WooCommerce CSV importer run headless via `wp eval-file`, with `Language` + `Translation group` columns | **BLOCKED_NEEDS_PRO**. Pass 1: 70 of 140 rows skipped ("A product with this SKU already exists"). The 40 imported rows landed in en only, with no groups and no nl variations. Pass 2 (`update_existing`) **overwrote 40 en products with the Dutch rows**. | PASS. All 80 parent rows landed with the right language and name. 40 groups linked. Variations 30 en + 30 nl. Pass 2 updated 140 rows, created nothing and overwrote nothing. |
| 3 | SKU uniqueness across languages (shared per group) | **BLOCKED_NEEDS_PRO**. WooCommerce rejects the SKU on every translation: 0 of 3,000 nl posts carry the SKU, and 5,250 SKU rejections were logged at load. | PASS. 3,000/3,000 translations share the SKU. A duplicate inside one locale is still rejected. Re-saving an en product is OK. |
| 4 | Brand taxonomy shared, not duplicated | PASS. 40 terms, 3,000/3,000 groups share one term. | PASS (same figures). |
| 5 | Variable products and variations linked per language | **BLOCKED_NEEDS_PRO**. Variation counts match (750/750), but 0 of 2,250 variations are linked: `product_variation` is not translatable in free Polylang. | PASS. 2,250/2,250 linked under the right parent. |
| 6 | Update run is idempotent | PASS. 0 created, counts unchanged, 3,000 groups intact, +10% prices applied to 2,250 simple products, 0 orphans. The idempotency comes from the repo loader using the free `pll_*` API. | PASS (same). The en update rate fell to 736/min because saves sync to the nl posts. |
| 7 | Stock/price sync across the group | **BLOCKED_NEEDS_PRO**. 0/20 price changes, 0/20 en→nl stock changes and 0/20 nl→en stock changes propagated. Free Polylang's own "custom fields" sync was also switched on and tried: still 0/20, because it does not fire on WooCommerce CRUD saves or stock updates. | PASS. 20/20 for all three directions. `wc_product_meta_lookup` stays consistent (20/20). |
| 8 | Canonical + hreflang + one WebSite JSON-LD node per language (18 pages: 2 homes, 5 product pairs, 3 category pairs) | PASS **with a two-line theme change**. FAIL with the theme unchanged (`t08_..._theme_unadapted.json`). | PASS, 18/18 on every check, including locale-pure listings. |
| 9 | Rollback of one locale (nl), then restore | PASS. The en snapshot sha256 is identical before and after. 0 nl objects left, 0 orphans. en pages drop the nl hreflang and nl URLs return 404. Rollback took 161 s and the re-import 346 s; 3,000 groups restored. | PASS. Same checks. Rollback 139 s, re-import 345 s. |
| 10 | Performance budgets | PASS (3k × 2), {{PL12K_STATUS}} (12k × 2) | PASS (3k × 2), PASS (12k × 2) |

## 4. Budgets: measured vs required

Each figure is the p95 time to first byte over 50 sequential requests per surface (25 en + 25 nl, distinct URLs). "Uncached" means no page cache is active. "Cached" means Cache Enabler is on, the pages are warmed, and 50/50 requests were verified cache hits. The admin figure is the authenticated `edit.php?post_type=product` list, filtered per locale; every response was verified to contain `wp-list-table`.

| Budget (§3.5) | Required | Polylang free 3k×2 | Fallback 3k×2 | Polylang free 12k×2 | Fallback 12k×2 |
|---|---|---|---|---|---|
| Category listing, uncached | ≤ 800 ms | 307 | 318 | {{PL12K_CAT}} | 547 |
| Category listing, cached | ≤ 200 ms | 23 | 21 | {{PL12K_CATC}} | 28 |
| Product page, uncached | ≤ 600 ms | 370 | 217 | {{PL12K_PROD}} | 276 |
| Search | ≤ 1,000 ms | 350 | 315 | {{PL12K_SEARCH}} | 374 |
| Admin product list | ≤ 2,000 ms | 353 | 270 | {{PL12K_ADMIN}} | 291 |
| Import throughput (bulk importer, per language) | ≥ 300/min | en 574 · nl 503 | en 606 · nl 613 | {{PL12K_IMPORT}} | en 625 · nl 616 |
| DB growth vs single language (3 languages, extrapolated linearly from 2) | ≤ 3.0× | 2.82× (2 languages measured: 1.91×) | 2.84× (1.92×) | {{PL12K_DB}} | 2.69× (1.85×) |

The REST import path is not the bulk path, so its rates are recorded separately. Fallback: en 586/min, nl 567/min (100 products each). Free Polylang: en 623/min, **nl 0/min** (every item rejected on SKU).

**Scale caveat:** §3.5 asks for 12k products × **3** languages. The spike ran 3k × 2 (all ten tests) and 12k × 2 (test 10 only). The third language, and therefore the 3-language database figure, is a linear extrapolation, not a measurement.

## 5. Pro features the free plugin lacks, and the import paths

### 5.1 Exact features (Polylang 3.8.9 `readme.txt`, "Polylang for WooCommerce" section, shipped inside the free plugin)
- t01 needs "Ability to use the WooCommerce REST API (**available with Polylang Pro**)". That means REST needs **both** Polylang for WooCommerce and Polylang Pro.
- t02 needs "Compatibility with the native WooCommerce CSV import & export tool". That is Polylang for WooCommerce.
- t03, t05 and t07 need "Products metadata synchronization". That is Polylang for WooCommerce. Its product page lists synced "prices, SKUs, taxes, stock, variations, categories, tags, brands, attributes…" and says "Stock levels are automatically synchronized across all language versions".

### 5.2 Price pages (fetched 2026-09-25)
- https://polylang.pro/pricing/: Polylang Pro "from 99€ / year", Polylang for WooCommerce "from 99€ / year", **Polylang Business Pack (Pro + WooCommerce) "from 139€ / year" ex VAT**.
- https://polylang.pro/downloads/polylang-for-woocommerce/: Polylang for WooCommerce costs €99 for 1 site, €198 for 3, €297 for 5 and €495 for 25.

For t01 and t02, the Business Pack (€139/yr, 1 site) is the minimum purchase.

### 5.3 The two import paths the strategy relies on
- **CSV importer, headless.** `WC_Product_CSV_Importer` can be driven from `wp eval-file` with an explicit column mapping (`php/csv_import.php`). With free Polylang, the `Language` and `Translation group` columns are read into the row but nothing uses them. The importer then matches rows by SKU, so the nl rows are skipped, or with `update_existing` **they overwrite the en products**. That makes this a data-loss hazard, not just a missing feature. The column support is Polylang for WooCommerce. The core importer also has **no brand field** (the `Brands` column is unmapped in both architectures).
- **REST batch with `lang`.** Free Polylang's REST module applies `lang` only to a single `POST /wc/v3/products`. `/batch` sub-requests ignore `lang` and `translations`, and every same-SKU translation is rejected. Pro + Polylang for WooCommerce is needed.

### 5.4 t08 on free Polylang: what the theme must change
The failures do not come from Pro; Pro would fail the same way.
- Polylang filters `home_url()` only for a whitelist of callers. Theme code that calls `home_url('/')` (theme2exsel `inc/seo.php`, reproduced by the stand-in) therefore emits the **en** home as the nl home canonical and as the `WebSite` URL on every nl page. The fix is `pll_home_url()`.
- Polylang emits **no `x-default`** when the default language is hidden from the URL, which is what strategy §3.1 requires. The fix is the `pll_rel_hreflang_attributes` filter.

With both changes (option `exsel_standin_pll_adapt`), t08 passes 18/18.

## 6. Findings worth keeping

1. **Free Polylang is not a partial option for WooCommerce.** The CSV path silently overwrites en with nl, the REST batch path drops translations, and orders on one language would drift stock (t07: 0/20). A "free now, Pro later" phase would create data that has to be repaired.
2. **The fallback's cost is ownership, not performance.** The two architectures are within noise of each other on every budget. The group-table join (`posts_where` semi-join on `(locale, post_id)`) did not show up as a cost at 12k × 2.
3. **Gaps the ten tests do not cover, which the fallback would still need before production:**
   - term counts include both locales
   - category slugs are shared (nl category URLs keep English slugs)
   - no sitemap per locale
   - WooCommerce emails, cart, checkout and the locale an order is placed in are untested
   - menus and theme strings (covered separately by `theme-strings/`)
   - upsell and cross-sell IDs are not remapped per locale
   - product search relevance is untested in Dutch
   - the admin has a locale view but no side-by-side translation UI

   Polylang for WooCommerce covers several of these (emails, pages, shop slugs). That is the real argument for Pro, and it is a scope and ownership argument, not a test result.
4. **Harness lessons (two runs invalidated and kept for audit):**
   - Setting the `polylang` option with `update_option()` did not persist in Polylang 3.8: it read back `post_types=[]`. The options must go through `PLL()->options->set()` and `save()`.
   - On Windows, `http://localhost` timings included about 2 s of IPv6→IPv4 resolver fallback. Even cached pages read 2.0 s. The harness now connects to 127.0.0.1 with the Host header.

   Both invalid result sets are in `staging/polylang-spike/results/_invalid_*`.

## 7. What was not done
- **Polylang Pro and Polylang for WooCommerce were not tested** (not purchased). Every BLOCKED_NEEDS_PRO means the free plugin lacks the feature. It does **not** mean Pro passes.
- WPML (the second plugin candidate) was not tested.
- The third language was not run; the 3-language database figure is extrapolated. The 12k pass ran test 10 only.
- The timings come from a developer workstation (Docker Desktop, WSL2) with the load generator on the same machine. The staging host has not been measured.
- theme2exsel itself was not installed: twentytwentyfive plus the stand-in was used. No external hreflang or structured-data validator (Search Console, Rich Results Test) was run.
- The fallback mu-plugin is spike-quality code. It has had no independent QA yet.

## 8. How to re-run
```bash
cd staging/polylang-spike/scripts
python gen_catalogue.py --products 3000                                 # fixtures (deterministic)
python run_spike.py --arch polylang_free --products 3000 --fresh        # stack reset + load + t1..t10
python run_spike.py --arch fallback      --products 3000 --fresh
python run_spike.py --arch fallback --products 3000 --only t8,t10      # re-run selected tests on a loaded stack
python gen_catalogue.py --products 12000
SPIKE_RESULTS_SUFFIX=_12k python run_spike.py --arch fallback --products 12000 --fresh --only t10
SPIKE_RESULTS_SUFFIX=_12k python run_spike.py --arch polylang_free --products 12000 --fresh --only t10
python build_evidence.py                                                # -> research/localisation/evidence/polylang-spike-v1.json
```
Stop the stack that is not being measured before running t10 (`docker compose -p plspike-pl|plspike-fb --env-file ../.state/<pl|fb>.env -f ../docker-compose.yml stop`). To test Pro after purchase, install the two zips into `plspike-pl` (`wp plugin install <zip> --activate`) and re-run `--arch polylang_free`. The status logic reports BLOCKED_NEEDS_PRO only while a Pro-gated criterion still fails. Tear down with `docker compose -p <project> ... down -v`.
