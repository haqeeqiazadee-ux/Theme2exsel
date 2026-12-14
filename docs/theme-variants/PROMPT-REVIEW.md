# Prompt validation and Codex sanity pass

- Date: 2026-12-14.
- Agent: codex.
- Artifact: `START-CLAUDE.md` and its two repository-local companion guides.
- Classification: `extend_existing` (reuse gate completed against the Theme2exsel source collection).
- Final prompt verdict: **PASS**. This is prompt/source-packet validation, not validation of future theme implementations or permission to deploy them.

## Structural gate

Command: `python scripts/oneshot/validate_prompt_contract.py START-CLAUDE.md --write-report`.

Final result: **111/111, 100%, PASS**, with no hard failures. The exact prompt hash is recorded in `qa/prompt-validation/2026-12-14/START-CLAUDE_prompt_validation.json`. The validator was copied unchanged into this repo so the restricted Claude agent can run the same gate; it is structural only.

## Independent Codex sanity pass

A separate read-only Codex code-reviewer reviewed the master prompt, source guide, project matrix, reference provenance, copied validator and relevant project briefs. It independently verified all 176 reference files against SHA-256 and Git blob IDs and checked the provenance counts/size.

Accepted feedback:

| Finding | Correction | Recheck |
|---|---|---|
| A global UPI requirement could wrongly disable service-package sales or complete reports containing unmatched lines | Limited identity gating to merchandise/product offers; preserved independently gated P4 service purchases, P8 unmatched report delivery and P6 unlinked research | PASS |
| Some manifest/inventory names were only relative to the previous table cell rather than the repository root | Replaced them with complete repository-relative paths | PASS |

Additional producer correction: explicit instructions distinguish a repo connection from actual file-write/shell/WordPress capabilities. A read-only agent must produce actual patches and label checks unrun, rather than fabricate files or runtime success.

Final staging check also identified inherited whitespace warnings in the exact historical reference. The prompt explicitly requires recording these baseline warnings separately, keeping the reference unchanged, and passing checks for newly authored/modified code. The new prompt/tooling/metadata whitespace check passed.

Final independent verdict: **PASS; no remaining material issues**. No feedback was rejected. Parent Codex retains final authority for this prompt package.

## Unavailable independent lanes and local substitute

No live Antigravity review was performed: that lane is not activated under the current Claude/Codex coordination rule. No external Gurus or Jules review is claimed. The same checklist was applied locally and in the independent Codex pass: role/authority assignment, routing, source-of-truth paths, repo-only access, mutation scope, Python-first execution, performance, secret handling, business gates, verification commands, evidence packet and deferred final Codex QA.

The future implementation still requires the briefs' Gate B reviews and founder approvals before merge/deploy. This packet does not impersonate an Opus production review or certify unavailable backends.

## Reference verification

- Theme version: `1.2.5-dev`.
- Source commit: `870203585c704a6f8f2f3c59d0ff311a0163723e`.
- Exact theme subtree: `801be6ec847bfbdae8d0272d49c3fb261ff90a9d`.
- Files: 176; bytes: 7,666,989.
- All file SHA-256 and original Git blob hashes match the source manifest.
- High-confidence credential-pattern scan: zero matches; no credential values were printed.
- Production claim is limited to P1's dated report of a 2026-12-02 match. No fresh live-server hash audit or browser/computed-style parity test is claimed.
- Existing theme/suite source, all eight briefs and workflows are unchanged by this packet.

## Execution boundary

Claude receives everything necessary to read the task and original theme inside this repository. Missing backend code, credentials, commercial approvals and live infrastructure are explicitly blocked dependencies, not hidden prerequisites or invented integrations. The expected work product is eight original-structure variations with tested local behavior, complete integration boundaries and honest external activation blockers.
