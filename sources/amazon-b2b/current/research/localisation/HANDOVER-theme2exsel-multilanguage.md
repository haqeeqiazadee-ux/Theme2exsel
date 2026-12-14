# theme2exsel 1.2.0-dev multilingual handover

> Historical pre-approval snapshot. The later 2026-09-26 owner-approved offline replay supersedes the pack counts and blank-string claims below. Current source receipts show 30 configured locales, 29 compiled packs, 13,021/13,021 nonblank strings, and 534 recorded machine-draft wording findings. The package is still not native-reviewed or production-accepted; PR #2 remains draft. See the current `research/localisation/theme-strings/receipt-*.json` files and `dist/theme2exsel-1.2.0-dev.receipt.json` for build evidence.

Date: 2026-09-26  
Build card: `.control-room/cards/NL-LOC-EU-BUILD-20260925-codex-prompt.md`

## Delivered runtime

The theme has one 30-row registry generated from `scripts/localisation/locale_registry_source.py` plus Babel/CLDR. It drives URL locale resolution, hreflang, default destination, currency/number/date/time formats, gettext plural rules, register, price presentation, content-gate keys, assistant-intent keys, pack availability and launch state. The URL is the sole language authority; destination can change commerce presentation but never page language.

Twenty-seven non-default, non-planned locales ship as `.po` / `.mo` / `.l10n.php` triples. `en_GB` is the source language and has no compiled theme pack. `mt_MT` and `ga` are registry-only planned locales. Machine-draft gate failures are deliberately blank in the shipped catalogues, so WordPress falls back to the English source instead of treating a failed or copied string as translated.

## Locale state and deterministic gate result

`FLAGGED(n)` means `n` deterministic string-gate findings were blanked and are awaiting review. It is not a launch approval. Space labels are `NBSP` (U+00A0) and `NNBSP` (U+202F).

| Locale | URL | Destination | Currency | Currency format | Presentation | launch_state | X-Review-State | String gate |
|---|---|---:|---:|---|---|---|---|---|
| en_GB | `/` (alias `/en/`) | GB | GBP | before, `,` / `.`, 2 dp | net_plus_vat | reviewed_native | reviewed_native (source) | PASS |
| en_IE | `/en-ie/` | IE | EUR | before, `,` / `.`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=485 | FLAGGED(485) |
| nl_NL | `/nl/` | NL | EUR | before + NBSP, `.` / `,`, 2 dp | net_plus_vat | in_review | in_review_gated_failures=8 | FLAGGED(8) |
| nl_BE | `/nl-be/` | BE | EUR | before + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=35 | FLAGGED(35) |
| fr_FR | `/fr/` | FR | EUR | after + NBSP, NNBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=27 | FLAGGED(27) |
| fr_BE | `/fr-be/` | BE | EUR | after + NBSP, NNBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=28 | FLAGGED(28) |
| de_DE | `/de/` | DE | EUR | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=36 | FLAGGED(36) |
| de_AT | `/de-at/` | AT | EUR | before + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=28 | FLAGGED(28) |
| it_IT | `/it/` | IT | EUR | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=14 | FLAGGED(14) |
| es_ES | `/es/` | ES | EUR | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=19 | FLAGGED(19) |
| pt_PT | `/pt/` | PT | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=15 | FLAGGED(15) |
| pl_PL | `/pl/` | PL | PLN | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=105 | FLAGGED(105) |
| cs_CZ | `/cs/` | CZ | CZK | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=92 | FLAGGED(92) |
| sk_SK | `/sk/` | SK | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=131 | FLAGGED(131) |
| hu_HU | `/hu/` | HU | HUF | after + NBSP, NBSP / `,`, 0 dp | all_inclusive | machine_draft | machine_draft_gated_failures=35 | FLAGGED(35) |
| ro_RO | `/ro/` | RO | RON | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=331 | FLAGGED(331) |
| bg_BG | `/bg/` | BG | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=410 | FLAGGED(410) |
| el | `/el/` | GR | EUR | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=411 | FLAGGED(411) |
| hr | `/hr/` | HR | EUR | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=415 | FLAGGED(415) |
| sl_SI | `/sl/` | SI | EUR | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=420 | FLAGGED(420) |
| lt_LT | `/lt/` | LT | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=415 | FLAGGED(415) |
| lv | `/lv/` | LV | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=415 | FLAGGED(415) |
| et | `/et/` | EE | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=410 | FLAGGED(410) |
| fi | `/fi/` | FI | EUR | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=411 | FLAGGED(411) |
| sv_SE | `/sv/` | SE | SEK | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=410 | FLAGGED(410) |
| da_DK | `/da/` | DK | DKK | after + NBSP, `.` / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=424 | FLAGGED(424) |
| mt_MT | `/mt/` | MT | EUR | before, `,` / `.`, 2 dp | all_inclusive | planned | planned (no pack) | PASS registry-only |
| ga | `/ga/` | IE | EUR | before, `,` / `.`, 2 dp | all_inclusive | planned | planned (no pack) | PASS registry-only |
| de_CH | `/de-ch/` | CH | CHF | before + NBSP, `’` / `.`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=413 | FLAGGED(413) |
| nb_NO | `/nb-no/` | NO | NOK | after + NBSP, NBSP / `,`, 2 dp | all_inclusive | machine_draft | machine_draft_gated_failures=421 | FLAGGED(421) |

