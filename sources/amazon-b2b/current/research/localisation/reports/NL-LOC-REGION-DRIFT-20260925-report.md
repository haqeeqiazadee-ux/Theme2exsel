# NL-LOC-REGION-DRIFT-20260925: run report

Card: `.control-room/cards/NL-LOC-REGION-DRIFT-20260925.md`. Lane 2 (Opus). Nothing was committed and git state was not touched.
This closes the region-layer half of Codex NLQ-002, NLQ-003 and NLQ-004. It also lays down the §3.2 destination commerce contract skeleton.

## Which conversion setting is true

**True: conversion is enabled.** The evidence:

- Commit `711b6faf` (2026-08-22) set the shop JSON to `enabled: true` and shipped `ff-amz-fx.php`. That file converts catalogue prices for display only: ECB rates, fails closed to GBP after 72 h, and the charge stays in GBP.
- `functions.php:129` defines `FF_REGION_CONVERSION_ENABLED` as true *before* it requires the region file. So production already runs with conversion on.
- The `false` default in the region file only took effect when the file loaded on its own, which in practice means the test harness.

What was stale:

- The PHP default constant.
- Its comments.
- Four tests, which were already failing before this card.
- The generator `scripts/oneshot/generate_region_contract.py`, which still said `False`. The JSON had been hand-edited, even though its header says not to.

All of these now say true. The kill switch (define it `false` before the theme loads) still works and is exercised in the harness through `conversion_enabled: false`.

## What changed

### `roadmap/phase2/amazon_own/ff-amz-region.php`

**Header and constants**

- The header states the new authority (URL locale, destination and presentation mode) and the new cache rule.
- `:148`: `FF_REGION_CONTRACT_VERSION` is now 1.2.
- `:165`: `FF_REGION_CONVERSION_ENABLED` now defaults to `true`, with a truthful comment.
- `:168`: new constant `FF_REGION_DEFAULT_LOCALE = 'en'`.

**Presentation and locale**

- `:301` `ff_region_presentation_policy()`: a copy of the contract's `presentation_policy`, meaning the founder D3 table plus the default destination for each locale.
- `:340` `ff_region_locale_from_request($request_uri = null)`: reads the language from the URL prefix only (`/nl/`, `/de/` and so on; anything else gives `en`). The filter `ff_region_request_locale` can override it, and the result is re-checked against the locale list.
- `:365` `ff_region_polylang_locale()`: a filter adapter for Polylang's `pll_current_language()`. It is registered at `:1729`.
- `:395` `ff_region_price_presentation($country)`: the one place the table is read. It returns the mode, rule id, effective date and `authority=display_fallback`.

**Resolution and destination**

- `:640` `ff_region_bundle()` no longer takes or returns a language.
- `:697`: the cookie reader no longer reads `language`. Schema 1.1 blobs still validate, and their language field is simply ignored.
- The selectors (`:1345`, `:1428`) no longer have a language field.
- `:940`: the resolver's rank 4 (edge hint plus Accept-Language) is **suggestion-only**. With no cookie, the resolver returns the NEUTRAL bundle. The hint still feeds `ff_region_hint_bundle()` for the conflict prompt.
- `:963` `ff_region_destination()`: uses the confirmed country (ranks 1–3) if there is one, otherwise the locale's default destination. It never reads the hint.

**Cache**

- `:1604` `ff_region_request_carries_region_state()` returns true when the request has:
  - any of the five `exsel_region_*` cookies, judged as received (`cache_state` now records `key_present` and `blob_present`, so a poisoned request still counts),
  - a session override, or
  - a signed-in user.
- `:1638` `ff_region_public_cache_bypass_required()` returns exactly that. So it is **false with no cookie**.
- This is only safe because the no-cookie render no longer depends on the hint. Without that change it would have cached one visitor's location and currency for everyone. A test proves the render is identical across seven different hint variants.
- The vary on the bounded key is registered only when a response is cacheable.

### Contract and scripts

- **`config/exsel_region_contract.json`**, regenerated at schema 1.2:
  - adds `schema_migration`
  - removes `language` from the guest cookie, the bundle fields and the signup fields, and adds `legacy_ignored_fields`
  - renames `markets[].language` to `suggested_locale`
  - adds `presentation_policy`
  - adds `cache.public_cache_admission_rule`, `region_cookies` and `edge_requirement`
- **`scripts/oneshot/generate_region_contract.py`** was edited beyond the card's boundary. It generates the JSON, so leaving it alone would undo the fix the next time it runs. It now writes LF line endings.
- **`scripts/oneshot/check_region_contract_drift.py`**: new `shop_parity_failures()` checks that:
  - the JSON matches the generator output
  - the conversion setting agrees across the JSON, the region PHP and `functions.php`
  - the schema version matches
  - the presentation table and locale map match
  - the cookie fields match and contain no language anywhere

  There is a new `--shop-only` flag, and the output is still one receipt line.

