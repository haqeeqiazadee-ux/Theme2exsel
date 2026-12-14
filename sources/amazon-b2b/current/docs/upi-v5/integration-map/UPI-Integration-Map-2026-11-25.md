# UPI Integration Map: System Components and System Infrastructure

> **Repository snapshot, imported 2026-11-28.** This is the v1.5 map as it stood on 25 November 2026, not a live document.
> - **Authority:** where it disagrees with `docs/upi-v5/R44-handover-corrections-ledger.csv` /
>   `R44-handover-corrections-summary.md` (claim-by-claim handover corrections) or `docs/upi-v5/ROADMAP-STATUS.md`
>   (per-action status, schema contract revision 7), those documents and the code win.
> - **Not covered:** work merged after 25 November, such as the UPI production apply and funnel-tier refresh fixes of
>   26 November (PRs 400 and 404).
> - **Paths:** `S:/q/integration-map/...` paths below are the original local locations. The packets and QA cards are now
>   in this folder.

**Version:** v1.5 final (after QA rounds 1-5; round 5 ACCEPT) · **Date:** 25 November 2026 · **Author:** Claude (Amazon-B2B UPI session) · **Status:** for founder approval. Nothing in this map has been built unless a row says "live".

**Purpose.** This map shows how every System Component and every piece of System Infrastructure links to the Universal Product Inventory (UPI) and to the Funnel tiers. The aims are:
- every product has one UPI `product_key` at the centre;
- the Spine schedules and runs the whole chain, from supplier price and stock updates through Media360 pages, SEO, AIO, GEO and ads;
- outcomes (orders, margin, ad results) flow back so the system learns and rewards what earns money;
- ten websites run on one shared infrastructure, each with its own market, business plan, portfolio and services.

**How it was built.**
- Three read-only evidence packets, each citing file and line, are in `S:/q/integration-map/packets/`:
  - A: the nine founder documents;
  - B: the Amazon-B2B repo;
  - C: Scraper-app, yousell-admin, the platform roadmap, the FMS folder and the infrastructure.
- Live production facts come from this session's runs on 24 and 25 November.
- Five QA rounds ran on the same card. They are recorded in `qa/codex/round1..5/`:
  - round 3 was Codex itself;
  - rounds 1, 2, 4 and 5 were independent Claude Opus reviewers, because Codex could not reach its server (chatgpt.com unreachable from this PC) for those runs. Each verdict says so.
- Results: R1 REJECT (3 P1), R2 REJECT (2 P1), R3 REJECT (3 P1), R4 REJECT (1 P1), R5 **ACCEPT** (0 P1). Every finding from every round is fixed in this version.
- Every claim is labelled:
  - **[V]** verified on disk or in production;
  - **[D]** stated in a founder document;
  - **[I]** inferred.

**Defined terms.**
- **System Components:** the five data adapters (Keepa, DataForSEO, Apify, TikHub, Rainforest), FMS, the ITScope API, the Qogita API, the Spine, and the LangSmith/Langfuse agents. Also covered here: the components they feed (Funnel, Media360, SEO/AIO/GEO, ads, pricing, CRM, Intelligence Chain, stores).
- **System Infrastructure:** Supabase, Netlify, Railway, Resend, Hostinger, WordPress, WooCommerce and LangSmith. Also covered where the evidence shows they run part of the system: Google Workspace, Supabase Edge Functions, Modal, Redis, Qdrant, Cloudflare, Hugging Face, Stape, Windows scheduled tasks and GitHub Actions.

---

## 1. The answer in one page

1. **UPI is live, but very little uses it yet.**
   - **What is live [V]:**
     - The full UPI schema chain (v4 to v9e, 177 tables) is in production on the DM CRM Supabase project (`xatuihgeerszhybqlzyn`).
     - It holds 668,076 product keys and 77,797 open ASIN identities.
     - It holds 47,303 fact rows (30,107 with a value). Those cover about 124 products, from producer runs 1 to 5 on 24-25 November.
   - **Who uses it:** outside the UPI code, three things touch UPI:
     - the CRM `/upi` page, which only reads [V];
     - the WooCommerce stores, which carry `exsel_universal_id` stamps on 37,936 products across four sites [V];
     - the Size Finder used by Calc-Link, which looks up box sizes in UPI [D].
   - Every other component keys on something else (section 3).
2. **Three different tier lists exist today [V], and they disagree.**
   - (a) `app.product_funnel` holds the **11 October** stored run. ITScope, Qogita, Media360 and the provider schedule read it. The daily rebuild is skipped because the funnel writer login is missing (gate GOLIVE-G6).
   - (b) The **605-row `T0-T2_Live_Supplier_Prices_20261124.xlsx`** workbook built the 135 live Envision Media360 pages and the pricing lanes (PR 394). Its own report flags 113 UK multipack false gains.
   - (c) **Today's funnel run** under today's rules is being landed into UPI as field A26.03 `funnel_tier`.
     - The run maps 3,192,877 funnel rows: 1,437,939 bound by GTIN, 38,387 by ASIN, 1,716,283 (54%) with no UPI identity yet, and 268 refused as ASIN-versus-GTIN conflicts. A further 19,830 rows collapse into a better tier for the same product and market.
     - That gives 1,456,496 product-market tiers on 268,528 UPI products.
     - The funnel found 10 T0 rows; 9 bind to UPI.
     - T1 and T2 are empty, mainly because about 99.8% of costed rows (98.2% of all rows) have no Keepa sales rank (reason `unranked`).
     - A rerun with the founder-signed controls document produced identical values in every column that lands [V]. Receipt: `S:/q/upi-tiers/signed_controls_equivalence_receipt.json`.
   - **No product is production-eligible yet.**
     - `production_eligible_total` is 0, and only 829 of 3,192,877 rows are assessed at all; the funnel assesses only its ranked scope [V].
     - In the signed-controls run, T0 is blocked in every market by unavailable eligibility lists.
       - DE, FR and UK also lack signed controls: `veto_pctamz`, `max_offers_veto`, `w_pctamz` and `w_offers`, plus `min_monthly` in DE and FR.
       - DE compliance is unverified.
       - Brand-authorization lists are populated in all six markets [V].
     - This is **Amazon-channel** eligibility. Each site has its own **site eligibility** (C4).
     - Tier says what to refresh and research. Eligibility says what may be priced, published or advertised. The map keeps them apart.
   - Until the founder names one **tier source of record** (decision D-11), the UPI tiers are a shadow copy and not authoritative.
3. **The Spine is built but not running [V][D].**
   - Its scheduler tick has empty adapter ports, so every adapter defers.
   - It has no production host.
   - It keeps its own product alias table (`app.spine_product_alias`), which duplicates `upi.identifier_registry`.
   - Real work runs on about 20 separate schedulers: Windows tasks on the founder PC, Railway crons, GitHub cron jobs, a nightly assistant load, and Apps Script on sheet edits.
4. **Envision is partly built on these components, but not on UPI [V].**
   - Its 11,213 products carry the UPI Universal ID stamp.
   - Its 135 Media360 v2 pages (PR 394, 25 Nov) are live.
   - Pricing runs on 38 products, with T0 hourly and T1/T2 daily lanes.
   - But every one of these keys on the WooCommerce `store_id`, SKU and EAN-13, not on `product_key`:
     - pricing;
     - MOQ;
     - stock;
     - pages;
     - assistant search;
     - the catalogue-status tables.
   - 231 products added after 12 November have no UPI listing row.
   - Your suspicion is correct.
5. **Seven contracts (C0 to C6) must exist before anything is re-keyed (section 4):**
   - admission readiness in UPI;
   - one identity resolver;
   - one GTIN-14 rule;
   - one cross-project read path;
   - one tier view;
   - one landing contract;
   - one Spine job contract.
6. **Order of work (section 10):**
   - **P0 foundations:** contracts, tier source of record, backups, credential rotation.
   - **P1:** identity in every component.
   - **P2:** the Spine runs the jobs.
   - **P3:** Envision fully on UPI, as the reference site.
   - **P4:** content, SEO, AIO, GEO and feeds.
   - **P5:** outcome loop: self-learning and self-rewarding.
   - **P6:** the other sites, one at a time, each after its business plan.

---

## 2. Target picture

```mermaid
flowchart LR
  subgraph SRC[Sources]
    FMS[FMS supplier feeds<br/>My Scraper]
    ITS[ITScope API]
    QOG[Qogita API]
    ADP[Adapters: Keepa, Rainforest,<br/>DataForSEO, Apify, TikHub]
    OWN[Own stock, landed costs,<br/>CRM deals]
  end
  subgraph HUB[UPI on DM CRM]
    RES[Resolver<br/>upi.resolve_product]
    FACT[Facts with evidence<br/>both clocks]
    TIER[A26.03 funnel_tier<br/>per product x market]
    STORE[Stores, listings, sales,<br/>plans, forecasts]
  end
  SP[Spine: jobs, leases,<br/>receipts, kill switches<br/>cloud + PC executors]
  FUN[Funnel builder]
  SCORE[Per-site portfolio score<br/>tier is one input]
  subgraph OUT[Outputs per site]
    PRICE[Pricing, MOQ, stock]
    M360[Media360 pages]
    SEO[SEO / AIO / GEO,<br/>feeds, JSON-LD]
    ADS[Ads]
    AST[Assistants<br/>LangGraph + LangSmith]
  end
  SITES[10 websites<br/>WooCommerce / WordPress]
  OUTC[Outcomes: enquiries, quotes,<br/>orders, payments, refunds, ad results]
  SRC --> RES --> FACT
  FACT --> FUN --> TIER --> SCORE
  SCORE --> SP
  SP --> SRC
  SP --> OUT
  FACT --> OUT
  OUT --> SITES --> OUTC --> FACT
  OUTC --> FUN
```

Five rules hold across the whole picture:

