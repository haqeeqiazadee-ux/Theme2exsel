"""R31 as code: a store deploy is built from freshly fetched origin/main, checked against what is live, and verified afterwards.

Why: at about 16:51 UTC on 2 Dec 2026 an older copy of envision-enquiries.php was pushed to envision-connect.com and removed the
NL sales line that main already had. live_ops deploy / deploy-mu only compared the upload with live, never with main.

The guard, in order (every step fails closed):
  1. the deploy lock directory (R5, DEPLOY-LOCK.d) must exist and hold owner.txt;
  2. `git fetch origin main` must succeed; the source tree is compared byte for byte (sha256) with origin/main: a file that is not
     on main, or differs from main, REFUSES the whole deploy (the stale-copy case);
  3. each live file is hashed; if it matches neither the upload (== main) nor one of the last HISTORY versions of that file on main,
     the deploy ABORTS (somebody changed live out of band, or live is newer than anything on main): nothing is overwritten;
  4. after the push, live must equal origin/main for every pushed file (hash) or the receipt is FAIL;
  5. on success the origin/main commit and the files are appended to owner.txt.

Pure decision functions are separate from git and ssh so the tests can drive them with fakes. theme2exsel: import this module,
do not copy it (one implementation).
"""
from __future__ import annotations

import os
import hashlib
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

HISTORY = 10   # how many distinct main versions of a file count as "an older main version" for a live file
DEFAULT_LOCK_DIR = Path(r"C:/Users/PC/skill-webhook/pc-maintenance/envision-ready-20261202/DEPLOY-LOCK.d")
# Where each site's source lives in this repo, relative to the repo root (the tree that is uploaded is a subset of these files).
MAIN_PREFIX = {
    "envision-mu": "roadmap/phase2/amazon_own/envision-connect/mu-plugins/",
    "envision": "roadmap/phase2/amazon_own/theme2exsel/",
}
NEVER_PUSH = ("tests/", "docs/", "__pycache__/")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class GuardRefused(SystemExit):
    """Raised (as SystemExit, so a CLI exits non-zero with the message) when the guard stops a deploy."""


@dataclass
class GitMain:
    """origin/main of one repo, read through git (no checkout needed)."""

    repo: Path
    ref: str = "origin/main"
    runner: Callable[..., subprocess.CompletedProcess] = field(default=subprocess.run)

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        return self.runner(["git", "-C", str(self.repo), *args], capture_output=True)

    def fetch(self) -> None:
        done = self._git("fetch", "--quiet", "origin", "main")
        if done.returncode != 0:
            raise GuardRefused("refused: git fetch origin main failed, so main is not known to be fresh")

    def head(self) -> str:
        done = self._git("rev-parse", self.ref)
        if done.returncode != 0:
            raise GuardRefused(f"refused: cannot resolve {self.ref}")
        return done.stdout.decode().strip()

    def blob(self, path: str, commit: str | None = None) -> bytes | None:
        done = self._git("show", f"{commit or self.ref}:{path}")
        return done.stdout if done.returncode == 0 else None

    def versions(self, path: str, limit: int = HISTORY + 1) -> list[str]:
        """sha256 of the last `limit` distinct versions of `path` on main, newest first (the first is what main has now, so HISTORY older ones follow)."""
        done = self._git("log", "--format=%H", "-n", "400", self.ref, "--", path)
        out: list[str] = []
        for commit in done.stdout.decode().split():
            data = self.blob(path, commit)
            if data is None:
                continue
            digest = sha256(data)
            if digest not in out:
                out.append(digest)
            if len(out) >= limit:
                break
        return out


def stage_tree(tree: Path, stage: Path) -> dict[str, str]:
    """Copy every uploadable regular file of `tree` into `stage` and hash the COPY, so the bytes that were validated are the bytes that
    are uploaded (the source tree can change afterwards without effect). A symlink is refused (live_theme_sync archives links)."""
    out = {}
    for path in sorted(tree.rglob("*")):
        rel = path.relative_to(tree).as_posix()
        if rel.startswith(NEVER_PUSH):
            continue
        if path.is_symlink():
            raise GuardRefused(f"refused: {rel} is a symlink; the upload must be regular files")
        if not path.is_file():
            continue
        target = stage / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        out[rel] = sha256(target.read_bytes())
    return out


