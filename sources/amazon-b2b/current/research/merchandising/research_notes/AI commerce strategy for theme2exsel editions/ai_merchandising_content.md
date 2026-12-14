> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# AI merchandising, personalisation, shopping assistants and generative product content: measured results, costs, failure modes and UK/EU limits (state at 25 October 2026, forecasts to 2030)

Labels used throughout:
- **VERIFIED** means the primary page or paper was opened in this session.
- **REPORTED** means the figure comes from secondary coverage or a search abstract, or the primary returned 403 or timed out.
- **VENDOR CLAIM** means the figure was published by a company that sells the technology, or by the platform about its own product.
- **US-ONLY** means the data covers US traffic or US respondents only.

Research limits:
- The session's shared web-search budget ran out part-way through. Points still open at that moment are listed under Gaps.
- The McKinsey personalisation page timed out twice. The Gartner, NAW, Retail Gazette and Retail TouchPoints pages returned 403, so figures from those pages are labelled REPORTED.
- No client names, site names or internal details were used in any query.

---

## 1. Measured uplift from personalisation and recommendations: credible numbers, separating vendor claims from independent evidence

### Takeaway
Independent field evidence puts incremental merchandising and recommendation gains in the low single digits:
- Typical results are a 2-7% relative lift in sales, click-through or purchase-through when a better algorithm is compared with a sensible baseline.
- Results of +16% to +35% almost always compare against a weak baseline, such as no recommendations, a median layout or default business logic.

The famous headline figures carry methodological problems:
- Amazon's "35% of sales" was never published by Amazon as a measured result.
- McKinsey's "10-15% revenue lift" is a consulting synthesis, not an experiment.
- Vendor case studies (+8.5% to +360%) are self-selected and should not be used as targets.

### Cited Findings

**Independent or peer-reviewed field evidence**

