"""Hourly certifier sweep (SESSION_PROTOCOL.md v1.0, section 4 step 6): re-check every published product created or changed
since the last sweep, and keep the certificate the ads engine reads current.

  - runs the page gate (via run_gate_locked.py, read-only on the store) on products modified since the stored time;
  - merges PASS/FAIL into C:/q/envision-48h-launch/certified_pages.json (FAIL -> certified false: ads pause on their next run);
  - appends every verdict to C:/q/page-qa/VERDICTS.csv;
  - for each FAIL appends a DEFECT line to COMMS_LOG.md and a row to DEFECTS.csv (the builder sets the page private, section 6);
  - section 7: skips the hour while the builder is publishing a batch, and never runs two sweeps at once.
The stored time advances only when a sweep completes, so a skipped or failed hour is picked up by the next one.
One receipt line per run in C:/q/page-qa/sweep/sweep.log, errors included (see main).
"""
import csv
import datetime as dt
import json
import msvcrt
import os
import subprocess
import sys
import tempfile
from pathlib import Path

QA = Path("C:/q/page-qa")
OUT = QA / "sweep"
STATE = OUT / "since.txt"
LOCK = OUT / "sweep.lock"
RUNNER = QA / "run_gate_locked.py"   # writes the certificate and VERDICTS.csv only after a validated result
# DEFECTS.csv columns; product_key (UPI M10) is the listing's UPI key, empty when unresolved. Rows stay keyed by store_id.
DEFECT_COLUMNS = ["store_id", "ean", "batch", "rule_broken", "what_is_wrong", "severity", "status", "product_key"]
BUSY = ("publish_envision_batch.py", "post_publish.sh", "hide_failed.py")
WINDOW = {"advanced": False}         # set once since.txt has moved, so an error receipt states the window truthfully
# Identity inputs (2026-11-30, page 126217): the sweep judges D17/D18 with the same inputs as the builder's live gate, or
# the two disagree on a page (D18 never judged here, the PR 511 product-name exception never applied).
ICECAT_DIR = Path("C:/q/m360_t0t2/icecat_raw")   # saved Icecat records (<ean>.json): the GTIN's brand identity
UPI_DIR = "S:/q/m360-builder/scripts/upi"        # the builder's UPI scripts, as post_publish.sh uses; the deployed gate has none


def upi_dir() -> str:
    """The UPI scripts folder the gate will load: an existing PAGE_GATE_UPI_DIR wins, else the builder's."""
    return os.environ.get("PAGE_GATE_UPI_DIR") or UPI_DIR


def defects_layout_error() -> str | None:
    """DEFECTS.csv must already have the M10 layout before a sweep runs: it is widened once by migrate_csv_headers.py,
    never by the sweep, because the batch certifier appends to it too (Codex M10 r1)."""
    from run_gate_locked import csv_header  # noqa: PLC0415 - same folder as this script

    have = csv_header(QA / "DEFECTS.csv")
    if have is not None and have != DEFECT_COLUMNS:
        return f"DEFECTS.csv header {have} is not {DEFECT_COLUMNS}; run migrate_csv_headers.py"
    return None


def identity_missing() -> str | None:
    """Why the gate's identity inputs are not usable (None when both are), checked before any window state is written.
    The UPI database itself is reached only inside the gate; an unreachable one is a gate ERROR (fails closed)."""
    if not ICECAT_DIR.is_dir():
        return f"Icecat folder {ICECAT_DIR}"
    if not (Path(upi_dir()) / "producers" / "resolve_keepa_identity.py").is_file():
        return f"UPI scripts under {upi_dir()}"
    return None


def gate_command(python: str, work_state: Path, report: Path) -> tuple[list[str], dict[str, str]]:
    """The locked gate call and its environment. --upi fails closed: a UPI that cannot be read is a gate ERROR, so the
    window does not advance and the next sweep re-checks the same products."""
    args = [python, "-X", "utf8", str(RUNNER), "--since-state", str(work_state), "--out", str(report),
            "--upi", "--icecat-dir", str(ICECAT_DIR), "--product-keys"]
    return args, dict(os.environ, PYTHONIOENCODING="utf-8", PAGE_GATE_UPI_DIR=upi_dir())


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def receipt(obj: dict) -> None:
    with (OUT / "sweep.log").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict(obj, at=now())) + "\n")


