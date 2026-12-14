#!/usr/bin/env python3
"""Per-file QA gate for the Envision theme2exsel run. Composes existing checks and adds only the two content lints.

--gate-program for run_full_qa.py external mode: prints one JSON object with `verdict` and `failed_check_ids`, and nothing else.
Exit 0 on PASS, 1 on FAIL. One check that cannot run counts as FAIL, so a missing tool never reads as a pass.

  python file_gate.py --repo <worktree> --base <sha> --file <repo-relative> [--file ...]
                      [--guard <disk_first.py>] [--settings <settings.json>] [--php <php>]
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Iterable

DEFAULT_GUARD = "C:/Users/PC/.claude/hooks/disk_first/disk_first.py"
HARNESS_TIMEOUT_S = 1500
DRIVE_ID = re.compile(r"(?<![0-9A-Za-z_-])1[0-9A-Za-z_-]{32,43}(?![0-9A-Za-z_-])|(?:/d/|/folders/|[?&]id=)[0-9A-Za-z_-]{25,}")
HEX_ONLY = re.compile(r"^1[0-9a-f]+$")
TEXT_SUFFIXES = {".py", ".php", ".js", ".mjs", ".ts", ".tsx", ".gs", ".css", ".sql", ".sh", ".ps1", ".yml", ".yaml", ".json", ".md", ".html", ".txt", ".po", ".pot"}
THEME_TREE = ("roadmap/phase2/amazon_own/theme2exsel", "roadmap/phase2/amazon_own/prototype", "roadmap/phase2/homepage_build/assets/fonts", "reports/catalogue_qa/site_f",
              "research/localisation/theme-strings", "docs/legal")
TEST_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("scripts/t2x_envision/", ("tests/t2x_envision",)),
    ("roadmap/phase2/amazon_own/envision-connect/", ("tests/t2x_envision",)),
    ("roadmap/phase2/amazon_own/emails/", ("tests/t2x_envision",)),
    ("roadmap/phase3/woo", ("tests/t2x_envision",)),
    ("scripts/cloud/cloud_crm_sync.py", ("tests/test_cloud_crm_sync_receipts.py", "tests/t2x_envision")),
)


def load_secret_patterns(repo: Path) -> dict[str, re.Pattern[str]]:
    """The repo's own secret patterns (S65 gate), so the two lints can never disagree. Read from source, because importing that module
    runs its argv handling and creates a report folder."""
    tree = ast.parse((repo / "scripts" / "oneshot" / "security_gate_s65.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SECRET_PATTERNS" for t in node.targets):
            code = compile(ast.Expression(node.value), "security_gate_s65", "eval")
            return eval(code, {"re": re, "__builtins__": {}})  # noqa: S307 - our own repo file, only re.compile calls
    raise ValueError("SECRET_PATTERNS not found")


def gate_run(cmd: list[str], cwd: Path | None = None, timeout: int = HARNESS_TIMEOUT_S) -> tuple[int, str]:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "MSYS_NO_PATHCONV": "1"}
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        return 99, f"{type(exc).__name__}: {exc}"
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def added_lines(repo: Path, base: str, rel: str) -> list[str]:
    """Lines this branch adds to one file. A file absent from base counts whole, and so does an untracked one."""
    code, out = gate_run(["git", "-C", str(repo), "cat-file", "-e", f"{base}:{rel}"])
    if code != 0:
        path = repo / rel
        return path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []
    _, diff = gate_run(["git", "-C", str(repo), "diff", "-U0", base, "--", rel])
    return [ln[1:] for ln in diff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]


def lint_syntax(path: Path, php: str) -> Iterable[str]:
    suffix = path.suffix.lower()
    if suffix == ".php":
        code, _ = gate_run([php, "-l", str(path)], timeout=60)
    elif suffix == ".py":
        code, _ = gate_run([sys.executable, "-c", "import ast,sys; ast.parse(open(sys.argv[1],'rb').read())", str(path)], timeout=60)
    elif suffix in (".js", ".mjs"):
        code, _ = gate_run(["node", "--check", str(path)], timeout=60)
    elif suffix == ".gs":
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / (path.stem + ".js")
            shutil.copyfile(path, copy)
            code, _ = gate_run(["node", "--check", str(copy)], timeout=60)
    else:
        return []
    return [] if code == 0 else [f"SYNTAX:{path.name}"]


def lint_drive_ids(lines: list[str], rel: str) -> Iterable[str]:
    hits = [m.group(0) for line in lines for m in DRIVE_ID.finditer(line) if not HEX_ONLY.match(m.group(0))]
    return [f"DRIVE-ID:{rel}"] if hits else []


def lint_secrets(lines: list[str], rel: str, patterns: dict[str, re.Pattern[str]]) -> Iterable[str]:
    text = "\n".join(lines)
    return [f"SECRET:{name}:{rel}" for name, rx in patterns.items() if rx.search(text)]


def short_temp() -> str | None:
    """Deep theme paths overflow MAX_PATH under the usual Windows temp folder, so the throwaway copy prefers a short one."""
    for folder in (os.environ.get("T2X_GATE_TMP"), "C:/q/icqa/tmp", os.environ.get("TEMP")):
        if folder and Path(folder).is_dir():
            return folder
    return None


def harness_theme(repo: Path, rel: str) -> Iterable[str]:
    """package_theme.py mutates its tree, so it only ever runs in a throwaway copy of the parts it reads."""
    with tempfile.TemporaryDirectory(prefix="t2xg", dir=short_temp(), ignore_cleanup_errors=True) as tmp:
        scratch = Path(tmp)
        for part in THEME_TREE:
            source = repo / part
            if source.exists():
                shutil.copytree(source, scratch / part)
        code, out = gate_run([sys.executable, "-X", "utf8", str(scratch / "roadmap/phase2/amazon_own/prototype/scripts/package_theme.py"), "--no-zip"], cwd=scratch)
    return [] if code == 0 else [f"HARNESS:package_theme:rc{code}"]


def harness_dhl(repo: Path, rel: str) -> Iterable[str]:
    code, _ = gate_run([sys.executable, str(repo / "scripts/dhl_sheet/verify_dhl_sheet.py")], cwd=repo)
    return [] if code == 0 else [f"HARNESS:verify_dhl_sheet:rc{code}"]


HARNESSES: tuple[tuple[str, Callable[[Path, str], Iterable[str]]], ...] = (
    ("roadmap/phase2/amazon_own/theme2exsel/", harness_theme),
    ("roadmap/phase2/amazon_own/prototype/scripts/", harness_theme),
    ("scripts/dhl_sheet/", harness_dhl),
)


def pytest_targets(repo: Path, rels: Iterable[str]) -> list[str]:
    found: list[str] = []
    for rel in rels:
        if rel.startswith("tests/") and rel.endswith(".py"):
            found.append(rel)
        for prefix, targets in TEST_MAP:
            if rel.startswith(prefix):
                found += [t for t in targets if (repo / t).exists()]
    return sorted(set(found))


def guard_verify(repo: Path, base: str, rels: list[str], guard: str, settings: str | None) -> Iterable[str]:
    cmd = [sys.executable, guard, "verify", "--repo", str(repo), "--base", base]
    for rel in rels:
        cmd += ["--file", str(repo / rel)]
    if settings:
        cmd += ["--settings", settings]
    code, out = gate_run(cmd)
    try:
        return list(json.loads(out.strip().splitlines()[-1])["failed_check_ids"]) or ([] if code == 0 else ["GUARD:rc"])
    except (ValueError, KeyError, IndexError):
        return ["GUARD:unreadable"]


def stage(name: str, work: Callable[[], Iterable[str]], diag: Path | None) -> list[str]:
    """Run one gate stage. Its failure gets a stable id naming the stage, and the detail goes to the diagnostic file, never to stdout."""
    try:
        return list(work())
    except Exception as exc:  # noqa: BLE001 - a stage that breaks must read as FAIL, never as a pass
        if diag:
            with diag.open("a", encoding="utf-8") as handle:
                handle.write(f"{name}: {type(exc).__name__}: {str(exc)[:400]}\n")
        return [f"STAGE-ERROR:{name}:{type(exc).__name__}"]


def gate(args: argparse.Namespace) -> list[str]:
    repo = Path(args.repo).resolve()
    diag = Path(args.diag) if getattr(args, "diag", None) else None
    fails: list[str] = stage("guard", lambda: guard_verify(repo, args.base, args.file, args.guard, args.settings), diag)
    patterns = load_secret_patterns(repo)
    for rel in args.file:
        path = repo / rel
        if path.is_file():
            fails += lint_syntax(path, args.php)
            if path.suffix.lower() in TEXT_SUFFIXES:
                lines = added_lines(repo, args.base, rel)
                fails += lint_drive_ids(lines, rel)
                fails += lint_secrets(lines, rel, patterns)
    done: set[str] = set()
    for rel in args.file:
        for prefix, harness in HARNESSES:
            if rel.startswith(prefix) and harness.__name__ not in done:
                done.add(harness.__name__)
                fails += stage(harness.__name__, lambda h=harness, r=rel: h(repo, r), diag)
    targets = pytest_targets(repo, args.file)
    if targets:
        code, _ = gate_run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *targets], cwd=repo)
        if code != 0:
            fails.append(f"PYTEST:rc{code}")
    return sorted(set(fails))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--file", action="append", required=True)
    parser.add_argument("--guard", default=DEFAULT_GUARD)
    parser.add_argument("--settings")
    parser.add_argument("--php", default="php")
    parser.add_argument("--diag", help="append scrubbed stage errors to this file; stdout stays the gate contract")
    args = parser.parse_args()
    try:
        fails = gate(args)
    except Exception as exc:  # noqa: BLE001 - a gate that breaks must read as FAIL, never as a pass
        fails = [f"GATE-ERROR:{type(exc).__name__}"]
    print(json.dumps({"verdict": "FAIL" if fails else "PASS", "failed_check_ids": fails}))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
