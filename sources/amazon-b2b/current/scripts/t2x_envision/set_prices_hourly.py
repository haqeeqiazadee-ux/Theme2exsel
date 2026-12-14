"""Hourly Set Prices for the go-live list (founder 2026-11-14): "amazon reference prices, stock and Prices get updated hourly for all
these 18 products ONLY". Founder 2026-11-19: "add everything to Hourly pricing job" - the 18 listings of the hourly stock job joined,
36 products (set_prices_hourly_scope.json).

One run covers exactly the products in set_prices_hourly_scope.json:
  1. plan  - Set Prices' own algorithm (set_prices.run_plan): current ITScope best-source offers (an ITScope failure stops the run,
             nothing is written) and a live Keepa refresh of EVERY product's Amazon UK price, not only stale ones, under its own
             token cap (HOURLY_KEEPA_TOKEN_CAP; the shared lease and the 20-token floor still apply).
  2. apply - (--execute) the daily path's apply, with two hourly rules (set_prices.run_apply --keep-transient-holds):
             - each priced product's proven MOQ goes in the SAME store write as its price (moq_sync.set_prices_meta), so a buyer never
               orders below the quantity the price was built on; published stock is min(supplier stock, 10 x MOQ);
             - a hold whose every reason is a passing input failure (set_prices.TRANSIENT_HOLDS: the live Keepa refresh failed this
               run, no DHL quote, a database outage) keeps the current price ONLY when today's cheapest offer still covers the store MOQ
               and the current price still makes GBP 250 there (set_prices.keep_problem); otherwise the price is cleared, as is any
               real hold (no stock, MOQ above stock, no margin, the 10% rule).
Backup: the newest verified host backup at most BACKUP_REUSE_HOURS old is reused, else a new one is taken (live_ops).
Steps aside: while another hourly run holds the lock, and in the local hour of the 05:30 Envision-MOQ-Daily run.

  python -X utf8 scripts/t2x_envision/set_prices_hourly.py             # dry run: plan only; says what an apply would write
  python -X utf8 scripts/t2x_envision/set_prices_hourly.py --execute   # plan, backup, apply; receipt hourly_<stamp>.json
"""
from __future__ import annotations

import argparse
import json
import re
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import moq_sync  # noqa: E402
import set_prices as sp  # noqa: E402
import set_prices_keepa as spk  # noqa: E402

SCOPE = HERE / "set_prices_hourly_scope.json"
HOURLY_KEEPA_TOKEN_CAP = 200.0   # 36 products x 5 tokens (keepa_system.request_token_unit, offers=0) + room for EAN->ASIN lookups;
                                 # the 2026-11-19 dry run of the 36 spent 147 (900 tokens at start, 863 at end)
BACKUP_REUSE_HOURS = 11          # live_ops.backup_verified accepts up to 12 h; one hour of margin for the run itself
SSL_RETRY_S = 30
LOCK_STALE_S = 2 * 3600          # a lock older than this belongs to a run that died
HOURLY_LEASE_WAIT_S = 600        # controller 2026-12-02: like the lanes, wait up to 10 min for Media360Daily to release the shared Keepa lease...
LEASE_LATEST_MINUTE = 57         # ...but never past :57, so the run cannot meet the :00 Media360Daily cycle
GOOD_REFRESH_WINDOW_H = 4        # receipts older than this cannot give a refresh age under sp.LEASE_MISS_KEEP_H, so they are not read
DAILY_HOURS = (5,)               # local hour of Envision-MOQ-Daily (05:30): its check and MOQ sync own the store then


# ------------------------------------------------------------------------------------------------- pure ----

def load_scope(path: Path = SCOPE) -> list[dict[str, Any]]:
    """The hourly products; refuses an empty, duplicated or malformed list rather than pricing the wrong set."""
    rows = json.loads(path.read_text(encoding="utf-8")).get("products") or []
    eans = [str(r.get("ean13") or "") for r in rows]
    ids = [r.get("store_id") for r in rows]
    if not rows or len(set(eans)) != len(eans) or len(set(ids)) != len(ids):
        raise SystemExit("hourly scope: empty or duplicated")
    if any(len(e) != 13 or not e.isdigit() for e in eans) or any(not isinstance(i, int) for i in ids):
        raise SystemExit("hourly scope: every product needs a 13-digit ean13 and an integer store_id")
    return rows


