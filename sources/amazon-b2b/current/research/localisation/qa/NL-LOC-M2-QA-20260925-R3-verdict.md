# NL-LOC-M2 QA re-audit R3 — 2026-09-25

## Batch verdict

**APPROVE WITH AMENDMENTS** for an **uncommitted disk handoff only**.

NLQ2-002 and NLQ2-003 are resolved. The current source-POT pipeline contains 444/444 Dutch translations, the packaged catalogs match the theme copies, the three SEO-gate mutants are now killed, and a generated catalog placed at `languages/evil.php` is not exempted. The 1.1.0-dev ZIP is structurally and cryptographically sound, while both protected 1.0.4 artifacts remain byte-identical to HEAD.

This is **not deploy or NL-launch approval**. It is conditional on the bounded evidence gates listed below: the Polylang Pro 12k×3 run, current second-draft counts, glossary sweep, signed launch-list Icecat audit/D6 acceptance, and native/legal or founder content acceptance.

Active findings: **0 CRITICAL / 1 HIGH / 3 MEDIUM / 1 INFO**. Resolved findings: **6**.

Codex owns this verdict. Builder reports were treated as claims to verify. No code was fixed, no credential file was opened, and no pod or Icecat service was called.

## Finding disposition

| Finding | R3 status | Severity | Verdict |
|---|---|---:|---|
| NLQ2-001 | **RESOLVED** | HIGH → closed | R2 closure stands: 200 complete corpus cases, including all 66 original nl_NL G2 cases and the appended 25-case regression set; current receipt is 573/573. |
| NLQ2-002 | **RESOLVED** | HIGH → closed | Default selection is the 444-entry source POT. Two independent invocations reached 444/444, zero missing and all pre-compile stages deterministically. The configured winget PHP was denied by the host at compile, but the retained builder receipt records PASS 7/7 and the shipped PO/MO/l10n artifacts independently verify as 444-entry equivalents. |
| NLQ2-003 | **RESOLVED** | HIGH → closed | The real SEO gate passes; negated, inverted-comparator and removed-condition mutants all fail. A real `languages/nl_NL.l10n.php` catalog is exempt, while the same content at `languages/evil.php`, `languages/config.php`, or a nested path is not. Receipt: 286/286. |
| NLQ2-004 | **PENDING** | HIGH | Pro 3.8.9 + Polylang for WooCommerce 2.2.5 are present. The authoritative 12k×3 run is still running and was not awaited. The 300-product smoke is non-authoritative and contains an evidence-assembly `AttributeError`; the final run must exit cleanly and write complete evidence. |
| NLQ2-005 | **RESOLVED** | MEDIUM → closed | Destination-neutral `style.css` metadata is the live source and its Dutch catalog translation is present. |
| NLQ2-006 | **RESOLVED** | MEDIUM → closed | R2 closure stands: all 17 countries have at least three valid and three invalid cases; receipt 249/249. |
| NLQ2-007 | **PENDING** | MEDIUM | Code reads the current POT JSON, but the available artifacts still contain 423 rows; current 444-entry counts remain pending by instruction. |
| NLQ2-008 | **PENDING** | MEDIUM | Judged artifact remains `glossary-nl_NL-v1.csv`: 74 rows, 63 auto-pass, 11 needing review. The full sweep is still running by design. |
| NLQ2-009 | **RESOLVED** | MEDIUM → closed | Technical gates and DRAFT controls remain resolved. Publication remains conditional on `pending_native_legal_or_founder`. |
| NLQ2-010 | **PENDING** | MEDIUM | Launch list is unsigned; final launch-assortment Icecat audit and D6/licensing acceptance remain open by design. |
| NLQ2-011 | **NOT** | INFO | Exact winget PHP execution remains blocked by Windows `WinError 5: Access is denied`. This is a QA-host limitation, not a product failure. |

## NLQ2-002 — pipeline re-verification

