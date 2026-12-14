"""Envision pricing engine v3: the "never lose money" layer under Set Prices (founder 2026-11-22: "build your new pricing strategy
to never lose money ... use all possible price setting and demand & supply algorithms").

Pure functions (Decimal money, no I/O except load_keepa_record). set_prices.py calls them; nothing here writes anywhere.

What it adds to the founder's cost rule (actual supplier price, 20% import VAT on it and on freight, the flat-rate VAT share of the price incl. VAT to HMRC):
  * every order's other costs: payment fees (2% of what the customer pays), a returns + chargeback reserve (4% of the ex-VAT price:
    the FIN_VAT_Rules_Matrix's 3.3% + 0.7%) and handling (GBP 5 an order);
  * a net-margin floor that every priced row must clear after ALL costs (5%: the VAT Link sheet's Approve line);
  * the supplier band: every executable offer within 2% of the cheapest landed cost is pooled, priced at the band's HIGHEST cost
    (so whichever supplier fills the order the margin holds); MOQ and published stock = the largest single supplier's stock (one
    supplier fills an order line; WooCommerce decrements the stock per order, so every later order still fits it);
  * statistical headroom under the chosen Amazon line: z * sigma * sqrt(refresh interval) * Amazon price, sigma from the Keepa Buy Box
    history (never below the old GBP 0.50);
  * shadow demand/supply/competition pricing (Lerner markup from a segment elasticity prior, inventory-clearing scarcity price),
    recorded on every plan row but NOT applied until the founder switches it on (APPLY_DEMAND_PRICING).
"""
from __future__ import annotations

try:
    from scripts.t2x_envision.private_factors import get_factor, PrivateFactorsError
except ModuleNotFoundError:  # direct script invocation
    from private_factors import get_factor, PrivateFactorsError
_PRIVATE_NAMES = {'FLAT_RATE_VAT': 'flat_rate_vat'}
def __getattr__(name):
    if name in _PRIVATE_NAMES:
        value = get_factor(_PRIVATE_NAMES[name])
        return value
    raise AttributeError(name)

def _private_value(name):
    return globals()[name] if name in globals() else __getattr__(name)


import json
import math
import statistics
from datetime import datetime, timedelta, timezone
from decimal import MAX_EMAX, MIN_EMIN, ROUND_CEILING, Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Any

TWO = Decimal("0.01")
UK_VAT = Decimal("0.20")
PAY_FEE_ON_INC = Decimal("0.02")         # card / PayPal / Klarna blend on what the customer pays (measure and replace)
RESERVE_ON_EX = Decimal("0.04")          # returns 3.3% + chargebacks 0.7% (FIN_VAT_Rules_Matrix Constants 9-10)
HANDLING_PER_ORDER = Decimal("5")        # quote, invoice, booking, admin per order (founder 2026-11-24: GBP 5)
MIN_NET_PCT = Decimal("0.05")            # net after ALL costs >= 5% of the shelf price ex VAT (VAT Link APPROVE_PCT)
BAND_DELTA = Decimal("0.02")             # offers within 2% of the cheapest landed cost are pooled
Z_HEADROOM = 1.645                       # one-sided 95%: chance the Amazon price falls through our margin before the next refresh
REFRESH_DAYS = 1.0 / 24                  # the hourly run
HEADROOM_MIN = Decimal("0.50")           # the old fixed headroom stays the minimum
HEADROOM_MAX_SHARE = 0.03                # never more than 3% of the Amazon price
SIGMA_DAYS = 90                          # Buy Box history window for the volatility
APPLY_DEMAND_PRICING = False             # shadow until the founder switches it on (elasticity priors are uncalibrated)
QOGITA_RULE = "qogita_uk_reclaim"
KEEPA_EPOCH = datetime(2011, 1, 1, tzinfo=timezone.utc)
CSV_BUY_BOX_SHIPPING = 18
STAT_SALES_RANK, STAT_COUNT_NEW = 3, 11


def money_up(value: Decimal) -> Decimal:
    return value.quantize(TWO, rounding=ROUND_CEILING)


# ------------------------------------------------------------------------------------------------------------ order costs ----

def order_costs(price_inc: Decimal, vat: Decimal = UK_VAT) -> Decimal:
    """Per-unit costs that scale with the sale: payment fee on the VAT-inclusive price + returns/chargeback reserve on the ex-VAT price."""
    return PAY_FEE_ON_INC * price_inc + RESERVE_ON_EX * price_inc / (1 + vat)


def floor_ok(net_unit_after_ship: Decimal, moq: int, shelf_ex: Decimal) -> bool:
    """The never-lose rule: after delivery, fees, reserve and this order's handling, each unit nets at least MIN_NET_PCT of its shelf
    price ex VAT."""
    if moq < 1 or shelf_ex <= 0:
        return False
    return net_unit_after_ship - HANDLING_PER_ORDER / Decimal(moq) >= MIN_NET_PCT * shelf_ex


