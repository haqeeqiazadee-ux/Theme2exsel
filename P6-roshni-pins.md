# P6 Roshni Pins — Standing Project Brief (v1, 2026-12-12)

> Status: standing brief v1, Codex intelligence-chain external QA PASS 2026-12-13 (receipt C:\q\icqa\20261213T091153064294Z\external_qa_receipt.json; per-brief verdict qa\P6-roshni-pins.codex.json). Owner: the project session. Changes need a fresh Codex QA.

Labels: **verified** = seen by the brief author in a local file or live page on the stated date; **reported** = stated by a document or third party, not re-checked; **assumption** = author's inference, repeated in section 11.

**Founder rulings 2026-12-13 (relayed by MC; pending fresh Codex QA of this brief):** (1) "Trend feed first, then AI pins": finish the trend feed; AI pin creation and sharing is the next phase. (2) Colours, fonts and UI/UX come only from theme2exsel. (3) Calibration stays provisional until backtest data exists; every score is labelled provisional. (4) Keepa workflows run on UPI product_key only.

## 1. Mission and business model

**Mission:** Roshni turns noisy social attention into decisions a seller can bank: which trend is real, which product can actually be supplied and sold at a profit, which creator or affiliate programme is worth the effort, and when the window is closing. "Roshni" (light) is the brand; "Pins" is the original Pinterest-style discovery surface, now called **Pinova**, which moved into the Roshni project on 2026-08-03 (reported, `C:\Users\PC\second-brain\wiki\lessons\0156-comprehensive-skills-need-thin-versioned-runtime-boundaries.md`).

The second-brain project page defines it as "the reusable social trend analyzer and Pakistani microbusiness intelligence project" (verified, `C:\Users\PC\second-brain\wiki\projects\roshni-pins.md`, created 2026-07-31, read 2026-12-12). The group website describes the public product as "Trend and affiliate intelligence" for "creators, affiliate teams and sellers who must decide which trends and products deserve content effort", connecting "what people are paying attention to with what can actually be sold, promoted and attributed" (verified, `C:\Users\PC\Digital Mindset\website\src\part3.html`, file dated 2026-10-14, read 2026-12-12).

**Business model (three layers, the first two reported in lessons, the third an assumption):**

1. **Internal intelligence engine (now):** Roshni scores feed the group's own stores and funnel. Value = better product picks and less wasted content spend. This needs no external customer and is where the project should prove itself first.
2. **Pinova discovery and affiliate surface (next):** a Pinterest-style shell that publishes eligible product-offer pins, redirects with attribution and earns commission or own-store margin. Lesson 0154 fixes the unit: `product × merchant_offer × market × affiliate_program × audience × creative × time_window`, and the owned closed loop `offer → Passport → eligibility → pin → redirect → checkout/refund → attribution → net contribution → learning event` must reconcile before any external network or contributor is added (reported, `C:\Users\PC\second-brain\wiki\lessons\0154-affiliate-discovery-needs-a-verified-product-offer-program-tuple.md`, 2026-08).
3. **Subscription intelligence for microbusinesses (later, assumption):** a paid plan for social-first sellers, for Pakistan's social-commerce microbusinesses, priced in PKR. Market ruling (Master Controller, 2026-12-12): Roshni Pins is a **Pakistan** business; other markets are out of scope unless the founder changes the map. Price anchor: global trend tools sell at USD 39 to 299 per month (section 5), far above a Pakistani microbusiness budget, so PKR pricing must be set locally. Roshni's differentiator is supply-side truth: cost, stock and margin joined to the trend by UPI.

## 2. Customers, markets and value proposition

