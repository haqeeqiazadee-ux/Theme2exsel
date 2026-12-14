# HANDOVER for Codex QA — all localisation work to date (exsel.shop multi-language theme2exsel)

Date: 2026-09-26 · Author: controller (Claude Fable 5.1) · Status: everything is an UNCOMMITTED disk handover on branch work/media360-20260923 (Claude never commits; Codex commits after acceptance). Off-repo snapshots: `E:\backups\nl-loc-snapshot-*.zip`.
Purpose: one entry point for Codex to QA **all** work done since 2026-09-25 on the five criteria (SYNTAX, SEMANTIC, LOGIC, SECURITY, BUSINESS RELEVANCE), issue the acceptance verdict and, on acceptance, the commit.

## 1. Founder rulings that bind every slice
`.control-room/founder-actions/NL-LOC-decisions-20260925.md`: B2B-only; register nl = je; price presentation per destination (GB and NL net + VAT shown separately, all other destinations one all-inclusive price, US own tax breakdown; amazon-b2b is the authority, the theme renders); domain exsel.shop with language subfolders, URL locale is the sole language authority, no IP redirect; counsel positions approved by the founder in lieu of counsel; Polylang Business Pack purchased (Pro 3.8.9 + WC 2.2.5, zips in `vendor/polylang/`, key in Windows Credential Locker `Exsel:Polylang:Pro`); product data / Icecat / glossary belong to another session (/media360) and are out of scope; Claude tokens minimised, Codex + RunPod execute.

