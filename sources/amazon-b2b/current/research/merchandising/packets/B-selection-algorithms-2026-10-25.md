> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# R&D packet: live, adaptive product selection across a ~10-site storefront portfolio

- Tier: T2 sweep. Checked on: 2026-10-25. Lane: research agent, read-only web.
- Tools: WebSearch + WebFetch + GitHub API (`gh api`). The Exa MCP returned HTTP 401 (invalid key), so it was not used.
- Labels: **VERIFIED** = I read the claim on the primary page cited (URL, checked 2026-10-25). **REPORTED** = taken from a search summary, secondary source or abstract; I did not read the primary text. **COMPUTED** = my own arithmetic (shown). **DESIGN** = my recommendation, not a sourced fact.
- Scope note: no repo code was read. Integration points are named against the fixed context in the brief (Supabase Postgres keyed by GTIN-14, Railway Python jobs, Supabase Edge Functions, WordPress PHP on shared hosting).

---

## 0. Answer in one paragraph

The rejected design was "gate, then weighted score, then sync every 15 min". Every engine reviewed works differently. Hard business rules sit on both sides of a learned ranking: filters and boosts before it, pins and hides after it. The learned part is a posterior over each item's value, updated from on-site events and *sampled* at decision time. That sampling is what makes it adaptive. Our traffic is too low for any vendor's minimums (Section 5.3). So the learned part has to be (a) Bayesian, with priors built from Keepa per marketplace, (b) shrunk hierarchically, product to category to site, so a few clicks still move it, and (c) Thompson sampling, which tolerates batched and delayed feedback. The recommended stack has four layers:

1. Event-driven eligibility gates, per country. These stay as they are.
2. A nightly Keepa-derived prior per (marketplace, GTIN).
3. A posterior update every 1-5 minutes from aggregated, position-debiased slot events.
4. Request-time Thompson sampling over a precomputed candidate pool per slot, followed by a constrained fill (brand caps, diversity, pins). Each decision is logged with its propensity, so a new policy can be checked by off-policy evaluation before it goes live.

---

## Q1. How the leading engines select dynamically

### 1.1 Findings per engine

