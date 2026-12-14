"""Shield 429 fix (9 Dec 2026): the ads price check is paced, and the price writers retry a 429 once, capped, fail-closed."""
from __future__ import annotations

import http.server
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision" / "launch48h" / "dynamic"))
import moq_sync  # noqa: E402
import price_gate  # noqa: E402


# ---- price_gate pacer -------------------------------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def fresh_pacer():
    price_gate._PACE_NEXT[0] = 0.0
    yield
    price_gate._PACE_NEXT[0] = 0.0


def test_pacing_stays_well_under_the_shield_limit():
    assert price_gate.WORKERS <= 3
    assert price_gate.MAX_REQ_PER_MIN <= 150 < 240   # the store bans a guest IP above 240 requests a minute


def test_pacer_spaces_dispatches_even_when_every_wake_is_late():
    now = [0.0]
    released = []

    def sleep(seconds):
        now[0] += seconds + 0.5   # every wake-up is 0.5 s late

    for _ in range(4):
        price_gate.pace(per_min=60, clock=lambda: now[0], sleep=sleep)
        released.append(now[0])
    gaps = [b - a for a, b in zip(released, released[1:])]
    assert all(g >= 1.0 for g in gaps), gaps


def test_pacer_is_shared_by_all_threads():
    clock_lock = threading.Lock()
    now = [0.0]
    released = []

    def sleep(seconds):
        with clock_lock:
            now[0] += seconds

    def work():
        for _ in range(5):
            price_gate.pace(per_min=60, clock=lambda: now[0], sleep=sleep)
            with clock_lock:
                released.append(now[0])

    threads = [threading.Thread(target=work) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    released.sort()
    assert len(released) == 15
    assert all(b - a >= 1.0 - 1e-9 for a, b in zip(released, released[1:])), released


# ---- moq_sync writer session ------------------------------------------------------------------------------------------

class Handler(http.server.BaseHTTPRequestHandler):
    hits: dict = {}

    def _answer(self):
        n = self.hits[self.path] = self.hits.get(self.path, 0) + 1
        body = b"{}" if self.path == "/ok" or (self.path == "/once" and n == 2) else b""
        status = 200 if body else (503 if self.path == "/503" else 429)
        self.send_response(status)
        if status != 200:
            self.send_header("Retry-After", "1" if status == 503 else "600")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_PUT = do_POST = _answer

    def log_message(self, *args):
        pass


@pytest.fixture()
def store(monkeypatch):
    Handler.hits = {}
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(moq_sync, "RETRY_AFTER_CAP_S", 0.2)
    monkeypatch.setattr(moq_sync, "_WAITED", [0.0])
    monkeypatch.setattr(moq_sync, "seconds_to_lease_deadline", lambda now=None: 1000.0)
    session = requests.Session()
    session.mount("http://", moq_sync.rate_limit_adapter())
    yield session, f"http://127.0.0.1:{server.server_port}", Handler.hits
    server.shutdown()


def test_a_first_429_is_retried_once_for_a_read_and_for_a_write(store):
    session, base, hits = store
    assert session.get(base + "/once").status_code == 200
    assert hits["/once"] == 2
    hits.clear()
    assert session.put(base + "/once", json={}).status_code == 200
    assert hits["/once"] == 2


def test_a_second_429_comes_back_so_the_caller_fails_closed(store):
    session, base, hits = store
    resp = session.get(base + "/always")
    assert resp.status_code == 429 and hits["/always"] == 2
    with pytest.raises(requests.HTTPError):
        resp.raise_for_status()


def test_only_429_is_ever_retried(store):
    session, base, hits = store
    assert session.get(base + "/503").status_code == 503
    assert hits["/503"] == 1


def test_no_retry_when_the_wait_would_end_after_the_lease_deadline(store, monkeypatch):
    session, base, hits = store
    monkeypatch.setattr(moq_sync, "seconds_to_lease_deadline", lambda now=None: -5.0)
    assert session.get(base + "/late").status_code == 429
    assert hits["/late"] == 1


def test_deadline_is_rechecked_just_before_sleeping(store, monkeypatch):
    session, base, hits = store
    answers = iter([1000.0, -5.0, -5.0, -5.0])   # accepted at increment, expired by the time the sleep starts
    monkeypatch.setattr(moq_sync, "seconds_to_lease_deadline", lambda now=None: next(answers))
    with pytest.raises(requests.exceptions.RetryError):
        session.get(base + "/drain")
    assert hits["/drain"] == 1


def test_process_wait_budget_is_enforced(store, monkeypatch):
    session, base, hits = store
    monkeypatch.setattr(moq_sync, "_WAITED", [moq_sync.RATE_LIMIT_BUDGET_S - 0.01])
    assert session.get(base + "/budget").status_code == 429
    assert hits["/budget"] == 1


def test_seconds_to_lease_deadline_counts_to_58():
    at = lambda m, s: datetime(2026, 12, 9, 11, m, s, tzinfo=timezone.utc)   # noqa: E731
    assert moq_sync.seconds_to_lease_deadline(at(48, 0)) == 600
    assert moq_sync.seconds_to_lease_deadline(at(58, 0)) == 0
    assert moq_sync.seconds_to_lease_deadline(at(59, 0)) < 0


def test_woo_session_carries_the_rate_limit_adapter(monkeypatch):
    for key in ("WOO_EU_CONSUMER_KEY", "WOO_EU_CONSUMER_SECRET"):
        monkeypatch.setenv(key, "x")
    monkeypatch.setenv("WOO_EU_BASE_URL", "https://example.invalid")
    session, api = moq_sync.woo()
    adapter = session.get_adapter("https://example.invalid/")
    assert adapter.max_retries.status_forcelist == [429] and adapter.max_retries.total == 1
    assert api.endswith("/wp-json/wc/v3")
