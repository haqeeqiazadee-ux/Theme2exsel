# E5 plan demand matrix: which services earn a place on the website (UK, 2026-10-27)

The founder asked, 2026-10-27: "measure search demand for all the plans discussed in this session so far, rank them
based on a mathematically proven and researched backed matrix ... Each plan has to justify its presence on our
services website backed by real-life demand."

39 plans were measured:
- the 23 on the validated list v2;
- the 10 candidate data packages;
- 5 plans dropped earlier in the session;
- the UK 3PL referral page, added as a candidate on 2026-10-27.

38 are ranked. The dropship bundle is not ranked separately: it is a variant of the one-marketplace set-up and
shares its market.

## The answer

**Earn a page on the services website (KEEP, 13: 12 packages and the 3PL referral page).** Each has at least 1
expected organic order a month from service-seeking search, or 5 or more genuine paid orders in our own history:

| Plan | Price | Justified by |
|---|---|---|
| Account set-up for Amazon, eBay or TikTok Shop | £89 | 78 genuine paid orders; almost no one searches for the service itself |
| Dropship set-up, one marketplace | £149 | 16 paid orders; 6,076 commercial searches a month on the topic |
| 30-day wholesale sourcing + management | £179 | 7 paid orders |
| Marketplace expansion check | £79 | 563 service-seeking searches a month, mostly marketplace fee calculators (2.7 orders/month) |
| 30-day management block, one channel | £149 | 937 agency/management searches a month (4.4 orders/month); 3 paid orders |
| Product research brief | £79 | 342 tool-seeking searches a month (1.6 orders/month); 2 paid orders |
| 30-day private label management | £269 | 6 paid orders |
| Profit passports, 10-pack | £49 | 1,449 profit/fee calculator searches a month (6.8 orders/month) |
| Listing gap report | £39 | 492 Amazon SEO service and keyword-tool searches a month (2.3 orders/month) |
| 30-day PPC block | £99 | 466 PPC agency/service searches a month (2.2 orders/month) |
| Account and margin audit | £99 | 253 consultant/audit searches a month (1.2 orders/month) |
| Fulfilment route plan | £79 | 288 fee-calculator and prep searches a month (1.4 orders/month) |
| UK 3PL referral page (candidate) | free to sellers | 361 e-commerce fulfilment service searches a month (1.7 leads/month); see [the candidate outline](../candidates/UK-3PL-Referral-Page-Candidate-2026-10-27.md) |

**Sold only on another plan's page (ADD-ON, 6).** Each has between 1 order a quarter and 1 a month from search, or
1-4 own sales, or is a variant:

| Plan | Sold on the page of | Evidence |
|---|---|---|
| Supplier price-list analysis £49 | 30-day wholesale sourcing + management | 164 tool-seeking searches (SellerAmp, BuyBotPro): 0.77 orders/month |
| Listing + A+ content £249 | Listing gap report | 98 listing-service searches: 0.46 orders/month |
| Dropship set-up, Amazon + eBay £209 | Dropship set-up, one marketplace | variant; 1 paid order |
| Repricing advice report (candidate) | 30-day management block | 119 repricer-tool searches: 0.56 orders/month |
| 30-day listing watch (candidate) | 30-day management block | 75 Buy Box/rank-tracker tool searches: 0.35 orders/month |
| Reorder forecast (candidate) | 30-day wholesale sourcing + management | 143 seller inventory-software searches: 0.68 orders/month |

The three candidates still need a real-data run before they go on sale.

**Off the website until demand is shown (HOLD, 17):**
- **Current plans (8):** verified supplier report, wholesale set-up, Launch kit, product catalogue edition, brand
  set-up, account appeal, brand target list, single-listing reinstatement.
- **Candidate data packages (7):** portfolio scoreboard, excess stock plan, supplier switch comparison, competitor
  storefront report, launch blueprint, purchase order plan, PPC keyword and budget plan.
