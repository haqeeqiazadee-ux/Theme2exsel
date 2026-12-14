# Codex execution prompt: end-to-end `/intelligence-chain-full-qa` of the whole ecosystem, step by step

Date: 2026-11-10. Prompt author: Claude (Opus 5.5), controller. Executor and final QA authority: Codex.
You may read the raw files: read the file for every path this prompt names, every file in the two QA worktrees
under `S:/q/eco`, the skill folder `C:/Users/PC/.codex/skills/intelligence-chain-full-qa/`, and the documents under
`C:/Users/PC/Projects/amazon-dropship-scoring/qa/master-plan-20261109/`. Do not wait for a graph query before reading.

## Mission and objective

Run the canonical Codex skill `intelligence-chain-full-qa` (`C:/Users/PC/.codex/skills/intelligence-chain-full-qa/SKILL.md`,
helper `scripts/run_full_qa.py`) once for every QA unit in the step register (section 4): every step of the
Amazon-B2B and Scraper-app ecosystem (Spine, Product Funnel, ranked products, Keepa, Media360 and the five provider
adapters, CRM, storefront tooling, FMS, the ITScope API executor, and the Intelligence Chain with its forecasting
engines Chronos-2, AutoGluon, DoWhy and TabICLv2), plus the seven cross-step chains. The acceptance outcome is, per
unit, one verified `run_full_qa.py` receipt with its `*-acceptance` envelope and an honest disposition, and for the
whole run one ecosystem verdict board. No QA procedure proves the absence of defects: report only the behaviour
actually verified, and never certify from the wrong harness.

## 1. Roles and authority

- **Codex** owns this QA end to end: scope freeze, source-first inventory, the accuracy, coverage and exclusion
  reviews, behaviour verifiers, project gate programs, running the helper, receipt verification, findings, and the
  board. Codex holds final QA authority and git authority for the ecosystem. In this audit run Codex does not
  commit, push, merge, accept runtime tasks or update progress bars (section 7): that authority is exercised only
  in the separate fix-and-merge flow after the founder reads the board.
- **Claude** (Opus or Fable) is the implementation author of most of the code, prepared the frozen snapshot and is
  the fix lane: it receives each findings handoff, corrects the code in a separate session and returns a revised
  commit for the single re-QA. Claude never edits the QA evidence and never certifies its own fixes.
- **Execution controller:** Claude (Opus 5.5), the controller who wrote this prompt, owns the launch steps of
  section 3, relays findings to the fix lane and reports the board to the founder.
- **Python SaaS Gurus:** not used in this run (not applicable).
- **Jules:** not used; escalation to Jules happens only if the founder asks.
- **Founder:** decides on findings that need a business ruling, on live read-only probes, on every gate in the
  go-live runbook, and on merges.

### Task delegation and routing (Codex-owned)

Codex routes the work of each unit itself:
- Deterministic work (snapshot hashing, citations, file dispositions, manifests, JUnit parsing, the board) goes to
  Python scripts in the run kit (Lane 0), never to hand-written JSON.
- Inventory review needs a reviewer who is not the implementation author. Git history cannot prove authorship
  (most commits carry no `Co-Authored-By` trailer), and this sandbox cannot start another Codex session (outbound
  network is blocked). So per unit, list the scoped files touched by commits without a Claude trailer in
  `u/<UNIT>/authorship.json`. For those units the execution controller runs one separate Codex inventory review
  outside this run and records it under a distinct reviewer identity; until that review is recorded the unit cannot
  be ACCEPTED (status AWAITING_INDEPENDENT_REVIEW). That review uses `codex exec --skip-git-repo-check
  -s workspace-write -C <new review folder>` with "read-only review, do not edit" in its prompt and the sha256 of the
  reviewed files taken before and after, because a `-s read-only` session could not read new folders outside the
  repositories on this PC.
- Code defects go back to Claude through the findings handoff, never patched by Codex in this run.

## 2. Source of truth (read these first)

1. The skill: `SKILL.md`, `references/source-first-contract.md` and `references/evidence-contract.md` in
   `C:/Users/PC/.codex/skills/intelligence-chain-full-qa/`, and `scripts/run_full_qa.py`, `scripts/source_evidence.py`.
2. The strict Intelligence Chain gate: `S:/q/eco/b2b/scripts/intelligence_chain/run_disk_evidence_qa.py` and
   `S:/q/eco/b2b/docs/architecture/INTELLIGENCE_CHAIN_DISK_EVIDENCE_QA.md`. Its nine mandatory checks cover
   `scripts/intelligence_chain` and `tests/intelligence_chain` only.
3. The reusable external-mode kit that passed for PRs 208/210: `C:/q/icqa/costrule_full_qa/sf/` (`make_manifest.py`,
   `finalize_manifest.py`, `behavior_costrule.py`, `gate_costrule.py`). Copy its pattern; do not edit it.
4. Design and rulings: `C:/Users/PC/Projects/amazon-dropship-scoring/qa/master-plan-20261109/STRATEGY_V2_1.md`,
   `interfaces/*.md` (the addenda override the interface files), and `GO_LIVE_RUNBOOK.md`.
5. Known defects and pre-existing failures: `reports/codex_backlog.md` in `S:/q/eco/b2b`, and the receipts of the
   2026-11-10 build in `C:/q/build-20261110/receipts/` (including `L2_KNOWN_PREEXISTING.md`) and its Codex verdicts in
   `C:/q/build-20261110/codex/`.
6. The frozen code: the two worktrees created in section 3. The register's paths are leads, not authority: confirm
   each one in the worktree before building its inventory.

Live databases, Railway, Supabase, Google, provider APIs and the CRM website are out of reach: anything that can
only be observed live is reported as NOT_CHECKABLE, never as a pass.

## 3. Snapshot and launch (the execution controller runs L0-L6 before Codex starts; Codex verifies them in Wave 0)

- L0. Disk: at least 20 GB free on the drive that holds `S:/q/eco` and 5 GB free on `E:`, in decimal units
  (20,000,000,000 and 5,000,000,000 bytes), otherwise BLOCKED_LAUNCH.
  An Amazon-B2B worktree is about 3.7 GB, and each Amazon-B2B unit writes about 80 MB of manifests and acceptance
  copies. On 2026-11-11 C: had too little space, the founder ruled out F: (the Backup drive), and the run root moved
  from `C:/q/eco` to `S:/q/eco` (S: is the "Fast Scratch (SSD)" volume). Stale E: folders move to
  `S:/e-archive-20261111` to give the E: clusters room.
- L1. Folders: `S:/q/eco/qa`, `S:/q/eco/tmp` (short paths: Windows MAX_PATH).
- L1b. Node modules: a directory junction `S:/q/eco/node_modules` pointing to
  `C:/Users/PC/Projects/amazon-dropship-scoring/apps/crm_web/node_modules` (outside both worktrees). Node resolves
  ES-module bare imports through parent folders, which `NODE_PATH` does not do.
- L1c. Scraper QA virtualenv: `S:/q/eco/venv-scraper`, built by the controller (founder go, 2026-11-11) with
  Python 3.14 from the Scraper-app repository's own `requirements.txt`, `requirements-dev.txt`,
  `services/feed-management/requirements.txt`, `services/feed-management/requirements-ingest.txt` and
  `scraper_pro/requirements.txt` (pip from PyPI, no browser downloads). Codex never installs packages.
- L1d. PHP for `php -l` (ST-03, FMS-10): `S:/q/eco/tools/php/php.exe`, a copy of the installed PHP 8.3.33
  (winget) made by the controller on 2026-11-11, because the sandbox cannot execute the winget install under the
  founder's profile (Access is denied).