- **R1. One key.** Every product row anywhere carries `product_key`, resolved only through the UPI resolver. No component mints its own product identity again.
- **R2. One tier source, and eligibility before action.**
  - Every tier consumer reads A26.03 through one view, per product and per market, once D-11 names the source of record.
  - Collapsing tiers across markets needs a written rule.
  - No money, publish or ad action unless the product is eligible **for that channel or site**:
    - Amazon-channel actions gate on the funnel's `production_eligible`;
    - site actions gate on `site_eligible(product_key, store)` (C4).
  - A missing funnel eligibility value never blocks a site action.
  - The tier alone drives only refresh and research.
- **R3. Facts, not copies.** Price, stock, MOQ, offers, costs, content, rank, keyword data and outcomes are landed as UPI facts with evidence, by producers that leave receipts. Component-local tables become caches keyed by `product_key`.
- **R4. One orchestrator.** Every scheduled step runs as a Spine job with a lease, a receipt, a budget and a kill switch.
  - Jobs bound to the PC (Drive media, local sqlite, founder-signed steps) run on a Spine executor on the PC; they are not deleted.
  - Existing schedulers move under the Spine one at a time and are never rewritten (founder rule, 14 Nov: "do not recode anything that already exists in git" [D]).
- **R5. Per-site isolation.**
  - Each website is its own UPI store context, with its own market, plan, portfolio rule, money rule and kill switch.
  - The Funnel tier is an Amazon-dropship signal: Amazon rank, buy box and fees, in six markets with no NL engine. It is one input to a site's portfolio score, never the whole score.
  - Nothing is shared across sites except infrastructure and identity. This extends the per-marketplace isolation rule [V] to sites [I].

---

## 3. Where each component stands today

| # | Component | Keys products on | Main store | Runs on | State | Reads tier | Touches UPI |
|---|---|---|---|---|---|---|---|
| 1 | UPI producers (`scripts/upi/producers/*`) | (ASIN, market) via the v4 registry; GTIN-14 fallback | DM CRM `upi.*` | founder PC, manual, admin login | live runs 1-5 [V] | lands A26.03 (in progress) | writes |
| 2 | Funnel builder `build_product_funnel.py` | text key: ASIN, else `EAN:`, else `FMS:` | DM CRM `app.product_funnel` (+history) | Railway crm-sync step, **skipped**: G6 writer login missing [V] | stored run 11 Oct [D]; dry runs 25 Nov | is the source | no |
| 3 | Ranked list `app.ranked_product` | (workspace, market, asin), `result_id` | DM CRM | no scheduled writer since 28 Sep [D] | stale | — | no |
| 4 | Spine (Stage 1, managed scheduler, alias layer) | own alias `app.spine_product_alias` | DM CRM `app.spine_*`, `managed_job_*` | not running; SPINE-G06/G13 and GOLIVE-G8/G10-G12 open [V][D] | built, idle | yes (design) | no |
| 5 | Adapters (canonical stack in Scraper-app `packages/connectors`) | ASIN / EAN / URL / keyword+market | `public.keepa_*`, sqlite, Drive | Windows tasks, manual | live proof 6/58 [D] | via PR 215 (off) | no (UPI replays captures offline) |
| 6 | Per-provider tier schedule (PR 215) | (market, asin) | — | refused until `provider_last_refresh` exists [V] | merged, off | `app.product_funnel` | no |
| 7 | Provider proxy (Railway Function) | ASIN | reads CRM and FMS; writes `keepa_history_observation` | Railway `exsel-scraper` | switch `PROXY_ENABLED` | joins funnel | no |
| 8 | FMS ingest, daily materialise, control-plane API | `fms_products.id`, unique (mpn, brand) | My Scraper `fms_*` | Railway `fms-ingest` (daily 07:30), `control-plane` | live [V] | no | no |
| 9 | ITScope executor | funnel `ean13` (8/13 digits only) to ITScope PUID | My Scraper `itscope_*` | Railway `itscope-fms` hourly; refuses until `ITSCOPE_LIVE=1` and the two probed API facts are accepted in code [V] | built, gated | yes, merged across markets | no |
| 10 | Qogita daily + hot refresh | GTIN as 13 digits, as (mpn, brand) | My Scraper | `qogita-fms` daily 05:00 live; `qogita-fms-hot` not created [V]; Envision Qogita sync every 2 h [V] | daily live, hot off | hot: T0 only | no |
| 11 | Media360 lanes and pages | ASIN per market; `--kind asin/ean/sku`; Woo `store_id` for pages | Drive, sqlite, `public.keepa_*`, WordPress | Windows task `Media360Daily` (locked out at the 29 Oct audit [D]); page batches manual | **135 v2 pages live on Envision (PR 394, 25 Nov) [V]**; field contract Codex-rejected 6 Nov [D] | daily lanes: `app.product_funnel` (11 Oct run); PR 394 pages: 605-row workbook | no |
| 12 | SEO/AIO/GEO (envision-seo, theme seo.php, JSON-LD, IndexNow, feed generators) | Woo product, GTIN meta, EAN | WordPress, local CSV | Hostinger; manual generators | SEO plugin live [D] | no | no |
| 13 | Exsel Shield + Exsel Consent | site, visitor | WordPress mu-plugins | Hostinger | Shield 1.2.2 on Envision, 1.2.1 elsewhere; Consent live 14 Nov [D] | no | no |
| 14 | Ads (Google Ads, Meta Pixel, OpenAI pixel, Stape, ChatGPT Ads) | event id, UTM | platforms | — | no ad-account code in any repo [V]; Google campaign blocked by billing [D] | no | no |
| 15 | Envision pricing, MOQ and stock | Woo `store_id`, SKU, EAN-13; **38-product scope (36 + the T0 Garmin pages): T0 hourly; T1/T2 daily or weekly by PSS (founder 25 Nov)** [V] | WooCommerce + `app.envision_product_pricing`, `app.envision_catalogue_status` | Windows tasks: hourly :20, daily 05:30 | UK live, EU parked [D] | 605-row workbook, by hand | no |
| 16 | Landed and supplier costs | product rows in sheets / CSV | Google Sheets (landed-costs intake, processing, output) via `sync_landed_costs_intake.py` [V] | GitHub Actions cron `*/15`; `supplier-cost-sync` on dispatch | live | no | no |
| 17 | Own stock, deals and quotes | CRM lines | `app.deal`, `inventory_lot`, goods-in, `app.inbound_event` | crm-sync steps (sales reconcile, quote_line_reconcile, warehouse_goods_in); `crm-api` edge function [V] | live | no | no |
| 18 | Calc-Link + Size Finder | SKU + hidden Line ID | Google Sheets | Apps Script, on edit | live, Codex-accepted [D] | no | **Size Finder reads UPI** [D] |
| 19 | Envision assistant | WooCommerce `product_id`; `gtin14` payload | Qdrant + Redis (Railway EU) | Railway `envision-assistant`; nightly ingest 02:30 | live for all visitors [D] | no | no |
| 20 | LangSmith / Langfuse tracing | correlation id only | LangSmith projects `envision-assistant` [D] and `exsel-stateful-commerce-workflow-os` [V]; Langfuse Cloud | inside callers | live | no | no |
| 21 | exsel.ai app, backend, product models | `products.id` uuid; `product_canonical_map` | Supabase `gqrwienipczrejscqdhk` | Netlify `exsel-admin`, Railway `exsel-backend` | live | no ("T0-T6" here means freshness) | no |
| 22 | Forecasting: Amazon-B2B Phase E and yousell Chronos-2 | (marketplace, asin); yousell `products.id` | `app.intelligence_*`; yousell `forecast_precompute` | founder-PC venvs, Railway `chronos2-cpu`, Modal crons | shadow only [V] | depth by tier | no |
| 23 | P2P passport (Amazon-B2B) and platform passport (roadmap) | `<MK>_<ASIN>`; roadmap `canonical_product_id` UUIDv5 | frozen JSON; roadmap SQLite | manual; Railway `unified-api` | frozen; production admission refuses (no funnel receipts) [V] | yes (admission) | no |
| 24 | CRM web + crm-sync + Customer Search | (workspace, market, asin), `resultId`; EAN | DM CRM `app.*` | Netlify CRM, Railway crm-sync `5,35 * * * *` | live | gated off (`CRM_FUNNEL_TIER_READ`) | `/upi` reads |
| 25 | StoreLink / identity stamp | GTIN-14 meta; Universal ID | WordPress meta on 4 sites | manual wrapper outside the repo | one-off 12 Nov run [V] | no | writes Universal ID to Woo |
| 26 | Resend email | none | — | exsel.ai app and backend; yousell.online mail | live for exsel.ai [V] | no | no |

**Product identities in use today**, any of which may claim to be "the" product. Under R1 each becomes a registry kind, a cache keyed by `product_key`, or is retired:

| Identity | Fate |
|---|---|
| funnel text key | cache column + `upi_product_key` |
| FMS `fms_products.id` | mapping table |
| Spine `spine_product_alias` | replaced by the registry |
| proposed FMS spine `spine-key-v1` | decide before it is applied |
| yousell `products.id` / `canonical_product_id` | `product_key` column |
| roadmap `p2p_product_canonical_map` | registry kind |
| `inventory.master_product` and the v4 serving `catalogue.product` | D-2 |
| `public.ledger_products` (77,728-row Unique ASIN Ledger) and `public.product_keys` | registry sources |
| `result_id` / `funnel:<M>:<ASIN>` | cache |
| passport `<MK>_<ASIN>` | cache |
| ITScope PUID | registry kind `supplier_sku` |
| WooCommerce ids, `_global_unique_id`, `envision_gtin14`, `exsel_gtin14` | listing and registry kind `site_sku` |

---

## 4. The seven shared contracts (build these first)

### C0. UPI admission readiness
- **Already proven [V]:** facts in the plain VARIANT x MARKET x TIME grain land in production (runs 1 to 5). A26.03 staging was started; that it staged successfully is UNVERIFIED until a stage receipt exists (section 13).
- **Needed before the typed families used in section 5 can hold values [D]:**
  - `variant_account` (ads), `owned_variant_market` (plans, forecasts, prices as plans) and `context_store` (store facts);
  - an accepted production semantic release;
  - the v9e capability registered, sealed and bound, with the `upi_reviewer` role provisioned;
  - a reader bridge per site tenant (`upi_web_*` roles, `access_scope`, `web_matrix_reader_binding`). "No mappings exist outside the demo" [D].