- **Dropped plans (2):** restriction and IP check, private label sourcing.

Each HOLD plan has fewer than 71 service-seeking searches a month (the highest is 45) and no genuine own sale.

**Blocked by a business rule, whatever their demand (3):**
- **3PL fulfilment (rate card).** Rule 6, no custody of goods. Its allowed form is the referral page above.
- **Private label launch.** Milestone billing breaks rule 1 and open scope breaks rule 3.
- **FBA reimbursement audit.** M23 is DATA_GAP, and the market charges a share of what is recovered, which rule 4
  bars.

**Two findings to act on:**
- **3PL is justified as a referral page.** Correction of 2026-10-27: the first version of this report said 3PL drew
  5,025 service-seeking searches a month (about 24 orders). That rule counted generic freight and logistics searches
  ("3pl third party logistics") because, unlike every other plan, it had no e-commerce context. With the same context
  rule as the others, e-commerce 3PL demand is 361 service-seeking searches a month (3,819 on the topic), worth about
  1.7 leads a month. That still passes the gate, and the referral page needs no custody of goods.
- **Some HOLD plans sit on large topic demand with almost no service-seeking demand.** Examples: Brand Registry with
  340 commercial searches a month on the topic but 16 for the service, and account suspension with 549 and 21. Those
  topics earn a free guide page that links to a KEEP plan. They don't earn a package page.

## The matrix (generated)

Generated by [e5_demand_matrix_score.py](../pricing/e5_demand_matrix_score.py) from
[raw_2026-10-27.json](../pricing/demand_matrix/raw_2026-10-27.json); full output in
[matrix_2026-10-27.json](../pricing/demand_matrix/matrix_2026-10-27.json).

- **Searches/mo** are commercial-intent UK searches a month, each weighted by its intent probability.
- **Orders/mo** gives low / mid / high gate scenarios.
- **Rank equal / entropy** are the ranks under equal and entropy weights, for comparison.

