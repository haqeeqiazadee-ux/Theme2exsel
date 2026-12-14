"""Fetch UK search demand for every E5 plan (2026-10-27): DataForSEO Labs keyword suggestions + search intent.

For each seed in e5_plan_catalogue.PLANS it calls Labs keyword_suggestions (UK 2826, English, top 100 phrases
containing the seed, by volume). It then sends every kept keyword (plan filters applied, volume > 0) to Labs
search_intent for intent probabilities. DataForSEO is one of the five approved providers. Credentials come from
.env.local and are never printed; the cost charged is read from each response and summed in the receipt.

USAGE
    python research/merchandising/pricing/e5_demand_matrix_fetch.py            # full fetch (limit 100 per seed)
    python research/merchandising/pricing/e5_demand_matrix_fetch.py --deepen   # re-fetch seeds that hit 100 at 500,
                                                                                # then intents for kept keywords lacking them
    python research/merchandising/pricing/e5_demand_matrix_fetch.py --deepen --intents-only   # intents only
Output: research/merchandising/pricing/demand_matrix/raw_2026-10-27.json (+ one receipt line).
"""
from __future__ import annotations

import base64
import json
import re
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
sys.path.insert(0, str(HERE))
from devclone_provision import load_env_local  # noqa: E402
from e5_plan_catalogue import PLANS, keyword_counts  # noqa: E402

OUT = HERE / "demand_matrix" / "raw_2026-10-27.json"
UK, LANG, LIMIT, LIMIT_DEEP = 2826, "en", 100, 500


def compact(it: dict) -> dict:
    ki = it.get("keyword_info") or {}
    kp = it.get("keyword_properties") or {}
    si = it.get("search_intent_info") or {}
    return {"keyword": it.get("keyword"), "sv": ki.get("search_volume"), "cpc_usd": ki.get("cpc"),
            "competition": ki.get("competition"), "kd": kp.get("keyword_difficulty"), "core": kp.get("core_keyword"),
            "main_intent": si.get("main_intent"), "foreign_intent": si.get("foreign_intent"),
            "monthly": [[m.get("year"), m.get("month"), m.get("search_volume")] for m in (ki.get("monthly_searches") or [])][:12]}


def main() -> int:
    deepen = "--deepen" in sys.argv
    env = load_env_local()
    base = (env.get("DATAFORSEO_BASE_URL") or "https://api.dataforseo.com").rstrip("/")
    hdr = {"Authorization": "Basic " + base64.b64encode(f"{env['DATAFORSEO_LOGIN']}:{env['DATAFORSEO_PASSWORD']}".encode()).decode(),
           "Content-Type": "application/json"}
    prior = json.loads(OUT.read_text(encoding="utf-8")) if deepen else {}
    cost, errors = float(prior.get("cost_usd") or 0), []
    by_seed, intents = dict(prior.get("by_seed") or {}), dict(prior.get("intents") or {})
    seeds = sorted({s for p in PLANS for s in p["seeds"]})
    if deepen:
        seeds = [s for s in seeds if len(by_seed.get(s, [])) >= LIMIT and s not in (prior.get("deepened") or [])]
    if "--intents-only" in sys.argv:  # after a relevance-rule change: intents for newly kept keywords only
        if not deepen:
            raise SystemExit("--intents-only needs --deepen (it builds on the existing raw file)")
        seeds = []
    limit = LIMIT_DEEP if deepen else LIMIT
    for s in seeds:
        body = [{"keyword": s, "location_code": UK, "language_code": LANG, "include_seed_keyword": True,
                 "limit": limit, "order_by": ["keyword_info.search_volume,desc"]}]
        for attempt in range(3):
            try:
                r = requests.post(f"{base}/v3/dataforseo_labs/google/keyword_suggestions/live", headers=hdr, json=body, timeout=120).json()
                break
            except (requests.RequestException, ValueError) as exc:  # retry transient network/JSON errors
                if attempt == 2:
                    errors.append(f"{s}: {type(exc).__name__}")
                    r = {}
                time.sleep(2)
        t = (r.get("tasks") or [{}])[0]
        cost += float(t.get("cost") or 0)
        if t.get("status_code") != 20000:
            errors.append(f"{s}: {t.get('status_code')} {t.get('status_message')}")
            by_seed[s] = []
            continue
        res = (t.get("result") or [{}])[0] or {}
        items = [compact(x) for x in (res.get("items") or [])]
        sd = res.get("seed_keyword_data")
        if sd:
            items.insert(0, compact({**sd, "keyword": s}))
        by_seed[s] = items
    # intent probabilities for every kept keyword with volume
    want = sorted({it["keyword"] for p in PLANS for s in p["seeds"] for it in by_seed.get(s, [])
                   if it["keyword"] and (it["sv"] or 0) > 0 and keyword_counts(p, it["keyword"])} - set(intents))
    for i in range(0, len(want), 1000):
        r = requests.post(f"{base}/v3/dataforseo_labs/google/search_intent/live", headers=hdr,
                          json=[{"keywords": want[i:i + 1000], "language_code": LANG}], timeout=180).json()
        t = (r.get("tasks") or [{}])[0]
        cost += float(t.get("cost") or 0)
        if t.get("status_code") != 20000:
            errors.append(f"intent batch {i}: {t.get('status_code')} {t.get('status_message')}")
            continue
        for it in ((t.get("result") or [{}])[0] or {}).get("items") or []:
            labels = [it.get("keyword_intent") or {}] + list(it.get("secondary_keyword_intents") or [])
            intents[it["keyword"]] = {lab.get("label"): lab.get("probability") for lab in labels if lab}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    deep = sorted(set(prior.get("deepened") or []) | (set(seeds) if deepen else set()))
    OUT.write_text(json.dumps({"location_code": UK, "language_code": LANG, "limit_per_seed": LIMIT, "limit_deepened": LIMIT_DEEP,
                               "deepened": deep, "cost_usd": round(cost, 4), "errors": errors, "by_seed": by_seed,
                               "intents": intents}, ensure_ascii=False), encoding="utf-8")
    print(f"[demand-fetch] {'deepen ' if deepen else ''}seeds {len(seeds)}, items {sum(len(v) for v in by_seed.values())}, new intent keywords {len(want)}, "
          f"intents {len(intents)}, errors {len(errors)}, cost ${cost:.4f} -> {OUT.relative_to(REPO)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
