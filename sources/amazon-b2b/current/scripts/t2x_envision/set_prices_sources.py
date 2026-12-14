"""Set Prices input sources: supplier cost/stock from FMS, Amazon UK price from the Keepa stores.

Spec: C:/q/icqa/setprices/SPEC.md, "Data sources" and "Module split" (founder-approved 2026-11-09).
``load_inputs(eans, feed, refresh_amazon)`` returns one dict per product; a missing piece is None plus a
problem string, and one bad product never raises.

Where each number comes from (all read-only):
- Supplier offer: ``public.fms_daily_products.suppliers`` (Scraper project, FMS_DATABASE_URL), the rows the
  VAT Calculator "FMS Supplier Costs" exporter reads (E:/q/fmsgap/fms_costs.py). Products join by EAN token,
  GTIN-14 padded, because ``ean`` holds comma lists and both spellings. The offer kept is the exporter's:
  in stock, priced, location EU/UK, cheapest effective GBP for a UK destination (EU x the compulsory real-price factor for ranking only).
- FX (GBP per EUR): an explicit override, else MOQ.gs's own rate (DHL Settings ``moqFxEurToGbp`` =
  GOOGLEFINANCE EURGBP, IT Sales Lead Tracker), else the ECB daily reference rate
  (scripts/cloud/fetch_ecb_fx_rates.py). Never hardcoded. PRICING_FX_SOURCE=store (default unset = the chain above)
  reads ONLY the versioned FX store (migration 20261213_0140, scripts/pricing/fx_store.py) and fails closed when it is
  missing or older than its staleness limit; no sheet or ECB fallback.
- ASIN: ``inventory.master_product`` (CRM project; barcode GTIN-14, then barcodes_alt), then UK
  ``public.keepa_static`` ean/upc, then ``public.fms_products.asin``. A candidate whose MPN is the SKU wins.
- Amazon UK price incl. VAT: the freshest of ``public.keepa_dynamic`` UK ``buy_box`` (Current + Shipping,
  API minor units only), ``public.keepa_history_observation`` UK csv 18 (buy box incl. shipping) and CRM
  ``app.keepa_market_snapshot`` UK/co.uk ``buy_box_amount``. Older than 7 days -> "stale Amazon price".
- ``--feed``: the founder's xlsx overrides cost, stock and Amazon price per row where present.
- ``--refresh-amazon`` (scripts/t2x_envision/set_prices_keepa.py): stale/missing UK prices are fetched live
  through scripts/oneshot/keepa_system.py (UK,
  offers 0; EAN -> ASIN via Keepa's code= lookup when no ASIN is known) while holding the shared Keepa lease
  (media360_daily.StateLock over reports/media360_daily/state.json.lock), capped at 40 tokens and never below
  the shared 20-token floor. Source 'keepa_live'. Nothing is written to Supabase.

DSNs are never printed: a connection failure is recorded as its exception type only.
"""
from __future__ import annotations

try:
    from scripts.t2x_envision.private_factors import get_factor, PrivateFactorsError
except ModuleNotFoundError:  # direct script invocation
    from private_factors import get_factor, PrivateFactorsError
_PRIVATE_NAMES = {'EU_TO_UK_FACTOR': 'real_price_factor_eu'}
def __getattr__(name):
    if name in _PRIVATE_NAMES:
        value = get_factor(_PRIVATE_NAMES[name])
        return float(str(value))
    raise AttributeError(name)

def _private_value(name):
    return globals()[name] if name in globals() else __getattr__(name)


import argparse
import math
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upi_keys  # noqa: E402 - UPI migration M11 identity (dark until ENVISION_UPI_IDENTITY=1)


class ReadOnlyViolation(RuntimeError):
    """A read-only producer reached a capability it cannot use."""


_READ_ONLY = ContextVar('h04_read_only', default=False)


@contextmanager
def read_only_scope():
    token = _READ_ONLY.set(True)
    try:
        yield
    finally:
        _READ_ONLY.reset(token)


def require_live(reason):
    if _READ_ONLY.get():
        raise ReadOnlyViolation(reason)


def read_only_reader(fn):
    @wraps(fn)
    def run(*args, **kwargs):
        with read_only_scope():
            return fn(*args, **kwargs)
    return run
from pricing_provenance import input_metadata  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ADAPTER = json.loads((ROOT / 'config/pricing_source_adapter.json').read_text(encoding='utf-8'))
PROFILE_MARKETS = json.loads((ROOT / 'config/project_profile_seed.json').read_text(encoding='utf-8'))['profile']['markets']
def market_currency(market):
    return next((m['currency'] for m in PROFILE_MARKETS if m['id'] == market), None)

SOURCE_CURRENCY = market_currency(SOURCE_ADAPTER['market'])
FEED_CURRENCY = market_currency(SOURCE_ADAPTER['feed_market'])
SOURCE_PRICE_FIELD = SOURCE_ADAPTER['price_field']
REPORT_DIR = ROOT / "reports" / "t2x_envision" / "set_prices"
PRODUCTS_JSON = REPORT_DIR / "products.json"
VAT_LINK_GS = ROOT / "scripts" / "dhl_sheet" / "VAT_Link.gs"

STALE_AMAZON_DAYS = 7
KEEPA_EPOCH = datetime(2011, 1, 1, tzinfo=timezone.utc)
UK_MARKETS = ("UK", "co.uk", "CO.UK")
STALE_AMAZON = "stale Amazon price"
NO_AMAZON = "no Amazon UK price"
NO_OFFER = "no in-stock FMS offer"
FEED_NO_STOCK = "no in-stock offer (feed)"
EMPTY_DATA: dict = {"offers": {}, "run": {}, "asins": {}, "amazon": []}

# The 16 Bestseller B2B products (founder sheet "Bestseller B2B 2.xlsx"), used when products.json is absent.
BESTSELLER_EANS = ("810084693650", "810010071156", "0817882028554", "6935364084233", "718037899817",
                   "8719706009812", "8806094215038", "0649528905635", "730143314930", "730143315289",
                   "730143315555", "730143315609", "730143314190", "0097855170002", "5032037279178",
                   "810084691090")

FEED_HEADERS = {"mpn/sku": "sku", "ean": "ean", "brand": "brand", "title": "title", "stock": "stock",
                "eucostprice": "eu_cost_eur", "gbp": "gbp", "amazonprice": "amazon_price"}


# ----------------------------------------------------------------------------------------------- pure helpers
def digits(value: Any) -> str:
    """Digits of a cell; a numeric EAN keeps every digit (a float 8.1e11 is written out in full)."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"[^0-9]", "", str(value if value is not None else ""))


def normalise_ean(value: Any) -> str | None:
    """EAN as GTIN-13 (left-padded; a GTIN-14 with a leading 0 is shortened). None when not a barcode."""
    d = digits(value)
    if not 8 <= len(d) <= 14 or not d.strip("0"):
        return None
    if len(d) == 14:
        return d[1:] if d.startswith("0") else None
    return d.zfill(13)


def gtin14(value: Any) -> str | None:
    d = digits(value)
    return d.zfill(14) if 8 <= len(d) <= 14 and d.strip("0") else None


def code_tokens(text: Any) -> list[str]:
    """GTIN-14 keys of every barcode in a field that may hold a comma list ("1210002635530, 6935364084233")."""
    out: list[str] = []
    for token in re.split(r"[^0-9]+", str(text or "")):
        key = gtin14(token)
        if key and key not in out:
            out.append(key)
    return out


def iso(moment: datetime | None) -> str | None:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds") if moment else None


def parse_time(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def age_days(observed: datetime | None, now: datetime) -> float | None:
    return None if observed is None else round((now - observed).total_seconds() / 86400, 2)


def keepa_minute_to_utc(minute: Any) -> datetime | None:
    if isinstance(minute, bool) or not isinstance(minute, (int, float)) or minute <= 0:
        return None
    return KEEPA_EPOCH + timedelta(minutes=int(minute))


def to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(str(value).replace(",", "").replace("£", "").replace("€", "").strip())
    except ValueError:
        return None
    return number if number == number else None


# -------------------------------------------------------------------------------------------------- feed
def _header_key(text: Any) -> str:
    return re.sub(r"[^a-z/]", "", str(text or "").lower())


def feed_fx(formula: Any) -> float | None:
    """The multiplier of the feed's GBP formula (=H2*0.8340765); a plain value is not trusted."""
    text = str(formula or "")
    match = re.search(r"\*\s*([0-9]*\.?[0-9]+)", text)
    return float(match.group(1)) if match and text.startswith("=") else None


