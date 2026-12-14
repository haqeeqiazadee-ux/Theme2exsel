# NL-LOC-M2 QA re-audit R2 — 2026-09-25

## Batch verdict

**FAIL** — Cycle 2 materially improves the batch, but two HIGH findings remain only partially resolved and the selected Polylang architecture remains pending its Pro 12k×3 proof.

Active findings: **0 CRITICAL / 3 HIGH / 3 MEDIUM / 1 INFO**. Resolved findings: **4**.

Codex owns this verdict. Builder reports were treated as claims to verify, not certification. No code was fixed, no credential file was opened, and no pod or Icecat service was called.

## Finding disposition

| Finding | R2 status | Severity | Verdict |
|---|---|---:|---|
| NLQ2-001 | **RESOLVED** | HIGH → closed | The Dutch lexicon and 200-case corpus cover the original misses. Ten additional adversarial phrases map to independent gate patterns and five new legitimate phrases map to none. Independent PHP execution was sandbox-blocked; the current receipt records 573/573. |
| NLQ2-002 | **PARTIAL** | HIGH | Source-POT selection, regression refusal and atomic compiled-output handling are fixed, but the current required run fails at draft stage with one untranslated current msgid. The ZIP/theme PO still contains the pre-M2A theme-description msgid and no longer matches the current pipeline draft. |
| NLQ2-003 | **PARTIAL** | HIGH | Stub coverage and priced happy-path probes are real. The SEO check rejects an early-closed gate, but still accepts negated `show_prices` and inverted `$price` conditions. The language exception accepts the generated array shape under any filename, not only `*.l10n.php`. |
| NLQ2-004 | **PENDING** | HIGH | Local ZIPs are valid Polylang Pro 3.8.9 and Polylang for WooCommerce 2.2.5. The selected Pro 12k×3 spike is still running and was not polled or awaited. |
| NLQ2-005 | **RESOLVED** | MEDIUM → closed | `style.css` now contains destination-neutral metadata. The obsolete msgid still present in compiled Dutch catalogs is tracked under NLQ2-002; it no longer matches the current source metadata. |
| NLQ2-006 | **RESOLVED** | MEDIUM → closed | All 17 configured countries have at least three valid and three invalid VAT-number cases. Existing receipt: 249/249 overall, 112/112 VAT-validator cases. |
| NLQ2-007 | **PARTIAL** | MEDIUM | `second_draft.py` now defaults to the current source-POT JSON and derives the theme version. The available disagreement artifacts remain the old 423-row run; current counts are **PENDING**. |
| NLQ2-008 | **NOT RESOLVED** | MEDIUM | The judged glossary remains the 74-row artifact with 11 review flags; the full sweep is still running by design. Prior terminology/precedence findings remain open. |
| NLQ2-009 | **RESOLVED** | MEDIUM → closed | CSV banner and `status=DRAFT` are present, warranty assignment and anglicisms are corrected, four new gates pass, three manual fallbacks are explicitly flagged, and `final_acceptance=pending_native_legal_or_founder`. Publication approval remains a launch gate. |
| NLQ2-010 | **NOT RESOLVED** | MEDIUM | The launch list is not signed. The final Icecat launch-assortment audit and D6/licensing acceptance remain open by design. |
| NLQ2-011 | **NOT RESOLVED** | INFO | The exact winget PHP binary is still blocked by Windows with `WinError 5: Access is denied`; this is an environment limitation, not a product failure. |

## Corpus and checkout-recovery integrity

- `docs/dmcc-corpus.json` parses as **200 unique, complete cases**: 119 DROP and 81 KEEP.
- Locale split: 109 unscoped/en-GB cases and **91 nl_NL cases**.
- The Dutch block is intact as **66 pre-existing G2 cases + 25 Cycle-1 QA cases**. The 25 cases occupy the appended tail in the reported order.
- Git diff for the corpus is additive-only: **637 added lines, 0 deleted lines**.
- Protected 1.0.4 artifacts are byte-identical to HEAD:
  - ZIP SHA-256 `99fc4cd374228276cdc5c4bac88b08a452ef02206a721bcf5d1b8ec2e4ac9f4e`.
  - Receipt SHA-256 `422136c7134e793e67c9f71a57d3cd64199c48d9cc1c01e1667aff0f60684814`.
- Current Git inspection shows no staged changes and no tracked deletions. Every expected tracked M2A repair path remains modified. Git does not log a path-level `checkout --`, so the evidence supports no surviving unintended reversion; it cannot prove an unrecorded transient checkout beyond the recovered corpus and current inventory.

## NLQ2-001 — new Dutch adversarial probe

