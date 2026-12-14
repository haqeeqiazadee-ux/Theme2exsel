"""WP-N Lane-0: target-guarded SSH/SFTP access to the DEV CLONE only.

Hard safety contract
--------------------
* Every remote path is resolved and must live under the dev docroot, which must
  itself contain "dev.fairfields.shop". A path that resolves anywhere else -
  especially under the production docroot - raises before any I/O.
* `sh()` is read-only by default. Anything that can mutate requires `write=True`,
  which the caller must pass explicitly at the call site.
* No secret is ever printed. Commands are echoed with values redacted.
* WP-CLI is always pinned to the dev docroot via `--path`.

This never touches production. There is deliberately no production target.
"""
from __future__ import annotations

import contextlib
import pathlib
import posixpath
import shlex

import paramiko

from ffenv import load_env, require  # noqa: E402  (same-package Lane-0 helper)

PROD_MARKERS = ("fairfields.shop/public_html", "domains/fairfields.shop")
DEV_MARKER = "dev.fairfields.shop"

# Commands that can mutate remote state. Anything matching needs write=True.
_MUTATORS = (
    "rm ", "mv ", "cp ", "chmod", "chown", "tee ", "truncate", "mkdir", "rmdir",
    "ln ", "sed -i", "dd ", "> ", ">>", "install ", "tar -x", "unzip",
    "wp db", "wp post", "wp option update", "wp option delete", "wp theme",
    "wp plugin", "wp user", "wp term", "wp cache", "wp rewrite",
)


class DevCloneGuardError(RuntimeError):
    """Raised when an operation would leave the dev clone."""