def scope_problems(plan_rows: list[dict[str, Any]], scope: list[dict[str, Any]]) -> list[str]:
    """A plan row priced outside the scope, or a scope product the plan did not join to its store id: either refuses the apply."""
    want = {int(r["store_id"]) for r in scope}
    got = {int(r["store_id"]) for r in plan_rows if r.get("store_id")}
    out = [f"plan row {r.get('sku')} ({r.get('store_id')}) is outside the hourly scope" for r in plan_rows
           if r.get("store_id") and int(r["store_id"]) not in want]
    out += [f"scope product {sid} is missing from the plan" for sid in sorted(want - got)]
    return out


def row_summary(r: dict[str, Any]) -> dict[str, Any]:
    src = ((r.get("sources") or {}).get("amazon") or {})
    return {"sku": r.get("sku"), "store_id": r.get("store_id"), "verdict": r.get("verdict"), "reason": r.get("reason") or None,
            "transient": sp.transient_hold(r), "price_ex": r.get("price_ex"), "shelf_ex": r.get("shelf_ex"), "current_ex": r.get("current_ex"),
            "moq": r.get("moq"), "stock": r.get("stock"), "amazon_inc": r.get("amazon_inc"), "amazon_source": src.get("source"),
            "supplier": ((r.get("supplier_choice") or {}).get("chosen") or {}).get("name"), "supplier_gbp": r.get("supplier_gbp_visible")}


# ---------------------------------------------------------------------------------------------- outside ----

def http_detail(exc: BaseException) -> dict[str, Any] | None:
    """For an HTTP error: the status and the HOST that answered (never the path or query: a Keepa URL carries a key), else None."""
    response = getattr(exc, "response", None)
    status = getattr(response, "status_code", None)
    if not isinstance(status, int):
        return None
    try:
        host = urllib.parse.urlparse(str(getattr(response, "url", "") or "")).netloc.rsplit("@", 1)[-1]
    except ValueError:   # a malformed URL must never stop the receipt being written
        host = ""
    return {"status": status, "host": host}


def request_host(exc: BaseException) -> str:
    """The HOST of the request that failed (never the path or query), else ""."""
    request = getattr(exc, "request", None)
    try:
        return urllib.parse.urlparse(str(getattr(request, "url", "") or "")).netloc.rsplit("@", 1)[-1]
    except ValueError:
        return ""


def lease_wait_s(now_local: datetime) -> float:
    """How long this run waits for the Keepa lease: up to HOURLY_LEASE_WAIT_S and never past :LEASE_LATEST_MINUTE (0 at or after it: one try)."""
    latest = now_local.replace(minute=LEASE_LATEST_MINUTE, second=0, microsecond=0)
    return float(max(0.0, min(HOURLY_LEASE_WAIT_S, (latest - now_local).total_seconds())))


