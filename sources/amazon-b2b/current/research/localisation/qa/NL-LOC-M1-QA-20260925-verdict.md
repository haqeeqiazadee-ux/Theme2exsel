# NL-LOC-M1-QA-20260925 — Codex independent verdict

**Authority:** Codex final QA  
**Executed:** 2026-09-25  
**Overall:** **PASS WITH FIXES** for both slices. No code was fixed, no credentials were opened, and git state was not mutated.

## Per-slice verdicts

| Slice | Verdict | Syntax | Semantic | Logic | Security | Business relevance |
|---|---|---|---|---|---|---|
| A — region-runtime drift fix + destination-commerce skeleton | **PASS WITH FIXES** | PASS WITH INFRA LIMITATION | PASS WITH FIXES | PASS WITH FIXES | PASS | PASS WITH FIXES |
| B — `nl_NL` theme-string pipeline | **PASS WITH FIXES** | PASS WITH INFRA LIMITATION | PASS WITH FIXES | PASS WITH FIXES | PASS | PASS WITH FIXES |

The PHP limitation is host-enforced: `EXSEL_PHP_BIN` was set to the discovered WinGet PHP 8.3 binary, but this sandbox denied reading/executing that AppData package. Python syntax, static contracts, generated PHP structure, and every non-PHP gate were independently checked. This is not represented as a PHP PASS.

## CRITICAL/HIGH findings

| ID | Severity | Slice | Finding | Required fix |
|---|---|---|---|---|
| A-HIGH-001 | HIGH | A | The destination-commerce validator does not fail closed on presentation-rule identity. An NL offer mutated to `presentation_rule_id="UNRECOGNIZED"` plus `price_presentation="all_inclusive"` returns no violations. A known D3 rule with `presentation_effective_date="1999-01-01"` also returns no violations. This permits a producer to bypass the founder's GB/NL `net_plus_vat` rule while passing the storefront gate. | Require an allowlisted `(presentation_rule_id, effective_date, table)` tuple. For schema 1.0, require the exact D3 rule id and effective date; fail unknown rules until a versioned rule is added with tests. |
| B-HIGH-001 | HIGH | B | The rejected TM override `Add to quote list` → `In offertelijst` is not a verb-first CTA, directly contradicting founder D1 and the style guide. It affects both quote buttons and is quoted by two help strings. | Use a natural verb-first label such as `Zet op offertelijst`, update the dependent help strings, and rerun the full pipeline/native review. |

No CRITICAL findings.

## Remaining issue ledger

| ID | Severity | Slice | Finding | Required fix / disposition |
|---|---|---|---|---|
| A-MED-002 | MEDIUM | A | A non-identity FX timestamp after `generated_at` is accepted (`future_fx_timestamp []`). | Reject future FX timestamps, with a bounded clock-skew allowance if needed, and add boundary tests. |
| A-FOLLOWUP-003 | FOLLOW-UP | A | The edge must keep cookie-bearing requests off the shared no-cookie cache entry, and the IP suggestion needs an uncached channel. | Correctly documented in the contract/report and pinned by shop-side tests; retain as deployment acceptance work. Not silently lost. |
| A-FOLLOWUP-004 | FOLLOW-UP | A | `ff-amz-payment-presentation.php` still reads the removed bundle `language` field and therefore falls back to English. | Replace it with URL-locale authority before `nl` becomes `reviewed_native`; currently fail-safe because only `en` is launch-approved. |
| B-MED-002 | MEDIUM | B | The pipeline is semantically idempotent but not byte-deterministic across a UTC minute: `PO-Revision-Date` changes, cascading into `.po`, check JSON, `.mo`, `.l10n.php`, and receipt hashes. | Derive revision time from a reproducible input/build timestamp (for example `SOURCE_DATE_EPOCH`) or exclude volatile metadata from reproducible deliverables. |
| B-MED-003 | MEDIUM | B | The stratified 60-string review found eight additional entries needing native edits: one legal sentence drops the second finite verb; two VAT/display sentences are literal or awkward; five admin labels use unnatural noun strings (`Titel tegel`, `Regel tegel`, `Achtergrondkleur tegel`, `Link tegel`, `Kop kolom`). | Native-review and correct these entries; rerun checks and round-trip compilation. |

## Slice A assessment

