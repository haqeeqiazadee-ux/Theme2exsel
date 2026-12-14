"""Writes the founder's Amazon UK data request: every ASIN of an FMS-backed product still without a fresh Amazon price."""
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, "C:/q/icqa/fms_sync")
import price_catalogue as pc  # noqa: E402

D = "C:/q/icqa/fms_sync/"
today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
lines = [json.loads(x) for x in open(D + "amazon_live.jsonl", encoding="utf-8") if x.strip()]
fresh = [r for r in lines if r.get("fetched_utc", "").startswith(today)]
priced = {r["asin"] for r in fresh if r.get("price_inc_vat")}
nooffer = {r["asin"] for r in fresh if "current" in r and not r.get("price_inc_vat")} - priced
cov = pc.coverage()
store = {p["id"]: p for p in json.load(open(D + "store.json", encoding="utf-8"))}
stock = {r["id"] for r in json.load(open(D + "plan.json", encoding="utf-8"))["rows"] if r["cls"] == "stock"}
out, seen = [], set()
for pid in sorted(stock):
    for a in cov.get(pid, {}).get("asins") or []:
        if a in priced or (a, pid) in seen:
            continue
        seen.add((a, pid))
        out.append({"ASIN": a, "Store SKU": store.get(pid, {}).get("sku"), "Store product ID": pid,
                    "Status": "Keepa found no offer today" if a in nooffer else "Not fetched yet"})
out.sort(key=lambda r: (r["Status"] != "Not fetched yet", r["ASIN"]))
fields = ["Buy Box price incl. shipping (GBP)", "Amazon own offer price (GBP)", "Lowest new price incl. shipping FBM (GBP)",
          "Lowest new price FBA (GBP)", "Price observed at (UTC)", "Package weight (g)", "Package length (mm)", "Package width (mm)", "Package height (mm)"]
path = r"C:\Users\PC\Downloads\Envision_ASINs_need_Amazon_UK_data_2026-11-10.csv"
with open(path, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]) + fields)
    w.writeheader()
    w.writerows(out)
print(len(out), "rows", len({r["ASIN"] for r in out}), "ASINs", dict(Counter(r["Status"] for r in out)), path)
