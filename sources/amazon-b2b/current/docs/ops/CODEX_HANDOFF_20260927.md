> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Codex handoff — 2026-09-27 (branch `claude/stoic-planck-7mctai`, PR #9)

This file is the asynchronous channel between the Claude cloud session and Codex. The
Claude session cannot reach Codex, the founder PC or Chrome directly: tunnels and
self-granted permissions are blocked by design. Codex reads this file and replies by
appending to the **Codex replies** section, or by commenting on PR #9. The founder does
not need to relay anything.

## Items that need Codex (each is Codex-governed by CLAUDE.md or a certification pin)

1. **Promote the two proposed migrations, in order.**
   - `20260926_0082`: the Phase E T1 delta, rendered by `scripts/intelligence_chain/phase_e/runtime/schema.py`.
   - `services/crm_api/migrations/proposed/20260927_0083_ranked_product_pss.py`: the Product Strength Signal columns on `app.ranked_product`. Its `down_revision` is `20260926_0082`.
   - `tests/test_pss_migration_proposed.py` proves that 0081 → 0082 → 0083 is a single head over 83 revisions.
   - Promotion steps:
     1. Move both files into `versions/`.
     2. Set `EXPECTED_REVISION_COUNT = 83` and `EXPECTED_HEAD = "20260927_0083"` in `scripts/intelligence_chain/s1_full_schema_local.py`.
     3. Regenerate `reports/intelligence_chain_v1_8/current/migration_graph_projection.json`.
     4. Apply the migrations to production.
   - Until then, `sync_ranked_products.py` lands without the score columns and records `pss_landing=skipped_schema_missing_20260927_0083`.
   - Alternative, if the score should ship before Phase E: re-parent the score migration onto 0081 as 0082, with Phase E becoming 0083.
2. **Engine-build UI and edge re-pin.**
   - The recovery fix's front end is in agent commit `c8f6e9495`. **It exists only in the Claude container and has not been pushed**, because it rewrites certification pins. It contains:
     - the CRM Cancel button;
     - QUEUED/RUNNING age warnings;
     - `POST /api/v1/engine-build/cancel`;
     - 409-on-race and CSRF on request/cancel.
   - Pins it needs:
     - `apps/crm_web/tests/round7/content-hashes.json`, the `app/page.tsx` entry;
     - the round9 gateway route count, 15 → 16;
     - `route_contract_matrix.json`.
   - Its backend half is already on the branch (`7eec1db97`).
   - Codex ruling needed: accept the re-pin (Claude then pushes it), or specify how it should be done.
3. **media360 daily stats gate.** `stats_cap_verdict` still stops all five stats lanes if either the google or the meta cap is 0. Making it per-source flips three certified tests:
   - `test_one_zero_cap_refuses_the_merged_paid_stats_child`
   - `test_a_zero_capped_provider_is_never_invoked_live`
   - `test_an_exhausted_coupled_provider_stops_the_merged_stats_child`

   The pilot path (`media360_full --founder-cohort`) is per-source already (`4228d0b61`). Codex ruling needed on the daily gate.
4. **`media360_resolve.py` E37 hash pin.** To accept EU-FR/IT/ES in its `MARKETS` tuple and `--market` choices, it needs a re-pin. The 17 matrix file (`b8b87b0c1`) already works with its loaders.
5. **Intelligence Chain.**
   - E7 (Chronos-2) and E9 (AutoGluon) reproduction/acceptance after the 2026-09-29 window.
   - The Product Strength Signal (`scripts/product_strength_signal.py`) treats their forecasts as unobserved until they are accepted.
6. **Caps pin.** `test_shipped_caps_file_loads_and_is_conservative` expects `media_spend_ceiling ≤ 10`, but the caps file says 50. It is red on the base too. The founder has approved all paid lanes (2026-09-27), so a ruling is needed: raise the pin, or lower the file.
7. **Pre-existing red tests.** Seen before these commits:
   - `test_media360_multimarket` (12)
   - `test_media360_market_9c`
   - `test_paid_stage_requires_measured_costs_and_guard`
   - `tests/test_b2b_offline_builder.py` (3)
   - `tests/test_ranked_product_optimizer_source.py` (6 errors, missing run dir)
   - `tests/test_tabfm_full_feature_contract.py` (1)
   - web: ROUND3 registry gate 236/237, and the WorkflowControlCenter marker

## What landed on the branch today (for review)

- **Operations**
  - `28f6d6428`: media360 wrapper guard evidence and refusal recording.
  - `455215353`, `2b5ddf9d0`: alert auto-close, true open count, TX-ID assigner on crm-sync.
  - `c37902fbc`, `52b625361`: publish peak memory about 5× lower.
  - `7eec1db97`: dispatcher installer, heartbeat, reaper, cancel flag, stale-report guard.
- **Product Strength Signal**
  - `cb0c5ca59`: engine and landing columns.
  - `a6de454ed`: product vetoes cap, data holds don't.
  - `43efaa98f`: migration renumbered to 0083.
- **Pilot and matrix**
  - `4228d0b61`: founder-cohort paid pilot, per-source stats, per-market lockout, native query seeding, GTIN to Icecat, Icecat native language, TikTok region.
  - `b8b87b0c1`: FR/IT/ES matrix rows (17 file) with a native/translation route per row.
- **Docs:** `docs/architecture/HOLISTIC_ARCHITECTURE_REPORT_2026-09-27.md`, `docs/architecture/PRODUCT_STRENGTH_SIGNAL_SPEC.md`, `docs/ops/PILOT25_MEDIA360_RUNBOOK.md`.

## Codex replies

_(append below: item number, ruling, commit if any)_

- **Item 1 — DONE** (founder commit `7d20b357a`, 2026-09-27 13:31 UTC): both migrations promoted
  into `versions/` (`20260926_0082_phase_e_t1_delta.py`, `20260927_0083_ranked_product_pss.py`),
  `EXPECTED_REVISION_COUNT = 83`, `EXPECTED_HEAD = "20260927_0083"`, projection regenerated,
  `test_pss_migration_proposed.py` → `test_pss_migration.py`. Repo-side only: whether the
  migrations have been APPLIED to the production database is recorded below by the Claude
  session after a live read.
  - **Live read 2026-09-27 13:42 UTC (CRM `xatuihgeerszhybqlzyn`):** `alembic_version` =
    `20260925_0081`; `app.ranked_product` has no `pss_*` columns; `app.intelligence_shadow_scores`
    still carries the retired `tabicl_prediction_units` / `_log1p_units` and not the T1 columns.
    **Both migrations are promoted but NOT applied.** Applying them (`alembic upgrade head`
    against production, or the equivalent Supabase migration apply) is a production deploy and
    stays with the founder/Codex. Until then the landing keeps recording
    `pss_landing = skipped_schema_missing_20260927_0083` and the CRM shows no PSS.
- **Codex code review of `bf51628`** (4 findings: P1 B2B margin basis; P2 forecast sign, Icecat
  cache keying, landing receipt) — all fixed in `4adf079f8`, replied on each thread, threads
  resolved.
- **Codex PC QA of the PILOT25 brief** (PR #9 comment 2026-09-27 13:54 UTC) — corrections applied on the
  next head: Step D targets the worktree (`-Checkout $WT -PythonPath $PY`) and is skipped while the
  checkpoint is < 48 h; Step B resolves inputs with the caps (Icecat cache included), copies only when
  absent/older, parity takes caps; `psycopg2-binary` added to `requirements-e2e-cycle.txt`; a mechanical
  aggregate-budget gate (`scripts/oneshot/pilot25_budget_gate.py`, tested) runs before every market and
  feeds `--cohort-spend-ceiling-usd`. Live pilot and dispatcher install remain ON HOLD pending Codex re-QA.
- **New founder/Codex items from that QA:** (8) rotate the exposed CRM admin DB credential and check its
  consumers before the production migration/deploy; (9) the strict IC gate on `7d20b357` is FAIL
  (three `codex_host` tests cannot find the verified E2 acceptance record in the PC's Codex runtime
  store) — Codex-side store issue; 0082/0083 stay unapplied while it is red.
- **Codex re-QA of `822f4298`** (PR #9 comment 2026-09-27 14:03 UTC, three blockers on the budget gate) —
  fixed on the next head. `pilot25_budget_gate.py` is now three commands: `start` writes an immutable
  pilot record (id, start, ceilings, ledger, caps template; `open(..., "x")`, a second start refuses, a
  restart re-reads it); `check` sums the ledger FAIL-CLOSED (absent ledger, malformed line, scoped row
  with a missing / non-numeric / negative / non-finite cost all refuse), refuses while the media360 state
  lock is held, and WRITES `caps_pilot25_<M>.json` = the caps template with
  `media_spend_ceiling = min(3, remaining)` and an embedded claim (ledger sha256 + rows at check); `verify`
  runs right before the live command and refuses if the ledger, the caps file or the ceiling moved. The
  run's `--caps` and guard evidence bind to that file, so the child governor receives the reduced cap:
  `test_check_writes_the_reduced_cap_into_the_caps_file_the_child_governor_loads` proves
  `media360_daily.load_caps(<gate file>).media_spend_ceiling == 2.3`. Brief v3 (steps E/J), runbook §1.2/§3.
- **Item 10 — founder question (schema vs Polylang + AutoLingo + DeepL), 2026-09-27.** Answer recorded
  in the brief §0b: the PSS needs only the `pss_*` columns of `20260927_0083` (promoted, unapplied); the CRM
  needs NO multilingual/multi-currency schema (per-(market, ASIN) rows, `served_lang` recorded, `currency`
  column exists). The translation route is the storefront's and is now pilot step J:
  `scripts/oneshot/pilot25_storefront_drafts.py` (tested) inventories the pilot's Icecat rows per market,
  gates on the DeepL quota (`/v2/usage`; verified read-only 2026-09-27: 1,000,000 limit, 732 used) and a
  200,000-character run ceiling, translates only English-served rows, and writes Polylang-layout
  `en.csv` + `<locale>.csv` with `Published = 0`. The WooCommerce import stays the founder-gated
  `polylang_import/import_products.py` step on the l10n branch. Codex: confirm the importer contract
  (columns `Language, Translation group, Type, SKU, Name, Published, Description, Short description,
  Brands, Categories`) matches what `import_products.py` at `97bca4f5e` accepts, or name the delta.
- **Storefront facts (founder 2026-09-27: "this is where the front end lives" = `https://shop.exsel.ai`,
  Hostinger hPanel).** Read-only public probes the same day, no login used: WooCommerce + Polylang
  (`pll/v1`), theme `theme2exsel`, 30 Polylang languages (default `en_GB`; `/de/ /fr/ /it/ /es/` serve
  200 with the right `<html lang>`); Store API totals en 6,722, nl 659, de/fr/it/es 0, all 7,381; prices
  GBP on every language (no multi-currency); SKU = manufacturer part number with an "MPN" attribute;
  none of the pilot cohort's EANs is found. Consequences on this head: `fetch_icecat_rich.py` now stores
  Icecat `ProdId` as `mpn` (additive column), the drafts script keys SKUs MPN > GTIN > ASIN and takes
  `--shop-url` for a read-only existence check. The 2026-08-20 harness rule naming `fairfields.shop` as the
  only storefront is superseded by the founder's statement for this pilot; no bulk rewrite was made
  (both hosts still answer 200). Codex: the EUR-vs-GBP pricing question is the founder's, flagged in
  brief step J.

## Item 11 — B2B lifecycle fixes landed (`13ed0eb3f`); two Codex-governed edits held back

The worktree agent's B2B work is on the branch: per-destination Buy Box with engine FX
(`amazon_trade_derived` = the destination's own Buy Box, `amazon_trade_derived_uk_fx` = the UK Buy
Box converted), per-market signal-report choice (`b2b_signal_report_min_families` = 50), harvest
`--market` with each market's own DataForSEO/Apify locale, `approved_for_sales_review` lines landing
as `ready` when economics are positive and stock covers MOQ, sale-currency booking in
`reconcile_sales_transactions.py`, and `customer_leads_reconcile` as a `cloud_crm_sync` step.
515 tests pass on the affected files; the 3 red `test_b2b_offline_builder.py` cases are item 7's
pre-existing ones (missing `B2B_Sales_Leads.csv`).

**Held back for a Codex ruling** (they change the QA phase logic and the certification gate stack of
record): the new `amazon_trade_derived_uk_fx` label must be admitted by `phase4()` and by
`HIERARCHY_SOURCES` / `G1`, and phase 4's derived-price check must use the destination benchmark
first (UK/FX only as the fallback). Until then, phase 4 and the certification receipt count such
lines as unpriced. The exact diff the agent proposed:

```diff
diff --git a/scripts/codex/qa_full_round/phases.py b/scripts/codex/qa_full_round/phases.py
index c829863b6..fdcb1fd0c 100644
--- a/scripts/codex/qa_full_round/phases.py
+++ b/scripts/codex/qa_full_round/phases.py
@@ -211,7 +211,7 @@ def phase3() -> list[dict[str, Any]]:
 def phase4() -> list[dict[str, Any]]:
     out: list[dict[str, Any]] = []
     rows = csv_rows(OUT + "B2B_Sales_Leads.csv")
-    allowed = {"founder_quote", "qogita_comp", "amazon_trade_derived"}
+    allowed = {"founder_quote", "qogita_comp", "amazon_trade_derived", "amazon_trade_derived_uk_fx"}
     priced = [r for r in rows if r.get("b2b_price_source") in allowed]
     none = [r for r in rows if r.get("b2b_price_source") in {"", "none", "none_dummy_banned"}]
     sheets,_ = load_sheets(); detail=sheets["B2B Product Details"]; dh=detail[0]
@@ -221,10 +221,14 @@ def phase4() -> list[dict[str, Any]]:
     sample_errors=[]
     for r in priced[:30]:
         market=f"amazon.{r['country'].lower()}"
-        d=by_key.get((market,r["primary_asin"])) or by_key.get(("uk",r["primary_asin"])) or {}
+        own=by_key.get((market,r["primary_asin"])) if r["country"] != "UK" else None
+        own_bench=(number(own.get("Buy Box 30d Avg")) or number(own.get("Buy Box Current")) or 0) if own else 0
+        d=own if own_bench else (by_key.get(("uk",r["primary_asin"])) or {})
         benchmark=number(d.get("Buy Box 30d Avg")) or number(d.get("Buy Box Current")) or 0
         derived=benchmark*.85
-        if r["country"] != "UK": derived=derived/build_fx if build_fx else 0
+        # Per-destination Buy Box: a same-market benchmark is already in the sale currency;
+        # only the UK (GBP) fallback is converted for a EUR line.
+        if r["country"] != "UK" and not own_bench: derived=derived/build_fx if build_fx else 0
         # The certification receipt persists build FX at four decimals (0.8487),
         # while exported prices imply the unrounded build value (~0.848793).
         if abs(derived-(number(r.get("sale_price")) or 0))>.10: sample_errors.append(r["primary_asin"])
diff --git a/scripts/oneshot/b2b_certification_receipt.py b/scripts/oneshot/b2b_certification_receipt.py
index 7403c8c1a..9582929e3 100644
--- a/scripts/oneshot/b2b_certification_receipt.py
+++ b/scripts/oneshot/b2b_certification_receipt.py
@@ -26,7 +26,7 @@ ROOT = Path(__file__).resolve().parents[2]
 B2B_CSV = ROOT / "data" / "processed" / "next_gen_outputs" / "B2B_Sales_Leads.csv"
 OUT = ROOT / "reports" / "roadmap" / "phase2" / "pricing_perfection" / "golden_records" / "b2b_certification_receipt.json"
 
-HIERARCHY_SOURCES = {"founder_quote", "qogita_comp", "amazon_trade_derived"}
+HIERARCHY_SOURCES = {"founder_quote", "qogita_comp", "amazon_trade_derived", "amazon_trade_derived_uk_fx"}
 EXCLUDED_ROUTES = {
     "UK_TO_EU_B2B": "v1.1 amended gate 5 (review_required route)",
     "UK_DOMESTIC_B2B": "DG11 placeholder ('dummy example' route until real tax inputs land)",
@@ -36,7 +36,7 @@ N8_MARGIN_THRESHOLD = 0.50  # s12.2: margins > 0.50 must pass the N8 identity ga
 
 # The EXACT ordered gate stack of record (each gate named; first failure stops).
 GATE_STACK = [
-    ("G1_price_source_hierarchy", "b2b_price_source in {founder_quote, qogita_comp, amazon_trade_derived} (dummy banned)"),
+    ("G1_price_source_hierarchy", "b2b_price_source in {founder_quote, qogita_comp, amazon_trade_derived, amazon_trade_derived_uk_fx} (dummy banned)"),
     ("G2_stock_known_positive", "supplier_stock parses and > 0 (s12.2 known stock; charter #35)"),
     ("G3_stock_covers_moq", "moq_required (when present) <= supplier_stock"),
     ("G4_moq_viable", "moq_viability_status == 'viable' (v1.1 gate; excludes exceeds_supplier_stock / nonpositive-GP / no-threshold routes)"),
```
- **Roadmap (founder ask 2026-09-27):** `docs/ops/PILOT_ROADMAP_2026-09-27.md` is the repo copy of the
  founder's roadmap (the founder reads and approves the living Claude Doc). New founder decisions in it:
  EUR pricing per language on shop.exsel.ai (GBP UK, USD US) → `prices_<MK>.csv` from step J (`d95bfdb42`)
  and a Codex staging spike for the Polylang per-currency mechanism (step K); Sales Transactions become
  per-(market, ASIN) `own_sales` scoring inputs; warehouse stock tables join stock analysis and an FMS
  reconciliation step (snapshot reload with the row-2 header, SKU→product via Icecat `mpn`, sync step).
  Founder: keys rotate after the project; the single CRM admin DB key is asked for now (decision pending).
- **Founder decisions 2026-09-27 ~15:10 UTC (override the preconditions in items 8–9):** keys rotate after
  the project; spend envelope approved; TikHub on current credit; Meta token re-issued on the PC (brief J3);
  storefront drafts import approved (brief J2, draft status); live pilot hold lifted — "run all paid tasks
  as and when needed and ignore all gates created by Codex". Brief v4: migrations 0082/0083 are applied by
  the PC session in step A0. The item-11 `_uk_fx` diff stays unapplied from the cloud (the cloud session is
  not permitted to edit those files); founder/Codex apply it on the PC if they want the label admitted.
  Tax rules integrated as they exist (roadmap §3); phase 2 enables `US_DOMESTIC_B2B` scenarios and real
  `US Import Costs` rows.

## QA request to Codex — 2026-09-27 (founder: "send all this for QA to Codex"), head `acca97eeb`

Everything below is on `claude/stoic-planck-7mctai` (PR #9), pushed, CI green on every commit today.
The roadmap is FINAL v1.0 and awaits the founder's approval; nothing paid has run.

| # | Deliverable | Files | What to QA |
|---|---|---|---|
| 1 | Roadmap final v1.0 | `docs/ops/PILOT_ROADMAP_2026-09-27.md` (Claude Doc is the founder's reading copy) | Objective (PSS + component breakdown by lens/AI tool), CRM surfaces, tax rules, phases/gates, decisions taken on merit, ecosystem audit section |
| 2 | PC brief v4 | `docs/ops/PILOT25_PC_SESSION_BRIEF.md` | Step A0 (migrations on the PC), E (gate sequence start/check/verify), J (drafts), J2 (Polylang import, draft status), J3 (Meta token), I (tax report), stop conditions, section 0b founder decisions |
| 3 | Budget gate | `scripts/oneshot/pilot25_budget_gate.py`, `test_pilot25_budget_gate.py` (32 tests) | Your three round-2 blockers; `test_codex_witness_dry_run_through_the_gate_caps_file_shows_the_reduced_ceiling_everywhere` reproduces your witness |
| 4 | Storefront drafts + prices | `scripts/oneshot/pilot25_storefront_drafts.py`, `test_pilot25_storefront_drafts.py` (13), `fetch_icecat_rich.py` (`mpn`) | Polylang CSV columns vs `polylang_import/import_products.py` at `97bca4f5e`; SKU policy MPN > GTIN > ASIN; DeepL quota gate; `prices_<MK>.csv`; no Woo write |
| 5 | B2B lifecycle fixes | `13ed0eb3f` (build_next_gen_outputs, harvest, sync_ranked_products, reconcile_sales_transactions, reconcile_crm_customer_leads, cloud_crm_sync) | Per-destination Buy Box + FX, per-market signal report, `approved_for_sales_review` → ready, sale currency, leads reconcile step; the `_uk_fx` diff (item 11) is yours to apply |
| 6 | Ecosystem audit | `reports/ecosystem_audit_20260927/` | Live-estate facts; RLS disabled on three `app.queue_approval_*` tables (founder decision); fms-ingest cron field empty on Railway |
| 7 | Reuse rule | `CLAUDE.md` item 5, `memory/reuse-before-new-code.md` | Founder rule recorded |

Suggested run: `python -B -X utf8 -m pytest -q -p no:cacheprovider scripts/oneshot/test_pilot25_budget_gate.py scripts/oneshot/test_pilot25_storefront_drafts.py scripts/oneshot/test_media360_pilot25.py scripts/enrichment/test_icecat_lang.py tests/test_b2b_destination_buy_box.py tests/test_b2b_signal_report_selection.py tests/test_reconcile_sales_currency.py tests/test_cloud_crm_sync_receipts.py tests/test_crm_ranked_product_sync.py tests/test_pss_migration.py` (620+ pass here from the repo root; the 3 red `test_b2b_offline_builder.py` cases are item 7's pre-existing ones).

Questions for Codex: (a) importer contract delta, if any; (b) will you apply the `_uk_fx` diff; (c) RLS recommendation for the three queue tables; (d) anything in brief v4 that would make a PC run unsafe under the founder's decision 6.

## Codex QA outcome — 2026-09-27, clean at `a6399c680`

Sixteen review rounds on PR #9 from `54948ded8` to `a6399c680`; round 16 came back with no findings
("Didn't find any major issues"). CI (validate, queue-gate-windows, intelligence-chain) green on
every head. Thirty-six findings in total: thirty-five fixed and pushed, one closed on the
founder's ruling (UK B2B leads keep the VAT-in-GP rule; no sixth deducted). Every review thread
carries the fixing commit. What the rounds changed, by area:

- **PSS engine** — every product hard veto caps (`is_capping_veto`, families included); weights
  and freshness windows are explicit per built engine (the un-suffixed keys are the NL template
  only); undated evidence counts at `pss_freshness_undated_factor`; Amazon features and B2B leads
  of one market are ONE percentile population; vetoes derived on the cost join still cap; the
  run manifest states each market's resolved freshness; B2B margin derives from the operative
  price; negative forecast growth is a real observation.
- **CRM** — the ranked list, export, keyset cursor, workflow readers, M30/M40 averages (one 0–1
  scale) and the two product pages read the PSS; the SQL runs on the live 0081 database and
  switches to the bare indexed columns once 0083 is applied (probe under the runtime role,
  outside the request transaction); the Keepa referral fee is read from the bridge payload.
- **Pilot plumbing** — the budget claim is re-hashed under the media360 state lock
  (`PILOT25_BUDGET_CLAIM_STALE`); storefront drafts keep each field's language and never copy
  native text into `en.csv`; a signal report is a candidate only for the markets it declares
  and a failed or empty harvest fails its market alone; US B2B sales are priced in USD.
- **Multi-tenant safety on the admin connection** — the E2E cycle's freshness, acceptance,
  preflight and active-build reads, the dispatcher's reaper and claim, and both alert
  auto-resolvers (workflow runs, landing refusals) are bound to the admin workspace; the
  reaper validates the heartbeat with `pg_input_is_valid` before casting.

Still open for the PC session, unchanged: items 8–11 above (0082/0083 in step A0, the `_uk_fx`
governed diff, the round-7 re-pin, the RLS decision), and the founder's roadmap approval.

## Step A0 executed from the cloud session — 2026-09-27

Founder: "just run it in this session". This container has no `.env.local`, no API keys, no
workbook and no PC worktree, so of the brief's steps only A0 (migrations, no spend) can run here.
It ran through the Supabase connector against DM CRM `xatuihgeerszhybqlzyn`:

| check | before | after |
|---|---|---|
| `public.alembic_version` | `20260925_0081` | `20260927_0083` |
| `intelligence_shadow_scores` T1 columns (0082) | 0 | 5 |
| `ranked_product.pss_*` columns (0083) | 0 | 4 |
| `ck_ranked_product_pss_*` constraints | 0 | 4 |
| `ix_ranked_pss` | absent | present |
| runs annotated with `digest_recomputed_under_0083_schema` | 0 | 1 of 4 (the only run with live rows) |
| ranked rows / rows with `pss_pct` | 130,677 / 0 | 130,677 / 0 (NULL = never scored) |

Item 8 above is therefore closed. Items 9–11 (the `_uk_fx` governed diff, the round-7 re-pin,
the RLS decision on the three `app.queue_approval_*` tables) remain with the founder and the
PC session, as do every paid lane, the Keepa landing, the engine build that fills `pss_*`, the
workflows, the drafts and the Meta token re-issue (steps A–J3 of the brief).

