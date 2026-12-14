# P10 Exsel.shop — Standing Project Brief (v2, 2026-12-13)

> Status: standing brief v2, updated for the founder's 2026-12-13 decisions (record `S:\q\p10\founder-decisions-20261213.md`, including its later role correction). v1 passed Codex QA on 2026-12-13; v2 needs a fresh Codex QA. Owner: the project session.

Labels used throughout: **verified** = seen in a local file or live record on the date given, with the path or URL; **reported** = a claim from a handover, memory note or session record that this brief did not re-check. Unlabelled text is recommendation.

## 1. Mission and business model

**Founder decisions, 2026-12-13 (reported, `S:\q\p10\founder-decisions-20261213.md`, read 2026-12-13):**
- **Role (decided):** exsel.shop is a **US B2C retail webstore**, selling single and multiple items with card checkout, with traffic from ads and social platforms once the marketing hold lifts ("pretty much like a Shopify webstore"). An earlier same-day answer, "quote-only wholesale", was superseded by the founder. Older records calling exsel.shop a trade storefront (reported, `C:\Users\PC\second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`) no longer apply.
- **Seller entity:** Ejobber LLC, Newark, Delaware. The live legal pages still name Exsel AI Inc., so they need a customer-facing legal-text change under Gate B plus a live-apply approval.
- **Law:** US law governs terms, privacy and compliance. Every exsel.* site is US (Master Controller market map, 2026-12-12).
- **ASIN scope:** store SKUs use US ASINs; no UK-scope writes.
- **Fulfilment:** supplier drop-ship; no stock is held.
- **No overlap with exsel.trade (P9):** exsel.trade sells reseller lots (MOQ wholesale) to resellers; exsel.shop sells single and multiple retail units to consumers and small businesses.
- **Catalogue hygiene:** published listings that cannot resolve a UPI are hidden (set private, reversible).

**Business model:** retail margin in USD on single and multiple-unit orders, paid by card or wallet once the payment platform passes its gates. Each order is placed with the supplier, who ships direct to the customer. Non-US sales are out of scope. The store also showcases the platform's certified product pages (theme2exsel plus claim gates), which supports the iPaaS licensing story.

**Product ambition (founder, 2026-12-13; reported, `S:\q\p10\founder-decisions-20261213.md`):** "make sure it's the most futuristic version of the Shopify": an AI-native, agentic-commerce B2C store that matches or beats Shopify's latest Editions. Status: direction, not yet scope. An R&D packet is in progress (`S:\q\p10\research\futuristic-store-rd-20261213.md`, file dated 2026-12-13) and a vision and roadmap addendum is to follow. Until the founder accepts that addendum, the approved requirements are only those in sections 6 and 9; any ambition feature is a research proposal, not a commitment.

## 2. Customers, markets and value proposition

**Customers (assumed):**
- Small businesses, home offices and prosumers buying IT, office and electronics items in ones and twos.
- US consumers and small businesses, shipped to US addresses only; states phased in as sales-tax registration allows (section 10).

**Value proposition:**
- **Trustworthy pages:** every product page is built from verified data with the claim scrubber on, so specifications, prices and delivery are accurate (no inflated claims, no hidden charges).
- **Total price up front:** delivery and estimated sales tax shown before checkout; US rules on junk fees are evolving, and clear totals are both a trust and a conversion lever.
- **Local language and currency:** 31 configured locales and compiled language packs (reported, brain page `C:\Users\PC\second-brain\wiki\projects\theme2exsel.md`, last verified there 2026-09-29).