def strategy_floor(lot_cost: Decimal, q: int, vat: Decimal, deduction: Decimal,
                   minimum_gp: Decimal, margin: Decimal, methods: dict[str, dict[str, Any]], *,
                   quote_currency: str | None = None, settlement_currency: str | None = None) -> dict[str, Any]:
    """Concept 8.1 with GP Calculator Sale1 deduction; shown bank-transfer price.

    No settings or intermediate coefficients leave this function. A single impossible
    offered method makes the whole offer infeasible. This does not enable surcharges.
    """
    values = (lot_cost, vat, deduction, minimum_gp, margin)
    if (q < 1 or not methods or any(not x.is_finite() or x < 0 for x in values)
            or deduction >= 1 or margin >= 1):
        return {"floor": None, "reason": "invalid_floor_inputs", "binding_method": None}
    candidates = []
    for name, method in methods.items():
        s, phi, fixed = (Decimal(str(method[k])) for k in ("s", "phi", "f"))
        if any(not x.is_finite() or x < 0 for x in (s, phi, fixed)):
            return {"floor": None, "reason": "invalid_method", "binding_method": name}
        if s != 0:
            return {"floor": None, "reason": "checkout_fee_refused", "binding_method": name}
        if quote_currency != settlement_currency:
            extra = method.get("fx_phi")
            if extra is None:
                return {"floor": None, "reason": "fx_cost_unconfirmed", "binding_method": name}
            extra = Decimal(str(extra))
            if not extra.is_finite() or extra < 0:
                return {"floor": None, "reason": "invalid_method", "binding_method": name}
            phi += extra
        a = (1 + s) * (_ex_vat(1 - deduction, vat) - phi)
        b = (1 + s) * (_ex_vat((1 - deduction) * (1 - margin), vat) - phi)
        if min(a, b) <= 0:
            return {"floor": None, "reason": "nonpositive_denominator", "binding_method": name}
        cost = lot_cost + fixed
        candidates.extend([((minimum_gp + cost) / (q * a), name, "gp"),
                           (cost / (q * b), name, "margin")])
    price, name, constraint = max(candidates, key=lambda c: c[0])
    return {"raw_floor": price, "floor": money_up(price), "binding_method": name, "binding_constraint": constraint, "reason": None}


def strategy_grid(min_pct: Decimal | None = None, max_pct: Decimal | None = None) -> tuple[float, ...]:
    """Founder 0–5% subset; the runner's broader grid remains unchanged."""
    if min_pct is None or max_pct is None:
        return ()  # settings must be supplied by version
    return tuple(d for d in UNDERCUT_GRID if min_pct <= Decimal(str(d)) * 100 <= max_pct)


def order_net(net_unit_after_ship: Decimal, moq: int) -> Decimal:
    """Net profit of one MOQ order after handling."""
    return net_unit_after_ship * moq - HANDLING_PER_ORDER


def price_inc_for_margin(unit_cost: Decimal, margin: Decimal, vat: Decimal = UK_VAT) -> Decimal | None:
    """The price incl. VAT at which a unit nets `margin` of its ex-VAT price, all costs in. unit_cost = everything that does not scale
    with the price (cost incl. unrecoverable VAT, delivery incl. import VAT, handling per unit). Under the flat-rate VAT scheme:
    net = I - FLAT_RATE x I - fees(I) - reserve(I) - unit_cost = margin x I / (1 + vat)  ->  I = unit_cost / k."""
    k = 1 - _private_value("FLAT_RATE_VAT") - PAY_FEE_ON_INC - (RESERVE_ON_EX + margin) / (1 + vat)
    return money_up(unit_cost / k) if k > 0 else None


# ------------------------------------------------------------------------------------------------------------ supplier band ----

def build_band(usable: list[dict[str, Any]], delta: Decimal = BAND_DELTA) -> dict[str, Any] | None:
    """Pool the executable offers within `delta` of the cheapest landed cost into one candidate. usable = set_prices candidate offers
    with no offer_problem, cheapest landed first. Only offers with the same cost basis and no pack size / seller minimum pool (Qogita
    and any offer with a minimum order value stay single). None when fewer than two offers qualify.

    The band is priced at its HIGHEST cost and its MOQ and published stock are the LARGEST single supplier's stock (an order line is
    filled by one supplier: no split shipments, no double minimum order values). Publishing the band's summed stock would let the store
    sell a later order no single remaining supplier can fill (Codex full QA P1: 62/23/10 units, a 62 order, then 33). WooCommerce
    decrements the published stock per order, so every order still fits that supplier; the hourly re-price rebuilds the band from
    fresh ITScope stock, falling back to the next members when the largest runs low."""
    if not usable:
        return None
    first = usable[0]
    basis = first.get("basis") or {}
    if basis.get("rule") == QOGITA_RULE or first.get("landed") is None:
        return None

    def poolable(o: dict[str, Any]) -> bool:
        b = o.get("basis") or {}
        offer = o.get("offer") if isinstance(o.get("offer"), dict) else {}
        return (b.get("location") == basis.get("location") and b.get("rule") == basis.get("rule") and o.get("landed") is not None
                and o["landed"] <= first["landed"] * (1 + delta) and not offer.get("mov_gbp") and not offer.get("unit")
                and (o.get("stock") or 0) > 0)

    members = [o for o in usable if poolable(o)]
    if len(members) < 2:
        return None
    top = max(members, key=lambda o: o["landed"])
    biggest = max(members, key=lambda o: o["stock"])
    names = [str((o.get("offer") or {}).get("name") or (o.get("offer") or {}).get("supplier") or "") for o in members]
    offer = dict(first.get("offer") or {}) | {"name": f"supplier band ({len(members)} offers within {delta * 100:.0f}%)",
                                               "band_members": names, "mov_gbp": None, "unit": None}
    member_costs = sorted((o["cost"], int(o["stock"])) for o in members)   # (cost, stock), cheapest first: band_cost_for()
    return {"offer": offer, "basis": basis, "cost": top["cost"], "member_costs": member_costs, "landed": top["landed"], "stock": biggest["stock"],
            "display_stock": int(biggest["stock"]), "max_order_qty": int(biggest["stock"]), "band": True,
            "band_size": len(members)}


