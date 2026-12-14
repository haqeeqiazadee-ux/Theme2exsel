> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Log

> Append-only. One line per operation, suffixed with the writing agent `(claude|codex|founder)`.
> Parse with: `grep "^## \[" log.md | tail -5`. SHARED by Claude + Codex.

## [2026-06-24] build | Second brain scaffolded (Karpathy LLM-Wiki pattern + Reimer loop) (claude)
## [2026-06-24] ingest | karpathy-llm-wiki → [[karpathy-llm-wiki]], [[llm-maintained-wiki]] (claude)
## [2026-06-24] ingest | reimer-self-correcting-loop → [[reimer-self-correcting-loop]], [[self-correcting-loop]] (claude)
## [2026-06-24] lesson | 0001 injection point = global config, not project CLAUDE.md (claude)
## [2026-06-24] wire | shared-brain: Codex global AGENTS.md pointer + agent provenance (claude)
## [2026-06-24] proof | Codex wrote 0002 to shared brain -> [[0002-shared-brain-codex-write-proof]] (codex)
## [2026-06-24] optimize | Claude + Codex-only loop, validation matrix, and pre-code reuse gate -> [[claude-codex-shared-brain-operating-strategy]], [[0003-pre-code-reuse-gate]] (codex)
## [2026-06-25] guard | Antigravity guarded inbox bridge -> [[0004-antigravity-guarded-inbox]] (codex)
## [2026-06-25] guard | Antigravity drift guardrails tightened -> [[0005-antigravity-drift-guardrails]] (codex)
## [2026-06-25] lesson | all-layer rat prompt upgraded for full SaaS delta + delink truth -> [[0006-all-layer-rat-full-saas-delta]] (codex)
## [2026-06-25] run | all-layer rat run executed -> [[0007-all-layer-rat-run-2026-06-25]] (codex)
## [2026-06-25] lesson | all-layer rat verdict remained DRIFTED after generation -> [[0008-all-layer-rat-drift-verdict]] (codex)
## [2026-06-25] lesson | recursive rat pass 1 separates runtime blockers from structural graph findings -> [[0009-rat-counter-runtime-vs-structural]] (codex)
## [2026-06-25] lesson | universal deliverable blocker resolved by explicit supersession proof -> [[0010-universal-deliverable-supersession-proof]] (codex)
## [2026-06-26] lesson | blocker bankruptcy run uses one canonical ledger and patches discovery rules -> [[0011-blocker-bankruptcy-ledger-loop]] (codex)
## [2026-06-26] freeze | yousell-admin latest known state + anatomy visual prompt -> [[0012-yousell-admin-latest-freeze-point]] (codex)
## [2026-06-26] lesson | Obsidian-backed 3D anatomy visuals use matrix-first Three.js output plus Canvas navigation -> [[0013-obsidian-3d-human-anatomy-map]] (codex)
## [2026-06-26] lesson | rat-run anatomy coverage loop maps row-level known elements into the 3D diagram -> [[0014-rat-run-anatomy-coverage-loop]] (codex)
## [2026-06-26] lesson | advanced granular anatomy atlas becomes active Obsidian dashboard; older maps archive-only -> [[0015-advanced-granular-anatomy-dashboard]] (codex)
## [2026-06-26] lesson | implementation-state graph inventory metrics must not be read as SaaS completion -> [[0016-implementation-metric-scope-boundary]] (codex)
## [2026-06-26] lesson | full final recursive loop prompt adds manual probe, budget, and anatomy-priority controls -> [[0017-full-final-recursive-loop-prompt]] (codex)
## [2026-06-26] lesson | founder final message pins Exsel.ai as Compound iPaaS with ecommerce first -> [[0018-founder-final-compound-ipaas-direction]] (codex)
## [2026-06-26] lesson | completion roadmap makes every daemon and component self-learning before clean-pass claims -> [[0019-self-learning-compound-ipaas-completion-roadmap]] (codex)
## [2026-06-26] lesson | completion roadmap V2 becomes reuse-first dynamic DAG after founder and Claude critique -> [[0020-self-learning-compound-ipaas-completion-roadmap-v2]] (codex)
## [2026-06-26] lesson | completion roadmap V3 adds audit-accounted no-recode gate plus full E2E self-learning loop -> [[0021-audit-accounted-completion-roadmap-v3]] (codex)
## [2026-06-26] lesson | completion roadmap V4 becomes build-and-prove clean-pass execution contract -> [[0022-build-and-prove-clean-pass-v4]] (codex)
## [2026-06-26] lesson | completion roadmap V5 adds mandatory multi-Claude agents plus Antigravity Obsidian scribe lane -> [[0023-multi-claude-antigravity-obsidian-scribe-v5]] (codex)
## [2026-06-26] lesson | V5 prelaunch roster assigns simultaneous loops and agent teams before execution -> [[0024-v5-simultaneous-loop-roster]] (codex)
## [2026-06-26] lesson | V5.1 adds Obsidian heartbeat, drift repair, degraded scribe fallback, and token hard gate -> [[0025-v5-1-obsidian-heartbeat-token-gate]] (codex)
## [2026-06-26] lesson | clean-slate validation fixes warning causes at source before Claude certificate -> [[0026-clean-slate-validation-hygiene]] (codex)
## [2026-06-26] lesson | V5.2 lets Claude continue through a bounded async Codex QA queue -> [[0027-async-codex-qa-queue]] (codex)
## [2026-06-26] lesson | V5.3 locks Exsel execution to mandatory sources and gap-only improvement work -> [[0028-v5-3-source-locked-gap-only]] (codex)
## [2026-06-26] lesson | V5.4 state-seeds every Exsel loop from current matrix, code, Graphify, and Obsidian evidence -> [[0029-v5-4-state-seeded-loop-roster]] (codex)
## [2026-06-27] lesson | provider live reads do not equal production live-input readiness -> [[0030-live-provider-reads-are-not-production-live-input-readiness]] (codex)
## [2026-06-27] lesson | Exsel simulator VA/device seed stays isolated from production readiness -> [[0031-exsel-simulator-va-device-seed-boundary]] (codex)
## [2026-06-27] lesson | V5.4 L00 launches execution control plane before product code -> [[0032-v5-4-l00-control-plane-launch]] (codex)
## [2026-06-27] lesson | V5.4 L01 accepts evidence truth and no-recode gate before W1 -> [[0033-v5-4-l01-evidence-truth-no-recode-gate]] (codex)
## [2026-06-27] lesson | V5.4 L10 proves local migration readiness without live-apply claims -> [[0034-v5-4-l10-migration-readiness-dry-run-gate]] (codex)
## [2026-06-27] lesson | V5.4 L11 proves prescriptive served path locally without live-readiness claims -> [[0035-v5-4-l11-prescriptive-served-path-local-proof]] (codex)
## [2026-06-27] lesson | V5.4 L12 proves forecast safety locally before daemon fan-out -> [[0036-v5-4-l12-forecast-safety-local-proof]] (codex)
## [2026-06-27] lesson | V5.4 W2 releases L20-L22 only to reuse and file-lock gates -> [[0037-v5-4-w2-primary-daemon-release-gate]] (codex)
## [2026-06-27] lesson | V5.4 L20 proves TikTok daemon as local client-output template -> [[0038-v5-4-l20-tiktok-daemon-template-local-proof]] (codex)
2026-06-27T13:45:00Z (codex) Added lesson 0039 for Exsel V5.4 L21 Amazon/Keepa daemon package local proof; project commit a2113571c accepted and pushed.
2026-06-27T13:59:00Z (codex) Added lesson 0040 for Exsel V5.4 L22 Shopify/POD/Pinterest daemon package local proof; project commit 66a5e7718 accepted and pushed.
2026-06-27T14:16:00Z (codex) Added lesson 0041 for Exsel V5.4 L23 supplier/ads/fulfillment support local proof; project commit 3ed5f4089 accepted and pushed.
2026-06-27T14:31:00Z (codex) Added lesson 0042 for Exsel V5.4 L30 agent-orphan triage local proof; project commit f4e3c415 accepted and pushed.
2026-06-27T14:42:00Z (codex) Added lesson 0043 for Exsel V5.4 L31 engine/predictive consumer local proof; project commit 1de39f2a accepted and pushed.
2026-06-27T14:53:00Z (codex) Added lesson 0044 for Exsel V5.4 L32 redundant/historical/delink local proof; project commit 314da0ef accepted and pushed.
2026-06-27T15:20:00Z (codex) Added lesson 0045 for Exsel V5.4 L40 daemon self-learning tier local proof; project commit 9a233697 accepted and pushed.
2026-06-27T15:34:00Z (codex) Added lesson 0046 for Exsel V5.4 L41 continuous-learning promotion local proof; project commit dc680a4f accepted and pushed.
2026-06-27T15:42:00Z (codex) Added lesson 0047 for Exsel V5.4 L42 tenant-safe memory/RFM/AI-RAG local proof; project commit c1ede124 accepted and pushed.
2026-06-27T15:49:00Z (codex) Added lesson 0048 for Exsel V5.4 L00 progressed control-plane acceptance; project commit 2bb7e8f5 accepted and pushed.
2026-06-27T16:05:00Z (codex) Added lesson 0049 for Exsel V5.4 L02 guarded Obsidian scribe sidecar; project commit 2f0bbe75 accepted and pushed.
2026-06-27T16:23:00Z (codex) Added lesson 0050 for Exsel V5.4 L50 data matrix/RFM meet-point local proof; project commit d84dfdfe accepted and pushed.
2026-06-27T16:45:00Z (codex) Added lesson 0051 for Exsel V5.4 L51 provider scraper adapter local read proof; project commit afe67ff6 accepted and pushed.
2026-06-27T16:58:00Z (codex) Added lesson 0052 for Exsel V5.4 L52 UI output/API/browser local proof; project commit bebd497e accepted and pushed.
2026-06-27T17:15:00Z (codex) Added lesson 0053 for Exsel V5.4 L60 security tenant secret supply-chain local proof; project commit 21fe252b accepted and pushed.
2026-06-27T17:30:00Z (codex) Added lesson 0054 for Exsel V5.4 L61 graph/RAT/anatomy/Obsidian refresh local proof; project commit bb0372bf accepted and pushed.
2026-06-27T17:39:00Z (codex) Added lesson 0055 for Exsel V5.4 L62 full ecommerce E2E local proof; project commit b1707543 accepted and pushed.
2026-06-27T17:52:00Z (codex) Added lesson 0056 for Exsel V5.4 L63 CLEAN_PASS_100 local-zeroable certificate; project commit 5995f180 accepted and pushed.
2026-06-27T18:35:27Z (codex) Added lesson 0057 for Exsel last known fully done state freeze; project commit 5995f180 is the frozen implementation state.
2026-06-27T20:48:12Z (codex) Added lesson 0058 for the Product-to-Profit client dashboard daemon-agnostic OutputPackage bridge; focused proof passed, repo-wide tsc is blocked by unrelated Mastra test typing.
2026-06-27T20:53:56Z (codex) Added lesson 0059 for tenant-safe RFM signal read filtering in composite-summary; focused proof passed, repo-wide tsc remains blocked by unrelated Mastra test typing.
2026-06-27T21:01:10Z (codex) Added lesson 0060 for closing the Mastra ToolExecutionContext.observe TypeScript blocker; repo-wide tsc and focused 71-test regression now pass.
2026-06-27T21:05:20Z (codex) Added lesson 0061 for the tenant-safe causal promotion gate in the persistent continuous-learning store; focused 132-test proof and repo-wide tsc pass.
2026-06-27T21:16:00Z (codex) Added lesson 0062 for AI-RAG context packet tenant-scope gating; focused 340-test proof and repo-wide tsc pass.
2026-06-27T21:25:30Z (codex) Added lesson 0063 for the OutputPackage adapter registry gate; focused 33-test proof and repo-wide tsc pass.
2026-06-27T21:37:15Z (codex) Added lesson 0064 for Product Passport forecast provenance; focused 57-test proof and repo-wide tsc pass.
2026-06-27T21:47:05Z (codex) Added lesson 0065 for Compound iPaaS usage simulator parameters; focused 11-test proof and repo-wide tsc pass.
2026-06-27T21:33:54Z (codex) Added lesson 0066 for exposing admin workflow oracle receipts on the legacy workflow API; focused 10-test proof and repo-wide tsc pass.
2026-06-27T21:39:23Z (codex) Added lesson 0067 for stored RFM signal coverage metadata in Product Passport RFM summary; focused 40-test proof and repo-wide tsc pass.
2026-06-27T21:43:04Z (codex) Added lesson 0068 for continuous-learning confirmed-trajectory training readiness; focused 138-test proof and repo-wide tsc pass.
2026-06-27T21:50:10Z (codex) Added lesson 0069 for client dashboard RFM coverage and forecast provenance visibility; focused 10-test proof and repo-wide tsc pass.
2026-06-27T21:54:12Z (codex) Added lesson 0070 for explicit AI-RAG confidence gate receipts; focused 163-test proof and repo-wide tsc pass.
2026-06-27T22:02:10Z (codex) Added lesson 0071 for admin cockpit simulator Compound iPaaS scope visibility; focused 25-test proof and repo-wide tsc pass.
2026-06-27T22:05:20Z (codex) Added lesson 0072 for predictive router receipts on the admin forecasting API; focused 46-test proof and repo-wide tsc pass.
2026-06-27T22:09:12Z (codex) Added lesson 0073 for 11/11 daemon self-learning receipts in the admin registry; focused daemon registry proof and repo-wide tsc pass.
2026-06-27T22:18:30Z (codex) Added lesson 0074 for tracked final data matrix coverage in the admin cockpit; focused 17-test proof and repo-wide tsc pass.
2026-06-27T22:29:30Z (codex) Added lesson 0075 for admin cockpit OutputPackage adapter coverage and the pod-to-pod-daemon alias correction; focused 25-test proof and repo-wide tsc pass.
2026-06-27T22:39:00Z (codex) Added lesson 0076 for disk-backed backend contract coverage receipts in the admin cockpit QA tab; focused 19-test proof and repo-wide tsc pass.
2026-06-28T07:44:00Z (codex) Added lesson 0077 for refreshing the Compound iPaaS audit prompt and packet with 17 ledger-backed latest-state gates; prompt validator, Claude sanity, and packet validator passed.
2026-06-28T07:52:00Z (codex) Added lesson 0078 for the admin cockpit audit-packet latest-state receipt; focused cockpit proof, broad regression, eslint, tsc, diff check, and packet validator passed.
2026-06-28T08:18:00Z (codex) Added lesson 0079 for narrowing the self-learning Compound iPaaS completion prompt to the V6 current-state 13-gap finish-only queue; prompt validator and Claude final validation passed.
2026-06-28T08:31:00Z (codex) Added lesson 0080 for reactivating Antigravity as the concurrent Obsidian graph scribe in V6 while preserving Codex+Claude+Python product execution and reuse-first guardrails.
2026-06-28T09:20:27Z (codex) Added lesson 0081 for Scraper-app proof rollout timebox checkpoints after restoring the actor proof ledger to the clean 5,000-actor checkpoint and adding a max-runtime runner guard.
2026-06-28T10:36:00Z (codex) Added lesson 0082 for V6 P6/L63 local-zeroable clean pass gate compatibility: fix proof-gate schema drift, not proven product code, and preserve external HITL boundaries.
2026-06-28T10:52:00Z (codex) Added lesson 0083 for narrowing the Exsel prompt to V6.1 live-production activation with LIVE-001..LIVE-005 gates and clean Claude validation.
2026-06-28T11:26:37Z (codex) Added lesson 0084 for deep per-task Claude validation of the V6.1 live-production prompt; prompt validator passed 187/187 and Claude rollup passed 6/6 with no blockers or non-blocking findings.
2026-06-28T12:08:00Z (codex) Added lesson 0085 for the V6.1 safe LP0 execution boundary: non-mutating probes and simulator seed dry-run passed, but mutating live gates remain founder/HITL controlled.
2026-06-28T12:31:28Z (codex) Added lesson 0086 for upgrading the Exsel prompt to V6.2 live-read platform triggering across Railway, Redis/Upstash, Qdrant, VA infrastructure, engines, and AI layers while preserving no-mutation boundaries.
2026-06-28T15:47:42Z (codex) Added lesson 0087 for upgrading the Exsel prompt to V6.3 live read/write production activation with LIVE-006 manifests for scoped mutations, PayPal/Stripe payment activation, and cutover proof.
2026-06-28T18:44:00Z (codex) Added lesson 0088 for V6.4 app-side Stripe live read/write activation: app wiring passed, real Stripe live write returned provider-blocked because live charges are not enabled, and no raw secrets were stored.
2026-06-28T20:37:00Z (codex) Added lesson 0089 for the founder commercial three-unit packaging direction: Compound iPaaS, Predictive AI, and Prescriptive AI stay distinct; Product-to-Profit remains prompt/manual-use OutputPackage oriented unless founder reactivates content creation.
2026-06-29T11:16:00Z (codex) Added lesson 0090 for the first Exsel Commercial Command Center brain interconnect slice: a read-only package-aware dashboard now links normal brain, AI brain, data planes, semantic BUC workflow-to-VA mapping, and explicit no-mutation boundaries.
2026-06-29T11:49:00Z (codex) Added lesson 0091 for the Command Center workflow spine: all 15 BUC rows now require end-to-end client/provider/RFM/brain/VA/engine/OutputPackage/proof/gap contracts before they count as meaningful UI.
2026-06-29T13:40:00Z (codex) Added lesson 0092 for the Exsel commercial workflow Obsidian stage: 15 BUC notes, canvas nodes, brain/daemon/output/live-gap edges, and Claude PASS validation with live production result rows kept at 0.
2026-06-29T14:10:00Z (codex) Updated lesson 0092 with the Exsel commercial workflow depth overlay: 147 engine/module files, 65 EngineName entries, 11 daemons, 12 Compound iPaaS layers, BUC capability mapping, and Claude PASS validation.
2026-06-30T10:59:00Z (codex) Added lesson 0093 for the Exsel workflow live-mode control matrix: all 15 BUC workflows now expose live-read/write/OAuth/Supabase/Redis/Qdrant/Railway/payment/cutover gates; Keepa, Apify, and DataForSEO live reads passed with no secret leakage.
2026-06-30T12:33:00Z (codex) Added lesson 0094 for correcting the Exsel commercial model: Full Stack is a package bundle, not a fourth founder unit; workflow unit mapping must come from explicit per-workflow unitFit.

