"""Set Prices EU routes (founder 2026-11-23): every combination of country of purchase -> country of origin -> country of supply.

    python set_prices.py eu [--execute --stamp <backup>] [--refresh-amazon]

Routes (purchase = the supplier's country; origin = the selling entity: Envision Connect B.V., NL; supply = the delivery country):
  EU -> NL -> UK      the UK price (set_prices.price_product, 20% VAT as a cost, the flat-rate VAT share): unchanged, not this module.
  EU/NL -> NL -> NL   the NL price (set_prices.price_nl, VAT-neutral): unchanged, not this module.
  EU -> NL -> EU      this module: the 25 other EU members.
  UK -> NL -> EU      this module (the same 25), a UK supplier exported to the EU.

Founder decisions 2026-11-23:
  - B2B only outside the UK and the NL: the store sells to a VIES-verified business in the delivery country (reverse charge, no VAT
    charged, no OSS needed); nothing can be bought for delivery there otherwise (envision-nl-price.php, EU section). So the price is
    ex VAT and is what the buyer pays.
  - VAT the B.V. cannot reclaim on its NL return is a COST: the purchase VAT when the supplier is in the delivery country (a domestic
    purchase there) and the import VAT when a UK supplier delivers to an EU member other than the NL. founder_vat_rule.rate_for(buyer
    NL, destination, supplier) is the rate (the one implementation of the founder's sheet formula); 0% (intra-EU) is VAT-neutral.
    Import VAT is charged on the goods and the delivery; customs duty on UK goods is priced at 0 (founder 2026-11-14) and flagged.

Ceiling (a business buyer reclaims VAT, so it compares net prices): the lower of Amazon.de and, where Keepa has it (FR 4, IT 8, ES 9), the
delivery country's own Amazon, each without its own VAT, in GBP, minus a one-day headroom. Every required market must have a fresh price
(Codex PR 371 R1 #5): one missing or stale market holds the country. Delivery is DHL from the NL, included in the price per piece at the
MOQ; the proof uses DHL totals to EU_REFERENCE_POSTCODE[cc], and the store refuses an order whose real DHL total for the buyer's address
exceeds the reference total the price was proven on (the map carries those totals; Codex R1 #8).

Never lose money, proven on what the store will accept: every quantity a buyer can order (the live orderable minimum to the published
maximum, else STOCK_CAP_MOQS x that minimum; the store refuses more), at the base price and under the ladder discount in force over each
range (including a break at or below the minimum, Codex R1 #2), clears the never-lose floor for EVERY supplier that could fill some
quantity of each segment (the cheapest-real-cost offer with stock >= q, at each stock transition), with that supplier's route VAT
(Codex R1 #1), and the DHL total at the segment top over its bottom.

Inputs must be current (Codex R1 #3): the item carries no source problems, every offer used has an observation time and the EUR->GBP
rate its own; every EUR offer is costed at that one current rate (Codex R2 #2). An approval expires EU_APPROVAL_HOURS after the run that
wrote it, and never later than EU_VALID_HOURS after its OLDEST input; `eu --recheck` (hourly, no DHL calls) re-proves each approved price
on current offers, FX and Amazon with the reference DHL totals in the map, renews what still holds and drops what does not (R2 #4).
A re-check never renews past the map's deadline: EU_VALID_HOURS after the successful daily run that proved it. Any failure or refusal of
the daily run or a re-check (a source, store or DHL outage, a SystemExit from a staging step or a write guard, the real-price factor, or a
backup that cannot be verified) clears every live approval it can reach (Codex R3 #1, R4 #1); `eu --invalidate` does only that, for the
daily task to call when it stops before the EU stage. An approval it cannot reach still lapses at its own valid_until (at most
EU_APPROVAL_HOURS), which the store checks at every price and checkout; the receipt then says the store could not be reached.

Store: one meta key, envision_eu_prices = {v, valid_until (unix), fp (the store state proven on: price, MOQ fields, maximum, ladder,
tier mode, fixed rules, weight and dimensions), top (the proven maximum per order), prices {CC: {price_ex, ship_unit_ex, dhl {segment
top: reference DHL total}}}, utc}. Every active product gets a map on each run; an unprovable one gets an empty, expired map that
clears yesterday's approval (Codex R1 #4). The store sells only while valid_until has not passed and fp still matches the product.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable

import founder_vat_rule
import moq_sync
import pricing_engine as pe
import set_prices as sp
import set_prices_check as spc

EU_META_KEY = "envision_eu_prices"
EU_VALID_HOURS = 26                  # no approval outlives its OLDEST input (offers, FX, Amazon) by more than this
EU_APPROVAL_HOURS = 3                # ...nor the run that wrote it: the hourly re-check renews it, a missed one lets it lapse (R2 #4)
EU_REFRESH_DAYS = 1.0                # headroom horizon: the price itself is set once a day
EU_MIN_LIFE_H = 2                    # an approval that would lapse sooner than this is not written (held)
EU_FORMAT_VERSION = 1

# Delivery countries this module prices: every EU member except the NL (the NL price has its own engine).
EU_DESTINATIONS = tuple(sorted(founder_vat_rule.EU_MEMBERS - {"NL"}))

# DHL reference delivery addresses (capital-city centres), the counterpart of the UK EC1A 1BB and the NL 1012 JS.
EU_REFERENCE_POSTCODE = {
    "AT": "1010", "BE": "1000", "BG": "1000", "CY": "1010", "CZ": "110 00", "DE": "10115", "DK": "1050", "EE": "10111",
    "ES": "28001", "FI": "00100", "FR": "75001", "GR": "105 57", "HR": "10000", "HU": "1051", "IE": "D02 X285", "IT": "00184",
    "LT": "01103", "LU": "1111", "LV": "1050", "MT": "VLT 1117", "PL": "00-001", "PT": "1100-148", "RO": "010011", "SE": "111 20",
    "SI": "1000", "SK": "811 01",
}

# Amazon marketplaces Keepa covers in the EU (EUR) and where their price lives on the item. Every other member uses Amazon.de.
KEEPA_EU_DOMAINS = {"DE": 3, "FR": 4, "IT": 8, "ES": 9}
AMAZON_KEYS = {"DE": ("amazon_de", "signals_de"), "FR": ("amazon_fr", "signals_fr"), "IT": ("amazon_it", "signals_it"),
               "ES": ("amazon_es", "signals_es")}


def vat_rate(code: str) -> Decimal:
    return Decimal(founder_vat_rule.STANDARD_RATE[code].rstrip("%")) / 100


def parse_utc(value: Any) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


# --------------------------------------------------------------------------------------------------------- the route ----

def route_vat(supplier_cc: str, dest: str) -> dict[str, Any]:
    """The VAT the B.V. carries as a cost on purchase country -> NL -> dest (B2B, reverse-charged sale): founder_vat_rule.rate_for
    (buyer NL, destination, supplier). An unknown supplier country is treated as the delivery country (the dearest case)."""
    q = (supplier_cc or "").strip().upper()
    q = "UK" if q == "GB" else q
    known = q in founder_vat_rule.EU_MEMBERS or q == "UK"
    rate_text, why = founder_vat_rule.rate_for("NL", dest, q if known else dest)
    rate = Decimal(str(rate_text).rstrip("%")) / 100 if rate_text else vat_rate(dest)
    route = f"{q if known else '??'} -> NL -> {dest}"
    if rate == 0:
        return {"route": route, "rate": Decimal(0), "on_freight": False, "duty_flag": False, "why": why,
                "treatment": "intra-EU reverse charge: VAT-neutral"}
    if q == "UK":
        return {"route": route, "rate": rate, "on_freight": True, "duty_flag": True, "why": why,
                "treatment": f"import VAT {rate * 100:.4g}% in {dest} on goods and delivery: a cost (B.V. not registered there); duty 0"}
    return {"route": route, "rate": rate, "on_freight": False, "duty_flag": False, "why": why,
            "treatment": f"{dest} VAT {rate * 100:.4g}% on a purchase inside {dest}: a cost (B.V. not registered there)"}


def offer_goods(offer: dict[str, Any]) -> tuple[Decimal, Decimal]:
    """(real cost, VAT-on-goods base) per unit of an offer via the one cost model (floor_inputs.cost2_and_vat_base, VD = 1).
    Every offer here is bought into an EU customer market: EU-supplier offers carry VAT on Buy (PR 957); a UK-supplier
    offer is an EU import, so its import VAT is on Buy too (coordinator ruling 2026-12-12)."""
    basis = offer["basis"]
    return sp.cost2_and_vat_base(offer["cost"], market=sp.basis_market(basis), factor=basis["factor"], imported=True)


def unit_net(real_cost: Decimal, price_ex: Decimal, freight_unit: Decimal, vat: dict[str, Any],
             vat_base: Decimal | None = None) -> Decimal:
    """Net per unit before handling on an EU B2B sale: the buyer pays price_ex (reverse charge); the B.V. pays the real cost, the
    delivery, the payment fee, the returns reserve and any VAT route_vat makes a cost - charged on vat_base (PR 957), else the real cost."""
    goods_base = real_cost if vat_base is None else vat_base
    vat_cost = vat["rate"] * (goods_base + (freight_unit if vat["on_freight"] else 0))
    return price_ex - real_cost - freight_unit - vat_cost - pe.PAY_FEE_ON_INC * price_ex - pe.RESERVE_ON_EX * price_ex


def amazon_ceiling(item: dict[str, Any], dest: str, fx: Decimal, now: datetime | None = None
                   ) -> tuple[Decimal | None, dict[str, str], datetime | None]:
    """(the lowest net Amazon price a business in dest can buy at, in GBP; the workings; the oldest observation used). Amazon.de always
    counts (it sells across the EU) and so does the destination's own Amazon when Keepa has it: BOTH must be fresh, else None."""
    seen: dict[str, str] = {}
    nets: list[Decimal] = []
    times: list[datetime] = []
    for market in (("DE", dest) if dest in KEEPA_EU_DOMAINS and dest != "DE" else ("DE",)):
        obs = item.get(AMAZON_KEYS[market][0])
        problem = sp.amazon_de_problem(obs, now)
        moment = parse_utc((obs or {}).get("observed_utc"))
        if problem or moment is None:
            seen[market] = problem or "no observation time"
            continue
        net = sp.round2(sp.dec(obs["price_inc_vat"]) / (1 + vat_rate(market)) * fx)
        seen[market], nets, times = str(net), nets + [net], times + [moment]
    if len(nets) != len(seen):
        return None, seen, None
    return min(nets), seen, min(times)