def band_cost_for(band: dict[str, Any], q: int) -> Decimal | None:
    """The cost an order of q units from a band really carries: one supplier fills it, so the cheapest member whose own stock covers q.
    None for a single offer (no member list)."""
    members = band.get("member_costs")
    if not members:
        return None
    return next((cost for cost, stock in members if stock >= q), band["cost"])


# ------------------------------------------------------------------------------------------------------------ Keepa signals ----

def keepa_time(minutes: int) -> datetime:
    return KEEPA_EPOCH + timedelta(minutes=int(minutes))


def buy_box_daily(record: dict[str, Any], now: datetime, days: int = SIGMA_DAYS) -> list[float]:
    """Daily Buy Box price incl. shipping (pence) over the last `days`, last observation carried forward. Keepa csv[18] is
    [time, price, shipping] triplets; a negative price means no Buy Box (skipped)."""
    raw = ((record.get("csv") or [])[CSV_BUY_BOX_SHIPPING:CSV_BUY_BOX_SHIPPING + 1] or [None])[0] or []
    points = []
    for i in range(0, len(raw) - 2, 3):
        t, price, ship = raw[i], raw[i + 1], raw[i + 2]
        if price is None or price < 0:
            continue
        points.append((keepa_time(t), float(price) + float(max(ship or 0, 0))))
    if not points:
        return []
    start = now - timedelta(days=days)
    series, last, j = [], None, 0
    for d in range(days + 1):
        day_end = start + timedelta(days=d + 1)
        while j < len(points) and points[j][0] < day_end:
            last = points[j][1]
            j += 1
        if last is not None and day_end > start:
            series.append(last)
    return series


def daily_sigma(series: list[float]) -> float | None:
    """Standard deviation of daily log changes; None when fewer than 10 usable days."""
    rets = [math.log(b / a) for a, b in zip(series, series[1:]) if a > 0 and b > 0]
    return statistics.pstdev(rets) if len(rets) >= 10 else None


def headroom(amazon_inc: Decimal, sigma: float | None, refresh_days: float = REFRESH_DAYS) -> Decimal:
    """How far inside the Amazon line to price so a normal move of the Amazon price before the next refresh (one-sided 95%) does not
    break the promise: z x sigma x sqrt(dt) x A, capped at 3% of A, and never below GBP 0.50 (the minimum wins)."""
    if sigma is None or amazon_inc <= 0:
        return HEADROOM_MIN
    h = Decimal(str(Z_HEADROOM * sigma * math.sqrt(refresh_days))) * amazon_inc
    return money_up(max(min(h, amazon_inc * Decimal(str(HEADROOM_MAX_SHARE))), HEADROOM_MIN))


def amazon_signals(record: dict[str, Any] | None, now: datetime) -> dict[str, Any]:
    """Demand, competition and volatility signals from a saved Keepa product (the hourly refresh writes it). Missing -> {}."""
    if not record:
        return {}
    stats = record.get("stats") or {}
    cur = stats.get("current") or []

    def at(i: int) -> int | None:
        return cur[i] if len(cur) > i and isinstance(cur[i], int) and cur[i] >= 0 else None

    drops30, drops90 = stats.get("salesRankDrops30"), stats.get("salesRankDrops90")
    monthly = record.get("monthlySold")
    units30 = max([v for v in (monthly, drops30, (drops90 / 3) if isinstance(drops90, (int, float)) and drops90 >= 0 else None)
                   if isinstance(v, (int, float)) and v >= 0] or [0])
    series = buy_box_daily(record, now)
    return {"sales_rank": at(STAT_SALES_RANK), "offers_new": at(STAT_COUNT_NEW),
            "offers_fba": stats.get("offerCountFBA") if isinstance(stats.get("offerCountFBA"), int) else None,
            "offers_fbm": stats.get("offerCountFBM") if isinstance(stats.get("offerCountFBM"), int) else None,
            "buy_box_sellers": len(stats.get("buyBoxStats") or {}) or None,
            "units_30d": float(units30), "monthly_sold": monthly if isinstance(monthly, int) and monthly >= 0 else None,
            "rank_drops_30": drops30, "rank_drops_90": drops90,
            "sigma_daily": daily_sigma(series), "bb_days": len(series),
            "bb_avg90_pence": (stats.get("avg90") or [None] * 19)[CSV_BUY_BOX_SHIPPING] if len(stats.get("avg90") or []) > 18 else None}


def load_keepa_record(directory: Path, asin: str | None, domain: int = 2) -> dict[str, Any] | None:
    """The saved Keepa product (keepa_system.OUT_DIR/<asin>_<domain>.json), or None."""
    if not asin:
        return None
    path = Path(directory) / f"{asin}_{domain}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return (data.get("products") or [data])[0] if isinstance(data, dict) and "products" in data else data


# ------------------------------------------------------------------------------------------------------------ demand pricing ----