2026-06-30T15:35:00Z (codex) Added lesson 0095 for correcting Exsel client-store work to dashboard display / edge-device handoff only while proving owned Supabase, Redis, Qdrant, Stripe-test, and Railway production mutations with rollback receipts.
2026-06-30T16:55:00Z (codex) Added lesson 0096 for Railway SaaS app cutover: deployment 0e3875e5-37cc-433f-b3bf-4fc3487814c8 succeeded, /health and /api/build-info returned 200, workflow beta redirected to login, and client-store direct writes remain forbidden.
2026-07-01T08:10:00Z (codex) Added lesson 0097 for proving all 15 Exsel workflow beta BUC workflows through the owned full-chain live probe with per-workflow receipts and no provider/client-store mutation claims.
2026-07-05T12:17:38Z (codex) Added lesson 0098 for TikHub browser User-Agent/Cloudflare 1010 diagnosis and the signed-budget boundary for billable provider reads.
2026-07-17T15:29:39Z (codex) Added lesson 0099 for preventing Windows Script Host 80070002 by discovering the current content-hashed Codex notifier runtime instead of pinning a stale hash.
2026-07-17T15:44:00Z (codex) Corrected lesson 0099: runtime discovery was insufficient because --previous-notify kept executing the obsolete wrapper; the permanent fix removes that registration and leaves an inert tombstone for cached calls.
2026-07-17T16:40:27Z (codex) Added lesson 0100 for separating deal, sale-event, and payment grains so Google Sheets CEO dashboards use consistent date anchors and do not infer transactions from aggregate deal rows.
2026-07-19T10:02:00Z (codex) Added lesson 0101 for financial repair QA: fix producer invariants atomically, verify the current live state, execute production fixtures, and retain immutable pre/post evidence.
2026-07-19T15:45:00Z (codex) Added lesson 0102 for truthful 571-column TabFM contracts, explicit feature masks, datetime-to-epoch preprocessing, pinned official provenance, and self-consistent current QA packets.
2026-07-19T17:05:00Z (codex) Added lesson 0103 for fail-closed Google Sheets tab cleanup with exact duplicate proof, backup-before-delete, non-destructive setup helpers, and post-delete verification.
2026-07-19T17:45:00Z (codex) Added lesson 0104 for delete/hide/repair triage of spreadsheet clutter, retired-tab resurrection guards, and native Drive backups for oversized workbooks.
2026-07-19T18:28:00Z (codex) Added lesson 0105 for canonical Amazon+B2B ranked results with atomic source coverage, stable CRM IDs, explicit missing financials, and semantic Google Sheets read-back.
2026-07-19T19:22:00Z (codex) Added lesson 0106 for binding a three-stage Google Sheets workflow contract to runtime IDs, ordered schemas, safety rules and publisher parity.
2026-07-19T20:58:00Z (codex) Added lesson 0107 from the Fable 5 strategy validation: merged decision artifacts require same-run manifests, atomic publication, automatic rollback and publisher concurrency control.
2026-07-20T12:00:00Z (codex) Added lesson 0108: TabFM leakage QA must exact-mask downstream workbook scores/helpers/prior model outputs and prove their absence from actual model participation.
2026-07-20T13:40:00Z (codex) Added lesson 0109: model-enriched B2B imports require marketplace-aware identity, non-destructive merges, temporal source precedence, and immutable snapshots.
2026-07-20T14:35:00Z (codex) Added lesson 0110: cross-workbook Google Sheet moves require dependency scans, two-sided native backups, copy-identity normalization, semantic verification, post-delete proof, and runtime-contract rebinding.
2026-07-20T15:05:00Z (codex) Added lesson 0111: Winning Products is a derived engine projection and must never re-enter controlled intake; raw observations flow one-way to normalized snapshots, scored outputs, Ranked Results, and approval.
2026-07-20T15:30:00Z (codex) Added lesson 0112: physical tab placement and schema validation do not prove workflow wiring; verify the production reader, transform, writer and current execution gate for every edge.
2026-07-20T16:05:00Z (codex) Added lesson 0113: certified builds require transitive runtime-source hashes, production-equivalent environment loading, executable fail-closed secret scanning, and same-run output proofs.
2026-07-20T21:25:00Z (codex) Added lesson 0114: unstable bulk exports should close through exact evidence recovery, configured zero routes must not be fabricated, clutter deletion needs lossless backup proof, and live Sheets publication requires semantic read-back.
2026-07-21T08:10:00Z (codex) Added lesson 0115: equally important CRM sources should use isolated identities and fair parallel scheduling, carrying source lineage through downstream events instead of merging rows.
2026-07-21T09:20:00Z (codex) Added lesson 0116: forced-RLS SaaS authentication needs explicit framework dependencies plus a narrow NOLOGIN pre-auth capability while the application runtime stays NOBYPASSRLS.
2026-07-21T10:25:00Z (codex) Corrected lesson 0116 after live Supabase deployment: managed-role ownership transfer is restricted, so private fixed-search-path security-definer functions remain with managed postgres while runtime stays NOLOGIN/NOBYPASSRLS; downgrade/upgrade and two-workspace probes passed.
2026-07-21T10:36:00Z (codex) Added lesson 0117: idempotency must separate immutable run identity from repeatable snapshot content and reject run-ID reuse with a different payload hash.
2026-07-21T10:37:00Z (codex) Added lesson 0118: legacy customer contactability never implies consent; unknown consent/suppression is a hard block and audit receipts should exclude PII.
2026-07-21T11:20:00Z (codex) Added lesson 0119: contact values are non-unique match signals; stable source keys govern updates and immutable ingestion evidence stays PII-minimized.
2026-07-21T11:21:00Z (codex) Added lesson 0120: deterministic scores prioritize candidates while independent fail-closed gates authorize action; shadow matching can never trigger outreach.
2026-07-21T12:15:00Z (codex) Added lesson 0121: channel permission is an as-of conjunction of independent event-derived states; unknown cooldown or suppression remains a hard block and decisions are immutable.
2026-07-21T12:16:00Z (codex) Added lesson 0122: disposable PostgreSQL RLS probes must mirror production privilege inheritance and prove zero row/role residue after every run.
2026-07-21T12:20:00Z (codex) Added lesson 0123: source-specific adapters must bind lineage and semantics while missing freshness stays an explicit blocker.
2026-07-21T12:21:00Z (codex) Added lesson 0124: interaction absence becomes evidence only after a one-time attested history baseline.
2026-07-21T13:30:00Z (codex) Added lesson 0125: pre-aggregate payment and credit ledgers, treat credits as reductions to outstanding, and correct live projections through a forward migration plus deployed-view proof.
2026-07-21T15:23:08Z (codex) Added lesson 0126: single-Admin approval needs evidence and does not collapse authorization, readiness and execution into one state.
2026-07-21T15:23:08Z (codex) Added lesson 0127: pooled historical backfills should use deterministic resumable batches plus final exact reconciliation, with stale transaction diagnosis before retry.
2026-07-21T16:45:00Z (codex) Added lesson 0128: a reconciled staging layer does not populate business projections; verify stage-to-canonical cardinality and final dashboard metrics explicitly.
2026-07-21T17:33:52Z (codex) Added lesson 0129: expose wide Sheets through a compact validated read model with source hashes, exact row links, authenticated serving and full-workbook drill-down.
2026-07-23T10:55:56Z (codex) Added lesson 0130: maximum-assurance Fable 5 QA should use safe-mode minimal context, force every internal model class, validate with a cheap outer-receipt probe, and keep full evidence on disk while exposing only failures.
2026-07-23T11:57:11Z (codex) Added lesson 0131: final QA must parse the evidence packet as data, reproduce counts and publisher actionability, preserve original receipts during normalization, and distinguish a valid offline build from a publishable live result.
2026-07-23T14:54:54Z (codex) Added lesson 0132: hosted control panels need a narrow same-origin API and tenant-scoped read-model storage rather than localhost defaults or large edge bundles.
2026-07-23T15:47:20Z (codex) Added lesson 0133: Edge authentication needs runtime-compatible Argon2id costs and a real password-login canary; never map 5xx failures to invalid credentials.
2026-07-23T17:30:00Z (codex) Added lesson 0134: product-intake evidence must bind the exact observed fact and source lineage; preserve broken observations only as BLOCKED and hash every decision-bearing input.
2026-07-24T00:00:00Z (codex) Added lesson 0135: optimize a product, verified supplier offer, market, channel and time window as one gated tuple; independently fact-check mutable AI strategy claims before acceptance.
2026-07-24T00:00:00Z (codex) Added lesson 0136: keep proven storefront anatomy but derive BUY_NOW versus RFQ/hidden/rejected state from current commercial evidence, live parity and reconciliation.
2026-07-24T00:00:00Z (codex) Added lesson 0137: supplier recovery starts before ranking, keeps missing commercial facts blocked, and enforces immutable canonical-currency discovery budgets inside the database.
2026-07-24T00:00:00Z (codex) Added lesson 0138: concurrent supplier-research lanes share one receipt but preserve route-specific evidence and keep raw, approved and sellable outputs separate.
2026-07-24T00:00:00Z (codex) Added lesson 0139: preserve approval history but derive current supplier-offer authorization by revalidating exact permission, threshold, evidence, gates, route and identity lineage.
2026-07-24T00:00:00Z (codex) Added lesson 0140: supplier recovery needs per-lane failure isolation, exact provenance, immutable canonical payloads, authoritative projections and full financial read-back hashes.
2026-07-25T11:16:00Z (codex) Added lesson 0141: Windows Store Claude Desktop can use a package-virtualized Electron profile; repair LocalCache/Roaming caches after migration while preserving cookies/session.
2026-07-25T12:30:00Z (codex) Added lesson 0142: keep Claude worktrees outside their source repositories, update trust and active-session paths after relocation, and isolate combined-settings deadlocks with project-only probes.
2026-07-25T13:25:00Z (codex) Expanded lesson 0141: Store-package virtualization plus an E-drive Roaming junction created split-brain Claude profiles; restoring a physical Roaming directory and quarantining corrupt session state repaired Desktop without reinstalling.
2026-07-25T13:50:00Z (codex) Expanded lesson 0141: Chrome can retain Claude's native MCP helper after Desktop exits; stop the helper separately and refresh both physical and Store-virtualized copies before clean-launch verification.
2026-07-25T14:40:00Z (codex) Added lesson 0143: validate migrated Claude state through registered-agent dispatch, semantic RAG, resolved junctions, and a fail-closed real workflow rather than startup health alone.
2026-07-25T16:00:00Z (codex) Added lesson 0144: a paid supplier-recovery smoke requires real upstream data, governed identity and budget; live dry execution catches database-only defects without bypassing downstream lineage.
2026-07-26T00:00:00Z (codex) Added lesson 0145: separate prepaid B2C, selective COD/POD and underwritten B2B credit, optimizing all three on incremental contribution rather than order conversion.
2026-07-27T00:00:00Z (codex) Added lesson 0146: capture completion is not a semantic QA pass; gates must forbid silent skips and return non-zero when artifacts fail.
2026-07-28T00:00:00Z (codex) Added lesson 0147: FMS is a reusable supplier/feed/cost evidence commodity lane, not a merchant-account proof blocker.
- 2026-07-28 (agent: claude) - amazon-dropship-scoring: validated the Codex FMS commodity strategy against live disk/API/workbook (11/11 dump tables confirmed, 3 corrections, 7 new facts) and built the FMS input system writing the Mujtaba tab. Lesson 0148: [[0130-input-systems-declare-their-tab-before-they-write-it]].
2026-07-29T00:00:00Z (codex) Added lesson 0149: strategy precedes reuse in AI commerce; freeze a falsifiable selling loop before scoring exact donor code against a weighted capability denominator.
2026-07-30T00:00:00Z (codex) Added lesson 0150: cross-platform trend scores require cohort normalization, separate confidence and risk, explicit unavailable coverage, and provider readiness beyond a successful request.
- 2026-07-30 (agent: claude) - amazon-dropship-scoring: built a 15-page Obsidian-native architecture map for the Amazon B2B system (6 input lanes -> Postgres master inventory -> cost match -> Supplier Costs -> engine logic -> CRM/WooCommerce outputs), one mermaid diagram per stage plus a full-system hub diagram, 5 reference notes (VAT canon, identity joins, sheets inventory, FMS module, quarantine codes), and a founder open-decisions register. Grounded in 6 live 2026-07-30 architecture reports + the founder's VAT-canon session memory; one same-day cross-report contradiction (Keepa tab column count, 78 vs 516) flagged rather than silently resolved. -> [[amazon-b2b]], [[00-hub]].
- 2026-07-30 (agent: claude, project: Roshni-pins): lesson [[policy-gates-need-shipped-executable-receipts]] — Trend Analyzer policy last-lap executed; formula receipts 317,220/0, MD/DOCX resync v2.1, 46-page render+a11y clean.
2026-07-30 [claude] lesson: three-concern split (distribution/canonical/runtime) from roshni exsel-intel architecture decision; import-depth tracing beats extraction guesses
- 2026-07-30 (agent: claude) - amazon-dropship-scoring/amazon-b2b: revised the same-day Obsidian architecture map for founder rulings D4 (drop `inventory.master_product_alias`, identity as columns on a wide `master_product`) and D5 (identity cascade reordered to ASIN -> brand+MPN -> bare MPN -> barcode last-resort, first-match-wins on barcode, no corroboration). Updated [[00-hub]], [[02-master-inventory]], [[ref-identity-joins]], [[08-open-decisions]] with the shipped schema, the measurement that grounds each ruling (WP-AF: 63.3% of the dropped bridge table was pure column derivation; 3,536 real barcode-sharing cases, 0 genuine same-product matches), and the one measured-not-hypothetical limitation carried forward (single-pass conflict detection under-counts real collisions). All figures re-verified against the real 245,062-row FMS projection after each ruling, not carried forward from the earlier same-day build. Source: reports/WP-AF-identity-cardinality.md.
- 2026-07-30 (agent: claude) - amazon-dropship-scoring/amazon-b2b: WP-AH redrew the architecture map as a step-by-step INTERACTION map. Replaced the hub's conceptual flowchart with a numbered sequence whose nodes are real artifacts (workbook»tab, schema.table, script) and whose edges carry the operation + file:line; step numbers are the system's own (00, 01, 03.1, 04b, 06_07, 08_1...) from trigger_full_google_sheets_pipeline.py. New: [[09-interaction-map]] (31-row step table, S0 Drive layer, 128 Supabase objects across app/recovery/inventory, dead-edge register) and [[10-logic-overlay]] (L1-L7: per-lane cost basis, first-wins precedence, VAT canon, quarantine gates, identity cascades, SC gates/scoring, DMCC scrub — each pinned to a step). Settled four things the previous map left open or wrong: Keepa tabs are 516 cols not 78 (live measure_tabs.py on all 7); the Manual Daily Upload workbook's unidentified 8th tab is `System Gogole Sheets Audit` (118 rows); and SHEETS-INVENTORY's two known errors (1sC5a_aJ mis-typed as a Drive folder — it is an uploaded .xlsx, 33-char vs 44-char ID tell; and the entirely-absent Amazon B2B - Landed Costs Intake 1Axl59_D) are corrected. Also corrected three further inventory claims via code trace: Qogita's live writer is a scoped batchUpdate at :168-183 not the :152 fallback, the 6 Ranked tabs DO have readers, and FMS Staging DOES have a code writer. Largest finding: the full pipeline is NOT scheduled — its Windows task is Disabled (last run 17/07/2026, result -1) while a 15-min GitHub Actions cron writes Supplier Costs and the output tabs without the expected_run_id binding, which explains the stale-CRM mechanism. Vault lint 180 pages, 1 error / 62 warnings = byte-identical to the pre-work baseline (the 1 error is a pre-existing unrelated [[roshni-pins]] broken link). -> [[00-hub]], [[09-interaction-map]], [[10-logic-overlay]].

