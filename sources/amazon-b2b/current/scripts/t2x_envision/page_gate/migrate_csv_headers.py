"""One-off: give VERDICTS.csv and DEFECTS.csv the UPI M10 product_key column (2026-11-30).

    python migrate_csv_headers.py            dry run: what would change (default)
    python migrate_csv_headers.py --apply    back both files up, then widen their headers

Only the header line changes; every row keeps its bytes (a reader sees the new column empty on older rows). The runtime
writers never rewrite a header, because the builder's post_publish.sh appends to VERDICTS.csv without a lock (Codex M10
r1). So this runs once, at deploy, with no writer active:
  - refused while the builder is publishing or a batch is being certified (process check);
  - holds cert.lock (the locked gate runner: the sweep and the batch certifier) and sweep.lock (no sweep starts);
  - rewrites each header under an exclusive open (Windows share mode 0): an appender that starts anyway fails loudly
    instead of losing its row, and a file another process holds open is refused (Codex M10 r2).
A header that is not a prefix of the new layout is another file's: refused, nothing changed. One receipt line.
"""
from __future__ import annotations

import argparse
import json
import msvcrt
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_gate_locked  # noqa: E402
import sweep  # noqa: E402

# every writer of the two logs: the builder's publish steps (the sweep's list) and the batch certifier
BUSY = (*sweep.BUSY, "certify_batch.sh")
# page_gate.VERDICT_COLUMNS (the gate copy lives in another folder; a test pins the two lists equal)
VERDICT_COLUMNS = ["store_id", "ean", "verdict", "rules_failed", "date_utc", "product_key"]


def plan(path: Path, columns: list[str]) -> str:
    """'ok' (already in layout or missing), 'widen', or why it is refused."""
    have = run_gate_locked.csv_header(path)
    if have is None or have == columns:
        return "ok"
    if columns[:len(have)] != have:
        return f"refused: header {have} is not a prefix of {columns}"
    return "widen"


def exclusive(path: Path):
    """Open `path` read/write with NO sharing (Windows share mode 0), as a binary file object. While it is held, no
    other process can open the file at all: an appender fails loudly instead of losing its row (Codex M10 r2). Raises
    PermissionError when another process already has it open - the caller refuses and retries later."""
    import _winapi  # noqa: PLC0415 - Windows only, like the rest of the certifier

    handle = _winapi.CreateFile(str(path), _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, 0,
                                _winapi.OPEN_EXISTING, 0, 0)
    return os.fdopen(msvcrt.open_osfhandle(handle, 0), "r+b")


def widen(path: Path, columns: list[str], stamp: str) -> str:
    """Back up, then rewrite the header line in place under an exclusive open (bytes: the csv module's \\r\\n line ends
    stay as they are). Nothing can append between the read and the write: the file cannot be opened by anyone else."""
    with exclusive(path) as fh:
        data = fh.read()
        head, _, rest = data.partition(b"\n")
        have = head.rstrip(b"\r").decode("utf-8-sig").split(",")
        if have == columns:
            return "ok"
        if columns[:len(have)] != have:
            return f"refused: header {have} is not a prefix of {columns}"
        backup = path.with_name(f"{path.name}.bak-{stamp}-pre-m10")
        backup.write_bytes(data)                    # the exact bytes that are about to change
        fh.seek(0)
        fh.write(",".join(columns).encode("utf-8") + (b"\r\n" if head.endswith(b"\r") else b"\n") + rest)
        fh.truncate()
        fh.flush()
        os.fsync(fh.fileno())
    return str(backup)


def _byte_lock(path: Path):
    fh = open(path, "a+b")
    try:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        return fh
    except OSError:
        fh.close()
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    files = {run_gate_locked.VERDICTS: VERDICT_COLUMNS, sweep.QA / "DEFECTS.csv": sweep.DEFECT_COLUMNS}
    steps = {p.name: plan(p, cols) for p, cols in files.items()}
    if any(s.startswith("refused") for s in steps.values()) or not a.apply:
        print(json.dumps({"migrate": "REFUSED" if any(s.startswith("refused") for s in steps.values()) else "DRY_RUN",
                          "files": steps}))
        return 1 if any(s.startswith("refused") for s in steps.values()) else 0
    busy, err = sweep.running(BUSY)
    if busy or err:
        print(json.dumps({"migrate": "REFUSED", "why": f"builder busy {busy}" if busy else f"busy check failed: {err}"}))
        return 1
    cert = run_gate_locked.lock()
    if cert is None:
        print(json.dumps({"migrate": "REFUSED", "why": "cert.lock not obtained"}))
        return 1
    held = _byte_lock(sweep.LOCK)
    try:
        if held is None:
            print(json.dumps({"migrate": "REFUSED", "why": "a sweep is running (sweep.lock)"}))
            return 1
        stamp = time.strftime("%Y%m%d-%H%M%S")
        done = {}
        for p, cols in files.items():
            try:
                done[p.name] = widen(p, cols, stamp) if plan(p, cols) == "widen" else plan(p, cols)
            except PermissionError:
                done[p.name] = "refused: open in another process (retry when it is idle)"
        failed = any(str(v).startswith("refused") for v in done.values())
        print(json.dumps({"migrate": "PARTIAL" if failed else "OK", "files": done}))
        return 1 if failed else 0
    finally:
        for fh in (held, cert):
            if fh is not None:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                fh.close()


if __name__ == "__main__":
    sys.exit(main())
