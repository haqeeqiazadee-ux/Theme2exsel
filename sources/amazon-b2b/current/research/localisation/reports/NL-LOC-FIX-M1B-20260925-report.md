# NL-LOC-FIX-M1B-20260925 — report

Card: `.control-room/cards/NL-LOC-FIX-M1B-20260925.md`. Fixes Codex B-HIGH-001
(`research/localisation/qa/NL-LOC-M1-QA-20260925-verdict.md`).

## Changed msgids (6)

| msgid | old msgstr | new msgstr |
|---|---|---|
| `Add to quote list` | `In offertelijst` | `Zet op offertelijst` |
| `Add to quote` | `In offertelijst` | `Zet op offertelijst` |
| `Close help` | `Hulp sluiten` | `Sluit hulp` |
| `Request a quote` | `Offerte aanvragen` | `Vraag een offerte aan` |
| `Your quote list is empty. Use Add to quote list on any product.` | `Je offertelijst is leeg. Gebruik "In offertelijst" bij elk product.` | `Je offertelijst is leeg. Gebruik "Zet op offertelijst" bij elk product.` |
| `Nothing saved yet. Use "Add to quote list" on any product.` | `Nog niets bewaard. Gebruik "In offertelijst" bij elk product.` | `Nog niets bewaard. Gebruik "Zet op offertelijst" bij elk product.` |

Files touched: `scripts/localisation/locales/nl_NL/drafter_opus_nl_NL.jsonl` (5 records),
`scripts/localisation/locales/nl_NL/style_nl-NL.md` (new `cta` check-config block),
`scripts/localisation/check_po.py` (new `cta-verb-first` gate + selftest case),
regenerated `research/localisation/theme-strings/*`. `tm_nl-NL.tsv` left unchanged (seed 5
fix done via `override_tm` instead — see card for why).

## New gate

`check_po.py`: `cta-verb-first` — warns when a CTA-trigger-verb msgid's msgstr isn't
Dutch-verb-first (advisory; also catches non-CTA labels like `Show prices`), **fails**
for `Add to quote list` / `Add to quote` specifically so this exact regression can't
return silently. Selftest case added and passing.

## Verification

- `check_po.py --selftest`: `cases=16 caught=16 missed=0 clean_control_failures=0`
- `run_theme_strings.py --locale nl_NL --register je` x2: both `verdict=PASS stages=7/7`,
  `failures=0 warnings=27 waived=2 flagged=111`; check.json summary/failures/warnings/
  flagged byte-identical across the two runs (only the pre-existing PO-Revision-Date
  timestamp cascade, B-MED-002, differs — out of scope).
- `python -m py_compile scripts/localisation/check_po.py`: exit 0

Not Codex-accepted; QA still required.