- 2026-07-30 (agent: claude, project: Roshni-pins) Trend-analyzer reuse extraction run v2.0 complete: 95-task roadmap frozen, 7/7 repos audited, 17 patch bundles staged+validated, measured reuse 18.7% source / 30.7% functional (NOT 70%); 3 lessons filed (redaction-corruption, lazy-import blindspot, honest measurement). Packet: E:/Roshni-pins/docs/implementation/trend-analyzer-reuse/
- 2026-07-31 (agent: codex, project: Roshni-pins) Corrected the Trend Analyzer reuse model: retained 18.7% as Direct Transplant Reuse and added an OOP/component-aware Reuse Leverage Score covering inheritance, composition, services/daemons, adapters, data matrices, tests, contracts, governance, knowledge and avoided effort. Confirmed evidence-adjusted RLS: 67.2%; raw mode leverage: 79.35%; provisional post-refactor range: 75–82%. -> [[reuse-is-more-than-source-transplantation]]

2026-07-31T00:00:00Z (codex) Added lesson 0151: policy coverage loops must match the full objective; one reusable donor port is not product completion. -> [[policy-coverage-loop-targets-must-match-full-objective]]
- 2026-07-31 (agent: codex, project: exsel.ai/Roshni/Scraper/Amazon-B2B/FMS) Six-project certification run complete: final packet is PARTIAL at 88.05 after normalized standards scoring. Added lesson that cross-project reuse certification must apply component-family applicability, normalized 0-100 weights, bounded hashes for huge disk-only files, and no circular self-hashes. -> [[six-project-certification-needs-applicability-and-normalized-weights]]
- 2026-07-31 (agent: codex, project: exsel.ai/Roshni/Scraper/Amazon-B2B/FMS) Upgraded six-project certification into an architecture closure harness: every uncovered component/standards gap now becomes a prioritized loop with target evidence, reuse gate, allowed mutation, validation gate, rerun gate and stop condition. -> [[cross-project-certification-must-emit-closure-loops]]

2026-07-31T00:00:00Z (codex) Added lesson 0152: six-project architecture closure loop reached CERTIFIED_98_PLUS with confidence 100.0, gaps 0, and committed/pushed Exsel/Roshni/Scraper/Amazon-B2B evidence plus FMS disk manifests. -> [[six-project-architecture-closure-certified-98-plus]]

2026-08-02T00:00:00Z (codex) Added lesson 0153: terminal instructions require terminal completion; checkpoints, commits, reviews and status updates are not valid stopping points while safe authorized work remains. -> [[terminal-instructions-require-terminal-completion]]
2026-08-02T16:00:00Z (codex) Added lesson 0154: affiliate discovery must rank a verified product-offer-market-programme-audience-creative-time tuple and prove the owned Shop Exsel closed loop before external scale. -> [[0154-affiliate-discovery-needs-a-verified-product-offer-program-tuple]]
2026-08-02T20:10:00Z (codex) Added lesson 0155: affiliate supply research needs separate monetisation, traffic-trust and dual lanes plus independent evidence-quality gates and moderated community signals. -> [[0155-affiliate-supply-research-needs-monetisation-and-traffic-trust-lanes]]
2026-08-03T13:20:00Z (codex) Added lesson 0156: comprehensive skills should remain thin dispatchers over versioned correctness-critical runtimes, and migrations close only after independent product-specific verification. -> [[0156-comprehensive-skills-need-thin-versioned-runtime-boundaries]]
2026-08-07T21:45:00Z (codex) Added lesson 0157: shared platform integration needs an executable runtime, HTTP wrapper, product bridge, tenant/auth headers and snapshot persistence tests before it is truly consumable by Exsel or sibling apps. -> [[shared-platform-integration-needs-a-real-runtime-plus-product-bridge]]
2026-08-08T11:30:00Z (codex) Added lesson 0158: runnable shared services need explicit preview execution and separate cutover/provider/payment boundaries. -> [[0158-runnable-shared-services-need-explicit-preview-and-cutover-boundaries]]
2026-08-08T11:59:00Z (codex) Added lesson 0159: env migrations need ignored vaults, redacted manifests, local runtime smoke tests and verified public runtime URLs before hosted env mutation. -> [[0159-env-migrations-need-ignored-vaults-and-runtime-url-proof]]
2026-08-10T18:20:00Z (codex) Added lesson 0160: rev5 fixback gates need current-blocker separation, scoped cross-repo contract tests, stable evidence snapshots, and production mutation receipts with rollback/cost metadata. -> [[0160-rev5-fixback-gates-need-current-blocker-separation]]
2026-08-10T18:50:00Z (codex) Added lesson 0161: paid provider testing should use an aggregate machine-checked cap with under-cap acceptance and over-cap rejection probes, not stale provider-specific bans. -> [[0161-paid-provider-testing-needs-an-aggregate-machine-checked-cap]]
2026-08-10T19:05:00Z (codex) Added lesson 0162: clean data-platform gates must prove live upstream source lanes, including FMS, Keepa raw workbooks, workflow source tabs and data-hub counts, with immutable source-pull snapshots. -> [[0162-source-pull-gates-must-prove-upstream-lanes]]
- 2026-08-10 (codex) Learned count-grain guard: row/projection counts must not be reported as unique product counts; added lesson 0163.
## [2026-08-10] lesson | Confidence gates should use threshold semantics for volatile evidence (codex)
## [2026-08-11] lesson | unified platform workflow expansion and Amazon-B2B targeted enrichment (codex)

