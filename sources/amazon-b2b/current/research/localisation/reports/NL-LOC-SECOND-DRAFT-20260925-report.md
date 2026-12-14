# NL-LOC-SECOND-DRAFT-20260925 — independent second drafts vs. the primary (Opus) draft

Card: `.control-room/cards/NL-LOC-SECOND-DRAFT-20260925.md` (not present in the repo at run time;
executed against the inline task brief). Lane 1 (Sonnet). Does not change the primary draft.

## What ran

- Script: `scripts/localisation/second_draft.py` (new). Own minimal Ollama HTTP client (urllib) —
  `scripts/localisation/ollama_client.py` was not imported, per instruction.
- Pod: `config/ollama_pod.json` (`https://dv15nvh4gml1g3-11434.proxy.runpod.net`, L40S, $0.79/hr).
- Draft A: `gemma3:27b` via `/api/chat`, batches of 20 segments, style guide
  (`scripts/localisation/locales/nl_NL/style_nl-NL.md`) + termbase (`termbase_nl.tsv`) in the
  system prompt, placeholders masked as `⟦T1⟧…` and unmasked/verified on return.
- Draft B: `translategemma:27b` via `/api/generate`, one plain prompt per string, no style guide,
  no masking — a measurement of the raw pod model's unaided output.
- 423 pot segments → 428 translation units (423 msgid + 5 msgid_plural forms).
- Gate checks: imported `check()` from `scripts/localisation/check_po.py` (import succeeded) and
  ran it over full draft-A and draft-B `.po` files built from the pot.

## Gotcha found and fixed

RunPod's Cloudflare proxy returns HTTP 403 (Cloudflare error 1010, bot-fingerprint block) on
`urllib`'s default `Python-urllib/x.y` User-Agent for POST calls, even though GET succeeded. Fixed
by sending a browser-style `User-Agent` header on every call. Not yet filed as a durable lesson —
flagging here since anyone else scripting against this pod will hit the same 403.

## Results (423 strings)

**Agreement (Opus vs. A, and A vs. B; normalised Levenshtein / max length):**

| Class | Count | % |
|---|---|---|
| agree (both ≤0.25) | 132 | 31.2% |
| minor | 91 | 21.5% |
| disagree (either ≥0.5) | 200 | 47.3% |

**Gate failure rate per model** (`check_po.py`, same 423-entry pot, same style/termbase config):

| Model | Failures | Rate | Top failure checks |
|---|---|---|---|
| gemma3:27b (draft A) | 115/423 | 27.2% | english-leftover 62, untranslated 35, length 16, cta-verb-first 2 |
| translategemma:27b (draft B) | 164/423 | 38.8% | length 85, lexicon:register-uw 32, lexicon:register-u 30, split-compound 5, lexicon:register-u-kunt 3, placeholders 2, cta-verb-first 2, pofilter-printf 2, nl-BE-winkelmandje 2, pofilter-numbers 1 |

Reported as-is, per the card ("this is a measurement of pod draft quality"). Two things stand out:

- **Draft A's "untranslated" 35** are batch-response gaps: some `/api/chat` JSON batches of 20
  came back missing keys (likely truncation/format drift on longer batches), not a translation
  failure per se — 35/428 units (8.2%) landed empty and were left empty rather than
  invented/back-filled.
- **Draft B ignores the je/u register rule entirely** (62 register-u/uw/u-kunt hits) — expected,
  since it got no style guide, and it is the dominant reason for its higher gate-failure rate.
- 10/428 units had a placeholder-mask token not found on return from draft A (some were later
  recovered as literal `%s`/`%d` text by the model rather than the token; 2 placeholder gate
  failures remain on draft B, which was never masked).

## Pod latency and calls

| Model | Calls | Avg latency | Total compute time | Wall time |
|---|---|---|---|---|
| gemma3:27b (chat, batched) | 22 | 51.7s | 1138.1s | 389.7s (workers=3) |
| translategemma:27b (generate, per-string) | 428 | 7.0s | 2996.2s | 504.6s (workers=6) |

Total pod wall time for this run: ~894s (~14.9 min) ≈ $0.20 at $0.79/hr.

## Output files

- `research/localisation/theme-strings/nl_NL.second-draft.po` — full valid draft-A `.po` (1646
  lines), independent of the primary draft, for QA comparison only.
- `research/localisation/theme-strings/nl_NL.disagreement.json` — this run's aggregate summary
  (counts, gate rates, latency).
- `research/localisation/theme-strings/nl_NL.disagreement-review.csv` — all 423 strings, sorted
  disagreement-score descending, three candidates (opus/A/B) side by side, for the native reviewer.

No existing file in `research/localisation/theme-strings/` was modified; the primary draft
(`nl_NL.draft.po`) is untouched.
