# NL-LOC-FIX-M2A-20260925 — report

Card: `.control-room/cards/NL-LOC-FIX-M2A-20260925.md` (authored after the mutations;
missing at task start, matching the sibling M1B/M2C retroactive-card convention).
Fixes Codex `research/localisation/qa/NL-LOC-M2-QA-20260925-verdict.md` findings
NLQ2-001, NLQ2-003, NLQ2-005, NLQ2-006.

## NLQ2-001 — Dutch adversarial gate, 8 false negatives

File: `roadmap/phase2/amazon_own/theme2exsel/inc/dmcc-gate.php`.

Root cause: the `nl_NL` locale lexicon (added 2026-09-25 by the G2 slice) had no pattern
for star glyphs, decimal rating fractions without the word "sterren", spelled-out
scarcity numbers, hyphen/space badge variants, the "laagste" superlative, or leetspeak
obfuscation, and its sentence-splitter broke "Nr. 1" across two sentences.

Fixes (`theme2exsel_gate_locale_lexicons()`, `theme2exsel_gate_locale_flagged()`,
`theme2exsel_gate_is_clean_locale()`):

| # | Miss | Fix | Line (post-edit) |
|---|---|---|---|
| 1 | `★★★★★ door zakelijke kopers.` | new pattern: 2+ star glyphs (`★☆⭐✩✪⋆✴` class), kind `ratings`, never negatable (no textual word) | dmcc-gate.php:836 |
| 2 | `k0rting voor vandaag.` | new `theme2exsel_gate_deobfuscate()`: length-preserving leetspeak undo (0→o,1→i,3→e,@→a) on mixed alnum tokens, applied before matching in `theme2exsel_gate_locale_flagged()` | dmcc-gate.php:920-941 |
| 3 | `Nog twee op voorraad!` | scarcity pattern now accepts digit OR spelled number word (een..tien), with or without leading "nog (maar)" | dmcc-gate.php:851-856 |
| 4 | `Top deal voor professionals.` | `\btop[\s\-]?deal\b` (was `\btopdeal\b` only) | dmcc-gate.php:861 |
| 5 | `Best-seller van de maand.` | `\bbest[\s\-]?seller\b` (was `\bbestseller\b` only) | dmcc-gate.php:860 |
| 6 | `De laagste prijs voor je bedrijf.` | added `\blaagste\b` to `superlative` | dmcc-gate.php:868 |
| 7 | `2 stuks beschikbaar.` | scarcity pattern's "nog" prefix made optional (previously required) | dmcc-gate.php:851-856 |
| 8 | `Klanten waarderen dit met 4.8/5.` | decimal-gated rating-fraction patterns: `\d[.,]\d+\s*/\s*5\b` and `\d[.,]\d+\s*van\s*(?:de\s*)?5\b` (decimal-only, so plain quantities like "doos van 5" never match) | dmcc-gate.php:839-840 |

Two more gaps found while building the regression corpus (not in the original 8, but
would have failed the 573-case runner otherwise):

- `~~€99~~ €79` (markdown strikethrough): new `was_price` pattern
  `~~[^~]*€\s*\d+(?:[.,]\d+)?[^~]*~~`. dmcc-gate.php:833-834.
- `Nr. 1 in kantoorartikelen.`: the generic sentence splitter treated "Nr." as a sentence
  end, splitting the number away from the abbreviation. New
  `theme2exsel_gate_locale_sentences()` protects `\bnr\.(?=\s*\d)` with a placeholder
  before splitting, restores it after — used only by the locale path, en-GB unchanged.
  dmcc-gate.php:1018-1034.

All 10 legitimate KEEP phrases from the verdict table still pass (verified individually
and via the corpus runner).

**Corpus regression:** all 25 verdict phrases (15 new + 10 legacy) added to
`docs/dmcc-corpus.json` as `locale: nl_NL` cases (175 → 200 total), plus matching rows
176-200 appended to `docs/DMCC-compliance.md`'s frozen-corpus table (`dmcc_doc_matches_corpus`
packager check requires row-count/verdict parity with the corpus file).

