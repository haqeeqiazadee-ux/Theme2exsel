"""Price every lane page that has no current price (founder 2026-11-26: "run pricing on all the unpriced pages now"), outside the
repo. Repeats: take the pages of all daily/weekly lane scopes, drop those priced in the last 24 h and those this driver already
tried, write the next 40 to catchup_scope.json and run run_scope.py --execute on it (the repo's own hourly Set Prices cycle:
plan with live Amazon refresh, verified backup, apply). Starts a run only between :22 and :04 so the :20 hourly job (and its
48 h freeze) keeps its slot. Stops when nothing is left. One line per run to price_all.log.

    python -X utf8 price_all.py
"""
import glob
import json
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).absolute().parent
PLANS = Path("C:/Users/PC/Projects/amazon-dropship-scoring/reports/t2x_envision/set_prices")
PY = "C:/Users/PC/.browser-use-env/Scripts/python.exe"
CHUNK = 60


ACTIVE_MAX_AGE_S = 2 * 3600   # a chunk takes under ~45 min; an "active" scope older than this was left by a crash


def peer_active_ids(path: Path) -> set | None:
    """Store ids the other worker is pricing now. Only a scope marked active and started under ACTIVE_MAX_AGE_S ago counts;
    an older scope file (no flag), a finished one or a crash-left one is ignored. None when the file is half-written."""
    if not path.exists():
        return set()
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - being written right now
        return None
    started = d.get("started_utc")
    if not d.get("active") or not started:
        return set()
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds()
    except Exception:  # noqa: BLE001
        return set()
    return {p["store_id"] for p in d.get("products") or []} if 0 <= age < ACTIVE_MAX_AGE_S else set()


def lane_pages() -> list[dict]:
    seen, out = set(), []
    for f in sorted(HERE.glob("daily*_scope.json")) + sorted(HERE.glob("weekly*_scope.json")):
        for p in json.loads(f.read_text(encoding="utf-8"))["products"]:
            if p["store_id"] not in seen:
                seen.add(p["store_id"])
                out.append(p)
    return out


_STOCK: dict = {}


def stocked(ean) -> bool:
    """True when the local supplier record (C:/q/m360_t0t2/supplier_records) holds an ITScope or Qogita offer for this EAN."""
    if ean not in _STOCK:
        f = Path("C:/q/m360_t0t2/supplier_records") / f"{ean}.json"
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            _STOCK[ean] = bool(d.get("itscope") or d.get("qogita"))
        except Exception:  # noqa: BLE001
            _STOCK[ean] = True   # unknown: try it early rather than late
    return _STOCK[ean]


def priced_recently() -> set[int]:
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y%m%dT%H%M%S")
    ids = set()
    for f in glob.glob(str(PLANS / "plan_2*.json")):
        if Path(f).stem[5:20] < cutoff:
            continue
        for r in json.loads(Path(f).read_text(encoding="utf-8")).get("rows") or []:
            if r.get("verdict") == "price" and r.get("store_id"):
                ids.add(int(r["store_id"]))
    return ids


