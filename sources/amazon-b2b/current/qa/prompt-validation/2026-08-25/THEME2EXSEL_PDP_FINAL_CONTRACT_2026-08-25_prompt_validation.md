# Prompt Validation Report

- Prompt: `reports\product_database_full_ledger\THEME2EXSEL_PDP_FINAL_CONTRACT_2026-08-25.md`
- SHA-256: `763e6c111e1b22d44491b866bb3e2cbe69b52279deed1da4d30eb99fa225378c`
- Score: `111/111` (100.0%)
- Verdict: `PASS`
- Hard failures: `none`

## Automated Checks

| Check | Status | Weight | Hard Fail | Description |
|---|---:|---:|---:|---|
| `title` | PASS | 3 | no | Prompt has a Markdown title |
| `mission` | PASS | 5 | yes | Prompt states mission, objective, or acceptance outcome |
| `claude_codex_only_roles` | PASS | 10 | yes | Prompt assigns Claude execution and Codex final authority only |
| `claude_execution_role` | PASS | 8 | yes | Prompt assigns Claude execution role |
| `python_first_workflow` | PASS | 8 | yes | Prompt requires Python-first automation workflow |
| `delegation_routing` | PASS | 8 | yes | Prompt includes delegation or routing logic |
| `source_of_truth` | PASS | 8 | yes | Prompt lists source-of-truth files or context |
| `scope_non_goals` | PASS | 8 | yes | Prompt defines scope, non-goals, and mutation boundaries |
| `code_execution_workflow` | PASS | 8 | yes | Prompt includes code execution workflow |
| `speed_performance` | PASS | 5 | yes | Prompt includes speed or minimal-output rules |
| `safety_guardrails` | PASS | 8 | yes | Prompt includes safety guardrails and secret handling |
| `validation_commands` | PASS | 8 | yes | Prompt lists validation commands or proof requirements |
| `prompt_validation_workflow` | PASS | 8 | yes | Prompt requires prompt validation workflow |
| `result_packet` | PASS | 8 | yes | Prompt requires a final result or evidence packet |
| `codex_final_qa` | PASS | 8 | yes | Prompt states Codex final QA authority |

## Boundary

This validator checks prompt structure only. Claude execution evidence and Codex semantic QA are still required before execution.
