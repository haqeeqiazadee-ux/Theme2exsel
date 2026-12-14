"""R44 (founder, 3 Dec 2026): "All ads must be fetching prices dynamically from the website ... They should always be the same on the ads and
the website." Engine side of that rule.

R45 (founder, 3 Dec 2026: "No prices in search ads") supersedes the "ads carry the page price" half of R44: search ad text carries no price at
all (live_price.PRICE_IN_TEXT is the definition), so it is static per group and cannot disagree with the website. What stays: every run, every
product that would advertise is checked against its LIVE store page (live_price.py) - the landing page must be readable and consistent, and
the figures it prints still feed the Meta catalogue price and the watchdog's feed comparison. An ad group whose page price cannot be read, whose page disagrees with the store record
(a stale page cache, a price write in flight), whose MOQ differs, or which is not this product's page, is not advertised: include goes
FALSE with the reason, the Ads script pauses the group, the receipt reports it. The same module applies the watchdog's hold list and
(once armed) refuses to advertise while the hourly price watchdog has not run cleanly.

The product is its UPI (founder, 12 Dec 2026): a decision with no UPI is not advertised. store_id stays the listing key (the hold list,
the ad group, the snapshot fingerprint: they belong to one page), and the SKU on the live page is only proof that the page is that listing's.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

import live_price

REST_TOLERANCE = Decimal("0.01")      # the store record's unit price vs the page's printed one: rounding only
WATCHDOG_MAX_AGE_H = 3.0              # the watchdog runs hourly; older than this it is not watching
HOLD_NAME, WATCHDOG_NAME, CANDIDATES_NAME = "price_hold.json", "price_watchdog_last.json", "price_candidates.json"
WORKERS = 3
# 9 Dec 2026 (429 fix a): the store's Exsel Shield bans a guest IP for 600 s above 240 requests a minute, and every store job shares one proxy IP,
# so a burst here also blocked the price writers. All page reads in the process now share one pacer: at most MAX_REQ_PER_MIN, whatever the workers.
MAX_REQ_PER_MIN = 150
_PACE_LOCK = threading.Lock()
_PACE_NEXT = [0.0]


def pace(per_min: int = MAX_REQ_PER_MIN, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
    """Block until this request's slot: slots are 60/per_min seconds apart across every thread."""
    gap = 60.0 / max(1, per_min)
    with _PACE_LOCK:   # held while sleeping: dispatches are at least `gap` apart, never bunched by late wake-ups
        now = clock()
        slot = max(now, _PACE_NEXT[0])
        if slot > now:
            sleep(slot - now)
        _PACE_NEXT[0] = max(slot, clock()) + gap   # from the ACTUAL release time: a late wake-up never leaves the next slot in the past


def make_fetcher() -> Callable[[str], str]:
    """Plain GET of a public product page, no cache, through whatever route the process runs on (the runner goes via the UK proxy)."""
    import requests  # noqa: PLC0415

    local = threading.local()   # one Session per worker thread: a requests.Session is not guaranteed thread-safe

    def fetch(url: str) -> str:
        if not hasattr(local, "session"):
            local.session = requests.Session()
            local.session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; EnvisionPriceCheck/1.0)", "Cache-Control": "no-cache", "Pragma": "no-cache"})
        pace()
        resp = local.session.get(url, timeout=60)
        resp.raise_for_status()
        return resp.text
    return fetch


def is_armed(folder: Path, cfg: dict) -> bool:
    """THE arming signal for the price rules, shared by the engine and the watchdog: the runner's EXECUTE_OK marker (the same file that lets the
    engine publish a go) OR price_watchdog_required in the config. Either one makes the hourly watchdog mandatory and its holds enforced."""
    return (Path(folder) / "EXECUTE_OK").is_file() or bool(cfg.get("price_watchdog_required"))


def _stop(d: dict, why: str) -> None:
    d["include"] = False
    d["reasons"].append(why)


def _dec(v: object) -> Decimal | None:
    try:
        x = Decimal(str(v))
    except InvalidOperation:
        return None
    return x if x.is_finite() else None


def page_url(url: str) -> str:
    return (url or "").split("?")[0]


def fingerprint(store_id: object, url: str, ad_text: str) -> str:
    """Identity of one advertised snapshot: the product, its page and the exact ad text (every headline and description). A watchdog receipt
    authorises snapshots, never bare ids: when the ad copy changes the old receipt no longer covers it. Since R45 the copy carries no price,
    so a price move never changes the fingerprint."""
    return hashlib.sha256("".join((str(store_id), page_url(url), ad_text)).encode("utf-8")).hexdigest()[:32]


