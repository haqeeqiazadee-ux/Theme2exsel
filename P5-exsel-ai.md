# P5 exsel.ai — Standing Project Brief (v1, 2026-12-12)

> Status: standing brief v1, Codex intelligence-chain external QA PASS 2026-12-13 (receipt C:\q\icqa\20261213T091153064294Z\external_qa_receipt.json; per-brief verdict qa\P5-exsel-ai.codex.json). Owner: the project session. Changes need a fresh Codex QA.

Labels: **verified** = seen in a local file, a git command or a live probe on the date given; **reported** = taken from a handover, the second brain or a third-party page and not re-checked here. Dates are ISO.

## 1. Mission and business model

exsel.ai is the **flagship: the compound AI iPaaS** that every Digital Mindset business runs on. It joins product identity, supplier feeds, marketplace evidence, forecasting, pricing, storefronts, CRM and ads into one evidence spine, and it turns that spine into decisions: what to source, at what price, where to list, what to advertise.

It has two jobs, in this order:

1. **Internal operating system (today's value).** It runs the group's own trade: wholesale ranking, supplier cost matching, pricing, product pages and CRM for the group's storefronts. Every pound the group earns from product sales goes through modules described here.
2. **Commercial SaaS (the bet).** The same platform sold to e-commerce operators as three separately priced units plus a bundle. Founder instruction pinned in the repo (verified, `E:\yousell-admin_MIGRATED\CLAUDE.md`, read 2026-12-12): "Exsel.ai has three separate functional units inside the same app: Compound iPaaS, Predictive AI, and Prescriptive AI", each "sold standalone or bundled into the full stack". Ecommerce is the first domain pack, not the whole identity (founder North Star 2026-06-26, same file).

**Business model.** Recurring SaaS subscription per functional unit, with a full-stack bundle; outputs are decision packages ("Product-to-Profit Passport", briefs, checklists) rather than content creation. The doctrine of 2026-07-07 makes the platform **one-way**: it reads client-exposed data and approved scraper/provider data, and "does not log into, attach server-side to, or directly mutate the customer's merchant accounts"; client outputs are "display, copy, download, manual use, and one-way edge/device handoff only" (verified, `E:\yousell-admin_MIGRATED\CLAUDE.md` lines 26-34, read 2026-12-12). For external tenants this is an **unconditional prohibition**, not a default. Operational writes (prices, stock, PDPs, feeds) happen only on **founder-owned stores**, under their existing ACK, backup and Gate B controls. Proposing any customer-account mutation first needs a written founder change to this doctrine. That is both the compliance moat (no account-takeover risk, lighter EU AI Act footprint) and the main product limit (no "autopilot").

**Commercial honesty.** No external paying SaaS customer is evidenced in any source read for this brief (verified absence, 2026-12-12). The platform's revenue today is the group's own trading margin. The near-term commercial wedge is the data API sold as exsel.io (Project 8); the full SaaS follows once modules pass business-output validation.

## 2. Customers, markets and value proposition

**Internal customers (live).** The group storefronts and trade desks: the wholesale ranked-offers desk, the WooCommerce storefronts served by the theme2exsel theme, the B2B store with its AI sales assistant, the seller-services storefront (Project 4) and the data API (Project 8). Each department session consumes platform modules through skills (`/fms`, `/media360`, `/set-prices`, `/keepa`, `/pump-data`, `theme2exsel-page-design`).

**External customers (planned).**
- **Market: United States** (Master Controller market map, 2026-12-12: every exsel.* site, including exsel.ai, is US). US multi-marketplace sellers and wholesalers with 1,000-50,000 SKUs who need sourcing, pricing and listing decisions across Amazon US, Walmart Marketplace, TikTok Shop US, eBay US and their own stores. All prices are in USD. (The v1 brief said UK first, EU second; the founder's ruling replaces that.)
- The group's UK, EU and Pakistan stores stay internal users of the shared modules.
- Brands and distributors who need a cross-channel product truth and margin view.
- Agencies who run e-commerce for clients (white-label later).

**Value proposition.** "One product, one identity, every channel, one profit number, and a governed next action." Generic iPaaS vendors move data between apps; seller tools show one marketplace; pricing suites optimise one lever. exsel.ai composes identity (UPI), evidence (Media360 matrix), funnel tiering, forecasting (Intelligence Chain) and prescriptive plans with human approval on one spine. The public-safe description of the seven AI layers (Descriptive, Diagnostic, Agentic, Predictive, Causal, Prescriptive, Generative-with-retrieval) is recorded in `second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md` (verified, written 2026-10-13).

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

**Current module status (supersedes the 2026-12-04 inventory where they differ; verified read 2026-12-12 of `S:\q\multisite\status.md` section B and `S:\q\golive\board.md`).** Per the Master Controller market map (2026-12-12), every backend is built on envision-connect.com's backend, and exsel.* is US with "module architecture only" so far. US-specific modules:
- **US pricing lane** (USD, US cost basis and thresholds): NOT STARTED. No UK/EU cost or VAT model may be reused. Blocked on founder US gross-profit rules, thresholds and fulfilment model.
- **US sales tax:** NOT STARTED. Research in `tax-research.md`; its other-state chart is from Jan 2023 and unverified. Blocked on a founder nexus/registration decision.
- **US Amazon marketplace data:** NOT STARTED. Media360 runs are not confirmed for US. Blocked on the Master Controller assigning an owner and Keepa token spend.
- **SEO, tags, chat, checkout, feeds, UDMC** for exsel.*: NOT STARTED.
- **exsel.ai app:** UPI identity IN-PR 356/357, with **347 products that have no identifiers and so no UPI**. Owner session local_b4790c40 must fix 5 preview e2e failures on PR 358, then merge 358, 356 and 357 on green.
- **scraper.exsel.ai:** API auth live (PRs 74-76 merged); PRs 79 and 78 still to merge (owner local_f6ba4508).
US fit of the shared modules: Keepa covers amazon.com; the scoring pipeline (#4) already has a US engine (inventory 2.4); FMS supplier feeds are UK/EU-sourced, so US supplier coverage is a gap.

exsel.ai **is** the iPaaS, so it provides nearly every module. The map below uses the 25-capability inventory (verified, `research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, dated 2026-12-04). Maturity is as recorded there.

### 3.1 Module map by layer

**Layer 1 Connect (ingestion, adapters, spend guard).**

| # | Module | Provides | Maturity |
|---|---|---|---|
| 5 | FMS Feed Management System | 27 supplier feeds into `public.fms_vendor_offers` / `public.fms_products` (My Scraper), Railway `fms-ingest` 07:30 UTC | production |
| 6 | Fetch_Suppliers_Feeds | Available-feeds index, pre-trigger supplier gate | production |
| 9 | Keepa fetch + keepa-load | Keepa static/dynamic tables, Unique ASIN Ledger | production |
| 10 | Capture pump | Twice-weekly sealed cohort of 5,300 ASINs for forecasters | production (certified 2026-09-08) |
| 12 | Five provider adapters (Keepa, Rainforest, DataForSEO, Apify, TikHub) | Canonical field envelope, 165 frozen acceptance cases | in implementation, "no live completion claimed" |
| 13 | ITScope distributor API | Distributor prices and stock into FMS | prototype (Scraper-app PR 30 open) |
| — | Scraper platform (scraper.exsel.ai) | Extraction, crawl, change detection, commerce sources, HMAC webhooks | live control plane; see section 4 |

**Layer 2 Ground (identity and unified data).**

| # | Module | Provides | Maturity |
|---|---|---|---|
| — | UPI registry and resolver (`upi.*`, `upi.resolve_product`) | The single product key | live on DM CRM |
| 4 | Amazon-B2B scoring pipeline | Master inventory, landed cost under VAT canon, per-marketplace scoring (DE, FR, UK, ES, IT, US) | production, partly frozen |
| 7 / 8 | Media360 and Media360-daily | Per-product matrix (570+ Keepa columns, gallery, Google/Meta stats, Rainforest gap-fill); certified daily cycle behind a same-day ACK | production |
| 19 | db-map | Schema map across both Supabase projects | production, read-only |

**Layer 3 Orchestrate (compound AI).**

| # | Module | Provides | Maturity |
|---|---|---|---|
| 11 | Product Funnel | Exclusive tiers per market (cuts 10/110/1,110) on per-unit financial gain | pilot; migration 0101 applied, not promoted |
| 23 | Intelligence Chain | Forecast and causal layer (Chronos-2, AutoGluon, DoWhy; board HTML), fed by the pump | prototype/pilot (v1.8 docs) |
| 14 | Spine | Durable workflow layer: passport B1, `app.job_run` receipts, scheduler (disabled), outbox, cost/rank/tier writer | prototype, acceptance PARTIAL |
| 24 | yousell-admin / Paperclip | 62-agent "Exsel" company, org chart, budgets, `claude_local`/`codex_local` adapters | prototype, not verified running |
| — | Composite AI iPaaS kernel (`src/lib/composite-ai-ipaas`, kernel, ecommerce domain pack, Exsel Simulator cockpit) | Runtime focus of the repo graph | in repo (verified path), runtime acceptance not evidenced |
| 22 | Local GPU lane | Zero-cloud bulk text chores | production |

**Layer 4 Deliver (decisions and actions).**

| # | Module | Provides | Maturity |
|---|---|---|---|
| 15 | Set-prices | Plan/apply/check pricing with verified-backup gate | production |
| 16 | uk-revenue-calc | Amazon UK fees and profit per unit | production |
| 17 | theme2exsel storefront + page skill | 31 locales, DMCC gates, certified PDPs | production source; PR #2 draft at last handover |
| 18 | B2B AI sales assistant | Search, chat, photo/voice; live for all visitors since 2026-11-17 | pilot; human handoff not built |
| 25 | Ads engines (Google/Meta PPC) | Ads ledgers per department | pilot; **on hold until UPI migration finishes** |
| — | Unified Dynamic-Merchandising Connector (UDMC v4) | Signed shards per store keyed privately by `upi`, Spine J31 publisher, optional edge Worker | proposal, nothing built (verified, `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md`, status line, read 2026-12-12) |

**Governance rail.** #1 HQ dispatcher, #2 control room (ledger, Gate B, QA lanes), #3 Corporate Library, #20 Donut browser profiles, #21 folder-preview.

### 3.2 Consumes
exsel.ai consumes external providers (Keepa, Rainforest, DataForSEO, Apify, TikHub, Icecat, ITScope), the group's supplier relationships and order outcomes (the learning loop), and the second brain for decisions.

### 3.3 Provides to sister projects
- Project 4 (YouSell.online): Keepa/uk-revenue-calc/Media360-backed report data.
- Project 8 (exsel.io): the scraping engine, the UPI spine, fee and margin logic and supplier feeds, which together form the matched-market-map product.
- Storefront and trade projects: pricing, PDPs, feeds, CRM.

### 3.4 Gaps that block it
1. **No cross-system autonomous scheduler** (inventory gap 1): FMS, pump and a 15-minute GitHub Actions cron run on their own; everything else needs a human start or ACK.
2. **Built-but-unaccepted modules:** ITScope (PR 30), Spine (S4 scheduler disabled), five-adapter work.
3. **Three overlapping agent frameworks** (HQ dispatcher, Paperclip, omniforge agency) and **two LLM routers** (yousell `multi-llm-router.ts` and the AB2B router design), none proven wired together.
4. **Reachability debt in yousell-admin:** 74 of 107 agent modules and 14 of 133 engines have zero importers (verified, repo `README.md`, read 2026-12-12).
5. **UPI read path across projects (runtime not verified):** a read path exists in Scraper-app at `services/feed-management/upi_match/resolve.py` (verified, read-only look at `E:\Scraper-app-verified_MIGRATED`, 2026-12-12). Its `PgResolver` calls the bulk `upi.resolve_products` on DM CRM in READ ONLY transactions, using a connection named by the env var `UPI_DATABASE_URL`; tests are in `tests/test_upi_match_migration_pg.py`. Its docstring says the later M0d `/read/resolve` HTTP client "can slot in" behind the same interface, so that HTTP proxy is not built. **Not verified:** whether the deployed service has the env var set and resolves live. The exsel.io plan's "cannot read" line (2026-12-09/12) predates this evidence. Next step: a live read-only resolve check under Gate B. Do not commission a new proxy unless that check fails or the founder asks for the M0d HTTP route.
6. **Business-output validation:** on 2026-09-26, 37 of 65 workflows were operational, 12 partial, 16 not, and none had passed business-output validation (reported, architecture-map synthesis).
7. **Credentials:** provider keys in a local env file were found invalid on 2026-11-14; production key state unknown (reported, inventory section 5).

## 4. Current state (verified facts, dated, with source paths)

| Fact | Label | Date | Source |
|---|---|---|---|
| yousell-admin main worktree `E:/yousell-admin_MIGRATED` at `e818e93db` (backup post-quantum recipients, PR #355) | verified (git) | 2026-12-09 commit, read 2026-12-12 | `git worktree list` / `git log -1` |
| Open fix worktrees include `fix/exsel-ai-security-headers-20261128`, `fix/read-only-routes-generic-errors-20261129`, `feat/envision-assistant-service-20261114`, backup fixes 2026-12-04/09 | verified (git) | 2026-12-12 | `git worktree list` |
| Git-truth registry: 1,730 components (465 API routes, 256 tables, 220 UI pages, 133 engines, 107 agents, 98 connectors, 93 daemons, 18 predictive modules) | verified (file) | 2026-12-12 | `E:\yousell-admin_MIGRATED\README.md` |
| 162 Supabase migration files in repo | verified (count) | 2026-12-12 | `supabase/migrations` |
| Repo graph: 15,692 nodes, 17,294 edges; runtime focus `src/lib/composite-ai-ipaas` | verified (file) | 2026-12-12 | `graphify-out/wiki/index.md` |
| Codex is the sole committer; Claude must not commit, push, deploy or change branches | verified (file) | 2026-12-12 | `CLAUDE.md` line 381 |
| exsel.ai responds HTTP 200 (www redirects 301 to apex) | verified (probe) | 2026-12-12 | `curl https://exsel.ai` |
| Scraper-app PRs 74 (deny-by-default auth, merge `28abb594e`, 11:51 UTC), 75 (`618373701`, 12:17 UTC) and 76 (`d7ba641bc`, 14:21 UTC) merged | verified (`gh pr view`, read-only) | 2026-12-12 | GitHub haqeeqiazadee-ux/Scraper-app |
| Deployed and live | reported (CEO Office); consistent with probe: `/health` 200, `/api/v1/fms/products` 401 without token | 2026-12-12 | probe from this PC |
| Scraper-app PR 79 keys the matrix on `product_key` (open); must be reconciled to UPI before merge | reported (CEO Office) | 2026-12-12 | brief instruction |
| Scraper UPI read path exists (`services/feed-management/upi_match/resolve.py`, read-only `PgResolver`); live check unverified | verified (code present) / reported (CEO Office: runtime unverified) | 2026-12-12 | Scraper-app checkout, read-only |
| UPI totals: 683,930 final UPIs, 650,353 linked to registry keys; 33,577 unresolved; 11,383 held links | reported | 2026-12-11 | exsel.io plan UPI section; `UPI-HANDOVER-2026-12-11__UPDATED-20261212.md` |
| FMS 27-feed matrix final | reported | 2026-08-28 | inventory 2.5 |
| B2B AI assistant live for all visitors | reported | 2026-11-17 | inventory 3 |
| Legacy Langfuse ingestion ended; `agent-telemetry.ts` needs OTLP migration | reported | 2026-11-16 | inventory 2.11 |
| Railway backup token rejected; no full daily backup 2026-10-21 to 2026-12-04 | reported | 2026-12-04 | `FOUNDER-REMINDERS.md` |

**Summary:** the data plane (FMS, Keepa, Media360, scoring, pricing, UPI) is real and in production; the AI orchestration plane (kernel, Paperclip, Spine scheduler, Intelligence Chain in production) is mostly built-not-accepted. The commercial SaaS surface (signup, billing per unit, tenant onboarding) is not evidenced as live.

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

**Market size.** iPaaS estimates for 2025 range from about USD 7.9B (Mordor) to USD 15.6B (Fortune Business Insights, reported, https://www.fortunebusinessinsights.com/pt/integration-platform-as-a-service-ipaas-market-109835, search summary 2026-12-12), with Grand View at USD 12.9B in 2025 growing to USD 55.5B by 2033 (reported, https://www.grandviewresearch.com/industry-analysis/integration-platform-as-a-service-ipaas-market and https://mordorintelligence.com/industry-reports/integration-platform-as-a-service-market, searched 2026-12-12). The spread itself is a signal: "iPaaS" is a fuzzy category; exsel.ai should not sell as generic iPaaS. Agentic commerce is forecast at up to USD 5 trillion of sales by 2030 (reported, McKinsey via https://www.digitalcommerce360.com/2025/10/20/mckinsey-forecast-5-trillion-agentic-commerce-sales-2030/).

**Competitor clusters.**
1. **Generic iPaaS / automation** (Workato, Boomi, Celigo, Zapier, Make): general app-to-app integration. "No product identity or margin model" is our hypothesis from category positioning, not a feature-by-feature check (unverified as of 2026-12-12). exsel.ai must not compete on connector count.
2. **Seller intelligence tools** (Helium 10, Jungle Scout, SmartScout): USD 29-359/month, Amazon-centric (reported, https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/, 2026-12-12).
3. **AI pricing and retail intelligence** (Competera, Omnia Retail, Pricefx, Revionics, Prisync, Intelligence Node): elasticity-based price optimisation for large retailers; Omnia describes itself as Europe's leading pricing intelligence platform (reported, vendor self-description, https://www.omniaretail.com/blog/best-ai-pricing-software-how-to-select-the-best-ai-pricing-tool; category lists https://www.g2.com/categories/retail-pricing, 2026-12-12).
4. **Feed management** (Productsup, Channable, Feedonomics): channel feeds. That they lack sourcing and forecasting is a hypothesis, not checked against vendor pages (unverified, 2026-12-12).
5. **Data APIs and scrapers** (Bright Data, Apify, Keepa API): raw records at USD 0.75-2.50 per 1,000 (reported, https://brightdata.com/pricing/datasets via `exsel-io-competitors-2026-12-09.md`).

**White space (hypothesis, not yet validated).** In the sources read we found no vendor that combines (a) a cross-marketplace product identity, (b) supplier landed cost and fees, (c) forecasts with causal checks, and (d) governed prescriptive actions on one spine for SMB/mid-market sellers. Before this goes into any pitch it needs a bounded feature matrix: 10 named vendors against criteria (a)-(d), each cell cited from the vendor's own page and dated. This is task R1 for the session. Pricing suites do (c)-(d) for enterprise retail; seller tools do a thin (a)-(b) for Amazon only.

**Channel shift.** Discovery through AI shopping agents is live; in-chat checkout is narrow; Google UCP and OpenAI ACP are the protocols to feed (reported, `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\agentic_commerce_protocols.md`, state 2026-12-04; https://shopify.engineering/UCP). A UPI-keyed, signed product feed is exactly what agent channels need, which strengthens the identity-first bet.

**US market facts.** US third-party marketplace sales are estimated at about USD 300 billion on Amazon in 2025, with Walmart Marketplace and TikTok Shop US at about USD 15 billion GMV each (reported, Marketplace Pulse, https://www.marketplacepulse.com/articles/top-10-e-commerce-marketplaces-in-2026, searched 2026-12-12). EMARKETER forecasts USD 23.41 billion of TikTok Shop US sales in 2026 (reported, https://www.emarketer.com/content/faq-on-ecommerce-marketplaces--shift-amazon-only-multi-marketplace, searched 2026-12-12). Walmart publishes a seller API (https://developer.walmart.com/us-marketplace/); Target Plus is invite-only (reported, same search). US first-wave channels: Amazon US, Walmart, TikTok Shop US, eBay US.

**Pricing hypothesis (founder to approve), USD.** Per functional unit: Compound iPaaS from USD 249/month, Predictive from USD 379/month, Prescriptive from USD 629/month, full stack from USD 1,099/month, priced per tracked UPI band. This sits between seller tools (under USD 400) and enterprise pricing suites (five figures a year). Unvalidated; no customer interviews exist.

## 6. Product scope (MVP / Next / Later modules)

**MVP (the internal OS, hardened; Dec 2026 to Feb 2027).**
- UPI-only identity across every module (FMS, Media360, funnel, set-prices, PDPs, CRM, assistant). Finish the UPI code backlog waves.
- Accept and merge what is built: Spine S4 scheduler (enabled for dry-run jobs), ITScope PR 30, five-adapter field scopes.
- One scheduler of record (Spine) that runs FMS freshness -> Media360-daily dry run -> funnel -> set-prices plan, with ACK gates kept.
- Ship the two open security fixes (security headers, generic error messages on read-only routes).

**Next (first external tenants; Q1-Q2 2027).**
- Compound iPaaS unit for 3-5 design-partner sellers: catalogue upload, UPI resolution with unmatched report, margin dashboard, Passport output packages.
- Predictive unit in shadow ("validated alongside live data without acting") with Intelligence Chain forecasts per UPI and challenger models.
- Tenant isolation, per-unit entitlements and USD billing; US sales-tax treatment of the SaaS subscription per state; US privacy readiness (see G3).
- UDMC connector R1-R4 for own stores (price and stock correct everywhere).

**Later.**
- Prescriptive unit for external tenants: human-approved action plans delivered as output packages (display, copy, download, manual use, one-way handoff) that the tenant carries out; no write to a tenant's merchant account. Provider-write gates and rollback receipts apply only to founder-owned stores. Tenant-side writes stay out of scope unless the founder changes the doctrine in writing.
- Agent-channel feeds (UCP/ACP) from the UPI spine.
- Consolidate to one agent framework (extend HQ/control room; Paperclip concepts only after reconciliation).
- Further domain packs (finance, healthcare) only after ecommerce is optimised.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

**UPI is the only product key.** Rules (verified, `UPI-FORMULA-FINAL-2026-12-11.md`; authority `UPI-HANDOVER-2026-12-11.md`, refreshed 2026-12-12):
- Forms, priority GTIN > ASIN > MPN: `GTIN-<14 digits>` (left-padded, GS1 check digit valid), `ASIN-<CC>-<10>`, `MPN-<BRAND2>-<part>` upper case. None known: no UPI, product ignored.
- Compute only with `upi.gtin14`, `upi.brand_key`, `upi.mpn_key`, or read `app.product_upi_final_20261211`. Resolve with `upi.resolve_product(kind, value, scope)`; AMBIGUOUS, CONFLICT, UNKNOWN, INVALID are never tie-broken.
- Product tables: PK `row_key`, `upi` UNIQUE with format CHECK. Product facts from `app.product_unified`; cost from `app.product_cost` with `app.active_eur_per_gbp()`; never an own FX rate.
- ASIN, EAN, MPN, SKU, store ids are attributes sent to providers at the edge; never join keys, never alias tables. Never join on title. Never write `upi.*` directly.
- Scraper-app PR 79 (`product_key`) must be reconciled to `upi` before it merges.

**Data stores.** Supabase "DM CRM" (UPI registry, `app.*` CRM, funnel controls, job runs, pricing); Supabase "My Scraper" (Keepa, Unique ASIN Ledger, FMS offers; US region); yousell-admin's own Supabase schema (256 tables per git-truth); local sqlite; Google Sheets and a large Excel workbook still load-bearing for scoring (to be retired per UDMC section 24); Qdrant + Voyage and Redis for the assistant; LangSmith and Langfuse traces.

**Hosting.** Railway (exsel-backend api.exsel.ai, fms-ingest, Scraper control plane), Netlify (yousell-admin `netlify.toml`), Vercel/Netlify functions for customer search (reported, inventory section 4).

**Integration contracts.** One-way edge (an unconditional rule for external tenants; writes only to founder-owned stores): client UI/device handoff, client-entered data and approved scraper lanes; OutputPackage (evidence refs, assumptions, next actions, metrics); Passport visibility classes (customer/internal/founder; supplier identity and private cost never rendered to a customer); HMAC webhooks; tenant-scoped token-authenticated API.

**Cross-project read.** Use the existing read-only resolver in Scraper-app (`upi_match/resolve.py`) and verify it live; never copy the registry into My Scraper. The M0d `/read/resolve` HTTP route is a later swap-in behind the same interface, built only if the live check fails or the founder asks for it.

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos.**
- `haqeeqiazadee-ux/yousell-admin`: live worktree `E:\yousell-admin_MIGRATED` (`C:\Users\PC\yousell-admin` points to it); read `AGENT_WORKTREE_LOCK.json` before editing; primary map `graphify-out/wiki/index.md` (query the graph before raw reads). Next.js (pnpm 9, Node >= 22.13), Vitest, Playwright, Supabase, Python services and Modal.
- Key paths: `src/lib/composite-ai-ipaas/{kernel,domain-packs/ecommerce,cockpit}`, `src/app/admin/composite-cockpit`, `src/app/api/admin/composite-cockpit`, `tools/paperclip`, `services/Scraper-app` (submodule), `scripts/git_truth_registry.py`, `scripts/git_truth_audit.py --verify` (fail-loud gate).
- `haqeeqiazadee-ux/Scraper-app`: `E:\Scraper-app-verified_MIGRATED` is **read-only; never touch its working tree**. Use a separate worktree under a task card.
- Amazon-B2B scoring repo (`C:\Users\PC\Projects\amazon-dropship-scoring`): FMS, Media360, pump, funnel, set-prices, Spine docs.

**Conventions.** Extend existing modules (reuse gate) before writing new code; every claim of "done" needs a receipt; git-truth gate green; conventional commits authored by Codex only.

**Standing rules for every coding session (non-negotiable).**
1. **UPI is the key** for every product row, join, cache, feed and API response. Resolve via `upi.resolve_product`; never guess or mint.
2. **Gate B** for security, payments, pricing, customer text and deploys: Opus high-effort review plus Codex read-only QA; if either is unavailable, checkpoint unmerged.
3. **No secrets in code**, logs, briefs or the brain; refer to credentials by name only (for example the Supabase management credential via its launcher; never print connection strings).
4. **Never merge or deploy without founder approval.** The only stand-in is a message from the Master Controller session that starts `FOUNDER-DELEGATED APPROVAL` and names that exact merge or deploy. The founder's own global instructions (`C:\Users\PC\.claude\CLAUDE.md`, rule 10, 2026-11-30) define that message as his yes, and only when the change is additive and reversible, has Codex ACCEPT, has been through dry-run, apply and verify, has a backup and rollback, and has green CI. It never covers real-money spend, major architecture, legal terms, credentials for a new external account, or deleting data. No other session's word counts.
5. **Reporting chain:** packets to the parent session, then the Master Controller; no chat narration.
6. **Customer-facing copy never names or compares with any other founder-owned business**, and never prints internal names listed under "Must never be printed" in the architecture-map synthesis (provider names, table names, stage codes, programme words).
7. Marketing, ads and campaign code paths stay **on hold** until the UPI migration finishes.
8. Live writes stay behind their existing ACK env gates and backup stamps; never widen a sandbox unilaterally.

## 9. Roadmap, phase gates and KPIs

| Phase | Window | Exit gate |
|---|---|---|
| G0 UPI everywhere | Dec 2026-Jan 2027 | UPI code backlog waves closed; `qa_gate_upi` green; PR 79 reconciled; zero non-UPI product joins in new code |
| G1 Accept the built | Jan 2027 | Spine S4, ITScope PR 30, adapters accepted by Codex QA and merged with founder approval |
| G2 One scheduler | Feb 2027 | Daily chain runs on the Spine scheduler in dry run for 14 days with receipts |
| G3 Design partners | Mar-Apr 2027 | Prerequisites, each with named evidence and founder approval: US state privacy readiness (decision 3): applicability test per state law (CCPA/CPRA and the other comprehensive state laws in force); service-provider/processor contract terms; privacy notice; opt-out and deletion handling; retention schedule; sub-processor list. **Operator-side UK GDPR assessment:** a US market does not remove a UK-established operator's duties. The assessment documents the contracting entity and its establishment; the controller/processor role per data flow (tenant data, account, billing and marketing data); territorial scope under UK GDPR Art 3 (and EU GDPR where relevant); a transfer assessment for US-hosted processing; and the resulting notices and contracts. **US capability receipts:** US cost basis, fee, USD currency and fulfilment calculations accepted by Codex QA (owner: US pricing lane, to be assigned by the Master Controller); US marketplace ingestion live for Amazon US at least (owner: Media360/US data, to be assigned), with business-output validation receipts on a sample of at least 100 US UPIs. Margin outputs for any channel without these receipts stay unavailable. Sales-tax nexus and registration decision for the subscription. Then: 3 external tenants onboarded to the Compound iPaaS unit; tenant isolation test PASS |
| G4 Predictive in shadow | Q2 2027 | On the sealed pump cohort (cohort version frozen at gate start), 28-day sales-rank forecast WAPE at least 10% lower than a seasonal-naive baseline, over 8 consecutive weekly rolling-origin evaluations; at least 10 workflows pass business-output validation; owner: Intelligence Chain session; evidence: evaluation receipts in the control-room ledger |
| G5 Paid | Q2-Q3 2027 | First USD 2,500 MRR from external tenants, measured in USD from the billing system, or narrow to the data API |

**KPIs** (owner: exsel.ai session; reported weekly to the parent session; sources named per line):
- Formula-UPI coverage = active catalogue rows that carry a formula UPI / active catalogue rows (active = `app.product_unified` rows in the live catalogue). Baseline: all 683,930 final rows have unique formula UPIs (reported, UPI handover 2026-12-11).
- Registry-resolution coverage = final UPIs linked to a registry `product_key` in `upi.product_upi` / final UPIs. Baseline: 650,353 of 683,930 (reported 2026-12-11).
- Validated workflows = workflows with a PASS business-output validation receipt / 65 documented (baseline 0).
- Orphaned modules = git-truth reachability count (`scripts/git_truth_audit.py --verify`; baseline 74 agents, 14 engines).
- Scheduled-autonomous share = daily-chain steps started by a scheduler with a receipt / daily-chain steps run, per week, from `app.job_run` and the control-room ledger.
- Forecast skill = WAPE vs seasonal-naive as defined in G4.
- External MRR = recurring revenue from non-group tenants, per month, from the billing system.
- Cost per refreshed UPI = provider plus compute spend for refresh jobs / distinct UPIs refreshed, per week, from the spend-guard ledger.

## 10. Risks, compliance and avoid-list

- **Scope sprawl** (highest): 1,730 components, three agent frameworks, two routers. Mitigation: reuse gate, reachability debt budget, no fourth framework.
- **Security:** scraper control-plane auth fixed only on 2026-12-12; yousell-admin security-header fix still on a branch; invalid keys found in a local env file. Gate B on every auth change.
- **Data rights:** Keepa, TikHub and Rainforest resale terms unverified; never resell raw upstream data (reported, `exsel-io-market-legal-2026-12-09.md`). EU/UK database right (Directive 96/9/EC).
- **EU AI Act** (Regulation 2024/1689, https://eur-lex.europa.eu/eli/reg/2024/1689/oj): transparency duties under Art 50 for chat and synthetic content; as of 2026-12-12, the Digital Omnibus on AI is reported as adopted. It was published in the Official Journal as Regulation (EU) 2026/1744 on 2026-07-24 and entered into force on 2026-07-27. Stand-alone Annex III high-risk obligations now apply from 2027-12-02, and AI embedded in Annex I products from 2028-08-02 (reported from law-firm summaries https://www.whitecase.com/insight-alert/eu-ai-omnibus-enters-force-amending-ai-act and https://www.lewissilkin.com/en/insights/2026/07/27/the-digital-omnibus-on-ai-enters-into-force-today-102nedo; the Official Journal text was not checked). The earlier Gibson Dunn alert described only the provisional agreement. Prescriptive actions stay human-approved.
- **UK consumer law (group's own UK stores, not the exsel.ai market):** CMA says firms are responsible for their AI agents like employees (reported, https://www.gov.uk/government/publications/complying-with-consumer-law-when-using-ai-agents/complying-with-consumer-law-when-using-ai-agents); DMCC drip-pricing and fake-review rules bind pricing and review modules.
- **US privacy (primary market):** about 20 states have comprehensive consumer privacy laws in force in 2026. Indiana, Kentucky and Rhode Island took effect on 2026-01-01, and amended CCPA regulations took effect the same day; there is no federal privacy law (reported, https://iapp.org/news/a/new-year-new-rules-us-state-privacy-requirements-coming-online-as-2026-begins and https://fpf.org/blog/fpf-releases-third-annual-report-on-the-state-comprehensive-privacy-law-landscape/, searched 2026-12-12). Tenant contracts need service-provider terms. This gates G3. My Scraper's US region suits the US market. UK GDPR still applies to processing done in the context of the UK-established operator, whatever the customer's location; the G3 territorial-scope and transfer assessment settles the details (ICO international guidance: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/international-transfers/, not opened here).
- **US sales tax:** most states set economic nexus at USD 100,000 of sales, with outliers from USD 10,000 to USD 500,000; at least 16 states have dropped the 200-transaction test as of 2026-01-01 (reported, https://www.taxjar.com/sales-tax/economic-nexus and https://www.avalara.com/gb/en-gb/blog/states-eliminating-economic-nexus-transaction-thresholds.html, searched 2026-12-12). SaaS taxability differs by state; confirm with each state before registering.
- **FTC:** Section 5 deception rules govern marketing claims. The Consumer Reviews and Testimonials rule, in effect since 2024-10-21, bans fake and AI-generated reviews and allows civil penalties (reported, https://www.ftc.gov/news-events/news/press-releases/2024/08/federal-trade-commission-announces-final-rule-banning-fake-reviews-testimonials). It binds any review or content module sold to US tenants.
- **Key-person and PC dependency:** several jobs run as Windows Scheduled Tasks.

**Avoid-list.** Do not rebuild scoring, adapters or FMS; do not add a new agent framework; do not market as generic iPaaS; do not attach to client accounts server-side; do not claim "live" for modules without receipts; do not print status counts or internal names publicly.

## 11. Open founder decisions

1. **Commercial sequencing:** SaaS tenants in Q1 2027, or keep exsel.ai internal and monetise through exsel.io first. Recommend exsel.io first; exsel.ai tenants only after G2.
2. **Agent framework consolidation:** retire Paperclip as a runtime and keep its org-chart/budget ideas, with HQ plus control room as the one framework. Recommend yes.
3. **US launch set-up:** set the US gross-profit rules and fulfilment model, the sales-tax nexus/registration stance, and the privacy-counsel budget for state laws. Recommend deciding before G3. (This replaces the v1 data-region decision. The operator-side UK GDPR establishment, territorial-scope and transfer assessment stays as a G3 prerequisite.)
4. Pricing per functional unit (hypothesis in section 5).
5. Cross-project UPI read: approve a live read-only resolve check of the existing Scraper-app resolver under Gate B. Build the M0d HTTP route only if that check fails.
6. **347 exsel.ai app products with no identifiers** (moved here from P4; board: PRs 356/357): add barcode, ASIN or MPN so they link to UPIs, or archive them. Recommend archiving any without a real identifier; never guess a UPI.

**Conflicts flagged by the 2026-12-12 market ruling:** (a) v1 targeted UK then EU tenants; it now targets the US. (b) v1 priced in GBP; the hypothesis is now in USD. (c) v1 treated My Scraper's US region as a GDPR problem; for the US market it is a fit. No prior founder decision in the sources fixed a UK/EU market for exsel.ai, so nothing founder-decided is overturned.

## 12. Sources

Local (read 2026-12-12): `E:\yousell-admin_MIGRATED\README.md`, `CLAUDE.md`, `graphify-out\wiki\index.md`, `git worktree list`; `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, `agentic_commerce_protocols.md`, `compliance_and_hitl_governance.md`; `C:\Users\PC\Digital Marketing Agency\reports\Autonomous ecommerce agency architecture.md`; `C:\Users\PC\second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`, `digital-company-operating-model.md`, `wiki\projects\yousell-admin.md`; `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\` (UPI handover, Media360 spec, Intelligence Chain workflow, UDMC v4, exsel.io plan); `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`; `C:\Users\PC\Digital Marketing Agency\FOUNDER-REMINDERS.md`.

Web:
- https://www.grandviewresearch.com/industry-analysis/integration-platform-as-a-service-ipaas-market (reported, 2026-12-12)
- https://mordorintelligence.com/industry-reports/integration-platform-as-a-service-market (reported, 2026-12-12)
- https://www.digitalcommerce360.com/2025/10/20/mckinsey-forecast-5-trillion-agentic-commerce-sales-2030/ (reported, via the research report dated 2026-12-04)
- https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/ (reported, 2026-12-12)
- https://www.omniaretail.com/blog/best-ai-pricing-software-how-to-select-the-best-ai-pricing-tool (reported, vendor claim, searched 2026-12-12)
- https://www.g2.com/categories/retail-pricing (reported, 2026-12-12)
- https://brightdata.com/pricing/datasets (reported, 2026-12-09)
- https://shopify.engineering/UCP (reported, 2026-12-04)
- https://eur-lex.europa.eu/eli/reg/2024/1689/oj (reported, cited in the 2026-12-04 research report; not opened here)
- https://www.whitecase.com/insight-alert/eu-ai-omnibus-enters-force-amending-ai-act (reported, searched 2026-12-12)
- https://www.lewissilkin.com/en/insights/2026/07/27/the-digital-omnibus-on-ai-enters-into-force-today-102nedo (reported, searched 2026-12-12)
- https://www.fortunebusinessinsights.com/pt/integration-platform-as-a-service-ipaas-market-109835 (reported, search summary 2026-12-12)
- https://www.gov.uk/government/publications/complying-with-consumer-law-when-using-ai-agents/complying-with-consumer-law-when-using-ai-agents (reported, via the research note dated 2026-12-04)
- https://exsel.ai (probe 2026-12-12: HTTP 200)
- https://scraper.exsel.ai/health (probe 2026-12-12: HTTP 200; protected route 401)
