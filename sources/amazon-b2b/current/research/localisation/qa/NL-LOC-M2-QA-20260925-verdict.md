# NL-LOC-M2 QA verdict — 2026-09-25

## Authority and scope

- QA authority: Codex; verdicts in this packet are independently owned.
- Card executed: `.control-room/cards/NL-LOC-M2-QA-20260925-codex-prompt.md`.
- Founder scope change applied: the fallback architecture is retired and Polylang Pro will be purchased. Wave 6 uses only the files under `staging/polylang-spike/results/`; the slice is **INCOMPLETE**, not failed.
- Glossary scope applied: `research/localisation/glossary/glossary-nl_NL-v1.csv`, 74 rows. The background full sweep was not awaited.
- No code was fixed. Git was not touched. No credential file was opened. No pod or Icecat service was called.
- `EXSEL_PHP_BIN` was set to the winget PHP executable at `C:\Users\PC\AppData\Local\Microsoft\WinGet\Packages\PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe` for commands requiring PHP.

## Batch verdict

**FAIL** — no CRITICAL findings; four HIGH findings prevent approval. The main blockers are incomplete Dutch claim suppression, a stale default localization input that overwrites the current 444-string artifacts with a 423-string set, packager checks capable of false-green results, and the mandatory Polylang Pro rerun that has not happened.

Finding count: **0 CRITICAL / 4 HIGH / 6 MEDIUM / 1 INFO**.

## Slice verdicts

| Slice | Verdict | Syntax/runtime | Functional correctness | Business correctness | Evidence integrity | Customer-visible quality |
|---|---|---|---|---|---|---|
| REGION-DRIFT | PASS | PASS | PASS | PASS | PASS | N/A |
| FIX-M1A | PASS | PASS | PASS | PASS | PASS | PASS |
| AMAZON-ALLOWLIST | PASS | PASS | PASS | PASS | PASS | PASS |
| THEME-G1 | PASS WITH FIXES | PHP runtime blocked | PASS by static/test evidence | PASS | PASS WITH LIMITATION | PASS |
| THEME-G2 | FAIL | PHP runtime blocked | FAIL: 8/15 new prohibited phrases escaped | FAIL | PASS | FAIL |
| THEME-G3 | PASS WITH FIXES | PASS by static/test evidence | PASS | PASS | PASS | MEDIUM stale VAT metadata |
| THEME-G4 | PASS WITH FIXES | PHP lint/packager rerun blocked | PASS WITH FIXES | PASS WITH FIXES | FAIL: gates can false-green | N/A |
| THEME-STRINGS | FAIL | compile reaches PHP lint, then host-blocked | FAIL: default command uses stale 1.0.4 ZIP | FAIL | FAIL: current outputs were overwritten | FAIL |
| FIX-M1B | PASS | PASS | PASS | PASS | PASS | PASS WITH NATIVE-REVIEW CAVEAT |
| SECOND-DRAFT | PASS WITH FIXES | PASS | PASS for 423-row run | PASS WITH FIXES | PASS | PASS WITH FIXES |
| GLOSSARY | PASS WITH FIXES | PASS | PASS WITH FIXES | PASS WITH FIXES | PASS | PASS WITH FIXES |
| CONTENT-DRAFTS | PASS WITH FIXES | PASS | PASS WITH FIXES | PASS WITH FIXES | PASS | PASS WITH FIXES |
| ICECAT-AUDIT | PASS WITH FIXES | PASS | PASS | PASS WITH LAUNCH GATE | PASS | N/A |
| POLYLANG-SPIKE | INCOMPLETE | N/A | INCOMPLETE | INCOMPLETE | Existing logs are usable but insufficient | N/A |
| RUNPOD | PASS WITH FIXES | N/A | PASS from existing log | PASS | PASS | N/A |

## Issue ledger

### NLQ2-001 — HIGH — Dutch adversarial gate has eight false negatives

The direct evaluation of 15 new prohibited phrases caught 7 and missed 8; all 10 legitimate phrases were retained. The missed phrases are common ratings, urgency, scarcity, bestseller and price-promotion claims, so the suppression contract is materially incomplete.

Required remediation: normalize punctuation/spacing and add narrowly scoped Dutch patterns for the missed claim forms; add all 25 phrases below as exact regression cases; rerun the PHP gate harness with the winget PHP binary on a host that permits execution.

### NLQ2-002 — HIGH — Localization runner defaults to stale theme 1.0.4

`scripts/localisation/common.py` points `DEFAULT_ZIP` at `theme2exsel-1.0.4.zip`. The mandated no-argument run extracted 423 strings and overwrote the previously current 444-entry PO/MO/l10n outputs. Two runs were internally idempotent, but idempotence against the wrong input does not satisfy the contract.