- Captured the M39-M65 unified workflow extension pattern and Amazon-B2B targeted enrichment gate-first rule.
2026-08-11T09:40:00Z (codex) Added lesson 0166: expanded workflow PASS requires ServiceRunner runtime proof, not manifest-backed rows; targeted enrichment PASS requires staged values, spend receipts, and explicit production-upload boundaries. -> [[0166-expanded-workflows-need-runtime-and-staged-value-proof]]
2026-08-11T10:25:00Z (codex) Added lesson 0167: domain workflow mapping must separate primary ownership from secondary exposure; Pinova stays future-only primary for M56-M63, scraper stays shared evidence infrastructure. -> [[0167-domain-fit-needs-owner-vs-exposure-boundaries]]
2026-08-11T10:42:00Z (codex) Corrected lesson 0167: only Pinova public domain purchase/DNS linking is future-only; Pinova workflow ownership, routes, UI shell requirements, entitlements and OutputPackage contracts are decided now in the harness. -> [[0167-domain-fit-needs-owner-vs-exposure-boundaries]]
2026-08-11T12:05:00Z (codex) Added lesson 0168: disk-derived graph builders must validate typed registry parsing, real module edges and Obsidian wikilinks, not just node/edge counts. -> [[0168-graph-builders-need-annassign-and-wikilink-validation]]
2026-08-13T12:20:00Z (codex) Added lesson 0169: global readiness harnesses must consume live provider, DB/RLS, exception, UI, scheduler/deploy and overclaim evidence, with a zero-row fix queue before PASS_GLOBAL_READY. -> [[0169-global-truth-harness-needs-live-evidence-and-zero-fix-queue]]
2026-08-13T12:45:00Z (codex) Added lesson 0170: final ranked product exports must separate clean-ready, guarded-ready and review candidates instead of treating all ready rows as commercially clean. -> [[0170-ranked-product-exports-need-business-state-classification]]
2026-08-13T13:25:00Z (codex) Added lesson 0171: sell-candidate exports must include source identifiers, titles, ASIN/EAN and evidence fields, not just CRM category labels. -> [[0171-sell-candidate-exports-need-source-identifiers]]
2026-08-13T17:15:00Z (codex) Added lesson 0172: exact ASIN/EAN/MPN supplier matches prove linkage, not sellability; high-spread product opportunities need a product-vetting gate before clean export. -> [[ranked-product-exports-need-product-vetting-not-only-exact-id-matches]]
2026-08-14T07:45:00Z (codex) Added lesson 0173: B2B destination-lane VAT scoring must compute dynamic route economics at deal time and repair publishers must not preserve stale CSV schemas. -> [[0173-destination-lane-vat-scoring-needs-dynamic-route-evidence]]
2026-08-14T11:35:00Z (codex) Added lesson 0174: Ranked Results recovery needs full snapshot publication proof and validator boundaries for optional official TabFM. -> [[0174-ranked-results-recovery-needs-full-snapshot-and-validator-boundaries]]
2026-08-14T16:25:00Z (codex) Added lesson 0175: fault-injection probes must restore canonical human summaries after intentional negative validator runs. -> [[0175-fault-injection-probes-must-not-poison-canonical-summaries]]
2026-08-14T18:45:00Z (codex) Added lesson 0176: dashboard handoffs need URL hydration, shared parser-backed refresh/export, and visible predicates behind human labels. -> [[0176-dashboard-handoffs-need-url-hydration-and-predicate-proof]]
2026-08-14T21:30:00Z (codex) Added lesson 0177: CRM financial spine reporting must prove Sales Transactions -> commission coverage and keep Customer Leads campaign use aggregate-only until consent/suppression gates pass. -> [[0177-crm-financial-spine-and-lead-campaign-gates]]
2026-08-15T10:25:00Z (codex) Added lesson 0178: CRM dashboards need missing-data boundaries, tile-level business status, explicit action failures, and packaged workflow evidence for serverless deploys. -> [[0178-crm-dashboards-need-missing-data-boundaries-and-packaged-evidence]]
2026-08-15T10:35:00Z (codex) Added lesson 0179: no premature PASS, no speed theater, and no validation claims without file-backed evidence, timestamps, confidence and caveats. -> [[0179-no-premature-pass-or-speed-theater]]
2026-08-15T11:22:00Z (codex) Added lesson 0180: disk-only CRM QA must probe authenticated routes and revoke temp sessions. -> [[0180-disk-only-crm-qa-must-probe-authenticated-routes]]
2026-08-15T11:40:00Z (codex) Added lesson 0181: Netlify CRM serverless fixes require post-deploy authenticated public-domain route proof before PASS. -> [[netlify-deployed-crm-fixes-require-live-authenticated-route-proof]]
2026-08-15T15:12:00Z (codex) Added lesson 0182: audit packets are evidence proposals; rerun cited validation paths from disk and record path corrections before accepting QA. -> [[audit-packets-must-rerun-cited-validation-paths-from-disk]]
2026-08-15T17:25:00Z (codex) Added lesson 0183: upstream project scores and fixture passes must not replace founder-path final SaaS decision cycles such as full Exsel data-matrix RFM. -> [[do-not-substitute-upstream-signals-for-final-saas-decision-paths]]
2026-08-15T17:35:00Z (codex) Added lesson 0184: audit baselines must separate runtime proof from planning text, patch generators as well as artifacts, and label lower-bound counts. -> [[audit-baselines-must-separate-runtime-proof-from-planning-text]]
2026-08-15T18:28:00Z (codex) Added lesson 0185: Claude implementation packets need active Codex reuse gating and production/local schema consistency checks before acceptance. -> [[0185-codex-active-reuse-gate-before-accepting-claude-implementation-packets]]

## [2026-08-15] lesson | Hosted P2P model proof boundaries (agent: codex)
- Added [[0186-hosted-p2p-model-proof-boundaries]] and memory lesson 0186 for hosted Chronos/AutoGluon proof discipline.
2026-08-15T20:20:00Z (codex) Added lesson 0187: P2P batch proofs need ASIN+country eligibility keys, persisted idempotent status, and per-row hosted AI cost/status ledgers. -> [[0187-p2p-batch-proof-needs-country-key-and-persisted-status]]
2026-08-15T22:55:00Z (codex) Added lesson 0188: live bridge proof must verify the real domain repo, auth placement, Docker runtime config packaging, and post-deploy API/browser proof. -> [[railway-dockerfile-must-package-bridge-trust-config]]
2026-08-16T07:45:00Z (codex) Added lesson 0189: create Exsel unified Railway as a blue-green target and avoid blind cross-project env copying. -> [[exsel-unified-railway-blue-green-target-created]]
2026-08-16 - codex - Added lesson 0190 for the Digital Marketing Agency / Exsel next-gen ecommerce session: daemon extraction must be settled by AST/type-resolved effect classification before Domain A reuse claims.
2026-08-16 - codex - Added lesson 0191 for Fable token routing: high-reasoning only, Python-first labor, reuse-before-recode, measured escalation, and Codex final QA.
2026-08-16 - codex - Captured lesson 0192: daemon AST audits need batched TS programs and honest Domain C quarantine before extraction claims.
2026-08-16 - codex - Added lesson 0193: Domain A extraction needs app-bound wrapper boundaries before claiming live-provider/runtime rows as reusable. -> [[0193-domain-a-extraction-needs-app-bound-wrapper-boundaries]]
2026-08-16 - codex - Added lesson 0194: close remaining Domain A implementation rows with pure contracts/ports and package effect scan proof, not live-provider transplantation. -> [[0194-domain-a-kernel-remaining-rows-closure]]
2026-08-16 - codex - Added lesson 0195: agentic harnesses need machine-validated persistent memory, retrieval, project indexing, and behavior ledgers before claims. -> [[0195-agentic-harnesses-need-memory-retrieval-indexing-gates]]
2026-08-16 - codex - Added lesson 0196: OmniForge agency work must ship as an executable runtime with API/UI, memory, routing, tests, and evidence when the founder asks for the working agency, not another harness. -> [[omniforge-agency-must-ship-as-runtime-not-harness]]
2026-08-16 - codex - Added lesson 0197: OmniForge agency execution must start from a configured disk-backed corpus with cache clones, retrieval probes, zero missing required roots, no-secret scan, and validation packet. -> [[0197-omniforge-agency-needs-configured-execution-corpus]]
2026-08-16 - codex - Added lesson 0198: OmniForge Agency CRM workflow harness must extend the existing CRM admin dashboard, not create a parallel dashboard or documentation-only map. -> [[0198-omniforge-agency-crm-workflow-harness-must-extend-existing-crm]]
2026-08-16 - codex - Added lesson 0199: validation folders must relabel budget-exhausted model attempts as errored artifacts before citing PASS evidence. -> [[0199-validation-artifact-boundaries-must-label-errored-attempts]]
2026-08-16 - codex - Added lesson 0200: CRM triggerability is not workflow implementation; require per-workflow run receipts before implementation claims. -> [[0200-triggerability-is-not-workflow-implementation]]
2026-08-16 - codex - Added lesson 0201: regenerate machine-readable proof packets after new evidence upgrades a boundary; prose edits alone are not enough. -> [[0201-proof-packets-must-regenerate-after-evidence-changes]]
2026-08-16 - codex - Added lesson 0202: provider-side live execution is not client-store mutation; split provider jobs, Stripe test mode, store writes, live payment writes and deployment changes into separate counters. -> [[0202-provider-side-live-execution-is-not-client-store-mutation]]
2026-08-16 - codex - Added lesson 0203: COD/POD payment readiness needs an admin-only CRM status/probe surface that reads disk evidence, sanitizes health payloads, and keeps Stripe test proof separate from live checkout/payment/store mutation claims. -> [[0203-cod-payment-readiness-needs-admin-crm-surface]]
2026-08-20 - codex - Added lesson 0204: Amazon-B2B CRM must offload every non-human Google Sheets tab into Supabase with raw archive, typed targets, parity receipts, and only tiny explicit human-input exceptions. -> [[crm-supabase-first-offload-replaces-google-sheets-capacity-dependency]]
2026-08-20 - codex - Added lesson 0205: large Sheet offloads need saved chunked loaders, raw/archive-first typed promotion, and validator receipts. -> [[0205-large-sheet-offloads-need-saved-chunked-loaders]]
2026-08-21 - codex - Added lesson 0206: Supabase-first runtime cutovers need both replacement adapters and hard guards against silent legacy Google Sheets bypasses. -> [[supabase-first-runtime-cutover-must-hard-block-silent-google-sheets-bypasses]]
2026-08-21 - codex - Added lesson 0207: whole-system architecture traceability requires separate count universes, lossless inventories, sum-exact data reconciliation, and typed source-to-outcome lineage. -> [[0207-architecture-traceability-requires-denominator-integrity-and-typed-lineage]]
2026-08-22 - codex - Added lesson 0208: OmniForge execution requires a gated provider-neutral spine before training, role expansion or operational platform adoption. -> [[0208-agentic-architecture-needs-gated-provider-neutral-execution-spine]]
2026-08-22 - codex - Added lesson 0209: zero-row validation needs non-vacuous mechanics proof before PASS claims. -> [[non-vacuous-blocker-validation-for-zero-row-queues]]
2026-08-22 - codex - Added lesson 0210: permanent agent identity, memory and accountability must exist from the start even when compute activates on demand. -> [[0210-permanent-agent-membership-is-not-the-same-as-always-running-compute]]
2026-08-22 - codex - Added lesson 0211: permanent agents require machine-checkable bindings to code, data, skills, memory, tests and effect boundaries. -> [[0211-agent-rosters-need-code-corpus-bindings-to-be-implementable]]
2026-08-22 - codex - Added lesson 0212: OmniForge memory must be deterministically reconstructed from source manifests and hashes, not conversational recall. -> [[0212-persistent-memory-must-be-reconstructable-not-recalled]] (codex)
2026-08-22 - codex - Added lesson 0213: CRM/storefront harness validation must pin fairfields.shop as the active storefront and reject stale shop.exsel.ai blockers. -> [[0213-pin-active-storefront-before-harness-validation]] (codex)
## [2026-08-22] lesson | Captured Amazon-B2B enrichment/upload recovery: generated data stores need path fallback contracts and live mutation must remain distinct from dry-run readiness. (codex)
2026-08-23 - codex - Added lesson 0215: provider inheritance into Qwen must be rights-gated; Claude/Codex stay optional no-tool critics; deterministic engines own bounded predictive-causal-prescriptive decisions. -> [[0215-provider-inheritance-must-be-rights-gated-and-advisory]]
- 2026-08-23 (codex) Added lesson 0216: CRM GPU relocation should move the existing app.engine_build_request worker/claimant to RunPod, not duplicate the CRM backend.
- 2026-08-23 (codex) Added lesson 0217: RunPod CRM engine workers must validate standalone from their env bundle, not only from a sourced bootstrap shell. -> [[runpod-crm-engine-worker-must-validate-standalone-from-its-env-bundle]]
2026-08-23 - codex - Added lesson 0218: architecture completeness needs founder-source/domain gates, and every absence claim needs a dual-strata search receipt; timeouts remain UNVERIFIED_RETRIEVAL. -> [[0218-architecture-completeness-needs-founder-source-and-negative-search-gates]]
2026-08-31 - codex - Added lesson 0219: PowerShell native validation commands need explicit LASTEXITCODE gates before any mutating command. -> [[0219-powershell-native-guards-require-lastexitcode]]
2026-09-01 - codex - Added lesson 0220: execution-board changes require cross-file task-set equality, zero-progress initialization, compatibility redirects, and browser verification. -> [[0220-execution-boards-are-auditable-contracts]] (codex)
2026-09-01 - codex - Reindexed 255 shared-brain pages and linted lesson 0220 with 0 errors; pre-existing structural warnings remain. (codex)
2026-09-01 - codex - Added lesson 0221: optimized schedules require separate complete and resume orders plus an independently verified acyclic dependency graph. -> [[0221-optimized-execution-orders-require-a-verified-resume-dag]] (codex)
2026-09-01 - codex - Reindexed 256 shared-brain pages and linted lesson 0221 with 0 errors; pre-existing structural warnings remain. (codex)
- 2026-09-02 (agent: claude) lesson: [[crm-correspondence-rounds-need-a-controller-injected-dsn]] — V1.8 A5 run: A5 freeze PASS, rounds blocked on controller-injected CRM DSN.
2026-09-02 - codex - Added major-mistake lesson 0222: Claude is the sole coder; Codex independently QA-checks and owns git/progress, with wrong-agent provenance as a hard stop. -> [[0222-claude-codes-codex-qa-role-split-is-a-hard-gate]] (agent: codex)
- 2026-09-02 (agent: claude) lesson: disabled-mode side-effect claims need tripwires and per-default mutation kills (yousell-admin IC v1.8 E0)
- 2026-09-02 (agent: claude) lesson: bounded live census on a Supabase pooler - normalize DSN, set_config GUCs, one bounded query per target; PE-G7 bounds fail closed (yousell-admin IC v1.8 E0) -> [[bounded-live-census-on-a-supabase-pooler-normalize-the-dsn-set-gucs-with-set-config-one-query-per-target]]
- 2026-09-03 (agent: claude) lesson: product-market targets before merchant data - Intelligence Chain E-G reframe and Phase H placement (yousell-admin).
2026-09-03 - codex - Added lesson 0224: commercial product-condition labels never establish tax-route eligibility; prove acquisition and movement evidence and keep promotion gated. -> [[0224-product-condition-labels-are-not-tax-eligibility]] (codex)
2026-09-04 - codex - Added major-mistake lesson 0225: a zero recognition gate is not proof of data absence; census all authoritative stores and exact-key bridges before provider acquisition. -> [[0225-gate-zero-is-not-data-absence]] (agent: codex)
2026-09-04 - claude - Added lesson 0226: a re-import is not a re-observation; test value variation, never pool sources, and keep every fail-closed condition when correcting an under-claim. -> [[0226-reimport-is-not-reobservation]] (agent: claude)
2026-09-05 - claude - Added lesson 0227: content identity excludes volatile metadata, strengthened gate requirements are versioned migrations, committed is not accepted, evidence maps carry only measured rows. -> [[0227-gate-evidence-separates-unmeasured-and-hashes-volatile-apart]] (agent: claude)
- 2026-09-05 (agent: claude) yousell-admin V1.8: measured that the two `app.keepa_market_snapshot` capture generations are byte-identical re-imports; typed `sales_rank` diverged from its declared payload key on the later run. Lesson: [[a-re-import-is-not-a-re-observation-hash-the-whole-source-row]].