- Conversion truth is aligned: contract, generator, region default, and `functions.php` all say enabled; `ff-amz-fx.php` remains catalogue-display-only and GBP-charge-preserving.
- URL prefix is the only in-slice locale input. Bundle/cookie/selector contain no language authority; edge and `Accept-Language` are suggestion-only. The Polylang hook result is allowlist-validated.
- Founder D3 matches exactly in JSON and PHP: GB/NL `net_plus_vat`, US `us_tax_breakdown`, default `all_inclusive`; `ff_region_price_presentation()` is the sole PHP table reader.
- Public cache bypass is false only without any region cookie, session override, or signed-in account. The no-cookie rendered bundle is hint-independent.
- The contract contains integer minor units/exponent, item/shipping/total split, envelope errors, presentation metadata, 13 invariants, eight required destinations, reverse-charge, pending-B2B, stale-FX, missing-offer, error-envelope, and half-up tests.
- `generate_region_contract.py` and the harness extension are necessary. `reports/qa/s3p_payment_readiness.json` changed only one citation line (`93` → `104`), with no semantic readiness change.
- Pre-existing cross-repo drift is proven: pre-card `HEAD` shop schema 1.1 already had conversion `true`; Passport schema 1.1 remains `false`. `--shop-only` runs generator/PHP/schema/presentation/cookie parity and skips only Passport byte equality.

## Slice B assessment

- Two isolated full runs exited 0. Same-minute outputs were identical except the receipt timestamp; a cross-minute rerun proved the volatile `PO-Revision-Date` cascade described in B-MED-002.
- `check_po.py --selftest`: 15/15 defects caught, no false positive; full check: 423 translated, 0 failures, 19 warnings, one disclosed waiver, 109 flagged, pofilter 0 issues.
- Independent all-entry proof: 423 POT = 423 PO = 423 MO = 423 WordPress PHP messages; zero placeholder, HTML, plural, MO, or PHP message mismatches. The PHP file has the WordPress 6.5+ `return array(... 'messages' => array(...))` shape and context keys use `ctx\x04msgid`.
- The 109 flagged-string classifications are correctly overlapping: 15 presentation-bound VAT, 20 VAT mentions, 8 UK-bound, 14 legal, 3 Woo labels, 8 source i18n defects, 35 fragments. The review brief routes theme/content defects to the theme owner and legal wording to counsel.
- Deviation rulings: +6-character floor **accepted**; one disclosed `Vraag een medewerker` waiver **accepted pending staging/native review**; `SKU` → `Art.nr.` **accepted**; quote-list TM override **rejected** by B-HIGH-001.
- Security: no secrets, credential reads, paid/network calls, shell interpolation, or writes outside the declared output/config roots. The current review CSV contains zero formula-prefixed cells.

## Verification receipts

- `C:/Python314/python.exe -m pytest ... -q` — **HOST-BLOCKED / exit 1:** `125 failed, 126 passed in 11.92s`; all 125 failures are PHP behaviour tests unable to execute the WinGet binary. Supplementary non-PHP contract suites: `113 passed in 0.59s`.
- `check_region_contract_drift.py --shop-only` — `REGION-CONTRACT SHOP-PARITY OK sha256=81f8d221e7d51e6ef315e845472719b48c17e6f429279a2f6db8ad590cb376d0 bytes=15695`.
- `check_region_contract_drift.py` — expected **exit 1**: `REGION-CONTRACT DRIFT step=workspace-config shop_sha256=81f8d221e7d51e6e passport_sha256=778fa60876aa17b6`.
- `check_destination_commerce_contract.py` — `DESTINATION-COMMERCE-CONTRACT OK schema=1.0 cases=8 offers=15 invariants=13`.
- WinGet `php -l ff-amz-region.php` — **HOST-BLOCKED / exit 1:** `Access is denied`; no PHP syntax PASS claimed.
- `run_theme_strings.py --locale nl_NL --register je` run 1/run 2 — both `[run] verdict=PASS locale=nl_NL stages=7/7`; each reported 423 translated, 0 failures, pofilter on/0, 423 MO and 423 PHP messages. Isolated PHP subprocess was unavailable under host policy.
- `check_po.py --selftest` — `[check-selftest] cases=15 caught=15 missed=0 clean_control_failures=0`.
- `python -m py_compile` — `PY_COMPILE touched_py=14 exit=0`.
- Prompt validator — `PASS 111/111 (100.0%)`.
- Independent helper — `INDEPENDENT-I18N pot=423 po=423 mo=423 php_messages=423 parity_problems=0 mo_problems=0 php_problems=0 php_shape=ok sample=60`.
- ZIP POT proof — `bytes=43379 sha256=a44c0ea00327f55092917ac29c3f2b305d688e26bf310daf9f763035b9aeeadb msgid_lines=424`.
- Scoped `git diff --check` — exit 0.

## Record files

- `research/localisation/qa/NL-LOC-M1-QA-20260925-verdict.md`
- `research/localisation/qa/NL-LOC-M1-QA-20260925-verdict.json`
- `research/localisation/qa/nl_loc_m1_qa_helper.py`