**Competitors:** the US B2C buyer compares with Amazon.com, Walmart, Best Buy and specialist online IT retailers. The shop cannot win on range or brand; it wins on curated, in-stock, well-documented products at a fair total price. US competitor and pricing research is a gap in this version (the UK retailer references in v1 no longer apply).

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module names follow the capability inventory (`C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, verified 2026-12-12).

**Consumes:**
- #17 theme2exsel storefront and page-design skill: live theme, DMCC gates, 31 locales.
- #7 Media360 and #9 Keepa: product content, images, price references (the 134 "A5 pick" pages published on 2026-10-09 came from this path; reported, memory `exsel-shop-live-store-facts.md`).
- #5 FMS, #6 Fetch_Suppliers_Feeds, #13 ITScope (when accepted): cost and stock.
- #15 Set-prices / Dynamic Pricing Agent: retail price rules (a retail band will differ from the trade band).
- #11 Product Funnel: which products deserve a full certified page.
- #18 assistant stack (bridge, guards, tracing) as the shop assistant.
- UPI registry: exsel.shop is `upi.ent_store` key for store code `exsel.shop` (reported, UDMC v4, 2026-12-12).

**Should provide:**
- The **checkout reference implementation** for the group once the payment platform (pod-engine, Exsel Payment Bridge) is deployed, because exsel.shop already carries the bridge (reported, memory `exsel-payment-platform-state.md`, 2026-10-15).
- The **localisation reference**: catalogue translation with machine-translation provenance, separate from theme translation.

**Module status, 2026-12-12 (supersedes the 2026-12-04 inventory where they differ; reported, `S:\q\multisite\status.md` section B and `S:\q\golive\board.md`, 2026-12-12):** exsel.* sites are **US market, module architecture only**. US pricing lane (USD, US cost basis and thresholds): not started, blocked on the founder's US gross-profit rules and fulfilment model; US sales tax: not started, founder decides nexus and registration; US Amazon marketplace data: not started; SEO, tags, chat, checkout, feeds and UDMC: not started, with **a Meta pixel only** (no GA4 or Ads tags). Registry: exsel.shop is listed, 10,922 of 13,873 listings with a UPI ("BUILDING" on the board). **No owner session was found for exsel.shop** on the board; this session is the proposed owner. Founder ruling: every store backend is built on envision-connect.com's backend, so exsel.shop reuses those modules once they are store-parameterised (pricing engine, feed and intake are single-store today), with its own US pricing and tax lane.

**Gaps that block it:**
- Payment platform not live: bridge active but WooCommerce Stripe inactive, no payment selector at checkout, engine not deployed (reported, 2026-10-15). No newer evidence locally.
- Catalogue translation is separate from theme packs; the DeepL quota was exhausted at the last note (reported, inventory 2.13).
- 2,951 of 13,873 exsel.shop products had no registry UPI (reported, UDMC v4: 10,922 of 13,873). This does not mean they are unpublished: the Phase 1 report found 1,894 published listings without a UPI (section 9).
- #14 Spine and the Sheets-to-code waves are unfinished, so automated price and stock for a second priced store add operational risk.

## 4. Current state (verified facts, dated, with source paths)

- **Domain and hosting:** exsel.shop has been live since 2026-10-09 21:21 UTC as the renamed shop.exsel.ai; an .htaccess rule 301-redirects old shop.exsel.ai links; files still sit under the shop.exsel.ai site folder on Hostinger; LiteSpeed cache must be purged after changes; on this host `wp db export` silently writes nothing, so backups use mysqldump (reported, memory `exsel-shop-live-store-facts.md`, 2026-10-09).
- **Theme:** theme2exsel 1.2.5-dev active; product data contract in `inc/product.php` (title, SKU, GTIN, images, About bullets, `ff_specs`, `ff_documents`, `ff_box_contents`, `ff_reasons`, `ff_moq`, `ff_delivery`) (reported, same memory).
- **Catalogue size:** 7,447 products and 499 categories measured read-only on 2026-10-14 (verified, `C:\Users\PC\Digital Mindset\exsel-trade\CLONE-PLAN.md`, read 2026-12-12); SKU equals ASIN, GTIN in product meta (reported). The UDMC v4 count of 13,873 listings for exsel.shop (reported, 2026-12-12) is higher than the October product count; the difference (variations, later imports or counting basis) is unexplained and must be reconciled before any cutover.
- **Customers:** exsel.shop held 191 customer accounts on 2026-10-14 (verified, CLONE-PLAN.md, which excluded them from the exsel.trade copy). Their consent basis and origin are not documented locally; treat as personal data under the US state privacy laws in section 10.
- **Legal pages:** nine legal policy types published across 31 locales using the Exsel AI Inc. name and a Delaware address, with unknown registration and country facts left as explicit gaps; public display is not legal clearance for paid checkout (reported, brain page theme2exsel.md, last verified 2026-09-29).
- **Consent:** the cookie banner keeps a "Reject all" option on exsel.shop under PECR/ICO rules (reported, session "Envision Connect PPC ads", transcript search 2026-12-12).
- **Reachability:** exsel.shop returns a 403 LiteSpeed page to this PC's country by design; historically checked through the Donut UK profile (reported, memory `trade-sites-geo-block-test-via-uk.md`, 2026-12-09); since the 2026-12-12 US ruling, test through the Donut US profile (section 8 rule 9).
- **Rollout position:** in the UDMC plan exsel.shop is the second cutover after envisionconnect.shop in step R6, each needing its own per-site business plan (reported, UDMC v4 line 329).
- **Marketing:** ON HOLD since 2026-12-09 for all businesses (reported, PPC strategy banner, refreshed handovers 2026-12-12).

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

- **US demand signal:** US ecommerce was 16.4% of total retail sales in Q3 2025 (USD 310.3 billion, seasonally adjusted), and the Census Bureau's 2026-11-19 release puts Q3 2026 ecommerce up 10.4% year on year against 5.6% for all retail (reported, https://www.census.gov/retail/ecommerce.html and https://fred.stlouisfed.org/series/ECOMPCTNSA, searched 2026-12-13). Online demand is growing faster than retail as a whole; this is a market signal, not evidence of demand for this shop.
- **US competitors (reported, searched 2026-12-13):**
  - **Amazon.com third-party sellers:** the price ceiling for every UPI. Seller costs there are a 15% referral fee in most categories (6% to 45% range, USD 0.30 minimum) plus FBA fees of about USD 3.54 for a 6 to 8 oz small-standard item priced USD 10 to 50, with a 3.5% fuel and logistics surcharge since 2026-04-17 (https://sellercentral.amazon.com/gp/help/external/200735910, https://amzprep.com/amazon-fba-fees/; third-party fee tables, confirm in Seller Central).
  - **Walmart.com:** free shipping from USD 35 for non-members, no minimum for Walmart+ members (USD 98 a year) (https://corporate.walmart.com/news/2020/12/02/walmart-putting-something-extra-under-the-tree-for-members-removing-shipping-minimum-on-walmart-com-orders; the non-member rule rests on 2026 secondary guides).
  - **Target.com:** general merchandise at prices close to Walmart (sample below).
  - **Five Below:** USD 1 to 5 trend items; online free shipping is not reliably offered, so shoppers buy online and collect in store (https://thekrazycouponlady.com/tips/store-hacks/five-below-free-shipping).
  - **Temu:** stopped shipping from China to the US in May 2025 after the de minimis exemption ended; US orders now come from local sellers, with deep discounts to win back users (https://techcrunch.com/2025/05/03/temu-stops-shipping-products-from-china-to-the-u-s/, https://www.bloomberg.com/news/articles/2025-09-08/temu-plots-aggressive-us-comeback-with-60-price-cuts).
- **Delivered-price samples (reported from review roundups and retailer listings, searched 2026-12-13; live Amazon.com buy-box prices are not yet sourced, gap):**
  - Insulated bottle, 24 oz: Owala FreeSip USD 29.97 at Walmart and USD 24.49 at Target (https://www.walmart.com/ip/14638614659, https://gearjunkie.com/water/best-insulated-water-bottles).
  - LED desk lamp: Lepro about USD 22.99 on Amazon; TaoTronics about USD 35 (https://the-gadgeteer.com/2026/07/21/led-desk-lamps-under-35/).
  - 20 W USB-C wall charger: Belkin under USD 15, Anker under USD 20 (https://bestreviews.com/electronics/charging-power/best-wall-chargers).
  All three sit below the USD 35 Walmart free-shipping line, so a buyer comparing delivered prices sees a single item ship free from Amazon (Prime) or Walmart (Walmart+) but not from exsel.shop unless it absorbs delivery.
- **Returns:** the NRF forecasts 19.3% of US online sales returned in 2025 (15.8% across all retail) (reported, https://nrf.com/media-center/press-releases/consumers-expected-to-return-nearly-850-billion-in-merchandise-in-2025).
- **Indicative unit economics (assumptions, not accepted; solve for the most the shop can pay per unit landed in the US):** max landed cost = ceiling − payment fee (assumption 3%) − US delivery (assumption USD 6.00 a parcel) − returns allowance (19.3% × assumed USD 8.00 per return = USD 1.54) − minimum margin (assumption 15% of price).
  - Bottle at USD 24.49: 24.49 − 0.73 − 6.00 − 1.54 − 3.67 = **USD 12.55**.
  - Lamp at USD 22.99: 22.99 − 0.69 − 6.00 − 1.54 − 3.45 = **USD 11.31**.
  - Charger at USD 15.00: 15.00 − 0.45 − 6.00 − 1.54 − 2.25 = **USD 4.76**; delivery is 40% of the price, so low-price items only work in multi-item baskets.
  - The floor rule then applies: no price below exsel.trade's delivered trade price for the same UPI. exsel.trade has no accepted prices yet, so this check is pending. Any UPI whose floor exceeds the Amazon.com ceiling goes to hold.
- **Consumer law shapes the offer (US):** the FTC Mail, Internet, or Telephone Order Merchandise Rule requires a reasonable basis for stated shipping times, shipping within 30 days when no time is stated, and consent to delay or a prompt refund otherwise (reported, https://ftc.gov/business-guidance/resources/business-guide-ftcs-mail-internet-or-telephone-order-merchandise-rule). There is no general federal 14-day online cancellation right like the UK's; returns terms are a commercial choice that must be stated clearly and honoured (author's reading, not legal advice).
- **US sales tax:** each state sets its own economic-nexus threshold, mostly USD 100,000 in sales (some also 200 transactions); California USD 500,000; New York USD 500,000 and more than 100 sales; stock held in a state can create a registration duty regardless of threshold (drop-ship removes stock-based presence only; physical presence can still arise from offices, representatives or other arrangements, and some states such as California aggregate related-entity sales, which matters for a founder with several businesses); Delaware, Oregon, Montana and New Hampshire have no general sales tax (reported, `S:\q\multisite\tax-research.md` section B, checked 2026-12-12; https://www.cdtfa.ca.gov/industry/wayfair.htm, https://www.tax.ny.gov/pubs_and_bulls/publications/sales/nexus.htm; the multi-state chart is dated Jan 2023, unverified). Nexus and registration are a founder decision with an adviser.
- **US product safety:** CPSC eFiling of certificate-of-compliance data has been mandatory for regulated consumer products entering the US since 2026-07-08 (reported, https://cpsc.gov/Newsroom/News-Releases/2026/CPSC-Implements-Mandatory-eFiling-for-Certificates-of-Compliance-Targeting-Dangerous-Foreign-Imports). Whoever is importer of record needs certificates for regulated items before goods ship to US customers.

Pricing direction (proposal), all prices in USD and compared on the same basis (delivered to the customer, before sales tax, which is added at checkout by state):
- Floor = supplier cost + freight to the US + US import duty and fees + payment fee + fulfilment and handling + returns allowance + minimum retail margin, and not below the delivered trade price of a sister US store for the same UPI (avoids channel conflict). No UK/EU cost or VAT model may be reused (reported, `S:\q\multisite\status.md` section B).
- Ceiling = the Amazon.com delivered price for the same UPI (US Amazon data through Media360 is not confirmed yet; status.md section B).
- If floor is at or below ceiling: price inside the band per the pricing agent's rule. If floor exceeds ceiling, there is no profitable compliant price: the listing goes to hold and the review queue, never published at a loss or above the reference.

## 6. Product scope (MVP / Next / Later modules)

**MVP (US, after the UPI migration and the founder's US pricing and tax decisions):**
- Published range limited to listings with a resolved UPI and a certified page; unresolved listings stay unpublished.
- Total-price display (product, delivery, estimated sales tax) on every page and in the basket; claim gates on.
- **Pre-publication product checks (prerequisite for publishing each product and for enabling checkout on it):** US voltage and plug (120 V, Type A/B) and US-relevant specifications checked per UPI; CPSC certificate of compliance and eFiling evidence for regulated items; FCC authorisation for radio devices; import eligibility confirmed by the compliance owner. A product failing any check stays unpublished.
- **Drop-ship duties:** card checkout only after the Phase 3 gate; each order is placed with the supplier only after a stock re-check under 24 hours old; shipping-time promises are set from the supplier's stated lead time plus a buffer, with consent to delay or a prompt refund when a supplier slips (FTC Mail Order Rule, section 5); a US returns and refund policy (window, condition, who pays return shipping, refund timing) aligned with supplier return terms and reviewed by a US legal adviser before publication.
- Data-protection review of the 191 existing customer accounts before any contact.

**Next:**
- Card checkout through the payment platform after its gates (GP1 to GP10) pass with Gate B.
- Shop assistant on the assistant stack (product Q&A, order status, returns help).
- Connector-based price and stock publication (UDMC R6) after envision-connect.com's cutover proves out.

**Pending research (not approved scope):** AI-native and agentic-commerce features from the R&D packet (section 1), each listed as a proposal with evidence, cost and integration point; none is built before the Phase 0b decision.

**Later:**
- US English catalogue copy polish (units, spelling) beyond the MVP safety checks.
- Additional US states as sales-tax registrations are completed. Non-US markets are out of scope unless the founder changes the map.
- Marketplace feeds after the marketing hold lifts.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

- **Product key (UPI rules):** the UPI is the second unique key; `row_key` stays the primary key (verified, `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md` and `C:\Users\PC\Projects\amazon-dropship-scoring\docs\upi-v5\UPI-CONSUMER-CONTRACT.md` section 2, both read 2026-12-12). Formula, strict priority: (1) GTIN only if it passes the GS1 check digit, left-padded with zeros to 14 digits, `GTIN-<14>`; (2) else a valid ASIN with its known country, `ASIN-<CC>-<ASIN>`; (3) else `MPN-` + the first 2 characters of the brand + `-` + MPN, upper case, punctuation kept; (4) none of these: no UPI, the product is ignored. **Migration boundary:** 274,075 existing registry MPN displays use the older `MPN-<brand_key>-<lower-case letters/digits>` form and re-issuing them awaits a founder decision (verified, same formula file). Until the registry owner publishes that migration or an interim policy, keep exactly the identity the registry returns; this session never constructs, reformats or re-issues a UPI. **Resolver calls by identifier kind** (contract section 2): `upi.resolve_product('gtin', code)` with no scope; `('asin', asin, market)` with the market required; `('mpn', mpn, brand)` with the brand as written; `('universal_id', id)` for the store stamp in `exsel_universal_id` post meta; listings via `upi.resolve_listing(asin, market, gtins[])`. Persist a result only when RESOLVED; AMBIGUOUS, CONFLICT and UNKNOWN are never tie-broken. **Read step (mandatory):** the resolver returns a `product_key`; read the canonical UPI from `upi.product_upi.upi` by that `product_key` (or from `app.product_upi_final_20261211`), then persist and join on that `upi` internally. `universal_id` is never stored, joined on or shown as the UPI; `product_key` stays the registry's internal id. This follows the newer directives (UPI handover 2026-12-11 baseline and UDMC v4 standing rule 1, 2026-12-12), which take precedence over the 30 Nov consumer contract where that contract names `product_key` as the identity (reported, both read 2026-12-12). ASIN, EAN, SKU and Woo ids are attributes. **Where UPIs may appear:** internal tables and order lines only. Raw `upi` and `product_key` never go into public, browser or edge payloads (UDMC v4 R2 leak guard); the only sheet allowed a `upi` column is the generated, signed, uniqueness-checked Envision MOQ view, which no job reads as input (reported, UDMC v4 lines 323 and 434-441, 2026-12-12).
- **Listing state** (price, stock, hold, locale) keyed by listing, carrying the UPI (UPI consumer contract 3.2, reported). Ad, feed and pixel ids stay listing ids, never the UPI. Under drop-ship, stock is the supplier feed reading; a listing whose reading is older than 24 hours goes to hold.
- **Data stores:** DM CRM Supabase (UPI registry, product facts in `app.product_unified`, cost in `app.product_cost`, `app.active_eur_per_gbp()` used only for EUR/GBP conversions it actually supports; no USD rate source exists yet, so US pricing stays blocked until a founder-approved USD FX contract is accepted, stating the source (for example ECB reference rates), direction (source currency to USD), a freshness limit of 24 hours and refusal to price when the rate is missing or stale), My Scraper (Keepa, FMS offers), WooCommerce on Hostinger.
- **Payments:** pod-engine (Stripe prepaid adapter, bank transfer, ledger and reconciliation) plus the Exsel Payment Bridge WooCommerce plugin; not deployed (reported, 2026-10-15).
- **Publication:** UDMC connector, per-store namespace (reported, UDMC v4).

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos and paths (verified to exist 2026-12-12):**
- `C:\Users\PC\Projects\amazon-dropship-scoring\roadmap\phase2\amazon_own\theme2exsel` (theme), `roadmap\phase2\amazon_own\exsel-payment-bridge` (Woo payment plugin), `services\pod-engine` (payment engine), `scripts\t2x_envision\` (pricing patterns to adapt), `docs\upi-v5\` (UPI consumer contract).
- Theme edits: compile through the packager, never edit compiled CSS directly (reported, memory `exsel-shop-live-store-facts.md`).
- Skills: `theme2exsel-page-design`, `media360`, `set-prices` (pattern), `db-map`.

**Standing rules for the coding session (non-negotiable):**
1. **UPI is the key, internally.** Every internal product table, job and order line carries `upi`, obtained only from the registry resolver as set out in section 7 (kind-specific calls, RESOLVED only, legacy MPN displays preserved pending the founder's migration decision). Never hand-build, reformat, guess or tie-break a UPI; never write the `upi.*` registry directly; never join on title, SKU, ASIN or EAN. Never put raw `upi` or `product_key` in public, browser or edge payloads, and never add a `upi` column to any sheet other than the generated MOQ view.
2. **Gate B.** Security, payments, pricing, customer-facing text (including product pages and legal pages) and deploys need an Opus high-effort review plus a Codex read-only QA before merge; if either is unavailable, checkpoint unmerged.
3. **No secrets** in code, logs or docs. Credentials by name only (for example the `WP_SSH_PASSWORD_ENVISION` login and Stripe keys, held by the founder). Agents never type payment or bank details.
4. **Never merge, push or deploy without founder approval** (or a valid founder-delegated approval from the Master Controller for that named action). Live changes only after a mysqldump backup and a LiteSpeed purge.
5. **Reporting chain:** one compact packet to the parent session; the Master Controller alone writes to the founder.
6. **One business per customer surface:** exsel.shop's pages, emails, legal text and assistant answers must never name, hint at, link to or compare with any other founder-owned business.
7. **Do not claim paid checkout is live** without a new end-to-end receipt.
8. **Marketing hold:** no ads, feeds, pixels or customer emails until the founder lifts the hold after the UPI migration.
9. Test the live site through the Donut **US** profile (market match).

## 9. Roadmap, phase gates and KPIs

- **Phase 0 (role decision):** done; the founder decided B2C retail on 2026-12-13 (section 1). Marketing, ads and campaigns stay ON HOLD until the UPI migration finishes and the founder lifts the hold.
- **Phase 0b (ambition decision, owner: this session prepares, founder decides):** the R&D packet is finished and QA'd, and the vision and roadmap addendum is written. Gate: the founder accepts, edits or rejects each proposed feature in writing; accepted features enter sections 6 and 9 in a new brief version with a fresh Codex QA. Until then this roadmap is the approved baseline, not the complete standing direction.
- **Phase 1 (hygiene):** the read-only Phase 1 report (reported, `S:\q\p10\phase1-readonly-20261213.md`) explains the count gap (13,873 includes about 6,413 private and 83 draft products; 7,457 published) and finds published UPI coverage of 5,563 of 7,457 (74.6%). The founder approved hiding the published no-UPI listings (set private, reversible, under Gate B with a mysqldump backup and LiteSpeed purge). The approval was relayed as 1,874, while the report computes 1,894 (7,457 minus 5,563); before any change the exact manifest is rebuilt from current resolver results after the registry owner's re-resolve, reconciled against a live recount, and confirmed with the founder. 191 customer accounts: 3 with orders, no marketing consent recorded. Gate: zero unresolved published listings after the operation; live recount matches the manifest.
- **Phase 2 (US retail-ready):** total-price display with sales-tax calculation for registered states, shipping-time promises that meet the FTC rule, US returns policy, US operator and legal facts confirmed, US privacy notice. Gate: Gate B passed on legal and checkout text; claim checks green.
- **Phase 2b (commercial validation, before the pricing policy is accepted):** for a sample of at least 30 candidate UPIs across at least 3 product types: verified Amazon.com delivered prices, sourced US landed costs (supplier, freight, duty, tariffs), a quoted US parcel rate and the payment fee. Gate: at least 60% of the sample clears floor ≤ ceiling at the founder's minimum margin (target, assumption), the sister-store floor check passes, and the founder accepts the pricing policy in writing; otherwise the US retail case is re-scoped.
- **Phase 3 (payments):** payment platform deployed behind its gates. Entry gate (no payment by any method, bank transfer included, is taken before all hold): an accepted, tested US pricing engine (none exists today; the group's pricing tooling is UK-only); stock freshness (supplier reading under 24 hours, re-checked before payment); verified Amazon.com reference data for every priced UPI; the hold behaviour (a listing with stale stock, stale reference data or no accepted price is withdrawn from sale automatically); founder-approved margin rules and landed costs (section 11.5); supplier lead times on file for every published UPI. Exit gate: one end-to-end paid test order reconciled in the ledger with the UPI on the order line.
- **Phase 4 (US scale-up):** add states only after their registration is in place; each added state requires sales-tax configuration tested with one test order, and the privacy notice reviewed against that state's law if its thresholds are met. Gate: adviser-confirmed tax and privacy checklist per state.

**KPIs (owner: this session; sources: UPI registry, Woo orders, payment-engine ledger, assistant traces; reported weekly unless stated; baselines set in the first 30 days after Phase 3, targets then proposed to the founder):**
- UPI coverage = published listings RESOLVED / published listings; target 100%, daily.
- Conversion = paid orders / consented sessions, weekly. Source gap: no GA4 or other session analytics is installed (Meta pixel only, section 4), so this KPI starts only after a consent-gated first-party analytics source is approved and live.
- Average order value = paid order value in USD before sales tax / paid orders, monthly.
- Return rate (cohort = orders delivered in the month; provisional until 30 days after the month ends, then matured) = orders with any return within 30 days / orders delivered in the month; returns cost per order = total return shipping, refunds of delivery and write-offs / orders delivered.
- Payment success = payments authorised and captured / checkout payment attempts, weekly; target at least 95% once card payments are live.
- Price accuracy = orders with no post-order price correction / paid orders; target 100%.
- Assistant resolution (cohort = conversations started in the week; matured 7 days after the week ends) = conversations closed without human handoff and without a follow-up contact within 7 days / conversations, weekly.

## 10. Risks, compliance and avoid-list

- **FTC (US):** unfair or deceptive practices are barred; the rule on consumer reviews and testimonials (in force 2024-10-21) bans fake reviews; buying reviews with incentives conditioned on their sentiment; insider reviews without disclosure of the material connection; and suppressing negative reviews by threats or by hiding them from the site, with civil penalties per violation (reported, https://www.ftc.gov/news-events/news/press-releases/2024/08/federal-trade-commission-announces-final-rule-banning-fake-reviews-testimonials).
- **Shipping promises:** FTC Mail, Internet, or Telephone Order Merchandise Rule (section 5).
- **US state privacy:** about 20 or more states have comprehensive consumer privacy laws, some applying from 35,000 consumers, and CCPA can reach an online-only seller with no California office once thresholds are met (reported, https://www.iapp.org/resources/article/us-state-privacy-laws-overview and https://www.feroot.com/blog/when-do-u-s-state-privacy-laws-apply-scope-and-thresholds). The 191 existing accounts need a documented basis before any contact; marketing email is expected to follow the federal CAN-SPAM Act (not researched here; confirm with counsel).
- **Product safety:** CPSC certificates and eFiling for regulated items; FCC authorisation for radio devices (to be confirmed per category by the compliance owner).
- **Legal entity mismatch:** live legal pages name Exsel AI Inc.; the seller is Ejobber LLC. No card checkout opens until a Gate B legal-text change names the seller.
- **Duplicate content** with exsel.trade, a copy of this catalogue (reported, P9 brief); the founder's split (reseller lots there, retail units here) needs distinct page copy.
- **Avoid-list:** do not open card checkout before the payment gates pass; do not email the 191 accounts; do not ship to states where required sales-tax registration is missing; do not sell outside the US; do not price a UPI below a sister trade store; do not publish unresolved listings.

## 11. Open founder decisions

**Decided 2026-12-13 (section 1):** 1 role = US B2C retail; 3 card checkout (after the payment gates); 4 fulfilment = supplier drop-ship; seller entity Ejobber LLC; US law; US ASIN scope; no overlap with exsel.trade (reseller lots there, retail units here). Still open:

2. **US sales-tax registrations:** which states, from what date. Recommendation: before card checkout opens, an adviser-approved state matrix covering physical, economic, related-entity and drop-shipping obligations, encoded as registration and destination-state gates at checkout (no sale ships to a state where the matrix says registration is needed and not done), run through a sales-tax service.
5. **Landed costs and gross-profit thresholds:** approve the landed-cost build (supplier cost, freight, duty, tariffs, payment fees) and the minimum gross profit per order and per unit that the US pricing engine must enforce. Recommendation: no price goes live until both are approved and encoded in tested fixtures.
6. **Confirm the "US laws" reading:** US law governs terms, privacy and compliance (the decision record asks for this confirmation).

## 12. Sources

Local (read 2026-12-12): `C:\Users\PC\second-brain\wiki\syntheses\exsel-ai-platform-public-safe-architecture-map.md`; `C:\Users\PC\second-brain\wiki\projects\theme2exsel.md`; `C:\Users\PC\Digital Mindset\exsel-trade\CLONE-PLAN.md`; `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`; `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`; `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md` and the PPC strategy file there; memory notes `exsel-shop-live-store-facts.md`, `exsel-payment-platform-state.md`, `theme2exsel-segment-editions.md` (Amazon-B2B project memory) and `trade-sites-geo-block-test-via-uk.md` (skill-webhook project memory); session transcript search results.

Web (searched 2026-12-12 and 2026-12-13; US sources only, UK examples removed under the US ruling):
- https://www.census.gov/retail/ecommerce.html
- https://fred.stlouisfed.org/series/ECOMPCTNSA
- https://sellercentral.amazon.com/gp/help/external/200735910
- https://amzprep.com/amazon-fba-fees/
- https://corporate.walmart.com/news/2020/12/02/walmart-putting-something-extra-under-the-tree-for-members-removing-shipping-minimum-on-walmart-com-orders
- https://thekrazycouponlady.com/tips/store-hacks/five-below-free-shipping
- https://techcrunch.com/2025/05/03/temu-stops-shipping-products-from-china-to-the-u-s/
- https://www.bloomberg.com/news/articles/2025-09-08/temu-plots-aggressive-us-comeback-with-60-price-cuts
- https://www.walmart.com/ip/14638614659
- https://gearjunkie.com/water/best-insulated-water-bottles
- https://the-gadgeteer.com/2026/07/21/led-desk-lamps-under-35/
- https://bestreviews.com/electronics/charging-power/best-wall-chargers
- https://nrf.com/media-center/press-releases/consumers-expected-to-return-nearly-850-billion-in-merchandise-in-2025
- https://ftc.gov/business-guidance/resources/business-guide-ftcs-mail-internet-or-telephone-order-merchandise-rule
- https://www.cdtfa.ca.gov/industry/wayfair.htm
- https://www.tax.ny.gov/pubs_and_bulls/publications/sales/nexus.htm
- https://cpsc.gov/Newsroom/News-Releases/2026/CPSC-Implements-Mandatory-eFiling-for-Certificates-of-Compliance-Targeting-Dangerous-Foreign-Imports
- https://www.ftc.gov/news-events/news/press-releases/2024/08/federal-trade-commission-announces-final-rule-banning-fake-reviews-testimonials
- https://www.iapp.org/resources/article/us-state-privacy-laws-overview
- https://www.feroot.com/blog/when-do-u-s-state-privacy-laws-apply-scope-and-thresholds
- https://www.gov.uk/online-and-distance-selling-for-businesses/cancellations
- https://vat-one-stop-shop.ec.europa.eu/one-stop-shop_en
- https://www.kvk.nl/en/international/vat-rules-for-e-commerce-in-the-eu/
- https://www.gov.uk/government/publications/general-product-safety-regulations-northern-ireland/eu-regulation-2023988-on-general-product-safety-detailed-guidance
- https://www.gov.uk/government/publications/unfair-commercial-practices-cma207/unfair-commercial-practices
- https://cms.law/en/gbr/legal-updates/the-dmcc-act-consumer-elements-come-into-force-from-6-april-2025
- https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/business-to-business-marketing/
- https://www.legislation.gov.uk/ukpga/2025/20