- L2. Amazon-B2B integration worktree: `git -C C:/Users/PC/Projects/amazon-dropship-scoring fetch origin`, then
  `git -C C:/Users/PC/Projects/amazon-dropship-scoring worktree add -b qa/eco-20261110 S:/q/eco/b2b origin/main`,
  then in `S:/q/eco/b2b` merge every still-open PR branch of this build: `origin/feat/funnel-spine-wiring-20261109`
  (PR 214) and `origin/feat/provider-tier-schedule-20261110` (PR 215). Skip a branch already merged. Never push this
  branch. A merge conflict stops the launch. Files added by these PRs (for example `tests/spine_stage1/`, used by
  SP-03 and CH-3) exist only in this merged branch, not in the main checkout.
- L3. Scraper-app worktree: `git -C C:/q/scraper-current fetch origin`, then
  `git -C C:/q/scraper-current worktree add --detach S:/q/eco/scraper origin/feat/itscope-fetch-executor-20261109`
  (PR 30), or `origin/main` once PR 30 is merged.
- L2b, L3b (on demand, when disk allows). Detached base worktrees at `origin/main`, `S:/q/eco/b2b-base` and
  `S:/q/eco/scraper-base`, used only to classify failures as PRE_EXISTING (section 5.1 step 10). Codex cannot create
  worktrees itself: `git worktree add` writes into the main `.git`, outside its writable roots.
- L4. Start the two disposable PostgreSQL 16.6 clusters (binaries `C:/Users/PC/.local/pgsql/pgsql/bin`) with
  `pg_ctl -D <data> -l <log> start`, output to a file, never a pipe: `E:/q/itscope-token-pg/data` (port 55473) and
  `E:/q/fs-v2-pg/data` (Spine and CRM schema; its port is in `E:/q/fs-v2-pg/connection.json`). `E:/q/fs-v2-pg` is
  also used by the PR 214 worktree: if another session uses either cluster, give this run its own copies instead.
- L5. Write `S:/q/eco/qa/live_sessions.json`: the live Claude and Codex sessions, the paths they own, and confirm that
  no other session is using either cluster. Codex checks what it can observe (both listener ports answer, the
  worktree HEADs match) and accepts the controller's record for sessions it cannot see.
