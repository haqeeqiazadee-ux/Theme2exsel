# Theme2exsel Claude cloud handover — 26 September 2026

## Current state and authority
Resume the existing theme2exsel Claude cloud session on origin/claude/l10n-continuation-2026-09-26. The latest pushed candidate is 14baaaa565b2c3768e8eeaa3c44b1c9ca8db2df5. Codex Sol independently REJECTED acceptance: this is a working branch, not main or a release. Claude owns implementation and bounded repairs; Codex routes delegation and owns final syntax, semantics, logic, security, business QA, git acceptance and commits. Antigravity, Python SaaS Gurus and Jules escalation remain inactive. No other agent may self-certify. No production deploy.

## Isolated pod and durable evidence
The dedicated RunPod L40S pod exsel-l10n-worker (4gxspzq7p6paku) is live at $0.79/hour. It is separate from the CRM A40. From the founder PC, SSH is root@193.183.22.59 port 1078 with the private key at C:\Users\PC\.ssh\runpod_l10n_20260926. Never copy the private key or RunPod API token into the repository, prompt, log or pod. The PC dispatch source is E:\codex-l10n-cloud-qa-20260926, with scripts/runpod/pod_dispatch.py and config/runpod_jobs/*.json. Exact source commit 14baaaa5 was shipped as a Git bundle; no GitHub credentials are on the pod.

The 17-locale GPU job locale_packs is running now. From the PC, set RUNPOD_SSH_KEY_FILE to the key path and run python scripts/runpod/pod_dispatch.py status --job locale_packs. After completion, run python scripts/runpod/pod_dispatch.py pull --job locale_packs. Locale receipts, translation memory and generated language files are snapshotted every three minutes to C:\Users\PC\.codex\artifacts\crm-runpod-closure-20260925\THEME_POD_LIVE_SNAPSHOT.tar.gz. The first independent pod verification archive is E:\codex-l10n-cloud-qa-20260926\reports\runpod_jobs\verify\verify-14baaaa565b2.tar.gz. Keep the source commit, result receipts and hashes together; do not equate a pod PASS to Codex acceptance.

## Exact QA failures to repair
1. scripts/localisation/build_locale_content.py line 102 skips every generated candidate ending in a colon. Sol proved false negatives: fr_FR “Classement : premier des ventes.” and fr_BE “Offre limitée : valable demain.” now return KEEP. Retain semantic label-plus-value detection and add actual production PHP gate DROP tests alongside ordinary-note KEEP tests.
2. theme2exsel/inc/dmcc-gate.php line 915 accepts zero space between Note and a digit. Sol proved false positives: “Samsung Note4 smartphone.” and “Le Note4 est compatible USB-C.” return DROP. Require a colon or whitespace before a rating and add KEEP regressions.
3. Exact-source pod verify failed package_1 and package_2 because prototype/scripts/package_theme.py hardcodes a Windows Chrome path, and Python 3.11 cannot parse a separate source f-string. A pod-only Linux Chrome/Python 3.13 adapter generated the ZIP twice with identical SHA-256 1f08e48cc343c9eda66705036577647c245eebaa6c4c24c91c4e5d094409730b, self-test 293/293, PHP lint 62/62, DMCC 1663/1663. That workaround is evidence, not an accepted source fix. Make packaging cross-platform, run exact-source verification again and independently reproduce the ZIP digest.
4. The earlier mixed-history commit 86472e76 still needs a founder decision before any history rewrite. Do not force-push or rewrite it merely to clean logs.

## Execution sequence and limits
First let the running locale job finish or return honest FLAGGED results; do not start a second locale writer. Then repair the two gate regressions and cross-platform packaging in disjoint files. Use Python scripting for corpus inventory, diffs, hash checks and deterministic package builds; inference only for disputed translations or design choices. Keep prompts short and validate every execution prompt with python scripts/oneshot/validate_prompt_contract.py <path> --write-report. The existing validated RunPod kit prompt is qa/l10n/NL-LOC-RUNPOD-KIT-20260926-codex-prompt.md. Use focused tests first, then config/runpod_jobs/verify.json and repackage. Save exact changed-file list, test results, pod receipts, patch and ZIP SHA. No paid providers, production mutation, unrelated project edits, or claims of final locale QA. Codex Sol reviews a bounded candidate, runs the full applicable gate, and alone commits accepted changes.

## Cloud transport and spend boundary
This Claude cloud container previously lacked ssh/scp and its auto-mode classifier blocked proxy/SSH probing and apt installation. Direct cloud-to-pod control is NOT independently verified. Do not repeat blocked commands or bypass the classifier. Coordinate by pushing a bounded source/task update to the named branch, then ask Codex on the founder PC to dispatch/pull through the tested SSH kit. The pod is already doing the GPU work, so a cloud message need only identify a commit and job manifest. The local spend guard will stop both GPUs at 17:00 UTC on 26 September, or when balance reaches $3.50. Check pod status and resume only if needed; no source or receipts should be kept solely on the pod.
## Historical validated protocol appendix
The following earlier RunPod kit QA contract is included to preserve all project prompt-validation fields. Its prior base-commit and rollout details are superseded by the current state above. Current QA rejections and safety boundaries above take precedence.
# NL-LOC-RUNPOD-KIT-20260926 — Codex acceptance handover: main merge + RunPod job kit

Date: 2026-09-26
Branch: `claude/l10n-continuation-2026-09-26` (draft PR to `main`, pending Codex acceptance)
Base handover: `origin/wip/l10n-handover-2026-09-26` @ `86472e76`

## Mission and acceptance outcome

Objective: decide acceptance of (1) the merge of `origin/main` into the localisation handover state and
(2) the RunPod job kit that moves the heavy localisation work (verification reruns, locale-pack drafting,
repackaging) onto a GPU pod. The acceptance outcome is a final verdict per area on syntax, semantics,
logic, security and business relevance, with an issue-ledger. This handover does not claim acceptance of
anything; every item below is `PENDING_CODEX_QA`.

## Roles and authority

- The cloud Claude session owns execution of this slice (execution lane / execution controller): it
  merged `main`, wrote the job kit, and supervises pods when they are reachable. It never merges to
  `main` and never claims acceptance.
- Codex owns final QA: Codex final QA authority is independent and binding. Codex re-runs every
  verification command below from its own checkout; reports and receipts in this file are claims, not evidence.
- Delegation / routing: heavy jobs are delegated to a RunPod worker pod through the job kit; Codex
  round 2 (gate-fix lane on the founder PC) keeps its own scope and is not reimplemented here.

## Source of truth (required context)

1. `research/localisation/qa/NL-LOC-ALL-QA-20260926-verdict.md` — round-1 REJECT (NLQA-ALL-001..006).
1a. `research/localisation/qa/NL-LOC-ALL-QA-20260926-R2-verdict.md` — round-2 REJECT: 002/004 closed;
    001 (CRITICAL), 003, 007 (HIGH), 005, 006, 008 (MEDIUM) open; stable post-replay zip `d0be9b15…`.
2. `research/localisation/reports/NL-LOC-GATE-FIX-20260926-report.md` — gate-fix claims (zip `8aa5170b…`).
3. `research/localisation/HANDOVER-QA-ALL-20260926.md` — batch handover (verification list §5).
4. This file, `config/runpod_jobs/*.json`, `scripts/runpod/*`, `tests/test_runpod_job_kit.py`.

## What changed since 86472e76

| Commit | Change |
|---|---|
| merge `d87dd840` | `origin/main` (28 commits, 2026-09-23..26) merged with a merge commit; no conflicts; no localisation paths touched by `main` |
| `da6a24ef` | Job kit: key lookup, `--terminate`, `--worker`; `pod_bootstrap.sh`; `pod_job_runner.py`; `pod_dispatch.py`; `l10n_secret_scan.py`; three manifests; 24 offline tests; `.gitignore` for bundles/tarballs |
| follow-ups | Shallow-clone shipping (parentless commit of the identical tree, verified on the pod by tree hash); absolute bundle path; online registry rebuild marked informational; translate-toolkit for the PO self-test |
| merge `6858e6a2` | `origin/wip/l10n-handover-2026-09-26` @ `940b5276` (Codex round-2 verdict + removal of staging volumes/logs/caches); `.gitignore` conflict resolved by keeping both blocks; the merge also adds the `d0be9b15…` reference to `verify.json` |

Key behaviour to verify:

- `scripts/runpod/provision_ollama_pod.py`: `RUNPOD_API_KEY` env var first, keyring fallback (import is
  lazy, so Linux pods/cloud sessions need no keyring). The key moved from the `?api_key=` URL query to an
  `Authorization: Bearer` header, so it never appears in URLs or proxy logs; GraphQL errors are redacted.
  New `--terminate` (billing stops; `--stop` still bills disk) and `--worker` (SSH-enabled image; Ollama is
  started by the bootstrap on the pod itself, so the pod runs the pipeline against `127.0.0.1:11434`).
- `scripts/runpod/pod_bootstrap.sh`: no GitHub credentials ever reach the pod. The commit arrives as a
  `git bundle`; the pod requires `HEAD^{tree} == SOURCE_TREE` and a clean status before running anything.
  The translation memory persists in `/workspace/persist` so locale reruns resume.
- `scripts/runpod/pod_job_runner.py`: per-step receipts (`status`, `rc`, `commit`, `step_sha`, captured
  sha256, parsed `[run]` line); a step is skipped only when its prior receipt is PASS for the same commit
  and the same step definition; `--only` reruns chosen steps; `"gate": false` steps are informational.
- `config/runpod_jobs/verify.json`: required pytest selection (the 292 set), commerce contract, region
  drift `--shop-only`, offline registry rebuild with `git diff --exit-code`, PO self-test, `php -l` over the
  theme, the three PHP harnesses, `package_theme.py` twice with sha256 compared to each other and reported
  against `d8227d42…` (round-1 stable) and `8aa5170b…` (gate-fix report), protected 1.0.4 untouched,
  lane secret scan (repo tree and pulled results), prompt contracts, and full pytest (informational).
- `config/runpod_jobs/locale_packs.json`: pl_PL, cs_CZ, sk_SK, ro_RO (partial) then bg_BG, el, hr, sl_SI,
  lt_LT, lv, et, fi, sv_SE, da_DK, de_CH, nb_NO, en_IE; FLAGGED is a normal honest outcome, ERROR fails.
- `config/runpod_jobs/repackage.json`: final lint + double package + digest + 1.0.4 check.

## Scope, non-goals and mutation boundaries

In scope: the merge, `scripts/runpod/**`, `config/runpod_jobs/**`, `tests/test_runpod_job_kit.py`,
`.gitignore`, this file. Non-goals: the gate-fix lane (Codex round 2 on the PC), theme source, locale
packs, strategy docs, DE/FR engines, the workbook. Do not: merge to `main`, commit pod bundles or result
tarballs, write any key to a file, or treat the pod's rewritten `config/ollama_pod.json` as committable.

## Workflow (waves)

- Wave 0: `git fetch origin wip/l10n-handover-2026-09-26`; merge its newest tip into this branch if it moved.
- Wave 1: offline review — read the kit, run its tests, run the lane secret scan.
- Wave 2 (pod reachable only): provision, `verify` job, review receipts; `locale_packs` job, watch
  receipts; commit returned packs; `repackage`; pull results; terminate the pod.
- Wave 3: Codex final QA over the returned evidence and the diff; verdict + issue-ledger.

Python-first: every step is a deterministic Python script or a manifest entry the Python runner executes;
no hand-edited evidence.

## Verification commands (Codex re-runs; never trust this file)

```bash
python -m pytest tests/test_runpod_job_kit.py -q -p no:cacheprovider          # expect 24 passed
python -m py_compile scripts/runpod/*.py && bash -n scripts/runpod/pod_bootstrap.sh
python scripts/runpod/l10n_secret_scan.py                                        # expect verdict=PASS
python scripts/oneshot/validate_prompt_contract.py qa/l10n/NL-LOC-RUNPOD-KIT-20260926-codex-prompt.md
git diff 86472e76 --stat -- scripts/localisation roadmap/phase2/amazon_own/theme2exsel   # expect empty
# local bootstrap smoke (no pod; exercises bundle -> tree check -> runner)
python scripts/runpod/pod_dispatch.py bundle
SOURCE_TREE=$(git rev-parse HEAD^{tree}) APP_DIR=/tmp/pod/repo RESULTS_DIR=/tmp/pod/results PERSIST_DIR=/tmp/pod/persist \
  bash scripts/runpod/pod_bootstrap.sh dist/runpod/$(git rev-parse --short=12 HEAD).bundle $(git rev-parse HEAD) \
  config/runpod_jobs/verify.json --only secret_scan_lane,prompt_contracts,commerce_contract,po_selftest
```

Pod rerun commands (when the blockers below are cleared, from a session whose network allows them):

```bash
export RUNPOD_API_KEY=...            # environment secret, never in a file
python scripts/runpod/provision_ollama_pod.py --worker --name exsel-l10n-worker
python scripts/runpod/pod_dispatch.py ship
python scripts/runpod/pod_dispatch.py run --manifest config/runpod_jobs/verify.json
python scripts/runpod/pod_dispatch.py status --job verify
python scripts/runpod/pod_dispatch.py pull --job verify
python scripts/runpod/pod_dispatch.py run --manifest config/runpod_jobs/locale_packs.json
python scripts/runpod/pod_dispatch.py run --manifest config/runpod_jobs/locale_packs.json --only locale_el   # course-correct one locale
python scripts/runpod/pod_dispatch.py pull --job locale_packs   # apply tracked-changes.patch, review, commit
python scripts/runpod/pod_dispatch.py run --manifest config/runpod_jobs/repackage.json
python scripts/runpod/provision_ollama_pod.py --terminate
```

## Pod evidence

None. No pod was provisioned in this session, so there are no pod receipts, digests or pack counts.

Local bootstrap smoke only (this container standing in for a pod, commit `e7da76a0`, tree `3b6d4f6f…`):
bundle verified, tree check OK, then `--only` eight cheap steps, all PASS: commerce contract, registry
rebuild (online, no diff), PO self-test 16/16, price presentation 279/279, production scrub 24/24, locale
47/47, lane secret scan PASS (627 files, 0 hits), prompt contracts 111/111 on every live card. These match
Codex round 2's own counts. Pytest, packaging and locale drafting were NOT run locally (pod work).

Blockers, all three confirmed at 2026-09-26 ~10:50 +01:00 from the cloud session:

1. `RUNPOD_API_KEY` is not set in the environment (founder: add it as an environment secret).
2. The network policy denies `api.runpod.io`, `rest.runpod.io` (proxy `CONNECT` 403) and
   `*.proxy.runpod.net`; the worker also needs outbound SSH to the pod's public IP/port.
3. RunPod account balance is zero (re-provisioning returned "account balance is too low").

Environment and network changes only reach a new session: the founder starts a fresh session on
`claude/l10n-continuation-2026-09-26` once funds, key and network are in place, or runs the pod commands
above from the PC, where keyring already holds the key.

## Open items carried forward

- NLQA-ALL-001, 003, 005, 006, 008 are product/pipeline fixes for the next fix lane; this slice does not
  touch theme or pipeline source. NLQA-ALL-008 (replay contacts a terminated pod) disappears on a live pod
  but still needs the offline replay mode Codex asked for.
- NLQA-ALL-007: mixed commit `86472e76` is in this branch's history (it was already on origin via the wip
  branch; `940b5276` removes the volumes from the tip). The draft PR must not merge until the founder
  decides on history cleanup.
- Zip digests: round-1 stable `d8227d42…`, gate-fix report `8aa5170b…`, round-2 post-replay stable
  `d0be9b15…`. The verify job records all three and requires only that two pod builds agree. Whether a
  Linux pod build reproduces the Windows digest is itself a finding for Codex.
- 17 locales remain incomplete until the pod job runs.
- `provision_ollama_pod.py --worker` assumes RunPod exposes `22/tcp` with `PUBLIC_KEY` on the
  `runpod/pytorch` image; unverified live because of the blockers.

## Safety guardrails

Never print secrets: the key is read from the environment or keyring only, sent as a header, and redacted
from errors; the secret scan prints counts and paths, never values. Spend governor: one pod at a time,
`--terminate` as soon as a job's results are pulled, log pod id, GPU, runtime and cost in the result
packet. Do not push to `main`; Claude does not claim acceptance.

## Speed and output

Minimal output: brief wave summaries only; receipts carry the detail.

## Prompt validation workflow

This file is validated with `scripts/oneshot/validate_prompt_contract.py` (target 111/111) before use,
and the verify job re-validates it on the pod (`prompt_contracts` step globs `qa/l10n/*-codex-prompt.md`).

## Result packet (final response contract)

Codex writes `research/localisation/qa/NL-LOC-RUNPOD-KIT-20260926-verdict.md` + `.json`: per-area verdicts
on the five criteria, an issue-ledger (id, severity, evidence, required fix), and the acceptance decision.
With pod runs: add the evidence packet — `summary.json` per job, per-locale receipts, both zip digests,
pod id, GPU type, runtime and cost.
