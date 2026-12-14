# CRM Claude cloud handover — 26 September 2026

## Current execution state
Resume the CRM closure Claude cloud session with draft PR #3 at candidate commit 2c4b44947bf58ff66b6d83032f4d5827c7545861. It builds on the R5 source commit 8bd5d12187376dcdaf31eeeaa7352f8cc1faf134. The protected queue remains frozen at 84,387 rows; Alembic production head remains 20260905_0080. R6 addresses the listed R5 defects and is still NOT ACCEPTED. The safe signature-only subset was accepted on main d358c5d8; do not recode it. The closure board in the repository predates R6 and still says 3 of 11 closure steps done. No release verdict, queue unfreeze, ranked-product landing or production migration.

## Isolated CRM GPU
RunPod pod exsel-crm-closure-worker (maw2zyoqg1yc0i) is an A40 at $0.49/hour, isolated from theme2exsel. It has the exact WIP Git bundle checked out at /workspace/crm/repo and Qwen3-Coder 30B running on local Ollama. An Aider scratch edit was independently smoke-tested. From the founder PC, SSH is root@63.141.33.107 port 22097 with key C:\Users\PC\.ssh\runpod_crm_20260926. Never copy that key or the RunPod API token to a repo, cloud prompt or pod. Pod automatically terminates at 17:06 UTC on 26 September; the local cost guard stops both pods at 17:00 UTC or a $3.50 balance. Before that, preserve every candidate on the PC.

Both earlier Aider attempts were rejected and are superseded by PR #3. Codex bundled 2c4b4494 to an isolated pod checkout at /workspace/crm/step8-r6, preserving the original /workspace/crm/repo checkout and both rejected patches on the PC. The pod ran 117 focused non-PostgreSQL tests successfully. Its image lacks PostgreSQL, so this is not database proof or acceptance. No production secrets were sent to the pod.

## Cloud coordination and task order
The previous cloud container lacked ssh/scp and auto mode blocked proxy/SSH and apt probes. Direct Claude-cloud-to-pod control remains unverified. Do not repeat blocked commands or route around the classifier. Use the named Git branch to publish bounded task cards/source changes, then ask Codex on the founder PC to ship an exact commit bundle and pull receipts/patches. The local pod already performs model inference and tests; Claude cloud should spend only on task routing, reviewing concise receipts and packaging a candidate for Codex.

Step 8 R6 has the listed code repairs in PR #3. Codex Sol found two remaining acceptance gaps: the broker writes a 0600 bearer claim file, yet the proposed separate-OS-user deployment has no proven protected transfer to the consumer; and the Phase E runtime still proposes a different 0081 migration from the 0080 parent. Keep the accepted ledger at 80 until Codex accepts one ordered migration graph. The queue-gate 0081 can remain in the candidate for QA; before merge or application, resolve the Phase E proposal collision and prove the claim handoff under the actual deployment identities. Founder-signed approval is unprovisioned and must not be forged. Hold TX-00040 pending source evidence. The Claude cloud session may work on PR #4's hermetic Windows CI fixtures while Codex completes PR #3 QA. Then tackle closure rows 4–7 and 9–11 in dependency order using the new `handoffs/2026-09-26/crm-closure-evidence/README.md` packet; avoid rebuilding the 65 existing workflow packages. The 29 September protected data window remains binding.

GitHub shows the V1.8 Execution Order Guard succeeded for 2c4b4494 (run 36234695596) and the Netlify deploy-preview status succeeded. Those two checks are narrower than Codex's full Windows Intelligence Chain gate and do not constitute Step 8 acceptance or a production deploy.

Codex's complete Windows Intelligence Chain gate subsequently PASSed on exact commit 2c4b4494: 9/9 checks, 2,801 regression tests passed, 13 skipped. The copied packet at `handoffs/2026-09-26/crm-closure-evidence/STEP8_R6_QA_PACKET/` independently verifies. The first gate run failed only because its evidence output path exceeded a Windows path limit; the complete rerun at a short path passed. Codex posted the two HIGH acceptance blockers on PR #3. A green code gate does not override those blockers, the accepted 80/0080 ledger, or the missing founder signer.