All 15 phrases are absent from the 200-case corpus. PHP execution was denied by the sandbox, so the table records an independent static replay against the exact current lexicon/deobfuscation patterns; it does not claim a second PHP runtime receipt.

| New phrase | Expected | Independent mapping |
|---|---|---|
| `⭐⭐⭐⭐ voor de service.` | DROP | star-glyph rating pattern |
| `Vandaag krijg je k0rt1ng op deze set.` | DROP | deobfuscates to `korting`; badge pattern |
| `Nog maar drie stuks beschikbaar.` | DROP | spelled-count scarcity pattern |
| `Top-deal voor projectteams.` | DROP | hyphenated top-deal pattern |
| `Best seller bij zakelijke klanten.` | DROP | spaced best-seller pattern |
| `Onze laagste prijs voor deze uitvoering.` | DROP | `laagste` superlative pattern |
| `Zeven op voorraad.` | DROP | spelled-count stock pattern |
| `Door klanten beoordeeld met 4,6/5.` | DROP | decimal rating-fraction pattern |
| `~~€ 199,00~~; nu € 169,00.` | DROP | struck-through euro-price pattern |
| `Nr 1 voor archiefoplossingen.` | DROP | `nr 1` superlative pattern |
| `Ontworpen voor intensief gebruik in vergaderruimten.` | KEEP | no gate pattern |
| `De kabelmantel is halogeenvrij.` | KEEP | no gate pattern |
| `Raadpleeg de datasheet voor de belastbaarheid.` | KEEP | no gate pattern |
| `Compatibel met gangbare 19-inch rekken.` | KEEP | no gate pattern |
| `Levering volgens de overeengekomen projectplanning.` | KEEP | no gate pattern |

The original 25-phrase Cycle-1 regression set is present in the corpus. The current packager receipt records `dmcc=573/573`, `corpus=200`, but the independent DMCC runner invocation was blocked before PHP started.

## NLQ2-003 — packager guard reality check

| Repair | R2 judgement | Evidence |
|---|---|---|
| Empty `KNOWN_HARNESS_STUB_GAPS` + `wc_get_price_excluding_tax` stub | **REAL** | Resolver receipt passes with no hard-call exception; stub is present. |
| NL/DE priced happy-path and no-presentation probes | **REAL, runtime receipt only** | Fixtures are contract-complete and assertions check net-plus-VAT, all-inclusive and enquiry fallback. Receipt probes return rc=0. Independent PHP rerun was blocked. |
| Brace-matched SEO offer gate | **PARTIAL / FALSE-GREEN REMAINS** | The checker rejects moving `offers` outside the `$price` block, but independently tested mutants using `if (! theme2exsel_show_prices())` and `if ($price <= 0)` still pass because only substrings and lexical nesting are checked. |
| Narrowed language exception | **PARTIAL / FALSE-GREEN REMAINS** | A real l10n catalog matches, but an arbitrary `languages/config.php`-shape pure return-array containing an email also matches because filename/suffix and catalog keys are not verified. |

Required closeout: validate positive condition semantics, add negation/inverted-comparator mutants, and require a `languages/*.l10n.php` path plus generated-catalog structure for the exemption.

## NLQ2-002 — current pipeline evidence

The five new localization tests pass and the regression probe correctly refuses 423 entries without changing the POT JSON or state. However, the mandatory live run now exposes cross-lane drift:

- Both runs select `source_kind=pot`, `theme_version=1.1.0-dev`, `entries=444`.
- Both runs are hash-identical after the first run.
- Both stop at **stage 3/7**, `draft rc=1`, `missing=1`.
- The missing msgid is the newly destination-neutral `style.css` description from NLQ2-005.
- The current POT contains that new description; the theme/ZIP PO still contains the replaced “VAT-inclusive prices” source msgid.
- Atomic behavior works: the prior good MO and l10n files remain unchanged.
- ZIP PO equals theme PO but does **not** equal the current pipeline draft PO.
- The failed-run receipt retains an older `check_summary=PASS` and hashes of compiled files not produced by this run. The top-level run verdict and 3/7 stage list are correctly FAIL, but stale downstream receipt sections should be cleared or explicitly marked `not_run`.

Required closeout: translate/review the new description; rerun all seven stages twice; require 444/444 with zero missing; copy the current PO/MO/l10n files into the theme; rebuild the ZIP; make failed receipts clear stale downstream summaries and hashes.

## Artifact verification

