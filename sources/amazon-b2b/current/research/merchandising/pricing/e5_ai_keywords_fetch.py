"""UK search demand for AI and seller-tool keywords to use in yousell.online copy (founder, 2026-10-28: "use high-traffic
AI keywords all over the website content").

DataForSEO Labs keyword_suggestions (UK 2826, English, top 100 phrases containing each seed, by volume). DataForSEO
is one of the five approved providers. Credentials come from .env.local and are never printed; the cost charged is read
from each response. Keeps phrases that mention a marketplace or a seller task, so consumer AI searches drop out.

USAGE
    python research/merchandising/pricing/e5_ai_keywords_fetch.py
Output: research/merchandising/pricing/ai_keywords/ai_keywords_2026-10-28.json and .md (+ one receipt line).
"""
from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local  # noqa: E402

OUT = HERE / "ai_keywords" / "ai_keywords_2026-10-28"
UK, LANG, LIMIT, USD_GBP = 2826, "en", 100, 0.7503  # ECB 2026-10-27, as in the pricing report
SEEDS = ["ai amazon", "ai for amazon sellers", "ai product research", "amazon product research tool", "ai listing",
         "amazon listing optimisation", "amazon listing optimization", "chatgpt amazon", "ai ecommerce", "ai tiktok shop",
         "ebay ai", "ai seller tools", "amazon seller tools", "fba calculator", "amazon profit calculator",
         "amazon fba calculator uk", "ai dropshipping", "ai product finder", "amazon keyword tool", "ai amazon listing"]
MARKET = r"amazon|fba|ebay|tiktok|shopify|etsy|seller|selling|ecommerce|e-commerce|dropship|listing|product research|wholesale"
CONSUMER = r"\balexa\b|prime video|music|kindle|\bjob|jobs|career|stock price|share price|\bshares?\b|login|customer service|aws|web services|echo|fire tv|ring"


def main() -> int:
    env = load_env_local()
    base = (env.get("DATAFORSEO_BASE_URL") or "https://api.dataforseo.com").rstrip("/")
    hdr = {"Authorization": "Basic " + base64.b64encode(f"{env['DATAFORSEO_LOGIN']}:{env['DATAFORSEO_PASSWORD']}".encode()).decode(),
           "Content-Type": "application/json"}
    cost, errors, seen = 0.0, [], {}
    for s in SEEDS:
        body = [{"keyword": s, "location_code": UK, "language_code": LANG, "include_seed_keyword": True, "limit": LIMIT,
                 "order_by": ["keyword_info.search_volume,desc"]}]
        try:
            r = requests.post(f"{base}/v3/dataforseo_labs/google/keyword_suggestions/live", headers=hdr, json=body, timeout=120).json()
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{s}: {type(exc).__name__}")
            continue
        t = (r.get("tasks") or [{}])[0]
        cost += float(t.get("cost") or 0)
        if t.get("status_code") != 20000:
            errors.append(f"{s}: {t.get('status_code')} {t.get('status_message')}")
            continue
        res = (t.get("result") or [{}])[0] or {}
        items = list(res.get("items") or [])
        if res.get("seed_keyword_data"):
            items.insert(0, {**res["seed_keyword_data"], "keyword": s})
        for it in items:
            kw = (it.get("keyword") or "").lower()
            ki = it.get("keyword_info") or {}
            sv = ki.get("search_volume") or 0
            if not kw or sv <= 0 or not re.search(MARKET, kw) or re.search(CONSUMER, kw):
                continue
            cpc = ki.get("cpc")
            row = {"keyword": kw, "sv": sv, "cpc_gbp": round(cpc * USD_GBP, 2) if cpc else None,
                   "kd": (it.get("keyword_properties") or {}).get("keyword_difficulty"), "ai": bool(re.search(r"\bai\b|chatgpt|gpt", kw)),
                   "seed": s}
            if kw not in seen or seen[kw]["sv"] < sv:
                seen[kw] = row
    rows = sorted(seen.values(), key=lambda x: -x["sv"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.with_suffix(".json").write_text(json.dumps({"location_code": UK, "cost_usd": round(cost, 4), "errors": errors,
                                                    "seeds": SEEDS, "rows": rows}, indent=1), encoding="utf-8")
    md = ["| Keyword | UK searches/month | CPC £ | Difficulty | AI |", "|---|---|---|---|---|"]
    md += [f"| {r['keyword']} | {r['sv']:,} | {r['cpc_gbp'] if r['cpc_gbp'] is not None else '-'} | {r['kd'] if r['kd'] is not None else '-'} | "
           f"{'yes' if r['ai'] else ''} |" for r in rows[:80]]
    OUT.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    ai = [r for r in rows if r["ai"]]
    print(f"[ai-keywords] kept {len(rows)} ({len(ai)} AI), top AI {ai[0]['keyword'] if ai else '-'} {ai[0]['sv'] if ai else 0}, "
          f"errors {len(errors)}, cost ${cost:.4f} -> {OUT.relative_to(REPO)}.md")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