# ------------------------------------------------------------------------------------------------------------ optimiser ----
# Founder 2026-11-22: "GBP 250 per order is not a rule set in stone ... even undercutting Amazon by 10% isn't a fixed rule ... build the
# pricing logic to maximise MOQ sales. Each product can have its own rules." For each product the optimiser picks the discount below
# Amazon (d) and the MOQ (q) that maximise the expected contribution per qualified buyer enquiry:
#     E(d, q) = conversion(d) x [ net_unit x E[min(Q, cap) ; Q >= q]  -  handling x P(Q >= q) ]
# subject to the never-lose floor at q (floor_ok). Q = the units a trade buyer needs: lognormal around a median order value
# (B2B IT orders), so a lower MOQ captures more buyers and a deeper discount converts more of them, at a lower margin per unit.
# conversion(d) = P(a qualified buyer orders from us rather than Amazon) = logistic in the discount, centred on the segment's
# half-conversion discount. These are PRIORS (documented, conservative); the logged enquiry -> quote -> order outcomes replace them.
DEMAND_PRIORS = {
    "commodity": {"d_half": 0.07, "slope": 0.025, "order_value_median": 900.0, "sigma": 1.0},   # many sellers: price decides
    "standard": {"d_half": 0.04, "slope": 0.025, "order_value_median": 900.0, "sigma": 1.0},
    "scarce": {"d_half": 0.01, "slope": 0.02, "order_value_median": 900.0, "sigma": 1.0},       # availability decides
}
UNDERCUT_GRID = (0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10, 0.12, 0.15)   # discount below Amazon incl. VAT
MOQ_GRID = (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200, 300, 500)


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def conversion(d: float, prior: dict[str, float]) -> float:
    """P(a qualified trade buyer orders from us) at a discount d below Amazon incl. VAT (logistic prior)."""
    return 1 / (1 + math.exp(-(d - prior["d_half"]) / prior["slope"]))


def demand_tail(q: int, price_ex: float, prior: dict[str, float], cap: int | None) -> tuple[float, float]:
    """(P(Q >= q), E[min(Q, cap) ; Q >= q]) for the buyer's need Q ~ lognormal(ln(order value median / price), sigma)."""
    if price_ex <= 0 or q < 1:
        return 0.0, 0.0
    mu, s = math.log(prior["order_value_median"] / price_ex), prior["sigma"]
    zq = (math.log(q) - mu) / s
    p_at_least = 1 - _phi(zq)
    mean = math.exp(mu + s * s / 2)
    if cap is not None and cap <= q:
        return p_at_least, cap * p_at_least
    if cap is None:
        return p_at_least, mean * _phi(s - zq)
    zc = (math.log(cap) - mu) / s
    return p_at_least, mean * (_phi(s - zq) - _phi(s - zc)) + cap * (1 - _phi(zc))


def expected_profit(d: float, q: int, shelf_ex: Decimal, net_unit: Decimal, prior: dict[str, float], cap: int | None) -> float:
    """Expected contribution per qualified enquiry at discount d and MOQ q (see the block comment). Buyers who need more than q pay the
    same per-unit price; their delivery per unit is lower than the q-unit allowance they pay, so the estimate is conservative."""
    p_at_least, units = demand_tail(q, float(shelf_ex), prior, cap)
    return conversion(d, prior) * (float(net_unit) * units - float(HANDLING_PER_ORDER) * p_at_least)


SEGMENTS = {   # |elasticity| priors (Lerner markup = 1/|e|); replaced by fitted values from quote wins/losses
    "commodity": 16.0,   # many sellers: 6.25% markup
    "standard": 10.0,    # 10%
    "scarce": 7.0,       # 14.3%
}
REPLENISH_WEEKS = 2.0


def segment(sig: dict[str, Any], distributors: int, supply: int | None) -> tuple[str, float | None]:
    """(segment, market weeks of cover). Competition and supply depth decide the segment:
      scarce    - at most 2 distributors hold stock, or at most 2 new offers on Amazon;
      commodity - 10+ new offers on Amazon and 5+ distributors with stock;
      standard  - everything else.
    Market weeks of cover = all distributors' stock / Amazon's weekly sell-through (Keepa monthly sold or sales-rank drops): reported,
    not used to set the segment, because Amazon's market demand is not our demand (our own sell-through is logged to replace it)."""
    weekly = (sig.get("units_30d") or 0) / (30 / 7)
    cover = (supply / weekly) if supply is not None and weekly > 0 else None
    offers = sig.get("offers_new")
    if distributors <= 2 or (offers is not None and offers <= 2):
        return "scarce", cover
    if offers is not None and offers >= 10 and distributors >= 5:
        return "commodity", cover
    return "standard", cover


def demand_price(sig: dict[str, Any], distributors: int, supply: int | None, unit_cost: Decimal, floor_inc: Decimal | None,
                 cap_inc: Decimal, our_weekly_demand: float | None = None) -> dict[str, Any]:
    """Shadow price: the Lerner price for the segment's elasticity, raised to the inventory-clearing price when OUR expected demand over
    the replenishment time exceeds the supply we can buy (only once our own sell-through is measured: our_weekly_demand), clipped to
    [never-lose floor, Amazon cap]. Recorded on the plan row; applied only if APPLY_DEMAND_PRICING."""
    seg, cover = segment(sig, distributors, supply)
    eps = SEGMENTS[seg]
    m_star = max(MIN_NET_PCT, Decimal(str(round(1 / eps, 4))))
    p_star = price_inc_for_margin(unit_cost, m_star)
    p_scarce = None
    if p_star is not None and supply and our_weekly_demand and our_weekly_demand * REPLENISH_WEEKS > supply:
        p_scarce = money_up(p_star * Decimal(str((our_weekly_demand * REPLENISH_WEEKS / supply) ** (1 / eps))))
    want = max([p for p in (p_star, p_scarce) if p is not None] or [cap_inc])
    rec = min(max(want, floor_inc or want), cap_inc)
    return {"segment": seg, "elasticity_prior": eps, "markup_target": str(m_star), "weeks_cover": round(cover, 1) if cover is not None else None,
            "price_inc_lerner": str(p_star) if p_star is not None else None, "price_inc_scarcity": str(p_scarce) if p_scarce else None,
            "price_inc_recommended": str(rec), "floor_inc": str(floor_inc) if floor_inc is not None else None, "cap_inc": str(cap_inc),
            "applied": APPLY_DEMAND_PRICING}

