"""The UPI's identity (brand key + part numbers) for GTINs - read-only (2026-11-30, controller: Icecat OR the UPI).

The UPI keeps part numbers as 'brandkey-mpnkey' under identifier kind 'mpn'. A GTIN gives an identity only when it resolves
to exactly one product whose MPN identifiers name exactly one brand; anything else gives none (nothing to compare).
Used by page_gate.py --upi and by the wave converter (its CLI writes the file rainforest_to_research.py reads).

    python -X utf8 gate_upi_identity.py --eans-json <wave json | batch.json | list> --out <file>

Reads run in one READ ONLY transaction. file_disputes() files the page gate's UPI/Icecat disagreements through
upi.file_register_proposal as the runtime login (M10a); it writes nothing else. DSNs come from the project env file
(resolve_keepa_identity) and are never printed; errors carry the exception type only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[3]


def identities(cur: Any, gtins: Iterable[str],
               brands_by_gtin: dict[str, list[str]] | None = None) -> dict[str, dict[str, Any]]:
    """{gtin without leading zeros: {brand, mpns, source: 'UPI', product_key, canon}} using an open cursor, in set queries.

    brands_by_gtin (M10c, optional): {gtin without leading zeros: [brand strings to judge, e.g. the page and Icecat
    brands]}. When given, each identity also carries the UPI's own answers from upi.canonical_brand(brand, product_key):
    canonical = {brand string as given: canonical code or None} and canonical_self = the canonical code of the product's
    own brand code (None = unknown or ambiguous). brand_identity.upi_brand_verdict() judges by those first.

    canon (PR 513 brand-alias contract) carries what brand_identity.upi_canonical() needs to reproduce
    upi.canonical_brand(brand, product_key) offline: the product's canonical brands from upi.v_product_brand ('' = unknown),
    its product-scoped aliases (alias -> canonical, '' = unknown or ambiguous) and the global aliases. A product with no
    upi.v_product_brand row gets no canon (the gate then falls back to its local lists).

    Each code is resolved as stored: upi.resolve_product pads and checks it itself (C2), while a 12-digit UPC with its
    leading zero stripped is 11 digits and INVALID (UPI lead, 2026-11-30). Only the result is keyed without zeros."""
    raw: dict[str, str] = {}
    for x in gtins:
        s = str(x or "").strip()
        if s.strip("0"):
            raw.setdefault(s, s.lstrip("0"))
    gs = sorted(raw)
    if not gs:
        return {}
    cur.execute("select g, r.product_key, r.status from unnest(%s::text[]) g cross join lateral upi.resolve_product('gtin', g) r",
                (gs,))
    keyed: dict[str, Any] = {}
    for g, k, st in cur.fetchall():
        if st == "RESOLVED":
            keyed.setdefault(raw[g], k)
    keys = sorted(set(keyed.values()))
    cur.execute("select product_key, value from upi.v_product_identifier where kind = 'mpn' and product_key = any(%s)", (keys,))
    vals: dict[Any, list[str]] = {}
    for k, v in cur.fetchall():
        if v and "-" in v:
            vals.setdefault(k, []).append(v)
    cur.execute("select product_key, coalesce(canonical_brand, '') from upi.v_product_brand where product_key = any(%s)", (keys,))
    product: dict[Any, set[str]] = {}
    for k, c in cur.fetchall():
        product.setdefault(k, set()).add(c)
    cur.execute("select upi.active_product_key(product_key), alias_code, coalesce(canonical_code, '') from upi.brand_alias "
                "where upper_inf(recorded) and product_key is not null and upi.active_product_key(product_key) = any(%s)", (keys,))
    scoped: dict[Any, dict[str, set[str]]] = {}
    for k, a, c in cur.fetchall():
        scoped.setdefault(k, {}).setdefault(a, set()).add(c)
    cur.execute("select alias_code, canonical_code from upi.brand_alias where upper_inf(recorded) and product_key is null "
                "and canonical_code is not null")
    global_aliases = dict(cur.fetchall())
    out: dict[str, dict[str, Any]] = {}
    for g, k in keyed.items():
        vs = vals.get(k, [])
        brands = sorted({v.split("-", 1)[0] for v in vs})
        if len(brands) != 1 or not brands[0]:
            continue
        ident: dict[str, Any] = {"brand": brands[0], "mpns": sorted({v.split("-", 1)[1] for v in vs}), "source": "UPI",
                                 "product_key": k}
        if product.get(k):
            ident["canon"] = {"product": sorted(product[k]),
                              "product_aliases": {a: (next(iter(c)) if len(c) == 1 else "")
                                                  for a, c in sorted(scoped.get(k, {}).items())},
                              "global_aliases": global_aliases}
        out[g] = ident
    if brands_by_gtin is not None:
        _canonical_brands(cur, out, brands_by_gtin)
    return out


def _canonical_brands(cur: Any, out: dict[str, dict[str, Any]], brands_by_gtin: dict[str, list[str]]) -> None:
    """Ask upi.canonical_brand(brand, product_key) for each given brand and each product's own brand code, in one set query
    on the same (read-only) cursor, and store the answers on the identities (canonical, canonical_self)."""
    given: dict[str, set[str]] = {}
    for g, bs in (brands_by_gtin or {}).items():
        gk = str(g or "").strip().lstrip("0")
        if gk in out:
            given.setdefault(gk, set()).update(b for b in (bs or []) if isinstance(b, str) and b.strip())
    pairs = sorted({(b, out[g]["product_key"]) for g, bs in given.items() for b in bs}
                   | {(ident["brand"], ident["product_key"]) for ident in out.values()})
    if not pairs:
        return
    cur.execute("select t.b, t.k, upi.canonical_brand(t.b, t.k) from unnest(%s::text[], %s::bigint[]) as t(b, k)",
                ([b for b, _ in pairs], [k for _, k in pairs]))
    answers = {(b, k): c for b, k, c in cur.fetchall()}
    for g, ident in out.items():
        k = ident["product_key"]
        ident["canonical_self"] = answers.get((ident["brand"], k)) or None
        ident["canonical"] = {b: answers.get((b, k)) or None for b in sorted(given.get(g, set()))}


COMPONENT = "scripts/t2x_envision/page_gate"
# crm_runtime_login: its SET ROLE crm_runtime carries upi_proposer (contract C1d). Never the admin login, which stays read-only.
PROPOSER_ENV = "CRM_DATABASE_URL"


def _upi_scripts() -> None:
    # the repo's scripts/upi, or PAGE_GATE_UPI_DIR for a deployed gate copy outside the repo (like PAGE_GATE_PUBLISH_DIR)
    upi = Path(os.environ.get("PAGE_GATE_UPI_DIR") or ROOT / "scripts" / "upi")
    if not (upi / "producers" / "resolve_keepa_identity.py").exists():
        raise FileNotFoundError(f"UPI scripts not found under {upi} (set PAGE_GATE_UPI_DIR)")
    sys.path[:0] = [str(upi / "producers"), str(upi)]


def file_disputes(items: dict[str, tuple[str, Any, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """File each GTIN's Icecat-vs-UPI disagreement through upi.file_register_proposal (UPI contract section 5, migration step
    M10a), in one transaction as the runtime login. {gtin: (code to file, UPI product_key or None, evidence)} ->
    {gtin: {proposal_id, created}}. One open proposal per identifier: a rerun returns the same proposal with created false. Raises on any error,
    carrying the exception type only (a driver message can hold the DSN); callers fail closed."""
    if not items:
        return {}
    _upi_scripts()
    from resolve_keepa_identity import _env  # noqa: PLC0415 - loads the project env file

    _env()
    dsn = os.environ.get(PROPOSER_ENV, "").replace("postgresql+psycopg://", "postgresql://")
    dsn = dsn.replace("postgresql+psycopg2://", "postgresql://")
    if not dsn:
        raise RuntimeError(f"{PROPOSER_ENV} is not set: no login to file UPI proposals with")
    import psycopg  # noqa: PLC0415

    out: dict[str, dict[str, Any]] = {}
    try:
        with psycopg.connect(dsn, connect_timeout=30) as conn, conn.cursor() as cur:
            cur.execute("set role crm_runtime")
            for g, (code, to_key, evidence) in sorted(items.items()):
                cur.execute("select proposal_id, created from upi.file_register_proposal(%s, 'gtin', %s, null, %s, %s::jsonb)",
                            (COMPONENT, code, to_key, json.dumps(evidence, ensure_ascii=False)))
                pid, created = cur.fetchone()
                out[g] = {"proposal_id": pid, "created": bool(created)}
            conn.commit()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"UPI proposal filing failed: {type(exc).__name__}") from None
    return out


def fetch(gtins: Iterable[str], brands_by_gtin: dict[str, list[str]] | None = None) -> dict[str, dict[str, Any]]:
    """Open a read-only connection and return identities() (with the UPI's canonical brand answers for brands_by_gtin when
    given); raises on any connection or query error (callers fail closed)."""
    _upi_scripts()
    from resolve_keepa_identity import ENV, _env  # noqa: PLC0415

    _env()
    import psycopg  # noqa: PLC0415

    with psycopg.connect(os.environ[ENV], connect_timeout=30) as conn, conn.cursor() as cur:
        cur.execute("set transaction read only")
        result = identities(cur, gtins, brands_by_gtin)
        conn.rollback()
    return result


def _eans(path: Path) -> list[str]:
    d = json.loads(path.read_text(encoding="utf-8"))
    rows = d.get("products") if isinstance(d, dict) else d
    return [r["ean"] if isinstance(r, dict) else str(r) for r in rows or []]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--eans-json", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    eans = _eans(a.eans_json)
    try:
        ids = fetch(eans)
    except Exception as exc:  # noqa: BLE001 - type only, never the DSN
        print(json.dumps({"error": type(exc).__name__}))
        return 2
    a.out.write_text(json.dumps(ids, indent=1), encoding="utf-8")
    print(json.dumps({"eans": len(eans), "upi_identities": len(ids), "out": str(a.out)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
