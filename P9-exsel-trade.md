# P9 exsel.trade — Standing Project Brief (v2, 2026-12-13)

> Status: standing brief v2, updated for the founder's 2026-12-13 decisions (record `C:\Users\PC\Digital Marketing Agency\project-briefs\qa\P9-founder-instructions-ledger.md`). v1 passed Codex QA on 2026-12-13; v2 needs a fresh Codex QA. Owner: the project session.

Labels used throughout: **verified** = seen in a local file or live record on the date given, with the path or URL; **reported** = a claim from a handover, memory note or session record that this brief did not re-check. Unlabelled text is recommendation.

## 1. Mission and business model

**Founder positioning (reported, brain lesson `C:\Users\PC\second-brain\wiki\lessons\20261012-digital-mindset-public-portfolio-boundaries.md`, founder directions 2026-10-12, file read 2026-12-12):** exsel.trade is an **AI-powered wholesale platform for buying bestsellers at wholesale prices**, and it replaces the old storefront name in the public portfolio. The public-safe architecture map lists its output as "ranked wholesale offers, quote handoff" (reported, `C:\Users\PC\second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`, assembled 2026-10-13). The group's company-website draft pairs "exsel.trade (B2B) and exsel.shop (B2C)" as the two stores that run on the licensed intelligence (reported, session "Project 7: DigitalMindset.co", transcript search 2026-12-12).

**Founder decisions, 2026-12-13 (reported, `C:\Users\PC\Digital Marketing Agency\project-briefs\qa\P9-founder-instructions-ledger.md`, rows A2 to A9 and B1, read 2026-12-13):**
- **Model:** quote-only US wholesale; payment gateways stay off.
- **Seller entity:** Ejobber LLC, Newark, Delaware, USA.
- **Law:** US law governs. The 7 legal and policy pages (Delaware law and venue, US state privacy law, FTC wording, Ejobber LLC) passed Codex and Opus QA and went live on 2026-12-13 18:05Z (reported: `qa/P9-founder-instructions-ledger.md` A2-A9, receipts `S:\q\p9-exsel-trade\live\applied.json`). They are live as public-review drafts, not approved legal policies: the theme banner stays until the founder (with counsel) approves them, and trading does not open before that approval.
- **Market:** sells and ships to the US only, in USD; US ASIN market for UPI resolution.
- **Contact:** buy@exsel.trade on every legal and contact page.

**Mission:** be the place where a reseller, retailer or marketplace seller finds products that are proven to sell (Amazon bestseller evidence, sales rank, buy-box price) and buys them at wholesale, in MOQ lots, with the margin they will make shown up front. Where Envision Connect sells "below Amazon" to end-user businesses, exsel.trade sells **"buy here, resell there"** to resellers: the product is the opportunity, not just the item.

**Business model (item 1 decided as quote-only wholesale on 2026-12-13; items 2 and 3 still proposed):**
1. Wholesale margin on MOQ lots fulfilled by drop-ship from suppliers (same supply spine as the other stores).
2. Later, a paid tier: ranked opportunity lists and resale-margin estimates per marketplace (the Product Funnel and scoring outputs packaged for buyers), sold as a subscription.
3. Optionally, a marketplace commission when third-party suppliers list offers (Later; needs the marketplace-duty review in section 10).

The commercial honesty test: today exsel.trade is a **copy of exsel.shop's catalogue on a different domain**, not yet a wholesale platform (section 4). The work of this project is to turn the copy into a distinct proposition, or to park it.

## 2. Customers, markets and value proposition

**Customers (direction):**
- **US market only** (founder ruling via the Master Controller, 2026-12-12: every exsel.* site is US). US online resellers (Amazon.com, eBay, TikTok Shop US, Walmart Marketplace, own-store sellers) who need sourced stock with a known resale margin; prices in USD.
- Independent retailers and market traders buying branded fast-movers.
- Small distributors filling gaps in their range.

**Value proposition:**
- **Evidence, not a catalogue:** each offer shows demand evidence (sales-rank band, price history summary) and, only once an accepted US fee model exists (section 6 Phase 3 gate), an estimated resale-margin band after Amazon.com fees, without exposing supplier identities or private cost. Until then no margin figure is shown.
- **Wholesale price with MOQ:** lots sized to a target margin, priced from live supplier cost.
- **Quote handoff:** the buyer builds a basket, gets a firm quote, pays by bank transfer (card later).

