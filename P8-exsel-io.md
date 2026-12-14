# P8 exsel.io — Standing Project Brief (v1, 2026-12-12)

> Status: standing brief v1, Codex intelligence-chain external QA PASS 2026-12-13 (receipt C:\q\icqa\20261213T091153064294Z\external_qa_receipt.json; per-brief verdict qa\P8-exsel-io.codex.json). Owner: the project session. Changes need a fresh Codex QA.

Labels: **verified** = seen in a local file or a live probe on the date given; **reported** = taken from a handover, a research report or a third-party page and not re-checked here. Dates are ISO.

**Base document.** This brief builds on `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\exsel.io Launch Business Plan__UPDATED-20261212.md` (the "plan", originally dated 2026-12-09, refreshed 2026-12-12) and the companion reports in `C:\Users\PC\skill-webhook\reports\exsel-io-*.md`. It keeps the plan's proposition, pricing, financials, gates and decisions. **Where it departs, it says so:** (a) Gate 0 status is updated because Scraper-app PRs 74, 75 and 76 have since merged and are live (CEO Office, 2026-12-12); (b) the customer-facing unit is described as "tracked product" internally keyed by UPI, consistent with the plan's own UPI-baseline notes.

## 1. Mission and business model

**Market ruling (Master Controller, 2026-12-12):** every exsel.* site, exsel.io included, serves the **United States**. This brief therefore re-plans the business plan's UK/EU launch as a US launch. What carries over: the four-product structure, per-tracked-product pricing, gates, data-rights policy and UPI rules. What changes: marketplaces, persona, currency, tax and law. The plan's decisions D2-D6 were recommendations awaiting the founder, not founder decisions, so the re-plan overturns nothing founder-decided. Each conflict is flagged in section 11.

exsel.io is the **public data-API business** of the group: it turns any product list into a **matched US market map** (the plan said EU). A customer sends a supplier price list, a catalogue or a list of UPCs, and gets back every US marketplace that sells each product, with price, stock, seller count and margin after fees, all anchored to one product identity (reported from the plan, executive summary).

The engine already exists as the Scraper-app control plane at scraper.exsel.ai; exsel.ai's founder note of 2026-10-13 names exsel.io as "the public name of the Scraper platform" (reported, `second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`). exsel.io is therefore the first **externally monetised slice of the exsel.ai iPaaS** (Project 5): it sells the join (identity plus margin), not raw records.

**Business model (from the plan, unchanged).** Four products on one engine, priced per tracked product and per price-list line, never per scrape or credit:

| Plan | Price | Tracked products | Price-list lines/month | Access |
|---|---|---|---|---|
| Free | USD 0 (plan GBP 0) | none | 100, once | Web |
| Starter | USD 59/month (plan GBP 49) | 1,000 | 2,000 | Web, exports |
| Pro | USD 179/month (plan GBP 149) | 5,000 (250 daily) | 10,000 | Web, API, webhooks |
| Business | USD 849/month (plan GBP 699) | 15,000 (1,000 daily) | 40,000 | API, 3 seats, SLA |
| API pay as you go | USD 19 per 1,000 match lookups (plan GBP 15) | on demand | on demand | API |
| Custom feeds | from USD 1,900/month (plan GBP 1,500) | agreed | agreed | delivered |

The USD prices are this brief's hypothesis: the plan's GBP prices rounded up to US price points. US sales tax is charged on top where the subscription is taxable (section 10). The founder sets the final prices (section 11, C2). The planning figures below remain the plan's GBP numbers until they are restated in USD.

Six-month target (plan): 40 paying accounts and GBP 6,200 subscription MRR by June 2027 plus GBP 3,000/month from custom feeds; cash-positive from month 3; peak cash need GBP 4,900 (downside GBP 5,200). Planned blended subscription gross margin 70%; discovery cost about GBP 0.0032 per product across 12 marketplaces and refresh about GBP 0.0012 (planning assumptions, not yet measured; reported from the plan).

## 2. Customers, markets and value proposition

**Primary persona (re-planned for the US):** the US Amazon FBA wholesale or online-arbitrage reseller expanding to Walmart Marketplace, TikTok Shop US and eBay: 1-10 people, the owner buys. The plan's UK persona, which wanted EU marketplaces, no longer applies. The job is unchanged: turn 2,000-50,000-line distributor price lists into a buy list with margin per marketplace. Budget hypothesis USD 59-179/month, to be validated with 5 US design partners. Product: Profit Sheet, then Pro.

**Later segments (plan):** brand-protection and MAP teams (month 4+, Watch and custom feeds; seller names fall under US state privacy laws) and price-intelligence agencies (channel partner from month 3, Match API and white-label).

