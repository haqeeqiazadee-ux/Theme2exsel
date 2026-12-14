"""READ-ONLY: how many FMS-backed store products can be tied to an Amazon UK listing and price already on record?
Identity routes: barcode -> keepa_static UK / master_product / fms_products.asin (set_prices_sources), the FMS row's own ASIN,
and (no barcode) the part number in keepa_static UK. Prices: Scraper Keepa + CRM Keepa snapshot, any age."""
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

T2X = Path("C:/Users/PC/Projects/amazon-dropship-scoring/scripts/t2x_envision")
sys.path.insert(0, str(T2X))
import moq_sync  # noqa: E402
import set_prices_sources as sps  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
moq_sync.moq_load_env()
plan = json.loads((OUT / "plan.json").read_text(encoding="utf-8"))
stock_ids = {r["id"] for r in plan["rows"] if r["cls"] == "stock"}
matched = [m for m in json.loads((OUT / "fms_matched.json").read_text(encoding="utf-8")) if m["id"] in stock_ids]
keys = sorted({k for m in matched for k in (m["eans"] + ([m["store_gtin"]] if m.get("store_gtin") else []))})
mpns = sorted({m["sku"].strip().upper() for m in matched if not m["eans"] and not m.get("store_gtin") and not m["asins"]})
problems: list[str] = []
cands: dict[str, list[dict]] = {k: [] for k in keys}
by_mpn: dict[str, set] = {}
obs: list[dict] = []
now = datetime.now(timezone.utc)
with sps.connect("FMS_DATABASE_URL", problems) as scraper, sps.connect("CRM_ADMIN_DATABASE_URL", problems) as crm:
    for i in range(0, len(keys), 300):
        chunk = keys[i:i + 300]
        if scraper is not None:
            for k, v in sps.fetch_scraper_asins(scraper, chunk).items():
                cands[k] += v
        if crm is not None:
            for k, v in sps.fetch_master_asins(crm, chunk).items():
                cands[k] += v
    if scraper is not None and mpns:
        for r in sps._rows(scraper, """select asin, upper("partNumber") pn from public.keepa_static where marketplace = 'UK' and upper("partNumber") = any(%s)""", (mpns,)):
            by_mpn.setdefault(r["pn"], set()).add(r["asin"])
    per = []
    for m in matched:
        ean_keys = m["eans"] + ([m["store_gtin"]] if m.get("store_gtin") else [])
        a = set(m["asins"]) | {c["asin"] for k in ean_keys for c in cands.get(k, [])}
        route = "barcode/fms asin" if a else None
        if not a and m["sku"].strip().upper() in by_mpn:
            a, route = set(by_mpn[m["sku"].strip().upper()]), "part number only"
        per.append({"id": m["id"], "asins": sorted(a), "route": route, "has_barcode": bool(ean_keys), "weight": m["weight"]})
    asins = sorted({x for p in per for x in p["asins"]})
    for i in range(0, len(asins), 500):
        chunk = asins[i:i + 500]
        if scraper is not None:
            obs += sps.fetch_scraper_amazon(scraper, chunk)
        if crm is not None:
            obs += sps.fetch_crm_amazon(crm, chunk)
best: dict[str, dict] = {}
for o in obs:
    if o.get("price_inc_vat") and (o["asin"] not in best or (o["observed"] and o["observed"] > best[o["asin"]]["observed"])):
        best[o["asin"]] = o
c = Counter()
for p in per:
    c["products"] += 1
    c["has barcode"] += p["has_barcode"]
    c["asin: " + (p["route"] or "none")] += 1
    priced = [best[a] for a in p["asins"] if a in best]
    if priced:
        age = min(sps.age_days(o["observed"], now) or 9999 for o in priced)
        c["amazon price on record"] += 1
        c["  of which <= 7 days old"] += age <= 7
        c["  of which <= 30 days old"] += age <= 30
        c["  with a store weight"] += p["weight"]
    elif p["asins"]:
        c["asin but no price on record"] += 1
(OUT / "amazon_coverage.json").write_text(json.dumps({"counts": dict(c), "per": per}, default=str), encoding="utf-8")
print(json.dumps({"problems": problems, "counts": dict(c)}))
