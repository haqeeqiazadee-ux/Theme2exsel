# Task card build-qa-envision-status-r2: Codex round-2 review of Amazon-B2B PR 237 (2026-11-11)

Card status: immutable once dispatched. Date: 2026-11-11. Lane: 3 (Codex, sandboxed, read-only review).

## Mission and objective

Re-check the fix for the round-1 finding on Amazon-B2B PR 237, "Envision catalogue status for the ITScope planner".
The outcome is a verdict of ACCEPT, ACCEPT_WITH_FIXES or REJECT, with findings ranked P1/P2/P3. This is round 2 of 2
under the founder's two-round rule. After this round, only a P1 in lines the PR changed blocks the merge. P2/P3
findings and findings about untouched code go to the backlog. Rank honestly; do not inflate a P2 to block the merge.

## Roles and authority

- Claude (Opus) is the execution controller for this card. It owns task delegation and routing, the backlog and
  the founder report.
- Codex owns final QA for this PR. Codex final QA authority covers the verdict. Git authority (commit, push, merge)
  follows the verdict and is not granted by this card. No write, migration or deploy authority is granted.
- Antigravity, Jules and Python SaaS Gurus are not used on this card (not applicable).
- Task delegation and routing: the controller delegated this one review to Codex; Codex does not delegate further.

## Source of truth (read these; nothing else is required context)

1. The round-1 verdict: `S:/q/codex-envision-status/VERDICT_r1.md`, finding 1 (P2, writers not serialized).
2. The fix commit: worktree `S:/q/b2b-envision-status`, branch `feat/envision-catalogue-status-20261111`, head
   `e3e18be3`. Read `git -C S:/q/b2b-envision-status diff be2ccca7 e3e18be3 --stat`, then the hunks of
   `git -C S:/q/b2b-envision-status diff be2ccca7 e3e18be3`. Its commit message says what changed. The whole PR is
   `git -C S:/q/b2b-envision-status diff 9bdf3e68 e3e18be3` if a hunk needs context.
3. The controller's receipts, all in `S:/q/codex-envision-status`:
   - `tests_r1fix.log`: 188 passed in the Envision suites, the PostgreSQL tests included;
   - `tests_r1fix_old_head.log`: the new lock tests fail on `be2ccca7`, where the second writer wrote its 15 rows.

Live databases, the WooCommerce store, Google Sheets and Railway are out of reach of the sandbox: such claims are
NOT_CHECKABLE.

## Scope, non-goals and mutation boundaries

- Scope: the hunks of `be2ccca7..e3e18be3` and their direct callers. Check in particular:
  - the lock is taken after the existence check and before the count, inside the same transaction, and held
    through commit (psycopg's default non-autocommit connection);
  - EXCLUSIVE mode blocks a second writer but not a plain SELECT reader;
  - the lock timeout is transaction-local, and a timeout is reported by exception type only;
  - the two-connection regression exercises the race it names, and the fake-connection tests still prove the order.
- Non-goals: no review of lines the PR does not touch; no re-review of round-1 items beyond their fix; no code
  writing.
- Guardrails and safety: read-only on the worktree. Write only inside `S:/q/codex-envision-status`. No network, no
  git state changes, no migrations, no pushes. Never print secrets, DSNs or tokens; cite path and line only. Do not
  open `.env*` files, credential stores or the change-log workbook.

## Workflow (python-first, minimal output)

Use deterministic Python or `git grep` one-liners for mechanical checks. Keep speed and performance in mind:
read the fix hunks and the code they call, not the whole repository, and output nothing but the result packet.

1. Decide CLOSED, PARTLY or OPEN for the round-1 finding, with evidence (path:line).
2. Trace `envision_status_db.record` statement by statement under PostgreSQL's READ COMMITTED rules.
3. Optionally run the tests that need no database:
   `cd S:/q/b2b-envision-status && python -m pytest -q -p no:cacheprovider tests/t2x_envision/test_envision_status_db.py`,
   with TEMP inside `S:/q/codex-envision-status/tmp`.

## Verification commands (examples)

- `git -C S:/q/b2b-envision-status diff be2ccca7 e3e18be3 --stat`
- `git -C S:/q/b2b-envision-status show e3e18be3 --format=%B --no-patch`
- `python -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" <file>`

Prompt validation workflow: this card was checked with
`python scripts/oneshot/validate_prompt_contract.py` before dispatch.

## Result packet (the only output)

Write it to `S:/q/codex-envision-status/VERDICT_r2.md`, in this format:

```
VERDICT: ACCEPT | ACCEPT_WITH_FIXES | REJECT
CRITERIA: syntax=<..> semantic=<..> logic=<..> security=<..> business=<..>
CLOSES: round-1 finding 1 | CLOSED / PARTLY / OPEN | evidence (path:line)
FINDINGS: numbered; severity P1/P2/P3 | path:line | in changed lines? yes/no | what is wrong | exact change wanted
NOT_CHECKABLE: claims that need live systems
```

At most 60 lines. REJECT only for a P1. Codex final QA decision on this PR is binding.
