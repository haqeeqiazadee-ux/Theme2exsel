# Claude Fable 5 — Omniforge + POD autonomous execution

## 1. Mandatory roles and authority

- **Claude Fable 5 owns execution.** Use only `claude-fable-5` for this run.
  Claude inspects the physical repository, reproduces claims, implements
  approved local fixes, writes tests, and returns evidence.
- **Codex owns final QA and all git authority.** Claude must not commit, push,
  merge, reset, stash, unstage, deploy, activate POD, or mutate production.
  Codex independently verifies the result and alone decides whether to stage or
  commit each explicit path manifest.

Claude delegates internally only when tasks are file-disjoint. Claude remains
responsible for merging subtask evidence into one result packet. Do not allow
two writers to edit the same file concurrently.

This repository's stricter local contract permits **Claude and Codex only**.
No additional execution or review role is authorized by this prompt.

## 2. Objective

Take over two existing Claude handovers without using the founder as a
messenger:

1. **WP-P / Omniforge product-spec compliance:** reconcile the multilingual,
   row-level `ff_specs` scrub source fix, tests, receipts, backups, and isolated
   commit boundary. Do not repeat the completed production write.
2. **POD payment engine:** independently verify and repair `pod-002` assignment
   controls, then implement the next dependency only: **S0.3 PaymentLedger**.
   Do not start S2.5, S0.5, or S2.7 until Codex accepts S0.3.

The outcome is locally complete, reproducible, path-isolated code with honest
evidence. Production remains unchanged.

## 3. Source of truth

Read these before editing:

- `E:\E-downloads\Omniforge Final implementation.txt`
- `E:\E-downloads\COD payment integration strategy.txt`
- `reports/WP-P-dmcc-production-hotfix.md`
- `.control-room/cards/pod-001-theme2exsel-pod-integration.md`
- `.control-room/cards/pod-001-commit-manifest.txt`
- `.control-room/cards/pod-002-assignment-layer.md`
- `.control-room/cards/pod-002-commit-manifest.txt`
- `roadmap/phase2/amazon_own/POD_INTEGRATION.md`
- `COD_PAYMENT_MODULE_STRATEGY_2026-07-26.md`
- `services/pod-engine/`

Treat handover claims as hypotheses. Physical files, focused test output,
hashes, and read-only receipts outrank prose.

## 4. Scope, non-goals, and mutation boundaries

### WP-P lane

- Verify the Python producer, PHP worker, surgical writer, live verifier, tests,
  report, backups, and evidence files actually exist and agree.
- Reproduce local behavioral and emitter tests.
- Fix only proven source/test/governance defects.
- Create or repair an explicit WP-P commit manifest containing every artifact
  required for the source fix and its reproducible tests. Evidence/backups may
  be classified separately; never silently omit them.
- Record image-level discount-claim screening as a separate follow-up; do not
  invent OCR results.
- **Never SSH, SFTP, call WordPress mutation commands, purge caches, or rewrite
  live product metadata in this run.**

### POD lane

- Reproduce `pod-002` assignment tests and re-derive:
  hard-gate precedence, deterministic keyed assignment, holdout floor/cap,
  bounded exploration, unrescuable-tail exclusion, production-secret guard,
  assignment provenance, and idempotent migration behavior.
- Repair any proven defect before continuing.
- Implement S0.3 as an append-only, auditable PaymentLedger with explicit
  schema/migration, idempotency keys, identity/order/decision references,
  monetary integer-minor-unit fields, timestamps, event provenance, and
  reconciliation-safe state transitions.
- Preserve POD-001 and POD-002 behavior and their separate manifests. Create a
  new `pod-003` task card and explicit commit manifest for S0.3.
- **Never enable `FF_POD_ENABLED`, configure live secrets, deploy the service,
  create live POD traffic, or perform production DB writes.**

### Repository safety

- The worktree is intentionally dirty with concurrent lanes. Preserve all
  unrelated staged and unstaged changes.
- No `git reset`, `git checkout --`, `git restore`, `git clean`, stash, global
  staging, or broad formatting.
