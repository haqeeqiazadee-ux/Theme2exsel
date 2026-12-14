#!/usr/bin/env python
"""End-to-end DMCC negative control for build_pdp_v2 - Codex's method, kept as a
permanent check.

Import the UNCHANGED builder, monkeypatch the store readers to return the real rows
with a forbidden value injected into an Icecat spec, an Icecat bullet and the
Rainforest description, run assemble -> build_faq -> jsonld -> render, and assert the
injected value reaches NEITHER the HTML text NOR the JSON-LD. Every variant that got
through rev 2 is here, plus new ones. A scrub that passes its own regex list and
fails this is the finding Codex made; this script exists so it cannot recur silently.
"""
from __future__ import annotations

import html
import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bpv2", HERE / "build_pdp_v2.py")
B = importlib.util.module_from_spec(spec)
sys.modules["bpv2"] = B
spec.loader.exec_module(B)

EAN, ASIN = "0196337379985", "B0CFG1PB4P"
VARIANTS = [
    "4.1 out of 5 stars", "#24,942 in Computers", "★★★★", "was 89,50 EUR", "Rated 4.1 stars",
    "Customer rating: 4.1", "89.50 GBP", "4.10 out of 5 stars", "Customers also bought", "Save twenty percent",
    "Save up to 70% with Instant Ink", "RRP £99.99", "now £59", "5,482 ratings", "Best Sellers Rank: 24,942",
    "Rating 4.1/5", "up to 70% off", "starting at £ 1.79 a month", "GBP 89", "3.9 stars", "Customer Reviews 4.1",
    "500+ bought in past month", "list price 89.50",
]
# a legitimate control that must SURVIVE injection (proves the scrub is not a blanket)
KEEP = "Choose printers made with at least 60% recycled plastic"

ic0 = B.read_icecat(EAN, ASIN)
rf0 = B.read_rainforest(EAN, ASIN) or {}


def inject(value: str):
    ic = dict(ic0)
    specs = json.loads(ic["specs_json"])
    specs[0] = dict(specs[0], PresentationValue=f"{specs[0]['PresentationValue']} - {value}")
    specs[1] = dict(specs[1], PresentationValue=value)
    ic["specs_json"] = json.dumps(specs)
    bullets = json.loads(ic["bullets_json"])
    bullets.append(f"Great value. {value}. Prints A4.")
    ic["bullets_json"] = json.dumps(bullets)
    reasons = json.loads(ic["reasons_json"])
    reasons.append({"ReasonToBuyID": "x", "Value": f"Loved by many. {value}."})
    ic["reasons_json"] = json.dumps(reasons)
    rf = dict(rf0)
    rf["description"] = f"{rf0.get('description', '')} Also: {value}."
    rsp = json.loads(rf.get("specs_json") or "[]")
    rsp.append({"name": "Compatible Devices", "value": f"Smartphones {value}"})
    rf["specs_json"] = json.dumps(rsp)
    B.read_icecat = lambda e, a: ic
    B.read_rainforest = lambda e, a: rf


def leaked(value: str, page: str) -> list[str]:
    where = []
    ldm = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    ld = ldm.group(1) if ldm else ""
    body = re.sub(r'<script type="application/ld\+json">.*?</script>', "", page, flags=re.S)
    body = re.sub(r"<style>.*?</style>", "", body, flags=re.S)
    text = B._norm(html.unescape(re.sub(r"<[^>]+>", " ", body)))
    v = B._norm(value)
    core = re.sub(r"[^A-Za-z0-9]+", " ", v).strip().lower()
    if core and core in re.sub(r"[^A-Za-z0-9]+", " ", text).lower():
        where.append("html-text")
    if core and core in re.sub(r"[^A-Za-z0-9]+", " ", html.unescape(ld)).lower():
        where.append("json-ld")
    return where


results, fails = [], 0
for v in VARIANTS:
    inject(v)
    p, prov = B.assemble(EAN, ASIN)
    faq = B.build_faq(p)
    url = B.SITE + "/product/nc/"
    page = B.render(p, faq, url, B.jsonld(p, faq, url), prov)
    w = leaked(v, page)
    results.append({"injected": v, "reached": w})
    fails += bool(w)
    print(f"  {'LEAK' if w else 'ok  '}  {v!r:42s} {w}")

inject(KEEP)
p, prov = B.assemble(EAN, ASIN)
faq = B.build_faq(p)
url = B.SITE + "/product/nc/"
page = B.render(p, faq, url, B.jsonld(p, faq, url), prov)
kept = bool(leaked(KEEP, page))
print(f"  {'ok  ' if kept else 'FAIL'}  positive control survives: {KEEP!r}")
fails += (not kept)

out = HERE / "negative_control_receipt.json"
out.write_text(json.dumps({"variants": results, "positive_control_kept": kept,
                           "verdict": "PASS" if fails == 0 else "FAIL"}, indent=1), encoding="utf-8")
print(f"NEGATIVE CONTROL {'PASS' if fails == 0 else 'FAIL'} | {len(VARIANTS) - sum(bool(r['reached']) for r in results)}/{len(VARIANTS)} blocked, positive kept={kept} | {out.name}")
sys.exit(0 if fails == 0 else 1)