- **Exit check:** one typed test fact admitted in each family section 5 uses.

### C1. Identity resolver
- **What:** one SQL function and view in production, `upi.resolve_product(kind, value, market)`, returning `product_key`, `universal_id` and a status (`RESOLVED`, `AMBIGUOUS` or `UNKNOWN`). Kinds: `asin`, `gtin`, `mpn`+brand, `site_sku`+store, `supplier_sku`+supplier, `universal_id`.
- **Rules:** the `funnel_tier_upi.bind` rules, already tested [V]:
  - ASIN within its market first, then GTIN-14;
  - if ASIN and GTIN disagree, refuse;
  - if one GTIN maps to several keys, refuse;
  - MPN only with its brand. A bare MPN only when it is unique across brands; otherwise it becomes a proposal.
- **Market fold:** `GB` and `co.uk` become `UK` for ASIN scope, while `upi.ent_market` uses `GB` [V]. One mapping table, not code in each consumer.
- **Site and tenant map:** one table, site ↔ `workspace_id` ↔ `access_scope` ↔ `ent_store`. Today `app.*` is per workspace, FMS has no workspace by design, and UPI uses `access_scope` [D].
- **New identities are never minted by a consumer.** An unknown identifier becomes a `finder` member or a `proposal`. Close these gaps first [D]:
  - add a "register identifier" proposal kind;
  - grant the loader on `upi.proposal`;
  - make a rerun re-resolve after a decision.
- **Grants:** read-only to `crm_runtime`, `funnel_writer` and the cross-project readers (C3).

### C2. One GTIN-14 rule
- Adopt Amazon-B2B `idstamp_gtin14()`: GS1 mod-10 check, zero-pad to 14. It is already ported to the envision assistant `identifiers.ts:11` and the connectors `canonical_gtin` [V].
- Replace these divergent rules [V]:
  - ITScope and Qogita `normalise_ean`: 8/13 digits, which silently drops case-pack GTIN-14;
  - Qogita `norm_gtin`: `zfill(13)`;
  - the FMS matcher's ".0 strip".
- Widen `itscope_identity.ean varchar(13)` and its CHECK constraint [V].

### C3. Cross-project read path
- **The problem:** UPI and the funnel are on DM CRM. FMS, ITScope and Qogita are on My Scraper (`pspnuohejsbcavdtardv`); exsel.ai is on `gqrwienipczrejscqdhk`. There is no FDW or replication [V].
- **Pattern to keep:** read-only logins (`ITSCOPE_FUNNEL_DSN`, `QOGITA_FUNNEL_DSN`) [V].
- **What to add:** UPI rows are protected by owner/`access_scope` RLS, not by the workspace `set_config` those logins use. Each cross-project reader therefore needs a UPI reader binding (C0) scoped to the non-private families it may read.
- **For services that should hold no DSN:** an HTTPS read route on the provider proxy that returns `product_key`, market, tier and a receipt (`receipt_id`, `source_sha256`, `captured_ms`, `valid_until_ms`). That shape also unblocks the roadmap passport admission [V].
- **ITScope confidentiality:**
  - Until D-9, land ITScope-sourced facts under an `f2_trial_run`, so the whole graph can be purged with a receipt if the trial is not converted [D].
  - Keep them owner-private by RLS (`access_scope`).
  - Use `upi.web_component_hold` only for components that are never public, whatever their source.
  - Public price facts are derived prices only.

### C4. Tier view
- **View:** `upi.v_funnel_tier_current(product_key, market, tier, tier_rank, reason, production_eligible, eligibility_blockers, valid_from, funnel_run_id, config_version)`, built over open A26.03 facts from the source of record named in D-11.
- **Two kinds of eligibility.**
  - **Channel eligibility (Amazon dropship):** the funnel's `production_eligible` and its blockers. It is computed by `funnel_eligibility.assess` on the Amazon fee stack, Amazon eligibility lists and the Amazon brand-authorization state, for the ranked scope only [V]. It gates Amazon-channel actions only.
  - **Site eligibility:** `site_eligible(product_key, store)` with blockers. J30 (P3, beside J20, before J10/J23) produces it from the site's own inputs:
    - its market's compliance;
    - its supply and brand authorization for that channel;
    - `context_selling_policy`;
    - the pack-quantity guard;
    - a price check;
    - fresh offers.

    J10, J12, J23 and J25 gate on it.
- **Persisting channel eligibility.** The first A26.03 producer (`funnel_tier_upi.py`) lands tier, rank, reason and provenance, but not eligibility [V].
  - J05 must persist `production_eligible`, its blockers, the assessed offer identity and the run id beside the tier.
  - When several funnel rows collapse to one product-market, the product is eligible only if the row that set the tier is eligible.
  - Amazon-channel consumers refuse when channel eligibility is missing, stale or from another run.
- **Today:** no funnel row is eligible and 99.97% are unassessed, so site actions gate on site eligibility, not the funnel flag.
- **Live listings that fail site eligibility:** J10 sets no new price and applies the hold itself (stock 0 + hold reason + receipt) while J23 is in shadow. J10's Spine cutover happens only after J23 leaves shadow.
- **Bootstrap:** before J23 is switched on, the founder approves a site-eligibility baseline for the listings already live (the 38 priced and 135 paged on Envision). J23 then runs report-only (shadow) for at least 7 days before it may hold, suppress or pause.
- **Consumers:** provider schedule, ITScope, Qogita, Media360, forecasting, assistant, Product Success Score and the per-site portfolio scores. All read this view, never `app.product_funnel` directly.
- **Naming:** `funnel_tier` everywhere. yousell already uses T0 to T6 for freshness [V].
- **Funnel side:** the funnel builder writes `upi_product_key` beside its text key, so the two agree.
- **Starvation guard:**
  - About 522k of about 523k rows per market are T3 `unranked` [V]. A tier-only refresh would therefore refresh about 9 products. Every tier-driven job needs a discovery lane for T3-unranked and T4, with its own budget and cap (J06b).
  - A live listing never leaves repricing because of its tier (J10).
- **Withdrawal guard (J23).** Keeping live listings in repricing is not enough if their inputs go bad. An independently scheduled dead-man guard runs every hour with its own owner. It acts when any of these happen:
  - supplier offers expire;
  - Keepa or price evidence passes its freshness threshold;
  - site eligibility is revoked.

  It then holds the listing (no orders at a stale price), suppresses its public offer and feed item, and pauses any ad on it, writing a receipt each time. Reopening needs a recovery check: fresh inputs, eligibility true and a passed price check.

### C5. Landing contract (writing facts)
- **Pattern:** every producer follows `run_prod` [V]:
  - stage in a lab that mirrors production;
  - dry run;
  - commit in one transaction with full-row checks (chunked statements for large loads);
  - a receipt on disk.
- **Least privilege:** production producers run as a `upi_producer` role, not the admin login, with an explicit env path (today the path defaults to an old working copy [V]). The same applies to the J05a rank bridge, which writes as the admin login today [V].
- **Hourly data:** price and stock that change hourly use the same checks on a smaller lab, or a vetted direct path (D-3).
- **Change-only landing.** Periodic producers land only changed values: close and replace on change, carry unchanged facts forward, and work to a volume budget per run.
  - Without this, a daily tier landing of 1.46M product-markets would add about 530M fact rows a year to a 27 GB database.
  - The first A26.03 landing is the full baseline; later runs land only differences.
- **Where the lab runs.** The chain loader refuses non-loopback hosts [V], so lab-staged producers (J05) run on the PC executor until a cloud lab exists.
- **Sales-line DDL.** The v4 `sales_*` tables carry no `product_key` (only `sales_goods_return` does) [D]. A founder-gated DDL change adds it, with Alembic adoption (0104/0105), before J19.
- **Adapter receipts** become `upi.acquisition_call` + `fact_evidence` rows, keeping Keepa tokens, Rainforest credits and cash apart [D].

### C6. Spine job contract
- **One job registry.** Each job declares:
  - inputs (tier view, resolver);
  - outputs (which UPI fields);
  - cadence per tier, plus the discovery lane;
  - budget;
  - lease;
  - kill switch, per job and per site;
  - receipt path;
  - executor: **cloud** (Railway) or **PC** (a worker on the founder PC that claims leases for jobs bound to Drive, local sqlite, Donut/CDP or disk-first claims).
- **One paid-provider budget lease per provider.** Today two mechanisms guard Keepa spend [V]:
  - a **PC file lock**, the `media360_daily` ControlPlane lease (`reports/media360_daily/state.json.lock`), shared by media360_daily, the capture pump and set_prices_keepa;
  - the database lease `app.spine_keepa_lease_event`.

  Keepa jobs stay on the PC executor until the file lock is replaced by a database lease in the managed scheduler.
- **Fencing across projects.** Cross-project writers (J01-J04 on My Scraper, and J05a from the My Scraper Keepa store into DM CRM) cannot check the lease in the same transaction as their write. Cross-project jobs carry a fencing token (lease id + epoch) that the target writer stores and checks on every write; a stale token is refused.
- **Flow:** the existing Spine vocabulary, Receive, Admit, Persist, Schedule, Claim, Execute, Project, Acknowledge [D], plus the rule "a Spine child write must check the scheduler lease" [D].
- **Gate prefixes:** `SPINE-G`, `GOLIVE-G` and `MKT-G`, because "G6" currently means three different things [D].
- **Outcome contract.** Every outcome event is signed and idempotent. It carries:
  - site;
  - enquiry ID;
  - source event ID;
  - order and line identity;
  - `product_key`;
  - payment and refund allocation per line;
  - attribution (channel, UTM, slot, pool).

  The enquiry → quote → order → collected payment → cancellation/refund join is one chain, keyed by the enquiry ID the approved strategy already requires [D]. Payments reconcile against the bank and payment provider (J24). Cross-source duplicates (CRM vs Woo) are removed by source event ID. An end-to-end reconciliation test passes before any learner reads outcomes.

---

## 5. System Components, one by one

Each block covers **today**, the **target** (what it reads and writes in UPI), the **work** (concrete steps), **depends on** and **size** (XS to L). Paths are relative to their repo.

