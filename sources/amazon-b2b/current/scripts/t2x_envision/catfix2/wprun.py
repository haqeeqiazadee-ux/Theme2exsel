"""Run a local PHP file on envision-connect.com via wp eval-file. Usage: wprun.py file.php out.raw [datafile]

Each run gets its own private remote folder (~/cf2_run_<random>, mode 700), removed afterwards, so two runs can never
share a payload. The data file, if given, is passed to the PHP as the CF2_DATA environment variable. Every remote
argument is shell-quoted. Exits with WP-CLI's own exit code (non-zero on upload or run failure).
Files go up as base64 chunks over the exec channel (SFTP drops on this host).
"""
import base64
import secrets
import shlex
import sys
from pathlib import Path

sys.path.insert(0, "C:/q/t2x-env")
import sshlib  # noqa: E402  (C:/q/t2x-env/sshlib.py: trade-account SSH client from .env.local, never prints credentials)


def main() -> int:
    php, out = Path(sys.argv[1]), Path(sys.argv[2])
    data = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    c = sshlib.client()
    home = sshlib.run(c, "echo $HOME", 60)[1].strip()
    work = f"{home}/cf2_run_{secrets.token_hex(8)}"
    q = shlex.quote

    def push(local: Path, remote: str) -> None:
        b = base64.b64encode(local.read_bytes()).decode()
        for i in range(0, len(b), 60000):
            rc, _, e = sshlib.run(c, f"printf '%s' {q(b[i:i + 60000])} >> {q(remote + '.b64')}", 120)
            if rc:
                raise RuntimeError(f"upload failed: {e[:200]}")
        rc, _, e = sshlib.run(c, f"base64 -d {q(remote + '.b64')} > {q(remote)} && rm -f {q(remote + '.b64')}", 120)
        if rc:
            raise RuntimeError(f"decode failed: {e[:200]}")

    try:
        rc, _, e = sshlib.run(c, f"mkdir -m 700 {q(work)}", 60)
        if rc:
            raise RuntimeError(f"cannot create {work}: {e[:200]}")
        rphp = f"{work}/script.php"
        push(php, rphp)
        env = ""
        if data:
            push(data, f"{work}/data.json")
            env = f"CF2_DATA={q(work + '/data.json')} "
        cmd = f"cd {q(sshlib.ENVISION)} && {env}wp --skip-plugins=one-click-demo-import eval-file {q(rphp)} 2>&1"
        rc, o, e = sshlib.run(c, cmd, timeout=3000)
        out.write_text(o + e, encoding="utf-8")
        print(f"rc={rc} bytes={len(o)} -> {out}")
    except Exception as exc:  # noqa: BLE001 - the type and message only, never a credential
        print(f"wprun failed: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr)
        rc = 2
    crc, _, ce = sshlib.run(c, f"rm -rf {q(work)} && test ! -e {q(work)}", 120)
    if crc:   # the payload must not stay on the store
        print(f"wprun: could not remove {work}: {ce[:200]}", file=sys.stderr)
        return rc or 3
    return rc


if __name__ == "__main__":
    sys.exit(main())
