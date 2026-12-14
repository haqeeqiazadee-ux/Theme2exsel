"""The founder's ad-spend rule, enforced by the hourly ads engine (R14 REPLACED 2 Dec 2026; R22 scope; R47 item 2 money rules, 3 Dec 2026).

R22: cold paid search fails 10 to 1 on net margin at the click prices on record, so the ONLY paid search that can be armed is brand
exact-match on Google (terms in brand_exact_terms; a term that is not the store's own name halts everything). No generic or product
campaign and no Meta catalogue is advertised unless the controller sets generic_search_cleared to true after the founder says yes.

Founder, verbatim: "Yes, margin" (10 back for every 1 spent is measured on net margin) and "Except the firs 500 Euro ad money I will
give you as a seed money, every future ads and marketing expense needs to come out of the revenue business generates."

R47 money rules (euro_ledger.py holds the arithmetic; this module enforces it):
  - ONE ceiling on all paid spend ever (the EUR 8.93 already billed included) = max(EUR 75, 10% of COUNTED margin). Counted margin =
    90% of margin that has matured: delivered, then 30 days (bank transfer) or 120 days (card / wallet / unknown). Each order counts once,
    only with an ad click id; a refunded, cancelled or disputed order never counts. Spend above the ceiling halts all paid ads.
  - Class shares of the EUR 75: own name 15, returning visitors 15, Shopping 36.07 (+ billed 8.93). A class may spend min(its
    remainder, the room under the ceiling). Each class campaign's TOTAL budget is its reservation; reservations never exceed the ceiling.
  - A product (or the own-name campaign) with no ORDER is paused at EUR 13.50, and at once when its class has no room. Enquiries and Ads "conversions"
    are reported and NEVER unlock money (this replaces the EUR 150 tranche and the EUR 4-per-enquiry release rule).
  - Nothing is armed until tranche_start_utc is set; unreadable, stale, future-dated, non-finite or duplicated ledger data, an account
    that does not report, or an invalid config stops spend (fail closed). Stops fire at halt_at_fraction (90%) of each limit.
  - Currency: the Google account bills in EUR; every spend limit is EUR against the EUR it reports. Order margin from the CRM is GBP,
    converted at eur_per_gbp (1.10, a fixed rule number). gbp_per_eur (dated) is still used by the engine to compare Google's EUR cost
    with a product's GBP margin; it no longer gates arming.
  - committed_through (YYYY-MM-DD) is the last day the committed spend covers. The spend the stops read from Google must start AFTER it
    (google_perf window_start), or the committed amount would be counted twice; ads_engine fails closed when it does not.
  - committed_pre_seed_eur is the spend already billed before the pilot (EUR 8.93 per Ads billing, campaign "G1 Trade IT & print",
    25 Nov to 1 Dec 2026). It is added to the Google account's spend in every stop.

This module only ever REDUCES what is advertised: it never enables anything. Inputs are plain numbers and a ledger file written
by the CRM attribution job; it never reads customer data. Run `python ten_to_one.py --demo` for a dry run on test data that shows
every rule firing.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import euro_ledger

ACCOUNT_CURRENCY = "EUR"   # the Google Ads account 273-108-6984 bills in EUR; every limit here is EUR against the EUR it reports
FX_MIN, FX_MAX = 0.5, 1.5  # plausible GBP per EUR; outside this a typo or an inverted rate is refused, not used
BRAND_EXACT_TERMS = ["envision connect", "envision-connect", "envisionconnect"]   # exact match only; nothing that is not the store's own name
DEFAULTS = {"seed_total_eur": 500.0, "daily_cap_eur": 5.0, "entity_pause_eur": 15.0,
            **euro_ledger.DEFAULTS,   # R47: ceiling_floor_eur 75, margin_share 0.10, counted_fraction 0.9, maturity 30/120 days, eur_per_gbp 1.10, class shares
            "account_currency": "EUR", "committed_pre_seed_eur": 0.0, "committed_through": None, "gbp_per_eur": None, "gbp_per_eur_date": None,
            "halt_at_fraction": 0.9, "ledger_max_age_hours": 3.0,
            "google_account": "google_envision", "meta_account": "meta_envision",
            "brand_exact_terms": BRAND_EXACT_TERMS, "generic_search_cleared": False, "cleared_accounts": ["google_envision"]}


def _utc(value) -> datetime:
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _utc_strict(value) -> datetime:
    """An ISO timestamp WITH an explicit UTC offset; a naive one is not trusted (Codex P1)."""
    if not isinstance(value, str):
        raise TypeError("timestamp is not a string")
    dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timestamp has no timezone")
    return dt


def load_ledger(path: Path) -> dict | None:
    """The attribution ledger, or None when it is missing or unreadable (the caller then fails closed)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


