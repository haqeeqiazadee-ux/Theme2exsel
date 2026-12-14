# Packet A - Document evidence for the UPI / Funnel Integration Map

Built 2026-11-25 by a read-only Claude lane. Nine source documents were converted to text locally (HTML tags stripped with a
Python snippet; the PDF read page by page with pypdf) and read in full. Nothing was sent off this PC; no source file was changed.

Conventions used throughout:
- Exact quotes of paths, table names, PR numbers and dates are copied from the documents.
- **INFERRED** marks a statement that is my reading, not a statement made by the document.
- **CHECKED-ON-DISK** marks the one place where I looked at a file outside the nine documents (config/funnel_tiers.json), to resolve a question the documents raise.
- Not copied, by instruction: ITScope prices or subscription cost, distributor names, keys, passwords, connection strings, customer names.

## 0. Source register

| # | Document | Path | File date (mtime) | SHA-256 (first 16) |
|---|---|---|---|---|
| A1 | Funnel Platform and Automated Spine - Claude disk-evidence QA handoff (PDF, 33 pages) | C:/Users/PC/Projects/amazon-dropship-scoring/output/pdf/Funnel-Platform-Spine-Claude-QA-Handoff-2026-10-25.pdf | doc dated 25 Oct 2026 | 0edc7f127b0c3655 |
| A2 | Provider adapter architecture | C:/Users/PC/Downloads/New folder/architecture.html | 2026-10-22 21:50 | 35c25b238441c014 |
| A3 | Product Page Structure v2 | C:/Users/PC/Downloads/product_page_structure_v2.html | 2026-11-08 18:27 | 9f2dec12918294f5 |
| A4 | Pricing Session Handover (Envision) | C:/Users/PC/Documents/Envision_Pricing_Session_Handover_20261124.html | 2026-11-24 16:48 | 4504ef79450d343b |
| A5 | Envision Connect Growth Strategy v3 (approved) | C:/Users/PC/Projects/amazon-dropship-scoring/reports/marketing/Envision_Connect_Growth_Strategy_approved_20261124.html | doc dated 24 Nov 2026 | c14fb9c5548c345c |
| A6 | Envision Connect Launch Roadmap v3 | C:/Users/PC/Downloads/Envision Connect Launch Roadmap.html | 2026-11-25 10:11 | 101dbbf9e762041b |
| A7 | Calc Link Handover | C:/Users/PC/Downloads/Calc-Link-Handover-2026-11-25.html | 2026-11-25 13:25 | 6833d54f5a18a9e0 |
| A8 | Session summary 29 Oct - 17 Nov 2026 (Claude Code session 106090e9) | C:/Users/PC/Projects/amazon-dropship-scoring/reports/session_summaries/2026-11-25_session_106090e9/SESSION_SUMMARY.html | written 25 Nov 2026 | adf9fca09a104701 |
| A9 | UPI Database: final handover | S:/q/integration-map/upi-database-handover.html | 2026-11-25 21:01 (doc header 24 Nov 2026) | e46e3790b8ecb6b3 |

---

## A1. Funnel Platform and Automated Spine - Claude disk-evidence QA handoff (25 Oct 2026)

### A1.1 What it is
- Title: "EXSEL PLATFORM / CLAUDE REVIEW PACKET - Funnel Platform and Automated Spine - Claude disk-evidence QA handoff".
- Date / ID: 25 October 2026, `CODEX-FUNNEL-CLAUDE-QA-PDF-20261025`. 33 pages.
- Author: prepared by Codex (Codex "retains independent final QA and acceptance authority"; the prompt structural validator PASS 100% is recorded on p.32).
- Status: **handoff / review request, not an audit**. Banner: "REVIEW REQUIRED - NO NEW CLAUDE AUDIT OR PRODUCTION SIGN-OFF" and "QA HANDOFF - SUBSTANTIVE CLAUDE REVIEW PENDING". It records that an earlier cross-session request produced no report and a direct Claude worker failed with HTTP 429 "out of usage credits" for model `claude-fable-5-1`.
- Scope: produce a corrected system document mapped to the five-page `R1/output/pdf/Updated-Funnel-Guide-2026-10-25.pdf`: every Funnel tier, AutoGluon / TabFM / DoWhy roles, the physical data matrix, the five Scraper adapters, EDMC (Exsel Dynamic-Merchandising-Connector), Theme2Exsel, WooCommerce, feedback, and the Automated Spine. Authorisation is "QA, documentation and diagrams" only.

### A1.2 Roots and source map (p.4, p.22)
| Root | Path |
|---|---|
| R1 consumer / Funnel repo | C:/Users/PC/Projects/amazon-dropship-scoring |
| R2 Scraper physical root | E:/Scraper-app-verified_MIGRATED (maintained path C:/Users/PC/Scraper-app-verified) |
| R3 platform runtime | E:/unified-agentic-ai-platform-roadmap |
| Adapter-session candidate | C:/Users/PC/.codex/worktrees/five-provider-matrix/amazon-dropship-scoring |
| Funnel implementation docs | R1/docs/PRODUCT_FUNNEL_PLAN.md; docs/FUNNEL_ADMIN_CONTROLS.md; docs/ROADMAP_P2P_FUNNEL_FINAL_2026-10-05.md |
| Historical Funnel packet | R1/qa/funnel-repair/20261025T1023Z/ |
| Historical Spine packet | C:/q/spine-audit-20261024T140952Z-adfa72/ |
| Adapter brief | C:/Users/PC/Downloads/Fable5-Five-Lane-Adapter-Script-Refresh-20261024.md |
| Component contract | R1/research/merchandising/Exsel-Platform-Component-Contract-2026-10-25.md ("proposed contract v1.0 (no code yet)", t2x-edmc/1.0) |
| Missing at preparation | R1/research/merchandising/S9-S17-Execution-Pack-2026-10-25.md ("absent at this exact path") |
| Protected, do not touch | C:/q/funnel-repair/20261025T1023Z/runtime_tmp/funnel_inv_live_y3_dtied |

It notes `graphify-out/wiki/index.md` was absent and a graphify invocation failed ("uv trampoline failed to canonicalize script path").

### A1.3 Components named and what the doc says they do
| Component | What A1 says | Identifier it uses |
|---|---|---|
| Funnel (T0-T4) | Identity/offer -> economics -> ranking; T0/T1/T2 widths per market; T3 = failed or missing evidence AND qualified overflow beyond tier capacity; T4 = unmatched supplier identity (not "matched but no price"). Production eligibility (`production_eligible`) and shadow veto are separate from tier. | "Product/GTIN/ASIN x marketplace; match and pack provenance" (matrix family, p.9) |
| Funnel tier widths (p.5) | DE 10/50/400 (460), ES 10/20/200 (230), FR 10/100/400 (510), IT 10/60/250 (320), UK 10/50/500 (560), US 5/10/20 (35). Strict unit-gain floors EUR 1.65 (DE/ES/FR/IT), GBP 1.55 (UK), USD 1.70 (US). | per market |
| Funnel money rules | Strict unit-gain comparisons; runtime control precedence; recorded signed-control allowances returns 7%, ads 8%, min margin 10% "in separate marketplace blocks" (historical, "do not authorize new shared defaults"); FR unsigned-fee reason; UK VAT deduction (sell - cogs - ship) / 6; DE/FR/ES/IT/US face value; NL config "not proof of a built NL engine". Pack: UnitValue is not pack quantity; use PackageQuantity or `static.numberOfItems`. | per market |
| Five adapters (Keepa, Apify, TikHub, DataForSEO, Rainforest) | "current adapter to verify"; other Codex session owns their code; FULL_MATRIX vs FIELD_SUBSET (`AdapterRequest(fields=[...], mode='REQUESTED_ONLY')`); reject unsupported names before paid dispatch; Keepa tokens, Rainforest credits and USD kept distinct. | canonical field IDs; subject_type/id; marketplace |
| Seven commands (p.8) | /keepa-load = scripts/keepa/add_keepa_country.py + ledger_columns.json (export import); /keepa = scripts/oneshot/keepa_system.py; /media360 = scripts/oneshot/media360_full.py (reconcile with legacy media360_system.py); /media360-internal = scripts/oneshot/media360_internal.py (held data only, no live fallback); /ecosystem-report (launcher not established); /db-map = scripts/oneshot/db_schema_map.py (read-only); /intelligence-chain-full-qa (run_full_qa.py). | ASIN / identifier resolution (keepa) |
| Physical data matrix / ExselDataMatrix (R3) | Must be a field-level catalogue: canonical_field_id, provider, command, subject, marketplace, workspace scope, wire path, type, unit, null semantics, observed_at/as_of/expiry, raw receipt hash, transform, persistence target and key, feature version, consumers. Legacy donor validation in R3. | canonical_field_id; subject_type/id |
| Document-declared targets (p.9) | `inventory.master_product`, `keepa_static` / `keepa_dynamic`, "FMS supplier offers", `app.intelligence_forecasts`, `app.ranked_product` - "document-declared targets until current code/schema evidence confirms them". | - |
| TabFM | "Sole merit scorer in proposed component contract" under a reported founder lock; Claude must prove entry point, score fields, ranking writer. | - |
| Chronos-2 / AutoGluon | Forecast role in proposed contract, into `app.intelligence_forecasts`. "Do not demote AutoGluon to an auxiliary/challenger/shadow role". | product x market x cutoff x feature/model version |
| DoWhy | "Requested by founder; absent from this component contract's model map"; actual code and causal authority to establish. | treatment/comparison x outcome window |
| Keepa prior | "Reported 60/40 prior override retired; raw Keepa must not become EDMC merit ranking". | - |
| EDMC | Qualified-product placement: site / slot / time; Beta prior/posterior placement learning; must not write `app.ranked_product.score` nor reinterpret a veto as penalty. | site_id, slot_id, pool_version, edition |
| Theme2Exsel | Contract rendering and presentation refusal; seams `theme2exsel_slot_items`, `theme2exsel_pdp_blocks` (menu_order rank join, slot tags), `theme2exsel_destination_offer`. | product + offer rows; workspace_id |
| WooCommerce | Cart / checkout / orders. | order line (INFERRED: WooCommerce order/product ids) |
| CRM control plane | Owns switches, tenant credentials and signed outcome intake. | workspace_id |
| Contract tenancy | "every merch.* and catalogue.* row carries workspace_id, sites bind to one workspace". | workspace_id, site_id |
| C1-C10 seams (p.12) | C1 Edition profile (site_id, workspace_id, edition E1-E8, buyer/offering modes, locales, kill switches); C2 signed versioned Manifest; C3 Slot seams; C4 Offer seam; C5 Offering data (goods/services/plans); C6 aggregate Events (impression/click/quote/enquiry/booking/order by site/slot/pool/product/window); C7 Cache (CDN/ESI); C8 Agent abilities (read-only + authenticated quote request, no orders); C9 Feeds (same offer rows/as_of across page, merchant feeds, staged ACP JSONL); C10 Parity guard (page vs feed vs agent answer). | site/slot/pool/product |
| Hostinger / CDN | C7 public vs private/no-cache header proposals to compare against "actual Hostinger/CDN behavior"; S16 Hostinger bot-protection check unperformed. | - |
| P2P passport | Traced: "CRM product page -> passport route -> app.job_run -> bridge -> executor/register -> provider proxy -> answer/reconcile"; `issuePassportSources`; `app.passport_source_receipt`; 0100 source-receipt DDL under proposed/. | product page (INFERRED ASIN) |
| Legacy FMS | "Legacy FMS trigger -> public.fms_run_requests -> worker -> run_feeds -> materializer -> products API -> FMS page is also source-wired." | supplier offer (INFERRED EAN) |
| Spine serving projection | "persistEvaluation -> projectMarket writes both app.product_funnel and app.ranked_product; productQuery reads ranked_product. A new serving JOIN is not required." | product x market |
| Spine strict ingress | canonical IDs, source versions, atomic admission/quarantine, PgStore persistence; managed scheduler with stores/leases/retries/kill contracts. | canonical IDs |
| Spine tables/objects | `app.job_run`, `app.passport_source_receipt`, `spine_delivery_batch`/cursor, `app.managed_job_queue`/attempt, control_switch 'managed_jobs' (0099), `app.product_funnel`, `app.ranked_product`, `public.fms_run_requests`. | - |
| Railway | `managed_scheduler_tick.py` "referenced by no Railway toml"; railway.toml files carry no env; `fms-ingest.toml`, `qogita-fms.toml`; ledger SPINE-RAILWAY-KEEPA-CONFIG-20261019 ("crm-sync got KEEPA env"). | - |
| Netlify | "CRM Netlify env unknown" (G07). | - |
| Qogita | `qogita-fms.toml` service declaration (G04). | - |
| Media360 | /media360 and /media360-internal commands (above). | - |
| Hosting / research S8-S17 (p.14) | S8 hosting renewal; S12 build order and **S17 no on-site assistant reportedly approved**; S14 read/quote access; S15 model provider/budget unresolved; S16 Hostinger bot-protection unperformed; S13 merchant accounts/payment-bridge unresolved; S10 recurring-payer validation; S11 services positioning; S9 services domain a founder choice. ~USD750 for 7,457 products in 20 languages is a "dated proposal". | - |

