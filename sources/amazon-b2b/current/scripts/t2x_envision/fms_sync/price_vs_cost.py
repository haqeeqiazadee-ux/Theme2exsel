"""READ-ONLY: for every FMS-backed live product, the current store price (ex VAT) against the real landed cost of the offer
Set Prices would buy from (cost rule: EU xthe compulsory real-price factor + 20% import VAT, UK xthe UK price factor + 20% VAT; the flat-rate VAT share on the sale incl. VAT).
Counts only; per-product rows go to price_vs_cost.json."""
import json
import sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # this checkout's hide_stock, never an out-of-tree copy
import hide_stock as hs  # noqa: E402

OUT = Path("C:/q/icqa/fms_sync")
def run() -> int:
    hs.load_factors()
    hs.moq_sync.moq_load_env()
    session, api = hs.moq_sync.woo()
    store = hs.fetch_store(session, api)
    fms, meta, problems = hs.fetch_fms(store)
    index = hs.build_index(fms)
    protected = hs.set_prices_skus()
    amazon = {p["id"]: p for p in json.loads((OUT / "amazon_coverage.json").read_text(encoding="utf-8"))["per"]}
    c, rows = Counter(), []
    for p in store:
        found = hs.match(p, index)
        r = hs.classify(p, found, protected)
        if r["cls"] != "stock":
            continue
        offers = [o for row in found["rows"] for o in hs.usable_offers(row.get("suppliers"))]
        best = next((o for o in hs.sp.candidate_offers({"offers": offers}) if not hs.sp.offer_problem(o)), None)
        landed = hs.sp.landed_goods_unit(best["cost"], best["basis"])   # PR 957 cost model (EU: VAT on Buy)
        price = hs.sp.dec(p.get("regular_price"))
        has_amazon = bool(amazon.get(p["id"], {}).get("asins"))
        c["products"] += 1
        c["amazon listing known"] += has_amazon
        if not price:
            c["no store price now"] += 1
            rows.append({"id": p["id"], "sku": p.get("sku"), "price": None, "landed": str(round(landed, 2)), "amazon": has_amazon})
            continue
        inc = price * D("1.2")
        gp = inc - landed - inc * hs.sp.FLAT_RATE_VAT          # per unit, before delivery
        c["priced now"] += 1
        band = "loss before delivery" if gp <= 0 else ("under 5% of price" if gp < inc * D("0.05") else "5% or more")
        c[f"priced now: {band}"] += 1
        c[f"priced now: {band} | amazon {'known' if has_amazon else 'unknown'}"] += 1
        rows.append({"id": p["id"], "sku": p.get("sku"), "price": str(price), "landed": str(round(landed, 2)), "gp_unit": str(round(gp, 2)), "amazon": has_amazon})
    (OUT / "price_vs_cost.json").write_text(json.dumps(rows), encoding="utf-8")
    print(json.dumps({"problems": problems, "counts": dict(sorted(c.items()))}))
    return 0


def main() -> int:
    try:
        hs.load_factors()
        return run()
    except hs.PrivateFactorsError:
        print(json.dumps({"step": "price_vs_cost", "error": "refused: private pricing config ENVISION_PRICING_FACTORS_FILE is missing or invalid"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
