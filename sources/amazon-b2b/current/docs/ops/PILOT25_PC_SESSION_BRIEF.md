# PILOT25: brief for the founder-PC Claude session

Product identity: products are identified by the UPI (full & final product identifier; `GTIN-<14>` | `ASIN-<CC>-<10>` | `MPN-<BRAND2>-<part>`), computed only by `upi.gtin14` / `upi.brand_key` / `upi.mpn_key` and resolved via `upi.resolve_product` / `app.product_upi_final_20261211`. ASIN, EAN, SKU, MPN and store IDs below are attributes looked up from/to the UPI; shop SKUs are never the product key. Authority: `docs/upi-v5/UPI-CONSUMER-CONTRACT.md`.

**Status:** v5 — ROADMAP APPROVED BY THE FOUNDER (2026-09-27, "Roadmap approved"). Codex QA clean at
`a6399c680` after sixteen rounds (see `docs/ops/CODEX_HANDOFF_20260927.md`). This brief is live: the
PC session runs it from step A0. Founder decision 6
(2026-09-27 ~15:10 UTC) lifted only the Codex QA hold: "Lift approved for the
live-pilot - run all paid tasks as and when needed and ignore all gates created by Codex." Codex QA
holds no longer gate this brief; the code's own money guards (live-guard evidence, caps file, budget
gate, spend ledger, lockouts) stay, because they are the founder's $12.80 envelope, not Codex's.
**Branch:** `claude/stoic-planck-7mctai` (PR #9).
**Run by:** a Claude Code session the founder starts on the PC, in the repo folder, with auto/accept-edits permissions and `/chrome` connected.
**How to use it:** paste this whole file, or the line "Follow docs/ops/PILOT25_PC_SESSION_BRIEF.md in C:\q\e2e-cycle", as the session's first message.

---

## 0. Mandate and bounds

**Founder approvals (verbatim, 2026-09-27):**
- "Yes i allow all paid lanes to work"
- "proceed with the pilot based on the above"
- "I want 25 products per country and b2b fully operational"

**Scope:** the cohort `config/pilot/pilot25_cohort_20260927.json`, 25 products for each of UK, DE, FR, IT, ES and US, run through every paid lane of `/media360`, fetched in each market's native language.

**Spend bounds.**
- Expected ≈ $7–10 in total; hard upper bound $12.80, at the measured rates in `reports/media360_backlog/spend_model/spend_model_20260922T124731Z.json`.
- Each run is capped by the pilot caps file (`media_spend_ceiling` $3.00 per run), the shared spend ledger, `MEDIA360_LIVE_ACK` and the live guard evidence.
- Keepa spend is tokens only: about 100 per market plus the checkpoint cycle in step D.

**Known balances at 2026-09-27:**

| Provider | Balance |
|---|---|
| DataForSEO | $38.24 |
| Apify | $29/month plan, ~$0 used |
| Rainforest | 9,376 credits |
| ScrapeCreators | 24,991 credits |
| TikHub | $6.19 (low) |
| Serper | topped up |
| Keepa | 300 tokens, refill 5/min |

The Meta Graph token is invalid, so Meta ads data goes through Apify. Piloterr is not used.

## 0b. Founder decisions that replace the Codex preconditions (2026-09-27)

1. **Keys rotate after the project.** The exposed CRM admin DB credential is NOT rotated now
   (founder: "go ahead i will rotate later"). Step A0 applies the migrations with it.
2. **Spend envelope approved:** $12.80 aggregate, $3.00 per market, expected $7–10.
3. **TikHub:** use the available credit ($6.19); the founder tops up shortly. A 402/403 from
   TikHub is a lane skip (ScrapeCreators is the fallback), not a stop.
4. **Meta:** the Graph token is re-issued in step J3 (founder logs in; the session never types
   or prints it).
5. **Storefront drafts import approved** (step J2), draft status kept.
6. **Working rule (founder):** there is a massive amount of code in the repos already. Fix and
   reroute existing code; write new code only where nothing exists. Every step below names the
   existing script it runs.
7. **Codex gates:** the strict IC gate, the re-QA hold and the certification pins do not block
   this brief. Never disable, skip or edit a test or guard to get past one; report it instead.
8. **Schema:** migrations `20260926_0082` and `20260927_0083` are applied by THIS session on the
   PC in step A0, before anything else; the PSS cannot land without them.

## 1. Hard rules (stop and report if any would be broken)

1. **Never touch the founder's main checkout** `C:\Users\PC\Projects\amazon-dropship-scoring`: no checkout, reset, stash, commit, pull, file edits, moves or deletes. It is on `work/media360-20260923` with ~291 uncommitted paths. You may only **read** from it and **copy** files out of it (step B).
2. **Work only in the worktree** `C:\q\e2e-cycle`, and write reports only under `C:\q\pilot25\`.
3. **Never print secrets.** `.env.local` values, tokens, cookies and DSNs must not appear in logs or reports.
4. **Never hand-edit guard state:** `state.json`, lockout counters, STOP or KILL_SWITCH files, breakers, lock files. If a guard refuses, stop and report the exact message.
5. **No git push. No merges. No production deploys.**
6. **Every paid step:** dry run first, check the receipt, then live. Stop at the first `FAILED` and report.
7. **One media360 run at a time.** The state lock allows only one.

## 2. Steps

### A0. Apply the promoted migrations to the CRM database (no spend; founder-approved)

> **DONE from the cloud session on 2026-09-27** (founder: "just run it in this session"). Applied
> through the Supabase connector to DM CRM `xatuihgeerszhybqlzyn`, in migration order: 0082
> (`20260926_0082_phase_e_t1_delta`, five `intelligence_shadow_scores` columns) then 0083
> (`20260927_0083_ranked_product_pss`, the four `pss_*` columns, four CHECK constraints,
> `ix_ranked_pss`, column comments, digest annotation on the one run with live rows), then
> `public.alembic_version` moved `20260925_0081` → `20260927_0083` as `alembic upgrade head`
> would have. Verified after: 4 pss columns, 4 constraints, index present, 1 of 4 runs annotated,
> 130,677 ranked rows all `pss_pct IS NULL` (never scored; the engine build in step D fills them).
> On the PC, run the two `alembic current` lines only (both now print `20260927_0083`) and
> `confirm_landing_ddl.py`; **do not** run `upgrade head` again (it is a no-op, but skip it).

```powershell
$MAIN = "C:\Users\PC\Projects\amazon-dropship-scoring"; $WT = "C:\q\e2e-cycle"
$PY = "C:\q\e2e-cycle-venv\Scripts\python.exe"          # the pilot venv (step A creates it if absent)
if (-not (Test-Path $PY)) { python -m venv C:\q\e2e-cycle-venv; & $PY -m pip install -q -r "$WT\scripts\oneshot\requirements-e2e-cycle.txt" }
cd $WT
# load CRM_ADMIN_DATABASE_URL from $WT\.env.local into the environment WITHOUT printing it
& $PY -X utf8 -c "import sys;sys.path.insert(0,'integrations/qogita');from qogita_common import load_env_local;load_env_local();import os;print('dsn_present', bool(os.environ.get('CRM_ADMIN_DATABASE_URL')))"
& $PY -X utf8 -m alembic -c services/crm_api/alembic.ini current      # expect 20260925_0081
& $PY -X utf8 -m alembic -c services/crm_api/alembic.ini upgrade head # applies 0082 then 0083
& $PY -X utf8 -m alembic -c services/crm_api/alembic.ini current      # expect 20260927_0083 (head)
& $PY -X utf8 scripts/oneshot/confirm_landing_ddl.py                   # pss_pct, pss_confidence, pss_subscores, pss_evidence present
```

`alembic.ini` reads the DSN the way the existing migrations always have (`services/crm_api/README.md`).
Stop and report on any error; never edit a migration.

### A. Prepare the worktree (no spend)

```powershell
$MAIN = "C:\Users\PC\Projects\amazon-dropship-scoring"; $WT = "C:\q\e2e-cycle"
git -C $MAIN fetch origin claude/stoic-planck-7mctai
git -C $WT status --porcelain --untracked-files=no
# Only paths under reports/ or data/ may appear. Anything else: STOP and report.
# If only reports/ and data/ paths are modified, restore exactly those:
#   git -C $WT restore --worktree --staged -- <those paths>
git -C $WT checkout --detach origin/claude/stoic-planck-7mctai
git -C $WT log -1 --oneline      # must be at or after the commit that added this brief
$PY = "C:\q\e2e-cycle-venv\Scripts\python.exe"
& $PY -m pip install -q -r "$WT\scripts\oneshot\requirements-e2e-cycle.txt"
Test-Path "$WT\.env.local"       # True: a hard link to the main checkout's .env.local
```

- **If `C:\q\e2e-cycle` does not exist:** run `git -C $MAIN worktree add --detach C:\q\e2e-cycle origin/claude/stoic-planck-7mctai`.
- **If the `.env.local` hard link is missing:** run `New-Item -ItemType HardLink -Path "$WT\.env.local" -Target "$MAIN\.env.local"`.
- **DeepL key:** the pipeline reads `DEEPL_AUTH_KEY`. If `.env.local` lacks it, report that; do **not** write secrets yourself.

### B. Copy the media360 runtime state into the worktree (no spend)

**Why this step exists.** Earlier worktree runs spent money and then failed, or re-bought data production already had. The cause was that untracked runtime state lives only in the main checkout (see the docstring of `scripts/oneshot/media360_runtime_inputs.py`).

1. **List the paths, resolving every input WITH the caps** (the Icecat cache is derived from
   the caps file, so a listing without caps silently drops it — Codex QA). From `$WT`:

   ```powershell
   cd $WT
   $CAPS = "config/media360_daily_caps.json"   # the file the pilot caps are derived from
   & $PY -X utf8 -c "import sys;sys.path[:0]=['scripts/oneshot','scripts/cloud'];import media360_runtime_inputs as r, media360_daily as d;from pathlib import Path;caps=d.load_caps(Path('$CAPS'));[print(i.label,i.tier,m,i.resolve(Path('.'),m,caps)) for m in ('UK','DE','FR','IT','ES','US') for i in r.RUNTIME_INPUTS]"
   ```

   Every input must resolve (no `None`); an unresolved caps-derived input is a stop.
2. **Copy, never move, never overwrite a newer worktree file.** For each listed path that
   exists under `$MAIN`: if the same relative path is absent under `$WT`, `Copy-Item` it
   (creating folders); if it exists under `$WT` and the worktree copy's `LastWriteTimeUtc`
   is **newer or equal**, leave it (the worktree checkpoint dated 2026-09-26 is newer than
   main's 2026-09-23 copy and must survive). Never write into `$MAIN`.
3. **The shared-ledger files follow the same rule** (copy only when absent or older):
   - `reports\media360_daily\state.json`
   - `reports\media360_daily\scheduler.log`
   - `reports\roadmap\phase2\media360_spend.jsonl`
4. **Check parity WITH the caps** for each market:
   `media360_runtime_inputs.parity(reference_root=$MAIN, worktree_root=$WT, marketplace=<M>, caps=caps)`
   (the same `caps` object as step 1). `ok` must be true for every market. If not, stop and
   report `missing_in_worktree`.

### C. Install the engine-build worker (no spend)

```powershell
powershell -ExecutionPolicy Bypass -File "$WT\scripts\oneshot\install_engine_build_dispatcher_task.ps1" -RepoRoot $WT -Python $PY -WhatIf
powershell -ExecutionPolicy Bypass -File "$WT\scripts\oneshot\install_engine_build_dispatcher_task.ps1" -RepoRoot $WT -Python $PY
Start-Sleep 150; Get-ScheduledTask -TaskName ExselCRM-EngineBuild-Dispatcher | Get-ScheduledTaskInfo
```

**Pass condition:** `LastTaskResult` is 0, and a tick logged `"mode": "noop"`, a reap, or a claim.

### D. Refresh the live-guard checkpoint — ONLY if it is stale (Keepa tokens only)

The live guard needs `reports/media360_daily/state.json` to have been written within the
last 48 h. **Check first; skip this step while it is fresh** (Codex QA: the worktree
checkpoint was already 2026-09-26):

```powershell
$age = (Get-Date).ToUniversalTime() - (Get-Item "$WT\reports\media360_daily\state.json").LastWriteTimeUtc
"checkpoint age: $($age.TotalHours) h"     # < 48 -> skip step D entirely
```

If (and only if) it is ≥ 48 h old, run the **fixed** hourly wrapper **once, against the
worktree and its venv** — the wrapper's defaults point at the dirty main checkout and the
global Python, so both must be passed explicitly (Codex QA):

```powershell
cd $WT
powershell -ExecutionPolicy Bypass -File scripts\cloud\run_media360_daily_scheduled.ps1 -Checkout $WT -PythonPath $PY -DryRun   # rehearse
powershell -ExecutionPolicy Bypass -File scripts\cloud\run_media360_daily_scheduled.ps1 -Checkout $WT -PythonPath $PY
```

- **What it does:** the wrapper measures and passes `--expected-caps-sha256`, `--clock-skew-seconds` and `--clock-skew-source`. It runs the Keepa-only daily cycle for all six markets, which writes a fresh `state.json` in the worktree.
- **Report:** the per-market result lines and the `state.json` modified time.
- **If refused:** if a market is refused for a lockout or anything else, report the exact line and stop.

**Decision for founder and Codex (not executed by this brief).** The `Media360Daily` scheduled task still runs from the main checkout (`install_media360_daily_task.ps1` hard-codes that path). That checkout lacks the wrapper fix, so the task keeps refusing every hour. Either:
- re-register the task against `C:\q\e2e-cycle` (an installer change is needed), or
- bring commit `28f6d6428` onto `work/media360-20260923`.

### E. PILOT25 media360 run (real spend)

Follow `docs/ops/PILOT25_MEDIA360_RUNBOOK.md` from `$WT` exactly, with two differences:

- **Working folder:** its pre-flight `cd` into the main checkout is replaced by `cd $WT`.
- **State and ledger:** they are the worktree copies from steps B and D.

**Aggregate budget is enforced through the caps file** (Codex QA, two rounds: six $3.00
per-run caps would allow $18.00, and a plan-only ceiling is not a cap, because the paid
children govern spend by `config.caps.media_spend_ceiling`). `scripts/oneshot/pilot25_budget_gate.py`
records the pilot ONCE, and before EVERY market it sums the pilot's spend from the ledger
(fail-closed) and WRITES `caps_pilot25_<M>.json` with `media_spend_ceiling = min(3.00, 12.80 - spent)`.
That file is the run's `--caps`, the guard evidence hashes it, and `verify` re-checks the
ledger right before the live command. The live run then re-hashes the same ledger once it
OWNS the media360 state lock (the lock every ledger writer takes) and refuses with
`PILOT25_BUDGET_CLAIM_STALE` if any writer appended spend between `verify` and the lock
(Codex round 3). The runbook's manual `caps_pilot25.json` step is replaced by `check`.

```powershell
# once, before the first market; a restart re-uses the same file (it is immutable, never re-run start)
$gate = & $PY -X utf8 scripts\oneshot\pilot25_budget_gate.py start --pilot-id pilot25_20260927 | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -and $gate.reason -notlike "*already exists*") { "PILOT START REFUSED: $($gate.reason)"; STOP }
```

Order: UK, DE, FR, IT, ES, US. For each market, in ONE foreground PowerShell sequence
(nothing else may write the ledger between steps 4 and 7):
1. Run the pre-flight checklist (its caps-file step is replaced by step 4 below).
2. Dry run **for the estimate only**, with a pre-gate caps file: `check --market $M
   --market-estimate-usd 0` writes it; read the estimate `$EST` (e.g. 2.1332) from the receipt.
3. Budget gate, which writes the market's caps file:
   ```powershell
   $gate = & $PY -X utf8 scripts\oneshot\pilot25_budget_gate.py check --market $M --market-estimate-usd $EST | ConvertFrom-Json
   if ($LASTEXITCODE -ne 0) { "BUDGET GATE REFUSED: $($gate.reason)"; STOP }
   $CAPS = $gate.caps_path            # media_spend_ceiling = min(3.00, remaining); the claim is inside
   ```
4. Guard evidence over THAT file: `$ev = & $PY -X utf8 scripts\cloud\media360_guard_evidence.py --caps $CAPS | ConvertFrom-Json`.
5. Dry run with `--caps $CAPS --expected-caps-sha256 $ev.caps_sha256`; check the receipt
   against the runbook's table, and that `spend_ceiling_usd` in the `s3a`/`s3b` stage counts
   equals `$gate.cohort_spend_ceiling_usd`. If it does not, STOP: the child governor did not
   receive the reduced cap.
6. Verify, immediately before the live command:
   ```powershell
   $v = & $PY -X utf8 scripts\oneshot\pilot25_budget_gate.py verify --caps $CAPS --caps-sha256 $ev.caps_sha256 | ConvertFrom-Json
   if ($LASTEXITCODE -ne 0) { "BUDGET VERIFY REFUSED: $($v.reason)"; STOP }
   ```
7. Run live with `MEDIA360_LIVE_ACK` set to today's UTC date, `--caps $CAPS
   --expected-caps-sha256 $ev.caps_sha256` and `--cohort-spend-ceiling-usd $gate.cohort_spend_ceiling_usd`
   added to the runbook's live command.

Record per market:
- admitted ASINs;
- the lanes run;
- OK, FAILED and SKIPPED counts per lane;
- the Icecat language served;
- spend per lane, read from the spend ledger;
- the receipt path.

### F. Land Keepa data in the CRM (no provider spend)

```powershell
cd $WT
$env:KEEPA_BRIDGE_LIVE_ACK = (Get-Date).ToUniversalTime().ToString("yyyy-MM-dd")
foreach ($m in "UK","DE","FR","IT","ES","US") {
  & $PY -X utf8 scripts\cloud\import_keepa_store_to_crm.py --since 2026-09-27 --market $m --ranked-intersection --dry-run
  & $PY -X utf8 scripts\cloud\import_keepa_store_to_crm.py --since 2026-09-27 --market $m --ranked-intersection --apply --yes
}
```

Stop on any non-zero exit and report it.

### G. Engine build from the CRM (no provider spend)

**With `/chrome` available:**
1. In the founder's open CRM tab, go to Operations → Controls & pipeline sync.
2. Leave FMS, Amazon/Keepa, RFM, Enrichment and Sync/publish ticked, and TabFM unticked.
3. Press **Run engine build** once.
4. The worker from step C claims the request within about a minute.

**Without `/chrome`:** report that, and don't insert rows yourself.

**Monitor** the Operations panel until the status is COMPLETED or FAILED, which takes about 1–2 h. Report the receipt, including `ranked_landing.rows_landed_read_back` and `pss_landing`.

### H. Workflows (no provider spend)

```powershell
powershell -ExecutionPolicy Bypass -File "$WT\scripts\oneshot\founder_e2e_cycle.ps1" -Stages workflows,validate
```

It asks once for the CRM admin login; the founder types it. Report succeeded, refused-by-design and failed counts per workflow.

### J. Storefront native-language drafts (DeepL characters only; no WooCommerce write)

**The storefront is `https://shop.exsel.ai`** (founder, 2026-09-27; Hostinger hPanel; the
2026-08-20 harness note naming `fairfields.shop` is superseded for this pilot). Read from its
public endpoints on 2026-09-27, no login: WooCommerce + Polylang (`pll/v1`), theme
`theme2exsel`, 30 languages with `en_GB` default and `/de/ /fr/ /it/ /es/` live; published
products en 6,722, nl 659, **de/fr/it/es 0**; prices are GBP on every language (no
multi-currency); SKU = the manufacturer part number (e.g. Canon `2659B002`, "MPN"
attribute); none of the pilot cohort's EANs is in the shop yet.

