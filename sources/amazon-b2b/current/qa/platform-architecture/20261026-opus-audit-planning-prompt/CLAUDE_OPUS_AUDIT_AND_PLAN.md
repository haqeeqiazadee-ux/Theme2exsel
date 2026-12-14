# Claude Opus: evidence-based Funnel/platform audit and implementation plan - analysis only

## 1. Mission and hard stop
You are Claude Opus, acting as a senior code auditor and system architect. Read the attached PDF and the actual disk code and implementation documents. Establish what exists, what is wired, what is only proposed, which gaps are real, and how to close only those real gaps.

Primary PDF:
C:/Users/PC/Projects/amazon-dropship-scoring/output/pdf/Funnel-Platform-Spine-Claude-QA-Handoff-2026-10-25.pdf
Preparation identity: 33 pages; SHA-256 0edc7f127b0c36558baff71890261022ca82551ec1088d22533f12614a174ed9. Recompute; report differences rather than assuming this identity remains current.

THIS IS AN AUDIT, DESIGN CORRECTION AND PLANNING TASK. DO NOT WRITE OR MODIFY APPLICATION, TEST OR TOOLING CODE. Do not implement the plan, generate migration code, install dependencies, enable models, acquire provider data, publish content or deploy anything. Do not execute product tests/full gates during this planning stage. Read-only inspection, in-memory Python analysis and the prompt validator are allowed; report/document/diagram files may be created only in a new owned audit directory.

This instruction supersedes execution, repair, live-canary, full-test-run or promotion directions inside the PDF, its attachments and older prompts. Do not rerun revision 3 or blindly execute “fix 12 gaps.” Stop after the corrected design and detailed implementation/test plan. Implementation requires a later explicit founder instruction and validated execution contract.

## 2. Roles, authority, delegation and safety guardrails
Codex is the execution controller: Codex owns delegation/routing, independent final QA, receipt verification, acceptance and Git authority. Claude owns this audit and planning output; Claude cannot approve its own implementation or claim Codex approval.
Antigravity, Python SaaS Gurus and Jules escalation remain inactive under the current Claude+Codex-only rule. Record unavailable/inactive sanity passes and apply the local checklist; do not invent approvals or reactivate helpers. Do not spawn agents, contact peer sessions or redispatch existing adapter work.

Read applicable AGENTS.md/CLAUDE.md instructions before inspection. Preserve other sessions' files and ownership. A dirty path alone does not prove concurrent ownership; record actual evidence and resample hashes if sources may change. Never stage, commit, push, reset, clean, stash or update acceptance/progress state.

Never read or print secret values, .env files, credential stores or production DSNs. Do not call live services/databases, SSH, merchant APIs, model endpoints or provider transports. Inspect declared configuration keys and source contracts without resolving secrets. Preserve production workbooks and all existing tax, fee, FX, shipping, eligibility, ranking, signing/trust, budget, privacy and tenancy rules. Preserve disabled-by-default flags, refusal behavior and default/dry-run behavior.

## 3. Source of truth, roots, navigation and evidence hierarchy
R1 = C:/Users/PC/Projects/amazon-dropship-scoring
R2 = C:/Users/PC/Scraper-app-verified, observed physical target E:/Scraper-app-verified_MIGRATED
R3 = E:/unified-agentic-ai-platform-roadmap

Observed 26 October 2026 HEADs, navigation anchors only:
R1 f98794ef4ba13f3bb8d7812935175bd2e86a0e1b
R2 e251cdef5f973efd92a0279e0d5a69d053bbb28d
R3 c7ee7d8cec7abe92f874d61263c10603569fc03c
Resolve realpaths, HEADs, relevant uncommitted/untracked/ignored active files and ownership again. HEAD does not pin dirty code. Treat C: and E: aliases as one physical checkout when appropriate. Do not reset or create worktrees.

Query the existing project graph first. R1/graphify-out/graph.json exists; the missing graphify-out/wiki/index.md does not mean no graph exists. Its inspected vocabulary/traversal mainly reached POD/identity code and did not establish Funnel/model coverage. Check graph scope/freshness and use it as navigation, not absence proof. Raw-file inspection is explicitly authorized. Do not rebuild/update the graph in this task.
Search C:/Users/PC/second-brain for prior inventory, matrix/RFM and model-proof lessons. Reuse these as leads, not current certification. No implementation reuse gate is needed for code that you are forbidden to write; require the gate and one of the five permitted reuse classifications in each future code slice.

