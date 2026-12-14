"""R31 as code (2 Dec 2026): deploy_guard refuses a stale source tree, aborts on live drift, verifies live == main and writes the lock owner.

Real git, no network: a bare 'origin' plus a clone. ssh/sftp are replaced by small fakes, so the negative controls prove the push is
never reached when the guard says no (the 16:51 UTC incident: an older envision-enquiries.php pushed over a newer main one)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision"))
import deploy_guard as dg  # noqa: E402

PREFIX = "mu/"
V1 = b"<?php // v1: UK line only\n"
V2 = b"<?php // v2: UK line and NL line\n"
HOTFIX = b"<?php // edited on the server by hand\n"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}


def git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=ENV)
    assert done.returncode == 0, done.stderr.decode()
    return done.stdout.decode().strip()


def commit(repo, rel, data, msg):
    (repo / PREFIX).mkdir(parents=True, exist_ok=True)
    (repo / PREFIX / rel).write_bytes(data)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)
    git(repo, "push", "-q", "origin", "HEAD:main")


@pytest.fixture
def world(tmp_path):
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True, env=ENV)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, env=ENV, capture_output=True)
    git(work, "checkout", "-q", "-b", "main")
    commit(work, "enq.php", V1, "v1")
    commit(work, "enq.php", V2, "v2")
    lock = tmp_path / "DEPLOY-LOCK.d"
    lock.mkdir()
    (lock / "owner.txt").write_text("crm session\n", encoding="utf-8")
    tree = tmp_path / "tree"
    tree.mkdir()
    return {"origin": origin, "work": work, "lock": lock, "tree": tree}


class Store:
    """A fake live site: a dict of rel -> bytes. push() copies from the staged upload like live_theme_sync.push."""

    def __init__(self, files, tree, works=True):
        self.files, self.tree, self.works, self.pushed = dict(files), tree, works, []
        self.scan_fails = False
        self.before_push = None   # hook run on every live scan after the first two (the race tests)
        self.scans = 0

    def hashes(self):
        self.scans += 1
        if self.scan_fails:
            raise SystemExit('refused: the live hash scan failed')
        if self.before_push and self.scans == 2:
            self.before_push(self)
        return {k: dg.sha256(v) for k, v in self.files.items()}

    def push(self, stage, rels):
        self.pushed.append(list(rels))
        if self.works:
            for rel in rels:
                self.files[rel] = (stage / rel).read_bytes()   # from the STAGED copy, like live_ops
        return 0


def run(world, store, *, tree_bytes=V2, purge="PASS"):
    (world["tree"] / "enq.php").write_bytes(tree_bytes)
    return dg.run_guarded_deploy(tree=world["tree"], site="envision-mu", lock_dir=world["lock"], git=dg.GitMain(world["work"]),
                                 live_hashes=store.hashes, push=store.push, purge=lambda: purge, prefix=PREFIX)


def test_fresh_main_tree_over_an_older_live_version_is_pushed_verified_and_logged(world):
    store = Store({"enq.php": V1}, world["tree"])
    receipt = run(world, store)
    assert receipt["verdict"] == "PASS" and receipt["pushed"] == 1 and store.files["enq.php"] == V2
    assert git(world["work"], "rev-parse", "origin/main")[:12] == receipt["main_commit"]
    assert receipt["main_commit"] in (world["lock"] / "owner.txt").read_text(encoding="utf-8")


def test_NEGATIVE_CONTROL_stale_upload_over_newer_live_is_refused_and_never_pushed(world):
    """The 2 Dec incident: live and main have the NL line (v2), the upload is an older copy (v1)."""
    store = Store({"enq.php": V2}, world["tree"])
    with pytest.raises(dg.GuardRefused, match="not fresh origin/main"):
        run(world, store, tree_bytes=V1)
    assert store.pushed == [] and store.files["enq.php"] == V2


def test_origin_moved_after_the_local_clone_so_a_tree_from_the_old_local_main_is_refused(world, tmp_path):
    """Proves the guard fetches: the clone is behind origin/main by one commit, the tree equals the clone's (old) main."""
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(world["origin"]), str(other)], check=True, env=ENV, capture_output=True)
    commit(other, "enq.php", b"<?php // v3 from another session\n", "v3")
    store = Store({"enq.php": V2}, world["tree"])
    with pytest.raises(dg.GuardRefused, match="not fresh origin/main"):
        run(world, store, tree_bytes=V2)
    assert store.pushed == []


