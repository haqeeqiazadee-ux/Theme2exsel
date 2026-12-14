"""Offline test of run_scope.py's Keepa lease deadline (Codex r2 P1). Imports run_scope (no main()), installs the deadline,
and drives the REAL set_prices_keepa.refresh_amazon_prices / attach_amazon_domain with a fake Keepa client and a fake lease."""
import contextlib
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.argv = ["run_scope.py"]
sys.path.insert(0, "C:/q/envision-tier-pricing")
import run_scope as rs  # noqa: E402

spk = rs.spk
results = []


def check(name, cond):
    results.append((name, bool(cond)))


class FakeClient:
    unit, lookup_unit = 1, 1

    def __init__(self, left=1000):
        self.left, self.fetches, self.sleeps = left, 0, []

    def token_status(self):
        return self.left

    def fetch(self, asin, domain=None):
        self.fetches += 1
        self.left -= 1
        return {"status": "OK"}, 1

    def load_record(self, asin):
        return {}


def products(n):
    return [{"asin": f"B0{i:08d}", "ean13": f"{i:013d}", "problems": [], "amazon": None} for i in range(n)]


rs._install_lease_deadline()
rs._install_lease_deadline()   # idempotent
check("installed once", getattr(spk._Budget.admit, "_m360_deadline", False))

lease = lambda: contextlib.nullcontext()   # noqa: E731

# 1. past the deadline: nothing is fetched, every target refused, lease released
rs._lease_deadline = lambda: datetime.now() - timedelta(seconds=1)
c = FakeClient()
ps = products(5)
r = spk.refresh_amazon_prices(ps, client=c, lease=lease, every=True, sleep=lambda s: None)
check("1 no fetch after deadline", c.fetches == 0)
check("1 all refused with the deadline reason", all("deadline" in str(p["amazon_refresh"].get("reason", "")) for p in ps))
check("1 lease released", r.get("lease") == "released")

# 2. well before the deadline: normal behaviour
rs._lease_deadline = lambda: datetime.now() + timedelta(hours=1)
c = FakeClient()
ps = products(5)
spk.refresh_amazon_prices(ps, client=c, lease=lease, every=True, sleep=lambda s: None)
check("2 all fetched before deadline", c.fetches == 5)

# 3. a refill wait that would cross the deadline is refused (bucket below floor, deadline in 10 s)
rs._lease_deadline = lambda: datetime.now() + timedelta(seconds=10)
c = FakeClient(left=0)
slept = []
ps = products(3)
spk.refresh_amazon_prices(ps, client=c, lease=lease, every=True, sleep=lambda s: slept.append(s))
check("3 no refill wait past the deadline", sum(slept) <= 10 and c.fetches == 0)
check("3 refused as refill wait over the cap", all("refill wait" in str(p["amazon_refresh"].get("reason", "")) for p in ps))

# 4. the deadline is reached mid-run: later products are not fetched
calls = {"n": 0}


def deadline_after_two():
    calls["n"] += 1
    return datetime.now() + (timedelta(hours=1) if calls["n"] <= 2 else timedelta(seconds=-1))


rs._lease_deadline = deadline_after_two
c = FakeClient()
ps = products(6)
spk.refresh_amazon_prices(ps, client=c, lease=lease, every=True, sleep=lambda s: None)
check("4 stops fetching at the deadline", c.fetches == 2)

# 5. the EUR-domain refresh (attach_amazon_domain) also stops at the deadline
rs._lease_deadline = lambda: datetime.now() - timedelta(seconds=1)
c = FakeClient()
with tempfile.TemporaryDirectory() as d:
    spk.attach_amazon_domain(products(4), Path(d), 3, "amazon_de", "signals_de", refresh=True, client=c, lease=lease,
                             sleep=lambda s: None)
check("5 DE refresh: no fetch after deadline", c.fetches == 0)

# 6. the real deadline is :57 of the current hour
d = rs.DEADLINE_MINUTE
check("6 deadline minute is 57", d == 57)