def _feed_row(row: list[Any], columns: dict[str, int], n: int, fx: float | None) -> dict:
    def cell(name: str) -> Any:
        i = columns.get(name)
        return row[i] if i is not None and i < len(row) else None

    sku = cell("sku")
    return {"row": n, "sku": str(sku).strip() or None if sku is not None else None, "brand": cell("brand"),
            "title": cell("title"), "stock": to_float(cell("stock")), "eu_cost_eur": to_float(cell("eu_cost_eur")),
            "amazon_price_inc_vat": to_float(cell("amazon_price")), "fx": fx}


def parse_feed_rows(rows: list[list[Any]], formulas: list[list[Any]] | None = None) -> tuple[dict[str, dict], list[str]]:
    """Feed rows (header first) -> ({ean13: row}, problems). Formula cells are never used as values;
    the FX is the GBP formula's multiplier when the formula grid is given."""
    if not rows:
        return {}, ["feed is empty"]
    columns = {FEED_HEADERS[k]: i for i, k in enumerate(_header_key(h) for h in rows[0]) if k in FEED_HEADERS}
    if "ean" not in columns:
        return {}, ["feed has no EAN column"]
    out: dict[str, dict] = {}
    problems: list[str] = []
    for n, row in enumerate(rows[1:], start=2):
        ean = normalise_ean(row[columns["ean"]] if columns["ean"] < len(row) else None)
        if not ean:
            if any(v not in (None, "") for v in row):
                problems.append(f"feed row {n}: no usable EAN")
            continue
        if ean in out:
            problems.append(f"feed row {n}: duplicate EAN {ean}")
            continue
        frow = formulas[n - 1] if formulas and n - 1 < len(formulas) else []
        gbp = columns.get("gbp")
        fx = feed_fx(frow[gbp]) if gbp is not None and gbp < len(frow) else None
        out[ean] = _feed_row(row, columns, n, fx)
    return out, problems


def read_feed(path: Path) -> tuple[dict[str, dict], list[str], datetime]:
    import openpyxl  # noqa: PLC0415

    values = openpyxl.load_workbook(path, data_only=True, read_only=True)
    formulas = openpyxl.load_workbook(path, data_only=False, read_only=True)
    sheet = "Sheet1" if "Sheet1" in values.sheetnames else values.sheetnames[0]
    grid = [list(r) for r in values[sheet].iter_rows(values_only=True)]
    fgrid = [list(r) for r in formulas[sheet].iter_rows(values_only=True)]
    rows, problems = parse_feed_rows(grid, fgrid)
    return rows, problems, datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)


# ---------------------------------------------------------------------------------------- choice rules
def rank_offers(offers: Iterable[dict]) -> list[dict]:
    """The FMS cost exporter's rule: in stock, priced, location EU/UK; cheapest effective GBP for a UK
    destination (EU x the compulsory real-price factor, UK as is) first, ties to the larger stock. Ranks on FMS's own price_gbp."""
    get_factor("real_price_factor_eu")  # refuse even a UK-only ranking without private configuration
    ranked = []
    for offer in offers:
        price, gbp, stock = to_float(offer.get("price")), to_float(offer.get("price_gbp")), to_float(offer.get("stock"))
        location = str(offer.get("location") or "").upper()
        if not (price and price > 0 and gbp and gbp > 0 and stock and stock > 0) or location not in ("EU", "UK"):
            continue
        ranked.append(((gbp * (_private_value("EU_TO_UK_FACTOR") if location == "EU" else 1.0), -stock), len(ranked), offer))
    return [offer for _key, _n, offer in sorted(ranked, key=lambda t: (t[0], t[1]))]


def choose_offer(offers: Iterable[dict]) -> dict | None:
    ranked = rank_offers(offers)
    return ranked[0] if ranked else None


def choose_asin(candidates: list[dict], sku: str | None) -> tuple[str | None, list[str]]:
    """Candidates come in priority order. One whose MPN equals the SKU wins; other ASINs are noted."""
    if not candidates:
        return None, ["no ASIN for EAN"]

    def norm(s: Any) -> str:
        return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())

    pick = next((c for c in candidates if sku and norm(c.get("mpn")) == norm(sku)), candidates[0])
    others = sorted({c["asin"] for c in candidates} - {pick["asin"]})
    return pick["asin"], ([f"other ASIN candidates: {', '.join(others)}"] if others else [])


def freshest(observations: Iterable[dict]) -> dict | None:
    rows = [o for o in observations if o.get("price_inc_vat") and o.get("observed")]
    return max(rows, key=lambda o: o["observed"]) if rows else None


def amazon_block(obs: dict | None, now: datetime, *, pricing_settings=None) -> tuple[dict | None, list[str]]:
    if obs is None:
        return None, [NO_AMAZON]
    age = age_days(obs["observed"], now)
    block = {"price_inc_vat": round(obs["price_inc_vat"], 2), "observed_utc": iso(obs["observed"]),
             "source": obs["source"], "age_days": age, "asin": obs.get("asin")}
    source = dict(obs.get('provenance') or {})
    block['source_provenance'] = dict(source)
    block['input_metadata'] = {'amazon_inc': input_metadata(obs['price_inc_vat'], source, pricing_settings, now=now, role='amazon_inc')}
    return block, ([STALE_AMAZON] if age is None or age > STALE_AMAZON_DAYS else [])


def supplier_block(offer: dict | None, fx: dict, now: datetime, run: dict | None, *, pricing_settings=None) -> tuple[dict | None, list[str]]:
    if offer is None:
        return None, [NO_OFFER]
    currency = str(offer.get("currency") or "").upper()
    price = to_float(offer.get("price"))
    rate = 1.0 if currency == SOURCE_CURRENCY else (fx.get("rate") if currency == FEED_CURRENCY else None)
    observed = parse_time(offer.get("updated"))
    run = run or {}
    block = {"name": offer.get("supplier"), "country": str(offer.get("location") or "").upper(), "currency": currency,
             "price": price, "price_gbp": round(price * rate, 4) if rate and price else None,
             "fx": rate, "fx_source": SOURCE_CURRENCY if currency == SOURCE_CURRENCY else fx.get("source"),
             "fx_observed_utc": None if currency == SOURCE_CURRENCY else fx.get("observed_utc"),
             "fx_notes": [] if currency == SOURCE_CURRENCY else list(fx.get("notes") or []),
             **({"fx_valid_until": fx["valid_until"]} if currency != SOURCE_CURRENCY and fx.get("valid_until") else {}),
             "fms_price_gbp": to_float(offer.get("price_gbp")), "stock": to_float(offer.get("stock")),
             "observed_utc": iso(observed), "age_days": age_days(observed, now),
             "source": offer.get("source") or "fms:public.fms_daily_products.suppliers", "fms_product_id": offer.get("product_id"),
             "mov_gbp": offer.get("mov_gbp"), "cost_rule": offer.get("cost_rule"), "unit": offer.get("unit"),
             "preorder": offer.get("preorder"), "delivery_weeks": offer.get("delivery_weeks"), "terms_verified": offer.get("terms_verified"), "lone": offer.get("lone", False),
             "fms_run_id": run.get("run_id"), "fms_built_utc": iso(parse_time(run.get("built_at")))}
    source = dict(offer.get('provenance') or {})
    if 'pdef_component' in offer:
        source['pdef_component'] = offer['pdef_component']
    block['input_metadata'] = {'supplier_price': input_metadata(price, source, pricing_settings, now=now, role='supplier_price')}
    for role, value in [('stock', block['stock']), ('pack', offer.get('unit'))]:
        proof = offer.get(role + '_provenance')
        proof = proof if isinstance(proof, dict) else {}
        block['input_metadata'][role] = input_metadata(value, proof, pricing_settings, now=now, role=role)
        if any(proof.get(k) is None or proof.get(k) == '' for k in ('state','direct','authoritative','value_type','expected_value_type','observed_at','source_id')) or proof.get('unit') != 'count' or proof.get('currency') is not None or type(proof.get('confidence')) not in (int, float) or not math.isfinite(proof['confidence']) or not 0 <= proof['confidence'] <= 1:
            block['input_metadata'][role].update(state='PROVENANCE_MISSING', confidence=None)
    fx_source = dict(fx.get('provenance') or {})
    block['input_metadata']['fx'] = input_metadata(rate, fx_source, pricing_settings, now=now, role='fx')
    return block, ([] if rate else [f"no FX rate for {currency or 'unknown currency'}"])