### 5.1 Adapters: Keepa, Rainforest, DataForSEO, Apify, TikHub
- **Today [V]:**
  - The canonical stack is in Scraper-app `packages/connectors/providers/*`. Amazon-B2B consumer glue: `keepa_system.py`, `media360_*`, `enrich_engine.py`.
  - What each takes:
    - Keepa: ASIN, EAN or URL;
    - Rainforest: reduces any input to ASIN;
    - DataForSEO, Apify and TikHub: ASIN, or keyword + market.
  - Outputs go to `public.keepa_static` / `keepa_dynamic` / `keepa_history_observation`, per-market sqlite and Drive.
  - No adapter writes UPI. UPI replays captures offline; `keepa_refetch.py` is the only paid UPI fetch.
- **Target:**
  - Every adapter `Subject` carries `product_key`, resolved by C1 before the paid call.
  - Product subjects land as facts on the product. Keyword and market subjects land in the UPI `keyword` and `market_seller` families and link to products through `web_product_public_link` [D].
  - Each call is an `acquisition_call` with its cost unit.
- **Work:**
  1. Add `product_key` to `Subject` and to receipts.
  2. Turn the `run_prod --refresh` capture-dir contract into a standing "capture to UPI" producer.
  3. Produce `provider_last_refresh` from `upi.fact.recorded` per (product_key, provider). That unblocks the PR 215 switch.
  4. Read tiers from C4.
  5. Add the discovery lane (J06b).
- **Cadence (PR 215, adopted as the Spine schedule), plus discovery:**

| Provider | Max tier | Cadence | Discovery lane | Plan / balance state [D] |
|---|---|---|---|---|
| Keepa | T2 | T0/T1 daily, T2 weekly | T3-unranked and T4: daily rank capture under a token cap (J06b) | plan upgrade pending |
| Rainforest | T1 | T0 daily gap-fill, T1 on entry | — | credit-based |
| DataForSEO | T1 | T0/T1 weekly | keyword discovery per site plan | 12 of 28 endpoints failed in the paid run |
| Apify | T0 | on entry, then monthly | — | hit its $29 monthly cap |
| TikHub | T0 | on entry, then monthly | — | balance exhausted (HTTP 402) |

J07 runs only on providers whose balance and plan have been confirmed topped up.

- **Depends on:** C0, C1, C4, C5, C6. **Size:** M.

### 5.2 FMS (supplier feeds, My Scraper)
- **Today [V]:**
  - Railway `fms-ingest` runs daily at 07:30; Railway `control-plane` serves the FMS API.
  - Product identity is `(mpn, brand)`; EAN and ASIN are attributes. It writes `fms_products`, `fms_vendor_offers` and `fms_daily_products`.
  - The proposed FMS spine (`spine-key-v1`) is off and unapplied.
- **Target:**
  - Each FMS product maps to `product_key`.
  - Sellable offers land as UPI `supplier_offer_obs` / `ent_offer` facts.
  - The lowest landed cost among sellable offers wins; "ITScope does not outrank FMS" [D].
- **Work:**
  1. Add a mapping table, `fms_product_upi(fms_product_id, product_key)`, backfilled by GTIN-14, then (mpn, brand), then bare MPN only when unique. This is a founder-gated ALTER on My Scraper.
  2. Carry `product_key` into `fms_daily_products`.
  3. Decide the FMS spine's fate before it is applied (D-2).
  4. Add `source_group` (it / non_it) and `refresh_tier_policy` to `fms_supplier_feed_sources`.
  5. Fix the Qogita brand-in-key split.
  6. Add a `product_key` filter to the `control-plane` API.
- **Depends on:** C0-C3, C5. **Size:** M.

### 5.3 ITScope API
- **Today [V]:**
  - Railway `itscope-fms` runs hourly and refuses until `ITSCOPE_LIVE=1` and the two probed API facts are accepted in code.
  - The plan is driven by funnel tier:
    - hot `T0` + `envision:ok`: hourly;
    - `T1`: daily;
    - `T2`: weekly;
    - `T3`: every 30 days;
    - a capped T4 discovery lane.
  - Budget: 4,500 usable calls a month [D].
  - It reads `app.product_funnel.ean13` only and merges tiers across markets.
- **Target:**
  - The plan population is `product_key` rows from C4, with an explicit per-market rule (D-4). Identity maps PUID to `product_key`.
  - Offers land per 5.2 as owner-private facts (C3 confidentiality).
- **Work:**
  1. `FUNNEL_SQL` (`itscope_token_plan.py:41`) reads C4.
  2. GTIN-14 per C2.
  3. Resolve FMS candidates through the mapping.
  4. Close GOLIVE-G4/G5, the transport fix and the shared monthly cap [D].
  5. Subscription decision (D-9).
- **Open question:** on 13 Nov the service refused every call, yet the 24 Nov pricing handover says the hourly Envision job uses ITScope offers [D]. Which path is live needs a check (section 13).
- **Depends on:** C0-C4. **Size:** M.

### 5.4 Qogita API
- **Today [V]:**
  - The daily full download (`qogita-fms`, 05:00) is live.
  - The hourly hot refresh (`qogita-fms-hot`, T0 only) is built but not created on Railway, and needs `QOGITA_TIER_LIVE=1`.
  - Envision also runs its own Qogita sync every 2 h as a Windows task.
- **Target:** the same shape as ITScope for the non-IT group, with one Qogita writer instead of two.
- **Work:**
  1. `qogita_tier_plan.py` reads C4.
  2. GTIN-14 per C2.
  3. Wrap `Envision-Qogita-Sync` unchanged as its own job (J03b). It runs every 2 h. Its scope is every EAN the store prices or stocks. It uses the small-order `movLimit=500` price Envision actually pays, with freshness per `SNAPSHOT_MAX_AGE_H` [V]. Merge it into J03 only after one writer reproduces the same small-order prices on the same scope.
  4. A free test download, then the Railway service [D].
- **Depends on:** C1-C4, C6. **Size:** S-M.

### 5.5 Funnel
- **Today [V]:**
  - Builder: `scripts/oneshot/build_product_funnel.py`, config `funnel-tiers-v5-2026-10-21`. Sizes come from `app.funnel_control` (migration 0101 is live), with the JSON as seed [D][V].
  - The signed per-market controls are in `config/funnel_market_controls.signed.json`. This file is untracked: it exists in the founder's working copy (signed 21 Oct), not in git [V].
  - crm-sync skips the write because `FUNNEL_WRITER_DATABASE_URL` is unset (GOLIVE-G6).
- **Target:**
  - The funnel stays the Amazon-dropship tier calculator and runs daily.
  - Its output lands in `app.product_funnel` (with `upi_product_key`) and in UPI A26.03 (`funnel_tier_upi.py`, this session) from the **same** run, so there is one tier truth (D-11).
  - Sites read C4 through their own portfolio scores (R5).
- **Work:**
  1. Set the G6 writer login, with the signed controls document present where the job runs.
  2. Schedule the Keepa rank bridge (J05a). The funnel reads rank only from `app.keepa_market_snapshot`, which `scripts/cloud/import_keepa_store_to_crm.py` fills by hand today (`--apply --yes` plus `KEEPA_BRIDGE_LIVE_ACK`; only `founder_e2e_cycle.py` calls it) [V]. New Keepa data reaches tiers only through this bridge.
  3. Close the Amazon-channel eligibility blockers, each with an owner:
     - eligibility lists, all six markets;
     - missing signed controls in DE, FR and UK;
     - DE compliance.
  4. Land A26.03 as a Spine job after each stored run.
  5. Shrink the 54% unbound share through C1 proposals (41,005 unresolved offers and 12,605 unresolved listings in the v4 loaders [D]).
  6. Add a pack-quantity guard (PackageQuantity / `numberOfItems`) before a tier drives pages or prices: 113 multipack false gains were found [V].
  7. Feedback mode (off today) re-ranks only from Amazon-channel outcomes of the same marketplace; site outcomes feed site scores (J20), never the shared funnel (R5).
  8. Decide what happens to the 135 pages and 38 priced listings built on the 605-row list (D-11).
- **Depends on:** C0, C1, C5. **Size:** S for wiring, M for the identity backlog.

### 5.6 Spine
- **Today [V][D]:**
  - There are three Spine implementations:
    - R1 Amazon-B2B: `apps/crm_web/app/lib/server/spine-*` and `managed-*`, `scripts/spine/*`, migrations 0093-0103;
    - R2 Scraper-app: FMS `spine_*.py`;
    - R3 roadmap: `packages/api_runtime/spine_*`.
  - Stage 1 runs the funnel chain per market per day, but nothing hosts it. Only 2 of its 19 objects hold rows.
  - Open gates:
    - SPINE-G06: empty tick ports, no host;
    - SPINE-G13: no caller of `commitMarketEvaluation`;
    - GOLIVE-G10: scheduler login;
    - GOLIVE-G11: host;
    - GOLIVE-G12: policy row and switches;
    - GOLIVE-G8: ranked-list cutover.
  - Migration 0103 is probably unapplied.
- **Target:**
  - The R1 managed scheduler is the one orchestrator: `app.managed_job_queue`, `managed_job_attempt`, `managed_job_policy`, `app.control_switch`, and leases via `app.managed_reclaim()`.
  - It runs every job in section 6 under C6, with a cloud executor and a PC executor.
  - Admission resolves identity through C1.
- **Work:**
  1. Bridge or replace `app.spine_product_alias` with `upi.identifier_registry` before wiring.
  2. Give the managed tick real ports, one per job type.
  3. Host the cloud executor on Railway next to crm-sync; run the PC executor as a Windows service.
  4. Add a queue UI in the CRM control centre beside the `managed_jobs` kill switch.
  5. Bridge the paid-provider leases (C6).
  6. Pick one Spine (D-1). R2 and R3 become executors or are retired.
  7. Own the serving projection (J27). The existing projector `commitMarketEvaluation → persistEvaluation → projectMarket` (`spine-market-store.ts`, `spine-market-projection.ts`) becomes the single writer of `app.ranked_product` and the funnel projection. This means the GOLIVE-G8 cutover, retiring the legacy writers, and emitting both authoritative receipt types the passport admission requires (the `app.ranked_product` input receipt and the `app.product_funnel` tier receipt) [V].
     - Exit check: one product admitted end to end into the platform passport.
