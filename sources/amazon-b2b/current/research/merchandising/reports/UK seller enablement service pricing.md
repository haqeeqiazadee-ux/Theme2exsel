> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Lift seller packages off the freelancer floor

## VALIDATED LIST v2: will it sell? (founder instruction 2026-10-27, corrected after Codex QA round 1)

The founder asked, 2026-10-27: "validate this pricing strategy once again to ensure they will really sell. feel free
to add anything from the list you left out ... maybe also worth looking at the 65 workflows." Codex QA round 1
(`qa/e5-pricing-codex-20261027/VERDICT.md`) failed v1 with 9 P1, 11 P2 and 1 P3 findings. The founder then said: "Apply all the
confirmed fixes, cut the five packages to the 1.5x rule, then run one Codex re-check." This is v2. The round-1 fix
map is at the end of this section.

This list supersedes the 16-package "least strings" list below. It keeps that list's rules 1-6 and 8 unchanged.
Rule 7 (no bundles) is relaxed for two bundles, because the founder asked for left-out items to come back. A bundle
is allowed only if each part is delivered on its own and refunded on its own.

The eight rules:
1. One-off and prepaid.
2. Nothing renews.
3. A fixed deliverable for every price.
4. No outcome promises.
5. We never hold the seller's money, stock or passwords. Hands-on work runs through the marketplace's own
   user-permissions feature: the seller invites us and removes us afterwards.
6. No custody of goods.
7. Bundles are allowed only if every part stands alone.
8. One VAT-inclusive price per package, the same on every site.

### The evidence used

- **Own sales, paid-only** (itsprime.co.uk). Sources:
  [e5_sales_paid_bands_2026-10-27.json](../pricing/e5_sales_paid_bands_2026-10-27.json) and the all-status
  [e5_sales_history_2026-10-27.json](../pricing/e5_sales_history_2026-10-27.json). "Paid" means status
  `wc-processing` or `wc-completed`. Lines priced at £1.00 or less are treated as tests or zero-value and excluded.
  One more line is excluded as a test: product 31386, "A+ Product Listing & Content Optimisation", 1 paid line at
  £1.20. That is a service whose market price starts at about £225, and it has no other sale. With it excluded,
  Listing + A+ has no genuine sale and is priced on the MARKET basis.
  - **Orders and customers.** 582 orders in total: 170 paid, 368 unpaid, 43 lost, 1 other. They came from 245
    distinct customers, 126 of whom paid. These are counts of distinct billing emails; no emails leave the server.
  - **Set-ups.** There are 78 genuine paid set-up lines:
    - Amazon Professional 23 at £59;
    - Amazon Seller Account Creation 31 (23 at £29 and 8 at £49);
    - Amazon Individual 21 at £29;
    - eBay 2 at £49;
    - TikTok Shop 1 at £99.

    The highest set-up price anyone paid is £99, but that is one TikTok Shop sale. For Amazon set-ups it is £59.
    The £59 and £29 products sold similar numbers, but they are different products with uncontrolled traffic. That
    is directional evidence, not a measure of how buyers react to price.
  - **Highest service prices.** The highest genuine paid service price was £178.80: private label management, 2
    sales. Wholesale sourcing + management sold 7 times at £118.80. Private label management sold 6 genuine lines:
    3 at £99, 1 at £129 and 2 at £178.80.
  - **Monthly products went unpaid more often.** 66 of their 94 order lines were left unpaid (70.2%), against 82
    of 186 for set-ups (44.1%). The monthly products counted are product IDs 24375, 24373, 39256, 26362, 37449,
    39260, 24379 and 45020. The set-ups are 39251, 39239, 39246, 45002, 39258, 39249 and 39244.
  - **Bank transfer never converted.** All 239 bank-transfer orders ended unpaid (238) or lost (1); none was paid.
    167 of the 170 paid orders were by card or PayPal (Square 50, PayPal 55, Worldpay 35, Stripe 27); 3 have no
    method recorded. Stripe also has 100 unpaid orders, so card checkout is necessary but not sufficient.
- **UK Google demand.** One DataForSEO call: 78 keywords, location 2826, $0.09
  ([e5_keyword_demand_2026-10-27.json](../pricing/e5_keyword_demand_2026-10-27.json)).
  - Volumes are monthly averages.
  - **CPC is in US dollars** (DataForSEO documents `cpc` as USD whatever the location). It is converted at the ECB
    reference rate for 27 Oct 2026: 1 USD = £0.7503.
  - Close variants with identical volume, CPC and monthly series are counted once ("amazon seller account setup" /
    "set up amazon seller account", 260 each).
  - Search totals are overlapping, broad proxies for interest. They do not count buyers.
- **Market comparators** are mostly offshore freelancer list prices and review-card price bands, usually in USD. They
  show supply and some completed orders, not UK buyers at our price. Sources:
  [demand_validation_and_report_prices.md](../research_notes/UK%20seller%20enablement%20service%20pricing/demand_validation_and_report_prices.md)
  and [amazon_services_prices.md](../research_notes/UK%20seller%20enablement%20service%20pricing/amazon_services_prices.md).
- **The 65 workflows.** The readiness source is the demo-off matrix of 23 Sep 2026,
  [LANE_B_PER_ID_READINESS.json](../../../reports/fable_crm_closure_20260924/LANE_B_PER_ID_READINESS.json)
  (`readiness_20260923`).
  - 49 are LIVE_PROVED and 16 are DATA_GAP: M06, M17, M20, M22, M23, M27, M34, M36, M56-M63.
  - All 12 workflows used below are LIVE_PROVED: M01, M02, M03, M04, M07, M08, M14, M15, M24, M26, M31, M37. Their
    sources were 0-27 days old on 23 Sep; M15's clock is unknown.
  - Readiness is not batch capability. No workflow package goes on sale until one real-data run at the advertised
    size has passed. Workflows run on market data or files the seller uploads, never on a connection to the seller's
    account.

**The price rule** (computed by [e5_validation_tables.py](../pricing/e5_validation_tables.py); output in
[e5_validation_tables_2026-10-27.md](../pricing/e5_validation_tables_2026-10-27.md)):
- **SALES.** Where we have genuine paid sales of the same scope, the price may not exceed 1.5 times the highest
  genuine paid price, rounded up to the next price ending in 9.
- **MARKET.** Where we don't, the price may not exceed the middle of a cited comparator band.
- **PILOT.** Where neither exists, the price is set by scope, labelled a pilot, and is the first to move in the
  60-day test.
- Workflow packages are priced against the tools they replace, not against agency hours.

### Data first: priority by delivery class (founder instruction, 2026-10-27)

The founder said: "make sure all services that are based on selling data or are derived from data are prioritized
compared to the ones that need manual human input from a physical VA." Every package now carries a delivery
class, and the class decides its priority.

- **A, DATA (8 packages).** Generated by live workflows from market data or the buyer's uploaded file. A person
  only spot-checks the output.
- **B, DATA + REVIEW (3 packages).** A generated output plus one bounded human step.
- **C, MANUAL (12 packages).** A person's hours are the product.

The priority table below is generated by
[e5_validation_tables.py](../pricing/e5_validation_tables.py). The ordering is class first, then the demand rank
within the class. The Website column is the demand gate.

| Priority | Package | Class | Price inc VAT | Human input | Demand rank (of 38) | Website |
|---|---|---|---|---|---|---|
| 1 | Marketplace expansion check | A | £79 | QA spot-check only | 4 | KEEP |
| 2 | Supplier price-list analysis | A | £49 | QA spot-check only | 6 | ADD-ON on 30-day wholesale sourcing + management |
| 3 | Product research brief | A | £79 | QA spot-check only | 7 | KEEP |
| 4 | Profit passports, 10-pack | A | £49 | QA spot-check only | 12 | KEEP |
| 5 | Listing gap report | A | £39 | QA spot-check only | 14 | KEEP |
| 6 | Fulfilment route plan | A | £79 | QA spot-check only | 17 | KEEP |
| 7 | Product catalogue edition | A | £39 | none (instant download) | 19 | HOLD |
| 8 | Brand target list | A | £79 | QA spot-check only | 31 | HOLD |
| 9 | 30-day wholesale sourcing + management | B | £179 | 2 generated analyses + weekly generated checks; account edits by a person | 3 | KEEP |
| 10 | Verified supplier report | B | £149 | authorisation checks with suppliers | 8 | HOLD |
| 11 | Account and margin audit | B | £99 | generated audit + 30-min call | 16 | KEEP |
| 12 | Account set-up for Amazon, eBay or TikTok Shop | C | £89 | screen-share session | 1 | KEEP |
| 13 | Dropship set-up, one marketplace | C | £149 | screen-share session | 2 | KEEP |
| 14 | Dropship set-up, Amazon + eBay | C | £209 | two screen-share sessions | 2.5 | ADD-ON on Dropship set-up, one marketplace |
| 15 | 30-day management block, one channel | C | £149 | account work over 30 days | 5 | KEEP |
| 16 | 30-day private label management | C | £269 | listing + PPC work over 30 days | 9 | KEEP |
| 17 | Wholesale set-up for Amazon | C | £149 | account work + approval applications | 13 | HOLD |
| 18 | 30-day PPC block | C | £99 | campaign work over 30 days | 15 | KEEP |
| 19 | Launch kit | C | £549 | mostly manual parts (brand set-up, listing & A+) | 18 | HOLD |
| 20 | Listing + A+ content | C | £249 | copywriting + A+ design | 25 | ADD-ON on Listing gap report |
| 21 | Brand set-up for Amazon | C | £149 | Brand Registry submission + Brand Store page | 27 | HOLD |
| 22 | Account appeal | C | £499 | plan of action writing | 30 | HOLD |
| 23 | Single-listing reinstatement | C | £199 | appeal writing | 33 | HOLD |

**Demand gate (founder instruction, 2026-10-27).** The founder said every plan must "justify its presence on our
services website backed by real-life demand". Measured UK search demand and our own sales, ranked by an
entropy-checked CRITIC-weighted TOPSIS matrix, are in
[E5 plan demand matrix 2026-10-27.md](E5%20plan%20demand%20matrix%202026-10-27.md). The result:
- **KEEP, 12 packages, each with its own page.** Each has at least 1 expected organic order a month from
  service-seeking search, or 5 or more genuine own paid orders.
- **ADD-ON, 3 packages, sold only on a parent's page:**
  - supplier price-list analysis, on the wholesale block's page;
  - Listing + A+, on the listing gap report's page;
  - the dropship bundle, on the one-marketplace set-up's page.
- **HOLD, 8 packages, off the website until demand shows:** catalogue edition, brand target list, verified supplier
  report, wholesale set-up, brand set-up, Launch kit, account appeal and single-listing reinstatement. Their prices
  stay on file.
- **Pre-sell and free pages.** The pre-sell pairings above apply only where both packages are on the site. Topics
  with demand but no service-seeking searches (Brand Registry, suspension) get free guide pages that link to KEEP
  packages.

**What priority means in practice:**

1. **Launch order.**
   - **Class A** goes on sale once card checkout, the VAT setup, the Keepa licence check and its own real-data
     run are done. It needs no VA.
   - **Class B** follows once its human step has a named owner.
   - **Class C** opens only within VA hours confirmed for the week. The page shows them as places per week. When
     the week is full, the page shows the next start date, and no payment is taken for a full week.
2. **Placement.**
   - Class A takes the services hero, the first row of every services page and every cross-sell slot.
   - Class C sits below them, under "Done for you".
   - In the EDMC (contract t2x-edmc/1.0, slot seams), delivery class is a hard ordering gate. Placement learning
     reorders packages only within a class, never across classes.
3. **Data leads into manual work.** Each manual package page offers the data product that comes before it:

   | Manual package | Data product offered first |
   |---|---|
   | Account set-up | profit passports |
   | Wholesale set-up | supplier price-list analysis |
   | Dropship set-up | marketplace expansion check |
   | Listing + A+ | listing gap report |
   | Management blocks | account and margin audit |

   An appeal gets no pre-sell, because its buyers are urgent.