**Markets at launch (re-planned):** Amazon US, Walmart Marketplace and eBay US first, then Target Plus and Temu US. TikTok Shop US only with a licensed source. Size: Amazon US third-party sales are estimated at about USD 300 billion in 2025, and Walmart Marketplace and TikTok Shop US at about USD 15 billion GMV each (reported, https://www.marketplacepulse.com/articles/top-10-e-commerce-marketplaces-in-2026, searched 2026-12-12). Walmart's item search accepts UPC, GTIN or ASIN (reported, https://developer.walmart.com/global-marketplace/reference/getsearchresult), and eBay's catalogue maps products to GTINs (reported, https://developer.ebay.com/api-docs/commerce/catalog/overview.html). Both suit a UPI-first matcher. The plan's EU marketplaces (bol, Allegro, Kaufland, Otto, Cdiscount) drop out of scope.

**Value proposition.** "One product, every US marketplace that sells it, its price, stock and seller count, and your margin after fees, sold per tracked product." The gap is the join, not the data: competitors sell one source or one channel, and an EAN search on a marketplace scraper "returns the first matching product", which is exactly the multipack and variant error the identity spine prevents (reported, plan citing an Apify listing, https://apify.com/s-r/free-bol-com-price-scraper---extract-offers-ean-bol-com-bpid).

**Deliberately not sold (plan):** generic scraping, raw records, people or lead data, logged-in social scraping.

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module numbers from the 25-capability inventory (verified, `research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, dated 2026-12-04).

**Consumes.**

| Module | Use in exsel.io | State |
|---|---|---|
| Scraper platform (scraper.exsel.ai) | Extraction lanes (HTTP, browser, stealth), crawl, delivery (HMAC webhooks, CSV/JSON/XLSX), commerce sources (Amazon, Keepa, Temu, AliExpress, 1688, DHgate, CJ), demand signals, API keys, quotas, Square billing | live; auth deny-by-default since PRs 74-76 |
| UPI registry and resolver (`upi.resolve_product`, DM CRM) | Identity for every match, track, cache and gold-set entry | live on DM CRM; Scraper-app read path implemented (`upi_match/resolve.py`); deployed access and live resolve unverified |
| #5 FMS supplier feeds | Supplier cost context; FMS P1 code to be UPI-resolved (wave W1) | production |
| #9 Keepa fetch/load and #10 capture pump | Amazon history for matching and validation only (no raw resale) | production |
| #12 Five provider adapters (Keepa, Rainforest, DataForSEO, Apify, TikHub) | Upstream facts, landed against the UPI (wave W2) | in implementation |
| #16 uk-revenue-calc and fee logic from #4 scoring pipeline | Margin after fees. **Verified coverage is Amazon only:** #16 covers Amazon UK fees; #4 has separate Amazon engines for DE, FR, UK, ES, IT and US, with NL deferred (inventory 2.4, 2026-12-04). There is **no fee model** for Walmart, eBay US, Target Plus or Temu US | production (Amazon US engine in #4, plus Amazon UK/DE/FR/ES/IT for internal use); planned (all other US launch marketplaces) |
| #7 Media360 | Field envelope and provenance patterns | production |
| #13 ITScope | Distributor offers (later, internal only) | prototype |
| #2 Control room, #3 Corporate Library | Gate B, QA, lessons | production |

**Provides.**
- Customer-facing match outcomes that feed back into the UPI registry only as **reviewed proposals**, never direct writes.
- External revenue and market evidence (which US marketplace listings exist per product) for the exsel.ai Intelligence Chain and Product Funnel.
- A public, tenant-scoped API surface (`/v1/match`, Watch webhooks) that Project 5 can later reuse for its own tenants.

**Gaps that block it.**
1. **Cross-project UPI read (built, runtime unverified):** a resolver exists in Scraper-app at `services/feed-management/upi_match/resolve.py` (verified, read-only, 2026-12-12). Its `PgResolver` calls the bulk `upi.resolve_products` on DM CRM in READ ONLY transactions, using a connection named by the env var `UPI_DATABASE_URL`. Status by layer: **implemented** (code and Postgres tests present); **deployment unverified** (is the env var set on the live service?); **live resolve unverified** (CEO Office, 2026-12-12); **M0d `/read/resolve` HTTP proxy not built** (the docstring says it can later slot in). The plan's "cannot read" line predates this evidence.
2. **Matching is exact-key only:** no pack-size, variant, bundle or image checks (reported, plan "Current technology stack"). Similarity may only yield candidates, never identity.
3. **No public /v1 surface, docs site, signup or pricing page;** exsel.io is still a parked domain (verified probe, section 4).
4. **Change detection** (`change_detector.py`) exists in the core engine but is not exposed as Watch (reported, plan).
5. **US fee, tax and data coverage:** fee models exist only for Amazon US (US engine in #4); Walmart, eBay and Target Plus need new ones. The US pricing lane and US sales tax are NOT STARTED, and Media360 runs are not confirmed for US (verified, `S:\q\multisite\status.md` section B, read 2026-12-12). The go-live board shows every exsel.io module NS, with Match API after D1-D6 (`S:\q\golive\board.md`). The US-region database fits the US market.
6. **Upstream licence terms** for Keepa, TikHub, Rainforest unread (reported, plan "Data-rights").

## 4. Current state (verified facts, dated, with source paths)

| Fact | Label | Date | Source |
|---|---|---|---|
| exsel.io serves a parked page that redirects to `/lander` (GoDaddy parking) | verified (probe by the brief author 2026-12-12; no retained receipt file, so reproducible only by re-running) | 2026-12-12 | `curl -L https://exsel.io` |
| Domain registered 2026-10-13 at GoDaddy, expires 2027-10-13; no MX/SPF/DMARC; api/app/docs subdomains do not resolve | reported (audit) | 2026-12-09 | `skill-webhook\reports\exsel-io-status-audit-2026-12-09.md` |
| Live control plane at scraper.exsel.ai exposed 183 operations across 60 route groups (pre-auth-fix state, commit 49c9df6, deploy 2026-12-03) | reported | 2026-12-09 | plan "What is already built" |
| Scraper-app PRs merged: 74 "P0 deny-by-default auth on the control plane" (merge `28abb594e`, 2026-12-12 11:51 UTC), 75 login throttle (`618373701`, 12:17 UTC), 76 API-key timestamps (`d7ba641bc`, 14:21 UTC) | verified (`gh pr view`, read-only) | 2026-12-12 | GitHub haqeeqiazadee-ux/Scraper-app |
| Deployed to production | reported (CEO Office; no deploy receipt read); consistent with the 401 probe below | 2026-12-12 | brief instruction |
| `scraper.exsel.ai/api/v1/fms/products` returns 401 without a token; `/health` returns 200 | verified (probe by the brief author 2026-12-12; no retained receipt file) | 2026-12-12 | `curl` from this PC |
| Scraper-app PR 79 keys the matrix on `product_key` (open) | reported (CEO Office) | 2026-12-12 | brief instruction |
| Scraper UPI read path: `upi_match/resolve.py` (`PgResolver`, read-only) present; deployment and live resolve unverified | verified (code) / reported (runtime, CEO Office) | 2026-12-12 | Scraper-app checkout, read-only |
| Redis reported in error; platform reports itself "degraded" | reported | 2026-12-10 | plan "Current technology stack" |
| AI extraction defaults are old (Gemini 1.5 flash default, gpt-4o-mini fallback); no vision model in matching | reported | 2026-12-10 | plan |
| Public `/check-connection` showed database host, user and table names (to be closed in Gate 0) | reported | 2026-12-10 | plan; not re-probed |
| UPI migration plan for exsel.io: waves W-doc, W1 (FMS P1 code), W2 (connectors), W3 (routers, contracts, dedup), W4 (Match API v1 on the UPI contract) | verified (file) | 2026-12-12 | `skill-webhook\reports\exsel-io-upi-migration-plan-2026-12-12.md` |
| UPI totals: 683,930 final UPIs; 33,577 unresolved; 11,383 held | reported | 2026-12-11 | plan UPI section |

**Departure from the plan, stated:** the plan marks Gate 0 "NOT passed" because PR 74 was open. PRs 74-76 are now merged (verified via GitHub). Deployment is reported by the CEO Office, and a protected route returns 401 (verified probe), so the auth fix appears live, but Gate 0 as the plan defines it (an independent QA test calling **every** route without a token and expecting 401, public docs limited to /v1, `/check-connection` closed) is **not yet evidenced**. Gate 0 is therefore "fix live, certification pending", not "passed".

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

All entries below are reported from the 2026-12-09 research reports unless marked otherwise; figures not seen on a vendor's own page were already marked reported there.

**Market size.** Web scraping software and services about USD 1.3B in 2025, growing about 17% a year to 2031 (reported, https://mordorintelligence.com/industry-reports/web-scraping-market). Investment-grade alternative-data spend about USD 2.8B in 2025, up 17% (reported, https://www.neudata.co/press-release/ai-adoption-is-rising-but-alt-data-vendor-spend-hasn-t-neudata-report-finds).

**Price anchors.**
- Raw records: USD 0.75-2.50 per 1,000, USD 250 minimum (reported, https://brightdata.com/pricing/datasets). Raw data sells at or below scrape cost, so margin must come from matching.
- Amazon API lookups: about USD 0.0015 per ASIN (reported, https://dataforseo.com/pricing/merchant/amazon-api).
- Price monitoring: Prisync USD 99-399/month (reported, https://www.capterra.com/p/153451/Prisync/pricing/); Dealavo about EUR 199 (reported, https://dealavo.com/en/price-monitoring/).
- TikTok Shop dashboards Kalodata/FastMoss USD 49-159/month (reported, https://www.fastmoss.com/blog/best-tiktok-shop-tools-for-sellers-2026/).
- Keepa API from about EUR 49/month (reported, https://revenuegeeks.com/keepa-pricing/).
- Jungle Scout and SmartScout pricing was removed from this reference: no dated vendor URL was recorded. Helium 10 USD 49-359/month (reported, https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/, searched 2026-12-12).

**Competitive white space (EU finding from the plan; does not carry to the US, see section 11 C4).** Of 18 vendors checked, none joins Amazon EU, bol, Allegro, Kaufland, Otto, Cdiscount and Temu into one identity-matched record; community actors exist per marketplace with differing schemas (reported, https://apify.com/zentrafoundry/eu-marketplace-ean-price-tracker and `exsel-io-competitors-2026-12-09.md`). Resale terms, verified by the 2026-12-09 report: DataForSEO's FAQ says its terms grant no resale or redistribution right (https://dataforseo.com/help-center/quick-answers-to-frequently-asked-legal-questions). Zyte's AUP section 2.3 bars reselling service data (https://www.zyte.com/terms-policies/acceptable-use-policy/). Oxylabs clause 4.2.10 bars reselling the services (https://oxylabs.io/legal/oxylabs-terms-of-service). European marketplace expansion is attracting capital, for example Merchantee's EUR 18M round (reported, https://tech.eu/2026/06/09/merchantee-secures-eur18m-for-european-marketplace-expansion).

**Demand risk.** Willingness to pay for Profit Sheet has no public benchmark; this is the plan's biggest untested assumption (reported, plan). The five design partners in month 1 are the test.

**Cautionary tales.** hiQ Labs settled at USD 500k with data deleted (reported, https://newmedialaw.proskauer.com/2022/12/08/hiq-and-linkedin-reach-proposed-settlement-in-landmark-scraping-case/); Kimono Labs shut its free tool with two weeks' notice (reported, https://www.scrapehero.com/?p=502 and https://www.i-programmer.info/news/81/9514.html, via the 2026-12-09 report). Website terms bind scrapers in the EU (CJEU Ryanair v PR Aviation, reported, https://www.pinsentmasons.com/out-law/news/website-operators-can-prohibit-screen-scraping-of-unprotected-data-via-terms-and-conditions-says-eu-court-in-ryanair-case).

## 6. Product scope (MVP / Next / Later modules)

**MVP (Gate 0 to March 2027 launch).**
- **Gate 0 certification:** generate the route inventory from the app router. Keep an explicit public allowlist (`/health` and the `/v1` public docs, nothing else). A no-token sweep must get 401 or 403 from every route not on the allowlist, and must confirm that allowlisted routes return no internal data. `/check-connection` stays off the allowlist.
- **Profit Sheet:** upload CSV/XLSX (PDF later) -> each line resolved to a UPI -> US marketplace offers (price, stock, seller count) -> fees and margin **only for marketplaces that have passed the fee-model gate** (at the start, Amazon US only). Other marketplaces show offers with margin marked "not calculated" -> ranked; unresolved lines returned as unmatched. Deterministic parsing first, LLM only on failure, cost shown before large files.
- **Match API v1:** `POST /v1/match` with GTIN/EAN/UPC, ASIN plus marketplace, MPN plus brand, or URL; normalise with `upi.gtin14` / `upi.brand_key` / `upi.mpn_key`; call `upi.resolve_product`; respond with the matched product keyed internally on `upi`. The **external identifier field is gated on D7**: until the founder decides, responses carry GTIN/ASIN/MPN attributes and no product id field. Identifiers are returned as attributes, a confidence and evidence; `status: unresolved` otherwise (verified design, `exsel-io-upi-migration-plan-2026-12-12.md` section 2).
- **Fee models per marketplace (new launch work):** for each launch marketplace, a fee schedule (referral or commission by category, fulfilment or shipping assumption, fixed fees), in USD, with US sales tax excluded from margin (marketplace-facilitator states collect it). No UK/EU cost or VAT model may be reused (status.md section B). Each is checked against at least 10 reference cases taken from the marketplace's published fee pages or seller calculators, with sources dated. A marketplace's margin is sold only after its reference cases agree within USD 0.05 or 1%, whichever is greater.
- **Gold set:** 500 UPIs labelled on every launch marketplace (every launch marketplace in section 2; at least 30 true-listing pairs per marketplace), scored every release; precision gate 97% plus the coverage gates in section 9. A marketplace without its labelled pairs is not a launch marketplace: it ships as "beta, not covered by the launch gate" and is not sold until labelled.
- **Launch entitlements:** web Profit Sheet, exports, Match API and weekly refresh only. Daily watch and webhooks (Pro and Business rows in the pricing table) are **not sold** until Watch passes acceptance. Until then those plans launch without the daily and webhook items, or at an introductory price.
- **Site:** docs, signup, pricing page on exsel.io (Netlify) and api.exsel.io (Railway), after D5.

**Next (months 3-5).** Watch (tracked UPIs refreshed daily with signed webhooks for price, stock and new-seller changes). It unlocks the daily and webhook entitlements in the Pro and Business plans only after Codex QA acceptance; Apify Store actors and RapidAPI listing; free 10-a-day EAN lookup pages; Google Sheets add-on and Zapier webhook; monthly US Price Gap report; custom feeds for brands.

**Later.** Vision checks for listings without a GTIN (candidate only); licensed TikTok Shop US source; EU/UK expansion only by a new founder ruling; agency white-label; AI-builder datasets only after provenance and opt-out logging exist.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

**UPI is the only key** (verified rules, `UPI-FORMULA-FINAL-2026-12-11.md`; authority `UPI-HANDOVER-2026-12-11.md`):
- **Resolver output and mapping (verified, `services/feed-management/upi_match/resolve.py` lines 161-166, read 2026-12-12):** the existing resolver returns an integer registry `product_key` and a status, not a UPI string. The authoritative product_key-to-UPI read is the link table `upi.product_upi` (650,353 rows; reported, UPI handover 2026-12-11, section 2). A `product_key` with no `upi.product_upi` row is returned as unmatched. Resolve-only and read-only: no registry writes and no minting.
- **MPN migration conflict (blocking):** the UPI formula's rule 3 gives `MPN-<BRAND2>-<PART>` in upper case, but 274,075 registry MPN displays still use the older `MPN-<brand_key>-<lower-case part>` form. Re-issuing them awaits a founder decision (verified, `UPI-FORMULA-FINAL-2026-12-11.md`, "Differs from the existing registry"). Until that migration or a verified old-to-new mapping is approved and checked, **MPN-based matches are not accepted** for sale or for the gold set: an input that resolves only via an MPN identity is returned as unmatched with reason `mpn_migration_pending`. GTIN- and ASIN-based matches are unaffected.
- Forms: `GTIN-<14>` > `ASIN-<CC>-<10>` > `MPN-<BRAND2>-<part>`. Every exsel.io table keeps PK `row_key` and carries a `upi` column with the format CHECK and an index; no GTIN or ASIN primary keys. `upi` is UNIQUE **only on canonical product tables** (one row per product), as the UPI formula sets for product tables. Dependent tables are unique on their own scope: tracking `(tenant_id, upi)`; offers `(upi, marketplace, seller_id, observed_at)`; observations and history `(upi, source, observed_at)`; gold set `(upi, marketplace)`. Many tenants can track the same product, and one product can have many offers and observations over time.
- Inputs are resolved, never guessed: AMBIGUOUS, CONFLICT, UNKNOWN, INVALID return as unmatched. ASIN always carries its marketplace scope. Supplier SKU is not a registry kind today, so it is not an identity rung.
- Title and image similarity produce **candidates and registry proposals only**, never a UPI assignment.
- Per-marketplace offers join through `upi.v_fact_by_upi`. The cross-customer discovery cache, Watch store and gold set are keyed by `upi`.
- Supplier cost from `app.product_cost` is **never sold** (G14 and contract 4.9).
- Customer billing unit stays "tracked product" (the plan's "tracked GTIN"); internally it is a tracked UPI, which also covers products without a GTIN. Whether the `upi` string is exposed in API responses is a founder decision (D7 below).
- Scraper-app PR 79 (`product_key`) must be reconciled to `upi` before merge.

**Request path.** Client -> api.exsel.io (Railway, token auth, per-tenant quota, token-bucket rate limit) -> normaliser -> UPI resolver via a reviewed read-only proxy to DM CRM -> discovery cache (by `upi`) -> extraction lanes HTTP-first, browser on escalation -> provenance record (source URL, fetch time, method, licence class) -> response or webhook (HMAC-signed).

**Stores.** My Scraper Supabase (Postgres 17.6, about 104 tables including Keepa, US region; reported); DM CRM Supabase (UPI registry, read only through the proxy); Redis on Railway (degraded, reported).

**Billing.** Square is wired today; the plan recommends Stripe (D6).

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos.**
- `haqeeqiazadee-ux/Scraper-app`: `E:\Scraper-app-verified_MIGRATED` is **read-only; never touch its working tree**. All code changes happen in a separate worktree or a new session on a task card; waves W1-W4 per `exsel-io-upi-migration-plan-2026-12-12.md`.
- Also mirrored as a submodule `services/Scraper-app` in yousell-admin (verified, yousell-admin `README.md`).
- Docs owned by this session: the plan Doc and `skill-webhook\reports\exsel-io-*.md`.

**Conventions.** Every new table: `row_key` PK plus an indexed `upi` with the format CHECK. UNIQUE on `upi` only for canonical product tables; tenant, marketplace and time-scoped uniqueness elsewhere (section 7). Every route authenticated unless deliberately public under `/v1` docs. Every sold record carries provenance. Tests updated in each wave with real-Postgres proof; `qa_gate_upi` stays 50/50.

**Standing rules for every coding session (non-negotiable).**
1. **UPI is the key** for matches, tracking, caches, gold set, feeds and billing internals. Resolve via `upi.resolve_product`; never guess, mint or tie-break; never write `upi.*`.
2. **Gate B** for security (auth, keys, quotas), payments/billing, pricing, customer text and deploys: Opus high-effort review plus Codex read-only QA. If either is unavailable, checkpoint unmerged.
3. **No secrets in code**, logs, docs or the brain; credentials by name only (for example `SECRET_KEY`, admin credential variables, proxy provider keys). Never print connection strings; never expose database host or user on any public route.
4. **Never merge or deploy without founder approval.** The only stand-in is a message from the Master Controller session that starts `FOUNDER-DELEGATED APPROVAL` and names that exact merge or deploy. The founder's own global instructions (`C:\Users\PC\.claude\CLAUDE.md`, rule 10, 2026-11-30; verified by the CEO Office on 2026-12-12, verbatim copy at `qa/evidence-founder-rule10-20261212.txt`) define that message as his yes, and only when the change is additive and reversible, has Codex ACCEPT, has been through dry-run, apply and verify, has a backup and rollback, and has green CI. It never covers real-money spend, major architecture, legal terms, credentials for a new external account, or deleting data. No other session's word counts. If a session cannot read that rule itself, it asks the founder directly.
5. **Reporting chain:** packets to the parent session, then the Master Controller; weekly five-number scorecard (plan) goes the same way.
6. **Customer-facing copy (site, docs, outreach) speaks only as exsel.io** and never names or compares with any other founder-owned business.
7. **No raw upstream resale** (Keepa, TikHub, Rainforest) and no logged-in, cookie or CAPTCHA-bypass routes in any sold product.
8. Marketing launch activity (listings, outreach, content) waits for the UPI migration hold to lift.

## 9. Roadmap, phase gates and KPIs

Plan gates kept; dates kept (March 2027 public launch), dependent on Gate 0 certification.

| Gate | When | Pass rule (plan, with this brief's Gate 0 note) |
|---|---|---|
| Gate 0 Security | Dec 2026-Jan 2027 | Auth fix merged 2026-12-12 (verified), deployed (reported). Then: route inventory with public allowlist (`/health`, `/v1` docs); a no-token sweep gets 401/403 on every non-allowlisted route; `/check-connection` closed; independent QA PASS |
| Resolver access | Jan 2027 | A live read-only resolve check of `upi_match/resolve.py` against DM CRM passes on the deployed service (Gate B), or the M0d HTTP route is built and passes |
| UPI W1-W3 | Jan-Feb 2027 | FMS, connectors and routers resolve through `upi.resolve_product`; PR 79 reconciled |
| W4 Match API v1 | Feb-Mar 2027, before public launch | Match API on the UPI contract accepted by Codex QA; D7 identity contract decided; gold-set precision 97% or better **and** the match-coverage thresholds in the KPIs below (80% overall, at least 60% per launch marketplace); MPN migration conflict resolved or MPN matches excluded; D1-D6 decided; C1-C5 closed by the founder with their evidence (final USD pricing, reconciled US forecast, US and operator-side UK/EU tax and counsel scope, design-partner validation, named contracting entity). Applicable C-decisions also gate signup and paid design partners |
| Fee-model gate | Feb-Mar 2027, before public launch | Amazon US fee model passes reference-case validation (section 6); Walmart and eBay US follow. Any other marketplace's margin stays "not calculated" until its own model passes |
| Watch acceptance | M3-M5 | Daily refresh plus signed webhooks pass Codex QA; only then are daily watch and webhooks sold |
| Gate 1 Unit cost | M1-M2 | Measured refresh cost at or under GBP 0.0012 per product; discovery at or under GBP 0.0032 |
| Gate 2 Traction | M3 (Mar 2027) | At least 8 paying accounts, else narrow to Profit Sheet only |
| Gate 3 Scale or park | M6 (Jun 2027) | Subscription MRR at least GBP 2,000, else park and keep the engine internal |

**Weekly KPIs** (plan targets; definitions added here; owner: exsel.io session; sources: billing system, app events, gold-set run receipts):
- Free-to-paid conversion = free sign-ups in a weekly cohort that become paying within 30 days / sign-ups in that cohort (target 4%).
- Activation = new sign-ups who complete a first Profit Sheet within 24 hours / new sign-ups that week (target 60%).
- Match precision = correct matches / matches returned, scored per (UPI, marketplace) pair on the gold set (target 97%+). An abstention (unresolved) counts as neither correct nor wrong for precision, but counts against coverage.
- Match coverage = gold-set (UPI, marketplace) pairs where a true listing exists and a match was returned / pairs where a true listing exists (minimum 80% overall, and at least 60% on each launch marketplace). Precision passes only when coverage also passes.
- Unresolved-line rate = lines returned unmatched / lines uploaded, design-partner uploads, weekly (acceptance: under 15% by Gate 2).
- Logo churn = paying accounts lost in the month / paying accounts at the start of the month (under 5%).
- Cost per product refresh = refresh spend / product refreshes, where one product refresh covers all of that UPI's listing marketplaces (the business plan's definition, about three marketplaces on average). This is the unit Gate 1's GBP 0.0012 threshold is measured in; per-(UPI, marketplace) cost is tracked only as a diagnostic. Route-auth sweep: 100% pass on every release.

## 10. Risks, compliance and avoid-list

Pre-mortem risks (plan): wrong matches (multipacks, variants), proxy cost, building an API nobody pays for, upstream terms changes, security incident, competing on price with commodity scrapers, founder attention spread across eight projects, TikTok source fragility, costly messy PDFs.

**Compliance (US primary; re-planned 2026-12-12).**
- **FTC Act s.5** governs claims on the site and in the price-gap reports. The FTC Consumer Reviews and Testimonials rule, in effect since 2024-10-21, bans fake and AI-generated reviews and testimonials and allows civil penalties (reported, https://www.ftc.gov/news-events/news/press-releases/2024/08/federal-trade-commission-announces-final-rule-banning-fake-reviews-testimonials). Case-study testimonials from design partners must be genuine and disclosed.
- **US state privacy:** CCPA/CPRA (amended regulations effective 2026-01-01) plus about 20 state comprehensive laws in force (reported, https://iapp.org/news/a/new-year-new-rules-us-state-privacy-requirements-coming-online-as-2026-begins). Seller names and reviewer handles are hashed or dropped at ingestion. Privacy notice, opt-out and deletion handling are needed before signup opens.
- **US sales tax on the subscription:** economic nexus is mostly USD 100,000 of sales per state, with outliers from USD 10,000 to USD 500,000 (reported, https://www.taxjar.com/sales-tax/economic-nexus, searched 2026-12-12). SaaS and data taxability varies by state. Use the billing provider's tax engine and register on crossing a threshold (founder decision C3).
- **Scraping law:** the CFAA, contract and terms exposure, and the hiQ precedent (section 5). US counsel review replaces the plan's UK counsel before the first paid dataset.

- **Operator-side UK/EU obligations (kept alongside the US review; a pre-signup and paid-launch decision):** a US customer market does not set the operator's jurisdiction. Before signup opens, the founder names the **contracting entity and its establishment**. That entity's own duties then stay in scope: UK GDPR for account, billing and marketing data processed in the context of a UK establishment; an international-transfer assessment for US-hosted processing; UK tax treatment of overseas SaaS sales; and contract terms (governing law, liability, data-processing terms). UK counsel review of these runs **alongside** the US counsel review and does not replace it. Founder decision C5 (section 11).

Carried over from the plan for any EU/UK data touched:
- EU/UK database right (Directive 96/9/EC Art 7): per-product facts, insubstantial extraction per source.
- UK GDPR and the Data (Use and Access) Act 2025: hash or drop reviewer names, creator handles, sole-trader seller names at ingestion (reported, https://www.gov.uk/guidance/data-use-and-access-act-2025-data-protection-and-privacy-changes).
- EU AI Act Art 53 for training-data buyers: provenance on every record; no "training data" warranties until opt-out logging exists (reported, https://digital-strategy.ec.europa.eu/en/faqs/template-general-purpose-ai-model-providers-summarise-their-training-content).
- UK DMCC Act 2024: pricing page shows total price up front; no false scarcity in marketing.
- Computer Misuse Act (only if UK systems are touched): the plan's UK counsel item (GBP 3-5k) becomes US counsel (budget to restate in USD, decision C3).

**Avoid-list.** Generic scraping API; per-record pricing; raw upstream resale; people or lead data; logged-in social scraping; fuzzy identity sold as matched; supplier cost in any output; promises to EU enterprises (out of market); paid ads before one channel shows payback within 3 months.

## 11. Open founder decisions

The plan's D1-D6 stand. D1 (auth fix) is now executed; its certification is pending. Top three now:

1. **D2 Proposition and D3 budget together:** approve exsel.io as the matched **US** market map (Profit Sheet, Match API, Watch, custom feeds) Recommend yes, with three separate numbers. (a) **Fixed-cost cap:** GBP 4,000 counsel plus GBP 600/month fixed cost for 6 months, GBP 7,600 in total. (b) **Variable-spend authority:** limited to 30% of collected subscription revenue and 40% of collected custom-feed revenue (plan ratios); any month above these ratios needs founder approval. (c) **Net-cash stop rule:** if cumulative net cash falls below minus GBP 5,200 (the plan's downside), spending stops pending a founder review. The plan's GBP 4,900/5,200 exposures come from the UK/EU forecast; they are **not approved** until a reconciled US forecast (USD prices, US counsel, US tax) is presented.
2. **D4 Data-rights policy:** no raw Keepa, TikHub or Rainforest resale; request written redistribution terms; drop any source that refuses. Recommend yes, before any paid design partner.
3. **D5 Domain plus D6 billing:** after Gate 0 certification, point exsel.io to Netlify and api.exsel.io to Railway, and move self-serve billing to Stripe. Recommend yes, subject to a fee check.

**Conflicts between the plan and the 2026-12-12 market ruling (founder to confirm):**
- **C1 Market:** the plan targets UK/EU marketplaces and a UK persona; the ruling says US. Recommend US-only for launch; EU marketplaces return only by a new ruling.
- **C2 Currency and prices:** the plan prices in GBP (GBP 49/149/699); the hypothesis is USD 59/179/849, and the financial plan must be restated in USD. Recommend: approve the USD list, then restate the plan.
- **C3 Tax and counsel:** the plan budgets GBP 4,000 for UK data-law counsel; the US needs scraping/privacy counsel and a sales-tax stance (nexus registration, taxability). Recommend: re-scope counsel to the US within the same cap.
- **C4 Competitive gap:** the plan's "no one joins the marketplaces" finding was about the EU. In the US, enterprise vendors already sell cross-retailer matching across Amazon, Walmart, eBay and Target (reported, https://www.intelligencenode.com/v2/solutions/product-matching), and Apify actors compare prices by ASIN or UPC (reported, https://apify.com/fayoussef/multi-marketplace-price-checker), both searched 2026-12-12. The US wedge is therefore narrower: supplier price list in, margin after US fees out, priced for SMB resellers. Recommend validating it with 5 US design partners before the March 2027 launch date is kept.
- **C5 Contracting entity and establishment:** name the legal entity that signs customer contracts and receives payment, and its country of establishment; operator-side UK/EU privacy, transfer and tax obligations follow from it (section 10). Recommend deciding before signup opens.

Also open: **D7 (new, from the plan's UPI notes)** whether the `upi` string is exposed in API responses, or only GTIN/ASIN attributes. Recommend: do not expose the literal UPI string. Issue a separate opaque `product_id` (a random token mapped to the `upi` in a lookup table, not derived from it), so customers get a stable key and the internal format stays private.

## 12. Sources

Local (read 2026-12-12): `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\exsel.io Launch Business Plan__UPDATED-20261212.md`; `C:\Users\PC\skill-webhook\reports\exsel-io-status-audit-2026-12-09.md`, `exsel-io-competitors-2026-12-09.md`, `exsel-io-market-legal-2026-12-09.md`, `exsel-io-upi-migration-plan-2026-12-12.md`, `exsel-io-upi-grep-receipt-2026-12-12.md`; `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`; `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`; `UPI-HANDOVER-2026-12-11__UPDATED-20261212.md`; `C:\Users\PC\second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`; `E:\yousell-admin_MIGRATED\README.md`.

Web (reported via the 2026-12-09 reports unless dated otherwise):
- https://mordorintelligence.com/industry-reports/web-scraping-market
- https://www.neudata.co/press-release/ai-adoption-is-rising-but-alt-data-vendor-spend-hasn-t-neudata-report-finds
- https://brightdata.com/pricing/datasets
- https://dataforseo.com/pricing/merchant/amazon-api
- https://www.capterra.com/p/153451/Prisync/pricing/
- https://dealavo.com/en/price-monitoring/
- https://www.fastmoss.com/blog/best-tiktok-shop-tools-for-sellers-2026/
- https://revenuegeeks.com/keepa-pricing/
- https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/ (searched 2026-12-12)
- https://apify.com/s-r/free-bol-com-price-scraper---extract-offers-ean-bol-com-bpid
- https://apify.com/zentrafoundry/eu-marketplace-ean-price-tracker
- https://tech.eu/2026/06/09/merchantee-secures-eur18m-for-european-marketplace-expansion
- https://newmedialaw.proskauer.com/2022/12/08/hiq-and-linkedin-reach-proposed-settlement-in-landmark-scraping-case/
- https://www.pinsentmasons.com/out-law/news/website-operators-can-prohibit-screen-scraping-of-unprotected-data-via-terms-and-conditions-says-eu-court-in-ryanair-case
- https://www.gov.uk/guidance/data-use-and-access-act-2025-data-protection-and-privacy-changes
- https://digital-strategy.ec.europa.eu/en/faqs/template-general-purpose-ai-model-providers-summarise-their-training-content
- https://exsel.io (probe 2026-12-12: parked, redirects to /lander)
- https://scraper.exsel.ai/health (probe 2026-12-12: HTTP 200; protected route 401)