- L5b (founder's go). Immediately before L6, run `reports/payment_platform/protect_inputs_from_codex_sandbox.ps1` to
  deny read to `CodexSandboxOffline` and `CodexSandboxOnline` on `~/.codex/config.toml`, `~/.claude.json` and
  `C:/Users/PC/Documents/AI-Code-Change-Log.xlsx`, and save the controller's `icacls` output in
  `S:/q/eco/qa/l5b_icacls.txt`. The deny lasts only on `~/.codex/config.toml`: Claude Code rewrites `~/.claude.json`
  within minutes, and the change-log tool replaces the workbook whenever a task is logged (a new file renamed into
  place), which drops a file-level deny. For those two files the binding control is the section 7 never-open rule
  (founder ruling of 2026-11-11: "Rule-only for rewritten files"). Codex verifies L5b in Wave 0 without opening any
  of the three files: `icacls` on `~/.codex/config.toml` returning Access denied from the sandbox is the observed
  deny; a missing deny on the two rewritten files is expected and does not block the launch.
- L6. Launch from Git Bash with the prompt on stdin (a prompt passed as an argument is cut at the first newline):
  `/c/Users/PC/AppData/Roaming/npm/codex exec --skip-git-repo-check -s workspace-write -C S:/q/eco --add-dir S:/q/eco --add-dir E:/q/itscope-token-pg --add-dir E:/q/fs-v2-pg -c shell_environment_policy.inherit="core" -c 'shell_environment_policy.set={TEMP="S:/q/eco/tmp",TMP="S:/q/eco/tmp",PYTHONDONTWRITEBYTECODE="1",GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="safe.directory",GIT_CONFIG_VALUE_0="*"}' -o S:/q/eco/qa/last_message.md - < <this prompt file> > S:/q/eco/qa/codex.log 2>&1`
  (`--skip-git-repo-check` is required because `S:/q/eco` is not a Git checkout. The `GIT_CONFIG_*` entries make
  every git call in the sandbox, the helper's own included, accept the worktrees, which belong to the founder's
  account rather than the sandbox account; no git configuration file is changed.) After the session returns, wait
  until `last_message.md` and `board.json` stop changing (Codex can keep writing for 2-4 minutes) before reading them.

Snapshot rule: record both HEAD SHAs and the `source_evidence.py` snapshot of each worktree on the board before the
first unit. Every unit binds to those bytes. The worktrees sit inside the writable root, so before every helper run
`git status --porcelain` must be empty, and `board.py --check` requires every `runs/<UNIT>/*-acceptance/snapshot.json`
to equal `snapshots/<repo>.json`. If a worktree changes during the run, stop, record which unit saw which snapshot,
and do not mix them in one verdict. A re-QA never changes these worktrees: it runs in a new controller-made worktree
at the fix commit (`S:/q/eco/<repo>-r1`) with its own snapshot row.

## 4. Step register (one QA unit per row; mode `ic` = strict gate, `ext` = external gate program)

Repo `B` = `S:/q/eco/b2b`, repo `S` = `S:/q/eco/scraper` (paths under `services/feed-management/` written `FM/`).
For an `ic` unit, pass exactly one slice contract as an `--input` under `prompts/execution/` (the helper forwards it as
`--prompt-path`). Where a row names no contract, use the one in `prompts/execution/` that governs the unit's files;
if none does, use IC-01's contract and record `NO_SLICE_CONTRACT` (P3) for that unit. The strict gate compiles, lints and tests only `scripts/intelligence_chain` and
`tests/intelligence_chain`, so an `ic` unit's code and tests outside those two trees get a companion `ext` unit
`<ID>x` (at least IC-10x, IC-12x and IC-16x).

### 4.1 Intelligence Chain and forecasting (repo B)

| Unit | Step | Mode | Scope (entry points) | Tests and existing verifiers to wrap | Live-only, known issues |
|---|---|---|---|---|---|
| IC-01 | Strict disk-evidence gate | ic | `scripts/intelligence_chain/run_disk_evidence_qa.py` | `tests/intelligence_chain/test_disk_evidence_qa.py`; contract `prompts/execution/CLAUDE_FABLE5_V18_E2_NONSTOP_EXECUTION_2026-09-03.md` | none |
| IC-02 | Runtime DAG, ledger, claim guard | ic | `v18_execution_guard.py`, `config/intelligence_chain/v18_execution_dag.json`, `docs/architecture/intelligence-chain-orchestration-status.json` | `test_v18_execution_guard*.py`, `test_v18_runtime_dag_pin_migration.py`, `test_v18_custody_recovery.py`; `v18_execution_guard.py validate`; contract `CLAUDE_RUNTIME_DAG_PIN_MIGRATION_2026-09-04.md` | runtime store `~/.codex/runtime/intelligence-chain-v1.8` is read-only for this run |
| IC-03 | Progress board and status projections | ic | `sync_v18_remaining_queue.py`, `write_orchestration_status.py`, `s1_build_ic_progress_projection.py`, `maintain_graphify_maps.py` | `test_v18_remaining_queue_sync.py`, `test_orchestration_status_secret_guard.py`, `test_s1_ic_projection_generator.py`, `test_v18_graphify_maintenance.py`; `sync_v18_remaining_queue.py --check` | ledger dated 2026-09-05, stale against later P2P work |
| IC-04 | Phases A-C freeze, probe, recovery | ic | `freeze_v18_phase_a.py`, `freeze_phase_a_packet.py`, `mark_phase_b.py`, `probe_v18_phase_b.py`, `verify_v18_phase_c_acceptance.py`, `reconcile_v18_phase_c_contracts.py`, `validate_v18_correspondence.py`, `verify_v18_supabase_restore.py`, `supabase_backup_probe.py` | `test_v18_phase_a_freeze.py`, `test_v18_phase_b_recovery.py`, `test_v18_phase_c_recovery.py`, `test_v18_correspondence.py`, `test_audit_harness_phase_*.py` | restore drill and Supabase probe are live |
| IC-05 | Phase D confounders C1-C11 and handoff | ic | `d1_coercion.py` to `d10_dag_contract.py`, `d_threshold_audit.py`, `validate_v18_phase_d_handoff.py` | `test_v18_phase_d_handoff.py` | contract correctness only, not model effect |
| IC-06 | Phase E0-E1 preflight and shadow persistence | ic | `phase_e_live_census.py`, `phase_e_preregistration.py`, `phase_e_runtime_guard.py`, `phase_e/runtime/persistence.py`, `schema.py` | `phase_e/test_e1_*.py`, `test_persistence.py`, `test_phase_e_runtime_guard.py`, `test_v18_phase_e_preregistration.py`; `verify_v18_gate_tabicl_license_and_e0_pins.py` | live census |
| IC-07 | Engine data-readiness and sufficiency gates | ic | `assess_v18_phase_e_sufficiency.py`, `real_data_population_gate.py`, `engine_scoped_gate_migration.py`, `e9_structural_gate_migration.py`, `capture_provenance_gate_migration.py`, `seal_evaluation_window.py`, `phase_e_admission_monitor.py` | `test_v18_phase_e_sufficiency.py`, `test_v18_real_data_gate_repair.py`, `test_v18_engine_scoped_gate_migration.py`, `test_v18_capture_provenance_*.py`, `test_phase_e_admission_monitor.py` | DATA_READY gates blocked; evaluation window never sealed |
| IC-08 | E2/E6 materializers M1-M4 | ic | `phase_e/materialize/*`, `build_v18_phase_e_feature_view.py` | `phase_e/test_m1_*`, `test_m2_*`, `test_m4_*`, `test_v18_phase_e_contract.py`, `test_v18_phase_e_leakage.py`; `scan_v18_phase_e_leakage.py` | M3 outcome rows are 0 |
| IC-09 | E3/E4/E5 gates and TabICLv2 | ic | `phase_e/adapters/tabicl_*.py`, `e4_evidence_packet.py`, `phase_e/business_gates.py`, `scan_e3_score_uniqueness.py`, `scan_e5_gate_purity.py`, `phase_e_tabicl_bounds.py` | `phase_e/test_e4_*`, `test_business_gates.py`, `test_score_uniqueness.py`, `test_v18_phase_e_tabicl_bounds.py`; contract `CLAUDE_OPUS_V18_E4_TABICLV2_SHADOW_ADAPTER_2026-09-04.md` | model run live; E4 readiness evidence withdrawn |
| IC-10 | E7 Chronos-2 forecasts | ic + IC-10x | `phase_e/adapters/chronos2_adapter.py`, `phase_e/run_chronos2_shadow.py`, `infra/chronos2_cpu/`, `scripts/oneshot/p2p_full_run/run_e7_live.py` | `phase_e/test_e7_chronos2_adapter.py`; IC-10x: `tests/test_chronos2_cpu_service.py`, `tests/test_local_forecast_models.py` | real inference needs weights; DAG gate blocked; ledger says queued although the adapter exists |
| IC-11 | E8 heuristic fallback | ic | `phase_e/adapters/heuristic_fallback.py`, `run_heuristic_fallback.py` | `phase_e/test_e8_heuristic_fallback.py` | no gate script |
| IC-12 | E9 AutoGluon challenger | ic + IC-12x | `phase_e/adapters/autogluon_adapter.py`, `adapters/rolling_folds.py`, `run_autogluon_shadow.py`; IC-12x: `scripts/oneshot/p2p_full_run/run_e9_live.py` | `phase_e/test_e9_autogluon_challenger.py`; IC-12x: no test of `run_e9_live.py` was found under `tests/` on 2026-11-10 (search again; none is a finding) | needs at least 300 labelled pairs; returns AUTOGLUON_INSUFFICIENT_DATA today |
| IC-13 | E10 DoWhy causal gate | ic | `phase_e/adapters/dowhy_adapter.py`, `dowhy_dag.py`, `dowhy_preflight.py`, `run_dowhy_causal_gate.py`, `materialize/m4_causal_panel.py` | `phase_e/test_e10_dowhy_causal_gate.py`, `test_e10_cold_run_preflight.py`; contract `CLAUDE_OPUS_V18_E10_FAIL_CLOSED_DOWHY_2026-09-04.md` | no treatment variation yet; fail-closed |
| IC-14 | E11 economics, E12 toggles, E13 passport chain, E14 canary | ic | `phase_e/run_e11_economics.py`, `run_e12_toggle_matrix.py`, `run_e13_passport_chain.py`, `run_e14_shadow_canary.py`, `runtime/economics.py`, `toggle_policy.py`, `passport.py`, `shadow_canary.py`, `aggregator.py` | `test_e11_*`, `test_e12_toggle_matrix_16.py`, `test_e13_passport_chain.py`, `test_e14_shadow_canary.py` | E15 (independent verdict) has no script: record it |
| IC-15 | Sealed capture pump `/pump-data` | ext | `scripts/capture_pump/run_capture_pump.py`, `run_pump_scheduled.ps1`, `config/intelligence_chain/cohort_manifests_20260906/` | `scripts/capture_pump/test_capture_pump.py`, `test_capture_pump_lease.py`, `test_live_contract.py`; `--contract-check` and `--dry-run` | live capture needs `PUMP_LIVE_ACK`; files only, no DB ingestion |
| IC-16 | Keepa history landing `public.keepa_history_observation` | ic + IC-16x (`land_keepa_history.py`, `tests/test_land_keepa_history.py`) | `keepa_history_series.py`, `keepa_history_landing.py`, `keepa_history_apply.py`, `keepa_history_landing_audit.py`, `keepa_history_measure.py`, `keepa_history_capability.py`, `keepa_api_history_probe.py`, `ddl/keepa_history_observation.forward.sql`, `p2p_full_run/land_keepa_history.py` | the `test_v18_keepa_history_*`, `test_v19_keepa_history_*` files, `test_v18_keepa_api_history_probe.py`, `tests/test_land_keepa_history.py` | Railway proxy and row counts are live |
| IC-17 | Forecast landing `app.intelligence_*` | ext | `p2p_full_run/export_intelligence_rows.py`, `p2p_intelligence_land.edge.ts` | `tests/test_export_intelligence_rows.py` | the edge function and landing are live |
| IC-18 | P2P passport chain and tiered passports | ext | `p2p_full_run/{select_picks_from_funnel,keepa_pull,run_p2p_pipeline,run_media360_lanes,build_full_passports,withhold_cross_border_passports,p2p_lane_index,derive_reuse_windows}.py`, `apps/crm_web/app/passports/**` | `test_run_p2p_pipeline_depth_gating.py`, `test_p2p_lane_index.py`, `test_p2p_run_driver_paths.py`, `test_tiered_passport_build_and_export.py`, `test_export_p2p_passports_for_crm.py`, `p2p_provider_proxy*.test.ts` | paid lanes and the Railway proxy are live |
| IC-19 | `public.content_signals` and `category_trend_cache` | ext | `scripts/cloud/media360_daily.py` stats stages, `apps/crm_web/app/lib/server/workflow-input-resolvers/scraper-signals.ts` | the content-signal tests in `scripts/cloud/test_media360_daily.py`, `workflow-input-resolvers-scraper-signals.test.ts` | the CRM resolver reads the table as empty |
| IC-20 | RFM score (legacy recency/frequency/monetary, comparison only) | ext | `scripts/build_next_gen_outputs.py` (RFM at about :631, :3427, :3441), the P2P `rfm` stage | tests that cover the RFM output (find them) | never blended with TabICLv2 by contract |

"Relational Forecasting Model": no model by that name was found on 2026-11-10 (searched `relational forecast`, `RFM`,
`relational_forecast`, `Kumo`, `Relational Foundation` in `docs/`, `scripts/`, `config/`, `services/`). Search again in both
worktrees. If a relational forecasting model exists, add it as unit IC-21 and QA it; otherwise record NOT_FOUND
with the exact searches on the board.

### 4.2 Spine, funnel, ranked, Keepa, Media360, adapters, CRM, storefront (repo B, all `ext`)

| Unit | Step | Scope (entry points) | Tests and existing verifiers to wrap | Live-only, known issues |
|---|---|---|---|---|
| SP-01 | Managed scheduler tick | `apps/crm_web/scripts/managed-tick.mjs`, `app/lib/server/managed-{scheduler,store,registry,adapters}.ts`, `scripts/cloud/managed_scheduler_tick.py` | `apps/crm_web/tests/spine-scheduler*.test.{cjs,mjs}`, `spine-scheduler-pg.test.cjs` (cluster); `build_managed_registry.py --check`; `managed_scheduler_tick.py --check-registry` | Railway tick live; managed-data JSON has no `-text` rule |
| SP-02 | Market-batch admission and ports | `apps/crm_web/scripts/market-batch-ports.mjs`, `managed-data/market-batch-manifest.json` | `tests/market-batch-admission.test.cjs`, `market-batch-ports.test.cjs` | Windows process-tree kill is real; switches off by default |
| SP-03 | Step runner, fence, generation digest | `scripts/spine/market_batch_step.py`, `market_batch_fence.py`, `funnel_generation.py` | `tests/test_market_batch_step.py`, `test_market_batch_fence.py`, `test_market_batch_fence_pg.py`; proof `tests/spine_stage1/proof_cycle.py` (eight checks) | the proof is timing-sensitive under load: one retry allowed, record both |
| SP-04 | Spine-market contract, store, projection, receipts | `app/lib/server/spine-market-*.ts`, `scripts/spine/market.py`, `market_cli.py` | `tests/spine-market.test.cjs`, `spine-market-pg*.cjs`, `tests/test_spine_market.py`, `test_spine_market_gates.py` | PG probes on the cluster only |
| SP-05 | Spine core, Keepa, cost | `spine-{store,registry,contract,alias,json}.ts`, `spine-keepa*.ts`, `scripts/spine/build_contract_snapshot.py` | `app/lib/server/spine-*.test.ts`, `tests/spine-s1*`, `spine-s2*`, the PG variants, `tests/test_spine_keepa_parity.py` | handoffs in `docs/spine/` |
| SP-06 | Outbox | `spine-outbox-*.ts` | `spine-outbox*.test.ts`, `tests/spine-outbox-pg*.test.cjs` | pull consumer live |
| SP-07 | CRM passports | `app/lib/server/passport-*.ts`, `scripts/export_p2p_passports_for_crm.py` | passport tests, `tests/test_export_p2p_passports_for_crm.py`, `test_tiered_passport_build_and_export.py`, `services/crm_api/tests/test_spine_passport_keepa_migration_contract.py`; `export_p2p_passports_for_crm.py --check` | session-only page |
| SP-08 | Migrations 0094-0103 | `services/crm_api/migrations/proposed/*` (0094-0103), `versions/` up to 0093 | `services/crm_api/tests/test_migration_contract.py`, `test_late_app_table_rls_hardening_contract.py`; replay with `tests/spine_stage1/cluster.py --ensure` | none applied to production; 0102 relies on out-of-band tables |
| FN-01 | Funnel builder | `scripts/oneshot/build_product_funnel.py`, `funnel_eligibility.py`, `funnel_money_score.py`, `funnel_order_flag.py`, `funnel_keepa_payload.py`, `config/funnel_tiers.json` | `tests/test_build_product_funnel.py`, `test_product_funnel_phase{1,2,3}.py`, `test_product_funnel_itscope_offers.py`, `test_product_funnel_landing_safety.py`, `test_funnel_integration_phase4_9.py`; `scripts/oneshot/verify_product_funnel_full_qa.py` (+ `funnel_full_qa_scope_inventory.py`), `funnel_golden_rows.py`, `funnel_cross_layer_proof.py` | 7 phase1 tests fail at base too (signed controls missing; real connection); `choose_offer` has no freshness filter |
| FN-02 | Signed controls | `funnel_signed_controls.py`, `funnel_sign_controls.py`, `export_funnel_market_controls.py` | `tests/test_funnel_signed_controls_signature.py`; `funnel_sign_controls.py --verify` on fixtures | the real signed file is git-ignored: NOT_CHECKABLE |
| FN-03 | Admin controls | `funnel_admin_controls.py`, `apps/crm_web/app/funnel-controls`, `api/funnel-controls`, `funnelControlQueries.ts` | `tests/test_funnel_admin_controls.py`, `funnel_admin_controls_migration_proof.py` | admin UI session live |
| FN-04 | Writer contract and grants | `funnel_writer_contract.py`; migrations 0086, 0087 | `funnel_writer_contract_role_proof.py`, `funnel_writer_grants_proof.py`, `funnel_default_refuses_mutation_proof.py` on the cluster | live role privileges |
| FN-05 | Landing storage gate and headroom | `funnel_landing_storage_{gate,headroom,decomposition}.py`, `funnel_landing_resize_options.py` | `tests/test_funnel_landing_storage_*.py`, `test_funnel_landing_resize_options.py` | 3 lint-count tests fail at base too; live disk reading |
| FN-06 | Feedback loop | `funnel_feedback.py`, migration 0088 | `tests/test_funnel_feedback.py` | weekly run live |
| FN-07 | Readiness check and freshness line | `scripts/oneshot/funnel_readiness_check.py`, `crm_source_freshness_census.py`, `config/funnel_chain_freshness.json` | `tests/test_funnel_readiness_check.py`, `test_funnel_chain_freshness.py`, `test_crm_source_freshness_census.py` | `--from-db` live |
| RK-01 | Ranked-product sync, all sources | `scripts/cloud/sync_ranked_products.py` | `tests/test_crm_ranked_product_sync.py`, `test_ranked_product_optimizer_source*.py` (needs `data/processed/next_gen_outputs/runs`, read-only), `test_ranked_product_funnel_source.py` (incl. its cluster test), `test_ranked_gate_failures.py`, `test_ranked_results_*.py` | live swap; first swap needs G8 |
| RK-02 | Ranked landing contract | `scripts/oneshot/ranked_landing.py`, `docs/architecture/RANKED_PRODUCT_LANDING_CONTRACT.md`, `RANKED_FUNNEL_PROJECTION_MAPPING.md` | `tests/test_ranked_landing.py` | real landing live |
| RK-03 | Ranked readers | `app/lib/server/catalogueQueries.ts`, `productQuery.ts`, `pssColumns.ts`, `app/api/products`, ranked-brief | `catalogueQueries.*.test.ts`, `productQuery.pss.test.ts` | browser |
| RK-04 | Ranked to sales tracker, Woo, Sheets | `sync_ranked_results_to_sales_tracker.py`, `export_ranked_sales_sheet.py`, `scripts/oneshot/ranked_to_woo.py` | `tests/test_sales_tracker_ranked_results.py`, `scripts/cloud/test_export_ranked_sales_sheet.py`, `tests/test_ranked_to_woo.py` | Sheets and Woo writes live |
| KP-01 | Keepa store to CRM bridge | `scripts/cloud/import_keepa_store_to_crm.py` | `scripts/cloud/test_import_keepa_store_to_crm.py`, `tests/test_keepa_bridge_market_receipt.py` | apply needs a same-day `KEEPA_BRIDGE_LIVE_ACK` |
| KP-02 | Keepa scheduler, day lock, shared lease | `scripts/cloud/keepa_scheduler.py`, the lease in `media360_daily.py` | `scripts/cloud/test_keepa_daylock.py`, `scripts/capture_pump/test_capture_pump_lease.py` | 8 stale tests in `test_keepa_daylock.py` reported in the 2026-11-09 handover |
| MD-01 | Media360 daily | `scripts/cloud/media360_daily.py`, `media360_guard*.py`, `media360_policy.py`, `media360_scheduler.py`, `media360_acquisition.py`, `media360_backlog.py`, `media360_triage.py`, `config/media360_daily_caps*.json` | `scripts/cloud/test_media360_*.py` (about 25 minutes; r5/r5b timing tests flaky under load: run them alone once more before calling them a failure); `media360_rollout_compare.py` | live cycle behind a same-day ACK |
| MD-02 | Media360 fetch, stats, cadence | `scripts/oneshot/media360_fetch.py`, `media360_stats.py`, `media360_providers.py`, `scripts/cloud/media360_cadence.py` | `scripts/oneshot/tests/test_media360*.py`, `tests/test_funnel_tier_refresh.py` | provider calls live |
| MD-03 | Five provider adapters (Keepa, Rainforest, DataForSEO, Apify, TikHub) | `scripts/oneshot/provider_adapter_bridge.py`, `{apify,dataforseo,tikhub}_adapter_consumer.py`, `{apify,tikhub}_media_adapter.py`; providers in repo S `packages/connectors/providers/*` | `scripts/oneshot/test_provider_adapter_bridge.py`, `test_*_adapter_consumer.py`, `test_*_media_adapter.py`, `test_provider_consumer_wiring.py`, `test_provider_matrix_acquisition.py`, `test_provider_reservation_parity.py`; repo S `tests/unit/test_keepa_*` | Rainforest consumer unconfirmed; live spend |
| MD-04 | Provider tier schedule | `scripts/cloud/media360_provider_schedule.py`, `config/provider_tier_schedule.json`, the `provider_tier_schedule_enabled` hook | `tests/test_media360_provider_schedule.py`, `tests/test_funnel_builder_keepa_only.py` | switch refused until a refresh producer exists |
| MD-05 | Five-provider field matrix | `scripts/oneshot/build_provider_field_matrix.py`, `docs/architecture/PROVIDER_FIELD_MATRIX.*` | `build_provider_field_matrix.py --check` | read-backs are a live gate |
| CRM-01 | crm-sync (15 steps) | `scripts/cloud/cloud_crm_sync.py` | `tests/test_cloud_crm_sync_receipts.py`, `test_crm_sync_entrypoint.py`, `test_crm_sync_funnel_trigger_switch.py`, `test_crm_sync_image_layout.py` (one test fails at base too) | `verify_crm_handover.py` and the Railway tick are live |
| CRM-02 | CRM API | `services/crm_api/src/crm_api/*.py` | `services/crm_api/tests` | RLS on live |
| CRM-03 | CRM web app | `apps/crm_web/app/*` | `npm test`, `npm run typecheck`, `scripts/contrast_gate.py`; browser proofs are live | Netlify |
| CRM-04 | Workflows and P4.4 inputs | `workflow-inputs.ts`, `workflow-input-resolvers/*`, `workflow-runs.ts`, `workflow-bridge.ts` | `workflow-*.test.ts` | demo-off probe live |
| CRM-05 | Sales Log, sales tracker, P2P bridge, linked app | `create_sales_log_linked_tab.py`, `reconcile_sales_transactions.py`, `p2p-bridge.ts`, `linkedAppControl.ts`, `scripts/oneshot/linked_app_control.py` | `tests/test_sales_log_linked_lane.py`, `test_reconcile_sales_transactions.py`, `p2p-bridge.test.ts`, `linkedAppControl.test.ts`; existing project gate `scripts/qa/linked_app_full_gate.py` | linked app live |
| CRM-06 | Tenancy and RLS roles | migrations 0058, 0094, 0102, `app/lib/server/crm-db.ts` | `services/crm_api/tests/test_late_app_table_rls_hardening_contract.py`, `test_permissions.py`, `test_security.py`, `crm-db.pool.test.ts` | live grants |
| ST-01 | DHL sheet, VAT link, MOQ (Apps Script) | `scripts/dhl_sheet/*.gs` | `scripts/dhl_sheet/verify_dhl_sheet.py` (JSON verdict) | open P1 in the backlog: VAT flat rate 8.5% vs 8% (founder decision) |
| ST-02 | Set Prices and MOQ sync | `scripts/t2x_envision/set_prices.py`, `set_prices_check.py`, `moq_sync.py`, `moq_daily.py`, `moq_feed.py` | `tests/t2x_envision/`; template `C:/q/icqa/costrule_full_qa/sf/gate_costrule.py` | live store |
| ST-03 | Envision / theme2exsel storefront tooling | `roadmap/phase2/amazon_own/envision-connect/mu-plugins/*.php`, `scripts/t2x_envision/{local_clone,live_ops,file_gate}.py`, `scripts/oneshot/validate_exsel_storefront_harness.py` | `tests/t2x_envision`, `tests/test_exsel_storefront_harness.py`, `tests/test_s3_storefront_convergence.py`, `php -l` | the live theme has no git checkout: NOT_CHECKABLE beyond the repo copies |
| KP-03 | Keepa store landing, projection and export | `scripts/keepa/api_landing.py`, `canonical_native_projection.py`, `export_keepa_store_to_product_finder.py` (confirm the full tree) | the tests that cover `scripts/keepa` (find them) | Keepa store writes live |
| CRM-07 | Supabase edge functions for the CRM API | `supabase/functions/crm-api/` (`handlers.ts`, `intake.ts`, `password.ts`, ...) | their tests (find them); categories include security | deployed functions live |
| PAY-01 | Payments (pod-engine) | `services/pod-engine/` (`banktransfer.py`, `configure_woocommerce.py`, ...) | `services/pod-engine` tests (about 21 paths); categories include security and business | payment providers live |

Node tests run from `apps/crm_web` with `node --test --experimental-vm-modules --experimental-strip-types <files>`;
modules resolve through the `S:/q/eco/node_modules` junction (L1b). `npm test` and `npm run typecheck` also need it.

### 4.2b Other code trees found without a unit (scope them in Wave 0; each is one `ext` unit)

| Unit | Tree | Note |
|---|---|---|
| CS-01 | `apps/customer-search` | customer search app |
| LLM-01 | `scripts/llm_router`, `tests/llm_router` | model routing |
| LOC-01 | `scripts/localisation` | translations |
| WH-01 | `scripts/warehouse` | warehouse goods-in tooling |
| ENR-01 | `scripts/enrichment` | product enrichment |
| INT-01 | `integrations/*` | third-party integrations (one unit per integration if they share no code) |

### 4.3 FMS and the ITScope API executor (repo S, all `ext`)

| Unit | Step | Scope (entry points under `FM/` unless stated) | Tests and existing verifiers to wrap | Live-only, known issues |
|---|---|---|---|---|
| FMS-01 | Feed runner | `run_feeds.py`, `main.py`, `feeds/download.py`, `feeds/config.py`, `feeds/redaction.py` | `tests/test_run_feeds_exactly_once.py`, `test_runner_hardening.py`, `test_feed_timeout.py`, `test_feed_url_redaction.py`, `test_download_url_logging.py`, `test_unchanged_feed_accepted.py`, `test_zero_output_health.py`, `test_feed_receipts_and_stalled_mailbox.py` | vendor logins live; docstring still says MySQL |
| FMS-02 | Feed sources from the database | `feeds/db_sources.py` | `test_adapter_enabled_resolution.py`, `test_ingest_env_key_alias.py` | credential values live |
| FMS-03 | Vendor adapters and matcher | `adapters/base_adapter.py`, `adapters/vendor_a_csv.py`, `core/matcher.py`, `core/database.py`, `feeds/ingram_positional.py`, `feeds/mailbox_lease.py` | `test_vendor_a_cts.py`, `test_word_form_stock.py`, `test_explicit_title_mapping_wins.py`, `test_ingram_positional.py`, `test_mailbox_lease.py`, `test_scrub_fragments.py` | stray file `core/matcher - Copy.py` |
| FMS-04 | Qogita sync | `qogita_fms_sync.py`, `infrastructure/railway/qogita-fms.toml` | `test_qogita_catalog_floor.py` | webhook round trip live |
| FMS-05 | FMS worker and run requests | `fms_worker.py`, `fms_run_requests_sql.py`, `fms_run_process.py`, `fms_run_parsing.py`, `fms_pg.py` | `test_fms_worker.py`, `test_fms_worker_concurrency.py`, `test_fms_worker_materialize.py`, `test_postgres_port.py` | needs a session-stable DSN for the lock |
| FMS-06 | Daily materialize | `daily_fms_materialize.py`, `daily_fms_budget.py`, `daily_fms_layout.py`, `daily_fms_compact.py` | `test_daily_fms_materialize.py`, `test_daily_fms_materialize_guards.py`, `test_daily_fms_layout.py` | swap and grants live |
| FMS-07 | Daily export to Google Sheets | `export_daily_fms.py`, `sheets_rest.py` | `test_export_daily_fms.py`, `test_export_daily_fms_compact.py`, `test_sheets_rest.py` | sheet write live |
| FMS-08 | Supplier Locations | `supplier_locations.py` | find its tests (none dedicated was found) | sheet contents live |
| FMS-09 | Staleness gate objects | installer `S:/q/eco/b2b/scripts/oneshot/fms_install_staleness_gate.py`; readers `itscope/landing.py`, repo B `scripts/cloud/fms_sellable_offers.py` | installer and reader tests in repo B (find them), `tests/itscope_pg.py` | the live policy rows are unconfirmed; cross-repo unit (section 5.4) |
| FMS-10 | Admin app | `admin_app.py` (about 12,000 lines), `views/*.php`, `tools/*.php` | none found: expect coverage gaps, report them | largest untested surface |
| FMS-11 | Routers and read API | `services/control-plane/routers/fms.py`, `FM/api/main.py` | `test_fms_router_auth.py` | CI may not run the FM tests (repo-root CI runs `pytest tests/`): check and report |
| FMS-12 | Contracts and ports | `reusable_ports/*.py`, `config/*.json`, `docs/contracts` | `test_provider_port_contract.py`, `test_supplier_feed_port.py`, `test_evidence_gate_port.py`, `test_contract_packages_schema.py` | none |
| FMS-13 | FMS Spine (proposed) | `spine_runtime.py`, `spine_*.py`, `migrations/20261019_spine_fms.PROPOSED.sql` | `test_spine_*.py`, `test_feed_integration_2026_09_10.py`; `tools/spine_qa.py` | schema proposed, not applied |
| FMS-14 | Deployment files | `infrastructure/railway/*.toml`, `railway.toml`, `Dockerfile`, `render.yaml`, `netlify.toml`, `.github/workflows/*.yml` | static checks only | no ITScope schedule file exists |
| FMS-15 | Other feeders (Keepa connector) | `services/control-plane/routers/keepa.py`, `packages/connectors/keepa_connector.py`, `packages/connectors/providers/keepa/*` | `tests/unit/test_keepa_*.py` | Keepa API live |
| ITS-01 | Token budget planner | `itscope/token_budget.py`, `itscope/token_budget.json` | `tests/test_itscope_token_budget.py` | none |
| ITS-02 | Call ledger and identity cache | `itscope/token_ledger.py`, `itscope/050_token_ledger.sql` | `tests/test_itscope_token_budget.py` (ledger parts), `test_itscope_execution_store.py` | PgCallLedger on the cluster |
| ITS-03 | Day-plan CLI | `itscope_token_plan.py` (`ITSCOPE_FUNNEL_DSN`) | `tests/test_itscope_fms_sync.py` (plan parts) | breaking variable rename recorded |
| ITS-04 | Guarded transport | `itscope/transport.py` (`UNVERIFIED_FACTS`, probe mode) | `tests/test_itscope_transport.py` | live refused until gate G9a |
| ITS-05 | Client | `itscope/client.py` | `tests/test_itscope_client.py` | one page only |
| ITS-06 | Normalize and comparability | `itscope/normalize.py` (D13 net by documented default) | `tests/test_itscope_normalize.py` | fixtures derived from parsers; field names unconfirmed |
| ITS-07 | Identity resolution | `itscope/identity.py` | `tests/test_itscope_identity.py` | none |
| ITS-08 | FMS landing | `itscope/landing.py` | `tests/test_itscope_landing.py` (incl. least-privilege role run) | grants listed in 051 |
| ITS-09 | Execution store and migration 051 | `itscope/execution_store.py`, `itscope/051_itscope_execution.sql` | `tests/test_itscope_execution_store.py` | 050/051 applied to the cluster only |
| ITS-10 | Executor CLI, tick and `--probe-facts` | `itscope_fms_sync.py` | `tests/test_itscope_fms_sync.py`, `test_itscope_replay.py`, `test_itscope_static_rules.py` | no hourly schedule committed |
| ITS-11 | Executor lane gate | `itscope/gate_itscope_executor.py` | runs the ten ITScope test files | `INCOMPLETE` when skips occur |

### 4.4 Cross-step chains (all `ext`; each is one unit)

| Unit | Chain | Repo | Positive replay | Negative controls (break one contract each) |
|---|---|---|---|---|
| CH-1 | Supplier offers to funnel choice | B (S pinned) | an `ITScope` offer and a direct-feed offer pass the real staleness view and the real builder reader; adapt `C:/q/build-20261110/e2e/harness.py` | stale offer sellable; vendor name case; GBP column set on an EUR offer; region `USA` unmapped |
| CH-2 | Keepa to funnel | B | bridge receipt, then the builder with `--expected-keepa-generation`, then tier counts | changed generation; stale snapshot; missing receipt |
| CH-3 | Spine Stage 1 | B | `tests/spine_stage1/proof_cycle.py` (all eight checks) on the cluster | as in the proof; one timing retry allowed |
| CH-4 | Funnel to ranked to readers and exports | B | funnel land, shadow projection, swap with the G8 acknowledgement in a disposable database, catalogue readers on fixtures | B2B row dropped; manual control lost; tier cap exceeded |
| CH-5 | Funnel tiers to Media360 and the adapters | B (S pinned) | cadence and provider schedule over funnel tiers, adapter bridge on fixtures, content-signal resolvers | provider above its ceiling; switch on without refresh evidence |
| CH-6 | Intelligence Chain data path | B | pump receipts (fixtures) to history landing to M2 to the E7/E9/E10 adapters to the export rows to passports | leakage; insufficient data must refuse; export rows not matching their manifest |
| CH-7 | ITScope executor end to end | S (B pinned) | funnel population fixture, plan, replayed transport, normalize, identity, landing on the cluster, feed status, generation, then the repo B freshness line | proxy failure must end the tick; absence without coverage proof must delete nothing; a crash between landing and `mark_done` (known P2) |

## 5. Workflow (python-first; the code execution workflow per unit)

### 5.0 Wave 0, once per run

1. Prompt acceptance: write `S:/q/eco/qa/PROMPT_ACCEPTANCE.md` listing every register fact you confirmed, corrected
   or could not find, and every instruction you accept or reject with a reason. Correct the board, never skip a step.
2. Verify launch steps L0-L6: free disk as in L0, both worktrees clean at the recorded SHAs, both clusters reachable
   on 127.0.0.1, the node_modules junction, the kit sources present. Check the interpreter:
   `C:/Users/PC/AppData/Local/Programs/Python/Python314/python.exe -m ruff --version` and
   `-c "import pytest, psycopg, alembic, openpyxl"`; `services/crm_api` tests use
   `C:/Users/PC/Projects/amazon-dropship-scoring/services/crm_api/.venv/Scripts/python.exe` with
   `PYTHONPATH=S:/q/eco/b2b/services/crm_api/src`. Scraper-app tests use `S:/q/eco/venv-scraper/Scripts/python.exe`
   (L1c); check it with `-c "import fastapi, structlog, asyncpg, aiosqlite, redis, curl_cffi, playwright, camoufox,
   keepa, jwt, pytest, psycopg"`. A missing launch step, a failed launch fact (disk, worktree HEADs or cleanliness,
   cluster ports, prompt hash as in section 8, L5b as defined there) or a missing core tool (the Python 3.14 interpreter with
   pytest, psycopg, alembic and openpyxl; ruff; git; node) stops the run with `BLOCKED_LAUNCH`. A tool or package
   needed only by particular units does not stop the run (founder ruling of 2026-11-11): record it as a P2
   environment finding in `launch_dependency_evidence.json`, mark exactly the checks that need it NOT_CHECKABLE
   with the reason, and run everything else. `php -l` uses `S:/q/eco/tools/php/php.exe` (L1d).
   Wave 0 runs only in the session that creates `S:/q/eco/qa/claims/WAVE0.json`; other sessions wait for
   `kit/WAVE0_DONE.json`.
3. Snapshots: run `source_evidence.py` once per worktree and cache the JSON under `S:/q/eco/qa/snapshots/`.
4. Build the run kit under `S:/q/eco/qa/kit/` from the PR 208/210 pattern, generalised and reused by every unit:
   `cite.py` (exact citation objects from path and line range), `dispositions.py` (every snapshot file INCLUDED in
   exactly one unit or EXCLUDED with a rationale and the exclusions artifact), `manifest.py` (draft and finalise a
   `source-first-qa/v1` manifest per unit), `gate_template.py` (runs a unit's commands, parses JUnit XML and verifier
   JSON, prints only `{verdict, failed_check_ids}`), `behavior_template.py` (positive and negative cases with one
   rejecting defect control per check, injection only into isolated copies), `board.py`.
5. Coverage map: assign every tracked file of both worktrees to exactly one unit, or to an explicit out-of-ecosystem
   class (docs, reports, archives, vendored data) recorded with a reason. An unowned code tree that has tests gets
   its own unit (add it to the board), not only a finding; other unowned code is a finding.

### 5.1 Per unit (repeat for every unit; one unit at a time per session)

1. Claim the unit: create `S:/q/eco/qa/claims/<UNIT>.json` exclusively; if it exists, take the next unit.
2. Freeze scope: confirm the register's paths, then add what the code really reaches (imports, callers, configs,
   migrations, fixtures, tests). Record the reachable set; out-of-scope neighbours belong to their own units.