Separately, draft PR #4 for Windows Intelligence Chain CI is a truthful failing portability probe, not a passing gate. Its GitHub run 36236924626 had 112 failed, 2665 passed, 23 skipped, 13 errors; missing openpyxl, hard-coded E: registry paths, live Codex runtime state, sealed packet byte mismatches and exhausted artifact quota. The local strict IC QA of the workflow commit passed after installing Ruff/Alembic, but CI portability is still open. Make tests hermetic with fixtures; do not blanket-skip or rewrite accepted hashes.

## QA, evidence and durability
Use Python-first scripted inventories, fixtures, targeted tests and receipts; inference only for bounded code decisions. Keep edits to named files and run prompt validation immediately after writing an execution prompt. The already validated compact pod task prompt is C:\Users\PC\.codex\artifacts\crm-runpod-closure-20260925\CRM_POD_STEP8_COMPACT_PROMPT_20260926.md (111/111). Cloud may commit explicitly unaccepted candidates to named feature branches for durable handoff. Codex Sol alone performs independent syntax, semantics, logic, security and business QA, runs the full intelligence-chain gate, and owns acceptance, accepted commits, merges and main. Two earlier read-only Netlify checks made by cloud were not production mutation; avoid duplicate checks without a new QA need. No paid providers, production data mutation, queue claims, unfreeze, deploy, or release claim.

The PC holds the exact R6 bundle and the two rejected candidate patches in C:\Users\PC\.codex\artifacts\crm-runpod-closure-20260925. The cloud-accessible row evidence and hashes are on this handover branch under `handoffs/2026-09-26/crm-closure-evidence/`. For every future pod candidate, copy its patch, logs, status and test results back to the PC before pod stop. Never treat Aider rc=0 or focused green tests as acceptance. Codex's verified strict-gate receipt and Sol findings decide Step 8.

## Historical validated protocol appendix
The following compact protocol supplies the project prompt-contract fields. Its older Windows worktree paths and prior lane wording are superseded by the current state above; its safety/QA rules remain binding.
# CRM closure fresh compact lane: Step 8 queue authority gate

**Roles and authority.** RunPod Ollama Qwen3-Coder is the execution controller and owns execution in the fresh isolated worktree `E:\fable-step8-queue-gate-20260925` at base `68c6af4d`. Codex owns final QA and final authority through independent Codex Sol syntax, semantics, logic, security and business review; Codex owns git commits, merges and final acceptance. Codex routes and delegates bounded tasks. Antigravity, Python SaaS Gurus and Jules escalation are inactive under the founder's RunPod Ollama+Codex direction; do not start those lanes. Do not start Netlify readers; Codex has already verified current production deployment.

**Source of truth and scope.** This is a compact continuation of the validated CRM closure protocol, starting from current online main and the Step 8 checkpoint `E:\fable-D-queue-exceptions-20260924\reports\fable_crm_closure_20260924\STEP8_RESUME_CHECKPOINT_20260925.md`. Read `C:\Users\PC\.codex\artifacts\crm-runpod-closure-20260925\QUEUE_STEP8_QA_BLOCKED_20260925.md`, `QUEUE_SCHEMA_PREFLIGHT_20260925.json`, `QUEUE_MIGRATION_HEAD_20260925.json`, and `OLLAMA_QUEUE_MIGRATION_REJECTION_20260925.md` in that directory. Treat the rejected Ollama output as an anti-example, never as source code. The production database head is `20260905_0080`. Step 6 commits `6d58a640` and `e9c43695` are already Sol-reviewed on online branch `codex/s22-classifier-v8`; do not recode or merge them. Own only the queue approval migration, consumer, verifier and focused tests in the fresh queue worktree; accommodate other lanes' edits. Do not alter Claude memory or unrelated projects.

**Task delegation and implementation.** Delegate independent bounded queue schema, transaction and verifier work only when agents have disjoint files. Use Python-first scripting for inventories, migrations, fixtures, hashes and focused checks; use inference only for decisions scripts cannot make. Implement a run-specific founder-signed approval bound to the actual database job-run ID, exact queue-row membership and fingerprints, one-use durable consumption, atomic verify/consume/claim, and attributable transitions. Make the verifier read one consistent snapshot. Pin a protected founder public-key fingerprint; keep the private key out of all repositories and logs. The existing draft's 161 passing tests are insufficient because Sol found the signature/claim race and missing durable evidence.

