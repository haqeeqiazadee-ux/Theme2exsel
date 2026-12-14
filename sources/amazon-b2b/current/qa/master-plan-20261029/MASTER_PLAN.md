> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Master plan: provider adapters, Funnel + Spine, ITScope → FMS

Date: 29 October 2026. Author: Claude (controller), from four read-only disk audits run today.
Status: **PROPOSED, awaiting founder decisions in §4.** Nothing in this plan has been built, committed or deployed.

Evidence base (all in this folder):

| Packet | Scope |
|---|---|
| [audit/A_ADAPTERS.md](audit/A_ADAPTERS.md) | Five provider adapters: code location, live proof, consumer wiring, the running adapter session |
| [audit/B_FUNNEL_SPINE.md](audit/B_FUNNEL_SPINE.md) | Funnel builder, model authority, Spine G01–G15 revalidation, EDMC/Theme2Exsel C1–C10 |
| [audit/C_ITSCOPE.md](audit/C_ITSCOPE.md) | Founder's original ITScope vision, R3.1 plan verdict, salvage of Codex's partial code |
| [audit/D_GIT_INVENTORY.md](audit/D_GIT_INVENTORY.md) (+ two CSVs) | All 61 checkouts/worktrees on C:, E:, F:; merged vs unmerged |

Source documents covered: `C:/Users/PC/Downloads/architecture.html` (adapter architecture, 22 Oct),
`output/pdf/Funnel-Platform-Spine-Claude-QA-Handoff-2026-10-25.pdf`,
`qa/itscope-implementation-20261027/STOPPED_HANDOVER_20261029.json`, the R3.1 ITScope plan, the
component contract `research/merchandising/Exsel-Platform-Component-Contract-2026-10-25.md` and
`Downloads/Founder Question.txt`.

---

## 1. The one-paragraph diagnosis

All three streams have the same failure: **parts were built and unit-tested, but not connected to
the running system.** The adapters are merged but production paths still use two older stacks. The
Funnel builder is merged but its live writer may not have a database login, and its output is hidden
from the CRM behind an off switch. `app.ranked_product`, which the CRM product list reads, has had no
scheduled writer since 27 August. The Spine's scheduler runs with empty adapters, so every job
defers, and nothing schedules it. ITScope has 244 tested files and zero rows reaching the FMS.
Meanwhile **one production job is actually broken**: the daily Keepa/Media360 refresh has failed
in all six markets since 26 October. This plan therefore puts **wiring and live data flow first,
hardening second**, and replaces the over-built ITScope plan with the small integration the founder
asked for.

---

## 2. Verified current state

`[V]` = checked against disk/git today. `[U]` = not observable offline (needs a live check).

### 2.1 Provider adapters (stream A)

