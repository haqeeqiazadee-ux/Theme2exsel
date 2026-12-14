"""Active Envision product pages with their cost, sale price and net profit per unit (founder 2026-11-26), from the pricing engine's
own plan files (the newest plan row per store product). Local only: supplier figures (incl. ITScope trial prices) never leave this PC.

    via_uk.py profit_list.py          -> C:/Users/PC/Documents/Envision-Profit/envision_active_products_profit_<date>.xlsx

Net profit / unit is the engine's margin_unit (set_prices.unit_economics): sale price inc VAT - supplier cost x factor (EU the compulsory real-price factor, UK the UK price factor,
Qogita UK account 1) x (1 + 20% import / UK VAT; Qogita UK 0) - the flat-rate VAT share on the inc-VAT price - DHL delivery per unit
(x 1.20 import VAT on freight for EU imports) - duty (0) - payment fee and returns reserve. The cost basis is solved back from the
engine's own result, so every row reproduces the engine's number exactly; the check column proves it. Handling is per order and
sits in "Net profit per MOQ order". One line out.
"""
import glob
import json
import sys
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import moq_sync  # noqa: E402
import pricing_engine as pe  # noqa: E402
import set_prices as sp  # noqa: E402

HERE = Path(__file__).absolute().parent
OUT = Path("C:/Users/PC/Documents/Envision-Profit")
PLANS = Path("C:/Users/PC/Projects/amazon-dropship-scoring/reports/t2x_envision/set_prices")


def dec(v):
    try:
        return D(str(v)) if v not in (None, "") else None
    except Exception:  # noqa: BLE001
        return None


def shown_and_real(landed: D, basis: dict) -> tuple[D, D]:
    """(supplier price shown, real cost) solved back from the landed goods cost. The one cost model (set_prices.
    landed_goods_unit) is linear in the shown price: EU = shown x (F + vat) (PR 957, VAT on Buy), UK = shown x F x (1 + vat)."""
    shown = landed / sp.landed_goods_unit(D(1), basis)
    return shown, shown * basis["factor"]


def latest_rows() -> dict:
    best = {}
    for f in sorted(glob.glob(str(PLANS / "plan_2*.json"))):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in d.get("rows") or []:
            if r.get("store_id"):
                r["_plan"] = Path(f).stem
                best[int(r["store_id"])] = r   # files sorted by stamp: later wins
    return best


def basis_of(r: dict):
    ch = ((r.get("supplier_choice") or {}).get("chosen")) or {}
    rule = next((o.get("cost_rule") for o in r.get("usable_offers") or [] if o.get("name") == ch.get("name")), None)
    return ch, sp.cost_basis(ch.get("country"), rule)


