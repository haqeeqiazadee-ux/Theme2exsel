# Packet B: Amazon-B2B repo, components mapped to UPI and to the Funnel tiers

- **Prepared:** 2026-11-25. Read-only. No database connection, no network call, no file modified in either checkout.
- **Sources:** the clean checkout `S:/q/upi-finish-20261124`, HEAD `3c89c5b7` (PR 397). It carries one uncommitted change: `M scripts/upi/producers/run_prod.py`, plus untracked `scripts/upi/producers/funnel_tier_upi.py` and `tests/upi/test_upi_funnel_tier_bind.py`. The older copy is `C:/Users/PC/Projects/amazon-dropship-scoring`; this report found nothing that exists only there. Two out-of-repo receipt folders were also read: `S:/q/upi-prod-runs` and `S:/q/upi-tiers`.
- **Paths** are relative to the repo root unless they are absolute.
- **Labels:** [V] = verified on disk; INFERRED = an inference; [U] = unknown or not recorded.
- **Secrets:** no DSN, key, token or project credential is quoted. Environment variables are named, never valued.

---

## 0. Executive summary

### 0.1 Which components touch UPI today, and on which key

| Component | Touches `upi`? | Direction | Key it uses | Evidence |
|---|---|---|---|---|
| UPI producers (`scripts/upi/producers/*`) | yes | write `upi.fact`, `fact_*`, `ent_listing*`, `identifier_registry`, `decision`, `id_event` | (ASIN, market) resolved to `product_key` through the v4 registry; GTIN-14 fallback | `run_prod.py`, `resolve_keepa_identity.py` [V] |
| Funnel tier to UPI (`funnel_tier_upi.py`, uncommitted) | yes | maps `app.product_funnel` rows to `product_key`, then lands field A26.03 | (ASIN, market UK), else EAN-13 padded to GTIN-14 | `S:/q/upi-prod-runs/tiers-1/map_receipt.json` [V] |
| CRM web `/upi` page and `/api/upi/[universalId]/matrix` | yes | read-only | Universal ID (for example `GTIN-…`) resolved to `upi.product_key` | `apps/crm_web/app/lib/server/upiMatrix*.ts` [V] |
| Alembic adoption migrations 0104 and 0105 (proposed) | yes | DDL adopt/verify only | n/a | `services/crm_api/migrations/proposed/20261117_010{4,5}_*` [V] |
| WooCommerce stores (4 sites) | indirectly | UPI wrote `exsel_universal_id` and `exsel_universal_id_stamp` post-meta onto 37,936 products | Universal ID | `docs/handover/UPI-v4-Handover-2026-11-18.md:507-512` [V]. The wrapper `C:/q/upi4/live/sites/upi_storelink.py` is outside the repo. |
| **Everything else** | **no** | none | see below | — |

Everything else covers the Funnel builder, the Spine, Media360, the provider adapters, the Envision pricing and MOQ pipeline, the crm-sync cron, passports, the Intelligence Chain, SEO and feeds, and Customer Search. A `git grep` for `upi\.` outside `scripts/upi`, `tests/upi`, `apps/crm_web/app/{upi,lib/server/upiMatrix*}` and the two proposed migrations returns nothing [V].

### 0.2 Keys the rest of the estate uses

| Key | Where it is used |
|---|---|
| `(workspace_id, market, product_key)` | `app.product_funnel`. Here `product_key` is TEXT: the matched ASIN, else `EAN:<ean13>`, else `FMS:<fms id>`. It is **not** the UPI bigint `product_key` (`build_product_funnel.py:891-904`). |
| `(workspace_id, market, asin)` or `result_id` | `app.ranked_product` and the CRM product, passport and workflow readers |
| `<MK>_<ASIN>` | P2P passport id |
| `(asin, marketplace)` | Keepa tables, the Intelligence Chain, `keepa_history_observation`, the capture pump, Media360 |
| Woo `store_id`, SKU, EAN-13 | Envision set-prices, MOQ and status tables. On the store side, `envision_gtin14` / `exsel_gtin14` meta. |
| EAN | Customer Search (Netlify functions), the `sheet-supplier-lookup` edge function, Qogita sync |

### 0.3 Production state of UPI (correcting the stale header of the handover)

The top of `docs/handover/UPI-Database-Final-Handover-2026-11-24.md` (lines 8 and 37) still says "v5+ only in local labs". Its Section 10 (lines 745-830) records later events:

- **2026-11-24 17:38 UTC.** The full chain, all 20 files after v4, was applied to DM CRM production on founder authorisation, without Codex QA. Production went from 34 to 177 `upi` tables and from 0 to 153 functions; `app.resolve_session` exists, so the reader bridge loaded [V].
- **2026-11-24 to 11-25.** Producer runs 1 to 5 landed. Production now holds 25,326+ facts; after the run-4 refresh, 16,180 VALUE facts are open. There are 178 listing bridges to 124 products, 668,076 product keys and 77,797 open ASIN rows [V].
- Two sub-agent reports in this exercise repeated the stale "v5+ local only" claim. **Section 10 supersedes it.**

### 0.4 Funnel tier to UPI (A26.03)

- **Mapped [V].** `S:/q/upi-prod-runs/tiers-1/map_receipt.json` (2026-11-25 19:35Z) was built from funnel dry run `funnel-20261125T191402Z-cd083173`.
  - 3,192,877 funnel rows were mapped: 1,437,939 bound by GTIN, 38,387 bound by ASIN, 1,716,283 unbound, 268 ASIN-versus-GTIN conflicts, 19,830 collapsed.
  - The result is 268,528 products across 1,456,496 product-markets.
- **Tier distribution.** 9 rows are T0 (DE 1, IT 1, UK 7), there are no T1 or T2 rows, about 237k rows per market are T3, and the rest are T4. `production_eligible_total` is 0.
  - The T0 blockers are: signed-controls document missing, compliance unverified, brand authorization unavailable, eligibility lists unavailable.
- **Landing [U].** `run-6` (stage `--tiers`) began 19:57Z. Its log is empty and no stage or apply receipt is in the repo, so the landing of A26.03 in production is **not proven on disk at the time of reading**.

### 0.5 The single missing bridge

No non-UPI code can turn an `(asin, market)`, an EAN/GTIN or a Woo `store_id` into a `upi.product_key`.

- The logic exists twice inside `scripts/upi`: the `funnel_tier_upi.bind` rules and the `resolve_keepa_identity` decision rules. Neither is exposed as a view or function, such as `upi.v_product_identifier` used with a market fold.
- Market spelling disagrees:
  - `app.*` uses `UK`;
  - `upi.identifier_registry` scopes ASINs by `UK`;
  - `upi.ent_market` uses `GB` (`funnel_tier_upi.py:39-40`);
  - `app.canonical_market` folds `GB` and `co.uk` (migration 0103 header; it folds to `UK` — INFERRED).
- GTIN spelling also differs: `ean13` in `app.*` versus 14-digit, zero-padded `gtin` in `upi`.

---

## 1. UPI itself

### 1.1 Where it lives

