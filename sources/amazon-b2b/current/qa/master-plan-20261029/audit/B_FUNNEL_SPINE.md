# B: Product Funnel and Automated Spine audit (read-only, 2026-10-29)

Auditor: Claude (Opus 5.5), read-only. Brief: `Funnel-Platform-Spine-Claude-QA-Handoff-2026-10-25.pdf` (text extract), used as leads only.
No tests run, no DB or network access beyond read-only `gh`, no git changes. Tags: **[V]** means verified on disk or by `gh` in this session.
**[I]** means an inference from source that was not executed. **[U]** means unknown and needs a live or founder check.

Roots and HEADs, verified [V]:
- R1 `C:/Users/PC/Projects/amazon-dropship-scoring`: `main` at `f98794ef`, with 29 modified and many untracked files.
- R2 `E:/Scraper-app-verified_MIGRATED`: `main` at `e251cde` (2026-10-26), with 144 dirty paths.
- R3 `E:/unified-agentic-ai-platform-roadmap`: `main` at `c7ee7d8` (merge of PR #14, 2026-10-20), clean.

## 1. Summary

1. **The funnel builder is merged, but nothing proves it runs.** Merged pieces: tiers T0-T4, per-market widths and floors, eligibility and shadow gates, net-gain promotion and `app.funnel_control` (PRs #110, #113, #114, #115 and #116).
   - Live landing depends on a writer DSN that may not be provisioned. Every CRM read of the funnel tier is off by default.
   - The uncommitted R1 changes are the funnel-repair packet: 45 stale tests, 3 host-assumption tests, a docstring and doc errata. Codex marked that packet **NOT ACCEPTED** (full gate: 6 PASS, 1 FAIL, 14 UNPROVED).
2. **The Spine code is merged in all three repos, but it does not execute end to end.**
   - The managed tick runs with empty ports, so every adapter returns DEFER, and no host schedules it.
   - The market engine has no non-test caller. There is no producer sealer, and no CRM view of the queue or attempts.
   - Migrations 0094-0100 were applied live by 2026-10-21 (receipt below), but all eight files, 0094-0101, are still in `proposed/`. Promotion and the chain pin are outstanding.
3. **A dual-writer conflict is coded into 0098 [I].** Its trigger forbids the legacy builder from touching rows the Spine projected, and forbids the Spine from adopting legacy rows. No adoption or cutover path exists.
4. **Model authority:** none of the four models drives ranking or serving today.
   - The funnel ranks by Keepa sales rank, then unit gain, with no model input. `app.ranked_product.tabfm_score` came from a sheet sync that was retired on 2026-08-27.
   - Phase E (a TabICLv2 shadow scorer, Chronos-2, AutoGluon and DoWhy adapters) writes only `app.intelligence_*` tables and the passport display.
5. **EDMC (the merchandising connector) does not exist in code.** Of C1-C10, only the theme-side C4 offer filter exists, and nothing supplies it.

## 2. Inventory

| Area | Location | Branch/commit | Merged? | Wired? | Evidence |
|---|---|---|---|---|---|
| Funnel builder | R1 `scripts/oneshot/build_product_funnel.py` (2,745 lines) | main | yes | conditional: `cloud_crm_sync` step `product_funnel` | `cloud_crm_sync.py:264-265` argv `--write --only-if-fms-newer --feedback-if-due`; guard `_funnel_writer_guard` at `:1021-1055` skips when the writer DSN is missing |
| Tier sizes and floors | R1 `config/funnel_tiers.json` v `funnel-tiers-v5-2026-10-21` | main | yes | yes (seed and fallback) | widths: DE 10/50/400, ES 10/20/200, FR 10/100/400, IT 10/60/250, UK 10/50/500, US 5/10/20; floors 1.65 EUR (DE/ES/FR/IT), 1.55 GBP, 1.70 USD, matching PDF section 05 [V] |
| Signed controls | R1 `config/funnel_market_controls.signed.json` v3 | main | yes | yes | returns 0.07, ads 0.08, min_margin 0.10 per market; DE, FR and UK cells unpopulated (`cell_populated:false`) yet carry values [V] |
| Admin controls | `app.funnel_control`, migration `proposed/20261021_0101_funnel_control.py`; CRM page and API | PRs #115 (part A), #114 (part B), #116 | yes | builder reads it (`build_product_funnel.py:1293,1769-1771`) | applied 2026-10-21 (`C:/q/icqa/db_20261021/apply_0101_b.json`: head_before `20261020_0100`, head_after `20261021_0101`, verdict PASS_COMMITTED) |
| Eligibility gates | R1 `scripts/oneshot/funnel_eligibility.py` (792 lines) | main plus dirty docstring | yes | yes | dirty diff touches only the `pack_basis` docstring (`:168-185`) |
| Funnel readers in the CRM | `productQuery.ts:176-190` withFunnelTier; `workflow-input-resolvers/shared.ts:155-214`; `productAnalyticsPss.ts:502-513` home tile; `funnelControlQueries.ts:60`; `passport-source-receipts.ts:54-67` | main | yes | env-gated | `funnelTierReadActive` needs `CRM_FUNNEL_TIER_READ=on` (`shared.ts:206-207`); `FUNNEL_GATE_EVIDENCE_SERVICE_IDS = new Set()` (`workflowFreeze.ts:55`) |
| Spine CRM side | R1 `apps/crm_web/app/lib/server/{managed-*,spine-*,passport-source-receipts}.ts` (~3.2k lines incl. tests) | PRs #103-#109 (2026-10-19 to 2026-10-20) | yes | mostly unwired (see G-table) | `gh pr list` [V] |
| Managed tick | `apps/crm_web/scripts/managed-tick.mjs`, `scripts/cloud/managed_scheduler_tick.py` | main | yes | no | no toml, workflow or `cloud_crm_sync` step invokes it; only the switch registry `linkedAppControl.ts:41-43` |
| Spine Scraper side | R2 `services/feed-management/spine_*.py` | `feat/spine-fms-receipts`, `fix/spine-s5-w2a`, `fix/spine-w2a-qa-findings` (0 commits ahead of main) | yes | flag-off | `spine_runtime.py:29-30` `FMS_SPINE_ENABLED` default 0; callers `main.py:132`, `qogita_fms_sync.py:303`; no toml binds the flag |
| Legacy FMS chain | R2 `fms_worker.py`, `run_feeds.py`, `daily_fms_materialize.py` | main plus dirty `fms_worker.py` (+113 lines, ITScope queue strategy) | yes | yes | `infrastructure/railway/fms-ingest.toml` starts `fms_worker.py`; `fms_worker.py:10-12,114-116` |
| Platform executor | R3 `packages/api_runtime/{platform_api,spine_bootstrap,spine_storage,spine_reconcile,spine_sources}.py` | PRs #6-#14 merged (2026-10-19 to 2026-10-20) | yes | deploy state unknown | `spine_storage.py:33-34` default `SPINE_STORAGE=sqlite`; `railway.toml` comment line 8 says single replica |
| S7 E2E harness | `E:/q/crm-s7e2e` `feat/spine-s7-e2e` (`1989c026`) | 2 ahead, 30 behind | **no** | tests only | `git log main..HEAD` [V] |
| Spine audit prompt | `.codex/worktrees/spine-prompt-qa` (`fc78a959`) | 1 ahead | **no** | docs | [V] |
| Stale worktrees | `E:/q/fcr`, `E:/codex-b2b-funnel-main-sync`, `E:/codex-b2b-funnel-phase0-2`, `E:/q/mig`, `E:/q/mig91`, historical-acceptance-qa | 0 ahead (67-854 behind) | n/a | none | safe to retire [V] |
| Phase E models | R1 `scripts/intelligence_chain/phase_e/{adapters,runtime}` | main | yes | shadow only | `runtime/schema.py:69-75` tables `intelligence_*` |
| Theme2Exsel | R1 `roadmap/phase2/amazon_own/theme2exsel` (dirty: cart, checkout, enqueue, template-tags, theme.js) | main plus dirty | yes | live site (per memory) | see the C-table |

PR state [V]: #104 and #105 (R1) were MERGED on 2026-10-19. platform#6 was MERGED on 2026-10-19. The only open R3 PRs are #1 and #4, and neither is Spine work.

## 3. Funnel status

**Tier semantics [V].**
- `TIERS = ("T0".."T4")` is at `build_product_funnel.py:102`.
- T4 means `no_supplier` (`:1504-1513`).
- T0-T2 are ordered by `(sales_rank, -unit_gain, product_key)` at `:1480`. Keepa-only rows sort by sales rank (`:1501`). This is attention tiering, not model merit.
- Floors are strict and per market (`min_unit_gain_for`, `:406`). Widths come from `tier_sizes_for` (`:386`).

**Writers.**
1. The legacy builder deletes and re-inserts each market (`DELETE ... WHERE workspace_id AND market`, `:2426`). It also writes `app.product_funnel_history` (`:1882-2010`).
2. The Spine projector `projectMarket` inserts into both `app.product_funnel` and `app.ranked_product` (`spine-market-projection.ts:21-29`). Its only callers are tests (`tests/spine-market*.cjs`).
3. `app.ranked_product`: the sheet sync (`sync_ranked_products.py:1277-1280`) has been RETIRED from the pipeline since 2026-08-27 (`cloud_crm_sync.py:184-195`). No scheduled writer remains [V]. The table is static apart from one-off repairs [I].

**Readers.** `productQuery.ts:114` reads `ranked_product`. The funnel tier is joined only when `CRM_FUNNEL_TIER_READ=on`. The plan's own line "Nothing downstream reads the tier yet" (`PRODUCT_FUNNEL_PLAN.md:233`) is partly stale: readers exist, but they are gated.

**Uncommitted R1 funnel changes [V].** These are hash-identical to the "after" column of `qa/funnel-repair/20261025T1023Z/FINAL_CODEX_QA_REPORT.md:21-29`. For example, `cases.json` is `f947973b...` and `funnel_eligibility.py` is `e5783665...`.
- 45 stale-test oracle corrections:
  - 5 non-UK VAT/floor cases;
  - 34 signed-control cases, which now expect T3 `allowances_unsigned:*` instead of T0;
  - 6 multipack cases (`static.numberOfItems` only).
- 3 host-assumption tests are isolated with tmp paths and monkeypatch.
- Doc errata: 0086 header stale; 0101 applied but not promoted; the rollback-to-0093 one-liner is unsafe.
- New untracked files: `scripts/oneshot/funnel_full_qa_scope_inventory.py` and its test.
- Not part of the funnel: `envision-pricing-bridge.php` (+268), `generate_s3p_payment_readiness.py`, pod-engine and Keepa `api_landing`. These are other streams.

**Failing tests (receipts only; nothing re-run).**
- On committed main, the 48 audited cases fail: 45 stale tests plus 3 host assumptions, with 0 code defects established (`qa/funnel-audit/CURRENT.md`).
- With the dirty repair applied: Linux core 1377 PASS / 0 FAIL, and 1357/1357 plus 48/48 identities kept.
- The full funnel verifier still reports 6 PASS, 1 FAIL (`SYN-RUFF-F-E9`: 33 diagnostics on 17 out-of-scope paths) and 14 UNPROVED. The verifier does not ingest the parallel receipts.
- The broader suite was blocked: Linux timed out at 900 s, and Windows is missing FastAPI. Disposition: **NOT ACCEPTED**, and the changes are uncommitted.

**Live landing [U].** The 0101 runbook's step 4 needs one `--write --only-if-fms-newer` build that confirms `controls_source=app.funnel_control`. `FUNNEL_ADMIN_CONTROLS.md` (dirty) states that no dated builder receipt exists. Local `reports/product_funnel` holds only the dry runs from 2026-10-06.

## 4. Model authority

| Model | Where it exists | Output store | Reaches ranking/serving? |
|---|---|---|---|
| TabFM | `scripts/tabfm_adapter.py`, `run_tabfm_inference.py`, `scripts/cloud/apply_hf_official_tabfm.py:69-120` (HF Space), `deploy/huggingface-tabfm-space/` | workbook "TabFM Score" column, formerly synced to `ranked_product.tabfm_score` (`sync_ranked_products.py:956,1004`) | **No current path.** The sync was retired 2026-08-27. The CRM can sort by the stale column (`productQuery.ts:71`). Locked doc: TabFM is the SOLE scorer (memory `intelligence-chain-locked-architecture`, 2026-08-25). |
| TabICLv2 (Phase E E0/E4 "TabFM" slot) | `phase_e/adapters/tabicl_adapter.py`, `tabicl_feature_view.py` | `app.intelligence_shadow_scores` (`schema.py:72`) | No. Shadow only. |
| Chronos-2 | `phase_e/adapters/chronos2_adapter.py`, `heuristic_fallback.py`; Modal service in yousell (per memory) | `app.intelligence_forecasts` (`schema.py:73`); passport `forecasts.chronos2_*` | Display only: `p2pPassports.ts:183-219`. Not used in tiering or rank. |
| AutoGluon | `phase_e/adapters/autogluon_adapter.py` | forecasts; passport `autogluon_e9_phase_e` | Display only (`p2pPassports.ts:185,221`) |
| DoWhy | `phase_e/adapters/dowhy_adapter.py`, `dowhy_dag.py`, `dowhy_preflight.py`, `materialize/m4_causal_panel.py` | `app.intelligence_causal_receipts` (`schema.py:74`) | No. The adapter is off unless `phase_e_dowhy` is on (`dowhy_adapter.py:11`). There is no policy edge. |
| Funnel | `build_product_funnel.py`, `funnel_eligibility.py` | `app.product_funnel` | 0 references to tabfm, chronos, autogluon, dowhy or final_score in either file [V] |

The gap is that no component carries the locked "TabFM sole scorer leads to ranked_product" edge today. TabFM (HF) and TabICLv2 (Phase E) also have conflicting identities, and this needs a founder ruling.

## 5. G01-G15 revalidation

| ID | Status | Current evidence |
|---|---|---|
| G01 (0100 source-receipt DDL is proposed) | **stale** for the live apply; **confirmed** for promotion | 0101 preflight `head=20261020_0100` on 2026-10-21 (`C:/q/icqa/db_20261021/preflight_0101_b.json`), so 0100 was applied. The file is still in `proposed/`, and its header still says "PROPOSED / UNAPPLIED". Current live state is [U]. |
| G02 (0094-0101 proposed) | **confirmed** for repository reproducibility | `versions/` ends at `20261018_0093`; `proposed/` holds 0094-0101 [V]. The 0094 header says "NOT applied", yet PR #98 "apply linked-app control migration 0094" was merged 2026-10-19. The headers of 0095-0100 are stale. No per-revision apply receipts for 0095-0100 were found (ledger and `C:/q` searched); only the 0101 preflight head proves them. |
| G03 (strict PgStore and FMS DDL not applied) | **confirmed** in source; live [U] | `spine_store.py:50,132` PgStore.save; `services/feed-management/migrations/20261019_spine_fms.PROPOSED.sql`; no apply receipt in the ledger |
| G04 (`FMS_SPINE_ENABLED` unbound) | **confirmed** | `spine_runtime.py:29-30` defaults to 0; `fms-ingest.toml` and `qogita-fms.toml` carry no env. Railway variables [U]. |
| G05 (no source sealer) | **confirmed** | 0 hits for `spine_delivery_batch\|delivery_batch\|spine_cursor` in R2. Only the patch `R1 docs/spine/scraper-patches/S4-C06-05.sql`. |
| G06 (managed tick has empty ports) | **confirmed** | `managed-tick.mjs:23` defaults `ports = managedAdapters({})`. `main()` (`:51`) never passes ports. `managed-adapters.ts:24-43` returns DEFER for scraper, keepa, inbox, cost, rank, tier and passport. No host runs `managed_scheduler_tick.py`. `runSpinePullJob` is called only by tests. |
| G07 (Keepa estimate env) | **confirmed** (config) | `shared-keepa.ts:10` returns null when the env is absent; `p2p-passport/route.ts:79`. Netlify env [U]. |
| G08 (J1 executor status) | **unknown** | R3 S8 rows and reconcile were merged in PR #14 (2026-10-20). `E:/q/platform-deploy` is detached at `c7ee7d8`, which suggests a deploy from main [I]. No deployment receipt was found on disk. |
| G09 (donor and matrix artifacts) | **partly stale** | R3 PR #13 ships the matrix artifact; `platform_api.py:503-520` validates and fails typed. Container contents [U]. |
| G10 (SQLite register) | **confirmed** | `spine_storage.py:33-34` defaults to sqlite. A PG adapter exists (PR #9) but needs `SPINE_STORAGE=postgres`; the deployed value is [U]. |
| G11 (no queue UI) | **partly stale** | A kill switch exists: control-centre `managed_jobs` (`linkedAppControl.ts:41`, `api/control-centre/route.ts:252`, commit `4ed40def`, 2026-10-20). There is still no page or route reading `app.managed_job_queue` or `app.managed_job_attempt` outside `managed-store.ts` [V]. |
| G12 (FMS global, no workspace) | **confirmed** (design) | `api/fms/products/route.ts:37-38` comment. Founder decision. |
| G13 (engine composition unwired) | **confirmed** | `commitMarketEvaluation` (`spine-market-store.ts:110`) has 0 non-test callers. The cost, rank and tier ports are stubs. |
| G14 (writer and freshness) | **confirmed, and sharper** | The `ranked_product` sheet sync is RETIRED and has no scheduled replacement. The `product_funnel` step is guard-skipped without a writer DSN. Freshness [U]. |
| G15 (encoder golden vectors) | **confirmed** | R2 `spine_contract.py:15-21` hard-codes H01, H03 and H13. TS reads `spine-data/mappings.json` (`spine-registry.ts:2`). No cross-language vector test exists. |

There is one new finding, **N1 (dual writer) [I]**:
- 0098's trigger `spine_market_projection_guard` (`proposed/20261020_0098...py:234-269`) raises `SPINE_MARKET_SINGLE_WRITER` for any change to a Spine-receipted row by a role other than `spine_market_writer`. The legacy builder's per-market DELETE would therefore fail once Spine rows exist.
- It also raises `SPINE_LEGACY_ADOPTION_REQUIRED` when the Spine targets an existing legacy row (also in `spine-market-store.ts:71`). No adoption or cutover code exists. The header says "no backfill or authority cutover".

The historical packet `C:/q/spine-audit-20261024T140952Z-adfa72/` **no longer exists on disk** [V]. Its G-claims can be checked only through the PDF.

## 6. C1-C10 (EDMC, Theme2Exsel, WooCommerce)

The contract doc states "proposed contract v1.0 (no code yet)" (`research/merchandising/Exsel-Platform-Component-Contract-2026-10-25.md:3`). The S9-S17 execution pack and `s9_s17_checks.py` are absent from `research/merchandising/` [V].

| Clause | Theme side | EDMC side | Status |
|---|---|---|---|
| C1 edition profile | none | none | missing |
| C2 signed manifest | none (the hits for `manifest` are deploy-file manifests) | none | missing |
| C3 slot seams (`theme2exsel_slot_items`, `_pdp_blocks`) | 0 hits | none | missing |
| C4 offer seam | `apply_filters('theme2exsel_destination_offer', ...)` at `theme2exsel/inc/price-presentation.php:587`, with harness `tests/price_presentation_harness.php:337-349` | no producer in envision-connect or any PHP | half: consumer only |
| C5 offering data (goods, services, plans) | goods only, via WooCommerce | none | missing for services and plans |
| C6 aggregate events | none | none | missing |
| C7 cache | no contract headers; the dirty `envision-pricing-bridge.php` adds `rest_pre_dispatch` trade access and VIES, not cache | none | missing; the CDN caches HTML and ESI is dead (memory P0 probes) |
| C8 agent abilities | none (`register_rest_route` and abilities: 0 hits) | none | missing |
| C9 feeds (Merchant, ACP) | none | none | missing; no Merchant Center account (founder action) |
| C10 parity guard | none (the "parity" hits are visual-regression tooling) | none | missing |

## 7. Missing parts

Each item gives the size (S, M or L), the risk, the dependency (A = adapter stream, I = ITScope/FMS stream, none = this stream only) and whether the founder must decide.

1. **Promote 0094-0101 into `versions/` and move the accepted-chain pin.**
   - Why: the repo cannot reproduce the live schema; the headers are false; rollback is hazardous.
   - Evidence: G01, G02.
   - Size S, risk M, dependency none, founder: no (Codex owns the git step).
2. **Get a live schema receipt for 0094-0101.**
   - Why: only the 0101 preflight proves 0094-0100 were applied.
   - Evidence: G02.
   - Size S, risk L, dependency none, founder: no (Codex launcher).
3. **Settle the funnel-repair packet.** Codex re-QA; then commit the 45+3 test corrections and the inventory tool, or reject them.
   - Why: the committed main has 48 failing cases.
   - Evidence: section 3.
   - Size S, risk L, dependency none, founder: no.
4. **Provision the funnel writer DSN on crm-sync Railway and run step-4 proof of 0101.**
   - Why: `product_funnel` is skipped without that DSN, and `controls_source=app.funnel_control` has not been demonstrated.
   - Evidence: `cloud_crm_sync.py:1021-1055`; `FUNNEL_ADMIN_CONTROLS.md`.
   - Size S, risk M, dependency I (FMS freshness gate `--only-if-fms-newer`), founder: **yes** (secret provisioning).
5. **Turn on funnel consumption.** Set `CRM_FUNNEL_TIER_READ`, enable the gates and fill `FUNNEL_GATE_EVIDENCE_SERVICE_IDS`.
   - Why: tiers do not yet affect any workflow.
   - Evidence: `shared.ts:206`, `workflowFreeze.ts:55`.
   - Size M, risk M, dependency none, founder: **yes** (which workflows are gated).
6. **Resolve the `app.ranked_product` authority and writer.**
   - Why: there has been no scheduled writer since 2026-08-27, so the CRM product list and score sorts are frozen.
   - Evidence: `cloud_crm_sync.py:184-195`.
   - Size M, risk H, dependency A (scores from real data) and I, founder: **yes**.
7. **Wire TabFM (or rule TabICLv2) as the sole scorer into ranking.**
   - Why: the locked architecture's scorer currently has no path.
   - Evidence: section 4.
   - Size L, risk H, dependency A, founder: **yes** (TabFM vs TabICLv2 identity; when shadow becomes authority).
8. **Compose the managed-tick ports.** Real scraper (FMS/Qogita), Keepa, inbox, cost, rank, tier and passport dependencies in `managed-tick.mjs` `main()`.
   - Why: every job DEFERs.
   - Evidence: G06.
   - Size M, risk M, dependency **A** (provider ports) and **I** (FMS `executeOnce`), founder: no.
9. **Schedule the managed tick on a host** (Railway cron service or a `cloud_crm_sync` step), with `SPINE_MANAGED_JOBS`, `SPINE_WORKSPACE_ID` and `CRM_SCHEDULER_DATABASE_URL`.
   - Evidence: G06.
   - Size S, risk M, dependency on item 8, founder: **yes** (enable plus a new DSN).
10. **Build the market engine invocation (cost, rank, tier).** Call `commitMarketEvaluation` from the tier port.
    - Evidence: G13.
    - Size M, risk H, dependency I (supplier offers and costs), founder: no.
11. **Design the dual-writer adoption and cutover (N1).** Adopt legacy funnel and ranked rows into Spine receipts, or fence the legacy builder per market.
    - Why: without it, either writer breaks the other.
    - Evidence: 0098 `:234-269`, `build_product_funnel.py:2426`.
    - Size M, risk H, dependency on item 10, founder: **yes** (which writer is authoritative, and when).
12. **Build the Scraper outbox sealer**, which writes delivery batches and the cursor to match `postgresScraperOutboxReader`. Then wire `runSpinePullJob` into the inbox port.
    - Evidence: G05.
    - Size M, risk M, dependency **I** (R2 is dirty from the ITScope `fms_worker` queue strategy; coordinate ownership), founder: no.
13. **Activate strict FMS ingress.** Apply `20261019_spine_fms.PROPOSED.sql`, bind `FMS_SPINE_ENABLED` and the policies in `fms-ingest.toml` and `qogita-fms.toml`.
    - Evidence: G03, G04.
    - Size S-M, risk M, dependency **I**, founder: **yes** (migration plus flag).
14. **Add cross-language encoder golden vectors** (Python `spine_contract.MAPPINGS` vs TS `mappings.json`).
    - Evidence: G15.
    - Size S, risk L, dependency I, founder: no.
15. **Add a queue and attempt visibility view** to the control centre.
    - Evidence: G11.
    - Size S-M, risk L, dependency none, founder: no.
16. **Move the R3 register to Postgres in deploy config** (`SPINE_STORAGE=postgres` plus the PG DDL), then allow more than one replica.
    - Evidence: G10.
    - Size S, risk M, dependency none, founder: **yes** (infrastructure and cost).
17. **Get deploy receipts for the R3 executor** (S8 rows and reconcile), with a live passport run that produces no `passport_not_generated`.
    - Evidence: G08, G09.
    - Size S, risk M, dependency A, founder: no.
18. **Merge or retire the S7 E2E harness** (`feat/spine-s7-e2e`, 2 commits, 30 behind) and the spine-prompt-qa docs commit.
    - Size S, risk L, dependency none, founder: no.
19. **Build EDMC (C1-C3, C5-C10) and the C4 producer.**
    - Evidence: section 6.
    - Size L, risk H, dependency on items 6 and 7 (qualified merit pool), founder: **yes** (S9, S13, S15 and S16 open; budget; build order).
20. **Decide FMS tenancy (G12):** the FMS queue and list are global, with no workspace.
    - Size M, risk M, dependency I, founder: **yes**.

## 8. Unknowns needing a founder or live check

- Current live alembic head, and whether 0094-0101 objects still exist (not queried).
- Railway crm-sync env: is a funnel writer DSN, `CRM_FUNNEL_TIER_READ` or `SPINE_MANAGED_JOBS` set? Netlify `KEEPA_PASSPORT_ESTIMATED_TOKENS`?
- Scraper Railway `FMS_SPINE_ENABLED` and policy env. R3 deployed `SPINE_STORAGE` and image contents.
- Freshness of `app.product_funnel` (last `computed_at`) and `app.ranked_product`.
- Whether the Spine has ever projected a row, which would trigger N1 against the next legacy build.
- Where the 2026-10-24 historical Spine audit packet went (`C:/q/spine-audit-20261024T140952Z-adfa72/` is absent).
- The Opus audit and plan prompt (`qa/platform-architecture/20261026-opus-audit-planning-prompt/`) was **never executed**: no `*-opus-audit-plan/` output directory exists under `qa/platform-architecture/`.
- Founder rulings needed:
  - TabFM vs TabICLv2 as "the" scorer;
  - which writer is authoritative for `product_funnel` and `ranked_product`;
  - DE, FR and UK signed-control values with no workbook cell (`cell_populated:false`);
  - FR fee treatment, still `unsigned`;
  - S9-S17 decisions;
  - the location of the S9-S17 pack.