def live_price_gate(decisions: list[dict], fetch: Callable[[str], str], workers: int = WORKERS, require_upi: bool = True) -> dict:
    """Check every decision that would advertise against its live page and set its ad figures from that page. Mutates decisions.
    require_upi=False is only for building out-of-stock catalogue rows, which advertise nothing."""
    paused: list[int] = []
    no_upi = 0
    for d in decisions:
        if require_upi and d["include"] and not str(d.get("upi") or "").strip():
            no_upi += 1
            _stop(d, "no UPI: the product's identity is not resolved")
            paused.append(d["store_id"])
    targets = [d for d in decisions if d["include"]]

    def read(d: dict) -> tuple[dict, live_price.PageFigures | None, str]:
        figs, why = live_price.read_live(page_url(d.get("url", "")), fetch)
        return d, figs, why

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(read, targets))
    counts = {"checked": len(targets), "ok": 0, "unreadable": 0, "price_differs": 0, "moq_differs": 0, "wrong_page": 0, "no_upi": no_upi}
    for d, figs, why in results:
        if figs is None:
            counts["unreadable"] += 1
            _stop(d, why)
            paused.append(d["store_id"])
            continue
        rest = _dec(d.get("price_ex"))
        if not live_price.norm(figs.sku) or not live_price.norm(d.get("sku")) or live_price.norm(figs.sku) != live_price.norm(d.get("sku")):   # identity must be proven, never assumed
            counts["wrong_page"] += 1
            _stop(d, "live page is not proven to be this product's (sku missing or differs)")
        elif rest is None or abs(rest - figs.unit_ex) > REST_TOLERANCE:
            counts["price_differs"] += 1
            _stop(d, f"live page prints GBP {figs.unit_ex} ex VAT but the store record says {d.get('price_ex')}: page and record disagree")
        elif int(d.get("moq") or 0) != figs.moq:
            counts["moq_differs"] += 1
            _stop(d, f"live page minimum order {figs.moq} differs from the store record {d.get('moq')}")
        else:
            counts["ok"] += 1
        if not d["include"]:
            paused.append(d["store_id"])
            continue
        # the ad is built from the page's own printed figures, to the penny
        d["price_ex"], d["moq"], d["order_ex"] = float(figs.unit_ex), figs.moq, float(figs.lot_ex)
        d["unit_inc"], d["lot_inc"], d["live"] = float(figs.unit_inc), float(figs.lot_inc), True
    return {**counts, "paused_ids": sorted(set(paused))[:60], "paused_n": len(set(paused))}


def write_candidates(decisions: list[dict], folder: Path, now: datetime, ad_text: Callable[[dict], str]) -> str:
    """The products this run would advertise (live-checked, before the watchdog's own set check), with the ad's whole text, so the watchdog
    validates a product BEFORE the engine is allowed to advertise it. Returns '' or the failure type (then nothing new can be validated and
    nothing new advertises)."""
    rows = [{"store_id": str(d["store_id"]), "url": page_url(d.get("url", "")), "ad_text": ad_text(d)} for d in decisions if d["include"] and d.get("live")]
    for r in rows:
        r["fp"] = fingerprint(r["store_id"], r["url"], r["ad_text"])
    doc = {"generated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "rows": rows}
    try:
        tmp = Path(folder) / (CANDIDATES_NAME + ".tmp")
        tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
        os.replace(tmp, Path(folder) / CANDIDATES_NAME)
    except OSError as exc:
        return type(exc).__name__
    return ""


def read_candidates(folder: Path, now: datetime) -> list[dict]:
    """The engine's candidate rows when the file is fresh (<= 3 h, not future-dated) and well formed, else []."""
    doc, state = _read_json(Path(folder) / CANDIDATES_NAME)
    try:
        ran = datetime.fromisoformat(str(doc["generated_utc"]).replace("Z", "+00:00"))
        age = now - ran
        rows = doc["rows"]
        ok = state == "ok" and ran.tzinfo is not None and timedelta(0) <= age <= timedelta(hours=WATCHDOG_MAX_AGE_H) and isinstance(rows, list)
        return [r for r in rows if isinstance(r, dict) and all(isinstance(r.get(k), str) and r[k].strip() for k in ("store_id", "url", "ad_text"))] if ok else []
    except (TypeError, KeyError, ValueError):
        return []


def _read_json(path: Path) -> tuple[dict | None, str]:
    """(document, state): state is 'absent', 'unreadable' or 'ok'."""
    if not path.is_file():
        return None, "absent"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "unreadable"
    return (doc, "ok") if isinstance(doc, dict) else (None, "unreadable")


def _valid_items(items: object) -> bool:
    """A hold list is a dict of non-blank string store ids to non-blank string reasons: a blank reason would read as 'no hold'."""
    return isinstance(items, dict) and all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip() for k, v in items.items())