- Do not modify the 111 MB legacy workbook.
- Do not print or persist secrets.

## 5. Execution workflow — Python-first automation

1. Inventory both handovers and map each claim to a physical artifact.
2. Capture scoped `git status` before edits.
3. Run the narrow existing tests before changing code.
4. For every defect, add a failing regression test first.
5. Prefer a small Python inspection or verification script over manual,
   repetitive shell work. Reuse repository utilities rather than duplicating
   parsers, scrubbers, HMAC logic, or database helpers.
6. Apply the smallest fix that closes the demonstrated failure.
7. Run a de-sloppify pass: remove tautological tests, framework tests,
   accidental broad regexes, dead branches, debug output, and redundant
   defensive logic while retaining business-invariant coverage.
8. Re-run all scoped gates from a repository-writable pytest temp directory.
9. Verify every manifest path is present, scoped, and has no mixed
   staged/unstaged state. Do not alter the index.
10. Write one JSON and one Markdown result packet under
    `reports/qa/fable5-omniforge-pod-autonomous-20260727/`.

## 6. Prompt validation workflow

This prompt is execution-eligible only after:

```powershell
python scripts\oneshot\validate_prompt_contract.py prompts\qa\claude-fable5-omniforge-pod-autonomous-execution-2026-07-27.md --write-report
```

The validator must report `111/111`. Then run a short Claude read-only sanity
pass against the prompt. Codex accepts or rejects that feedback and remains the
final authority. If either gate fails, correct and revalidate the prompt before
execution.

## 7. Speed and performance rules

- Inspect once, cache file inventories, and batch independent read-only checks.
- Use `rg` and focused tests; never scan large data, backups, workbooks, or
  virtual environments without a specific reason.
- Do not rerun a passing expensive gate unless relevant source changed.
- Stop after two failed approaches to the same external blocker and report it;
  do not loop blindly.
- Keep Fable context compact by referencing source files instead of pasting
  their contents into follow-up prompts.

## 8. Required validation

Run the applicable commands, adapting only temp paths:

```powershell
$env:PYTHONPATH = (Resolve-Path 'services\pod-engine').Path
.\.venv-crm-qa\Scripts\python.exe -m pytest services\pod-engine\tests -q --basetemp .codex-temp\pytest-pod-autonomous
.\.venv-crm-qa\Scripts\python.exe -m pytest tests\test_manifest_parity.py tests\test_pod_theme_contract.py -q --basetemp .codex-temp\pytest-pod-contract
.\.venv-crm-qa\Scripts\python.exe roadmap\phase2\amazon_own\verify_amazon_own_build.py
```

For WP-P, run the focused `dmcc/spec/import` tests and
`scripts/enrichment/import_to_wp.py --self-test`. Run Ruff with an available
local Ruff executable only over changed/scoped Python paths. Run
`git diff --check -- <scoped paths>` and report unrelated failures separately.

PHP lint may only be claimed when a real PHP runtime executed it. Existing
on-host receipts can validate the historical production write, but new PHP
changes remain blocked until a fresh on-box `php -l` pre-flight.

## 9. Result packet contract

The JSON packet must contain:

- `verdict`: `APPROVED_LOCAL`, `FIXED_WITH_REMAINING_RISK`, or `BLOCKED`
- `model`: exact Claude model
- `lanes`: independent WP-P and POD objects
- `claims_verified`, `claims_rejected`
- `defects_found` with severity, reproduction, fix, and regression test
- `files_changed`
- `tests` with commands, exit codes, and counts
- `manifests` with path counts and mixed-state checks
- `production_mutations`: must be an empty array
- `open_external_gates`
- `next_dependency`

The Markdown packet must summarize the same facts without inflating claims.

## 10. Release decision

Claude ends after local verification and packet creation. It must not claim
production readiness while PHP lint, authenticated journeys, deployment,
activation, or live configuration remain unperformed. Codex independently
reviews the packet and diffs. **Codex owns final QA and git authority.**