- **Schema contracts:** `research/catalogue/upi_schema_contract_*.sql` plus `upi_matrix_web_*.sql` and `scripts/upi/finder_resolve/finder_resolution.sql`.
- **Load order:** `research/catalogue/UPI_LOAD_ORDER.json` (`upi-load-order/v1`, decided 2026-11-24, 21 entries). The entries are v4, v5_product_definition, v5_semantic_contracts, v6_typed_contexts, v6_finder_members, v7_observation_owner, v8_owner_relationships, web_draft_catalogue, web_source_reviews, web_compatibility, web_reader_bridge (which requires `app.resolve_session(text)`), v9a, v9b, v9c1, v9c1b_forecast_identity, v9b2_bond_policy, v9c2, web_m1, finder_resolution, v9d_additions and v9e_families.
- **Loader:** `scripts/upi/load_chain.py`. It loads into a LOOPBACK database only: `conn_guard` refuses non-local hosts and reads the DSN from env `UPI_CHAIN_DSN`. The production apply is a separate script, `research/catalogue/upi_prod_apply/apply_prod.py`, which reuses `load_chain.load`.
- **v4 serving objects (live with v4):** `catalogue.product`, `upi.v_catalogue_product`, `upi.v_product`, `upi.v_product_identifier`, `upi.v_master_product_link`. These are joined to the legacy `inventory.master_product`.
- **Alembic adoption:** `services/crm_api/migrations/proposed/20261117_0104_upi_v4_adoption.py` and `..._0105_upi_v4_master_product_link.py`. Both are PROPOSED. Their documented purpose: live `alembic_version` read `20261101_0102`, so Alembic history does not know `upi` exists. The migrations adopt it with a fail-closed parity check.

### 1.2 Identity

- **Universal ID** (`scripts/upi/universal_id.py`): `GTIN-<14>`, else `ASIN-<MKT>-<asin>`, else `MPN-<brand>-<mpn>`. It reuses the check-digit rule from `scripts/t2x_envision/identity_stamp/match.py`, so the Envision stamp, StoreLink and UPI all spell a GTIN the same way.
- **Census and resolution:** `scripts/upi/census_v4.py` and `scripts/upi/identity_resolve.py` (stages S0-S7, pure, run against a SQLite state file).
  - The census reads `inventory.master_product`, `public.fms_daily_products`, `public.fms_master_products`, `public.keepa_static`, `public.keepa_dynamic`, `public.keepa_history_observation` and `public.product_keys`.
- **`scripts/upi/producers/resolve_keepa_identity.py`** handles Keepa listings that production refused with `UV4ID`. It has two modes:
  - `plan` takes a read-only snapshot and classifies each listing as REGISTER, ISSUE, TIE-BREAK (R1, R2 or R3) or HOLD.
  - `apply --dry-run|--commit` writes one `upi.decision`, one `upi.proposal` per item, `id_event` register/issue and the identity rows, in one transaction.
  - Decisions 178 and 180 were applied on 2026-11-25. **13 listings are held** for a reviewer.
- **Registry:** `upi.identifier_registry` holds kinds `asin` (scope = market, spelled `UK`), `gtin` (14-digit, scope `-`), `mpn`, `site_sku` and `universal_id` (handover).

### 1.3 Producers

- **Location:** `scripts/upi/producers/`.
  - Top-level modules: `admit`, `registry`, `merge_registry`, `keepa_product`, `keepa_refetch`, `manual`, `final_triage`, `bond_run`, `run_all`, `run_prod`, `funnel_tier_upi`.
  - Sub-packages: `captures/` (`capture_adapter`, `paid_plan`, `run_captures`, `keepa_sample`), `derived/` (dsl, engine, formulas, `rule_tables`), `internal/`, `official/` and `public_rules/` (Slickdeals RSS).
