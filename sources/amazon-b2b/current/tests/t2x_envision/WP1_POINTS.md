# WP1 brief-point coverage

All names below are in test_strategy_bands.py. New behavior was written before implementation; unchanged arithmetic and adapter contracts remain regression tests.

| Point | Test(s) |
|---|---|
| B004 | `test_b004_b009_b057_hand_vectors` |
| B005 | `test_b005_route_and_upi_gaps` |
| B005 (WP6) | `spine-pricing.test.mjs`: `b005 real H04 writer contract` (WP1 H04 metadata/plan producer dependency); `test_wp6_channel_fees.py::test_b005_*`; native `b005` Evaluation/profile/H04 handoff cases; PG `b005 PostgreSQL H04 channel facts reach floor and band runs without H13 leakage` (controller execution pending) |
| B006 | `test_b006_b007_b058_b066_b067_gp_arithmetic_ignores_runner_deductions` |
| B007 | `test_b006_b007_b058_b066_b067_gp_arithmetic_ignores_runner_deductions` |
| B008 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B009 | `test_b004_b009_b057_hand_vectors` |
| B013 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B014 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B015 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B016 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B017 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B034 | `test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route` |
| B057 | `test_b004_b009_b057_hand_vectors` |
| B058 | `test_b006_b007_b058_b066_b067_gp_arithmetic_ignores_runner_deductions` |
| B059 | `test_b059_paypal_and_card_costs_in_floor_not_at_checkout`, `test_b059_b062_bank_discount_headroom` |
| B060 | `test_b060_fx_conversion_cost_added_when_currency_differs`, `test_b060_unknown_settlement_currency_cannot_silently_skip_conversion` |
| B061 | `test_b061_rates_carry_their_source` |
| B062 | `test_b062_bank_transfer_costs_nothing`, `test_b059_b062_bank_discount_headroom` |
| B064 | `test_b064_denominator_and_grid` |
| B065 | `test_b065_all_q_nonmonotonic_and_clean` |
| B066 | `test_b006_b007_b058_b066_b067_gp_arithmetic_ignores_runner_deductions` |
| B067 | `test_b006_b007_b058_b066_b067_gp_arithmetic_ignores_runner_deductions` |
| B068 | `test_b068_duty_only_when_recorded` |
| B069 | `test_b069_keepa_optional_freshness`, `test_b069_cli_refresh_reuses_adapter_with_versioned_freshness` |
