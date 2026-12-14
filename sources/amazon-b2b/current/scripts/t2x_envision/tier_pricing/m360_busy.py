"""Is a Media360Daily cycle running right now? (2026-11-29, W7 G8)

Since 29 Nov the T0-T2 lanes and the catch-up pricer take the same Keepa lease as Media360Daily (run_scope.py). A pricing
chunk that holds it through a long Keepa refresh made Media360Daily wait past its 120 s lease timeout (IT 15:11 refused
LEASE_NOT_ACQUIRED) and stretched the 12:00 cycle past 13:00, so Task Scheduler skipped the 13:00 tick (0x800710E0,
policy IgnoreNew). Media360Daily goes first: the pricers wait while its task is running. The task itself is not changed.
The state is the ScheduledTask State enum name (locale-independent). If it cannot be read, this answers False, and the
shared lease still keeps the two apart.
"""
import subprocess
import time

TASK = "Media360Daily"


def media360_running() -> bool:
    try:
        res = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                              f"(Get-ScheduledTask -TaskName '{TASK}' -ErrorAction Stop).State.ToString()"],
                             capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    except Exception:  # noqa: BLE001 - unreadable state: do not block pricing, the lease still protects
        return False
    if res.returncode != 0:
        return False
    return (res.stdout or "").strip() == "Running"


def wait_for_media360(max_wait_s: int, step_s: int = 60) -> int:
    """Wait (up to max_wait_s) while a Media360Daily cycle runs. Returns the seconds waited."""
    waited = 0
    while waited < max_wait_s and media360_running():
        time.sleep(step_s)
        waited += step_s
    return waited