- Command run twice with `EXSEL_PHP_BIN` set to the mandated winget PHP: `C:/Python314/python.exe scripts/localisation/run_theme_strings.py --locale nl_NL --register je`.
- Both runs selected `roadmap/phase2/amazon_own/theme2exsel/languages/theme2exsel.pot`, `source_kind=pot`, version `1.1.0-dev`, 444 entries.
- Both produced 444/444 translated, zero missing, 16/16 checker self-tests, zero check failures, and identical current output hashes after the first run.
- Both reached compile and then the host denied PHP process creation. Therefore Codex did not independently reproduce the final PHP-backed stage; the retained builder receipt records **PASS, 7/7**, including compile `php-ok`, 444 MO entries and 444 PHP messages.
- `scripts/localisation/locales/nl_NL/drafter_opus_nl_NL.jsonl` has 460 records; its last record is the destination-neutral style description translation.
- The QA-regenerated draft PO and copied theme PO have identical 444 entry maps. Their raw SHA differs only because `PO-Revision-Date` is `19:12` versus `19:03` UTC.
- Independent compiled-artifact checks against the copied theme PO: MO has all 444 translations with zero differences; rerendering l10n PHP produces an exact byte match with 444 messages.
- Theme/ZIP hashes:
  - PO `aaddb5ab0cc2349ee46a3c207abedf9ff334ecdd62511eac82c87b8e268b185c`
  - MO `19ae8bd646a260d34977e40fa22dab0531895ae252d521dad2685580cab0b1d2`
  - l10n PHP `640b0dcfe3396bce57338d9a7df892c7bb0159a65a375132bc729585cb2b5636`

## NLQ2-003 — false-green reality check

| Probe | Expected | Observed |
|---|---:|---:|
| Live `inc/seo.php` | gated | **true** |
| Negate `theme2exsel_show_prices()` | rejected | **false** |
| Change `$price > 0` to `$price <= 0` | rejected | **false** |
| Replace `$price > 0` guard with `true` | rejected | **false** |
| Real content at `languages/nl_NL.l10n.php` | exempt | **true** |
| Same content at `languages/evil.php` | rejected | **false** |
| Same content at `languages/config.php` | rejected | **false** |
| Same content at `languages/subdir/nl_NL.l10n.php` | rejected | **false** |
| Correct filename with function-bearing PHP | rejected | **false** |

The six relevant receipt checks are present and true: the live SEO check, all three mutation checks, and both l10n-path negative checks. `package_theme.py` also compiles under Python. These checks are load-bearing rather than receipt-only false greens.

## Package and protected-artifact verification

- 1.1.0-dev ZIP: 449,418 bytes; SHA-256 `b010eb094256b82a2a06ab5e9e0faf6cddf00c9ff4e427d191c9fa3d0d983734`.
- ZIP CRC passes; 57 entries are unique; all 56 embedded-manifest file hashes match; no manifest member is missing.
- Receipt SHA-256: `e5be3cfe3849ba422c2f3f95aedaf27aca18b6f01b594d3e9ca9ad24c7b0c13e`.
- Receipt: self-test 286/286, PHP lint 35/35, DMCC 573/573, smoke 20/20, 56 manifest files.
- Protected 1.0.4 ZIP: 365,548 bytes, SHA-256 `99fc4cd374228276cdc5c4bac88b08a452ef02206a721bcf5d1b8ec2e4ac9f4e`; Git blob equals HEAD.
- Protected 1.0.4 receipt: SHA-256 `422136c7134e793e67c9f71a57d3cd64199c48d9cc1c01e1667aff0f60684814`; Git blob equals HEAD.

## Per-slice verdicts

| Slice | R3 verdict |
|---|---|
| REGION-DRIFT | PASS |
| FIX-M1A | PASS |
| AMAZON-ALLOWLIST | PASS |
| THEME-G1 | PASS WITH PHP-HOST LIMITATION |
| THEME-G2 / M2A gate fix | PASS WITH PHP-HOST LIMITATION |
| THEME-G3 / metadata | PASS |
| THEME-G4 / packager | **PASS WITH PHP-HOST LIMITATION** |
| THEME-STRINGS / M2B+M2D | **PASS WITH PHP-HOST LIMITATION** |
| FIX-M1B | PASS |
| SECOND-DRAFT | INCOMPLETE — COUNTS PENDING |
| GLOSSARY | INCOMPLETE — SWEEP PENDING |
| CONTENT-DRAFTS / M2C | PASS WITH FINAL ACCEPTANCE PENDING |
| ICECAT-AUDIT | PASS WITH SIGNED-LIST GATE PENDING |
| POLYLANG PRO SPIKE | INCOMPLETE — 12k×3 PENDING, NOT FAILED |
| RUNPOD | PASS WITH STOP ACTION REMAINING |