# ------------------------------------------------------------------------------------------- what the store accepts ----

def tier_state(meta: dict[str, Any]) -> tuple[dict[int, Decimal], str] | None:
    """({break qty: fraction off}, why) for the store's tier rules, or None for a form this module cannot prove (fixed-price rules, a
    mode other than percentage, malformed values)."""
    rules, fixed, mode = meta.get(sp.TIER_PERCENT_KEY), meta.get("_fixed_price_rules"), meta.get(sp.TIER_TYPE_KEY)
    if fixed not in (None, "", [], {}):
        return None
    if rules in (None, "", [], {}):
        return {}, str(mode or "")
    if not isinstance(rules, dict) or mode != "percentage":
        return None
    out: dict[int, Decimal] = {}
    for k, v in rules.items():
        qty, pct = moq_sync.whole_moq(str(k)), sp.dec(v)
        if not qty or pct is None or not Decimal(0) < pct < 100:
            return None
        out[qty] = pct / 100
    return out, "percentage"


def size_fp(product: dict[str, Any]) -> dict[str, str]:
    dims = product.get("dimensions") or {}
    return {"weight": str(product.get("weight") or ""), "length": str(dims.get("length") or ""), "width": str(dims.get("width") or ""),
            "height": str(dims.get("height") or "")}


