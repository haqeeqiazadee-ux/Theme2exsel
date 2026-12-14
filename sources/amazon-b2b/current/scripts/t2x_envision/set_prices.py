#!/usr/bin/env python3
"""Set Prices for envision-connect.com: each product's own price (delivery included) and MOQ, never above Amazon, never at a loss.

Founder rules 2026-11-22/23 (PRICING_MODE "optimise", the default; pricing_engine.py holds the engine):
  real cost   = shown supplier price x the compulsory real-price factor (EU, limited by the private maximum) / x the UK price factor (UK); Qogita UK account at cost, VAT reclaimed
  margin/unit = price_inc - real cost x (1 + VAT on cost) - the flat-rate VAT share x price_inc - DHL per unit (+20% import VAT on EU freight)
                - 2% payment fee - 4% returns/chargeback reserve;  GBP 15 handling comes off each order
  per product: the discount below Amazon and the MOQ that maximise expected contribution per qualified enquiry (optimise_offer),
  among those that net >= 5% of the shelf price ex VAT after all costs (pricing_engine.floor_ok); offers within 2% are pooled and
  priced on the dearest (one supplier fills an order). Held (enquiry only) when nothing clears the floor, or on missing data.
PRICING_MODE "legacy" keeps the 2026-11-09/19 spec (Amazon x 0.90, MOQ for GBP 250, 5% when stock is short) for its tests.
DHL quotes come from the site's own engine (envision_dhl_quote) through a wp eval-file worker over SSH; the secret stays there.

  python set_prices.py plan [--feed <xlsx>] [--sku ..] [--ean ..] [--refresh-amazon]   dry run: plan JSON + review xlsx, no writes
  python set_prices.py apply --plan <plan.json> --stamp <backup>                        store (price, stock, tracking, tier rules cleared) then sheet
  python set_prices.py check [--execute --stamp <backup>]                               re-verify with MOQ.gs's authoritative MOQ
  python -m scripts.t2x_envision.set_prices bands --plan <plan.json> --out <local-dir>   internal dry-run bands; optional --provisional-runner-basis
One JSON receipt line on stdout per run. Margin workings and the compulsory real-price factor stay in the local plan/receipt files.
"""
from __future__ import annotations

try:
    from scripts.t2x_envision.private_factors import get_factor, PrivateFactorsError
except ModuleNotFoundError:  # direct script invocation
    from private_factors import get_factor, PrivateFactorsError
_PRIVATE_NAMES = {'REAL_PRICE_FACTOR': 'real_price_factor_eu', 'MAX_REAL_PRICE_FACTOR': 'max_real_price_factor', 'UK_PRICE_FACTOR': 'uk_price_factor', 'FLAT_RATE_VAT': 'flat_rate_vat'}
def __getattr__(name):
    if name == "OUT":
        value = (Path(os.environ.get("SET_PRICES_OUT") or tempfile.gettempdir())
                 if sys.argv[1:2] == ["bands"] or Path(sys.argv[0]).name == 'h04_sources.py' else state_folder())
        globals()[name] = value
        return value
    if name == "PRODUCTS_JSON":
        value = _state_value("OUT") / "products.json"
        globals()[name] = value
        return value
    if name in _PRIVATE_NAMES:
        value = get_factor(_PRIVATE_NAMES[name])
        return value
    raise AttributeError(name)

def _private_value(name):
    return globals()[name] if name in globals() else __getattr__(name)


def _state_value(name):
    return globals()[name] if name in globals() else __getattr__(name)


import argparse
import base64
import hashlib
import json
import os
import math
import re
import shlex
import sys
import threading
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import moq_sync  # noqa: E402
import upi_keys  # noqa: E402  UPI migration M11 identity (dark until ENVISION_UPI_IDENTITY=1)
from supplier_api_offers import age_hours  # noqa: E402
import pricing_engine as pe  # noqa: E402
from pricing_provenance import input_metadata
from set_prices_sources import SOURCE_CURRENCY, FEED_CURRENCY, SOURCE_ADAPTER  # noqa: E402

sys.path.append(str(ROOT / "scripts" / "cloud"))
import founder_vat_rule  # noqa: E402  the founder's country-to-country VAT formula (ruling 2026-08-12), one implementation

def state_folder(root: Path = ROOT) -> Path:
    """One state folder (plans, receipts, the active feed) for every checkout: the daily task runs from its own worktree,
    so SET_PRICES_OUT (the environment, else <root>/.env.local) points it at the shared folder. Unset: this checkout's own."""
    value = os.environ.get("SET_PRICES_OUT", "").strip() or moq_sync.env_local_value("SET_PRICES_OUT", root)
    return Path(value) if value else root / "reports" / "t2x_envision" / "set_prices"


# State paths resolve and cache on first use; importing never discovers environment files.
WORKER = HERE / "set_prices_quote_worker.php"
REMOTE_DIR = "t2x-setprices"

# Founder 2026-11-22: "even undercutting Amazon by 10% isn't a fixed rule ... GBP 250 per order is not a rule set in stone ... build the
# pricing logic to maximise MOQ sales. Each product can have its own rules." PRICING_MODE "optimise" chooses each product's discount
# below Amazon and its MOQ (optimise_offer); the only hard rules are the never-lose floor and never above Amazon's price incl. VAT
# (UNDERCUT 0 = the ceiling the re-checks hold every price to). "legacy" = the GBP 250 / 10% passes, kept for their tests.
PRICING_MODE = "optimise"
UNDERCUT = Decimal("0")               # the ceiling: never above Amazon incl. VAT (was the fixed 10% rule)
HEADROOM_INC = Decimal("0.50")        # priced this far inside the 10% line so a penny of DHL quote drift never breaks it at check
UK_VAT = Decimal("0.20")
# Founder 2026-11-23: "the compulsory real-price factor needs to be added as a compulsory feature as the actual supplier prices are hiked up
# intentionally from sales people to make them sell at high margin". The shown supplier price is inflated; the real price we pay is
# shown x REAL_PRICE_FACTOR. That real price is the cost of goods. Founder 2026-12-12 (11 Dec EU rule) SUPERSEDES the 23 Nov VAT base:
# EU import VAT = the shown Buy x VD x rate (VD = 1 here), not 20% of the real price (cost2_and_vat_base). Compulsory: real_price_factor_problem() stops plan, apply
# and check from pricing anything while the EU factor is above MAX_REAL_PRICE_FACTOR ("the compulsory real-price factor or a lower number", founder 2026-11-22).
IMPORT_VAT = Decimal("0.20")          # MOQ.IMPORT_VAT
UK_SUPPLIER_VAT = Decimal("0.20")     # MOQ.UK_SUPPLIER_VAT: ... then + 20% UK VAT (was 13%)
# Founder 2026-11-14: Qogita is bought through our UK Qogita account for now. Qogita's price is ex VAT with shipping in it (live
# checkout: VAT a separate 20% line); that 20% UK VAT is claimed back in full, so the cost is the price itself, no import, and the
# the flat-rate VAT share comes off the sale as for every product. Matches supplier_api_offers.COST_RULE_QOGITA_UK.
COST_RULE_QOGITA_UK = "qogita_uk_reclaim"
QOGITA_UK_FACTOR = Decimal("1")
QOGITA_UK_VAT = Decimal("0")          # 20% charged by Qogita, reclaimed in full
MOQ_TARGET_GBP = Decimal("250")       # founder 2026-11-09: EU -> UK MOQ target
# Founder 2026-11-19 "always ensure we are selling at minimum 250 gbp or 5% profit", option "GBP 250, or 5% if stock is short": the MOQ
# still targets GBP 250; only when no supplier offer's stock can reach it is the product priced at the smallest quantity where each unit
# nets at least 5% of the shelf price ex VAT (price + shipping per piece), after VAT, the flat-rate VAT share and DHL delivery.
MIN_UNIT_MARGIN_PCT = Decimal("0.05")
MOQ_RULE_TARGET = "gbp250"
MOQ_RULE_PCT = "pct5_stock_short"
STOCK_SHORT_REASON = "even before shipping"   # moq_search's hold when stock x GP per unit (no shipping) < GBP 250
NO_GP_REASON = "margin per unit <= 0 before shipping"   # an offer that can make nothing: short too (stock_short counts GP <= 0)
DUTY_UNIT_GBP = Decimal(0)            # founder 2026-11-14 "Mark duty as zero. But don't mark VAT as zero": import duty is priced at
#                                       zero (no longer an open point); import VAT on cost, freight and duty is still charged in full
DUTY_NOTE = "duty priced at zero (founder 2026-11-14); import VAT included"
# A hold caused by a passing input failure, not by the product: the hourly run may keep the current price for it (set_prices_hourly.py),
# only when EVERY reason of the hold is one of these and keep_problem() finds the current price still safe on today's offer (Codex R1).
NOT_REFRESHED = "Amazon not refreshed this hour"
CEILING_PROBLEM = "the current shelf price is above the Amazon ceiling"
LEASE_MISS_KEEP_H = 4                 # controller 2026-12-02: after a Keepa lease miss a price may be kept while its last good Amazon refresh is this young
LEASE_MISS_CEILING_TOL = Decimal("0.04")   # ...judged against the Amazon ceiling with the measured hourly drift (max 4.0% in 2-3 h) as tolerance
KEEP_OFFERS = 8   # usable offers a plan row records for keep_problem()
TRANSIENT_HOLDS = ("no Amazon price", "stale Amazon price", NOT_REFRESHED, "no DHL quote", "MOQ minimum not proven", "source gather failed",
                   "source error", " unavailable: ", " query failed: ")
MAX_AMAZON_AGE_DAYS = 7
MAX_PLAN_AGE_HOURS = 24
MAX_ALLOWANCE_ROUNDS = 4
QUOTE_BATCH = 6                       # quantities per SSH round trip; the MOQ scan is linear up to stock
THREADS = 4

STORE_FIELDS = frozenset({"id", "regular_price", "sale_price", "manage_stock", "stock_quantity", "meta_data"})
STOCK_CAP_MOQS = 10   # published stock <= 10 x MOQ (supplier_api_offers.DISPLAY_CAP_MOQS; Codex design review threshold table)
# Tiered Price Table plugin (tier-pricing-table 6.4): the per-product volume-discount rules. Its PriceManager reads only these two keys
# (which one by _tiered_price_rules_type), and its own product save writes an empty array to both when every tier row is removed.
# A tier discount takes the basket at the MOQ below the Set Prices price, breaking the GBP 250 net margin and the 10% rule, and no
# founder ruling keeps them: every Set Prices store write clears both (handover defect 2026-11-09, USW-Lite-8-PoE GBP 250 -> about -87).
TIER_RULE_KEYS = ("_percentage_price_rules", "_fixed_price_rules")
ROLE_TIER_KEY = re.compile(r"^_.+_(?:percentage|fixed)_price_rules$")   # the plugin's role-based copies: flagged by check, never written
# Founder 2026-11-11: shipping is part of the product price. The store's regular_price is the shelf price (price + shipping per
# piece, both ex VAT) and checkout shows free delivery; these two meta keys keep the parts. Shipping per piece = the DHL total
# for one MOQ shipment (NL warehouse -> the UK reference postcode) / MOQ. Every other formula is unchanged: shipping is added last.
META_PRICE_EX_SHIP = "ff_price_ex_ship"   # the Set Prices price ex VAT, without shipping
META_SHIP_UNIT = "ff_ship_unit_ex"        # shipping per piece ex VAT
SHIP_META_KEYS = (META_PRICE_EX_SHIP, META_SHIP_UNIT)
# v4 (founder 2026-11-23): the Netherlands price, written in the same batch item as the UK price. "" = no NL price: an NL delivery cannot
# be bought at a price (envision-nl-price.php makes the product enquiry-only for NL buyers), so a held or unverified NL price fails closed.
META_NL_PRICE_EX = "envision_nl_price_ex"         # NL goods price ex VAT, without shipping
META_NL_SHIP_UNIT = "envision_nl_ship_unit_ex"    # NL delivery per piece ex VAT (DHL, NL warehouse -> the NL reference postcode)
NL_META_KEYS = (META_NL_PRICE_EX, META_NL_SHIP_UNIT)
NL_DESTINATION = {"country": "NL", "postcode": "1012 JS"}   # the NL reference delivery address for DHL quotes (Amsterdam)
# v4: the volume ladder goes into the plugin's own percentage rules (qty -> % off the shelf price) with its type, in the same item
TIER_TYPE_KEY = "_tiered_price_rules_type"
TIER_PERCENT_KEY = "_percentage_price_rules"
COL_PRICE = "Set Prices: Price inc VAT"
COL_SUPPLIER = "Set Prices: Supplier Price GBP"
COL_AMAZON = "Set Prices: Amazon Price inc VAT"
COL_UPDATED = "Set Prices: Updated"
COL_LOCATION = "Set Prices: Supplier Location"   # EU | UK | QOGITA: MOQ.gs picks the cost basis and origin from it
SHEET_LOCATION_QOGITA = "QOGITA"   # MOQ.gs moqCostBasis_: UK origin, factor 1, VAT 0 (Codex PR 288 R1 P2)
SET_PRICES_COLS = (COL_PRICE, COL_SUPPLIER, COL_AMAZON, COL_UPDATED, COL_LOCATION)
# UPI migration D3b (dark until ENVISION_UPI_IDENTITY=1): the listing (store_id) and the UK ASIN the UPI holds for its product, so
# MOQ.gs reads the ASIN from the UPI instead of guessing it from an ASIN-shaped SKU. product_key itself stays off the sheet
# (contract 4.10: it is internal and is never sent to a third party).
COL_STORE_ID = "Set Prices: Store ID"
COL_UPI_ASIN = "Set Prices: UPI ASIN"
UPI_SHEET_COLS = (COL_STORE_ID, COL_UPI_ASIN)


def sheet_cols() -> tuple[str, ...]:
    return SET_PRICES_COLS + (UPI_SHEET_COLS if upi_keys.enabled() else ())
MOQ_COLS = ("Minimum Order Quantity", "DHL Shipping / Unit at MOQ (GBP)", "MOQ Status")
EU_CC = frozenset("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE EU".split())
UK_CC = frozenset({"GB", "UK"})
TWO = Decimal("0.01")


# ----------------------------------------------------------------- pure: money ----

def dec(value: Any) -> Decimal | None:
    """A finite Decimal from a number or numeric text, else None."""
    if value is None or value == "":
        return None
    try:
        out = Decimal(str(value).strip().replace(",", ""))
    except Exception:  # noqa: BLE001
        return None
    return out if out.is_finite() else None


def band_dec(value: Any) -> Decimal | None:
    """Bands-only parser: comma notation is ambiguous and must be refused."""
    return None if isinstance(value, str) and "," in value else dec(value)


def floor2(value: Decimal) -> Decimal:
    return value.quantize(TWO, rounding=ROUND_FLOOR)


def round2(value: Decimal) -> Decimal:
    return value.quantize(TWO, rounding=ROUND_HALF_UP)


def allowance_for(ship_total: Decimal, qty: int) -> Decimal:
    """Our outbound delivery per unit incl. 20% VAT, rounded UP to the penny so the 10% rule is never met by rounding."""
    return (ship_total * (1 + UK_VAT) / qty).quantize(TWO, rounding=ROUND_CEILING)


def ship_unit_for(ship_total: Decimal, qty: int) -> Decimal:
    """Shipping per piece ex VAT: the DHL total for one shipment of qty units / qty, rounded UP to the penny."""
    return (ship_total / qty).quantize(TWO, rounding=ROUND_CEILING)


def shelf_prices(price_ex: Decimal, ship_unit_ex: Decimal) -> tuple[Decimal, Decimal]:
    """(shelf_ex, shelf_inc): the store price with shipping included, added at the very last step."""
    shelf_ex = price_ex + ship_unit_ex
    return shelf_ex, round2(shelf_ex * (1 + UK_VAT))


def prices_for_cap(cap_inc: Decimal) -> tuple[Decimal, Decimal]:
    """(price_ex, price_inc) for a ceiling incl. VAT. The store holds price_ex; the customer pays round(ex x 1.2), never above the cap."""
    ex = floor2(floor2(cap_inc) / (1 + UK_VAT))
    while ex > 0 and round2(ex * (1 + UK_VAT)) > cap_inc:
        ex -= TWO
    return ex, round2(ex * (1 + UK_VAT))


def real_price_factor_problem() -> str | None:
    """The compulsory real-price factor (founder 2026-11-23): None when the EU factor is set and at most MAX_REAL_PRICE_FACTOR, else why
    nothing may be priced. Checked before any plan, apply or check prices a product."""
    factor, top = _private_value("REAL_PRICE_FACTOR"), _private_value("MAX_REAL_PRICE_FACTOR")
    valid = (isinstance(factor, Decimal) and isinstance(top, Decimal) and factor.is_finite() and top.is_finite()
             and Decimal(0) < factor <= top <= Decimal(1))
    if not valid:
        return "refused: the compulsory real-price factor must be positive and within the configured maximum"
    return None


def cost_basis(country: Any, cost_rule: Any = None) -> dict[str, Any] | None:
    """MOQ.gs moqCostBasis_ for delivery to GB: an EU supplier is reduced x the compulsory real-price factor and is an import (20% import VAT); a UK supplier is reduced
    x the UK price factor plus 20% UK VAT (founder 2026-11-09), with no customs. A Qogita offer via the UK account (cost_rule COST_RULE_QOGITA_UK) is the
    price as is, VAT reclaimed, no customs (founder 2026-11-14), whatever country the offer names."""
    if cost_rule == COST_RULE_QOGITA_UK:
        return {"location": "UK", "factor": QOGITA_UK_FACTOR, "vat": QOGITA_UK_VAT, "import": False, "rule": COST_RULE_QOGITA_UK}
    cc = str(country or "").strip().upper()
    if cc in UK_CC:
        return {"location": "UK", "factor": _private_value("UK_PRICE_FACTOR"), "vat": UK_SUPPLIER_VAT, "import": False}
    if cc in EU_CC:
        return {"location": "EU", "factor": _private_value("REAL_PRICE_FACTOR"), "vat": IMPORT_VAT, "import": True}
    return None


def sheet_location(basis: dict[str, Any]) -> str:
    """The Supplier Location written to the MOQ sheet: EU | UK, or QOGITA for the UK-account Qogita rule, so MOQ.gs costs it at
    factor 1, VAT 0 rather than as an ordinary UK supplier (x the UK price factor + 20%)."""
    return SHEET_LOCATION_QOGITA if basis.get("rule") == COST_RULE_QOGITA_UK else basis["location"]


def ship_cost_factor(basis: dict[str, Any]) -> Decimal:
    """What one pound of freight or duty costs us: an import also pays 20% import VAT on it (HMRC: 20% of R + freight + duty)."""
    return 1 + IMPORT_VAT if basis.get("import") else Decimal(1)


def unit_economics(supplier_gbp: Decimal, price_inc: Decimal, freight_unit: Decimal, basis: dict[str, Any], duty_unit: Decimal = Decimal(0)) -> dict[str, Decimal]:
    """Net GP / unit = price_inc - R(1 + VAT on cost) - the flat-rate VAT share x price_inc - (freight + duty) x (1 + import VAT when imported)
    - payment fee - returns/chargeback reserve (pricing_engine.order_costs). Full precision. Handling is per ORDER, so it is taken off
    the order (pricing_engine.order_net / floor_ok), not here. The founder formula: (ex - R) + (VAT charged - 20% of (R + freight + duty)
    - flat rate) - (freight + duty). Duty unknown = 0, flagged."""
    real, vat_base = cost2_and_vat_base(supplier_gbp, market=basis_market(basis), factor=basis["factor"])  # PR 957, VD = 1
    import_price = real + vat_base * basis["vat"]
    flat = price_inc * _private_value("FLAT_RATE_VAT")
    ship = freight_unit + duty_unit
    import_vat_ship = ship * (ship_cost_factor(basis) - 1)
    extra = pe.order_costs(price_inc, UK_VAT)
    net = price_inc - import_price - flat - ship - import_vat_ship - extra
    return {"real": real, "import_price": import_price, "flat_rate": flat, "freight_unit": freight_unit, "duty_unit": duty_unit,
            "import_vat_on_freight_duty": import_vat_ship, "order_costs": extra, "net_gp_unit": net}


def order_target() -> Decimal:
    """What one MOQ order must net before handling: the GBP 250 target plus the order's handling (pricing_engine)."""
    return MOQ_TARGET_GBP + pe.HANDLING_PER_ORDER


def required_qty(target: Decimal, unit_gp: Decimal) -> int | None:
    """MOQ.gs moqRequiredQty_: smallest whole q with q x unit_gp >= target; None when unit_gp is not positive."""
    if unit_gp <= 0:
        return None
    q = max(1, math.ceil(target / unit_gp))
    while q * unit_gp < target:
        q += 1
    return q


