"""Envision pricing identity through the UPI (migration step M11, 2026-11-30): read-only and dark by default.

Contract: docs/upi-v5/UPI-CONSUMER-CONTRACT.md.
- A listing (store envision-connect.com, listing id = its WooCommerce product id) takes its product_key from
  upi.resolve_store_listing(store, listing_id) (C1e). When the UPI does not hold the listing (UNKNOWN, or C1e not live yet), its
  GTIN is tried through upi.resolve_product('gtin', code). AMBIGUOUS and CONFLICT are never broken by a fallback or a tie-break
  (rule 4.7). Listing state (price, MOQ, stock, hold status, check cadence) stays keyed by store_id; product_key rides along.
- A source product (a GTIN in the pricing scope) takes its product_key from upi.resolve_product('gtin', code). Its UK ASINs and its
  GTINs are read from upi.v_product_identifier. This replaces the EAN-to-ASIN lookups (master_product, the Scraper ASIN table and
  Keepa's code search), as contract section 3.1 asks: resolve first, then send the provider the identifier UPI holds.
- Only RESOLVED carries a key. Every other status is kept as product_key NULL plus the status; there is never a placeholder key.
- GTINs that come back UNKNOWN are filed through upi.file_register_proposal (section 5), only on request.

Dark: nothing here runs until ENVISION_UPI_IDENTITY=1. Access is the CRM consumer path (CRM_DATABASE_URL, the crm_runtime login,
SET ROLE crm_runtime), in a READ ONLY transaction. This module never writes upi.* itself. DSNs are never printed: a failure
carries the exception class only, because a driver message can quote the connection string.
"""
from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FLAG_ENV = "ENVISION_UPI_IDENTITY"
STORE = "envision-connect.com"
ASIN_SCOPE = "UK"            # upi.v_product_identifier scope for amazon.co.uk ASINs (scripts/keepa/upi_identity.scope_market)
COMPONENT = "scripts/t2x_envision/pricing"
RESOLVED = "RESOLVED"
FALLBACK_ON = "UNKNOWN"      # only an unknown listing is tried by its GTIN; AMBIGUOUS/CONFLICT stay unresolved
C1E_LISTING = "upi.resolve_store_listing(text,text)"
UPI_COLUMNS = ("product_key", "upi_status")
STAMP_META = "exsel_universal_id"       # Woo post meta: the product's Universal ID (contract section 6)
GTIN14_META = "envision_gtin14"        # Woo post meta: the stamp fallback, resolved with kind gtin


class UpiUnavailable(RuntimeError):
    """The UPI could not be reached or refused the call; the message carries the exception class only."""


def enabled(env: dict[str, str] | None = None) -> bool:
    """True only when ENVISION_UPI_IDENTITY is 1/true/yes/on. Off by default: the M11 code ships dark."""
    return str((env if env is not None else os.environ).get(FLAG_ENV, "")).strip().lower() in ("1", "true", "yes", "on")


def _row(key: Any, status: Any, source: str) -> dict[str, Any]:
    status = str(status or "UNKNOWN")
    return {"product_key": int(key) if (status == RESOLVED and key is not None) else None, "upi_status": status,
            "upi_source": source}


def _code(value: Any) -> str:
    """The GTIN as stored, trimmed. The resolver pads and checks it itself (contract C2), so no local GTIN rule is applied."""
    text = str(value or "").strip()
    return text if text.strip("0") else ""


# ----------------------------------------------------------------------------------------------- set queries (cursor level)
def c1e_live(cur: Any) -> bool:
    cur.execute("select to_regprocedure(%s) is not null", (C1E_LISTING,))
    return bool(cur.fetchone()[0])


def gtin_keys(cur: Any, codes: Iterable[Any], kind: str = "gtin") -> dict[str, dict[str, Any]]:
    """{code as given: {product_key, upi_status, upi_source}} through upi.resolve_product(kind, code), one set query (kind gtin, or
    universal_id for the store stamp). A code the resolver returns several rows for is AMBIGUOUS; never the first (rule 4.7)."""
    if kind not in ("gtin", "universal_id"):
        raise ValueError(f"kind {kind!r} is not resolved here")
    wanted = sorted({_code(c) for c in codes} - {""})
    if not wanted:
        return {}
    cur.execute("select g, r.product_key, r.status from unnest(%s::text[]) g "
                "left join lateral upi.resolve_product(%s, g) r on true", (wanted, kind))
    seen: dict[str, list[tuple[Any, Any]]] = {}
    for code, key, status in cur.fetchall():
        seen.setdefault(code, []).append((key, status))
    out: dict[str, dict[str, Any]] = {}
    for code in wanted:
        got = seen.get(code) or []
        if not got or got[0][1] is None:
            out[code] = _row(None, "UNKNOWN", kind)
        elif len(got) > 1:
            out[code] = _row(None, "AMBIGUOUS", kind)
        else:
            out[code] = _row(got[0][0], got[0][1], kind)
    return out


