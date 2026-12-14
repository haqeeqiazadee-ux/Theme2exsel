"""Weight-based DHL delivery estimate for the pricing catch-up (founder 2026-11-26: "use the Estimate by Weight option to price
up right now"), outside the repo.

    via_uk.py dhl_estimate.py build      -> dhl_obs.json (real DHL order totals by chargeable weight) + store_dims.json

Observations: every priced plan row's real DHL total for its MOQ (ship_unit_ex x moq) against the order's chargeable weight
(max of actual kg and volumetric kg = L x W x H cm / 5000, per unit x q). estimate(kg) = the highest real total among orders
weighing kg..1.5 x kg, else the nearest heavier order, else the heaviest orders' highest GBP/kg rate x kg; then +15% so an
estimate errs high. Used only when the live DHL engine gives no quote; every use is logged to dhl_estimates.jsonl.
"""
import glob
import json
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).absolute().parent
PLANS = Path("C:/Users/PC/Projects/amazon-dropship-scoring/reports/t2x_envision/set_prices")
OBS, DIMS, LOG = HERE / "dhl_obs.json", HERE / "store_dims.json", HERE / "dhl_estimates.jsonl"
BUFFER = Decimal("1.15")


def chargeable(d: dict, q: int):
    try:
        w = float(d.get("weight") or 0)
        dm = d.get("dimensions") or {}
        vol = float(dm.get("length") or 0) * float(dm.get("width") or 0) * float(dm.get("height") or 0) / 5000.0
    except (TypeError, ValueError):
        return None
    if w <= 0:
        return None
    return max(w, vol) * q


def build() -> int:
    sys.path.insert(0, "E:/t2x-env/moq-run/scripts/t2x_envision")
    import moq_sync  # noqa: PLC0415
    import time  # noqa: PLC0415
    rows = {}
    for f in sorted(glob.glob(str(PLANS / "plan_2*.json"))):
        for r in json.loads(Path(f).read_text(encoding="utf-8")).get("rows") or []:
            if r.get("verdict") == "price" and r.get("ship_unit_ex") and r.get("moq") and r.get("store_id"):
                rows[int(r["store_id"])] = (int(r["moq"]), float(r["ship_unit_ex"]) * int(r["moq"]))
    ids = set(rows)
    for f in HERE.glob("*_scope.json"):
        ids |= {int(p["store_id"]) for p in json.loads(f.read_text(encoding="utf-8"))["products"]}
    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    dims, ids = {}, sorted(ids)
    for i in range(0, len(ids), 100):
        for wait in (2, 120, 300, 600):
            time.sleep(wait)
            resp = s.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                     "_fields": "id,weight,dimensions"}, timeout=120)
            if resp.status_code != 429:
                break
        resp.raise_for_status()
        dims.update({str(p["id"]): {"weight": p.get("weight"), "dimensions": p.get("dimensions")} for p in resp.json()})
    obs = sorted((kg, cost) for sid, (q, cost) in rows.items() if (kg := chargeable(dims.get(str(sid), {}), q)) and cost > 0)
    OBS.write_text(json.dumps(obs), encoding="utf-8")
    DIMS.write_text(json.dumps(dims), encoding="utf-8")
    print(json.dumps({"observations": len(obs), "kg_range": [obs[0][0], obs[-1][0]] if obs else None, "pages_with_dims": len(dims)}))
    return 0


_obs, _dims = None, None


def estimate(product_id: int, q: int):
    global _obs, _dims
    if _obs is None:
        _obs = json.loads(OBS.read_text(encoding="utf-8"))
        _dims = json.loads(DIMS.read_text(encoding="utf-8"))
    kg = chargeable(_dims.get(str(product_id), {}), q)
    if not kg or not _obs:
        return None
    band = [c for k, c in _obs if kg <= k <= kg * 1.5]
    if band:
        est = max(band)
    else:
        heavier = [c for k, c in _obs if k >= kg]
        if heavier:
            est = heavier[0]
        else:
            top = _obs[-5:]
            est = max(c / k for k, c in top) * kg
    value = (Decimal(str(round(est, 2))) * BUFFER).quantize(Decimal("0.01"))
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"store_id": product_id, "q": q, "chargeable_kg": round(kg, 3), "estimate_gbp": str(value)}) + "\n")
    return value


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        sys.exit(build())
    raise SystemExit("usage: dhl_estimate.py build")
