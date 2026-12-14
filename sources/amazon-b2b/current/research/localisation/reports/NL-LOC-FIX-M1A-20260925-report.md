# NL-LOC-FIX-M1A-20260925 — destination-commerce presentation-rule fail-closed fix

**Lane:** 1 (Sonnet), defect fix, cause known.
**Finding fixed:** `research/localisation/qa/NL-LOC-M1-QA-20260925-verdict.md` A-HIGH-001 —
the destination-commerce validator did not fail closed on presentation-rule
identity. An offer with an unrecognized `presentation_rule_id` (or a known
rule id with a wrong/stale `presentation_effective_date`) skipped the INV-09
check entirely, so a producer could bypass founder D3's GB/NL `net_plus_vat`
rule while passing the storefront gate.

## What changed

- `scripts/oneshot/check_destination_commerce_contract.py:201-213` —
  `offer_violations` now always evaluates INV-09 against the full allowlisted
  tuple. It computes `rule_allowlisted = (presentation_rule_id == rule.rule_id
  AND presentation_effective_date == rule.effective_date)` and raises INV-09
  when `not rule_allowlisted OR price_presentation != table[destination]`.
  Previously the check only ran `if presentation_rule_id == rule.rule_id`,
  so an unknown id, or a correct id paired with a wrong date, produced no
  violation at all (fail-open).
- `config/exsel_destination_commerce_contract.json:134` — INV-09's rule text
  updated to document the fail-closed tuple check (documentation only; the
  `id` list used by `contract_problems()` was unchanged, so this is not a
  breaking schema edit).
- `tests/fixtures/destination_commerce_golden.json` — added 4 golden negative
  cases, each expecting exactly `["INV-09"]`:
  - `negative_presentation_unknown_rule_id` — Codex's exact repro: NL offer,
    `presentation_rule_id="UNRECOGNIZED"`, `price_presentation="all_inclusive"`.
  - `negative_presentation_wrong_effective_date` — known D3 rule id with
    `presentation_effective_date="1999-01-01"`.
  - `negative_presentation_nl_claims_all_inclusive` — allowlisted rule
    id/date, NL destination claiming `all_inclusive` instead of `net_plus_vat`.
  - `negative_presentation_de_claims_net_plus_vat` — allowlisted rule
    id/date, DE destination (table `'*'`) claiming `net_plus_vat` instead of
    `all_inclusive`.
- `tests/test_destination_commerce_contract.py`:
  - added 2 mutation cases to the existing offer-invariant parametrize list
    (`presentation_rule_id="UNRECOGNIZED"` and
    `presentation_effective_date="1999-01-01"`, both expecting `INV-09`).
  - added `test_presentation_rule_identity_fails_closed_codex_a_high_001`,
    which asserts all 4 new golden negative cases violate exactly `{"INV-09"}`.
  - the 4 new fixture cases are also exercised automatically by the existing
    `test_every_golden_case_meets_its_expectation` parametrize (it iterates
    `sorted(CASES)`).

Region side (`config/exsel_region_contract.json`,
`roadmap/phase2/amazon_own/ff-amz-region.php`,
`tests/test_region_bootstrap_contract.py`) was **not touched** — A-HIGH-001 is
entirely a destination-commerce-validator defect; the region contract's
`presentation_policy` table was already correct and the drift check already
cross-validates it against `presentation_rule` (`contract_problems()`,
unchanged). Those three files carry pre-existing uncommitted changes from
earlier in the session (git status at session start), not from this fix.

## Test results

- `C:/Python314/python.exe -m pytest tests/test_destination_commerce_contract.py tests/test_region_bootstrap_contract.py -q`
  → `120 passed, 1 warning in 0.42s` (warning is an unrelated pytest cache
  path collision on Windows, not a test failure).
- `C:/Python314/python.exe scripts/oneshot/check_destination_commerce_contract.py`
  → `DESTINATION-COMMERCE-CONTRACT OK schema=1.0 cases=12 offers=19 invariants=13`
  (was `cases=8 offers=15` before the 4 new negative cases).
- `C:/Python314/python.exe scripts/oneshot/check_region_contract_drift.py --shop-only`
  → `REGION-CONTRACT SHOP-PARITY OK sha256=81f8d221e7d51e6ef315e845472719b48c17e6f429279a2f6db8ad590cb376d0 bytes=15695`.
- `php -l` — not applicable; no PHP file was touched by this fix.

No git operations performed (per card scope: no git operations, no credential
files). Work is left as an uncommitted disk handoff for the Codex QA repair
loop per project CLAUDE.md.