# 7. the bounded lease refuses at/after :57 before acquiring anything (fake lock: never touches the live state lock)
import threading  # noqa: E402
acquired = []


class FakeLock:
    def __enter__(self):
        acquired.append(1)
        return self

    def __exit__(self, *exc):
        return False


rs._main_state_lock = lambda: FakeLock()
rs._lease_deadline = lambda: datetime.now() - timedelta(seconds=1)
c = FakeClient()
r = spk.refresh_amazon_prices(products(3), client=c, every=True, sleep=lambda s: None)   # default lease = bounded lease
check("7 lease refused after :57, nothing acquired or fetched", not acquired and c.fetches == 0 and "not acquired" in r.get("lease", ""))
rs._lease_deadline = lambda: datetime.now() + timedelta(hours=1)
r = spk.refresh_amazon_prices(products(3), client=FakeClient(), every=True, sleep=lambda s: None)
check("7 lease taken and released before :57", acquired == [1] and r.get("lease") == "released" and rs._LEASE["held"] == 0)

# 8. watchdog: ends the process when the lease is held at the kill time, and logs it; not when the lease is free
far = datetime.now() + timedelta(days=1)          # the real watchdog thread never sees this as past
rs.WATCHDOG_LOG = Path(tempfile.mkdtemp()) / "wd.log"
exits = []
rs._LEASE.update(held=1, kill_at=far)
rs._watchdog(poll_s=0, now=lambda: far + timedelta(seconds=1), exit_fn=exits.append)
check("8 watchdog exits with 3 while held past kill time", exits == [3] and rs.WATCHDOG_LOG.exists())
rs._LEASE.update(held=0, kill_at=far)
polls = {"n": 0}


def stop_after(s):
    polls["n"] += 1
    if polls["n"] > 3:
        raise StopIteration


rs_time = __import__("time")
orig_sleep = rs_time.sleep
rs_time.sleep = stop_after
try:
    rs._watchdog(poll_s=0, now=lambda: far + timedelta(seconds=1), exit_fn=exits.append)
except StopIteration:
    pass
finally:
    rs_time.sleep = orig_sleep
check("8 no exit when the lease is free", exits == [3])

# 9. a Keepa fetch that blocks past the kill time: the watchdog fires while the lease is held
gate = threading.Event()
fired = []


class BlockingClient(FakeClient):
    def fetch(self, asin, domain=None):
        gate.wait(5)
        return super().fetch(asin, domain)


rs._lease_deadline = lambda: datetime.now() + timedelta(hours=1)
t = threading.Thread(target=lambda: spk.refresh_amazon_prices(products(1), client=BlockingClient(), every=True,
                                                               sleep=lambda s: None))
t.start()
for _ in range(100):
    if rs._LEASE["held"]:
        break
    __import__("time").sleep(0.01)
held_during_fetch = rs._LEASE["held"] == 1
rs._LEASE["kill_at"] = far
rs._watchdog(poll_s=0, now=lambda: far + timedelta(seconds=1), exit_fn=lambda code: (fired.append(code), gate.set()))
t.join(5)
check("9 watchdog fires during a blocking fetch that holds the lease", held_during_fetch and fired == [3])
rs._LEASE.update(held=0, kill_at=None)

# 10. before ending the process the watchdog releases this run's own hourly lock file (no 2 h lock-out)
lock_path = Path(tempfile.mkdtemp()) / "hourly.lock"
run_lock = rs.hourly.RunLock(lock_path).__enter__()
tracked = run_lock in rs._RUN_LOCKS and lock_path.exists()
codes = []
rs._LEASE.update(held=1, kill_at=far)
rs._watchdog(poll_s=0, now=lambda: far + timedelta(seconds=1), exit_fn=codes.append)
check("10 hourly lock released before exit", tracked and not lock_path.exists() and codes == [3] and not rs._RUN_LOCKS)
rs._LEASE.update(held=0, kill_at=None)

for n, ok in results:
    print(("PASS " if ok else "FAIL ") + n)
print(f"{sum(ok for _, ok in results)}/{len(results)}")
