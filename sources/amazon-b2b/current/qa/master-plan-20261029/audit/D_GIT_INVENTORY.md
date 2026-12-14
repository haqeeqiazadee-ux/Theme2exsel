# D - Git inventory, Amazon-B2B / Exsel platform code on this PC

Generated 2026-10-29, strictly read-only (no fetch/checkout/stash/prune; `GIT_OPTIONAL_LOCKS=0`). "Merged" is measured against the **local ref `origin/main`** of each repo as it exists now (not fetched during this audit). Companion files: `D_GIT_INVENTORY.csv` (one row per checkout) and `D_GIT_BRANCHES.csv` (one row per local/remote branch ref).

## 1. Summary

- Checkouts scanned: **61** (Amazon-B2B: 15, ORPHAN_STUB: 19, Scraper-app: 3, no-remote: 6, other: 6, unified-agentic-ai-platform-roadmap: 12). 19 are orphaned worktree directories whose git metadata is gone (section 5).
- **R1 Amazon-B2B primary checkout is stale and dirty:** local `main` = `f98794ef` (2026-10-26) is **58 commits behind `origin/main`** (tip 2026-10-29 09:59 UTC); 29 modified + 81 untracked paths; **7 stashes** (shared by all 14 Amazon-B2B worktrees).
- Amazon-B2B has 198 local heads and 133 remote-tracking refs; 15 worktrees (primary + 14 linked). Only **6 open PRs** (all draft, oldest 2026-09-26, none newer than 2026-10-09).
- Scraper-app: primary `main` = `origin/main` = `e251cde` (2026-10-26, five-provider acquisition). `feat/provider-adapters-final` is merged (PR #11). 0 unmerged local branches. But **17 orphaned `E:/q/scraper-s*` worktree dirs** (S12-S19 builder lanes) lost their git metadata and hold files not in any branch.
- unified-agentic-ai-platform-roadmap: `main` = `origin/main` = `c7ee7d8` (2026-10-20). 12 worktrees; unique commits only on `feat/spine-s8-recon` (local-only), four local `claude/unified-*` branches (1 in open PR #1), and `claude/stoic-planck-7mctai` (open PR #4).
- Note: `C:/Users/PC/Scraper-app-verified` is a junction to `E:/Scraper-app-verified_MIGRATED`; listed once under the C: path. Its primary checkout carries 5 modified + 139 untracked paths (mostly `services/feed-management/tests`).
- Caveat on method: "ahead" counts are ancestry-based; squash/rebase-merged branches show as ahead. `patch_unique_vs_main` (git cherry, patch-id) and the PR cross-reference (merged PR with same head branch) are given to separate real unmerged work from squash-merged noise.

### Branch-ref status by repo (local + remote-tracking refs, excluding main)

| Repo | refs | ancestor of origin/main (merged) | ahead of main | ahead, no PR | ahead, local-only (never pushed) |
|---|---|---|---|---|---|
| Amazon-B2B | 328 | 263 | 65 | 49 | 17 |
| Scraper-app | 15 | 14 | 1 | 0 | 0 |
| unified-agentic-ai-platform-roadmap | 36 | 28 | 8 | 5 | 3 |

## 2. GitHub PRs (read-only `gh pr list`)

### Amazon-B2B: open
```
43	theme2exsel: the page builder serves any product, not only the reference printer	claude/pdp-general-20261009	DRAFT	2026-10-09T10:04:04Z
42	Manufacturer-site documents lane for the T0/T1 documents gaps	claude/docs-lane-20261008	DRAFT	2026-10-08T20:44:05Z
38	DHL quote script for the Price Negotiation tab: verified live on the DHL sandbox	claude/eloquent-heisenberg-2cs6ea	DRAFT	2026-10-07T17:14:14Z
32	crm-sync image: ship amazon_fee_leaf_categories.json + amazon_us_fba_2026.json for product_funnel	claude/vibrant-dijkstra-qxc6li	DRAFT	2026-10-06T11:57:53Z
10	config: provision founder queue signer (public key only)	founder-key-provision	DRAFT	2026-09-26T20:18:43Z
2	Theme localization R4 repair and RunPod job kit (draft)	claude/l10n-continuation-2026-09-26	DRAFT	2026-09-26T10:00:44Z
```
### Amazon-B2B: last merged (limit 30)
```
133	chore: task code log TASK-062 (MOQ FMS supplier cost, #132)	tasklog/062-moq-fms-cost	MERGED	2026-10-29T09:52:52Z
132	feat(dhl): MOQ supplier cost from FMS (EU xF_EU via Den Haag; UK +13% VAT, UK to UK)	feat/moq-fms-cost	MERGED	2026-10-29T09:35:59Z
131	Deploy receipt + task code log TASK-061 (customer lookup, #130)	tasklog/061-customer-lookup	MERGED	2026-10-28T14:52:19Z
130	Customer delivery address from Customer Search for DHL quotes; warehouse default	feat/customer-delivery-lookup-20261028	MERGED	2026-10-28T14:33:04Z
129	Task code log: TASK-060 (VAT Calculator HMRC import VAT, #128)	tasklog/060-vat-hmrc	MERGED	2026-10-28T13:35:04Z
128	DHL VAT link: VAT Calculator import VAT on HMRC basis	dhl/vat-calc-hmrc-20261028	MERGED	2026-10-28T13:25:29Z
127	Task code log: TASK-059 (MOQ route #125, HMRC import VAT #126)	tasklog/059-moq-route-vat	MERGED	2026-10-28T12:20:07Z
126	DHL MOQ: import duty, VAT and taxes on Reduced Price R (HMRC import-VAT basis)	dhl/moq-hmrc-vat-20261028	MERGED	2026-10-28T12:07:47Z
125	DHL MOQ: route Den Haag (Envision Connect) -> Bury St Edmunds IP33 3YB	dhl/moq-route-20261028	MERGED	2026-10-28T11:08:01Z
124	Task code log: TASK-058 (MOQ module, #123)	tasklog/058-moq	MERGED	2026-10-28T10:38:21Z
123	DHL: MOQ for the Product Metadata catalogue (founder MOQ formula on VAT Calculator net GP with real DHL quotes)	dhl/moq-20261028	MERGED	2026-10-28T10:30:44Z
122	docs(task-log): TASK-057 split package dimensions (#121)	claude/task-log-057-20261027	MERGED	2026-10-27T17:20:44Z
121	feat(dhl-sheet): package size as three Keepa-style columns; row 15 corrected	feat/dhl-split-dimensions	MERGED	2026-10-27T17:07:49Z
120	docs(task-log): TASK-056 DHL carton packing (#119)	claude/task-log-056-20261027	MERGED	2026-10-27T16:00:52Z
119	fix(dhl-sheet): pack units into master cartons (one DHL piece per unit overpriced every quote)	fix/dhl-carton-packing	MERGED	2026-10-27T15:54:27Z
118	docs(handover): sheet restore addendum (C925e quoted, sharing restricted, Axro Hamburg)	claude/sheet-handover-addendum-20261027	MERGED	2026-10-27T11:56:50Z
117	docs(handover): IT Sales Lead Tracker restored and reconnected (2026-10-26/27)	claude/sheet-restore-handover-20261027	MERGED	2026-10-27T11:31:29Z
116	chore(migrations): re-parent and record applied 0101	codex/mig0101-reparent-apply-20261021	MERGED	2026-10-21T13:35:37Z
115	feat(funnel): admin-controlled tier controls (part A)	codex/funnel-admin-controls-a-20261021	MERGED	2026-10-21T12:55:27Z
114	feat(crm): funnel tier controls page and API (part B)	codex/funnel-admin-controls-b-20261021	MERGED	2026-10-21T12:45:44Z
113	feat(funnel): promote net-gain rule into tiering	codex/net-gain-tiering-20261021	MERGED	2026-10-21T12:20:55Z
112	chore(controls): retire signed controls v1 and v2	codex/trust-min-version-3-20261021	MERGED	2026-10-21T12:08:33Z
111	Reconcile runtime checkout gate and P2P path overrides	codex/runtime-checkout-changes-20261021	MERGED	2026-10-21T11:44:39Z
110	feat(funnel): per-market gain floors = media spend + cushion	codex/funnel-gain-floors-20261021	MERGED	2026-10-21T11:25:20Z
109	fix(spine): QA round-2 fixes for Keepa, outbox, market, scheduler and receipts + real-PG defects	feat/spine-s5-integration	MERGED	2026-10-20T14:14:34Z
108	feat(spine): CRM integration - Keepa QA fixes, outbox, market cost/rank/tier, scheduler, source receipts	feat/spine-s4-integration	MERGED	2026-10-20T11:09:54Z
107	feat(spine): C06-16 managed-job scheduler (default disabled)	feat/spine-s4-sched	MERGED	2026-10-20T10:52:41Z
106	feat(spine): C06-04 Keepa ingestion with durable lease, token admission and retained observations	feat/spine-w4-keepa-ingest	MERGED	2026-10-19T22:17:32Z
105	feat(proxy): spine-call path, job-id/usage extraction, Rainforest and AI-platform providers	feat/spine-s3-providers	MERGED	2026-10-19T21:16:26Z
104	feat(spine): S2 CRM executor mode + C06-01/02 receipt contract and canonical identity	feat/spine-crm-s2-w1	MERGED	2026-10-19T21:16:23Z
```

### Scraper-app: open
```
5	SaaS repair: Apify-style dashboard and deployment fixes	saas-repair	DRAFT	2026-06-22T20:13:04Z
```
### Scraper-app: last merged (limit 30)
```
11	feat(adapters): five provider adapters on one contract	feat/provider-adapters-final	MERGED	2026-10-22T13:40:44Z
10	fix(fms): strict-ingress round 2 (re-QA findings, flag off)	fix/spine-s5-w2a	MERGED	2026-10-20T13:39:09Z
9	fix(fms): QA findings F01-F06 on the strict ingress (flag off)	fix/spine-w2a-qa-findings	MERGED	2026-10-20T11:11:44Z
8	feat(fms): C06-03 per-source version receipts, typed quarantine, scoped-identity admission (flag off)	feat/spine-fms-receipts	MERGED	2026-10-19T21:37:31Z
7	Integrate historical platform coverage audit and lessons	codex/merge-scraper-lessons-20260925	MERGED	2026-09-25T08:31:12Z
6	Align Amazon router tests and docs with Keepa-first policy	claude/scraper-router-policy-20260921	MERGED	2026-09-25T08:11:06Z
4	Audit report generation 6105216387739620379	audit-report-generation-6105216387739620379	MERGED	2026-06-19T08:06:12Z
3	Audit report generation 6105216387739620379	audit-report-generation-6105216387739620379	MERGED	2026-06-18T14:06:53Z
2	Audit report generation 6105216387739620379	audit-report-generation-6105216387739620379	MERGED	2026-06-18T13:01:38Z
1	Generate QA Audit Report and Stabilize Test Suite	audit-report-generation-6105216387739620379	MERGED	2026-06-16T19:19:43Z
```

### unified-agentic-ai-platform-roadmap: open
```
4	p2p: resolve PS-06 from the ranked enrichment row when a candidate has no B2B lead row	claude/stoic-planck-7mctai	DRAFT	2026-10-03T17:32:31Z
1	Integrate unified runtime security and output evidence hardening	claude/unified-combined-20260921	DRAFT	2026-09-25T08:14:44Z
```
### unified-agentic-ai-platform-roadmap: last merged (limit 30)
```
14	feat(spine): executor produces a passport from CRM rows; never strands a command (S8 rows + recon)	integ/spine-s8	MERGED	2026-10-20T18:01:17Z
13	feat(executor): ship the canonical Exsel data matrix artifact	feat/spine-matrix-artifact	MERGED	2026-10-20T15:37:48Z
12	feat(spine): wire registry adapters into the executor; Rainforest USD per credit	feat/spine-s6-wire	MERGED	2026-10-20T14:27:00Z
11	feat(spine): route registry wave 2 - 98 guarded routes from cited evidence	feat/spine-s5-routes2	MERGED	2026-10-20T13:46:10Z
10	feat(spine): S3 receipts consumption and data-matrix route registry	feat/spine-s3-integration	MERGED	2026-10-20T11:10:18Z
9	feat(spine): PostgreSQL command-store adapter for the executor register	feat/spine-s4-pg	MERGED	2026-10-20T10:55:16Z
8	fix(container): drop Dockerfile VOLUME (Railway rejects it)	fix/dockerfile-no-volume	MERGED	2026-10-20T09:56:56Z
7	feat(spine): bind the executor runtime (bootstrap, transport, tenant auth, sources, readiness, container)	feat/spine-s3-runtime	MERGED	2026-10-20T08:59:32Z
6	feat(spine): S2B platform executor, provider port, registry and per-operation isolation	feat/spine-s2b	MERGED	2026-10-19T21:16:50Z
5	fix(p2p-passport): fee/VAT receipts and portable artifact paths	codex/p2p-m01-fee-vat-paths-20261013	MERGED	2026-10-13T20:28:36Z
3	M01: UK VAT uncapped, as the Amazon-B2B UK engine computes it	claude/stoic-planck-7mctai	MERGED	2026-10-02T21:02:21Z
2	M01: deduct Amazon fulfilment fee and the marketplace VAT rule	claude/stoic-planck-7mctai	MERGED	2026-10-02T13:29:53Z
```

## 3. Checkout table

`ahead/behind` = HEAD vs local ref `origin/<default>`; `ahead/behind(main)` = HEAD vs local `main`. `PR` = status of the checkout branch name against GitHub PR head refs. Flags: A unmerged work not in an open PR / lost metadata; B large dirty tree (>=50 paths); C stale (>14 d, clean, not primary); D keyword groups (provider, spine, itscope, theme); stashN = repo stash count.

### Amazon-B2B (15)

| Path | Kind | Branch | HEAD (date) subject | Def | ahead/behind origin | ahead/behind main | Unmerged | mod/untr | PR | Flags |
|---|---|---|---|---|---|---|---|---|---|---|
| C:/Users/PC/.codex/worktrees/adapter-consumer-qa-repairs/amazon-dropship-scoring | linked_worktree | (detached) | `f98794ef` (2026-10-26) Add full and selected-field acquisition across five provider adapters | main | 0/58 | 0/0 | 0 | 4/0 | DETACHED  | dirty;D:provider;stash7 |
| C:/Users/PC/.codex/worktrees/codex-five-provider-proof/amazon-dropship-scoring | linked_worktree | codex/merge-reviewed-nine-20261028-6cd669 | `b8630ba6` (2026-10-28) Merge nine independently reviewed confirmed fixes into main | main | 0/30 | 28/0 | 0 | 0/0 | NO_PR  | stash7 |
| C:/Users/PC/.codex/worktrees/five-provider-matrix/amazon-dropship-scoring | linked_worktree | codex/five-provider-main-20261026 | `f98794ef` (2026-10-26) Add full and selected-field acquisition across five provider adapters | main | 0/58 | 0/0 | 0 | 6/6 | NO_PR  | dirty;D:provider;stash7 |
| C:/Users/PC/.codex/worktrees/historical-acceptance-qa/amazon-dropship-scoring | linked_worktree | (detached) | `9f1260ec` (2026-09-03) feat(intelligence-chain): enforce E3 single score path | main | 0/912 | 0/854 | 0 | 0/0 | DETACHED  | C:stale;stash7 |
| C:/Users/PC/.codex/worktrees/spine-prompt-qa/amazon-dropship-scoring | linked_worktree | codex/spine-audit-prompt-qa-20261024 | `fc78a959` (2026-10-24) docs: add validated Spine implementation audit prompt | main | 1/60 | 1/2 | 1 | 0/0 | NO_PR  | A:unmerged_no_open_PR;D:spine;stash7 |
| C:/Users/PC/Projects/amazon-dropship-scoring | primary | main | `f98794ef` (2026-10-26) Add full and selected-field acquisition across five provider adapters | main | 0/58 | 0/0 | 0 | 29/81 | NO_PR  | B:large_dirty;D:provider;stash7 |
| E:/codex-b2b-funnel-main-sync | linked_worktree | codex/funnel-main-sync-20261011 | `4b6a748d` (2026-10-11) fix(funnel): bound full-scale landing statements on main | main | 0/341 | 0/283 | 0 | 0/0 | NO_PR  | C:stale;D:spine;stash7 |
| E:/codex-b2b-funnel-phase0-2 | linked_worktree | codex/amazon-b2b-funnel-phase0-2-repair | `5841df97` (2026-10-10) docs(funnel): add two adversarial QA prompt passes | main | 0/440 | 0/382 | 0 | 0/0 | NO_PR  | C:stale;D:spine;stash7 |
| E:/q/crm-s7e2e | linked_worktree | feat/spine-s7-e2e | `1989c026` (2026-10-20) test(spine): S7 harness - six-provider route, S8 platform reference, p | main | 2/88 | 2/30 | 2 | 0/0 | NO_PR  | A:unmerged_no_open_PR;D:provider;D:spine;stash7 |
| E:/q/fcr | linked_worktree | feat/spine-fcr | `e7aac063` (2026-10-19) docs(fms): handover section 8 - dedicated FMS Daily data sheet, compac | main | 0/125 | 0/67 | 0 | 0/0 | NO_PR  | D:spine;D:itscope;stash7 |
| E:/q/fmscost | linked_worktree | tasklog/062-moq-fms-cost | `37f82861` (2026-10-29) chore: task code log TASK-062 (MOQ FMS supplier cost, #132) | main | 0/1 | 57/0 | 0 | 0/0 | PR_MERGED #133 MERGED | D:itscope;stash7 |
| E:/q/mig | linked_worktree | codex/apply-0088-repin-0090-20261017 | `eb74ffb5` (2026-10-17) test(queue-gate): accepted migration graph is now 89 revisions, head 2 | main | 0/228 | 0/170 | 0 | 0/0 | PR_MERGED #71 MERGED | D:spine;stash7 |
| E:/q/mig91 | linked_worktree | codex/apply-0091-inbound-event-20261018 | `6b3e974d` (2026-10-18) Apply inbound event migration 0091 | main | 0/212 | 0/154 | 0 | 0/0 | PR_MERGED #75 MERGED | D:spine;stash7 |
| E:/q/p2 | linked_worktree | feat/linked-app-p2-customers | `af4f6c85` (2026-10-17) fix(dhl-sheet): Delivery columns lose the inherited Route dropdown; Ph | main | 0/230 | 0/172 | 0 | 0/0 | PR_MERGED #72 MERGED | D:spine;stash7 |
| E:/q/p2c | linked_worktree | feat/linked-app-p2c-portal-sync | `feccb2b2` (2026-10-17) fix(linked-app): Codex QA 7bc3be26 P2 - contact-only portal records re | main | 0/220 | 0/162 | 0 | 0/0 | PR_MERGED #74 MERGED | D:spine;stash7 |

### Scraper-app (3)

| Path | Kind | Branch | HEAD (date) subject | Def | ahead/behind origin | ahead/behind main | Unmerged | mod/untr | PR | Flags |
|---|---|---|---|---|---|---|---|---|---|---|
| C:/Users/PC/Scraper-app-verified | primary | main | `e251cde` (2026-10-26) Implement five-provider acquisition, identity and readback guards | main | 0/0 | 0/0 | 0 | 5/139 | NO_PR  | B:large_dirty;D:provider |
| C:/q/5fix-20261029/provider | linked_worktree | (detached) | `e251cde` (2026-10-26) Implement five-provider acquisition, identity and readback guards | main | 0/0 | 0/0 | 0 | 4/2 | DETACHED  | dirty;D:provider |
| E:/q/scraper-adapters-recovered | linked_worktree | feat/provider-adapters-final | `b83857a` (2026-10-22) feat(adapters): five provider adapters on one contract (recovered afte | main | 0/2 | 0/2 | 0 | 0/0 | PR_MERGED #11 MERGED | D:provider |

### unified-agentic-ai-platform-roadmap (12)

| Path | Kind | Branch | HEAD (date) subject | Def | ahead/behind origin | ahead/behind main | Unmerged | mod/untr | PR | Flags |
|---|---|---|---|---|---|---|---|---|---|---|
| E:/q/platform-deploy | linked_worktree | (detached) | `c7ee7d8` (2026-10-20) Merge pull request #14 from haqeeqiazadee-ux/integ/spine-s8 | main | 0/0 | 0/0 | 0 | 0/0 | DETACHED  | D:spine |
| E:/q/platform-integ-s8 | linked_worktree | integ/spine-s8 | `f656dc8` (2026-10-20) Merge commit '339e8fc' into integ/spine-s8 | main | 0/1 | 0/1 | 0 | 0/0 | PR_MERGED #14 MERGED | D:spine |
| E:/q/platform-matrix | linked_worktree | feat/spine-matrix-artifact | `042667d` (2026-10-20) fix(executor): store the matrix CSV byte-for-byte (-text) so its pinne | main | 0/10 | 0/10 | 0 | 0/0 | PR_MERGED #13 MERGED | D:spine |
| E:/q/platform-qa-s8recon | linked_worktree | (detached) | `dd83559` (2026-10-20) feat(spine): executor never strands a command - typed internal_error t | main | 0/8 | 0/8 | 0 | 0/0 | DETACHED  | D:spine |
| E:/q/platform-qa-s8rows | linked_worktree | (detached) | `35cbfa9` (2026-10-20) feat(spine): derive lead and features rows from the authoritative CRM  | main | 0/8 | 0/8 | 0 | 0/0 | DETACHED  | D:spine |
| E:/q/platform-qa2-s8recon | linked_worktree | (detached) | `601b85e` (2026-10-20) fix(spine): redacted finalization boundary, completed-tombstone usage  | main | 0/7 | 0/7 | 0 | 0/0 | DETACHED  | D:spine |
| E:/q/platform-qa2-s8rows | linked_worktree | (detached) | `28ec3ed` (2026-10-20) fix(spine): runtime pin for the packaged tax snapshot, route coordinat | main | 0/7 | 0/7 | 0 | 0/0 | DETACHED  | D:spine |
| E:/q/platform-s10plan | linked_worktree | feat/spine-s10-plan | `c7ee7d8` (2026-10-20) Merge pull request #14 from haqeeqiazadee-ux/integ/spine-s8 | main | 0/0 | 0/0 | 0 | 0/0 | NO_PR  | D:spine |
| E:/q/platform-s6wire | linked_worktree | feat/spine-s6-wire | `71c3ff3` (2026-10-20) feat(spine): wire the registry-driven provider adapters into the execu | main | 0/13 | 0/13 | 0 | 0/0 | PR_MERGED #12 MERGED | D:provider;D:spine |
| E:/q/platform-s8recon | linked_worktree | feat/spine-s8-recon | `22ed82f` (2026-10-20) fix(spine): total diagnostics boundary (no stdlib traceback fallback,  | main | 1/7 | 1/7 | 1 | 0/0 | NO_PR  | A:unmerged_no_open_PR;D:spine |
| E:/q/platform-s8rows | linked_worktree | feat/spine-s8-rows | `7e0af13` (2026-10-20) fix(spine): derived-route preflight before any provider spend, exact-s | main | 0/5 | 0/5 | 0 | 0/0 | NO_PR  | D:provider;D:spine |
| E:/unified-agentic-ai-platform-roadmap | primary | main | `c7ee7d8` (2026-10-20) Merge pull request #14 from haqeeqiazadee-ux/integ/spine-s8 | main | 0/0 | 0/0 | 0 | 0/0 | NO_PR  | D:spine |

### other (6)

| Path | Kind | Branch | HEAD (date) subject | Def | ahead/behind origin | ahead/behind main | Unmerged | mod/untr | PR | Flags |
|---|---|---|---|---|---|---|---|---|---|---|
| C:/Users/PC/Projects/.omniforge-validation-cache/yousell-email-service | standalone_clone | main | `204a322` (2026-09-25) Merge pull request #1 from haqeeqiazadee-ux/claude/email-auth-fail-clo | main | 0/0 | 0/0 | 0 | 0/0 |   | C:stale |
| C:/Users/PC/Projects/Audit-System-Files-Diagrams | standalone_clone | main | `500e21c` (2026-10-19) docs(fms): handover section 8 - FMS Daily data sheet, compact layout,  | main | 0/0 | 0/0 | 0 | 2/0 |   | dirty;D:itscope |
| C:/Users/PC/Projects/exsel-skills | standalone_clone | main | `89b7489` (2026-09-20) chore(skills): sync local FMS skill edits | main | 0/0 | 0/0 | 0 | 0/0 |   | C:stale;D:itscope |
| C:/q/audit-cache-2026-09-13/Amazon-B2B | standalone_clone | opus/board-final-2026-09-13 | `9dec9be4` (2026-09-13) roadmap 2026-09-13: F01-F13 regressions, stream P residuals, 0A policy |  | / | / |  | 32517/0 |   | B:large_dirty |
| E:/hermes-agent_MIGRATED | standalone_clone | main | `bac34e9e99` (2026-10-24) refactor(desktop): move the Windows SSH Test capability check out of m | main | 0/0 | 0/0 | 0 | 0/0 |   |  |
| E:/yousell-admin_MIGRATED | standalone_clone | main | `f093e012` (2026-09-25) ci: Actions savings with no change to what gets checked (#314) | main | 0/0 | 0/0 | 0 | 0/0 |   | C:stale |

### no-remote (6)

| Path | Kind | Branch | HEAD (date) subject | Def | ahead/behind origin | ahead/behind main | Unmerged | mod/untr | PR | Flags |
|---|---|---|---|---|---|---|---|---|---|---|
| C:/q/5api-prompt-20261028 | standalone_clone | audit | `3d24fbb` (2026-10-28) Record validated Claude Opus five-provider live verification prompt |  | / | / |  | 0/0 |   | D:provider;no_remote_local_only |
| C:/q/5fix-20261029-journal/payload | standalone_clone | codex/adapter-qa-journal | `3ec8986` (2026-10-28) Empty audit baseline for Claude Opus prompt QA |  | / | / |  | 0/13 |   | dirty;D:provider;no_remote_local_only |
| C:/q/icqa/cleanup_20261018 | standalone_clone | main | `9181026` (2026-10-18) baseline-for-change-log-capture |  | / | / |  | 0/8 |   | dirty;no_remote_local_only |
| C:/q/opus-prompt-qa-20261028 | standalone_clone | audit | `87d1471` (2026-10-28) Record actual Claude Opus prompt reviews and seven accepted correction |  | / | / |  | 0/0 |   | no_remote_local_only |
| C:/q/pagefile-20261028-e16 | standalone_clone | audit | `4f15735` (2026-10-28) Record reviewed E pagefile configuration and live Windows verification |  | / | / |  | 0/0 |   | no_remote_local_only |
| E:/second-brain_MIGRATED | standalone_clone | main | `58a321f` (2026-10-27) Capture Envision API price-gate and native nonce QA lesson (agent: cod |  | / | / |  | 7/43 |   | B:large_dirty;D:theme;no_remote_local_only |

### ORPHAN_STUB (19)

| Path | Newest file | Detail |
|---|---|---|
| C:/q/repo-cleanup-20261023-273680/preserved-nested-funnel-20261012 | 2026-10-13 | 42321 files;  differ from owning repo main,  untracked; .git dir present but git rejects it |
| E:/claude-yousell-security-0921 | 2026-09-23 | 19367 files; 5 differ from owning repo main, 0 untracked; gitdir: E:/yousell-admin_MIGRATED/.git/worktrees/claude-yousell-security-0921 |
| E:/q/scraper-s12 | 2026-10-21 | 1035 files; 249 differ from owning repo main, 14 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s12 |
| E:/q/scraper-s14-apify | 2026-10-21 | 1052 files; 227 differ from owning repo main, 9 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-apify |
| E:/q/scraper-s14-dataforseo | 2026-10-21 | 1088 files; 196 differ from owning repo main, 11 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-dataforseo |
| E:/q/scraper-s14-integ | 2026-10-21 | 1227 files; 32 differ from owning repo main, 0 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-integ |
| E:/q/scraper-s14-keepa | 2026-10-21 | 1081 files; 193 differ from owning repo main, 9 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-keepa |
| E:/q/scraper-s14-qa | 2026-10-21 | 1248 files; 76 differ from owning repo main, 29 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-qa |
| E:/q/scraper-s14-rainforest | 2026-10-21 | 1046 files; 241 differ from owning repo main, 18 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-rainforest |
| E:/q/scraper-s14-tikhub | 2026-10-21 | 1065 files; 215 differ from owning repo main, 11 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-tikhub |
| E:/q/scraper-s16-core | 2026-10-21 | 1264 files; 69 differ from owning repo main, 46 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s16-core |
| E:/q/scraper-s17-apify | 2026-10-21 | 1251 files; 65 differ from owning repo main, 26 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-apify |
| E:/q/scraper-s17-dataforseo | 2026-10-21 | 1247 files; 64 differ from owning repo main, 18 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-dataforseo |
| E:/q/scraper-s17-keepa | 2026-10-21 | 1259 files; 63 differ from owning repo main, 39 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-keepa |
| E:/q/scraper-s17-rainforest | 2026-10-21 | 1270 files; 63 differ from owning repo main, 34 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-rainforest |
| E:/q/scraper-s17-tikhub | 2026-10-21 | 1259 files; 65 differ from owning repo main, 17 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-tikhub |
| E:/q/scraper-s17-verify | 2026-10-21 | 1253 files; 43 differ from owning repo main, 32 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-verify |
| E:/q/scraper-s18-live | 2026-10-21 | 1238 files; 41 differ from owning repo main, 13 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s18-live |
| E:/q/scraper-s19-fallbacks | 2026-10-21 | 1230 files; 32 differ from owning repo main, 0 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s19-fallbacks |

### Unmerged commit subjects per checkout (max 10)

- **C:/Users/PC/.codex/worktrees/spine-prompt-qa/amazon-dropship-scoring** (`codex/spine-audit-prompt-qa-20261024`, 1 ahead of origin/main):
  - fc78a959 docs: add validated Spine implementation audit prompt
- **E:/q/crm-s7e2e** (`feat/spine-s7-e2e`, 2 ahead of origin/main):
  - 1989c026 test(spine): S7 harness - six-provider route, S8 platform reference, passport rows, timeout contract, unattended restart
  - cfe47e6f test(spine): S7 local full-chain harness (CRM route, receipts, Bun proxy, platform executor, fake Keepa) as tracer hop E2E - WIP, route cases
- **E:/q/platform-s8recon** (`feat/spine-s8-recon`, 1 ahead of origin/main):
  - 22ed82f fix(spine): total diagnostics boundary (no stdlib traceback fallback, no raising handler escape), int64 grace cutoff short-circuit (QA2 F1-F2)

## 4. Flagged lists

### (a) Branches whose unique work is not in any open PR (ahead of origin/main, no open PR)
Sorted by group. `unpushed` = exists only as a local ref (no origin counterpart) - highest loss risk. `patch_unique` = commits not patch-equivalent to anything in origin/main.

| Repo | Branch | tip | date | ahead | patch_unique | pushed? | PR | KW | tip subject |
|---|---|---|---|---|---|---|---|---|---|
| Amazon-B2B | claude/fable-B-data-semantics-20260924 | `125bfb9f` | 2026-09-24 | 4 | 1 | unpushed | NO_PR  | spine | fix(crm): refuse unverified marketplace currency and FX |
| Amazon-B2B | claude/fable-C-s22-conservation-20260924 | `36adfee6` | 2026-09-24 | 3 | 1 | unpushed | NO_PR  | spine | fix(crm): classify S22 conservation deltas without admitting landing |
| Amazon-B2B | claude/fable-G-currency-guards-20260924 | `cf317b4a` | 2026-09-24 | 1 | 1 | unpushed | NO_PR  | spine | fix(crm): classify S22 conservation deltas without admitting landing |
| Amazon-B2B | codex/crm-archive-recovery-20260905 | `0c19b384` | 2026-09-05 | 1 | 1 | unpushed | NO_PR  | spine | Add provenance-checked offline archive candidate recovery |
| Amazon-B2B | codex/l10n-cloud-qa-20260926 | `14baaaa5` | 2026-09-26 | 32 | 29 | unpushed | NO_PR  | theme | fix(l10n): require claim context for generated locale labels |
| Amazon-B2B | codex/r6-migration-0082 | `087a6b08` | 2026-09-26 | 1 | 1 | unpushed | NO_PR  | spine | fix(phase-e): rebase T1 proposal on queue gate 0081 |
| Amazon-B2B | codex/rescue-scheduled-checkout-20261013 | `8dab5dab` | 2026-10-13 | 11 | 11 | unpushed | NO_PR  | theme | rescue scheduled checkout tracked changes 2026-10-13 |
| Amazon-B2B | codex/spine-audit-prompt-qa-20261024 | `fc78a959` | 2026-10-24 | 1 | 1 | unpushed | NO_PR  | spine | docs: add validated Spine implementation audit prompt |
| Amazon-B2B | codex/theme-r4-qa-repair | `0c3a29fb` | 2026-09-26 | 35 | 32 | unpushed | NO_PR  | theme | fix(l10n): bound pod draft batches and retain retry cache |
| Amazon-B2B | codex/theme2exsel-completion-20260926 | `3b655fc4` | 2026-09-27 | 62 | 58 | unpushed | NO_PR  | theme | Hide legacy seller policies from Exsel navigation |
| Amazon-B2B | feat/spine-crm-integration | `353bdd72` | 2026-10-19 | 3 | 1 | unpushed | NO_PR  | spine | trial merge: fix duplicate identifier, guard outstanding reader |
| Amazon-B2B | feat/spine-s7-e2e | `1989c026` | 2026-10-20 | 2 | 2 | unpushed | NO_PR  | provider,spine | test(spine): S7 harness - six-provider route, S8 platform reference, passport rows, timeou |
| Amazon-B2B | checkpoint/ic17-d8-paused-20260831T1333Z | `312ebe09` | 2026-08-31 | 3 | 2 | pushed | NO_PR  | spine | On codex/ic17-audit-authority-migration: IC17 D8 paused after strengthened QA rejection 20 |
| Amazon-B2B | claude/blissful-nobel-6103c5 | `aaaf51cb` | 2026-10-02 | 1 | 1 | pushed | NO_PR  | spine | fix: crm-sync product_funnel and customer_leads_reconcile failing every tick |
| Amazon-B2B | claude/m360-qa-correction-20261010 | `ed4f9c94` | 2026-10-10 | 9 | 9 | pushed | NO_PR  | itscope,theme | fix(media360): checkpoint corrected market eligibility audit |
| Amazon-B2B | claude/p4-3-exceptions-20260923 | `e6a1ec33` | 2026-09-23 | 2 | 2 | pushed | NO_PR  | spine | test(crm): enforce founder hold in P4.3 triage |
| Amazon-B2B | claude/tikhub-social-lanes-20261006 | `decde23e` | 2026-10-07 | 17 | 15 | pushed | PR_MERGED #33 MERGED | provider,itscope | Media360 TikHub lanes: fix Codex's pass on b2a42d551 (1 finding) |
| Amazon-B2B | codex/cloud-handover-20260926 | `3ef69849` | 2026-09-26 | 4 | 4 | pushed | NO_PR  | spine,theme | docs: publish current CRM closure board |
| Amazon-B2B | codex/crm-theme2exsel-design | `74a9ba77` | 2026-09-27 | 1 | 1 | pushed | NO_PR  | spine,theme | feat(crm): align dashboard and routes with theme2exsel design |
| Amazon-B2B | codex/qa-crm-live-inputs-20260920 | `b1417653` | 2026-09-20 | 1 | 1 | pushed | NO_PR  | spine | qa(codex): independent final QA of 2026-09-20 CRM commits — CHANGES_REQUIRED (7 findings)  |
| Amazon-B2B | dhl/vat-link-20261016 | `b002594d` | 2026-10-16 | 25 | 18 | pushed | NO_PR  | itscope,theme | feat(dhl-sheet): Final Dynamics -> VAT Calculator -> DHL workflow (VAT link) |
| Amazon-B2B | railway/chronos2-cpu | `9cada726` | 2026-10-04 | 2 | 2 | pushed | NO_PR  | spine | P2P: 24/24 passports on the permanent CPU service, timing and cost; CRM passport pages and |
| Amazon-B2B | wip/l10n-handover-2026-09-26 | `940b5276` | 2026-09-26 | 18 | 18 | pushed | NO_PR  | theme | chore(l10n): drop staging result volumes, logs and Icecat caches from the wip branch |
| Amazon-B2B | work/media360-20260923 | `f961e641` | 2026-10-08 | 21 | 18 | pushed | NO_PR  | itscope,theme | feat(dhl-sheet): add How to use guide dialog and tab |
| Amazon-B2B | worktree-omniforge-blockers-20260725 | `0184ceb0` | 2026-07-31 | 1 | 1 | pushed | NO_PR  |  | chore: checkpoint omniforge supplier recovery worktree |
| Amazon-B2B | claude/fable-A-output-delivery-20260924 | `627ef28e` | 2026-09-24 | 5 | 0 | unpushed | NO_PR  | spine | test(crm): keep redaction canaries out of deploy scan |
| Amazon-B2B | claude/fable-D-queue-exceptions-20260924 | `275b2602` | 2026-09-24 | 3 | 0 | unpushed | NO_PR  | spine | docs(crm): record read-only exception triage evidence |
| Amazon-B2B | claude/fable-F-phase-e-e14-20260924 | `fccc7220` | 2026-09-24 | 2 | 0 | unpushed | NO_PR  |  | feat(intelligence-chain): add fail-closed E14 fixture canary |
| Amazon-B2B | claude/p4-4-data-sources-20260923 | `89e18860` | 2026-09-23 | 1 | 0 | unpushed | NO_PR  | spine | fix(crm): distinguish live workflow input source failures |
| Amazon-B2B | claude/p4-5-output-delivery-20260923 | `cfc4999f` | 2026-09-23 | 2 | 0 | unpushed | NO_PR  | spine | feat(crm): validate workflow output provenance before presentation |
| Amazon-B2B | claude/p4-2-queue-20260923 | `7776dcaa` | 2026-09-23 | 1 | 0 | pushed | NO_PR  |  | fix(warehouse): bound row recalculation identity resolution |
| Amazon-B2B | claude/p4-5-output-contract-20260923 | `cfc4999f` | 2026-09-23 | 2 | 0 | pushed | NO_PR  | spine | feat(crm): validate workflow output provenance before presentation |
| Amazon-B2B | claude/phase-e-build-20260923 | `04ad5eff` | 2026-09-23 | 1 | 0 | pushed | NO_PR  |  | feat(intelligence-chain): add Phase E E8 and E10-E13 code gates |
| Amazon-B2B | claude/s22-conservation-20260923 | `83e06e3b` | 2026-09-23 | 1 | 0 | pushed | NO_PR  |  | fix(warehouse): anchor S22 frozen provenance to accepted receipt bytes |
| Amazon-B2B | claude/workflow-input-contract-20260923 | `89e18860` | 2026-09-23 | 1 | 0 | pushed | NO_PR  | spine | fix(crm): distinguish live workflow input source failures |
| Amazon-B2B | codex/funnel-signed-controls-railway-20261013 | `11a2e9ff` | 2026-10-13 | 1 | 0 | pushed | PR_MERGED_TIP_DIFFERS #46 MERGED (tip differs from PR head) | spine | docs(qa): record signed controls entrypoint verdict |
| Amazon-B2B | dhl/vat-link-main-20261016 | `0034ae73` | 2026-10-16 | 1 | 0 | pushed | PR_MERGED_TIP_DIFFERS #64 MERGED (tip differs from PR head) | itscope | fix(dhl-sheet): placeholder price edits re-quote DHL; DHL errors are retried (Codex full-w |
| Amazon-B2B | feat/warehouse-implementation | `8af235c8` | 2026-09-23 | 9 | 0 | local+remote differ | NO_PR  | itscope,theme | feat(oauth): widen the Google grant to Search Console and GA4 |
| Amazon-B2B | qa/crm-dashboard-check-2026-10-05 | `3ff01d77` | 2026-10-05 | 1 | 0 | pushed | PR_MERGED #30 MERGED | spine | CRM dashboard live-figures check 2026-10-05: report and screenshots (local claude --chrome |
| unified-agen | claude/unified-env-gate-blockers-20260922 | `d158e1b` | 2026-09-21 | 1 | 1 | unpushed | NO_PR  |  | fix(tests): repo-relative harness roots + provenance guard; INC-01 |
| unified-agen | claude/unified-qa-stage2-20260922 | `d158e1b` | 2026-09-21 | 1 | 1 | unpushed | NO_PR  |  | fix(tests): repo-relative harness roots + provenance guard; INC-01 |
| unified-agen | feat/spine-s8-recon | `22ed82f` | 2026-10-20 | 1 | 1 | unpushed | NO_PR  | spine | fix(spine): total diagnostics boundary (no stdlib traceback fallback, no raising handler e |
| unified-agen | claude/unified-harness-portability-20260921 | `d158e1b` | 2026-09-21 | 1 | 1 | pushed | NO_PR  |  | fix(tests): repo-relative harness roots + provenance guard; INC-01 |

### (a2) Checkouts on a branch whose tip is behind its PR head or PR was closed (verify content landed)

### (b) Large dirty / untracked trees

- C:/q/audit-cache-2026-09-13/Amazon-B2B (`opus/board-final-2026-09-13`): 32517 modified, 0 untracked
- C:/Users/PC/Scraper-app-verified (`main`): 5 modified, 139 untracked
- C:/Users/PC/Projects/amazon-dropship-scoring (`main`): 29 modified, 81 untracked
- E:/second-brain_MIGRATED (`main`): 7 modified, 43 untracked
- C:/q/5fix-20261029-journal/payload (`codex/adapter-qa-journal`): 0 modified, 13 untracked
- C:/Users/PC/.codex/worktrees/five-provider-matrix/amazon-dropship-scoring (`codex/five-provider-main-20261026`): 6 modified, 6 untracked
- C:/q/icqa/cleanup_20261018 (`main`): 0 modified, 8 untracked
- C:/q/5fix-20261029/provider (`(detached)`): 4 modified, 2 untracked
- C:/Users/PC/.codex/worktrees/adapter-consumer-qa-repairs/amazon-dropship-scoring (`(detached)`): 4 modified, 0 untracked
- C:/Users/PC/Projects/Audit-System-Files-Diagrams (`main`): 2 modified, 0 untracked

Top directories of dirty paths (non-bulk checkouts):

- **C:/Users/PC/.codex/worktrees/adapter-consumer-qa-repairs/amazon-dropship-scoring** (4): `scripts/oneshot/media360_fetch.py` x1; `scripts/oneshot/test_ap90_field_resolver.py` x1; `scripts/oneshot/test_ap90_r3b_typed_inputs.py` x1; `scripts/oneshot/test_ap90_routeb_exit.py` x1
- **C:/Users/PC/.codex/worktrees/five-provider-matrix/amazon-dropship-scoring** (12): `scripts/cloud/media360_daily.py` x1; `scripts/keepa/add_keepa_country.py` x1; `scripts/oneshot/db_schema_map.py` x1; `scripts/oneshot/keepa_system.py` x1; `scripts/oneshot/media360_fetch.py` x1; `scripts/oneshot/media360_internal.py` x1; `scripts/oneshot/media360_provider_readback.py` x1; `tests/test_db_schema_map_readonly.py` x1; `tests/test_keepa_import_scope_completion.py` x1; `tests/test_keepa_selected_custody.py` x1; `tests/test_media360_dfs_inrun_reuse.py` x1; `tests/test_provider_canonical_readback.py` x1
- **C:/Users/PC/Projects/amazon-dropship-scoring** (110): `roadmap/phase2/amazon_own` x7; `services/pod-engine/tests` x3; `.control-room/ledger.jsonl` x1; `config/s3_protected_file_hashes.json` x1; `docs/FUNNEL_ADMIN_CONTROLS.md` x1; `docs/PRODUCT_FUNNEL_PLAN.md` x1; `docs/ROADMAP_P2P_FUNNEL_FINAL_2026-10-05.md` x1; `reports/codex_backlog.md` x1; `reports/db_schema_map/DB_SCHEMA_MAP_LATEST.html` x1; `reports/db_schema_map/DB_SCHEMA_MAP_LATEST.xlsx` x1; `reports/qa/s3p_payment_readiness.json` x1; `reports/task_code_log/Claude_Task_Code_Log.xlsx` x1
- **C:/Users/PC/Scraper-app-verified** (144): `services/feed-management/tests` x137; `docs/agent-sync/IMPLEMENTATION_LEDGER.md` x1; `packages/connectors/proxy_adapter.py` x1; `services/feed-management/adapters` x1; `services/feed-management/fms_worker.py` x1; `services/worker-hard-target/main.py` x1; `services/feed-management/itscope` x1; `tests/unit/test_iproyal_provider.py` x1
- **C:/q/5fix-20261029/provider** (6): `packages/connectors/providers` x3; `docs/agent-sync/IMPLEMENTATION_LEDGER.md` x1; `tests/unit/test_dataforseo_bing_echo_cost.py` x1; `tests/unit/test_dataforseo_live_audit_repairs.py` x1
- **C:/q/5fix-20261029-journal/payload** (13): `external_changes_001.jsonl` x1; `external_changes_002.jsonl` x1; `external_changes_003.jsonl` x1; `external_changes_004.jsonl` x1; `external_changes_005.jsonl` x1; `external_changes_006.jsonl` x1; `external_changes_007.jsonl` x1; `external_changes_008.jsonl` x1; `external_changes_009.jsonl` x1; `external_changes_010.jsonl` x1; `external_changes_011.jsonl` x1; `external_changes_012.jsonl` x1
- **C:/q/icqa/cleanup_20261018** (8): `__pycache__/` x1; `apply.json` x1; `catalog_probe.json` x1; `change_log_packet.json` x1; `cleanup20261018.py` x1; `dry_run.json` x1; `preflight.json` x1; `preflightprobe.py` x1
- **E:/second-brain_MIGRATED** (50): `wiki/lessons/execution-proof-counters-and-fresh-readiness.md` x2; `wiki/lessons/provider-scope-readback-and-libpq-boundaries.md` x2; `graph/graph-data.js` x1; `graph/graph.json` x1; `index.md` x1; `log.md` x1; `memory/lessons.json` x1; `wiki/lessons/2026-10-25-apify90-acquisition-proof.md` x1; `wiki/lessons/20261024-funnel-offline-audit.md` x1; `wiki/lessons/20261026-envision-operational-pages-cache-boundaries.md` x1; `wiki/lessons/20261026-envision-payment-bridge-staging.md` x1; `wiki/lessons/20261026-envision-pod-engine-hold.md` x1
- **C:/Users/PC/Projects/Audit-System-Files-Diagrams** (2): `config/repositories.json` x1; `ecosystem_harness/git_repo.py` x1
- C:/q/audit-cache-2026-09-13/Amazon-B2B: 32517 paths (bulk; looks like an audit snapshot / line-ending drift - not itemised)

Stashes (shared by every Amazon-B2B worktree):
```
stash@{0} 2026-10-28 On codex/sequential-confirmed-fixes-20261027: preserve pre-existing provider proof and audit work before reviewed-nine merge 20261028 m9-6cd669
stash@{1} 2026-10-21 On main: runtime-reports-20261021
stash@{2} 2026-10-21 On main: runtime-local-edits-20261021
stash@{3} 2026-10-08 On work/media360-20260923: work/media360-20260923 tracked mods before t0t1 PC landing 2026-10-08
stash@{4} 2026-09-28 On (no branch): pilot25-datahub-snapshot
stash@{5} 2026-09-08 On codex/crm-delivery-20260908: crm-delivery-release-preserve-20260908-tracked
stash@{6} 2026-08-31 On codex/ic17-audit-authority-migration: IC17 D8 paused after strengthened QA rejection 2026-08-31T13:33Z
```

### (c) Stale worktrees (>14 days since last commit, clean)

- C:/Users/PC/.codex/worktrees/historical-acceptance-qa/amazon-dropship-scoring (`(detached)`, last commit 2026-09-03, 56 d) - unmerged 0
- E:/codex-b2b-funnel-main-sync (`codex/funnel-main-sync-20261011`, last commit 2026-10-11, 18 d) - unmerged 0
- E:/codex-b2b-funnel-phase0-2 (`codex/amazon-b2b-funnel-phase0-2-repair`, last commit 2026-10-10, 19 d) - unmerged 0
- C:/Users/PC/Projects/.omniforge-validation-cache/yousell-email-service (`main`, last commit 2026-09-25, 34 d) - unmerged 0
- C:/Users/PC/Projects/exsel-skills (`main`, last commit 2026-09-20, 39 d) - unmerged 0
- E:/yousell-admin_MIGRATED (`main`, last commit 2026-09-25, 34 d) - unmerged 0

### (d) Keyword groups

#### provider - adapter / provider / keepa / rainforest / dataforseo / apify / tikhub

Unmerged branches (ahead, not in an open PR unless stated):

- [Amazon] `claude/tikhub-social-lanes-20261006` ahead 17 (patch_unique 15), PR_MERGED, tip 2026-10-07: Media360 TikHub lanes: fix Codex's pass on b2a42d551 (1 finding)
- [Amazon] `feat/spine-s7-e2e` ahead 2 (patch_unique 2), NO_PR, tip 2026-10-20: test(spine): S7 harness - six-provider route, S8 platform reference, passport rows, timeout contract

Open-PR branches in group:
- [Scrape] `saas-repair` #5 OPEN ahead 6 tip 2026-07-31

Worktrees/orphans in group:
- C:/Users/PC/.codex/worktrees/adapter-consumer-qa-repairs/amazon-dropship-scoring [linked_worktree] `(detached)` unmerged 0 dirty 4/0
- C:/Users/PC/.codex/worktrees/five-provider-matrix/amazon-dropship-scoring [linked_worktree] `codex/five-provider-main-20261026` unmerged 0 dirty 6/6
- C:/Users/PC/Projects/amazon-dropship-scoring [primary] `main` unmerged 0 dirty 29/81
- E:/q/crm-s7e2e [linked_worktree] `feat/spine-s7-e2e` unmerged 2 dirty 0/0
- E:/q/scraper-s12 [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-apify [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-dataforseo [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-integ [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-keepa [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-qa [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-rainforest [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s14-tikhub [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s16-core [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s17-apify [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s17-dataforseo [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s17-keepa [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s17-rainforest [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s17-tikhub [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s17-verify [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s18-live [orphaned_worktree_dir] `` unmerged - dirty 0/0
- E:/q/scraper-s19-fallbacks [orphaned_worktree_dir] `` unmerged - dirty 0/0
- C:/Users/PC/Scraper-app-verified [primary] `main` unmerged 0 dirty 5/139
- C:/q/5fix-20261029/provider [linked_worktree] `(detached)` unmerged 0 dirty 4/2
- E:/q/scraper-adapters-recovered [linked_worktree] `feat/provider-adapters-final` unmerged 0 dirty 0/0
- C:/q/5api-prompt-20261028 [standalone_clone] `audit` unmerged - dirty 0/0
- C:/q/5fix-20261029-journal/payload [standalone_clone] `codex/adapter-qa-journal` unmerged - dirty 0/13
- E:/q/platform-s6wire [linked_worktree] `feat/spine-s6-wire` unmerged 0 dirty 0/0
- E:/q/platform-s8rows [linked_worktree] `feat/spine-s8-rows` unmerged 0 dirty 0/0

#### spine - spine / funnel / managed / passport / migration / crm

Unmerged branches (ahead, not in an open PR unless stated):

- [Amazon] `checkpoint/ic17-d8-paused-20260831T1333Z` ahead 3 (patch_unique 2), NO_PR, tip 2026-08-31: On codex/ic17-audit-authority-migration: IC17 D8 paused after strengthened QA rejection 2026-08-31T1
- [Amazon] `claude/blissful-nobel-6103c5` ahead 1 (patch_unique 1), NO_PR, tip 2026-10-02: fix: crm-sync product_funnel and customer_leads_reconcile failing every tick
- [Amazon] `claude/fable-A-output-delivery-20260924` ahead 5 (patch_unique 0), NO_PR, tip 2026-09-24: test(crm): keep redaction canaries out of deploy scan
- [Amazon] `claude/fable-B-data-semantics-20260924` ahead 4 (patch_unique 1), NO_PR, tip 2026-09-24: fix(crm): refuse unverified marketplace currency and FX
- [Amazon] `claude/fable-C-s22-conservation-20260924` ahead 3 (patch_unique 1), NO_PR, tip 2026-09-24: fix(crm): classify S22 conservation deltas without admitting landing
- [Amazon] `claude/fable-D-queue-exceptions-20260924` ahead 3 (patch_unique 0), NO_PR, tip 2026-09-24: docs(crm): record read-only exception triage evidence
- [Amazon] `claude/fable-G-currency-guards-20260924` ahead 1 (patch_unique 1), NO_PR, tip 2026-09-24: fix(crm): classify S22 conservation deltas without admitting landing
- [Amazon] `claude/p4-3-exceptions-20260923` ahead 2 (patch_unique 2), NO_PR, tip 2026-09-23: test(crm): enforce founder hold in P4.3 triage
- [Amazon] `claude/p4-4-data-sources-20260923` ahead 1 (patch_unique 0), NO_PR, tip 2026-09-23: fix(crm): distinguish live workflow input source failures
- [Amazon] `claude/p4-5-output-contract-20260923` ahead 2 (patch_unique 0), NO_PR, tip 2026-09-23: feat(crm): validate workflow output provenance before presentation
- [Amazon] `claude/p4-5-output-delivery-20260923` ahead 2 (patch_unique 0), NO_PR, tip 2026-09-23: feat(crm): validate workflow output provenance before presentation
- [Amazon] `claude/workflow-input-contract-20260923` ahead 1 (patch_unique 0), NO_PR, tip 2026-09-23: fix(crm): distinguish live workflow input source failures
- [Amazon] `codex/cloud-handover-20260926` ahead 4 (patch_unique 4), NO_PR, tip 2026-09-26: docs: publish current CRM closure board
- [Amazon] `codex/crm-archive-recovery-20260905` ahead 1 (patch_unique 1), NO_PR, tip 2026-09-05: Add provenance-checked offline archive candidate recovery
- [Amazon] `codex/crm-theme2exsel-design` ahead 1 (patch_unique 1), NO_PR, tip 2026-09-27: feat(crm): align dashboard and routes with theme2exsel design
- [Amazon] `codex/funnel-signed-controls-railway-20261013` ahead 1 (patch_unique 0), PR_MERGED_TIP_DIFFERS, tip 2026-10-13: docs(qa): record signed controls entrypoint verdict
- [Amazon] `codex/qa-crm-live-inputs-20260920` ahead 1 (patch_unique 1), NO_PR, tip 2026-09-20: qa(codex): independent final QA of 2026-09-20 CRM commits — CHANGES_REQUIRED (7 findings) + ledger l
- [Amazon] `codex/r6-migration-0082` ahead 1 (patch_unique 1), NO_PR, tip 2026-09-26: fix(phase-e): rebase T1 proposal on queue gate 0081
- [Amazon] `codex/spine-audit-prompt-qa-20261024` ahead 1 (patch_unique 1), NO_PR, tip 2026-10-24: docs: add validated Spine implementation audit prompt
- [Amazon] `feat/spine-crm-integration` ahead 3 (patch_unique 1), NO_PR, tip 2026-10-19: trial merge: fix duplicate identifier, guard outstanding reader
- [Amazon] `feat/spine-s7-e2e` ahead 2 (patch_unique 2), NO_PR, tip 2026-10-20: test(spine): S7 harness - six-provider route, S8 platform reference, passport rows, timeout contract
- [Amazon] `qa/crm-dashboard-check-2026-10-05` ahead 1 (patch_unique 0), PR_MERGED, tip 2026-10-05: CRM dashboard live-figures check 2026-10-05: report and screenshots (local claude --chrome run)
- [Amazon] `railway/chronos2-cpu` ahead 2 (patch_unique 2), NO_PR, tip 2026-10-04: P2P: 24/24 passports on the permanent CPU service, timing and cost; CRM passport pages and commissio
- [unifie] `feat/spine-s8-recon` ahead 1 (patch_unique 1), NO_PR, tip 2026-10-20: fix(spine): total diagnostics boundary (no stdlib traceback fallback, no raising handler escape), in

Open-PR branches in group:
- [Amazon] `claude/vibrant-dijkstra-qxc6li` #32 OPEN ahead 1 tip 2026-10-06

Worktrees/orphans in group:
- C:/Users/PC/.codex/worktrees/spine-prompt-qa/amazon-dropship-scoring [linked_worktree] `codex/spine-audit-prompt-qa-20261024` unmerged 1 dirty 0/0
- E:/codex-b2b-funnel-main-sync [linked_worktree] `codex/funnel-main-sync-20261011` unmerged 0 dirty 0/0
- E:/codex-b2b-funnel-phase0-2 [linked_worktree] `codex/amazon-b2b-funnel-phase0-2-repair` unmerged 0 dirty 0/0
- E:/q/crm-s7e2e [linked_worktree] `feat/spine-s7-e2e` unmerged 2 dirty 0/0
- E:/q/fcr [linked_worktree] `feat/spine-fcr` unmerged 0 dirty 0/0
- E:/q/mig [linked_worktree] `codex/apply-0088-repin-0090-20261017` unmerged 0 dirty 0/0
- E:/q/mig91 [linked_worktree] `codex/apply-0091-inbound-event-20261018` unmerged 0 dirty 0/0
- E:/q/p2 [linked_worktree] `feat/linked-app-p2-customers` unmerged 0 dirty 0/0
- E:/q/p2c [linked_worktree] `feat/linked-app-p2c-portal-sync` unmerged 0 dirty 0/0
- E:/q/platform-deploy [linked_worktree] `(detached)` unmerged 0 dirty 0/0
- E:/q/platform-integ-s8 [linked_worktree] `integ/spine-s8` unmerged 0 dirty 0/0
- E:/q/platform-matrix [linked_worktree] `feat/spine-matrix-artifact` unmerged 0 dirty 0/0
- E:/q/platform-qa-s8recon [linked_worktree] `(detached)` unmerged 0 dirty 0/0
- E:/q/platform-qa-s8rows [linked_worktree] `(detached)` unmerged 0 dirty 0/0
- E:/q/platform-qa2-s8recon [linked_worktree] `(detached)` unmerged 0 dirty 0/0
- E:/q/platform-qa2-s8rows [linked_worktree] `(detached)` unmerged 0 dirty 0/0
- E:/q/platform-s10plan [linked_worktree] `feat/spine-s10-plan` unmerged 0 dirty 0/0
- E:/q/platform-s6wire [linked_worktree] `feat/spine-s6-wire` unmerged 0 dirty 0/0
- E:/q/platform-s8recon [linked_worktree] `feat/spine-s8-recon` unmerged 1 dirty 0/0
- E:/q/platform-s8rows [linked_worktree] `feat/spine-s8-rows` unmerged 0 dirty 0/0
- E:/unified-agentic-ai-platform-roadmap [primary] `main` unmerged 0 dirty 0/0

#### itscope - itscope / fms / qogita / media360 / moq / dhl

Unmerged branches (ahead, not in an open PR unless stated):

- [Amazon] `claude/m360-qa-correction-20261010` ahead 9 (patch_unique 9), NO_PR, tip 2026-10-10: fix(media360): checkpoint corrected market eligibility audit
- [Amazon] `claude/tikhub-social-lanes-20261006` ahead 17 (patch_unique 15), PR_MERGED, tip 2026-10-07: Media360 TikHub lanes: fix Codex's pass on b2a42d551 (1 finding)
- [Amazon] `dhl/vat-link-20261016` ahead 25 (patch_unique 18), NO_PR, tip 2026-10-16: feat(dhl-sheet): Final Dynamics -> VAT Calculator -> DHL workflow (VAT link)
- [Amazon] `dhl/vat-link-main-20261016` ahead 1 (patch_unique 0), PR_MERGED_TIP_DIFFERS, tip 2026-10-16: fix(dhl-sheet): placeholder price edits re-quote DHL; DHL errors are retried (Codex full-workflow QA
- [Amazon] `feat/warehouse-implementation` ahead 9 (patch_unique 0), NO_PR, tip 2026-09-23: feat(oauth): widen the Google grant to Search Console and GA4
- [Amazon] `work/media360-20260923` ahead 21 (patch_unique 18), NO_PR, tip 2026-10-08: feat(dhl-sheet): add How to use guide dialog and tab

Open-PR branches in group:
- [Amazon] `claude/docs-lane-20261008` #42 OPEN ahead 7 tip 2026-10-09
- [Amazon] `claude/eloquent-heisenberg-2cs6ea` #38 OPEN ahead 3 tip 2026-10-07

Worktrees/orphans in group:
- E:/q/fcr [linked_worktree] `feat/spine-fcr` unmerged 0 dirty 0/0
- E:/q/fmscost [linked_worktree] `tasklog/062-moq-fms-cost` unmerged 0 dirty 0/0
- C:/Users/PC/Projects/Audit-System-Files-Diagrams [standalone_clone] `main` unmerged 0 dirty 2/0
- C:/Users/PC/Projects/exsel-skills [standalone_clone] `main` unmerged 0 dirty 0/0

#### theme - theme2exsel / edmc / woocommerce / envision / exsel / l10n

Unmerged branches (ahead, not in an open PR unless stated):

- [Amazon] `claude/m360-qa-correction-20261010` ahead 9 (patch_unique 9), NO_PR, tip 2026-10-10: fix(media360): checkpoint corrected market eligibility audit
- [Amazon] `codex/cloud-handover-20260926` ahead 4 (patch_unique 4), NO_PR, tip 2026-09-26: docs: publish current CRM closure board
- [Amazon] `codex/crm-theme2exsel-design` ahead 1 (patch_unique 1), NO_PR, tip 2026-09-27: feat(crm): align dashboard and routes with theme2exsel design
- [Amazon] `codex/l10n-cloud-qa-20260926` ahead 32 (patch_unique 29), NO_PR, tip 2026-09-26: fix(l10n): require claim context for generated locale labels
- [Amazon] `codex/rescue-scheduled-checkout-20261013` ahead 11 (patch_unique 11), NO_PR, tip 2026-10-13: rescue scheduled checkout tracked changes 2026-10-13
- [Amazon] `codex/theme-r4-qa-repair` ahead 35 (patch_unique 32), NO_PR, tip 2026-09-26: fix(l10n): bound pod draft batches and retain retry cache
- [Amazon] `codex/theme2exsel-completion-20260926` ahead 62 (patch_unique 58), NO_PR, tip 2026-09-27: Hide legacy seller policies from Exsel navigation
- [Amazon] `dhl/vat-link-20261016` ahead 25 (patch_unique 18), NO_PR, tip 2026-10-16: feat(dhl-sheet): Final Dynamics -> VAT Calculator -> DHL workflow (VAT link)
- [Amazon] `feat/warehouse-implementation` ahead 9 (patch_unique 0), NO_PR, tip 2026-09-23: feat(oauth): widen the Google grant to Search Console and GA4
- [Amazon] `wip/l10n-handover-2026-09-26` ahead 18 (patch_unique 18), NO_PR, tip 2026-09-26: chore(l10n): drop staging result volumes, logs and Icecat caches from the wip branch
- [Amazon] `work/media360-20260923` ahead 21 (patch_unique 18), NO_PR, tip 2026-10-08: feat(dhl-sheet): add How to use guide dialog and tab

Open-PR branches in group:
- [Amazon] `claude/l10n-continuation-2026-09-26` #2 OPEN ahead 58 tip 2026-09-27
- [Amazon] `claude/pdp-general-20261009` #43 OPEN ahead 10 tip 2026-10-10

Worktrees/orphans in group:
- E:/second-brain_MIGRATED [standalone_clone] `main` unmerged - dirty 7/43

## 5. Orphaned worktree directories (git metadata missing)

These directories contain a `.git` file pointing at `worktrees/<name>` metadata that no longer exists in the owning repo (consistent with the 2026-10-21 Scraper re-clone noted in memory), so no branch/commit/stash is associated with them; the working files are the only copy. "differ" = files differing from the owning repo current main (includes base drift, so it overstates unique work).

- C:/q/repo-cleanup-20261023-273680/preserved-nested-funnel-20261012: 42321 files;  differ from owning repo main,  untracked; .git dir present but git rejects it
- E:/claude-yousell-security-0921: 19367 files; 5 differ from owning repo main, 0 untracked; gitdir: E:/yousell-admin_MIGRATED/.git/worktrees/claude-yousell-security-0921
- E:/q/scraper-s12: 1035 files; 249 differ from owning repo main, 14 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s12
- E:/q/scraper-s14-apify: 1052 files; 227 differ from owning repo main, 9 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-apify
- E:/q/scraper-s14-dataforseo: 1088 files; 196 differ from owning repo main, 11 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-dataforseo
- E:/q/scraper-s14-integ: 1227 files; 32 differ from owning repo main, 0 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-integ
- E:/q/scraper-s14-keepa: 1081 files; 193 differ from owning repo main, 9 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-keepa
- E:/q/scraper-s14-qa: 1248 files; 76 differ from owning repo main, 29 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-qa
- E:/q/scraper-s14-rainforest: 1046 files; 241 differ from owning repo main, 18 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-rainforest
- E:/q/scraper-s14-tikhub: 1065 files; 215 differ from owning repo main, 11 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s14-tikhub
- E:/q/scraper-s16-core: 1264 files; 69 differ from owning repo main, 46 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s16-core
- E:/q/scraper-s17-apify: 1251 files; 65 differ from owning repo main, 26 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-apify
- E:/q/scraper-s17-dataforseo: 1247 files; 64 differ from owning repo main, 18 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-dataforseo
- E:/q/scraper-s17-keepa: 1259 files; 63 differ from owning repo main, 39 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-keepa
- E:/q/scraper-s17-rainforest: 1270 files; 63 differ from owning repo main, 34 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-rainforest
- E:/q/scraper-s17-tikhub: 1259 files; 65 differ from owning repo main, 17 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-tikhub
- E:/q/scraper-s17-verify: 1253 files; 43 differ from owning repo main, 32 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s17-verify
- E:/q/scraper-s18-live: 1238 files; 41 differ from owning repo main, 13 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s18-live
- E:/q/scraper-s19-fallbacks: 1230 files; 32 differ from owning repo main, 0 untracked; gitdir: E:/Scraper-app-verified_MIGRATED/.git/worktrees/scraper-s19-fallbacks

Also: `C:/Users/PC/.codex/worktrees/step8-r6-qa/amazon-dropship-scoring` has no `.git` (leftover files only). `C:/q/5fix-20261029-journal/payload`, `C:/q/5api-prompt-20261028`, `C:/q/opus-prompt-qa-20261028`, `C:/q/pagefile-20261028-e16`, `C:/q/icqa/cleanup_20261018` are local-only evidence repos with no remote (journal/audit packets); `C:/q/audit-cache-2026-09-13/Amazon-B2B` is a local-path clone (branch `opus/board-final-2026-09-13`, 32,517 modified paths).

Other repos found (not part of the three target repos): yousell-admin_MIGRATED, hermes-agent_MIGRATED (upstream NousResearch), Audit-System-Files-Diagrams, exsel-skills, yousell-email-service cache, second-brain_MIGRATED (7 modified / 43 untracked, no remote). See CSV families `other` and `no-remote`.