def _feed_supplier(product: dict, row: dict, rate: float | None, fx_override: float | None,
                   feed_time: datetime, now: datetime) -> dict:
    db_stock = (product.get("supplier") or {}).get("stock")
    return {"name": "feed", "country": SOURCE_ADAPTER["feed_location"], "currency": FEED_CURRENCY, "price": row["eu_cost_eur"],
            "price_gbp": round(row["eu_cost_eur"] * rate, 4) if rate else None, "fx": rate,
            "fx_source": "override" if fx_override else ("feed GBP formula" if rate else None),
            "stock": row["stock"] if row.get("stock") is not None else db_stock,
            "observed_utc": iso(feed_time), "age_days": age_days(feed_time, now), "source": f"feed row {row['row']}"}


def apply_feed(product: dict, row: dict | None, fx_override: float | None, feed_time: datetime, now: datetime) -> dict:
    """Feed values win where present (spec: optional override); the database values stay under db_*.
    Whenever the feed overrides the supplier (cost or stock), ``offers`` becomes that one overridden block,
    or empty when it is not in stock and priced: pricing walks ``offers``, so it must never see DB offers
    the feed has contradicted (Codex round 1 P1: feed stock 0 must not price 500 DB units)."""
    if not row:
        return product
    out = dict(product, feed_row=row["row"], sku=row.get("sku") or product.get("sku"),
               sku_source="feed" if row.get("sku") else product.get("sku_source"))
    problems = list(product["problems"])
    overridden = False
    if row.get("eu_cost_eur"):
        rate = fx_override or row.get("fx")
        out["supplier"] = _feed_supplier(product, row, rate, fx_override, feed_time, now)
        problems = [p for p in problems if p != NO_OFFER and not p.startswith("no FX rate")]
        problems += [] if rate else ["no FX rate for feed EUR cost"]
        overridden = True
    elif row.get("stock") is not None and product.get("supplier"):
        out["supplier"] = dict(product["supplier"], stock=row["stock"], stock_source=f"feed row {row['row']}")
        overridden = True
    if overridden:
        out["db_supplier"], out["db_offers"] = product.get("supplier"), product.get("offers")
        sup = out["supplier"]
        in_stock = (sup.get("stock") or 0) > 0 and (sup.get("price") or 0) > 0
        out["offers"] = [sup] if in_stock else []
        problems += [] if in_stock else [FEED_NO_STOCK]
    if row.get("amazon_price_inc_vat"):
        out["db_amazon"] = product.get("amazon")
        age = age_days(feed_time, now)
        out["amazon"] = {"price_inc_vat": row["amazon_price_inc_vat"], "observed_utc": iso(feed_time),
                         "source": f"feed row {row['row']}", "age_days": age}
        problems = [p for p in problems if p not in (STALE_AMAZON, NO_AMAZON)]
        problems += [STALE_AMAZON] if age > STALE_AMAZON_DAYS else []
    # Spreadsheet overrides have no approved source contract. Never inherit DB confidence.
    if overridden:
        sup = out['supplier']
        sup['input_metadata'] = {role: input_metadata(sup.get(key),
            dict(currency=unit, value_type='number', expected_value_type='number',
                 observed_at=iso(feed_time)), None, now=now, role=role)
            for role, key, unit in [('supplier_price','price',sup.get('currency')), ('stock','stock','count'), ('pack','unit','count'), ('fx','fx',SOURCE_CURRENCY)]}
    if row.get('amazon_price_inc_vat'):
        out[SOURCE_PRICE_FIELD]['input_metadata'] = {'amazon_inc': input_metadata(row[SOURCE_ADAPTER['feed_price_field']],
            dict(currency=SOURCE_CURRENCY, value_type='number', expected_value_type='number', observed_at=iso(feed_time)),
            None, now=now, role='amazon_inc')}
    out["problems"] = problems
    return out


def compare_with_feed(product: dict, row: dict | None) -> dict | None:
    """Database values next to the founder's sheet, for the report (never used for pricing)."""
    if not row:
        return None
    sup = product.get("db_supplier", product.get("supplier")) or {}
    amz = product.get("db_amazon", product.get("amazon")) or {}
    native_price = sup.get("price") if sup.get("currency") == FEED_CURRENCY else None
    return {"feed_eu_cost_eur": row.get("eu_cost_eur"), "db_supplier": sup.get("name"), "db_cost": sup.get("price"),
            "db_currency": sup.get("currency"),
            "db_cost_eur_diff": round(native_price - row["eu_cost_eur"], 2) if native_price and row.get("eu_cost_eur") else None,
            "feed_stock": row.get("stock"), "db_stock": sup.get("stock"),
            "feed_amazon": row.get("amazon_price_inc_vat"), "db_amazon": amz.get("price_inc_vat"),
            "db_amazon_age_days": amz.get("age_days"),
            "amazon_diff": round(amz["price_inc_vat"] - row["amazon_price_inc_vat"], 2)
            if amz.get("price_inc_vat") and row.get("amazon_price_inc_vat") else None}


# --------------------------------------------------------------------------------------- database readers
@contextmanager
def connect(env_name: str, problems: list[str], *, env_only=False) -> Iterator[Any]:
    """Read-only connection through the repo DSN helper; a failure yields None and records only its type."""
    require_live('database_connect_forbidden')
    conn = None
    try:
        if env_only and not os.environ.get(env_name):
            raise ReadOnlyViolation('source_database_unconfigured')
        sys.path.insert(0, str(ROOT / "scripts"))
        import psycopg  # noqa: PLC0415
        from warehouse import _db  # noqa: PLC0415

        conn = psycopg.connect(_db.require_dsn(env_name), connect_timeout=30,
                               options="-c default_transaction_read_only=on -c statement_timeout=180000")
    except BaseException as exc:  # noqa: BLE001 - SystemExit from require_dsn included; never echo the message
        problems.append(f"{env_name} unavailable: {type(exc).__name__}")
    try:
        yield conn
    finally:
        if conn is not None:
            conn.close()


def _rows(conn: Any, sql: str, params: Any = None) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        names = [d[0] for d in cur.description or []]
        return [dict(zip(names, r)) for r in cur.fetchall()]


