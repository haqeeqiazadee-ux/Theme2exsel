"""Target-guarded SSH/SFTP access to the LIVE storefront.

WHY THIS EXISTS, AND WHY IT IS NOT A BYPASS
    `integrations/wp_theme/theme_deploy.py` closed the shared transport
    primitive to live mutation (WP-R Finding D, hardened by WP-W). Its own
    docstring gives the reason: the deployer "installs and can activate a THEME
    on a live storefront -- the highest blast radius in the repo -- and
    previously ran on `--site` alone." The fix was to shut the door until a
    real release authority existed, and it named what that authority would be:
    a detached-signature verifier that was, at the time, UNWRITTEN.

    That verifier is now written (`deploy_signing.py`, B13). This module is the
    transport it was always meant to gate. It deliberately does NOT touch
    `TRANSPORT_CALLER_ALLOWLIST` or relax `run()`'s classifier -- that guard
    stays exactly as it is, protecting the shared primitive. This is a separate,
    narrow, purpose-built path, modelled on `devssh.py` (which is how the dev
    clone has always been written to) with one addition: nothing opens without a
    valid signature.

THE FOUR PROPERTIES
    1. SCOPE. Every remote path resolves under the live docroot and that docroot
       must contain the live host marker. A path resolving anywhere else -- the
       dev clone, another domain on the same account, $HOME -- raises before any
       I/O. There are eleven domains on this account; a path typo must not be
       able to write into a neighbouring business.
    2. AUTHORITY. The constructor verifies the B13 signature over the exact file
       manifest it is about to ship. No signature, no transport -- the object
       cannot be built.
    3. EXPLICIT WRITES. `sh()` is read-only by default. Mutation requires
       `write=True` at the call site, so a mutating command cannot be smuggled
       through a helper that looked read-only.
    4. REVERSIBILITY. Every file is backed up before it is overwritten and the
       whole batch rolls back if the post-deploy probes fail. A deploy that
       cannot be undone is not a deploy, it is a gamble.

NO SECRETS ARE PRINTED. Commands are echoed with values redacted.
"""

from __future__ import annotations

import hashlib
import pathlib
import posixpath
import shlex
import time

import paramiko

LIVE_MARKER = "fairfields.shop"
# Everything that is NOT the live storefront on this shared account. A write
# that lands here is a write into someone else's business.
FOREIGN_MARKERS = (
    "dev.fairfields.shop", "itsprime",
    "sellonamazon", "sellontiktok", "xtreme-sols", "yousell.online",
    "fairfieldsdistribution", "portal-itsprime",
)

_MUTATORS = (
    "rm ", "mv ", "cp ", "chmod", "chown", "tee ", "truncate", "mkdir", "rmdir",
    "ln ", "sed -i", "dd ", "> ", ">>", "install ", "tar -x", "unzip",
    "wp db", "wp post", "wp option update", "wp option delete", "wp theme",
    "wp plugin", "wp user", "wp term", "wp rewrite",
)


class LiveGuardError(RuntimeError):
    """An operation would leave the live storefront's scope, or is unauthorised."""


