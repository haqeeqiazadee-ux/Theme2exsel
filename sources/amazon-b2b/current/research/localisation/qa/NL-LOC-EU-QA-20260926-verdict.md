# NL-LOC-EU independent QA verdict — 2026-09-26

Card: `.control-room/cards/NL-LOC-EU-BUILD-20260925-codex-prompt.md`  
Implementation report: `research/localisation/reports/NL-LOC-EU-BUILD-20260925-report.md`  
Handover: `research/localisation/HANDOVER-theme2exsel-multilanguage.md`

## Batch verdict

**FAIL**

The incomplete RunPod translation coverage is handled honestly: failed/missing strings are blank, PO/MO/l10n.php review headers and manifest states expose the limitation, copied non-trivial English strings are absent, and only English is launch-admitted. Coverage incompleteness is therefore **not** the reason for failure.

**Acceptable uncommitted disk handover conditional only on pod-dependent coverage completion and native review: NO.** In addition to pod completion and native review, the multilingual DMCC gate must be redesigned and adversarially proven, the final artefact checksum/report must be reconciled, and registry generation must become hermetic (or its external availability snapshot must be pinned).

## Per-criterion verdicts

| Criterion | Verdict | Evidence |
|---|---|---|
| SYNTAX | PASS | `pytest` 11/11; packager PHP lint 62/62; locale PHP 47/47; price harness 279/279; packager 291/291. |
| SEMANTIC | FAIL | Registry, packs, URL-path precedence, pricing modes and launch states match the card, but the required per-locale misleading-advertising gate does not generalise beyond drafted literal phrases: 29/30 fresh misleading de/fr/pl phrasings were allowed. |
| LOGIC | FAIL | Baseline DMCC is 1,494/1,494, yet fresh tests are 16/45 overall: 1/30 misleading claims correctly refused and 15/15 legitimate controls accepted. The corpus is self-confirming because `build_locale_content.py` compiles DROP examples with `re.escape()` into literal regexes. |
| SECURITY | PASS | Unknown locale falls back to the strict en-GB gate; packager refuses missing review state and non-en_GB `reviewed_native`; source and ZIP scans found zero `rpa_`, ICECAT secret assignment, or licence-key assignment matches. |
| BUSINESS RELEVANCE | FAIL | Founder pricing and B2B/launch latches are present, but ineffective de/fr/pl content gates would allow prohibited scarcity, rating, comparison, social-proof and was-price claims after launch. Native review alone does not repair this code-level gate defect. |

## Verification evidence

- Registry: 30 rows. Babel/CLDR fields matched all 30 rows; GNU plural forms matched for `pl_PL`, `cs_CZ`, `sk_SK`, `lt_LT`, `lv`, `ro_RO`, `sl_SI`, and `hr`. HUF is 0 decimals; EUR variants, PLN, CZK, RON, SEK, DKK, GBP, CHF and NOK matched Babel.
- Packs: 27/27 PO/MO/l10n.php triples present. PO and MO headers match the registry; PO↔MO translated values round-trip; PHP-included l10n message maps match PO values; no non-trivial non-empty `msgstr` equals its `msgid`.
- Honest fallback: 13,320 registry entries total; 5,786 translated; 7,534 blank. All 26 machine locales remain `machine_draft`; `nl_NL` is `in_review`; `mt_MT` and `ga` are planned; only `en_GB` is `reviewed_native` and the region contract admits only English.
- Python tests: 11/11.
- PHP: locale 47/47; price presentation 279/279, including 30/30 CLDR currency/presentation cases. GB and NL use `net_plus_vat`; other registered destinations use `all_inclusive`; US renderer uses `us_tax_breakdown`.
- DMCC baseline: 1,494/1,494, frozen corpus 1,121.
- DMCC fresh probes: `de_DE` 5/15, `fr_FR` 5/15, `pl_PL` 6/15. All 15 legitimate controls passed; only 1/30 new misleading claims was refused.
- Packager refusal probes: missing `X-Review-State` refused; `fr_FR: reviewed_native` refused.
- Isolated package rebuild: 291/291, PHP 62/62, DMCC 1,494/1,494, smoke 20/20, packs 27/27, 136 files. Current and isolated ZIP SHA-256 are `d8227d42763cff82fb24948427aba09228cc6f183a302497a776dbbf6f97b123`, not the report's `894ae90d4c182c4c4d1da2b6c7dd656c57cbfe3efd8f981b5bb8597c505be16e`.
- Protected artefacts: `git status --short -- dist/theme2exsel-1.0.4.*` is empty.
- Network constraint: the exact no-flag registry command was not allowed because it calls translate.wordpress.org. An isolated `--offline` replay produced the same 30 policy/CLDR rows but different availability metadata and therefore different JSON/PHP bytes.

## Issue ledger

