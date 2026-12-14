"""List every live T0-T2 Media360 page with its pricing lane and current store state (read-only). Run through via_uk.py.
Writes C:/Users/PC/Projects/amazon-dropship-scoring/reports/envision_t0t2_pages_<date>.xlsx; one line out."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
import moq_sync  # noqa: E402

HERE = Path(__file__).absolute().parent
lanes = json.loads((HERE / "lanes.json").read_text(encoding="utf-8"))
hourly = {r["store_id"] for r in json.loads(Path("E:/t2x-env/moq-run/scripts/t2x_envision/set_prices_hourly_scope.json").read_text(encoding="utf-8"))["products"]}
scoped = {}
for f in HERE.glob("*_scope.json"):
    for r in json.loads(f.read_text(encoding="utf-8"))["products"]:
        scoped[r["store_id"]] = f.stem.replace("_scope", "")
exec_globals = {}
excl = {}
src = (HERE / "assign_scopes.py").read_text(encoding="utf-8")
for r in json.loads(Path("C:/q/m360_t0t2/prescreen.json").read_text(encoding="utf-8")):
    if r.get("multipack"):
        for g in r["gtins"]:
            excl[g[-13:]] = "Amazon listing is a multipack"
excl.update({"8005610527536": "Amazon listing is a different product", "8005610647623": "Amazon listing is a different product",
             "8715946686059": "supplier offer is a different product"})

moq_sync.moq_load_env()
s, api = moq_sync.woo()
store = {}
ids = [r["store_id"] for r in lanes]
for i in range(0, len(ids), 50):
    chunk = ids[i:i + 50]
    resp = s.get(f"{api}/products", params={"include": ",".join(map(str, chunk)), "per_page": 50,
                                            "_fields": "id,name,permalink,status,regular_price,stock_quantity,weight"}, timeout=120)
    resp.raise_for_status()
    for p in resp.json():
        store[p["id"]] = p

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "T0-T2 pages"
head = ["Store ID", "Product", "EAN", "SKU", "Tier", "PSS", "Pricing lane", "Pricing run", "Auto-priced?", "Why not auto-priced",
        "Current price ex VAT (GBP)", "Stock", "Weight kg", "Status", "Batch", "URL"]
ws.append(head)
for c in ws[1]:
    c.font = Font(bold=True)
LANE_TIMES = {'daily': 'daily 00:40', 'daily2': 'daily 01:40', 'daily3': 'daily 02:40', 'daily4': 'daily 03:40', 'daily5': 'daily 04:40', 'daily6': 'daily 06:40', 'daily7': 'daily 07:40', 'daily8': 'daily 08:40', 'daily9': 'daily 09:40', 'daily10': 'daily 10:40', 'daily11': 'daily 11:40', 'daily12': 'daily 12:40', 'daily13': 'daily 13:40', 'daily14': 'daily 14:40', 'weekly': 'weekly Mon 15:40', 'weekly2': 'weekly Mon 16:40', 'weekly3': 'weekly Mon 17:40', 'weekly4': 'weekly Mon 18:40', 'weekly5': 'weekly Mon 19:40', 'weekly6': 'weekly Mon 20:40', 'weekly7': 'weekly Mon 21:40', 'weekly8': 'weekly Mon 22:40', 'weekly9': 'weekly Mon 23:40', 'weekly10': 'weekly Tue 15:40', 'weekly11': 'weekly Tue 16:40', 'weekly12': 'weekly Tue 17:40'}  # matches the Envision-T0T2-Pricing-* scheduled tasks (2026-11-26)
for r in sorted(lanes, key=lambda x: ({"T0": 0, "T1": 1, "T2": 2}.get(x["tier"], 3), x["batch"], x["store_id"])):
    p = store.get(r["store_id"], {})
    sid = r["store_id"]
    run = "hourly (:20)" if sid in hourly else LANE_TIMES.get(scoped.get(sid, ""), "")
    why = excl.get(r["ean13"], "")
    ws.append([sid, p.get("name", ""), r["ean13"], r["sku"], r["tier"], r.get("pss"), r["lane"], run,
               "yes" if run and not why else "no", why, p.get("regular_price") or "", p.get("stock_quantity"), p.get("weight") or "",
               p.get("status", ""), r["batch"].replace("20261124_t0t2_", ""), p.get("permalink", "")])
for col, w in zip("ABCDEFGHIJKLMNOP", (9, 60, 15, 18, 5, 6, 10, 15, 11, 30, 12, 7, 9, 9, 7, 70)):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "B2"
ws.auto_filter.ref = ws.dimensions
day = datetime.now(timezone.utc).strftime("%Y%m%d")
out = Path(f"C:/Users/PC/Projects/amazon-dropship-scoring/reports/envision_t0t2_pages_{day}.xlsx")
wb.save(out)
rows = list(ws.iter_rows(min_row=2, values_only=True))
print(json.dumps({"file": str(out), "pages": len(rows), "auto_priced": sum(r[8] == "yes" for r in rows),
                  "priced_now": sum(bool(r[10]) for r in rows)}))
