"""Shared ITScope offer cache and monthly call budget for the pricers (founder ruling 2026-12-02, via the Master Controller).

Why: ITScope's own counter showed 1,860 of 5,000 calls in 30 days, but Envision-Hourly-Pricing, the T0T2 lane tasks and the daily check
each fetched the same ~40 listings again every run (50-57 runs a day), a pace of ~6,600-7,500 calls a month. Offers change slowly inside an hour.

What: every ITScope answer a run fetches (per EAN, and per keyword search) is kept for 55 minutes in one file beside the receipts, shared
by every process that prices from this checkout. A cached answer is used only for a decision made inside its 55 minutes (the hourly
cadence already allows prices and stock that old), is slimmed to exactly the fields the gates read, and is turned into offers with the
CURRENT time, so the age gates still judge the supplier timestamps against now. A missing, corrupt or expired entry means a live call.
A monthly counter (calendar month, UTC) stops live calls at MONTH_CAP: every call is RESERVED in the shared usage file, under the file lock,
before it is made, so concurrent runs can never pass the cap together. The caller then fails the way an ITScope outage does ("refused:
offers unavailable"), which writes nothing and leaves every live price as it is. If the reservation cannot be made (lock stuck, usage file
unreadable) the call is not made either: failing closed costs one hour's repricing, exceeding the plan costs money.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

CACHE_FILE = "itscope_offer_cache.json"
USAGE_FILE = "itscope_usage.json"
TTL_S = 55 * 60
MONTH_CAP = 4500          # the plan includes 5,000 calls; stop here so the plan is never exceeded
LOCK_WAIT_S = 10.0
LOCK_STALE_S = 60.0

PRODUCT_FIELDS = ("ean", "manufacturerSKU", "manufacturerName")
ITEM_FIELDS = ("supplierId", "supplierName", "conditionId", "price", "currencyCode", "stock", "externalStock", "lastStockUpdate",
               "priceLastUpdate", "stockStatusText")


class BudgetExhausted(RuntimeError):
    """The month's ITScope call budget is spent: no live call is made."""


def slim_product(product: dict[str, Any]) -> dict[str, Any]:
    """The fields the pricer reads from an ITScope product (offers, gates, keyword candidates); nothing else is cached."""
    out = {k: product.get(k) for k in PRODUCT_FIELDS if k in product}
    out["supplierItems"] = [{k: item.get(k) for k in ITEM_FIELDS if k in item} for item in product.get("supplierItems") or []]
    return out


def month_of(epoch: float) -> str:
    return time.strftime("%Y-%m", time.gmtime(epoch))


def read_json(path: Path) -> dict[str, Any]:
    """The file's object; a missing, unreadable or malformed file is an empty one (the caller then makes live calls)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_entries(path: Path) -> dict[str, Any]:
    entries = read_json(path).get("entries")
    return entries if isinstance(entries, dict) else {}


def read_usage(path: Path) -> dict[str, Any] | None:
    """The month's usage; {} when the file does not exist yet, None when it exists but cannot be trusted (the budget then fails closed)."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        int(data.get("calls", 0))
        return data
    except (OSError, ValueError, TypeError, AttributeError):
        return None