### Tests and harness

- `tests/test_region_bootstrap_contract.py`: static tests rewritten to match the new truth.
- `tests/test_region_bootstrap_behavior.py`:
  - the tests for rows R-01 to R-06 now check the suggestion fields
  - the S0RB-R1 fallback-line tests (R1) are exercised through confirmed cookies, with conversion both on and off
  - the cache tests for rulings R9 and R15 (confirmed cookies still bypass) now use the new cache rule
  - new tests cover `/nl/` with a DE cookie, `/nl/` with no cookie, `/` with a GB cookie, a US cookie, other destinations, the legacy `language` field, parsing of the URL prefix, and shop-parity mutations
- `tests/php_harness/run_region_case.php`: new observation fields (locale, destination, presentation, suggestion, popover headline) and a `conversion_enabled` case option.

### New files

- `config/exsel_destination_commerce_contract.json`:
  - schema 1.0
  - money as integer minor units with an exponent
  - an envelope with `status`, `errors[]` and `offers[]`
  - the §3.2 offer fields plus `currency`, `exponent` and `presentation_effective_date`
  - the D3 presentation rule
  - invariants INV-01 to INV-13
- `scripts/oneshot/check_destination_commerce_contract.py`: the validator. It uses half-up integer rounding and checks the GTIN-14 check digit.
- `tests/fixtures/destination_commerce_golden.json` has 8 cases:
  - one envelope with offers for NL, GB, DE, FR, BE, AT, IE and US
  - reverse charge
  - pending B2B
  - stale FX (fails closed)
  - missing offer
  - envelope error
  - two negative cases
- `tests/test_destination_commerce_contract.py`: 50 tests, including a fuzz run over 1,000 random lines.

### Side effect

`reports/qa/s3p_payment_readiness.json` had one citation line renumbered (93 → 104). Its own generator rewrote it after the contract lines moved, as the s3p reproducibility test requires.

## Results

```
pytest region contract + behaviour + commerce: 251 passed in 12.69s   (baseline before card: 11 failed / 143 passed)
check_region_contract_drift.py --shop-only:    REGION-CONTRACT SHOP-PARITY OK sha256=81f8d221e7d5... bytes=15695
check_region_contract_drift.py:                REGION-CONTRACT DRIFT step=workspace-config ... (Passport copy, see blockers)
check_destination_commerce_contract.py:        DESTINATION-COMMERCE-CONTRACT OK schema=1.0 cases=8 offers=15 invariants=13
php -l ff-amz-region.php / run_region_case.php: No syntax errors detected (PHP 8.3.33)
tests/test_s3p_payment_presentation.py:        244 passed, 1 failed (pre-existing: .codex-temp/.../c0/microcopy.md missing)
```

## Blockers and follow-ups

1. **The full drift check stays red.**
   - The Passport copy (`yousell-admin-main-deploy-20260521/src/lib/region/exsel_region_contract.json`) was already stale before this card (`enabled: false`) and is outside this card's boundary.
   - Its owner lane needs to copy in the new shop bytes (sha256 `81f8d221…`).
   - Passport code that reads `language` or `markets[].language` needs checking before it is re-synced.
2. **PHP runtime.**
   - The vendored `.codex-temp/tools/php/php.exe` crashes: exit code 0xC0000135, a missing DLL. This was already the case and has nothing to do with this card.
   - Run the behaviour tests with `EXSEL_PHP_BIN` set to the winget `php.exe`, or from a shell that has `php` on PATH.
   - pytest was installed into `C:/Python314` for this run.
3. **Edge cache rule.** The edge must not serve the public no-cookie cache entry to requests that carry region cookies (for example, LiteSpeed's "Do Not Cache Cookies" set to the five cookie names). PHP alone cannot enforce this.
4. **The suggestion no longer appears in cacheable HTML.** The hint-based suggestion has to come back through an uncached channel (an edge fragment or a client call). Until then, anonymous visitors see the neutral suggestion and the selector.
5. **Stale text outside this card's boundary:**
   - `ff-amz-payment-presentation.php:189` reads `$bundle['language']`. It safely falls back to `en` today, but should call `ff_region_locale_from_request()`.
   - The comment in `functions.php:116` still says schema 1.0.
   - The approved copy `region.control_label` still says "language" and needs a C0 copy revision.
6. **Currency label when rates are stale.** `display_currency` does not check how fresh the FX rate is. If the rates go stale, the popover can say "EUR" while `ff-amz-fx.php` falls back to GBP. This was already the case, and the fix belongs to ff-amz-fx.
7. **The commerce contract is a skeleton only.** amazon-b2b must implement the producer side and certify it. The golden amounts, VAT IDs and place-of-supply labels are synthetic and are not tax rulings.
