"""Set Prices: live Keepa refresh of stale/missing Amazon UK prices (``--refresh-amazon``).

Split out of set_prices_sources.py (2026-11-09). Imports the repo's own Keepa calls
(scripts/oneshot/keepa_system.py: fetch_all, keepa_asin_by_code, request_token_unit); never shells out.
Holds the shared Keepa lease (media360_daily.StateLock over reports/media360_daily/state.json.lock) for the
whole run, caps the run at 40 tokens and never takes the shared bucket below the daily's 20-token floor.
Lands only what keepa_system lands (JSON under reports/roadmap/phase2/keepa_full); nothing goes to Supabase.
The Keepa key is never printed: errors keep only the exception type and HTTP status.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upi_keys  # noqa: E402 - UPI migration M11 (dark until ENVISION_UPI_IDENTITY=1)
from set_prices_sources import (  # noqa: E402
    SOURCE_CURRENCY, FEED_CURRENCY,
    NO_AMAZON, ROOT, STALE_AMAZON, amazon_block, iso, keepa_minute_to_utc, refresh_targets,
)

KEEPA_UK_DOMAIN = 2
REFRESH_TOKEN_CAP = 40          # whole-run ceiling (coordinator 2026-11-09)
KEEPA_TOKEN_FLOOR = 20          # media360_daily DEFAULT_KEEPA_MIN_TOKEN_FLOOR: never drain the shared bucket below it
KEEPA_REFILL_PER_MIN = 5
REFRESH_MAX_WAIT_S = 300        # total refill wait while holding the lease; beyond it the rest is refused
LEASE_TIMEOUT_S = 30.0
CSV_AMAZON, CSV_BUY_BOX_SHIPPING = 0, 18
CSV_NEW, CSV_NEW_FBM_SHIPPING, CSV_NEW_FBA = 1, 7, 10   # Keepa csv: lowest new, lowest new FBM incl. shipping, lowest new FBA


def keepa_current(record: dict, index: int) -> int | None:
    """stats.current[index] in pence; Keepa's -1/-2 'no data' sentinels (and anything non-positive) -> None."""
    current = (record.get("stats") or {}).get("current") or []
    value = current[index] if len(current) > index else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def buy_box_from_record(record: dict, fetched: datetime) -> dict | None:
    """UK price incl. VAT from a saved Keepa product: Buy Box incl. shipping (csv 18); with no Buy Box, the lowest new offer
    (founder 2026-11-19 "Use Amazon's lowest new offer when there's no Buy Box"): the lowest of Amazon's own offer (csv 0), the
    marketplace lowest new price (csv 1, the item price without shipping, so the 10% line is drawn from the lower figure), the lowest
    new FBM offer incl. shipping (csv 7) and the lowest new FBA offer (csv 10; fms_sync.keepa_refresh.price_of's 7/10 fallback).
    On 2026-11-19 the no-Buy-Box records (USW-Lite-8-PoE, Ryzen 7 7800X3D) carried only csv 1. Observed preserves Keepa's source observation time
    (lastUpdate); it is never advanced to fetch time."""
    pence, basis = keepa_current(record, CSV_BUY_BOX_SHIPPING), "buy_box_shipping (csv 18)"
    if pence is None:
        new_offers = [(p, b) for p, b in ((keepa_current(record, CSV_AMAZON), "amazon (csv 0, no Buy Box)"),
                                          (keepa_current(record, CSV_NEW), "lowest_new (csv 1, no shipping, no Buy Box)"),
                                          (keepa_current(record, CSV_NEW_FBM_SHIPPING), "lowest_new_fbm_shipping (csv 7, no Buy Box)"),
                                          (keepa_current(record, CSV_NEW_FBA), "lowest_new_fba (csv 10, no Buy Box)")) if p is not None]
        pence, basis = min(new_offers, key=lambda pb: pb[0]) if new_offers else (None, None)
    if pence is None:
        return None
    last = keepa_minute_to_utc(record.get("lastUpdate"))
    observed = last
    return {"asin": record.get("asin"), "price_inc_vat": pence / 100, "observed": observed,
            "source_observed": last,
            "provenance": {'state': 'VALUE' if last else 'PROVENANCE_MISSING', 'authoritative': bool(last), 'direct': bool(last), 'currency': SOURCE_CURRENCY,
                           'value_type': 'number', 'expected_value_type': 'number', 'observed_at': iso(last),
                           'source_id': f"snapshot:{record.get('asin')}:{iso(last)}" if record.get("asin") else None},
            "source": "keepa_live", "basis": basis, "keepa_last_update_utc": iso(last)}


