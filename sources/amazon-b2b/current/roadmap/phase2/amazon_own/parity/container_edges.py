"""WP-N Wave-1 Lane-0: robust content-container detection from reference captures.

Per-band margin voting is noisy because many bands are inset modules. This
measures, for EVERY row, the left-most and right-most pixel that differs from
that row's own background, then histograms those edges across the whole page.
A real page container shows up as a tall, narrow spike; inset modules spread out.

Emits image-px + normalized values only. Viewport and DPR remain unproven, so no
CSS-px claim is made (charter section 6.5).
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib

import numpy as np
from PIL import Image

REPO = pathlib.Path(__file__).resolve().parents[4]
REFDIR = REPO / "research" / "reference-captures"

FILES = {
    "home": "amazon-homepage-reference-2026-07-26.png",
    "category": "amazon-category-reference-2026-07-26.png",
    "pdp": "amazon-pdp-reference-2026-07-26.png",
}

# A pixel counts as "content" when it differs from the row background by more
# than this per-channel distance. 18 rejects JPEG-ish noise and subtle gradients
# while still catching hairline borders (#DDD on #FFF is 34).
CONTENT_DELTA = 18


def row_edges(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each row return (left_edge, right_edge, content_px_count)."""
    h, w = arr.shape[:2]
    f = arr.astype(np.int16)

    # Row background = modal colour approximated by the median, which is robust
    # for rows that are mostly background.
    bg = np.median(f, axis=1).astype(np.int16)  # (H,3)
    diff = np.abs(f - bg[:, None, :]).max(axis=2)  # (H,W)
    mask = diff > CONTENT_DELTA

    counts = mask.sum(axis=1)
    idx = np.arange(w)[None, :]
    big = np.where(mask, idx, w)
    left = big.min(axis=1).astype(np.int32)
    small = np.where(mask, idx, -1)
    right = small.max(axis=1).astype(np.int32)
    left[counts == 0] = -1
    right[counts == 0] = -1
    return left, right, counts


def analyse(page: str, fname: str) -> dict:
    with Image.open(REFDIR / fname) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.uint8)
    h, w = arr.shape[:2]
    left, right, counts = row_edges(arr)

    # Only rows with a meaningful amount of content vote.
    voting = counts > (w * 0.02)
    lv = left[voting & (left >= 0)]
    rv = right[voting & (right >= 0)]

    lhist = collections.Counter(int(x) for x in lv)
    rhist = collections.Counter(int(x) for x in rv)
    total_votes = int(voting.sum())

    def top(hist: collections.Counter, n: int = 8) -> list[dict]:
        return [
            {"px": px, "rows": n_, "share": round(n_ / max(1, total_votes), 4)}
            for px, n_ in hist.most_common(n)
        ]

    # Cluster edge votes within +/-2px so anti-aliased edges vote together.
    def cluster(hist: collections.Counter, tol: int = 2) -> list[dict]:
        out: list[dict] = []
        for px, n_ in sorted(hist.items()):
            if out and px - out[-1]["px_max"] <= tol:
                c = out[-1]
                c["rows"] += n_
                c["px_max"] = px
                if n_ > c["_peak_n"]:
                    c["_peak_n"], c["px"] = n_, px
            else:
                out.append({"px": px, "px_min": px, "px_max": px, "rows": n_, "_peak_n": n_})
        for c in out:
            c["share"] = round(c["rows"] / max(1, total_votes), 4)
            c.pop("_peak_n", None)
        out.sort(key=lambda d: -d["rows"])
        return out[:8]

    lclusters, rclusters = cluster(lhist), cluster(rhist)

    # Pair left/right edges by SYMMETRY, not by independent maxima. Taking the
    # single most-voted left and the single most-voted right pairs edges that
    # belong to different layout modes (e.g. a full-bleed banner's left with an
    # inset module's right) and yields a meaningless width.
    def score_pairs(exclude_full_bleed: bool) -> list[dict]:
        out = []
        for lc in lclusters:
            if exclude_full_bleed and lc["px"] <= 2:
                continue
            for rc in rclusters:
                if exclude_full_bleed and rc["px"] >= w - 3:
                    continue
                if rc["px"] <= lc["px"]:
                    continue
                off = abs(lc["px"] - (w - 1 - rc["px"]))
                sym = max(0.0, 1.0 - off / max(1.0, w * 0.03))
                out.append(
                    {
                        "left_edge_px": lc["px"],
                        "right_edge_px": rc["px"],
                        "content_width_px": rc["px"] - lc["px"] + 1,
                        "centre_offset_px": off,
                        "symmetry": round(sym, 3),
                        "left_share": lc["share"],
                        "right_share": rc["share"],
                        "score": round(min(lc["share"], rc["share"]) * sym, 5),
                    }
                )
        out.sort(key=lambda d: -d["score"])
        return out

    inset = score_pairs(exclude_full_bleed=True)
    best = inset[0] if inset else None

    container = None
    if best:
        container = {
            "left_edge_px": best["left_edge_px"],
            "right_edge_px": best["right_edge_px"],
            "content_width_px": best["content_width_px"],
            "content_width_normalized": round(best["content_width_px"] / w, 6),
            "left_margin_px": best["left_edge_px"],
            "right_margin_px": w - 1 - best["right_edge_px"],
            "centre_offset_px": best["centre_offset_px"],
            "symmetry": best["symmetry"],
            "left_edge_row_share": best["left_share"],
            "right_edge_row_share": best["right_share"],
            "confidence": best["score"],
            "runner_up": inset[1] if len(inset) > 1 else None,
        }

    # Full-bleed rows: rows whose content spans essentially the entire width.
    # These are the chrome/banner bands and must not be constrained by the
    # container in the Fairfields implementation.
    fullbleed = int(((left >= 0) & (left <= 2) & (right >= w - 3)).sum())

    return {
        "page": page,
        "image": {"width": w, "height": h},
        "voting_rows": total_votes,
        "content_rows": int((counts > 0).sum()),
        "full_bleed_rows": fullbleed,
        "full_bleed_share": round(fullbleed / max(1, h), 4),
        "left_edge_clusters": lclusters,
        "right_edge_clusters": rclusters,
        "left_edge_top": top(lhist),
        "right_edge_top": top(rhist),
        "container": container,
        "method": {
            "content_delta": CONTENT_DELTA,
            "row_vote_threshold": "content pixels > 2% of image width",
            "note": "image-px and normalized only; viewport/DPR unproven so CSS-px "
            "comparison against this capture is NOT_APPLICABLE",
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(REPO / "roadmap/phase2/amazon_own/prototype/shots/parity/reference"))
    args = ap.parse_args()
    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    results = [analyse(p, f) for p, f in FILES.items()]
    (outdir / "reference-container-edges.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    for r in results:
        c = r["container"]
        print(
            f"{r['page']:9s} W={r['image']['width']:5d} "
            f"container={c['content_width_px']:5d}px "
            f"(norm {c['content_width_normalized']:.4f}) "
            f"L={c['left_margin_px']:4d} R={c['right_margin_px']:4d} "
            f"off={c['centre_offset_px']:3d} conf={c['confidence']:.3f} "
            f"fullbleed={r['full_bleed_share']:.3f}"
        )
        print(
            f"           left clusters: "
            + ", ".join(f"{d['px']}({d['share']:.3f})" for d in r["left_edge_clusters"][:4])
        )
        print(
            f"           right clusters: "
            + ", ".join(f"{d['px']}({d['share']:.3f})" for d in r["right_edge_clusters"][:4])
        )


if __name__ == "__main__":
    main()