def tree_files(tree: Path) -> dict[str, str]:
    """rel path -> sha256 for every file that would be uploaded (tests, docs and caches never go to a store)."""
    out = {}
    for path in sorted(p for p in tree.rglob("*") if p.is_file()):
        rel = path.relative_to(tree).as_posix()
        if not rel.startswith(NEVER_PUSH):
            out[rel] = sha256(path.read_bytes())
    return out


def _valid_owner(owner: str) -> bool:
    return bool(owner) and owner == owner.strip() and len(owner.split()) == 1 and all(c.isalnum() or c in "-_.:" for c in owner)


def lock_owner(lock_dir: Path) -> str:
    """The session named on the first line of owner.txt ('session: <name> what: ...'), or '' when there is none or it cannot be read."""
    try:
        first = (lock_dir / "owner.txt").read_text(encoding="utf-8").splitlines()[0]
    except (OSError, IndexError, UnicodeDecodeError):
        return ""
    parts = first.split()
    return parts[1] if len(parts) >= 2 and parts[0] == "session:" else ""


def take_lock(lock_dir: Path, owner: str, what: str = "") -> None:
    """R5: take the lock with an atomic mkdir. If it is already held (or cannot be made) raise GuardRefused BEFORE anything live happens.
    The owner is one token (letters, digits, - _ . :) so two sessions can never share a name by prefix."""
    if not _valid_owner(owner):
        raise GuardRefused("refused: a lock owner must be one token (letters, digits, - _ . :)")
    try:
        lock_dir.mkdir()
    except FileExistsError:
        raise GuardRefused(f"refused: the deploy lock {lock_dir} is already held by '{lock_owner(lock_dir) or '?'}'; nothing was done and the lock was left alone") from None
    except OSError as exc:
        raise GuardRefused(f"refused: could not take the deploy lock {lock_dir}: {type(exc).__name__}") from None
    try:
        with open(lock_dir / "owner.txt", "w", encoding="utf-8") as handle:
            handle.write(f"session: {owner} what: {' '.join(what.split())}\n")
    except OSError as exc:
        release_lock(lock_dir, owner) or _remove_empty(lock_dir)   # our own half-made lock: never leave a lock with no owner behind
        raise GuardRefused(f"refused: could not write the lock owner: {type(exc).__name__}") from None


def _remove_empty(lock_dir: Path) -> None:
    try:
        lock_dir.rmdir()
    except OSError:
        pass


def release_lock(lock_dir: Path, owner: str) -> bool:
    """Remove the lock ONLY when owner.txt names this owner. The directory is first renamed away atomically, so a lock that was swapped
    to someone else between the check and the delete is verified again after the move and put back if it is not ours. A foreign,
    unreadable or ownerless lock is never deleted. Returns True when removed."""
    if not _valid_owner(owner) or not lock_dir.is_dir() or lock_owner(lock_dir) != owner:
        return False
    parked = lock_dir.with_name(f"{lock_dir.name}.releasing-{os.getpid()}-{os.urandom(4).hex()}")
    try:
        os.rename(lock_dir, parked)
    except OSError:
        return False
    if lock_owner(parked) != owner:   # swapped in the gap: restore it exactly as found
        try:
            os.rename(parked, lock_dir)
        except OSError:
            pass                       # someone re-took the name meanwhile: leave their parked copy, delete nothing
        return False
    for child in parked.iterdir():
        if child.is_file():
            child.unlink()
    parked.rmdir()
    return True


class deploy_lock:
    """with deploy_lock(dir, 'theme2exsel', 'what'): ...  takes the lock first (refuses if held) and releases it only if still ours."""
    def __init__(self, lock_dir: Path, owner: str, what: str = "") -> None:
        self.lock_dir, self.owner, self.what = Path(lock_dir), owner, what

    def __enter__(self) -> "deploy_lock":
        take_lock(self.lock_dir, self.owner, self.what)
        return self

    def __exit__(self, *exc: object) -> None:
        release_lock(self.lock_dir, self.owner)


def require_lock(lock_dir: Path, owner: str | None = None) -> None:
    if not lock_dir.is_dir() or not (lock_dir / "owner.txt").is_file():
        raise GuardRefused(f"refused: the deploy lock {lock_dir} is not held (take it with mkdir, R5) or has no owner.txt")
    if owner is not None and lock_owner(lock_dir) != owner:
        raise GuardRefused(f"refused: the deploy lock {lock_dir} is held by another session, not '{owner}'")


