"""Parallel, persisted DHL quotes for the daily check (founder ruling 2026-12-02: cut the check's cost, keep its rule).

Measured 2026-12-02 (read-only, through the UK proxy): one SSH call costs 0.6 s, one WordPress boot 4.1 s, and every quote the site engine has
not cached (6 h) costs 4.4-6 s on the Apps Script engine, one after another inside one call. The 445 active listings need 3,104 quotes
(1,672 for the 213 mandatory ones) and only 1 of them repeats another's inputs, so sharing quotes between listings saves nothing; what saves
time is (1) asking in parallel over several SSH connections, six products per call so one boot is shared, and (2) a 24 h file of the quotes
already fetched, so a second pass the same day, or a pass that was killed part-way, never asks again.

A cached quote is keyed by every input the site sends the engine (product, destination, quantity, price, weight, dimensions, HS code), so a
cache hit is the value the engine returned for exactly those inputs and a changed weight, dimension or price misses. Only real quotes are
saved (never a "no quote" answer: it may be a passing failure). Nothing here writes to the store: the worker is read-only.
"""
from __future__ import annotations

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

CACHE_FILE = "quote_cache.json"
CACHE_TTL_S = 24 * 3600
WORKERS = 6            # parallel SSH connections to the store (each runs one quote call at a time)
BATCH_PRODUCTS = 6     # products per worker call: one WordPress boot (~4 s) is shared by all of them
SAVE_EVERY_CALLS = 10  # the cache file is rewritten this often while fetching, so a pass killed at the step timeout loses little


@dataclass(frozen=True)
class QuoteRequest:
    product_id: int
    value: Decimal                 # the goods' value ex VAT the worker sets on the in-memory product
    qtys: tuple[int, ...]
    shape: tuple[str, ...]         # weight, length, width, height, HS code: product inputs the quote depends on
    dest: tuple[str, str] | None = None   # (country, postcode); None = the UK reference postcode

    def where(self) -> str:
        return f"{self.dest[0]} {self.dest[1]}" if self.dest else "GB"

    def key(self, qty: int) -> str:
        # the price exactly as the worker sends it (a float): two prices the engine could treat differently never share a key
        return "|".join([str(self.product_id), self.where(), str(qty), repr(float(self.value)), *self.shape])


def product_shape(product: dict[str, Any]) -> tuple[str, ...]:
    dims = product.get("dimensions") or {}
    hs = next((str(m.get("value") or "") for m in product.get("meta_data") or [] if m.get("key") == "hs_code"), "")
    return (str(product.get("weight") or ""), str(dims.get("length") or ""), str(dims.get("width") or ""), str(dims.get("height") or ""), hs)


