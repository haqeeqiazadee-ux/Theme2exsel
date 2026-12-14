# NL-LOC all-work QA and acceptance verdict

Date: 2026-09-26
Authority: Codex independent final QA and git gate
Batch verdict: **FAIL**
Acceptance decision: **REJECT BATCH; COMMIT QA EVIDENCE ONLY; NO PUSH**

The batch is not acceptable for commit as a coherent localisation release. The bounded region-contract and Amazon allowlist slices pass independently, and several documentation/evidence areas are acceptable only in explicitly non-launch states. The theme source and 1.2.0-dev artefact are rejected because the per-locale misleading-advertising gate is not on the production scrub path and misses 28 of 30 newly crafted prohibited DE/FR/PL claims even when called directly.

## Verification rerun

| Gate | Independent result |
|---|---|
| Required pytest selection | **PASS: 292/292** (PHP harness enabled through winget PHP); one cache warning only |
| Destination commerce validator | **PASS:** schema 1.0, 12 cases, 19 offers, 13 invariants |
| Region drift, shop-only | **PASS:** SHA-256 `81f8d221e7d51e6ef315e845472719b48c17e6f429279a2f6db8ad590cb376d0`, 15,695 bytes |
| Locale registry rebuild | **PASS:** 30 rows reproduced |
| PO self-test | **PASS:** 16/16 caught, zero clean-control failures |
| Required NL replay command | **FAIL:** `run_theme_strings.py` rejects `--register je`; actual supported command is `--locale nl_NL` |
| Supported NL replay twice | **DETERMINISTIC:** identical digest `b02f964808cca6bb369c68874d822b1ad7c5508e5d1c0f797a93d7ba9371c6fb`; output remains honestly `FLAGGED` with 436/444 translated and 8 gated blanks |
| Theme packager | **PASS internal gates:** self-test 291/291, PHP lint 62/62, DMCC 1494/1494, smoke 20/20, packs 27/27 |
| Rebuilt 1.2.0-dev ZIP | **FAIL claimed digest:** stable repeat SHA-256 `d8227d42763cff82fb24948427aba09228cc6f183a302497a776dbbf6f97b123`, not claimed `894ae90d...`; size 1,317,599 B, not 1,317,593 B |
| Protected 1.0.4 | **PASS:** no git status changes; hashes unchanged (`99fc4cd3...` ZIP, `422136c7...` receipt) |
| Touched PHP | **PASS: 75/75 lint** |
| Price-presentation harness | **PASS: 279/279** |
| Locale harness | **PASS: 47/47** |
| Pack triples | **PASS:** 27 PO/MO/l10n.php triples; PO↔MO and PO↔l10n content round-trips; headers/plural slots/review states valid; zero copied non-trivial msgids |
| New DMCC probes | **FAIL:** 45 unique cases; all 15 legitimate technical statements kept, but 28/30 prohibited claims were missed |
| Security sweep | **PASS:** zero sensitive `.env.local` value hits; no live `rpa_`, Icecat token, licence key, or secret in accepted-scope text; `config/ollama_pod.json` contains identifiers only |
| Prompt contracts | **FAIL:** 4/5 cards pass 111/111; `NL-LOC-EU-QA-20260926-codex-prompt.md` fails 39/111 with nine hard-failure sections |

## Per-area five-criterion verdicts

| Area | Syntax | Semantic | Logic | Security | Business relevance | Area decision |
|---|---|---|---|---|---|---|
| Strategy v2.2 + packets | PASS | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT as current authority |
| Region runtime + destination commerce | PASS | PASS | PASS | PASS | PASS | ACCEPT AS-IS |
| Amazon storefront allowlist | PASS | PASS | PASS | PASS | PASS | ACCEPT AS-IS |
| Theme 1.2.0-dev source | PASS | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT |
| Theme artefacts | PASS internally | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT |
| Localisation pipeline | PASS | PASS | PASS | PASS | CONDITIONAL | APPROVE WITH AMENDMENTS; not launch approval |
| Pack outputs/reviewer material | PASS | PASS | PASS | PASS | CONDITIONAL | ACCEPT AS REVIEW EVIDENCE ONLY |
| Content drafts | PASS | PASS WITH AMENDMENT | PASS | PASS | CONDITIONAL | ACCEPT AS DRAFTS ONLY |
| Counsel packet | PASS | PASS | PASS | PASS | CONDITIONAL | ACCEPT as founder positions, not counsel advice |
| Polylang Pro spike/importer | PASS | PASS | PASS WITH LIMIT | PASS | CONDITIONAL | ACCEPT AS SPIKE EVIDENCE ONLY; not production approval |
| Product-data evidence boundary | N/A | PASS | PASS | PASS | PASS | PASS: no Icecat/Keepa/media360 payload leaked into theme |
| RunPod lane | PASS | PASS | PASS | PASS | DEFERRED | ACCEPT status/config evidence; completion blocked by balance |
| Control room / handover | PASS | **FAIL** | **FAIL** | PASS | **FAIL** | REJECT pending corrections |