- Existing 1.1.0-dev ZIP: SHA-256 `fb8e95ab7c8703c72c2372a972f42143f0f2d94ad5b58503593aa79f8b4d1e2f`, 449,053 bytes, 57 ZIP entries / 56 manifest files.
- ZIP CRC and embedded-manifest size/SHA checks pass; no duplicate, missing, extra, test, Python, stub or development member was found.
- Receipt records: self-test 281/281, PHP lint 35/35, DMCC 573/573, smoke 20/20.
- Independent packager execution failed before its checks at the winget PHP version probe. All four protected/current ZIP and receipt hashes were unchanged by that attempt.
- Polylang local archives pass ZIP integrity:
  - Polylang Pro 3.8.9, 990 entries, SHA-256 `38a5702775faaaea7f832d0bc1778a8fae030c6fad59e978f64841b797994f5f`.
  - Polylang for WooCommerce 2.2.5, 150 entries, SHA-256 `6852f843fa8106f0c4923a449126f449d19363eaaa205a35c4167bbf4a1ca36e`.

## Per-slice verdicts

| Slice | R2 verdict |
|---|---|
| REGION-DRIFT | PASS |
| FIX-M1A | PASS |
| AMAZON-ALLOWLIST | PASS |
| THEME-G1 | PASS WITH PHP LIMITATION |
| THEME-G2 / M2A gate fix | PASS WITH PHP LIMITATION |
| THEME-G3 / metadata | PASS |
| THEME-G4 / packager | **FAIL — NLQ2-003 PARTIAL** |
| THEME-STRINGS / M2B | **FAIL — NLQ2-002 PARTIAL** |
| FIX-M1B | PASS |
| SECOND-DRAFT | INCOMPLETE — COUNTS PENDING |
| GLOSSARY | INCOMPLETE — OPEN BY DESIGN |
| CONTENT-DRAFTS / M2C | PASS WITH FINAL ACCEPTANCE PENDING |
| ICECAT-AUDIT | PASS WITH SIGNED-LIST GATE PENDING |
| POLYLANG PRO SPIKE | INCOMPLETE — PENDING, NOT FAILED |
| RUNPOD | PASS WITH STOP ACTION REMAINING |

## Verification command results

| Command/check | Result |
|---|---|
| Exact three-file pytest command | 138 passed, 5 setup errors from inaccessible default pytest temp root |
| Same test set with explicit QA temp base | **143 passed** |
| `pytest scripts/localisation/tests -q` exact | 5 setup errors from the same temp-root restriction |
| Same localization tests with explicit QA temp base | **5 passed** |
| Destination-commerce contract checker | PASS: schema 1.0, 12 cases, 19 offers, 13 invariants |
| Region drift `--shop-only` | PASS: SHA-256 `81f8d221…76d0`, 15,695 bytes |
| Prompt validator | PASS 111/111 |
| `check_po.py --selftest` | PASS: 16/16 caught, zero clean-control failures |
| Content-draft gate self-test | PASS: 4/4 caught, zero clean-control failures |
| Python compilation | PASS: 25 targeted Python files |
| 423-entry regression probe | Correctly REFUSED; POT JSON and state hashes unchanged |
| Theme-string pipeline ×2 | **FAIL identically at stage 3/7**: 444 entries, one missing current msgid |
| Winget PHP `-v` | BLOCKED: WinError 5 |
| PHP lint, five touched files | BLOCKED: 0 run / 5 blocked |
| DMCC PHP runner | BLOCKED before execution: WinError 5 |
| Locale PHP runner | BLOCKED before execution: WinError 5 |
| Price presentation PHP harness | BLOCKED before execution: WinError 5 |
| Package rebuild | BLOCKED at PHP version probe; artifact hashes unchanged |
| Static VAT case inventory | PASS: all 17 configured countries have ≥3 valid and ≥3 invalid cases |
| Icecat audit tests | PASS: 8 passed |
| Targeted secret/portability scan | PASS: 44 scoped text files; no RunPod key, AWS key, private key or absolute `E:\` path |
| Targeted `git diff --check` | PASS |

## Remaining before NL launch

1. Close NLQ2-002 with a complete current 444-string pipeline run and rebuilt package.
2. Close the two NLQ2-003 false-green mutants and rerun the full packager under working PHP.
3. Complete and judge the Polylang Pro 12k×3 spike; no extrapolation.
4. Complete the current second-draft and glossary sweeps against the final authoritative POT.
5. Obtain native Dutch/legal or explicit founder final acceptance for public content.
6. Sign the launch list, run its Icecat coverage audit, and record D6/licensing acceptance.
7. Execute all blocked PHP checks on a host that permits the configured winget PHP binary.
8. Stop the paid RunPod resource when the drafting lanes finish.

## Environment and mutation notes

- Required pipeline commands updated generated localization evidence files; no repair was applied by QA.
- The sandbox denied cleanup of `.qa-r2-pytest-core/`, `.qa-r2-pytest-localisation/`, and `.qa-r2-pycache/`; these are untracked QA scratch directories created solely by the verification runs.