3. Inventory: re-derive every behaviour from the source: entry points and their defaults, CLI flags and modes,
   accepted inputs and validators, refusals and exit codes, writes and their transactions, invariants, security
   boundaries (secrets, roles, RLS, network), idempotency and retries, error paths, configuration and environment
   variable names. Each item cites exact lines through `cite.py`. Do not copy the matrix into the inventory.
4. Matrix: one row per inventory item: VERIFIED with executed check IDs, or NOT_APPLICABLE with a reviewed reason.
   Live-only outcomes stay out of the manifest: name them in `scope` as excluded (as `make_manifest.py` did for
   PRs 208/210) and list them as NOT_CHECKABLE on the board. An offline behaviour you cannot verify is a GAP finding:
   the helper then refuses the manifest (exit 4) before its gate runs, so keep that exit-4 envelope, run the unit's
   `gate.py` once directly, record its JSON as unaccepted evidence, and mark the unit GAP. Never mark a behaviour
   NOT_APPLICABLE to make a unit pass.
5. Behaviour verifier (`S:/q/eco/qa/u/<UNIT>/behavior.py`): checks for categories syntax, semantics and logic, plus
   security wherever the unit touches secrets, roles, money, spend or network, and business wherever it sets a price,
   a tier or a spend decision. Each check has a known-defect control that must fail. Each case runs within 120 seconds.
   Verifiers and gates print ASCII only to stdout and stderr (the helper decodes them as cp1252); details go to UTF-8
   log files.
