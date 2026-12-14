"""Each store listing's UPI product_key for the page gate - read-only (UPI migration step M10, 2026-11-30).

An Envision product page is a listing: store envision-connect.com, listing id = its WooCommerce product id. Its
product_key comes from upi.resolve_store_listing(store, listing_id) (contract C1e). A listing the UPI does not hold
(UNKNOWN) falls back to the page's GTIN, passed as stored, through upi.resolve_product('gtin', code) (contract
section 2). AMBIGUOUS or CONFLICT is never broken by a fallback or a tie-break (rule 4.7). The gate's listing state
(certificate, verdict log, defects) stays keyed by store_id; product_key rides along, NULL with its status when
unresolved - never a placeholder.

One READ ONLY transaction as the runtime login (CRM_DATABASE_URL, SET ROLE crm_runtime, which holds upi_consumer); the
admin login is not used. DSNs are never printed; errors carry the exception type only.
"""
from __future__ import annotations

import os
from typing import Any

FALLBACK_ON = "UNKNOWN"   # only an unknown listing may be tried by its GTIN; AMBIGUOUS/CONFLICT stay unresolved
# crm_runtime runs under an 8 s statement_timeout and resolve_store_listing costs ~50 ms a listing (measured 2026-11-30:
# 50 in 2.5 s), so 591 listings in one statement were cancelled (QueryCanceled). 100 per statement stays near 5 s.
CHUNK = 100


def _row(key: Any, status: str, source: str) -> dict[str, Any]:
    return {"product_key": key if status == "RESOLVED" else None, "upi_status": status, "upi_source": source}


def _chunks(values: list[str]) -> list[list[str]]:
    return [values[i:i + CHUNK] for i in range(0, len(values), CHUNK)]


def keys(cur: Any, store: str, listings: dict[int, str]) -> dict[int, dict[str, Any]]:
    """{store_id: {product_key, upi_status, upi_source}} for {store_id: GTIN as stored ('' = none)}, in set queries of
    at most CHUNK identifiers each."""
    ids = sorted(listings)
    if not ids:
        return {}
    out: dict[int, dict[str, Any]] = {}
    for part in _chunks([str(i) for i in ids]):
        cur.execute("select l, r.product_key, r.status from unnest(%s::text[]) l "
                    "cross join lateral upi.resolve_store_listing(%s, l) r", (part, store))
        out.update({int(lid): _row(k, st, "listing") for lid, k, st in cur.fetchall()})
    for i in ids:
        out.setdefault(i, _row(None, "UNKNOWN", "listing"))
    tries = {i: str(listings[i] or "").strip() for i in ids
             if out[i]["upi_status"] == FALLBACK_ON and str(listings[i] or "").strip().strip("0")}
    if tries:
        by_code: dict[str, tuple[Any, str]] = {}
        for part in _chunks(sorted(set(tries.values()))):
            cur.execute("select g, r.product_key, r.status from unnest(%s::text[]) g "
                        "cross join lateral upi.resolve_product('gtin', g) r", (part,))
            by_code.update({g: (k, st) for g, k, st in cur.fetchall()})
        for i, code in tries.items():
            k, st = by_code.get(code, (None, "UNKNOWN"))
            out[i] = _row(k, st, "gtin")
    return out


def fetch(store: str, listings: dict[int, str]) -> dict[int, dict[str, Any]]:
    """Open the runtime login read-only and return keys(); raises on any error, type only (callers fail closed)."""
    if not listings:
        return {}
    import gate_upi_identity as upi_identity  # noqa: PLC0415 - the UPI scripts location and the env file loader, shared with the gate

    upi_identity._upi_scripts()
    from resolve_keepa_identity import _env  # noqa: PLC0415 - loads the project env file

    _env()
    dsn = os.environ.get(upi_identity.PROPOSER_ENV, "").replace("postgresql+psycopg://", "postgresql://")
    dsn = dsn.replace("postgresql+psycopg2://", "postgresql://")
    if not dsn:
        raise RuntimeError(f"{upi_identity.PROPOSER_ENV} is not set: no login to resolve listings with")
    import psycopg  # noqa: PLC0415

    try:
        with psycopg.connect(dsn, connect_timeout=30) as conn, conn.cursor() as cur:
            cur.execute("set transaction read only")
            cur.execute("set role crm_runtime")
            result = keys(cur, store, listings)
            conn.rollback()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"UPI listing resolve failed: {type(exc).__name__}") from None
    return result
