> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# NL-LOC-AMAZON-ALLOWLIST-20260925: run report

Card: `.control-room/cards/NL-LOC-AMAZON-ALLOWLIST-20260925.md`. Lane 1 (Sonnet).
No git operations performed; nothing committed.

## What this closes

Founder-approved counsel position 4
(`.control-room/founder-actions/NL-LOC-decisions-20260925.md`, strategy sec 4.3):
Amazon-derived data reaching the storefront is limited to identifiers
(ASIN/GTIN/EAN/brand/MPN) and price/rank/availability signals. All Amazon
text and media (title, bullets, description, A+ content, images, videos,
reviews, Q&A, rating text) must be dropped before storage in any
storefront-bound table, with per-row provenance and a failing test if a
non-allowlisted field reaches the payload.

## Files changed

- `scripts/storefront_guard/allowlist.json` (new) — `rule_version =
  AZ-ALLOW-2026-09-25-v1`; `amazon_sources` = amazon/keepa/rainforest/apify;
  `allowed_fields` = identifiers + price/rank/availability; `deny_patterns` =
  title, bullet*, description, feature*, image*, media*, video*, review*,
  rating_text, qa*, aplus*, brand_story*.
- `scripts/storefront_guard/amazon_allowlist.py` (new) — `filter_amazon_fields
  (record, source) -> (allowed_record, provenance)` at
  `scripts/storefront_guard/amazon_allowlist.py:105`. Fail-closed: only
  `allowed_fields` survive for an Amazon-derived `source`; every other source
  passes through unchanged (`:118-125`). Provenance carries `source`,
  `rule_version`, `timestamp`, `dropped_fields` (names only, never values)
  and `dropped_count` (`:148-158`). `_guard_deny_patterns` (`:71-79`)
  self-checks the config at call time, mirroring the must-block/must-keep
  guard pattern already used in `rtw_payload.py`.
- `scripts/storefront_guard/scan_payload.py` (new) — CLI reading JSON or CSV
  storefront payloads; exit 0 clean, 1 on a denied Amazon-sourced field, 2 on
  usage/read error.
- `scripts/oneshot/ranked_to_woo.py` — one guarded call site. Import added at
  `:39`. Guard wired at `:236-240`: the Rainforest (Amazon-sourced) row
  `rf` is passed through `filter_amazon_fields(rf, "rainforest")`
  immediately after fetch and before `build_payload(ident, ic, rf)` (`:240`),
  which is the point that turns provider dicts into WooCommerce product
  fields. The Icecat row `ic` (manufacturer-sourced) is never guarded.
  Per-row provenance is now recorded on `item["storefront_guard"]` (`:251`).
- `tests/test_storefront_amazon_allowlist.py` (new).

## Tests (23 total, all passing)

- Allow/deny matrix: `test_amazon_sources_are_guarded` (line 64),
  `test_non_amazon_sources_pass_untouched` (73), `test_is_amazon_source_matrix`
  (80), `test_every_allowed_field_is_an_identifier_or_price_rank_availability_signal`
  (88).
- Provenance shape: `test_provenance_never_carries_dropped_values` (102),
  `test_provenance_required_shape` (111), `test_filter_amazon_fields_rejects_non_dict_record`
  (124).
- `scan_payload.py` CLI: `test_scan_cli_fails_on_leaked_title` (139, leaked-title
  fixture, asserts exit 1), `test_scan_cli_passes_on_clean_payload` (151, clean
  fixture, asserts exit 0), `test_scan_cli_supports_csv` (164),
  `test_scan_cli_usage_error_on_missing_file` (175).
- Static call-site gate: `test_ranked_to_woo_wires_the_guard` (183) — greps
  `ranked_to_woo.py` for the import and the `filter_amazon_fields(rf` call, and
  asserts it runs before `build_payload(ident, ic, rf)`.

## Verification run

```
C:/Python314/python.exe -m pytest tests/test_storefront_amazon_allowlist.py -q
  -> 23 passed
C:/Python314/python.exe -m py_compile scripts/storefront_guard/amazon_allowlist.py \
  scripts/storefront_guard/scan_payload.py scripts/oneshot/ranked_to_woo.py \
  tests/test_storefront_amazon_allowlist.py
  -> PY_COMPILE_OK
C:/Python314/python.exe scripts/oneshot/ranked_to_woo.py --help
  -> usage printed, imports clean
C:/Python314/python.exe scripts/oneshot/ranked_to_woo.py --self-test
  -> {"self_test": "pass", "spec_names": ["IP Rating"]}
```

## Behavioural note for the founder

Before this change, `build_payload()` in `rtw_payload.py` used Rainforest
(Amazon-sourced) `specs_json`, `feature_bullets_json`, `description` and
`images_json` as a fallback/lead source for `ff_specs`, `ff_bullets`,
`ff_description` and `ff_gallery_all` on live WooCommerce PDPs. With the
guard wired, those Amazon-sourced fields are stripped before `build_payload`
ever sees them, so those sections now build from Icecat (manufacturer,
licensed for redisplay) alone when Rainforest was the only source. This is
the intended effect of the ruling, not a side effect — it was previously the
exact practice counsel flagged. Identifiers and price/rank fields
(`asin`, `ean`, `brand`, `gtin`, `model_number`, `buybox_price`,
`bestsellers_rank_json`) still flow through for internal use.
