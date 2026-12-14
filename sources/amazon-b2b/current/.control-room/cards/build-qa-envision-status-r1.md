# Task card build-qa-envision-status-r1: Codex round-1 review of the Amazon-B2B Envision catalogue status PR (2026-11-11)

Card status: immutable once dispatched. Date: 2026-11-11. Lane: 3 (Codex, sandboxed, read-only review).

## Mission and objective

Review Amazon-B2B PR 237, "Envision catalogue status for the ITScope planner" (branch
`feat/envision-catalogue-status-20261111`, head `be2ccca7`). It adds the table `app.envision_catalogue_status`,
the writer `scripts/t2x_envision/envision_status_db.py`, `moq_sync.py --record-status`, and the daily wiring in
`moq_daily.py`. Look for defects in the lines it changes and in their direct callers. The outcome is a verdict of
ACCEPT, ACCEPT_WITH_FIXES or REJECT, with findings ranked P1/P2/P3. This is round 1 of 2 under the founder's
two-round rule. Every round-1 finding is fixed in one push; round 2 re-checks those fixes. After round 2, only a P1
in changed lines blocks the merge.

## Roles and authority

- Claude (Opus) is the execution controller for this card. It owns task delegation and routing, the fix round,
  the backlog and the founder report.
- Codex owns final QA for this PR. Codex final QA authority covers the verdict. Git authority (commit, push, merge)
  follows the verdict and is not granted by this card. No write, migration or deploy authority is granted.
- Antigravity, Jules and Python SaaS Gurus are not used on this card (not applicable).
- Task delegation and routing: the controller delegated this one review to Codex; Codex does not delegate further.

## Source of truth (read these; nothing else is required context)

1. The change: worktree `S:/q/b2b-envision-status`. Read `git -C S:/q/b2b-envision-status diff 9bdf3e68 be2ccca7 --stat`,
   then the hunks of `git -C S:/q/b2b-envision-status diff 9bdf3e68 be2ccca7`. The commit message summarises it.
2. The reader on the other side (already merged, Scraper-app): `S:/q/itscope-followup/services/feed-management/itscope/envision_source.py`
   (it reads `ean13, status` from this table) and `itscope/token_budget.json` (how each status plans).
3. The code it reuses: `scripts/t2x_envision/set_prices_db.py` (the write pattern and the `connect` it shares),
   `scripts/t2x_envision/moq_sync.py` (`status_class`, `moq_tab_rows`, `plan`), `scripts/t2x_envision/set_prices_sources.py`
   (`normalise_ean`), and `supabase/migrations/20261111120000_envision_product_pricing.sql`.
4. The controller's receipts, all in `S:/q/codex-envision-status`: `tests.log` (the touched suites, 187 passed, the
   PostgreSQL test included), `e2e.json` (a one-off disposable-PostgreSQL run: migration, writer, the ITScope reader
   as a read-only role, the planner's classes) and `disk_first_verify.json` (the disk-first guard's verify: DF-04
   name collisions only; judge whether any is a real duplicate).

Live databases, the WooCommerce store, Google Sheets and Railway are out of reach of the sandbox: such claims are
NOT_CHECKABLE.

## Scope, non-goals and mutation boundaries

- Scope: every changed hunk and its direct callers. Check in particular:
  - the status of each product equals what `moq_sync.plan` reads from the same tab row (the class it stores as
    `ff_moq_status`), and `no_row`, `conflict` and `awaiting_moq` cover every other case;
  - the migration's status list equals `envision_status_db.STATUSES`, and its `ean13` check matches `normalise_ean`;
  - the replace is one transaction, the shrink guard cannot be bypassed, and the pending-migration and
    nothing-to-record paths write nothing;
  - no DSN or row content reaches a receipt or a log;
  - `moq_sync` records only with `--record-status`, from the same tab read and product fetch as its plan;
  - `moq_daily` records once per executed cycle (also with zero deltas) and never in a dry cycle;
  - the reader contract: `envision_source.read` gets `(ean13, status)` rows it accepts.
- Non-goals: no review of lines the PR does not touch; no strategy re-review; no code writing.
- Guardrails and safety: read-only on the worktree and the Scraper-app worktree. Write only inside
  `S:/q/codex-envision-status`. No network, no git state changes, no migrations, no pushes. Never print secrets,
  DSNs or tokens; cite path and line only. Do not open `.env*` files, credential stores or the change-log workbook.

## Workflow (python-first, minimal output)

Use deterministic Python or `git grep` one-liners for mechanical checks. Keep speed and performance in mind:
read the diff hunks and the code they call, not the whole repository, and output nothing but the result packet.

1. Read the diff, then trace `moq_daily.cycle` -> `moq_sync.main` -> `envision_status_db.status_rows` -> `record`.
2. Compare the migration with the writer's constants and with the reader's query.
3. Optionally run the tests that need no database:
   `cd S:/q/b2b-envision-status && python -m pytest -q -p no:cacheprovider tests/t2x_envision/test_envision_status_db.py
   tests/t2x_envision/test_moq_sync.py -k "not clone"`, with TEMP inside `S:/q/codex-envision-status/tmp`.

## Verification commands (examples)

- `git -C S:/q/b2b-envision-status diff 9bdf3e68 be2ccca7 --stat`
- `git -C S:/q/b2b-envision-status show be2ccca7 --format=%B --no-patch`
- `python -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" <file>`

Prompt validation workflow: this card was checked with
`python scripts/oneshot/validate_prompt_contract.py` before dispatch.

## Result packet (the only output)

Write it to `S:/q/codex-envision-status/VERDICT_r1.md`, in this format:

```
VERDICT: ACCEPT | ACCEPT_WITH_FIXES | REJECT
CRITERIA: syntax=<..> semantic=<..> logic=<..> security=<..> business=<..>
FINDINGS: numbered; severity P1/P2/P3 | path:line | what is wrong | exact change wanted
NOT_CHECKABLE: claims that need live systems
```

At most 80 lines. REJECT only for a P1. Codex final QA decision on this PR is binding.