- **Depends on:** C1, C6. **Size:** L. This is the critical path.

### 5.7 LangSmith, Langfuse and agents
- **Today [V]:**
  - The Envision assistant is a LangGraph.js graph with a Redis checkpointer and Qdrant. It keys on the WooCommerce `product_id` plus `gtin14`, and traces go to LangSmith and Langfuse with email, phone and name redaction.
  - The yousell squad graph is a stub. The only other LangGraph is forecasting.
- **Target:**
  - Every agent turn and job carries `exsel.product_key`, `exsel.market`, `exsel.funnel_tier` and `exsel.site` as trace metadata.
  - Agent outcomes (answer accepted, quote requested, basket created) land as UPI events on `product_key`.
  - LangSmith datasets per site are the evaluation set for the learning loop.
- **Work:**
  1. Resolve GTIN-14 to `product_key` at ingest. Re-key the Qdrant points to `product:${product_key}` and index `product_key` and `funnel_tier` [V].
  2. Pass `product_key` through the quote and cart UI actions.
  3. Add the trace tags.
  4. Fix the yousell LangSmith switch: "TRUE" is ignored [D].
  5. Set retention periods and a per-person delete procedure before scaling [D].
- **Depends on:** C1, C3, C4. **Size:** L for the assistant re-key, XS for the tags.

### 5.8 Media360 (content and product pages)
- **Today [V][D]:**
  - Lanes:
    - media to Drive `05_Media/<ASIN>/`, which stays on the PC;
    - stats (Google, Meta Ad Library, YouTube, Trustpilot) into per-market sqlite.
  - Page builder: `theme2exsel_page.py --id ASIN|EAN|SKU`.
  - **135 v2 pages are live on envision-connect.com** (PR 394, batch folders `reports/envision_bestseller_b2b/20261124_t0t2_b1..b16`), selected from the 605-row list.
  - The 302-field page contract was rejected by Codex on 6 Nov.
  - Icecat supplies specs and breadcrumbs.
- **Target:**
  - The page builder takes a Universal ID or `product_key`.
  - Stats and Icecat content land as UPI facts / `content_version`, with licence flags.
  - Media items are evidence only and keep the publishability flags: third-party ratings, ranks and Drive media are non-publishable by founder rule [V].
  - The 302 Media360 fields crosswalk to the 583 UPI fields (start from `docs/upi-v5/R04-crosswalk.md` [V]).
  - "Refused by policy" and "never public" fields are seeded into `upi.web_component_hold`, which ships empty [D].
- **Work:**
  1. A resolver call in `media360_internal.fetch`.
  2. The crosswalk and the hold register.
  3. Back-fill `product_key` for the 135 live pages.
  4. A tier- and site-driven lane schedule through the Spine, on the PC executor where Drive is involved.
  5. Settle the field contract.
- **Depends on:** C0, C1, C4, C5. **Size:** M-L.

### 5.9 SEO, AIO and GEO
- **Today [V][D]:**
  - envision-connect.com runs:
    - `envision-seo.php`: FAQPage, hreflang, sitemap, IndexNow;
    - the theme's `seo.php`: JSON-LD and the AI-crawler robots rules.
  - The offline JSON-LD and Merchant feed generators read CSV and sqlite keyed by ASIN and EAN. No feed is submitted.
  - Exsel Shield blocks AI agents on some routes. Whether that conflicts with the AI-crawler allow-list is unverified.
- **Target:**
  - Feeds, JSON-LD and sitemaps are generated from UPI facts per (product_key, store), carrying GTIN, price, availability, images and the publishability flags.
  - The page, the feed and the agent answer read the same offer row (parity guard C9/C10 [D]).
  - Prices match "to the penny, VAT included" [D].
  - An Offer or price appears only for items with a public price under the site's selling policy (`context_selling_policy`). Login-gated items, such as Envision's trade prices, carry no price in feeds or markup [D].
- **Work:**
  1. A per-site feed producer from UPI.
  2. DataForSEO keyword facts into the UPI `keyword` family.
  3. AI-referral, IndexNow, and Search Console / Bing Webmaster per-URL query, impression and click data back as events, mapped URL -> (product_key, store).
  4. Verify Bing, and add 301s for the 7,439 recategorised URLs [D].
  5. Align the Shield rules with the robots AI allow-list.
- **Depends on:** C0, C1, C4, C5. Ads (5.10) depend on this section, not the other way round. **Size:** M.

### 5.10 Ads
- **Today [V][D]:**
  - There is no ad-account code in any repo.
  - Meta Pixel fires on PageView only.
  - The OpenAI pixel is live but not in the repo, with debug on.
  - Server events go through Stape, unverified.
  - Google conversion tracking has no data source; the £15/day campaign is blocked by billing.
  - The approved plan: a Google Search pilot after MKT-G3 (26 Feb); ChatGPT Ads are held.
- **Target:**
  - Ad spend and results land per (product_key, site, channel):
    - in the `variant_account` family (`ad_channel`, `merchant_item_id`);
    - and in `owned_variant_market` (`ads_plan_version`, `ad_cost_basis`) [V].
    - Both need C0.
  - Candidates come from the site's portfolio score. Spend is capped per site and approved by the founder [D].
- **Admission rules, kept from the approved Envision strategy and roadmap [D]:**
  - one paid experiment at a time;
  - no campaign before MKT-G1 (actual-cost economics, a signed route tax record, outreach rules, the enquiry-to-collected-payment join including refunds, a cash reserve, a frozen maturity rule);
  - every campaign needs an enforceable lifetime cap and a named pause owner;
  - pause the existing £15/day campaign before billing is restored;
  - the purchase event counts only collected payment, not an on-hold bank transfer;
  - cancellation and refund handling is verified before any pilot.
- **Work:**
  1. Fix tracking first: consent, the conversion source, one enquiry ID end to end, purchase = collected payment [D].
  2. A read-only ads-results producer per channel (J15).
  3. J25 proposes candidates (eligible, priced, page and feed in parity); it never spends.
  4. J26 executes campaigns, founder-gated. At first this is a manual operator handoff with an execution receipt (account and item mapping, approved lifetime cap, pause owner); it is automated only after a pilot passes its gate (MKT-G3/G4).
- **Depends on:** C0, offer parity from 5.9 (not the reverse), the outcome contract (C6), MKT-G1. **Size:** M.

### 5.11 Pricing, MOQ and stock (Envision today, every store later)
- **Today [V][D]:**
  - Windows tasks run hourly at :20 for a 38-product scope (36 + the T0 Garmin pages; T0 hourly; T1/T2 daily or weekly by PSS since 25 Nov) and daily at 05:30 for MOQ and holds.
  - Rules: never lose money, never above Amazon, delivery included, £5 handling. EU routes are parked.
  - Keys: Woo `store_id`, SKU, EAN-13.
- **Target:**
  - The pricing scope is the **union** of:
    - the site-eligible (J30) T0-T2 per its portfolio score (J20);
    - **every published or priced listing**, because a live listing never leaves repricing.
  - Cadence: T0 hourly; T1/T2 daily or weekly by PSS (founder 25 Nov [V]).
  - Inputs come from UPI offers and costs. Outputs (price, MOQ, stock, hold reason) land as UPI store facts, then go to Woo.
  - `app.envision_product_pricing` and `app.envision_catalogue_status` gain `product_key` or become views.
- **Work:**
  1. Stamp `product_key` on both tables through `identifier_registry` (`site_sku` / `gtin`).
  2. Derive the scope by the union rule.
  3. Move the tasks under the Spine with leases and one writer per store [D].
  4. Settle the cost basis (D-5).
- **Depends on:** C0, C1, C4-C6. **Size:** M.

### 5.12 Costs, own stock, deals and quotes
- **Today [V]:**
  - Landed and supplier costs arrive through GitHub Actions: `landed-costs-intake-sync` every 15 min and `supplier-cost-sync` on demand.
  - Own stock, deals and quotes flow through crm-sync steps (sales reconcile, quote_line_reconcile, warehouse_goods_in) into `app.deal`, `inventory_lot` and goods-in.
  - The `crm-api` edge function writes `app.inbound_event`.
- **Target:**
  - Costs become owner-private UPI cost facts.
  - Own stock becomes `own_stock_obs`; deals, quotes and orders become `sales_*` with `product_key` per line. "Stock updates" includes our own stock, not only supplier stock.
- **Work:** J18 and J19 in section 6. **Size:** M.

### 5.13 Calc-Link and Size Finder
- **Today [D]:**
  - Event-driven Apps Script keyed by SKU + Line ID.
  - The Size Finder is the only founder tool that already reads UPI (step 2 of its box-size lookup).
- **Target:**
  - It stays an edge app that emits signed events.
  - Tracker orders land as UPI `sales_deal` / `sales_quote` with `product_key` per line.
  - The real supplier price and GP are owner-private facts [I].
- **Work:** a SKU-to-`product_key` lookup via C1, and an outcome export. **Size:** S.

### 5.14 CRM, passports and Customer Search
- **Today [V]:**
  - The Netlify CRM. `/upi` is the only page keyed on a Universal ID; tier reads are gated off.
  - Passports are frozen (`<MK>_<ASIN>`).
  - Customer Search keys on EAN.
- **Target:**
  - Product pages link to `/upi/<universal_id>`.
  - `app.ranked_product` and `passport_source_receipt` carry `upi_product_key`, and passports are re-keyed to (product_key, market).
  - `/upi` is verified against production (UNVERIFIED today: no dated probe receipt exists [V]).
- **Work:**
  1. A crm-sync step that stamps `upi_product_key`.
  2. Turn the tier read on after C4.
  3. Provision reader bridges (C0).
- **Size:** S-M.

