# Card: build-qa-envision-hourly-stock-r1 (2026-11-12)
Lane: 3 (Codex CLI, workspace-write in C:/q/icqa/envhs_qa, target read-only). QA of Claude's work; author != reviewer.
Objective: independent source-first external QA of the Envision hourly stock job (C:/q/envision-hourly-stock @ ed6b8b9a)
and the 2026-11-12 Set Prices run, per /intelligence-chain-full-qa.
Inputs: C:/q/icqa/envhs_qa/HANDOFF.md; kit C:/q/icqa/envhs_qa/sf (manifest.draft.json, behavior_envhs.py, gate_envhs.py, finalize_manifest.py).
Output: C:/q/icqa/envhs_qa/VERDICT.json + VERDICT.md (ACCEPT|REVISE, helper exit code, receipt/acceptance sha256, P1/P2/P3 with file:line).
Constraints: never run hourly_stock.py (live store writes); no edits in the target; no secrets in outputs.
QA criteria: syntax, semantics, logic, security (allow-list of store fields), business (founder rules quoted in HANDOFF).