def test_live_changed_out_of_band_matches_neither_so_nothing_is_overwritten(world):
    store = Store({"enq.php": HOTFIX}, world["tree"])
    with pytest.raises(dg.GuardRefused, match="aborted: live differs from BOTH"):
        run(world, store)
    assert store.pushed == [] and store.files["enq.php"] == HOTFIX


def test_live_already_equal_to_main_pushes_nothing(world):
    store = Store({"enq.php": V2}, world["tree"])
    receipt = run(world, store)
    assert receipt["verdict"] == "PASS" and receipt["pushed"] == 0 and store.pushed == []


def test_a_file_new_to_live_is_pushed(world):
    store = Store({}, world["tree"])
    assert run(world, store)["pushed"] == 1


def test_live_not_equal_to_main_after_the_push_is_a_FAIL_and_is_not_logged(world):
    store = Store({"enq.php": V1}, world["tree"], works=False)
    before = (world["lock"] / "owner.txt").read_text(encoding="utf-8")
    receipt = run(world, store)
    assert receipt["verdict"] == "FAIL" and receipt["live_ne_main"] == ["enq.php"]
    assert (world["lock"] / "owner.txt").read_text(encoding="utf-8") == before


def test_failed_purge_is_a_FAIL(world):
    assert run(world, Store({"enq.php": V1}, world["tree"]), purge="FAIL")["verdict"] == "FAIL"


def test_no_lock_directory_or_no_owner_file_refuses_before_anything_else(world):
    store = Store({"enq.php": V1}, world["tree"])
    (world["lock"] / "owner.txt").unlink()
    with pytest.raises(dg.GuardRefused, match="deploy lock"):
        run(world, store)
    world["lock"].rmdir()
    with pytest.raises(dg.GuardRefused, match="deploy lock"):
        run(world, store)
    assert store.pushed == []


def test_a_file_that_is_not_on_main_is_refused(world):
    store = Store({}, world["tree"])
    (world["tree"] / "private.php").write_bytes(b"<?php // never committed\n")
    with pytest.raises(dg.GuardRefused, match="not on main"):
        run(world, store)
    assert store.pushed == []


def test_fetch_failure_refuses(world):
    git(world["work"], "remote", "set-url", "origin", str(world["origin"]) + "-gone")
    with pytest.raises(dg.GuardRefused, match="fetch origin main failed"):
        run(world, Store({"enq.php": V1}, world["tree"]))


def test_tests_docs_and_caches_never_count_as_upload(world):
    store = Store({"enq.php": V1}, world["tree"])
    (world["tree"] / "tests").mkdir()
    (world["tree"] / "tests" / "x.php").write_bytes(b"not on main, not uploaded")
    assert run(world, store)["verdict"] == "PASS"


def test_a_failed_live_scan_never_reads_as_file_absent_and_nothing_is_pushed(world):
    store = Store({"enq.php": HOTFIX}, world["tree"])
    store.scan_fails = True
    with pytest.raises(SystemExit, match="live hash scan failed"):
        run(world, store)
    assert store.pushed == []


def test_a_hotfix_landing_between_the_scan_and_the_push_is_caught_by_the_recheck(world):
    store = Store({"enq.php": V1}, world["tree"])
    store.before_push = lambda s: s.files.__setitem__("enq.php", HOTFIX)   # lands after the first scan, before the recheck
    with pytest.raises(dg.GuardRefused, match="live changed during the deploy|aborted"):
        run(world, store)
    assert store.pushed == [] and store.files["enq.php"] == HOTFIX