def running(markers) -> tuple[list[str], str | None]:
    """Builder processes now running, plus why the check failed (None when it worked).
    A failed check counts as busy: the caller skips the hour rather than sweep while a batch may be publishing."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine } | "
          "ForEach-Object { $_.ProcessId.ToString() + ' ' + $_.CommandLine }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=60, creationflags=0x08000000)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return [], f"process check failed: {type(exc).__name__}"
    if r.returncode != 0:
        return [], f"process check failed: powershell exit {r.returncode}"
    me = str(os.getpid())
    return [line for line in (r.stdout or "").splitlines()
            if any(m in line for m in markers) and not line.startswith(me + " ")], None


def acquire_lock():
    """Single-run lock: an OS byte lock on sweep.lock (Windows releases it if the process dies, so no stale lock exists)."""
    fh = open(LOCK, "a+b")
    try:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        return fh
    except OSError:
        fh.close()
        return None


def sweep() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fh = acquire_lock()
    if fh is None:
        receipt({"sweep": "SKIP", "why": "previous sweep still running"})
        return 0
    try:
        busy, check_error = running(BUSY)
        if check_error:
            receipt({"sweep": "SKIP", "why": check_error + "; treated as busy, window not advanced"})
            return 0
        if busy:
            receipt({"sweep": "SKIP", "why": "builder is publishing (protocol s7)"})
            return 0
        missing = identity_missing()
        if missing:
            receipt({"sweep": "ERROR", "why": f"identity input missing: {missing}; window not advanced"})
            return 1
        layout = defects_layout_error()
        if layout:
            receipt({"sweep": "ERROR", "why": f"{layout}; window not advanced"})
            return 1
        if not STATE.exists():
            STATE.write_text((dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report = OUT / f"{stamp}.json"
        # the gate advances a scratch copy of the window; the live window moves only after the run is validated
        work_state = OUT / f"since.{stamp}.tmp"
        work_state.write_text(STATE.read_text(encoding="utf-8"), encoding="utf-8")
        args, env = gate_command(sys.executable.replace("pythonw.exe", "python.exe"), work_state, report)
        r = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", timeout=3500,
                           env=env, creationflags=0x08000000)
        line = (r.stdout.strip().splitlines() or [""])[-1]
        try:
            res = json.loads(line)
        except ValueError:
            res = {"gate": "ERROR", "detail": (r.stderr or line)[-300:]}
        # exit code and verdict must agree (0 = PASS/NONE, 1 = FAIL); anything else is an ERROR, whatever stdout says
        if (r.returncode, res.get("gate")) not in ((0, "PASS"), (0, "NONE"), (1, "FAIL")):
            res = {"gate": "ERROR", "detail": f"gate exit {r.returncode}, verdict {res.get('gate')}: {(r.stderr or line)[-200:]}"}
        if res.get("gate") == "FAIL" and report.exists():
            rows = [p for p in json.loads(report.read_text(encoding="utf-8"))["products"] if p["verdict"] == "FAIL"]
            with (QA / "COMMS_LOG.md").open("a", encoding="utf-8") as log, \
                    (QA / "DEFECTS.csv").open("a", encoding="utf-8", newline="") as dfh:
                w = csv.writer(dfh)
                for p in rows:
                    rules = " ".join(sorted({f["check"] for f in p["fails"]}))
                    what = "; ".join(f["msg"] for f in p["fails"])[:300]
                    pk = p.get("product_key")
                    upi = f" UPI pk {pk}" if pk is not None else f" UPI {p.get('upi_status') or 'not resolved'}"
                    if "D01" in rules.split():
                        # already not public: a hide-DEFECT could re-hide it after the builder fixes it (seen on 27 Nov)
                        log.write(f"- {now()} NOTE (certifier sweep -> builder): store {p['id']} EAN {p.get('gtin') or '-'}{upi} "
                                  f"is not public; gate FAIL {rules}: {what}. No hide action needed; certificate "
                                  f"certified:false. Report {report}\n")
                        w.writerow([p["id"], p.get("gtin") or "", "", rules, what, "info", f"not public (sweep {stamp})", pk or ""])
                        continue
                    log.write(f"- {now()} DEFECT (certifier sweep -> builder): store {p['id']} EAN {p.get('gtin') or '-'}{upi} "
                              f"FAIL {rules}: {what}. Severity FAIL. Deadline: private within 15 min if live (s6). "
                              f"Certificate set certified:false. Report {report}\n")
                    w.writerow([p["id"], p.get("gtin") or "", "", rules, what, "high", f"open (sweep {stamp})", pk or ""])
        elif res.get("gate") == "ERROR":
            with (QA / "COMMS_LOG.md").open("a", encoding="utf-8") as log:
                log.write(f"- {now()} GATE_RESULT (certifier sweep): ERROR ({str(res.get('detail'))[:160]}); "
                          f"window not advanced, the next sweep re-checks the same products.\n")
        ok = res.get("gate") in ("PASS", "NONE", "FAIL")
        receipt({"sweep": res.get("gate"), "products": res.get("products"), "failed": res.get("failed"),
                 "certificates": res.get("certificates"), "report": str(report) if report.exists() else None})
        if ok:
            os.replace(work_state, STATE)      # every step above, receipt included, succeeded: move the live window
            WINDOW["advanced"] = True
        else:
            work_state.unlink(missing_ok=True)
        return 0 if ok else 1
    finally:
        try:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            fh.close()                         # closing the handle releases the byte lock even if the unlock failed


def main() -> int:
    """Every run leaves a receipt: an unexpected error writes an ERROR line to sweep.log, or, if that log cannot be
    written, to sweep/errors-<stamp>.txt, then the system temp folder. The window is never advanced on an error, so the next sweep re-checks it."""
    try:
        return sweep()
    except Exception as exc:                # noqa: BLE001 - the scheduled task must never exit without a trace
        state = "window advanced before the error" if WINDOW["advanced"] else "window not advanced"
        detail = f"{type(exc).__name__}: {exc}"[:300]
        try:
            receipt({"sweep": "ERROR", "why": f"unexpected error; {state}", "detail": detail})
        except Exception:                   # noqa: BLE001
            stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            text = f"{now()} sweep ERROR ({state}): {detail}" + chr(10)
            # last resort: the sweep folder, then the system temp folder; never exit without a written trace if any disk works
            for target in (OUT / f"errors-{stamp}.txt", Path(tempfile.gettempdir()) / f"page-gate-sweep-errors-{stamp}.txt"):
                try:
                    target.write_text(text, encoding="utf-8")
                    break
                except Exception:           # noqa: BLE001
                    continue
        return 1


if __name__ == "__main__":
    sys.exit(main())
