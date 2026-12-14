"""Run the live hourly Set Prices cycle (set_prices_hourly.run: plan with a live Amazon refresh, backup, apply with the hourly
rules) over another product list: the daily and weekly lanes of the T0-T2 pages (founder 2026-11-25). Outside the repo; the
pricing code is the repo's own, unchanged. It shares the hourly lock, so it never runs alongside the hourly job, and it steps
aside in the 05:00 hour like the hourly job.

    via_uk.py run_scope.py daily_scope.json [--execute] [--estimate-dhl]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
sys.path.insert(0, str(Path(__file__).absolute().parent))
import moq_sync  # noqa: E402
import set_prices_hourly as hourly  # noqa: E402
import set_prices_keepa as spk  # noqa: E402

# 2026-11-29 (Media360Daily ES 10:21 failure, Keepa HTTP 429): set_prices_keepa's "shared" Keepa lease is a StateLock on
# <its checkout>/reports/media360_daily/state.json.lock. This code runs from E:/t2x-env/moq-run, whose reports folder is a
# separate real folder, so the lock was never the one Media360Daily holds (main checkout -> E:/offload/.../reports), and
# both drained the same Keepa token bucket at once. These lanes and the catch-up pricer take the MAIN checkout's lock
# instead, so they truly wait for Media360Daily (and it for them). The pricing code itself is unchanged.
MAIN_STATE = Path("C:/Users/PC/Projects/amazon-dropship-scoring/reports/media360_daily/state.json")


def _main_state_lock():
    import media360_daily as daily  # noqa: PLC0415 - imported by set_prices_keepa already (same module)

    return daily.StateLock(daily.state_lock_path(MAIN_STATE), timeout_s=spk.LEASE_TIMEOUT_S)


class _BoundedLease:
    """The main checkout's lease, never taken at or after :57 and never held past :59:00 (watchdog below)."""

    def __init__(self):
        self.lock = None

    def __enter__(self):
        from datetime import datetime  # noqa: PLC0415

        now = datetime.now()
        if now >= _lease_deadline():
            _DEADLINE["refused"] += 1
            raise RuntimeError("lease deadline (:57) before the :00 Media360Daily cycle")
        self.lock = _main_state_lock()
        self.lock.__enter__()
        _LEASE["held"] += 1
        _LEASE["kill_at"] = now.replace(minute=KILL_MINUTE, second=0, microsecond=0)
        return self

    def __exit__(self, *exc):
        _LEASE["held"] -= 1
        return self.lock.__exit__(*exc)


def _main_keepa_lease():
    return _BoundedLease()


for _fn in (getattr(spk, n, None) for n in dir(spk)):
    if callable(_fn) and getattr(_fn, "__kwdefaults__", None) and "lease" in _fn.__kwdefaults__:
        _fn.__kwdefaults__["lease"] = _main_keepa_lease
spk.shared_keepa_lease = _main_keepa_lease

# 2026-11-29 (W7 G8, Codex r1/r2): Media360Daily starts at :00 and waits 120 s for this lease. The lease is held for the
# whole Keepa refresh (client setup, token checks, every fetch, refill waits), so a run must stop using Keepa by :57 of
# the hour. Every fetch in refresh_amazon_prices and attach_amazon_domain is preceded by _Budget.admit: after the deadline
# it refuses (no fetch), and a refill wait is never allowed to run past it. What is left is at most one fetch in flight,
# so the lease is released by about :58. A product refused this way keeps its current price (a transient hold).
DEADLINE_MINUTE = 57
KILL_MINUTE = 59   # hard bound: the watchdog ends the process if the lease is still held at :59:00 (Codex r3)
WATCHDOG_LOG = Path(__file__).absolute().parent / "lease_watchdog.log"
_DEADLINE = {"refused": 0}
_LEASE = {"held": 0, "kill_at": None}


def _watchdog(poll_s: float = 5.0, now=None, exit_fn=None):
    """Runs in a daemon thread. A Keepa call can block for minutes (120 s socket timeout per operation), so admit() alone
    cannot bound the lease; ending the process releases the OS lock. Only reachable while the plan's Keepa refresh holds
    the lease, which is before any store write."""
    import os  # noqa: PLC0415
    import time as _t  # noqa: PLC0415
    from datetime import datetime  # noqa: PLC0415

    now = now or datetime.now
    exit_fn = exit_fn or os._exit
    while True:
        kill_at = _LEASE["kill_at"]
        if _LEASE["held"] > 0 and kill_at is not None and now() >= kill_at:
            try:
                with WATCHDOG_LOG.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"local": now().isoformat(timespec="seconds"), "scope": sys.argv[1:2],
                                         "action": "lease still held at :59 - process ended so Media360Daily can take it"}) + "\n")
            except Exception:  # noqa: BLE001 - the exit matters more than the log line
                pass
            for run_lock in list(_RUN_LOCKS):   # release this run's own hourly lock file the normal way first, so the
                try:                             # next hourly run is not locked out for LOCK_STALE_S (2 h)
                    run_lock.__exit__(None, None, None)
                except Exception:  # noqa: BLE001
                    pass
            exit_fn(3)
            return
        _t.sleep(poll_s)


_RUN_LOCKS: list = []