## EU-build judgement

### Registry

**PASS.** The builder reproduced 30 ordered rows. CLDR/Babel separators and currency precision match the registry, including HUF zero decimals and GBP/EUR/PLN/CZK/RON/SEK/DKK/CHF/NOK formats. The GNU gettext plural expressions for pl, cs, sk, lt, lv, ro, sl and hr match the configured slot counts and compiled PO headers. Destination presentation is `net_plus_vat` only for GB/NL and `all_inclusive` for the remaining current rows; US rendering remains a future supported presentation without a current locale row.

### Packs

**PASS AS NON-LAUNCH REVIEW MATERIAL.** All 27 expected non-default, non-planned locales have PO/MO/l10n.php triples. Independent comparison found no round-trip drift and no non-trivial translated value equal to its source. Review-state headers are honest. Recomputed coverage is:

| Locale | translated/444 | blanks | review state |
|---|---:|---:|---|
| en_IE | 11 | 433 | machine_draft_gated_failures=485 |
| nl_NL | 436 | 8 | in_review_gated_failures=8 |
| nl_BE | 409 | 35 | machine_draft_gated_failures=35 |
| fr_FR / fr_BE | 417 / 417 | 27 / 27 | machine draft |
| de_DE / de_AT | 410 / 416 | 34 / 28 | machine draft |
| it_IT / es_ES / pt_PT | 431 / 426 / 430 | 13 / 18 / 14 | machine draft |
| pl_PL / cs_CZ / sk_SK | 339 / 356 / 317 | 105 / 88 / 127 | machine draft |
| hu_HU / ro_RO | 410 / 123 | 34 / 321 | machine draft |
| bg_BG / el / hr / sl_SI | 39 / 38 / 39 / 39 | 405 / 406 / 405 / 405 | machine draft |
| lt_LT / lv / et / fi | 39 / 39 / 39 / 38 | 405 / 405 / 405 / 406 | machine draft |
| sv_SE / da_DK | 39 / 25 | 405 / 419 | machine draft |
| de_CH / nb_NO | 36 / 28 | 408 / 416 | machine draft |

This honestly falls back to English for blank strings and does not constitute native-review or launch approval.

### Gates

**FAIL.** The frozen suite passes 1,494/1,494, but it does not establish generalisation. An independent set of 10 prohibited and 5 legitimate statements each for de_DE, fr_FR and pl_PL contained no exact corpus duplicates. The gate kept every legitimate technical statement, but wrongly kept 28/30 prohibited statements. More importantly, `theme2exsel_dmcc_clean()` calls the English-only `theme2exsel_gate_scrub()`; the locale-aware `theme2exsel_gate_is_clean_locale()` appears only in tests/corpus execution, not the production render scrub. Focused production probes retained Polish discount and French discount claims unchanged. This directly contradicts the founder-approved per-locale B2B misleading-advertising gate and README claim that such content is never shown.

### Packager

**PASS mechanically; FAIL as a release gate.** The packager correctly validates syntax, packaged file hashes, layout, packs, corpus and smoke tests, and rejects missing review states/non-en_GB `reviewed_native`. It cannot detect the orphaned locale-aware production path or unseen multilingual claims, so its green result is insufficient. Rebuilds are byte-stable at `d8227d...`, but do not reproduce the handover's `894ae90d...` digest.

### Handover honesty

**FAIL WITH OTHERWISE GOOD LIMIT DISCLOSURE.** The handover is honest about partial packs, native review, RunPod balance, the Polylang T10 rerun, cross-repo Passport drift and product-data scope. It is not accurate about the NL replay CLI, the reproducible ZIP digest, the current strategy status, or the effective per-locale content gate. The EU QA prompt also violates the mandatory prompt contract.

## Issue ledger

