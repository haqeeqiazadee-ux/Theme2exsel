"""READ-ONLY: ASINs from the founder's Envision_BSR_Expanded_2026-11-09.xlsx for FMS-backed store products with no known Amazon listing.
Match: the product's own ASIN-shaped SKU, its barcode (store GTIN or FMS barcode), then SKU = part number. Writes bsr_asins.json
{store id: [asins]} and prints counts only (the file never enters the chat)."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

sys.path.insert(0, "C:/q/icqa/fms_sync")
import hide_stock as hs  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
SRC = Path(r"C:\Users\PC\Downloads\Envision_BSR_Expanded_2026-11-09.xlsx")
ASIN_RE = re.compile(r"^B0[0-9A-Z]{8}$")

wb = openpyxl.load_workbook(SRC, read_only=True, data_only=True)
by_ean, by_pn, by_asin = {}, {}, set()
for title in ("Products expanded", "All qualifying ranks"):
    rows = wb[title].iter_rows(values_only=True)
    head = [str(h or "") for h in next(rows)]
    ix = {h: i for i, h in enumerate(head)}
    extra = [i for i, h in enumerate(head) if h.endswith("| ASIN") and "[UK]" in h]
    for r in rows:
        asins = {str(r[ix["ASIN"]] or "").strip().upper()} | {str(r[i] or "").strip().upper() for i in extra}
        asins = {a for a in asins if ASIN_RE.match(a)}
        if not asins:
            continue
        by_asin |= asins
        for k in hs.sps.code_tokens(r[ix["EAN / GTIN"]]):
            by_ean.setdefault(k, set()).update(asins)
        pn = hs.norm(r[ix["Part number"]])
        if len(pn) >= hs.MIN_MPN_LEN:
            by_pn.setdefault(pn, set()).update(asins)
cov = {p["id"]: p for p in json.loads((OUT / "amazon_coverage.json").read_text(encoding="utf-8"))["per"]}
matched = {m["id"]: m for m in json.loads((OUT / "fms_matched.json").read_text(encoding="utf-8"))}
plan = json.loads((OUT / "plan.json").read_text(encoding="utf-8"))
stock_rows = {r["id"]: r for r in plan["rows"] if r["cls"] == "stock"}
c, found = Counter(), {}
for pid, r in stock_rows.items():
    if cov.get(pid, {}).get("asins"):
        continue
    c["no listing before"] += 1
    m = matched.get(pid, {})
    sku = str(r.get("sku") or "").strip().upper()
    asins, how = set(), None
    if ASIN_RE.match(sku) and sku in by_asin:
        asins, how = {sku}, "sku is asin"
    if not asins:
        for k in [m.get("store_gtin")] + (m.get("eans") or []):
            if k and k in by_ean:
                asins, how = set(by_ean[k]), "barcode"
                break
    if not asins and hs.norm(sku) in by_pn:
        asins, how = set(by_pn[hs.norm(sku)]), "part number"
    if asins:
        found[pid] = sorted(asins)
        c[f"found by {how}"] += 1
        c[f"asins per product={min(len(asins), 3)}"] += 1
(OUT / "bsr_asins.json").write_text(json.dumps({str(k): v for k, v in found.items()}), encoding="utf-8")
print(json.dumps({"bsr_asins": len(by_asin), "counts": dict(c), "distinct_new_asins": len({a for v in found.values() for a in v})}))