### 5.15 Intelligence Chain and forecasting
- **Today [V]:**
  - Amazon-B2B Phase E (Chronos-2, AutoGluon, DoWhy) is shadow only, keyed by (marketplace, asin).
  - yousell Chronos-2 on Modal is keyed by `products.id`.
  - UPI's `ent_forecast_issue` holds no facts.
  - Model authority (TabFM / AutoGluon / Chronos-2 / DoWhy) is unresolved [D].
- **Target:**
  - The series key is (product_key, market).
  - Depth follows the tier: T0 gets E7+E9, T1 gets E7 [V].
  - Forecasts land as `owned_variant_market` facts (needs C0).
  - Economics becomes a UPI derived producer with both VAT conventions [V].
- **Size:** M. Plus decision D-12.

### 5.16 exsel.ai (yousell-admin) product platform
- **Today [V]:**
  - It runs on its own Supabase, keyed by `products.id` (uuid) and `product_canonical_map`.
  - `product_identifiers` has no market column.
  - `product_id` is uuid in some tables and text in others.
- **Target:**
  - `products` and `product_canonical_map` gain `product_key`.
  - `product_identifiers` becomes a view or a write-through over `identifier_registry`.
  - Backend jobs resolve through C1/C3.
- **Also:** put `product_key` on `ai_usage_log` and land per-product AI cost as an owner-private cost fact for the section 7 reward.
- **Size:** L. This is foundational for the exsel.* sites.

### 5.17 P2P passports (Amazon-B2B and roadmap)
- **Today [V]:**
  - Amazon-B2B passports are a frozen export.
  - The roadmap passport refuses production admission because no authoritative funnel receipts are available.
  - Its `canonical_product_id` shares the first two rungs with UPI (GTIN-14, then ASIN + market). The third rung differs: brand_title_hash versus UPI's MPN-brand.
- **Target:**
  - Record `canonical_product_id` in `identifier_registry`.
  - The proxy READ routes return `product_key` and funnel receipts (C3).
- **Size:** M.

### 5.18 Stores, StoreLink, Shield, Consent and WordPress
- **Today [V]:**
  - Universal ID stamps cover 37,936 products:
    - envision-connect.com: 11,213;
    - viralbargains.co.uk: 11,869;
    - exsel.shop: 11,518;
    - envisionconnect.shop: 3,336.
  - The stamps were written by a wrapper outside the repo (`C:/q/upi4/live/sites/upi_storelink.py`).
  - UPI holds 37,711 listing versions from the 12 Nov exports. The listing loader is one-off.
  - Shield 1.2.2 (HMAC human token, spam scoring, AI-agent block) and Consent are deployed per site. The assistant bridge fails closed without Shield.
- **Target:**
  - Every store is an `ent_store` with a `context_store`, and every Woo product is an `ent_listing` linked by `ent_listing_product`.
  - A Spine job re-stamps and re-loads new or changed products daily (J09).
  - `upi_product_key` is written as Woo meta beside the Universal ID.
- **Work:**
  1. Bring StoreLink into the repo.
  2. Make the loader incremental.
  3. Handle barcode-less products (`MPN-` / `ASIN-` IDs).
  4. Keep Shield/Consent versions per site in the store context.
- **Size:** S-M.

### 5.19 Resend and email
- **Today [V]:** the domain is verified for exsel.ai (`noreply@exsel.ai`). Envision uses WooCommerce mail; yousell.online uses Resend SMTP.
- **Target:** alerts carry `product_key` context (tier change, price hold). Outreach waits for the email gate (lawful basis, suppression, SPF/DKIM/DMARC) [D].
- **Size:** XS.

---

## 6. Spine job catalogue (target)

Each job follows C6. "Executor" is cloud or PC. "Phase" is where it moves (section 10).

| Job | Reads | Writes (UPI) | Cadence | Executor | Replaces | Phase |
|---|---|---|---|---|---|---|
| J01 FMS ingest | feeds | offers via the 5.2 mapping | daily 07:30 | cloud | Railway `fms-ingest` | P2 |
| J02 Qogita full | Qogita API | offers | daily 05:00 | cloud | Railway `qogita-fms` | P2 |
| J03 Qogita hot | C4 (non-IT) | offers | hourly, T0 | cloud | `qogita-fms-hot` (not created) | P2 |
| J03b Envision Qogita sync (wrapped unchanged) | every EAN the store prices or stocks | small-order (`movLimit=500`) offers | every 2 h | PC | `Envision-Qogita-Sync` | P2 |
| J04 ITScope | C4 (IT) + live Envision listings | owner-private offers | T0 hourly / T1 daily / T2 weekly / T3 every 30 days | cloud | Railway `itscope-fms` (gated) | P2 |
| J05a Keepa store to CRM rank bridge (cross-project) | Keepa store on My Scraper, read through the bridge's read-only connection [V] | `app.keepa_market_snapshot` (today via the admin login; target: a dedicated bridge writer role, with fencing) | daily, before J05 | cloud | manual `import_keepa_store_to_crm.py --apply` (ACK gate) | P0 |
| J05 Funnel build + A26.03 | `app.keepa_market_snapshot` (J05a), `v_fms_sellable_offers`, `app.funnel_control`, signed controls | `app.product_funnel` + A26.03 tier, rank, reason, provenance, plus `production_eligible`, blockers, assessed offer identity and run id (change-only after the baseline) | daily per market | build: cloud; A26.03 lab stage: PC until a cloud lab exists | crm-sync step (skipped, G6) | P0 |
| J06 Keepa refresh | C4 | Keepa store + UPI Keepa facts | T0/T1 daily, T2 weekly | PC until the Keepa lease is a database lease | Windows Keepa scheduler, Media360 | P2 |
| J06b Rank discovery | T3-unranked, T4 | Keepa store + UPI Keepa facts (reaches tiers through J05a) | daily, capped tokens | PC, as J06 | none (new lane) | P2 |
| J07 Rainforest / DataForSEO / Apify / TikHub | C4 | facts + keyword family | per the 5.1 table | cloud | off | P2 |
| J08 Identity resolution | finder, proposals | registry, decisions | daily | cloud | manual `resolve_keepa_identity.py` | P1 |
| J09 Store sync (StoreLink + listings) | Woo REST | listings, stamps | daily | cloud | one-off | P1 |
| J30 Site eligibility | site market compliance, supply/brand authorization for the channel, selling policy, pack-quantity guard, price check, offer freshness | `site_eligible(product_key, store)` + blockers | daily + on input change | cloud | none | P3, before J10/J23 |
| J20 Site portfolio score | C4 tier + eligibility, owner-private margin, demand, supply, freshness facts | per-site score fact (Envision: PSS = 30×tier + 25×margin + 20×demand + 15×supply + 10×freshness, uncalibrated [D]) | daily | cloud | none (formula only) | P3, before J10 |
| J10 Pricing / MOQ / stock per store | J20 scope ∪ live listings, J30 site eligibility, offers, costs, its own hourly Amazon-price refresh (set_prices_keepa, own token cap, shared Keepa budget lease) | store facts, then Woo | T0 hourly; T1/T2 daily or weekly by PSS (founder 25 Nov); live listings outside T0-T2 at least daily | PC now, cloud later | Windows tasks | P3 |
| J11 Media360 lanes | C4, site scope | content facts + evidence | by tier | PC (Drive) | Windows `Media360Daily` | P4 |
| J12 Page and feed build per site | facts, holds, J30 site eligibility (no Offer or feed item for a non-eligible product) | pages, feeds, JSON-LD | on change + daily | cloud | manual batches | P4 |
| J13 Assistant ingest per site | listings, facts | Qdrant keyed by product_key | nightly 02:30 | cloud | Railway ingest cron | P3 |
| J14 Forecasts | series by product_key | forecast facts | daily, by tier | cloud / PC | PC venvs, Modal | P5 |
| J15 Outcome intake | Woo orders, ads, traces, Search Console / Bing Webmaster per-URL data (CRM deals and quotes come from J19 only) | Woo `sales_*`, ad facts, events | hourly | cloud | none | P5 |
| J16 Learning update | outcomes (after the reconciliation test), J29 exposure events, facts | per-site score posteriors (J20), placement posteriors, pricing log; funnel feedback only from Amazon-channel outcomes of the same marketplace | daily / weekly | cloud | `pricing_learning` (shadow) | P5 |
| J17 Backups and freshness | — | receipts | daily | cloud | yousell backup (covers exsel.ai only [I]) | P0 |
| J18 Landed and supplier cost intake | cost sheets / CSV; DHL quote sheet and Size Finder boxes | owner-private cost facts, incl. delivery cost per (product_key, store, route) | every 15 min | cloud | GitHub `landed-costs-intake-sync`, `supplier-cost-sync` | P1 |
| J19 Own stock, deals, quotes (the only writer of these) | CRM, goods-in, inbound events | `own_stock_obs`, `sales_*` per line (needs the sales-line DDL in C5) | hourly | cloud | crm-sync steps, `crm-api` | P1 |
| J21 Capture pump (5,300 sealed ASINs) | Keepa | capture receipts only (ACK and `--contract-check` kept) | Mon + Thu | PC | `ExselCapturePump_Mon/Thu` | P2 |
| J21b History landing | J21 receipts | `public.keepa_history_observation`, deduplicated, then UPI series facts that J14 reads | after each J21 | PC | separate manual landing step | P2 |
| J23 Withdrawal guard (dead-man) | offer expiry, freshness, eligibility | holds, offer suppression, ad pauses + receipts | hourly, independent | cloud | none | P3 |
| J24 Payment reconciliation and dedup | bank / payment provider, Woo, CRM | reconciled `sales_*` payment and refund allocations | daily | cloud | none (manual today) | P5 |
| J25 Ad candidates | J20 scores, eligibility, parity | proposals only | weekly | cloud | none | P5 |
| J26 Campaign execution (founder-gated) | approved proposals | campaign changes + execution receipt | on approval | manual operator first | none | P5 |
| J27 Serving projection | funnel evaluation | `app.ranked_product`, funnel projection, both passport receipts | daily per market | cloud | legacy ranked writers (none scheduled) | P2 |
| J28 Merchandising placement (EDMC) | J20 scores, eligibility | versioned placement manifests and slot/offer seams with a fallback | daily | cloud | none (contract proposed) | P4 |
| J29 Exposure events | page, slot and pool events | signed impression / click / quote / order events per site, edition, slot, pool | continuous | cloud | none | P4 |
| J22 Remaining syncs, wrapped unchanged | as today | as today | as today | as today | `ExselCRM-EngineBuild-Dispatcher` (every minute), Keepa Sheets and manual-upload watchers, crm-sync sheet-mirror / data-hub / notification steps, `cloud_sheets_offload` cron, Customer Search `alert-retry` (*/5) | P2 |