| Item | State |
|---|---|
| Canonical code | Scraper repo `E:/Scraper-app-verified_MIGRATED/packages/connectors/providers/` (keepa, rainforest, dataforseo, apify, tikhub). Merged to Scraper `main` (PR #11, `e251cdef`, 26 Oct) [V]. |
| Amazon repo (R1) | No adapter copy. Consumers load the Scraper package through `scripts/oneshot/provider_adapter_bridge.py`; consumer wiring merged as `f98794ef` [V]. |
| Commands that use the new adapters | `/keepa`, `/media360` (and `/media360-daily`), Rainforest enrichment, yousell scripts [V]. |
| Still on older stacks | Scraper `ProviderPull`/`MatrixPull`, FMS, the platform SpineRuntime `ProviderPort` + `/forward` proxy, CRM passport routes [V]. The new adapters refuse a non-provider base URL (`live.py:72`), so they cannot go through the proxy as written. |
| Persistence | Adapter output lands in local files/SQLite only; nothing writes normalised fields to Postgres [V]. |
| Live proof | 28 Oct live audit: 6 of 58 cases fully verified. 29 Oct re-runs: Keepa, Rainforest and DataForSEO mostly OK on a valid ASIN; Rainforest reviews 503; TikHub TikTok search fails; Apify Etsy cost cannot be capped. Re-runs are unsealed evidence. |
| **Broken in production** | **`/media360-daily` locked out in all 6 markets** (3 consecutive failures each, last success 25 Oct 23:30Z). Keepa returns `INVALID_INPUT` on 100% of products through the new adapter path [V: `reports/media360_daily/state.json`, `20261027T021008Z_UK/stage_output/s2_keepa_fetch_known.stdout.txt`]. |
| Open repair work | Owned by the running session "Five adapter live E2E audit results": 167 open findings, uncommitted DataForSEO fixes in `C:/q/5fix-20261029`, two unreconciled R1 worktrees both editing `media360_fetch.py`, the row-237 fields-only defect, 84 Intelligence Chain test IDs, two pending change-log entries. |
| Stale copies | `E:/q/scraper-adapters-recovered` (older `b83857a`); 17 orphaned `E:/q/scraper-s12`…`s19` lane folders whose git metadata is gone (their files are the only copy of anything unmerged there). |

### 2.2 Funnel and Spine (stream B)

| Item | State |
|---|---|
| Funnel builder | Merged: T0–T4, per-market widths/floors (`config/funnel_tiers.json` v5), eligibility/shadow gates, admin controls `app.funnel_control` (PRs #110, #113–#116; migration 0101 applied 21 Oct) [V]. |
| Funnel running live? | Unproven. The `product_funnel` step skips itself without a writer login (`cloud_crm_sync.py:1021-1055`); no dated live build receipt exists [V]. |
| Funnel visible in CRM? | No. Every tier read needs `CRM_FUNNEL_TIER_READ=on` (`shared.ts:206`); gated-workflow list is empty (`workflowFreeze.ts:55`) [V]. |
| `app.ranked_product` | **No scheduled writer since 27 Aug** (sheet sync retired, `cloud_crm_sync.py:184-195`) [V]. CRM product list and score sort are frozen. |
| Uncommitted funnel repair in R1 | Byte-identical to Codex's repair packet (45 stale-test fixes + 3 host-assumption fixes + doc errata). Codex verdict NOT ACCEPTED (core 1377 PASS, full gate 6 PASS / 1 FAIL / 14 UNPROVED) [V]. |
| Models | None of TabFM, TabICLv2, Chronos-2, AutoGluon, DoWhy reaches ranking or serving. Funnel ranks by Keepa sales rank, then unit gain. Phase E models write only `app.intelligence_*` and passport display [V]. |
| Spine code | Merged in all three repos (R1 PRs #103–#109, R3 #6–#14; Scraper spine files on `main`) [V]. |
| Spine running? | No end-to-end path: managed tick defaults to empty ports so every job DEFERs and no host runs it (G06); market engine `commitMarketEvaluation` has no non-test caller (G13); no Scraper outbox sealer (G05); strict FMS ingress off and unbound (G03/G04); no queue view (G11); Python/TS encoders lack shared test vectors (G15) [V]. |
| Migrations | 0094–0100 applied live (proved only by the 0101 preflight head), but all of 0094–0101 still sit in `proposed/` with stale headers (G01/G02) [V]. |
| New trap (N1) | Migration 0098's trigger stops the legacy builder from rewriting Spine-projected rows and stops the Spine adopting legacy rows. No cutover path exists [V source, I effect]. |
| EDMC / Theme2Exsel contract | Only the theme-side C4 offer filter exists; C1–C3, C5–C10 have no code; the contract is "proposed v1.0 (no code yet)" [V]. |
| Missing evidence | Historical Spine audit folder `C:/q/spine-audit-20261024T140952Z-adfa72/` is gone; the 26 Oct Opus audit-and-plan prompt was never run; the S9–S17 execution pack is missing from `research/merchandising/`. |

### 2.3 ITScope → FMS (stream C)

| Item | State |
|---|---|
| What the founder asked for (27 Oct) | An "updater to the current FMS feeds sources": refresh prices and stock for matching products, add new products with prices, stock and Media360 data, and "build upon the existing logic rather than dismantling anything" [V, Codex transcript]. |
| What was built | 346 file gates: 49 SQL migrations (10.8k lines), 55 Python modules (10.6k lines), ~27.7k lines of tests. All untracked in `services/feed-management/itscope/` and `tests/` [V]. Nothing wired: QA findings F1–F4 are missing implementation; 3 of 23 tracker items done. |
| Verdict | R3.1 plan is roughly 5–10× over-scoped against that ask (fences, sealed journals, scan windows, API profile approvals) [I, reasoned in C §2]. |
| Reusable | models/config, API client, JSON parser, identity-binding rules, newer-clock reconcile rule (~15 tests) [V QA status]. Parser has only seen synthetic data: no real ITScope payload exists on disk. |
| Not ITScope | `packages/connectors/proxy_adapter.py` and `services/worker-hard-target/main.py` in the Scraper checkout change IPRoyal proxy login and are **not** default-off [V]. They must not ship with ITScope. |

### 2.4 Repository hygiene (stream D)

- R1 primary checkout is **58 commits behind `origin/main`** with 29 modified / 81 untracked paths and 7 stashes [V]. Scheduled tasks run from it, so it is running older code than `main`. One of the 58 commits (`664d0dc0`) is the Keepa landing fix that is also sitting dirty locally.
- Scraper `main` checkout is dirty with three unrelated streams at once: ITScope (untracked), IPRoyal proxy changes, and adapter fixes waiting elsewhere.
- Unmerged branches worth keeping (patch-unique, no PR): `codex/theme2exsel-completion-20260926` (58 unique), `dhl/vat-link-20261016` (18), `codex/theme-r4-qa-repair`, `codex/l10n-cloud-qa-20260926`, `work/media360-20260923`, `feat/spine-s7-e2e` (2), R3 `feat/spine-s8-recon` (1), `feat/spine-crm-integration` (3). Six open R1 PRs, all drafts. Full table: `audit/D_GIT_INVENTORY.md`.
- Stale, safe-to-retire worktrees (0 ahead): `E:/q/fcr`, `E:/codex-b2b-funnel-main-sync`, `E:/codex-b2b-funnel-phase0-2`, `E:/q/mig`, `E:/q/mig91`, `historical-acceptance-qa`.

---

## 3. Target architecture (one system, one path per job)

```
 Providers ── Keepa · Rainforest · DataForSEO · Apify · TikHub ──► ONE adapter stack:
                                                                  Scraper packages/connectors/providers
                                                                  (called by R1 commands via the bridge)
 Supplier feeds ── direct CSV/FTP/API · Qogita · ITScope ───────► ONE offer ingress:
                                                                  FMS run_feeds → matcher → fms_vendor_offers
                                                                  (ITScope = one more feed, per distributor/region)

 fms_vendor_offers ─► daily materialize ─► fms_daily_products ─► CRM FMS page / FMS Staging sheet
                                                              └► app.fms_staging_product (supplier cost, 0.75 EU→UK rule)
 Keepa store + Media360 ─────────────────────────────────────────┐
 Supplier offers (sellable) ─────────────────────────────────────┴► Funnel builder (T0–T4, per-market isolation)
                                                                    └► app.product_funnel ─► app.ranked_product ─► CRM

 Spine = orchestration only: the managed tick schedules, leases, retries and records receipts for the
 jobs above (FMS run, Keepa/Media360 refresh, funnel build). It does not become a second ingress, a
 second adapter stack or a second scorer.

 Later: Intelligence Chain scorer (TabFM, sole merit scorer) feeds ranked_product; EDMC places
 qualified products on sites; Theme2Exsel presents; WooCommerce owns orders.
```

Rules this design enforces:
1. **One adapter stack.** The Scraper provider package is canonical. The R3 registry adapters + `/forward` proxy stay only for the passport path until replaced; no new code goes into them.
2. **One supplier-offer ingress.** The existing FMS matcher. Strict Spine FMS ingress (`FMS_SPINE_ENABLED`) stays off until a sealer and per-vendor policies exist, and ITScope uses the matcher.
3. **One writer per table per market.** The legacy funnel builder stays the writer of `app.product_funnel` until a deliberate per-market cutover; `app.ranked_product` gets exactly one scheduled writer.
4. **Spine composes existing jobs** instead of re-implementing them. Its ports call the existing commands.
5. Load-bearing business rules are unchanged: per-marketplace isolation, UK inclusive VAT / others face value, FMS is the sole supplier-price source, 0.75 cost factor only EU supplier → UK destination, GTIN-14 identity, no fabricated price/stock/ASIN, five-provider source rule.

---

## 4. Founder decisions (needed before the marked waves)

Recommendation first; ★ = blocks Wave 1.

| # | Decision | Recommendation | Blocks |
|---|---|---|---|
| ★ F1 | Daily Keepa: fix forward on the new adapter, or revert `/media360-daily` to the pre-`f98794ef` Keepa path until fixed? Then approve clearing the 6-market lockout. | Fix forward (likely a request-flag mismatch, S–M); revert only if not fixed within one day. | W0.1 |
| ★ F2 | Who writes `app.ranked_product`, on what schedule? | The funnel build projects `ranked_product` for its markets on each crm-sync run (one writer); Spine market engine takes over per market later (F6). | W1.3 |
| ★ F3 | Provision the funnel writer database login on crm-sync (Railway) and turn on `CRM_FUNNEL_TIER_READ`? Which workflows should the tier gate? | Yes to both; gate nothing at first (display only), then gate sourcing workflows after one week of stable builds. | W1.1–W1.2 |
| ★ F4 | ITScope: which package/account (trial is 10 items per export), export IDs, credentials into Railway by name. | Needed before any live call; one trial export first to capture a real payload. | W1.6, Wave 3 C |
| ★ F5 | Supersede the R3.1 ITScope plan with the minimal path (§5 Wave 3 C) and park Codex's 244 files on an archive branch? | Yes. | W0.4 |
| F6 | Spine market-engine cutover: when and per which market does the Spine take over `product_funnel`/`ranked_product` from the legacy builder? | Not before Wave 2 completes; one market first (UK), with an adoption migration. | W2.5 |
| F7 | Should the Spine adopt the Scraper adapters (needs an approved transport seam past `live.py:72`), or call R1 commands? | Call R1 commands (no new seam); retire the R3 registry adapters for acquisition over time. | W2.2 |
| F8 | Scorer identity: TabFM (HF Space) or TabICLv2 (Phase E) is "the" sole scorer, and what evidence promotes it from shadow to ranking authority? | Decide identity now; promote only after a dated shadow evaluation beats sales-rank ordering on held-out outcomes. | Wave 4 |
| F9 | ITScope distributors first (D2), direct-feed vs ITScope precedence (D3), content/image rights by channel (D4), Keepa spend cap for EAN→ASIN on new products (D5), cadence (D6). | One DE distributor already in FMS; newer upstream timestamp wins and ITScope is update-only where a direct feed exists; held content only, no public images until rights confirmed; set a daily token cap; full daily + update hourly within quota. | Wave 3 C |
| F10 | IPRoyal proxy changes found in the Scraper checkout: keep (as their own reviewed PR) or discard? | Own PR, reviewed separately. | W0.5 |
| F11 | Spine infrastructure: R3 register to Postgres (`SPINE_STORAGE=postgres`), host for the managed tick, strict FMS ingress flag. | Postgres yes; tick as a crm-sync step (no new service); strict ingress deferred. | Wave 2 |
| F12 | FMS tenancy: FMS data is global (no workspace column). Keep global or partition by workspace? | Keep global for now; revisit with EDMC/client workspaces. | Wave 4 |
| F13 | Signed controls: DE, FR, UK carry values with no workbook cell; FR fee treatment unsigned. | Founder signs the values (no code change). | Funnel acceptance |
| F14 | Orphaned `E:/q/scraper-s12…s19` lane folders and the 7 R1 stashes: archive then delete? | Tarball to `F:/` archive first, then delete after a diff against Scraper `main`. | W0.7 |
| F15 | EDMC + S9–S17 (services domain, merchant accounts, AI content provider and budget, crawler checks); where is the S9–S17 pack? | Defer EDMC build to Wave 4; answer S9–S17 when Wave 4 is scheduled. | Wave 4 |

---

## 5. The plan, in waves

Each wave ends at a gate: the acceptance checks pass with receipts, the change log and task log are
updated, and the founder gets one checkpoint packet. No wave starts its live steps without a
same-day founder go-ahead for live/paid calls.

### Wave 0: Stop the bleeding and clean the ground (1–2 days)

| ID | Work | Owner | Acceptance |
|---|---|---|---|
| W0.1 | **Fix `/media360-daily` Keepa `INVALID_INPUT`** (inspect the flags `keepa_system.py:77-95` sends into `_adapter_request` vs the passing K-04 defaults), run one market dry-run then live, then clear the lockout (F1). | Adapter session (owns `keepa_system`/bridge) | All 6 markets `last_status=OK`; Keepa OK count > 0 per market; one landed `keepa_dynamic` batch dated today. |
| W0.2 | Bring the R1 primary checkout up to `origin/main` without losing local work: stash-safe rebase of the 29 modified files, or move dirty work to named branches first. | Codex (git authority) | Local `main` = `origin/main`; every previously dirty file is either on a named branch/PR or proven identical upstream (e.g. `api_landing.py` = `664d0dc0`). |
| W0.3 | Settle the funnel repair packet: Codex re-QA of the 45+3 test corrections + inventory tool; commit on a branch and merge, or reject. Out-of-scope dirty files (`envision-pricing-bridge.php`, pod-engine, s3p) go to their own branches. | Codex QA, Claude prepares | 48 cases resolved on `main`; funnel core suite green on `main`; ruff finding scoped. |
| W0.4 | **Park ITScope R3.1** (F5): move groups 6–12 (direct lane, journals/history, API profiles, queue/fence, publisher, account download, scan windows) and their SQL to branch `itscope-r31-archive`; revert the `fms_worker.py` and `vendor_a_csv.py` diffs; keep models/config/client/normalize/bindings/reconcile + ~15 tests on branch `feat/itscope-minimal`. | Claude, Codex QA | Scraper `main` working tree clean of ITScope; `feat/itscope-minimal` contains only the keep-list; FMS baseline suite (231) passes. |
| W0.5 | Move IPRoyal proxy diffs to their own branch and PR (F10). | Codex | Not in any ITScope or adapter commit. |
| W0.6 | Promote migrations 0094–0101 to `versions/`, fix headers, move the chain pin; take one read-only live schema receipt (alembic head + object existence). | Codex (launcher) | Repo reproduces the live head; receipt saved. |
| W0.7 | Hygiene: retire 6 stale worktrees; archive the 17 orphaned lane folders and `scraper-adapters-recovered` (F14); decide each stash. | Lane 0 script + Codex | `git worktree list` shows only active work; archive hash recorded. |
| W0.8 | Close pending logs: adapter live-audit entry, adapter partial QA entry, Codex ITScope gates (done today: tasks 489–491). | Owners | Readback verified by streaming checker. |

### Wave 1: Make the existing pipeline produce fresh, visible data (≈1 week)

Critical path for business value: supplier offers + Keepa → funnel → ranked list in the CRM.

| ID | Work | Depends | Acceptance |
|---|---|---|---|
| W1.1 | Provision the funnel writer login (F3); run the 0101 step-4 build `--write --only-if-fms-newer`. | W0.3, F3 | Dated receipt with `controls_source=app.funnel_control`; `app.product_funnel.computed_at` = today for all 6 markets. |
| W1.2 | Turn on `CRM_FUNNEL_TIER_READ` (display only). | W1.1 | CRM product list shows tiers; counts per market match `product_funnel`. |
| W1.3 | **Restore a single `ranked_product` writer** (F2): a projection step after the funnel build, one writer, schedule in crm-sync. Respect the 0098 trigger (no Spine-receipted rows exist yet; verify). | W1.1, F2 | `ranked_product` refreshed on schedule; row counts reconcile to funnel T0–T2; no `SPINE_MARKET_SINGLE_WRITER` errors. |
| W1.4 | Freshness monitor: one control-centre tile per job (FMS run, Keepa daily, funnel build, ranked projection) with last-success time and a stale alarm. | W1.1–W1.3 | Tile goes red when a job misses its window (tested by disabling one). |
| W1.5 | Adapter session lands its repairs: DataForSEO fixes (AD-03), reconcile the two `media360_fetch.py` branches + row-237 fix (AD-04), CPC tagged USD with dated FX (AD-09), Keepa partial-FULL not failing Media360 (AD-02). | W0.1 | Merged via the two-round Codex rule; daily still green after merge. |
| W1.6 | ITScope P0: one approved trial export call, saved as a redacted fixture; fix the parser to the real shape (F4). | F4, W0.4 | Real payload parses: 0 unknown required fields; puid/supplierItem counts reported. |

### Wave 2: Spine runs the pipeline (≈1–2 weeks)

Spine composes existing jobs; no new ingress or scorer.

| ID | Work | Depends | Acceptance |
|---|---|---|---|
| W2.1 | Compose managed-tick ports from existing jobs: scraper → FMS run request (`public.fms_run_requests`), keepa → `/media360-daily` stage, cost → FMS staging read, tier → funnel build, rank → W1.3 projection, passport → existing route. | Wave 1 | Dry-run tick returns ADMIT (not DEFER) for each job with receipts. |
| W2.2 | Schedule the tick as a crm-sync step with `SPINE_MANAGED_JOBS`, `SPINE_WORKSPACE_ID`, scheduler login (F11); kill switch `managed_jobs` respected. | W2.1, F11 | Live tick runs on schedule; switching `managed_jobs` off stops new claims within one tick. |
| W2.3 | Queue and attempt view in control centre (G11). | W2.2 | Operator sees queued/claimed/failed jobs with reasons. |
| W2.4 | Recovery proof: lease expiry, duplicate delivery, crash mid-job, budget refusal, dead-letter visibility (handoff §15). | W2.2 | One scripted drill per case on a disposable database, receipts saved. |
| W2.5 | Market engine + cutover design (G13, N1): adoption migration for legacy rows, then call `commitMarketEvaluation` from the tier port for one market (F6). | W2.2, F6 | UK switches writer with no row loss; legacy builder fenced for UK only; rollback drill passes. |
| W2.6 | R3 register to Postgres (G10); deploy receipt for the platform executor and one live passport run without `passport_not_generated` (G08/G09). | F11 | Deployed SHA recorded; passport live receipt. |
| W2.7 | Python/TS encoder golden vectors (G15); merge or retire `feat/spine-s7-e2e`, `feat/spine-s8-recon`, `feat/spine-crm-integration`. | — | Shared vector test passes in both languages; branches resolved. |
| W2.8 | Deferred until needed: Scraper outbox sealer (G05) and strict FMS ingress (G03/G04). Build only if the Spine must consume FMS rows directly rather than via the run-request job. | Decision at Wave 2 gate | — |

### Wave 3: ITScope integration (C) and adapter completion (A), in parallel (≈1–2 weeks)

**C. ITScope, minimal path** (from `audit/C_ITSCOPE.md` §5; everything default-off, per distributor/region, never vendor "ITScope"):

| ID | Work | Acceptance |
|---|---|---|
| C2 | `fm/itscope/runner.py`: download → normalise → supplier map (`itscope_supplier_map`) → per (vendor, region) call the existing matcher with snapshot prune and touch-unchanged off → one `itscope_offer_link` sidecar + append-only observation log. One migration. | Fixture suite: price rise applied; explicit zero stock stays 0; null stock keeps prior; missing price writes nothing; partial/trial export deletes nothing; two distributors and two regions stay separate; GTIN-14 padding; MPN case variant no new product; ambiguous identity quarantined; identical replay is a no-op. Then a disposable Postgres run. |
| C3 | Direct-feed coexistence: update-only for distributors with a direct feed; newer upstream clock wins; missing clock never wins (F9/D3). | Both orderings tested; older ITScope never overwrites newer direct; a direct prune cannot delete ITScope evidence. |
| C4 | Register ITScope as a feed source row so the existing worker / `run_feeds` cycle runs it; full export daily, update export on its own cadence within quota. | Cycle with ITScope on for one distributor completes; with it off, results equal the baseline. |
| C5 | Downstream readback; carry distributor country for the 0.75 EU→UK rule. | One changed ITScope price visible in `fms_daily_products`, CRM FMS page, FMS Staging sheet and `app.fms_staging_product`; 0.75 applied only to EU supplier + UK destination. |
| C6 | Discovery of new products through the matcher; pending table for incomplete rows; EAN→ASIN only within the approved Keepa cap (D5). | New + pending = export count; no invented ASIN; Media360 budgets unchanged. |
| C7 | Held content sidecar `itscope_product_content` + guarded `media360_internal` reader mapped to "Distributor feeds"; assets only when rights confirmed (D4). | Held reader returns ITScope fields for a test GTIN; unknown rights = no download; `DENY_TABLES` intact. |
| C8 | Canary on one DE distributor: 2–3 shadow cycles, then writes; rollback runbook. | Rollback restores pre-canary values on readback. |

**A. Adapters, completion** (owned by the adapter session; from `audit/A_ADAPTERS.md` §6):

| ID | Work | Acceptance |
|---|---|---|
| A7 | Per-provider live FULL + SUBSET proof through the consumer commands with durable readback (AD-07). | 10-trace minimum from the acceptance prompt, sealed. |
| A8 | Provider defects: Apify Etsy cost bound, seller-monitoring partials, Pinterest oracle; TikHub TikTok search + debit evidence; Rainforest reviews 503; DataForSEO region/extraction gaps (AD-08). | Each case PASS or an explicit, founder-visible BLOCKED reason. |
| A6 | Decide where normalised adapter fields live (Postgres vs local-only) and implement (AD-06). | One reader proves the stored fields. |
| A10 | Close the Intelligence Chain canonical gate failures (84 IDs) (AD-10). | Full gate PASS on the merged tree. |
| A5 | Retire legacy `ProviderPull`/`MatrixPull` acquisition or bridge it to the new package, per F7 (AD-05). | No production acquisition path left on the old stack, or a dated exception list. |

### Wave 4: Intelligence and merchandising (scheduled after Waves 1–3 are stable)

| ID | Work | Depends |
|---|---|---|
| W4.1 | Scorer authority (F8): run the chosen scorer in shadow against the live funnel; promote to `ranked_product` only on evidence; business gates still only qualify or veto. | W1.3, F8 |
| W4.2 | Chronos-2 / AutoGluon forecasts and DoWhy causal receipts: keep display/shadow; define the approval and rollback contract before any policy edge. | W4.1 |
| W4.3 | EDMC (C1–C3, C5–C10) + C4 producer per contract t2x-edmc/1.0, after a qualified merit pool exists; S9–S17 decisions (F15). | W4.1, F12, F15 |
| W4.4 | Full documentation audit from the 25 Oct handoff (AC01–AC18, matrix catalogue) re-scoped to the as-built system. | Waves 1–3 |

---

## 6. Dependencies and critical path

```
W0.1 Keepa daily fix ─┐
W0.3 funnel repair ───┼─► W1.1 funnel live ─► W1.3 ranked_product writer ─► W2.1–W2.5 Spine composition ─► W4.1 scorer
W0.6 migrations ──────┘                                    │
W0.4 park ITScope ─► W1.6 real payload ─► C2 runner ─► C3 ─► C4 ─► C5 ─► C8 canary   (needs F4, F9)
W0.1 ─► W1.5 adapter repairs ─► A7/A8 live proofs ─► A5 legacy retirement (F7)
```

- **Critical path to business value:** W0.1 → W1.1 → W1.3 (fresh ranked list in the CRM). Target: end of week 1.
- **Parallel streams with no shared files:** Adapter session (R1 `keepa_system`/`media360_*`, Scraper `providers/`); Funnel/Spine (R1 `apps/crm_web`, `scripts/cloud/cloud_crm_sync.py`, `build_product_funnel.py`, R3); ITScope (Scraper `services/feed-management/itscope/` on its own branch). One writer per path; each stream works in its own worktree, never the shared `main` checkout.
- **Shared-file conflicts to manage:** Scraper `fms_worker.py`/`run_feeds.py` (ITScope C4 vs any Spine sealer W2.8): ITScope goes first; the sealer is deferred. R1 `media360_fetch.py`: adapter session only.

---

## 7. How the work is run (lessons from the ITScope failure)

1. **Wire first, harden second.** Every slice must move real data end to end on a disposable database before any further hardening layer is added. A slice that passes unit tests but is not called by a real entry point is not done.
2. **QA per slice, not per file.** One independent Codex review per slice (a few files), at most two rounds per PR (repo rule), then merge. No open-ended build/QA loops (founder rule 2026-10-19).
3. **Done means readback.** Each acceptance item names the table, page or sheet where the result is read back, and the receipt that proves it (CLAUDE.md rule 7).
4. **Time-box.** Each wave has a size estimate; if a slice exceeds 2× its estimate, stop and report to the founder instead of continuing.
5. **No plan inflation.** New safety contracts are added only for a demonstrated failure, not pre-emptively. Load-bearing rules in §3 stay.
6. **Live and paid calls** need the founder's same-day go-ahead and a spend cap; read-only commands spend nothing.
7. **Lanes:** Codex owns git, merges and final QA; Claude plans, writes slices in worktrees and verifies; the adapter session keeps the adapter stream; Lane 0 scripts do inventories, hashes and readbacks.
8. **Logging:** every merged task goes to the global change log (streamed appender + readback) and the repo task code log.

---

## 8. Risks

| Risk | Mitigation |
|---|---|
| Keepa data keeps stalling while other work proceeds | W0.1 is first; F1 allows a revert within one day. |
| Turning on the funnel writer overwrites rows the CRM relies on | Run W1.1 first as a dry run with a diff against current `product_funnel`; display-only before any workflow gating. |
| 0098 trigger blocks the first `ranked_product`/funnel write | Verify no Spine-receipted rows exist before W1.3; cutover only in W2.5 with an adoption migration. |
| ITScope overwrites valid direct prices or prunes offers | Update-only for direct-feed distributors; snapshot prune off; canary on one distributor with rollback. |
| ITScope content licence breach | No asset download or public placement until D4 is answered. |
| Merge conflicts from 58-commit drift and dirty trees | W0.2 before any new branch; streams in separate worktrees. |
| Losing unmerged work in orphaned folders | Archive with hashes before deletion (W0.7). |
| Paid provider costs drift | Per-run caps already in adapters; founder go-ahead per live wave; TikHub/Apify unknown debit treated as unknown, never zero. |

---

## 9. Explicitly out of scope for this plan

- Changes to VAT conventions, fees, thresholds, tier widths or floors, signed controls (only founder signing in F13).
- Workbook engines (DE/FR/UK/ES/IT/US) and NL.
- Payment platform, DHL/VAT link and linked-app work (separate streams; listed in the git inventory only).
- Any deployment without the gate in §5.