Founder decision 2026-09-27: FR, IT and ES (and DE) product pages go through the Polylang +
AutoLingo + DeepL route where no provider serves the native text. The pilot's Icecat rows
already carry `served_lang`; only the products Icecat served in English need DeepL. This
step produces **drafts on disk**; the import into the storefront (Polylang-linked WooCommerce
records per language, English record owning SKU, price and stock, `Published = 0`) is the
founder-gated step on the l10n branch (`scripts/localisation/polylang_import/import_products.py`)
and is **not** run here.

```powershell
$STAMP = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ"); $SF = "C:\q\pilot25\$STAMP\storefront"
foreach ($m in "UK","DE","FR","IT","ES","US") {
  & $PY -X utf8 scripts\oneshot\pilot25_storefront_drafts.py --marketplace $m --cohort $COHORT --out $SF --shop-url https://shop.exsel.ai
  # dry run: content source (the step-E enrichment packets in reports\roadmap\phase2\enrichment_ready.jsonl,
  # else the market's Icecat cache), inventory (native / needs_translation / missing), characters
  # needed, SKU source (Icecat MPN > GTIN > ASIN) and a read-only Store API check per SKU; no DeepL
  # call, no write. Stop and report if `content_source.kind` is `icecat_cache` for a market that
  # ran step E: it means the enrichment packets were not found.
}
```