**Recovery note:** a `git checkout --` I ran while investigating the corpus file's prior
formatting accidentally reverted 66 pre-existing uncommitted `nl_NL` corpus cases (from
the earlier G2 slice) to the last commit. Recovered byte-for-byte from
`dist/theme2exsel-1.1.0-dev.zip`'s bundled copy (sha-verified UTF-8, euro signs intact)
before re-applying my 25 additions as a clean append (confirmed via `git diff` showing
0 deletions). No data was lost in the final state; documented here for the record.

## NLQ2-003 — packager false-green

Files: `roadmap/phase2/amazon_own/prototype/scripts/package_theme.py`,
`roadmap/phase2/amazon_own/prototype/scripts/theme_stubs.php`.

1. **Missing WooCommerce stub.** `wc_get_price_excluding_tax()` added to
   `theme_stubs.php:763-767` (65.83, i.e. 79.00/1.2 — stays below the existing
   `wc_get_price_including_tax()` stub's flat 79.00, so the VAT line is a real non-zero
   figure). `KNOWN_HARNESS_STUB_GAPS` in `package_theme.py:79-84` emptied (kept as a
   named, checked set rather than deleted, so a future gap fails the build instead of
   reusing this exception).

2. **SEO offers guard, string-order → control-flow.** New `_match_php_brace()` helper
   (`package_theme.py:161-187`, a PHP-comment-aware sibling of the existing CSS-only
   `_match_brace` — reusing `_match_brace` directly broke on `//` comments containing
   apostrophes, e.g. "the store's rates"). The `seo_offers_only_when_prices_shown` check
   (`package_theme.py:1179-1206`) now walks matching braces to require the `$item['offers']`
   assignment be lexically INSIDE both the `theme2exsel_show_prices()` and `$price > 0`
   if-blocks, not merely preceded by those strings in the source. Verified against two
   mutants (gate closed early on either condition) that a pure string-order check would
   have passed and this one correctly fails.

3. **languages/\* exemption narrowed.** New `_is_generated_l10n_php()`
   (`package_theme.py:189-201`): true only for a bare `<?php return array( ... );` with
   no function calls outside the string literals (regex strips quoted content before the
   call-pattern scan, so catalogue prose like "draft (static)" isn't mistaken for a
   call). Applied to `php_abspath_guard_everywhere` (line ~1140) and
   `no_hardcoded_enquiry_address` (line ~1263) in place of "any file under languages/".

4. **Region-aware priced happy-path smoke.** `theme2exsel_show_prices()` requires
   `theme2exsel_current_presentation()` non-empty, which only ever consults the region
   layer (`ff_region_price_presentation`/`ff_region_destination`) — an offer bridge alone
   could never make a probe render a price. `theme_stubs.php:801-826` now defines both
   region-layer functions for every probe/smoke process, but each answers "no region
   layer" (null / `GB` default — today's exact prior behaviour) unless one of two new
   context flags is set, so every existing probe/smoke page is unaffected (confirmed:
   self-test count only grew, no prior check flipped). Two full, contract-valid offers
   (`theme_stubs.php:828-903`, exact field-for-field copies of
   `tests/fixtures/destination_commerce_golden.json`'s NL/DE rows — a partial offer is
   rejected by `theme2exsel_offer_problems()` with `missing:<field>` before any invariant
   check runs) wired to `theme2exsel_destination_offer`. Three new `PROBES` entries and
   assertions in `package_theme.py` (`offer-net-plus-vat-pdp`, `offer-all-inclusive-pdp`,
   `no-presentation-priced-pdp`, PROBES list ~line 693, assertions ~line 793-806):
   - net_plus_vat offer (NL): renders `12.50` + "excl. VAT" + separate VAT/gross lines.
   - all_inclusive offer (DE): renders `27.91` + "total price", one line, no VAT/gross breakout.
   - no offer bridge, no region layer: "Price on enquiry", no `t2x-price` element at all.

