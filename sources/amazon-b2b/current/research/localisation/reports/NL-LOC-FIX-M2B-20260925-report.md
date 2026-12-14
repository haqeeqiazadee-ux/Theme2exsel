# NL-LOC-FIX-M2B-20260925 report

Card: `.control-room/cards/NL-LOC-FIX-M2B-20260925.md`. Lane 1 (Sonnet), causes known.

## NLQ2-002 — stale localisation input (FIXED)

Root cause: `scripts/localisation/common.py` `DEFAULT_ZIP` pointed at `dist/theme2exsel-1.0.4.zip`
(423 msgids); a no-argument run silently overwrote the current 444-entry PO/MO/l10n outputs.

Fixes (file:line references are post-fix line numbers):
- `scripts/localisation/common.py:20-34` — added `DEFAULT_POT` (theme SOURCE pot,
  `roadmap/phase2/amazon_own/theme2exsel/languages/theme2exsel.pot`), `THEME_STYLE_CSS`,
  `POT_STATE_FILE`, `theme_version()`, `version_key()`, `atomic_write_bytes()`,
  `atomic_write_text()`.
- `scripts/localisation/extract_pot.py` — rewritten. Default source is now the theme SOURCE
  pot, never a zip (`main()` around line 135-140). `--pot` beats `--zip` if both given
  (line 135-140). Regression gate (`check_regression`, line 89-105) refuses (non-zero exit,
  no writes) a lower msgid count or lower theme version than `pot-current.json`'s last
  recorded run, unless `--allow-regression`. Output + state file are written atomically
  (`extract()`, line 108-123) via `common.atomic_write_text`.
- `scripts/localisation/compile_po.py:101-144` — `.mo`/`.l10n.php` are built to `*.tmp`
  files, verified (`verify_mo` + `verify_php`) against the tmp files, and only
  `os.replace()`'d over the previous good outputs if the gate passes; a failed gate deletes
  the tmp files and leaves the previous good `.mo`/`.l10n.php` untouched.
- `scripts/localisation/run_theme_strings.py` — added `--pot`/`--zip`/`--allow-regression`
  passthrough to the extract stage (line 77-92); final receipt now records `theme_version`
  and `pot_entries`, and only trusts `pot_json` when this run's own extract stage succeeded
  (line 115-120) — a refused/failed extract no longer reports a leftover file's stale count.

New tests (`scripts/localisation/tests/`, `C:/Python314/python.exe -m pytest
scripts/localisation/tests -q` → **5 passed**):
- `test_extract_pot_regression.py` — regression refusal + untouched-outputs-on-refusal,
  `--allow-regression` override, explicit `--pot` precedence over `--zip`.
- `test_compile_po_atomic.py` — gate failure leaves previous `.mo`/`.l10n.php` untouched with
  no `.tmp` leftovers; a subsequent successful compile does replace them.

`py_compile` of all `scripts/localisation/*.py`: **OK**.

### Regenerated 444-string artifacts

