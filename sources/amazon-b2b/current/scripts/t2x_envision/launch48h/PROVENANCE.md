# Provenance

- Source: `C:\q\ads48qa` (local-only git repo, no remote)
- Source HEAD copied: `0d4d6ead09c5100c2abc85b3726d765cfae129ab`, 9 commits
- Full history: bundle `G:\Unpushed-Repos-2026-11-27\ads48qa.bundle` (same HEAD), plus branch
  `archive/local-ads48qa-20261127`.
- Imported 2026-11-28 as a curated plain copy, per the Codex merge review
  `C:\Users\PC\skill-webhook\pc-maintenance\codex-result-merge-local-repos-r1.json`.

## Excluded
- `.gitattributes` (`* -text`). In a subfolder it would mark every file here as binary. It is replaced by text/eol=lf
  rules.

## Changed on import
- `dynamic/dyn_config.json`: `spreadsheet_id`, `ad_list.dir` and `certified.path` were removed. They now live in the
  git-ignored `dynamic/dyn_config.local.json` (template `dyn_config.local.example.json`).
- `dynamic/ads_engine.py`:
  - Repo-relative imports and paths (`scripts/t2x_envision`, `scripts/cloud`, `reports/t2x_envision/set_prices`, the
    hourly scope).
  - `load_cfg` merges the local file over the tracked rules, and `save_local_cfg` keeps a new control sheet ID out of the
    tracked file.
  - The tier lane folder is `LAUNCH48H_TIER_DIR`, which is required and fails closed.
  - An unused import was removed.
- `dynamic/google_ads_script.js`: the control Sheet ID is a placeholder, and the script refuses to run until the ID is
  pasted in Google Ads.
- `dynamic/launch_engine.py`: the interpreter, hidden runner and UK route come from the environment; the engine and the
  working folder are this checkout's. It is wrapped in `build_cmd`/`main`, so importing it runs nothing.
- `hourly_freeze.py`: imports the repo's `scripts/t2x_envision` instead of `E:/t2x-env`. Docstring updated.
- `build_editor_from_control.py`: repo-relative import and config through `ads_engine.load_cfg`. A one-line statement
  was split (lint).
- New `test_launch48h.py` (8 offline tests), `.gitignore`, `.gitattributes`, `README.md`, this file.
- The live scheduled tasks are untouched; see README.md.

## Synced after import
- 2026-12-01, UPI M13b (Meta feed item id): the live engine at `C:\q\envision-48h-launch\dynamic\ads_engine.py` changed on
  2026-11-30 (store read adds `sku`; `item_id()` = live Woo SKU verbatim, else Woo product id; the scope-file SKU map was
  removed). The same diff is ported here; receipt `m13b_receipt.json` (before/after hashes, backup, revert). The other three
  `dynamic/` files are unchanged since import.