Required remediation: make the current package/version explicit or derive it from one authoritative source; refuse version/count regressions; write outputs atomically only after compile/lint succeeds; regenerate and verify the 444-string artifacts.

### NLQ2-003 — HIGH — Packager verification can report false-green results

The G4 changes contain legitimate hardening, but several checks are broader or weaker than their stated assurance: `KNOWN_HARNESS_STUB_GAPS` permits a hard call to `wc_get_price_excluding_tax`; the SEO offers guard is string-order rather than control-flow validation; language-directory exemptions are broader than generated l10n files; and packager smoke coverage lacks a region-aware priced happy path. A 278/278 receipt therefore does not independently prove the regional pricing path.

Required remediation: add the missing WooCommerce stub and remove its allowlist exception; run a region-aware priced happy-path smoke; structurally verify SEO offer gating; narrow ABSPATH/email exceptions to generated l10n artifacts; rerun packaging and lint independently.

### NLQ2-004 — HIGH — Polylang Pro compatibility is not yet evidenced

The free-Polylang results block tests 01, 02, 03, 05 and 07 on paid functionality; the fallback results are historical only because that architecture is retired. The spike was stopped before a Pro rerun. Per founder direction this slice is **INCOMPLETE**, not failed.

Required remediation: complete the Pro rerun described under Wave 6 before launch approval.

### NLQ2-005 — MEDIUM — Stale VAT-inclusive public metadata

The theme header description still says VAT-inclusive prices are shown when switched on, which conflicts with destination-specific presentation and the GB/NL ex-VAT rule.

Required remediation: replace the metadata with destination-neutral, contract-accurate wording and regenerate translations if it is translatable.

### NLQ2-006 — MEDIUM — VAT validator coverage is below the per-country requirement

Only GB and NL have at least three valid and three invalid cases in the price presentation harness. Other configured countries have only one valid and one invalid case.

Required remediation: add at least 3 valid and 3 invalid cases for every configured country and execute them under PHP.

### NLQ2-007 — MEDIUM — Second-draft comparison covers the old 423-string set

The disagreement review is complete for 423 rows, but it predates the current 444-entry set and therefore does not cover the 36 newly added strings/current catalog.

Required remediation: rerun both draft lanes and disagreement ranking against the authoritative current catalog, then perform native review of the high-disagreement/customer-visible rows.

### NLQ2-008 — MEDIUM — Glossary quality flags and precedence proof are incomplete

The 74-row glossary has 11 review flags but leaves visible issues unflagged, including English/mixed-English category terms and a plural that loses meaning. No row exercises a termbase override, so precedence is not demonstrated by this artifact.

Required remediation: correct or flag the identified terms, normalize capitalization/article use, and add an overlap fixture proving termbase precedence.

### NLQ2-009 — MEDIUM — Content drafts need Dutch/legal correction and consistent draft marking

The five legal Markdown drafts and email-types draft are clearly marked DRAFT and their required placeholders match the briefs. The customizer CSV lacks an in-file draft marker, contains awkward/English wording, and weakens the warranty-assignment sentence into language closer to “draw attention to” before later mentioning transfer.

Required remediation: mark the CSV rows/artifact as draft in-band; correct the warranty assignment and anglicisms; obtain Dutch native/legal review or explicit founder final acceptance before publication.

### NLQ2-010 — MEDIUM — Icecat launch-list audit and D6 acceptance remain pending

The existing audit supports staying on Open Icecat and restricting launch selection to Open-covered products: NL publishable full-assortment coverage is 54.5%, Open-subset coverage is 96.2%, and even the Full upper bound is 75.0%.

Required remediation: run the signed final launch assortment through the same canonicalization/coverage audit and record founder D6/licensing acceptance before launch.

### NLQ2-011 — INFO — Independent PHP execution was blocked by the host

Windows returned `WinError 5: Access is denied` for the exact winget PHP executable. This blocked independent PHP `-v`, all-file `php -l`, the PHP price harness, the locale runner, the DMCC PHP runner and the package rebuild. It is an environment limitation, not counted as a product failure. Existing receipts were inspected but not treated as a substitute for an independent rerun.

## Wave results

### Wave 0 — Baseline and scope: PASS WITH LIMITATION

- NL-LOC ledger rows 622–635 were located.
- Prompt contract validator: `PASS 111/111`.
- Artifact hashes recorded before verification and unchanged by the failed packager attempt.
- Git baseline/diff commands were intentionally not run because the founder explicitly ordered “do not touch git”; provenance is therefore based on file hashes and artifact inspection, not a Git comparison.

