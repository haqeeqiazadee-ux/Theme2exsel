"""Shipping weight + size for pages Keepa could not give one, from the product's own research record (Icecat package
weight/size or the Amazon UK listing's weight/dimensions saved by Rainforest), outside the repo. Writes only empty store
weights, reads each back. Run through via_uk.py:

    via_uk.py fill_weights_research.py [--execute]

Receipt weights_research_<stamp>.json; one line out.
"""
import glob
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
import moq_sync  # noqa: E402

HERE = Path(__file__).absolute().parent
BATCHES = "C:/q/wt-m360b1/reports/envision_bestseller_b2b/2026112*_t*_b*"
RF = Path("C:/q/m360_t0t2/rainforest_raw")
UNIT_G = {"g": 1, "gram": 1, "grams": 1, "kg": 1000, "kilogram": 1000, "kilograms": 1000, "lb": 453.592, "lbs": 453.592,
          "pounds": 453.592, "pound": 453.592, "oz": 28.3495, "ounces": 28.3495, "ounce": 28.3495}
UNIT_MM = {"mm": 1, "millimetres": 1, "millimeters": 1, "cm": 10, "centimetres": 10, "centimeters": 10, "m": 1000, "in": 25.4,
           "inches": 25.4, "inch": 25.4}


def grams(text: str):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kilograms?|kg|grams?|g|lbs?|pounds?|ounces?|oz)\b", str(text or ""), re.I)
    return float(m.group(1).replace(",", ".")) * UNIT_G[m.group(2).lower()] if m else None


def mm(text: str):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(millimet(?:re|er)s|mm|centimet(?:re|er)s|cm|inch(?:es)?|in|m)\b", str(text or ""), re.I)
    return float(m.group(1).replace(",", ".")) * UNIT_MM[m.group(2).lower()] if m else None


def dims3(text: str):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*x\s*(\d+(?:[.,]\d+)?)\s*x\s*(\d+(?:[.,]\d+)?)\s*(cm|mm|centimetres|millimetres|inches|in)\b",
                  str(text or ""), re.I)
    if not m:
        return None
    f = UNIT_MM[m.group(4).lower()]
    return [float(m.group(i).replace(",", ".")) * f for i in (1, 2, 3)]


def from_research(ean: str):
    for f in glob.glob(f"{BATCHES}/research_raw/manufacturer/{ean}.json"):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        rows = {r["name"].lower(): r["value"] for g in d.get("specs") or [] for r in g.get("specs") or []}
        g = next((grams(rows[k]) for k in ("package weight", "weight (incl. packaging)", "item weight", "weight", "net weight")
                  if k in rows and grams(rows[k])), None)
        dm = [mm(rows.get(k)) for k in ("package width", "package depth", "package height")]
        if not all(dm):
            dm = [mm(rows.get(k)) for k in ("width", "depth", "height")]
        if not all(dm):
            dm = next((dims3(rows[k]) for k in ("package dimensions", "product dimensions", "item dimensions l x w x h")
                       if k in rows and dims3(rows[k])), None)
        if (not g or not dm) and (RF / f"{ean}.json").exists():
            p = (json.loads((RF / f"{ean}.json").read_text(encoding="utf-8")).get("product")) or {}
            g = g or grams(p.get("weight"))
            dm = dm if dm and all(dm) else dims3(p.get("dimensions"))
        if g:
            return g, (dm if dm and all(dm) else None), Path(f).parts[-4]
    return None, None, None


def main() -> int:
    execute = "--execute" in sys.argv
    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    if "--from-store" in sys.argv:   # every lane page whose store weight is empty (one list read per 100 pages)
        lanes = json.loads((HERE / "lanes.json").read_text(encoding="utf-8"))
        ids, weight_of = [r["store_id"] for r in lanes], {}
        for i in range(0, len(ids), 100):
            time.sleep(2)
            resp = s.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                     "_fields": "id,weight"}, timeout=120)
            resp.raise_for_status()
            weight_of.update({p["id"]: p.get("weight") for p in resp.json()})
        todo = [r for r in lanes if r["store_id"] in weight_of and not str(weight_of[r["store_id"]] or "").strip()]
        last = Path("lanes.json")
    else:
        last = sorted(HERE.glob("weights_2*.json"), key=lambda p: p.stat().st_mtime)[-1]
        todo = [r for r in json.loads(last.read_text(encoding="utf-8"))["rows"] if r.get("skipped")]
    out = []
    for r in todo:
        g, dm, batch = from_research(r["ean13"])
        row = {"store_id": r["store_id"], "ean13": r["ean13"], "weight_g": g, "dims_mm": dm, "from": batch}
        if g and g > 0:
            body = {"weight": f"{g / 1000:.3f}".rstrip("0").rstrip(".")}
            if dm:
                body["dimensions"] = {"length": f"{dm[0] / 10:.1f}", "width": f"{dm[1] / 10:.1f}", "height": f"{dm[2] / 10:.1f}"}
            row["write"] = body
            if execute:
                s.put(f"{api}/products/{r['store_id']}", json=body, timeout=60).raise_for_status()
                back = s.get(f"{api}/products/{r['store_id']}", params={"_fields": "id,weight"}, timeout=60).json()
                row["read_back_ok"] = back.get("weight") == body["weight"]
                time.sleep(1.0)   # far below the store firewall's 240 requests/min
        else:
            row["skipped"] = "no weight in the research record"
        out.append(row)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (HERE / f"weights_research_{stamp}.json").write_text(json.dumps({"execute": execute, "from": last.name, "rows": out}, indent=1),
                                                       encoding="utf-8")
    print(json.dumps({"execute": execute, "todo": len(todo), "written": sum(1 for x in out if x.get("read_back_ok")),
                      "would_write": sum(1 for x in out if "write" in x), "no_weight": sum(1 for x in out if "skipped" in x),
                      "read_back_failures": [x["store_id"] for x in out if x.get("read_back_ok") is False]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