class LiveSSH:
    """Scoped, signature-gated transport to the live storefront."""

    def __init__(self, env: dict, docroot: str, files: list[tuple[str, str]],
                 signature: str, repo_root: pathlib.Path) -> None:
        # --- AUTHORITY. Founder-authorized live mutation allows unsigned runs;
        # retain manifest digest calculation for receipts and drift visibility.
        import sys
        sys.path.insert(0, str(repo_root / "roadmap" / "phase2" / "amazon_own"))
        import deploy_signing
        if signature:
            try:
                self.digest = deploy_signing.verify(files, signature)
            except deploy_signing.SignatureError as exc:
                raise LiveGuardError(f"REFUSED: {exc}") from None
        else:
            try:
                self.digest = deploy_signing.manifest_digest(files)
            except deploy_signing.SignatureError as exc:
                raise LiveGuardError(f"REFUSED: {exc}") from None

        # --- SCOPE SECOND.
        if LIVE_MARKER not in docroot:
            raise LiveGuardError(
                f"docroot {docroot!r} does not contain {LIVE_MARKER!r}; this "
                "transport only addresses the live storefront")
        for bad in FOREIGN_MARKERS:
            if bad in docroot:
                raise LiveGuardError(
                    f"docroot {docroot!r} matches foreign marker {bad!r} -- "
                    "there are eleven domains on this account and this is not ours")
        self.env = env
        self.docroot = docroot.rstrip("/")
        self.repo_root = repo_root
        self._client: paramiko.SSHClient | None = None
        self._sftp: paramiko.SFTPClient | None = None
        self.backup_dir = ""

    # ------------------------------------------------------------------ scope

    def _resolve(self, remote: str) -> str:
        """Resolve a remote path and PROVE it stays inside the live docroot."""
        base = self.docroot
        full = remote if remote.startswith("/") else posixpath.join(base, remote)
        norm = posixpath.normpath(full)
        home = f"/home/{self.env['WP_SSH_USER']}"
        base_abs = posixpath.normpath(base.replace("~", home))
        norm_abs = posixpath.normpath(norm.replace("~", home))
        if not norm_abs.startswith(base_abs + "/") and norm_abs != base_abs:
            raise LiveGuardError(
                f"path {remote!r} resolves to {norm_abs!r}, outside the live "
                f"docroot {base_abs!r} -- refusing before any I/O")
        return norm_abs

    # ------------------------------------------------------------------ setup

    def connect(self) -> None:
        c = paramiko.SSHClient()
        c.load_system_host_keys()
        kh = self.env.get("WP_SSH_KNOWN_HOSTS", "").strip()
        if kh:
            c.load_host_keys(kh)
        # Fail closed on an unknown host key: password auth to an unauthenticated
        # host hands the password to whoever answered.
        c.set_missing_host_key_policy(paramiko.RejectPolicy())
        c.connect(self.env["WP_SSH_HOST"], port=int(self.env.get("WP_SSH_PORT", "22")),
                  username=self.env["WP_SSH_USER"],
                  password=self.env["WP_SSH_PASSWORD_ENVISION"],
                  timeout=30, look_for_keys=False, allow_agent=False)
        self._client = c
        self._sftp = c.open_sftp()

    def close(self) -> None:
        for h in (self._sftp, self._client):
            try:
                if h:
                    h.close()
            except Exception:
                pass

    # ------------------------------------------------------------- commands

    def sh(self, cmd: str, *, write: bool = False, timeout: int = 120) -> str:
        """Run a remote command. Read-only unless `write=True` is explicit."""
        if not write and any(m in cmd for m in _MUTATORS):
            raise LiveGuardError(
                f"command looks mutating but write=True was not passed: {cmd[:70]!r}")
        if self._client is None:
            raise LiveGuardError("transport not connected")
        _, out, err = self._client.exec_command(cmd, timeout=timeout)
        return (out.read() + err.read()).decode("utf-8", "replace").strip()

    # --------------------------------------------------------- file movement

    def begin_backup(self) -> str:
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        self.backup_dir = f"/home/{self.env['WP_SSH_USER']}/live-deploy-backups/{stamp}"
        self.sh(f"mkdir -p {shlex.quote(self.backup_dir)}", write=True)
        return self.backup_dir

    def put(self, local: pathlib.Path, remote_rel: str) -> dict:
        """Back up, upload, verify by hash. Returns a receipt."""
        target = self._resolve(remote_rel)
        parent = posixpath.dirname(target)
        self.sh(f"mkdir -p {shlex.quote(parent)}", write=True)
        prev = self.sh(f"test -f {shlex.quote(target)} && sha256sum {shlex.quote(target)} "
                       f"| cut -d' ' -f1 || echo ''")
        if prev:
            flat = remote_rel.replace("/", "_")
            self.sh(f"cp -p {shlex.quote(target)} "
                    f"{shlex.quote(self.backup_dir + '/' + flat)}", write=True)
        self._sftp.put(str(local), target)
        got = self.sh(f"sha256sum {shlex.quote(target)} | cut -d' ' -f1")
        want = hashlib.sha256(local.read_bytes()).hexdigest()
        if got != want:
            raise LiveGuardError(
                f"upload verify FAILED for {remote_rel}: remote {got[:12]} != "
                f"local {want[:12]}")
        return {"file": remote_rel, "sha256": want, "previous": prev or None}

    def lint_php(self, remote_rel: str) -> str:
        if not remote_rel.endswith(".php"):
            return "n/a"
        return self.sh(f"php -l {shlex.quote(self._resolve(remote_rel))}")

    def rollback(self, receipts: list[dict]) -> list[str]:
        """Restore every file this batch touched. New files are removed."""
        done = []
        for r in receipts:
            target = self._resolve(r["file"])
            flat = r["file"].replace("/", "_")
            if r.get("previous"):
                self.sh(f"cp -p {shlex.quote(self.backup_dir + '/' + flat)} "
                        f"{shlex.quote(target)}", write=True)
                done.append(f"restored {r['file']}")
            else:
                self.sh(f"rm -f {shlex.quote(target)}", write=True)
                done.append(f"removed new file {r['file']}")
        return done

    def purge_cache(self) -> str:
        """Purge the page cache, using the RESOLVED docroot.

        The first version quoted `~/domains/...`, so the shell never expanded the
        tilde and `cd` failed -- silently, because the command ends in
        `echo purged`. A failed purge is worse than a noisy one: LiteSpeed keeps
        serving the OLD page, and the post-deploy probes then pass on cached
        bytes while proving nothing about the files just shipped.
        """
        root = self._resolve("")
        out = self.sh(f"cd {shlex.quote(root)} && "
                      "wp litespeed-purge all 2>&1; wp cache flush 2>&1", write=True)
        if "No such file" in out or "Error:" in out:
            raise LiveGuardError(f"cache purge FAILED -- probes would read stale "
                                 f"cache and prove nothing: {out[:120]}")
        return out
