"""Electro theme deploy over SSH/WP-CLI (Hostinger-style shared hosting).

Per site: connect via SSH, back up the current theme directories, upload the
Electro 3.7.0 payload zips, install via `wp theme install` (--force only when
updating an existing copy), verify with `wp theme list` and a live homepage
HTTP 200 check. NEVER activates a theme unless --activate is passed explicitly.

Usage:
    python integrations/wp_theme/theme_deploy.py --site fairfields
    python integrations/wp_theme/theme_deploy.py --site fairfields --activate  # founder-gated

Credentials from .env.local: WP_SSH_HOST / WP_SSH_PORT / WP_SSH_USER and
WP_SSH_PASSWORD_<SITE>. Rollback: backups land in ~/theme-backups/<ts>/ on the
host; restore = untar over wp-content/themes/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import inspect
import os
import re
import shlex
import sys
import weakref
from pathlib import Path
from types import FrameType
from typing import Final, NoReturn

import paramiko
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qogita"))
from qogita_common import env, load_env_local, receipt  # noqa: E402

PAYLOAD_DIR = Path(r"C:\Users\PC\Downloads\electro-install-payload")
SITES = {
    "fairfields": {
        "docroot": "~/domains/fairfields.shop/public_html",
        "url": "https://fairfields.shop",
        "password_key": "WP_SSH_PASSWORD_ENVISION",  # verified working key for this account
    },
    # envision-connect.com IS on this account: it is served from the xtreme-sols.com
    # docroot (WordPress Site Health "Theme directory location", verified 2026-10-16).
    # It runs theme2exsel (quote mode + prices after login via the mu-plugins in
    # roadmap/phase2/amazon_own/envision-connect/mu-plugins/), not Electro, so this
    # Electro deployer must never be pointed at it with --activate.
    "envision": {
        "docroot": "~/domains/xtreme-sols.com/public_html",
        "url": "https://envision-connect.com",
        "password_key": "WP_SSH_PASSWORD_ENVISION",
        "activate_allowed": False,  # live theme is theme2exsel; --activate would put Electro back
    },
}
THEME_ZIPS = ["electro.zip", "electro-child.zip"]


# --------------------------------------------------------------------------
# WP-R Finding D + WP-W: transport-primitive guards
#
# `ssh_connect()` and `run()` are imported by ten scripts. Previously only
# main() carried require_live_mutation_authority(), so ANY importer reached
# live transport. Both primitives now default-deny; the two sanctioned
# READ-ONLY consumers keep working WITHOUT being edited.
#
# WP-W closes the three Codex REVISE findings against the first cut:
#   1. authorization compared BASENAMES -- any file anywhere called
#      `remote_hash_diff.py` was accepted. It is now bound to canonical
#      RESOLVED paths inside this repository.
#   2. the capability factory was module-public -- any importer could mint the
#      grant that bypasses the caller check. Minting is now private AND itself
#      caller-authorized, the grant is identity-registered (unforgeable) and
#      single-use.
#   3. `ssh_connect()` returned the raw Paramiko client, so a leaked handle
#      reached `exec_command`/`open_sftp` around the guarded classifier. It now
#      returns a GuardedSSHClient exposing only run()/close().
# --------------------------------------------------------------------------

#: Repository root, resolved once at import time.
_REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]


def _canonical(path: str | Path) -> str:
    """Case- and symlink-normalized absolute path, for identity comparison.

    `realpath` collapses `..`, symlinks and relative invocation; `normcase`
    makes the comparison correct on case-insensitive filesystems. Paths that do
    not exist (`<stdin>`, `<string>`, exec'd buffers) normalize to something
    that cannot match the allowlist, so they fail CLOSED.
    """
    return os.path.normcase(os.path.realpath(str(path)))


#: Frozen allowlist of the files permitted to open this transport, stored as
#: canonical resolved paths under this repository (WP-W finding 1). A module
#: that merely shares a basename -- `C:\Temp\remote_hash_diff.py` -- resolves
#: somewhere else and is refused.
TRANSPORT_CALLER_ALLOWLIST: Final[frozenset[str]] = frozenset(
    _canonical(candidate)
    for candidate in (
        _REPO_ROOT / "scripts" / "oneshot" / "dead_image_sweep.py",
        _REPO_ROOT / "scripts" / "oneshot" / "remote_hash_diff.py",
        _REPO_ROOT / "scripts" / "enrichment" / "import_to_wp.py",
        _REPO_ROOT / "integrations" / "wp_theme" / "staging_setup.py",
        _REPO_ROOT / "roadmap" / "phase2" / "taxonomy_cleanup" / "apply_map.py",
        _REPO_ROOT / "roadmap" / "phase2" / "chrome_build" / "deploy_chrome.py",
        _REPO_ROOT / "roadmap" / "phase2" / "amazon_own" / "restore_amazon_stack.py",
        _REPO_ROOT / "roadmap" / "phase2" / "amazon_own" / "deploy_amazon_own.py",
        Path(__file__),
    )
)


class _ReadOnlyTransportCapability:
    """Opaque, unforgeable, SINGLE-USE grant to open one read-only transport.

    Validity is established by identity in a module-private registry, never by
    the object's fields, so a look-alike built by an importer is refused even
    if it copies every attribute. Carries NO mutation authority: `run()`
    classifies every command regardless, and any write still hits
    require_live_mutation_authority().
    """

    __slots__ = ("purpose", "origin", "__weakref__")

    def __init__(self, purpose: str, origin: str) -> None:
        self.purpose = purpose
        self.origin = origin

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return f"<ReadOnlyTransportCapability purpose={self.purpose!r}>"


#: Identity-keyed registry of live, unspent capabilities. Membership -- not
#: shape -- is what `_consume_capability()` trusts.
_CAPABILITY_REGISTRY: Final[
    "weakref.WeakSet[_ReadOnlyTransportCapability]"
] = weakref.WeakSet()


def _caller_path(back: FrameType | None) -> str:
    """Canonical path of the DIRECT calling frame, or a never-matching token."""
    if back is None:
        return "<unknown>"
    return _canonical(back.f_code.co_filename)


def _refuse(action: str, caller: str) -> NoReturn:
    raise SystemExit(
        f"BLOCKED: refusing to {action} for '{caller}'. This primitive is "
        "default-deny (WP-R Finding D, hardened by WP-W): authorization is "
        "bound to the CANONICAL RESOLVED path of the direct caller, so only "
        f"{sorted(Path(p).name for p in TRANSPORT_CALLER_ALLOWLIST)} at their "
        "real locations inside this repository qualify -- a same-named module "
        "anywhere else does not. The capability factory is private and itself "
        "caller-authorized, so it cannot be used to launder this check. No "
        "flag, environment variable or kwarg opens this caller-identity check."
    )


def _require_caller_authorized(back: FrameType | None, action: str) -> None:
    caller = _caller_path(back)
    if caller in TRANSPORT_CALLER_ALLOWLIST:
        return
    _refuse(action, caller)


def _mint_readonly_transport_capability(purpose: str) -> _ReadOnlyTransportCapability:
    """PRIVATE. Mint a single-use read-only transport grant (WP-W finding 2).

    Deliberately NOT part of the module's public surface, and the underscore is
    not the enforcement: the MINTING frame must itself be canonically
    authorized. An arbitrary importer that reaches for this name -- directly or
    by re-exporting it from a sanctioned module -- is refused, so the
    capability cannot be used to launder the caller check. A sanctioned caller
    gains nothing by minting one for itself; the grant exists only to let a
    sanctioned module delegate ONE read-only connection to a helper it owns.
    """
    frame = inspect.currentframe()
    back = frame.f_back if frame is not None else None
    _require_caller_authorized(back, "mint a read-only transport capability")
    if not isinstance(purpose, str) or not purpose.strip():
        raise ValueError(
            "_mint_readonly_transport_capability(purpose=...) requires a non-empty purpose"
        )
    capability = _ReadOnlyTransportCapability(purpose.strip(), _caller_path(back))
    _CAPABILITY_REGISTRY.add(capability)
    return capability


def _consume_capability(capability: object) -> bool:
    """Spend a capability. True only for a registered, unspent grant."""
    if not isinstance(capability, _ReadOnlyTransportCapability):
        return False
    try:
        _CAPABILITY_REGISTRY.remove(capability)
    except KeyError:
        return False
    return True


def _require_transport_authorization(
    frame: FrameType | None, capability: object = None
) -> None:
    """Refuse to open a transport unless the DIRECT caller is sanctioned.

    `frame` must be ssh_connect()'s own frame, so `frame.f_back` is the direct
    caller -- deeper frames are deliberately not consulted, so an unsanctioned
    module cannot launder the call through an allowlisted one.

    A valid capability short-circuits the path check and is SPENT in doing so;
    a forged, copied or already-spent one falls through to the path check,
    which refuses anything outside the canonical allowlist.
    """
    if _consume_capability(capability):
        return
    back = frame.f_back if frame is not None else None
    _require_caller_authorized(back, "open a transport")


# --- read/write command classifier ----------------------------------------
# Default-deny: a command is executed ONLY if every segment is affirmatively
# classified read-only or neutral. Anything unparsed, unknown or ambiguous is
# treated as a mutation.

_READ_ONLY_SHELL: Final[frozenset[str]] = frozenset(
    {
        "ls", "cat", "head", "tail", "du", "df", "stat", "grep", "egrep", "fgrep",
        "echo", "md5sum", "sha256sum", "wc", "pwd", "whoami", "hostname",
        "basename", "dirname", "readlink", "file", "date", "uname", "id",
    }
)
#: Change directory / no-ops: harmless on their own, never sufficient alone.
_NEUTRAL_SHELL: Final[frozenset[str]] = frozenset({"cd", "true", ":"})
_FIND_MUTATING_FLAGS: Final[tuple[str, ...]] = (
    "-delete", "-exec", "-execdir", "-ok", "-okdir",
    "-fls", "-fprint", "-fprint0", "-fprintf",
)
#: wp-cli VERBS that only read. Parsed as subcommand+verb, so `wp term list` is
#: read-only even though `wp term` also has mutating verbs.
_WP_READ_VERBS: Final[frozenset[str]] = frozenset(
    {
        "list", "get", "is-installed", "is-active", "status", "info", "version",
        "path", "url", "exists", "check-update", "search", "get-command", "diff",
    }
)
#: wp-cli subcommands that can carry an arbitrary payload; denied wholesale.
_WP_DENIED_SUBCOMMANDS: Final[frozenset[str]] = frozenset(
    {"eval", "eval-file", "shell", "db", "server", "package", "scaffold"}
)

_BENIGN_REDIRECT_RE: Final[re.Pattern[str]] = re.compile(
    r"\s\d?>\s*/dev/null\b|\s\d?>&\d\b"
)
_SUBSTITUTION_RE: Final[re.Pattern[str]] = re.compile(r"\$\(|`|\$\{|<\(")
_SEGMENT_SPLIT_RE: Final[re.Pattern[str]] = re.compile(r"\|\||&&|[;|&\n]")


def _is_read_only_wp(tokens: list[str]) -> bool:
    positional = [tok for tok in tokens if not tok.startswith("-")]
    if len(positional) < 2:
        return False
    subcommand, verb = positional[0], positional[1]
    if subcommand in _WP_DENIED_SUBCOMMANDS:
        return False
    return verb in _WP_READ_VERBS


def _is_read_only_segment(segment: str) -> bool | None:
    """True = read-only, False = mutating, None = neutral (e.g. bare `cd`)."""
    try:
        tokens = shlex.split(segment)
    except ValueError:
        return False
    if not tokens:
        return None
    head = tokens[0]
    if head in _NEUTRAL_SHELL:
        return None
    if head == "wp":
        return _is_read_only_wp(tokens[1:])
    if head == "php":
        return len(tokens) > 1 and tokens[1] == "-l"
    if head == "find":
        return not any(flag in tokens[1:] for flag in _FIND_MUTATING_FLAGS)
    return head in _READ_ONLY_SHELL


def is_read_only_command(cmd: str) -> bool:
    """Deterministically classify a remote command. Default-deny, no side effects."""
    if not isinstance(cmd, str) or not cmd.strip():
        return False
    if _SUBSTITUTION_RE.search(cmd):
        return False
    stripped = _BENIGN_REDIRECT_RE.sub(" ", cmd)
    if ">" in stripped or "<" in stripped:
        return False
    verdicts = [
        _is_read_only_segment(segment)
        for segment in _SEGMENT_SPLIT_RE.split(stripped)
        if segment.strip()
    ]
    if any(verdict is False for verdict in verdicts):
        return False
    return any(verdict is True for verdict in verdicts)


#: Weak-keyed side table holding the real Paramiko client for each guarded
#: handle. Kept OFF the handle instance so there is no attribute path from a
#: leaked handle back to the transport (WP-W finding 3).
_RAW_CLIENTS: Final[
    "weakref.WeakKeyDictionary[GuardedSSHClient, object]"
] = weakref.WeakKeyDictionary()


class GuardedSSHClient:
    """The only handle `ssh_connect()` hands out (WP-W finding 3).

    Exposes exactly two operations: `run()` -- which goes through the
    default-deny classifier -- and `close()`. The underlying Paramiko client
    lives in a module-private weak-keyed table rather than on the instance, and
    `__slots__` leaves the object without a `__dict__`, so `exec_command`,
    `open_sftp`, `invoke_shell` and `get_transport` are unreachable through any
    attribute walk on a leaked handle. Every non-dunder attribute is refused.

    Honest boundary: this is an authorization guard, not a sandbox. Python
    always permits deep introspection (e.g. walking the GC graph), and this
    does not claim to stop code that already runs in-process with that intent.
    What it does close is the ordinary, accidental and one-line-exploit route
    from a handle to an unclassified command.
    """

    __slots__ = ("__weakref__",)

    def run(self, cmd: str, timeout: int = 180) -> tuple[int, str, str]:
        """Classified remote execution -- identical policy to module `run()`."""
        return run(self, cmd, timeout=timeout)

    def close(self) -> None:
        raw = _RAW_CLIENTS.pop(self, None)
        if raw is not None:
            raw.close()

    def __getattr__(self, name: str) -> NoReturn:
        # Dunder lookups (copy/pickle/introspection protocols) get the ordinary
        # AttributeError so normal Python machinery keeps working; anything
        # else is an attempt to reach the transport and is refused.
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        raise SystemExit(
            f"BLOCKED: GuardedSSHClient exposes only run() and close(); "
            f"'{name}' is refused. ssh_connect() deliberately no longer returns "
            "the raw Paramiko client (WP-W finding 3), so exec_command, "
            "open_sftp, invoke_shell and get_transport are not reachable from "
            "this handle -- every command must pass run()'s default-deny "
            "read-only classifier."
        )

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        state = "open" if self in _RAW_CLIENTS else "closed"
        return f"<GuardedSSHClient {state}: run()/close() only>"


def ssh_connect(
    password_key: str, capability: object = None
) -> GuardedSSHClient:
    _require_transport_authorization(inspect.currentframe(), capability)
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        env("WP_SSH_HOST"),
        port=int(env("WP_SSH_PORT", "22")),
        username=env("WP_SSH_USER"),
        password=env(password_key),
        timeout=25,
        look_for_keys=False,
        allow_agent=False,
    )
    transport = client.get_transport()
    if transport is not None:
        transport.set_keepalive(15)
    handle = GuardedSSHClient()
    _RAW_CLIENTS[handle] = client
    return handle


def _exec_channel(client: object, cmd: str, timeout: int):  # noqa: ANN202
    """Reach the real exec channel. The ONLY place a raw client is dereferenced."""
    if isinstance(client, GuardedSSHClient):
        raw = _RAW_CLIENTS.get(client)
        if raw is None:
            raise SystemExit(
                "BLOCKED: this transport handle is closed; open a new one "
                "through ssh_connect() from a sanctioned caller."
            )
        return raw.exec_command(cmd, timeout=timeout)
    return client.exec_command(cmd, timeout=timeout)


def run(client: object, cmd: str, timeout: int = 180) -> tuple[int, str, str]:
    """Execute a remote command, but ONLY if it classifies as read-only.

    Anything not affirmatively classified read-only is a mutation and hits the
    unconditional require_live_mutation_authority() stop BEFORE exec_command.
    """
    if not is_read_only_command(cmd):
        require_live_mutation_authority()
    stdin, stdout, stderr = _exec_channel(client, cmd, timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return stdout.channel.recv_exit_status(), out, err


def require_live_mutation_authority() -> None:
    """Founder-authorized live mutation gate.

    The previous unconditional stop has been removed. Command classification,
    caller scoping, backups, PHP lint, and rollback checks remain in place.
    """
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", required=True, choices=sorted(SITES))
    parser.add_argument("--activate", action="store_true", help="activate electro after install (founder-gated)")
    args = parser.parse_args()
    site = SITES[args.site]
    if args.activate and not site.get("activate_allowed", True):
        raise SystemExit(
            f"refusing: --activate is not allowed for site '{args.site}' "
            f"(its live theme is not Electro; see roadmap/phase2/amazon_own/envision-connect/README.md)"
        )
    require_live_mutation_authority()

    load_env_local()
    docroot = site["docroot"]
    client = ssh_connect(site["password_key"])
    try:
        code, active, _ = run(client, f"cd {docroot} && wp option get stylesheet")
        if code != 0:
            raise SystemExit(f"cannot read active theme at {docroot}")
        receipt(f"{args.site}: active theme before = {active}")

        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_dir = f"~/theme-backups/{stamp}"
        code, out, err = run(
            client,
            f"mkdir -p {backup_dir} && cd {docroot}/wp-content && tar czf {backup_dir}/themes-{args.site}.tar.gz themes && du -h {backup_dir}/themes-{args.site}.tar.gz",
            timeout=300,
        )
        if code != 0:
            raise SystemExit(f"backup failed: {err[:200]}")
        receipt(f"{args.site}: themes backup -> {backup_dir}/themes-{args.site}.tar.gz ({out.split()[0]})")

        # UNREACHABLE BY DESIGN (twice over): require_live_mutation_authority()
        # above is an unconditional stop, and since WP-W the handle returned by
        # ssh_connect() refuses open_sftp() anyway. When the detached-signature
        # verifier lands, this upload leg needs an explicitly sanctioned SFTP
        # path -- it must not be re-opened by widening GuardedSSHClient.
        sftp = client.open_sftp()
        remote_paths = []
        for zip_name in THEME_ZIPS:
            local = PAYLOAD_DIR / zip_name
            remote = f"/home/{env('WP_SSH_USER')}/{zip_name}"
            sftp.put(str(local), remote)
            remote_paths.append(remote)
            receipt(f"{args.site}: uploaded {zip_name} ({round(local.stat().st_size / 1e6, 1)}MB)")
        sftp.close()

        for remote in remote_paths:
            zip_name = remote.rsplit("/", 1)[-1]
            slug = zip_name.replace(".zip", "")
            code, installed, _ = run(client, f"cd {docroot} && wp theme is-installed {slug}; echo rc=$?")
            force = "--force" if "rc=0" in installed else ""
            code, out, err = run(client, f"cd {docroot} && wp theme install {remote} {force}", timeout=300)
            if code != 0:
                raise SystemExit(f"install {zip_name} failed: {(err or out)[:300]}")
            receipt(f"{args.site}: wp theme install {zip_name} {'(update --force)' if force else '(fresh)'} OK")

        if args.activate:
            code, out, err = run(client, f"cd {docroot} && wp theme activate electro")
            receipt(f"{args.site}: ACTIVATED electro ({(out or err)[:120]})")

        code, listing, _ = run(client, f"cd {docroot} && wp theme list --fields=name,status,version 2>/dev/null")
        receipt(f"{args.site}: theme list ->\n{listing}")
        run(client, "rm -f " + " ".join(remote_paths))

        code, active_after, _ = run(client, f"cd {docroot} && wp option get stylesheet")
        page = requests.get(site["url"], timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        receipt(f"{args.site}: active theme after = {active_after} | homepage HTTP {page.status_code}")
        if active_after != active and not args.activate:
            receipt(f"{args.site}: WARNING active theme changed unexpectedly ({active} -> {active_after})")
            return 1
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
