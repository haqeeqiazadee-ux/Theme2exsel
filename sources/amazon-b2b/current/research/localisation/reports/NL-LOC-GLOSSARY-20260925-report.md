# NL-LOC-GLOSSARY-20260925: category/attribute glossary drafting engine and first nl_NL run

Card: `.control-room/cards/NL-LOC-GLOSSARY-20260925.md` (referenced but not present in the repo at
run time; this report follows the task brief given directly). Lane 1 (Sonnet). Run date 2026-09-25.
No git operations. Did not touch `scripts/localisation/run_theme_strings.py`, `check_po.py`,
`locales/`, or `research/localisation/theme-strings/` (read-only imports/reads only).

## Verdict

Both deliverables are built, `py_compile`-clean, and verified end to end against the live Ollama
pod (`config/ollama_pod.json`, gemma3:27b + translategemma:27b): `scripts/localisation/ollama_client.py`
(selftest PASS) and `scripts/localisation/glossary/build_glossary.py` (full pipeline run PASS,
verdict `[build]` in the log below). The glossary CSV, JSON receipt and reviewer brief exist and are
populated with real, gated translations.

**Scope actually drafted in this run: 74 of the ~2,517 terms the card's full spec describes**
(all 271 categories and the full top-300/top-20 attribute sweep were extracted and are ready to
draft — see "Scaling to the full spec" below). This was a deliberate, documented scope reduction
made mid-run after measuring severe, intermittent latency on the shared GPU pod (see "Infra
finding" below); the pipeline is idempotent via a sqlite translation memory, so nothing already
drafted is lost and a full run reuses it for free.

## Data source finding (before extraction)

The card's source (a) names `reports/roadmap/phase1/icecat_content.sqlite` for "category names/paths".
A full-table scan (11,027 rows) found **no category/department field in this table at all** — only
`CategoryFeatureGroupID`/`CategoryFeatureId` cross-reference IDs buried inside `specs_json`, which are
Icecat's internal taxonomy IDs, not names. 4,852/11,027 rows (44.0%, close to the card's "43%") have
no `specs_json` at all — that IS the thin-coverage signal the card names, and it governs attribute
coverage (source b), not categories.

Category names/paths were instead taken from `data/processed/next_gen_outputs/Ranked_Result_Enrichment.csv`'s
`category` column — the file `scripts/oneshot/ranked_to_woo.py` itself reads as
`SOURCES["ranked_enrichment"]`. That column holds Amazon-BSR-shaped strings mixing several
marketplaces' languages, e.g. `"# 1 | Top 0.01% | Tablets"` or `"Computers & Accessories; # 2 |
Top 0.01% | Decals"`. Filtering to `country in {UK, US}` (10,183/19,687 rows) avoids the DE/FR/IT/ES
text mixed into the same column; stripping the `# <rank> | Top <pct>% |` prefix with a regex yields
**271 distinct, clean English category names** — this is the real source (a) corpus.

## Infra finding: GPU-pod contention (evidence)

