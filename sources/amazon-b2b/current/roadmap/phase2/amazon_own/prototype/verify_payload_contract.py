#!/usr/bin/env python3
"""verify_payload_contract.py -- Lane-0 verifier: emitted pdp-*.html payloads
against PAYLOAD_CONTRACT.md.

Extracts the embedded #product-data / #product-data-thin JSON from each built
page and checks every machine-checkable contract rule:

  R1 required keys: title (non-empty plain text), ff_gallery_all (>=1 entry)
  R2 ff_specs is the GROUPED shape [{group, specs:[{name, value}]}] with the
     EXACT field names (flat lists / label-keyed rows = the #1 historical
     failure, renders an empty section)
  R3 array-of-object sections carry exact field names (ff_related, ff_videos,
     ff_docs, ff_aplus, ff_comparison, ff_compliance, ff_box_contents)
  R4 stock is absent or boolean (only literal false = unavailable)
  R5 no []/""/[{}] stub values ("reserve a section" anti-pattern)
  R6 DMCC absolute: no star ratings, review counts, was/list-prices, discount
     language anywhere in any string value (incl. spec values); no price
     glyph followed by digits anywhere in the payload
  R7 ff_description (when present) carries no <script>/<iframe>/on* handlers

Usage:  python verify_payload_contract.py pdp-<ean>.html [more.html ...]
Prints one receipt line per file + a final OK line. Exit 1 on any failure.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Same pattern family as build_prototype._DMCC_RE (kept in sync manually; the
# behavioural test tests/test_pdp_prototype_dmcc.py guards the source pattern).
DMCC_RE = re.compile(
    r"\d[\d.,]*\s*out\s+of\s+\d+\s*stars?|customer\s+reviews?"
    r"|best[\s-]?sellers?\s+rank|\bstar\s+rating\b|\b\d[\d.,]*\s*ratings?\b"
    r"|\bwas\s*[£$€]|\brrp\b|\blist\s+price\b|\bsave\s+\d+\s*%",
    re.I,
)
PRICE_RE = re.compile(r"[£€]\s?\d")

SECTION_KEYS = (
    "ff_bullets", "ff_specs", "ff_description", "ff_variations", "ff_aplus",
    "ff_comparison", "ff_box_contents", "ff_videos", "ff_docs", "ff_related",
    "ff_compliance", "ff_moq",
)


def extract_payloads(html: str) -> dict[str, dict]:
    out = {}
    for pid in ("product-data", "product-data-thin"):
        # \{ anchor: the template's own header comment quotes the literal
        # script-tag text, so the match must require an actual JSON object body.
        m = re.search(
            r'<script type="application/json" id="%s">\s*(\{.*?\})\s*</script>' % pid,
            html, re.S)
        if m and m.group(1).strip():
            out[pid] = json.loads(m.group(1))
    return out


def walk_strings(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk_strings(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_strings(v, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def check_payload(name: str, p: dict) -> list[str]:
    errs: list[str] = []

    # R1 required
    if not isinstance(p.get("title"), str) or not p["title"].strip():
        errs.append("R1 title missing/empty")
    elif re.search(r"<[a-zA-Z/]", p["title"]):
        errs.append("R1 title contains HTML")
    gal = p.get("ff_gallery_all")
    if not isinstance(gal, list) or not gal or not all(isinstance(u, str) and u for u in gal):
        errs.append("R1 ff_gallery_all missing/empty/non-string entries")

    # R2 grouped specs shape, exact names
    if "ff_specs" in p:
        specs = p["ff_specs"]
        if not isinstance(specs, list) or not specs:
            errs.append("R2/R5 ff_specs present but not a non-empty list")
        else:
            for gi, g in enumerate(specs):
                if not isinstance(g, dict) or set(g) != {"group", "specs"}:
                    errs.append(f"R2 ff_specs[{gi}] not exactly {{group,specs}} (flat shape = empty section)")
                    continue
                if not isinstance(g["specs"], list) or not g["specs"]:
                    errs.append(f"R5 ff_specs[{gi}].specs empty")
                    continue
                for si, s in enumerate(g["specs"]):
                    if not isinstance(s, dict) or set(s) != {"name", "value"}:
                        errs.append(f"R2 ff_specs[{gi}].specs[{si}] not exactly {{name,value}}")
                        break

    # R3 exact field names per section
    field_contracts = {
        "ff_related": {"brand", "title", "thumb"},
        "ff_videos": {"poster", "src", "title", "byline"},
        "ff_docs": {"label", "meta"},
        "ff_compliance": {"title", "note"},
    }
    for key, want in field_contracts.items():
        if key in p:
            rows = p[key]
            if not isinstance(rows, list) or not rows:
                errs.append(f"R5 {key} present but empty/non-list")
                continue
            for i, r in enumerate(rows):
                if not isinstance(r, dict) or set(r) != want:
                    errs.append(f"R3 {key}[{i}] fields {sorted(r) if isinstance(r, dict) else type(r).__name__} != {sorted(want)}")
                    break
    if "ff_comparison" in p:
        c = p["ff_comparison"]
        ok = (isinstance(c, dict) and {"title", "columns", "rows"} <= set(c)
              and all(isinstance(col, dict) and {"name", "thumb", "current"} <= set(col) for col in c.get("columns", []))
              and all(isinstance(r, dict) and {"label", "cells"} <= set(r) for r in c.get("rows", [])))
        if not ok:
            errs.append("R3 ff_comparison shape invalid")
    if "ff_aplus" in p:
        for i, m in enumerate(p["ff_aplus"] if isinstance(p["ff_aplus"], list) else []):
            if not isinstance(m, dict) or m.get("type") not in ("hero", "banner", "columns", "quote"):
                errs.append(f"R3 ff_aplus[{i}] unknown module type")
                break
    if "ff_box_contents" in p:
        if not (isinstance(p["ff_box_contents"], list) and p["ff_box_contents"]
                and all(isinstance(x, str) and x for x in p["ff_box_contents"])):
            errs.append("R3/R5 ff_box_contents must be a non-empty string[]")
    if "ff_bullets" in p:
        if not (isinstance(p["ff_bullets"], list) and p["ff_bullets"]
                and all(isinstance(x, str) and x for x in p["ff_bullets"])):
            errs.append("R3/R5 ff_bullets must be a non-empty string[]")

    # R4 stock semantics
    if "stock" in p and not isinstance(p["stock"], bool):
        errs.append("R4 stock present but not boolean")

    # R5 no stub values on any section key
    for k in SECTION_KEYS:
        if k in p and p[k] in ([], "", {}, [{}]):
            errs.append(f"R5 {k} is an empty stub (emit absent instead)")

    # R6 DMCC on every string value (skip data URIs / media payloads)
    for path, s in walk_strings(p):
        if s.startswith("data:"):
            continue
        if DMCC_RE.search(s):
            errs.append(f"R6 DMCC match at {path}: {s[:60]!r}")
        if PRICE_RE.search(s):
            errs.append(f"R6 price glyph at {path}: {s[:60]!r}")

    # R7 description HTML hygiene
    desc = p.get("ff_description", "")
    if desc and re.search(r"<\s*(script|iframe)\b|\bon\w+\s*=", desc, re.I):
        errs.append("R7 ff_description carries active content (script/iframe/on*)")

    return [f"{name}: {e}" for e in errs]


def section_count(p: dict) -> int:
    return sum(1 for k in SECTION_KEYS if k in p)


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or sorted(HERE.glob("pdp-*.html"))
    files = [f if f.is_absolute() else HERE / f for f in files]
    all_errs: list[str] = []
    for f in files:
        if f.name.endswith(".template.html"):
            continue
        html = f.read_text(encoding="utf-8")
        payloads = extract_payloads(html)
        if not payloads:
            all_errs.append(f"{f.name}: no embedded payload found")
            continue
        for pid, p in payloads.items():
            errs = check_payload(f"{f.name}#{pid}", p)
            all_errs.extend(errs)
            print(f"  {f.name}#{pid}: sections={section_count(p)} gallery={len(p.get('ff_gallery_all', []))} "
                  f"specgroups={len(p.get('ff_specs', []))} -> {'OK' if not errs else 'FAIL'}")
    ok = not all_errs
    for e in all_errs:
        print("  ERR " + e)
    print(f"payload contract OK={ok} | files={len(files)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