<!-- generated by e5_demand_matrix_score.py; CRITIC weights {'C1 service-seeking demand': 0.1849, 'C2 topic demand': 0.0986, 'C3 commercial value': 0.1537, 'C4 SEO difficulty': 0.2042, 'C5 trend': 0.1909, 'C6 own orders': 0.1677}; rho(equal)=0.9834; rho(entropy)=0.993 -->
| Rank | Plan | Status | Class | Price | C1 service-seeking/mo | C2 topic/mo | C3 value £/mo | C4 difficulty | C5 trend | C6 own orders | TOPSIS | Rank equal / entropy | Orders/mo (low / mid / high) | Verdict | Website | Top keywords (volume, P commercial) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Account set-up for Amazon, eBay or TikTok Shop | current | C | £89 | 0 | 2,217 | 5,391 | 22 | -39% | 78 | 0.601 | 1 / 1 | 0.00 / 0.00 / 0.00 | **KEEP** (own sales) | KEEP | create ebay seller account (260, 1.00); open amazon seller account (260, 1.00); tiktok shop seller center united kingdom (480, 0.49) |
| 2 | Dropship set-up, one marketplace | current | C | £149 | 17 | 6,076 | 13,114 | 6 | -46% | 16 | 0.564 | 2 / 2 | 0.05 / 0.08 / 0.19 | **KEEP** (own sales) | KEEP | amazon and dropshipping (1300, 0.95); amazon dropshipping (1300, 0.70); dropshipping through amazon (1300, 0.54) |
| 3 | 30-day wholesale sourcing + management | current | B | £179 | 58 | 1,590 | 1,955 | 6 | -36% | 7 | 0.531 | 3 / 3 | 0.16 / 0.27 / 0.64 | **KEEP** (own sales) | KEEP | amazon wholesale (480, 0.73); amazon wholesale uk (210, 0.68); amazon fba wholesale (70, 0.41) |
| 4 | Marketplace expansion check | current | A | £79 | 563 | 40,176 | 89,108 | 20 | +22% | 0 | 0.496 | 4 / 7 | 1.61 / 2.66 / 6.24 | **KEEP** (search) | KEEP | sell on amazon (3600, 0.76); selling fees on ebay (3600, 0.70); charges for selling on ebay (3600, 0.67) |
| 5 | 30-day management block, one channel | current | C | £149 | 937 | 937 | 4,817 | 12 | -49% | 3 | 0.457 | 5 / 5 | 2.68 / 4.42 / 10.38 | **KEEP** (search) | KEEP | amazon marketing agency (90, 0.71); ad agency for amazon (170, 0.31); full service amazon agency (50, 0.81) |
| 6 | Supplier price-list analysis | current | A | £49 | 164 | 1,287 | 1,870 | 6 | -5% | 0 | 0.455 | 7 / 8 | 0.47 / 0.77 / 1.82 | **ADD-ON** (search (quarterly)) | ADD-ON | buybotpro (320, 0.88); selleramp extension (40, 0.84); selleramp sas uk (90, 0.56) |
| 7 | Product research brief | current | A | £79 | 342 | 3,159 | 4,811 | 12 | -38% | 2 | 0.450 | 6 / 6 | 0.98 / 1.61 / 3.79 | **KEEP** (search) | KEEP | good products to sell on amazon (480, 0.83); best products to sell on amazon (210, 0.93); great products to sell on amazon (210, 0.81) |
| 8 | Verified supplier report | current | B | £149 | 16 | 760 | 1,371 | 29 | +19% | 0 | 0.428 | 8 / 9 | 0.05 / 0.08 / 0.18 | **HOLD** (none) | HOLD | wholesale suppliers for resellers uk (260, 0.98); amazon wholesale suppliers (50, 0.97); uk wholesale suppliers for amazon fba (50, 0.96) |
| 9 | 30-day private label management | current | C | £269 | 36 | 36 | 0 | 18 | -52% | 6 | 0.398 | 11 / 4 | 0.10 / 0.17 / 0.40 | **KEEP** (own sales) | KEEP | amazon brand management companies (10, 0.99); amazon brand management services (10, 0.96); private label management (10, 0.87) |
| 10 | 3PL fulfilment (rate card) | dropped | C | - | 361 | 3,819 | 52,115 | 3 | -60% | 0 | 0.394 | 9 / 10 | 1.03 / 1.70 / 4.00 | **KEEP** (search) | BLOCKED: rule 6 (custody of goods); stays a partner-warehouse referral | fulfilment ecommerce (2900, 0.69); ecommerce fulfilment services (110, 0.95); ecommerce fulfilment uk (170, 0.81) |
| 11 | UK 3PL referral page (partner warehouses) | candidate | A | - | 361 | 3,819 | 52,115 | 3 | -60% | 0 | 0.394 | 10 / 11 | 1.03 / 1.70 / 4.00 | **KEEP** (search) | KEEP | fulfilment ecommerce (2900, 0.69); ecommerce fulfilment services (110, 0.95); ecommerce fulfilment uk (170, 0.81) |
| 12 | Profit passports, 10-pack | current | A | £49 | 1,449 | 1,449 | 3,730 | 23 | -41% | 0 | 0.362 | 12 / 13 | 4.14 / 6.84 / 16.05 | **KEEP** (search) | KEEP | fba fees calculator (210, 0.97); fba calculator revenue (260, 0.77); amazon fba costs calculator (210, 0.84) |
| 13 | Wholesale set-up for Amazon | current | C | £149 | 7 | 315 | 256 | 2 | -47% | 0 | 0.356 | 16 / 15 | 0.02 / 0.03 / 0.08 | **HOLD** (none) | HOLD | ungated products on amazon (30, 0.65); best amazon ungating service (10, 0.69); brand approval on amazon (20, 0.65) |
| 14 | Listing gap report | current | A | £39 | 492 | 1,246 | 4,678 | 12 | -65% | 0 | 0.353 | 13 / 12 | 1.41 / 2.32 / 5.45 | **KEEP** (search) | KEEP | amazon seo service (110, 0.58); seo optimization amazon (260, 0.46); seo amazon (260, 0.39) |
| 15 | 30-day PPC block | current | C | £99 | 466 | 1,510 | 9,778 | 16 | -61% | 0 | 0.344 | 14 / 14 | 1.33 / 2.20 / 5.16 | **KEEP** (search) | KEEP | amazon ppc agencies (90, 0.99); amazon ppc marketing (320, 0.48); amazon ppc management agency (50, 0.82) |
| 16 | Account and margin audit | current | B | £99 | 253 | 253 | 1,026 | 13 | -52% | 0 | 0.343 | 17 / 16 | 0.72 / 1.19 / 2.80 | **KEEP** (search) | KEEP | amazon consultant services (30, 0.90); amazon marketing consultant (50, 0.30); amazon seo consultant (30, 0.42) |
| 17 | Fulfilment route plan | current | A | £79 | 288 | 1,068 | 2,164 | 18 | -47% | 0 | 0.342 | 15 / 17 | 0.82 / 1.36 / 3.19 | **KEEP** (search) | KEEP | amazon uk fba fees calculator (720, 0.34); fba fees amazon (480, 0.31); fba vs fbm (70, 0.69) |
| 18 | Launch kit | current | C | £549 | 9 | 20 | 0 | 2 | -47% | 0 | 0.338 | 22 / 19 | 0.03 / 0.04 / 0.10 | **HOLD** (none) | HOLD | best amazon launch service (10, 0.94); amazon product launch (20, 0.37); amazon product launch date (10, 0.33) |
| 19 | Product catalogue edition | current | A | £39 | 23 | 108 | 195 | 11 | -42% | 0 | 0.333 | 19 / 20 | 0.07 / 0.11 / 0.26 | **HOLD** (none) | HOLD | list your product on amazon (10, 0.99); where to buy wholesale products to sell on amazon (20, 0.92); wholesale products to sell on amazon (20, 0.91) |
| 20 | Repricing advice report | candidate | A | £39 | 119 | 562 | 1,674 | 16 | -52% | 0 | 0.329 | 18 / 18 | 0.34 / 0.56 / 1.32 | **ADD-ON** (search (quarterly)) | ADD-ON | informed repricer (90, 0.85); ascent repricer (50, 0.46); best repricing software (10, 0.97) |
| 21 | Portfolio scoreboard | candidate | A | £49 | 43 | 104 | 358 | 18 | -38% | 0 | 0.319 | 21 / 22 | 0.12 / 0.20 / 0.48 | **HOLD** (none) | HOLD | amazon seller analytics software (10, 0.83); amazon seller analytics tools (10, 0.82); amazon small business empowerment report (10, 0.79) |
| 22 | Restriction and IP check (M07) | dropped | A | - | 10 | 44 | 0 | 19 | -24% | 0 | 0.311 | 24 / 23 | 0.03 / 0.05 / 0.12 | **HOLD** (none) | HOLD | list of gated and ungated categories on amazon (10, 0.47); selling hazmat on amazon (10, 0.62); hazmat products list amazon (10, 0.30) |
| 23 | Excess stock plan | candidate | A | £49 | 27 | 419 | 1,030 | 13 | -59% | 0 | 0.310 | 20 / 21 | 0.08 / 0.13 / 0.30 | **HOLD** (none) | HOLD | sell excess stock uk (70, 1.00); amazon cloud storage fees (50, 0.84); amazon fba liquidation companies (10, 0.97) |
| 24 | Supplier switch comparison | candidate | A | £49 | 0 | 49 | 51 | 18 | -30% | 0 | 0.296 | 28 / 24 | 0.00 / 0.00 / 0.00 | **HOLD** (none) | HOLD | alternative clothing suppliers (10, 0.99); alternative power suppliers (10, 0.99); alternative clothing wholesale suppliers (10, 0.98) |
| 25 | Listing + A+ content | current | C | £249 | 98 | 287 | 529 | 24 | -49% | 0 | 0.289 | 23 / 25 | 0.28 / 0.46 / 1.08 | **ADD-ON** (search (quarterly)) | ADD-ON | amazon listing optimization service (20, 0.88); a plus content amazon (40, 0.84); best amazon listing optimization service (10, 0.93) |
| 26 | Competitor storefront report | candidate | A | £79 | 45 | 69 | 0 | 17 | -45% | 0 | 0.289 | 30 / 27 | 0.13 / 0.21 / 0.50 | **HOLD** (none) | HOLD | amazon competitor analysis (10, 0.95); amazon competitor research tool (10, 0.93); amazon competitor analysis tool free (10, 0.91) |
| 27 | Brand set-up for Amazon | current | C | £149 | 16 | 340 | 23 | 47 | -15% | 0 | 0.277 | 26 / 26 | 0.05 / 0.08 / 0.18 | **HOLD** (none) | HOLD | amazon brand store design services (10, 0.93); benefits of amazon brand registry (20, 0.92); amazon brand registry services (10, 0.67) |
| 28 | 30-day listing watch | candidate | A | £49 | 75 | 736 | 331 | 26 | -51% | 0 | 0.275 | 25 / 28 | 0.21 / 0.35 / 0.83 | **ADD-ON** (search (quarterly)) | ADD-ON | amazon buy box (260, 0.96); amazon buy box tool (10, 1.00); winning buy box amazon (20, 1.00) |
| 29 | Private label launch (milestones) | dropped | C | £2499 | 8 | 554 | 325 | 21 | -47% | 0 | 0.273 | 27 / 29 | 0.02 / 0.04 / 0.09 | **HOLD** (none) | BLOCKED: rules 1 and 3 (milestone billing, open-ended scope); returns only as a prepaid fixed-scope package | amazon private label (110, 0.33); amazon private label services (10, 0.82); amazon private label brands (20, 0.78) |
| 30 | Account appeal | current | C | £499 | 21 | 549 | 130 | 39 | -27% | 0 | 0.264 | 29 / 30 | 0.06 / 0.10 / 0.23 | **HOLD** (none) | HOLD | amazon intellectual property rights infringement appeal (20, 0.97); amazon plan of action late shipment example (30, 0.60); amazon suspension experts (10, 0.74) |
| 31 | Brand target list | current | A | £79 | 0 | 28 | 0 | 18 | -41% | 0 | 0.258 | 32 / 31 | 0.00 / 0.00 / 0.00 | **HOLD** (none) | HOLD | online wholesale marketplace for retailers & brands (10, 0.96); best brands to sell on amazon (10, 0.95); amazon wholesale brands (10, 0.91) |
| 32 | Launch blueprint | candidate | A | £79 | 0 | 28 | 0 | 18 | -41% | 0 | 0.258 | 33 / 32 | 0.00 / 0.00 / 0.00 | **HOLD** (none) | HOLD | amazon fba product launch strategy (10, 0.96); amazon product launch strategy (10, 0.78); amazon fba launch strategy (10, 0.45) |
| 33 | Single-listing reinstatement | current | C | £199 | 0 | 0 | 0 | 18 | -47% | 0 | 0.242 | 36 / 33 | 0.00 / 0.00 / 0.00 | **HOLD** (none) | HOLD | why is my amazon listing suppressed (10, 0.00); why is amazon listing suppressed (10, 0.00); what is suppressed listing on amazon (10, 0.00) |
| 34 | Purchase order plan | candidate | A | £49 | 0 | 0 | 0 | 18 | -47% | 0 | 0.242 | 37 / 34 | 0.00 / 0.00 / 0.00 | **HOLD** (none) | HOLD | inventory planning amazon (10, 0.00) |
| 35 | Reorder forecast | candidate | A | £49 | 143 | 271 | 110 | 42 | -51% | 0 | 0.225 | 31 / 35 | 0.41 / 0.68 / 1.59 | **ADD-ON** (search (quarterly)) | ADD-ON | amazon fba inventory management software (20, 0.98); amazon seller inventory management software (20, 0.93); inventory management for amazon sellers (20, 0.86) |
| 36 | FBA reimbursement audit (M23, DATA_GAP) | dropped | A | - | 66 | 185 | 164 | 43 | -49% | 0 | 0.212 | 34 / 36 | 0.19 / 0.31 / 0.74 | **HOLD** (none) | BLOCKED: M23 is DATA_GAP and the market fee is a share of recovery (rule 4) | fba reimbursement software (10, 1.00); fba reimbursement tool (10, 0.99); fba reimbursement service (10, 0.96) |
| 37 | Private label sourcing, per product | dropped | C | £299 | 7 | 78 | 80 | 39 | -37% | 0 | 0.206 | 35 / 37 | 0.02 / 0.03 / 0.08 | **HOLD** (none) | HOLD | amazon product sourcing service (10, 0.69); ecommerce product sourcing (10, 0.97); product sourcing for amazon fba (10, 0.93) |
| 38 | PPC keyword and budget plan | candidate | A | £49 | 13 | 97 | 184 | 40 | -51% | 0 | 0.179 | 38 / 38 | 0.04 / 0.06 / 0.14 | **HOLD** (none) | HOLD | amazon ppc cost calculator (10, 0.76); amazon ppc keyword tool (10, 0.52); best amazon ppc strategy (10, 0.92) |
| - | Dropship set-up, Amazon + eBay | current | C | £209 | - | - | - | - | - | 1 | - | - | - | **ADD-ON** (variant of Dropship set-up, one marketplace (KEEP)) | ADD-ON | - |