- **`run_all.py --offline --chain --grain-rulings`** is the lab run: 393 KEEP_LIVE producers, offline only, using disk captures.
- **`run_prod.py`** is the production path. Its modes:
  - `stage` builds a local lab that mirrors production (the full chain plus a read-only snapshot of production's v4 ASIN identity).
  - `--base` and `--refresh CAPTURE_DIR` re-admit newer Keepa captures, closing and replacing facts. `--heal` carries facts forward. `--tiers DIR` is the uncommitted addition.
  - `rehearse DIR` replays the delta on a fresh lab.
  - `apply DIR --dry-run|--commit` does one transaction per table: COPY into a temp table, then INSERT so the contract triggers fire, then a count verification.
  - Env and paths: `CRM_ADMIN_DATABASE_URL` (read from `UPI_PROD_ENV_FILE`, which defaults to the old working copy's `.env.local`); run base `S:/q/upi-prod-runs`.
  - **Gate:** a listing is bridged only to the key production's v4 registry already holds for (ASIN, market). Otherwise it is refused with `UV4ID`. The producer never mints a key.
  - Receipts: `research/catalogue/upi_prod_apply/producers_2026112{4,5}/` [V].
- **`keepa_refetch.py`** re-fetches the Keepa products bridged in production, through paid fetches capped by `--max-tokens`. Run 4 used 634 tokens on 164 ES/IT listings.
- **`funnel_tier_upi.py`** (uncommitted; `map FUNNEL_OUT_DIR`):
  - Reads a `build_product_funnel.py` dry-run CSV, binds each funnel row to a product key, and collapses rows to the best tier per (product, market).
  - Binding order: (ASIN, market) first (market `UK`), else EAN-13 as GTIN-14. Rows are refused when ASIN and GTIN disagree, or when a GTIN maps to several keys.
  - Writes `tiers.csv` and `map_receipt.json`. `run_prod.py stage --tiers` then lands component `A26.03#01` on grain VARIANT x MARKET x TIME, with `upi.ent_market` = GB.
  - Tests: `tests/upi/test_upi_funnel_tier_bind.py` (untracked).
- **Not run in production:** official sources (8), Slickdeals (5), internal readers (3) and the bond (2). They wait for a production semantic release.

### 1.4 Matrix and web

- `scripts/upi/upi_v5_matrix.py` is the reference query.
- CRM consumer files: `apps/crm_web/app/upi/page.tsx` (Universal ID locator), `app/upi/[universalId]/{MatrixView,MatrixPlot,InventoryPanel,LineagePanel,MetadataBrowser}.tsx`, `app/api/upi/[universalId]/matrix/route.ts`, and the `lib/server/upiMatrix{,Queries,CatalogueQueries,InventoryQueries,Catalogue,Inventory,Metadata,Parquet,Request,SelectorPolicy,Types}.ts` set.
- **Reads:** `upi.product_display`, `key_state`, `fact`, `fact_as_of`, `fact_context`, `fact_element`, `fact_occurrence(_component)`, `fact_input`, `pdef_*`, `ent_listing_product`, `ent_subject`, `ent_product_type`, `web_matrix_reader`, `web_fact_source_gate`, `web_definition_draft_package`, `typed_context_product`, and the function `upi.release_is_ancestor_or_same`. All reads are bitemporal (`valid @>`, `recorded @>`).
- **Gate:** `CrmSurfaceGate surface="products"`, plus RLS through the reader bridge, plus a server-side owner check.
- **State:** handover item 1(c) says the page has never been opened against production [U].

### 1.5 How UPI runs

Every step is manual on the founder PC: load_chain, run_prod, resolve_keepa_identity, keepa_refetch and funnel_tier_upi. There is no Railway service, GitHub Action or scheduled task. `docs/upi-v5/R28-refresh-and-freshness-design.md` §1 checked on 2026-11-18 and found 427 scheduled-task lines, none mentioning upi or census. R28 recommends a recurring refresh job; none is built.

### 1.6 Gaps inside UPI that block integration

1. There is no recurring refresh. The listing loader `upi_v4_load_listings.py` is initial-only, so 231 Envision products created after 2026-11-12 are not in `listing_state_version`.
2. There is no exposed resolver view or function for (ASIN, market) or GTIN to `product_key` with market folding. Consumers would re-implement it.
3. 13 Keepa listings are held, about 1,650 Keepa observations stay refused with `UV4ID`, and 7,953 capture observations are for ASINs outside the v4 identity.
4. No production semantic release exists yet. 199 grain rulings are applied in the lab only, and capability registration is pending.
5. Funnel-tier landing (`run-6`) is not receipted. 1,716,283 of 3,192,877 funnel rows (54%) are unbound, mostly rows with no registered ASIN or GTIN.

---

## 2. Funnel

| Item | Detail |
|---|---|
| Builder | `scripts/oneshot/build_product_funnel.py` (3,298 lines). Config: `config/funnel_tiers.json` v `funnel-tiers-v5-2026-10-21`. Helpers: `funnel_eligibility.py`, `funnel_writer_contract.py`, `funnel_money_score.py`, `funnel_order_flag.py`, `funnel_feedback`. Signed controls: `config/funnel_market_controls.signed.json`. |
| What it does | Takes the costed FMS universe (`public.v_fms_sellable_offers` and `public.fms_products`, through the `scripts/cloud/fms_sellable_offers.py` staleness gate) and the Keepa rank from `app.keepa_market_snapshot`. It joins them by ASIN, then by EAN-13. Gain = buy box minus cost minus Amazon fees (`scripts/amazon_fees.py`) minus FairShipper shipping minus the UK VAT element. Per market it orders by sales rank: T0 is the first 10, T1 the next 100, T2 the next 1000 (widths are per market). T3 is every other costed product, with a reason. T4 is Keepa-only. |
| Key | `(workspace_id, market, product_key TEXT)`. `product_key` is the ASIN, else `EAN:<ean13>`, else `FMS:<id>`. Columns `asin`, `ean13`, `fms_product_id`, `brand` and `mpn` ride along (migration 0085:154-210). |
| Writes | `app.product_funnel` (DELETE plus INSERT per workspace and market) and `app.product_funnel_history` (archive, `uq_product_funnel_history_run`). Under a feedback run it also writes `app.product_funnel_feedback_run` (0088). |
| Reads | `app.funnel_control`, `funnel_control_state` and `funnel_control_history` (0101). These are authoritative when present; the JSON is seed and fallback only. |
| Runs | The Railway crm-sync cron step `product_funnel`, which calls `cloud_crm_sync.py` with `--write --only-if-fms-newer --feedback-if-due`. It is **guard-skipped when `FUNNEL_WRITER_DATABASE_URL` is absent**, which means no fallback to the admin DSN (`cloud_crm_sync.py` `_funnel_writer_guard`). Dry runs are manual: `S:/q/upi-tiers/funnel-dry-1..8` on 2026-11-25, and `reports/product_funnel/dry-2026-10-06*`. |
| Gates | `FUNNEL_WRITER_DATABASE_URL` and the writer contract (role must not bypass RLS); `--only-if-fms-newer`; `net_gain_tiering.enabled`; `money_shadow.enabled` (default off); `order_basis_flag` (rank for all six markets); `t0_keepa_max_age_days` null; `feedback.enabled` off. Signed `tier_sizes.<M>.signed_by` is required by the pick selector. FR is `unsigned`, so all FR rows are T3. `production_t0_allowed` is false in every market in run `funnel-20261125T191402Z` (blockers listed in §0.4). |
| Recorded state | The 2026-10-29 audit (`qa/master-plan-20261029/audit/B_FUNNEL_SPINE.md` §1, §3) found the builder merged, no proof of a live `--write`, and Codex's funnel-repair packet NOT ACCEPTED. Migration 0101 was applied 2026-10-21 (PASS_COMMITTED). The dry run of 2026-11-25 reads `controls_source = app.funnel_control`, has 537,325 costed products and 3,192,877 rows, and `production_eligible_total = 0`. Live row count of `app.product_funnel` [U]. |
| CRM readers | `productQuery.ts` withFunnelTier, `workflow-input-resolvers/shared.ts`, `productAnalyticsPss.ts`, `funnelControlQueries.ts`, `passport-source-receipts.ts`. They are gated by `CRM_FUNNEL_TIER_READ=on`, which defaults off. `apps/crm_web/app/data/workflow-control-snapshot.json` has `funnelTierGate.enabled: false` (tiers T0 and T1; WF-M39/40/41/43/45/46). |
| Other readers | `scripts/cloud/media360_daily.py:2702` (`SELECT market, asin, tier, keepa_imported_at FROM app.product_funnel`); `media360_cadence.py`; `media360_provider_schedule.py`; `scripts/cloud/import_keepa_store_to_crm.py`; `p2p_provider_proxy.function.ts` (join); `funnel_tier_upi.py` (CSV, not table). |
| `app.ranked_product` | The legacy CRM product table, keyed by `(workspace, market, asin)` and `result_id`. Its sheet sync (`sync_ranked_products.py`) was retired from the cron on 2026-08-27, and there is no scheduled writer. The Spine projector `projectMarket` (`spine-market-projection.ts`) would write both tables, but is called only by tests. |
| P2P pick selector | `scripts/oneshot/p2p_full_run/select_picks_from_funnel.py` reads the funnel CSV, never the table. It assigns depth by tier: T0 FULL, T1 STANDARD, T2 LIGHT. It writes `picks.json`, `crm_bundle.json` and `passport_runs.json` into a run directory. A funnel-only pick gets `result_id funnel:<M>:<ASIN>`. Preflight refuses unsigned tier sizes. Manual. |
| UPI | `funnel_tier_upi.py` only (see §1.3). The table `app.product_funnel` has no UPI column. |

**Gap.** Add a `upi_product_key bigint` column (or a view) to `app.product_funnel` and `product_funnel_history`, filled by the `funnel_tier_upi` binding rules. Alternatively, make UPI A26.03 the tier source of record and have the CRM and Media360 read the tier through `product_key`. The binding must handle:
- funnel keys of the form `EAN:` and `FMS:`, which have no ASIN;
- `UK` versus `GB`;
- `ean13` versus `gtin14`;
- the 268 ASIN-versus-GTIN conflicts;
- several funnel rows collapsing to one product.

---

## 3. Spine

- **Migrations.** All are in `services/crm_api/migrations/proposed/`; `versions/` ends at 0093.
  - 0093 `spine_passport_keepa` (in `versions/`).
  - 0095 `spine_receipt_identity`: `app.spine_product_alias`, `app.spine_alias_conflict`.
  - 0096 `spine_keepa_ingest`: `app.spine_keepa_raw`, `spine_keepa_retry`, `spine_keepa_lease_event`, `spine_keepa_lane_policy`.
  - 0097 `spine_outbox`: `app.spine_bridge_batch`, `spine_bridge_cursor`, `spine_bridge_fact`, `spine_bridge_mode`, `spine_bridge_quarantine`.
  - 0098 `spine_market_cost_rank_tier`: `app.spine_fx_snapshot`, `spine_market_evaluation`, `spine_tier_head`. It adds `spine_receipt_id` to `product_funnel` and `ranked_product`, and has a dual-writer trigger.
  - 0099 `managed_scheduler`: `app.managed_job_queue`, `managed_job_attempt`, `managed_job_policy`, `managed_scheduler_policy`, and `app.control_switch` names.
  - 0100 `passport_source_receipts`, 0101 `funnel_control`.
  - 0103 `funnel_trigger_spine`, "PROPOSED ONLY": switch `FUNNEL_TRIGGER_SPINE` and functions `app.market_batch_fence_assert/finalize` (SQLSTATE MB001-MB003) and `app.funnel_spine_receipted(market)`.
- **Applied state.** 0094-0100 were applied live by 2026-10-21 (0101 preflight head `20261020_0100`). 0101 was applied 2026-10-21. Live head was `20261101_0102` per the 0104 header, so **0103 is INFERRED unapplied as of 2026-11-17** [U].
- **Code.**
  - R1 (this repo): `scripts/spine/{market,market_batch_fence,market_batch_step,market_cli,funnel_generation,build_contract_snapshot,build_managed_registry}.py`; `apps/crm_web/app/lib/server/{managed-*,spine-*,passport-source-receipts}.ts`; `apps/crm_web/scripts/managed-tick.mjs`; `scripts/cloud/managed_scheduler_tick.py`.
  - R2 (Scraper-app): `services/feed-management/spine_*.py`.
  - R3 (platform): `packages/api_runtime/spine_*.py`.
  - Docs: `docs/spine/S1..S5,W1,W4-HANDOFF.md`. Stage 1 = `docs/spine/S1-HANDOFF.md` (SPINE-S1-20261018, Codex builder; commit blocked by a git lock at the time).
- **Gates (from `B_FUNNEL_SPINE.md` §5, 2026-10-29):**

| Gate | Status at the audit |
|---|---|
| G06 | The managed tick has empty ports; every adapter returns DEFER, and no host runs `managed_scheduler_tick.py`. |
| G08 | J1 executor deploy status unknown. |
| G10 | The R3 register defaults to SQLite (`SPINE_STORAGE` unset). |
| G11 | No CRM page reads `managed_job_queue` or `managed_job_attempt`. A kill switch `managed_jobs` exists in the control centre. |
| G12 | FMS is global with no workspace (design decision). |
| Others | G03 strict PgStore and FMS DDL not applied; G04 `FMS_SPINE_ENABLED` defaults to 0; G13 `commitMarketEvaluation` has no non-test caller; G14 no scheduled `ranked_product` writer. |

- **Leases.** The Keepa paid lease is `control.take_paid_lease`, shared by `media360_daily`, the capture pump and `set_prices_keepa` (lock `reports/media360_daily/state.json.lock`). The Spine DB lease is `app.spine_keepa_lease_event` (0096). The scheduler lease is `app.managed_reclaim()` (0099).
- **Key.** `app.spine_product_alias` maps alias to a Spine product identity, keyed by ASIN, EAN and receipt (INFERRED from the table name and 0095). `spine_market_evaluation` and `spine_tier_head` are keyed per (workspace, market, product).
- **UPI.** None.

**Gap.** The Spine built its own alias layer (`spine_product_alias`) that duplicates `upi.identifier_registry`. Before the Spine is wired (G06 and G13), its alias resolution should be replaced by, or bridged to, `upi.identifier_registry`. Then `spine_tier_head` and the funnel projection can carry the UPI `product_key`, and there is one identity spine instead of two.

---

## 4. Adapters (Keepa, DataForSEO, Apify, TikHub, Rainforest)

- **Canonical adapter stack.** It lives in **R2 Scraper-app**, `packages/connectors/providers/{core,keepa,rainforest,dataforseo,apify,tikhub}` (merged `e251cdef`, 2026-10-26).
  - R1 consumer glue `f98794ef` wires `keepa_system.py`, `media360_{full,fetch,stats,providers}.py`, `media360_internal`, `scripts/enrichment/enrich_engine.py` (Rainforest) and the yousell scripts (`qa/master-plan-20261029/audit/A_ADAPTERS.md` §1).
  - Live proof was partial: 6/58 cases, Codex 5/8. A P0 at that time: `/media360-daily` was locked out in all 6 markets from 2026-10-26/27 after the KeepaAdapter `INVALID_INPUT`. Current state [U].
- **Keepa in R1.**
  - `scripts/keepa/add_keepa_country.py`, `api_landing.py`, `request_shapes.py`, `canonical_native_projection.py` and `export_keepa_store_to_product_finder.py` write `public.keepa_static` (asin, marketplace plus 50 columns) and `public.keepa_dynamic`.
  - `ledger_columns.json` defines `public.ledger_products` and `ledger_destinations`. This is the My Scraper project per `docs/ops/KEEPA_LOAD_SCOPE.md` (INFERRED).
  - `scripts/cloud/import_keepa_store_to_crm.py` reads `public.keepa_static`, `public.keepa_dynamic`, `app.product_funnel` and `app.ranked_product`. It writes `app.keepa_market_snapshot`, `app.sheet_offload_run` and `app.sheet_offload_source`. Dry-run by default; `--apply --yes` plus `KEEPA_BRIDGE_LIVE_ACK=<today UTC>`.
  - `scripts/cloud/keepa_scheduler.py` is an hourly tick: UK every 6 h, the other markets every 24 h, as a Windows task registered by the script.
  - `scripts/oneshot/keepa_system.py` is the `/keepa` command.
  - Key everywhere: `(asin, marketplace)`.
- **Per-provider tier refresh schedule (PR 215, merged `176ecb50`, 2026-11-10).**
  - Files: `config/provider_tier_schedule.json` v `provider-tier-schedule-v1-2026-11-10` and `scripts/cloud/media360_provider_schedule.py`.

| Provider | Tier ceiling | Cadence |
|---|---|---|
| Keepa | T2 | T0 and T1 daily; T2 weekly rotation |
| Rainforest | T1 | T0 daily gap-fill; T1 on entry |
| DataForSEO | T1 | T0 and T1 weekly |
| Apify | T0 | on entry, then monthly |
| TikHub | T0 | on entry, then monthly |

  - **Switch:** caps key `provider_tier_schedule_enabled`, default **false**. It is refused while no producer of `provider_last_refresh` exists (`media360_daily.py:367-370`), and none exists [V].
  - Tier source: `app.product_funnel` (market, asin, tier).
- **Provider proxy.** `scripts/oneshot/p2p_full_run/p2p_provider_proxy.function.ts` is a Railway Function (Bun) in Railway project `exsel-scraper`.
  - Routes: `POST /forward`; `/p/<provider>/…` passthrough for keepa, dataforseo and apify; `/modal/chronos2/predict`; `/modal/autogluon/forecast`; and `/read/*` CRM routes scoped to `P2P_WORKSPACE_ID`.
  - Reads `app.ranked_product`, `app.product_funnel`, `app.passport_source_receipt`, `public.v_fms_sellable_offers`, `fms_vendor_offers`, `fms_products` and `v_fms_offer_freshness`.
  - Writes `public.keepa_history_observation` through `LANDING_DATABASE_URL`.
  - Switches: `PROXY_ENABLED=1|0` and the per-run `PROXY_TOKEN`. Client: `proxy_client.py`.
- **DataForSEO, TikHub, Apify, Rainforest in R1.**
  - Scripts: `scripts/run_b2b_dataforseo_{keyword_refresh,country_keywords}.py`, `run_tikhub_product_workflow.py`, `run_tikhub_catalog_retry.py`, `inspect_apify_actor.py`, `run_apify_google_shopping_smoke.py`, `scripts/enrichment/enrich_engine.py` (Rainforest lane), and the media360 fetch and stats lanes.
  - **No Supabase tables** for these four providers (handover line 576). Outputs go to local files, per-market sqlite and Drive.
- **keepa-load, pump-data.**
  - keepa-load lands ProductFinder exports with `add_keepa_country.py`.
  - The capture pump is `scripts/capture_pump/run_capture_pump.py`. It covers 5,300 sealed ASINs (`config/intelligence_chain/cohort_manifests_20260906/`) and runs as Windows tasks `ExselCapturePump_Mon` and `ExselCapturePump_Thu`. It needs `PUMP_LIVE_ACK=<today>` and `--contract-check`, and writes receipts only. The landing into `public.keepa_history_observation` is a separate step.
- **UPI.** No live adapter writes UPI. UPI ingests the same providers offline from disk captures:
  - `scripts/upi/producers/keepa_product.py` reads `data/keepa/**/products_*.json`;
  - `captures/capture_adapter.py` replays Keepa, Rainforest, TikHub, DataForSEO and Apify recordings under `S:/q/upi-captures-20261124`;
  - `keepa_refetch.py` is the only UPI-driven paid fetch.

**Gap.** The adapters land into `public.keepa_*`, `keepa_history_observation`, sqlite and Drive, keyed by `(asin, marketplace)`. Making `product_key` the key needs three things:
1. An adapter-side "landing to UPI" path. The most direct form is to point the `run_prod --refresh` capture-dir contract at what the adapters already write, so every capture becomes a UPI refresh.
2. The tier schedule's `provider_last_refresh` evidence produced from `upi.fact.recorded` per (product_key, provider). This would unblock PR 215's switch.
3. Tier input read from UPI A26.03 instead of `app.product_funnel`.

---

## 5. Media360

Detail is in sub-report A; condensed here.

- **Code.**
  - `scripts/oneshot/media360_{system,loop,full,max,fetch,dedup,place,upload,providers,stats,resolve,query_identity,ledger_sync,internal}.py`.
  - `scripts/cloud/media360_{daily,scheduler,cadence,triage,acquisition,backlog,guard,policy,provider_schedule}.py`.
  - Config: `config/media360_daily_caps*.json`.
  - P2P lanes: `scripts/oneshot/p2p_full_run/{run_media360_lanes,fill_t0t1_media360,store_media360_stage}.py`.
- **Product pages (theme2exsel).**
  - `roadmap/phase2/amazon_own/prototype/theme2exsel_page.py` takes `--id <ASIN|EAN|SKU>` and resolves `(ean, asin)` through `media360_internal.fetch`.
  - Theme: `roadmap/phase2/amazon_own/theme2exsel/**`. Services edition: `integrations/yousell/theme2exsel-services/**`.
- **Lanes.** The media lane writes gallery, creator video and UGC to Drive `05_Media/<ASIN>/`. The stats lane covers Google, Meta Ad Library, YouTube and Trustpilot, stored in per-market sqlite tables `product_stats`, `meta_brand`, `youtube_brand`, `trustpilot_brand` and `fetched`.
- **Sheet writeback.** `media360_ledger_sync.py` writes the local `Unique ASIN Ledger (media360).xlsx` (path from env `MEDIA360_LEDGER_XLSX`). The S4 stage of the daily refreshes the Google Sheet tabs; the gspread call sites were not traced [U].
- **Tables.**
  - Reads: `public.keepa_static`, `keepa_dynamic`, `ledger_destinations`, `v_fms_offer_freshness`, `v_fms_sellable_offers`, `content_signals`, `category_trend_cache`; `app.ranked_product`, `app.product_funnel`, `app.product_control`; `inventory.master_product`.
  - Writes: Keepa landings via `api_landing`, plus local `state.json`, receipts and spend jsonl.
- **Runs.** Windows task `Media360Daily`, hourly, S4U, wrapper `scripts/cloud/run_media360_daily_scheduled.ps1` with caps `config/media360_daily_caps.keepa_only.json`, behind an external ladder gate `C:\Users\PC\Yousell.Online\ladder\gate.py --rung L2`.
  - Dry-run is the default. `--live` needs `MEDIA360_LIVE_ACK=<today>`. ControlPlane defaults to `shadow`. Three systemic failures lock out a market.
  - `docs/ops/MEDIA360_DAILY_SCHEDULE.md` says registration waits on QA and a Keepa plan upgrade. Current state [U]; it was locked out at the 2026-10-29 audit.
- **Key.** ASIN per market, plus `--kind asin|ean|sku` for `/media360-internal` (local sqlite `media360_id_index`).
- **UPI.** None. `research/catalogue/UPI_Source_Map_2026-11-12.csv` maps `public.ledger_products` (77,728 rows) to `upi_alias` and the Media360 sqlite tables to `upi_signal` / `upi_market`. Drive items are "stays on this PC".

**Gap.**
1. An ASIN or EAN to `product_key` resolver in `media360_internal.fetch` and in the lane builders.
2. Stats facts landed into `upi.fact`; media items treated as evidence only, keeping the publishability flags (rating and rank data from third-party marketplaces, and Drive media, are non-publishable by founder rule).
3. The 302-field Media360 contract crosswalked to the 583-field UPI definition. `docs/upi-v5/R04-crosswalk.md` is the starting point.
4. The page builder accepting a Universal ID.

---

## 6. SEO, AIO, GEO and ads

| Item | Path | Key | Runs | UPI |
|---|---|---|---|---|
| Theme JSON-LD, canonical, robots (AI crawlers) | `roadmap/phase2/amazon_own/theme2exsel/inc/seo.php` | Woo product, GTIN meta | in WordPress; deployed by `scripts/t2x_envision/live_ops.py deploy` | none |
| Envision SEO mu-plugin | `roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-seo.php`. Covers FAQPage, hreflang, sitemap pruning, IndexNow (once a day per URL), and first-touch source capture behind Exsel Consent. | Woo product | live on envision-connect.com | none |
| Offline Product+Offer JSON-LD generator | `roadmap/phase4/jsonld_generator.py`. Reads `data/processed/next_gen_outputs/Woo_Price_Recommendations.csv` and `reports/roadmap/phase1/icecat_content.sqlite`. | SKU/MPN = ASIN, GTIN = EAN-13 | manual, local files | none |
| Google Merchant Center feed (asset only, never submits) | `roadmap/phase4/merchant_feed_generator.py` | EAN | manual | none |
| Woo payload for fairfields.shop | `roadmap/phase1/uk_feed_to_store.py` (dry-run default) | SKU, EAN | manual | none |
| Meta Pixel | `envision-connect/mu-plugins/envision-meta-pixel.php`. PageView only; no consent gate by founder choice (2026-11-11). | n/a | live | none |
| Ad intelligence (not account use) | Meta Ad Library via Apify in `media360_stats` / `media360_fetch`; TikTok via `scripts/tiktok_fees.py`, `fetch_tiktok_prices.py`, `scripts/tiktok_sheet/*.gs` | brand, ASIN | manual or Media360 | none |
| Plans | `research/merchandising/reports/AI commerce strategy for theme2exsel editions.md`; `research/merchandising/Exsel-Platform-Component-Contract-2026-10-25.md`. The EDMC connector does not exist in code (`B_FUNNEL_SPINE.md` §1.5). | — | — | — |

- **Ad account management:** there is no Google Ads, Meta Ads or TikTok Ads campaign or API code in `scripts`, `roadmap`, `services`, `apps` or `integrations` [V, grep].
- **UPI side:** typed contexts exist for this (v9a `variant_account`: `ad_channel`, `claim_or_creative_id`, `merchant_item_id`; `owned_variant_market`: `ads_plan_version`, `ad_cost_basis`). They now exist in production schema (§0.3) but have no facts yet.

**Gap.** Feeds and JSON-LD are built from CSV and sqlite keyed on ASIN and EAN. A UPI-keyed feed would read the GTIN, price, availability and image facts by `product_key` plus market. It would take the Woo id from `ent_listing_product` and `merchant_item_id` from `variant_account`, and honour the non-publishable flags.

---

## 7. Envision store (envision-connect.com)

- **Code.**
  - Theme: `roadmap/phase2/amazon_own/theme2exsel/**`.
  - 25 live mu-plugins under `roadmap/phase2/amazon_own/envision-connect/mu-plugins/`, including the assistant bridge and widget, pricing bridge, cart price guard, enquiries, shipping (live DHL quote), DHL tracking, emails and email blocks, VAT invoice, SEO and Meta Pixel.
  - Emails: `envision-connect/emails/`.
  - Pipeline: `scripts/t2x_envision/` (set_prices*, `pricing_engine`, `pricing_learning`, `moq_sync`, `moq_feed`, `moq_daily`, `envision_status_db`, `qogita_sync`, `supplier_api_offers`, `live_ops`, `fms_sync/*`, `catfix/*`, `identity_stamp/*`).
  - Sheets (Apps Script): `scripts/dhl_sheet/{MOQ,DHL_Shipping,Envision_Quote,VAT_Link,Warehouse_Route}.gs`. "Calc-Link" is the "Calc Link ID" column of the Supplier Cost Calculator sheet, set in `VAT_Link.gs`; there is no standalone module.
  - Other: `scripts/storelink/*` (identity-only key registry across Woo sites, `sites.json`), `scripts/storefront_guard/*` (Amazon-field allowlist scan), `scripts/envision_polylang/*`, `security/exsel-shield/*` (mu-plugin with HMAC human token, spam scoring, AI-agent block; deploy over the Hostinger TRADE account), `security/exsel-consent/*`.
- **Assistant WordPress bridge** (`envision-assistant-bridge.php`):
  - signed read-only `/wp-json/t2x-catalogue/v1/{search,export,live}`;
  - `/wp-json/t2x-assistant/v1/{session,turn}`;
  - order status from `_wc_shipment_tracking_items`.
  - It fails closed (503) without Exsel Shield.
- **Tables.** Supabase migrations `supabase/migrations/20261111120000_envision_product_pricing.sql` and `20261111200000_envision_catalogue_status.sql`:
  - `app.envision_product_pricing` is upserted on every set-prices apply.
  - `app.envision_catalogue_status` (`store_id` pk, `sku`, `ean13`, `status`, `synced_utc`, `source_plan`) is replaced daily by `moq_sync --record-status`, and refuses to drop more than half the rows.
  - Writes log "pending migration" until applied. Applied state [U].
  - Pipeline reads: ITScope offers, a Qogita snapshot, the Keepa UK price (shared lease), and `public.keepa_history_observation` (`set_prices_sources.py`).
- **Keys.**
  - Woo `store_id`, SKU and EAN-13.
  - Store meta: `envision_gtin14` (identity stamp of 2026-11-12: 5,468 of 11,963 stamped, 635 conflicts, 5,860 without a barcode), mirrored to `exsel_gtin14` by StoreLink.
  - **UPI stamp:** `exsel_universal_id` and `exsel_universal_id_stamp` on 11,213 envision-connect.com products. Across four sites the total is 37,936: envisionconnect.shop 3,336, envision-connect.com 11,213, viralbargains.co.uk 11,869, exsel.shop 11,518 (`docs/upi-v5/R32-store-stamps-listings-gtin.md`).
  - The UPI side holds 37,711 rows in `upi.listing_state_version`, from the 2026-11-12 exports.
- **Runs (Windows tasks).**
  - `Envision-MOQ-Daily` 05:30: feed, then moq_sync dry run, backup, canary, full write, then `set_prices.py check`.
  - `Envision-Qogita-Sync` every 2 h.
  - Set-prices hourly at :20 (`set_prices_hourly.py`; `set_prices_hourly_scope.json` holds 38 listings after the 2026-11-25 change, T0 hourly and T1/T2 daily per founder ruling).
  - Manual: set-prices plan/apply, `live_ops`, Shield and Consent deploys.
  - The registration scripts for these tasks are not in the repo; only the names are (`reports/envision_bestseller_b2b/20261109_handover/HANDOVER.md:51`).
- **Gates.**
  - `PRICING_MODE` optimise (default).
  - Set-prices apply needs a verified backup.
  - moq_sync needs a backup under 12 h old, a clean 10-row canary the same day, and `MAX_DELTAS`.
  - ITScope failure stops the hourly run.
  - Prices show only to logged-in trade accounts (option `envision_uk_launch`).
- **Emails and Resend.** Envision uses WooCommerce templates. Resend SMTP is wired only for yousell.online (`integrations/yousell/mu-plugins/yousell-mail.php`, `e5_orders.php`). INFERRED: Envision does not use Resend.
- **DHL tracking.** `envision-dhl-tracking.php`: staff type the waybill into `_wc_shipment_tracking_items` and an order note is emailed. The quoting sheet never books.
- **UPI.** The code reads and writes no UPI table. The stores carry the UPI Universal ID meta, written by the external wrapper `C:/q/upi4/live/sites/upi_storelink.py`, which runs `scripts/storelink/storelink.py` with two extra keys.

**Gap.**
1. Key the pipeline on `exsel_universal_id`, or on `store_id` through `ent_listing_product`, then `product_key`, instead of `envision_gtin14`, SKU and EAN.
2. Add `product_key` to `app.envision_product_pricing` and `app.envision_catalogue_status`, or a view through `identifier_registry` (`site_sku` / `gtin`).
3. A recurring listing loader and stamp: 231 new products, 8 unstamped, 1 drifted.
4. Products without a barcode get only `MPN-` or `ASIN-` IDs.
5. The hourly scope JSON should read the funnel tier from UPI A26.03.
6. Prices, MOQ and offers could become `upi.fact` and `ent_offer` rows.

---

## 8. CRM, passports, crm-sync

- **CRM web.**
  - Netlify site `it-sales-crm-control-room` (`config/crm_notifications.json` `crm_base_url`). Code `apps/crm_web/` (Next.js, `@netlify/plugin-nextjs`, 2 GB server handler).
  - `/crm-api/*` redirects to the Supabase Edge Function `crm-api` (`supabase/functions/crm-api/*`, which reads `app.supplier`, `supplier_feed`, `inventory_lot`, `deal`, `role_assignment`, `provisioning_option` and `engine_build_request`, and writes `app.inbound_event`).
  - Pages: commissions, control-centre, customer-search, digest, fms, funnel-controls, ladder, my-updates, passports, products, reorder, **upi**, user-access, workflows, yousell.
  - Key: `(workspace, market, asin)` and `resultId`. Only `/upi` uses a Universal ID.
  - Switches:
    - `config/linked_app_control.json` with `app.control_switch` (0094), covering quote_deal_writes, warehouse_goods_in, digest and rep-update emails, managed_jobs and FUNNEL_TRIGGER_SPINE;
    - `CRM_FUNNEL_TIER_READ` (off);
    - `CRM_SUPABASE_FIRST_RUNTIME` (default off);
    - `funnelTierGate.enabled:false`.
- **Passports.**
  - Producer chain: `scripts/oneshot/p2p_full_run/*` (`run_p2p_pipeline`, `build_full_passports`, `keepa_pull`, `land_keepa_history`, `run_e7_live`, `run_e9_live`, `p2p_intelligence_land.edge.ts`, `withhold_cross_border_passports`).
  - Exporter: `scripts/export_p2p_passports_for_crm.py` turns `reports/p2p_passports/<run>/` into the committed `apps/crm_web/app/data/p2p-passports.json` (run `full-2026-10-03`; `--check` detects staleness).
  - CRM: `app/api/p2p-passports`, `app/api/products/[resultId]/p2p-passport`, `passports/[id]`, `lib/server/passport-*.ts`. Tables: `app.passport_source_receipt` (0100, immutable and proof-guard triggers) and `app.job_run`.
  - Key: passport id `<MK>_<ASIN>`; funnel pick `funnel:<M>:<ASIN>`. Manual; frozen dataset.
- **crm-sync.**
  - Railway, project `exsel-scraper`, service "Amazon-B2B" (INFERRED from the `railway.offload.toml` comment). `railway.toml` uses Dockerfile `infrastructure/docker/Dockerfile.crm-sync`, cron `5,35 * * * *`, `python scripts/cloud/crm_sync_entrypoint.py`, which calls `scripts/cloud/cloud_crm_sync.py` with an advisory lock.
  - Steps: provisioning to sheets, sheet writeback, transaction ids, `mirror_sheets_to_crm` (`app.sheet_mirror`), sales reconcile, data hub (`app.data_hub_snapshot`), quote_line_reconcile, warehouse_goods_in, crm_notifications, and **product_funnel** (writer-DSN-gated).
  - Switches: `CRM_SYNC_RECEIPTS=off` pauses it; `QUOTE_DEAL_AUTOMATION`, `WAREHOUSE_GOODS_IN`, `CRM_DIGEST_EMAIL`, `CRM_REP_UPDATE_EMAIL`, `RANKED_PRODUCT_SYNC_SOURCE`.
  - Second cron: `railway.offload.toml`, `20 2 * * *`, `cloud_sheets_offload.py`, writing `app.sheet_offload_*`. Dashboard wiring of this cron is not recorded [U].
- **Other.**
  - `services/crm_api` (FastAPI plus Alembic, authoritative `app.*` DDL; no deploy file; how it runs [U]). Its `canonical_matching.py` and `matching.py` are the natural callers of a UPI resolver.
  - `scripts/crm_revalidation/*` is manual and read-only, over `app.ranked_product`.
  - Customer Search: Netlify `apps/customer-search` with 9 functions plus scheduled `alert-retry` (`*/5`), keyed on EAN (`lib/crm_sync.js`).
- **UPI.** Only `/upi`, read-only.

**Gap.**
1. Add `upi_product_key` to `app.ranked_product`, `product_funnel` and `passport_source_receipt`, filled by a crm-sync step after the mirror, through `identifier_registry` (ASIN + market `UK`/…, or GTIN-14).
2. Link the CRM product page to `/upi/<universal_id>` once that column exists.
3. Re-key passports to (product_key, market).
4. Map Customer Search EAN to GTIN-14 and then `product_key`.

---

## 9. Intelligence Chain and Phase E economics

- **Code.** `scripts/intelligence_chain/phase_e/`:
  - adapters `chronos2_adapter`, `autogluon_adapter`, `dowhy_adapter`, `tabicl_adapter`, `heuristic_fallback`;
  - runners `run_chronos2_shadow`, `run_autogluon_shadow`, `run_dowhy_causal_gate`, `run_e11_economics`, `run_e12_toggle_matrix`, `run_e13_passport_chain`, `run_e14_shadow_canary`;
  - runtime `economics`, `toggle_policy`, `persistence`, `schema`, `passport`, `shadow_canary`;
  - materialisers `m1`-`m4`, `asof_join`.
  - Also `scripts/oneshot/p2p_full_run/run_e7_live.py` and `run_e9_live.py`, and the gate `scripts/intelligence_chain/run_disk_evidence_qa.py`.
- **Tables** (migrations 0079 and 0080): `app.intelligence_feature_snapshots`, `intelligence_engine_runs`, `intelligence_shadow_scores` (pk run_id, marketplace, asin), `intelligence_forecasts` (pk run_id, engine_id, model_identity, item_id, origin_utc), `intelligence_causal_receipts`, `intelligence_model_receipts`, `intelligence_outcome_snapshots`. Input: `public.keepa_history_observation` (pk asin, marketplace, csv_index, keepa_minute) and `public.content_signals`.
- **Runs.**
  - Pinned venvs on the founder PC (`ic19-chronos311`, `ic19-autogluon311`, `ic18-dowhy311`).
  - Hosted Railway service `chronos2-cpu` (`infra/chronos2_cpu/Dockerfile`, `serve.py`, port 8000, deployed from branch `railway/chronos2-cpu` by GH Action `sync-chronos2-railway-branch.yml`).
  - Legacy Modal route; RunPod alternative `infra/runpod/chronos2_autogluon/`.
  - Depth by funnel tier: T0 gets E7 and E9, T1 gets E7 (`config/ladder.json`).
- **Gates.**
  - Per-engine toggle `phase_e_<engine>`, env bridge `CRM_TOGGLE_PHASE_E_<ENGINE>`. A missing toggle means OFF (`toggle_policy.py`).
  - Shadow only: the live score and order are unchanged (E11 and E14). No recorded "on" state [U].
  - `run_disk_evidence_qa.py` is the fail-closed CLAUDE.md gate, run manually and not in CI. CI runs `intelligence-chain-windows-suite.yml` (pytest) on PRs.
- **Economics.** `runtime/economics.py`:
  - VAT is `ignore` for DE, FR, ES, IT, NL and US; UK is `inclusive` ((sell - cogs - ship) / 6).
  - `ACCEPTED_RANK_TO_UNITS_PROXIES` is empty, and the funnel reuses it.
- **Key.** `(marketplace, asin)` or `item_id` (format [U]).
- **UPI.** UPI reads `keepa_history_observation` once, in `upi_v4_load_market.py`, `census_v4.py` and `upi_v4_bench.py`. It writes nothing back. UPI has its own forecast identity, `upi.ent_forecast_issue` (v9c1b, now in production schema), but nothing loads `app.intelligence_forecasts` into it.

**Gap.**
1. Forecast inputs and outputs keyed by `product_key`: materialisers join `keepa_history_observation` through `identifier_registry`; forecasts land as `upi.fact` under `ent_forecast_issue`.
2. Economics as a UPI derived producer (`scripts/upi/producers/derived/rule_tables`) with both VAT conventions.
3. Shadow scores keyed by `product_key`.

---

## 10. Website and vendor references

Counts are tracked files, case-insensitive. "Code" excludes qa, reports, handoffs, outputs, research and docs.

| Term | All | Code | Role in this repo |
|---|---:|---:|---|
| exsel.ai / shop.exsel.ai | 475 / 278 | 90 / 75 | Brand and storefront domain. `publish/switch_site_domain.py`, legal-page builder. |
| yousell.online | 210 | 64 | Site built here: `scripts/oneshot/yousell_e5_*.py`, `integrations/yousell/**`, CRM `/yousell`. Mail via Resend. |
| sellontiktok.co.uk | 19 | 1 | Exsel Shield target; theme segment edition (plans). |
| viralbargains.co.uk | 58 | 12 | Woo site; 11,869 UPI-stamped; Shield target. |
| envision-connect.com | 434 | 64 | Live B2B store (§7). |
| envisionconnect.shop | 45 | 11 | Woo site; 3,336 UPI-stamped. |
| exsel.shop | 83 | 24 | Woo site; 11,518 UPI-stamped. |
| exsel.io | 1 | 0 | One QA snapshot only; unused. |
| exsel.trade | 41 | n/a | Segment edition and Shield target. |
| fairfields.shop | 1,125 | 124 | UK B2B storefront (PDP prototypes, `uk_feed_to_store.py`). Not in the UPI-stamped site list. |
| Hostinger | 155 | 20 | Hosts the Woo sites (TRADE account). SSH WP-CLI from `live_ops.py` and Shield `deploy.py`. |
| Netlify | 1,036 | 126 | CRM web and Customer Search sites. |
| Railway | 2,296 | 169 | crm-sync and offload crons, `chronos2-cpu`, pod-engine, the provider-proxy Function; project `exsel-scraper`. |
| Resend | 104 | 14 | Real use only on the yousell mail path; most hits are the word "resend". |
| LangSmith / Langfuse | 102 / 111 | 15 / 17 | Inventory and coverage docs only (`roadmap/ecosystem-board-overlay/**`, `platform_access_probe.py`). No SDK use. |

---

## 11. Deploy surfaces

| Surface | File | Deploys or runs | Schedule | UPI |
|---|---|---|---|---|
| Railway | `railway.toml` | crm-sync cron, Dockerfile `infrastructure/docker/Dockerfile.crm-sync`, `crm_sync_entrypoint.py` | `5,35 * * * *` | no |
| Railway | `railway.offload.toml` | Sheets to Supabase offload, `cloud_sheets_offload.py` | `20 2 * * *` (wiring [U]) | no |
| Railway | `services/pod-engine/railway.toml` and `Dockerfile` | COD/payment policy engine, `deployment_start.py`, `/healthz` | always-on | no |
| Railway | `infra/chronos2_cpu/Dockerfile` (branch `railway/chronos2-cpu`) | Chronos-2 and AutoGluon forecast HTTP | serverless | no |
| Railway Function | `scripts/oneshot/p2p_full_run/p2p_provider_proxy.function.ts` | provider proxy (Bun) | on request | no |
| Netlify | `apps/crm_web/netlify.toml` | CRM Next.js; `/crm-api/*` goes to the Supabase Edge Function | — | reads (`/upi`) |
| Netlify | `apps/customer-search/netlify.toml` | Customer Search with 9 functions | `alert-retry` `*/5 * * * *` | no |
| Supabase Edge | `supabase/functions/crm-api/*` (`deploy/DEPLOY-READY-crm-api-v8.md`), `supabase/functions/sheet-supplier-lookup/*` (EAN, ASIN or part number lookup over `public.fms_daily_products`) | CRM API; TikTok-sheet supplier lookup | on request | no |
| Supabase Edge | `scripts/oneshot/p2p_full_run/p2p_intelligence_land.edge.ts` | E7/E9 forecast landing | on request | no |
| Supabase migrations | `supabase/migrations/*.sql` (3: keepa_store_bridge_run_mode, envision_product_pricing, envision_catalogue_status) | DDL | manual | no |
| Alembic | `services/crm_api/migrations/{versions,proposed}` (`versions` to 0093; `proposed` 0094-0105) | `app.*` DDL; 0104 and 0105 adopt `upi` | manual | yes (0104, 0105) |
| UPI DDL | `research/catalogue/*.sql` through `upi_prod_apply/apply_prod.py` | `upi` schema chain | manual (applied 2026-11-24) | yes |
| GitHub Actions | `forecast.yml` (dispatch; supplier costs and Sheets export), `intelligence-chain-windows-suite.yml` (PR), `landed-costs-intake-sync.yml` (**cron `*/15`**, the only scheduled one), `step8-queue-gate-windows.yml` (PR), `supplier-cost-sync.yml` (dispatch), `sync-chronos2-railway-branch.yml` (push), `v18-execution-order-guard.yml` (PR) | CI and syncs | as listed | no |
| Cloudflare Pages | `deploy/cloudflare-pages/` | internal forecast dashboard shell behind Access; artifacts to R2 | — | no |
| Hugging Face Space | `deploy/huggingface-tabfm-space/` | TabFM Gradio runtime | — | no |
| WordPress / Hostinger | `scripts/t2x_envision/live_ops.py`, `integrations/wp_theme/*`, `security/exsel-shield/deploy.py`, `security/exsel-consent/deploy.py` | theme, mu-plugins, Shield, Consent | manual | stamp meta only |
| Windows tasks (founder PC) | `Media360Daily` (hourly), `ExselCapturePump_Mon/Thu`, `ExselCRM-EngineBuild-Dispatcher` (every minute; consumes `app.engine_build_request`), Keepa scheduler (hourly tick), Keepa Sheets watcher, manual-upload watcher (at logon), `Envision-MOQ-Daily` (05:30), `Envision-Qogita-Sync` (2 h), set-prices hourly (:20) | see §4, §5, §7 | as listed | **none** |

Task XMLs in git are limited to `roadmap/ecosystem-board-overlay/overlay/schtasks_backup_20260916/`. Live registration state of every task [U].

---

## 12. Concrete integration actions (ordered)

1. **Expose one resolver in production.** Create `upi.resolve_product(kind, value, market)` or a view over `identifier_registry`, `key_state` and `product_display`. It folds `GB`/`co.uk` to `UK` for ASIN scope, pads EAN to GTIN-14, and returns `product_key` plus `universal_id`, refusing on ambiguity. The rules should be the `funnel_tier_upi.bind` rules (already tested). Grant it to `crm_runtime` and `funnel_writer`.
2. **Funnel.** Commit `funnel_tier_upi.py` and the `run_prod --tiers` change after Codex QA. Finish and receipt `run-6`. Add `upi_product_key` to `app.product_funnel` and `product_funnel_history` in the builder (`build_product_funnel.py:1368,1512`).
3. **crm-sync.** Add a step that stamps `upi_product_key` on `app.ranked_product`, `passport_source_receipt` and the `envision_*` tables. Make it a recurring UPI refresh, the missing R28 job: the listing loader plus the Keepa refresh (`run_prod --refresh`).
4. **Media360 and provider schedule.** Read tiers from UPI A26.03 and produce `provider_last_refresh` from `upi.fact.recorded`. That unblocks PR 215's `provider_tier_schedule_enabled`.
5. **Spine.** Before G06 and G13 are wired, replace or bridge `app.spine_product_alias` to `upi.identifier_registry`.
6. **Envision and stores.** Key set-prices, MOQ and status on `exsel_universal_id` / `product_key`, and schedule the stamp and listing loader for new products.
7. **Intelligence Chain.** Re-key the materialisers by `product_key`; land forecasts into `upi.ent_forecast_issue` facts.
8. **CRM.** Link product pages to `/upi/<universal_id>`; verify `/upi` against production (handover item 1(c)).

## 13. Not verified (needs a live check)

- Live state of every Windows task, Railway service and Netlify site (including enabled flags, `*_LIVE_ACK` values and last runs).
- Live `alembic_version` and whether 0103 is applied.
- Row counts of `app.product_funnel`, `ranked_product`, `envision_*`, and whether the Envision Supabase migrations are applied.
- Phase E toggle values.
- Whether the UPI A26.03 tiers are landed in production: run-6 had no receipt at the time of reading.
- Whether Media360 is still locked out (as at the 2026-10-29 audit).
- The `item_id` format in `app.intelligence_forecasts`; the key column of `public.content_signals`.