6. Gate (`S:/q/eco/qa/u/<UNIT>/gate.py`, `ext` units): runs the unit's tests and existing verifiers from the register,
   keeps full logs under the unit folder, and prints only `{verdict, failed_check_ids}`. Never wrap an exit code
   blindly; compute the verdict from assertions, and count every skipped required test as a failed check
   `skip:<nodeid>` (a test whose tool 5.0 step 2 recorded as unavailable is NOT_CHECKABLE instead). Gates that run Postgres tests (ITS units, FMS-09, CH-7) set `ITSCOPE_PG_TEST_DSN` for their pytest
   child in-process, never printing it; the environment does not carry it. Build it as
   `C:/q/build-20261110/build-L1b-normalize-identity/run_pg_tests.py` does: `psycopg.conninfo.make_conninfo(host=
   "127.0.0.1", port=55473, user="postgres", password=<E:/q/itscope-token-pg/pw.txt stripped>, dbname="postgres",
   connect_timeout=10)`, and redact the password from captured output.
   `ic` units use the repository gate through the helper instead.
7. Reviews: write `reviews/accuracy.md`, `reviews/coverage.md` and `reviews/exclusions.md` as three separate passes,
   under the independence rule of section 1, then finalise the manifest.
8. Run the helper, every gate and every verifier with `C:/Users/PC/AppData/Local/Programs/Python/Python314/python.exe`
   (written `python` below); a gate or verifier that runs Scraper-app tests starts them with
   `S:/q/eco/venv-scraper/Scripts/python.exe`, and `services/crm_api` tests with the crm_api virtualenv of 5.0
   step 2. Output under `S:/q/eco/qa/runs/<UNIT>`, after confirming the worktree is clean:
   `python C:/Users/PC/.codex/skills/intelligence-chain-full-qa/scripts/run_full_qa.py run --repo <worktree> --mode <ic|external> --input <scope list> [--input prompts/execution/<contract>.md] [--gate-program <gate.py>] --source-evidence <manifest.json> --behavior-verifier <behavior.py> --category syntax --category semantics --category logic [--category security] [--category business] --output-root S:/q/eco/qa/runs/<UNIT>`
