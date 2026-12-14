"""The Keepa lease the pricers share with Media360Daily: one OS lock, named by MEDIA360_STATE_PATH. Pure, no network, no Keepa."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
sys.path.insert(0, str(REPO / "scripts" / "cloud"))
import media360_daily as daily  # noqa: E402
import set_prices_keepa as spk  # noqa: E402

HOLDER = (
    "import sys, time\n"
    "sys.path[:0] = [sys.argv[1], sys.argv[3]]\n"
    "import media360_daily as daily\n"
    "from pathlib import Path\n"
    "lock = daily.StateLock(daily.state_lock_path(Path(sys.argv[2])), timeout_s=5)\n"
    "lock.__enter__()\n"
    "print('HELD', flush=True)\n"
    "time.sleep(120)\n"
)


@pytest.fixture
def state(tmp_path, monkeypatch):
    path = tmp_path / "main" / "reports" / "media360_daily" / "state.json"
    path.parent.mkdir(parents=True)
    monkeypatch.setenv("MEDIA360_STATE_PATH", str(path))
    return path


def _spawn_holder(state: Path) -> subprocess.Popen:
    """Another Keepa consumer (Media360Daily's own StateLock over the same state file) in its own process."""
    proc = subprocess.Popen([sys.executable, "-c", HOLDER, str(REPO / "scripts" / "cloud"), str(state), str(REPO)],
                            cwd=str(state.parent), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    assert proc.stdout is not None and proc.stdout.readline().strip() == "HELD"
    return proc


def _fast(lease):
    lease.timeout_s, lease.poll_s = 0.4, 0.05
    return lease


def test_the_lease_locks_the_named_media360_state_from_another_checkout(state):
    lease = spk.shared_keepa_lease()
    assert lease.path == daily.state_lock_path(state)                       # the file Media360Daily locks, not this checkout's
    assert lease.path != daily.state_lock_path(daily.STATE_PATH)


def test_the_lease_reads_media360_state_path_from_the_checkouts_env_local(monkeypatch, tmp_path):
    monkeypatch.delenv("MEDIA360_STATE_PATH", raising=False)
    (tmp_path / ".env.local").write_text("OTHER=1\nMEDIA360_STATE_PATH=C:/main/reports/media360_daily/state.json\n", encoding="utf-8")
    assert spk.media360_state_path(tmp_path) == Path("C:/main/reports/media360_daily/state.json")


def test_the_lease_refuses_a_named_state_folder_that_does_not_exist(monkeypatch, tmp_path):
    monkeypatch.setenv("MEDIA360_STATE_PATH", str(tmp_path / "nowhere" / "state.json"))
    with pytest.raises(RuntimeError):
        spk.shared_keepa_lease()
    calls = []
    client = type("C", (), {"token_status": lambda self: calls.append(1)})()
    receipt = spk.refresh_amazon_prices([{"ean13": "1"}], client=client, lease=spk.shared_keepa_lease, every=True)
    assert receipt["lease"].startswith("not acquired") and calls == []      # fail-closed: nothing spent


def test_without_media360_state_path_the_lease_is_this_checkouts_own(monkeypatch, tmp_path):
    monkeypatch.delenv("MEDIA360_STATE_PATH", raising=False)
    monkeypatch.setattr(spk, "ROOT", tmp_path)                              # no .env.local here
    assert spk.shared_keepa_lease().path == daily.state_lock_path(daily.STATE_PATH)


def test_two_keepa_consumers_cannot_hold_the_lease_at_once(state):
    holder = _spawn_holder(state)                                           # Media360Daily mid-market
    try:
        with pytest.raises(daily.SharedLedgerBusyError):
            with _fast(spk.shared_keepa_lease()):                           # the hourly pricer / MOQ check asks for it
                pytest.fail("the pricer got the lease while Media360Daily held it")
        calls = []
        client = type("C", (), {"token_status": lambda self: calls.append(1)})()
        receipt = spk.refresh_amazon_prices([{"ean13": "1"}], client=client, lease=lambda: _fast(spk.shared_keepa_lease()), every=True)
        assert receipt["lease"].startswith("not acquired") and calls == []  # refused: not one Keepa token spent
    finally:
        holder.kill()
        holder.wait()


def test_the_pricer_holds_the_lease_against_the_other_consumer_too(state):
    with spk.shared_keepa_lease():
        other = _fast(daily.StateLock(daily.state_lock_path(state)))        # Media360Daily asks for the same file
        with pytest.raises(daily.SharedLedgerBusyError):
            other.__enter__()
    with _fast(daily.StateLock(daily.state_lock_path(state))):              # released on exit: the other consumer now gets it
        pass


def test_a_crashed_holders_lease_expires_with_its_process(state):
    holder = _spawn_holder(state)
    with pytest.raises(daily.SharedLedgerBusyError):
        with _fast(spk.shared_keepa_lease()):
            pass
    holder.kill()                                                           # a crash: no release, no clean-up
    holder.wait()
    deadline = time.monotonic() + 10
    while True:
        try:
            with _fast(spk.shared_keepa_lease()):
                break                                                       # the kernel freed it; no stale file wedges the pricer
        except daily.SharedLedgerBusyError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
