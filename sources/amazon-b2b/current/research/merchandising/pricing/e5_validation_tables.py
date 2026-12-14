"""Deterministic tables for the E5 validated price list (2026-10-27, after Codex QA round 1).

Every figure in the report's price-rule, acquisition and delivery-budget tables is computed here, so the report
never carries hand arithmetic. Inputs: the price list below, the paid-only sales bands
(e5_sales_paid_bands_2026-10-27.json) and the DataForSEO keyword file (e5_keyword_demand_2026-10-27.json).

Rules (stated in the report):
- SALES basis: ceiling = 1.5 x the highest genuine paid unit price (paid status, unit > GBP 1) for the same scope,
  rounded UP to the next price ending in 9. The price must not exceed it. Product 31386 (one A+ line at GBP 1.20)
  is a test and is never an anchor, so Listing + A+ is MARKET.
- MARKET basis: the price must not exceed the middle of the cited comparator band (GBP; USD at the ECB rate).
- PILOT basis: no own sale and no comparable priced offer; the price is set by scope and is the first to move in
  the 60-day test.
- DataForSEO cpc is USD; converted at FX. Acquisition cost = CPC / conversion (2% and 4%, both assumptions).

USAGE
    python research/merchandising/pricing/e5_validation_tables.py [OUT.md]
Output: research/merchandising/pricing/e5_validation_tables_2026-10-27.md, or OUT.md (+ one receipt line).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "e5_validation_tables_2026-10-27.md"
FX_USD_GBP = 0.7503  # ECB reference rate for 2026-10-27, via api.frankfurter.dev
HOURLY_GBP = 40.0  # delivery-cost assumption, not measured
CONVERSIONS = (0.02, 0.04)

# name, price, basis, anchor product ids (SALES) or comparator band GBP (MARKET), CAC keyword
PACKAGES: list[dict] = [
    {"name": "Account set-up for Amazon, eBay or TikTok Shop", "price": 89, "basis": "SALES",
     "pids": ["39251", "39239", "39246", "39258", "45002"], "kw": "amazon seller account setup"},
    {"name": "Wholesale set-up for Amazon (+ up to 3 approval applications)", "price": 149, "basis": "MARKET",
     "band": (97.0, 397.0), "band_src": "set-up + ungating bundles GBP 97-397", "kw": "amazon ungating"},
    {"name": "Brand set-up for Amazon (Brand Registry submission + one Brand Store page)", "price": 149,
     "basis": "MARKET", "band": (110 * FX_USD_GBP, 930 * FX_USD_GBP),
     "band_src": "bundled trademark/Brand Store/A+ work USD 110-930", "kw": "amazon brand registry"},
    {"name": "Dropship set-up, one marketplace", "price": 149, "basis": "SALES",
     "pids": ["39544", "39549"], "kw": "amazon dropshipping"},
    {"name": "Dropship set-up, Amazon + eBay", "price": 209, "basis": "SALES", "pids": ["39552"],
     "kw": "amazon dropshipping"},
    {"name": "Supplier price-list analysis (up to 500 lines)", "price": 49, "basis": "PILOT",
     "kw": "tactical arbitrage"},
    {"name": "Profit passports, 10-pack", "price": 49, "basis": "PILOT", "kw": "amazon fba calculator"},
    {"name": "Product research brief (10 opportunities)", "price": 79, "basis": "SALES",
     "pids": ["24370", "26364"], "kw": "amazon product research"},
    {"name": "Product catalogue edition (dated download)", "price": 39, "basis": "PILOT",
     "kw": "wholesale products to sell on amazon"},
    {"name": "Brand target list (50 brands or distributors)", "price": 79, "basis": "PILOT",
     "kw": "brand distributors uk"},
    {"name": "Verified supplier report (up to 3 authorised suppliers)", "price": 149, "basis": "PILOT",
     "kw": "private label suppliers uk"},
    {"name": "Listing gap report (per product)", "price": 39, "basis": "PILOT", "kw": "amazon a+ content"},
    {"name": "Fulfilment route plan (up to 20 SKUs)", "price": 79, "basis": "PILOT", "kw": "amazon prep centre uk"},
    {"name": "Marketplace expansion check (up to 20 products)", "price": 79, "basis": "PILOT",
     "kw": "sell on amazon uk"},
    {"name": "Listing + A+ content (per product)", "price": 249, "basis": "MARKET", "band": (225.0, 520.0),
     "band_src": "credible UK listing GBP 75-150 + standard A+ GBP 150-370", "kw": "amazon a+ content"},
    {"name": "Account and margin audit", "price": 99, "basis": "MARKET", "band": (100.0, 250.0),
     "band_src": "credible UK paid audit GBP 100-250", "kw": "amazon account audit"},
    {"name": "Account appeal", "price": 499, "basis": "MARKET", "band": (205 * FX_USD_GBP, 2500 * FX_USD_GBP),
     "band_src": "freelance USD 205 to specialist USD 2,500", "kw": "amazon account suspended"},
    {"name": "Single-listing reinstatement", "price": 199, "basis": "MARKET",
     "band": (255 * FX_USD_GBP, 1000 * FX_USD_GBP), "band_src": "freelance USD 255 to specialist USD 1,000",
     "kw": "amazon suspension appeal"},
    {"name": "30-day management block, one channel", "price": 149, "basis": "SALES",
     "pids": ["39260", "45020"], "kw": "amazon account management"},
    {"name": "30-day PPC block (ad spend up to GBP 1,500)", "price": 99, "basis": "MARKET",
     "band": (100 * FX_USD_GBP, 200 * FX_USD_GBP), "band_src": "highest-volume PPC gig USD 100-200/month",
     "kw": "amazon ppc management"},
    {"name": "30-day wholesale sourcing + management", "price": 179, "basis": "SALES", "pids": ["24375"],
     "kw": "amazon account management"},
    {"name": "30-day private label management", "price": 269, "basis": "SALES",
     "pids": ["39256", "26362", "37449", "24379"], "kw": "amazon account management"},
    {"name": "Launch kit (brand set-up + research brief + verified supplier report + listing & A+)", "price": 549,
     "basis": "PILOT", "kw": "amazon brand registry"},
]
LAUNCH_PARTS = ("Brand set-up for Amazon", "Product research brief", "Verified supplier report",
                "Listing + A+ content")

# Founder 2026-10-27: data-based services are prioritised over services that need a VA's hours.
# Class A = DATA (generated from market data or the buyer's uploaded file; a person only spot-checks),
# B = DATA + REVIEW (a data output plus one bounded human step), C = MANUAL (a person's hours are the product).
# Output order: class first, then the demand-matrix TOPSIS rank within the class (see main()).
DELIVERY: list[tuple[str, str, str]] = [
    ("Supplier price-list analysis", "A", "QA spot-check only"),
    ("Profit passports, 10-pack", "A", "QA spot-check only"),
    ("Marketplace expansion check", "A", "QA spot-check only"),
    ("Product research brief", "A", "QA spot-check only"),
    ("Listing gap report", "A", "QA spot-check only"),
    ("Fulfilment route plan", "A", "QA spot-check only"),
    ("Brand target list", "A", "QA spot-check only"),
    ("Product catalogue edition", "A", "none (instant download)"),
    ("Account and margin audit", "B", "generated audit + 30-min call"),
    ("Verified supplier report", "B", "authorisation checks with suppliers"),
    ("30-day wholesale sourcing + management", "B", "2 generated analyses + weekly generated checks; account edits by a person"),
    ("Account set-up for Amazon, eBay or TikTok Shop", "C", "screen-share session"),
    ("Dropship set-up, one marketplace", "C", "screen-share session"),
    ("Dropship set-up, Amazon + eBay", "C", "two screen-share sessions"),
    ("Wholesale set-up for Amazon", "C", "account work + approval applications"),
    ("Brand set-up for Amazon", "C", "Brand Registry submission + Brand Store page"),
    ("Listing + A+ content", "C", "copywriting + A+ design"),
    ("30-day management block, one channel", "C", "account work over 30 days"),
    ("30-day PPC block", "C", "campaign work over 30 days"),
    ("30-day private label management", "C", "listing + PPC work over 30 days"),
    ("Single-listing reinstatement", "C", "appeal writing"),
    ("Account appeal", "C", "plan of action writing"),
    ("Launch kit", "C", "mostly manual parts (brand set-up, listing & A+)"),
]
# Where an ADD-ON plan is sold: the page of the plan it extends (no page of its own).
ADDON_PARENT = {"Supplier price-list analysis": "30-day wholesale sourcing + management",
                "Listing + A+ content": "Listing gap report",
                "Dropship set-up, Amazon + eBay": "Dropship set-up, one marketplace"}


def ceil_to_9(x: float) -> int:
    """Smallest whole-pound price ending in 9 that is >= x."""
    n = math.ceil(x - 1e-9)
    while n % 10 != 9:
        n += 1
    return n


def main() -> int:
    bands = json.loads((HERE / "e5_sales_paid_bands_2026-10-27.json").read_text(encoding="utf-8"))
    by_pid = {str(r["pid"]): r for r in bands["products"]}
    kw = json.loads((HERE / "e5_keyword_demand_2026-10-27.json").read_text(encoding="utf-8"))
    cpc = {r["keyword"]: r["cpc_gbp_or_usd"] for rows in kw["packages"].values() for r in rows}

    rule, acq = [], []
    for p in PACKAGES:
        ex = round(p["price"] / 1.2, 2)
        if p["basis"] == "SALES":
            units = [float(u) for pid in p["pids"] for u in (by_pid.get(pid, {}).get("paid_positive_units") or "").split(",") if u]
            top = max(units)
            n_top = sum(1 for u in units if u == top)
            cap = ceil_to_9(1.5 * top)
            ok = p["price"] <= cap
            rule.append(f"| {p['name']} | £{p['price']} | SALES: highest paid £{top:.2f} (n={n_top} of {len(units)} "
                        f"paid) | 1.5x = £{1.5 * top:.2f} -> £{cap} | {p['price'] / top:.2f}x | {'PASS' if ok else 'FAIL'} |")
        elif p["basis"] == "MARKET":
            lo, hi = p["band"]
            mid = (lo + hi) / 2
            ok = p["price"] <= mid
            rule.append(f"| {p['name']} | £{p['price']} | MARKET: {p['band_src']} = £{lo:.2f}-£{hi:.2f} | middle "
                        f"£{mid:.2f} | - | {'PASS' if ok else 'FAIL'} |")
        else:
            rule.append(f"| {p['name']} | £{p['price']} | PILOT: no own sale, no comparable priced offer | - | - | PILOT |")
        c_usd = cpc.get(p["kw"])
        if c_usd is None:
            acq.append(f"| {p['name']} | £{ex:.2f} | {p['kw']}: no CPC | - | - | - |")
        else:
            c_gbp = c_usd * FX_USD_GBP
            cac = [c_gbp / cv for cv in CONVERSIONS]
            acq.append(f"| {p['name']} | £{ex:.2f} | {p['kw']}: ${c_usd:.2f} = £{c_gbp:.2f} | £{cac[0]:.2f} / £{cac[1]:.2f} "
                       f"| £{ex - cac[0]:.2f} / £{ex - cac[1]:.2f} | {ex / HOURLY_GBP:.1f} h |")

    price = {p["name"].split(" (")[0]: p["price"] for p in PACKAGES}
    parts = [price[k] for k in LAUNCH_PARTS]
    names = [d[0] for d in DELIVERY]
    if sorted(names) != sorted(price) or [d[1] for d in DELIVERY] != sorted(d[1] for d in DELIVERY):
        raise SystemExit("DELIVERY must list every package exactly once, in class order A, B, C")
    # Founder 2026-10-27: every plan must justify its place on the services website by measured demand. Within a
    # class the order is the demand-matrix TOPSIS rank (e5_demand_matrix_score.py); the Website column is its gate.
    matrix = json.loads((HERE / "demand_matrix" / "matrix_2026-10-27.json").read_text(encoding="utf-8"))["plans"]
    mrow = {m["name"]: m for m in matrix}
    rank = {n: (mrow[n]["rank"] if mrow[n].get("rank") else mrow[next(m["name"] for m in matrix if m["id"] == mrow[n]["variant_of"])]["rank"] + 0.5)
            for n in names}
    ordered = sorted(DELIVERY, key=lambda d: (d[1], rank[d[0]]))
    site = {n: (f"ADD-ON on {ADDON_PARENT[n]}" if mrow[n]["website"] == "ADD-ON" else mrow[n]["website"]) for n in names}
    prio = [f"| {i} | {n} | {c} | £{price[n]} | {h} | {rank[n]:g} | {site[n]} |" for i, (n, c, h) in enumerate(ordered, 1)]
    lines = [
        f"<!-- generated by e5_validation_tables.py; FX USD->GBP {FX_USD_GBP} (ECB 2026-10-27) -->",
        f"| Priority | Package | Class | Price inc VAT | Human input | Demand rank (of {sum(1 for m in matrix if m.get('rank'))}) | Website |",
        "|---|---|---|---|---|---|---|", *prio, "",
        "| Package | Price inc VAT | Basis and anchor | Ceiling | Ratio | Rule |", "|---|---|---|---|---|---|", *rule, "",
        "| Package | Ex-VAT revenue | Keyword: CPC (USD -> GBP) | Cost per buyer at 2% / 4% | Left after ads at 2% / 4% "
        f"| Hours at £{HOURLY_GBP:.0f}/h |", "|---|---|---|---|---|---|", *acq, "",
        f"Launch kit parts: {' + '.join(f'£{x}' for x in parts)} = £{sum(parts)}; kit £549 saves £{sum(parts) - 549}.",
        "Zero paid orders in N visits by chance (true conversion 1% / 2%): "
        + "; ".join(f"N={n}: {0.99 ** n:.1%} / {0.98 ** n:.1%}" for n in (100, 200, 300)),
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    fails = sum("| FAIL |" in r for r in rule)
    classes = {c: sum(d[1] == c for d in DELIVERY) for c in "ABC"}
    print(f"[validation-tables] {len(PACKAGES)} packages, rule FAIL={fails}, pilots={sum(p['basis'] == 'PILOT' for p in PACKAGES)}, "
          f"classes {classes} -> {OUT.name}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
