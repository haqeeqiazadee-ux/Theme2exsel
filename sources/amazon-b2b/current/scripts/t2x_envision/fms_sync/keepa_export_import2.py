"""Founder's Keepa exports (2026-11-10) -> amazon_live.jsonl lines + package sizes, for the catalogue pricing run.

Price basis, as Set Prices: Buy Box current (incl. shipping as Keepa shows it), else Amazon's own offer, else the lowest new 3rd-party
offer (FBA / FBM). Age = the export's 'Last Update' (Keepa's own product update), so the 7-day rule applies. Package weight (g) and
dimensions (cm) go to export_sizes.json for the store size fill. Reads every KeepaExport-2026-11-10-ProductViewer-*.xlsx in Downloads.
Prints one receipt line."""
import glob
import json
from datetime import datetime, timezone
from pathlib import Path

import openpyxl

OUT = Path("C:/q/icqa/fms_sync")
COLS = ["ASIN", "Locale", "Buy Box: Current", "Amazon: Current", "New, 3rd Party FBA: Current", "New, 3rd Party FBM: Current", "Last Update",
        "Package: Weight (g)", "Package: Length (cm)", "Package: Width (cm)", "Package: Height (cm)"]


def num(v):
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


now = datetime.now(timezone.utc)
lines, sizes, files, skipped = [], {}, [], 0
for path in sorted(p for p in glob.glob(r"C:\Users\PC\Downloads\Amazon BSR\KeepaExport-2026-11-10-ProductViewer-*.xlsx") if not p.endswith("-12.xlsx")):
    files.append(Path(path).name)
    rows = openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True)
    head = list(next(rows))
    ix = {c: head.index(c) for c in COLS}
    for r in rows:
        asin = str(r[ix["ASIN"]] or "").strip().upper()
        if not asin or str(r[ix["Locale"]] or "") != "co.uk":
            skipped += 1
            continue
        bb, amz, fba, fbm = (num(r[ix[c]]) for c in COLS[2:6])
        price, basis = (bb, "Buy Box current (export)") if bb else (amz, "Amazon own offer (export)") if amz else \
            (min(x for x in (fba, fbm) if x), "lowest new 3rd-party offer (export)") if (fba or fbm) else (None, None)
        lu = r[ix["Last Update"]]
        lu = lu.replace(tzinfo=timezone.utc).isoformat() if isinstance(lu, datetime) else None
        line = {"asin": asin, "status": "OK", "fetched_utc": now.isoformat(), "source_file": Path(path).name, "current": "export"}
        if price:
            line |= {"price_inc_vat": price, "observed_utc": lu, "basis": basis, "keepa_last_update_utc": lu}
        lines.append(line)
        w = num(r[ix["Package: Weight (g)"]])
        dims = [num(r[ix[c]]) for c in ("Package: Length (cm)", "Package: Width (cm)", "Package: Height (cm)")]
        if w and w <= 100_000:
            sizes[asin] = {"weight_kg": round(w / 1000, 3), "dims_cm": dims if all(dims) and max(dims) <= 300 else None}
with (OUT / "amazon_live.jsonl").open("a", encoding="utf-8") as f:
    for line in lines:
        f.write(json.dumps(line) + "\n")
(OUT / "export_sizes_2.json").write_text(json.dumps(sizes), encoding="utf-8")
print(json.dumps({"files": files, "asins": len(lines), "priced": sum(1 for x in lines if x.get("price_inc_vat")), "sizes": len(sizes), "skipped_rows": skipped}))