---

## 7. Self-learning, self-rewarding loop

**Reward:** realised contribution per product, per site, per period, in one reporting currency at the dated FX rate:
- revenue net of output VAT, by the site's own VAT registration and scheme, bound to its `ent_legal_entity`:
  - Envision UK: 8% flat rate on VAT-inclusive turnover (`scripts/t2x_envision/pricing_engine.py`) [V];
  - Envision NL: standard VAT;
  - Amazon-dropship channels: the per-market Dropship Settings rule (UK inclusive /6, others face value) [V];
- minus landed cost, including import VAT and duty where they cannot be reclaimed;
- minus marketplace and payment fees (2% payment fee) and the 4% reserve [D];
- minus delivery and handling;
- minus returns and refunds;
- minus bad debt on net terms;
- minus ad spend;
- minus automation costs attributable to the product and site: paid data calls (Keepa tokens, Rainforest credits, DataForSEO, Apify, TikHub), AI inference and embeddings, content generation;
- shared costs spread by a written allocation rule (for example, share of calls or tokens), never double-counted;
- the 4% reserve: released against realised returns and losses at period end, not deducted twice.

"An on-hold bank transfer is not a sale" [D].

**Signals** are UPI facts keyed by `product_key` and site:
- enquiries, quotes, orders, payments, refunds and returns (v4 `sales_*`, which needs `product_key` on each line [D]);
- own stock;
- ad clicks and spend;
- AI-referral visits;
- organic search impressions and clicks per URL;
- assistant outcomes;
- price changes and their effect (the pricing learning log [D]).

**Learners.** Existing code comes first:
- Per-site portfolio scores (J20) learn from that site's own outcomes. The Envision PSS is calibrated against realised contribution in P5.
- Funnel feedback mode (`funnel_feedback`, off today [V]) re-ranks only from Amazon-channel outcomes of the same marketplace, so learning is never shared across sites (R5).
- Page placement uses EDMC's Beta prior/posterior [D]. It updates only from J29 exposure events on J28 manifests; the exploration share is served through J28.
- The demand (Lerner) price stays shadow until it beats the live rule on held-out weeks [D].
- Forecasts choose refresh depth.
- LangSmith datasets score assistant answers.

**Guardrails:**
- Every learner runs in shadow first, with a written promotion rule.
- Each site holds a **fixed exploration share**, so new products with no outcomes still get exposure.
- Every money action stays inside founder-approved caps.
- Every Spine job has a kill switch, and each site has one in `app.control_switch`.
- No unsupported claims; structured data matches the page [D].

**Self-rewarding** means the reward raises a product's priority within its site, inside the caps: portfolio rank, refresh cadence, content depth and ad candidacy. A falling reward lowers it. Nothing spends or publishes beyond the caps without founder approval [I].

---

## 8. System Infrastructure map

| Infrastructure | What runs there today | Role in the target |
|---|---|---|
| Supabase DM CRM `xatuihgeerszhybqlzyn` | `upi.*` (177 tables), `app.*` CRM, funnel, Spine tables | **the hub**: UPI, funnel, Spine queue |
| Supabase My Scraper `pspnuohejsbcavdtardv` | `fms_*`, `itscope_*`, Qogita events, scraper; the Keepa store `public.keepa_static`/`keepa_dynamic` and ledger tables (the rank bridge reads them through its My Scraper connection [V]) | supplier offers; FMS mapping (C3); Keepa store feeding J05a |
| Supabase `gqrwienipczrejscqdhk` | exsel.ai app, forecasting, AI cost log | exsel.* product platform, re-keyed (5.16) |
| Supabase Edge Functions | `crm-api`, `qogita-webhook`, `sheet-supplier-lookup`, `p2p_intelligence_land` [V] | ingress points: resolve via C1 before writing |
| Netlify | `exsel-admin` (exsel.ai, admin.exsel.ai), the CRM (`it-sales-crm-control-room`), Customer Search, `myscraper` | front ends only |
| Railway | crm-sync, offload, `fms-ingest`, `control-plane`, `qogita-fms`, `itscope-fms`, `exsel-backend`, `exsel-scraper`, `chronos2-cpu`, `pod-engine`, provider proxy, `envision-assistant`, `unified-api`, `exsel-composite` (host 404), `exsel-langfuse` (empty) | Spine cloud executor and job hosts |
| Modal | yousell Chronos-2 crons | forecasting executor (J14) |
| Hostinger + WordPress + WooCommerce | theme2exsel on envision-connect.com (host INFERRED Hostinger); Elementor/Woo on envisionconnect.shop, exsel.shop / shop.exsel.ai, yousell.online, sellontiktok.co.uk, fairfields sites | storefronts; each is a UPI store (5.18) |
| Google Workspace | Sheets (MOQ, Daily FMS, Media360 ledger, TikTok sheet, Calc-Link/FIN), Drive `05_Media`, Apps Script web apps (DHL quote) [V][D] | edge apps that emit events; Drive stays local (PC executor) |
| Resend | exsel.ai mail | mail per site after the email gate |
| LangSmith / Langfuse | assistant and yousell traces | trace tags + evaluation datasets (5.7) |
| Redis / Qdrant / Upstash | assistant state and search; BullMQ | per-site indexes keyed by `product_key` |
| Cloudflare Pages / R2 / Access | internal forecast dashboard shell [V] | unchanged |
| Hugging Face Space | TabFM runtime [V] | per model-authority decision D-12 |
| Stape | server-side ad events [D] | outcome intake source (J15) |
| AI providers (Groq, Voyage AI; four US providers incl. Langfuse and LangSmith) [D] | assistant inference and embeddings | per-site budget; data agreements and retention (5.7) |
| Icecat | spec and breadcrumb content [D] | content facts with licence flag (5.8) |
| Windows tasks (founder PC) | Media360, Keepa scheduler, Envision pricing/MOQ, Qogita sync, capture pump, engine dispatcher, watchers | wrapped as PC-executor Spine jobs or moved to cloud (R4) |
| GitHub Actions | CI; Amazon-B2B cron `landed-costs-intake-sync`; yousell crons (AI QA hourly, backup 06:00, competitor pricing weekly, cost audit monthly) | J18 replaces the cost cron; backups extended (J17) |
| DNS | exsel.ai at Spaceship; yousell.online at Hostinger | unchanged |

**Infrastructure and security risks found:**
- **Hostinger [D] (read-only audit of 10 Oct):** two plans with expiry dates that have passed.
  - Cloud Professional (30 Oct): envisionconnect.shop, yousell.online, shop.exsel.ai, sellontiktok.co.uk, dev.fairfields.shop, sellonamazon.uk and others.
  - Cloud Enterprise (14 Nov): digital-mindset.co and the fairfields temp domain.
  - Hosting for envision-connect.com and viralbargains.co.uk is not confirmed.
  - Every site's status needs a live check.
- **sellontiktok.co.uk [D] (same audit):** does not resolve and shows 33 WordPress vulnerabilities.
- **UPI production [D]:** the chain was applied on 24 Nov without Codex QA. There is no file-level backup (pg_dump 16 against server 17). Producers run as the admin login.
- **Credentials [V][D]:**
  - Scraper-app `DEPLOY.md` (tracked) holds a My Scraper database password;
  - the roadmap `.runtime-env-sources/` holds DSN copies;
  - `C:/Users/PC/FMS` holds credential files;
  - the DM CRM password and the keys pasted on 14 Nov still need rotation.

---

## 9. The ten websites

| Site | Offering | Target market(s) | Legal entity / VAT | What the evidence says | In UPI today | Target |
|---|---|---|---|---|---|---|
| envision-connect.com | goods (B2B IT) | UK online; NL by quotation | Envision Connect BV (NL); UK flat-rate scheme in the engine [D][V] | UK B2B trade IT hardware; theme2exsel; assistant live; UK pricing live; 135 v2 pages live [D][V] | 11,213 stamped; nothing keyed on UPI | **reference site: P3** |
| envisionconnect.shop | goods (quote-only) | UK [I] | same company identity [D] | second live store, about 3,400 quote-only products incl. non-IT; founder to decide its role by 18 Dec [D] | 3,336 stamped | per founder decision |
| exsel.shop | goods | UK | unknown; strategy: ideally a separate company from the US funnel [V] | UK trade catalogue (IT, office, beauty, health) on Elementor/Woo [V] | 11,518 stamped | P6 |
| shop.exsel.ai | goods + accounts | UK [I] | unknown | exsel.ai's account and entitlement shop (`EXSEL_SHOP_ACCOUNT_URL`); redirects to exsel.shop [V] | via exsel.shop | P6 with exsel.ai |
| viralbargains.co.uk | goods | UK [I] | unknown | Woo site and Exsel Shield target in Amazon-B2B (58 mentions, 12 in code); no business plan found [V] | 11,869 stamped | business plan pending |
| exsel.ai | services + platform | unknown - business plan | unknown | brand, admin and app (Netlify); products marketplace + Product-to-Profit Passport [V] | no | platform re-key (5.16) |
| yousell.online | services | UK | unknown | UK TikTok Shop set-up service on WordPress [V] | no | services track |
| sellontiktok.co.uk | services | UK | unknown | does not resolve; the strategy says retire it [D] | no | founder decision (D-8) |
| exsel.io | unknown | unknown - business plan | unknown | named only in one scraped page [V] | no | business plan pending |
| exsel.trade | unknown | unknown - business plan | unknown | named in the ecosystem and as a Shield target [V] | no | business plan pending |
| fairfields.shop (not in your list) | goods | UK | unknown | UK B2B storefront prototypes, about 1,125 mentions [V] | no | founder to confirm scope |

