"""Work out the UK 3PL referral fee (model B: one-off, per introduced seller who becomes a partner's paying client), 2026-10-27.

The founder chose model B and asked for the amount to be evaluated. For each orders-a-month band on the lead form, the
fee is a proposed pilot share (3%) of the client's illustrative first-year pick-and-pack billing at the band's proxy
volume and published UK rates, rounded to the nearest £50 and capped at £1,000. The fee falls due once the seller has
paid the partner's invoices for its first two billing months, so the table also shows the fee against what the partner
has billed by then. Storage and carriage are left out of billing.

Sources (dated):
- Eightx, UK Fulfilment Cost Index, refreshed 1 June 2026: pick and pack per order, under 1k orders a month
  £2.25-£3.00, 1k-10k orders a month £1.75-£2.25 (single-item orders).
- fulfilmentcrowd partner referral terms (ran to 31 Mar 2023): 1% of the first 52 weeks' billing, capped at £5,000.
- DHL Fulfilment Network UK referral programme (page checked 2026-10-27): DHL Supply Chain UK employees earn up to
  £1,000 per referral that becomes a customer. The cap is a proposed limit at that ceiling, not a verified market rate.
- Leads a month: demand matrix, plan 3pl_referral (orders_low / orders_mid / orders_high).

The 3% share, the sign rate, the band mix and the gross margins are assumptions, labelled as such in the output.

USAGE
    python research/merchandising/pricing/e5_3pl_referral_fee.py
Output: research/merchandising/pricing/referral_fee/fee_2026-10-27.json and .md (+ one receipt line).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = HERE / "referral_fee" / "fee_2026-10-27"
MATRIX = HERE / "demand_matrix" / "matrix_2026-10-27.json"

SHARE = 0.03          # ASSUMPTION: proposed pilot share of first-year pick-and-pack billing; one-off, no tail
CAP_GBP = 1000        # proposed limit at DHL's UK employee-scheme ceiling
ROUND_GBP = 50
VAT = 0.20
DUE_MONTHS = 2        # the fee falls due once the first two billing months have been paid
RATES = [(1000, (2.25, 3.00)), (10_000, (1.75, 2.25))]  # (orders a month below, (low, high) £ per order)
# (form band, proxy orders a month): midpoints of the closed bands, the lower bound of the open one
BANDS = [("0-99", 50), ("100-499", 300), ("500-1,999", 1250), ("2,000+", 2000)]
PAID_ENQUIRY_GBP = (10.21 / 0.026, 22.07 / 0.026)  # one enquiry through the partner's own ads (§1 of the candidate doc)
SIGN_RATE = {"low": 0.30, "mid": 0.45, "high": 0.60}  # ASSUMPTION: no published intro-to-client rate found
MIX = [0.40, 0.35, 0.20, 0.05]                         # ASSUMPTION: share of won clients per band
GROSS_MARGIN = (0.127, 0.41)  # weak: one e-commerce 3PL sale listing (2023-25); all-segment 3PL industry (2020)


def leads() -> dict[str, float]:
    plan = next(p for p in json.loads(MATRIX.read_text(encoding="utf-8"))["plans"] if p["id"] == "3pl_referral")
    return {"low": plan["orders_low"], "mid": plan["orders_mid"], "high": plan["orders_high"]}


def rate_for(orders: int) -> tuple[float, float]:
    return next(r for limit, r in RATES if orders < limit)


def band_rows() -> list[dict]:
    rows = []
    for band, orders in BANDS:
        lo, hi = rate_for(orders)
        bill_lo, bill_hi = orders * 12 * lo, orders * 12 * hi
        bill_mid = (bill_lo + bill_hi) / 2
        due_lo = orders * DUE_MONTHS * lo
        fee = min(CAP_GBP, round(SHARE * bill_mid / ROUND_GBP) * ROUND_GBP)
        rows.append({"band": band, "orders": orders, "rate": [lo, hi], "billing": [bill_lo, bill_mid, bill_hi],
                     "share_fee": SHARE * bill_mid, "fee": fee, "fee_inc_vat": fee * (1 + VAT),
                     "fee_share_of_mid": fee / bill_mid, "flat_250_share_of_mid": 250 / bill_mid,
                     "billing_when_due_low": due_lo, "fee_share_of_billing_when_due": fee / due_lo,
                     "below_paid_enquiry": [fee < x for x in PAID_ENQUIRY_GBP],
                     "fee_share_of_gross_profit": [fee / (bill_mid * GROSS_MARGIN[1]), fee / (bill_mid * GROSS_MARGIN[0])]})
    return rows


def revenue(rows: list[dict], lead: dict[str, float]) -> dict:
    avg_fee = sum(m * r["fee"] for m, r in zip(MIX, rows))
    won = {k: lead[k] * SIGN_RATE[k] for k in lead}
    return {"leads": lead, "avg_fee_mix": avg_fee, "won_clients_month": won,
            "revenue_month": {k: won[k] * avg_fee for k in won},
            "flat_250_revenue_month": {k: won[k] * 250 for k in won},
            "extremes_month": {"all_smallest_band_low": won["low"] * rows[0]["fee"],
                               "all_largest_band_high": won["high"] * rows[-1]["fee"]},
            "assumes_one_fee_bearing_partner_per_seller": True}


def gbp(x: float) -> str:
    return f"£{x:,.0f}"


def markdown(rows: list[dict], rev: dict) -> str:
    lines = ["| Orders a month (form band) | Proxy volume | Pick and pack per order | Illustrative first-year billing at proxy volume | "
             f"{SHARE:.0%} of mid billing | Fee + VAT | With VAT at 20% | Fee as % of first-year billing | "
             f"Billing when the fee falls due ({DUE_MONTHS} months, low rate) | Fee as % of that | Flat £250 as % of first-year billing | "
             "Fee as % of first-year gross profit (hypothetical margins) |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lo, mid, hi = r["billing"]
        gp_lo, gp_hi = r["fee_share_of_gross_profit"]
        lines.append(f"| {r['band']} | {r['orders']:,} | £{r['rate'][0]:.2f}-£{r['rate'][1]:.2f} | "
                     f"{gbp(lo)}-{gbp(hi)} (mid {gbp(mid)}) | {gbp(r['share_fee'])} | **{gbp(r['fee'])}** | {gbp(r['fee_inc_vat'])} | "
                     f"{r['fee_share_of_mid']:.1%} | {gbp(r['billing_when_due_low'])} | {r['fee_share_of_billing_when_due']:.1%} | "
                     f"{r['flat_250_share_of_mid']:.1%} | {gp_lo:.0%}-{gp_hi:.0%} |")
    rm, fm, w, ld = rev["revenue_month"], rev["flat_250_revenue_month"], rev["won_clients_month"], rev["leads"]
    lines += ["", "| Scenario | Leads a month (matrix) | Share that sign (assumed) | Won clients a month | Revenue a month ex VAT, band fees | "
              "Revenue a month ex VAT, flat £250 |", "|---|---|---|---|---|---|"]
    for k in ("low", "mid", "high"):
        lines.append(f"| {k} | {ld[k]:.2f} | {SIGN_RATE[k]:.0%} | {w[k]:.2f} | {gbp(rm[k])} | {gbp(fm[k])} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    rows = band_rows()
    rev = revenue(rows, leads())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.with_suffix(".json").write_text(json.dumps({"share": SHARE, "cap_gbp": CAP_GBP, "round_gbp": ROUND_GBP, "vat": VAT,
                                                    "due_months": DUE_MONTHS, "paid_enquiry_gbp": PAID_ENQUIRY_GBP,
                                                    "mix_assumed": MIX, "bands": rows, "revenue": rev}, indent=2), encoding="utf-8")
    OUT.with_suffix(".md").write_text(markdown(rows, rev), encoding="utf-8", newline="\n")
    fees = "/".join(gbp(r["fee"]) for r in rows)
    print(f"[referral-fee] fees {fees}, avg {gbp(rev['avg_fee_mix'])} per won client, revenue "
          f"{'/'.join(gbp(v) for v in rev['revenue_month'].values())} a month ex VAT -> {OUT.relative_to(REPO)}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
