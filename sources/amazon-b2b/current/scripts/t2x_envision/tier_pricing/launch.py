"""Scheduled-task entry for the T0-T2 daily/weekly pricing lanes (schtasks /tr is capped at 261 characters).

    pythonw.exe -X utf8 C:\\q\\envision-tier-pricing\\launch.py daily|weekly

Hands over to the same hidden runner the hourly job uses, with the same interpreter, working folder and UK route.
"""
import subprocess
import sys

LANE = sys.argv[1] if len(sys.argv) == 2 and sys.argv[1].rstrip("0123456789") in ("daily", "weekly") else None
if LANE is None:
    raise SystemExit("usage: launch.py daily|dailyN|weekly|weeklyN")
PY = r"C:\Users\PC\.browser-use-env\Scripts\python.exe"
PYW = r"C:\Users\PC\.browser-use-env\Scripts\pythonw.exe"
cmd = [PYW, "-X", "utf8", r"C:\q\task-wrappers\run_hidden.py", f"t0t2-{LANE}", "--cwd", r"E:\t2x-env\moq-run\scripts\t2x_envision",
       PY, "-X", "utf8", r"C:\q\envision-hourly-stock\via_uk.py", r"C:\q\envision-tier-pricing\run_scope.py",
       rf"C:\q\envision-tier-pricing\{LANE}_scope.json", "--execute"]
sys.exit(subprocess.call(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
