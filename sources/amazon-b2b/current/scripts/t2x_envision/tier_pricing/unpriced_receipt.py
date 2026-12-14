"""Roadmap W7 G4: split the T0-T2 lane pages with no current price into "no supplier offer" (a real hold: nothing to
price from) and "priceable" (an offer exists, the hold is transient or a rule result), from the latest plan verdict
per page and the local supplier records. Read-only; writes unpriced_receipt_<date>.json beside this script."""
import collections
import glob
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).absolute().parent
PLANS = Path("C:/Users/PC/Projects/amazon-dropship-scoring/reports/t2x_envision/set_prices")
SUPPLIER = Path("C:/q/m360_t0t2/supplier_records")


def lane_pages() -> dict:
    out = {}
    for f in sorted(HERE.glob("daily*_scope.json")) + sorted(HERE.glob("weekly*_scope.json")):
        for p in json.loads(f.read_text(encoding="utf-8"))["products"]:
            out.setdefault(int(p["store_id"]), p)
    return out


def latest_verdicts() -> dict:
    latest = {}
    for f in sorted(glob.glob(str(PLANS / "plan_2*.json"))):
        try:
            rows = json.loads(Path(f).read_text(encoding="utf-8")).get("rows") or []
        except (OSError, ValueError):
            continue
        for r in rows:
            if r.get("store_id"):
                latest[int(r["store_id"])] = {"verdict": r.get("verdict"), "reason": r.get("reason"), "plan": Path(f).name}
    return latest


def has_offer(ean: str) -> bool | None:
    try:
        d = json.loads((SUPPLIER / f"{ean}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return bool(d.get("itscope") or d.get("qogita"))


def main() -> int:
    pages, latest = lane_pages(), latest_verdicts()
    rows, counts = [], collections.Counter()
    for sid, p in pages.items():
        v = latest.get(sid)
        if v and v["verdict"] == "price":
            counts["priced"] += 1
            continue
        reason = (v or {}).get("reason") or "never planned"
        offer = has_offer(str(p.get("ean13") or ""))
        if "no supplier cost" in reason or offer is False:
            kind = "no_supplier_offer"
        elif "floor below Amazon" in reason:
            kind = "unprofitable_at_amazon_price"   # a real hold: no MOQ/discount clears the 5% net floor under Amazon
        elif offer is None:
            kind = "no_supplier_record"
        else:
            kind = "priceable"
        counts[kind] += 1
        rows.append({"store_id": sid, "ean13": p.get("ean13"), "class": kind, "last_reason": reason, "plan": (v or {}).get("plan")})
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    reasons = collections.Counter(r["last_reason"][:70] for r in rows if r["class"] == "priceable")
    out = HERE / f"unpriced_receipt_{stamp}.json"
    out.write_text(json.dumps({"lane_pages": len(pages), "counts": dict(counts), "priceable_reasons": reasons.most_common(12),
                               "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps({"lane_pages": len(pages), "counts": dict(counts), "out": str(out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
