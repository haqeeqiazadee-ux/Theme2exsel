# theme2exsel envision-connect.com: full website and workflow completion

Execution prompt. Founder request, 4 Nov 2026. Paste into a new Claude Code session on Opus or Fable, started in
`C:\Users\PC\Projects\amazon-dropship-scoring`. Started new so the guard hook is loaded.

## 1. Mission and acceptance

**Mission:** make envision-connect.com a fully operational theme2exsel store with every workflow automated: DHL
shipping, MOQ, VAT with the founder's formula, price updates, emails, orders into the sales chain, and commissions.

**Run without stopping.** Work continues until every item in section 9 is PASS or is a recorded founder item with its
fallback live. Nothing waits on the founder except the items in section 7. A blocked item is recorded and the next one
starts. The only stop conditions are in section 7.

**This is a completion, not a rebuild.** The store already runs theme2exsel. Read section 3 before planning anything.

**Final verdict rule:** the acceptance outcome is the section 9 matrix, re-measured on the live store at the end. Never
write "fully operational" while any row is below PASS. State each row as PASS, FOUNDER, or BLOCKED.

## 2. Roles, authority and routing

- **Claude owns execution:** planning, the disk checks, code, Lane 0 scripts, deploys, and the mechanical git commands.
- **Codex owns final QA authority:** Codex alone decides PASS or FAIL per file, per wave and at the end. Run it as
  `codex exec -m gpt-5.6-sol -s workspace-write -C <qa-dir> --add-dir <worktree> --add-dir C:/q/disk-first --add-dir C:/q/icqa --add-dir C:/q/t2x-env/guard_mirror - < card > log`.
  The MCP lane is down. Only Codex may run `disk_first.py qa-result`, and the hook refuses it from Claude.
- **Codex's sandbox cannot read `~/.claude`.** It uses the byte-identical copy in `C:/q/t2x-env/guard_mirror/`, checked against
  `GUARD.sha256` there, and passes `--settings C:/q/t2x-env/guard_mirror/settings_hook_snapshot.json` to `verify`. Claude also runs the
  real `verify` outside the sandbox after each file, and the receipt goes in the Codex card.
- **Claude's copy of the QA skill has a stale block** saying Codex is unavailable and Claude may self-accept. It does
  not apply to this run. Codex is available. Use the Codex copy at
  `C:\Users\PC\.codex\skills\intelligence-chain-full-qa\`. If Codex is down, queue the file unaccepted and work on files
  that do not depend on it. Claude never accepts its own work.
- **Git authority:** Codex's sandbox cannot run git on `C:/q` worktrees. Claude runs `git add` and `git commit` for a
  single file only after Codex's PASS is recorded, then Codex re-verifies the committed state.
- **Delegation and routing (control-room):** Lane 0 Python for anything deterministic. Sonnet for bulk reading. Opus or
  Codex for clear-spec work. Every Agent call carries `model:`. Fan out only for independent streams. One writer per
  path. Antigravity, Python SaaS Gurus and Jules are not used in this run: a third lane adds cost and no needed
  independence. Ledger line per delegation in `.control-room/ledger.jsonl`, using the `t2x-` task prefix.

## 3. What the disk and the live store already show

Measured read-only on 4 Nov 2026 (`C:/q/t2x-env/live_survey.json`, `live_theme_compare.json`, `disk_inventory.json`).
Treat these as leads and re-measure in Wave 0.

| Fact | Value |
|---|---|
| Live store | `https://envision-connect.com`, docroot `domains/xtreme-sols.com/public_html`, theme `theme2exsel` 1.2.5-dev |
| Catalogue | 11,750 published products, 8,074 with a price above 0, 4 orders, GBP, base NL, `envision_uk_launch=yes` |
| SSH | `.env.local` `WP_SSH_*_TRADE` works (account u589424892). `WP_SSH_*` plus `WP_SSH_PASSWORD_ENVISION` is **rejected**, though `live_theme_sync.py` and the Envision README still use it. Fix that first |
| Python | Bare `python` has paramiko. `AppData/.../Python314/python.exe` is for repo work and has no paramiko |
| mu-plugins | All 7 files in `envision-connect/mu-plugins/` are byte-identical to live. 5 of them are **untracked** in git and `envision-pricing-bridge.php` is uncommitted. Live also has 2 `.disabled` files |
| Theme bytes | The 13 dirty theme files in the main checkout are what Envision runs. They are not on `main`. `languages/*` on Envision differs from both. exsel.shop runs mostly `main` bytes, so **never deploy Envision's theme there** |
| Shipping | Zone "United Kingdom" has only `free_shipping`, disabled. NL, DE/BE/FR and Rest of EU have flat and free rates. No DHL method. UK is the launch market, so check whether UK checkout can complete at all |
| MOQ | 0 products have `ff_moq`. 3,628 have min-quantity meta from `wc-min-max-quantities`. The MOQ sheet run is still in progress |
| Payments | Live Stripe (`testmode=no`), plus Klarna, WooPayments, PayPal, BACS and others enabled. **Real money can move on this site** |
| Taxes and mail | 28 tax rates, `wp-mail-smtp` set to SMTP, VIES reverse charge and evidence already in the pricing bridge |
| Code without a site path | `DHL_Shipping.gs`, `VAT_Link.gs`, `MOQ.gs`, `Warehouse_Route.gs` run only in Apps Script. No code on disk reads Woo orders into the CRM chain |
| Other sources | `domains/exsel.ai` is not on either SSH account: check hPanel. `shop.exsel.ai` lives at `domains/shop.exsel.ai` and serves exsel.shop |