def _ean_regex(keys: Iterable[str]) -> str:
    """Pre-filter only; every hit is confirmed by exact GTIN-14 token match in Python."""
    return "(" + "|".join(sorted({k.lstrip("0") for k in keys})) + ")"


def fetch_fms_offers(conn: Any, keys: list[str]) -> tuple[dict[str, list[dict]], dict]:
    """{gtin14: [supplier offer + product_id]} from the latest FMS daily run, plus that run's id/time."""
    rows = _rows(conn, """select product_id, ean, mpn, suppliers, run_id, built_at from public.fms_daily_products
                           where ean ~ %s""", (_ean_regex(keys),))
    import supplier_api_offers as apis  # noqa: PLC0415  (the blocked-distributor list lives there)

    out: dict[str, list[dict]] = {k: [] for k in keys}
    run: dict = {}
    for r in rows:
        for key in set(code_tokens(r["ean"])) & set(keys):
            out[key] += [dict(s, product_id=r["product_id"], mpn=r["mpn"]) for s in (r["suppliers"] or [])
                         if not apis.blocked_distributor(name=s.get("supplier") or s.get("vendor") or s.get("name"))]
        if r["built_at"] and (not run or r["built_at"] > run["built_at"]):
            run = {"run_id": r["run_id"], "built_at": r["built_at"]}
    return out, run


def fetch_scraper_asins(conn: Any, keys: list[str]) -> dict[str, list[dict]]:
    """ASIN candidates from UK keepa_static (ean/upc) then fms_products.asin, per GTIN-14."""
    out: dict[str, list[dict]] = {k: [] for k in keys}
    pattern = _ean_regex(keys)
    for r in _rows(conn, """select asin, ean, upc, "partNumber" as mpn from public.keepa_static
                             where marketplace = 'UK' and (ean ~ %s or upc ~ %s)""", (pattern, pattern)):
        for key in set(code_tokens(r["ean"]) + code_tokens(r["upc"])) & set(keys):
            out[key].append({"asin": r["asin"], "mpn": r["mpn"], "source": "public.keepa_static UK"})
    for r in _rows(conn, """select distinct asin, ean, mpn from public.fms_products
                             where ean ~ %s and coalesce(asin, '') <> ''""", (pattern,)):
        for key in set(code_tokens(r["ean"])) & set(keys):
            out[key].append({"asin": r["asin"], "mpn": r["mpn"], "source": "public.fms_products"})
    return out


def fetch_master_asins(conn: Any, keys: list[str]) -> dict[str, list[dict]]:
    """inventory.master_product: barcode (GTIN-14) first, then barcodes_alt (not consistently padded)."""
    out: dict[str, list[dict]] = {k: [] for k in keys}
    alt = sorted(set(keys) | {k.lstrip("0") for k in keys} | {k[1:] for k in keys})
    rows = _rows(conn, """select asin, barcode, barcodes_alt, mpn from inventory.master_product
                           where coalesce(asin, '') <> '' and (barcode = any(%s) or barcodes_alt && %s::text[])""",
                 (keys, alt))
    for r in rows:
        if r["barcode"] in out:
            out[r["barcode"]].append({"asin": r["asin"], "mpn": r["mpn"], "source": "inventory.master_product.barcode"})
    for r in rows:
        for key in {gtin14(a) for a in (r["barcodes_alt"] or [])} & set(keys):
            out[key].append({"asin": r["asin"], "mpn": r["mpn"], "source": "inventory.master_product.barcodes_alt"})
    return out


def dynamic_buy_box(asin: str, data: dict, fetched: datetime) -> dict | None:
    """keepa_dynamic buy_box group -> observation. Only API landings are priced: they carry minor units
    (Landing Shape api_minor_units_v1, or Keepa's integer 'Last Update'); an unproven scale is skipped."""
    current, shipping = data.get("Current"), data.get("Shipping")
    if isinstance(current, bool) or not isinstance(current, (int, float)) or not math.isfinite(current) or current <= 0:
        return None
    api_shape = (str(data.get("Landing Shape") or "").startswith("api_minor_units")
                 or isinstance(data.get("Last Update"), int) and not isinstance(data.get("Last Update"), bool))
    if not api_shape:
        return None
    if isinstance(shipping, bool) or not isinstance(shipping, (int, float)) or not math.isfinite(shipping) or shipping < 0:
        return None
    if keepa_minute_to_utc(data.get('Last Update')) is None:
        return None
    if not math.isfinite(current + shipping):
        return None
    ship = shipping
    return {"asin": asin, "price_inc_vat": (current + ship) / 100,
            "observed": keepa_minute_to_utc(data.get("Last Update")),
            "source_observed": keepa_minute_to_utc(data.get("Last Update")),
            "provenance": {'state': 'VALUE', 'authoritative': True, 'direct': True, 'currency': SOURCE_CURRENCY,
                           'value_type': 'number', 'expected_value_type': 'number',
                           'observed_at': iso(keepa_minute_to_utc(data.get('Last Update'))),
                           'source_id': f"dynamic:{asin}:{data.get('Last Update')}" if data.get('Last Update') is not None else None},
            "source": "keepa:public.keepa_dynamic UK buy_box (Current+Shipping; Last Update)", "fetched_utc": iso(fetched)}


def fetch_scraper_amazon(conn: Any, asins: list[str]) -> list[dict]:
    obs: list[dict] = []
    for r in _rows(conn, """select distinct on (asin) asin, data, fetched_at from public.keepa_dynamic
                             where asin = any(%s) and marketplace = 'UK' and field_group = 'buy_box'
                             order by asin, fetched_at desc""", (asins,)):
        row = dynamic_buy_box(r["asin"], r["data"] or {}, r["fetched_at"])
        if row:
            obs.append(row)
    for r in _rows(conn, """select distinct on (asin) asin, observed_at, value, value_unit
                             from public.keepa_history_observation
                             where asin = any(%s) and marketplace = 'UK' and csv_index = 18 and value > 0
                             order by asin, observed_at desc""", (asins,)):
        if r["value_unit"] == "cents":
            obs.append({"asin": r["asin"], "price_inc_vat": float(r["value"]) / 100, "observed": r["observed_at"],
                        "source": SOURCE_ADAPTER['history_source'],
                        "provenance": {'state': 'VALUE', 'authoritative': True, 'direct': True, 'currency': SOURCE_CURRENCY,
                                       'value_type': 'number', 'expected_value_type': 'number',
                                       'observed_at': iso(r['observed_at']),
                                       'source_id': f"history:{r['asin']}:{iso(r['observed_at'])}:18"}})
    return obs


def fetch_crm_amazon(conn: Any, asins: list[str]) -> list[dict]:
    rows = _rows(conn, """select distinct on (asin) asin, buy_box_amount, imported_at from app.keepa_market_snapshot
                           where asin = any(%s) and market = any(%s) and buy_box_amount > 0
                           order by asin, imported_at desc""", (asins, list(UK_MARKETS)))
    return [{"asin": r["asin"], "price_inc_vat": float(r["buy_box_amount"]), "observed": r["imported_at"],
             "source": "keepa:app.keepa_market_snapshot UK buy_box_amount (imported_at)"} for r in rows]


