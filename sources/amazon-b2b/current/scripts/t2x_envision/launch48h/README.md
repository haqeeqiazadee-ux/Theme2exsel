# Envision 48-hour launch: price freeze and ads engine

This is the repository copy of the Envision 48-hour ad test tooling. It was imported 2026-11-28 from the local-only repo
`C:\q\ads48qa`; see PROVENANCE.md. It is meant to become the canonical copy, but the live scheduled tasks have NOT been
repointed (see the last section).

| File | What it does |
|---|---|
| `hourly_freeze.py` | Hourly Set Prices entry during the test window. Outside the window it runs exactly `set_prices_hourly`. Inside it, the frozen store ids (`freeze.json`) are left out except in the morning reprice hours. |
| `dynamic/ads_engine.py` | Hourly ads decision engine. It decides include/exclude per product with reasons and an affordable max CPC, then with `--execute` writes the control sheet tabs and moves the ads-* product tags. Read-only without `--execute`. |
| `dynamic/google_ads_script.js` | The Google Ads script that reads `google_control` and builds, pauses and bids the ad groups. |
| `dynamic/launch_engine.py` | Scheduled-task entry for the engine (hidden runner + UK route). Passes `--execute` only while the marker file `dynamic/EXECUTE_OK` exists (git-ignored); without it the hourly run is read-only and still writes its receipt. Hold again by renaming the marker, never deleting it. The marker is a write gate, not a kill switch: rows already in `google_control` stay as published, so pausing live ads means pausing them in the Google Ads account. |
| `dynamic/s0_stop.py` | S0 operating stop for the Google pilot, in EUR (the Ads account 273-108-6984 bills in EUR): cap = the EUR 500 seed read from `ten_to_one`, so no second limit exists; stop = cap / divisor = EUR 454; the EUR spent before the pilot (`ten_to_one.committed_pre_seed_eur`, EUR 8.75) is added. Fails closed on unknown cost or bad config; only removes products, never enables any. Config: `pilot` in `dyn_config.json`. |
| `dynamic/ten_to_one.py` | Founder's spend rule (R14 replaced, 2 Dec): net margin is the measure; EUR 500 seed, R22: only Google brand exact-match is cleared (EUR 5 a day; generic search and Meta stay off); tranche 1 = EUR 150 over 30 days at EUR 5 a day; the other EUR 350 is released only when tranche 1 has qualified enquiries at or under the plan's maximum cost each; after the seed, paid marketing may use at most 10% of net margin already booked; a product at EUR 15 with no qualified enquiry is paused. Currency: every limit is EUR against the EUR the account reports; GBP net margin is converted to EUR only for the 10% allowance, at `gbp_per_eur` with its `gbp_per_eur_date` (no default, arming refused while either is missing). `committed_pre_seed_eur` (EUR 8.75, campaign G1 Trade IT & print, 25 Nov to 1 Dec 2026) is inside the seed and counts in every stop. Reads `dynamic/return_ledger.json` (git-ignored; `scripts/marketing/ledger.py engine_ledger()` writes its content). Stale, missing or future-dated ledger, an account that does not report (Meta included), non-finite numbers, an invalid config or a missing `gbp_per_eur` all fail closed. Stops fire at 90% of each limit (`halt_at_fraction`), because spend between hourly runs is only bounded by the campaign daily budgets in the Google Ads account, which must be at or below the daily cap. `python ten_to_one.py --demo` shows each rule firing on test data. Nothing is armed until `tranche_start_utc` and `gbp_per_eur` are set. |
| `build_editor_from_control.py` | One-shot Google Ads Editor CSV from the `google_control` tab. |

The pricing code itself is the repo's own `scripts/t2x_envision` (`moq_sync`, `set_prices_hourly`, `live_ops`), imported
relative to these files.

## Configuration

| Where | Key | Notes |
|---|---|---|
| `dynamic/dyn_config.json` (tracked) | rules: routes, demand, money, CPC caps, segments | No IDs and no local paths. |
| `dynamic/dyn_config.local.json` (git-ignored; copy `dyn_config.local.example.json`) | `spreadsheet_id` | The ads control sheet. `--execute --init` creates one and writes the ID here, never to the tracked file. |
| same | `ad_list.dir` | Folder holding `envision_active_products_profit_*.xlsx`. Required: the engine stops if it is missing. |
| same | `certified.path` | `certified_pages.json` from the data-integrity session. A missing value means new pages are held (fail closed). |
| environment | `LAUNCH48H_TIER_DIR` | The tier-pricing lane folder (`*_scope.json`). Required: the engine stops instead of running a smaller universe. |
| environment | `LAUNCH48H_PLANS_DIR`, `LAUNCH48H_HOURLY_SCOPE` | Optional. Defaults: `reports/t2x_envision/set_prices` and `scripts/t2x_envision/set_prices_hourly_scope.json`. |
| environment | `LAUNCH48H_PYTHON`, `LAUNCH48H_PYTHONW`, `LAUNCH48H_HIDDEN_RUNNER`, `LAUNCH48H_VIA_UK` | Required by `launch_engine.py` only. |
| Google Ads editor | `SHEET_ID` in `google_ads_script.js` | Paste the control sheet ID there, not in the repository. The script refuses the placeholder. |

## Tests (offline, not in CI)

```
python -m pytest -q scripts/t2x_envision/launch48h      # 8 tests: no IDs/paths in source, config merge, scope, freeze window, launcher
```

## Live tasks (not changed by this import)

The live Envision-Hourly-Pricing and ads-engine tasks still run the original copies in `C:\q\envision-48h-launch`, and the
pricing runs from its own checkout. Repointing Envision-Hourly-Pricing (and the ads-engine task) at this folder is a
separate, later step. Before it, create `dynamic/dyn_config.local.json`, set the environment variables above and run the
engine once without `--execute`. Do not delete the current scheduled copy first.
