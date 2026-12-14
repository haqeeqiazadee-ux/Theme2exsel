# P4 YouSell.online — Standing Project Brief (v1, 2026-12-12)

> Status: standing brief v1, Codex intelligence-chain external QA PASS 2026-12-13 (receipt C:\q\icqa\20261213T091153064294Z\external_qa_receipt.json; per-brief verdict qa\P4-yousell-online.codex.json). Owner: the project session. Changes need a fresh Codex QA.

Labels used throughout: **verified** = seen in a local file or a live page/probe on the date given, with the path or URL; **reported** = taken from a secondary document, a third-party page or a session handover that this brief did not re-check. Dates are ISO (YYYY-MM-DD).

## 1. Mission and business model

YouSell.online is the group's **seller-services storefront**: a WordPress/WooCommerce site that sells fixed-price, one-off data reports and done-for-you services to people who sell, or want to sell, on Amazon, eBay and TikTok Shop. It is the retail "front counter" for the intelligence that the exsel.ai platform (Project 5) produces internally. A seller pays GBP 39 to GBP 269, uploads a product list or a link, and gets a report or a service back.

The business model has three classes (verified, `C:\Users\PC\Yousell.Online\yousell-handover\yousell-online-handover-2026-11-29.html`, refreshed 2026-11-29):

- **Class A, data report from market data.** Fully automated by the report worker. Examples: Profit passports 10-pack (GBP 49), Product research brief (GBP 79), Marketplace expansion check (GBP 79), Listing gap report (GBP 39), Fulfilment route plan (GBP 79), Supplier price-list analysis add-on (GBP 49).
- **Class B, data plus a human review.** 30-day wholesale sourcing and management (GBP 179), Account and margin audit (GBP 99).
- **Class C, done for you by a person.** Account set-up (GBP 89), Dropship set-up (GBP 149 / GBP 209), 30-day management blocks (GBP 99 to GBP 269), Listing and A+ content (GBP 249).

Every package is a single payment, VAT-inclusive at 20%, nothing renews (verified, same file). The economic logic: Class A has near-zero marginal cost (about 12 Keepa tokens per product, an Apify TikTok add-on capped at USD 0.01 per product, reported in the handover) and should carry gross margins above 90%; Class B and C monetise human time and must be capacity-capped ("this week's places").

**Strategic direction (reported, second-brain lesson `wiki/lessons/us-seller-education-funnel-guide-dont-operate-model-and-claims-firewall.md`):** a researched pivot toward a "guide, don't operate" model: an AI advisor, free calculators, low-cost software and disclosed referrals, with no account operation, no stock supply and zero earnings language. This is the defensible long-run model; the current Class C "done for you" packages sit closest to the regulatory line and should stay closed until the founder decides (section 11).

The mission in one sentence: **turn the group's product-identity and margin data into the cheapest trustworthy answer a small seller can buy, without ever operating their account or promising results.**

## 2. Customers, markets and value proposition

**Customers.**
1. Small UK marketplace sellers (1 to 10 people) checking whether a product or a supplier price list makes money on Amazon UK/EU, eBay or TikTok Shop UK. Primary, because the margin logic and UK fee calculators already exist (verified capability 16 `uk-revenue-calc` in `research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`, dated 2026-12-04).
2. New and aspiring sellers worldwide. Founder directive of 2026-10-28: YouSell serves sellers worldwide; seller location and target marketplace are distinct; GBP display does not imply multicurrency checkout (reported, lesson `20261028-services-delivery-capability-is-not-package-class.md`).
3. US seller-education audience (planned only): an AI-chat-led sign-up funnel researched on 2026-10-10 (verified file `C:\Users\PC\Yousell.Online\research\01-competitor-landscape.md`, 78 competitor entries).

**Value proposition.** "Know if it makes money before you buy stock": a fixed-price, minutes-turnaround report, matched to one product identity, with UK fees and VAT handled correctly. Competing tools sell a monthly subscription and leave the arithmetic to the seller (section 5). YouSell sells the answer once.