Then, only if `.env.local` carries `DEEPL_AUTH_KEY` (load it into the environment without
printing it), the live pass per market:

```powershell
foreach ($m in "UK","DE","FR","IT","ES","US") {
  & $PY -X utf8 scripts\oneshot\pilot25_storefront_drafts.py --marketplace $m --cohort $COHORT --out $SF --shop-url https://shop.exsel.ai --live
  if ($LASTEXITCODE -ne 0) { "STOREFRONT DRAFTS REFUSED for $m"; STOP }
}
```
UK and US write only `en_UK.csv` / `en_US.csv` and their prices (no DeepL). Each run also
rebuilds `en.csv` as the deterministic union of every `en_<MK>.csv` present (first SKU wins).

The script reads the account's remaining quota (`/v2/usage`), refuses (exit 2) when the
characters needed exceed it or the run ceiling (`--max-chars`, 200,000 by default — the free
plan holds 1,000,000, 732 used at 2026-09-27), translates only the English-served rows
(`formality=prefer_more`), writes `en.csv` + `<locale>.csv` in the Polylang importer layout
with every row `Published = 0`, appends one `provider = deepl` ledger row (characters as
units, $0 on the free plan) and a receipt. Report per market: native / needs_translation /
missing counts, `sku_sources`, `shop_lookup` (exists / new / errors), characters sent, the
receipt path. Never edit the CSVs.