# ------------------------------------------------------------------------------------------------------ FX
def fx_from_moq_sheet() -> float | None:
    """MOQ.gs's own EUR->GBP: DHL Settings!moqFxEurToGbp (GOOGLEFINANCE) in the IT Sales Lead Tracker.
    Sheets credentials load from .env.local the way moq_sync does."""
    sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision"))
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import google_sheets_io as sheets  # noqa: PLC0415
    import moq_sync  # noqa: PLC0415

    moq_sync.moq_load_env()
    sheet_id = re.search(r"SHEET_A_ID:\s*'([^']+)'", VAT_LINK_GS.read_text(encoding="utf-8")).group(1)
    service, _sid, errors = sheets.build_sheets_service("input", sheet_id)
    if not service:
        raise LookupError(f"no sheets service ({len(errors)} missing settings)")
    grid = service.spreadsheets().values().get(spreadsheetId=sheet_id, range="'DHL Settings'!A1:B300",
                                               valueRenderOption="UNFORMATTED_VALUE").execute().get("values", [])
    rate = next((to_float(r[1]) for r in grid if len(r) > 1 and str(r[0]).strip() == "moqFxEurToGbp"), None)
    if not (rate and 0.5 < rate < 1.5):
        raise LookupError("moqFxEurToGbp missing or out of range")
    return rate


def fx_from_ecb() -> tuple[float, str] | None:
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    import fetch_ecb_fx_rates as ecb  # noqa: PLC0415

    as_of, rates = ecb.parse_ecb_eur_rates(ecb.fetch_ecb_xml())
    return (rates[SOURCE_CURRENCY], as_of) if rates.get(SOURCE_CURRENCY) else None


FX_SOURCE_ENV = "PRICING_FX_SOURCE"   # unset / "legacy" (default, today): sheet then ECB; "store": versioned FX store only
FX_STORE_SOURCE = "fx_store:pricing_private.fx_rate_version EUR->GBP"


def fx_from_store() -> dict:
    """The current, fresh EUR->GBP version of the FX store (migration 20261213_0140); FXStoreError otherwise."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.pricing import fx_store  # noqa: PLC0415
    return fx_store.store_rate()


def _fx_store_rate(store: Callable[[], dict]) -> dict:
    """Store mode: the store or nothing (fail closed, never the sheet or ECB). Fixed codes only in the note."""
    try:
        got = store()
    except Exception as exc:  # noqa: BLE001 - FXStoreError carries a fixed code; anything else is 'unavailable'
        code = str(exc) if str(exc).startswith(("fx_store_", "gp_store_")) else "fx_store_unavailable"
        return {"rate": None, "source": None, "observed_utc": None, "notes": [f"FX store: {code}"]}
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.pricing import fx_store  # noqa: PLC0415
    return {"rate": float(got["rate"]), "source": FX_STORE_SOURCE, "observed_utc": iso(got["as_of"]), "notes": [],
            "store_version": got["version"], "valid_until": iso(fx_store.deadline(got))}


def resolve_fx(override: float | None, now: datetime, problems: list[str],
               sheet: Callable[[], float | None] = fx_from_moq_sheet,
               ecb: Callable[[], tuple[float, str] | None] = fx_from_ecb,
               store: Callable[[], dict] = fx_from_store) -> dict:
    """GBP per EUR: override, else (PRICING_FX_SOURCE unset / legacy) the founder FX sheet, else ECB; or
    (PRICING_FX_SOURCE=store) the versioned FX store only. A fallback is noted on the rate, not raised as a
    product problem; no rate at all leaves EUR offers unpriced (their own problem)."""
    require_live('fx_resolver_forbidden')
    if override:
        return {"rate": override, "source": "override", "observed_utc": iso(now), "notes": []}
    mode = (os.environ.get(FX_SOURCE_ENV) or "legacy").strip().lower()
    if mode == "store":
        return _fx_store_rate(store)
    if mode != "legacy":
        return {"rate": None, "source": None, "observed_utc": None, "notes": ["FX source invalid"]}
    return legacy_fx(now, sheet, ecb)


def legacy_fx(now: datetime, sheet: Callable[[], float | None] = fx_from_moq_sheet,
              ecb: Callable[[], tuple[float, str] | None] = fx_from_ecb) -> dict:
    """Today's chain (PRICING_FX_SOURCE unset / legacy): the founder FX sheet, else ECB. Also the compare's legacy side."""
    notes: list[str] = []
    try:
        rate = sheet()
        if rate:
            return {"rate": rate, "source": "MOQ DHL Settings moqFxEurToGbp (GOOGLEFINANCE EURGBP)",
                    "observed_utc": iso(now), "notes": notes}
    except Exception as exc:  # noqa: BLE001
        notes.append(f"MOQ FX cell unreadable: {type(exc).__name__}")
    try:
        got = ecb()
        if got:
            return {"rate": got[0], "source": "ECB eurofxref-daily EUR->GBP", "observed_utc": got[1], "notes": notes}
    except Exception as exc:  # noqa: BLE001
        notes.append(f"ECB FX unavailable: {type(exc).__name__}")
    return {"rate": None, "source": None, "observed_utc": None, "notes": notes}


# ------------------------------------------------------------------------------------------------- assembly
def _safe(step: Callable[[], Any], label: str, conn: Any, problems: list[str], default: Any) -> Any:
    try:
        return step()
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        problems.append(f"{label} query failed: {type(exc).__name__}")
        return default


OFFER_SOURCE_ENV = "SET_PRICES_OFFER_SOURCE"   # "api" (default, founder 2026-11-12) or "fms" (rollback only)


IDENTITY_GUARD_ENV = "ENVISION_IDENTITY_GUARD"


def identity_guard_mode() -> str:
    """report (default): record would-be drops only; enforce: drop and hold; off: skip the check."""
    mode = os.environ.get(IDENTITY_GUARD_ENV, "").strip().lower()
    return mode if mode in ("enforce", "off") else "report"


def offer_source() -> str:
    return "fms" if os.environ.get(OFFER_SOURCE_ENV, "").strip().lower() == "fms" else "api"


def fetch_fms_part_numbers(conn: Any, keys: list[str]) -> dict[str, list[tuple[str, str]]]:
    """{gtin14: [(part number, brand)]} from FMS product records with the barcode. An "mpn" that is only digits is a barcode
    echo; a record without a brand is skipped (the ITScope fallback needs the manufacturer to match, Codex PR 247 P1-03)."""
    rows = _rows(conn, "select ean, mpn, brand from public.fms_products where ean ~ %s and mpn is not null", (_ean_regex(keys),))
    out: dict[str, list[tuple[str, str]]] = {k: [] for k in keys}
    for r in rows:
        mpn, brand = str(r["mpn"] or "").strip(), str(r.get("brand") or "").strip()
        if mpn and not mpn.isdigit() and brand and brand.lower() not in ("unknown", "n/a", "none"):
            for key in set(code_tokens(r["ean"])) & set(keys):
                out[key].append((mpn, brand))
    return out


def identity_parts(scraper: Any, keys: list[str], asins: dict[str, list[dict]], problems: list[str]) -> dict[str, list[tuple[str, str]]]:
    """{gtin14: [(part number, brand)]} recorded for each key: FMS product records with the barcode, and an identity source's MPN with
    each brand FMS records for it. Used for ITScope's part-number fallback and for the supplier identity guard."""
    fms_parts = _safe(lambda: fetch_fms_part_numbers(scraper, keys), "FMS part numbers", scraper, problems, {}) if scraper is not None else {}
    parts: dict[str, list[tuple[str, str]]] = {}
    for k in keys:
        brands = list(dict.fromkeys(b for _p, b in fms_parts.get(k, [])))
        identity = [(c["mpn"], b) for c in asins.get(k, []) if c.get("mpn") for b in brands]
        parts[k] = list(dict.fromkeys(identity + fms_parts.get(k, [])))
    return parts