def check_source_is_main(upload: dict[str, str], prefix: str, git: GitMain) -> dict[str, str]:
    """Every uploaded file must equal origin/main. Returns rel -> main sha; raises on the first stale or unknown file."""
    stale, unknown, main_hash = [], [], {}
    for rel, digest in upload.items():
        data = git.blob(prefix + rel)
        if data is None:
            unknown.append(rel)
            continue
        main_hash[rel] = sha256(data)
        if main_hash[rel] != digest:
            stale.append(rel)
    if unknown or stale:
        raise GuardRefused(f"refused: the source tree is not fresh origin/main (differs from main: {stale[:10]}; not on main: {unknown[:10]}). Rebuild the upload from origin/main.")
    return main_hash


def plan_push(upload: dict[str, str], live: dict[str, str], history: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    """(to_push, aborted). A file already equal to live is skipped; live equal to an older main version is pushed; a file that is
    not on live yet is pushed; live matching neither the upload nor an older main version is an ABORT (never overwritten)."""
    push, aborted = [], []
    for rel, digest in upload.items():
        have = live.get(rel)
        if have == digest:
            continue
        if have is None or have in history.get(rel, [])[1:]:
            push.append(rel)
        else:
            aborted.append(rel)
    return push, aborted


def verify_live_equals_main(live: dict[str, str], rels: Iterable[str], main_hash: dict[str, str]) -> list[str]:
    return [rel for rel in rels if live.get(rel) != main_hash.get(rel)]


def record_deploy(lock_dir: Path, commit: str, files: list[str], site: str) -> None:
    with open(lock_dir / "owner.txt", "a", encoding="utf-8") as handle:
        handle.write(f"deployed {site} from origin/main {commit[:12]}: {', '.join(files)}\n")


def run_guarded_deploy(*, tree: Path, site: str, lock_dir: Path, git: GitMain, live_hashes: Callable[[], dict[str, str]],
                       push: Callable[[Path, list[str]], int], purge: Callable[[], str], prefix: str | None = None, owner: str | None = None) -> dict[str, Any]:
    """The whole guarded deploy with ssh/sftp injected (the real ones live in live_ops). `push(stage, rels)` uploads rels from the staged
    copy. `live_hashes()` must raise when the scan is incomplete (a missing hash is only ever 'file absent' after a complete scan).
    Residual risk, stated: live can still change between the second live scan and the upload (seconds); the R5 lock serialises sessions."""
    prefix = prefix if prefix is not None else MAIN_PREFIX[site]
    require_lock(lock_dir, owner)
    git.fetch()
    commit = git.head()
    git.ref = commit   # every later read is pinned to this one commit, so validation, history and the receipt agree
    with tempfile.TemporaryDirectory(prefix="deploy_guard_") as tmp:
        stage = Path(tmp)
        upload = stage_tree(tree, stage)
        main_hash = check_source_is_main(upload, prefix, git)
        history = {rel: git.versions(prefix + rel) for rel in upload}
        rels, aborted = plan_push(upload, live_hashes(), history)
        if aborted:
            raise GuardRefused(f"aborted: live differs from BOTH the upload and every recent main version for {aborted[:10]}; nothing was overwritten. Someone changed live out of band or live is newer than main: report it.")
        base = {"action": "deploy", "site": site, "main_commit": commit[:12]}
        if not rels:
            record_deploy(lock_dir, commit, [], site)
            return {**base, "pushed": 0, "verdict": "PASS"}
        recheck, aborted = plan_push({r: upload[r] for r in rels}, live_hashes(), history)   # again right before the upload
        if aborted or recheck != rels:
            raise GuardRefused(f"aborted: live changed during the deploy for {(aborted or rels)[:10]}; nothing was overwritten.")
        code = push(stage, rels)
        left = verify_live_equals_main(live_hashes(), rels, main_hash)
        purged = purge()
        ok = code == 0 and not left and purged == "PASS"
        if ok:
            record_deploy(lock_dir, commit, rels, site)
        return {**base, "pushed": len(rels), "files": rels, "live_ne_main": left[:20], "purge": purged, "verdict": "PASS" if ok else "FAIL"}
