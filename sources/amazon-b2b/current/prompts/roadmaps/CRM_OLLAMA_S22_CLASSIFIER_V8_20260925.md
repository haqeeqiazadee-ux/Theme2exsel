# CRM S22 v8 classifier repair — Ollama execution card

## Roles and authority

The RunPod Ollama coding model owns execution of this bounded proposal. Codex owns final QA authority: Codex Sol owns task routing, independent syntax/semantics/logic/security/business QA, git integration and the final verdict. The model has no acceptance or git authority. Claude's theme2exsel session owns its current pod workload and must finish before this card uses GPU. Antigravity, Python SaaS Gurus and Jules are inactive under the current Claude/Codex coordination rule.

## Source of truth, scope and non-goals

Base on `origin/main` at `996932d8976da7924eeadbdf361b4bb725d858c2`. Own only `scripts/warehouse/s22_delta_classifier.py` and `tests/test_s22_delta_classifier.py`. Reuse the existing classifier and tests; do not create another S22 pipeline. The frozen read-only input is `E:\s22-evidence-lane-c\packet_v8`; the independent run receipt is `E:\fable-C-s22-conservation-20260924\reports\fable_crm_closure_20260924\v8_full_run_report.json`. The current classifier output at `E:\s22-classifier-v8-20260925` is diagnostic only. It counts 40,121 blocking deltas and 54,615 live-only identities but falsely reports producer/verifier reconciliation false because v8 already includes 19 unsupported ready transitions as blocking `sourcing_state` field deltas. Its heading and JSON result key still say v7.

## Delegation, workflow and speed

Codex delegates this bounded code proposal to one Ollama lane after theme2exsel releases the shared GPU. Do not run parallel inference or pull/unload models while theme2exsel is active. Python-first: inspect the manifest/gate schema and existing code/tests programmatically, then change the smallest code surface. Prefer deterministic parsing and assertions over model inference for data classification. Do not rescan the full 900 MB packet during each iteration; run synthetic tests first and one final frozen-packet check. Keep output concise.

## Required behavior

Detect whether each unsupported ready transition is already represented by a typed blocking `sourcing_state` delta. The v8 packet has exactly 19 such transitions, all 19 represented, so producer G09, independent verifier and typed blockers each equal 40,121. Reconcile producer G09 count to typed blocking deltas plus only *unrepresented* transitions, avoiding double counting. Classify a blocking `sourcing_state` delta with reason `READY_WITHOUT_EVIDENCE` explicitly rather than as `E_UNCLASSIFIED_FIELD`; preserve the total and its blocking status. Accept the verifier's `verifier_blocking_deltas` field in the v8 receipt as well as the existing `blocking_deltas` field. Derive report headings and result keys from the packet/version/counts; remove hard-coded v7 and 42,746/42,727 text. Preserve the v7 behavior, frozen input hashes, deterministic ledger, and fail-closed blocked verdict. Add a synthetic v8 regression test with represented ready transitions and a verifier count. Do not infer business approval from reconciliation.

## Guardrails, mutation boundaries and verification

No API key in prompts, code, logs or artifacts. Do not mutate the frozen packet, production database, recalc queue, provider routing, deployment or theme2exsel files. Do not land ranked products or mark S22 accepted. Run `python -m py_compile scripts/warehouse/s22_delta_classifier.py` and `python -m pytest tests/test_s22_delta_classifier.py -q`, then one v8 read-only classifier execution to a new output directory; compare 40,121 / 54,615 and the independent verifier receipt. The result packet must contain a unified diff, exact commands/exits, before/after reconciliation fields, source hashes, remaining business blockers and rollback instructions. Codex final QA determines whether to commit.

## Prompt validation

Before execution, run `python scripts/oneshot/validate_prompt_contract.py prompts/roadmaps/CRM_OLLAMA_S22_CLASSIFIER_V8_20260925.md --write-report`. Codex runs the sanity pass; with Antigravity inactive, record a local checklist for its unavailable live pass. This card is not executable until validation passes.
