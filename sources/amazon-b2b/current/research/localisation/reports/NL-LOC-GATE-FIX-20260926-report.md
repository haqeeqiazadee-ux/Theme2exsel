# NL locale gate production wiring — execution report

Date: 2026-09-26  
Task: `NL-LOC-GATE-FIX-20260926`  
Classification: `extend_existing`

## Implemented scope

- Mapped 40 customer-visible output sites: 18 gated before this fix and 40 gated after it.
- Routed production text, HTML text nodes, `alt`, `title`, `aria-label`, identity fields, metadata and JSON-LD through the URL-locale-aware gate.
- Preserved the frozen en-GB path and applied the strict union of en-GB plus all registered lexicons to unknown or unpacked locales.
- Added 30 DE/FR/PL prohibited regressions and 135 legitimate controls covering all 27 packed locales. The corpus now contains 1,286 rows.
- Disabled the inactive remote assistant-answer endpoint fail-closed because remote response text cannot pass the in-process gate.
- Added the packager's customer-visible output-map gate and receipt ZIP digest.

## Verification evidence

- PHP syntax: 16/16 touched PHP files passed `php -l`; package lint passed 62/62.
- DMCC: 1,659/1,659, including frozen en-GB 482/482 and corpus 1,286/1,286.
- Production scrub harness: 24/24.
- Locale harness: 47/47.
- Price presentation harness: 279/279.
- Python localisation tests: 11/11.
- Prompt contract: 111/111.
- Packager, successful build 1: `THEME2EXSEL 1.2.0-dev | self-test 293/293 | php 8.3.33 lint 62/62 | dmcc tests 1659/1659 | smoke 20/20 | packs 27/27 | 137 files | zip 1,323,009 B -> C:\Users\PC\Projects\amazon-dropship-scoring\dist\theme2exsel-1.2.0-dev.zip`
- Packager, successful build 2: identical receipt line and ZIP SHA-256.
- Protected `dist/theme2exsel-1.0.4.*`: unchanged; final hashes matched the pre-run baseline and path status was empty.
- Network calls: 0. Pod calls: 0. Credential files read or written: 0.

ZIP SHA-256: `8aa5170bb14ab8df5077a6fef4fd4e2693c0dde126dc7b5d28f78a344d923724`

## Handoff

The separate acceptance session retains final QA authority. Semantic, logic and business acceptance remain `PENDING_CODEX_QA`.
