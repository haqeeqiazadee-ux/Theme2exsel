"""Offline test of price_all.py's Media360 / lock guards (Codex r1 P1-1, P1-2). No store, Keepa or DHL calls.
Runs a copy of price_all.py in a temp folder with stubbed pages, clock, task state and run_scope subprocess."""
import importlib.util
import json
import shutil
import sys
import tempfile
import types
from datetime import datetime as real_dt, timezone
from pathlib import Path

SRC = Path("C:/q/envision-tier-pricing/price_all.py")
results = []


def check(name, cond):
    results.append((name, bool(cond)))


def load(tmp: Path, minutes, running, priced_seq, run_outcomes, other_scope=None):
    shutil.copy(SRC, tmp / "price_all.py")
    plans = tmp / "plans"
    (plans / "hourly").mkdir(parents=True)
    for i in range(3):
        (tmp / f"daily{i}_scope.json").write_text(json.dumps({"products": [{"store_id": 100 + i * 10 + k, "ean13": f"e{i}{k}"} for k in range(5)]}))
    if other_scope is not None:
        ids, extra = other_scope if isinstance(other_scope, tuple) else (other_scope, {"active": True, "started_utc": "2026-11-29T12:00:00+00:00"})
        (tmp / "catchup_scope_b.json").write_text(json.dumps({**extra, "products": [{"store_id": s} for s in ids]}))
    clock = {"i": 0}
    busy = types.ModuleType("m360_busy")
    busy.media360_running = lambda: running(clock["i"])
    sys.modules["m360_busy"] = busy
    spec = importlib.util.spec_from_file_location("price_all_t", tmp / "price_all.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.PLANS = plans

    class FakeDT(real_dt):
        @classmethod
        def now(cls, tz=None):
            m = minutes[min(clock["i"], len(minutes) - 1)]
            return real_dt(2026, 11, 29, 12, m, 0, tzinfo=tz)
    mod.datetime = FakeDT
    mod.time = types.SimpleNamespace(sleep=lambda s: clock.__setitem__("i", clock["i"] + 1), time=__import__("time").time)
    mod.priced_recently = lambda: priced_seq(clock["i"])
    mod.stocked = lambda e: True
    mod.CHUNK = 60
    calls = []

    def fake_run(cmd, **kw):
        scope = json.loads((tmp / cmd[5]).read_text())["products"]
        calls.append([p["store_id"] for p in scope])
        out = run_outcomes(len(calls), scope)
        import time as t
        t.sleep(0.02)
        (plans / "hourly" / f"hourly_{len(calls):04d}.json").write_text(json.dumps(out))
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    mod.subprocess = types.SimpleNamespace(run=fake_run)
    return mod, calls, clock


# A. lock-skipped first run: no attempts counted, next try only after the window closes and reopens
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    minutes = [30, 30, 45, 50, 25] + [25] * 50

    def outcome(n, scope):
        if n == 1:
            return {"skipped": "another hourly run holds the lock"}
        return {"rows": [{"store_id": p["store_id"]} for p in scope]}
    mod, calls, clock = load(tmp, minutes, lambda i: False, lambda i: set(), outcome)
    mod.main()
    check("A two runs (skip, then priced)", len(calls) == 2)
    check("A retries not counted on lock skip", all(v == 1 for v in getattr(mod.main, "_retries", {}).values()))
    log = [json.loads(x) for x in (tmp / "price_all.log").read_text().splitlines()]
    check("A skip logged", any("lock" in str(r.get("skipped", "")) and r.get("pages") == 0 for r in log))
    check("A waited out the window before retrying", clock["i"] >= 3)
    check("A all 15 pages tried at the end", len(json.loads((tmp / "tried.json").read_text())) == 15)

# B. pages priced during the wait are not sent; C. the other worker's scope is excluded
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    minutes = [10, 10, 10, 25] + [25] * 50
    priced = lambda i: {100, 101} if i >= 2 else set()
    mod, calls, clock = load(tmp, minutes, lambda i: False, priced,
                             lambda n, scope: {"rows": [{"store_id": p["store_id"]} for p in scope]}, other_scope=[120, 121])
    mod.main()
    first = calls[0] if calls else []
    check("B priced-during-wait pages excluded", 100 not in first and 101 not in first)
    check("C other worker's pages excluded", 120 not in first and 121 not in first)
    check("B/C remaining 11 pages sent", len(first) == 11)

    sc = json.loads((tmp / "catchup_scope.json").read_text())
    check("E own scope marked finished after the run", sc.get("active") is False and sc.get("ended_utc"))

# F. a stale (3 h old) active scope, a finished one and an old unflagged one are all ignored
for label, extra in (("stale", {"active": True, "started_utc": "2026-11-29T08:00:00+00:00"}),
                     ("finished", {"active": False, "started_utc": "2026-11-29T12:00:00+00:00"}),
                     ("unflagged", {})):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        mod, calls, clock = load(tmp, [25] * 60, lambda i: False, lambda i: set(),
                                 lambda n, scope: {"rows": [{"store_id": p["store_id"]} for p in scope]},
                                 other_scope=([120, 121], extra))
        mod.main()
        check(f"F {label} peer scope ignored", calls and 120 in calls[0] and len(calls[0]) == 15)

# D. never starts while Media360Daily runs
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    minutes = [25] * 60
    mod, calls, clock = load(tmp, minutes, lambda i: i < 4, lambda i: set(),
                             lambda n, scope: {"rows": [{"store_id": p["store_id"]} for p in scope]})
    mod.main()
    check("D waited 4 ticks for Media360Daily", clock["i"] >= 4 and len(calls) == 1)

for n, ok in results:
    print(("PASS " if ok else "FAIL ") + n)
print(f"{sum(ok for _, ok in results)}/{len(results)}")
