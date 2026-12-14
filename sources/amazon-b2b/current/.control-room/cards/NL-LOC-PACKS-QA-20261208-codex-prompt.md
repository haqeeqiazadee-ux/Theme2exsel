# NL-LOC-PACKS-QA-20261208 — Codex final QA and commit: theme2exsel 2.0.0 language packs

## Mission and objective
Independently verify that the uncommitted work on branch `feat/l10n-packs-t2x200-20261208` completes the 29 language packs for theme2exsel 2.0.0 up to the native-review gate, then commit it if it passes.

## Roles and authority
- Codex owns execution of this acceptance run, owns final QA of this work in this session and holds git authority for the commit. This session did not draft the translations being judged.
- Claude merged the drafts and edited two PHP files; it does not self-certify.
- Antigravity, Jules and Python SaaS Gurus: not used.

## Delegation and routing
Codex-owned task delegation: verify and commit inside this session; no subagents. A failed check is reported back to Claude, not patched by widening scope.

## Source of truth, scope, non-goals, mutation boundaries
- Source of truth: `git diff` and untracked files in this worktree against `origin/main`.
- Scope: `languages/*` of the theme, `scripts/localisation/locales/*/translations.json`, `research/localisation/theme-strings/*`, the 2026-12-08 reviewer zip, the two cards, `inc/pdp-v2.php` (video label gets gettext context so the template has no duplicate msgid) and `theme_stubs.php` (adds `_x`).
- Non-goals: no push, no PR, no merge, no deploy, no product data, no native or legal sign-off, no new wording drafted by this session beyond fixing a defect you can prove.
- Mutation boundary: besides the commit, write only `research/localisation/qa/NL-LOC-PACKS-QA-20261208-verdict.md`.

## What to check (syntax, semantic, logic, security, business relevance)
1. Existing translated rows are unchanged from `origin/main` for every pack; only stale rows removed and new rows added.
2. Every pack has one entry per template key, no empty msgstr, exact plural slots, placeholder and HTML parity; `.mo` and `.l10n.php` match the `.po`.
3. Sample at least 15 new rows each for nl_NL, de_DE, fr_FR, pl_PL and es_ES for wrong meaning, wrong register or any added claim, offer or urgency wording.
4. Provenance is honest: new rows are marked as Codex machine drafts, not owner-approved, native review pending.
5. Known baseline: on unmodified `origin/main` the packager reports self-test 284/301 and 4 of 27 localisation tests fail. After this work expect the identical 17 packager failures and 3 test failures (stale fixtures in `test_offline_replay.py`). Judge whether any of those is caused by this work.
6. No secrets in any changed file.

## Code execution workflow (Python-first automation)
Do every comparison with Python scripts that print counts, never file contents.

## Speed and performance rules
This PC's CPU is busy: run the packager at most once and the tests once. Keep the transcript short.

## Safety guardrails
Never open `.env` or credential files, never print secrets, no network calls, no stash, no reset, no checkout of other branches. After a packager run, restore `manifest.json`, `assets/css/theme.min.css` and `screenshot.png` from HEAD; they are not part of this commit.

## Verification commands and proof
- `C:/Python314/python.exe -m pytest scripts/localisation/tests -q -p no:cacheprovider`
- `C:/Python314/python.exe roadmap/phase2/amazon_own/prototype/scripts/package_theme.py`
- `php -l roadmap/phase2/amazon_own/theme2exsel/inc/pdp-v2.php`

## Prompt validation workflow
This card was run through `scripts/oneshot/validate_prompt_contract.py` before dispatch.

## Commit
If accepted: one commit, `feat(l10n): complete 29 theme2exsel 2.0.0 language packs (Codex drafts, native review pending)`, body ending with the line `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Do not push.
Then record the task in the global AI code change log with `C:\Users\PC\.config\ai-code-change-log\append_task.mjs` (task id NL-LOC-PACKS-20261208, agents Claude and Codex, every changed file); if the workbook is locked or the tool fails, say the log is pending.

## Result packet
Final response: verdict ACCEPT or REJECT, commit sha, check counts, issues with severity, change-log status.

## Round 2 (final round)
Round 1 rejected: `research/localisation/qa/NL-LOC-PACKS-QA-20261208-verdict.md` (168 new entries in de_AT, de_DE, nl_BE, nl_NL lost non-ASCII letters). Those four packs were reset to `origin/main`, re-drafted in new Codex sessions and rebuilt. Re-run the checks, scan every pack's new rows for lost characters, and sample the four again. Write the verdict to `research/localisation/qa/NL-LOC-PACKS-QA-20261208-R2-verdict.md`; keep the round 1 file and include both in the commit. Log the accepted state in the change log as task NL-LOC-PACKS-20261208-R2. Only a high-severity defect in lines this work changed blocks the commit; list lower findings as follow-ups.