def round_up_to(q: int, step: int) -> int:
    return -(-q // step) * step if step > 1 else q


def moq_search(u0: Decimal, stock: int | None, quotes: Callable[[list[int]], dict[int, Decimal | None]], target: Decimal | None = None,
               ship_factor: Decimal = Decimal(1), min_qty: int = 1, step: int = 1) -> dict[str, Any]:
    """The proven smallest q with q x u0 - ship_factor x S(q) >= target, S(q) the DHL total for q units. Every quantity from the no-shipping
    lower bound ceil(target / u0) is quoted in order (QUOTE_BATCH per call) up to stock, because DHL tiers can make S fall at any quantity:
    an MOQ is only accepted, and 'MOQ > stock' only concluded, when every smaller quantity was quoted and failed.
    A supplier that sells only in packs (Qogita `unit`) gives step: only multiples of it are tried; a seller minimum order value gives
    min_qty (the smallest q whose supplier cost reaches it). Both default to 1, which is the search as before.
    target defaults to order_target(): GBP 250 after the order's handling (pricing_engine, founder 2026-11-22)."""
    target = order_target() if target is None else target
    step = max(int(step or 1), 1)
    lo = required_qty(target, u0)
    if lo is None:
        return {"moq": None, "reason": NO_GP_REASON}
    if stock is None:
        return {"moq": None, "reason": "no stock figure"}
    lo = round_up_to(max(lo, int(min_qty or 1)), step)
    if lo > stock:
        return {"moq": None, "reason": f"MOQ > stock ({lo} > {stock} {STOCK_SHORT_REASON})", "lower_bound": lo}
    q = lo
    while q <= stock:
        batch = list(range(q, min(q + QUOTE_BATCH * step, stock + 1), step))
        got = quotes(batch)
        for b in batch:
            total = got.get(b)
            if total is None:
                return {"moq": None, "reason": f"no DHL quote for {b} units"}
            if b * u0 - ship_factor * total >= target:
                return {"moq": b, "ship_total": total, "proven": True, "scanned_from": lo}
        q = batch[-1] + step
    return {"moq": None, "reason": f"MOQ > stock (no quantity from {lo} to {stock} reaches {SOURCE_CURRENCY} {target})", "lower_bound": lo}


def pct_unit_ok(q: int, u0: Decimal, ship_total: Decimal, ship_factor: Decimal, price_ex: Decimal, pct: Decimal = MIN_UNIT_MARGIN_PCT) -> bool:
    """Whether q units net at least pct of the shelf price ex VAT per unit: u0 - ship_factor x S/q >= pct x (price_ex + shipping per
    piece), shipping per piece rounded as the store shows it (ship_unit_for)."""
    net_unit = u0 - ship_factor * ship_total / q - pe.HANDLING_PER_ORDER / q
    return net_unit > 0 and net_unit >= pct * shelf_prices(price_ex, ship_unit_for(ship_total, q))[0]


def econ_at_for(cap: Decimal, cost: Decimal, basis: dict[str, Any], headroom: Decimal | None = None) -> Callable[[Decimal], tuple[Decimal, Decimal]]:
    """allowance -> (price_ex, net GP per unit before shipping) for a price priced `headroom` (default HEADROOM_INC; the product's
    statistical headroom from pricing_engine.headroom) inside cap - allowance, as price_with_offer prices it."""
    h = HEADROOM_INC if headroom is None else headroom

    def econ_at(allowance: Decimal) -> tuple[Decimal, Decimal]:
        price_ex, price_inc = prices_for_cap(cap - allowance - h)
        return price_ex, unit_economics(cost, price_inc, Decimal(0), basis)["net_gp_unit"]
    return econ_at


def scan_own_price(lo: int, stock: int, quotes: Callable[[list[int]], dict[int, Decimal | None]],
                   econ_at: Callable[[Decimal], tuple[Decimal, Decimal]], accept: Callable[[int, Decimal, Decimal, Decimal], bool],
                   step: int = 1) -> dict[str, Any]:
    """The smallest q from lo to stock (in steps) that accept(q, DHL total, price_ex, GP before shipping) passes, every q judged AT
    THE PRICE IT WOULD SELL FOR: its own delivery allowance off the 10% line (econ_at). Quoted in order, QUOTE_BATCH per call, so a
    smaller passing q is never skipped; a missing quote stops the scan unproven."""
    q = lo
    while q <= stock:
        batch = list(range(q, min(q + QUOTE_BATCH * step, stock + 1), step))
        got = quotes(batch)
        for b in batch:
            total = got.get(b)
            if total is None:
                return {"moq": None, "reason": f"no DHL quote for {b} units"}
            allowance = allowance_for(total, b)
            price_ex, u0 = econ_at(allowance)
            if price_ex > 0 and accept(b, total, price_ex, u0):
                return {"moq": b, "ship_total": total, "proven": True, "scanned_from": lo, "allowance": allowance}
        q = batch[-1] + step
    return {"moq": None, "reason": f"no quantity from {lo} to {stock} passes", "lower_bound": lo}


def moq_search_pct(stock: int | None, quotes: Callable[[list[int]], dict[int, Decimal | None]],
                   econ_at: Callable[[Decimal], tuple[Decimal, Decimal]], ship_factor: Decimal = Decimal(1), min_qty: int = 1,
                   step: int = 1, pct: Decimal = MIN_UNIT_MARGIN_PCT) -> dict[str, Any]:
    """The stock-short MOQ (MOQ_RULE_PCT): the proven smallest buyable q <= stock whose units net pct of the shelf price ex VAT
    (pct_unit_ok), each q judged at its own price (scan_own_price). moq_search's allowance loop (an MOQ found at a higher price, then
    the price lowered) could leave a small-stock product below the floor; this one is exact."""
    step = max(int(step or 1), 1)
    price_ex0, u00 = econ_at(Decimal(0))
    if u00 <= pct * price_ex0:
        return {"moq": None, "reason": f"margin per unit below {pct * 100:.0f}% before shipping"}
    if stock is None:
        return {"moq": None, "reason": "no stock figure"}
    lo = round_up_to(max(int(min_qty or 1), 1), step)
    if lo > stock:
        return {"moq": None, "reason": f"MOQ > stock ({lo} > {stock}: supplier minimum)", "lower_bound": lo}
    got = scan_own_price(lo, stock, quotes, econ_at, lambda q, total, pe, u0: pct_unit_ok(q, u0, total, ship_factor, pe, pct), step)
    if got["moq"] is None and not got["reason"].startswith("no DHL quote"):
        got["reason"] = f"no quantity from {lo} to {stock} nets {pct * 100:.0f}% per unit"
    return got


def target_reachable(amz: Decimal, o: dict[str, Any], quotes: Callable[[list[int]], dict[int, Decimal | None]],
                     headroom: Decimal | None = None) -> bool | None:
    """Exact: whether any buyable q <= this offer's stock makes GBP 250 at its own delivery-inclusive price under the 10% line
    (scan_own_price). False = stock short for this offer (Codex R1 P2: a shortage caused by delivery counts); None = unproven
    (a DHL quote is missing). Quantities below the free-shipping bound at the full Amazon cap cannot reach it and are not quoted."""
    cost, basis, stock = o["cost"], o["basis"], o["stock"]
    pack, min_qty = order_rules(o)
    econ_at = econ_at_for(amz * (1 - UNDERCUT), cost, basis, headroom)
    lo = required_qty(order_target(), econ_at(Decimal(0))[1])
    if lo is None:
        return False
    if stock is None:
        return None
    lo = round_up_to(max(lo, min_qty), pack)
    if lo > stock:
        return False
    sf = ship_cost_factor(basis)
    got = scan_own_price(lo, stock, quotes, econ_at, lambda q, total, _pe, u0: q * u0 - sf * total >= order_target(), pack)
    if got["moq"] is not None:
        return True
    return None if got["reason"].startswith("no DHL quote") else False


def stock_short(pairs: list[tuple[Decimal | None, int | None]]) -> bool:
    """The re-checks' proof that stock is short (keep_check, set_prices_check), with no DHL quotes: every (net GP per unit before
    shipping AT THE FULL AMAZON CAP, stock) pair gives stock x GP < GBP 250 (or GP <= 0). No quantity at any lower price can beat that
    bound, so a re-check never lowers a product that can reach GBP 250 to the 5% floor (Codex R1 P1: the GP must not be taken at a
    delivery-reduced price). A product the pricer found short only because of delivery (target_reachable) fails this bound, so its
    re-check falls back to GBP 250 and holds - fail closed; the hourly pricer re-proves it every hour."""
    known = [(gp, int(s)) for gp, s in pairs if gp is not None and s is not None]
    return bool(known) and len(known) == len(pairs) and all(gp <= 0 or gp * s < order_target() for gp, s in known)


def cap_bound_pairs(offers: list[dict[str, Any]], cap: Decimal) -> list[tuple[Decimal | None, int | None]]:
    """(GP per unit before shipping at the price priced inside cap with no delivery allowance, stock) per usable offer, as stored
    in a plan row (usable_offers) or as a candidate offer (cost, basis, stock)."""
    price_inc = prices_for_cap(cap - HEADROOM_INC)[1]
    out: list[tuple[Decimal | None, int | None]] = []
    for o in offers:
        basis = o["basis"] if isinstance(o.get("basis"), dict) else cost_basis(o.get("location"), o.get("cost_rule"))
        cost = dec(o.get("cost"))
        gp = unit_economics(cost, price_inc, Decimal(0), basis)["net_gp_unit"] if basis and cost is not None else None
        out.append((gp, int(o["stock"]) if o.get("stock") is not None else None))
    return out


def margin_rule_problem(net_unit: Decimal, moq: int, shelf_ex: Decimal, short: bool) -> str | None:
    """The floor a re-check holds a price to at its MOQ. PRICING_MODE optimise: the never-lose floor only (5% net after handling and
    all costs; founder 2026-11-22). Legacy: the founder's 2026-11-19 floor, GBP 250 at the MOQ, or, only when stock is short
    (stock_short), at least 5% of the shelf price ex VAT per unit, on top of the never-lose floor. None = the floor is met."""
    if PRICING_MODE == "optimise":
        if pe.floor_ok(net_unit, int(moq), shelf_ex):
            return None
        return (f"{SOURCE_CURRENCY} {round2(net_unit - pe.HANDLING_PER_ORDER / int(moq))} per unit after handling is below "
                f"{pe.MIN_NET_PCT * 100:.0f}% of the shelf price ex VAT ({SOURCE_CURRENCY} {round2(shelf_ex)})")
    if not pe.floor_ok(net_unit, int(moq), shelf_ex):   # never lose money: 5% net after handling, before the GBP 250 / 5% rules
        return (f"{SOURCE_CURRENCY} {round2(net_unit - pe.HANDLING_PER_ORDER / int(moq))} per unit after handling is below "
                f"{pe.MIN_NET_PCT * 100:.0f}% of the shelf price ex VAT ({SOURCE_CURRENCY} {round2(shelf_ex)})")
    if pe.order_net(net_unit, int(moq)) >= MOQ_TARGET_GBP:
        return None
    per_unit = net_unit - pe.HANDLING_PER_ORDER / int(moq)
    if short and per_unit > 0 and per_unit >= MIN_UNIT_MARGIN_PCT * shelf_ex:
        return None
    if short:
        return (f"{SOURCE_CURRENCY} {round2(net_unit)} per unit is below {MIN_UNIT_MARGIN_PCT * 100:.0f}% of the shelf price ex VAT "
                f"({SOURCE_CURRENCY} {round2(shelf_ex)}) and stock cannot reach {SOURCE_CURRENCY} {MOQ_TARGET_GBP}")
    return f"{SOURCE_CURRENCY} {round2(pe.order_net(net_unit, int(moq)))} at the MOQ ({moq}) after handling, below {SOURCE_CURRENCY} {MOQ_TARGET_GBP}"


FRESH_AMAZON_SOURCES = frozenset({"keepa_live"})
# Problems from set_prices_sources that set_prices re-decides itself: the Amazon price (present / fresh) and the supplier (per offer).
REDECIDED_PROBLEMS = ("no ASIN for EAN", "no Amazon UK price", "stale Amazon price", "no in-stock FMS offer", "no FX rate for ",
                      "UPI: no UK ASIN", "UPI: EAN not resolved")   # the UPI forms of "no ASIN" (M11): the Amazon price decides


def amazon_problem(amazon: dict[str, Any] | None) -> str | None:
    """Only a missing or stale Amazon price holds a row (a missing ASIN does not, once a price is present). Fresh = a live Keepa refresh
    (source keepa_live) or an observation at most 7 days old. A failed or refused refresh changes nothing, so the row stays stale."""
    if not amazon or dec(amazon.get("price_inc_vat")) is None or dec(amazon.get("price_inc_vat")) <= 0:
        return "no Amazon price"
    if amazon.get("source") in FRESH_AMAZON_SOURCES:
        return None
    age = amazon.get("age_days")
    return None if age is not None and float(age) <= MAX_AMAZON_AGE_DAYS else "stale Amazon price"


def candidate_offers(item: dict[str, Any]) -> list[dict[str, Any]]:
    """The supplier offers to walk, cheapest landed unit cost first (R x (1 + VAT on cost), the cost in the margin), ties to larger stock.
    offers_considered when the sources give a list of supplier blocks; else the single supplier (a --feed row is one offer)."""
    supplier = item.get("supplier") or {}
    from_feed = str(supplier.get("source") or "").startswith("feed")  # a --feed row is the one offer
    listed = None if from_feed else (item.get("offers") if isinstance(item.get("offers"), list) else item.get("offers_considered"))
    offers = [o for o in listed if isinstance(o, dict)] if isinstance(listed, list) and listed else [item.get("supplier") or {}]
    out = []
    for offer in offers:
        basis, cost, stock = cost_basis(offer.get("country") or offer.get("location"), offer.get("cost_rule")), dec(offer.get("price_gbp")), dec(offer.get("stock"))
        landed = landed_goods_unit(cost, basis) if basis and cost and cost > 0 else None
        out.append({"offer": offer, "basis": basis, "cost": cost, "stock": int(stock) if stock is not None else None, "landed": landed})
    return sorted(out, key=lambda o: (o["landed"] is None, o["landed"] or 0, -(o["stock"] or 0)))


def reader_refusal_counts(rows, bands=()):
    """Count typed reader states only, without copying numeric inputs."""
    from collections import Counter
    counts = Counter()
    for row in rows:
        packets = list((row.get('input_metadata') or {}).values())
        if isinstance(row.get('money_fx'), dict):
            packets.append(row['money_fx'])
        for proof in packets:
            state = proof.get('state') if isinstance(proof, dict) else None
            if isinstance(state, str) and state != 'VALUE':
                counts[state] += 1
    for band in bands:
        for reason in band.get('flags', []):
            if reason in {'input_state_not_value', 'input_type_mismatch', 'input_unit_missing',
                          'input_stale_or_unknown', 'channel_fee_inputs_missing', 'channel_fee_unavailable',
                          'channel_cost_unavailable', 'source_receipt_missing', 'settings_version_mismatch'}:
                counts[reason.upper()] += 1
    return dict(counts)


def offer_summary(o: dict[str, Any], rank: int) -> dict[str, Any]:
    offer = o["offer"]
    existing = offer.get('input_metadata')
    existing = existing if isinstance(existing, dict) else {}
    metadata = dict(existing)
    required = ('currency', 'state', 'direct', 'authoritative', 'value_type',
                'expected_value_type', 'confidence', 'observed_at', 'source_id')
    for role in ('supplier_price', 'stock', 'pack'):
        proof = existing.get(role)
        if not isinstance(proof, dict) or any(proof.get(k) is None or (isinstance(proof.get(k), str) and not proof[k].strip()) for k in required):
            metadata[role] = dict(proof or {}) if isinstance(proof, dict) else {}
            metadata[role].update(state='PROVENANCE_MISSING', confidence=None)
    return {"rank": rank, "name": offer.get("name") or offer.get("supplier"), "country": offer.get("country") or offer.get("location"),
            "currency": offer.get("currency"), "price": offer.get("price"), "price_gbp": str(o["cost"]) if o["cost"] is not None else None,
            "stock": o["stock"], "source": offer.get("source"), "observed_utc": offer.get("observed_utc"),
            "lone": bool(offer.get("lone")), "terms_verified": offer.get("terms_verified"),
            "input_metadata": metadata}


def offer_problem(o: dict[str, Any]) -> str | None:
    if o["cost"] is None or o["cost"] <= 0:
        return "no supplier cost"
    if o["basis"] is None:
        return "unknown supplier country"
    if o["stock"] is None:
        return "no stock figure"
    if o["stock"] <= 0:
        return "no stock"
    return None


def order_rules(o: dict[str, Any]) -> tuple[int, int]:
    """(pack multiple, smallest quantity) a supplier offer must be bought in. Qogita (cost rule COST_RULE_QOGITA_UK) sells only in
    multiples of its `unit` and each seller has a minimum order value, so the MOQ is rounded up to both (founder 2026-11-14). Every
    other supplier is (1, 1): its MOQ search is unchanged, and a minimum order value still only holds the row (Codex PR 247 P1-04)."""
    offer = o.get("offer") if isinstance(o.get("offer"), dict) else {}
    if (o.get("basis") or {}).get("rule") != COST_RULE_QOGITA_UK:
        return 1, 1
    pack = max(int(dec(offer.get("unit")) or 1), 1)
    mov, cost = dec(offer.get("mov_gbp")), o.get("cost")
    min_qty = math.ceil(mov / cost) if mov and cost and cost > 0 else 1
    return pack, round_up_to(max(min_qty, 1), pack)


def mov_met(o: dict[str, Any], q: int) -> bool:
    """Whether q units reach the supplier's minimum order value, judged on the REAL price we pay (shown x factor): the smaller figure,
    so a minimum is never assumed met by the inflated shown price. No known minimum = met."""
    offer = o.get("offer") if isinstance(o.get("offer"), dict) else {}
    mov, cost = dec(offer.get("mov_gbp")), dec(o.get("cost"))
    factor = (o.get("basis") or {}).get("factor") or Decimal(1)
    return mov is None or mov <= 0 or (cost is not None and cost * factor * q >= mov)


def qty_fits(o: dict[str, Any], q: int) -> bool:
    """Whether q can be bought from this candidate offer: a whole number of packs, at least its seller minimum (order_rules), and its
    minimum order value reached for EVERY supplier (Codex full QA P1: was Qogita only)."""
    pack, min_qty = order_rules(o)
    return q % pack == 0 and q >= min_qty and mov_met(o, q)


def as_candidate(u: dict[str, Any]) -> dict[str, Any]:
    """A stored usable-offer summary (row['usable_offers']) as the candidate shape order_rules / qty_fits read."""
    return {"cost": dec(u.get("cost")), "basis": cost_basis(u.get("location"), u.get("cost_rule")) or {},
            "offer": {"unit": u.get("unit"), "mov_gbp": u.get("mov_gbp")}, "stock": u.get("stock")}


def offer_notes(o: dict[str, Any]) -> list[str]:
    """Plan-row notes from the offer itself: a Qogita pre-order and its delivery time (priced, shown to the founder)."""
    offer = o.get("offer") if isinstance(o.get("offer"), dict) else {}
    if not offer.get("preorder"):
        return []
    weeks = offer.get("delivery_weeks")
    return [f"supplier pre-order (delivery {weeks} weeks)" if weeks not in (None, "") else "supplier pre-order"]


PASS_LOOP, PASS_EXACT, PASS_PCT = "loop", "exact250", "pct5"   # price_product's three passes, in order
BAND_POOLING = True   # pricing_engine.build_band: offers within 2% of the cheapest are pooled (founder 2026-11-22 multi-supplier stock)
ENGINE_REF_QTY = 10   # reference order size for the engine record of a row without an MOQ
ENGINE_FREIGHT_SHARE = Decimal("0.025")   # delivery per unit as a share of cost when a held row has no DHL quote (diagnostic only)
ENGINE_SIGNAL_KEYS = ("sales_rank", "offers_new", "offers_fba", "offers_fbm", "buy_box_sellers", "units_30d", "monthly_sold",
                      "rank_drops_30", "rank_drops_90", "sigma_daily", "bb_days")


def engine_record(row: dict[str, Any], sig: dict[str, Any], usable: list[tuple[int, dict[str, Any]]], amz: Decimal | None,
                  headroom: Decimal) -> dict[str, Any]:
    """What the pricing engine saw and recommends for a row (pricing_engine): the Keepa signals, the statistical headroom, supply depth,
    the never-lose floor price and the shadow demand price. Recorded on every row; the demand price is applied only when
    pricing_engine.APPLY_DEMAND_PRICING is switched on."""
    supply = sum(int(o["stock"] or 0) for _r, o in usable)
    rec: dict[str, Any] = {"signals": {k: sig.get(k) for k in ENGINE_SIGNAL_KEYS}, "headroom": str(headroom),
                           "distributors": len(usable), "distributor_stock": supply, "band_pooling": BAND_POOLING}
    if not usable or amz is None:
        return rec
    cheapest = usable[0][1]
    basis = cheapest["basis"]
    moq = int(row["moq"]) if row.get("moq") else ENGINE_REF_QTY   # a held row has no MOQ: judge a 10-unit reference order
    freight = dec((row.get("workings") or {}).get("freight_unit"))
    estimated = freight is None
    if estimated:   # a held row has no DHL quote at an MOQ: 2.5% of cost (the median delivery share on the 22 Nov plan), flagged
        freight = cheapest["cost"] * ENGINE_FREIGHT_SHARE
    unit_cost = landed_goods_unit(cheapest["cost"], basis) + freight * ship_cost_factor(basis) + pe.HANDLING_PER_ORDER / moq
    floor_inc = pe.price_inc_for_margin(unit_cost, pe.MIN_NET_PCT)
    cap_inc = amz * (1 - UNDERCUT) - headroom
    rec |= {"unit_cost_basis": str(round2(unit_cost)), "freight_estimated": estimated, "reference_qty": moq,
            "floor_inc": str(floor_inc) if floor_inc is not None else None,
            "cap_inc": str(round2(cap_inc)),
            "demand": pe.demand_price(sig, len(usable), supply, unit_cost, floor_inc, cap_inc)}
    return rec


def price_with_offer(amz: Decimal, o: dict[str, Any], quotes: Callable[[list[int]], dict[int, Decimal | None]],
                     mode: str = PASS_LOOP, headroom: Decimal | None = None) -> dict[str, Any]:
    """Spec steps 1-5 for one supplier offer: price, MOQ and the delivery allowance, iterated until stable. verdict price or hold.
    mode PASS_EXACT finds the smallest q making GBP 250 at its own price (scan_own_price), for an offer target_reachable proved can
    reach it where the allowance loop did not converge; PASS_PCT sizes the MOQ by the stock-short 5% floor (moq_search_pct).
    price_product decides which pass runs."""
    pct, exact = mode == PASS_PCT, mode == PASS_EXACT
    cost, basis, stock = o["cost"], o["basis"], o["stock"]
    pack, min_qty = order_rules(o)
    cap = amz * (1 - UNDERCUT)
    allowance = Decimal(0)
    rounds: list[dict[str, Any]] = []
    result: dict[str, Any] = {}

    h = HEADROOM_INC if headroom is None else headroom
    econ_at = econ_at_for(cap, cost, basis, h)

    sf = ship_cost_factor(basis)
    for _ in range(1 if pct or exact else MAX_ALLOWANCE_ROUNDS):
        if pct:   # one exact pass: every quantity judged at its own price (moq_search_pct)
            result = moq_search_pct(stock, quotes, econ_at, ship_factor=sf, min_qty=min_qty, step=pack)
            allowance = result.get("allowance", Decimal(0))
        elif exact:
            lo = required_qty(order_target(), econ_at(Decimal(0))[1])
            lo = round_up_to(max(lo, min_qty), pack) if lo is not None else None
            result = (scan_own_price(lo, stock, quotes, econ_at, lambda q, total, _pe, u0: q * u0 - sf * total >= order_target(), pack)
                      if lo is not None and stock is not None and lo <= stock else {"moq": None, "reason": "MOQ > stock"})
            allowance = result.get("allowance", Decimal(0))
        price_ex, price_inc = prices_for_cap(cap - allowance - h)
        if not (pct or exact):
            u0 = unit_economics(cost, price_inc, Decimal(0), basis)["net_gp_unit"]
            result = moq_search(u0, stock, quotes, ship_factor=sf, min_qty=min_qty, step=pack)
        rounds.append({"price_inc": str(price_inc), "moq": result.get("moq"), "allowance": str(allowance), "pass": mode})
        if result.get("moq") is None:
            break
        new_allowance = allowance_for(result["ship_total"], result["moq"])
        if new_allowance <= allowance:
            break
        allowance = new_allowance
    out: dict[str, Any] = {"verdict": "hold", "rounds": rounds, "stock": o.get("display_stock", stock)}
    if o.get("band"):   # pricing_engine.build_band: published stock = the band, one supplier per order line
        out |= {"max_order_qty": o["max_order_qty"], "band_members": (o.get("offer") or {}).get("band_members")}
    if result.get("moq") is None:
        return out | {"reason": result.get("reason", "no MOQ")}
    moq, ship_total = result["moq"], result["ship_total"]
    final_allowance = allowance_for(ship_total, moq)
    econ = unit_economics(cost, price_inc, ship_total / moq, basis, duty_unit=DUTY_UNIT_GBP)
    ship_unit_ex = ship_unit_for(ship_total, moq)
    shelf_ex, shelf_inc = shelf_prices(price_ex, ship_unit_ex)
    out |= {"price_ex": str(price_ex), "price_inc": str(price_inc), "moq": moq, "moq_proven": result.get("proven") is True, "delivery_allowance": str(final_allowance),
            "ship_unit_ex": str(ship_unit_ex), "shelf_ex": str(shelf_ex), "shelf_inc": str(shelf_inc),
            "margin_unit": str(round2(econ["net_gp_unit"])), "margin_total": str(round2(pe.order_net(econ["net_gp_unit"], moq))),
            "handling_per_order": str(pe.HANDLING_PER_ORDER), "headroom_inc": str(h),
            "pct_below_amazon": str(round((1 - (price_inc + final_allowance) / amz) * 100, 2)),
            "workings": {k: str(round(v, 4)) for k, v in econ.items()} | {"basis": basis["location"], "cost_rule": basis.get("rule"), "factor": str(basis["factor"]), "vat_on_cost": str(basis["vat"]),
                                                                       "supplier_gbp": str(cost), "dhl_total_at_moq": str(ship_total),
                                                                       "duty_priced": True, "duty_unit_gbp": str(DUTY_UNIT_GBP),
                                                                       "pack_multiple": pack, "min_qty_for_supplier_mov": min_qty},
            "moq_rule": MOQ_RULE_PCT if pct else MOQ_RULE_TARGET, "moq_pass": mode,
            "notes": ([DUTY_NOTE] if basis.get("import") else []) + offer_notes(o)
                     + ([f"stock cannot reach {SOURCE_CURRENCY} {MOQ_TARGET_GBP}: MOQ sized to {MIN_UNIT_MARGIN_PCT * 100:.0f}% profit per unit "
                         f"(founder 2026-11-19)"] if pct else [])}
    if not out["moq_proven"]:
        return out | {"reason": "MOQ minimum not proven"}
    if econ["net_gp_unit"] <= 0:
        return out | {"reason": "margin per unit <= 0"}
    if pct and econ["net_gp_unit"] - pe.HANDLING_PER_ORDER / moq < MIN_UNIT_MARGIN_PCT * shelf_ex:
        return out | {"reason": f"margin per unit below {MIN_UNIT_MARGIN_PCT * 100:.0f}% of the shelf price ex VAT"}
    if not pct and pe.order_net(econ["net_gp_unit"], moq) < MOQ_TARGET_GBP:
        return out | {"reason": f"margin at the MOQ below {SOURCE_CURRENCY} {MOQ_TARGET_GBP} after handling"}
    if not pe.floor_ok(econ["net_gp_unit"], moq, shelf_ex):   # founder 2026-11-22 "never lose money": 5% net after ALL costs
        return out | {"reason": f"net margin below {pe.MIN_NET_PCT * 100:.0f}% of the shelf price ex VAT after all costs"}
    if price_inc + final_allowance > cap:
        return out | {"reason": "10% rule not met after delivery allowance"}
    if shelf_inc > cap:
        return out | {"reason": "10% rule not met by the price with shipping included"}
    mov = dec(o["offer"].get("mov_gbp")) if isinstance(o.get("offer"), dict) else None
    if not mov_met(o, moq):   # Codex PR 247 P1-04: the supplier's minimum order value at the purchase quantity (real price)
        return out | {"reason": f"supplier minimum order value {SOURCE_CURRENCY} {mov} not met at MOQ {moq} ({SOURCE_CURRENCY} {round2(cost * basis['factor'] * moq)})"}
    return out | {"verdict": "price", "reason": ""}


PASS_OPTIMISE = "optimise"


def prices_for_ex(price_ex: Decimal, vat: Decimal = UK_VAT) -> tuple[Decimal, Decimal]:
    """(price_ex, price_inc) for a goods price ex VAT, rounded down to the penny (pricing_engine.trade_ceiling_ex)."""
    ex = floor2(price_ex)
    return ex, round2(ex * (1 + vat))


def optimise_offer(amz: Decimal, o: dict[str, Any], quotes: Callable[[list[int]], dict[int, Decimal | None]], headroom: Decimal,
                   prior: dict[str, float], segment: str, market_units: float | None = None, supply: int | None = None,
                   trade: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The discount below Amazon and the MOQ that maximise expected contribution per qualified enquiry for one supplier offer
    (pricing_engine.expected_profit), over pricing_engine.UNDERCUT_GRID x MOQ_GRID (whole packs, at least the seller minimum, at most the
    largest single supplier's stock), every candidate priced exactly as the store shows it (shipping per piece in the shelf price, the
    shelf price incl. VAT at most Amazon x (1 - d) less the headroom) and kept only if it clears the never-lose floor at its MOQ and the
    supplier's minimum order value. Real DHL quotes for every candidate MOQ (QUOTE_BATCH per call). verdict price or hold."""
    cost, basis, stock = o["cost"], o["basis"], o["stock"]
    pack, min_qty = order_rules(o)
    single = int(o.get("max_order_qty") or stock or 0)
    out: dict[str, Any] = {"verdict": "hold", "stock": o.get("display_stock", stock)}
    if o.get("band"):
        out |= {"max_order_qty": o["max_order_qty"], "band_members": (o.get("offer") or {}).get("band_members")}
    qs = sorted({round_up_to(max(q, min_qty), pack) for q in pe.MOQ_GRID} | {round_up_to(max(min_qty, 1), pack)})
    qs = [q for q in qs if q <= single]
    if not qs:
        return out | {"reason": f"MOQ > stock (supplier minimum {round_up_to(max(min_qty, 1), pack)} > {single})"}
    # pre-screen with no delivery cost at Amazon parity and the largest MOQ (the best case on every axis): if even that cannot clear the
    # floor, no quote is spent and the offer holds (delivery, a discount or a smaller MOQ can only lower the margin per order)
    best_ex, best_inc = prices_for_cap(amz - headroom)
    best_net = unit_economics(cost, best_inc, Decimal(0), basis, duty_unit=DUTY_UNIT_GBP)["net_gp_unit"]
    if best_ex <= 0 or not pe.floor_ok(best_net, qs[-1], best_ex):
        return out | {"reason": f"no MOQ and discount clears the {pe.MIN_NET_PCT * 100:.0f}% net floor below Amazon's price "
                                f"(even at Amazon's price with free delivery)"}
    totals: dict[int, Decimal | None] = {}
    for i in range(0, len(qs), QUOTE_BATCH):
        totals |= quotes(qs[i:i + QUOTE_BATCH])
    best: tuple[float, int, Decimal] | None = None
    best_row: dict[str, Any] = {}
    candidates = 0
    for q in qs:
        total = totals.get(q)
        if total is None:
            continue
        if not mov_met(o, q):
            continue
        allowance, ship_unit = allowance_for(total, q), ship_unit_for(total, q)
        trade_ex = pe.trade_ceiling_ex(trade, q) if trade else None   # v4 soft trade ceiling for q units (pricing_engine 4c)
        for d in pe.UNDERCUT_GRID:
            cap = amz * (1 - Decimal(str(d)))
            line = prices_for_cap(cap - allowance - headroom)
            options = [line] + ([prices_for_ex(trade_ex)] if trade_ex is not None and line[0] > trade_ex else [])
            for price_ex, price_inc in options:
                if price_ex <= 0:
                    continue
                shelf_ex, shelf_inc = shelf_prices(price_ex, ship_unit)
                if shelf_inc > cap - headroom:
                    continue
                econ = unit_economics(cost, price_inc, total / q, basis, duty_unit=DUTY_UNIT_GBP)
                if econ["net_gp_unit"] <= 0 or not pe.floor_ok(econ["net_gp_unit"], q, shelf_ex):
                    continue
                candidates += 1
                # value: a band is valued at the cost of the cheapest member that can fill q alone; the floor above used its highest cost
                value_cost = pe.band_cost_for(o, q)   # one supplier fills an order: the cheapest member that can cover q (Codex opt R1 P2)
                value_net = (unit_economics(value_cost, price_inc, total / q, basis, duty_unit=DUTY_UNIT_GBP)["net_gp_unit"]
                             if value_cost is not None else econ["net_gp_unit"])
                d_eff = d if price_ex == line[0] else float(1 - shelf_inc / amz)   # the trade-list price: its own discount below Amazon
                above = trade_ex is not None and price_ex > trade_ex
                value = pe.expected_profit(d_eff, q, shelf_ex, value_net, prior, single) * (pe.TRADE_ACCESS_SHARE if above else 1.0)
                scale, ours = pe.capacity_factor(d_eff, q, shelf_ex, prior, single, market_units, supply)   # v4 demand x supply
                value *= scale
                if best is None or value > best[0] + 1e-9:
                    best = (value, q, Decimal(str(round(d_eff, 4))))
                    best_row = {"price_ex": price_ex, "price_inc": price_inc, "moq": q, "total": total, "econ": econ, "shelf_ex": shelf_ex,
                                "shelf_inc": shelf_inc, "allowance": allowance, "ship_unit": ship_unit, "d": round(d_eff, 4), "scale": scale,
                                "ours": ours, "trade_ex": trade_ex, "above_trade": above}
    if best is None:
        if all(totals.get(q) is None for q in qs):
            return out | {"reason": f"no DHL quote for {qs[0]} units"}
        return out | {"reason": f"no MOQ and discount clears the {pe.MIN_NET_PCT * 100:.0f}% net floor below Amazon's price"}
    b = best_row
    q, econ = b["moq"], b["econ"]
    p_at_least, units = pe.demand_tail(q, float(b["shelf_ex"]), prior, single)
    return out | {
        "verdict": "price", "reason": "", "price_ex": str(b["price_ex"]), "price_inc": str(b["price_inc"]), "moq": q, "moq_proven": True,
        "delivery_allowance": str(b["allowance"]), "ship_unit_ex": str(b["ship_unit"]), "shelf_ex": str(b["shelf_ex"]),
        "shelf_inc": str(b["shelf_inc"]), "margin_unit": str(round2(econ["net_gp_unit"])),
        "margin_total": str(round2(pe.order_net(econ["net_gp_unit"], q))), "handling_per_order": str(pe.HANDLING_PER_ORDER),
        "headroom_inc": str(headroom), "pct_below_amazon": str(round((1 - b["shelf_inc"] / amz) * 100, 2)),
        "workings": {k: str(round(v, 4)) for k, v in econ.items()} | {"basis": basis["location"], "cost_rule": basis.get("rule"),
                                                                    "factor": str(basis["factor"]), "vat_on_cost": str(basis["vat"]),
                                                                    "supplier_gbp": str(cost), "dhl_total_at_moq": str(b["total"]),
                                                                    "duty_priced": True, "duty_unit_gbp": str(DUTY_UNIT_GBP),
                                                                    "pack_multiple": pack, "min_qty_for_supplier_mov": min_qty},
        "moq_rule": PASS_OPTIMISE, "moq_pass": PASS_OPTIMISE,
        "optimiser": {"segment": segment, "prior": prior, "discount": str(b["d"]), "moq": q, "expected_profit_per_enquiry": round(best[0], 4),
                      "conversion": round(pe.conversion(b["d"], prior), 4), "p_need_at_least_moq": round(p_at_least, 4),
                      "expected_units": round(units, 2), "candidates_clearing_floor": candidates, "grid": [len(qs), len(pe.UNDERCUT_GRID)],
                      "capacity_factor": round(b["scale"], 4), "our_units_over_horizon": round(b["ours"], 1) if b["ours"] is not None else None,
                      "market_units_over_horizon": round(market_units, 1) if market_units else None, "supply_all_distributors": supply,
                      "trade_ceiling_ex": str(b["trade_ex"]) if b["trade_ex"] is not None else None,
                      "trade_ceiling_bound": b["trade_ex"] is not None and b["price_ex"] == floor2(b["trade_ex"]),
                      "above_trade_list": b["above_trade"]},
        "notes": ([DUTY_NOTE] if basis.get("import") else []) + offer_notes(o)}


def price_product_optimised(row: dict[str, Any], item: dict[str, Any], amz: Decimal, pool: list[tuple[int, dict[str, Any]]],
                            usable: list[tuple[int, dict[str, Any]]], quotes: Callable[[list[int]], dict[int, Decimal | None]],
                            sig: dict[str, Any], h: Decimal,
                            quotes_nl: Callable[[list[int]], dict[int, Decimal | None]] | None = None) -> dict[str, Any]:
    """PRICING_MODE optimise: every offer in the pool (the 2% band first, then each single offer) is optimised and the one with the
    highest expected contribution per enquiry wins; held when none clears the floor."""
    supply = sum(int(o["stock"] or 0) for _r, o in usable)
    segment = pe.segment(sig, len(usable), supply)[0]
    prior, prior_source = pe.learned_prior(pe.DEMAND_PRIORS[segment], (learning_summary().get("segments") or {}).get(segment))
    market_units = pe.horizon_market_units(sig)
    trade = [o for _r, o in usable]
    best: tuple[float, int, dict[str, Any], dict[str, Any]] | None = None
    first: dict[str, Any] | None = None
    for rank, o in pool:
        result = optimise_offer(amz, o, quotes, h, prior, segment, market_units, supply, trade)
        first = first or result
        if result["verdict"] == "price":
            value = result["optimiser"]["expected_profit_per_enquiry"]
            if o.get("band"):   # the pool carries several suppliers' stock and survives the cheapest running out: preferred within 2%
                value *= float(1 + pe.BAND_DELTA)
            if best is None or value > best[0]:
                best = (value, rank, o, result)
        else:   # a missing quote for one offer never stops the others (Codex optimiser R1 P2): quotes are cached per quantity
            row["supplier_choice"]["skipped"].append(offer_summary(o, rank) | {"reason": result["reason"]})
    if best is None:
        row |= {k: v for k, v in (first or {}).items() if k in ("stock", "reason")}
        if len(usable) > 1:
            row["reason"] += f" (none of {len(usable)} offers{' or their 2% band' if pool and pool[0][0] == 0 else ''})"
        row["engine"] = engine_record(row, sig, usable, amz, h)
        return row
    _value, rank, o, result = best
    row |= result | {"supplier_gbp_visible": str(round2(o["cost"])), "supplier_location": sheet_location(o["basis"])}
    row["optimiser"]["prior_source"] = prior_source
    row["supplier_choice"]["chosen"] = offer_summary(o, rank)
    row["nl"] = price_nl(row, item, o, quotes_nl, prior, trade)
    row["ladder"] = build_ladder(row, o, quotes, quotes_nl)
    prove_order_quantities(row, o, quotes, quotes_nl)
    if row["verdict"] != "price":
        row["engine"] = engine_record(row, sig, usable, amz, h)
        return row
    row["engine"] = engine_record(row, sig, usable, amz, h)
    return row


def quantity_segments(lo: int, hi: int) -> list[tuple[int, int]]:
    """The order quantities [lo, hi] in proof segments: [lo, lo], then doubling ranges ([lo+1, 2lo+1], ...), the last cut at hi. The
    boundaries depend on lo only, so a proof to a larger hi re-uses every segment top below it."""
    segs = [(lo, lo)] if lo <= hi else []
    a = lo + 1
    while a <= hi:
        b = min(hi, 2 * a - 1)
        segs.append((a, b))
        a = b + 1
    return segs


def prove_range(lo: int, hi: int, totals: Callable[[list[int]], dict[int, Decimal | None]], net_at: Callable[[Decimal], Decimal],
                shelf_ex: Decimal) -> tuple[int, list[dict[str, Any]]]:
    """(Q, proof): the largest Q in [lo, hi] such that EVERY order quantity in [lo, Q] clears the never-lose floor at this price (Codex full
    QA BIZ-01). Each segment [a, b] is proven with a bound that holds at every quantity in it: delivery per unit = the DHL total at b / a
    (a DHL total never falls as the quantity rises) and handling over a. net_at(freight per unit) = net per unit before handling.
    Q = lo - 1 when not even lo is proven; a missing quote stops the proof there (fail closed)."""
    proof: list[dict[str, Any]] = []
    proven = lo - 1
    for a, b in quantity_segments(lo, hi):
        total = totals([b]).get(b)
        if total is None:
            proof.append({"from": a, "to": b, "ok": False, "why": "no DHL quote"})
            break
        ok = pe.floor_ok(net_at(total / a), a, shelf_ex)
        proof.append({"from": a, "to": b, "dhl_total_top": str(total), "ok": ok})
        if not ok:
            break
        proven = b
    return proven, proof


def prove_order_quantities(row: dict[str, Any], o: dict[str, Any], quotes: Callable[[list[int]], dict[int, Decimal | None]],
                           quotes_nl: Callable[[list[int]], dict[int, Decimal | None]] | None) -> None:
    """Codex full QA BIZ-01: a buyer may order any quantity from the MOQ up to the published maximum, so the base price is proven over
    [MOQ, first ladder break - 1] (the breaks are proven over their own ranges by build_ladder) for the UK and, when there is one, the NL
    price. The proven top becomes the per-order maximum (_wcmmq_max_qty); when the base price cannot be proven up to the first break the
    ladder is dropped and the maximum stops at the last proven quantity. An NL price proven over a shorter range than the UK one is held
    (one maximum serves both). Not provable even at the MOQ: the row holds."""
    q, cost, basis = int(row["moq"]), o["cost"], o["basis"]
    ladder = row.get("ladder") or {"tiers": [], "notes": []}
    cap = int(ladder.get("cap") or min(int(o.get("max_order_qty") or o["stock"] or 0), STOCK_CAP_MOQS * q))
    tiers = ladder.get("tiers") or []
    base_top = int(tiers[0]["qty"]) - 1 if tiers else cap
    price_inc, shelf_ex = dec(row["price_inc"]), dec(row["shelf_ex"])
    uk_q, uk_proof = prove_range(q, base_top, quotes, lambda f: unit_economics(cost, price_inc, f, basis, duty_unit=DUTY_UNIT_GBP)["net_gp_unit"],
                                 shelf_ex)
    proof: dict[str, Any] = {"base_uk": uk_proof}
    nl = row.get("nl") or {}
    if nl.get("verdict") == "price":
        nl_q, nl_proof = (prove_range(q, base_top, quotes_nl, lambda f: pe.nl_unit_net(cost * basis["factor"], dec(nl["price_ex"]), f),
                                      dec(nl["shelf_ex"])) if quotes_nl else (q - 1, []))
        proof["base_nl"] = nl_proof
        if nl_q < min(uk_q, base_top):
            row["nl"] = {"verdict": "hold", "reason": f"the NL price is proven only up to {nl_q} units (UK {min(uk_q, base_top)})",
                         "vat": nl.get("vat")}
    if uk_q < q:
        row |= {"verdict": "hold", "reason": "the price cannot be proven for an order of its own MOQ on these DHL quotes",
                "quantity_proof": proof}
        return
    if uk_q < base_top:
        if tiers:
            ladder["notes"] = (ladder.get("notes") or []) + [f"base price proven only up to {uk_q} (first break {tiers[0]['qty']}): ladder dropped"]
        ladder["tiers"] = []
        maximum = uk_q
    else:
        maximum = cap
    row["ladder"] = ladder
    row["max_order_qty"] = maximum
    row["quantity_proof"] = proof | {"max_order_qty": maximum, "base_top": base_top, "cap": cap}


def keep_top(row: dict[str, Any]) -> int | None:
    """The largest order a kept price may take: today's largest usable stock, capped at STOCK_CAP_MOQS x the store MOQ."""
    moq = row.get("current_moq")
    stocks = [int(o["stock"]) for o in row.get("usable_offers") or [] if o.get("stock") is not None]
    return min(max(stocks), STOCK_CAP_MOQS * int(moq)) if moq and stocks else None


def learning_summary() -> dict[str, Any]:
    """pricing_learning.py's per-segment enquiry/order counts ({} until it has run). Read once per process."""
    global _LEARNING
    if _LEARNING is None:
        try:
            _LEARNING = json.loads((_state_value("OUT") / "learning" / "summary.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _LEARNING = {}
    return _LEARNING


_LEARNING: dict[str, Any] | None = None


def eur_gbp(item: dict[str, Any], o: dict[str, Any]) -> Decimal | None:
    """GBP per EUR from the offers' own conversion (price_gbp / price on a EUR offer), the chosen offer first."""
    listed = item.get("offers") if isinstance(item.get("offers"), list) else item.get("offers_considered")
    for offer in [o.get("offer") or {}] + [x for x in (listed or []) if isinstance(x, dict)]:
        native_price, converted_price = dec(offer.get("price")), dec(offer.get("price_gbp"))
        if str(offer.get("currency") or "").upper() == FEED_CURRENCY and native_price and converted_price and native_price > 0:
            return converted_price / native_price
    return None


def amazon_de_problem(de: dict[str, Any] | None, now: datetime | None = None) -> str | None:
    if not de or dec(de.get("price_inc_vat")) is None:
        return "no Amazon.de price"
    observed = de.get("observed_utc")
    try:
        age = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(str(observed).replace("Z", "+00:00"))).total_seconds() / 86400
    except ValueError:
        return "Amazon.de price has no date"
    return "stale Amazon.de price" if age > MAX_AMAZON_AGE_DAYS else None


def price_nl(row: dict[str, Any], item: dict[str, Any], o: dict[str, Any], quotes_nl: Callable[[list[int]], dict[int, Decimal | None]] | None,
             prior: dict[str, float], trade: list[dict[str, Any]] | None) -> dict[str, Any]:
    """The Netherlands price at the UK row's MOQ for the same supplier offer (one store MOQ): the discount below Amazon.de (as a Dutch buyer
    pays it) with the highest expected profit that clears the never-lose floor VAT-neutrally (pricing_engine section 2). Held, with the
    reason, when anything is missing: the store then sells nothing to NL buyers at a price for that product."""
    out: dict[str, Any] = {"verdict": "hold", "reason": ""}
    if quotes_nl is None:
        return out | {"reason": "NL not priced on this run"}
    basis = o["basis"]
    if basis.get("location") != "EU" or basis.get("rule"):
        return out | {"reason": "only an EU-sourced offer is priced for the NL"}
    supplier_cc = str((o.get("offer") or {}).get("country") or "EU").strip().upper()
    rate, why = founder_vat_rule.rate_for("NL", "NL", supplier_cc)
    out["vat"] = {"rule": "founder_vat_rule.rate_for(buyer NL, destination NL, supplier)", "rate_on_purchase": rate, "why": why,
                  "treatment": "VAT paid on the purchase is reclaimed; NL VAT charged on the sale is paid over: VAT-neutral in the margin"}
    de = item.get("amazon_de")
    problem = amazon_de_problem(de)
    fx = eur_gbp(item, o)
    if problem or fx is None:
        return out | {"reason": problem or f"no {FEED_CURRENCY}->{SOURCE_CURRENCY} rate on the offers"}
    amz = round2(pe.amazon_nl_inc(dec(de["price_inc_vat"]) * fx))
    sig_de = item.get("signals_de") or {}
    h = pe.headroom(amz, sig_de["sigma_daily"]) if sig_de.get("sigma_daily") is not None else HEADROOM_INC
    q = int(row["moq"])
    total = quotes_nl([q]).get(q)
    if total is None:
        return out | {"reason": f"no DHL quote to the NL for {q} units"}
    single = int(o.get("max_order_qty") or o["stock"] or 0)
    real = o["cost"] * basis["factor"]
    value_cost = pe.band_cost_for(o, q)
    freight = total / q
    allowance = (total * (1 + pe.NL_VAT) / q).quantize(TWO, rounding=ROUND_CEILING)
    ship_unit = ship_unit_for(total, q)
    trade_ex = pe.trade_ceiling_ex(trade, q) if trade else None
    best: tuple[float, dict[str, Any]] | None = None
    for d in pe.UNDERCUT_GRID:
        cap = amz * (1 - Decimal(str(d)))
        line = floor2(cap - allowance - h)
        ex = floor2(line / (1 + pe.NL_VAT))
        while ex > 0 and round2(ex * (1 + pe.NL_VAT)) > line:
            ex -= TWO
        for ex in [ex] + ([floor2(trade_ex)] if trade_ex is not None and ex > trade_ex else []):
            if ex <= 0:
                continue
            shelf_ex = ex + ship_unit
            shelf_inc = round2(shelf_ex * (1 + pe.NL_VAT))
            if shelf_inc > cap - h:
                continue
            net = pe.nl_unit_net(real, ex, freight)
            if net <= 0 or not pe.floor_ok(net, q, shelf_ex):
                continue
            value_net = pe.nl_unit_net(value_cost * basis["factor"], ex, freight) if value_cost is not None else net
            d_eff = float(1 - shelf_inc / amz)
            above = trade_ex is not None and ex > trade_ex
            value = pe.expected_profit(d_eff, q, shelf_ex, value_net, prior, single) * (pe.TRADE_ACCESS_SHARE if above else 1.0)
            if best is None or value > best[0] + 1e-9:
                best = (value, {"price_ex": str(ex), "ship_unit_ex": str(ship_unit), "shelf_ex": str(shelf_ex), "shelf_inc": str(shelf_inc),
                                "discount": str(round(d_eff, 4)), "margin_unit": str(round2(net)), "margin_total": str(round2(pe.order_net(net, q))),
                                "above_trade_list": above, "trade_ceiling_ex": str(trade_ex) if trade_ex is not None else None})
    out |= {"amazon_de_inc_eur": str(de["price_inc_vat"]), "eur_gbp": str(round(fx, 6)), "amazon_nl_inc": str(amz), "headroom_inc": str(h),
            "dhl_total_nl": str(total), "moq": q, "vat_rate": str(pe.NL_VAT)}
    if best is None:
        return out | {"reason": f"no discount clears the {pe.MIN_NET_PCT * 100:.0f}% net floor below Amazon.de's price for NL buyers"}
    return out | best[1] | {"verdict": "price", "expected_profit_per_enquiry": round(best[0], 4)}


def build_ladder(row: dict[str, Any], o: dict[str, Any], quotes: Callable[[list[int]], dict[int, Decimal | None]],
                 quotes_nl: Callable[[list[int]], dict[int, Decimal | None]] | None) -> dict[str, Any]:
    """Margin-safe volume breaks at pricing_engine.LADDER_MULTIPLES x MOQ (whole packs). The tier plugin applies a break's discount to
    every quantity from it up to the next break, and the last break up to the most one order can take (the published stock:
    min(one supplier's stock, STOCK_CAP_MOQS x MOQ)). So each discount is proven over its whole range with a bound that holds at every
    quantity in it: delivery per unit = the DHL total at the range's TOP / the range's BOTTOM (a DHL total never falls as the quantity
    rises) and handling over the bottom quantity (Codex v4 R1 P1). The UK price and, when the product has one, the NL price must both
    clear the floor; the discount is taken wholly off the goods price. Built top-down so each break knows its range; a break no deeper
    than the one below it is dropped and the lower break re-proven over the merged range."""
    q, pack = int(row["moq"]), order_rules(o)[0]
    single = int(o.get("max_order_qty") or o["stock"] or 0)
    cap = min(single, STOCK_CAP_MOQS * q)
    price_ex, shelf_ex, ship_moq = dec(row["price_ex"]), dec(row["shelf_ex"]), dec(row["ship_unit_ex"])
    nl = row.get("nl") if (row.get("nl") or {}).get("verdict") == "price" else None
    cost, basis = o["cost"], o["basis"]
    notes: list[str] = []
    breaks = sorted({b for b in (round_up_to(k * q, pack) for k in pe.LADDER_MULTIPLES) if q < b <= cap})

    def prove(qk: int, top: int) -> dict[str, Any] | None:
        totals = quotes(sorted({qk, top}))
        total_k, total_top = totals.get(qk), totals.get(top)
        total_nl_top = quotes_nl([top]).get(top) if nl and quotes_nl else None
        if total_k is None or total_top is None or (nl and total_nl_top is None):
            notes.append(f"no DHL quote for the break at {qk} (range to {top}): no break there")
            return None
        freight = total_top / qk

        def uk_ok(delta: Decimal) -> bool:
            goods = price_ex - delta * shelf_ex
            if goods <= 0:
                return False
            econ = unit_economics(cost, round2(goods * (1 + UK_VAT)), freight, basis, duty_unit=DUTY_UNIT_GBP)
            return pe.floor_ok(econ["net_gp_unit"], qk, shelf_ex * (1 - delta))

        def nl_ok(delta: Decimal) -> bool:
            n_shelf = dec(nl["shelf_ex"])
            goods = dec(nl["price_ex"]) - delta * n_shelf
            return goods > 0 and pe.floor_ok(pe.nl_unit_net(cost * basis["factor"], goods, total_nl_top / qk), qk, n_shelf * (1 - delta))

        econ0 = unit_economics(cost, dec(row["price_inc"]), freight, basis, duty_unit=DUTY_UNIT_GBP)
        delta = pe.ladder_target(shelf_ex, ship_moq, ship_unit_for(total_k, qk), econ0["net_gp_unit"], qk)
        while delta > 0 and not (uk_ok(delta) and (nl is None or nl_ok(delta))):
            delta -= pe.LADDER_STEP
        if delta <= 0:
            return None
        return {"qty": qk, "discount": str(delta), "range_top": top, "dhl_total": str(total_k), "dhl_total_top": str(total_top),
                "dhl_total_nl_top": str(total_nl_top) if total_nl_top is not None else None}

    chosen: dict[int, dict[str, Any]] = {}
    top = cap
    for qk in reversed(breaks):
        got = prove(qk, top)
        if got:
            chosen[qk] = got
            top = qk - 1
    while True:   # breaks only grow: drop a higher break that is not deeper, and re-prove the lower one over the merged range
        ks = sorted(chosen)
        hi = next((h for lo, h in zip(ks, ks[1:]) if Decimal(chosen[h]["discount"]) <= Decimal(chosen[lo]["discount"])), None)
        if hi is None:
            break
        lo = max(k for k in ks if k < hi)
        merged_top = chosen.pop(hi)["range_top"]
        got = prove(lo, merged_top)
        if got:
            chosen[lo] = got
        else:
            chosen.pop(lo)
            notes.append(f"the break at {lo} does not hold up to {merged_top}: dropped")
    if not breaks:
        notes.append(f"no break fits within the published stock ({cap})")
    return {"tiers": [chosen[k] for k in sorted(chosen)], "notes": notes, "cap": cap,
            "rule": "delivery saving + 50% of the margin above the 5% floor, max 10%; each break floor-proven over its whole range, UK and NL"}


def price_product(item: dict[str, Any], quotes: Callable[[list[int]], dict[int, Decimal | None]],
                  quotes_nl: Callable[[list[int]], dict[int, Decimal | None]] | None = None) -> dict[str, Any]:
    """The whole per-product algorithm (refuses to run without the compulsory real-price factor, founder 2026-11-23). Walks the supplier offers cheapest first and takes the first whose stock covers its MOQ.
    Pure apart from quotes() (cached per quantity, so later offers cost few quotes). Returns the plan row incl. private workings."""
    factor_problem = real_price_factor_problem()
    if factor_problem:
        raise SystemExit(factor_problem)
    row: dict[str, Any] = {"ean13": item.get("ean13"), "sku": item.get("sku"), "store_id": item.get("store_id"), "verdict": "hold", "reason": ""}
    if item.get("listing_upi") is not None:   # UPI M11: the listing's product_key rides along (NULL with its status unless RESOLVED)
        row |= upi_keys.upi_fields(item["listing_upi"]) | {"upi_asin": item.get("listing_upi_asin") or ""}
    problems = [p for p in (item.get("problems") or []) if not str(p).startswith(REDECIDED_PROBLEMS)] + list(item.get("join_problems") or [])
    amazon = item.get("amazon") or {}
    amz = dec(amazon.get("price_inc_vat"))
    row["amazon_inc"] = str(amz) if amz is not None else None
    offers = candidate_offers(item)
    row |= {"stock": offers[0]["stock"], "supplier_choice": {"chosen": None, "skipped": []}}
    for problem in (amazon_problem(amazon), None if item.get("store_id") else "not in store"):
        if problem:
            problems.append(problem)
    usable = [(rank, o) for rank, o in enumerate(offers, start=1) if not offer_problem(o)]
    if not usable:
        problems.append(offer_problem(offers[0]) or "no supplier offer")
    else:   # today's usable offers, cheapest landed first: what keep_problem() verifies a kept price against when the row is held
        row["usable_offers"] = [{"name": o["offer"].get("name") or o["offer"].get("supplier"), "cost": str(o["cost"]), "location": o["basis"]["location"],
                                 "stock": o["stock"], "cost_rule": o["basis"].get("rule"), "unit": o["offer"].get("unit"),
                                 "mov_gbp": o["offer"].get("mov_gbp")} for _rank, o in usable[:KEEP_OFFERS]]
        row["usable_offers_total"] = len(usable)
    sig = item.get("signals") or {}
    # statistical headroom when the Keepa Buy Box history gives a volatility, else the fixed HEADROOM_INC (pricing_engine.headroom)
    h = pe.headroom(amz, sig["sigma_daily"]) if amz is not None and amz > 0 and sig.get("sigma_daily") is not None else HEADROOM_INC
    if problems:
        row["reason"] = "; ".join(dict.fromkeys(problems))
        row["engine"] = engine_record(row, sig, usable, amz, h)
        return row
    band = pe.build_band([o for _rank, o in usable]) if BAND_POOLING else None
    pool = ([(0, band)] if band else []) + usable   # rank 0 = the pooled band, then every single offer cheapest first (fallback)
    skipped = row["supplier_choice"]["skipped"]
    if PRICING_MODE == "optimise":
        skipped += [offer_summary(o, rank) | {"reason": offer_problem(o)} for rank, o in enumerate(offers, start=1) if offer_problem(o)]
        return price_product_optimised(row, item, amz, pool, usable, quotes, sig, h, quotes_nl)
    skipped += [offer_summary(o, rank) | {"reason": offer_problem(o)} for rank, o in enumerate(offers, start=1) if offer_problem(o)]
    first_result: dict[str, Any] | None = None
    reasons: list[str] = []
    reach: list[bool | None] = []
    for mode in (PASS_LOOP, PASS_EXACT, PASS_PCT):
        walk = pool
        if mode == PASS_EXACT:   # only when the GBP 250 pass failed every offer on stock or margin (never on a quote or a rule)
            if len(reasons) != len(pool) or not all(r.startswith(("MOQ > stock", NO_GP_REASON)) for r in reasons):
                break
            reach = [target_reachable(amz, o, quotes, h) for _rank, o in pool]
            row["stock_short"] = {"offers": len(pool), "reachable": reach}
            walk = [ro for ro, r in zip(pool, reach) if r is True]   # GBP 250 at its own price: price there, not at 5%
            if not walk and any(r is None for r in reach):
                break                                                   # unproven: a missing quote never opens the 5% floor
        if mode == PASS_PCT and (not reach or any(r is not False for r in reach)):
            break   # the 5% floor only when NO usable offer can reach GBP 250 at any quantity in its stock (target_reachable)
        for rank, o in walk:
            result = price_with_offer(amz, o, quotes, mode=mode, headroom=h)
            first_result = first_result or result
            if result["verdict"] == "price":
                row |= result | {"supplier_gbp_visible": str(round2(o["cost"])), "supplier_location": sheet_location(o["basis"])}
                row["supplier_choice"]["chosen"] = offer_summary(o, rank)
                row["engine"] = engine_record(row, sig, usable, amz, h)
                return row
            if mode == PASS_LOOP:
                reasons.append(result["reason"])
            (skipped if mode == PASS_LOOP else row["supplier_choice"].setdefault(f"skipped_{mode}", [])).append(
                offer_summary(o, rank) | {"reason": result["reason"]})
            if result["reason"].startswith("no DHL quote"):
                break
        if mode == PASS_EXACT and walk:
            break   # a reachable offer that still did not price (a rule, not stock): hold rather than drop to 5%
    row |= {k: v for k, v in first_result.items() if k in ("rounds", "stock", "reason")}
    if len(usable) > 1:
        row["reason"] += f" (cheapest of {len(usable)} offers{' and their 2% band' if band else ''}; none could meet its MOQ)"
    row["engine"] = engine_record(row, sig, usable, amz, h)
    return row


# ------------------------------------------------------------ pure: joins/IO shapes ----

def ean13(value: Any) -> str:
    """Digits only, left-padded to GTIN-13 (a feed loses leading zeros; a 14-digit GTIN with a leading 0 becomes 13)."""
    digits = str(int(value)) if isinstance(value, float) and value.is_integer() else re.sub(r"\D", "", str(value or ""))
    return digits.lstrip("0").zfill(13) if digits else ""


def same_gtin(a: Any, b: Any) -> bool:
    da, db = re.sub(r"\D", "", str(a or "")), re.sub(r"\D", "", str(b or ""))
    return bool(da) and bool(db) and da.zfill(14) == db.zfill(14)


def join_store(item: dict[str, Any], candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """The store product for an input row by SKU (case/punctuation-insensitive), confirmed by EAN when the store holds one."""
    key = moq_sync.norm_sku(item.get("sku"))
    hits = [p for p in candidates if moq_sync.norm_sku(p.get("sku")) == key and key]
    if not hits:
        return {"join_problems": ["not in store"]}
    if len(hits) > 1:
        return {"join_problems": [f"{len(hits)} store products share the SKU"]}
    product = hits[0]
    gtin = product.get("global_unique_id") or next((m.get("value") for m in product.get("meta_data", []) if m.get("key") in ("_global_unique_id", "ean", "_ean")), "")
    problems = ["SKU/EAN disagreement"] if gtin and item.get("ean13") and not same_gtin(gtin, item["ean13"]) else []
    status = str(product.get("status") or "publish")   # controller 2026-12-03: a page that is not public carries no price decision (a real hold, never transient)
    if status != "publish":
        problems.append(f"page {status}")
    meta = {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}
    ff, wc = moq_sync.whole_moq(str(meta.get("ff_moq") or "")), moq_sync.whole_moq(str(meta.get("_wcmmq_min_qty") or ""))
    # the MOQ checkout really enforces: both fields set and equal, the plugin enabled, not enquiry only (Codex PR 291 R2 P1)
    enforced = bool(ff and ff == wc and str(meta.get("_wcmmq_enable") or "") == "yes" and str(meta.get("envision_enquiry_only") or "") != "yes")
    return {"store_id": int(product["id"]), "store": {k: product.get(k) for k in ("regular_price", "sale_price", "manage_stock", "stock_quantity", "weight", "dimensions")}
            | {"price_ex_ship": meta.get(META_PRICE_EX_SHIP), "ship_unit_ex": meta.get(META_SHIP_UNIT), "moq": ff if enforced else None},
            "store_upi_ids": {"universal_id": meta.get(upi_keys.STAMP_META), "gtin": meta.get(upi_keys.GTIN14_META) or gtin},
            "join_problems": problems}


UPI_MISMATCH = "UPI: listing and EAN resolve to different products"


def attach_listing_upi(inputs: list[dict[str, Any]], fetch: Callable[[dict[int, Any]], dict[int, dict[str, Any]]] | None = None) -> dict[str, Any]:
    """UPI migration M11 (dark until ENVISION_UPI_IDENTITY=1): each joined listing's product_key (contract 3.2, keyed by store_id),
    and a hold when the listing and the EAN it is priced from resolve to two different products. The UPI being unreachable leaves
    every listing NULL with its status; it never blocks pricing by itself."""
    if not upi_keys.enabled():
        return {}
    listings = {int(i["store_id"]): i.get("store_upi_ids") or {"gtin": i.get("ean13")} for i in inputs if i.get("store_id")}
    receipt: dict[str, Any] = {"listings": len(listings)}
    try:
        keys = (fetch or upi_keys.fetch_listing_keys)(listings)
    except Exception as exc:  # noqa: BLE001 - class only (a driver message can carry the DSN)
        keys, receipt["error"] = upi_keys.unresolved_listing(listings), type(exc).__name__
    mismatched = 0
    for item in inputs:
        if not item.get("store_id"):
            continue
        got = keys.get(int(item["store_id"])) or upi_keys.unresolved_listing([item["store_id"]])[int(item["store_id"])]
        item["listing_upi"] = got
        source = item.get("product_key") if item.get("upi_status") == "RESOLVED" else None
        # D3b (Codex M11 R1-002): the sheet's UPI ASIN must belong to the listing's own product. The item's ASIN comes from the
        # UPI for the EAN's product, so it is the listing's only when both resolved to the same key; otherwise the cell stays blank.
        same = source is not None and got.get("product_key") is not None and int(source) == int(got["product_key"])
        item["listing_upi_asin"] = str(item.get("asin") or "") if same else ""
        if source is not None and got.get("product_key") is not None and int(source) != int(got["product_key"]):
            item["join_problems"] = list(item.get("join_problems") or []) + [UPI_MISMATCH]
            mismatched += 1
    receipt |= {"resolved": sum(1 for v in keys.values() if v.get("product_key") is not None), "mismatched": mismatched}
    return receipt


def tier_clear_meta() -> list[dict[str, Any]]:
    """The meta_data that empties the plugin's tier rules, as its own admin save does (an empty array, stored a:0:{})."""
    return [{"key": key, "value": []} for key in TIER_RULE_KEYS]


def tier_rules_present(product: dict[str, Any]) -> list[str]:
    """The tier rule keys holding a rule on a store product (REST meta_data). Empty means the plugin applies no product tier."""
    return sorted({m.get("key") for m in product.get("meta_data", []) if m.get("key") in TIER_RULE_KEYS and m.get("value") not in (None, "", [], {})})


def role_tier_rules_present(product: dict[str, Any]) -> list[str]:
    """Role-based tier rule keys holding a rule. Set Prices never writes these; check reports them for a person to remove."""
    return sorted({m.get("key") for m in product.get("meta_data", []) if ROLE_TIER_KEY.match(str(m.get("key") or "")) and m.get("value") not in (None, "", [], {})})


MOQ_META_KEYS = tuple(moq_sync.set_prices_meta(1))   # ff_moq, ff_moq_status, _wcmmq_enable, _wcmmq_min_qty, envision_enquiry_only
# wc-min-max-quantities' per-line maximum: a pooled band row may not take an order no single band supplier can fill (Codex CWPP P1-02).
# Written with the MOQ on the hourly run: the largest single supplier's stock, or "" (no maximum) for a single-offer row.
MAX_ORDER_KEY = "_wcmmq_max_qty"


def store_update(row: dict[str, Any], with_moq: bool = False) -> dict[str, Any]:
    """The one batch item Set Prices sends for a plan row: the shelf price (price + shipping per piece; cleared when held), the two parts
    as meta, stock and tracking, tier rules cleared. A priced row without its shipping per piece is refused, never sent without shipping."""
    priced = row["verdict"] == "price"
    if priced and dec(row.get("ship_unit_ex")) is None:
        raise SystemExit(f"refused: priced row {row.get('sku')} has no shipping per piece")
    shelf_ex = shelf_prices(dec(row["price_ex"]), dec(row["ship_unit_ex"]))[0] if priced else None
    update: dict[str, Any] = {"id": int(row["store_id"]), "regular_price": str(shelf_ex) if priced else "", "sale_price": ""}
    if row.get("stock") is not None:
        stock = int(row["stock"])     # the chosen supplier's own stock: the published figure never exceeds it
        cap_moq = row.get("moq") or row.get("cap_moq")
        if priced and cap_moq:   # Codex PR 247 P2-02: never advertise more than STOCK_CAP_MOQS orders' worth of one supplier's stock
            stock = min(stock, STOCK_CAP_MOQS * int(cap_moq))   # founder 2026-11-14: min(), so 10 x MOQ never exceeds the supplier stock
        update |= {"manage_stock": True, "stock_quantity": stock}
    ship_meta = [{"key": META_PRICE_EX_SHIP, "value": str(row["price_ex"]) if priced else ""},
                 {"key": META_SHIP_UNIT, "value": str(row["ship_unit_ex"]) if priced else ""}]
    # the hourly run (with_moq): the proven MOQ goes in the SAME batch item as the price, so a new price is never live under an old
    # MOQ, nor the other way round (Codex PR 291 R1 P1)
    moq_meta = ([{"key": k, "value": v} for k, v in moq_sync.set_prices_meta(int(row["moq"])).items()]
                if with_moq and priced and row.get("moq") and row.get("moq_proven", True) else [])
    if moq_meta:
        moq_meta.append({"key": MAX_ORDER_KEY, "value": str(int(row["max_order_qty"])) if row.get("max_order_qty") else ""})
    elif priced:   # a priced write without the MOQ (the daily re-price) still carries its proven maximum (Codex full QA R2-BIZ-01)
        moq_meta = [{"key": MAX_ORDER_KEY, "value": str(int(row["max_order_qty"])) if row.get("max_order_qty") else ""}]
    # v4: the ladder and the NL price were proven at THIS row's MOQ, so they are written only with that MOQ in the same item; anything
    # else (a hold, a kept price, a re-price without its MOQ) clears both, which fails closed: no tier discount, no NL price
    with_plan = bool(moq_meta) and moq_meta[0]["key"] != MAX_ORDER_KEY
    nl = row.get("nl") or {}
    nl_on = priced and with_plan and nl.get("verdict") == "price"
    nl_meta = [{"key": META_NL_PRICE_EX, "value": str(nl["price_ex"]) if nl_on else ""},
               {"key": META_NL_SHIP_UNIT, "value": str(nl["ship_unit_ex"]) if nl_on else ""}]
    tiers = (row.get("ladder") or {}).get("tiers") if priced and with_plan else None
    return update | {"meta_data": ladder_meta(tiers) + ship_meta + nl_meta + moq_meta}


def ladder_meta(tiers: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """The tier plugin meta for a ladder ({qty: % off}, percentage type), or the clear (both rule keys emptied) when there is none."""
    if not tiers:
        return tier_clear_meta()
    rules = {str(int(t["qty"])): format(Decimal(t["discount"]) * 100, "f").rstrip("0").rstrip(".") for t in tiers}
    return [{"key": TIER_PERCENT_KEY, "value": rules}, {"key": "_fixed_price_rules", "value": []}, {"key": TIER_TYPE_KEY, "value": "percentage"}]


def ladder_rules_valid(meta: list[dict[str, Any]]) -> bool:
    """A ladder as ladder_meta writes it: whole quantities > 1 mapped to 0 < % <= 10 (pricing_engine.LADDER_MAX), fixed rules empty,
    type percentage."""
    got = {m["key"]: m["value"] for m in meta}
    rules = got.get(TIER_PERCENT_KEY)
    if len(got) != len(meta) or set(got) != {TIER_PERCENT_KEY, "_fixed_price_rules", TIER_TYPE_KEY} or got["_fixed_price_rules"] != []:
        return False
    if got[TIER_TYPE_KEY] != "percentage" or not isinstance(rules, dict) or not rules:
        return False
    for qty, pct in rules.items():
        if not (isinstance(qty, str) and qty.isdigit() and int(qty) > 1 and isinstance(pct, str)):
            return False
        value = dec(pct)
        if value is None or not (0 < value <= pe.LADDER_MAX * 100):
            return False
    return True


def tier_clear_update(store_id: int) -> dict[str, Any]:
    """A batch item that only empties the tier rules, leaving price and stock as they are (check, on a product it does not re-price)."""
    return {"id": int(store_id), "meta_data": tier_clear_meta()}


def extras_clear_update(store_id: int, max_order_qty: int | None = None) -> dict[str, Any]:
    """v4: empties the tier rules AND the NL price, leaving the UK price and stock as they are: the daily check's fail-closed write for a
    ladder or NL price it cannot verify (NL buyers then get enquiry only; nobody gets a tier discount). With max_order_qty (a ladder was
    cleared) the per-order maximum is cut to it: the quantities the cleared breaks served are not proven at the base price (Codex full QA
    R2-BIZ-02)."""
    cap = [{"key": MAX_ORDER_KEY, "value": str(int(max_order_qty))}] if max_order_qty else []
    return {"id": int(store_id), "meta_data": tier_clear_meta() + [{"key": k, "value": ""} for k in NL_META_KEYS] + cap}


def assert_price_only(payload: dict[str, Any]) -> None:
    """Set Prices sends regular_price, sale_price, manage_stock and stock_quantity, plus meta_data that empties exactly the tier rule
    keys (required on every item, so no Set Prices write leaves a tier discount), and nothing else on the product."""
    if set(payload) - {"update"}:
        raise SystemExit("refused: only batch updates are sent")
    for item in payload["update"]:
        extra = set(item) - STORE_FIELDS
        if extra or "id" not in item:
            raise SystemExit(f"refused: a batch item holds {sorted(extra)}; Set Prices sends price, stock, tracking and the tier clear only")
        meta = item.get("meta_data")
        shaped = isinstance(meta, list) and all(isinstance(m, dict) and set(m) == {"key", "value"} for m in meta)
        tier = [m for m in meta if m.get("key") in TIER_RULE_KEYS + (TIER_TYPE_KEY,)] if shaped else []
        ship = [m for m in meta if m.get("key") in SHIP_META_KEYS + NL_META_KEYS] if shaped else []
        moq = [m for m in meta if m.get("key") in MOQ_META_KEYS] if shaped else []
        cap = [m for m in meta if m.get("key") == MAX_ORDER_KEY] if shaped else []
        tier_clear = sorted(str(m["key"]) for m in tier) == sorted(TIER_RULE_KEYS) and all(m["value"] == [] for m in tier)
        if (not shaped or not (tier_clear or (moq and ladder_rules_valid(tier)))
                or len(tier) + len(ship) + len(moq) + len(cap) != len(meta) or len({m["key"] for m in ship}) != len(ship)
                or any(not isinstance(m["value"], str) or (m["value"] and dec(m["value"]) is None) for m in ship)):
            raise SystemExit(f"refused: meta_data must empty exactly {list(TIER_RULE_KEYS)} and may set only {list(SHIP_META_KEYS)} to a price")
        if moq and not moq_meta_valid(moq):
            raise SystemExit(f"refused: MOQ meta must be exactly moq_sync.set_prices_meta(<whole MOQ>) ({list(MOQ_META_KEYS)})")
        if cap and (len(cap) != 1 or (moq and not max_order_valid(cap[0]["value"], moq))
                    or (not moq and cap[0]["value"] != "" and moq_sync.whole_moq(str(cap[0]["value"])) is None)):
            raise SystemExit(f"refused: {MAX_ORDER_KEY} is sent once: '' (clear) or a whole number (>= the MOQ when sent with it)")


def max_order_valid(value: Any, moq: list[dict[str, Any]]) -> bool:
    """'' (no maximum) or a whole number at least the MOQ it is sent with."""
    if value == "":
        return True
    whole, floor = moq_sync.whole_moq(str(value)), moq_sync.whole_moq(str({m["key"]: m["value"] for m in moq}.get("ff_moq") or ""))
    return isinstance(value, str) and whole is not None and floor is not None and whole >= floor


def moq_meta_valid(moq: list[dict[str, Any]]) -> bool:
    """The MOQ meta a Set Prices write may carry: all of set_prices_meta's keys, once each, with exactly its values for one whole MOQ."""
    got = {m["key"]: m["value"] for m in moq}
    whole = moq_sync.whole_moq(str(got.get("ff_moq") or ""))
    return len(got) == len(moq) and whole is not None and got == moq_sync.set_prices_meta(whole)


def field_matches(key: str, have: Any, want: Any) -> bool:
    if key == "manage_stock":
        return bool(have) == bool(want)
    if want is None:   # a null read before (an unmanaged product's stock_quantity) is only matched by null or empty
        return have in (None, "")
    if want == "":
        return str(have or "") == ""
    return dec(have) is not None and dec(have) == dec(want)


def store_read_back_failures(chunk: list[dict[str, Any]], products: list[dict[str, Any]]) -> list[int]:
    """Ids of written items whose store row does not hold what was sent (a tier clear must leave no tier rule). A missing row fails."""
    got = {int(p["id"]): p for p in products}
    return [u["id"] for u in chunk if u["id"] not in got or not tier_meta_matches(u, got[u["id"]])
            or ("meta_data" in u and not isinstance(got[u["id"]].get("meta_data"), list))  # a tier clear is only proven by the meta it returns
            or not all(field_matches(k, got[u["id"]].get(k), v) for k, v in u.items() if k not in ("id", "meta_data"))
            or not ship_meta_matches(u, got[u["id"]])]


def tier_meta_matches(sent: dict[str, Any], product: dict[str, Any]) -> bool:
    """v4 (Codex R1 P1): the store's tier rules are exactly the ladder the write sent (same breaks and percentages, fixed rules empty), or
    none when it sent the clear. A write without tier meta must leave no tier rule either."""
    sent_rules = next((m["value"] for m in sent.get("meta_data") or [] if m.get("key") == TIER_PERCENT_KEY), [])
    if not sent_rules:
        return not tier_rules_present(product)
    held = {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}
    have = held.get(TIER_PERCENT_KEY)
    if isinstance(have, list):   # PHP arrays with integer keys can come back as a list of {key, value} or a plain list
        return False
    if not isinstance(have, dict) or held.get("_fixed_price_rules") not in (None, "", [], {}) or held.get(TIER_TYPE_KEY) != "percentage":
        return False
    return {str(k): dec(v) for k, v in have.items()} == {str(k): dec(v) for k, v in sent_rules.items()}


def ship_meta_matches(sent: dict[str, Any], product: dict[str, Any]) -> bool:
    """The shipping meta a write sent is what the store now holds (both parts of the shelf price, or both cleared)."""
    held = {m.get("key"): m.get("value") for m in product.get("meta_data") or [] if isinstance(m, dict)}
    sent_meta = sent.get("meta_data") or []
    return (all(field_matches(m["key"], held.get(m["key"]), m["value"]) for m in sent_meta if m.get("key") in SHIP_META_KEYS + NL_META_KEYS)
            and all(str(held.get(m["key"]) or "") == m["value"] for m in sent_meta if m.get("key") in MOQ_META_KEYS + (MAX_ORDER_KEY,)))   # MOQ: exact text


def plan_problems(plan: dict[str, Any], now: datetime, feed_hash: str | None) -> list[str]:
    """Why apply must refuse this plan. Empty means it may run."""
    problems = []
    try:
        made = datetime.strptime(plan["created_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if (now - made).total_seconds() > MAX_PLAN_AGE_HOURS * 3600:
            problems.append(f"plan older than {MAX_PLAN_AGE_HOURS} h")
    except (KeyError, ValueError):
        problems.append("plan has no creation time")
    if plan.get("feed_sha256") and plan["feed_sha256"] != feed_hash:
        problems.append("feed changed since the plan")
    if plan.get("step") != "set_prices_plan":
        problems.append("not a Set Prices plan")
    if plan.get("hash") != rows_hash(plan.get("rows", [])):
        problems.append("plan rows were edited")
    import supplier_api_offers as apis  # noqa: PLC0415  (founder 2026-11-13: etree blocked; a plan made before the block must not run)
    blocked = sorted({str(r.get("sku")) for r in plan.get("rows", []) if r.get("verdict") == "price"
                      and apis.blocked_distributor(name=((r.get("supplier_choice") or {}).get("chosen") or {}).get("name"))})
    if blocked:
        problems.append(f"plan prices {len(blocked)} product(s) from a blocked distributor: {', '.join(blocked[:5])}")
    return problems


def rows_hash(rows: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode("utf-8")).hexdigest()


def file_sha256(path: Path | None) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path and path.exists() else None


# Founder 2026-11-09 "Trust my spreadsheet": the spreadsheet of the last apply stays the source the daily check measures stock, cost and
# Amazon price against, until an apply without one (DB mode) clears it. A verified copy is kept here, so moving the original is harmless.
class FeedProblem(Exception):
    """The active spreadsheet cannot be trusted or kept; the caller refuses rather than switch sources silently."""


def active_feed_file() -> Path:
    return _state_value("OUT") / "active_feed.json"


def stage_feed(feed: Path, expected_sha: str | None) -> dict[str, Any]:
    """Copy the plan's spreadsheet beside the receipts and verify it. Runs BEFORE any store write; raises FeedProblem to refuse the apply."""
    try:
        data = feed.read_bytes()
    except OSError as exc:
        raise FeedProblem(f"spreadsheet unreadable ({type(exc).__name__}): {feed}") from exc
    sha = hashlib.sha256(data).hexdigest()
    if expected_sha and sha != expected_sha:
        raise FeedProblem("spreadsheet changed since the plan")
    copy = _state_value("OUT") / "feeds" / f"{sha[:16]}{feed.suffix}"
    try:
        copy.parent.mkdir(parents=True, exist_ok=True)
        if file_sha256(copy) != sha:
            copy.write_bytes(data)
    except OSError as exc:
        raise FeedProblem(f"spreadsheet copy not written ({type(exc).__name__})") from exc
    if file_sha256(copy) != sha:
        raise FeedProblem("spreadsheet copy does not verify")
    return {"path": str(copy), "sha256": sha, "original": str(feed)}


def publish_feed(record: dict[str, Any] | None, applied_utc: str) -> None:
    """Make the staged spreadsheet the active one (atomic replace, so a concurrent check never reads half a marker); None clears it."""
    marker = active_feed_file()
    if record is None:
        marker.unlink(missing_ok=True)
        return
    tmp = marker.with_name(marker.name + ".tmp")
    tmp.write_text(json.dumps(record | {"applied_utc": applied_utc}, indent=1), encoding="utf-8")
    os.replace(tmp, marker)


def active_feed() -> Path | None:
    """None when no spreadsheet is active (DB mode). A marker that is unreadable, or whose copy is missing or changed, raises FeedProblem:
    only an apply without a spreadsheet may switch the check back to FMS + Supabase."""
    marker = active_feed_file()
    if not marker.exists():
        return None
    try:
        record = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FeedProblem(f"active spreadsheet marker unreadable ({type(exc).__name__})") from exc
    path = Path(record.get("path") or "")
    if not record.get("sha256") or file_sha256(path) != record["sha256"]:
        raise FeedProblem("active spreadsheet copy missing or changed")
    return path


# --------------------------------------------------------------- pure: sheet ----

def col_letter(index: int) -> str:
    out = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(65 + rem) + out
    return out


def sheet_header_plan(header: list[Any]) -> tuple[dict[str, int], list[tuple[int, str]]]:
    """Column index per needed header (case/space-insensitive) and the headers to create at the end of the row. Existing columns never move."""
    lowered = [str(h).strip().lower() for h in header]
    index = {name: lowered.index(name.lower()) for name in (*sheet_cols(), *MOQ_COLS, "SKU", *[v for v in moq_sync.SIZE_HEADERS.values()]) if name.lower() in lowered}
    last = max((i for i, h in enumerate(lowered) if h), default=-1)
    create = []
    for name in sheet_cols():
        if name not in index:
            last += 1
            index[name] = last
            create.append((last, name))
    return index, create


def upi_sheet_asin(row: dict[str, Any]) -> str:
    """The UK ASIN the UPI holds for the row's listing product (attach_listing_upi sets upi_asin only when the listing and the EAN
    resolve to the same product_key), and only for a resolved listing. Anything else: blank, so MOQ.gs makes no ASIN guess."""
    if row.get("upi_status") != "RESOLVED":
        return ""
    return str(row.get("upi_asin") or "")


def store_size_cells(store: dict[str, Any]) -> dict[str, str]:
    """Package size from the store's own weight (kg) and dimensions (cm), keyed like moq_sync.SIZE_HEADERS; only positive values."""
    dims = (store or {}).get("dimensions") or {}
    out = {k: moq_sync.size_text(moq_sync.size_number(dims.get(k))) for k in ("length", "width", "height") if moq_sync.size_number(dims.get(k))}
    weight = moq_sync.size_number((store or {}).get("weight"))
    if weight:
        out["weight_g"] = moq_sync.size_text(weight * 1000)
    return out


def sheet_cells(values: list[list[Any]], rows: list[dict[str, Any]], stamp_text: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Cell writes (A1 range -> value) for the Set Prices rows: the five columns, blank package sizes, and the MOQ columns cleared on priced rows."""
    index, create = sheet_header_plan(values[0])
    data = [{"range": f"{col_letter(i)}1", "values": [[name]]} for i, name in create]
    by_sku = {moq_sync.norm_sku(r["sku"]): r for r in rows if r.get("sku")}
    counts = {"rows": 0, "headers_created": len(create), "size_cells": 0, "moq_cleared": 0}
    for n, line in enumerate(values[1:], start=2):
        sku_i = index.get("SKU")
        row = by_sku.get(moq_sync.norm_sku(line[sku_i] if sku_i is not None and sku_i < len(line) else ""))
        if not row:
            continue
        counts["rows"] += 1
        cell = lambda name: str(line[index[name]]).strip() if name in index and index[name] < len(line) else ""  # noqa: B023, E731
        priced = row["verdict"] == "price"
        write = {COL_PRICE: row["price_inc"] if priced else "", COL_AMAZON: row.get("amazon_inc") or "", COL_UPDATED: stamp_text,
                 COL_SUPPLIER: row.get("supplier_gbp_visible") or "", COL_LOCATION: row.get("supplier_location") or ""}
        if upi_keys.enabled():   # D3b: the listing and its UPI ASIN ("" when the UPI holds none: MOQ.gs then makes no ASIN guess)
            write |= {COL_STORE_ID: str(row.get("store_id") or ""), COL_UPI_ASIN: upi_sheet_asin(row)}
        if priced:
            write |= {name: "" for name in MOQ_COLS if name in index}
            counts["moq_cleared"] += 1
        for key, header in moq_sync.SIZE_HEADERS.items():
            match = next((h for h in index if h.lower() == header), None)
            value = (row.get("store_size") or {}).get(key)
            if match and value and not cell(match):
                write[match] = value
                counts["size_cells"] += 1
        data += [{"range": f"{col_letter(index[name])}{n}", "values": [[value]]} for name, value in write.items()]
    return data, counts


# ----------------------------------------------------------------- inputs ----

def load_product_set(skus: list[str], eans: list[str], feed: Path | None) -> list[dict[str, str]]:
    """The default 16 from products.json (made from the feed on first run), narrowed or extended by --sku / --ean."""
    if _state_value("PRODUCTS_JSON").exists():
        base = json.loads(_state_value("PRODUCTS_JSON").read_text(encoding="utf-8"))
    elif feed:
        base = [{"ean13": r["ean13"], "sku": r["sku"]} for r in read_feed(feed)["rows"]]
        _state_value("OUT").mkdir(parents=True, exist_ok=True)
        _state_value("PRODUCTS_JSON").write_text(json.dumps(base, indent=1), encoding="utf-8")
    else:
        raise SystemExit("no products.json yet: run plan --feed <xlsx> once, or create it")
    want_skus = {moq_sync.norm_sku(s) for s in skus}
    want_eans = {ean13(e) for e in eans}
    if want_skus or want_eans:
        chosen = [p for p in base if moq_sync.norm_sku(p["sku"]) in want_skus or p["ean13"] in want_eans]
        known = {p["ean13"] for p in chosen}
        chosen += [{"ean13": e, "sku": ""} for e in want_eans if e not in known]
        return chosen
    return base


def with_store_skus(inputs: list[dict[str, Any]], products: list[dict[str, str]]) -> list[dict[str, Any]]:
    """The product set's SKU (the store SKU, = MPN) is the join key; a SKU the sources found elsewhere (FMS) is kept as source_sku only."""
    sku_of = {p["ean13"]: p["sku"] for p in products if p.get("sku")}
    return [item | {"sku": sku_of.get(item.get("ean13")) or item.get("sku"), "source_sku": item.get("sku")} for item in inputs]


def read_feed(path: Path) -> dict[str, Any]:
    """The founder feed (Sheet1): MPN / SKU, EAN, Stock, EU Cost Price (EUR), Amazon Price (GBP incl. VAT). FX from the GBP formula's multiplier."""
    import openpyxl  # noqa: PLC0415

    sheet = openpyxl.load_workbook(path, data_only=False).worksheets[0]
    rows = list(sheet.iter_rows(values_only=True))
    head = [re.sub(r"\s+", " ", str(h or "")).strip().lower() for h in rows[0]]
    col = {k: head.index(v) for k, v in (("sku", "mpn / sku"), ("ean", "ean"), ("stock", "stock"), ("eur", "eu cost price"), ("gbp", "gbp"), ("amazon", "amazon price")) if v in head}
    fx = None
    out = []
    for line in rows[1:]:
        if not line or not str(line[col["sku"]] or "").strip():
            continue
        formula = str(line[col["gbp"]] or "") if "gbp" in col else ""
        found = re.search(r"\*\s*([0-9.]+)", formula)
        fx = fx or (dec(found.group(1)) if found else None)
        out.append({"sku": str(line[col["sku"]]).strip(), "ean13": ean13(line[col["ean"]]), "stock": line[col["stock"]], "eur": dec(line[col["eur"]]), "amazon": dec(line[col["amazon"]])})
    return {"fx": fx, "rows": out}


def feed_only_inputs(eans: list[str], feed: Path) -> list[dict[str, Any]]:
    """Stand-in for set_prices_sources.load_inputs while that module is being built: feed-only, every number labelled 'feed'."""
    parsed = read_feed(feed)
    fx = parsed["fx"]
    stamp = datetime.fromtimestamp(feed.stat().st_mtime, timezone.utc)
    age = (datetime.now(timezone.utc) - stamp).total_seconds() / 86400
    by_ean = {r["ean13"]: r for r in parsed["rows"]}
    out = []
    for e in eans:
        r = by_ean.get(e)
        if not r:
            out.append({"ean13": e, "sku": None, "asin": None, "supplier": None, "amazon": None, "problems": ["not in feed"]})
            continue
        gbp = r["eur"] * fx if r["eur"] and fx else None
        out.append({"ean13": e, "sku": r["sku"], "asin": None, "problems": [] if gbp else ["no feed cost or FX"],
                    "supplier": {"name": "feed", "country": SOURCE_ADAPTER["feed_location"], "currency": FEED_CURRENCY, "price": str(r[SOURCE_ADAPTER["feed_cost_key"]]), "price_gbp": str(gbp) if gbp else None, "fx": str(fx),
                                 "stock": r["stock"], "observed_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "feed"},
                    "amazon": {"price_inc_vat": str(r["amazon"]) if r["amazon"] else None, "observed_utc": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "feed", "age_days": round(age, 2)}})
    return out


def load_inputs(eans: list[str], feed: Path | None, refresh_amazon: bool, refresh_all: bool = False, refresh_cap: float | None = None,
                refresh_receipt: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], str]:
    try:
        from set_prices_sources import load_inputs as sources_load  # noqa: PLC0415
    except ImportError:
        if not feed:
            raise SystemExit("set_prices_sources is not built yet; pass --feed <xlsx>") from None
        return feed_only_inputs(eans, feed), "feed_only_fallback"
    if refresh_all or refresh_cap is not None or refresh_receipt is not None:
        return sources_load(eans, feed, refresh_amazon, refresh_all=refresh_all, refresh_cap=refresh_cap,
                            refresh_receipt=refresh_receipt), "set_prices_sources"
    return sources_load(eans, feed, refresh_amazon), "set_prices_sources"


def transient_hold(row: dict[str, Any]) -> bool:
    """A held plan row EVERY reason of which is a passing input failure (TRANSIENT_HOLDS). 'stale Amazon price; no stock' is not:
    the stock-out is real (Codex PR 291 R1 P1)."""
    if row.get("verdict") == "price":
        return False
    reason = re.sub(r" \(cheapest of \d+ offers; none could meet its MOQ\)$", "", str(row.get("reason") or ""))
    parts = [p.strip() for p in reason.split(";") if p.strip()]
    return bool(parts) and all(any(t in p for t in TRANSIENT_HOLDS) for p in parts)


def mark_unrefreshed(inputs: list[dict[str, Any]]) -> None:
    """The hourly run must not re-price from a cached Amazon price: a product whose live refresh failed this run is held as transient,
    so it keeps its current price only if keep_problem() passes (Codex PR 291 R1 P2)."""
    for item in inputs:
        if (item.get("amazon") or {}).get("source") not in FRESH_AMAZON_SOURCES:
            item["problems"] = list(item.get("problems") or []) + [NOT_REFRESHED]


def keep_check(row: dict[str, Any], ceiling_tolerance: Decimal = Decimal(0)) -> tuple[str | None, dict[str, Any] | None]:
    """(why a transient hold must NOT keep its current price, the covering offer). It is kept only when (Codex PR 291 R1/R2 P1):
    no sale price is live; the live shelf price is exactly its two recorded parts; checkout really enforces the store MOQ (join_store);
    today's cheapest usable offer that covers that MOQ (as the pricer walks them) exists; and the current price still makes GBP 250
    there on today's cost, or 5% per unit when stock is short (margin_rule_problem, founder 2026-11-19). (None, offer) = safe to keep;
    kept_update() then re-publishes it with today's capped stock. ceiling_tolerance (default 0) lets the Amazon ceiling be exceeded by that
    fraction: only the hourly run uses it, and only for a product whose last good Amazon refresh is young (run_apply, lease_miss_ages)."""
    offers = [o for o in row.get("usable_offers") or []
              if dec(o.get("cost")) is not None and cost_basis(o.get("location"), o.get("cost_rule")) and o.get("stock") is not None]
    price_ex, ship, moq = dec(row.get("current_price_ex_ship")), dec(row.get("current_ship_unit_ex")), row.get("current_moq")
    if str(row.get("current_sale_ex") or "").strip():
        return "a sale price is live", None
    if not offers:
        return "no usable supplier offer to verify the current price", None
    if price_ex is None or ship is None or not moq:
        return "the current price parts or the enforced store MOQ are unknown", None
    if dec(row.get("current_ex")) != shelf_prices(price_ex, ship)[0]:
        return "the live shelf price does not match its recorded parts", None
    amz_now = dec(row.get("amazon_inc"))
    if amz_now and shelf_prices(price_ex, ship)[1] > amz_now * (1 + ceiling_tolerance):   # Codex optimiser R1 P1: never keep a price above Amazon incl. VAT
        return CEILING_PROBLEM, None
    covering = next((o for o in offers if int(o["stock"]) >= int(moq) and qty_fits(as_candidate(o), int(moq))), None)
    if covering is None:   # Codex PR 297 R1 P1: a Qogita MOQ must also be whole packs and reach the seller minimum
        return (f"no supplier offer covers the store MOQ {moq} in whole packs and at its minimum order value "
                f"(most stock {max(int(o['stock']) for o in offers)})"), None
    cost, basis = dec(covering["cost"]), cost_basis(covering["location"], covering.get("cost_rule"))
    price_inc = round2(price_ex * (1 + UK_VAT))
    # Codex full QA BIZ-02: judged on TODAY's DHL quotes (fetched by the plan for exactly this range), never on the stored freight, and
    # over every quantity the kept listing can take, not only the MOQ
    fresh_quotes = {int(k): dec(v) for k, v in (row.get("keep_quotes") or {}).items()}
    top = keep_top(row)
    if not fresh_quotes or top is None:
        return "no current DHL quote to verify the current price", None
    kept_q, kept_proof = prove_range(int(moq), top, lambda qs: {q: fresh_quotes.get(q) for q in qs},
                                     lambda f: unit_economics(cost, price_inc, f, basis, duty_unit=DUTY_UNIT_GBP)["net_gp_unit"],
                                     shelf_prices(price_ex, ship)[0])
    if kept_q < int(moq):
        return "the current price is below the never-lose floor on today's delivery cost at the store MOQ", None
    covering = covering | {"keep_max_order_qty": kept_q, "keep_proof": kept_proof}
    net = unit_economics(cost, price_inc, fresh_quotes[int(moq)] / int(moq), basis, duty_unit=DUTY_UNIT_GBP)["net_gp_unit"]
    # Stock is short only by the bound at the HIGHEST price it could sell at (Codex R1 P1): the Amazon cap when the row has one, never
    # below today's shelf price; over every usable offer (a truncated list, or one the filter above dropped, proves nothing).
    amz = dec(row.get("amazon_inc"))
    cap = max(amz * (1 - UNDERCUT) if amz else Decimal(0), shelf_prices(price_ex, ship)[1] + HEADROOM_INC)
    listed = row.get("usable_offers") or []
    complete = len(offers) == len(listed) == int(row.get("usable_offers_total") or len(listed))
    short = complete and stock_short(cap_bound_pairs(offers, cap))
    problem = margin_rule_problem(net, int(moq), shelf_prices(price_ex, ship)[0], short)
    if problem:
        return f"the current price on today's cost at the store MOQ: {problem}", None
    return None, covering


def keep_problem(row: dict[str, Any]) -> str | None:
    return keep_check(row)[0]


def kept_update(row: dict[str, Any], covering: dict[str, Any]) -> dict[str, Any]:
    """The store write for a kept product: the same shelf price from the same parts (sale price cleared), today's covering stock capped at
    10 x the enforced MOQ, and that MOQ re-asserted - so a kept product never keeps stale stock or a stale MOQ (Codex PR 291 R2 P1)."""
    return store_update({"store_id": row["store_id"], "sku": row.get("sku"), "verdict": "price", "price_ex": row["current_price_ex_ship"],
                         "ship_unit_ex": row["current_ship_unit_ex"], "stock": int(covering["stock"]), "moq": int(row["current_moq"]),
                         "moq_proven": True, "max_order_qty": covering.get("keep_max_order_qty")}, with_moq=True)


# ------------------------------------------------------------ outside: DHL ----

class QuoteClient:
    """DHL quotes from the site engine: a wp eval-file worker, a batch of quantities per SSH call, cached by (product, q)."""

    def __init__(self) -> None:
        import set_prices_sources
        set_prices_sources.require_live('quote_client_forbidden')
        import live_ops  # noqa: PLC0415

        self.live_ops = live_ops
        self.lock = threading.Lock()
        self.cache: dict[tuple[int, int, str], Decimal | None] = {}
        self.calls = 0
        self.client = self.connect()

    def connect(self) -> Any:
        client = self.live_ops.live_theme_sync.client()
        client.get_transport().set_keepalive(20)
        stdin, out, _ = client.exec_command(f"mkdir -p ~/{REMOTE_DIR} && cat > ~/{REMOTE_DIR}/{WORKER.name} && echo staged", timeout=120)
        stdin.write(WORKER.read_bytes())
        stdin.channel.shutdown_write()
        if "staged" not in out.read().decode("utf-8", "replace"):
            raise SystemExit("could not stage the DHL quote worker")
        return client

    def ask(self, product_id: int, value_ex: Decimal, todo: list[int], dest: dict[str, str] | None = None) -> dict[str, Any] | None:
        """One worker call; None when the SSH call or its answer failed (never cached, so a dropped link is not a 'no quote')."""
        job = {"jobs": {str(product_id): todo}, "value": {str(product_id): float(value_ex)}} | ({"dest": dest} if dest else {})
        arg = base64.b64encode(json.dumps(job).encode()).decode()
        cmd = f"cd ~/{self.live_ops.DOCROOT} && {self.live_ops.WP} eval-file ~/{REMOTE_DIR}/{WORKER.name} {shlex.quote(arg)} 2>/dev/null"
        client = self.client
        try:
            _, text = self.live_ops.ssh_text(client, cmd, 900)
            self.calls += 1
            got = json.loads(text.splitlines()[-1]).get(str(product_id))
            return got if isinstance(got, dict) else None
        except Exception:  # noqa: BLE001
            with self.lock:
                if self.client is client:
                    client.close()
                    self.client = self.connect()
            return None

    def ask_batch(self, jobs: dict[int, list[int]], values: dict[int, Decimal], dest: dict[str, str] | None = None) -> dict[str, Any] | None:
        """One worker call for several products ({product id: [quantities]}): the worker's whole answer, or None when the SSH call or its
        answer failed (the link is then re-made). The daily check's parallel quote pool uses it; the pricers keep ask()/quotes()."""
        job = {"jobs": {str(p): q for p, q in jobs.items()}, "value": {str(p): float(values[p]) for p in jobs}} | ({"dest": dest} if dest else {})
        arg = base64.b64encode(json.dumps(job).encode()).decode()
        cmd = f"cd ~/{self.live_ops.DOCROOT} && {self.live_ops.WP} eval-file ~/{REMOTE_DIR}/{WORKER.name} {shlex.quote(arg)} 2>/dev/null"
        client = self.client
        try:
            _, text = self.live_ops.ssh_text(client, cmd, 900)
            self.calls += 1
            got = json.loads(text.splitlines()[-1])
            return got if isinstance(got, dict) else None
        except Exception:  # noqa: BLE001
            with self.lock:
                if self.client is client:
                    client.close()
                    self.client = self.connect()
            return None

    def quotes(self, product_id: int, value_ex: Decimal, qtys: list[int], dest: dict[str, str] | None = None) -> dict[int, Decimal | None]:
        """DHL totals for q units to dest (default: the UK reference postcode), cached per (product, q, destination)."""
        where = f"{dest['country']} {dest['postcode']}" if dest else "GB"
        todo = [q for q in qtys if (product_id, q, where) not in self.cache]
        if todo:
            got = self.ask(product_id, value_ex, todo, dest) or self.ask(product_id, value_ex, todo, dest)
            if got is None:
                return {q: self.cache.get((product_id, q, where)) for q in qtys}
            for q in todo:
                raw = got.get(str(q))
                if not hasattr(self, 'metadata_cache'):
                    self.metadata_cache = {}
                self.metadata_cache[(product_id, q, where)] = raw.get('input_metadata', {}) if isinstance(raw, dict) else {}
                self.cache[(product_id, q, where)] = dec(raw.get('total') if isinstance(raw, dict) else raw)
        return {q: self.cache[(product_id, q, where)] for q in qtys}

    def quotes_with_metadata(self, product_id, value_ex, qtys, dest=None, *, pricing_settings=None, now=None):
        """Private per-quantity packets. Legacy scalar answers carry no source proof."""
        totals = self.quotes(product_id, value_ex, qtys, dest)
        where = f"{dest['country']} {dest['postcode']}" if dest else "GB"
        return {q: {'total': total, 'input_metadata': {'dhl': input_metadata(
            total, getattr(self, 'metadata_cache', {}).get((product_id, q, where), {}),
            pricing_settings, now=now, role='dhl')}} for q, total in totals.items()}

    def close(self) -> None:
        self.client.close()


# --------------------------------------------------------- outside: store, sheet ----

def fetch_store_by_sku(session: Any, api: str, skus: list[str]) -> list[dict[str, Any]]:
    fields = "id,sku,status,regular_price,sale_price,manage_stock,stock_quantity,weight,dimensions,global_unique_id,meta_data"
    out = []
    for sku in sorted({s for s in skus if s}):
        resp = session.get(f"{api}/products", params={"sku": sku, "_fields": fields, "status": "any"}, timeout=60)
        resp.raise_for_status()
        out += resp.json()
    return out


SNAPSHOT_FIELDS = "id,regular_price,sale_price,manage_stock,stock_quantity,meta_data"
QUARANTINE_MARKER_KEY = "envision_hourly_priced"   # the merchant feed skips a lot where this is 1: a quarantined product is also feed-excluded
HOLD_BATCH = 10   # products held, written and released together: the hold window stays short
WRITE_OUTCOMES: list[dict[str, Any]] = []   # PR-3: what write_store did about each product whose read-back mismatched (reset on every call)


def snapshot_store(session: Any, api: str, ids: list[int]) -> dict[int, dict[str, Any]]:
    """The store's current values for the products about to be written (the pre-apply state a mismatch is restored to)."""
    back = session.get(f"{api}/products", params={"include": ",".join(str(i) for i in ids), "per_page": moq_sync.BATCH_CAP, "status": "any",
                                                  "_fields": SNAPSHOT_FIELDS}, timeout=120)
    back.raise_for_status()
    return {int(p["id"]): p for p in back.json()}


SNAPSHOT_KEYS = tuple(SNAPSHOT_FIELDS.split(","))


def snapshot_complete(row: dict[str, Any] | None) -> bool:
    """PR-6: a snapshot row is usable only if every hold-relevant field was actually read: the price and sale price as text, the stock fields,
    and the meta list (the feed marker lives there). Nothing is ever assumed for a field that was not read."""
    return (isinstance(row, dict) and all(k in row for k in SNAPSHOT_KEYS) and isinstance(row["regular_price"], str)
            and isinstance(row["sale_price"], str) and isinstance(row["meta_data"], list)
            and all(isinstance(m, dict) and "key" in m and "value" in m for m in row["meta_data"]))   # every meta entry was read WITH its value


def prior_marker(before: dict[str, Any]) -> str:
    """The feed marker as it was READ before the hold ('' when the meta list was read and the key is not in it)."""
    if not snapshot_complete(before):
        raise SystemExit("refused: the feed marker is never restored from a snapshot that was not fully read")
    held = {m.get("key"): m.get("value") for m in before["meta_data"] if isinstance(m, dict)}
    return str(held.get(QUARANTINE_MARKER_KEY) or "")


def restore_item(sent: dict[str, Any], before: dict[str, Any]) -> dict[str, Any]:
    """The batch item that puts every NON-PRICE field `sent` touched back to the snapshot (an absent meta key goes back to empty). The price and
    the feed marker are not here: they stay held until release_item."""
    held = {m.get("key"): m.get("value") for m in before.get("meta_data") or [] if isinstance(m, dict)}
    item: dict[str, Any] = {"id": sent["id"]}
    for key in sent:
        if key not in ("id", "meta_data", "regular_price"):
            item[key] = before[key]   # as read, including null (an unmanaged product's stock_quantity)
    if "meta_data" in sent:
        item["meta_data"] = [{"key": m["key"], "value": held.get(m["key"], "")} for m in sent["meta_data"]]
    return item


def release_item(pid: int, price: Any, marker: str, sale: Any = None) -> dict[str, Any]:
    """Ends a hold: the price goes live and the feed marker returns to what it was before the hold. The hold also cleared the sale price, so a
    release whose write carries no sale price of its own puts the snapshotted one back."""
    if price is None:
        raise SystemExit("refused: a release never assumes a price")
    item: dict[str, Any] = {"id": pid, "regular_price": str(price), "meta_data": [{"key": QUARANTINE_MARKER_KEY, "value": marker}]}
    if sale is not None:
        item["sale_price"] = str(sale)
    return item


def release_for(update: dict[str, Any], before: dict[str, Any], old_state: bool = False) -> dict[str, Any]:
    """The release of one product, built only from values that were read or that the update itself carries: at the new price (the update's own,
    else the snapshot's) or, after a failed apply, wholly at the old state. A snapshot that was not fully read raises."""
    if not snapshot_complete(before):
        raise SystemExit("refused: no complete pre-write snapshot for the release")
    new = not old_state
    price = update["regular_price"] if new and "regular_price" in update else before["regular_price"]
    sale = None if new and "sale_price" in update else before["sale_price"]
    return release_item(update["id"], price, prior_marker(before), sale)


def quarantine_item(product_id: int) -> dict[str, Any]:
    """Non-purchasable (no price: enquiry only) and feed-excluded (marker on). Nothing else is touched."""
    return {"id": product_id, "regular_price": "", "sale_price": "", "meta_data": [{"key": QUARANTINE_MARKER_KEY, "value": "1"}]}


def assert_recovery_only(payload: dict[str, Any], sent: dict[int, dict[str, Any]], before: dict[int, dict[str, Any]]) -> None:
    """A write around a hold is exactly one of four shapes, for a product in this write only: the hold (price cleared, marker on), the apply
    without its price, the restore built from that product's own snapshot, or the release (price + the marker's previous value)."""
    if set(payload) - {"update"}:
        raise SystemExit("refused: only batch updates are sent")
    for item in payload["update"]:
        pid = item.get("id")
        if pid not in sent:
            raise SystemExit(f"refused: a hold-related write for product {pid}, which this write did not touch")
        if not snapshot_complete(before.get(pid)):
            raise SystemExit(f"refused: product {pid} has no complete pre-write snapshot, so nothing is written to it")
        allowed = [quarantine_item(pid), apply_item(sent[pid]), release_for(sent[pid], before[pid]),
                   restore_item(sent[pid], before[pid]), release_for(sent[pid], before[pid], old_state=True)]
        if item not in allowed:
            raise SystemExit(f"refused: an item for {pid} is not the hold, the apply, its restore or its release")


def apply_item(update: dict[str, Any]) -> dict[str, Any]:
    """The update without its price: it lands while the product is held, and the price follows only at the release."""
    return {k: v for k, v in update.items() if k != "regular_price"}


def restored_ok(item: dict[str, Any], product: dict[str, Any]) -> bool:
    """The read-back row holds what the item wrote. Every field must be PRESENT in the row (an omitted field proves nothing); a meta key that was
    written non-empty must be present with that value, one written empty may be absent or empty."""
    if not isinstance(product.get("meta_data"), list):
        return False
    held = {m.get("key"): m for m in product["meta_data"] if isinstance(m, dict)}
    for m in item.get("meta_data") or []:
        entry = held.get(m["key"])
        if m["value"] in ("", None):
            if entry is not None and entry.get("value") not in ("", None):
                return False
        elif entry is None or "value" not in entry or str(entry["value"]) != str(m["value"]):
            return False
    return all(k in product and field_matches(k, product[k], v) for k, v in item.items() if k not in ("id", "meta_data"))


def post_items(session: Any, api: str, items: list[dict[str, Any]], sent: dict[int, dict[str, Any]], before: dict[int, dict[str, Any]]) -> None:
    payload = {"update": items}
    assert_recovery_only(payload, sent, before)
    session.post(f"{api}/products/batch", json=payload, timeout=180).raise_for_status()


def verified(session: Any, api: str, items: list[dict[str, Any]]) -> set[int]:
    """The ids whose store row matches the item just written (a failed read counts as nothing verified)."""
    try:
        back = snapshot_store(session, api, [i["id"] for i in items])
    except Exception:  # noqa: BLE001
        return set()
    return {i["id"] for i in items if i["id"] in back and restored_ok(i, back[i["id"]])}


def write_chunk_held(session: Any, api: str, chunk: list[dict[str, Any]], before: dict[int, dict[str, Any]]) -> list[int]:
    """PR-3 round 2 (controller 2026-12-03): hold first. Each product is made non-purchasable and feed-excluded and that is read back BEFORE
    anything else is written to it (a product whose hold cannot be verified is not touched at all). The update then lands without its price
    and every field is read back; only a complete match releases the hold, with the new price. A mismatch is restored (stock, MOQ, meta) and,
    only if that read back too, released at its old price and marker; anything else stays held. Failed ids are returned and named in
    WRITE_OUTCOMES; a failure after the hold always leaves the product held."""
    failed: list[int] = []
    incomplete = [u["id"] for u in chunk if not snapshot_complete(before.get(u["id"]))]
    if incomplete:   # PR-6 (controller 2026-12-03): no complete pre-state for every product of the chunk = nothing in the chunk is held or written
        for u in chunk:
            WRITE_OUTCOMES.append({"id": u["id"], "action": "no_complete_snapshot_not_touched", "snapshot_missing_or_partial": u["id"] in incomplete})
        return [u["id"] for u in chunk]
    sent = {u["id"]: u for u in chunk}
    holds = [quarantine_item(i) for i in sent]
    try:
        post_items(session, api, holds, sent, before)
    except Exception as exc:  # noqa: BLE001
        WRITE_OUTCOMES.append({"hold_error": type(exc).__name__, "products": list(sent)})
    held = verified(session, api, holds)
    for pid in sent:
        if pid not in held:
            WRITE_OUTCOMES.append({"id": pid, "action": "hold_unverified_not_written"})
            failed.append(pid)
    live = [sent[i] for i in sent if i in held]
    if not live:
        return failed
    applies = [apply_item(u) for u in live]
    bad_apply: list[int] = []
    try:
        assert_price_only({"update": applies})
        session.post(f"{api}/products/batch", json={"update": applies}, timeout=180).raise_for_status()
        back = session.get(f"{api}/products", params={"include": ",".join(str(u["id"]) for u in live), "per_page": moq_sync.BATCH_CAP,
                                                      "_fields": "id,regular_price,sale_price,manage_stock,stock_quantity,meta_data"}, timeout=120)
        back.raise_for_status()
        bad_apply = store_read_back_failures(applies, back.json())
    except Exception as exc:  # noqa: BLE001
        WRITE_OUTCOMES.append({"apply_error": type(exc).__name__, "products": [u["id"] for u in live]})
        bad_apply = [u["id"] for u in live]
    releases, restored_ids = [], set()
    if bad_apply:
        restores = [restore_item(sent[i], before[i]) for i in bad_apply]
        try:
            if restores:
                post_items(session, api, restores, sent, before)
        except Exception:  # noqa: BLE001
            pass
        restored_ids = verified(session, api, restores)
    for u in live:
        pid = u["id"]
        if pid not in bad_apply:
            releases.append(release_for(u, before[pid]))
        elif pid in restored_ids:
            releases.append(release_for(u, before[pid], old_state=True))   # back to the old consistent state
            WRITE_OUTCOMES.append({"id": pid, "action": "restored"})
        else:
            WRITE_OUTCOMES.append({"id": pid, "action": "held", "why": "restore not verified: stays non-purchasable and feed-excluded"})
    if releases:
        release_raised = False
        try:
            post_items(session, api, releases, sent, before)
        except Exception as exc:  # noqa: BLE001
            release_raised = True   # it may have landed in part or in full: either way it is not a clean release, so the product is closed again and named
            WRITE_OUTCOMES.append({"release_error": type(exc).__name__, "products": [r["id"] for r in releases]})
        done = set() if release_raised else verified(session, api, releases)
        for r in releases:
            if r["id"] not in done:   # the release did not read back clean: close the product again
                WRITE_OUTCOMES.append({"id": r["id"], "action": "release_failed_held"})
                try:
                    post_items(session, api, [quarantine_item(r["id"])], sent, before)
                except Exception:  # noqa: BLE001
                    pass
                if r["id"] not in verified(session, api, [quarantine_item(r["id"])]):
                    WRITE_OUTCOMES.append({"id": r["id"], "action": "hold_unverified_after_release_failure"})
                if r["id"] not in bad_apply:
                    bad_apply.append(r["id"])
    return failed + [i for i in bad_apply if i not in failed]


def write_store(session: Any, api: str, updates: list[dict[str, Any]]) -> list[int]:
    """Batch-write the updates product-by-small-batch under a hold (write_chunk_held) and return every product that did not complete cleanly;
    the caller's receipt names them (partial_write_recovery has the detail) and the run exits non-zero."""
    del WRITE_OUTCOMES[:]
    bad: list[int] = []
    for start in range(0, len(updates), HOLD_BATCH):
        chunk = updates[start:start + HOLD_BATCH]
        assert_price_only({"update": chunk})
        try:
            before = snapshot_store(session, api, [u["id"] for u in chunk])
        except Exception as exc:  # noqa: BLE001
            before = {}   # no snapshot request answered: write_chunk_held touches nothing in this chunk and names every product
            WRITE_OUTCOMES.append({"snapshot_error": type(exc).__name__, "products": [u["id"] for u in chunk]})
        bad += write_chunk_held(session, api, chunk, before)
    return bad


def sheet_service() -> tuple[Any, str]:
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import google_sheets_io as sheets  # noqa: PLC0415

    sheet_id = re.search(r"META_ID:\s*'([^']+)'", moq_sync.MOQ_GS.read_text(encoding="utf-8")).group(1)
    service, _sid, errors = sheets.build_sheets_service("input", sheet_id)
    if not service:
        raise SystemExit("no sheets access: " + "; ".join(str(e) for e in errors)[:200])
    return service, sheet_id


def write_sheet(rows: list[dict[str, Any]], stamp_text: str) -> dict[str, int]:
    service, sheet_id = sheet_service()
    values = moq_sync.moq_read_tab()
    data, counts = sheet_cells(values, rows, stamp_text)
    _index, create = sheet_header_plan(values[0])
    if create:
        meta = service.spreadsheets().get(spreadsheetId=sheet_id, fields="sheets(properties(sheetId,title,gridProperties))").execute()
        props = next(s["properties"] for s in meta["sheets"] if s["properties"]["title"] == moq_sync.TAB)
        need = max(col for col, _name in create) + 1 - props["gridProperties"]["columnCount"]
        if need > 0:  # append empty columns at the right edge; existing columns never move
            service.spreadsheets().batchUpdate(spreadsheetId=sheet_id, body={"requests": [
                {"appendDimension": {"sheetId": props["sheetId"], "dimension": "COLUMNS", "length": need}}]}).execute()
            counts["grid_columns_added"] = need
    for item in data:
        item["range"] = f"'{moq_sync.TAB}'!{item['range']}"
    if data:
        service.spreadsheets().values().batchUpdate(spreadsheetId=sheet_id, body={"valueInputOption": "RAW", "data": data}).execute()
    return counts


# -------------------------------------------------------------------- stages ----

def now_stamp() -> tuple[datetime, str]:
    now = datetime.now(timezone.utc)
    return now, now.strftime("%Y%m%dT%H%M%SZ")


KEEPA_DIR = ROOT / "reports" / "roadmap" / "phase2" / "keepa_full"   # keepa_system.OUT_DIR: where the refresh saves each product


def attach_signals(inputs: list[dict[str, Any]]) -> None:
    """item['signals'] = pricing_engine.amazon_signals of the product's saved Keepa record (sales rank, offers, sell-through, Buy Box
    volatility). Read-only; a missing or unreadable record gives {} and the old fixed headroom."""
    now = datetime.now(timezone.utc)
    for item in inputs:
        try:
            item["signals"] = pe.amazon_signals(pe.load_keepa_record(KEEPA_DIR, item.get("asin")), now)
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            item["signals"] = {}


def run_plan(args: argparse.Namespace) -> dict[str, Any]:
    get_factor("real_price_factor_eu")
    moq_sync.moq_load_env()
    feed = Path(args.feed) if args.feed else None
    # the hourly run passes its own scope (EAN + store SKU pairs) instead of products.json, which holds only the original 16
    products = getattr(args, "products", None) or load_product_set(args.sku or [], args.ean or [], feed)
    refresh: dict[str, Any] = {}
    inputs, source = load_inputs([p["ean13"] for p in products], feed, args.refresh_amazon, getattr(args, "refresh_all", False),
                                 getattr(args, "refresh_cap", None), refresh)
    inputs = with_store_skus(inputs, products)
    session, api = moq_sync.woo()
    candidates = fetch_store_by_sku(session, api, [i["sku"] for i in inputs if i.get("sku")])
    for item in inputs:
        item |= join_store(item, candidates)
    upi_receipt = attach_listing_upi(inputs)
    if upi_receipt:   # only with ENVISION_UPI_IDENTITY=1: off, the plan is byte-for-byte what it was
        refresh["upi"] = upi_receipt
    if getattr(args, "refresh_all", False):
        mark_unrefreshed(inputs)
    attach_signals(inputs)
    global _LEARNING
    try:   # v4 point 4b: the learning log feeds pricing_engine.learned_prior; a failure only leaves the priors as they are
        import pricing_learning  # noqa: PLC0415

        refresh["learning"] = pricing_learning.refresh_if_stale()
    except Exception as exc:  # noqa: BLE001 - type only (a message can carry a URL)
        refresh["learning"] = {"error": type(exc).__name__}
    _LEARNING = None
    import set_prices_keepa  # noqa: PLC0415

    # v4: the Netherlands reference (Amazon.de): saved records, the stale ones refreshed live on a refresh run (small token cap)
    refresh["amazon_de"] = set_prices_keepa.attach_amazon_de(inputs, KEEPA_DIR, refresh=bool(args.refresh_amazon))
    quoter = QuoteClient()
    try:
        def one(item: dict[str, Any]) -> dict[str, Any]:
            if not item.get("store_id"):
                return price_product(item, lambda qs: {})
            cap_ex = prices_for_cap(dec((item.get("amazon") or {}).get("price_inc_vat") or 0) * (1 - UNDERCUT))[0]
            return price_product(item, lambda qs: quoter.quotes(item["store_id"], cap_ex, qs),
                                 lambda qs: quoter.quotes(item["store_id"], cap_ex, qs, NL_DESTINATION))

        with ThreadPoolExecutor(THREADS) as pool:
            rows = list(pool.map(one, inputs))
        for row, item in zip(rows, inputs):   # Codex full QA BIZ-02: today's quotes for the range a kept price would publish
            store = item.get("store") or {}
            probe = row | {"current_moq": store.get("moq")}
            top = keep_top(probe)
            if transient_hold(row) and item.get("store_id") and store.get("moq") and top and dec(store.get("price_ex_ship")):
                tops = [b for _a, b in quantity_segments(int(store["moq"]), top)]
                got = quoter.quotes(item["store_id"], dec(store["price_ex_ship"]), tops)
                row["keep_quotes"] = {str(k): str(v) for k, v in got.items() if v is not None}
        calls = quoter.calls
    finally:
        quoter.close()
    for row, item in zip(rows, inputs):
        supplier = item.get("supplier") or {}
        store = item.get("store") or {}
        listed = item.get("offers") if isinstance(item.get("offers"), list) else item.get("offers_considered")
        row |= {"current_ex": store.get("regular_price"), "current_sale_ex": store.get("sale_price"), "store_size": store_size_cells(store),
                "current_price_ex_ship": store.get("price_ex_ship"), "current_ship_unit_ex": store.get("ship_unit_ex"), "current_moq": store.get("moq"),
                "sources": {"supplier": {k: supplier.get(k) for k in ("name", "country", "currency", "price", "fx", "stock", "observed_utc", "source")},
                            "amazon": {k: (item.get("amazon") or {}).get(k) for k in ("observed_utc", "source", "age_days")}, "asin": item.get("asin"),
                            "offers_considered": len(listed) if isinstance(listed, list) else listed}}
    now, stamp = now_stamp()
    plan = {"step": "set_prices_plan", "created_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "inputs": source, "feed": str(feed) if feed else None,
            "feed_sha256": file_sha256(feed), "rows": rows}
    if refresh:   # the live Keepa refresh receipt (targets, tokens, lease); outside the rows, so the row hash is unchanged
        plan["amazon_refresh"] = refresh
    plan["hash"] = rows_hash(rows)
    _state_value("OUT").mkdir(parents=True, exist_ok=True)
    path = _state_value("OUT") / f"plan_{stamp}.json"
    path.write_text(json.dumps(plan, indent=1), encoding="utf-8")
    review = write_review(rows, _state_value("OUT") / f"plan_{stamp}.xlsx")
    priced = sum(r["verdict"] == "price" for r in rows)
    return {"step": "set_prices", "mode": "plan", "plan": str(path), "review": str(review), "inputs": source, "products": len(rows), "priced": priced,
            "held": len(rows) - priced, "dhl_calls": calls, "hash": plan["hash"][:12], "amazon_refresh": refresh or None}


REVIEW_COLS = (("sku", "Product"), ("current_ex", "Current price ex VAT"), ("current_inc", "Current price inc VAT"), ("amazon_inc", "Amazon inc VAT"),
               ("price_ex", "Proposed ex VAT (no shipping)"), ("price_inc", "Proposed inc VAT (no shipping)"), ("ship_unit_ex", "Shipping / piece ex VAT"),
               ("shelf_ex", "Store price ex VAT (incl. shipping)"), ("shelf_inc", "Store price inc VAT (incl. shipping)"),
               ("margin_unit", "Margin / unit"), ("moq", "Preview MOQ"), ("stock", "Stock"),
               ("delivery_allowance", "Delivery allowance / unit inc VAT"), ("pct_below_amazon", "% below Amazon (incl. delivery)"), ("verdict", "Verdict"), ("reason", "Reason"))


def write_review(rows: list[dict[str, Any]], path: Path) -> Path:
    import openpyxl  # noqa: PLC0415

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Set Prices plan"
    sheet.append([label for _, label in REVIEW_COLS])
    for row in rows:
        current = dec(row.get("current_ex"))
        view = row | {"current_inc": str(round2(current * (1 + UK_VAT))) if current else ""}
        sheet.append([view.get(key) if view.get(key) is not None else "" for key, _ in REVIEW_COLS])
    book.save(path)
    return path


def run_apply(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    factor_problem = real_price_factor_problem()   # founder 2026-11-23: the compulsory real-price factor is compulsory
    if factor_problem:
        return {"step": "set_prices_apply", "refused": [factor_problem]}, 2
    moq_sync.moq_load_env()
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    now, stamp = now_stamp()
    receipt: dict[str, Any] = {"step": "set_prices", "mode": "apply", "plan": args.plan}
    if getattr(args, "lane", None):   # the scope file the run priced (set_prices_hourly.run): lets the marker reconcile tell the hourly job's own receipts from another lane's
        receipt["lane"] = str(args.lane)
    problems = plan_problems(plan, now, file_sha256(Path(plan["feed"])) if plan.get("feed") else None)
    if problems:
        return {**receipt, "refused": problems}, 2
    try:  # captured before any store write: a spreadsheet that cannot be kept refuses the apply instead of leaving a stale source
        feed_record = stage_feed(Path(plan["feed"]), plan.get("feed_sha256")) if plan.get("feed") else None
    except FeedProblem as exc:
        return {**receipt, "refused": [str(exc)]}, 2
    import live_ops  # noqa: PLC0415

    client = live_ops.live_theme_sync.client()
    try:
        if not live_ops.backup_verified(client, args.stamp):
            return {**receipt, "refused": ["no verified backup under --stamp"]}, 2
        rows = [r for r in plan["rows"] if r.get("store_id")]
        # The hourly run (set_prices_hourly.py): a transient hold that passes keep_check() keeps its current price but is still written
        # (today's capped stock, MOQ re-asserted, sale price cleared); it stays out of this receipt's rows, so check and the MOQ sync
        # keep its last applied Set Prices state. A transient hold that fails keep_check() is cleared like any hold.
        hourly = getattr(args, "keep_transient_holds", False)
        # After a Keepa lease miss (lease_miss_ages: store id -> hours since the product's last good Amazon refresh) a product whose only
        # failing check is the Amazon ceiling, and whose last good refresh is under LEASE_MISS_KEEP_H, is kept when it clears the ceiling
        # with the measured hourly drift as tolerance: a passing input failure must not flip it to enquiry. Every other check (margin
        # floor, MOQ, supplier cover, DHL quote, price parts) is unchanged, and an age of 4 h or more, or none, clears it as before.
        ages = getattr(args, "lease_miss_ages", None) or {}

        def judge(r: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None, float | None]:
            problem, covering = keep_check(r)
            age = ages.get(int(r["store_id"]))
            if problem == CEILING_PROBLEM and age is not None and age < LEASE_MISS_KEEP_H:
                relaxed_problem, relaxed = keep_check(r, LEASE_MISS_CEILING_TOL)
                return relaxed_problem, relaxed, (float(age) if relaxed_problem is None else None)   # the reason that still stands, if any
            return problem, covering, None

        checks = [(r, *judge(r)) for r in rows if transient_hold(r)] if hourly else []
        kept = [(r, covering, age) for r, problem, covering, age in checks if problem is None]
        kept_ids = {int(r["store_id"]) for r, _c, _a in kept}
        rows = [r for r in rows if int(r["store_id"]) not in kept_ids]
        receipt["kept_current"] = [{"sku": r.get("sku"), "store_id": r.get("store_id"), "reason": r.get("reason"), "stock": c["stock"],
                                    "supplier": c.get("name")} | ({"lease_miss_kept_age_h": round(age, 2)} if age is not None else {})
                                   for r, c, age in kept]
        receipt["transient_cleared"] = [{"sku": r.get("sku"), "store_id": r.get("store_id"), "reason": r.get("reason"), "why": problem}
                                        for r, problem, _c, _a in checks if problem is not None]
        # Codex full QA P1: every priced write carries its proven MOQ (and any band maximum) in the same item, hourly or not, so a
        # price sized for MOQ q is never live under an older, smaller MOQ
        updates = [store_update(r, with_moq=True) for r in rows] + [kept_update(r, c) for r, c, _a in kept]
        session, api = moq_sync.woo()
        bad = write_store(session, api, updates) if updates else []
        purge = live_ops.purge(client)["verdict"]
    finally:
        client.close()
    sheet_ok = True
    try:  # the store is already written: a sheet failure must still leave a receipt, or check would never see these rows
        sheet = write_sheet(rows, now.strftime("%Y-%m-%d %H:%M UTC")) if not bad else {"skipped": "store read-back failed"}
    except Exception as exc:  # noqa: BLE001
        status = getattr(getattr(exc, "resp", None), "status", None)
        sheet, sheet_ok = {"error": type(exc).__name__, "status": status, "retry": "set_prices.py sheet --plan <this plan>"}, False
    import set_prices_db  # noqa: PLC0415

    # founder 2026-11-11: the prices with and without shipping and the MOQ live in Supabase too; never fatal, the store is already written
    supabase = set_prices_db.record(rows, now.strftime("%Y-%m-%dT%H:%M:%SZ"), Path(args.plan).name) if not bad else {"skipped": "store read-back failed"}
    receipt |= {"backup": args.stamp, "written": len(updates), "priced": sum(r["verdict"] == "price" for r in rows), "held": sum(r["verdict"] != "price" for r in rows),
                "read_back_failures": bad, "partial_write_recovery": list(WRITE_OUTCOMES), "purge": purge, "sheet": sheet, "supabase": supabase, "date": now.strftime("%Y-%m-%d"), "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "rows": [applied_row(r) for r in rows] if not bad else []}
    _state_value("OUT").mkdir(parents=True, exist_ok=True)
    receipt_path = _state_value("OUT") / f"apply_receipt_{stamp}.json"
    receipt_path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")  # the receipt lands before anything else can fail
    feed_ok = True
    if not bad:
        try:
            publish_feed(feed_record, receipt["utc"])
            receipt["active_feed"] = feed_record or "cleared: the daily check uses FMS + Supabase"
        except OSError as exc:
            receipt["active_feed"], feed_ok = {"error": type(exc).__name__, "retry": "re-run this apply"}, False
        receipt_path.write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    # Codex certification R1 (2026-11-20): a Supabase record that did not land is reported in the exit code too (the store write stands)
    db_ok = bool(bad) or (not supabase.get("error") and not supabase.get("status")
                          and supabase.get("written") == sum(1 for r in rows if r.get("store_id")))
    return receipt, 1 if bad or purge != "PASS" or not sheet_ok or not feed_ok or not db_ok else 0


def run_sheet(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    """Re-run only the sheet step of an apply whose store write succeeded (same plan rows, same checks on the plan)."""
    get_factor("real_price_factor_eu")
    moq_sync.moq_load_env()
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    now, stamp = now_stamp()
    problems = plan_problems(plan, now, file_sha256(Path(plan["feed"])) if plan.get("feed") else None)
    if problems:
        return {"step": "set_prices", "mode": "sheet", "refused": problems}, 2
    rows = [r for r in plan["rows"] if r.get("store_id")]
    counts = write_sheet(rows, now.strftime("%Y-%m-%d %H:%M UTC"))
    receipt = {"step": "set_prices", "mode": "sheet", "plan": args.plan, "sheet": counts, "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    _state_value("OUT").mkdir(parents=True, exist_ok=True)
    (_state_value("OUT") / f"sheet_receipt_{stamp}.json").write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    return receipt, 0


APPLIED_KEYS = ("sku", "ean13", "store_id", "verdict", "price_ex", "price_inc", "ship_unit_ex", "shelf_ex", "shelf_inc", "amazon_inc", "stock", "moq",
                "supplier_gbp_visible", "supplier_location", "workings", "nl", "ladder")


def applied_row(row: dict[str, Any]) -> dict[str, Any]:
    """What a receipt keeps of a written row, so check can find every product's latest apply without trusting old plan files."""
    return {k: row.get(k) for k in APPLIED_KEYS}


def run_check(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    get_factor("real_price_factor_eu")
    import set_prices_check  # noqa: PLC0415

    return set_prices_check.run_check(args)


STRATEGY_CONFIG = HERE / "strategy_pricing_config.json"



import set_prices_sources as _h04_sources


@_h04_sources.read_only_reader
def read_pricing_source_rows(eans, export, *, session=None, api=None, now=None, snapshot=None):
    """Read through the plan adapters; absent source evidence stays absent.

    This private adapter does not write plans, sheets, stores or properties. Route,
    identity and numeric metadata must come from source records, never context payloads.
    """
    import copy
    import set_prices_sources
    if (export.get('values') or {}).get('pricing_confidence_approved') is not True:
        return []
    now = now or now_stamp()[0]
    with set_prices_sources.read_only_scope():
        products = set_prices_sources.load_inputs(eans, refresh_amazon=False, pricing_settings=export,
                                                  now=now, read_only=True, snapshot=snapshot)
    public = copy.deepcopy((snapshot or {}).get('public', []))
    rows = []
    for product in products:
        supplier = product.get('supplier') or {}
        amazon = product.get(SOURCE_ADAPTER['price_field']) or {}
        joined = join_store(product, public)
        saved = next((p for p in public if p.get('id') == joined.get('store_id')), {})
        facts = copy.deepcopy(product.get('input_metadata') or {})
        def bind(role, value, metadata):
            # Binding a numeric value is allowed; provenance keys are copied verbatim.
            facts[role] = dict(metadata or {}, value=str(value) if value is not None else None)
        market = next((m for m in export.get('markets', []) if m.get('id') == (product.get('route') or {}).get('customer_market')), {})
        for role, key in [('supplier_price','price'), ('stock','stock'), ('pack','unit'), ('fx','fx')]:
            if role == 'fx' and (supplier.get('input_metadata') or {}).get('supplier_price', {}).get('currency') == market.get('currency'):
                facts.pop('fx', None)
                continue
            bind(role, supplier.get(key), (supplier.get('input_metadata') or {}).get(role))
        bind('amazon_inc', amazon.get('price_inc_vat'), (amazon.get('input_metadata') or {}).get('amazon_inc'))
        public_meta = saved.get('source_provenance')
        if public_meta is None:
            public_meta = next((m.get('value') for m in saved.get('meta_data', [])
                                if m.get('key') == 'pricing_source_provenance'), None)
        if 'tax' not in facts:
            regime = market.get('vat_regime') or {}
            bind('tax', regime.get('rate'), (regime.get('input_metadata') or {}).get('tax'))
        if any(role not in facts for role in ('gp_factor','gp_volume_discount','gp_deduction','gp_import_vat')):
            gp, gp_meta = gp_for_route((snapshot or {}).get('gp'), product.get('route'), export) or {}, (snapshot or {}).get('gp_metadata', {})
            for role, key in [('gp_factor','F'),('gp_volume_discount','VOLUME_DISCOUNT'),('gp_deduction','V'),('gp_import_vat','IMPORT_VAT')]:
                if role not in facts:
                    bind(role, (gp or {}).get(key), (gp_meta or {}).get(role))
        net, tax = band_dec(saved.get('regular_price')), band_dec((facts.get('tax') or {}).get('value'))
        if 'public_price' not in facts:
            bind('public_price', net * (1 + tax) if net is not None and tax is not None else None, public_meta)
        row = {'identity':copy.deepcopy(product.get('identity') or {}),
               'route':copy.deepcopy(product.get('route') or {}), 'inputs':facts,
               'source_receipt_ids':sorted(set(product.get('source_receipt_ids') or []) |
                    {f['source_receipt_id'] for f in facts.values() if isinstance(f.get('source_receipt_id'), str) and f['source_receipt_id']})}
        for key in ('asin','duty_charge','freight_ranges','pooled_quantities','channel','channel_fee_inputs'):
            if key in product:
                row[key] = copy.deepcopy(product[key])
        # The existing DHL reader exposes source metadata per exact quoted quantity.
        if (not row.get('freight_ranges') and row['route'].get('stock_market') != row['route'].get('customer_market')):
            row['refusal_reason'] = 'freight_ranges_missing'
        if row['identity'].get('status') != 'RESOLVED':
            row['refusal_reason'] = 'identity_unresolved'
        rows.append(row)
    return rows


def refresh_pricing_plan(plan, export, *, refresh=None, now=None, read_only=False):
    """Reuse Keepa, retaining the source's provenance; never turn fetch time into observation."""
    import copy
    if read_only:
        result = copy.deepcopy(plan)
        for row in result.get('rows', []):
            market = next((m for m in export.get('markets', []) if m['id'] == row.get('route', {}).get('customer_market')), {})
            if strategy_input_flags(row.get('inputs', {}).get('amazon_inc'), market.get('currency'),
                                    now or now_stamp()[0], export.get('values', {}).get('keepa_freshness_hours', 0)):
                row['refusal_reason'] = row.get('refusal_reason') or 'keepa_refresh_required'
        return result
    adapter_market = SOURCE_ADAPTER["market"] if refresh is None else None
    if refresh is None:
        import set_prices_keepa
        refresh = set_prices_keepa.refresh_amazon_prices
    now = now or now_stamp()[0]
    result = copy.deepcopy(plan)
    values = export.get('values') or {}
    markets = {m['id']: m for m in export.get('markets', [])}
    for row in result.get('rows', []):
        market = markets.get((row.get('route') or {}).get('customer_market'), {})
        old = (row.get('inputs') or {}).get('amazon_inc')
        if not strategy_input_flags(old, market.get('currency'), now, values.get('keepa_freshness_hours', 0)):
            continue
        # Match the configured adapter market; a currency never identifies a domain.
        if (not market.get('currency') or (adapter_market is not None and market.get('id') != adapter_market)
                or values.get('pricing_confidence_approved') is not True):
            continue
        product = {'ean13': next(iter((row.get('identity', {}).get('upi_keys') or {}).get('gtin_keys') or []), None),
                   'asin': row.get('asin'), 'amazon': {'price_inc_vat': None, 'age_days': None}, 'problems': []}
        try:
            refresh([product], max_age_h=values['keepa_freshness_hours'])
            block = product.get('amazon') or {}
            source = dict(block.get('source_provenance') or {})
            meta = input_metadata(block.get('price_inc_vat'), source, export, now=now, role='amazon_inc')
            meta.update(value=str(block.get('price_inc_vat')))
            row.setdefault('inputs', {})['amazon_inc'] = meta
            lineage = meta.get('source_receipt_id') or meta.get('source_id')
            if meta['state'] == 'VALUE' and lineage:
                row['source_receipt_ids'] = sorted(set(row.get('source_receipt_ids', []) + [lineage]))
        except Exception:
            pass  # Original stale fact remains blocked; provider details stay private.
    result.pop('content_sha256', None)  # The H04 producer must reassemble/re-hash refreshed facts.
    return result


_H04_DECIMAL = re.compile(json.loads((HERE.parent / 'pricing' / 'h04-decimal-contract.json').read_text(encoding='utf-8'))['pattern'])


def h04_decimal(value):
    """The shared H04 plain-decimal wire grammar; never coerce source types."""
    return (isinstance(value, str) and _H04_DECIMAL.fullmatch(value) is not None
            and math.isfinite(float(value)))


def pricing_plan_rows(plan, export, *, now):
    """Private field-contract adapter into the existing engine, without quote extrapolation."""
    rows, identities = [], {}
    values = export.get('values') or {}
    markets = {m['id']: m for m in export.get('markets', [])}
    for index, source in enumerate(plan.get('rows', [])):
        facts = source.get('inputs') or {}
        route, identity = source.get('route') or {}, source.get('identity') or {}
        market = markets.get(route.get('customer_market'), {})
        currency, flags = market.get('currency'), []
        def fact(role, unit, meta=None):
            meta = (facts.get(role) or {}) if meta is None else meta
            hours = values.get('fx_freshness_hours' if role == 'fx' else 'keepa_freshness_hours' if role == 'amazon_inc' else 'input_cost_freshness_hours', 0)
            flags.extend(strategy_input_flags(meta, unit, now, min(hours, 168) if role == 'supplier_price' else hours))
            if not meta.get('source_id') or (meta.get('source_receipt_id') or meta.get('source_id')) not in source.get('source_receipt_ids', []):
                flags.append('source_receipt_missing')
            if meta.get('settings_version') != export.get('settings_version'):
                flags.append('settings_version_mismatch')
            amount = band_dec(meta.get('value'))
            if not h04_decimal(meta.get('value')) or amount is None or amount < 0:
                flags.append('input_type_mismatch')
            return amount
        supplier_currency = (facts.get('supplier_price') or {}).get('currency')
        buy, amazon, public = fact('supplier_price', supplier_currency), fact('amazon_inc', currency), fact('public_price', currency)
        stock, pack = fact('stock', 'count'), fact('pack', 'count')
        gp = {key:fact(role, 'ratio') for key,role in [('F','gp_factor'),('V','gp_deduction'),('VOLUME_DISCOUNT','gp_volume_discount'),('IMPORT_VAT','gp_import_vat')]}
        if (any(v is None for v in gp.values()) or not (0 < (gp['F'] or 0) <= 2 and 0 < (gp['VOLUME_DISCOUNT'] or 0) <= 2
                and 0 <= (gp['V'] or 0) < 1 and 0 <= (gp['IMPORT_VAT'] or 0) <= 1)):
            flags.append('input_type_mismatch')
        vat = fact('tax', 'ratio')
        if vat is None or not 0 <= vat <= 1:
            flags.append('route_unconfigured')
        inbound = route.get('stock_market') != route.get('customer_market') and not market.get('vat_regime', {}).get('inbound_included', False)
        duty = Decimal(0)
        if inbound:
            fact('dhl', currency)
            charge = source.get('duty_charge') or {}
            age = age_hours(charge.get('observed_at'), now)
            if (charge.get('status') not in ('charged','uncharged') or charge.get('authoritative') is not True or not charge.get('source_id')
                    or charge.get('source_receipt_id') not in source.get('source_receipt_ids', [])
                    or age is None or not 0 <= age <= values.get('input_cost_freshness_hours', 0)):
                flags.append('duty_applicability_unknown')
            if charge.get('status') == 'charged':
                duty = fact('duty', currency)
        fx, conversion = Decimal(1), Decimal(0)
        if supplier_currency != currency:
            fx, conversion = fact('fx', currency), fact('conversion_cost', currency)
            evidence = facts.get('fx') or {}
            if (not values.get('fx_authoritative_source') or evidence.get('source') != values['fx_authoritative_source']
                    or evidence.get('from_currency') != supplier_currency or evidence.get('to_currency') != currency or fx is None or fx <= 0):
                flags.append('g15_no_fx')
        fees, channel = {}, source.get('channel')
        channels = export.get('sales_channels')
        channel_id = lambda value: 'amazon_fba' if value == 'fba' else value
        if not isinstance(channels, list) or not channels or channel_id(channel) not in [channel_id(c) for c in channels]:
            flags.append('channel_cost_unavailable')
        elif channel == 'fba' and 'amazon_fba' in channels:
            channel = 'amazon_fba'  # route alias only; source provenance stays verbatim
        slots = json.loads(STRATEGY_CONFIG.read_text(encoding='utf-8'))['channel_fee_roles']
        if channel not in slots and channel != 'amazon_fba':
            flags.append('channel_cost_unavailable')
        fee_flags = {}
        for selected in channels if isinstance(channels, list) else []:
            if not isinstance(selected, str):
                continue
            start = len(flags)
            total = Decimal(0)
            for role in slots.get('fba' if selected == 'amazon_fba' else selected, []):
                amount = fact(role, currency)
                if channel_id((facts.get(role) or {}).get('applies_to_channel')) != channel_id(selected):
                    flags.append('input_unit_missing')
                if amount is None:
                    flags.append('channel_cost_unavailable')
                else:
                    total += amount
            fee_flags[selected] = flags[start:]
            del flags[start:]
            fees[selected] = total
        ranges = []
        for segment in source.get('freight_ranges', []):
            amount = fact('dhl', currency, segment.get('input') or {})
            if type(segment.get('start')) is not int or type(segment.get('end')) is not int or not 1 <= segment['start'] <= segment['end']:
                flags.append('freight_quote_invalid')
            else:
                ranges.append({'from':segment['start'], 'to':segment['end'], 'dhl_total_top':amount})
        if inbound and not ranges:
            flags.append('freight_quote_missing')
        pools = None
        if 'pooled_quantities' in source:
            pools = {}
            for point in source['pooled_quantities']:
                q, allocations = point.get('quantity'), point.get('allocations') or []
                amount = fact('supplier_price', currency, point.get('input') or {})
                if (type(q) is not int or q < 1 or q in pools or not allocations
                        or any(not a.get('supplier_id') or any(type(a.get(k)) is not int for k in ('quantity','usable_stock','pack'))
                               or a['pack'] < 1 or a['quantity'] <= 0 or a['quantity'] > a['usable_stock'] or a['quantity'] % a['pack'] for a in allocations)
                        or sum(a['quantity'] for a in allocations) != q):
                    flags.append('pooling_invalid')
                else:
                    pools[q] = amount
        key = str(index)
        identities[key] = {'upi_status':identity.get('status'), 'product_key':identity.get('product_key')}
        # Identity snapshots use the cost freshness window; no independent
        # identity setting exists. Like pricing facts, future skew is zero.
        stamp = identity.get('upi_as_of')
        observed = pricing_utc(stamp) if isinstance(stamp, str) and re.fullmatch(
            r'[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])', stamp) else None
        current = pricing_utc(now or now_stamp()[0])
        age = None if observed is None or current is None else (current - observed).total_seconds() / 3600
        limit = values.get('input_cost_freshness_hours')
        if age is None or type(limit) not in (int, float) or not math.isfinite(limit) or not 0 <= age <= limit:
            flags.append('identity_stale_or_unknown')
        if (not identity.get('upi_keys')
                or type(identity.get('product_key')) not in (str, int) or not str(identity.get('product_key')).strip()):
            identities[key]['upi_status'] = 'UNKNOWN'
        if values.get('pricing_confidence_approved') is not True:
            flags.append('input_stale_or_unknown')
        rows.append({'ean13':key,'store_id':index,'amazon_inc':amazon,'current_inc':public,'stock':stock,
            'supplier_location':route.get('supplier_location'),'stock_location':route.get('stock_market'),
            'customer_location':route.get('customer_market'),'settlement_market':route.get('settlement_market'),
            'supplier_choice':{'chosen':{'price':buy,'currency':supplier_currency,'stock':stock,'fx':fx}},
            'sources':{'supplier':{'fx':fx}},'workings':{'pack_multiple':pack,'duty_unit':duty},
            'quantity_proof':{'routes':{route.get('customer_market'):ranges}},'input_metadata':facts,
            'input_receipt_ids':source.get('source_receipt_ids', []),'contract_flags':flags,'sales_channel':channel,
            'contract_fee_flags':fee_flags,'channel_fee_inputs':source.get('channel_fee_inputs', []),
            'contract_gp':gp,'contract_tax':vat,'contract_fees':fees,'contract_conversion':conversion,
            'contract_pools':pools,'contract_money':True})
    return rows, identities
def strategy_fee_component(value) -> Decimal:
    component = band_dec(value)
    if isinstance(value, bool) or component is None or not component.is_finite() or component < 0:
        raise ValueError("channel_fee_unavailable")
    return component


def strategy_channel_cost(route: dict[str, Any], price: Decimal) -> Decimal:
    """Thin adapters: exclude output VAT (already in A), include channel variable costs.

    Fees are evaluated at the ceiling, conservatively covering the undercut band.
    Unknown channels or missing FBA inputs fail closed at the caller.
    """
    channel = route.get("sales_channel")
    sys.path.insert(0, str(ROOT / "scripts"))
    if channel == "direct":
        return Decimal(0)
    if channel == "tiktok":
        import tiktok_fees

        # Validate rates before multiplication/rounding can mask a negative component.
        for name in ("tiktok_commission_rate", "tiktok_commission_rate_reduced", "tiktok_smart_promotions_pct"):
            strategy_fee_component(tiktok_fees._var(name))
        fee = tiktok_fees.tiktok_fee_total(float(price), route["category"])
        for name in ("rate_applied", "commission", "smart_promotions", "total"):
            strategy_fee_component(fee.get(name))
        return strategy_fee_component(fee["total"])
    if channel in ("amazon_fba", "fba"):
        from uk_revenue_calculator import calculator
        # Founder sign-off 2026-12-08: exclude the GBP 2.50 per-unit discount from price floors.
        fees = calculator.calculate(route["category"], route["size_tier"], float(price), 0, fee_discount=0)['breakdown']
        for value in fees.values():
            strategy_fee_component(value)
        return sum((strategy_fee_component(fees[k]) for k in ("total_amazon_selling_fees", "fba_fulfilment_cost",
                                                    "storage_cost", "fee_discount")), Decimal(0))
    raise ValueError("channel_unconfigured")


def strategy_quote_total(row: dict[str, Any], q: int, destination: str = "UK") -> Decimal | None:
    """Read conservative recorded range-top totals; never extrapolate below MOQ or above cap.

    quantity_proof and ladder are runner artifacts, not permission to fetch a quote.
    A range may fail the old margin proof and still carry a real freight quote.
    """
    proof = row.get("quantity_proof") or {}
    cap = proof.get("cap") or proof.get("max_order_qty") or row.get("max_order_qty")
    if cap is not None and q > int(cap):
        return None
    if destination in (proof.get("routes") or {}):
        for segment in proof["routes"][destination]:
            if int(segment["from"]) <= q <= int(segment["to"]):
                return band_dec(segment.get("dhl_total_top"))
        return None
    if destination not in UK_CC and destination != "NL":
        return None  # the runner records only UK and NL freight, never another destination
    key = "base_uk" if destination in UK_CC else "base_nl"
    for segment in proof.get(key) or []:
        if int(segment["from"]) <= q <= int(segment["to"]):
            return band_dec(segment.get("dhl_total_top"))
    for tier in (row.get("ladder") or {}).get("tiers") or []:
        if int(tier["qty"]) <= q <= int(tier.get("range_top") or tier["qty"]):
            return band_dec(tier.get("dhl_total_top" if destination in UK_CC else "dhl_total_nl_top"))
    return None


def strategy_settings(export: dict[str, Any] | None) -> tuple[str | None, dict[str, Any] | None]:
    """Validate a WP-S export; initial values are never a computation fallback."""
    if not isinstance(export, dict) or not isinstance(export.get("settings_version"), str) or not export["settings_version"]:
        return None, None
    values = export.get("values")
    schema = json.loads((ROOT / "config/crm_admin_controls.json").read_text(encoding="utf-8"))
    fields = next(g for g in schema["groups"] if g["key"] == "pricing")["editable"]
    if not isinstance(values, dict):
        return None, None
    for field in fields:
        value = values.get(field["column"])
        if field["type"] == "boolean":
            if not isinstance(value, bool):
                return None, None
        elif field["type"] == "text":
            if not isinstance(value, str) or len(value) > field["max_length"]:
                return None, None
        elif (type(value) not in (int, float) or not math.isfinite(value)
              or not field["min"] <= value <= field["max"]):
            return None, None
    if values["undercut_grid_min_pct"] > values["undercut_grid_max_pct"]:
        return None, None
    policies = json.loads(STRATEGY_CONFIG.read_text(encoding="utf-8"))
    for name, method in policies["methods"].items():
        if name != "bank":
            method["phi"] = str(Decimal(str(values["payment_allowance_pct"])) / 100)
    return export["settings_version"], policies | {"values": values}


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


def strategy_input_flags(metadata: Any, currency: str | None, now: datetime, hours: float) -> list[str]:
    """Fail closed before interpreting any stored numeric fact. Never coerce type tags."""
    meta = metadata if isinstance(metadata, dict) else {}
    flags = []
    if (meta.get('direct') is not True or meta.get('authoritative') is not True
            or not isinstance(meta.get('source_id'), str) or not meta['source_id'].strip()):
        flags.append('input_state_not_value')
    definition = meta.get("pdef_component")
    if meta.get("state") != "VALUE":
        flags.append("input_state_not_value")
    expected = definition.get("value_type") if isinstance(definition, dict) else meta.get("expected_value_type")
    if meta.get("value_type") != "number" or meta.get("expected_value_type") != "number" or expected != "number":
        flags.append("input_type_mismatch")
    supplied_unit = meta.get("currency") if "currency" in meta else meta.get("unit")
    if not currency or supplied_unit != currency:
        flags.append("input_unit_missing")
    confidence = meta.get("confidence")
    # Pricing facts have no future-skew allowance. Compare UTC instants so a
    # shared ZoneInfo cannot turn elapsed time into wall time across a DST fold.
    observed = pricing_utc(meta.get("observed_at"))
    current = pricing_utc(now) if isinstance(now, datetime) else None
    age = None if observed is None or current is None else (current - observed).total_seconds() / 3600
    if (type(confidence) not in (int, float) or not 0 < confidence <= 1
            or age is None or age < 0 or age > hours):
        flags.append("input_stale_or_unknown")
    return flags


def strategy_channel_fee(row: dict[str, Any], market: dict[str, Any] | None,
                         price: Decimal | None, now: datetime, hours: float) -> tuple[Decimal | None, str | None]:
    """Resolve H04 classification facts before invoking the existing UK-only calculators."""
    channel = row["sales_channel"]
    if channel in ("direct",):
        return Decimal(0), None
    if row.get('contract_money'):
        flags = (row.get('contract_fee_flags') or {}).get(channel)
        cost = (row.get('contract_fees') or {}).get(channel)
        if flags is None or flags or cost is None:
            return None, 'channel_cost_unavailable'
        return cost, None
    if channel not in ("tiktok", "amazon_fba") or not market or market.get("id") != "UK" or market.get("currency") != SOURCE_CURRENCY:
        return None, "channel_fee_unavailable"
    facts = row.get("channel_fee_inputs")
    if facts is None or facts == []:
        return None, "channel_fee_inputs_missing"
    if not isinstance(facts, list):
        return None, "channel_fee_unavailable"
    allowed = {"channel", "category", "size_tier", "state", "observed_at", "confidence", "source",
               "direct", "authoritative", "source_id", "value_type", "expected_value_type", "unit"}
    seen = set()
    for fact in facts:
        if (not isinstance(fact, dict) or set(fact) - allowed
                or not isinstance(fact.get("channel"), str) or fact["channel"] not in ("tiktok", "amazon_fba")
                or fact["channel"] in seen):
            return None, "channel_fee_unavailable"
        seen.add(fact["channel"])
    fact = next((f for f in facts if f["channel"] == channel), None)
    if fact is None:
        return None, "channel_fee_inputs_missing"
    if (any(not isinstance(fact.get(k), str) or not fact[k].strip() or any(0xD800 <= ord(c) <= 0xDFFF for c in fact[k]) for k in ("category", "source", "observed_at"))
            or ("size_tier" in fact and (not isinstance(fact["size_tier"], str) or not fact["size_tier"].strip()))
            or (channel == "amazon_fba" and not fact.get("size_tier"))):
        return None, "channel_fee_inputs_missing"
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})", fact["observed_at"]):
        return None, "channel_fee_unavailable"
    # Classification evidence is supplied by the source; never repair it into money evidence.
    if (fact.get("direct") is not True or fact.get("authoritative") is not True
            or not isinstance(fact.get("source_id"), str) or not fact["source_id"].strip()
            or any(0xD800 <= ord(c) <= 0xDFFF for c in fact["source_id"])):
        return None, "input_state_not_value"
    if fact.get("value_type") != "string" or fact.get("expected_value_type") != "string":
        return None, "input_type_mismatch"
    if fact.get("unit") != "category":
        return None, "input_unit_missing"
    observed = pricing_utc(fact.get("observed_at"))
    current = pricing_utc(now) if isinstance(now, datetime) else None
    age = None if observed is None or current is None else (current - observed).total_seconds() / 3600
    confidence = fact.get("confidence")
    if (fact.get("state") != "VALUE" or type(confidence) not in (int, float)
            or not 0 < confidence <= 1 or age is None or age < 0 or age > hours):
        return None, "channel_fee_unavailable"
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        from uk_revenue_calculator import calculator
        if channel == "amazon_fba":
            if fact["category"] not in calculator.CATEGORIES or fact["size_tier"] not in calculator.FBA_TIERS:
                return None, "channel_fee_unavailable"
        else:
            import tiktok_fees
            # The TikTok mapper's 'other' is a fallback, not proof of a known category.
            # Reuse its recognised device/beauty/consumable text and the existing category registry.
            if (tiktok_fees.tiktok_category(fact["category"]) == "other"
                    and not tiktok_fees._is_printer_consumable(fact["category"])
                    and fact["category"] not in calculator.CATEGORIES):
                return None, "channel_fee_unavailable"
        if price is None:
            return None, "channel_fee_unavailable"
        cost = strategy_channel_cost(fact | {"sales_channel": channel}, price)
        if channel == "tiktok":
            provision = band_dec(tiktok_fees._var("tiktok_returns_provision_pct"))
            if provision is None or provision < 0 or provision > 1:
                return None, "channel_fee_unavailable"
            cost += price * provision
            for name in ("tiktok_uk_lastmile_gbp", "tiktok_3pl_pick_pack_gbp",
                         "tiktok_3pl_storage_per_unit_gbp"):
                component = band_dec(tiktok_fees._var(name))
                if component is None or not component.is_finite() or component < 0:
                    return None, "channel_fee_unavailable"
                cost += component
        if not cost.is_finite() or cost < 0:
            return None, "channel_fee_unavailable"
        return cost, None
    except Exception:
        # Calculator implementation/provider details are private, never public flags or logs.
        return None, "channel_fee_unavailable"


def strategy_bank_discount(floor_bank: Decimal | None, price: Decimal | None, cap: Decimal) -> Decimal | None:
    if floor_bank is None or price is None or price <= 0:
        return None
    return max(Decimal(0), min(cap, 1 - floor_bank / price)).quantize(Decimal(".0001"), rounding=ROUND_FLOOR)


class StrategyProfileError(ValueError):
    """A typed refusal of invalid bands profile configuration."""


def generate_strategy_bands(rows: list[dict[str, Any]], identities: dict[str, dict[str, Any]],
                            gp: dict[str, Decimal] | None, *, now: datetime,
                            public_prices: dict[tuple[int, str], Decimal] | None = None, provisional: bool = False,
                            refresh_attempted: bool = False, config: dict[str, Any] | None = None,
                            pricing_settings: dict[str, Any] | None = None,
                            profile_channels_only: bool = False) -> dict[str, Any]:
    """Internal dry-run projection; every quantity is independent and every setting pinned.
    Numeric provenance is explicit in input_metadata, including type/unit and observation.
    Untrusted/missing metadata blocks computation rather than making legacy data fresh.
    """
    version, policies = strategy_settings(pricing_settings)
    values, fsettings = (policies["values"] if policies else {}), floor_settings(version, policies, pricing_settings)
    markets = {m["id"]: m for m in (pricing_settings or {}).get("markets", []) if isinstance(m, dict) and "id" in m}
    aliases = (pricing_settings or {}).get("location_aliases", {})
    groups = [m.get("group_id") for m in markets.values() if isinstance(m.get("group_id"), str)]
    if (not isinstance(aliases, dict) or any(not isinstance(k, str) or not k.strip() or k in markets
            or not isinstance(v, str) or not v.strip() or v not in groups for k, v in aliases.items())):
        raise StrategyProfileError("profile_location_aliases_invalid")
    profile_version = (pricing_settings or {}).get("profile_version")
    profile_valid = (isinstance(profile_version, str) and bool(profile_version) and bool(markets)
        and all(isinstance(m.get("id"), str) and isinstance(m.get("group_id"), str) and bool(m["group_id"])
                and isinstance(m.get("currency"), str) and re.fullmatch(r"[A-Z]{3}", m["currency"])
                and isinstance(m.get("vat_regime"), dict)
                and type(m["vat_regime"].get("inbound_included", False)) is bool
                for m in markets.values()))
    bands, review = [], []
    supplied_gp = gp
    route_rows = []
    for row in rows:
        route_rows.append((row, False))
        if row.get("nl") and not row.get("customer_location"):
            route_rows.append((row | {"customer_location": "NL"}, True))  # saved runner artifact adapter
    expanded_rows = []
    for row, missing_market_price in route_rows:
        identity = identities.get(str(row.get("ean13") or "")) or {"upi_status": "UNKNOWN"}
        if identity.get("upi_status") != "RESOLVED" or identity.get("product_key") is None:
            review.append({"store_id": row.get("store_id"), "upi_status": identity.get("upi_status") or "UNKNOWN"})
            continue
        channels = (pricing_settings or {}).get("sales_channels")
        selected_channels = channels if profile_channels_only else [row.get("sales_channel")]
        if (not isinstance(channels, list) or not channels or ("direct" not in channels and not row.get('contract_money')) or len(set(c for c in channels if isinstance(c, str))) != len(channels) or any(not isinstance(c, str) or c not in {"direct", "tiktok", "amazon_fba", "fba"} for c in channels) or not isinstance(selected_channels, list)
                or not selected_channels or any(not isinstance(channel, str) or channel not in channels
                    or channel not in {"direct", "tiktok", "amazon_fba", "fba"} for channel in selected_channels)):
            review.append({"store_id": row.get("store_id"), "product_key": identity["product_key"],
                           "reason": "channel_cost_unavailable"})
            continue
        if 'channel_cost_unavailable' in row.get('contract_flags', []):
            review.append({"store_id": row.get("store_id"), "product_key": identity["product_key"],
                           "reason": "channel_cost_unavailable", "flags": sorted(set(row['contract_flags']))})
            continue
        for channel in selected_channels:
            fee_flags = (row.get('contract_fee_flags') or {}).get(channel, [])
            if fee_flags and not profile_channels_only:
                review.append({'store_id':row.get('store_id'), 'product_key':identity['product_key'],
                               'reason':'channel_cost_unavailable', 'flags':sorted(set(fee_flags))})
                continue
            expanded_rows.append((row | {"sales_channel": channel}, missing_market_price))
    for row, missing_market_price in expanded_rows:
        channel = row["sales_channel"]
        identity = identities.get(str(row.get("ean13") or "")) or {"upi_status": "UNKNOWN"}
        supplier = (row.get("supplier_choice") or {}).get("chosen") or {}
        price_currency = supplier.get("currency")
        workings = row.get("workings") or {}
        origin = row.get("supplier_location") or supplier.get("country") or ""
        stock_location = row.get("stock_location") or origin
        customer = row.get("customer_location") or row.get("market")
        # Legacy plans explicitly identify their target via the export, not a country literal.
        if not customer:
            customer = (pricing_settings or {}).get("market")
        from_market, market = markets.get(stock_location), markets.get(customer)
        if from_market is None and stock_location in aliases:
            from_market = {"group_id": aliases[stock_location]}
        currency = (market or {}).get("currency")
        settlement = markets.get(row.get("settlement_market") or (pricing_settings or {}).get("settlement_market"))
        settlement_currency = (settlement or {}).get("currency")
        route_class = None
        flags = (["market_price_unavailable"] if missing_market_price else []) + list(row.get('contract_flags', [])) + list((row.get('contract_fee_flags') or {}).get(channel, []))
        if not profile_valid:
            flags.append("profile_unavailable")
        if not settlement_currency:
            flags.append("input_unit_missing")
        if not policies:
            flags.append("settings_unavailable")
        origin_valid = (isinstance(origin, str) and bool(origin.strip())
                        and (origin in markets or origin in aliases))
        if not origin_valid:
            flags.append("origin_unavailable")
        gp_market, gp = route_gp(row, supplied_gp, origin if origin_valid else None, markets, aliases)  # FIN market, 3ca8b3fa
        if origin_valid and from_market and market and from_market.get("group_id") and market.get("group_id"):
            route_class = "same_market" if from_market["group_id"] == market["group_id"] else "cross_market"
        else:
            flags.append("route_unconfigured")
        regime = (market or {}).get("vat_regime") or {}
        vat = row.get('contract_tax') if row.get('contract_money') else strategy_vat_rate(market, customer, origin)
        if vat is None and regime.get("rule_ref") == "scripts/cloud/founder_vat_rule.py:rate_for":
            _, reason = founder_vat_rule.rate_for(customer, regime.get("destination"), origin)
            if reason == "formula_default_zero_rate":
                flags.append(reason)
        if vat is None or vat < 0 or vat > 1:
            flags.append("route_unconfigured")
        # Only a validated boolean can declare that freight is already included.
        inbound_included = regime.get("inbound_included", False)
        inbound = stock_location != customer and inbound_included is False
        freight_required = (inbound or channel in ("tiktok", "amazon_fba", "fba")) and inbound_included is False
        meta = row.get("input_metadata") or {}
        if values.get('pricing_confidence_approved') is not True:
            flags.append('input_stale_or_unknown')
        needed = ["amazon_inc", "supplier_price", "public_price", "stock"]
        if workings.get("pack_multiple") is not None or row.get("pack_size") is not None:
            needed.append("pack")
        if freight_required:
            needed.append("dhl")
        if route_class == "cross_market" or workings.get("duty_unit_gbp") is not None or workings.get("duty_unit") is not None:
            needed.append("duty")
            if route_class == "cross_market" and (strategy_input_flags(meta.get("duty"),
                    "GBP" if workings.get("duty_unit") is None and workings.get("duty_unit_gbp") is not None else currency,
                    now, values.get("input_cost_freshness_hours", 0))
                    or (duty := band_dec(workings.get("duty_unit", workings.get("duty_unit_gbp")))) is None or duty < 0):
                flags.append("duty_unavailable")
        legacy_price = supplier.get("price") is None and supplier.get("price_gbp") is not None
        legacy_duty = workings.get("duty_unit") is None and workings.get("duty_unit_gbp") is not None
        duty_currency = SOURCE_ADAPTER["legacy_gbp_currency"] if legacy_duty else currency
        if ((legacy_price and (price_currency != SOURCE_ADAPTER["legacy_gbp_currency"] or (meta.get("supplier_price") or {}).get("currency") != SOURCE_ADAPTER["legacy_gbp_currency"]))
                or (legacy_duty and (meta.get("duty") or {}).get("currency") != SOURCE_ADAPTER["legacy_gbp_currency"])):
            flags.append("legacy_gbp_currency_unproven")
        fx_sources = {source for source in (price_currency, duty_currency if legacy_duty else currency)
                      if source != currency}
        if fx_sources:
            needed.append("fx")
            if not values.get('fx_authoritative_source') or (meta.get('fx') or {}).get('source') != values['fx_authoritative_source']:
                flags.append('input_stale_or_unknown')
        for name in ([] if row.get('contract_money') else needed):
            unit = ("count" if name in ("stock", "pack") else price_currency
                    if name == "supplier_price" else duty_currency if name == "duty" else currency)
            flags.extend(strategy_input_flags(meta.get(name), unit, now,
                         values.get("keepa_freshness_hours", 0) if name == "amazon_inc" else
                         values.get('fx_freshness_hours', 0) if name == 'fx' else
                         (min(values.get("input_cost_freshness_hours", 0), 168) if name == "supplier_price" else values.get("input_cost_freshness_hours", 0))))
        fx_meta = meta.get("fx") or {}
        fx = band_dec((row.get("sources") or {}).get("supplier", {}).get("fx") or supplier.get("fx"))
        fx_proven = (bool(values.get('fx_authoritative_source'))
                     and fx_meta.get('source') == values['fx_authoritative_source']
                     and not strategy_input_flags(fx_meta, currency, now, values.get('fx_freshness_hours', 0)))
        supplier_fx_valid = (fx_proven and fx is not None and fx > 0 and fx_meta.get("from_currency") == price_currency
                             and fx_meta.get("to_currency") == currency)
        if ((price_currency != currency and not supplier_fx_valid)
                or (legacy_duty and duty_currency != currency
                    and not (fx_proven and fx is not None and fx > 0 and fx_meta.get("from_currency") == duty_currency
                             and fx_meta.get("to_currency") == currency))):
            flags.append("g15_no_fx")
        # Neutral freight/duty facts use market currency. Legacy GBP duty requires
        # an explicit GBP source unit and the validated FX role before conversion.
        # A matrix/UPI adapter may also supply multiple component facts; validate all of them.
        for fact in row.get("input_facts", []):
            flags.extend(strategy_input_flags(fact, fact.get("expected_currency"), now,
                                             values.get("input_cost_freshness_hours", 0)))
        if "input_stale_or_unknown" in strategy_input_flags(meta.get("amazon_inc"), currency, now, values.get("keepa_freshness_hours", 0)):
            flags.extend(["g15_amazon_stale", "g9_refresh_required"])
        if "input_stale_or_unknown" in strategy_input_flags(meta.get("supplier_price"), price_currency, now, values.get("input_cost_freshness_hours", 0)):
            flags.append("g15_cost_stale")
        input_ids = row.get("input_receipt_ids")
        if not isinstance(input_ids, list) or not input_ids or any(not isinstance(i, str) or not i for i in input_ids):
            input_ids = []
            flags.append("spine_input_unlinked")
        if gp is None:
            flags.append("gp_settings_unavailable")
        # Do not interpret any prices or quantities until the type/unit gate has passed.
        invalid = bool(row.get('contract_flags')) or bool(set(flags) & {"duty_unavailable", "market_price_unavailable", "input_state_not_value", "input_type_mismatch", "input_unit_missing", "input_stale_or_unknown", "settings_unavailable", "route_unconfigured", "profile_unavailable", "origin_unavailable", "legacy_gbp_currency_unproven", "g15_no_fx"})
        amazon = None if invalid else band_dec(row.get("amazon_inc"))
        if not invalid and amazon_problem({"price_inc_vat": amazon}) == "no Amazon price":
            amazon = None
            flags.append("g9_no_auto_price" if refresh_attempted else "g9_refresh_required")
        public = None if invalid else (public_prices or {}).get((row.get("store_id"), customer))
        cap, capped = amazon, None
        if not invalid:
            if public is None or public <= 0:
                flags.append("g11_current_price_unknown")
            elif amazon is not None and amazon > public * (1 + Decimal(str(values["ceiling_rise_max_pct_per_day"])) / 100):
                cap = capped = floor2(public * (1 + Decimal(str(values["ceiling_rise_max_pct_per_day"])) / 100))
                flags.append("g11_rise_capped")
        if channel != "direct" and cap is None:
            flags.append("channel_ceiling_unavailable")
            invalid = True
        channel_cost, channel_flag = strategy_channel_fee(row, market, cap, now, values.get("input_cost_freshness_hours", 0))
        if channel_flag:
            flags.append(channel_flag)
            invalid = True
        observed = pricing_utc((meta.get("amazon_inc") or {}).get("observed_at"))
        current = pricing_utc(now) if isinstance(now, datetime) else None
        age = None if observed is None or current is None else (current - observed).total_seconds() / 3600
        fin_units, fin_detail = {}, {}
        b = {"product_key": identity["product_key"], "store_id": row.get("store_id"),
             "route": {"supplier": origin, "stock": stock_location, "customer": customer}, "route_class": route_class, "channel": channel,
             "currency": currency, "settings_version": version, "profile_version": (pricing_settings or {}).get("profile_version"),
             "vat_basis": "INCL_VAT", "vat_rate_applied": vat,  # Applies to band_upper, band_lower and private floor.
             "vat_rule_source": "scripts/t2x_envision/set_prices.py:strategy_vat_rate",
             "input_receipt_ids": input_ids, "ceiling": amazon, "effective_ceiling": cap, "capped_ceiling": capped,
             "band_upper": None, "band_lower": None, "floor": None,
             "amazon_age_h": age, "grid_prices": [], "basis": "gp_calculator" if gp else "provisional_runner" if provisional else "unavailable",
             "floors": [], "q_min_feasible": None, "floor_at_q_min": None, "binding_method": None, "q_best": None,
             "bank_discount_max": None, "bank_discount_label": "Bank transfer discount", "needs_quote_count": 0,
             "with_band": False, "flags": flags}
        if not invalid:
            b["grid_prices"] = [floor2(cap * (1 - Decimal(str(d)))) for d in pe.strategy_grid(
                Decimal(str(values["undercut_grid_min_pct"])), Decimal(str(values["undercut_grid_max_pct"])))] if cap else []
            buy = band_dec(supplier.get("price") if supplier.get("price") is not None else supplier.get("price_gbp") if price_currency == SOURCE_CURRENCY else None)
            if price_currency != currency:
                fx = band_dec((row.get("sources") or {}).get("supplier", {}).get("fx") or supplier.get("fx"))
                if fx is None or fx <= 0:
                    flags.append("g15_no_fx")
                else:
                    buy = buy * fx if buy is not None else None
            if buy is None or buy <= 0:
                flags.append("supplier_cost_unavailable")
            stocks = [band_dec(x) for x in (supplier.get("stock"), row.get("stock")) if x is not None]
            pack = band_dec(workings.get("pack_multiple", row.get("pack_size")))
            if not stocks or any(x is None or x < 0 or x != x.to_integral_value() for x in stocks) or pack is None or pack < 1 or pack != pack.to_integral_value():
                flags.append("stock_unavailable")
                stock = 0
            else:
                stock = int(min(stocks))
                if stock < pack:
                    flags.append("stock_below_pack")
            if buy is not None and buy > 0 and stock and (gp or provisional) and "g15_no_fx" not in flags:
                fin = floor_inputs(market=gp_market, route_class=route_class, origin=origin, quantity=int(pack), quote_currency=currency, settings=fsettings, customer=customer, vat=vat, gp=gp or None, provisional=provisional, channel=channel, settlement_market=row.get("settlement_market"))  # noqa: E501
                methods = fin.get("methods")
                flags.extend([] if methods else ["floor_inputs_unavailable"])
                if channel_cost is not None and methods:
                    for q in range(int(pack), stock + 1, int(pack)):
                        quantity_buy = buy
                        if row.get('contract_pools') is not None:
                            quantity_buy = row['contract_pools'].get(q)
                            if quantity_buy is None:
                                b['floors'].append({'q':q,'floor':None,'reason':'pooled_quantity_unavailable'})
                                continue
                        total = strategy_quote_total(row, q, customer) if freight_required else Decimal(0)
                        if total is None or total < 0:
                            b["floors"].append({"q": q, "floor": None, "reason": "needs_quote"})
                            b["needs_quote_count"] += 1
                            continue
                        freight = ship_unit_for(total, q)
                        duty = band_dec(workings.get("duty_unit", workings.get("duty_unit_gbp", 0)))
                        if legacy_duty and duty_currency != currency and duty is not None:
                            duty *= fx  # validated FX role and GBP source metadata above
                        if duty is None or duty < 0:
                            flags.append("input_invalid")
                            continue
                        if gp:
                            cost2, import_vat, deduction = gp_unit_cost(quantity_buy, gp, market=gp_market, inbound=inbound)
                            cost3 = cost2 + import_vat + freight  # PR 957: EU import VAT on Buy x VD, never on Cost 2
                            fin_units[q] = gp_flags.fin_unit_cost(cost2, import_vat, freight)  # FIN Cost 3 (P08 flag)
                            fin_iv = gp_flags.fin_formula_import_vat(quantity_buy, gp["VOLUME_DISCOUNT"], gp_flags.fin_import_vat_rate(supplied_gp, gp_market))
                            fin_detail[q] = (import_vat, None if fin_iv is None else (gp_flags.fin_unit_cost(cost2, fin_iv, freight), fin_iv))  # ruling B: internal report only
                        else:
                            basis = cost_basis(origin, workings.get("cost_rule"))
                            if basis is None:
                                flags.append("route_unconfigured")
                                break
                            parts = unit_economics(buy, Decimal(0), freight, basis, duty)
                            cost3 = parts["import_price"] + parts["freight_unit"] + parts["import_vat_on_freight_duty"]
                            deduction = Decimal(0)
                        k = q * (cost3 + duty + channel_cost + (row.get('contract_conversion') or Decimal(0)))
                        # vat, V, min GP / margin (per-market: private GP store only, G14) and currencies: scripts/pricing/floor_inputs.py
                        args = (k, q, fin["vat"], fin["deduction"], fin["minimum_gp"], fin["margin"])
                        currencies = {"quote_currency": fin["quote_currency"], "settlement_currency": fin["settlement_currency"]}
                        result = pe.strategy_floor(*args, methods, **currencies)
                        bank = pe.strategy_floor(*args, {"bank": methods["bank"]}, **currencies)
                        if any(v is not None and (not v.is_finite() or v <= 0)
                               for result_row in (result, bank) for v in (result_row.get("floor"),)):
                            flags.append("band_bounds_invalid")
                            continue
                        if result.get("reason"):
                            flags.append(result["reason"])
                        b["floors"].append({"q": q, **result, "floor_bank": bank["floor"],
                            "bank_discount_max": strategy_bank_discount(bank["floor"], cap, Decimal(str(values["bank_transfer_discount_cap_pct"])) / 100) if channel in ("direct",) else None,
                            "break_even_at_ceiling": result["floor"] is not None and cap is not None and result["raw_floor"] <= cap,
                            "feasible_grid_prices": [p for p in b["grid_prices"] if result["floor"] is not None and p >= result["raw_floor"]]})
            computed = [f for f in b["floors"] if f.get("floor") is not None]
            feasible = [f for f in computed if cap is not None and f["raw_floor"] <= cap]
            if computed:
                b["q_best"] = min(computed, key=lambda f: (f["raw_floor"], f["q"]))["q"]
            if feasible:
                first = feasible[0]
                b.update(q_min_feasible=first["q"], floor_at_q_min=first["floor"], binding_method=first["binding_method"],
                         bank_discount_max=first["bank_discount_max"])
            elif computed and not b["needs_quote_count"] and cap is not None:
                flags.append("g13_no_feasible_q")
            if b["needs_quote_count"] and not computed:
                flags.append("g15_no_dhl")
            if not stock:
                flags.append("stock_unavailable")
        blockers = set(flags) - {"g11_rise_capped", "spine_input_unlinked"}
        if provisional:
            blockers.discard("gp_settings_unavailable")
        b["with_band"] = b["q_min_feasible"] is not None and not blockers
        # A private band applies to exactly one quotable quantity. Never combine
        # a bulk floor with a single-unit price; consumers must carry band_quantity.
        b["band_quantity"] = None
        if b["with_band"]:
            quotable = [f for f in b["floors"] if f.get("feasible_grid_prices")]
            if quotable:
                chosen = min(quotable, key=lambda f: (min(f["feasible_grid_prices"]), f["q"]))
                lower, upper, floor = min(chosen["feasible_grid_prices"]), max(chosen["feasible_grid_prices"]), chosen["floor"]
                if (all(v.is_finite() for v in (floor, lower, upper)) and 0 < floor <= lower <= upper
                        and type(chosen["q"]) is int and chosen["q"] > 0):
                    b.update(band_upper=upper, band_lower=lower, floor=floor, band_quantity=chosen["q"])
                    kernel_iv, fin_side = fin_detail.get(chosen["q"], (None, None))
                    b.update(gp_flags.band_gp_flag(lower, fin_units.get(chosen["q"]), fin["vat"], gp_flags.gp_thresholds(supplied_gp, gp_market),
                                                   kernel_import_vat=kernel_iv, fin=fin_side))  # P08: RED/AMBER, flag only (kernel)
                else:
                    flags.append("band_bounds_invalid")
                    b["with_band"] = False
            else:
                flags.append("band_grid_unavailable")
                b["with_band"] = False
        b["flags"] = sorted(set(flags))
        bands.append(b)
    return {"bands": bands, "review": review}


class StrategyGPSettingsError(ValueError):
    """Provider failure with a fixed public reason and no provider details."""


try:  # shared WP1/WP3 builder: PR 957 cost model, per-market GP settings, floor inputs
    from scripts.pricing.floor_inputs import floor_inputs, floor_settings, basis_market, cost2_and_vat_base, gp_cost2_and_deduction, gp_for_route, landed_goods_unit, gp_market_settings, gp_unit_cost, route_gp  # noqa: F401
    from scripts.pricing import gp_flags, gp_settings_source
except ImportError:  # run as a file from scripts/t2x_envision
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.pricing.floor_inputs import floor_inputs, floor_settings, basis_market, cost2_and_vat_base, gp_cost2_and_deduction, gp_for_route, landed_goods_unit, gp_market_settings, gp_unit_cost, route_gp  # noqa: F401
    from scripts.pricing import gp_flags, gp_settings_source
# gp_cost2_and_deduction and the PR 957 / 3ca8b3fa GP helpers live in scripts/pricing/floor_inputs.py.


def strategy_gp_settings(*, include_metadata=False):
    """Read only; never return provider messages, settings in output, or secret paths. Source switch GP_SETTINGS_SOURCE
    (default legacy = GP API / private file, unchanged; 'store' = private GP store, fail closed): gp_settings_source.py."""
    return gp_settings_source.strategy_gp_settings(root=ROOT, error=StrategyGPSettingsError, to_decimal=band_dec,
                                                   include_metadata=include_metadata)


def strategy_identities(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Strict UPI gate; unavailable integrations never invent keys."""
    codes = [str(r.get("ean13") or "") for r in rows]
    try:
        return upi_keys.run(lambda cur: upi_keys.gtin_keys(cur, codes))
    except (AttributeError, upi_keys.UpiUnavailable):
        return {c: {"upi_status": "UPI_UNREACHABLE"} for c in codes}


def strategy_vat_rate(market: dict[str, Any] | None, customer: str, origin: str) -> Decimal | None:
    regime = (market or {}).get("vat_regime") or {}
    if regime.get("kind") == "none":
        return Decimal(0)
    if "rate" in regime:
        return band_dec(regime["rate"])
    if regime.get("rule_ref") == "scripts/cloud/founder_vat_rule.py:rate_for":
        rate, why = founder_vat_rule.rate_for(customer, regime.get("destination"), origin)
        if why == "formula_default_zero_rate":
            return None
        return band_dec(str(rate).rstrip("%")) / 100 if rate is not None else None
    return None


def strategy_public_prices(rows: list[dict[str, Any]], pricing_settings: dict[str, Any] | None = None,
                           *, now: datetime | None = None) -> dict[tuple[int, str], Decimal]:
    """Read the runner's saved shelf; explicit metadata gates grossing up current_ex."""
    _, policies = strategy_settings(pricing_settings)
    if policies is None:
        return {}
    now = now or datetime.now(timezone.utc)
    prices = {}
    markets = {m["id"]: m for m in (pricing_settings or {}).get("markets", [])}
    for row in rows:
        customer = row.get("customer_location") or row.get("market") or (pricing_settings or {}).get("market")
        market = markets.get(customer)
        currency = (market or {}).get("currency")
        if strategy_input_flags((row.get("input_metadata") or {}).get("public_price"), currency, now,
                                policies["values"]["input_cost_freshness_hours"]):
            continue
        value = band_dec(row.get("current_inc"))
        if value is None:
            net = band_dec(row.get("current_ex"))
            origin = row.get("supplier_location") or ((row.get("supplier_choice") or {}).get("chosen") or {}).get("country")
            vat = strategy_vat_rate(market, customer, origin)
            value = round2(net * (1 + vat)) if net is not None and vat is not None else None
        if value is not None and value > 0:
            prices[(row["store_id"], customer)] = value
    return prices


def strategy_spine_rows(rows, identities, packet):
    """Bind receipt facts using saved UPI resolution, never a row's identity claim."""
    result = []
    product_id = packet.get("channel_fee_product_id")
    market = packet.get("channel_fee_market")
    for row in rows:
        identity = identities.get(str(row.get("ean13") or "")) or {}
        key = identity.get("product_key")
        resolved = identity.get("upi_status") == "RESOLVED" and (
            type(key) is str and bool(key) or type(key) is int and key > 0)
        customer = row.get("customer_location") or row.get("market") or packet.get("settings", {}).get("market")
        matches = resolved and isinstance(product_id, str) and str(key) == product_id and customer == market
        if row.get('contract_money') and not matches:
            row = row | {'contract_flags':list(row.get('contract_flags', [])) + ['source_receipt_missing']}
        result.append({k: v for k, v in row.items() if k != "sales_channel"} | {
            "input_receipt_ids": packet["input_receipt_ids"] if matches else [],
            "channel_fee_inputs": packet.get("channel_fee_inputs", []) if matches else []})
    return result


def run_bands(args: argparse.Namespace) -> dict[str, Any]:
    """Only local reports; no apply, sheet, SSH, deploy, or Script Property setters."""
    # Managed spine packets carry receipt-pinned landed-cost facts and run with a
    # deliberately scrubbed child environment.  The interactive/file lane still
    # requires the founder-private factor before reading any local plan.
    if not getattr(args, "spine_input", False):
        get_factor("real_price_factor_eu")
    import subprocess
    from collections import Counter
    import set_prices_check

    out = Path(args.out).resolve()
    if out.is_relative_to(ROOT.resolve()):
        raise ValueError("output_inside_repo")
    packet = json.load(sys.stdin) if getattr(args, "spine_input", False) else None
    plan = packet["plan"] if packet else set_prices_check.read_json(args.plan)
    export = packet["settings"] if packet else (set_prices_check.read_json(args.settings_file) if getattr(args, "settings_file", None) else None)
    settings_version, policies = strategy_settings(export)
    if not isinstance(plan, dict) or not isinstance(plan.get("rows"), list):
        raise ValueError("invalid_plan")
    now, stamp = now_stamp()
    rows = plan["rows"]
    # Saved UPI resolution is an explicit offline input; never open a DB from this lane.
    identities = plan.get("identities") or {}
    field_contract = any('identity' in row or 'inputs' in row for row in rows)
    if (packet or field_contract) and rows and 'content_sha256' not in plan:
        raise ValueError('pricing_plan_version_or_hash_mismatch')
    if 'content_sha256' in plan:
        import hashlib
        body = {key:value for key,value in plan.items() if key != 'content_sha256'}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
        if (plan.get('settings_version') != settings_version or plan.get('profile_version') != (export or {}).get('profile_version')
                or digest != plan['content_sha256']):
            raise ValueError('pricing_plan_version_or_hash_mismatch')
        if field_contract:
            rows, identities = pricing_plan_rows(plan, export, now=now)
    if not field_contract:
        # Saved runner artifacts cannot claim the producer's validated internals.
        rows = [{key:value for key,value in row.items() if not key.startswith('contract_')} for row in rows]
    if packet:
        rows = strategy_spine_rows(rows, identities, packet)
    if args.keepa_refresh and policies and not packet:
        import set_prices_keepa
        refresh_rows = [r for r in rows if (identities.get(str(r.get("ean13") or "")) or {}).get("upi_status") == "RESOLVED"]
        import set_prices_sources

        def _refresh_product(r: dict) -> dict:
            amazon = {**((r.get("sources") or {}).get("amazon") or {}), "price_inc_vat": r.get("amazon_inc")}
            age_h = age_hours(amazon.get("observed_utc"), now)
            amazon["age_days"] = None if age_h is None else age_h / 24
            return {"ean13": r.get("ean13"), "asin": (r.get("sources") or {}).get("asin"), "amazon": amazon,
                    "problems": [] if band_dec(r.get("amazon_inc")) else [set_prices_sources.NO_AMAZON]}
        products = [_refresh_product(r) for r in refresh_rows]
        previous_blocks = [p["amazon"] for p in products]
        set_prices_keepa.refresh_amazon_prices(products, max_age_h=policies["values"]["keepa_freshness_hours"])
        now = now_stamp()[0]
        for r, product, previous in zip(refresh_rows, products, previous_blocks):
            r["amazon_inc"] = (product.get("amazon") or {}).get("price_inc_vat")
            r.setdefault("sources", {})["amazon"] = product.get("amazon") or {}
            if product.get('amazon') is not previous:
                block = product.get('amazon') or {}
                metadata = block.get('input_metadata')
                metadata = metadata if isinstance(metadata, dict) else {}
                provider_meta = block.get('source_provenance', metadata.get('amazon_inc', metadata))
                r.setdefault('input_metadata', {})['amazon_inc'] = input_metadata(
                    r['amazon_inc'], provider_meta, export, now=now, role='amazon_inc')
    gp, source = (None, 'none') if any(row.get('contract_money') for row in rows) else strategy_gp_settings()
    result = generate_strategy_bands(rows, identities, gp, now=now, public_prices=strategy_public_prices(rows, export, now=now),
                                     provisional=args.provisional_runner_basis, refresh_attempted=args.keepa_refresh, pricing_settings=export, profile_channels_only=bool(packet))
    counts = {}
    for b in result["bands"]:
        route_key = b["route_class"] or "unconfigured"
        if b["channel"] not in ("direct",):
            route_key += ":" + b["channel"]
        c = counts.setdefault(route_key, {"products": 0, "with_band": 0, "g13_no_feasible_q": 0,
            "needs_quote_only": 0, "q_min_feasible_histogram": dict.fromkeys(("1","2-5","6-10","11-25","26-50","51-100",">100"),0),
            "g9": {}, "g15": {}, "g11": {}, "route_unconfigured": 0})
        c["products"] += 1
        c["with_band"] += int(b["with_band"])
        c["floor_reached_at_some_q"] = c.get("floor_reached_at_some_q", 0) + int(b["q_min_feasible"] is not None)
        c["g13_no_feasible_q"] += int("g13_no_feasible_q" in b["flags"])
        c["route_unconfigured"] += int("route_unconfigured" in b["flags"])
        c["needs_quote_only"] += int(bool(b["floors"]) and all(f.get("reason") == "needs_quote" for f in b["floors"]))
        q = b["q_min_feasible"]
        if q:
            bucket = next((label for top,label in ((1,"1"),(5,"2-5"),(10,"6-10"),(25,"11-25"),(50,"26-50"),(100,"51-100")) if q <= top),">100")
            c["q_min_feasible_histogram"][bucket] += 1
        for flag in b["flags"]:
            for prefix in ("g9", "g15", "g11"):
                if flag.startswith(prefix + "_"):
                    c[prefix][flag] = c[prefix].get(flag, 0) + 1
    head = subprocess.run(["git", "-c", f"safe.directory={ROOT.as_posix()}", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, cwd=ROOT).stdout.strip()
    receipt = {"card_id": "WP1-bands-20261205", "dry_run": True, "created_utc": now.isoformat(),
               "rows_in": len(rows), "upi_resolved": sum(1 for r in rows if
                   (identities.get(str(r.get("ean13") or "")) or {}).get("upi_status") == "RESOLVED"),
               "review_by_status": dict(Counter((identities.get(str(r.get("ean13") or "")) or {}).get("upi_status", "UNKNOWN")
                   for r in rows if (identities.get(str(r.get("ean13") or "")) or {}).get("upi_status") != "RESOLVED")),
               "routes": counts, "gp_settings_source": source, "gp_flags": gp_flags.flag_counts(result["bands"]),
               "input_refusals": reader_refusal_counts(rows),
               "band_refusals": reader_refusal_counts([], result['bands']),
               "basis": "gp_calculator" if gp or any(b['basis']=='gp_calculator' for b in result['bands']) else "provisional_runner" if args.provisional_runner_basis else "unavailable",
               "config_hash": file_sha256(STRATEGY_CONFIG), "git_head": head, "settings_version": settings_version,
               "profile_version": (export or {}).get("profile_version"), "flags": [] if policies else ["settings_unavailable"],
               "bank_discount_label": "Bank transfer discount",
               "input_receipt_ids": sorted({i for b in result["bands"] for i in b["input_receipt_ids"]})}
    out = Path(args.out).resolve()
    if out.is_relative_to(ROOT.resolve()):   # the report holds floors and costs (internal): never inside the repo, never committed
        raise ValueError("output_inside_repo")
    out.mkdir(parents=True, exist_ok=True)
    receipt_path = out / f"bands_{stamp}.json"
    report_path = out / f"bands_{stamp}.md"
    receipt_path.write_text(json.dumps(receipt | result, default=str, indent=2) + "\n", encoding="utf-8")
    report_path.write_text("# Strategy price bands - founder internal, DRY RUN ONLY\n\n"
        + ("PROVISIONAL RUNNER BASIS\n\n" if receipt["basis"] == "provisional_runner" else "")
        + "One shown price; payment costs included. Bank transfer discount is negotiated in WP2.\n\n```json\n"
        + json.dumps(receipt | result, default=str, indent=2) + "\n```\n", encoding="utf-8")
    if packet:
        if not settings_version:
            raise ValueError("settings_unavailable")
        return {"settings_version": settings_version, "rows_in": len(rows),
                "with_band": sum(int(b["with_band"]) for b in result["bands"]), "review": len(result["review"]),
                "config_hash": receipt["config_hash"], "git_head": head,
                "basis": receipt["basis"], "gp_settings_source": source,
                "bank_discount_label": "Bank transfer discount"}
    return {"receipt": str(receipt_path)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="stage", required=True)
    b = sub.add_parser("bands", help="strategy bands: local internal JSON/Markdown only")
    b.add_argument("--plan")
    b.add_argument("--settings-file")
    b.add_argument("--spine-input", action="store_true", help="managed offline packet on stdin")
    b.add_argument("--out", required=True)
    b.add_argument("--keepa-refresh", action="store_true")
    b.add_argument("--provisional-runner-basis", action="store_true")
    p = sub.add_parser("plan")
    p.add_argument("--feed")
    p.add_argument("--sku", action="append")
    p.add_argument("--ean", action="append")
    p.add_argument("--refresh-amazon", action="store_true")
    p.add_argument("--refresh-all", action="store_true", help="with --refresh-amazon: refresh every product's Amazon price, not only stale ones")
    p.add_argument("--refresh-cap", type=float, help="Keepa token cap for this run (default set_prices_keepa.REFRESH_TOKEN_CAP)")
    a = sub.add_parser("apply")
    a.add_argument("--plan", required=True)
    a.add_argument("--stamp", required=True)
    a.add_argument("--keep-transient-holds", action="store_true", help="a hold from a passing input failure keeps the current price")
    s = sub.add_parser("sheet")
    s.add_argument("--plan", required=True)
    c = sub.add_parser("check")
    c.add_argument("--execute", action="store_true")
    c.add_argument("--stamp")
    e = sub.add_parser("eu", help="EU routes (2026-11-23): B2B prices for the EU members other than the NL (set_prices_eu.py)")
    e.add_argument("--execute", action="store_true")
    e.add_argument("--stamp")
    e.add_argument("--refresh-amazon", action="store_true", help="re-fetch stale Amazon.de/.fr/.it/.es records under the Keepa lease")
    e.add_argument("--recheck", action="store_true", help="hourly: re-prove, renew or clear today's EU approvals (no DHL, no backup)")
    e.add_argument("--invalidate", action="store_true", help="clear every live EU approval (the daily task stopped before the EU stage)")
    args = parser.parse_args(argv)
    if getattr(args, "execute", False) and not args.stamp and not (getattr(args, "recheck", False) or getattr(args, "invalidate", False)):
        parser.error(f"{args.stage} --execute needs --stamp")
    try:
        if not (args.stage == "bands" and getattr(args, "spine_input", False)):
            get_factor("real_price_factor_eu")
        if args.stage == "bands":
            receipt, code = run_bands(args), 0
        elif args.stage == "plan":
            receipt, code = run_plan(args), 0
        elif args.stage == "apply":
            receipt, code = run_apply(args)
        elif args.stage == "sheet":
            receipt, code = run_sheet(args)
        elif args.stage == "eu":
            import set_prices_eu  # noqa: PLC0415 - imports this module

            receipt, code = set_prices_eu.run_eu(args)
        else:
            receipt, code = run_check(args)
    except PrivateFactorsError as exc:
        receipt, code = {"step": "set_prices", "error": str(exc)}, 2
    except SystemExit as stop:
        receipt, code = {"step": "set_prices", "mode": args.stage, "error": str(stop)}, 2
    except Exception as exc:  # noqa: BLE001
        receipt, code = {"step": "set_prices", "mode": args.stage, "error": type(exc).__name__}, 1
    print(json.dumps(receipt))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
