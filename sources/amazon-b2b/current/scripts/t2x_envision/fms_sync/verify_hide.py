"""READ-ONLY check after the hide: store totals by status, three hidden products as a guest sees them, the 16 untouched."""
import json
import random
import sys
from pathlib import Path

import requests

T2X = Path("C:/Users/PC/Projects/amazon-dropship-scoring/scripts/t2x_envision")
sys.path.insert(0, str(T2X))
import moq_sync  # noqa: E402
import set_prices as sp  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
moq_sync.moq_load_env()
session, api = moq_sync.woo()
totals = {}
for status in ("publish", "private", "draft"):
    r = session.get(f"{api}/products", params={"per_page": 1, "status": status, "_fields": "id"}, timeout=120)
    totals[status] = int(r.headers.get("X-WP-Total", -1))
plan = json.loads((OUT / "plan.json").read_text(encoding="utf-8"))
hidden = [r["id"] for r in plan["rows"] if r["cls"] == "hide"]
random.seed(20261110)
sample = random.sample(hidden, 3)
r = session.get(f"{api}/products", params={"include": ",".join(map(str, sample)), "status": "any", "_fields": "id,status,permalink,meta_data"}, timeout=120)
guest = []
for p in r.json():
    g = requests.get(p["permalink"], headers={"User-Agent": "catalogue-check/1.0", "Cache-Control": "no-cache"}, timeout=60, allow_redirects=True)
    marker = next((m["value"] for m in p["meta_data"] if m["key"] == "envision_fms_hidden"), None)
    guest.append({"id": p["id"], "status": p["status"], "marker": marker, "guest_http": g.status_code})
skus = [x["sku"] for x in json.loads(sp.PRODUCTS_JSON.read_text(encoding="utf-8"))]
sixteen = sp.fetch_store_by_sku(session, api, skus)
ok16 = {"found": len(sixteen), "published": sum(1 for p in session.get(f"{api}/products", params={"include": ",".join(str(p["id"]) for p in sixteen), "per_page": 100, "status": "publish", "_fields": "id"}, timeout=120).json()),
        "priced": sum(bool(p.get("regular_price")) for p in sixteen)}
print(json.dumps({"totals": totals, "hidden_sample_as_guest": guest, "set_prices_16": ok16}))
