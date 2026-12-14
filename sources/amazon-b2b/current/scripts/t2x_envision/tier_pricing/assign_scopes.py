"""Rebuild daily_scope.json / weekly_scope.json from lanes.json (run lanes.py first). T0 pages belong to the hourly scope
(set_prices_hourly_scope.json, tracked in the repo): any T0 page missing from it is reported, not written here.
Products in EXCLUDE are never priced (wrong Amazon listing on the barcode). One line out."""
import json
from pathlib import Path

HERE = Path(__file__).absolute().parent
HOURLY = Path("E:/t2x-env/moq-run/scripts/t2x_envision/set_prices_hourly_scope.json")
CHUNK = 40   # 40 x ~4.1 Keepa tokens stays under set_prices_hourly.HOURLY_KEEPA_TOKEN_CAP (200)
EXCLUDE = {"8005610527536": "Wella Color Touch 66/44: the Amazon listing on this barcode is a different product (Gloss)",
           "8005610647623": "Wella Koleston ME+ 6/75: the Amazon listing on this barcode is a different product (Hair Dyeing 210 g)"}
lanes = json.loads((HERE / "lanes.json").read_text(encoding="utf-8"))
# Amazon multipack rows (founder 2026-11-25: build every UK T0-T2 page): the page is the single item the supplier sells, but the
# Amazon reference price on the barcode is for a pack, so these stay on quote until a per-unit Amazon reference exists.
for _r in json.loads(Path("C:/q/m360_t0t2/prescreen.json").read_text(encoding="utf-8")):
    if _r.get("multipack"):
        for _g in _r["gtins"]:
            EXCLUDE.setdefault(_g[-13:], "Amazon listing is a multipack: no per-unit Amazon reference price")
for _e in ("8715946686059",):   # ITScope offer on this barcode is a service pack (CP03OSSWB263), not the scanner
    EXCLUDE.setdefault(_e, "supplier offer on this barcode is a different product")
for _e in ("8715946680576",):   # page hidden (private) 2026-11-26: manufacturer section incomplete, see b37 ops/hidden_8715946680576.json
    EXCLUDE.setdefault(_e, "page hidden until its manufacturer section is fixed")
hourly_ids = {r["store_id"] for r in json.loads(HOURLY.read_text(encoding="utf-8"))["products"]}
counts = {}
# One store page can carry several lanes.json rows: two publish batches wrote different products onto the same post (2026-11-28:
# 14 pages, e.g. 54591 with 3 barcodes). A run refuses a scope with a repeated store id ("hourly scope: empty or duplicated"),
# which stopped daily6 and four weekly lanes. Keep only the row on the page's live barcode (live_barcodes.json, read from the
# store); a collided page with no such row, or not in that file, is left out and reported so its identity gets fixed first.
candidates = [r for r in lanes if r["lane"] in ("daily", "weekly") and r["ean13"] not in EXCLUDE and r["store_id"] not in hourly_ids]
rows_per_page = {}
for r in candidates:
    rows_per_page.setdefault(str(r["store_id"]), []).append(r)
live_barcode = json.loads((HERE / "live_barcodes.json").read_text(encoding="utf-8"))["barcodes"]
collided_left_out = sorted((sid for sid, rs in rows_per_page.items()
                            if len(rs) > 1 and live_barcode.get(sid) not in {r["ean13"] for r in rs}), key=int)
kept = [r for r in candidates if len(rows_per_page[str(r["store_id"])]) == 1
        or (str(r["store_id"]) not in collided_left_out and r["ean13"] == live_barcode.get(str(r["store_id"])))]
for lane in ("daily", "weekly"):
    rows = [{"store_id": r["store_id"], "ean13": r["ean13"], "sku": r["sku"]} for r in kept if r["lane"] == lane]
    why = ("Founder 2026-11-25: T0-T2 pages follow the defined protocol (T0 hourly; T1/T2 per Envision_Product_Strategy_20261122 "
           f"s5: daily when PSS >= 45, else weekly). This is the {lane} lane. Never priced: {EXCLUDE}")
    for old in HERE.glob(f"{lane}*_scope.json"):
        old.unlink()
    chunks = [rows[i:i + CHUNK] for i in range(0, len(rows), CHUNK)] or [[]]
    for n, part in enumerate(chunks, 1):   # one run per chunk keeps each run under the hourly job's Keepa token cap
        name = f"{lane}_scope.json" if n == 1 else f"{lane}{n}_scope.json"
        (HERE / name).write_text(json.dumps({"why": why + f" Part {n} of {len(chunks)}.", "products": part}, indent=1), encoding="utf-8")
    counts[lane] = [len(c) for c in chunks]
t0_missing = [r["store_id"] for r in lanes if r["lane"] == "hourly" and r["store_id"] not in hourly_ids]
print(json.dumps({"scopes": counts, "hourly": len(hourly_ids), "t0_missing_from_hourly": t0_missing,
                  "collided_pages_left_out": collided_left_out}))