4. **The free entry is data, not a call.** The free item is now an instant profit passport. The 20-minute call
   is optional, on request.
5. **Channels lead with class A.** Fiverr and PeoplePerHour gigs, the SPN listing and the organic pages all start
   with class A. Delivery is fast, costs no VA hours, and reviews build sooner. The organic pages target the
   data-intent searches: tool navigation 2,930 a month, profit calculators 1,460, "sell on ..." 2,670.
6. **Capacity goes to data first.**
   - Keepa, not VA time, is what limits class A. Class A has first claim on the E5 share of the Keepa allowance.
   - The cap of 10 workflow reports a week rises as soon as token use per report has been measured.

**Trade-off disclosed.** The only package with proven volume is a manual one: the account set-up, with 78
genuine sales. Putting data first does not take it off sale. It caps the set-up at confirmed VA hours and places
it below the data products.

**Where manual packages can lean on data** (proposed, not applied):
- **Audit.** The written audit is generated from M24. With the call optional, it could move to class A.
- **Management and wholesale blocks.** The weekly health and price checks can come from M09, M10 and M21. The VA
  then only makes edits and handles cases.
- **PPC block.** Sell the PPC keyword and budget plan below first.

**Candidate data packages.** These run on LIVE_PROVED workflows that are not yet on the list (readiness matrix 23
Sep 2026).
- Each uses only the approved providers (Keepa, DataForSEO, Apify), FMS supplier prices, or the buyer's own
  uploaded file.
- Prices are proposed PILOT prices. Demand has not been measured.
- None goes on sale until it passes a real-data run at the advertised size.

| Candidate | Workflows (sources) | Buyer gives | Proposed pilot price |
|---|---|---|---|
| PPC keyword and budget plan | M13 + M15 (DataForSEO) | product list with margins | £49 |
| Competitor storefront report (top 20 products, with passports) | M33 + M01 (Keepa, Apify) | one competitor seller's storefront | £79 |
| 30-day listing watch (up to 20 ASINs, weekly email, ends by itself) | M09 + M21 + M32 (Keepa, Apify, DataForSEO) | ASIN list | £49 |
| Repricing advice report (up to 50 SKUs) | M10 (Keepa, Apify) | SKU list with costs | £39 |
| Reorder forecast (up to 50 SKUs) | M11 (FMS, DataForSEO) | SKU list with stock and lead times | £49 |
| Excess stock plan | M12 (uploaded file) | inventory report | £49 |
| Supplier switch comparison (up to 20 SKUs) | M28 (FMS) | SKU list with current costs | £49 |
| Purchase order plan | M05 + M29 (FMS, Keepa, DataForSEO) | SKU list and budget | £49 |
| Launch blueprint (data-only plan) | M16 + M26 (uploaded file, market data) | product brief and target market | £79 |
| Portfolio scoreboard | M25 (uploaded file) | listings report | £49 |

**Candidate: UK 3PL referral page** (added 2026-10-27). A free page that introduces sellers to up to three vetted
partner warehouses. A partner pays a one-off fee only when an introduced seller becomes its paying client, meaning
the seller has paid two months of that partner's invoices. The fee is £50 / £300 / £900 / £1,000 + VAT by the seller's
orders-a-month band (0-99 / 100-499 / 500-1,999 / 2,000+). It is a proposed 3% pilot share of illustrative first-year
pick-and-pack billing, capped at £1,000, and was Codex-checked on 2026-10-27. The founder chose this model on 2026-10-27
and delegated the amount. It is rule 6's referral, with no
custody of goods, and passes the demand gate (KEEP: 361 service-seeking searches a month). Outline, referral
model and partner checklist: [UK-3PL-Referral-Page-Candidate-2026-10-27.md](../candidates/UK-3PL-Referral-Page-Candidate-2026-10-27.md).

Keepa cost per candidate is to be measured. Offer data, which M09, M10, M21 and M33 use, costs more tokens than a
basic request.

**Live workflows left out:**
- M19, because it needs account connections.
- M35, M38, M53 and M54, because they are metered APIs that renew (rule 2).
- M18 and M30, because they overlap M26 or are an internal report.
- M39-M52, M55, M64 and M65, because they are internal platform and scraper plumbing.

### Validated list v2

| Package | Class | **Price inc VAT** (ex VAT) | Basis | UK searches/month: service-intent; related (intent) | Evidence anyone buys | Was: 16-list → v1 |
|---|---|---|---|---|---|---|
| Supplier price-list analysis (M03 + M04 + M07) | A | **£49** (£40.83) | PILOT | no volume returned for the queried service terms ("supplier list analysis", "wholesale list scanning"); 2,930 for DIY tools (navigation) | BuyBotPro £11.95-£99.95/month ex VAT (DIY tool); no done-for-you per-list offer found | new |
| Profit passports, 10-pack (M01) | A | **£49** (£40.83) | PILOT | 1,460 free-calculator intent | free calculators dominate; first passport free, instantly | new |
| Marketplace expansion check (M26) | A | **£79** (£65.83) | PILOT | 2,670 beginner "sell on ..." | no priced comparator | new |
| Product research brief (M31 + M01) | A | **£79** (£65.83) | SALES | 50 | 2 paid at £34.80 and £58.80 | £149 → £79 |
| Listing gap report (M14 + M15) | A | **£39** (£32.50) | PILOT | 330 listing/A+ | no priced comparator | new |
| Fulfilment route plan (M37) | A | **£79** (£65.83) | PILOT | 70 advice ("fba vs fbm"); 580 seek a warehouse (operator) | no priced comparator | 3PL dropped → £79 |
| Brand target list (M08) | A | **£79** (£65.83) | PILOT | 30 | no priced comparator | new |
| Product catalogue edition (dated download) | A | **£39** (£32.50) | PILOT | 20 | unverified supplier lists $4.99-£47 | £99 → £39 |
| Account and margin audit (M24 on uploaded reports + call) | B | **£99** (£82.50) | MARKET | 80 | free audits common | £149 → £99 |
| Verified supplier report (M02 + M04 + FMS) | B | **£149** (£124.17) | PILOT | 170 | tools and unverified lists only | £299 → £149 |
| 30-day wholesale sourcing + management (2 supplier-list analyses) | B | **£179** (£149.17) | SALES | 550 wholesale (broad) | 7 paid at £118.80 | £499 → £349 → **£179** |
| Account set-up for Amazon, eBay or TikTok Shop | C | **£89** (£74.17) | SALES | 500; plus 320 "how to set up tiktok shop" (DIY) | 78 genuine paid at £29-£99 | £99 → £89 |
| Dropship set-up, one marketplace | C | **£149** (£124.17) | SALES | none measured; 1,780 how-to, 3,500 supplier-seeking | eBay 5 paid at £99; Amazon 11 paid at £59 | £199 → £149 |
| Dropship set-up, Amazon + eBay (bundle) | C | **£209** (£174.17) | SALES | as above | 1 paid at £139 | dropped → £249 |
| Wholesale set-up for Amazon (+ up to 3 approval applications) | C | **£149** (£124.17) | MARKET | 70 ungating/approval; 480 "amazon wholesale" (broad) | ungating gigs common | £199 → £149 |
| Brand set-up for Amazon (Brand Registry submission + one Brand Store page) | C | **£149** (£124.17) | MARKET | 10; 1,990 Brand Registry (mostly DIY/info, low competition) | enrolment-only gigs $20-$100; bundled work $110-$930 | £249 → £149 |
| Listing + A+ content (per product) | C | **£249** (£207.50) | MARKET | 330 | A+ gigs with many reviews (seller-wide counts) | £249 → £249 |
| 30-day management block, one channel | C | **£149** (£124.17) | SALES | 510 | eBay and TikTok management 3 paid at £99 | £299 → £249 → **£149** |
| 30-day PPC block (seller's ad spend up to £1,500) | C | **£99** (£82.50) | MARKET | 180 | busiest PPC gig $100-$200/month (672 reviews, buyers' location unknown) | £299 → £199 → **£99** |
| 30-day private label management (up to 5 products) | C | **£269** (£224.17) | SALES | - | 6 genuine paid at £99-£178.80 | £599 → £449 → **£269** |
| Single-listing reinstatement | C | **£199** (£165.83) | MARKET | in the above | freelance $255 to specialist $1,000 | £199 → £199 |
| Account appeal | C | **£499** (£415.83) | MARKET | 170 (urgent) | freelance $205 to specialist $2,500 | £499 → £499 |
| Launch kit (bundle: brand set-up + research brief + verified supplier report + listing & A+) | C | **£549** (£457.50) | PILOT | - | parts £626 bought separately | dropped → £549 |
| Free profit passport, instant (20-min call optional, on request) | - | **free** | - | - | free calculators and free calls are the norm | was a 20-min consultation |

That is 23 priced packages and a free instant profit passport, ordered by delivery class (A data, B data + review,
C manual; see "Data first" above). Bold prices in the last column are the five cut to the rule in v2.

**Rule check** (generated). Every SALES price passes on its pooled same-package anchor, and every MARKET price
passes. 9 packages are PILOT. Three channel exceptions are disclosed below the table.