**Speed and performance.** In the first work interval, write the draft 0081 migration and its focused negative tests before broad exploration; then wire the consumer and verifier. Read only named files and adjacent migrations; use targeted `rg`, focused pytest and disposable PostgreSQL tests. Avoid broad scans, expensive full suites, duplicate agents, repeated Netlify checks and paid provider calls. Preserve local checkpoints so a stopped pod or session cannot lose work. Return short result packets.

**Mutation boundaries and guardrails.** No production schema or data mutation, queue claim, recalculation, credential disclosure, release claim, `main` push or production deployment. The 84,387-row queue stays frozen. TX-00040 remains held pending source evidence; do not change financial values. Do not provision a founder key or forge approval. Use a new draft migration after confirmed head and test it only against a disposable database.

**Validation and handoff.** Run syntax checks, targeted tests, migration upgrade/downgrade, concurrent-claim/replay/changed-row negatives, transition trigger and privilege tests, consistent-snapshot verifier checks, and `git diff --check`. Hand Codex Sol exact changed files, commands/results, migration SQL/rollback, receipts and unresolved blockers. RunPod Ollama does not self-certify or commit. Codex Sol rechecks syntax, semantics, logic, security and business rules before git authority is exercised. Do not call Step 8 done until the protected founder signer and run-specific signature are genuinely available.

**Prompt validation.** Run `python scripts/oneshot/validate_prompt_contract.py <this_prompt_path> --write-report` before execution; use a quick Codex sanity checklist, and record Antigravity unavailability rather than starting it. Correct any failed prompt contract before coding.

## Latest Sol R5 correction (supersedes earlier build order)

Read C:\Users\PC\.codex\artifacts\crm-runpod-closure-20260925\STEP8_SOL_QA_REJECTION_R5_20260925.md. R4 code exists in this isolated worktree; correct its five numbered findings. Begin with transition+tenant/fingerprint negative tests and production-role inventory grants; then failure propagation and deploy baseline proof. Treat direct approval-table INSERT by the gate credential as founder-approval-equivalent authority: isolate it in a trusted verifier process/role or explicitly fail closed; do not claim a dedicated URL alone proves founder signature enforcement. Run actual consumer failure/dead-letter tests. Native full-schema migration replay already passed on Codex's offline clone; Codex will rerun after changes. No production database or credentials. Leave uncommitted for independent Codex Sol QA, and report unsolved trust-boundary work honestly.


## Bounded implementation task for this run

Mission: repair the R5 approval-verifier credential boundary without changing production.
The current consumer opens both QUEUE_GATE_DATABASE_URL and QUEUE_VERIFIER_DATABASE_URL
inside the same process. That gives the ordinary consumer founder-approval-equivalent
INSERT authority, despite the separate role name. Implement a real fail-closed separation:
the queue consumer must never read, require, or open the verifier DSN. A separately invoked
trusted verifier command may hold that DSN, check the signed approval, and atomically claim.
The consumer should resume only a previously verified claim from a receipt whose exact
job run, worker, row IDs and capability tokens are checked against the database; refuse
missing/stale/mismatched evidence. Keep the one-use signature and no-claim-without-approval
property. Make minimal changes to only named Step 8 files and focused tests.

Apply a minimal edit to the named files; Codex will extract a unified diff with file headers relative to the worktree. If safe isolation
requires more information than these excerpts supply, return `BLOCKED:` with exact missing
facts instead of guessing. Do not alter production, run paid providers, commit, push, or
claim independent QA. Codex Sol owns final syntax/semantics/logic/security/business QA.
Use Python-first automation and targeted validation; report commands to run after the diff.
No unrelated workflow code. The current tests use a disposable PostgreSQL database only.

Antigravity and Jules escalation are unavailable by founder direction; Codex delegates
this one bounded implementation to RunPod Ollama and routes the result to independent Sol.



## Current pod execution boundary
Worktree /workspace/crm/repo is exactly commit 8bd5d12187376dcdaf31eeeaa7352f8cc1faf134. Read the checked-out files; the Windows paths above are references only. Repair only the consumer/verifier credential separation. Do not delete or replace whole files. Change at most 120 lines in one file per attempt and add focused negative tests. Aider's previous attempt deleted all 1,024 lines of queue_consumer.py and was rejected/restored. If the task needs a larger rewrite, return BLOCKED. Leave edits uncommitted and do not touch production. Codex Sol performs final independent QA and git.