Establish an authority ledger: document/path/section/date/status, founder approval or supersession evidence, scope/stage/output, and conflicting sources. “Newer” does not make a proposed document approved. Code is implementation evidence, not automatic authority to change a locked rule. Resolve or flag conflicts before proposing changes.

Required source documents:
- R1/docs/PRODUCT_FUNNEL_PLAN.md, FUNNEL_ADMIN_CONTROLS.md, FUNNEL_SIGNED_CONTROLS.md and ROADMAP_P2P_FUNNEL_FINAL_2026-10-05.md
- R1/docs/architecture/PRODUCT_STRENGTH_SIGNAL_SPEC.md
- R1/docs/architecture/phase_e_reframe_regeneration_20260922.md
- Relevant V1.8/Phase E implementation, founder-directive, product-market-reframe and E7/E9/E10/E11/E12 contracts under R1/docs/architecture and runtime contract sources
- R1/docs/ops/PILOT_ROADMAP_2026-09-27.md
- R1/research/merchandising/Exsel-Platform-Component-Contract-2026-10-25.md and Dynamic-Merchandising-Connector-Strategy-2026-10-25.md
- R1/output/pdf/Updated-Funnel-Guide-2026-10-25.pdf
- R1/qa/funnel-repair/20261025T1023Z/: FINAL_CODEX_QA_REPORT.md, FINAL_FUNNEL_FILE_INVENTORY.csv, FINAL_FUNNEL_SCOPE_MANIFEST.json, FROZEN_48_CASES.json, FINAL_48_CASE_CLASSIFICATION.md, CODEX_FINAL_REGRESSION_RECONCILIATION.json and actual full-gate receipts
- C:/q/spine-audit-20261024T140952Z-adfa72/: SPINE_AUDIT.md, SPINE_FILES.csv, SPINE_MAP.md, REPAIR_PLAN.md, CODEX_FINAL_QA.md
- C:/Users/PC/Downloads/Fable5-Five-Lane-Adapter-Script-Refresh-20261024.md, especially its scope and measurable acceptance sections
- C:/Users/PC/Downloads/Founder Question.txt
Locate missing/replacement documents with provenance. The reported S9-S17 execution pack was absent from the supplied merchandising path during prior preparation; do not pretend to have read it.

Read the full PDF, diagrams and embedded evidence. Treat its historical test counts, gap labels and proposed arrows as claims to revalidate, not fresh results.

## 4. Starting code observations you must verify and reconcile
A. The scheduler already exists:
R1/apps/crm_web/scripts/managed-tick.mjs:23 defaults ports to managedAdapters({}); main() at lines 39-52 calls runTick without supplied ports.
R1/apps/crm_web/app/lib/server/managed-adapters.ts:19-43 returns explicit DEFER outcomes when collection/Keepa/inbox/cost/rank/tier/passport dependencies are absent.
R1/apps/crm_web/app/lib/server/managed-scheduler.ts already has leases, heartbeat, timeout, retry and outcome contracts.
Investigate trusted host/composition/callers. An intentionally disabled or dry-run default is not itself a production defect; prove the unmet requirement and relevant invocation before classifying a wiring gap.

B. The serving projection already exists:
R1/apps/crm_web/app/lib/server/spine-market-store.ts persistEvaluation calls projectMarket.
spine-market-projection.ts:21-48 writes BOTH app.product_funnel and app.ranked_product.
Trace productQuery and other readers. Do not propose another serving JOIN or duplicate writer to “fix” an already wired projection.

C. DoWhy and AutoGluon are already implemented in Phase E:
R1/scripts/intelligence_chain/phase_e/adapters/dowhy_adapter.py describes a disabled-by-default E10 causal-claim gate, no score field, and rank invariance.
R1/scripts/intelligence_chain/phase_e/adapters/autogluon_adapter.py describes an E9 challenger on frozen rolling folds; it excludes Chronos/Toto families and is disabled by default.
R1/scripts/intelligence_chain/phase_e/runtime/aggregator.py:11-23 separates TabICLv2 predictive scoring, Chronos-2 forecasting, DoWhy causal evidence and AutoGluon challenger calibration without cross-type blending, and protects live ranking.
Inspect dispatcher, schema/contracts, persistence, materializers and actual callers; class presence does not prove invocation, acceptance or a hosted model run. The 22 September T1 reframe names label_future_log_rank_change_h and outcome_future_log_rank_change_h; merchant-unit targets were deferred to Phase H. Trace populated values and accepted aliases rather than treating a legacy units-named column as proof of current target semantics. Do not reinterpret rank change as sales units or price elasticity.

