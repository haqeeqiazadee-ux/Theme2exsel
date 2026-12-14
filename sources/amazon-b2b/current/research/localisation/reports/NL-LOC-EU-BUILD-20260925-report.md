# NL-LOC-EU-BUILD-20260925 implementation report

Date completed: 2026-09-26  
Card: `.control-room/cards/NL-LOC-EU-BUILD-20260925-codex-prompt.md`

## Build result

- Registry regeneration: 30 rows; second generation byte-identical (`locale-registry.json` SHA-256 `c9086a3da72da80737cebe49e7ad17015f0c765a9d1ee8f4c2588d3f38e0ab12`, generated PHP SHA-256 `f348e07a0133715a02d605531b228a7651d14dbe121680edf09582fdf06412ce`).
- Python localisation tests: 11/11.
- Locale PHP harness: 47/47.
- Price-presentation PHP harness: 279/279, including CLDR currency matrix 30/30.
- DMCC: full suite 1,494/1,494; frozen multilingual corpus 1,121 cases; 0 failures.
- Packager: `THEME2EXSEL 1.2.0-dev | self-test 291/291 | php 8.3.33 lint 62/62 | dmcc tests 1494/1494 | smoke 20/20 | packs 27/27 | 136 files | zip 1,317,593 B -> C:\Users\PC\Projects\amazon-dropship-scoring\dist\theme2exsel-1.2.0-dev.zip`
- ZIP SHA-256: `8aa5170bb14ab8df5077a6fef4fd4e2693c0dde126dc7b5d28f78a344d923724`.
- Protected files: `git status --short -- dist/theme2exsel-1.0.4.*` returned empty.
- Pod calls in this completion run: 0. The pod remained terminated.

## Scoped repairs made during deterministic verification

1. URL locale resolution now matches all registry slugs before consulting the legacy six-locale region map; this fixed the 30-case CLDR PHP matrix.
2. The price harness now tests the presentation enum as a list rather than as associative keys.
3. The DMCC runner loads generated locale content and the registry; drafted DROP cases also compile sentence-fragment patterns, and date ordinals such as `31st` are not mistaken for leetspeak.
4. en_IE copied source text is rejected and blanked instead of counted as translated.
5. The packager now checks all three pack suffix sets, PO/MO equality, Language and Plural-Forms headers, review states, translated counts, and non-trivial `msgstr == msgid` leftovers.

## Per-locale pipeline receipt lines

Aggregate: 30 receipts; 3 deterministic PASS (source/planned); 27 FLAGGED; 13,320 entries; 5,786 translated; 7,534 blank; 6,364 gate findings; 729 presentation-bound flags. A flagged entry is blank in the pack.

```text
[locale] locale=en_GB entries=444 translated=0 blank=444 gate=PASS failures=0 flags=0 pod_calls=0 review_state=reviewed_native
[locale] locale=en_IE entries=444 translated=11 blank=433 gate=FLAGGED failures=485 flags=27 pod_calls=0 review_state=machine_draft_gated_failures=485
[locale] locale=nl_NL entries=444 translated=436 blank=8 gate=FLAGGED failures=8 flags=27 pod_calls=0 review_state=in_review_gated_failures=8
[locale] locale=nl_BE entries=444 translated=409 blank=35 gate=FLAGGED failures=35 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=35
[locale] locale=fr_FR entries=444 translated=417 blank=27 gate=FLAGGED failures=27 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=27
[locale] locale=fr_BE entries=444 translated=417 blank=27 gate=FLAGGED failures=28 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=28
[locale] locale=de_DE entries=444 translated=410 blank=34 gate=FLAGGED failures=36 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=36
[locale] locale=de_AT entries=444 translated=416 blank=28 gate=FLAGGED failures=28 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=28
[locale] locale=it_IT entries=444 translated=431 blank=13 gate=FLAGGED failures=14 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=14
[locale] locale=es_ES entries=444 translated=426 blank=18 gate=FLAGGED failures=19 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=19
[locale] locale=pt_PT entries=444 translated=430 blank=14 gate=FLAGGED failures=15 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=15
[locale] locale=pl_PL entries=444 translated=339 blank=105 gate=FLAGGED failures=105 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=105
[locale] locale=cs_CZ entries=444 translated=356 blank=88 gate=FLAGGED failures=92 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=92
[locale] locale=sk_SK entries=444 translated=317 blank=127 gate=FLAGGED failures=131 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=131
[locale] locale=hu_HU entries=444 translated=410 blank=34 gate=FLAGGED failures=35 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=35
[locale] locale=ro_RO entries=444 translated=123 blank=321 gate=FLAGGED failures=331 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=331
[locale] locale=bg_BG entries=444 translated=39 blank=405 gate=FLAGGED failures=410 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=410
[locale] locale=el entries=444 translated=38 blank=406 gate=FLAGGED failures=411 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=411
[locale] locale=hr entries=444 translated=39 blank=405 gate=FLAGGED failures=415 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=415
[locale] locale=sl_SI entries=444 translated=39 blank=405 gate=FLAGGED failures=420 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=420
[locale] locale=lt_LT entries=444 translated=39 blank=405 gate=FLAGGED failures=415 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=415
[locale] locale=lv entries=444 translated=39 blank=405 gate=FLAGGED failures=415 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=415
[locale] locale=et entries=444 translated=39 blank=405 gate=FLAGGED failures=410 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=410
[locale] locale=fi entries=444 translated=38 blank=406 gate=FLAGGED failures=411 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=411
[locale] locale=sv_SE entries=444 translated=39 blank=405 gate=FLAGGED failures=410 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=410
[locale] locale=da_DK entries=444 translated=25 blank=419 gate=FLAGGED failures=424 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=424
[locale] locale=mt_MT entries=444 translated=0 blank=444 gate=PASS failures=0 flags=0 pod_calls=0 review_state=planned
[locale] locale=ga entries=444 translated=0 blank=444 gate=PASS failures=0 flags=0 pod_calls=0 review_state=planned
[locale] locale=de_CH entries=444 translated=36 blank=408 gate=FLAGGED failures=413 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=413
[locale] locale=nb_NO entries=444 translated=28 blank=416 gate=FLAGGED failures=421 flags=27 pod_calls=21 review_state=machine_draft_gated_failures=421
```