## How the matrix works

### 1. Demand data

- **DataForSEO Labs `keyword_suggestions`** (one of the five approved providers), for UK (location 2826) in
  English.
  - 179 seed phrases across the 39 plans (the referral page reuses the 3PL seeds); the seeds are in [e5_plan_catalogue.py](../pricing/e5_plan_catalogue.py).
  - Each seed returns the tracked phrases that contain it, highest volume first, up to 100.
  - The 64 seeds that hit 100 were re-fetched to 500.
  - That gave 22,321 phrase records.
- **DataForSEO Labs `search_intent`** gave intent probabilities for 10,044 phrases with volume that passed the
  filters in force at fetch time.
- **Cost:** $7.69 in total, read from the API responses. No errors.
- **Own sales** come from the paid-only extract `e5_sales_paid_bands_2026-10-27.json`: status paid, unit price
  above £1, and the £1.20 A+ test line excluded.

### 2. Relevance rules

A phrase counts towards a plan only if it passes all of these. They are stated in the catalogue and apply the same
way to every plan.

- **Global exclusions:** jobs, logins, courses, books, news, share prices and non-UK countries.
- **Seller context:** for most plans the phrase must be about selling on a marketplace (Amazon, eBay, TikTok, FBA,
  marketplace, e-commerce, Seller Central) *and* about the plan's own topic.