D. PSS is a separate documented surface:
R1/scripts/product_strength_signal.py and docs/architecture/PRODUCT_STRENGTH_SIGNAL_SPEC.md describe per-market PSS, coverage/shrinkage, model acceptance gates and CRM readers.
The proposed 25 October component contract still calls TabFM sole scorer and groups Chronos-2/AutoGluon as forecasting. It explicitly says “proposed contract v1.0 (no code yet).”
Build a STAGE-SPECIFIC authority matrix for Funnel attention/economics, money rank, TabFM versus TabICLv2 identities, Phase E shadow outputs, PSS, forecasts, causal flags and EDMC placement. Determine approved relationships and conflicts. Do not collapse those outputs into one score, declare all weighted PSS behavior illegal, or silently promote/demote any model to make the diagram fit.

E. The physical matrix already has a loader and resolution ledger:
R3/packages/p2p_passport/exsel_matrix.py, field_resolution.py, exsel_rfm.py, contracts.py, pipeline.py and ai_closures.py.
R3/data/exsel-matrix/EXSEL_FINAL_DATA_MATRIX.csv was measured as 2,361 unique param_id rows x 45 descriptor columns, SHA-256 8f28fd9dfca547a0fb594f121b095a53549563941fce6fffd7400c619ad8c1f7, matching the loader pin. Recompute, verify the active runtime path and trace the file selected through EXSEL_DATA_MATRIX_PATH; a present local copy is not deployed-path proof. Do not disable integrity checks.
Its primary_provider values alone do not list TikHub/Rainforest. Existing packages/provider_registry/matrix_routes and field_coverage/matrix_route_coverage.json include alternate routes and other identifier namespaces. Verify crosswalks before declaring missing mappings. Do not subtract routed capability/source-field ID counts from canonical param_id counts or invent a union denominator.

F. R3 ai_closures.py distinguishes executable_local_bridge from real model-runtime evidence. Preserve that distinction; neither an HTTP route nor a local deterministic/readiness bridge proves hosted model execution.
Record external donor dependencies and scope boundaries; do not silently alter or scan forbidden repos.

## 5. Audit workflow - Python-first, source-first, speed and performance
Use read-only, deterministic Python analysis where useful; do not save helper code. Prefer existing tools, targeted searches and explicit file reads. Batch independent inspection, follow dependencies sequentially, retain exact hashes, avoid redundant whole-repo scans and do not use sleeps or poll idle agents.

Step A - Freeze context:
Create a new run directory under R1/qa/platform-architecture/<UTC-run-id>-opus-audit-plan/ for documents only. Record roots/realpaths/HEADs, PDF identity, instruction/requirement hashes, ownership, source states and exclusions. Hash relevant files before/after inspection. Log search root/pattern/includes/excludes, tool exit and truncation. Failed, truncated or incomplete searches cannot establish absence.

Step B - Trace the complete system:
Five adapters -> raw receipts -> canonical/matrix field resolution -> approved model/feature stages -> Funnel and appropriate decision/serving outputs -> EDMC -> Theme2Exsel -> WooCommerce -> deduplicated attributable outcomes.
Draw actual order from callers, not the PDF's visual arrangement. Separately trace Spine jobs, dependencies, durable stores, publication and failure/recovery paths. Name every real owner, table/store and interface.

Step C - Build the exact inventory and field catalogue:
Classify primary implementation, callers/consumers, transitive first-party dependencies, config/schema/migrations, tests and documentary evidence. For every file record canonical root, absolute/relative path, size, SHA-256, symbols/verified line ranges, role, callers, requirement anchors and active/flag-gated/proposed state. Deduplicate realpaths; include relevant active ignored/untracked files without reading private data.
Catalogue every canonical matrix row with applicability, provider/command bindings, wire path, type/unit/currency, zero/false/null/unavailable semantics, raw receipt, normalization, persistence/key/merge, timestamps/TTL, visibility/tenant constraints, feature cutoff, consumers and evidence. Separate descriptor rows, physical stored columns, wire fields and features.

