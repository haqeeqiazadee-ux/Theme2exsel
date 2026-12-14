#!/usr/bin/env python3
"""One daily MOQ cycle for envision-connect.com: feed the tab, then send what changed to the store through moq_sync's own gates.

moq_sync already refuses a write without a verified backup, and a full write without today's clean canary of 10 rows. This runs that sequence:
feed, dry run, backup, canary, dry run again, full write. It stops at the first failure with the store as the last good step left it. It never
computes an MOQ. After a good cycle, and only once Set Prices has applied, set_prices.py check re-verifies its prices (see set_prices_followup). Over MAX_DELTAS changes in one day it stops and asks for a person, because that means something upstream moved.

  python moq_daily.py            prints what a cycle would do (feed and sync dry runs), writes nothing
  python moq_daily.py --execute  the real cycle; its first dry run also records every product's MOQ status for the ITScope
                                 planner (moq_sync --record-status: app.envision_catalogue_status)
Every run appends one line to reports/t2x_envision/moq/daily_runs.jsonl.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "reports" / "t2x_envision" / "moq"
LOG = OUT / "daily_runs.jsonl"
# EU routes are PARKED (founder 2026-11-24, after Codex's EU go-live punch list): the daily task makes no EU call at all (no pricing,
# no DHL or Keepa spend, no store write). Flip to True only when that punch list is done and the founder opens EU sales.
EU_ROUTES_LIVE = False
MAX_DELTAS = 2000
CANARY = 10
STEP_TIMEOUT_S = 3000
STEP_TIMEOUT_RC = 124   # the step ran past STEP_TIMEOUT_S and was killed


def run_script(name: str, *args: str) -> tuple[int, dict[str, Any]]:
    """The script's exit code and its last line as JSON. Its output stays out of the log unless it is the receipt.
    A step that runs past STEP_TIMEOUT_S is killed and counts as a failed step (rc 124), so the cycle stops through its normal
    failure path (EU approvals cleared, a status row logged) instead of crashing with no row (the 2026-11-27 05:30 run)."""
    try:
        done = subprocess.run([sys.executable, str(HERE / name), *args], capture_output=True, encoding="utf-8", errors="replace",
                              timeout=STEP_TIMEOUT_S, cwd=str(ROOT))
    except subprocess.TimeoutExpired:
        return STEP_TIMEOUT_RC, {"error": f"{name} timed out after {STEP_TIMEOUT_S} s"}
    lines = [line for line in (done.stdout or "").splitlines() if line.strip()]
    try:
        receipt = json.loads(lines[-1]) if lines else {}
    except ValueError:
        receipt = {}
    if done.returncode != 0 and isinstance(receipt, dict) and "error" not in receipt:
        receipt = {**receipt, "error_class": failure_class(done.stderr)}   # the exception class only: a message can carry a DSN or a key
    return done.returncode, receipt


def failure_class(stderr: str | None) -> str:
    """The exception class on the last line of a traceback ("psycopg.OperationalError: ..." -> "psycopg.OperationalError"), else ""."""
    for line in reversed((stderr or "").strip().splitlines()):
        match = re.match(r"^([A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt))\b", line.strip())
        if match:
            return match.group(1)
        if line.strip() and not line.startswith((" ", "\t")):
            break
    return ""


def cycle(execute: bool, run: Callable[..., tuple[int, dict[str, Any]]], backup: Callable[[], str], latest_receipt: Callable[[], str]) -> dict[str, Any]:
    """The sequence, with the three outside actions passed in. Returns one result row."""
    out = {"execute": execute, "steps": []}

    def stop(reason: str) -> dict[str, Any]:
        return {**out, "status": "stopped", "reason": reason}

    feed_args = ["--execute"] if execute else []
    code, feed = run("moq_feed.py", *feed_args)
    out["steps"].append({"feed": feed.get("counts"), "rc": code})
    if code != 0:
        return stop("feed failed")
    # An executed cycle records every product's MOQ status for the ITScope planner here, once a day, whatever the deltas.
    code, dry = run("moq_sync.py", *(["--record-status"] if execute else []))
    deltas = int(dry.get("deltas", -1))
    out["steps"].append({"dry_run_deltas": deltas, "rc": code, **({"status_table": dry["status_table"]} if "status_table" in dry else {})})
    if code != 0 or deltas < 0:
        return stop("dry run failed")
    if deltas > MAX_DELTAS:
        return stop(f"{deltas} changes in one day is over the {MAX_DELTAS} limit")
    if not execute or deltas == 0:
        return {**out, "status": "ok", "deltas": deltas}
    stamp = backup()
    if not stamp:
        return stop("backup failed")
    code, canary = run("moq_sync.py", "--execute", "--limit", str(CANARY), "--plan", dry["plan"], "--stamp", stamp)
    out["steps"].append({"canary_written": canary.get("written"), "rc": code})
    if code != 0:
        return stop("canary failed")
    code, dry2 = run("moq_sync.py")
    remaining = int(dry2.get("deltas", -1))
    out["steps"].append({"remaining": remaining, "rc": code})
    if code != 0 or remaining < 0:
        return stop("second dry run failed")
    if remaining:
        code, full = run("moq_sync.py", "--execute", "--plan", dry2["plan"], "--stamp", stamp, "--canary", latest_receipt())
        out["steps"].append({"full_written": full.get("written"), "refused": full.get("refused"), "rc": code})
        if code != 0:
            return stop("full write failed")
    return {**out, "status": "ok", "deltas": deltas, "backup": stamp}


def set_prices_followup(execute: bool, run: Callable[..., tuple[int, dict[str, Any]]], backup: Callable[[], str], applied: Callable[[], bool], stamp: str) -> dict[str, Any] | None:
    """After moq_sync: Set Prices re-checks its products against MOQ.gs's authoritative MOQ. Nothing at all unless a Set Prices apply
    receipt exists. Writes only on --execute, only when the dry check found products to hold or re-price, and only behind a verified backup."""
    if not applied():
        return None
    code, dry = run("set_prices.py", "check")
    resumed = code == STEP_TIMEOUT_RC
    if resumed:   # the killed pass saved the DHL quotes it had fetched (set_prices_quotes, 24 h): one more pass continues from them
        code, dry = run("set_prices.py", "check")
    step: dict[str, Any] = {"set_prices_check": {k: dry.get(k) for k in ("none", "wait", "hold", "reprice", "actions", "skipped", "error")}, "rc": code}
    if resumed:
        step["resumed_after_timeout"] = True
    if not execute:
        return step
    if code != 0:   # Codex PR 371 R4 #1: stopping before the EU stage clears today's EU approvals
        return {**step, **eu_invalidate(run)}
    if int(dry.get("actions") or 0):
        stamp = stamp or backup()
        if not stamp:
            return {**step, "rc": 1, "refused": "backup failed", **eu_invalidate(run)}
        code, done = run("set_prices.py", "check", "--execute", "--stamp", stamp)
        step = {**step, "set_prices_written": done.get("written"), "refused": done.get("refused"), "rc": code}
        if code != 0:
            return {**step, **eu_invalidate(run)}
    if not EU_ROUTES_LIVE:
        return step
    eu = eu_followup(run, backup, stamp)
    # Codex PR 371 R1 #10: the UK/NL result stays as evidence, but an EU failure fails the day's status (rc), so it is seen
    return {**step, **eu, "rc": eu["set_prices_eu"]["rc"]}


def eu_followup(run: Callable[..., tuple[int, dict[str, Any]]], backup: Callable[[], str], stamp: str) -> dict[str, Any]:
    """EU routes (founder 2026-11-23): after the UK/NL check, prove and write the day's B2B prices for the other EU members on the
    store state that check left (set_prices.py eu). A failure leaves UK/NL prices as they are; the EU approvals then lapse with their
    oldest input (the store sells nothing at a listed price outside the UK and the NL), and the day reports the failure."""
    stamp = stamp or backup()
    if not stamp:
        cleared = eu_invalidate(run)["set_prices_eu"]
        return {"set_prices_eu": {"refused": "backup failed", "invalidated": cleared.get("invalidated"), "rc": 1}}
    code, done = run("set_prices.py", "eu", "--execute", "--stamp", stamp, "--refresh-amazon")
    keys = ("products_priced", "products_cleared", "country_prices", "written", "read_back_failures", "refused", "error", "skipped")
    return {"set_prices_eu": {k: done.get(k) for k in keys} | {"rc": code}}


def eu_invalidate(run: Callable[..., tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    """Codex PR 371 R4 #1: the day stopped before the EU stage, so no EU approval may outlive it: clear every live one (set_prices.py
    eu --invalidate; clearing needs no backup). Reported under set_prices_eu; the day already reports its own failure. Parked: nothing."""
    if not EU_ROUTES_LIVE:
        return {}
    code, done = run("set_prices.py", "eu", "--invalidate", "--execute")
    return {"set_prices_eu": {"invalidated": done.get("invalidated"), "invalidate_error": done.get("invalidate_error") or done.get("error"),
                              "rc": code}}


def set_prices_out() -> Path:
    """Set Prices' state folder (plans, receipts, the active feed). This task runs from its own worktree, so SET_PRICES_OUT
    (the environment, else this checkout's .env.local) points it at the one shared folder; unset: this checkout's own."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import moq_sync  # noqa: PLC0415

    value = os.environ.get("SET_PRICES_OUT", "").strip() or moq_sync.env_local_value("SET_PRICES_OUT", ROOT)
    return Path(value) if value else ROOT / "reports" / "t2x_envision" / "set_prices"


def set_prices_applied(folder: Path | None = None) -> bool:
    return any((folder or set_prices_out()).glob("apply_receipt_*.json"))


def real_backup() -> str:
    sys.path.insert(0, str(HERE))
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        result = live_ops.take_backup(client)
    finally:
        client.close()
    return result["stamp"] if result.get("verdict") == "PASS" else ""


def latest_moq_receipt() -> str:
    found = sorted(OUT.glob("moq_receipt_*.json"))
    return str(found[-1]) if found else ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    result = cycle(args.execute, run_script, real_backup, latest_moq_receipt)
    if result["status"] != "ok" and args.execute and EU_ROUTES_LIVE:   # the MOQ cycle stopped: EU approvals do not outlive the day (Codex PR 371 R4 #1)
        folder = set_prices_out()
        if folder.is_dir() and set_prices_applied(folder):
            os.environ["SET_PRICES_OUT"] = str(folder)
            result["steps"].append(eu_invalidate(run_script))
    if result["status"] == "ok":
        folder = set_prices_out()
        os.environ["SET_PRICES_OUT"] = str(folder)   # the set_prices.py runs below use the same folder
        step = (set_prices_followup(args.execute, run_script, real_backup, lambda: set_prices_applied(folder), result.get("backup", ""))
                if folder.is_dir() else {"set_prices_check": {"error": f"Set Prices folder missing: {folder}"}, "rc": 1})
        if step:
            result["steps"].append(step)
            if step["rc"] != 0:
                failed = "set prices EU stage failed" if step.get("set_prices_eu", {}).get("rc") else "set prices check failed"
                result.update(status="stopped", reason=failed)
    result["utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with LOG.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(result) + "\n")
    print(json.dumps(result))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