def _listing_ids(value: Any) -> tuple[str, str]:
    """(universal_id stamp, GTIN) for one listing: a dict with those keys, or a bare GTIN string."""
    if isinstance(value, dict):
        return _code(value.get("universal_id")), _code(value.get("gtin"))
    return "", _code(value)


def listing_keys(cur: Any, listings: dict[int, Any], store: str = STORE) -> dict[int, dict[str, Any]]:
    """{store_id: {product_key, upi_status, upi_source}} for {store_id: {"universal_id": stamp, "gtin": code}} (or a bare GTIN).

    The order of contract sections 2 and 6: the UPI listing link (C1e, when live), then the store stamp exsel_universal_id
    (kind universal_id), then the GTIN (kind gtin). Each later step runs only for a listing still UNKNOWN. Every listing gets a row."""
    ids = sorted({int(i) for i in listings})
    if not ids:
        return {}
    out: dict[int, dict[str, Any]] = {}
    if c1e_live(cur):
        cur.execute("select l, r.product_key, r.status from unnest(%s::text[]) l "
                    "left join lateral upi.resolve_store_listing(%s, l) r on true", ([str(i) for i in ids], store))
        seen: dict[int, list[tuple[Any, Any]]] = {}
        for lid, key, status in cur.fetchall():
            seen.setdefault(int(lid), []).append((key, status))
        for i in ids:
            got = seen.get(i) or []
            if len(got) > 1:
                out[i] = _row(None, "AMBIGUOUS", "listing")
            elif got and got[0][1] is not None:
                out[i] = _row(got[0][0], got[0][1], "listing")
    for i in ids:
        out.setdefault(i, _row(None, "UNKNOWN", "listing"))
    for position, kind in ((0, "universal_id"), (1, "gtin")):
        tries = {i: _listing_ids(listings.get(i))[position] for i in ids if out[i]["upi_status"] == FALLBACK_ON}
        tries = {i: code for i, code in tries.items() if code}
        if tries:
            by_code = gtin_keys(cur, tries.values(), kind)
            for i, code in tries.items():
                out[i] = dict(by_code.get(code) or _row(None, "UNKNOWN", kind))
    return out


def identifiers(cur: Any, keys: Iterable[int]) -> dict[int, dict[str, list[str]]]:
    """{product_key: {"asins": UK ASINs, "gtins": GTIN-14s}} from upi.v_product_identifier (contract 2 and 3.1)."""
    wanted = sorted({int(k) for k in keys if k is not None})
    if not wanted:
        return {}
    cur.execute("select product_key, kind, value from upi.v_product_identifier "
                "where product_key = any(%s) and (kind = 'gtin' or (kind = 'asin' and scope = %s))", (wanted, ASIN_SCOPE))
    out: dict[int, dict[str, list[str]]] = {k: {"asins": [], "gtins": []} for k in wanted}
    for key, kind, value in cur.fetchall():
        bucket = out.setdefault(int(key), {"asins": [], "gtins": []})["asins" if kind == "asin" else "gtins"]
        if value and str(value) not in bucket:
            bucket.append(str(value))
    for ids in out.values():
        ids["asins"].sort()
        ids["gtins"].sort()
    return out