BRAND_UTM = "g3-brand-exact"          # the brand campaign's utm_campaign (final-URL suffix set by PPC); the CRM job counts enquiries carrying it
QUALIFIED_BRAND_RULE_VERSION = "v1"   # the CRM rule (R40 final text); another version is not what this engine was reviewed against
QUALIFIED_BRAND_MAX_AGE_H = 3.0       # the CRM job rewrites qualified_brand.json at least hourly; older than this it is unknown = 0


def _count(value) -> int | None:
    """A qualified-enquiry count: a real non-negative integer. A bool, float, string, negative or huge value is not a count (Codex P2)."""
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 10**9 else None


def load_qualified_brand(path: Path, now: datetime) -> dict:
    """The CRM job's read-only record {"updated_utc","since_utc","brand":N,"utm_campaign","rule_version"} -> {"count","fresh","why"}.
    Missing, unreadable, older than QUALIFIED_BRAND_MAX_AGE_H, dated more than 5 minutes ahead, the wrong utm_campaign, or a count that is not
    a non-negative integer: count 0 and fresh False, so the brand campaign pauses at its spend limit (fail closed)."""
    bad = lambda why: {"count": 0, "fresh": False, "why": why}   # noqa: E731
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return bad("qualified_brand.json is missing or unreadable")
    if not isinstance(data, dict):
        return bad("qualified_brand.json is not an object")
    try:
        updated = _utc_strict(data.get("updated_utc"))
        age = now - updated
        since = _utc_strict(data.get("since_utc"))
    except (TypeError, ValueError, OverflowError):
        return bad("qualified_brand.json has no readable updated_utc / since_utc")
    if since > now:
        return bad("qualified_brand.json counting window starts in the future")
    if updated < since:
        return bad("qualified_brand.json was written before its own counting window started")
    if data.get("rule_version") != QUALIFIED_BRAND_RULE_VERSION:
        return bad("qualified_brand.json rule_version is not %s" % QUALIFIED_BRAND_RULE_VERSION)
    if not -timedelta(minutes=5) <= age <= timedelta(hours=QUALIFIED_BRAND_MAX_AGE_H):
        return bad("qualified_brand.json is stale or future-dated")
    if str(data.get("utm_campaign") or "").strip().lower() != BRAND_UTM:
        return bad("qualified_brand.json counts another utm_campaign")
    count = _count(data.get("brand"))
    if count is None:
        return bad("qualified_brand.json brand is not a non-negative integer")
    return {"count": count, "fresh": True, "why": "", "since": since}


def _money(value) -> float | None:
    try:
        f = None if value is None else float(value)
        return round(f, 2) if f is not None and math.isfinite(f) else None   # nan/inf are not money
    except (TypeError, ValueError):
        return None


def _spend(value) -> float | None:
    """A spend figure: finite and not negative. A negative or non-finite amount is unknown, never a credit against other accounts."""
    f = _money(value)
    return f if f is not None and f >= 0 else None


