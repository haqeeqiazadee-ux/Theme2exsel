# Packet C: FMS, ITScope, Qogita, exsel.ai (yousell-admin), roadmap platform, infrastructure

Evidence packet for the UPI and Funnel Integration Map. Date: 2026-11-25. Agent: claude. Mode: READ-ONLY. No repository was modified, nothing was committed, and no database or network connection was made.

- UPI means the Universal Product Inventory: the `upi` schema on DM CRM (`xatuihgeerszhybqlzyn`), one `product_key` per product. `identifier_registry` maps ASIN (per market), GTIN (14-digit) and MPN to `product_key`.
- Funnel means `app.product_funnel` on DM CRM: tiers T0 to T4 per product per market, built by Amazon-B2B `build_product_funnel.py`.
- "INFERRED" marks a statement that was not read directly from a file.
- Secrets: names only. No values, DSNs, keys or passwords are reproduced, and no ITScope prices or distributor names are given.

## 0. Evidence base (which trees were read)

| Repo | Path read | Ref | Note |
|---|---|---|---|
| Scraper-app | `C:/Users/PC/Scraper-app-verified` | `origin/main` = `8d18b86` (2026-11-12, PR #34) | The local checkout is a junction to `E:\Scraper-app-verified_MIGRATED` at `cb470e7` (2026-11-02), which is behind `origin/main`. The ITScope executor and the Qogita hot refresh exist only on `origin/main`. All paths below are on `origin/main`. |
| FMS | `C:/Users/PC/FMS` | not a git repo | Local copy of the legacy FMS: `B2B Data Analyzer/` (PHP plus Streamlit admin), a 2.7 GB MySQL dump `u859896545_fms.sql` (Hostinger), a feed-source snapshot dated 2026-08-09, and restricted credential files. The credential files were not opened. |
| yousell-admin | `C:/Users/PC/yousell-admin` | local `main` = `290e2d9e`; `origin/main` = `0b906dd1` | `services/envision-assistant` (PRs #318 to #321) exists only on `origin/main`. The media/STT branch `feat/envision-assistant-media-20261117` is unmerged. The canonical worktree is `E:/yousell-admin_MIGRATED`. |
| unified-agentic-ai-platform-roadmap | `C:/Users/PC/unified-agentic-ai-platform-roadmap` | `c7ee7d8` (2026-10-20, PR #14 `integ/spine-s8`) | The platform runtime: P2P passport, spine register, workflow API. |
| Yousell.Online | `C:/Users/PC/Yousell.Online` | not a git repo | A strategy and research workspace with no app code. It holds funnel delivery-status docs, the "ladder" QA monitor (a local static site on port 8765), and the Hostinger audit. |

## 1. Security flags (no values copied)

1. **Scraper-app `DEPLOY.md`.** The file is git-tracked, also on `origin/main`, and contains one credential-shaped Postgres DSN with an inline password for the My Scraper project. Rotate it and remove it from history.
2. **roadmap `.runtime-env-sources/`.** The folder is gitignored and has 0 tracked files, but on disk it holds copies of Amazon-B2B `.env.local` with plaintext DSNs: DM CRM admin, runtime and paid logins, and the My Scraper DB. It is local-only, but it is a credential sprawl risk.
3. **`C:/Users/PC/FMS`.** It holds `feed_credentials.RESTRICTED.json`, `supplier_feed_sources_credentials.RESTRICTED.sql` and `railway-fms-ingest.env` in plain files outside any repo. They were not opened.

## 2. Cross-cutting findings

1. **No UPI anywhere in these repos.** `upi.`, `identifier_registry` and `product_key` (in the UPI sense) have zero hits in Scraper-app, yousell-admin, the roadmap and FMS.
2. **Funnel tiers have exactly three consumers in these repos:**
   - Scraper-app `services/feed-management/itscope_token_plan.py:41`: `SELECT ean13, tier, sales_rank, supplier FROM app.product_funnel WHERE workspace_id=%s AND ean13 IS NOT NULL`.
   - Scraper-app `services/feed-management/qogita_tier_plan.py`: the same shape, plus `brand`.
   - roadmap `packages/p2p_passport/spine_evidence.py:48-53`: admission requires an authoritative receipt from `app.product_funnel` with a tier in `{T0..T4}` and an input receipt from `app.ranked_product`.
   - All three read `ean13`, not `product_key`. The two FMS planners select no market column and collapse tiers across markets ("best class across markets").
3. **Four competing product identities exist, and none is UPI:**
   - FMS `fms_products.id` (int), unique on `(mpn, brand)`.
   - yousell `products.id` (uuid), plus `product_canonical_map.canonical_product_id` (deterministic UUID: gtin/upc/ean, then asin, then brand_title_hash).
   - roadmap `p2p_product_canonical_map.canonical_product_id`: UUIDv5 with a fixed namespace; GTIN-14 with mod-10 check first, then ASIN plus marketplace, then brand_title_hash. A conflicting GTIN-derived and ASIN-derived id is HALTED (`packages/p2p_passport/identity.py:1-80`).
   - Scraper-app FMS spine `product_id` (`spine-key-v1`, PROPOSED, flag OFF), with alias keys ASIN+market, GTIN-14, MPN+manufacturer and SUPPLIER_SKU+supplier.
   - All four are natural feeders into `upi.identifier_registry`. Decide per system whether it is replaced, mapped, or becomes a write-through.
4. **GTIN normalisation is split three ways:**
   - The ITScope and Qogita planners use `normalise_ean` (`itscope/token_budget.py:131-141`): 8 or 13 digits, and never 14. A GTIN-14 with a leading 0 is cut to 13, and a case-pack GTIN-14 with a non-zero indicator is dropped (returns None).
   - Qogita snapshot `norm_gtin` (`qogita_fms_sync.py:231-235`) uses `zfill(13)`.
   - The legacy FMS matcher (`core/matcher.py:351-361`) strips ".0" only.
   - GTIN-14 with a check digit is already implemented in four places: the FMS spine (`spine_contract.py:53-82`), connectors `canonical_gtin` (`packages/connectors/providers/core/identifiers.py:37-45`), the envision-assistant `identifiers.ts:11` (a port of Amazon-B2B `idstamp_gtin14()`), and the roadmap `identity.canonical_gtin`. UPI should adopt the `idstamp_gtin14` rule and every consumer should call one shared function.
5. **The tier name collides.** yousell-admin already has freshness/TTL tiers T0 (live) to T6 (static) (`supabase/migrations/20260616000300_ttl_param_registry.sql`, `src/lib/predictive/freshness-sweeper.ts:7`). Its `/admin/funnel` page is an analytics funnel (`src/app/api/admin/analytics/funnel/route.ts:38-62`), not T0 to T4. Use a distinct column name such as `funnel_tier`.
6. **Funnel and UPI live on DM CRM; the consumers live elsewhere.** FMS is on My Scraper (`pspnuohejsbcavdtardv`) and exsel.ai is on `gqrwienipczrejscqdhk`. There is no cross-project FDW or replication in any repo. Today's bridges:
   - read-only DSNs (`ITSCOPE_FUNNEL_DSN`, `QOGITA_FUNNEL_DSN`) straight into DM CRM, with workspace RLS through `set_config('app.workspace_id', ...)`;
   - an HTTPS proxy with receipts (roadmap `SPINE_PROXY_BASE_URL`).
   UPI needs the same pattern: a read-only login or a proxy route that returns `product_key` and per-market `funnel_tier`.

## 3. Component summary

| # | Component | Repo | Keys on today | Store (project) | Runs | Reads funnel or UPI | Size of gap to UPI |
|---|---|---|---|---|---|---|---|
| A | FMS supplier-feed ingest | Scraper-app | `(mpn, brand)` -> `fms_products.id` | My Scraper `public.fms_*` | Railway `fms-ingest` (always-on worker, daily 07:30 UTC) | No / No | M |
| B | FMS spine (strict ingress) | Scraper-app | `spine-key-v1` product_id plus aliases | My Scraper `fms_spine_*` (PROPOSED, not applied) | inside A and F; `FMS_SPINE_ENABLED=0` | No / No | Design decision |
| C | Daily FMS materialise and sheet | Scraper-app | `fms_products.id` | `v_fms_sellable_offers` -> `fms_daily_products` | inside A | No / No | S |
| D | Control-plane FMS API | Scraper-app | `fms_products.id`, mpn/brand search | My Scraper | Railway `control-plane` | No / No | S |
| E | ITScope fetch executor | Scraper-app | funnel `ean13` (8/13) -> ITScope PUID -> FMS product | DM CRM (read) + My Scraper + store DB | Railway `itscope-fms`, hourly cron | **Yes** / No | M |
| F | Qogita daily full download | Scraper-app | GTIN -> `gtin13` as `(mpn, brand)` | My Scraper (`qogita_catalog_events`, `fms_*`) | Railway `qogita-fms`, 05:00 UTC | No / No | S |
| G | Qogita hourly hot refresh | Scraper-app | funnel `ean13` + `brand` -> `(gtin13, brand)` | DM CRM (read) + My Scraper | Railway `qogita-fms-hot`, hourly (service not created) | **Yes** (T0 only) / No | M |
| H | Supplier feed sources registry | Scraper-app / FMS | `vendor_name` | `fms_supplier_feed_sources` | read by A, D, E, F | No / No | S (add source_group) |
| I | Legacy PHP/Streamlit FMS admin | FMS folder, Scraper-app | `master_products (mpn, brand)` | Hostinger MySQL (retired) | Hostinger PHP (INFERRED retired) | No / No | Out of scope |
| J | Connectors (Keepa, Rainforest, DataForSEO, Apify, TikHub) | Scraper-app | ASIN / GTIN-14 `Subject` | none | in workers | No / No | S |
| K | Envision assistant (LangGraph.js) | yousell-admin | WooCommerce `product_id`; `gtin14` payload | Qdrant + Redis (Railway); no Supabase | Railway project `envision-assistant` (EU) | No / No | L |
| L | AI router + cost monitor | yousell-admin | none (task-keyed) | `ai_usage_log`, `ai_cost_thresholds` (gqrw...) | Netlify app, backend, envision bundle | No / No | Optional |
| M | Langfuse OTLP / LangSmith tracing | yousell-admin | correlation id | Langfuse Cloud; LangSmith | in callers | No / No | XS (metadata) |
| N | Forecasting (Chronos-2 / AutoGluon) | yousell-admin | `products.id` uuid / `product_id` text; ASIN fallback | `forecast_precompute` etc. (gqrw...) | Modal app `exsel-chronos2-forecasting`, crons 03:00 and 03:30 | No / No | M |
| O | Product and catalogue models | yousell-admin | `products.id` uuid, `product_identifiers`, `product_canonical_map` | gqrw... `public` | n/a | No / No | L (foundational) |
| P | Backend (Express/BullMQ) | yousell-admin | `products.id`, `external_id` | gqrw... | Railway `exsel-backend` (project `chic-dream`), `api.exsel.ai` | No / No | M |
| Q | Next.js admin/client app | yousell-admin | `products.id`, `shop_products` | gqrw... | Netlify `exsel-admin` (exsel.ai, admin.exsel.ai) | No / No | S |
| R | Agent graphs (squad graph, composite sidecar, A2A) | yousell-admin | per-platform / `products.id` | gqrw... `squad_agents` | local / Railway `exsel-composite` (likely not serving) | No / No | S |
| S | Scraper platform (My Scraper) | yousell-admin `tools/scraper-engine`, Scraper-app | URL/task (INFERRED) | My Scraper | Railway `exsel-scraper`, `scraper.exsel.ai` | No / No | S |
| T | WooCommerce stores (envision-connect.com, exsel.shop, yousell.online) | external (WP); clients in yousell-admin | WP product id, `_global_unique_id`, `envision_gtin14`, SKU | WordPress DBs (Hostinger) | Hostinger | No / No | M |
| U | Resend email | yousell-admin | product id/title in alerts | n/a | Netlify app + backend | No / No | XS |
| V | P2P passport and spine register | roadmap | `canonical_product_id` (UUIDv5) / `candidate_id` | SQLite on a volume; PG migrations NOT APPLIED | Railway `exsel-unified-platform` / `unified-api` | **Yes** (tier receipt) / No | M |
| W | Yousell.Online ladder monitor | Yousell.Online | rung/run ids | local JSON | local `python -m http.server 8765` | reads funnel status docs only | n/a |

## 4. Component blocks: Scraper-app (FMS, ITScope, Qogita)

### A. FMS supplier-feed ingest
- **Code:**
  - `services/feed-management/run_feeds.py`, `main.py` (`_legacy_main` at 121-136).
  - `feeds/db_sources.py`, `core/matcher.py`, `core/database.py`, `adapters/vendor_a_csv.py`.
  - `fms_worker.py`, `fms_run_requests_sql.py`.
- **Purpose:** Fetches every enabled supplier feed (HTTP, FTP, SFTP, IMAP, API) and upserts products and offers. The worker then rebuilds `fms_daily_products` and the Daily FMS sheet.
- **Identifier:**
  - Product identity is `(mpn, brand)`: `uq_products_mpn_brand` (`core/database.py:82-120`).
  - The mode is set by `VENDOR_PRODUCT_UNIQUE_BY`, one of mpn_brand, mpn, asin, mpn_brand2 or title70 (`matcher.py:393-402`).
  - EAN and ASIN are attributes only.
  - Supplier SKU is not stored ("SKU = MPN", README-FMS-INGEST).
- **Tables:**
  - Database: My Scraper `pspnuohejsbcavdtardv` `public` (README-FMS-INGEST.md:17; via `FMS_DATABASE_URL`, `FMS_TABLE_PREFIX=fms_`).
  - Reads `fms_supplier_feed_sources`.
  - Writes `fms_products`, `fms_vendor_offers`, `fms_run_requests`, and the `last_*` stamps on sources.
  - Slim schema (`FMS_SLIM_SCHEMA`): offers carry no `master_product_id` or `match_key`. `init_db()` is a no-op on Postgres.
- **Runs:**
  - Railway service `fms-ingest` (`infrastructure/railway/fms-ingest.toml`): `python services/feed-management/fms_worker.py`, always restart, 1 replica, no cronSchedule.
  - The worker self-enqueues a `source='schedule'` row at `FMS_WORKER_DAILY_UTC` (default 07:30). The CRM enqueues `source='crm'` rows.
  - An advisory lock allows one run at a time.
- **Switches:** `FMS_WORKER_DAILY_UTC` (empty disables), `FMS_FEED_FAILURES_FATAL`, the fetch/ingest timeouts, and the per-source `enabled` / `run_ingest` flags.
- **Funnel/UPI:** neither.
- **Gap:**
  1. Add a `fms_product_upi(fms_product_id, product_key)` mapping, or a `product_key` column on `fms_products`. This is a founder-gated ALTER.
  2. Resolve in the matcher via `identifier_registry`: GTIN-14 (`zfill(14)` plus check digit) first, then MPN, falling back to `(mpn, brand)`.
  3. Replace the ".0 strip" EAN handling with the shared GTIN-14 function.

### B. FMS spine (strict ingress), PROPOSED
- **Code:** `services/feed-management/spine_*.py`. Wired at `main.py:131` and `qogita_fms_sync.py:252,308,358,501,569`.
- **Migration:** `migrations/20261019_spine_fms.PROPOSED.sql`. Not applied, and no runtime module executes it.
- **Identifier:** `spine-key-v1` product_id. Aliases are ASIN+market, GTIN-14, MPN+manufacturer and SUPPLIER_SKU+supplier. Markets are restricted to `{DE, FR, ES, IT, UK, US}` (`spine_contract.py:25`).
- **Tables (proposed):** `fms_spine_source_versions`, `fms_spine_products`, `fms_spine_aliases`, `fms_spine_admissions`, `fms_spine_quarantine`, `fms_spine_run_links`, and the view `fms_spine_receipts`. All have FORCE RLS on `app.workspace_id`.
- **Switch:** `FMS_SPINE_ENABLED`, default 0 (OFF).
- **Gap:** This is the closest overlap with `identifier_registry`. Decide one of two options:
  - (a) retire the spine alias table in favour of UPI;
  - (b) make the spine a writer into UPI.
  Its GTIN-14 rule already matches what UPI needs.

### C. Daily FMS materialise and Google Sheet
- **Code:** `daily_fms_materialize.py` (SQL at 59-180), `export_daily_fms.py`, `daily_fms_layout.py`, `daily_fms_compact.py`, `daily_fms_budget.py`, `supplier_locations.py`.
- **Purpose:** One row per product with ranked suppliers, written to the Daily FMS tab.
- **Identifier:** `fms_products.id`. Output columns are mpn, sku (= mpn), asin, title, ean, brand and category.
- **Tables:**
  - Reads `public.v_fms_sellable_offers`. That view sits over `v_fms_offer_freshness`, which joins `fms_vendor_offers` to `fms_offer_staleness_policy`.
  - The view is not created in this repo. The only replica DDL is `tests/itscope_pg.py:41-131`, copied from Amazon-B2B `fms_install_staleness_gate.py`. INFERRED: it exists only in Supabase.
  - Writes `fms_daily_products` (PK `product_id`, rename-swap), `fms_supplier_locations`, `fms_run_requests`.
- **Runs:** inside the `fms-ingest` worker. DM CRM reads `fms_daily_products` with role `FMS_DAILY_READER_ROLE` (default `crm_fms_reader`).
- **Switches:** `DAILY_FMS_*` (sheet id, tab, layout, slots, FX), `FMS_MATERIALIZE_BUDGET_SEC`.
- **Gap:** Carry `product_key` into `fms_daily_products` in the same INSERT..SELECT. The CRM funnel join then becomes `product_key` instead of an EAN or MPN match.

### D. Control-plane FMS router
- **Code:** `services/control-plane/routers/fms.py`.
- **Routes:**
  - Read: `/fms/products`, `/products/{id}`, `/offers`, `/suppliers`, `/stats`, `/feed-sources`, `/ingest-runs`, `/runtime-diagnostics`.
  - Write: `trigger-fetch`, `run-all`, `toggle`, and feed-source CRUD. Write routes need an admin or operator JWT.
- **Identifier:** `fms_products.id`, plus MPN/brand/title search.
- **Runs:** Railway `control-plane` (root `railway.toml`: Dockerfile `infrastructure/docker/Dockerfile.railway`, `python run.py`, health `/health`).
- **Gap:** Add a `product_key` filter and response field.

### E. ITScope fetch executor
- **Code:**
  - Entry point: `services/feed-management/itscope_fms_sync.py` (987 lines).
  - Planner: `itscope_token_plan.py`.
  - Package `itscope/`: `token_budget.py`, `token_budget.json`, `token_ledger.py`, `execution_store.py`, `client.py`, `transport.py`, `normalize.py`, `identity.py`, `landing.py`, `envision_source.py`, `contracts.py`, `direct_feed_map.json`, `gate_itscope_executor.py`.
  - Coverage report: `itscope_coverage_report.py`.
- **Purpose:** Plans and executes ITScope calls under a monthly call cap. It lands one `ITScope` vendor offer per FMS product (EU region, EUR, net, unit 1, in stock, fresh within 8 days).
- **Offer rules:**
  - A distributor offer is suppressed when that distributor's direct feed has a fresh in-stock offer for the product.
  - A row is deleted only on explicit invalidation or proven-complete absence (`landing.py`, `normalize.py:1-50`, `contracts.py:29`).
- **Identifier:**
  - Funnel `ean13`, normalised to 8 or 13 digits.
  - `itscope_identity.ean varchar(13)` maps to ITScope PUID; CHECK constraint `^([0-9]{8}|[0-9]{13})$` (`itscope/050_token_ledger.sql:21`).
  - FMS product match is by EAN, brand and MPN; ambiguous matches are quarantined (`landing.py:226-250`).
- **Tier mapping** (`itscope/token_budget.json`):

  | Class | Sources |
  |---|---|
  | hot (1 h) | `funnel:T0`, `envision:ok` |
  | warm (24 h) | `funnel:T1`, Envision needs_* / provisional_duty |
  | cool (168 h) | `funnel:T2` |
  | cold (720 h) | `funnel:T3`, other `envision:*` |
  | T4 | Keepa-only, no supplier; special lane capped at 250 new per day |

  Plan order is hot, discovery_hot, warm, discovery_warm, then a 25% floor share for the lower lanes.
- **IT vs non-IT:**
  - An EAN is excluded when every funnel row names a supplier in `source_group.excluded_suppliers` (`token_budget.py:180-193`). That list holds the two non-IT FMS suppliers: Qogita, plus one cash-and-carry feed.
  - T4 rows with no supplier and Envision rows are kept.
- **Tables read:**
  - DM CRM, read-only via `ITSCOPE_FUNNEL_DSN` with RLS: `app.product_funnel`, and `app.envision_catalogue_status`, falling back to `app.envision_product_pricing` (`envision_source.py:35-43`).
  - My Scraper: `fms_products`, `fms_vendor_offers`, `fms_supplier_feed_sources`, `fms_offer_staleness_policy`, `v_fms_sellable_offers`.
- **Tables written:**
  - `050_token_ledger.sql` (store DB `ITSCOPE_STORE_DSN`; INFERRED same project as FMS): `itscope_call_ledger`, `itscope_identity`.
  - `051_itscope_execution.sql`: `itscope_day_plan`, `itscope_generation`, `itscope_batch_run`, `itscope_account_block`, and on the FMS DB `itscope_offer_source`, `itscope_quarantine`.
  - `052_itscope_landing_receipt.sql`: `itscope_landing_receipt`.
  - Offers: `fms_vendor_offers` (vendor `ITScope`).
- **Runs:** Railway `itscope-fms` (`infrastructure/railway/itscope-fms.toml`): `python services/feed-management/itscope_fms_sync.py --live --store pg`, cron `0 * * * *`, restart never.
- **Switches and state:**
  - `ITSCOPE_LIVE`: absent means every tick refuses with `LIVE_NOT_ENABLED` (exit 2, no network). INFERRED OFF until the go-live runbook runs.
  - Go-live preconditions: migrations 050/051/052 applied; a funnel login that is not a superuser and cannot bypass RLS; the `--probe-facts` run with `ITSCOPE_PROBE_ACK`.
  - Other gates: `FUNNEL_TOO_OLD` (more than 14 days), `ACCOUNT_BLOCKED`, `PROXY_REQUIRED`, `HOST_NOT_ALLOWED`.
  - Env names: `ITSCOPE_API_USER`, `ITSCOPE_API_KEY`, `ITSCOPE_PROXY_URL`, `ITSCOPE_STORE_DSN`, `FMS_DATABASE_URL`, `ITSCOPE_FUNNEL_DSN`, `CRM_WORKSPACE_ID`.
- **Funnel/UPI:** reads funnel tiers, yes. UPI, no.
- **Gap:**
  1. Change `FUNNEL_SQL` to select `product_key`, `market` and `funnel_tier` (or read a UPI view), and build the population by `product_key`.
  2. Widen `itscope_identity.ean` to GTIN-14 (or key it by `product_key`) and replace the 8/13 CHECK constraint.
  3. Resolve `identity._fms_candidates` through the FMS-to-UPI mapping instead of an EAN/brand/MPN match.
  4. Define per-market tier collapsing explicitly.
  5. Move the source-group lists from supplier-name strings to a `source_group` column (see H).

### F. Qogita daily full download
- **Code:** `services/feed-management/qogita_fms_sync.py` (601 lines).
- **Purpose:** Triggers a catalogue download, waits for the webhook row, downloads the CSV, and snapshots it into FMS. Stale Qogita offers are deleted unless the empty-catalogue floor refuses.
- **Identifier:** CSV `GTIN`, normalised to 13 digits. It is stored as `fms_products.mpn = ean = gtin13` with `ON CONFLICT (mpn, brand)` (`:273-276`). Vendor is `Qogita UK Ltd`, `price_gbp`, `supplier_class='SCRAPED'`.
- **Tables:**
  - Reads `public.qogita_catalog_events` (receiver DB `SUPABASE_QOGITA_DB_URL`; My Scraper, written by the edge function `qogita-webhook`).
  - Reads and writes `fms_products`, `fms_vendor_offers`, `fms_supplier_feed_sources`.
- **Runs:** Railway `qogita-fms` (`infrastructure/railway/qogita-fms.toml`): `python services/feed-management/qogita_fms_sync.py --max-wait-min 45`, cron `0 5 * * *`.
- **Switches:** `QOGITA_MIN_FRESH_ROWS` (1000) and `QOGITA_MIN_FRESH_RATIO` (0.5) form the bad-catalogue floor. Also `FMS_SPINE_ENABLED`.
- **Gap:**
  1. Resolve each GTIN through `identifier_registry` and write `product_key`.
  2. Fix the brand-in-key split: one GTIN with two brand spellings currently makes two FMS products.

### G. Qogita hourly hot refresh (`qogita-fms-hot`)
- **Code:** `qogita_fms_sync.py --scope hot` (`_scoped_hot` at 489, `_scoped_snapshot` at 347, `_qogita_brands` at 432), `qogita_tier_plan.py`, `qogita_tier_budget.json`.
- **Purpose:** Each hour, takes funnel T0 targets whose selected supplier is Qogita, downloads a brand-filtered in-stock catalogue, and lands price and stock only for those `(gtin13, brand)` targets. Out-of-stock targets are removed.
- **Limits:**
  - `scoped_classes=["hot"]`; 50 brands per request; 23 scoped requests per day.
  - The 05 UTC hour is skipped.
  - It lands only after the daily full download (`last_ingested_at` at or after 05 UTC), or after 6 hours of grace.
- **Tables:** DM CRM `app.product_funnel` (read-only `QOGITA_FUNNEL_DSN`). My Scraper `fms_products`, `fms_vendor_offers`, `fms_supplier_feed_sources`.
- **Runs:** Railway `qogita-fms-hot` (`infrastructure/railway/qogita-fms-hot.toml`), cron `0 * * * *`.
- **State:**
  - The toml says "OFF until the founder creates this service on Railway".
  - Every tick refuses with `QOGITA_TIER_LIVE_OFF` (exit 3) unless `QOGITA_TIER_LIVE=1`.
  - It also refuses under `FMS_SPINE_ENABLED=1`.
- **Gap:** Make targets `product_key` rows. Replace the brand lookup through `fms_products.mpn` with the UPI mapping. Replace the `group_supplier` string with `source_group`.

### H. Supplier feed sources registry
- **Tables:** `fms_supplier_feed_sources` (Supabase) and legacy MySQL `supplier_feed_sources`. Columns are: id, vendor_name, protocol, url/host/remote_*, imap_*, region, default_currency, enabled, run_ingest, col_mpn/ean/title/brand/category/stock/price/currency, password_env, extra_env, and the last_* stamps.
- **Snapshot (`C:/Users/PC/FMS/fms_supplier_feed_sources_snapshot_20260809T114500.json`):** 13 sources, all enabled with run_ingest=true and all mapping both EAN and MPN columns. 12 are EU IT distributors (sftp, url, imap, ftp) and 1 is Qogita UK (api, UK). Names are withheld.
- **Source groups:** No group, tier or IT/non-IT column exists. The IT/non-IT split lives only in the JSON configs: `token_budget.json` `source_group.excluded_suppliers` and `qogita_tier_budget.json` `group_supplier`. `admin_app.py:8521-8560` has an unrelated "IT Deals vs Non-IT" brand filter.
- **Gap:** Add `source_group` (it | non_it) and `refresh_tier_policy` columns, so supplier-name strings stop being the source of truth.

### I. Legacy FMS (Hostinger MySQL, PHP/Streamlit)
- **Paths:**
  - `C:/Users/PC/FMS/B2B Data Analyzer/` (`index.php`, `admin_app.py`, `Deal Rules.txt`, `core/`, `feeds/`).
  - The same code lives under Scraper-app `services/feed-management/`.
- **Dump `u859896545_fms.sql` (Hostinger MySQL):**
  - `master_products` and `products`: `(id, mpn, brand, ean, asin, match_key)`, unique `(mpn, brand)`.
  - `vendor_offers`: `product_id`, `master_product_id`, mpn, brand, ean, `match_key`.
  - Plus `keepa_stats`, `generated_deals`, `cross_dist_deals`, `supplier_registry`, `restricted_brands`, `vendor_offer_price_history`, `amazon_bestsellers`.
- **State:** Scraper-app `system/development_log.md:2279` records "Migrated from MySQL (Hostinger) to Supabase PostgreSQL". INFERRED: retired.
- **Gap:** Out of the UPI path unless the deal engine is revived. `match_key` is a historical precedent for a cross-supplier key.

### J. Connectors (no product tables)
- **Code:** `packages/connectors/providers/core/identifiers.py` and `subject.py` (ASIN, GTIN-8/12/13/14, ISBN, UPC-E; canonical GTIN-14), plus `keepa/`, `rainforest/`, `dataforseo/`, `apify/`, `tikhub/`.
- **Own-store hosts:** `apify/us_routes.py:77` lists `OWN_STORE_HOSTS = shop.exsel.ai, exsel.shop, www.exsel.shop, yousell.online, www.yousell.online`.
- **Gap:** Attach `product_key` to `Subject` and to receipts.

### K. Other Scraper-app pieces
- `services/worker-*` (http, browser, ai, hard-target) and `apps/*` are generic scraping workers and UI shells. Neither has a product table.
- Netlify site (`netlify.toml`): base `apps/web`, publish `dist`. `/api/*` proxies to `https://scraper.exsel.ai/api/:splat`.
- `render.yaml`: a free-plan "scraper-platform" service. INFERRED unused.
- GitHub Actions (`build-desktop`, `build-extension`, `ci`, `claude-e2e`, `deploy`): push, PR or dispatch only, with no schedules.
- Untracked `itscope/001..049_*.sql` (about 40 more `itscope_*` tables, e.g. `itscope_gtin_alias_proofs` with `gtin14`) exists only in the E: worktree, not on origin/main. INFERRED: an abandoned earlier build. Do not map to it without confirming.

## 5. Component blocks: yousell-admin (exsel.ai)

### K. Envision assistant (`services/envision-assistant`, origin/main only)
- **Code:**
  - Graph: `src/graph.ts:577-721` (StateGraph nodes guard_in, route, search, answer, policy, image, tool, guard_out).
  - `src/knowledge/{qdrant,ingest,search,image-search,catalogue-client,identifiers}.ts`.
  - `src/redis/*` (checkpointer, session, rate, spend, ingest lease).
  - `src/tracing/{langsmith,langfuse,redact}.ts`.
  - `src/tools/*`.
- **Purpose:** Shopping assistant for envision-connect.com (B2B, Envision Connect BV). It runs hybrid dense+BM25 product search, policy Q&A with quote verification, image search, and quote/cart UI actions.
- **Identifier:**
  - Qdrant point key is `product:${WooCommerce product_id}` (`ingest.ts:92-93`).
  - Payload `metadata.gtin14` has a keyword index (`qdrant.ts:51,74`), with `searchByGtin` at `qdrant.ts:300`.
  - `CatalogueProduct` carries `product_id`, `sku`, `mpn`, `gtin14` and `global_unique_id` (`catalogue-client.ts:32-52`).
  - `identifiers.ts:11` ports Amazon-B2B `idstamp_gtin14()`.
- **Stores:**
  - Qdrant collections `envision_products`, `envision_policies`, `envision_product_images`. Tenant is `ENVISION_TENANT_ID` (default `envision-connect`).
  - Redis 8+ (RedisJSON/RediSearch).
  - Catalogue source is WordPress `t2x-catalogue/v1/{search,export,live}`, HMAC-signed (`T2X_CATALOGUE_URL`, `T2X_CATALOGUE_SECRET`).
  - No Supabase: `src/shims/supabase.ts` binds only `ai_usage_log` and `ai_cost_thresholds` to a Redis store.
- **Runs:**
  - Railway project `envision-assistant`, EU (`railway.toml` D9 comment), with services `assistant` (port 8787, `/health`), `redis` and `qdrant`.
  - Ingest cron `railway.ingest.toml` at `30 2 * * *`. It calls the assistant's private `/internal/ingest`.
  - Deployment state is not recorded in the repo. INFERRED: provisioned or planned, unverified.
- **Switches:**
  - `ENVISION_DAILY_CEILING_USD` (19).
  - `ENVISION_TOOL_REVIEW_BY` (2027-05-14; afterwards only read tools pass).
  - `ENVISION_WEB_RESEARCH_SOURCES` (empty = disabled).
  - `ENVISION_ALLOW_DETERMINISTIC_EMBEDDER`, `ENVISION_GUARD_SCORER`, `ENVISION_MEDIA_ENABLED` (unmerged branch).
  - `EXSEL_ALLOW_PAID_PROPRIETARY_AI` forced OFF (Groq only).
- **Funnel/UPI:** neither.
- **Gap (largest single change in this packet):**
  1. Add `upi_product_key` to the WP `t2x-catalogue/export`, or resolve GTIN-14 to `product_key` at ingest through `identifier_registry` (the smaller change).
  2. Add `metadata.product_key` and `metadata.funnel_tier` (per market UK), with payload indexes in `collectionSpecs()` (`qdrant.ts:44`).
  3. Re-key the point id to `product:${product_key}`.
  4. Add `searchByProductKey`.
  5. Pass `product_key` through the quote/cart UI-action payloads, which carry only the WP id and EAN today (`ui-actions.ts:86-93`).

### L. AI router and cost monitor
- **Code:** `src/lib/ai/multi-llm-router.ts` (`routeRequest` at 363), `src/lib/ai/routing/decide.ts`, `cost-monitor.ts`, `resilient-call.ts`, `src/lib/circuit-breaker.ts`.
- **Behaviour:** Keyed by task, not by product. It writes `ai_usage_log` and `ai_cost_thresholds` on `gqrwienipczrejscqdhk`.
- **Runs:** inside the Netlify app, the backend and the envision bundle.
- **Gates:** `EXSEL_ALLOW_PAID_PROPRIETARY_AI`, `EXSEL_ENABLE_PROPRIETARY_LLM_HEALTH`, and the G48 free-tier-first posture.
- **Gap:** Optional. Put `product_key` on `ai_usage_log` for per-product AI cost.

### M. Langfuse OTLP and LangSmith
- **Langfuse:**
  - Exporter `src/lib/telemetry/langfuse-otlp.ts` (OTLP `/api/public/otel/v1/traces`; legacy ingestion shut down 2026-11-16). Callers: `agent-telemetry.ts`, `core/a2a/learning-trace-reporter.ts`, envision `tracing/langfuse.ts`.
  - `src/lib/langfuse-client.ts` handles scores only.
  - Target is Langfuse Cloud (`LANGFUSE_HOST` / `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`). A self-hosted option exists as Railway project `exsel-langfuse` (deferred and empty per `docs/BACKUP_STRATEGY.md:97`).
  - No Langfuse project name is documented.
  - `predictive_forecast_runs.langfuse_trace_id` links traces to forecasts.
- **LangSmith:**
  - Project `exsel-stateful-commerce-workflow-os` (`LANGSMITH_PROJECT` default in envision `config.ts`; also `orchestration/brain/squad.graph.py:8-16` via `LANGCHAIN_PROJECT`).
  - Writer `services/envision-assistant/src/tracing/langsmith.ts`: one root run per turn, `POST /runs/batch`, erasure by trace id.
  - A 2026-05 403 was fixed by the `X-Tenant-Id` workspace header.
  - Env names: `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT`, `LANGSMITH_WORKSPACE_ID`, `LANGSMITH_TRACING`.
- **Gap (both):** Add `exsel.product_key`, `exsel.market` and `exsel.funnel_tier` as span metadata or tags. This is additive.

### N. Forecasting service
- **Code:**
  - Modal app `exsel-chronos2-forecasting` (`services/modal-stubs/forecasting/chronos2_app.py:25`): crons `0 3 * * *` (`fit_lora_nightly`) and `30 3 * * *` (`precompute_tenant_forecasts`).
  - `forecast_precompute.py` upsert at `:338`.
  - WI33 `services/modal-chronos2/{app,service_core}.py`: `/chronos2/predict`, `/cold_start`, `/autogluon/*` (DRY_RUN), `/cold-eval/run`.
  - TS: `src/lib/engines/product-demand-chronos2.ts`, `forecast-precompute-read.ts`, `src/lib/predictive/forecast-canonical-adapter.ts`.
- **Identifier:**
  - Series `item_id = str(product_id)` (`service_core.py:331-370,658`).
  - Precompute PK is `(client_id, product_id uuid, forecast_date, horizon_days)`.
  - Overlay is keyed by `canonical_product_id`, with fallback `{asin: productId}` (`product-demand-chronos2.ts:292,354`). An ASIN without market is ambiguous.
- **Tables (gqrw...):**
  - Reads `products`, `clients`, `predictive_ts_observations`, `product_time_series_snapshots`.
  - Writes `forecast_precompute`, `prescription_overlay`, `predictive_forecast_runs`, `predictive_passport_outputs`, `product_passports`.
- **Gates:**
  - The HF checkpoint is pinned to `amazon/chronos-2`; `chronos-bolt` is rejected; no A100.
  - The precompute migration is live (`scripts/oneshot/apply_forecast_precompute_live.py`). Whether the Modal job is deployed is undocumented.
  - The 5,300-ASIN sealed capture pump (`/pump-data`) is not in this repo.
- **Gap:**
  1. Key the series and precompute on `product_key` + market.
  2. Replace the ASIN fallback with `resolveByProductKey`.
  3. Let `funnel_tier` choose which products get precomputed and at what cadence. It currently selects by `view_frequency` (`forecast_precompute.py:156-165`).

### O. Product and catalogue models (`gqrwienipczrejscqdhk` public; 155 SQL migrations; no Prisma or Drizzle)
- **Key tables:**

  | Table | Key | Migration |
  |---|---|---|
  | `products` | `id uuid`, `external_id`, `platform`, `client_id` | `003_products.sql:27` |
  | `product_identifiers` | `(tenant, client, provider, identifier_kind, identifier_value)` unique; `product_id` is **text**; **no market column** | `110_...:26` |
  | `product_canonical_map` | PK `(client_id, product_id)`; `canonical_product_id`; `id_basis` gtin/upc/ean/asin/brand_title_hash | `20260616000200` |
  | `product_passports`, `product_time_series_snapshots` | `product_id` text | — |
  | `rfm_raw_snapshots`, `rfm_signals` | `product_id` uuid; `external_id` = ASIN | — |
  | `forecast_precompute`, `predictive_forecast_runs` | `product_id` uuid | — |

  Others include `shop_products`, `product_suppliers`, `product_supplier_map`, `product_embeddings` and more.
- **Hazards:**
  - `product_id` is uuid in some tables and text in others.
  - Five tables referenced in code are absent live.
  - 29 tables have RLS enabled with no policies (handover 2026-08-11 section 3).
- **Gap:**
  1. Add a nullable `product_key` to `products` and `product_canonical_map`, or migrate `canonical_product_id` into it.
  2. Turn `product_identifiers` into a view or write-through over `identifier_registry`, adding a market column.
  3. Unify the uuid and text `product_id` types.

### P. Backend (Express/BullMQ)
- **Code:** `backend/src/index.ts` (`/health` at 462; `/api/scan`, `/api/trends`, `/api/tiktok/*`, `/p2p-passports/runs`), `backend/src/worker.ts`, and 32 jobs in `backend/src/jobs/` (product-scan, enrich-product, product-clustering, tiktok-daemon, push-to-{amazon,shopify,tiktok}, shop-sync, ...).
- **Identifier:** `products.id`, `external_id`; `product_id` text in `tiktok-daemon.ts:153-225`.
- **Tables:** `products`, `product_clusters`, `product_scores`, `creator_product_matches`, `scan_history`, `tiktok_*` and others on gqrw... (service role).
- **Runs:**
  - Railway project `chic-dream` (`f72d79ed-b3ff-4149-b3e8-bd9da890843e`), service `exsel-backend` (`574f8c29-2762-4282-b2e8-431f46e7fb30`), env production.
  - Domains: `api.exsel.ai` (CNAME to `nrxhb2r1.up.railway.app`, cert valid 2026-08-08, roadmap `docs/ops/domain-cutover-2026-08-08.md`) and `yousell-backend-production.up.railway.app`.
  - `backend/railway.toml` has `sleepApplication=false`.
- **Gates:** write-guard tests. The launch is one-way and read-only (One-Way Device Doctrine, 2026-07-07).
- **Gap:** Product-creating and enrichment jobs should upsert identifiers into the registry and key scores and clusters on `product_key`. The funnel could gate which products enrichment runs on.

### Q. Next.js admin and client app
- **Site:** Netlify `exsel-admin` (`d1505b17-f8d7-4727-a547-ba828ed8cd72`), domains exsel.ai and admin.exsel.ai. `netlify.toml` builds `.next` with `@netlify/plugin-nextjs` on Node 22.13.1.
- **Functions:** No `netlify/functions` directory. Cron routes are protected by `CRON_SECRET`; INFERRED external triggers.
- **Gap:** The `/admin/funnel` and `/dashboard/funnel` pages should read `funnel_tier` (by `product_key`) instead of ad-hoc counts.

### R. Agent graphs
- `orchestration/brain/squad.graph.py`: Python LangGraph supervisor; the StateGraph build is stubbed at 161-169. It reads `squad_agents`.
- `services/yousell-composite`: FastAPI sidecar with per-platform DAG yamls (e.g. `dags/woocommerce.yaml`). Railway project `exsel-composite`, service `yousell-composite`. The handover says its host returns 404, and the stack lock forbids deploying to it.
- `src/lib/engines/*-agent.ts` and `src/lib/core/a2a/*`: keyed by `products.id`.
- **Gap:** Accept `(product_key, market)` as the primary selector.

### S. Scraper platform (My Scraper)
- **Code:** `tools/scraper-engine/` (FastAPI + alembic), `services/Scraper-app/railway.toml`, `docs/SCRAPER_MIGRATION.md:47`.
- **Runs:** Railway project `exsel-scraper` (`c63725e4-4da6-4bf2-9fc4-068578a9bde6`), with services `scraper-platform` and `redis` plus the worker_* services. Domains `scraper.exsel.ai` and `scraper-platform-production-86df.up.railway.app`.
- **Store:** DB `pspnuohejsbcavdtardv`; it was SQLite at migration time.
- **Gap:** Write outputs with ASIN plus market (or GTIN-14) so they resolve via the registry.

### T. WooCommerce / WordPress
- **In repo:**
  - Envision catalogue client (signed WP REST, `X-T2X-Signature`).
  - `src/app/api/auth/oauth/woocommerce/route.ts`.
  - Composite `dags/woocommerce.yaml`.
  - Modal `exsel_hot_data_gateway.py` and `exsel_ingestion_gateway.py`.
- **WP code:** the theme2exsel theme lives outside this repo (Amazon-B2B `scripts/t2x_envision/identity_stamp/match.py`; `policy-intents.ts:6` cites `hostinger_envision/wp-content/themes/theme2exsel/inc/assistant.php`).
- **Keys:** WP product id, `_global_unique_id`, `envision_gtin14`, SKU, MPN.
- **Gap:** Stamp `upi_product_key` as WP product meta next to `envision_gtin14`, from the identity-stamp matcher.

### U. Resend email
- **Code:** `src/lib/email.ts` (`RESEND_API_KEY`, `FROM_EMAIL` default `noreply@exsel.ai`, `PASSWORD_RESET_FROM_EMAIL`, `ADMIN_EMAIL`), `backend/src/lib/email.ts`, `backend/src/jobs/notification.ts`, and webhook `src/app/api/webhooks/resend/route.ts`.
- **State:** The exsel.ai domain was verified in Resend (us-east-1) per the 2026-05-26 audit (`data/system-audit-2026-05-26/phase17_railway_resend.json`). Sends are guarded by `*.write-guard.test.ts`.
- **Gap:** None required. Optionally add funnel-tier-change alerts keyed by `product_key`.

### Scheduled GitHub Actions (yousell-admin)
| Workflow | Cron | Notes |
|---|---|---|
| `ai-qa-pipeline.yml` | hourly | Composite and Predictive AI QA |
| `backup.yml` | `0 6 * * *` | Supabase backup; defaults to `gqrwienipczrejscqdhk`, bucket `exsel-backups` |
| `competitor-pricing-weekly.yml` | `0 13 * * 1` | Weekly competitor pricing verifier |
| `monthly-cost-audit.yml` | `0 8 1 * *` | Free-tier exhaustion audit |

None of them touches products or the funnel. `backup.yml` scopes `public`, `olist` and `causal`. INFERRED: it does not back up DM CRM `upi` or `app`.

## 6. Component blocks: roadmap platform, Yousell.Online, FMS folder

### V. P2P passport and spine register (unified-agentic-ai-platform-roadmap)
- **Code:**
  - `packages/p2p_passport/*`: `identity.py`, `spine_evidence.py`, `pipeline.py`, `crm_source_rows.py`, `crm_preflight.py`, `keepa_adapter.py`, `pg_command_store.py`, `register_http.py`.
  - `packages/api_runtime`; `scripts/runtime/serve_platform_api.py`.
- **Purpose:** Admits vetted Amazon-B2B products into the Exsel Product-to-Profit Passport with receipts. Runs the spine command register for provider calls (Keepa, DataForSEO, TikHub).
- **Identifier:** `canonical_product_id` (UUIDv5, fixed namespace): GTIN-14 with mod-10 first, then ASIN+marketplace, then brand_title_hash. Conflicts are HALTED. `candidate_id` is the per-intake key.
- **Funnel:**
  - Admission requires an input receipt with authority `app.ranked_product` and a tier receipt with authority `app.product_funnel`, tier in T0 to T4 (`spine_evidence.py:48-53`).
  - Production currently refuses with `authoritative_receipt_fields_unavailable`, because the proxy read routes return no authoritative receipts (`docs/spine/S3-RT-HANDOFF.md`).
- **Tables:**
  - `migrations/20260815000100_p2p_bridge_tables.sql` is NOT APPLIED. Its tables are `p2p_candidate_intake`, `p2p_source_snapshot`, `p2p_product_canonical_map`, `p2p_field_resolution`, `p2p_rfm_snapshot`, `p2p_passport_snapshot`, the queue tables and others.
  - `migrations/proposed/20261019000100_spine_s2_register.sql` is PROPOSED: `spine_command`, `spine_attempt`, `spine_operation` and others.
  - The executable store is SQLite on a Railway volume (`railway.toml`: single replica until the PG adapter lands).
  - It refers to `gqrwienipczrejscqdhk` (424 mentions) as the donor Exsel DB.
- **Runs:** Railway project `exsel-unified-platform` (`4b6a5944-7667-41af-99ea-2b2b4278c6e2`), service `unified-api` (`27084048-...`), `unified-api-production-e1eb.up.railway.app`. `/health` passed at the 2026-08-16 checkpoint (65 workflows). Linked to `main`.
- **Switches (names):** `SPINE_PROXY_BASE_URL`, `PROXY_TOKEN`, `SPINE_REGISTER_SERVICE_TOKEN`, `UNIFIED_PLATFORM_BEARER_TOKEN_SHA256_ALLOWLIST`, `SPINE_TENANT_BINDINGS`, `UNIFIED_PLATFORM_P2P_STORE`, `UNIFIED_PLATFORM_P2P_ARTIFACT_DIR`, `EXSEL_DATA_MATRIX_PATH`, `P2P_DONOR_REPO_PATH`.
- **Gap:**
  1. Replace `canonical_product_id` with `upi.product_key`, or record the mapping in `identifier_registry`. Its precedence rule already matches UPI.
  2. Make the proxy READ routes return `product_key` plus authoritative funnel receipts (`receipt_id`, `source_sha256`, `captured_ms`, `valid_until_ms`). That would unblock production admission.

### W. Yousell.Online workspace
- **Contents:** research and strategy docs (`STRATEGY-ROADMAP*.html`, `research/`), funnel delivery status (`funnel-delivery-roadmap/`), and the ladder QA monitor (`ladder/`: `gate.py`, `collect_status.py`, `ladder.json`, `status.json`).
- **Funnel facts it records:**
  - Tier-aware Keepa refresh with `funnel_refresh_enabled=false` (`DELIVERY-STATUS-2026-10-12.md:13`).
  - Founder directive: T0 to T2 require live `net_gain > 0` and `net_gain / buy_box >= min_margin`.
  - Per-market T0/T1 counts, e.g. "DE 9/0, ES 10/8, FR 0/0, IT 10/18, UK 10/21, US 0/0" (`:200`).
  - `FUNNEL-TIERS-IMPLEMENTED-2026-10-21*.xlsx`.
- **Gap:** None (no runtime). The ladder's rung evidence could cite `product_key` counts.

### FMS folder (`C:/Users/PC/FMS`)
- Covered under H and I: legacy code, the MySQL dump, and the 13-source snapshot. It also holds `qogita_row_before_20260809T115307.json` (a pre-edit row backup) and restricted credential files (see section 1).

## 7. Infrastructure inventory

### Supabase projects (refs only)
| Ref | Name | Where referenced | Used by |
|---|---|---|---|
| `xatuihgeerszhybqlzyn` | DM CRM (pooler region ap-northeast-1) | roadmap gitignored `.runtime-env-sources` (Amazon-B2B env copies, `apps/crm_web/netlify.toml` proxy to `/functions/v1/crm-api`). Not in Scraper-app or yousell-admin tracked files. | `app.product_funnel`, `app.ranked_product`, `app.envision_*`; the UPI home. Read by E, G, V. |
| `pspnuohejsbcavdtardv` | My Scraper (FMS; pooler us-east-1 per example env) | Scraper-app `DEPLOY.md:20,33`, `README-FMS-INGEST.md:17`; yousell `docs/SCRAPER_MIGRATION.md:47`, `tools/scraper-engine/.env.production.example`; Amazon-B2B env (`SUPABASE_QOGITA_*`, edge function `qogita-webhook`) | `fms_*`, `v_fms_sellable_offers`, `fms_daily_products`, `qogita_catalog_events`, `itscope_*`; scraper platform |
| `gqrwienipczrejscqdhk` | exsel-dashboard / yousell-dashboard (us-west-2, PG17; 203 public tables at 2026-08-11) | yousell `.github/workflows/backup.yml:10`, `docs/BACKUP_RECOVERY.md:114`, `docs/CLAUDE_REFERENCE.md:150`; roadmap (424 mentions) | exsel.ai app, backend, forecasting, AI router |

### Netlify sites
| Site | ID / config | Serves | State |
|---|---|---|---|
| `exsel-admin` | `d1505b17-f8d7-4727-a547-ba828ed8cd72` | exsel.ai (primary), admin.exsel.ai | live; `NEXT_PUBLIC_BACKEND_URL` set to `https://api.exsel.ai` on 2026-08-08 |
| `exsel-frontend` | handover doc | — | stale (March 2026 build) |
| `myscraper` | Scraper-app `netlify.toml` (`apps/web`) | scraper UI; `/api/*` proxied to scraper.exsel.ai | INFERRED live |
| `it-sales-crm-control-room` | handover doc | separate CRM app | INFERRED; relation to Amazon-B2B `apps/crm_web` unconfirmed |
| `superdrugs-dashboard` | handover | — | unpublished |
| `scintillating-strudel-3503de` | handover | — | empty |
| `yousell-admin.netlify.app` | — | — | retired (404) |

### Railway
| Project | Services | Source | Notes |
|---|---|---|---|
| `chic-dream` (`f72d79ed-...`) | `exsel-backend` | yousell `backend/railway.toml` | `api.exsel.ai` |
| `exsel-scraper` (`c63725e4-...`) | `scraper-platform`, `redis`, `worker_http`, `worker_browser`, `worker_ai`, `worker_hard_target` | yousell docs | `scraper.exsel.ai` |
| FMS services (project not named in repo) | `control-plane`, `fms-ingest`, `qogita-fms`, `itscope-fms`, `qogita-fms-hot` | Scraper-app `railway.toml`, `infrastructure/railway/*.toml` | names INFERRED from toml file names and headers; `qogita-fms-hot` not yet created; `itscope-fms` gated by `ITSCOPE_LIVE`. The brief's "itscope-fms-sync" corresponds to service `itscope-fms` running `itscope_fms_sync.py`. |
| `exsel-unified-platform` (`4b6a5944-...`) | `unified-api` | roadmap `railway.toml`, ops doc | blue-green; SQLite volume |
| `envision-assistant` (EU) | `assistant`, `redis`, `qdrant`, ingest cron | yousell origin/main `services/envision-assistant/railway*.toml` | not in the 2026-08 project list; INFERRED new or planned |
| `exsel-composite` | `yousell-composite` | CLAUDE.md G53 | host 404; deploy forbidden |
| `exsel-langfuse` | `langfuse` | CLAUDE.md, BACKUP_STRATEGY | deferred and empty |
| others (handover list) | `exsel-agents`, `Content-factory`, `Roshni-pins`, `authentic-blessing`, `extraordinary-youthfulness`, `exsel-skills` | handover 2026-08-11 | not product-related |

### Other runtimes
- **Modal:** `exsel-chronos2-forecasting` (crons 03:00 and 03:30 UTC), the WI33 `modal-chronos2` service, and `exsel_hot_data_gateway`, `exsel_ingestion_gateway`, `exsel_chronos_broker`, `exsel_admin_meta_plane`.
- **Render:** `render.yaml` "scraper-platform" (free; INFERRED unused).
- **Local:** Yousell.Online ladder monitor on `127.0.0.1:8765`.

### Observability, cache, vector
- **LangSmith:** project `exsel-stateful-commerce-workflow-os` (envision-assistant and the squad graph).
- **Langfuse:** Cloud via the OTLP exporter (yousell app, backend, envision). Self-hosted `exsel-langfuse` is unused. No project name is in the repo.
- **Redis:**
  - Railway `redis` in `exsel-scraper` and in `envision-assistant` (Redis 8+ with RedisJSON/RediSearch).
  - The backend uses BullMQ through `REDIS_URL`.
  - Upstash free tier is named in yousell `.env.example:199` and CLAUDE.md G48.
- **Qdrant:**
  - Railway `qdrant` in `envision-assistant` (3 collections).
  - The main app's `QDRANT_URL` defaults to localhost; Qdrant Cloud free is named in G48. INFERRED: not wired for the main app.

### Email, DNS, hosting
- **Resend:** the exsel.ai domain is verified (us-east-1, 2026-05-26 audit). Sender is `noreply@exsel.ai`. Used by the yousell app and backend.
- **DNS:**
  - exsel.ai DNS is at Spaceship, not Cloudflare (roadmap `docs/ops/domain-cutover-2026-08-08.md`).
  - yousell.online DNS is Hostinger (`dns-parking.com`), while its mail MX is GoDaddy (`Yousell.Online/research/v2/11-map-platform-delivery.md:17`).
- **Hostinger** (`Yousell.Online/research/06-hostinger-sites.md`, read-only audit 2026-10-10):
  - Cloud Enterprise plan, expiring 2026-11-14: digital-mindset.co and the fairfieldsdistribution temp domain.
  - Cloud Professional plan, expiring 2026-10-30 with a "websites will go offline" banner: dev.fairfields.shop, envisionconnect.shop, sellonamazon.uk, sellontiktok.co.uk, itsprime.net, yousell.online, portal-itsprime.net, itsprime.co.uk, xtreme-sols.com and shop.exsel.ai.
  - Renewal status after those dates is not recorded. Both expiry dates are before today (2026-11-25), so the current state is UNKNOWN and needs a live check.
  - The legacy FMS MySQL also ran on Hostinger (`u859896545_fms`). It was migrated to Supabase (Scraper-app `system/development_log.md:2279`).
- **WordPress/WooCommerce:**
  - yousell.online, exsel.shop (via shop.exsel.ai), envisionconnect.shop, dev.fairfields.shop and the fairfields temp domain all run Elementor + WooCommerce on Hostinger.
  - envision-connect.com runs the theme2exsel theme with the `t2x-catalogue` REST API. Its hosting is INFERRED Hostinger from the `hostinger_envision` source-path name.

## 8. Domain mentions

| Domain | Where | What it says |
|---|---|---|
| exsel.ai | yousell-admin (about 4,000 hits), roadmap (about 2,200), Scraper-app (88), Yousell.Online (183) | Brand and main app on Netlify `exsel-admin`. Subdomains: `admin.exsel.ai` (Netlify alias), `api.exsel.ai` (Railway `exsel-backend`, cert valid 2026-08-08), `scraper.exsel.ai` (Railway scraper-platform; the Scraper-app Netlify proxy target), `noreply@exsel.ai` (Resend). Rebranded from YouSell.Online on 2026-04-14 (commit `8ec2acdb8` "full codebase yousell.online -> exsel.ai sweep"). Public site: a products marketplace plus the Product-to-Profit Passport (`research/05-internal-asset-inventory.md:12-14`). |
| shop.exsel.ai | yousell `src/lib/auth/account-entitlements.ts:2` (`EXSEL_SHOP_ACCOUNT_URL = https://shop.exsel.ai/my-account/`), `.env.example:26` trusted origins, handover `05_history_governance.md:270` ("Store moved to shop.exsel.ai"); Scraper-app `us_routes.py:77` own-store host; roadmap `.tmp_panel/*.json` (product-shell name) | WooCommerce B2B storefront on Hostinger (Cloud Professional plan). It redirects (200) to exsel.shop per the Hostinger audit. Product shell for Amazon-B2B; payments code lives in Amazon-B2B. |
| exsel.shop | Scraper-app `us_routes.py:77`, fixture `registry_0b6dbd71880db9ad.json:133`; Yousell.Online `06-hostinger-sites.md:22`, `STRATEGY-ROADMAP.html:194` | Elementor + WooCommerce UK trade catalogue (IT, office, beauty, health; quote list, trade account), with an "answers come from published terms" help block. The strategy says to keep it on a separate domain, ideally a separate company from the US funnel. |
| exsel.io | Yousell.Online only (`.playwright-mcp/page-2026-10-13...yml:29`, a scraped page) | Listed as one of the "seven-platform ecosystem" names. No hosting or config evidence in any repo. |
| exsel.trade | Yousell.Online only (same scraped page) | As exsel.io: named in the ecosystem only. |
| yousell.online | yousell `backend/.env.example:7` (CORS `admin.yousell.online`, `yousell.online`), legacy UI tests and docs; Scraper-app `us_routes.py:77`, scrape-test default URL; Yousell.Online research | Legacy brand (pre-2026-04-14). Today a UK WordPress + WooCommerce + Elementor site, "We set up, stock and manage your TikTok Shop UK business", on the Hostinger Cloud Professional plan (expiry 2026-10-30). DNS is Hostinger, mail is GoDaddy. It is the subject of the Yousell.Online funnel-strategy work. |
| sellontiktok.co.uk | Yousell.Online `06-hostinger-sites.md:11,15`, `STRATEGY-ROADMAP.html:208` | On the Hostinger Cloud Professional plan. DNS does not resolve ("Domain isn't connected"). WP 6.8.10 with 33 vulnerabilities detected. The strategy says to retire it (no platform names in domains). |
| viralbargains.co.uk | none | **Zero mentions** in all five locations (tracked files and on-disk docs). |
| envision-connect.com | yousell origin/main `services/envision-assistant` (59 hits: `config.ts:250` `T2X_CATALOGUE_URL` store origin, policy fixtures, image URLs `wp-content/uploads/2026/06/...`) | Envision Connect BV B2B WooCommerce store (theme2exsel). The catalogue and policy source for the envision assistant. Hosting INFERRED Hostinger (`hostinger_envision` path in `policy-intents.ts:6`). |
| envisionconnect.shop | Yousell.Online `06-hostinger-sites.md:11,23` | Hostinger Cloud Professional plan. Responds 200. Fairfields Wholesale Elementor/WooCommerce B2B template, with Meta Pixel present. |

## 9. Prioritised gaps to make `upi.product_key` the key

1. **Access path.** Give My Scraper consumers (E, G, A, C) and Exsel consumers (K, N, O, V) a read-only way to UPI on DM CRM. Extend the existing read-only funnel login, or add a proxy READ route returning `product_key`, `market`, `funnel_tier` and receipts. This also unblocks V.
2. **One GTIN function.** Adopt the `idstamp_gtin14` rule (GS1 check digit, pad to 14). Replace `normalise_ean` (8/13 only, which drops case-pack GTIN-14), `norm_gtin` (`zfill(13)`) and the matcher's ".0 strip".
3. **FMS mapping table.** Add `fms_product_upi(fms_product_id, product_key)` on My Scraper, backfilled by GTIN-14, then MPN, then `(mpn, brand)`. Carry `product_key` into `fms_daily_products`. Everything downstream already joins on `fms_products.id`, so nothing else breaks. This is a founder-gated schema change.
4. **Funnel readers.** Change `FUNNEL_SQL` in `itscope_token_plan.py:41` and `qogita_tier_plan.py` to `product_key` + market + tier. Widen `itscope_identity.ean varchar(13)` and its CHECK constraint. Add `source_group` to `fms_supplier_feed_sources`.
5. **Spine overlap.** Choose between the FMS spine (`fms_spine_aliases`) and the P2P `p2p_product_canonical_map` versus `identifier_registry`. Make one the writer into UPI and retire the others before any of them is applied (both migrations are unapplied today).
6. **Exsel side.** Add `product_key` to `products`, `product_canonical_map` and `product_identifiers` (plus a market column). Unify the uuid and text `product_id`. Name the funnel column `funnel_tier` to avoid the TTL T0 to T6 clash.
7. **Envision.** Stamp `upi_product_key` in WP, or resolve at ingest. Re-key Qdrant points and the payload. Pass `product_key` through the quote and cart actions.
8. **Forecasting.** Key series on `(product_key, market)`. Let `funnel_tier` drive the precompute selection and cadence.
9. **Observability.** Add `product_key`, `market` and `funnel_tier` attributes to Langfuse OTLP spans and LangSmith runs.
10. **Ops.** Extend backups to DM CRM `upi` and `app`. INFERRED: no repo here backs them up.
