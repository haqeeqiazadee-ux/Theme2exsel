# NL-LOC-FIX-M2C-20260925 — report

Card: `.control-room/cards/NL-LOC-FIX-M2C-20260925.md` (card file was missing at task
start; authored retroactively from the task assignment before any mutation, matching
the sibling `NL-LOC-FIX-M1B-20260925.md` format). Fixes Codex NLQ2-009
(`research/localisation/qa/NL-LOC-M2-QA-20260925-verdict.md`).

## 1. In-band draft marking

- `scripts/localisation/content_drafts/customizer_content.py`: writer now emits a
  `# DRAFT - ...` banner comment as the CSV's first line and a `status` column
  (`DRAFT` on every row, translatable and not-translated alike) — the root fix, so
  every future regeneration self-marks. Same change applied to the file already on
  disk (58 data rows, 1 header, 1 banner).
- The 5 legal `.md` drafts and `email-types.nl_NL.draft.md` already carried their
  `**DRAFT - requires native + legal review.**` banner; verified present, unchanged.
- `receipt.json` gained a `draft_banner_check` block recording the check per file
  (all `true`).

## 2. Warranty assignment

The two legal-page drafts (`algemene-voorwaarden-zakelijk`, `retour-en-garantiebeleid-
zakelijk`) already stated the correct position — Exsel assigns/transfers ("draagt
over") whatever manufacturer warranty it holds, adds nothing of its own — sourced
faithfully from `legal_briefs.py`'s English bullets, so no change was needed there
(confirmed by inspection and by the "legal" gate mode, both clean).

The defect was in the **customizer CSV** only: `t2x_term_7_text`'s Dutch draft read
"We wijzen je op de garantie- of waarborgrechten..." (we point out/draw attention to
the rights) before a separate sentence mentioned transfer — exactly the weakening
NLQ2-009 flagged. Corrected to mirror the legal drafts' assignment framing in the
customizer's "je/jouw" register: "We dragen aan jou alle garantie- of waarborgrechten
over die we hebben ten opzichte van de fabrikant. Dit draagt onze rechten over; het
voegt er niets aan toe." This is the founder's/legal-brief's own proposed position
(`research/localisation/counsel/NL-LOC-counsel-questions-20260925.md` carries no
separate warranty ruling; the position comes from `legal_briefs.py`'s DOCUMENTS,
already restated correctly in both legal-page drafts).

## 3. Anglicisms and Dutch fixes (via gates)

`scripts/localisation/content_drafts/gates.py` FORBIDDEN list extended with 4 new
NLQ2-009-specific patterns, each with a selftest regression case (`SELFTEST_CASES`,
`gates.py --selftest` or `python -m scripts.localisation.content_drafts.gates`):

| gate_id | catches | fix applied |
|---|---|---|
| `anglicism-restocking-fee` | "restocking fee" left untranslated | -> `herinslagkosten` (the term `draft_legal.py`'s own SYSTEM_PROMPT already locks) |
| `wrong-term-verzendingbevestiging` | non-standard compound "Verzendingbevestiging" | -> `Verzendbevestiging` (matches the legal drafts) |
| `weakened-warranty-assignment` | "wijst/wijzen ... op de garantie/waarborg" | -> assignment language ("dragen over") |
| `grammar-een-herinslagkosten` | "een herinslagkosten" (singular article on a plural/mass noun) | -> "gelden herinslagkosten" |

New module `scripts/localisation/content_drafts/repair_failing.py` re-gates every
existing customizer-CSV row and the B2B terms grammar bug, tries **one pod re-draft of
only the failing paragraph** (reusing `customizer_content.SYSTEM_PROMPT`, `gemma3:27b`,
`config/ollama_pod.json`, `curl/8.4.0` User-Agent already set in
`ollama_client.chat_once` for the Cloudflare proxy) — never the whole document — then
falls back to a minimal, already-approved-terminology correction only if the pod is
unreachable.

**Pod outcome:** the endpoint (`https://dv15nvh4gml1g3-11434.proxy.runpod.net`)
resolved via DNS but the 3 repair calls all timed out (25 s each, connection-level
timeout, not a Cloudflare 403 — general internet egress confirmed working separately).
This is an environment/pod-availability limitation, not a code defect. Because the
required fallback text for these 3 rows reuses wording already vetted and gate-clean
elsewhere in the same reviewed corpus (the two legal-page drafts, and the termbase
locked into `draft_legal.py`'s own prompt) rather than inventing new prose, the
fallback was applied and each row is marked `manual-fallback-pod-unreachable` in its
`gate_flags` column so the substitution is auditable, not silent. A pod-connected
rerun of `repair_failing.py` before native/legal review would still be worthwhile to
get a fresh LLM draft rather than the reused fallback, though gates now pass either
way.

Unrelated pre-existing flags (`length-overrun` on `t2x_term_0_label`/`t2x_term_5_label`,
`officialese` in `privacyverklaring.nl_NL.draft.md`) were left untouched — out of
NLQ2-009's scope.

`[FOUNDER: ...]` placeholders: unchanged (none of the touched paragraphs contained
one). Legal-doc third person / customizer "je" register / verb-first CTAs: unaffected
— no label or CTA string was touched, only body sentences.

## 4. Final acceptance field

`receipt.json` top level: `"final_acceptance": "pending_native_legal_or_founder"`.

## Changed paragraphs per document

| Document | Paragraphs changed |
|---|---|
| `customizer-content.nl_NL.draft.csv` | 3 (`t2x_term_2_text`, `t2x_term_4_text`, `t2x_term_7_text`) + 58/58 rows gained `status=DRAFT` + 1 file-level banner line added |
| `legal/algemene-voorwaarden-zakelijk.nl_NL.draft.md` | 1 (Cancellation clause grammar) |
| `legal/retour-en-garantiebeleid-zakelijk.nl_NL.draft.md` | 0 (already correct) |
| `legal/privacyverklaring.nl_NL.draft.md` | 0 |
| `legal/cookieverklaring.nl_NL.draft.md` | 0 |
| `legal/footer-identity-block.nl_NL.draft.md` | 0 |
| `email-types.nl_NL.draft.md` | 0 (banner already present) |
| `receipt.json` | additive only: `final_acceptance`, `repair_nlq2_009`, `draft_banner_check` |

## Verification

- `py_compile` on all touched modules (`gates.py`, `customizer_content.py`,
  `repair_failing.py`, `run_content_drafts.py`): exit 0.
- `python -m scripts.localisation.content_drafts.gates` (selftest): `cases=4
  caught=4 missed=0 clean_control_failures=0`.
- `python -m scripts.localisation.content_drafts.repair_failing`: first run
  `csv_rows_failing_before=3 pod_repaired=0 fallback_used=3 still_failing=0`; rerun
  (idempotency check) `csv_rows_failing_before=0 ... pod_calls=0` — confirms 0
  unresolved failures and no residual drift.
- Full customizer-CSV gate sweep (25 translatable rows, length gate excluded as
  out-of-scope/pre-existing): **0 failing**.
- Full legal-drafts forbidden-pattern/compound sweep (5 docs): all clean except the
  pre-existing, out-of-scope `officialese` flag in `privacyverklaring.nl_NL.draft.md`.

## Blockers

- RunPod endpoint unreachable this session (connection timeout, not a Cloudflare
  block); the 3 corrected customizer paragraphs used an already-approved-terminology
  fallback instead of a fresh pod draft. Recommend a pod-connected rerun of
  `repair_failing.py` before native/legal sign-off.
- As before this card: `final_acceptance` stays `pending_native_legal_or_founder` —
  no artifact here is cleared for publication; Codex QA gate still required.