def main() -> int:
    import sys  # noqa: PLC0415
    worker_b = "--worker-b" in sys.argv   # second worker (founder "speed up"): other end of the list, own lock, own scope file
    tf = HERE / ("tried_b.json" if worker_b else "tried.json")
    tried = set(json.loads(tf.read_text(encoding="utf-8"))) if tf.exists() else set()   # settled pages survive a restart
    log = HERE / ("price_all_b.log" if worker_b else "price_all.log")
    import m360_busy  # noqa: PLC0415
    other = HERE / ("catchup_scope.json" if worker_b else "catchup_scope_b.json")
    while True:
        # 2026-11-29: chunks take up to ~25 min; one started at :52 still held the hourly lock at :20 and the T0 hourly run
        # (the 18 go-live products) was skipped at 11:20. Start only from :22 to :40 so a chunk always ends before :20.
        # 2026-11-29 (W7 G8): and never while a Media360Daily cycle runs - a chunk holding the shared Keepa lease made it
        # refuse IT at 15:11 and pushed the 12:00 cycle past 13:00 (m360_busy.py). The list is built AFTER the wait, so
        # pages priced meanwhile (lanes, the other worker) are not sent again.
        while not (22 <= datetime.now().minute <= 40) or m360_busy.media360_running():
            time.sleep(30)
        busy_other = peer_active_ids(other)   # never price a page the other worker is pricing now
        if busy_other is None:   # half-written scope: re-check shortly
            time.sleep(30)
            continue
        recent = priced_recently()
        todo = [p for p in lane_pages() if p["store_id"] not in recent and p["store_id"] not in tried
                and p["store_id"] not in busy_other]
        todo.sort(key=lambda p: not stocked(p.get("ean13")))   # founder "speed up" for the ads: supplier-stocked pages first
        if not todo:
            break
        part = (todo[::-1] if worker_b else todo)[:CHUNK]
        scope_name = "catchup_scope_b.json" if worker_b else "catchup_scope.json"
        scope_doc = {"why": "Founder 2026-11-26: run pricing on all the unpriced pages now "
                            "(catch-up pass over lane pages with no current price).",
                     "active": True, "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "products": part}
        (HERE / scope_name).write_text(json.dumps(scope_doc, indent=1), encoding="utf-8")
        t0 = time.time()
        res = subprocess.run([PY, "-X", "utf8", "C:/q/envision-hourly-stock/via_uk.py", "run_scope.py", scope_name, "--execute", "--estimate-dhl"]
                             + (["--lock-dir=C:/q/envision-tier-pricing/worker_b"] if worker_b else []),
                             cwd=HERE, capture_output=True, encoding="utf-8", errors="replace")
        # the run is over: the scope stays on disk (never deleted) but is marked finished, so the other worker ignores it
        (HERE / scope_name).write_text(json.dumps(scope_doc | {"active": False,
                                                              "ended_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                                  indent=1), encoding="utf-8")
        # only pages with a settled outcome (priced, or a real hold) count as tried; a refused run (supplier API down) or a
        # transient hold (Amazon not refreshed, Keepa lease busy) leaves the page for the next try
        rdir = (HERE / "worker_b" / "hourly") if worker_b else (PLANS / "hourly")
        rec = {}
        try:
            mine = [f for f in rdir.glob("hourly_*.json") if f.stat().st_mtime >= t0 - 1]   # this run's receipt only
            rec = json.loads(sorted(mine, key=lambda f: f.stat().st_mtime)[-1].read_text(encoding="utf-8")) if mine else {}
            tried |= {int(r["store_id"]) for r in rec.get("rows") or [] if r.get("store_id") and not r.get("transient")}
        except Exception:  # noqa: BLE001
            pass
        if "lock" in str(rec.get("skipped", "")):
            # 2026-11-29 (Codex r1): the hourly lock was busy, so nothing was tried: no attempt is counted, and the next
            # try waits for a later :22-:40 window instead of re-sending the chunk in this one
            with log.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "pages": 0,
                                     "left": len(todo), "skipped": str(rec.get("skipped"))[:120]}) + "\n")
            while 22 <= datetime.now().minute <= 40:
                time.sleep(30)
            continue
        retries = getattr(main, "_retries", {})
        for p in part:   # never loop forever on one page: three attempts at most
            retries[p["store_id"]] = retries.get(p["store_id"], 0) + 1
            if retries[p["store_id"]] >= 3:
                tried.add(p["store_id"])
        main._retries = retries
        tf.write_text(json.dumps(sorted(tried)), encoding="utf-8")
        # pages the other worker priced show in priced_recently(); the ones it is pricing now are skipped by the check above
        newest = sorted(rdir.glob("hourly_*.json"), key=lambda f: f.stat().st_mtime)[-1]
        try:
            r = json.loads(newest.read_text(encoding="utf-8"))
            line = {"receipt": newest.name, "rc": res.returncode} | {k: r.get(k) for k in ("scope", "priced", "real_holds", "transient_holds", "skipped", "error", "refused")}
        except Exception:  # noqa: BLE001
            line = {"rc": res.returncode}
        with log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "pages": len(part), "left": len(todo) - len(part),
                                 "secs": round(time.time() - t0), **line}) + "\n")
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"done": True, "tried": len(tried)}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