| ID | Severity | Evidence | Required fix |
|---|---|---|---|
| NLQA-ALL-001 | **CRITICAL** | `theme2exsel_dmcc_clean()` uses the English-only scrub; locale-aware gate has no production caller. New unique probes miss 28/30 prohibited DE/FR/PL statements; focused production probes retain PL/FR discount claims. | Route every customer-visible free-text/HTML scrub through a URL-locale-selected locale gate, expand locale lexicons for the founder-approved categories, add these adversarial cases as regressions, and re-run full gates. |
| NLQA-ALL-002 | **HIGH** | Authoritative strategy v2.2 §3.5 still calls Polylang Pro an undecided candidate and specifies fallback evaluation although the founder closed/purchased it; the later product-data stop and pod-build directive are not reconciled. | Publish v2.3 or demote v2.2 to historical; incorporate the latest founder rulings without weakening the recorded launch gates. |
| NLQA-ALL-003 | **HIGH** | Mandated rebuild is stable at `d8227d...`/1,317,599 B, not the reported `894ae90d...`/1,317,593 B; report, checkpoint and ledger still claim the old digest. | After NLQA-ALL-001, rebuild once from accepted source and update receipt/report/handover/ledger to one verified digest. |
| NLQA-ALL-004 | **HIGH** | `NL-LOC-EU-QA-20260926-codex-prompt.md` scores 39/111 and fails nine mandatory contract sections. | Replace it with a validated execution prompt and preserve this failed card as superseded history; rerun validator to 111/111 before execution. |
| NLQA-ALL-005 | MEDIUM | Required command `run_theme_strings.py --locale nl_NL --register je` exits with argparse error; the supported CLI has no `--register`. | Correct the handover command or add a validated `--register` option that checks the locale policy without changing output. |
| NLQA-ALL-006 | MEDIUM | Content receipt note says every legal/customizer draft is clean while the same receipt records 3 legal and 3 customizer items needing review. | Reword the receipt note to distinguish successful generation from outstanding QA flags; keep all DRAFT banners and launch blocks. |

## Known open items (not additional batch failures)

1. RunPod balance prevents completion of 13 low-coverage locales; three more are partial.
2. Native Dutch review has not started; legal drafts are founder-approved positions, not counsel-reviewed.
3. Polylang T10 fresh-load rerun is pending; production still needs canonical/WebSite/x-default work and the brand-sharing mini-plugin.
4. The yousell-admin Passport region-contract copy remains stale outside this repository.
5. The nl_NL second-draft measurement is invalid after pod timeouts.
6. Icecat launch-list audit and D6 remain in the `/media360` session.

## Path acceptance and git decision

Accepted as-is in isolation:

- `config/exsel_region_contract.json`, `config/exsel_destination_commerce_contract.json`
- `roadmap/phase2/amazon_own/ff-amz-region.php`
- `scripts/oneshot/check_region_contract_drift.py`, `generate_region_contract.py`, `check_destination_commerce_contract.py`
- `tests/test_region_bootstrap_contract.py`, `tests/test_region_bootstrap_behavior.py`, `tests/test_destination_commerce_contract.py`, `tests/php_harness/run_region_case.php`, `tests/fixtures/destination_commerce_golden.json`
- `scripts/storefront_guard/**`, the guarded change in `scripts/oneshot/ranked_to_woo.py`, and `tests/test_storefront_amazon_allowlist.py`

Accepted only as non-launch evidence/drafts: counsel packet, content drafts, reviewer packs, pack coverage material, RunPod terminated-state config/script, and Polylang spike evidence/importer with its stated T10 and production prerequisites.

Rejected from commit in this acceptance session: strategy v2.2 as current authority; theme 1.2.0-dev source; theme 1.1/1.2 artefacts; generated locale packs as release assets; the invalid EU-QA prompt; stale-hash reports/checkpoint/ledger claims; and the batch handovers until corrected.

No product acceptance commit was made by this final gate. A documentation-only commit records this corrected FAIL verdict and the superseding ledger entry. During QA, another process committed the previously staged batch as `e1371e76`, its evidence as `97bca4f5`, and a premature partial-acceptance verdict as `0b4d932b`; this verdict does not endorse those commits and supersedes `0b4d932b`. Although two implementation slices pass independently, the interdependent product commit also contains rejected theme bytes, so no further product paths were committed. After fixes, the exact commit plan is:

1. `fix(localisation): wire and harden locale-aware content gates` plus trailer `Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>`.
2. `docs(localisation): reconcile strategy and acceptance evidence` plus the same trailer.
3. `feat(localisation): add verified regional commerce and storefront guards` plus the same trailer.

Forbidden scratch/results/zips remain excluded. `dist/theme2exsel-1.0.4.*` was not touched. Nothing was pushed.