- **Consumer and false-friend exclusions:** a first pass counted "cheaper energy supplier uk", "car for sell on
  ebay" and "full suspension mountain bike amazon". The rules now exclude such phrases.
- **Close variants count once:** each Labs `core_keyword` cluster contributes only its highest-volume member.

This leaves 5,521 relevant keywords across the 38 ranked plans. The relevance rules are deliberately conservative,
and every one is written out in the catalogue so it can be challenged.

### 3. Buyer intent

- **P (commercial intent)** is the Labs probability that a search is commercial or transactional.
- **Service-seeking.** A relevant phrase is service-seeking when it asks for someone to do the job: agency,
  service, consultant, expert, specialist, freelancer, hire, management, provider. For data plans it also counts
  when it asks for a tool or report that does the job: tool, software, calculator, checker, tracker, template,
  report, list, scanner, analysis, extension, dashboard.
- **Only service-seeking demand feeds the gate.** Topic demand ("sell on ebay cost") shows the size of the problem,
  but not intent to buy a service.

### 4. Criteria

| Criterion | Definition | Direction | CRITIC weight |
|---|---|---|---|
| C1 service-seeking demand | Σ volume × P over service-seeking phrases | higher is better | 18.5% |
| C2 topic demand | Σ volume × P over all relevant phrases | higher is better | 9.9% |
| C3 commercial value | Σ volume × P × CPC (USD → GBP at ECB 0.7503) | higher is better | 15.4% |
| C4 SEO difficulty | demand-weighted Labs keyword difficulty, 0-100 | lower is better | 20.4% |
| C5 12-month trend | OLS slope of ln(monthly volume), annualised, shrunk toward the median | higher is better | 19.1% |
| C6 own paid orders | genuine paid lines for the plan's own products | higher is better | 16.8% |