### A1.4 Data flows, schedules, switches, gates
- Proposed system map (p.7, every edge dashed = proposed): 5 adapters -> "Ingress + full physical data matrix" -> "Existing Funnel boundary (Identity / supplier offers / isolated market economics / T0-T4 / shadow eligibility)" -> TabFM -> Chronos-2/AutoGluon -> DoWhy -> EDMC -> Theme2Exsel -> WooCommerce; "Spine spans all stages. Outcome intake / matrix / causal feedback need verified paths."
- Spine target flow (p.15): Receive (signed/typed input + receipt) -> Admit (policy, identity, budget) -> Persist (atomic data + outbox) -> Schedule (versioned dependencies) -> Claim (lease + fencing) -> Execute (bounded attempts/debit) -> Project (qualified serving state) -> Acknowledge (after durable effects); typed failure path (quarantine/deferred/dead letter/review) and recovery path (replay, dedup, invalidation). "Preserve the existing distributed implementation instead of inventing a replacement central service."
- EDMC proposed policy values (p.13): manifests older than 30 minutes -> default rendering; prices/stock older than as_of + 15 minutes -> "price on request"; order attribution carries site_id, edition, slot_id, pool_version via signed intake.
- Switches: `FMS_SPINE_ENABLED=0` source default (G04); `KEEPA_PASSPORT_ESTIMATED_TOKENS` absent -> DEFER `KEEPA_ESTIMATE_UNKNOWN` (G07); 0093 singleton pool row seeded with NULL balance (card MIG-0093); spine_outbox switch is the only one exposed in control-centre; control_switch 'managed_jobs' has no UI (G11); per-site/per-edition kill switches (proposed).
- Historical Spine audit counts (p.16): 86 direct Spine files, 209 boundary dependencies, 468 unique paths; 29/38 handoffs and 2/5 source journeys traced; runtime and deployment UNVERIFIED.

### A1.5 Spine findings G01-G15 (dated 2026-10-24 audit, "revalidate individually")
| ID | Severity / class | Finding (abridged, exact objects kept) |
|---|---|---|
| G01 | HIGH schema_deployment_gap | 0100 source-receipt DDL under proposed/; route calls `issuePassportSources`; live schema UNVERIFIED. |
| G02 | HIGH schema_deployment_gap | 0094-0101 are eight proposed revision files; 0093 under versions/ (`services/crm_api/migrations/versions`). |
| G03 | HIGH schema_deployment_gap | Strict PgStore write path (`spine_store.py PgStore.save`) and `20261019_spine_fms.PROPOSED.sql`; no automatic runner. |
| G04 | MEDIUM configuration_gap | `FMS_SPINE_ENABLED=0`; service declarations `fms-ingest.toml`, `qogita-fms.toml` do not bind keys. |
| G05 | HIGH missing_implementation | No sealer for `spine_delivery_batch`/cursor; DDL/ACK in `R1 docs/spine/scraper-patches/S4-C06-05.sql`; `spine-outbox-pull.ts postgresScraperOutboxReader`. |
| G06 | HIGH unwired_implementation | `managed-tick.mjs runTick` defaults `ports = managedAdapters({})` so every adapter DEFERs; `managed_scheduler_tick.py` referenced by no Railway toml/Dockerfile/workflow; `runSpinePullJob` has no production caller. |
| G07 | MEDIUM configuration_gap | `keepaEstimate(process.env.KEEPA_PASSPORT_ESTIMATED_TOKENS)` null -> DEFER; 0093 pool row NULL balance. |
| G08 | HIGH stale/insufficient | No deployment config binds executor; memory (2026-10-19/20) says live run returned `passport_not_generated`; J1 status UNKNOWN. |
| G09 | MEDIUM | Legacy branch `platform_api.py _create_p2p_passport_run` calls ExselDataMatrix and donor validation; S8 docs report missing container donors. |
| G10 | MEDIUM | `spine_storage.py storage_factory` SQLite or PostgreSQL; Railway declaration defaults SQLite volume. |
| G11 | MEDIUM missing_implementation | No CRM route/page reads `app.managed_job_queue`/attempt. |
| G12 | LOW ambiguous_requirement | FMS DB is "global pipeline output with no workspace column"; CRM gates by session + visibility key only (`fms/run/route.ts`, `fms/products/route.ts`). |
| G13 | HIGH unwired_implementation | `commitMarketEvaluation -> persistEvaluation -> projectMarket` already writes `app.product_funnel` and `app.ranked_product`; missing default cost/rank/tier port composition / host invocation (spine-market-store.ts:11,100; spine-market-projection.ts:21-48; productQuery.ts:114). |
| G14 | MEDIUM | Legacy product_funnel writer (`cloud_crm_sync.py` product_funnel step + `_funnel_writer_guard`) and several ranked_product writers; active writer/cadence unproven. |
| G15 | MEDIUM | Python encoder (`spine_contract.py`) hard-codes three hop mappings vs `spine-data/mappings.json`/`spine-registry.ts`; equivalence unproved. |

Code leads (p.19): R1 `apps/crm_web/app/lib/server/{managed-scheduler,managed-adapters,spine-market-store,spine-market-projection,spine-outbox-pull,spine-outbox-store,spine-contract,spine-registry,spine-store,spine-alias,passport-source-receipts}.ts`; `apps/crm_web/scripts/managed-tick.mjs`; `scripts/cloud/managed_scheduler_tick.py`; R1 `scripts/oneshot/build_product_funnel.py`, `funnel_eligibility.py`, `funnel_full_qa_scope_inventory.py`, `config/funnel_tiers.json`. R2 `services/feed-management/{spine_runtime,spine_admission,spine_store,spine_contract,spine_csv,spine_rows,fms_worker,run_feeds,daily_fms_materialize}.py`. R3 `packages/api_runtime/{platform_api,spine_bootstrap,spine_storage,spine_reconcile}.py` and `packages/p2p_passport`.

### A1.6 Decisions, rulings, open items
- Historical Funnel packet `FINAL_CODEX_QA_REPORT.md` is "explicitly NOT ACCEPTED": core 1377 PASS; full Funnel verifier 6 PASS / 1 FAIL / 14 UNPROVED (exit 3); canonical gate FAIL with 907 unrelated dirty paths; 557 files discovered (511 code + 46 evidence).
- The frozen 48 = 45 stale tests (5 non-UK VAT/floor, 34 signed-control reason/state, 6 multipack provenance) + 3 host assumptions; zero established production defects. FA-001..FA-048 identities listed p.26-31.
- Acceptance AC01-AC18 (p.20); result packet files (p.21): CLAIMS_VS_DISK.md/.json, MODEL_AUTHORITY.md, FULL_MATRIX_FIELDS.csv, ADAPTER_READINESS.md, SPINE_RECONCILIATION.md, CODE_FILE_INVENTORY.csv, TEST_RECEIPTS.json, ARCHITECTURE.md, CHANGED_FILES.json, HANDOFF.md, under `R1/qa/platform-architecture/`.
- Rulings: no on-site assistant, order-creating agent or spend authorised (p.24 item 5); Antigravity, Python SaaS Gurus, Jules inactive (p.22); Codex owns Git and acceptance.
- Open: model authority (TabFM / AutoGluon / Chronos-2 / DoWhy) unresolved; EDMC/Theme2Exsel "proposed contract, not completed code"; services domain (S9), merchant accounts (S13), model provider/budget (S15).

### A1.7 What would have to change for UPI product_key at the centre and the Spine as orchestrator (INFERRED)
1. The Funnel identity grain "Product/GTIN/ASIN x marketplace" must gain a `product_key` column (or resolve through UPI `identifier_registry` / `finder_resolution`) on `app.product_funnel`, `app.product_funnel_history` and `app.ranked_product`; the T4 tier ("unmatched supplier identity") becomes "no UPI product_key / no resolved offer".
2. The ExselDataMatrix `canonical_field_id` catalogue must be mapped to UPI `pdef_field` / `pdef_component` IDs (A-codes); A1 requires workspace scope and observed_at/as_of, which UPI already models (access_scope, bitemporal facts).
3. The component contract's targets `inventory.master_product` and "FMS supplier offers" conflict with UPI's plan to replace `inventory.master_product` (A9 D7) and with `upi.supplier_offer_obs` / `upi.ent_offer`. One must be declared authoritative.
4. EDMC / Theme2Exsel seams (`theme2exsel_*`, merch.*, catalogue.*) and C6 events / order attribution need `product_key` alongside WooCommerce product ids so outcomes land on the UPI key.
5. Spine G06/G13: the managed tick has empty dependency ports; for the Spine to orchestrate UPI producers it needs real ports (adapter calls -> UPI admission), a host (G06/G11 in A8), a sealer (G05) and queue UI (G11). The Spine's "Admit (policy, identity, budget)" step is where product_key resolution would sit.
6. Spine strict ingress "canonical IDs" must be defined as UPI product_key (or a typed context id) rather than a separate Spine registry (G15 encoder mappings).

---

## A2. Provider adapter architecture (correction 2026-10-22)

### A2.1 What it is
- Title: "Adapter architecture / Provider adapter architecture" (HTML page). File date 2026-10-22.
- Author: correction packet of a Claude builder lane with Codex controller QA (issues 01-05). Authoritative task ID `ADAPTER-PICTURE-CORRECTION-20261022` in C:/Users/PC/Documents/AI-Code-Change-Log.xlsx.
- Status: **accepted correction** - "issues 01-05 accepted by Codex QA (controller/qa_issue_01.json to qa_issue_04.json); issue 05 accepted by final Codex QA (controller/qa_issue_05.json)". Evidence: `qa/adapter-coverage-claim-20261021/implementation_picture_corrected_20261022/controller/final_qa.json`. "No final publish or global-log completion is claimed."
- Evidence classes: static library paths; simulated offline execution; opted-in live code path (never executed); legacy production candidates; unknown deployment (UNPROVEN).

### A2.2 Components named
| Component | What A2 says | Identifier |
|---|---|---|
| live_pull CLI | Explicit CLI -> AdapterRequest -> provider prepare/planner -> budget reservation -> verified call -> injected transport (recorded JSON or opt-in live HTTP) -> redaction + receipt -> failure classification -> extraction -> typed AdapterResult + raw hash refs -> JSON or optional XLSX. Fallbacks ON by default, max_attempts 3 (live_pull.py:40, :50). Exports raw hash references only (live_pull.py:50, :138). | subject inputs per provider |
| Frozen field_catalog.json + effective runtime registry | Each adapter loads frozen catalog then a runtime layer. Headline callable 8271 effective vs 8270 frozen of 9511 path identifiers ("not unique business metrics"). | catalog path IDs |
| Keepa adapter | 3066 catalog fields / 3048 callable; executable calls 2 / 4; `KeepaAdapter._dispatch`; "Keepa admits ASIN, EAN or Amazon-URL (hostname/ASIN) product shapes without the planner" (packages/connectors/providers/keepa/adapter.py:94-117; shapes.py:25-51, 100-111). | **ASIN, EAN or Amazon URL** |
| Rainforest adapter | 428 / 383 callable; 6 / 8 calls; "enforces catalog input_alternatives and reduces URLs to ASINs". | **ASIN** |
| DataForSEO adapter | 1383 / 1188; 22 / 54 calls; parameter controls and remote-fetch refusals; `dfs_merchant_amazon_asin`, `dfs_labs_amazon_ranked_keywords` (REGION_UNSUPPORTED in negative evidence). | ASIN; keyword |
| Apify adapter (ApifyAdapterV2) | 1671 / 797 frozen, 798 effective; 5 / 101 calls; only Apify mutates bindings (execution_registry: retired/discovery actors fallback_only, SELLERS asin+market, search actors keyword, SOCIAL_VOLUME_PINTEREST_EASYAPI_ORIGINAL rebound to apify_pinterest_silentflow, epctex extraction alternative). | asin+market; keyword |
| TikHub adapter | 2963 / 2854; 5 / 38 calls; "normalizes keyword/market before planning"; `tikhub_reddit_search`. | keyword + market |
| Source root | E:/q/scraper-adapters-recovered (`packages/connectors/providers/<provider>/...`). | - |
| Legacy connectors / ProviderPull | "Existing API routes -> legacy connectors"; ProviderPull uses the legacy package (provider_pull.py:10). "No new-package bridge found in inspected source". | - |
| SpineRuntime | SpineRuntime -> ProviderPort and separate adapters -> ProxyTransport `/forward`. "SpineRuntime KeepaAdapter uses the port probe/admit/send contract and other providers require config.adapters callables (spine_runtime.py:231)". | - |
| FMS | config/fms_input_source.json:10 sets the FMS `base_url_fallback` to https://scraper.exsel.ai (in cached CRM checkout). | - |
| CRM (Amazon-B2B) | Cached checkout E:/claude-codex-state/user-dot-cache/audit-system-sources/Amazon-B2B (HEAD 789686a256d9, 2026-09-10): 1532 files, 0 new-package imports, 0 new-CLI references, 7 scraper.exsel.ai URL lines. C:/Users/PC/amazon-b2b-main-wt is empty, no .git. | - |
| Railway | Running Railway image, commit, dependencies, credentials, reachability: UNPROVEN (C18). | - |
| Shared brain | C:/Users/PC/second-brain exists (C06). | - |
| Proof entrypoints | dataforseo/proof.py:15-30 FileReceipts persists redacted receipt JSON; apify/proof.py:29-33 prints receipts to stdout. | - |