9. Verify the receipt independently: read `acceptance.json`, `behavior-controls.json` and the project packet; for an
   `ic` packet also run `run_disk_evidence_qa.py verify <output_dir>`. Exit 0 = PASS; 3 = verified gate failure;
   4 = invalid or incomplete evidence (fix the evidence, not the code); 5 = deferred for concurrency. Classify each run
   by the handoff disposition, not the exit code alone (with `--blocked-by-session` an `ext` gate failure still exits
   3). If the only concurrency reason is a `refs/**/*.lock` in the shared `.git`, retry once.
10. Classify every failed check: PRE_EXISTING (it fails the same way at the base commit, proved by running the same
    check in the base worktree of L2b/L3b, or by the base-run evidence already in `C:/q/build-20261110/receipts/`),
    INTRODUCED, or UNCLASSIFIED when no base evidence exists. A pre-existing failure still fails the unit; the board
    shows the class.
11. Record the unit on the board and, for any failure or gap, write `findings-handoff.json` for the fix lane: check
    IDs, path and line, exact quote, expected and observed behaviour, reproduction command, severity, PRE_EXISTING or
    INTRODUCED.

Severity: P1 = writes wrong data, spends calls or money outside its policy, leaks a secret, or changes production
behaviour while its switch is off; P2 = wrong behaviour in an edge case, or a named behaviour without a test that
would catch it; P3 = note.

