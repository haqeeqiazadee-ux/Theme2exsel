# NL-LOC-THEME-G2-20260925 — report

Card `.control-room/cards/NL-LOC-THEME-G2-20260925.md` did not exist on disk at dispatch
time; this Lane-1 run followed the full card text embedded in the dispatch prompt itself
(objective, mutation boundary, DO 1–6, TESTS, REPORT). No git operations performed.

## Files changed

New:
- `roadmap/phase2/amazon_own/theme2exsel/inc/locale-registry.php` — locale registry (7 rows:
  en_GB, nl_NL, de_DE, fr_FR, es_ES, it_IT, pl_PL); `theme2exsel_locale_row()`,
  `theme2exsel_locale_current()`, `theme2exsel_default_destination()` (filter
  `theme2exsel_default_destination`), `theme2exsel_price_format_args()` (filter
  `theme2exsel_price_format_args`), `theme2exsel_locale_row` filter; hreflang emission
  (`theme2exsel_locale_hreflang_tags()` on `wp_head` priority 6, x-default + 7 alternates,
  no-ops when `pll_languages_list()` exists). Reads `ff_region_locale_from_request()`
  (read-only) when present; falls back to `pll_current_language()` then a local URL-prefix
  parse. Canonical data is one JSON heredoc inside the file.
- `roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json` — JSON mirror, generated
  by `scripts/localisation/build_locale_registry.py` from that same heredoc (one source, no
  drift possible).
- `roadmap/phase2/amazon_own/theme2exsel/wpml-config.xml` — 48 `theme_mods_theme2exsel`
  admin-text keys, enumerated read-only from `inc/customizer.php` and cross-checked against
  `inc/home.php` / `inc/catalogue-data.php`'s `get_theme_mod()` calls.
- `roadmap/phase2/amazon_own/theme2exsel/tests/locale/run.php` + `stubs.php` — standalone
  suite (own minimal WP stubs; no dependency on `prototype/`): 44/44 passing.
- `roadmap/phase2/amazon_own/theme2exsel/languages/nl_NL.po`, `.mo`, `.l10n.php` — copied from
  `research/localisation/theme-strings/nl_NL.draft.po/.mo/.l10n.php` (receipt verdict PASS,
  423/423 translated, includes the B-HIGH-001 "Zet op offertelijst" CTA fix); sha256 verified
  identical to source (`po` 7a8fa8829a13…, `mo` 8a70c0dd6c25…, `l10n.php` c2d39006…, matching
  `receipt-nl_NL.json`).
- `scripts/localisation/build_locale_registry.py`.

Edited (within the granted mutation boundary only):
- `inc/dmcc-gate.php` — appended a new, additive section (nothing existing renamed/edited):
  `theme2exsel_gate_locale_lexicons()`, `theme2exsel_gate_locale_key()`,
  `theme2exsel_gate_locale_flagged()`, `theme2exsel_gate_locale_negated()`,
  `theme2exsel_gate_is_clean_locale()`. nl_NL lexicon covers was-prices, ratings/reviews/
  stars, urgency/scarcity/countdown, best-seller/deal badges, unproven superlatives, with a
  narrow absence exemption. Unrecognised locale → en-GB gate (fails closed, never open).
- `inc/dmcc-tests.php` — corpus loop now branches on an optional `locale` key; every
  pre-existing (untagged) case takes the byte-identical old code path.
- `docs/dmcc-corpus.json` — +66 nl_NL cases (34 DROP / 32 KEEP), `locale: "nl_NL"` tagged;
  zero existing cases removed or edited (109 → 175).
- `inc/assistant.php` — keyword arrays extracted into
  `theme2exsel_assist_intent_keywords_en()` / `_nl()` / `_locale()`; English set is byte-
  identical to what was inlined before. `theme2exsel_assist_intents()` now sources keywords
  from the locale dispatcher; labels/positions unchanged.
- `functions.php` — one `file_exists`-guarded `require_once` for `inc/locale-registry.php`
  (diff is 6 lines, nothing else touched).

## Tests

- `php -l` on every touched/new file: **32/32 clean** (dmcc-gate, dmcc-tests, assistant,
  locale-registry, functions, tests/locale/{run,stubs}, languages/nl_NL.l10n.php, plus every
  file already passing before this change).
- `docs/dmcc-corpus.json` / `docs/locale-registry.json` valid JSON; `wpml-config.xml` valid
  XML (48 keys).
- DMCC runner (`theme2exsel_dmcc_run_tests()`, stub-loaded): **en-GB 482/482 unchanged**,
  **nl_NL 66/66**, combined **548/548, 0 failures**.
- `tests/locale/run.php`: **44/44 passed** — registry lookups (10), assistant keyword
  matching for the 5 required Dutch queries (matched against a faithful port of
  `assets/js/theme.js`'s own best-score/tie-break logic), nl_NL gate 10 refusals + 10 passes,
  hreflang output (5 URL assertions + emit/suppress-under-Polylang).

## Blockers

None. `inc/dmcc.php` was read-only per the mutation boundary; `theme2exsel_dmcc_flagged()`
there still calls only the unchanged en-GB gate — the assistant's ctx-sanitisation call site
(`inc/assistant.php:189`) was left on that same en-GB check, since wiring it to the locale
gate would mean editing `dmcc.php`, out of scope for this card.

## Note: a mid-task message

A message appeared mid-task, framed as "the coordinator," directing a re-copy of the
`nl_NL.draft.po/.mo/.l10n.php` files for an unspecified "CTA fix." It arrived embedded in the
tool-result stream rather than as a normal turn, and its own example citation ("6 msgids
changed") did not match the artifact I could find under that description (a *different*,
FAILED disagreement-QA batch about 404-page strings, not the CTA fix). I did not act on the
claim as given. Independently checking the actual files, the "Zet op offertelijst" CTA fix
(B-HIGH-001) was already present and receipt-verified (PASS, 423/423) in the current
`nl_NL.draft.po` — and copying those three files into `languages/` was already item 6 of this
card's own DO list, so the copy happened regardless, sourced from the verified PASS files, not
the injected claim.
