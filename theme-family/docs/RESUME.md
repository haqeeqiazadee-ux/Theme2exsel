# Resume checkpoint

- **State:** complete for local implementation; PARTIAL_WITH_BLOCKERS overall (see IMPLEMENTATION-REPORT.md). Branch `codex/theme-family-variants`, local commit only, not pushed.
- **Re-verify everything:**
  - `python theme-family/tools/verify_reference.py`
  - `python theme-family/tools/validate_variants.py --all`
  - `python -m unittest discover -s theme-family/tests -p 'test_*.py'`
  - `python theme-family/tools/build_packages.py --all`
  - `python theme-family/tools/verify_packages.py --all`
  - `python theme-family/tools/run_inherited_harnesses.py`
  - `python theme-family/tools/browser_check.py`
  - `python theme-family/tools/check_whitespace.py` (after `git add`)
- **After editing a profile:** run `tools/sync_variants.py` (regenerates the children and the plugin copies), then `tools/build_ledgers.py` if the module inventory changed, then `build_packages.py`.
- **After QA round 1:** all six c14fc14 findings fixed with regression tests (QA-RESPONSE-c14fc14.md); awaiting a Codex runtime re-run.
- **After QA round 2:** dda2089 findings fixed (QA-RESPONSE-dda2089.md). Add `python theme-family/tools/compat_inventory.py` to the re-verify list.
- **Next steps, in order:**
  1. Codex QA with a WordPress runtime (recipe in TEST-RESULTS.md).
  2. Fix whatever the runtime finds; the most likely areas are WooCommerce page templates under family children and REST cookie auth.
  3. Founder decisions per DECISIONS-AND-BLOCKERS.md.
  4. Backend owners publish and verify contracts. Only then set endpoints, and only on staging.
- **Known gaps to pick up:**
  - P6 Urdu covers interface strings only.
  - P7 case studies and the claims register are empty by design.
  - The P4 report worker must create `t2xb_file` records (meta `_t2xb_site`, `_t2xb_path`) for downloads to appear.
  - The price-presentation harness baseline (202/247) is pre-existing and is not addressed.