def store_state(product: dict[str, Any]) -> dict[str, Any] | None:
    """The quantities and discounts the store will serve, and the fingerprint the store checks: None when the product is not on sale
    (no price), cannot be bought (enquiry only), or carries tier rules this module cannot prove."""
    meta = spc.product_meta(product)
    low = spc.live_orderable_low(product)
    price = sp.dec(product.get("regular_price"))
    tiers = tier_state(meta)
    if not low or not price or price <= 0 or tiers is None or sp.role_tier_rules_present(product):   # role tiers: never proven (R2 #3)
        return None
    ladder, mode = tiers
    maximum = moq_sync.whole_moq(str(meta.get(sp.MAX_ORDER_KEY) or ""))
    top = max(low, maximum or sp.STOCK_CAP_MOQS * low)
    fp = {"regular_price": str(sp.round2(price)), "ff_price_ex_ship": str(meta.get(sp.META_PRICE_EX_SHIP) or ""),
          "ff_ship_unit_ex": str(meta.get(sp.META_SHIP_UNIT) or ""),
          "ff_moq": str(meta.get("ff_moq") or ""), "min": str(meta.get("_wcmmq_min_qty") or ""),
          "enable": str(meta.get("_wcmmq_enable") or ""), "max": str(meta.get(sp.MAX_ORDER_KEY) or ""), "tier_type": mode,
          "ladder": {str(k): format(v * 100, "f").rstrip("0").rstrip(".") for k, v in sorted(ladder.items())},
          "global_unique_id": str(product.get("global_unique_id") or "")} | size_fp(product)
    bounds = [low] + sorted(b for b in ladder if low < b <= top)

    def in_force(q: int) -> Decimal:   # the tier plugin applies the deepest break at or below the quantity (Codex R1 #2)
        at = [b for b in ladder if b <= q]
        return ladder[max(at)] if at else Decimal(0)
    ranges = [(a, (bounds[i + 1] - 1) if i + 1 < len(bounds) else top, in_force(a)) for i, a in enumerate(bounds)]
    return {"low": low, "top": top, "ranges": ranges, "fp": fp}


def segment_tops(state: dict[str, Any]) -> list[int]:
    return sorted({b for lo, hi, _d in state["ranges"] for _a, b in sp.quantity_segments(lo, hi)} | {state["low"]})


def fillers(usable: list[dict[str, Any]], a: int, b: int, memo: dict[Any, Any] | None = None) -> list[dict[str, Any]] | None:
    """Every offer that would fill some quantity in [a, b]: for EACH q, the cheapest real cost whose stock covers q and which q can be
    bought from (its minimum order value reached at q: Codex R2 #1), or None when some quantity in it has no supplier at all."""
    key = (id(usable), a, b)
    if memo is not None and key in memo:
        return memo[key]
    found: dict[int, dict[str, Any]] | None = {}
    for q in range(a, b + 1):
        o = next((x for x in usable if x["stock"] >= q and sp.qty_fits(x, q)), None)
        if o is None:
            found = None
            break
        found[id(o)] = o
    out = list(found.values()) if found is not None else None
    if memo is not None:
        memo[key] = out
    return out