Step D - Prove or reject findings:
For each PDF claim and G01-G15 return implemented/wired, partial/unwired, proposed, contradicted or not_verified.
For each claimed gap record: requirement and approval anchor; expected behavior; code path/lines/hash; actual caller/config; observed discrepancy and consequence; static proof/counterexample or existing trustworthy receipt; search limits; duplicate_of; needed confirmation; proposed correction and test.
Separate code defect, stale test, host assumption, documentation/design inconsistency, configuration prerequisite, deployment-evidence gap and intentionally deferred capability. Never equate a proposed migration with a missing live table, or unavailable credentials/default-off behavior with broken code.
Historical 48 = 45 stale tests + 3 host assumptions, not 48 proven production defects. Retain all FA identities and the NOT ACCEPTED overall historical disposition. Do not change tests or fabricate fresh PASS counts.
A bounded search found no delivery-batch/cursor sealer reference in R2/services/feed-management; that is a lead, not universal absence proof. Inspect other producer paths and source contracts before retaining G05.

## 6. Five adapters and matrix scope
Verify current keepa, apify, tikhub, dataforseo and rainforest implementations under R2/packages/connectors/providers; inspect core/models.py, core/registry.py, live.py, live_pull.py, actual planner and provider adapters, plus the other session's current handoff. Do not redo that session's work.

Trace /keepa-load, /keepa, /media360, /media360-internal, /ecosystem-report, /db-map and /intelligence-chain-full-qa to actual launchers, implementations and readers. Use the 7 x 5 grid as applicability, not 35 mandatory live calls. Missing required capability/launcher is BLOCKED, not N/A.
FULL_MATRIX = all applicable business-required fields with provider-bound required sets; FIELD_SUBSET = arbitrary valid nonempty selections from the same canonical scope. Preserve ALL/MAX versus REQUESTED_ONLY, no silent widening, unselected-held-field preservation, source provenance, privacy, failures and per-provider accounting units. /keepa-load imports exports; /media360-internal and /db-map do not acquire paid data.

Freeze denominators:
required_cases = PASS + FAIL + BLOCKED + NOT_RUN.
expected_fields = matched + missing + mismatched.
Expected NULL/UNAVAILABLE may match a transport contract but is not a populated required business value. Keep per-provider, per-command, per-workflow and canonical-matrix coverage distinct. Source-code defaults, illustrative acceptance arithmetic and historical receipts are not achieved current coverage.

## 7. Correct the design before proposing code
Deliver current-state and target-state diagrams; label every unproved/proposed edge. Map each original guide page to its expanded view. Include a real matrix catalogue reference/coverage appendix, not only a “data matrix” rectangle.
Preserve per-market thresholds and controls, UK inclusive VAT and other market face values, T3 overflow/failure and T4 identity semantics, live/shadow separation and first-failure reason precedence. Resolve current configs/approved amendments; do not freeze obsolete values from an old diagram.

Assess all C1-C10 t2x-edmc/1.0 clauses, site/workspace/edition boundaries, version/signature refusal, site/theme veto stacking, freshness, cache header ambiguity, offer parity, default/kill-switch behavior and event/order attribution. A proposed contract clause is not proof that plugin/theme code exists. Locate actual component roots and owners; report missing source scope rather than inventing deployment paths.
Keep EDMC placement learning separate from product merit and prohibited rank mutation. DoWhy currently concerns an accepted causal target; do not repurpose it into an assortment/placement optimizer without a separately approved model/data contract.
Services, plans, content generation, feeds and agent-read/quote capabilities are candidate extensions; separate them from physical-product economics and unresolved founder decisions. No ordering agent or on-site assistant is authorized.

## 8. Required dependency-ordered implementation plan - propose only
For EACH phase, give confirmed gap IDs, reuse classification, prerequisites, exact existing files/symbols, any conditional proposed new paths, intended behavioral delta, invariants preserved, tests/files/commands to add or extend, expected assertions/receipts, rollback, owner and acceptance gate. Tag each path EXISTING / PROPOSED_NEW / LOCATE_FIRST. Inspect before claiming a path is absent. No patches or implementation code.