### A2.3 Data flows and evidence
- Offline traces (subject UK_B08G1MZCG2, keyword "epson 405xl suitcase high yield"): keepa_product OK; rainforest_product OK (and BUDGET_CAP negative); dfs_merchant_amazon_asin OK; dfs_labs_amazon_ranked_keywords OK with REGION_UNSUPPORTED; apify_pinterest_silentflow OK with PARTIAL_RESPONSE; tikhub_reddit_search OK. Constructors e.g. `KeepaAdapter(RecordedKeepaTransport(...))`, `ApifyAdapterV2(..., poll_interval=0)`.
- Replay assurance: 2646/2646 rows; 0 missing/regressions/unaccepted; 672 accepted known differences; issue gates 8/8; OK 1804/2254 = 80.0%; 253 adapter.execute invocations; replayed_calls 0 is an instrumentation gap; network calls 0.
- Ledger: 39 records, 61 Ledger_Parts rows; one Excel cell at the 32,767 limit (Work_Ledger!E18).
- No schedules or live switches are described; live path never executed.

### A2.4 Decisions / open items
- Claims C01-C25: e.g. C01 shared core is not strict Pydantic (`ConfigDict(extra='forbid', allow_inf_nan=False)`); C02 OK field accepts empty Source call/path; C03 no production bridge to `packages.connectors.providers` found; C13 fallbacks on by default; C18-C22 UNPROVEN (deployment, live availability, dynamic wiring, per-card deltas, full-package startup - missing `rank_bm25`).
- Gap ranking is "editorial expected-value order, not a measured ROI" (C25).

### A2.5 What would have to change (INFERRED)
1. AdapterResult "raw hash references" and receipts should land as UPI `acquisition_call` + `fact_evidence` rows; A9 already notes A27.04#N01 (acquisition cost unit, tokens or credits) needs a column on `upi.acquisition_call`, matching A1's "Keepa tokens, Rainforest credits and USD accounting remain distinct".
2. Keepa accepts ASIN/EAN/URL and Rainforest reduces URL to ASIN: every adapter subject must be resolved to `product_key` through `upi.identifier_registry` / `finder_resolution` before facts are admitted; keyword/market subjects (TikHub, DataForSEO labs, Apify search) belong to UPI `keyword` / `market_seller` public families, linked to products only via `web_product_public_link`.
3. Production callers (API routes, ProviderPull, SpineRuntime ProviderPort) use legacy or separate contracts; for the Spine to orchestrate UPI producers there must be one bridge from the Spine's ProviderPort to the new package (none found).
4. FMS reaches the scraper via HTTP (`scraper.exsel.ai`), not the new package; FMS offers would need product_key resolution on landing.

---

## A3. Product Page Structure v2 (8 Nov 2026)

### A3.1 What it is
- Title: "Product Page Structure v2". File date 2026-11-08 ("Specifications updated 2026-11-08 · page generated 2026-11-08" in the sample provenance line).
- Author: not stated (INFERRED: a Claude theme2exsel / Media-360 page-design session).
- Status: **layout proposal, not built**. "Nothing here is built yet, and the live store is unchanged." "Codex rejected this contract on 2026-11-06, so its field list may still change." v2 "changes the layout only, not the field list".
- Content: the same data as the approved v1 structure - "all 302 Media-360 fields, same coverage counts for the 16 products" - laid out like a marketplace page. Sample values from the live "Crucial 32 GB DDR5-4800 UDIMM" page (part number CT32G48C40U5).

### A3.2 Components named
| Component | What A3 says | Identifier |
|---|---|---|
| envision-connect.com site header/footer | "envision-connect.com · search · account · basket · department menu"; footer "company details, VAT numbers, phones, legal pages". Buy box: "Ships from Envision Connect", "Sold by Envision Connect BV", "Delivery from the Netherlands", payment "Card, bank transfer". | - |
| Media-360 field contract | 302 fields across buyer sections, a staff-only "360 panel" (190 internal fields) and "Never public" (19 fields). 89 of 302 fields have a value for at least one of the 16 products. | per product |
| Icecat | Breadcrumb from "Icecat category + feature-group taxonomy"; `gtin13/gtin12/gtin8, icecat_id`; specifications fallback "where Icecat has no coverage". | icecat_id, GTIN |
| GS1 | "hasGS1DigitalLink resolver target"; "canonical EAN/UPC master record"; GS1 GPC brick. | **EAN/GTIN** |
| Title block | Brand, title, "EAN 0649528905635 · Part number CT32G48C40U5"; fields mpn, model, partNumber; identifier_exists. | **EAN, MPN / part number** |
| Price line + Buy box (login-gated) | Guests see "Sign in to see your price"; ex-VAT / inc-VAT pair; net terms, credit limit, PO reference, quote request; "price, priceCurrency, priceValidUntil refused by policy"; availability enum / qty_available refused by policy. | - |
| Versions and variants (new) | variant_option, isVariantOf; buttons link to that version's page "if we sell it". | isVariantOf, item_group_id |
| Accessories / bought together (new) | "Filled from our own catalogue: the manufacturer's accessory list, matched to products we sell, then (once we have them) our own order pairs." | own catalogue product |
| Related products | Same leaf category first, then same department, never another department. | category |
| Expandable lines 11-18 | What's in the box; Guides (documents open on our site); Safety and compliance (CE/UKCA, responsible persons, UN 38.3, EPREL, WEEE, EPR/PPWR); Sustainability (DPP identifier); Warranty/returns (sku, external_seller_id, feed id; trader identity, ranking parameters); Security and support life; Licence and delivery. | **sku, external_seller_id, feed id** |
| Video | "Click to play; nothing loads from YouTube before that." | video id |
| "How we rank and review" + Q&A | Sits where ratings would be; "main parameters determining our on-site ranking refused by policy". Customer reviews **switched off** "under the no-reviews rule". | - |
| Customers who ordered this also ordered (new) | "From our own orders only, switched on once at least 5 orders pair two products." | own orders |
| Recently viewed (new) | "Kept in the buyer's own browser; nothing sent to us." | - |
| Structured data layer (partly built) | google_product_category, product_type; Product, ProductGroup, Offer, MerchantReturnPolicy, OfferShippingDetails "no source"; feed-HTML parity "no source". | - |
| Staff 360 panel - D1 Identity | "asin, parentAsin + EAN/UPC bridge (eanList/upcList) 16/16"; "asin, parent_asin, product_asins (variation set) 16/16"; eBay epid, legacyItemId; item_group_id. | **ASIN, parent ASIN, EAN/UPC bridge, eBay epid** |
| D2-D27 internal groups | Classification (categories, salesRankReference, productTypes JSON Schema, custom_label_0-4, keyword ideas); price and commercial (fbaFees, referralFeePercentage, wholesale unit price - "refused by policy"); availability (stock qty, lead_time_days, MOQ per distributor - refused by policy); search (clicks, impressions, position, ai_overview, people_also_ask); brand (ArchivedAd nodes, EU impressions under DSA 5/16); commercial performance (ACOS/TACoS, GA4 itemsViewed etc., "no source"); channels (channel attribute map Google feed / Amazon PT / schema.org); B2B trade (cXML/OCI punchout, EDI); D22 provenance (authorised reseller status; distributor part number per SKU - distributor names not copied here); D27 demand/trend signals 121 fields (25 with data): TikTok, YouTube, Instagram, Snapchat 5/16; Discord, Reddit, Threads, X, BigCommerce, Shopify, Woo/Magento, Amazon, eBay, Etsy, Walmart, LinkedIn, Substack, Mercado Libre, Rakuten, WeChat, Xiaohongshu, Baidu, Google, Pinterest, Alibaba 1688 "not collected yet". | ASIN / GTIN / SKU |
| Never public (19) | aPlus content, images_count/has_360_view, buy box price + seller history, offers[], coupons, availabilityAmazon/buyBoxEligibleOfferCounts, organic position per ASIN x keyword, reviews, returnRate, monthlySold/salesRanks, best-seller clusters. | ASIN |

### A3.3 Data flows, gates, state
- Section status legend: Built today / Partly built / New section / New in v2 / Changes with login / Switched off / Site-wide / Staff only / Never public.
- "Where it stands: 36 buyer fields sit in sections built today, 50 need new or finished sections, and 7 are switched off."
- Login gate: guests never see a price. Reviews switch: off. Cross-sell from orders: off until 5 paired orders.
- Coverage counts exclude "today's provider pulls and the manufacturer content on the pages, which aren't matched to these fields yet".
- No schedules named.

### A3.4 Decisions / open items
- Codex rejected the contract on 2026-11-06 (field list may change).
- No-reviews rule in force; no wording/link sends the buyer to another site; documents open on our site; no CPUs on a memory page (related rows rule).
- Gallery target 6+ images, today 3 of 16 have a gallery field.

### A3.5 What would have to change (INFERRED)
1. The 302-field Media-360 contract and UPI's 583 fields / 1,663 components (A9) are two field catalogues for the same product; a crosswalk (Media-360 field -> UPI pdef_field / component) is needed so the page reads UPI facts by `product_key` (via the Universal ID page `/upi/[universalId]`).
2. Page identity is EAN + part number (buyer layer) and ASIN/EAN bridge (staff layer); the page renderer would look up `product_key` from EAN/MPN/sku through `upi.identifier_registry`.
3. "Refused by policy" and "Never public" map naturally onto UPI owner-private RLS and `upi.web_component_hold` (which ships empty per A9) - the hold register must be seeded for these fields.
4. Funnel tier is not a page field here; if A26.03 `funnel_tier` drives merchandising it would feed EDMC placement (A1), not the PDP blocks.

---

## A4. Pricing Session Handover - envision-connect.com (22-24 Nov 2026)

### A4.1 What it is
- Title: "Pricing Session Handover". "envision-connect.com pricing session, 22-24 Nov 2026". Checked "against the repository (main 7b653d68), the live store and its receipts on 24 Nov 2026". Written 24 Nov 2026.
- Author: Claude session (INFERRED from "Drive writes are never made by Claude" and lessons voice); reviewer Codex (R1-R5) and, for PR 376, an Opus review "standing in for Codex, which could not reach its server".
- Status: **handover; UK pricing LIVE; EU parked**. Companion: `output/Envision_UK_Pricing_Workflow_FINAL_20261124.html`.
- Headline: "UK live - never lose money, never above Amazon, delivery included"; "30 / 36 products priced (6 held) by the hourly job"; 11 PRs merged: 361, 365, 366, 368, 369, 370, 371, 373, 374, 376, 377; "£5 handling live in the engine and both sheet scripts (24 Nov)".