# ------------------------------------------------------------------------------------------------------------ v4 (2026-11-23) ----
# Founder 2026-11-23: "build points 1 to 6 based on the rules I gave you and already 'Built & live'". Every v4 rule sits INSIDE the
# live rules: the never-lose floor (floor_ok) and the Amazon ceiling still bound every price; v4 only chooses within them.

# 1. Demand x supply. The optimiser maximises expected profit over the replenishment horizon, not per enquiry alone. Our expected trade
#    demand over the horizon = Amazon UK's units in that time (Keepa monthly sold / sales-rank drops, amazon_signals.units_30d) x
#    CAPTURE_SHARE. When the units we would sell at a candidate (discount d, MOQ q) exceed every distributor's stock together, only that
#    stock can be sold, so the candidate's value is scaled by supply / demand (capacity-constrained pricing: Gallego & van Ryzin 1994).
#    A scarce, fast-selling product therefore keeps a smaller discount; a plentiful one competes as before. Unconstrained, the choice is
#    unchanged (demand volume scales every candidate alike). CAPTURE_SHARE is a prior: the learning log (pricing_learning.py) replaces it.
CAPTURE_SHARE = 0.05


def horizon_market_units(sig: dict[str, Any]) -> float | None:
    """Trade units demanded of us over REPLENISH_WEEKS at full conversion: Amazon UK weekly units x weeks x CAPTURE_SHARE."""
    weekly = (sig.get("units_30d") or 0) / (30 / 7)
    return weekly * REPLENISH_WEEKS * CAPTURE_SHARE if weekly > 0 else None


def capacity_factor(d: float, q: int, shelf_ex: Decimal, prior: dict[str, float], cap: int | None, market_units: float | None,
                    supply: int | None) -> tuple[float, float | None]:
    """(value scale in (0, 1], the units we expect to sell over the horizon at (d, q)). 1 when demand or supply is unknown."""
    if not market_units or not supply or supply <= 0 or shelf_ex <= 0:
        return 1.0, None
    mu, s = math.log(prior["order_value_median"] / float(shelf_ex)), prior["sigma"]
    enquiries = market_units / math.exp(mu + s * s / 2)          # buyers = units / mean units a buyer needs
    _p, units = demand_tail(q, float(shelf_ex), prior, cap)
    ours = enquiries * conversion(d, prior) * units
    return (min(1.0, supply / ours) if ours > 0 else 1.0), ours


# 2. The Netherlands. Envision Connect B.V. is VAT registered in the NL (standard VAT, no flat-rate scheme). The founder VAT rule
#    (scripts/cloud/founder_vat_rule.rate_for, the founder's sheet formula, ruling 2026-08-12) gives the VAT on the purchase: NL supplier
#    -> NL = 21% ("if we buy within NL and sell within NL we pay VAT and charge VAT", founder 2026-11-23); another EU supplier -> NL = 0%
#    (intra-EU reverse charge). VAT paid on the purchase is reclaimed and the NL VAT charged to the buyer is paid over, so VAT nets to nil
#    in the margin: net = price ex VAT - real cost - delivery - fees - reserve (handling per order in floor_ok). The real cost is still
#    the shown price x the compulsory real-price factor (compulsory). The ceiling is Amazon.de (Keepa has no Amazon.nl): its price without German VAT, with Dutch VAT,
#    converted to GBP: what a Dutch buyer pays there.
NL_VAT = Decimal("0.21")   # founder_vat_rule.STANDARD_RATE["NL"]
DE_VAT = Decimal("0.19")   # founder_vat_rule.STANDARD_RATE["DE"]: Amazon.de prices include it
KEEPA_DE_DOMAIN = 3


def nl_unit_net(real_cost: Decimal, price_ex: Decimal, freight_unit: Decimal, vat: Decimal = NL_VAT) -> Decimal:
    """Net per unit for an NL sale before handling: VAT-neutral (reclaimed on the purchase, paid over on the sale)."""
    price_inc = price_ex * (1 + vat)
    return price_ex - real_cost - freight_unit - PAY_FEE_ON_INC * price_inc - RESERVE_ON_EX * price_ex


def amazon_nl_inc(amazon_de_inc_gbp: Decimal) -> Decimal:
    """Amazon.de's price as a Dutch buyer pays it, in GBP: without German VAT, with Dutch VAT."""
    return amazon_de_inc_gbp / (1 + DE_VAT) * (1 + NL_VAT)


# 4a. Volume ladder (replaces the store's fixed Terms 3.3 steps, which the floor cannot always honour). Breaks at LADDER_MULTIPLES x MOQ;
#     each break passes on the delivery saving of the bigger shipment plus LADDER_SHARE of the margin above the floor, at most
#     LADDER_MAX (Terms 3.3's largest step), in LADDER_STEP steps, and only while the floor still holds at that quantity.
LADDER_MULTIPLES = (2, 5)
LADDER_SHARE = Decimal("0.5")
LADDER_MAX = Decimal("0.10")
LADDER_STEP = Decimal("0.005")