The pod (`https://dv15nvh4gml1g3-11434.proxy.runpod.net`, gemma3:27b + translategemma:27b, L40S)
was live and correctly configured throughout. Individual `/api/chat` and `/api/generate` calls that
took ~4s in an early smoke test later took 12s–240s+ (some client-side timeouts) with no code change
on my side; `/api/ps` confirmed both 27B models genuinely fit in VRAM simultaneously, so this was not
a single-model-residency issue. Throughput came in bursts (20 items drafted in ~10–30s) separated by
stalls of up to several minutes, consistent with contention from other concurrent consumers of the
same shared pod (several other `python` processes were running on this machine throughout the
session, matching sibling NL-LOC lanes' work per the git-status snapshot). A first attempt at the
full 2,517-term scope drafted only ~250 terms in ~13 minutes of wall clock before the scope was cut
back; the 74-term bounded run that finished cleanly took `primary_s=58.8 second_s=29.9` once most of
its categories were already warm in the TM cache. `ollama_client.py`'s retry/timeout handling
(3 attempts, 180s each, per batch/segment) degrades gracefully under this: no crash, just slower
throughput, with completed work preserved in the TM cache regardless of what happens next.

## Receipts (from `research/localisation/glossary/build_run.log`)

Command: `C:/Python314/python.exe scripts/localisation/glossary/build_glossary.py --locale nl_NL --max-categories 50 --top-attr-names 15 --top-values-per-attr 3`, exit 0.

```
[extract] categories=50 attr_names=15 attr_values=9 elapsed_s=3.5
[ollama_client:draft] model=gemma3:27b locale=nl_NL segments=74 cache_hits=44 drafted=30 batches=2
[ollama_client:second_draft] model=translategemma:27b locale=nl_NL segments=74 cache_hits=12 drafted=62
[draft-timing] primary_s=58.8 second_s=29.9
[build] locale=nl_NL total=74 auto_pass=63 needs_review=11 termbase_override=0 csv=research/localisation/glossary/glossary-nl_NL-v1.csv receipt=research/localisation/glossary/glossary-nl_NL-v1-receipt.json
```

`py_compile` was run on both new modules and exited 0. `ollama_client.py --selftest` ran the mask
round-trip check on 5 fixed strings (all PASS) plus a live draft of the same 5 strings on the pod
(all correct Dutch, all masks restored correctly, exit 0) — see the selftest transcript in the
session; not re-included here to keep this report short.

## Counts

- **Total terms drafted: 74** (50 category, 15 attribute name, 9 attribute value).
- **Auto-pass: 63 (85.1%).** **Needs review: 11 (14.9%).** **Termbase overrides: 0** in this
  sample (the top-300/top-140 termbase overlap is expected to be much higher once the full
  attribute sweep runs — this bounded run's 15 attribute names mostly didn't collide with the
  existing IT-hardware termbase P001-P140).
- **Disagreement distribution** (gemma3 vs. translategemma, normalised edit distance):
  0.0–0.1: 49, 0.1–0.3: 9, 0.3–0.5: 8, 0.5–1.0: 8.
- **needs_review reasons, all 11 rows:** `high-disagreement` (8: Cases, Inkjet Ink Cartridges,
  Stands, Package width/depth/height/weight, Operating relative humidity) and `title-case` (3:
  Internal/External Solid State Drives, External Hard Drives — the source strings are Title Case
  and the primary model partly carried that over; the gate caught it correctly).
- Categories extracted overall (full corpus, not all drafted): **271**. Attribute names: **300**.
  Attribute values: **1,946**. These are ready; only a subset was drafted in this run (see below).

## 15 example rows (categories + attribute names + attribute values)

| term_en | term_nl | article | confidence | disagreement | needs_review |
|---|---|---|---|---|---|
| Computers & Accessories | Computers en accessoires | — | 1.0 | 0.0 | False |
| Decals | Stickers | de | 1.0 | 0.0 | False |
| USB Cables | USB-kabels | de | 1.0 | 0.0 | False |
| Chargers & Adapters | Opladers en adapters | — | 1.0 | 0.0 | False |
| Traditional Laptops | Traditionele laptops | de | 1.0 | 0.0 | False |
| Computer Cases | Computerbehuizingen | de | 1.0 | 0.0 | False |
| CD & DVD Drives | CD- en dvd-stations | de | 1.0 | 0.0 | False |
| Package width | Pakketbreedte | de | 1.0 | 0.88 | **True** (high-disagreement) |
| Package weight | Pakketgewicht | het | 1.0 | 0.88 | **True** (high-disagreement) |
| Internal Solid State Drives | Interne Solid State Drives | de | 1.0 | 0.214 | **True** (title-case) |
| External Hard Drives | Externe Harde Schijven | de | 1.0 | 0.0 | **True** (title-case) |
| Product colour | Productkleur | de | 1.0 | 0.0 | False |
| Black | Zwart | het | 1.0 | 0.0 | False |
| White | Wit | het | 1.0 | 0.0 | False |
| Grey | Grijs | het | 1.0 | 0.0 | False |

Note: compound formation is consistently correct (Computerbehuizingen, Pakketbreedte,
Pakketgewicht, Productkleur, USB-kabels with the abbreviation hyphen, "CD- en dvd-stations" with
the coordination hyphen) — this is the specific defect the style guide's anti-MT checklist #1/#2
targets, and the drafted output is clean of it in this sample.

## Files

- `scripts/localisation/ollama_client.py` (new, 513 lines) — `draft()`, `second_draft()`,
  `disagreement()`, `mask_text()`/`unmask_text()`, sqlite TM cache, `--selftest`.
- `scripts/localisation/glossary/build_glossary.py` (new, ~420 lines) — extraction (a)+(b), gate
  reuse from `check_po.py` (import with a local fallback copy if that file is mid-edit), termbase
  override, CSV/receipt/brief output. New flags beyond the card's spec: `--max-categories`,
  `--top-attr-names`, `--top-values-per-attr` (all default to the full spec; used here only to
  bound this run under pod contention).
- `research/localisation/glossary/glossary-nl_NL-v1.csv` (74 rows + header).
- `research/localisation/glossary/glossary-nl_NL-v1-receipt.json`.
- `research/localisation/glossary/glossary-nl_NL-v1-reviewer-brief.md`.
- `research/localisation/glossary/tm_ollama.sqlite` (356 rows: 282 gemma3, 74 translategemma —
  includes drafts from the larger in-progress attempt before the scope cut, all reusable).
- `research/localisation/glossary/build_run.log` (this run's receipts).

## Scaling to the full spec

Re-run without the bounding flags: `python scripts/localisation/glossary/build_glossary.py --locale nl_NL`.
Because caching is keyed on `(source, context, locale, style_ver, termbase_ver, model)`, every term
already drafted here (74 terms x 2 models = up to 148 cache entries, plus ~106 more gemma3-only
entries from the earlier wider attempt) is reused for free; only the remaining ~2,443 terms need new
pod calls. At this run's warm throughput (~30 items/batch in well under a minute once uncontended)
the full sweep is a matter of tens of minutes when the pod is not contended, or safely resumable in
chunks (`--max-categories`, `--top-attr-names`, `--top-values-per-attr`) if it still is — the script
is idempotent and safe to kill/restart at any point.