def fetch_offers_from_apis(scraper: Any, keys: list[str], asins: dict[str, list[dict]], problems: list[str],
                           upi: dict[str, dict] | None = None, parts: dict[str, list[tuple[str, str]]] | None = None) -> tuple[dict, dict]:
    """Supplier offers from the ITScope API and the Qogita API (supplier_api_offers). An ITScope failure stops the run
    (SystemExit): without it every product would look supplier-less and a check would hold, i.e. clear, every price.
    Part numbers for ITScope's part-number fallback come from FMS product records with their brand; an identity candidate's
    part number is used only with a brand FMS records for the same barcode."""
    import supplier_api_offers as apis  # noqa: PLC0415

    if parts is None:
        parts = identity_parts(scraper, keys, asins, problems)
    fx = resolve_fx(None, datetime.now(timezone.utc), problems)
    try:
        alternates = None if upi is None else {k: list((upi.get(k) or {}).get("gtins") or []) for k in keys}   # UPI M11
        return apis.fetch_api_offers(keys, parts, scraper, _rows, fx.get("rate"), alternates=alternates)
    except Exception as exc:  # noqa: BLE001 - type only, never the message (it can carry a URL)
        raise SystemExit(f"refused: ITScope/Qogita API offers unavailable ({type(exc).__name__}); nothing priced or held") from None


def upi_identities(keys: list[str], problems: list[str],
                   fetch: Callable[[list[str]], dict[str, dict]] | None = None) -> dict[str, dict]:
    """{gtin14: {product_key, upi_status, asins, gtins}} for the batch (UPI migration M11). The UPI being unreachable stops the run
    (SystemExit), as an ITScope failure does: without identity every product would lose its ASIN, hold, and a check would clear
    every price. It never falls back to the EAN-to-ASIN tables."""
    try:
        return (fetch or upi_keys.fetch_source_identities)(keys)
    except Exception as exc:  # noqa: BLE001 - class only (a driver message can carry the DSN)
        raise SystemExit(f"refused: UPI identity unavailable ({type(exc).__name__}); nothing priced or held") from None


def gather(keys: list[str], problems: list[str], *, read_only=False, snapshot=None) -> dict:
    """Every read for the batch. Offers come from the ITScope and Qogita APIs (offer_source() == "api"), or from FMS when
    SET_PRICES_OFFER_SOURCE=fms. A store that cannot be read leaves its part empty; the API offers cannot (see above)."""
    if read_only or _READ_ONLY.get():
        if not isinstance(snapshot, dict):
            raise ReadOnlyViolation('source_snapshot_missing')
        from copy import deepcopy
        return deepcopy(snapshot)
    get_factor("real_price_factor_eu")
    data: dict = {"offers": {}, "run": {}, "asins": {k: [] for k in keys}, "amazon": []}
    scraper_asins: dict = {}
    with connect("FMS_DATABASE_URL", problems) as scraper, connect("CRM_ADMIN_DATABASE_URL", problems) as crm:
        if scraper is not None:
            if offer_source() == "fms":
                data["offers"], data["run"] = _safe(lambda: fetch_fms_offers(scraper, keys), "FMS offers", scraper, problems, ({}, {}))
            if not upi_keys.enabled():
                scraper_asins = _safe(lambda: fetch_scraper_asins(scraper, keys), "Scraper ASIN", scraper, problems, {})
        if upi_keys.enabled():
            # UPI migration M11 (contract 3.1): the product and its UK ASINs come from the UPI, not from EAN-to-ASIN tables
            data["upi"] = upi_identities(keys, problems)
            # Source reads cannot file identity proposals. Unresolved identities
            # remain unresolved for the separately authorized registration lane.
            data["upi_proposals"] = {"filed": 0}
            for k in keys:
                data["asins"][k] = [{"asin": a, "source": "upi:v_product_identifier", "mpn": None}
                                    for a in (data["upi"].get(k) or {}).get("asins", [])]
        else:
            master = _safe(lambda: fetch_master_asins(crm, keys), "master_product", crm, problems, {}) if crm is not None else {}
            for k in keys:
                data["asins"][k] = master.get(k, []) + scraper_asins.get(k, [])
        parts = identity_parts(scraper, keys, data["asins"], problems)
        if offer_source() == "api":
            data["offers"], data["run"] = fetch_offers_from_apis(scraper, keys, data["asins"], problems, data.get("upi"), parts)
        # supplier identity guard (controller 2026-12-02): an offer for another product than the key is dropped, on the API path and the FMS
        # rollback path alike; a key left with no offer is held as supplier_identity_conflict (build_product). IDENTITY_GUARD_ENV: "report"
        # (default) only RECORDS what it would drop, in data["run"]["identity_guard"], and changes no offer and no verdict; "enforce" drops and
        # holds; "off" does nothing. Enforcing waits for the founder-side review of real conflicts (the cached dry run had false positives
        # from corrupt FMS part data).
        run_identity_guard(data, parts, identity_guard_mode())
        asins = sorted({c["asin"] for cands in data["asins"].values() for c in cands})
        if asins and scraper is not None:
            data["amazon"] += _safe(lambda: fetch_scraper_amazon(scraper, asins), "Scraper Keepa", scraper, problems, [])
        if asins and crm is not None:
            data["amazon"] += _safe(lambda: fetch_crm_amazon(crm, asins), "CRM Keepa snapshot", crm, problems, [])
    return data


def run_identity_guard(data: dict, parts: dict[str, list[tuple[str, str]]], mode: str) -> None:
    """Apply (enforce), only record (report) or skip (off) the supplier identity guard on data["offers"]; see IDENTITY_GUARD_ENV."""
    if mode == "off":
        return
    found = apis_guard(data["offers"] if mode == "enforce" else {k: list(v) for k, v in data["offers"].items()}, parts)
    data["identity_conflicts"] = found if mode == "enforce" else {}
    report = {"mode": mode, "checked": len(data["offers"]), "conflicts": [
        {"key": k, "dropped": v["dropped"], "kept": v["kept"], "why": v["why"][:160]} for k, v in sorted(found.items())][:60]}
    data.setdefault("run", {})["identity_guard"] = report
    import supplier_api_offers as apis  # noqa: PLC0415

    apis.LAST_RUN["identity_guard"] = report   # the hourly receipt copies LAST_RUN ("itscope"), so every run's would-be drops are on disk


def apis_guard(offers: dict[str, list[dict]], parts: dict[str, list[tuple[str, str]]]) -> dict[str, dict[str, Any]]:
    import supplier_api_offers as apis  # noqa: PLC0415

    return apis.apply_identity_guard(offers, parts)


def build_product(ean13: str, data: dict, fx: dict, now: datetime, *, pricing_settings=None) -> dict:
    key = gtin14(ean13)
    offers = data["offers"].get(key, [])
    ranked = rank_offers(offers)
    offer = ranked[0] if ranked else None
    supplier, problems = supplier_block(offer, fx, now, data["run"], pricing_settings=pricing_settings)
    candidates = data["asins"].get(key, [])
    # The store SKU is the manufacturer part number: an identity source's MPN first (FMS feeds often put
    # their own article number in mpn), a bare-digit "MPN" is a barcode echo and is skipped.
    part_numbers = [c.get("mpn") for c in candidates] + [(offer or {}).get("mpn")]
    sku = next((str(m).strip() for m in part_numbers if m and not str(m).strip().isdigit()), None)
    asin, asin_notes = choose_asin(candidates, sku)
    by_asin = [o for o in data["amazon"] if o["asin"] == asin]
    if not by_asin:          # the chosen ASIN has no UK price: use another candidate's, and say so
        by_asin = [o for o in data["amazon"] if o["asin"] in {c["asin"] for c in candidates}]
    market_price, price_problems = amazon_block(freshest(by_asin), now,
                                         pricing_settings=pricing_settings)
    if market_price and market_price.get("asin") != asin:
        asin_notes.append(f"Source price taken from candidate ASIN {market_price['asin']}")
    upi = (data.get("upi") or {}).get(key) if "upi" in data else None
    upi_part = {} if upi is None else {"product_key": upi.get("product_key"), "upi_status": upi.get("upi_status")}
    no_asin = ([] if asin else ["no ASIN for EAN"]) if upi is None else ([] if asin else [upi_no_asin(upi)])
    # Preserve the source snapshot; a missing observation is not fetch time.
    identity = {'product_key':(upi or {}).get('product_key'), 'status':(upi or {}).get('upi_status'),
                'upi_keys':{target:upi[source] for source,target in (('gtins','gtin_keys'),('listing_keys','listing_keys'))
                            if upi is not None and source in upi},
                'upi_as_of':(upi or {}).get('observed_at')}
    return upi_part | {'identity':identity, 'route':(offer or {}).get('route'),
            **{k:(offer or {})[k] for k in ('channel','channel_fee_inputs','duty_charge','freight_ranges','pooled_quantities','source_receipt_ids','input_metadata') if k in (offer or {})},
            "ean13": ean13, "sku": sku,
            "sku_source": None if not sku else ("fms offer mpn" if all(c.get("mpn") != sku for c in candidates) else "identity mpn"),
            "asin": asin, "asin_source": next((c["source"] for c in candidates if c["asin"] == asin), None),
            "asin_candidates": sorted({c["asin"] for c in candidates}), "asin_notes": asin_notes,
            "supplier": supplier, "offers": [supplier_block(o, fx, now, data["run"], pricing_settings=pricing_settings)[0] for o in ranked],
            "offers_considered": len(offers), SOURCE_PRICE_FIELD: market_price,
            "problems": problems + no_asin + price_problems + identity_problem(data, key)}