### A4.2 Components named
| Component | What A4 says | Identifier |
|---|---|---|
| Pricing engine v3 (PR 365, + PR 366 per-product price and MOQ optimiser) | "Real cost ×F_EU EU / ×F_UK UK; 8% flat rate; 2% payment fee; 4% reserve; £5 handling per order (was £15 until 24 Nov); net >= 5% of the shelf price ex VAT; never above Amazon." Constant `HANDLING_PER_ORDER = 5`. | per product |
| Pricing v4 (PR 368, 5547d422) | Demand x supply scaling; NL price on the founder VAT rule; volume ladder (2x/5x MOQ, max 10%); soft trade ceiling; learning log; MOQ.gs / VAT_Link.gs on the never-lose floor; EU->UK deal scorer at 20%. "NL price on 28 products and ladders on 17". | per product |
| Codex QA R1-R5 (PR 369 16a5a341, PR 370 3995ba63) | Every orderable quantity proven; daily re-price from the store's lowest orderable quantity; each quantity band costed on a supplier that can fill it. | - |
| Hourly pricing job | Task `Envision-Hourly-Pricing` at :20, `set_prices_hourly.py`: "ITScope + Qogita offers, Keepa refresh, plan, apply, and the MOQ written with the price" for the 36-product scope. 11:20 and 12:20 UTC runs: 30 priced, 6 held, 0 transient holds. | 36-product scope |
| Daily cycle | Task `Envision-MOQ-Daily`, `moq_daily.py`, 05:30: MOQ sync, Set Prices check, execute holds and re-prices; `EU_ROUTES_LIVE = False`. | - |
| Stock job | `Envision-Hourly-Stock` "disabled since 19 Nov; the hourly pricing job writes stock for the 36 products". | - |
| WooCommerce product price model | "shelf price = goods + DHL delivery per piece at the MOQ; checkout shows free delivery": `ff_price_ex_ship + ff_ship_unit_ex = regular_price` (checked on 5 products). WooCommerce "sells only to GB/NL". Jersey, Guernsey, Isle of Man are separate WooCommerce countries. | **WooCommerce product (INFERRED product id / postmeta keys)** |
| DHL / Apps Script quote web app | Remote UK postcode supplement (PR 376, 2e2138c8): actual DHL total for postcode minus the larger of (delivery included in basket, DHL total to EC1A 1BB). DHL currency fix PR 374 (b33a7f25): rates in account currency; quote web app "Version 5 on the same URL"; 1,651 cached store quotes cleared. Fetch budget concern. | postcode |
| Sales-sheet scripts | `MOQ.gs`, `VAT_Link.gs` in the "VAT Link (private) project"; private `Code.gs` redeployed. | MOQ sheet rows |
| NL price plugin | `envision-nl-price.php` (PR 369 version): NL buyers see the NL price; without one NL delivery is enquiry only; learning logger one request per buyer/product/day, max 20 per buyer per day. Deployed 23 Nov (backup 20261123T191543Z). | buyer x product x day |
| SEO plugin | `envision-seo.php`, PR 361 branch `feat/envision-seo-20261121`, merged 24 Nov (d681b4d3). | - |
| Store terms | Terms 3.3 rewritten to match the volume ladder (23 Nov, founder "Yes, write it"). DMCC remote-postcode disclosure PR 379 (b8a7e71b). | - |
| EU B2B routes (PRs 371/373) | EU->NL->EU and UK->NL->EU, 26 countries, VIES business buyers only, unreclaimable VAT as cost, per-country DHL proofs to capital-city postcodes; **PARKED**. | - |
| Demand (Lerner) price | **SHADOW**; `APPLY_DEMAND_PRICING` "is not wired to anything"; Keepa calibration "would have cut 24 of 30 prices (up to 25%) and pushed 3 to Amazon's price". Kit `C:\q\icqa\pricing_v4\elasticity\`. | - |
| Keepa | Refreshed hourly inside the pricing job; "Keepa market elasticity is not firm-level elasticity". | ASIN (INFERRED) |
| ITScope, Qogita | Offer sources for the hourly job. | EAN (INFERRED) |
| Task logs | Task code log TASK-166..175 (PR 377); Global AI Code Change Log tasks `AMAZONB2B-20261124-PR<n>`; receipts `C:\q\icqa\pricing_v4\ai_log\receipts.txt`. | - |
| Donut CDP tooling | `C:\q\icqa\pricing_v4\as_capture.py, as_deploy.py, as_webapp.py`; private project editable only at account index /u/2/. | - |
| Store host | Backups "on the host under ~/t2x-backups/; latest 20261124T121227Z". (Host not named; INFERRED Hostinger per A5.) | - |
| PC Shield | "Disk-first claims expire after 12 hours and must be run by you. The PC Shield blocks Claude from running them." | - |

### A4.3 Data flows, schedules, switches
- Flow (hourly :20): ITScope + Qogita offers + Keepa refresh -> plan -> apply to WooCommerce (price, MOQ, stock) -> receipts `reports\t2x_envision\set_prices\hourly\hourly_*.json`.
- Flow (daily 05:30): MOQ sync -> Set Prices check -> holds/re-prices -> `reports\t2x_envision\moq\daily_runs.jsonl` (no `set_prices_eu` step while parked).
- Live code: `E:\t2x-env\moq-run` at main b33a7f25 (moved to 2e2138c8 at 15:33 on 24 Nov - the doc gives both; see contradictions).
- State folder: `reports\t2x_envision\set_prices\`.
- Switches: `EU_ROUTES_LIVE = False`; `APPLY_DEMAND_PRICING` unwired (shadow); `HANDLING_PER_ORDER = 5`; Envision-Hourly-Stock disabled.
- Checks: `python via_uk.py set_prices.py check` from `E:\t2x-env\moq-run\scripts\t2x_envision` via `C:\q\envision-hourly-stock\via_uk.py`; `C:\q\icqa\pricing_v4\delivery_in_price_check.py`; `C:\q\icqa\pricing_v4\clear_dhl_cache.py`; `verify_dhl_sheet.py` (PASS).
- UK price launch 24 Nov: backup 20261124T121227Z; apply receipt `apply_receipt_20261124T121257Z`; 16 written, 0 read-back failures, purge PASS.

### A4.4 Decisions / open items (dated)
- 24 Nov decisions carried out: remote UK postcodes pay actual DHL price (LIVE, PR 376); handling £15 -> £5 (LIVE); merge PR 361 (DONE); deploy receipt PR 377 (7b653d68); demand calibration from own quote history "ASK LATER".
- EU go-live: Codex punch list `C:\q\icqa\pricing_v4\CODEX_EU_PUNCHLIST_RESULT.md` - 20 P1 (#15 done, 19 pending), 4 P2, 1 P3, acceptance checks AC01-AC26, "must all be built in one go". Recommended scope: simple products only, no coupons, classic checkout, UK freshness policy, **one writer**, store on/off switch.
- Open: Codex pass on PR 376; 8 NL clone shipping tests fail on main; `set_prices.py` docstring still says "GBP 15 handling"; corrected VAT matrix `C:\q\icqa\pricing_v4\FIN_VAT_Rules_Matrix_corrected_20261123.xlsx` for founder to upload; optional clean-up of `E:\q\wt-pricing-v4`, `E:\q\psqa`.
- Lessons/memories: eu-routes-parked-20261124, apps-script-cdp-deploy-20261124, demand-pricing-shadow-decision-20261124.

### A4.5 What would have to change (INFERRED)
1. The pricing scope ("36-product scope") is keyed by store product / MOQ-sheet row, not by UPI product_key; each must map to a `product_key` (UPI `context_store` family has 13 components; `owned_variant_market` 40 components covers plans/claims/forecasts) so price, MOQ, stock and holds become UPI facts with both clocks.
2. Offer inputs (ITScope + Qogita) should come from UPI `supplier_offer_obs` / `ent_offer` keyed by product_key, and the Keepa refresh from UPI observations, instead of per-job pulls.
3. The schedules (`Envision-Hourly-Pricing`, `Envision-MOQ-Daily`) run as PC scheduled tasks; making the Spine the orchestrator means moving them under Spine leases/fencing. The EU punch list items "fencing every writer", "first-write and missed-run boundary", "daily, hourly and dead-man schedule" are exactly the Spine's Claim/lease/recovery vocabulary (A1 p.15).
4. Funnel tier is not used by the pricing job in this doc; if A26.03 funnel_tier is to drive which products get priced/refreshed hourly, the 36-product scope must be re-derived from UPI (A8 already says ITScope refresh is hourly "for the top tier and live Envision products").

---

## A5. Envision Connect Growth Strategy v3 (approved 24 Nov 2026)

### A5.1 What it is
- Title: "Envision Connect Growth Strategy" - "envision-connect.com · Marketing, SEO, AIO and GEO". Version v3, 24 November 2026.
- Status: **APPROVED** - "Approved by the founder on 24 November 2026 as Envision's plan of record. Spend, outreach campaigns and caps still need their own approval." Codex QA round 1 FAIL (5 P1, 19 P2, 3 P3; one P1 overturned), round 2 ACCEPT with follow-ups, no open P1. Supplemental Opus sweep of yousell-admin, Scraper-app, platform roadmap and second brain (Codex lost connection).
- Built from Growth strategy v2 (21 Nov), SEO/AIO/GEO release PR #361, product strategy and pricing v3.2 (22 Nov), marketing and pre-mortem material from 12 repositories.

### A5.2 Components named
| Component | What A5 says | Identifier |
|---|---|---|
| envision-connect.com | "sells IT hardware to trade buyers. The online store serves the UK; Netherlands orders are by confirmed quotation." Positioning "Trade IT Hardware Supplier". Buyers: MSP service desks, IT resellers, integrators, business procurement teams in UK and NL. | MPN (part number), SKU |
| /trade-enquiry/ | "still requires sign-in" (blocker 5); needs guest access, parts list, quantities, postcode, urgency, paste fallback, enquiry ID. | enquiry ID |
| /request-quote/ | "Contact Trade Sales for a Custom Quote." Live. | - |
| /faqs/ | FAQPage markup. | - |
| Exsel Consent | Live since 14 November; Meta Pixel, Facebook for WooCommerce and OpenAI pixel wait for marketing consent; Google Consent Mode v2 starts denied. | - |
| First-touch cookie | 90-day first-touch cookie fixed to wait for consent, PR #378 (24 Nov). | - |
| OpenAI pixel | `envision-openai-pixel.php`, "live since 24 November, not yet in the repo"; debug on; purchase event counts on-hold bank-transfer orders. | event ID |
| Meta Pixel / Stape | Server events via Stape; "Stape forwarding and end-to-end OpenAI delivery are not yet verified". | event ID |
| Google Ads / GA4 | Google Ads conversion tracking "had no data source at the last check"; original £15/day Clicks campaign on but blocked by billing; UK quote campaign unpublished draft. | - |
| SEO plugin | `envision-seo.php`, PR #361, alongside Yoast; deploy receipt PASS 21 Nov 14:06 UTC; 33-URL live fetch; 223/223 checks and IndexNow acceptance "reported". | - |
| Structured data | One graph; Organization with legal name, address, company and VAT numbers. Product markup: only live price/stock/working checkout carry Offer (Open). | - |
| IndexNow | Pings Bing/Copilot at most once a day per URL (Live). | URL |
| robots.txt | Names Googlebot, Bingbot, OAI-SearchBot, ChatGPT-User, PerplexityBot, Perplexity-User, ClaudeBot, Claude-SearchBot, Claude-User, Applebot (Live). | - |
| Merchant feeds | Google Merchant Center and Microsoft Merchant - Decision; feed, page and checkout prices must match "to the penny, VAT included". | identifiers (GTIN, INFERRED) |
| Bing Webmaster Tools / Google Search Console | Verify Bing (Open). | - |
| Redirects | "The 11 November re-categorisation moved 7,439 products." Map every old URL to a 301 (Open). | product URL |
| DataForSEO | "Keyword cost estimates from DataForSEO are in US dollars even for UK searches." | keyword |
| CRM | One enquiry ID "carried through form, CRM, quote, order, collected payment and any refund". | enquiry ID |
| Product Success Score | "30 x tier + 25 x margin + 20 x demand + 15 x supply + 10 x freshness. It is not calibrated and predicts neither demand nor profit." | product (uses **tier**) |
| Pricing rules (Live) | Internal target 10% below Amazon incl. VAT, delivery built in (not a public claim); MOQ sized so each order earns about £250 net margin; guests see "Price on enquiry"; stock refreshed hourly for fastest listings, daily or weekly for the rest. | - |
| Cost basis (Blocker 2) | "The pricing strategy's v3.2 correction overrides v3.1: gross profit uses the actual supplier price, not F_EU x price." | - |
| envisionconnect.shop | "a second live store under the same company identity, with about 3,400 quote-only products including non-IT lines." Decision: redirect, noindex, or separate brand. | - |
| Hostinger | "Check the document root and redirects before changing the Hostinger dashboard domain." | - |
| Channels | ChatGPT Ads (capped test, £500 gross proposal), Google Search pilot, Microsoft Search later; Amazon Business, Bol and other marketplaces "Separate case"; cold Meta/TikTok, Pinterest, X etc. "Not now"; "SellOnTikTok numbers are a different business and never reused". | - |
| AI referral tracking | Marks visits from chatgpt.com, perplexity.ai, claude.ai, gemini.google.com, copilot.microsoft.com as "AI assistant"; only with marketing consent; paid ChatGPT `utm_source=chatgpt&utm_medium=paid`. | UTM |

### A5.3 Flows, gates, state
- Blockers before outreach/spend: (1) consent - fixed live 24 Nov PR #378; (2) cost basis; (3) UK-NL tax and import route ("UK to NL is cross-border, not intra-EU"); (4) outreach rules (PECR, Dutch rules); (5) guest enquiry. "Four blockers ... must close."
- Measures: accepted request, qualified trade enquiry, collected first order; on-hold bank transfer is not a sale.
- Decision rule formulas (order contribution, affordable cost per qualified enquiry, affordable CPC); worked example £100 contribution, 20% close, £4 handling -> £16 break-even, £12 target, £0.60 CPC.

### A5.4 Decisions / open items
- Approved 24 Nov 2026. Open decisions: OpenAI pixel debug off; owners and cash reserve; trade enquiry sign-in; paid caps; merchant feeds; next product batch (Batch 1 includes cameras, watches, gaming - human decision); envisionconnect.shop role and exact registered company name (KvK); Hostinger dashboard domain.
- Rules kept: structured data matches the visible page; no unsupported claims; ads tags only with consent; one paid experiment at a time; no ClaimReview markup.

### A5.5 What would have to change (INFERRED)
1. The Product Success Score uses "tier"; it should read A26.03 `funnel_tier` from UPI per product x market (UK, and NL if NL becomes a funnel market - the Funnel has no NL engine per A1).
2. The enquiry -> quote -> order -> payment -> refund join is exactly UPI v4 `sales_quote`, `sales_order`, `sales_payment`, `sales_refund`, `sales_cancellation`, `sales_goods_return`, `sales_deal`; A9's table list shows only `sales_goods_return` references `product_key`, so order lines would need a product_key link for per-product contribution.
3. Two stores (envision-connect.com, envisionconnect.shop) map onto UPI `ent_store` / `context_store`; identity facts (legal name, KvK, VAT) onto `legal_entity`.
4. Feed/page/checkout parity is A1's C9/C10 parity guard; making it UPI-keyed requires one offer identity per product_key x store x as_of.

---

## A6. Envision Connect Launch Roadmap v3 (24 Nov 2026)

### A6.1 What it is
- Title: "Envision Connect Launch Roadmap" - "envision-connect.com · Marketing roadmap · 24 Nov 2026 to 24 May 2027". Version v3, 24 Nov 2026.
- Status: **Proposal for founder approval** ("Approving it releases no spend"). Codex final QA ACCEPT, no open P1 (after an independent Opus round and Codex round 2).
- Builds on Growth Strategy v3 and the Six Month Premortem (both 24 Nov). Live site checked 24 Nov.

### A6.2 Components named
| Component | What A6 says | Identifier |
|---|---|---|
| envision-connect.com | Live checks 24 Nov: "/trade-enquiry/ is reachable without sign-in in the probe" (fields: parts, email, company, delivery country, postcode, urgency, business-buyer check); /delivery/, /shipping/, /delivery-information/ return 404; /returns/ redirects to /returns-policy/; no holiday messaging. | enquiry ID |
| CRM | Test enquiries "must get an enquiry ID and land in the CRM"; enquiry ID carried "through form, CRM, quote, order, collected payment, cancellation and refund". | enquiry ID |
| Exsel Consent, Meta, OpenAI pixel, first-touch cookie | As A5 (PR #378), "Today's live check did not re-test consent". | - |
| Google Ads / GA4 / Keyword Planner | Conversion tracking no data source; £15/day Clicks campaign on, held by billing; pause before any billing. "use Google Keyword Planner ... DataForSEO is paid, quotes in US dollars and needs approval." | part-number keywords |
| Microsoft Search, ChatGPT Ads | May slot options; ChatGPT Ads "held" (premortem gives £500 test a 45.8% chance of losing money). | - |
| Bing Webmaster Tools | Verify in December. | - |
| envisionconnect.shop | Founder decides role by 18 Dec; tripwire if AI panel cites it. | - |
| Agent checkout programmes | OpenAI Instant Checkout retired March 2026; Google UCP UK "later"; Perplexity merchant US only; Copilot Checkout US only (all reported). | GTIN in feed |
| Carriers | Royal Mail, DHL Express UK Christmas dates (reported). | - |
| Feed | "A clean feed for public-price items: GTIN, price matching to the penny with VAT included, stock, delivery and returns." | **GTIN** |

### A6.3 Gates, schedule
| Gate | Date | Condition (abridged) |
|---|---|---|
| G0 | Wed 25 Nov | Three test enquiries get an enquiry ID and appear in the CRM; holiday hours published; consent test; named pause owner; actual-cost and route clearance for any promoted offer. |
| (email gate) | Thu 26 Nov | Lawful basis, suppression, SPF/DKIM/DMARC, unsubscribe. |
| G1 | Mon 4 Jan | Actual-cost economics; route tax record signed; outreach rules; enquiry-to-collected-payment join incl. refund; cash reserve; maturity rule frozen; no enabled Google campaign except approved test. |
| G2 | Mon 8 Feb | 80 matched assignments read; shortlist. |
| G3 | Fri 26 Feb | Google pilot go/no-go (Keyword Planner CPC <= after-setup safe click price; ~690 clicks; enforceable lifetime cap). |
| G4 | Fri 30 Apr | Pilot read and May slot. |
| Day 180 | Mon 24 May | Review. |
- Money rule table: break-even per qualified enquiry £3.13 / £5.51 / £10.26 / £19.76 at £75 / £100 / £150 / £250 contribution (cautious close rate 9.5%). Max media at risk £600; gross cash at risk £1,000.
- Black Friday (27 Nov) / Cyber Monday (30 Nov): £0 on ads.

### A6.4 Decisions / open items
- Decision calendar: 24 Nov approve roadmap; 25 Nov G0; 26 Nov email; 4 Dec read-out; 11 Dec cash reserve; 18 Dec envisionconnect.shop role and registered name; 4 Jan G1; 8 Feb G2; 26 Feb G3; 30 Apr G4; 24 May day-180.
- "Not funded in these six months: Google Shopping and Performance Max, paid social, display and video, marketplaces and influencers."

### A6.5 What would have to change (INFERRED)
1. G1's "enquiry-to-collected-payment join" is the same join A5 asks for; landing it in UPI v4 sales tables (with product_key per quote line) makes per-product contribution computable for the money rule.
2. Pilot SKUs and "verified pages for the pilot SKUs" need product_key so that funnel tier, actual cost (owner-private) and search demand (UPI keyword family) can be read together.
3. The roadmap has no Spine/automation content; INFERRED: weekly read-outs and tripwires ("automatic action") would be Spine jobs with kill switches if automated.

---

## A7. Calc Link Handover (25 Nov 2026)

### A7.1 What it is
- Title: "Calc Link Handover" - "IT Sales Lead Tracker <-> FIN_Passwords_2026-Jul-23 · final, 25 November 2026" (FIN_Passwords_2026-Jul-23 is a spreadsheet title; no credential content is copied here).
- Status: **final handover; Codex accepted** - "Round 14: 23 of 23 checks, no open findings. Accepted version 0589e341." "Codex approved a live run for each of 5 real products." "Live script = accepted code ... Byte-identical in FIN_Passwords' script editor. Runs automatically on edits; no timer." DataTracker and FIN each hold the same 13 orders, linked one-to-one.
- Certificate: `C:\q\icqa\calclink_qa\out\20261125T131446308195Z-acceptance\acceptance.json`; live-test evidence `C:\q\icqa\calclink_qa\live_runs_20261125\`; verdicts `C:\q\icqa\calclink_qa\round13\RUNS_VERDICT.json`.

### A7.2 Components named
| Component | What A7 says | Identifier |
|---|---|---|
| IT Sales Lead Tracker (Google Sheet, Calculations tab) | Salesman enters Order Date, Customer Name, Supplier Name, SKU, Product Name, QTY, Offered To Kash (B), Buy Price (A), Customer Price Including VAT (C). | **SKU**; hidden **Line ID** |
| FIN workbook | Row created and linked via hidden Line ID; copies A->G, B->H, C->I; sets J (D, real supplier price) = G x F_EU until typed; FIN formulas compute Net GP; writes back only Final GP (K), Final GP % (L), GP Flag (M), Manager Approval (N). "No FIN cost figure is ever written to the tracker." | Line ID, FIN row |
| Price columns | A inflated supplier price shown to salesman; B price Sales Support offers; C customer price incl. VAT; D real supplier price "never shown" in tracker. | - |
| GP rule | below 10% RED (approval PENDING until "Approved"/"Rejected" in FIN column AD); 10-15% YELLOW; >=15% GREEN. | - |
| Script (Apps Script, INFERRED from "script editor" and "Runs automatically on edits") | Re-syncs within seconds on edit; DETACHED rows when FIN row already worked on. | - |
| DHL | "fetches a live DHL quote using the SKU's box from Shipping Cost Calculation, multiplied by QTY"; Total Import VAT = 20% x J x QTY. | SKU box |
| Size Finder (`C:\q\size-finder`, local git 890d767; certificate `C:\q\icqa\sizefinder_qa\out\20261125T110305643512Z-acceptance`) | Box size lookup order: (1) own MyDHL+ "Shipments" CSV exports in Downloads; (2) **UPI and the Keepa table**; (3) ITScope and Icecat; (4) the Keepa and Rainforest APIs. Fills only blank cells and labels each size. | SKU -> (INFERRED) EAN/ASIN for UPI/Keepa lookup |
| Code / QA kit | `C:\q\fin-calc-link` (local git 0589e341, 42 tests, HANDOFF.md); QA kit `C:\q\calclink-qa-kit` (6c96db1); working folder `C:\q\icqa\calclink_qa`. | - |

### A7.3 Flows, switches
- Flow: tracker edit -> script -> FIN row (G/H/I, J default) -> DHL quote -> import VAT -> FIN formulas -> K/L/M/N back to tracker. Event-driven, no timer.
- "Missing box size" -> "Awaiting shipping: no box size/weight".
- 25 Nov changes: "Total Import VAT" note removed; flag colours cover every row; Buy Price now means A; new column J Customer Price Including VAT; FIN row 14 date corrected to 25-Nov-2026; test rows deleted.

### A7.4 Decisions / open items
- Founder definitions of A/B/C/D price columns.
- Check: row 14 (founder's own AMD 5700X order, 75 units) now RED, approval pending; a FIN G value was overwritten (figures not copied).
- "Codex tests the code against simulated sheets. The live behaviour was proven separately on the real sheets."

### A7.5 What would have to change (INFERRED)
1. Calc-Link is keyed by SKU + Line ID only; it is the **only document that names UPI as a live consumer input** (Size Finder step 2). Making product_key central means the tracker SKU resolves to product_key, and box dimensions/weights come from UPI facts (A9 has `product_attribute_version` and D3/D24 package dims in A3).
2. The tracker orders are sales deals/quotes; UPI v4 `sales_deal` / `sales_quote` are the natural landing tables; the real supplier price (D) and GP are owner-private facts under RLS (never shown to the salesman - matches UPI owner-private rule).
3. No Spine involvement; event-driven Apps Script. INFERRED: if the Spine orchestrates, Calc-Link stays an edge app that emits signed events (outcome intake) rather than a Spine job.

---

## A8. Session summary 29 Oct - 17 Nov 2026 (Claude Code session 106090e9)

### A8.1 What it is
- Title: "Session summary: 29 October - 17 November 2026 (Claude Code session 106090e9)". Written 25 November 2026.
- Author: Claude (from 71 founder messages, 69 end-of-turn records, 23 context summaries). Earlier summary `../2026-11-13_session_106090e9/SESSION_SUMMARY.md` (Codex-accepted).
- Status: **session record, Codex-checked** - round 1 rejected (1 blocker + 5), round 2 accepted (3 smaller findings); all nine fixed; "Codex has not re-read the last three fixes". Cards: S:/q/session-summary-qa/. Re-checked 25 Nov: 38 PRs merged; assistant health. "Other sessions have worked on this project since 17 November, so the funnel, Spine and ITScope states may have moved."
- Confidentiality note: no ITScope prices, distributor names or ITScope-derived results; no keys.

### A8.2 Components named
| Component | What A8 says (with "where it stands" date) | Identifier |
|---|---|---|
| Adapters (Keepa, DataForSEO, Apify, TikHub, Rainforest) | Code written by another Claude session. 29 Oct audit: canonical stack merged but "FMS, the Spine, the provider proxy and the CRM passport routes still used older stacks"; 28 Oct live run verified 6 of 58 cases; daily Keepa refresh failing in all six markets since 26 Oct. Strategy (9-10 Nov): "each provider is called on a schedule that depends on the product's funnel tier". Build: per-provider tier refresh schedule, **Amazon-B2B PR 215**, 65 tests, merged 12 Nov, "behind a switch that is off". 13 Nov: Keepa store newest fetch in all six markets 10 November. | funnel tier per product |
| FMS (My Scraper database) | Price rule: "ITScope does not outrank FMS. The lowest landed cost among sellable offers wins." Safety rule: missing ITScope offer does not delete stored offer unless list proven complete. Migrations 050-052 applied in My Scraper; nine `itscope_*` tables with RLS on. 13 Nov: UK feeds 16 on/19 off, EU feeds 13 on/2 off; Qogita daily download 251,844 offers; no ITScope offer landed; missing staleness row and feed-source / Supplier Locations rows (gates G4, G5). | EAN (INFERRED) |
| app.envision_catalogue_status | Created in the CRM database (Amazon-B2B **PR 237**), filled daily by the MOQ run, "so the ITScope planner knows which Envision products matter". | Envision product (INFERRED SKU/EAN) |
| ITScope API | 29 Oct: Codex build incomplete (244 files, ~15 worth keeping); change-log rows 489-491. 10 Nov fetch executor "calls ITScope for funnel products under the token budget", 704 tests, **Scraper-app PR 30**; PR 31 (landing recovery, Envision rows, coverage report, hourly schedule); 12 Nov migrations, read-only `itscope_funnel` login, Railway service **itscope-fms-sync** (hourly, `ITSCOPE_LIVE=1`, UK proxy); PR 32 two offer rules fixed; PR 33 ITScope plans IT products only (156,667 funnel products leave its plan; backlog 198,945 -> 42,280). Token budget 5,000 calls/month (4,500 usable); "Refresh by tier: hourly for the top tier and live Envision products, daily for Tier 1, weekly for Tier 2, every 30 days for Tier 3." 13 Nov: service runs but refuses to call ITScope (two API facts still listed unconfirmed in code). Live sample workbook "for 50 of our EANs (product barcodes)" stays on this PC. Trial data delete script `S:/q/itscope-trial-eval/kit/delete_trial_data.py --delete` (run status unchecked). | **EAN**; funnel tier |
| Qogita API | Hourly refresh for hottest non-IT products, **Scraper-app PR 34**, off by default; needs a free test download and Railway service **qogita-fms-hot**. Split IT (ITScope) vs non-IT (Qogita), same tier logic; strategy `reports/itscope/20261112_design/FUNNEL_SOURCE_GROUPS_STRATEGY.md`. | funnel tier; EAN (INFERRED) |
| Funnel | 29 Oct: "merged but never proven live. The CRM product list (app.ranked_product) had no scheduled writer." **Amazon-B2B PR 214** (merged 12 Nov): funnel landing safety, ranked list built from the funnel, Keepa freshness check, freshness report; five defects caught incl. a ranked-list switch-over "that would have deleted about 22,000 B2B lead rows per market". **"Tier field: the product's tier is app.product_funnel.tier, with its history in app.product_funnel_history."** Offline replay reproduced reference funnel build exactly (2,969,113 rows). 13 Nov: only stored funnel run is from 11 October (before strict tier rule); daily rebuild skipped because "the writer login is not set on the crm-sync service (gate G6)"; under strict rule 14 product-market rows qualify (UK 11; DE, ES, IT one each); France blocked on unsigned fees (654 rows); CRM product list last written 28 September. | product x market |
| Envision Tier check (12 Nov) | 49 listed products Tier 1 in stored funnel; strict rule that day: one. T0 or T1: 81 store listings (77 distinct products) in either stored funnel or recompute; only 10 stay T0/T1 on that day's data. Report `reports/t2x_envision/funnel_t1_20261112/ENVISION_LISTED_T1_CHECK.md`. | store listing <-> funnel product |
| Spine | 29 Oct: "merged, but it did nothing end to end. Migrations 0094 to 0101 were applied live but still filed under proposed/." Rule: "a Spine child write must check the scheduler lease." Build (10 Nov, in PR 214): **Spine Stage 1**, "runs the funnel chain once per market per day"; Codex rejected twice; last fix not re-reviewed. Design doc `reports/itscope/20261112_design/ITSCOPE_FUNNEL_SPINE_DESIGN.md`. 13 Nov: not running in production; of 19 Spine and scheduler objects in the CRM only two seed tables hold rows; open gates **G10** (scheduler login and grants), **G11** (the host), **G12** (policy row and two switches), **G8** (ranked list cutover). | market |
| Ecosystem Codex QA | Prompt `qa/eco-full-qa-20261110/CODEX_ECOSYSTEM_FULL_QA_PROMPT.md` (111/111 validator), 100 units incl. Intelligence Chain and forecasting (Chronos-2, AutoGluon, DoWhy), Spine, Funnel, ranked list, Keepa, Media360, five adapters, CRM, storefront, FMS with ITScope executor, seven E2E chains. Six launches on S:/q/eco; paused at run 6 (11 Nov); all 100 units not run. | - |
| Langfuse / LangSmith | yousell Langfuse tracing moved to OTLP (**yousell PR 316**, live on Railway **exsel-backend** and Netlify **exsel.ai**, 14 Nov; PR 317 verify scripts). LangSmith project `exsel-stateful-commerce-workflow-os` exists but agent graph file is a stub; only LangGraph running is the forecasting service. Assistant sends each exchange to Langfuse (yousell OTLP module) and LangSmith (new writer `services/envision-assistant/src/tracing/`); project `envision-assistant`; both in the US; retention unknown; no per-person delete procedure. Redaction of emails, phones and (PR 322) person names. Voice notes never stored. | - (no product id) |
| Envision assistant | Strategy v1-v4.2 (PRs 274, 275, 278, 280); build spike PR 285 (`reports/envision_chatbot/p2_spike/P2_BUILD_DECISION_RECORD.md`); standalone service reusing 11 yousell modules; **yousell services/envision-assistant (PRs 318-321)** on Railway in the EU with own Redis and Qdrant; LangGraph.js graph, state in Redis; nightly catalogue load 02:30 UTC (products only); photo index rebuilt by hand (~$1.40/run, Voyage). WordPress bridge (**Amazon-B2B PRs 294, 304**): signed catalogue search and export, visitor sessions, live price and stock, order status by one-time code, basket confirmation, "forget me". Indexes: 7,679 products, 6,272 photos (16 Nov). Widget (PRs 318, 320, 328) live for all visitors 17 Nov; PR 323/yousell PR 322 second slice; voice PR 327; privacy notice PR 331 (section 14). Health 25 Nov: up, AI ready, Redis connected, voice on. | WooCommerce catalogue product (INFERRED) |
| Exsel Shield | 1.2.2 on Envision allows microphone on envision-connect.com only; other sites still 1.2.1. | - |
| Other Envision store work | Email footer PR 265; 13 emails rewritten PR 268; DHL tracking PR 314 (staff paste tracking numbers; customers get links; assistant can report). | order |
| yousell platform faults (not fixed) | Dead AI provider keys; retired models; LangSmith switch "TRUE" ignored; `EXSEL_ALLOW_PAID_PROPRIETARY_AI` unset; AI router faults; usage log in research database. | - |
| AI providers | Groq, Voyage AI, Langfuse, LangSmith ("four US providers"); Letta and Redis among pasted keys (to rotate). | - |

### A8.3 Gates and switches (state as last checked)
| Gate / switch | Meaning (A8) | State |
|---|---|---|
| PR 215 tier schedule switch | per-provider tier refresh | off (13 Nov) |
| G4, G5 | ITScope staleness row; feed-source / Supplier Locations rows | open (13 Nov) |
| G6 | funnel writer login on crm-sync | open - daily funnel rebuild skipped |
| G8 | ranked list cutover | open |
| G10, G11, G12 | Spine scheduler login/grants; host; policy row + two switches | open |
| `ITSCOPE_LIVE=1` | itscope-fms-sync | set, but code refuses calls |
| Qogita hot refresh | PR 34 | off by default |

### A8.4 Rulings recorded (dates)
- 9-10 Nov: Fable for strategy, Codex for QA, Opus for the build. 10 Nov: Antigravity out of the ecosystem QA. 11 Nov: drives F:, G:, J: off-limits; S: for scratch. 12 Nov: ITScope permits any use during the trial (cost not copied). 14 Nov: leave the other session's cookie banner; do not recode anything that exists in git. 16 Nov: leave pasted keys (founder rotates later); trade accounts need no approval step; store DHL tracking numbers. 17 Nov: allow microphone on Envision; publish privacy section.
- Open items list 1-23 (data platform, security rotations, assistant agreements/retention/DPIA, yousell faults, photo index).

### A8.5 What would have to change (INFERRED)
1. **The tier currently lives in `app.product_funnel.tier` / `app.product_funnel_history` (CRM database)**. Landing it in UPI as A26.03 `funnel_tier` means a producer that reads the funnel run and writes a bitemporal fact per product_key x market; the funnel's own key (product x market, INFERRED ASIN x market) must resolve to product_key. Funnel staleness (only run 11 Oct; G6 open) means the first UPI tier facts would carry an 11 Oct business time unless G6 is closed first.
2. Three schedulers consume tier independently: PR 215 adapter schedule, ITScope planner (Scraper-app PR 30/31/33), Qogita hot refresh (PR 34). With the Spine as orchestrator these become one tier-driven Spine schedule reading tier from UPI, with the shared monthly ITScope cap the doc already asks for.
3. Spine Stage 1 ("funnel chain once per market per day") is the natural first Spine job to also write UPI tier facts; blocked by G10-G12.
4. `app.envision_catalogue_status` (CRM) duplicates what UPI `context_store` / `ent_listing_product` would hold; it should key on product_key.
5. Assistant catalogue (7,679 products, Qdrant) and WordPress bridge are keyed by store product; adding product_key to the nightly load would let the assistant answer from UPI facts (only if the founder wants that; A1 says "S17 no on-site assistant").

---

## A9. UPI Database: final handover (24 Nov 2026)

### A9.1 What it is
- Title: "UPI Database: final handover". Header: "Amazon-B2B · main f2c05497 (PR 382) · 24 Nov 2026". Full handover: `docs/handover/UPI-Database-Final-Handover-2026-11-24.md`.
- Status: **handover**. "v4 -> v9e + web m1 + finder merged (PR 382)"; "Full chain verified on disposable PostgreSQL 16"; header badge "Above v4: not applied to a live database"; the Production state section says "Applied to production on 24 Nov 2026, 17:38 UTC ... The founder authorised the apply in chat; there was no Codex QA." (see contradictions).
- Scale: 177 tables in the 21-file chain; 194 function definitions (154 distinct); 21 typed context families; 173 registered typed components; 1,663 components in 583 fields; 393 components with a live producer.

### A9.2 Layers (load order `research/catalogue/UPI_LOAD_ORDER.json`, loader `scripts/upi/load_chain.py`)
| Layer | File | Content |
|---|---|---|
| v4 Identity spine (34 tables) | upi_schema_contract_v4.sql | product_key, key_state, product_display (Universal ID), identifier_registry, identifier_status, evidence_edge, id_event, proposal, decision, product_relationship, observation, observation_attribution, supplier_offer_obs, own_stock_obs, market_obs, listing_state_version, content_version, product_attribute_version, sales_quote/order/payment/refund/goods_return/cancellation/deal, extract_manifest, source_record_version, rejected_row, field_mapping, compliance, trial_purge_receipt. **Live on DM CRM since 2026-11-17.** |
| v5 Product definition and fact store (50 / 13 fn) | upi_schema_contract_v5_product_definition.sql | pdef_* (release, field, component, grain, source_binding, ...), ent_market, ent_store, ent_listing, ent_listing_product, ent_supplier, ent_offer, ent_brand, ent_lane, access_scope, fact_context, fact, fact_element, acquisition_call, fact_evidence, fact_derivation, fact_input. |
| v5 Semantic contracts (15 / 28) | upi_schema_contract_v5_semantic_contracts.sql | field/component contracts, bindings, QA packages, replay authorisation, fact_occurrence, fact_execution_receipt. |
| v6 Typed context base and trial runs (10 / 18) | upi_schema_contract_v6_typed_contexts.sql | typed_context_identity, ent_account, account_reporting_period, f2_trial_run + purge receipts. |
| v6 Finder captures (2 / 8) | upi_schema_contract_v6_finder_members.sql | finder_capture, finder_member. |
| v7 Observation owners (4 / 13) | upi_schema_contract_v7_observation_owner.sql | owner components/groups, effective-owner resolver. |
| v8 Owned business entities (4 / 6) | upi_schema_contract_v8_owner_relationships.sql | ent_legal_entity, ent_supplier_arrangement, ent_owner_relationship. |
| web (4 files) | upi_matrix_web_draft_catalogue.sql, _source_reviews.sql, _compatibility.sql, _reader_bridge.sql | reader bridge: "CRM session to one owner-scoped reader role and tenant; loads only when app.resolve_session exists" (`web_matrix_reader_binding`). |
| v9a Typed families and capability registry (15 / 53) | upi_schema_contract_v9a_typed_families.sql | typed_context_family, context_account/variant_account/legal_entity/owned_variant_legal_entity/supplier_arrangement, pdef_typed_capability_*, pdef_semantic_capability_binding. |
| v9b Import entries and customs bonds (7 / 8) | upi_schema_contract_v9b_import_bond.sql | ent_import_entry(+line), ent_customs_bond(+period, coverage), context_import_entry, context_bond_coverage. |
| v9c-1 Owned plans (3 / 6) | upi_schema_contract_v9c1_owned_plan.sql | ent_owned_plan, **context_owned_variant_market** (-> ent_lane, ent_market, ent_owned_plan, product_key; + ent_forecast_issue). |
| v9c-1b Forecast identity (1 / 2) | upi_schema_contract_v9c1b_forecast_identity.sql | ent_forecast_issue; "the 27 held forecasts enabled (capability 86)". |
| v9b-2 Continuous-bond policy (4 / 9) | upi_schema_contract_v9b2_bond_policy.sql | bond_policy, ent_import_entry_dtf, bond lineage. |
| v9c-2 Public and mixed families (13 / 8) | upi_schema_contract_v9c2_families.sql | ent_lot, ent_market_seller, ent_party(+role), ent_content_item, ent_keyword and contexts. |
| web m1 (2 / 3) | upi_matrix_web_m1.sql | web_component_hold (HELD register), web_product_public_link. |
| finder (1 / 2) | finder_resolution.sql (scripts/upi/finder_resolve/) | finder_resolution: RESOLVED, PROPOSED, AMBIGUOUS, UNRESOLVABLE ("Finder ASIN to UPI"). |
| v9d (0 / 0) | upi_schema_contract_v9d_additions.sql | accepts '#N<digits>' component additions. |
| v9e Seven more families (9 / 4) | upi_schema_contract_v9e_families.sql | ent_region, context_store, context_supplier, context_lane, context_shipment, context_selling_policy, context_region_event, context_relation_member. |
- `upi_schema_contract_v3.sql` is an older draft, not loaded; v4 serving views, indexes and master link files are live with v4 but not in the chain.

### A9.3 Typed context families (rows of `upi.typed_context_family`)
account_period (v6, raw only, 0), account (3), variant_account (4, all with product), legal_entity (10), owned_variant_legal_entity (3), supplier_arrangement (14; 13 with product), import_entry (9), bond_coverage (3), **owned_variant_market (OWNED VARIANT x MARKET x TIME, 40 components, all 40 with product: "Owned plans and claims (13) + forecasts enabled by v9c-1b (27)")**, lot (2), market_seller (10, PUB), party (24), content_item (6), keyword (4), store (13), supplier (4), lane (1), shipment (10), selling_policy (1), region_event (1), relation_member (11; 6 with product). Total 21 families, 173 components, 72 with product. "Public families reach a product only through web_product_public_link."

### A9.4 Identifiers and storage rules
- Central identifier: `upi.product_key`; Universal ID in `product_display`; all other identifiers (ASIN, EAN, etc., INFERRED from "identifier registry and census evidence graph") in `identifier_registry`; Finder resolves ASIN -> product_key.
- Web API: `apps/crm_web/app/lib/server/upiMatrix*.ts`, page `/upi/[universalId]`.
- Rules: every fact keeps business time and knowledge time; owner-private rows visible only to readers scoped to that owner (RLS); "A typed value is admitted only if its context has exactly the registered key set of a sealed capability bound to its release"; trial runs purged as a whole graph with a receipt.

### A9.5 Producers and paid run
- P1 producers: KEEP_LIVE 393 · KEEP_MANUAL 106 · KEEP_EVIDENCE_ONLY 6 · TODO_LATER 1,158 (NO_SOURCE 236, ADMISSION_PATH 236, INPUTS 215, RULE_TABLE_UNSOURCED 212, CONTRACT 122, PAID_CALLS 94, FOUNDER_SUBJECTS 25, US_FEE_TABLES_SELLER_CENTRAL 18). `run_all.py --offline --chain --grain-rulings`: errors 0, not_run 0.
- Paid run: about $5.77 cash (Apify ~$3.80, DataForSEO ~$1.90, TikHub $0.07) + 50 Rainforest credits + 50 Keepa tokens. TikHub balance ran out (HTTP 402); Apify reached $29 monthly cap; DataForSEO 12 of 28 endpoints FAILED; Rainforest only type=product (50 ASINs); Keepa /product 50 ASINs (historicalVariations absent). Slickdeals Apify actor returned 0 deals (RSS adapter works).
- S1: 16,212 entries (MAPPED 2,016, PROPOSED_ADDITION 5,927, EXCLUDED 6,765, BLOCKED 1,477 - EXSEL 1,475, Keepa 2 - REVIEW 27). C1: 1,663 component contracts, 1,251 COMPLETE, 412 with gaps.
- Rulings in force: continuous bond 10% of prior-12-month DTF, min $50,000; forecast identity; C1 29 rulings (source precedence SP-01, units as stated, percentages as fractions, ISO 4217); grain 241 rulings (33 wait on unbuilt grains).

### A9.6 Production state (24 Nov 2026)
- Target: "the DM CRM Supabase project, reached through CRM_ADMIN_DATABASE_URL" (env var name only), PostgreSQL 17.6, 27 GB. Procedure `research/catalogue/upi_prod_apply/apply_prod.py` (dry run 14.7 s, real apply 13.9 s, one transaction).
- Before/after: upi tables 34 -> 177; views 7 -> 11; functions 0 -> 153; families n/a -> 21; observations 7,344,665 (unchanged); product keys 668,063 (unchanged).
- "Only the schema is applied. No v5+ facts, capability registrations or reader bindings exist yet; every producer ran in disposable labs." /upi page not checked against this database. No file-level backup (pg_dump 16 vs server 17). Rotate the DM CRM database password (appeared in a local session log).

### A9.7 Outstanding items (57; selected, exact)
- Run the 393 KEEP_LIVE producers against production; accept a production semantic release; register the v9e capability (173 components), seal it, bind it to that release (needs `upi_reviewer` running `register_typed_capability` and `bind_semantic_capability`).
- Provision a reader bridge per real tenant: NOLOGIN NOSUPERUSER NOBYPASSRLS role `upi_web_*`, one single-tenant `access_scope` row, `web_matrix_reader_binding` per workspace and user. "No mappings exist outside the demo."
- Finder: no 'register identifier' proposal kind (writes kind='promote', from_key NULL); loader role has no grant on `upi.proposal`; reruns do not re-resolve after a decision.
- `upi.web_component_hold` ships empty.
- Internal producers: "Only 3 of the 170 rows surveyed in the internal fragment are live ... No local CRM or FMS store was read. The FairShipper, ad-account and own-store analytics sources do not exist."
- 33 grain rulings wait on unbuilt grains incl. "OUR OFFER x MARKETPLACE x TIME", "SELLER ACCOUNT x LISTING x TIME", "STORE x TIME (3)".
- Owner-mode overrides to confirm (16 components incl. shipment and supplier).
- Process: no Codex QA on the finish run; global AI Code Change Log has 0 rows for 'upi-finish' / 'PR 382'.
- Carried from v4 handover (2026-11-18): replacing legacy `inventory.master_product` (D7): "2,779 legacy rows have no product, and there are live writers, four foreign keys and three dependent views"; 47 open merge proposals, 66 review rows on HOLD; unplaced source rows (market 15,136 identifier pairs; offers 41,005 unresolved and 1,147 ambiguous; listings 12,605 unresolved and 1,289 conflicts); registry freshness = census 20261117T035205630Z; founder decisions D2b, D3-D7 and marketplace M1-M9 open.

### A9.8 What would have to change (INFERRED)
1. **A26.03 `funnel_tier` is not mentioned anywhere in this handover** (no "tier", "funnel" or "A26" string). Its home is most plausibly the `owned_variant_market` family (OWNED VARIANT x MARKET x TIME, already product-keyed) or a MARKET-grain listing context; either way the component must be in a reviewed capability, and "a typed value is admitted only if ... a sealed capability bound to its release" - so in production **no tier fact can be admitted until a semantic release is accepted and a capability containing A26.03 is registered, sealed and bound** (none exist live as of 24 Nov).
2. Funnel rows reference the funnel's own product identity; with 41,005 unresolved offers and 12,605 unresolved listings in the v4 loaders, some funnel products will have no product_key; T4 semantics and the finder resolution pass would need to agree.
3. The Spine would need to run the UPI producers (P1 393 KEEP_LIVE) on schedules; `scripts/upi/load_chain.py` "refuses any non-loopback host", so production producer/apply runs need a reviewed procedure - a natural Spine job type with receipts.
4. Every CRM consumer (`/upi/[universalId]`, product pages, Funnel UI) needs reader bridges per tenant before it can read owner-private facts.
5. `inventory.master_product` (named as a target in A1's component contract) must be cut over (D7) before UPI is the single centre.

---

## X. Cross-document analysis

### X.1 Contradictions and tensions between documents
| # | Topic | Document A says | Document B says | Note |
|---|---|---|---|---|
| 1 | On-site assistant | A1 p.14/p.24: "S17 no on-site assistant reportedly approved"; "No on-site assistant ... is authorized" (25 Oct) | A8: Envision assistant built and "live for all visitors" 17 Nov; health OK 25 Nov | Later founder direction superseded A1 (INFERRED). Integration map must show the assistant as live. |
| 2 | Migrations 0094-0101 | A1 G02: placed under proposed/, live state UNVERIFIED (24-25 Oct) | A8 (29 Oct audit): "applied live but still filed under proposed/" | A8 is later and claims live; repo placement still misleading. |
| 3 | Funnel serving writer | A1 G13: serving projector `persistEvaluation -> projectMarket` exists and writes `app.ranked_product` | A8: "The CRM product list (app.ranked_product) had no scheduled writer"; last written 28 September; only funnel run 11 Oct | Code exists, invocation/host missing (consistent with G06/G13 "unwired"). |
| 4 | Gate naming "G" | A1 G01-G15 = Spine audit findings | A8 G4/G5 (ITScope), G6 (funnel writer), G8, G10-G12 (Spine go-live); A6 G0-G4 = marketing money gates | Three unrelated G-namespaces; the Integration Map must prefix them (e.g. SPINE-G06 vs GOLIVE-G6 vs MKT-G0). |
| 5 | Product Success / tier vs Envision scope | A5 Product Success Score uses tier; A8 Envision check: 81 listings T0/T1 in stored funnel or recompute, only 10 hold on 12 Nov data | A4 prices a fixed "36-product scope" with no tier criterion | Envision's priced set is not tier-derived. |
| 6 | The ×F_EU factor | A4 engine v3: "Real cost ×F_EU EU / ×F_UK UK" | A5 blocker 2: "gross profit uses the actual supplier price, not F_EU × price" (v3.2 overrides v3.1); A7: FIN J (real supplier price) defaults to "G × F_EU until you type the real supplier price" | Three different uses of F_EU; A4 (24 Nov, live engine) and A5 (24 Nov, approved strategy) appear to conflict unless A4's factor is a cost uplift/haircut on a different base (unresolved; INFERRED). |
| 7 | Guest trade enquiry | A5 (24 Nov): "/trade-enquiry/ still requires sign-in" (blocker 5) | A6 (24 Nov live check): "reachable without sign-in in the probe" | Same day; A6 is a live probe, A5 a carried claim. |
| 8 | Netherlands selling model | A5/A6: "Netherlands orders are by confirmed quotation" | A4: NL price plugin - "NL buyers see the NL price; without one, NL delivery is enquiry only"; NL price on 28 products; WooCommerce sells to GB/NL. A3: "Sold by Envision Connect BV", "Delivery from the Netherlands" | NL buyers can see prices on 28 products per A4. The legal seller (BV, NL) vs "UK online store" also needs one statement. |
| 9 | Reviews | A3: customer reviews "Switched off under the no-reviews rule" | A5/A6: "Ask for honest reviews after verified delivery" | Collecting vs showing; not strictly contradictory but needs a ruling for PDP. |
| 10 | ITScope in production | A8 (13 Nov): itscope-fms-sync refuses to call ITScope; "No ITScope offer has landed in FMS" | A4 (24 Nov): hourly pricing uses "ITScope + Qogita offers"; A7: Size Finder uses ITScope | Either ITScope went live after 13 Nov or pricing calls ITScope by another path (unverified). |
| 11 | Keepa freshness | A8: Keepa store newest fetch 10 Nov (all six markets); daily refresh failing since 26 Oct | A4: hourly "Keepa refresh" inside pricing (24 Nov) | Different Keepa paths (store vs per-job). UPI observations count unchanged at apply. |
| 12 | UPI production state | A9 header badge: "Above v4: not applied to a live database" | A9 Production state: applied 24 Nov 2026 17:38 UTC | Internal contradiction in A9; production-state section is the more specific (and later) statement. |
| 13 | UPI function count | A9: "194 function definitions (154 distinct)" | A9 production: functions 0 -> 153 | Off by one (INFERRED: one function only loads when `app.resolve_session` exists, or similar). |
| 14 | Live pricing code commit | A4: "Hourly run folder E:/t2x-env/moq-run moved to 2e2138c8 at 15:33" | A4 section 4: "E:\t2x-env\moq-run at main b33a7f25"; header "main 7b653d68" | Three commits for the same checkout in one document. |
| 15 | inventory.master_product | A1 component contract names `inventory.master_product` as a target store | A9 D7: plan to replace it (2,779 rows with no product, live writers) | Two different "centres" for product identity. |
| 16 | Workspace / tenancy | A1 contract: every merch.* and catalogue.* row carries workspace_id; G12: FMS DB has no workspace column | A9: owner-scoped RLS via access_scope and reader bindings; "No mappings exist outside the demo" | Three tenancy models (workspace_id, FMS global, UPI owner/tenant). |
| 17 | Model authority | A1: TabFM "sole merit scorer" (proposed); AutoGluon/Chronos-2 forecast; DoWhy absent from contract | A8 eco QA scope lists Chronos-2, AutoGluon, DoWhy (no TabFM); A8: "The only LangGraph actually running there [yousell] is the forecasting service" | TabFM appears only in A1; unresolved. |
| 18 | Adapter production wiring | A2 C03: no production bridge to the new adapter package | A9: adapters used as UPI producers only "in disposable labs" | Consistent: no live adapter -> UPI path. |
| 19 | Tier widths | A1 p.5 per-market widths (e.g. DE 10/50/400) | CHECKED-ON-DISK config/funnel_tiers.json `version` "funnel-tiers-v5-2026-10-21": DE T0 10 / T1 50 / T2 400 (matches); its `_doc` text still describes generic "T1 the next 100; T2 the next 1000"; `_admin_controls_doc`: `app.funnel_control` "is authoritative when migration 20261021_0101 is present" and the JSON is only the seed/fallback | For A26.03 the authoritative tier-size source is `app.funnel_control` (DB), not the JSON, when 0101 is live (A8 says 0094-0101 applied live). |
| 20 | Tier semantics in schedules | A1: T3 includes qualified overflow and failed evidence; T4 = unmatched supplier identity | A8 ITScope schedule: "every 30 days for Tier 3", T4 not scheduled | T4 (no supplier identity) cannot be ITScope-refreshed by definition; consistent but worth labelling. |

### X.2 Components mentioned in only one document
| Component | Only in | Note |
|---|---|---|
| TabFM, EDMC, Theme2Exsel seams (`theme2exsel_slot_items`, `theme2exsel_pdp_blocks`, `theme2exsel_destination_offer`), merch.* / catalogue.* schemas, ACP JSONL feeds, P2P passport chain (`app.job_run`, `app.passport_source_receipt`), `public.fms_run_requests`, `app.managed_job_queue`, `spine_delivery_batch`, ExselDataMatrix | A1 | Platform/merchandising layer exists only in the Oct handoff (proposed). |
| live_pull CLI, field_catalog.json, ProviderPull, ProxyTransport `/forward`, scraper.exsel.ai | A2 | |
| Media-360 302-field contract (as a page contract), GS1 Digital Link, EPREL, DPP, punchout cXML/OCI, staff 360 panel | A3 | Media360 also as commands in A1 and eco QA unit in A8. |
| Apps Script DHL quote web app, MOQ.gs, VAT_Link.gs, envision-nl-price.php, set_prices_hourly.py, moq_daily.py, Envision-Hourly-Pricing / Envision-MOQ-Daily / Envision-Hourly-Stock tasks, VIES | A4 | |
| Stape, Yoast, IndexNow, Google Consent Mode v2, Facebook for WooCommerce, Merchant Center, Microsoft Merchant, Bing Webmaster Tools, Product Success Score, Amazon Business, Bol | A5 | Exsel Consent and OpenAI pixel also in A6. |
| Google Keyword Planner, Royal Mail, OpenAI Instant Checkout / Google UCP / Perplexity merchant / Copilot Checkout | A6 | |
| IT Sales Lead Tracker, FIN workbook, Size Finder, MyDHL+ Shipments CSV | A7 | Only document naming UPI as an input consumer. |
| LangSmith, Langfuse, Groq, Voyage AI, Qdrant, Redis, Letta, Exsel Shield, WordPress bridge, `app.envision_catalogue_status`, itscope-fms-sync, qogita-fms-hot, crm-sync (G6), exsel-backend, Netlify exsel.ai, My Scraper DB `itscope_*` tables | A8 | Railway also in A1/A2; Netlify also in A1 (CRM Netlify env). |
| DM CRM Supabase (named), `CRM_ADMIN_DATABASE_URL`, finder_resolution, typed families, bond policy, FairShipper (as missing source) | A9 | |
| Hostinger | A1, A5 only | |
| Icecat | A3, A7 only | |
| Resend | none of the nine | Not mentioned anywhere; any Resend role must come from another packet. |
| Supabase (by name) | A9 only | A8 calls the databases "CRM database" and "My Scraper"; INFERRED both are Supabase projects. |
| WordPress (by name) | A8 only | WooCommerce in A1, A4, A5, A6. |

### X.3 Product identifiers by component (consolidated)
| Component | Identifier(s) used | Source doc |
|---|---|---|
| UPI | `product_key`; Universal ID (`product_display`, page `/upi/[universalId]`); `identifier_registry`; finder ASIN -> product_key | A9 |
| Funnel | product x market; tier in `app.product_funnel.tier`; identity "Product/GTIN/ASIN x marketplace" | A1, A8 |
| Ranked list | `app.ranked_product` (score column `app.ranked_product.score`) | A1, A8 |
| Keepa | ASIN, EAN or Amazon URL admitted; Keepa store `keepa_static`/`keepa_dynamic` | A1, A2 |
| Rainforest | ASIN (URLs reduced to ASIN) | A2, A9 |
| DataForSEO | ASIN (merchant), keyword | A2 |
| Apify | asin+market (SELLERS), keyword (search actors) | A2 |
| TikHub | keyword + market | A2 |
| FMS / supplier offers | supplier offer x destination x currency x time (INFERRED EAN match) | A1 |
| ITScope | EAN ("50 of our EANs (product barcodes)") | A8 |
| Qogita | INFERRED EAN/GTIN | A8 |
| Product page (Theme2Exsel / envision-connect.com) | EAN/GTIN, MPN/part number, icecat_id, sku, external_seller_id, feed id; staff layer ASIN/parent ASIN/EAN bridge | A3 |
| WooCommerce store | INFERRED WooCommerce product id; postmeta `regular_price`, `ff_price_ex_ship`, `ff_ship_unit_ex` | A4 |
| Pricing job | "36-product scope", MOQ sheet rows | A4 |
| Merchant feeds | GTIN | A5, A6 |
| Marketing / CRM enquiries | manufacturer part number; server-created enquiry ID; shared event ID; UTM | A5, A6 |
| Calc-Link | SKU + hidden Line ID | A7 |
| Size Finder | SKU -> UPI / Keepa / ITScope / Icecat / Rainforest lookups | A7 |
| EDMC / Theme2Exsel | site_id, workspace_id, edition, slot_id, pool_version, product, offer | A1 |
| Envision assistant | store catalogue product (7,679), photos (6,272) (INFERRED WooCommerce id) | A8 |
| app.envision_catalogue_status | Envision product (INFERRED SKU/EAN) | A8 |
| Intelligence Chain | product x market x cutoff x feature/model version; `app.intelligence_forecasts` | A1 |
| UPI forecasts | forecast issue record + explicit target (v9c-1b) | A9 |

### X.4 Switches and gates relevant to UPI-centre / Spine-orchestrator (consolidated, last known state)
| Switch / gate | State | Doc |
|---|---|---|
| `FMS_SPINE_ENABLED` | source default 0 | A1 |
| managed tick ports `managedAdapters({})` | empty -> every adapter DEFERs | A1 |
| control_switch 'managed_jobs' | no UI | A1 |
| PR 215 per-provider tier schedule | merged, off | A8 |
| Spine Stage 1 (PR 214) | merged, not running; G10/G11/G12 open | A8 |
| G6 funnel writer login on crm-sync | open; funnel last run 11 Oct | A8 |
| G8 ranked list cutover | open | A8 |
| `ITSCOPE_LIVE=1` (itscope-fms-sync) | set; code refuses calls (13 Nov) | A8 |
| Qogita hot refresh (PR 34) | off | A8 |
| `EU_ROUTES_LIVE` | False | A4 |
| `APPLY_DEMAND_PRICING` | unwired (shadow) | A4 |
| Envision-Hourly-Stock | disabled since 19 Nov | A4 |
| UPI semantic release / capability / reader bindings | none in production | A9 |
| UPI producers against production | not run (labs only) | A9 |
| Reviews on PDP | switched off | A3 |
| OpenAI pixel debug | on (to switch off) | A5, A6 |

### X.5 Named websites and domains
| Domain | Docs | What each doc says (target market, business model) |
|---|---|---|
| envision-connect.com | A3, A4, A5, A6, A8 | A5: "Envision Connect sells IT hardware to trade buyers. The online store serves the UK; Netherlands orders are by confirmed quotation"; B2B trade (MSPs, IT resellers, integrators, procurement teams) in UK and NL; guests see "Price on enquiry", signed-in trade buyers see prices and check out; internal price target 10% below Amazon incl. VAT with delivery included; MOQ sized for ~£250 net margin; ~7,439 products re-categorised 11 Nov. A4: WooCommerce sells to GB/NL only; UK priced 36-product scope (30 priced); NL price plugin. A3: "Sold by Envision Connect BV", "Delivery from the Netherlands", card and bank transfer. A6: marketing roadmap 24 Nov 2026 - 24 May 2027, £0 ads Black Friday. A8: assistant live (chat, search, voice), Exsel Shield 1.2.2, 7,679 products indexed. |
| envisionconnect.shop | A5, A6 | "a second live store under the same company identity, with about 3,400 quote-only products including non-IT lines"; role (redirect, noindex, separate brand) to decide; founder by 18 Dec (A6); risk AI assistants cite it. |
| scraper.exsel.ai | A2 | HTTP service URL; FMS `base_url_fallback` in config/fms_input_source.json:10 of the cached Amazon-B2B checkout (the Scraper/FMS service). |
| exsel.ai | A8 | Netlify front end of the yousell platform (Langfuse OTLP fix live there and on Railway exsel-backend). |
| Exsel client workspaces / "the founder's sites" | A1 | Platform tenancy: "Serve the founder's sites and potential Exsel client workspaces"; commercial packaging a founder decision; services domain (S9) "still a founder choice"; ~582 vs 920 services orders and GBP99/GBP49 package difference to verify (no domain named). |
| AI assistant referrer domains: chatgpt.com, perplexity.ai, claude.ai, gemini.google.com, copilot.microsoft.com | A5 | Not our sites; classified as "AI assistant" referrals in enquiry emails (consent-gated). |
| Hostinger dashboard domain | A5 | Hosting entry to check (document root, redirects) before changing; INFERRED Envision WordPress host. |
| Sending domain (unnamed) | A5, A6 | SPF/DKIM/DMARC to confirm before outreach. |
| Not found in the nine documents | - | fairfields.shop, any Resend domain, theme2exsel host domains. |

### X.6 Cross-cutting changes needed for "UPI product_key at the centre, Spine as orchestrator" (INFERRED synthesis)
1. **Identity bridge first.** Every consumer keys on something else: Funnel (product x market), ranked list, store (WooCommerce id / SKU), pricing (36-product scope), Calc-Link (SKU + Line ID), feeds (GTIN), adapters (ASIN/EAN/URL/keyword), ITScope (EAN), EDMC (site/slot/pool). Each needs a resolver to `product_key` via `identifier_registry` + `finder_resolution`, and the finder gaps in A9 (no register-identifier kind, no grant on `upi.proposal`, no re-resolution) block that at scale.
2. **Tier landing (A26.03).** Source today: `app.product_funnel.tier` (+history), sized by `app.funnel_control` (DB) with config/funnel_tiers.json as seed; last stored run 11 Oct; G6 open. UPI side: no production release/capability/binding; component not named in the handover; likely family `owned_variant_market` (product x market x time). Business time = funnel run time; knowledge time = landing time.
3. **Tier consumers to repoint to UPI:** PR 215 adapter schedule, ITScope planner (PR 30/31/33), Qogita hot refresh (PR 34), Product Success Score (A5), Envision listing checks (A8), EDMC placement candidates (A1), pricing scope (A4, if tier-driven).
4. **Spine as orchestrator:** today the Spine is not running (A8: 2 of 19 objects have rows; G10-G12), the managed tick has empty ports (A1 G06), and real schedules live elsewhere (Windows scheduled tasks in A4; Railway hourly services in A8; nightly assistant load 02:30 UTC; Apps Script on-edit in A7; ITScope/Qogita services). A single Spine would need: a host (G11), lease/fencing on every writer (A4 punch list and A8 rule "a Spine child write must check the scheduler lease"), a sealer (G05), queue UI (G11 in A1), and UPI producer jobs with receipts.
5. **Tenancy alignment:** workspace_id (A1 contract) vs FMS global (G12) vs UPI access_scope/reader bindings (A9) must be one model before multi-site (envision-connect.com, envisionconnect.shop, Exsel client workspaces) reads UPI.
6. **Single product master:** retire or cut over `inventory.master_product` (A1 target, A9 D7) and `app.envision_catalogue_status` (A8) onto product_key.
7. **Outcome loop:** enquiries/quotes/orders/payments/refunds (A5, A6, A7) land in UPI v4 `sales_*` tables with product_key per line, so EDMC learning (A1) and contribution-based money rules (A6) read the same ledger.