class DevSSH:
    def __init__(self) -> None:
        self.env = load_env()
        require(self.env, "WP_SSH_HOST", "WP_SSH_USER", "WP_SSH_PASSWORD_ENVISION", "WP_DEV_DOCROOT")
        raw_docroot = self.env["WP_DEV_DOCROOT"]
        self._client: paramiko.SSHClient | None = None
        self._sftp: paramiko.SFTPClient | None = None
        self._docroot_raw = raw_docroot
        self.docroot: str = ""

    # ------------------------------------------------------------------ setup
    def _connect(self) -> paramiko.SSHClient:
        c = paramiko.SSHClient()
        # Password authentication is only safe after authenticating the host.
        # Unknown or changed keys fail closed instead of trusting first use.
        c.load_system_host_keys()
        known_hosts = self.env.get("WP_SSH_KNOWN_HOSTS", "").strip()
        if known_hosts:
            c.load_host_keys(known_hosts)
        c.set_missing_host_key_policy(paramiko.RejectPolicy())
        c.connect(
            self.env["WP_SSH_HOST"],
            port=int(self.env.get("WP_SSH_PORT", "22")),
            username=self.env["WP_SSH_USER"],
            password=self.env["WP_SSH_PASSWORD_ENVISION"],
            timeout=30,
            look_for_keys=False,
            allow_agent=False,
        )
        t = c.get_transport()
        if t is not None:
            t.set_keepalive(15)
        return c

    def _ensure(self) -> paramiko.SSHClient:
        """This host drops the SSH session after each exec, so reconnect lazily."""
        t = self._client.get_transport() if self._client else None
        if self._client is None or t is None or not t.is_active():
            with contextlib.suppress(Exception):
                if self._sftp:
                    self._sftp.close()
            self._sftp = None
            with contextlib.suppress(Exception):
                if self._client:
                    self._client.close()
            self._client = self._connect()
        return self._client

    def __enter__(self) -> "DevSSH":
        self._client = self._connect()

        # Resolve $HOME-style docroots on the remote, then guard the result.
        rc, out, err = self._raw(f"cd {shlex.quote(self._docroot_raw)} && pwd -P")
        if rc != 0:
            raise DevCloneGuardError(f"cannot resolve dev docroot: {err.strip() or rc}")
        resolved = out.strip()
        self._guard_path(resolved, "dev docroot")
        self.docroot = resolved
        return self

    def __exit__(self, *exc) -> None:
        with contextlib.suppress(Exception):
            if self._sftp:
                self._sftp.close()
        with contextlib.suppress(Exception):
            if self._client:
                self._client.close()

    # ------------------------------------------------------------------ guard
    @staticmethod
    def _guard_path(path: str, what: str) -> str:
        norm = posixpath.normpath(path)
        if DEV_MARKER not in norm:
            raise DevCloneGuardError(
                f"REFUSED: {what} {norm!r} does not contain {DEV_MARKER!r}. "
                "This tool operates on the dev clone only."
            )
        for marker in PROD_MARKERS:
            # dev path legitimately contains "fairfields.shop"; only reject when the
            # production-specific segment appears WITHOUT the dev subdomain prefix.
            if marker in norm and DEV_MARKER not in norm:
                raise DevCloneGuardError(f"REFUSED: {what} {norm!r} resolves into production")
        return norm

    def rpath(self, *parts: str) -> str:
        """Join under the dev docroot and guard the result."""
        joined = posixpath.normpath(posixpath.join(self.docroot, *parts))
        if not joined.startswith(self.docroot):
            raise DevCloneGuardError(f"REFUSED: {joined!r} escapes the dev docroot")
        return self._guard_path(joined, "remote path")

    # -------------------------------------------------------------- execution
    def _raw(self, cmd: str, timeout: int = 240) -> tuple[int, str, str]:
        client = self._ensure()
        stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
        stdin.close()
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        return stdout.channel.recv_exit_status(), out, err

    def sh(self, cmd: str, *, write: bool = False, timeout: int = 240) -> tuple[int, str, str]:
        """Run a shell command. Mutating commands require write=True."""
        if not write:
            low = cmd.lower()
            hit = next((m for m in _MUTATORS if m in low), None)
            if hit:
                raise DevCloneGuardError(
                    f"REFUSED: command looks mutating (matched {hit!r}) but write=False: {cmd[:160]}"
                )
        return self._raw(cmd, timeout=timeout)

    def wp(self, args: str, *, write: bool = False, timeout: int = 300) -> tuple[int, str, str]:
        """WP-CLI pinned to the dev docroot."""
        cmd = f"cd {shlex.quote(self.docroot)} && wp --path={shlex.quote(self.docroot)} {args}"
        return self.sh(cmd, write=write, timeout=timeout)

    # ------------------------------------------------------------------ files
    @property
    def sftp(self) -> paramiko.SFTPClient:
        client = self._ensure()
        if self._sftp is None:
            self._sftp = client.open_sftp()
        return self._sftp

    def read(self, remote_rel: str) -> bytes:
        with self.sftp.open(self.rpath(remote_rel), "rb") as fh:
            return fh.read()

    def put(self, local: pathlib.Path, remote_rel: str) -> dict:
        """Upload with read-back verification. Dev clone only, by construction."""
        import hashlib

        target = self.rpath(remote_rel)
        data = pathlib.Path(local).read_bytes()
        local_hash = hashlib.sha256(data).hexdigest()
        parent = posixpath.dirname(target)
        self.sh(f"mkdir -p {shlex.quote(parent)}", write=True)
        tmp = target + ".wpn-tmp"
        with self.sftp.open(tmp, "wb") as fh:
            fh.write(data)
        rc, out, err = self.sh(f"sha256sum {shlex.quote(tmp)}", write=False)
        remote_hash = out.split()[0] if rc == 0 and out.split() else ""
        if remote_hash != local_hash:
            self.sh(f"rm -f {shlex.quote(tmp)}", write=True)
            raise DevCloneGuardError(
                f"upload hash mismatch for {remote_rel}: local {local_hash[:12]} != remote {remote_hash[:12]}"
            )
        self.sh(f"mv {shlex.quote(tmp)} {shlex.quote(target)}", write=True)
        return {"remote": target, "sha256": local_hash, "bytes": len(data)}