def _track_run_locks():
    """Remember the hourly RunLock this process holds (set_prices_hourly.RunLock), for the watchdog above."""
    cls = hourly.RunLock
    if getattr(cls.__enter__, "_m360_tracked", False):
        return
    enter, leave = cls.__enter__, cls.__exit__

    def tracked_enter(self):
        got = enter(self)
        _RUN_LOCKS.append(self)
        return got

    def tracked_exit(self, *exc):
        if self in _RUN_LOCKS:
            _RUN_LOCKS.remove(self)
        return leave(self, *exc)

    tracked_enter._m360_tracked = True
    cls.__enter__, cls.__exit__ = tracked_enter, tracked_exit


def _lease_deadline():
    from datetime import datetime  # noqa: PLC0415

    now = datetime.now()
    return now.replace(minute=DEADLINE_MINUTE, second=0, microsecond=0)


def _install_lease_deadline():
    from datetime import datetime  # noqa: PLC0415

    orig = spk._Budget.admit
    if getattr(orig, "_m360_deadline", False):
        return

    def admit(self, cost):
        left_s = (_lease_deadline() - datetime.now()).total_seconds()
        if left_s <= 0:
            _DEADLINE["refused"] += 1
            return "lease deadline (:57) before the :00 Media360Daily cycle"
        keep = self.max_wait_s
        self.max_wait_s = min(keep, self.waited + left_s)   # a refill wait may not cross the deadline
        try:
            return orig(self, cost)
        finally:
            self.max_wait_s = keep

    admit._m360_deadline = True
    spk._Budget.admit = admit
    import threading  # noqa: PLC0415

    _track_run_locks()
    threading.Thread(target=_watchdog, name="keepa-lease-watchdog", daemon=True).start()


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit("usage: run_scope.py <scope.json> [--execute]")
    scope = Path(args[0])
    if not scope.is_absolute():
        scope = Path(__file__).absolute().parent / scope
    moq_sync.moq_load_env()
    if "--estimate-dhl" in sys.argv:
        # Founder 2026-11-26: "use the Estimate by Weight option to price up right now" - when the live DHL engine gives no UK
        # quote (daily bulk budget spent, engine refusal), the weight-band estimate from dhl_estimate.py stands in. Catch-up only.
        import dhl_estimate  # noqa: PLC0415
        orig = hourly.sp.QuoteClient.quotes

        def quotes(self, product_id, value_ex, qtys, dest=None):
            got = orig(self, product_id, value_ex, qtys, dest)
            if dest is not None:
                return got
            return {q: (v if v is not None else dhl_estimate.estimate(product_id, q)) for q, v in got.items()}
        hourly.sp.QuoteClient.quotes = quotes
        hourly.HOURLY_KEEPA_TOKEN_CAP = 400   # catch-up only: 60 pages need ~250 tokens; the 200 cap left pages "Amazon not refreshed"
        hourly.sp.THREADS = 10   # catch-up only (founder 2026-11-26 "speed up"): 10 DHL quotes at a time instead of 4
    import time  # noqa: PLC0415
    import m360_busy  # noqa: PLC0415
    # 2026-11-29 (W7 G8): Media360Daily goes first on the shared Keepa lease. Wait up to 10 min for a running cycle, so a
    # :40/:55 lane still ends before the next :20 hourly run; after that the lease alone keeps the two apart.
    # The catch-up pricer (--estimate-dhl) checks this itself before a chunk and must keep its :22-:40 start, so it does
    # not wait here, and it does not retry a busy lock either: on 29 Nov those retries started chunks at :42, which ran into
    # the :00 Media360Daily cycle (11:35-12:08, 16:42-17:03). It simply waits for the next window.
    catch_up = "--estimate-dhl" in sys.argv
    waited_m360 = 0 if catch_up else m360_busy.wait_for_media360(600)
    _install_lease_deadline()
    tries = 0
    while True:
        try:
            lock_dir = next((Path(a.split("=", 1)[1]) for a in sys.argv if a.startswith("--lock-dir=")), None)
            receipt, code = hourly.run("--execute" in sys.argv, scope_path=scope, out_dir=lock_dir)
        except SystemExit as stop:
            receipt, code = {"error": str(stop)}, 2
        except Exception as exc:  # noqa: BLE001 - the type only
            receipt, code = {"error": type(exc).__name__}, 1
        # 2026-11-26: the 00:40 lane was skipped because the 00:20 hourly run still held the shared lock. Wait and retry
        # (4 x 5 min), so a lane is not lost for a whole day; stop early enough to leave the next hourly run its slot.
        if "lock" in str(receipt.get("skipped", "")) and tries < (0 if catch_up else 4):
            tries += 1
            time.sleep(300)
            waited_m360 += m360_busy.wait_for_media360(300)   # a retry also lets a running Media360Daily cycle go first
            continue
        break
    receipt["lock_retries"] = tries
    receipt["waited_for_media360_s"] = waited_m360
    receipt["keepa_lease_deadline_refusals"] = _DEADLINE["refused"]
    receipt["lane_scope"] = scope.name
    print(json.dumps({k: v for k, v in receipt.items() if k != "rows"}, default=str)[:2000])
    return code


if __name__ == "__main__":
    sys.exit(main())
