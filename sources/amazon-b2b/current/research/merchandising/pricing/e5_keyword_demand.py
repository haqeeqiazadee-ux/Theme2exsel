"""UK Google search demand for each E5 package (2026-10-27): one DataForSEO Google Ads search-volume call.

DataForSEO is one of the five approved providers. One live task with up to 1,000 keywords costs about $0.075 at
list price; the cost actually charged is read from the response and saved in the receipt. Credentials come from
.env.local and are never printed.

USAGE
    python research/merchandising/pricing/e5_keyword_demand.py
Output: research/merchandising/pricing/e5_keyword_demand_2026-10-27.json (+ one receipt line).
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local  # noqa: E402

OUT = Path(__file__).resolve().parent / "e5_keyword_demand_2026-10-27.json"
UK = 2826
# package -> keywords (UK English). Packages #1-#16 of the final list, plus candidate workflow reports (W*).
KEYWORDS: dict[str, list[str]] = {
    "1 account set-up": ["amazon seller account setup", "set up amazon seller account", "amazon seller account setup service",
                         "tiktok shop setup", "how to set up tiktok shop", "tiktok shop seller registration",
                         "ebay shop setup", "ebay business account"],
    "2 wholesale set-up / ungating": ["amazon ungating", "amazon ungating service", "amazon wholesale", "amazon category approval"],
    "3 brand set-up": ["amazon brand registry", "amazon brand registry uk", "amazon brand registry service"],
    "4 dropship set-up": ["amazon dropshipping", "dropshipping uk", "dropshipping suppliers uk", "ebay dropshipping"],
    "5 research brief": ["amazon product research", "amazon product research service", "winning products amazon"],
    "6 catalogue": ["amazon wholesale product list", "wholesale products to sell on amazon"],
    "7 listing + A+": ["amazon listing optimisation", "amazon listing optimization service", "amazon a+ content", "a+ content design"],
    "8 sourcing report": ["product sourcing agent", "private label suppliers uk", "sourcing agent china", "amazon wholesale suppliers uk"],
    "9 audit": ["amazon account audit", "amazon seller audit", "amazon fba consultant", "amazon consultant uk"],
    "10-11 appeal / reinstatement": ["amazon account suspended", "amazon suspension appeal", "amazon reinstatement service",
                                     "amazon plan of action", "amazon listing reinstatement"],
    "12 management block": ["amazon account management", "amazon account management agency", "amazon agency uk",
                            "tiktok shop agency", "tiktok shop agency uk", "tiktok shop management", "ebay account management"],
    "13 PPC block": ["amazon ppc management", "amazon ppc agency", "amazon ppc agency uk", "amazon ppc consultant"],
    "W supplier list analysis (M03/M04/M07)": ["supplier list analysis", "wholesale list scanning", "amazon wholesale list",
                                               "tactical arbitrage", "selleramp", "buybotpro"],
    "W profit passport (M01/M04)": ["amazon fba calculator", "amazon profit calculator", "fba revenue calculator"],
    "W restriction / IP check (M07)": ["amazon restricted products", "amazon ip complaint", "amazon brand restrictions"],
    "W brand target list (M08)": ["brands to sell on amazon wholesale", "amazon wholesale brands", "brand distributors uk"],
    "W fulfilment route plan (M37)": ["fba vs fbm", "amazon prep centre uk", "3pl uk", "fulfilment centre uk"],
    "W marketplace expansion (M26)": ["sell on tiktok shop", "sell on ebay uk", "sell on amazon uk"],
    "W tools (context)": ["keepa", "jungle scout", "helium 10", "smartscout"],
}


def main() -> int:
    env = load_env_local()
    import os
    for k, v in env.items():
        os.environ.setdefault(k, v)
    base = (os.environ.get("DATAFORSEO_BASE_URL") or "https://api.dataforseo.com").rstrip("/")
    auth = base64.b64encode(f"{os.environ['DATAFORSEO_LOGIN']}:{os.environ['DATAFORSEO_PASSWORD']}".encode()).decode()
    words = sorted({w for ws in KEYWORDS.values() for w in ws})
    r = requests.post(f"{base}/v3/keywords_data/google_ads/search_volume/live",
                      headers={"Authorization": f"Basic {auth}", "Content-Type": "application/json"},
                      json=[{"keywords": words, "location_code": UK, "language_code": "en"}], timeout=120)
    body = r.json()
    task = (body.get("tasks") or [{}])[0]
    rows = {it["keyword"]: it for it in (task.get("result") or []) if isinstance(it, dict)}
    out = {
        "http": r.status_code, "status_code": body.get("status_code"), "status_message": body.get("status_message"),
        "task_status": task.get("status_message"), "cost_usd": body.get("cost"), "location_code": UK,
        "packages": {
            pkg: [{"keyword": w, "monthly_searches": rows.get(w, {}).get("search_volume"),
                   "cpc_gbp_or_usd": rows.get(w, {}).get("cpc"), "competition": rows.get(w, {}).get("competition"),
                   "competition_index": rows.get(w, {}).get("competition_index"),
                   "high_top_of_page_bid": rows.get(w, {}).get("high_top_of_page_bid"),
                   "monthly": [m.get("search_volume") for m in (rows.get(w, {}).get("monthly_searches") or [])][:12]}
                  for w in ws]
            for pkg, ws in KEYWORDS.items()
        },
    }
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"[keyword-demand] http {r.status_code} task '{task.get('status_message')}' cost ${body.get('cost')} "
          f"{len(rows)}/{len(words)} keywords -> {OUT.relative_to(REPO)}")
    return 0 if r.ok and rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