## Required Polylang Pro 12k×3 proof

The authoritative re-run must produce a clean process exit and complete JSON evidence for all ten tests, without contradictory PASS lines after tracebacks. It must prove:

1. REST batch language assignment and complete en/nl/de translation groups, including all 12,000 DE products and translated variations.
2. Headless CSV import for 12,000 EN + 12,000 NL, with 9,000 variations, zero errors, and an idempotent second pass.
3. Shared SKU semantics across every product and variation group, per-locale lookup, duplicate rejection, and safe re-save.
4. One shared brand taxonomy, with the required production filter documented and active.
5. Correct variable-parent, child, localized attribute, price and stock linkage across all three locales.
6. Idempotent mixed-path updates with unchanged post counts, intact groups, expected price updates, and zero orphans/duplicate SKUs.
7. Bidirectional stock/price propagation and consistent WooCommerce lookup rows.
8. Correct self-canonical, en/nl/de/x-default hreflang, locale listings and one locale-correct WebSite JSON-LD node on sampled pages.
9. NL-only rollback that leaves EN/DE byte-identical, removes NL cleanly, produces 404s/no NL alternates, and restores every group/link.
10. At actual 12,000×3 scale: category p95 uncached ≤800 ms, cached ≤200 ms, product p95 ≤600 ms, search p95 ≤1,000 ms, authenticated admin p95 ≤2,000 ms, imports ≥300 products/min for every measured language/path, and three-language DB size ≤3× the single-language baseline.

## Bounded amendments before deploy or NL launch

1. Complete and judge the clean Polylang Pro 12k×3 evidence set above.
2. Rerun the second-draft lane against the current 444-entry POT and publish current counts/artifacts.
3. Complete the glossary sweep and adjudicate the final review queue; the 74-row interim file is not final acceptance.
4. Obtain native Dutch/legal review or explicit founder acceptance for the DRAFT content.
5. Sign the launch assortment and complete the final Icecat coverage audit plus D6/licensing acceptance.
6. Stop the paid RunPod resource when the drafting lanes finish.

The exact pipeline and full packager should also be replayed on a host that permits the configured winget PHP binary to reproduce the builder's 7/7 and 286/286 receipts. That is a reproducibility follow-up, not an additional product defect and not a blocker to this uncommitted disk handoff.

## Verification command results

| Command/check | Result |
|---|---|
| Exact winget PHP `-v` | BLOCKED: `WinError 5: Access is denied` |
| Default-source pipeline ×2 | 444 source entries, 444 translated, zero missing; deterministic pre-compile outputs; host-blocked at PHP-backed compile |
| Retained pipeline receipt | PASS 7/7, source POT, 444/444, compile `php-ok` |
| PO semantic comparison | PASS: 444 equal entry maps; raw difference is only revision timestamp |
| MO verification + l10n rerender | PASS: zero MO differences; 444-message PHP catalog exact byte match |
| Direct SEO mutants | PASS: live true; negated/inverted/removed all false |
| Direct l10n path mutants | PASS: real path true; `evil.php`, `config.php`, nested path and function-bearing content false |
| `python -m py_compile package_theme.py` | PASS |
| 1.1.0-dev ZIP CRC/manifest audit | PASS: 57 unique entries, 56/56 hashes |
| ZIP/theme language hash comparison | PASS: all three exact |
| 1.0.4 Git blob comparison | PASS: ZIP and receipt equal HEAD |
| Targeted `git diff --check` | PASS |
| Pending-state snapshot | Pro 12k×3 and 444-row second draft absent; glossary remains 74 rows; launch list unsigned |

## Environment and mutation notes

- The mandatory pipeline command refreshed generated localization QA outputs. The main compiled MO/l10n artifacts were preserved when PHP process creation failed; failed-attempt `.tmp` files were not treated as deliverables.
- Cleanup of the two exact failed-attempt files (`nl_NL.mo.tmp`, `nl_NL.l10n.php.tmp`) was denied by the execution policy, so they remain untracked under `research/localisation/theme-strings/`.
- No package was rebuilt by QA. The existing package and receipts were inspected in place.
- No git write command was run.