- 2026-09-05 — Captured project-scoped Claude job stopping and semantic status-report verification; agent: codex. [[amazon-b2b-status-audit-session-stop-and-stale-prose-20260905]] (codex)
- 2026-09-05 - Captured S0 canonical report bytes, staged-byte comparison, preserved raw audit logs, and complete QA reruns after bounded resource cleanup; agent: codex. [[qa-acceptance-preserves-reviewed-bytes-and-reruns-full-gates]] (codex)
- 2026-09-05 - Captured S0 stale-output mutation proof and sentence/clause/task-local readiness negation with PASS/PASSED/GREEN case variants; agent: codex. [[refusal-tests-need-stale-output-and-local-negation-boundaries]] (codex)
- 2026-09-05 - Reindexed 270 pages and ran python tools/lint.py after S0 lessons: exit 1, the same 3 pre-existing broken-link errors, 113 warnings (baseline 115), no findings on the two new pages; agent: codex. Evidence: C:/q/crm-planning-20260905/S0_BRAIN_SCOPE/lint.stdout.txt. (codex)

- 2026-09-05 - Captured ordinary Windows descriptor newline translation, exact create/replace roundtrip checks, and receipt disk-byte identity; agent: codex. [[windows-binary-publication-must-preserve-receipt-bytes]] (codex)

- 2026-09-05 - Captured deployment artifact expiry, immutable environment binding, parser identity and measured Edge authentication CPU lessons; agent: codex. [[crm-production-release-artifacts-and-runtime-cost-20260905]] (codex)
- 2026-09-05 - Reindexed 272 pages after the release lesson; lint has the same 3 pre-existing broken-link errors and no new lesson errors. Evidence: C:/q/crm-planning-20260905/brain-release-lesson-lint-r2.log; agent: codex. (codex)

## [2026-09-05] lesson | Independent field inventory QA: C1-C6 confirmed; schema repetition is not information redundancy. agent: codex (codex)

## [2026-09-05] lesson | Media360 independent QA: semantic field evidence, collector spies, fail-closed lint and aggregate finite budgets. [[20260905-media360-field-evidence-needs-semantic-and-runtime-proof]] Evidence: C:/q/icqa/media360_resolve_qa/CODEX_QA.json. agent: codex (codex)

- 2026-09-05 - Linted the Media360 QA lesson: 274 pages, the same 3 pre-existing broken-link errors, 116 warnings; no new errors and the new page has an orphan warning. Evidence: C:/q/icqa/media360_resolve_qa/spend_review/brain_lint_after.txt. agent: codex (codex)

## [2026-09-06] lesson | Revision-2 Media360 QA: fallback lint parity, classifier-before-delegation drift, masked guard mutations and actual-cost reservation. [[20260906-revised-guards-need-policy-parity-and-independent-path-tests]] Evidence: C:/q/icqa/media360_resolve_qa/CODEX_QA_V2.json. agent: codex (codex)
- 2026-09-06 - Linted revised Media360 QA lesson: baseline 274 pages/3 errors/116 warnings; after 275 pages/same 3 pre-existing broken-link errors/116 warnings, no new errors. Evidence: C:/q/icqa/media360_resolve_qa/v2_security/brain_lint_before.txt and brain_lint_after.txt. agent: codex (codex)

## [2026-09-06] lesson | [[20260906-skill-links-need-behavioral-acceptance-not-warning-keywords]] - Media360 external round3 REJECT; routing and evidence semantics remain unaccepted despite fresh no-fetch proof. agent: codex (codex)

## [2026-09-07] lesson | [[live-tax-research-agents-need-authority-verification-beyond-keyword-scoring]] - A 30-question live tax-agent benchmark showed that completion and ~80% keyword coverage masked material legal errors; use authority-traceable claims, contradiction checks and fail-closed review. Evidence: C:/Users/PC/Documents/VAT-Agent-Research-20260906/vat-agent-benchmark/report-source.md. agent: codex (codex)

- 2026-09-07 · agent: claude · lesson · synthetic-only-certification-cannot-catch-live-api-contract-errors — synthetic-only certification missed a live API contract error (Keepa offers=0 → 400); mandate a bounded live contract smoke test.
- 2026-09-08 · agent: claude · lesson extended: synthetic-only-certification-cannot-catch-live-api-contract-errors (second instance: psycopg3 hostaddr injection broke live dsn_authorization; live shape probe rule)
- 2026-09-08 · agent: claude · lesson: refilling-quota-buckets-need-timestamp-ordered-balances (Keepa day-lock: monotone-MIN balance deadlocked a refilling bucket; refusal must gate paid lanes)

