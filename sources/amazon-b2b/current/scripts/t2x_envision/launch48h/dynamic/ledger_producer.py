"""The order ledger the 10-to-1 / euro control reads (dynamic/return_ledger.json), produced hourly by the engine itself (R47, 4 Dec 2026).

Why it exists: armed + no fresh ledger = "ledger_unknown" global halt, which pauses the brand campaign. Nothing used to write the file.

Pure function build(); the engine writes the result atomically. Everything fails closed: any doubt returns (None, problem) and NO file is written, so
the previous file goes stale and an armed engine halts. Nothing is invented:
  * google_envision spend_total / spend_today = the sums of Google's own cost and cost_today in the google_perf rows the Ads script wrote (a row with an
    unreadable cost_today refuses the whole ledger);
  * orders = the store-order record's rows (already paid, non-test, GBP margin ONLY when a real carrier cost was known), copied field by field;
    a row flagged is_test is dropped, and an estimated margin is passed as None (counts zero, R54);
  * updated_utc = the store-order record's own stamp, so a stale record makes a stale ledger;
  * meta_envision = an explicit DECLARED zero ("no armed Meta rows") and only while Meta cannot have rows: generic_search_cleared is not true and
    meta_envision is not a cleared account. Otherwise the account is left out and the engine halts (an unreporting account is unknown spend).
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ORDER_FIELDS = ("order_id", "store_id", "ad_class", "click_id", "paid_utc", "delivered_utc", "payment_method", "margin_gbp", "reversed_utc")
META_REASON = "no armed Meta rows"
CLOCK_SKEW = timedelta(minutes=5)


def _stamp(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else None


def _orders(rows) -> tuple[list[dict] | None, str | None]:
    if not isinstance(rows, list):
        return None, "store_orders.json has no orders list"
    out: list[dict] = []
    for r in rows:
        if not isinstance(r, dict):
            return None, "store_orders.json has a row that is not an object"
        if r.get("is_test"):
            continue   # a test order never leaves the database; dropped again here in case a row carries the flag
        row = {k: r.get(k) for k in ORDER_FIELDS}
        if r.get("margin_state") not in (None, "ok", "computed") or str(r.get("margin_status") or "computed") not in ("computed",):
            row["margin_gbp"] = None   # an estimated or unknown margin counts zero (R54): only a real carrier cost counts
        out.append(row)
    return out, None


def build(store_orders_path: Path, perf: dict, cfg: dict, now: datetime) -> tuple[dict | None, str | None]:
    try:
        rec = json.loads(Path(store_orders_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "store_orders.json is missing or unreadable"
    if not isinstance(rec, dict):
        return None, "store_orders.json is not an object"
    at = _stamp(rec.get("updated_utc"))
    if at is None:
        return None, "store_orders.json has no readable updated_utc"
    if at - now > CLOCK_SKEW:
        return None, "store_orders.json is dated in the future"
    orders, problem = _orders(rec.get("orders"))
    if orders is None:
        return None, problem
    if not isinstance(perf, dict) or not perf:
        return None, "no performance rows: Google spend unknown"
    total = today = 0.0
    for row in perf.values():
        if not isinstance(row, dict) or not row.get("today_ok", False):
            return None, "google_perf has a row without a readable cost_today"
        total += float(row.get("cost") or 0.0)
        today += float(row.get("cost_today") or 0.0)
    accounts = {"google_envision": {"spend_total_eur": round(total, 2), "spend_today_eur": round(today, 2)}}
    if cfg.get("generic_search_cleared") is not True and "meta_envision" not in (cfg.get("cleared_accounts") or []):
        accounts["meta_envision"] = {"spend_total_eur": 0, "spend_today_eur": 0, "declared": True, "reason": META_REASON}
    return {"updated_utc": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "accounts": accounts, "orders": orders,
            "qualified_enquiries": {}}, None


def write_atomic(path: Path, payload: dict) -> None:
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def refresh(ledger_path: Path, store_orders_path: Path, perf: dict | None, cfg: dict, now: datetime) -> str | None:
    """Produce the ledger for THIS run. On any failure (a refused build, perf=None i.e. unreadable, or a failed write) the previous file is REMOVED, so a
    still-fresh old ledger can never stand in for unknown current spend: the reader then sees no ledger and halts. Returns the problem text, or None when written."""
    ledger_path = Path(ledger_path)
    try:
        led, problem = build(store_orders_path, perf, cfg, now) if perf is not None else (None, "google performance unreadable")
        if led is not None:
            write_atomic(ledger_path, led)
            return None
        problem = problem or "no ledger"
    except Exception as exc:  # noqa: BLE001 - type only; any failure here must still remove the old file
        problem = "ledger write failed (%s)" % type(exc).__name__
    try:
        ledger_path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        return problem + "; the old ledger could not be removed"
    return problem