def _settings(cfg: dict | None) -> tuple[dict, str | None]:
    """The merged settings, or the strict defaults plus an error text when any number is missing, not finite or out of range."""
    c = {**DEFAULTS, **(cfg or {})}
    try:
        pos = [float(c[k]) for k in ("seed_total_eur", "daily_cap_eur", "entity_pause_eur", "ledger_max_age_hours")]
        share, frac = float(c["margin_share"]), float(c["halt_at_fraction"])
        if euro_ledger.settings(c)[1]:
            raise ValueError("euro ledger")
        committed = float(c["committed_pre_seed_eur"])
        terms = c["brand_exact_terms"]
        if (not isinstance(terms, list) or not terms or not isinstance(c["generic_search_cleared"], bool)
                or not isinstance(c["cleared_accounts"], list)
                or any(not isinstance(t, str) or re.sub(r"[^a-z0-9]", "", t.lower()) != "envisionconnect" for t in terms)):
            raise ValueError("brand terms")   # a term that is not the store's own name is refused
        if c["account_currency"] != ACCOUNT_CURRENCY:
            raise ValueError("currency")      # every limit below is in EUR and is compared with the EUR the account reports
        if (not all(math.isfinite(x) and x > 0 for x in pos) or not 0 < share <= 1
                or not 0 < frac <= 1 or not math.isfinite(committed) or committed < 0 or committed > float(c["seed_total_eur"])):
            raise ValueError("out of range")
        if committed > 0:
            datetime.fromisoformat(str(c.get("committed_through"))[:10])   # ValueError when absent: the overlap guard needs it
        return c, None
    except (TypeError, ValueError, OverflowError):
        return {**DEFAULTS, **{k: v for k, v in c.items() if k not in DEFAULTS}}, \
            "config_error: a setting is missing, not finite or out of range, the account currency is not EUR, or a brand term is not the store's own name"


def exchange_rate(cfg: dict | None, now: datetime) -> tuple[float | None, str | None, str | None]:
    """(gbp_per_eur, the date the rate was taken, problem). The rate is needed only to turn GBP net margin into EUR for the 10 percent
    allowance and the ratios; every spend limit is EUR against EUR. There is no default and no test rate: a missing, non-positive,
    absurd or undated rate is a problem, and arming is refused while it stands."""
    c = {**DEFAULTS, **(cfg or {})}
    try:
        fx = None if c.get("gbp_per_eur") is None else float(c["gbp_per_eur"])
    except (TypeError, ValueError):
        fx = None
    if fx is None or not math.isfinite(fx) or not FX_MIN <= fx <= FX_MAX:
        return None, None, f"gbp_per_eur is not set to a plausible rate ({FX_MIN} to {FX_MAX} GBP per EUR)"
    try:
        stamp = datetime.fromisoformat(str(c.get("gbp_per_eur_date"))[:10]).date()
    except (TypeError, ValueError):
        return None, None, "gbp_per_eur_date (the date the rate was taken, YYYY-MM-DD) is not set"
    if stamp > now.date():
        return None, None, "gbp_per_eur_date is in the future"
    return fx, stamp.isoformat(), None


