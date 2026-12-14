"""Data source for the theme2exsel page routine.

The page builder must not know where product data comes from. It asks this module for one
identifier - an ASIN, an EAN/GTIN or a supplier SKU - and gets back one payload in a fixed
shape. Two sources implement that shape:

  media360-internal   the founder's forthcoming script: a replica of /media360 that reads
                      the database ONLY and never fetches externally. Not built yet; this
                      module already calls it, validates what it returns and fails loudly
                      and specifically if the answer is the wrong shape.
  local-cache         the sqlite caches on this machine (icecat_rich, rainforest_content,
                      keepa_rich). What the prototype was built against; keeps the routine
                      runnable today and is the reference implementation of the contract.

THE CONTRACT is CONTRACT below. It is deliberately close to what the page actually renders,
so /media360-internal can be written against it without reading the builder. Every field is
either required or explicitly optional; unknown fields are ignored, so the internal script
may return more than this without breaking anything.

Nothing here reaches the network. If a source needs the network it is the wrong source for
this routine.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
P2 = ROOT / "reports" / "roadmap" / "phase2"

# --------------------------------------------------------------- the contract ----
CONTRACT = {
    "identity": {
        "required": ["ean", "title", "brand"],
        "optional": ["asin", "sku", "mpn", "model_short", "colour"],
        "notes": "ean is the GTIN-13 with its leading zero. mpn is the manufacturer part number.",
    },
    "specs": {
        "shape": "[{name, value, group, source}]",
        "notes": "One row per attribute, already de-duplicated. group is the human label "
                 "('Printing', 'Weight & dimensions'); source is 'icecat', 'rainforest' or 'derived'. "
                 "Names are matched against spec_name_allowlist.json and the row is DROPPED if absent, "
                 "so the internal script should pass names through unchanged rather than inventing labels.",
    },
    "marketing": {
        "shape": "{bullets: [str], reasons: [str], description: str, summary: str}",
        "notes": "Raw manufacturer copy. Every string passes the content gate before it renders; "
                 "do not pre-scrub it, or the receipt cannot record what was removed.",
    },
    "media": {
        "shape": "{gallery: [url], videos: [{src, poster, title, lang}], documents: [{label, href, meta}]}",
        "notes": "Absolute https URLs. The builder localises gallery images and builds its own poster.",
    },
    "variants": {"shape": "[{gtin13, mpn, languages, kit, source_description, current}]",
                 "notes": "Optional. kit is the localisation code; current marks the part this page is for."},
    "physical": {"shape": "{weight_g, dims: {Width, Depth, Height, Weight}, number_of_items}", "notes": "Optional."},
    "commerce": {"shape": "{box_contents: [str], compliance: [{title, note}], comparison_ids: [str], related: [{url, title, image}]}",
                 "notes": "comparison_ids are EANs of same-range peers the page may compare against. "
                          "NEVER include price, stock, rating, review, rank or seller data: the gate drops it "
                          "and the receipt records the drop as a defect in the source."},
    "provenance": {"shape": "{source: {name: fetched_utc}}",
                   "notes": "When each upstream was captured. Printed on the page; a missing date shows as unknown."},
}

REQUIRED_TOP = ("identity", "specs", "marketing", "media")


# --------------------------------------------------------------- identifiers ----
def classify(identifier: str) -> str:
    """ASIN, EAN or SKU - decided by shape, not by the caller."""
    s = (identifier or "").strip()
    if re.fullmatch(r"B0[A-Z0-9]{8}", s.upper()):
        return "asin"
    if re.fullmatch(r"\d{8,14}", s):
        return "ean"
    if s:
        return "sku"
    raise SystemExit("ABORT: no identifier given. Pass an ASIN, an EAN/GTIN or a supplier SKU.")


def normalise_ean(s: str) -> str:
    """GTIN-13 with its leading zero restored - the form the caches key on."""
    d = re.sub(r"\D", "", s or "")
    return d.zfill(13) if 8 <= len(d) <= 13 else d


# --------------------------------------------------------------- the sources ----
def from_media360_internal(identifier: str, kind: str, cli: str = "media360-internal") -> dict:
    """Ask the founder's internal reader for this product.

    It does not exist yet. When it does, it must accept an identifier and print the
    contract payload as JSON on stdout. Until then this raises with the exact command it
    tried, so the failure names the missing piece rather than looking like a bug here.
    """
    exe = shutil.which(cli) or shutil.which(f"{cli}.cmd") or shutil.which(f"{cli}.py")
    candidates = [ROOT / "scripts" / "oneshot" / "media360_internal.py",
                  ROOT / "scripts" / "media360_internal.py"]
    script = next((c for c in candidates if c.exists()), None)
    if exe:
        cmd = [exe, "--id", identifier, "--kind", kind, "--json"]
    elif script:
        cmd = [sys.executable, "-X", "utf8", str(script), "--id", identifier, "--kind", kind, "--json"]
    else:
        raise SystemExit(
            "ABORT: /media360-internal is not available yet.\n"
            f"  looked for: `{cli}` on PATH, and {', '.join(str(c) for c in candidates)}\n"
            "  It must accept --id <ASIN|EAN|SKU> --kind <asin|ean|sku> --json and print the payload\n"
            "  described by media360_internal.CONTRACT on stdout, reading the database only.\n"
            "  Until it exists, run this routine with --source local-cache.")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=600)
    if r.returncode != 0:
        raise SystemExit(f"ABORT: {cli} exited {r.returncode} for {kind}={identifier}\n{(r.stderr or r.stdout)[-1200:]}")
    try:
        payload = json.loads(r.stdout)
    except ValueError as exc:
        raise SystemExit(f"ABORT: {cli} did not print JSON for {kind}={identifier}: {exc}\n"
                         f"  first 400 chars: {r.stdout[:400]!r}") from exc
    return validate(payload, source=cli)


def from_local_cache(identifier: str, kind: str) -> dict:
    """The sqlite caches on this machine - the reference implementation of the contract."""
    import build_pdp_v2 as B                                                     # noqa: PLC0415

    ean, asin = _resolve_local(identifier, kind)
    ic = B.read_icecat(ean, asin) or {}
    if not ic:
        raise SystemExit(f"ABORT: nothing in the local Icecat cache for {kind}={identifier} "
                         f"(resolved ean={ean!r} asin={asin!r}).")
    rf = B.read_rainforest(ean, asin) or {}
    kp = B.read_keepa(asin) if asin else []
    payload = {
        "identity": {"ean": ean, "asin": asin, "sku": identifier if kind == "sku" else "",
                     "title": str(ic.get("title") or ""), "brand": str(ic.get("brand") or rf.get("brand") or "")},
        "specs": "raw:icecat",          # the builder already knows how to group raw Icecat rows
        "marketing": {"bullets": B._jl(ic.get("bullets_json")) or [], "reasons": B._jl(ic.get("reasons_json")) or [],
                      "description": str(rf.get("description") or ""), "summary": str(ic.get("description") or "")},
        "media": {"gallery": B._jl(ic.get("gallery_json")) or [], "multimedia": B._jl(ic.get("multimedia_json")) or []},
        "variants": B._jl(ic.get("variants_json")) or [],
        "physical": {"keepa_rows": kp},
        "provenance": {"icecat": str(ic.get("fetched_utc") or ""), "rainforest": str(rf.get("fetched_utc") or "")},
        "_raw": {"icecat": ic, "rainforest": rf, "keepa": kp},
        "_source": "local-cache",
    }
    return payload


def _resolve_local(identifier: str, kind: str) -> tuple[str, str]:
    """Turn any identifier into the (ean, asin) pair the caches key on."""
    con = sqlite3.connect(f"file:{(P2 / 'icecat_rich_cache.sqlite').as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        if kind == "ean":
            ean = normalise_ean(identifier)
            row = con.execute("SELECT ean, asin FROM icecat_rich WHERE ean=? OR matched_ean=? "
                              "ORDER BY spec_count DESC LIMIT 1", (ean, ean)).fetchone()
        elif kind == "asin":
            row = con.execute("SELECT ean, asin FROM icecat_rich WHERE asin=? "
                              "ORDER BY spec_count DESC LIMIT 1", (identifier.upper(),)).fetchone()
        else:
            # a supplier SKU is not in the Icecat cache; the internal reader is the right source for it. M10b (2026-11-30):
            # the old title LIKE match is gone - a title match is never identity (UPI consumer contract 4.5).
            raise SystemExit(f"ABORT: {kind}={identifier!r} cannot be resolved from the local cache (no title matching); "
                             f"use --source media360-internal, or an EAN/ASIN.")
        if not row:
            raise SystemExit(f"ABORT: {kind}={identifier!r} is not in the local cache. "
                             f"A supplier SKU usually needs --source media360-internal.")
        return (row["ean"] or normalise_ean(identifier), (row["asin"] or "").upper())
    finally:
        con.close()


# --------------------------------------------------------------- validation ----
def validate(payload: dict, source: str) -> dict:
    """Fail on the contract, not later on a KeyError three functions deep."""
    if not isinstance(payload, dict):
        raise SystemExit(f"ABORT: {source} returned {type(payload).__name__}, expected an object")
    missing = [k for k in REQUIRED_TOP if k not in payload]
    if missing:
        raise SystemExit(f"ABORT: {source} payload is missing {missing}. "
                         f"See media360_internal.CONTRACT for the required shape.")
    ident = payload.get("identity") or {}
    for k in CONTRACT["identity"]["required"]:
        if not str(ident.get(k) or "").strip():
            raise SystemExit(f"ABORT: {source} payload has no identity.{k}")
    if not re.fullmatch(r"\d{8,14}", str(ident["ean"])):
        raise SystemExit(f"ABORT: {source} returned identity.ean={ident['ean']!r}, which is not a GTIN")
    payload.setdefault("_source", source)
    return payload


def fetch(identifier: str, source: str = "local-cache") -> dict:
    """The one call the routine makes."""
    kind = classify(identifier)
    if source == "media360-internal":
        return from_media360_internal(identifier, kind)
    if source == "local-cache":
        return from_local_cache(identifier, kind)
    raise SystemExit(f"ABORT: unknown source {source!r}. Use 'media360-internal' or 'local-cache'.")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Resolve a product identifier and show what the source returns")
    ap.add_argument("--id", required=True, help="ASIN, EAN/GTIN or supplier SKU")
    ap.add_argument("--source", default="local-cache", choices=["local-cache", "media360-internal"])
    ap.add_argument("--contract", action="store_true", help="print the contract and exit")
    a = ap.parse_args()
    if a.contract:
        print(json.dumps(CONTRACT, indent=1))
        raise SystemExit(0)
    sys.path.insert(0, str(HERE))
    d = fetch(a.id, a.source)
    ident = d["identity"]
    print(f"{classify(a.id)}={a.id} -> ean={ident['ean']} asin={ident.get('asin') or '-'} "
          f"brand={ident.get('brand')} | source={d['_source']}")