Bulgaria uses EUR with the recorded effective date 2026-01-01. The current registry has no US locale row; the renderer nevertheless supports `us_tax_breakdown` for a future authoritative US offer.

## Registry schema

Canonical policy rows live only in `scripts/localisation/locale_registry_source.py`. The builder writes the runtime PHP and JSON mirror at:

- `roadmap/phase2/amazon_own/theme2exsel/inc/locale-registry.php`
- `roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json`

Each row contains: `hreflang`, `slug`, `wp_locale`, `cldr_locale`, `default_destination`, `currency`, `currency_symbol`, `currency_pattern`, `currency_decimals`, `number_format` (`thousand`, `decimal`, `currency_position`, `decimals`), `date_format`, `time_format`, `plural_forms`, `nplurals`, `register` (`tone`, `pronoun`), `price_presentation`, `legal_pages`, `gate_lexicon_key`, `assistant_keyword_key`, `language_packs`, `launch_state`, and `note`.

## Add a locale

1. Add one `LocaleSpec` to `LOCALE_SPECS`; define exact GNU gettext plural rules, register, pronoun, destination, currency and initial `launch_state`.
2. Add `scripts/localisation/locales/<locale>/style_<locale>.md`, `termbase_<lang>.tsv`, `tm_<locale>.tsv`, `resource.json`, `dmcc_lexicon.json` and `assistant_intents.json`. The resource needs at least 60 commerce terms, 40 seed strings, assistant keywords, and at least 20 DMCC cases (12 DROP and 8 KEEP).
3. Regenerate the registry, price fixture and locale content. Confirm the JSON and PHP registry reproduce on a second run.
4. Draft and gate the 444 strings. A failed string must remain blank; never copy `msgid` into `msgstr`. Compile `.po`, `.mo` and `.l10n.php`, then retain the receipt and review CSV.
5. Run pytest, both PHP harnesses, the 1,121-case DMCC corpus and the packager. The packager requires a complete triple, correct Language/Plural-Forms headers, PO/MO round-trip equality, and `X-Review-State`.

## Promote a locale to launchable

1. A native reviewer resolves every row in `<locale>.review.csv`, supplies reviewer text for blanks/flags, checks register and local variant usage, and signs the final `.po` and visual screenshots.
2. Counsel signs the locale legal pages; official WordPress/WooCommerce packs and the relevant catalogue/content prerequisites are verified.
3. Re-run every deterministic gate and compile a new triple. No blank, copied-English, placeholder, HTML, plural, register, or presentation-bound issue may remain.
4. Record the evidence and change the registry `launch_state` to `reviewed_native`; separately update the authoritative region contract `launch_locales` through its own controlled task.
5. This 1.2.0-dev packager deliberately rejects `X-Review-State: reviewed_native` for every compiled locale other than `en_GB`. A future signed promotion must update that allowlist in a separately reviewed release. Do not bypass the latch by hand-editing a package.

