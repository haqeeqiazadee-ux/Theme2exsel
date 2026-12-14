> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Packet A: WordPress multilingual architecture for envision-connect (NL first, then all EU languages)

- Lane: R&D T2 sweep (Opus). Date: 2026-09-25.
- Labels: **[V]** = verified this session (URL and 2026-09-25 check date). **[R]** = reported (a secondary source, general knowledge, or my own inference; not read on a primary page this session). **[T]** = read from the theme zip `dist/theme2exsel-1.0.4.zip` (path is relative to `theme2exsel/`).
- Scope inputs: the controller's facts about envision-connect.com (WP 6.8, WC 10.7, Elementor + Electro, 11,750 products, 174 categories, 192 brands, templated descriptions, B2B, ships from NL).

---

## 0. Executive answer

| Q | Recommendation |
|---|---|
| 1 Architecture | **Polylang Pro + Polylang for WooCommerce (the Business Pack) on the single existing site.** Fallback: **WPML Multilingual CMS + WooCommerce Multilingual + WPML Export and Import.** Escape hatch at 6 or more languages, or if the business wants a separate domain per market: one monolingual WooCommerce install per language, fed from the product source of truth. Rejected: TranslatePress and Weglot. |
| 2 URL | **envision-connect.com/nl/** (a subfolder), with English left unchanged at the root. hreflang `nl` + `en`, and `x-default` pointing to English. Register **envision-connect.nl** now (SIDN RDAP shows it is *free*) and 301 it to `/nl/`. |
| 3 Theme | Ship `languages/nl_NL.po/.mo/.l10n.php` inside theme2exsel. Install the WP core and WooCommerce `nl_NL` (or `nl_NL_formal`) language packs. Put a `wpml-config.xml` in the theme so Polylang can translate the Customizer `theme_mods`. Fix 4 locale gaps in the theme: English keyword lists in the assistant, English word lists in the DMCC gate, hardcoded ISO dates, and price separators. Separate business blocker: the theme's **VAT-inclusive price lock** conflicts with envision's ex-VAT B2B pricing. |
| 4 Pipeline | Decompose descriptions into template + variables. Build a glossary once, with native review. Render Dutch deterministically in Python. Send only the residual free text to the LLM, then QA gates. Import through the WooCommerce CSV importer with Polylang's `Language` + `Translation group` (= SKU) columns, or through `wp eval-file` using `pll_set_post_language` / `pll_save_post_translations`. |
| 5 Sequencing | **Two migrations.** First, re-platform to theme2exsel in English only, with Polylang installed but English-only and URLs preserved. Stabilise for 2–4 weeks. Then launch NL. Do not translate anything that lives in Elementor. |
| 6 Extensibility | A locale registry row per language, plus the language's packs, glossary, template set, legal-page set, gate lexicons and QA thresholds. Everything else is code that runs unchanged. |

---

## 1. Multilingual architecture comparison (12k products × N languages)

### 1.1 Facts per option

| Option | Storage model | Scale at 11,750 × N | WooCommerce coverage | URLs / hreflang | Offline bulk-import path | 2026 price |
|---|---|---|---|---|---|---|
| **Polylang Pro + Polylang for WooCommerce** | A separate post per language. Language and translation links are stored as the WP taxonomies `language` / `post_translations` in the core term tables, with no custom tables [R: epicwpsolutions.com deep dive, polylang.pro dev docs index]. | Each language adds 11,750 product posts plus postmeta. At N=8 that is about 94k product posts. Catalogue queries get one extra taxonomy join. This is ordinary WooCommerce scale on decent hosting with an object cache [R]. | Syncs SKU, price, tax, weight, dimensions, shipping class, stock (variations included), custom attributes and variations. Translates categories, tags, global attributes, up-sells and cross-sells. Global attributes and their terms **must be translated before** products use them [V: polylang.pro/documentation/support/guides/managing-products/, 2026-09-25]. | Subfolder, subdomain, or a different domain per language. The default language can stay prefix-free (`/` and `/fr/`). hreflang is emitted automatically. `x-default` appears only on the auto-redirected home page, and a filter extends it [V: polylang.pro search results for url-modifications + hreflang article, 2026-09-25]. | (a) The **WooCommerce native CSV importer**: one row per product per language, with `Language` and `Translation group` columns, where the group can be the SKU [V: polylang.pro/documentation/support/guides/product-csv-importer-and-exporter/, 2026-09-25]. (b) The **REST API**: `lang` and `translations[xx]=id` on posts and terms, Pro only [V: polylang.pro/documentation/support/developers/rest-api/, 2026-09-25]. The same parameters on `/wc/v3/products?lang=fr&translations[en]=174` [R: search snippet citing the polylang.pro REST doc; the page I read showed only `/wp/v2`]. (c) **PHP API**: `pll_set_post_language($post_id,$lang)`, `pll_save_post_translations($arr)`, `pll_set_term_language`, `pll_save_term_translations` [V: polylang.pro/documentation/support/developers/function-reference/, 2026-09-25]. (d) **XLIFF 2.0** bulk export/import of posts, with product custom fields included [V: polylang.pro search result for the XLIFF guide, 2026-09-25]. (e) **Strings** (including options) export/import as PO or XLIFF per language, Pro only [V: polylang.pro/documentation/support/guides/import-and-export-strings-translations/, 2026-09-25]. WP-CLI in Pro 3.8+ covers only `wp pll language` and `wp pll setting`, with **no translation-linking commands** [V: polylang.pro/documentation/support/developers/polylang-cli/, 2026-09-25]. | Polylang for WooCommerce: 99€/yr for 1 site, 198€ for 3, 297€ for 5, 495€ for 25. Business Pack (Pro + WooCommerce) "from 139€/yr" (listed as down from 198€). Renewals at 50% off. All prices ex VAT [V: polylang.pro/pricing/ and /pricing/polylang-for-woocommerce/, 2026-09-25]. |
| **WPML CMS + WooCommerce Multilingual** | A separate post per language, linked through WPML's own tables (`icl_translations` and others) [R]. | Works at this size but has a well-documented reputation for heavy SQL and a slow admin on large WooCommerce catalogues. Their forums show tuning: disable "display as translated", disable "Adjust IDs", clean the String Translation tables, disable cart fragments [R: wpml.org forum threads surfaced by search, 2026-09-25]. | The broadest coverage, including multicurrency and brands (WC 9.2+ built-in brands). Forum reports show brand-translation quirks [R: wpml.org forum search results]. Attribute *names* cannot be translated over REST; attribute *terms* can [V: wpml.org/documentation/related-projects/woocommerce-multilingual/using-wordpress-rest-api-woocommerce-multilingual/, 2026-09-25]. | Subfolder, subdomain or domain. hreflang built in [R]. | (a) **WPML Export and Import** with WP All Import Pro or the native WooCommerce CSV importer. Columns: `_wpml_import_translation_group` (= SKU), `_wpml_import_language_code`, `_wpml_import_source_language_code`, and `_wpml_import_wc_local_attribute_labels` (JSON). Order: taxonomies first, then products per language, then **WPML > Export and Import > Run WPML Import** [V: wpml.org/documentation/related-projects/wpml-export-and-import/ and …/preparing-import-files-for-wpml-export-and-import/, 2026-09-25]. (b) **REST**: `lang` + `translation_of` on `/wc/v3/products` and `/products/categories` [V: WCML REST doc above]. (c) XLIFF through Translation Management > Translation Tasks [R: wpml.org search summary]. | Multilingual CMS €99/yr (3 production + 9 dev sites, WooCommerce Multilingual, String Translation, 22,500 AI words). Agency €199/yr (unlimited sites). Blog €39/yr (no WooCommerce). Renewal price not shown [V: app.wpml.org/purchase, 2026-09-25]. |
| **TranslatePress** | **A string table.** Visible HTML is parsed per request and matched against `wp_trp_original_strings`, `wp_trp_dictionary_<pair>` and `wp_trp_gettext_<lang>` [R: translatepress.com docs surfaced by search]. | Poor. Every templated sentence on 11,750 products becomes a distinct dictionary row per language. Each page render parses the full HTML. Content edits orphan strings [R]. | Translates whatever is rendered, so WooCommerce works as it renders. There is no product-level translation object [R]. | Subfolder; a domain per language only on Business (€199) [V: translatepress.com/pricing/, 2026-09-25]. SEO Pack adds hreflang and slug translation [V: same page]. | **No supported content import path.** The documented migration is a raw SQL table copy [V: translatepress.com/docs/migrate-translations-across-sites/, 2026-09-25]. | Personal €99/yr (1 site), Business €199/yr (3), Developer €349/yr (unlimited) [V: translatepress.com/pricing/, 2026-09-25]. |
| **Weglot** | **A SaaS proxy.** Translations live on Weglot's servers, and the WP plugin is only a connector. Cancelling means the site falls back to the source language [R: wpml.org and weglot comparisons surfaced by search]. | Billed on word count. Source is about 11,750 × (10 name + 30 short + ~45 average long) ≈ **1.0M words** [my computation]. The limit is "total unique words translated across all your languages", so N languages means roughly N × 1M [V: weglot.com/pricing, 2026-09-25]. | Translates the rendered HTML. | Subdirectory or subdomain on all plans; top-level domains on Extended [V: same]. | CSV/XLIFF export/import only on **Advanced ($329/mo, 1M words, 10 languages)** and above [V: same]. | Advanced $329/mo; Extended $769/mo (5M words, 20 languages). A single language already sits at the Advanced ceiling [V: weglot.com/pricing, 2026-09-25]. |
| **WP Multisite (one site per language, e.g. MultilingualPress)** | A full WooCommerce install per sub-site. Posts are linked across sites. | Each site stays monolingual-sized, which scales well. | Each site runs its own WooCommerce. Stock and prices are **not** centralised, and there is no cross-site multicurrency [R: search summary of the woocommerce.com MultilingualPress doc]. | Any domain or subdomain per site. hreflang comes from the plugin. | Each site can take monolingual imports through the native CSV importer or REST. | MultilingualPress "from €128/yr per domain" [R: unverified, search snippet]. |
| **Separate WP install per language, fed from a product source of truth** | Monolingual WooCommerce per locale. Product data is rendered per locale from the source of truth (the founder's existing Supabase/sqlite pattern). | The best per-site performance, with no multilingual plugin overhead. | 100% native WooCommerce. No plugin compatibility risk. | Any structure. hreflang must be **self-built**: an mu-plugin reading a shared SKU→URL map. Reciprocal links are mandatory or Google ignores them [V: developers.google.com/search/docs/specialty/international/localized-versions, 2026-09-25]. | The native CSV importer or REST (`POST /wc/v3/products/batch`) per site, with no language columns. | Hosting × N. N × plugin licences. N × updates, backups and security surfaces. Orders and customers split per site. |

### 1.2 Recommendation

**Primary: Polylang Pro + Polylang for WooCommerce (Business Pack, from 139€/yr for 1 site [V]).**

1. Storage is a real post per language. Dutch URLs, slugs, titles and meta are first-class and indexable, and the storage piggybacks on core taxonomy tables, so the schema overhead is the smallest of the post-based options [R].
2. The offline LLM pipeline maps directly onto **the native WooCommerce CSV importer** (the file our pipeline emits anyway) using two extra columns [V]. `pll_*` PHP functions give an idempotent `wp eval-file` path when finer control is needed [V].
3. Theme `theme_mods` can be translated by dropping a `wpml-config.xml` with an `admin-texts` section into the theme root. Polylang reads it [V: polylang.pro/documentation/support/developers/the-wpml-config-xml-file/, 2026-09-25]. Those strings then export and import as PO/XLIFF per language [V].
4. Cheapest licence, EU vendor, and the least lock-in: removing the plugin leaves ordinary posts.
5. The weaknesses are known and bounded. No WP-CLI linking commands exist, so use PHP or REST. The `/wc/v3` language parameter is not confirmed on the primary page, so it must be verified on staging. The WooCommerce `product_brand` taxonomy is not explicitly covered in the docs I read, so it must be verified on staging.

**Fallback: WPML CMS (€99/yr, 3 production sites) + WPML Export and Import [V].** It has the most mature importer contract: SKU as translation group, attribute-label JSON, a documented order. Use it if Polylang fails the staging acceptance tests in §7. The cost is performance tuning at 12k × N.

**Escape hatch (not the fallback): monolingual install per language fed from the source of truth.** Consider it only if (a) the business goes ccTLD-per-market (`.de`, `.fr`, …), or (b) N ≥ 6 languages makes one database unwieldy. It aligns with the founder's per-marketplace isolation rule. It costs N operational surfaces plus a self-built hreflang map.

---

## 2. URL/domain strategy for NL

The Google facts:
- ccTLD gives "clear geotargeting" but is "expensive" and needs more infrastructure. Subdirectory is "easy to set up" and low maintenance. Parameters are not recommended. Do not auto-adapt by IP ("generally not reliable"). Use hreflang plus visible language links [V: developers.google.com/search/docs/specialty/international/managing-multi-regional-sites, 2026-09-25].
- The Search Console country-targeting setting was removed on 2022-09-22. Remaining geo signals are the ccTLD, hreflang and content [R: support.google.com/webmasters/answer/12474899 via search].
- hreflang must be reciprocal. Use `x-default` for the fallback. Codes are ISO 639-1 language with an optional ISO 3166-1 region, and a region alone is invalid [V: …/localized-versions, 2026-09-25].

**Recommendation: `envision-connect.com/nl/`.**
- **SEO:** one domain keeps all existing link equity. A ccTLD would start from zero authority. A subfolder inherits the .com history immediately.
- **Scaling:** DE, FR, ES, IT and PL each become `/de/`, `/fr/`, and so on, with no new domains, certificates or Search Console properties. A ccTLD-per-country setup also over-geotargets languages spoken across borders: `.nl` misses Flemish Belgium and `.de` misses AT/CH.
- **hreflang:** use language-only `hreflang="nl"` (covers NL + BE) and `hreflang="en"`, with `x-default` = English. Add `nl-BE` only if a Belgian variant is ever produced.
- **Trust:** Dutch buyers do favour `.nl` [R]. Mitigations: (a) register **envision-connect.nl**, which SIDN RDAP returned as `status: free` on 2026-09-25 [V: rdap.sidn.nl/domain/envision-connect.nl], and 301 it to `/nl/` for print, email and direct traffic; (b) show the NL business address, KvK number, BTW-id and Dutch phone and support on `/nl/`.
- **Reversibility:** Polylang supports a domain per language. A later move to `envision-connect.nl` is a settings change plus a 301 map, not a re-architecture [V: polylang.pro URL modifications search result].
- **Cost:** the subfolder costs close to nothing. A ccTLD adds only a domain and certificate, but it splits authority and reporting.
- **Rejected:** `nl.envision-connect.com`. It gives no trust gain over the subfolder, carries weaker authority inheritance [R], and adds DNS and certificate work.

---

## 3. Theme layer

### 3.1 Gettext (the 424-string .pot)

- **Pot facts:** 423 msgids plus the header, 5 plural forms, no `msgctxt` [T: languages/theme2exsel.pot]. The text domain is loaded at `inc/setup.php:23` from `THEME2EXSEL_DIR . '/languages'`.
- **File naming:** inside a theme folder the file must be named by locale only (`languages/nl_NL.mo`). WP checks `wp-content/languages/themes/theme2exsel-nl_NL.mo` first [R: developer.wordpress.org load_theme_textdomain via search]. WP 6.5+ prefers `.l10n.php` files and falls back to `.mo` [V: make.wordpress.org/core/2024/02/27/i18n-improvements-6-5-performant-translations/ via search, 2026-09-25].
- **Pipeline:** an LLM drafts `nl_NL.po` from the .pot using the glossary, then a native reviewer checks it. Build with `wp i18n make-mo languages/` and `wp i18n make-php languages/` [R: WP-CLI i18n-command], and ship inside the theme zip. Loco Translate is fine for reviewers to *edit* the .po on staging, but the .po in git is the source of truth. Never let Loco write into the theme folder on production, because theme updates wipe it.
- **Core and WooCommerce Dutch** come from translate.wordpress.org language packs: `wp language core install nl_NL`, then `wp language plugin install woocommerce nl_NL` (or `nl_NL_formal`) [R: wp-cli].
- **Register (je vs u):** the default `nl_NL` is **informal "je"**. `nl_NL_formal` ("Nederlands (Formeel)") uses **"u"** and has existed since 2016 [V: nl.wordpress.org/2016/01/22/wordpress-nu-formeel-in-het-nederlands/, 2026-09-25]. `nl_BE` is a separate locale.
  - WooCommerce stable is 100% translated for both Dutch and Dutch (Formal), 91% for Dutch (Belgium), and 100% for de, de-formal, fr, es, it and pl [V: translate.wordpress.org/projects/wp-plugins/woocommerce/, 2026-09-25].
  - **Trap:** plugins or themes without a *formal* file fall back to **English**, not informal Dutch [V: same nl.wordpress.org post].
  - **Recommendation:** use formal "u" for a B2B procurement audience (this is a founder decision). Ship the theme's `nl_NL_formal.po`. Add an mu-plugin fallback that loads the `nl_NL` .mo for any domain missing `nl_NL_formal` (hook `load_textdomain_mofile` / `load_translation_file`). German has the same structure (`de_DE` / `de_DE_formal`) [V: WooCommerce list above], so build the fallback once, generically.
- **String overrides:** to change a WooCommerce string, override it in `wp-content/languages/plugins/woocommerce-nl_NL_formal.po` via Loco "custom" location, or use a `gettext` filter keyed by locale. Keep overrides in the repo so language-pack updates cannot clobber them [R].

### 3.2 Locale-aware items beyond gettext in theme2exsel

| Item | Theme evidence | Status for NL | Action |
|---|---|---|---|
| `<html lang>` | `header.php:10` `language_attributes()` [T] | Follows the locale automatically. | None. |
| Counts and numbers | `number_format_i18n` at `inc/home.php:77,186`, `inc/catalogue-data.php:574`, `inc/template-tags.php:357` [T] | Correct automatically: nl_NL uses `.` thousands and `,` decimals [R]. | None. |
| Prices | `wc_format_decimal` for JSON-LD at `inc/seo.php:310` (machine format, correct). Display uses WooCommerce options for thousand separator, decimal separator and currency position, which are **single global settings** [R]. | EN and NL share one EUR format unless filtered. Dutch convention is `€ 1.234,56` [R]. | Add a filter keyed on `determine_locale()` through the locale registry (`wc_get_price_thousand_separator`, `wc_get_price_decimal_separator`, `woocommerce_price_format`) [R]. Alternatively make the three options translatable via `admin-texts`. The filter is preferred because it is deterministic and in the repo. |
| Dates | `wp_date('Y-m-d')` hardcoded at `inc/template-tags.php:538` and `woocommerce/content-single-product.php:250` [T] | ISO format. Acceptable, but not native. | Use `wp_date( get_option('date_format') )`. The nl pack default is `j F Y` [R]. |
| JSON-LD `inLanguage` | `get_bloginfo('language')` at `inc/seo.php:225,377,405` [T] | Polylang switches the locale per request, so this should output `nl-NL` [R]. | Staging assertion. WebSite `@id` uses `home_url('/')` (`seo.php:375,404`), which Polylang filters per language. Confirm one WebSite node per language graph. |
| Canonical | Theme prints its own canonical on archives and home (`inc/seo.php:30-60`). It defers to Yoast, RankMath, AIOSEO or SEOPress when present (`seo.php:21-22`) [T] | Must be self-canonical per language, never NL → EN. | Staging assertion on `/nl/` home, category, search and product pages. |
| hreflang | No hreflang in the theme [T grep]. | Polylang emits it [V]. | Add an `x-default` → EN filter on all pages [V: Polylang notes a filter exists]. |
| robots.txt / sitemap | `inc/seo.php:167-193` appends `Sitemap: home_url('/wp-sitemap.xml')` [T] | robots.txt is served at the root only. | Ensure the per-language sitemaps are reachable [R: Polylang supports core sitemaps]. |
| **Customizer strings** | 72 i18n calls in `inc/customizer.php`. Values are stored as `theme_mods` (`theme2exsel_opt()` → `get_theme_mod`, `inc/customizer.php:126-129`). They drive the home page (`inc/home.php:176-208`: `t2x_answer_heading/text/kicker`) and hero tiles (`inc/catalogue-data.php:565-581`: `t2x_hero_{i}_title/sub/link`) [T] | These are **content, not gettext**. They live in the option `theme_mods_theme2exsel`. | Ship `wpml-config.xml` in the theme root with `<admin-texts><key name="theme_mods_theme2exsel"><key name="t2x_answer_heading"/>…<key name="t2x_hero_0_link"/>…</key></admin-texts>`. Polylang (Strings translations) and WPML (String Translation) both read it [V: Polylang doc; R: theme_mods support per felipeelia.com / kau-boys.com]. Hero `_link` values must be translated too, so NL tiles point to `/nl/` categories. |
| **On-page assistant** | Intent keyword arrays are **hardcoded English, not gettext** (`inc/assistant.php:62-68`: 'delivery', 'return', 'warranty', 'price'…). Labels are gettext [T] | Dutch queries ("levering", "retour", "garantie", "prijs") will not match. | Make the keyword lists translatable (a comma-separated `_x()` string with a translators note) or per-locale arrays from the locale registry. |
| **DMCC gate** | A UK-law content gate. Word lists are English (`inc/dmcc-gate.php:278-290`: refused 'discount', 'deal', 'review', 'stars'…, negations 'no/not/never'). Money regexes know `€`/EUR (`:52-55,249`) [T] | **Fails open for Dutch.** "korting", "aanbieding", "beoordelingen", "sterren", "gratis" all pass. | Flag only: NL consumer-law text constraints differ (EU UCPD/Omnibus as implemented in Dutch law, ACM guidance). A B2B-only storefront may fall largely outside consumer law. Needs a **legal ruling** before choosing to (a) localise the gate lexicon per locale or (b) disable the gate outside `en-GB` [R]. |
| **Price display lock (business blocker)** | Prices render only when WooCommerce shows **tax-inclusive** prices (`inc/customizer.php:148-161`, `inc/dmcc.php:187`). Otherwise the theme stays price-on-enquiry or fails closed [T] | Envision's proposition is "ex-VAT B2B pricing". On theme2exsel it would show **no prices** in any language. | A founder decision is needed before the re-platform: add an explicit B2B ex-VAT display mode to the theme, or accept price-on-enquiry. Language-independent. |

---

## 4. Content pipeline (concrete)

The principle: **translate structure once, render many.** Only the residual free text goes to the LLM.

**Step 0: Extract (Lane 0, read-only).**
- `GET /wp-json/wc/v3/products?per_page=100&page=N&_fields=id,sku,name,slug,short_description,description,categories,brands,attributes,type` over about 118 pages. Add `/wc/v3/products/categories?per_page=100` and `/wc/v3/products/attributes` plus `/attributes/<id>/terms`.
- Or use `wp wc product list --user=<admin> --per_page=100 --page=N --format=json`.
- Store in sqlite/Supabase as the source of truth, keyed on SKU.

**Step (a): Template decomposition.**
1. Tokenise each `short_description` and `description`. Substitute known values back to slots: `{brand}` from the brand term, `{model}` from the name minus brand, `{category}` from the primary `product_cat`, `{specs}` from attributes.
2. Cluster the resulting skeletons by exact match. Expect a handful of templates.
3. Output `templates.csv` (template_id, skeleton, coverage count) and `product_vars.csv` (sku, template_id, slot values, residual_text).
4. Anything that does not re-render byte-identically in English is marked `residual`. This is the gate that keeps the decomposition honest.

**Step (b): Translate once, with native review.** Output a glossary (CSV/TBX) per locale:
- **174 category names.** Dutch needs *singular + plural + article (de/het)* per category noun, because templates say "is een {category_singular}" and adjectives inflect with de/het. German will need gender and case, and French gender. Build the columns now, even if nl uses only some of them.
- **192 brands.** Mark as do-not-translate. Recommendation: set `product_brand` as **not translatable** in Polylang, so one shared term serves all languages. Verify behaviour on staging [R].
- **Attribute names and values.** Translate names ("Screen size" → "Schermgrootte"). Values are mostly units: apply the locale number format (`15.6"` → `15,6"`) but keep `GB`, `TB` and `W`.
- **Fixed phrases** from the templates ("supplied in bulk to EU businesses…", "ex-VAT", "fast delivery from the Netherlands" → natively rewritten, not literal).
- **Product names.** Keep brand + model + spec tokens. Translate only generic nouns. Dutch IT buyers search English model strings, so do not translate model names.

**Step (c): Render.** A deterministic Python renderer fills the Dutch templates from the glossary and slots. It handles de/het and singular/plural forms, locale number formatting, and a length check. It produces `name_nl`, `short_description_nl`, `description_nl` and `slug_nl` (via `sanitize_title` rules).

**Step (d): LLM for the residual only.** Includes long descriptions that fail template matching.
- Batched JSON-in/JSON-out, with the glossary injected and locked terms enforced.
- HTML tags, numbers and model tokens protected as placeholders, and verified restored.
- QA gates: placeholder parity, length ratio 0.8–1.4, forbidden-term list (per-locale DMCC-like lexicon), language-ID check, an LLM back-translation similarity score, and a stratified native sample (~200 items, plus 100% of the top-traffic SKUs).

**Step (e): Import (recommended plugin = Polylang).**
- **Terms first.**
  - Create Dutch `product_cat` terms and link them: `wp eval-file import_terms_nl.php`, which calls `wp_insert_term()` → `pll_set_term_language($t,'nl')` → `pll_save_term_translations(['en'=>$en,'nl'=>$nl])` [V: function signatures].
  - Translate global attributes and terms before any product import [V: managing-products].
- **Products, option A (primary: native CSV importer).**
  - One CSV per language, WooCommerce schema columns (`ID` blank, `SKU`, `Name`, `Short description`, `Description`, `Categories` using NL term names, `Attribute 1 name/value(s)`, …) plus **`Language`=nl** and **`Translation group`=SKU**. Map both in the importer [V: product-csv-importer-and-exporter].
  - WooCommerce has **no native import command in WP-CLI** [V: github.com/woocommerce/woocommerce/issues/21624 via search], so the UI importer is the supported path.
  - For headless runs, drive `WC_Product_CSV_Importer` from `wp eval-file` in chunks of about 500 rows. Verify on staging that Polylang's importer hooks fire outside the admin UI [R].
- **Products, option B (primary for automation: REST).**
  - `POST /wp-json/wc/v3/products?lang=nl&translations[en]=<en_id>` with the Dutch fields [R: search snippet citing polylang.pro, Pro only].
  - Or create then link via `pll_set_post_language` / `pll_save_post_translations` in `wp eval-file`.
  - Throughput: `POST /wc/v3/products/batch`, up to 100 items per call [R], about 118 calls for NL. Verify the `lang` parameter applies to every batch item.
- **Strings:** theme_mods and `wpml-config.xml` strings go in through Languages > Translations import (PO/XLIFF per language, Pro) [V].
- **Idempotency:** every run keys on SKU plus language. Re-runs update and never duplicate. Keep a receipt (row counts, hashes) per run.

**WPML equivalent (fallback):** the same CSV with `_wpml_import_translation_group`=SKU, `_wpml_import_language_code`=nl, `_wpml_import_source_language_code`=en and `_wpml_import_wc_local_attribute_labels`. Import taxonomies first, then **Run WPML Import** [V]. Or REST with `lang` + `translation_of` [V].

---

## 5. Re-platform sequencing

**Recommend two migrations, with Polylang installed in the first.**

**Phase 1: English re-platform (Electro/Elementor → theme2exsel).**
- Install Polylang with **English as the only language** and "hide default language in URL". The data model becomes multilingual-ready, and plugin/theme conflicts surface while only one language is at risk.
- Preserve every product, category and brand URL. Build the 301 map for any page-level URL changes.
- Rebuild the home page in the Customizer: the 8.5k-word Elementor home does **not** carry over, because theme2exsel builds it from settings (`inc/home.php`) [T]. Decide what of the 8.5k words becomes customizer text versus real pages.
- Audit Electro/Elementor-specific product meta and shortcodes (spec tabs, `[electro_*]`, `_elementor_data` on products). Anything the new theme does not render is silently lost [R].
- Resolve the **ex-VAT price display** blocker (§3.2) *before* go-live.
- Gate: Search Console coverage and indexed pages, 404 rate, enquiry and conversion rate, and Core Web Vitals, stable for 2–4 weeks.

**Phase 2: NL launch.** Add the `nl` language (register decided), run the §4 pipeline on staging, then acceptance tests (§7), then import to production, then submit sitemaps. Keep a feature flag: `/nl/` returns `noindex` until the native review sample passes.

**Why not one migration:** a combined cutover multiplies failure modes (theme regressions × translation errors × URL changes). It also makes any SEO dip impossible to attribute, and it doubles the rollback surface. **Why not NL on Electro first:** all Elementor translation work would be thrown away at the theme swap.

**Risks:**
1. SEO dip from the theme swap (layout, internal links, markup changes).
2. Lost Elementor or Electro content.
3. The price-display mismatch.
4. The DMCC gate and legal texts are UK-specific.
5. Polylang + WooCommerce + theme2exsel is an untested combination (canonical and JSON-LD per language).
6. Scaled templated pages: Google's spam policy names "translating" among automated transformations that provide little value [V: developers.google.com/search/docs/essentials/spam-policies via search, 2026-09-25]. 11,750 thin templated pages × N languages is exactly that shape. Mitigate with real spec tables and structured attributes, and consider `noindex` for SKUs whose only text is boilerplate.

---

## 6. Extensibility: language N+1 as config

1. **Locale registry** (one YAML/JSON row per language, in git): WP locale (`de_DE_formal`), hreflang code (`de`), URL slug (`/de/`), register (formal/informal), number and price format, date format, the language packs to install, and legal page IDs. Theme filters (price format, assistant keywords, gate lexicon) read this registry, with no per-language code.
2. **Language packs:** a script runs `wp language core|plugin install <locale>` for every plugin in the stack, plus a coverage report for plugins missing the formal variant. The formal→informal fallback mu-plugin already exists.
3. **Theme .po:** `languages/<locale>.po` generated from the .pot (LLM draft + native review), then `make-mo` / `make-php`.
4. **Glossary per locale** with a schema that already carries gender, article, singular/plural and case columns (DE/PL need them). Brands stay do-not-translate globally.
5. **Template set per locale:** templates carry grammatical slots, not concatenated strings. The renderer must prove it round-trips English before any locale is rendered.
6. **Residual LLM job** with the same prompt contract and QA thresholds per locale (the thresholds live in the registry).
7. **Import:** the same CSV/REST job, parameterised by `lang`.
8. **Customizer and option strings:** the same `wpml-config.xml` keys, imported via PO per locale.
9. **Legal pages per locale** are content with an owner: terms (Algemene voorwaarden), privacy, cookies, returns and warranty, plus the DE **Impressum** [R]. Each needs local legal review and is never machine-only.
10. **Gate lexicons per locale** (the DMCC-equivalent refused words and assistant keywords), plus a legal ruling per market.
11. **hreflang** is automatic in Polylang. For the escape-hatch model, a shared SKU→URL map.
12. **Acceptance test suite** (§7), parameterised by locale.

---

## 7. Staging acceptance tests (before choosing Polylang definitively)

1. `POST /wc/v3/products?lang=nl&translations[en]=ID` creates a linked product, and `/wc/v3/products/batch?lang=nl` applies the language to all items.
2. The CSV importer with `Language` + `Translation group` works through a `wp eval-file` headless run, not only the admin UI.
3. `product_brand` set to untranslatable shows on both languages, and brand archives resolve under `/nl/`.
4. SKU, stock and price sync across EN and NL, and neither side raises a SKU-uniqueness error.
5. The theme2exsel canonical, `inLanguage`, WebSite node and hreflang are correct on NL home, category, product and search pages.
6. Customizer `theme_mods` translate through `wpml-config.xml` and render on `/nl/`.
7. Catalogue page TTFB at EN + NL within 10% of EN-only with the object cache on.

---

## 8. AVOID list

- **Weglot** at this size: about 1M source words sits at the Advanced ceiling ($329/mo) for *one* language, the word limit covers all languages, and translations disappear on cancel [V/R].
- **TranslatePress** for 12k templated products: string-table explosion, per-request HTML parsing, and no content import path except a raw SQL copy [V/R].
- **Using an auto-translate-on-publish feature as the pipeline** (WPML ATE credits, Polylang DeepL, TranslatePress AI): it translates free text per product, repeats the template 11,750 times at cost, cannot enforce the glossary or de/het agreement, and bypasses the native review gate.
- **Translating rendered descriptions instead of the template**: it produces 11,750 slightly inconsistent variants of the same sentence.
- **Translating brand or model names or SKUs.**
- **Loco Translate writing into the theme folder on production**: wiped on the next theme zip deploy.
- **Choosing `nl_NL_formal` without a fallback**: plugins without formal files show English [V].
- **IP or browser-language auto-redirects**: Google advises against them [V]. Use a visible switcher and hreflang.
- **Assuming WP-CLI covers translation linking**: Polylang CLI does languages and settings only [V], and WooCommerce has no CSV import command [V]. Plan for PHP `eval-file` or REST.
- **Cloning EN products by duplicate-then-edit (Polylang "duplicate in bulk") for 11,750 items, then editing in place**: it doubles the writes and leaves stale English on any failure. Create NL posts from the rendered source of truth instead.
- **Importing products before categories and global attributes are translated**: causes sync issues [V: managing-products].
- **Launching `/nl/` indexable before the native sample passes**: scaled machine-translation exposure under Google's spam policy [V].
- **Carrying the UK DMCC gate unchanged into NL**: it fails open on Dutch vocabulary [T].

---

## 9. Sources (all checked 2026-09-25)

- https://polylang.pro/pricing/ and https://polylang.pro/pricing/polylang-for-woocommerce/
- https://polylang.pro/documentation/support/guides/product-csv-importer-and-exporter/
- https://polylang.pro/documentation/support/guides/managing-products/
- https://polylang.pro/documentation/support/developers/rest-api/
- https://polylang.pro/documentation/support/developers/polylang-cli/
- https://polylang.pro/documentation/support/developers/function-reference/
- https://polylang.pro/documentation/support/developers/the-wpml-config-xml-file/
- https://polylang.pro/documentation/support/guides/import-and-export-strings-translations/
- https://app.wpml.org/purchase
- https://wpml.org/documentation/related-projects/wpml-export-and-import/ and …/preparing-import-files-for-wpml-export-and-import/
- https://wpml.org/documentation/related-projects/woocommerce-multilingual/using-wordpress-rest-api-woocommerce-multilingual/
- https://translatepress.com/pricing/ and https://translatepress.com/docs/migrate-translations-across-sites/
- https://www.weglot.com/pricing
- https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites
- https://developers.google.com/search/docs/specialty/international/localized-versions
- https://developers.google.com/search/docs/essentials/spam-policies (via search)
- https://translate.wordpress.org/projects/wp-plugins/woocommerce/
- https://nl.wordpress.org/2016/01/22/wordpress-nu-formeel-in-het-nederlands/
- https://make.wordpress.org/core/2024/02/27/i18n-improvements-6-5-performant-translations/ (via search)
- https://github.com/woocommerce/woocommerce/issues/21624 (via search)
- https://rdap.sidn.nl/domain/envision-connect.nl (status: free)
- Theme: `dist/theme2exsel-1.0.4.zip`, cited as file:line.