def proven(ex: Decimal, ship: Decimal, state: dict[str, Any], usable: list[dict[str, Any]], quotes: dict[int, Decimal | None],
           dest: str) -> bool:
    """Every quantity the store accepts, at the discount in force over its range, clears the never-lose floor for every supplier that
    could fill it (with that supplier's route VAT) and the DHL total at the segment top over its bottom."""
    shelf = ex + ship
    for lo, hi, delta in state["ranges"]:
        goods = ex - delta * shelf
        if goods <= 0:
            return False
        for a, b in sp.quantity_segments(lo, hi):
            who, total = fillers(usable, a, b, state.setdefault("_fillers", {})), quotes.get(b)
            if who is None or total is None:
                return False
            for offer in who:
                real, base = offer_goods(offer)
                net = unit_net(real, goods, total / a, route_vat(offer["supplier_cc"], dest), vat_base=base)
                if not pe.floor_ok(net, a, shelf * (1 - delta)):
                    return False
    return True


# --------------------------------------------------------------------------------------------------------- the price ----

def eu_offers(item: dict[str, Any], now: datetime, fx: Decimal | None = None) -> list[dict[str, Any]]:
    """Usable, current offers for an EU sale, cheapest real cost first: EU and UK distributors at their compulsory factors, each with
    an observation no older than EU_VALID_HOURS. A EUR offer is costed at fx (the one current rate the ceiling uses), never at its own
    cached conversion (Codex R2 #2): without fx it is left out; a GBP offer keeps its price. An offer with a cost rule (Qogita's UK
    account, VAT reclaimed by Envision UK) is left out, as it is for the NL. An item whose sources report a problem has none."""
    if item.get("problems"):
        return []
    out = []
    for o in sp.candidate_offers(item):
        offer = o.get("offer") or {}
        seen = parse_utc(offer.get("observed_utc"))
        currency, shown = str(offer.get("currency") or "").upper(), sp.dec(offer.get("price"))
        if (sp.offer_problem(o) or o["basis"].get("rule") or o["basis"].get("location") not in ("EU", "UK") or seen is None
                or not timedelta(0) <= now - seen <= timedelta(hours=EU_VALID_HOURS)):
            continue
        if currency == "EUR":
            if fx is None or shown is None or shown <= 0:
                continue
            o = o | {"cost": sp.round2(shown * fx)}
        elif currency != "GBP":
            continue
        cc = str(offer.get("country") or "").strip().upper()
        out.append(o | {"supplier_cc": cc or ("UK" if o["basis"]["location"] == "UK" else ""), "seen": seen})
    return sorted(out, key=lambda o: o["cost"] * o["basis"]["factor"])


def current_fx(item: dict[str, Any], now: datetime) -> tuple[Decimal | None, datetime | None]:
    """GBP per EUR: the most recent current conversion among the item's EUR offers (every EUR offer is then costed at it), with its
    window anchor; (None, None) when no current rate exists. Legacy rates: current for EU_VALID_HOURS after their observation, and the
    anchor IS the observation. A versioned FX-store rate (PRICING_FX_SOURCE=store, which sets fx_valid_until = as-of + the store's own
    staleness limit) is current from its as-of until that deadline, and its anchor is the deadline minus EU_VALID_HOURS, so every
    approval window ends no later than the store deadline. The true as-of stays on the supplier block (fx_observed_utc)."""
    listed = item.get("offers") if isinstance(item.get("offers"), list) else item.get("offers_considered")
    best: tuple[Decimal | None, datetime | None] = (None, None)
    window = timedelta(hours=EU_VALID_HOURS)
    for offer in [x for x in (listed or []) if isinstance(x, dict)] + [item.get("supplier") or {}]:
        eur, gbp = sp.dec(offer.get("price")), sp.dec(offer.get("price_gbp"))
        seen = parse_utc(offer.get("fx_observed_utc") or offer.get("observed_utc"))
        stored = bool(offer.get("fx_valid_until"))
        deadline = parse_utc(offer.get("fx_valid_until")) if stored else None   # unparseable store deadline: never current
        current = seen is not None and (deadline is not None and seen <= now <= deadline if stored
                                        else timedelta(0) <= now - seen <= window)
        anchor = deadline - window if deadline is not None else seen
        if (str(offer.get("currency") or "").upper() == "EUR" and eur and gbp and eur > 0 and current
                and (best[1] is None or anchor > best[1])):
            best = (gbp / eur, anchor)
    return best