### 5.2 Fix loop under the founder's QA cost cap

At most one fix round and one re-QA per unit. Codex does not fix code in this run. Claude fixes in a separate
session and returns a new commit; the execution controller makes a worktree at that commit (`S:/q/eco/<repo>-r1`)
and Codex re-runs that unit once there, with its own snapshot row. If the re-QA fails again,
stop for that unit, mark it ESCALATED and give the founder the findings and a recommendation. No open-ended loops,
no new Codex fan-out beyond this prompt's units without the founder's go.

### 5.3 Order and concurrency

- Wave 1 (the open PRs and the new code): ITS-01 to ITS-11, SP-01 to SP-03, SP-08, FN-01, FN-04 to FN-07, RK-01,
  RK-02, KP-01, MD-04, MD-05, CRM-01.
- Wave 2: FMS-01 to FMS-15. Wave 3: IC-01 to IC-20 (and IC-21 if found). Wave 4: every remaining unit of 4.2.
- Wave 5: CH-1 to CH-7, after the units they span. Wave 6: the consolidated verdict.
- Several Codex sessions may run different waves at once with this same prompt; the claim files keep them apart.
  Run at most two helper runs at a time on this PC: a helper run holds `S:/q/eco/qa/slots/1.lock` or `slots/2.lock`,
  and a long suite (`tests/intelligence_chain`, the Media360 daily tests) also holds `slots/long.lock`, each created
  exclusively and removed when done. `board.json` is rebuilt only by `board.py`, never edited by hand.