`nl_NL` remains `in_review`; it is not launchable until its native reviewer signs and the eight blanked gate findings are resolved.

## Language-pack installation helper

`scripts/localisation/install_language_packs.py` prints 56 WP-CLI commands (core and WooCommerce for each non-planned registry locale):

```powershell
C:/Python314/python.exe scripts/localisation/install_language_packs.py
```

The default is print-only. On an authorised WordPress host, `--execute` runs the printed `wp language core install <locale>` and `wp language plugin install woocommerce <locale>` commands.

## Price presentation rule

The confirmed destination controls price presentation; the URL controls language.

- GB and NL: `net_plus_vat` — net price plus a separate VAT line and gross total.
- US: `us_tax_breakdown` — price plus the applicable US tax wording/breakdown from the authoritative offer.
- Every other destination: `all_inclusive` — one all-inclusive total.

The theme renders offer values and never computes VAT. Locale-specific CLDR separators, symbol position and currency decimals apply to theme and WooCommerce money output; HUF has 0 decimals and CHF uses apostrophe grouping.

## Known limits

- Every compiled non-English pack is machine-draft or in review. High failure counts are visible and the affected strings are blank; native review is mandatory.
- `nl_NL` is pending native review.
- The RunPod pod is terminated. No call was made during this completion run. Do not regenerate missing drafts until a drafting service is explicitly reprovisioned; record the limitation instead of inventing translations.
- `mt_MT` and `ga` are planned registry rows without theme packs because maintained WooCommerce pack availability and native review are not established.
- WordPress/WooCommerce availability percentages are a 2026-09-25 snapshot and must be refreshed before launch.
- Polylang Pro routing/import behaviour was tested separately in `research/localisation/reports/NL-LOC-POLYLANG-PRO-20260925-report.md`: 9/10 tests passed; the historical serial NL import measurement remains below budget, and production still needs the documented canonical/x-default and shared-brand integration.
- Product/catalogue data, Icecat, glossary review, legal sign-off and importer deployment are outside this build.

## Rebuild and verify

These commands rebuild from the checked-in local packs and resources without calling the terminated pod:

```powershell
$env:EXSEL_PHP_BIN='C:\Users\PC\AppData\Local\Microsoft\WinGet\Packages\PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe'
C:/Python314/python.exe scripts/localisation/build_locale_registry.py
C:/Python314/python.exe scripts/localisation/build_price_format_fixtures.py
C:/Python314/python.exe scripts/localisation/build_locale_content.py
C:/Python314/python.exe -m pytest scripts/localisation/tests -q --basetemp .tmp/pytest-localisation
& $env:EXSEL_PHP_BIN roadmap/phase2/amazon_own/theme2exsel/tests/locale/run.php
& $env:EXSEL_PHP_BIN roadmap/phase2/amazon_own/theme2exsel/tests/price_presentation_harness.php
C:/Python314/python.exe roadmap/phase2/amazon_own/prototype/scripts/package_theme.py
Get-FileHash -Algorithm SHA256 dist/theme2exsel-1.2.0-dev.zip
git status --short -- dist/theme2exsel-1.0.4.*
```

Current package ZIP SHA-256: `8aa5170bb14ab8df5077a6fef4fd4e2693c0dde126dc7b5d28f78a344d923724`.

Do not run `run_theme_strings.py` for a locale whose translation cache has missing forms while the pod is terminated: that command will attempt to draft the missing batch. Once drafting is available, the locale command is:

```powershell
C:/Python314/python.exe scripts/localisation/run_theme_strings.py --locale nl_NL
```