def price_dest(item: dict[str, Any], state: dict[str, Any], usable: list[dict[str, Any]], quotes: dict[int, Decimal | None],
               dest: str, fx: tuple[Decimal | None, datetime | None], prior: dict[str, float], now: datetime) -> dict[str, Any]:
    """The B2B price for delivery to dest: the discount below the net Amazon ceiling with the highest expected profit whose price is
    proven over everything the store accepts (proven()). Held, with the reason, when anything is missing."""
    out: dict[str, Any] = {"dest": dest, "verdict": "hold", "reason": ""}
    rate, fx_seen = fx
    if rate is None:
        return out | {"reason": "no current EUR->GBP rate on the offers"}
    amz, workings, amz_seen = amazon_ceiling(item, dest, rate, now)
    out["amazon_net"] = workings
    if amz is None:
        return out | {"reason": "a required Amazon market has no fresh price"}
    q = state["low"]
    total_q = quotes.get(q)
    first = next((o for o in usable if o["stock"] >= q and sp.qty_fits(o, q)), None)
    if total_q is None or first is None:
        return out | {"reason": f"no DHL quote to {dest} or no offer for {q} units"}
    sig = item.get(AMAZON_KEYS["DE"][1]) or {}
    h = pe.headroom(amz, sig.get("sigma_daily"), EU_REFRESH_DAYS) if sig.get("sigma_daily") is not None else sp.HEADROOM_INC
    ship = sp.ship_unit_for(total_q, q)
    vat = route_vat(first["supplier_cc"], dest)
    single = max(int(o.get("max_order_qty") or o["stock"] or 0) for o in usable)
    best: tuple[float, dict[str, Any]] | None = None
    for d in pe.UNDERCUT_GRID:
        ex = sp.floor2(amz * (1 - Decimal(str(d))) - h - ship)
        if ex <= 0 or not proven(ex, ship, state, usable, quotes, dest):
            continue
        shelf = ex + ship
        real, base = offer_goods(first)
        net = unit_net(real, ex, total_q / q, vat, vat_base=base)
        d_eff = float(1 - shelf / amz)
        value = pe.expected_profit(d_eff, q, shelf, net, prior, single)
        if best is None or value > best[0] + 1e-9:
            best = (value, {"price_ex": str(ex), "ship_unit_ex": str(ship), "shelf_ex": str(shelf), "discount": str(round(d_eff, 4)),
                            "margin_unit": str(sp.round2(net)), "margin_total": str(sp.round2(pe.order_net(net, q)))})
    oldest = min([amz_seen, fx_seen] + [o["seen"] for o in usable])
    out |= {"amazon_net_gbp": str(amz), "headroom": str(h), "dhl_total_moq": str(total_q), "moq": q, "route": vat["route"],
            "vat": {k: (str(v) if isinstance(v, Decimal) else v) for k, v in vat.items()},
            "valid_until": int(min(oldest + timedelta(hours=EU_VALID_HOURS), now + timedelta(hours=EU_APPROVAL_HOURS)).timestamp())}
    if best is None:
        return out | {"reason": f"no discount clears the {pe.MIN_NET_PCT * 100:.0f}% net floor over every quantity the store accepts"}
    if out["valid_until"] < int((now + timedelta(hours=EU_MIN_LIFE_H)).timestamp()):
        return out | {"reason": "its inputs are too old to approve a price that lasts"}
    dhl = {str(b): str(quotes[b]) for b in segment_tops(state)}
    return out | best[1] | {"verdict": "price", "expected_profit_per_enquiry": round(best[0], 4), "dhl": dhl}