**Positioning against neighbours:** Alibaba.com now offers agentic AI sourcing (Accio) across more than a billion listings, but it is factory-direct, long lead time and needs human approval of terms (reported, https://www.digitalcommerce360.com/2026/07/24/alibaba-accio-work-agentic-ai-b2b-sourcing/). Faire and Ankorstore focus on independent brands and retailers with commission models (reported, https://www.lilachbullock.com/faire-alternatives/). Qogita covers branded health and beauty wholesale (reported, https://techcrunch.com/2023/12/14/qogita-raises-86m-series-b-to-compete-with-ankorstore-in-europe). exsel.trade's niche: **proven US bestsellers, US delivery with stated lead times, resale margin shown before purchase** (supply route into the US is an open item: the group's suppliers are mainly European).

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module names follow the capability inventory (`C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, verified 2026-12-12).

**Consumes:**
- #4 Amazon-B2B scoring pipeline and #11 Product Funnel (T0 to T3 tiers, per-unit financial gain): this is the "ranked wholesale offers" engine.
- #5 FMS, #6 Fetch_Suppliers_Feeds, #13 ITScope (when accepted): supplier cost and stock.
- #7 Media360, #9 Keepa, #10 capture pump: demand evidence and price history.
- #16 uk-revenue-calc: reusable structure only (fee-line layout and tests). Its UK fee tables and outputs are never used for exsel.trade; US margins need a separate, validated Amazon.com fee model (planned, not built).
- #15 Set-prices (or its Dynamic Pricing Agent successor): MOQ and wholesale price.
- #17 theme2exsel (live theme) and the page-design skill with DMCC gates.
- #18 assistant stack (bridge, guards, tracing), adapted for a "sourcing assistant".
- UPI registry for every offer.

**Should provide:**
- A **buyer-facing opportunity view**: the first external surface for funnel and scoring outputs, under the public-safe boundaries (no provider names, no score weights, no supplier identities; reported, architecture map "must never be printed" list).
- Realised resale outcomes (what buyers bought and re-ordered) back to the funnel as learning evidence.

**Module status, 2026-12-12 (supersedes the 2026-12-04 inventory where they differ; reported, `S:\q\multisite\status.md` section B and `S:\q\golive\board.md`, 2026-12-12):** exsel.* sites are **US market, module architecture only**. US pricing lane (USD, US cost basis and thresholds): not started, and no UK/EU cost or VAT model may be reused; US sales tax: not started, founder decides nexus and registration; US Amazon marketplace data: not started (Media360 not confirmed for US); SEO, tags, chat, checkout, feeds and UDMC: not started. Registry: exsel.trade is not in `sites.json` or the three site lists (j09, `census.py`, `upi_v4_load_listings.py`). The board shows every exsel.trade module as unknown; HTTP 200 from this PC's egress (a UK block was not reproduced). Founder ruling: every store backend is built on envision-connect.com's backend, so exsel.trade reuses those modules once they are store-parameterised, with a separate US pricing and tax lane.

**Gaps that block it:**
- exsel.trade is **not a registered store** in the UPI estate: `upi.ent_store` holds four stores (envision-connect.com, envisionconnect.shop, exsel.shop, viralbargains.co.uk) (reported, `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md`, line 50). Its listings therefore have no UPI mapping of their own.
- The funnel's later slices (capital allocation, learning from realised sales) are plan only; migration 0101 applied but not promoted (reported, inventory 2.7).
- Payment platform not deployed (pod-engine and payment bridge; reported, memory `exsel-payment-platform-state.md`, 2026-10-15).
- No business plan: the "Websites Modules" and UDMC sessions list exsel.trade's business plan as unknown (reported, transcript search 2026-12-12); UDMC rollout R6 needs a per-site business plan before any cutover.

## 4. Current state (verified facts, dated, with source paths)

- **Clone, 2026-10-14:** exsel.trade was built as a copy of exsel.shop on a Hostinger Cloud Enterprise plan: theme2exsel 1.2.5-dev (live code), 41 plugins, 232,727 image files (7.98 GB), 184 database tables, 7,447 products via the Store API; customers, orders, reviews, API keys and payment tokens deliberately left out; 16 plugins switched off including the payment bridge, ads and email plugins; secrets stripped from options; `blog_public = 0` (search engines discouraged) because the catalogue duplicates exsel.shop (verified, `C:\Users\PC\Digital Mindset\exsel-trade\CLONE-PLAN.md`, RESULT section dated 2026-10-14, read 2026-12-12).
- **Open items from the clone (same file):** legal pages and trade clauses still name exsel.shop; basket, checkout and account stay closed until tax and pricing are configured; the WordPress staff logins are copies of exsel.shop's; SSH should be disabled when no more copies are planned. Whether these were closed after 2026-10-14 is not evidenced locally.
- **Hosting plan expiry:** the Cloud Enterprise plan was due to expire 2026-11-14 (reported, CLONE-PLAN.md); the site answered HTTP 200 on 2026-12-09 (reported, memory `trade-sites-geo-block-test-via-uk.md`), so it was renewed or still running.
- **Theme:** live on theme2exsel as of 2026-12-09 (reported, Master Controller brief to this session); envision-connect.com's theme manifest was built byte-identical to exsel.trade's live theme on 2026-10-16 (reported, memory `envision-connect-com-theme2exsel.md`). The theme's hard-coded en_GB home uses exsel.trade category slugs (computers-accessories, networking, monitors, hard-drives).
- **3PL connector:** on 2026-10-17 the Fulfillable (Mintsoft) WooCommerce connector was set up against exsel.trade (reported, brain lesson `fulfillable-mintsoft-api-woocommerce-connector-setup-and-loading-apps-script-via-monaco.md`).
- **Conflicting record:** a 2026-10-15 note calls exsel.trade a "parked domain (DNS parking only, zero repo references)" and records the founder's ruling that it is a context asset, not a promotion target, with the open question "CRM custom domain, B2B trade storefront, or neither" (reported, memory `exsel-payment-platform-state.md`). This conflicts with the 2026-10-14 clone record, which describes a working store one day earlier. Neither record is treated as current: a fresh read-only check through the Donut UK profile (home page, Store API product count, active theme, `blog_public`) is required before either is relied on, and the founder's purpose question was never answered on record.
- **Estate survey, 2026-10-25:** "exsel.trade is a copy of exsel.shop. The portfolio says it should be an AI wholesale platform" (reported, memory `theme2exsel-segment-editions.md`). The approved theme plan is one certified core plus eight editions; E2 Wholesale is the natural edition for exsel.trade.
- **UPI inventory (W1), 2026-12-12:** an exsel.trade inventory script is prepared to look up UPIs through the read proxy but has not run; it needs a proxy token, which is a **founder item** (agents never mint keys), and the store-registry change **PR 987 stays with the CRM session**, which owns it (reported, Master Controller ruling relayed 2026-12-12; CRM session note "P9 exsel.trade W1 prep done; waiting for your PR 987 ping").
- **Marketing:** ON HOLD for all businesses since 2026-12-09 (reported, PPC strategy banner, refreshed handovers 2026-12-12).

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

- **AI sourcing is now table stakes at the top end.** Alibaba.com's Accio Sourcing Toolkit (July 2026) runs supplier discovery to payment in one agent interface, with human approval of price, terms and payment; Alibaba plans to charge for AI Mode and Accio (reported, https://www.digitalcommerce360.com/2026/07/24/alibaba-accio-work-agentic-ai-b2b-sourcing/ and https://www.digitalcommerce360.com/2025/11/14/alibaba-com-debuts-agentic-ai-mode-europe/). Lesson: an "AI wholesale platform" claim must be backed by something Alibaba does not offer, which for us is curated bestsellers, stated US delivery times and resale-margin evidence for US marketplaces.
- **Wholesale marketplaces.** Faire (US-founded) charges about 15% commission on marketplace orders; Ankorstore and Creoate are Europe-focused and matter less for a US store (reported, https://www.lilachbullock.com/faire-alternatives/ and https://www.cbinsights.com/compare/ankorstore-vs-faire-1). These are brand-discovery models; exsel.trade sells known bestsellers, which is a different buyer job.
- **Amazon (US)** is where resellers' own buyers sit; Amazon Business supports quantity tiers and business-only prices (reported, UK programme page https://business.amazon.co.uk/en/find-solutions/reduce-costs/savings-discounts; the US programme was not separately checked). Resale-margin maths must use current Amazon.com fees; the group's fee calculator (uk-revenue-calc) is UK-only, so a US fee model is a gap, and US Amazon data through Media360 is not confirmed (reported, `S:\q\multisite\status.md` section B, 2026-12-12).
- **Market size:** not yet researched for the US wholesale-to-reseller segment (gap); UK figures used in v1 no longer apply under the US ruling.
- **SEO reality for a cloned catalogue:** Google allows cross-domain canonicals but may choose its own canonical; duplicates should either canonicalise to one domain or block indexing (reported, https://developers.google.com/search/docs/crawling-indexing/canonicalization and https://developers.google.com/search/docs/advanced/guidelines/duplicate-content). exsel.trade correctly discourages indexing today; it should only open to search once its pages are materially different from exsel.shop.

Pricing direction: wholesale lot prices from live cost plus margin; the buyer-visible number is the lot price and the estimated resale margin band, never our cost or supplier.

## 6. Product scope (MVP / Next / Later modules)

**MVP (after the UPI migration; marketing stays on hold):**
- Register exsel.trade as a store in the UPI estate (new `upi.ent_store` row via the registry owner, not by this session) and map every listing to a resolved UPI; unpublish everything else.
- Cut the catalogue from "everything exsel.shop has" to a **curated bestseller wholesale range** chosen by Product Funnel tier for the US market (T0 to T1), priced in USD from a US cost basis.
- Wholesale product page variant (E2 Wholesale edition of theme2exsel): lot price, MOQ, demand band, resale-margin band, delivery included, quote button.
- Legal pages rewritten for exsel.trade's own operator; trade terms; bank-transfer quote flow.

**Next:**
- Sourcing assistant on the assistant stack: "find me five products under USD X per unit with at least Y% resale margin on Amazon.com".
- Buyer accounts with saved opportunity lists; re-order prompts from realised sales.
- Connector-based price and stock publication (UDMC rollout, after envision-connect.com R4 and the per-site business plan).

**Later:**
- Paid opportunity-data tier for US resellers; third-party supplier listings (marketplace mode) after a legal review of US marketplace-facilitator tax and FTC duties. Non-US markets are out of scope under the 2026-12-12 market map.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

- **Product key (UPI rules):** the UPI is the second unique key; `row_key` stays the primary key (verified, `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md` and `C:\Users\PC\Projects\amazon-dropship-scoring\docs\upi-v5\UPI-CONSUMER-CONTRACT.md` section 2, both read 2026-12-12). Formula, strict priority: (1) GTIN only if it passes the GS1 check digit, left-padded with zeros to 14 digits, `GTIN-<14>`; (2) else a valid ASIN with its known country, `ASIN-<CC>-<ASIN>`; (3) else `MPN-` + the first 2 characters of the brand + `-` + MPN, upper case, punctuation kept; (4) none of these: no UPI, the product is ignored. **Migration boundary:** 274,075 existing registry MPN displays use the older `MPN-<brand_key>-<lower-case letters/digits>` form and re-issuing them awaits a founder decision (verified, same formula file). Until the registry owner publishes that migration or an interim policy, keep exactly the identity the registry returns; this session never constructs, reformats or re-issues a UPI. **Resolver calls by identifier kind** (contract section 2): `upi.resolve_product('gtin', code)` with no scope; `('asin', asin, market)` with the market required; `('mpn', mpn, brand)` with the brand as written; `('universal_id', id)` for the store stamp in `exsel_universal_id` post meta; listings via `upi.resolve_listing(asin, market, gtins[])`. Persist a result only when RESOLVED; AMBIGUOUS, CONFLICT and UNKNOWN are never tie-broken. **Read step (mandatory):** the resolver returns a `product_key`; read the canonical UPI from `upi.product_upi.upi` by that `product_key` (or from `app.product_upi_final_20261211`), then persist and join on that `upi` internally. `universal_id` is never stored, joined on or shown as the UPI; `product_key` stays the registry's internal id. This follows the newer directives (UPI handover 2026-12-11 baseline and UDMC v4 standing rule 1, 2026-12-12), which take precedence over the 30 Nov consumer contract where that contract names `product_key` as the identity (reported, both read 2026-12-12). ASIN, EAN, SKU and Woo ids are attributes. **Where UPIs may appear:** internal tables and order lines only. Raw `upi` and `product_key` never go into public, browser or edge payloads (UDMC v4 R2 leak guard); the only sheet allowed a `upi` column is the generated, signed, uniqueness-checked Envision MOQ view, which no job reads as input (reported, UDMC v4 lines 323 and 434-441, 2026-12-12).
- **Identifiers, kept separate:** `product_key` is the registry's internal id returned by a RESOLVED resolver call; it is used only to read the UPI and is never public. The `upi` is read from `upi.product_upi.upi` by that `product_key`, never computed and never taken from `universal_id`; internal persisted product references and joins use that `upi` (newer directive, see the read step above). The Universal ID (`exsel_universal_id` post meta) is only a resolver input via `resolve_product('universal_id', id)`. (reported, UPI consumer contract section 2 and UDMC v4 section 21, read 2026-12-12.)
- **Opportunity data:** funnel tiers are read only from `upi.v_funnel_tier_read` (product_key, market) under role `upi_tier_reader`; never read `app.product_funnel` or `upi.v_funnel_tier_current` directly (reported, `C:\Users\PC\Projects\amazon-dropship-scoring\docs\upi-v5\UPI-CONSUMER-CONTRACT.md` line 43, read 2026-12-12). Rows with `source_group_excluded = true` are skipped. Keepa evidence comes from My Scraper; the storefront receives only buyer-safe derived fields (bands, not raw scores).
- **Publication authority:** identity resolution does not authorise publication. A listing may be published only when its product has current, affirmative site eligibility for exsel.trade (J30 `site_eligible` / J23). Site eligibility is absent today (verified, UDMC v4 line 53 lists `site_eligible` as absent) and UDMC R1 is planned work, not delivered; so publication stays blocked until the registry/UDMC owner delivers an accepted implementation plus per-store eligibility evidence for exsel.trade. NULL, stale or missing eligibility means do not publish (fail closed). The Amazon eligibility flag is not a substitute (same contract line).
- **Store:** WooCommerce on Hostinger with theme2exsel; listing state (price, MOQ, stock, hold) keyed by listing and carrying the UPI (UPI consumer contract 3.2, reported).
- **Publication:** UDMC connector (target), with per-store namespaces; no shared edge namespace across businesses (reported, UDMC v4 item D15).
- **Fulfilment:** drop-ship by default; Fulfillable/Mintsoft connector available if stock is held.

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos and paths:**
- Theme and storefront code: `C:\Users\PC\Projects\amazon-dropship-scoring\roadmap\phase2\amazon_own\theme2exsel` (verified to exist 2026-12-12); editions plan in that repo's `research/merchandising/` (reported).
- Clone tooling and evidence: `C:\Users\PC\Digital Mindset\exsel-trade\` (stage scripts, theme zips, CLONE-PLAN.md) (verified 2026-12-12). Treat as history; do not re-run clone stages against the live site.
- Pricing and funnel: `scripts/t2x_envision/` and the Product Funnel docs in the same repo (reported paths in the inventory).

**Standing rules for the coding session (non-negotiable):**
1. **UPI is the key, internally.** Every persisted internal product reference and join uses the `upi` read from `upi.product_upi.upi` by the RESOLVED `product_key` (section 7) (kind-specific calls, RESOLVED only, legacy MPN displays preserved pending the founder's migration decision). Never hand-build, reformat, guess or tie-break a UPI; never write the `upi.*` registry directly; never join on title, SKU, ASIN or EAN. Never put raw `upi` or `product_key` in public, browser or edge payloads, and never add a `upi` column to any sheet other than the generated MOQ view.
2. **Gate B.** Security, payments, pricing, customer-facing text and deploys need an Opus high-effort review plus a Codex read-only QA before merge; if either is unavailable, checkpoint unmerged.
3. **No secrets** in code, logs or docs. Credentials by name only (for example the `WP_SSH_*_TRADE` variables in the Amazon-B2B repo's local env file, held by the founder).
4. **Never merge, push or deploy without founder approval** (or a valid founder-delegated approval from the Master Controller for that named action). Live changes only with a verified backup and LiteSpeed purge.
5. **Reporting chain:** one compact packet to the parent session; the Master Controller alone writes to the founder.
6. **One business per customer surface:** exsel.trade's pages, legal text, emails and assistant answers must never name, hint at, link to or compare with any other founder-owned business, including the store it was cloned from. Remove any leftover names from the clone.
7. **Public-safe boundaries:** never print provider names, score weights, internal programme words or supplier identities on the site.
8. **Marketing hold:** no ads, feeds, pixels or outreach; keep `blog_public = 0` until the founder approves indexing.
9. Test the live site through the Donut **US** profile (market match). Never mint, request or store API keys or proxy tokens: the read-proxy token is a founder item. Do not take over PR 987; it belongs to the CRM session.

## 9. Roadmap, phase gates and KPIs

- **Phase 0 (decide):** done for purpose, entity, law and market (2026-12-13, section 1). Marketing, ads and campaigns stay ON HOLD until the UPI migration finishes and the founder lifts the hold.
- **Phase 1 (clean-up):** legal pages (live as public-review drafts 2026-12-13; founder/counsel approval and banner removal outstanding), operator details, 30 languages parked as drafts, staff logins reviewed, SSH disabled, payment and ads plugins stay off. Gate: a scan finds zero mentions of any other group business on public pages.
- **Phase 2 (UPI and curation):** store registered in the UPI estate; curated range published only for resolved UPIs. Dependency: the registry owner's approved MPN migration, or a documented interim policy, for the 274,075 legacy-format MPN displays; until then any listing whose identity rests only on a legacy MPN display stays unpublished. Dependency: J30 site eligibility, absent today and planned in UDMC R1, is delivered and accepted with per-store evidence for exsel.trade; until then nothing new is published. Gate: 100% of published listings RESOLVED by the registry with identities kept exactly as returned and current affirmative site eligibility; tiers read only through `upi.v_funnel_tier_read`; zero UPIs built or reformatted by this session; zero listings duplicated verbatim from exsel.shop's PDP copy.
- **Phase 3 (wholesale edition):** E2 Wholesale page template with resale-margin band, Gate B passed. Entry gate: a validated Amazon.com fee model (planned; uk-revenue-calc is UK-only and is not a fallback), US landed costs (freight, duty, tariffs), written assumptions, and independent expected-value fixtures that the model passes; until all exist, no margin band is shown anywhere. Gate: claim checks green (no unsupported earnings claims, per FTC rules in section 10; the theme's DMCC scrubber stays on); margin bands recomputed by a Lane 0 script match the page.
- **Phase 4 (open, US only):** before accepting the first paid quote, each check below passes with a named owner (founder assigns; this session prepares the evidence):
  - Supply rights: written confirmation per supplier that resale and drop-ship of the curated brands is allowed.
  - Stock freshness: offer shown only if the supplier stock reading is under 24 hours old and in stock; quotes expire after 48 hours or on any cost move above 2%, whichever is first. Before accepting payment on any quote, re-check stock (reading under 24 hours old, in stock), landed cost and contribution margin against the floor; if any check fails, the quote is re-issued or cancelled, not paid. After payment, the supplier order is placed within one business day; if supply cannot be secured, the buyer gets a full refund within 5 business days (bank transfer) and the line is flagged for review.
  - Contribution margin: quoted lot price in USD, before sales tax, minus supplier cost, freight to the US buyer, US import duty and fees, and payment cost is at least the founder-set floor per lot (to be set; no quote below it). No UK/EU cost or VAT model may be reused for US pricing (reported, status.md section B).
  - US sales tax: the founder decides nexus and registration. Most states use USD 100,000 economic-nexus thresholds (some still add 200 transactions; CA and NY use USD 500,000, NY with more than 100 sales); stock held in a US state can create a registration duty regardless of threshold; resale buyers need exemption (resale) certificates collected and stored before tax-free sales (reported, `S:\q\multisite\tax-research.md` section B, checked 2026-12-12, https://www.cdtfa.ca.gov/industry/wayfair.htm and https://www.tax.ny.gov/pubs_and_bulls/publications/sales/nexus.htm; the multi-state chart is dated Jan 2023, unverified).
  - Fulfilment and returns: delivery promise, damage and returns terms published in trade terms and matched by supplier terms.
  - Product compliance: the curated-range gate in section 10 passed.
  Then indexing on, quote flow live, and marketing only after the hold lifts. Delivery promises must have a reasonable basis (FTC Mail, Internet, or Telephone Order Merchandise Rule: ship within the stated time or 30 days, otherwise obtain consent to delay or refund; reported, https://ftc.gov/business-guidance/resources/business-guide-ftcs-mail-internet-or-telephone-order-merchandise-rule).

**KPIs (owner: this session; sources: UPI registry, Product Funnel tables, Woo and CRM data; reported weekly unless stated):**
- UPI coverage = published listings RESOLVED / published listings; target 100%, daily.
- Range quality = published UPIs in funnel tiers T0 to T1 / published UPIs; target at least 80%.
- Quote demand = quote requests / 1,000 sessions, weekly; baseline in the first 30 days after Phase 4.
- Quote-to-order = quotes paid within 14 days of issue / quotes issued in the issuance month; a month's figure is provisional until 14 days after month end, then mature; target set from the first mature month.
- Average lot value = paid order value in USD before sales tax / paid orders, monthly.
- Repeat rate = first-time buyers of a cohort month with a second paid order within 60 days of their first / first-time buyers in that month; provisional until 60 days after month end, reported mature only after that.
- Resale-margin estimate error = |estimated margin minus buyer-reported margin| on a sample of buyers who volunteer outcomes; sampled evidence only, labelled as such, quarterly.

## 10. Risks, compliance and avoid-list

- **Duplicate content and brand confusion** with the source catalogue (section 5). Keep noindex until differentiated.
- **FTC (US):** the FTC Act bars unfair or deceptive practices, so resale-margin estimates must state assumptions and that results vary. The FTC rule on consumer reviews and testimonials (in force 2024-10-21) bans fake, bought and insider reviews and review suppression, with civil penalties per violation (reported, https://www.ftc.gov/news-events/news/press-releases/2024/08/federal-trade-commission-announces-final-rule-banning-fake-reviews-testimonials).
- **Product compliance for the own curated range (launch gate, now):** as seller and, where it imports, importer of record of goods into the US, the operator must hold certificates of compliance for regulated consumer products; CPSC eFiling of certificate data in ACE has been mandatory for entries since 2026-07-08 (reported, https://cpsc.gov/Newsroom/News-Releases/2026/CPSC-Implements-Mandatory-eFiling-for-Certificates-of-Compliance-Targeting-Dangerous-Foreign-Imports). Before a UPI is published: record the importer of record, applicable CPSC rules and certificate (where required), FCC authorisation for radio devices, manufacturer traceability, and a written recall procedure with an owner. Exact rules per category are to be confirmed by the compliance owner.
- **Marketplace duties if third-party sellers are added (separate later review):** marketplace-facilitator sales-tax collection duties apply state by state (for example New York; reported, https://www.tax.ny.gov/pubs_and_bulls/publications/sales/marketplace.htm), plus FTC review and disclosure duties.
- **Privacy and email (US):** about 20 or more states have comprehensive consumer privacy laws with differing thresholds (some as low as 35,000 consumers), and CCPA can apply to an online-only seller with no California office once thresholds are met (reported, https://www.iapp.org/resources/article/us-state-privacy-laws-overview and https://www.feroot.com/blog/when-do-u-s-state-privacy-laws-apply-scope-and-thresholds). Commercial email is expected to follow the federal CAN-SPAM Act (not researched in this brief; confirm with counsel); the group's primary email rule also applies.
- **Brand and IP:** reselling branded goods needs authentic supply; avoid restricted brands and gated categories that marketplaces block for resellers.
- **Found on the live site, 2026-12-13 (reported, founder-instructions ledger above), all outside the approved scope:**
  - 30 non-English languages on a US-only site (duplicate pages, untranslated legal text, unclear market signal).
  - 185 published items name exsel.shop and 94 name Exsel AI: customer-facing copy that names another founder-owned business breaks standing rule 6 and the founder's one-business rule.
  - Prices are still in GBP: US cost-basis pricing is not built, so no price may be shown as a USD offer.
  Each needs a founder decision (section 11) before any change; the fixes are live customer-facing edits, so Gate B applies.
- **Avoid-list:** do not open checkout before pricing, tax and payment gates pass; do not publish raw scores or supplier names; do not reuse exsel.shop customer data (it was deliberately excluded); do not market during the hold.

## 11. Open founder decisions

**Ruled:** exsel.trade is a US site (USD, US tax, US compliance; 2026-12-12). Decided 2026-12-13: quote-only US wholesale, seller Ejobber LLC (Newark, DE), US law, US-only selling and shipping, buy@exsel.trade, US ASIN market. Still open: the items below, plus minting the read-proxy token for the W1 inventory run.

1. **Purpose:** decided 2026-12-13: quote-only US wholesale platform for resellers.
2. **Operator entity:** decided 2026-12-13: Ejobber LLC (Newark, DE). The pages naming it are live as public-review drafts (2026-12-13 18:05Z); still open: founder/counsel approval of the legal text and removal of the draft banner, required before trading.
3. **Catalogue strategy:** keep the 7,447-product clone or cut to a curated funnel-tier range. Recommendation: cut to a curated range of a few hundred UPIs and unpublish the rest.
4. **Operator jurisdiction:** settled by item 2. Ejobber LLC is a US entity and US law governs. Recommendation: confirm with counsel that no UK/EU processing establishes another regime.
5. **Extra languages: decided 2026-12-13 (founder): park them for the future.** Set the 30 non-English language versions to draft/unpublished (reversible, backup first, Gate B), not deleted; the live site is US English only until the founder reopens them.
6. **Items naming exsel.shop (185) and Exsel AI (94):** rewrite the copy or unpublish those items. Recommendation: unpublish now (reversible), then rewrite under Gate B so that no item names another business.
7. **GBP prices:** hide prices, or convert them to USD before a US cost-basis model exists. Recommendation: hide all prices (quote-only already allows this) until the US quote-pricing model passes its gate; never show a converted GBP price as a USD offer.

## 12. Sources

Local (read 2026-12-12): `C:\Users\PC\Digital Mindset\exsel-trade\CLONE-PLAN.md`; `C:\Users\PC\second-brain\wiki\lessons\20261012-digital-mindset-public-portfolio-boundaries.md`; `C:\Users\PC\second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`; `C:\Users\PC\second-brain\wiki\lessons\fulfillable-mintsoft-api-woocommerce-connector-setup-and-loading-apps-script-via-monaco.md`; `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`; `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`; `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md`; memory notes `exsel-payment-platform-state.md`, `theme2exsel-segment-editions.md`, `exsel-shop-live-store-facts.md` (Amazon-B2B project memory) and `envision-connect-com-theme2exsel.md`, `trade-sites-geo-block-test-via-uk.md` (skill-webhook project memory).

Web (searched 2026-12-12). US sources cited in the body: https://ftc.gov/business-guidance/resources/business-guide-ftcs-mail-internet-or-telephone-order-merchandise-rule ; https://www.ftc.gov/news-events/news/press-releases/2024/08/federal-trade-commission-announces-final-rule-banning-fake-reviews-testimonials ; https://cpsc.gov/Newsroom/News-Releases/2026/CPSC-Implements-Mandatory-eFiling-for-Certificates-of-Compliance-Targeting-Dangerous-Foreign-Imports ; https://www.cdtfa.ca.gov/industry/wayfair.htm ; https://www.tax.ny.gov/pubs_and_bulls/publications/sales/nexus.htm ; https://www.tax.ny.gov/pubs_and_bulls/publications/sales/marketplace.htm ; https://www.iapp.org/resources/article/us-state-privacy-laws-overview ; https://www.feroot.com/blog/when-do-u-s-state-privacy-laws-apply-scope-and-thresholds . The UK/EU sources below are historical background from before the 2026-12-12 US ruling, kept only for the operator-jurisdiction decision (section 11 item 4); they do not govern the US site:
- https://www.digitalcommerce360.com/2026/07/24/alibaba-accio-work-agentic-ai-b2b-sourcing/
- https://www.digitalcommerce360.com/2025/11/14/alibaba-com-debuts-agentic-ai-mode-europe/
- https://www.lilachbullock.com/faire-alternatives/
- https://www.cbinsights.com/compare/ankorstore-vs-faire-1
- https://techcrunch.com/2023/12/14/qogita-raises-86m-series-b-to-compete-with-ankorstore-in-europe
- https://business.amazon.co.uk/en/find-solutions/reduce-costs/savings-discounts
- https://www.imarcgroup.com/uk-b2b-e-commerce-market
- https://developers.google.com/search/docs/crawling-indexing/canonicalization
- https://developers.google.com/search/docs/advanced/guidelines/duplicate-content
- https://www.gov.uk/government/publications/unfair-commercial-practices-cma207/unfair-commercial-practices
- https://www.legislation.gov.uk/ukpga/2025/20
- https://www.gov.uk/government/publications/general-product-safety-regulations-northern-ireland/eu-regulation-2023988-on-general-product-safety-detailed-guidance
- https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/business-to-business-marketing/
- https://www.gov.uk/government/publications/product-safety-and-metrology-regulatory-changes-ukca-and-ce-regimes/product-safety-and-metrology-regulatory-changes-ukca-and-ce-regimes