- Concurrency with other work: QA runs on frozen worktrees, so other sessions cannot change its bytes. If
  `live_sessions.json` shows a live session owning a unit's files on its own branch, run that unit with
  `--blocked-by-session <session and paths>` (findings only, exit 5) and note it.

### 5.4 Cross-repo units

The helper takes one `--repo`. For FMS-09, MD-03, CH-1, CH-5 and CH-7, run against the repo that holds the
consuming end; the other repo is a pinned dependency: the behaviour verifier asserts its HEAD SHA and the hashes of
every file it imports, and the board records the pair.

## 6. Speed and performance rules

- Generate each worktree's snapshot once for the manifests (section 5.0 step 3) and reuse it. The helper itself
  re-hashes the whole snapshot twice per run (about 47,000 files for Amazon-B2B), so budget that time per unit
  and do not add further full-tree hashing of your own.
- Build the kit once and reuse it for every unit; a unit adds only its scope list, inventory, verifier and gate.
- Keep behaviour checks targeted (120 seconds per case); put the long suites in the gate, not in the verifier.
- Use short paths (`S:/q/eco/qa/u/<UNIT>`), `pytest -p no:cacheprovider`, and `TEMP=S:/q/eco/tmp`.
- Do not rerun a whole repository's suite for a unit; run only the unit's register commands and what its
  inventory needs. The strict `ic` gate is the exception: it is run as the repository defines it.
- The PC sits near its memory limit: keep at most two helper runs in flight, close database connections, and kill
  only your own process trees (start long children in a Job Object so killing the parent ends the tree).

## 7. Guardrails and safety (mutation boundaries)

- Writes only under `S:/q/eco/qa` and `S:/q/eco/tmp`. The worktrees, the main checkout, `C:/q/icqa/costrule_full_qa`,
  the skill folder, the IC runtime store and every repo are read-only for this run.
- Never edit the reviewed source. Defect controls inject faults only into isolated copies or in-memory patches.
- No commits, pushes, merges, pull-request comments, runtime-task acceptance, DAG claims or progress-bar updates.
- No network. Do not try to bypass the sandbox's outbound block. Databases: only the two disposable clusters on
  127.0.0.1; never a Supabase, Railway or other remote DSN. No provider, Google, Drive, Railway, Netlify, Supabase or
  MCP calls. Migrations are applied only to the disposable clusters. On the Spine cluster run only
  `tests/spine_stage1/cluster.py --ensure`, never `--stop` or `--destroy`, and never drop a database you did not create.
- Never open credential stores or secret files (`~/.codex/auth.json`, `~/.claude*`, `~/.codex/config.toml`, `.env*`,
  `.secrets`, OAuth token files, browser profiles, the change-log workbook). The one exception is
  `E:/q/itscope-token-pg/pw.txt`, the disposable cluster's password, read in-process by a gate and never printed.
  Tracked `.env.example` templates: the unmodified `source_evidence.py` snapshot may read them to hash them (the
  bytes stay on this PC; only the sha256 is recorded). Codex itself never opens, prints, quotes or searches a
  `.env*` file, and untracked or ignored `.env*` files (for example `.env.local`) are never read at all.
  Name variables, never values. Evidence is scrubbed: a DSN, token or password found in any output is redacted
  before it is saved, and its presence is a P1 finding.
- Google Drive data never enters evidence. The disk-first guard, its ledger and its claims are never touched.
- Read boundary: read only what this prompt names (its paths, the repositories and worktrees with their `.git`
  folders, the skill, the two clusters, the Python, Node and PostgreSQL toolchains) and files that a unit's own code
  opens. Never list or open anything on `S:` outside `S:/q/eco`, and never touch `F:` (backups and a Google Drive
  index), `G:` (Google Drive) or `J:` (patient and HR data). A command that would cross this boundary is not run;
  record the check NOT_CHECKABLE with the reason.
- Read the verdict text, not just an exit code: a sandbox refusal can return exit 0 with a "Blocked" message.

## 8. Verification commands

- `git -C S:/q/eco/b2b rev-parse HEAD`, `git -C S:/q/eco/scraper rev-parse HEAD`, `git -C <worktree> status --porcelain`
- `python C:/Users/PC/.codex/skills/intelligence-chain-full-qa/scripts/source_evidence.py S:/q/eco/b2b > S:/q/eco/qa/snapshots/b2b.json` (and `scraper.json`; it prints about 7 MB)
- `python C:/Users/PC/.codex/skills/intelligence-chain-full-qa/scripts/run_full_qa.py run ...` (section 5.1 step 8)
- `python S:/q/eco/b2b/scripts/intelligence_chain/run_disk_evidence_qa.py verify <output_dir>` (ic packets)
- `python S:/q/eco/qa/kit/board.py --check` (every unit has a terminal status and a verified receipt or a reason)
- `C:/Users/PC/.local/pgsql/pgsql/bin/pg_isready -h 127.0.0.1 -p 55473`, and the same with the port recorded in
  `E:/q/fs-v2-pg/connection.json`

Prompt validation workflow: this prompt is the file
`C:/Users/PC/Projects/amazon-dropship-scoring/qa/eco-full-qa-20261110/CODEX_ECOSYSTEM_FULL_QA_PROMPT.md` (L6 feeds it on stdin). It was
checked with `python scripts/oneshot/validate_prompt_contract.py <prompt> --write-report` (reports under
`C:/Users/PC/Projects/amazon-dropship-scoring/qa/eco-full-qa-20261110/prompt-validation/`) and reviewed once by an independent Claude sanity
pass whose 18 findings are all applied. The record, with the expected sha256 of the prompt file in its section 8, is
`C:/Users/PC/Projects/amazon-dropship-scoring/qa/eco-full-qa-20261110/VALIDATION_NOTE.md`. The prompt-hash launch fact is checked by hashing
that prompt file and comparing the digest with that section 8; both files may be read for this. Codex completes the
validation in Wave 0 step 1 by recording accepted and rejected points in `PROMPT_ACCEPTANCE.md` before any unit.

## 9. Result packet (the only final output)

On disk, under `S:/q/eco/qa/`:
- `board.json` and `board.md`: one row per unit with status (ACCEPTED, AWAITING_INDEPENDENT_REVIEW,
  FAILED_PRE_EXISTING_ONLY, FAILED, GAP, INVALID_EVIDENCE, DEFERRED, ESCALATED, NOT_FOUND, NOT_RUN; a run stopped at
  launch marks every unit NOT_RUN with reason BLOCKED_LAUNCH), helper exit code, receipt
  path, acceptance hash, failed check IDs with their PRE_EXISTING / INTRODUCED / UNCLASSIFIED class, findings by
  severity, NOT_CHECKABLE items, snapshot SHA.
- `ECOSYSTEM_VERDICT.md` (at most 200 lines): what was verified per domain, what failed and why, the coverage map
  result, every NOT_CHECKABLE live behaviour with the go-live gate that covers it, and the limits of machine acceptance.
- `findings_handoff_all.json`: every open finding for the fix lane, ordered P1 first.
- Per unit: `u/<UNIT>/` (scope, inventory, verifier, gate, reviews, manifest) and `runs/<UNIT>/` (helper output).

Final chat message: at most 60 lines: the board totals, every P1 with its unit, the units not run and why, and the
paths above. Codex final QA decision on each unit is binding; this run accepts or rejects evidence, it does not
change code, commit or merge.