def clear_map(now: datetime) -> dict[str, Any]:
    """An empty, already-expired map: it replaces yesterday's approval for a product that cannot be proven today (Codex R1 #4)."""
    return {"v": EU_FORMAT_VERSION, "valid_until": 0, "deadline": 0, "fp": {}, "top": 0, "prices": {},
            "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}


def eu_map(state: dict[str, Any], results: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
    """The envision_eu_prices value: only the priced countries, the fingerprint, the proven maximum, the reference DHL totals and the
    expiry (the earliest of the priced countries' input-based expiries); a clear map when nothing is priced."""
    priced = [r for r in results if r["verdict"] == "price"]
    if not priced:
        return clear_map(now)
    return {"v": EU_FORMAT_VERSION, "valid_until": min(r["valid_until"] for r in priced), "fp": state["fp"], "top": state["top"],
            "deadline": int((now + timedelta(hours=EU_VALID_HOURS)).timestamp()),   # no re-check renews past it (Codex R3 #1)
            "prices": {r["dest"]: {"price_ex": r["price_ex"], "ship_unit_ex": r["ship_unit_ex"], "dhl": r["dhl"]} for r in priced},
            "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}


def price_product(item: dict[str, Any], product: dict[str, Any], quotes_for: Callable[[str, list[int]], dict[int, Decimal | None]],
                  prior: dict[str, float], now: datetime) -> dict[str, Any]:
    """Every EU destination for one product: {store_id, results, map}; the map clears any earlier approval when nothing is proven."""
    state = store_state(product)
    if state is None:
        return {"store_id": product.get("id"), "results": [], "map": clear_map(now), "reason": "not on sale, enquiry only or unsupported tiers"}
    fx = current_fx(item, now)
    usable = eu_offers(item, now, fx[0])
    tops = segment_tops(state)
    results = [price_dest(item, state, usable, quotes_for(cc, tops), cc, fx, prior, now) if usable
               else {"dest": cc, "verdict": "hold", "reason": "no current usable EU or UK offer"} for cc in EU_DESTINATIONS]
    return {"store_id": product.get("id"), "results": results, "map": eu_map(state, results, now)}


# ------------------------------------------------------------------------------------------- the hourly re-check ----

def recheck_map(item: dict[str, Any] | None, product: dict[str, Any], old: dict[str, Any] | None, now: datetime) -> dict[str, Any] | None:
    """Codex R2 #4: re-prove an approved map on current offers, FX and Amazon with the reference DHL totals it carries (no DHL call),
    keep each country whose price still holds, and renew the approval for EU_APPROVAL_HOURS. Anything else clears the map: the product
    changed since it was proven (fingerprint or maximum), its inputs are gone or stale, or no country holds. None: nothing to re-check
    (no live approval). Never adds a country or changes a price (assert_recheck)."""
    if not isinstance(old, dict) or not old.get("prices") or int(old.get("valid_until") or 0) <= int(now.timestamp()):
        return None
    state = store_state(product)
    if item is None or state is None or state["fp"] != old.get("fp") or state["top"] != old.get("top"):
        return clear_map(now)
    rate, fx_seen = current_fx(item, now)
    usable = eu_offers(item, now, rate)
    if rate is None or not usable:
        return clear_map(now)
    sig = item.get(AMAZON_KEYS["DE"][1]) or {}
    kept: dict[str, Any] = {}
    seen = [fx_seen] + [o["seen"] for o in usable]
    for cc, entry in sorted(old["prices"].items()):
        ex, ship = sp.dec(entry.get("price_ex")), sp.dec(entry.get("ship_unit_ex"))
        quotes = {int(k): sp.dec(v) for k, v in (entry.get("dhl") or {}).items()}
        amz, _w, amz_seen = amazon_ceiling(item, cc, rate, now)
        if ex is None or ship is None or amz is None or not quotes:
            continue
        h = pe.headroom(amz, sig.get("sigma_daily"), EU_REFRESH_DAYS) if sig.get("sigma_daily") is not None else sp.HEADROOM_INC
        if ex + ship > amz - h or not proven(ex, ship, state, usable, quotes, cc):
            continue
        kept[cc], seen = entry, seen + [amz_seen]
    until = min(int(min(min(seen) + timedelta(hours=EU_VALID_HOURS), now + timedelta(hours=EU_APPROVAL_HOURS)).timestamp()),
                int(old.get("deadline") or 0))
    if not kept or until < int((now + timedelta(hours=EU_MIN_LIFE_H)).timestamp()):
        return clear_map(now)
    return old | {"valid_until": until, "prices": kept, "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}


def assert_recheck(old: dict[str, Any] | None, new: dict[str, Any], now: datetime) -> None:
    """A re-check may only renew or narrow an approval: the same fingerprint, maximum and prices (a subset of the countries, each
    entry unchanged) for at most EU_APPROVAL_HOURS, or clear it. It never adds a country or changes a price."""
    if new == clear_map(now) or (not new["prices"] and new["valid_until"] == 0):
        return
    if (not isinstance(old, dict) or new.get("fp") != old.get("fp") or new.get("top") != old.get("top") or new.get("v") != old.get("v")
            or new.get("deadline") != old.get("deadline") or new["valid_until"] > int(old.get("deadline") or 0)
            or any(old.get("prices", {}).get(cc) != entry for cc, entry in new["prices"].items())
            or new["valid_until"] > int((now + timedelta(hours=EU_APPROVAL_HOURS)).timestamp())):
        raise SystemExit("refused: a re-check may only renew or narrow an approved EU map")


# -------------------------------------------------------------------------------------------------------- the store ----

MAP_KEYS = {"v", "valid_until", "deadline", "fp", "top", "prices", "utc"}
PRICE_KEYS = {"price_ex", "ship_unit_ex", "dhl"}


def assert_eu_only(payload: dict[str, Any]) -> None:
    """The EU stage writes exactly one meta key per product, envision_eu_prices, as an eu_map JSON object string, and nothing else."""
    if set(payload) != {"update"}:
        raise SystemExit("refused: only batch updates are sent")
    for item in payload["update"]:
        meta = item.get("meta_data")
        if (set(item) != {"id", "meta_data"} or not isinstance(meta, list) or len(meta) != 1 or not isinstance(meta[0], dict)
                or set(meta[0]) != {"key", "value"} or meta[0]["key"] != EU_META_KEY or not isinstance(meta[0]["value"], str)):
            raise SystemExit(f"refused: the EU stage sends only {EU_META_KEY}")
        value = json.loads(meta[0]["value"])
        prices = value.get("prices") if isinstance(value, dict) else None
        if (not isinstance(value, dict) or set(value) != MAP_KEYS or not isinstance(prices, dict)
                or any(cc not in EU_DESTINATIONS or not isinstance(p, dict) or set(p) != PRICE_KEYS or (sp.dec(p["price_ex"]) or 0) <= 0
                       or sp.dec(p["ship_unit_ex"]) is None or not isinstance(p["dhl"], dict) or not p["dhl"]
                       or any(sp.dec(t) is None or sp.dec(t) <= 0 for t in p["dhl"].values()) for cc, p in prices.items())
                or (prices and (not isinstance(value["top"], int) or value["top"] < 1))):
            raise SystemExit(f"refused: {EU_META_KEY} must be the eu_map shape with positive prices for EU destinations only")


def write_eu(session: Any, api: str, maps: dict[int, dict[str, Any]]) -> list[int]:
    """Write each product's EU map and read it back; returns the ids whose read-back differs."""
    bad: list[int] = []
    items = [{"id": pid, "meta_data": [{"key": EU_META_KEY, "value": json.dumps(m, sort_keys=True)}]} for pid, m in maps.items()]
    for start in range(0, len(items), moq_sync.BATCH_CAP):
        chunk = items[start:start + moq_sync.BATCH_CAP]
        payload = {"update": chunk}
        assert_eu_only(payload)
        resp = session.post(f"{api}/products/batch", json=payload, timeout=180)
        resp.raise_for_status()
        back = session.get(f"{api}/products", params={"include": ",".join(str(i["id"]) for i in chunk), "per_page": moq_sync.BATCH_CAP,
                                                      "_fields": "id,meta_data"}, timeout=120)
        back.raise_for_status()
        held = {int(p["id"]): spc.product_meta(p).get(EU_META_KEY) for p in back.json()}
        bad += [i["id"] for i in chunk if held.get(int(i["id"])) != i["meta_data"][0]["value"]]
    return bad


def attach_amazon(inputs: list[dict[str, Any]], refresh: bool) -> dict[str, Any]:
    import set_prices_keepa  # noqa: PLC0415

    got = {"DE": set_prices_keepa.attach_amazon_de(inputs, sp.KEEPA_DIR, refresh=refresh)}
    for market, domain in KEEPA_EU_DOMAINS.items():
        if market != "DE":
            got[market] = set_prices_keepa.attach_amazon_domain(inputs, sp.KEEPA_DIR, domain, *AMAZON_KEYS[market], refresh=refresh)
    return got


def invalidate(rows: list[dict[str, Any]], now: datetime) -> tuple[int, str | None]:
    """Codex R3 #1: clear every live EU approval among these products (a failed run must not leave yesterday's prices orderable).
    Clearing only narrows, so it needs no backup. Returns (maps cleared, the error if the store itself could not be reached)."""
    try:
        session, api = moq_sync.woo()
        maps: dict[int, dict[str, Any]] = {}
        for product in sp.fetch_store_by_sku(session, api, [r["sku"] for r in rows]):
            try:
                held = json.loads(str(spc.product_meta(product).get(EU_META_KEY) or "null"))
            except ValueError:
                held = {"prices": {"?": 1}}   # unreadable: clear it too
            if isinstance(held, dict) and held.get("prices"):
                maps[int(product["id"])] = clear_map(now)
        bad = write_eu(session, api, maps) if maps else []
        return len(maps) - len(bad), (f"read back failed for {bad}" if bad else None)
    except Exception as exc:  # noqa: BLE001 - the store is unreachable too: the approvals lapse at their own valid_until
        return 0, type(exc).__name__


def failed(mode: str, args: Any, rows: list[dict[str, Any]], exc: BaseException) -> tuple[dict[str, Any], int]:
    now = datetime.now(timezone.utc)
    receipt: dict[str, Any] = {"step": "set_prices", "mode": mode, "error": type(exc).__name__, "detail": str(exc)[:200],
                               "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    if getattr(args, "execute", False):
        cleared, why = invalidate(rows, now)
        receipt |= {"invalidated": cleared, "invalidate_error": why}
    return receipt, 1


def run_recheck(args: Any, rows: list[dict[str, Any]]) -> tuple[dict[str, Any], int]:
    try:
        return _run_recheck(args, rows)
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - any outage or refusal: clear what can be reached (Codex R3 #1, R4 #1)
        return failed("eu_recheck", args, rows, exc)


def _run_recheck(args: Any, rows: list[dict[str, Any]]) -> tuple[dict[str, Any], int]:
    """The hourly re-check: re-prove every live approval on current inputs and the map's own DHL totals, then renew, narrow or clear
    it. No DHL call, no Keepa fetch, no new price; it only ever renews or removes approvals, so it needs no backup."""
    now = datetime.now(timezone.utc)
    inputs, source = sp.load_inputs([r["ean13"] for r in rows if r.get("ean13")], sp.active_feed(), False)
    attach_amazon(inputs, refresh=False)
    fresh = {i.get("ean13"): i for i in inputs}
    session, api = moq_sync.woo()
    store = {int(p["id"]): p for p in sp.fetch_store_by_sku(session, api, [r["sku"] for r in rows])}
    maps: dict[int, dict[str, Any]] = {}
    for row in rows:
        product = store.get(int(row["store_id"]))
        if not product:
            continue
        try:
            old = json.loads(str(spc.product_meta(product).get(EU_META_KEY) or "null"))
        except ValueError:
            old = None
        new = recheck_map(fresh.get(row.get("ean13")), product, old, now)
        if new is not None:
            assert_recheck(old, new, now)
            maps[int(row["store_id"])] = new
    receipt: dict[str, Any] = {"step": "set_prices", "mode": "eu_recheck", "inputs": source, "active": len(rows), "rechecked": len(maps),
                               "renewed": sum(1 for m in maps.values() if m["prices"]), "cleared": sum(1 for m in maps.values() if not m["prices"]),
                               "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    if not getattr(args, "execute", False) or not maps:
        return receipt, 0
    bad = write_eu(session, api, maps)
    if bad:   # unknown state after a failed read-back: clear those products
        write_eu(session, api, {pid: clear_map(now) for pid in bad})
    return {**receipt, "mode": "eu_recheck_execute", "written": len(maps), "read_back_failures": bad}, 1 if bad else 0


def run_eu(args: Any) -> tuple[dict[str, Any], int]:
    factor_problem = sp.real_price_factor_problem()
    if factor_problem:   # refused before any I/O: with the private factors missing or invalid nothing can be priced, and no live approval is touched
        return {"step": "set_prices", "mode": "eu", "refused": [factor_problem]}, 2
    moq_sync.moq_load_env()
    rows, problems = spc.active_rows(spc.load_receipts(), spc.read_json)
    if not rows:   # unreadable receipts hide which products hold approvals: a failure, not a quiet skip (Codex R4 witness)
        return ({"step": "set_prices", "mode": "eu", "skipped": "no product priced by Set Prices", "receipt_problems": problems[:5]},
                1 if problems else 0)
    if getattr(args, "invalidate", False):   # the daily task stopped before the EU stage: clear every live approval (Codex R4 #1)
        now = datetime.now(timezone.utc)
        cleared, why = invalidate(rows, now) if getattr(args, "execute", False) else (0, None)
        return ({"step": "set_prices", "mode": "eu_invalidate", "execute": bool(getattr(args, "execute", False)), "invalidated": cleared,
                 "invalidate_error": why, "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}, 1 if why else 0)
    if getattr(args, "recheck", False):
        return run_recheck(args, rows)
    try:
        return _run_daily(args, rows)
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - any outage or refusal (a staging SystemExit too): clear (R3 #1, R4 #1)
        return failed("eu", args, rows, exc)


def _run_daily(args: Any, rows: list[dict[str, Any]]) -> tuple[dict[str, Any], int]:
    inputs, source = sp.load_inputs([r["ean13"] for r in rows if r.get("ean13")], sp.active_feed(), False)
    keepa = attach_amazon(inputs, refresh=bool(getattr(args, "refresh_amazon", False)))
    fresh = {i.get("ean13"): i for i in inputs}
    session, api = moq_sync.woo()
    store = {int(p["id"]): p for p in sp.fetch_store_by_sku(session, api, [r["sku"] for r in rows])}
    now = datetime.now(timezone.utc)
    prior = pe.DEMAND_PRIORS["standard"]
    quoter = sp.QuoteClient()
    try:
        out_rows = []
        for row in rows:
            pid = int(row["store_id"])
            product, item = store.get(pid), fresh.get(row.get("ean13"))
            if not product:
                out_rows.append({"store_id": pid, "results": [], "map": None, "reason": "not in the store"})
                continue
            if not item:   # still on the store: clear any earlier approval (Codex R1 #4)
                out_rows.append({"store_id": pid, "results": [], "map": clear_map(now), "reason": "no fresh inputs"})
                continue
            value = spc.base_price_ex(product) or Decimal(0)

            def quotes_for(cc: str, qs: list[int], pid: int = pid, value: Decimal = value) -> dict[int, Decimal | None]:
                return quoter.quotes(pid, value, qs, {"country": cc, "postcode": EU_REFERENCE_POSTCODE[cc]})
            out_rows.append(price_product(item, product, quotes_for, prior, now))
    finally:
        quoter.close()
    receipt: dict[str, Any] = {"step": "set_prices", "mode": "eu", "inputs": source, "active": len(rows),
                               "products_priced": sum(1 for r in out_rows if (r["map"] or {}).get("prices")),
                               "products_cleared": sum(1 for r in out_rows if r["map"] is not None and not r["map"]["prices"]),
                               "country_prices": sum(1 for r in out_rows for x in r["results"] if x["verdict"] == "price"),
                               "keepa": keepa, "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    (sp.OUT / f"eu_{now.strftime('%Y%m%dT%H%M%SZ')}.json").write_text(json.dumps({"receipt": receipt, "rows": out_rows}, indent=1,
                                                                                default=str), encoding="utf-8")
    if not getattr(args, "execute", False):
        return receipt, 0
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, args.stamp):
            # no backup: no new price is published, and no old approval may outlive a run that could not re-prove it (Codex R4 #1)
            cleared, why = invalidate(rows, now)
            return {**receipt, "refused": ["no verified backup under --stamp"], "invalidated": cleared, "invalidate_error": why}, 2
        maps = {int(r["store_id"]): r["map"] for r in out_rows if r["map"] is not None}
        bad = write_eu(session, api, maps)
        if bad:   # a write that did not read back leaves an unknown approval: clear those products (Codex R4 witness)
            write_eu(session, api, {pid: clear_map(now) for pid in bad})
        purge = live_ops.purge(client)["verdict"]
    finally:
        client.close()
    return ({**receipt, "mode": "eu_execute", "backup": args.stamp, "written": len(maps), "read_back_failures": bad, "purge": purge},
            1 if bad or purge != "PASS" else 0)