class _FileLock:
    """A short exclusive-created lock file around a read-merge-write of a shared file; one older than LOCK_STALE_S is taken over."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __enter__(self) -> "_FileLock":
        deadline = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE_S:
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    continue
                if time.monotonic() > deadline:
                    raise TimeoutError(str(self.path))
                time.sleep(0.05)

    def __exit__(self, *exc: Any) -> None:
        self.path.unlink(missing_ok=True)


class Ledger:
    """One run's view of the shared cache and the month's call counter. Not thread-safe by itself except for the counters (one lock)."""

    def __init__(self, folder: Path, now: Callable[[], float] = time.time, cap: int = MONTH_CAP, ttl_s: float = TTL_S) -> None:
        self.folder, self.now, self.cap, self.ttl_s = folder, now, cap, ttl_s
        self.lock = threading.Lock()
        self.month = month_of(now())
        self.entries: dict[str, dict[str, Any]] = {k: v for k, v in read_entries(folder / CACHE_FILE).items() if self._fresh(v)}
        self.fresh: dict[str, dict[str, Any]] = {}
        usage = read_usage(folder / USAGE_FILE) or {}
        self.month_calls = int(usage.get("calls", 0)) if usage.get("month") == self.month else 0
        self.calls = 0
        self.saved = 0
        self.flushed = False

    def _fresh(self, entry: Any) -> bool:
        """A well-formed entry (a list of objects fetched under TTL_S ago); anything else is a miss, never an error."""
        try:
            products = entry.get("products")
            return (isinstance(products, list) and all(isinstance(p, dict) for p in products)
                    and 0 <= self.now() - float(entry["at"]) < self.ttl_s)
        except (AttributeError, TypeError, ValueError, KeyError):
            return False

    def get(self, key: str) -> list[dict[str, Any]] | None:
        """The cached answer for `key` (a list of slim products, possibly empty = ITScope has none), or None: make a live call."""
        entry = self.entries.get(key)
        if entry is None or not self._fresh(entry):
            return None
        with self.lock:
            self.saved += 1
        return entry["products"]

    def put(self, key: str, products: list[dict[str, Any]], with_items: bool = True) -> None:
        """Keep the answer for `key`; with_items=False keeps only the identity fields (a keyword search's candidates carry no offers)."""
        entry = {"at": self.now(), "products": [slim_product(p) if with_items else {k: p.get(k) for k in PRODUCT_FIELDS if k in p} for p in products]}
        with self.lock:
            self.entries[key] = entry
            self.fresh[key] = entry

    def before_call(self) -> None:
        """Reserve one live call in the shared usage file (under its lock) or raise BudgetExhausted: this month's calls, all processes, are at
        the cap, or the reservation could not be made. Called before every HTTP attempt, so a retry counts too."""
        path = self.folder / USAGE_FILE
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            with _FileLock(self.folder / "itscope_cache.lock"):
                usage = read_usage(path)
                if usage is None:
                    raise BudgetExhausted("ITScope usage file unreadable: no call is made")
                now = self.now()
                month = month_of(now)
                same = usage.get("month") == month
                calls = int(usage.get("calls", 0)) if same else 0
                if calls >= self.cap:
                    raise BudgetExhausted(f"ITScope monthly call budget reached ({self.cap})")
                days = dict(usage.get("by_day") or {}) if same else {}
                today = time.strftime("%Y-%m-%d", time.gmtime(now))
                day = dict(days.get(today) or {})
                days[today] = {"calls": int(day.get("calls", 0)) + 1, "saved": int(day.get("saved", 0))}
                self._write(path, {"v": 1, "month": month, "calls": calls + 1, "saved": int(usage.get("saved", 0)) if same else 0, "by_day": days})
        except (OSError, TimeoutError, ValueError, TypeError) as exc:
            raise BudgetExhausted(f"ITScope call budget could not be reserved ({type(exc).__name__})") from exc
        with self.lock:
            self.calls += 1
            self.month_calls = calls + 1

    def snapshot(self) -> dict[str, Any]:
        """For the receipt: what this run did and where the month stands (as of this run's last reservation)."""
        return {"calls_made": self.calls, "calls_saved": self.saved, "month": self.month,
                "month_calls": self.month_calls, "month_cap": self.cap}

    def flush(self) -> bool:
        """Merge this run's fresh answers and saved-call count into the shared files (re-read first: other runs saved meanwhile). The
        calls themselves were counted when they were reserved. False if the save failed (the next run just makes more live calls)."""
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            with _FileLock(self.folder / "itscope_cache.lock"):
                now = self.now()
                merged = {k: v for k, v in read_entries(self.folder / CACHE_FILE).items() if self._fresh(v)}
                merged.update(self.fresh)
                self._write(self.folder / CACHE_FILE, {"v": 1, "entries": merged})
                usage = read_usage(self.folder / USAGE_FILE)
                if usage is not None and self.saved:
                    month = month_of(now)
                    same = usage.get("month") == month
                    days = dict(usage.get("by_day") or {}) if same else {}
                    today = time.strftime("%Y-%m-%d", time.gmtime(now))
                    day = dict(days.get(today) or {})
                    days[today] = {"calls": int(day.get("calls", 0)), "saved": int(day.get("saved", 0)) + self.saved}
                    self._write(self.folder / USAGE_FILE, {"v": 1, "month": month, "calls": int(usage.get("calls", 0)) if same else 0,
                                                           "saved": (int(usage.get("saved", 0)) if same else 0) + self.saved, "by_day": days})
            self.flushed = True
            return True
        except (OSError, TimeoutError, ValueError, TypeError):
            return False

    @staticmethod
    def _write(path: Path, data: dict[str, Any]) -> None:
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, path)