def last_good_refresh_ages(folder: Path, now_utc: datetime, wanted: set[int], window_h: float = GOOD_REFRESH_WINDOW_H) -> dict[int, float]:
    """{store id: hours since the hourly (or lane) run whose Amazon price for it was a LIVE Keepa refresh}, from the receipts, newest first,
    back to window_h hours (an older refresh cannot qualify, however many receipts lie in between). The age runs from the receipt's start
    stamp, which is earlier than the refresh itself, so it can only overstate: fail closed. A listing with no live refresh in the window has
    no entry (it is then cleared, as before)."""
    ages: dict[int, float] = {}
    for path in sorted((folder / "hourly").glob("hourly_*.json"), reverse=True):
        try:
            stamp = datetime.strptime(path.stem.split("_", 1)[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except (ValueError, IndexError):
            continue
        if (now_utc - stamp).total_seconds() / 3600 > window_h:
            break   # newest first: everything after this is older still
        try:
            rows = json.loads(path.read_text(encoding="utf-8")).get("rows") or []
        except (ValueError, OSError):
            continue
        for row in rows:
            sid = row.get("store_id")
            if isinstance(sid, int) and sid in wanted and sid not in ages and row.get("amazon_source") in sp.FRESH_AMAZON_SOURCES:
                ages[sid] = max(0.0, (now_utc - stamp).total_seconds() / 3600)
    return ages


MARKER_KEY = "envision_hourly_priced"   # R47-A (controller 2026-12-03): '1' on every listing in the hourly scope; the merchant feed skips marked lots
MARKER_SET, MARKER_CLEAR = "1", "0"
def hourly_scope_names() -> frozenset[str]:   # the hourly job's own scope files, read from SCOPE each time (the 48h-test freeze entry runs a trimmed copy)
    return frozenset({SCOPE.name, "hourly_scope_frozen.json"})

MARKER_STATE = "hourly_markers.json"          # the ids this job has marked: how a listing that left the scope is found and cleared
MARKER_JOURNAL = "hourly_markers_journal.jsonl"   # before value of every marker write; rollback = delete the key on these ids


def assert_marker_only(payload: dict[str, Any]) -> None:
    """The marker write sends this one meta key ('1' or '0') on a product and nothing else: no price, stock, status or other meta."""
    if set(payload) != {"update"} or not isinstance(payload["update"], list):
        raise SystemExit("refused: marker writes are batch updates only")
    for item in payload["update"]:
        meta = item.get("meta_data") if isinstance(item, dict) else None
        if (set(item) != {"id", "meta_data"} or not isinstance(meta, list) or len(meta) != 1 or set(meta[0]) != {"key", "value"}
                or meta[0]["key"] != MARKER_KEY or meta[0]["value"] not in (MARKER_SET, MARKER_CLEAR)):
            raise SystemExit(f"refused: a marker write holds only {MARKER_KEY} = '1' or '0'")


def _marker_values(session: Any, api: str, ids: list[int]) -> dict[int, str | None]:
    """{store id: marker value, None when the product has no such meta}."""
    out: dict[int, str | None] = {}
    for start in range(0, len(ids), moq_sync.BATCH_CAP):
        chunk = ids[start:start + moq_sync.BATCH_CAP]
        resp = session.get(f"{api}/products", params={"include": ",".join(str(i) for i in chunk), "per_page": moq_sync.BATCH_CAP,
                                                      "status": "any", "_fields": "id,meta_data"}, timeout=120)
        resp.raise_for_status()
        for product in resp.json():
            meta = {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}
            out[int(product["id"])] = None if MARKER_KEY not in meta else str(meta[MARKER_KEY])
    return out


MARKED_ACTIONS = ("set", "present", "clear_pending")   # a journal line after which the marker may be on the store


def _journal_marked(journal_path: Path) -> set[int]:
    """Replay of the journal: the ids whose last action leaves the marker possibly on. The journal is COMPLETE by construction: every marker is
    either written by this job (journaled before the write) or found already on the store and journaled as 'present' at the next reconcile."""
    last: dict[int, str] = {}
    if journal_path.exists():
        for line in journal_path.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
                last[int(entry["id"])] = str(entry["action"])
            except (ValueError, KeyError, TypeError):
                continue   # a torn last line: the entries before it still count
    return {i for i, action in last.items() if action in MARKED_ACTIONS}


def _marked_before(state_path: Path, journal_path: Path) -> set[int]:
    """The ids this job has marked: the state file united with a replay of the journal (the last action per id is 'set'). The journal is
    appended before every write, so a lost or half-written state file never hides a marker; a state file that exists but cannot be read, with
    no journal to recover from, stops the run (fail closed) rather than being taken as 'nothing was marked'."""
    ids: set[int] = set()
    unreadable = False
    if state_path.exists():
        try:
            ids |= {int(i) for i in json.loads(state_path.read_text(encoding="utf-8")).get("ids", [])}
        except (OSError, ValueError, TypeError, AttributeError):
            unreadable = True
    if unreadable and not journal_path.exists():
        raise SystemExit("hourly markers: the state file is unreadable and there is no journal to recover from")
    return ids | _journal_marked(journal_path)


def _left_times(state_path: Path) -> dict[int, str]:
    """When each listing was first seen outside the scope (UTC text), from the state file; unreadable or absent = none known."""
    try:
        return {int(i): str(t) for i, t in (json.loads(state_path.read_text(encoding="utf-8")).get("left") or {}).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _marked_times(journal_path: Path) -> dict[int, str]:
    """When each id was last marked on (journal action "set"; "present" only says it was found on, not when it was marked): the time from which a receipt counts as written for the marked run."""
    out: dict[int, str] = {}
    if journal_path.exists():
        for line in journal_path.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
                if entry["action"] == "set":
                    out[int(entry["id"])] = str(entry["utc"])
            except (ValueError, KeyError, TypeError):
                continue
    return out


_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _valid_stamp(text: str) -> bool:
    if not _STAMP.match(text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def _receipt_ok(receipt: dict[str, Any], name: str) -> bool:
    """A receipt that may prove anything: a well-formed UTC stamp, nothing refused, no read-back failure; a check receipt must be an executed pass with no receipt problem."""
    if receipt.get("refused") or receipt.get("read_back_failures") or not _valid_stamp(str(receipt.get("utc") or "")):
        return False
    if name.startswith("check_receipt_"):
        return receipt.get("pass") == "execute" and not receipt.get("receipt_problems")
    return True


def _file_stamp(name: str) -> str:
    m = re.search(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z", name)
    return "{}-{}-{}T{}:{}:{}Z".format(*m.groups()) if m else ""


def _row_fresh(row: dict[str, Any]) -> bool:
    """A priced row with price, MOQ and stock all present, or an explicit hold."""
    verdict = row.get("verdict")
    return all(row.get(k) not in (None, "") for k in ("shelf_ex", "moq", "stock")) if verdict == "price" else verdict == "hold"


def _successor_scan(out_dir: Path, ids: list[int], left: dict[int, str], marked: dict[int, str] | None = None) -> tuple[set[int], list[str]]:
    """(proven ids, alerts). Proof = the id's LATEST receipt row, from a SUCCESSOR lane, is valid and fresh and newer than the id's baseline.
    - Successor lane: a daily/weekly lane apply receipt (it carries `lane`, the scope file it priced, which is not the hourly job's own scope) or a
      set_prices_check receipt. The hourly job's own apply receipts (lane in hourly_scope_names(), or an old receipt with no lane tag) never prove
      anything: an id the hourly job itself stopped pricing (shrunk scope, the 48h freeze) stays held. Untagged receipts from before this change
      therefore prove nothing; the next tagged lane run clears the id.
    - Baseline: the time the id was last marked on (a lane marks its own products, prices them, and is seen outside its scope only afterwards, so
      that lane's own receipt counts), else the first-seen-outside time. No baseline = no proof.
    - The hourly job's own write also moves the baseline: a successor receipt must be newer than the latest own write of the id.
    - Latest receipt wins, valid or not: a newer invalid row (failed read-back, refused, malformed stamp, unexecuted check, incomplete) blocks the id.
      A receipt file that cannot be read, or whose rows are not a list, blocks the ids it may hold from that receipt's own time on; a later valid
      receipt row for the id supersedes it. One with no usable time blocks until it is removed. Each such file is returned as an alert."""
    marked = marked or {}
    base = {i: marked.get(i) or left.get(i) for i in ids}
    base = {i: t for i, t in base.items() if t}
    last: dict[int, tuple[str, bool, dict[str, Any]]] = {}
    block_at: dict[int, str] = {}   # id -> time of the newest receipt that could not be read for it
    own_write: dict[int, str] = {}   # id -> time of the hourly job's own latest write
    alerts: list[str] = []
    forever = "9999-12-31T23:59:59Z"

    def block(stamp: str, who: Any = None) -> None:
        for i in (base if who is None else who):
            block_at[i] = max(block_at.get(i, ""), stamp)

    for path in sorted(list(out_dir.glob("apply_receipt_*.json")) + list(out_dir.glob("check_receipt_*.json"))):
        try:
            receipt = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(receipt, dict):
                raise ValueError("not an object")
        except (OSError, ValueError):
            alerts.append(f"{path.name}: unreadable receipt")
            block(_file_stamp(path.name) or forever)   # it may hold any id: from its own time on, every id waits for a newer valid receipt
            continue
        stamped = _valid_stamp(str(receipt.get("utc") or ""))
        when = str(receipt.get("utc")) if stamped else (_file_stamp(path.name) or forever)   # the receipt's own time, for blocking
        failed = receipt.get("read_back_failures")
        if failed:   # a failed read-back lists the ids that did not stick, and real failed receipts carry rows=[] (set_prices.run_apply)
            failed_ids = set()
            for item in failed if isinstance(failed, list) else [None]:
                raw = item.get("store_id", item.get("id")) if isinstance(item, dict) else item
                try:
                    failed_ids.add(int(raw))
                except (TypeError, ValueError):
                    failed_ids = set(base)   # an entry that names no id: it may be any
                    break
            alerts.append(f"{path.name}: read-back failures")
            block(when, failed_ids & set(base))
        lane = receipt.get("lane")
        if not stamped:
            alerts.append(f"{path.name}: receipt time malformed")
        if path.name.startswith("apply_receipt_") and (not lane or lane in hourly_scope_names()):
            for row in receipt.get("rows") if isinstance(receipt.get("rows"), list) else []:   # the hourly job's own write: not proof, and the id needs a successor newer than it
                try:
                    sid = int(row.get("store_id"))
                except (TypeError, ValueError, AttributeError):
                    continue
                if sid in base:
                    own_write[sid] = max(own_write.get(sid, ""), when)
            continue
        valid = _receipt_ok(receipt, path.name)
        if stamped and not valid:
            alerts.append(f"{path.name}: invalid receipt (refused, failed read-back or check problems)")
        utc = str(receipt.get("utc") or "") if valid else (_file_stamp(path.name) or forever)
        rows = receipt.get("rows")
        if rows is None and receipt.get("refused"):
            rows = []   # a refused run did no work and lists no rows
        if not isinstance(rows, list):   # missing, null, or any scalar/object (0, false, {}): malformed, may hold any id
            alerts.append(f"{path.name}: rows are not a list")
            valid, rows = False, []
            block(utc)
        for row in rows:
            try:
                sid = int(row.get("store_id"))
            except (TypeError, ValueError, AttributeError):
                continue
            if sid in base and (sid not in last or utc > last[sid][0]):
                last[sid] = (utc, valid, row)
            elif sid in base and utc == last[sid][0]:   # same second: fail closed, the id is proven only if every row at that time is
                last[sid] = (utc, valid and last[sid][1] and _row_fresh(row) and _row_fresh(last[sid][2]), row)
    proven: set[int] = set()
    unusable = 0
    for sid, (utc, valid, row) in last.items():
        if not (valid and _row_fresh(row)):
            unusable += 1
        elif _valid_stamp(utc) and utc > max(base[sid], own_write.get(sid, "")) and utc > block_at.get(sid, ""):
            proven.add(sid)
    behind = [i for i in base if own_write.get(i) and (i not in last or last[i][0] <= own_write[i])]
    if behind:
        alerts.append(f"{len(behind)} ids: the hourly job's own write is newer than any successor receipt")
    if unusable:
        alerts.append(f"{unusable} ids: latest receipt row is invalid or incomplete")
    return proven, alerts


def successor_proof(out_dir: Path, ids: list[int], left: dict[int, str], marked: dict[int, str] | None = None) -> set[int]:
    """The ids proven by a successor lane's latest receipt (see _successor_scan)."""
    return _successor_scan(out_dir, ids, left, marked)[0]


def reconcile_markers(execute: bool, scope_ids: list[int], out_dir: Path, session_fn: Callable[[], tuple[Any, str]] | None = None) -> dict[str, Any]:
    """One reconcile at the start of each run so the scope file and the markers agree: every in-scope listing carries '1' (set whether or not it is
    priced right now, and BEFORE its first hourly price write), every listing this job marked earlier that is no longer in the scope is
    cleared to '0'. Each write is journaled (before value) first, then read back; a listing whose marker did not stick is returned in `failed`
    (the run leaves it unpriced). A dry run reads and reports, writes nothing. A store read or write error raises: nothing is priced."""
    session, api = (session_fn or moq_sync.woo)()
    state_path, journal_path = out_dir / MARKER_STATE, out_dir / MARKER_JOURNAL
    marked_before = _marked_before(state_path, journal_path)
    stray = sorted(marked_before - set(scope_ids))
    now_text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    left = {i: t for i, t in _left_times(state_path).items() if i in stray}
    for i in stray:
        left.setdefault(i, now_text)   # first seen outside the scope: a successor receipt must be newer than this
    proven, alerts = _successor_scan(out_dir, stray, left, _marked_times(journal_path))
    held = [i for i in stray if i not in proven]   # PR-4: stays marked (and out of the feed) until a successor lane has proven fresh price/stock/MOQ
    current = _marker_values(session, api, sorted(set(scope_ids) | set(stray)))
    to_set = [i for i in scope_ids if current.get(i) != MARKER_SET]
    to_clear = [i for i in stray if i in proven and current.get(i) not in (None, MARKER_CLEAR)]
    report: dict[str, Any] = {"in_scope": len(scope_ids), "set": to_set, "cleared": to_clear, "mismatches_fixed": len(to_set) + len(to_clear),
                              "failed": [], "failed_clears": [], "held_for_successor": held, "receipt_alerts": alerts[:20], "dry_run": not execute}
    if not execute:
        return report
    unjournaled = sorted(i for i, value in current.items() if value == MARKER_SET and i not in _journal_marked(journal_path))
    if unjournaled:   # a marker that is on but was never journaled (it needed no write): journal it, so the journal alone can always rebuild the set
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp0 = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with journal_path.open("a", encoding="utf-8") as journal:
            for i in unjournaled:
                journal.write(json.dumps({"utc": stamp0, "id": i, "action": "present", "before": MARKER_SET, "after": MARKER_SET}) + chr(10))
    updates = [{"id": i, "meta_data": [{"key": MARKER_KEY, "value": MARKER_SET}]} for i in to_set]         + [{"id": i, "meta_data": [{"key": MARKER_KEY, "value": MARKER_CLEAR}]} for i in to_clear]
    if updates:
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with journal_path.open("a", encoding="utf-8") as journal:   # journal first: the rollback never depends on the write having worked
            for u in updates:
                journal.write(json.dumps({"utc": stamp, "id": u["id"], "action": "set" if u["meta_data"][0]["value"] == MARKER_SET else "clear_pending",
                                          "before": current.get(u["id"]), "after": u["meta_data"][0]["value"]}) + "\n")
        for start in range(0, len(updates), moq_sync.BATCH_CAP):
            chunk = updates[start:start + moq_sync.BATCH_CAP]
            payload = {"update": chunk}
            assert_marker_only(payload)
            session.post(f"{api}/products/batch", json=payload, timeout=180).raise_for_status()
        after = _marker_values(session, api, sorted({u["id"] for u in updates}))
        lost = [u["id"] for u in updates if after.get(u["id"]) != u["meta_data"][0]["value"]]
        report["failed"] = [i for i in lost if i in scope_ids]          # an in-scope listing whose marker did not stick: left unpriced this run
        report["failed_clears"] = [i for i in lost if i not in scope_ids]   # a listing that left the scope and kept its '1': retried next run
        confirmed = [u["id"] for u in updates if u["meta_data"][0]["value"] == MARKER_CLEAR and u["id"] not in lost]
        if confirmed:   # only a clear read back as done is journaled as cleared; until then the journal still says the marker may be there
            with journal_path.open("a", encoding="utf-8") as journal:
                for i in confirmed:
                    journal.write(json.dumps({"utc": stamp, "id": i, "action": "clear", "before": current.get(i), "after": after.get(i)}) + chr(10))
    still = {i for i in scope_ids if i not in report["failed"]} | set(report["failed_clears"]) | set(held)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"ids": sorted(still), "left": {str(i): left[i] for i in held + report["failed_clears"] if i in left}}), encoding="utf-8")
    os.replace(tmp, state_path)
    return report


class RunLock:
    """One hourly run at a time: an exclusively created lock file; one older than LOCK_STALE_S is taken over."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __enter__(self) -> "RunLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()} {time.time():.0f}".encode())
                os.close(fd)
                return self
            except FileExistsError:
                if time.time() - self.path.stat().st_mtime < LOCK_STALE_S:
                    raise
                self.path.unlink(missing_ok=True)
        raise FileExistsError(str(self.path))

    def __exit__(self, *exc: Any) -> None:
        self.path.unlink(missing_ok=True)


def ensure_backup(live_ops: Any) -> dict[str, Any]:
    """The newest backup on the host that verifies within BACKUP_REUSE_HOURS, else a new one."""
    client = live_ops.live_theme_sync.client()
    try:
        _code, text = live_ops.ssh_text(client, f"ls -1 ~/{live_ops.BACKUPS} 2>/dev/null | grep -E '^[0-9]{{8}}T[0-9]{{6}}Z$' | sort | tail -3")
        for stamp in reversed(text.split()):
            if live_ops.backup_verified(client, stamp, BACKUP_REUSE_HOURS):
                return {"stamp": stamp, "reused": True}
        got = live_ops.take_backup(client)
        return {"stamp": got["stamp"] if got.get("verdict") == "PASS" else None, "reused": False, "verdict": got.get("verdict")}
    finally:
        client.close()


def write_run_status(out_dir: Path, receipt: dict[str, Any], scope_path: Path) -> str:
    """One line per scope, overwritten by every executed run, for the Master Controller sweep: warn when the run priced no row (every row
    held, a refusal or an error). Added after 2026-12-09, when three days of fully held runs went unseen. Returns the state."""
    applied = receipt.get("apply") or {}
    # only what the apply reports counts: a plan's priceable rows are not prices until written
    priced = 0 if receipt.get("refused") else int(applied.get("priced") or 0)
    state = "warn" if priced == 0 else "ok"
    error = receipt.get("error") or (receipt.get("refused") or [None])[0]
    line = {"utc": receipt.get("utc"), "state": state, "scope_file": Path(scope_path).name, "rows": len(receipt.get("rows") or []),
            "priced": priced, "transient_holds": receipt.get("transient_holds"), "real_holds": receipt.get("real_holds"),
            "error": str(error)[:120] if error else None}
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"pricing_status_{Path(scope_path).stem}.json").write_text(json.dumps(line, default=str) + "\n", encoding="utf-8", newline="\n")
    except OSError:
        receipt["status_file_failed"] = True
    return state


def run(execute: bool, *, scope_path: Path = SCOPE, now: Callable[[], datetime] = lambda: datetime.now().astimezone(),
        plan_fn: Callable[[argparse.Namespace], dict[str, Any]] | None = None,
        apply_fn: Callable[[argparse.Namespace], tuple[dict[str, Any], int]] | None = None,
        backup_fn: Callable[[], dict[str, Any]] | None = None,
        out_dir: Path | None = None,
        markers_fn: Callable[[bool, list[int], Path], dict[str, Any]] | None = None) -> tuple[dict[str, Any], int]:
    try:
        sp.get_factor("real_price_factor_eu")
    except sp.PrivateFactorsError as exc:
        failed_receipt = {"step": "set_prices_hourly", "error": str(exc)}
        if execute:
            write_run_status(out_dir or sp.OUT, failed_receipt | {"utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")}, scope_path)
        return failed_receipt, 2
    out_dir = out_dir or sp.OUT
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    receipt: dict[str, Any] = {"step": "set_prices_hourly", "mode": "execute" if execute else "dry_run", "utc": stamp}

    def finish(code: int) -> tuple[dict[str, Any], int]:
        import supplier_api_offers  # noqa: PLC0415

        if supplier_api_offers.LAST_RUN:   # ITScope calls this run made and saved, and where the month stands
            receipt.setdefault("itscope", dict(supplier_api_offers.LAST_RUN))
        if execute and not receipt.get("skipped") and write_run_status(out_dir, receipt, scope_path) == "warn":
            code = code or 2   # a run that priced nothing never exits 0
        folder = out_dir / "hourly"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"hourly_{stamp}.json").write_text(json.dumps(receipt, indent=1, default=str), encoding="utf-8")
        return receipt, code

    scope = load_scope(scope_path)
    receipt["scope"] = len(scope)
    receipt["scope_file"] = Path(scope_path).name
    if now().hour in DAILY_HOURS:
        receipt["skipped"] = "daily window: Envision-MOQ-Daily runs at 05:30"
        return finish(0)
    try:
        lock = RunLock(out_dir / "hourly.lock").__enter__()
    except FileExistsError:
        receipt["skipped"] = "another hourly run holds the lock"
        return finish(0)
    try:
        try:
            return _run_locked(execute, scope, receipt, finish, plan_fn, apply_fn, backup_fn, now, out_dir, markers_fn)
        except Exception as exc:  # noqa: BLE001 - one retry for a TLS drop, only while nothing has been backed up or applied
            if type(exc).__name__ != "SSLError" or "backup" in receipt:
                raise
            receipt["ssl_retry"] = {"host": request_host(exc)}
            time.sleep(SSL_RETRY_S)
            return _run_locked(execute, scope, receipt, finish, plan_fn, apply_fn, backup_fn, now, out_dir, markers_fn)
    except SystemExit as stop:   # e.g. an ITScope failure in the sources: nothing was written
        receipt["error"] = str(stop)
        return finish(2)
    except Exception as exc:  # noqa: BLE001 - the type only: a message may carry a key or a URL
        receipt["error"] = type(exc).__name__
        if request_host(exc):
            receipt["error_host"] = request_host(exc)
        detail = http_detail(exc)
        if detail:
            receipt["error_http"] = detail
        return finish(1)
    finally:
        lock.__exit__(None, None, None)


def _run_locked(execute: bool, scope: list[dict[str, Any]], receipt: dict[str, Any], finish: Callable[[int], tuple[dict[str, Any], int]],
                plan_fn: Any, apply_fn: Any, backup_fn: Any, now: Callable[[], datetime] = lambda: datetime.now().astimezone(),
                out_dir: Path | None = None, markers_fn: Any = None) -> tuple[dict[str, Any], int]:
    # R47-A: the marker reconcile runs first, so a listing entering the scope is marked BEFORE its first hourly price write. Production (no injected
    # planner) always reconciles; a test that injects its own planner reconciles only when it passes markers_fn.
    markers_fn = markers_fn if markers_fn is not None else (reconcile_markers if plan_fn is None else None)
    if markers_fn is not None:
        receipt["markers"] = markers = markers_fn(execute, [int(r["store_id"]) for r in scope], out_dir or sp.OUT)
        failed = {int(i) for i in markers.get("failed") or []}
        if failed:   # a marker that did not stick fails the run for that listing: it is not priced unmarked
            receipt["marker_unpriced"] = sorted(failed)
            scope = [r for r in scope if int(r["store_id"]) not in failed]
            if not scope:
                receipt["refused"] = ["no listing could be marked"]
                return finish(2)
    plan_fn = plan_fn or sp.run_plan
    old_wait, spk.LEASE_TIMEOUT_S = spk.LEASE_TIMEOUT_S, lease_wait_s(now())   # shared_keepa_lease() reads it when the refresh asks for the lease
    receipt["lease_wait_s"] = spk.LEASE_TIMEOUT_S
    try:
        planned = plan_fn(argparse.Namespace(feed=None, sku=None, ean=None, products=[{"ean13": r["ean13"], "sku": r["sku"]} for r in scope],
                                             refresh_amazon=True, refresh_all=True, refresh_cap=HOURLY_KEEPA_TOKEN_CAP))
    finally:
        spk.LEASE_TIMEOUT_S = old_wait
    plan = json.loads(Path(planned["plan"]).read_text(encoding="utf-8"))
    rows = plan.get("rows", [])
    receipt |= {"plan": planned["plan"], "amazon_refresh": plan.get("amazon_refresh"), "rows": [row_summary(r) for r in rows],
                "priced": sum(r.get("verdict") == "price" for r in rows), "transient_holds": sum(sp.transient_hold(r) for r in rows),
                "real_holds": sum(r.get("verdict") != "price" and not sp.transient_hold(r) for r in rows)}
    problems = scope_problems(rows, scope)
    if problems:
        receipt["refused"] = problems
        return finish(2)
    lease = str((plan.get("amazon_refresh") or {}).get("lease") or "")
    ages: dict[int, float] = {}
    if lease.startswith("not acquired"):   # Media360Daily kept the Keepa lease for the whole wait: a passing input failure, not a verdict
        ages = last_good_refresh_ages(out_dir or sp.OUT, datetime.now(timezone.utc), {int(r["store_id"]) for r in rows if r.get("store_id")})
        receipt["lease_miss"] = {"lease": lease[:80], "waited_s": receipt["lease_wait_s"], "ages_known": len(ages)}
    if not execute:
        return finish(0)
    if rows and not receipt["priced"]:
        # Fail closed (Master Controller ruling 2026-12-12): rows exist and none can be priced, which is what a broken input looks like.
        # Nothing is applied, so every listing keeps the price it has; the status file says warn and the run exits non-zero.
        receipt["refused"] = ["no row could be priced; no price was written or emptied"]
        alert = {"utc": receipt["utc"], "alert": "PRICING_ZERO", "scope_file": receipt.get("scope_file"), "rows": len(rows),
                 "transient_holds": receipt["transient_holds"], "real_holds": receipt["real_holds"]}
        receipt["alert"] = alert
        (out_dir or sp.OUT).mkdir(parents=True, exist_ok=True)
        with ((out_dir or sp.OUT) / "pricing_alerts.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(alert) + "\n")
        return finish(2)
    def live_ops() -> Any:   # imported only when a real outside step runs (paramiko); the fakes in the tests never need it
        import live_ops as module  # noqa: PLC0415

        return module

    backup = (backup_fn or (lambda: ensure_backup(live_ops())))()
    receipt["backup"] = backup
    if not backup.get("stamp"):
        receipt["refused"] = ["no verified backup"]
        return finish(2)
    applied, code = (apply_fn or sp.run_apply)(argparse.Namespace(plan=planned["plan"], stamp=backup["stamp"], keep_transient_holds=True,
                                                                   lease_miss_ages=ages, lane=receipt.get("scope_file")))
    receipt["apply"] = {k: v for k, v in applied.items() if k != "rows"}
    kept_ages = {int(k["store_id"]): k["lease_miss_kept_age_h"] for k in applied.get("kept_current") or [] if k.get("lease_miss_kept_age_h") is not None}
    if kept_ages:   # the receipt row says so, with the age of the last good refresh the kept price rests on
        for row in receipt["rows"]:
            if row.get("store_id") in kept_ages:
                row["lease_miss_kept"] = kept_ages[row["store_id"]]
        receipt["lease_miss"]["kept"] = len(kept_ages)
    if applied.get("refused"):
        receipt["refused"] = ["apply refused; nothing written"]
        return finish(2)
    # price, MOQ and stock went out together per product; a later step (sheet, Supabase, purge) failing is reported by the apply code
    return finish(1 if applied.get("read_back_failures") or code else 0)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)
    try:
        sp.get_factor("real_price_factor_eu")
        moq_sync.moq_load_env()
        receipt, code = run(args.execute)
    except sp.PrivateFactorsError as exc:
        receipt, code = {"step": "set_prices_hourly", "error": str(exc)}, 2
    except SystemExit as stop:
        receipt, code = {"step": "set_prices_hourly", "error": str(stop)}, 2
    except Exception as exc:  # noqa: BLE001 - the key never reaches a message: only the type is kept
        receipt, code = {"step": "set_prices_hourly", "error": type(exc).__name__}, 1
    print(json.dumps({k: v for k, v in receipt.items() if k != "rows"}, default=str)[:2000])
    return code


if __name__ == "__main__":
    raise SystemExit(main())