**Market.** Amazon UK third-party sellers and the fast-growing TikTok Shop UK are the beachhead. Marketing, ads and campaigns for this business are **on HOLD until the UPI migration finishes** (founder rule; reported in the brief request of 2026-12-12 and consistent with `social\Marketing_System_Strategy_v4_20261209.md`, which records YouSell with "PPC: none armed").

## 3. Place in the Digital Mindset iPaaS (modules consumed and provided)

Module names and numbers below come from the 25-capability inventory (verified, `internal_capability_inventory.md`, 2026-12-04).

**Current module status (supersedes the 2026-12-04 inventory where they differ; verified read 2026-12-12 of `S:\q\multisite\status.md` section D and `S:\q\golive\board.md`).** Market: **global** (Master Controller market map, 2026-12-12). The backend is built on envision-connect.com's backend, like every group site. On the go-live board, every yousell.online module is "?" (no owner evidence), and the site returns 403 to curl. Session local_b4790c40 covers code and UPI only; the Master Controller still has to assign the WordPress site. Data products keyed by UPI: NOT STARTED. Resale licences (status.md, checked 2026-12-12, summaries, not legal advice): **no upstream source clears resale.** Keepa terms were not retrieved (a third party says consent is needed); Rainforest/Traject bars resale; Open Icecat bars charging for its content; Full Icecat bars sublicensing; Amazon PA-API analysis needs written approval. The founder ruled on 2026-12-13 that permission letters are not to be sent; the effect on sales is set out in section 6. Hosting: Hostinger Cloud Professional, recorded expiry 2026-10-30, renewal not confirmed (founder to check in hPanel).

**Consumes.**

| Inventory module | How YouSell uses it | State |
|---|---|---|
| #9 Keepa fetch + keepa-load | Every Class A report fetches live Keepa data (about 12 tokens per product under the shared Keepa lock) | production; shared token governor |
| #16 uk-revenue-calc | Fee, VAT and margin arithmetic in passports and audits | production |
| #7 Media360 (per-product matrix) | Richer product facts for research briefs and listing gap reports | production, human-started |
| #12 Five provider adapters (Apify, Rainforest, DataForSEO, TikHub) | TikTok product pages via a pinned Apify build | in implementation; YouSell uses a pinned build only |
| #11 Product Funnel (tiers T0-T3) | Candidate source for "product research brief" categories | pilot |
| #5 FMS supplier feeds | Supplier categories (computing, networking, storage, monitors, printer supplies) behind the research brief | production |
| #3 Corporate Library (second brain) | Lessons and reuse gate | production |
| #2 Control room (ledger, QA gates) | Gate B and QA routing | production (policy) |
| UPI registry (`upi.resolve_product`, DM CRM) | Product identity for every report line | live; consumer contract in force |

