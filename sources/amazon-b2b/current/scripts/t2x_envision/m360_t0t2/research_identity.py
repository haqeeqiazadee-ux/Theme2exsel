"""UPI identity for the m360_t0t2 research files (UPI migration step B3, 30 Nov 2026).

Icecat and Rainforest research files are keyed by the UPI product_key: the file is <product_key>.json and its payload carries
"product_key" (the EAN stays in the payload as a content field). A queue row is resolved with ONE rule everywhere in this
folder, so a product gets the same key in every step:

  - a row with an ASIN: upi.resolve_listing(asin, 'GB', [ean, *gtins])  (the funnel's bind rules, CONFLICT detection);
  - otherwise:          upi.resolve_product('gtin', ean, null)          (the resolver pads and checks the GTIN itself).

Only RESOLVED with a UPI (upi.product_upi.upi; never universal_id) is used; the UPI is what joins a product to other systems, the
product_key stays internal to this folder. AMBIGUOUS / CONFLICT / UNKNOWN rows are held (no research file under any key), listed in a hold
file and filed as one contract-section-5 inbox JSON. INVALID rows are held and not proposed. Nothing here writes upi.*,
mints a key or writes an EAN -> product_key index: a reader that starts from an EAN resolves through the UPI again.

The live resolver reads in one READ ONLY transaction with the login of scripts/upi/producers/resolve_keepa_identity.py
(the page_gate/gate_upi_identity.py pattern). DSNs are never printed; errors carry the exception type only. Tests pass a fake
resolver: any callable taking a list of requests and returning one (product_key, status, candidates, upi) per request.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

HERE = Path(__file__).absolute().parent
COMPONENT = "scripts/t2x_envision/m360_t0t2"
MARKET = "GB"
RESOLVED = "RESOLVED"
PROPOSE = ("AMBIGUOUS", "CONFLICT", "UNKNOWN")   # contract section 2: file a proposal; INVALID is fixed, never proposed
DEFAULT_INBOX = Path("S:/q/upi-proposals/inbox")
DEFAULT_UPI_DIRS = (Path("C:/Users/PC/Projects/amazon-dropship-scoring/scripts/upi"),   # the main checkout
                    Path("S:/q/m360-builder/scripts/upi"))   # the copy the wave scripts already point the page gate at

Request = tuple[str, str, tuple[str, ...]]          # ('listing', asin, gtins) | ('gtin', ean, ())
Answer = tuple[Any, str, list, Any]                  # (product_key or None, status, candidates, upi or None)
Resolver = Callable[[Sequence[Request]], list[Answer]]
ALIASES = "_upi_same_product_eans"   # in-memory row field: every queue EAN that resolved to this row's product_key


def request(row: dict) -> Request:
    """The one resolution rule for a queue / selection row (see the module note)."""
    ean = str(row.get("ean") or "").strip()
    asin = str(row.get("asin") or "").strip()
    if asin:
        gtins = [ean] + [str(g).strip() for g in row.get("gtins") or []]
        return ("listing", asin, tuple(dict.fromkeys(g for g in gtins if g)))
    return ("gtin", ean, ())


def _upi_scripts() -> None:
    # the repo's scripts/upi; M360_UPI_DIR (or the page gate's PAGE_GATE_UPI_DIR) for a deployed copy outside the repo
    for cand in (os.environ.get("M360_UPI_DIR"), os.environ.get("PAGE_GATE_UPI_DIR"), HERE.parents[1] / "upi", *DEFAULT_UPI_DIRS):
        if cand and (Path(cand) / "producers" / "resolve_keepa_identity.py").exists():
            sys.path[:0] = [str(Path(cand) / "producers"), str(cand)]
            return
    raise FileNotFoundError("UPI scripts not found (set M360_UPI_DIR)")


def live_resolver(reqs: Sequence[Request]) -> list[Answer]:
    """Resolve every request in one read-only transaction. Raises on any error with the exception type only."""
    if not reqs:
        return []
    _upi_scripts()
    from resolve_keepa_identity import ENV, _env  # noqa: PLC0415 - loads the project env file

    _env()
    import psycopg  # noqa: PLC0415

    out: list[Answer] = []
    try:
        with psycopg.connect(os.environ[ENV], connect_timeout=30) as conn, conn.cursor() as cur:
            cur.execute("set transaction read only")
            for kind, value, gtins in reqs:
                if kind == "listing":
                    cur.execute("select product_key, status, candidates, (select p.upi from upi.product_upi p where p.product_key = r.product_key) "
                                "from upi.resolve_listing(%s, %s, %s::text[]) r",
                                (value, MARKET, list(gtins)))
                else:
                    cur.execute("select product_key, status, candidates, (select p.upi from upi.product_upi p where p.product_key = r.product_key) "
                                "from upi.resolve_product('gtin', %s, null::text) r",
                                (value,))
                key, status, cand, upi = cur.fetchone()
                out.append((key, str(status), list(cand or []), upi))
            conn.rollback()
    except Exception as exc:  # noqa: BLE001 - a driver message can hold the DSN
        raise RuntimeError(f"UPI resolve failed: {type(exc).__name__}") from None
    return out


def resolve_rows(rows: Iterable[dict], resolver: Resolver | None = None) -> list[dict]:
    """One {"row", "request", "product_key", "upi", "status", "candidates"} per row, in order. A row with neither an EAN nor an
    ASIN is INVALID without a lookup. product_key and upi are set only for RESOLVED; RESOLVED without a UPI is NO_UPI."""
    rows = list(rows)
    reqs = [request(r) for r in rows]
    ask = [q for q in dict.fromkeys(reqs) if q[1]]
    got = list((resolver or live_resolver)(ask)) if ask else []
    if len(got) != len(ask):   # fail closed: a short answer must never turn into silent holds or shifted keys
        raise RuntimeError(f"UPI resolver returned {len(got)} answers for {len(ask)} requests")
    answers = dict(zip(ask, got))
    out = []
    for r, q in zip(rows, reqs):
        key, status, cand, upi = answers.get(q, (None, "INVALID", [], None))
        status = str(status or "UNKNOWN").upper()
        if status == RESOLVED and (key is None or not upi):
            status = "UNKNOWN" if key is None else "NO_UPI"
        done = status == RESOLVED
        out.append({"row": r, "request": q, "product_key": key if done else None, "upi": upi if done else None,
                    "status": status, "candidates": list(cand or [])})
    return out


def split(rows: Iterable[dict], resolver: Resolver | None = None) -> tuple[list[tuple[dict, Any]], list[dict]]:
    """([(row, product_key)] for RESOLVED rows, [hold item] for every other row). A second row that resolves to a key an
    earlier row already has is held as DUPLICATE (one product, one research file; never proposed); its EAN travels on the
    kept row (in memory only, ALIASES) so a record saved before B3 under that EAN is still found and never bought again."""
    results = resolve_rows(rows, resolver)
    aliases: dict[Any, list[str]] = {}
    for res in results:
        if res["product_key"] is not None:
            aliases.setdefault(res["product_key"], []).append(str(res["row"].get("ean") or ""))
    ok, held, seen = [], [], set()
    for res in results:
        if res["product_key"] is not None and res["product_key"] not in seen:
            seen.add(res["product_key"])
            ok.append(({**res["row"], "upi": res["upi"], ALIASES: [e for e in aliases[res["product_key"]] if e]}, res["product_key"]))
        else:
            if res["product_key"] is not None:
                res = {**res, "status": "DUPLICATE", "candidates": []}
            r, (kind, value, gtins) = res["row"], res["request"]
            held.append({"ean": r.get("ean"), "asin": r.get("asin") or None, "status": res["status"],
                         "candidates": res["candidates"], "kind": "asin" if kind == "listing" else "gtin", "value": value,
                         "gtins": list(gtins), "title": r.get("title") or r.get("name") or "", "brand": r.get("brand") or ""})
    return ok, held


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def write_holds(path: Path, held: list[dict], source: str) -> Path:
    """The hold list for one step (no product_key in it: held rows have none). Written on every run, empty when nothing is
    held, so a hold file never outlives the run that wrote it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"component": COMPONENT, "source": source, "created_utc": _stamp(), "held": held},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def file_proposals(held: list[dict], source: str, inbox: Path | None = None) -> Path | None:
    """Contract section 5 inbox batch for the AMBIGUOUS / CONFLICT / UNKNOWN holds (INVALID is never proposed)."""
    items = [{"kind": h["kind"], "value": h["value"], "scope": MARKET if h["kind"] == "asin" else None,
              "status_seen": h["status"], "candidates": h["candidates"],
              "evidence": {"title": h["title"], "brand": h["brand"], "ean": h["ean"], "gtins": h["gtins"], "source": source,
                           "captured_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}}
             for h in held if h["status"] in PROPOSE]
    if not items:
        return None
    box = Path(inbox or os.environ.get("M360_UPI_INBOX") or DEFAULT_INBOX)
    box.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    path = box / f"m360-t0t2-{source}-{stamp}.json"
    n = 1
    while path.exists():   # never overwrite an earlier batch
        n += 1
        path = box / f"m360-t0t2-{source}-{stamp}-{n}.json"
    path.write_text(json.dumps({"component": COMPONENT, "created_utc": stamp, "items": items}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return path


def hold(held: list[dict], hold_path: Path, source: str, inbox: Path | None = None) -> dict:
    """Write the hold file and the inbox batch; a receipt fragment for the step's one output line."""
    write_holds(hold_path, held, source)
    prop = file_proposals(held, source, inbox)
    return {"upi_held": len(held), "upi_proposed": sum(h["status"] in PROPOSE for h in held),
            "proposal_file": str(prop) if prop else None}


def keyed(directory: Path, product_key: Any) -> Path:
    """<directory>/<product_key>.json - the B3 name of a research or raw file."""
    return directory / f"{int(product_key)}.json"


def legacy(directory: Path, ean: str) -> Path:
    """<directory>/<ean>.json - a raw file saved before B3. Read only, for a product already RESOLVED, and only when the
    product_key file does not exist; never written."""
    return directory / f"{ean}.json"


def saved(directory: Path, row: dict, product_key: Any) -> Path | None:
    """The raw record already saved for this RESOLVED product: <product_key>.json, else a pre-B3 <ean>.json under the row's
    EAN or any queue EAN that resolved to the same product (split() ALIASES). None when nothing is saved."""
    f = keyed(directory, product_key)
    if f.exists():
        return f
    for ean in dict.fromkeys([str(row.get("ean") or ""), *row.get(ALIASES, [])]):
        if ean and legacy(directory, ean).exists():
            return legacy(directory, ean)
    return None


def stamped(body: dict, product_key: Any, upi: str) -> dict:
    """A new payload with upi and product_key first (the EAN and every other field kept as they are)."""
    if not upi:
        raise ValueError("a research payload needs a UPI")
    return {"upi": upi, "product_key": int(product_key), **{k: v for k, v in body.items() if k not in ("upi", "product_key")}}