def test_the_upload_is_the_validated_copy_even_if_the_source_changes_afterwards(world):
    store = Store({"enq.php": V1}, world["tree"])
    original_hashes = store.hashes

    def hashes_then_tamper():
        out = original_hashes()
        (world["tree"] / "enq.php").write_bytes(V1)   # the source tree is swapped for a stale copy after validation
        return out

    store.hashes = hashes_then_tamper
    receipt = run(world, store)
    assert receipt["verdict"] == "PASS" and store.files["enq.php"] == V2


def test_a_symlink_in_the_upload_is_refused(world, monkeypatch):
    (world["tree"] / "enq.php").write_bytes(V2)
    (world["tree"] / "link.php").write_bytes(V2)
    real = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: self.name == "link.php" or real(self))   # no symlink privilege needed on Windows
    store = Store({}, world["tree"])
    with pytest.raises(dg.GuardRefused, match="symlink"):
        dg.run_guarded_deploy(tree=world["tree"], site="envision-mu", lock_dir=world["lock"], git=dg.GitMain(world["work"]),
                              live_hashes=store.hashes, push=store.push, purge=lambda: "PASS", prefix=PREFIX)
    assert store.pushed == []


def test_the_tenth_older_main_version_still_counts_as_an_older_main_version(world):
    versions = [b"<?php // v%d\n" % i for i in range(3, 13)]   # v1, v2 exist; add ten more, so v1 is 11 behind and v2 is 10 behind
    for i, data in enumerate(versions):
        commit(world["work"], "enq.php", data, f"v{i + 3}")
    store = Store({"enq.php": V2}, world["tree"])   # v2 is exactly 10 older than main now
    assert run(world, store, tree_bytes=versions[-1])["verdict"] == "PASS"
    old = Store({"enq.php": V1}, world["tree"])     # v1 is 11 older: not a recognised recent version
    with pytest.raises(dg.GuardRefused, match="aborted"):
        run(world, old, tree_bytes=versions[-1])


def test_the_repo_prefix_cannot_be_chosen_on_the_command_line():
    import importlib.util
    spec = importlib.util.spec_from_file_location("live_ops_src", Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "live_ops.py")
    assert "--main-prefix" not in spec.loader.get_source("live_ops_src")