**Two onboarding tracks (P6).** Each runs per site, after its business plan is approved.

- **Goods sites:**
  1. Business plan: target market(s), legal entity and VAT scheme, buyers, portfolio rule, money rule, caps.
  2. Map site ↔ workspace ↔ `access_scope` ↔ `ent_store` (C1).
  3. StoreLink stamp and listing load (J09).
  4. Portfolio = the site's own score, with C4 tier as one input. NL has no tier source until an NL engine exists.
  5. Pricing (J10).
  6. Pages and feeds (J12).
  7. Assistant index (J13), if planned.
  8. Outcome intake (J15) under the outcome contract (C6).
  9. Withdrawal guard (J23) on.
  10. **First-sale acceptance**, with a named owner per step:
      - checkout and payment collection;
      - tax and VAT on the invoice;
      - delivery or fulfilment (manual until automated, said so explicitly);
      - cancellation and refund;
      - the sale reconciled in UPI (J24);
      - onboarding passes only after one reconciled first sale.
  11. Ads only after MKT-G1-style gates pass and caps are set (5.10).
- **Services sites (yousell.online, exsel.ai, the theme2exsel services edition):**
  - offerings and plans live in UPI owned-plan contexts (`ent_owned_plan`) until decision D-13 picks a dedicated offering family, per C5 "Offering data (goods/services/plans)" [D];
  - a named owner provisions and delivers each service; this stays manual until automated;
  - outcomes land under the outcome contract;
  - first-sale acceptance: payment collected, service delivered, cancellation/refund tested, reconciled in UPI;
  - there is no supplier, pricing or funnel step.

---

## 10. Phased roadmap

| Phase | Goal | Contents | Exit check |
|---|---|---|---|
| **P0 Foundations** | one truth, safe to build on | C0-C6 contracts accepted (the full Spine hosting comes in P2; until then P0 jobs J05a, J05 and J17 run **manually on the PC with receipts**, then cut over to scheduled runs in P2); D-11 tier source of record; G6 writer login with the signed controls present; J05a rank bridge; J05 (A26.03 from the stored run, change-only after the baseline); Amazon-channel eligibility blockers with owners (eligibility lists ×6, missing signed controls DE/FR/UK, DE compliance); pack-quantity guard; J17 version-matched backup of `upi`/`app`; retroactive QA of the 24 Nov apply; credential rotation; Hostinger live check | typed test fact admitted per family; resolver tests; cross-project read probe; a dummy job leased and receipted; backup receipt; multipack rows flagged. **Amazon-channel milestone** (parallel track, owners as listed; gates only Amazon-channel actions, not P1-P6): `production_eligible_total` > 0 in a stored run |
| **P1 Identity everywhere** | every component carries `product_key` | 5.2 mapping, 5.3/5.4 readers, funnel `upi_product_key`, CRM stamp, assistant resolve at ingest, StoreLink in repo (J09), J08, J18; sales-line `product_key` DDL then J19; exsel.ai columns; v4 serving views repointed and Alembic 0104/0105 adopting `upi` before `inventory.master_product` is retired | grep gate: no consumer resolves identity on its own |
| **P2 Spine runs it** | one orchestrator | 5.6 steps; P0 manual jobs cut over to schedules; J27 projection (exit: one passport admitted); J01-J07, J06b, J21, J21b and J22 moved or wrapped one at a time; paid-provider leases bridged; fencing tokens for cross-project writers; PC executor live; J06b exit: `costed_matched` rises per market | every job on the queue; each Windows task either moved or wrapped as a PC job, green for 7 days, none deleted while PC-bound |
| **P3 Envision on UPI** | reference site | J30 site eligibility with the founder-approved baseline for live listings, J20 (Envision PSS), J23 withdrawal guard (7 days shadow first), then J10 with the union scope, J13; prices/MOQ/stock as facts; 231 missing listings loaded; 135 pages back-filled with `product_key` | Envision report: every listing has `product_key`; every price traceable to facts |
| **P4 Content and search** | pages, feeds, SEO/AIO/GEO from UPI | J11, J12, J28 placement, J29 exposure events, Media360 crosswalk, hold register, keyword family, Shield/robots alignment | page = feed = agent answer parity |
| **P5 Outcome loop** | self-learning, self-rewarding | outcome contract and its reconciliation test; J24; J14, J15, J16; J25 and J26 (ads, founder-gated); reward per section 7; PSS calibrated against realised contribution; learners in shadow; exploration share | weekly contribution per product per site |
| **P6 New sites** | the other sites | goods or services track (section 9), one site at a time | each site passes its track's checks |

---

## 11. Decisions for the founder

| # | Decision | Recommendation |
|---|---|---|
| D-1 | Which Spine is the orchestrator: R1 Amazon-B2B, R2 FMS or R3 roadmap? | R1 (owns the funnel projection and the scheduler tables) |
| D-2 | Fate of the rival identities: FMS spine, roadmap and yousell `canonical_product_id`, `inventory.master_product` | All become registry kinds or caches. Retire `inventory.master_product` only after the v4 serving views are repointed, its writers moved, its 4 FKs and 3 dependent views handled and its 2,779 orphan rows resolved [D] |
| D-3 | Hourly price/stock: full lab-stage contract, or a vetted direct path? | Direct path with the same checks; staged daily |
| D-4 | Per-market tier merge for supplier refresh | Best tier across the markets each site sells in |
| D-5 | Cost basis: ×F_EU in the live engine vs "actual supplier price" in the approved strategy | Actual supplier price everywhere; ×F_EU only as Calc-Link's placeholder real cost until the actual supplier price is typed, with GP flags on a placeholder marked provisional |
| D-6 | NL selling model: quotation only vs NL prices on 28 products | One statement, encoded as a store policy |
| D-7 | Business plans for the other sites | Goods or services track (section 9) |
| D-8 | envisionconnect.shop role (due 18 Dec); sellontiktok.co.uk retirement | Founder |
| D-9 | ITScope subscription; trial data purge if not converted | After the local trial evaluation |
| D-10 | Ad spend caps per site | The approved Envision money rule as the model |
| D-11 | **Tier source of record:** 11 Oct stored run vs 25 Nov run vs the 605-row workbook; what happens to the 135 pages and 38 priced listings built on the workbook | Daily stored runs (after G6) are the source of record; A26.03 lands from those; the workbook pages are re-scored and kept only if they pass the site score and the pack-quantity guard |
| D-12 | Model authority: TabFM, AutoGluon, Chronos-2, DoWhy | Founder, from the Intelligence Chain evidence |
| D-13 | Services offering model in UPI: owned plans vs a dedicated offering family | Start on `ent_owned_plan`; add a family only when a services site needs per-offering facts |

---

## 12. Contradictions found between documents

| Topic | One says | Another says | Resolution in this map |
|---|---|---|---|
| UPI production | header: "above v4 not applied" | section 10: applied 24 Nov 17:38 UTC | applied [V] |
| Tier source | stored funnel 11 Oct | 25 Nov run; 605-row workbook used for live pages | D-11 |
| On-site assistant | 25 Oct handoff: "no on-site assistant" | live for all visitors since 17 Nov | live [D] |
| Guest enquiry | strategy: needs sign-in | live probe 24 Nov: open | live re-check needed |
| ×F_EU | pricing engine | approved strategy | D-5 |
| NL model | quotation only | NL prices on 28 products | D-6 |
| "G" gates | Spine audit G01-G15 | go-live G4-G12; marketing G0-G4 | prefixes (C6) |
| ITScope live | 13 Nov: refuses calls | 24 Nov: pricing uses ITScope offers | live check needed |
| Keepa freshness | store last fetched 10 Nov | pricing refreshes Keepa hourly | J06 owns the tier refresh; J10 keeps its hourly Amazon-price lane; both under one Keepa budget lease |
| Product master | component contract targets `inventory.master_product` | UPI plans to replace it | D-2 |
| Tier-driven refresh | PR 215 caps providers at T0-T2 | ~99.8% of costed rows are T3-unranked | discovery lane J06b + rank bridge J05a |
| Meta Pixel consent | "no consent gate by founder choice" (11 Nov) | "waits for marketing consent" under Exsel Consent (since 14 Nov) | live check |
| Reviews | "switched off under the no-reviews rule" | "ask for honest reviews after verified delivery" | founder ruling; recommended: collect, do not show |

---

## 13. Not verified (live checks needed)

- Registration and last run of every Windows task and Railway service, including `ITSCOPE_LIVE`, `QOGITA_TIER_LIVE` and the `*_LIVE_ACK` values.
- Which path supplies the ITScope offers the Envision pricing job uses.
- Live Alembic head (is 0103 applied?), and row counts of `app.product_funnel`, `ranked_product` and the `envision_*` tables.
- Whether the Hostinger plans were renewed and which sites are up; who hosts envision-connect.com and viralbargains.co.uk.
- Whether Media360 daily is still locked out.
- The `/upi` page against production: no dated probe receipt yet.
- Exsel Shield AI-agent rules against the robots.txt AI-crawler allow-list.
- Whether the yousell backup workflow covers anything beyond `gqrwienipczrejscqdhk` [I].
- The A26.03 landing: the stage, dry run and commit receipts are pending. The signed-controls rerun matched the staged source on every landed column.
- Whether `run_prod` closes only changed facts on a repeat tier landing (C5 change-only rule).

## 14. Sources

- Packets:
  - `S:/q/integration-map/packets/A-documents.md` (9 documents, SHA-256 listed);
  - `B-amazon-b2b.md` (Amazon-B2B at `3c89c5b7`);
  - `C-fms-yousell-infra.md` (Scraper-app `origin/main` 8d18b86, yousell-admin `origin/main` 0b906dd1, roadmap c7ee7d8).
- QA rounds: `S:/q/integration-map/qa/codex/round*/` (card, verdict).
- Founder documents: the nine files listed in packet A section 0.
- Production facts: this session's receipts under `S:/q/upi-prod-runs/` and `S:/q/upi-tiers/`.
- PR 394 (`3b01a423`): 135 Media360 v2 pages and the 38-product pricing scope.