**Theme audit (PR #164, `qa/theme2exsel-full-qa-20261104/`):** not accepted. Package gate fails at 171/301 with smoke 0/20
because `prototype/scripts/theme_stubs.php` lacks `untrailingslashit` and `wp_create_nonce`. Deployed `.mo` files lag
source. All legal pages show one English notice. The quote flow on exsel.shop loses the product at `/contact-us/`.
The Italian checkout heading is English. Use `33 VERIFIED, 21 GAP, 5 BLOCKED, 1 N/A`; never quote Claude's stale totals.

## 4. Source of truth

Read in this order: this prompt; `reports/handover/HANDOVER-2026-11-04-session-merged-and-accomplished.md`;
`qa/theme2exsel-full-qa-20261104/CODEX_FINAL_RECONCILIATION.md` and `CODEX_LIVE_BROWSER_EVIDENCE.md`;
`roadmap/phase2/amazon_own/envision-connect/README.md` (its account line is stale); `reports/audit/system_audit_20261104/AUDIT_REPORT.md`;
`reports/handover/CODE-SUMMARY-2026-11-03-fms-dhl-sales-commission-moq-vat.md`; memory files `vat-link-final-dynamics`,
`exsel-shop-live-store-facts`, `hostinger-cloud-pro-to-enterprise-migration-20261101`, `theme2exsel-gate-broken-stale-deploy`,
`exsel-payment-platform-state`, `fms-cost-reduction-eu-to-uk-only`, `offer-price-is-cogs`, `donut-browser-default`,
`donut-apps-script-live-edit`, `drive-move-drops-inherited-access`, `dhl-uk-customs-envision-ior`, `codex-sandbox-windows-facts`.
Code on disk beats any document. Live bytes beat any label: compare hashes, never `Version:`.

## 5. The disk-first guardrail (mandatory, enforced by a hook)

No line of code is written until the guard allows it. Installed at `C:\Users\PC\.claude\hooks\disk_first\`.

**How it works:**
- A global `PreToolUse` hook refuses Write, Edit and shell writes to code files in this repo and all its worktrees unless
  an open claim exists for that exact path. Generated `.min.*` and `.l10n.php` are not claimed: they are checked with
  their source file.
- `disk_first.py claim` runs the search itself over 6 repos plus 4 required snapshots: Hostinger Envision, Hostinger
  shop.exsel.ai, Hostinger exsel.ai, and the Drive workflow-folder scripts. A missing or stale snapshot (over 72 h) blocks
  all website claims.
- `verify` runs after writing and catches what the hook cannot see: any changed code file with no claim, and any new
  function or class whose name already exists elsewhere uncited.

**Before every file:**
1. Search and open what you find. Then:
   `python "C:/Users/PC/.claude/hooks/disk_first/disk_first.py" claim --path <abs> --task "<why>" --terms "<symbols,hooks,tables,domain words>" --decision <d> --read <path:start-end> --reject "<hit path>=<why it cannot be used>"`
2. Decisions: `reuse_as_is` (no write: call the existing code), `extend_existing`, `replace_existing`,
   `new_code_required`, `defer_or_skip`. A new file is refused until each strong hit is cited or refused with a reason.
3. Weak search terms are a defect. Use real symbol names. Codex re-searches independently and fails the file if the
   claim missed existing code.
4. Never edit `disk_first.py`, `policy.json`, the claims, the ledger or the hook entry in settings. If the guard blocks
   you wrongly, record it as a founder item and move on. Do not work around it.

Also run once per wave, as the global protocol requires:
`python C:\Users\PC\second-brain\tools\reuse_gate.py --project <worktree> --task "<wave>" --terms "<keywords>" --max-files 200000`.
Search the other repos the founder named too. Commit messages for new files say what was searched and why nothing fit.

## 6. Per-file Codex QA loop

Founder order: every changed file is QA'd through `/intelligence-chain-full-qa` by Codex, as you go. This overrides the
two-round PR rule for this run.

```
claim -> edit ONE file -> own check (lint, its test) -> Codex card -> Codex verdict
  PASS  -> Codex: qa-result PASS -> Claude: git add <file> + commit -> Codex re-verifies HEAD -> next file
  FAIL  -> Codex: qa-result FAIL -> fix only the findings -> same claim -> new Codex run (3 cycles at most)
  3rd FAIL -> guard blocks the file -> restore last accepted bytes -> record in BLOCKERS.md -> next independent file
```

- **Codex runs:** `C:\Users\PC\.codex\skills\intelligence-chain-full-qa\scripts\run_full_qa.py run --repo <worktree> --mode external --input <file> --gate-program <file_gate.py> --source-evidence <manifest.json> --behavior-verifier <verifier.py> --category syntax --category semantics --category logic`.
  Read its `references/source-first-contract.md` first. The gate must print only JSON with `verdict` and `failed_check_ids`.
  Exit 0 is only a harness pass: Codex also reviews behaviour, and exit 3, 4 or 5 is not a pass.
- **Recording the verdict:** Codex writes `C:/q/icqa/<run>/file_verdict.json` as `{"verdict":"PASS","reviewer":"codex","file":"<repo-relative>","sha256":"<current bytes>","qa_receipt":"<run_full_qa receipt path>"}`,
  then runs `python C:/q/t2x-env/guard_mirror/disk_first.py qa-result --path <abs> --verdict PASS --receipt <that file>`. The guard refuses a
  receipt for any other bytes. A FAIL takes any receipt file. Later edits to a receipt fail `verify`.
- **Deleting or renaming** a code file counts as changing it: claim it as `replace_existing` first. A rename needs a claim for both paths.
- **Known limits of the guard, which Codex covers:** a hook cannot read intent, so a shell write through a variable or a script slips the
  hook but not `verify`, which also reports deletions and renames. Terms chosen to miss existing code pass the claim, so Codex's own duplicate search is required on every file.
  This is one machine with no secret, so a determined forger could rewrite the ledger: the guard stops mistakes and shortcuts, and git
  history plus Codex's independent receipts are the backstop.
- **Bootstrap (Wave 0, step 5):** Codex, not Claude, writes the QA kit in `C:/q/icqa/t2x-kit/`: a manifest generator built on
  `python C:\Users\PC\.codex\skills\intelligence-chain-full-qa\scripts\source_evidence.py <worktree>`, and a behaviour verifier answering
  `--qa-case positive|negative`. The bootstrap gate is `disk_first.py verify`, whose JSON already meets the gate contract. The kit must
  reject a deliberately bad file before any product file is accepted.
- **`scripts/t2x_envision/file_gate.py`** is the first product file, accepted through that bootstrap and then replacing it as
  `--gate-program`. It composes existing checks only: `disk_first.py verify --repo <wt> --base <baseline> --file <f>`; `php -l`,
  `py_compile`, `node --check` by suffix; `pytest` for the touched area; and, by path, the harnesses in section 8.
- **The Codex card must require:** an independent duplicate search of its own; a check that the claim's decision was
  right; every input enumerated, not just samples; attacks on money, VAT, price exposure, secrets; the five QA criteria
  (syntax, semantics, logic, security, business relevance). First card closes the whole defect class.
- **Generated files** (minified, `.mo`, `.l10n.php`, `manifest.json`) are named in their source file's verdict, by hash.
  Every changed file is named in a verdict.
- **Behaviour, not receipts:** a test must exercise the behaviour and include a control that fails when the code is wrong.
- Budget note: earlier rounds took 10 to 25 minutes per file. Keep each file small. Do not pack unrelated changes into
  one file to save rounds.

## 7. Safety guardrails, mutation boundaries, non-goals

**Never:**
- print secrets. Never put a key in a repo, receipt, prompt or log; use the existing env and credential paths.
- let Real Supplier Price, duty, import VAT, Net GP or any formula figure reach a browser, page source, REST response,
  email, Woo meta readable by customers, Sheet A or a packet. Add a test that scans rendered output for planted values.
- send Drive data off this PC: IDs, names, contents. Never commit or push anything from `C:/q/t2x-env/sources/workflow_sheet_scripts`
  or `local_refs.json`. Search Drive only with `drive-search`, after reading `C:\Users\PC\skill-webhook\DRIVE-SEARCH-GUIDE.md`.
  Add a lint to `file_gate.py` that fails on a new Drive-style ID. Script found only in Drive: call it in place, or
  record a founder item before copying it to the repo.
- place a real order, charge a card, or send mail to a customer. Payment tests with test cards run only on a localhost
  clone in provider test mode. Real checkout evidence is a founder step.
- change Drive sharing, enter passwords or API keys in a browser, or create accounts.
- touch DE/FR engines, `exsel.shop`, or other sessions' dirty files. Worktrees `C:/q/lv02/c` and `C:/q/lv03/c` belong to another session.
- enable commission payout. `ck_commission_run_no_payout` stays. Commission runs stay `shadow`.
- edit Landed Costs back on, or feed prices from `Supplier Costs` or `Daily Upload`: they are unchanged since August.

**Live store writes** are allowed by this founder request, through the repo's tools, each with: a backup first
(`mysqldump` via a 600 option file, since `wp db export` silently writes nothing here), a receipt on disk, a LiteSpeed purge,
and a rollback tested once. Bulk changes run as a dry-run diff, then a 10-product canary, then batches with a verified
read-back. A price move over 25% from the current live price goes to a hold list, not the store. A control-room M2 audit
and Codex gate run before the first write to each new surface, then work proceeds on green with no founder wait.

**Founder items (queue in `FOUNDER_ACTIONS.md` with the live fallback, then continue):** Stripe and carrier contract keys,
DHL production enablement, Apps Script consent screens, legal facts (registration, privacy contact, seller and payment
roles, country terms), real supplier prices, the real test order, tracker sharing, hPanel sign-in. Schema migrations are
Codex or founder only.

**Stop only for:** a Drive breach; a leaked secret; loss of data; or a live store outage a rollback did not fix. Tell the
founder at once, with evidence.

**Non-goals:** new design; Electro; other storefronts; the NL engine; paying commissions; adding providers; fixing the 9
failing dashboard tests unless a change here touches them. Product catalogue gaps are reported, not invented.

## 8. Waves

Run in order. Independent items within a wave may run in parallel, one writer per path. Lane 0 first throughout: use
Python scripts for the search, diff and read-back work.

### Wave 0: baseline, sources, gate
1. Fill the 4 snapshots in `C:/q/t2x-env/sources/<name>/`, each with `SOURCE_MANIFEST.json`
   (`fetched_utc`, `file_count`, `method`): the Envision and shop.exsel.ai trees over SSH, excluding uploads and cache and
   masking `wp-config.php`. exsel.ai via hPanel in **Donut Chromium**, the website list at the Hostinger panel. Drive folder scripts:
   the folder link is in `C:/q/t2x-env/local_refs.json`; list the sheets locally and read their bound scripts via Donut, keyboard only.
2. **A source that cannot be fetched does not stop the run.** No site found, not signed in, or consent needed: write
   `{"status": "unavailable", "fetched_utc": ..., "evidence": "<what was tried and what it returned>"}`. The guard accepts that, and it
   goes in `FOUNDER_ACTIONS.md`. Every snapshot still expires after 72 h, so refetch it. Codex checks the evidence. Never mark a source
   unavailable that you did not try.
3. `disk_first.py sources --profile website` must return no problems.
4. Create worktree `C:/q/t2x-env/wt` on `feat/t2x-envision-20261104` from `origin/main`. Check live sessions and leave the dirty main
   checkout untouched. **Baseline import:** a Python script runs one `claim` per file, citing the source file, then copies in the 13 dirty
   theme files and the mu-plugins, **only if their hashes still equal live**. One Codex verdict names every file by hash and confirms
   no authoring. Commit, and record that SHA as `--base` for all later verify calls.
5. Codex builds the QA kit (section 6). Then build `file_gate.py` and the Codex card through it, with one deliberately failing case.
6. Re-measure section 3 into `reports/t2x_envision/baseline.json`.
7. Fix the SSH credential in `live_theme_sync.py` and the Envision README (extend, keep exsel.shop's target intact; add an Envision target).
8. Build a clone on localhost for browser and payment tests. **The existing tools do not fit:** `staging_setup.py` shares the production
   database, and `devclone_provision.py` targets Fairfields only. Read both, then write `scripts/t2x_envision/local_clone.py` under a claim
   rejecting them with those reasons: PHP 8.3 built-in server, MariaDB 13 (both installed), Envision files from the snapshot, a dump with
   customers and orders removed, mail to a local file sink, Stripe in test mode, no live keys. It must refuse any non-localhost target.

### Wave 1: theme acceptance gaps
Using `prototype/scripts/package_theme.py` (it mutates: run in an isolated copy): add the 2 missing stubs to `theme_stubs.php`
until the gate is whole with 20/20 smoke. Build, then deploy with per-file hash verification, including catalogues. Fix the
legal notice localisation and Italian heading. Confirm `envision-enquiries.php` keeps product context on Envision. Fix the
stale `shop.exsel.ai` kicker and the hard-coded H1. Commit the mu-plugins' verified state.

### Wave 2: shipping (DHL)
Reuse `DHL_Shipping.gs` and its packing, rates and customs, including `Warehouse_Route.gs`. **Default design:** a thin
`WC_Shipping_Method` in an Envision mu-plugin calls a signed endpoint on the existing private script (pattern:
`vlPortalSignature_`), returning only a price and service. Cache by cart signature. On any failure it shows "shipping by quote"
and never £0. Compare with a parity test against `verify_dhl_sheet.py` fixtures. If the Apps Script consent is a founder step,
keep the fallback live and queue it. The DHL environment stays `test`, proven on 27 Oct to return live account rates. Label
booking is out of scope until production is enabled. Add a real UK zone method, because the UK launch has none enabled.

### Wave 3: MOQ
Reuse `engine_variables.moq_for_route`, `MOQ.gs` and the `Envision-connect.com` tab of Product Metadata. EU-UK £1,000,
UK-UK £200. FMS factor 0.75 only for EU supplier to UK destination. Sync tab to Woo (`ff_moq` for theme display plus the
existing min-max plugin meta) via `roadmap/phase2/pdp_build/import_staging_meta.py` or Woo REST. Checkout must enforce it
server-side. Rows with no supplier price stay enquiry-only; never invent an MOQ. Schedule it with the existing scheduler.

### Wave 4: VAT
**Customer-facing:** keep `theme2exsel_presentation_rule`, Woo tax rates and VIES in the bridge. Test GB, NL, DE, US, reverse charge.
**Founder's formula (`vlFormulaPlan_`), internal only:** Real Supplier Price placeholder 0.75 of shown cost until typed; import VAT
= max(DHL VAT per unit, 20% x (Real Price + (freight + duty) / qty)); import price + shipping; Flat Rate 8.5% of sell price; net cost;
net GP; **under 5% is Disapproved**, Pending until cost is final. Do not re-implement it: the order enters the existing sheet flow
(Wave 6) and the calculation runs where it already runs. The site sees Approved, Disapproved or Pending only.

### Wave 5: price updates
Reuse `roadmap/phase3/woo_price_sync_loop.py` (dry-run default, 100-item batches, delta-only). Two extensions are needed, each under its own
claim and Codex verdict before any live canary. Its `--execute` always exits 2 with `BLOCKED: M2 founder gate`: replace that with a gate
requiring a same-day acknowledgement file naming this founder request, Envision as the only store, the dry-run hash, and the hold-list rule.
Its store map lists Envision for DE, FR, ES and IT: add the UK launch. Prices follow FMS (`integrations/fms/`), including its 84% fresh
figure and 5 old suppliers: exclude offers older than a stated limit and report them. Never from stale tabs. Use `.env.local`
`WOO_EU_*`. Apply the hold-list rule. Schedule through the existing crm-sync job. Prove delta-only with a second run writing 0 rows.

### Wave 6: orders into the existing chain
Do not build a parallel ledger. A paid or on-hold Woo order becomes a row at the start of the chain already QA'd ACCEPT 6/6:
Final Dynamics -> VAT Calculator -> Sales Log -> Sales Transactions -> `reconcile_sales_transactions.py` -> CRM ledger ->
`refresh_commissions.py` (commission v3, shadow) -> dashboard. **Default design:** a new `crm-sync` step in
`scripts/cloud/cloud_crm_sync.py` polls Woo REST with its existing secrets, so the site holds no Sheets credentials. Idempotent by
order ID. GBP only: `generate_commission_events.py` skips other currencies by founder rule. Add the source to
`apps/crm_web/app/lib/server/salesLifecycle.ts` so the control centre shows it. Check every reader of each changed table.

### Wave 7: emails
Reuse `roadmap/phase2/amazon_own/emails/ff-amz-emails.php` and the 11 WooCommerce templates and plain variants beside it, `tests/php_harness/render_email.php`
and `envision-enquiries.php`'s `wp_mail`. Add Envision branding only, from `sales@envision-connect.com`. Include MOQ and shipping notes.
Trigger all 11 on the clone, read them in the sink, scan for planted cost values. On live, one test only, to the founder's mailbox.

### Wave 8: payments readiness
`exsel-payment-bridge` and `services/pod-engine` exist; read `POD_INTEGRATION.md`. Audit the enabled gateways against what the founder
ruled. Report a recommendation on the many live gateways, with no change to any gateway without a founder item. Full checkout runs on
the clone in test mode. Pricing lock must hold for anything unpriced (`envision-cart-price-guard.php`).

### Wave 9: end-to-end and handover
Run the section 9 matrix on the live store, read-only where money is involved. Browser evidence in Donut Chromium, desktop and mobile,
with screenshots written to files. Codex final QA over the whole branch. PR per wave as it lands: merge on CI green, Codex wave PASS and
no secret or Drive-ID lint hit. `gh pr merge N --merge --match-head-commit <sha>`; never auto-merge. Log and learn.

## 9. Acceptance matrix

Each row needs a command, its result and a file path. Controls included.

| # | Row | PASS means |
|---|---|---|
| A1 | Guard | Every changed code file has a claim and Codex PASS; `verify` PASS; hook still installed |
| A2 | Theme gate | `package_theme.py` whole, smoke 20/20, live per-file hashes equal the build, catalogues included |
| A3 | Pages | Home, search, category, product, cart, checkout, account, enquiry and legal open, at desktop and mobile, for UK and EU |
| A4 | DHL | A real product to GB, NL, DE returns the same as the sheet engine for the same input; failure shows quote, never £0 |
| A5 | MOQ | Sampled rows from every status match the tab on the page; below-MOQ checkout refused server-side; missing price shows enquiry |
| A6 | VAT | Customer VAT correct per country and VIES; formula matches the sheet on 5 worked cases; planted Real Price never appears anywhere public |
| A7 | Prices | Delta-only proven, hold list works, second run writes 0, live values read back |
| A8 | Emails | All 11 render on the clone, correct language and figures, enquiry mail arrives, no cost leak |
| A9 | Order chain | A clone test order reaches Final Dynamics through dashboard in a marked test row, then is removed. Idempotent on rerun |
| A10 | Commission | Runs for the order in shadow. No payout possible. Re-run confirms it |
| A11 | Payment | Clone test-mode checkout completes; live real order listed as a founder step, not claimed |
| A12 | Rollback | Each live change has a tested restore |
| A13 | Disclosure | `FOUNDER_ACTIONS.md`, `BLOCKERS.md` and this table name everything not PASS |

## 10. Speed and performance

Minimal output: per token rule 8, print only the final packet or a decision request. Scripts print one receipt line. No screenshot
loops: use `get_page_text`, or write to files. Read fragments. Batch independent reads. Long jobs in the background, since the 10-minute
cap orphans children. Write scripts with the Write tool, because heredocs eat backslashes. Paths on Windows stay short (`C:/q/...`). Use
`write_bytes` or `newline=""` to keep line endings. Set `MSYS_NO_PATHCONV=1` for `origin/main:path`.

## 11. Result packet

Write `reports/t2x_envision/REPORT.md` with Plan, Output, Validation Results, Corrections Applied, Lessons Captured and Final
Recommendation, the evidence packet with the section 9 matrix, spend, and every PR. Chat gets only: matrix verdicts, PR links, what the
founder must do, and what was not verified. Update `reports/task_code_log/Claude_Task_Code_Log.xlsx` and
`C:\Users\PC\Documents\AI-Code-Change-Log.xlsx`, and re-read them. Save lessons to the second brain with `agent: claude`.

## 12. Prompt validation

Validated with `python scripts/oneshot/validate_prompt_contract.py prompts/execution/THEME2EXSEL_ENVISION_FULL_BUILD_20261104.md --write-report`
plus a Codex pass over this prompt and the guard. Report: `qa/prompt-validation/`. If you change this prompt, validate it again.