def apply_price_holds(decisions: list[dict], path: Path) -> dict:
    """The watchdog's hold list: items whose ad, feed or Merchant figure differs from the page stay off until the watchdog clears them.
    No file = no holds; a file that cannot be read holds every advertised product (fail closed)."""
    doc, state = _read_json(path)
    if state == "absent":
        return {"state": "none", "held": 0}
    items = (doc or {}).get("items") if state == "ok" else None
    if state == "unreadable" or not _valid_items(items):
        n = 0
        for d in decisions:
            if d["include"]:
                _stop(d, "price hold list unreadable: nothing advertises until the watchdog rewrites it")
                n += 1
        return {"state": "unreadable", "held": n}
    n = 0
    for d in decisions:
        why = items.get(str(d["store_id"]))
        if why and d["include"]:
            _stop(d, f"price parity hold: {str(why)[:90]}")
            n += 1
    return {"state": "holds" if items else "none", "held": n}


def _watchdog_problem(doc: dict | None, state: str, path: Path, now: datetime) -> str:
    """'' when the watchdog receipt is current and complete, else why it is not. May raise on a malformed receipt: the caller fails closed."""
    if state != "ok":
        return f"price watchdog receipt {state}"
    ran = datetime.fromisoformat(str(doc.get("utc")).replace("Z", "+00:00"))
    if ran.tzinfo is None:
        return "price watchdog receipt has no time zone"
    age = now - ran
    if age > timedelta(hours=WATCHDOG_MAX_AGE_H) or age < timedelta(0):   # no future tolerance: a heartbeat from the future is a wrong clock
        return "price watchdog has not run in 3 h (or its clock is wrong)"
    validated = doc.get("validated_fp")
    if not isinstance(validated, list) or not all(isinstance(v, str) for v in validated):
        return "price watchdog receipt has no validated product list"
    status, held = doc.get("status"), doc.get("held")
    if status not in ("ok", "diffs") or isinstance(held, bool) or not isinstance(held, int) or held < 0:
        # source_unreadable is NOT clean: the holds that carry it could be missing, so the heartbeat itself stops advertising
        return f"price watchdog did not finish cleanly ({str(status)[:30]})"
    if (status == "diffs") != (held > 0):
        return "price watchdog receipt is inconsistent (status and held count disagree)"
    if held:
        # a receipt that reports held items must come with the hold list it describes (same run, same count, never empty): a deleted,
        # stale or half-deployed hold file would otherwise read as "no holds"
        hold, hstate = _read_json(path.parent / HOLD_NAME)
        items = (hold or {}).get("items")
        if hstate != "ok" or not _valid_items(items) or hold.get("generated_utc") != doc.get("utc") or len(items) != held:
            return "price watchdog reported held items but its hold list is missing or does not match the receipt"
    return ""


def watchdog_gate(decisions: list[dict], required: bool, path: Path, now: datetime, ad_text: Callable[[dict], str] | None = None) -> dict:
    """When required (set at arming), nothing advertises unless the hourly watchdog ran cleanly in the last 3 hours. Any malformed receipt
    (wrong types, no time zone, inconsistent counts) is an invalid receipt: it never raises and never passes."""
    if not required:
        return {"required": False}
    doc, state = _read_json(path)
    try:
        why = _watchdog_problem(doc, state, path, now)
    except Exception:  # noqa: BLE001 - any parse or type failure in the receipt fails closed
        why = "price watchdog receipt is malformed"
    n = 0
    if why:
        for d in decisions:
            if d["include"]:
                _stop(d, why)
                n += 1
        return {"required": True, "ok": False, "why": why, "paused": n, "unvalidated": 0}
    # the receipt is bound to the products it checked: a product the watchdog has not validated (new this hour) waits for the next watchdog run
    checked = set(doc["validated_fp"])
    unvalidated = 0
    for d in decisions:
        if not d["include"]:
            continue
        fp = fingerprint(d["store_id"], d.get("url", ""), ad_text(d)) if ad_text else ""
        if fp not in checked:
            _stop(d, "not yet checked by the price watchdog for this exact ad copy (it validates new or changed ads at its next hourly run)")
            unvalidated += 1
    return {"required": True, "ok": True, "why": "", "paused": 0, "unvalidated": unvalidated}