| Package | Price | Anchor | Ceiling | Ratio |
|---|---|---|---|---|
| Account set-up | £89 | highest paid £99.00 (TikTok Shop, 1 of 78; Amazon's highest is £59) | £149 | 0.90x |
| Dropship, one marketplace | £149 | £99.00 (eBay, 5 of 16; Amazon's highest is £59) | £149 | 1.51x |
| Dropship bundle | £209 | £139.00 (1 of 1) | £209 | 1.50x |
| Research brief | £79 | £58.80 (1 of 2) | £89 | 1.34x |
| 30-day management | £149 | £99.00 (3 of 3) | £149 | 1.51x |
| 30-day wholesale sourcing + management | £179 | £118.80 (7 of 7) | £179 | 1.51x |
| 30-day private label management | £269 | £178.80 (2 of 6) | £269 | 1.50x |
| Wholesale set-up | £149 | MARKET £97-£397, middle £247 | £247 | - |
| Brand set-up | £149 | MARKET $110-$930 = £82.53-£697.78, middle £390.16 | £390 | - |
| Listing + A+ | £249 | MARKET £225-£520, middle £372.50 | £372 | - |
| Audit | £99 | MARKET £100-£250, middle £175 | £175 | - |
| Appeal | £499 | MARKET $205-$2,500 = £153.81-£1,875.75, middle £1,014.78 | £1,014 | - |
| Reinstatement | £199 | MARKET $255-$1,000 = £191.33-£750.30, middle £470.81 | £470 | - |
| 30-day PPC | £99 | MARKET $100-$200 = £75.03-£150.06, middle £112.55 | £112 | - |

Three channel exceptions are disclosed. Each package has one price for every marketplace, so the anchor is the
highest genuine sale across the package's channels. Where one channel's own sales imply a lower ceiling, that
channel is named here and steps down first if its orders stall.
- **Account set-up, Amazon.** The £99 anchor is a single TikTok Shop sale. Against the Amazon volume anchor of
  £59, the ceiling is £89, which is the price.
- **Account set-up, eBay.** eBay set-up sold 2 at £49, so its own ceiling is £79 (1.5 × £49 = £73.50, rounded up
  to a price ending in 9). The £89 price is above it.
- **One-marketplace dropship.** Its £99 anchor is eBay. Amazon dropship sold at £59, so if Amazon dropship orders
  stall, it is the first package to step down.

**Ex-VAT** is price ÷ 1.2, VAT at 20%: £39 → £32.50, £49 → £40.83, £79 → £65.83, £89 → £74.17, £99 → £82.50,
£149 → £124.17, £179 → £149.17, £199 → £165.83, £209 → £174.17, £249 → £207.50, £269 → £224.17, £499 → £415.83,
£549 → £457.50. Ex-VAT is revenue before acquisition, delivery, payment fees and refunds; it is not profit.

**What changed against the 16-package list:**
- **Twelve prices came down:**
  - account set-up £99 → £89;
  - wholesale set-up £199 → £149;
  - brand set-up £249 → £149;
  - dropship £199 → £149;
  - research brief £149 → £79;
  - catalogue £99 → £39;
  - verified supplier £299 → £149;
  - audit £149 → £99;
  - management £299 → £149;
  - PPC £299 → £99;
  - wholesale sourcing + management £499 → £179;
  - private label management £599 → £269.
- **Unchanged:** listing + A+, appeal, reinstatement and the free consultation.
- **Workflow packages:** six are new (supplier list analysis, profit passports, brand target list, listing gap
  report, fulfilment route plan, marketplace expansion check), and the research brief is rebuilt on M31 + M01.
- **Back as bundles:** the dropship two-marketplace bundle and a no-management Launch kit.
- **3PL** returns as a route plan, not custody of stock.

### What each price buys (fixed deliverables)

**Founder, 2026-10-28: "data services should be done in minutes rather than days".** The website now advertises class A data reports in minutes: profit passports about 5, listing gap report and route plan about 10, expansion check and research brief about 15, and supplier analysis about 30. The audit's written part takes about 30 minutes, and the wholesale block's first analysis about 30. Each has a stated ceiling of 2 hours at busy times. Inputs come from the checkout order note. The times assume Keepa's 5 tokens a minute; 100 fresh lookups take about 20 minutes. They hold only once checkout-to-workflow delivery is automated, so that is now a launch condition for each class A package. The day-based turnarounds in the tables below are superseded for class A.

All turnaround times are working days from payment and receipt of the buyer's input. The hours budget is ex-VAT
revenue ÷ £40, an assumption to be measured in the pilot, not a measured cost. For class A it is a ceiling, not a
plan: a person only spot-checks the output. Reports are for the UK marketplace,
dated, and priced in GBP.

**Workflow reports (class A, plus the verified supplier report, class B)**

| Package | Buyer gives | We deliver | Turnaround | Limits and shortfall | Hours budget |
|---|---|---|---|---|---|
| Supplier price-list analysis | supplier file (CSV or XLSX, EAN or ASIN + cost, up to 500 lines) | spreadsheet: each line matched to a UK product with fees, profit, margin, sales rank and a restriction/IP flag; unmatched lines listed | 3 days | up to 100 lines not already in our Keepa store are looked up fresh; the rest are matched from the store or listed as unmatched | 1.0 h |
| Profit passports, 10-pack | 10 ASINs or EANs + buy price | one passport each: fees, VAT, profit, margin, demand, competition, restriction flag | 2 days | the buyer chooses the products | 1.0 h |
| Research brief | a category and budget | 10 opportunities we find, each with a passport | 5 days | discovery is what separates it from passports | 1.6 h |
| Catalogue edition | nothing | dated download of the current qualified product list (count and date shown before purchase) | instant | not updated after purchase | 0.8 h |
| Brand target list | a category | 50 brands or distributors selling in it, with a public UK contact route | 5 days | names to contact; no supply or authorisation claim | 1.6 h |
| Verified supplier report | up to 3 products or brands | up to 3 suppliers whose authorisation we checked (brand's authorised list, distributor confirmation or invoice chain; method stated), with FMS price | 10 days | each supplier we cannot verify is refunded at £49.67 (a third of the price) | 3.1 h |
| Listing gap report | 1 ASIN | gap list against the top 3 competitors: title, bullets, images, A+, keywords, price | 2 days | | 0.8 h |
| Fulfilment route plan | up to 20 SKUs with sizes and weights | cost per unit for FBA, FBM, 3PL (published rates or quotes) and TikTok FBT | 3 days | no booking and no stock handling | 1.6 h |
| Marketplace expansion check | up to 20 products | fit on Amazon UK, eBay UK and TikTok Shop UK: fees, demand, competition, restrictions | 3 days | | 1.6 h |

**Set-ups (class C)**

| Package | Buyer gives | We deliver | Turnaround | Limits and shortfall | Hours budget |
|---|---|---|---|---|---|
| Account set-up | ID and business documents, on a screen-share | one seller account set up with the seller at the keyboard | session within 5 days | up to 2 h on screen-share; marketplace fees paid by the seller; no promise of approval | 1.9 h |
| Wholesale set-up | brand invoices or supplier documents | account set up for wholesale; up to 3 category or brand approval applications prepared | 5 days | no promise of approval | 3.1 h |
| Brand set-up | a registered or pending trade mark (filing fees paid by the seller to the IPO) | Brand Registry submission and one Brand Store home page | 7 days | trade mark filing not included | 3.1 h |
| Dropship set-up | as account set-up | one marketplace set up for dropshipping, plus a written seller-of-record checklist | 5 days | | 3.1 h |
| Dropship bundle | as above | two marketplaces (Amazon and eBay), each delivered on its own | 5 days each | an undelivered marketplace is refunded at £104.50 | 4.4 h |

**Hands-on work (class C, except the audit and wholesale block, class B)**

| Package | Buyer gives | We deliver | Turnaround | Limits and shortfall | Hours budget |
|---|---|---|---|---|---|
| Listing + A+ content | 1 ASIN plus product facts and images | title, bullets, description, back-end keywords and standard A+ (up to 5 modules) | 7 days | 2 revision rounds; the seller uploads, or grants listing access | 5.2 h |
| Account and margin audit | uploaded business report, fee preview and inventory report; 30-min call | written audit: health, fees, margin by SKU, top 10 fixes | 5 days | | 2.1 h |
| Account appeal | the suspension notice and account facts | plan of action and supporting documents for one submission | 3 days | no outcome promise; a further submission is a new purchase | 10.4 h |
| Single-listing reinstatement | the listing notice | one listing appeal pack | 2 days | as above | 4.1 h |
| 30-day management, one channel | user access granted by the seller | 4 weekly health checks, up to 5 listing edits, up to 2 support cases, one end report | 30 days | | 3.1 h |
| 30-day PPC | ads console access granted by the seller | restructure up to 5 existing or new campaigns, 4 weekly optimisation passes (bids, negatives, search terms), one end report | 30 days | ad spend up to £1,500, paid by the seller to the marketplace | 2.1 h |
| 30-day wholesale sourcing + management | supplier files plus user access | 2 supplier-list analyses (as above) and a weekly reorder and price check on up to 20 SKUs | 30 days | the old "20 vetted opportunities" obligation is removed | 3.7 h |
| 30-day private label management | user and ads access | weekly listing and PPC pass on up to 5 products (ad spend up to £1,500), one end report | 30 days | | 5.6 h |
| Launch kit | as each part | the four parts, each on its own turnaround | per part | an undelivered part is refunded at its separate price × 549/626 | 11.4 h |

**The packages don't overlap:**
- **Passports:** the buyer names the products.
- **Research brief:** we find the products.
- **Supplier-list analysis:** screens the buyer's own supplier file.
- **Brand target list:** gives names to contact.
- **Verified supplier report:** checks authorisation.

**Refunds.** Part-refunds are capped in total at the amount paid. The last part-refund takes any penny left over,
so three £49.67 supplier refunds total £149.00, not £149.01. If nothing at all was delivered, the full price is
refunded.

No package costs less than the separately sold parts it includes, except the two declared bundles. For example,
the wholesale block's two included analyses are worth £98 bought separately, against a block price of £179.

**Seller access.** We never receive passwords or one-time codes. Hands-on blocks use the marketplace's own
user-permissions feature: Seller Central user permissions, Amazon Ads user access, and each other channel's own
user feature. That feature is checked at onboarding. Where a channel has none, the block is advice-only and the
seller makes the changes. The seller removes our access when the block ends.

### Paid search: where it can pay

Cost per buyer = CPC in GBP ÷ conversion. Conversion is assumed, not measured: 2% (cautious) and 4% (optimistic).
"Left after ads" is ex-VAT revenue minus that cost; it must still pay for delivery. These figures come from
[e5_validation_tables_2026-10-27.md](../pricing/e5_validation_tables_2026-10-27.md), which has every package.

| Package | Keyword (CPC USD → GBP) | Cost per buyer 2% / 4% | Left after ads 2% / 4% |
|---|---|---|---|
| Launch kit | amazon brand registry ($9.38 → £7.04) | £351.89 / £175.95 | £105.61 / £281.55 |
| Dropship bundle | amazon dropshipping ($4.46 → £3.35) | £167.32 / £83.66 | £6.85 / £90.51 |
| Listing + A+ | amazon a+ content ($8.24 → £6.18) | £309.12 / £154.56 | -£101.62 / £52.94 |
| Private label management | amazon account management ($9.29 → £6.97) | £348.51 / £174.26 | -£124.34 / £49.91 |
| Dropship, one marketplace | amazon dropshipping ($4.46 → £3.35) | £167.32 / £83.66 | -£43.15 / £40.51 |
| Verified supplier report | private label suppliers uk ($4.48 → £3.36) | £168.07 / £84.03 | -£43.90 / £40.14 |
| Expansion check | sell on amazon uk ($2.96 → £2.22) | £111.04 / £55.52 | -£45.21 / £10.31 |
| Account set-up | amazon seller account setup ($3.73 → £2.80) | £139.93 / £69.97 | -£65.76 / £4.20 |
| 30-day PPC | amazon ppc management ($33.55 → £25.17) | £1,258.63 / £629.31 | -£1,176.13 / -£546.81 |

At 2% conversion, only the Launch kit and the dropship bundle cover their ad cost. At 4%, eight packages do. The
other fifteen lose money on ads even at 4%. So paid search is a capped test for the Launch kit (and the bundle)
once conversion is measured, not the default channel.

### Channels to sell through, as hypotheses with their costs

| Channel | Cost and condition | What it is for |
|---|---|---|
| Organic and AI-answer pages | content work; no ad cost | Brand Registry (1,990 searches/month, low competition) and TikTok Shop set-up (420) are the openings |
| Amazon Service Provider Network | free listing, but providers must apply and are vetted by Amazon | set-ups and listing work |
| Fiverr and PeoplePerHour | platform commission on every order (Fiverr keeps 20% of each order; check PeoplePerHour's current rate) | reviews build here; buyers choose on review counts |
| Previous customers | 126 paying and 245 total distinct customers; contact only those with marketing consent | set-up buyers moving up to reports and blocks |
| Cross-sell at checkout | none | a £49 list analysis or £39 gap report leads to the done-for-you package |

None of these channels has a measured cost per buyer yet. Each is measured in the pilot.

### Conditions before launch

1. **Card payments on yousell.online.** None of the 239 bank-transfer orders was paid. Card fees are a cost to
   budget, and card checkout still lost 100 Stripe orders, so the checkout is a friction fix to test, not a cure.
2. **Apply the VAT setup.** The founder confirmed on 2026-10-27 that the business is VAT-registered. Pages show
   "includes VAT at 20%". The ex-VAT business price is never more prominent than the VAT-inclusive headline.
3. **Check the Keepa licence.** Its terms must allow derived reports to be sold to clients.
4. **Keepa capacity: 5 tokens a minute, shared with the pump and daily jobs.**
   - Reports read the Supabase Keepa store first.
   - Fresh lookups are capped at 100 per report. That is about 100 tokens, assuming roughly 1 token per product
     for a basic request (to be confirmed on our plan), or 20 minutes of the allowance.
   - At 10 reports a week that is at most 1,000 tokens, 2.0% of the 50,400 tokens a week the allowance gives.
   - Workflow reports stay capped at 10 a week until token use per report is measured.
5. **One real-data run per workflow package**, at the advertised size, before it goes on sale.
6. **The 16 DATA_GAP workflows stay off the list.** M23 FBA reimbursement audit is in demand, with the market
   charging 25% of what's recovered, but it is not live and would need a performance fee (rule 4).
7. **Package names follow Amazon's partner marketing guidelines** (last updated 29 Sep 2026; checked 27 Oct 2026).
   - A name describes work *for* a marketplace and never starts with "Amazon".
   - Every page carries: "We are an independent service provider and are not affiliated with or endorsed by
     Amazon."

### Consumer cancellation rights at checkout

Many buyers act for their business and are then not consumers, but the checkout treats everyone as one.

- **Services** (set-ups, reports made to the buyer's input, 30-day blocks, appeals) fall under Consumer Contracts
  Regulations 2013 reg 36.
  - Work starts inside the 14 days only if the buyer ticks an unticked box expressly asking for it.
  - A consumer who cancels pays a proportionate amount for work already done, but only if three conditions hold
    (reg 36(4) is subject to reg 36(6)):
    - the consumer made that express request;
    - before the contract was made, we gave the cancellation information (Schedule 2(l));
    - we also gave the information that a proportionate amount would be payable (Schedule 2(n)).

    If any of the three is missing, nothing is owed for work done inside the cancellation period. The product page
    and checkout must therefore show both pieces of information before payment.
  - Once a service is fully performed, the right to cancel ends, but only if the buyer acknowledged that when
    asking us to start.
- **Digital content** (the catalogue edition, a ready-made download) falls under reg 37. Before the download the
  buyer must:
  - give express consent to immediate supply;
  - acknowledge that this ends the right to cancel.

  We then send a confirmation recording both, by email. Without all three, the consumer owes nothing for the
  download. This needs its own checkbox, separate from the service "start my work now" box.

### How to check it sells after launch (60 days)

- **Keep the price fixed.** One price per package, unchanged for 60 days, the same on every site (parity guard).
  Only qualified visits count: UK traffic, excluding bots and our own.
- **Step down one price** after at least 300 qualified visits with no paid order. At a genuine 1% conversion, that
  happens by chance only 4.9% of the time; at 100 visits it would be 36.6%.
- **Step up one price** only when all of these hold:
  - at least 10 paid orders;
  - conversion above 5% over at least 200 visits;
  - refunds and cancellations at or below 10%, counted 14 days after the latest order;
  - the hours actually spent within the hours budget.
- **Fix the page and scope first** when a package has at least 10 paid orders and more than 30% are refunded or
  cancelled (counted the same way). The price stays put.
- **Price steps:** £39, £49, £79, £89, £99, £149, £179, £199, £209, £249, £269, £349, £449, £499, £549.
- **No "was/now" advertising.** A price change is never advertised as a reduction unless the higher price was
  genuinely charged first (DMCC and CMA pricing rules). "£626 if bought separately" is allowed on the Launch kit,
  because each part is sold separately at that price.

### Codex QA round 1: fix map

| Finding | Fix in v2 |
|---|---|
| F01 CPC currency | CPC labelled USD, converted at ECB 0.7503 (27 Oct 2026); memory `dataforseo-cpc-is-usd` |
| F02 "ads lose money on every one-off" | replaced by a per-package table: ads cover their cost at 4% for 8 packages and at 2% for 2 |
| F03 £59 highest set-up | paid-only extract: £99 TikTok Shop (1 sale), £59 Amazon (23 sales) |
| F04 rule 7 contradicted | rule 7 relaxed openly; bundle parts delivered and refunded separately |
| F05 account access | seller-granted user permissions, never passwords; advice-only fallback |
| F06 1.5x exceptions | five prices cut; every SALES price now passes the generated rule check |
| F07 wrong paid ranges | ranges rebuilt from paid-only lines (unit > £1) |
| F08 eleven vs twelve | twelve, listed |
| F09 digital consent | separate reg 37 box for the download; reg 36 for services |
| F10 workflow evidence | cites the 23 Sep readiness matrix; real-data run before sale |
| F11 counts and grain | 78 genuine paid set-up lines; 582 orders = 245 customers, 126 paying |
| F12 elasticity claim | called directional |
| F13 demand intent | service-intent split from DIY, navigation and operator searches; close variants counted once |
| F14 market evidence | basis column SALES / MARKET / PILOT; USD converted; comparator limits stated |
| F15 delivery cost | hours budget per package; Keepa token arithmetic and caps |
| F16 deliverables | deliverable table with inputs, outputs, turnaround, limits, shortfall refunds; overlaps fenced |
| F17 channels | channel costs and conditions; payment-method evidence; consent rule kept |
| F18 test rule | minimum samples (300 / 10 orders / 200 visits), refund maturation, hours check |
| F19 VAT | registration confirmed by the founder 2026-10-27; ex-VAT labelled revenue |
| F20 Amazon naming | names re-worded; disclaimer; policy date verified as 29 Sep 2026 |
| F21 "#14" reference | replaced by package names |

### Codex QA round 2 (final): fix map

Round 2 (`qa/e5-pricing-codex-20261027/round2/VERDICT.md`) found 0 round-1 findings NOT_FIXED (16 fixed, 5
partly fixed), plus 5 new P1 findings and 1 new P2. All six are fixed below and checked by the controller; there is
no third Codex round. The P2 residuals of the partly fixed findings are in `reports/codex_backlog.md`.

| Finding | Fix |
|---|---|
| R2-N01 set-up breakdown | Amazon Seller Account Creation is 23 at £29 and 8 at £49 |
| R2-N02 £1.20 A+ line | product 31386 excluded as a test, with the reason; Listing + A+ stays MARKET |
| R2-N03 proportionate charge | the reg 36(6) conditions and the Schedule 2(l)/(n) disclosures added |
| R2-N04 null read as 0 | "no volume returned for the queried service terms" |
| R2-N05 round-1 count | 9 P1, 11 P2, 1 P3 |
| R2-N06 refund pennies | part-refunds capped at the amount paid; last part takes the residual; full refund if nothing delivered |
| F06 residual (eBay set-up) | eBay's own £79 ceiling disclosed as a third channel exception |

---

## Superseded 2026-10-27 by the validated list above: least strings attached (founder instruction, 2026-10-27)

The founder asked, 2026-10-27: "pick the prices in a way that there is least strings attached from our end." This
list supersedes the 21-package recommendation below. The evidence sections that follow still stand.

"Least strings attached" is read as: every sale is a clean transaction with as few obligations on us, and as few
conditions on the buyer, as possible. Eight rules follow from that:

1. **One-off and prepaid in full at checkout.** No invoices on account, no milestones, no deposits.
2. **Nothing auto-renews.** Ongoing help is sold as a prepaid **30-day block** that ends by itself. The buyer simply
   buys another if they want more. Without renewal there is no subscription contract under the 2027 rules: no
   renewal reminders, no renewal cooling-off, no cancel-button build. There are also no notice periods, minimum terms
   or exit fees to administer.
3. **A fixed, countable deliverable for every price.** Something we hand over, not an open-ended service.
4. **No outcome promises.** No guarantees, no performance fees, no share of sales or profit, and no "free
   re-submission" loops.
5. **We never hold the seller's money, stock or credentials.** Ad spend, platform fees, trade marks, samples, freight
   and stock are paid by the seller directly to the third party. Set-ups are done with the seller on a screen-share,
   so their account and verification stay theirs.
6. **No custody of goods.** 3PL leaves our price list and becomes a referral to a partner warehouse. Holding stock
   brings liability for loss, damage, insurance and storage.
7. **No bundles that tie several deliveries together.** The £2,499 private label launch and the dropshipping bundle
   are dropped. A buyer assembles the same thing from single packages.
8. **One price per package, VAT included,** shown identically on every site.

What we can't remove: consumers' 14-day cancellation right on one-off services. The checkout keeps an unticked
"start my work now" box. That is the statutory minimum, not a condition of ours.

| # | Package (for Amazon / eBay / TikTok Shop) | Price inc VAT | Ex-VAT | Fixed deliverable (the whole obligation) | Seller pays others directly |
|---|---|---|---|---|---|
| 1 | Account set-up: Amazon, eBay or TikTok Shop (each) | **£99** | £82.50 | one guided set-up session on screen-share plus document checklist; the account is the seller's | platform plan and fees |
| 2 | Wholesale account set-up for Amazon | **£199** | £165.83 | the set-up session plus up to 3 category/brand approval applications prepared and submitted; approval is Amazon's decision | stock |
| 3 | Brand account set-up for Amazon | **£249** | £207.50 | the set-up session plus a Brand Registry application prepared and submitted | UK trade mark (from £205) |
| 4 | Supplier dropshipping set-up, per marketplace | **£199** | £165.83 | seller-of-record check of one UK supplier's dropship terms, up to 25 listings and the shipping/returns templates, delivered once; no ongoing sync by us | supplier stock, marketplace fees |
| 5 | Product research brief | **£149** | £124.17 | written brief with 10 scored opportunities for one marketplace and one model | - |
| 6 | Product catalogue edition (dated) | **£99** | £82.50 | a one-off download of the current scored catalogue; no ongoing access to maintain | - |
| 7 | Listing and A+ content, per ASIN | **£249** | £207.50 | title, bullets, description, back-end terms and standard A+ modules for one ASIN, from the seller's images | photography |
| 8 | Supplier sourcing report, per product | **£299** | £249.17 | up to 3 supplier quotes with MOQ and landed cost to the UK; sample rounds are arranged by the seller | samples, freight |
| 9 | Account audit | **£149** | £124.17 | 60-minute call plus a written action plan | - |
| 10 | Account appeal | **£499** | £415.83 | one plan of action with documents, prepared and submitted; no outcome promised; a re-submission is a new purchase | - |
| 11 | Listing (ASIN) reinstatement | **£199** | £165.83 | the same, for one ASIN | - |
| 12 | 30-day management block: Amazon wholesale, eBay or TikTok Shop (one channel) | **£299** | £249.17 | 30 days of work on one channel, up to 25 listing changes, plus a written report at day 30; ends automatically | ad spend, stock, platform fees |
| 13 | 30-day PPC block (Amazon Sponsored Ads) | **£299** | £249.17 | 30 days of campaign work on up to £3,000 of the seller's own monthly ad spend, report at day 30; ends automatically | ad spend (billed by Amazon) |
| 14 | 30-day wholesale sourcing and management block | **£499** | £415.83 | the #12 scope plus a batch of 20 vetted wholesale opportunities; ends automatically | stock, bought in the seller's own name |
| 15 | 30-day private label management block | **£599** | £499.17 | 30 days of work on up to 10 ASINs, PPC on up to £3,000 of ad spend, report at day 30; ends automatically | ad spend, content, photography |
| 16 | Consultation | **free** | - | 20-minute scoping call; no obligation either way | - |

Changes from the 21-package list:

| Package | Change | Why |
|---|---|---|
| Monthly retainers | become **non-renewing 30-day blocks** at the same prices | no subscription duties; nothing to cancel; no unpaid "monthly" orders left open |
| Private label launch £2,499 | **dropped** | a multi-month, milestone-billed obligation; packages 3, 5, 7, 8 and 15 cover it à la carte |
| Dropshipping bundle £299 | **dropped** | #4 bought twice |
| Product catalogue | 90-day pass becomes a **dated one-off edition** | no access period to maintain |
| Private label sourcing | **£399 → £299** | sample-round coordination removed from our scope |
| Appeals | **no included re-submission** | no open-ended loop |
| 3PL rate card | **dropped; referral to a partner warehouse** | no custody of stock |

All 16 packages can sell straight at checkout, because none renews and each is prepaid. The booked call becomes
optional, a free consultation, not a gate.

That needs **card payment on yousell.online**. Today it takes bank transfer only, which left most monthly orders
unpaid on itsprime.co.uk. It also needs the **VAT setup** (`scripts/oneshot/yousell_vat_setup.py`, not applied yet).

The founder should still time the first ten jobs per package (see "VAT status moves the founder's net..." below). A
fixed deliverable that overruns is repriced, never re-scoped mid-job.

---

The founder should publish **21 packages at one price each**, set at the low end of what credible UK providers charge rather than at the freelancer floor where the founder's own sales sit. The headline prices are **£99** for a guided account set-up on Amazon, eBay or TikTok Shop; **£199 and £249** for the Amazon wholesale and brand variants; **£149** for a product research brief; **£249 per ASIN** for listing and A+ content; **£299 a month** for wholesale, eBay, TikTok Shop or PPC management; **£499 a month** for wholesale sourcing plus management; **£599 a month** for private-label management; **£2,499** for a fixed-scope private-label launch; and **£499** per account appeal. 3PL is sold from a published rate card, the consultation stays free, and no published package takes a share of sales. On itsprime.co.uk the same work sold for £29-£59 (set-ups) and £99-£149 (retainers). Retainer orders were left unpaid **73%** of the time, against **44%** for set-ups, so recurring and high-ticket work should be sold through a booked call with the price still on the page, while one-off set-ups stay at checkout. Each headline is the amount the buyer pays: VAT-inclusive if the founder is VAT-registered, with any ex-VAT business price no more prominent than it. No mandatory fee may sit outside the headline, the pattern that cost the AA a **£4.2m** penalty in April 2026. Every retainer should run rolling monthly with no set-up fee and no exit fee. Under the subscription rules that start on **1 January 2027**, the minimum total is then one month's fee, and the new build shrinks to a reminder email every 6 months and an online cancel button. One-off packages need a 14-day start-early consent at checkout. At least 32 WooCommerce product IDs collapse into this list: the Individual, Professional and Starter set-up variants merge, the "for starters" We Source We Manage lines and the £10 yousell.online price are retired, the three dropshipping products become one seller-of-record set-up, and "Winning Products" loses its name. The founder's VAT status changes the net and the business-price line, not the headline. The unknown delivery hours are the larger risk: at £40 an hour, the prices buy about 2 hours of work for a £99 set-up and 12 to 15 hours a month for the £599 retainer.

## Own-site prices sat at the freelancer floor, and retainers stalled at checkout

The itsprime.co.uk order history, from 20 November 2024 to 22 June 2026, is the only direct evidence of what these packages sell for. It describes a business pricing at the bottom of the market. About 400 service order lines produced **137 paid lines worth £6,899**, roughly **£360 a month**. Including goods, the site took £11,874 of paid revenue across 170 orders ([internal sales history](../pricing/e5_sales_history_2026-10-27.json)). Account set-up is the volume product. 76 of the paid lines were Amazon set-ups, at **£29 (Individual), up to £49 (Amazon Seller Account Creation) and £59 (Professional)**. Professional at £59 drew slightly more paid orders (23) than Individual at £29 (21). The sample is small, but it suggests buyers in this range do not simply pick the cheaper option. The higher-priced listings found no buyers. "Amazon Account Management" at £199 had three orders, none paid. "Pay Per Click Ads (Business)" at £449 and "Amazon Private Label Full Package" at £250 each had one order, unpaid ([internal sales history](../pricing/e5_sales_history_2026-10-27.json)).

Retainers behave like enquiries rather than purchases. Across 156 orders for management and We Source We Manage products, **22% were paid and 73% were left on hold or pending**. For set-ups, 43% were paid and 44% left unpaid. TikTok Shop Management at £99 a month was paid for once in nine orders, We Source We Manage (Private Label) three times in 20, and the "Amazon Wholesale" package nine times in 58 ([internal sales history](../pricing/e5_sales_history_2026-10-27.json)). The payment route explains part of this. itsprime.co.uk now accepts bank transfer only, 239 of its orders used it, and an unpaid bank-transfer order sits "on hold" by default ([execution pack](../decisions/S9-S17-Execution-Pack-2026-10-25.md)). That friction hits set-ups as well, though, so the gap between 44% and 73% unpaid is the signal: buyers commit to a fixed one-off fee at checkout and treat a monthly fee as the start of a conversation. Dropshipping carries a different warning. One order in five was cancelled, failed or refunded, rising to **30% for Amazon Dropshipping**, the highest loss rate of any package. That fits buyers who expected the retail-to-retail dropshipping both marketplaces ban, though the order lines record no reasons, so this is an inference.

The market prices the same work several times higher. Freelancers on PeoplePerHour offer Seller Central set-up for $50-$245, about £37-£181 ([PeoplePerHour](https://www.peopleperhour.com/hire-freelancers/amazon-seller-central)). A UK consultancy charges £1,500 to take over an account and £2,500 for a launch build ([RippleEffect](https://www.rippleeffect.agency/pricing)). Between those ends, the research inferred from published points that a package of registration, verification coaching and a Brand Registry application is defensible at about **£150-£350 ex VAT**. For wholesale management, offshore providers on Amazon's Service Provider Network (SPN) start at **£15-£150 a month** ([Amazon SPN UK](https://sellercentral.amazon.co.uk/gspn/searchpage/Account%20Management?ref_=sc_gspn_alst-anm&localeSelection=en_GB)). Clients of one UK small agency report paying **£200-£800 a month, averaging £500** ([Clutch](https://clutch.co/profile/ecommerce-intelligence-chris-turton-ecommerce)). Brand management runs to **£2,500 a month plus a commission falling from 4% to 1.5% of sales**, which comes to 8.5% of sales at £50,000 a month ([RippleEffect](https://www.rippleeffect.agency/pricing)). eBay sells its own account management at **£399 and £599 a month ex VAT**, with a 3-month minimum ([eBay UK](https://pages.ebay.co.uk/pro-trader-plus/)). Against those figures, a £99 monthly retainer is a fifth to a quarter of the UK small-agency band. It buys about two hours of work a month at £40 an hour, too little to run a TikTok Shop or a wholesale account.

Two defects compound the low prices. The first is that the same package carries several prices across the estate. Amazon account creation appears at £10 on yousell.online and at £29, £49, £99 and £149 elsewhere; private-label account management appears at £99, £125, £129 and £499 ([canonical map](../decisions/E5-Canonical-Map-2026-10-27.md); [execution pack](../decisions/S9-S17-Execution-Pack-2026-10-25.md)). The second is VAT. The older order lines at **£34.80, £58.80, £118.80, £154.80 and £178.80 are exactly £29, £49, £99, £129 and £149 plus 20%**, so the store once added VAT at checkout. The newer lines, at round prices of £29-£99, show no such uplift ([internal sales history](../pricing/e5_sales_history_2026-10-27.json)). Whether the selling entity is VAT-registered today is unknown. The E5 line on its own, at about £360 a month, sits far below the **£90,000** registration threshold ([GOV.UK](https://www.gov.uk/how-vat-works/vat-thresholds)). Any registration would therefore come from the entity's other trading or from a voluntary choice.

## Twenty-one prices, each at the low end of credible UK rates

Every recommended price below is a single flat figure that the buyer pays. Each sits above the freelancer floor and at or below the bottom of the band an established UK provider charges. That position suits a provider with no published case studies that is selling to new sellers. In a vendor survey, about 39% of Amazon sellers started with $2,500 or less in total capital ([Jungle Scout](https://www.junglescout.com/resources/articles/how-much-does-it-cost-to-sell-on-amazon/)). The prices end in 9, which raised demand in three field experiments ([Kellogg](https://www.kellogg.northwestern.edu/faculty/research/detail/2003/effects-of-9-price-endings-on-retail-sales-evidence)), although that evidence comes from a US clothing catalogue, not from business services. No package includes a deliberately weak "decoy" tier. The decoy (attraction) effect largely disappears when options are described in rich qualitative terms, which is how service packages are described ([Columbia Business School](https://business.columbia.edu/faculty/research/limits-attraction)). The tiers follow good-better-best logic instead: an entry offer that wins price-sensitive buyers without discounting the core, and a premium offer for those who want more ([HBR](https://hbr.org/2018/09/the-good-better-best-approach-to-pricing)).

### One-off packages run from £99 per marketplace to £2,499 for a full launch

All benchmarks are ex VAT unless stated. USD has been converted at about $1.35 to £1.

| Package | Price | Includes | Not included (paid by the seller to others) | UK benchmark | Sold for on itsprime.co.uk |
|---|---|---|---|---|---|
| Account set-up for Amazon (Individual or Professional) | **£99** | plan advice, document checklist, guided registration on a screen-share, preparation for the identity-verification call, account settings, first listing live | Professional plan £25/month + VAT, or £0.75 + VAT per item on Individual; referral and FBA fees | freelancer £37-£181; package with Brand Registry £150-£350 | £29 Individual (21 paid), £49 (32 paid), £59 Professional (23 paid), £149 (0 of 1); £10 on yousell.online |
| Wholesale account set-up for Amazon | **£199** | the £99 set-up plus up to three category or brand approval applications and a supplier-invoice check | stock | £150-£350 | not sold separately |
| Brand account set-up for Amazon | **£249** | the £99 set-up plus Brand Registry application and trade-mark filing guidance | UK trade mark, at least £205 | £150-£350 before the trade mark | £29 "(Amazon Private Label)" variant |
| Account set-up for eBay | **£99** | business account, shop-tier advice, policies, template branding, first listing | shop from £27/month ex VAT; final value fees | template set-up from £99 (reported); custom store £500-£1,500 + VAT | £49 (2 of 4 paid) |
| Account set-up for TikTok Shop | **£99** | Seller Center application and verification, category approvals, shipping templates, account linking, first products live, fee model explained | creator commission, samples, ads | gigs from about £20 (reported); US agencies $2,500-$5,000 | £99 (1 of 4 paid); £10 on yousell.online |
| Supplier dropshipping set-up, one marketplace | **£199** | seller-of-record check of one UK supplier's dropship terms, stock and price sync, up to 25 listings, shipping and returns templates | supplier stock, marketplace fees | compliant set-up about £150-£400 | Amazon £59 (13 paid, 30% lost); eBay £99 (5 of 9) |
| Supplier dropshipping set-up, Amazon + eBay | **£299** | the same for both marketplaces and one supplier | as above | as above | bundle £139 (1 of 9) |
| Product research brief | **£149** | 10 scored opportunities for one marketplace and one model (wholesale, private label or eBay): demand, competition, fees, margin and supplier route | stock, samples | gigs £7-£156; scored brief £100-£250 | £49 + VAT (1 paid), £29 + VAT (1 paid), eBay £39 (none) |
| Product catalogue, 90-day pass | **£99**, ends without renewing | 90 days' access to the scored product catalogue | none | US lead lists $69-$349/month (reported) | £20 subscription (0 of 1) |
| Listing and A+ content, per ASIN | **£249** | keyword research, title, bullets, description, back-end terms, standard A+ modules (A+ needs Brand Registry) built from the seller's images | photography | listing £75-£150; standard A+ about £148-£370 | £3 placeholder |
| Private label sourcing, per product | **£399** (by call) | supplier search, up to three quotes with MOQ and landed cost to the UK, one sample round coordinated, supplier checks | samples and freight | no UK published price; wholesale sourcing gig about £111 | none |
| Private label launch | **£2,499** (by call), billed in milestones | research brief, sourcing, brand account set-up, listing and A+ for one ASIN, PPC launch and 90 days of private-label management | stock, samples, trade mark, photography, ad spend | launch build £2,500; US onboarding $1,000-$5,000 | "Full Package" £250 (0 of 1) |
| Account appeal | **£499** per account, after a free case assessment | root-cause review, plan of action, documents, submission, one re-submission, prevention advice; no guarantee | none | freelancer £152-£389; specialists about £1,480-£2,960 | none |
| Listing (ASIN) reinstatement | **£199** per ASIN, after a free case assessment | the same work at listing level | none | freelancer about £189; specialist about £740 | none |
| Account audit | **£149** | 60-minute review call and a written action plan | none | £100-£241; free audits are common | free consultancy page only |

The five set-up products replace at least nine prices with three. Choosing Individual or Professional is a configuration step inside one set-up, not a cost driver, so it no longer changes the price. The Wholesale and Brand variants survive because they add real work: category and brand approval applications in one case, and the Brand Registry application in the other. Brand Registry itself is free, but it needs a trade mark, which costs at least **£205** to register ([Amazon](https://sell.amazon.co.uk/brand-registry); [GOV.UK](https://www.gov.uk/how-to-register-a-trade-mark)), so that fee is listed as the seller's own cost.

Each set-up is delivered with the seller, not for them. The account belongs to the seller, and so does the identity-verification call. The page must not present Amazon's free new-seller incentives as part of what the £99 buys. Amazon headlines those incentives, which include Brand Registry cashback, Vine credit and ad credits, as worth "over £42,000" ([Amazon](https://sell.amazon.co.uk/pricing)).

TikTok Shop set-up stays at £99, the price it already sold at. No UK provider publishes a price between Fiverr gigs from about £20 and US agency set-ups at $2,500-$5,000 ([FiveX](https://fivex.com/blog/tiktok-shop-agency-pricing-profit-control/)). The package explains the current UK fee model: **9% commission on order value including shipping, plus £0.50 per self-shipped order** ([eDesk](https://www.edesk.com/blog/how-much-does-it-cost-to-sell-on-tiktok-shop-uk/); [Elver](https://www.elverecommerceaccountants.co.uk/?p=3130)). It does not repeat the stale 5% or "0% for 90 days" figures that still circulate.

eBay set-up doubles from £49 to £99. That matches a UK template provider's reported £99 offer of set-up plus a first listing ([Finest Design](https://finestdesign.co.uk/ebay-template-offer/)), and sits well below Frooition's custom stores at £500-£1,500 + VAT ([Frooition](https://www.frooition.com/sales-deck/uk-ebay-presentation-deck/)).

The dropshipping set-up is renamed and rebuilt, not just repriced. Amazon allows dropshipping only when the seller is the seller of record and the packaging and documents "identify you, not the supplier". It prohibits buying from other retailers to ship to customers ([Amazon UK](https://sell.amazon.co.uk/learn/how-to-dropship-on-amazon-uk-2025)), and eBay UK bans the same retail-to-retail model ([eBay UK](https://www.ebay.co.uk/help/policies/selling-policies/selling-practices-policy/drop-shipping?id=4176)). The $15-$50 gigs that dominate search results are largely that prohibited model, so they are no benchmark for a compliant set-up. Built from account and listing work, a compliant set-up comes to about £150-£400. At £199 per marketplace, or £299 for Amazon and eBay together, this package centres on one UK supplier with written dropship terms. The founder's own Reseller Supply edition (E4) can be one of the suppliers offered, as long as the page says it is the founder's own supply.

Product research becomes a single brief at **£149**. That falls inside the £100-£250 band for a scored shortlist, above the $10-$210 freelancer gigs ([PeoplePerHour](https://www.peopleperhour.com/hire-freelancers/amazon-fba)). The catalogue becomes a **£99 pass for 90 days that does not auto-renew**. The 2027 subscription rules cover contracts that renew unless the consumer acts ([draft government guidance](https://assets.publishing.service.gov.uk/media/6acf97da2de3184ccf8b814e/subscription-contracts-rules-guidance.pdf)), so a pass that simply ends falls outside them. The founder's cheapest and most consumer-exposed recurring product can therefore launch before any reminder or cancel-button build exists. At about £33 a month, it is priced below US lead-list subscriptions of $69-$349 a month ([EntreResource](https://entreresource.com/complete-list-amazon-product-sourcing-membership-groups), reported).

Listing and A+ content at **£249 per ASIN** sits at the low end of the two bands combined. Optimised listings start at £74-£95 on Amazon's SPN ([Amazon SPN UK](https://sellercentral.amazon.co.uk/gspn/searchpage/Cataloguing?localeSelection=en_GB)), and standard A+ costs about £148-£370 ([publishing.co.uk](https://publishing.co.uk/guides/a-plus-content-services-compared/)). The package replaces a £3 placeholder. Photography stays outside it, at £100-£400 per product in UK studios ([Whito](https://whito.co.uk/research/photography-costs-uk/)).

The private-label launch at **£2,499** is anchored to the one published UK equivalent, a £2,500 launch build ([RippleEffect](https://www.rippleeffect.agency/pricing)). It is priced below its parts (£149 + £399 + £249 + £249 + three months at £599 = £2,843), so the saving is real. It must not resemble the "FBA automation" offers that sellers on Amazon's UK forum report at about $25,000 upfront plus a 10% profit share ([Amazon Seller Forums](https://sellercentral.amazon.co.uk/seller-forums/discussions/t/0ad6d9c5-8ee8-464c-998e-4967af815449)), or the guaranteed "passive income" stores the FTC shut down ([FTC](https://www.ftc.gov/node/297662)). It therefore excludes stock, carries no income figures and takes no profit share. Billing follows milestones: 40% at the start, 30% at supplier sign-off and 30% when the listing goes live. The 90 days of management inside the launch is a fixed term that ends without auto-renewing.

Appeals at **£499** sit between freelancer gigs at $205-$525 ([PeoplePerHour](https://www.peopleperhour.com/hire-freelancers/amazon-seller-central)) and specialists charging $2,000-$4,000 ([SellerEngine](https://sellerengine.com/services/account-rescue/)) or a $3,500 flat fee ([Ecom Circles](https://ecomcircles.com/services/amazon-suspension-reinstatement/)). They copy the specialists' structure: a free case assessment, a flat fee quoted before commitment, one re-submission and no guarantee ([My Amazon Guy](https://myamazonguy.com/services/account-suspension-reinstatement/amazon-listing-reinstatement/)). They do not copy the "non-refundable once accepted" wording, which conflicts with consumer cancellation rights.

### Monthly packages cost £299 for one channel, £499 with sourcing and £599 for a brand

All retainers are rolling monthly, with no set-up fee, no minimum term and no exit fee. The first month includes onboarding or the campaign build.

| Package | Price | Includes | Not included | UK benchmark | Sold for on itsprime.co.uk |
|---|---|---|---|---|---|
| Wholesale account management for Amazon (Professional plan only) | **£299/month** | up to 100 active offers: repricing rules, replenishment and FBA shipment plans, account health and case handling, up to two approval applications a month, monthly report | ad spend, stock, Amazon fees | offshore from £15/month; freelancer about £259; UK small agency £200-£800 (average £500) | £99 Professional; £199 (0 of 3); £99 + VAT "Amazon Wholesale" (9 of 58 paid) |
| Wholesale sourcing and management for Amazon | **£499/month** | the £299 scope plus a monthly batch of 20 vetted wholesale opportunities with authorised supplier routes, and help opening supplier accounts | stock, bought by the seller in its own name | inside the £300-£800 band | £99 + VAT for existing sellers (7 paid at £118.80, 64% unpaid); £129 + VAT for starters (no paid revenue) |
| Private label account management for Amazon | **£599/month** | up to 10 ASINs: listing upkeep, PPC on up to £3,000/month of ad spend, inventory planning, Brand Registry tools, monthly report and call | ad spend, new content, photography | US starter tier $1,500 (about £1,110); UK consultancy £2,500 + 4% to 1.5% | £99, £125, £129 and £149 + VAT (11 paid across them) |
| eBay account management | **£299/month** | up to 50 new or revised listings a month, promoted listings set-up and tuning, policy and account-health fixes, monthly report | ad spend, eBay fees, daily customer service | eBay's own £399/£599 ex VAT, GMV-gated; Fiverr about £111 (reported) | £99 and £199 (2 of 5 paid) |
| TikTok Shop management | **£299/month** (up from £99) | listing upkeep, up to 30 creator affiliate invitations a month with sample coordination, promotions and campaign enrolment, shop health, monthly report | creator commission, samples, ads, video production, live hosts | UK freelancer 5% of GMV (reported); US agency starter $3,000-$5,000 | £99/month (1 of 9 paid) |
| PPC management (Amazon Sponsored Ads) | **£299/month** for ad spend up to £3,000/month | campaign build in month one, weekly bid and search-term work, monthly report | ad spend, billed by Amazon | flat fee £250-£750 for small spenders; 7% of spend or a $2,500 minimum at agencies | £449 (0 of 1) |
| 3PL fulfilment | rate card: **£1.99 per order** (first item, standard mailer), £0.25 per extra item, £4 per pallet per week, £2.50 per return | goods-in for palletised stock, channel integrations | postage, at carrier cost | pick £1.50-£2.20 at low volume; minimums £375-£1,000/month | none |
| Consultation | **free**, 20 minutes, with a named person | a scoping call that ends in a written quote or a referral | none | free audits and case assessments are the market norm | "Book Your Free Consultancy" page |

One price, £299 a month, covers single-channel management of Amazon wholesale, eBay, TikTok Shop or Amazon PPC. Each buys a similar budget of about six hours a month, and one figure is easier to keep identical across sites. It sits at the floor of the £250-£750 flat-fee band for small PPC spenders. It also sits below eBay's own £399 ex VAT, which small sellers often cannot buy because eBay restricts it to sellers above a sales (GMV) threshold ([eBay UK](https://pages.ebay.co.uk/pro-trader-plus/)).

Wholesale management drops the Individual variant. Amazon suggests the Individual plan for sellers below about 35 items a month ([Elver](https://www.elverecommerceaccountants.co.uk/amazon-selling-fee/), reported), and at that volume a £299 retainer exceeds the seller's likely gross margin.

Private-label management at **£599** is the one retainer priced well below the £1,000-£2,500 brand-agency band. It can be, because it is capped at 10 ASINs and £3,000 a month of ad spend, and it matches what UK small-agency clients actually pay ([Clutch](https://clutch.co/profile/ecommerce-intelligence-chris-turton-ecommerce)). A brand owner who wants only advertising can buy PPC management at £299, so the step up from the old £99-£149 private-label prices is not forced on every brand seller.

The 3PL rate card is benchmarked rather than costed, because the founder's warehouse cost is not known. **£1.99 per order** for the first item sits inside the £1.50-£2.20 that UK providers charge below about 2,500 orders a month. The other lines, £0.25 per extra item, £4 per pallet per week and £2.50 per return, match published mid-market rates ([Eightx](https://eightx.co/blog/uk-3pl-cost-index); [Fulfillable](https://fulfillable.co.uk/pricing/)). The real advantage for small sellers is the minimum. Fulfillable sets a **£1,000 minimum monthly invoice**, and Huboo set a £375 minimum in its 2022 pricing ([Fulfillable](https://fulfillable.co.uk/pricing/); [ExpertMarket](https://www.expertmarket.com/uk/ecommerce-fulfilment/huboo-review-pricing)). At 100 orders a month, those minimums mean at least £3.75-£10 per order. A pooled offer with no minimum beats that. If the founder's warehouse contract imposes a minimum, it goes on the rate card next to the per-order price.

The 3PL pitch is multi-channel cover rather than price alone. FBA costs **£2.91-£3.58** for small and standard parcels, with delivery to the customer included ([AMZ Prep](https://amzprep.com/europe/amazon-fba-uk-rate-card/)). Fulfilled by TikTok starts at about £0.78 an item including VAT ([Elver](https://www.elverecommerceaccountants.co.uk/?p=3130)).

### VAT status moves the founder's net, while delivery hours decide whether a price survives

| Headline price | Founder keeps if VAT-registered | Hours at £40 | Founder keeps if not registered | Hours at £40 |
|---|---|---|---|---|
| £99 (set-ups, catalogue pass) | £82.50 | 2.1 | £99 | 2.5 |
| £149 (research brief, audit) | £124.17 | 3.1 | £149 | 3.7 |
| £199 (wholesale set-up, dropship set-up, ASIN reinstatement) | £165.83 | 4.1 | £199 | 5.0 |
| £249 (brand set-up, listing and A+ per ASIN) | £207.50 | 5.2 | £249 | 6.2 |
| £299 (two-marketplace dropship set-up; single-channel retainers, per month) | £249.17 | 6.2 | £299 | 7.5 |
| £399 (private label sourcing) | £332.50 | 8.3 | £399 | 10.0 |
| £499 (appeal; wholesale sourcing and management, per month) | £415.83 | 10.4 | £499 | 12.5 |
| £599 (private label management, per month) | £499.17 | 12.5 | £599 | 15.0 |
| £2,499 (private label launch) | £2,082.50 | 52.1 | £2,499 | 62.5 |

If the founder is VAT-registered, each headline contains 20% VAT. The founder keeps the headline divided by 1.2, and the page adds an ex-VAT business price. If the founder is not registered, the founder keeps the whole headline and the page shows no VAT wording at all. The headline itself should not change with VAT status, because the parity guard enforces one price per package on every site. A later registration would mean either absorbing a sixth of each price or raising prices by 20%. A rise on a running retainer requires the right to change the price to have been disclosed at sign-up.

Delivery hours are the bigger unknown. The table converts each price into an hours budget at **£40 an hour**. That rate is an assumption: it sits above UK-based Amazon assistants at £18-£35 an hour ([VA Masters](https://vamasters.com/how-much-does-amazon-virtual-assistant-cost/), reported) and at the bottom of one UK small agency's $50-$99 ([Clutch](https://clutch.co/profile/ecommerce-intelligence-chris-turton-ecommerce)). Tool subscriptions come out of the same budget. The launch is priced below its parts, so its budget (52 hours if registered) is smaller than the roughly 59 hours its components fund separately. The founder should time the first ten jobs of each package. Where delivery runs 25% or more over budget, the price moves up a step or the scope narrows. Where it runs at half the budget, there is room to cut the price.

### Founder ruling, 2026-10-27: VAT-registered, headlines include VAT

The founder confirmed: "Yes, the business is VAT-registered; headline prices include VAT."

Every price above is therefore the VAT-inclusive headline. A page may add the ex-VAT business price next to it, at
equal or lower prominence, never larger.

| Package | Headline (inc VAT) | Ex-VAT business price | VAT (20%) |
|---|---|---|---|
| Account set-up: Amazon / eBay / TikTok Shop (each) | £99 | £82.50 | £16.50 |
| Product catalogue, 90-day pass | £99 | £82.50 | £16.50 |
| Product research brief; account audit | £149 | £124.17 | £24.83 |
| Wholesale account set-up for Amazon; dropship set-up (one marketplace); ASIN reinstatement | £199 | £165.83 | £33.17 |
| Brand account set-up for Amazon; listing and A+ per ASIN | £249 | £207.50 | £41.50 |
| Dropship set-up (Amazon + eBay); single-channel management (Amazon wholesale, eBay, TikTok Shop, PPC), per month | £299 | £249.17 | £49.83 |
| Private label sourcing, per product | £399 | £332.50 | £66.50 |
| Account appeal; wholesale sourcing and management, per month | £499 | £415.83 | £83.17 |
| Private label management, per month | £599 | £499.17 | £99.83 |
| Private label launch (milestones 40/30/30) | £2,499 (£999.60 / £749.70 / £749.70) | £2,082.50 | £416.50 |
| 3PL: first item / extra item / pallet per week / return | £1.99 / £0.25 / £4.00 / £2.50 | £1.66 / £0.21 / £3.33 / £2.08 | £0.33 / £0.04 / £0.67 / £0.42 |
| Consultation | free | - | - |

What follows from registration:
1. **The store must charge VAT.** yousell.online has WooCommerce taxes switched off today: no tax rate, prices
   entered and shown excluding tax (dry-run receipt
   `decisions/receipts/yousell_vat_dry-run_20261027T132337Z.json`). Orders taken there show no VAT, so they can't
   serve as VAT invoices.
   - `scripts/oneshot/yousell_vat_setup.py` switches the store to: taxes on, prices entered inclusive, inclusive
     display, tax based on billing address, and one GB 20% "VAT" rate.
   - It has a dry run, a receipt and a rollback, and has not yet been applied.
2. **Invoices** must carry the VAT number and VAT breakdown. WooCommerce has no invoice document by default, so an
   invoice plugin or the CRM's invoicing must supply them.
3. **Customers outside the UK** need the accountant's ruling. The general rule (B2B services taxed where the
   customer is, so reverse charge; B2C services taxed where the supplier is) is the starting point. yousell.online
   targets UK sellers, so the GB rate covers the expected buyers.
4. **One legal entity.** The VAT-registered business must be the one named as seller on yousell.online (terms,
   footer, invoices). If yousell.online trades under a different entity, its own registration status applies instead.

## Retainers, launches and appeals belong behind a booked call, with the price still on the page

The checkout data argues for selling recurring and high-ticket work through a consultation, but not for hiding the price. Only 2 of 50 UK marketing agencies publish a price list ([Whito](https://whito.co.uk/research/marketing-agency-overcharging-uk/)), so a published price is itself a point of difference. In a 2022 vendor survey of software buyers, 71% said visible pricing made them more likely to buy ([TrustRadius](https://www.trustradius.com/blog/tech-buyers-demand-honest-and-up-front-pricing-info), reported).

The page design therefore shows the price with a booking button instead of "add to basket". That applies to all six retainers, the private-label launch, private-label sourcing, appeals, ASIN reinstatement and 3PL. The free consultation is a genuine 20-minute call with a named person, ending in a written quote or a referral. That matches the market norm of a free audit or case assessment before payment ([RippleEffect](https://www.rippleeffect.agency/pricing); [SellerEngine](https://sellerengine.com/services/account-rescue/)). Set-ups, dropshipping set-ups, the research brief, the catalogue pass, listing and A+ work, and the £149 paid audit stay at checkout, where the founder's buyers already commit.

Every retainer is billed as a flat monthly fee with no set-up fee, no minimum term and no exit fee, and the first month covers the onboarding or campaign build. That choice removes three legal problems at once. No mandatory set-up fee can drip in outside the headline. The contract creates no tie-in of the kind the CMA is examining in its Adobe early-cancellation-fee case ([CMA](https://www.gov.uk/government/news/cma-investigates-adobe-over-concerns-about-cancellation-fees)). And the minimum-total line required from 2027 is simply one month's fee. The terms also match the entry-tier norm of month-to-month contracts with 30 days' notice ([AMZDUDES](https://amzdudes.com/amazon-agency-pricing/)), and the flexibility that small UK agency clients ask for ([Clutch](https://clutch.co/profile/ecommerce-intelligence-chris-turton-ecommerce)). The best case for longer terms is that brand work takes months to pay back, which is why eBay sets a 3-month minimum on its own service. The launch meets that need with a fixed 90-day term that ends rather than auto-renewing.

No published package takes a share of sales. At this seller size, a share yields too little unless it is set at the 5% of GMV that a UK freelancer asks for TikTok Shop work ([Fiverr](https://fiverr.com/mrprime_/manage-your-tiktok-shop), reported). Raw GMV also counts cancelled and refunded orders ([FiveX](https://fivex.com/blog/tiktok-shop-agency-pricing-profit-control/)). A variable fee must also show its calculation method as prominently as the fixed part ([CMS](https://cms.law/en/gbr/legal-updates/price-transparency-guidance-lands-as-cma-launches-first-consumer-law-investigations-using-its-new-dmcc-act-powers)). For private-label accounts above about £25,000 a month of sales, the call can quote a hybrid. For example, £599 plus 3% of sales above £25,000 comes to £1,049 at £40,000 of sales, about 2.6%, against RippleEffect's 8.5% at £50,000. That follows the structure pricing guides recommend for mid-size sellers, where the performance fee applies only above a baseline ([FiveX](https://fivex.com/blog/tiktok-shop-agency-pricing-profit-control/)).

The payment route has to change before any retainer can run. Cards made up 46% of UK online spending in 2025 and digital wallets 40% ([Worldpay](https://worldpay.com/en-GB/insights/articles/what-63000-shoppers-just-told-us-about-paying)). Bank transfer and open banking are reported at about 6% ([Retail Times](https://retailtimes.co.uk/how-britain-pays-online-in-2026-cards-wallets-and-open-banking-in-one-table/)). In a US survey, 11% of shoppers had abandoned a checkout in the past three months because their preferred payment method was missing ([Baymard](https://baymard.com/blog/payment-method-selection)). Retainers need a card on file or Direct Debit, because with bank transfer every renewal becomes a chase. Card and wallet payment should return to yousell.online's checkout, with bank transfer kept as one option among several. Whoever already pays for the £99 TikTok Shop plan keeps that price until given notice under the terms they signed up to.

## UK law decides how prices and renewals appear on the page

### A mixed audience requires VAT-inclusive headlines

A sole trader buying set-up mainly for their business is unlikely to count as a consumer. An individual acting wholly or mainly outside their trade does count as one. These protections do not reach incorporated companies ([CRA 2015 Explanatory Notes](https://www.legislation.gov.uk/ukpga/2015/15/section/2/notes)). No authority found settles whether someone buying services to start a business they do not yet run is a consumer. The conservative design therefore gives every buyer consumer-grade information and cancellation handling.

The Price Marking Order covers goods, not services ([GOV.UK guidance](https://assets.publishing.service.gov.uk/media/68d15ed9c908572e81248b29/the-price-marking-order-2004-government-guidance.pdf)), so a services price page answers instead to CAP Code rule 3.18 and the DMCC Act. CAP 3.18 requires quoted prices to include non-optional taxes. It allows VAT-exclusive prices only where everyone the price is addressed to pays no VAT or can recover it ([CAP Code](https://www.asa.org.uk/type/non_broadcast/code_section/03.html)). The ASA's December 2025 advice applies this to mixed audiences: the VAT-inclusive price must be at least as prominent as any ex-VAT price, and bare "ex. VAT" or "inc. VAT" labels are not enough. It also accepts asking "business or consumer?" first and then showing only the matching price ([ASA](https://www.asa.org.uk/advice-online/compulsory-costs-and-charges-vat.html)).

yousell.online's audience is mixed by nature. It reaches would-be sellers, sole traders below the threshold who cannot recover VAT, and VAT-registered companies. If the founder is registered, the headline is the VAT-inclusive figure, and any business price follows it at equal or lower prominence with the VAT amount stated. For example: "£299 a month including VAT (business price £249.17 + £49.83 VAT)". If the founder is not registered, the page shows "£299 a month" alone, since a VAT label on a price that carries no VAT would misdescribe it. A business-only page with "£249 + VAT" headlines would be lawful only if every buyer could recover VAT, and new sellers below £90,000 cannot.

### Drip pricing and outcome claims are where the CMA and ASA already act

Since 6 April 2025 the CMA has been able to fine businesses directly, up to **£300,000 or 10% of global turnover**, whichever is higher ([draft government guidance](https://assets.publishing.service.gov.uk/media/6acf97da2de3184ccf8b814e/subscription-contracts-rules-guidance.pdf)). Its first penalty, **£4.2m against the AA** in April 2026, was for a £3 booking fee left out of headline lesson prices ([DLA Piper](https://www.dlapiper.com/en-au/insights/publications/2026/04/the-aa-agrees-a-fine-in-the-first-cma-consumer-protection-enforcement-under-the-dmcca)). Its price transparency guidance requires the headline to include every charge the consumer "will necessarily incur". Calling a mandatory charge an "extra service" does not make it optional, and "from" prices must be realistic and attainable ([CMS](https://cms.law/en/gbr/legal-updates/price-transparency-guidance-lands-as-cma-launches-first-consumer-law-investigations-using-its-new-dmcc-act-powers)).

Each package therefore puts all of its own charges in the headline. Costs the seller pays to third parties sit in a "not included" line next to the price, written as amounts:

| Third-party cost | Amount |
|---|---|
| Amazon Professional plan | £25 a month plus VAT |
| Amazon referral fees | mostly 8-15% ([Amazon](https://sell.amazon.co.uk/pricing)) |
| eBay Basic shop | £27 a month ex VAT ([eBay UK](https://www.ebay.co.uk/help/selling/fees-credits-invoices/store-subscription-fees?id=4809)) |
| TikTok Shop | 9% commission plus £0.50 per self-shipped order |
| UK trade mark | at least £205 |
| Others | ad spend, creator commission, samples, stock and postage |

The 3PL rate card needs a calculator that turns a seller's order profile into a monthly total.

yousell.online's "Get Started Now (£10)" fails these tests either way it is read. As a price, it is not attainable. As a deposit, it is a partitioned price. The leftover demo /pricing/ page, with its "$14.99 Monthly" offers, should come down ([canonical map](../decisions/E5-Canonical-Map-2026-10-27.md)).

Claims need the same discipline. In October 2025 the ASA ruled six coaching and course ads misleading for earnings claims such as "£20,000-30,000 per month". Testimonials did not prove the results were typical, and a disclaimer at the bottom did not cure a misleading headline ([Osborne Clarke](https://marketinglaw.osborneclarke.com/advertising-regulation/earnings-promises-meet-the-cap-code-reality-check-asa-bans-typical-income-claims/)). For business buyers, the Business Protection from Misleading Marketing Regulations assess advertising against the "results to be expected", among other things ([BPRs 2008](https://www.legislation.gov.uk/uksi/2008/1276/regulation/3)). No package page should promise sales, rankings, ROAS, reinstatement or income. "Winning Products" implies an outcome the catalogue cannot promise.

Amazon's guidelines for agencies prohibit implying any "special relationship" with Amazon, such as "certified" or "the best/only/number 1 agency". They also prohibit calling a firm a "partner" unless it is registered on the Partner Network, and using company, solution or domain names that incorporate "Amazon" ([Amazon Ads](https://advertising.amazon.com/resources/ad-policy/marketing-guidelines-agencies-tool-providers)). A listing on the Service Provider Network is explicitly not an endorsement ([Amazon](https://sell.amazon.co.uk/spn)). Packages are therefore named "for Amazon" rather than "Amazon [service]". TikTok Shop Partner status is claimed only if TikTok's Partner Center lists the business, and partners must have a UK-registered business ([eCorn](https://ecorn.agency/blog/tiktok-shop-uk)).

The DMCC Act bans several practices in all circumstances: fake reviews and concealed incentivised reviews, unauthorised trust marks, false claims of limited availability, and presenting statutory rights as a special feature ([DMCC Act Sch. 20](https://www.legislation.gov.uk/ukpga/2024/13/schedule/20)). That rules out a "14-day money-back guarantee" badge, since the 14-day right is statutory. Under CAP rule 3.7, a "Most popular" tier badge needs sales data behind it ([CAP Code](https://www.asa.org.uk/type/non_broadcast/code_section/03.html)). A process guarantee such as "account submitted within five working days or your fee back" is safe, provided its terms appear before purchase and refunds are paid promptly.

### The 2027 subscription rules turn each retainer page into a disclosure

The rules apply to business-to-consumer contracts that auto-renew and are entered into on or after **1 January 2027**. The government published the draft Regulations and draft guidance on 19 October 2026, and both Houses of Parliament must still approve the Regulations ([draft government guidance](https://assets.publishing.service.gov.uk/media/6acf97da2de3184ccf8b814e/subscription-contracts-rules-guidance.pdf); [CMS](https://cms.law/en/gbr/legal-updates/uk-subscription-contracts-the-government-publishes-the-missing-detail), reported). Contracts with businesses fall outside the rules. Even so, with a mixed audience it is cheaper to build for everyone than to screen each buyer.

As close as possible to the order button, the page must state:

| Required information | Note |
|---|---|
| The contract renews and payment continues | |
| Any minimum period | |
| How often each payment is taken, and how much | |
| The monthly equivalent of any non-monthly price | |
| The minimum total the consumer will pay | The guidance's example: £30 a month rolling = £30; £30 a month with a 6-month tie-in = £180 |
| Any right to change the price | |

Rolling monthly contracts need a reminder every six months, sent on a durable medium such as email, with its purpose plain in the subject line. Consumers get a 14-day cooling-off period at sign-up. Refunds must be proportionate to what was supplied and paid within 14 days. Ending the contract must be as easy as joining: an online sign-up needs an online exit, such as a button or a simple form, and "an email address alone" is not enough ([draft government guidance](https://assets.publishing.service.gov.uk/media/6acf97da2de3184ccf8b814e/subscription-contracts-rules-guidance.pdf)). A separate set-up fee could survive a cooling-off cancellation only if it bought a one-off service fully delivered within the 14 days, which is one more reason the retainers carry none.

### One-off packages need a start-early box at checkout

One-off packages stay under the Consumer Contracts Regulations after 2027. A consumer can cancel a service contract made at a distance within 14 days of making it ([CCRs reg 30](https://www.legislation.gov.uk/uksi/2013/3134/regulation/30)). Regulation 36 then sets four rules ([CCRs reg 36](https://www.legislation.gov.uk/uksi/2013/3134/regulation/36)):

| Rule under regulation 36 | Effect |
|---|---|
| No start without a request | The provider must not begin work in the 14 days unless the consumer expressly asks |
| Cancelling after an early start | The consumer pays for what was supplied |
| Full performance | The right to cancel ends once the service is fully performed, if the consumer acknowledged this in advance |
| Missing information | If the trader never gave the cancellation information, the consumer pays nothing for work already done |

Each one-off checkout therefore needs three things: an unticked "start my work now" box that includes the acknowledgement, a confirmation email repeating both, and a published milestone scale for partial charges. On the £99 set-up, for example, the charge could be £30 after the document check and £70 once the application has been submitted.

| What the buyer sees | One-off: Account set-up for Amazon (founder not VAT-registered) | Retainer: Wholesale account management (founder VAT-registered) |
|---|---|---|
| Headline | £99, one payment | £299 a month including VAT (business price £249.17 + £49.83 VAT) |
| Not included | Paid by you to Amazon: Professional plan £25 a month + VAT, or £0.75 + VAT per item on Individual, plus selling fees | Paid by you: ad spend and Amazon's fees; stock is bought in your own name |
| Term and minimum total | One payment, no renewal | Renews every month until you cancel; no minimum term; the minimum you will pay is £299 |
| Price changes | Not applicable | 30 days' notice of any change by email; you can cancel before it applies |
| Cancelling | 14 days to cancel; unticked "start my set-up now" box; £30 after the document check, £70 after submission; the right ends when set-up is complete | 14-day cooling-off with a pro-rata charge for the days used; cancel online in your account at any time, and the plan stops at the end of the paid month |
| After purchase | Email confirming the start request and acknowledgement | The same confirmation, plus a reminder email every 6 months |

## At least 32 product IDs collapse into 21 priced packages

| Current products, IDs and prices | Action | Becomes | Sold through |
|---|---|---|---|
| Individual £29 (39246), Individual Starter £9 (39244), Professional £59 (39251), Professional Starter £19 (39249), Amazon Seller Account Creation £49 (39239), Amazon Account Creation £149 (24385); itsprime £99; yousell.online £10 | merge; retire the Starter plans and the £10 price | Account set-up for Amazon, £99 | checkout |
| Amazon wholesale account-creation variant | rename and rescope | Wholesale account set-up for Amazon, £199 | checkout |
| Amazon account creation "(Amazon Private Label)" £29 (37445) | rename and rescope | Brand account set-up for Amazon, £249 | checkout |
| eBay Seller Account Creation £49 (39258, 37457) | merge duplicates | Account set-up for eBay, £99 | checkout |
| TikTok Shop Account Creation £99 (45002); yousell.online £10 | keep the price; retire £10 | Account set-up for TikTok Shop, £99 | checkout |
| Amazon Wholesale Account Management (Individual / Professional) £99; Amazon Account Management £199 (45959); Amazon Wholesale £99 + VAT (26349) | merge; retire the Individual variant | Wholesale account management, £299/month | consultation |
| We Source We Manage (Wholesale), existing sellers £99 + VAT (24375) and starters £129 + VAT (24373) | rename; retire "for starters" | Wholesale sourcing and management, £499/month | consultation |
| Amazon Private Label Account Management £99 / £125 / £129 (39256, 26362, 37449); We Source We Manage (Private Label), existing sellers £149 + VAT (24379) | merge | Private label account management, £599/month | consultation |
| We Source We Manage (Private Label) for starters; Amazon Private Label Full Package £250 (32013) | merge and rename | Private label launch, £2,499 | consultation |
| eBay Seller Account Management £99 (39260), £0 duplicate (33146), £199 | merge | eBay account management, £299/month | consultation |
| TikTok Shop Management £99/month (45020; yousell.online /price-plans/) | reprice | TikTok Shop management, £299/month | consultation |
| Amazon Dropshipping £59 (39544), eBay Dropshipping £99 (39549) | merge; rebuild on seller-of-record terms | Supplier dropshipping set-up, £199 | checkout |
| Amazon and eBay Dropshipping Bundle £139 (39552) | rebuild | Supplier dropshipping set-up, Amazon + eBay, £299 | checkout |
| Product Hunting Package £49 + VAT (24370), Amazon Product Hunting (Wholesale) £29 + VAT (26364), Product Hunting for eBay £39 (39263, 37455), private-label product hunting | merge | Product research brief, £149 | checkout |
| Winning Products Access Plan page, Winning Products Access Subscription £20 (44077), Product Catalogue | merge, rename, end auto-renewal | Product catalogue, 90-day pass, £99 | checkout |
| Private label product sourcing | keep | Private label sourcing, £399 | consultation |
| A+ Product Listing & Content Optimisation £3 (31386) | reprice | Listing and A+ content, £249 per ASIN | checkout |
| Pay Per Click Ads (Business) £449 (24389) | reprice | PPC management, £299/month | consultation |
| Account appeal / reinstatement | new price | Account appeal £499; ASIN reinstatement £199 | free case assessment |
| Fulfilment (3PL) page | publish a rate card | 3PL fulfilment rate card | consultation |
| Book Your Free Consultancy (38514) | move to yousell.online | Free consultation; account audit £149 | booking; the audit at checkout |
| yousell.online /pricing/ demo page | unpublish | none | none |

Four rules drive the renaming. First, a package name describes the work for a marketplace and never borrows the marketplace's name as its own, so "Account set-up for Amazon" replaces "Amazon Account Creation". Second, no name promises an outcome, so "Winning Products" becomes "Product catalogue". Third, "We Source We Manage" becomes "Wholesale sourcing and management", which says what the money buys. Fourth, "Full Package" becomes "Private label launch", with a fixed scope and milestone billing.

The retirements remove prices that cannot be delivered or that have never sold. The £9 and £19 Starter plans and the £10 yousell.online price sit below any plausible delivery cost. The wholesale "for starters" line took 19 orders and earned nothing, and its private-label twin has no orders in the itsprime.co.uk history. A starter now buys the set-up first and then the same retainer as an existing seller. The Individual-plan management variant serves sellers too small to recover its cost.

The order of work matters because a canonical tag may point only at an equivalent page. Each package must first exist on yousell.online at its single price. Only then can digital-mindset.co point its duplicate page there, after which the parity guard holds page, feed and agent answer to that one figure ([canonical map](../decisions/E5-Canonical-Map-2026-10-27.md)).

Two founder answers decide how much of the 2027 build is needed now. The first is whether any customer already pays a recurring fee, through a Stripe link, a subscription or monthly invoices. The second is whether sole traders buying for personal reasons are among the buyers ([execution pack](../decisions/S9-S17-Execution-Pack-2026-10-25.md)). A yes to either makes the reminder emails and the online exit mandatory for every new contract from 1 January 2027.

## Conclusion

The price level is the easy decision; the plumbing is what binds. The E5 line earned about £360 a month, so repricing puts very little revenue at risk. A £99 set-up out-earns the £59 one as long as paid volume falls by no more than 40%, and restoring card payment should offset part of any fall. The constraints that matter are the ones the old catalogue never needed. Retainers cannot run on bank transfer alone. They need a card on file or Direct Debit, a start-early consent at checkout, a cancel button, a reminder email every 6 months, and one price held identical across four domains. Until those exist, every monthly package is an enquiry form with a price on it, which is how buyers already treated them.

Compliance is also the founder's cheapest differentiator. Few UK providers publish prices, many blur partner badges, and most repeat stale platform fees. In that market, a page that states the full price, lists exclusions with amounts, explains cancellation in plain words and claims no endorsement is unusual. It also gives AI answer engines a clean, citable fact. Three unknowns should be closed before anything is published. The first is the entity's VAT registration, which decides whether an ex-VAT business line appears at all. The second is the timed delivery hours for the first ten jobs of each package, which decide whether each price holds. The third is the founder's answers on recurring billing and sole-trader buyers. With those settled, the next review at 90 days should rest on the founder's own paid-order data at the new prices rather than on these benchmarks.
