# Prompt Validation Report

- Prompt: `prompts\execution\THEME2EXSEL_REMAINING_LOCALE_PAGES_OPUS_20261010.md`
- SHA-256: `92d57672036a76250540eb5f55325fa7425615fd0305fd5a9ef3cc6e9bbc8051`
- Score: `111/111` (100.0%)
- Verdict: `PASS`
- Hard failures: `none`

## Automated Checks

| Check | Status | Weight | Hard Fail | Description |
|---|---:|---:|---:|---|
| `title` | PASS | 3 | no | Prompt has a Markdown title |
| `mission` | PASS | 5 | yes | Prompt states mission, objective, or acceptance outcome |
| `execution_qa_authority` | PASS | 10 | yes | Prompt assigns execution and independent Codex final authority |
| `execution_role` | PASS | 8 | yes | Prompt assigns an execution controller |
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

This validator checks prompt structure only. Execution evidence and independent Codex semantic QA are still required before execution.