Fang, Yuan, Zhang, Donati and Sarvary (arXiv 2510.12049, v1 dated 31 Oct 2025; also CESifo WP 2026) ran randomised field experiments at an unnamed "leading cross-border online retailer" in 2023-24. **VERIFIED**
- GenAI product descriptions: +2.1% sales (p<0.05; 4,772,937 consumers; five one-week sub-experiments, Dec 2023).
- For products whose original description was under 50 words, the same treatment gave +6.1% (p<0.05).
- Search-query refinement: +2.9% (p<0.05; 1,849,382 consumers).
- Pre-sale chatbot: +16.3% (p<0.01; 44,614 consumers). The chatbot with human escalation gave +25% against no pre-sale service.
- Marketing push messages: +1.6%, not significant.
- GenAI Google ad titles: -4.5%, not significant.
- The gains run mainly through conversion rate, not cart value. Returns and ratings "do not deteriorate". Less-experienced consumers benefit more.
- Annual incremental value is about $4.6-$5 per consumer.
- Source: [arXiv 2510.12049, Fang et al., 2025](https://arxiv.org/html/2510.12049v3); [CESifo WP listing, 2026](https://www.ifo.de/en/cesifo/publications/2026/working-paper/generative-ai-and-sales-productivity-field-experiments-online)

Lo et al., "Page-level Optimization of e-Commerce Item Recommendations" (RecSys 2021; arXiv 12 Aug 2021). **VERIFIED**
- Personalised selection and ordering of recommendation modules on item detail pages, compared with a static configuration.
- CTR +2.48%; purchase-through rate +7.34%.
- The retailer is not named.
- Source: [arXiv 2108.05891, 2021](https://arxiv.org/abs/2108.05891)

Jannach and Jugovac, "Measuring the Business Value of Recommender Systems" (ACM TMIS 10(4), 2019; arXiv v2 Dec 2019) surveyed published field tests. **VERIFIED**
- Booking.com: +4.4% conversion.
- Mobile games: +3.6% sales against no recommendations.
- Online grocery (Lawrence 2001): +1.8% revenue from the recommendation lists.
- Online grocery (Dias 2008): +0.3% direct revenue, with indirect effects up to 26% in one category.
- Online bookstore: removing the recommender cut revenue 17%. The test lasted one week or one month (the paper is inconsistent) and was seasonally confounded.
- DVDs (Lee and Hosanagar 2014): purchase-based collaborative filtering gave a +35% sales lift against no recommendations. The view-based method was not significant.
- VoD: +15.5% estimated.
- eBay (Brovman 2016): CTR +3% but revenue +6%.
- Source: [ar5iv 1908.08328, Jannach & Jugovac, 2019](https://ar5iv.labs.arxiv.org/html/1908.08328)

The same survey lists these measurement caveats. **VERIFIED**
- Cannibalisation: some recommended items would have been bought anyway.
- CTR is "not a true measure of business value".
- Google News click gains "stole" clicks from other parts of the page, so total site clicks did not rise.
- Most field tests had a few hundred to about 1,000 users and no power analysis.
- Netflix found offline experiments were "not … as highly predictive of A/B test outcomes as we would like".
- A presentation-only change (widget position and size) at swissinfo.ch doubled CTR (+100%).
- Source: [ar5iv 1908.08328, 2019](https://ar5iv.labs.arxiv.org/html/1908.08328)

Sun, Yuan, Li, Zhang and Xu, *Management Science* 70(4), 2024, ran a field experiment at Alibaba on about 550-555k users. It switched off personal-data-based homepage recommendations. **REPORTED** (the authors' school press release, CKGSB, 4 Jul 2024)
- Recommended products fell from about 4M to about 280k, and the top 1,000 brands took 90% of slots.
- CTR -75.3%; page views -33.6%; GMV -81.1%; transactions -86%.
- Small and medium sellers: GMV -90%. Leading sellers: GMV -79%.
- Source: [CKGSB, 4 Jul 2024](https://english.ckgsb.edu.cn/new/value-of-personal-data-in-e-commerce-digital-economy/)

Booking.com, "150 Successful ML Models: 6 Lessons" (KDD 2019). **REPORTED** via review
- Model performance is "not strongly correlated" with business performance.
- Offline accuracy gains often fail to move the target business metric.
- Value is measured only through randomised controlled trials.
- Source: [The Morning Paper review, 7 Oct 2019](https://blog.acolyer.org/2019/10/07/150-successful-machine-learning-models/)

**Platform self-reports (not experiments)**

- Netflix: recommendations account for "75% of what people watch". Gomez-Uribe and Hunt (2015) value recommendation and personalisation at more than $1B a year, method "not specified in more detail". **VERIFIED** as cited in [Jannach & Jugovac 2019](https://ar5iv.labs.arxiv.org/html/1908.08328)
- YouTube: 60% of home-screen clicks go to recommendations (Davidson 2010). **VERIFIED** as cited in the same survey.
- Amazon "35% of sales from cross-sales": the survey attributes it to a 2006 CEO statement relayed by online media, with no primary source. **VERIFIED** as cited ([Jannach & Jugovac 2019](https://ar5iv.labs.arxiv.org/html/1908.08328)). Treat as unverified folklore; see Section 7.

**Consulting syntheses**

McKinsey reports a typical 10-15% revenue lift from personalisation, with company-specific results of 5-25%. Outperformers reportedly earn about 40% more revenue from personalisation than average players. **REPORTED**
- The primary pages timed out.
- Secondary sources disagree on which McKinsey piece the 10-15% comes from: the Nov 2021 "Next in Personalization" research or a 2023 article.
- Sources: [Krish TechnoLabs summary](https://www.krishtechnolabs.com/blog/personalization-beyond-first-name-tokens-ep12.md); [Yankee Custom Marketing summary](https://yankeecustommarketing.com/personalization-marketing-tips-to-increase-revenue-yankee-custom-marketing-new-hampshire/); [AliceLabs, 2026](https://alicelabs.ai/en/insights/ai-marketing-personalization)

A separate McKinsey figure (Apr 2024) of a 10-30% lift in **marketing ROI** from AI personalisation at scale is a different metric from revenue lift. **REPORTED**
- Source: [The Starr Conspiracy benchmark page, 2025](https://www.thestarrconspiracy.com/insights/benchmarks/ai-driven-personalization-benchmarks-b2b-2025)

**Vendor case studies (all VENDOR CLAIM, REPORTED)**

- Bloomreach: "+25% revenue per visitor and +15% conversion" for its GenAI search. A customer quote elsewhere gives +8.5% RPV and +23% conversion. Source: [Blue Bolt roundup](https://www.blueboltsolutions.com/ai-powered-ecommerce-search-solutions/); [Bloomreach landing page](https://visit.bloomreach.com/ecommerce-ai-search-new)
- Algolia: "average ROI 382%" and conversion up to +360%. The Al-Futtaim case study reports search revenue +206% and search conversion +41%. A Forrester TEI study commissioned by Algolia found $3.1M NPV over 3 years. Source: [Algolia Al-Futtaim case study PDF](https://www.algolia.com/files/live/sites/www/files/Customer%20stories/EN/CaseStudy_al-futtaim-group.pdf); [Blue Bolt roundup](https://www.blueboltsolutions.com/ai-powered-ecommerce-search-solutions/)
- Constructor: Petco "+13% ecommerce conversions"; a B2B client "+15% B2B revenue per user". Source: [FeaturedCustomers listing](https://www.featuredcustomers.com/vendor/constructorio/case-studies?p=2)

### Inferences
- **Realistic target for the connector:** budget for a +2% to +8% relative lift in slot click-through or purchase-through against a well-chosen static or editorial baseline (for example, the current best-seller-by-Keepa ordering). Reserve +10% or more only for slots that currently have thin content or arbitrary ordering. The Fang result shows +6.1% where descriptions were under 50 words, against +2.1% on average.
- The Alibaba switch-off result (-81% GMV) measures what large-scale personal-data recommendation is worth on a 4M-item marketplace. It does not transfer to a small storefront showing the same slate to every visitor on a cached page.
- Presentation effects (position and size) can match or exceed algorithm effects (+100% at swissinfo). An uplift claim for the bandit is credible only if slot position and layout are held constant or logged as context.
- Because offline and online results diverge, Keepa-based priors should be treated as a starting point that live data must be allowed to overturn, not as a validation of the ranking (Netflix and Booking lessons).

### Gaps
- No independent UK or EU-specific A/B evidence on storefront recommendation uplift was found.
- Salesforce and Dynamic Yield case-study figures were not retrieved before the search budget ran out.
- The McKinsey primary text was not opened, so the 10-15% wording and its year are unconfirmed.

---

## 2. Multi-armed bandits, Thompson sampling and RL in production merchandising: published results, cold start, minimum traffic

### Takeaway
Published production results for bandits are real but modest when measured against a competent baseline:
- About +1.4% CVR against a third-party bandit service, and about +2.5% to +7% in page-level module optimisation.
- Large figures (+16% CVR, +21% conversion, +30% transaction amount) compare against default logic or a median layout, or come from a single placement or week.

Thompson sampling copes with delayed and batched feedback better than UCB. That suits slates redrawn only at each cache rebuild. Cold start is still the main cost, which is the case for informative priors. The traffic needed per arm (thousands to tens of thousands of impressions) is the binding constraint for a small catalogue site.

### Cited Findings

Amazon, Hill, Nassif, Liu, Iyer and Vishwanathan (KDD 2017). **REPORTED** (abstract via search)
- A bandit with hill-climbing for real-time multivariate layout optimisation.
- After one week: +21% conversion against the **median** layout.
- It ran on one message promoting an Amazon service.
- Source: [arXiv 1810.09558](https://arxiv.org/abs/1810.09558v1); [Amazon Science publication page](https://www.amazon.science/publications/an-efficient-bandit-algorithm-for-realtime-multivariate-optimization)

Xiang, West, Wang, Cui and Huang (arXiv, 30 Jul 2021). **VERIFIED**
- A batch-updated bandit built to handle **delayed rewards** on an unnamed e-commerce app homepage.
- Against default logic: +6.13% relative CTR and +16.1% relative CVR.
- Against an external bandit service: +2.9% CTR and +1.4% CVR.
- The study compared epsilon-greedy, Thompson sampling and UCB1.
- Source: [arXiv 2108.01440, 2021](https://arxiv.org/abs/2108.01440)
- In the authors' offline simulations, TS gave the highest total reward, but UCB1 beat TS when the reward distribution was non-stationary. **REPORTED** (search abstract)
- Source: [Papers with Code listing](https://astro.paperswithcode.com/paper/adaptively-optimize-content-recommendation)

Alibaba Taobao, Hu, Da, Zeng, Yu and Xu, RL-to-rank as a search-session MDP (KDD 2018). **REPORTED** (abstract)
- More than 40% transaction-amount growth in simulation and more than 30% in live Taobao, against online learning-to-rank baselines.
- Source: [arXiv 1803.00710](https://arxiv.org/abs/1803.00710v1)

Page-level module optimisation (RecSys 2021): +2.48% CTR and +7.34% purchase-through against a static configuration. **VERIFIED**
- The abstract describes deep neural networks. A search summary said Thompson sampling with Beta posteriors and daily batches, but the abstract does not support that. Treat the "TS" description as unverified.
- Source: [arXiv 2108.05891](https://arxiv.org/abs/2108.05891)

Netflix artwork personalisation runs on online learning and **contextual bandits**. **REPORTED**
- The reward is probability of play, with context from profile, device and time.
- Peak load is above 20M personalised image requests per second.
- Replay-based off-policy evaluation is unbiased only when it accounts for exploration probabilities.
- Attribution is hard because artwork sits on top of the recommender.
- Source: [AMiner, "Artwork Personalization at Netflix"](https://www.aminer.org/pub/5bbacb6117c44aecc4ead40a/artwork-personalization-at-netflix); [Data Council talk](https://www.datacouncil.ai/talks/artwork-personalization-at-netflix)

"Practical Bandits: An Industry Perspective" (WWW 2023 tutorial; authors from Booking.com, Netflix and others, arXiv 2 Feb 2023). **VERIFIED**
- The key design choices are multi-arm against contextual, on-policy against off-policy, and delayed against immediate feedback.
- Industrial platforms with "large action spaces" break existing approaches.
- Source: [arXiv 2302.01223](https://arxiv.org/abs/2302.01223)

Delayed and batched feedback:
- Chapelle and Li (NIPS 2011) recommend TS as a standard baseline. **REPORTED** (abstract; PDF body unreadable). Source: [NeurIPS proceedings](https://papers.nips.cc/paper/2011/hash/e53a0a2978c28872a4505bdb51db06dc-Abstract.html)
- The Neural Thompson Sampling paper ran a reward-delay experiment modelled on Chapelle and Li. It reports that TS "degrades much more gracefully" than UCB as delay grows. **REPORTED**. Source: [arXiv 2010.00827](https://arxiv.org/pdf/2010.00827)
- Kalkanlı and Özgür prove TS keeps its asymptotic performance in batched bandits if batch sizes grow subexponentially. **REPORTED**. Source: [arXiv 2110.00158](https://arxiv.org/pdf/2110.00158)

Cold start, "Speed Up the Cold-Start Learning in Two-Sided Bandits with Many Arms" (*Management Science*). **REPORTED**
- The initial data-collection period is costly when many arms are new.
- It proposes subsampling and low-rank estimation to shrink the candidate set before UCB.
- It was tested on synthetic and music-streaming data, not e-commerce.
- Source: [INFORMS, Management Science](https://pubsonline.informs.org/doi/10.1287/mnsc.2022.03394); [Stanford GSB page](https://www.gsb.stanford.edu/faculty-research/publications/speed-cold-start-learning-two-sided-bandits-many-arms)

Thompson sampling for dynamic pricing in "a major e-commerce system" (arXiv 1802.03050): a 5-week production comparison showed a statistically significant improvement over passive learning. **REPORTED**
- Source: [arXiv 1802.03050](https://arxiv.org/pdf/1802.03050)

Monetate states it has run Bayesian bandits, both context-free and contextual, for e-commerce clients since early 2016. **VENDOR CLAIM, REPORTED**
- Source: [CUNY math club talk abstract, "Two Years of Bayesian Bandits for E-commerce"](https://openlab.citytech.cuny.edu/mathclub/?p=197)

### Inferences

**Fit with cache-redrawn slates.** One posterior draw per slot per cache rebuild, with rewards accumulated between rebuilds, is a delayed and batched bandit. The literature above supports TS over UCB in that regime. Keep batches roughly constant or growing, not shrinking, and record the propensity (the probability each product had of being drawn into each slot) at every rebuild so off-policy evaluation stays possible.

**Minimum traffic.** This is my own calculation using the standard two-proportion sample-size formula; it is not a sourced figure.
- To tell a 2.0% slot CTR from 2.5% (+25% relative) at alpha 0.05 and 80% power needs about 13,800 impressions per arm.
- To estimate a 2% CTR within ±0.5pp (95% CI) needs about 3,000 impressions per arm.
- At a 0.5% purchase rate the numbers rise by roughly 4-5 times.
- So on a site with tens of thousands of monthly slot impressions spread over hundreds of candidates, a bandit optimised on purchases will mostly ride its priors. It needs CTR or add-to-cart as the reward, pooling across slots and pages (hierarchical priors), or a small candidate set per slot.

**Cold-start priors.** Keepa-derived priors (for example Beta(α, β) scaled from a sales-rank-implied demand proxy) are a reasonable cold-start device. Cap the prior's effective sample size (for example α+β of 20 to 50 pseudo-impressions) so live evidence can overturn it within one or two rebuild cycles. This follows from the offline-to-online mismatch documented by Netflix and Booking.

**Non-stationarity.** Seasonality and price changes favour discounted or windowed posteriors, given that UCB1 beat TS under non-stationarity in the Xiang et al. simulations.

**Position bias.** Position bias must be modelled, for example a reward normalised by slot-position CTR, or the bandit will learn slot positions rather than products. The +100% swissinfo layout effect shows the scale.

### Gaps
- Spotify (BaRT), Zalando and Etsy production bandit results were not retrieved; the search budget ran out.
- No published minimum-traffic guideline from a production team was found. The traffic figures above are my own calculation.
- The full Chapelle and Li results (delay tables, posterior reshaping) were not readable from the PDF fetch.

---

## 3. Conversational shopping assistants: Rufus, Shopify, Walmart Sparky, Zalando, Klarna; adoption and conversion of users against non-users

### Takeaway
All assistant metrics are platform self-reports, and none publishes a causal design:
- Amazon puts Rufus at nearly $12B "incremental annualized sales" for 2025 and 300M+ users.
- Walmart says Sparky users have about 35% higher order value (a correlation).
- Zalando reports 6M assistant users.
- Shopify says AI-driven orders tripled.

The only randomised evidence found is the Fang et al. pre-sale chatbot (+16.3% sales; +25% with human escalation). Klarna shows the quality ceiling: it re-hired humans in 2025. AI-referred traffic from external assistants converts better than other traffic in US Adobe data, but that is selection, not uplift.

### Cited Findings

Amazon Q4 2025 results (5 Feb 2026). **VERIFIED, VENDOR CLAIM**
- Rufus "was used by 300 million+ customers… helping deliver nearly $12 billion in incremental annualized sales last year".
- "Buy For Me" lets Rufus purchase from other stores (tens of millions of items).
- Lens usage +45% year on year.
- Alexa+ costs $19.99 a month standalone and is free for Prime.
- Source: [Amazon IR, Q4 2025 release, 5 Feb 2026](https://ir.aboutamazon.com/news-release/news-release-details/2026/Amazon-com-Announces-Fourth-Quarter-Results/default.aspx)

Amazon Q3 2025 call (30 Oct 2025). **REPORTED, VENDOR CLAIM**
- Jassy: Rufus "expected to generate over $10 billion in annual incremental sales".
- 250M active customers in 2025; monthly users +140% year on year; interactions +210% year on year.
- Source: [Fortune, 2 Nov 2025](https://www.fortune.com/2025/11/02/amazon-rufus-ai-shopping-assistant-chatbot-10-billion-sales-monetization); [AOL / Motley Fool transcript](https://www.aol.com/finance/amazon-amzn-q3-2025-earnings-114142905.html)

Rufus users are reportedly 60% or more likely to complete a purchase than non-users. **REPORTED, VENDOR CLAIM, US-ONLY**
- This is selection-biased. ppc.land notes the methodology "involves assumptions about customer behavior and attribution".
- Source: [ppc.land, 7 Feb 2026](https://ppc.land/amazons-ai-shopping-assistant-drove-12-billion-in-sales-for-2025/)

One commentary says Amazon's "incremental" figure uses "downstream impact" with a seven-day attribution window. **REPORTED, single unverified commentary**
- Source: [Antonio Linares Substack](https://antoniolinares.substack.com/p/amazon-following-rufus)

Walmart Sparky, Q4 FY26 call (19 Feb 2026). **VERIFIED, trade press, VENDOR CLAIM, US-ONLY**
- CEO John Furner: Sparky users' order value is "about 35% higher" than non-users'.
- Walmart US CEO David Guggina: "roughly half" of app users have used Sparky.
- No methodology was given; US only.
- Sparky launched June 2025. **REPORTED**
- Source: [Modern Retail, 19 Feb 2026](https://www.modernretail.co/technology/walmart-says-ai-users-build-35-bigger-baskets-than-others/); [Stellagent](https://stellagent.ai/insights/walmart-ai-assistant-spend-35-more)

Zalando FY2025 (reported Mar 2026). **REPORTED, VENDOR CLAIM, EU**
- Zalando Assistant has 6M users, four times a year earlier.
- AI-powered "matchmaking" drove +13% items added to bag.
- AI-generated content is about 90% of marketing materials.
- Group revenue €12.3B (+16.8%); GMV €17.6B (+14.7%); 62M active customers.
- Source: [Retail Gazette, Mar 2026](https://www.retailgazette.co.uk/blog/2026/03/zalando-reports-strong-2025-growth-as-ai-strategy-drives-performance/); [ecommercegermany.com](https://ecommercegermany.com/blog/zalando-results-ai-growth-share-buyback/)
- Q1 2026: "nearly 10 million customers" used the assistant for beauty recommendations. **REPORTED**. Source: [World Footwear](https://www.worldfootwear.com/news/ai-expansion-and-about-you-acquisition-drive-zalandos-first-quarter-growth/11467.html)
- Built on OpenAI technology and launched spring 2023. By Q1 2025, over 1M users with about 4 exchanges per session. **REPORTED**. Source: [Fashionbi](https://www.fashionbi.com/insights/zalando-inside-the-15-billion-platform-s-innovation-and-growth-strategy)

Shopify. **REPORTED, VENDOR CLAIM**
- Q2 2026: revenue $3.6B (+34%); GMV $116B (+32%).
- AI-driven traffic and orders to Shopify stores each tripled year on year.
- Sidekick, the merchant assistant, handled about 34M conversations; daily active merchant usage was ×3.6.
- More than 1B products structured for its agentic catalogue.
- Source: [Retail TouchPoints, 2026](https://www.retailtouchpoints.com/topics/retail-technology/ai-ar-vr/shopify-credits-ai-for-34-revenue-growth-in-q2-2026)
- Q1 2026: AI-search orders about ×13. Sources disagree whether that is year on year or quarter on quarter. Source: [PYMNTS, 2026](https://www.pymnts.com/earnings/2026/ai-drove-orders-shopify-up-13-times-q1); [Stellagent](https://stellagent.ai/insights/shopify-q1-2026-ai-orders-13x-chatgpt-claude-mcp)

Klarna. **REPORTED**
- Its AI assistant handled about 2.3M conversations (about 75% of chats, 35+ languages) by Feb 2024.
- In May 2025 the CEO told Bloomberg Klarna was hiring humans again because AI service was cheaper but lower quality. Headcount had fallen about 22% to 3,500.
- Source: [Tech.co](https://tech.co/news/klarna-reverses-ai-overhaul); [Entrepreneur, May 2025](https://www.entrepreneur.com/business-news/klarna-ceo-reverses-course-by-hiring-more-humans-not-ai/491396); [Silicon Canals](https://siliconcanals.com/klarna-u-turns-on-ai-rehires-humans/)

Randomised evidence: a GenAI pre-sale chatbot gave +16.3% sales (p<0.01, 44,614 consumers), and GenAI plus human escalation gave +25% against no pre-sale service. **VERIFIED**
- Source: [arXiv 2510.12049](https://arxiv.org/html/2510.12049v3)

AI-referred traffic (Adobe, holiday 2025, Nov-Dec). **REPORTED, vendor-measured, US-ONLY**
- Visits from generative-AI sources to US retail sites rose about 693% year on year (Nov +769%, Dec +673%).
- Those visits converted 31% better than other traffic, a gap double that of 2024.
- AI revenue per visit +254%; AI visitors spent 45% more time and viewed 13% more pages.
- US online holiday sales were $257.8B (+6.8%).
- Source: [Digital Commerce 360, 13 Jan 2026](https://www.digitalcommerce360.com/2026/01/13/generative-ai-online-holiday-shopping-traffic-2025/amp/); [Adobe blog, 17 Mar 2025 (+1,200% earlier wave)](https://blog.adobe.com/en/publish/2025/03/17/adobe-analytics-traffic-to-us-retail-websites-from-generative-ai-sources-jumps-1200-percent)

Rufus surfaces a short list ("5 products not 50"), which concentrates exposure. **REPORTED**
- Source: [ppc.land](https://ppc.land/rufus-shows-5-products-not-50-what-brands-must-know-about-amazons-ai-filter/)

### Inferences
- "Users vs non-users" conversion gaps (Amazon +60%, Walmart +35% AOV) are not uplift. Engaged, high-intent shoppers self-select into assistants. The connector should not adopt these as targets.
- The only causal estimate (+16% to +25% from a pre-sale chatbot) comes from a cross-border retailer whose buyers face product-information and language barriers. An on-site assistant is worth testing where questions block purchase, for example compatibility and delivery. But it would add a third-party or runtime script, which the theme currently forbids, and it triggers the AI Act chatbot disclosure (Section 6).
- External assistants (ChatGPT, Perplexity, Rufus-style agents) are a fast-growing referral channel. For a cached WordPress site, clean, accurate, machine-readable product data (structured data, feeds) is probably higher-return than an on-site assistant. Gartner's "machine-readable products" point in Section 5 supports this.

### Gaps
- No UK or EU-specific assistant adoption or conversion data was found, apart from Zalando's user counts.
- No independent audit of Rufus's incremental-sales method was found. A claim that "independent research shows Rufus favours Amazon own brands" appeared in commentary but was not traced to a primary study.
- The Shopify Shop app assistant and Sidekick have no conversion data. Primary Shopify filings were not opened.

---

## 4. Generative product content: adoption, measured effect on conversion and SEO, cost per SKU, error rates, platform rules, image generation

### Takeaway
Adoption is high and the measured sales effect is real but small:
- Product descriptions: +2.1% on average, +6.1% where the original text was thin.
- Machine translation: +10.9% to +17.5% cross-border trade in eBay's case.
- AI ad titles: no gain.

Token cost per SKU is now fractions of a cent, so the binding costs are human review and error risk. Unreviewed LLM refusal text has appeared in public listings. Google's rules allow AI content but penalise scaled low-value pages, and they require IPTC labelling of AI-generated product images in Merchant Center.

### Cited Findings

**Effects**

- GenAI product descriptions: +2.1% sales (p<0.05; 4.77M consumers), and +6.1% (p<0.05) for products with under 50 words of original text. Returns and ratings did not worsen. **VERIFIED**. Source: [arXiv 2510.12049, Oct 2025](https://arxiv.org/html/2510.12049v3)
- GenAI Google ad titles: -4.5%, not significant (1.24M products, 12 days, Jan 2024). **VERIFIED**. Source: [arXiv 2510.12049](https://arxiv.org/html/2510.12049v3)
- Machine translation on eBay (Brynjolfsson, Hui and Liu, *Management Science* 65(12):5449-60, 2019), two figures that should not be conflated. **REPORTED**
  - The NBER abstract reports exports +17.5% after eBay's MT launch.
  - University coverage reports a +10.9% increase in trade between country pairs on eBay from a moderate translation-quality improvement.
  - MT raised acceptable Spanish titles from 82% to 90%.
  - Source: [NBER w24917](https://www.nber.org/papers/24917); [WashU Source, May 2019](https://source.washu.edu/2019/05/machine-learning-reduces-language-barriers-in-global-trade-research-shows/)
- Zalando: AI-generated content is about 90% of marketing materials. **REPORTED, VENDOR CLAIM**. Source: [Retail Gazette, Mar 2026](https://www.retailgazette.co.uk/blog/2026/03/zalando-reports-strong-2025-growth-as-ai-strategy-drives-performance/)

**Adoption**

- Amazon: more than 100,000 selling partners had used one or more of its GenAI listing tools, and sellers accept suggested attributes "nearly 80% of the time" with minimal edits. Amazon also launched listing creation from a seller's website URL (US first). Amazon "always encourage[s] sellers to review our generated product details". **VERIFIED, VENDOR CLAIM, page undated (2024)**. Source: [About Amazon](https://www.aboutamazon.com/news/innovation-at-amazon/amazon-generative-ai-powered-product-listings)
- By June 2024, over 200,000 sellers had used Amazon's GenAI listing tools, over 30,000 of them in the EU. **REPORTED**. Source: [EcommerceBytes, 22 Jun 2024](https://www.ecommercebytes.com/2024/06/22/over-200000-amazon-sellers-have-used-gen-ai-listing-tools/)
- NVIDIA "State of AI in Retail and CPG" (fieldwork Sep-Nov 2024, published about Jan 2025). **REPORTED, VENDOR CLAIM (vendor-run survey), global**
  - Over 80% of retailers are using or piloting GenAI.
  - Content generation for marketing is the top use case at 60%; personalised marketing is 42%.
  - 93% plan to increase GenAI spend.
  - Source: [NVIDIA blog, 10 Jan 2025](https://blogs.nvidia.com/blog/2025/01/10/ai-in-retail-cpg-survey-2025/)

**Failure modes**

- Jan 2024: Amazon listings appeared whose product titles were OpenAI refusal messages, for example "I cannot fulfill this request… OpenAI use policy". They were also seen on eBay. Amazon removed them and said it was "enhancing our systems". **REPORTED**. Source: [ChannelX, Jan 2024](https://channelx.world/2024/01/sorry-i-cannot-fulfill-this-request-as-it-goes-against-openais-use-case-policy/); [AI Incident Database report 3546](https://incidentdatabase.ai/reports/3546)
- Google: "generative models don't retrieve facts, but predict a likely sequence of words", so publishers should "manually factcheck and review" AI content, including titles, meta descriptions, structured data and alt text. **VERIFIED, page updated 1 Oct 2026**. Source: [Google Search Central, "Using generative AI content"](https://developers.google.com/search/docs/fundamentals/using-gen-ai-content)

**Platform rules**

Google Search Central, VERIFIED, updated 1 Oct 2026:
- Generating "many pages without adding value for users may violate" the scaled content abuse policy.
- AI-generated product data such as titles and descriptions must be kept separate and labelled as AI-generated under Merchant Center policies.
- Source: [Google Search Central](https://developers.google.com/search/docs/fundamentals/using-gen-ai-content)

Google Merchant Center, VERIFIED:
- "All AI-generated images must contain the IPTC DigitalSourceType trainedAlgorithmicMedia tag", and merchants must not strip it.
- This applies to image_link, additional_image_link and lifestyle_image_link.
- Source: [Google Merchant Center Help 14572008](https://support.google.com/merchants/answer/14572008); [Search Engine Land, Feb 2024](https://searchengineland.com/google-wants-you-to-label-ai-generated-images-used-in-merchant-center-437645)

Manual actions for scaled content abuse were reportedly issued from about June 2025. **REPORTED, unverified**
- Source: [ppc.land](https://ppc.land/scaled-content-abuse/)

**Cost per SKU (VERIFIED prices; the workload is my own illustrative assumption)**

Anthropic list prices per million tokens:
- Claude Haiku 5.5: $0.10 input / $0.50 output.
- Claude Sonnet 5.5: $2 input / $10 output.
- Batch API: 50% discount on both.
- Source: [Anthropic pricing docs, accessed 25 Oct 2026](https://platform.claude.com/docs/en/about-claude/pricing)

### Inferences

**Cost per SKU.** Assume about 2,000 input tokens (attributes, specifications, style guide) and about 600 output tokens per description.
- Sonnet 5.5: about $0.010 per SKU, or about $0.005 with Batch.
- Haiku 5.5: about $0.0005 per SKU.
- 10,000 SKUs × 6 languages on Sonnet Batch: about $300.
- So model spend is negligible, and the budget lines are human fact-checking, image rights and verification, and regression tests (refusal-string and placeholder detectors, attribute-consistency checks against the source data).

**Where to point GenAI content.** The best measured return is on SKUs with thin descriptions (+6.1%) and on cross-language listings (MT: +10.9% to +17.5%). Ad and title rewrites showed nothing.

**AI-generated product images.** These carry the strongest regulatory and trust exposure:
- Merchant Center labelling (IPTC).
- Possible AI Act deep-fake disclosure if they "resemble existing… objects" and "falsely appear… authentic" (Section 6).
- UK consumer-law misdescription risk.

Use AI for background or lifestyle variants of real photos, with IPTC metadata kept, rather than synthesising the product itself.

### Gaps
- No independent study of LLM hallucination or error rates in product-attribute generation was retrieved; the search budget ran out. Amazon's "about 80% acceptance" is the only proxy found.
- No independent measurement of the SEO (organic traffic) effect of AI-written product descriptions was found.
- Amazon's own seller-policy text on AI-generated main images was not retrieved.
- No source was found for human copywriter or reviewer cost per SKU.

---

## 5. B2B: AI in distributor and wholesaler merchandising, quote automation, pricing; adoption numbers

### Takeaway
B2B adoption is broad but shallow:
- About one in five B2B firms had implemented GenAI in 2024 (McKinsey B2B Pulse).
- Distributors moved from 47% doing "nothing" to 25% in a year, but only about 16% have achieved measurable results against 73% expecting them (NAW/MDM 2026).
- Pricing is the top AI priority for 27% of distributors, and fully automated quoting is still a minority (about 37%).

Gartner forecasts 90% of B2B buying will be AI-agent-intermediated by 2028 (over $15T). That is a forecast, not evidence.

### Cited Findings

McKinsey B2B Pulse 2024 (9th edition). **REPORTED**
- 3,942 B2B decision makers in the US and 12 other countries.
- About 19% had implemented GenAI in buying and selling, rising to 57% among firms already seeing GenAI-driven sales gains.
- Source: [Digital Commerce 360, 13 Sep 2024](https://www.digitalcommerce360.com/2024/09/13/how-b2b-companies-are-getting-excited-by-ai/); [McKinsey, "Unlocking profitable B2B growth through gen AI"](https://www.mckinsey.com/mx/our-insights/unlocking-profitable-b2b-growth-through-gen-ai)

McKinsey B2B Pulse 2026 (10th edition, about 4,000 respondents, 13 countries). **REPORTED**
- Share-gaining firms focus more on one-to-one personalisation, broader GenAI use and tighter account-based-marketing governance.
- Source: [eCommerceNews, 2026](https://e-commerce.news/story/mckinsey-flags-widening-b2b-gap-as-ai-lifts-leaders); [Marketing Week](https://www.marketingweek.com/b2b-gen-ai-grow-market-share/)

Modern Distribution Management (MDM) 2025 benchmarking: distributors that had "done nothing yet" with AI fell from 47.1% (2024) to 25.0% (2025). **REPORTED**
- Source: [MDM, "From Hype to Adoption"](https://www.mdm.com/company_article/from-hype-to-adoption-benchmarking-3-years-of-ai-progress-in-distribution/)

NAW/MDM "In Pursuit of Value" (Apr 2026, 426 leaders). **REPORTED**
- 73% expected measurable AI results; 16% achieved them.
- Pricing is the number-one AI priority for 27%.
- About 70% of successful adopters used external tools, often AI features in their ERP or CRM.
- Source: [MDM / NAW](https://www.mdm.com/in-pursuit-of-value-where-400-distributors-are-investing-in-ai-today/)

MDM commentary. **REPORTED**
- 46% of distributors are exploring dynamic pricing.
- Of 62 sub-$100M distributors describing AI initiatives (Jul 2025), only one mentioned pricing.
- Source: [MDM](https://www.mdm.com/?p=397250)

Distribution Strategy Group (Dec 2025, 233 executives): 63% piloting or exploring AI; 27% implementing at scale. **REPORTED**
- Source: [Credit Key blog summary](https://blog.creditkey.com/ai-and-automations-a-growing-opportunity-for-the-wholesale-distribution-industry); [Distribution Strategy, Sep 2026](https://distributionstrategy.com/2026/09/nearly-half-of-distributors-use-ai-for-sales-but-many-still-dont-track-key-metrics/)

Phocas 2026: 49% of distribution sales professionals use AI for sales, and 29% plan to within six months. **REPORTED, VENDOR CLAIM**
- Source: [Distribution Strategy, Sep 2026](https://distributionstrategy.com/2026/09/nearly-half-of-distributors-use-ai-for-sales-but-many-still-dont-track-key-metrics/)

TrendCandy (Jul 2025, US manufacturers, wholesalers and distributors with 100+ employees). **REPORTED, VENDOR CLAIM, US-ONLY**
- 60% adopting AI-driven pricing tools.
- 54% plan digital commerce and configure-price-quote (CPQ) platforms.
- 37% have fully automated quoting.
- Source: [Digital Commerce 360](https://www.digitalcommerce360.com/?p=1345295)

Gartner Top Strategic Predictions 2026 (press release 21 Oct 2025). **REPORTED** (primary 403; quoted consistently by Gartner's article page and secondary sources)
- "By 2028, 90% of B2B buying will be AI agent intermediated, pushing over $15 trillion of B2B spend through AI agent exchanges."
- Gartner adds that products "will need to be machine-readable".
- Source: [Gartner press release, 21 Oct 2025](https://gartner.com/en/newsroom/press-releases/2025-10-21-gartner-unveils-top-predictions-for-it-organizations-and-users-in-2026-and-beyond); [Gartner, Strategic Predictions 2026](https://www.gartner.com/en/articles/strategic-predictions-for-2026); [Digital Commerce 360, 28 Nov 2025](https://www.digitalcommerce360.com/2025/11/28/gartner-ai-agents-15-trillion-in-b2b-purchases-by-2028/)

McKinsey on agentic commerce (B2C context, forecast to 2030). **REPORTED**
- Up to $1T orchestrated US B2C retail revenue by 2030, and $3-5T globally.
- The US figure is attributed to a McKinsey/ICSC report of 27 Apr 2026 (3,004 US consumers).
- It includes human purchases guided by AI, not only agent checkouts.
- Source: [Digital Commerce 360, 20 Oct 2025](https://www.digitalcommerce360.com/2025/10/20/mckinsey-forecast-5-trillion-agentic-commerce-sales-2030/); [Stellagent](https://stellagent.ai/insights/us-agentic-commerce-1-trillion-2030-forecast)

### Inferences
- For a B2B edition of the connector, the evidence favours buying AI features embedded in existing ERP or CRM tools over custom builds (about 70% of successful adopters did so).
- The adoption-to-results gap (73% against 16%) argues for one measurable use case with a holdout, rather than broad rollout.
- The B2B AI value claim is mainly about machine-readable catalogue, price and stock data for buyer-side agents, not on-page merchandising. Slot-level bandits matter less in B2B, where buyers search and reorder rather than browse.

### Gaps
- No UK or EU-specific distributor AI adoption survey was found. NAW, MDM and TrendCandy are US-centred; the B2B Pulse is multi-country.
- No independent measurement of AI pricing or quote-automation margin uplift was found; vendor pricing-software claims were not retrieved.
- The Gartner primary returned 403. The wording is taken from Gartner's own article page as quoted, and is consistent across sources.

---

## 6. Regulation: EU AI Act Article 50 and the Digital Omnibus, UK DMCC Act and CMA enforcement, EU price-reduction rules, GDPR/ePrivacy and ICO consent rules, DSA recommender transparency

### Takeaway
**EU AI Act.** Article 50 transparency duties apply from 2 August 2026:
- Chatbot disclosure (50(1)).
- Deep-fake disclosure by deployers (50(4)).
- Machine-readable marking (50(2)), where systems already on the market get a grace period to 2 December 2026 under the AI Digital Omnibus, Regulation (EU) 2026/1744, in force 27 July 2026.

**UK CMA.** Since April 2025 the CMA has fined directly under the DMCC Act (up to 10% of global turnover). Its focus is drip pricing, fake reviews and online choice architecture: £4.2M against the AA in April 2026 and £720k against Marks Electrical in June 2026.

**EU price reductions.** These must be measured against the lowest price in the prior 30 days (CJEU C-330/23, Sept 2024).

**UK cookies and analytics.** The UK now has a narrow statistical-analytics consent exception (ICO final guidance, 29 April 2026). The EU's equivalent is still a proposal.

**DSA.** Article 27 recommender transparency binds "online platforms" only, not single-merchant shops, and micro and small platforms are exempt.

### Cited Findings

**EU AI Act**

Article 50, as reproduced by artificialintelligenceact.eu. **VERIFIED** (unofficial consolidated text)
- 50(1): providers of systems that interact with people must design them so people "are informed that they are interacting with an AI system", unless that is obvious.
- 50(2): providers of systems generating synthetic audio, image, video or text must ensure outputs are "marked in a machine-readable format and detectable as artificially generated". Standard-editing and assistive uses are exempt.
- 50(4): deployers of deep fakes must "disclose that the content has been artificially generated or manipulated". AI-generated **text** needs disclosure only when "published with the purpose of informing the public on matters of public interest", and not if it is under human review or editorial responsibility.
- 50(5): the information must be given "at the latest at the time of the first interaction or exposure".
- Deep fake (Art. 3(60)): "AI-generated or manipulated image, audio or video content that resembles existing persons, objects, places, entities or events and would falsely appear to a person to be authentic or truthful".
- Source: [artificialintelligenceact.eu, Article 50](https://artificialintelligenceact.eu/article/50/)

AI Digital Omnibus, Regulation (EU) 2026/1744. **REPORTED** (law-firm commentary opened, Cooley)
- Published in the Official Journal on 24 Jul 2026; in force 27 Jul 2026.
- The core Article 50 duties keep 2 Aug 2026.
- 50(2) marking for systems placed on the market before 2 Aug 2026 moves to 2 Dec 2026.
- High-risk Annex III moves to 2 Dec 2027 and Annex I to 2 Aug 2028.
- Article 4 AI-literacy duty softened to member states and the Commission "support[ing] and facilitat[ing]".
- SME relief extended to small mid-caps.
- Source: [Cooley, 2026](https://cdp.cooley.com/digital-ai-omnibus-delays-key-deadlines-introduces-new-rules/); [Cuatrecasas](https://www.cuatrecasas.com/en/spain/intellectual-property/art/digital-omnibus-ai-has-been-published); [ERTICO](https://ertico.com/digital-omnibus-on-ai-enters-into-force)

The Commission published a voluntary Code of Practice on transparency of AI-generated content in June 2026. **REPORTED**
- Source: [McCann FitzGerald](https://www.mccannfitzgerald.com/knowledge/technology-and-innovation/one-month-to-go-eu-ai-act-transparency-compliance); [Dastra](https://www.dastra.eu/en/blog/ai-act-transparency-rules-what-changes-august-2-2026/60164)

Article 50 breaches reportedly carry fines up to €15M or 3% of worldwide turnover. **REPORTED**, not checked against Article 99 text.
- Source: [Scytale](https://scytale.ai/resources/eu-ai-act-updates/)

**UK DMCC Act and CMA**

CMA powers under the DMCC Act (direct enforcement since 6 Apr 2025), per Arnold & Porter, 22 Jun 2026. **VERIFIED** (law firm, opened)
- Substantive breaches: up to £300,000 or 10% of global annual turnover, whichever is higher. Information-request failures: up to 1%.
- In the first 14 months: 400 businesses reviewed across 19 sectors; 157 advisory or warning letters; 46 information notices; 14 businesses under investigation.
- AA Driving School: £4.2M (Apr 2026), for omitting a mandatory £3 booking fee from the headline price. 40% settlement discount; more than £760k refunds to about 80,000 learners.
- Marks Electrical: £720k (18 Jun 2026), for default opt-ins to paid extras; about £600k refunds.
- £473k procedural fine for an information-notice failure.
- Fake-review investigations opened Mar 2026 into Autotrader, Feefo, Dignity, Just Eat and Pasta Evangelists, after 54 warning letters in Jul 2025.
- Drip-pricing cases opened Nov 2025 (StubHub, viagogo, Gold's Gym, BSM) and Ryanair on 10 Jun 2026; 100 drip-pricing warning letters.
- Wayfair and Appliances Direct investigated (Nov 2025) over time-limited sales and default opt-ins.
- Year 2 themes include disclosure and governance of AI-assisted customer interactions. Subscription rules are expected in spring 2027.
- Source: [Arnold & Porter, 22 Jun 2026](https://www.arnoldporter.com/en/perspectives/advisories/2026/06/moving-at-pace-the-cmas-use-of-new-uk-consumer-protection-powers-and-what-to-expect-in-year-2)

First-year totals differ by cut-off. **REPORTED**
- To April 2026: fines £4.7M and refunds £760k.
- Including June 2026: fines approaching £6M and refunds over £1.3M.
- Source: [Gordons LLP](https://www.gordonsllp.com/timeline/cma-reflects-on-its-launch-of-direct-consumer-enforcement-under-the-dmcc-act/); [Mayer Brown, 3 Aug 2026](https://www.mayerbrown.com/en/insights/publications/2026/08/were-just-getting-started-the-cmas-new-consumer-enforcement-powers-in-action)
- The first DMCC procedural fine was Euro Car Parks: about £473-500k, dated Dec 2025 or Feb 2026 depending on source. **REPORTED**. Source: [Ashurst](https://www.ashurst.com/en/insights/lessons-from-the-first-year-of-the-new-consumer-enforcement-regime/)

**EU price-reduction rule**

CJEU Case C-330/23 Aldi Süd (26 Sep 2024), on Article 6a of Directive 98/6/EC as inserted by the Omnibus Directive (EU) 2019/2161.
- A price reduction announced in an advertisement must be calculated from the lowest price applied in the 30 days or more before the reduction.
- Showing the 30-day low separately does not cure a headline reduction calculated from a higher reference price.
- In the case, a €1.69 "previous" price had been used for bananas whose 30-day low was €1.29.
- The CJEU press-release title is **VERIFIED** from the curia PDF metadata: "price reduction announced in an advertisement must be calculated on the basis of the lowest price in the last 30 days". Holding details are **REPORTED** from law firms.
- Source: [CJEU press release PDF, Sep 2024](https://curia.europa.eu/jcms/upload/docs/application/pdf/2024-09/cp240152en.pdf); [Noerr](https://www.noerr.com/en/insights/impact-of-the-cjeu-ruling-on-discount-advertising-in-europe-what-it-means-for-businesses); [White & Case](https://whitecase.com/insight-alert/new-ecj-judgement-price-indication-directive-implications-online-retailers-and)

**Cookies, analytics and personalisation consent**

UK ICO final "storage and access technologies" guidance. **VERIFIED**
- First published 20 Dec 2024; finalised 29 Apr 2026.
- Consent exceptions listed: communication, strictly necessary, **statistical purposes**, appearance, emergency assistance.
- Source: [ICO guidance](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/)

Conditions on the statistical exception under DUAA Schedule A1 to PECR. **REPORTED**
- "Sole purpose" of statistics about service use "with a view to improving it".
- Clear information and a "simple and free" means to object are required.
- The ICO reads it strictly: no secondary use for advertising or profiling.
- Source: [Hunton](https://www.hunton.com/privacy-and-cybersecurity-law-blog/uk-ico-publishes-guidance-on-storage-and-access-technologies); [Osborne Clarke](https://marketinglaw.osborneclarke.com/advertising-regulation/new-exceptions-explained-in-ico-final-guidance-on-storage-and-access-technologies-could-online-advertising-be-next/); [Privado](https://www.privado.ai/post/uk-ico-finalizes-tracking-technologies-guidance-to-focus-enforcement-on-advertising-related-cookies)

PECR penalties are now up to £17.5M or 4% of global turnover under DUAA. **REPORTED**
- Source: [Usercentrics](https://usercentrics.com/knowledge-hub/data-use-and-access-act-2025-duaa-compliance/); [Privado](https://www.privado.ai/post/uk-ico-finalizes-tracking-technologies-guidance-to-focus-enforcement-on-advertising-related-cookies)

DUAA commencement dates conflict across sources. **REPORTED**
- Commencement No. 1 on 20 Aug 2025.
- The bulk of Part 5 on 5 Feb 2026.
- The complaints regime and the remainder on 19 Jun 2026.
- Source: [Kennedys, 2026](https://www.kennedyslaw.com/en/thought-leadership/article/2026/the-data-use-and-access-act-2025-commencement-dates-and-planned-guidance-for-2026); [Wiggin](https://www.wiggin.co.uk/insight/key-provisions-of-the-data-use-and-access-act-2025-come-into-force/)

EU Digital Omnibus on GDPR and ePrivacy: proposed Nov 2025 and **not adopted** as of late Oct 2026. **REPORTED**
- The proposal would move cookie rules into GDPR Arts 88a and 88b, with an audience-measurement exemption and a six-month bar on re-asking.
- The Council texts of 18 Jun and 3 Sep 2026 are reported inconsistently on whether Art. 88a survives.
- Source: [ppc.land](https://ppc.land/digital-omnibus/); [makeinfluence](https://www.makeinfluence.com/en/academy/eu-digital-omnibus-cookie-and-gdpr-changes-for-influencer-tracking); [Osborne Clarke](https://www.osborneclarke.com/insights/digital-omnibus-reshapes-eu-cookie-rules-leaves-banner-fatigue-largely-intact)

EDPB Guidelines 2/2019 on Art. 6(1)(b) contractual necessity for online services, final version adopted 16 Oct 2019. **VERIFIED date only**; the substantive conclusions on personalisation were not extracted.
- Source: [EDPB](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-22019-processing-personal-data-under-article-61b_en)

**EU Digital Services Act**

DSA texts, as reproduced by Springlex from OJ L 277. **VERIFIED**
- Art. 27(1): online platforms using recommender systems must set out "the main parameters used in their recommender systems" in their T&Cs. These include "the criteria which are most significant" and "the reasons for the relative importance of those parameters".
- Art. 27(3): where several ordering options exist, a selection functionality must be "directly and easily accessible".
- Art. 3(i): an "online platform" is a hosting service that "stores and disseminates information to the public" at a recipient's request.
- Art. 3(s): a "recommender system" includes "determining the relative order or prominence of information displayed".
- Art. 19: Section 3, which contains Art. 27, "shall not apply to providers of online platforms that qualify as micro or small enterprises", unless designated a very large online platform.
- Source: [Springlex, DSA Art. 27](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-27/); [Art. 3](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-3/); [Art. 19](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-19/)

Art. 38: very large platforms must offer at least one recommender option "not based on profiling". **REPORTED** (statute quoted in search)
- Source: [Springlex, DSA Art. 38](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-38/)

**EU Digital Fairness Act**

Draft expected 11 Nov 2026. It targets dark patterns, "unfair personalisation", drip pricing, subscription traps and influencer marketing. It is unlikely to apply before late 2028. **REPORTED**
- Source: [CMS](https://cms.law/en/aut/legal-updates/inside-the-eu-s-planned-digital-fairness-act-digital-design-subscription-traps-and-influencer-marketing); [PrivacyLaws](https://www.privacylaws.com/news/eu-proposal-on-digital-fairness-act-expected-by-the-end-of-2026/)

### Inferences

**AI Act and AI-written product descriptions.** AI-written descriptions on a shop are commercial, not "matters of public interest", so 50(4) text disclosure most likely does not apply. Machine-readable marking (50(2)) falls on the model provider. These are my reading, not legal advice.

**AI Act and AI-generated product images.** These could meet the deep-fake definition (they resemble existing objects and could appear authentic). That triggers a deployer disclosure duty from 2 Aug 2026, on top of Google's IPTC rule.

**AI Act and on-site chat.** Any on-site chatbot must declare that it is AI at first interaction.

**DSA.** A single-merchant shop selling its own stock does not "disseminate information to the public at the request of a recipient", so it is not an online platform and Art. 27 likely does not apply. Even if it hosted user content, the micro and small exemption (Art. 19) would apply. That changes if third-party sellers or user reviews are hosted at scale.

**Privacy and cached slates.** The same slate for every visitor, drawn from aggregate signals, is not profiling-based personalisation. That greatly lowers GDPR exposure.

**Reward data collection.** If clicks are counted server-side (for example via redirect logs) with no cookie or device storage, PECR/ePrivacy consent is not engaged. If client-side analytics are used, the UK statistical exception may cover aggregate slot-performance measurement, but not per-visitor profiling, and the EU still requires consent. This should be confirmed with counsel.

**Theme constraints and regulatory risk.** The theme's ban on rank, bestseller and deal labels, ratings and third-party scripts removes the main UK and EU enforcement vectors seen so far:
- Fake or misleading reviews (CMA cases, March 2026).
- Strike-through reference prices (C-330/23).
- Countdown and urgency choice architecture (Wayfair and Appliances Direct investigations).
- Third-party tracking consent.

**Bandit implication.** Bandit-chosen slots must not be described as "bestsellers" or "most popular" unless that is literally true. An unsupported popularity claim would be a misleading commercial practice under the DMCC Act. The current theme rule already enforces this.

### Gaps
- The official Official Journal text of Regulation (EU) 2026/1744 and the Article 99 penalty text were not opened.
- The CMA's own gov.uk pages and its unfair commercial practices guidance (CMA207), including reference-pricing guidance, were not retrieved. The UK has no codified 30-day prior-price rule that was confirmed in this session.
- The EDPB's substantive position on content personalisation under contractual necessity was not extracted.
- The exact commencement instrument for the UK PECR exceptions was not confirmed.

---

## 7. Avoid-list: hype, unverifiable or contradicted claims not to use as targets

### Takeaway
Several widely repeated AI-commerce numbers are unverified, measured against weak baselines, selection-biased or out of date. A strategy should cite them, if at all, only with these caveats.

### Cited Findings
- **"35% of Amazon's revenue comes from recommendations."** It traces to a 2006 CEO remark relayed by media, with no Amazon primary. The academic survey cites it only via online media. Source: [Jannach & Jugovac 2019](https://ar5iv.labs.arxiv.org/html/1908.08328)
- **"Personalisation lifts revenue 10-15%" applied as a site target.** It is a consulting synthesis and its source year is disputed. Independent experiments show +2% to +7% against reasonable baselines. Source: [secondary summaries of McKinsey](https://www.krishtechnolabs.com/blog/personalization-beyond-first-name-tokens-ep12.md); [arXiv 2510.12049](https://arxiv.org/html/2510.12049v3); [arXiv 2108.05891](https://arxiv.org/abs/2108.05891)
- **"Bandits increased conversion 21%" (Amazon) as a generic bandit benefit.** The comparison was against the median layout, over one week, on one promotional message. Source: [arXiv 1810.09558](https://arxiv.org/abs/1810.09558v1)
- **"Rufus users are 60% more likely to buy" and "Sparky users spend 35% more" as assistant uplift.** Both are user-against-non-user correlations, with no methodology disclosed. Source: [ppc.land](https://ppc.land/amazons-ai-shopping-assistant-drove-12-billion-in-sales-for-2025/); [Modern Retail](https://www.modernretail.co/technology/walmart-says-ai-users-build-35-bigger-baskets-than-others/)
- **"$12B incremental Rufus sales" as audited fact.** It is self-reported "annualized" with undisclosed attribution; one commentary says a 7-day window. Source: [Amazon IR](https://ir.aboutamazon.com/news-release/news-release-details/2026/Amazon-com-Announces-Fourth-Quarter-Results/default.aspx); [Linares](https://antoniolinares.substack.com/p/amazon-following-rufus)
- **"AI traffic converts 31% better" as proof AI improves conversion.** It is vendor-measured, US-only, and describes selection (high-intent referrals), not treatment. Source: [Digital Commerce 360](https://www.digitalcommerce360.com/2026/01/13/generative-ai-online-holiday-shopping-traffic-2025/amp/)
- **Vendor uplift claims (Algolia "+360% conversion", "382% ROI"; Bloomreach "+25% RPV").** These are self-selected case studies with mixed metrics. Source: [Blue Bolt roundup](https://www.blueboltsolutions.com/ai-powered-ecommerce-search-solutions/)
- **"AI chatbots can replace human service."** Klarna reversed course in May 2025 over quality. Source: [Entrepreneur](https://www.entrepreneur.com/business-news/klarna-ceo-reverses-course-by-hiring-more-humans-not-ai/491396)
- **"AI rewrites of titles and ad copy reliably lift sales."** GenAI ad titles gave -4.5% (not significant) in an RCT. Source: [arXiv 2510.12049](https://arxiv.org/html/2510.12049v3)
- **"Google penalises AI content."** Google penalises scaled low-value pages regardless of how they are produced; AI content is allowed with review. Source: [Google Search Central](https://developers.google.com/search/docs/fundamentals/using-gen-ai-content)
- **"The Digital Omnibus delayed the AI Act transparency rules."** It delayed the high-risk rules. Article 50 still applies from 2 Aug 2026, with only a 50(2) grace period to 2 Dec 2026 for legacy systems. Source: [Cooley](https://cdp.cooley.com/digital-ai-omnibus-delays-key-deadlines-introduces-new-rules/)
- **"EU cookie consent for analytics has been abolished."** The EU proposal is unadopted. Only the UK has a statutory analytics exception, and the ICO reads it strictly. Source: [ppc.land](https://ppc.land/digital-omnibus/); [ICO](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/)
- **"Gartner: 90% of B2B buying AI-intermediated by 2028" as a planning base.** It is a strategic-prediction forecast, not measured adoption. Measured distributor results lag (16% achieved). Source: [Digital Commerce 360](https://www.digitalcommerce360.com/2025/11/28/gartner-ai-agents-15-trillion-in-b2b-purchases-by-2028/); [MDM/NAW](https://www.mdm.com/in-pursuit-of-value-where-400-distributors-are-investing-in-ai-today/)
- **Amazon gen-AI seller adoption "900,000 sellers".** No source was found. The verified figures are over 100,000 (Amazon) and over 200,000 (Jun 2024, EcommerceBytes). Source: [About Amazon](https://www.aboutamazon.com/news/innovation-at-amazon/amazon-generative-ai-powered-product-listings); [EcommerceBytes](https://www.ecommercebytes.com/2024/06/22/over-200000-amazon-sellers-have-used-gen-ai-listing-tools/)

### Inferences
Targets for the connector, my synthesis:
- **Slot click-through or add-to-bag:** +2% to +8% relative, measured against a held-out static slate.
- **Thin-description SKUs given GenAI copy:** about +6%.
- **Catalogue-wide copy refresh:** about +2%.
- **Translated listings:** potentially double digits for cross-border demand.

Anything above roughly 10% sitewide should be treated as a signal to re-check the baseline or attribution.

### Gaps
- No contradiction or replication was found for the Fang et al. figures. It remains a single (if large) study at one cross-border retailer.
