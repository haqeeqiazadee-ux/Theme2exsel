# QA notes — theme2exsel suite

## Codex review history (companion plugin)

| Round | Commit | Verdict | Scope of findings |
|---|---|---|---|
| 1 | working copy | REJECT | 3 P1 plugin (Store API price leak, pay_for_order bypass, packager relocation) |
| 2 | 2778c03 | REJECT | 2 P1 plugin (Store API price_range/filters, order-pay route) |
| 3 | b001acd | REJECT | 2 P1 plugin (variation price via AJAX, admin-ajax order-pay bypass) |
| 4 | 0a9868b | REJECT | 1 P1 + 1 P2 plugin (theme-independent hiding, subdirectory order-pay) |
| 5 | 217bfc2 | REJECT | 1 P1 plugin (classic price filters/widget) + 1 P2 probe |
| 6 | 56dd7f4 | REJECT | 2 P1 + 1 P2 plugin (block price paths) |
| — | 8ccc4a8 | — | design change: fail-closed hidden prices at the WooCommerce data layer (BUILD-SPEC §9) |
| 7 | 8ccc4a8 | REJECT | 1 P2 plugin (price-sort callback) + 2 P2 probe |
| 8 | 3fed649 | REJECT | 3 P2 probe; no plugin findings |
| 9 | a7cc87e | REJECT | 4 P2 probe; no plugin findings |
| 10 | e79cded | REJECT | 3 P2 probe; no plugin findings |
| 11 | c63c5ac (code = f53370a) | plugin ACCEPT, probe ACCEPT | 1 P3 probe (follow-up list) |

## Controller ruling, 1 December 2026 — split verdicts from round 11

Ruling by the Master Controller session (founder-delegated, CLAUDE.md rule 10), after the plugin had no P1/P2 for
three straight rounds (8, 9, 10) and every finding since round 8 was on the test probe:

- From round 11, Codex gives two verdicts: `plugin_verdict` (shipped plugin code) and `probe_verdict` (test tooling).
- A probe finding counts as P1/P2 only when Codex cites the concrete WordPress / WooCommerce / plugin / theme code
  path that emits the missed serialisation on this store; otherwise it is P3 and goes to the follow-up list below.
- Merge `review/round8` to `main` when `plugin_verdict` is ACCEPT with no P1/P2 AND the full canary probe passes on
  the same commit. A probe P1/P2 with a cited real output path still blocks.
- The probe keeps iterating to a clean ACCEPT after the merge, as a follow-up PR, with no round cap.
- No deploy: the D-E3 theme deploy stays held.

## Probe follow-up list (P3)

- Y1 (round 11, P3): exponent notation glued to a currency code (`GBP7.3147e2`, `7.3147e2GBP`) is not matched; Codex
  identified no WordPress / WooCommerce / plugin / theme code path that emits it. Fix: currency-aware boundaries on the
  exponent matcher plus combined fixtures.