def evaluate(cfg: dict | None, ledger: dict | None, google_spend_eur: float | None, perf_by_store: dict | None,
             now: datetime, crm_brand: dict | None = None) -> dict:
    """One verdict for this run (R47 item 2: the euro control ledger replaces the tranche and the release rule). Money is EUR throughout:
    google_spend_eur is what Google reports in the account's own currency (None when unreadable); perf_by_store maps a store id to
    {"cost": EUR, optional "class"}; the class campaigns report under the keys "0" (own name), "returning" and "shopping". Order margin from
    the ledger is GBP, converted at eur_per_gbp. Returns the receipt block, including halted_accounts and paused_store_ids."""
    c, cfg_error = _settings(cfg)
    fx, fx_date, _fx_problem = exchange_rate(cfg, now)   # GBP per EUR: still used by the engine to compare Google's EUR cost with GBP margin
    g_acc, m_acc = c["google_account"], c["meta_account"]
    frac = float(c["halt_at_fraction"])
    committed = float(c["committed_pre_seed_eur"]) if cfg_error is None else 0.0
    out = {"armed": False, "basis": "net_margin", "account_currency": ACCOUNT_CURRENCY, "seed_total_eur": float(c["seed_total_eur"]),
           "daily_cap_eur": float(c["daily_cap_eur"]), "entity_pause_eur": float(c["entity_pause_eur"]), "margin_share": float(c["margin_share"]),
           "committed_pre_seed_eur": committed, "seed_left_eur": round(float(c["seed_total_eur"]) - committed, 2),
           "gbp_per_eur": fx, "gbp_per_eur_date": fx_date, "eur_per_gbp": float(c["eur_per_gbp"]),
           "tranche_start_utc": c.get("tranche_start_utc"),
           "checked_utc": now.isoformat(timespec="seconds"), "global_halt": [], "google_account": g_acc, "meta_account": m_acc,
           "scope": "brand_exact_only", "brand_exact_terms": list(c["brand_exact_terms"]), "brand_exact_allowed": False,
           "generic_search_allowed": c["generic_search_cleared"] is True and cfg_error is None,
           "halt_at_fraction": frac, "total_spend_eur": None, "qualified_enquiries_total": None,
           "ceiling_eur": None, "counted_margin_eur": None, "matured_margin_gbp": None, "pending_margin_gbp": None, "orders_counted": 0,
           "ledger_invalid": [], "classes": {}, "reservations": {}, "reserved_total_eur": None,
           "allowed_spend_eur": None, "halt_at_eur": None, "headroom_eur": None, "accounts": {}, "halted_accounts": [],
           "paused_store_ids": [], "brand": {"cost_eur": None, "orders": 0, "pause_at_eur": None, "pause": False, "reason": ""}}
    global_halt: list[str] = out["global_halt"]
    if cfg_error:
        global_halt.append(cfg_error)
    start = None
    if c.get("tranche_start_utc"):
        try:
            start = _utc(c["tranche_start_utc"])
            out["armed"] = True
        except (TypeError, ValueError):
            global_halt.append("config_error: tranche_start_utc is unreadable")
    if not out["armed"] and not global_halt:
        global_halt.append("not_armed: no start date")
    if start and now < start:
        global_halt.append("not_started: the start date is later")

    ledger = ledger if isinstance(ledger, dict) else None
    fresh = False
    if ledger is not None:
        try:
            age = now - _utc(ledger.get("updated_utc"))
            fresh = -timedelta(minutes=5) <= age <= timedelta(hours=float(c["ledger_max_age_hours"]))   # not future-dated
        except (TypeError, ValueError):
            fresh = False
    if out["armed"] and not fresh:
        global_halt.append("ledger_unknown: the order ledger is missing, unreadable or stale")

    accounts: dict[str, dict] = {}
    names = {g_acc, m_acc} | set(((ledger or {}).get("accounts") or {}))   # every account must report, Meta included
    for name in sorted(names):
        led = ((ledger or {}).get("accounts") or {}).get(name) or {}
        # Google's own figure is the only source for the Google account: unreadable means unknown, never the ledger's number.
        # The EUR already billed before the pilot is committed spend of the Google account and is added on top.
        google_now = _spend(google_spend_eur)
        spend_total = (None if google_now is None else round(google_now + committed, 2)) if name == g_acc else _spend(led.get("spend_total_eur"))
        accounts[name] = {"spend_total_eur": spend_total, "spend_today_eur": _spend(led.get("spend_today_eur")), "halted": False, "reasons": []}

    spends = [a["spend_total_eur"] for a in accounts.values()]
    if out["armed"] and any(s is None for s in spends):
        global_halt.append("spend_unknown: an account's spend could not be read")
    total_spend = round(sum(s for s in spends if s is not None), 2)

    # Orders: counted once each, tied to a click id, matured, reversals removed (euro_ledger). Enquiries are reported and never unlock money.
    parsed = euro_ledger.count_orders((ledger or {}).get("orders"), now, c) if ledger is not None else euro_ledger.count_orders(None, now, c)
    if out["armed"] and parsed["invalid"]:
        global_halt.append("ledger_invalid: " + "; ".join(parsed["invalid"][:3]))
    qualified = (ledger or {}).get("qualified_enquiries")
    qualified = qualified if isinstance(qualified, dict) else {}
    q_total = (ledger or {}).get("qualified_enquiries_total")
    if crm_brand is not None:
        qualified = {**qualified, BRAND_QUALIFIED_KEY: crm_brand["count"] if crm_brand["fresh"] else 0}
    q_total = (_count(q_total) or 0) if q_total is not None else sum(_count(v) or 0 for v in qualified.values())
    perf = perf_by_store or {}

    def class_cost(key) -> float | None:
        row = perf.get(key) if key in perf else perf.get(str(key))
        return 0.0 if row is None else _spend((row or {}).get("cost"))   # a class that does not report has no campaign: 0; a bad figure is unknown

    class_spend = {"own_name": class_cost(0), "returning": class_cost("returning"), "shopping": class_cost("shopping")}
    plan = {"classes": {}, "reservations": {}, "ceiling_left_eur": 0.0}
    if cfg_error is None:
        plan = euro_ledger.plan(c, parsed["counted_gbp"], total_spend, class_spend)
        if out["armed"]:
            global_halt.extend(plan["halts"])
        out.update(ceiling_eur=plan["ceiling_eur"], counted_margin_eur=plan["counted_margin_eur"], classes=plan["classes"],
                   reservations=plan["reservations"], reserved_total_eur=plan["reserved_total_eur"],
                   allowed_spend_eur=plan["ceiling_eur"], halt_at_eur=plan["ceiling_eur"],
                   headroom_eur=round(max(0.0, plan["ceiling_left_eur"]), 2))
    out.update(total_spend_eur=total_spend, qualified_enquiries_total=q_total, matured_margin_gbp=parsed["matured_gbp"],
               pending_margin_gbp=parsed["pending_gbp"], orders_counted=parsed["orders"], ledger_invalid=parsed["invalid"])

    daily = float(c["daily_cap_eur"])
    for name, a in accounts.items():
        a["reasons"].extend(global_halt)
        if name not in (c["cleared_accounts"] or []):
            a["reasons"].append("not_cleared: R22 clears only brand exact-match search on the Google account")
        if out["armed"] and cfg_error is None:
            if a["spend_today_eur"] is None:
                a["reasons"].append("spend_today_unknown: no daily figure for this account")
            elif a["spend_today_eur"] >= daily * frac:
                a["reasons"].append(f"daily_cap: EUR {a['spend_today_eur']} reached EUR {round(daily * frac, 2)} (cap EUR {daily})")
        a["halted"] = bool(a["reasons"])
        if a["halted"]:
            out["halted_accounts"].append(name)

    out["accounts"] = accounts
    out["brand_exact_allowed"] = bool(out["armed"] and not global_halt and g_acc not in out["halted_accounts"])
    live = out["armed"] and cfg_error is None
    # a product with no ORDER is paused at EUR 13.50 of its own spend, and at once when its class (or, with no class, the ceiling) has no room left
    for sid, p in sorted(perf.items(), key=lambda kv: str(kv[0])):
        if str(sid) in (BRAND_STORE_ID, "returning", "shopping"):
            continue   # class campaigns are decided by their class limit / brand_verdict, not as products
        cost = _spend((p or {}).get("cost"))
        cls = (p or {}).get("class")
        if cls in plan["classes"]:
            pause_at = plan["classes"][cls]["product_pause_at_eur"]
        else:
            pause_at = float(c["product_pause_eur"]) if plan["ceiling_left_eur"] > 0.005 else 0.0
        if cost is not None and cls in plan["classes"]:
            pause_at = min(float(c["product_pause_eur"]), plan["classes"][cls]["limit_eur"] + cost) if not plan["classes"][cls]["stopped"] else 0.0   # min(13.50, the room this product started with)
        if live and (cost is None or cost >= pause_at) and not parsed["orders_by_store"].get(str(sid), 0):
            out["paused_store_ids"].append(str(sid))   # an unreadable cost pauses the product (fail closed)
    own = plan["classes"].get("own_name") or {}
    brand_fresh = fresh and not parsed["invalid"]
    # read_perf_checked keys rows by INT store id: the brand row is looked up as 0 and as "0" below
    out["brand"] = brand_verdict(live, brand_fresh, parsed["orders_by_class"]["own_name"], perf, (min(float(c["product_pause_eur"]), own.get("limit_eur", 0.0) + (_spend(((perf.get(0) if 0 in perf else perf.get(BRAND_STORE_ID)) or {}).get("cost")) or 0.0)) if not own.get("stopped", True) else 0.0),
                                 bool(own.get("stopped", True)), "" if brand_fresh else "the order ledger is missing, stale or invalid")
    return out


