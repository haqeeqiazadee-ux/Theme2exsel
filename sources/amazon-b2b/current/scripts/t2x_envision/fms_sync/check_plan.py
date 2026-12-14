"""READ-ONLY gate on a price plan before it is applied: every priced row must have a positive margin per unit, a proven MOQ,
total margin at the MOQ >= GBP 250 - or, for a row priced on the founder's 2026-11-19 stock-short rule (moq_rule
pct5_stock_short), proof that no offer could reach GBP 250 (stock_short.reachable all False) and a margin per unit >= 5% of the
shelf price ex VAT - the price incl. VAT plus delivery at least 10% below Amazon, a store id, and a stock figure.
Prints counts and exits 1 if any priced row breaks a rule."""
import json
import sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

OUT = Path("C:/q/icqa/fms_sync")
bad, c, reasons = [], Counter(), Counter()
for name in sys.argv[1:]:
    plan = json.loads((OUT / name).read_text(encoding="utf-8"))
    for r in plan["rows"]:
        if r["verdict"] != "price":
            key = (r.get("reason") or "").split(" (")[0].split(";")[0]
            for prefix in ("no DHL quote", "MOQ > stock", "MOQ not proven"):
                key = prefix if key.startswith(prefix) else key
            reasons[key] += 1
            continue
        c["priced"] += 1
        problems = []
        if not r.get("store_id"):
            problems.append("no store id")
        if D(r["margin_unit"]) <= 0:
            problems.append("margin <= 0")
        if r.get("moq_rule") == "pct5_stock_short":
            reach = (r.get("stock_short") or {}).get("reachable") or []
            if not reach or any(x is not False for x in reach):
                problems.append("5% rule without proof that stock cannot reach 250")
            net = D((r.get("workings") or {}).get("net_gp_unit") or r["margin_unit"])   # full precision when recorded
            if net < D("0.05") * D(r["shelf_ex"]):
                problems.append("margin per unit < 5% of shelf ex VAT")
            c["priced at 5% (stock short)"] += 1
        elif D(r["margin_total"]) < 250:
            problems.append("total margin < 250")
        if not r.get("moq_proven") or int(r["moq"]) < 1:
            problems.append("MOQ not proven")
        amz = D(r["amazon_inc"])
        if (D(r["price_inc"]) + D(r["delivery_allowance"])) > amz * D("0.90"):
            problems.append("not 10% below Amazon")
        if r.get("stock") is None or int(r["stock"]) < int(r["moq"]):
            problems.append("stock below MOQ")
        if problems:
            bad.append({"sku": r["sku"], "problems": problems})
        c["moq<=10" if int(r["moq"]) <= 10 else "moq<=50" if int(r["moq"]) <= 50 else "moq>50"] += 1
        cur = D(r["current_ex"]) if r.get("current_ex") not in (None, "") else None
        if cur is None:
            c["was without price"] += 1
        elif D(r["price_ex"]) > cur:
            c["price up"] += 1
        elif D(r["price_ex"]) < cur:
            c["price down"] += 1
        else:
            c["price same"] += 1
print(json.dumps({"priced": c["priced"], "held": sum(reasons.values()), "held_reasons": dict(reasons.most_common()),
                  "priced_detail": {k: v for k, v in c.items() if k != "priced"}, "rule_breaks": len(bad), "examples": bad[:5]}))
sys.exit(1 if bad else 0)