class KeepaLiveClient:
    """The repo's own Keepa calls (scripts/oneshot/keepa_system.py), imported, never shelled out.
    Lands only what keepa_system lands (JSON + cache under reports/roadmap/phase2/keepa_full)."""

    def __init__(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts" / "oneshot"))
        import keepa_system as ks  # noqa: PLC0415

        ks._load_env()
        self.ks = ks
        self.unit = int(ks.request_token_unit(None, "UK", offers=0))
        self.lookup_unit = 1
        self.last_error: str | None = None

    def token_status(self) -> int | None:
        """Free balance read. On failure: None, and last_error keeps only the type and HTTP status
        (402 = Keepa reports no active API plan); the URL carries the key, so no transport text is kept."""
        from urllib.parse import urlencode  # noqa: PLC0415
        try:
            body = self.ks.http_json("https://api.keepa.com/token?" + urlencode({"key": self.ks._key()}))
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            code = getattr(exc, "code", None)
            self.last_error = f"{type(exc).__name__}{f' {code}' if isinstance(code, int) else ''}"
            return None
        self.last_error = None
        left = body.get("tokensLeft") if isinstance(body, dict) else None
        return int(left) if isinstance(left, (int, float)) else None

    def lookup_asin(self, ean13: str) -> tuple[str, float]:
        from decimal import Decimal  # noqa: PLC0415
        observation: dict = {}
        asin = self.ks.keepa_asin_by_code(ean13, KEEPA_UK_DOMAIN, self.ks._key(),
                                          max_tokens=Decimal(self.lookup_unit), observation=observation)
        return asin, float(observation.get("debit", self.lookup_unit))

    def fetch(self, asin: str, domain: int = KEEPA_UK_DOMAIN) -> tuple[dict, float]:
        from decimal import Decimal  # noqa: PLC0415
        state: dict = {}
        rows = self.ks.fetch_all([asin], domain, self.ks._key(), 0,
                                 max_tokens=Decimal(self.unit), budget_state=state)
        spent = float(Decimal(self.unit) - state.get("remaining", Decimal(0)))
        return (rows[0] if rows else {"status": "NO_ROW"}), spent

    def load_record(self, asin: str, domain: int = KEEPA_UK_DOMAIN) -> dict | None:
        path = self.ks.OUT_DIR / f"{asin}_{domain}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def media360_state_path(root: Path | None = None) -> Path | None:
    """The Media360Daily state file whose lock is the shared Keepa lease, named by MEDIA360_STATE_PATH (the environment, else
    <root>/.env.local); None when unset. A pricer that runs from its own worktree (E:/t2x-env/moq-run) must name the main checkout's
    file, the one Media360Daily locks, or its lease is private and both drain one bucket (29 Nov Keepa 429s)."""
    import moq_sync  # noqa: PLC0415

    value = os.environ.get("MEDIA360_STATE_PATH", "").strip() or moq_sync.env_local_value("MEDIA360_STATE_PATH", root or ROOT)
    return Path(value) if value else None


def shared_keepa_lease() -> Any:
    """The SAME OS lock the pump and media360_daily hold: StateLock over <Media360Daily state>.lock (media360_state_path, else this
    checkout's reports/media360_daily/state.json). A named state file whose folder is missing is refused, never locked privately;
    the callers then spend nothing (refresh_amazon_prices: lease not acquired)."""
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import media360_daily as daily  # noqa: PLC0415

    named = media360_state_path()
    if named is not None and not named.parent.is_dir():
        raise RuntimeError("MEDIA360_STATE_PATH names a folder that does not exist")
    return daily.StateLock(daily.state_lock_path(named or daily.STATE_PATH), timeout_s=LEASE_TIMEOUT_S)


class _Budget:
    """Tokens this run may still spend, and the bucket balance we believe in (never trusted upward)."""

    def __init__(self, client: Any, cap: float, floor: int, max_wait_s: float, sleep: Callable[[float], None]) -> None:
        self.client, self.cap, self.floor, self.sleep = client, cap, floor, sleep
        self.spent, self.waited, self.max_wait_s = 0.0, 0.0, max_wait_s
        self.left: int | None = client.token_status()
        self.start_left = self.left

    def admit(self, cost: float) -> str | None:
        """None when `cost` may be spent now; otherwise the refusal reason. Waits for refill, never overdraws."""
        if self.spent + cost > self.cap:
            return "run token cap reached"
        while True:
            if self.left is None:
                error = getattr(self.client, "last_error", None)
                return "Keepa token balance unknown" + (f" ({error})" if error else "")
            if self.left - cost >= self.floor:
                return None
            need_s = 60.0 * (cost + self.floor - self.left) / KEEPA_REFILL_PER_MIN
            if self.waited + need_s > self.max_wait_s:
                return f"bucket below floor {self.floor} (left {self.left}); refill wait over {int(self.max_wait_s)} s"
            self.sleep(need_s)
            self.waited += need_s
            self.left = self.client.token_status()

    def debit(self, cost: float) -> None:
        self.spent += cost
        fresh = self.client.token_status()
        self.left = fresh if fresh is not None else (None if self.left is None else int(self.left - cost))


def _apply_live(product: dict, obs: dict, now: datetime) -> None:
    block, problems = amazon_block(obs, now)
    block.update(basis=obs["basis"], keepa_last_update_utc=obs["keepa_last_update_utc"])
    product["amazon_previous"] = product.get("amazon")
    product["amazon"] = block
    product["problems"] = [p for p in product["problems"] if p not in (STALE_AMAZON, NO_AMAZON)] + problems


def _resolve_by_code(product: dict, client: Any, budget: _Budget, note: dict) -> str | None:
    """No ASIN: Keepa's own code= lookup (1 token). Returns the ASIN, or None with note['status'] set."""
    why = budget.admit(client.lookup_unit)
    if why is not None:
        note.update(status="REFUSED", reason=why)
        return None
    asin, cost = client.lookup_asin(product["ean13"])
    budget.debit(cost)
    note.update(executed=True, code_lookup_tokens=cost, code_lookup_asin=asin or None)
    if not asin:
        note["status"] = "NO_ASIN_FROM_KEEPA_CODE_LOOKUP"
        return None
    product.update(asin=asin, asin_source="keepa code= lookup (UK)")
    product["problems"] = [p for p in product["problems"] if p != "no ASIN for EAN"]
    return asin


def _refresh_one(product: dict, client: Any, budget: _Budget, now: Callable[[], datetime]) -> dict:
    note: dict = {"needed": True, "requested": True, "executed": False}
    if not product.get("asin") and upi_keys.enabled():
        # UPI migration M11 (contract 3.1): the ASIN comes only from the UPI; Keepa's code= search is not an identity source
        return {**note, "status": "NO_UPI_ASIN", "upi_status": product.get("upi_status")}
    asin = product.get("asin") or _resolve_by_code(product, client, budget, note)
    if not asin:
        return note
    why = budget.admit(client.unit)
    if why is not None:
        return {**note, "status": "REFUSED", "reason": why, "asin": asin}
    fetched = now()
    row, cost = client.fetch(asin)
    budget.debit(cost)
    note.update(executed=True, asin=asin, tokens=cost, status=row.get("status"), fetched_utc=iso(fetched))
    ok = row.get("status") in ("OK", "INCOMPLETE")
    obs = buy_box_from_record(client.load_record(asin) or {}, fetched) if ok else None
    if obs is None:
        return {**note, "status": f"{row.get('status')}: no Buy Box or Amazon price"}
    _apply_live(product, obs, now())
    return note


def refresh_amazon_prices(products: list[dict], *, client: Any = None, lease: Callable[[], Any] = shared_keepa_lease,
                          cap: float = REFRESH_TOKEN_CAP, floor: int = KEEPA_TOKEN_FLOOR,
                          max_wait_s: float = REFRESH_MAX_WAIT_S, sleep: Callable[[float], None] | None = None,
                          now: Callable[[], datetime] | None = None, every: bool = False, max_age_h: float | None = None) -> dict:
    """Refresh stale/missing UK prices live through keepa_system, holding the shared Keepa lease for the
    whole run. Never overdraws: run cap, the shared bucket floor, bounded refill waits. Returns a receipt.
    every=True refreshes every product, fresh or not (the hourly run for the go-live list, founder 2026-11-14)."""
    import time  # noqa: PLC0415

    sleep = sleep or time.sleep
    now = now or (lambda: datetime.now(timezone.utc))
    targets = refresh_targets(products, every=every, max_age_h=max_age_h)
    receipt: dict = {"targets": len(targets), "every": every, "cap": cap, "floor": floor, "refreshed": 0, "tokens_spent": 0.0}
    if not targets:
        return receipt
    try:
        with lease():
            receipt["lease"] = "held"
            client = client or KeepaLiveClient()
            budget = _Budget(client, cap, floor, max_wait_s, sleep)
            receipt["tokens_left_start"] = budget.start_left
            for product in targets:
                try:
                    product["amazon_refresh"] = _refresh_one(product, client, budget, now)
                except Exception as exc:  # noqa: BLE001 - one product never stops the run; no message (may hold a URL)
                    product["amazon_refresh"] = {"needed": True, "requested": True, "executed": False,
                                                 "status": f"ERROR {type(exc).__name__}"}
            receipt.update(tokens_spent=budget.spent, tokens_left_end=budget.left, waited_s=round(budget.waited))
        receipt["lease"] = "released"
    except Exception as exc:  # noqa: BLE001 - lease busy / client setup: nothing spent
        receipt["lease"] = f"not acquired: {type(exc).__name__}"
        for product in targets:
            product.setdefault("amazon_refresh", {"needed": True, "requested": True, "executed": False,
                                                  "status": "REFUSED", "reason": receipt["lease"]})
    receipt["refreshed"] = sum(1 for p in targets if (p.get("amazon") or {}).get("source") == "keepa_live")
    return receipt


# ---------------------------------------------------------------- v4: Amazon.de, the Netherlands ceiling (2026-11-23) ----
KEEPA_DE_DOMAIN = 3          # pricing_engine.KEEPA_DE_DOMAIN: Keepa has no Amazon.nl
DE_MAX_AGE_H = 6.0           # a saved Amazon.de record younger than this is used as it is
DE_TOKEN_CAP = 40.0          # per run, on top of the UK refresh's own cap; never below the shared floor
AMAZON_DE_TOKEN_CAP = 200.0


def de_observation(record: dict | None, fetched: datetime) -> dict | None:
    """{price_inc_vat (EUR incl. German VAT), observed_utc, basis} from a saved Amazon.de record, or None."""
    obs = buy_box_from_record(record or {}, fetched) if record else None
    if obs is None:
        return None
    return {"price_inc_vat": obs["price_inc_vat"], "observed_utc": iso(obs["observed"]), "basis": obs["basis"], "currency": FEED_CURRENCY}


def attach_amazon_de(products: list[dict], keepa_dir: Path, *, refresh: bool, client: Any = None,
                     lease: Callable[[], Any] = shared_keepa_lease, cap: float = AMAZON_DE_TOKEN_CAP, floor: int = KEEPA_TOKEN_FLOOR,
                     now: Callable[[], datetime] | None = None, sleep: Callable[[float], None] | None = None) -> dict:
    """Set product['amazon_de'] and product['signals_de'] from the saved Amazon.de record (keepa_dir/<asin>_3.json); on a refresh run,
    re-fetch the records older than DE_MAX_AGE_H first, under the shared Keepa lease, within cap and floor. Returns a receipt."""
    return attach_amazon_domain(products, keepa_dir, KEEPA_DE_DOMAIN, "amazon_de", "signals_de", refresh=refresh, client=client,
                                lease=lease, cap=cap, floor=floor, now=now, sleep=sleep)


def attach_amazon_domain(products: list[dict], keepa_dir: Path, domain: int, price_key: str, signals_key: str, *, refresh: bool,
                         client: Any = None, lease: Callable[[], Any] = shared_keepa_lease, cap: float = DE_TOKEN_CAP,
                         floor: int = KEEPA_TOKEN_FLOOR, now: Callable[[], datetime] | None = None,
                         sleep: Callable[[float], None] | None = None) -> dict:
    """attach_amazon_de for any Keepa EUR domain (EU routes 2026-11-23: Amazon.fr 4, .it 8, .es 9): product[price_key] and
    product[signals_key] from keepa_dir/<asin>_<domain>.json, re-fetching records older than DE_MAX_AGE_H on a refresh run."""
    import time  # noqa: PLC0415

    import pricing_engine as pe  # noqa: PLC0415

    now = now or (lambda: datetime.now(timezone.utc))
    receipt: dict = {"products": 0, "refreshed": 0, "tokens_spent": 0.0, "cap": cap, "domain": domain, "attempt_write_failures": 0}

    def saved(asin: str) -> tuple[dict | None, datetime | None]:
        path = Path(keepa_dir) / f"{asin}_{domain}.json"
        if not path.exists():
            return None, None
        return pe.load_keepa_record(Path(keepa_dir), asin, domain), datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)

    with_asin = [p for p in products if p.get("asin")]
    receipt["products"] = len(with_asin)
    stale = [p for p in with_asin if (lambda r_t: r_t[1] is None or (now() - r_t[1]).total_seconds() > DE_MAX_AGE_H * 3600)(saved(p["asin"]))]
    receipt["stale"] = len(stale)

    def attempt_path(asin: str) -> Path:
        return Path(keepa_dir) / f"{asin}_{domain}.attempt"

    def refresh_order(product: dict) -> tuple[int, float]:
        asin = product["asin"]
        record_path = Path(keepa_dir) / f"{asin}_{domain}.json"
        attempt = attempt_path(asin)
        # Untouched missing records lead. Attempts join the saved-record queue,
        # so repeatedly failing missing ASINs cannot monopolize a capped run.
        times = [path.stat().st_mtime for path in (record_path, attempt) if path.exists()]
        return (1, max(times)) if times else (0, 0.0)

    if refresh and stale:
        try:
            with lease():
                client = client or KeepaLiveClient()
                budget = _Budget(client, cap, floor, 0, sleep or time.sleep)
                stale.sort(key=refresh_order)  # Python sort preserves input order for ties.
                for p in stale:
                    if budget.admit(client.unit) is not None:
                        break
                    try:
                        # Persist before fetching: even exceptions/no-row responses rotate.
                        # This metadata never makes a price record fresh or changes admission.
                        attempt = attempt_path(p["asin"])
                        attempt.parent.mkdir(parents=True, exist_ok=True)
                        attempt.touch()
                        stamp = now().timestamp()
                        os.utime(attempt, (stamp, stamp))
                    except Exception:  # noqa: BLE001 - marker failure must not prevent fetching
                        receipt["attempt_write_failures"] += 1
                    try:
                        _row, cost = client.fetch(p["asin"], domain)
                        budget.debit(cost)
                        receipt["refreshed"] += 1
                    except Exception as exc:  # noqa: BLE001 - one product never stops the run; type only
                        p[f"{price_key}_error"] = type(exc).__name__
                receipt["tokens_spent"] = budget.spent
        except Exception as exc:  # noqa: BLE001 - lease busy: the saved records stand (their age decides)
            receipt["lease"] = f"not acquired: {type(exc).__name__}"
    for p in with_asin:
        record, fetched = saved(p["asin"])
        p[price_key] = de_observation(record, fetched) if record and fetched else None
        p[signals_key] = pe.amazon_signals(record, now()) if record else {}
    receipt["with_price"] = sum(1 for p in with_asin if p.get(price_key))
    return receipt