**Provides.**
- Retail demand signal: which products and categories paying sellers ask about. This should flow back to the Product Funnel and Intelligence Chain (#23) as learning evidence once orders exist.
- A tested, Stripe-wired order-to-report pipeline (WooCommerce order, protected download, report worker, DKIM-verified email) that other storefronts can reuse.
- A public test bed for the "Profit Passport" output format that exsel.ai packages for clients.

**Gaps that block it.**
- **The 347 products without identifiers are not on this site.** `FOUNDER-REMINDERS.md` line 24 files them under "YouSell", but the 2026-12-12 go-live board puts them in the **exsel.ai app** ("IN-PR 356/357 (347 products no UPI)"), whose owner session local_b4790c40 also covers YouSell code. They are therefore tracked in the P5 brief, not here. YouSell's packages are services, not catalogue stock.
- **Resale licences:** no upstream source clears resale contractually (status above). The founder's 2026-12-13 operating decision lets the 2 live packages continue; every other release follows the gate in section 6.
- **Hosting renewal unconfirmed** (recorded expiry 2026-10-30).
- **Keepa licence for resale of derived reports** is unconfirmed; it is a condition on every Class A package, including the two on sale (verified, handover 2026-11-29).
- **No CRM workspace** for YouSell (reported, F8 in `Marketing_System_Strategy_v4_20261209.md`), so leads and customers are not in the DM CRM.
- **No cross-system scheduler:** the report worker is a Windows Scheduled Task on the founder PC (verified, handover), not a hosted service; capability gap 5 in the inventory.
- **Adapters (#12):** the inventory (2026-12-04) records "no live completion claimed", but `FOUNDER-REMINDERS.md` row 22 records the five-adapter PR 636 merged and the session wound down on 2026-12-03 (reported). Merged is not proven live: YouSell's TikTok path still uses its own pinned Apify build (verified, handover), and switching to the merged adapters needs a live check first.

## 4. Current state (verified facts, dated, with source paths)

| Fact | Label | Date | Source |
|---|---|---|---|
| 2 of 15 packages open for sale: Profit passports 10-pack (GBP 49, product 4353) and Product research brief (GBP 79, product 4352) | verified (file) | 2026-11-29 | `Yousell.Online\yousell-handover\yousell-online-handover-2026-11-29.html` |
| Six more report workflows built and passed paid test runs (task YS-WORKFLOWS-20261029-01) | verified (file) / reported (tests) | 2026-10-29 | same handover |
| Payments: Stripe live plus bank transfer; eight test payments refunded | verified (file) | 2026-10-29 | same handover |
| Report worker: Windows Scheduled Task "YouSell E5 data report worker", every 2 minutes, single-process lock | verified (file) | 2026-11-29 | same handover |
| Paid orders since launch: none logged; no requests or orders since 2026-11-14 | verified (file) | 2026-11-29 | same handover |
| Spam burst of 45-46 junk passport requests on 13-14 Nov, held; spam gate added 2026-11-14 | verified (file) | 2026-11-14 | same handover |
| Email: DKIM and DMARC pass for notify.yousell.online; report reached the inbox | reported | 2026-10-29 | lesson `20261029-donut-browser-access-and-yousell-pricing.md` |
| WooCommerce VAT precision fixed (two decimals; GBP 49 inclusive gives GBP 8.17 VAT) | reported | 2026-10-29 | lesson `20261029-woocommerce-tax-precision-and-store-api-qa.md` |
| Hosting moved to Hostinger; theme reinstalled with 49 focused tests passing | reported | 2026-11-01 | lesson `20261101-wordpress-host-migration-needs-worker-routing-and-target-guard.md` |
| Live site returns HTTP 403 to a non-browser client (bot protection), so live state was not re-read today | verified (probe) | 2026-12-12 | `curl https://yousell.online` from this PC |
| 347 products with no identifiers belong to the exsel.ai app (PRs 356/357), not this storefront | verified (in document) | 2026-12-12 | `S:\q\golive\board.md` matrix (supersedes the YouSell label in `FOUNDER-REMINDERS.md` line 24) |
| Hostinger Cloud Professional, recorded expiry 2026-10-30, renewal not confirmed | verified (in document) | 2026-12-12 | `S:\q\multisite\status.md` section D |

Code lives in the Amazon-B2B scoring repository, not in yousell-admin (verified, handover "Where the code is"): `integrations/yousell/mu-plugins/yousell-e5.php`, `integrations/yousell/e5_build.php`, `e5_orders.php`, `scripts/oneshot/yousell_e5_content.py`, `yousell_e5_render.py`, `yousell_e5_fulfil.py`, `yousell_e5_reports.py`, `integrations/yousell/WORKFLOW_BACKLOG.md`.

**Honest summary:** the machine works end to end in test, and it has earned zero revenue. The bottleneck is not engineering; it is four founder decisions (Keepa licence, UK TikTok input, a named owner for Class B, legal review) plus the marketing hold.

## 5. Market R&D (competitors, pricing, demand; every claim cited and labelled verified or reported)

**Subscription tool incumbents.**
- Helium 10: free plan plus paid tiers; its own blog lists Starter from USD 49/month, Platinum from USD 129/month and Diamond at USD 359/month, date-stamped April 2026 when searched on 2026-12-12 (the page is mutable; QA saw a July date, so treat this as a dated snapshot); third-party sites report the Starter plan was removed in April 2026 (reported, https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/ and https://www.sellersprite.com/en/blog/helium-10-pricing-2026-guide, searched 2026-12-12).
- Jungle Scout: about USD 29-49/month entry (reported, third-party comparison https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/ and https://www.sellersprite.com/en/blog/helium-10-pricing-2026-guide, searched 2026-12-12; vendor page not opened).
- Helium 10 Freedom Ticket course: USD 997 standalone or bundled in Platinum (verified by the 2026-10-10 research lane, https://www.helium10.com/freedom-ticket/, recorded in `research\01-competitor-landscape.md`).
- TikTok Shop dashboards Kalodata and FastMoss: about USD 49-159/month (reported, `skill-webhook\reports\exsel-io-competitors-2026-12-09.md`; https://www.fastmoss.com/blog/best-tiktok-shop-tools-for-sellers-2026/).
- Price monitoring (Prisync): USD 99-399/month (reported, https://www.capterra.com/p/153451/Prisync/pricing/, 2026-12-09).

**What this means.** A UK seller who wants one answer today buys a USD 49-129 monthly subscription and does the margin arithmetic themselves. YouSell's GBP 39-79 one-off report (VAT-inclusive) is in the same price range as one month of an entry subscription (Jungle Scout about USD 29-49, Helium 10 about USD 49-129 ex-tax, reported, 2026-12-12; no FX or tax normalisation done), but returns the answer rather than a dashboard. This is a positioning hypothesis, not proof of price advantage or demand. The weakness: no recurring revenue and no lock-in. The 30-day blocks and a future low-cost subscription (section 6) address that.

**Regulatory market signal (important).** The FTC and US state AGs have pursued "we set up and run your store" business-opportunity sellers (reported, research lane 2026-10-10: https://ftc.gov/news-events/news/press-releases/2024/10/ftc-takes-action-stop-online-business-opportunity-scam-has-cost-consumers-millions and https://coag.gov/press-releases/attorney-general-phil-weiser-shuts-down-e-commerce-company-that-ran-get-rich-quick-scheme). UK DMCC Act 2024 gives the CMA direct fining power; its first fine (April 2026, drip pricing, GBP 4.2m) is recorded as verified in `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\compliance_and_hitl_governance.md` (source https://www.tlt.com/insights-and-events/insight/cma-issues-first-fine-for-breach-of-consumer-law-under-the-dmcc-act-in-drip-pricing-case). The defensible position is the one YouSell already has for Class A: data, not promises.

**Demand evidence.** Internal: zero paid orders through 2026-11-29 with no paid marketing (verified). Eight package ideas were kept off the site because they failed a search-demand check (verified, handover). Incumbent pricing shows that sellers pay for tooling in this category (reported) but does not prove demand for one-off reports; demand for YouSell specifically is untested until marketing resumes.

## 6. Product scope (MVP / Next / Later modules)

**MVP (now, no new code except UPI compliance).**
- **Founder operating exception (2026-12-13, reported via the Master Controller; see the rulings at the end).** The exception covers exactly 2 packages, Profit passports 10-pack (product 4353) and Product research brief (product 4352), with the sources they use today: Keepa, plus the pinned Apify build where applicable. These 2 stay on sale. This is the **founder's business decision to accept the contractual risk; it is not contractual permission.** The third-party terms read earlier still restrict resale (Traject ToS 5.4; Open Icecat licence). Sessions must not describe these packages as licensed. The exception does not extend to any other package or source.
- **Package release gate (the single rule for every package other than the 2 covered by the exception).** A package opens only when all four conditions are recorded in the package's receipt:
  1. For **every upstream source that package uses** (Keepa, Traject/Rainforest, Icecat, Apify actors, Amazon PA-API as applicable), the receipt holds either written permission from the source, or a written founder decision naming that package and that source and accepting the contractual risk. Permission letters are not sent (founder ruling of 2026-12-13), so in practice this means a named founder decision. A source judged inapplicable needs a one-line written justification.
  2. UPI acceptance: the package's worker resolves through `upi.resolve_product`, with Codex QA PASS.
  3. Legal review of the terms, privacy policy and fee disclosure is complete.
  4. Founder approval for that package.
  The UK TikTok input decision is an extra condition for the Marketplace expansion check. Supplier price-list analysis is an add-on to the Class B wholesale package, so it opens only with its parent, which needs a named human owner, or after the founder approves standalone delivery. Opening is a one-line WP-CLI meta change per product (verified, handover).
- UPI-resolve every report line (see section 7) and return unresolved lines as "unmatched", never guessed.

**Next (after UPI migration and marketing hold lift).**
- Class B packages with a named human owner and weekly capacity.
- CRM workspace: leads and orders into the DM CRM with consent records.
- Move the report worker off the founder PC to a hosted runner (Railway or the Spine scheduler, #14) with the same lock and dry-run switch.
- Free tools as lead magnets: the free profit passport (live, 30 a day) plus a UPI-backed "is this product sold on Amazon UK/EU" lookup.

**Later.**
- "Guide, don't operate" US funnel: AI advisor that answers only from a dated, cited knowledge base, claims linter in CI, disclosed referrals.
- Low-cost subscription (for example GBP 9-19/month for N passports) to create recurring revenue.
- Hand power users up to exsel.io Profit Sheet (Project 8) via a neutral, YouSell-branded integration that does not name the other business in customer copy.

## 7. Architecture and integration (UPI as the product key, data stores, adapters, APIs)

**UPI is the product key, everywhere.** Rules (verified, `Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md` and the refreshed `UPI-HANDOVER-2026-12-11__UPDATED-20261212.md`):
- UPI forms, priority strictly GTIN > ASIN > MPN: `GTIN-<14 digits>`, `ASIN-<CC>-<10>`, `MPN-<BRAND2>-<part>`. No GTIN, ASIN or MPN means no UPI; the product is ignored.
- Resolve every customer input (barcode, ASIN, product link) through `upi.resolve_product(kind, value, scope)`. ASIN needs the market scope. AMBIGUOUS, CONFLICT, UNKNOWN and INVALID are never tie-broken or guessed; the report shows the line as unmatched.
- ASIN, EAN, SKU and WooCommerce product ids are attributes, never join keys. Never join on title.
- Never write the `upi.*` registry directly; never hand-build a UPI string.
- Supplier cost comes from `app.product_cost` (`price_gbp` / `price_eur`), never an own FX rate, and **supplier cost is never shown to a customer**.

**Current flow (verified, handover 2026-11-29; no UPI step today).** WooCommerce order -> report worker reads the order note or upload -> fetches Keepa/Apify data by the identifier the buyer gave -> report -> protected download plus email.

**Target flow (P0 work, not built).** WooCommerce order (product id = package) -> report worker reads the order note or upload (max 5 MB, 500 rows, stored outside the web root) -> normalise identifiers -> resolve to UPI -> fetch Keepa/Apify facts keyed by UPI -> compute fees and margin -> render report -> protected download plus email -> receipt in `research/merchandising/decisions/fulfilment/`.

**Stores.** WordPress/WooCommerce on Hostinger (orders, accounts, downloads); DM CRM Supabase (UPI registry, product facts; read-only for YouSell); My Scraper Supabase (Keepa tables) via existing skills; local fulfilment logs.

**APIs.** Stripe (live) and bank transfer; WooCommerce Store API hooks (block checkout needs the Store API order-processed hook, reported lesson 2026-10-29); Resend for transactional mail on notify.yousell.online.

**Customer-facing UPI exposure:** reports may show GTIN/ASIN as attributes; whether the `upi` string itself appears to customers is a founder decision shared with Project 8.

## 8. Coding reference (repos, paths, conventions, standing rules)

**Standing rule 0, reuse first (founder 2026-12-13).** Before building anything, check the group's shared module registry and use what the Master Controller and its sub-sessions have already built: `S:\q\multisite\status.md` (per-site modules, state, PR and owner; section A Envision clones, B exsel.* US sites, C Superdrugs.pk, D yousell.online, E ViralBargains/Roshni Pins/digital-mindset.co), `S:\q\golive\board.md` (go-live matrix, owners and next actions), the shared component kit `S:\q\multisite\component-kit\`, and the shared skills and workflows (`/FMS`, `/media360`, `/set-prices`, `/keepa`, `/db-map`, `theme2exsel-page-design`, the UPI resolver and the UDMC connector). Extend or configure an existing module rather than writing a new one, and ask the owner named in the registry before changing it (one writer per module). New code is justified only when the registry has no fitting module, and the reason is recorded in the PR. Every founder instruction given in this session's chat is implemented exactly as given and logged with its status (done, in progress, blocked with reason).

**Repos and paths.**
- Code: Amazon-B2B scoring repo (`C:\Users\PC\Projects\amazon-dropship-scoring`), paths under `integrations/yousell/` and `scripts/oneshot/yousell_e5_*` (verified, handover 2026-11-29).
- Strategy and research: `C:\Users\PC\Yousell.Online\` (`STRATEGY-ROADMAP-v2.html`, `research\01-06`, `yousell-handover\`).
- QA evidence: `qa/yousell-workflows-20261029/`, `qa/yousell-theme-reinstall-20261101` in the scoring repo (reported).
- Build: `python scripts/oneshot/yousell_e5_build.py` (dry run) then `--apply` (writes a receipt); rollback with `--rollback <receipt>`; purge caches after edits (`wp litespeed-purge all`, `wp cache flush`). Prices live in `yousell_e5_content.py`, not only in WooCommerce.

**Standing rules for every coding session (non-negotiable).**
1. **UPI is the key.** Every product table/sheet carries `upi`; PK stays `row_key`, `upi` is the unique second key. Resolve via `upi.resolve_product`; never guess, mint or tie-break.
2. **Gate B** for security, payments, pricing, customer text and deploys: an Opus high-effort review plus a Codex read-only QA. If either is unavailable, checkpoint unmerged; never downgrade.
3. **No secrets in code**, briefs, logs, ledgers or the second brain. Refer to credentials by name only (for example the Stripe key, the SSH credential namespace). Never print connection strings.
4. **Never merge or deploy without founder approval.** The only stand-in is a message from the Master Controller session that starts `FOUNDER-DELEGATED APPROVAL` and names that exact merge or deploy. The founder's own global instructions (`C:\Users\PC\.claude\CLAUDE.md`, rule 10, 2026-11-30; verified by the CEO Office on 2026-12-12, verbatim copy at `qa/evidence-founder-rule10-20261212.txt`) define that message as his yes, and only when the change is additive and reversible, has Codex ACCEPT, has been through dry-run, apply and verify, has a backup and rollback, and has green CI. It never covers real-money spend, major architecture, legal terms, credentials for a new external account, or deleting data. No other session's word counts. If a session cannot read that rule itself, it asks the founder directly.
5. **Reporting chain:** packets to the parent session, then to the Master Controller. No chat narration.
6. **Customer-facing copy never names or compares with any other founder-owned business**, and never implies past dealings without a same-business system record.
7. **Claims firewall:** no earnings, results or "we run your account" language; Class C copy needs Gate B.
8. Report worker: dry-run first (`--dry-run`); never spend provider tokens on a **paid** package before payment is recorded; never bypass the spam gate. The one authorised pre-payment spend is the free profit passport, inside its existing limits (30 a day site-wide, one per email address a day, spam gate on, about 12 Keepa tokens per product under the shared Keepa lock, overflow to a person; verified, handover). Raising those limits needs founder approval.
9. Read-only on Scraper-app's working tree and on yousell-admin unless the task card says otherwise.

## 9. Roadmap, phase gates and KPIs

| Phase | Window | Exit gate |
|---|---|---|
| P0 UPI compliance and recovery | Dec 2026 | Report worker resolves every line through `upi.resolve_product`; unresolved lines reported; hosting renewal confirmed; site and fulfilment-log backups verified, with a named owner, a retention period and one successful restore check; Codex QA PASS |
| P1 Release | Jan 2027 | Each package that opens passes the package release gate (section 6). Target: the 5 standalone Class A packages; the supplier add-on follows its parent |
| P2 Marketing resumes | after UPI migration sign-off **and** P1 complete **and** founder release of the marketing hold | Organic plan (LinkedIn, Instagram, Facebook per Marketing v4) live; free passport conversion measured |
| P3 Hosted worker + CRM | Q1 2027 | Worker on a hosted runner; orders and leads in DM CRM with consent |
| P4 Recurring | Q2 2027 | Subscription or 30-day blocks reach 20% of revenue |

**KPIs** (owner: YouSell session; source: WooCommerce orders API and worker fulfilment logs in `research/merchandising/decisions/fulfilment/`; reported weekly, Monday to Sunday UTC):
- Paid orders per week = count of orders with recorded payment, excluding refunded test orders (baseline 0).
- Free-to-paid conversion = unique email addresses in a weekly cohort of first-time free-passport recipients who make a first paid purchase within 30 days of their passport / unique recipients in that cohort. A cohort is reported only once it is 30 days old. Staff and test addresses are excluded, and a cohort with zero recipients is reported as "n/a" (target 5%).
- On-time delivery = reports delivered within the package's stated turnaround / paid data-package reports due that week (target 98%).
- Unmatched-line rate = report lines returned unmatched / lines submitted, real paid uploads only, per week (track; target under 10%).
- Refund rate = refunded paid orders / paid orders, rolling 30 days (target under 3%).
- Keepa tokens per product = Keepa tokens spent / distinct products fetched, per week (target under 15 per product; reported separately as tokens per report).

## 10. Risks, compliance and avoid-list

- **Keepa resale terms** (high): third-party Keepa tools forbid resale (reported, `C:\Users\PC\skill-webhook\reports\exsel-io-market-legal-2026-12-09.md`). A ban on raw resale does not by itself permit selling derived reports. The founder has accepted this risk for the 2 live packages only (section 6); it remains an open contractual risk, not a resolved one. Raw series are never delivered in any case.
- **Business-opportunity and earnings claims** (high for Class C): FTC Business Opportunity Rule and DMCC unfair-practice rules; stay "guide, don't operate".
- **Consumer law:** 14-day cancellation and the early-start box (Consumer Contracts Regulations reg 36) are in place (verified, handover); company name and number missing from footer and terms if a limited company (verified gap).
- **UK GDPR / PECR:** no analytics cookies without consent (order attribution off, verified); lawful basis before any outreach (https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/).
- **EU AI Act Art 50 transparency** if an AI advisor serves EU users (https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50).
- **Single point of failure:** the report worker runs on one PC (verified, handover). The backup regime for the Hostinger WordPress site and the worker's fulfilment logs is **not evidenced** in any source read; the yousell-admin Railway backup failure (reported, `FOUNDER-REMINDERS.md` line 98) is a different repo and is not assumed to cover this site. Establishing a backup receipt for the site is a P0 task.

**Avoid-list.** No account creation or management on the customer's behalf until the founder re-approves the model; no stock supply; no income claims; no fuzzy title matching presented as identity; no supplier identity or cost shown to customers; no ads while the marketing hold stands; no naming other group businesses on the site.

## 11. Open founder decisions

1. **Keepa licence: DECIDED 2026-12-13.** No letters are sent; the 2 live packages stay on sale under the founder operating exception (section 6). Still open: a named founder decision per source for any **additional** package (gate condition 1).
2. **Upstream permissions: DECIDED 2026-12-13** ("Don't ask"). Still open: confirm the Hostinger renewal. (The 347-product decision moves to the P5 brief: those products are on the exsel.ai app.)
3. **Business model boundary: DECIDED 2026-12-13,** guide-only. All Class C packages close (backup, dry run, apply, verify, rollback kept); customer copy goes through Gate B.
4. UK TikTok input: require customer product links (already approved for TikTok reports) or approve a UK identifier-search source. Recommend links.
5. Named owner for Class B human steps, and the legal review of the terms (sections 2, 7, 8, 14, 15, 17).

## 12. Sources

Local (read 2026-12-12): `C:\Users\PC\Yousell.Online\yousell-handover\yousell-online-handover-2026-11-29.html`; `C:\Users\PC\Yousell.Online\research\01-competitor-landscape.md`; `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\internal_capability_inventory.md`; `C:\Users\PC\Digital Marketing Agency\research_notes\Autonomous ecommerce agency architecture\compliance_and_hitl_governance.md`; `C:\Users\PC\Digital Marketing Agency\UPI-FORMULA-FINAL-2026-12-11.md`; `C:\Users\PC\Documents\Handovers\all-handovers-2026-12-12-refreshed\UPI-HANDOVER-2026-12-11__UPDATED-20261212.md`; `C:\Users\PC\Digital Marketing Agency\FOUNDER-REMINDERS.md`; `C:\Users\PC\Digital Marketing Agency\social\Marketing_System_Strategy_v4_20261209.md`; second-brain lessons named in sections 1-4; `C:\Users\PC\second-brain\wiki\syntheses\digital-company-operating-model.md`.

Web:
- https://www.helium10.com/blog/helium10-pricing-plan-vs-jungle-scout-pricing-plan/ (reported, 2026-12-12)
- https://www.sellersprite.com/en/blog/helium-10-pricing-2026-guide (reported, 2026-12-12)
- https://www.helium10.com/freedom-ticket/ (verified by research lane, 2026-10-10)
- https://www.fastmoss.com/blog/best-tiktok-shop-tools-for-sellers-2026/ (reported, 2026-12-09)
- https://www.capterra.com/p/153451/Prisync/pricing/ (reported, 2026-12-09)
- https://ftc.gov/news-events/news/press-releases/2024/10/ftc-takes-action-stop-online-business-opportunity-scam-has-cost-consumers-millions (reported, 2026-10-10)
- https://coag.gov/press-releases/attorney-general-phil-weiser-shuts-down-e-commerce-company-that-ran-get-rich-quick-scheme (reported, 2026-10-10)
- https://www.tlt.com/insights-and-events/insight/cma-issues-first-fine-for-breach-of-consumer-law-under-the-dmcc-act-in-drip-pricing-case (verified by research lane, 2026-12-04)
- https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/ (reported, via the research note dated 2026-12-04)
- https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50 (reported, via the research note dated 2026-12-04)
- https://yousell.online (probe 2026-12-12: HTTP 403 to non-browser client)

## Founder rulings, 2026-12-13 (reported: cross-session message from the Master Controller session local_5693e0e8-85e0-4b08-a7b0-e8eff3e57f8e to the P4 session, 2026-12-13, quoting the founder; recorded in the P4 session transcript ddb22d73-d56d-4d85-9eb8-0f084ed6041b; consolidated into sections 3, 6, 10 and 11 on 2026-12-13; where any wording differs, sections 6 and 11 hold the operative rule)

1. Permission letters: "Don't ask". The Keepa, Traject and Icecat requests are not to be sent.
2. Live packages: "no license is required, just carry on". Both Class A packages on sale stay on sale. This removes the written-permission condition for keeping them on sale.
3. Business model: "Guide-only, close done-for-you". Every Class C package is to be closed (backup first, dry run, apply, verify, rollback kept). Verified 2026-12-13 on the live site (WooCommerce read, receipt C:\Users\PC\Yousell.Online\P4-live-package-state-20261213.txt): all seven are already not purchasable (_ys_on_sale=no) but their pages are still published; closing removes them from the storefront. The site then moves to the guide model under the claims firewall. Customer-facing copy still needs Gate B.

Recorded note (not a ruling): third-party terms read earlier still say what they say (Traject ToS 5.4 on resale; Open Icecat licence on charging).