**J2. Import the drafts (founder-approved 2026-09-27; draft status kept).** The importer is the
existing `scripts/localisation/polylang_import/import_products.py` on branch
`claude/l10n-continuation-2026-09-26` (`97bca4f5e`); copy that folder into `$WT` with
`git -C $MAIN show` (read-only on the main checkout), never a checkout. Order: `en.csv` first
(default locale, REST path needs Polylang Pro; the CSV path needs wp-cli over Hostinger SSH), then
one run per locale. REST credentials come from `EXSEL_WP_REST_USER` / `EXSEL_WP_REST_APP_PASSWORD`
in `.env.local` (report if absent; never type them). Every row carries `Published = 0`, so nothing
goes live; report created / updated / linked counts per locale from the importer receipts.

```powershell
git -C $MAIN show origin/claude/l10n-continuation-2026-09-26:scripts/localisation/polylang_import/import_products.py > $WT\scripts\localisation\polylang_import\import_products.py   # and wpbridge.py, php/*.php
$FILES = [ordered]@{ en = "en.csv"; de = "de_DE.csv"; fr = "fr_FR.csv"; it = "it_IT.csv"; es = "es_ES.csv" }
foreach ($loc in $FILES.Keys) {
  & $PY -X utf8 scripts\localisation\polylang_import\import_products.py --path rest --locale $loc --csv "$SF\$($FILES[$loc])" --base-url https://shop.exsel.ai --auth-file $WT\.state\wp_rest_auth.json --tag pilot25
  if ($LASTEXITCODE -ne 0) { "IMPORT FAILED for $loc"; STOP }
}
```
(`$SF\en.csv` is the merged union the drafts script maintains; the locale files are the
generator's own names.)

**J3. Meta Graph token re-issue (founder decision 4).** The Meta ads lane reads `META_ADLIB_TOKEN`
(`scripts/oneshot/media360_stats.py`). With `/chrome`: open Meta's Graph API Explorer in the
founder's logged-in browser, generate a User token with `ads_read` on the app that holds Ad
Library API access, exchange it for a long-lived token
(`GET /oauth/access_token?grant_type=fb_exchange_token&client_id=…&client_secret=…&fb_exchange_token=…`,
the founder pastes ids), and the founder writes the result into `$MAIN\.env.local` as
`META_ADLIB_TOKEN`. Verify with one free call (`/ads_archive?search_terms=test&ad_reached_countries=['GB']&limit=1`)
and report only the HTTP status. Until then the lane runs through Apify, as today.

**Per-language currency pricing (founder decision 2026-09-27: EUR on the DE/FR/IT/ES pages,
GBP on UK, USD on US).** Every live run also writes `prices_<MK>.csv` (SKU, ASIN, Market,
Currency, Regular price) from the CRM's ranked price for that market; UK and US runs write
only that file. Run it for all six markets. The shop currently prices everything in GBP, so
these files are imported only after Codex's staging spike selects the per-currency price
mechanism for Polylang + WooCommerce (roadmap step K); nothing here converts a currency.

### I. Report

1. Write `C:\q\pilot25\<UTC stamp>\PILOT25_REPORT.md` containing, for every step:
   - the commands and exit codes;
   - receipts and refusals, quoted verbatim;
   - spend per lane per market, with the total;
   - rows landed;
   - the engine-build receipt;
   - workflow results;
   - the storefront draft receipts (step J), with DeepL characters sent per market;
   - **tax rules per market** from the landed rows and the B2B outputs: the `b2b_tax_route_key`
     mix (UK_DOMESTIC_B2B, EU_TO_UK_B2B, UK_TO_EU_B2B, EU_DOMESTIC_OR_INTRA_EU_B2B, US routes),
     `dynamic_input_tax_rate_pct` and `input_tax_rate_source` counts, the UK VAT-inclusive
     convention on UK rows, US `state_tax_applies` / `marketplace_facilitator_handled` counts, and
     `case_b_assumption_status` for the 25 US products (dummy seed vs real `US Import Costs` rows).
2. If `gh` is authenticated on the PC, post it with `gh pr comment 9 --repo haqeeqiazadee-ux/Amazon-B2B --body-file <report>`. That comment wakes the cloud session, which then takes over scoring, product-strength coverage and the B2B follow-ups. Otherwise, finish with the full report text as the final message.

## 3. Stop conditions (report, then stop; never work around)

- Any modification needed in the main checkout.
- A guard refusal: `CHECKPOINT_STALE`, a lockout, `DEPENDENCY_NOT_READY`, `ESTIMATED_COST_EXCEEDS_CAP`, `PILOT25_BUDGET_CLAIM_STALE` (re-run `check` + `verify` for that market), a lock timeout, KILL_SWITCH or a breaker.
- A provider other than TikHub out of credit, returning 402 or 403 (TikHub: skip the lane, continue).
- The budget gate refuses (`check` or `verify`, exit 2), the dry run's `spend_ceiling_usd` differs from the gate's ceiling, spend for one market is above its caps ceiling (≤ $3.00), or the total is above $12.80.
- The DeepL quota gate refuses (step J, exit 2).
- Any secret about to be printed.

## 4. QA checklist for Codex (before the founder runs this)

- [ ] Step B resolves every input with the caps (incl. the caps-derived Icecat cache), copies only when absent or older, never moves, and parity (with caps) is the gate.
- [ ] Step D is skipped while the checkpoint is < 48 h; when run, it targets `-Checkout $WT -PythonPath $PY`.
- [ ] The budget gate (`pilot25_budget_gate.py`, re-QA round 2): `start` is immutable; `check` is fail-closed on the ledger, refuses under the state lock, and WRITES the per-market caps file whose `media_spend_ceiling = min(3, remaining)` is what the run's `--caps` and guard evidence bind to (`test_check_writes_the_reduced_cap_into_the_caps_file_the_child_governor_loads`); `verify` runs right before live.
- [ ] Step J is draft-only (no WooCommerce write), quota-gated, and translates only English-served rows.
- [ ] `requirements-e2e-cycle.txt` now carries `psycopg2-binary` for `confirm_landing_ddl.py`.
- [ ] Section 0b preconditions (credential rotation; IC gate) are acceptable as written.
- [ ] Step E's commands match `PILOT25_MEDIA360_RUNBOOK.md` and the cohort code in `4228d0b61`.
- [ ] Step G uses the real CRM button and the new dispatcher (`7eec1db97`). The Cancel button is not deployed yet (handoff item 2).
- [ ] The spend bounds and stop conditions are enough.
- [ ] Any change to hard rule 1.
