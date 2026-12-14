# Platform landscape, "one core, many storefronts" architecture, and WordPress/WooCommerce in the AI era (state as of 25 Oct 2026, forecasts to 2030)

Research notes for the report writer. Researched 25 Oct 2026, using WebSearch (until the shared session search budget ran out) and WebFetch on primary pages.
Labels: **VERIFIED** means I opened the primary page and read the figure there. **REPORTED** means the figure comes from a secondary or aggregator source, or from a search summary of a page I did not open.
Dates: "pub." is the publication date. "data as of" is the measurement date shown on the page. "accessed" is used for undated docs pages.
No client, site or internal names were used in any query.
Process note: one docs page (Medusa sales-channel docs) contained embedded text telling AI readers to submit feedback to an endpoint. I ignored it, and it does not affect the findings.

---

## 1. Platform market share and trend (WordPress, WooCommerce, Shopify, Adobe/Magento, BigCommerce, commercetools, Medusa; UK/EU)

### Takeaway
WordPress is still the dominant CMS (39.6% of all websites, 58.3% of CMS-identified sites). Its W3Techs share fell 3.4 points between 1 Jan and 25 Oct 2026, after five flat years at about 43%. WooCommerce still has the most live stores (about 4.16M), but its count has fallen about 13% from the 2024 peak and is down 10% year on year, while Shopify grew 15% to about 3.16M. In the UK, Shopify already leads WooCommerce on store count (1.26:1). In DE, IT, ES and NL, WooCommerce still leads. Magento is in structural decline (-18% YoY). Shopify's GMV growth (+32%) and B2B growth (+76%) are the strongest momentum signals in the market.

