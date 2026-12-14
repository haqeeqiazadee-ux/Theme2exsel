"""Run the page gate so that the ads certificate and VERDICTS.csv change only after a validated result.

    python run_gate_locked.py <page_gate.py arguments, without --certify-file / --verdicts-csv>

- Takes an OS lock on C:/q/page-qa/cert.lock (msvcrt byte lock: released by Windows if the process dies, so there is no
  stale lock to clean up). Every writer of the certificate (hourly sweep, batch certification) goes through here.
- Runs the gate against scratch copies of the certificate and the verdict log.
- Accepts the result only when the exit code and the printed verdict agree (0 = PASS or NONE, 1 = FAIL). Only then is the
  certificate replaced atomically and the new verdict lines appended. Anything else: live files untouched, exit 2.
Prints the gate's own result line. Exit code = the gate's (0/1), or 2 when the result was rejected or the lock not taken.
"""
import json
import msvcrt
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

QA = Path("C:/q/page-qa")
CERT = Path("C:/q/envision-48h-launch/certified_pages.json")
VERDICTS = QA / "VERDICTS.csv"
LOCKFILE = QA / "cert.lock"
GATE = Path("S:/q/catfix2/gate/page_gate.py")
# the folder with the SSH login module and .env.local at its checkout root. The main checkout's copy was emptied on 2 Dec 2026
# (the hourly sweep then failed with ModuleNotFoundError), so this points at the builder worktree.
PUBLISH_DIR = "S:/q/m360-builder/roadmap/phase2/amazon_own/prototype/publish"
WAIT_S = 1800


def lock():
    fh = open(LOCKFILE, "a+b")
    deadline = time.time() + WAIT_S
    while True:
        try:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            return fh
        except OSError:
            if time.time() > deadline:
                fh.close()
                return None
            time.sleep(5)


def csv_header(path: Path) -> list[str] | None:
    """The header of a CSV log, or None when the file is missing or empty."""
    if not path.exists() or path.stat().st_size == 0:
        return None
    with path.open("rb") as fh:
        return fh.readline().rstrip(b"\r\n").decode("utf-8-sig").split(",")


def restore(path: Path, before: bytes | None) -> None:
    """Put a file back as it was (None: it did not exist)."""
    if before is None:
        path.unlink(missing_ok=True)
        return
    tmp = path.with_name(path.name + ".restore.tmp")
    tmp.write_bytes(before)
    os.replace(tmp, path)


def main() -> int:
    args = sys.argv[1:]
    if any(a in ("--certify-file", "--verdicts-csv") for a in args):
        print(json.dumps({"gate": "ERROR", "detail": "certificate and verdict files are set by this wrapper"}))
        return 2
    fh = lock()
    if fh is None:
        print(json.dumps({"gate": "ERROR", "detail": "certificate lock not obtained"}))
        return 2
    tag = f"{os.getpid()}"
    cert_tmp = CERT.with_name(CERT.name + f".{tag}.work")
    ver_tmp = QA / f"VERDICTS.{tag}.work.csv"
    try:
        if CERT.exists():
            shutil.copyfile(CERT, cert_tmp)
        env = dict(os.environ, PAGE_GATE_PUBLISH_DIR=PUBLISH_DIR, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable.replace("pythonw.exe", "python.exe"), "-X", "utf8", str(GATE), *args,
                            "--certify-file", str(cert_tmp), "--verdicts-csv", str(ver_tmp)],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=3300, env=env,
                           creationflags=0x08000000)
        line = (r.stdout.strip().splitlines() or [""])[-1]
        try:
            verdict = json.loads(line).get("gate")
        except ValueError:
            verdict = None
        if (r.returncode, verdict) not in ((0, "PASS"), (0, "NONE"), (1, "FAIL")):
            print(json.dumps({"gate": "ERROR", "detail": f"gate exit {r.returncode}, verdict {verdict}: {(r.stderr or line)[-200:]}"}))
            return 2
        lines = ver_tmp.read_text(encoding="utf-8").splitlines(keepends=True) if ver_tmp.exists() else []
        have = csv_header(VERDICTS)
        if lines and have is not None and have != lines[0].rstrip("\r\n").split(","):
            # another layout (UPI M10 added product_key: widened once by migrate_csv_headers.py, never here, because the
            # builder appends to VERDICTS.csv without this lock). Refused before the certificate changes.
            print(json.dumps({"gate": "ERROR", "detail": f"VERDICTS.csv header {have} is not the gate's; run migrate_csv_headers.py"}))
            return 2
        before = CERT.read_bytes() if CERT.exists() else None
        out = VERDICTS.open("a", encoding="utf-8", newline="") if lines else None   # opened before the certificate changes
        try:
            if cert_tmp.exists():
                os.replace(cert_tmp, CERT)                       # atomic on the same volume
            if out is not None:
                out.writelines(lines if have is None else lines[1:])   # the scratch file starts with its own header
                out.flush()
        except OSError as exc:
            # the certificate and the verdict log change as a pair (Codex M10 r1): a failed append puts the certificate back
            restore(CERT, before)
            print(json.dumps({"gate": "ERROR", "detail": f"verdict append failed ({type(exc).__name__}); certificate restored"}))
            return 2
        finally:
            if out is not None:
                out.close()
        print(line)
        return r.returncode
    finally:
        cert_tmp.unlink(missing_ok=True)
        ver_tmp.unlink(missing_ok=True)
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        fh.close()


if __name__ == "__main__":
    sys.exit(main())
