# P1 Envision Connect — Standing Project Brief (v1, 2026-12-12)

> Status: standing brief v1, Codex intelligence-chain external QA PASS 2026-12-13 (receipt C:\q\icqa\20261213T091153064294Z\external_qa_receipt.json; per-brief verdict qa\P1-envision-connect.codex.json). Owner: the project session. Changes need a fresh Codex QA.

Labels used throughout: **verified** = seen in a local file, live database note or live page on the date given, with the path or URL; **reported** = a claim made by a handover, memory note or session record that this brief did not re-check. Anything unlabelled is direction or recommendation, not fact.

## 1. Mission and business model

Envision Connect is the group's flagship trade-only storefront at envision-connect.com: a B2B wholesale store that sells IT, office and fast-moving branded goods to UK businesses (and, later, EU trade buyers) at prices built from live supplier cost, with delivery included. The commercial thesis is simple and measurable: Amazon is the price anchor every buyer already knows, so Envision prices the Bestseller list at or below the Amazon UK price including VAT, with DHL delivery built in. Current pricing runs in optimise mode: it chooses each product's discount below Amazon and its minimum order quantity (MOQ) to maximise MOQ sales, and its only hard rules are the Amazon incl. VAT ceiling and a never-lose floor of 5% net after handling and all costs (founder 2026-11-22; verified, `C:\Users\PC\Projects\amazon-dropship-scoring\scripts\t2x_envision\set_prices.py` lines 91-96 and 449-454, read 2026-12-13). The older "10% below Amazon" and "GBP 250 net margin per MOQ" rules (still in the set-prices skill description and inventory row 15) are legacy, kept only as a test mode; they are benchmarks, not current rules, and reinstating them needs founder approval.

Revenue model: product margin on trade orders (bank transfer first, card later), not commission. The trading entity shown on the store is Envision Connect B.V. (NL company that also holds UK VAT and a GB EORI and acts as importer of record for UK deliveries; reported, memory `dhl-uk-customs-envision-ior.md`, founder confirmation dated 2026-10-09). Whether UK trade sales should move to a UK entity is an open structuring question (see P2 Global Supply UK brief and section 11).

The store is the commercial proof point of the Digital Mindset compound AI iPaaS: every price, stock level, product page and assistant answer on it should come out of the shared pipelines (FMS supplier feeds, UPI registry, Keepa/Media360 evidence, pricing engine, theme2exsel pages). If a capability works here, it is reused on the sister stores.

## 2. Customers, markets and value proposition

Target customers (direction, from the approved growth strategy, reported, memory `envision-growth-strategy-handout-20261124.md`, founder-approved 2026-11-24 as plan of record):
- UK SMEs, IT resellers, MSPs, offices, schools and small public bodies that buy IT peripherals, storage, networking and consumables in multiples.
- Resellers who want branded stock in MOQ lots without opening distributor accounts.
- EU trade buyers (NL first): Envision Connect's market is **UK and EU** (founder ruling via the Master Controller, 2026-12-12), priced in GBP for the UK and EUR for the EU. EU sales start once EU routes are switched on; the pricing code keeps EU routes off today (reported, refreshed pricing handover dated 2026-12-12 notes `EU_ROUTES_LIVE = False` in `moq_daily.py`).

Value proposition, in buyer terms:
1. A price that is visibly below the Amazon Business reference, VAT invoice included, delivery included (no drip charges, which matters under the DMCC Act, section 10).
2. Real stock, refreshed hourly from supplier feeds, so a quote is a promise rather than a guess.
3. A trade account with quotes, MOQ pricing and an AI sales assistant that answers spec questions, reads a product photo or barcode, checks order status and adds items to a quote.