def _live_ops():
    import importlib.util
    path = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "live_ops.py"
    spec = importlib.util.spec_from_file_location("live_ops_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_live_scan_command_has_no_pipe_so_a_find_failure_cannot_be_masked(monkeypatch):
    live_ops = _live_ops()
    seen = []
    monkeypatch.setattr(live_ops, "ssh_text", lambda client, cmd, timeout=900: (seen.append(cmd) or (0, "a" * 64 + "  ./x.php")))
    assert live_ops.live_file_hashes(object(), "mu") == {"x.php": "a" * 64}
    assert "|" not in seen[0] and "-exec sha256sum" in seen[0] and "xargs" not in seen[0]


def test_a_nonzero_scan_exit_even_with_partial_output_aborts(monkeypatch):
    live_ops = _live_ops()
    monkeypatch.setattr(live_ops, "ssh_text", lambda client, cmd, timeout=900: (1, "a" * 64 + "  ./x.php"))   # find could not list a directory
    with pytest.raises(SystemExit, match="live hash scan"):
        live_ops.live_file_hashes(object(), "mu")


def test_take_lock_refuses_when_held_and_leaves_the_foreign_lock_alone(tmp_path):
    lock = tmp_path / "DEPLOY-LOCK.d"
    dg.take_lock(lock, "other-session", "their deploy")
    with pytest.raises(dg.GuardRefused, match="already held"):
        with dg.deploy_lock(lock, "mine"):
            raise AssertionError("the body must never run when the lock is held")
    assert lock.is_dir() and dg.lock_owner(lock) == "other-session"          # no removal


def test_release_only_removes_a_lock_that_names_us(tmp_path):
    lock = tmp_path / "DEPLOY-LOCK.d"
    dg.take_lock(lock, "other-session", "x")
    assert dg.release_lock(lock, "mine") is False and lock.is_dir()          # foreign owner: untouched
    (lock / "owner.txt").unlink()
    assert dg.release_lock(lock, "mine") is False and lock.is_dir()          # no owner file: untouched
    (lock / "owner.txt").write_text("session: mine what: y\n", encoding="utf-8")
    assert dg.release_lock(lock, "mine") is True and not lock.exists()


def test_context_manager_takes_and_releases_and_does_not_release_a_lock_swapped_to_someone_else(tmp_path):
    lock = tmp_path / "DEPLOY-LOCK.d"
    with dg.deploy_lock(lock, "mine", "z"):
        assert dg.lock_owner(lock) == "mine"
    assert not lock.exists()
    with dg.deploy_lock(lock, "mine", "z"):
        (lock / "owner.txt").write_text("session: thief what: q\n", encoding="utf-8")   # someone replaced it meanwhile
    assert lock.is_dir() and dg.lock_owner(lock) == "thief"


def test_guarded_deploy_with_an_owner_refuses_a_lock_held_by_someone_else_before_any_push(world):
    store = Store({}, world["tree"])
    (world["lock"] / "owner.txt").write_text("session: other-session what: theirs\n", encoding="utf-8")
    with pytest.raises(dg.GuardRefused, match="another session"):
        dg.run_guarded_deploy(tree=world["tree"], site="envision-mu", lock_dir=world["lock"], git=dg.GitMain(world["work"]), live_hashes=store.hashes,
                              push=store.push, purge=lambda: "PASS", prefix=PREFIX, owner="mine")
    assert store.pushed == []


def test_owner_must_be_one_token_and_prefix_names_do_not_collide(tmp_path):
    lock = tmp_path / "DEPLOY-LOCK.d"
    for bad in ("", "two words", " pad", "a/b"):
        with pytest.raises(dg.GuardRefused, match="one token"):
            dg.take_lock(lock, bad)
    assert not lock.exists()
    dg.take_lock(lock, "theme2exsel-b", "x")
    assert dg.release_lock(lock, "theme2exsel") is False and lock.is_dir()      # a name that is a prefix of the holder's does not match


def test_unreadable_owner_file_is_no_owner_and_the_lock_survives(tmp_path):
    lock = tmp_path / "DEPLOY-LOCK.d"
    lock.mkdir()
    (lock / "owner.txt").write_bytes(b"session: mine \xff\xfe\n")
    assert dg.lock_owner(lock) == "" and dg.release_lock(lock, "mine") is False and lock.is_dir()


def test_lock_swapped_between_check_and_delete_is_restored_not_deleted(tmp_path, monkeypatch):
    lock = tmp_path / "DEPLOY-LOCK.d"
    dg.take_lock(lock, "mine", "a")
    real = dg.lock_owner
    calls = {"n": 0}
    def swapped(d):
        calls["n"] += 1
        if calls["n"] == 2:                    # the re-check after the atomic move: pretend it now names someone else
            return "thief"
        return real(d)
    monkeypatch.setattr(dg, "lock_owner", swapped)
    assert dg.release_lock(lock, "mine") is False
    assert lock.is_dir() and (lock / "owner.txt").is_file()                      # put back exactly as found
    assert not [p for p in tmp_path.iterdir() if "releasing" in p.name]


def test_failed_owner_write_does_not_leave_an_ownerless_lock(tmp_path, monkeypatch):
    lock = tmp_path / "DEPLOY-LOCK.d"
    real_open = open
    def boom(path, *a, **k):
        if str(path).endswith("owner.txt"):
            raise OSError("disk full")
        return real_open(path, *a, **k)
    monkeypatch.setattr("builtins.open", boom)
    with pytest.raises(dg.GuardRefused, match="could not write"):
        dg.take_lock(lock, "mine", "a")
    monkeypatch.undo()
    assert not lock.exists()