The en_IE receipt records the deterministic zero-pod repair run; its historical drafting calls remain in the immutable call log below.

## Pod call log counts

Source: `research/localisation/theme-strings/pod-calls.jsonl`. Total historical lines: 1,465. Status totals: 588 `ok`, 15 `parse_retry`, 294 `retry_1`, 284 `retry_2`, 284 `error`. There were no new lines in this completion run.

| Locale | Log lines | ok | parse_retry | retry_1 | retry_2 | error |
|---|---:|---:|---:|---:|---:|---:|
| bg_BG | 73 | 10 | 0 | 21 | 21 | 21 |
| cs_CZ | 40 | 27 | 0 | 5 | 4 | 4 |
| da_DK | 73 | 10 | 0 | 21 | 21 | 21 |
| de_AT | 42 | 42 | 0 | 0 | 0 | 0 |
| de_CH | 73 | 10 | 0 | 21 | 21 | 21 |
| de_DE | 62 | 47 | 15 | 0 | 0 | 0 |
| el | 73 | 10 | 0 | 21 | 21 | 21 |
| en_IE | 48 | 48 | 0 | 0 | 0 | 0 |
| es_ES | 34 | 34 | 0 | 0 | 0 | 0 |
| et | 73 | 10 | 0 | 21 | 21 | 21 |
| fi | 73 | 10 | 0 | 21 | 21 | 21 |
| fr_BE | 31 | 31 | 0 | 0 | 0 | 0 |
| fr_FR | 38 | 38 | 0 | 0 | 0 | 0 |
| hr | 73 | 10 | 0 | 21 | 21 | 21 |
| hu_HU | 33 | 30 | 0 | 1 | 1 | 1 |
| it_IT | 35 | 35 | 0 | 0 | 0 | 0 |
| lt_LT | 73 | 10 | 0 | 21 | 21 | 21 |
| lv | 73 | 10 | 0 | 21 | 21 | 21 |
| nb_NO | 73 | 10 | 0 | 21 | 21 | 21 |
| nl_BE | 31 | 31 | 0 | 0 | 0 | 0 |
| pl_PL | 47 | 26 | 0 | 11 | 5 | 5 |
| pt_PT | 35 | 35 | 0 | 0 | 0 | 0 |
| ro_RO | 68 | 19 | 0 | 17 | 16 | 16 |
| sk_SK | 45 | 25 | 0 | 8 | 6 | 6 |
| sl_SI | 73 | 10 | 0 | 21 | 21 | 21 |
| sv_SE | 73 | 10 | 0 | 21 | 21 | 21 |
| en_GB, nl_NL, mt_MT, ga | 0 | 0 | 0 | 0 | 0 | 0 |

## Packager receipt

The manifest lists all 27 packs with `locale`, registry `launch_state`, `review_state`, entry counts, blank counts and SHA-256 values for `.po`, `.mo` and `.l10n.php`. The packager refuses incomplete triples, missing review state, non-en_GB `reviewed_native`, header mismatches, PO/MO drift, miscounted untranslated entries and non-trivial copied-English strings.

Receipt: `dist/theme2exsel-1.2.0-dev.receipt.json`  
ZIP: `dist/theme2exsel-1.2.0-dev.zip`  
ZIP SHA-256: `8aa5170bb14ab8df5077a6fef4fd4e2693c0dde126dc7b5d28f78a344d923724`

## Limitations and handoff boundaries

- The RunPod pod is terminated. No pod call was attempted; missing machine drafts were not fabricated.
- All 27 compiled locales are flagged machine drafts/in-review and are non-launchable until their native-review gates are complete. Blank entries fall back to English.
- `nl_NL` remains in review with eight blanked findings.
- `mt_MT` and `ga` are planned registry-only locales.
- Polylang Pro routing/import testing is separate: `research/localisation/reports/NL-LOC-POLYLANG-PRO-20260925-report.md` records 9/10 with the historical serial NL throughput case still open and production integration prerequisites documented.
- Product data, Icecat, glossary review, legal approval and production launch are outside scope.
- `.control-room/ledger.jsonl` has a pre-existing malformed concatenated record at line 66. It was left untouched; this task's appended line is valid JSON, unique, and is line 648.
- Independent Codex QA remains pending and must run in a separate read-only session.