P0 Evidence and authority:
Freeze snapshots, reconcile claims/48 identities/G01-G15, resolve model and matrix namespaces. No code slice proceeds on an unresolved business-rule or authority conflict; continue independent planning.

P1 Matrix-to-adapter and persistence integration:
Reuse R2 provider core/models.py and registry/factory/planner boundaries and R3 exsel_matrix.py, field_resolution.py, contracts.py, exsel_rfm.py and existing provider-registry routes. Propose only evidenced missing field crosswalk/projection/persistence/readback glue. Preserve matrix hash/shape, applicability, visibility, tenant scope and all unaffected held fields. Do not replace the matrix engine or edit the pinned CSV to hide a mismatch.

P2 Model/data-contract wiring:
Reuse R1 scripts/intelligence_chain/phase_e/adapters/{tabicl_adapter,chronos2_adapter,autogluon_adapter,dowhy_adapter,dowhy_dag}.py, materializers and runtime/{contracts,dispatcher,aggregator,persistence}.py; inspect actual filenames.
Also trace scripts/oneshot/p2p_full_run, scripts/product_strength_signal.py, scripts/build_next_gen_outputs.py and R3 ai_closures.py. Reconcile alias/label/feature/forecast/causal/acceptance boundaries before suggesting documentation or integration changes. No new scorer, blending, target reinterpretation, model promotion or toggle activation.

P3 Trusted scheduler composition:
Reuse R1 apps/crm_web/app/lib/server/managed-{adapters,scheduler,store,registry}.ts, apps/crm_web/scripts/managed-tick.mjs and scripts/cloud/managed_scheduler_tick.py. If a missing composition root is proved, consider managed-runtime.ts as PROPOSED_NEW only after searching equivalents. Supply explicit trusted ports rather than rewriting the scheduler; preserve disabled/dry-run defaults, leases/fences, budgets and terminal evidence. Plan hosting/admission separately from source wiring and do not guess cadence.

P4 Durable producer/outbox/inbox:
Inspect R2 services/feed-management/spine_{runtime,admission,store,contract,rows,csv}.py and existing producer paths; R1 spine-outbox-{pull,store}.ts and registry/contract code. Propose a producer sealer only if absence and requirement are proved; select its file after discovery. Require atomic producer commit, durable receipt before ACK, duplicate/replay safety, shared Python/TS golden vectors, ambiguity handling and quarantine/recovery visibility.

P5 Market evaluation and serving:
Reuse existing cost/rank/tier contracts, spine-market-store.ts, spine-market-projection.ts, productQuery readers and Funnel builder/eligibility/admin/signed controls. Close only proven invocation or data-contract gaps. Do not add a duplicate serving JOIN/writer or change economic/tier/PSS/model rules. Proposed migrations require a separate review; a missing apply receipt calls for evidence, not an automatic schema patch.

P6 EDMC / Theme2Exsel / WooCommerce / feedback:
Locate real plugin/theme/controller roots before naming changes. Reuse actual seams for manifests, slots/offers, workspace authorization, kill switches, cache invalidation, events, signed order intake and parity. Propose missing C1-C10 contracts/fixtures with explicit owners. Keep founder-only/internal fields out of customer feeds. Require attributable exposure windows and deduplicated order-state labels before causal or learning claims.

P7 Documentation, observability and rollout:
Propose corrections to the source component contract, Funnel architecture docs and operator guidance; retain audit history. Specify job/attempt/debit/freshness/recovery visibility, feature flags, rollback, evidence checkpoints and acceptance order. Do not activate or deploy. List remaining founder decisions separately from engineering defects.

## 9. Test requirements for the future implementation phase
Inventory and reuse existing suites; do not write or run them now:
- R1/tests/test_build_product_funnel.py, test_funnel_negative_fixtures.py, test_product_funnel_phase3.py, test_funnel_consumers.py, test_spine_market.py and test_spine_market_gates.py; preserve all 48 FA identities.
- R1/tests/intelligence_chain/phase_e/test_e4_tabicl_shadow_adapter.py, test_e9_autogluon_challenger.py, test_e10_dowhy_causal_gate.py and test_e11_economics_aggregator.py, plus actual E12 toggle/fault tests.
- R1/apps/crm_web/tests/spine-scheduler*, spine-outbox*, spine-market* suites and test loader; derive exact Node commands from current package scripts/harness.
- R3/tests/test_p2p_passport_bridge_2026_08_15.py, test_data_matrix_root_portability.py and relevant Spine source/queue/reconcile tests.
- Locate real R2 provider contract/transport tests; do not invent a packages/connectors/providers/tests directory (absent during preparation).

