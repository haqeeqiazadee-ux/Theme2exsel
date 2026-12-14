#!/usr/bin/env python3
"""Validate execution prompts against the amazon-dropship prompt contract.

This is a structural gate, not a substitute for semantic QA. It checks that an
execution prompt carries the project-required roles, boundaries, automation
workflow, safety rails, validation path, and result packet before an agent uses
it as an execution contract.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPORT_DIR = ROOT / "qa" / "prompt-validation"


@dataclass(frozen=True)
class Check:
    check_id: str
    description: str
    weight: int
    terms_any: tuple[str, ...] = ()
    terms_all: tuple[str, ...] = ()
    terms_forbidden: tuple[str, ...] = ()
    regex_any: tuple[str, ...] = ()
    hard_fail: bool = False


CHECKS: tuple[Check, ...] = (
    Check("title", "Prompt has a Markdown title", 3, regex_any=(r"(?m)^#\s+\S+",)),
    Check(
        "mission",
        "Prompt states mission, objective, or acceptance outcome",
        5,
        terms_any=("mission", "objective", "acceptance", "final verdict"),
        hard_fail=True,
    ),
    Check(
        "execution_qa_authority",
        "Prompt assigns execution and independent Codex final authority",
        10,
        terms_all=("codex", "authority"),
        terms_any=("owns execution", "codex owns final qa", "final qa decision", "final authority"),
        hard_fail=True,
    ),
    Check(
        "execution_role",
        "Prompt assigns an execution controller",
        8,
        terms_any=("owns execution", "execution lane", "execution controller"),
        hard_fail=True,
    ),
    Check(
        "python_first_workflow",
        "Prompt requires Python-first automation workflow",
        8,
        terms_all=("python",),
        terms_any=("python-first", "python scripting", "deterministic python", "python scripts"),
        hard_fail=True,
    ),
    Check(
        "delegation_routing",
        "Prompt includes delegation or routing logic",
        8,
        terms_any=("delegate", "delegation", "routing", "assign roles", "waves"),
        hard_fail=True,
    ),
    Check(
        "source_of_truth",
        "Prompt lists source-of-truth files or context",
        8,
        terms_any=("source of truth", "source set", "required context", "first source"),
        hard_fail=True,
    ),
    Check(
        "scope_non_goals",
        "Prompt defines scope, non-goals, and mutation boundaries",
        8,
        terms_any=("non-goals", "mutation boundaries", "do not:", "scope"),
        hard_fail=True,
    ),
    Check(
        "code_execution_workflow",
        "Prompt includes code execution workflow",
        8,
        terms_any=("workflow", "wave 0", "wave 1", "implement", "rebuild chain"),
        hard_fail=True,
    ),
    Check(
        "speed_performance",
        "Prompt includes speed or minimal-output rules",
        5,
        terms_any=("speed", "performance", "output nothing", "brief wave summary", "brief wave summaries", "minimal"),
        hard_fail=True,
    ),
    Check(
        "safety_guardrails",
        "Prompt includes safety guardrails and secret handling",
        8,
        terms_any=("guardrails", "safety", "never print secrets", "spend governor", "do not push"),
        hard_fail=True,
    ),
    Check(
        "validation_commands",
        "Prompt lists validation commands or proof requirements",
        8,
        terms_any=("validate_next_gen_outputs.py", "pytest", "py_compile", "gh run watch", "verification"),
        hard_fail=True,
    ),
    Check(
        "prompt_validation_workflow",
        "Prompt requires prompt validation workflow",
        8,
        terms_any=("validate_prompt_contract.py", "prompt validation workflow", "local checklist"),
        hard_fail=True,
    ),
    Check(
        "result_packet",
        "Prompt requires a final result or evidence packet",
        8,
        terms_any=("result packet", "final response contract", "report.md", "issue-ledger", "evidence packet"),
        hard_fail=True,
    ),
    Check(
        "codex_final_qa",
        "Prompt states Codex final QA authority",
        8,
        terms_any=("codex final qa", "codex owns final qa", "final qa authority"),
        hard_fail=True,
    ),
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def contains_any(text: str, terms: Iterable[str]) -> bool:
    values = tuple(terms)
    return not values or any(term.lower() in text for term in values)


def contains_all(text: str, terms: Iterable[str]) -> bool:
    values = tuple(terms)
    return all(term.lower() in text for term in values)


def contains_forbidden(text: str, terms: Iterable[str]) -> bool:
    values = tuple(terms)
    return any(term.lower() in text for term in values)


def regex_any(raw_text: str, patterns: Iterable[str]) -> bool:
    values = tuple(patterns)
    return not values or any(re.search(pattern, raw_text) for pattern in values)


def validate_prompt(path: Path) -> dict[str, object]:
    raw_text = path.read_text(encoding="utf-8")
    text = normalize(raw_text)
    sha256 = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    results: list[dict[str, object]] = []
    score = 0
    possible = sum(check.weight for check in CHECKS)
    hard_failures: list[str] = []

    for check in CHECKS:
        passed = (
            contains_all(text, check.terms_all)
            and contains_any(text, check.terms_any)
            and not contains_forbidden(text, check.terms_forbidden)
            and regex_any(raw_text, check.regex_any)
        )
        if passed:
            score += check.weight
        elif check.hard_fail:
            hard_failures.append(check.check_id)
        results.append(
            {
                "id": check.check_id,
                "description": check.description,
                "weight": check.weight,
                "passed": passed,
                "hard_fail": check.hard_fail,
            }
        )

    percent = round((score / possible) * 100, 2)
    verdict = "PASS" if percent >= 90 and not hard_failures else "FAIL"
    return {
        "prompt": str(path),
        "sha256": sha256,
        "score": score,
        "possible": possible,
        "percent": percent,
        "verdict": verdict,
        "hard_failures": hard_failures,
        "checks": results,
    }


def report_paths(prompt_path: Path, report_dir: Path) -> tuple[Path, Path]:
    date_slug = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", prompt_path.stem).strip("_")
    base = report_dir / date_slug / f"{slug}_prompt_validation"
    return base.with_suffix(".md"), base.with_suffix(".json")


def write_report(result: dict[str, object], md_path: Path, json_path: Path) -> None:
    md_path.parent.mkdir(parents=True, exist_ok=True)
    checks = result["checks"]
    assert isinstance(checks, list)
    lines = [
        "# Prompt Validation Report",
        "",
        f"- Prompt: `{result['prompt']}`",
        f"- SHA-256: `{result['sha256']}`",
        f"- Score: `{result['score']}/{result['possible']}` ({result['percent']}%)",
        f"- Verdict: `{result['verdict']}`",
        f"- Hard failures: `{', '.join(result['hard_failures']) or 'none'}`",
        "",
        "## Automated Checks",
        "",
        "| Check | Status | Weight | Hard Fail | Description |",
        "|---|---:|---:|---:|---|",
    ]
    for item in checks:
        status = "PASS" if item["passed"] else "FAIL"
        hard = "yes" if item["hard_fail"] else "no"
        lines.append(
            f"| `{item['id']}` | {status} | {item['weight']} | {hard} | "
            f"{item['description']} |"
        )
    lines.extend(
        [
            "",
            "## Boundary",
            "",
            "This validator checks prompt structure only. Execution evidence and "
            "independent Codex semantic QA are still required before execution.",
            "",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")
    payload = dict(result)
    payload["markdown_report"] = str(md_path)
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt_path", type=Path)
    parser.add_argument("--write-report", action="store_true")
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    prompt_path = args.prompt_path
    if not prompt_path.exists():
        print(f"Prompt not found: {prompt_path}", file=sys.stderr)
        return 2

    result = validate_prompt(prompt_path)
    if args.write_report:
        md_path, json_path = report_paths(prompt_path, args.report_dir)
        write_report(result, md_path, json_path)
        result["report_path"] = str(md_path)
        result["json_report_path"] = str(json_path)

    if args.as_json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(
            f"{result['verdict']} {result['score']}/{result['possible']} "
            f"({result['percent']}%) {prompt_path}"
        )
        if result["hard_failures"]:
            print("hard_failures=" + ",".join(result["hard_failures"]))
        if "report_path" in result:
            print(f"report={result['report_path']}")
        if "json_report_path" in result:
            print(f"json={result['json_report_path']}")

    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