Who we compete with on the buyer's screen: Amazon Business (quantity tiers, VAT-exclusive prices, bulk VAT invoices), UK IT resellers with business arms (Ebuyer Business, CCL, Insight), and trade-only distributors that require reseller status (Northamber, Target Components). See section 5.

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module names and numbers follow the capability inventory (`C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, verified 2026-12-12).

**Consumes (today):**
- #4 Amazon-B2B scoring pipeline: supplier feeds, landed cost under the VAT canon, per-market scoring that decides which products are worth listing.
- #5 FMS (27 supplier feeds) and #6 Fetch_Suppliers_Feeds: cost and stock for hourly price/stock pushes.
- #7 Media360 / #8 Media360-daily / #9 Keepa: Amazon reference price (the anchor), product content, images.
- #15 Set-prices: the plan/apply/check pricing run with a verified backup gate.
- #16 uk-revenue-calc: Amazon fee and profit maths for comparisons.
- #17 theme2exsel storefront and page-design skill: the live theme and certified product pages with DMCC gates.
- #18 Envision AI sales assistant: live for all visitors since 2026-11-17 (reported, inventory section 3).
- #19 db-map, #20 Donut browser profiles (UK profile is the only reliable way to test the site, because Hostinger geo-blocks this PC; reported, memory `trade-sites-geo-block-test-via-uk.md`, 2026-12-09).
- #11 Product Funnel tiers (T0 to T3) for which products get deep evidence.
- UPI registry (`upi.*` schema in the DM CRM Supabase project): the store is `upi.ent_store` key for `envision-connect.com` (reported, UDMC v4 strategy, 2026-12-12).

**Should provide (to the group):**
- The reference implementation of a priced, stock-true trade store on the UPI key, which the sister stores (envisionconnect.shop, exsel.shop, viralbargains.co.uk, exsel.trade) copy.
- The assistant bridge pattern (signed assertions, session cookie, consent, fail-closed) as the customer-facing agent for every store.
- Realised sales and enquiry outcomes back into the Product Funnel and the Dynamic Pricing Agent learning stages (the feedback loop the funnel's later slices need).

**Module status, 2026-12-12 (supersedes the 2026-12-04 inventory where they differ; reported, `S:\q\golive\board.md` matrix and critical path, and `S:\q\multisite\status.md`, both 2026-12-12, no live check by their author):**
- PDP theme LIVE (135 v2 pages; page builder PR 43 open). AI chat LIVE ("Negotiate Now" deploy waits for UPI stamps). SEO LIVE; its UPI part ready to deploy (PR 963 merged, not deployed). Checkout/DHL LIVE via Apps Script (PR 971 adds UPI to the DHL tracker). Tracking LIVE (GA4, Ads, Meta, OpenAI pixels), conversion firing untested.
- Pricing LIVE, but **tier prices show 0 since about 2026-12-09** on the EAN/SKU path: a live revenue defect, first item on the critical path.
- UPI identity IN-PR (958, 973, 974, 971); feeds IN-PR (969, 970, 960), with no named feed owner. UDMC BUILDING (244 tests, PR awaiting commit approval). Media360 next-20 PDP batch BLOCKED by a controller hold.
- Critical path to fully live: fix tier pricing; rebase, Gate B and merge 958 then 973/974/969/970/971/960; read policy on `upi.product_upi` and UPI stamp run; migrations 0126-0138 gate and pricing apply; deploy SEO 963 and chat; UDMC PR and deploy; confirm Media360, PDP, tracking and feeds, then a visual check in Donut. No ETA yet.
- Group backend: every group store backend is built on envision-connect.com's backend (founder ruling, 2026-12-12), so modules built here must be store-parameterised. Status.md shows the pricing engine is single-store today (one key pair, no store column) and the merchant feed, order and enquiry intake are hard-coded to one store; envisionconnect.shop (UK+EU clone, quote-only) is the first sister store waiting on those changes.

**Gaps that block it:**
- #13 ITScope integration is built but unaccepted (Scraper-app PR 30 open, migrations not applied); ITScope offers are not in cost inputs (reported, inventory 2.9 and 2.12).
- #14 Spine scheduler built but disabled; pricing and stock runs still depend on scheduled tasks and Google Sheets (reported, UDMC v4 section on Sheets-to-code waves S1 to S5: hourly and daily jobs write live prices and MOQ from and to a sheet today).
- Human handoff for the assistant (Chatwoot, CRM intake, working email service) is not built (reported, inventory section 3).
- #25 Ads engines exist only as pilots, and all marketing is on HOLD (section 9).
- 2,336 of envision-connect.com's 15,320 listings have no UPI and are not published (reported, UDMC v4: 12,984 of 15,320 listings carry a registry UPI).

## 4. Current state (verified facts, dated, with source paths)

- **Theme:** live theme directory `theme2exsel`, version 1.2.5-dev, equal to Amazon-B2B main at commit 87020358 for all files; the 2.0.0 rewrite is held and not live (reported, memory `envision-live-theme-state-20261202.md`, proven by per-file SHA-256 on 2026-12-02).
- **Theme source in repo:** `C:\Users\PC\Projects\amazon-dropship-scoring\roadmap\phase2\amazon_own\theme2exsel` exists (verified 2026-12-12 by directory listing).
- **Pricing code:** `C:\Users\PC\Projects\amazon-dropship-scoring\scripts\t2x_envision\` holds `set_prices.py`, `set_prices_hourly.py`, `moq_daily.py`, `moq_sync.py`, `moq_feed.py`, `pricing_engine.py`, `pricing_provenance.py`, `private_factors.py`, `live_ops.py`, `deploy_guard.py` (verified 2026-12-12 by directory listing).
- **Pricing programme:** pricing now sits inside the human-approved Dynamic Pricing Agent; PRs 900, 901, 905, 912 merged and PR 930 moved supplier cost factors out of git into a private config that fails closed when missing (reported, `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\Envision_Pricing_Session_Handover_20261124__UPDATED-20261212.md`, refreshed 2026-12-12).
- **UPI coverage:** 12,984 of 15,320 envision-connect.com listings carry a registry UPI (reported, `Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12.md`, line 51).
- **UPI in pricing code:** `scripts/t2x_envision/upi_keys.py` resolves listings to the registry but is dark until the `ENVISION_UPI_IDENTITY` flag is set; whether it is set on the runner is unknown (reported, refreshed pricing handover, 2026-12-12).
- **Assistant:** live for every visitor since 2026-11-17 (search answer card, photo text reading, add-to-quote, order status); dictation built but off; DPIA draft unsigned; tests widget 195, bridge runtime 287, bridge 214, service 388 (reported, inventory section 3).
- **Checkout DHL quote:** comes from an Apps Script web app bound to a finance sheet; UDMC v4 flags this as a live-revenue path that should move to a coded DHL quote service in wave S2 (reported, UDMC v4 item C19).
- **Customs/VAT:** DHL quotes run DDP on the shipper account with postponed VAT accounting and country of manufacture defaulting to CN (reported, memory `dhl-uk-customs-envision-ior.md`, verified live by that session on 2026-10-09).
- **Strategy documents:** Growth Strategy v4 founder-approved 2026-11-24 as plan of record; Launch Roadmap v3 (2026-11-24) is now historical (reported, `triage-marketing.md` in the refreshed handovers folder, 2026-12-12).
- **Marketing:** all five marketing/ads sessions ON HOLD since 2026-12-09 (reported, banner in `PPC_Integrated_Marketing_Strategy_20261209__UPDATED-20261212.md`).
- **Site reachability:** envision-connect.com returns a 403 LiteSpeed page to this PC by design (country block); health checks must run through the Donut UK profile (reported, memory dated 2026-12-09).

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

**Market size.** Published estimates for UK B2B e-commerce diverge: IMARC puts 2024 at about USD 260 billion with a forecast above USD 1 trillion by 2033 (reported, https://www.imarcgroup.com/uk-b2b-e-commerce-market, read via search 2026-12-12); Straits Research gives a far higher base (reported, https://straitsresearch.com/report/b2b-ecommerce-market/united-kingdom/segmentation). Treat these as directional only: the market is large enough that Envision's constraint is supply, price discipline and trust, not demand.

**Amazon Business is the anchor and the main rival.** Amazon Business UK offers quantity discounts across up to five tiers, VAT-exclusive pricing and bulk VAT invoice download for free business accounts (reported, https://business.amazon.co.uk/en/find-solutions/reduce-costs/savings-discounts and https://business.amazon.co.uk/en/blog/what-is-amazon-business, search 2026-12-12). Implication: the Amazon ceiling must be measured against the Amazon Business price the buyer actually sees, not only the consumer price; set-prices compares against the Keepa buy box today, which can sit above Amazon Business tier prices.

**UK IT resellers with business arms.** Ebuyer runs Ebuyer Business with dedicated account management (reported, https://www.ebuyer.com/business/dedicated-management); CCL sells to corporate and education customers (reported, https://cclonline.com/business); Insight appears on a Crown Commercial Service hardware framework (reported, https://www.crowncommercial.gov.uk/agreements/RM6068:2/lot-suppliers). These players win on account management and frameworks; Envision should win on price transparency and speed of quote, not on breadth.

**Trade-only distributors.** Northamber describes itself as a trade-only IT distributor serving 5,000+ resellers (reported, https://www.stockinthechannel.co.uk/Distributor/Northamber/6). These require reseller status and credit checks; Envision's opening is the buyer who is too small for distribution but buys in multiples.

**Wholesale marketplaces.** Faire charges about 15% commission on marketplace orders; Ankorstore and Qogita (health and beauty) target European retailers (reported, vendor-authored comparisons, https://www.lilachbullock.com/faire-alternatives/ and https://techcrunch.com/2023/12/14/qogita-raises-86m-series-b-to-compete-with-ankorstore-in-europe). Relevance: Qogita is also a supply source in our pipeline (`qogita_sync.py` exists, verified 2026-12-12), so Envision competes with, and buys from, the same marketplaces.

**Demand signal we own.** The Keepa sales-rank demand proxy and the Product Funnel tiers are the internal demand evidence (reported, inventory 2.7). No realised-sales learning loop exists yet; building it is a Later item (section 6).

## 6. Product scope (MVP / Next / Later modules)

**MVP (now, while marketing is on hold):**
- Fix the tier-price-0 defect on the EAN/SKU path and verify on the store (critical path item 1).
- UPI-true catalogue: every published listing carries a UPI resolved through `upi.resolve_product`; the 2,336 unresolved listings stay unpublished, never guessed.
- Hourly price and stock from FMS cost through set-prices, behind the backup gate; DMCC-clean total price with delivery included.
- Trade enquiry and quote path that is proven end to end (the 2026-11-24 note says `/trade-enquiry/` was reachable but the submission path was unproven; reported).
- Assistant live in text, with consent, name redaction and the `/forget` path.

**Next (after the UPI migration):**
- Move MOQ, Set Prices and the DHL quote off Google Sheets into code (UDMC waves S1, S2). Everything below in this list that publishes prices, MOQ or shipping waits until S1 and S2 are accepted.
- Dynamic Pricing Agent stage 1 in shadow, then human-approved changes; ITScope offers into cost inputs.
- Assistant human handoff (Chatwoot, CRM intake source "envision-assistant", working email service).
- Card payments only after the payment bridge passes its gates (the pod-engine and Exsel Payment Bridge are not deployed; reported, memory `exsel-payment-platform-state.md`, 2026-10-15).

**Later:**
- EU routes (NL first) with localisation; voice and live voice; the Cloudflare edge only if the connector cutover proves a speed gain (UDMC U9).
- Realised-sales learning into the Product Funnel and pricing.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

- **Product key (UPI rules):** the UPI is the second unique key; `row_key` stays the primary key (verified, `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md` and `C:\Users\PC\Projects\amazon-dropship-scoring\docs\upi-v5\UPI-CONSUMER-CONTRACT.md` section 2, both read 2026-12-12). Formula, strict priority: (1) GTIN only if it passes the GS1 check digit, left-padded with zeros to 14 digits, `GTIN-<14>`; (2) else a valid ASIN with its known country, `ASIN-<CC>-<ASIN>`; (3) else `MPN-` + the first 2 characters of the brand + `-` + MPN, upper case, punctuation kept; (4) none of these: no UPI, the product is ignored. **Migration boundary:** 274,075 existing registry MPN displays use the older `MPN-<brand_key>-<lower-case letters/digits>` form and re-issuing them awaits a founder decision (verified, same formula file). Until the registry owner publishes that migration or an interim policy, keep exactly the identity the registry returns; this session never constructs, reformats or re-issues a UPI. **Resolver calls by identifier kind** (contract section 2): `upi.resolve_product('gtin', code)` with no scope; `('asin', asin, market)` with the market required; `('mpn', mpn, brand)` with the brand as written; `('universal_id', id)` for the store stamp in `exsel_universal_id` post meta; listings via `upi.resolve_listing(asin, market, gtins[])`. Persist a result only when RESOLVED; AMBIGUOUS, CONFLICT and UNKNOWN are never tie-broken. **Read step (mandatory):** the resolver returns a `product_key`; read the canonical UPI from `upi.product_upi.upi` by that `product_key` (or from `app.product_upi_final_20261211`), then persist and join on that `upi` internally. `universal_id` is never stored, joined on or shown as the UPI; `product_key` stays the registry's internal id. This follows the newer directives (UPI handover 2026-12-11 baseline and UDMC v4 standing rule 1, 2026-12-12), which take precedence over the 30 Nov consumer contract where that contract names `product_key` as the identity (reported, both read 2026-12-12). ASIN, EAN, SKU and Woo ids are attributes. **Where UPIs may appear:** internal tables and order lines only. Raw `upi` and `product_key` never go into public, browser or edge payloads (UDMC v4 R2 leak guard); the only sheet allowed a `upi` column is the generated, signed, uniqueness-checked Envision MOQ view, which no job reads as input (reported, UDMC v4 lines 323 and 434-441, 2026-12-12).
- **Listing state:** Woo listing state (price, MOQ, stock, hold) stays keyed by the listing and carries the UPI (UPI consumer contract 3.2, reported via refreshed UPI handover 2026-12-12). Ad, feed and pixel item ids remain listing ids, never the UPI.
- **Stores:** Supabase "DM CRM" (CRM, quotes, `app.envision_product_pricing`, UPI registry) and "My Scraper" (Keepa, FMS offers); WooCommerce on Hostinger; Google Sheets still load-bearing for MOQ and DHL quote until waves S1 and S2.
- **Connector:** the Unified Dynamic Merchandising Connector (UDMC v4) is the target path for price, stock, MOQ and shipping publication: connector first, Worker edge only if justified; cutover R4 is envision-connect.com, with rollback proven and the first reconciled sale carrying a private UPI on the order line (reported, UDMC v4 lines 325 to 332).
- **Assistant:** WordPress mu-plugin bridge issues the session and CSRF, forwards turns to the `envision-assistant` service (Railway, EU region) with a short-lived signed assertion; the browser never holds a service credential (reported, inventory section 3).
- **Deploys:** `live_ops.py backup` then `deploy`/`deploy-mu` under the deploy lock file, with hash checks and cache purge (reported, memory `envision-live-theme-state-20261202.md`).

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos and paths (verified to exist 2026-12-12):**
- `C:\Users\PC\Projects\amazon-dropship-scoring` (GitHub Amazon-B2B): `scripts/t2x_envision/` (pricing, MOQ, deploy), `roadmap/phase2/amazon_own/theme2exsel/` (theme), `roadmap/phase2/amazon_own/envision-connect/mu-plugins/` (assistant widget and site plugins), `docs/upi-v5/` (UPI consumer contract), `apps/crm_web/` (CRM).
- Assistant service code lives in the yousell-admin repo under `services/envision-assistant/` (reported, inventory section 3).
- Skills: `set-prices`, `theme2exsel-page-design`, `media360`, `fms`, `uk-revenue-calc`, `db-map`.

**Standing rules for the coding session (non-negotiable):**
1. **UPI is the key, internally.** Every internal product table, job and order line carries `upi`, obtained only from the registry resolver as set out in section 7 (kind-specific calls, RESOLVED only, legacy MPN displays preserved pending the founder's migration decision). Never hand-build, reformat, guess or tie-break a UPI; never write the `upi.*` registry directly; never join on title, SKU, ASIN or EAN. Never put raw `upi` or `product_key` in public, browser or edge payloads, and never add a `upi` column to any sheet other than the generated MOQ view.
2. **Gate B.** Any change touching security, payments, pricing, customer-facing text or a deploy needs an Opus high-effort review plus a Codex read-only QA before merge. If either is unavailable, checkpoint unmerged; never downgrade.
3. **No secrets in code, logs, briefs or the second brain.** Refer to credentials by name only (for example the `WP_SSH_*_TRADE` variables held in the repo's local env file, or the Supabase management credential reached only through the founder's launcher script).
4. **Never merge, push or deploy without founder approval** (or a valid founder-delegated approval message from the Master Controller for that named action). Deploy only through `live_ops.py` with a verified backup stamp and the deploy lock.
5. **Reporting chain.** No chat narration. Send one compact packet (status, proof, paths, decision needed) to the parent session; parents relay to the Master Controller, which alone writes to the founder.
6. **One business per customer surface.** Customer-facing copy, emails, footers, legal pages and assistant answers must never name, hint at, link to or compare with any other founder-owned business. Past-dealing language only when this store's own records prove it.
7. **Marketing hold.** No ads, feeds, pixels, campaigns or outreach changes until the founder lifts the hold after the UPI migration.
8. Test the live site only through the Donut UK profile; never close founder tabs.

## 9. Roadmap, phase gates and KPIs

**Phase 0 (now to UPI migration complete):** marketing, ads and campaigns ON HOLD. Work: UPI coverage on every published listing; `ENVISION_UPI_IDENTITY` confirmed on the runner; DMCC and price-total checks green. Gate G0: 100% of published listings carry a resolved UPI; zero listings published from an AMBIGUOUS or UNKNOWN resolution.

**Phase 1 (Sheets to code, UDMC S1 and S2):** MOQ, Set Prices and DHL quote move to code; Gate G1: one week of hourly runs with zero drift between origin and live price/stock.

**Phase 2 (connector cutover R4):** starts only after UDMC R0 to R3 are accepted and S1/S2 are done: R0 founder decisions U1 to U16, U9b and C11 recorded with probes P5a to P5e, and no build before R0, U2 and U4; R1 migrations with Gate B, RLS, grant and SECURITY DEFINER tests; R2 shadow with two identical root hashes, zero drift and the leak guard finding zero `product_key`, raw `upi`, cost or margin in any shard or manifest; R3 staging with the DMCC suite, cache-bypass and forged-beacon tests green (reported, UDMC v4 lines 321-326, 2026-12-12). Gate G2 (cutover itself): stock-out removes a product from every slot in under 60 seconds; first reconciled sale with a private UPI on the order line; rollback rehearsed (UDMC v4).

**Phase 3 (growth, only after the founder lifts the hold):** reopen the approved growth plan; paid media within the parked PPC caps (only own-name exact search; ceiling EUR 75 until matured margin raises it; reported, PPC strategy banner 2026-12-09).

**KPIs (owner: this session; source: DM CRM and Woo order data; reviewed weekly unless stated):**
- UPI coverage = published listings with a RESOLVED UPI / published listings; target 100%, checked daily.
- Run health = hourly price/stock runs completing with zero drift / runs scheduled, rolling 7 days; target at least 99%.
- Price position = median (our delivered price incl. VAT / Amazon reference incl. VAT) over published Bestseller UPIs, weekly; hard limit at most 1.00 (the ceiling) for 100% of UPIs; any tighter target (for example the legacy 0.90) is a proposal needing founder approval.
- Quote-to-order = quotes converted to paid orders within 30 days / quotes issued in the month; baseline set in the first full month after the hold lifts.
- Net margin per order = matured order revenue ex VAT minus supplier cost, DHL delivery, duty, payment and handling costs, measured after the payment matures (30 days bank transfer); hard floor: every order at or above the never-lose floor (5% net after handling and all costs); a per-order target such as the legacy GBP 250 is a proposal needing founder approval.
- Assistant: answered without error / conversations, handoffs / conversations, AI cost per conversation, weekly; baselines set in the first month after handoff exists, spend capped by the daily ceiling in section 11.

## 10. Risks, compliance and avoid-list

- **DMCC Act 2024:** unfair commercial practices rules in force since 2025-04-06; drip pricing of mandatory charges and fake reviews are banned outright (reported, https://www.gov.uk/government/publications/unfair-commercial-practices-cma207/unfair-commercial-practices and https://cms.law/en/gbr/legal-updates/the-dmcc-act-consumer-elements-come-into-force-from-6-april-2025). Delivery-included pricing helps; the theme's DMCC scrubber must stay on. Note the Act protects consumers; sole traders buying on a trade store may still count as consumers for some purposes, so keep consumer-grade price clarity.
- **PECR/GDPR outreach:** corporate subscribers may receive B2B email marketing with clear identity and opt-out; sole traders and some partnerships need consent or soft opt-in (reported, https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/business-to-business-marketing/). Outreach also falls under the group's primary email rule: no send without a proven relationship check.
- **EU VAT (EU leg of the UK+EU market):** Envision Connect B.V. is NL-established; for EU distance sales to consumers above the EUR 10,000 EU-wide threshold, destination VAT applies and Union OSS is the optional reporting route; trade sales to VAT-registered EU buyers follow B2B rules (reported, https://vat-one-stop-shop.ec.europa.eu/one-stop-shop_en and https://www.kvk.nl/en/international/vat-rules-for-e-commerce-in-the-eu/). Confirm EU treatment with an adviser before EU routes go live.
- **VAT and customs:** postponed VAT accounting needs UK VAT registration and is recorded against the EORI on the declaration (reported, https://gov.uk/guidance/check-when-you-can-account-for-import-vat-on-your-vat-return). The UK to NL route tax treatment was flagged unreconciled in the 2026-11-24 QA (reported).
- **Product safety (current duties, launch gate):** as the importer and distributor of IT and electrical goods, the operating entity has duties today under existing UK product-safety and marking rules (UKCA/CE regime; reported, https://www.gov.uk/government/publications/product-safety-and-metrology-regulatory-changes-ukca-and-ce-regimes/product-safety-and-metrology-regulatory-changes-ukca-and-ce-regimes). Gate before a category is published: per category (mains-powered, battery, radio equipment), on file per UPI: conformity marking evidence, the manufacturer or importer name and address for traceability, English safety instructions where required, and a written recall/withdrawal procedure. Owner: a named compliance owner chosen by the founder (open). The exact regulations per category are to be confirmed by that owner; this brief does not assert them. EU launch gate: adds GPSR duties, including an EU responsible person (reported, https://www.gov.uk/government/publications/general-product-safety-regulations-northern-ireland/eu-regulation-2023988-on-general-product-safety-detailed-guidance).
- **Future rules:** the Product Regulation and Metrology Act 2025 is enabling law; new marketplace and online-sales duties will come by secondary legislation (reported, https://www.legislation.gov.uk/ukpga/2025/20).
- **Operational risks:** split-brain between sheets and store; Hostinger plugin auto-updates can blank a site (reported, 2026-12-09); assistant provider keys found invalid on 2026-11-14 (reported).
- **Avoid-list:** do not claim card checkout is live; do not publish unresolved listings; do not run paid media during the hold; do not name supplier identities or cost factors on any customer surface; do not swap the theme to 2.0.0 by folder copy (it drops live SEO and checkout fields).

## 11. Open founder decisions

1. **Entity and VAT chain for UK sales:** keep Envision Connect B.V. as UK importer and seller, or route through a UK entity (see P2). Recommendation: keep the B.V. until an accountant signs off the chain in writing.
2. **Amazon anchor definition:** compare against the consumer buy box (today) or the Amazon Business tier price. Recommendation: store both and price against the lower.
3. **Assistant go-live items:** microphone permission, DPIA signature, daily AI spend ceiling, discount authority (default none). Recommendation: sign the DPIA and set a GBP 15 per day ceiling before any marketing restarts.
4. Order of operations for UDMC cutover versus Dynamic Pricing Agent stage 1. Recommendation: connector cutover first.
5. **Compliance owner:** name the person who approves product-safety evidence per category (section 10). Recommendation: name one before any new category is published; no category goes live without that owner's written approval of its evidence.

## 12. Sources

Local (read 2026-12-12): `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`; `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`; `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\` (UPI-HANDOVER-2026-12-11, Unified-Dynamic-Merchandising-Connector-Strategy-v4-2026-12-12, Envision_Pricing_Session_Handover_20261124, PPC_Integrated_Marketing_Strategy_20261209, triage-marketing); memory notes under `C:\Users\PC\.claude\projects\C--Users-PC-Projects-amazon-dropship-scoring\memory\` and `C:\Users\PC\.claude\projects\C--Users-PC-skill-webhook\memory\`; `C:\Users\PC\second-brain\wiki\projects\theme2exsel.md`.

Web (searched 2026-12-12):
- https://www.imarcgroup.com/uk-b2b-e-commerce-market
- https://straitsresearch.com/report/b2b-ecommerce-market/united-kingdom/segmentation
- https://business.amazon.co.uk/en/find-solutions/reduce-costs/savings-discounts
- https://business.amazon.co.uk/en/blog/what-is-amazon-business
- https://www.ebuyer.com/business/dedicated-management
- https://cclonline.com/business
- https://www.crowncommercial.gov.uk/agreements/RM6068:2/lot-suppliers
- https://www.stockinthechannel.co.uk/Distributor/Northamber/6
- https://www.lilachbullock.com/faire-alternatives/
- https://techcrunch.com/2023/12/14/qogita-raises-86m-series-b-to-compete-with-ankorstore-in-europe
- https://www.gov.uk/government/publications/unfair-commercial-practices-cma207/unfair-commercial-practices
- https://cms.law/en/gbr/legal-updates/the-dmcc-act-consumer-elements-come-into-force-from-6-april-2025
- https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/business-to-business-marketing/
- https://gov.uk/guidance/check-when-you-can-account-for-import-vat-on-your-vat-return
- https://www.legislation.gov.uk/ukpga/2025/20
- https://www.gov.uk/government/publications/product-safety-and-metrology-regulatory-changes-ukca-and-ce-regimes/product-safety-and-metrology-regulatory-changes-ukca-and-ce-regimes
- https://www.gov.uk/government/publications/general-product-safety-regulations-northern-ireland/eu-regulation-2023988-on-general-product-safety-detailed-guidance
