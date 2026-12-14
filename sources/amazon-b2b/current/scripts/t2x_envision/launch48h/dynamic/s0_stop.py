"""S0 operating stop for the Google Search pilot.

Currency (2 Dec 2026): the Google Ads account bills in EUR, so S0 compares EUR with EUR. The old GBP 300 pilot numbers are retired: the
only cap is the seed (EUR 500), passed in by the engine from ten_to_one's own setting, so one set of limits exists. The pilot has a
hard all-in cap (the EUR 500 seed). S0 is the operating stop one tenth below it (cap / 1.1, rounded down: EUR 454): the
last slice covers billing lag and one day's over-delivery. The hourly ads engine calls s0_check() on every run, records the
result in its receipt, and, when S0 has tripped, forces every product out of the control tabs so the Google Ads script
pauses the ad groups. S0 only ever reduces spend: it never enables anything.

States:
  not_armed      no pilot start date in dyn_config.json ("pilot"."start_utc" is null): no pilot is running
  not_started    the start date is in the future
  ok             armed and the committed cost is below the stop
  tripped        armed and the committed cost reached the stop
  ended          the pilot window (start + duration_days) is over
  cost_unknown   armed but the cost could not be read: fail closed, treated as tripped
  config_error   the pilot block is unreadable: fail closed, treated as tripped
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

DEFAULT_CAP_EUR = 500.0   # only a fallback for tests; the engine passes the seed from ten_to_one so no second number exists
DEFAULT_DIVISOR = 1.1
DEFAULT_DAYS = 28


def _parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def s0_check(pilot: dict | None, cost_eur: float | None, now: datetime) -> dict:
    """The S0 verdict for this run. cost_eur is the cost Google reports in the account currency, EUR (None when it could not be read).
    pilot carries cap_eur and other_committed_eur (the EUR spent before the pilot) as the engine supplies them from the seed settings."""
    pilot = pilot or {}
    try:
        if cost_eur is not None and not math.isfinite(float(cost_eur)):
            cost_eur = None   # nan/inf is an unreadable cost: fail closed (Codex R1)
    except (TypeError, ValueError):
        cost_eur = None
    out = {"currency": "EUR", "cap_eur": None, "threshold_eur": None, "start_utc": pilot.get("start_utc"), "duration_days": None,
           "committed_eur": None, "tripped": False, "state": "not_armed", "checked_utc": now.isoformat(timespec="seconds")}
    try:
        cap = float(pilot.get("cap_eur", DEFAULT_CAP_EUR))
        divisor = float(pilot.get("s0_divisor", DEFAULT_DIVISOR))
        days = int(pilot.get("duration_days", DEFAULT_DAYS))
        other = float(pilot.get("other_committed_eur", 0) or 0)
        if not all(math.isfinite(x) for x in (cap, divisor, other)) or cap <= 0 or divisor <= 0 or days <= 0:
            raise ValueError("non-positive pilot value")
        out.update(cap_eur=cap, threshold_eur=math.floor(cap / divisor), duration_days=days)
        if not pilot.get("start_utc"):
            return out
        start = _parse_utc(pilot["start_utc"])
    except (TypeError, ValueError):
        out.update(state="config_error", tripped=True)
        return out
    if now < start:
        out["state"] = "not_started"
        return out
    if now >= start + timedelta(days=days):
        out.update(state="ended", tripped=True)
    if cost_eur is None:
        if out["state"] != "ended":
            out.update(state="cost_unknown", tripped=True)
        return out
    out["committed_eur"] = round(float(cost_eur) + other, 2)
    if out["state"] != "ended":
        out["state"] = "tripped" if out["committed_eur"] >= out["threshold_eur"] else "ok"
        out["tripped"] = out["state"] == "tripped"
    return out


def apply_s0(decisions: list[dict], s0: dict) -> int:
    """When S0 has tripped, take every product out of the advertised set. Returns how many were included before."""
    if not s0.get("tripped"):
        return 0
    n = 0
    for d in decisions:
        if d.get("include"):
            n += 1
        d["include"] = False
        d.setdefault("reasons", []).append(f"S0 stop: {s0['state']}")
    return n