**Algolia (Dynamic Re-Ranking, Merchandising Studio, Recommend)**
- **Ranking pipeline order (VERIFIED, https://www.algolia.com/doc/guides/algolia-ai/re-ranking, checked 2026-10-25):**
  1. Textual relevance
  2. Custom ranking
  3. Personalization
  4. Rules for boost and bury
  5. Dynamic Re-Ranking
  6. Rules for pin and hide

  Re-ranking only reorders records that are already eligible. It never adds records.
- **Re-Ranking thresholds (VERIFIED, same URL):**
  - A record needs **20 clicks or 2 conversions for that query within a sliding 30-day window**.
  - The default refresh is every **24 h**. An advanced option refreshes hourly.
  - At most **one click and one conversion per userToken per query per record** counts (anti-manipulation).
  - Empty queries are not re-ranked by default. Category pages are re-ranked through "browsing facets" (for example `categoryPageID`).
  - Optional event-freshness weighting is available.
- **Recommend model minimums (VERIFIED, https://www.algolia.com/doc/guides/algolia-recommend/overview, checked 2026-10-25):**

  | Model | Minimum data | Window |
  |---|---|---|
  | Frequently Bought Together | 1,000 conversion events with 2+ items | 30 days, extending to 90 |
  | Related items | 10,000 click + conversion events | 30 days, extending to 90 |
  | Related content | 10 items with content attributes | Not stated |
  | Trending | 250 conversions | 15 days, extending to 30 |
  | Looking Similar | None (image-based) | Not applicable |

  Related items falls back to content-based filtering when events are sparse. The events page states Trending as **500 conversions / 30 days** instead (VERIFIED, https://www.algolia.com/doc/guides/sending-events/concepts/event-types.md). The two Algolia pages conflict.
- **Merchandising Studio (REPORTED, Algolia merchandising playbook pages):** a UI over the same rule actions (pin, hide, boost, bury, filter, facet order, redirect). Algolia suggests layering re-ranking and rules to boost "stock position, marketing activity". No margin field was found.

**Bloomreach Discovery**
- **Default ranking (VERIFIED, https://documentation.bloomreach.com/discovery/docs/product-grid-merchandising-1):**
  - The default score is each product's **"forecasted ability to generate revenue"**, plus relevance and behavioural, semantic and personalization signals.
  - Revenue-prediction scores are **recalculated daily**.
  - A **hard boost** ("Boost to Top") always wins. A **soft boost** is added to the base score and can be overtaken.
  - Positions can be **locked**.
- **Rule usage (REPORTED, Bloomreach blog):**
  - Bury beats boost when two rules conflict.
  - Global rules push high-margin items and new arrivals, and bury out-of-stock items and items with high return rates.
  - Bloomreach recommends **timed rules** over all-time rules.

**Constructor**
- **Boost/bury strength (VERIFIED, https://releases.constructor.io/increased-strength-flexibility-for-boost-bury-rules-12XWNi):**
  - Strength is set as a percentage from **5% to 100%**. The presets are Weak 3% / Moderate 7% / Strong 10% (the page contradicts its own 5% floor).
  - Rules apply across search, autosuggest, browse, collections and recommendations.
  - Rules *influence* the AI ranking rather than override it.
- **Other controls (REPORTED, Constructor docs and release notes):**
  - Slotting pins items to fixed positions, including ranged slotting up to 5 at a time.
  - Constructor advises time-boxing rules.
- **Cold start (REPORTED, https://docs.constructor.com/docs/products-search):** when clickstream is insufficient, ranking falls back to vector and keyword matching. Ranking has three stages ending in an "advanced attractiveness" score built from clickstream.

**Coveo (Merchandising Hub, ART)**
- **Rule order (REPORTED, docs.coveo.com ranking-rules pages; the primary page returned 503):** pins, then exclusions, then inclusions, with boost and bury applied last. Pin rules cannot be scheduled. Bury examples include out-of-season, discontinued and low-margin products.
- **ART thresholds (REPORTED, https://docs.coveo.com/en/1858):**
  - An ART model applies **no boost under 100 click and search events**.
  - For commerce, ART "can't learn from commerce events alone".
  - Coveo recommends separate models for search and for product listings.

**Shopify Search & Discovery (VERIFIED, https://help.shopify.com/en/manual/online-store/search-and-discovery/product-recommendations)**
- **Auto-generated "related" products** use purchase history first, then product description (English storefronts only), then related collections.
- **"Complementary" products** are manual only, up to 10 per product. Manual related picks are also capped at 10 and can be shown "ahead" of the auto picks or "only manual".
- **Definitions:**
  - Related = similar items that act as substitutes.
  - Complementary = items often bought in addition.
- **Display rules:** complementary items need inventory > 0, and an item already in the cart is excluded.

**Amazon Personalize**
- **Exploration settings (VERIFIED, https://docs.aws.amazon.com/personalize/latest/dg/create-recommender-configure-exploration.html):**
  - Exploration is built in. **explorationWeight** ranges 0-1, default **0.3**.
  - **explorationItemAgeCutOff** defaults to **30 days**, minimum 1 day.
  - Exploration pushes "items with less item interactions data" into recommendations.
- **Data minimums (REPORTED, https://docs.aws.amazon.com/personalize/latest/dg/interactions-datasets.html and the quotas page):**
  - At least **1,000 interactions** and **25 users with 2 or more interactions**.
  - "For quality" AWS recommends **50,000 interactions from at least 1,000 users**.
  - "Best sellers" needs 1,000 purchase events.
- **Promotions (REPORTED, https://docs.aws.amazon.com/personalize/latest/dg/promoting-items.html):** a filter plus a **percentage of the list**, for example 20% on-sale items. Promoted items are placed at random positions within the list.

**Google Vertex AI Search for commerce**
- **Objectives (VERIFIED, https://docs.cloud.google.com/retail/docs/models):**
  - Recommendation models optimise **CTR (default), CVR, or revenue per session**. Frequently Bought Together defaults to revenue per session.
  - The objective is fixed at training; changing it needs a new model.
  - "Price reranking" and "diversification" are options.
  - A **Page-Level Optimization** model chooses which recommendation panels to show.
- **Data minimums (VERIFIED, https://docs.cloud.google.com/retail/docs/create-models):** most models need **10,000 events over 7 or 60 days and 100 unique catalog items**, within a 90-day window. Frequently Bought Together needs 1,000 purchase-complete events.
- **Search requirements (VERIFIED, https://docs.cloud.google.com/retail/docs/user-events):**
  - Search personalization needs **100,000 search-served events in 30 days**.
  - Every ingested event type needs at least **100 unique visitor IDs**.
  - Google warns that **batch-only (daily) events degrade personalization**.

### 1.2 Pattern shared by all of them (DESIGN, synthesised from the above)
1. **Hard gates first.** Filters, exclusions and stock come before any ranking.
2. **A learned value estimate per item × context.** Revenue forecast at Bloomreach, attractiveness at Constructor, popularity per query at Algolia, CTR/CVR/RPS at Vertex. It is refreshed daily to hourly and blended with relevance.
3. **Business objectives enter as bounded multiplicative boosts or buries.** Constructor's are a few percent to 100% strength; Bloomreach and Coveo apply them as rules on attributes such as margin, inventory and newness. They are time-boxed and **do not replace** the learned score.
4. **Pins and hides apply last** and are exempt from learning.
5. **Exploration is explicit.** Personalize uses explorationWeight 0.3 and an age cutoff; Algolia waits for thresholds before moving items.
- **The gap for us:** all vendor ML layers have minimums of 20 to 100,000 events. Below those minimums they fall back to rules and content similarity, which is the "static" behaviour the founder rejected. **We therefore need a Bayesian layer that is meaningful from the first impression, using Keepa as the prior.**

---

## Q2. Slot allocation under low traffic

### 2.1 Evidence that bandits beat static ranking, with numbers

| Study | Setting | Result | Status |
|---|---|---|---|
| Li, Chu, Langford, Schapire, WWW 2010 (LinUCB) | Yahoo! Front Page | **+12.5% clicks vs a context-free bandit**; "the advantage grows as data becomes scarcer"; also showed offline replay evaluation on 33M events | VERIFIED, https://arxiv.org/abs/1003.0146 |
| Saito et al., NeurIPS 2021 D&B, Open Bandit Dataset | ZOZOTOWN fashion e-commerce, 3 slots, 80/34/46 items, about 26M impressions, 7 days | **Bernoulli TS CTR 0.50% vs Uniform Random 0.35%** (ALL campaign, relative 1.43); Men's 0.67% vs 0.51%; Women's 0.64% vs 0.48% | VERIFIED, https://ar5iv.labs.arxiv.org/html/2008.07146 |
| Bendada, Salha, Bontempelli (Deezer), RecSys 2020 | Carousel: 862 playlists, 12 slots, 3 visible | Best offline policy: **segment-based TS with pessimistic Beta(1,99) prior**, 100 k-means user clusters; cascade updates beat no-cascade; batch updates daily; online A/B showed gains, numbers withheld | VERIFIED, https://arxiv.org/html/2009.06546v2 |
| Zhao et al. (Roblox), arXiv 2602.00943 (2026) | Inserting a new arm mid-flight | Beta(1,1) priors over-explore when good items are rare. A prior set so that P(new beats incumbent) = ε **cut regretted impressions 64.1% to 50.6%** (−21% relative) with ε=10%, r=0.1, plus a small QPTR gain (+0.19%, p=0.016). Shipped. | VERIFIED, https://arxiv.org/html/2602.00943v1 |
| Hill et al. (Amazon), KDD 2017 | Multivariate page layout, combinatorial | **+21% conversion vs the median layout after one week** | REPORTED (abstract via search), https://arxiv.org/abs/1810.09558 |
| Netflix artwork | Contextual bandits with injected randomization and offline replay before A/B | Largest benefit on lesser-known titles | REPORTED (secondary summaries; tech blog not fetched) |
| Chapelle & Li, NIPS 2011 | Display ads and news | **Thompson sampling degrades more gracefully than UCB under delayed or batched feedback** | REPORTED (cited by later papers; I could not read the PDF text) |

### 2.2 Recommended bandit family (DESIGN)

- **Default: Bernoulli or Beta Thompson sampling per (site, slot-type, product), with a hierarchical prior.**
  - TS is the method that is robust to batching. That matters because our posterior updates every few minutes and WordPress page caching batches decisions.
  - Exploration comes for free from posterior uncertainty, so no separate ε schedule is needed for learning.
  - This matches the Deezer and ZOZO evidence.
- **Contextual (LinTS or LinUCB on item features), not per-product arms only.**
  - Low traffic means most of the 100k GTINs will never collect many impressions.
  - Learning on features carries signal across products. Candidate features: Keepa rank percentile within category, rank trend, price vs Buy Box, rating and review count, margin band, Media360 completeness, brand, category.
  - LinUCB's documented edge "grows as data becomes scarcer".
  - Run per site, on 10-30 features, with a ridge prior. MABWiser LinTS and LinUCB fit this directly.
- **Segment-level, not user-level, personalisation.** Use page type, category context, B2B vs B2C site, country and device. Deezer reached its best result with 100 clusters, not per-user models. Per-user models are not viable at our volume.

### 2.3 Cold-start priors from Keepa (DESIGN, inputs VERIFIED)

**Keepa inputs** (VERIFIED, official `keepacom/api_backend` Java structs, read via GitHub API 2026-10-25):
- `monthlySold`: "the bought past month metric found on Amazon search result pages. It is not an estimate … Most ASINs do not have this value set." There is also `monthlySoldHistory`.
- `stats.salesRankDrops30`: "count of sales rank drops … considered to indicate sales".
- `frequentlyBoughtTogether`: "One or two … ASINs".
- `variations`: up to 50 variation dimension sets.

**Prior construction, per country marketplace (the founder isolation rule: each marketplace gets its own mapping):**
1. Compute a demand index d_i for each GTIN within its Keepa root/leaf category:
   - Use `monthlySold` where present.
   - Otherwise use the percentile of `salesRankDrops30`.
   - Otherwise use the sales-rank percentile.
   - Then adjust for the 90-day rank trend.
2. Map it to a prior click-through multiplier m_i = f_country(d_i, price competitiveness, rating). Use a monotone function: a rank-based mapping on day 1, and isotonic regression on our own clicks once a site has more than about 2k clicks.
3. Prior per slot: CTR ~ Beta(n0·μ, n0·(1−μ)), where μ = base_ctr(site, page_type, position) × m_i, and n0 is the prior strength in pseudo-impressions.
   - **Keep n0 small, 20-100.** The prior is external (Amazon demand is not our audience).
   - Bias μ *down* for unproven items, following Deezer's pessimistic prior and Roblox's ε-calibration.
   - Calibrate so that a new candidate has P(beats slot incumbent) ≈ 3-10%. The Roblox method gives the prior mean in closed form.
4. The prior is a stated, per-country prior. It is shared across our sites only as an explicitly labelled prior, which satisfies the founder rule. Each site's posterior then diverges on its own data.

### 2.4 Position-bias correction

- **Method options (abstracts):**
  - **Intervention-free estimation** is preferable at low traffic.
    - Google personal search (Wang et al., WSDM 2018) used regression-EM on ordinary click logs (REPORTED): https://research.google/pubs/pub46485/.
    - eBay (Aslanyan & Porwal) used the same query-item pair appearing at different ranks over time (VERIFIED abstract): https://arxiv.org/abs/1812.09338.
  - **Swap interventions** (rank 1 ↔ k, or adjacent pairs) are the causal standard but cost user experience (REPORTED, search summary of 1812.09338 and 1812.05161).
- **Grid layouts (REPORTED, search summaries of Xie et al. 2019 and an Amazon/Flipkart audit, arXiv 2407.14650):** grids show **row skipping, slower decay than lists, and middle-column bias**. These effects are not uniform across e-commerce layouts.
- **DESIGN:**
  - Our own rotation supplies natural rank variation, because Thompson sampling keeps moving items. Fit a per-site examination curve θ(row, col) by EM on those logs, monthly.
  - Count **effective impressions = Σ θ(position)** instead of raw impressions.
  - Until the curve is fitted, seed it with a cascade assumption, like Deezer's "seen up to max(L_init, clicked rank)" rule.

### 2.5 Explore/exploit budget (DESIGN)

- With Thompson sampling, exploration is implicit. Still, **cap the exploration cost per slot class**:
  - **Hero and home-top:** exploit only. Allow only items whose posterior 10th percentile clears the hero floor.
  - **Category grid rows 2-4, "new & trending", and the related/upgrade blocks:** carry the trial traffic.
- Keep a **uniform ε-floor of 2-5% within each candidate pool**. Its purpose is to keep logging propensities bounded away from 0 for off-policy evaluation (see Q6), not learning.

### 2.6 Slates (several slots on one page) and constraints

- **Formal models (REPORTED, abstracts or release notes via search):**
  - **Cascading bandits** (Kveton et al., ICML 2015, https://arxiv.org/abs/1502.02763) learn the top-K under the cascade click model.
  - **Vowpal Wabbit** implements Conditional Contextual Bandits (CCB) and **Slates**: "single global reward, disjoint action sets per slot" (REPORTED, https://vowpalwabbit.org/blog/vowpalwabbit-8.9.0.html via search summary).
- **Constrained ranking is hard in general.** Celis et al., ICALP 2018 give algorithms plus hardness results (REPORTED abstract, https://arxiv.org/abs/1704.06840).
- **DESIGN, the practical choice:** sample once per candidate, then fill slots greedily in order of sampled value under constraints:
  - brand cap (for example ≤2 per 8-slot row);
  - leaf-category diversity;
  - price-band spread;
  - margin floor;
  - stock ≥ k units;
  - no GTIN repeated on the page;
  - pins honoured.

  This is Thompson sampling with a greedy constrained slate. It is robust and cheap, and it lets every constraint stay a per-country parameter.

### 2.7 How much data it takes (COMPUTED, two-proportion z-test, α=0.05, power 0.8, and Beta posterior widths)

**Impressions per arm needed to detect a CTR difference:**

| CTR difference | Impressions per arm |
|---|---|
| 2.0% vs 3.0% | **3,826** |
| 1.0% vs 1.5% | 7,750 |
| 3.0% vs 3.6% | 13,914 |

**95% interval half-width at CTR 2%, by number of impressions:**

| Impressions | Half-width | Relative width |
|---|---|---|
| 100 | ±2.7 pp | ±137% |
| 300 | ±1.6 pp | ±79% |
| 1,000 | ±0.87 pp | ±43% |
| 3,000 | ±0.5 pp | ±25% |

- **Implication:** at about 1-3k impressions per item, per-product learning separates only large differences. That is why Keepa priors, shrinkage to category level and feature-based contextual learning do most of the work. Per-product posteriors only matter for the top few hundred products per site.
- With a prior of strength n0 = 50, own data outweighs the prior after about 50 effective impressions.

---

## Q3. Allocating products across the site portfolio

### 3.1 Duplicate content between our own domains (VERIFIED, Google Search Central)

- **Duplicate content alone is not a violation.** "Some duplicate content on a site is normal and it's not a violation of Google's spam policies" (https://developers.google.com/search/docs/crawling-indexing/canonicalization).
- **Doorway abuse examples** include "Having multiple websites with slight variations to the URL and home page to maximize their reach for any specific query" and "multiple domain names or pages targeted at specific regions or cities that funnel users to one page".
- **Scaled content abuse examples** include "Creating multiple sites with the intent of hiding the scaled nature of the content".
- **Thin affiliation** names content "replicated … across multiple domains or languages".

  The three spam-policy items above are from https://developers.google.com/search/docs/essentials/spam-policies.
- **Same-language regional versions:** "pick a preferred version and use the rel="canonical" element and hreflang tags" (https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites).
- **Cross-domain rel=canonical** has been supported since December 2009 and is treated as a hint (REPORTED, search summary of https://developers.google.com/search/blog/2009/12/handling-legitimate-cross-domain).
- **DESIGN, consequences for selection:**
  - Indexable product-page *presence* is a slow decision, made nightly at most. Slot *exposure* (which indexed products appear in which home, category and related slots) is the live decision.
  - For each (GTIN, language), choose **one primary indexable site**. Other sites in the same language either (a) carry substantially different content (B2B trade pack: ex-VAT tiers, MOQ, spec sheet) or (b) use `rel=canonical` to the primary site, or noindex.
  - The UK B2B (EN) and EU B2C (multi-language) sites are separate audiences with distinct templates, which is defensible. A second EU B2C site in the same language with the same Media360 copy is the doorway and scaled-content risk.

### 3.2 Assignment formulation (DESIGN, building on VERIFIED literature)

- **Nightly assignment job (Python on Railway).** Decision variable x[g,s] ∈ {0,1}: list GTIN g on site s.
- **Objective:** maximise Σ x[g,s] · E[margin rate on s] − λ · overlap cost.
  - E[margin rate on s] = posterior or prior demand on s × country margin × P(compliance OK).
  - Overlap cost is charged for the same (GTIN, language, audience) on two indexable sites.
- **Constraints:**
  - hard per-country gates;
  - per-site catalogue capacity (crawl budget and content QA);
  - category coverage minimums;
  - one primary site per (GTIN, language).
- **Solver:** this is a capacitated bipartite assignment. A greedy solver with a regret heuristic, or a min-cost-flow / LP via OR-Tools or SciPy `linprog`, handles 100k × 10 easily (no GPU).
- **Cannibalisation:** choice-model theory shows substitution between products depends on the offered set. Talluri & van Ryzin, Management Science 2004, show revenue-ordered assortments are optimal under MNL (REPORTED abstract). MNL-bandits learn assortments online: Agrawal et al., Operations Research 2019 (UCB) and Mathematics of Operations Research (TS) (REPORTED). For us, keep cannibalisation simple: treat sites that share an audience as one market for *hero* exposure (exclusivity windows below), and do not model cross-elasticities until traffic exists.

### 3.3 Per-site vs pooled learning

- **Hierarchical Bayesian bandits (HierTS)** treat many related bandit tasks as draws from a shared prior. A more informative shared prior lowers regret (REPORTED abstract, Hong, Kveton et al., AISTATS 2022, https://arxiv.org/abs/2111.06929).
- **Hierarchy smoothing for rare-event CTR** was used at Yahoo! (Wang et al. 2011 chapter; Agarwal et al. KDD 2007, "Estimating rates of rare events at multiple resolutions") (REPORTED).
- **DESIGN:** a three-level hierarchy per site: product → leaf category (on that site) → site-level slot baseline.
  - The cross-site level appears only as an **explicitly labelled prior** (for example, the UK B2B posterior can seed EU B2B as a prior with strength n0 ≤ 20). It never acts as a shared threshold, which complies with the founder rule.
  - Empirical-Bayes fit of the Beta hyperparameters per (site, category), refit nightly.

### 3.4 Exclusivity windows (DESIGN, no vendor precedent found)

- A product can be **hero or "featured" on at most one site per audience (language + B2B/B2C) per 14-day window**.
- It can still appear in grids elsewhere.
- Exclusivity breaks automatically on stock-out or a margin breach.

---

## Q4. Promotion lifecycle and the "upgrade" ladder

### 4.1 What the vendors do (sourced)

| Lifecycle mechanism | Vendor practice | Status |
|---|---|---|
| New-item exploration window | Personalize: age cutoff 30 days by default, exploration weight 0.3 | VERIFIED |
| Freshness weighting of events | Algolia re-ranking, optional | VERIFIED |
| Minimum evidence before an item moves | Algolia: 20 clicks or 2 conversions per 30 days | VERIFIED |
| Minimum evidence before any boost | Coveo: 100 events | REPORTED |
| Expiring rules | Bloomreach timed rules; Constructor time-boxing | REPORTED |
| Promotion share | Personalize: a fixed % of the list | REPORTED |

- **Non-stationarity:** discounted Thompson sampling (Raj & Kalyani 2017, https://arxiv.org/abs/1707.09727, REPORTED abstract) discounts the Beta parameters so older evidence decays.
- **Stopping rule:** Bayesian expected loss below a "threshold of caring" (Stucchio, https://www.chrisstucchio.com/blog/2014/bayesian_ab_decision_rule.html, VERIFIED). VWO productised it as a "Smart Decision" (REPORTED).

### 4.2 Recommended ladder (DESIGN; every threshold is a per-site/per-country parameter, and the numbers are starting defaults derived from 2.7)

"Effective impressions" (eff-imp) are position-weighted. "Value" = sampled margin per impression = CTR × P(add-to-cart or enquiry | click) × unit margin (country).

| State | Entry criteria | Exposure | Exit |
|---|---|---|---|
| **Candidate** | Passes country gates (compliance, brand auth, supplier stock ≥ k, margin ≥ floor, Media360 completeness ≥ floor). Keepa prior computed. | None, or long-tail search only | To Trial when the nightly pool builder selects it. Selection is by prior value with a quota per category and per pool size. |
| **Trial** | Prior μ ≥ category trial floor | Trial slots only: grid rows 2-4, "new & trending", related and upgrade blocks | **Early fail** when P(value > slot-class median) < 0.10 at ≥ 300 eff-imp. **Promote** when P(value > median) ≥ 0.80 at ≥ 1,000 eff-imp, with ≥ 2 conversions (add-to-cart, enquiry or order; mirrors Algolia's 2-conversion rule) and ≥ 7 days elapsed (weekday cycle). **Time-out** at 30 days (Personalize default window) with neither result: back to Candidate with a cooldown. |
| **Promoted** | Passed Trial | Grid row 1, home sections | **Hero** when the posterior 10th percentile of value exceeds the hero incumbent's median at ≥ 3,000 eff-imp, stock depth ≥ 14 days of forecast demand, and full content completeness. **Demote** when P(value > median) < 0.30 under discounted evidence (half-life about 30 days). |
| **Hero** | As above, plus the exclusivity window (3.4) | Hero and home-top, exploit-only | **Demote** on posterior decay, stock < 7 days, margin breach, or end of the exclusivity window. |
| **Demoted** | Any trigger above | Back to the Promoted or Trial slot class | **Retire** after 2 consecutive demotions within 60 days. |
| **Retired** | Gate failure or repeated demotion | None | **Re-trial** after a 60-90 day cooldown, or immediately on a material prior change: Keepa demand-index percentile up ≥ 20 points, unit margin up ≥ 25%, or new content. Re-trial restarts from a fresh prior, not a stale posterior. |

**Hard gates override every state immediately**, event-driven: out of stock, compliance change or price breach ⇒ removed from pools within the next refresh.

### 4.3 The "upgrade" blocks (upsell, cross-sell, substitute)

**Sourced facts:**
- **Substitute vs complement:**
  - Shopify defines related as substitutes and complementary as "often bought in addition" (VERIFIED, Shopify help, above).
  - McAuley, Pandey & Leskovec, KDD 2015 (Sceptre, https://arxiv.org/abs/1506.08839) treat Amazon "browsed together" ≈ substitutes and "bought together" ≈ complements, learned from review text. Their dataset: 9M products, 237M links (REPORTED, search summary).
- **Complements at Amazon (REPORTED abstract, https://amazon.science/publications/p-companion-a-principled-framework-for-diversified-complementary-product-recommendation):** P-Companion (CIKM 2020) predicts complementary *product types* first, then items within each type, for diversity.
- **Upsell placement (VERIFIED):** Vertex offers "price reranking" on the Others-You-May-Like and Recommended-for-You models.

**DESIGN, detection without our own co-view data (cold start):**
- **Better model / upgrade (substitute ladder):**
  - Same leaf category in that marketplace's Keepa tree.
  - Embedding similarity ≥ τ: pgvector on title and attributes, computed from Media360 text.
  - Attribute ladder: same type, with higher capacity, power or size, or a newer model year, parsed from Keepa `variations` and title.
  - Price 1.1-1.6× the anchor, rating ≥ anchor, margin ≥ anchor.
  - Order candidates by sampled value × P(upgrade acceptance). The prior for that probability declines with the price ratio.
- **Complements:**
  - Keepa `frequentlyBoughtTogether` (1-2 ASINs → GTIN) as the external prior.
  - Category-pair priors (P-Companion style "complementary type" table, curated per country).
  - Our own co-cart and co-enquiry data replaces both once it exists. Algolia's FBT model needs 1,000 multi-item conversions, which marks roughly when own data takes over.
- **Placement on the product page:**
  - "Upgrade" block (1-3 items) directly under the buy box. Lead with the substitute ladder.
  - "Complete the set" block (complements) below that.
  - "Similar" (cheaper substitutes) only when the anchor is out of stock.
  - Each block is its own slot class, with its own bandit and its own exploration cap.

---

## Q5. Instrumentation

### 5.1 Minimum event schema (DESIGN, fields mirror VERIFIED vendor requirements)

**One append-only `slot_event` table. Each row:**
- `ts`, `site`, `country`, `page_type`, `page_key` (category id or anchor GTIN), `slot_id`, `position` (row, col), `gtin14`
- `event` ∈ {impression, click, add_to_cart, enquiry, quote_request, order_line}
- `policy_version`, `decision_id`, `propensity`, `pool_version`, `cache_fill_id`

**Requirements this mirrors:**
- Algolia requires a `queryID` on post-search events, sent within 1 hour of the search (VERIFIED, Algolia event-types page).
- GA4 carries `item_list_id`, `item_list_name` and `index` on `view_item_list`, `select_item` and purchase items, and `creative_slot` on promotions (VERIFIED, https://developers.google.com/analytics/devguides/collection/ga4/ecommerce).
- Vertex warns against duplicate or synthetic events (VERIFIED).

**Attribution (DESIGN):**
- Every rendered slot carries a server-generated `decision_id`.
- Downstream events within the session reference it.
- Orders attribute to the last slot interaction for that GTIN within 7 days for B2C; B2B quotes get 30 days.
- The policy is credited through `policy_version`.
- Hourly roll-ups go into `slot_stats(site, slot_class, gtin14, policy_version, hour)`, which is what the posterior job reads.

### 5.2 Consent-safe counting, UK and EU

- **UK: the PECR "statistical purposes" exception (VERIFIED, ICO, https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/what-are-the-exceptions/).**
  - Storage or access is allowed without consent when its sole purpose is statistics to improve your own service.
  - The information must be aggregated and shared only with processors.
  - Users must get clear information and a "simple and free" way to object.
  - Aggregate interactions such as "total hits on sections of a page" likely qualify.
  - **Not covered:** logs of individual visitors' actions, and "linking a visitor ID to site activity, such as purchases". Both still need consent.
  - The exception came through the Data (Use and Access) Act 2025, in force from **5 Feb 2026** (REPORTED by law firms; commencement-order title not verified).
- **France / EU audience measurement (VERIFIED, CNIL, https://www.cnil.fr/en/sheet-ndeg16-use-analytics-your-websites-and-applications).** Conditions:
  - inform users, and let them object;
  - purpose limited to audience measurement **and A/B testing**;
  - no cross-checking with other data;
  - one site or publisher only;
  - IP last byte truncated;
  - tracer lifetime ≤ 13 months.

  Other EU member states may differ.
- **EU scope of ePrivacy Art. 5(3) (REPORTED, search summaries of the EDPB page and law-firm notes):** EDPB Guidelines 2/2023 v2.0, adopted 7 Oct 2024, list **URL and pixel tracking** and IP-based tracking as in scope. Under these guidelines, link-decorated click tracking is not automatically consent-free in the EU. I could not extract the PDF text.
- **DESIGN, tiered instrumentation:**
  - **Tier A (no consent needed; inference applied to both regimes — legal sign-off required):**
    - *Impressions* are logged server-side by PHP at render time. The server already knows what it rendered, and nothing is read from the device.
    - *Clicks and outcomes* are counted as aggregates per (slot, product, policy, hour), with no visitor ID.
    - *Orders and enquiries* are attributed by **time-sliced (switchback) assignment of policy_version per site × page_type × time block**, plus aggregate product-page views. No per-user join is needed.
    - This is enough for the posteriors, which need counts, not identities.
  - **Tier B (consented sessions only):** session-level joins of decision_id → add-to-cart → order. These give sharper attribution and OPE data.
  - Keep the two tiers as separate tables, so a withdrawn consent never contaminates the aggregate.

### 5.3 Minimum volumes for learning to beat priors

**Vendor floors, all VERIFIED unless marked:**

| Vendor | Minimum before its ML layer acts |
|---|---|
| Algolia re-ranking | 20 clicks or 2 conversions per item per query per 30 days |
| Coveo ART | 100 events (REPORTED) |
| Algolia Trending | 250-500 conversions |
| Personalize | 1,000 interactions and 25 users; 50k "for quality" (REPORTED) |
| Algolia FBT | 1,000 multi-item conversions |
| Algolia Related | 10,000 events |
| Vertex recommendations | 10,000 events and 100 unique visitor IDs |
| Vertex search personalization | 100,000 search events per 30 days |

**What this means for our sites (COMPUTED and DESIGN):**
- At low to medium traffic, assume 500-5,000 sessions per day on the flagship and far fewer on the B2B sites. **Per-product posteriors pass their prior after about n0 = 50 eff-imp.** They separate a 2% from a 3% CTR only after about 3.8k impressions per arm.
- Feature-level contextual models need roughly 1-2k clicks per site before isotonic recalibration of the Keepa mapping is worth running.
- Conversion-level learning on B2B (enquiries) will stay prior-dominated for months. **Reward = click with a conversion-probability prior per category; update the conversion layer only at category level.**

---

## Q6. Lightweight implementation

### 6.1 Libraries and licences (VERIFIED via GitHub API, 2026-10-25)

| Library | Licence | Last push | Use |
|---|---|---|---|
| Vowpal Wabbit | BSD-3-Clause text (GitHub SPDX shows NOASSERTION; LICENSE body read) | 2026-10-15 | Contextual bandits, CCB/Slates; heavy for our needs |
| MABWiser (Fidelity) | Apache-2.0 | 2024-09-05 | TS, LinTS, LinUCB, Popularity, Softmax; Clusters and TreeBandit neighbourhood policies. **Best fit for Python batch jobs.** |
| Open Bandit Pipeline (ZOZO) | Apache-2.0 | 2024-06-03 | OPE estimators (IPW, DM, DR, DRos …); BernoulliTS with Monte Carlo `compute_batch_action_dist(n_sim=100000)` to get TS propensities. **Use for OPE.** |
| River | BSD-3-Clause | 2026-10-23 | Online learning; optional for streaming feature models |
| contextualbandits (D. Cortes) | BSD-2-Clause | 2026-06-28 | Alternative contextual-bandit and OPE utilities |
| ReAgent (Meta) | BSD-3-Clause | — | **Officially archived** (README); successor Pearl is MIT. Avoid. |
| microsoft/learning-loop | MIT | 2024-11-27 | Personalizer's suggested successor; small, low activity |

**Azure AI Personalizer was retired 1 Oct 2026** (REPORTED, search results pointing at the Microsoft announcement https://azure.microsoft.com/updates/ai-services-personalizer-will-be-retired-on-1-october-2026). Do not build on it.

### 6.2 Off-policy evaluation before going live

- **Replay** (Li, Chu, Langford, Wang, WSDM 2011, https://arxiv.org/abs/1003.5956) is "provably unbiased" on logged random traffic (REPORTED abstract; the 2010 LinUCB abstract, VERIFIED, makes the same claim).
- **Doubly robust** (Dudík, Langford, Li, ICML 2011, https://arxiv.org/abs/1103.4601) is accurate if either the reward model or the logging-propensity model is good (REPORTED abstract).
- **No single OPE estimator wins everywhere** (VERIFIED, OBP paper). DM was best at 10k samples, DRos at 300k. **At our volumes, prefer DM/DR, and treat OPE as a filter against bad policies, not a precise estimate.**
- **Preconditions for us (DESIGN):**
  - log a propensity per decision (MC estimate for TS, as OBP does);
  - keep the ε-floor (2.5) so the support covers the candidate policy;
  - log the full candidate pool version.

  Then ship policies through OPE first, then 10-20% traffic switchback, then full.

### 6.3 Runtime limits

- **Supabase Edge Functions (REPORTED, search summary of https://supabase.com/docs/guides/functions/limits):** 2 s CPU per request, wall clock 150 s on the free plan and 400 s on paid plans. A troubleshooting page says 200 ms CPU (REPORTED, conflicts).
  - Either figure is ample: Thompson sampling over 200 candidates is about 200 Beta draws, microseconds in Deno via Marsaglia-Tsang gamma sampling.
- **WordPress page caching (REPORTED, LiteSpeed docs):**
  - Request-time sampling conflicts with full-page caching on shared hosting.
  - **Option 1:** ESI or private blocks. The LiteSpeed ESI private TTL defaults to 1,800 s and must stay below 7,200 s. ESI availability on the Hostinger plan is unverified.
  - **Option 2:** client-side fetch of slot contents from the edge function, with server-side render as a fallback.
  - **Option 3:** accept per-cache-fill sampling (TTL 60-300 s) and log each fill as one batch decision. Thompson sampling's batch robustness makes this acceptable.

### 6.4 Postgres-side pieces (DESIGN)

- **`candidate_pool(site, slot_class, gtin14, prior_alpha, prior_beta, post_alpha, post_beta, conv_mean, unit_margin, brand, leaf_cat, price_band, stock_ok, pool_version)`:**
  - rebuilt every 5 min by a Python job;
  - patched immediately by triggers on supplier stock, price and compliance changes;
  - top 50-200 per slot class, ranked by an upper posterior quantile so explorers get in.
- **`slot_stats` hourly roll-up**, plus a posterior-update job every 1-5 min that adds discounted counts: α ← γ^Δt·α + clicks_eff, β ← γ^Δt·β + (eff_imp − clicks_eff).
- **Request path:**
  1. PHP or the edge function calls a single RPC: `select * from candidate_pool where site=$1 and slot_class=$2`.
  2. Sample in Deno or PHP, apply the greedy constrained fill.
  3. Write the decision row asynchronously.

  Keep sampling out of SQL (Postgres has no native Beta RNG). Doing it in the caller also keeps the RNG and the propensity logic in one place.

---

## 7. Recommended algorithm stack

| Layer | Runs | Cadence | Algorithm | Rationale and numbers |
|---|---|---|---|---|
| L0 Eligibility | Postgres triggers + Python | Event-driven, plus a 5-min sweep | Hard gates per country, unchanged | Stock or compliance must never be stale; every vendor applies filters first |
| L1 Prior | Python (Railway) | Nightly and on Keepa refresh | Keepa demand index (`monthlySold` → `salesRankDrops30` → rank percentile, trend) → per-country monotone map → Beta prior, n0 = 20-100, pessimistic bias (ε=3-10% to beat incumbent) | Deezer: pessimistic Beta(1,99) best. Roblox: −21% regretted impressions. Cold start dominates. |
| L2 Site assignment | Python | Nightly | Capacitated assignment (greedy or min-cost flow) with one primary indexable site per (GTIN, language) and hero exclusivity windows | Google doorway, scaled-content and canonical guidance |
| L3 Posterior | Python or pg_cron | Every 1-5 min | Discounted Beta-Bernoulli with hierarchical shrinkage (product → category → site) and position-debiased effective impressions. LinTS on item features per site, refit nightly. | HierTS: an informative shared prior lowers regret. LinUCB: +12.5%, with a larger edge on sparse data. |
| L4 Candidate pools | Python | Every 5 min plus triggers | Top 50-200 per (site, slot_class) by posterior upper quantile | Bounded request-time work |
| L5 Selection | Edge function (Deno) or PHP | Every request or cache fill | Thompson sample of CTR × conversion posterior mean × country unit margin × bounded business boost (±3-10%, time-boxed); greedy constrained slate fill; pins and hides last; 2-5% ε-floor; log propensity | Algolia and Constructor rule order; ZOZO TS 0.50% vs random 0.35% CTR |
| L6 Lifecycle | Python | Hourly | State machine from 4.2 on posterior probabilities with minimum effective-exposure floors | Algolia 20 clicks / 2 conversions; Personalize 30-day window |
| L7 Evaluation | Python (OBP) | Before each policy change | DM/DR OPE on logged propensities, then switchback | OBP: estimator choice depends on sample size |

**Why this answers "too static":** the 15-minute sync becomes a 5-minute *pool* refresh plus a 1-5 minute *posterior* refresh. The *choice itself* is drawn live from the posterior, so every page view (or cache fill) both exploits and explores. Promotion and demotion follow evidence thresholds, not fixed scores.

---

## 8. Avoid-list

1. **Uniform Beta(1,1) priors for new items.** They over-explore when good items are rare (Roblox). Use pessimistic, Keepa-calibrated priors.
2. **Plain per-product MAB with no hierarchy or features.** Most of 100k GTINs never collect enough impressions (2.7).
3. **Waiting for vendor-style minimums** before any learning (Vertex needs 10k events, Personalize 50k "for quality"). That is the static behaviour the founder rejected.
4. **Deep or heavy RL platforms.** ReAgent is archived and Azure Personalizer was retired 1 Oct 2026. Both are also overkill without a GPU.
5. **Shared thresholds across countries**, including priors applied silently. Cross-site information enters only as labelled priors with small n0.
6. **Same-language duplicate product pages on several of our domains**, all indexable with identical copy. That matches the doorway and scaled-content examples. Use one primary site with canonical or noindex, or genuinely different B2B content.
7. **Raw impressions in the posterior.** Correct for position (row skipping and middle bias in grids), or hero items are over-credited.
8. **Logging decisions without propensities and pool versions.** That makes OPE impossible later.
9. **Per-visitor IDs joined to purchases without consent** (UK ICO: needs consent). In the EU, link-decorated click tracking is not automatically exempt (EDPB 2/2023 lists URL and pixel tracking in scope).
10. **Exploring on hero slots.** Exploration belongs in the cheaper grid rows and related blocks.
11. **Hard-boost rules with no expiry.** Every vendor recommends timed or time-boxed rules.
12. **Treating Keepa `monthlySold` as available.** Keepa states "most ASINs do not have this value set". The prior must fall back to `salesRankDrops30` and rank percentile.

---

## 9. Open unknowns (needed before build)

1. **Real traffic per site, page type and slot.** All exposure floors in 4.2 must be re-derived from it. If the B2B sites get fewer than about 100 impressions per slot per day, their bandits are prior-dominated and should run at category level only.
2. **Hosting cache behaviour.** Whether Hostinger's LiteSpeed plan supports ESI private blocks, or whether slots must be client-fetched.
3. **Legal sign-off on the Tier A design** for each EU country of operation (CNIL-style exemption vs the EDPB URL-tracking scope), and confirmation of the UK DUAA commencement date.
4. **Base CTR per page type and position.** No public e-commerce benchmark was found. Seed it from the first two weeks of Tier A logs.
5. **Keepa-demand to own-site CTR mapping per country.** This is untested. Expect weak correlation for the B2B sites (Amazon B2C demand ≠ trade demand).
6. **The Chapelle & Li batch-delay results**, at primary level, and Coveo's ART threshold. Both REPORTED only.
7. **Whether the founder wants margin per impression or revenue per session as the reward per site.** Vertex fixes the objective per model, and we should do the same per site.

---

## 10. Sources (all checked 2026-10-25)

- Algolia: https://www.algolia.com/doc/guides/algolia-ai/re-ranking · https://www.algolia.com/doc/guides/algolia-recommend/overview · https://www.algolia.com/doc/guides/sending-events/concepts/event-types.md
- Bloomreach: https://documentation.bloomreach.com/discovery/docs/product-grid-merchandising-1
- Constructor: https://releases.constructor.io/increased-strength-flexibility-for-boost-bury-rules-12XWNi · https://docs.constructor.com/docs/products-search
- Coveo: https://docs.coveo.com/en/1858 · https://docs.coveo.com/en/o5se0523
- Shopify: https://help.shopify.com/en/manual/online-store/search-and-discovery/product-recommendations
- Amazon Personalize: https://docs.aws.amazon.com/personalize/latest/dg/create-recommender-configure-exploration.html · https://docs.aws.amazon.com/personalize/latest/dg/interactions-datasets.html · https://docs.aws.amazon.com/personalize/latest/dg/promoting-items.html
- Vertex AI Search for commerce: https://docs.cloud.google.com/retail/docs/models · https://docs.cloud.google.com/retail/docs/create-models · https://docs.cloud.google.com/retail/docs/user-events
- Bandit papers:
  - https://arxiv.org/abs/1003.0146 · https://ar5iv.labs.arxiv.org/html/2008.07146 · https://arxiv.org/html/2009.06546v2 · https://arxiv.org/html/2602.00943v1 · https://arxiv.org/abs/1810.09558
  - https://arxiv.org/abs/1502.02763 · https://arxiv.org/abs/2111.06929 · https://arxiv.org/abs/1704.06840 · https://arxiv.org/abs/1707.09727
  - https://arxiv.org/abs/1003.5956 · https://arxiv.org/abs/1103.4601 · https://arxiv.org/abs/1812.09338 · https://research.google/pubs/pub46485/ · https://arxiv.org/abs/1506.08839
- Google Search: https://developers.google.com/search/docs/essentials/spam-policies · https://developers.google.com/search/docs/crawling-indexing/canonicalization · https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls · https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites · https://developers.google.com/search/blog/2009/12/handling-legitimate-cross-domain
- Privacy: https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/what-are-the-exceptions/ · https://www.cnil.fr/en/sheet-ndeg16-use-analytics-your-websites-and-applications · https://www.edpb.europa.eu/documents/guideline/guidelines-22023-on-technical-scope-of-art-53-of-eprivacy-directive_en
- Analytics: https://developers.google.com/analytics/devguides/collection/ga4/ecommerce
- Stopping rule: https://www.chrisstucchio.com/blog/2014/bayesian_ab_decision_rule.html
- Libraries (GitHub API): VowpalWabbit/vowpal_wabbit, fidelity/mabwiser, st-tech/zr-obp, online-ml/river, david-cortes/contextualbandits, facebookresearch/ReAgent, facebookresearch/Pearl, microsoft/learning-loop
- Keepa fields: keepacom/api_backend `Product.java`, `Stats.java`
- Retirement and limits: https://azure.microsoft.com/updates/ai-services-personalizer-will-be-retired-on-1-october-2026 · https://supabase.com/docs/guides/functions/limits