def load_cache(path: Path, now: float) -> dict[str, tuple[float, float]]:
    """key -> (quote total, fetched-at epoch seconds) for every entry younger than CACHE_TTL_S; an unreadable file is an empty cache."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, tuple[float, float]] = {}
    for key, entry in ((raw or {}).get("entries") or {}).items():
        try:
            total, at = float(entry[0]), float(entry[1])
        except (TypeError, ValueError, IndexError):
            continue
        if now - at < CACHE_TTL_S:
            out[str(key)] = (total, at)
    return out


def save_cache(path: Path, fresh: dict[str, tuple[float, float]], now: float) -> bool:
    """Merge `fresh` into the file (re-read first: another pass may have saved meanwhile) and replace it atomically. False when it cannot."""
    merged = load_cache(path, now)
    merged.update(fresh)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"v": 1, "entries": {k: [t, a] for k, (t, a) in merged.items()}}), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError:
        return False


class QuotePool:
    """DHL quotes for many (product, quantities) requests: cache first, the rest in parallel, rotation requests under a time budget."""

    def __init__(self, make_client: Callable[[], Any], path: Path, *, convert: Callable[[Any], Decimal | None], workers: int = WORKERS,
                 batch: int = BATCH_PRODUCTS, now: Callable[[], float] = time.time, clock: Callable[[], float] = time.monotonic) -> None:
        self.make_client, self.path, self.convert = make_client, path, convert
        self.workers, self.batch, self.now, self.clock = workers, batch, now, clock
        self.lock = threading.Lock()
        self.local = threading.local()
        self.clients: list[Any] = []
        self.fresh: dict[str, tuple[float, float]] = {}
        self.values: dict[str, Decimal | None] = {k: convert(t) for k, (t, _a) in load_cache(path, now()).items()}
        self.stats: dict[str, Any] = {"requested": 0, "cache_hits": 0, "fetched": 0, "calls": 0, "failed_calls": 0, "skipped_calls": 0,
                                      "workers": workers, "cache_saved": True}

    def complete(self, request: QuoteRequest) -> bool:
        return all(request.key(q) in self.values for q in request.qtys)

    def quotes(self, request: QuoteRequest) -> dict[int, Decimal | None]:
        return {q: self.values.get(request.key(q)) for q in request.qtys}

    def prefetch(self, requests: list[tuple[int, QuoteRequest]], mandatory: int, budget_s: float | None, min_rows: int) -> None:
        """Fetch what the cache lacks. `requests` are (row position, request) in priority order. Rows below `mandatory` are always fetched;
        the others only while `budget_s` has not run out, except the first `min_rows` of them (so the rotation cannot starve)."""
        pending: dict[tuple[str, str] | None, list[tuple[int, QuoteRequest, list[int]]]] = {}
        for position, request in requests:
            missing = [q for q in request.qtys if request.key(q) not in self.values]
            self.stats["requested"] += len(request.qtys)
            self.stats["cache_hits"] += len(request.qtys) - len(missing)
            if missing:
                pending.setdefault(request.dest, []).append((position, request, missing))
        batches = [(chunk[0][0], dest, chunk) for dest, items in pending.items() for chunk in
                   (items[i:i + self.batch] for i in range(0, len(items), self.batch))]
        batches.sort(key=lambda b: b[0])
        started = self.clock()
        try:
            with ThreadPoolExecutor(max_workers=self.workers) as executor:
                futures = [executor.submit(self._run, first, dest, chunk, mandatory, budget_s, min_rows, started) for first, dest, chunk in batches]
                for future in futures:
                    future.result()
        finally:
            with self.lock:
                self.stats["cache_saved"] = save_cache(self.path, self.fresh, self.now()) and self.stats["cache_saved"]

    def _client(self) -> Any:
        client = getattr(self.local, "client", None)
        if client is None:
            client = self.make_client()
            self.local.client = client
            with self.lock:
                self.clients.append(client)
        return client

    def _run(self, first: int, dest: tuple[str, str] | None, chunk: list[tuple[int, QuoteRequest, list[int]]], mandatory: int,
             budget_s: float | None, min_rows: int, started: float) -> None:
        if budget_s is not None and first >= mandatory + min_rows and self.clock() - started > budget_s:
            with self.lock:
                self.stats["skipped_calls"] += 1
            return
        jobs = {request.product_id: missing for _p, request, missing in chunk}
        values = {request.product_id: request.value for _p, request, _m in chunk}
        where = {"country": dest[0], "postcode": dest[1]} if dest else None
        client = self._client()
        answer = client.ask_batch(jobs, values, where)
        if answer is None:   # one retry: the client has reconnected
            answer = client.ask_batch(jobs, values, where)
        with self.lock:
            self.stats["calls"] += 1
            if answer is None:
                self.stats["failed_calls"] += 1   # nothing recorded: the rows stay incomplete, and a failed ask is never a "no quote"
                return
            at = self.now()
            for _position, request, missing in chunk:
                row = answer.get(str(request.product_id))
                for q in missing:
                    raw = row.get(str(q)) if isinstance(row, dict) else None
                    value = self.convert(raw)
                    self.values[request.key(q)] = value
                    self.stats["fetched"] += 1
                    if value is not None:
                        self.fresh[request.key(q)] = (float(raw), at)
            if self.stats["calls"] % SAVE_EVERY_CALLS == 0:
                self.stats["cache_saved"] = save_cache(self.path, self.fresh, at) and self.stats["cache_saved"]

    def close(self) -> None:
        for client in self.clients:
            try:
                client.close()
            except Exception:  # noqa: BLE001  # a dropped SSH link must not hide the check's own result
                pass