def main() -> int:
    try:
        sp.get_factor("real_price_factor_eu")
    except sp.PrivateFactorsError as exc:
        print(json.dumps({"step": "profit_list", "error": str(exc)}))
        return 2
    lanes = json.loads((HERE / "lanes.json").read_text(encoding="utf-8"))
    hidden = {116618}
    lanes = [r for r in lanes if r["store_id"] not in hidden]
    have = {r["store_id"] for r in lanes}
    hourly_scope = json.loads(Path("E:/t2x-env/moq-run/scripts/t2x_envision/set_prices_hourly_scope.json").read_text(encoding="utf-8"))
    lanes += [{"store_id": p["store_id"], "ean13": p.get("ean13"), "sku": p.get("sku"), "tier": "hourly list", "lane": "hourly"}
              for p in hourly_scope["products"] if p["store_id"] not in have]
    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    info = {}
    ids = [r["store_id"] for r in lanes]
    for i in range(0, len(ids), 100):
        import time  # noqa: PLC0415
        for wait in (0, 120, 300, 600):   # the store firewall bans bursts for 10 minutes: back off rather than retry hard
            time.sleep(wait or 2)
            resp = s.get(f"{api}/products", params={"include": ",".join(map(str, ids[i:i + 100])), "per_page": 100, "status": "any",
                                                     "_fields": "id,name,permalink,status,regular_price,sale_price,price"}, timeout=120)
            if resp.status_code != 429:
                break
        resp.raise_for_status()
        info.update({p["id"]: p for p in resp.json()})
    plan = latest_rows()
    head = ["Store ID", "EAN", "SKU", "Product", "Brand", "Tier", "Pricing lane", "Product URL", "Store status", "Store price ex VAT (now)",
            "Pricing verdict", "Reason / hold", "Supplier", "Supplier location", "Cost rule", "Supplier price shown (GBP)",
            "Cost factor", "Real cost (GBP)", "VAT on cost (import VAT / UK VAT)", "Landed cost / unit", "Sale price ex VAT",
            "Sale price inc VAT", "DHL delivery / unit", "Import VAT on delivery", "Duty / unit", "the flat-rate VAT share",
            "Payment fee + returns reserve", "Net profit / unit", "Net margin % of ex-VAT price", "MOQ", "Handling / order",
            "Net profit per MOQ order", "Amazon price inc VAT", "% below Amazon", "Engine check", "Plan file"]
    rows, priced, mismatch = [], 0, 0
    for L in lanes:
        sid = L["store_id"]
        p = info.get(sid) or {}
        r = plan.get(sid) or {}
        ch, basis = basis_of(r) if r else ({}, None)
        price_inc, price_ex = dec(r.get("price_inc")), dec(r.get("price_ex"))
        net, ship = dec(r.get("margin_unit")), dec(r.get("ship_unit_ex")) or D(0)
        row = [sid, L.get("ean13") or L.get("ean"), p.get("sku") or r.get("sku"), p.get("name") or L.get("title"), L.get("brand"),
               L.get("tier"), L.get("lane"), p.get("permalink"), p.get("status"), dec(p.get("price")), r.get("verdict") or "not priced yet",
               r.get("reason") or ("no pricing run has covered this page yet" if not r else None), ch.get("name"),
               (basis or {}).get("location"), (basis or {}).get("rule")]
        if r.get("verdict") == "price" and basis and price_inc and net is not None:
            flat = price_inc * sp.FLAT_RATE_VAT
            ship_vat = ship * (sp.ship_cost_factor(basis) - 1)
            duty = sp.DUTY_UNIT_GBP
            extra = pe.order_costs(price_inc, sp.UK_VAT)
            landed = price_inc - flat - ship - duty - ship_vat - extra - net     # solved from the engine's own net
            shown, real = shown_and_real(landed, basis)
            check = sp.unit_economics(shown, price_inc, ship, basis, duty_unit=duty)["net_gp_unit"]
            ok = abs(check - net) < D("0.005")
            mismatch += not ok
            priced += 1
            row += [round(shown, 2), float(basis["factor"]), round(real, 2), round(landed - real, 2), round(landed, 2), price_ex, price_inc,
                    round(ship, 2), round(ship_vat, 2), duty, round(flat, 2), round(extra, 2), net,
                    float(round(net / price_ex * 100, 1)) if price_ex else None, r.get("moq"), dec(r.get("handling_per_order")),
                    dec(r.get("margin_total")), dec(r.get("amazon_inc")), r.get("pct_below_amazon"), "matches engine" if ok else f"engine {net} vs {round(check, 2)}"]
        else:
            row += [dec(ch.get("price_gbp")) if ch else None] + [None] * 18 + [dec(r.get("amazon_inc")), None, None]
        row.append(r.get("_plan"))
        rows.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Active products"
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
    for row in rows:
        ws.append([float(v) if isinstance(v, D) else v for v in row])
        u = ws.cell(ws.max_row, 8)
        if u.value:
            u.hyperlink = u.value
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = ws.dimensions
    for col, w in zip("ABCDEFGH", (9, 15, 16, 50, 14, 6, 9, 45)):
        ws.column_dimensions[col].width = w
    ads = wb.create_sheet("Priced for ads", 0)
    ads.append(head)
    for c in ads[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="375623")
    pi, si = head.index("Pricing verdict"), head.index("Store status")
    npi = head.index("Net profit / unit")
    live = [r for r in rows if r[pi] == "price" and r[si] == "publish"]
    for row in sorted(live, key=lambda r: -(float(r[npi] or 0))):
        ads.append([float(v) if isinstance(v, D) else v for v in row])
        u = ads.cell(ads.max_row, 8)
        if u.value:
            u.hyperlink = u.value
    ads.freeze_panes = "E2"
    ads.auto_filter.ref = ads.dimensions
    for col, w in zip("ABCDEFGH", (9, 15, 16, 50, 14, 6, 9, 45)):
        ads.column_dimensions[col].width = w
    n = wb.create_sheet("How net profit is worked")
    for line in __doc__.strip().splitlines():
        n.append([line])
    path = OUT / f"envision_active_products_profit_{datetime.now():%Y%m%d_%H%M}.xlsx"
    wb.save(path)
    print(json.dumps({"file": str(path), "pages": len(rows), "priced": priced, "engine_mismatches": mismatch, "priced_live_for_ads": len(live),
                      "not_priced": len(rows) - priced}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