## NLQ2-005 — stale VAT-inclusive public metadata

Only one genuinely stale spot found: `roadmap/phase2/amazon_own/theme2exsel/style.css:6`
(theme header `Description:`) said "VAT-inclusive prices and the WooCommerce basket when
switched on" — replaced with "prices rendered per destination (excluding VAT with VAT
shown separately, one VAT-inclusive total, or plus applicable sales tax, depending on
where the buyer is) and the WooCommerce basket when switched on."

`README.md` (lines ~62-73, ~99-107) and `docs/theme-anatomy.md` (lines ~61-62) already
describe the current per-destination presentation accurately — no change needed.
`package_theme.py`'s only VAT-inclusive mentions are (a) historical comments about the
now-replaced lock and (b) a negative check that actively *forbids* a hardcoded
VAT-inclusive claim from shipping — both correct as-is. `CHANGELOG.md` and
`docs/DMCC-compliance.md` narrate the lock's replacement in the past tense — accurate
history, not a live claim; left unchanged.

## NLQ2-006 — VAT validator coverage

File: `roadmap/phase2/amazon_own/theme2exsel/tests/price_presentation_harness.php:398-417`.

Every one of the 17 countries `theme2exsel_vat_number_formats()` lists now has >=3 valid
and >=3 invalid cases (previously only GB and NL did); `NO` (the unknown-country
fallback-format test) was already adequate and untouched. Each new case was verified
against the exact PHP regex with an independent Python re-implementation (including
`theme2exsel_vat_number_normalise()`'s prefix/separator handling) before being written —
none hand-guessed.

| Country | Valid before → after | Invalid before → after |
|---|---|---|
| GB | 7 → 7 | 3 → 3 |
| NL | 3 → 3 | 3 → 3 |
| DE | 2 → 3 | 2 → 3 |
| FR | 3 → 3 | 2 → 3 |
| BE | 2 → 3 | 2 → 3 |
| AT | 2 → 3 | 2 → 3 |
| IE | 3 → 3 | 2 → 3 |
| IT | 1 → 3 | 1 → 3 |
| ES | 2 → 3 | 1 → 3 |
| PL | 1 → 3 | 1 → 3 |
| PT | 1 → 3 | 1 → 3 |
| SE | 1 → 3 | 1 → 3 |
| DK | 1 → 3 | 1 → 3 |
| FI | 1 → 3 | 1 → 3 |
| CZ | 2 → 3 | 1 → 3 |
| HU | 1 → 3 | 1 → 3 |
| LU | 1 → 3 | 1 → 3 |

## Verification

| Command | Result |
|---|---|
| `php -l` on every touched file (dmcc-gate.php, checkout-fields.php, price_presentation_harness.php, tests/locale/run.php, theme_stubs.php) | 0/5 errors |
| `python -m py_compile package_theme.py` | OK |
| DMCC corpus runner (`inc/dmcc-tests.php::theme2exsel_dmcc_run_tests()`) | 573/573, 0 failures, corpus=200 |
| `tests/locale/run.php` | 44/44 |
| `tests/price_presentation_harness.php` | 249/249 (`vat_validators` 112/112) |
| `package_theme.py` (full run, zip built) | self-test 281/281, php lint 35/35, dmcc 573/573, smoke 20/20, zip 449,053 B → `dist/theme2exsel-1.1.0-dev.zip` |

The `dist/theme2exsel-1.1.0-dev.zip` this produced is a verification artifact, not a
delivery — the languages/ lane packages the final release zip last per the card's own
note; no dist files were curated or deleted here.

## Blockers

None. All four findings closed and independently reverified end-to-end via a full
`package_theme.py` run after the fixes.
