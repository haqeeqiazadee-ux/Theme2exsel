"""WP-N: frozen 30-query search relevance evaluation (charter section 6.1).

The charter requires a frozen set of at least 30 queries spanning exact SKU,
exact EAN/GTIN, brand, product title, misspelling, category synonym, attribute,
long-tail intent, ambiguous intent and zero-result intent; each with expected
relevant results and PROHIBITED results; reporting per-class success, top-1/top-5
relevance, zero-result recovery, latency and regressions.

Every expectation below is built from REAL catalog rows on the clone (titles,
brands and SKUs sampled from dev_posts/dev_postmeta), never invented, so a pass
means the engine found something that genuinely exists.

Engine under test: advanced-woo-search (AWS), confirmed active.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics
import sys
import urllib.parse
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ffenv  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]

# ---------------------------------------------------------------- frozen set --
# expect: substrings that SHOULD appear in at least one result title (OR-matched)
# prohibit: substrings that must NOT appear in any result title
# min_results / max_results bound the acceptable result count
Q = [
    # --- exact SKU (catalog SKUs are ASIN-form) --------------------------------
    ("sku-1", "exact_sku", "B09NQHCKJK", ["Maybelline", "Lash Sensational"], [], 1, None),
    ("sku-2", "exact_sku", "B000W3SW1E", ["Max Factor", "Lasting Performance"], [], 1, None),
    ("sku-3", "exact_sku", "B07JK519V7", ["Weleda", "Skin Food"], [], 1, None),
    # --- exact EAN/GTIN --------------------------------------------------------
    ("ean-1", "exact_ean", "3474637198398", ["REDKEN", "Acidic Bonding"], [], 1, None),
    ("ean-2", "exact_ean", "0195161269653", ["HP", "Laserjet Pro 4002dw"], [], 1, None),
    # --- brand -----------------------------------------------------------------
    ("brand-1", "brand", "Maybelline", ["Maybelline"], [], 1, None),
    ("brand-2", "brand", "Max Factor", ["Max Factor"], [], 1, None),
    ("brand-3", "brand", "Logitech", ["Logitech"], [], 1, None),
    ("brand-4", "brand", "TP-Link", ["TP-Link", "TP Link"], [], 1, None),
    ("brand-5", "brand", "Synology", ["Synology"], [], 1, None),
    # --- product title ---------------------------------------------------------
    ("title-1", "title", "Creme Puff Pressed Powder", ["Creme Puff"], [], 1, None),
    ("title-2", "title", "Logitech C922 Pro Stream Webcam", ["C922"], [], 1, None),
    ("title-3", "title", "Yubikey 5C NFC", ["YubiKey", "Yubikey"], [], 1, None),
    ("title-4", "title", "Intel Core i7 14700K", ["14700K", "Core i7"], [], 1, None),
    # --- misspelling (typo tolerance) ------------------------------------------
    ("typo-1", "misspelling", "Maybeline", ["Maybelline"], [], 1, None),
    ("typo-2", "misspelling", "Logitec webcam", ["Logitech"], [], 1, None),
    ("typo-3", "misspelling", "Synolgy NAS", ["Synology"], [], 1, None),
    # --- category synonym ------------------------------------------------------
    ("cat-1", "category_synonym", "laptop", [], [], 1, None),
    ("cat-2", "category_synonym", "mascara", ["Mascara", "Lash"], [], 1, None),
    ("cat-3", "category_synonym", "router", ["Router", "Wi-Fi", "WiFi"], [], 1, None),
    ("cat-4", "category_synonym", "foundation makeup", ["Foundation"], [], 1, None),
    # --- attribute -------------------------------------------------------------
    ("attr-1", "attribute", "1080p webcam", ["1080p", "Webcam"], [], 1, None),
    ("attr-2", "attribute", "256GB", ["256GB", "256 GB"], [], 1, None),
    ("attr-3", "attribute", "wireless mouse", ["Mouse"], [], 1, None),
    # --- long-tail intent ------------------------------------------------------
    ("tail-1", "long_tail", "webcam for streaming with autofocus", ["Webcam"], [], 1, None),
    ("tail-2", "long_tail", "long lasting matte liquid lipstick", ["Lipstick", "Matte"], [], 1, None),
    ("tail-3", "long_tail", "wifi 6 access point for ceiling mount", ["Access Point", "EAP", "Wi-Fi"], [], 1, None),
    # --- ambiguous intent ------------------------------------------------------
    ("amb-1", "ambiguous", "black", [], [], 1, None),
    ("amb-2", "ambiguous", "pro", [], [], 1, None),
    # --- zero-result intent (MUST return nothing, and recover gracefully) -------
    ("zero-1", "zero_result", "zzzzqqqxyznotaproduct", [], [], 0, 0),
    ("zero-2", "zero_result", "qwertyuiop asdfghjkl", [], [], 0, 0),
]

# WP-R Finding B. The previous pattern was
#   r'<[^>]*class="[^"]*ffo-card[^"]*"'
# whose `ffo-card` was an unanchored SUBSTRING, so it also matched every BEM
# child of the card: __img, __title, __price, __price-html, __sku, __cta. One
# product therefore counted as 7 "results" and a 12-product page reported
# `results: 84`. Pass/fail survived (thresholds are >=1 or ==0) but the
# published `results` figure in reports/qa/WP-N-search-eval.json was ~7x
# inflated and min_results/max_results were effectively inert.
#
# ffo_result_card() (ff-amz-own-shop-shell.php:497) opens each card with
# `<div class="ffo-card">`. The lookarounds pin the class TOKEN so a child
# (`ffo-card__title`, next char `_`) and a modifier (`ffo-card--x`, next char
# `-`) can never be counted as a card, while a root carrying extra classes
# still is.
RESULT_CARD = re.compile(r'<[^>]*class="[^"]*(?<![\w-])ffo-card(?![\w-])[^"]*"', re.I)
CARD_TITLE = re.compile(r'class="ffo-card__title"[^>]*>(?:\s*<a[^>]*>)?([^<]{3,200})', re.I)


def run_query(base: str, env: dict, text: str, timeout: int = 90) -> dict:
    # wpn-010: mirror the shipped search form, which now carries type_aws=true
    # so the results page is served by Advanced Woo Search rather than falling
    # through to WordPress native search.
    url = f"{base}/?s={urllib.parse.quote(text)}&post_type=product&type_aws=true"
    status, _h, body, ms = ffenv.get(url, env, timeout=timeout, retries=1)
    html = body.decode("utf-8", "replace")
    titles = [re.sub(r"\s+", " ", t).strip() for t in CARD_TITLE.findall(html)]
    cards = len(RESULT_CARD.findall(html))
    # zero-result recovery surfaces the charter asks for
    recovery = {
        "shows_query_back": text.lower() in html.lower(),
        "has_suggestion_or_fallback": bool(
            re.search(r"(did you mean|suggestion|popular|best ?sell|browse|try)", html, re.I)
        ),
        "has_enquiry_path": bool(re.search(r"(enquir|contact|request)", html, re.I)),
    }
    # Independent cross-check on the count (WP-R Finding B): every rendered card
    # emits exactly one ffo-card__title anchor, so the two counters must agree.
    # A disagreement means the card markup changed and the counter is stale --
    # surface it in the artifact instead of silently publishing a wrong number.
    return {"url": url, "status": status, "latency_ms": ms, "cards": cards,
            "card_titles_seen": len(titles),
            "count_crosscheck_ok": cards == len(titles),
            "titles": titles, "recovery": recovery}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "reports/qa/WP-N-search-eval.json"))
    args = ap.parse_args()
    env = ffenv.load_env()
    base = ffenv.dev_base(env)

    rows = []
    for qid, cls, text, expect, prohibit, minr, maxr in Q:
        r = run_query(base, env, text)
        titles_joined = " || ".join(r["titles"]).lower()
        hit_expect = [e for e in expect if e.lower() in titles_joined]
        hit_prohibit = [p for p in prohibit if p.lower() in titles_joined]

        count_ok = r["cards"] >= minr and (maxr is None or r["cards"] <= maxr)
        expect_ok = (not expect) or bool(hit_expect)
        prohibit_ok = not hit_prohibit
        # top-1 / top-5 relevance only defined where we have an expectation
        top1 = bool(expect) and bool(r["titles"]) and any(
            e.lower() in r["titles"][0].lower() for e in expect
        )
        top5 = bool(expect) and any(
            any(e.lower() in t.lower() for e in expect) for t in r["titles"][:5]
        )
        if cls == "zero_result":
            # success = truly zero results AND a usable recovery surface
            rec = r["recovery"]
            passed = r["cards"] == 0 and (rec["has_suggestion_or_fallback"] or rec["has_enquiry_path"])
        else:
            passed = count_ok and expect_ok and prohibit_ok

        rows.append({
            "id": qid, "class": cls, "query": text, "status": r["status"],
            # "results" is a PRODUCT-CARD count (WP-R Finding B). It is the
            # number published as evidence, so it carries its cross-check.
            "latency_ms": r["latency_ms"], "results": r["cards"],
            "results_crosscheck_titles": r["card_titles_seen"],
            "results_crosscheck_ok": r["count_crosscheck_ok"],
            "expected_any": expect, "expected_hit": hit_expect,
            "prohibited_hit": hit_prohibit,
            "top1_relevant": top1, "top5_relevant": top5,
            "recovery": r["recovery"] if cls == "zero_result" else None,
            "pass": passed,
            "top_titles": r["titles"][:3],
        })
        print(f"{qid:9s} {cls:17s} {'PASS' if passed else 'FAIL'} "
              f"n={r['cards']:>3d} {r['latency_ms']:>6d}ms  {text[:38]}")

    by_class: dict[str, dict] = {}
    for r in rows:
        c = by_class.setdefault(r["class"], {"total": 0, "passed": 0, "top1": 0, "top5": 0})
        c["total"] += 1
        c["passed"] += 1 if r["pass"] else 0
        c["top1"] += 1 if r["top1_relevant"] else 0
        c["top5"] += 1 if r["top5_relevant"] else 0

    lat = [r["latency_ms"] for r in rows]
    scored = [r for r in rows if r["expected_any"]]
    out = {
        "schema": "wpn-search-eval/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engine": "advanced-woo-search (active plugin)",
        "engine_status": "PRESENT",
        "queries": len(rows),
        "passed": sum(1 for r in rows if r["pass"]),
        "pass_rate": round(sum(1 for r in rows if r["pass"]) / len(rows), 4),
        "top1_relevance": round(sum(1 for r in scored if r["top1_relevant"]) / max(1, len(scored)), 4),
        "top5_relevance": round(sum(1 for r in scored if r["top5_relevant"]) / max(1, len(scored)), 4),
        "latency_ms": {"median": statistics.median(lat), "p95": sorted(lat)[int(len(lat) * 0.95) - 1],
                       "max": max(lat), "min": min(lat)},
        "per_class": by_class,
        # WP-R Finding B: one place a reader can check that the published
        # `results` numbers are product counts, not markup-token counts.
        "results_counter": {
            "unit": "product cards (ffo-card root elements)",
            "crosscheck": "one ffo-card__title anchor per card",
            "rows_disagreeing": [r["id"] for r in rows if not r["results_crosscheck_ok"]],
        },
        "rows": rows,
    }
    p = pathlib.Path(args.out)
    if not p.is_absolute():
        p = REPO / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"\npass {out['passed']}/{out['queries']} ({out['pass_rate']:.0%})  "
          f"top1={out['top1_relevance']:.0%} top5={out['top5_relevance']:.0%}  "
          f"latency median={out['latency_ms']['median']}ms p95={out['latency_ms']['p95']}ms")
    print("per class:")
    for c, v in sorted(by_class.items()):
        print(f"   {c:18s} {v['passed']}/{v['total']}  top1={v['top1']} top5={v['top5']}")
    try:
        display_path = p.relative_to(REPO)
    except ValueError:
        display_path = p
    print(f"wrote {display_path}")
    if out["passed"] != out["queries"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