BRAND_STORE_ID = "0"       # the Ads script reports the brand campaign's spend as google_perf store_id 0
BRAND_QUALIFIED_KEY = "brand"   # return_ledger.json qualified_enquiries["brand"]: the CRM's qualified enquiries attributed to the brand campaign (reported only)


def brand_verdict(armed: bool, ledger_fresh: bool, brand_orders: int, perf_by_store, pause_at_eur: float, class_stopped: bool, why: str = "") -> dict:
    """The own-name campaign (class A) stops when its class limit is reached, and is paused at min(EUR 13.50, class limit) of Google spend (or
    an unreadable amount) with no ORDER tied to it. Enquiries, Ads 'conversions' and the CRM's qualified count never unlock it. An order ledger
    that is missing, stale or invalid counts as no order, so the pause applies (fail closed)."""
    v = {"cost_eur": None, "orders": 0, "pause_at_eur": round(pause_at_eur, 2), "pause": False, "reason": ""}
    if not armed:
        return v
    perf = perf_by_store or {}
    row = perf.get(0) if 0 in perf else perf.get(BRAND_STORE_ID)
    cost = _spend((row or {}).get("cost"))
    orders = brand_orders if ledger_fresh else 0
    v["cost_eur"], v["orders"] = cost, orders
    if class_stopped:
        v["pause"] = True
        v["reason"] = "own-name class limit reached: no room left in its share or under the ceiling"
    elif orders == 0 and (cost is None or cost >= pause_at_eur):
        spent = "an unreadable amount" if cost is None else "EUR %.2f" % cost
        v["pause"] = True
        v["reason"] = ("brand campaign: %s spent with no order (pause at EUR %.2f; enquiries and Ads conversions do not count)"
                       % (spent, pause_at_eur)) + ("" if ledger_fresh else "; order ledger unavailable (%s), counted as no order" % (why or "no fresh record"))
    return v