| Segment | Market | Job to be done | Proposition |
|---|---|---|---|
| Group stores and funnel (internal, data service only) | the group's own stores in their own markets | pick what to list and promote | trend score per UPI, with confidence and manipulation-risk shown separately |
| Social-first microbusinesses | Pakistan (Instagram, Facebook, WhatsApp, TikTok sellers) | know what to stock this month, at what price | a weekly "what's rising, what it costs, who supplies it" brief in plain language |
| Social sellers and affiliate creators | Pakistan | choose products and programmes before spending on content | trend-to-product radar, creator fit, commission and attribution terms side by side, in PKR (the group site's copy was written for a generic audience, verified 2026-12-12) |

**Pakistan demand (reported, 2026-12-12):** government estimates put more than 700,000 SMEs selling online, mostly via social media storefronts (https://tribune.com.pk/story/2628848/social-media-now-smes-storefront); DHL cites more than 80 million active social media users and a Statista projection of USD 4.74 billion e-commerce in 2025 (https://www.dhl.com/discover/en-pk/e-commerce-advice/e-commerce-trends/social-commerce-strategy-pakistan). Barriers reported are unreliable internet, payment friction and trust (https://www.brecorder.com/news/40356129). Implication: the product must work on mobile, in Urdu and English, with low bandwidth, and price in PKR at a microbusiness level.

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module names follow `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md` (2026-12-04, verified read 2026-12-12).

**Consumes:**

| Inventory module | Use in Roshni | Maturity per inventory |
|---|---|---|
| #12 Five provider adapters (Tikhub, Apify, DataForSEO, Rainforest, Keepa) | social and search observations through versioned, field-scoped adapters | in implementation, "no live completion claimed" |
| #7/#8 Media360 and Media360-daily | per-product demand evidence, creator videos (Drive-deduped; Drive data stays on the PC) | production |
| #9/#10 Keepa and capture pump | sales-rank velocity to corroborate social momentum with purchase behaviour | production |
| #23 Intelligence Chain (Chronos-2, AutoGluon, DoWhy) | forecasting and causal checks on whether a trend moves sales | prototype/pilot |
| #11 Product Funnel | supply-side eligibility: is the product profitable to sell | pilot |
| #5 FMS and `app.product_cost` | supplier cost and stock by UPI | production |
| #22 Local GPU lane (Qwen) | bulk tagging and classification of captions and comments, on-PC | production |
| #3 Corporate Library (second brain) | lessons and formula history | production |
| UPI registry and resolver | product identity for every trend-to-product link | live |

**Provides:**

- **Trend score service:** a versioned score per entity (hashtag, audio, product, category) and per UPI, with the dimensions from lesson "cross-platform trend scores need cohorts, confidence and explicit gaps": momentum, acceleration, scale, engagement quality, adoption breadth, independent cross-platform corroboration, commercial relevance, freshness, plus separate confidence and manipulation-risk fields (reported, `C:\Users\PC\second-brain\wiki\lessons\cross-platform-trend-scores-need-cohorts-confidence-and-explicit-gaps.md`, 2026-07-30).
- **Consumers:** Viral Bargains (P3) trending front; the funnel's commercial-relevance input; the group site's public Roshni product (P7); YouSell's TikTok Shop service work (separate business, data only, no shared customer-facing copy).

**Module status update (supersedes the 2026-12-04 inventory where they differ):** the 2026-12-12 multisite status lists Roshni Pins (PK) as **not assessed**: source at `E:\Roshni-pins`, owner session idle, founder to assign an owner and brief; the go-live board lists its modules as unknown (reported, `S:\q\multisite\status.md` section E and `S:\q\golive\board.md` correction table, both dated 2026-12-12). Founder ruling (2026-12-12): every group backend is built on envision-connect.com's backend, so any Roshni storefront, Pinova checkout or order handling reuses that backend's modules rather than a separate stack; Roshni's own code is limited to the trend score service and Pinova surface.

**Gaps that block it (verified 2026-12-12 unless marked):**

1. **Implementation exists; reconciliation and gates remain (verified 2026-12-13, `git log` in `E:\Roshni-pins`, HEAD `7fd5481`).** The dated 2026-12-12 observation of an empty skeleton is now **obsolete**. The repo now holds `apps/pinova` (social trend analyzer planning artifacts), `src/reusable_ports`, `src/roshni_score` (score runtime v1 with an affiliate crawler network guard), provisional calibration profiles labelled as awaiting founder approval, an R-2 offline UPI join with weekly scores, `migrations/R2_roshni_schema.sql` plus rollback, and tests (`roshni_vectors.json`, `test_roshni_score.py`, `test_r2_offline.py`, port tests). PRs #1-#4 were merged on 2026-12-13. Status by layer: **implemented and merged:** R-1 runtime, R-1b profiles, R-2 offline join. **QA acceptance:** not evidenced in the sources read (check the PR reviews and ledger before claiming). **Deployed:** none. **Unapplied:** the `roshni_r2` schema (commit `eefa619` says "not applied"). **Pending founder:** calibration profiles. The cited 2026-07-31 specs (`docs/specs/...`, `qa/FINAL_QA_REPORT.md`) were not checked against the current tree. Do not restore or overwrite source; reconcile it.
2. Five-adapter field scopes not accepted (inventory #12).
3. No lawful, permitted data route for Pinterest or TikTok at commercial scale (section 10).
4. No product decision on whether Pinova is a public surface, and its domain is unbought (lesson 0167, reported 2026-08-11).
5. No group-wide scheduler (inventory section 5).

## 4. Current state (verified facts, dated, with source paths)

| Date | Fact | Label | Source |
|---|---|---|---|
| 2026-12-13 | `E:\Roshni-pins` HEAD `7fd5481`: PRs #1-#4 merged (gitignore allow-list, R-1 score runtime, R-1b calibration profiles, R-2 offline UPI join; `roshni_r2` schema not applied). Supersedes the 2026-12-12 "empty skeleton" observation | verified (`git log`) | `E:\Roshni-pins` |
| 2026-07-30 | Trend-score design lesson: cohort normalisation, unavailable channels are "unavailable, not zero", providers behind versioned adapters | reported | `second-brain\wiki\lessons\cross-platform-trend-scores-need-cohorts-confidence-and-explicit-gaps.md` |
| 2026-07-30 | Hosting decision: skills repo = distribution only; yousell-admin = donor not host (dead workspace boundary, no scheduler, 497 internal-auth routes); ~10k LOC reuse set behind a 2-file seam | reported | `second-brain\wiki\lessons\distribution-vs-canonical-vs-runtime-the-three-concern-split-for-shared-capabilities.md` |
| 2026-07-30 | A policy mandating executable gates must ship the gate (Roshni policy QA) | reported | `second-brain\wiki\lessons\policy-gates-need-shipped-executable-receipts.md` |
| 2026-07-31 | Reuse: direct transplant 18.7%; evidence-adjusted Reuse Leverage Score 67.2%; provisional 75 to 82% post-refactor | reported | `second-brain\wiki\lessons\reuse-is-more-than-source-transplantation.md` |
| 2026-08-03 | Pinova moved from a Sites workspace into Roshni; "a skill owns workflow; a versioned runtime owns correctness" | reported | `C:\Users\PC\second-brain\wiki\lessons\0156-comprehensive-skills-need-thin-versioned-runtime-boundaries.md` |
| 2026-08-11 | Pinova workflows M56 to M63 primary-map to Pinova; domain purchase deferred; base URL configurable | reported | `second-brain\wiki\lessons\0167-domain-fit-needs-owner-vs-exposure-boundaries.md` |
| 2026-10-12 | Roshni is on the founder-approved public portfolio list; it "replaces duplicated historical trend-project naming" | reported (founder direction recorded by Codex) | `second-brain\wiki\lessons\20261012-digital-mindset-public-portfolio-boundaries.md` |
| 2026-10-14 | Roshni marketed on digital-mindset.co with "Ask about access" call to action | verified (source file) | `C:\Users\PC\Digital Mindset\website\src\part3.html` |
| 2026-12-05 | `E:\Roshni-pins` re-initialised with an allow-list `.gitignore`; no source files present on 2026-12-12 | verified | `E:\Roshni-pins` (git log, directory listing) |
| 2026-12-09 | Marketing hold for all businesses | verified (in document) | `Documents\Handovers\all-handovers-2026-12-12-refreshed\triage-marketing.md` |

**Bottom line:** Roshni is strong on design (formulas, policy, reuse analysis, a sharp product split) and now has running code in its own home: the R-1 score runtime (`src/roshni_score`), provisional calibration profiles and the R-2 offline UPI join are merged at HEAD `7fd5481` (PRs #1-#4, 2026-12-13). That work is not yet independently QA-confirmed, the `roshni_r2` schema is not applied and nothing is deployed. The next job is reconciling and accepting what exists, never rebuilding it.

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

**Trend-intelligence competitors (reported, 2026-12-12):**

| Tool | Focus | Price point | Source |
|---|---|---|---|
| Exploding Topics | web-wide rising topics and product categories | from USD 39/month (Entrepreneur, annual), free tier | https://explodingtopics.com/blog/exploding-topics-pro-vs-free |
| Pentos | TikTok trend and account analytics | USD 99 and USD 299/month tiers | https://www.capterra.com/p/10007697/Pentos/ |
| Glimpse | absolute search volumes on Google Trends | Pro reported USD 99/month, Expert USD 299/month | https://outlierkit.com/resources/glimpse-pricing/ |
| Social monitoring suites | listening and dashboards | from about USD 41/month to USD 30k+/year | https://improvado.io/blog/social-media-monitoring-trends |

**Positioning gap (author's judgement):** every tool above stops at "this is rising". None joins the trend to a supplier cost, stock level, delivery time and net margin for a specific product identity. Roshni's moat is the UPI join into the group's supply data, not the trend detection itself, which is commoditised and cheap.

**Affiliate economics (reported, 2026-12-12):** Amazon Associates UK publishes category-specific fixed rates, with 3% for other categories, and treats direct and indirect purchases separately (https://affiliate-program.amazon.co.uk/help/node/topic/GRXPHT8U84RAYDXZ, schedule as read 2026-12-12). This is a UK reference only; Pakistan affiliate programmes and their rates were not researched (gap). Pinova models commission per merchant offer, programme, category and market, dated, never as a blanket rate. Pinova's affiliate lane is thin-margin; lesson 0155 keeps a non-commission "traffic trust" lane so high-demand products without a programme are not excluded (reported, `C:\Users\PC\second-brain\wiki\lessons\0155-affiliate-supply-research-needs-monetisation-and-traffic-trust-lanes.md`).

**Macro (verified in brain, 2026-10-13):** TikTok Shop GMV USD 64.3B in 2025 (+94%), on track for USD 100B (`second-brain\wiki\sources\20261013-market-figures-for-digital-mindset-investor-profile.md`, citing Momentum Works).

**Pakistan:** see section 2 (700,000+ online SMEs, 80m+ social users, reported).

## 6. Product scope (MVP / Next / Later modules)

**MVP (internal only, no public launch):**

1. Reconcile the existing implementation at HEAD `7fd5481` against this brief and the 2026-07-31 specs: run the test suite, record which R-1/R-2 items are QA-accepted, and list the gaps. Restore nothing over existing work; the repo must build and test independently (lesson 0156 closure rule).
2. **Score runtime v1:** versioned schema, conformance vectors for the formulas, cohort normalisation, confidence and manipulation-risk fields; unavailable channels recorded as unavailable.
3. **Two permitted sources only:** Keepa (sales-rank velocity, already licensed) and one social source with written commercial permission (decision in section 11). DataForSEO search interest is deferred: it becomes a third source only after the founder approves its permission check and budget.
4. **UPI join:** trend entity -> product candidates -> `upi.resolve_product`; unresolved candidates stay as "unlinked trend", never forced to a UPI.
5. **Output:** a weekly scored list per market written to DM CRM (table owned by this project), consumed by P3 and the funnel.

6. **Trend feed acceptance:** the weekly scored list per market is the MVP exit; it gates the AI pin phase below.

**Next phase, AI pin creation and sharing (founder ruling 2026-12-13: after the trend feed):**

- **Dependencies:** the accepted trend feed (R-2) and a RESOLVED UPI for every product pinned; unresolved trends are never pinned.
- **Creation:** AI-generated pin images and copy per UPI, with colours, fonts and layout only from theme2exsel; each pin records UPI, score version and provisional label.
- **Rights checks:** only images and media the group owns or holds written rights to; no creator content, scraped media or platform assets without licence; AI imagery labelled where the platform requires it.
- **Sharing:** to Pinova first, then to platforms only through an official API whose terms allow it.
- **Controls:** Gate B (Opus high-effort review plus Codex read-only QA) on pin copy and sharing code; founder approval before anything is published; nothing public until the marketing hold lifts.

**Next (after AI pins):**

- Pinova closed loop on group-owned offers only (no external networks), with attribution and refund reconciliation.
- Backtest: did top-scored trends convert on the group's stores. Prerequisites: point-in-time historical observations (scores reproducible as of each past date) and matched P3 outcome events keyed on UPI.
- Urdu/English weekly brief prototype for Pakistani microbusinesses, generated from the score table.

**Later:**

- Paid subscription in Pakistan (PKR, local payment rails), affiliate networks, external contributors, all after the closed loop reconciles.
- Agentic access (MCP tool) for the group's sessions to query scores.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

**Three-concern split (adopted from the 2026-07-30 decision):** distribution (a thin skill that dispatches), canonical implementation (formulas, schemas, conformance tests in the Roshni repo), stateful runtime (ingestion, storage, serving). Never collapse them into a skill or into yousell-admin.

**Identity (founder formula, `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`, verified 2026-12-12):** `row_key` stays the primary key of every product table; the UPI is the second, unique key and the cross-system product identifier. Strict priority: (1) valid GS1 GTIN, left-padded to 14 digits -> `GTIN-` + GTIN-14; (2) else valid ASIN with known country -> `ASIN-<CC>-<ASIN>`; (3) else valid MPN -> `MPN-` + first 2 characters of the brand (as the founder formula states) + `-` + MPN, upper case; (4) else no UPI. The registry still holds 274,075 MPN displays in the older lower-case `MPN-<brand_key>-<mpn>` form, and re-issuing them awaits a founder decision: Roshni must neither silently accept a legacy MPN display as formula-compliant nor rewrite or re-derive one; it takes whatever the resolver returns. Trend entities (hashtags, audio IDs, creators) have their own IDs; the link to products is a separate, versioned `trend_entity -> upi` mapping with a confidence value and evidence pointer. GTIN, ASIN and MPN are attributes. Every resolution goes through `upi.resolve_product(kind, value, scope)`; AMBIGUOUS, CONFLICT and UNKNOWN are never tie-broken. Roshni never writes to `upi.*`.

**Data model (proposed):**

- `observation` (platform-native, immutable): platform, entity type, entity id, metric, value, collected_at, collection method, provider, adapter version.
- `cohort` definition: platform, entity type, geography, language, window, method.
- `score` (versioned): entity, cohort, dimensions, confidence, manipulation_risk, formula_version.
- `trend_product_link`: entity, `upi`, link_confidence, evidence pointer.

**Stores:** Supabase DM CRM (new project-owned schema, migration only via Lane 0 script plus a human gate); My Scraper read-only for Keepa; local sqlite for development; nothing on Google Sheets.

**Adapters:** every provider behind a versioned adapter with field scopes (`AB2B/docs/FIVE_PROVIDER_FIELD_SCOPES.md`). A bounded live read is only the beginning: policy, schema, freshness, cost, reconciliation, degradation and deletion proofs are required before production (lesson 2026-07-30).

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos and paths:**

- Project home: `E:\Roshni-pins` (allow-list `.gitignore`, founder rule 2026-12-05: deny-all, allow md/txt/py/js/ts/json/yml/toml/sh/ps1/html/css).
- Donor code: yousell-admin (`src/lib/ai/`, marketing signal strategy) via the 2-file seam; adapters in `C:\Users\PC\Projects\amazon-dropship-scoring` (`media360_full.py`, `keepa_system.py`).
- Evidence: `E:/yousell-admin_MIGRATED/data/prompt-validation/2026-07-31/` (reported).
- Lessons: `C:\Users\PC\second-brain\wiki\lessons\` (search "roshni", "pinova").

**Standing rules for the Roshni coding session:**

1. **UPI is the key** for anything product-related: `row_key` stays the primary key, the UPI is the second unique key, issued only by the founder formula (GTIN-14 > country-qualified ASIN > 2-letter-brand MPN > none). Resolve through `upi.resolve_product` only; never guess, mint or rewrite (including the 274,075 legacy MPN displays pending the founder's decision); no `upi.*` writes; unresolved stays unlinked.
2. **Gate B:** security, payments, pricing, customer-facing text (including any Urdu or English brief sent to a customer) and deploys need an Opus high-effort review plus a Codex read-only QA; if either is missing, checkpoint unmerged.
3. **No secrets in code,** fixtures, logs, cards, ledger or lessons; provider credentials come from Windows Credential Manager via approved launchers.
4. **Never merge or deploy without founder approval** (or a valid `FOUNDER-DELEGATED APPROVAL` for an additive, reversible action). No new provider account, API key or paid plan without the founder.
5. **Reporting chain:** one compact packet to the parent session at task done or input needed; parents relay to the Master Controller, which alone reports to the founder.
6. **One business per surface:** Roshni and Pinova customer-facing copy never names, hints at, links to or compares with any other founder-owned business. Internal data consumption across projects is fine; showing it to customers is not.
7. **Platform terms win:** no scraping of Pinterest, TikTok or Instagram outside written permission or an official API whose terms allow commercial use. Drive-derived or customer data only to local scripts or the local Qwen lane.
8. **Marketing hold:** no public launch, posts or outreach until the UPI migration finishes and the founder lifts the hold.
9. **Formulas are code:** every score formula has conformance vectors; a skill never re-implements a formula.

## 9. Roadmap, phase gates and KPIs

| Phase | Work | Exit gate |
|---|---|---|
| R-0 | Reconcile merged work (PRs #1-#4) with specs; inventory donor seams | test suite green at the reconciled commit; Codex read-only QA PASS on the reconciliation report |
| R-1 | Score runtime v1 with conformance vectors; Keepa plus one permitted social source | 100% conformance vectors pass; zero observations from unpermitted sources |
| R-2 | UPI join and weekly score table in DM CRM (offline join merged 2026-12-13; `roshni_r2` schema not applied; applying it needs Gate B and founder approval) | every link has confidence and evidence; zero forced UPIs |
| R-2b | AI pin creation and sharing (section 6): theme2exsel pins per UPI from the accepted trend feed; rights checks; Pinova first | trend feed (R-2) accepted; 100% of pins with resolved UPI and rights record; Gate B PASS; founder approval before any publishing; marketing hold lifted before anything public |
| R-3 | Backtest against P3 outcomes, using only scores computed from data available before each exposure (no leakage); cohort = UPI-linked products shown on the store's trending front; denominator = product-page sessions; attribution window = 14 days from first exposure; temporal holdout = last 4 weeks | at least 30 top-decile products and 1,000 sessions in the holdout; top-decile conversion at least 1.5x the cohort average (target, assumption) |
| R-4 | Pinova closed loop on owned offers | attribution, refunds and commission ledger reconcile to the penny |
| R-5 | External pilot with Pakistani microbusinesses after the marketing hold lifts, paid in PKR via an SBP-licensed rail, with NTN/STRN tax status settled | founder yes; 10 paying pilots |

**KPIs (targets, assumption):** score freshness under 24 hours (measured per published score as now minus the OLDEST latest-observation `collected_at` across all required inputs, so one stale input fails the score; 95th percentile per weekly run); share of scored trends with a resolved UPI link above 40%; backtest lift as above; provider cost per scored entity under a numeric ceiling the founder sets before R-1 acceptance (R-1 cannot pass without it); zero ToS incidents; AI pins: 100% of published pins with a resolved UPI, a rights record and founder approval.

## 10. Risks, compliance and avoid-list

- **Platform terms (highest):** Pinterest's developer guidelines bar automated scraping or data extraction except as expressly permitted, and a Pinterest API team member states the Terms prohibit scraping without prior authorisation (reported, https://community.pinterest.biz/t/inquiry-about-using-pinterest-images-and-obtaining-official-permission/39124 and https://policy.pinterest.com/en/node/31). TikTok's Research API is limited to non-commercial, public-interest research (reported, https://developers.tiktok.com/doc/about-research-api/). Third-party providers (Apify, Tikhub) do not transfer the platform's permission to us; legal review is needed per provider.
- **Pakistan data and online conduct:** Pakistan has no enacted general data-protection law yet (a bill is pending); the Prevention of Electronic Crimes Act 2016, amended in 2025, governs online offences (reported, https://www.dlapiperdataprotection.com/index.html?t=law&c=PK and https://practiceguides.chambers.com/practice-guides/data-protection-privacy-2026/pakistan, searched 2026-12-12). Treat creator handles and comments as personal data anyway: minimum collection, retention limits, deletion on request. Unsolicited marketing messages need the recipient's express permission (reported, https://www.ibanet.org/overview-of-the-regulatory-landscapes-and-ecommerce-industry-in-Pakistan).
- **Consumer protection:** split across federal and provincial laws, with few digital-specific rules; E-Commerce Policy 2.0 (2025-30) is a policy plan, not law, that points to enforceable return, refund and seller-liability rules (reported, https://dig.watch/resource/pakistans-e-commerce-policy-2-0-2025-30). Affiliate pins must be clearly marked as paid; incentivised reviews must disclose the incentive and negatives must be kept (lesson 0155).
- **Payments:** payment providers and e-commerce gateways need a State Bank of Pakistan licence under the Payment Systems and Electronic Fund Transfers Act 2007 (reported, IBA source above). Collect subscriptions only through an SBP-licensed gateway or wallet (wallet and Raast specifics not yet researched, gap); never hold customer funds.
- **Tax (Pakistan, reported, `S:\q\multisite\tax-research.md`, checked 2026-12-12, not advice):** sales tax standard rate 18%; anyone selling digitally ordered goods from within Pakistan must register under s.14(1A), and marketplaces and couriers may not serve a seller without NTN (plus STRN where required); 2% e-commerce withholding by payment intermediaries or couriers since 2025-07-01 (rules SRO 1429, https://download1.fbr.gov.pk/SROs/2025858833282SRO1429DATED04-08-2025.pdf). A subscription is a service, which falls under provincial sales tax on services, not covered by that research (gap).
- **Model risk:** manipulated trends (bot-driven) scored as real. Keep manipulation risk a visible, separate field; never fold it into the score.
- **Avoid-list:** treating missing channels as zero; counting two providers of one platform as independent corroboration; publishing creator content without rights; a fourth agent framework; hosting Roshni inside yousell-admin; charging customers before the closed loop reconciles.

## 11. Open founder decisions

1. **Canonical home and next gates:** confirm `E:\Roshni-pins` (now holding merged R-1/R-2 work) as the home; calibration profiles stay provisional until backtest data exists (ruled 2026-12-13), approval comes after that; approve applying the `roshni_r2` schema after Gate B.
2. **Pakistan go-to-market set-up:** which entity collects PKR revenue, its NTN/STRN status, and which SBP-licensed payment rail to use. Recommendation: internal use first, then a 10-business Pakistan pilot once a tax adviser confirms provincial sales tax on services.
3. **Permitted social data source and spend:** which provider with commercial rights, and its monthly budget.
4. **Pinova:** timing ruled 2026-12-13 (trend feed first, then AI pin creation and sharing); still open: public or internal only at that stage, and whether to buy its domain.
5. **Brand naming:** "Roshni" publicly (as on the group site) with Pinova as a feature, or two brands.

**Assumptions flagged:** the subscription layer; price points; KPI targets; that the audit evidence under `E:/yousell-admin_MIGRATED` still exists (not opened for this brief).

## 12. Sources

Local (read 2026-12-12):
- `C:\Users\PC\second-brain\wiki\projects\roshni-pins.md`
- `C:\Users\PC\second-brain\wiki\lessons\cross-platform-trend-scores-need-cohorts-confidence-and-explicit-gaps.md`
- `C:\Users\PC\second-brain\wiki\lessons\reuse-is-more-than-source-transplantation.md`
- `C:\Users\PC\second-brain\wiki\lessons\distribution-vs-canonical-vs-runtime-the-three-concern-split-for-shared-capabilities.md`
- `C:\Users\PC\second-brain\wiki\lessons\0154-affiliate-discovery-needs-a-verified-product-offer-program-tuple.md`, `C:\Users\PC\second-brain\wiki\lessons\0155-affiliate-supply-research-needs-monetisation-and-traffic-trust-lanes.md`, `C:\Users\PC\second-brain\wiki\lessons\0156-comprehensive-skills-need-thin-versioned-runtime-boundaries.md`, `C:\Users\PC\second-brain\wiki\lessons\0167-domain-fit-needs-owner-vs-exposure-boundaries.md`
- `C:\Users\PC\second-brain\wiki\lessons\policy-coverage-loop-targets-must-match-full-objective.md`, `policy-gates-need-shipped-executable-receipts.md`, `20261012-digital-mindset-public-portfolio-boundaries.md`
- `C:\Users\PC\second-brain\wiki\sources\20261013-market-figures-for-digital-mindset-investor-profile.md`
- `C:\Users\PC\Digital Mindset\website\src\part3.html`
- `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`
- `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`
- `E:\Roshni-pins` (directory and git log)

Web (accessed 2026-12-12):
- https://explodingtopics.com/blog/exploding-topics-pro-vs-free
- https://www.capterra.com/p/10007697/Pentos/
- https://outlierkit.com/resources/glimpse-pricing/
- https://improvado.io/blog/social-media-monitoring-trends
- https://affiliate-program.amazon.co.uk/help/node/topic/GRXPHT8U84RAYDXZ
- https://tribune.com.pk/story/2628848/social-media-now-smes-storefront
- https://www.dhl.com/discover/en-pk/e-commerce-advice/e-commerce-trends/social-commerce-strategy-pakistan
- https://www.brecorder.com/news/40356129
- https://community.pinterest.biz/t/inquiry-about-using-pinterest-images-and-obtaining-official-permission/39124
- https://policy.pinterest.com/en/node/31
- https://developers.tiktok.com/doc/about-research-api/
- https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/about-this-guidance/
- https://www.asa.org.uk/advice-online/affiliate-marketing.html
- https://cms.law/en/gbr/legal-updates/the-dmcc-act-consumer-elements-come-into-force-from-6-april-2025
