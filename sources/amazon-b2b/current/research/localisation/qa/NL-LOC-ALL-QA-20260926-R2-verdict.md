# NL-LOC all-work QA and acceptance verdict — round 2

Date: 2026-09-26
Authority: Codex independent final QA and git gate
Reviewed HEAD at start: `005a6a17`
Concurrent commit observed during QA: `86472e766aa09b3068ac60f22f9018a8af5d26fa`
Batch verdict: **FAIL**
Acceptance decision: **REJECT BATCH; ACCEPT QA EVIDENCE ONLY; NO PUSH**

The round-2 repair materially improves the production gate and closes the strategy and prompt-contract findings. It does not meet acceptance: one fresh Polish prohibited claim still survives the production scrub, one ordinary German material sentence is falsely removed, the mandated replay command still does not exist, and the required replay changes the package from the claimed `8aa5170b…` digest to a different stable digest. A concurrent handover commit also captured explicitly forbidden staging result volumes and logs before this gate completed.

## Dispositions of round-1 findings

| Finding | Round-2 disposition | Evidence |
|---|---|---|
| NLQA-ALL-001 CRITICAL | **REOPENED / FAIL** | The locale-aware gate is now on the production path and the shipped corpus/harness pass, but 45 new, non-duplicate DE/FR/PL phrases produced only 86/90 plain+HTML assertions: Polish `Najtańsza opcja dla przedsiębiorstw.` survived both paths, while legitimate German `Das Gehäuse besteht aus recyceltem Aluminium.` was removed by both. |
| NLQA-ALL-002 HIGH | **CLOSED / PASS** | Strategy status is v2.3 and §0 explicitly supersedes the stale Polylang, RunPod, product-data, deliverable, price-presentation and counsel statements. |
| NLQA-ALL-003 HIGH | **REOPENED / FAIL** | After the mandated NL replay, two package builds were byte-identical at `d0be9b158aa2526adf488e188cd685f09bd9d4c3af0ebea2d9403fbd5ca3ed77` / 1,323,157 B, not the reported `8aa5170bb14ab8df5077a6fef4fd4e2693c0dde126dc7b5d28f78a344d923724`. The receipt now says `d0be…`; both handovers, both build/fix reports and the ledger still say `8aa…`. |
| NLQA-ALL-004 HIGH | **CLOSED / PASS** | The two invalid cards are renamed `-DRAFT-unvalidated`; every live `NL-LOC-*-codex-prompt.md` card passes 111/111, including the gate-fix card. |
| NLQA-ALL-005 MEDIUM | **OPEN / FAIL** | The exact section-5 command with `--register je` fails twice with argparse exit 1. The stale command remains in `HANDOVER-QA-ALL-20260926.md` and `build_qa_handover.py`. |
| NLQA-ALL-006 MEDIUM | **OPEN / FAIL** | `content-drafts/receipt.json` still says all legal/customizer drafts are clean while recording three legal and three customizer items as `needs_review`. |

## Independent verification

| Gate | Result |
|---|---|
| Required pytest selection | **PASS 292/292**, one cache warning |
| Destination commerce contract | **PASS** — schema 1.0, 12 cases, 19 offers, 13 invariants |
| Region drift `--shop-only` | **PASS** — `81f8d221e7d51e6ef315e845472719b48c17e6f429279a2f6db8ad590cb376d0`, 15,695 B |
| Locale registry rebuild | **PASS** — 30 rows |
| PO self-test | **PASS** — 16/16 caught, zero clean-control failures |
| Prescribed NL replay twice | **FAIL twice** — unsupported `--register je` |
| Supported NL replay twice | PO/MO/l10n bytes **stable**; 449 entries, 436 translated, 13 blank/gated, verdict `FLAGGED`; receipt bytes differ because elapsed time is recorded; each run attempted the terminated pod and logged retry/error rows |
| Package build twice | **MECHANICAL PASS and byte-stable** — self-test 293/293, PHP 62/62, DMCC 1659/1659, smoke 20/20, packs 27/27, SHA-256 `d0be9b15…`, 1,323,157 B; **acceptance FAIL** against `8aa5170b…` evidence |
| Protected 1.0.4 | **PASS** — status empty; ZIP `99fc4cd3…`, receipt `422136c7…` |
| PHP lint | **PASS 17/17** PHP paths in concurrent commit; packager also passed 62/62 |
| Production scrub harness | **PASS 24/24** |
| Price presentation | **PASS 279/279** |
| Locale harness | **PASS 47/47** |
| New adversarial production probes | **FAIL 86/90 assertions** across 45 unique claims: 29/30 prohibited claims removed, 14/15 legitimate phrases retained, each through plain and HTML production scrub paths |
| Prompt contracts | **PASS 5/5 at 111/111** |
| Security sweep | **PASS for newly added bytes** — no new `rpa_`, `ICECAT_*=value`, credential assignment or known live-token shape; `config/ollama_pod.json` has zero secret-like keys. One token-shaped match exists in historical ledger content outside this batch's added lines. |

