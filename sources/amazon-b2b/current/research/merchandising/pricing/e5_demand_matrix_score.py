"""Rank every E5 plan on measured UK demand (2026-10-27): entropy-weighted TOPSIS plus an absolute demand gate.

Inputs: demand_matrix/raw_2026-10-27.json (e5_demand_matrix_fetch.py), e5_sales_paid_bands_2026-10-27.json and
e5_plan_catalogue.PLANS. No network. Every figure in the demand-matrix report comes from this script.

Criteria per plan (all measured; P = Labs search_intent probability of commercial or transactional intent):
  C1 service-seeking demand = sum(volume x P) over keywords asking for a service, or for data plans a tool/report
                              (e5_plan_catalogue.SERVICE / TOOL)
  C2 topic demand           = sum(volume x P) over every relevant keyword
  C3 commercial value       = sum(volume x P x CPC in GBP) over every relevant keyword  [revealed advertiser value;
                              USD at ECB 0.7503]
  C4 SEO difficulty         = topic-demand-weighted mean Labs keyword_difficulty (0-100)   (cost criterion)
  C5 12-month trend         = OLS slope of ln(monthly total), as annual growth
  C6 own paid orders        = genuine paid lines (paid status, unit > GBP 1) for the plan's own products
C1, C2, C3 and C6 are heavy-tailed, so they enter as ln(1 + x). Weights are objective CRITIC weights (Diakoulaki et
al. 1995: contrast intensity x conflict with the other criteria); the rank is TOPSIS closeness to the ideal plan
(Hwang & Yoon 1981). Entropy weights were tried first: they put about 64% on C6 because most plans have no own
sales, a known sparsity artefact, so they are kept only as a robustness check. Robustness: entropy-weight,
equal-weight and leave-one-criterion-out TOPSIS ranks, each compared with the primary rank by Spearman rho.

Demand gate (absolute, separate from the rank):
  expected organic orders a month = C1 (service-seeking demand) x CTR x CR, with CTR the mean of Google positions 1-3 (Sistrix: 28.5%, 15%,
  11%) and CR the Unbounce business-services median landing-page conversion (2.6%).
  KEEP     expected >= 1 order a month, or >= 5 genuine own paid orders
  ADD-ON   expected >= 1 order a quarter, or 1-4 own paid orders, or a variant of a KEEP plan: sold on its parent's
           page, no page of its own
  HOLD     otherwise: not on the services website until demand is shown
Close variants are counted once (Labs core_keyword clusters; the highest-volume member is kept).

USAGE
    python research/merchandising/pricing/e5_demand_matrix_score.py
Output: demand_matrix/matrix_2026-10-27.json and .md (+ one receipt line).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from e5_plan_catalogue import PLANS, keyword_counts, service_seeking  # noqa: E402

RAW = HERE / "demand_matrix" / "raw_2026-10-27.json"
OUT_JSON = HERE / "demand_matrix" / "matrix_2026-10-27.json"
OUT_MD = HERE / "demand_matrix" / "matrix_2026-10-27.md"
FX = 0.7503
CTR_TOP3 = (0.285 + 0.15 + 0.11) / 3
CTR_POS3 = 0.11
CR_MEDIAN, CR_HIGH = 0.026, 0.061
TREND_V0 = 100  # trend shrinkage constant (searches a month)
COMMERCIAL = ("commercial", "transactional")
CRITERIA = ("C1 service-seeking demand", "C2 topic demand", "C3 commercial value", "C4 SEO difficulty", "C5 trend",
            "C6 own orders")
BENEFIT = (True, True, True, False, True, True)


def p_comm(kw: str, item: dict, intents: dict) -> tuple[float, bool]:
    if kw in intents:
        return min(1.0, sum(v or 0 for k, v in intents[kw].items() if k in COMMERCIAL)), True
    return (1.0 if item.get("main_intent") in COMMERCIAL else 0.0), False


def trend(series: dict) -> float:
    pts = sorted((k, v) for k, v in series.items() if v > 0)[-12:]
    if len(pts) < 6:
        return 0.0
    xs = list(range(len(pts)))
    ys = [math.log(v) for _, v in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return math.exp(12 * slope) - 1


def entropy_weights(cols: list[list[float]]) -> list[float]:
    m = len(cols[0])
    d = []
    for col in cols:
        lo = min(col)
        x = [v - lo + 1e-9 for v in col]
        s = sum(x)
        e = -sum((v / s) * math.log(v / s) for v in x if v > 0) / math.log(m)
        d.append(1 - e)
    return [v / sum(d) for v in d]


def critic_weights(cols: list[list[float]]) -> list[float]:
    norm = []
    for col, b in zip(cols, BENEFIT):
        lo, hi = min(col), max(col)
        span = (hi - lo) or 1.0
        norm.append([((v - lo) if b else (hi - v)) / span for v in col])
    m = len(norm[0])
    mean = [sum(c) / m for c in norm]
    sd = [math.sqrt(sum((v - mu) ** 2 for v in c) / m) for c, mu in zip(norm, mean)]

    def corr(a: int, b: int) -> float:
        if not sd[a] or not sd[b]:
            return 0.0
        return sum((x - mean[a]) * (y - mean[b]) for x, y in zip(norm[a], norm[b])) / (m * sd[a] * sd[b])
    info = [sd[j] * sum(1 - corr(j, k) for k in range(len(norm))) for j in range(len(norm))]
    return [v / sum(info) for v in info]


def topsis(cols: list[list[float]], w: list[float]) -> list[float]:
    m = len(cols[0])
    v = []
    for col, wj in zip(cols, w):
        lo = min(col)
        x = [c - lo for c in col]
        n = math.sqrt(sum(c * c for c in x)) or 1.0
        v.append([wj * c / n for c in x])
    best = [max(c) if b else min(c) for c, b in zip(v, BENEFIT)]
    worst = [min(c) if b else max(c) for c, b in zip(v, BENEFIT)]
    out = []
    for i in range(m):
        sp = math.sqrt(sum((v[j][i] - best[j]) ** 2 for j in range(len(v))))
        sm = math.sqrt(sum((v[j][i] - worst[j]) ** 2 for j in range(len(v))))
        out.append(sm / (sp + sm) if sp + sm else 0.0)
    return out


def ranks(scores: list[float]) -> list[int]:
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    r = [0] * len(scores)
    for pos, i in enumerate(order, 1):
        r[i] = pos
    return r


def spearman(a: list[int], b: list[int]) -> float:
    n = len(a)
    return 1 - 6 * sum((x - y) ** 2 for x, y in zip(a, b)) / (n * (n * n - 1))


def main() -> int:
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    intents = raw["intents"]
    bands = json.loads((HERE / "e5_sales_paid_bands_2026-10-27.json").read_text(encoding="utf-8"))
    own_lines = {str(p["pid"]): int(p["paid_positive_lines"] or 0) for p in bands["products"]}
    rows, fallback = [], 0
    for p in PLANS:
        if p.get("variant_of"):
            continue
        best: dict[str, dict] = {}
        for s in p["seeds"]:
            for it in raw["by_seed"].get(s, []):
                kw, sv = it.get("keyword"), it.get("sv") or 0
                if not kw or sv <= 0 or not keyword_counts(p, kw):
                    continue
                key = it.get("core") or kw
                if key not in best or sv > best[key]["sv"]:
                    best[key] = it
        c1 = c1s = c2 = kdw = kdn = vtot = 0.0
        series: dict[tuple, float] = {}
        top = []
        for it in best.values():
            pc, has = p_comm(it["keyword"], it, intents)
            fallback += 0 if has else 1
            sv = it["sv"]
            vtot += sv
            c1 += sv * pc
            c1s += sv * pc if service_seeking(p, it["keyword"]) else 0
            c2 += sv * pc * (it.get("cpc_usd") or 0) * FX
            if it.get("kd") is not None and pc > 0:
                kdw += sv * pc * it["kd"]
                kdn += sv * pc
            for y, mth, v in it.get("monthly") or []:
                if y and mth and v is not None:
                    series[(y, mth)] = series.get((y, mth), 0) + v
            top.append((sv * pc * (2 if service_seeking(p, it["keyword"]) else 1), it["keyword"], sv, pc, it.get("cpc_usd")))
        own = sum(own_lines.get(pid, 0) for pid in p["own_pids"])
        top.sort(reverse=True)
        rows.append({"id": p["id"], "name": p["name"], "status": p["status"], "cls": p["cls"], "price": p["price"],
                     "keywords": len(best), "v_total": round(vtot), "c1": round(c1s, 1), "topic": round(c1, 1),
                     "c2": round(c2, 2), "c3": round(kdw / kdn, 1) if kdn else None, "c4_raw": round(trend(series), 4), "c5": own,
                     "top": [{"keyword": k, "sv": sv, "p_comm": round(pc, 3), "cpc_usd": c} for _, k, sv, pc, c in top[:4]]})
    # Missing difficulty takes the median, so a plan with no data neither gains nor loses on it. Trends are shrunk
    # toward the median trend by volume reliability, t = med + (raw - med) * V / (V + V0), V = topic demand, V0 = 100
    # (empirical-Bayes style), so a +27% swing on 40 searches does not outrank a measured -40% on 4,000.
    kds = sorted(r["c3"] for r in rows if r["c3"] is not None)
    kd_med = kds[len(kds) // 2]
    trs = sorted(r["c4_raw"] for r in rows if r["topic"] >= TREND_V0)
    tr_med = trs[len(trs) // 2]
    for r in rows:
        r["c3_missing"] = r["c3"] is None
        r["c3"] = kd_med if r["c3"] is None else r["c3"]
        r["c4"] = round(tr_med + (r["c4_raw"] - tr_med) * r["topic"] / (r["topic"] + TREND_V0), 4)
    cols = [[math.log1p(r["c1"]) for r in rows], [math.log1p(r["topic"]) for r in rows], [math.log1p(r["c2"]) for r in rows],
            [r["c3"] for r in rows], [r["c4"] for r in rows], [math.log1p(r["c5"]) for r in rows]]
    k = len(cols)
    w = critic_weights(cols)
    w_ent = entropy_weights(cols)
    score = topsis(cols, w)
    rk = ranks(score)
    rk_eq = ranks(topsis(cols, [1 / k] * k))
    rk_ent = ranks(topsis(cols, w_ent))
    loo = []
    for j in range(k):
        wj = [0 if i == j else w[i] for i in range(k)]
        wj = [x / sum(wj) for x in wj]
        loo.append(ranks(topsis(cols, wj)))
    for i, (r, s, a, b) in enumerate(zip(rows, score, rk, rk_eq)):
        r.update(score=round(s, 4), rank=a, rank_equal_w=b, rank_entropy_w=rk_ent[i], loo_max_shift=max(abs(l[i] - a) for l in loo))
        r["orders_mid"] = round(r["c1"] * CTR_TOP3 * CR_MEDIAN, 2)
        r["orders_low"] = round(r["c1"] * CTR_POS3 * CR_MEDIAN, 2)
        r["orders_high"] = round(r["c1"] * CTR_TOP3 * CR_HIGH, 2)
        if r["orders_mid"] >= 1 or r["c5"] >= 5:
            r["verdict"] = "KEEP"
        elif r["orders_mid"] >= 1 / 3 or r["c5"] >= 1:
            r["verdict"] = "ADD-ON"
        else:
            r["verdict"] = "HOLD"
        r["why"] = ("search" if r["orders_mid"] >= 1 else "own sales" if r["c5"] >= 5 else
                    "search (quarterly)" if r["orders_mid"] >= 1 / 3 else "own sales (1-4)" if r["c5"] >= 1 else "none")
        r["gate_stable"] = (r["orders_low"] >= 1) == (r["orders_high"] >= 1)
        blk = next(p.get("block") for p in PLANS if p["id"] == r["id"])
        r["website"] = f"BLOCKED: {blk}" if blk else r["verdict"]
    for p in PLANS:
        if p.get("variant_of"):
            parent = next(r for r in rows if r["id"] == p["variant_of"])
            own = sum(own_lines.get(pid, 0) for pid in p["own_pids"])
            rows.append({"id": p["id"], "name": p["name"], "status": p["status"], "cls": p["cls"], "price": p["price"],
                         "variant_of": parent["id"], "c5": own, "rank": None,
                         "verdict": "ADD-ON" if parent["verdict"] != "HOLD" else "HOLD",
                         "website": "ADD-ON" if parent["verdict"] != "HOLD" else "HOLD",
                         "why": f"variant of {parent['name']} ({parent['verdict']})"})
    ranked = sorted([r for r in rows if r.get("rank")], key=lambda r: r["rank"])
    rho_eq = spearman([r["rank"] for r in ranked], [r["rank_equal_w"] for r in ranked])
    rho_ent = spearman([r["rank"] for r in ranked], [r["rank_entropy_w"] for r in ranked])
    rho_loo = [spearman([r["rank"] for r in ranked], [l[rows.index(r)] for r in ranked]) for l in loo]
    meta = {"fx": FX, "ctr_top3": round(CTR_TOP3, 4), "ctr_pos3": CTR_POS3, "cr_median": CR_MEDIAN, "cr_high": CR_HIGH,
            "weights_critic": dict(zip(CRITERIA, [round(x, 4) for x in w])),
            "weights_entropy": dict(zip(CRITERIA, [round(x, 4) for x in w_ent])),
            "spearman_equal_weights": round(rho_eq, 4), "spearman_entropy_weights": round(rho_ent, 4),
            "spearman_leave_one_out": dict(zip(CRITERIA, [round(x, 4) for x in rho_loo])),
            "intent_fallbacks": fallback, "fetch_cost_usd": raw["cost_usd"], "fetch_errors": raw["errors"]}
    OUT_JSON.write_text(json.dumps({"meta": meta, "plans": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    md = [f"<!-- generated by e5_demand_matrix_score.py; CRITIC weights {meta['weights_critic']}; rho(equal)={meta['spearman_equal_weights']}; rho(entropy)={meta['spearman_entropy_weights']} -->",
          "| Rank | Plan | Status | Class | Price | C1 service-seeking/mo | C2 topic/mo | C3 value £/mo | C4 difficulty | C5 trend | C6 own orders | TOPSIS | Rank equal / entropy | Orders/mo (low / mid / high) | Verdict | Website | Top keywords (volume, P commercial) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in ranked:
        kws = "; ".join(f"{t['keyword']} ({t['sv']}, {t['p_comm']:.2f})" for t in r["top"][:3])
        md.append(f"| {r['rank']} | {r['name']} | {r['status']} | {r['cls']} | {'£' + str(r['price']) if r['price'] else '-'} | "
                  f"{r['c1']:,.0f} | {r['topic']:,.0f} | {r['c2']:,.0f} | {r['c3']:.0f} | {r['c4']:+.0%} | {r['c5']} | {r['score']:.3f} | "
                  f"{r['rank_equal_w']} / {r['rank_entropy_w']} | {r['orders_low']:.2f} / {r['orders_mid']:.2f} / {r['orders_high']:.2f} | "
                  f"**{r['verdict']}** ({r['why']}) | {r['website']} | {kws} |")
    for r in rows:
        if r.get("variant_of"):
            md.append(f"| - | {r['name']} | {r['status']} | {r['cls']} | £{r['price']} | - | - | - | - | - | {r['c5']} | - | - | - | **{r['verdict']}** ({r['why']}) | {r['website']} | - |")
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    v = {k: sum(r["website"].startswith(k) for r in rows) for k in ("KEEP", "ADD-ON", "HOLD", "BLOCKED")}
    print(f"[demand-matrix] {len(rows)} plans ({len(ranked)} ranked), verdicts {v}, weights {[round(x, 3) for x in w]}, "
          f"rho_equal {rho_eq:.3f}, rho_entropy {rho_ent:.3f}, intent fallbacks {fallback} -> {OUT_MD.relative_to(HERE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