## [2026-09-08] lesson | [[mcp-adapters-should-preserve-domain-authority-boundaries]] - MCP should widen interoperability without widening domain authority; prove stdio, HTTP and negative remote-auth paths. Evidence: C:/Users/PC/Documents/VAT-Agent-Research-20260906/international-tax-advisor/handoff/mcp-server.md. agent: codex (codex)
- 2026-09-08 - Reindexed 280 pages and linted the MCP boundary lesson; the lesson introduced no lint errors. Repository lint remains non-green because of 6 unrelated pre-existing errors (3 broken links and 3 malformed frontmatter fields in another agent's page). agent: codex (codex)
- 2026-09-08 · agent: claude · lesson: restate-the-bar-when-a-qa-loop-keeps-widening-a-defensive-requirement (CRM delivery Lane B: 5 scrubber rounds → controller scope cut → SHIP)

## [2026-09-08] lesson | [[railway-runtime-contracts-need-live-cutover-probes]] - Railway deployment acceptance needs hosted command, environment, volume, auth, and protocol probes; image build success alone missed three runtime-contract failures. Evidence: C:/Users/PC/Documents/VAT-Agent-Research-20260906/international-tax-advisor/handoff/railway-deployment.md. agent: codex (codex)

## [2026-09-08] lesson | [[railway-cron-release-needs-effective-manifest-and-scheduled-execution]] - Cron build-only SUCCESS and service defaults do not prove the next scheduled run; inspect the effective manifest and require commit-correlated execution evidence. agent: codex (codex)

## [2026-09-08] QA closure | [[railway-cron-release-needs-effective-manifest-and-scheduled-execution]] - Scheduled hotfix run reused the build deployment; decoded log attributes proved reconcile/build/publish ok, DB 18 -> 39, and publication at 19:09:04 UTC. Release receipt committed on main as 21c3b4f7. agent: codex (codex)
- 2026-09-08 · agent: claude · lesson extended (third instance): hardening rounds must re-run against live input; CRM sync-cron hotfix rounds 5–7 → verified live tick 19:05Z

## [2026-09-08] lesson | [[ui-path-rollbacks-require-exact-tree-equality]] - A historical path checkout left 60 newer files; scoped restore and tree equality proved the rollback while preserving scripts. agent: codex (codex)

## [2026-09-08] live QA | [[crm-empty-screens-need-owned-workspace-and-request-lifecycle-proof]] - Populated admin/viewer reproduced slow catalogue loading; full-tab and runtime-context probes separated client defects from missing data. agent: codex (codex)

## [2026-09-08] export QA | [[export-counts-need-data-record-proof-not-ui-totals]] - Actual browser body proved 50000 product rows plus one comment, not the advertised 67885. Earlier counter and progress claim corrected. agent: codex (codex)

## [2026-09-08] lesson | [[crm-financial-tiles-need-permission-independent-rendered-proof]] - Canonical KPI data needs role-specific rendered proof and session-safe independent read handling. agent: codex
- 2026-09-08 | agent: codex | CRM production release: distinguish hydration/access waits from real failures; repair-card long identifiers verified at both roles and widths. [[crm-release-proof-needs-settled-auth-and-live-repair-text]]

- 2026-09-09 | agent: codex | CRM Wave 2: page-first catalogue, complete cache dependency clocks, abortable paint wait; independent QA corrections captured. [[catalogue-page-first-loading-needs-complete-cache-clocks]]
- 2026-09-09 | agent: claude | CRM Wave 2 released (main 4dec7517, Netlify 6aa10b1e): release glyph gate lesson — Codex-written UI strings lost U+2026 as '?'. [[release-glyph-gate-codex-written-ui-strings-lost-u-2026-as-ascii-question-marks]]
- 2026-09-09 | agent: codex | Tax Agent cutover: byte-clean secrets, direct scoped Supabase PostgreSQL, zero-mismatch migration receipt, live MCP/scheduler proof, and archived QA before source retirement. [[supabase-cutovers-need-byte-clean-secrets-and-verified-data-receipts]] (codex)

## [2026-09-09] lesson | CRM workflow certificate

agent: codex. Captured [[20260909-crm-workflow-certification-requires-current-consumer-evidence]]: independent NOT APPROVED verdict, actual consumer predicates, feed outcomes, cadence and clean-checkout requirements.

Validation: reindex and graph export passed. Full-vault lint reports 12 existing errors in untouched pages and 123 warnings; the new lesson has no hard errors. agent: codex.
- 2026-09-09 | agent: claude | Codex Astra certificate NOT APPROVED (main 614ff2b9): green suites are not CRM-operational — consumed tables stale (Aug 26/27) while fresh collections sit in the other store. [[green-suites-do-not-make-a-crm-operational-fresh-collections-must-reach-the-tables-the-crm-reads]]

## [2026-09-09] lesson | Clean checkout byte pins and child test dependencies

agent: codex. Captured [[20260909-clean-checkout-byte-pins-and-child-test-dependencies]]; LF source pin, child pytest dependencies, fixture separation, and concurrency rerun evidence.

- 2026-09-09 | agent: codex | Condition 2 Keepa daily: identifier admission, request isolation, successful-only landing, offline snapshot plan proof. [[20260909-keepa-daily-identifier-admission-and-request-isolation]]

## [2026-09-09] lesson | FMS ownership and authenticated live reader proof

agent: codex. Captured [[20260909-fms-ownership-migration-and-live-reader-proof]]: additive ownership, audit-trigger invariant, source scoping, exact CRM/SQL parity and explicit revoked-cookie replay.

agent: codex. Lesson validation: reindex passed; full-vault lint has 10 existing errors in untouched pages and 125 warnings, with no new lesson hard error or secret finding.

- 2026-09-09 | agent: codex | Captured [[20260909-empty-provider-scopes-must-not-block-ledger-stages]]; explicit capped omissions preserve ledger execution, with 889 passing regressions. (codex)

agent: codex. Condition 2 memory validation: reindex and graph export passed. Full-vault lint reports 10 pre-existing errors in unrelated pages and 124 warnings; no hard error or secret finding on the new lesson.

## [2026-09-09] lesson | Keepa CRM transfer and consumer identity proof

agent: codex ? Captured [[20260909-keepa-crm-transfer-needs-reader-and-identity-proof]]: 151 bridged snapshots, zero-row live rerun, 82 fresh P2P identities, explicit stale/unlinked limits.

## 2026-09-09 lesson | UK-only certified scheduler
Captured [[20260909-media360-schedule-must-match-global-due-state]] with offline QA; agent: codex. (codex)
Lint after scheduler lesson: 10 existing metadata/link errors on other pages; no new lesson or secret errors. agent: codex. (codex)

## 2026-09-09 lesson | Keepa allowance partial cycles
Captured [[20260909-keepa-allowance-stops-after-progress-are-clean-partials]]; supersedes the previous token-floor failure rule after controller evidence. agent: codex. (codex)

## [2026-09-09] lesson | OK cycles reset failure streak despite deferrals
- Captured Cond2 QA H-1 recovery regression and Amendment 2; [[20260909-ok-cycles-reset-failure-streak-despite-deferrals]]; agent: codex (codex)

## [2026-09-09] lesson | Tax MCP tenant, job and freshness release gate
- Captured [[20260909-tax-mcp-tenant-jobs-freshness-release-gate]] after separate QA and production smoke; agent: codex (codex)
- Validation: reindex passed; lint returned the same 10 pre-existing errors in unrelated pages and no new hard error or secret finding; agent: codex (codex)

## 2026-09-09 | lesson | Certificate integration and operating-runtime distinction

agent: codex. Captured [[20260909-certificate-integration-preserve-lanes-and-distinguish-runtime]]: six SHIP lanes integrated, all gate counts derived, merge preservation checked, and operating daily source drift recorded separately from main publication.

agent: codex. Integration lesson validation: reindex completed; full brain lint retains 10 pre-existing broken-link/frontmatter errors, no secret findings and no new-page hard error. Unrelated historical pages were left unchanged.
- 2026-09-09 | agent: claude | Six-condition remediation merged (main db694eb4): live-shape failures per stage transition; lesson filed. [[composite-pipelines-fail-in-stage-shapes-that-dry-runs-never-exercise-certify-each-live-stage-transition]]

## [2026-09-09] lesson | [[20260909-daily-media-success-must-intersect-capped-scope]] - provider scope intersection and exact receipt-key regression proof; agent: codex (codex)

- 2026-09-09: Condition 2C ranked-sheet Decimal/date boundary QA: 461 tests passed; 67,885-row read-only payload proof, no Google or state writes. agent: codex (codex)

- 2026-09-09: COND2D namespace-scope repair and verify-before-swap proof; 673 tests and real-copy add/replace preservation passed. [[20260909-ledger-xml-namespace-scope-and-verify-before-swap]] agent: codex (codex)

- 2026-09-09 ? agent: codex ? Captured v2 certification lesson: certify scoped recovery separately from full output completeness; see [[20260909-recertify-scoped-recovery-without-inventing-completeness]].

## [2026-09-09] lesson | Six-market token pools and provider shape contracts

Captured [[20260909-six-market-token-pools-and-provider-shape-contracts]]; agent: codex. (codex)

## [2026-09-09] lesson | Tax refresh zero-token schedule and PostgreSQL row shape

Captured [[20260909-tax-refresh-zero-token-and-postgres-row-shape]] after the live Railway cron advanced Supabase state; scheduled discovery remains disabled and scheduled LLM token use is zero. agent: codex. (codex)

- 2026-09-09: Increased the Tax RAG hot refresh to Railway's five-minute floor with one-source batches; the first automatic run advanced Supabase from 15 to 16 current documents with zero scheduled LLM tokens. agent: codex. (codex)

## [2026-09-09] lesson | Keepa union before paid onboarding

Captured [[20260909-keepa-union-before-paid-onboarding]]; supersedes unsupported onboarding default. agent: codex. (codex)

## [2026-09-09] lesson | Preserve full-history onboarding

Captured [[20260909-preserve-full-history-at-equal-token-cost]] and corrected the earlier bridge recommendation after controller ruling A1; integration and receipt pushed, 1,277 tests passed. agent: codex. (codex)

Integration 5 capture validation: reindex and graph export complete; global brain lint reports 10 existing broken-link/frontmatter errors in unrelated pages, none in the new/updated lessons and no secrets. Brain commit deferred; project integration is pushed and verified. agent: codex. (codex)

## [2026-09-09] lesson | Scheduled audit logs expose idempotency defects

Captured [[20260909-scheduled-audit-logs-expose-idempotency-defects]] after the Tax/VAT authority refresh receipt exposed and proved the ACTIVE-to-ACTIVE retry defect; the corrected live run validated 7/7 targets with zero scheduled LLM tokens. agent: codex. (codex)

## [2026-09-10] lesson | Long DB landings must run outside the agent session process tree

Captured [[long-db-landings-must-run-outside-the-agent-session-process-tree]] after the six-market zero-token Keepa landing lost FR/ES to a Claude Code restart and was completed from a detached Task Scheduler job (4,985 pairs / 70,708 rows, 0 tokens, DB-verified). agent: claude. (claude)

## [2026-09-10] lesson | Regulated RAG separates truth, freshness and approval

Captured [[20260910-regulated-rag-separates-truth-freshness-and-approval]] after primary-source research and an independent Astra architecture review established the reusable Role Pack, bitemporal evidence and signed Decision Package pattern. agent: codex. (codex)

## [2026-09-11] lesson | Fast safe cross-repository Git census

Captured [[20260911-fast-safe-cross-repo-git-census]] after a verified 55,751-file audit exposed and corrected partial-clone size fetches, one-object lazy fetches, CRLF-broken alternates, credential-manager contention, and compressed-output secret-scan gaps. agent: codex. (codex)

## [2026-09-11] lesson | Authoritative DB maps are ingested, not rescanned

Captured [[20260911-authoritative-db-maps-are-ingested-not-rescanned]] after integrating the certified DB atlas and removing 119 relationships echoed from generated map content. agent: codex. (codex)

- 2026-09-11: IC19 repair round 2: nine-check full gate PASS, independent provenance NO-GO; captured source-time versus run-time lesson. agent: codex (codex)

- 2026-09-12: IC19 attempt-4 operational QA lesson captured; 51 focused tests pass, six required mutants killed twice; production source commit a38f6d599c9ee18574a4ba1d3e87911b66854467. agent: codex (codex)

## [2026-09-12] lesson | IC19 v3 acceptance gaps and wrapper scope refusal ? [[ic19-v3-acceptance-must-bind-commit-and-real-series-pairs]] ? agent: codex (codex)

## [2026-09-12] lesson | Refresh jobs need source isolation and durable-first receipts

Captured [[20260912-refresh-jobs-need-source-isolation-and-durable-first-receipts]] after repairing the Tax/VAT NUL-byte failure loop, adding durable Supabase run receipts, best-effort visibility logging, dependency readiness, and tenant/scope-bound scheduler credentials. agent: codex. (codex)

## [2026-09-12] lesson | Green gates need adversarial production-seam audits

Captured [[20260912-green-gates-need-adversarial-production-seam-audits]] after a green Tax Agent release still exposed reproducible lease, RLS-owner, SQLite-fallback, payload-size, coverage and deployment-attestation gaps. agent: codex. (codex)

## [2026-09-12] lesson | Backup closure requires validated inventory ? agent: codex (codex)

## [2026-09-12] lesson | Production role bootstrap needs live PostgreSQL proof

Captured [[20260912-production-role-bootstrap-needs-live-postgresql-proof]] after PostgreSQL 16 membership semantics and Supabase's custom-role connection cap were exposed by live activation, then corrected and proven with forced-RLS, pool, archive and authenticated MCP probes. agent: codex. (codex)

## [2026-09-12] lesson | Refresh priority needs supplier gates and exploration

Captured [[20260912-refresh-priority-needs-supplier-gates-and-exploration]] after adding an auditable per-market, supplier-gated, budget-fitted refresh triage reference with deterministic long-tail exploration. agent: codex. (codex)

## [2026-09-12] lesson | Autonomous refresh corrections need live recovery proof

Captured [[20260912-autonomous-refresh-corrections-need-live-recovery-proof]] after an official PDF 406 exposed a live content-negotiation mismatch; the source was corrected, explicitly retried, successfully re-fetched, durably marked recovered, and followed by an independent scheduled receipt. agent: codex. (codex)

- 2026-09-13: Recorded D2/D3 trigger refire, immutable receipt and digest audit lesson [[20260913-manual-scheduled-start-can-refire-and-overwrite-receipts]]; agent: codex (codex)

- 2026-09-13: Captured the two-level containment rule for autonomous product refresh—quarantine poison rows, fail shared execution guards closed, and use bounded receipt-first retries—[[20260913-autonomous-refresh-needs-two-level-failure-containment]]; agent: codex (codex)

- 2026-09-13: Captured the reproducible disk-preview rule—declare entity grain, duplicate reduction, eligibility boundary, complete rank/null behavior and stable tie-breaker—after Claude Fable closed IC19 r11 at 51/51; [[20260913-disk-previews-must-declare-grain-and-rank]]; agent: codex (codex)

- 2026-09-13: Extended [[20260913-autonomous-refresh-needs-two-level-failure-containment]] with live Tax/VAT publisher proof: persistent host circuits, one-probe recovery, hard batch/source deadlines, and separate scheduler/evidence/learning outcomes; 20/20 verifier, clean Astra review, production partial authority run completed without promoting failed evidence; agent: codex (codex)

- 2026-09-13 (agent: claude) lesson: [[drive-full-text-search-misses-archives-crawl-zips-and-mail-stores-locally]] - Digisel Drive crawl recovered Apr 2024-Mar 2025 Wise CSV from an unindexed 10.6 GB zip; 557 ledger rows added locally.

- 2026-09-17 (agent: claude) lesson: [[reuse-gate-before-building-on-an-existing-series-basis-e6-duplication-2026-09-17]] - E6 materializer had re-implemented the Keepa series basis (point type, instant parser, as_of_visible); refactored onto keepa_history_series + the E0 contract dataset id, six-market hashes unchanged; rule: reuse gate before the first line, 'rename of' means extend
- 2026-09-17 (agent: claude) addendum: [[reuse-gate-before-building-on-an-existing-series-basis-e6-duplication-2026-09-17]] - yousell-admin (E:/yousell-admin_MIGRATED) holds Chronos-2 (_DirectChronos2Pipeline, Chronos2Pipeline, amazon/chronos-2) and AutoGluon trainer donors under services/modal-stubs/forecasting/; reuse gate must run across sibling repos
- 2026-09-17 (agent: claude) audit: [[reuse-gate-before-building-on-an-existing-series-basis-e6-duplication-2026-09-17]] - full E: drive reuse audit, 191 donors / 6 sources for the Phase E/F/G queue; record in the roadmap overlay (REUSE_AUDIT_20260917.md); manifest+builder pattern, agents briefed with card texts
- 2026-09-18 (agent: claude) lesson: [[port-donor-engines-under-a-typed-contract-e7-e9-2026-09-18]] - E7 Chronos-2 and E9 AutoGluon ported from yousell-admin under the Phase-E contract; three real-run failures unit tests could not see (E1 unique key, prediction length from the fastest cadence, CPU time budgets)
- 2026-09-18 (agent: claude) note: /ecosystem-report is not an installed skill on the PC; the founder's 'full & final Completion Overlay' was delivered as a manifest+builder compound-AI matrix (platforms x 117-variable data matrix x C1-C11 confounders) rendered in teal on the roadmap board; rfm_score is comparison-only in the v1.8 contract
- 2026-09-18 (agent: claude) incident: [[cleanup-deleted-junction-targets-behind-project-reports-2026-09-18]] - a parallel cleanup session rm -rf'd the E: folder behind seven project junctions; restored from git + the D worktree's staged runtime copies; two never-tracked folders and post-09-15 runtime writes lost

## [2026-09-19] lesson | Recovery QA: forecast-origin, leaderboard and runtime checks | [[20260919-codex-forecast-origin-and-runtime-recovery-qa]] | agent: codex (codex)

## [2026-09-19] lesson | Real backend contracts and internal validation
agent: codex — [[20260919-real-forecast-backend-contract-and-internal-validation-qa]] — complete gates do not replace actual API and internal split QA.

## [2026-09-20] lesson | Native spreadsheet recalculation checks
Captured [[2026-09-20-spreadsheet-native-recalculation-check]] with no client financial data. agent: codex (codex)

## [2026-09-20] lesson | Receipt channel and ownership
Captured [[2026-09-20-bank-receipt-channel-and-ownership]] without client financial data. agent: codex (codex)

## [2026-09-21] lesson | Workflow isolation and numeric proof
agent: codex — [[20260921-workflow-fixture-vs-tenant-and-numeric-proof]] — independent local counterexamples; source reuse and model routing recorded.

## [2026-09-22] lesson | Cross-repo pins hash LF-normalised committed blobs
agent: claude — [[cross-repo-pins-hash-lf-normalised-committed-blobs]] — W15 re-pin per FD-W1a-3; repro by hashing all historical blobs raw/LF/CRLF.
- 2026-09-23 — lesson: [[pre-migration-tests-assert-the-migration-has-not-run]] (S42 llm-router migration; RED/GREEN control split, run-scoped idempotency, sandboxed CLI roots) — agent: claude
- 2026-09-23 — agent: claude — P4.5 65-workflow output contract: matrix (0/65 OUTPUT_PROVED, 49 CODE_GAP, 16 DATA_GAP) + output gate handed to Codex Sol. Lesson: [[output-proof-needs-a-delivery-surface-not-a-producer-receipt]]
- 2026-09-23 — lesson: [[order-invariants-must-be-stamped-by-whatever-orders-the-events]] (S42 router ledger R-12 race; stamp inside the lock, deterministic interleaving control, re-entrant lock) — agent: claude
- 2026-09-23 — agent: claude — P4.5 live-mode correction after Codex Sol CODE_FAIL: blacklist -> positive allowlist, 408/504 false positives closed, handed back for re-QA. [[output-proof-needs-a-delivery-surface-not-a-producer-receipt]]
- 2026-09-23 — lesson update: [[order-invariants-must-be-stamped-by-whatever-orders-the-events]] gains the sequel (changing a field's source breaks its consumers; S42 receipt month rollover) — agent: claude
- 2026-09-23 — lesson update: [[order-invariants-must-be-stamped-by-whatever-orders-the-events]] gains the third defect (failed __enter__ owns its own unwind; assert lock ownership with a competitor thread, not a flag) — agent: claude
- 2026-09-23 - agent: claude - P4.5 delivery QA correction after Codex Sol CHANGES_REQUIRED: fail-closed sibling bound (51st-row collision) + redaction across every projected text field; 1486/1486, gate 71/71. [[output-proof-needs-a-delivery-surface-not-a-producer-receipt]]

- 2026-09-24 agent: claude — lesson [[num-string-parsing-lets-infinity-into-gbp-outputs]] (Lane G CRM currency/FX fail-closed guards, M42/M43)
- 2026-09-25 · agent: claude · lesson: translate-templates-not-instances-catalogue-localisation-collapses-to-a-glossary-plus-renderer (Envision Connect NL localisation R&D, project amazon-dropship-scoring)
- 2026-09-26 - lesson: [[qa-handover-commands-and-hashes-must-reproduce-current-source]] (literal replay exposed unsupported CLI and stale package hash; partial acceptance preserved clean code paths) - agent: codex
- 2026-09-27 - lesson: [[polylang-csv-translation-groups-do-not-attach-pre-existing-source-products]] (live Dutch WooCommerce import; 10/10 explicit links verified before publication) (codex)
- 2026-09-27 - lesson: [[audit-localized-content-gates-in-target-url-context]] (Dutch URL gate differed from default WP-CLI context; 648 product copies audited) (codex)
- 2026-09-27 - lesson: [[locale-scoped-storefront-caches-and-curated-home]] (theme2exsel live homepage repair; locale cache isolation and approved IT curation) - agent: codex
- 2026-09-28 - lesson: [[multilingual-legal-drafts-need-source-hash-and-unpublished-readback]] (31-locale Exsel policy review; 279 WordPress drafts, independent readback, no publication) (codex)
- 2026-09-28 - lesson: [[20260928-gated-footer-content-must-reflow]] (theme2exsel footer reflow, 62 live layout checks, official Envato gate disposition) (codex)
- 2026-09-28 - lesson: [[20260928-version-theme-assets-after-deployment]] (theme2exsel CSS cache-bust, 32 locale paths, 279 legal links, browser computed-style proof) (codex)
- 2026-10-02 - lesson: [[20261002-live-funnel-gates-need-end-to-end-runtime-proof]] (Amazon B2B live 0084-0086, writer proof, shadow baseline) (codex)

- 2026-10-06 agent: claude — lesson: tie document reconciliations to the bank line by line (Fairfields re-audit).

- 2026-10-09 lesson: hidden-browser-tab-deploys-need-fresh-load-proof (amazon-dropship-scoring, DHL sheet slice E). agent: claude
- 2026-10-09 - lesson: [[20261009-identifier-redaction-checks-must-be-semantic]] (DHL Sheet slice G; distinguish account identifiers from numeric substrings inside hashes) - agent: codex (codex)

- 2026-10-09 amazon-dropship-scoring DHL sheet slices E-G shipped (23b8b90b, de75d3ad, b7f3aaa0): direct supplier->UK routing, EPN pallets, customs for Envision as importer/exporter (DDP, PVA, manufacturerCountry required by DHL). Lesson: Apps Script editor saves of several quick model edits can persist partially - apply one whole-model replacement and fresh-load verify. agent: claude
- 2026-10-10 - lesson: [[theme-main-snapshot-does-not-prove-pr-merge-or-live-release]] (theme2exsel session refresh; main 14cb31b7, PR and live release separated) (codex)
- 2026-10-10 - lesson: [[20261010-destination-offer-schema-is-not-offer-evidence]] (A5 T0/T1 audit; source authority, identifier grain and live receipt reconciliation) - agent: codex
- 2026-10-10 - lesson: [[20261010-polylang-page-edits-must-preserve-localized-slugs]] (theme2exsel; Polylang-off title edits renumbered 270 policy slugs, repaired and verified 279 routes) - agent: codex
- 2026-10-10 | agent: claude | lesson | yousell | US seller-education funnel: guide-dont-operate model and claims firewall
- 2026-10-10 | agent: claude | lesson | yousell | yousell-admin funnel build: governance gates and scaffold-not-wired traps

- 2026-10-11 agent: claude — lesson: [[rclone-drive-preflight-size-via-local-index-sharing-via-lsjson-metadata-never-rclone-size-on-500k-item-trees]] (Drive encryption read-only preflight, workspace C:/rclone/encryption-review-20261011)
- 2026-10-12 | agent: claude | lesson | yousell | Multi-agent build with independent Codex QA: what broke and what held

## [2026-10-12] lesson | Digital Mindset public portfolio boundaries
Captured founder-authoritative public naming and workflow-to-client-value boundary; see [[20261012-digital-mindset-public-portfolio-boundaries]]. (codex)

## [2026-10-13] lesson | Operational evidence before product positioning
Captured workbook-based solution-selection and approval boundaries; see [[20261013-workbook-operational-evidence-before-product-positioning]]. (codex)

## [2026-10-13] lesson | Global client copy and VA workflow boundary
Recorded worldwide service, separate brochure purposes, source-based VA task replacement and spacing QA; see [[20261013-global-client-copy-and-va-workflow-boundary]]. (codex)

- 2026-10-13 · agent: claude · lesson: [[20261013-print-pdf-from-html-flex-children-hide-overflow]] (Digital Mindset brochure v2 rebuild, HTML→PDF overflow probe)
- 2026-10-13 | agent: claude | lesson-addendum | yousell | Commit gate: patch generation, worktree ownership, host artefacts, GH007
- 2026-10-13 agent: claude — lesson [[nested-codex-exec-sessions-must-name-the-supported-model]] (amazon-b2b, Codex nested QA model-hunt)
- 2026-10-13 agent: claude — lesson [[railway-startcommand-in-railway-toml-overrides-the-docker-cmd]] (amazon-b2b, PR #48)
- 2026-10-13 agent: claude — lesson [[a-codex-session-blocked-by-a-hook-is-not-dead-check-the-log-before-relaunching]] (global, conflict control)
- 2026-10-13 agent: claude — lesson [[a-pinned-count-lives-in-more-places-than-the-test-that-reports-it]] (amazon-b2b, CI migration gate)
- 2026-10-13 agent: claude — lesson [[absence-of-a-receipt-in-the-checkouts-you-looked-at-is-not-evidence-of-absence]] (amazon-b2b, plan compliance QA)

- 2026-10-13 · agent: claude · synthesis: [[exsel-ai-platform-public-safe-architecture-map]] (functional map of the Exsel.ai iPaaS as built, with the publish boundary; drawn into the portfolio p4 architecture page)
- 2026-10-13 · agent: codex · lesson: [[static-bearer-clients-must-follow-control-plane-auth-contract-migrations]] (Amazon-B2B FMS JWT client repair and fail-closed QA) (codex)

- 2026-10-13 · agent: claude · source: [[20261013-market-figures-for-digital-mindset-investor-profile]] (sourced market figures for the investor profile; avoid list)
- 2026-10-13 · agent: codex · lesson: [[20261013-live-monitor-adapters-normalize-boundaries]] (Amazon-B2B System Execution Ladder source adapters)
- 2026-10-13 · agent: codex · lesson: [[20261013-generated-svg-and-receipt-push-need-two-boundaries]] (Amazon-B2B ladder CRM SVG and idempotency QA) (codex)
- 2026-10-13 · agent: codex · lesson: [[20261013-byte-budget-receipts-must-reconcile-the-post-budget-set]] (Amazon-B2B Keepa bridge budget/provenance QA) (codex)
- 2026-10-17 · agent: claude · lesson: [[superdrugs-meta-tiktok-ad-clean-up-hidden-stale-surfaces-seo-alt-text-metafield-blocks-theme-defaults-and-qa-convergence]] (superdrugs.pk Meta/TikTok ad clean-up: stale SEO/alt/metafield/theme surfaces, claim-class scanning, 13 Codex QA passes)
- 2026-10-17 · agent: claude · lesson: [[shopify-handle-renames-need-explicit-redirects-and-a-qa-snapshot-must-postdate-the-change-superdrugs-round-4]] (superdrugs round 4: handle renames need redirects; QA snapshot must postdate changes; review executor drafts)
- 2026-10-17 agent: claude | lesson | Fulfillable/Mintsoft API + Woo connector + Apps Script Monaco load [[fulfillable-mintsoft-api-woocommerce-connector-setup-and-loading-apps-script-via-monaco]]
- 2026-10-18 agent: claude | lesson | FMS Daily FMS option C: pooler-safe budgets, first-build grants, explicit CSV truncation, clean-HEAD test baseline [[pooler-safe-statement-budgets-first-build-grants-and-explicit-csv-truncation-fms-daily-fms-2026-10-18]]
- 2026-10-18 · agent: codex · lesson: [[generated-json-projections-on-windows-must-preserve-repository-newlines]] (mig92 migration graph projection newline QA) (codex)
- 2026-10-19 agent: claude | lesson | Serverless pool reuse: never end a borrowed pool; prepare:false blocks pipelining (CRM web PERF-POOL-REUSE) [[serverless-pool-reuse-never-end-a-borrowed-pool-prepare-false-blocks-pipelining]]
- 2026-10-19 agent: claude | lesson | Serverless pool reuse: never end a borrowed pool; prepare:false blocks pipelining (CRM web PERF-POOL-REUSE) [[serverless-pool-reuse-never-end-a-borrowed-pool-prepare-false-blocks-pipelining]]
- 2026-10-21 agent: claude | lesson | A precedence gate needs an automatic producer for every prerequisite receipt or it deadlocks the automation (Amazon-B2B ladder, L0 auto-receipt fix) [[a-precedence-gate-needs-an-automatic-producer-for-every-prerequisite-receipt-or-it-deadlocks-the-automation]]
- 2026-10-21 · agent: codex · lesson: [[optional-control-table-needs-an-explicit-absence-boundary]] (Amazon-B2B funnel admin controls Part A) (codex)
- 2026-10-21 · agent: codex · lesson: [[audit-history-needs-one-writer-across-api-and-migration]] (Amazon-B2B funnel admin controls Part B) (codex)

## [2026-10-23] lesson | Safe repository and worktree maintenance
agent: codex. Recorded atomic original preservation, immutable restores, branch equivalence checks, and separation of scheduled-job state from inactive development cleanup. Evidence: C:/q/repo-cleanup-20261023-273680.

## [2026-10-24] lesson | Drive trash restore identity before writes
- agent: codex
- Captured immutable manifests, preallocated folder IDs, parent barriers, and process-death/mutation QA. Live restore remains untested.

## [2026-10-24] lesson | Parallel Drive recovery verification (codex)
agent: codex; bounded parallel reads preserve all checks; same GET count and sample bytes; live dry run 66.3s to 21.1s; future writes remain untested. [[drive-trash-restore-persist-identity-before-write]] (codex)

## [2026-10-24] lesson | Raw byte pins and missing historical QA evidence (codex)
agent: codex; accepted narrow offline revalidation policy, original E2/E3 custody remains unproven; complete precommit/postcommit QA PASS at published feab5cf. [[raw-checkout-byte-pins-and-missing-historical-qa-evidence]] (codex)

- 2026-10-24 — agent: codex — 20261024-funnel-offline-audit: recorded tier/production-eligibility separation and dependency-aware offline QA evidence; [[20261024-funnel-offline-audit]].

## [2026-10-24] lesson | Full request scope is not acquired coverage

agent: codex. Captured independent five-provider partial-snapshot QA; unresolved cache/origin/import defects and missing live proofs remain BLOCKED. [[five-provider-frozen-oracles-and-partial-coverage-cache]].

- 2026-10-24 — agent: codex — Five-provider authorized repair: prewire identity validation, independent closures, 258 affected tests; full business/live acceptance remains BLOCKED. [[five-provider-frozen-oracles-and-partial-coverage-cache]].

- 2026-10-24 — agent: codex — Twelve-test acquisition repair; immutable assertions, primitive revalidation, cancellation custody and per-field batch identity. Offline12PASS/affected286PASS; broader19FAIL/liveproofunaccepted. [[five-provider-frozen-oracles-and-partial-coverage-cache]].

- 2026-10-24 | agent: codex | final19 bounded acquisition/status-contract review; original assertions preserved, live acceptance separate. Evidence: C:/q/f5execution-20261024/CODEX_FINAL19_REPORT.md

- 2026-10-24 | agent: codex; reviewer: claude | independent final19 QA:9/9 actual-contract gate and52 targeted tests pass; five findings, confirmed ASIN-held-readback blocker; no source edits or acceptance. Evidence: C:/q/f5claude19/cli/CLAUDE_REVIEW.md

## [2026-10-24] lesson | Funnel audit false-positive correction
agent: codex — [[funnel-audit-producer-contracts-and-entrypoints]]; verified actual delivery and producer semantics, retained 48 failures without treating them as 48 production defects.

- 2026-10-25 | agent: codex; reviewer: claude | five QA repairs: ASIN canonical readback, raw-authoritative empty cache, scope freshness, pre-factory validation, observed billing and shared provenance; live acceptance separate. Evidence: C:/q/f5fivefix-20261025/FINAL_REPORT.md

- 2026-10-25 | agent: codex; reviewer: claude | verified subset reuse + per-ASIN custody diagnostics; explicit market/store overrides ambient defaults; missing-row routing safe; full-order failures fixed without assertion changes. Evidence: C:/q/f5fr25/FINAL_REPORT.md

## [2026-10-25] lesson | Funnel48 document/host classification
agent: codex — [[funnel-failure-classification-needs-policy-and-host-provenance]];45 stale tests,3 host assumptions, no code defect established by these48 causes; no repairs executed.

- 2026-10-25 | agent: codex | [[execution-proof-counters-and-fresh-readiness]]: seven no-provider controls verify readiness/pin repairs; real local effects expose observer false-zero channels, acceptance withheld pending repair. Evidence: C:/q/f5op25a/OBSERVER_REVIEW.json

- 2026-10-25 | agent: codex | [[funnel-inventory-must-verify-metadata-and-dependency-closure]]: independently reproduced false STABLE metadata tamper and real dependency omissions; bounded correction required, final repair acceptance pending. (codex)

- 2026-10-25 | agent: codex | F5-COMMAND-ACCEPTANCE-20261025-01 | Captured provider scope raw-readback, paginated custody, route headroom and native libpq admission controls; code QA remains separate from BLOCKED operational acceptance. [[provider-scope-readback-and-libpq-boundaries]]

- 2026-10-25 | agent: codex | F5-COMMAND-ACCEPTANCE-20261025-01 | Added per-field context preservation and explicit Rainforest search/category acquisition lesson.

- 2026-10-25 agent: codex — captured Funnel JSON QA coverage/privacy-filter coupling and evidence-based withdrawal of tracked-template host hypothesis; repair acceptance pending.

- 2026-10-25 agent: codex — JSON QA/privacy lesson metadata corrected; reindex/graph/lint succeeded (399 pages, 0 errors). Shared-brain changes remain uncommitted.

- 2026-10-25 | agent: codex | F5-APPLY-VERIFIED-FIXES-20261025-03 | [[provider-proof-null-vectors-held-timestamps-and-final-verdicts]]: validated NULL-vector handling, actual held timestamp provenance and absolute final-line verdict matching; operational acceptance remains separate. (codex)

- 2026-10-25 | agent: codex | F5-APPLY-VERIFIED-FIXES-20261025-03 | Added native factory actual-result/cache checks after independent bypass reproduction; two real readonly importer runs retain unobserved git child limitations. [[provider-proof-null-vectors-held-timestamps-and-final-verdicts]] (codex)

- 2026-10-25 | agent: codex | Captured required-path AST containment escape, Linux7case proof, and DrvFS mode distinction; Funnel acceptance still pending.

- 2026-10-25 | agent: codex | AP90-RECOVERY-20261025-CODEX-5A9A9568 | [[2026-10-25-apify90-acquisition-proof]]: captured actual request wiring, child-only env loading, authoritative dataset completion, independent source/readback joins and immutable zero-exit rerun proof; live acceptance remains evidence-gated. (codex)

- 2026-10-26 | agent: codex | AP90-RECOVERY-20261025-CODEX-5A9A9568 | Captured independently proved structured-product identity, non-circular applicability, published array-schema adjudication, and linear-redaction lessons. Live acceptance remains NOT_GRANTED. See wiki/lessons/2026-10-25-apify90-acquisition-proof.md.

## [2026-10-26] lesson | Envision operational pages, cache boundaries and inbox evidence (codex)

- 2026-10-26 | agent: codex | 20261026-envision-payment-bridge-staging: Exsel Payment Bridge installed inactive on Envision; Stripe/PayPal preserved; source/pin provenance verified before packaging.

## 2026-10-26 ingest | EU-Shipments Slovakia — agent: codex
Indexed official Slovakia service page; Senec city confirmed, full receiving address absent. Production API authorized; POD inactive.

## 2026-10-26 audit | Envision COD coverage — agent: codex
Verified warehouse17/client3713,29courier rate cards,11COD countries. Bridge activated; Stripe/PayPal active; actual POD acceptance incomplete.

## 2026-10-27 configure | Envision existing payment gateway — agent: codex
Connected existing gateway for11-country ceiling, preserved Stripe/PayPal settings, verified signed transport. Customer POD remains HIDE pending original readiness inputs; no payment source duplicated.

## 2026-10-27 repair | Keepa acquisition/coverage handoff - agent: codex
Separate successful saved product acquisition from optional completeness;175focused PASS; one broader pre-existing landing failure retained. Evidence:C:/q/media360-fix-20261027/BEFORE_AFTER.json.

## 2026-10-27 stage | Envision carrier contact API — agent: codex
Reused existing transport; fixed current AWB field parsing, staged authenticated contact evidence, left activation off.496backendtests passed and independentQAapproved.

## 2026-10-27 architecture | ITScope FMS and Media360 - agent: codex
Verified supplier ingestion, slim offer grain, spine and Media360 admission boundaries; created additive implementation plan. FMS 231 pass; Amazon/Media360 823 pass, 2 skip, 1 retained baseline failure. No integration deployed.

## [2026-10-27] lesson | [[20261027-wordpress-editor-save-and-domain-backup-preservation]] — agent: codex; verified Viral Bargains migration and captured editor-save, backup-preservation, and URL-replacement lessons. (codex)

## [2026-10-27] lesson | Envision remaining launch QA
agent: codex — [[20261027-envision-shortcode-forms-and-prepaid-launch-gates]]; shortcode tracking repair, explicit POD hold, prepaid preservation, fresh mail delivery, quote-only UK/PK, and separate transaction/VIES acceptance gates.

## 2026-10-27 lesson | Audit guard lifetime - agent: codex
Retain generator context managers beyond activation and probe after return. Corrected helper; earlier v3 run isolation remains unproven. Evidence: C:/q/a27/GUARD_FINDING.json; [[audit-guards-must-survive-startup]].

- 2026-10-27: UK GBP base migration and prepaid QA; POD off, delivery-feed and stock policy pending, transaction tests last. ENVISION-UK-GBP-QA-20261027-11; agent: codex. (codex)

## 2026-10-27 lesson | Failed-case adjudication - agent: codex
[[20261027-failed-case-adjudication-needs-source-authority]]; exact-case contract review, protected approvals and agent-response provenance. Static review only; no application or adapter changes.

## 2026-10-27 QA | ITScope strategy independent Claude audit - agent: codex
Claude checked all12steps and19boundaries, completed external FMS source review. Feasible/needs revision; Codex verified and qualified findings. No integration changes. Report: amazon-dropship-scoring/qa/itscope-strategy-claude-20261027/REPORT.md.

## 2026-10-27 QA | ITScope R2 plan re-audit - agent: codex
[[20261027-itscope-fms-media360-integration-boundaries]]: prior accepted findings incorporated; Claude all12steps/19claims/12closures, 10 remaining design gaps, HOLD before coding; 43 source pins unchanged. (codex)

## 2026-10-27 QA | ITScope final plan closure - agent: codex
[[20261027-itscope-fms-media360-integration-boundaries]]: R3 final Claude audit, F1-F6 amended as R3.1/source-verified by Codex; exact hash boundary retained, no further Claude round or coding; live gates remain. (codex)

- 2026-10-27: Native bank-transfer configuration corrected and freshly verified; no orders or emails created. Financial identifiers redacted. ENVISION-BANK-DETAILS-20261027-12; agent: codex. (codex)

## 2026-10-27 QA | ITScope evidence storage - agent: codex
[[20261027-itscope-evidence-storage-sequential-qa]]: sequential independent review closed replay/type/count/memory/tenant-test defects;59 disposablePG tests pass. Full integration remains in progress, activation off. (codex)

- 2026-10-27: Closed Trade Store API price bypass, retained native nonce basket refresh and corrected theme/native terms ID collision.42+39 cases and live browser/API evidence pass. Shipping and transaction acceptance remain open. ENVISION-RESUMED-QA-20261027-13; agent: codex. (codex)

## 2026-10-27 QA | ITScope canonical identity and concurrency - agent: codex
[[20261027-itscope-original-identity-proof-and-catalog-lock]]: original scoped identity proof, verified aliases, safe deactivation, consistent locks and real PostgreSQL interleavings; implementation still in progress/default-off. (codex)


## 2026-10-27 QA | Sequential repair evidence - agent: codex
[[20261027-sequential-repairs-require-effective-negative-fixtures]]: seven individually committed repairs accepted for13originalselectedcases; all9pre/post gates and82protectedhashes verified. Locale/Babel repair is still in progress.

## 2026-10-27 QA | ITScope commercial staging and clock ties - agent: codex
[[20261027-itscope-component-ties-and-staging-proof]]: equal-clock expiry conflicts, scoped immutable proof, READ COMMITTED/provider reuse, genuine role negatives and staging/pruning preservation;695tests pass, full integration remains in progress/default-off.

## 2026-10-27 QA | ITScope Direct raw evidence - agent: codex
[[20261027-itscope-source-lanes-raw-lineage-and-bounded-replay]]: source-kind audit/preflight, exact artifact/version provenance, meaningful controls, bounded waits/replay and actual retention locks;1024tests pass, full integration remains in progress/default-off.

- 2026-10-27 agent: codex — Captured 20261027-itscope-original-clock-sealed-replay-and-authority-locks; offline ITScope gates0079-0103; full integration still in progress.

## [2026-10-28] lesson | ITScope immutable purchase history coverage

agent: codex — Captured [[20261028-itscope-history-coverage-and-effective-regressions]] from gates0104-0121: integration-wide source coverage, indexed history, real negative facts, whole-raw replay budgets and killed NOWAIT-removal mutation. Full integration remains IN_PROGRESS/default off.
