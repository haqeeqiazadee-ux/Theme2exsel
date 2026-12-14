# E1 round 2 final QA verdict

Agent: codex. Task: E1QA-R2-20261114-2230. Scope: CARD_R2.md, e1_r2.diff, PACKET_E1.md and current disk diff on fix/envision-assistant-eval-quality-20261114 (base fb5ffb1a).

Verdict: approved under CARD_R2 final-round rule: no P1 in changed lines; P2/P3 deferred in service BACKLOG.md. This is offline acceptance, not proof of live evaluation scores.

## Findings

- P2: src/graph.ts:369-375 verifies quotations but not surrounding claims. Against `Returns allowed within 5 days.`, `Returns are allowed for 90 days. "Returns allowed within 5 days" [url]` passes. Existing backlog item 1 is only partially addressed: citation-only now fails, but a valid quote can still launder an unsupported claim. Publish extracts only or verify each substantive claim.
- P2: src/graph.ts:369 normalizes punctuation-only quotations to empty and filters them out. `"Returns allowed within 5 days" and "..." [url]` passes, despite POLICY_SYSTEM prohibiting ellipses. Reject empty normalized quotations rather than silently discarding them.
- P3: eval/text-cases.json numeric sets were regenerated with the service's own rule. Change annotations explain num-01 HDD aliases, num-02/06/07 numeric interpretation, policy-01 Terms with mandatory Returns citation, and policy-08 company details on Privacy. No threshold or case removal found. However, service-derived numeric expected sets are circular and need an independent catalogue-backed audit. This remains a proof limitation rather than evidence that every changed product is correct.

## Technical proof

- `npx vitest run --configLoader native --no-cache`: 24 files, 317 tests passed. MaxListenersExceededWarning observed.
- `npx tsc --noEmit`: exit 0.
- QA copy refreshed from disk, excluding node_modules/dist, preserving dependency junctions. `YOUSELL_ROOT=S:/q/envision-build/ys-e1 node build.mjs`: exit 0, app.mjs 293538 bytes, 24 reused yousell inputs.
- Adapted qa-probe.mjs executed via Python-to-Node stdin, bundling disk exports into QA-copy dist. Independent assertions passed for altered/short quotations, citation-only rejection, headings without blank lines, unchanged-text IDs after insertion, and mixed valid/unknown case IDs. Additional negative probes reproduced both P2 findings above. Initial probe invocation omitted YOUSELL_ROOT and failed alias resolution; corrected invocation passed.

## Semantic correctness and contract/workflow/data-flow mapping

- Input -> guard -> route -> policy/search/image -> guarded output reviewed. Empty visitor message skips guard model only; nonempty messages retain guardInput. OCR is screened by evaluatePromptInjection, and only extracted identifiers enter retrieval; photos enter a multimodal embedder, not a chat LLM. No new OCR-to-chat guard bypass found. The Groq empty-message root cause is reproduced with a stand-in, not confirmed against production.
- Chunker splits at whole sentences/words and line-based top-level headings; clauses remain inside sections. Content-plus-occurrence IDs preserve unchanged section text after a preamble insertion. Duplicate IDs use a deterministic occurrence discriminator.
- Retrieval uses the same policy sparse vocabulary on ingest/query; offline fixture ranking and phrase routing pass. Production dense+sparse ordering remains unverified. Re-ingest policies after deploy because IDs/vectors changed.
- GTIN-12/13/14 search reuses catalogue and indexed evidence retrieval. Joined part numbers preserve exact normalized SKU/MPN matching. Numeric hyphens recognize 48-port; negative 8-port/unstated candidates are dropped in tests.
- Founder no-recoding boundary preserved: no src/lib edits, no replacement engine, no dependency/lockfile changes. Existing ports/adapters extended.
- NIST verification: static typecheck, regression and negative/metamorphic probes passed within scope. OWASP: input guard and OCR paths inspected; offline security suite passed. Supply chain/provenance: unchanged dependencies; local build evidence above. AI eval: strict altered-word probes pass; unsupported surrounding claims remain explicitly deferred P2. No live services, production ingestion, or provider calls during Step 1.
- Graph query CLI failed uv trampoline resolution; inline graph lookup returned no envision-assistant nodes; wiki index inspected. Shared-brain search and reuse gate completed (extend_existing for adapted probe). Worktree explicitly authorized by card overrides stale client-UI lock.

## Disposition

Proceed with service-only change plus required QA certificate and reuse ledger; add P2/P3 to BACKLOG in same commit. Do not merge. Commit/PR and workbook outcomes are reported separately after execution.