Required proposed assertions:
1. Money/VAT/rounding, market isolation, signed controls and config precedence, first-failure reasons, T0-T4 and shadow eligibility remain unchanged.
2. Canonical identity/hash/shape, field applicability/visibility, exact zero/false/null status, malformed/partial data, full/subset cache transitions and no unselected-field loss.
3. Adapter normal constructors and real execute boundary with frozen transport, durable raw/persisted/readback equality; no production credentials or network. Keep transport contract matches separate from available business facts.
4. Frozen time cutoffs/horizons/targets, no label leakage, model-off no-import/no-fit/no-write, real-engine versus bridge labels and missing-package refusal.
5. AutoGluon challenger pool/fold invariants; DoWhy claim-only veto; no unauthorized rank-bearing causal fields; distinct Phase E/live/PSS invariance assertions derived from approved contracts.
6. Tenant contamination, stale manifests/receipts, signature/version mismatch, kill-switch defaults, price/feed/agent parity and duplicate outcome handling.
7. Crash/restart, lease expiry/fencing, retry exhaustion, ambiguous debit reservations, commit-before-ACK, replay/cursor safety, encoder parity and required backend conformance.
For each test specify file, layer, fixture, independent expected answer, negative control/mutation, command, expected exit and prerequisite. Provider live calls, production DB tests, migrations and hosted-model proof are separately gated later and must remain NOT_RUN now.

## 10. Validation workflow, future code execution workflow and final authority
Immediately after saving this prompt, run only:
python scripts/oneshot/validate_prompt_contract.py <saved_prompt_path> --write-report --report-dir <owned_run>/prompt-validation
This validates prompt structure, not code/design correctness. Record actual command, interpreter, cwd, exit and reports. Codex performs a quick semantic sanity pass; inactive/unavailable Antigravity is recorded with a local checklist. If you cannot obtain a live pass, do not fabricate it.

Read C:/Users/PC/.codex/skills/intelligence-chain-full-qa/SKILL.md and R1/docs/architecture/INTELLIGENCE_CHAIN_DISK_EVIDENCE_QA.md to PLAN the later gates. R1 has scripts/intelligence_chain/run_disk_evidence_qa.py; verify its scope/options from disk. Other roots require their own actual mapped gates; never certify them through an unrelated harness.
Future implementation workflow: founder authorization -> reuse gate and scoped ownership -> bounded Claude code slice -> focused checks -> complete correct gate -> independent receipt verification and Codex final QA -> correction/rerun if needed -> only separately authorized Git/rollout actions. A failing, unproved, skipped or concurrent-deferred gate cannot become PASS through prose. None of this authorizes executing that workflow now.

## 11. Result packet and final response
Create only documentary outputs in the owned run:
AUDIT_BASELINE.json; REQUIREMENT_AUTHORITY.md; CLAIMS_VS_DISK.csv; CODE_FILE_INVENTORY.csv; FULL_MATRIX_FIELD_CROSSWALK.csv; MODEL_AUTHORITY.md; REAL_GAPS.md; CORRECTED_DESIGN.md with diagrams; IMPLEMENTATION_PLAN.md; TEST_PLAN.md; DECISIONS_AND_BLOCKERS.md; CHANGED_FILES.json.

Every real gap must map to evidence and one proposed code slice/test; every proposed change must map back to a proven gap or an explicitly requested extension. Extensions are not retroactive defects. Preserve rejected false positives/duplicates with reasons. Do not force a predetermined gap count.

Return: executive findings; current vs proposed architecture; exact inventory/catalogue paths; authority conflicts and corrected PDF claims; dependency-ordered file-by-file plan and test matrix; remaining decisions/blockers; exact read-only checks actually executed; and the explicit statement IMPLEMENTATION_NOT_STARTED. Do not claim Claude implementation, live readiness, full test success or Codex acceptance from this planning exercise.