## 2. Artefact inventory (what to QA, where, current QA state)
| Area | Paths | State |
|---|---|---|
| Strategy (authoritative) | `research/localisation/Exsel-Shop-EU-Localisation-Strategy-v2.md` (v2.2); v1 superseded `Envision-Connect-NL-Localisation-Strategy.md`; packets A/B/C in `research/localisation/packets/` | Codex-approved v2.1 (`qa/NL-LOC-QA-20260925-R2-verdict.md` + confirmation); v2.2 adds founder rulings |
| Region runtime drift fix + destination commerce contract | `roadmap/phase2/amazon_own/ff-amz-region.php`, `config/exsel_region_contract.json` (schema 1.2), `scripts/oneshot/check_region_contract_drift.py`, `scripts/oneshot/generate_region_contract.py`, `tests/test_region_bootstrap_*.py`, `tests/php_harness/run_region_case.php`, `config/exsel_destination_commerce_contract.json`, `scripts/oneshot/check_destination_commerce_contract.py`, `tests/fixtures/destination_commerce_golden.json`, `tests/test_destination_commerce_contract.py` | M1 PASS WITH FIXES, fixes applied (INV-09 allowlist), M2 R3 APPROVE; cross-repo blocker: yousell-admin Passport copy stale (full drift check red by design) |
| Amazon-data storefront allowlist | `scripts/storefront_guard/**`, `scripts/oneshot/ranked_to_woo.py` (guard call), `tests/test_storefront_amazon_allowlist.py` | M2 R3 APPROVE |
| Theme 1.1.0-dev to 1.2.0-dev source | `roadmap/phase2/amazon_own/theme2exsel/**` (inc/price-presentation.php, inc/locale-registry.php, inc/dmcc-gate.php per-locale lexicons, inc/assistant.php, inc/checkout-fields.php, inc/seo.php, wpml-config.xml, languages/*, docs/locale-registry.json, docs/dmcc-corpus.json 1,286 cases, docs/content-output-map.json, tests/production_scrub_harness.php, tests/), packager `roadmap/phase2/amazon_own/prototype/scripts/package_theme.py` | 1.1.0-dev: M2 R3 APPROVE; 1.2.0-dev: Codex QA (`qa/NL-LOC-EU-QA-20260926.log`, verdict file when done) |
| Theme artefacts | `dist/theme2exsel-1.2.0-dev.zip` (sha 8aa5170b…, 27 packs, 1,323,009 B) + receipt; `dist/theme2exsel-1.1.0-dev.zip` (sha b010eb09…); protected `dist/theme2exsel-1.0.4.*` must equal HEAD | see above |
| Localisation pipeline | `scripts/localisation/**` (extract_pot, draft_translations, check_po, export_review, compile_po, run_theme_strings, second_draft, ollama_client, build_locale_registry, locale_registry_source, install_language_packs, snapshot_localisation, build_qa_handover, tests/), locale configs `scripts/localisation/locales/<locale>/` (30) | nl_NL path M2 R3 APPROVE; multi-locale generalisation in the EU QA |
| Pack outputs and review material | `research/localisation/theme-strings/` (per-locale .po/.check/.review/receipts, pod-calls.jsonl), `research/localisation/reviewer-package/nl_NL-reviewer-package-20260925.zip` | machine_draft except nl_NL in_review; native review pending |
| Content drafts (legal, customizer, email) | `scripts/localisation/content_drafts/**`, `research/localisation/content-drafts/**` | M2 fixes applied (NLQ2-009 RESOLVED); DRAFT, final_acceptance pending |
| Counsel packet | `research/localisation/counsel/` | founder-approved positions (not counsel) |
| Polylang Pro spike + importer | `staging/polylang-spike/**`, `research/localisation/evidence/polylang-pro-spike-v1.json`, `research/localisation/reports/NL-LOC-POLYLANG-PRO-20260925-report.md`, `scripts/localisation/polylang_import/**` | 9/10 PASS (T10 import budget fail on nl first load; improved importer 384.9/min unverified fresh-load); PENDING Codex QA |
| Product-data lanes (OUT OF SCOPE now, evidence only) | `scripts/icecat_audit/**`, `research/localisation/evidence/icecat-*`, `scripts/localisation/glossary/**`, `research/localisation/glossary/**` | Icecat v1 audit PASS; glossary 74 rows proven; sweep killed by founder ruling. Do not QA for completeness, only that nothing of it leaks into the theme |
| RunPod lane | `scripts/runpod/provision_ollama_pod.py`, `config/ollama_pod.json` (TERMINATED; no secrets) | balance blocker; 13 locales incomplete |
| Control room | `.control-room/cards/NL-LOC-*.md`, `.control-room/founder-actions/NL-LOC-decisions-20260925.md`, `.control-room/checkpoints/NL-LOC-20260925-checkpoint.md`, `.control-room/ledger.jsonl` (NL-LOC-* lines; one pre-existing malformed unrelated line) | - |

## 3. Ledger extract (NL-LOC-* task lines, chronological)
| task_id | type | lane/model | outcome | QA state | card / report |
|---|---|---|---|---|---|
| NL-LOC-RD-20260925-A | external_rd_t2 | 2/opus | PASS | all PASS | .control-room/cards/NL-LOC-RD-20260925.md |
| NL-LOC-RD-20260925-B | external_rd_t2 | 2/opus | PASS | all PASS | .control-room/cards/NL-LOC-RD-20260925.md |
| NL-LOC-RD-20260925-C | external_rd_t2 | 2/opus | PASS | all PASS | .control-room/cards/NL-LOC-RD-20260925.md |
| NL-LOC-RD-20260925 | strategy | 4/fable | PASS | business=PENDING_FOUNDER | .control-room/cards/NL-LOC-RD-20260925.md |
| NL-LOC-QA-20260925 | qa_certification | 3/codex gpt-5.6-sol | FAIL | semantic=FAIL,logic=FAIL,business=FAIL | .control-room/cards/NL-LOC-QA-20260925-codex-prompt.md |
| NL-LOC-RD-20260925-v2 | strategy | 4/fable | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-QA-20260925-codex-prompt.md |
| NL-LOC-QA-20260925-R2 | qa_certification | 3/codex gpt-5.6-sol | PASS | all PASS | .control-room/cards/NL-LOC-QA-20260925-codex-prompt.md |
| NL-LOC-COUNSEL-20260925 | documentation | 2/opus | PASS | all PASS | .control-room/cards/NL-LOC-COUNSEL-20260925.md |
| NL-LOC-THEME-STRINGS-20260925 | implementation | 2/opus | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-THEME-STRINGS-20260925.md |
| NL-LOC-REGION-DRIFT-20260925 | implementation | 2/opus | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-REGION-DRIFT-20260925.md |
| NL-LOC-ICECAT-AUDIT-20260925 | implementation | 2/opus | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX | .control-room/cards/NL-LOC-ICECAT-AUDIT-20260925.md |
| NL-LOC-M1-QA-20260925 | milestone_gate | 3/codex gpt-5.6-sol | PASS | all PASS | .control-room/cards/NL-LOC-M1-QA-20260925-codex-prompt.md |
| NL-LOC-FIX-M1A-20260925 | defect_fix | 1/sonnet | PASS | semantic=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M1A-20260925.md |
| NL-LOC-RUNPOD-20260925 | pipeline | 0/none | PASS | all PASS | scripts/runpod/provision_ollama_pod.py |
| NL-LOC-FIX-M1B-20260925 | defect_fix | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M1B-20260925.md |
| NL-LOC-AMAZON-ALLOWLIST-20260925 | implementation | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-AMAZON-ALLOWLIST-20260925.md |
| NL-LOC-THEME-G2-20260925 | implementation | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-THEME-G2-20260925.md |
| NL-LOC-THEME-G1-20260925 | implementation | 2/opus | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-THEME-G1-20260925.md |
| NL-LOC-SECOND-DRAFT-20260925 | qa_measurement | 1/sonnet | PASS | all PASS | .control-room/cards/NL-LOC-SECOND-DRAFT-20260925.md |
| NL-LOC-CONTENT-DRAFTS-20260925 | implementation | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-CONTENT-DRAFTS-20260925.md |
| NL-LOC-GLOSSARY-20260925 | implementation | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-GLOSSARY-20260925.md |
| NL-LOC-THEME-G3-20260925 | implementation | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-THEME-G3-20260925.md |
| NL-LOC-THEME-G4-20260925 | implementation | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX,business=PENDING_CODEX | .control-room/cards/NL-LOC-THEME-G4-20260925.md |
| NL-LOC-M2-QA-20260925 | milestone_gate | 3/codex gpt-5.6-sol | FAIL | semantic=FAIL,logic=FAIL | .control-room/cards/NL-LOC-M2-QA-20260925-codex-prompt.md |
| NL-LOC-FIX-M2C-20260925 | defect_fix | 1/sonnet | PASS | semantic=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M2C-20260925.md |
| NL-LOC-FIX-M2A-20260925 | defect_fix | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M2A-20260925.md |
| NL-LOC-FIX-M2B-20260925 | defect_fix | 1/sonnet | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M2B-20260925.md |
| NL-LOC-REPACKAGE-20260925 | pipeline | 0/none | PASS | all PASS | roadmap/phase2/amazon_own/prototype/scripts/package_theme.py |
| NL-LOC-POLYLANG-PRO-20260925 | implementation | 2/opus | DISPATCHED | - | .control-room/cards/NL-LOC-POLYLANG-PRO-20260925.md |
| NL-LOC-M2-QA-20260925-R2 | milestone_gate | 3/codex gpt-5.6-sol | FAIL | semantic=FAIL,logic=FAIL | .control-room/cards/NL-LOC-M2-QA-20260925-codex-prompt.md |
| NL-LOC-FIX-M2D-20260925 | defect_fix | 1/sonnet | PASS | semantic=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M2D-20260925.md |
| NL-LOC-FIX-M2E-20260925 | defect_fix | 4/fable | PASS | semantic=PENDING_CODEX | .control-room/cards/NL-LOC-FIX-M2B-20260925.md |
| NL-LOC-M2-QA-20260925-R3 | milestone_gate | 3/codex gpt-5.6-sol | PASS | all PASS | .control-room/cards/NL-LOC-M2-QA-20260925-codex-prompt.md |
| NL-LOC-POLYLANG-PRO-20260925 | implementation | 2/opus | PASS | semantic=PENDING_CODEX,logic=PENDING_CODEX | .control-room/cards/NL-LOC-POLYLANG-PRO-20260925.md |
| NL-LOC-EU-BUILD-20260925 | implementation | 3/codex gpt-5.6-sol | PASS | syntax=PASS: pytest 11/11; PHP lint 62/62,semantic=PENDING_CODEX_QA,logic=PENDING_CODEX_QA,security=PASS: no pod calls; package self-test 291/291,business=PASS: registry 30; packs 27/27; DMCC corpus 1121/1121; protected 1.0.4 unchanged | .control-room/cards/NL-LOC-EU-BUILD-20260925-codex-prompt.md |
| NL-LOC-RUNPOD-20260926 | pipeline | 0/none | ESCALATE | - | scripts/runpod/provision_ollama_pod.py |
| NL-LOC-ALL-QA-20260926 | acceptance_gate | 3/codex | PARTIAL_ACCEPT | semantic=FAIL,logic=FAIL,business=FAIL | research/localisation/HANDOVER-QA-ALL-20260926.md |
| NL-LOC-ALL-QA-20260926-R2 | acceptance_gate | 3/codex | FAIL | semantic=FAIL,logic=FAIL,business=FAIL | research/localisation/HANDOVER-QA-ALL-20260926.md |
| NL-LOC-ALL-QA-20260926 | milestone_gate | 3/codex gpt-5.6-sol | FAIL | semantic=FAIL,logic=FAIL | research/localisation/HANDOVER-QA-ALL-20260926.md |
| NL-LOC-FIX-ALL-002-004-20260926 | defect_fix | 4/fable | PASS | semantic=PENDING_CODEX | .control-room/cards/NL-LOC-GATE-FIX-20260926-codex-prompt.md |
| NL-LOC-GATE-FIX-20260926 | defect_fix | 3/codex gpt-5.6-sol | PASS | semantic=PENDING_CODEX_QA,logic=PENDING_CODEX_QA,business=PENDING_CODEX_QA |  |

## 4. Prior verdicts to build on (do not repeat what they closed; re-verify what they left PENDING)
`research/localisation/qa/NL-LOC-QA-20260925-verdict.md` and `-R2-` (strategy) · `NL-LOC-M1-QA-20260925-verdict.md` · `NL-LOC-M2-QA-20260925-verdict.md`, `-R2-`, `-R3-` (build batch: APPROVE WITH AMENDMENTS as disk handoff) · `NL-LOC-ALL-QA-20260926-verdict.md` (round 1: REJECT AS A WHOLE, partial acceptance, commits e1371e76/97bca4f5/0b4d932b/7030c958; CRITICAL NLQA-ALL-001 + HIGH 002/003/004). Round-2 inputs: gate fix `research/localisation/reports/NL-LOC-GATE-FIX-20260926-report.md` (40/40 output sites gated, corpus 1,286, DMCC 1,659/1,659, production scrub harness 24/24, stable zip sha 8aa5170b…), strategy v2.3 §0 supersessions, unvalidated prompts demoted to `-DRAFT-unvalidated`, validated fix card `.control-room/cards/NL-LOC-GATE-FIX-20260926-codex-prompt.md` (111/111). This round: re-verify the four findings, then decide acceptance of the previously REJECTED paths and commit what you accept.

## 5. Verification commands (Codex re-runs all; never trust reports)
- `C:/Python314/python.exe -m pytest tests/test_destination_commerce_contract.py tests/test_region_bootstrap_contract.py tests/test_region_bootstrap_behavior.py tests/test_storefront_amazon_allowlist.py scripts/localisation/tests -q` (PHP harness needs `EXSEL_PHP_BIN` = winget php)
- `C:/Python314/python.exe scripts/oneshot/check_destination_commerce_contract.py` and `check_region_contract_drift.py --shop-only`
- `C:/Python314/python.exe scripts/localisation/build_locale_registry.py` (reproduces the registry) · `scripts/localisation/check_po.py --selftest` · `run_theme_strings.py --locale nl_NL --offline` (twice; no pod contact; PO/MO/l10n and receipt byte-identical)
- `C:/Python314/python.exe roadmap/phase2/amazon_own/prototype/scripts/package_theme.py` expecting `self-test 293/293 | lint 62/62 | dmcc 1659/1659 | smoke 20/20 | packs 27/27`, zip sha 8aa5170bb14ab8df… (stable across two builds); `git status --short dist/theme2exsel-1.0.4.*` empty
- `php -l` on every touched PHP; `tests/price_presentation_harness.php`; `tests/locale/run.php`
- Security sweep: no `rpa_`, `ICECAT_*=value`, licence keys, or `.env` values in any touched file; `config/ollama_pod.json` has no secret
- Prompt contract: `scripts/oneshot/validate_prompt_contract.py` on every `NL-LOC-*-codex-prompt.md` card

## 6. Known open items (state them; fail the batch only if a claim contradicts them)
1. RunPod balance empty: 13 locale packs mostly empty (English fallback), 3 partial; completion is pod-dependent.
2. Native Dutch review not started; legal drafts not counsel-reviewed (founder accepted positions).
3. Polylang Pro T10 fresh-load re-run pending; production needs canonical/WebSite-node + x-default tweaks and a brand-sharing mini-plugin (spike report).
4. yousell-admin Passport copy of the region contract is stale (cross-repo).
5. nl_NL second-draft measurement invalid (pod timeouts), needs a clean rerun.
6. Icecat launch-list audit and D6 belong to the /media360 session.

## 7. What Codex must return
`research/localisation/qa/NL-LOC-ALL-QA-20260926-verdict.md` + `.json`: per-area verdicts on the five criteria, issue ledger (id, severity, evidence, required fix), the batch verdict, and the acceptance decision: which paths are accepted for commit as-is, which are rejected, and the exact commit plan (Codex has git authority; Claude does not commit). If accepted: perform the commit(s) with conventional messages ending `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`, excluding scratch dirs (`.q*`, `.pytest*`, `*.tmp`, `staging/**/results` volumes, `vendor/polylang/*.zip`, any file with a secret), and append the acceptance line to `.control-room/ledger.jsonl`.