Two consecutive no-argument runs of `run_theme_strings.py --locale nl_NL --register je`:
both `entries=444`, all 7 stages `PASS` (`check` verdict PASS, 0 failures; `compile`
verdict PASS, `php=php-ok`). `nl_NL.draft.po` content is byte-identical between the two
runs once the timestamp-only `PO-Revision-Date` header (stamped by
`draft_translations.py`, outside this fix's mutation boundary) is excluded from the diff.

Receipt lines (final run):
```
[extract] source_kind=pot entries=444 plural=5 placeholders=91 html=0 theme_version=1.1.0-dev pot_sha=1959f43423da out=research/localisation/theme-strings/theme2exsel.pot.json
[check] verdict=PASS entries=444 translated=444 failures=0 warnings=30 waived=2 flagged=123 pofilter=on:0
[compile] verdict=PASS written=True translated=444 mo_entries=444 php_messages=444 php=php-ok
[run] verdict=PASS locale=nl_NL theme_version=1.1.0-dev pot_entries=444 stages=7/7
```

Regression-gate proof: re-running with `--zip dist/theme2exsel-1.0.4.zip` (423 entries) is
correctly refused: `[extract] REFUSED: regression refused: msgid count 423 < last known 444
...`; `pot-current.json` state stayed at `msgid_count=444`.

Copied into the theme (sha256 verified, source == destination for each):
| file | sha256 |
|---|---|
| `roadmap/phase2/amazon_own/theme2exsel/languages/nl_NL.po` | `b7d2d5cfc5807fc53fbd1a4a15d8974748569c24220a9b8a2f5c6615833dc9ac` |
| `roadmap/phase2/amazon_own/theme2exsel/languages/nl_NL.mo` | `47155327e6baacb8f987843dd70e0bd459d8630a68cdaeef6b965fb4008086e2` |
| `roadmap/phase2/amazon_own/theme2exsel/languages/nl_NL.l10n.php` | `7e9d215a35937f66352a34ba3aa19f01fb8d4315d18bed381cb147db23710167` |

## NLQ2-007 — second-draft comparison against a stale 423-row set

Root cause: `scripts/localisation/second_draft.py` hardcoded
`OUT / "theme2exsel-1.0.4.pot.json"` as its comparison pot.

Fix: `scripts/localisation/second_draft.py:39-40` (import), `~300-310` (`--pot-json` CLI
flag, default `OUT / f"{DEFAULT_POT.stem}.pot.json"` = the current `theme2exsel.pot.json`,
with a clear exit message if it is missing) and `~392` (`Project-Id-Version` now reads
`pot.get('theme_version', ...)` instead of the hardcoded `"1.0.4"` string).

Rerun invoked per the card (`--locale nl_NL --workers-a 2 --workers-b 2`) against the
regenerated 444-entry `theme2exsel.pot.json`. It completed after ~99 minutes wall-clock
(exit 0). Reporting the result honestly, per this script's own contract ("measurement of
pod draft quality -- report it honestly," `second_draft.py` module docstring):

```
[units] total=449 segments=444
[draft-a] model=gemma3:27b units=449 batches=23 errors=23 placeholder_mismatches=96
[draft-b] model=translategemma:27b units=449 errors=52
[second-draft] locale=nl_NL total=444 agree=0 minor=0 disagree=444 gate_a=449/444 gate_b=205/444
```

**This is a bad result, not a passing rerun**: all 23/23 draft-A (gemma3:27b, batched
`/api/chat`, format=json) batches errored -- `latency.draft_a.calls=0`,
`wall_s=3045` (~50.75 min) for zero successful calls, so every one of the 449 units got an
empty translation. That drives `agree=0 / minor=0 / disagree=444` (100%) and
`draft_a.failures_by_check={"untranslated": 449}` -- the disagreement counts are an
artifact of draft-A's total failure, not a genuine quality signal on the 444-string
catalog. Draft-B (translategemma:27b, per-string `/api/generate`) fared much better --
397/449 calls succeeded (52 errors, ~11.6%) -- but `wall_s=6896` (~115 min) against only
`total_s=613` of actual call time, i.e. the bulk of the time was queuing/timeout, not
inference; gate `failures=205/444` (46.2%), dominated by `length` (79), register-lexicon
mismatches (`register-u`/`register-uw`, 58 combined) and 52 `untranslated`.

Root-cause read: this pattern (near-total draft-A timeout at ~180s/batch, draft-B mostly
surviving) matches severe GPU contention on the shared pod -- the concurrently running
glossary sweep -- rather than a code defect in `second_draft.py`. The masking/unmasking,
gate wiring, and pot-source fix are all correct and produced full JSON round-trips whenever
the pod actually responded (draft-B's 397 successes). No further code change was made
against this finding since the card scoped a rerun + honest reporting, not pod-capacity
tuning; recommend re-running `second_draft.py --locale nl_NL --workers-a 2 --workers-b 2`
once the glossary sweep has finished, and/or founder decision on raising
`CHAT_TIMEOUT_S`/`GEN_TIMEOUT_S` or lowering `CHAT_BATCH` in `second_draft.py` before
trusting a disagreement report from this pod.

Outputs written: `research/localisation/theme-strings/nl_NL.second-draft.po`,
`nl_NL.disagreement.json`, `nl_NL.disagreement-review.csv` (all timestamped
2026-09-25T20:09:50Z).

## Verification summary

| Check | Result |
|---|---|
| `pytest scripts/localisation/tests -q` | 5 passed |
| `py_compile scripts/localisation/*.py` | OK |
| `run_theme_strings.py` (default args) x2 | both PASS, 444/444, identical content |
| Regression gate vs `dist/theme2exsel-1.0.4.zip` | correctly refused, state unchanged |
| sha256 of copied theme language files | matches source |
| `second_draft.py` rerun (NLQ2-007) | completed; draft-A 23/23 batches errored (pod contention), draft-B 397/449 OK; disagree=444/444, gate FAIL both models |

## Blockers

- NLQ2-007's rerun completed but is not usable QA evidence: draft-A's 100% batch failure
  (pod contention with the concurrent glossary sweep) makes the disagree=444/444 result an
  artifact, not a genuine quality signal. Needs a clean rerun once the pod is free, and a
  founder call on whether to raise `second_draft.py`'s timeouts / shrink its batch size
  first. The code fix (correct 444-entry pot source) is verified independent of this.
- Everything else in the QA verdict (NLQ2-001, 003-006, 008-010, Polylang Pro rerun, D6
  Icecat acceptance) is out of this card's mutation boundary and untouched.