- **Transform.** C1, C2, C3 and C6 are heavy-tailed, so they enter as ln(1 + x).
- **C3 as advertiser value.** CPC enters as revealed advertiser value. In Google's position auction, equilibrium
  bids track what a click is worth to the advertiser (Varian 2007; Edelman, Ostrovsky & Schwarz 2007).
- **Missing difficulty.** Six plans have no Labs difficulty score; they take the median, 17.8, so they neither
  gain nor lose on that criterion.
- **Trend shrinkage.** t = median + (raw − median) × V / (V + 100), where V is topic demand. This is the
  empirical-Bayes logic of Efron & Morris (1975): it stops a +27% swing on 44 searches outranking a measured fall
  on 4,000. The median raw trend across plans with at least 100 searches is −47.1% a year.

### 5. Weights and ranking

- **Weights: CRITIC** (Diakoulaki, Mavrotas & Papayannakis 1995). Each weight is set from the data: a criterion's
  spread times its disagreement with the others, so two criteria that say the same thing are not counted twice.
- **Entropy weights were tried first.** They put 63% on own orders, simply because 32 of the 38 plans have none.
  That is a known sparsity artefact of entropy weighting, so entropy is kept only as a check.
- **Rank: TOPSIS** (Hwang & Yoon 1981), each plan's relative closeness to the ideal plan and distance from the
  worst.

