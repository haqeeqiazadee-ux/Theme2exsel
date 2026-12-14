"""Assign each published T0-T2 page its pricing lane per the founder's rule (2026-11-25: "same protocol that other products
follow T0 -> hourly, T1/T2 -> whatever is defined"); the defined rule is Envision_Product_Strategy_20261122 section 5 /
envision_product_success.py: hourly for the top slots, daily when PSS >= 45, else weekly. PSS comes from the strategy
workbook (Next Batch by ASIN, Store Check by store id). Writes lanes.json; one line out."""
import glob, json, openpyxl, pathlib
BASE = pathlib.Path("C:/q/wt-m360b1/reports/envision_bestseller_b2b")
wb = openpyxl.load_workbook("C:/Users/PC/Documents/Keepa-Source-Inventory/Envision_Product_Success_20261122.xlsx", read_only=True, data_only=True)
def rows(name):
    it = wb[name].iter_rows(values_only=True); h = next(it); return [dict(zip(h, r)) for r in it]
nb = {r["ASIN"]: r for r in rows("Next Batch") if r.get("ASIN")}
sc = {int(r["Product ID"]): r for r in rows("Store Check") if r.get("Product ID")}
prescreen = json.load(open("C:/q/m360_t0t2/prescreen.json", encoding="utf-8"))
tier_of = {}
for r in prescreen:
    if r["Country"] == "UK":
        for g in r["gtins"]:
            tier_of.setdefault(g[-13:], (r["Tier"], r["ASIN"]))
for r in json.load(open("C:/q/m360_t0t2/t3_uk_candidates.json", encoding="utf-8")):   # UK T3 (founder 2026-11-25)
    for g in r["gtins"]:
        tier_of.setdefault(g[-13:], ("T3", r.get("asin") or ""))
out = []
for b in sorted(glob.glob(str(BASE / "2026112*_t0t2_b*")) + glob.glob(str(BASE / "2026112*_t3_b*"))):
    runs = [f for f in sorted(glob.glob(b + "/publish/envision_*/receipts.jsonl")) if '"dry_run": false' in open(f, encoding="utf-8").read()]
    if not runs:
        continue
    batch = {p["ean"]: p for p in json.load(open(b + "/batch.json", encoding="utf-8"))["products"]}
    for line in open(runs[-1], encoding="utf-8"):
        rec = json.loads(line)
        ean, pid = rec["ean"], rec["post_id"]
        if ean not in batch:   # published then withdrawn (hidden with a receipt): not on a pricing lane
            continue
        tier, asin = tier_of.get(ean, ("?", ""))
        src = sc.get(pid) or nb.get(asin) or {}
        pss = src.get("PSS")
        lane = "hourly" if tier == "T0" else (src.get("Refresh lane") or ("daily" if isinstance(pss, (int, float)) and pss >= 45 else "weekly"))
        lane = {"hourly": "hourly", "daily": "daily", "weekly": "weekly"}.get(str(lane).lower(), "weekly") if tier != "T0" else "hourly"
        out.append({"batch": pathlib.Path(b).name, "store_id": pid, "ean13": ean, "sku": batch[ean]["sku"], "tier": tier, "asin": asin,
                    "pss": pss, "pss_source": "Store Check" if pid in sc else ("Next Batch" if asin in nb else "none"), "lane": lane})
pathlib.Path("C:/q/envision-tier-pricing/lanes.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
from collections import Counter
print(json.dumps({"pages": len(out), "lanes": Counter(r["lane"] for r in out), "tiers": Counter(r["tier"] for r in out),
                  "pss_sources": Counter(r["pss_source"] for r in out)}))