def identity_problem(data: dict, key: str) -> list[str]:
    """['supplier_identity_conflict: ...'] when every supplier offer of the key contradicted its recorded identity; a real hold, never transient."""
    found = (data.get("identity_conflicts") or {}).get(key)
    return [f"supplier_identity_conflict: {found['why']}"] if found and not found.get("kept") else []


def upi_no_asin(upi: dict) -> str:
    """Why a product has no ASIN under UPI identity (M11): its EAN did not resolve, or the UPI holds no UK ASIN for it."""
    if upi.get("upi_status") != "RESOLVED":
        return f"UPI: EAN not resolved ({upi.get('upi_status')})"
    return "UPI: no UK ASIN for product"


def _older_than(p: dict, max_age_h: float | None) -> bool:
    """Strategy pricing freshness (concept 8.2, G15): an Amazon price older than max_age_h hours, or of unknown age, is due."""
    if max_age_h is None:
        return False
    age = (p.get("amazon") or {}).get("age_days")
    return age is None or float(age) * 24 > max_age_h


def refresh_targets(products: list[dict], every: bool = False, max_age_h: float | None = None) -> list[dict]:
    """Stale or missing Amazon prices: no price first, then the oldest. every=True (the hourly run, founder 2026-11-14: "amazon
    reference prices ... updated hourly") targets every product with an EAN, fresh or not, in the same order. max_age_h (strategy
    bands only) also targets prices older than that many hours; None keeps the general 7-day rule unchanged."""
    due = [p for p in products if p.get("ean13") and (every or any(x in (STALE_AMAZON, NO_AMAZON) for x in p["problems"])
                                                      or _older_than(p, max_age_h))]
    return sorted(due, key=lambda p: (p.get("amazon") is not None, -((p.get("amazon") or {}).get("age_days") or 0)))


def refresh_note(products: list[dict]) -> None:
    """Without --refresh-amazon: say which products a live refresh would touch."""
    for p in refresh_targets(products):
        p.setdefault("amazon_refresh", {"needed": True, "requested": False, "executed": False,
                                        "asins": p.get("asin_candidates") or []})


def _split_eans(eans: Iterable[Any]) -> tuple[list[str], list[str]]:
    good: list[str] = []
    bad: list[str] = []
    for raw in eans:
        e = normalise_ean(raw)
        if e:
            good.append(e)
        else:
            bad.append(str(raw))
    return list(dict.fromkeys(good)), bad


def _live_refresher(products: list[dict], every: bool = False, cap: float | None = None) -> dict:
    require_live('keepa_refresh_forbidden')
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import set_prices_keepa  # noqa: PLC0415 - imported lazily: it imports this module

    if cap is None:
        return set_prices_keepa.refresh_amazon_prices(products, every=every)
    return set_prices_keepa.refresh_amazon_prices(products, every=every, cap=cap)


def acquire_pricing_snapshot(eans, pricing_settings, *, now=None, receipts=None):
    """DB-only acquisition outside the snapshot evaluator's capability scope.

    Reuse the authoritative persisted FMS offers, UPI resolver and Keepa readers.
    No API offers, FX resolver, feed, store, proposal or quote client is called.
    Source-owned route and metadata stay absent until their producers supply them.
    A later managed retry re-reads landed Keepa evidence rather than fetching it.
    """
    require_live('database_connect_forbidden')
    now = now or datetime.now(timezone.utc)
    wanted, bad = _split_eans(eans)
    if bad or not wanted:
        raise ReadOnlyViolation('source_identity_invalid')
    keys = [gtin14(e) for e in wanted]
    problems = []
    data = {'offers':{}, 'run':{}, 'asins':{}, 'amazon':[]}
    data['upi'] = upi_identities(keys, problems, fetch=upi_keys.fetch_pricing_identities)
    data['asins'] = {key:[{'asin':a, 'source':'upi:v_product_identifier', 'mpn':None}
                         for a in (data['upi'].get(key) or {}).get('asins', [])] for key in keys}
    with connect('FMS_DATABASE_URL', problems, env_only=True) as conn:
        if conn is None:
            raise ReadOnlyViolation('source_database_unavailable')
        data['offers'], data['run'] = fetch_fms_offers(conn, keys)
        asins = sorted({c['asin'] for candidates in data['asins'].values() for c in candidates})
        if asins:
            data['amazon'] = fetch_scraper_amazon(conn, asins)
    # Canonical H02/H01 evidence is verified by the private TS DB reader before
    # this IPC boundary. Never invent receipt IDs for raw history/dynamic rows.
    canonical_amazon = []
    if receipts is not None:
        for offers in data['offers'].values():
            for offer in offers:
                for field in ('provenance', 'stock_provenance', 'pack_provenance'):
                    offer.pop(field, None)
    for receipt in receipts or []:
        envelope = receipt['envelope']
        body, scope = envelope['body'], envelope['canonical_components']
        if envelope['hop_id'] == 'H02' and envelope['entity_id'] == 'keepa_observation':
            amount = (body.get('normalized') or {}).get('current_major')
            observed = parse_time(scope.get('observed_at'))
            source = dict((body.get('input_metadata') or {}).get('amazon_inc') or {})
            # Bind canonical identity/time; never manufacture confidence, version,
            # currency, unit or value type for a receipt missing source metadata.
            source.update(observed_at=scope.get('observed_at'), source_receipt_id=receipt['id'])
            if amount is not None and observed is not None:
                # Only the canonical receipt can supply the consumed Keepa fact.
                canonical_amazon.append(dict(asin=scope['asin'], price_inc_vat=amount, observed=observed,
                                              source='H02/keepa_observation', provenance=source))
        elif envelope['hop_id'] == 'H01' and envelope['entity_id'] == 'offer_supplier_price':
            for key, offers in data['offers'].items():
                for offer in offers:
                    try:
                        price_matches = Decimal(str(offer.get('price'))) == Decimal(str(body.get('price')))
                    except InvalidOperation:
                        price_matches = False
                    if (str((data['upi'].get(key) or {}).get('product_key')) != str(body.get('product_key'))
                            or not offer.get('supplier_code') or offer['supplier_code'] != scope.get('supplier_id')
                            or not offer.get('offer_key') or offer['offer_key'] != scope.get('supplier_sku')
                            or parse_time(offer.get('updated')) is None
                            or parse_time(offer.get('updated')) != parse_time(body.get('observed_at'))
                            or not price_matches or offer.get('currency') != body.get('currency')
                            or offer.get('stock') != body.get('stock') or offer.get('unit') != body.get('pack')):
                        continue
                    metadata = body.get('input_metadata') or {}
                    source = dict(metadata.get('supplier_price') or {})
                    source['source_receipt_id'] = receipt['id']
                    offer['provenance'] = source
                    for role in ('stock', 'pack'):
                        proof = dict(metadata.get(role) or {})
                        proof['source_receipt_id'] = receipt['id']
                        offer[role + '_provenance'] = proof
    if receipts is not None:
        data['amazon'] = canonical_amazon
    # No live FX resolution: the selected source must already carry its evidence.
    products = [build_product(e, data, {}, now, pricing_settings=pricing_settings) for e in wanted]
    return {'products':products}