def ladder_target(shelf_ex: Decimal, ship_unit_moq: Decimal, ship_unit_k: Decimal, net_k: Decimal, qk: int) -> Decimal:
    """The discount offered at qk before the floor test: delivery saving + LADDER_SHARE x margin above the floor, capped, stepped down."""
    if shelf_ex <= 0 or qk < 1:
        return Decimal(0)
    saving = max(Decimal(0), ship_unit_moq - ship_unit_k)
    above = max(Decimal(0), net_k - HANDLING_PER_ORDER / Decimal(qk) - MIN_NET_PCT * shelf_ex)
    target = min(LADDER_MAX, (saving + LADDER_SHARE * above) / shelf_ex)
    return (target / LADDER_STEP).to_integral_value(rounding="ROUND_FLOOR") * LADDER_STEP


# 4c. Trade ceiling: the cheapest distributor's shown (list) price ex VAT for the same quantity, the price a trade buyer with an account
#     there is quoted. Only offers whose shown price is inflated (real-price factor < 1) and whose own stock covers the order set it; a
#     Qogita price is already the real price. It is a SOFT ceiling: a price above it is still allowed (on the flat-rate VAT share a UK
#     distributor's list price is below our cost), but only buyers without that distributor account convert there, so its expected value
#     is scaled by TRADE_ACCESS_SHARE (a prior; the learning log replaces it). The optimiser also tries the price AT the ceiling, so it
#     prices at or under a distributor's list whenever that still clears the floor and is worth more.
TRADE_ACCESS_SHARE = 0.5
def trade_ceiling_ex(usable: list[dict[str, Any]], q: int = 1) -> Decimal | None:
    """The cheapest shown price among the distributors that could sell q units themselves (stock >= q), or None."""
    shown = [o["cost"] for o in usable if o.get("cost") and (o.get("basis") or {}).get("factor", 1) < 1 and (o.get("stock") or 0) >= q]
    return min(shown) if shown else None


# 4b. Learned priors. pricing_learning.py writes, per segment, the enquiries and orders logged against the discount in force. Once a
#     segment has LEARN_MIN_ORDERS orders its half-conversion discount is refitted from the observed conversion at the mean discount
#     (logistic with the prior's slope: d_half = mean d - slope x logit(conversion)), bounded to the discount grid.
LEARN_MIN_ORDERS = 30


def learned_prior(prior: dict[str, float], stats: dict[str, Any] | None) -> tuple[dict[str, float], str]:
    """(prior to use, its source). The prior unchanged until a segment has enough logged orders."""
    if not stats:
        return prior, "prior"
    enq, orders, mean_d = stats.get("enquiries") or 0, stats.get("orders") or 0, stats.get("mean_discount")
    if orders < LEARN_MIN_ORDERS or enq <= 0 or mean_d is None:
        return prior, "prior"
    rate = min(0.98, max(0.02, orders / enq))
    d_half = float(mean_d) - prior["slope"] * math.log(rate / (1 - rate))
    d_half = min(max(d_half, UNDERCUT_GRID[0]), UNDERCUT_GRID[-1])
    return prior | {"d_half": round(d_half, 4)}, f"learned ({orders} orders / {enq} enquiries)"


def _ex_vat(amount: Decimal, vat: Decimal) -> Decimal:
    """The floor kernel's existing VAT division, without rounding to money."""
    return amount / (1 + vat)


# Accepted declarations and the exact inclusive-band producer are pinned here.
# No production adapter emits these facts yet; callers supply this provenance.
AMAZON_BEAT_VAT_BASIS = {
    'amazon_price': {'accepted': ('INCL_VAT',)},
    **{name: {'accepted': ('INCL_VAT', 'EX_VAT'), 'incl_vat_sources':
              ('scripts/t2x_envision/set_prices.py:generate_strategy_bands',)}
       for name in ('band_lower', 'band_upper', 'floor')},
    **{name: {'accepted': ('AS_CHARGED', 'INCL_VAT')}
       for name in ('import_vat', 'amazon_fba_fee', 'amazon_referral_fee',
                    'amazon_dsf', 'amazon_storage_per_unit', 'dhl_inbound', 'other_duty')},
}


def pricing_utc(value):
    """Bound untrusted timestamps before UTC conversion; edge years are unknown."""
    try:
        if isinstance(value, str):
            if len(value) > 128:
                return None
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if not isinstance(value, datetime) or not 1 < value.year < 9999 or value.utcoffset() is None:
            return None
        value = value.astimezone(timezone.utc)
        return value if 1 < value.year < 9999 else None
    except (ValueError, TypeError, OverflowError):
        return None