def apply_to_decisions(decisions: list[dict], verdict: dict, google_account: str | None = None) -> int:
    """Take products out of the advertised set when the Google account is halted, or when the product itself is paused.
    Returns how many were included before. Never sets include to True."""
    google_account = google_account or verdict.get("google_account") or DEFAULTS["google_account"]
    google_halted = google_account in verdict.get("halted_accounts", []) or bool(verdict.get("global_halt"))
    generic_off = not verdict.get("generic_search_allowed")   # R22: product and category campaigns are never cleared by default
    paused = set(verdict.get("paused_store_ids", []))
    n = 0
    for d in decisions:
        if not d.get("include"):
            continue
        n += 1
        if generic_off:
            d["include"] = False
            d.setdefault("reasons", []).append("R22: generic and product search is not cleared (brand exact-match only)")
        elif google_halted:
            d["include"] = False
            d.setdefault("reasons", []).append("10-to-1 stop: account halted")
        elif str(d.get("store_id")) in paused:
            d["include"] = False
            d.setdefault("reasons", []).append("10-to-1 stop: spend at the pause limit with no qualified enquiry")
    return n


def meta_halted(verdict: dict, meta_account: str | None = None) -> bool:
    """True when the Meta catalogue must publish verified ads-off rows: the account is halted, or a global stop (not armed, budget, end date,
    unreadable data) applies even though Meta has no ledger entry of its own."""
    meta_account = meta_account or verdict.get("meta_account") or DEFAULTS["meta_account"]
    return (bool(verdict.get("global_halt")) or meta_account in verdict.get("halted_accounts", [])
            or not verdict.get("generic_search_allowed"))   # R22: no Meta catalogue unless the controller clears it