def load_inputs(eans: list[str], feed: Path | None = None, refresh_amazon: bool = False, *,
                fx_override: float | None = None, now: datetime | None = None,
                gatherer: Callable[[list[str], list[str]], dict] = gather,
                fx_resolver: Callable[..., dict] = resolve_fx,
                refresher: Callable[..., dict] = _live_refresher,
                refresh_receipt: dict | None = None, refresh_all: bool = False,
                refresh_cap: float | None = None, pricing_settings=None, read_only=False, snapshot=None) -> list[dict]:
    """One dict per product (spec "Module split"). Never raises for one product. With refresh_amazon,
    stale/missing Amazon prices are fetched live (set_prices_keepa.refresh_amazon_prices); its receipt fills
    refresh_receipt. refresh_all also refreshes fresh prices (the hourly run), refresh_cap replaces the run token cap."""
    if read_only or _READ_ONLY.get():
        # Snapshot acquisition is a separate authorized lane. No live resolver,
        # refresher, database, identity registration or feed adapter is reachable.
        if refresh_amazon:
            raise ReadOnlyViolation('keepa_refresh_forbidden')
        data = gather(eans, [], read_only=True, snapshot=snapshot)
        if not isinstance(data.get('products'), list):
            raise ReadOnlyViolation('source_snapshot_missing')
        return data['products']
    get_factor("real_price_factor_eu")
    now = now or datetime.now(timezone.utc)
    batch: list[str] = []
    feed_rows: dict[str, dict] = {}
    feed_time = now
    # Founder 2026-11-12: "ignore the Founder spreadsheet completely" / all prices and stock from ITScope or Qogita. In API mode a
    # spreadsheet (--feed or the persisted active feed) never overrides supplier cost, stock or the Amazon price (Codex PR 247 P1-02).
    if feed and offer_source() == "fms":
        try:
            feed_rows, feed_problems, feed_time = read_feed(Path(feed))
            batch += feed_problems
        except Exception as exc:  # noqa: BLE001
            batch.append(f"feed unreadable: {type(exc).__name__}")
    wanted, bad = _split_eans(eans)
    try:
        data = gatherer([gtin14(e) for e in wanted], batch) if wanted else EMPTY_DATA
    except Exception as exc:  # noqa: BLE001
        batch.append(f"source gather failed: {type(exc).__name__}")
        data = EMPTY_DATA
    fx = fx_resolver(fx_override, now, batch)
    out: list[dict] = []
    for e in wanted:
        try:
            product = apply_feed(build_product(e, data, fx, now, **({'pricing_settings':pricing_settings} if pricing_settings is not None else {})), feed_rows.get(e), fx_override, feed_time, now)
            product["feed_vs_db"] = compare_with_feed(product, feed_rows.get(e))
        except Exception as exc:  # noqa: BLE001
            product = {"ean13": e, "sku": None, "asin": None, "supplier": None, "amazon": None,
                       "problems": [f"source error: {type(exc).__name__}"]}
        product["problems"] = list(dict.fromkeys(product["problems"] + batch))
        out.append(product)
    out += [{"ean13": None, "input": b, "sku": None, "asin": None, "supplier": None, "amazon": None,
             "problems": ["not an EAN", *batch]} for b in bad]
    if refresh_amazon:
        try:
            if refresh_all or refresh_cap is not None:
                got = refresher(out, every=refresh_all, cap=refresh_cap)
            else:
                got = refresher(out)
        except Exception as exc:  # noqa: BLE001
            got = {"error": type(exc).__name__}
        if refresh_receipt is not None:
            refresh_receipt.update(got)
    for product in out:
        block = product.get(SOURCE_PRICE_FIELD)
        if isinstance(block, dict):
            metadata = block.get('input_metadata') or {}
            source = block.get('source_provenance') or metadata.get('amazon_inc', metadata)
            block['input_metadata'] = {'amazon_inc': input_metadata(block.get('price_inc_vat'), source,
                pricing_settings, now=now, role='amazon_inc')}
    refresh_note(out)
    return out


# ------------------------------------------------------------------------------------------------------ CLI
def default_eans(feed: Path | None) -> list[str]:
    if PRODUCTS_JSON.exists():
        try:
            listed = json.loads(PRODUCTS_JSON.read_text(encoding="utf-8"))
            items = listed.get("products", []) if isinstance(listed, dict) else listed
            return [str(x.get("ean") or x.get("ean13") if isinstance(x, dict) else x) for x in items]
        except (ValueError, AttributeError):
            pass
    if feed:
        try:
            return list(read_feed(feed)[0])
        except Exception:  # noqa: BLE001
            pass
    return list(BESTSELLER_EANS)


def main(argv: list[str] | None = None) -> int:
    try:
        get_factor("real_price_factor_eu")
    except PrivateFactorsError as exc:
        print(json.dumps({"step": "set_prices_sources", "error": str(exc)}))
        return 2
    ap = argparse.ArgumentParser(description="Set Prices inputs (read-only): FMS supplier offer + Keepa UK Amazon price.")
    ap.add_argument("--ean", nargs="+", action="extend", default=[], help="EAN(s); default products.json, else the 16")
    ap.add_argument("--feed", type=Path, help="optional override xlsx (Bestseller B2B format)")
    ap.add_argument("--refresh-amazon", action="store_true", help="fetch stale/missing UK prices live via keepa_system (shared lease, <=40 tokens)")
    ap.add_argument("--fx", type=float, help="GBP per EUR override")
    ap.add_argument("--json", action="store_true", help="full JSON output file (always written)")
    args = ap.parse_args(argv)
    refresh: dict = {}
    products = load_inputs(args.ean or default_eans(args.feed), args.feed, args.refresh_amazon, fx_override=args.fx,
                           refresh_receipt=refresh)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    moment = datetime.now(timezone.utc)
    path = REPORT_DIR / f"sources_{moment.strftime('%Y%m%dT%H%M%SZ')}.json"
    path.write_text(json.dumps({"generated_utc": iso(moment), "feed": str(args.feed) if args.feed else None,
                                "refresh_amazon": args.refresh_amazon, "refresh_receipt": refresh, "products": products},
                               indent=1, default=str), encoding="utf-8")
    fresh = sum(1 for p in products if p.get("amazon") and STALE_AMAZON not in p["problems"])
    print(f"SET_PRICES_SOURCES products={len(products)} supplier={sum(1 for p in products if p.get('supplier'))} "
          f"asin={sum(1 for p in products if p.get('asin'))} amazon={sum(1 for p in products if p.get('amazon'))} "
          f"amazon_fresh={fresh} with_problems={sum(1 for p in products if p['problems'])} "
          + (f"keepa_refreshed={refresh.get('refreshed')} keepa_tokens={refresh.get('tokens_spent')} "
             f"lease={refresh.get('lease')} " if args.refresh_amazon else "") +
          f"out={path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