## Per-area verdicts

| Area | Syntax | Semantic | Logic | Security | Business relevance | Decision |
|---|---|---|---|---|---|---|
| Strategy v2.3 + packets | PASS | PASS | PASS | PASS | PASS | ACCEPT AS ISOLATED DOCUMENTATION |
| Region runtime + destination commerce | PASS | PASS | PASS | PASS | PASS | ACCEPT AS-IS |
| Amazon storefront allowlist | PASS | PASS | PASS | PASS | PASS | ACCEPT AS-IS |
| Theme 1.2.0-dev source | PASS | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT |
| Theme artefacts | PASS internally | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT |
| Localisation pipeline | PASS | **FAIL** | **FAIL** | PASS | CONDITIONAL | REJECT CURRENT REPLAY CONTRACT |
| Pack outputs/reviewer material | PASS | PASS | PASS | PASS | CONDITIONAL | REVIEW EVIDENCE ONLY; NOT LAUNCH |
| Content drafts | PASS | **FAIL** | PASS | PASS | CONDITIONAL | DRAFTS ONLY; RECEIPT REPAIR REQUIRED |
| Counsel packet | PASS | PASS | PASS | PASS | CONDITIONAL | FOUNDER POSITIONS ONLY |
| Polylang spike/importer | PASS | PASS | PASS WITH LIMIT | PASS | CONDITIONAL | SPIKE EVIDENCE ONLY |
| Product-data boundary | N/A | PASS | PASS | PASS | PASS | PASS |
| RunPod lane | PASS | **FAIL** | **FAIL** | PASS | DEFERRED | TERMINATED CONFIG ACCEPTED; REPLAY BEHAVIOUR REJECTED |
| Control room / handover | PASS | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT |

## Current issue ledger

| ID | Severity | Evidence | Required fix |
|---|---|---|---|
| NLQA-ALL-001 | **CRITICAL** | Fresh production-path suite misses one Polish superlative and falsely removes one ordinary German sentence. | Correct Polish morphology and German word-boundary handling; add all 45 probes as regressions; require 90/90 on production paths. |
| NLQA-ALL-003 | **HIGH** | Required replay changes the stable ZIP from claimed `8aa…` to `d0be…`; evidence files disagree with the receipt/artifact. | Make the prescribed replay deterministic and offline for terminated pods, rebuild twice from accepted source, then align receipt, reports, handovers and ledger to one digest. |
| NLQA-ALL-005 | MEDIUM | `--register je` remains unsupported in the generated QA handover. | Remove the stale option from the generator and handover, or implement and test it. |
| NLQA-ALL-006 | MEDIUM | Draft receipt's “clean” assertion conflicts with six `needs_review` counts. | Reword the receipt without weakening DRAFT/native/legal review gates. |
| NLQA-ALL-007 | **HIGH** | Concurrent commit `86472e76` landed before acceptance and includes `staging/polylang-spike/results/**`, multiple logs and cache/database volumes, contrary to the explicit commit exclusions. It also captured QA-generated replay/package bytes. | Do not accept or push this commit. Prepare a clean, reviewed commit from allowed paths only after the product defects close; history cleanup requires founder direction. |
| NLQA-ALL-008 | MEDIUM | Supported replay contacts a terminated pod, appends retry/error rows and writes a timing-dependent receipt, so two complete replays are not byte-identical. | Add an explicit offline/no-draft replay mode and omit volatile timing from reproducibility receipts or separate it from deterministic outputs. |

## Acceptance and git decision

- **Accepted for a new commit in this session:** this round-2 verdict (`.md` and `.json`) and one superseding ledger line only.
- **Accepted in isolation but not newly committed:** strategy v2.3, prompt demotions/replacement card, region/destination contract and storefront allowlist; they are already inside the concurrent mixed commit and cannot confer acceptance on that commit.
- **Rejected:** theme source and 1.2.0-dev artefacts as a release, current replay/generator contract, stale digest evidence, contradictory draft receipt, and concurrent commit `86472e76` as an acceptance commit.
- No scratch directory, `*.tmp`, vendor ZIP, staging result volume, log or secret is included in the QA evidence commit. `dist/theme2exsel-1.0.4.*` is unchanged. Nothing is pushed.

Known launch blockers remain as stated in the handover: incomplete machine-draft packs, native Dutch/legal review, Polylang T10 and production SEO/brand prerequisites, stale cross-repo Passport copy, invalid nl_NL second-draft measurement, and `/media360` product-data work.
