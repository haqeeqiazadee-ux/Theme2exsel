# NL-LOC-PACKS-20261208 — Codex: draft the new theme2exsel 2.0.0 interface strings

## Mission and objective
Translate the missing WordPress B2B ecommerce interface strings of theme2exsel 2.0.0 for the locales named in the dispatch line, so every language pack is complete up to the native-review gate.

## Roles and authority
- Codex owns execution of this translation job. Codex owns final QA, in a separate read-only session, and git authority for the resulting packs.
- Claude authored this card, merges the output through the repo pipeline and does not self-certify.
- Antigravity, Jules and Python SaaS Gurus: not used for this task.

## Delegation and routing
Codex-owned task delegation: one Codex session per locale group; no subagents needed. Escalate to Claude only if an input file is unreadable.

## Source of truth, scope, non-goals, mutation boundaries
- Source of truth: `in/<locale>.json` (locale, register, plural rule, forbidden terms, term base, style guide, segments).
- Scope: write exactly `out/<locale>.json` for each named locale, shaped `{"locale": "..", "translations": {"<id>": ["form0", ..]}}`.
- Non-goals: no product data, no theme code, no legal text changes, no review sign-off.
- Mutation boundary: only files under `out/` (plus temporary helper scripts there). Nothing outside this folder.

## Translation rules
Native commercial interface language for business buyers, never word-for-word. Use the register and pronoun in the job file consistently, sentence case, the term base wording. Keep printf and brace placeholders, HTML tags, entities, brand and model names exactly. Plural entries need exactly `nplurals` forms in CLDR order. Never add exclamation marks, urgency, offers, discounts, ratings, reviews or legal claims. Regional variants (de_AT, de_CH, fr_BE, nl_BE) follow their own usage; de_CH writes no sharp s.

## Code execution workflow (Python-first automation)
Use Python to read the job files and write the JSON (UTF-8, ensure_ascii=False). Translate the strings yourself; do not call any translation service. Then run the checker and fix only the failing ids.

## Speed and performance rules
One locale at a time, one write per locale, no file dumps in the transcript, at most two repair passes.

## Safety guardrails
No network calls, no git commands, never open `.env` or credential files, never print secrets.

## Verification commands and proof
`python check.py <locale> ...` must report `bad 0` for every named locale.

## Prompt validation workflow
This card was run through `scripts/oneshot/validate_prompt_contract.py` before dispatch. Codex performs final QA in a separate session before any commit.

## Result packet
Final response: one line per locale with segment count and checker result, plus any string you could not translate faithfully.