### 6. Robustness

The ranking does not depend on the weighting method:

| Comparison with the primary (CRITIC) rank | Spearman ρ |
|---|---|
| Equal weights | 0.983 |
| Entropy weights | 0.993 |
| Leave out C1 / C2 / C3 / C4 / C5 / C6 | 0.943 / 0.998 / 0.987 / 0.818 / 0.915 / 0.872 |

The weakest case is dropping SEO difficulty (0.818). Every ρ is at least 0.81.

### 7. The demand gate (absolute, separate from the rank)

The rank orders the plans; the gate decides whether a plan belongs on the website. The gate is:

> expected organic orders a month = C1 × CTR × CR

- **CTR = 18.17%**, the mean click-through rate of Google positions 1-3. A Sistrix study of 80 million keywords
  put them at 28.5%, 15% and 11%
  ([Search Engine Journal on the Sistrix study](https://www.searchenginejournal.com/google-first-page-clicks/)).
- **CR = 2.6%**, the median landing-page conversion for business services across 6,357 pages
  ([Unbounce](https://unbounce.com/industry/business-services/)).

**Verdicts:**
- **KEEP:** at least 1 expected order a month (C1 ≥ 212), or at least 5 genuine own paid orders.
- **ADD-ON:** at least 1 expected order a quarter (C1 ≥ 71), or 1-4 own orders. The plan is sold on its parent's
  page only.
- **HOLD:** otherwise.

**Sensitivity.** "Low" uses position 3 only (CTR 11%) with the 2.6% CR. "High" uses CTR 18.17% with Unbounce's 2024
commercial and professional services median of 6.1%.
- Seven plans would change verdict between the low and high scenarios: supplier price-list analysis, research
  brief, route plan, Listing + A+, audit, repricing, reorder forecast.
- They are on the borderline and the 60-day test settles them.
- Every other verdict holds in both scenarios.

## What changes

- **The services website** shows the 12 KEEP packages and the 3PL referral page as their own pages, in data-first order: class A first, then B,
  then C, and by demand rank within each class. This is the regenerated priority table in the pricing report.
- **ADD-ON plans** appear only on their parent's page.
- **HOLD plans leave the website.** Their prices stay on file, and a plan returns when it shows demand: either
  service-seeking searches cross the gate on a later measurement, or it gets 3 paid orders through a parent page or
  a freelancer marketplace.
- **The Launch kit is HOLD,** with only 9 service-seeking searches a month. Its parts are sold separately where they
  qualify: research brief KEEP, listing + A+ ADD-ON, brand set-up HOLD, verified supplier report HOLD.
- **Data first still holds.** Class A gives five KEEP plans and one ADD-ON. The two class A HOLDs (catalogue and
  brand target list) have no measurable service-seeking demand.

## Limitations

- **Search is one demand channel.** Freelancer marketplaces, Amazon's Service Provider Network, referrals and AI
  assistants are not in these numbers. The account set-up shows why this matters: 78 people bought it, yet almost no
  one searches for it as a service.
- **Volumes are Google Ads buckets.** Labs rounds them (10, 20, 30, ...), so values of 10 a month are coarse.
- **AI Overviews lower organic click-through.** The CTR figures come from pre-AI-Overview studies, so the mid
  scenario may overstate orders. The low scenario is the hedge.
- **Tool-seeking demand converts below the median.** Calculators and extensions are usually free. Profit passports
  and the route plan rely on calculator searches, so their pages must sell "done for you" (first passport free).
- **One market's searches can count for two plans.** Fee-calculator searches, for example, count for both the
  passports and the route plan. Each plan's demand is its own market and is not additive across plans.
- **The trend is uniformly negative** (median −47.1% a year). It may be a real fall in UK seller-topic searching, or
  a change in how Google reports volumes; the matrix only uses it relatively.
- **Intent probabilities are modelled** by DataForSEO Labs, not observed.

## Reproduce

```bash
python research/merchandising/pricing/e5_demand_matrix_fetch.py
```

```bash
python research/merchandising/pricing/e5_demand_matrix_fetch.py --deepen
```

```bash
python research/merchandising/pricing/e5_demand_matrix_score.py
```

```bash
python research/merchandising/pricing/e5_validation_tables.py
```

The two fetch commands cost money (about $7.70 together). The scoring and table steps are local and free.

## References

- Diakoulaki, D., Mavrotas, G. and Papayannakis, L. (1995). Determining objective weights in multiple criteria
  problems: the CRITIC method. *Computers & Operations Research* 22(7), 763-770.
- Hwang, C.-L. and Yoon, K. (1981). *Multiple Attribute Decision Making: Methods and Applications.* Springer.
- Efron, B. and Morris, C. (1975). Data analysis using Stein's estimator and its generalizations. *Journal of the
  American Statistical Association* 70, 311-319.
- Varian, H. R. (2007). Position auctions. *International Journal of Industrial Organization* 25(6), 1163-1178.
- Edelman, B., Ostrovsky, M. and Schwarz, M. (2007). Internet advertising and the generalized second-price auction.
  *American Economic Review* 97(1), 242-259.
- Sistrix CTR study (2020), via [Search Engine Journal](https://www.searchenginejournal.com/google-first-page-clicks/).
- Unbounce conversion benchmarks, [business services](https://unbounce.com/industry/business-services/).
- DataForSEO Labs API: `keyword_suggestions` and `search_intent` (UK 2826).