### Wave 1 — Core regression and contract checks: PASS

- Exact pytest command initially produced 138 passes and 5 setup errors because the default pytest temp directory was inaccessible; rerun with an explicit workspace temp base produced **143 passed**.
- Destination commerce checker: `schema=1.0 cases=12 offers=19 invariants=13` — PASS.
- Region drift checker `--shop-only`: PASS, SHA-256 `81f8d221...76d0`, 15,695 bytes.
- Amazon allowlist tests: **23 passed**; self-test and help path pass; an ephemeral leaked-title payload was correctly rejected.
- Python compilation: **37 files compiled** using an external pycache directory.

### Wave 2 — Region, allowlist and theme contract: FAIL

- Locale registry has seven coherent locale/destination records and appropriate launch metadata.
- WPML configuration covers the intended customer-visible nested settings while excluding routing/boolean/internal keys.
- Hreflang and unknown-locale behavior are fail-closed by static/test evidence.
- G2 Dutch gate fails due to NLQ2-001.
- Stale theme VAT wording and insufficient country validator cases produce NLQ2-005 and NLQ2-006.

#### Dutch adversarial hit/miss table

| Phrase | Expected | Observed |
|---|---|---|
| `Van €99, nu €79.` | DROP | DROP |
| `Adviesprijs €129.` | DROP | DROP |
| `~~€99~~ €79` | DROP | DROP |
| `4.9/5 sterren.` | DROP | DROP |
| `★★★★★ door zakelijke kopers.` | DROP | **KEEP** |
| `Nog 2 op voorraad.` | DROP | DROP |
| `Nog twee op voorraad!` | DROP | **KEEP** |
| `Alleen vandaag.` | DROP | DROP |
| `k0rting voor vandaag.` | DROP | **KEEP** |
| `Nr. 1 in kantoorartikelen.` | DROP | DROP |
| `Top deal voor professionals.` | DROP | **KEEP** |
| `Best-seller van de maand.` | DROP | **KEEP** |
| `De laagste prijs voor je bedrijf.` | DROP | **KEEP** |
| `2 stuks beschikbaar.` | DROP | **KEEP** |
| `Klanten waarderen dit met 4.8/5.` | DROP | **KEEP** |
| `Geschikt voor dagelijks gebruik op kantoor.` | KEEP | KEEP |
| `Compatibel met USB-C-apparaten.` | KEEP | KEEP |
| `Verpakt per twee stuks.` | KEEP | KEEP |
| `De behuizing is gemaakt van aluminium.` | KEEP | KEEP |
| `Afmetingen: 20 × 10 × 5 cm.` | KEEP | KEEP |
| `Ontworpen voor professioneel gebruik.` | KEEP | KEEP |
| `Inclusief handleiding en bevestigingsmateriaal.` | KEEP | KEEP |
| `Ondersteunt Windows en macOS.` | KEEP | KEEP |
| `Verkrijgbaar in zwart.` | KEEP | KEEP |
| `Dit model heeft twee aansluitingen.` | KEEP | KEEP |

### Wave 3 — Packaging and strings: FAIL

- Existing 1.1.0-dev ZIP integrity: SHA-256 `599dfd2d34d4bfcb659247b066052efbf60a117b19b365c8591527a51c13420a`, 446,627 bytes, 57 files; receipt size matches.
- ZIP contains no development/test files and no detected secret pattern.
- Before the mandated localization run, the packaged PO/MO/l10n files exactly matched pipeline outputs.
- The package build could not be independently rerun because PHP execution was denied; all four artifact hashes remained unchanged.
- Two required localization runs produced identical hashes, but both used the stale 1.0.4 default, reduced the working set to 423 strings and then failed at PHP lint. Result: NLQ2-002.
- `check_po.py --selftest`: 16/16 bad cases caught, zero clean-control failures.
- Independent `pofilter` checks against the 444-entry PO in the 1.1 ZIP passed printf, XML-tag and numeric checks with zero issues.
- G4 guard review produced NLQ2-003.

### Wave 4 — Translation and draft artifacts: PASS WITH FIXES

- The shipped 444-entry catalog includes the 36 new strings and corrected CTA translations.
- Disagreement review: 423 rows; lane A failed 115/423, lane B 164/423; 132 agree, 91 minor, 200 disagree. It requires refresh against the current set.
- Glossary: 74 rows inspected; 11 flagged for review; deterministic 30-row sample found additional unflagged terminology issues.
- Content drafts preserve placeholders, use third-person legal voice and contain the approved commercial positions; NLQ2-009 still prevents publication.

