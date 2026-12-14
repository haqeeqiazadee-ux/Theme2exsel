"""Scheduled-task entry for the hourly ads engine (schtasks /tr is capped at 261 characters).
Same hidden runner, interpreter, working folder and UK route as the pricing jobs.

Repository copy (2026-11-28): the interpreter, hidden runner and UK route are machine-specific, so they come from the
environment; the engine and the working folder are this checkout's own copies. Missing variables stop it before anything
runs. Required: LAUNCH48H_PYTHON, LAUNCH48H_PYTHONW, LAUNCH48H_HIDDEN_RUNNER (run_hidden.py), LAUNCH48H_VIA_UK (via_uk.py).
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                    # scripts/t2x_envision/launch48h/dynamic
T2X_DIR = HERE.parents[1]                                 # scripts/t2x_envision: the pricing jobs' working folder
ENGINE = HERE / "ads_engine.py"
REQUIRED = ("LAUNCH48H_PYTHON", "LAUNCH48H_PYTHONW", "LAUNCH48H_HIDDEN_RUNNER", "LAUNCH48H_VIA_UK")


def execute_enabled(folder: Path = HERE) -> bool:
    """B17 (2 Dec 2026): the engine's spend-bearing writes (the Google and Meta control tabs, the store tags) run only while
    the marker file EXECUTE_OK sits beside this file. Without it the hourly run is read-only and still writes its receipt
    (engine_*.json, with the S0 and 10-to-1 checks). Lift the marketing hold by creating EXECUTE_OK; hold again by
    renaming it (never delete). It is a WRITE gate, not a kill switch: rows already published to google_control stay as
    they are, so stopping live ads means pausing them in the Google Ads account itself."""
    return (folder / "EXECUTE_OK").is_file()


def build_cmd(env: dict, execute: bool = False) -> list[str]:
    """The hidden-runner command line, or SystemExit naming every missing variable. --execute only when execute is True, otherwise --heartbeat-only."""
    missing = [k for k in REQUIRED if not env.get(k, "").strip()]
    if missing:
        raise SystemExit("launch_engine: set " + ", ".join(missing))
    cmd = [env["LAUNCH48H_PYTHONW"], "-X", "utf8", env["LAUNCH48H_HIDDEN_RUNNER"], "ads-engine", "--cwd", str(T2X_DIR),
           env["LAUNCH48H_PYTHON"], "-X", "utf8", env["LAUNCH48H_VIA_UK"], str(ENGINE)]
    # unarmed: --heartbeat-only publishes just the halting control_meta heartbeat, so the Ads script reports "not armed", not a missing tab
    return cmd + ["--execute"] if execute else cmd + ["--heartbeat-only"]


def main() -> int:
    return subprocess.call(build_cmd(dict(os.environ), execute_enabled()), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


if __name__ == "__main__":
    sys.exit(main())