def amazon_beat(*, market=None, product_key=None, currency=None, band_lower=None, band_upper=None,
                floor=None, amazon_price=None, amazon_fba_fee=None, amazon_referral_fee=None,
                amazon_dsf=None, amazon_storage_per_unit=None, dhl_inbound=None,
                import_vat=None, other_duty=None, now=None, amazon_max_age_hours=None,
                cost_max_age_hours=None, vat_rate=None, quantity=1, pricing_confidence_approved=False) -> dict[str, Any]:
    """Read-only qualification from per-unit VALUE facts; never fetch or persist facts.

    band_upper is the highest quotable grid price to the B2B buyer, NEVER the
    effective_ceiling (Amazon price). Both band_lower >= floor and band_upper
    plus all seven costs <= amazon_price must hold, without intermediate rounding.
    Basis declarations follow AMAZON_BEAT_VAT_BASIS. Inclusive band prices from
    the pinned strategy producer are normalized here; other band sources must
    declare EX_VAT. The price and as-charged costs are never converted.
    Each band/floor fact requires a positive integer quantity equal to the
    requested quantity (default 1). Producers copy band_quantity from
    generate_strategy_bands into each fact's quantity.
    vat_rate is a dated VALUE fact with market, rate, state, observed_at,
    confidence and source; its market must match and its age uses the cost limit.
    Money facts require amount, currency, vat_basis, state, observed_at,
    confidence, source, market and product_key. Every money fact carries
    market and product_key equal to the call's;
    product_key is a nonempty string. Band lower/upper/floor must share source,
    declared basis and vat_rate_applied (0 for reverse charge), equal to rate,
    including EX_VAT facts. import_vat is VAT on band_upper_ex, never supplier
    cost: it may exceed band_upper_ex * rate, or fall short by at most 0.01.
    Both age limits must be positive finite numeric hours no greater than 168.
    Every fact requires finite numeric confidence in (0, 1], excluding booleans.
    All freshness/future checks compare UTC instants, including across DST folds.
    UK uses GBP; EU member markets use EUR under this qualification contract.
    Missing facts default to UNKNOWN. Reasons/term names alone leave this function:
    no amounts, fees, floors, margins, golden_status or funnel_tier are emitted.
    """
    facts = dict(band_lower=band_lower, band_upper=band_upper, floor=floor,
                 amazon_price=amazon_price, amazon_fba_fee=amazon_fba_fee,
                 amazon_referral_fee=amazon_referral_fee, amazon_dsf=amazon_dsf,
                 amazon_storage_per_unit=amazon_storage_per_unit, dhl_inbound=dhl_inbound,
                 import_vat=import_vat, other_duty=other_duty)
    eu_markets = {'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE',
                  'GR', 'HU', 'IE', 'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT',
                  'RO', 'SK', 'SI', 'ES', 'SE'}
    expected_currency = ('GBP' if market == 'UK' else
                         'EUR' if isinstance(market, str) and market in eu_markets else None)
    unknown: list[str] = []

    def bounded_decimal(value):
        # Bound both magnitude and representation before deriving exact precision.
        # 1000 decimal places/digits is far beyond pricing needs, with bounded work.
        if type(value) not in (str, int, float, Decimal) or len(str(value)) > 2048:
            raise ValueError('numeric range')
        number = Decimal(str(value))
        if (not number.is_finite() or abs(number.as_tuple().exponent) > 1000
                or len(number.as_tuple().digits) > 1000 or number.adjusted() > 1000):
            raise ValueError('numeric range')
        return number

    def reject(name):
        if name not in unknown:
            unknown.append(name)

    if pricing_confidence_approved is not True:
        reject('pricing_confidence_approved')

    def check_provenance(name, fact):
        if (fact.get('direct') is not True or fact.get('authoritative') is not True
                or not isinstance(fact.get('source_id'), str) or not fact['source_id'].strip()
                or any(0xD800 <= ord(c) <= 0xDFFF for c in fact['source_id'])
                or fact.get('value_type') != 'number' or fact.get('expected_value_type') != 'number'):
            reject(name)

    if not isinstance(product_key, str) or not product_key.strip():
        reject('product_key')
    if expected_currency is None:
        reject('market')
    if expected_currency is None or currency != expected_currency:
        reject('currency')
    now = pricing_utc(now) if isinstance(now, datetime) else None
    valid_now = now is not None
    if not valid_now:
        reject('now')
    limits = {}
    for name, value in (('amazon_max_age_hours', amazon_max_age_hours),
                        ('cost_max_age_hours', cost_max_age_hours)):
        if type(value) not in (int, float, Decimal):
            reject(name)
            continue
        try:
            number = bounded_decimal(value)
        except (ValueError, InvalidOperation):
            reject(name)
            continue
        if not 0 < number <= 168:
            reject(name)
        else:
            limits[name] = number
    def check_confidence(name, fact):
        confidence = fact['confidence']
        try:
            if type(confidence) not in (int, float, Decimal) or not 0 < bounded_decimal(confidence) <= 1:
                reject(name)
        except (ValueError, InvalidOperation):
            reject(name)

    def check_freshness(name, fact, limit_name):
        try:
            observed = pricing_utc(fact['observed_at'])
            if observed is None or not valid_now:
                raise ValueError('timestamp')
            age = now - observed
            limit = limits.get(limit_name)
            # Integer microseconds keep the freshness boundary exact too.
            age_us = (age.days * 86400 + age.seconds) * 1000000 + age.microseconds
            limit_num, limit_den = limit.as_integer_ratio() if limit is not None else (0, 1)
            if limit is None or age_us < 0 or age_us * limit_den > limit_num * 3600000000:
                reject(name)
        except (ValueError, TypeError, OverflowError):
            reject(name)

    rate = None
    if (not isinstance(vat_rate, dict)
            or not {'market', 'rate', 'state', 'observed_at', 'confidence', 'source'}.issubset(vat_rate)):
        reject('vat_rate')
    else:
        check_provenance('vat_rate', vat_rate)
        if (vat_rate['state'] != 'VALUE' or vat_rate['market'] != market or not isinstance(vat_rate['source'], str)
                or not vat_rate['source'].strip() or any(0xD800 <= ord(c) <= 0xDFFF for c in vat_rate['source'])):
            reject('vat_rate')
        try:
            if type(vat_rate['rate']) not in (str, int, float, Decimal):
                raise ValueError('rate type')
            rate = bounded_decimal(vat_rate['rate'])
            if not rate.is_finite() or not 0 <= rate < 1:
                raise ValueError('rate range')
        except (ValueError, InvalidOperation):
            reject('vat_rate')
        check_confidence('vat_rate', vat_rate)
        check_freshness('vat_rate', vat_rate, 'cost_max_age_hours')

    amounts = {}
    bases = {}
    required = {'amount', 'currency', 'vat_basis', 'state', 'observed_at', 'confidence', 'source', 'market', 'product_key'}
    for name, fact in facts.items():
        if not isinstance(fact, dict) or not required.issubset(fact):
            reject(name)
            continue
        check_provenance(name, fact)
        if (fact['state'] != 'VALUE' or expected_currency is None or fact['currency'] != expected_currency
                or fact['market'] != market or fact['product_key'] != product_key):
            reject(name)
        basis = fact['vat_basis']
        rule = AMAZON_BEAT_VAT_BASIS[name]
        if basis not in rule['accepted']:
            reject(name)
        else:
            bases[name] = basis
        source = fact['source']
        if not isinstance(source, str) or not source.strip() or any(0xD800 <= ord(c) <= 0xDFFF for c in source):
            reject(name)
        else:
            if 'keepa' in source.casefold() and basis == 'EX_VAT':
                reject(name)
            if 'incl_vat_sources' in rule:
                engine_source = source in rule['incl_vat_sources']
                if (basis == 'INCL_VAT' and not engine_source) or (basis == 'EX_VAT' and engine_source):
                    reject(name)
        check_confidence(name, fact)
        value = fact['amount']
        try:
            if type(value) not in (str, int, float, Decimal):
                raise ValueError('amount type')
            amount = bounded_decimal(value)
            if not amount.is_finite() or amount < 0 or (name in ('band_lower', 'band_upper', 'floor', 'amazon_price') and amount == 0):
                raise ValueError('amount range')
            amounts[name] = amount
        except (ValueError, InvalidOperation):
            reject(name)
        check_freshness(name, fact, 'amazon_max_age_hours' if name == 'amazon_price' else 'cost_max_age_hours')
    band_names = ('band_lower', 'band_upper', 'floor')
    for name in band_names:
        fact = facts[name]
        if (type(quantity) is not int or quantity <= 0 or not isinstance(fact, dict)
                or type(fact.get('quantity')) is not int or fact['quantity'] != quantity):
            reject(name)
    applied_rates = {}
    for name in band_names:
        fact = facts[name]
        try:
            applied = bounded_decimal(fact['vat_rate_applied'])
            if not 0 <= applied < 1:
                raise ValueError('applied rate range')
            applied_rates[name] = applied
            if 'vat_rate' not in unknown and applied != rate:
                reject(name)
        except (KeyError, TypeError, ValueError, InvalidOperation):
            reject(name)
    if not any(name in unknown for name in band_names):
        first = facts['band_lower']
        if any(facts[name]['source'] != first['source']
               or bases[name] != bases['band_lower']
               or applied_rates[name] != applied_rates['band_lower'] for name in band_names):
            for name in band_names:
                reject(name)
    result = dict(result='UNKNOWN', reason='INPUT_UNKNOWN', unknown_inputs=unknown,
                  terms=[], market=market if isinstance(market, str) else None,
                  currency=currency if isinstance(currency, str) else None)
    if unknown:
        return result
    # Compare in common (1+rate) units. Multiplying BEFORE the reused division
    # makes it exact even for recurring ex-VAT decimals (e.g. 1 / 1.2). All
    # unchanged terms receive the same scale; no price or charge is converted.
    values = [*amounts.values(), rate, Decimal(1)]
    with localcontext() as ctx:
        span = max(v.adjusted() for v in values) - min(v.as_tuple().exponent for v in values) + 1
        ctx.prec = max(28, 3 * span + 10)
        ctx.Emax, ctx.Emin = MAX_EMAX, MIN_EMIN
        scale = 1 + rate
        normalized = {name: (_ex_vat(amount * scale, rate)
                            if 'incl_vat_sources' in AMAZON_BEAT_VAT_BASIS[name] and bases[name] == 'INCL_VAT'
                            else amount * scale) for name, amount in amounts.items()}
        if normalized['import_vat'] + Decimal('0.01') * scale < normalized['band_upper'] * rate:
            reject('import_vat')
            return result
        if normalized['band_lower'] > normalized['band_upper']:
            reject('band_lower')
            reject('band_upper')
            return result
        terms = [normalized[name] for name in tuple(facts)[4:]] + [normalized['band_upper']]
        above = sum(terms, Decimal(0)) > normalized['amazon_price']
    reason = ('BELOW_FLOOR' if normalized['band_lower'] < normalized['floor'] else
              'ABOVE_AMAZON' if above else 'AMAZON_BEAT')
    result.update(result='PASS' if reason == 'AMAZON_BEAT' else 'FAIL', reason=reason,
                  terms=[f'{name}: {bases[name]}' +
                         (' divided by (1+rate)' if 'incl_vat_sources' in AMAZON_BEAT_VAT_BASIS[name]
                          and bases[name] == 'INCL_VAT' else '') for name in facts])
    return result