| ID | Severity | Finding | Required fix |
|---|---|---|---|
| NLQA-001 | HIGH | Multilingual DMCC lexicons are generated as escaped literal phrases (`scripts/localisation/build_locale_content.py:24-28, 85-110`). Fresh de/fr/pl paraphrases bypassed the gate in 29/30 misleading cases. | Replace literal-example compilation with native-reviewed concept/word-boundary patterns per locale. Correct negator vocabularies. Add at least 10 unseen DROP and 5 unseen KEEP cases per locale plus mutants that prove each category guard is live. Re-run the full suite and require 100%. |
| NLQA-002 | MEDIUM | The implementation report/ledger checksum is stale. Reported ZIP is 1,317,593 B / `894ae90d…`; current receipt and isolated rebuild are 1,317,599 B / `d8227d42…`. | Freeze the final source, rebuild once, store SHA-256 in the machine receipt, update the report/handover/ledger atomically, and verify the published artefact against that checksum. |
| NLQA-003 | MEDIUM | Registry generation is not hermetic. The documented no-flag rebuild calls translate.wordpress.org; offline replay changes `language_packs` metadata and fails byte reproduction (`c908…` vs `e578…` JSON). | Pin availability data in a versioned snapshot or make ordinary builds preserve/use the pinned snapshot. Put network refresh behind an explicit command and record its provenance. |
| NLQA-004 | LOW | Handover row `en_GB → GB` describes the registry value, while the active region contract/runtime maps URL locale `en` to default destination `NL` and wins over the registry. Pricing mode happens to be the same for both, but the runtime claim is ambiguous. | Label the table as registry fallback, and document the effective region-runtime override (`/` → NL) or reconcile the two sources of truth. |

## Recomputed coverage

| Locale | Entries | Translated | Blank | Pack | Review state |
|---|---:|---:|---:|---|---|
| en_GB | 444 | 0 | 444 | source | reviewed_native |
| en_IE | 444 | 11 | 433 | yes | machine_draft_gated_failures=485 |
| nl_NL | 444 | 436 | 8 | yes | in_review_gated_failures=8 |
| nl_BE | 444 | 409 | 35 | yes | machine_draft_gated_failures=35 |
| fr_FR | 444 | 417 | 27 | yes | machine_draft_gated_failures=27 |
| fr_BE | 444 | 417 | 27 | yes | machine_draft_gated_failures=28 |
| de_DE | 444 | 410 | 34 | yes | machine_draft_gated_failures=36 |
| de_AT | 444 | 416 | 28 | yes | machine_draft_gated_failures=28 |
| it_IT | 444 | 431 | 13 | yes | machine_draft_gated_failures=14 |
| es_ES | 444 | 426 | 18 | yes | machine_draft_gated_failures=19 |
| pt_PT | 444 | 430 | 14 | yes | machine_draft_gated_failures=15 |
| pl_PL | 444 | 339 | 105 | yes | machine_draft_gated_failures=105 |
| cs_CZ | 444 | 356 | 88 | yes | machine_draft_gated_failures=92 |
| sk_SK | 444 | 317 | 127 | yes | machine_draft_gated_failures=131 |
| hu_HU | 444 | 410 | 34 | yes | machine_draft_gated_failures=35 |
| ro_RO | 444 | 123 | 321 | yes | machine_draft_gated_failures=331 |
| bg_BG | 444 | 39 | 405 | yes | machine_draft_gated_failures=410 |
| el | 444 | 38 | 406 | yes | machine_draft_gated_failures=411 |
| hr | 444 | 39 | 405 | yes | machine_draft_gated_failures=415 |
| sl_SI | 444 | 39 | 405 | yes | machine_draft_gated_failures=420 |
| lt_LT | 444 | 39 | 405 | yes | machine_draft_gated_failures=415 |
| lv | 444 | 39 | 405 | yes | machine_draft_gated_failures=415 |
| et | 444 | 39 | 405 | yes | machine_draft_gated_failures=410 |
| fi | 444 | 38 | 406 | yes | machine_draft_gated_failures=411 |
| sv_SE | 444 | 39 | 405 | yes | machine_draft_gated_failures=410 |
| da_DK | 444 | 25 | 419 | yes | machine_draft_gated_failures=424 |
| mt_MT | 444 | 0 | 444 | no | planned |
| ga | 444 | 0 | 444 | no | planned |
| de_CH | 444 | 36 | 408 | yes | machine_draft_gated_failures=413 |
| nb_NO | 444 | 28 | 416 | yes | machine_draft_gated_failures=421 |
| **Total** | **13,320** | **5,786** | **7,534** | **27 packs** | **1 reviewed / 1 in review / 26 machine / 2 planned** |

## Handover claim audit

- Accurate: pod termination and incomplete coverage are disclosed; blank fallback behavior is real; review states and manifest counts match; no machine locale is launchable.
- False/stale: the implementation report's ZIP size and SHA-256 no longer identify the current reproducible artefact.
- Overstated: the handover presents per-locale content gating as delivered without disclosing that generated non-English patterns are literal corpus phrases and fail unseen paraphrases.
- Ambiguous: the `en_GB` destination row is a registry fallback, not the effective active-region default.
