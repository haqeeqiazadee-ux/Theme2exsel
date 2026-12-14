# AI search and answer engines: how product and service discovery is changing for online stores (state Oct 2026, forecasts to 2030)

Research date: 2026-10-25. Labels: **VERIFIED** = I opened the primary source (publisher's own page). **REPORTED (secondary opened)** = I opened a secondary article that reports the figure, not the primary. **REPORTED** = the figure comes from search-result summaries or aggregators and I did not open any page carrying it. "US-only" marks data that covers only the US. Method note: the shared WebSearch budget ran out partway through the work, so the zero-click EU/UK split, AI-engine source deduplication and Google AI Mode UK/EU shopping features could not be searched further. They are listed as gaps.

---

## 1. Measured impact of AI Overviews / AI Mode on click-through, organic traffic and zero-click share (esp. commercial/product queries)

### Takeaway
Every independent dataset shows lower organic CTR when an AI Overview appears. Estimates run from about -35% to -58% for the top result, and up to -89% in publisher claims. The effect is much smaller on commercial and transactional queries, because Google shows AI Overviews far less often there (about 5-8% of such queries in Seer's data, against 36% of informational ones). Being cited inside the AI Overview roughly doubles organic CTR compared with being left out. Seer saw AIO-query CTR partly recover in Jan-Feb 2026. US zero-click share reached about 68% in early 2026.

### Cited Findings
**Pew Research Center (US-only, VERIFIED)** — [Pew, "Google users are less likely to click on links when an AI summary appears", 2025-07-22](https://www.pewresearch.org/short-reads/2025/07/22/google-users-are-less-likely-to-click-on-links-when-an-ai-summary-appears-in-the-results/)
- Panel: 900 US adults, browsing in March 2025. 68,879 unique Google searches, of which 12,593 (18%) produced an AI summary.
- Users clicked a traditional result on 8% of visits to pages with an AI summary, against 15% without one. They clicked a link inside the AI summary on 1% of visits.
- 26% of visits to pages with a summary ended the browsing session, against 16% without.
- AI summaries appeared on 8% of 1-2 word searches, 53% of searches of 10+ words and 60% of question-word searches. Short head-term queries such as product names rarely trigger them.
- Wikipedia, YouTube and Reddit together were 15% of AI-summary sources. 88% of summaries cited 3+ sources.
- Google disputed the methodology and called the query set "skewed" — REPORTED via [Sistrix summary](https://www.sistrix.com/blog/pew-research-ai-overviews-halve-click-through-rates/).

**Ahrefs (VERIFIED)** — [Ahrefs, "AI Overviews reduce clicks" update, 2026-02-04](https://ahrefs.com/blog/ai-overviews-reduce-clicks-update/)
- 300,000 keywords: 150k with an AI Overview and 150k informational keywords without one as a control. Aggregated Google Search Console data, desktop only, December 2023 vs December 2025.
- Position-1 CTR on AIO keywords fell from 0.073 to 0.016. The control set fell from 0.076 to 0.039. The control-adjusted estimate is **about -58%** for position 1.
- Change by position: -50.8% (P2), -46.4% (P3), -38.8% (P4), -32.6% (P5), down to -19.4% (P10).
- Ahrefs' April 2025 version of the study estimated -34.5% ([Ahrefs 2025](https://ahrefs.com/blog/ai-overviews-reduce-clicks/), REPORTED).
- The study covers informational intent only, with no commercial-keyword analysis, and is correlational.

**Seer Interactive (VERIFIED)** — [Seer, "AIO Impact on Google CTR: 2026 Update", 2026-04-24](https://seerinteractive.com/insights/aio-impact-on-google-ctr-2026-update)
- Dataset: 53 brands, 5.47M queries, 2.43B organic and 296.9M paid impressions, Jan 2025 to Feb 2026.
- Organic CTR on queries with an AIO shown: 3.19% (Jan 2025), 1.31% (Dec 2025, the low), 2.36% (Feb 2026). On queries with no AIO: 2.75% (Jan 2025), 3.82% (Feb 2026).
- Paid CTR with an AIO shown: 14.64% to 16.21%. Without: 25.98% to 21.85%.
- AIO prevalence by intent: **Informational 36%, Commercial 8%, Transactional 5%**. Transactional overall 4.9%, 6.1% on question-format queries, 1.5% on "near me".
- Transactional queries with an AIO where the brand was not cited: organic CTR fell from 4.17% to 2.15% during 2025 (-48%).
- Citation premium, informational full-year average organic CTR: cited 2.07%, not cited 0.94%, no AIO 3.35%. Seer reports being cited gives about +120% clicks per impression over not cited, but still -38% against queries with no AIO.
- Seer's caveats: correlation only; one account is 47% of the "not cited" impressions; the report contains internal inconsistencies (for example, Feb 2026 no-AIO CTR is 3.82% in one place and 4.91% in another).
- Seer also gives very high AIO rates by query pattern: Comparison "X vs Y" 95.4%, Review 86.3%, Price/Cost/Buy 83.4%, Best-of 81.3%, Near-me 76.9%. These conflict on their face with the 5-8% commercial/transactional prevalence above. They are probably shares within particular pattern subsets, but I could not reconcile the two. Treat them as unreconciled.

**Zero-click share (US-only, REPORTED)** — SparkToro study on Similarweb clickstream, reported by [Search Engine Land, 2026](https://searchengineland.com/google-zero-click-searches-reach-68-in-early-2026-study-479717). The page returned 403 to my fetch, so the figures come from the search summary.
- 68.01% of US Google searches ended without a click in Jan-Apr 2026, against 60.45% in 2024.
- Only 0.34% of searches moved into AI Mode in that window.
- SparkToro warns that comparisons across years are not like-for-like because providers and panels differ.

**UK publishers (UK, REPORTED)**
- Authoritas: CTR fell 47.5% on desktop and 37.7% on mobile when an AIO appeared, for UK news keywords from 16-22 April 2025. The study was submitted to the CMA, and Google called it "inaccurate" — [Press Gazette, July 2025](https://pressgazette.co.uk/publishers/digital-journalism/google-ai-overviews-publishers-report-clickthroughs-authoritas-report/).
- DMG Media told the CMA that CTR fell by up to 89% when AIOs appeared — same Press Gazette coverage.
- Authoritas found about 70% of pages cited in AIOs changed over 2-3 months, without a link to organic rank — same Press Gazette coverage.
- AOP "AI Publisher Impact Study" (8 UK publishers, by DJB Strategies) projects Google search traffic to leading UK publishers will halve by Q3 2027 — [Press Gazette, July 2026](https://pressgazette.co.uk/comment-analysis/google-search-traffic-to-leading-uk-publishers-set-to-halve-by-q3-2027/).

**Scale of AI surfaces (REPORTED)**
- AI Mode passed 1B monthly users a year after US general availability, with queries "more than doubling each quarter" (Google I/O, May 2026) — [seoworth summary](https://seoworth.it.com/news/google-ai-mode-1-billion-users/), [Keywords Everywhere I/O recap](https://keywordseverywhere.com/news/google-io-2026-search/).
- AI Overviews: 2.5B monthly users per Pichai at I/O 2026. Earlier Google statements said 2B+, so sources conflict — [Crypto Briefing](https://cryptobriefing.com/alphabet-ai-products-2-5-billion-users/).

**Google's position (VERIFIED)**
- Google says clicks from AI Overview pages "tend to be higher quality", and AIO/AI Mode traffic is counted inside Search Console's "Web" search type, not reported separately — [Google Search Central, "AI features and your website", updated 2025-12-10](https://developers.google.com/search/docs/appearance/ai-features).

### Inferences
- For product and category pages the CTR hit is smaller than the headline numbers, because AIO prevalence on transactional queries is only about 5% in Seer's data and short head terms rarely trigger AIOs (8% for 1-2 word queries per Pew). The exposure for storefronts sits in research-stage content: comparisons, "best X", reviews, buying guides and spec questions. Seer's pattern-level data suggests AIOs appear on most of those query types.
- Being cited is the main lever left: cited pages get about 2x the CTR of uncited pages on the same results page (Seer).
- Search Console blends AIO/AI Mode clicks into the "Web" type, so storefronts cannot measure the AIO effect directly. They have to infer it from query-level CTR trends.

### Gaps
- No independent CTR study isolates ecommerce product/category pages in the UK or EU. All the large CTR datasets are US or global.
- No primary study of AI Mode's CTR on product queries was found. A secondary claim of a "93% zero-click rate for AI Mode" (Semrush, Sept 2025) appeared only in aggregators and was not verified.
- The SparkToro 2026 EU/UK zero-click split could not be retrieved (403 and search budget exhausted). The 2024 edition had EU figures, but I did not check them.

---

## 2. Volume and growth of AI-assistant referral traffic to retail and B2B sites; conversion vs organic/paid; user numbers

### Takeaway
AI referrals are still a very small share of traffic. Estimates run from about 0.2% to 0.4% of ecommerce visits, with BrightEdge putting AI at about 0.3% of discovery traffic. They are growing fast: Adobe measured +62% YoY to US retail in July 2026. Conversion evidence conflicts. Adobe (US) and Similarweb report AI referrals converting better than other traffic, while the largest independent academic dataset (973 stores in 49 countries) found ChatGPT converting about 13% below organic. ChatGPT supplies most AI referrals.

### Cited Findings
**Adobe Digital Insights (US-only)**
- July 2026: AI-referral traffic to US retail sites was +62% YoY and +1,219% vs October 2024. AI visits converted about 60% higher than non-AI traffic, the 11th straight month of outperformance. Revenue per visit was +53%, time on site +59%, bounce rate -33%, add-to-cart +28%. Basis: more than 1 trillion US retail visits — REPORTED (secondary opened): [Digital Commerce 360, 2026-08-19](https://www.digitalcommerce360.com/2026/08/19/adobe-ai-referral-traffic-data-july-2026/).
- March 2026: AI visitors were 42% more likely to purchase, with +37% revenue per visit, +48% time on site and -32% bounce. This was up from converting 38% worse a year earlier — REPORTED (secondary opened): [Practical Ecommerce, 2026-04-19](https://www.practicalecommerce.com/mixed-reports-on-ai-ecommerce-traffic), citing the [Adobe Q2-2026 AI traffic report PDF](https://business.adobe.com/resources/sdk/.2026-q2-ai-traffic-report/q2-2026-adi-ai-sourced-traffic-insights.pdf).
- Holiday 2025: generative-AI traffic to US retail sites was +693.4% YoY — REPORTED: [Yahoo Finance / Decrypt summary](https://decrypt.co/364733/ai-traffic-us-retailers-jumps-q1-agentic-shoppers-outspend-humans).
- Adobe's "LLM visibility score" measures the share of homepage content that is machine-readable. It averaged 61% across the cohort, so 39% of homepage content is not machine-readable. By sector: apparel 76%, electronics 70%, cosmetics 68%, sporting goods 67%, furniture and home 64%, general merchandise 63%, grocery 59% — REPORTED (secondary opened): [Digital Commerce 360, 2026-08-19](https://www.digitalcommerce360.com/2026/08/19/adobe-ai-referral-traffic-data-july-2026/).

**Independent academic counterpoint (global, 49 countries; REPORTED (secondary opened))**
- Kaiser and Schulze, "ChatGPT Referrals to E-Commerce Websites", SSRN, October 2025: 973 ecommerce sites, about $20B in order revenue, August 2024 to July 2025.
- ChatGPT was under 0.2% of ecommerce traffic.
- Organic search converted about 13% better than ChatGPT, paid search 45% better and affiliate 86% better. ChatGPT converted about 2x paid social.
- Sources: [SSRN 5585812](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5585812), via [Practical Ecommerce, 2026-04-19](https://www.practicalecommerce.com/mixed-reports-on-ai-ecommerce-traffic).

**Similarweb (REPORTED)**
- ChatGPT-referred visits converted at about 11.4% against 5.3% for organic search (Jul 2024 to Jun 2025) — [Similarweb State of Ecommerce 2025](https://www.similarweb.com/corp/reports/the-state-of-ecommerce-2025/), via Practical Ecommerce.
- Attributed to Similarweb's "State of Ecommerce 2026": generative AI is 0.4% of retail visits, AI referrals grew +203% YoY, and 1 in 4 shoppers use AI before buying — [craftshift roundup](https://craftshift.com/ai-referral-traffic-ecommerce-stats-2026/). This is unverified.

**BrightEdge (REPORTED)**
- AI platforms are about 0.3% of discovery traffic, against 99.7% for traditional search engines. ChatGPT has 84.7% of AI search referrals — [BrightEdge AI Market Pulse](https://seo-blog.brightedge.com/brightedge-ai-pulse) (date of snapshot not confirmed).
- In August 2026 ChatGPT sent 95.1% of AI referral traffic, Gemini 2.4%, Perplexity 1.1% and Claude 0.8%. AI referrals grew about 73% in under a year — [The Next Web](https://thenextweb.com/news/chatgpt-ai-referral-traffic-95-percent-brightedge).
- Conflicting estimate: a B2B panel (Goodie, Mar-Apr 2026) gives ChatGPT 62.6%, Claude 18.5%, Gemini 10.6% and Perplexity 7.3% of AI referrals — same TNW search summary. This fits the idea that B2B audiences are more fragmented.

**User numbers (REPORTED unless marked)**
- ChatGPT: about 900M weekly active users (Feb-Apr 2026), up from 400M in Feb 2025 — aggregators, e.g. [secondtalent](https://www.secondtalent.com/resources/chatgpt-statistics/). I found no OpenAI primary page. A claim of 1B MAU in June 2026 is uncorroborated.
- Gemini app: about 900M monthly users (I/O, May 2026), up from about 400M at end-2025. A claim of 1B on 2026-08-11 is unverified — [gradually.ai](https://gradually.ai/en/gemini-statistics/).
- Amazon Rufus: MAU +115% YoY and engagement +400% (Q1 2026 earnings call) — [Modern Retail, 2026-04-30](https://www.modernretail.co/technology/amazon-says-its-ai-shopping-assistant-is-gaining-traction-with-rufus-users-up-115/). Rufus drove "nearly $12B incremental annualized sales" in 2025 (Feb 2026 earnings). Amazon says Rufus users are 60% more likely to complete a purchase, measured with a 7-day attribution window, which is Amazon's own metric — [ppc.land](https://ppc.land/rufus-shows-5-products-not-50-what-brands-must-know-about-amazons-ai-filter/). About 250M users — [stellagent](https://stellagent.ai/insights/amazon-rufus-ai-shopping-assistant). All REPORTED.
- US consumers: 30-45% use generative AI to research or compare products before buying (Bain) — REPORTED (secondary opened): [Digital Commerce 360, 2025-12-22](https://www.digitalcommerce360.com/2025/12/22/bain-agentic-ai-us-ecommerce-sales-2030/).

**Checkout inside assistants**
- OpenAI launched Instant Checkout and the Agentic Commerce Protocol (ACP, built with Stripe) on 2025-09-29, for US users, single-item purchases, starting with Etsy — REPORTED: [TechCrunch, 2025-09-29](https://techcrunch.com/2025/09/29/openai-takes-on-google-amazon-with-new-agentic-shopping-system).
- In March 2026 OpenAI scaled Instant Checkout back and moved purchases to retailer apps or retailer sites. An OpenAI spokesperson said checkout "will transition to apps". Reports cite buy-button conversion under 1%, and Walmart finding ChatGPT checkout converting at one-third of its own site — REPORTED: [Webinterpret](https://webinterpret.com/en/blog/openai-abandons-instant-checkout), [Shopifreaks](https://www.shopifreaks.com/openai-pivots-from-instant-checkout-to-an-app-based-shopping-model-inside-chatgpt/), [Checkout.com, 2026-04-20](https://checkout.com/blog/openai-agentic-commerce-shift). I found no formal OpenAI post, and dates conflict (Mar 5 vs Mar 20).

### Inferences
- For UK/EU storefronts AI referral traffic is a high-intent trickle, not a replacement channel. It is roughly 0.2-0.4% of visits. Optimisation should aim at being named and cited. Assistant checkout is not available to UK/EU merchants yet (see Q3).
- The conversion gap between Adobe (+42-60%) and Kaiser and Schulze (-13% vs organic) probably comes from differences in geography (US vs 49 countries), period (2026 vs 2024-25) and attribution. A strategy should A/B its own data and not assume a conversion premium.

### Gaps
- I found no UK- or EU-only measurement of AI referral share or conversion for retail. Adobe's UK blog page timed out on fetch.
- I found no OpenAI primary figure for shopping-query volume. A widely repeated "50M shopping queries a day" style figure was not found in any primary source.
- I found no B2B-site (trade/wholesale) AI referral conversion data separate from SaaS.

---

## 3. What gets products and businesses cited: structured data, Merchant Center / Merchant API feeds, feed quality, reviews, llms.txt, brand mentions, GEO research

### Takeaway
The best-controlled evidence says:
- Adding schema.org markup alone does not raise AI citations. Ahrefs' difference-in-differences test found no lift.
- llms.txt shows no effect.
- Google says no special markup or AI files are needed.
- Off-site brand mentions correlate most strongly with AI visibility (0.664).
- On-page, the GEO paper shows that adding citations, quotations and statistics raises visibility by about 30-40%, with the biggest gains for lower-ranked pages.

For products, the real entry points are product feeds: Google Merchant Center via the Merchant API or file feeds, the OpenAI product feed (US-only), and the Microsoft and Perplexity merchant programmes. The Content API for Shopping reached its sunset on 2026-08-18.

### Cited Findings
**Google's documentation (VERIFIED)**
- From [Google Search Central, "AI features and your website", updated 2025-12-10](https://developers.google.com/search/docs/appearance/ai-features):
  - "There are no additional requirements to appear in AI Overviews or AI Mode, nor other special optimizations necessary."
  - A page must be indexed and eligible for a snippet.
  - No "machine-readable AI files, AI text files, or special schema.org structured data" are needed.
  - Structured data must match visible text.
  - Merchant Center and Business Profile data should be kept current.
  - AI Mode uses "query fan-out" across subtopics.
  - Controls are `nosnippet`, `data-nosnippet`, `max-snippet` and `noindex`. Google-Extended governs use in other Google AI systems.

**Content API for Shopping sunset (VERIFIED)** — [Google, Content API deprecation and sunset page, updated 2026-09-10](https://developers.google.com/shopping-content/guides/sunset)
- Sunset was 2026-08-18.
- From 2026-09-01, requests without an approved extension intermittently fail with HTTP 410.
- Full shutdown is scheduled for "early 2027", and the timing may change.
- The migration target is Merchant API v1. Extensions do not run past the early-2027 shutdown.
- Users of third-party platforms are told their platform partner handles the migration.
- Feeds sent by manual upload, scheduled fetch or Google Sheets are said to be unaffected — REPORTED: [Productsup](https://www.productsup.com/blog/google-merchant-api-migration-what-changes-before-the-august-2026-deadline-and-how-to-prepare/), [xictron](https://www.xictron.com/en/blog/google-merchant-api-content-api-sunset-2026/). The Google page does not say this.

**Google Universal Commerce Protocol, UCP (VERIFIED)** — [Google Merchant Center Help, "About the Universal Commerce Protocol (UCP) and UCP-powered checkout"](https://support.google.com/merchants/answer/16837055?hl=en) (no date on the page; ©2026)
- UCP is an open standard for agentic commerce, compatible with A2A, AP2 and MCP.
- Checkout runs in AI Mode and Gemini, paid with Google Pay from Google Wallet.
- Eligible products: US, Canada and Australia only. The feature is "available for select merchants at this time", by interest form.
- Merchants need the `native_commerce` (checkout_eligibility) attribute to show a "Buy" button, plus complete Merchant Center data and a Google Pay & Wallet Console account.
- The merchant stays merchant of record. Only FPAN card payments are supported.
- **UK/EU merchants are not eligible per this page.**

**OpenAI product feed (VERIFIED)** — [OpenAI developers, Product Feed spec](https://developers.openai.com/commerce/product-feeds/spec) (undated)
- Formats: JSONL, CSV or TSV.
- Required for discovery: `item_id`, `title`, `description`, `url`, `brand`, `seller_name`, `image_url`, `availability`, `price`.
- Optional review fields: `review_count` and `star_rating` (product), `store_review_count` and `store_star_rating` (seller).
- Raw reviews and Q&A are not part of the feed.
- `is_eligible_search` defaults to true. `is_eligible_checkout` defaults to off. Eligibility "does not guarantee display".
- The standard upload "currently targets the US". Other markets need OpenAI to confirm the countries and currencies.
- Shopify catalogues reach ChatGPT through Shopify Catalog — REPORTED: [alhena.ai](https://alhena.ai/blog/chatgpt-shopping-product-feed-guide/).

**Microsoft and Perplexity (REPORTED)**
- Microsoft announced the Copilot Merchant Program in April 2025, free and by interest form. A 2026 guide says Copilot shopping draws on Microsoft Merchant Center, with return-policy and support settings and a unique Merchant Item ID — [Website Builder Expert](https://www.websitebuilderexpert.com/news/copilot-merchant-program/), [paz.ai, Oct 2026](https://www.paz.ai/guides/ai-assistants-shared-inputs).
- Perplexity Merchant Program launched November 2024 and is free. Answers and product cards are built from crawled pages plus merchant-shared catalog data. US checkout runs through PayPal — [alhena.ai](https://alhena.ai/blog/perplexity-shopping-merchants-setup-guide/). There is no official Microsoft or Perplexity documentation in my sources.

**Structured data: controlled and correlational evidence**
- **Ahrefs controlled test** — REPORTED (secondary opened): [Search Engine Journal, 2026-05-11](https://www.searchenginejournal.com/schema-markup-didnt-move-ai-citations-in-ahrefs-test/574568/)
  - 1,885 pages that added JSON-LD (Aug 2025 to Mar 2026), each matched with 3 control pages. Difference-in-differences, 30 days before and after.
  - Results: AI Overviews -4.6% (small significant decline), AI Mode +2.4% (noise), ChatGPT +2.2% (noise).
  - In the separate 6M-URL correlation, AI-cited pages were about 3x more likely to carry JSON-LD. Ahrefs attributes this to overall site quality.
  - Limits: every treated page already had 100+ AIO citations; schema types were pooled; the 30-day window is short.
- **searchVIU test** — five AI systems ignored JSON-LD, Microdata and RDFa when fetching pages live, and extracted only visible HTML. This was a direct-fetch test and does not cover indexing or training — REPORTED, via the same SEJ article.
- **SE Ranking (correlational)** — 65% of pages cited by AI Mode and 71% of pages cited by ChatGPT carry structured data — REPORTED: [analyzify summary](https://analyzify.com/hub/schema-markup-ai-citations-research).
- **Bing** — Fabrice Canel stated that "schema markup helps Microsoft's LLMs understand your content" — REPORTED, same summary. I could not confirm the date or venue.

**llms.txt (REPORTED)**
- SE Ranking studied about 300,000 domains, of which 10.13% had llms.txt. It found no significant correlation with AI citations, and its XGBoost model became more accurate without the llms.txt variable — [SE Ranking, 2025-11-07](https://seranking.com/blog/llms-txt/), [SEJ](https://www.searchenginejournal.com/llms-txt-shows-no-clear-effect-on-ai-citations-based-on-300k-domains/561542/).
- Trakkr replicated the null result on 37,894 domains (p = 0.81 in one summary) — REPORTED, [topify](https://topify.ai/blog/llms-txt-correlate-ai-citations).
- Google says AI text files are not needed — VERIFIED, Google AI features doc above.

**Brand mentions (VERIFIED)** — [Ahrefs, "AI Overview brand visibility factors (75K brands)", 2025-05-26](https://ahrefs.com/blog/ai-overview-brand-correlation/)
- Spearman correlations with AIO brand mentions:

| Factor | Correlation |
|---|---|
| Branded web mentions | 0.664 |
| Branded anchors | 0.527 |
| Branded search volume | 0.392 |
| Domain Rating | 0.326 |
| Referring domains | 0.295 |
| Branded traffic | 0.274 |
| Backlinks | 0.218 |
| URL rating | 0.18 |
| Number of site pages | about 0.17 |

- Brands in the top quartile for web mentions averaged 169 AIO mentions; the next quartile averaged 14; the bottom half 0-3.
- 26% of brands had zero AIO mentions.
- The analysis is correlational.

**GEO paper (VERIFIED)** — [Aggarwal et al., "GEO: Generative Engine Optimization", arXiv 2311.09735, KDD 2024 (v3 2024-06-28)](https://arxiv.org/html/2311.09735v3)
- GEO-bench: 10,000 queries. Tested on a GPT-3.5 engine using the top 5 Google results, plus Perplexity.ai on a 200-query subset.
- Visibility gains of up to 40%. Cite Sources, Quotation Addition and Statistics Addition gave about +30-40% on position-adjusted word count and +15-30% on subjective impression.
- Fluency and easy-to-understand rewrites gave about +15-30%. "Authoritative" tone gave no significant gain.
- Keyword stuffing scored below baseline, about -10% on Perplexity.
- Gains depend on original rank:

| Method | Rank-1 source | Rank-5 source |
|---|---|---|
| Cite Sources | -30.3% | +115.1% |
| Quotation Addition | -22.9% | +99.7% |
| Statistics Addition | -20.6% | +97.9% |

- Fluency plus statistics was the best pair.
- On Perplexity, quotations gave about +22% and statistics about +37% on subjective impression.

**Retail citation sources (REPORTED, vendor)**
- Yext analysed 6.8M AI citations across ChatGPT, Gemini and Perplexity. 86% came from brand-managed sources (websites and listings). Retail citations were 47.6% first-party websites. Reddit and forums were about 2% once location and intent were applied — [Yext/BusinessWire, 2025-10-09](https://www.businesswire.com/news/home/20251009106549/en/Yext-Research-86-of-AI-Citations-Come-from-Brand-Managed-Sources-Clarifying-How-Marketers-Can-Compete-in-the-AI-Search-Era).

### Inferences
- For a theme that renders JSON-LD server-side, keep the JSON-LD as hygiene: Google requires that it matches visible text, it feeds Merchant Center and rich results, and Bing says its models use it. Do not expect it to earn AI citations on its own. Because live AI fetchers read visible HTML (searchVIU), specifications, prices, stock, delivery and returns terms must also appear as visible server-rendered text, not only in JSON-LD.
- For product discovery, feeds are the gate:
  - Google Merchant Center: migrate to Merchant API v1, or keep WooCommerce scheduled-fetch file feeds, which are reported as unaffected.
  - Microsoft Merchant Center.
  - OpenAI and Perplexity feeds once they open to UK/EU markets.
- Feed fields that carry reviews and ratings (OpenAI `star_rating` / `review_count`) are worth populating with genuine data.
- Off-site brand mentions (0.664) beat links (0.218). Trade press, distributor and association listings, and reviews matter more for AI visibility than on-site volume.
- GEO tactics help lower-ranked pages most (+98-115% at rank 5). That favours smaller storefronts that add sourced statistics and quotations to buying guides and category copy. Do not add llms.txt or keyword stuffing.

### Gaps
- I found no controlled test of Product/Offer markup specifically. The Ahrefs test pooled all schema types.
- I found no primary evidence on whether Merchant Center feed quality (for example GTIN completeness) changes AI Mode product-card selection in the UK.
- The date and status of Google AI Mode shopping features in the UK and EU could not be searched (budget exhausted).
- A claim that Google stopped showing FAQ rich results in May 2026 appeared only in an aggregator ([analyzify](https://analyzify.com/hub/schema-markup-ai-citations-research)) and is unverified.

---

## 4. B2B buyers' use of AI assistants and AI search in purchase research

### Takeaway
By 2026 AI chatbots are the most common starting point and the top shortlist influence for B2B software buyers. 51% start in a chatbot more often than in Google (G2, March 2026), and 63% of tech buyers used AI in their last purchase (TrustRadius, January 2026). Buyers still check the results: they fact-check AI answers and close on demos, trials, reviews and peer networks. The data is mostly global and focused on software and tech. Little covers physical trade or wholesale procurement.

### Cited Findings
**G2 (VERIFIED)** — [G2, "The Answer Economy", 2026-04-15](https://company.g2.com/news/g2-research-the-answer-economy). Survey of 1,076 B2B software buyers, March 2026:
- 51% start research in an AI chatbot more often than in Google, up from 29% in G2's 2025 report.
- 71% use chatbots at some point in research. 61% use AI search alongside Google.
- 53% find chatbot research more productive than search, up from 36% seven months earlier. 41% use Deep Research tools for structured evaluations.
- 85% think more highly of a vendor that a chatbot names.
- 69% chose a different vendor than planned because of a chatbot recommendation. One in three bought from a vendor they had never heard of before.
- AI chatbots are the top shortlist influence, ahead of review sites, analysts and vendor websites.

G2 2026 Buyer Behavior Report (REPORTED, [Demand Gen Report](https://demandgenreport.com/industry-news/news-brief/half-of-b2b-software-buyers-now-start-their-research-with-ai-chatbots-g2/52737), [Kaleigh Moore, 2026-07-29](https://www.kaleighmoore.com/blog/2026/7/29/g2-evaluation-maze-report-findings)):
- Over 80% got software recommendations from chatbots in the last two years.
- Chatbot users bought from their initial shortlist more often: 80% vs 65%.
- ChatGPT accounts for 63% of the AI use.
- Evaluation is now the longest stage for 40% of buyers, against research 36% and decision 22%.
- Shortlist influence: review sites 38%, AI chatbots 37%.
- Sources disagree on survey dates and sample sizes.

**TrustRadius (VERIFIED, via owner HG Insights)** — [TrustRadius 2026 B2B Buying Disconnect Report, 2026-07-15](https://hginsights.com/news/trustradius-2026-b2b-buying-disconnect-report-reveals-ai-has-changed-how-buyers-research-but-not-what-they-trust/). Global survey, January 2026, 1,862 tech buyers and 444 vendors:
- 63% used AI to research their software purchase.
- 94% of AI users fact-check its answers at least some of the time.
- 74% use reviews.
- Analyst reports are used by only 13%, down 63% since 2022.
- 83% shortlisted 3 or fewer products.
- Demos, free trials, prior experience and user reviews are ranked the most influential resources.

**Forrester**
- VERIFIED, [Forrester, "The State of Business Buying, 2026", 2026-01-21](https://www.forrester.com/press-newsroom/forrester-2026-the-state-of-business-buying/):
  - GenAI search is "the starting point" for B2B buyers, but answer engines are "often incomplete or unreliable". Buyers validate through human buying networks.
  - A typical decision involves 13 internal stakeholders plus 9 external influencers.
  - Procurement is a decision-maker in 53% of cycles. Over 60% of buyers trial before buying, rising to 78% for purchases of $10M+.
  - The press release gives no genAI usage percentage.
- REPORTED:
  - 94% of buyers used genAI in their most recent purchase (2026 Buyers' Journey Survey, about 18,000 buyers), up from 89% in 2025 — [abmatic](https://abmatic.ai/blog/how-b2b-buyers-research-vendors-in-ai-search). Not found in the Forrester release.
  - 36% felt more confident because of genAI and 20% less confident (Forrester figure reported by [Digital Commerce 360, 2026-01-22](https://digitalcommerce360.com/2026/01/22/forrester-b2b-buying-ai-2026/)). Another Forrester release puts the less-confident share at 19%.
  - Buying groups double in size when the purchase includes genAI features.

**Others (REPORTED)**
- 6sense: 94% of B2B buyers use LLMs during buying (4,510 buyers with $25K+ purchases) — [gracker.ai compilation](https://gracker.ai/data-and-research-reports/b2b-buyer-procurement-starts-in-chat-window). Primary not found.
- Semrush: only 7% of B2B buyers say brand recognition decides whether they notice a vendor in an AI answer (519 US professionals, Mar-Apr 2026; US-only) — [ppc.land](https://ppc.land/brand-recognition-sways-just-7-of-b2b-ai-buyers-semrush-finds/).
- Responsive: genAI has overtaken search for a quarter of B2B buyers (2025) — [Responsive](https://www.responsive.io/news/buyer-intelligence-2025). Headline only.

### Inferences
- For B2B trade catalogues and SaaS, the sale is largely won or lost at shortlist stage inside a chatbot. A third of buyers bought from a vendor they had not heard of before, which gives smaller catalogues an opening if they are cited.
- Because buyers fact-check answers (94%) and close on reviews, trials and demos, a storefront needs pages that an AI can quote and a human can check: spec sheets, MOQ and lead times, trade terms, certifications, comparison pages, and third-party review profiles.

### Gaps
- No survey isolated physical-goods wholesale or trade procurement, as opposed to software and tech. No UK-only B2B AI-usage figure was found.
- The primary 6sense and Forrester Buyers' Journey survey PDFs were not opened.

---

## 5. Services and local businesses: how AI answers recommend agencies and service providers

### Takeaway
For local and service queries, ChatGPT cites the business's own website most often: 58% of sources overall and 72% on transactional queries. Business mentions come next (27%, with Wikipedia large among them), then directories (15%). Reddit and forums barely appear. Yext's 6.8M-citation study puts brand-managed sources (website plus listings) at 86% of AI citations. Each engine leans differently: Gemini towards websites, ChatGPT towards listings.

### Cited Findings
**BrightLocal (US-only, VERIFIED)** — [BrightLocal, "Uncovering ChatGPT Search Sources", 2024-12-12, data from Nov 2024](https://www.brightlocal.com/research/uncovering-chatgpt-search-sources/). 800 searches, 20 verticals, 20 US cities:
- Source mix: business websites 58%, business mentions 27%, directories 15%, forums 0%.
- Google comparison (BrightLocal's listings study): business websites 47%, mentions 16%.
- By query type: transactional queries had 72% business websites; informational queries had 43%.
- Wikipedia was 39% of business-mention sources.
- Top directories: Three Best Rated 24%, Expertise 18%, Tripadvisor 8%. Yelp, Facebook and Google Maps did not appear as directory sources.
- Directories made up 62% of sources for "best electrician".

**Yext (vendor, REPORTED)** — [BusinessWire, 2025-10-09](https://www.businesswire.com/news/home/20251009106549/en/Yext-Research-86-of-AI-Citations-Come-from-Brand-Managed-Sources-Clarifying-How-Marketers-Can-Compete-in-the-AI-Search-Era). 6.8M citations across ChatGPT, Gemini and Perplexity:
- 86% from brand-managed sources.
- For unbranded objective queries, first-party websites and local pages were about 60% of citations.
- Gemini: websites 52.1%. OpenAI: listings 48.7%. Perplexity diversifies (MapQuest, TripAdvisor).
- Healthcare: listings 52.6%. Food service: reviews and social 13.3%.
- 64% of marketing leaders are unsure how to measure AI search success.

**Consumer behaviour (REPORTED)**
- 45% of consumers use ChatGPT or other genAI tools for local business recommendations (BrightLocal Local Consumer Review Survey 2026) — [BrightLocal local SEO statistics](https://www.brightlocal.com/learn/local-seo/local-seo-statistics/). Not opened.

**Google (VERIFIED)**
- Google advises keeping Business Profile information current for AI features — [AI features doc, 2025-12-10](https://developers.google.com/search/docs/appearance/ai-features).

### Inferences
- A services edition should treat its own server-rendered website as the main AI source. It should carry explicit service, area, price-range, credentials and case-study pages, because transactional local queries cite business websites 72% of the time. Consistent listings on the directories each engine favours matter next.
- Agencies are not covered directly. BrightLocal's verticals are trades and consumer services. The website-first pattern probably carries over, but this is unverified.

### Gaps
- I found no study specific to B2B agencies or professional service providers in AI answers, and no UK/EU local AI-citation study.
- The BrightLocal data is from November 2024, and ChatGPT's source behaviour has likely changed since.

---

## 6. Duplicate content and multiple domains: same product on several same-language domains; canonicals; AI deduplication

### Takeaway
Google clusters near-identical content into one group and shows one representative URL. The group can span different domains. For same-language content on multi-regional sites, Google's guidance is to pick a preferred version and use `rel="canonical"` and `hreflang` together. Redirects and canonicals are strong signals; sitemaps are weak. I found no evidence on how ChatGPT, Perplexity or Copilot deduplicate identical sources. Because Google's AI features are fed from Google's index, Google's canonical choice probably decides which domain is eligible to be cited there (inference).

### Cited Findings
**Google consolidation guidance (VERIFIED)** — [Google Search Central, "How to specify a canonical URL with rel=canonical and other methods", updated 2026-07-10](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
- Redirects and `rel="canonical"` are strong signals. Sitemaps are weak. Combining methods increases the chance that the preferred URL is chosen.
- Google decides which pages are duplicates "based on similarity of content".
- `rel="canonical"` annotations that carry `hreflang`, `lang`, `media` or `type` attributes are ignored for canonicalisation.
- Specify a canonical in the same language. For canonical selection, Google prefers URLs in reciprocal hreflang clusters.

**Multi-regional, same language (VERIFIED)** — [Google Search Central, "Managing multi-regional and multilingual sites", updated 2025-12-10](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites)
- For similar or duplicate same-language content on different URLs, such as example.de/ and example.com/de/, "pick a preferred version" and use both `rel="canonical"` and `hreflang`.
- Locale signals Google uses: ccTLD, hreflang, server location, local address, currency and Business Profile.
- The page does not mention penalties.

**Cross-domain (REPORTED, older guidance)**
- Google introduced cross-domain `rel="canonical"` in December 2009. It recommends a 301 to the preferred domain where possible, and the redirect chain must not be blocked by robots.txt — [Google Search Central blog, 2009-12](https://developers.google.com/search/blog/2009/12/handling-legitimate-cross-domain).
- Duplicate groups can span different sites. Identical .com, .co.uk and .com.au content may be clustered — [Search Engine Land, 2011](https://searchengineland.com/google-webmaster-tools-provides-details-on-duplicate-content-across-domains-99246).
- Google later said cross-domain canonical is not recommended for syndicated news, and that partners should noindex instead — [Search Engine Journal](https://www.searchenginejournal.com/google-issues-statement-about-support-for-cross-domain-canonicals/486255/).

**Google AI features eligibility (VERIFIED)**
- A page must be indexed and snippet-eligible to appear in AIO or AI Mode — [AI features doc, 2025-12-10](https://developers.google.com/search/docs/appearance/ai-features).

### Inferences
- Several same-language storefronts selling the same SKU with the same copy (for example a UK retail edition and a UK reseller edition) are likely to be clustered by Google, with only one URL shown. The others drop out of classic results and, by extension, out of AIO/AI Mode eligibility for that content.
- Options: make each edition's main content materially different by segment (trade pricing, MOQ, B2B terms versus retail copy), or deliberately canonicalise to one preferred edition.
- For genuinely regional twins such as en-GB and en-IE, use a reciprocal hreflang cluster with self-referential canonicals. Google's guidance only addresses same-language multi-regional pages with "pick a preferred version", so test first.
- Merchant Center feeds are separate from web canonicalisation. Feed-level duplication is a different question I did not research.

### Gaps
- **I found no evidence on whether ChatGPT, Perplexity, Copilot or Gemini deduplicate identical content across domains, or which copy they cite.** The search budget ran out before this could be searched.
- I found no Google documentation, current to 2026, that explicitly states cross-domain canonical support for commercial (non-syndication) multi-domain catalogues.

---

## 7. Cross-cutting: forecasts to 2030 and avoid-list (hype or contradicted claims)

### Takeaway
2030 forecasts for agentic or AI-influenced commerce are US-centric and diverge widely because firms define "agentic" differently. The range runs from about $144B by 2029 (checkout inside AI platforms only) to $300-500B by 2030 (agent-influenced, 15-25% of US ecommerce). Several widely repeated predictions and statistics have been contradicted or rest on vendor data.

### Cited Findings
**Forecasts**
- Bain: agentic AI could drive 15-25% of US ecommerce by 2030, or $300-500B. Specification-driven categories (household essentials, commodities) shift first; apparel and travel come later. AI agents influenced about $3B of US Black Friday 2025 sales (via Salesforce) — REPORTED (secondary opened): [Digital Commerce 360, 2025-12-22](https://www.digitalcommerce360.com/2025/12/22/bain-agentic-ai-us-ecommerce-sales-2030/).
- Morgan Stanley: $190-385B of US ecommerce spending by 2030, about 10% of online retail in the base case and up to 20% in the bull case — REPORTED: [Morgan Stanley, "Here Come the Shopping Bots"](https://www.morganstanley.com/insights/articles/agentic-commerce-market-impact-outlook). The fetch timed out, so the figures come from search summaries.
- McKinsey: up to $1T of US B2C orchestrated revenue by 2030 and $3-5T globally — REPORTED: [stellagent summary](https://stellagent.ai/insights/agentic-commerce-market-size-forecast-2030). Primary not opened.
- eMarketer: about $144B by 2029, counting only checkouts completed inside AI platforms — REPORTED, same summary.
- Semrush (vendor): AI search visitors will overtake traditional search visitors by 2028, with economic-value parity by 2027 — REPORTED: [Semrush, 2025-06-09](https://www.semrush.com/blog/ai-search-seo-traffic-study/).
- UK publishers: Google search traffic to leading UK publishers is projected to halve by Q3 2027 (AOP/DJB, July 2026) — REPORTED: [Press Gazette](https://pressgazette.co.uk/comment-analysis/google-search-traffic-to-leading-uk-publishers-set-to-halve-by-q3-2027/).

**Avoid-list**
1. **"Search engine volume will drop 25% by 2026"** — [Gartner press release, 2024-02-19](https://www.gartner.com/en/newsroom/press-releases/2024-02-19-gartner-predicts-search-engine-volume-will-drop-25-percent-by-2026-due-to-ai-chatbots-and-other-virtual-agents) (REPORTED). Current data shows no such collapse. BrightEdge puts AI platforms at about 0.3% of discovery traffic, against 99.7% for traditional search (REPORTED, [BrightEdge](https://seo-blog.brightedge.com/brightedge-ai-pulse)). Google reports AI Mode growth inside Search. Do not use this prediction as a planning premise.
2. **"Schema/JSON-LD gets you cited by AI"** — contradicted by the Ahrefs controlled test (-4.6% / +2.4% / +2.2%; [SEJ, 2026-05-11](https://www.searchenginejournal.com/schema-markup-didnt-move-ai-citations-in-ahrefs-test/574568/)) and by Google ("no special schema.org structured data" needed; VERIFIED). The "3x more likely" correlation reflects site quality.
3. **"Add llms.txt to rank in AI"** — no correlation across about 300k domains ([SE Ranking, 2025-11-07](https://seranking.com/blog/llms-txt/)). Google says AI text files are not needed (VERIFIED).
4. **"AI visitors are worth 4.4x organic"** ([Semrush, 2025-06-09](https://www.semrush.com/blog/ai-search-seo-traffic-study/)) — vendor study based on digital-marketing topics. MarTech, which republished it, is owned by Semrush. Contradicted for ecommerce by Kaiser and Schulze (organic converts about 13% better than ChatGPT; [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5585812)).
5. **"Shoppers will buy inside ChatGPT (Instant Checkout)"** — OpenAI reportedly pulled back in March 2026 after reported conversion under 1%, moving to retailer apps and sites ([Webinterpret](https://webinterpret.com/en/blog/openai-abandons-instant-checkout); REPORTED). Do not plan UK/EU revenue on in-chat checkout. Google UCP checkout is US/CA/AU and select merchants only (VERIFIED).
6. **Single-number "AI Overviews cut clicks by X%" claims** — published estimates range from -34.5% (Ahrefs 2025) and -47.5% (Authoritas, news keywords) to -58% (Ahrefs 2026) and -89% (DMG Media submission to the CMA). Seer shows CTR partly recovering in early 2026 and much lower AIO prevalence on transactional queries (5%). Quote the range and the query type, not one figure.
7. **Rufus "60% more likely to purchase" and "$12B incremental sales"** — Amazon's own figures, using a 7-day attribution window and unaudited ([ppc.land](https://ppc.land/rufus-shows-5-products-not-50-what-brands-must-know-about-amazons-ai-filter/); REPORTED).
8. **"94% of B2B buyers use genAI/LLMs"** — the figure is attributed to both Forrester and 6sense, but I found it in neither primary source. Use the verified G2 (51% start in a chatbot) and TrustRadius (63% used AI) figures instead.
9. **AI referral platform shares** — BrightEdge's ChatGPT 84.7% vs 95.1% and Goodie's B2B panel at 62.6% come from different snapshots and panels. Do not present any one of them as "the" share.

### Inferences
- For UK/EU storefronts, a 2030 plan should assume AI answer surfaces become a major research layer: Google AIO/AI Mode at billions of users, and chatbots as the B2B shortlist engine. Transaction capture inside assistants is US-first and uncertain. The defensible investments are:
  - accurate feeds through Merchant API or file feeds;
  - visible, quotable, sourced on-page facts, the GEO-proven tactics;
  - off-site brand mentions and reviews;
  - clean canonicalisation across editions.

### Gaps
- No 2030 forecast for UK or EU AI-influenced ecommerce was found. All the market-sizing figures are US.
- The Morgan Stanley and McKinsey primary reports were not opened (fetch timeout and search budget exhausted).