def source_identities(cur: Any, gtin14s: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """{gtin14 as given: {product_key, upi_status, upi_source, asins, gtins}} for the pricing scope's source products."""
    by_code = gtin_keys(cur, gtin14s)
    ids = identifiers(cur, [r["product_key"] for r in by_code.values() if r["product_key"] is not None])
    return {code: r | (ids.get(r["product_key"]) or {"asins": [], "gtins": []}) for code, r in by_code.items()}


# ----------------------------------------------------------------------------------------------- connection
def _connect() -> Any:
    """The CRM consumer login (CRM_DATABASE_URL), read only. Raises UpiUnavailable with the exception class only."""
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    try:
        import upi_consumer

        return upi_consumer.crm_connect(("CRM_DATABASE_URL",), read_only=True)
    except Exception as exc:  # noqa: BLE001
        raise UpiUnavailable(f"UPI connect failed: {type(exc).__name__}") from None


def run(work: Callable[[Any], Any], connector: Callable[[], Any] = _connect) -> Any:
    """Run work(cursor) in one READ ONLY transaction as crm_runtime; roll back after. Errors carry the class only."""
    try:
        with connector() as conn, conn.cursor() as cur:
            cur.execute("set transaction read only")
            cur.execute("set role crm_runtime")
            result = work(cur)
            conn.rollback()
            return result
    except UpiUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UpiUnavailable(f"UPI read failed: {type(exc).__name__}") from None


def fetch_listing_keys(listings: dict[int, Any], connector: Callable[[], Any] = _connect) -> dict[int, dict[str, Any]]:
    return run(lambda cur: listing_keys(cur, listings), connector) if listings else {}


def fetch_source_identities(gtin14s: Iterable[Any], connector: Callable[[], Any] = _connect) -> dict[str, dict[str, Any]]:
    codes = [c for c in gtin14s if _code(c)]
    return run(lambda cur: source_identities(cur, codes), connector) if codes else {}


def unresolved_listing(store_ids: Iterable[Any], status: str = "UNKNOWN") -> dict[int, dict[str, Any]]:
    """Rows for listings the UPI could not be asked about: product_key NULL with the status, never a placeholder."""
    return {int(i): _row(None, status, "unavailable") for i in store_ids if i}


# ----------------------------------------------------------------------------------------------- proposals
def proposal_items(identities: dict[str, dict[str, Any]], scope_note: str) -> list[tuple[str, str, None, dict[str, Any]]]:
    """(kind, value, scope, evidence) for each source GTIN the resolver returned UNKNOWN for (contract section 5).
    AMBIGUOUS/CONFLICT go to the UPI lead's review through the same path; INVALID is never proposed."""
    return [("gtin", code, None, {"status_seen": r["upi_status"], "component": COMPONENT, "context": scope_note})
            for code, r in sorted(identities.items()) if r.get("upi_status") in ("UNKNOWN", "AMBIGUOUS", "CONFLICT")]


def fetch_pricing_identities(gtin14s, connector=_connect):
    """Resolved identity as of one authoritative read-only database snapshot.

    This dates the resolver snapshot, never an economic source observation.
    """
    codes = sorted({_code(c) for c in gtin14s} - {''})
    def read(cur):
        cur.execute('set transaction isolation level repeatable read')
        cur.execute('select transaction_timestamp()')
        as_of = cur.fetchone()[0]
        result = source_identities(cur, codes)
        return {code:dict(row, observed_at=as_of.isoformat()) for code,row in result.items()}
    return run(read, connector) if codes else {}


def file_proposals(items: list[tuple[str, str, None, dict[str, Any]]], connector: Callable[[], Any] | None = None) -> dict[str, Any]:
    """File register proposals through upi.file_register_proposal (upi_consumer.file_proposals). Never raises."""
    if not items:
        return {"filed": 0}
    sys.path.insert(0, str(ROOT / "scripts" / "cloud"))
    try:
        import upi_consumer

        conn = connector() if connector else upi_consumer.crm_connect(("CRM_DATABASE_URL",), read_only=False)
        with conn:
            batch = upi_consumer.file_proposals(conn, COMPONENT, items)
            conn.commit()
    except Exception as exc:  # noqa: BLE001
        return {"filed": 0, "error": type(exc).__name__}
    return {"filed": batch.filed, "created": batch.created, "skipped": len(batch.skipped)}


# ----------------------------------------------------------------------------------------------- table columns
def columns_present(cur: Any, table: str) -> bool:
    """True when app.<table> carries both UPI columns (the M11 migration has run)."""
    schema, name = table.split(".", 1)
    cur.execute("select count(*) from information_schema.columns where table_schema = %s and table_name = %s "
                "and column_name = any(%s)", (schema, name, list(UPI_COLUMNS)))
    return int(cur.fetchone()[0]) == len(UPI_COLUMNS)


def upi_fields(source: dict[str, Any] | None) -> dict[str, Any]:
    """product_key and upi_status for a table row; NULL key unless RESOLVED."""
    source = source or {}
    status = source.get("upi_status")
    key = source.get("product_key")
    return {"product_key": int(key) if (status == RESOLVED and key is not None) else None, "upi_status": status or None}