### Cited Findings
**CMS share of all websites (W3Techs)**
- WordPress: 39.6% of all websites and 58.3% of sites with a known CMS. Shopify: 5.3% / 7.9%. Wix: 4.2% / 6.2%. Squarespace: 2.4% / 3.6%. Joomla: 1.1% / 1.6%. Webflow: 0.8% / 1.2%. Drupal: 0.6% / 0.9%. "Adobe Systems": 0.6% / 0.9%. PrestaShop: 0.5% / 0.7%. BigCommerce: 0.1% / 0.1%. 32.1% of sites use no monitored CMS. VERIFIED. — [W3Techs, CMS usage overview](https://w3techs.com/technologies/overview/content_management), data as of 25 Oct 2026.
- WordPress share history (1 Jan of each year, % of all websites): 2019 32.7, 2020 35.4, 2021 39.5, 2022 43.2, 2023 43.1, 2024 43.1, 2025 43.6, 2026 43.0, then 39.6 on 25 Oct 2026. Shopify over the same points: 2021 3.2, 2022 4.4, 2023 3.8, 2024 4.1, 2025 4.7, 2026 5.0, then 5.3 on 25 Oct 2026. Wix: 2025 3.3, 2026 4.2. VERIFIED. — [W3Techs, CMS yearly history](https://w3techs.com/technologies/history_overview/content_management/all/y), data as of 25 Oct 2026.
- Within WordPress sites: WooCommerce runs on 19.7%, Elementor on 31.5%, WPBakery on 7.3%. WordPress version 7 is on 67.1% of WordPress sites, version 6 on 26.1%. VERIFIED. — [W3Techs, WordPress details](https://w3techs.com/technologies/details/cm-wordpress), data as of 25 Oct 2026.
- Third-party snapshot: WordPress at 40.2% of all sites and 58.7% of CMS sites on 1 Oct 2026, Shopify at 5.4%. This is consistent with the W3Techs decline. REPORTED. — [eSEOspace, "WordPress Market Share in 2026"](https://eseospace.com/blog/wordpress-market-share-2026/), 2026.

**Store counts (Store Leads, live ecommerce stores)**
- WooCommerce: 4,158,307 live stores (2026 Q4 to date, updated 16 Oct 2026). Peak was 4,776,386 in 2024 Q2. Recent quarters: 2025 Q3 4,503,868; 2025 Q4 4,467,654; 2026 Q1 4,076,168; 2026 Q2 4,224,869; 2026 Q3 4,050,284. The page states -10% YoY for Q3 2026. It also states +2.7% QoQ, which conflicts with its own table (that table implies -4.1%). VERIFIED. — [Store Leads, WooCommerce report](https://storeleads.app/reports/woocommerce), updated 16 Oct 2026.
- WooCommerce by country: US 516,807 (12.4%), UK 187,521 (4.5%), DE 128,274 (3.1%), IN 120,621, IT 113,192, FR 101,507, ES 100,545, NL 98,489, PL 86,139. VERIFIED. — [Store Leads, WooCommerce report](https://storeleads.app/reports/woocommerce), 16 Oct 2026.
- Shopify: 3,163,099 live stores, +1.7% QoQ and +15% YoY (Q3 2026). Shopify Plus: 81,318 domains. Q1 counts: 2023 2,092,927; 2024 2,376,721; 2025 2,527,881; 2026 2,804,211. 2026 Q3: 3,108,808. VERIFIED. — [Store Leads, Shopify report](https://storeleads.app/reports/shopify), updated 16 Oct 2026.
- Shopify by country: US 1,213,177 (38.4%), UK 236,574 (7.5%), CA 148,505, AU 140,156, IN 130,688, FR 112,045, DE 103,411, NL 67,941, ES 67,628, IT 59,943. VERIFIED. — [Store Leads, Shopify report](https://storeleads.app/reports/shopify), 16 Oct 2026.
- Magento: 100,562 live stores, -0.8% QoQ and -18% YoY. Q1 counts: 2023 156,224; 2024 145,476; 2025 131,523; 2026 111,495. By country: US 13,907, DE 7,046, UK 5,794, NL 4,957, ES 3,184, FR 2,670, IT 2,584. VERIFIED. — [Store Leads, Magento report](https://storeleads.app/reports/magento), updated 16 Oct 2026.
- Shopify Hydrogen (Shopify's headless framework): installed on 5,113 stores, +1.2% QoQ and +117.2% YoY. US 1,644, UK 272. VERIFIED. — [Store Leads, Shopify Hydrogen technology report](https://storeleads.app/reports/technology/Shopify%20Hydrogen), updated 16 Oct 2026.

**Shopify financials**
- Q2 2026, quarter ended 30 Jun 2026: GMV $115.567bn vs $87.837bn (+32%, +30% constant currency). Revenue $3.583bn (+34%). Subscription solutions $802m (+22%). Merchant solutions $2.781bn (+37%). MRR $221m (vs $185m). Operating income $488m. FCF $654m (18% margin). Q3 2026 outlook: revenue growth in the low thirties, gross profit growth in the mid-to-high twenties. VERIFIED. — [Shopify, Q2 2026 press release, SEC 8-K Ex. 99.1](https://www.sec.gov/Archives/edgar/data/0001594805/000159480526000046/exhibit991pressreleaseq220.htm), pub. 5 Aug 2026.
- Q2 2026 detail not in the press release. B2B GMV +76% YoY, slowing from +84% in Q4'25 and +80% in Q1'26. International GMV +37%. Europe +34% FX-neutral. North America +28%. Offline/POS +32%. Shopify Payments penetration 68% of GMV (+3 pts), with Europe up more than 350 bps. REPORTED. — [MBI Deep Dives, "Shopify 2Q'26"](https://www.mbi-deepdives.com/shop2q26/), pub. 8 Aug 2026.
- AI-driven traffic and orders to Shopify merchants tripled YoY. New-buyer orders from AI channels ran at 2x the rate of other channels. REPORTED from a secondary preview, not checked against the transcript. — [Hudson Labs, Shopify Q3 2026 earnings preview](https://www.hudson-labs.com/research/shopify-q3-2026-earnings-preview-shop-results-preview), 2026.
- Management said agentic transactions carry the same economics as online-store transactions, with no separate fees. REPORTED. — [Eastern Progress, Q2 call write-up](https://www.easternprogress.com/shopify-q2-earnings-call-spotlights-ai-commerce-and-growth/article_7b9e0495-102c-5521-bcae-1297105599a4.html), Aug 2026.
- Shopify's Q3 2026 results were not published as of 25 Oct 2026. Searches found only Q2 2026 results and Q3 previews.

**Other platforms**
- Commerce.com (formerly BigCommerce), Q2 2026: ARR $360.5m (+2% YoY), revenue $84.5m (roughly flat), GMV $8.8bn (+14%), net revenue retention 95.8%. REPORTED from a search summary of the press release. — [Commerce, "Second Quarter 2026 Financial Results" (Finviz copy)](https://finviz.com/news/378391/commerce-announces-second-quarter-2026-financial-results), pub. 6 Aug 2026.
- Commerce.com FY2025: 6,648 enterprise accounts (+13%), with enterprise at 80% of ARR (up from 75%). REPORTED. — [Digital Commerce 360](https://www.digitalcommerce360.com/2026/02/12/commerce-com-bigcommerce-revenue-q4-2025/), pub. 12 Feb 2026.
- Medusa (open-source headless): 36.9k GitHub stars and 5.5k forks. MIT-licensed core, with a commercially licensed RBAC Enterprise Edition. It now describes itself as "The world's most flexible commerce platform for agents and developers". VERIFIED. — [GitHub, medusajs/medusa](https://github.com/medusajs/medusa), accessed 25 Oct 2026.

### Inferences
- WooCommerce share of all websites is about 7.8% (19.7% of WordPress sites x 39.6% WordPress share, W3Techs, 25 Oct 2026). This is a derived figure.
- The WooCommerce-to-Shopify store-count ratio fell from 2.0x in 2024 Q2 (4.78M / 2.38M) to 1.31x in 2026 Q4 to date (4.16M / 3.16M), using Store Leads data.
- A naive trend extrapolation, not a forecast: at the stated rates (WooCommerce -10%/yr, Shopify +15%/yr), Shopify passes WooCommerce on live store count in roughly late 2027. The 2024 Q2 to 2026 Q3 CAGRs (WooCommerce -7.1%/yr, Shopify +12.6%/yr) put the crossover around early 2028. Either way, by 2030 Shopify would very likely be the largest platform by live store count. WordPress would still be the largest by sites overall.
- UK: Shopify 236,574 vs WooCommerce 187,521, so Shopify leads 1.26:1.
- EU: WooCommerce still leads in DE (128k vs 103k), IT (113k vs 60k), ES (101k vs 68k) and NL (98k vs 68k). Shopify leads in FR (112k vs 102k). For EU segment storefronts, WooCommerce is still the mainstream SMB platform. For UK-only consumer storefronts, it is now the minority platform.
- Magento lost about 36% of live stores between 2023 Q1 and 2026 Q4 to date (156k to 101k). The mid-market "monolith" alternative to WooCommerce is shrinking, not growing.
- The 3.4-point W3Techs drop for WordPress in 2026 is unusually sharp. It could be a real decline or a W3Techs methodology change. Treat the direction as a signal and the size as uncertain.
- Hydrogen covers about 0.16% of Shopify stores (5,113 / 3.16M), or at most about 6% of Plus domains. Headless remains a niche choice even on Shopify (see section 6).

### Gaps
- BuiltWith ecommerce-share pages returned only a bot-verification wall, so no BuiltWith figures are included.
- HTTP Archive figures appeared in search snippets: WordPress at 33.21% of origins (Apr 2026); WooCommerce at 6.64% vs Shopify at 4.76% of the whole web; among the top 1M sites, Shopify at 6.08% vs WooCommerce at 3.12%. I could not tie these to a specific URL, so they are excluded as uncited.
- Shopify does not disclose merchant counts quarterly. No official 2026 merchant count was found.
- No 2026 market data was found for Salesforce Commerce Cloud, commercetools or Mirakl (revenue or customer counts). The search budget ran out before these could be covered.
- No credible published 2030 forecast of WordPress or WooCommerce share was found. The extrapolation above is mine.

---

## 2. Multi-storefront from one catalogue: how each platform does "many storefronts, one catalogue/pricing engine"

### Takeaway
"One catalogue, many channel-scoped storefronts" is a native, first-class model in BigCommerce Multi-Storefront, commercetools Stores and Medusa sales channels. In each, products, category trees, price lists and stock locations are assigned per channel/store on one backend. Shopify's native model is one store with Markets/catalogs (geography, customer segment and B2B). Its separate-store option, Expansion Stores (Plus only, at most 10 stores), shares billing and users but not products. It also requires identical store name and branding, and catalogues must be synced by third-party tools or an ERP. WooCommerce has no native multi-storefront model. An external catalogue/PIM service feeding several WooCommerce sites (the client's plan) is the standard workaround. It is functionally the same pattern Shopify Plus merchants use with expansion stores plus ERP/PIM sync.

### Cited Findings
**Shopify**
- Expansion stores are "additional .myshopify.com stores that fall under the same organization and contract". Rules:
  - Shopify Plus is required.
  - "maximum of ten stores on their contract with no additional cost" (1 main + 9 expansion). Staging stores are excluded.
  - Each must be an extension of the main brand, "with identical store name and branding", carrying the same types of goods.
  - Billing currency must be USD or INR.
  - Products, collections and inventory are not synced and share no data by default. Apps are billed per store. Theme licences are per store and cannot be shared. There is no native sync; third-party apps or an ERP are needed.
  - VERIFIED. — [Shopify Help Center, Expansion stores](https://help.shopify.com/en/manual/organization-settings/expansion-stores), accessed 25 Oct 2026.
- Shopify Markets lets you "manage your international markets - all from a single store". Markets target a country/region or group of countries, and you can create customised experiences for customer segments. Shopify suggests businesses with globally dispersed teams may prefer multiple stores. VERIFIED. — [Shopify Help Center, International/Markets](https://help.shopify.com/en/manual/international), accessed 25 Oct 2026.
- B2B catalogs:
  - Basic, Grow and Advanced plans allow up to 3 active catalogs across all B2B markets. Plus allows unlimited catalogs and direct assignment to companies and company locations.
  - Product inclusion and prices are set per catalog. If a buyer has several catalogs, the lowest price wins.
  - Quantity rules and volume pricing are available.
  - VERIFIED. — [Shopify Help Center, B2B catalogs](https://help.shopify.com/en/manual/b2b/catalogs), accessed 25 Oct 2026.
- The Summer '25 Edition added selling from multiple business entities in one store, managed from one admin. VERIFIED. — [Shopify News, Summer '25 Edition](https://www.shopify.com/news/summer-25-edition-merchant), pub. 21 May 2025.
- Agency consensus is to start with Markets and move to multi-store only for regional team autonomy, materially different catalogues or local checkout control. Agencies cite duplicated app subscriptions, ERP connections and theme maintenance as multi-store overheads. REPORTED (agency opinion). — [Swanky, "Shopify Markets vs Expansion Stores"](https://swankyagency.com/shopify-markets-vs-expansion-stores/), [Optimising, "Markets or expansion store"](https://www.optimising.com.au/blog/shopify-markets-or-expansion-store), 2025–2026.

**BigCommerce (Commerce.com) Multi-Storefront**
- Merchants sell "from a single catalog in one BigCommerce store" across many channels.
  - Channel types: storefront, marketing, pos, marketplace, custom.
  - Each site is tied to exactly one channel. Default channel 1 and default site 1000 cannot be deleted.
  - VERIFIED. — [BigCommerce Dev Docs, Multi-storefront overview](https://docs.bigcommerce.com/docs/storefront/multi-storefront), accessed 25 Oct 2026.
- What can vary per channel:
  - Products must be assigned to a channel to sell there.
  - Category trees can be assigned per channel, one channel per tree.
  - Price lists can target a channel, a customer group or both; the most specific match wins, and catalogue pricing is the fallback.
  - Each storefront can run a different theme configuration (by `site_id` or `channel_id`).
  - Customers carry `origin_channel_id`, and email only has to be unique per channel. Orders carry `channel_id`. Widgets are per channel; scripts, pages and redirects are per site.
  - VERIFIED. — [BigCommerce Dev Docs, Multi-Storefront API guide](https://docs.bigcommerce.com/developer/docs/admin/multi-storefront/api-guide), accessed 25 Oct 2026.

**commercetools**
- Stores "let you model the context your customers shop in".
  - Store-scoped endpoints (`/{projectKey}/in-store/key={storeKey}/...`) cover Carts, Customers, Orders, Product Projections, Product Tailoring, Shipping Methods, Quotes, Shopping Lists and Discounts.
  - Each Store sets languages, countries, distribution channels and supply channels.
  - Assortment comes from Product Selections, up to 100 per Store.
  - Product Tailoring allows per-store product data (deleted with the Store).
  - VERIFIED. — [commercetools Docs, Stores](https://docs.commercetools.com/api/projects/stores), accessed 25 Oct 2026.

**Medusa**
- Sales channels set product availability per channel. Carts and orders are scoped to a channel, and channels link to stock locations for inventory. The docs list B2B stores, different products per channel and omnichannel as use cases. VERIFIED. — [Medusa Docs, Sales Channel module](https://docs.medusajs.com/resources/commerce-modules/sales-channel), accessed 25 Oct 2026.
- Publishable API keys "are associated with sales channels". The storefront sends the key in `x-publishable-api-key` on every `/store` request, and the backend uses it to infer the channel. This is the mechanism for running several storefronts on one backend. VERIFIED. — [Medusa Docs, Publishable API keys](https://docs.medusajs.com/resources/storefront-development/publishable-api-keys), accessed 25 Oct 2026.

**WooCommerce**
- The Store API is a set of public, unauthenticated REST endpoints (`wc/store/v1`, the only version) for products, collection data, categories, brands, cart, checkout and the current customer's order.
  - Writes need a nonce, and sessions are cookie-based.
  - It is "render-target agnostic", meaning it can feed any front end. The docs do not say "headless" explicitly.
  - The store cannot be told to scope its catalogue per channel; that is not part of the API.
  - VERIFIED. — [WooCommerce Developer Docs, Store API](https://developer.woocommerce.com/docs/apis/store-api/), accessed 25 Oct 2026.

### Inferences
- Shopify's Expansion Store rule ("identical store name and branding", "same types of goods") means differently branded segment storefronts do not fit Shopify's native multi-store model. Each would be a separate Shopify store with its own plan, apps and theme licence, plus a third-party catalogue sync. Moving the client's architecture to Shopify would not give "one catalogue" natively unless the segments collapse into Markets/catalogs inside one store and one brand.
- BigCommerce MSF, commercetools and Medusa are the clearest evidence that "shared catalogue + channel-scoped assortment, pricing and theme" is an established industry pattern. The client's Supabase catalogue plus merchandising connector reproduces that pattern outside WooCommerce. The WooCommerce sites act as heads (storefront + checkout) and the external service acts as the "channel assignment / price list" layer.
- The design primitives worth copying (from BigCommerce and commercetools) are explicit:
  - per-channel product assignment (an allow-list, not a filter);
  - per-channel category tree;
  - price-list precedence (most specific wins, catalogue fallback);
  - a channel ID stamped on every order;
  - a per-store product-data override ("tailoring").
- Shopify B2B's limits (3 catalogs below Plus, unlimited on Plus) show that per-segment pricing is a premium-tier feature on hosted SaaS.

### Gaps
- Adobe Commerce (Magento) website/store/store-view scoping: the Experience League page failed to load twice. Adobe's hierarchy and price scope are not cited here.
- Salesforce Commerce Cloud (sites and shared catalogues) and Mirakl (marketplace/catalogue) docs were not reached because the search budget ran out.
- The official WooCommerce/WordPress Multisite guidance and multi-store sync plugins were not reached for the same reason.
- No primary or independent study was found that quantifies cost or speed benefits of one-catalogue multi-storefront against separate stores. Only agency opinion exists (cited above).
- Shopify Plus pricing in 2026 was not verified.

---

## 3. Theme / design-system strategy: one certified core with variants vs separate themes

### Takeaway
The market leader has standardised on "one theme foundation, many presets". Shopify's Horizon is a single codebase of reusable theme blocks that ships as 10 presets, with AI-generated blocks. WordPress has the same building blocks: block themes, `theme.json`, style variations, child themes. WooCommerce only got its first official block theme (Purple, beta) in Sep 2026. There is one WordPress-specific trap for a "certified core + editions" model. When a user selects a style variation, WordPress copies it into the database. Later core releases then do not update editions that were applied that way. Edition differences should therefore live in files (a child theme or edition `theme.json`), not in user-applied variations. No quantified QA or certification cost study was found.

### Cited Findings
- **Horizon**: 10 presets, theme blocks (drag-and-drop layout without code), 30+ content blocks, and AI block generation (for example, describe a "seasonal discount banner" and the AI generates it). VERIFIED. — [Shopify News, Summer '25 Edition](https://www.shopify.com/news/summer-25-edition-merchant), pub. 21 May 2025.
- **Theme blocks** "are blocks that are defined at the theme level". They live in `/blocks` and can be reused across sections. They "can accept other theme and app blocks as children". Presets make a block available in the editor, and a block can have several presets. A section either defines local blocks or accepts theme blocks, not both. VERIFIED. — [Shopify.dev, Theme blocks](https://shopify.dev/docs/storefronts/themes/architecture/blocks/theme-blocks), accessed 25 Oct 2026.
- Horizon is a framework that powers several free Shopify themes, with nesting up to 8 levels (vs 2 for Dawn-era sections). REPORTED. — [Codrops](https://tympanus.net/codrops/2025/05/21/shopify-summer-25-edition-introduces-horizon-a-new-standard-for-creative-control/), pub. 21 May 2025; [GemPages](https://gempages.net/blogs/shopify/shopify-horizon-themes), 2025–26.
- A third-party code mirror counts 94 theme blocks in Horizon (version 3.4.0). This conflicts with Shopify's "30+", which probably counts merchant-facing blocks only. REPORTED. — [Mintlify mirror of Shopify/horizon](https://mintlify.com/Shopify/horizon/architecture/theme-blocks), 2026.
- Store Leads counted 42,736 active stores on base Horizon within two months of launch. REPORTED (secondary citing Store Leads). — [GemPages](https://gempages.net/blogs/shopify/shopify-horizon-themes), 2025.
- **WordPress style variations**:
  - Each variation is a `theme.json`-format file in `/styles`, and it can hold any setting or style `theme.json` can.
  - On selection, "the variation's data is copied to the site's database as a user customization". Later edits to a variation in a new theme release therefore do not reach users who already applied it.
  - A child theme's `theme.json` overrides the parent directly in files.
  - VERIFIED. — [WordPress Developer Handbook, Style variations](https://developer.wordpress.org/themes/global-settings-and-styles/style-variations/), last modified 14 Dec 2023.
- **WooCommerce Purple**:
  - WooCommerce's "first official block theme", currently in beta, with 10 colour palettes and 10 font pairings.
  - Templates for most block-enabled WooCommerce pages, plus an ecommerce pattern library.
  - Its responsive controls need WordPress 7.1+ and WooCommerce 11.1+.
  - The project was paused in 2025 and later revived. It will be listed in the WordPress Theme Directory and the WooCommerce Marketplace. No date is given for it becoming the default theme.
  - Storefront, the classic theme, "often needed extensions" for heroes, mini-carts and headers.
  - VERIFIED. — [WooCommerce Developer Blog, "Call for testing: Purple"](https://developer.woocommerce.com/2026/09/15/purple/), pub. 15 Sep 2026.
- Purple development moved to the WooCommerce monorepo. VERIFIED (title and date from the blog index). — [WooCommerce Developer Blog index](https://developer.woocommerce.com/blog/), post dated 20 Oct 2026.
- **WordPress 7.2** (Beta 1 on 20 Oct 2026, final scheduled for 8 Dec 2026):
  - Global Styles gets a "Customized" filter, and inherited Global Styles values now show in block inspector controls.
  - Text-shadow presets in `theme.json`.
  - Expanded responsive (viewport-specific) controls and form-element styling.
  - VERIFIED. — [WordPress.org News, "WordPress 7.2 Beta 1"](https://wordpress.org/news/2026/10/wordpress-7-2-beta-1/), pub. 20 Oct 2026.

### Inferences
- "One certified core + N editions" matches how Shopify builds its own flagship. Horizon is one block library with preset overlays, which is direct support for the client's plan.
- On WordPress, the closest equivalent to Horizon presets is: a parent block theme (the certified core) plus per-edition child themes, or edition `theme.json` files deployed as code. Two reasons favour this over user-selected style variations. First, the DB-copy behaviour breaks central updates. Second, the 7.2 "Customized" filter helps detect drift but does not prevent it.
- Purple's 10-palette / 10-font structure and dependency on WordPress 7.1 / WooCommerce 11.1 show that WooCommerce's own design-system direction is block themes with variations. A certified core built on block themes rides that roadmap. A classic-PHP-template core would drift away from it.
- QA cost: with one core, certification runs once per core release plus a per-edition visual/regression pass. With separate themes, certification runs N times. This is logical, not measured.

### Gaps
- No primary study quantifying QA or certification cost (one design system vs separate themes) was found.
- Shopify Theme Store rules on presets per listing were not verified.
- Adoption figures for WordPress block themes vs classic themes in 2026 were not found.

---

## 4. WooCommerce and WordPress AI roadmap (Abilities API, MCP adapter, agentic commerce, block checkout, HPOS, performance)

### Takeaway
Since WordPress 7.0 (May 2026), AI plumbing has been part of WordPress core: an AI Client, a Connectors screen for OpenAI, Anthropic and Google, and the Abilities API. As of WooCommerce 11.3 (Oct 2026), WooCommerce's own MCP endpoint is retired. Core product and order abilities are on by default and exposed through the official WordPress MCP Adapter. Agentic checkout on WooCommerce is still experimental: Stripe ACP work, Google checkout testing, OpenAI feed experiments, and an unofficial Claude reference agent. Shopify, by contrast, is a co-developer of Google's Universal Commerce Protocol, and WooCommerce is not listed among UCP co-developers or endorsers. Performance work is steady but incremental: a 30–42% faster Store/REST API in 11.1, and a PHP 8.1 floor from 11.6.

### Cited Findings
**WordPress core**
- WordPress 7.0 "Armstrong" reached general availability on 20 May 2026, after slipping from 9 Apr 2026. It added the WP AI Client (provider-agnostic), a Connectors screen and Connectors API with three default connectors (OpenAI, Anthropic, Google), and a client-side Abilities API. It sends no data until a connector is configured. REPORTED (secondary coverage; the original release post was not opened). — [Search Engine Journal](https://www.searchenginejournal.com/wordpress-7-0-launches-with-native-ai-integration/575419/), May 2026; [Kinsta](https://kinsta.com/blog/wordpress-7-0/), 2026.
- The fact that 7.x has shipped is corroborated by WordPress 7 running on 67.1% of WordPress sites. VERIFIED. — [W3Techs](https://w3techs.com/technologies/details/cm-wordpress), 25 Oct 2026.
- The Abilities API first shipped in WordPress 6.9. Any ability registered through it becomes callable as an MCP tool by clients such as Claude Code, Cursor and VS Code. REPORTED. — [WebDevStudios](https://webdevstudios.com/2026/06/29/decoding-wordpress-7-0-how-the-abilities-api-and-mcp-adapter-change-enterprise-ai/), pub. 29 Jun 2026; [InfoQ](https://infoq.com/news/2026/07/wordpress-7-ai), Jul 2026.
- The MCP Adapter is "The official WordPress package for MCP integration", part of the "AI Building Blocks for WordPress" initiative. It supports HTTP and STDIO transports. Abilities are private unless `meta.public` or `meta.mcp.public` is true. Licence GPL-2.0+. VERIFIED. — [GitHub, WordPress/mcp-adapter](https://github.com/WordPress/mcp-adapter), accessed 25 Oct 2026.
- The latest point releases are WordPress 7.1.2 (22 Sep 2026) and 7.1.3 (6 Oct 2026). WordPress 7.2 Beta 1 came out on 20 Oct 2026, with final release scheduled for 8 Dec 2026. In 7.2 the Abilities API gains "new data-access and query capabilities". VERIFIED. — [WordPress.org News](https://wordpress.org/news/), [7.2 Beta 1 post](https://wordpress.org/news/2026/10/wordpress-7-2-beta-1/), pub. 20 Oct 2026.

**WooCommerce MCP and abilities**
- WooCommerce 11.3 changes:
  - Core product and order abilities are enabled by default and need the WordPress MCP Adapter plugin.
  - The old `/wp-json/woocommerce/mcp` endpoint and `X-MCP-API-Key` auth are removed (they return HTTP 410), and the `mcp_integration` feature flag is removed.
  - MCP Adapter 0.7.0 is its first WordPress.org release. WooCommerce stops bundling `wordpress/mcp-adapter` and `wordpress/abilities-api`.
  - The Abilities API is in core from WordPress 7.0, which is WooCommerce's minimum WordPress version.
  - Default server is `/wp-json/mcp/mcp-adapter-default-server`, authenticated with an application password.
  - VERIFIED. — [WooCommerce Developer Blog, "WooCommerce 11.3 MCP Adaptor updates"](https://developer.woocommerce.com/2026/10/21/woocommerce-11-3-mcp/), pub. 21 Oct 2026.
- "Call for testing: Extensible abilities for extension fields" was posted. VERIFIED (title and date). — [WooCommerce Developer Blog index](https://developer.woocommerce.com/blog/), 22 Oct 2026.
- The original AI plan (Beau Lebens):
  - WooCommerce 10.3 introduced the first WooCommerce MCP, covering product and order management.
  - It was built on the WordPress Abilities API.
  - Agentic checkout was "potentially" next.
  - Work with Stripe on the Agentic Commerce Protocol "has already begun".
  - Woo was testing instant off-site checkout from Google and Stripe, and experimenting with OpenAI's Product Feed Spec.
  - VERIFIED. — [WooCommerce Developer Blog, "AI & Agentic Commerce in WooCommerce"](https://developer.woocommerce.com/?p=8769212), pub. 3 Oct 2025.

**Agentic commerce on WooCommerce**
- "Claude Commerce Agent on WooCommerce" is an open-source reference implementation that is "not officially maintained". Its shopper agent builds carts but "does not place orders or take payment". Its merchant agent proposes changes, each requiring human approval. It is capped at 400 recent orders and 250 products and is suited to small stores. WooCommerce AI, an in-admin merchant assistant, is "in beta by invitation". VERIFIED. — [WooCommerce Developer Blog](https://developer.woocommerce.com/2026/09/16/wc-claude-commerce-agent/), pub. 16 Sep 2026.
- UCP (Universal Commerce Protocol):
  - Shopping co-developers: Google, Shopify, Etsy, Wayfair, Target, Walmart, Amazon, Microsoft, Meta, Salesforce, Stripe.
  - Payment endorsers include Adyen, Klarna, Mastercard, PayPal, Stripe and Visa.
  - Capabilities: catalogue search and batch retrieval, cart, checkout sessions (pricing and tax), OAuth 2.0 identity linking, and order webhooks.
  - WooCommerce and Automattic are not listed. The launch date is not stated on the page.
  - VERIFIED. — [ucp.dev](https://ucp.dev), accessed 25 Oct 2026.
- WooCommerce was named a launch partner for Stripe's Agentic Commerce Suite (Dec 2025), still rolling out. ChatGPT Instant Checkout is limited to approved partners. REPORTED (blogs, not verified with Stripe or WooCommerce). — [NexterWP](https://nexterwp.com/blog/agentic-commerce-woocommerce/), [Cospark](https://cospark.com/blog/agentic-commerce-for-woocommerce/), 2026.
- WooCommerce 10.8 (26 May 2026) and 10.9 (23 Jun 2026) are said to make stores "natively addressable by AI agents". REPORTED (blogs, unverified). — [Funnelish, WooCommerce news](https://funnelish.com/blog/woocommerce-news), 2026.

**Performance, HPOS, checkout, platform requirements**
- WooCommerce 11.1 makes Store API and REST requests "13–18 ms (30–42%) faster" by skipping block registration on requests that cannot render blocks. WooCommerce 11.0's file-path pattern registration saves about 5–8 ms per block-registering request. No methodology is given. VERIFIED. — [WooCommerce Developer Blog](https://developer.woocommerce.com/2026/08/31/block-registration-skips-11-1/), pub. 31 Aug 2026.
- Experimental unified block-editor assets cut network transfer size by 48.3%. VERIFIED. — [WooCommerce Developer Blog, Purple post](https://developer.woocommerce.com/2026/09/15/purple/), pub. 15 Sep 2026.
- HPOS: "Early tests show 5x faster order processing and 1.5x faster checkouts", with no methodology given. A maintainer (quoting Lebens) said high-performance product storage (HPPS) was not showing gains that justify the project size. VERIFIED. — [WooCommerce Developer Blog, "WooCommerce in 2025"](https://developer.woocommerce.com/2024/12/12/woocommerce-in-2025/), pub. 12 Dec 2024.
- Release cadence and requirements:
  - WooCommerce 11.1.0 (3 Sep 2026, after a delay announced 1 Sep), 11.2.0 (7 Oct 2026), and 11.2.1 (9 Oct 2026, fixing block-checkout regressions including postcode validation).
  - WooCommerce 11.6 will require PHP 8.1+ (post of 29 Sep 2026).
  - A new Store API cart-quantity validation filter arrives in 11.2.
  - VERIFIED (titles and dates). — [WooCommerce Developer Blog index](https://developer.woocommerce.com/blog/), accessed 25 Oct 2026.

### Inferences
- For a certified theme core, the AI interface to WooCommerce has stabilised on a single path in Q4 2026: the core Abilities API, then the official MCP Adapter, then any MCP client. The breaking change in 11.3 (old endpoint returns HTTP 410) shows that integrations built in 2025 need rework. The merchandising connector should use WordPress abilities and the MCP Adapter, not custom Woo MCP routes.
- Agentic checkout is the area where WooCommerce lags. Shopify co-develops UCP and reports tripled AI-driven orders (REPORTED). WooCommerce has ACP and UCP work that is experimental or partner-gated, and its official agent is reference code that does not take payment. For 2027–2030, the risk of staying on WooCommerce is mainly agent-checkout reach, not storefront rendering.
- Release slippage is a pattern: WordPress 7.0 slipped six weeks, WooCommerce 11.1 was delayed, and Purple was paused in 2025. Plan certification cycles around WordPress major releases (7.2 on 8 Dec 2026) with buffer.

### Gaps
- The original wordpress.org 7.0 release post and the make.wordpress.org AI team roadmap were not opened. The 7.0 feature list is REPORTED.
- WooCommerce block-checkout adoption share, HPOS adoption share and a dated official agentic-checkout GA plan were not found.
- Automattic statements about 2027+ AI plans (for example from Matt Mullenweg) were not found within the search budget.

---

## 5. Performance and conversion (Core Web Vitals and page speed to revenue; edge caching for dynamic commerce)

### Takeaway
The best causal evidence is still old but solid. In the Google/Deloitte study (end-2019 data), a 0.1 s improvement across load metrics raised retail conversion by 8.4% and spend by 9.2%. In Vodafone's 2021 A/B test, a 31% better LCP produced 8% more sales. Studies from 2025–2026 that link CWV to conversion are mostly vendor or agency observational data and should be treated as directional. For WooCommerce on LiteSpeed, full-page caching of commerce pages depends on ESI hole-punching of the cart. That requires LiteSpeed Enterprise or QUIC.cloud (not OpenLiteSpeed), cart, checkout and account pages stay uncached, and LiteSpeed itself warns that ESI has an efficiency cost.

### Cited Findings
- **Milliseconds Make Millions** (Google-commissioned, run by 55 and Deloitte):
  - A 0.1 s improvement increased retail conversion by 8.4% and retail spend by 9.2%, and travel conversion by 10.1%.
  - Luxury: product detail to add-to-basket +40.1%. Retail: product detail to add-to-basket +9.1%, checkout to order +4.7%.
  - Sample: 37 brand sites, 30M+ sessions, European and American sites, 30 days of data at the end of 2019.
  - Metrics: First Meaningful Paint (now deprecated), Estimated Input Latency, average page load time, and TTFB. Every page in the journey had to improve each metric by 0.1 s.
  - VERIFIED. — [web.dev, "Milliseconds make millions"](https://web.dev/case-studies/milliseconds-make-millions), last updated 24 Jun 2020.
- **Vodafone**: an A/B test with a 50/50 split found a 31% better LCP, +8% total sales, +15% lead-to-visit and +11% cart-to-visit. VERIFIED. — [web.dev, Vodafone case study](https://web.dev/case-studies/vodafone), pub. 17 Mar 2021.
- Agency study: 2.4M sessions across 240 client accounts (GA4 + CrUX) found an 11.4% conversion-rate drop per 1 s of LCP delay (median). It also reports 2.7x conversion for LCP under 1.5 s vs over 6 s, and -23% conversion when INP is above 200 ms. REPORTED (agency, observational). — [Visionary Marketing, page-speed study 2026](https://visionary-marketing.co.uk/blog/page-speed-conversion-impact-2026), 2026.
- Vendor-cited Web Performance Index data: LCP from 2.5 s to 1.3 s associated with conversion rising from 1.50% to 2.25%. INP of 200 ms associated with 3.91% conversion vs 4.44% at 50 ms. REPORTED (performance vendor). — [Yottaa](https://www.yottaa.com/passing-core-web-vitals-is-just-the-start-how-faster-sites-win-more-conversions/), 2025–26.
- Rakuten 24: conversion +33.13% after LCP fell from 2.0 s to 0.4 s (A/B). REPORTED (promotional newsletter, not checked against the primary). — [Blend Commerce](https://blendcommerce.com/blogs/shopify-cro/rakuten-24-core-web-vitals-revenue-per-visitor), 2025–26.
- **LiteSpeed Cache and WooCommerce**:
  - ESI is recommended because it allows caching of mixed public and private data. It requires LiteSpeed Web Server Enterprise, LiteSpeed Web ADC or QUIC.cloud CDN; OpenLiteSpeed does not support ESI.
  - Cart, Checkout and My Account pages are excluded from cache by default. The cart is a private ESI block.
  - Logged-in users get a private cache keyed by IP and session (default TTL 1800 s, range 60–3600 s).
  - "Vary for Mini Cart" is off by default. A "Product Update Interval" setting controls purges on stock changes.
  - ESI has an efficiency cost; no performance numbers are given.
  - VERIFIED. — [LiteSpeed Docs, LSCWP Cache settings](https://docs.litespeedtech.com/lscache/lscwp/cache/), accessed 25 Oct 2026.
- WooCommerce 11.1 Store/REST API is 30–42% faster (13–18 ms). This matters for cart fragments and headless calls. VERIFIED. — [WooCommerce Developer Blog](https://developer.woocommerce.com/2026/08/31/block-registration-skips-11-1/), 31 Aug 2026.

### Inferences
- The 8.4% / 0.1 s figure applies to journey-wide improvements on large brand sites in 2019. It should not be quoted as a per-page rule, and its FMP metric is deprecated (see Avoid-list).
- For eight edition storefronts sharing one core, performance is a property of the core. One optimisation pass, such as an LCP image strategy or removing render-blocking assets, lifts all editions at once. This is a direct economic argument for the certified-core model.
- On Hostinger LiteSpeed hosting, the key question is whether ESI is available, which needs LiteSpeed Enterprise or QUIC.cloud. Without ESI, the mini-cart must update by JavaScript or Store API calls so product and category pages can stay fully cached. Stock-display pages need purge rules tied to the merchandising connector's stock updates.

### Gaps
- No independent 2024–2026 randomised study linking CWV to revenue was found. Contentsquare's INP analysis appeared in search snippets but its URL could not be pinned, so it is excluded.
- No measured data on edge or CDN caching effects for dynamic WooCommerce pages (TTFB or conversion) was found.
- Whether Hostinger's LiteSpeed stack offers ESI on the client's plan was not checked; that is a host-specific question.
- Google's 2017–2018 "53% mobile abandonment over 3 s" statistic was not re-verified (see Avoid-list).

---

## 6. Headless/composable adoption, cost and failure, vs monolith-with-services (and what it means for small or medium multi-brand operators)

### Takeaway
Headless is a minority architecture even at the top of the market. Shopify Hydrogen runs on about 5.1k stores, versus 3.16M Shopify stores and 81k Plus domains. The positive ROI evidence comes almost entirely from enterprise surveys by vendor bodies (the MACH Alliance) or vendor-commissioned Forrester TEI studies. Independent evidence on failure rates and total cost of ownership (TCO) is weak; widely repeated figures (for example "60–75% of replatforms fail") are unsourced. For a small or medium multi-brand operator, the evidence supports a monolith-with-services model: storefront/checkout platforms (WooCommerce) fed by one external catalogue and merchandising service. That captures the "single catalogue" benefit of composable without a full headless rebuild.

### Cited Findings
- MACH Alliance Enterprise Technology Report:
  - 600 enterprise tech decision-makers in seven markets.
  - 78% of organisations with fully scaled MACH report clear AI ROI, vs 13% at early planning stage (the "6X" claim).
  - 98% vs 33% can support AI at scale. 94% say composable speeds AI deployment.
  - Barriers: 37% integration complexity, 45% data privacy or security.
  - 89% say standards and certifications for AI in composable environments are missing; 97% say certification would affect vendor selection.
  - No cost figures, and no SMB or mid-market coverage.
  - VERIFIED. — [MACH Alliance](https://machalliance.org/insights-hub/mach-alliance-research-6x-more-organizations-achieve-ai-roi-with-a-composable-foundation), pub. 18 Feb 2026.
- MACH Alliance 2025 Global Annual Research:
  - 561 IT decision-makers (director level and above).
  - 87% have "widely implemented" MACH. 9 in 10 who implemented say it met or exceeded ROI expectations (+7% YoY). The Quick Guide says 93% instead.
  - Top benefits: customer experience 55%, automation 54%, agility 50%.
  - Biggest barriers: lack of leadership support and IT resistance.
  - Respondents expect 61% of their stack to be MACH by 2026.
  - REPORTED (press-release summaries; the PDF was not opened). — [Business Wire](https://www.businesswire.com/news/home/20250114451879/en/MACH-Alliance-Research-Reinforces-Growing-Appetite-for-Composable-Technology-Finds-7-Increase-in-Companies-Proving-ROI), pub. 14 Jan 2025; [MACH Quick Guide PDF](https://register.machalliance.org/hubfs/2025%20Annual%20Research%20Report/2025%20MACH%20Alliance_Annual%20Research%20Quick%20Guide_final.pdf), Jan 2025.
- Gartner's 2023 prediction: "By 2026, the speed of digital innovation will improve by 60%" for organisations reusing composable commerce modules. REPORTED (vendor blog quoting Gartner). — [Elastic Path](https://www.elasticpath.com/blog/gartner-2023-predicts), 2023.
- Gartner's 2023 Hype Cycle put composable commerce market penetration at 1–5% of the target audience. REPORTED (vendor blog quoting Gartner). — [commercetools blog](https://commercetools.com/blog/negating-the-obstacles-of-composable-commerce), 2023.
- Gartner Hype Cycle for Digital Commerce 2026 (pub. 2 Jun 2026) profiles 27 technologies, including Composable Commerce, Modular Commerce and AI Agents for Commerce Operations. Composable's position on the curve is not public. REPORTED. — [Kibo Commerce](https://kibocommerce.com/resource-center/gartner-hype-cycle-2026/), 2026.
- A Forrester TEI study commissioned by Salesforce modelled 271% three-year ROI for a composable storefront, mainly from developer productivity and conversion, not cost reduction. REPORTED (vendor-commissioned, via a blog). — [Webtonic](https://www.webtonic.io/blog/headless-commerce-statistics), 2026.
- In a 2023 Forrester study commissioned by commercetools, 77% of digital commerce leaders said replatforming exceeded initial timelines. REPORTED (via agency). — [Branch8](https://branch8.com/posts/e-commerce-replatforming-project-failure-causes-apac), 2026.
- Agency cost estimate: EUR 150–400k initial for headless vs EUR 50–150k for a monolith. It claims headless TCO falls below monolith only by month 24–30, "for qualifying businesses". REPORTED (agency). — [easy.bi, Headless commerce ROI](https://www.easy.bi/blog/headless-commerce-roi/), 2026.
- Shopify Hydrogen installed on 5,113 stores (+117% YoY). VERIFIED. — [Store Leads](https://storeleads.app/reports/technology/Shopify%20Hydrogen), 16 Oct 2026.
- **2030 forecast**: McKinsey projects up to $1T of orchestrated US B2C revenue from agentic commerce by 2030 (US-only), and $3–5T globally, goods only. REPORTED (the McKinsey page timed out twice; figures are from coverage). — [Digital Commerce 360](https://www.digitalcommerce360.com/2025/10/20/mckinsey-forecast-5-trillion-agentic-commerce-sales-2030/), pub. 20 Oct 2025. Primary: [McKinsey, "The agentic commerce opportunity"](https://www.mckinsey.com/industries/retail/our-insights/the-agentic-commerce-opportunity-how-ai-agents-are-ushering-in-a-new-era-for-consumers-and-merchants).

### Inferences
- **Source bias**: every positive headless/composable ROI figure found comes from a vendor alliance (MACH members sell composable software) or a vendor-commissioned TEI. The 2026 MACH survey is enterprise-only and has no cost data. None of it is evidence for an operator running 14 SMB storefronts.
- **What composable actually gives a multi-brand operator** is one catalogue and one pricing service across many heads. The client's Supabase catalogue plus connector already delivers that "composable core" while keeping WooCommerce's checkout, payments and plugin ecosystem. Rendering stays on the monolith, data is service-based. This hybrid is the lower-risk path the agency cost data points to (lower initial cost, no 24–30-month payback wait).
- **Risk matrix** (inference from sections 1–6):
  - *Stay on WooCommerce.* Risks: falling store-count share (-10% YoY globally), lagging agentic checkout (not in UCP), release slippage, plugin and PHP maintenance (PHP 8.1 floor from 11.6). Mitigations: core AI plumbing (Abilities + MCP) now stable, a block-theme roadmap (Purple) that fits a certified core, and WooCommerce still leading store counts in DE, IT, ES and NL.
  - *Move to Shopify.* Gains: momentum (+32% GMV, +76% B2B REPORTED), UCP/agentic reach, managed performance, and Horizon's preset model. Costs: segment brands do not qualify as expansion stores ("identical store name and branding"), so eight editions mean eight stores, apps and theme licences, with no native catalogue sync. It also means re-platforming 14 sites, and per-catalog B2B pricing needs Plus.
  - *Go headless (Hydrogen, Medusa, commercetools).* Gains: native multi-channel catalogue (Medusa sales channels, commercetools Stores). Costs: highest build cost and timeline risk (77% timeline overrun REPORTED), and a small adoption base (Hydrogen about 0.16% of Shopify stores).
- **Watch-points to 2030** that would change the recommendation:
  - WooCommerce joining UCP or reaching GA agentic checkout.
  - The Store Leads crossover, with Shopify overtaking WooCommerce in store count (about 2027–2028 on naive trend).
  - The W3Techs WordPress decline continuing below about 38%.

### Gaps
- No independent (non-vendor) data on headless failure rates or 3–5-year TCO for SMB or multi-brand operators was found.
- No data on the overall share of merchants running headless across all platforms was found. Hydrogen is the only measured proxy.
- The original Gartner and Forrester reports are paywalled and were not opened.
- Salesforce Commerce Cloud, Adobe Commerce as a Cloud Service and Mirakl positioning were not covered because the search budget was exhausted.

### Avoid-list (hype, stale or contradicted claims, all sections)
- **"WordPress powers 43% of the web."** Stale. W3Techs shows 39.6% on 25 Oct 2026, down from 43.0% on 1 Jan 2026 ([W3Techs](https://w3techs.com/technologies/history_overview/content_management/all/y)).
- **"Nearly half of all online stores run on WooCommerce."** A headline-style claim seen in search results ([Elsner](https://www.elsner.com/news/woocommerce-news-updates/)). It contradicts Store Leads: WooCommerce 4.16M vs Shopify 3.16M alone, with WooCommerce declining 10% YoY.
- **Store Leads' "+2.7% QoQ" for WooCommerce Q3 2026.** Contradicted by the page's own table (-4.1%). Cite the table values.
- **"0.1 s = 8.4% more conversions" as a universal rule.** It comes from 2019 data, needed journey-wide improvements across four metrics (one now deprecated), and covered large brand sites ([web.dev](https://web.dev/case-studies/milliseconds-make-millions)).
- **"53% of mobile users abandon after 3 s".** A 2016–2017 Google/SOASTA-era figure that was not re-verified here. Do not use it as current.
- **"60–75% of ecommerce replatforms fail."** Agency claim with no named dataset ([easy.bi](https://www.easy.bi/blog/ecommerce-relaunch-failure-rate/)).
- **"Composable TCO is 2.2–3.1x headless (IDC 2024)"** and **"68% (Gartner 2024 Market Guide)".** Unverifiable attributions on an agency blog ([Branch8](https://branch8.com/posts/headless-commerce-vs-composable-commerce-explained-2026)).
- **"9 in 10 / 93% MACH ROI" and "6X AI ROI with composable".** Vendor-alliance surveys of enterprises. They are self-reported, the two 2025 sources disagree (90% vs 93%), and the results are not applicable to SMB.
- **"WooCommerce 10.8/10.9 makes stores natively addressable by AI agents / ships ACP".** Blog claims not found in official release posts. The official position as of Oct 2026 is MCP via the Abilities API, with agentic checkout still experimental.
- **"WooCommerce MCP endpoint `/wp-json/woocommerce/mcp`".** Retired in WooCommerce 11.3 (returns HTTP 410) ([WooCommerce](https://developer.woocommerce.com/2026/10/21/woocommerce-11-3-mcp/)).
- **"HPOS = 5x faster orders, 1.5x faster checkout".** WooCommerce's own "early tests" with no methodology ([WooCommerce](https://developer.woocommerce.com/2024/12/12/woocommerce-in-2025/)). Quote it as a vendor claim only.
- **"Shopify expansion stores let you run multiple brands from one catalogue".** Contradicted by Shopify: stores must have "identical store name and branding", and products and inventory are not synced ([Shopify Help](https://help.shopify.com/en/manual/organization-settings/expansion-stores)).
- **"$5 trillion agentic commerce by 2030" as a single number.** McKinsey gives a range of $3–5T globally and up to $1T US. The figure covers "orchestrated" revenue (AI-influenced, not only agent-completed) and goods only.