def _demo() -> int:
    """Dry run on test data: the money rules fire once each. Nothing is read from or written to any account."""
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    cfg = {"tranche_start_utc": (now - timedelta(days=3)).isoformat(), "committed_pre_seed_eur": 8.93, "committed_through": "2026-12-01"}
    zero_meta = {"spend_total_eur": 0, "spend_today_eur": 0}

    def led(g_total=10, g_today=2, orders=(), **kw):
        return {"updated_utc": now.isoformat(), "accounts": {"google_envision": {"spend_total_eur": g_total, "spend_today_eur": g_today},
                                                             "meta_envision": zero_meta}, "orders": list(orders), "qualified_enquiries": {}, **kw}

    def order(oid, cls="own_name", gbp=1000.0, days=40, method="bank", click=None, **kw):
        return {"order_id": oid, "ad_class": cls, "click_id": click or ("clk-" + oid), "paid_utc": (now - timedelta(days=days + 2)).isoformat(),
                "delivered_utc": (now - timedelta(days=days)).isoformat(), "payment_method": method, "margin_gbp": gbp, "store_id": "0", **kw}

    cases = [
        ("healthy: EUR 10 + EUR 8.93 billed, ceiling EUR 75, brand EUR 5 with no order yet", cfg, led(), 10, {"0": {"cost": 5.0}}),
        ("rule: not armed (no start date)", {k: v for k, v in cfg.items() if k != "tranche_start_utc"}, led(), 10, {}),
        ("rule: ceiling EUR 75 reached: nothing more is allowed", cfg, led(), 66.07, {}),
        ("rule: GBP 1,000 bank-transfer margin delivered 40 days ago counts 90% x 1.10 -> ceiling EUR 99", cfg, led(orders=[order("A")]), 10, {}),
        ("rule: the same margin on a card, 40 days: not matured (120 days), ceiling stays EUR 75", cfg, led(orders=[order("A", method="card")]), 10, {}),
        ("rule: a reversed order never counts", cfg, led(orders=[order("A", reversed_utc=now.isoformat())]), 10, {}),
        ("rule: an order without a click id counts zero", cfg, led(orders=[{**order("A"), "click_id": ""}]), 10, {}),
        ("rule: the same order id twice makes the ledger invalid", cfg, led(orders=[order("A"), order("A")]), 10, {}),
        ("rule: spend above the ceiling (late reversal) halts everything", cfg, led(), 80, {}),
        ("rule: own-name class at EUR 13.50 with no order pauses the campaign", cfg, led(), 20, {"0": {"cost": 13.6}}),
        ("rule: the same with an order: it keeps running until its EUR 15 share is used", cfg, led(orders=[order("A", days=1)]), 20, {"0": {"cost": 13.6}}),
        ("rule: a product at EUR 13.50 with no order pauses (enquiries never unlock it)", cfg, led(qualified_enquiries={"222": 5}), 40,
         {"111": {"cost": 14.0}, "222": {"cost": 14.0}, "333": {"cost": 12.0}}),
        ("rule: daily cap EUR 5 (stops at 90% = EUR 4.50)", cfg, led(g_today=4.6), 20, {}),
        ("rule: a brand term that is not the store name halts everything", {**cfg, "brand_exact_terms": ["envision connect toner"]}, led(), 10, {}),
        ("rule: stale ledger fails closed", cfg, led(updated_utc=(now - timedelta(hours=9)).isoformat()), 10, {}),
    ]
    for title, c, ledger, spend, perf in cases:
        v = evaluate(c, ledger, spend, perf, now)
        print(f"{title}\n  EUR spend={v['total_spend_eur']} ceiling={v['ceiling_eur']} halt_at={v['halt_at_eur']} reservations={v['reservations']} "
              f"brand_exact_allowed={v['brand_exact_allowed']} brand_pause={v['brand']['pause']} halted={v['halted_accounts']} paused_products={v['paused_store_ids']}")
        for name, a in v["accounts"].items():
            if a["reasons"]:
                print(f"  {name}: {'; '.join(a['reasons'])}")
    return 0


if __name__ == "__main__":
    sys.exit(_demo() if "--demo" in sys.argv else 2)