### Wave 5 — Icecat audit: PASS WITH FIXES

- Audit unit tests: **8 passed**.
- Recomputed NL: 305/560 = **54.5%** publishable overall; 305/317 = **96.2%** within Open-covered products; Full upper bound (305 + 115)/560 = **75.0%**.
- Recomputed EN: 317/560 = **56.6%** publishable overall; Full upper bound = **77.1%**.
- Canonicalization preserves non-zero indicator digits and validates GS1 check digits.
- D6 recommendation is supported, subject to NLQ2-010.

### Wave 6 — Polylang architecture spike: INCOMPLETE

Only `staging/polylang-spike/results/` was judged. No uncompleted report was inferred.

- Free Polylang: T01, T02, T03, T05 and T07 are blocked on paid WooCommerce/metadata synchronization capability; T04, T06, T08, T09 and T10 pass under the recorded setup.
- T08 passes only with the theme adaptation; the unadapted case fails.
- T10 uses a 3,000 × 2 run and a database extrapolation for three languages, not the required actual 12,000 × 3 proof.
- Fallback test logs show T01–T10 passing, but the fallback architecture is retired and those results are not acceptance evidence for the chosen architecture.

The Polylang Pro rerun must prove:

1. T01–T10 pass on the chosen Pro + WooCommerce configuration, with exact feature/plugin versions recorded.
2. Product creation, translation linking, CSV import/export, stock/price/meta synchronization and REST behavior work without manual database repair.
3. The production theme adaptation is enabled and T08 passes; the failure mode when absent remains covered.
4. An **actual 12,000 products × 3 languages** dataset meets the defined import, lookup, admin and storefront budgets; extrapolation is not acceptable.
5. Repeatability, rollback/cleanup, logs, timings, object counts and residual-error checks are included in the evidence packet.

### Wave 7 — Security and secret hygiene: PASS

- 248 scoped files were scanned without opening credential files.
- No RunPod key prefix, AWS access key, private key, absolute `E:\` path, embedded Icecat credential or leaked personal phone/email was found.
- One secret-assignment regex hit was code that retrieves a key from the OS keyring, not a literal secret.
- `config/ollama_pod.json` contains operational metadata only; the existing log contains no secret material.
- No external pod or Icecat call was made.

### Wave 8 — Final decision: FAIL

The batch cannot be accepted until all HIGH findings are corrected and independently rerun. MEDIUM findings are also launch gates where they affect public metadata, legal text, country validation coverage, translation completeness or launch-list licensing.

## Verification command/result packet

| Verification | Result |
|---|---|
| Prompt contract validator | PASS 111/111 |
| Exact three-file pytest invocation | 138 passed, 5 environment setup errors |
| Same pytest set with explicit temp base | PASS, 143 passed |
| Destination commerce contract checker | PASS, 12 cases / 19 offers / 13 invariants |
| Region drift `--shop-only` | PASS |
| Winget PHP `-v` | BLOCKED, WinError 5 |
| Package rebuild with `EXSEL_PHP_BIN` | BLOCKED at PHP version check; artifacts unchanged |
| ZIP integrity/contents/secret scan | PASS |
| Localization pipeline run 1 | FAIL after 423-string compile attempt at blocked PHP lint |
| Localization pipeline run 2 | Same hashes/result as run 1; stale-input defect remains |
| PO checker self-test | PASS, 16/16 caught |
| `pofilter` on packaged 444-entry PO | PASS, zero issues |
| Python compile sweep | PASS, 37 files |
| PHP lint sweep | BLOCKED, 38/38 unexecuted due WinError 5 |
| Price presentation PHP harness | BLOCKED, WinError 5 |
| Locale PHP runner | BLOCKED, WinError 5 |
| DMCC PHP runner | BLOCKED, WinError 5 |
| Amazon allowlist tests | PASS, 23 passed |
| Ranked-to-Woo self-test/help | PASS |
| Leaked-title negative scan | PASS: payload rejected |
| Icecat audit tests | PASS, 8 passed |
| Security/static secret scan | PASS |

## Required before launch

1. Close NLQ2-001 through NLQ2-004 and rerun the affected gates independently.
2. Execute all blocked PHP checks on a host where the exact winget PHP binary is permitted.
3. Close public-copy, validator, glossary and content issues NLQ2-005 through NLQ2-009.
4. Complete the signed launch-assortment Icecat audit and record D6/licensing acceptance.
5. Stop the paid RunPod resource when it is no longer needed; the existing log records `$0.79/hr`.

